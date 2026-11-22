#!/usr/bin/env python3
"""Do FEM's T, I and E marks land on the right message? T = first message at S1 (tension), I = first at S2 (hostile incident), E = first at S3 (conflict feeds itself).
Offline: the repo's made-up chats, the saved qwen32b reader candidates, AI consensus marks (silver). The consensus Y mark is the first message with a sign in an exchange that later reaches S2;
the repo's scorer compares it with FEM's I mark. This script compares Y with both T and I, and R (first message at S3 or S4) with E. Same TUNE/HELD split as fem_tune.py.
  python3 marks_eval.py ../engine"""
import sys, collections
root = sys.argv[1] if len(sys.argv) > 1 else "../engine"; sys.path.insert(0, f"{root}/server"); sys.path.insert(0, f"{root}/evals/fem_ai"); sys.path.insert(0, ".")
import ai_eval as A, fem_tune as T
from ptb_app import fem_adapter
def marks(msgs, cands):
    prepared = A.E.prepared_from(msgs); r = fem_adapter.run(prepared, [], None, "standard", 2, cands, order_fallback=False)
    if r["status"] != "read": return None
    first = lambda m: min([x["n"] for x in r["marks"] if x["mark"] == m] or [None], default=None) if any(x["mark"] == m for x in r["marks"]) else None
    return {"T": first("T"), "I": first("I"), "E": first("E"), "B": first("B")}
def cmp(rows, a, b):
    """rows: (label n, engine n). exact and within-one-message among exchanges where both exist; missed = label has, engine none; extra = engine has, label none."""
    both = [(x, y) for x, y in rows if x is not None and y is not None]; missed = sum(1 for x, y in rows if x is not None and y is None); extra = sum(1 for x, y in rows if x is None and y is not None)
    d = [y - x for x, y in both]
    return f"{a:>5s} vs {b}: both {len(both):3d} exact {sum(v==0 for v in d):3d} within1 {sum(abs(v)<=1 for v in d):3d} late(+) {sum(v>0 for v in d):3d} early(-) {sum(v<0 for v in d):3d} | label only {missed:2d} engine only {extra:2d}"
def collect(split):
    out = collections.defaultdict(list); tune_texts = set().union(*[T.texts(T.J(c)) for _, c, _, _ in T.SETS["tune"]])
    for nm, c, k, r in T.SETS[split]:
        chats = T.J(c); cons = T.J(k)["labels"]; rd = T.J(r)["chats"]
        for e in chats["exchanges"]:
            if split == "held" and tuple(m["text"] for m in e["messages"]) in tune_texts: continue
            lab = cons.get(e["id"]); rc = rd.get(e["id"])
            if not lab or not rc or (rc.get("windows") and rc.get("failed_windows") == rc.get("windows")): continue
            m = marks(e["messages"], rc["candidates"])
            if not m: continue
            mk = lab.get("marks") or {}; contested = set(lab.get("contested") or [])
            if "mark_Y" not in contested: out["Y~T"].append((mk.get("Y"), m["T"])); out["Y~I"].append((mk.get("Y"), m["I"]))
            if "mark_R" not in contested: out["R~E"].append((mk.get("R"), m["E"])); out["R~B"].append((mk.get("R"), m["B"]))
    return out
if __name__ == "__main__":
    from ptb_app.felixa_fem import loud
    base = loud._stage_of
    for nm in (sys.argv[2:] or ["baseline"]):
        loud._stage_of = base if nm == "baseline" else T.VARIANTS[nm](base)
        for split in ("tune", "held"):
            o = collect(split); print(f"{nm:34s} {split:5s}", cmp(o["R~E"], "R", "E"))
