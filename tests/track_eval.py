"""Measures the word rules of the tracks on labelled lines: precision (of the messages picked, how many have the wording) and recall (of the messages that have it, how many are picked), per track.

  python tests/track_eval.py                 the two made-up sets of tests/track_sets.py (DEV, FINAL)
  python tests/track_eval.py lines.json      your own lines: a list of {"text": "...", "tracks": ["conflict", ...]} (no track = an empty list)
  python tests/track_eval.py lines.json -v   also list every miss and every false alarm

Nothing is sent anywhere. Do not put a real chat in a file for this unless the people in it agreed. Several hundred lines per track are needed before a percentage means much:
with 100 lines a single mistake moves a number by one point, and a number measured on lines the rules were tuned on says nothing about other lines."""
from __future__ import annotations
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ptb_app import tracks as T  # noqa: E402


def measure(lines, keys=T.KEYS, engine=None):
    """{track: {tp, fp, fn, tn, precision, recall, f1, low, high, misses, false_alarms}}. low/high: the 95 percent interval of the recall (Wilson), so a small set shows how little it proves."""
    out = {}
    for key in keys:
        tp = fp = fn = tn = 0; misses = []; false_alarms = []
        for text, truth in lines:
            got = T.read_message(text)[key]; want = key in truth
            if got and want: tp += 1
            elif got: fp += 1; false_alarms.append(text)
            elif want: fn += 1; misses.append(text)
            else: tn += 1
        p = tp / (tp + fp) if tp + fp else None; r = tp / (tp + fn) if tp + fn else None
        f1 = 2 * p * r / (p + r) if p and r else 0.0
        out[key] = {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": p, "recall": r, "f1": f1, "recall_interval": wilson(tp, tp + fn), "precision_interval": wilson(tp, tp + fp), "misses": misses, "false_alarms": false_alarms}
    return out


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0: return (None, None)
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round(max(0.0, (c - m) / d), 3), round(min(1.0, (c + m) / d), 3))


def table(name, lines, verbose=False):
    res = measure(lines)
    print(f"\n{name}: {len(lines)} lines")
    print(f"  {'track':<12} {'precision':>10} {'recall':>8} {'f1':>6}   tp fp fn   (95% interval of recall)")
    for k, v in res.items():
        pr = "  -" if v["precision"] is None else f"{v['precision']:.2f}"; rc = "  -" if v["recall"] is None else f"{v['recall']:.2f}"
        lo, hi = v["recall_interval"]; iv = "" if lo is None else f"{lo:.2f} to {hi:.2f}"
        print(f"  {k:<12} {pr:>10} {rc:>8} {v['f1']:>6.2f}   {v['tp']:>2} {v['fp']:>2} {v['fn']:>2}   {iv}")
        if verbose:
            for t in v["misses"]: print(f"      missed: {t}")
            for t in v["false_alarms"]: print(f"      false alarm: {t}")
    return res


def main(argv):
    verbose = "-v" in argv; paths = [a for a in argv if not a.startswith("-")]
    if paths:
        rows = json.loads(Path(paths[0]).read_text(encoding="utf-8"))
        table(paths[0], [(r["text"], set(r.get("tracks") or ())) for r in rows], verbose)
    else:
        import track_sets
        table("DEV (the rules were tuned on these)", track_sets.DEV, verbose)
        table("FINAL (not used to change the rules)", track_sets.FINAL, verbose)


if __name__ == "__main__":
    main(sys.argv[1:])
