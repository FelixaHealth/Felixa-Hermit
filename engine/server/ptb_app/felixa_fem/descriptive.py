"""Descriptive analytics from order and speakers only. They are available for every chat, with or without times and reply links, and they say nothing about escalation: no stage, no risk, no warning, no count of hostile messages (that would be words alone doing the deciding, which the spec forbids).
They answer "what does this chat look like": who wrote how much, who talks after whom, runs of messages, repeats, who has gone quiet at the end."""
from __future__ import annotations
from typing import Sequence

from .model import Message

BASIS = "order and speakers only"
NOT_EVALUATED = "This describes the chat. It gives no stage, no risk and no warning, and it does not say whether anything in it is hostile."


def _norm(text: str) -> str: return " ".join("".join(ch if ch.isalnum() or ch.isspace() else " " for ch in text.lower()).split())


def describe(msgs: Sequence[Message]) -> dict:
    speech = [m for m in msgs if not m.presence]; total = len(speech)
    ids = {m.message_id for m in speech if m.message_id}
    ts = [m.t for m in speech if m.t is not None]
    out: dict = {"basis": BASIS, "note": NOT_EVALUATED, "messages": total,
                 "data_present": {"with_time": len(ts), "with_reply_link": sum(1 for m in speech if m.reply_to is not None and m.reply_to in ids), "time_span_seconds": (max(ts) - min(ts)) if len(ts) >= 2 else None}}
    people: dict = {}; runs: list = []; run = 0; changes = 0; repeats = []; seen: dict = {}
    for i, m in enumerate(speech):
        p = people.setdefault(m.speaker, {"speaker": m.speaker, "messages": 0, "followed_by_other": 0, "followed": 0, "longest_run": 0, "last_n": None, "messages_after_last": 0, "_run": 0})
        p["messages"] += 1; p["last_n"] = m.n; p["messages_after_last"] = total - 1 - i
        if i and speech[i - 1].speaker == m.speaker: run += 1; p["_run"] += 1
        else:
            if i: changes += 1
            run = 1; p["_run"] = 1
        p["longest_run"] = max(p["longest_run"], p["_run"]); runs.append((run, m.speaker))
        if i + 1 < total: p["followed"] += 1; p["followed_by_other"] += speech[i + 1].speaker != m.speaker
        nm = _norm(m.text)
        if len(nm) >= 4:
            if nm in seen.setdefault(m.speaker, {}): repeats.append({"speaker": m.speaker, "n": m.n, "repeat_of": seen[m.speaker][nm]})
            else: seen[m.speaker][nm] = m.n
    longest = max(runs, default=(0, None))
    out["speakers"] = [{"speaker": p["speaker"], "messages": p["messages"], "share": round(p["messages"] / total, 3) if total else None, "longest_run": p["longest_run"],
                        "followed_by_another_speaker": round(p["followed_by_other"] / p["followed"], 3) if p["followed"] else None, "last_message_n": p["last_n"], "messages_after_their_last": p["messages_after_last"]}
                       for p in sorted(people.values(), key=lambda q: (-q["messages"], q["speaker"]))]
    out["turns"] = {"changes_of_speaker": changes, "longest_run_length": longest[0], "longest_run_speaker": longest[1]}
    out["repeats"] = repeats
    out["presence"] = [{"n": m.n, "speaker": m.speaker, "presence": m.presence} for m in msgs if m.presence]
    return out
