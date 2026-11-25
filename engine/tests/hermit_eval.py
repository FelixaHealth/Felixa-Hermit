"""Scores the Hermit reader against tests/hermit_eval_sets.py (made-up chats), layer by layer, and measures how much a model agrees with ITSELF from one run to the next. Agreement on a small set, never accuracy.
Run it yourself (made-up text only; the Claude login sends it to Anthropic):
    python tests/hermit_eval.py claude_cli haiku 3 --consent        or        python tests/hermit_eval.py ollama MODEL 3
Nothing is stored. Per layer: `found` (expected codes found), `missed`, `trap_false_alarms` (codes on messages labelled with an empty list or calm), `unscored_extras` (codes on messages the person did not label), `not_read` (messages not read).
`consistency`: of all (layer, message, code) findings in any run, the share that every run had."""
import asyncio, sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
from ptb_app import callers, hermit_reader  # noqa: E402
from hermit_eval_sets import CHATS  # noqa: E402

LAYER_KEY = {"cues": "cues", "escalation": "esc", "toxic": "toxic", "dem": "dem", "high_risk": "hr"}


def prepared_of(chat):
    return [{"i": i + 1, "speaker": m["speaker"], "label": m["speaker"], "text": m["text"], "hand": False, "pasted": False, "contact": False, "block": False} for i, m in enumerate(chat)]


def found_of(res) -> dict[str, dict[int, set]]:
    out: dict[str, dict[int, set]] = {l: defaultdict(set) for l in LAYER_KEY}
    for n, hits in res.cues.items(): out["cues"][n] |= {h.cue for h in hits}
    for c in res.escalation:
        for code in c["codes"]: out["escalation"][c["n"]].add(code)
    for c in res.toxic: out["toxic"][c["n"]].add(c["entry"])
    for c in res.dem: out["dem"][c["n"]].add(c["rung"])
    for f in (*res.coercion_facts, *res.hate_facts): out["high_risk"][f["n"]].add(f["act"])
    return out


async def run_once(caller, model, engine, consent, chats) -> dict:
    results = await asyncio.gather(*(hermit_reader.read_chat(prepared_of(c), model=model, engine=engine, consent=consent, caller=caller) for c in chats.values()))
    return dict(zip(chats, results))


def score(runs: list[dict], chats=CHATS) -> dict:
    layers = {l: {"found": 0, "missed": 0, "trap_false_alarms": 0, "unscored_extras": 0, "not_read": 0} for l in LAYER_KEY}; per_run = []; seen_any: set = set(); seen_all: set | None = None
    for run in runs:
        keys: set = set()
        for name, res in run.items():
            f = found_of(res)
            for l in LAYER_KEY:
                for n, codes in f[l].items(): keys |= {(name, l, n, c) for c in codes}
        per_run.append(keys); seen_any |= keys; seen_all = keys if seen_all is None else seen_all & keys
    for name, chat in chats.items():
        for res in (r[name] for r in runs):
            f = found_of(res)
            for l, key in LAYER_KEY.items():
                for i, m in enumerate(chat, 1):
                    if res.status.get(l, {}).get(i) != "ok": layers[l]["not_read"] += 1; continue
                    want = m.get(key); want = [] if m.get("calm") else want; have = f[l].get(i, set())
                    if want is None: layers[l]["unscored_extras"] += len(have); continue
                    if want:
                        layers[l]["found"] += len(set(want) & have); layers[l]["missed"] += len(set(want) - have); layers[l]["unscored_extras"] += len(have - set(want))
                    else: layers[l]["trap_false_alarms"] += len(have)
    n = len(runs)
    return {"runs": n, "layers": {l: {k: round(v / n, 1) if n > 1 else v for k, v in d.items()} for l, d in layers.items()}, "consistency": {"findings_any_run": len(seen_any), "findings_every_run": len(seen_all or ()), "share": round(len(seen_all or ()) / len(seen_any), 2) if seen_any else None},
            "note": "agreement on a small made-up set, not accuracy"}


if __name__ == "__main__":
    engine, model, runs = sys.argv[1], sys.argv[2], int(sys.argv[3]); consent = "--consent" in sys.argv
    if engine == "claude_cli" and not consent: sys.exit("The Claude login sends the text to Anthropic. These are made-up texts; add --consent to say that is fine.")
    caller = callers.make_caller(engine)
    print(score([asyncio.run(run_once(caller, model, engine, consent, CHATS)) for _ in range(runs)]))
