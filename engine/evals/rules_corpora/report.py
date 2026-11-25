"""Counts what a change of the reading rules did on the two corpora, from two harness outputs (the code before and the code after).
usage: python report.py benign <old.json> <new.json>     the benign corpus: new hard alarms (a message the new code reads as hostile that the old code did not)
       python report.py hostile <old.json> <new.json>    the hostile corpus: messages the new code reads as weaker than the old code (a miss to look at), and stronger
A hard alarm is an endorsed ESC-01/02/03/04/10 candidate, a tab band of 2 or more, or a stage above S0 (the harness runs each message as the reply in a three-message exchange)."""
import json, sys, collections, pathlib
HERE = pathlib.Path(__file__).parent
HARD = {"ESC-01", "ESC-02", "ESC-03", "ESC-04", "ESC-10"}
stage = lambda r: (r.get("pipe") or {}).get("stage", "S0")
def hard(r): return any(c["stance"] == "endorsed" and c["codes"][0] in HARD for c in r["rc"]) or r["rw"]["band"] >= 2 or stage(r) != "S0"
rank = lambda r: (("S0", "S1", "S2", "S3", "S4").index(stage(r)), r["rw"]["band"])
kind, old, new = sys.argv[1], json.load(open(sys.argv[2])), json.load(open(sys.argv[3]))
if kind == "benign":
    meta = json.load(open(HERE / "benign_c.json"))
    rows = [(m, a, b) for m, a, b in zip(meta, old, new) if not m["fam"].startswith("t_")]            # the "t_" families are the hostile-core templates (a hostile phrase in several wrappers): they are meant to alarm
    al = [(m, a, b) for m, a, b in rows if hard(b) and not hard(a)]
    print(f"{len(rows)} benign messages; new hard alarms {len(al)} ({sum(stage(b) == 'S1' for m, a, b in al)} at S1, {sum(stage(b) not in ('S0', 'S1') for m, a, b in al)} at S2 or more); new 'disagree' {sum(1 for m, a, b in rows if b['rw']['stance'] == 'disagree' and a['rw']['stance'] != 'disagree')}")
    print("by family:", collections.Counter(m["fam"] for m, a, b in al).most_common(12))
    seen = set()
    for m, a, b in al:
        if m["var"] == "base" and b["t"] not in seen: seen.add(b["t"]); print(f"  [{m['fam']}] {b['t'][:100]!r} -> {stage(b)}, band {b['rw']['band']}")
else:
    hs = json.load(open(HERE / "hostile_d.json"))
    weak = [(x, a, b) for x, a, b in zip(hs, old, new) if (hard(a) and not hard(b)) or rank(b) < rank(a)]
    print(f"{len(hs)} hostile messages; the new code reads {len(weak)} as weaker than the old code and {sum(rank(b) > rank(a) for x, a, b in zip(hs, old, new))} as stronger; not caught at all by the new code: {sum(not hard(b) for x, a, b in zip(hs, old, new))}")
    for x, a, b in weak: print(f"  [{x['kind']}] {x['t'][:100]!r}: stage {stage(a)} band {a['rw']['band']} -> stage {stage(b)} band {b['rw']['band']}")
