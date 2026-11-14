"""Entry point of FEM phase 2: everything of phase 1 plus predicates, the loud track, the quiet track and the marks, per exchange.
No outlook yet (it needs labels first). No model is called. Same input, same output. Behaviour can raise a warning (W) or a quiet stage, but it never changes the loud stage."""
from __future__ import annotations
from typing import Any, Sequence

from . import loud, quiet
from .analyze import analyze_phase1
from .model import Message
from .profiles import get as get_profile
from .signs import QUIET_STAGES, STAGES

VERSION = "0.2.0-phase2"
LIMITS = ("No outlook is given yet and no accuracy figure exists: every threshold is an untested guess. It reads messages and patterns, not people or intent, and it is not context-free. "
          "The quiet track cannot tell busy from ignoring. Without timing or reply links it says \"not read\". A stage or a mark is not a verdict on a person. The High Risk lane is not built here.")


def analyze(messages: Sequence[Any], candidates: Sequence[Any], profile: Any = None, gate_threshold: float | None = None) -> dict:
    res = analyze_phase1(messages, candidates, profile, gate_threshold)
    res["version"] = VERSION; res["phase"] = 2; res["limits"] = LIMITS
    if res["status"] != "read":
        res["exchange_results"] = []; res["predicates"] = []; res["marks"] = []; return res
    prof = get_profile(profile)[0]
    msgs = [m if isinstance(m, Message) else Message.from_mapping(m, i) for i, m in enumerate(messages, 1)]
    seen = set(); uniq = []
    for m in msgs:
        if m.n not in seen: seen.add(m.n); uniq.append(m)
    msgpos = {m.n: i for i, m in enumerate(uniq)}; speechpos = {m.n: i for i, m in enumerate(m for m in uniq if not m.presence)}
    sig = res["behaviour"]; repeat_ns = {r["n"] for r in sig["repeats"]} | {r["repeat_of"] for r in sig["repeats"]}
    out = []; allp = []; allm = []
    for ex in res["exchanges"]:
        evs = [e for e in res["events"] if e["exchange_id"] == ex["exchange_id"]]
        lo = loud.run_exchange(ex["ns"], evs, speechpos, prof, {r for r in repeat_ns if r in set(ex["ns"])})
        qu = quiet.run_exchange(ex["ns"], sig, msgpos, prof)
        marks = lo["marks"] + qu["marks"] + [{"n": e["n"], "mark": "B", "track": "high_risk", "why": "Held for a person (safety flag on the candidate). Never changes a stage."} for e in evs if e["safety"]]
        marks.sort(key=lambda m: (speechpos.get(m["n"], 0), "YWRQGB".index(m["mark"])))
        out.append({"exchange_id": ex["exchange_id"], "ns": ex["ns"], "loud": {"stage": lo["stage"], "stage_name": STAGES[lo["stage"]], "peak": lo["peak"], "peak_name": STAGES[lo["peak"]], "by_message": lo["stage_by_message"],
                    "signs_by_message": {str(k): v for k, v in lo["signs_by_message"].items()}, "cool_downs": lo["cool_downs"], "excluded_by_profile": lo["excluded"]},
                    "quiet": [{**p, "stage_name": QUIET_STAGES[p["stage"]]} for p in qu["people"]], "marks": marks})
        allp += [{**p, "exchange_id": ex["exchange_id"]} for p in lo["predicates"]]; allm += [{**m, "exchange_id": ex["exchange_id"]} for m in marks]
    res["exchange_results"] = out; res["predicates"] = allp; res["marks"] = allm
    res["notes"] = [n for n in res["notes"] if not n.startswith("Phase 1")] + ["Phase 2: stages, predicates and marks are given; the outlook is not built. The tracks are independent."]
    return res
