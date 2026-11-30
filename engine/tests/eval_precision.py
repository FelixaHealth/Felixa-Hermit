"""Precision and recall of flags and patterns at each level of the meter, on the SYNTHETIC labelled sets (tests/eval_set.py: the set the tuning was done on, and tests/eval_heldout.py: the set that was held
out). Runnable: the word rules alone, or the real local `claude` command (Screening and In-depth) on made-up text. Nothing real is ever read: the chats are invented, and no file outside the output folder
is written. The output folder is checked to be OUTSIDE this repository (default: the scratchpad `synthetic/eval_out`, or PTB_EVAL_OUT).

    python tests/eval_precision.py --engine rules                       # no AI, seconds
    python tests/eval_precision.py --engine screening --set dev         # real claude (Haiku), about 25 seconds a chat
    python tests/eval_precision.py --engine in_depth --set heldout
    python tests/eval_precision.py --engine all --set third             # the 12 chats nothing was tuned on (tests/eval_third.py)
    python tests/eval_precision.py --engine all --set all --tag run1 --cache   # keeps the first part of each AI run so a change in the checks can be tried again without asking the AI to read again
    python tests/eval_precision.py --engine screening --set all --reader hermit --cache   # the Hermit AI reader (hermit_reader.py): the Hermit reading itself is kept too, so a change in the second look or the checks reuses the same reading

What is measured (each number is for ONE level of the meter, taking every flag, pattern and hint whose `min_level` is that level or lower):
  patterns / flags precision   of what is shown, the share that is expected or fine to see in that chat (a benign chat expects nothing, so everything shown there is a false alarm)
  patterns / flags recall      of what a careful reader would expect (each expected entry is one group: any one of its alternatives counts), the share that is shown
  false alarms on benign chats the share of benign chats that show at least one flag or pattern (the target at Level 1 and Level 2 is zero), and how many items per benign chat
The labels were written before any engine was run on the first set, and the second set was written before any tuning; they are one person's judgement on a SMALL set and they prove nothing about real chats."""
from __future__ import annotations
import argparse, asyncio, json, os, pickle, random, sys, time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "server")); sys.path.insert(0, str(HERE))

from ptb_app import ai_run, callers, categories, config, hermit_reader, levels, pipeline, verify          # noqa: E402

DEFAULT_OUT = "/private/tmp/claude-501/-Users-felixa-VitoApp/2c19c6c4-9508-41ae-bccc-75bddcead89f/scratchpad/synthetic/eval_out"
LEVELS = (1, 2, 3, 4)
START = 1_772_474_400.0                   # 2026-03-02 18:00 UTC; the chats get times so that the patterns that need them can work


# ---- the sets ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def load_sets(which: str = "all") -> list[dict]:
    """"dev" and "heldout" are the two sets of the README tables ("all" is both: 41 chats); "third" is the independent set of 12 that nothing was tuned on."""
    if which == "third":
        import eval_third
        return [dict(c) for c in eval_third.THIRD]
    import eval_set, eval_heldout
    dev = [dict(c) for c in eval_set.CHATS]; held = [dict(c) for c in eval_heldout.HELDOUT]
    return {"dev": dev, "heldout": held, "all": dev + held}[which]


def messages_of(chat: Mapping) -> list[dict]:
    """The chat as the pipeline wants it: numbered, with a name and a time (2 to 14 minutes apart, the same every run)."""
    rnd = random.Random(chat["id"]); t = START; out = []
    for i, line in enumerate(chat["lines"], 1):
        who, _, text = line.partition(": ")
        t += rnd.randint(130, 840); out.append({"n": i, "who": who.strip(), "text": text.strip(), "t": t})
    return out


def request(chat: Mapping, engine: Mapping) -> dict:
    return dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="very_sensitive", engine=dict(engine), context=dict(chat["context"]), focus_plan=categories.plan_focus(None))


# ---- one run -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def items_of(result: Mapping) -> dict:
    """What a run found, as numbers and ids only (no text): every flag, pattern and hint down to Level 4, each with its min_level, its check and where it is."""
    c = result["candidates"]; out = {"flags": [], "patterns": [], "hints": []}
    for f in c["flags"]:
        out["flags"].append({"id": f["behaviour"]["id"], "family": f["behaviour"]["family"], "min_level": f["min_level"], "confirmed": f["confirmed"], "verdict": f["check"]["verdict"], "reason": f["check"]["reason"],
                             "conf": round(f["confidence"]["value"], 3), "occ": f["occurrences"], "n": [f["first_n"], f["last_n"]], "in_context": f["in_context"]})
    for p in c["patterns"]:
        out["patterns"].append({"key": p["key"], "source": p["source"], "confidence": p["confidence"], "strength": p["strength"], "min_level": p["min_level"], "confirmed": p["confirmed"], "verdict": p["check"]["verdict"],
                                "reason": p["check"]["reason"], "reads": p.get("reads"), "span": [p["span"]["from_n"], p["span"]["to_n"]]})
    for h in c["hints"]:
        out["hints"].append({"cat": h["category_id"], "strength": h["strength"], "min_level": h["min_level"], "confirmed": h["confirmed"], "verdict": h["check"]["verdict"], "reason": h["check"]["reason"], "reads": h.get("reads"),
                             "n": [e["n"] for e in h["evidence"]]})
    s = result["summary"]
    out["meta"] = {"ai_read": s["ai_read"], "depth": s["depth"], "speed": s["speed"], "level_counts": [r["total"] for r in result["level_counts"]]}
    return out


class StageCache:
    """Keeps the first part of an AI run (what the reading, the second look and the pattern pass brought back: cue ids and numbers, never a message) so a change in the CHECKS can be tried again without asking
    the AI to read the chat again. Only used by this script, only in the output folder."""
    def __init__(self, folder: Path | None, tag: str): self.folder = folder; self.tag = tag; self.hits = 0; self.misses = 0

    def path(self, chat_id: str) -> Path: return self.folder / f"stage1_{self.tag}_{chat_id}.pkl"

    def wrap(self, chat_id: str) -> Callable:
        real = ai_run.run_ai

        async def cached(prepared, reading, caller, model, engine_key, names, **kw):
            p = self.path(chat_id) if self.folder else None
            if p is not None and p.exists():
                st = pickle.loads(p.read_bytes()); self.hits += 1
                reading.hits, reading.read_ok, reading.hits2, reading.read_ok2, reading.batches = st["hits"], st["read_ok"], st["hits2"], st["read_ok2"], st["batches"]
                return st["outcome"]
            self.misses += 1; out = await real(prepared, reading, caller, model, engine_key, names, **kw)
            if p is not None: p.write_bytes(pickle.dumps({"hits": reading.hits, "read_ok": reading.read_ok, "hits2": reading.hits2, "read_ok2": reading.read_ok2, "batches": reading.batches, "outcome": out}))
            return out
        return cached


_HERMIT_FIELDS = ("messages", "status", "cues", "dem", "toxic", "escalation", "coercion_facts", "hate_facts", "hate_confirmed", "not_read", "high_risk_complete", "notice", "coverage", "info")


class HermitCache:
    """Keeps what the Hermit reader read for one chat (codes, numbers and the words the High Risk proof quotes: made-up text only) in the output folder, so that a change AFTER the reading (the second look, the checks, TEM) is
    measured on the very same reading. Only this script uses it."""
    def __init__(self, folder: Path | None, tag: str): self.folder = folder; self.tag = tag; self.hits = 0; self.misses = 0

    def path(self, chat_id: str) -> Path: return self.folder / f"hermit_{self.tag}_{chat_id}.pkl"

    @staticmethod
    def _plain(v: Any) -> Any:
        from types import MappingProxyType
        if isinstance(v, MappingProxyType): return {k: HermitCache._plain(x) for k, x in v.items()}
        if isinstance(v, dict): return {k: HermitCache._plain(x) for k, x in v.items()}
        return v

    @staticmethod
    def _frozen(d: Mapping) -> Mapping:
        from types import MappingProxyType
        out = dict(d)
        for k in ("status", "cues", "not_read", "coverage", "info"): out[k] = MappingProxyType({a: (MappingProxyType(dict(b)) if (k == "status" and isinstance(b, Mapping)) else b) for a, b in out[k].items()})
        return out

    def wrap(self, chat_id: str) -> Callable:
        real = hermit_reader.read_chat

        async def cached(prepared, **kw):
            p = self.path(chat_id) if self.folder else None
            if p is not None and p.exists():
                self.hits += 1; return hermit_reader.HermitRead(**self._frozen(pickle.loads(p.read_bytes())))
            self.misses += 1; res = await real(prepared, **kw)
            if p is not None and res.high_risk_complete is not None: p.write_bytes(pickle.dumps({f: self._plain(getattr(res, f)) for f in _HERMIT_FIELDS}))
            return res
        return cached


def run_chat(chat: Mapping, mode: str, caller=None, model: str = "haiku", cache: StageCache | None = None, reader: str | None = None, hcache: HermitCache | None = None, backend: str = "claude_cli") -> dict:
    """Runs one chat. mode: rules | screening | in_depth. `caller` is the model (a pretend one in the tests, the real `claude` command by default). `reader` "hermit": the Hermit AI reader reads (and `hcache`, when given, keeps
    its reading). Returns items_of(...) and the seconds."""
    msgs = messages_of(chat); eng = {"key": "rules"} if mode == "rules" else {"key": backend, "model": model, "mode": mode, **({"reader": "hermit", **({"consent": True} if backend == "claude_cli" else {})} if reader == "hermit" else {})}          # backend "ollama": the local model reads, nothing leaves the machine, no consent
    if mode != "rules" and caller is None: caller = callers.make_caller(backend)
    real, real_read = ai_run.run_ai, hermit_reader.read_chat
    if cache is not None and reader != "hermit": ai_run.run_ai = cache.wrap(chat["id"])
    if hcache is not None and reader == "hermit": hermit_reader.read_chat = hcache.wrap(chat["id"])
    t0 = time.monotonic()
    try: res = pipeline.run(msgs, request(chat, eng), caller)
    finally: ai_run.run_ai = real; hermit_reader.read_chat = real_read
    out = items_of(res); out["seconds"] = round(time.monotonic() - t0, 1); out["calls"] = int(getattr(caller, "calls", 0)) if caller is not None else 0
    if reader == "hermit": out["second_look"] = {k: v for k, v in ((res.get("hermit") or {}).get("second_look") or {}).items() if k != "estimate"}
    return out


# ---- scoring -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def groups(entries: Sequence[str]) -> list[set[str]]:
    return [set(e.split("|")) for e in entries]


def fine_flag(item: Mapping, expected: Sequence[str], ok: Sequence[str]) -> bool:
    """Is this flag expected, or fine to see, in that chat? Entries are behaviour ids, or a family letter."""
    allowed = {x for e in expected for x in e.split("|")} | set(ok)
    return item["id"] in allowed or item["family"] in allowed


def fine_pattern(item: Mapping, expected: Sequence[str], ok: Sequence[str]) -> bool:
    return item["key"] in ({x for e in expected for x in e.split("|")} | set(ok))


def score_chat(chat: Mapping, found: Mapping, level: int) -> dict:
    """The counts for ONE chat at ONE level: shown/fine flags and patterns, the expected groups found, and the hints shown."""
    ex = chat["expected"]; fl = [f for f in found["flags"] if f["min_level"] <= level]; pa = [p for p in found["patterns"] if p["min_level"] <= level]; hi = [h for h in found["hints"] if h["min_level"] <= level]
    benign = bool(ex["nothing"]) and not ex["patterns"] and not ex["flags"]
    pf = sum(1 for f in fl if not benign and fine_flag(f, ex["flags"], ex["flags_ok"])); pp = sum(1 for p in pa if not benign and fine_pattern(p, ex["patterns"], ex["patterns_ok"]))
    eg_f = groups(ex["flags"]); eg_p = groups(ex["patterns"])
    return {"flags_shown": len(fl), "flags_fine": pf, "patterns_shown": len(pa), "patterns_fine": pp, "flag_groups": len(eg_f), "flag_groups_found": sum(1 for g in eg_f if any(f["id"] in g or f["family"] in g for f in fl)),
            "pattern_groups": len(eg_p), "pattern_groups_found": sum(1 for g in eg_p if any(p["key"] in g for p in pa)), "hints_shown": len(hi), "benign": benign}


def ratio(a: float, b: float) -> float | None:
    return None if not b else a / b


def summarise(chats: Sequence[Mapping], results: Mapping[str, Mapping], level: int) -> dict:
    """Precision and recall of flags and patterns over the chats, and the false alarms on the benign ones, at one level."""
    tot: Counter = Counter(); benign_n = benign_flag = benign_pat = benign_any = benign_hint = benign_items = 0; pos_any = pos_n = 0
    for c in chats:
        if c["id"] not in results: continue
        s = score_chat(c, results[c["id"]], level); tot.update({k: v for k, v in s.items() if isinstance(v, int) and not isinstance(v, bool)})
        if s["benign"]:
            benign_n += 1; benign_flag += s["flags_shown"] > 0; benign_pat += s["patterns_shown"] > 0; benign_any += (s["flags_shown"] + s["patterns_shown"]) > 0
            benign_hint += s["hints_shown"] > 0; benign_items += s["flags_shown"] + s["patterns_shown"]
        else:
            pos_n += 1; pos_any += (s["flags_shown"] + s["patterns_shown"]) > 0
    return {"level": level, "patterns_precision": ratio(tot["patterns_fine"], tot["patterns_shown"]), "patterns_recall": ratio(tot["pattern_groups_found"], tot["pattern_groups"]),
            "flags_precision": ratio(tot["flags_fine"], tot["flags_shown"]), "flags_recall": ratio(tot["flag_groups_found"], tot["flag_groups"]), "patterns_shown": tot["patterns_shown"], "flags_shown": tot["flags_shown"],
            "benign_chats": benign_n, "benign_with_flag": benign_flag, "benign_with_pattern": benign_pat, "benign_with_any": benign_any, "benign_with_hint": benign_hint,
            "benign_items_per_chat": ratio(benign_items, benign_n), "positive_chats": pos_n, "positive_with_any": pos_any}


def pct(x: float | None) -> str:
    return "n/a" if x is None else f"{100 * x:.0f}%"


def table(chats: Sequence[Mapping], results: Mapping[str, Mapping], title: str) -> str:
    rows = [summarise(chats, results, lv) for lv in LEVELS]
    out = [f"### {title}", "", "| Level | patterns precision | patterns recall | flags precision | flags recall | benign chats with a flag or pattern | items per benign chat | benign chats with a hint |", "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        nb = r["benign_chats"]; per = r["benign_items_per_chat"]; per_text = "n/a" if per is None else "%.1f" % per
        out.append(f"| {r['level']} | {pct(r['patterns_precision'])} ({r['patterns_shown']} shown) | {pct(r['patterns_recall'])} | {pct(r['flags_precision'])} ({r['flags_shown']} shown) | {pct(r['flags_recall'])} | "
                   f"{r['benign_with_any']} of {nb} | {per_text} | {r['benign_with_hint']} of {nb} |")
    return "\n".join(out)


def alarm_lines(chats: Sequence[Mapping], results: Mapping[str, Mapping], upto: int = 2) -> list[str]:
    """For each benign chat that shows something at Level `upto` or lower: what it shows and why (so the next change can aim at it)."""
    out = []
    for c in chats:
        r = results.get(c["id"])
        if not r or not c["expected"]["nothing"] or c["expected"]["patterns"] or c["expected"]["flags"]: continue
        fl = [f for f in r["flags"] if f["min_level"] <= upto]; pa = [p for p in r["patterns"] if p["min_level"] <= upto]
        if fl or pa:
            out.append(f"{c['id']}: " + ", ".join([f"{p['key']}[{p['confidence']},{p['source']},L{p['min_level']},{p['verdict']}]" for p in pa] + [f"{f['id']}[{f['conf']},L{f['min_level']},{f['verdict']}]" for f in fl]))
    return out


def misses(chats: Sequence[Mapping], results: Mapping[str, Mapping], level: int = 2) -> list[str]:
    out = []
    for c in chats:
        r = results.get(c["id"])
        if not r or c["expected"]["nothing"] and not c["expected"]["patterns"] and not c["expected"]["flags"]: continue
        s = score_chat(c, r, level)
        lost = []
        if s["pattern_groups_found"] < s["pattern_groups"]: lost.append(f"patterns {s['pattern_groups_found']}/{s['pattern_groups']}")
        if s["flag_groups_found"] < s["flag_groups"]: lost.append(f"flags {s['flag_groups_found']}/{s['flag_groups']}")
        if lost: out.append(f"{c['id']}: " + ", ".join(lost))
    return out


def export_sets(out: Path, which: str = "all") -> list[str]:
    """Writes every chat of the sets as a JSON file (the lines, the labels, what a careful reader expects, `nothing` for the look-alikes) and as a WhatsApp-style text file with times, into `<out>/sets/`.
    Only for looking at the sets outside this repository (and for reading them with a real chat parser)."""
    folder = out / "sets"; folder.mkdir(parents=True, exist_ok=True); names = []
    for c in load_sets(which):
        msgs = messages_of(c)
        (folder / f"{c['id']}.json").write_text(json.dumps({"id": c["id"], "kind": c["kind"], "split": c.get("split", "dev"), "title": c["title"], "context": c["context"], "expected": c["expected"], "messages": msgs}, indent=1, ensure_ascii=False))
        from datetime import datetime, timezone
        (folder / f"{c['id']}.txt").write_text("\n".join(f"{datetime.fromtimestamp(m['t'], timezone.utc):%d/%m/%Y, %H:%M} - {m['who']}: {m['text']}" for m in msgs) + "\n")
        names.append(c["id"])
    return names


# ---- the command ----------------------------------------------------------------------------------------------------------------------------------------------------------------------

def check_out(out: Path) -> Path:
    out = out.resolve()
    if str(out).startswith(str(REPO) + os.sep) or out == REPO: raise SystemExit(f"The output folder must be outside the repository, not {out}")
    out.mkdir(parents=True, exist_ok=True); return out


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--engine", default="rules", choices=["rules", "screening", "in_depth", "all"])
    ap.add_argument("--set", default="dev", choices=["dev", "heldout", "third", "all"], dest="which")
    ap.add_argument("--ids", default="", help="comma separated chat ids (default: the whole set)")
    ap.add_argument("--out", default=os.environ.get("PTB_EVAL_OUT") or DEFAULT_OUT)
    ap.add_argument("--tag", default="run"); ap.add_argument("--backend", default="claude_cli", choices=["claude_cli", "ollama"], help="claude_cli: Claude through the login (testing only); ollama: a local model, give it with --model (for example qwen2.5:14b)"); ap.add_argument("--model", default="haiku"); ap.add_argument("--thinking", type=int, default=None, help="hidden thinking tokens for the checks (default: the app's setting)")
    ap.add_argument("--reader", default=None, choices=["hermit"], help="hermit: the Hermit AI reader reads every message (hermit_reader.py), then the second look (hints and AI patterns) runs over what it marked")
    ap.add_argument("--cache", action="store_true", help="keep and reuse the first part of each AI run in the output folder")
    ap.add_argument("--export-sets", action="store_true", help="only write the chats and their labels as JSON and text files into <out>/sets/")
    ap.add_argument("--rationale", action="store_true", help="the checks first write one short line about what the messages show (verify.RATIONALE)")
    ap.add_argument("--no-guidance", action="store_true", help="leave the reading rules out of the check prompt (verify.GUIDANCE)")
    a = ap.parse_args(argv)
    out = check_out(Path(a.out)); chats = load_sets(a.which)
    if a.export_sets:
        names = export_sets(out, a.which); print(f"wrote {len(names)} chats to {out / 'sets'}"); return 0
    if a.ids: want = set(a.ids.split(",")); chats = [c for c in chats if c["id"] in want]
    if a.thinking is not None: config.CHECK_THINKING_TOKENS = {"screening": a.thinking, "in_depth": a.thinking}
    if a.rationale: verify.RATIONALE = True
    if a.no_guidance: verify.GUIDANCE = False
    modes = ["rules", "screening", "in_depth"] if a.engine == "all" else [a.engine]
    report = [f"# Precision run `{a.tag}`: {len(chats)} chats ({a.which}), reader {a.reader or 'old reading'}, model {a.model}, checks thinking {config.CHECK_THINKING_TOKENS}, guidance {verify.GUIDANCE}, rationale {verify.RATIONALE}", ""]
    for mode in modes:
        cache = StageCache(out if a.cache else None, f"{mode}_{a.backend}_{a.model}") if mode != "rules" else None; results: dict[str, dict] = {}; t0 = time.monotonic()
        hcache = HermitCache(out if a.cache else None, f"{mode}_{a.backend}_{a.model}") if (mode != "rules" and a.reader == "hermit") else None
        for i, c in enumerate(chats, 1):
            r = run_chat(c, mode, model=a.model, cache=cache, reader=a.reader if mode != "rules" else None, hcache=hcache, backend=a.backend); results[c["id"]] = r
            print(f"[{mode}] {i}/{len(chats)} {c['id']}: {r['seconds']}s {r['calls']} calls, levels {r['meta']['level_counts']}", flush=True)
        (out / f"results_{a.tag}_{mode}.json").write_text(json.dumps(results, indent=1))
        report += [table(chats, results, f"{mode} on {a.which} ({len(chats)} chats, {time.monotonic() - t0:.0f} s)"), ""]
        for nm, fn in (("Benign chats that show something at Level 1 or 2", lambda: alarm_lines(chats, results, 2)), ("Chats with an expected flag or pattern that is not shown at Level 2", lambda: misses(chats, results, 2))):
            lines = fn(); report += [f"**{nm}:** " + ("none" if not lines else ""), *[f"- {x}" for x in lines], ""]
        if cache is not None and a.reader != "hermit": report += [f"(stage one: {cache.hits} reused, {cache.misses} asked)", ""]
        if hcache is not None: report += [f"(Hermit reading: {hcache.hits} reused, {hcache.misses} asked)", ""]
    text = "\n".join(report); (out / f"report_{a.tag}.md").write_text(text); print("\n" + text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
