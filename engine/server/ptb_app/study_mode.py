"""Study mode: labels a chat for a research study, one message at a time, with a model on this computer only. It is a command of its own; the app does not import it.

    cd engine/server && python -m ptb_app.study_mode CHAT.csv --model qwen2.5:14b --out FOLDER

Input: a CSV with the columns time (ISO 8601; no offset means UTC), speaker, text, and optionally id and reply_to (the id of an earlier message). Rows are in time order.
Output: FOLDER/labels.csv (one row per message, no message text, speakers as P1, P2 ...) and FOLDER/run.json (model, settings, counts).

Strict time order: the call for message n is built from the list of messages 1 to n and nothing else, and its stage is worked out from that list and the answers about it.
Repair is the one result that needs replies. It is fixed at the first message that settles it, and that message and its time are recorded.
No fallback: a message whose model calls do not all give a complete, usable answer is "not classified", with the reason. No word rule stands in for the model. The escalation stage rules (felixa_fem)
and the checker's adjustments of what a model proposes (fem_adapter.guard_ai) apply to the model's answers as they do in the app.
A stage that follows a message that is not classified was worked out without it: `unclassified_before` says how many there were."""
from __future__ import annotations
import argparse, asyncio, contextlib, csv, hashlib, ipaddress, json, os, socket, sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

import httpx

from . import callers, dem_ai, escalation_ai, fem_adapter, hints, tension_ai, tracks_ai
from . import felixa_fem
from .felixa_fem import dem

# ---- the labels -------------------------------------------------------------------------------------------------------------------------------------------------------------------------
# PROPOSED definitions. A study run is refused until the study owner approves them and DEFINITIONS_APPROVED is set to True.
DEFINITIONS_APPROVED = False
DEFINITIONS = {
    "tension": "yes when the message itself shows that someone is on edge or that the mood is cooling: worry or hurt, irritation, a veiled dig or sulky agreement, brushing the other person off, turning the talk to oneself, "
               "or asking what was meant. An open insult or threat on its own does not count; the escalation stage records it.",
    "de_escalation": "yes when the message itself tries to calm a tense moment: it listens, acknowledges the other person's feeling, apologises or repairs, proposes a pause or next step, or goes along with a request to stop. "
                     "It counts only when there is tension to calm, and never when the same message also attacks someone.",
}
NOT_CLASSIFIED = "not classified"
CONTEXT = 12                     # earlier messages the model sees in front of the current one
TENSION_PROMPT = "v2"
CALL_GUARD = 180.0
COLUMNS = ("message", "id", "time", "speaker", "status", "reason", "tension", "de_escalation", "escalation_stage", "unclassified_before", "text_cut",
           "repair_result", "repair_available_at_message", "repair_available_at_time", "repair_settled_by")


class StudyError(Exception):
    """The run cannot start: the message says why in plain words."""


# ---- the input --------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _when(value: str, row: int) -> datetime:
    try: t = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError: raise StudyError(f"Row {row}: the time is not ISO 8601.") from None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def load(path: Path) -> list[dict]:
    """The messages of the file in the shape the engine's passes take (i, label, text ...). Time order is required, never made by sorting."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f)
        if not {"time", "speaker", "text"} <= set(rows.fieldnames or ()): raise StudyError("The file needs the columns time, speaker and text.")
        out: list[dict] = []; labels: dict[str, str] = {}; ids: set[str] = set(); last: datetime | None = None
        for row, r in enumerate(rows, 2):
            t = _when(r["time"] or "", row); who = (r["speaker"] or "").strip(); mid = (r.get("id") or "").strip() or f"M{len(out) + 1}"; reply = (r.get("reply_to") or "").strip() or None
            if not who: raise StudyError(f"Row {row}: the speaker is empty.")
            if last and t < last: raise StudyError(f"Row {row}: the time is earlier than the row before it. Put the rows in time order.")
            if mid in ids: raise StudyError(f"Row {row}: the id is used twice.")
            if reply and reply not in ids: raise StudyError(f"Row {row}: reply_to names no earlier message.")
            last = t; ids.add(mid)
            out.append({"i": len(out) + 1, "label": labels.setdefault(who, f"P{len(labels) + 1}"), "text": r["text"] or "", "t": t.timestamp(), "time": t.isoformat(), "src_id": mid, "reply_to": reply,
                        "hand": False, "pasted": False, "contact": False, "block": False})
    return out


# ---- one message, one pass --------------------------------------------------------------------------------------------------------------------------------------------------------------

def passes() -> dict[str, tuple]:
    """name -> (instructions, answer shape, the list key of one entry, the pass's own validator)."""
    return {"escalation": (escalation_ai.system_prompt(), escalation_ai.SCHEMA, "e", escalation_ai.validate),
            "tension": (tension_ai.system_prompt(TENSION_PROMPT), tension_ai.SCHEMA, "t", tension_ai.validate),
            "de_escalation": (dem_ai.system_prompt(), dem_ai.SCHEMA, "d", dem_ai.validate)}


def _complete(name: str, e: Any) -> bool:
    """One mark of an entry has every field it needs. The app's validators fill a missing field with a guess; study mode does not."""
    if not isinstance(e, dict): return False
    if name == "escalation": return type(e.get("i")) is int and 0 <= e["i"] <= 3 and e.get("s") in escalation_ai.D.STANCES
    if name == "de_escalation": return e.get("s") in dem_ai.STANCES
    return type(e.get("k")) is int and 1 <= e["k"] <= 3


async def ask(seen: Sequence[Mapping], name: str, spec: tuple, caller: Any, model: str) -> tuple[list | None, str | None]:
    """The model's proposals for the LAST message of `seen`, or (None, reason). `seen` ends at that message, so nothing later can be in the prompt."""
    system, schema, key, validate = spec; k = len(seen) - 1; n = seen[k]["i"]; done: dict = {}
    win = {"read": [k], "shown": list(range(max(0, k - CONTEXT), k + 1))}
    user = tracks_ai.user_prompt(escalation_ai._label_lines(seen, win), n, n)

    async def call(s: str, u: str, m: str, sc: dict | None) -> Any:
        text, meta = await caller(s, u, m, sc); done.update(meta or {}); return text, meta
    a = await callers.ask_json(call, model, system, user, schema, CALL_GUARD)
    if not a.ok: return None, a.code or a.reason
    if done.get("done_reason") == "length": return None, "answer_cut_off"
    v = a.value
    if not isinstance(v, dict) or type(v.get("seen")) is not int or v["seen"] < n or not isinstance(v.get("r"), list): return None, "wrong_shape"
    mine = [x for x in v["r"] if isinstance(x, dict) and x.get("n") == n]
    if len(mine) != 1 or not isinstance(mine[0].get(key), list): return None, "no_entry_for_message"
    if len(mine[0][key]) > 3 or not all(_complete(name, e) for e in mine[0][key]): return None, "incomplete_mark"
    stats: Counter = Counter()
    read, found = validate({"seen": v["seen"], "r": mine}, [n], {m["label"]: m["label"] for m in seen}, stats)
    if n not in read or stats["rejected_unknown_code"] or stats["rejected_bad_item"] or stats["rejected_bad_strength"]: return None, "invalid_mark"
    return found, None


# ---- the whole chat ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

async def classify(prepared: Sequence[Mapping], caller: Any, model: str) -> list[dict]:
    """One row per message (COLUMNS), in order."""
    specs = passes(); rows: list[dict] = []; esc: list = []; rungs: list = []; failed: set[int] = set()
    who = {m["i"]: m["label"] for m in prepared}; when = {m["i"]: m["time"] for m in prepared}; waiting: dict[int, dict] = {}
    for k, m in enumerate(prepared):
        seen = list(prepared[:k + 1]); n = m["i"]; got: dict[str, list] = {}; why: list[str] = []
        if not m["text"].strip(): why.append("the message has no text")
        else:
            for name, spec in specs.items():
                found, reason = await ask(seen, name, spec, caller, model)
                if reason: why.append(f"{name}: {reason}")
                else: got[name] = found
        row = dict.fromkeys(COLUMNS, ""); rows.append(row)
        row.update(message=n, id=m["src_id"], time=m["time"], speaker=m["label"], unclassified_before=len(failed), text_cut="yes" if len(" ".join(m["text"].split())) > hints.SHOWN_CHARS else "no")
        if why:
            failed.add(n)
            row.update(status=NOT_CLASSIFIED, reason="; ".join(why), tension=NOT_CLASSIFIED, de_escalation=NOT_CLASSIFIED, escalation_stage=NOT_CLASSIFIED, repair_result=NOT_CLASSIFIED)
        else:
            esc += got["escalation"]; rungs += got["de_escalation"]
        msgs = fem_adapter.fem_messages(seen)
        fem = felixa_fem.analyze([{a: b for a, b in x.items() if not a.startswith("_")} for x in msgs], fem_adapter.guard_ai(esc, msgs), None, order_fallback=True)
        exchange = next((x for x in fem["exchange_results"] if n in x["ns"]), None)
        harm = {int(e["n"]): e for e in fem["events"] if e["kind"] == "harm"}
        if not why:
            stage = next((int(b["stage"]) for b in ((exchange or {}).get("loud") or {}).get("by_message") or [] if int(b["n"]) == n), None)
            mine = [r["rung"] for r in got["de_escalation"]]
            if any(x["mark"] == "G" and int(x["n"]) == n for x in fem["marks"]): mine.append("R3")          # the escalation pass saw a calming attempt: the app's DEM counts it as repair
            calming = bool(mine) and n not in harm
            row.update(status="classified", tension="yes" if got["tension"] else "no", de_escalation="yes" if calming else "no", escalation_stage=NOT_CLASSIFIED if stage is None else f"S{stage}")
            if calming and set(mine) & {"R2", "R3", "R4"}:
                waiting[n] = {"n": n, "to": next((r.get("to") for r in got["de_escalation"] if r.get("to")), None), "only_r3": set(mine) == {"R3"}}
                row["repair_result"] = "open"
            else: row["repair_result"] = "no repair"
        _settle(waiting, rows, fem, who, when, harm, failed)
    _close(waiting, rows, when)
    return rows


def _done(row: dict, result: str, at: int, when: Mapping[int, str], by: str) -> None:
    row.update(repair_result=result, repair_available_at_message=at, repair_available_at_time=when[at], repair_settled_by=by)


def _settle(waiting: dict, rows: list, fem: Mapping, who: Mapping, when: Mapping, harm: Mapping, failed: set) -> None:
    """Fixes every open repair the newest message settles (felixa_fem.dem's own test of who answered and how). A fixed result never changes again."""
    now = rows[-1]["message"]
    for n in sorted(waiting):
        if n not in waiting or n == now: continue
        h = waiting[n]; ex = next((x for x in fem["exchange_results"] if n in x["ns"]), None)
        if not ex: continue
        ns = [int(x) for x in ex["ns"]]; events = [e for e in fem["events"] if e["kind"] == "harm" and e["n"] in set(ns)]
        in_conflict = {e.get("speaker") for e in events} | {e.get("target") for e in events}; in_conflict.discard(None)
        third = who[n] not in in_conflict; later = [x for x in ns if x > n]
        verdict, answer = dem._reply(h, ns, who, harm, in_conflict)
        if third: settled = len(later) >= 2; read = later[:2]
        else: settled = answer is not None or len(later) >= dem.ANSWER; read = [answer] if answer is not None else []
        if not settled: continue
        row = rows[n - 1]; del waiting[n]
        if failed & set(read): _done(row, NOT_CLASSIFIED, now, when, "a reply that is not classified"); continue
        _done(row, verdict, now, when, "reply" if verdict != "unanswered" else "no reply in the answer window")
        if verdict == "accepted" and answer in waiting and waiting[answer]["only_r3"]:          # a thank-you that answers a repair is its answer, not a repair of its own
            del waiting[answer]; rows[answer - 1]["repair_result"] = f"answer to the repair at message {n}"


def _close(waiting: dict, rows: list, when: Mapping) -> None:
    """The record ended before the answer window did."""
    for n in sorted(waiting): _done(rows[n - 1], "unanswered", rows[-1]["message"], when, "the record ended")
    waiting.clear()


# ---- this computer only -----------------------------------------------------------------------------------------------------------------------------------------------------------------

def _loopback(host: str) -> bool:
    if host == "localhost": return True
    try: return ipaddress.ip_address(host.split("%")[0]).is_loopback
    except ValueError: return False


@contextlib.contextmanager
def offline():
    """For the length of the run, this process cannot open a connection to any other computer."""
    real, real_ex = socket.socket.connect, socket.socket.connect_ex

    def check(sock: socket.socket, address: Any) -> None:
        if sock.family in (socket.AF_INET, socket.AF_INET6) and not _loopback(str(address[0])): raise OSError("study mode is offline: a connection outside this computer was blocked")

    def connect(sock, address): check(sock, address); return real(sock, address)

    def connect_ex(sock, address): check(sock, address); return real_ex(sock, address)
    socket.socket.connect, socket.socket.connect_ex = connect, connect_ex
    try: yield
    finally: socket.socket.connect, socket.socket.connect_ex = real, real_ex


def local_model(model: str) -> dict:
    """The exact model about to be used, asked of the local Ollama. Refuses a server elsewhere and a model that Ollama runs in its cloud."""
    if os.getenv("PTB_ALLOW_REMOTE_OLLAMA", "").strip() == "1": raise StudyError("Unset PTB_ALLOW_REMOTE_OLLAMA: study mode uses the model on this computer only.")
    if os.getenv("CF_OLLAMA_HOST"): raise StudyError("Unset CF_OLLAMA_HOST: it forwards the local address to another computer.")
    if model.endswith((":cloud", "-cloud")): raise StudyError("That model runs in the cloud. Choose a model stored on this computer.")
    try:
        base = callers.ollama_base()
        with httpx.Client(timeout=10, trust_env=False, transport=callers._SYNC_TRANSPORT) as c:
            tags = c.get(base + "/api/tags").raise_for_status().json()["models"]
            show = c.post(base + "/api/show", json={"model": model}).raise_for_status().json()
            version = c.get(base + "/api/version").raise_for_status().json().get("version")
    except callers.LlmError: raise StudyError("Ollama is set to another computer. Study mode uses the Ollama on this computer only.") from None
    except (httpx.HTTPError, ValueError, KeyError, OSError): raise StudyError(f"The local Ollama does not answer for {model}. Start Ollama and check the model is installed.") from None
    mine = next((m for m in tags if m.get("name") in (model, model + ":latest")), None)
    if not mine: raise StudyError(f"{model} is not installed in the local Ollama.")
    if any(x.get(key) for x in (mine, show) for key in ("remote_host", "remote_model")): raise StudyError("That model runs in the cloud. Choose a model stored on this computer.")
    return {"name": mine["name"], "digest": mine.get("digest"), "details": show.get("details"), "ollama_version": version, "url": base}


def _sha(text: str) -> str: return hashlib.sha256(text.encode("utf-8")).hexdigest()


def summary(rows: Sequence[Mapping]) -> dict:
    done = sum(1 for r in rows if r["status"] == "classified")
    return {"messages": len(rows), "classified": done, "not_classified": len(rows) - done, "reasons": dict(Counter(x for r in rows if r["reason"] for x in r["reason"].split("; ")))}


def run(chat: Path, model: str, out: Path) -> dict:
    """Reads `chat`, writes labels.csv and run.json into the new or empty folder `out`, returns the counts."""
    if not DEFINITIONS_APPROVED: raise StudyError("The label definitions are not approved yet, so study mode does not run.")
    out = Path(out)
    if out.exists() and any(out.iterdir()): raise StudyError("The output folder is not empty. Choose a new one.")
    prepared = load(Path(chat))
    with offline():
        info = local_model(model); caller = callers.OllamaCaller(); started = datetime.now(timezone.utc).isoformat()
        rows = asyncio.run(classify(prepared, caller, info["name"]))
        after = local_model(model)
    counts = summary(rows)
    log = {"mode": "study", "started": started, "finished": datetime.now(timezone.utc).isoformat(), "input_sha256": hashlib.sha256(Path(chat).read_bytes()).hexdigest(),
           "model": info, "model_unchanged_during_run": after["digest"] == info["digest"], "cloud_reader": "off", "word_rule_fallback": "off",
           "settings": {"temperature": 0, "seed": caller.seed, "num_ctx": caller.num_ctx, "num_predict": caller.num_predict, "read_timeout_seconds": caller.read, "format": "json", "earlier_messages_shown": CONTEXT,
                        "characters_shown_per_message": hints.SHOWN_CHARS, "retries": 0, "calls_per_message": len(passes()), "tension_prompt": TENSION_PROMPT, "answer_window_messages": dem.ANSWER},
           "versions": {"stage_rules": felixa_fem.VERSION, "repair_rules": dem.VERSION, "prompt_sha256": {k: _sha(v[0]) for k, v in passes().items()}},
           "definitions": DEFINITIONS, "counts": counts}
    out.mkdir(parents=True, exist_ok=True, mode=0o700)
    with open(out / "labels.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLUMNS); w.writeheader(); w.writerows({k: ("'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v) for k, v in r.items()} for r in rows)          # a spreadsheet must not run an id as a formula
    (out / "run.json").write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8")
    return counts


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="study_mode", description="Label a chat for the study, offline, one message at a time.")
    p.add_argument("chat", type=Path); p.add_argument("--model", required=True, help="a model installed in the local Ollama"); p.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    try: c = run(a.chat, a.model, a.out)
    except (StudyError, OSError) as e: print(e, file=sys.stderr); return 2
    print(f"{c['classified']} of {c['messages']} messages classified, {c['not_classified']} not classified.")
    for reason, n in sorted(c["reasons"].items()): print(f"  {n} x {reason}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
