"""Checks one label file against its task file. Usage: python3 validate_labels.py tasks/<task>.json labels/<task>.json
A label file is: {"labeler": "<task>", "chats": {"<chat id>": {"read_to": <last message number>, "tells": {"<n>": "said"|"hinted"}, "unsure": {"<n>": true}, "caring": {"<n>": [reply numbers]}}}}
Every key of "tells" has a key in "caring"; a reply is a message from n+1 to n+4 written by someone other than the writer of n. Messages that are not in "tells" tell of no difficulty."""
import json, sys


def main(task_path, label_path):
    task = json.load(open(task_path, encoding="utf-8"))
    try:
        lab = json.load(open(label_path, encoding="utf-8"))
    except Exception as e:
        print("PROBLEM: cannot read JSON:", e); return 1
    got = lab.get("chats") if isinstance(lab, dict) else None
    if not isinstance(got, dict): print("PROBLEM: need an object with 'chats'"); return 1
    problems = []; marked = 0; total = 0; hinted = 0
    for c in task["chats"]:
        cid = c["id"]; last = len(c["messages"]); total += last; who = {m["n"]: m["who"] for m in c["messages"]}
        e = got.get(cid)
        if not isinstance(e, dict): problems.append("%s: chat missing" % cid); continue
        if e.get("read_to") != last: problems.append("%s: read_to must be %d (the last message number), got %r" % (cid, last, e.get("read_to")))
        tells = e.get("tells", {}); caring = e.get("caring", {}); unsure = e.get("unsure", {})
        for name, d in (("tells", tells), ("caring", caring), ("unsure", unsure)):
            if not isinstance(d, dict): problems.append("%s: %s must be an object" % (cid, name))
        if not all(isinstance(d, dict) for d in (tells, caring, unsure)): continue
        for k, v in tells.items():
            if not (k.isdigit() and 1 <= int(k) <= last): problems.append("%s: tells has a bad message number %r" % (cid, k)); continue
            if v not in ("said", "hinted"): problems.append("%s #%s: tells must be 'said' or 'hinted', got %r" % (cid, k, v)); continue
            hinted += v == "hinted"
            n = int(k)
            if k not in caring: problems.append("%s #%s: marked in tells but missing in caring (use an empty list for none)" % (cid, k)); continue
            r = caring[k]
            if not isinstance(r, list) or any(not isinstance(x, int) or isinstance(x, bool) for x in r): problems.append("%s #%s: caring must be a list of message numbers" % (cid, k)); continue
            for x in r:
                if not n + 1 <= x <= n + 4 or x > last: problems.append("%s #%s: reply %d is not among the next four messages" % (cid, k, x))
                elif who[x] == who[n]: problems.append("%s #%s: reply %d is written by the same person" % (cid, k, x))
        for k in caring:
            if k not in tells: problems.append("%s: caring has %r, which is not in tells" % (cid, k))
        for k in unsure:
            if not (k.isdigit() and 1 <= int(k) <= last): problems.append("%s: unsure has a bad message number %r" % (cid, k))
        marked += len(tells)
    extra = set(got) - {c["id"] for c in task["chats"]}
    if extra: problems.append("labels for chats that are not in the task: %s" % sorted(extra))
    if problems:
        for p in problems[:40]: print("PROBLEM:", p)
        return 1
    print("OK: %d chats, %d messages, %d marked as telling of a difficulty (%d of them hinted)" % (len(task["chats"]), total, marked, hinted))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
