#!/usr/bin/env python3
"""Mixes gold, silver (teacher), augmented and mined items into data/train.jsonl and data/valid.jsonl for mlx-lm.

Order in train.jsonl (mlx-lm shuffles, but keep the intent in the files): silver first, then augmented gold, then gold repeated `gold_reps` times, then mined hard examples.
Rules enforced here:
  * valid.jsonl holds GOLD chats only (split by hash of the parent id, like build_dataset.split). No silver, no augmented, no mined item enters it.
  * Every variant follows its parent: if the parent is in validation, none of its variants is in train. No leakage.
  * Silver never exceeds `max_silver_share` of train (strategy: weak data at most 60%). The surplus is dropped, lowest agreement first.
  * Held-out items, ids and chat text are refused."""
import hashlib, os

try:
    from ._common import HeldOutError, refuse_held_out, text_hash, to_example, write_jsonl
except ImportError:
    from _common import HeldOutError, refuse_held_out, text_hash, to_example, write_jsonl
from build_dataset import split as base_split


def parent_of(it: dict) -> str:
    return it.get("parent", it["id"])


def mix(gold: list[dict], silver: list[dict] = (), augmented: list[dict] = (), mined: list[dict] = (), gold_reps: int = 3, max_silver_share: float = 0.6,
        heldout_ids: set | None = None, heldout_hashes: set | None = None, valid_share: float = 0.10) -> dict:
    heldout_ids, heldout_hashes = set(heldout_ids or ()), set(heldout_hashes or ())
    for it in [*gold, *silver, *augmented, *mined]:
        refuse_held_out(it)
        if parent_of(it) in heldout_ids or it["id"] in heldout_ids or text_hash(it["messages"]) in heldout_hashes:
            raise HeldOutError("a held-out chat reached the mix")
    for it in gold:
        if it.get("source") != "gold":
            raise ValueError("the gold list holds gold items only")
    in_valid = lambda it: base_split(parent_of(it), valid_share) == "valid"
    valid = [it for it in gold if in_valid(it)]
    train_gold = [it for it in gold if not in_valid(it)]
    if not valid and len(train_gold) > 1:
        valid.append(train_gold.pop())
    vparents = {parent_of(it) for it in valid}
    keep = lambda xs: [x for x in xs if parent_of(x) not in vparents]
    aug, mn = keep(augmented), keep(mined)
    sil = sorted(keep(silver), key=lambda x: -x.get("agreement", x.get("teacher_conf", 0)))
    core = len(train_gold) * gold_reps + len(aug) + len(mn)
    cap = len(sil) if max_silver_share >= 1 else int(core * max_silver_share / (1 - max_silver_share))
    dropped = max(0, len(sil) - cap)
    sil = sil[:cap]
    train = [*sil, *aug, *(train_gold * gold_reps), *mn]
    return {"train": train, "valid": valid, "stats": {"train": len(train), "valid": len(valid), "silver": len(sil), "silver_dropped_by_cap": dropped, "augmented": len(aug),
                                                     "gold_rows": len(train_gold) * gold_reps, "mined": len(mn), "silver_share": round(len(sil) / len(train), 3) if train else 0.0}}


def write_mix(res: dict, out_dir: str) -> None:
    write_jsonl(os.path.join(out_dir, "train.jsonl"), [to_example(i) for i in res["train"]])
    write_jsonl(os.path.join(out_dir, "valid.jsonl"), [to_example(i) for i in res["valid"]])
