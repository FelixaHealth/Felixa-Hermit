"""Checks one author file of made-up chats. Usage: python3 validate_chats.py raw/<author>.json
Prints OK and a summary, or a list of problems (exit code 1)."""
import json, sys
from collections import Counter

TRACKS = ("conflict", "escalation", "empathy", "moral", "passive")


def main(path):
    problems = []
    try:
        data = json.load(open(path, encoding="utf-8"))
    except Exception as e:
        print("PROBLEM: cannot read JSON:", e); return 1
    if not isinstance(data, dict) or "chats" not in data or "author" not in data:
        print("PROBLEM: need an object with 'author' and 'chats'"); return 1
    chats = data["chats"]
    if not isinstance(chats, list) or not 3 <= len(chats) <= 6:
        problems.append("need 3 to 6 chats, got %s" % (len(chats) if isinstance(chats, list) else "?"))
        chats = chats if isinstance(chats, list) else []
    total = 0; per = Counter(); empty = 0; ids = set(); texts = Counter()
    for ci, c in enumerate(chats):
        cid = c.get("id") if isinstance(c, dict) else None
        if not isinstance(cid, str) or not cid or cid in ids: problems.append("chat %d: id missing or repeated" % ci); continue
        ids.add(cid)
        msgs = c.get("messages")
        if not isinstance(msgs, list) or not 40 <= len(msgs) <= 75: problems.append("%s: need 40 to 75 messages, got %s" % (cid, len(msgs) if isinstance(msgs, list) else "?")); continue
        who = set()
        for i, m in enumerate(msgs, 1):
            if not isinstance(m, dict): problems.append("%s: message %d is not an object" % (cid, i)); continue
            if m.get("n") != i: problems.append("%s: message numbers must be 1,2,3 ... (got %r at place %d)" % (cid, m.get("n"), i)); break
            w, t = m.get("who"), m.get("text")
            if not isinstance(w, str) or not w.strip(): problems.append("%s #%d: who missing" % (cid, i)); continue
            if not isinstance(t, str) or not t.strip(): problems.append("%s #%d: text missing" % (cid, i)); continue
            if len(t) > 400: problems.append("%s #%d: text over 400 characters" % (cid, i))
            who.add(w); texts[(w, t.strip().lower())] += 1
            tags = m.get("t")
            if not isinstance(tags, list) or any(x not in TRACKS for x in tags): problems.append("%s #%d: t must be a list of %s" % (cid, i, "/".join(TRACKS))); continue
            if len(set(tags)) != len(tags): problems.append("%s #%d: repeated track in t" % (cid, i))
            per.update(set(tags)); empty += 0 if tags else 1; total += 1
        if not 2 <= len(who) <= 3: problems.append("%s: need 2 or 3 speakers, got %d" % (cid, len(who)))
    if not 150 <= total <= 330: problems.append("total messages should be 150 to 330, got %d" % total)
    if total and empty / total < 0.55: problems.append("at least 55%% of the messages should show no track (got %.0f%%)" % (100.0 * empty / total))
    for k in TRACKS:
        if per[k] < 5: problems.append("track %s has only %d intended messages; need at least 5 in the file" % (k, per[k]))
        if total and per[k] / total > 0.30: problems.append("track %s is on %.0f%% of the messages; keep each track under 30%%" % (k, 100.0 * per[k] / total))
    dup = [t for t, n in texts.items() if n > 3 and len(t[1]) > 3]
    if dup: problems.append("the same text is repeated more than 3 times by one speaker: %r" % (dup[0],))
    if problems:
        for p in problems: print("PROBLEM:", p)
        return 1
    print("OK: %d chats, %d messages; intended per track: %s; no track on %.0f%% of messages" % (len(chats), total, dict(per), 100.0 * empty / total))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
