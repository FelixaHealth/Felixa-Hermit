"""Any chat export the engine reads (WhatsApp, Slack, Teams, Discord, CSV, PDF, Word ...) becomes lab chats: people coded, long chats cut into pieces.

A real chat goes into one training set of its own, which only the owner rates. An invented chat joins the loose chats, free to move into a study.
The file itself is never stored."""
from __future__ import annotations
import os
import asclepios_store as A, teach_ingest as I, teach_store as T


def bring(name: str, data: bytes, real: bool) -> int:
    """The number of chats added."""
    try:
        msgs = [dict(m) for m in I.read_file(name, data)["messages"]]
    except Exception:
        raise ValueError("The file could not be read. Check that it is a chat export and try again.")
    if not msgs:
        raise ValueError("The file has no messages in it")
    masked, _ = T.mask_who_report([{"who": m.get("who", ""), "text": m.get("text", ""), "t": str(m.get("at") or "")[11:16]} for m in msgs])
    for m, k in zip(msgs, masked):
        m["who"], m["text"], m["t"] = k["who"], " ".join(k["text"].split()), k["t"]
    msgs = [m for m in msgs if m["text"]]
    wins = I.windows(msgs) or ([msgs] if not real and len(msgs) >= 2 else [])
    if not wins:
        raise ValueError(f"No chat in the file has {I.MIN_WINDOW if real else 2} messages or more")
    project = A.real_set() if real else 0
    stem = " ".join(os.path.splitext(os.path.basename(name))[0].split())[:40]
    with A.db() as c:
        start = c.execute("SELECT COUNT(*) FROM chats WHERE project=?", (project,)).fetchone()[0] if real else 0
    added = 0
    for i, w in enumerate(wins, 1):
        text = "\n".join(f"{m['t'] + ' ' if m['t'] else ''}{m['who']}: {m['text']}" for m in w)
        title = f"Real chat {start + i}" if real else (f"{stem} {i}" if len(wins) > 1 else stem)   # a file name can carry a person's name
        day = str(w[0].get("at") or "")[:10]
        try:
            A.add_chat(title, text, project, day if len(day) == 10 else "")
            added += 1
        except ValueError:
            continue
    if not added:
        raise ValueError("No chat in the file could be used")
    return added
