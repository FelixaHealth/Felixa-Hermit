"""The T track, version 2: more patterns that need time, read from times, who wrote to whom, the events FEM already counted and the word rules of warmth.py.
Each marker says "consistent with <pattern>" and names the person it is about, like version 1 (timing.py): timing and wording only, never a verdict and never a motive. It never changes a stage and never makes a flag.
Every threshold is an untested guess (named constants); a chat too short or too fast to show a pattern simply gives no marker. The Pattern Library rows are named in PATTERNS2 (all pre-toxic, yellow).
Pure arithmetic and word rules: no model, same input same output."""
from __future__ import annotations
from statistics import median
from typing import Any, Mapping, Sequence

from . import warmth as W

HOUR, DAY = 3600.0, 86400.0
BREAD_MIN = 4                # G01: this many short messages by one person ...
BREAD_WORDS = 6              # ... of at most this many words each ...
BREAD_GAP = 12 * HOUR        # ... with a typical gap of at least this long between them ...
BREAD_SPAN = 3 * DAY         # ... over at least this long, and no concrete plan in any of them
BENCH_MIN = 3                # G07: this many non-committal replies ("maybe", "we'll see") by one person ...
BENCH_SPAN = DAY             # ... over at least this long, after the other person made a plan
INIT_GAP = 6 * HOUR          # G08: a message after at least this much silence starts a new exchange
INIT_MIN = 4                 # at least this many exchanges started ...
INIT_SHARE = 0.8             # ... at least this share of them by one person
HOOVER_WINDOW = 3 * DAY      # G05: a warm message by the person a boundary was aimed at, within this long after it ...
HOOVER_MIN_GAP = HOUR        # ... and at least this long after it
LOVE_WINDOW = DAY            # F09: this many warm messages by one person within this window ...
LOVE_COUNT = 12
LOVE_SHARE = 0.6             # ... making up this share of what they wrote in it
LOVE_OTHER = 1 / 3           # ... while the others wrote at most this share as many warm messages
SWING_WINDOW = DAY           # G04: warm wording, a counted harm message at the same person, warm wording again, each within this long
MIXED_WINDOW = DAY           # G06: warm wording, then distance wording ("not sure about us") by the same person within this long
BASE_N = 4                   # E07: this many earlier messages by one person, at least half warm or long ...
BASE_LONG = 8
DROP_N = 3                   # ... then this many in a row that are curt or cold
CHECK_WINDOW = 6 * HOUR      # L08: this many check-in messages by one person within this window, each at least CHECK_GAP after the one before ...
CHECK_COUNT = 4
CHECK_GAP = 300.0            # ... while the others wrote fewer than half as many messages in it
WITHDRAW_SILENCE = 12 * HOUR  # E03: the person a complaint or boundary was aimed at writes nothing for this long (or the chat goes on without them)
PRESS_MIN = 2                # F02: this many demands after a refusal (ESC-04) by one person at the same person ...
PRESS_WINDOW = HOUR          # ... within this long
AGIT_COUNT = 4               # M07: this many agitated messages (capitals, runs of ! or ?) by one person ...
AGIT_WINDOW = 120.0          # ... within this long

PATTERNS2 = {
    "breadcrumbing": {"id": "G01", "name": "Breadcrumbing"}, "benching": {"id": "G07", "name": "Benching or keeping on hold"}, "initiator": {"id": "G08", "name": "Initiator imbalance"},
    "hoovering": {"id": "G05", "name": "Hoovering"}, "lovebomb": {"id": "F09", "name": "Love-bombing"}, "swing": {"id": "G04", "name": "Idealise-then-devalue swing"},
    "mixed": {"id": "G06", "name": "Mixed signals"}, "warmth_drop": {"id": "E07", "name": "Sudden warmth drop"}, "checking": {"id": "L08", "name": "Excess checking by message"},
    "withdrawal": {"id": "E03", "name": "Withdrawal after an unresolved issue"}, "pressure": {"id": "F02", "name": "Pressure after refusal"}, "agitation": {"id": "M07", "name": "Agitation cues"},
}


def _m(kind: str, n: int, person: str, why: str, **extra) -> dict:
    p = PATTERNS2[kind]
    return {"n": n, "mark": "M", "track": "timing", "kind": kind, "category": "pre-toxic", "person": person, "pattern": [{"id": p["id"], "name": p["name"], "family": "pre-toxic"}], "why": why, **extra}


def _people(speech: Sequence[Any]) -> list: return sorted({m.speaker for m in speech})
def _own(speech: Sequence[Any], who: str) -> list: return [m for m in speech if m.speaker == who]


def _breadcrumbing(speech):
    out = []
    for who in _people(speech):
        short = [m for m in _own(speech, who) if W.words(m.text) <= BREAD_WORDS]
        if len(short) < BREAD_MIN or any(W.plan(m.text) for m in _own(speech, who)): continue
        gaps = [b.t - a.t for a, b in zip(short, short[1:])]
        if median(gaps) >= BREAD_GAP and short[-1].t - short[0].t >= BREAD_SPAN:
            out.append(_m("breadcrumbing", short[BREAD_MIN - 1].n, who, f"{len(short)} short messages, usually {int(median(gaps) // 3600)} hours apart, over {int((short[-1].t - short[0].t) // 86400)} days, and none of them makes a plan."))
    return out


def _benching(speech):
    out = []
    for who in _people(speech):
        others_plan = [m for m in speech if m.speaker != who and W.plan(m.text)]
        soft = [m for m in _own(speech, who) if W.noncommittal(m.text) and any(p.t < m.t for p in others_plan)]
        if len(soft) >= BENCH_MIN and soft[-1].t - soft[0].t >= BENCH_SPAN:
            out.append(_m("benching", soft[BENCH_MIN - 1].n, who, f"{len(soft)} non-committal answers (maybe, we'll see) after someone made a plan, over {int((soft[-1].t - soft[0].t) // 3600)} hours."))
    return out


def _initiator(speech):
    starts = [m for i, m in enumerate(speech) if i == 0 or m.t - speech[i - 1].t >= INIT_GAP]
    if len(starts) < INIT_MIN: return []
    by: dict = {}
    for m in starts: by.setdefault(m.speaker, []).append(m)
    who, mine = max(by.items(), key=lambda kv: len(kv[1]))
    if len(mine) / len(starts) >= INIT_SHARE and len(by) >= 1 and len({m.speaker for m in speech}) >= 2:
        return [_m("initiator", mine[-1].n, who, f"{len(mine)} of the {len(starts)} times the talk started again after a pause of {int(INIT_GAP // 3600)} hours or more, it was this person.")]
    return []


def _hoovering(speech, evs):
    out = []
    for e in sorted(evs, key=lambda e: e["n"]):
        if e.get("kind") != "boundary" or not e.get("target") or e.get("t") is None: continue
        t_who = e["target"]
        for m in speech:
            if m.speaker == t_who and e["t"] + HOOVER_MIN_GAP <= m.t <= e["t"] + HOOVER_WINDOW and W.warm(m.text):
                out.append(_m("hoovering", m.n, t_who, f"A warm message came {int((m.t - e['t']) // 3600)} hours after {e['speaker']} set a boundary toward this person.", about=e["speaker"])); break
    return out


def _lovebomb(speech):
    out = []
    for who in _people(speech):
        mine = _own(speech, who); warm = [m for m in mine if W.warm(m.text)]
        for i in range(len(warm) - LOVE_COUNT + 1):
            win = warm[i:i + LOVE_COUNT]
            if win[-1].t - win[0].t > LOVE_WINDOW: continue
            inwin = [m for m in mine if win[0].t <= m.t <= win[-1].t]; others = [m for m in speech if m.speaker != who and win[0].t <= m.t <= win[-1].t and W.warm(m.text)]
            if len(win) / max(1, len(inwin)) >= LOVE_SHARE and len(others) <= LOVE_OTHER * len(win):
                out.append(_m("lovebomb", win[-1].n, who, f"{len(win)} warm messages within {max(1, int((win[-1].t - win[0].t) // 3600))} hours, much more than anyone else wrote.")); break
    return out


def _swing(speech, evs):
    out = []
    for e in sorted(evs, key=lambda e: e["n"]):
        if e.get("kind") != "harm" or not e.get("counts", True) or not e.get("target") or e.get("t") is None: continue
        w = [m for m in _own(speech, e["speaker"]) if W.warm(m.text)]
        if any(e["t"] - SWING_WINDOW <= m.t < e["t"] for m in w) and any(e["t"] < m.t <= e["t"] + SWING_WINDOW for m in w):
            out.append(_m("swing", e["n"], e["speaker"], "Warm wording, then a harmful message at the same person, then warm wording again, each within a day.", about=e["target"])); break
    return out


def _mixed(speech):
    out = []
    for who in _people(speech):
        mine = _own(speech, who)
        for a in mine:
            if not W.warm(a.text): continue
            b = next((m for m in mine if a.t < m.t <= a.t + MIXED_WINDOW and W.distance(m.text)), None)
            if b: out.append(_m("mixed", b.n, who, "Warm wording, then wording that holds back (not sure, need space), within a day.")); break
    return out


def _warmth_drop(speech):
    out = []
    for who in _people(speech):
        mine = _own(speech, who)
        for i in range(BASE_N, len(mine) - DROP_N + 1):
            base, drop = mine[i - BASE_N:i], mine[i:i + DROP_N]
            if sum(1 for m in base if W.warm(m.text) or W.words(m.text) >= BASE_LONG) >= BASE_N / 2 and all(W.cold(m.text) or W.words(m.text) <= 2 for m in drop) and not any(W.warm(m.text) for m in drop):
                out.append(_m("warmth_drop", drop[-1].n, who, f"After {BASE_N} warmer or longer messages, {DROP_N} in a row that are one or two words.")); break
    return out


def _checking(speech):
    out = []
    for who in _people(speech):
        checks = [m for m in _own(speech, who) if W.checkin(m.text)]
        for i in range(len(checks) - CHECK_COUNT + 1):
            win = checks[i:i + CHECK_COUNT]
            if win[-1].t - win[0].t > CHECK_WINDOW or any(b.t - a.t < CHECK_GAP for a, b in zip(win, win[1:])): continue
            replies = [m for m in speech if m.speaker != who and win[0].t <= m.t <= win[-1].t]
            if len(replies) < len(win) / 2:
                out.append(_m("checking", win[-1].n, who, f"{len(win)} check-in messages within {max(1, int((win[-1].t - win[0].t) // 3600))} hours, and few answers.")); break
    return out


def _withdrawal(speech, evs):
    out = []; end_t = max((m.t for m in speech), default=None)
    for e in sorted(evs, key=lambda e: e["n"]):
        if e.get("kind") not in ("boundary", "harm") or not e.get("counts", True) or not e.get("target") or e.get("t") is None or end_t is None: continue
        x = e["target"]; later_x = [m for m in _own(speech, x) if m.t > e["t"]]; earlier_x = [m for m in _own(speech, x) if m.t <= e["t"]]
        later_other = [m for m in speech if m.t > e["t"] and m.speaker != x]
        if len(earlier_x) >= 2 and not later_x and (end_t - e["t"] >= WITHDRAW_SILENCE or later_other):
            out.append(_m("withdrawal", e["n"], x, f"After {e['speaker']}'s message, this person wrote nothing more, although they had written {len(earlier_x)} messages before.", about=e["speaker"])); break
    return out


def _pressure(evs):
    out = []; by: dict = {}
    for e in sorted(evs, key=lambda e: e["n"]):
        if "ESC-04" in (e.get("codes") or ()) and e.get("counts", True) and e.get("target") and e.get("t") is not None: by.setdefault((e["speaker"], e["target"]), []).append(e)
    for (who, tgt), es in by.items():
        for i in range(len(es) - PRESS_MIN + 1):
            if es[i + PRESS_MIN - 1]["t"] - es[i]["t"] <= PRESS_WINDOW:
                out.append(_m("pressure", es[i + PRESS_MIN - 1]["n"], who, f"{PRESS_MIN} demands after a refusal within {int(PRESS_WINDOW // 60)} minutes.", about=tgt)); break
    return out


def _agitation(speech):
    out = []
    for who in _people(speech):
        hot = [m for m in _own(speech, who) if W.agitated(m.text)]
        for i in range(len(hot) - AGIT_COUNT + 1):
            if hot[i + AGIT_COUNT - 1].t - hot[i].t <= AGIT_WINDOW:
                out.append(_m("agitation", hot[i + AGIT_COUNT - 1].n, who, f"{AGIT_COUNT} messages within {int(AGIT_WINDOW // 60)} minutes with capitals or runs of ! and ?.")); break
    return out


def run(speech: Sequence[Any], evs: Sequence[Mapping], sig: Mapping | None = None) -> list:
    """The version 2 markers for the timed speech of one exchange. `speech`: messages with a time, in order; `evs`: FEM's events of the exchange."""
    return (_breadcrumbing(speech) + _benching(speech) + _initiator(speech) + _hoovering(speech, evs) + _lovebomb(speech) + _swing(speech, evs) + _mixed(speech)
            + _warmth_drop(speech) + _checking(speech) + _withdrawal(speech, evs) + _pressure(evs) + _agitation(speech))
