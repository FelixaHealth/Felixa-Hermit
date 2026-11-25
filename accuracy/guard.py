#!/usr/bin/env python3
"""One-command regression guard.
  python3 guard.py --gold data/gold_frozen.json --engine "<cmd>"            # run engine, compare with baseline.json
  python3 guard.py --gold data/gold_frozen.json --pred after_pred.json      # compare saved predictions
  python3 guard.py --gold ... --pred ... --save-baseline                    # store current numbers as the baseline
Engine command contract: it reads exchanges JSON on stdin ({id: {"messages":[{"n","who","text"}]}}) and prints
predictions JSON ({id: {"fem":[],"tem":[],"dem":int,"red":[],"black":[],"hr":[],"patterns":{}}}) on stdout.
Only the 'heldout' split counts. Exit code 1 when any metric worsens beyond its tolerance.
"""
import argparse, hashlib, json, subprocess, sys, pathlib
import metrics as M

# (path in report, direction, tolerance). direction +1: higher is better; -1: lower is better.
RULES = [
 ("fem.within1", +1, 0.02), ("fem.exact", +1, 0.02), ("fem.over", -1, 0.02), ("fem.under", -1, 0.03), ("fem.qwk", +1, 0.03),
 ("tem.within1", +1, 0.02), ("tem.over", -1, 0.02), ("tem.under", -1, 0.03), ("tem.qwk", +1, 0.03),
 ("dem.within1", +1, 0.03), ("dem.resolution.accuracy", +1, 0.03),
 ("lead.early_rate", +1, 0.03), ("false_alarms.per_100", -1, 1.0),
 ("flag_black.recall", +1, 0.0), ("flag_black.precision", +1, 0.05),
 ("flag_hr.recall", +1, 0.0), ("flag_hr.precision", +1, 0.05), ("flag_red.recall", +1, 0.03),
]

def get(d, path):
    for k in path.split("."):
        if not isinstance(d, dict) or k not in d: return None
        d = d[k]
    return d

def heldout(gold):
    return {k: v for k, v in gold.items() if v.get("split") == "heldout"}

def compare(before, after):
    rows, bad = [], 0
    for path, direction, tol in RULES:
        b, a = get(before, path), get(after, path)
        if b is None or a is None or b != b or a != a:
            rows.append((path, b, a, None, "n/a")); continue
        delta = (a - b) * direction
        status = "OK" if delta >= -tol else "WORSE"
        bad += status == "WORSE"
        rows.append((path, b, a, a - b, status + (f" (tol {tol})" if status == "WORSE" else "")))
    return rows, bad

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", required=True); ap.add_argument("--engine"); ap.add_argument("--pred")
    ap.add_argument("--baseline", default="baseline.json"); ap.add_argument("--save-baseline", action="store_true")
    ap.add_argument("--sha", default="data/gold_frozen.sha256")
    a = ap.parse_args()
    raw = pathlib.Path(a.gold).read_bytes()
    h = hashlib.sha256(raw).hexdigest()
    sp = pathlib.Path(a.sha)
    if sp.exists() and sp.read_text().strip() != h:
        sys.exit("FROZEN gold changed (sha256 mismatch). Frozen sets change only with explicit owner approval.")
    if not sp.exists(): sp.write_text(h + "\n")
    gold = heldout(json.loads(raw))
    if a.engine:
        ex = {k: {"messages": v["messages"]} for k, v in json.loads(raw).items() if k in gold}
        out = subprocess.run(a.engine, shell=True, input=json.dumps(ex), capture_output=True, text=True, check=True).stdout
        pred = json.loads(out)
    else:
        pred = json.load(open(a.pred))
    rep = M.model_report(gold, pred)
    if a.save_baseline:
        json.dump(rep, open(a.baseline, "w"), indent=1); print("baseline saved:", a.baseline); return
    before = json.load(open(a.baseline))
    rows, bad = compare(before, rep)
    w = max(len(r[0]) for r in rows)
    print(f"held-out exchanges: {rep['n_exchanges']}  (baseline {before['n_exchanges']})")
    for p, b, c, d, s in rows:
        f = lambda x: "  -  " if x is None else f"{x:7.3f}"
        print(f"{p:<{w}}  before {f(b)}  after {f(c)}  delta {f(d)}  {s}")
    print("RESULT:", "FAIL, " + str(bad) + " metric(s) worse than tolerance" if bad else "PASS")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
