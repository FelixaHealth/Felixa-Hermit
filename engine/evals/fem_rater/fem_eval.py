"""FEM validation helpers (spec section 10): agreement between raters (metric 1) and scoring FEM against adjudicated human labels (metrics 2, 3, 4, 5, 6 and the false-R and false-Q rates). Standard library; scoring imports the app's fem_adapter.

Files (JSON)
 chats:  {"set": "dev"|"test", "setting": "...", "exchanges": [{"id": "e1", "messages": [{"n": 1, "speaker": "A", "text": "...", "t": 1700000000.0, "message_id": "M1", "reply_to": "M0", "thread_id": null}]}]}
 labels: {"rater": "r1", "kind": "human", "set": "dev", "labels": {"e1": {"loud": 0..4, "quiet": 0..3,
           "marks": {"Y": n|null, "R": n|null, "Q": n|null, "G": [n], "B": [n]},
           "messages": {"3": {"signs": ["5", "2", "+", "stop"], "strength": 0..3|null, "stance": "meant|joke|quote|story|rejected|negated|", "target": "A", "unsure": false}}, "done": true}}}
 Labels of kind other than "human" (for example a model's) are refused. A "dev" set is a development set: it prints numbers but never calls them a score.

Use:  python evals/fem_rater/fem_eval.py agree labels_r1.json labels_r2.json
      python evals/fem_rater/fem_eval.py score chats.json adjudicated.json [profile]"""
from __future__ import annotations
import json
import sys
from pathlib import Path
from typing import Mapping, Sequence

FROZEN_TARGETS = {"kappa_gate": 0.60, "loud_within_one": 0.85, "loud_within_one_worst_setting": 0.75, "loud_exact_aim": 0.60, "y_within_one": 0.70, "r_within_one": 0.60, "false_r_max": 0.20}          # spec section 10, frozen 2026-11-14
STANCE_OF_FEM = {"endorsed": "meant", "humour": "joke", "quoted": "quote", "reported": "story", "rejected": "rejected", "negated": "negated"}


def load(path) -> dict: return json.loads(Path(path).read_text())


def human_labels(doc: Mapping) -> dict:
    if doc.get("kind") != "human": raise ValueError("These labels are not marked as human labels (kind). Labels made by a model never count.")
    return {k: v for k, v in (doc.get("labels") or {}).items() if v.get("done", True)}


# ---------- agreement ----------
def weighted_kappa(a: Sequence[int], b: Sequence[int], cats: Sequence[int], weights: str = "quadratic"):
    """Cohen's weighted kappa for two raters on ordered categories. None if it cannot be worked out (no items, or no variation to explain)."""
    n = len(a)
    if n == 0 or len(b) != n: return None
    k = len(cats); idx = {c: i for i, c in enumerate(cats)}
    def w(i, j):
        d = abs(i - j) / (k - 1) if k > 1 else 0
        return d * d if weights == "quadratic" else d
    pa = [sum(1 for x in a if idx[x] == i) / n for i in range(k)]; pb = [sum(1 for x in b if idx[x] == i) / n for i in range(k)]
    obs = sum(w(idx[x], idx[y]) for x, y in zip(a, b)) / n
    exp = sum(pa[i] * pb[j] * w(i, j) for i in range(k) for j in range(k))
    return None if exp == 0 else 1 - obs / exp


def krippendorff_alpha(units: Sequence[Sequence[int]], level: str = "ordinal"):
    """Krippendorff's alpha for any number of raters and missing values (each unit is the list of values given to one item). level: "interval" or "ordinal" (the metric of Krippendorff 2011)."""
    units = [u for u in units if len(u) >= 2]
    if not units: return None
    vals = sorted({v for u in units for v in u}); o: dict = {}
    for u in units:
        for i, x in enumerate(u):
            for j, y in enumerate(u):
                if i != j: o[(x, y)] = o.get((x, y), 0) + 1 / (len(u) - 1)
    nc = {v: sum(o.get((v, y), 0) for y in vals) for v in vals}; n = sum(nc.values())
    if n <= 1: return None
    def d2(c, k):
        if level == "interval": return (c - k) ** 2
        lo, hi = (c, k) if c <= k else (k, c)
        return (sum(nc[g] for g in vals if lo <= g <= hi) - (nc[c] + nc[k]) / 2) ** 2
    do = sum(o.get((c, k), 0) * d2(c, k) for c in vals for k in vals)
    de = sum(nc[c] * nc[k] * d2(c, k) for c in vals for k in vals) / (n - 1)
    return None if de == 0 else 1 - do / de


def agreement(la: Mapping, lb: Mapping) -> dict:
    """Metric 1 and the agreement on marks, on the exchanges both raters finished."""
    ids = sorted(set(la) & set(lb)); out: dict = {"exchanges_in_common": len(ids)}
    for field, cats in (("loud", [0, 1, 2, 3, 4]), ("quiet", [0, 1, 2, 3])):
        pairs = [(la[i][field], lb[i][field]) for i in ids if la[i].get(field) is not None and lb[i].get(field) is not None]
        a = [p[0] for p in pairs]; b = [p[1] for p in pairs]
        out[field] = {"n": len(pairs), "exact": (sum(x == y for x, y in pairs) / len(pairs)) if pairs else None, "within_one": (sum(abs(x - y) <= 1 for x, y in pairs) / len(pairs)) if pairs else None,
                      "weighted_kappa": weighted_kappa(a, b, cats), "alpha_ordinal": krippendorff_alpha([[x, y] for x, y in pairs])}
    for m in ("Y", "R", "Q"):
        both = [(la[i]["marks"].get(m), lb[i]["marks"].get(m)) for i in ids]
        out["mark_" + m] = {"n": len(both), "same_message": sum(x == y for x, y in both) / len(both) if both else None,
                            "within_one_message": sum((x is None and y is None) or (x is not None and y is not None and abs(x - y) <= 1) for x, y in both) / len(both) if both else None}
    k = out["loud"]["weighted_kappa"]
    out["gate"] = {"loud_weighted_kappa": k, "needed": FROZEN_TARGETS["kappa_gate"], "passed": (k is not None and k >= FROZEN_TARGETS["kappa_gate"]),
                   "if_not": "Rewrite the labelling guide before the model is scored."}
    return out


# ---------- scoring FEM ----------
def prepared_from(messages: Sequence[Mapping]) -> list:
    """The messages of a labelled exchange as the app prepares them (labels P1.., the hand-off screen, the word rules): the same input the engines get in the app."""
    from ptb_app import pipeline
    return pipeline.prepare([{"n": m["n"], "who": m["speaker"], "text": m.get("text") or "", "t": m.get("t"), **({"src_id": m["message_id"]} if m.get("message_id") else {}), **({"reply_to": m["reply_to"]} if m.get("reply_to") else {}), **({"thread": m["thread_id"]} if m.get("thread_id") else {})} for m in messages])


def fem_read(messages: Sequence[Mapping], profile=None, extra: Sequence[Mapping] = (), order_fallback: bool = False) -> dict:
    """Run FEM (phase 2, word rules and the two new rules, no engine flags; `extra` = an AI reader's candidates) on one labelled exchange and summarise it in the shape of the labels."""
    from ptb_app import fem_adapter
    prepared = prepared_from(messages)
    r = fem_adapter.run(prepared, [], profile, "standard", 2, extra, order_fallback=order_fallback)
    if r["status"] != "read": return {"read": False, "reason": r["reason"]}
    allmarks = r["marks"]          # the older marks W, Y, R were removed from FEM on 2026-11-17: below, Y is read as the first I mark and R as the first E mark, so numbers from now on are not comparable with the earlier ones
    first = lambda mk: min([m["n"] for m in allmarks if m["mark"] == mk] or [None], default=None) if any(m["mark"] == mk for m in allmarks) else None
    loud = [x["loud"] for x in r["exchange_results"]]
    first_s2 = min([s["n"] for x in loud for s in x["by_message"] if s["stage"] >= 2] or [None], default=None) if any(s["stage"] >= 2 for x in loud for s in x["by_message"]) else None
    signs: dict = {}
    for x in loud:
        for n, v in x["signs_by_message"].items(): signs.setdefault(int(n), set()).update(str(s) for s in v)
    for e in r["events"]:
        if e["kind"] == "repair": signs.setdefault(e["n"], set()).add("+")
        if "BND" in e["codes"]: signs.setdefault(e["n"], set()).add("stop")
    return {"read": True, "mode": r.get("mode"), "loud": max(x["peak"] for x in loud), "quiet": max([p["stage"] for x in r["exchange_results"] for p in x["quiet"]] or [0]), "Y": first("I"), "R": first("E"), "Q": first("Q"), "W": next((m["n"] for m in allmarks if m["mark"] == "W" and m["track"] == "loud"), None),
            "first_s2": first_s2, "signs": signs, "stance": {e["n"]: STANCE_OF_FEM.get(e["stance"], "other") for e in r["events"] if e["kind"] == "harm"}}


def _rate(num, den): return None if den == 0 else round(num / den, 3)


def score(chats: Mapping, adjudicated: Mapping, profile=None) -> dict:
    """FEM against the adjudicated human labels. Exchanges FEM could not read ("not read") are counted separately and are never counted as hits or as calm."""
    lab = human_labels(adjudicated); ex = {e["id"]: e for e in chats["exchanges"]}; ids = sorted(set(lab) & set(ex))
    dev = (chats.get("set") != "test") or (adjudicated.get("set") != "test")
    rows = {i: fem_read(ex[i]["messages"], profile) for i in ids}; read = [i for i in ids if rows[i]["read"]]
    out: dict = {"set": chats.get("set"), "setting": chats.get("setting"), "is_a_score": not dev, "note": "Development set: these numbers are not a score (the rules were tuned on made-up chats)." if dev else "Test set.",
                 "exchanges": len(ids), "not_read": len(ids) - len(read), "targets_frozen_2026_11_14": FROZEN_TARGETS}
    d = [(lab[i]["loud"], rows[i]["loud"]) for i in read if lab[i].get("loud") is not None]
    out["loud"] = {"n": len(d), "exact": _rate(sum(a == b for a, b in d), len(d)), "within_one": _rate(sum(abs(a - b) <= 1 for a, b in d), len(d))}
    d = [(lab[i]["quiet"], rows[i]["quiet"]) for i in read if lab[i].get("quiet") is not None]
    out["quiet"] = {"n": len(d), "exact": _rate(sum(a == b for a, b in d), len(d)), "within_one": _rate(sum(abs(a - b) <= 1 for a, b in d), len(d)), "false_Q_rate": None}
    for m in ("Y", "R", "Q"):
        has = [i for i in read if lab[i]["marks"].get(m) is not None]
        hit = lambda i: rows[i][m] is not None and abs(rows[i][m] - lab[i]["marks"][m]) <= 1
        out["mark_" + m] = {"labelled": len(has), "exact": _rate(sum(rows[i][m] == lab[i]["marks"][m] for i in has), len(has)), "within_one": _rate(sum(hit(i) for i in has), len(has)),
                            "fem_flags": sum(rows[i][m] is not None for i in read)}
    flags = [i for i in read if rows[i]["R"] is not None]; out["false_R"] = {"flags": len(flags), "on_exchanges_labelled_never_above_S2": sum(1 for i in flags if lab[i]["loud"] is not None and lab[i]["loud"] <= 2), "rate": _rate(sum(1 for i in flags if lab[i]["loud"] is not None and lab[i]["loud"] <= 2), len(flags))}
    qf = [i for i in read if rows[i]["Q"] is not None]; out["quiet"]["false_Q_rate"] = _rate(sum(1 for i in qf if lab[i]["quiet"] is not None and lab[i]["quiet"] <= 1), len(qf))
    hot = [i for i in read if lab[i].get("loud") is not None and lab[i]["loud"] >= 2]; calm = [i for i in read if lab[i].get("loud") == 0 and lab[i].get("quiet") == 0]
    out["early_warning"] = {"report_only": True, "hot_exchanges": len(hot), "w_before_first_s2": _rate(sum(1 for i in hot if rows[i]["W"] is not None and rows[i]["first_s2"] is not None and rows[i]["W"] < rows[i]["first_s2"]), len(hot)),
                            "calm_exchanges": len(calm), "calm_with_w": _rate(sum(1 for i in calm if rows[i]["W"] is not None), len(calm)), "note": "The first S2 message is FEM's own, because the labels do not mark it."}
    tp: dict = {}; fp: dict = {}; fn: dict = {}
    for i in read:
        for n, l in (lab[i].get("messages") or {}).items():
            if l.get("unsure") or l.get("stance") in ("joke", "quote", "story", "rejected", "negated"): human = set()
            else: human = set(l.get("signs") or [])
            fem = rows[i]["signs"].get(int(n), set())
            for s in human | fem:
                for d in (tp, fp, fn): d.setdefault(s, 0)
                if s in human and s in fem: tp[s] += 1
                elif s in fem: fp[s] += 1
                else: fn[s] += 1
        for n, s in rows[i]["signs"].items():
            if str(n) not in (lab[i].get("messages") or {}):
                for g in s: fp[g] = fp.get(g, 0) + 1; tp.setdefault(g, 0); fn.setdefault(g, 0)
    out["signs"] = {s: {"precision": _rate(tp.get(s, 0), tp.get(s, 0) + fp.get(s, 0)), "recall": _rate(tp.get(s, 0), tp.get(s, 0) + fn.get(s, 0))} for s in sorted(set(tp) | set(fp) | set(fn))}
    pairs = []
    for i in read:
        for n, l in (lab[i].get("messages") or {}).items():
            if l.get("stance") and not l.get("unsure"): pairs.append((l["stance"], rows[i]["stance"].get(int(n), "none")))
    out["stance"] = {"n": len(pairs), "accuracy": _rate(sum(a == b for a, b in pairs), len(pairs)), "note": "Only messages with a human stance; FEM has a stance only where a reader proposed a finding."}
    if out["is_a_score"]:
        t = FROZEN_TARGETS; out["against_frozen_targets"] = {"loud_within_one": [out["loud"]["within_one"], t["loud_within_one"]], "y_within_one": [out["mark_Y"]["within_one"], t["y_within_one"]], "r_within_one": [out["mark_R"]["within_one"], t["r_within_one"]],
                                                              "false_R": [out["false_R"]["rate"], t["false_r_max"]], "note": "A miss is reported as a miss. Beating the Core is a separate test (metric 9)."}
    return out


def main(argv: Sequence[str]) -> int:
    if len(argv) >= 3 and argv[0] == "agree":
        print(json.dumps(agreement(human_labels(load(argv[1])), human_labels(load(argv[2]))), indent=1)); return 0
    if len(argv) >= 3 and argv[0] == "score":
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "server"))
        print(json.dumps(score(load(argv[1]), load(argv[2]), argv[3] if len(argv) > 3 else None), indent=1)); return 0
    print(__doc__); return 2


if __name__ == "__main__": raise SystemExit(main(sys.argv[1:]))
