#!/usr/bin/env python3
"""Enriched stratified sampling for the study.

  python3 -m study.sample candidates.jsonl --out-dir study_out [--exclude train.jsonl heldout.jsonl hashes.txt ...] [--n-per-pattern 12] [--n-calm 40] [--n-random 40]
                          [--min-conf possible] [--seed 2026] [--prefix ""] [--min-msgs 4] [--max-msgs 60]   (run from the accuracy folder)

candidates.jsonl: rows {"id", "messages": [{"who","text"}], "source": "sample"|"real", "consent": bool} (the marks-task / Teach item shape; extra fields are ignored). People are already masked (P1, P2).
Steps
  1. Drop chats outside the message limits, exact duplicates (same normalised text) and chats whose text hash is in an --exclude file (training data, the held-out set, the Teach queue).
  2. Run the engine's 39 pattern detectors on every chat (ptb_app.pattern_detect.detect). A pattern a detector finds at --min-conf or above is a PRE-SCREEN hit. A hit is not a label.
     The raters decide. The detectors only enrich the sample so that rare patterns appear often enough to measure agreement.
  3. Draw, in this order, with a seeded hash order (a simple random draw inside each step):
       random   --n-random chats from the whole pool (the prevalence anchor)
       calm     --n-calm chats from the leftover chats with no hit
       patterns every leftover chat belongs to ONE stratum: its rarest hit pattern (rarest = fewest candidates in the pool). From the rarest stratum up, draw chats until the sample holds
                --n-per-pattern chats with a hit for that pattern (hits in chats already drawn count). A second pass tops up from other strata for patterns still short.
  4. Inclusion probability of a chat = p_random + (1 - p_random) x (drawn / size) of its stratum, with p_random = n_random / pool. Weight = 1 / probability.
     The top-up rule depends on earlier draws, so these are APPROXIMATE design weights: use them for re-weighting prevalence as a sensitivity analysis, not as exact survey weights.
  5. Patterns with fewer than --n-per-pattern candidates in the pool are reported as shortfalls, with the number available.
Writes to --out-dir:
  study_sample.jsonl   what the raters get (the Teach queue shape: blank reader marks, an opaque id, order shuffled; no stratum, no hit, no weight)
  study_design.jsonl   PRIVATE: id, original id, text hash, stratum, drawn_as, hits, probability, weight (the report reads this; raters never do)
  sample_report.md     tables only, no chat text"""
import argparse, hashlib, json, os, re, sys
from collections import Counter
import common as C
from active_select import queue_item
from .library import Library, load_engine_library

CONF = {"possible": 0, "likely": 1, "clear": 2}
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def load_exclude_hashes(paths) -> set:
    """Files of chats to keep out. JSONL rows with "messages" (hashed with the same normalised text hash as everywhere), rows with "text_hash", or a text file with one 64-hex hash per line."""
    out: set = set()
    for p in paths:
        with open(p, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                if HEX64.match(line):
                    out.add(line)
                    continue
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if isinstance(d, dict) and d.get("messages"):
                    out.add(C.text_hash(d["messages"]))
                elif isinstance(d, dict) and d.get("text_hash"):
                    out.add(d["text_hash"])
                elif isinstance(d, list):                       # a whole JSON array on one line
                    out.update(C.text_hash(r["messages"]) for r in d if isinstance(r, dict) and r.get("messages"))
    return out


def engine_detector(min_conf: str = "possible"):
    """-> detect(messages) -> set of pattern keys found at min_conf or above, with the engine's own detectors."""
    from ptb_app import pattern_detect as PD
    floor = CONF[min_conf]

    def detect(messages: list) -> set:
        msgs = [{"who": m.get("who", "?"), "text": m.get("text", ""), "n": i + 1} for i, m in enumerate(messages)]
        return {x["key"] for x in PD.detect(msgs) if CONF.get(x.get("confidence"), 0) >= floor}
    return detect


def _order(seed, cid: str) -> str:
    return hashlib.sha256(f"{seed}|{cid}".encode()).hexdigest()


def prepare(rows: list, exclude_hashes: set, min_msgs: int = 4, max_msgs: int = 60) -> tuple:
    """-> (candidates [{id, messages, source, consent, text_hash}], counts of what was dropped)."""
    seen, out = set(), []
    drop = Counter()
    for r in rows:
        msgs = r.get("messages") or []
        if not min_msgs <= len(msgs) <= max_msgs:
            drop["outside_message_limits"] += 1
            continue
        h = C.text_hash(msgs)
        if h in exclude_hashes:
            drop["excluded_hash"] += 1
            continue
        if h in seen:
            drop["duplicate"] += 1
            continue
        seen.add(h)
        out.append({"id": str(r["id"]), "messages": msgs, "source": r.get("source", "sample"), "consent": bool(r.get("consent")), "text_hash": h})
    return out, dict(drop)


def choose(cands: list, hits: dict, keys: list, n_per_pattern: int, n_calm: int, n_random: int, seed) -> tuple:
    """Pure selection. cands: prepared candidates; hits: {id: set of keys}. -> (design rows (no text), report dict)."""
    ids = [c["id"] for c in cands]
    ordr = {i: _order(seed, i) for i in ids}
    ranked = sorted(ids, key=lambda i: ordr[i])
    pool_n = len(ids)
    cand_count = {k: sum(1 for i in ids if k in hits[i]) for k in keys}
    rare = sorted((k for k in keys if cand_count[k]), key=lambda k: (cand_count[k], k))
    rank_of = {k: n for n, k in enumerate(rare)}

    def stratum(i):
        h = [k for k in hits[i] if k in rank_of]
        return "pat:" + min(h, key=lambda k: rank_of[k]) if h else "calm"
    assigned = {i: stratum(i) for i in ids}
    drawn_as: dict = {}
    # 1. random
    n_r = min(n_random, pool_n)
    for i in ranked[:n_r]:
        drawn_as[i] = "random"
    left = [i for i in ranked if i not in drawn_as]
    # 2. calm
    calm_left = [i for i in left if assigned[i] == "calm"]
    for i in calm_left[:n_calm]:
        drawn_as[i] = "stratified"
    pos = Counter(k for i in drawn_as for k in hits[i])
    # 3. pattern strata, rarest first
    for k in rare:
        need = n_per_pattern - pos[k]
        for i in [x for x in left if assigned[x] == "pat:" + k and x not in drawn_as][:max(0, need)]:
            drawn_as[i] = "stratified"
            pos.update(hits[i])
    # 4. top-up from other strata
    for k in rare:
        need = n_per_pattern - pos[k]
        if need <= 0:
            continue
        pool = [x for x in left if x not in drawn_as and k in hits[x]]
        short = {j for j in rare if pos[j] < n_per_pattern}
        pool.sort(key=lambda x: (-len(hits[x] & short), ordr[x]))
        for i in pool[:need]:
            drawn_as[i] = "topup"
            pos.update(hits[i])
    # inclusion probabilities
    size = Counter(assigned[i] for i in left)
    taken = Counter(assigned[i] for i in drawn_as if drawn_as[i] != "random")
    p_r = n_r / pool_n if pool_n else 0.0
    design = []
    for i in ranked:
        if i not in drawn_as:
            continue
        a = assigned[i]
        p_h = min(1.0, taken[a] / max(1, size[a]))
        p = min(1.0, p_r + (1 - p_r) * p_h)
        design.append({"id": i, "stratum": a, "drawn_as": drawn_as[i], "hits": sorted(hits[i]), "probability": round(p, 6), "weight": round(1 / p, 6)})
    rep = {"pool": pool_n, "sample": len(design), "p_random": p_r,
           "strata": {a: {"size_left": size[a], "drawn": taken[a]} for a in sorted(size)},
           "patterns": {k: {"candidates": cand_count[k], "sampled_hits": pos[k], "shortfall": max(0, n_per_pattern - pos[k]),
                            "short_because": ("fewer candidates than the target" if cand_count[k] < n_per_pattern else "") if pos[k] < n_per_pattern else ""} for k in keys},
           "drawn_as": dict(Counter(d["drawn_as"] for d in design))}
    return design, rep


def opaque_id(seed, original: str, prefix: str = "") -> str:
    return prefix + "s_" + hashlib.sha256(f"{seed}|id|{original}".encode()).hexdigest()[:10]


def run(rows: list, library: Library, exclude_hashes: set = frozenset(), n_per_pattern: int = 12, n_calm: int = 40, n_random: int = 40, seed=2026, prefix: str = "",
        min_msgs: int = 4, max_msgs: int = 60, detect=None, min_conf: str = "possible") -> dict:
    """-> {"queue": [...], "design": [...], "report": {...}}. detect(messages) -> set of keys (default: the engine's detectors)."""
    cands, dropped = prepare(rows, set(exclude_hashes), min_msgs, max_msgs)
    detect = detect or engine_detector(min_conf)
    hits = {}
    for c in cands:
        hits[c["id"]] = {k for k in detect(c["messages"]) if k in library.keys}
    design, rep = choose(cands, hits, library.keys, n_per_pattern, n_calm, n_random, seed)
    by_id = {c["id"]: c for c in cands}
    oid = {d["id"]: opaque_id(seed, d["id"], prefix) for d in design}
    if len(set(oid.values())) != len(oid):
        raise ValueError("opaque id collision: change --seed or --prefix")
    queue = []
    for d in design:
        c = by_id[d["id"]]
        u = int(_order(seed, "q" + d["id"])[:8], 16) / 0xFFFFFFFF
        queue.append(queue_item(oid[d["id"]], c["messages"], {}, {}, "blank", "blank", c["source"], c["consent"], "study sample", round(u, 6)))
    queue.sort(key=lambda q: q["score"])
    design_out = [{**d, "chat_id": oid[d["id"]], "orig_id": d["id"], "text_hash": by_id[d["id"]]["text_hash"], "n_messages": len(by_id[d["id"]]["messages"])} for d in design]
    for d in design_out:
        del d["id"]
    design_out.sort(key=lambda d: d["chat_id"])
    rep.update({"dropped": dropped, "params": {"n_per_pattern": n_per_pattern, "n_calm": n_calm, "n_random": n_random, "seed": seed, "min_conf": min_conf, "min_msgs": min_msgs, "max_msgs": max_msgs},
                "detector_positive_chats": sum(1 for c in cands if hits[c["id"]]), "candidates": len(cands)})
    return {"queue": queue, "design": design_out, "report": rep}


def render_report(rep: dict, library: Library) -> str:
    p = rep["params"]
    L = ["# Study sample report", "",
         f"Candidates after cleaning: {rep['candidates']} (pre-screen hit in {rep['detector_positive_chats']}). Sample: {rep['sample']} chats. Seed {p['seed']}.",
         f"Targets: {p['n_per_pattern']} chats with a pre-screen hit per pattern, {p['n_calm']} calm, {p['n_random']} random. Engine hit level: {p['min_conf']} or above.",
         "Dropped before sampling: " + (", ".join(f"{k} {v}" for k, v in sorted(rep["dropped"].items())) or "none") + ".", "",
         "A pre-screen hit is the engine's detector firing. It is not a label: the raters decide what each chat shows.", "",
         "## Drawn how", "", "| drawn as | chats |", "|---|---|"]
    L += [f"| {k} | {v} |" for k, v in sorted(rep["drawn_as"].items())]
    L += ["", "## Strata", "", "| stratum | size (after random draw) | drawn |", "|---|---|---|"]
    L += [f"| {a} | {v['size_left']} | {v['drawn']} |" for a, v in rep["strata"].items()]
    L += ["", "## Patterns", "", "| pattern | candidates with a hit | hits in the sample | shortfall |", "|---|---|---|---|"]
    short = []
    for k in library.keys:
        v = rep["patterns"][k]
        L.append(f"| {k} | {v['candidates']} | {v['sampled_hits']} | {v['shortfall'] or ''} |")
        if v["shortfall"]:
            short.append(f"{k}: {v['candidates']} candidate(s), {v['sampled_hits']} in the sample, {v['shortfall']} short ({v['short_because'] or 'could not be filled'})")
    L += ["", "## Shortfalls", ""] + ([f"- {s}" for s in short] if short else ["None: every pattern has at least the target number of pre-screen hits."])
    if short:
        L += ["", "For these patterns agreement cannot be measured with the planned precision. Add candidate chats (more corpora, the owner's own chats) or report them as not estimable."]
    L += ["", "Weights: probability = p_random + (1 - p_random) x drawn / size of the stratum. They are approximate (see the header of sample.py). Use them for re-weighting prevalence only as a sensitivity analysis.", ""]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("candidates"); ap.add_argument("--out-dir", required=True); ap.add_argument("--exclude", nargs="*", default=[])
    ap.add_argument("--n-per-pattern", type=int, default=12); ap.add_argument("--n-calm", type=int, default=40); ap.add_argument("--n-random", type=int, default=40)
    ap.add_argument("--min-conf", choices=list(CONF), default="possible"); ap.add_argument("--seed", default="2026"); ap.add_argument("--prefix", default="")
    ap.add_argument("--min-msgs", type=int, default=4); ap.add_argument("--max-msgs", type=int, default=60)
    o = ap.parse_args(argv)
    lib = load_engine_library()
    rows = C.read_jsonl(o.candidates)
    res = run(rows, lib, load_exclude_hashes(o.exclude), o.n_per_pattern, o.n_calm, o.n_random, o.seed, o.prefix, o.min_msgs, o.max_msgs, None, o.min_conf)
    C.write_jsonl(os.path.join(o.out_dir, "study_sample.jsonl"), res["queue"])
    C.write_jsonl(os.path.join(o.out_dir, "study_design.jsonl"), res["design"])
    with open(os.path.join(o.out_dir, "sample_report.md"), "w", encoding="utf-8") as f:
        f.write(render_report(res["report"], lib))
    short = [k for k, v in res["report"]["patterns"].items() if v["shortfall"]]
    print(f"{res['report']['sample']} chats sampled from {res['report']['candidates']}; patterns short of the target: {len(short)}")


if __name__ == "__main__":
    main()
