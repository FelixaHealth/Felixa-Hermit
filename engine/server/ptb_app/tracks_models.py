"""Which model reads the Tracks, and which one is suggested.

The owner (2026-11-03): "In terms of AI model, let me always choose and suggest best alternative." So the person may pick any model that the engine offers for the Tracks, and the app suggests one and says why, with what was
measured. Nothing is forced: the model chosen for the Tracks is `engine.tracks_model` of the request; left out, the suggestion reads them (the stronger model of the engine: config.TRACKS_MODEL, callers.tracks_model).

What was measured (README, "How accurate it is"; `tests/test_tracks_choice.py` keeps these numbers equal to the logs): the mean of the F1 of the five tracks on the 24 made-up chats of `tests/track_ai_sets/final2.json`, a mark
counted at confidence 2 or more, against the labels of three AI helpers. No person labelled the chats. Only these three were measured; every other model is said to be unmeasured, and is never ranked above one that was.
"""
from __future__ import annotations
import math
from typing import Sequence

from . import callers, config, estimate

MEASURED: dict[tuple[str, str], float] = {("claude_cli", "sonnet"): 0.80, ("claude_cli", "haiku"): 0.76, ("ollama", "qwen2.5:32b"): 0.57}
# The same test, the mean over the five tracks of the share of the marks that were right and of the wording that was found, in whole percent (right, finds). The words of `why` quote these two.
MEASURED_RATES: dict[tuple[str, str], tuple[int, int]] = {("claude_cli", "sonnet"): (84, 78), ("claude_cli", "haiku"): (77, 77), ("ollama", "qwen2.5:32b"): (61, 54)}
MEASURED_ON = "24 made-up chats, labelled by three AI helpers"
PRICE_MESSAGES = 1000                 # the price shown is for this many messages and five tracks


def listed(engine_key: str, installed: Sequence[dict] | None = None) -> list[tuple[str, str]]:
    """(id, label) of the models the person may pick for the Tracks on this engine: the ones the engine lists (the local engine: the ones that are installed). Empty for the word rules."""
    if engine_key == "claude_cli": return list(config.CLAUDE_CLI_MODELS)
    if engine_key == "anthropic": return list(config.ANTHROPIC_MODELS)
    if engine_key == "openai": return list(config.OPENAI_MODELS)
    if engine_key == "ollama": return [(str(m["id"]), str(m.get("label") or m["id"])) for m in (installed or []) if isinstance(m, dict) and m.get("id") and "embed" not in str(m["id"]).lower()]          # (an embedding model cannot read a chat)
    return []


def allowed(engine_key: str, model: str, installed: Sequence[dict] | None = None) -> bool:
    """Whether `model` may read the Tracks on this engine. The Anthropic route also takes a model id that was typed (it does the same for the model of the run)."""
    if engine_key == "anthropic": return bool(model)
    return model in [i for i, _ in listed(engine_key, installed)]


def suggested(engine_key: str, installed: Sequence[dict] | None = None) -> str | None:
    """The model the app suggests for the Tracks on this engine: the strongest one it measured or knows to be stronger (callers.tracks_model with no model chosen)."""
    if engine_key == "rules": return None
    top = callers.tracks_model(engine_key, None, list(installed or []))
    if top and (engine_key != "ollama" or top in [i for i, _ in listed(engine_key, installed)]): return top
    if engine_key == "ollama":                                              # no qwen2.5 model is installed (the family that was measured): the biggest model installed, never just the first one
        size = {str(m.get("id")): float(m.get("size_gb") or 0) for m in (installed or []) if isinstance(m, dict)}
        have = [i for i, _ in listed(engine_key, installed)]
        return max(have, key=lambda i: size.get(i, 0.0)) if have else None
    return (listed(engine_key, installed) or [(None, "")])[0][0]


def _usd(engine_key: str, model: str) -> float | None:
    """About what the Tracks pass costs on this model for PRICE_MESSAGES messages and five tracks (0.0 for the local engine, None when the price is not known)."""
    if engine_key == "ollama": return 0.0
    price = estimate.PRICE_PER_MTOK.get((engine_key, estimate.known_model(engine_key, model)))
    if not price: return None
    chars = estimate.track_chars(PRICE_MESSAGES, engine_key, 5)
    tin = chars / estimate.CHARS_PER_TOKEN; tout = tin * estimate.TRACK_OUTPUT_SHARE * estimate.OPENAI_REASONING_EXTRA
    return round((tin * price[0] + tout * price[1]) / 1e6, 3)


def _why(engine_key: str, model: str, top: bool) -> str:
    """One plain sentence or two about this model in this list (at most about 25 words each). The numbers are the measured ones: "right in N of every 100 marks, finds M of every 100"."""
    rates = MEASURED_RATES.get((engine_key, model)); said = f"In the test it was right in {rates[0]} of every 100 marks and found {rates[1]} of every 100." if rates else "Felixa has not measured it."
    if engine_key == "ollama":
        stay = " It stays on this computer and is free."
        return (("Suggested: the strongest model installed. " if model.startswith("qwen2.5:") else "Suggested: the biggest model installed. ") if top else "") + said + (" It is slower than Claude." if rates else "") + stay
    if top: return ("Suggested. " + said) if rates else "Suggested: the strongest model of this engine. Felixa has not measured it here."
    return ("Cheaper and faster. " if engine_key == "claude_cli" and rates else "") + said


def options(engine_key: str, installed: Sequence[dict] | None = None) -> list[dict]:
    """The models the person may pick for the Tracks on this engine, the suggested one first: {id, label, suggested, measured, why, seconds_per_call, usd_per_1000_messages}. `measured` is the mean F1 of the five tracks (MEASURED)
    or None. `why` is a plain sentence about this model in this list. A model that was not measured never comes before one that was, except the suggestion."""
    pairs = listed(engine_key, installed)
    if not pairs: return []
    top = suggested(engine_key, installed)
    out = []
    for i, label in pairs:
        got = MEASURED.get((engine_key, i))
        out.append({"id": i, "label": label, "suggested": i == top, "measured": got, "why": _why(engine_key, i, i == top), "seconds_per_call": estimate.track_call_seconds(engine_key, None, i), "usd_per_1000_messages": _usd(engine_key, i)})
    size = {str(m.get("id")): float(m.get("size_gb") or 0) for m in (installed or []) if isinstance(m, dict)}                  # the local engine: models that were not measured go from the biggest to the smallest
    out.sort(key=lambda o: (not o["suggested"], -(o["measured"] if o["measured"] is not None else -1.0), -size.get(o["id"], 0.0), o["label"]))
    return out
