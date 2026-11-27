#!/usr/bin/env python3
"""Stage 0 REHEARSAL data, for the time before any gold labels exist.

  python3 rehearsal_stage0.py weak_conda.jsonl [more_weak.jsonl ...] --out runs-rehearsal/data [--max-items 800] [--calm-share 0.4]

build_curriculum.py refuses to run without gold, because real training needs gold validation and gold stage 1. This script only builds a stage 0 folder (train.jsonl, valid.jsonl) from weak items, so the pipeline can be timed and tested on real data and the adapter can be resumed from later.
The valid.jsonl here is a 10% slice of the SAME weak data. It gives a loss curve and nothing else: it is not a validation, it is not scored, and a model trained from it must never be gated or reported. Real runs use build_curriculum.py with gold.
Held-out ids are refused (weak items never carry them)."""
import argparse, json, os, random, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C, build_dataset as B


def is_calm(marks: dict) -> bool:
    return not (marks.get("T") is not None or marks.get("I") is not None or marks.get("E") is not None or marks.get("tox") or marks.get("hr") or marks.get("de"))


def build(rows: list, max_items: int = 800, calm_share: float = 0.4, valid_share: float = 0.1, seed: int = 7) -> dict:
    if any(r.get("held_out") for r in rows):
        raise SystemExit("A held-out row is in the weak file. Stage 0 never uses held-out items.")
    items = B.merge(rows)
    if not items:
        raise SystemExit("No complete weak items (each needs both blocks).")
    rng = random.Random(seed)
    ids = sorted(items)
    valid_ids = {i for i in ids if int(C.sha256_bytes(("rv" + i).encode())[:8], 16) / 0xFFFFFFFF < valid_share}
    calm = [i for i in ids if i not in valid_ids and is_calm(items[i]["marks"])]
    esc = [i for i in ids if i not in valid_ids and not is_calm(items[i]["marks"])]
    rng.shuffle(calm); rng.shuffle(esc)
    n_calm = min(len(calm), int(max_items * calm_share))
    n_esc = min(len(esc), max_items - n_calm)
    pick = calm[:n_calm] + esc[:n_esc]
    rng.shuffle(pick)
    val = sorted(valid_ids)[:max(5, int(max_items * valid_share))]
    return {"train": [B.example(items[i]) for i in pick], "valid": [B.example(items[i]) for i in val],
            "counts": {"weak_items": len(items), "train": len(pick), "calm": n_calm, "escalated": n_esc, "valid": len(val)}}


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
