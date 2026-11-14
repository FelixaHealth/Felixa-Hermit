"""AI-only evaluation of FEM and the Core. No human reviews anything here. Several independent AI labellers label the same chats; labels they agree on become the consensus; FEM and the Core are scored against the consensus.
WHAT THIS IS: agreement with AI judgement, on made-up chats. WHAT IT IS NOT: accuracy, a human-validated score, or proof that either engine is right. Every output says so, and `is_a_score` is always false.
Guards: only labels of kind "ai" are taken; a single labeller is refused (nothing to agree with); fields the labellers disagree on are "contested" and left out; low agreement between the labellers is reported next to every number.

Use:  python evals/fem_ai/ai_eval.py consensus chats.json labels_a.json labels_b.json [labels_c.json] > consensus.json
      python evals/fem_ai/ai_eval.py benchmark chats.json consensus.json [--reader reader_qwen32b.json [--reader reader_claude_haiku.json]] [--only "gaming community,workplace team"]
Label files are the format of evals/fem_rater/fem_eval.py with "kind": "ai" and a "labeller" id."""
from __future__ import annotations
import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Mapping, Sequence

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "server"))


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod


E = _load("fem_eval", "evals/fem_rater/fem_eval.py")
DISCLAIMER = "Agreement with AI consensus on made-up chats. Not human labels, not accuracy, not a score. It cannot show that either engine is right."


def ai_labels(doc: Mapping) -> dict:
    if doc.get("kind") != "ai": raise ValueError('Only labels of kind "ai" are taken here (human labels go through fem_eval.py).')
    return {k: v for k, v in (doc.get("labels") or {}).items() if v.get("done", True)}


def _majority(values: Sequence, tol: int = 0):
    """The value that more than half of the labellers agree on (values within `tol` of it count as agreeing); None for a missing value only agrees with None. Returns (value, True) or (None, False) when contested."""
    n = len(values)
    best = None
    for v in dict.fromkeys(values):
        num = lambda q: isinstance(q, (int, float)) and not isinstance(q, bool)
        agree = [x for x in values if (x is None and v is None) or (num(x) and num(v) and abs(x - v) <= tol) or (not num(x) and x is not None and x == v)]
        if len(agree) * 2 > n and (best is None or len(agree) > best[1]): best = (v, len(agree))
    return (best[0], True) if best else (None, False)


def consensus(docs: Sequence[Mapping]) -> dict:
    if len(docs) < 2: raise ValueError("At least two independent labellers are needed.")
    labs = [ai_labels(d) for d in docs]; ids = sorted(set.intersection(*[set(l) for l in labs])); out: dict = {}
    for i in ids:
        ls = [l[i] for l in labs]; row: dict = {"contested": [], "done": True, "messages": {}, "marks": {"Y": None, "R": None, "Q": None, "G": [], "B": []}}
        for f in ("loud", "quiet"):
            vals = [x.get(f) for x in ls]; v, ok = _majority(vals) if all(a is not None for a in vals) else (None, False)
            row[f] = v if ok else None
            if not ok: row["contested"].append(f)
        for m in ("Y", "R", "Q"):
            v, ok = _majority([x["marks"].get(m) for x in ls], tol=1); row["marks"][m] = v if ok else None
            if not ok: row["contested"].append("mark_" + m)
        msgs = set().union(*[set((x.get("messages") or {})) for x in ls])
        for n in sorted(msgs, key=int):
            ms = [(x.get("messages") or {}).get(n, {}) for x in ls]
            counts = Counter(s for m in ms for s in set(m.get("signs") or [])); signs = sorted(s for s, c in counts.items() if c * 2 > len(ms))
            stances = [m.get("stance") or "" for m in ms]; st, ok = _majority(stances)
            row["messages"][n] = {"signs": signs, "stance": st if ok else "", "unsure": not ok}
        out[i] = row
    return {"kind": "ai_consensus", "set": docs[0].get("set"), "labellers": [d.get("labeller") for d in docs], "basis": DISCLAIMER, "labels": out}


def labeller_agreement(docs: Sequence[Mapping]) -> dict:
    """How much the AI labellers agree with each other (pairwise weighted kappa and Krippendorff's alpha on the stages). Low agreement means the consensus is not to be trusted."""
    labs = [ai_labels(d) for d in docs]; ids = sorted(set.intersection(*[set(l) for l in labs])); out: dict = {"exchanges": len(ids), "pairs": {}}
    for a in range(len(docs)):
        for b in range(a + 1, len(docs)):
            r = E.agreement(labs[a], labs[b]); out["pairs"][f"{docs[a].get('labeller')} vs {docs[b].get('labeller')}"] = {"loud_kappa": r["loud"]["weighted_kappa"], "loud_exact": r["loud"]["exact"], "quiet_kappa": r["quiet"]["weighted_kappa"], "mark_R_within_one": r["mark_R"]["within_one_message"]}
    for f in ("loud", "quiet"):
        out["alpha_" + f] = E.krippendorff_alpha([[l[i][f] for l in labs if l[i].get(f) is not None] for i in ids], "ordinal")
    k = [p["loud_kappa"] for p in out["pairs"].values() if p["loud_kappa"] is not None]
    out["loud_kappa_lowest_pair"] = min(k) if k else None
    kq = [p["quiet_kappa"] for p in out["pairs"].values() if p["quiet_kappa"] is not None]
    out["quiet_kappa_lowest_pair"] = min(kq) if kq else None
    out["trusted"] = bool(k) and min(k) >= E.FROZEN_TARGETS["kappa_gate"]                                 # the loud stage
    out["trusted_quiet"] = bool(kq) and min(kq) >= E.FROZEN_TARGETS["kappa_gate"]                         # the quiet stage is judged on its own
    out["note"] = "Trusted means the lowest pair reaches weighted kappa 0.60 on the loud stage, the same bar as for human raters. Below it the numbers are shown but should not be relied on."
    return out


# ---------- the benchmark ----------
def _core(messages, extra=()) -> dict:
    from ptb_app import escalation_adapter
    res = escalation_adapter.run(E.prepared_from(messages), [], list(extra), "standard"); eps = res["episodes"]
    tl = [(x["n"], x["stage"]) for e in eps for x in e["stage_timeline"]]; first = lambda lvl: next((n for n, st in tl if int(st[1]) >= lvl), None)
    return {"loud": max((int(e["stage"][1]) for e in eps), default=0), "R": first(3), "Y": first(2)}


def _rate(num, den): return None if den == 0 else round(num / den, 3)


def _score(rows: Mapping, lab: Mapping, ids: Sequence[str], engine: str) -> dict:
    """rows[id] = {"loud", "R", "Y", "read"}. Fields the consensus marks contested (None) are left out."""
    read = [i for i in ids if rows[i]["read"]]
    ls = [(lab[i]["loud"], rows[i]["loud"]) for i in read if lab[i].get("loud") is not None]
    has_r = [i for i in read if lab[i]["marks"].get("R") is not None]; has_y = [i for i in read if lab[i]["marks"].get("Y") is not None]
    flags = [i for i in read if rows[i]["R"] is not None]; low = [i for i in flags if lab[i].get("loud") is not None and lab[i]["loud"] <= 2]
    near = lambda a, b: a is not None and b is not None and abs(a - b) <= 1
    q = [(lab[i]["quiet"], rows[i]["quiet"]) for i in read if "quiet" in rows[i] and lab[i].get("quiet") is not None]; qf = [i for i in read if rows[i].get("Q") is not None]
    quiet = {"quiet_n": len(q), "quiet_exact": _rate(sum(a == b for a, b in q), len(q)), "quiet_within_one": _rate(sum(abs(a - b) <= 1 for a, b in q), len(q)), "false_Q_flags": len(qf),
             "false_Q_rate": _rate(sum(1 for i in qf if lab[i].get("quiet") is not None and lab[i]["quiet"] <= 1), len(qf))} if engine == "fem" else {}
    return {**quiet, "chats": len(ids), "read": len(read), "not_read": len(ids) - len(read), "loud_n": len(ls), "loud_exact": _rate(sum(a == b for a, b in ls), len(ls)), "loud_within_one": _rate(sum(abs(a - b) <= 1 for a, b in ls), len(ls)),
            "R_within_one": _rate(sum(near(rows[i]["R"], lab[i]["marks"]["R"]) for i in has_r), len(has_r)), "R_labelled": len(has_r), "Y_within_one": _rate(sum(near(rows[i]["Y"], lab[i]["marks"]["Y"]) for i in has_y), len(has_y)),
            "false_R_flags": len(flags), "false_R_rate": _rate(len(low), len(flags))}


def benchmark(chats: Mapping, cons: Mapping, profile=None, reader: Mapping | None = None, readers: Sequence[Mapping] = (), only_settings: Sequence[str] = ()) -> dict:
    """FEM and the Core against the AI consensus. With `reader` (the saved output of run_reader.py) two more readings are added: the Core and FEM with the AI reader's findings on top of the word rules (core_ai, fem_ai)."""
    if cons.get("kind") != "ai_consensus": raise ValueError("The consensus file is not an AI consensus.")
    lab = cons["labels"]; ex = {e["id"]: e for e in chats["exchanges"]}; ids = sorted(i for i in set(lab) & set(ex) if not only_settings or ex[i].get("setting") in only_settings)
    from ptb_app import fem_adapter
    readers = list(readers) or ([reader] if reader else []); reader = readers[0] if readers else None
    engines: dict = {"core": {}, "fem": {}}
    if reader: engines.update({"core_ai": {}, "fem_ai": {}})
    if len(readers) > 1: engines.update({"core_agree": {}, "fem_agree": {}})
    for i in ids:
        msgs = ex[i]["messages"]
        f = E.fem_read(msgs, profile); engines["fem"][i] = {"read": f["read"], **({"loud": f["loud"], "R": f["R"], "Y": f["Y"], "quiet": f["quiet"], "Q": f["Q"]} if f["read"] else {})}; engines["core"][i] = {"read": True, **_core(msgs)}
        if reader:
            rc = (reader.get("chats") or {}).get(i); ok = bool(rc) and not (rc.get("windows") and rc.get("failed_windows") == rc.get("windows")); cands = rc["candidates"] if ok else []
            if ok:
                f2 = E.fem_read(msgs, profile, cands); engines["fem_ai"][i] = {"read": f2["read"], **({"loud": f2["loud"], "R": f2["R"], "Y": f2["Y"], "quiet": f2["quiet"], "Q": f2["Q"]} if f2["read"] else {})}; engines["core_ai"][i] = {"read": True, **_core(msgs, cands)}
            else: engines["fem_ai"][i] = {"read": False}; engines["core_ai"][i] = {"read": False}          # the AI reader did not work for this chat: not read, never calm
        if len(readers) > 1:
            rcs = [(r.get("chats") or {}).get(i) for r in readers]; ok2 = all(rc and not (rc.get("windows") and rc.get("failed_windows") == rc.get("windows")) for rc in rcs)
            if ok2:
                cands = fem_adapter.agree_readers([rc["candidates"] for rc in rcs]); f3 = E.fem_read(msgs, profile, cands)
                engines["fem_agree"][i] = {"read": f3["read"], **({"loud": f3["loud"], "R": f3["R"], "Y": f3["Y"], "quiet": f3["quiet"], "Q": f3["Q"]} if f3["read"] else {})}; engines["core_agree"][i] = {"read": True, **_core(msgs, cands)}
            else: engines["fem_agree"][i] = {"read": False}; engines["core_agree"][i] = {"read": False}
    settings = sorted({ex[i].get("setting") for i in ids}); out: dict = {"is_a_score": False, "human_validated": False, "basis": DISCLAIMER, "chats": len(ids), "reader": ({"model": reader.get("model")} if reader else None),
                                                                  "contested": {f: sum(1 for i in ids if f in lab[i]["contested"]) for f in ("loud", "quiet", "mark_Y", "mark_R", "mark_Q")}, "overall": {}, "per_setting": {}}
    for name, rows in engines.items():
        kind = "fem" if name.startswith("fem") else "core"
        out["overall"][name] = _score(rows, lab, ids, kind); out["per_setting"][name] = {s_: _score(rows, lab, [i for i in ids if ex[i].get("setting") == s_], kind) for s_ in settings}
    worst = lambda name: min([v["loud_within_one"] for v in out["per_setting"][name].values() if v["loud_within_one"] is not None] or [None]) if any(v["loud_within_one"] is not None for v in out["per_setting"][name].values()) else None
    out["worst_setting_loud_within_one"] = {n: worst(n) for n in engines}
    conf: dict = {}
    for name, rows in engines.items():
        for i in ids:
            if rows[i]["read"] and lab[i].get("loud") is not None: conf.setdefault(name, {}).setdefault(f"AI {lab[i]['loud']}", Counter())[f"engine {rows[i]['loud']}"] += 1
    out["loud_confusion"] = {n: {k: dict(v) for k, v in sorted(d.items())} for n, d in conf.items()}
    out["fem_differs_from_core"] = [i for i in ids if engines["fem"][i]["read"] and engines["fem"][i]["loud"] != engines["core"][i]["loud"]]
    return out


def main(argv: Sequence[str]) -> int:
    if len(argv) >= 4 and argv[0] == "consensus":
        docs = [json.loads(Path(p).read_text()) for p in argv[2:]]
        print(json.dumps({**consensus(docs), "agreement": labeller_agreement(docs)}, indent=1)); return 0
    if len(argv) >= 3 and argv[0] == "benchmark":
        rds = [json.loads(Path(argv[k + 1]).read_text()) for k, a in enumerate(argv) if a == "--reader"]; only = argv[argv.index("--only") + 1].split(",") if "--only" in argv else ()
        print(json.dumps(benchmark(json.loads(Path(argv[1]).read_text()), json.loads(Path(argv[2]).read_text()), None, None, rds, only), indent=1)); return 0
    print(__doc__); return 2


if __name__ == "__main__": raise SystemExit(main(sys.argv[1:]))
