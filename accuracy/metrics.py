"""Felixa accuracy metrics: FEM, TEM, DEM, Pattern Map, Flags. Pure numpy, no engine import.

Data shapes (JSON, one object per exchange id):
 gold[id] = {"stratum": str, "split": "tune"|"heldout",
             "fem": [stage per message 0..4], "tem": [level per message: 0,2,3,4, 5=HR],
             "dem": 0..4 (exchange), "resolved": bool,
             "toxic_first": int|None   # message index (0-based) of the first toxic message (human)
             "red": [msg idx], "black": [msg idx], "hr": [msg idx],
             "patterns": {"<idx>": ["GAR", ...]}}
 pred[id] = same keys (engine output), optional "fem_p": [P(stage>=2) per message] for calibration.
Only human-adjudicated labels may go in gold. Model output is never gold.
"""
from __future__ import annotations
import json, math
import numpy as np

RNG_SEED = 20261122
FEM_LV = [0, 1, 2, 3, 4]
TEM_LV = [0, 2, 3, 4, 5]
DEM_LV = [0, 1, 2, 3, 4]


def load(path):
    return json.load(open(path))


# ---------- per-level classification ----------
def confusion(g, p, levels):
    ix = {l: i for i, l in enumerate(levels)}
    m = np.zeros((len(levels), len(levels)), int)
    for a, b in zip(g, p):
        m[ix[a], ix[b]] += 1
    return m


def prf(m):
    """per-level precision, recall, F1 from confusion matrix (rows gold, cols pred)."""
    tp = np.diag(m).astype(float)
    pr = np.divide(tp, m.sum(0), out=np.full(len(m), np.nan), where=m.sum(0) > 0)
    rc = np.divide(tp, m.sum(1), out=np.full(len(m), np.nan), where=m.sum(1) > 0)
    f1 = np.where((pr + rc) > 0, 2 * pr * rc / (pr + rc), np.nan)
    return pr, rc, f1


def stage_errors(g, p, rank=None):
    """over/under escalation rate, mean absolute stage distance, within-one agreement.
    rank maps a level to an ordinal (TEM: HR=5 stays top; levels 0,2,3,4,5 -> 0,1,2,3,4)."""
    r = rank or (lambda x: x)
    d = np.array([r(b) - r(a) for a, b in zip(g, p)])
    return {"n": int(len(d)), "exact": float((d == 0).mean()), "within1": float((abs(d) <= 1).mean()),
            "over": float((d > 0).mean()), "under": float((d < 0).mean()),
            "mean_abs_dist": float(abs(d).mean()), "mean_signed_dist": float(d.mean())}


def weighted_kappa(a, b, levels, power=2):
    """Quadratic-weighted Cohen kappa (use for two raters or rater vs model)."""
    m = confusion(a, b, levels).astype(float)
    n = m.sum()
    if n == 0:
        return float("nan")
    k = len(levels)
    w = np.array([[(i - j) ** power / (k - 1) ** power for j in range(k)] for i in range(k)])
    e = np.outer(m.sum(1), m.sum(0)) / n
    den = (w * e).sum()
    return float(1 - (w * m).sum() / den) if den else float("nan")


def cohen_kappa(a, b):
    labs = sorted(set(a) | set(b))
    m = confusion(a, b, labs).astype(float)
    n = m.sum()
    po = np.trace(m) / n
    pe = (m.sum(0) * m.sum(1)).sum() / n ** 2
    return float((po - pe) / (1 - pe)) if pe < 1 else float("nan")


# ---------- calibration ----------
def calibration(y, p, bins=10):
    """y 0/1 gold (stage>=2), p predicted probability. Returns bins, ECE, Brier."""
    y, p = np.asarray(y, float), np.asarray(p, float)
    edges = np.linspace(0, 1, bins + 1)
    rows, ece = [], 0.0
    for i in range(bins):
        sel = (p >= edges[i]) & (p < edges[i + 1] if i < bins - 1 else p <= 1)
        if sel.sum():
            rows.append({"lo": float(edges[i]), "hi": float(edges[i + 1]), "n": int(sel.sum()),
                         "mean_p": float(p[sel].mean()), "obs": float(y[sel].mean())})
            ece += sel.mean() * abs(p[sel].mean() - y[sel].mean())
    return {"bins": rows, "ece": float(ece), "brier": float(((p - y) ** 2).mean())}


# ---------- exchange-level ----------
def lead_time(gold, pred, thr=1):
    """FEM warning before the first toxic message. Lead = toxic_first - first message where
    pred fem >= thr (messages). Counts exchanges with a human-marked toxic message only."""
    leads, caught, early = [], 0, 0
    for k, g in gold.items():
        tf = g.get("toxic_first")
        if tf is None or k not in pred:
            continue
        fp = next((i for i, s in enumerate(pred[k]["fem"]) if s >= thr), None)
        if fp is None:
            continue
        caught += 1
        if fp < tf:
            early += 1
            leads.append(tf - fp)
    n = sum(1 for g in gold.values() if g.get("toxic_first") is not None)
    return {"toxic_exchanges": n, "flagged_before_or_at": caught, "flagged_before": early,
            "early_rate": early / n if n else float("nan"),
            "median_lead": float(np.median(leads)) if leads else float("nan"), "leads": leads}


def false_alarms_per_100(gold, pred, thr=2):
    """messages where pred fem >= thr although gold fem < thr, per 100 gold-calm messages."""
    fa = calm = 0
    for k, g in gold.items():
        if k not in pred:
            continue
        for a, b in zip(g["fem"], pred[k]["fem"]):
            if a < thr:
                calm += 1
                fa += b >= thr
    return {"false_alarms": int(fa), "calm_messages": int(calm), "per_100": 100 * fa / calm if calm else float("nan")}


def dem_resolution(gold, pred):
    """Agreement of DEM D3/D4 with human 'resolved' (D4 or D3 counted as predicted resolved)."""
    tp = fp = fn = tn = 0
    for k, g in gold.items():
        if k not in pred:
            continue
        pr = pred[k]["dem"] >= 3
        gr = bool(g["resolved"])
        tp += pr and gr; fp += pr and not gr; fn += (not pr) and gr; tn += (not pr) and not gr
    n = tp + fp + fn + tn
    return {"n": n, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": tp / (tp + fp) if tp + fp else float("nan"),
            "recall": tp / (tp + fn) if tp + fn else float("nan"),
            "accuracy": (tp + tn) / n if n else float("nan")}


# ---------- correlation between models ----------
def xcorr_lag(a, b, maxlag=5):
    """Pearson r of a[t] with b[t+lag]; lag>0 = b follows a. Returns {lag: r} (nan if constant)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    out = {}
    for L in range(-maxlag, maxlag + 1):
        x, y = (a[:len(a) - L], b[L:]) if L >= 0 else (a[-L:], b[:len(b) + L])
        out[L] = float(np.corrcoef(x, y)[0, 1]) if len(x) > 2 and x.std() > 0 and y.std() > 0 else float("nan")
    return out


def pooled_xcorr(series_a, series_b, maxlag=5, n_boot=1000, seed=RNG_SEED):
    """Mean cross-correlation per lag across exchanges, bootstrap 95% CI over exchanges."""
    per = [xcorr_lag(a, b, maxlag) for a, b in zip(series_a, series_b)]
    rng = np.random.default_rng(seed)
    res = {}
    for L in range(-maxlag, maxlag + 1):
        v = np.array([d[L] for d in per], float)
        v = v[~np.isnan(v)]
        if len(v) < 5:
            res[L] = {"mean": float("nan"), "ci": (float("nan"),) * 2, "n": int(len(v)), "trust": "too few"}
            continue
        bs = [rng.choice(v, len(v)).mean() for _ in range(n_boot)]
        res[L] = {"mean": float(v.mean()), "ci": (float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))),
                  "n": int(len(v)), "trust": "ok" if len(v) >= 30 else "low n"}
    return res


def peak_table(fem_peaks, tem_peaks):
    """Agreement table FEM peak (0-4) vs TEM peak level, plus share with TEM peak >= FEM peak."""
    m = confusion(fem_peaks, [t if t != 5 else 4 for t in tem_peaks], FEM_LV)
    return {"table": m.tolist(), "n": int(m.sum()), "tem_ge_fem": float(np.mean([min(t, 4) >= f for f, t in zip(fem_peaks, tem_peaks)]))}


# ---------- patterns and flags ----------
def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"),) * 2
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def pattern_lift(events, target_label, min_n=10, n_boot=1000, seed=RNG_SEED):
    """events: list of (set_of_pattern_codes_in_window, outcome_bool). Lift = P(outcome|code)/P(outcome).
    Bootstrap 95% CI. Codes with fewer than min_n exposures are marked 'too small'."""
    rng = np.random.default_rng(seed)
    base = np.mean([o for _, o in events]) if events else float("nan")
    codes = sorted({c for s, _ in events for c in s})
    out = []
    for c in codes:
        ex = [o for s, o in events if c in s]
        if len(ex) < min_n or base == 0:
            out.append({"code": c, "n": len(ex), "lift": None, "ci": None, "trust": "too small"})
            continue
        lifts = []
        for _ in range(n_boot):
            ix = rng.integers(0, len(events), len(events))
            sub = [events[i] for i in ix]
            b = np.mean([o for _, o in sub])
            e = [o for s, o in sub if c in s]
            if e and b > 0:
                lifts.append(np.mean(e) / b)
        out.append({"code": c, "n": len(ex), "p_given": float(np.mean(ex)), "base": float(base),
                    "lift": float(np.mean(ex) / base), "ci": (float(np.percentile(lifts, 2.5)), float(np.percentile(lifts, 97.5))),
                    "trust": "ok" if len(ex) >= 30 else "low n", "target": target_label})
    return sorted(out, key=lambda r: -(r["lift"] or 0))


def flag_agreement(gold, pred, flag_key="black", model_fn=None):
    """Compare Red/Black flag messages with a model signal per exchange.
    model_fn(pred_exchange) -> set of message indexes where the model signals (e.g. HR or TEM S4).
    Reports: flag-without-model, model-without-flag, both, and gold-flag recall of pred flags."""
    both = fo = mo = 0
    for k, g in gold.items():
        if k not in pred:
            continue
        f = set(pred[k].get(flag_key, []))
        m = model_fn(pred[k]) if model_fn else set()
        both += len(f & m); fo += len(f - m); mo += len(m - f)
    n = both + fo + mo
    return {"both": both, "flag_only": fo, "model_only": mo, "jaccard": both / n if n else float("nan")}


def flag_vs_gold(gold, pred, flag_key):
    tp = fp = fn = 0
    for k, g in gold.items():
        if k not in pred:
            continue
        a, b = set(g.get(flag_key, [])), set(pred[k].get(flag_key, []))
        tp += len(a & b); fp += len(b - a); fn += len(a - b)
    p = tp / (tp + fp) if tp + fp else float("nan")
    r = tp / (tp + fn) if tp + fn else float("nan")
    return {"tp": tp, "fp": fp, "fn": fn, "precision": p, "recall": r,
            "f1": 2 * p * r / (p + r) if tp else float("nan"), "n_gold": tp + fn}


# ---------- bootstrap over exchanges ----------
def boot_ci(gold, pred, fn, n_boot=1000, seed=RNG_SEED):
    """Resample exchanges (not messages: messages are not independent). fn(gold_sub, pred_sub)->float."""
    ids = [k for k in gold if k in pred]
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        s = rng.choice(len(ids), len(ids))
        gs = {f"{i}_{j}": gold[ids[j]] for i, j in enumerate(s)}
        ps = {f"{i}_{j}": pred[ids[j]] for i, j in enumerate(s)}
        v = fn(gs, ps)
        if v == v:
            vals.append(v)
    pt = fn({k: gold[k] for k in ids}, {k: pred[k] for k in ids})
    if len(vals) < 20:
        return {"value": pt, "ci": (float("nan"),) * 2, "n_ex": len(ids), "trust": "too small"}
    return {"value": pt, "ci": (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))), "n_ex": len(ids),
            "trust": "ok" if len(ids) >= 60 else "low n"}


def flat(gold, pred, key):
    g, p = [], []
    for k in gold:
        if k in pred:
            g += list(gold[k][key]); p += list(pred[k][key])
    return g, p


def model_report(gold, pred):
    """All headline numbers for one split. Returns a JSON-able dict used by the guard and the report."""
    r = {}
    for key, lv, rank in (("fem", FEM_LV, None), ("tem", TEM_LV, lambda x: TEM_LV.index(x))):
        g, p = flat(gold, pred, key)
        if not g:
            continue
        m = confusion(g, p, lv)
        pr, rc, f1 = prf(m)
        r[key] = {"confusion": m.tolist(), "levels": lv, "precision": pr.tolist(), "recall": rc.tolist(), "f1": f1.tolist(),
                  **stage_errors(g, p, rank),
                  "qwk": weighted_kappa([lv.index(x) for x in g], [lv.index(x) for x in p], list(range(len(lv))))}
    ds = [(gold[k]["dem"], pred[k]["dem"]) for k in gold if k in pred]
    if ds:
        m = confusion([a for a, _ in ds], [b for _, b in ds], DEM_LV)
        r["dem"] = {"confusion": m.tolist(), **stage_errors([a for a, _ in ds], [b for _, b in ds]),
                    "resolution": dem_resolution(gold, pred)}
    r["lead"] = {k: v for k, v in lead_time(gold, pred).items() if k != "leads"}
    r["false_alarms"] = false_alarms_per_100(gold, pred)
    for fk in ("red", "black", "hr"):
        r[f"flag_{fk}"] = flag_vs_gold(gold, pred, fk)
    ps = [p for k in pred for p in pred[k].get("fem_p", [])]
    if ps and len(ps) == sum(len(gold[k]["fem"]) for k in pred if k in gold and "fem_p" in pred[k]):
        y = [int(s >= 2) for k in pred if k in gold and "fem_p" in pred[k] for s in gold[k]["fem"]]
        r["calibration"] = calibration(y, ps)
    else:
        r["calibration"] = None  # engine gives no probabilities (confidence_status = unassessed)
    r["n_exchanges"] = len([k for k in gold if k in pred])
    return r
