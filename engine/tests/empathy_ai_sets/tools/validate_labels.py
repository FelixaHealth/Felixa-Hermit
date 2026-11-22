"""Checks a labeller's answer file against its task: python3 validate_labels.py tasks/<task>.json labels/<file>.json"""
import json, sys
TAGS = {"recognition", "perspective", "validation", "concern", "support", "distress", "failure:dismiss", "failure:mock", "failure:minimize", "failure:exploit"}
task = json.load(open(sys.argv[1])); lab = json.load(open(sys.argv[2])); bad = []
chats = lab.get("chats") or {}
for c in task["chats"]:
    e = chats.get(c["id"])
    if e is None: bad.append(f"missing chat {c['id']}"); continue
    ns = {m["n"] for m in c["messages"]}
    if e.get("read_to") != max(ns): bad.append(f"{c['id']}: read_to {e.get('read_to')} is not the last message {max(ns)}")
    for n, tags in (e.get("tags") or {}).items():
        if int(n) not in ns: bad.append(f"{c['id']}: tag on a message that does not exist: {n}")
        if not isinstance(tags, list) or not tags or any(t not in TAGS for t in tags): bad.append(f"{c['id']}: bad tags for {n}: {tags}")
    for n in (e.get("unsure") or {}):
        if int(n) not in ns: bad.append(f"{c['id']}: unsure on a message that does not exist: {n}")
extra = set(chats) - {c["id"] for c in task["chats"]}
if extra: bad.append(f"chats not in the task: {sorted(extra)}")
print("OK" if not bad else "PROBLEMS:\n" + "\n".join(bad[:30])); sys.exit(1 if bad else 0)
