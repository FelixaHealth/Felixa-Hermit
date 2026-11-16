"""Turns Ubuntu Dialogue Corpus v1.0 files (tab-separated: time, speaker, addressee, text) into FEM chat files for the calm-chat check (criterion 4 of docs/FEM_VS_CORE_TEST_PLAN.md).
The corpus is NOT in the repo (/Users/felixa/fem_public/ubuntu_x). No label says these chats are calm: they are help chats; any stage 2 or higher is counted as a wrong flag only as a rough check.
Use:  python evals/fem_public/import_ubuntu.py DIALOGS_DIR OUT.json [--n 300] [--seed N] [--min 6] [--max 40]
Standard library only."""
from __future__ import annotations
import json, random, sys
from datetime import datetime
from pathlib import Path


def main(argv) -> int:
    if len(argv) < 2: print(__doc__); return 2
    root, out = Path(argv[0]), Path(argv[1])
    opt = lambda k, d: int(argv[argv.index(k) + 1]) if k in argv else d
    n, seed, lo, hi = opt("--n", 300), opt("--seed", 20261116), opt("--min", 6), opt("--max", 40)
    files = sorted(root.glob("*/*.tsv")); random.Random(seed).shuffle(files); ex = []
    for f in files:
        rows = [l.rstrip("\n").split("\t", 3) for l in f.open(encoding="utf-8", errors="replace")]
        rows = [r for r in rows if len(r) == 4 and r[3].strip()]
        if not lo <= len(rows) <= hi or len({r[1] for r in rows}) < 2: continue
        msgs = [{"n": i, "speaker": r[1], "text": r[3].strip(), "message_id": f"M{i}", "t": datetime.fromisoformat(r[0].replace("Z", "+00:00")).timestamp()} for i, r in enumerate(rows, 1)]
        ex.append({"id": f"ubuntu_{f.parent.name}_{f.stem}", "setting": "ubuntu irc help", "messages": msgs, "crowd": {"conversation_has_personal_attack": False, "attack_comment_n": None, "attack_comments": [], "note": "no label; assumed calm help chat"}})
        if len(ex) >= n: break
    out.write_text(json.dumps({"set": "ubuntu_irc_sample", "setting": "ubuntu irc help", "real": True, "exchanges": ex})); print(len(ex), "chats ->", out); return 0


if __name__ == "__main__": raise SystemExit(main(sys.argv[1:]))
