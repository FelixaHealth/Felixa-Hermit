"""The outlook (spec section 9, step P): after each message, how likely is it that the chat gets worse soon, as low, medium or high. Never a percentage, never a stage, never a verdict.
REPORT ONLY until it has been tested (spec 10, metric 7: for each level, the share where a higher stage followed within 10 messages; see evals/fem_public/score_outlook.py). Nothing in the app shows it yet.

How: add the risk points of the signs in the last `profile.window` messages (spec 3.1 and 3.2; the points are in signs.py), apply the profile's levels (outlook_medium, outlook_high), and a rising trend (this window against the one before)
moves the level up by one (the last half window against the half window before it). At the top stage the answer is "top stage". Behaviour can raise the outlook but never the stage; this module reads the stage and changes nothing.
Version note: the spec said an early warning (W) sets at least medium. The mark W was removed from FEM on 2026-11-17, so that rule is gone.
Pure arithmetic: no model, same input same output. Every number below is an untested guess."""
from __future__ import annotations
from typing import Any, Mapping, Sequence

from .signs import SIGNS, STRONG_BONUS

SLOW_RATIO = 2.0              # a reply this many times slower than the group's normal is a "slow reply" (1 point)
IGNORED_POINTS = 2            # spec 3.2: ignored
FROZEN_POINTS = 3             # spec 3.2: frozen out (the Q3 message)
AGAIN_POINTS = 2              # spec 3.2: the same ask again
SLOW_POINTS = 1
TREND_MIN = 2                 # the last half window needs at least this many more points than the half window before it to count as rising
LEVELS = ("low", "medium", "high")
SAYS = "How the last few messages compare with the ones before: low, medium or high. It is not a stage, not a probability and not a verdict about anyone. Report only: it has not been tested."


def _level(points: int, prof: Any) -> int: return 2 if points >= prof.outlook_high else 1 if points >= prof.outlook_medium else 0


def message_points(n: int, lo: Mapping, evs_by_n: Mapping, per: Mapping, frozen: set, again: set) -> int:
    """The risk points one message adds (spec 3.1 and 3.2). Repair takes points away."""
    pts = 0
    for key in (lo.get("signs_by_message") or {}).get(n, []):
        if key in SIGNS and key != "repair": pts += SIGNS[key]["points"]
    if any(p["id"] == "pressure_loop" and p["at_n"] == n for p in lo.get("predicates", [])): pts += SIGNS[6]["points_after_refusal"] - SIGNS[6]["points"]          # a demand after a "no" is 3, not 2
    for e in evs_by_n.get(n, []):
        if e.get("counts", True) and e.get("kind") == "harm" and (e.get("strength") or 0) >= 3: pts += STRONG_BONUS
        if e.get("counts", True) and e.get("kind") == "repair": pts += SIGNS["repair"]["points"]
    p = per.get(n) or {}
    if p.get("ignored"): pts += IGNORED_POINTS
    if (p.get("gap_ratio") or 0) >= SLOW_RATIO: pts += SLOW_POINTS
    if n in frozen: pts += FROZEN_POINTS
    if n in again: pts += AGAIN_POINTS
    return pts


def run_exchange(ns: Sequence[int], lo: Mapping, evs: Sequence[Mapping], sig: Mapping, quiet_people: Sequence[Mapping], prof: Any) -> dict:
    """{"report_only": True, "by_message": [{"n", "points", "before", "level", "trend"}], "last": {...}, "says": ...} for one exchange (`ns` in order; `lo` the loud result)."""
    evs_by_n: dict = {}
    for e in evs: evs_by_n.setdefault(e["n"], []).append(e)
    per = {p["n"]: p for p in sig.get("per_message") or []}; frozen = {p["q3_n"] for p in quiet_people if p.get("q3_n") is not None}; again = {r["n"] for r in sig.get("repeats") or []}
    stage = {s["n"]: s["stage"] for s in lo.get("stage_by_message") or []}; W = prof.window
    pts = [max(0, message_points(n, lo, evs_by_n, per, frozen, again)) for n in ns]
    out = []
    for k, n in enumerate(ns):
        now = sum(pts[max(0, k - W + 1):k + 1]); h = max(1, W // 2)
        recent = sum(pts[max(0, k - h + 1):k + 1]); before = sum(pts[max(0, k - 2 * h + 1):max(0, k - h + 1)])
        base = _level(now, prof); rising = k + 1 > h and recent - before >= TREND_MIN
        level = min(2, base + (1 if rising else 0))
        out.append({"n": n, "points": now, "recent": recent, "before": before, "level": "top stage" if stage.get(n, 0) >= 4 else LEVELS[level], "trend": "rising" if rising else "steady"})
    return {"report_only": True, "window": W, "levels": {"medium": prof.outlook_medium, "high": prof.outlook_high}, "by_message": out, "last": out[-1] if out else None, "says": SAYS}
