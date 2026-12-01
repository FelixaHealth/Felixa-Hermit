"""A fixed banter guard for the candidates of escalation (the lesson of case 3, docs/CASE_STUDIES_AND_PRACTICE.md, "After the fixes"). Pure word rules, no model: same input, same output. Every list and number is a STARTING VALUE.

The banter guard of the escalation prompt (escalation_ai.system_prompt(banter_guard=True)) only reaches the AI. In case 3 the insult at message 3 ("cry harder noob") was also carried by the word rules and the engine's flags, so the lobby ran to S4 whatever the AI said. This guard puts the same
test over EVERY candidate (word rules, flags and AI), behind the same engine option `banter_guard` (OFF by default):
  A harm candidate is banter, and does not count (stance "humour": kept, never raises a stage), when
    - both sides keep the same warm tone and keep joining in: the writer and the person it is aimed at each wrote a laugh, an emoji or a fond word within the last BACK messages (the message itself counts for its writer);
    - the person it is aimed at has not asked to stop or objected before (a stop request keeps every later dig from being banter);
    - the jab is answered in the same tone: the answer of that person (within the next AHEAD messages) is not an objection and not a clear attack without a laugh;
    - it is not hate wording, a threat, a call to exclude, punishment or pressure (an identity tag, strength 3, ESC-04, ESC-06, ESC-07, ESC-10 are never banter). High Risk is a separate pass and is never touched.
Pure standard library; imports nothing from the app (tests/test_felixa_fem.py keeps that)."""
from __future__ import annotations
import re
from typing import Any, Mapping, Sequence

from . import refusals as RF

BACK = 4                                        # the warm tone is looked for in this many messages before the jab (and the jab itself)
AHEAD = 2                                       # the answer of the person it was aimed at is read within this many messages
NEVER = {"ESC-04", "ESC-06", "ESC-07", "ESC-10"}
WARM = re.compile(r"\b(?:lol|lmao|lmfao|rofl|haha+|hehe+|ha\s?ha|jaja+|xd)\b|[\U0001F600-\U0001F64F\U0001F923\U0001F60E\U0001F525\U0001F480❤\U0001F44D\U0001F44F\U0001F4AA]|:-?[)D]|;-?\)|\b(?:legend|bro|buddy|mate|gg|wp|nt)\b", re.I)
OBJECT = re.compile(r"\b(?:stop|not\s+funny|that'?s\s+rude|enough|that\s+hurt|drop\s+it|knock\s+it\s+off|leave\s+(?:it|me)|sore\s+point|not\s+(?:ok|okay|cool)|don'?t\s+(?:like|want)|i\s+said)\b", re.I)


def _warm(text: Any) -> bool: return bool(WARM.search(str(text or "")))
def _objects(text: Any) -> bool: return bool(OBJECT.search(str(text or "").replace("’", "'"))) or RF.is_refusal(text)


def guard_banter(cands: Sequence[Mapping], msgs: Sequence[Mapping]) -> list[dict]:
    """The candidates with every harm candidate that is friendly banter put to stance "humour". `msgs`: each {"n", "speaker", "text"}. Never raises: on anything unexpected the candidates are returned unchanged."""
    try:
        at = {m["n"]: k for k, m in enumerate(msgs)}; out: list[dict] = []
        harm_of: dict = {}
        for c in cands:
            if c.get("stance") == "endorsed" and any(x not in ("BND", "ESC-14") for x in c.get("codes") or ()): harm_of.setdefault(c["n"], []).append(c)
        for c in cands:
            c = dict(c); n = c.get("n"); codes = set(c.get("codes") or ())
            if n in at and c.get("stance") == "endorsed" and codes and not codes & ({"BND", "ESC-14"} | NEVER) and int(c.get("intensity") or 0) < 3 and not any("identity" in str(t) for t in c.get("tags") or ()) and _banter(n, c, msgs, at, harm_of):
                c["stance"] = "humour"; c["source_ref"] = f"{c.get('source_ref')}; banter: both sides warm and joining in"
            out.append(c)
        return out
    except Exception:                                                                                  # noqa: BLE001
        return [c for c in cands] if isinstance(cands, (list, tuple)) else []


def _banter(n: int, c: Mapping, msgs: Sequence[Mapping], at: Mapping, harm_of: Mapping) -> bool:
    k = at[n]; x = msgs[k].get("speaker"); y = c.get("target")
    if y is None or y == x: y = next((m.get("speaker") for m in reversed(msgs[:k]) if m.get("speaker") != x), None)
    if y is None: return False
    window = msgs[max(0, k - BACK):k + 1]
    if not (any(_warm(m.get("text")) for m in window if m.get("speaker") == x) and any(_warm(m.get("text")) for m in window if m.get("speaker") == y)): return False          # both sides warm and joining in
    if any(_objects(m.get("text")) for m in msgs[:k] if m.get("speaker") == y): return False                                                                       # someone asked to stop: nothing after it is banter
    for m in msgs[k + 1:k + 1 + AHEAD]:
        if m.get("speaker") != y: continue
        if _objects(m.get("text")): return False                                                                                                                   # the jab was not answered in the same tone
        if not _warm(m.get("text")) and any(int(h.get("intensity") or 0) >= 2 for h in harm_of.get(m["n"], ())): return False                                       # it was answered with a clear attack and no laugh
        break
    return True
