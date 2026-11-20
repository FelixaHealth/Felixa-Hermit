"""DEM, the De-escalation Model, version 2 (docs/DEM_DESIGN.md, sections 11 and 12). It DESCRIBES a fall from a stage and what calmed it; it has no stage line of its own and moves nothing. Pure rules over what FEM, TEM and the AI's rung proposals give:
  - the conflict line: FEM's stage per message in each exchange (exchange_results[].loud.by_message); the wording line: TEM's stage per message. High Risk is never calmed: where TEM held High Risk the wording line only says "last held at message n"
  - the behaviours: the five rungs (dem_ai.py, proposed by the AI: R1 listening, R2 empathy, R3 rapport and repair, R4 influence, R5 behaviour change) and FEM's own repair messages (mark G, counted as R3). A rung counts only if the message has no hostile
    wording (no FEM harm event on it). `rungs` None means the AI did not read them: then only FEM's repair messages count and D4 is "not read".
The repair test (11.3): each R2 to R4 message is judged by the answer of the person it was aimed at within ANSWER messages: accepted (the answer has no hostile wording), rejected (it has), unanswered (none). A writer who was not in the conflict (a third person) is judged
by the next two messages from either side. Counts are of messages, never of people. Without who wrote each message the test cannot be made and a repair is credited by the old window (CREDIT messages before the first fall).
Levels (11.4): D0 no calming behaviour, or the chat never passed S1. D1 a behaviour, none accepted or no fall yet. D2 an accepted repair and the stage fell one (or it fell more but rose again inside HOLD). D3 an accepted repair and it fell two or more, or to S0 or S1, and held
(held unknown when the chat ends before HOLD messages). D4 D3 and R5 reached after the peak. Flags: relapse; "fell without a visible behaviour" (the stage fell on its own: never counted as calm); "solution before listening" (R4 before any R1 to R3: internal, reported never penalised).
Silence is never calm. Not read when FEM was not read. Every constant is an untested guess. Held, unvalidated; describes messages and never people; no score for a person.
Not read yet: disagreement marks (the design leaves them on FEM, open question 16) and a third person's counterspeech beyond the five rungs."""
from __future__ import annotations
from typing import Any, Mapping, Sequence

VERSION = "0.2.0-held-unvalidated"
DEM_ON = True                      # the switch: with it off nothing here is called
CREDIT = 3                         # without who wrote what: a repair this many messages (or fewer) before the first fall is credited with it
HOLD = 10                          # messages without a rise after the lowest point
ANSWER = 3                         # messages in which the person a repair was aimed at can answer it
LEVEL_NAME = {0: "D0 None", 1: "D1 Attempt", 2: "D2 Easing", 3: "D3 Calmed", 4: "D4 Resolved"}
LIMITS = ["Every number here is an untested guess. DEM describes how a chat fell and what came before, never why a person acted and never whether anyone is safe.", "High Risk is never calmed: it only shows the last message it was held at.",
          "A fall with no calming behaviour before it is said as such and is not counted as calm."]


def _line(stages: Sequence[tuple[int, int]]) -> dict:
    """One stage line ((message number, stage) in order): its peak, lowest point, fall, whether it held, and where it first fell."""
    if not stages: return {"read": False}
    peak = max(s for _, s in stages); peak_n = next(n for n, s in stages if s == peak)
    after = [(n, s) for n, s in stages if n > peak_n]
    low = min((s for _, s in after), default=peak); low_n = next((n for n, s in after if s == low), peak_n)
    first_fall = next((n for n, s in after if s < peak), None)
    rest = [(n, s) for n, s in stages if n > low_n]; rise = next((n for n, s in rest[:HOLD] if s > low), None)
    return {"read": True, "peak": peak, "peak_n": peak_n, "lowest": low, "lowest_n": low_n, "fall": peak - low, "first_fall_n": first_fall, "held": None if (rise is None and len(rest) < HOLD) else (rise is None),
            "relapse_at": rise if peak > low else None}


def _speed(line: Mapping, first_b: int | None) -> dict | None:
    if not line.get("read") or line.get("first_fall_n") is None: return None
    gap = line["first_fall_n"] - (first_b if first_b is not None and first_b <= line["first_fall_n"] else line["peak_n"])
    return {"messages_to_fall": gap, "peak_to_lowest": line["lowest_n"] - line["peak_n"], "band": "quick" if gap <= 2 else "steady" if gap <= 6 else "slow"}


def _hits(ns: Sequence[int], rungs: Sequence[Mapping] | None, g: Sequence[int], harm: Mapping[int, Mapping]) -> list[dict]:
    """The calming behaviours of an exchange: the AI's rungs and FEM's repair messages (R3), only on messages with no hostile wording, in message order."""
    inside = set(ns); out: dict[tuple[int, str], dict] = {}
    for r in rungs or ():
        if int(r["n"]) in inside and int(r["n"]) not in harm: out.setdefault((int(r["n"]), r["rung"]), {"n": int(r["n"]), "rung": r["rung"], "to": r.get("to"), "source": "ai"})
    for n in g:
        if n in inside and n not in harm: out.setdefault((n, "R3"), {"n": n, "rung": "R3", "to": None, "source": "fem"})
    return sorted(out.values(), key=lambda h: (h["n"], h["rung"]))


def _reply(h: Mapping, ns: Sequence[int], who: Mapping[int, str], harm: Mapping[int, Mapping], in_conflict: set) -> tuple[str, int | None]:
    """(accepted / rejected / unanswered, the number of the message that answered) for one repair message."""
    n = h["n"]; w = who.get(n); later = [m for m in ns if m > n]
    if w is None: return "unanswered", None
    if w not in in_conflict:                                        # a third person: the next two messages from either side
        nxt = later[:2]
        v = "unanswered" if not nxt else ("rejected" if any(m in harm for m in nxt) else "accepted")
        return v, next((m for m in nxt if who.get(m) not in (None, w)), None)          # the first reply from someone else: when it is only a thank-you it is the answer, not a repair
    t = h.get("to") or next((who[m] for m in reversed([m for m in ns if m < n]) if who.get(m) not in (None, w)), None)
    for m in later[:ANSWER]:
        if who.get(m) == t: return ("rejected" if m in harm else "accepted"), m
    return "unanswered", None


def _test(h: Mapping, ns: Sequence[int], who: Mapping[int, str], harm: Mapping[int, Mapping], in_conflict: set) -> str:
    """accepted / rejected / unanswered for one repair message."""
    return _reply(h, ns, who, harm, in_conflict)[0]


RUNG_WORD = {"R1": "listening", "R2": "empathy", "R3": "a repair", "R4": "a proposal", "R5": "a change of behaviour"}
OUTCOMES = ("none", "attempt_no_fall", "eased", "relapsed", "calmed", "resolved", "ended_not_calmed", "fell_unexplained")


def outcome_of(level: int, c: Mapping, ok: Sequence[Mapping], tried: bool, last_stage: int | None) -> str:
    """One fixed word for what happened in an exchange, so a person can check it against the chat."""
    if not c.get("read") or c.get("peak", 0) <= 1: return "none"
    if c.get("fall") and not ok: return "fell_unexplained"          # the stage fell on its own: not counted as calm
    if level == 4: return "resolved"
    if level == 3: return "calmed"
    if level == 2: return "relapsed" if c.get("held") is False else "eased"
    if tried: return "attempt_no_fall"
    return "ended_not_calmed" if (last_stage or 0) >= 2 else "none"


def words(outcome: str, c: Mapping, ok: Sequence[Mapping]) -> str:
    """One plain sentence, the same wording every time (design 7.1). Names the message numbers and the kind of behaviour, never a person."""
    if not c.get("read"): return "This exchange could not be read."
    base = f"Peak S{c['peak']} at message {c['peak_n']}"
    after = f" after {RUNG_WORD[ok[0]['rung']]} at message {ok[0]['n']}" if ok else ""
    low = f", S{c['lowest']} at message {c['lowest_n']}{after}" if c.get("fall") else ""
    held = {True: ", held", False: f", rose again at message {c.get('relapse_at')}", None: ", the chat ended too soon to tell if it held"}[c.get("held")] if c.get("fall") else ""
    tail = {"none": ". No calming behaviour changed the stage.", "attempt_no_fall": ". A calming behaviour came, the stage did not fall.", "ended_not_calmed": ". The exchange ended without calming.", "fell_unexplained": ". The stage fell with no calming behaviour before it: not counted as calm."}.get(outcome, "")
    return base + low + held + (tail if outcome in ("none", "attempt_no_fall", "ended_not_calmed", "fell_unexplained") else ".")


def read(fem: Mapping | None, tem: Mapping | None = None, rungs: Sequence[Mapping] | None = None, speakers: Mapping[int, str] | None = None) -> dict:
    """DEM for a run. `fem`: FEM's answer (fem_adapter.run); `tem`: TEM's (felixa_safety.tem.read); `rungs`: the AI's proposals [{"n", "rung", "to"}] (None = not read); `speakers`: message number -> writer label.
    Never raises: any failure is "not read"."""
    try:
        if not DEM_ON: return {"version": VERSION, "status": "off"}
        if not isinstance(fem, Mapping) or fem.get("status") != "read" or not fem.get("exchange_results"):
            return {"version": VERSION, "status": "not_read", "reason": "FEM was not read, so DEM is not read. It never says calm on silence.", "exchanges": [], "limits": LIMITS}
        who = {int(k): v for k, v in (speakers or {}).items()}
        g_all = [(m["exchange_id"], int(m["n"])) for m in fem.get("marks") or [] if m.get("mark") == "G"]
        events = [e for e in fem.get("events") or [] if e.get("kind") == "harm"]
        tem_by = {int(r["n"]): r for r in (tem or {}).get("timeline") or []}
        out = []; marks = []
        for ex in fem["exchange_results"]:
            ns = [int(n) for n in ex.get("ns") or []]; eid = ex["exchange_id"]; harm = {int(e["n"]): e for e in events if e.get("exchange_id") == eid}
            conflict_line = _line([(int(b["n"]), int(b["stage"])) for b in (ex.get("loud") or {}).get("by_message") or []])
            hr = [n for n in ns if tem_by.get(n, {}).get("hr")]
            if not tem_by: wording: dict = {"read": False}
            elif hr: wording = {"read": True, "high_risk": True, "last_held_at": max(hr)}
            else: wording = _line([(n, int(tem_by[n]["stage"])) for n in ns if n in tem_by])
            hits = _hits(ns, rungs, [n for e, n in g_all if e == eid], harm)
            in_conflict = {e.get("speaker") for e in harm.values()} | {e.get("target") for e in harm.values()}; in_conflict.discard(None)
            repairs = [h for h in hits if h["rung"] in ("R2", "R3", "R4")]; counts = {"tried": len(repairs), "accepted": 0, "rejected": 0, "unanswered": 0}; judged = []
            only_r3 = {n for n in {h["n"] for h in hits} if {x["rung"] for x in hits if x["n"] == n} == {"R3"}}; consumed: set[int] = set(); kept = []          # a message with nothing but a repair (a thank-you) written by the target, in the answer window of an earlier repair, IS that repair's answer: it does not start a repair of its own
            for h in repairs:
                if h["n"] in consumed: continue
                v, a = _reply(h, ns, who, harm, in_conflict) if who else (None, None); judged.append({**h, "answer": v}); kept.append(h)
                if v: counts[v] += 1
                if v == "accepted" and a in only_r3: consumed.add(a)
            counts["tried"] = len(kept)
            c = conflict_line
            if c.get("read"):
                if who: ok = [j for j in judged if j["answer"] == "accepted" and j["n"] >= c["peak_n"]]
                else: ok = [j for j in judged if c.get("first_fall_n") is not None and j["n"] >= c["peak_n"] and 0 < c["first_fall_n"] - j["n"] <= CREDIT]               # no writers: the old credit window
            else: ok = []
            tried_after = [h for h in hits if h["rung"] != "R5" and c.get("read") and h["n"] >= c["peak_n"]]; r5_all = [h for h in hits if h["rung"] == "R5" and c.get("read") and h["n"] > c["peak_n"]]
            fall = max(c.get("fall", 0), 0 if (wording.get("high_risk") or not wording.get("read")) else wording["fall"]); low = c.get("lowest", 0) if c.get("read") else 0
            peak = c.get("peak", 0)
            if not c.get("read") or peak <= 1 or not hits: level = 0
            elif not tried_after: level = 0
            elif not ok or fall == 0: level = 1
            elif (fall >= 2 or low <= 1) and c.get("held") is not False: level = 3
            else: level = 2
            repairers = {who.get(j["n"]) for j in ok}; r5_after = [h for h in r5_all if not who or who.get(h["n"]) not in repairers]          # the OTHER side changes what it does: not the writer of the repair
            if level == 3 and rungs is not None and r5_after: level = 4
            first_b = min((h["n"] for h in tried_after), default=None)
            order = [h["rung"] for h in hits]; low_rungs = [h["n"] for h in hits if h["rung"] in ("R1", "R2", "R3")]; r4 = [h["n"] for h in hits if h["rung"] == "R4"]
            driver = "wording" if (wording.get("read") and not wording.get("high_risk") and wording["fall"] > c.get("fall", 0)) else ("conflict" if fall else None)
            out.append({"exchange_id": eid, "level": level, "level_name": LEVEL_NAME[level], "driver": driver, "conflict": {**c, "speed": _speed(c, first_b)}, "wording": {**wording, "speed": _speed(wording, first_b)}, "behaviours": judged if who else [{**h, "answer": None} for h in repairs],
                        "rungs": order, "highest_rung": max((h["rung"] for h in hits), default=None), "repairs": counts, "first_attempt_accepted": (judged[0]["answer"] == "accepted") if (judged and who) else None,
                        "resolved": ("yes" if level == 4 else "no") if rungs is not None else "not_read", "fell_without_visible_behaviour": bool(c.get("fall") and not ok), "relapse_at": c.get("relapse_at"), "held": c.get("held"),
                        "outcome": outcome_of(level, c, ok, bool(tried_after), (ex.get("loud") or {}).get("by_message", [{}])[-1].get("stage")), "internal": {"solution_before_listening": bool(r4 and (not low_rungs or min(r4) < min(low_rungs)))}})
            out[-1]["words"] = words(out[-1]["outcome"], c, ok)
            for h in hits:
                if h["rung"] == "R3": marks.append({"n": h["n"], "mark": "G", "exchange_id": eid})
                elif h["rung"] == "R2": marks.append({"n": h["n"], "mark": "E", "exchange_id": eid, "kind": "empathy"})
            if level >= 2 and c.get("first_fall_n") is not None: marks.append({"n": c["first_fall_n"], "mark": "D", "exchange_id": eid})
            if level == 4: marks.append({"n": min(h["n"] for h in r5_after), "mark": "R", "exchange_id": eid})
        calmed = sum(1 for e in out if e["level"] >= 3); held = sum(1 for e in out if e["level"] >= 3 and e["held"] is not False)
        return {"version": VERSION, "status": "read", "rungs_read": rungs is not None, "exchanges": out, "marks": marks, "summary": {"exchanges": len(out), "calmed": calmed, "held": held, "resolved": sum(1 for e in out if e["level"] == 4), "line": f"Calmed {calmed} of {len(out)}, held {held}"}, "limits": LIMITS}
    except Exception:
        return {"version": VERSION, "status": "not_read", "reason": "DEM could not read this chat.", "exchanges": [], "limits": LIMITS}
