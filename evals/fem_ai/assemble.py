"""Turns the writers' raw chats into one chats file in the format of evals/fem_rater/fem_eval.py.
Raw file: {"setting": "...", "chats": [{"id": "...", "kind": "calm|banter|slow_burn|fight|pile_on|quiet_harm|repair|other", "timed": true|false,
           "messages": [{"speaker": "Mia", "text": "...", "gap_seconds": 45, "reply_to_n": 3 or null}]}]}
Use:  python evals/fem_ai/assemble.py raw/*.json > chats_dev.json
The set is "dev" (made up by AI writers). Chats with "timed": false get no times and no reply links."""
from __future__ import annotations
import json
import sys
from pathlib import Path

BASE = 1_760_000_000.0


def assemble(raws) -> dict:
    ex = []
    flat = [r for raw in raws for r in (raw["sets"] if "sets" in raw else [raw])]          # a raw file is one setting, or {"sets": [...]} as write_chats.py makes it
    for raw in flat:
        for c in raw["chats"]:
            t = BASE + 3600 * 24 * len(ex); msgs = []
            for i, m in enumerate(c["messages"], 1):
                t += float(m.get("gap_seconds") or 30)
                d = {"n": i, "speaker": str(m["speaker"]), "text": str(m["text"]), "message_id": f"M{i}"}
                if c.get("timed", True):
                    d["t"] = t
                    if m.get("reply_to_n") and 1 <= int(m["reply_to_n"]) < i: d["reply_to"] = f"M{int(m['reply_to_n'])}"
                msgs.append(d)
            ex.append({"id": f"{raw['setting'].split()[0].lower()}-{c['id']}", "setting": raw["setting"], "kind": c.get("kind"), "messages": msgs})
    return {"set": "dev", "setting": "mixed (AI-written)", "real": False, "exchanges": ex}


if __name__ == "__main__":
    out = assemble([json.loads(Path(p).read_text()) for p in sys.argv[1:]]); print(json.dumps(out, indent=1, ensure_ascii=False))
