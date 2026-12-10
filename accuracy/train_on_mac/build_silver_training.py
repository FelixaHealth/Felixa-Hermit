#!/usr/bin/env python3
"""Builds the SILVER training files for the marks model from Claude's agreed labels, and prints the exact steps used on the Mac on 2026-11-29 (the first tuned 14B).

  python3 build_silver_training.py teacher/silver_teacher.jsonl --made-up ../data/silver_train.jsonl --dev ../data/dev_silver.jsonl --out runs-14b/data

Inputs : silver_teacher.jsonl  (boost/teacher_labels.py output: public-corpus windows labelled by Claude, 3 samples, 2 must agree, tolerance 1)
         silver_train.jsonl    (made-up chats labelled by dev_set.py)
         dev_silver.jsonl      (the frozen DEV chats: any chat with the same text is left out, so nothing trained here is scored there)
Outputs: train.jsonl and valid.jsonl in mlx-lm chat format. The valid slice is silver too: it only gives a loss curve for choosing a checkpoint, it is not a test.
Silver is Claude's opinion. These files never go into gold, validation of a model for release, or the human held-out set.

Recipe (as run):
  1. teacher input : 1000 public windows, balanced by kind (35% calm), chats over 3000 estimated tokens left out   -> boost/teacher_labels.py --samples 3 --min-agree 2 --tolerance 1 --consent-cloud  (921 kept)
  2. this script   : 881 train + 76 valid
  3. train         : mlx_lm.lora --model mlx-community/Qwen2.5-14B-Instruct-4bit --train --data runs-14b/data --adapter-path runs-14b/adapters --iters 1900 --batch-size 1 --grad-accumulation-steps 2 --grad-checkpoint --max-seq-length 3072 --learning-rate 2e-5 --mask-prompt --seed 7 --steps-per-eval 250 --val-batches 25 --save-every 250
  4. checkpoint    : the one with the lowest valid loss (step 1750), not the last
  5. serve         : mlx_lm.fuse --dequantize ; copy the base tokenizer files ; convert_hf_to_gguf.py ; llama-quantize Q4_K_M ; ollama create
  6. score         : dev_eval.py --model <name>"""
import argparse, json, os, random, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C, build_dataset as B
from marks_task import SYSTEM


def build(teacher_rows: list, made_up_rows: list, dev_rows: list, seed: int = 7, valid_share: float = 0.08, max_tokens: int = 2800) -> dict:
    dev_hash = {C.text_hash(v["messages"]) for v in C.items_from_rows(dev_rows).values()}
    items = [{"id": r["id"], "messages": r["messages"], "marks": r["marks"]} for r in teacher_rows]
    for k, v in B.merge(made_up_rows).items():
        items.append({"id": k, "messages": v["messages"], "marks": v["marks"]})
    seen, keep = set(), []
    for it in items:
        h = C.text_hash(it["messages"])
        if h in dev_hash or h in seen or C.est_tokens(it["messages"], SYSTEM) > max_tokens:
            continue
        seen.add(h); keep.append(it)
    random.Random(seed).shuffle(keep)
    nv = max(40, int(len(keep) * valid_share)) if len(keep) > 80 else max(1, len(keep) // 10)
    return {"valid": [B.example(i) for i in keep[:nv]], "train": [B.example(i) for i in keep[nv:]], "left_out": len(items) - len(keep), "dev_hashes": len(dev_hash)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("teacher"); ap.add_argument("--made-up"); ap.add_argument("--dev", required=True); ap.add_argument("--out", default="data"); ap.add_argument("--seed", type=int, default=7)
    o = ap.parse_args()
    res = build(C.read_jsonl(o.teacher), C.read_jsonl(o.made_up) if o.made_up else [], C.read_jsonl(o.dev), o.seed)
    os.makedirs(o.out, exist_ok=True)
    for name in ("train", "valid"):
        with open(os.path.join(o.out, name + ".jsonl"), "w", encoding="utf-8") as f:
            f.write("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in res[name]))
    print(f"train {len(res['train'])}, valid {len(res['valid'])}, left out {res['left_out']} (copies of DEV, duplicates, too long)")
