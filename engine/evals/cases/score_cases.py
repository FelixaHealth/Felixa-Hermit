"""Score the engine runs against the expected marks in the case files. Usage: python score_cases.py <outdir with C*_on1.json etc.>
Verdict rule (fixed before the runs): MATCH = T within 1, I within 1 and stage exact; PARTIAL = two of three; MISS = one or none."""
import json, re, pathlib, sys
HERE = pathlib.Path(__file__).resolve().parent
CASES = sorted(HERE.glob("C*.json"))
tab = (HERE.parents[2] / "docs" / "PATTERNS_TIEB.md").read_text()
NAME = {m.group(1): m.group(2) for m in re.finditer(r"^\| \d+ \| (\w+) \| ([^|]+) \|", tab, re.M)}
def extract(path):
    r = json.load(open(path))
    if r.get("state") != "done": return {"error": str(r.get("error") or r)[:200]}
    res = r["result"]; f = res["fem"]
    marks = {}; D = []
    for m in f["marks"]:
        if m["mark"] == "G": D.append(m["n"])
        else: marks.setdefault(m["mark"], m["n"])
    tn = f.get("tension") or {}
    tp = sorted({(x["n"], x["kind"]) for x in (tn.get("t_react") or [])})
    peak = max([e["loud"]["peak"] for e in f["exchange_results"]] or [0])
    return dict(T=marks.get("T"), I=marks.get("I"), E=marks.get("E"), B=marks.get("B"), D=D, stage=peak, Tp=tp,
                patterns=[p["name"] for p in (res.get("patterns") or [])])
def within(a, b, k):
    if a is None and b is None: return True
    if a is None or b is None: return False
    return abs(a - b) <= k
def score(exp, got):
    if "error" in got: return None
    e = exp["expected"]
    expTp = {(n, k) for n, k in e["T_prime"]}
    gotTp = set(map(tuple, got["Tp"]))
    expTpN = {n for n, _ in expTp}
    pe = {NAME[c] for c in e["patterns"]}
    return dict(T0=got["T"] == e["T"], T1=within(got["T"], e["T"], 1), I0=got["I"] == e["I"], I1=within(got["I"], e["I"], 1),
        S0=got["stage"] == e["stage"], E0=got["E"] == e["E"], B0=got["B"] == e["B"],
        Tp_kind=len(expTp & gotTp), Tp_pos=len(expTpN & {n for n, _ in gotTp}), Tp_exp=len(expTp), Tp_extra=len({n for n, _ in gotTp} - expTpN),
        P_hit=len(pe & set(got["patterns"])), P_exp=len(pe), P_extra=len(set(got["patterns"]) - pe))
def verdict(s):
    if s is None: return "ERROR"
    k = sum([s["T1"], s["I1"], s["S0"]])
    return {3: "MATCH", 2: "PARTIAL"}.get(k, "MISS")
if __name__ == "__main__":
    out = {}
    for p in CASES:
        c = json.load(open(p)); cid = c["id"]; out[cid] = {}
        for tag in ("on1","on2","off1","off2"):
            f = pathlib.Path(f"{sys.argv[1] if len(sys.argv)>1 else 'out_runs'}/{cid}_{tag}.json")
            if not f.exists(): continue
            g = extract(f); out[cid][tag] = dict(got=g, score=score(c, g), verdict=verdict(score(c, g)))
    json.dump(out, open(HERE / "results_2026-12-01.json", "w"), indent=1)
    for cid, d in out.items():
        e = json.load(open(str(HERE / f"{cid}.json")))["expected"]
        print(cid, "EXP T", e["T"], "I", e["I"], "E", e["E"], "B", e["B"], "st", e["stage"])
        for tag, v in d.items():
            g = v["got"]
            print("  ", tag, v["verdict"], "T", g.get("T"), "I", g.get("I"), "E", g.get("E"), "B", g.get("B"), "D", g.get("D"), "st", g.get("stage"), "Tp", g.get("Tp"), "pat", g.get("patterns"))
