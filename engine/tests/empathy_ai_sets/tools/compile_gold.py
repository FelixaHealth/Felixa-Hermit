"""Puts the task files and the three blind label files of each task together into the gold sets of the online-empathy measurement.
Usage (from anywhere):  python3 tests/empathy_ai_sets/tools/compile_gold.py [--sets dev,final,...]
Reads tasks/<task>.json (the made-up chats: n, who, text only) and labels/<task>__L1..3.json (the answer files of the codebook, version 1.1) and writes <set>.json next to this folder's parent:
{"set": ..., "codebook": "v1.1", "labelers": 3, "chats": [{"id", "messages": [{"n", "who", "text", "gold": [tags], "votes": {tag: 0..3}, "by": [[tags of labeler 1], [..2], [..3]], "unsure": 0..3}]}]}.
Gold for a message and a tag = at least 2 of the 3 labelers gave the tag. `unsure` = how many labelers put the message under unsure. Prints how well the three labelers agreed (Fleiss kappa, per tag and for the groups care / failure / any tag): the ceiling for any reader."""
import argparse, json, os, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
TAGS = ("recognition", "perspective", "validation", "concern", "support", "distress", "failure:dismiss", "failure:mock", "failure:minimize", "failure:exploit")
CARE = ("recognition", "perspective", "validation", "concern", "support")
# dev: the chats the prompt was tuned on (dev_extra: written to contain failures). final: measured once with the frozen prompt: 10 tasks of ordinary made-up chats and 2 tasks of chats written to contain failures (xfinal01, xfinal02).
# lang: Polish and Spanish chats written to contain failures, measured on their own.
SETS = {"dev": ["dev01", "dev02", "dev03", "dev04"], "dev_extra": ["xdev01"], "final": ["final%02d" % i for i in range(1, 11)] + ["xfinal01", "xfinal02"], "lang": ["xlang01"]}


def kappa3(votes):
    """Fleiss' kappa for 3 raters and two categories. votes: the number of raters (0 to 3) who said yes, per item."""
    n = len(votes)
    if not n: return None
    p = sum(votes) / (3.0 * n); pe = p * p + (1 - p) * (1 - p)
    po = sum((v * (v - 1) + (3 - v) * (2 - v)) / 6.0 for v in votes) / n
    return None if pe >= 1 else round((po - pe) / (1 - pe), 3)


def build(name, tasks):
    chats = []; per = {t: [] for t in TAGS}; care = []; fail = []; anyv = []
    for task in tasks:
        tp = os.path.join(ROOT, "tasks", task + ".json")
        if not os.path.exists(tp): print("skip %s: no task file" % task); continue
        labs = []
        for k in (1, 2, 3):
            lp = os.path.join(ROOT, "labels", "%s__L%d.json" % (task, k))
            if os.path.exists(lp): labs.append(json.load(open(lp, encoding="utf-8"))["chats"])
        if len(labs) < 3: print("skip %s: only %d label files" % (task, len(labs))); continue
        for c in json.load(open(tp, encoding="utf-8"))["chats"]:
            msgs = []
            for m in c["messages"]:
                n = str(m["n"]); by = [sorted(L[c["id"]]["tags"].get(n) or []) for L in labs]
                votes = {t: sum(1 for b in by if t in b) for t in TAGS}
                unsure = sum(1 for L in labs if n in (L[c["id"]].get("unsure") or {}))
                for t in TAGS: per[t].append(votes[t])
                care.append(sum(1 for b in by if any(x in CARE for x in b))); fail.append(sum(1 for b in by if any(x.startswith("failure") for x in b))); anyv.append(sum(1 for b in by if b))
                msgs.append({"n": m["n"], "who": m["who"], "text": m["text"], "gold": [t for t in TAGS if votes[t] >= 2], "votes": votes, "by": by, "unsure": unsure})
            chats.append({"id": c["id"], "messages": msgs})
    out = {"set": name, "codebook": "v1.1", "labelers": 3, "chats": chats}
    if chats:
        json.dump(out, open(os.path.join(ROOT, name + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        total = sum(len(c["messages"]) for c in chats)
        print("\n%s: %d chats, %d messages" % (name, len(chats), total))
        print("  %-18s %6s %6s %6s  kappa" % ("tag", "any1", "gold", "all3"))
        for lab, v in [(t, per[t]) for t in TAGS] + [("CARE (5 tags)", care), ("FAILURE (4 kinds)", fail), ("ANY tag", anyv)]:
            print("  %-18s %6d %6d %6d  %s" % (lab, sum(1 for x in v if x >= 1), sum(1 for x in v if x >= 2), sum(1 for x in v if x == 3), kappa3(v)))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--sets", default=",".join(SETS)); a = ap.parse_args()
    for s in a.sets.split(","): build(s, SETS[s])
