#!/usr/bin/env python3
"""Multi-rater consensus, agreement and the human ceiling, from the Teach export.

  python3 aggregate.py teach_train.jsonl [more.jsonl ...] --out agg/ [--method majority|ds] [--gate 0.75]

Input rows are the current export rows. When a row also carries the optional field
  "teacher_answers": [{"rater": "<opaque id>", "target": {...same shape as target...}}, ...]
every teacher's own answer is used. The current dashboard export keeps only the latest answer and a count ("answers"), so without that field every item
has ONE rater and nothing here can be computed (see README: the dashboard export needs the extra field).

Writes (never any chat text):
  consensus_gold.jsonl    export-shaped rows (target = consensus) for blocks with >= 2 raters and agreement >= --gate
  needs_adjudication.json the other blocks, with the reason
  agreement.json          pairwise agreement per mark, Cohen kappa (presence per message), Krippendorff alpha (T, I, E positions)
  raters.json             per-rater reliability and a flag for raters far below the others
  ceiling.json            the HUMAN CEILING: mean human-vs-consensus score, same metrics as eval_report.py

Formulations
  Majority: a message gets a mark when MORE than half of the raters of that block gave it. T, I, E, B are placed once: the best-supported message, none on a tie.
  Dawid-Skene: every (message, mark) is a yes/no vote. EM estimates each rater's sensitivity and specificity (smoothed) and the posterior that the mark is there.
  Both then repair the T, I, E, B rules; a block that needed repair goes to adjudication.
  Item agreement = mean over the block's fields of: equal position (1/0) for T, I, E, B; Jaccard of the message sets for the rest (empty vs empty = 1). Averaged over rater pairs.
  Krippendorff alpha (interval metric on positions): units are chats, values are the positions raters gave; a rater who gave no mark is missing data for that unit,
  so alpha measures how closely raters agree on WHERE a mark goes. Presence (marked or not) is reported as Cohen kappa.
  Human ceiling: each rater is scored against the consensus of the OTHER raters of the same item (leave one out), so a rater never votes for themselves.
  With two other raters who disagree the consensus is empty for that mark, which lowers the ceiling: a cautious choice.
  Rater reliability: mean agreement (as item agreement above) with each other rater, over the items they share.
  Calm chats agree trivially; the report gives the share of calm items so you can read the numbers with that in mind."""
import argparse, itertools, math, os, sys
from collections import Counter, defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C, scoring as S
from marks_task import in_order

BLOCK_FIELDS = {"tie": ("T", "I", "E", "B", "I_more", "E_more"), "th": ("tox", "hr", "de")}
SINGLE = ("T", "I", "E", "B")
KINDS = {"tie": ("T", "I", "E", "B", "I_more", "E_more"), "th": ("tox", "hr", "de")}


# ---- reading rows
def raters_from_rows(rows: list) -> tuple:
    """-> ({(id, block): {rater: marks}}, {id: n messages}, {id: row meta}, warnings)"""
    ans, ns, meta, warn = defaultdict(dict), {}, {}, []
    for r in rows:
        k = (r["id"], r["block"])
        ns[r["id"]] = len(r["messages"])
        meta.setdefault(r["id"], {"source": r.get("source", ""), "held_out": bool(r.get("held_out")), "messages": r["messages"]})
        ta = r.get("teacher_answers")
        if ta:
            for a in ta:
                ans[k][str(a["rater"])] = C.clean_marks(a.get("target") or {})
        else:
            ans[k]["latest"] = C.clean_marks(r.get("target") or {})
            if isinstance(r.get("answers"), int) and r["answers"] > 1:
                warn.append(f"{r['id']}/{r['block']}: {r['answers']} answers exist but the export keeps only the latest")
    return ans, ns, meta, warn


def _set(m: dict, k: str) -> set:
    v = m.get(k)
    if k in SINGLE:
        return set() if v is None else {v}
    return set(v or [])


# ---- agreement
def field_match(a: dict, b: dict, k: str) -> float:
    x, y = _set(a, k), _set(b, k)
    if k in SINGLE:
        return float(x == y)
    return 1.0 if not x and not y else len(x & y) / len(x | y)


def block_agreement(a: dict, b: dict, block: str) -> float:
    f = BLOCK_FIELDS[block]
    return sum(field_match(a, b, k) for k in f) / len(f)


def item_agreement(raters: dict, block: str):
    rs = list(raters.values())
    if len(rs) < 2:
        return None
    pairs = list(itertools.combinations(rs, 2))
    return sum(block_agreement(a, b, block) for a, b in pairs) / len(pairs)


def cohen_kappa(a: list, b: list):
    n = len(a)
    if not n:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    if pe >= 1:
        return None
    return (po - pe) / (1 - pe)


def krippendorff_alpha_interval(units: list):
    """units: list of lists of numbers (values from different raters for one unit). Units with fewer than 2 values are ignored. Returns alpha or None."""
    units = [u for u in units if len(u) >= 2]
    n = sum(len(u) for u in units)
    if n < 2 or len(units) < 2:
        return None
    do = sum(sum((x - y) ** 2 for i, x in enumerate(u) for j, y in enumerate(u) if i != j) / (len(u) - 1) for u in units)
    allv = [x for u in units for x in u]
    s1, s2 = sum(allv), sum(x * x for x in allv)
    de = 2 * n * s2 - 2 * s1 * s1                  # sum over all ordered pairs (i != j) of (x - y)^2
    if de == 0:
        return None
    return 1 - (n - 1) * do / de


def pairwise_agreement(ans: dict, ns: dict) -> dict:
    """Per mark: exact-position and within-1 agreement over (item, rater pair); Cohen kappa for presence per message; alpha for T, I, E."""
    out: dict = {}
    pos = {k: {"pairs": 0, "exact": 0, "within1": 0, "both_marked": 0, "presence_a": [], "presence_b": []} for k in ("T", "I", "E")}
    pres = {x: ([], []) for x in ("tox", "hr", "de")}
    alpha_units = {k: [] for k in ("T", "I", "E")}
    for (iid, block), rs in ans.items():
        if len(rs) < 2:
            continue
        if block == "tie":
            for k in ("T", "I", "E"):
                vals = [m[k] for m in rs.values() if m.get(k) is not None]
                alpha_units[k].append(vals)
            for a, b in itertools.combinations(rs.values(), 2):
                for k in ("T", "I", "E"):
                    p, x, y = pos[k], a.get(k), b.get(k)
                    p["pairs"] += 1
                    p["exact"] += x == y
                    p["within1"] += (x is None and y is None) or (x is not None and y is not None and abs(x - y) <= 1)
                    p["presence_a"].append(int(x is not None)); p["presence_b"].append(int(y is not None))
        else:
            for a, b in itertools.combinations(rs.values(), 2):
                for x in ("tox", "hr", "de"):
                    sa, sb = set(a.get(x) or []), set(b.get(x) or [])
                    for j in range(ns[iid]):
                        pres[x][0].append(int(j in sa)); pres[x][1].append(int(j in sb))
    for k in ("T", "I", "E"):
        p = pos[k]
        out[k] = {"pairs": p["pairs"], "exact": C_ratio(p["exact"], p["pairs"]), "within1": C_ratio(p["within1"], p["pairs"]),
                  "presence_kappa": cohen_kappa(p["presence_a"], p["presence_b"]), "alpha_interval": krippendorff_alpha_interval(alpha_units[k])}
    for x in ("tox", "hr", "de"):
        out[x] = {"message_pairs": len(pres[x][0]), "kappa": cohen_kappa(*pres[x])}
    return out


def C_ratio(a, b):
    return None if not b else a / b


# ---- consensus
def _resolve(scores: dict, block: str, thr: float = 0.5) -> tuple:
    """scores {kind: {pos: score}} -> (marks, repaired)"""
    out: dict = {}
    for k in KINDS[block]:
        sc = scores.get(k) or {}
        if k in SINGLE:
            top = sorted(sc.items(), key=lambda kv: (-kv[1], kv[0]))
            if top and top[0][1] > thr and (len(top) == 1 or top[1][1] < top[0][1]):
                out[k] = top[0][0]
        else:
            out[k] = sorted(p for p, s in sc.items() if s > thr)
    repaired = False
    if block == "tie":
        kept: dict = {}
        for k in SINGLE:
            if k in out:
                trial = dict(kept, **{k: out[k]})
                if in_order(trial):
                    kept = trial
                else:
                    repaired = True
        blocked = {kept[k] for k in ("T", "B") if k in kept}
        for k in ("I", "E"):
            more = out.get(k + "_more") or []
            if more and k not in kept:
                repaired = True
                more = []
            good = [p for p in more if p > kept.get(k, -1) and p not in blocked]
            repaired |= len(good) != len(more)
            if good:
                kept[k + "_more"] = good
        out = kept
    else:
        out = {k: out.get(k, []) for k in KINDS[block]}
    return C.clean_marks(out) if block == "th" else {k: v for k, v in out.items()}, repaired


def vote_scores(raters: list, n: int, block: str) -> dict:
    """Share of raters that gave each (kind, message)."""
    sc: dict = {k: Counter() for k in KINDS[block]}
    for m in raters:
        for k in KINDS[block]:
            for p in _set(m, k):
                sc[k][p] += 1 / len(raters)
    return {k: dict(v) for k, v in sc.items()}


def majority_consensus(raters: list, n: int, block: str) -> tuple:
    return _resolve(vote_scores(raters, n, block), block)


def dawid_skene(ans: dict, ns: dict, iters: int = 30, smooth: float = 1.0) -> tuple:
    """Binary Dawid-Skene over every (item, block, kind, message). Returns ({(id, block): scores}, {rater: (sensitivity, specificity)}).
    Units with no vote at all share one pattern per rater set, so the cost stays small."""
    pat: Counter = Counter()
    unit_pat = {}
    for (iid, block), rs in ans.items():
        names = sorted(rs)
        total = ns[iid] * len(KINDS[block])
        nonzero = set()
        for k in KINDS[block]:
            for p in set().union(*(_set(rs[r], k) for r in names)):
                key = tuple((r, int(p in _set(rs[r], k))) for r in names)
                pat[key] += 1
                unit_pat[(iid, block, k, p)] = key
                nonzero.add((k, p))
        pat[tuple((r, 0) for r in names)] += total - len(nonzero)
    q = {key: sum(v for _, v in key) / len(key) for key in pat}
    rater_names = sorted({r for key in pat for r, _ in key})
    sens = {r: 0.7 for r in rater_names}; spec = {r: 0.95 for r in rater_names}; pi = 0.05
    for _ in range(iters):
        tot = sum(pat.values())
        pi = min(0.99, max(0.001, sum(q[k] * c for k, c in pat.items()) / tot))
        for r in rater_names:
            a = b = c1 = d = 0.0
            for key, cnt in pat.items():
                for rr, v in key:
                    if rr == r:
                        a += q[key] * cnt * v; b += q[key] * cnt
                        c1 += (1 - q[key]) * cnt * (1 - v); d += (1 - q[key]) * cnt
            sens[r] = (a + smooth) / (b + 2 * smooth); spec[r] = (c1 + smooth) / (d + 2 * smooth)
        for key in pat:
            l1, l0 = math.log(pi), math.log(1 - pi)
            for r, v in key:
                l1 += math.log(sens[r] if v else 1 - sens[r]); l0 += math.log((1 - spec[r]) if v else spec[r])
            q[key] = 1 / (1 + math.exp(max(-50, min(50, l0 - l1))))
    scores: dict = defaultdict(lambda: defaultdict(dict))
    for (iid, block, k, p), key in unit_pat.items():
        scores[(iid, block)][k][p] = q[key]
    return scores, {r: (sens[r], spec[r]) for r in rater_names}


# ---- ceiling and raters
def leave_one_out(ans: dict, ns: dict, method: str = "majority", ds_scores=None) -> tuple:
    """Per (item, rater): stats of the rater against the consensus of the others (the ceiling), and the rater's mean pairwise agreement with each other rater (reliability).
    Returns ({rater: [agreement...]}, {(id, rater): stats})"""
    per_rater: dict = defaultdict(list)
    chat_stats: dict = {}
    by_item: dict = defaultdict(dict)
    for (iid, block), rs in ans.items():
        by_item[iid][block] = rs
    for iid, blocks in by_item.items():
        raters = sorted({r for rs in blocks.values() for r in rs})
        for r in raters:
            gold: dict = {}; pred: dict = {}; has = {"tie": False, "th": False}; agree = []
            for block, rs in blocks.items():
                others = [m for rr, m in rs.items() if rr != r]
                if r not in rs or not others:
                    continue
                has[block] = True
                cons, _ = majority_consensus(others, ns[iid], block)
                gold.update(cons); pred.update(rs[r])
                agree.append(sum(block_agreement(rs[r], m, block) for m in others) / len(others))      # reliability: mean agreement with each other rater
            if not (has["tie"] or has["th"]):
                continue
            per_rater[r].append(sum(agree) / len(agree))
            chat_stats[(iid, r)] = S.chat_stats(gold, pred, ns[iid], has["tie"], has["th"])
    return per_rater, chat_stats


def rater_report(per_rater: dict, min_items: int = 10, delta: float = 0.10) -> dict:
    """Mean agreement with the others' consensus per rater. A rater is flagged when at least `min_items` items and `delta` below the median of the other raters (needs 3 raters)."""
    means = {r: sum(v) / len(v) for r, v in per_rater.items()}
    out = {}
    for r, v in per_rater.items():
        others = sorted(m for rr, m in means.items() if rr != r and len(per_rater[rr]) >= min_items)
        med = others[len(others) // 2] if others else None
        flag = bool(len(v) >= min_items and len(others) >= 2 and med is not None and med - means[r] > delta)
        out[r] = {"items": len(v), "mean_agreement": means[r], "others_median": med, "flag_below_others": flag,
                  "note": "too few items to judge" if len(v) < min_items else ("far below the other raters" if flag else "")}
    return out


def ceiling_report(chat_stats: dict, n_boot: int = 1000, seed: int = 7) -> dict:
    stats = [chat_stats[k] for k in sorted(chat_stats)]
    if not stats:
        return {"n_items": 0, "metrics": {}}
    m = S.metrics_from_counts(S.add_counts(stats))
    ci = S.bootstrap(stats, n_boot=n_boot, seed=seed)
    keep = [k for k in m if k.endswith(("_exact", "_within1", "_within2", "_precision", "_recall", "_f1")) or k == "false_alarms_per_100_calm"]
    return {"n_items": len(stats), "n_calm": m["calm_chats"],
            "metrics": {k: {"value": m[k], "lo": ci.get(k, (None, None))[0], "hi": ci.get(k, (None, None))[1]} for k in keep}}


# ---- main
def run(rows: list, out_dir: str, method: str = "majority", gate: float = 0.75, min_raters: int = 2, n_boot: int = 1000, seed: int = 7) -> dict:
    if method not in ("majority", "ds"):
        raise SystemExit("method must be majority or ds")
    ans, ns, meta, warn = raters_from_rows(rows)
    ds_sc = dawid_skene(ans, ns)[0] if method == "ds" else None
    first_row: dict = {}
    for r in rows:
        first_row.setdefault((r["id"], r["block"]), r)
    accepted, pending = [], []
    for key in sorted(ans):
        iid, block = key
        rs = ans[key]
        n_r = len(rs)
        agr = item_agreement(rs, block)
        reason = None
        if n_r < min_raters:
            reason = f"{n_r} rater(s), need {min_raters}"
        elif agr < gate:
            reason = f"agreement {agr:.2f} below the gate {gate}"
        cons, repaired = (_resolve(ds_sc[key], block) if method == "ds" else majority_consensus(list(rs.values()), ns[iid], block))
        if reason is None and repaired:
            reason = "the consensus breaks the T, I, E order"
        if reason:
            pending.append({"id": iid, "block": block, "raters": n_r, "agreement": agr, "reason": reason})
            continue
        row = dict(first_row[key])
        row["target"] = {**{k: None for k in ("T", "I", "E", "B")}, **cons} if block == "tie" else {k: cons.get(k, []) for k in ("tox", "hr", "de")}
        row.pop("teacher_answers", None)
        row["answers"] = n_r
        row["consensus"] = {"method": method, "raters": n_r, "agreement": round(agr, 4)}
        accepted.append(row)
    per_rater, chat_stats = leave_one_out(ans, ns)
    agreement = pairwise_agreement(ans, ns)
    raters = rater_report(per_rater)
    ceiling = ceiling_report(chat_stats, n_boot, seed)
    ceiling.update({"method": "leave-one-out majority", "gate": gate})
    multi = sum(1 for rs in ans.values() if len(rs) >= 2)
    C.write_jsonl(os.path.join(out_dir, "consensus_gold.jsonl"), accepted)
    C.write_json(os.path.join(out_dir, "needs_adjudication.json"), pending)
    C.write_json(os.path.join(out_dir, "agreement.json"), agreement)
    C.write_json(os.path.join(out_dir, "raters.json"), raters)
    C.write_json(os.path.join(out_dir, "ceiling.json"), ceiling)
    return {"blocks": len(ans), "blocks_with_2plus_raters": multi, "accepted_rows": len(accepted), "needs_adjudication": len(pending),
            "warnings": warn[:5] + ([f"... {len(warn) - 5} more"] if len(warn) > 5 else []), "agreement": agreement, "raters": raters, "ceiling": ceiling}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("export", nargs="+"); ap.add_argument("--out", default="agg"); ap.add_argument("--method", default="majority", choices=["majority", "ds"])
    ap.add_argument("--gate", type=float, default=0.75); ap.add_argument("--min-raters", type=int, default=2)
    ap.add_argument("--n-boot", type=int, default=1000); ap.add_argument("--seed", type=int, default=7)
    o = ap.parse_args()
    rows = [r for p in o.export for r in C.read_jsonl(p)]
    s = run(rows, o.out, o.method, o.gate, o.min_raters, o.n_boot, o.seed)
    print(f"{s['blocks']} item blocks, {s['blocks_with_2plus_raters']} with 2+ raters: {s['accepted_rows']} rows into consensus_gold.jsonl, {s['needs_adjudication']} need adjudication")
    for w in s["warnings"]:
        print("warning:", w)
    for k, v in s["agreement"].items():
        print(" ", k, {a: (None if b is None else round(b, 3)) for a, b in v.items()})
    for r, v in s["raters"].items():
        print("  rater", r[:12], v["items"], "items, agreement", round(v["mean_agreement"], 3), "FLAG" if v["flag_below_others"] else "")
    print("human ceiling on", s["ceiling"]["n_items"], "(item, rater) pairs:", {k: round(v["value"], 3) for k, v in s["ceiling"]["metrics"].items() if v["value"] is not None and k.endswith(("exact", "f1"))})
