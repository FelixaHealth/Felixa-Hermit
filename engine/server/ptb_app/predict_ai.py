"""Predictive analytics: the AI's reasons for a forecast. The numbers come from a fixed, tested model in the page (web/js/predict_model.js); the AI never sets or changes them. It reads the last messages and
names what is likely to matter next, each reason tied to message numbers. Code keeps only reasons whose card is known, whose message numbers were really shown, and that carry no percentage or promise.
Every prompt goes through callers._outgoing like every other pass (contact details hidden). Nothing is stored or logged."""
from __future__ import annotations
import re
from typing import Mapping, Sequence

from . import callers, hints, safety_ai

CARDS = ("escalation", "conflict", "empathy", "healthy")
LAST = 40                                    # the messages shown to the AI: the most recent ones
MAX_WORDS, MAX_PER_CARD, MAX_TOTAL = 24, 3, 8
SCHEMA = {"type": "object", "properties": {"reasons": {"type": "array", "items": {"type": "object", "properties": {"card": {"type": "string", "enum": list(CARDS)}, "text": {"type": "string"}, "messages": {"type": "array", "items": {"type": "integer"}}}, "required": ["card", "text", "messages"]}}}, "required": ["reasons"]}
_BAD = re.compile(r"\d\s*%|percent|\bwill (?:definitely|certainly)|\bguarantee|\bsafe\b|\bnothing to worry", re.I)


def system_prompt() -> str:
    return ("You help read a chat. You are given the last messages, each as [number] speaker: text, and a forecast for the next messages that you must not change or restate. "
            "Name what in these messages is most likely to matter next for four things: escalation, conflict, empathy, healthy (calm, respectful talk). "
            "Give at most 3 short reasons for each, each with a text of at most 24 words and the numbers of the messages it is about (only numbers you were shown). "
            "Describe messages and wording, never people, and never give a percentage, a promise, advice or a verdict. If there is nothing to say for a thing, say nothing for it. "
            "If the messages show no hostile wording, no tension and no pressure, give no reasons for escalation or conflict: a calm chat has nothing to explain, and a low forecast is not a reason to find one. "
            'Answer with JSON only: {"reasons":[{"card":"escalation","text":"...","messages":[12,14]}]}.')


def user_prompt(lines: Sequence[tuple[int, str, str]], forecast: Mapping) -> str:
    fc = "; ".join(f"{k}: {v.get('label')}" for k, v in forecast.items() if isinstance(v, Mapping) and v.get("label"))
    return f"Forecast (do not change): {fc or 'none'}\n\nMessages:\n" + "\n".join(f"[{n}] {who}: {t}" for n, who, t in lines)


def lines_of(prepared: Sequence[Mapping], last: int = LAST) -> list[tuple[int, str, str]]:
    out = [(m["i"], m["label"], safety_ai._text(m) or "[message withheld]") for m in prepared]
    return out[-last:]


def verify(items, shown: Sequence[int]) -> list[dict]:
    ok, per, seen = [], {c: 0 for c in CARDS}, set(shown)
    for r in items if isinstance(items, list) else []:
        if not isinstance(r, Mapping) or r.get("card") not in CARDS: continue
        text = " ".join(str(r.get("text") or "").split()); ns = [n for n in (r.get("messages") or []) if isinstance(n, int) and not isinstance(n, bool) and n in seen]
        if not text or not ns or _BAD.search(text) or len(text.split()) > MAX_WORDS or per[r["card"]] >= MAX_PER_CARD: continue
        per[r["card"]] += 1; ok.append({"card": r["card"], "text": text.rstrip(".") + ".", "messages": sorted(set(ns))[:3]})
        if len(ok) >= MAX_TOTAL: break
    return ok


async def reasons(prepared: Sequence[Mapping], caller, model: str, forecast: Mapping) -> list[dict]:
    lines = lines_of(prepared)
    if not lines: return []
    a = await callers.ask_json(caller, model, system_prompt(), user_prompt(lines, forecast), SCHEMA, hints.CALL_GUARD)
    if a.value is None: raise callers.LlmError(a.code or "claude_cli_answer")
    v = a.value
    return verify(v.get("reasons") if isinstance(v, Mapping) else None, [n for n, _, _ in lines])
