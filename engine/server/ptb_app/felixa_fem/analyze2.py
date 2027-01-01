"""Entry point of FEM phase 2: everything of phase 1 plus predicates, the loud track, the quiet track and the marks, per exchange.
No outlook yet (it needs labels first). No model is called. Same input, same output. Behaviour can raise a warning (W) or a quiet stage, but it never changes the loud stage."""
from __future__ import annotations
from typing import Any, Sequence

from . import loud, outlook, quiet, reference, timing
from .analyze import analyze_phase1
from .model import Message
from .profiles import get as get_profile
from .signs import QUIET_STAGES, STAGES

VERSION = "0.2.0-phase2"
LIMITS = ("No outlook is given yet and no accuracy figure exists: every threshold is an untested guess. It reads messages and patterns, not people or intent, and it is not context-free. "
          "The quiet track cannot tell busy from ignoring. Without timing or reply links it reads from words and message order only when asked to (the app always asks) and otherwise says \"not read\". A stage or a mark is not a verdict on a person. The High Risk lane is not built here.")


CLOSE_CALL = "A close call: the stage sits on the border between a hostile incident (S2) and a conflict that feeds itself (S3). It rests on the least evidence that moves it over, so a different reader could draw the line one stage away."


def close_call(peak: int, evs: Sequence[dict]) -> dict:
    """The S2-to-S3 border, from the checked events of one exchange (no new rule: it only says how close the stage was). S3 needs a clear attack that is hit back or joined: a peak of S3 that rests on one such reply is on the border, and so is a peak of S2 although a reply was found (something else held S3 back).
    It is a hint for the reader of the result, not a verdict. It changes no stage and no mark."""
    clear = sum(1 for e in evs if e.get("kind") == "harm" and (e.get("strength") or 0) >= 2)
    back = len(loud.replies([e for e in evs if e.get("kind") == "harm" and e.get("counts", True)]))
    on = (peak == 3 and back == 1) or (peak == 2 and back >= 1)
    return {"is": on, "clear_attacks": clear, "says": CLOSE_CALL if on else None}


def analyze(messages: Sequence[Any], candidates: Sequence[Any], profile: Any = None, gate_threshold: float | None = None, order_fallback: bool = False, hold_threats: bool = False) -> dict:
    res = analyze_phase1(messages, candidates, profile, gate_threshold, order_fallback)
    res["version"] = VERSION; res["phase"] = 2; res["limits"] = LIMITS
    if res["status"] != "read":
        res["exchange_results"] = []; res["predicates"] = []; res["marks"] = []; return res
    prof = get_profile(profile)[0]
    msgs = [m if isinstance(m, Message) else Message.from_mapping(m, i) for i, m in enumerate(messages, 1)]
    seen = set(); uniq = []
    for m in msgs:
        if m.n not in seen: seen.add(m.n); uniq.append(m)
    msgpos = {m.n: i for i, m in enumerate(uniq)}; speechpos = {m.n: i for i, m in enumerate(m for m in uniq if not m.presence)}
    by_n = {m.n: m for m in uniq}
    sig = res["behaviour"]; repeat_ns = {r["n"] for r in sig["repeats"]} | {r["repeat_of"] for r in sig["repeats"]}
    out = []; allp = []; allm = []
    for ex in res["exchanges"]:
        evs = [e for e in res["events"] if e["exchange_id"] == ex["exchange_id"]]
        lo = loud.run_exchange(ex["ns"], evs, speechpos, prof, {r for r in repeat_ns if r in set(ex["ns"])}, hold_threats)
        qu = {"people": [], "marks": []} if res.get("mode") == "order_only" else quiet.run_exchange(ex["ns"], sig, msgpos, prof)          # without times the quiet track is off: it cannot tell a missing answer from a missing clock
        marks = lo["marks"] + qu["marks"] + [{"n": e["n"], "mark": "HR", "track": "high_risk", "why": "Held for a person (safety flag on the candidate). Never changes a stage."} for e in evs if e["safety"]]
        marks.sort(key=lambda m: (speechpos.get(m["n"], 0), ["T", "I", "E", "B", "Q", "G", "HR"].index(m["mark"])))
        ti = {"status": "off", "reason": "Read from words and message order only: no times, so the timing patterns are off.", "markers": []} if res.get("mode") == "order_only" else timing.run_exchange(ex["ns"], by_n, evs, sig, qu["people"])
        ou = outlook.run_exchange(ex["ns"], lo, evs, sig, qu["people"], prof)          # step P: report only, changes no stage and no mark
        reference.annotate(marks, evs)          # a name and family on the mark; no stage, mark or rule changes
        out.append({"exchange_id": ex["exchange_id"], "ns": ex["ns"], "loud": {"stage": lo["stage"], "stage_name": STAGES[lo["stage"]], "peak": lo["peak"], "peak_name": STAGES[lo["peak"]], "by_message": lo["stage_by_message"],
                    "signs_by_message": {str(k): v for k, v in lo["signs_by_message"].items()}, "cool_downs": lo["cool_downs"], "excluded_by_profile": lo["excluded"], "close_call": close_call(lo["peak"], evs), **({"held_threats": lo["held_threats"]} if "held_threats" in lo else {})},
                    "quiet": [{**p, "stage_name": QUIET_STAGES[p["stage"]]} for p in qu["people"]], "marks": marks, "timing": ti, "outlook": ou})
        allp += [{**p, "exchange_id": ex["exchange_id"]} for p in lo["predicates"]]; allm += [{**m, "exchange_id": ex["exchange_id"]} for m in marks]
    res["exchange_results"] = out; res["predicates"] = allp; res["marks"] = allm;
    on = [x["timing"] for x in out if x["timing"]["status"] == "on"]; off = [x["timing"]["reason"] for x in out if x["timing"]["status"] == "off"]
    res["timing"] = {"track": "timing", "status": "on" if on else "off", "reason": None if on else (off[0] if off else None), "says": timing.SAYS, "markers": [{**m, "exchange_id": x["exchange_id"]} for x in out for m in x["timing"]["markers"]]}
    res["notes"] = [n for n in res["notes"] if not n.startswith("Phase 1")] + ["Phase 2: stages, predicates and marks are given; the outlook is not built. The tracks are independent."]
    return res
