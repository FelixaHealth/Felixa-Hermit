"""DEM, the De-escalation Model, version 1 (docs/DEM_DESIGN.md, sections 3 to 6, 11, 12). It DESCRIBES a fall from a stage; it has no stage line of its own and moves nothing. Pure rules over what FEM and TEM already give:
  - the conflict line: FEM's stage per message in each exchange (exchange_results[].loud.by_message), and FEM's repair messages (mark G) as the behaviours
  - the wording line: TEM's stage per message (timeline). High Risk is never calmed: in an exchange where TEM held High Risk this line only says "last held at message n"
Levels per exchange (D = de-escalation): D0 none (peak at S1 or below, or it never fell and no behaviour came), D1 attempt (a behaviour after the peak, no fall yet), D2 easing (fell one stage), D3 calmed (fell two or more, or to S0 or S1).
D4 Resolved is NOT given in this version: it needs a message from the other side that accepts (thanks, agreement, a plan) and no word rules for that were approved (design, open questions 3 and 9). `resolved` says "not read", never "no".
"Held": no rise for HOLD messages after the lowest point; a rise inside it is a relapse. A chat that ends before HOLD messages is "held: unknown". A fall is credited to the nearest earlier repair within CREDIT messages; none in range means "fell without a visible behaviour".
Silence is never calm: a fall with no behaviour is said as such. Not read when FEM was not read. Every constant is an untested guess. Held, unvalidated, describes messages and never people; no score for a person.
Not read yet: the empathy triangle (Tracks Empathy row) and disagreement marks, which the design adds as behaviours; the behaviours of the design that need new word rules (stepping back, a third person calming, a plan)."""
from __future__ import annotations
from typing import Any, Mapping, Sequence

VERSION = "0.1.0-held-unvalidated"
DEM_ON = True                      # the switch: with it off nothing here is called
CREDIT = 3                         # a repair this many messages (or fewer) before the first fall is credited with it
HOLD = 10                          # messages without a rise after the lowest point
LEVEL_NAME = {0: "D0 None", 1: "D1 Attempt", 2: "D2 Easing", 3: "D3 Calmed"}
LIMITS = ["Every number here is an untested guess. DEM describes how a chat fell, never why a person acted and never whether anyone is safe.", "D4 (resolved) is not read in this version: the other side's acceptance is not read yet.",
          "High Risk is never calmed: it only shows the last message it was held at."]


def _line(stages: Sequence[tuple[int, int]], behaviours: Sequence[int]) -> dict:
    """One stage line ((message number, stage) in order) and the repair messages in it -> what fell and how."""
    if not stages: return {"read": False}
    peak = max(s for _, s in stages); peak_n = next(n for n, s in stages if s == peak)
    after = [(n, s) for n, s in stages if n > peak_n]
    low = min((s for _, s in after), default=peak); low_n = next((n for n, s in after if s == low), peak_n)
    first_fall = next((n for n, s in after if s < peak), None); fall = peak - low
    attempt = [b for b in behaviours if b > peak_n or (b >= peak_n)]
    credited = max((b for b in behaviours if first_fall is not None and b < first_fall and first_fall - b <= CREDIT and b >= peak_n), default=None)
    rest = [(n, s) for n, s in stages if n > low_n]; rise = next((n for n, s in rest[:HOLD] if s > low), None)
    held = None if (rise is None and len(rest) < HOLD) else (rise is None)
    if peak <= 1: level = 0
    elif fall == 0: level = 1 if attempt else 0
    else: level = 3 if (fall >= 2 or low <= 1) else 2
    first_b = min(attempt, default=None)
    speed = None
    if first_fall is not None:
        gap = first_fall - (first_b if first_b is not None and first_b <= first_fall else peak_n)
        speed = {"messages_to_fall": gap, "peak_to_lowest": low_n - peak_n, "band": "quick" if gap <= 2 else "steady" if gap <= 6 else "slow"}
    return {"read": True, "level": level, "level_name": LEVEL_NAME[level], "peak": peak, "peak_n": peak_n, "lowest": low, "lowest_n": low_n, "fall": fall, "behaviours": sorted(behaviours), "credited": credited,
            "fell_without_behaviour": bool(fall and credited is None), "speed": speed, "held": held, "relapse_at": rise if fall else None}


def read(fem: Mapping | None, tem: Mapping | None = None) -> dict:
    """DEM for a run: `fem` is FEM's answer (fem_adapter.run), `tem` TEM's (felixa_safety.tem.read). Never raises: any failure is "not read"."""
    try:
        if not DEM_ON: return {"version": VERSION, "status": "off"}
        if not isinstance(fem, Mapping) or fem.get("status") != "read" or not fem.get("exchange_results"):
            return {"version": VERSION, "status": "not_read", "reason": "FEM was not read, so DEM is not read. It never says calm on silence.", "exchanges": [], "limits": LIMITS}
        reps = {(m["exchange_id"], int(m["n"])) for m in fem.get("marks") or [] if m.get("mark") == "G"}
        tem_by = {int(r["n"]): r for r in (tem or {}).get("timeline") or []}
        out = []
        for ex in fem["exchange_results"]:
            ns = [int(n) for n in ex.get("ns") or []]; eid = ex["exchange_id"]
            conflict = _line([(int(b["n"]), int(b["stage"])) for b in (ex.get("loud") or {}).get("by_message") or []], [n for e, n in reps if e == eid])
            hr = [n for n in ns if tem_by.get(n, {}).get("hr")]
            if not tem_by: wording: dict = {"read": False}
            elif hr: wording = {"read": True, "high_risk": True, "last_held_at": max(hr)}
            else: wording = _line([(n, int(tem_by[n]["stage"])) for n in ns if n in tem_by], [n for e, n in reps if e == eid])
            lv = conflict.get("level", 0); driver = "conflict"
            if wording.get("read") and not wording.get("high_risk") and wording["fall"] > conflict.get("fall", 0): driver = "wording"
            out.append({"exchange_id": eid, "level": lv, "level_name": LEVEL_NAME[lv], "driver": driver if conflict.get("fall") or wording.get("fall") else None, "conflict": conflict, "wording": wording, "resolved": "not_read"})
        calmed = sum(1 for e in out if e["level"] >= 2); held = sum(1 for e in out if e["level"] >= 2 and e["conflict"].get("held"))
        return {"version": VERSION, "status": "read", "exchanges": out, "summary": {"exchanges": len(out), "calmed": calmed, "held": held, "line": f"Calmed {calmed} of {len(out)}, held {held}"}, "limits": LIMITS}
    except Exception:
        return {"version": VERSION, "status": "not_read", "reason": "DEM could not read this chat.", "exchanges": [], "limits": LIMITS}
