"""The AI reader for FEM (phase 3): a model on this computer's own Ollama reads the chat in windows and PROPOSES findings (a code, how strong, who it is aimed at, whether the author means it). It never gives a stage and never decides anything: felixa_fem's checker checks every
proposal against the message. It reuses the proposer of escalation_ai (the prompt, the windows, the strict check of the answer, masking of contact details and, when Incognito is on, names, through callers._outgoing). Only the machine's own Ollama is accepted.
 - a message the model gave no usable entry for is not read: left out, never counted as calm
 - a window that does not work has a reason and never stops the others; if no window works the reading says "not read" (fem_adapter.run)
 - nothing is stored or logged"""
from __future__ import annotations
from typing import Any, Mapping, Sequence

from . import callers, escalation_ai, tracks_ai


async def read(prepared: Sequence[Mapping], model: str, caller: Any = None, size: int = tracks_ai.WINDOW, engine: str = "ollama") -> dict:
    """`engine`: "ollama" (the default, this computer only) or "claude_cli" (the logged-in `claude` command, for testing on made-up chats only: the chat leaves this computer). {"model", "windows", "failed_windows", "reasons", "messages_total", "messages_read", "candidates": [...] (the shape felixa_fem takes, source "ai")}."""
    caller = caller or callers.OllamaCaller(num_predict=900)
    wins = tracks_ai.make_windows(prepared, size, tracks_ai.LEAD, tracks_ai.CHARS.get(engine, tracks_ai.CHARS["ollama"])); system = escalation_ai.system_prompt(); results = []; reasons = []
    for w in wins:
        got, reason, code, _stats = await escalation_ai.ask_window(prepared, w, caller, model, system)
        if got: results.append(got)
        else: reasons.append(reason or code or "failed")
    joined = escalation_ai.put_together(results)
    total = sum(1 for m in prepared if tracks_ai.readable(m))
    return {"model": model, "windows": len(wins), "failed_windows": len(reasons), "reasons": reasons, "messages_total": total, "messages_read": len(joined["read"]), "candidates": joined["candidates"]}
