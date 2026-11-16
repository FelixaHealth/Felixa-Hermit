"""The quiet track Q0 to Q3 (spec section 7), per person and exchange, from behaviour only. Uses the behaviour signals (reply gaps against the group's normal, who answered whom).
It reports a pattern ("consistent with being frozen out"), never a motive, and it cannot tell busy from ignoring."""
from __future__ import annotations
from typing import Sequence

from .behaviour import IGNORED_MIN_OTHERS
from .profiles import Profile

Q2_MIN_IGNORED = 3
MIN_SHARE = 2 / 3             # a person's unanswered share of their messages must be at least this (a guess: "at least two of every three")
MIN_ABOVE_GROUP = 0.25        # ... and this much above what the rest of the group gets (spec 7: compare with what the group does for others)
SAYS_Q1 = "A message may have gone unanswered while others were answered. This is only a hint, not a pattern: it gives no warning and no alarm. It cannot tell busy from ignoring, and says nothing about motive."
SAYS = "Consistent with being frozen out: a pattern of unanswered messages while others keep talking. It cannot tell busy from ignoring, and says nothing about motive."


def run_exchange(ns: Sequence[int], sig: dict, msgpos: dict, profile: Profile) -> dict:
    """msgpos: position of every message (presence messages too) in the chat. Returns {"people": [...], "marks": [...], "legacy_marks": [...]}."""
    nset = set(ns); per = [p for p in sig["per_message"] if p["n"] in nset]; by_n = {p["n"]: p for p in per}
    speakers = sorted({p["speaker"] for p in per}); W = profile.window; people = []; marks = []; legacy = []
    again = {r["n"] for r in sig["repeats"] if r["after"] and r["n"] in nset}
    order = [p["n"] for p in per]; opos = {n: i for i, n in enumerate(order)}
    for who in speakers:
        ign = [p["n"] for p in per if p["speaker"] == who and p["ignored"]]
        r = sig["person_rates"][who]; above = r["share"] is not None and r["share"] >= MIN_SHARE and r["share"] - (r["group_median_share"] or 0) >= MIN_ABOVE_GROUP          # more often unanswered than the rest of the group
        stage = 1 if (ign and above) else 0; q2 = None; q3 = None; talk = 0
        if len(ign) >= Q2_MIN_IGNORED and above:
            talk = sum(1 for p in per if p["speaker"] != who and msgpos[p["n"]] > msgpos[ign[0]] and p["answered_by"] not in (None, who))
            if talk >= IGNORED_MIN_OTHERS: stage = 2; q2 = ign[Q2_MIN_IGNORED - 1]
        if q2 is not None:
            gone = [e for e in sig["presence"] if e["speaker"] == who and e["presence"] in ("left", "stopped") and (msgpos.get(e["n"], -1) > msgpos[q2] or (e["presence"] == "stopped" and e["n"] >= q2))]
            if gone: stage = 3; q3 = gone[0]["n"]
        if not above: ign = []          # a message left unanswered by chance is not a pattern: nothing is reported for this person
        inst = sorted(set(ign) | {n for n in again if by_n[n]["speaker"] == who}, key=lambda n: opos[n])
        warn = next((y for x, y in zip(inst, inst[1:]) if opos[y] - opos[x] < W and (q2 is None or msgpos[y] < msgpos[q2])), None) if above else None          # a warning needs a pattern: two quiet signs from a person who stands out from the group
        if warn is not None: legacy.append({"n": warn, "mark": "W", "track": "quiet", "person": who, "why": f"Two quiet signs within {W} messages before the quiet track reaches Q2."})
        if q2 is not None:
            asked_again = any(n in again and by_n[n]["speaker"] == who for n in again)
            name = "Not answered, then left" if q3 is not None else ("Asked again, still not answered" if asked_again else "Not answered while others keep talking")          # a description of what the data shows, never a claim about why (no "stonewalling" or "ghosting": those say someone did it on purpose)
            marks.append({"n": q2, "mark": "Q", "track": "quiet", "person": who, "why": "First message at Q2: the third unanswered message while others keep talking.", "pattern": [{"id": None, "name": name, "family": "quiet"}]})
        people.append({"person": who, "stage": stage, "ignored_ns": ign, "unanswered_share": r["share"], "group_median_share": r["group_median_share"], "q2_n": q2, "q3_n": q3, "others_talking": talk, "confidence": ("possible" if stage == 1 else "pattern" if stage >= 2 else None), "read_as": (SAYS_Q1 if stage == 1 else SAYS if stage >= 2 else None)})
    return {"people": people, "marks": marks, "legacy_marks": legacy}
