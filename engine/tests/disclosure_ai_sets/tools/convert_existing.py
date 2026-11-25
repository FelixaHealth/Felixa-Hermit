"""Turns the chats of the three Tracks sets (dev2, final2, lang) into one file per author, with only what a labeler may see (number, speaker, text); the Tracks labels and the authors' tags stay out.
Usage: python3 convert_existing.py   (reads PTB-app/tests/track_ai_sets/*.json, writes existing/<author>.json)"""
import json, os
from collections import defaultdict

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETS = "/Users/felixa/Documents/GitHub/PTB-app/tests/track_ai_sets"
os.makedirs(os.path.join(HERE, "existing"), exist_ok=True)
for name in ("dev2", "final2", "lang"):
    data = json.load(open(os.path.join(SETS, name + ".json"), encoding="utf-8")); by = defaultdict(list)
    for c in data["chats"]: by[c["author"]].append({"id": c["id"], "messages": [{"n": m["n"], "who": m["who"], "text": m["text"]} for m in c["messages"]]})
    for author, chats in by.items():
        json.dump({"author": author, "set": name, "chats": chats}, open(os.path.join(HERE, "existing", author + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(name, author, "chats", len(chats), "messages", sum(len(c["messages"]) for c in chats))
