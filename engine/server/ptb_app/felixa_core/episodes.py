"""Episodes: groups of messages that belong to one exchange. A link is only made from something the data says: a reply_to that names a known message, the same thread_id, or (weaker, and said so) messages next to each other in time or in the order of the file.
Nothing is invented: a message with no link stays alone or joins by time, and an episode says on what its links rest (`link_basis`)."""
from __future__ import annotations
from typing import Mapping, Sequence

from .definitions import EPISODE_GAP_S


def build(messages: Sequence[Mapping]) -> list[dict]:
    """[{episode_id, message_ids, ns, link_basis ('reply' | 'thread' | 'time' | 'order' | 'single'), explicit, limitations}] in the order of the first message. `messages` are in chronological order (the order of the file)."""
    msgs = list(messages); parent = list(range(len(msgs))); basis: list[set] = [set() for _ in msgs]
    by_id = {m["message_id"]: i for i, m in enumerate(msgs) if m.get("message_id")}
    last_in_thread: dict = {}; prev_untied = None

    def find(i: int) -> int:
        while parent[i] != i: parent[i] = parent[parent[i]]; i = parent[i]
        return i

    def union(a: int, b: int, why: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb: parent[max(ra, rb)] = min(ra, rb)
        basis[find(a)].add(why); basis[a].add(why); basis[b].add(why)

    for i, m in enumerate(msgs):
        tied = False
        rp = m.get("reply_to")
        if rp and rp in by_id and by_id[rp] != i: union(i, by_id[rp], "reply"); tied = True
        th = m.get("thread_id")
        if th:
            key = (m.get("channel"), th)
            if key in last_in_thread: union(i, last_in_thread[key], "thread"); tied = True
            last_in_thread[key] = i
        if not tied and not th and not rp and i > 0:                  # nothing in the data links it: the message before it, when time or order allows
            p = msgs[i - 1]
            if p.get("thread_id") or (p.get("reply_to") and p["reply_to"] in by_id): pass                     # the one before belongs to a thread of its own: no link is made across it
            elif m.get("t") is not None and p.get("t") is not None:
                if m["t"] - p["t"] <= EPISODE_GAP_S: union(i, i - 1, "time")
            else: union(i, i - 1, "order")
    groups: dict[int, list[int]] = {}
    for i in range(len(msgs)): groups.setdefault(find(i), []).append(i)
    out = []
    for k, idx in enumerate(sorted(groups.values(), key=lambda g: g[0]), 1):
        why = set().union(*(basis[i] for i in idx)) if len(idx) > 1 else set()
        explicit = bool(why & {"reply", "thread"})
        link = "reply" if "reply" in why else "thread" if "thread" in why else "time" if "time" in why else "order" if "order" in why else "single"
        lim = [] if explicit else (["The links between these messages come from their time and order, not from replies or threads."] if len(idx) > 1 else ["This message has no link to any other message."])
        out.append({"episode_id": f"E{k:03d}", "message_ids": [msgs[i]["message_id"] for i in idx], "ns": [msgs[i]["n"] for i in idx], "link_basis": link, "explicit": explicit, "limitations": lim})
    return out
