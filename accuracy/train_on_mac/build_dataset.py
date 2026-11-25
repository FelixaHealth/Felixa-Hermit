#!/usr/bin/env python3
"""Turns the Teach export (teach_train.jsonl from the dashboard) into training files for LoRA fine-tuning on the Mac (mlx-lm chat format).

  python3 build_dataset.py teach_train.jsonl --out data/
Writes data/train.jsonl and data/valid.jsonl (about 10% for the loss curve). An item needs both blocks answered. The held-out file never goes in here."""
import argparse, hashlib, json, os
from marks_task import SYSTEM, format_chat, to_answer


def merge(rows):
    items = {}
    for r in rows:
        if r.get("held_out"):
            raise SystemExit("A held-out row is in the training file. Export the training set only (/api/teach/export/train).")
        it = items.setdefault(r["id"], {"messages": r["messages"], "marks": {}})
        t = r["target"]
        if r["block"] == "tie":
            for k in ("T", "I", "E", "B"):
                if t.get(k) is not None:
                    it["marks"][k] = t[k]
                if t.get(k + "_more"):
                    it["marks"][k + "_more"] = t[k + "_more"]
        else:
            it["marks"]["tox"], it["marks"]["hr"], it["marks"]["de"] = t.get("tox") or [], t.get("hr") or [], t.get("de") or []
        it.setdefault("blocks", set()).add(r["block"])
    return {k: v for k, v in items.items() if v["blocks"] == {"tie", "th"}}


def example(it):
    return {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": format_chat(it["messages"])},
                         {"role": "assistant", "content": to_answer(it["marks"])}]}


def split(item_id: str, share: float = 0.10) -> str:
    return "valid" if int(hashlib.sha256(("v" + item_id).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF < share else "train"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("train_jsonl"); ap.add_argument("--out", default="data")
    o = ap.parse_args()
    rows = [json.loads(x) for x in open(o.train_jsonl) if x.strip()]
    items = merge(rows)
    os.makedirs(o.out, exist_ok=True)
    out = {"train": [], "valid": []}
    for k, it in sorted(items.items()):
        out[split(k)].append(example(it))
    if not out["valid"] and len(out["train"]) > 1:
        out["valid"].append(out["train"].pop())
    for name, ex in out.items():
        with open(os.path.join(o.out, name + ".jsonl"), "w") as f:
            f.write("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in ex))
    print(f"{len(items)} complete items from {len(rows)} rows: {len(out['train'])} train, {len(out['valid'])} valid")
