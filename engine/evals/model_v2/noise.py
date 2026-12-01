"""The noise between two runs of the same setting: python noise.py <rundir> <tagA> <tagB>. Counts the chats where T, I, E, B, the stage, the kind of I, the quiet level or the quiet form differ between the two runs, and lists them. Same input, same code: any difference comes from the model."""
import json, pathlib, sys
from score_set import FROZEN, got_of

rundir, a, b = sys.argv[1:4]; diff = {}; n = 0
for c in FROZEN:
    pa, pb = (pathlib.Path(rundir) / f"{c['id']}_{t}.json" for t in (a, b))
    if not (pa.exists() and pb.exists()): continue
    ga, gb = got_of(c, pa), got_of(c, pb)
    if "error" in ga or "error" in gb: continue
    n += 1
    ks = [k for k in ("T", "I", "E", "B", "stage", "I_kind") if ga[k] != gb[k]] + [f"Q_{k}" for k in ("level", "form", "person") if ga["Q"][k] != gb["Q"][k]]
    if ks: diff[c["id"]] = ks
print(f"{a} vs {b}: {n} chats compared, {len(diff)} differ")
for k, v in diff.items(): print("  ", k, v)
