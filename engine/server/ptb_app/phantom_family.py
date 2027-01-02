"""The Phantom engine inside a Hermit run: engine.family "phantom" or "both".

Phantom is the sealed copy of the Felixa Phantom app (engine/phantom/, never edited), run in a worker process by engine/phantom_bridge/. It evaluates the community (the 13 signals, the health score, badges, alerts, flags, Vibe Check);
Hermit evaluates escalation. The two read the same messages (the run's own scope, time frame and volume, the same hand-off screen) through the same reader (`caller`: Ollama, Anthropic, OpenAI, the Claude login), so every message that
leaves the computer is masked by `callers._outgoing` exactly as for Hermit. Phantom's own readers are never used. The result gets `result["family"]` and `result["phantom"]`; Hermit's own fields stay as they are.
  "both":    the unchanged Hermit run, then Phantom. When Phantom fails, the Hermit result is kept and result["phantom"] says why.
  "phantom": the Hermit word rules make the shell of the result (its counts, which Master reads), and Phantom reads. No Hermit AI reading happens.
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping, Sequence

from . import pipeline
from .pipeline import AnalysisError

SOURCE_COMMIT = "8755438"                                  # engine/PHANTOM_SOURCE.md (a test keeps the two equal)
VERSION = f"phantom-{SOURCE_COMMIT}"
ENGINE_DIR = Path(__file__).resolve().parents[2]            # engine/: it holds phantom/ and phantom_bridge/ beside server/
SENSITIVITY = {"careful": "low", "balanced": "medium", "sensitive": "medium", "very_sensitive": "high"}     # Hermit's four levels onto Phantom's three (the client sets one control). Phantom's "low" reads quieter; "medium" and "high" read alike.


def _bridge():
    """phantom_bridge, or an AnalysisError that says the Phantom engine is not installed here (the engine images copy only engine/server)."""
    if not (ENGINE_DIR / "phantom" / "pipeline.py").exists() or not (ENGINE_DIR / "phantom_bridge" / "host.py").exists():
        raise AnalysisError("phantom_missing", "The Phantom engine is not installed on this computer.")
    if str(ENGINE_DIR) not in sys.path: sys.path.append(str(ENGINE_DIR))
    import phantom_bridge
    return phantom_bridge


def available() -> bool:
    """Whether this engine can run Phantom: switched on (HERMIT_PHANTOM=1) and the sealed copy and the bridge are installed. /api/options lists it, so Master only sends Phantom where it can run."""
    from . import config
    return config.phantom_enabled() and (ENGINE_DIR / "phantom" / "pipeline.py").exists() and (ENGINE_DIR / "phantom_bridge" / "host.py").exists()


def units_of(all_msgs: Sequence[Mapping], req: Mapping) -> tuple[list[dict], int]:
    """The messages Phantom reads, in Phantom's shape, and how many the hand-off screen set aside. The same scope, turns and hand-off screen as Hermit's `start`; a message set aside is never read by Phantom either.
    A speaker is only the run-local label (P1, P2 ...), never the name in the chat."""
    scoped, _notes = pipeline.scope(all_msgs, req["timeframe"], req["volume"])
    if not scoped: raise AnalysisError("nothing_in_scope", "No messages fall in that time frame. Choose a wider time frame and try again.")
    turns_in, _attached = pipeline._turns_of(scoped)
    held, settled = pipeline.held_beyond_the_cut(all_msgs, scoped)
    prepared = pipeline.prepare(turns_in, held=held, apart=pipeline._apart(all_msgs, scoped), settled=settled, screen_only=True)
    units, set_aside = [], 0
    for m in prepared:
        if m["hand"]: set_aside += 1; continue
        stamp = datetime.fromtimestamp(m["t"], timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if m.get("t") is not None else ""
        units.append({"text": m["text"], "source": "chat", "timestamp": stamp, "role": None, "external_id": f"M{m['i']}", "sender": m["label"]})
    return units, set_aside


def read(req: Mapping, all_msgs: Sequence[Mapping], caller, say: Callable[[str, int, int], None], pages: bool = True) -> dict:
    """One Phantom reading: result["phantom"]. Raises AnalysisError when Phantom cannot run at all."""
    bridge = _bridge()
    eng = req["engine"]; units, set_aside = units_of(all_msgs, req)
    if not units: raise AnalysisError("nothing_to_read", "Every message in scope was set aside, so Phantom has nothing to read.")
    word_rules = eng["key"] == "rules"
    call = None if word_rules else bridge.sync_call(caller, eng.get("model") or "")
    stopped = getattr(caller, "_cancelled", None)
    say("Reading with Phantom", 0, 1)
    templated = call is not None and hasattr(caller, "follow_schema")
    if templated: caller.follow_schema = True
    try:
        got = bridge.run_phantom(units, call, sensitivity=SENSITIVITY.get(str(req.get("sensitivity") or ""), "medium"), rules=word_rules, pages=pages, progress=lambda msg: say("Reading with Phantom", 0, 1),
                                 cancelled=(stopped.is_set if stopped is not None else None))
    except bridge.BridgeError as e:
        raise AnalysisError("phantom_failed", str(e)) from None
    finally:
        if templated: caller.follow_schema = False
    if got["status"] == "cancelled": raise AnalysisError("stopped", "The run was stopped.")
    say("Reading with Phantom", 1, 1)
    status = "failed" if got["status"] == "complete" and not got.get("metrics") else got["status"]      # no scores, so no result pages: say it could not read the chat, not "complete"
    return {"version": VERSION, "status": status, "message": got["message"], "read": len(units), "set_aside": set_aside, "reader": "word_rules" if word_rules else eng["key"],
            **{k: got.get(k) for k in ("metrics", "guidance", "vibe", "measures", "flags", "coverage", "pages")}}


def run(family: str, hermit_run: Callable[..., dict], all_msgs: Sequence[Mapping], req: Mapping, caller=None, progress=None, partial=None, meter=None) -> dict:
    say = progress or (lambda stage, done, total: None)
    if family == "phantom":
        shell = hermit_run(all_msgs, {**req, "engine": {"key": "rules", "model": None, "mode": None}}, None, progress, None, meter)         # word rules only: the counts Master reads, no AI reading
        out = dict(shell); out["family"] = "phantom"; out["phantom"] = read(req, all_msgs, caller, say)
        return out
    out = dict(hermit_run(all_msgs, req, caller, progress, partial, meter)); out["family"] = "both"
    try: out["phantom"] = read(req, all_msgs, caller, say)
    except AnalysisError as e:
        if e.code == "stopped": raise
        out["phantom"] = {"version": VERSION, "status": "failed", "message": e.message, "code": e.code}               # Hermit's result is worth keeping: it stays, and Phantom says why it is missing
    return out
