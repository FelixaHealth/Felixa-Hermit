"""make:    python3 rater_tools.py make data/sample_unlabelled.json data/rater_sheet.csv
   merge:  python3 rater_tools.py merge data/sample_unlabelled.json rater1.csv rater2.csv [adjudicated.csv] out_gold.json
Per-message columns (rater fills): fem_stage 0-4 | tem_level 0,2,3,4,5(HR) | red 0/1 | black 0/1 | patterns (codes joined by +) | unsure 0/1
Per-exchange columns (first row of each exchange): dem_level 0-4 | resolved 0/1 | first_toxic_n (message number or blank)
Merge reports weighted kappa (rater vs rater) per field and gates at 0.60 (FEM_LABELLING_GUIDE part 4); adjudicated file wins."""
import csv, json, sys, collections
import metrics as M, split
F = ["exchange","n","who","text","fem_stage","tem_level","red","black","patterns","unsure","dem_level","resolved","first_toxic_n"]
def make(src, dst):
    d = json.load(open(src)); w = csv.writer(open(dst, "w", newline=""))
    w.writerow(F)
    for k, v in d.items():
        for m in v["messages"]: w.writerow([k, m["n"], m["who"], m["text"], "", "", "", "", "", "", "", "", ""])
def read(p):
    r = collections.defaultdict(dict)
    for row in csv.DictReader(open(p)): r[row["exchange"]][int(row["n"])] = row
    return r
def toint(x, d=None): return int(x) if str(x).strip() != "" else d
def merge(src, *files):
    out = files[-1]; raters = [read(f) for f in files[:-1]]; adj = raters[2] if len(raters) > 2 else None
    d = json.load(open(src)); gold = {}; skipped = []
    kp = {"fem_stage": [], "tem_level": [], "dem_level": []}; kb = {"fem_stage": [], "tem_level": [], "dem_level": []}
    for k, v in d.items():
        ns = sorted(m["n"] for m in v["messages"]); src_r = adj if adj and k in adj else raters[0]
        if k not in src_r: continue
        if any(src_r[k].get(n, {}).get("fem_stage", "") == "" or src_r[k].get(n, {}).get("tem_level", "") == "" for n in ns): skipped.append(k); continue          # an unfinished exchange is never read as calm
        row = lambda r: r[k][ns[0]]
        g = {"stratum": v["stratum"], "split": split.assign(k), "messages": v["messages"],
             "fem": [toint(src_r[k][n]["fem_stage"], 0) for n in ns], "tem": [toint(src_r[k][n]["tem_level"], 0) for n in ns],
             "red": [n for n in ns if src_r[k][n]["red"] == "1"], "black": [n for n in ns if src_r[k][n]["black"] == "1"],
             "hr": [n for n in ns if src_r[k][n]["tem_level"] == "5"],
             "patterns": {str(n): [c for c in src_r[k][n]["patterns"].split("+") if c] for n in ns if src_r[k][n]["patterns"]},
             "dem": toint(row(src_r)["dem_level"], 0), "resolved": row(src_r)["resolved"] == "1",
             "toxic_first": toint(row(src_r)["first_toxic_n"])}
        gold[k] = g
        if len(raters) >= 2 and k in raters[0] and k in raters[1]:
            for n in ns:
                for f in ("fem_stage", "tem_level"):
                    a, b = raters[0][k][n][f], raters[1][k][n][f]
                    if a != "" and b != "": kp[f].append(toint(a)); kb[f].append(toint(b))
            a, b = row(raters[0])["dem_level"], row(raters[1])["dem_level"]
            if a != "" and b != "": kp["dem_level"].append(toint(a)); kb["dem_level"].append(toint(b))
    json.dump(gold, open(out, "w"), indent=1, ensure_ascii=False)
    if skipped: print(f"skipped {len(skipped)} unfinished exchange(s) (blank stage): {', '.join(skipped[:8])}{' ...' if len(skipped) > 8 else ''}")
    lv = {"fem_stage": M.FEM_LV, "tem_level": M.TEM_LV, "dem_level": M.DEM_LV}
    for f in kp:
        if len(kp[f]) > 5:
            idx = lambda x: [lv[f].index(i) for i in x]
            q = M.weighted_kappa(idx(kp[f]), idx(kb[f]), list(range(5)))
            print(f"{f}: weighted kappa {q:.2f} on {len(kp[f])} items", "OK" if q >= .6 else "BELOW 0.60: rewrite the guide before scoring")
if __name__ == "__main__":
    if sys.argv[1] in ("make", "merge"): {"make": lambda a: make(*a), "merge": lambda a: merge(*a)}[sys.argv[1]](sys.argv[2:])

def agree(a, b):
    """pairwise weighted kappa between two rater files (e.g. claude vs ollama vs owner)."""
    A, B = read(a), read(b); out = {}
    for f, lv in (("fem_stage", M.FEM_LV), ("tem_level", M.TEM_LV)):
        x, y = [], []
        for k in A:
            for n in A[k]:
                if k in B and n in B[k] and A[k][n][f] != "" and B[k][n][f] != "":
                    x.append(lv.index(toint(A[k][n][f]))); y.append(lv.index(toint(B[k][n][f])))
        out[f] = (round(M.weighted_kappa(x, y, list(range(5))), 2), len(x))
    print(a, "vs", b, out)
if __name__ == "__main__" and sys.argv[1] == "agree":
    agree(sys.argv[2], sys.argv[3])
