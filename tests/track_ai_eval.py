"""Measures the AI reading of the tracks on labelled chats: the SAME code the app runs (tracks_ai.make_windows, system_prompt, ask_window, validate, and tracks.build for the direction), with the real engine you name.

  python tests/track_ai_eval.py tests/track_ai_sets/dev2.json --engine claude_cli --model haiku
  python tests/track_ai_eval.py yourchats.json --engine ollama --model qwen2.5:32b -v

A set is {"chats": [{"id": "...", "messages": [{"n": 1, "who": "Sam", "text": "...", "gold": ["conflict", ...]}]}]}  (gold = the tracks the message shows; none = an empty list).
Per track it prints precision, recall, F1 and the false alarms per 100 messages that show nothing (so a number does not depend on how common the wording is in the set), with the 95 percent interval of the recall, for the AI
and, next to it, for the word rules on the same messages. Then the direction (rose, fell, steady, too few) the AI gives for each chat against the one the gold labels give.

It SENDS the text of the set to the engine you name (the app's own masking and set-aside rules apply), and -v and --out print and write the text of the messages. So: MADE-UP CHATS ONLY. Never a real chat.
Several hundred messages per track are needed before a percentage means much; a number measured on chats the prompt was tuned on says nothing about other chats; and labels made by a program are not labels made by people."""
from __future__ import annotations
import argparse, asyncio, json, statistics, sys, time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server")); sys.path.insert(0, str(Path(__file__).resolve().parent))
from ptb_app import callers, config, pipeline, tracks as T, tracks_ai as A  # noqa: E402
from track_eval import wilson  # noqa: E402


def load(path: str) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))["chats"]


def prepare(chat: dict) -> list[dict]:
    return pipeline.prepare([{"n": m["n"], "who": m["who"], "text": m["text"], "t": None} for m in chat["messages"]])


async def read_chat(prepared, caller, model, keys, system, size, lead, engine, sem, log) -> dict:
    """What the AI says about one chat: {read: message numbers, conf: {(track, n): confidence}, failed: windows that gave nothing, reasons}. Every mark is kept with its confidence: the threshold is applied afterwards."""
    wins = A.make_windows(prepared, size=size, lead=lead, budget=A.CHARS.get(engine, 14000)); out = {"read": set(), "conf": {}, "failed": 0, "windows": len(wins), "reasons": Counter(), "secs": []}

    async def one(win):
        async with sem:
            conf: dict = {}; t0 = time.monotonic()
            got, reason, code, _stats = await A.ask_window(prepared, win, caller, model, keys, system, conf=conf); out["secs"].append(time.monotonic() - t0)
            if reason is None: out["read"] |= got["read"]; out["conf"].update(conf)
            else: out["failed"] += 1; out["reasons"][reason] += 1; log(f"  a window failed: {reason} {code or ''}")
    await asyncio.gather(*(one(w) for w in wins))
    return out


def metrics(rows, key, test) -> dict:
    """rows: [(gold set, predicted-by-this-reader as a function of key)]. test(row) -> bool for the reader."""
    tp = fp = fn = tn = 0
    for r in rows:
        want = key in r["gold"]; got = test(r)
        if got and want: tp += 1
        elif got: fp += 1
        elif want: fn += 1
        else: tn += 1
    p = tp / (tp + fp) if tp + fp else None; rc = tp / (tp + fn) if tp + fn else None
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": p, "recall": rc, "f1": (2 * p * rc / (p + rc)) if p and rc else 0.0, "fpr": fp / (fp + tn) if fp + tn else None, "recall_ci": wilson(tp, tp + fn)}


def show(name, res, keys):
    print(f"\n{name}")
    print(f"  {'track':<11} {'precision':>9} {'recall':>7} {'f1':>5} {'false/100':>9}   tp  fp  fn     (95% interval of recall)")
    for k in keys:
        v = res[k]; f = lambda x: "  -  " if x is None else f"{x:.2f}"
        lo, hi = v["recall_ci"]; iv = "" if lo is None else f"{lo:.2f} to {hi:.2f}"
        print(f"  {k:<11} {f(v['precision']):>9} {f(v['recall']):>7} {v['f1']:>5.2f} {('-' if v['fpr'] is None else format(100 * v['fpr'], '.1f')):>9}  {v['tp']:>3} {v['fp']:>3} {v['fn']:>3}     {iv}")


def direction_table(chats, per_chat, keys, prepared_of):
    """The direction of each track in each chat from the AI's marks, from the gold marks and from the word rules, against the gold one. Only chats where the gold direction is not "too_few" count for the rate."""
    print("\nThe direction along each chat (AI against the gold labels; the word rules for comparison)")
    print(f"  {'track':<11} {'chats':>5} {'AI right':>9} {'rules right':>12}   (chats where the gold labels give a direction)")
    total_ai = total_rules = total = 0
    for k in keys:
        n = ok_ai = ok_rules = 0
        for chat in chats:
            prepared = prepared_of[chat["id"]]; res = per_chat[chat["id"]]; gold = {m["n"] for m in chat["messages"] if k in m["gold"]}
            ai = {n_ for (kk, n_), c in res["conf"].items() if kk == k and c >= A.MIN_CONFIDENCE}
            g = T.build(prepared, [k], ai={"read": res["read"], "marks": {k: gold}})[0]["direction"]
            if g == "too_few": continue
            a = T.build(prepared, [k], ai={"read": res["read"], "marks": {k: ai}})[0]["direction"]; r = T.build(prepared, [k])[0]["direction"]
            n += 1; ok_ai += a == g; ok_rules += r == g
        print(f"  {k:<11} {n:>5} {('-' if not n else format(ok_ai / n, '.2f')):>9} {('-' if not n else format(ok_rules / n, '.2f')):>12}")
        total += n; total_ai += ok_ai; total_rules += ok_rules
    if total: print(f"  {'all':<11} {total:>5} {total_ai / total:>9.2f} {total_rules / total:>12.2f}")


async def main_async(a) -> int:
    chats = load(a.set)
    if a.limit_chats: chats = chats[:a.limit_chats]
    keys = [k for k in T.KEYS if k in (a.keys.split(",") if a.keys else T.KEYS)]
    model = a.model or {"claude_cli": config.CLAUDE_CLI_DEFAULT_MODEL, "anthropic": config.ANTHROPIC_DEFAULT_MODEL, "openai": config.OPENAI_DEFAULT_MODEL, "ollama": callers.default_ollama_model(callers.ollama_models() or [])}[a.engine]
    caller = callers.make_caller(a.engine)
    if a.thinking and hasattr(caller, "with_thinking"): caller = caller.with_thinking(a.thinking)             # the Claude command with a hidden-thinking budget (the app runs its reading calls with none)
    system = Path(a.system_file).read_text(encoding="utf-8") if a.system_file else A.system_prompt(keys)
    A.MIN_CONFIDENCE = 1                                                    # every mark is kept with its confidence here; the threshold is applied below
    par = a.parallel or config.ai_parallel(a.engine); sem = asyncio.Semaphore(par); log = (lambda s: print(s, file=sys.stderr, flush=True)) if a.verbose else (lambda s: None)
    prepared_of = {c["id"]: prepare(c) for c in chats}; per_chat: dict[str, dict] = {}; t0 = time.monotonic(); n_msgs = sum(len(c["messages"]) for c in chats)
    print(f"{a.set}: {len(chats)} chats, {n_msgs} messages; engine {a.engine} {model}; window {a.window}, lead {a.lead}, {par} calls at once; tracks {','.join(keys)}", flush=True)

    async def one(chat):
        per_chat[chat["id"]] = await read_chat(prepared_of[chat["id"]], caller, model, keys, system, a.window, a.lead, a.engine, sem, log); log(f"{chat['id']} read ({len(per_chat)}/{len(chats)})")
    await asyncio.gather(*(one(c) for c in chats))
    secs = [s for r in per_chat.values() for s in r["secs"]]
    print(f"read in {time.monotonic() - t0:.0f} s; {len(secs)} calls, {statistics.median(secs):.1f} s each (median), {sum(r['failed'] for r in per_chat.values())} windows failed {dict(sum((r['reasons'] for r in per_chat.values()), Counter()))}", flush=True)
    rows = []
    for chat in chats:
        res = per_chat[chat["id"]]; by_n = {m["i"]: m for m in prepared_of[chat["id"]]}
        for m in chat["messages"]:
            p = by_n[m["n"]]
            if not A.readable(p) or m["n"] not in res["read"]: continue                                 # set aside, or the AI did not read it: not counted
            rules = T.read_message(m["text"])
            rows.append({"chat": chat["id"], "n": m["n"], "text": m["text"], "gold": set(m["gold"]), "unsure": set(m.get("unsure") or ()), "votes": m.get("votes") or {}, "by": [set(x) for x in (m.get("by") or ())], "conf": {k: res["conf"].get((k, m["n"]), 0) for k in keys}, "rules": rules})
    skipped = n_msgs - len(rows); print(f"{len(rows)} messages counted ({skipped} not: set aside by the hand-off screen, or not read by the AI)")
    for thr in (1, 2, 3):
        show(f"The AI, a mark counts at confidence {thr} or more" + ("   <- what the app uses" if thr == 2 else ""), {k: metrics(rows, k, lambda r, k=k, thr=thr: r["conf"][k] >= thr) for k in keys}, keys)
    show("The word rules on the same messages", {k: metrics(rows, k, lambda r, k=k: r["rules"][k]) for k in keys}, keys)
    show("The AI (confidence 2 or more) or the word rules", {k: metrics(rows, k, lambda r, k=k: r["conf"][k] >= 2 or r["rules"][k]) for k in keys}, keys)
    unanimous = [r for r in rows if all((r["votes"].get(k, 0) in (0, 3)) for k in keys)] if rows and rows[0]["votes"] else []
    if unanimous:
        print(f"\nOnly the {len(unanimous)} messages on which all three labelers agreed on every track")
        show("The AI (confidence 2 or more)", {k: metrics(unanimous, k, lambda r, k=k: r["conf"][k] >= 2) for k in keys}, keys)
    pairs = [r for r in rows if len(r["by"]) == 3]
    if pairs:
        print("\nThe AI against ONE labeler at a time, next to one labeler against another (F1 of the same track; the ceiling for one reader is how well two independent labelers agree)")
        print(f"  {'track':<11} {'AI vs labeler':>13} {'labeler vs labeler':>19}")
        for k in keys:
            def f1(pred, ref):
                tp = sum(1 for x in pairs if pred(x) and ref(x)); fp = sum(1 for x in pairs if pred(x) and not ref(x)); fn = sum(1 for x in pairs if not pred(x) and ref(x))
                return 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None
            ai = [f1(lambda x, k=k: x["conf"][k] >= 2, lambda x, j=j, k=k: k in x["by"][j]) for j in range(3)]
            ll = [f1(lambda x, i=i, k=k: k in x["by"][i], lambda x, j=j, k=k: k in x["by"][j]) for i in range(3) for j in range(3) if i != j]
            m = lambda v: None if not [y for y in v if y is not None] else sum(y for y in v if y is not None) / len([y for y in v if y is not None])
            fmt = lambda v: "   -  " if v is None else f"{v:.2f}"
            print(f"  {k:<11} {fmt(m(ai)):>13} {fmt(m(ll)):>19}")
    if a.direction: direction_table(chats, per_chat, keys, prepared_of)
    if a.verbose:
        for k in keys:
            print(f"\n--- {k}: what the AI got wrong (confidence 2 or more); gold vs AI")
            for r in rows:
                got = r["conf"][k] >= 2; want = k in r["gold"]
                if got != want: print(f"  {'MISSED ' if want else 'FALSE  '} votes {r['votes'].get(k, '-')} c={r['conf'][k]} [{r['chat']}#{r['n']}] {r['text'][:140]}")
    if a.out:
        Path(a.out).write_text(json.dumps({"args": vars(a), "model": model, "rows": [{**r, "gold": sorted(r["gold"]), "unsure": sorted(r["unsure"]), "by": [sorted(x) for x in r["by"]]} for r in rows], "calls": len(secs), "median_seconds": statistics.median(secs) if secs else None,
                                           "windows_failed": sum(r["failed"] for r in per_chat.values())}, ensure_ascii=False), encoding="utf-8")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("set", help="a JSON file of labelled chats"); ap.add_argument("--engine", default="claude_cli", choices=["claude_cli", "anthropic", "openai", "ollama"]); ap.add_argument("--model", default=None)
    ap.add_argument("--window", type=int, default=A.WINDOW); ap.add_argument("--lead", type=int, default=A.LEAD); ap.add_argument("--parallel", type=int, default=None); ap.add_argument("--keys", default=None, help="comma list; default all five")
    ap.add_argument("--system-file", default=None, help="a text file to use as the system prompt instead of the app's (for trying other wording; the numbers are then not the app's)")
    ap.add_argument("--thinking", type=int, default=0, help="hidden-thinking tokens for each call (Claude command only; 0 = off, as in the app)"); ap.add_argument("--limit-chats", type=int, default=0); ap.add_argument("--no-direction", dest="direction", action="store_false"); ap.add_argument("--out", default=None, help="write every message with its confidences to this JSON file")
    ap.add_argument("-v", "--verbose", action="store_true", help="list every miss and every false alarm"); a = ap.parse_args(argv)
    return asyncio.run(main_async(a))


if __name__ == "__main__":
    sys.exit(main())
