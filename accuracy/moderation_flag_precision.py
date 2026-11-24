#!/usr/bin/env python3
"""Flag precision from moderator decisions. Input: the 'Copy JSON' export of the Moderation window (schema felixa.moderation.decision/1).
A moderator pressing F (wrong flag) says the engine flagged a message by mistake. Any other action means the flag was at least worth acting on. 'No action' (N) is counted separately.
Per mark (T, I, E, B, HR) and per pattern code: decisions, wrong flags, share with 95% Wilson interval, and a trust mark (under 10 decisions: too small; under 30: low n).
Undone decisions are absent from the export. Records whose undo window had not passed are provisional and left out unless --include-provisional. Appeals are left out (they review a moderator, not a flag).
  python3 moderation_flag_precision.py export.json [--include-provisional]"""
import json, sys, collections
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import metrics as M
def trust(n): return "too small" if n < 10 else ("low n" if n < 30 else "ok")
def table(rows, title):
    print(f"\n{title}\n{'group':12s} {'n':>4s} {'wrong flag':>10s} {'no action':>10s} {'wrong-flag rate (95% CI)':>28s}  trust")
    for k, v in sorted(rows.items(), key=lambda kv: -kv[1]["n"]):
        lo, hi = M.wilson(v["wrong"], v["n"]); print(f"{str(k):12s} {v['n']:4d} {v['wrong']:10d} {v['none']:10d} {100*v['wrong']/v['n']:8.1f}% ({100*max(0,lo):4.1f} to {100*hi:4.1f}){'':8s} {trust(v['n'])}")
def main(path, provisional=False):
    d = json.load(open(path)); recs = d["records"] if isinstance(d, dict) else d
    keep = [r for r in recs if r.get("window") == "moderator" and (provisional or r.get("undo_window_passed"))]
    print(f"records: {len(recs)} | moderator window and final: {len(keep)} | left out: {len(recs) - len(keep)} (appeals or still inside the undo window)")
    by_mark = collections.defaultdict(lambda: {"n": 0, "wrong": 0, "none": 0}); by_pat = collections.defaultdict(lambda: {"n": 0, "wrong": 0, "none": 0})
    follow = [0, 0]
    for r in keep:
        w = bool(r.get("wrong_flag")); nn = (r.get("action") or {}).get("id") in ("none", "no_action", "noaction", "no-action")
        for tab, key in ((by_mark, r["item"].get("mark")), (by_pat, r["item"].get("pattern") or "(none)")):
            tab[key]["n"] += 1; tab[key]["wrong"] += w; tab[key]["none"] += nn
        if r.get("followed_suggestion") is not None: follow[0] += 1; follow[1] += bool(r["followed_suggestion"])
    table(by_mark, "By mark"); table(by_pat, "By pattern")
    if follow[0]: lo, hi = M.wilson(follow[1], follow[0]); print(f"\nQueue suggestion followed: {follow[1]} of {follow[0]} ({100*follow[1]/follow[0]:.0f}%, CI {100*lo:.0f} to {100*hi:.0f}). This measures the recommended action, not the flag.")
    print("\nRead as: a low wrong-flag rate means moderators rarely rejected the flag. It is not recall: the export holds only flagged items, so missed messages are invisible here.")
if __name__ == "__main__":
    if len(sys.argv) < 2: raise SystemExit(__doc__)
    main(sys.argv[1], "--include-provisional" in sys.argv)
