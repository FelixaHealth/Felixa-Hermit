"""Numbers for the phone Play mode of Teach. Read only: nothing here saves an answer, changes a pool or touches the engine.
Everything is counted from the answers already in teach.db and from models.json; a number that does not exist yet is None ("not measured yet").
The gamification (streak, XP, daily goal, level) is worked out in the browser from `finished`, the time each chat was finished by this rater.
No answer, gold flag or other rater's marks leave here: only counts, and the rater's own finish times."""
from __future__ import annotations
import json
import teach_dash as D
import teach_store as T

AGREE_MIN = 2            # a chat counts as "enough agreeing answers" when at least this many people gave exactly the same turning points
MAX_FINISHED = 600       # finish times sent back (newest); enough for a streak and the day count


def _tie(t: dict):
    return D._tie_key(t)


def _same_reader(t: dict, m: dict, block: str) -> bool:
    """Do the rater's marks equal one reader's marks on this block? The readers do not mark D, so only the marks they have are compared."""
    if block == "tie":
        return all(t.get(k) == m.get(k) for k in ("T", "I", "E", "B"))
    return sorted(t.get("tox") or []) == sorted(m.get("tox") or []) and sorted(t.get("hr") or []) == sorted(m.get("hr") or [])


def state(who, pools) -> dict:
    email = who[0].lower()
    owner = bool(who[1])
    with T.db() as c:
        its, answers = D._answers(c)
        skipped = {r["item_id"] for r in c.execute("SELECT item_id FROM skips WHERE teacher=?", (email,))}
        mine = c.execute("SELECT item_id, block, choice, own, ts FROM answers WHERE teacher=?", (email,)).fetchall()
    per: dict = {}
    for r in mine:
        if r["item_id"] in its and r["item_id"] not in skipped:
            per.setdefault(r["item_id"], {})[r["block"]] = r
    finished = sorted(max(b["ts"] for b in blocks.values()) for blocks in per.values() if len(blocks) == 2)
    # how often the local model's marks equal this rater's, over the blocks they answered on chats where reader a is Ollama
    n = same = 0
    for iid, blocks in per.items():
        it = its[iid]
        if it["reader_a"] != "ollama":
            continue
        for block, r in blocks.items():
            t = T.truth(it, block, r["choice"], json.loads(r["own"]) if r["own"] else None)
            n += 1
            same += _same_reader(t, it["a"], block)
    # chats that would enter training with enough agreeing answers (ordinary chats only: no known-answer or held-out chat is counted)
    agreeing = 0
    for (iid, block), per_rater in answers.items():
        it = its[iid]
        if block != "tie" or it["held_out"] or it["gold"] or (it["source"] == "real" and not it.get("consent")):
            continue
        keys = [_tie(t) for t in per_rater.values()]
        if any(keys.count(k) >= AGREE_MIN for k in set(keys)):
            agreeing += 1
    out = {"finished": finished[-MAX_FINISHED:], "chats_done": len(finished), "blocks_done": sum(len(b) for b in per.values()),
           "teaching": {"mine": len(finished), "agreeing_chats": agreeing, "agree_min": AGREE_MIN,
                        "ollama_match": {"blocks": n, "same": same, "pct": round(100 * same / n) if n else None}},
           "progress": T.progress(who[0], pools)}
    if owner:                              # the owner also sees the training file and the last model result; there is no button that starts training (that runs on the Mac under the gate)
        rows = T.export_rows(False)
        mods = D.models().get("models") or []
        last = mods[-1] if mods else None
        out["owner"] = {"train_chats": len({r["id"] for r in rows}), "train_url": "/api/teach/export/train",
                        "last_model": ({"version": last["version"], "date": last["date"], "n_train_chats": last["n_train_chats"], "report": last["report"]} if last else None)}
    return out
