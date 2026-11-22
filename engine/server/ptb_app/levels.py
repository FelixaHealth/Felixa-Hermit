"""The sensitivity meter: four levels that say how EARLY Felixa speaks up. Felixa is always careful; the meter only decides how much of what it found is shown.

A run is always made at the widest level (Level 4). Every flag, pattern and hint in the result carries `min_level` (1 to 4): the lowest level at which it is shown. The level the person chose only sets the
starting filter (the old lists `flags`, `patterns`, `hints`, `pattern_map` are that view); moving the meter on the results page re-filters the same items with no new run.

How `min_level` is worked out (the rules live here, in one place):
  flags     the engine's confidence: 0.80 and up is Level 1, 0.70 Level 2, 0.60 Level 3, 0.50 Level 4 (the same cuts the four sensitivities always had)
  patterns  confidence "clear" is Level 1, "likely" Level 2, "possible" Level 3 when its strength is 3 or more, else Level 4. A pattern that only an AI named is never shown before Level 3
            unless the word rules or a second look agree (see `ai_only_floor`)
  hints     strength 3 is Level 3, 2 is Level 3, 1 is Level 4 (a hint is weaker than a flag); a hint that a second look confirmed and that has strength 3 is Level 2
A check that could not confirm an item moves it later (one level for "weaker on a second look", straight to Level 4 for "not confirmed"), see `later`. Nothing here reads a message."""
from __future__ import annotations
from typing import Mapping, Sequence

KEYS = ("careful", "balanced", "sensitive", "very_sensitive")
DEFAULT_KEY = "balanced"
COUNT = 4
FLAG_CUTS = (0.80, 0.70, 0.60, 0.50)          # the engine's confidence a flag needs to be shown at Level 1, 2, 3, 4

HEADING = "Sensitivity Meter"
LEAD = "Felixa is always careful. Pick how much it shows."

# Two short lines for each level, in plain words. `adds` is the word for the tiny bar under the meter (what this level adds to the one before).
LEVELS: tuple[dict, ...] = (
    {"key": "careful", "level": 1, "label": "Careful", "shows": "Only clear patterns.", "use_when": "A mistake would cost a lot, like a report or a formal complaint.", "adds": "Clear",
     "note": "Felixa shows only clear patterns."},
    {"key": "balanced", "level": 2, "label": "Balanced", "shows": "Clear and likely patterns.", "use_when": "A normal check of a chat.", "adds": "Likely",
     "note": "Felixa shows clear and likely patterns."},
    {"key": "sensitive", "level": 3, "label": "Sensitive", "shows": "Also early signs.", "use_when": "Something feels off, but nothing is clear yet.", "adds": "Early signs",
     "note": "Felixa also shows early signs."},
    {"key": "very_sensitive", "level": 4, "label": "Very sensitive", "shows": "Also weak signs and guesses.", "use_when": "You want to explore everything and can ignore some false alarms.", "adds": "Weak signs",
     "note": "Felixa also shows weak signs and guesses. Some may be false alarms."},
)
BY_KEY = {l["key"]: l for l in LEVELS}
BY_LEVEL = {l["level"]: l for l in LEVELS}
PATTERNS_SHOWN = {"careful": "clear", "balanced": "likely", "sensitive": "possible", "very_sensitive": "possible"}       # the lowest pattern confidence each level can show ("possible" at Level 3 only with strength 3 or more)
SENSITIVITY = {l["key"]: FLAG_CUTS[l["level"] - 1] for l in LEVELS}                                                # key -> the lowest engine confidence a flag has when it is shown (kept for old code)
SENSITIVITY_LABEL = {l["key"]: l["label"] for l in LEVELS}
SENSITIVITY_TEXT = {l["key"]: f"{l['shows']} {l['use_when']}" for l in LEVELS}


def title(key: str) -> str:
    l = BY_KEY[key]; return f"Level {l['level']} {l['label']}"


def level_of(key: str) -> int:
    return BY_KEY[key]["level"] if key in BY_KEY else BY_KEY[DEFAULT_KEY]["level"]


def key_of(level: int) -> str:
    return BY_LEVEL[min(COUNT, max(1, int(level)))]["key"]


def options() -> list[dict]:
    """The four levels for GET /api/options `sensitivities`. Old fields stay (key, label, show_from, description, patterns_show); the new ones are level, title, shows, use_when, adds, default."""
    return [{"key": l["key"], "level": l["level"], "label": l["label"], "title": title(l["key"]), "shows": l["shows"], "use_when": l["use_when"], "adds": l["adds"], "show_from": FLAG_CUTS[l["level"] - 1],
             "description": SENSITIVITY_TEXT[l["key"]], "patterns_show": PATTERNS_SHOWN[l["key"]], "default": l["key"] == DEFAULT_KEY} for l in LEVELS]


def summary_of(key: str) -> dict:
    """What the result says about the chosen level (summary.sensitivity)."""
    l = BY_KEY[key]
    return {"key": key, "show_from": FLAG_CUTS[l["level"] - 1], "level": l["level"], "label": l["label"], "title": title(key), "shows": l["shows"], "use_when": l["use_when"]}


def note_for(key: str) -> str:
    """The one short line in the notes: 'Level 2 Balanced. Felixa shows clear and likely patterns.'"""
    return f"{title(key)}. {BY_KEY[key]['note']}"


# ---- min_level -------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def flag_min_level(confidence: float) -> int | None:
    """1 to 4 from the engine's confidence, or None when it is below the lowest cut (such a flag is never shown)."""
    for i, cut in enumerate(FLAG_CUTS, 1):
        if confidence >= cut: return i
    return None


_PATTERN = {"clear": 1, "likely": 2}


def pattern_min_level(confidence: str, strength: int, source: str = "rules", reads: int | None = None) -> int:
    """clear 1, likely 2, possible 3 (strength 3 or more) or 4. An AI-only pattern is never earlier than Level 3 unless both independent reads of In-depth named it (`reads` 2)."""
    lv = _PATTERN.get(confidence) or (3 if int(strength or 0) >= 3 else 4)
    return ai_only_floor(lv, source, reads)


def ai_only_floor(level: int, source: str, reads: int | None = None) -> int:
    """A pattern that only an AI named (source "ai") is an early sign at best: never before Level 3. The word rules (source "rules" or "both") or two independent reads that agree lift that."""
    return max(level, 3) if source == "ai" and reads != 2 else level


def hint_min_level(strength: int, confirmed: bool = False) -> int:
    """Strength 3 is Level 3 (Level 2 when a second look confirmed it), strength 2 is Level 3, strength 1 is Level 4."""
    s = int(strength or 1)
    if s >= 3: return 2 if confirmed else 3
    return 3 if s == 2 else 4


def later(level: int, verdict: str | None) -> int:
    """Where an item goes after a check: 'not_confirmed' is Level 4. 'weaker' (a plain explanation fits as well) is one level later and never before Level 3: a finding with a plain explanation next to it is
    not clear and not likely, it is at most an early sign. Anything else stays."""
    if verdict == "not_confirmed": return COUNT
    if verdict == "weaker": return min(COUNT, max(int(level) + 1, 3))
    return int(level)


# ---- views and counts -------------------------------------------------------------------------------------------------------------------------------------------------------------------

def view(items: Sequence[Mapping], level: int) -> list:
    """The items shown at `level`: every item whose min_level is that level or lower, in the order given."""
    return [x for x in items if int(x.get("min_level") or 1) <= level]


def counts(flags: Sequence[Mapping], patterns: Sequence[Mapping], hints: Sequence[Mapping]) -> list[dict]:
    """For each level: how many items show. `flags`, `patterns`, `hints` and `total` count what the page lists by default (a flag that fits the chosen setting and the questions, a pattern or hint that fits the
    questions); `other` counts the rest ("Other patterns found"); `all` is both."""
    out = []
    for l in LEVELS:
        n = l["level"]
        fl = [f for f in view(flags, n)]; pa = view(patterns, n); hi = view(hints, n)
        main_f = sum(1 for f in fl if f.get("in_context", True) and f.get("in_focus", True)); main_p = sum(1 for p in pa if p.get("in_focus", True)); main_h = sum(1 for h in hi if h.get("in_focus", True))
        total = main_f + main_p + main_h; allc = len(fl) + len(pa) + len(hi)
        out.append({"level": n, "key": l["key"], "label": l["label"], "title": title(l["key"]), "flags": main_f, "patterns": main_p, "hints": main_h, "total": total, "other": allc - total, "all": allc})
    return out


def counts_text(rows: Sequence[Mapping]) -> str:
    """'Level 1: 3 · Level 2: 7 · Level 3: 11 · Level 4: 16' (what is listed by default at each level)."""
    return " · ".join(f"Level {r['level']}: {r['total']}" for r in rows)
