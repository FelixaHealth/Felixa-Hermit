"""Makes the labelling tasks: for each author file (raw/<author>.json for new chats, existing/<author>.json for the chats of the Tracks sets), three task files (one per independent labeler) with only the messages
(number, speaker, text) and the order of the chats shuffled differently for each labeler. Usage: python3 make_label_tasks.py [author ...]   (writes tasks/<author>_L<j>.json)"""
import glob, json, os, random, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(os.path.join(HERE, "tasks"), exist_ok=True)
only = set(sys.argv[1:])
paths = sorted(glob.glob(os.path.join(HERE, "raw", "*.json")) + glob.glob(os.path.join(HERE, "existing", "*.json")))
for path in paths:
    data = json.load(open(path, encoding="utf-8")); author = data["author"]
    if only and author not in only: continue
    for j in (1, 2, 3):
        chats = [{"id": c["id"], "messages": [{"n": m["n"], "who": m["who"], "text": m["text"]} for m in c["messages"]]} for c in data["chats"]]
        random.Random("%s-%d" % (author, j)).shuffle(chats)
        out = os.path.join(HERE, "tasks", "%s_L%d.json" % (author, j))
        json.dump({"task": "%s_L%d" % (author, j), "chats": chats}, open(out + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(out + ".tmp", out)
        print("wrote", os.path.basename(out), "chats:", len(chats), "messages:", sum(len(c["messages"]) for c in chats))
