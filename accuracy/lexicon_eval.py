#!/usr/bin/env python3
"""TEM word layer (re-implementation of tem_lexicon.py semantics) scored on Davidson labels.
Single messages only. Dataset labels are crowd labels (0 hate, 1 offensive, 2 neither), noisy, not Felixa gold.
Prints aggregates only: no text and no list term. Lists stay in a private folder, never in the repo.
  python3 lexicon_eval.py PRIVATE_DIR [variant]"""
import csv, hashlib, re, sys, collections
import pandas as pd
import metrics as M
CAT = {"Mild profanity / hostility": 2, "Adult site / spam": 2, "Sexual / adult content": 3, "Racial / ethnic slur": 4, "Religious offense": 4,
       "Hate group / extremist reference": 4, "Identity term": 4, "Ableist slur": 4, "Homophobic / transphobic slur": 4,
       "Sexual violence / child safety / threat": 5, "Anatomy / sexual health": None, "Drugs / alcohol": None, "Bodily / gross-out": None}
DEFAULT = {"black": 4, "red": None}
NEEDS_YOU = {"Sexual / adult content"}; SECOND = {"Hate group / extremist reference", "Identity term"}
YOU = re.compile(r"\b(?:you|your|you're|u)\b", re.I); QUOTED = re.compile(r'"[^"]{1,400}"|“[^”]{1,400}”|‘[^’]{1,400}’|(?m:^>.*$)')
WORD = re.compile(r"[a-z0-9@$*+'\-]+", re.I)
def load(d):
    ex, pre, guard, gpre = {}, [], set(), []
    for name, tab in (("black_flags.csv", "black"), ("red_flags.csv", "red"), ("not_flagged.csv", "guard")):
        for row in csv.reader(open(f"{d}/{name}", encoding="utf-8-sig")):
            if len(row) < 2 or not row[0].strip() or row[0].strip().lower() in ("term",) or row[0].lower().startswith("update the document"): continue
            term = row[0].strip().lower(); cat = row[1].strip(); mt = (row[4].strip().lower() if len(row) > 4 else "exact")
            w = tuple(WORD.findall(term.rstrip("*")))
            if not w: continue
            wild = term.endswith("*") or mt == "wildcard"
            if tab == "guard": (gpre.append(" ".join(w)) if wild else guard.add(w))
            elif wild: pre.append((" ".join(w), f"{tab}|{cat}"))
            else: ex.setdefault(w, f"{tab}|{cat}")
    return {"exact": ex, "prefix": pre, "guard": guard, "gprefix": gpre, "maxlen": max([len(k) for k in ex] + [1])}
def cats(text, lex, use_guard=True):
    toks = [t.lower().strip("'-") for t in WORD.findall(QUOTED.sub(" ", text or ""))]
    hits, i, n = [], 0, len(toks)
    while i < n:
        got = None
        for k in range(min(lex["maxlen"], n - i), 0, -1):
            g = tuple(toks[i:i + k])
            if g in lex["exact"]: got = (k, lex["exact"][g]); break
        if got is None:
            for p, tc in lex["prefix"]:
                pw = p.split(); k = len(pw)
                if toks[i:i + k - 1] == pw[:-1] and i + k <= n and toks[i + k - 1].startswith(pw[-1]): got = (k, tc); break
        if got:
            k, tc = got; span = tuple(toks[i:i + k])
            if use_guard and (span in lex["guard"] or any(" ".join(span).startswith(g) for g in lex["gprefix"])): i += k; continue
            tab, _, c = tc.partition("|"); hits.append((tab, c)); i += k
        else: i += 1
    return hits
def stage(text, lex, v):
    hits = cats(text, lex, v.get("guard", True)); best = 0
    st = lambda t, c: (v.get("cat", CAT)[c] if c in v.get("cat", CAT) else DEFAULT.get(t))
    for tab, c in set(hits):
        s = st(tab, c)
        if s is None: continue
        if c in NEEDS_YOU and not YOU.search(text): continue
        if c in SECOND and not v.get("no_second") and not any(c2 != c and (st(t2, c2) or 0) >= 2 for t2, c2 in hits): continue
        best = max(best, s)
    return best
def split(i): return "heldout" if int(hashlib.sha256(str(i).encode()).hexdigest(), 16) % 2 else "tune"
def rates(df, lex, v, thr):
    out = {}
    for c, name in ((0, "hate"), (1, "offensive"), (2, "neither")):
        s = df[df["class"] == c]["tweet"].map(lambda t: stage(str(t), lex, v) >= thr)
        k, n = int(s.sum()), len(s); lo, hi = M.wilson(k, n); out[name] = (k / n, lo, hi, n)
    return out
if __name__ == "__main__":
    d = sys.argv[1]; lex = load(d); df = pd.read_csv(f"{d}/davidson.csv"); df["sp"] = df["Unnamed: 0"].map(split)
    print("entries", len(lex["exact"]) + len(lex["prefix"]), "guard", len(lex["guard"]) + len(lex["gprefix"]))
    V = {"as built": {}, "no guard": {"guard": False}, "no second sign": {"no_second": True},
         "identity=S3, no second sign": {"no_second": True, "cat": {**CAT, "Identity term": 3}}}
    for name, v in V.items():
        for sp in ("tune", "heldout"):
            for thr in (2, 3):
                r = rates(df[df.sp == sp], lex, v, thr)
                print(f"{name:30s} {sp:8s} S{thr}+  " + "  ".join(f"{k} {a*100:5.1f}% ({lo*100:4.1f}-{hi*100:4.1f}) n={n}" for k, (a, lo, hi, n) in r.items()))
