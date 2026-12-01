"""The pattern library the rater chooses from: the same keys, names and definitions as the engine's library (a copy in pattern_library.json, see sync_patterns.py).
A pattern needs a T, an I and an E. A single message is a mark, not a pattern."""
from __future__ import annotations
import json, os

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pattern_library.json")
NONE = "none"
MAX_PICKS = 5

with open(PATH, encoding="utf-8") as _f:
    LIBRARY: list[dict] = json.load(_f)
KEYS = {p["key"] for p in LIBRARY}
TIEB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pattern_tieb.json")     # a copy of docs/pattern_tieb.json (a test keeps them equal)
with open(TIEB_PATH, encoding="utf-8") as _f:
    _TIEB = json.load(_f)
# Which of T, I, E and B a pattern rests on: True where the pattern has a step for that mark. Only these booleans leave the server, never the step codes.
MARKS = {k: {m: bool((_TIEB.get(k) or {}).get(m)) for m in ("T", "I", "E", "B")} for k in KEYS}
BY_KEY = {p["key"]: p for p in LIBRARY}


def clean(patterns):
    """'none' or a list of library keys (no repeats, at most 5). Returns the stored form: the string 'none' or a sorted list of keys."""
    if patterns == NONE or patterns == [NONE]:
        return NONE
    if not isinstance(patterns, list) or not 1 <= len(patterns) <= MAX_PICKS or any(not isinstance(k, str) or k not in KEYS for k in patterns):
        raise ValueError(f"choose none, or 1 to {MAX_PICKS} patterns from the list")
    return sorted(set(patterns))


def clean_suggestions(raw) -> list[dict]:
    """What a reader said about the pattern: [{reader, pattern, why}]. Unknown patterns are dropped; the why is cut to 160 characters."""
    out = []
    for s in (raw[:4] if isinstance(raw, list) else []):
        if not isinstance(s, dict) or s.get("pattern") not in KEYS:
            continue
        out.append({"reader": str(s.get("reader", ""))[:20], "pattern": s["pattern"], "why": " ".join(str(s.get("why", "")).split())[:160]})
    return out
