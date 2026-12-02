"""Where does T fall, with the tension layer OFF and ON, on 16 MADE-UP chats with an expected T (engine/evals/tension/chats.json). Nothing real is read: the chats were written by hand from the owner's definition of 2026-12-01.

    python tests/eval_tension.py --backend claude_cli --model haiku            # Claude (testing only): the owner's Claude login; the text goes to Anthropic, made-up text only
    python tests/eval_tension.py --backend ollama --model qwen2.5:14b          # the local model on the owner's Mac (no network); needs `ollama serve` and the model pulled
    python tests/eval_tension.py --backend fake                                # no model at all: checks that the script runs (every message calm, so OFF and ON are the same)
    python tests/eval_tension.py --backend claude_cli --only t01_irritated,t07_trigger_then_fight --out /tmp/tension.json

What is run for each chat: the Hermit reader's escalation layer and tension layer once (hermit_reader.read_chat), then FEM (the word rules and the escalation candidates the AI proposed) gives the old T. ON puts T by the rule of
felixa_fem/tension.py from the tense signals. OFF and ON share the same escalation reading, so the only difference between them is the tension layer. The cue layer, the Toxic layer, High Risk and the second look are NOT run here (they do not
decide T), so a real run of the whole app can differ a little.
What is measured (23 chats: 15 with an expected T, 8 with none; t01 to t16 test the reaction rule, t17 to t23 the action indicators):
  T exact                 the T mark is on the expected message (a chat with no expected T is right when there is no T)
  T within 1              the T mark is at most one message away from the expected one
  T present or absent     there is a T exactly when one was expected
  false T on banter, calm chats    the chats with no T that got one (banter and calm: the target is none)
  false T on hostile starts        the same for the two chats that start hostile (the old rule gives T on the first attack, shared with I; the layer does not change that)
Do not tune the prompt to these chats: they are a small set written by one person and they prove nothing about real chats."""
from __future__ import annotations
import argparse, asyncio, json, sys, time
from collections import Counter
from pathlib import Path
from typing import Any, Mapping, Sequence

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "server")); sys.path.insert(0, str(HERE))

from ptb_app import callers, fem_adapter, hermit_reader, pipeline     # noqa: E402

CHATS = REPO / "evals" / "tension" / "chats.json"
START = 1_772_474_400.0
NO_T_KINDS = ("banter", "calm")


def load(only: Sequence[str] | None = None) -> list[dict]:
    chats = json.loads(CHATS.read_text(encoding="utf-8"))["chats"]
    return [c for c in chats if not only or c["id"] in only]


def messages_of(chat: Mapping) -> list[dict]:
    """The chat as pipeline.prepare wants it: numbered, a name and a time (5 minutes apart)."""
    out = []; t = START
    for i, line in enumerate(chat["lines"], 1):
        who, _, text = line.partition(": "); t += float((chat.get("gaps") or {}).get(str(i), 300.0)); out.append({"n": i, "who": who.strip(), "text": text.strip(), "t": t})
    return out


class Calm:
    """The `fake` backend: every message calm in every layer (so the script can be run with no model)."""
    async def __call__(self, system, user, model, schema):
        import re
        nums = [int(x) for x in re.findall(r"^\[(\d+)\]", user, re.M)]; lo, hi = [int(x) for x in re.search(r"from \[(\d+)\] to \[(\d+)\]", user).groups()]; rng = [n for n in nums if lo <= n <= hi]
        key = "t" if "TENSE SIGNALS" in system else "e"
        return json.dumps({"seen": max(rng), "r": [{"n": n, key: []} for n in rng]}), {"done_reason": "stop"}


def make_caller(backend: str):
    if backend == "fake": return Calm()
    if backend == "ollama": return callers.OllamaCaller(num_ctx=8192, num_predict=900)          # as the app's Hermit route makes it
    return callers.make_caller(backend)


def run_chat(chat: Mapping, backend: str, model: str, caller: Any = None) -> dict:
    """One chat: {"id", "off": T or None, "on": T or None, "signals": [...], "read": {...}, "seconds"}. T is a 1-based message number. Never raises: a chat that could not be read says `error`."""
    t0 = time.monotonic(); prepared = pipeline.prepare(messages_of(chat)); caller = caller or make_caller(backend)
    engine = "ollama" if backend == "fake" else backend          # the fake caller goes through the engine that needs no tick; for the Claude login the tick is given here because the text is made up
    res = asyncio.run(hermit_reader.read_chat(prepared, model=model, engine=engine, consent=True, caller=caller, layers=("escalation", "tension")))
    info = hermit_reader.fem_reader_info(res, model)
    fem_off = fem_adapter.run_safe(prepared, [], None, "standard", info, True)
    if fem_off.get("status") != "read": return {"id": chat["id"], "error": "FEM did not read this chat", "off": None, "on": None}
    import copy
    fem_on = copy.deepcopy(fem_off); fem_adapter.apply_tension(fem_on, prepared, res.tension, [n for n, s in res.status.get("tension", {}).items() if s == "ok"])
    t_of = lambda f: next((m["n"] for m in f["marks"] if m["mark"] == "T"), None)
    st = res.status.get("tension", {}); cov = res.coverage.get("tension", {})
    return {"id": chat["id"], "off": t_of(fem_off), "on": t_of(fem_on), "i": next((m["n"] for m in fem_off["marks"] if m["mark"] == "I"), None), "signals": [dict(c) for c in res.tension],
            "tension_read": sum(1 for s in st.values() if s == "ok"), "tension_not_read": sum(1 for s in st.values() if s != "ok"), "reasons": dict(cov.get("reasons", {})),
            "kept_old": [p.get("kept_old") for p in fem_on["tension"]["placed"]], "via": [p.get("via") for p in fem_on["tension"]["placed"]], "actions": [f'{a["code"]}@{a["n"]}' for a in fem_on["tension"]["actions"] if a["code"] != "TA-8" and a["stands"]], "seconds": round(time.monotonic() - t0, 1)}


def score(chats: Sequence[Mapping], runs: Mapping[str, Mapping], which: str) -> dict:
    """The numbers for one setting (`which`: "off" or "on") over the chats that were read."""
    rows = [(c, runs[c["id"]]) for c in chats if c["id"] in runs and not runs[c["id"]].get("error")]
    exact = within = present = 0
    for c, r in rows:
        e, p = c["expected_t"], r[which]
        exact += p == e; present += (p is not None) == (e is not None)
        within += (p is None and e is None) or (p is not None and e is not None and abs(p - e) <= 1)
    quiet = [(c, r) for c, r in rows if c["kind"] in NO_T_KINDS]; hostile = [(c, r) for c, r in rows if c["kind"] == "hostile_start"]; wanted = [(c, r) for c, r in rows if c["expected_t"] is not None]
    return {"chats": len(rows), "t_exact": exact, "t_within_1": within, "present_or_absent_right": present,
            "exact_on_expected_t": sum(r[which] == c["expected_t"] for c, r in wanted), "chats_with_expected_t": len(wanted),
            "false_t_banter_calm": sum(r[which] is not None for c, r in quiet), "banter_calm_chats": len(quiet),
            "false_t_hostile_start": sum(r[which] is not None for c, r in hostile), "hostile_start_chats": len(hostile)}


def table(chats: Sequence[Mapping], runs: Mapping[str, Mapping]) -> str:
    lines = [f"{'chat':32} {'kind':17} {'expected':>8} {'OFF':>5} {'ON':>5}  signals"]
    for c in chats:
        r = runs.get(c["id"])
        if r is None: continue
        if r.get("error"): lines.append(f"{c['id']:32} {c['kind']:17} {str(c['expected_t']):>8}  {r['error']}"); continue
        sg = " ".join(f"{s['code'][-2:]}@{s['n']}x{s['strength']}" for s in r["signals"]) or "-"; sg += "  actions: " + (" ".join(r.get("actions") or []) or "-") + (f"  via {r['via'][0]}" if r.get("via") and r["via"][0] else "")
        lines.append(f"{c['id']:32} {c['kind']:17} {str(c['expected_t'] or '-'):>8} {str(r['off'] or '-'):>5} {str(r['on'] or '-'):>5}  {sg}" + ("" if r["tension_not_read"] == 0 else f"  (not read: {r['tension_not_read']})"))
    return "\n".join(lines)


def summary(chats: Sequence[Mapping], runs: Mapping[str, Mapping]) -> str:
    off, on = score(chats, runs, "off"), score(chats, runs, "on"); n = on["chats"]; out = [f"{'':36} {'OFF':>6} {'ON':>6}   (of {n} chats)"]
    for key, label in (("t_exact", "T exact"), ("t_within_1", "T within 1 message"), ("present_or_absent_right", "T present or absent right"), ("exact_on_expected_t", f"T exact, of the {on['chats_with_expected_t']} with an expected T"),
                       ("false_t_banter_calm", f"false T on banter and calm chats (of {on['banter_calm_chats']})"), ("false_t_hostile_start", f"T on hostile-start chats (of {on['hostile_start_chats']}; expected none)")):
        out.append(f"{label:36} {off[key]:>6} {on[key]:>6}")
    return "\n".join(out)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--backend", choices=("claude_cli", "ollama", "fake"), default="claude_cli"); ap.add_argument("--model", default=None, help="haiku for claude_cli (default), a model name such as qwen2.5:14b for ollama")
    ap.add_argument("--only", default="", help="comma-separated chat ids"); ap.add_argument("--out", default="", help="write the numbers (no chat text) to this JSON file")
    a = ap.parse_args(argv); model = a.model or ("haiku" if a.backend == "claude_cli" else ("qwen2.5:14b" if a.backend == "ollama" else "fake"))
    chats = load([x for x in a.only.split(",") if x] or None); runs: dict = {}
    if a.backend == "claude_cli" and not callers.claude_cli_available(): print("The `claude` command is not available."); return 2
    if a.backend == "ollama" and not callers.ollama_models(): print("Ollama is not running (start it with `ollama serve`)."); return 2
    for c in chats:
        try: runs[c["id"]] = run_chat(c, a.backend, model)
        except Exception as e:                                                                                  # noqa: BLE001
            runs[c["id"]] = {"id": c["id"], "error": type(e).__name__, "off": None, "on": None}
        r = runs[c["id"]]; print(f"{c['id']:32} expected {c['expected_t'] or '-':>2}  OFF {r['off'] or '-':>2}  ON {r['on'] or '-':>2}  {r.get('error', '')}", flush=True)
    print("\n" + table(chats, runs) + "\n\n" + summary(chats, runs))
    if a.out: Path(a.out).write_text(json.dumps({"backend": a.backend, "model": model, "off": score(chats, runs, "off"), "on": score(chats, runs, "on"), "runs": runs}, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
