"""The escalation predicates (specification, section 5), evaluated on the events of ONE episode, in order. A trajectory needs at least two connected events and at least one supported predicate. Windows, counts and thresholds are provisional (definitions.py).
Only supported incidents count: an uncertain candidate (a quoted or negated message), a repeat word for word, or a boundary is never an incident. A predicate names the events it rests on (`event_ns`) and the event that completes it (`at_n`)."""
from __future__ import annotations
from typing import Sequence

from .definitions import RECIPROCAL_MIN_INTENSITY, WINDOW, WINDOW_MIN_INCIDENTS, WINDOW_MIN_RISE

STRONG = ("named", "reply")                                  # how a target was found: said, or from the reply link (the previous other speaker is a guess, so the finding is only provisional)


def _incident(e) -> bool:
    return e["kind"] == "harm" and e["evidence_status"] == "supported" and (e["intensity"] or 0) >= 1


def _p(pid, code, status, events, at, speaker=None, target=None, note="", extra=None):
    quality = "explicit" if all(e.get("target_basis") in STRONG or e.get("target_basis") is None for e in events) else "limited"
    return {"id": pid, "code": code, "status": status, "event_ns": [e["n"] for e in events], "at_n": at["n"], "speaker": speaker, "target": target, "note": note, "target_quality": quality, **(extra or {})}


def evaluate(events: Sequence[dict], episode_ns: Sequence[int], pos: dict, mild: frozenset | set = frozenset()) -> list[dict]:
    """`mild`: message numbers the application marked only for a mild reading (said in fun, banter level strict): such a message is an incident for the first stage but takes part in no predicate."""
    ev = [e for e in events if e["kind"] in ("harm", "boundary", "repair")]
    inc = [e for e in ev if _incident(e) and e["n"] not in mild]; bnd = [e for e in ev if e["kind"] == "boundary"]
    out: list[dict] = []
    if len(ev) < 2: return out                                                      # a trajectory needs two connected events
    # 1. intensity rise: same speaker and target, a prior incident of at least 1, a later one strictly stronger
    seen: dict = {}
    for e in inc:
        key = (e["speaker"], e["target"])
        if e["target"] is not None and key in seen and e["intensity"] > seen[key]["intensity"]:
            first = seen[key]
            out.append(_p("intensity_rise", "ESC-11", "supported", [first, e], e, e["speaker"], e["target"], "A later message of the same speaker at the same target is stronger than an earlier one."))
            seen[key] = e
        elif key not in seen or e["intensity"] > seen[key]["intensity"]: seen.setdefault(key, e)
    # 2. pressure after refusal, and boundary disregard: a refusal or a stop request, then the same speaker goes on
    for b in bnd:
        a_, b_ = b["speaker"], b["target"]
        if b_ is None: continue
        later = [e for e in inc if pos[e["n"]] > pos[b["n"]] and e["speaker"] == b_ and e["target"] == a_]
        before = [e for e in inc if pos[e["n"]] < pos[b["n"]] and e["speaker"] == b_ and e["target"] == a_]
        if not later: continue
        press = [e for e in later if "ESC-04" in e["codes"]]
        if press: out.append(_p("pressure_after_refusal", "ESC-04", "supported", [b, press[0]], press[0], b_, a_, "A demand is renewed after a refusal."))
        elif before: out.append(_p("boundary_disregard", "ESC-13", "supported", [before[-1], b, later[0]], later[0], b_, a_, "Harmful messages go on after an explicit stop request."))
    # 3. reciprocal hostility: one-sided at first, then the other side is hostile too
    for i in inc:
        x, y = i["speaker"], i["target"]
        if y is None: continue
        if any(pos[k["n"]] < pos[i["n"]] and k["speaker"] == y and k["target"] == x for k in inc): continue          # not one-sided from the start
        back = [k for k in inc if pos[k["n"]] > pos[i["n"]] and k["speaker"] == y and k["target"] == x and max(i["intensity"], k["intensity"]) >= RECIPROCAL_MIN_INTENSITY]          # a taunt answered by a taunt is friction, not a conflict both ways
        if back:
            defensive = any(b["speaker"] == y and b["target"] == x and pos[i["n"]] < pos[b["n"]] < pos[back[0]["n"]] for b in bnd)
            if not any(p["id"] == "reciprocal_hostility" and p["speaker"] == x and p["target"] == y for p in out):
                out.append(_p("reciprocal_hostility", "ESC-08", "supported", [i, back[0]], back[0], x, y, "A one-sided exchange becomes hostile on both sides.", {"first_observed": x, "response_possibly_defensive": defensive}))
    # 4. collective targeting: more speakers direct harm at the same target (one more is a candidate, two or more is supported)
    targets = {i["target"] for i in inc if i["target"]}
    for t in sorted(targets):
        mine = [i for i in inc if i["target"] == t]
        if not mine: continue
        first = mine[0]; extra: dict = {}
        for i in mine[1:]:
            if i["speaker"] not in (first["speaker"], t): extra.setdefault(i["speaker"], i)
        if extra:
            ex = sorted(extra.values(), key=lambda e: pos[e["n"]])
            out.append(_p("collective_targeting", "ESC-09", "supported" if len(extra) >= 2 else "candidate", [first] + ex, ex[-1], first["speaker"], t, f"{len(extra)} more speaker{'s' if len(extra) != 1 else ''} direct harm at the same target.", {"additional_speakers": sorted(extra)}))
    # 5. frequency rise: two consecutive windows of WINDOW messages of the episode; the later has at least 3 incidents and at least 2 more
    ns = list(episode_ns); wins = [ns[k:k + WINDOW] for k in range(0, len(ns), WINDOW)]
    cnt = [sum(1 for e in inc if e["n"] in set(w)) for w in wins]
    for k in range(1, len(wins)):
        if len(wins[k]) == WINDOW and cnt[k] >= WINDOW_MIN_INCIDENTS and cnt[k] - cnt[k - 1] >= WINDOW_MIN_RISE:
            es = [e for e in inc if e["n"] in set(wins[k - 1] + wins[k])]
            out.append(_p("frequency_rise", "ESC-12", "supported", es, es[-1], None, None, f"{cnt[k]} incidents in a window of {WINDOW} messages after {cnt[k - 1]} in the one before.", {"windows": [cnt[k - 1], cnt[k]]}))
            break
    # 6. polarization: a collective targeting and hostility both ways (a candidate), and a call to exclude or oppose someone (supported)
    coll = [p for p in out if p["id"] == "collective_targeting" and p["status"] == "supported"]; rec = [p for p in out if p["id"] == "reciprocal_hostility"]
    recruit = [e for e in ev if "ESC-10" in e["codes"] and e["evidence_status"] == "supported" and e["n"] not in mild]
    if coll and rec:
        e0 = max([e for e in ev if e["n"] in set(coll[0]["event_ns"] + rec[0]["event_ns"])], key=lambda e: pos[e["n"]])
        out.append(_p("polarization", "ESC-09", "supported" if recruit else "candidate", [e0], e0, None, None, "Hostility goes both ways while several speakers target one person." + (" A call to exclude or oppose someone is in the exchange." if recruit else "")))
    return out
