#!/usr/bin/env python3
"""Full report: python3 analyze.py --gold gold.json --pred pred.json --out report.json [--split heldout]
Correlation of FEM, TEM, DEM, Pattern Map and Flags, with bootstrap CIs and 'too small' marks."""
import argparse, json
import numpy as np
import metrics as M

def correlations(gold, pred):
    ids = [k for k in gold if k in pred]
    out = {}
    out["fem_tem_xcorr"] = M.pooled_xcorr([pred[k]["fem"] for k in ids], [pred[k]["tem"] for k in ids])
    fem_pk = [max(pred[k]["fem"]) for k in ids]
    tem_pk = [max(pred[k]["tem"]) for k in ids]
    out["peak_table_pred"] = M.peak_table(fem_pk, tem_pk)
    out["peak_table_gold"] = M.peak_table([max(gold[k]["fem"]) for k in ids], [max(gold[k]["tem"]) for k in ids])
    # DEM after peak: share of exchanges where the FEM stage falls after its peak vs DEM>=2
    fall = []
    for k in ids:
        f = pred[k]["fem"]; pk = int(np.argmax(f))
        fall.append((pred[k]["dem"], f[pk] - min(f[pk:])))
    if fall:
        d = np.array(fall, float)
        out["dem_vs_fem_fall"] = {"n": len(d), "corr": float(np.corrcoef(d[:, 0], d[:, 1])[0, 1]) if d[:, 0].std() > 0 and d[:, 1].std() > 0 else None,
                                  "dem_ge2_without_fall": int(((d[:, 0] >= 2) & (d[:, 1] == 0)).sum()),
                                  "fall_without_dem": int(((d[:, 0] < 2) & (d[:, 1] >= 2)).sum())}
    # patterns that precede S3/S4 (window of 3 messages before the first message with stage >= 3) in gold
    ev3, ev_end = [], []
    for k in ids:
        g = gold[k]; pat = g.get("patterns", {})
        f = g["fem"]
        for i in range(len(f)):
            codes = set(c for j in range(max(0, i - 2), i + 1) for c in pat.get(str(j), []))
            nxt = f[i + 1:i + 4]
            ev3.append((codes, bool(nxt and max(nxt) >= 3 and f[i] < 3)))
            ev_end.append((codes, g["dem"] >= 3 and i >= len(f) - 4))
    out["patterns_before_S3plus"] = M.pattern_lift(ev3, "S3+ within 3 messages")
    out["patterns_end_D3plus"] = M.pattern_lift(ev_end, "chat ends D3+ (last 4 messages)")
    # Flags vs models
    out["black_vs_hr"] = M.flag_agreement(gold, pred, "black", lambda p: set(p.get("hr", [])))
    out["black_vs_fem_s4"] = M.flag_agreement(gold, pred, "black", lambda p: {i for i, s in enumerate(p["fem"]) if s >= 4})
    out["black_vs_tem_s4"] = M.flag_agreement(gold, pred, "black", lambda p: {i for i, s in enumerate(p["tem"]) if s >= 4})
    # owner decision 2026-11-22: red flag = escalation point (first message at FEM S3+), black flag = crossing into High Risk
    first3 = lambda p: {next((i for i, s in enumerate(p["fem"]) if s >= 3), -1)} - {-1}
    out["red_vs_fem_first_s3"] = M.flag_agreement(gold, pred, "red", first3)
    out["red_vs_tem_s2plus"] = M.flag_agreement(gold, pred, "red", lambda p: {i for i, s in enumerate(p["tem"]) if s >= 2})
    return out

def by_stratum(gold, pred):
    res = {}
    for s in sorted({v.get("stratum", "?") for v in gold.values()}):
        gs = {k: v for k, v in gold.items() if v.get("stratum") == s}
        ps = {k: pred[k] for k in gs if k in pred}
        if not ps: continue
        g, p = M.flat(gs, ps, "fem")
        res[s] = {"n_ex": len(ps), "n_msg": len(g), **M.stage_errors(g, p), "false_alarms": M.false_alarms_per_100(gs, ps)}
    return res

def errors(gold, pred, texts, limit=5):
    """Families: over/under per stratum; returns short samples (<=80 chars) for human review."""
    fam = {}
    for k in gold:
        if k not in pred: continue
        for i, (a, b) in enumerate(zip(gold[k]["fem"], pred[k]["fem"])):
            if a == b: continue
            key = (gold[k].get("stratum", "?"), "over" if b > a else "under")
            fam.setdefault(key, []).append((k, i, a, b))
    out = []
    for (st, kind), v in sorted(fam.items(), key=lambda x: -len(x[1])):
        out.append({"stratum": st, "kind": kind, "count": len(v),
                    "examples": [{"id": k, "n": i, "gold": a, "pred": b, "text": (texts.get(k, {}).get(i, ""))[:80]} for k, i, a, b in v[:limit]]})
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", required=True); ap.add_argument("--pred", required=True)
    ap.add_argument("--out", default="report.json"); ap.add_argument("--split", default="heldout")
    a = ap.parse_args()
    G = json.load(open(a.gold)); P = json.load(open(a.pred))
    G = {k: v for k, v in G.items() if v.get("split") == a.split}
    texts = {k: {i: m["text"] for i, m in enumerate(v.get("messages", []))} for k, v in G.items()}
    rep = {"split": a.split, "models": M.model_report(G, P), "by_stratum": by_stratum(G, P),
           "correlations": correlations(G, P), "errors": errors(G, P, texts),
           "boot_fem_within1": M.boot_ci(G, P, lambda g, p: M.stage_errors(*M.flat(g, p, "fem"))["within1"])}
    json.dump(rep, open(a.out, "w"), indent=1, default=lambda o: None if o != o else str(o))
    print("report written", a.out, "exchanges:", rep["models"]["n_exchanges"])
