"""The T track, Behavioural Markers (owner's design, 2026-11-16): patterns that can only be seen over time, from times, who answered whom and the events FEM already counted.
Each marker says "consistent with <pattern>" and names the person it is about: a description of timing, never a verdict and never a motive. It never changes a stage, never makes a black flag, and the quiet track and the loud track do not change it.
The three kinds follow the library: pre-toxic (yellow), toxic (red), High Risk (black). A High Risk marker here only says that a held flag repeated within a day; it makes no flag of its own.
Every threshold below is an untested guess (named constants). Without times the track is off and says so; it is never "calm".
Pure arithmetic: no model, same input same output."""
from __future__ import annotations
from statistics import median
from typing import Any, Mapping, Sequence

from . import timing2

PESTER_MESSAGES = 5          # K08: this many messages in a row by one person with nobody answering ...
PESTER_WINDOW = 3600.0       # ... within this many seconds
PESTER_MIN_GAP = 30.0        # ... each at least this many seconds after the one before: lines typed one after another as one post are not separate attempts
FLOOD_COPIES = 3             # TX-A03: the same words this many times ...
FLOOD_WINDOW = 600.0         # ... within this many seconds
GHOST_MIN_OWN = 3            # E05: the person wrote at least this many messages before stopping
GHOST_MIN_SILENCE = 6 * 3600.0
GHOST_GAP_FACTOR = 8         # ... and was silent for at least this many times their own usual gap
GHOST_MIN_LATER = 3          # ... while others wrote at least this many more messages, one of them an answer to the person
SELECT_MIN = 3               # E04: at least this many messages from each of two people to the same person
SELECT_ANSWER_LOW = 1 / 3    # answered at most this share of one person's messages ...
SELECT_ANSWER_HIGH = 2 / 3   # ... and at least this share of another person's
CYCLE_MIN = 2                # N05: harm, repair, harm again this many times ...
CYCLE_SPAN = 3600.0          # ... over at least this many seconds
OVER_TIME_EVENTS = 3         # TX-B03: this many clear attacks on the same person ...
OVER_TIME_SPAN = 86400.0     # ... spread over at least this many seconds
HR_REPEAT_WINDOW = 86400.0   # a held flag repeated by the same person within this many seconds
COVERAGE = 0.8               # the track needs a time on at least this share of the messages

SAYS = "Consistent with a pattern that shows over time. It describes timing and who answered whom. It says nothing about motive, and it can be an ordinary busy chat."

PATTERNS = {
    "pestering": {"id": "K08", "name": "Pestering", "family": "pre-toxic", "category": "pre-toxic"},
    "flooding": {"id": "TX-A03", "name": "Shouting and flooding", "family": "toxic", "category": "toxic"},
    "ghosting": {"id": "E05", "name": "Ghosting mid-conversation", "family": "pre-toxic", "category": "pre-toxic"},
    "selective": {"id": "E04", "name": "Selective responsiveness", "family": "pre-toxic", "category": "pre-toxic"},
    "cycle": {"id": "N05", "name": "Repair followed by repetition", "family": "pre-toxic", "category": "pre-toxic"},
    "over_time": {"id": "TX-B03", "name": "One person targeted over time", "family": "toxic", "category": "toxic"},
    "hr_repeat": {"id": None, "name": "High Risk flag repeated within a day", "family": "high risk", "category": "high_risk"},
}


def _marker(kind: str, n: int, person: str, why: str, **extra) -> dict:
    p = PATTERNS[kind]
    return {"n": n, "mark": "M", "track": "timing", "kind": kind, "category": p["category"], "person": person, "pattern": [{"id": p["id"], "name": p["name"], "family": p["family"]}], "why": why, **extra}


def _pestering(speech: Sequence[Any]) -> list:
    out = []; i = 0
    while i < len(speech):
        j = i
        while j + 1 < len(speech) and speech[j + 1].speaker == speech[i].speaker: j += 1
        run = speech[i:j + 1]
        if len(run) >= PESTER_MESSAGES and run[PESTER_MESSAGES - 1].t - run[0].t <= PESTER_WINDOW and all(b.t - a.t >= PESTER_MIN_GAP for a, b in zip(run[:PESTER_MESSAGES - 1], run[1:PESTER_MESSAGES])):
            m = run[PESTER_MESSAGES - 1]
            out.append(_marker("pestering", m.n, m.speaker, f"{PESTER_MESSAGES} messages in a row within {int(PESTER_WINDOW // 60)} minutes, and nobody else wrote in between."))
        i = j + 1
    return out


def _flooding(speech: Sequence[Any], sig: Mapping) -> list:
    by_n = {m.n: m for m in speech}; roots: dict = {}
    for r in sig.get("repeats") or []:
        roots.setdefault(r["repeat_of"], []).append(r["n"])
    out = []
    for root, reps in roots.items():
        ms = sorted([by_n[n] for n in [root, *reps] if n in by_n and by_n[n].t is not None], key=lambda m: m.t)
        if len(ms) >= FLOOD_COPIES and len({m.speaker for m in ms}) == 1 and ms[FLOOD_COPIES - 1].t - ms[0].t <= FLOOD_WINDOW:
            m = ms[FLOOD_COPIES - 1]
            out.append(_marker("flooding", m.n, m.speaker, f"The same words {FLOOD_COPIES} times within {int(FLOOD_WINDOW // 60)} minutes."))
    return out


def _ghosting(speech: Sequence[Any]) -> list:
    out = []; end_t = max((m.t for m in speech if m.t is not None), default=None)
    ids = {m.message_id: m for m in speech if m.message_id}
    for who in sorted({m.speaker for m in speech}):
        own = [m for m in speech if m.speaker == who and m.t is not None]
        if len(own) < GHOST_MIN_OWN or end_t is None: continue
        gaps = [b.t - a.t for a, b in zip(own, own[1:]) if b.t >= a.t]
        usual = median(gaps) if gaps else None
        last = own[-1]; silence = end_t - last.t
        later = [m for m in speech if m.t is not None and m.t > last.t and m.speaker != who]
        answered_to_them = [m for m in later if m.reply_to and ids.get(m.reply_to) is not None and ids[m.reply_to].speaker == who]
        if usual is not None and silence >= max(GHOST_MIN_SILENCE, GHOST_GAP_FACTOR * usual) and len(later) >= GHOST_MIN_LATER and answered_to_them:
            out.append(_marker("ghosting", last.n, who, f"Wrote {len(own)} messages, then nothing for {int(silence // 3600)} hours while others kept writing and one answered them."))
    return out


def _selective(speech: Sequence[Any], sig: Mapping) -> list:
    per = {p["n"]: p for p in sig.get("per_message") or []}; out = []
    people = sorted({m.speaker for m in speech})
    for who in people:
        stats = {}
        for other in people:
            if other == who: continue
            mine = [m for m in speech if m.speaker == other and per.get(m.n, {}).get("answer_state") in ("answered", "unanswered")]
            if len(mine) < SELECT_MIN: continue
            got = [m for m in mine if per[m.n].get("answered_by") == who]
            stats[other] = (len(got) / len(mine), mine)
        high = [o for o, (r, _) in stats.items() if r >= SELECT_ANSWER_HIGH]; low = [o for o, (r, _) in stats.items() if r <= SELECT_ANSWER_LOW]
        if high and low:
            for o in low:
                miss = [m for m in stats[o][1] if per[m.n].get("answered_by") != who]
                m = miss[min(len(miss), SELECT_MIN) - 1]
                out.append(_marker("selective", m.n, who, f"{who} answered {', '.join(high)} most of the time and answered {o} {round(stats[o][0] * len(stats[o][1]))} of {len(stats[o][1])} times.", about=o))
    return out


def _cycles(evs: Sequence[Mapping]) -> list:
    out = []; pairs: dict = {}
    for e in sorted(evs, key=lambda e: e["n"]):
        if e.get("kind") in ("harm", "repair") and e.get("counts", True) and e.get("target") and e.get("t") is not None: pairs.setdefault((e["speaker"], e["target"]), []).append(e)
    for (who, tgt), es in pairs.items():
        seq = []
        for e in es:
            if not seq or seq[-1]["kind"] != e["kind"]: seq.append(e)
        returns = [b for a, b in zip(seq, seq[1:]) if a["kind"] == "repair" and b["kind"] == "harm"]
        if len(returns) >= CYCLE_MIN and returns[-1]["t"] - seq[0]["t"] >= CYCLE_SPAN:
            m = returns[CYCLE_MIN - 1]
            out.append(_marker("cycle", m["n"], who, f"Harm, then a repair, then harm again, {len(returns)} times toward {tgt}.", about=tgt))
    return out


def _over_time(evs: Sequence[Mapping]) -> list:
    out = []; pairs: dict = {}
    for e in sorted(evs, key=lambda e: e["n"]):
        if e.get("kind") == "harm" and (e.get("strength") or 0) >= 2 and e.get("counts", True) and e.get("target") and e.get("t") is not None: pairs.setdefault((e["speaker"], e["target"]), []).append(e)
    for (who, tgt), es in pairs.items():
        if len(es) >= OVER_TIME_EVENTS and es[-1]["t"] - es[0]["t"] >= OVER_TIME_SPAN:
            out.append(_marker("over_time", es[OVER_TIME_EVENTS - 1]["n"], who, f"{len(es)} clear attacks on {tgt} spread over {int((es[-1]['t'] - es[0]['t']) // 86400)} days.", about=tgt))
    return out


def _hr_repeat(evs: Sequence[Mapping]) -> list:
    out = []; by: dict = {}
    for e in sorted(evs, key=lambda e: e["n"]):
        if e.get("safety") and e.get("t") is not None: by.setdefault(e["speaker"], []).append(e)
    for who, es in by.items():
        for a, b in zip(es, es[1:]):
            if b["t"] - a["t"] <= HR_REPEAT_WINDOW:
                out.append(_marker("hr_repeat", b["n"], who, "A message held for a person was followed by another within a day. This marker makes no flag of its own and says nothing about what was said.")); break
    return out


def run_exchange(ns: Sequence[int], msgs: Mapping[int, Any], evs: Sequence[Mapping], sig: Mapping, quiet_people: Sequence[Mapping] = ()) -> dict:
    """The markers of one exchange. {"status": "on" | "off", "reason": str | None, "markers": [...]}. Off without times (the quiet track is off then too)."""
    speech = [msgs[n] for n in ns if n in msgs and not msgs[n].presence]
    timed = [m for m in speech if m.t is not None]
    if not speech or len(timed) / len(speech) < COVERAGE:
        return {"status": "off", "reason": "Too few messages have a time: the timing patterns cannot be read. This is not a sign that nothing happened.", "markers": []}
    speech = timed
    found = _pestering(speech) + _flooding(speech, sig) + _ghosting(speech) + _selective(speech, sig) + _cycles(evs) + _over_time(evs) + _hr_repeat(evs) + timing2.run(speech, evs, sig)          # version 2 (timing2.py): warmth, contact rhythm, checking, withdrawal ...
    quiet = {p["person"] for p in quiet_people if p.get("stage", 0) >= 1}
    for m in found:
        who = {m["person"], m.get("about")}; m["overlaps_quiet"] = bool(who & quiet)
    found.sort(key=lambda m: (m["n"], m["kind"]))
    return {"status": "on", "reason": None, "markers": found}
