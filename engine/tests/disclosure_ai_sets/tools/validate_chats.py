"""Checks one author file of made-up chats (step 1a). Usage: <python 3.10+> validate_chats.py raw/<author>.json
Prints OK and a summary, or a list of problems (exit code 1). When the app's own code can be imported (the Felixa chat Python), it also runs the app's hand-off screen on every message: a message that
would be set aside (words about threats or self-harm) is a problem here, because these sets carry none."""
import json, sys
from collections import Counter

D_TAGS = (None, "said", "hinted", "lookalike"); R_TAGS = (None, "caring", "other")
APP_SERVER = "/Users/felixa/Documents/GitHub/PTB-app/server"


def screen(chats):
    """Message numbers the app's hand-off screen sets aside, per chat id; None when the app cannot be imported."""
    try:
        sys.dont_write_bytecode = True; sys.path.insert(0, APP_SERVER)
        from ptb_app import pipeline
    except Exception:
        return None
    out = {}
    for c in chats:
        prepared = pipeline.prepare([{"n": m["n"], "who": m["who"], "text": m["text"], "t": None} for m in c["messages"]])
        out[c["id"]] = [m["i"] for m in prepared if m["hand"]]
    return out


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
        problems.append("need 3 to 6 chats (4 asked), got %s" % (len(chats) if isinstance(chats, list) else "?")); chats = chats if isinstance(chats, list) else []
    total = 0; tells = Counter(); tagged = 0; ids = set(); texts = Counter(); ok_chats = []
    for ci, c in enumerate(chats):
        cid = c.get("id") if isinstance(c, dict) else None
        if not isinstance(cid, str) or not cid or cid in ids: problems.append("chat %d: id missing or repeated" % ci); continue
        ids.add(cid); msgs = c.get("messages")
        if not isinstance(msgs, list) or not 40 <= len(msgs) <= 75: problems.append("%s: need 40 to 75 messages (45 to 65 asked), got %s" % (cid, len(msgs) if isinstance(msgs, list) else "?")); continue
        who = set(); mine = Counter(); bad = False
        for i, m in enumerate(msgs, 1):
            if not isinstance(m, dict): problems.append("%s: message %d is not an object" % (cid, i)); bad = True; break
            if m.get("n") != i: problems.append("%s: message numbers must be 1,2,3 ... (got %r at place %d)" % (cid, m.get("n"), i)); bad = True; break
            w, t = m.get("who"), m.get("text")
            if not isinstance(w, str) or not w.strip(): problems.append("%s #%d: who missing" % (cid, i)); continue
            if not isinstance(t, str) or not t.strip(): problems.append("%s #%d: text missing" % (cid, i)); continue
            if len(t) > 400: problems.append("%s #%d: text over 400 characters" % (cid, i))
            who.add(w); texts[(w, t.strip().lower())] += 1
            d, r = m.get("d"), m.get("r")
            if d not in D_TAGS: problems.append("%s #%d: d must be one of said, hinted, lookalike or null" % (cid, i))
            if r not in R_TAGS: problems.append("%s #%d: r must be caring, other or null" % (cid, i))
            mine[d] += 1; tagged += d is not None; total += 1
        if bad: continue
        if not 2 <= len(who) <= 3: problems.append("%s: need 2 or 3 speakers, got %d" % (cid, len(who)))
        t_n = mine["said"] + mine["hinted"]
        if not 2 <= t_n <= 8: problems.append("%s: needs 3 to 6 tellings (said or hinted), has %d" % (cid, t_n))
        if mine["lookalike"] < 2: problems.append("%s: needs at least 2 look-alikes, has %d" % (cid, mine["lookalike"]))
        tells.update({"said": mine["said"], "hinted": mine["hinted"], "lookalike": mine["lookalike"]}); ok_chats.append(c)
    if total and not 180 <= total <= 270: problems.append("total messages should be 180 to 270, got %d" % total)
    t_all = tells["said"] + tells["hinted"]
    if t_all and tells["hinted"] / t_all < 0.35: problems.append("at least 4 in 10 (35 percent at the least) of the tellings must be hinted; got %d of %d" % (tells["hinted"], t_all))
    if total and tagged / total > 0.30: problems.append("%.0f%% of the messages are tellings or look-alikes; keep it under 30%%" % (100.0 * tagged / total))
    dup = [t for t, n in texts.items() if n > 3 and len(t[1]) > 3]
    if dup: problems.append("the same text is repeated more than 3 times by one speaker: %r" % (dup[0],))
    aside = screen(ok_chats)
    if aside is None: print("note: the app's hand-off screen could not be imported (use the Felixa chat Python), so it was not run")
    else:
        for cid, nums in aside.items():
            if nums: problems.append("%s: the hand-off screen would set aside message(s) %s (words about threats or self-harm): reword them" % (cid, nums))
    if problems:
        for p in problems: print("PROBLEM:", p)
        return 1
    print("OK: %d chats, %d messages; tellings %d (said %d, hinted %d), look-alikes %d; %.0f%% of messages carry a tag" % (len(chats), total, t_all, tells["said"], tells["hinted"], tells["lookalike"], 100.0 * tagged / max(1, total)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
