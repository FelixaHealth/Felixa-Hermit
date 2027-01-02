#!/usr/bin/env python3
"""Turns the Teach export (teach_train.jsonl from the dashboard) into training files for LoRA fine-tuning on the Mac (mlx-lm chat format).

  python3 build_dataset.py teach_train.jsonl --out data/
Writes data/train.jsonl and data/valid.jsonl (about 10% for the loss curve). An item needs both blocks answered. The held-out file never goes in here."""
import argparse, hashlib, json, os
from marks_task import SYSTEM, format_chat, to_answer, system_prompt, with_definitions


def merge(rows):
    items = {}
    for r in rows:
        if r.get("held_out"):
            raise SystemExit("A held-out row is in the training file. Export the training set only (/api/teach/export/train).")
        it = items.setdefault(r["id"], {"messages": r["messages"], "marks": {}})
        t = r["target"]
        if r.get("definitions"):
            it["definitions"] = r["definitions"]
        if r["block"] == "tie":
            for k in ("T", "I", "E", "B"):
                if t.get(k) is not None:
                    it["marks"][k] = t[k]
                if t.get(k + "_more"):
                    it["marks"][k + "_more"] = t[k + "_more"]
            if t.get("T_react"):
                it["marks"]["T_react"] = t["T_react"]            # T-prime from the human labels, when present: [{"n": 0-based, "kind"}]
        else:
            it["marks"]["tox"], it["marks"]["hr"], it["marks"]["de"] = t.get("tox") or [], t.get("hr") or [], t.get("de") or []
        it.setdefault("blocks", set()).add(r["block"])
    return {k: v for k, v in items.items() if v["blocks"] == {"tie", "th"}}


def example(it, tprime: bool = False):
    return {"messages": [{"role": "system", "content": with_definitions(system_prompt(tprime), it.get("definitions"))}, {"role": "user", "content": format_chat(it["messages"])},
                         {"role": "assistant", "content": to_answer(it["marks"])}]}


def split(item_id: str, share: float = 0.10) -> str:
    return "valid" if int(hashlib.sha256(("v" + item_id).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF < share else "train"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("train_jsonl"); ap.add_argument("--out", default="data")
    ap.add_argument("--tprime", action="store_true", help="use the second task prompt (SYSTEM_V2, with the T-prime paragraph). Default: the old prompt")
    o = ap.parse_args()
    import research_tasks as R
    rows = [json.loads(x) for x in open(o.train_jsonl) if x.strip()]
    plain, research = R.split(rows)
    items = merge(plain)
    os.makedirs(o.out, exist_ok=True)
    out = {"train": [], "valid": []}
    for k, it in sorted(items.items()):
        out[split(k)].append(example(it, o.tprime))
    for chat, ex in R.examples(research):
        out[split(chat)].append(ex)
    if not out["valid"] and len(out["train"]) > 1:
        out["valid"].append(out["train"].pop())
    for name, ex in out.items():
        with open(os.path.join(o.out, name + ".jsonl"), "w") as f:
            f.write("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in ex))
    if not o.tprime and any(it["marks"].get("T_react") for it in items.values()):
        print("note: some answers carry T_react but the old prompt does not describe it; add --tprime to train with SYSTEM_V2", file=__import__("sys").stderr)
    print(f"{len(items)} complete items and {len({R.chat_of(r) for r in research})} research chats from {len(rows)} rows: {len(out['train'])} train, {len(out['valid'])} valid")
