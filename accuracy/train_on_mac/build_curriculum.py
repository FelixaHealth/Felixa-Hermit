#!/usr/bin/env python3
"""Staged training data on top of build_dataset.py: weak data first, gold last.

  python3 build_curriculum.py teach_train.jsonl --heldout teach_heldout.jsonl --weak weak_cga_wiki.jsonl weak_conda.jsonl --out data/ [--consensus agg/consensus_gold.jsonl]

Writes (mlx-lm chat format, the same examples build_dataset.py writes):
  data/stage0/train.jsonl   weak data only, capped (--weak-max-share, default 0.6 of ALL training examples counting gold repeats), balanced by label type and calm/escalated
  data/stage0/valid.jsonl   gold validation (never weak)
  data/stage1/train.jsonl   gold training items repeated --gold-repeat times (default 3), shuffled per repeat; stage 1 always runs last
  data/stage1/valid.jsonl   the same gold validation
  data/manifest.json        counts, shares, sha256 of every file and input, mapping hash, seed, licences
Validation is chosen from GOLD by the same hash rule as build_dataset.py. Held-out comes from the held-out export only and is never written here.

It stops with an error when
  - a gold row is flagged held_out or its id hashes into the held-out set,
  - an id of the held-out file appears in the gold or weak data,
  - any gold or weak item has the same normalised text hash as a held-out item,
  - a weak row is not flagged weak, is flagged held_out or has a source other than weak:<corpus>.
Weak items that copy a gold item are dropped (gold wins); weak copies of each other keep the first.
Teach-queue items of public corpora (ids weak_...) count as gold only when --consensus has them (two raters agreed); bench_ items never train.
By default weak items whose I mark is unknown (toxic but no I) are dropped (--keep-tie-unknown to keep them)."""
import argparse, hashlib, json, math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
import build_dataset as BD
import research_tasks as R

LICENCES = {"civil_comments": "CC0-1.0", "cga_wiki": "UNVERIFIED", "cga_cmv": "UNVERIFIED", "conda": "UNVERIFIED"}


class CurriculumError(SystemExit):
    pass


def _fail(msg: str):
    raise CurriculumError("ERROR: " + msg)


def _hash_order(items: list, seed: int, salt: str = "") -> list:
    return sorted(items, key=lambda i: hashlib.sha256(f"{seed}|{salt}|{i['id']}".encode()).hexdigest())


# ---- gold
def prepare_gold(rows: list, consensus_rows: list | None, heldout_share: float, consensus_only: bool = False) -> tuple:
    """Raw gold rows -> (rows to train on, report). Refuses held-out rows."""
    rep = {"bench_excluded": 0, "teach_weak_without_consensus": 0, "consensus_rows_used": 0}
    for r in rows:
        if r.get("held_out"):
            _fail("A held-out row is in the training file. Export the training set only (/api/teach/export/train).")
        if C.held_out_id(r["id"], heldout_share):
            _fail(f"Gold item {r['id']} hashes into the held-out set (share {heldout_share}). The export or --heldout-share is wrong; nothing was written.")
    cons = {(r["id"], r["block"]): r for r in (consensus_rows or [])}
    for r in cons.values():
        if r.get("held_out") or C.held_out_id(r["id"], heldout_share):
            _fail(f"Consensus row {r['id']} is held out. Run aggregate.py on the training export only.")
    out, seen = [], set()
    for r in rows:
        k = (r["id"], r["block"])
        if r["id"].startswith(C.BENCH_PREFIX):
            rep["bench_excluded"] += 1
            continue
        if k in cons:
            out.append(cons[k]); seen.add(k); rep["consensus_rows_used"] += 1
        elif r["id"].startswith(C.WEAK_PREFIX):
            rep["teach_weak_without_consensus"] += 1
        elif not consensus_only:
            out.append(r)
    out += [r for k, r in cons.items() if k not in seen and not r["id"].startswith(C.BENCH_PREFIX)]
    return out, rep


# ---- weak
def check_weak_rows(rows: list):
    for r in rows:
        if not r.get("weak") or not str(r.get("source", "")).startswith("weak:") or r.get("held_out"):
            _fail(f"Weak file row {str(r.get('id'))[:40]} is not a weak row (needs weak=true, source weak:<corpus>, held_out=false).")


def water_fill(avail: dict, weights: dict, cap: int) -> dict:
    """Integer allocation of `cap` over kinds in proportion to weights, never above avail; unused share moves to the other kinds."""
    alloc = {k: 0 for k in avail}
    remaining, active = cap, {k for k, a in avail.items() if a > 0 and weights.get(k, 0) > 0}
    while remaining > 0 and active:
        tw = sum(weights[k] for k in active)
        gave = 0
        for k in sorted(active):
            give = min(int(remaining * weights[k] / tw), avail[k] - alloc[k])
            alloc[k] += give; gave += give
        if gave == 0:
            for k in sorted(active, key=lambda k: (-weights[k], k)):
                if gave < remaining and alloc[k] < avail[k]:
                    alloc[k] += 1; gave += 1
        remaining -= gave
        active = {k for k in active if alloc[k] < avail[k]}
    return alloc


def kind_of(it: dict) -> str:
    m = it["marks"]
    return "high_risk" if m.get("hr") else "derailed" if m.get("I") is not None else "toxic" if m.get("tox") else "calm"


def balanced_pick(items: list, cap: int, calm_share: float = 0.4, seed: int = 7) -> list:
    """Up to `cap` weak items: calm_share calm, the rest split evenly across the escalated kinds present; inside a kind, corpora take turns."""
    groups: dict = {}
    for it in _hash_order(items, seed):
        groups.setdefault(kind_of(it), []).append(it)
    esc = [k for k in groups if k != "calm"]
    weights = {"calm": calm_share, **{k: (1 - calm_share) / len(esc) for k in esc}} if esc else {"calm": 1.0}
    alloc = water_fill({k: len(v) for k, v in groups.items()}, weights, cap)
    out = []
    for k in sorted(groups):
        by_corpus: dict = {}
        for it in groups[k]:
            by_corpus.setdefault(it["corpus"], []).append(it)
        order, queues = [], [by_corpus[c] for c in sorted(by_corpus)]
        while any(queues):
            for q in queues:
                if q:
                    order.append(q.pop(0))
        out += order[: alloc[k]]
    return out


def weak_items(rows: list) -> list:
    """Weak export-shaped rows -> items {id, corpus, messages, marks, tie_known, unsure, text_hash}."""
    merged = BD.merge(rows)
    meta = {r["id"]: r for r in rows}
    out = []
    for iid, it in merged.items():
        r = meta[iid]
        out.append({"id": iid, "corpus": r["source"].split(":", 1)[1], "messages": it["messages"], "marks": it["marks"], "tie_known": r.get("tie_known", True),
                    "unsure": r.get("unsure", []), "text_hash": C.text_hash(it["messages"]), "mapping_hash": r.get("mapping_hash")})
    return sorted(out, key=lambda i: i["id"])


# ---- build
def build(gold_rows: list, weak_rows: list, heldout_rows: list | None, out_dir: str, weak_max_share: float = 0.6, gold_repeat: int = 3, seed: int = 7,
          valid_share: float = 0.10, heldout_share: float = C.HELD_OUT_SHARE, calm_share: float = 0.4, keep_tie_unknown: bool = False, drop_unsure: bool = False,
          consensus_rows: list | None = None, consensus_only: bool = False, inputs: dict | None = None, max_seq_tokens: int = 3700,
          research_rows: list | None = None) -> dict:
    if not 0 <= weak_max_share < 1:
        _fail("--weak-max-share must be at least 0 and below 1.")
    if gold_repeat < 1:
        _fail("--gold-repeat must be 1 or more.")
    gold_rows, grep = prepare_gold(gold_rows, consensus_rows, heldout_share, consensus_only)
    check_weak_rows(weak_rows)
    held_ids, held_hashes = set(), set()
    for it in C.items_from_rows(heldout_rows or []).values():
        held_hashes.add(C.text_hash(it["messages"]))
    held_ids = {r["id"] for r in (heldout_rows or [])}
    gold = BD.merge(gold_rows)
    weak = weak_items(weak_rows)
    # mlx-lm cuts an example at max_seq_length FROM THE END, and the answer is at the end: a too-long example teaches nothing and still costs memory. Leave them out and say so.
    from marks_task import SYSTEM
    too_long_gold = sorted(k for k, g in gold.items() if C.est_tokens(g["messages"], SYSTEM) > max_seq_tokens)
    gold = {k: g for k, g in gold.items() if k not in set(too_long_gold)}
    n_weak_all = len(weak)
    weak = [w for w in weak if C.est_tokens(w["messages"], SYSTEM) <= max_seq_tokens]
    too_long_weak = n_weak_all - len(weak)
    leak_ids = (held_ids & set(gold)) | (held_ids & {w["id"] for w in weak})
    if leak_ids:
        _fail(f"{len(leak_ids)} held-out id(s) appear in the training data (first: {sorted(leak_ids)[0][:40]}). Nothing was written.")
    gold_hash = {C.text_hash(g["messages"]): k for k, g in gold.items()}
    leak_gold = set(gold_hash) & held_hashes
    if leak_gold:
        _fail(f"{len(leak_gold)} gold item(s) have the same text as a held-out item. Nothing was written.")
    leak_weak = [w["id"] for w in weak if w["text_hash"] in held_hashes]
    if leak_weak:
        _fail(f"{len(leak_weak)} weak item(s) have the same text as a held-out item (first: {leak_weak[0][:40]}). Nothing was written.")
    research = {"train": [], "valid": []}                      # Research Lab chats count as gold: two raters agreed on them
    for chat, ex in R.examples(research_rows or [], max_seq_tokens):
        research[BD.split(chat, valid_share)].append(ex)
    if not research["valid"] and len(research["train"]) > 1:
        research["valid"].append(research["train"].pop())
    if not gold and not research["train"]:
        _fail("No complete gold items. Stage 1 and validation need gold.")
    drops = {"weak_copy_of_gold": 0, "weak_duplicate": 0, "weak_tie_unknown": 0, "weak_unsure": 0, "weak_too_long": too_long_weak, "gold_too_long": len(too_long_gold)}
    kept, seen = [], set()
    for w in weak:
        if w["text_hash"] in gold_hash:
            drops["weak_copy_of_gold"] += 1
        elif w["text_hash"] in seen:
            drops["weak_duplicate"] += 1
        elif not w["tie_known"] and not keep_tie_unknown:
            drops["weak_tie_unknown"] += 1
        elif w["unsure"] and drop_unsure:
            drops["weak_unsure"] += 1
        else:
            seen.add(w["text_hash"]); kept.append(w)
    # gold split: validation by hash of id, gold only
    split = {"train": [], "valid": []}
    for k in sorted(gold):
        split[BD.split(k, valid_share)].append(k)
    if not split["valid"] and len(split["train"]) > 1:
        split["valid"].append(split["train"].pop())
    if not split["train"] and not research["train"]:
        _fail("Not enough gold items for a training and a validation part.")
    gold_train = [{"id": k, **gold[k]} for k in split["train"]]
    valid = [BD.example(gold[k]) for k in split["valid"]] + research["valid"]
    stage1 = []
    for rep in range(gold_repeat):
        stage1 += [BD.example(g) for g in _hash_order(gold_train, seed, f"rep{rep}")] + research["train"]
    cap = int(math.floor(weak_max_share / (1 - weak_max_share) * len(stage1))) if weak_max_share > 0 else 0
    picked = balanced_pick(kept, cap, calm_share, seed)
    stage0 = [BD.example(w) for w in _hash_order(picked, seed, "s0")]
    files = {"stage0/train.jsonl": stage0, "stage0/valid.jsonl": valid, "stage1/train.jsonl": stage1, "stage1/valid.jsonl": valid}
    for rel, ex in files.items():
        C.write_jsonl(os.path.join(out_dir, rel), ex)
    total = len(stage0) + len(stage1)
    by_kind: dict = {}
    for w in picked:
        by_kind[kind_of(w)] = by_kind.get(kind_of(w), 0) + 1
    by_corpus: dict = {}
    for w in picked:
        by_corpus[w["corpus"]] = by_corpus.get(w["corpus"], 0) + 1
    man = {"schema": 1, "seed": seed,
           "params": {"weak_max_share": weak_max_share, "gold_repeat": gold_repeat, "valid_share": valid_share, "heldout_share": heldout_share, "calm_share": calm_share,
                      "keep_tie_unknown": keep_tie_unknown, "drop_unsure": drop_unsure, "consensus_only": consensus_only},
           "counts": {"research_train": len(research["train"]), "research_valid": len(research["valid"]), "gold_items": len(gold), "gold_train_items": len(gold_train), "gold_valid_items": len(valid), "weak_rows_items": len(weak), "weak_after_filters": len(kept),
                      "weak_used": len(stage0), "stage0_train": len(stage0), "stage1_train": len(stage1), "valid": len(valid), "heldout_items_checked": len(held_ids)},
           "weak_by_kind": dict(sorted(by_kind.items())), "weak_by_corpus": dict(sorted(by_corpus.items())), "dropped": drops, "gold_rows": grep, "max_seq_tokens": max_seq_tokens, "gold_too_long_ids": too_long_gold,
           "shares": {"weak_of_all_training_examples": (len(stage0) / total) if total else 0.0, "gold_of_all_training_examples": (len(stage1) / total) if total else 0.0,
                      "weak_of_unique_items": len(stage0) / ((len(stage0) + len(gold_train)) or 1)},
           "heldout_checked": heldout_rows is not None, "mapping_hashes": sorted({w["mapping_hash"] for w in picked if w.get("mapping_hash")}),
           "licences": {c: LICENCES.get(c, "UNVERIFIED") for c in sorted(by_corpus)}, "inputs": inputs or {},
           "files": {rel: C.sha256_file(os.path.join(out_dir, rel)) for rel in sorted(files)},
           "note": "Weak labels are proxies from public corpora. They pretrain (stage 0) and never enter validation, held-out or the human ceiling."}
    C.write_json(os.path.join(out_dir, "manifest.json"), man)
    return man


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("gold_jsonl"); ap.add_argument("--heldout"); ap.add_argument("--no-heldout-check", action="store_true")
    ap.add_argument("--weak", nargs="*", default=[]); ap.add_argument("--out", default="data"); ap.add_argument("--consensus"); ap.add_argument("--consensus-only", action="store_true")
    ap.add_argument("--weak-max-share", type=float, default=0.6); ap.add_argument("--gold-repeat", type=int, default=3); ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--valid-share", type=float, default=0.10); ap.add_argument("--heldout-share", type=float, default=C.HELD_OUT_SHARE)
    ap.add_argument("--calm-share", type=float, default=0.4); ap.add_argument("--keep-tie-unknown", action="store_true"); ap.add_argument("--drop-unsure", action="store_true")
    o = ap.parse_args()
    if not o.heldout and not o.no_heldout_check:
        sys.exit("Give --heldout teach_heldout.jsonl so leaks can be checked (or --no-heldout-check, which is recorded in the manifest).")
    inputs = {p: C.sha256_file(p) for p in [o.gold_jsonl, o.heldout, o.consensus, *o.weak] if p}
    man = build(C.read_jsonl(o.gold_jsonl), [r for p in o.weak for r in C.read_jsonl(p)], C.read_jsonl(o.heldout) if o.heldout else None, o.out, o.weak_max_share, o.gold_repeat,
                o.seed, o.valid_share, o.heldout_share, o.calm_share, o.keep_tie_unknown, o.drop_unsure, C.read_jsonl(o.consensus) if o.consensus else None, o.consensus_only, inputs)
    c, s = man["counts"], man["shares"]
    print(f"stage0: {c['stage0_train']} weak examples; stage1: {c['stage1_train']} gold examples ({c['gold_train_items']} items x {man['params']['gold_repeat']}); valid: {c['valid']} gold")
    print(f"weak share of all training examples: {s['weak_of_all_training_examples']:.0%} (cap {man['params']['weak_max_share']:.0%}); weak by kind {man['weak_by_kind']}")
    if not man["heldout_checked"]:
        print("WARNING: held-out leaks were NOT checked.")
