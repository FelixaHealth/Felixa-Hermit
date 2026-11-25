#!/usr/bin/env python3
"""Puts new readings on chats that are already in the Teach queue (the engine changed, so both readers read the chats again). Nothing is deleted and no answer changes meaning.

  HERMIT_DATA=/path/to/.teach-data python3 teach_refresh.py --chats data/sample_unlabelled.json \\
      --a readings/ollama_x2.json --reader-a ollama --b readings/claude_x2.json --reader-b claude --prefix x-

Run it on the machine that holds teach.db, with the dashboard stopped or idle. Before the readings are replaced, every answer of the kind "reader a is right" or "reader b is right"
becomes the teacher's own marks (the same marks), so the training data keeps what the teacher decided. Chats that are not in the queue are left alone (use teach_queue.py to add them)."""
import argparse, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "owner-dashboard"))
import teach_reading as R
import teach_store as S


def marks(p: dict, n: int) -> dict:
    return R.marks_from_stages(p["fem"][:n], p.get("tox", []), p.get("hr", []))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--chats", required=True); ap.add_argument("--a", required=True); ap.add_argument("--b", required=True)
    ap.add_argument("--reader-a", default="ollama"); ap.add_argument("--reader-b", default="claude"); ap.add_argument("--prefix", default="")
    o = ap.parse_args()
    chats, pa, pb = json.load(open(o.chats)), json.load(open(o.a)), json.load(open(o.b))
    refreshed = frozen = missing = dropped = 0
    for k, ex in chats.items():
        item_id = f"{o.prefix}{k}"
        if not S.get_item(item_id):
            continue
        if k not in pa or k not in pb:
            missing += 1; continue
        n = len(S.get_item(item_id)["messages"])
        f, d = S.freeze_answers(item_id); frozen += f; dropped += d
        S.set_readings(item_id, marks(pa[k], n), marks(pb[k], n), [min(4, max(0, int(s))) for s in (pb[k]["fem"] or pa[k]["fem"])[:n]], o.reader_a, o.reader_b)
        refreshed += 1
    print(f"refreshed {refreshed} chats ({frozen} answers turned into the teacher's own marks, {dropped} answers sent back because the chosen reading broke the T, I, E order, {missing} chats without a new reading)")
