"""Checks one label file against its task file. Usage: python3 validate_labels.py tasks/<task>.json labels/<task>.json
A label file is: {"labeler": "<task>", "chats": {"<chat id>": {"read_to": <last message number>, "labels": {"<n>": ["conflict", ...]}, "unsure": {"<n>": ["passive"]}}}}
Messages that are not in "labels" show no track."""
import json, sys

TRACKS = ("conflict", "escalation", "empathy", "moral", "passive")


def main(task_path, label_path):
    task = json.load(open(task_path, encoding="utf-8"))
    try:
        lab = json.load(open(label_path, encoding="utf-8"))
    except Exception as e:
        print("PROBLEM: cannot read JSON:", e); return 1
    problems = []
    got = lab.get("chats") if isinstance(lab, dict) else None
    if not isinstance(got, dict): print("PROBLEM: need an object with 'chats'"); return 1
    marked = 0; total = 0
    for c in task["chats"]:
        cid = c["id"]; last = len(c["messages"]); total += last
        e = got.get(cid)
        if not isinstance(e, dict): problems.append("%s: chat missing" % cid); continue
        if e.get("read_to") != last: problems.append("%s: read_to must be %d (the last message number), got %r" % (cid, last, e.get("read_to")))
        for kind in ("labels", "unsure"):
            d = e.get(kind, {})
            if not isinstance(d, dict): problems.append("%s: %s must be an object" % (cid, kind)); continue
            for k, v in d.items():
                if not (k.isdigit() and 1 <= int(k) <= last): problems.append("%s: %s has a bad message number %r" % (cid, kind, k)); continue
                if not isinstance(v, list) or any(x not in TRACKS for x in v): problems.append("%s #%s: %s must be a list of %s" % (cid, k, kind, "/".join(TRACKS)))
        marked += len(e.get("labels", {}) or {})
    if set(got) - {c["id"] for c in task["chats"]}: problems.append("labels for chats that are not in the task: %s" % sorted(set(got) - {c["id"] for c in task["chats"]}))
    if problems:
        for p in problems[:30]: print("PROBLEM:", p)
        return 1
    print("OK: %d chats, %d messages, %d messages with a track" % (len(task["chats"]), total, marked))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
