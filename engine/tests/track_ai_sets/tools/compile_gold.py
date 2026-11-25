"""Puts the author files and the three labels of each together. Gold for a message and a track = at least 2 of the 3 independent labelers marked it. Usage: python3 compile_gold.py
Writes gold/<set>.json for the sets named in SETS, and prints the agreement numbers (the ceiling of any reader)."""
import glob, json, os
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
TRACKS = ("conflict", "escalation", "empathy", "moral", "passive")
SETS = {"dev2": ["d1", "d2", "d3", "d4", "d5", "d6", "d7", "d8"], "final2": ["f1", "f2", "f3", "f4", "f5", "f6"], "lang": ["pl", "es"]}


def kappa3(votes):
    """Fleiss' kappa for 3 raters and two categories. votes: list of the number of raters (0 to 3) who said yes."""
    n = len(votes)
    if not n: return None
    p_yes = sum(votes) / (3.0 * n); pe = p_yes ** 2 + (1 - p_yes) ** 2
    po = sum((v * (v - 1) + (3 - v) * (2 - v)) / 6.0 for v in votes) / n
    return None if pe >= 1 else round((po - pe) / (1 - pe), 3)


def main():
    for name, authors in SETS.items():
        chats = []; votes = {k: [] for k in TRACKS}; vs_author = {k: Counter() for k in TRACKS}; have = 0
        for a in authors:
            p = os.path.join(HERE, "raw", "%s.json" % a)
            if not os.path.exists(p): continue
            labs = []
            for j in (1, 2, 3):
                lp = os.path.join(HERE, "labels", "%s_L%d.json" % (a, j))
                if os.path.exists(lp): labs.append(json.load(open(lp, encoding="utf-8"))["chats"])
            if len(labs) < 3: print("skip %s: only %d label files" % (a, len(labs))); continue
            have += 1
            for c in json.load(open(p, encoding="utf-8"))["chats"]:
                msgs = []
                for m in c["messages"]:
                    n = str(m["n"]); gold = []; v = {}; unsure = set(); intended = set(m.get("t") or [])
                    by = [sorted(L.get(c["id"], {}).get("labels", {}).get(n) or []) for L in labs]
                    for k in TRACKS:
                        yes = sum(1 for L in labs if k in (L.get(c["id"], {}).get("labels", {}).get(n) or []))
                        v[k] = yes; votes[k].append(yes)
                        if yes >= 2: gold.append(k)
                        vs_author[k][(k in intended, yes >= 2)] += 1
                    for L in labs: unsure.update(L.get(c["id"], {}).get("unsure", {}).get(n) or [])
                    msgs.append({"n": m["n"], "who": m["who"], "text": m["text"], "gold": gold, "votes": v, "by": by, "unsure": sorted(unsure), "author": sorted(intended)})
                chats.append({"id": c["id"], "author": a, "messages": msgs})
        if not chats: continue
        json.dump({"set": name, "chats": chats}, open(os.path.join(HERE, "gold", "%s.json" % name), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        total = sum(len(c["messages"]) for c in chats)
        print("\n%s: %d authors, %d chats, %d messages" % (name, have, len(chats), total))
        print("  %-11s %6s %9s %8s %8s %10s" % ("track", "gold", "unanimous", "kappa", "agree%", "author=gold"))
        for k in TRACKS:
            gold_n = sum(1 for v in votes[k] if v >= 2); unan = sum(1 for v in votes[k] if v == 3)
            pair = sum((v * (v - 1) + (3 - v) * (2 - v)) / 6.0 for v in votes[k]) / max(1, len(votes[k]))
            both = vs_author[k][(True, True)] + vs_author[k][(False, False)]; allm = sum(vs_author[k].values())
            print("  %-11s %6d %9d %8s %7.1f%% %9.1f%%" % (k, gold_n, unan, kappa3(votes[k]), 100.0 * pair, 100.0 * both / max(1, allm)))


main()
