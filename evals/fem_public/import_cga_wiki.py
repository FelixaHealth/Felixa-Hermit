"""Turns the Wikipedia Conversations Gone Awry corpus (CGA-WIKI, downloaded with ConvoKit) into FEM chat files.
The corpus is NOT in the repo (it lives in /Users/felixa/fem_public/cga_wiki). The chat files this writes also stay outside the repo.
Each conversation becomes one exchange: {id, messages: [{n, speaker, text, message_id, t, reply_to}], crowd: {...}}; section headers are dropped.
crowd.conversation_has_personal_attack is the crowd label for the whole conversation; crowd.attack_comment_n is the first comment the crowd marked as a personal attack.
Use:  python evals/fem_public/import_cga_wiki.py [--split test] [--per-class 100] [--seed N] [--skip FILE ...] [--out FILE]   (--skip leaves out the conversations already in an earlier sample file)
Standard library only."""
from __future__ import annotations
import json
import random
import sys
from pathlib import Path

DATA = Path("/Users/felixa/fem_public/cga_wiki/conversations-gone-awry-corpus")
OUT = Path("/Users/felixa/fem_public")


def load(split: str | None = None) -> list[dict]:
    convs = json.loads((DATA / "conversations.json").read_text())
    by: dict[str, list[dict]] = {}
    for line in (DATA / "utterances.jsonl").open():
        u = json.loads(line); by.setdefault(u["conversation_id"], []).append(u)
    out = []
    for cid, c in convs.items():
        m = c.get("meta", c)
        if split and m.get("split") != split: continue
        us = sorted((u for u in by.get(cid, []) if not u["meta"].get("is_section_header") and (u.get("text") or "").strip()), key=lambda u: (u.get("timestamp") or 0))
        msgs, idx = [], {}
        for n, u in enumerate(us, 1):
            idx[u["id"]] = f"M{n}"
            rt = u.get("reply-to"); msg = {"n": n, "speaker": u["speaker"], "text": u["text"].strip(), "message_id": f"M{n}", "t": u.get("timestamp")}
            if rt and rt in idx: msg["reply_to"] = idx[rt]
            msgs.append(msg)
        att = [n for n, u in enumerate(us, 1) if u["meta"].get("comment_has_personal_attack")]
        out.append({"id": cid, "setting": "wikipedia talk page", "messages": msgs, "crowd": {"conversation_has_personal_attack": bool(m.get("conversation_has_personal_attack")), "attack_comment_n": att[0] if att else None, "attack_comments": att, "verified": bool(m.get("verified")), "pair_id": m.get("pair_id"), "split": m.get("split")}})
    return out


def main(argv) -> int:
    split = argv[argv.index("--split") + 1] if "--split" in argv else "test"
    per = int(argv[argv.index("--per-class") + 1]) if "--per-class" in argv else None
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else OUT / (f"cga_wiki_{split}" + (f"_{per}x2" if per else "") + ".json")
    skip = {e["id"] for k, a in enumerate(argv) if a == "--skip" for e in json.loads(Path(argv[k + 1]).read_text())["exchanges"]}
    seed = int(argv[argv.index("--seed") + 1]) if "--seed" in argv else 20261115
    ex = [e for e in load(split) if len(e["messages"]) >= 2 and e["id"] not in skip]
    if per:
        rnd = random.Random(seed)
        pos = [e for e in ex if e["crowd"]["conversation_has_personal_attack"]]; neg = [e for e in ex if not e["crowd"]["conversation_has_personal_attack"]]
        rnd.shuffle(pos); rnd.shuffle(neg); ex = sorted(pos[:per] + neg[:per], key=lambda e: e["id"])
    out.write_text(json.dumps({"set": f"cga_wiki_{split}", "setting": "wikipedia talk page", "real": True, "exchanges": ex}))
    print(len(ex), "exchanges ->", out)
    return 0


if __name__ == "__main__": raise SystemExit(main(sys.argv[1:]))
