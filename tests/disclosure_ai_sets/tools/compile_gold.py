"""Puts the author files and the three label files of each together. Gold for a message = at least 2 of the 3 independent labelers marked it as telling of a difficulty; its "how" is the majority of those
(said or hinted; a tie is hinted). The gold caring replies of a gold message = the reply numbers that at least 2 of the labelers who marked it listed. Writes gold/<set>.json for the sets that have all their label files
and prints the agreement numbers (the ceiling of any reader). Usage: python3 compile_gold.py [set ...]   (default: every set that has labels; a set is skipped when an author lacks one of its three label files)"""
import glob, json, os, sys
from collections import Counter

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRACK_SETS = "/Users/felixa/Documents/GitHub/PTB-app/tests/track_ai_sets"
SETS = {"dev2": ["d1", "d2", "d3", "d4", "d5", "d6", "d7", "d8"], "final2": ["f1", "f2", "f3", "f4", "f5", "f6"], "lang": ["pl", "es"], "dev3": ["p1", "p2", "p3", "p4"], "final3": ["q1", "q2", "q3", "q4"]}


def kappa3(votes):
    """Fleiss' kappa for 3 raters and two categories. votes: the number of raters (0 to 3) who said yes, one per item."""
    n = len(votes)
    if not n: return None
    p_yes = sum(votes) / (3.0 * n); pe = p_yes ** 2 + (1 - p_yes) ** 2
    po = sum((v * (v - 1) + (3 - v) * (2 - v)) / 6.0 for v in votes) / n
    return None if pe >= 1 else round((po - pe) / (1 - pe), 3)


def f1(a, b):
    tp = sum(1 for x, y in zip(a, b) if x and y); fp = sum(1 for x, y in zip(a, b) if x and not y); fn = sum(1 for x, y in zip(a, b) if not x and y)
    return 2.0 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None


def source(author):
    for kind in ("raw", "existing"):
        p = os.path.join(HERE, kind, "%s.json" % author)
        if os.path.exists(p): return json.load(open(p, encoding="utf-8")), kind
    return None, None


def tracks_gold(set_name):
    p = os.path.join(TRACK_SETS, set_name + ".json")
    if not os.path.exists(p): return {}
    return {(c["id"], m["n"]): m.get("gold") or [] for c in json.load(open(p, encoding="utf-8"))["chats"] for m in c["messages"]}


def main(names):
    for name in names:
        authors = SETS[name]; chats = []; have = 0; tg = tracks_gold(name)
        votes = []; pair = [[], [], []]; hows = []; ans_votes = []
        for a in authors:
            data, kind = source(a)
            if data is None: continue
            labs = []
            for j in (1, 2, 3):
                lp = os.path.join(HERE, "labels", "%s_L%d.json" % (a, j))
                if os.path.exists(lp): labs.append(json.load(open(lp, encoding="utf-8"))["chats"])
            if len(labs) < 3: print("skip %s (%s): only %d label files" % (a, name, len(labs))); continue
            have += 1
            for c in data["chats"]:
                msgs = []
                for m in c["messages"]:
                    n = m["n"]; k = str(n); by = []; rep = []; unsure = False
                    for L in labs:
                        e = L.get(c["id"], {}); how = (e.get("tells") or {}).get(k)
                        by.append(how); rep.append(sorted((e.get("caring") or {}).get(k) or []) if how else None); unsure = unsure or bool((e.get("unsure") or {}).get(k))
                    yes = sum(1 for x in by if x); gold = yes >= 2; votes.append(yes)
                    for i in range(3): pair[i].append(bool(by[i]))
                    how = None; replies = []
                    if gold:
                        said = sum(1 for x in by if x == "said"); how = "said" if said * 2 > yes else "hinted"; hows.append(by)
                        cnt = Counter(r for x in rep if x is not None for r in x); replies = sorted(r for r, v in cnt.items() if v >= 2)
                        ans_votes.append(sum(1 for x in rep if x))
                    msgs.append({"n": n, "who": m["who"], "text": m["text"], "gold_tells": gold, "votes": yes, "how": how, "by": by, "unsure": unsure, "replies_gold": replies, "answered_gold": bool(replies), "replies_by": rep,
                                 "tracks_gold": tg.get((c["id"], n)), "author_d": m.get("d"), "author_r": m.get("r")})
                chats.append({"id": c["id"], "author": a, "messages": msgs})
        if not chats: continue
        out = os.path.join(HERE, "gold", "%s.json" % name)
        json.dump({"set": name, "chats": chats}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        total = sum(len(c["messages"]) for c in chats); gold_n = sum(1 for v in votes if v >= 2); unan = sum(1 for v in votes if v == 3)
        said = sum(1 for c in chats for m in c["messages"] if m["how"] == "said"); hinted = sum(1 for c in chats for m in c["messages"] if m["how"] == "hinted")
        answered = sum(1 for c in chats for m in c["messages"] if m["gold_tells"] and m["answered_gold"])
        print("\n%s: %d authors, %d chats, %d messages -> %s" % (name, have, len(chats), total, out))
        print("  tells: gold %d (said %d, hinted %d), unanimous %d, marked by exactly one labeler %d; Fleiss kappa %s" % (gold_n, said, hinted, unan, sum(1 for v in votes if v == 1), kappa3(votes)))
        fs = [f1(pair[i], pair[j]) for i in range(3) for j in range(3) if i != j]
        print("  labeler against labeler, F1 (mean of 6 pairs): %.2f; unsure flags on %d messages" % (sum(x for x in fs if x is not None) / max(1, len([x for x in fs if x is not None])), sum(1 for c in chats for m in c["messages"] if m["unsure"])))
        if gold_n: print("  gold tells that got a caring reply within four messages (labelers' own lists): %d of %d; the three agree on 'answered or not' for %.0f%% of them" % (answered, gold_n, 100.0 * sum(1 for v in ans_votes if v in (0, 3)) / max(1, len(ans_votes))))
        h_agree = [len({x for x in b if x}) == 1 for b in hows if sum(1 for x in b if x) >= 2]
        if h_agree: print("  said or hinted: the labelers who marked a gold message agree on the 'how' for %.0f%% of them" % (100.0 * sum(h_agree) / len(h_agree)))


if __name__ == "__main__":
    main(sys.argv[1:] or list(SETS))
