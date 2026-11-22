"""Entry point of FEM phase 1: messages and candidates in; checked events, behaviour signals, the gate and notes out. No stage, no predicate, no mark, no outlook yet (phase 2).
No model is called. Same input, same output."""
from __future__ import annotations
from typing import Any, Mapping, Sequence

from . import behaviour, descriptive, profiles
from .checker import check, group_exchanges
from .model import Candidate, Message

VERSION = "0.1.0-phase1"
LIMITS = ("Phase 1 only: no stage, no risk and no outlook is given. It reads messages and patterns, not people or intent. It is not context-free. "
          "The quiet-track signals cannot tell busy from ignoring. Without timing or reply links it reads from words and message order only when asked to (the app always asks) and otherwise says \"not read\". All settings are untested guesses; no accuracy figure exists.")


ORDER_ONLY = "Read from words and message order only. This chat has too few times or reply links for a full reading, so no reply gaps, no unanswered messages and no quiet track are given. Treat the stage as weaker than a full reading. A calm result here means no sign was found in the words; it cannot rule out a quiet pattern."


def analyze_phase1(messages: Sequence[Any], candidates: Sequence[Any], profile: Any = None, gate_threshold: float | None = None, order_fallback: bool = False) -> dict:
    prof, known = profiles.get(profile)
    gate_t = behaviour.GATE_COVERAGE if gate_threshold is None else gate_threshold
    notes: list[str] = []
    if not known and profile not in (None, ""): notes.append(f"Profile \"{profile}\" is not known; General was used.")
    elif not known: notes.append("No profile was given; General was used.")
    msgs: list[Message] = []; seen_n: set = set()
    for i, m in enumerate(messages or (), 1):
        mm = m if isinstance(m, Message) else Message.from_mapping(m, i)
        if mm.n in seen_n: notes.append(f"Message number {mm.n} appeared twice; the second one was left out."); continue
        seen_n.add(mm.n); msgs.append(mm)
    cands = [c if isinstance(c, Candidate) else Candidate.from_mapping(c) for c in (candidates or ())]
    gate = behaviour.gate_result(msgs, gate_t)
    order_only = bool(order_fallback and not gate["passed"] and any(not m.presence for m in msgs))          # a fallback the caller asks for: the loud track from words and order, the quiet track off, and the result says so
    base = {"engine": "felixa_fem", "version": VERSION, "phase": 1, "profile": {**prof.to_dict(), "known": known}, "gate": gate, "limits": LIMITS, "analytics": descriptive.describe(msgs),
            "mode": "order_only" if order_only else "full", "read_basis": ORDER_ONLY if order_only else None}
    if not gate["passed"] and not order_only:
        return {**base, "status": "not_read", "reason": gate["reason"], "exchanges": [], "events": [], "behaviour": None, "candidates_received": len(cands),
                "notes": notes + ["No stage and no risk is given. This is not \"calm\". The analytics describe the chat (order and speakers only); add times or reply links to unlock a reading."]}
    exchanges = group_exchanges(msgs); events, cn = check(msgs, exchanges, cands)
    sig = behaviour.signals(msgs, prof, [e.n for e in events if e.kind == "boundary"])
    if order_only: notes.append(ORDER_ONLY)
    notes += cn + ["Phase 1: events and behaviour signals only. Stages, predicates and marks are not built yet."]
    return {**base, "status": "read", "reason": None, "exchanges": [e.to_dict() for e in exchanges], "events": [e.to_dict() for e in events], "behaviour": sig,
            "candidates_received": len(cands), "notes": notes}
