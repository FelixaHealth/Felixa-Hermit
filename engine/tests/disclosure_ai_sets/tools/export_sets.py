"""Writes the finished gold sets into the app's test folder. Usage: python3 export_sets.py <target folder> [set ...]   (default: every set in gold/ that is complete: dev2, final2, lang, dev3, final3)
A set is complete when every one of its authors has three label files (compile_gold.py skips the others, and so does this). Each file is {"set", "chats": [{"id", "author", "messages": [...]}]} with, for every message:
n, who, text, gold_tells (at least 2 of 3 labelers), votes, how (said or hinted, only for a gold telling), by (what each labeler said), unsure, replies_gold, answered_gold, replies_by, tracks_gold (the gold of the Tracks sets, for
the chats they cover) and author_d, author_r (what the author of a planted chat meant; not the answer key)."""
import json, os, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETS = {"dev2": ["d1", "d2", "d3", "d4", "d5", "d6", "d7", "d8"], "final2": ["f1", "f2", "f3", "f4", "f5", "f6"], "lang": ["pl", "es"], "dev3": ["p1", "p2", "p3", "p4"], "final3": ["q1", "q2", "q3", "q4"]}          # the same as compile_gold.SETS


def main(target, names):
    os.makedirs(target, exist_ok=True)
    for name in names or list(SETS):
        p = os.path.join(HERE, "gold", name + ".json")
        if not os.path.exists(p): print("skip", name, "(no gold file)"); continue
        d = json.load(open(p, encoding="utf-8")); authors = {c["author"] for c in d["chats"]}; need = set(SETS[name])
        if authors != need: print("skip %s: authors %s, needs %s" % (name, sorted(authors), sorted(need))); continue
        json.dump(d, open(os.path.join(target, name + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("wrote", name, len(d["chats"]), "chats", sum(len(c["messages"]) for c in d["chats"]), "messages")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
