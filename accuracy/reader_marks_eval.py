#!/usr/bin/env python3
"""T, I, E placement for the cached reader answers of reader_prompt_eval.py (one line per variant and split).
  python3 reader_marks_eval.py ../engine baseline calibrated"""
import hashlib, json, os, sys
root = sys.argv[1]; sys.path.insert(0, f"{root}/server"); sys.path.insert(0, f"{root}/evals/fem_ai"); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reader_prompt_eval as R, marks_eval as M, fem_tune as T
def cmp(rows):
    both = [(x, y) for x, y in rows if x is not None and y is not None]; d = [y - x for x, y in both]
    return f"labelled {sum(x is not None for x, _ in rows):2d} found {len(both):2d} exact {sum(v==0 for v in d):2d} within1 {sum(abs(v)<=1 for v in d):2d} late {sum(v>0 for v in d):2d} early {sum(v<0 for v in d):2d} | engine-only {sum(1 for x, y in rows if x is None and y is not None):2d}"
S = R.sample()
for v in sys.argv[2:]:
    for sp in ("tune", "held"):
        Y, Rr = [], []
        for key, e, loud in S[sp]:
            f = os.path.join(R.CACHE, f"{v}_{hashlib.sha256((v + key).encode()).hexdigest()[:16]}.json")
            if not os.path.exists(f): continue
            c = json.load(open(f))
            if c["failed"]: continue
            m = M.marks(e["messages"], c["candidates"])
            lab = None
            for nm, cf, kf, rf in T.SETS[sp]:
                if nm == key.split(":")[0]: lab = T.J(kf)["labels"].get(key.split(":", 1)[1])
            if not m or not lab: continue
            mk = lab.get("marks") or {}; con = set(lab.get("contested") or [])
            if "mark_Y" not in con: Y.append((mk.get("Y"), m["T"]))
            if "mark_R" not in con: Rr.append((mk.get("R"), m["E"]))
        print(f"{v:11s} {sp:5s} Y~T: {cmp(Y)}   R~E: {cmp(Rr)}")
