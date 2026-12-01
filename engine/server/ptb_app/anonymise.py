"""Aliases and renumbered IDs at the door (plan step 3 of the privacy and offence plan, 2026-11-17). Nothing in the app calls this yet; wiring it into the upload is a later step.
It takes the parsed messages of a chat (the dicts parsing.py makes: who, text, t, src_id, thread, reply_to, channel, ...) and returns a copy in which
 - every speaker is an alias (P1, P2 ... in the order they first write, as everywhere else in the app), never the name from the file;
 - every message ID, thread and channel the file had is replaced by a new one (M<position>, T1.., K1..), and the reply links are rewritten to the new IDs, so "who answered which message" survives and no original ID does;
 - a reply to a message that is not in the chat becomes "unknown" (the key is dropped): nothing is guessed;
 - the text is masked (contact details, long numbers, handles and names) with the masker the review file uses, and the names of the senders and of the owner's roster (HERMIT_NAME_ROSTER, see namepseudo.py) are replaced by their labels;
 - only keys on a short list are kept (SAFE_KEYS); any other key is dropped and its name is reported, so an unknown column cannot carry a name through.
The map from the originals to the new values lives only inside one call and is never returned, stored or logged. The report holds counts only.
Limits, plainly: the masker can miss a name (a name in small letters, a name that is also an everyday word, a name in free text it cannot know); a small group can be told apart by who answers whom; times are kept (nothing is stored: only an offence record, with a day, is kept after the run).
Pure: no model, same input same output. The input is not changed."""
from __future__ import annotations
from typing import Any, Mapping, Sequence

from . import namepseudo as NP, review_item as RI

SAFE_KEYS = frozenset({"who", "text", "t", "src_id", "thread", "reply_to", "channel", "system", "left_out", "contact_only", "pasted", "_lines", "n"})
_PRESENT = lambda v: isinstance(v, str) and bool(v.strip())


def _first_seen(messages: Sequence[Mapping], key: str, prefix: str) -> dict[str, str]:
    """original value -> prefix + 1, 2, ... in the order the values first show up."""
    out: dict[str, str] = {}
    for m in messages:
        v = m.get(key)
        if _PRESENT(v) and v not in out: out[v] = f"{prefix}{len(out) + 1}"
    return out


def anonymise(messages: Sequence[Mapping], mask_text: bool = True) -> tuple[list[dict], dict[str, Any]]:
    """(the messages with aliases, new IDs and masked text; a report of counts)."""
    people: list[str] = []
    for m in messages:
        w = m.get("who")
        if _PRESENT(w) and not m.get("system") and w not in people: people.append(w)
    roster = NP.load_roster()
    labels = RI.Labels()
    for p in people: labels.of(p)                                             # P1, P2 ... by first appearance
    if roster:                                                                # a person in the roster has the same label in every chat; the others take the free numbers
        fixed = NP.assign_labels(people, roster)
        labels.of = lambda name, _by=fixed: _by.get(" ".join(name.split())) if isinstance(name, str) and name.strip() else None
    names = RI.Names(people[:RI.MAX_NAMES], labels)
    swap = NP.build(people, roster, {" ".join(p.split()): labels.of(p) for p in people})
    ids = {}
    for pos, m in enumerate(messages, 1):                                     # a new ID is the position in the list; a message the file gave no ID stays without one (no link is invented)
        v = m.get("src_id")
        if _PRESENT(v) and v not in ids: ids[v] = f"M{pos}"
    threads, channels = _first_seen(messages, "thread", "T"), _first_seen(messages, "channel", "K")
    out: list[dict] = []; dropped: set[str] = set(); kept = unknown = 0
    for m in messages:
        d: dict[str, Any] = {}
        for k, v in m.items():
            if k not in SAFE_KEYS: dropped.add(str(k)); continue
            d[k] = v
        if _PRESENT(m.get("who")) and not m.get("system"): d["who"] = labels.of(m["who"])
        elif "who" in d: d["who"] = ""                                       # a system line or a line left out has no person
        if _PRESENT(m.get("src_id")): d["src_id"] = ids[m["src_id"]]
        else: d.pop("src_id", None)
        if _PRESENT(m.get("thread")): d["thread"] = threads[m["thread"]]
        else: d.pop("thread", None)
        if _PRESENT(m.get("channel")): d["channel"] = channels[m["channel"]]
        else: d.pop("channel", None)
        rt = m.get("reply_to")
        if _PRESENT(rt):
            if rt in ids: d["reply_to"] = ids[rt]; kept += 1
            else: d.pop("reply_to", None); unknown += 1                      # a reply to a message that is not here: unknown
        else: d.pop("reply_to", None)
        if mask_text and isinstance(d.get("text"), str) and d["text"]: d["text"] = swap.replace(RI.mask_text(d["text"], names))
        out.append(d)
    return out, {"people": len(people), "ids_renumbered": len(ids), "threads": len(threads), "channels": len(channels), "replies_kept": kept, "replies_unknown": unknown,
                 "text_masked": bool(mask_text), "dropped_keys": sorted(dropped)}
