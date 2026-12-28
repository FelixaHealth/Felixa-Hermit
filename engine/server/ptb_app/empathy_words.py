"""A short, gentle explanation of the Empathy reading, written by the AI that read the chat.

The model is given amounts in words only (none, one, a few ...): no name, no text of a message and no number. What it writes is kept only if it stays short, carries no digit and uses no word that labels or blames a
person; otherwise the reading simply has no explanation."""
from __future__ import annotations
import re
from typing import Mapping

from . import callers

SCHEMA = {"type": "object", "properties": {"meaning": {"type": "string"}, "impact": {"type": "string"}}, "required": ["meaning", "impact"]}
SYSTEM = ("You explain the result of an empathy reading of a group chat to the person who looks after the group. Write two parts in plain, everyday English that anyone understands. "
          "\"meaning\": what the results mean: how much care was shown, and whether anything hurtful happened. "
          "\"impact\": how this may affect the way people talk with each other and the atmosphere of the group; say it as a possibility, with \"may\" or \"can\", never as a certainty. "
          "Each part is 1 or 2 short sentences, under 35 words. Be gentle and fair: speak about messages and moments, never about people; no blame, no labels, no diagnosis, no talk of punishing anyone. "
          "Use only the facts given and add nothing to them. Do not write numbers. When something hurtful was found, say it softly, and say what went well if there is anything. "
          "Reply as JSON: {\"meaning\": \"...\", \"impact\": \"...\"}")
GUARD = 90.0
MAX_CHARS = 300
_NOT_SAID = re.compile(r"\b(victim|bully|bullies|bullying|abus\w*|toxic|diagnos\w*|disorder|narciss\w*|aggressor|perpetrator|punish\w*|ban(ned)?)\b|\d", re.I)
_CARE = (("recognition", "naming how someone feels"), ("perspective", "seeing the other side"), ("validation", "saying a feeling makes sense"), ("concern", "showing concern"), ("support", "offering support"))
_BAD = (("dismiss", "dismissing"), ("mock", "mocking"), ("minimize", "playing it down"), ("exploit", "using it against someone"))
_OUT = (("care", "answered with care"), ("failure", "brushed off"), ("none", "left without a reply"), ("unclear", "too early to tell"))


def amount(n) -> str:
    n = int(n or 0)
    return "none" if n <= 0 else "one" if n == 1 else "a few" if n < 5 else "several" if n < 10 else "many"


def _where(series: list, key: str) -> str:
    """The third of the chat that holds most of `key`, in words; "" when there is nothing or no third stands out."""
    parts = [0, 0, 0]
    for i, s in enumerate(series): parts[i * 3 // len(series)] += int(s.get(key) or 0)
    top = max(parts)
    return "" if not top or parts.count(top) > 1 else ("near the start", "in the middle", "near the end")[parts.index(top)]


def facts(reading: Mapping) -> str:
    read, care = int(reading.get("read") or 0), int(reading.get("care_messages") or 0)
    share = "none" if not care else "a small part" if care * 100 < read * 15 else "a fair part" if care * 100 < read * 40 else "a large part"
    ind, dis, bad, series = reading.get("indicators") or {}, reading.get("distress") or {}, reading.get("failures") or {}, list(reading.get("series") or [])
    out = [f"Messages that show care: {share} of the chat."]
    out += [f"- {words}: {amount((ind.get(k) or {}).get('count'))}" for k, words in _CARE]
    out.append(f"Moments when someone was struggling: {amount(dis.get('moments'))}.")
    out += [f"- {words}: {amount(dis.get(k))}" for k, words in _OUT if dis.get(k)]
    out.append(f"Brush-offs: {amount(bad.get('count'))}.")
    out += [f"- {words}: {amount(((bad.get('kinds') or {}).get(k) or {}).get('count'))}" for k, words in _BAD if ((bad.get("kinds") or {}).get(k) or {}).get("count")]
    for key, name in (("care", "care"), ("failures", "brush-offs")):
        at = _where(series, key) if series else ""
        if at: out.append(f"Most of the {name} came {at}.")
    return "\n".join(out)


_MAYBE = re.compile(r"\b(may|might|can|could)\b", re.I)


def clean(value) -> dict | None:
    """{"meaning", "impact"} when both parts are fit to show and the impact is said as a possibility; else None."""
    if not isinstance(value, dict): return None
    out = {k: " ".join(str(value.get(k) or "").split()) for k in ("meaning", "impact")}
    fit = all(t and len(t) <= MAX_CHARS and not _NOT_SAID.search(t) for t in out.values())
    return out if fit and _MAYBE.search(out["impact"]) else None


async def write(caller, model: str, reading: Mapping) -> dict | None:
    """The explanation of one reading, or None (the call did not work, or what came back is not fit to show). Never raises, except cancellation."""
    if not reading or not reading.get("read"): return None
    user = facts(reading)
    for _ in range(2):                                                              # a second try when the first answer is not fit to show
        a = await callers.ask_json(caller, model, SYSTEM, user, SCHEMA, GUARD)
        if not a.ok: return None
        words = clean(a.value)
        if words: return words
    return None
