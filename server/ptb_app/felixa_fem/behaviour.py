"""Behaviour signals and the gate (spec 3.2 and 4). Pure arithmetic on times, reply links and who wrote what. Nothing here reads the words, except that two messages with (nearly) the same words are a repeat.
A value that cannot be worked out is None (unknown), never "calm"."""
from __future__ import annotations
from difflib import SequenceMatcher
from statistics import median
from typing import Optional, Sequence

from .model import Message
from .profiles import Profile

GATE_COVERAGE = 0.5          # starting guess (spec 4)
MIN_GAPS_FOR_BASELINE = 3    # fewer measured gaps than this: the group's normal is unknown
IGNORED_MIN_OTHERS = 2       # later messages from others that got answers (spec 7)
SLOW_MIN = 2                 # slow replies by one person before it is a sign
STOPPED_AFTER = 10           # group messages with nothing from the person (spec 7, Q3 data; the track itself is phase 2)
HUB_SPEAKERS = 4             # a post that replies from at least this many different people point at is a hub (an original post, a thread starter); one person replying again and again does not make a hub
REPEAT_SIMILARITY = 0.9
REPEAT_MIN_CHARS = 4


def _norm(text: str) -> str: return " ".join("".join(ch if ch.isalnum() or ch.isspace() else " " for ch in text.lower()).split())


def coverage(msgs: Sequence[Message], gate: float = GATE_COVERAGE) -> dict:
    """Share of speech messages with a time or a reply link. A thread id alone does not count: it groups messages but does not say who answered whom."""
    speech = [m for m in msgs if not m.presence]
    ids = {m.message_id for m in speech if m.message_id}
    with_t = sum(1 for m in speech if m.t is not None)
    with_link = sum(1 for m in speech if m.reply_to is not None and m.reply_to in ids)
    either = sum(1 for m in speech if m.t is not None or (m.reply_to is not None and m.reply_to in ids))
    share = either / len(speech) if speech else 0.0
    return {"messages": len(speech), "with_time": with_t, "with_reply_link": with_link, "with_either": either, "coverage": round(share, 4), "threshold": gate, "passed": bool(speech) and share >= gate}


def gate_result(msgs: Sequence[Message], gate: float = GATE_COVERAGE) -> dict:
    g = coverage(msgs, gate)
    if g["messages"] == 0: g["reason"] = "Not read: there are no messages to read."
    elif not g["passed"]: g["reason"] = f"Not read: too little behaviour data. Only {g['with_either']} of {g['messages']} messages have a time or a reply link (at least {int(gate * 100)}% are needed). Words alone are never enough."
    else: g["reason"] = None
    return g


def _burst(speech: Sequence[Message], ans: dict) -> None:
    """A run of messages by one speaker with nobody in between is one burst: an answer to the last of them answers the burst (a person who sends three lines and gets one reply was answered)."""
    i = 0
    while i < len(speech):
        j = i
        while j + 1 < len(speech) and speech[j + 1].speaker == speech[i].speaker: j += 1
        hit = next((ans[speech[k].n] for k in range(i, j + 1) if speech[k].n in ans), None)
        if hit is not None:
            for k in range(i, j + 1): ans.setdefault(speech[k].n, hit)
        i = j + 1


def _answer_map(speech: Sequence[Message]) -> tuple[dict, str]:
    """For each message n: (the first answering message, basis). An answer is a message by someone else that replies to it by link. Where the chat has no reply links at all, the next message by someone else counts (basis "order", weaker)."""
    ids = {m.message_id: m for m in speech if m.message_id}
    linked = any(m.reply_to in ids for m in speech if m.reply_to)
    ans: dict[int, Message] = {}
    if linked:
        for m in speech:
            p = ids.get(m.reply_to) if m.reply_to else None
            if p and p.speaker != m.speaker and p.n not in ans: ans[p.n] = m
        _burst(speech, ans)
        return ans, "reply"
    for i, m in enumerate(speech):
        for later in speech[i + 1:]:
            if later.speaker != m.speaker: ans[m.n] = later; break
    return ans, "order"


def signals(msgs: Sequence[Message], profile: Profile, refusal_ns: Sequence[int] = ()) -> dict:
    speech = [m for m in msgs if not m.presence]; pres = [m for m in msgs if m.presence]
    pos = {m.n: i for i, m in enumerate(speech)}
    ans, basis = _answer_map(speech)
    # reply gap: time from the message this one answers (reply link, else the previous message by someone else) to this one
    ids = {m.message_id: m for m in speech if m.message_id}
    gap: dict[int, Optional[float]] = {}
    for i, m in enumerate(speech):
        src = ids.get(m.reply_to) if m.reply_to and ids.get(m.reply_to) and ids[m.reply_to].speaker != m.speaker else None
        if src is None:
            for p in reversed(speech[:i]):
                if p.speaker != m.speaker: src = p; break
        gap[m.n] = (m.t - src.t) if (src is not None and m.t is not None and src.t is not None and m.t >= src.t) else None
    speakers = sorted({m.speaker for m in speech})
    def baseline(person: Optional[str]) -> Optional[float]:
        g = [gap[m.n] for m in speech if m.speaker != person and gap[m.n] is not None]
        return median(g) if len(g) >= MIN_GAPS_FOR_BASELINE and median(g) > 0 else None
    base = {p: baseline(p) for p in speakers}; base_all = baseline(None)
    k = profile.ignored_after_k
    last_t = max([m.t for m in speech if m.t is not None] or [None]) if any(m.t is not None for m in speech) else None
    answered_ns = set(ans)
    # hubs: in forums and comment threads everybody replies to the original post, not to each other. A reply to a hub is a comment on the post, so that nobody answers it is normal and is not "ignored".
    by_target: dict = {}
    for m in speech:
        if m.reply_to in ids and ids[m.reply_to].speaker != m.speaker: by_target.setdefault(m.reply_to, []).append(m.speaker)
    hubs = {mid for mid, who in by_target.items() if len(set(who)) >= HUB_SPEAKERS}
    per = []
    for m in speech:
        a = ans.get(m.n); b = base.get(m.speaker); agap = (a.t - m.t) if (a and a.t is not None and m.t is not None and a.t >= m.t) else None
        deadline = (m.t + k * b) if (b is not None and m.t is not None) else None
        later_others = [x for x in speech[pos[m.n] + 1:] if x.speaker != m.speaker]
        others_answered = sum(1 for x in later_others if x.n in answered_ns)
        if a is not None: state = "answered"
        elif m.reply_to in hubs: state = "comment_on_post"
        elif deadline is None or last_t is None: state = "unknown"          # no baseline or no times: we cannot say it went unanswered
        elif last_t < deadline: state = "too_early"                           # the chat ended before the answer was due
        else: state = "unanswered"
        late = bool(agap is not None and b is not None and agap > k * b)
        per.append({"n": m.n, "speaker": m.speaker, "reply_gap": gap[m.n], "baseline": b, "gap_ratio": (round(gap[m.n] / b, 3) if gap[m.n] is not None and b else None),
                    "answer_state": state, "answered_by": a.speaker if a else None, "answer_gap": agap, "answered_late": late if (a is not None and b is not None and agap is not None) else None,
                    "others_answered_meanwhile": others_answered if state == "unanswered" else None,
                    # "ignored" here is the raw Q1 signal for one message: never answered, the answer was due, and later messages by others did get answers. A late answer is "answered_late", not ignored.
                    "ignored": False})          # (decided in the second pass below, when the state of every later message is known)
    state_of = {x["n"]: x["answer_state"] for x in per}
    for x in per:
        if x["answer_state"] != "unanswered": continue
        later = [y for y in speech[pos[x["n"]] + 1:] if y.speaker != x["speaker"]]
        due = [y for y in later if state_of[y.n] not in ("too_early", "unknown")]          # later messages by others that were old enough to have an answer
        got = sum(1 for y in due if state_of[y.n] in ("answered", "comment_on_post")); missing = sum(1 for y in due if state_of[y.n] == "unanswered")
        # the end of a chat: with only one later message answered it still counts when every other later message that was old enough is answered too (the third unanswered message of a chat cannot have two answered ones after it)
        x["ignored"] = got >= IGNORED_MIN_OTHERS or (got >= 1 and missing == 0)
    # repeats: the same words again by the same speaker (the same ask)
    refusal = set(refusal_ns); rep = []; seen: dict[str, list] = {}
    for m in speech:
        nm = _norm(m.text)
        if len(nm) < REPEAT_MIN_CHARS: continue
        prior = [p for p in seen.setdefault(m.speaker, []) if p[1] == nm or SequenceMatcher(None, p[1], nm).ratio() >= REPEAT_SIMILARITY]
        seen[m.speaker].append((m.n, nm))
        if prior:
            first = prior[0][0]; st = {x["n"]: x for x in per}
            between = [x for x in speech if pos[first] < pos[x.n] < pos[m.n]]
            after = "refusal" if any(x.n in refusal and x.speaker != m.speaker for x in between) else "silence" if st[first]["answer_state"] in ("unanswered", "too_early") else None
            rep.append({"n": m.n, "speaker": m.speaker, "repeat_of": first, "count": len(prior) + 1, "after": after})
    # slow replies: a person whose replies are slower than the group's normal, twice or more, and not getting faster
    slow = []
    for p in speakers:
        b = base[p]
        if b is None: continue
        rs = [(x["n"], x["reply_gap"]) for x in per if x["speaker"] == p and x["reply_gap"] is not None and x["reply_gap"] > k * b]
        if len(rs) >= SLOW_MIN and rs[-1][1] >= rs[0][1]: slow.append({"speaker": p, "ns": [n for n, _ in rs], "baseline": b, "factor_k": k})
    # presence: system events, and a person who stopped writing
    events = [{"n": m.n, "speaker": m.speaker, "presence": m.presence, "t": m.t} for m in pres]
    left = {e["speaker"] for e in events if e["presence"] == "left"}
    for p in speakers:
        mine = [m for m in speech if m.speaker == p]
        after = len(speech) - 1 - pos[mine[-1].n]
        if after >= STOPPED_AFTER and p not in left: events.append({"n": mine[-1].n, "speaker": p, "presence": "stopped", "silent_for_messages": after, "t": mine[-1].t})
    rates = {}
    for p_ in speakers:
        mine = [x for x in per if x["speaker"] == p_ and x["answer_state"] in ("answered", "unanswered")]          # messages that were old enough to be answered and were not comments on a post
        rates[p_] = {"eligible": len(mine), "unanswered": sum(1 for x in mine if x["answer_state"] == "unanswered"), "share": (round(sum(1 for x in mine if x["answer_state"] == "unanswered") / len(mine), 3) if mine else None)}
    for p_ in speakers:
        others = [rates[q]["share"] for q in speakers if q != p_ and rates[q]["share"] is not None]; rates[p_]["group_median_share"] = round(median(others), 3) if others else None
    return {"person_rates": rates, "baseline_all": base_all, "ignored_after_k": k, "reply_basis": basis, "per_message": per, "repeats": rep, "slow_replies": slow, "presence": events,
            "hubs": sorted(ids[h].n for h in hubs), "unanswered_total": {p: sum(1 for x in per if x["speaker"] == p and x["answer_state"] == "unanswered") for p in speakers}}
