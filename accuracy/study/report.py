#!/usr/bin/env python3
"""Study report: ratings (humans and AI) -> report.json and report.md. Tables only. No chat text, no chat ids in the markdown.

  python3 -m study.report --ratings ratings_human.jsonl ratings_ai.jsonl --out report_dir [--design study_design.jsonl] [--delta 0.10] [--primary-ai id1 id2]
                          [--n-boot 1000] [--seed 7] [--min-chats 30] [--min-pos 5]   (run from the accuracy folder)

Primary outcomes (pre-registered, see docs/STUDY_PROTOCOL.md), each tested as AI-human minus human-human with margin delta:
  H1  stage.wkappa        quadratic weighted kappa of the running stage per message (calm, T, I, E, B)
  H1  pos.TIE.within1     share of T, I, E marks placed within one message of the other rater (a miss counts against agreement)
  H2  pattern.alpha_masi  Krippendorff alpha with MASI distance on the sets of pattern keys (39 patterns)
  H2  group.alpha_masi    the same after collapsing the 39 patterns into the 6 effect groups
Verdict per test: non-inferior (lower 95% limit above -delta AND Holm-adjusted one-sided p below 0.025), inferior (upper limit below -delta), else inconclusive.
Overall: agreement is SHOWN only when every primary test of every primary AI rater is non-inferior. Anything else prints 'agreement is NOT shown'.
Marks: 'low n' under --min-chats chats (default 30); per pattern 'low n' under --min-pos positive chats (default 5)."""
import argparse, json, os
from . import ratings as R
from .agreement import Analysis, holm
from .library import Library, load_engine_library
import common as C

PRIMARY = {"stage.wkappa": ("H1", 0.10), "pos.TIE.within1": ("H1", 0.10), "pattern.alpha_masi": ("H2", 0.10), "group.alpha_masi": ("H2", 0.10)}
ALPHA_ONE_SIDED = 0.025


def load_design(path: str | None) -> tuple:
    """study_design.jsonl -> (weights {chat_id: w}, strata {chat_id: assigned stratum})."""
    if not path:
        return {}, {}
    rows = C.read_jsonl(path)
    return {r["chat_id"]: r["weight"] for r in rows}, {r["chat_id"]: r["stratum"] for r in rows}


def verdict_of(rec: dict, p_holm) -> str:
    if rec["lo"] is None or rec["diff"] is None:
        return "not estimable"
    if rec["hi"] < -rec["delta"]:
        return "inferior"
    if rec["lo"] > -rec["delta"] and p_holm is not None and p_holm < ALPHA_ONE_SIDED:
        return "non-inferior"
    return "inconclusive"


def build(rows: list, library: Library, design_path: str | None = None, delta: float | None = None, primary_ai: list | None = None, n_boot: int = 1000, seed: int = 7,
          min_chats: int = 30, min_pos: int = 5, load_reports: dict | None = None) -> dict:
    weights, strata = load_design(design_path)
    expl = {x["rater_id"] for x in rows if (x.get("meta") or {}).get("exploratory")}
    expl_rows = [x for x in rows if x["rater_id"] in expl or x["kind"] == "human"] if expl else []
    rows = [x for x in rows if x["rater_id"] not in expl]
    an = Analysis(rows, library, None, strata)                    # main analysis: unweighted (the sample is enriched on purpose); strata only shape the bootstrap
    prim = {m: (delta if delta is not None else d) for m, (_, d) in PRIMARY.items() if _usable(m, library)}
    ais = primary_ai or an.ais
    rep: dict = {"settings": {"n_boot": n_boot, "seed": seed, "delta": prim, "primary_ai": ais, "min_chats": min_chats, "min_pos": min_pos, "alpha_one_sided": ALPHA_ONE_SIDED,
                              "weighted_sensitivity": bool(weights), "levels": list(an.levels)}}
    rep["data"] = _data(rows, an, load_reports)
    bs = an.analyze(n_boot, seed, prim, [f"AH:{a}" for a in ais])          # the CIs and the non-inferiority test use the same draws
    rep["point"], rep["ci"] = bs["point"], bs["ci"]
    ni = bs["ni"]
    pv = {f"{c}|{m}": r["p"] for c, ms in ni.items() for m, r in ms.items()}
    adj = holm(pv)
    for c, ms in ni.items():
        for m, r in ms.items():
            r["p_holm"] = adj[f"{c}|{m}"]
            r["verdict"] = verdict_of(r, r["p_holm"])
    rep["noninferiority"] = ni
    verdicts = [r["verdict"] for ms in ni.values() for r in ms.values()]
    rep["overall"] = {"agreement_shown": bool(verdicts) and all(v == "non-inferior" for v in verdicts), "tests": len(verdicts),
                      "counts": {v: verdicts.count(v) for v in sorted(set(verdicts))}}
    rep["low_n"] = _low_n(rep, an, min_chats, min_pos, library)
    rep["matrices"] = {m: an.pairwise_matrix(m) for m in prim}
    rep["confusion"] = {cls: sorted(([a, b, n] for (a, b), n in an.pattern_confusion(cls).items()), key=lambda x: -x[2])[:15] for cls in ("HH", "AH")}
    rep["multi_rater"] = {"humans": an.multi_rater(an.humans) if len(an.humans) >= 2 else {}, "ai": an.multi_rater(an.ais) if len(an.ais) >= 2 else {}}
    rep["sensitivity"] = _sensitivity(an, rows, library, prim, ais, weights, strata, n_boot, seed)
    rep["exploratory"] = _exploratory(expl_rows, expl, library, strata, n_boot, seed) if expl else None
    return rep


def _exploratory(rows, expl, library, strata, n_boot, seed) -> dict:
    """Exploratory raters (the engine's FEM; its red flag is its E). Compared with the humans on the escalation-point outcomes only. No multiplicity control, not part of the verdict."""
    an = Analysis(rows, library, None, strata)
    ms = {"stage.wkappa": 0.10, "pos.TIE.within1": 0.10, "pos.E.within1": 0.10}
    r = an.analyze(min(n_boot, 300), seed, ms, [f"AH:{a}" for a in sorted(expl)])
    return {"raters": sorted(expl), "point": {c: {m: r["point"].get(c, {}).get(m) for m in list(ms) + ["pos.E.exact", "mark.E.kappa"]} for c in r["point"]}, "ni": r["ni"]}


def _usable(m: str, library: Library) -> bool:
    return not (m.startswith("group.") and "group" not in library.levels())


def _data(rows, an: Analysis, load_reports) -> dict:
    per = {}
    for r in rows:
        d = per.setdefault(r["rater_id"], {"kind": r["kind"], "chats": 0, "marks_missing": 0, "patterns_missing": 0, "flags": {}, "models": set(), "prompt_sha256": set()})
        d["chats"] += 1
        d["marks_missing"] += r["marks"] is None
        d["patterns_missing"] += r["patterns"] is None
        for f in r.get("flags") or []:
            d["flags"][f] = d["flags"].get(f, 0) + 1
        if r["kind"] == "ai":
            d["models"].add(str(r["meta"].get("model")))
            d["prompt_sha256"].add(json.dumps(r["meta"].get("prompt_sha256"), sort_keys=True))
    for d in per.values():
        d["models"], d["prompt_sha256"] = sorted(d["models"]), sorted(d["prompt_sha256"])
    overlap = {cls: (min(an.n_chats(a, b) for a, b in prs) if prs else 0) for cls, prs in an.pairs.items() if not cls.startswith("AH:")}
    return {"n_chats": len(an.chats), "n_rows": len(rows), "humans": an.humans, "ais": an.ais, "raters": per, "min_overlap_by_class": overlap, "load_reports": load_reports or {}}


def _low_n(rep, an, min_chats, min_pos, library) -> dict:
    out = {"classes": {cls: n < min_chats for cls, n in rep["data"]["min_overlap_by_class"].items()}, "patterns": {}, "groups": {}}
    for lv, key in (("pattern", "patterns"), ("group", "groups")):
        if lv not in an.levels:
            continue
        for k in library.labels(lv):
            out[key][k] = {cls: (rep["point"].get(cls, {}).get(f"{lv}.{k}.n_pos") or 0) < min_pos for cls in ("HH", "AH", "AA") if cls in rep["point"]}
    return out


def _sensitivity(an, rows, library, prim, ais, weights, strata, n_boot, seed) -> dict:
    out: dict = {"leave_one_human_out": {}, "weighted": None}
    if len(an.humans) >= 3:
        for h in an.humans:
            ni = an.noninferiority(prim, min(n_boot, 200), seed, [f"AH:{a}" for a in ais], exclude_raters=(h,))
            out["leave_one_human_out"][h] = {c: {m: {"diff": r["diff"], "lo": r["lo"], "ni": r["ni"]} for m, r in ms.items()} for c, ms in ni.items()}
    if weights:
        aw = Analysis(rows, library, weights, strata)
        ni = aw.noninferiority(prim, min(n_boot, 200), seed, [f"AH:{a}" for a in ais])
        out["weighted"] = {c: {m: {"diff": r["diff"], "lo": r["lo"], "hi": r["hi"], "ni": r["ni"]} for m, r in ms.items()} for c, ms in ni.items()}
    return out


# ---- markdown
def f2(v, nd=2):
    return "n/a" if v is None else f"{v:.{nd}f}"


def cell(rep, cls, m, nd=2):
    v = rep["point"].get(cls, {}).get(m)
    ci = rep["ci"].get(cls, {}).get(m)
    return "n/a" if v is None else f"{v:.{nd}f}" + (f" [{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]" if ci else "")


def render_md(rep: dict, library: Library) -> str:
    s, d = rep["settings"], rep["data"]
    classes = [c for c in ("HH", "AH", "AA") if c in rep["point"]]
    L = ["# Study report", "", f"Chats: {d['n_chats']}. Human raters: {len(d['humans'])}. AI raters: {len(d['ais'])}. Bootstrap draws: {s['n_boot']} (seed {s['seed']}), resampled over chats"
         + (" within strata" if s["weighted_sensitivity"] else "") + ".",
         "HH = human-human pairs, AH = AI-human pairs, AA = AI-AI pairs (descriptive). A class value is the mean over its pairs. Brackets are 95% bootstrap intervals.", ""]
    low = [c for c, v in rep["low_n"]["classes"].items() if v]
    if low:
        L += [f"**low n**: fewer than {s['min_chats']} chats rated by every pair in class {', '.join(low)}. Read those numbers as a rough guide only.", ""]
    if s["n_boot"] < 1000:
        L += [f"**Few bootstrap draws ({s['n_boot']}).** The smallest possible p-value is 1/{s['n_boot'] + 1}, so a non-inferiority verdict may be out of reach. Use 1000 or more for the real analysis.", ""]
    L += ["## Verdict", ""]
    L += ["**Agreement is shown: every primary test is non-inferior.**" if rep["overall"]["agreement_shown"] else
          "**Agreement is NOT shown.** At least one primary test is not non-inferior (inferior, inconclusive or not estimable). This is a statement about the data, not a finding that the AI is bad.", ""]
    L += ["## Primary tests: AI-human minus human-human", "", "| AI rater | outcome | AI-human | human-human | difference [95% CI] | margin | p (one-sided) | p Holm | verdict |", "|---|---|---|---|---|---|---|---|---|"]
    for c, ms in rep["noninferiority"].items():
        for m, r in ms.items():
            L.append(f"| {c[3:]} | {m} | {f2(r['ah'])} | {f2(r['hh'])} | {f2(r['diff'])}" + (f" [{f2(r['lo'])}, {f2(r['hi'])}]" if r["lo"] is not None else "") +
                     f" | -{r['delta']:.2f} | {f2(r['p'], 3)} | {f2(r['p_holm'], 3)} | {r['verdict']} |")
    L += ["", "## Escalation points (H1)", "", "| measure | " + " | ".join(classes) + " |", "|---|" + "---|" * len(classes)]
    rows = [("stage.wkappa", "Weighted kappa, running stage")] + [(f"pos.{m}.within1", f"{m} within 1 message") for m in ("T", "I", "E", "B")] + [("pos.TIE.within1", "T, I, E within 1 message"), ("pos.TIE.exact", "T, I, E same message")] + \
           [(f"pos.{m}.alpha", f"{m} position, Krippendorff alpha (interval)") for m in ("T", "I", "E", "B")] + \
           [(f"mark.{m}.kappa", f"{m} present, Cohen kappa") for m in ("T", "I", "E", "B", "tox", "hr", "de")] + [(f"mark.{m}.pabak", f"{m} present, PABAK") for m in ("T", "I", "E", "B", "tox", "hr", "de")] + \
           [(f"msg.{m}.kappa", f"{m} per message, Cohen kappa") for m in ("tox", "hr", "de")]
    for m, name in rows:
        L.append(f"| {name} | " + " | ".join(cell(rep, c, m) for c in classes) + " |")
    L += ["", "Within-1 counts a missed mark as a disagreement. A kappa is n/a when a rater never varies (nothing to measure).", ""]
    for lv, title in (("pattern", "Pattern naming, 39 patterns (H2)"), ("group", "Pattern naming, 6 effect groups (H2)"), ("family", "Pattern naming, coarse families (secondary)")):
        if lv not in rep["settings"]["levels"]:
            continue
        L += [f"## {title}", "", "| measure | " + " | ".join(classes) + " |", "|---|" + "---|" * len(classes)]
        for m, name in ((f"{lv}.alpha_masi", "Krippendorff alpha, MASI sets"), (f"{lv}.micro_kappa", "Micro kappa (all chat x label cells)"), (f"{lv}.micro_pabak", "Micro PABAK"),
                        (f"{lv}.macro_kappa", "Macro kappa (labels with any positive)"), (f"{lv}.set_exact", "Same set of labels"), (f"{lv}.mean_jaccard", "Mean Jaccard")):
            L.append(f"| {name} | " + " | ".join(cell(rep, c, m) for c in classes) + " |")
        L += ["", "| label | positives HH | kappa HH | kappa AH | PABAK HH | PABAK AH | prevalence (HH) |", "|---|---|---|---|---|---|---|"]
        key = "patterns" if lv == "pattern" else "groups"
        for k in library.labels(lv):
            lown = rep["low_n"].get(key, {}).get(k, {})
            n_pos = rep["point"].get("HH", {}).get(f"{lv}.{k}.n_pos")
            mark = " (low n)" if lown.get("HH") or lown.get("AH") else ""
            L.append(f"| {k}{mark} | {f2(n_pos, 1)} | {cell(rep, 'HH', f'{lv}.{k}.kappa')} | {cell(rep, 'AH', f'{lv}.{k}.kappa')} | {f2(rep['point'].get('HH', {}).get(f'{lv}.{k}.pabak'))} | "
                     f"{f2(rep['point'].get('AH', {}).get(f'{lv}.{k}.pabak'))} | {f2(rep['point'].get('HH', {}).get(f'{lv}.{k}.prev'))} |")
        L += [""]
        if lv == "pattern":
            L += [f"Per-pattern rows marked low n have fewer than {s['min_pos']} chats where either rater of a pair named the pattern. Intervals for them are not shown. PABAK is the safer number for rare patterns; kappa falls when prevalence is low.", ""]
    for cls, name in (("HH", "human-human"), ("AH", "AI-human")):
        top = rep["confusion"].get(cls) or []
        if top:
            L += [f"## Most frequent confusions, {name}", "", "One rater names the first pattern where the other names the second (none = no pattern). Counts of chats.", "", "| first rater | second rater | chats |", "|---|---|---|"]
            L += [f"| {a} | {b} | {n} |" for a, b, n in top[:10]] + [""]
    mr = rep["multi_rater"]
    if mr["humans"] or mr["ai"]:
        L += ["## All raters of one kind together (descriptive)", "", "| measure | humans | AI |", "|---|---|---|"]
        for k in sorted(set(mr["humans"]) | set(mr["ai"])):
            L.append(f"| {k} | {f2(mr['humans'].get(k))} | {f2(mr['ai'].get(k))} |")
        L += [""]
    L += ["## Pairwise matrices", ""]
    for m, mat in rep["matrices"].items():
        raters = list(mat)
        L += [f"**{m}**", "", "| | " + " | ".join(raters) + " |", "|---|" + "---|" * len(raters)]
        L += [f"| {a} | " + " | ".join("" if a == b else f2(mat[a].get(b)) for b in raters) + " |" for a in raters] + [""]
    sens = rep["sensitivity"]
    if sens["leave_one_human_out"]:
        L += ["## Sensitivity: leave one human rater out", "", "| left out | AI rater | outcome | difference | lower limit | non-inferior |", "|---|---|---|---|---|---|"]
        for h, cs in sens["leave_one_human_out"].items():
            for c, ms in cs.items():
                L += [f"| {h} | {c[3:]} | {m} | {f2(r['diff'])} | {f2(r['lo'])} | {r['ni']} |" for m, r in ms.items()]
        L += [""]
    if sens["weighted"]:
        L += ["## Sensitivity: re-weighted to the candidate pool (approximate design weights)", "", "| AI rater | outcome | difference [95% CI] | non-inferior |", "|---|---|---|---|"]
        for c, ms in sens["weighted"].items():
            L += [f"| {c[3:]} | {m} | {f2(r['diff'])} [{f2(r['lo'])}, {f2(r['hi'])}] | {r['ni']} |" for m, r in ms.items()]
        L += [""]
    ex = rep.get("exploratory")
    if ex:
        L += ["## Exploratory: the engine's red flag (first message at S3 or higher)", "", "The engine's red flag is its E mark. This table is not part of the verdict and has no multiplicity control.", "",
              "| rater | E within 1 | E same message | stage kappa | T, I, E within 1 | difference to human-human, T, I, E within 1 [95% CI] |", "|---|---|---|---|---|---|"]
        hh = ex["point"].get("HH", {})
        L.append(f"| human-human | {f2(hh.get('pos.E.within1'))} | {f2(hh.get('pos.E.exact'))} | {f2(hh.get('stage.wkappa'))} | {f2(hh.get('pos.TIE.within1'))} | |")
        for rid in ex["raters"]:
            p = ex["point"].get(f"AH:{rid}", {})
            q = ex["ni"].get(f"AH:{rid}", {}).get("pos.TIE.within1", {})
            L.append(f"| {rid} vs humans | {f2(p.get('pos.E.within1'))} | {f2(p.get('pos.E.exact'))} | {f2(p.get('stage.wkappa'))} | {f2(p.get('pos.TIE.within1'))} | "
                     f"{f2(q.get('diff'))}" + (f" [{f2(q.get('lo'))}, {f2(q.get('hi'))}]" if q.get("lo") is not None else "") + " |")
        L += [""]
    L += ["## Data", "", "| rater | kind | chats | marks missing | patterns missing | flags | model |", "|---|---|---|---|---|---|---|"]
    for rid, v in sorted(d["raters"].items()):
        L.append(f"| {rid} | {v['kind']} | {v['chats']} | {v['marks_missing']} | {v['patterns_missing']} | {', '.join(f'{k} {n}' for k, n in sorted(v['flags'].items())) or ''} | {', '.join(v['models'])} |")
    L += ["", "Missing marks or patterns are missing data (an unreadable AI answer or an unanswered question), never counted as 'none'. A pair uses only the chats both raters answered.", ""]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ratings", nargs="+", required=True); ap.add_argument("--out", required=True); ap.add_argument("--design")
    ap.add_argument("--delta", type=float); ap.add_argument("--primary-ai", nargs="*"); ap.add_argument("--n-boot", type=int, default=1000); ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--min-chats", type=int, default=30); ap.add_argument("--min-pos", type=int, default=5)
    o = ap.parse_args(argv)
    lib = load_engine_library()
    rows, reps = [], {}
    for p in o.ratings:
        r, rp = R.read_ratings(p, lib)
        rows += r
        reps[os.path.basename(p)] = rp
    rep = build(rows, lib, o.design, o.delta, o.primary_ai, o.n_boot, o.seed, o.min_chats, o.min_pos, reps)
    os.makedirs(o.out, exist_ok=True)
    clean = {k: v for k, v in rep.items()}
    C.write_json(os.path.join(o.out, "report.json"), _jsonable(clean))
    with open(os.path.join(o.out, "report.md"), "w", encoding="utf-8") as f:
        f.write(render_md(rep, lib))
    print(("Agreement shown" if rep["overall"]["agreement_shown"] else "Agreement NOT shown") + f" ({rep['overall']['counts']}). Wrote {o.out}/report.json and report.md")


def _jsonable(x):
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, set):
        return sorted(x)
    return x


if __name__ == "__main__":
    main()
