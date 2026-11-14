"""The quiet track Q0 to Q3 (spec section 7), per person and exchange, from behaviour only. Uses the behaviour signals (reply gaps against the group's normal, who answered whom).
It reports a pattern ("consistent with being frozen out"), never a motive, and it cannot tell busy from ignoring."""
from __future__ import annotations
from typing import Sequence

from .behaviour import IGNORED_MIN_OTHERS
from .profiles import Profile

Q2_MIN_IGNORED = 3
SAYS = "Consistent with being frozen out: a pattern of unanswered messages while others keep talking. It cannot tell busy from ignoring, and says nothing about motive."


def run_exchange(ns: Sequence[int], sig: dict, msgpos: dict, profile: Profile) -> dict:
    """msgpos: position of every message (presence messages too) in the chat. Returns {"people": [...], "marks": [...]}."""
    nset = set(ns); per = [p for p in sig["per_message"] if p["n"] in nset]; by_n = {p["n"]: p for p in per}
    speakers = sorted({p["speaker"] for p in per}); W = profile.window; people = []; marks = []
    again = {r["n"] for r in sig["repeats"] if r["after"] and r["n"] in nset}
    order = [p["n"] for p in per]; opos = {n: i for i, n in enumerate(order)}
    for who in speakers:
        ign = [p["n"] for p in per if p["speaker"] == who and p["ignored"]]
        stage = 1 if ign else 0; q2 = None; q3 = None; talk = 0
        if len(ign) >= Q2_MIN_IGNORED:
            talk = sum(1 for p in per if p["speaker"] != who and msgpos[p["n"]] > msgpos[ign[0]] and p["answered_by"] not in (None, who))
            if talk >= IGNORED_MIN_OTHERS: stage = 2; q2 = ign[Q2_MIN_IGNORED - 1]
        if q2 is not None:
            gone = [e for e in sig["presence"] if e["speaker"] == who and e["presence"] in ("left", "stopped") and (msgpos.get(e["n"], -1) > msgpos[q2] or (e["presence"] == "stopped" and e["n"] >= q2))]
            if gone: stage = 3; q3 = gone[0]["n"]
        inst = sorted(set(ign) | {n for n in again if by_n[n]["speaker"] == who}, key=lambda n: opos[n])
        warn = next((y for x, y in zip(inst, inst[1:]) if opos[y] - opos[x] < W and (q2 is None or msgpos[y] < msgpos[q2])), None)
        if warn is not None: marks.append({"n": warn, "mark": "W", "track": "quiet", "person": who, "why": f"Two quiet signs within {W} messages before the quiet track reaches Q2."})
        if q2 is not None: marks.append({"n": q2, "mark": "Q", "track": "quiet", "person": who, "why": "First message at Q2: the third unanswered message while others keep talking."})
        people.append({"person": who, "stage": stage, "ignored_ns": ign, "q2_n": q2, "q3_n": q3, "others_talking": talk, "read_as": SAYS if stage >= 1 else None})
    return {"people": people, "marks": marks}
