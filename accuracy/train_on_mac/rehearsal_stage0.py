#!/usr/bin/env python3
"""Stage 0 REHEARSAL data, for the time before any gold labels exist.

  python3 rehearsal_stage0.py weak_conda.jsonl [more_weak.jsonl ...] --out runs-rehearsal/data [--max-items 800] [--calm-share 0.4]

build_curriculum.py refuses to run without gold, because real training needs gold validation and gold stage 1. This script only builds a stage 0 folder (train.jsonl, valid.jsonl) from weak items, so the pipeline can be timed and tested on real data and the adapter can be resumed from later.
The valid.jsonl here is a 10% slice of the SAME weak data. It gives a loss curve and nothing else: it is not a validation, it is not scored, and a model trained from it must never be gated or reported. Real runs use build_curriculum.py with gold.
Held-out ids are refused (weak items never carry them)."""
import argparse, json, os, random, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C, build_dataset as B, build_curriculum as BC


def is_calm(marks: dict) -> bool:
    return not (marks.get("T") is not None or marks.get("I") is not None or marks.get("E") is not None or marks.get("tox") or marks.get("hr") or marks.get("de"))


def build(rows: list, max_items: int = 800, calm_share: float = 0.4, valid_share: float = 0.1, seed: int = 7, max_seq_tokens: int = 3700) -> dict:
    """Uses the curriculum's own balancing (calm share, high_risk / derailed / toxic kinds in equal parts, corpora taking turns), so a rehearsal tests the real thing."""
    if any(r.get("held_out") for r in rows):
        raise SystemExit("A held-out row is in the weak file. Stage 0 never uses held-out items.")
    BC.check_weak_rows(rows)
    items = BC.weak_items(rows)
    if not items:
        raise SystemExit("No complete weak items (each needs both blocks).")
    from marks_task import SYSTEM
    n_all = len(items)
    items = [it for it in items if C.est_tokens(it["messages"], SYSTEM) <= max_seq_tokens]      # too long: the answer would be cut off, see build_curriculum
    too_long = n_all - len(items)
    seen, uniq = set(), []
    for it in items:                                   # one copy of each chat text across corpora
        if it["text_hash"] not in seen:
            seen.add(it["text_hash"]); uniq.append(it)
    valid_ids = {it["id"] for it in uniq if int(C.sha256_bytes(("rv" + it["id"]).encode())[:8], 16) / 0xFFFFFFFF < valid_share}
    pool = [it for it in uniq if it["id"] not in valid_ids]
    pick = BC.balanced_pick(pool, max_items, calm_share, seed)
    random.Random(seed).shuffle(pick)
    val = [it for it in uniq if it["id"] in valid_ids]
    val = BC._hash_order(val, seed)[:max(5, int(max_items * valid_share))]
    ex = lambda it: B.example({"messages": it["messages"], "marks": it["marks"]})
    kinds = {}
    for it in pick:
        kinds[BC.kind_of(it)] = kinds.get(BC.kind_of(it), 0) + 1
    corp = {}
    for it in pick:
        corp[it["corpus"]] = corp.get(it["corpus"], 0) + 1
    return {"train": [ex(it) for it in pick], "valid": [ex(it) for it in val],
            "counts": {"weak_items": n_all, "too_long_dropped": too_long, "unique": len(uniq), "train": len(pick), "by_kind": kinds, "by_corpus": corp, "valid": len(val)}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("weak", nargs="+"); ap.add_argument("--out", default="runs-rehearsal/data"); ap.add_argument("--max-items", type=int, default=800)
    ap.add_argument("--calm-share", type=float, default=0.4); ap.add_argument("--seed", type=int, default=7)
    o = ap.parse_args()
    rows = [r for p in o.weak for r in C.read_jsonl(p)]
    res = build(rows, o.max_items, o.calm_share, seed=o.seed)
    os.makedirs(o.out, exist_ok=True)
    for name in ("train", "valid"):
        with open(os.path.join(o.out, name + ".jsonl"), "w", encoding="utf-8") as f:
            f.write("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in res[name]))
    print("rehearsal stage 0:", res["counts"], "| valid is a slice of the weak data, NOT a validation")
