"""Live reading: messages arrive one at a time and after each one FEM says where the chat stands now, with no look-ahead.
`LiveReader.add(message, candidates)` re-reads the messages so far (same rules as `analyze`) and returns a snapshot for the message just added: the stage of its exchange, the quiet state, the marks that are new, and the points of the exchange so far.
 - first_sign_n: the first message with a counted sign (a start candidate: it becomes "Y" only if the exchange later reaches S2)
 - warning_n: the first early warning (W)
 - hostile_n: the first message at S2
 - escalation_n: the first message at S3 ("feeds itself", the R mark). This is the point of escalation FEM reports. It is known at the message itself, not later.
Quiet-track findings come late by nature: an unanswered message can only be called ignored once the answer is overdue and others have been answered meanwhile. Their `known_at` says when they appeared.
Nothing here says how accurate any point is: that needs labelled chats (spec section 10)."""
from __future__ import annotations
from typing import Any, Mapping, Sequence

from .analyze2 import analyze
from .signs import STAGES


class LiveReader:
    def __init__(self, profile: Any = None, gate_threshold: float | None = None, order_fallback: bool = False):
        self.profile = profile; self.gate = gate_threshold; self.order_fallback = order_fallback
        self.messages: list = []; self.candidates: list = []; self._seen_marks: set = set(); self.last: dict | None = None

    def add(self, message: Mapping, candidates: Sequence[Mapping] = ()) -> dict:
        """Add one message (and any candidates readers have for it or for earlier messages) and return the snapshot. Candidates for earlier messages are allowed (an engine flag may arrive late); the snapshot then shows the effect."""
        self.messages.append(dict(message)); self.candidates.extend(candidates)
        return self.snapshot()

    def snapshot(self) -> dict:
        res = analyze(self.messages, self.candidates, self.profile, self.gate, self.order_fallback)
        n = self.messages[-1].get("n") if self.messages else None
        n = n if isinstance(n, int) else len(self.messages)
        base = {"n": n, "status": res["status"], "reason": res["reason"], "gate": res["gate"], "profile": res["profile"], "limits": res["limits"], "analytics": res["analytics"]}
        if res["status"] != "read":
            self.last = {**base, "exchange": None, "new_marks": [], "points": None, "stage": None, "stage_name": None, "quiet": []}; return self.last
        ex = next((e for e in res["exchange_results"] if n in e["ns"]), res["exchange_results"][-1] if res["exchange_results"] else None)
        new = []
        for m in res["marks"]:
            key = (m["exchange_id"], m["n"], m["mark"], m.get("person"))
            if key not in self._seen_marks: self._seen_marks.add(key); new.append({**m, "known_at": n})
        pts = None; stage = None; stage_name = None; quiet = []
        if ex:
            by = ex["loud"]["by_message"]; first = lambda lvl: next((x["n"] for x in by if x["stage"] >= lvl), None)
            signs = ex["loud"]["signs_by_message"]
            pts = {"first_sign_n": min((int(k) for k in signs), default=None), "warning_n": next((m["n"] for m in ex.get("legacy_marks", []) if m["mark"] == "W" and m["track"] == "loud"), None), "hostile_n": first(2), "escalation_n": first(3), "breakdown_n": first(4)}
            stage = ex["loud"]["stage"]; stage_name = ex["loud"]["stage_name"]; quiet = [p for p in ex["quiet"] if p["stage"] >= 1]
        self.last = {**base, "exchange": ex["exchange_id"] if ex else None, "stage": stage, "stage_name": stage_name, "peak": ex["loud"]["peak"] if ex else None, "quiet": quiet, "new_marks": new, "points": pts,
                     "note": "A point is what FEM reports, not a verified fact. No accuracy figure exists yet."}
        return self.last
