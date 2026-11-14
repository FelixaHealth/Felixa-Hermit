"""How well the Empathy pass agrees with three AI helpers, per model: the table the Empathy window shows ("agreement figures").

What was measured, and how (`tests/empathy_ai_eval.py`, logs in `tests/empathy_ai_sets/results/`): the AI reads made-up chats with the frozen prompt (`empathy_ai.PROMPT_SHA`); three other AI helpers had marked the same
messages with the codebook (version 1.1); a message counts as "marked" by the helpers when at least two of the three marked it. NO PERSON marked these chats, and the chats are made up: the figures say how the pass agrees
with those helpers, on that kind of chat, and nothing more. They are never an accuracy, and nothing here is a verdict.

Per model and per group (the five care tags together, the failures together, distress):
  found   of every 100 messages the helpers marked, how many the model marked
  right   of every 100 messages the model marked, how many the helpers marked too
and the same for each tag the helpers marked at least MIN_PER_TAG times (`of` is how many they marked). A figure that was not measured is None, and the code and the page say "not measured yet": the lead fills `MEASURED`
from the logs AFTER the measurement, and `tests/test_empathy_models.py` keeps it equal to them (and None where there is no log). `LABELERS` is how well the helpers agreed with each other on the same messages: of every 100
messages one helper marked, how many another helper marked too (the average over the six ordered pairs); it is worked out from the set itself and kept equal to it by the same test.
"""
from __future__ import annotations
from typing import Mapping

from . import config, empathy_read as R

MEASURED_ON = "2,800 made-up messages (2,293 in ordinary chats, 507 in chats written to contain failures), marked by three AI helpers"
GROUPS = ("care", "failure", "distress")
# The tags the helpers marked at least R.MIN_PER_TAG times in the set the models were measured on (tests/empathy_ai_sets/final.json: 10 tasks of ordinary made-up chats and 2 of chats written to contain failures), with how many messages they marked.
TAG_MARKS = {"recognition": 114, "perspective": 23, "validation": 63, "concern": 119, "support": 178, "distress": 258, "failure:dismiss": 53, "failure:mock": 42, "failure:minimize": 79, "failure:exploit": 34}
LABELERS: dict[str, int | None] = {"care": 96, "failure": 98, "distress": 94}
NOTE = ("This is agreement with three AI helpers on made-up chats. No person marked those chats. "
        "\"Found\": of every 100 messages the helpers marked, how many this model marked. \"Right\": of every 100 messages this model marked, how many the helpers marked too.")
NOT_MEASURED = "Not measured yet."


def _empty_figures() -> dict:
    return {"found": None, "right": None}


def _empty_entry() -> dict:
    return {"care": _empty_figures(), "failure": _empty_figures(), "distress": _empty_figures(), "tags": {t: {"found": None, "right": None, "of": n} for t, n in TAG_MARKS.items()}}


# The models measured for the Tracks, which are the models that read Empathy too (tracks_models.MEASURED): one entry each, every figure None until the lead has run the measurement.
MEASURED: dict[tuple[str, str], dict] = {
    ('claude_cli', 'sonnet'): {"care": {"found": 97, "right": 93}, "failure": {"found": 96, "right": 95}, "distress": {"found": 90, "right": 77}, "tags": {"recognition": {"found": 84, "right": 91, "of": 114}, "perspective": {"found": 91, "right": 45, "of": 23}, "validation": {"found": 79, "right": 85, "of": 63}, "concern": {"found": 85, "right": 86, "of": 119}, "support": {"found": 94, "right": 94, "of": 178}, "distress": {"found": 90, "right": 77, "of": 258}, "failure:dismiss": {"found": 92, "right": 75, "of": 53}, "failure:mock": {"found": 86, "right": 97, "of": 42}, "failure:minimize": {"found": 90, "right": 88, "of": 79}, "failure:exploit": {"found": 88, "right": 100, "of": 34}}},
    ('claude_cli', 'haiku'): {"care": {"found": 86, "right": 89}, "failure": {"found": 95, "right": 85}, "distress": {"found": 94, "right": 64}, "tags": {"recognition": {"found": 90, "right": 73, "of": 114}, "perspective": {"found": 35, "right": 38, "of": 23}, "validation": {"found": 71, "right": 75, "of": 63}, "concern": {"found": 69, "right": 85, "of": 119}, "support": {"found": 75, "right": 94, "of": 178}, "distress": {"found": 94, "right": 64, "of": 258}, "failure:dismiss": {"found": 94, "right": 68, "of": 53}, "failure:mock": {"found": 83, "right": 71, "of": 42}, "failure:minimize": {"found": 90, "right": 75, "of": 79}, "failure:exploit": {"found": 82, "right": 100, "of": 34}}},
    ('ollama', 'qwen2.5:32b'): {"care": {"found": 73, "right": 74}, "failure": {"found": 43, "right": 89}, "distress": {"found": 37, "right": 81}, "tags": {"recognition": {"found": 55, "right": 51, "of": 114}, "perspective": {"found": 39, "right": 25, "of": 23}, "validation": {"found": 30, "right": 48, "of": 63}, "concern": {"found": 50, "right": 61, "of": 119}, "support": {"found": 54, "right": 78, "of": 178}, "distress": {"found": 37, "right": 81, "of": 258}, "failure:dismiss": {"found": 15, "right": 89, "of": 53}, "failure:mock": {"found": 50, "right": 54, "of": 42}, "failure:minimize": {"found": 35, "right": 88, "of": 79}, "failure:exploit": {"found": 29, "right": 100, "of": 34}}},
}


def measured(entry: Mapping | None) -> bool:
    """Whether any figure of this entry was measured."""
    if not entry: return False
    figs = [entry.get(g) or {} for g in GROUPS] + list((entry.get("tags") or {}).values())
    return any(f.get("found") is not None or f.get("right") is not None for f in figs)


def _entry_out(engine_key: str, model: str, entry: Mapping) -> dict:
    return {"id": model, "label": config.model_label(engine_key, model), "care": dict(entry["care"]), "failure": dict(entry["failure"]) if entry.get("failure") else None,
            "distress": dict(entry["distress"]) if entry.get("distress") else None, "tags": {t: dict(v) for t, v in (entry.get("tags") or {}).items()}}


def agreement(engine_key: str, model: str | None) -> dict | None:
    """`reading["agreement"]`: {"measured_on", "this_model", "models", "helpers", "note"}. `this_model` is the figures of the model that read this run, or None when it was not measured (then the page says "not measured yet"); `models`
    lists the model that read the run first (when it is in the table), then the others of the same engine. The word rules read nothing: None."""
    if engine_key == "rules": return None
    rows = [(m, e) for (k, m), e in MEASURED.items() if k == engine_key]
    rows.sort(key=lambda r: r[0] != model)
    mine = next((e for m, e in rows if m == model), None)
    anything = any(measured(e) for _m, e in rows)
    return {"measured_on": MEASURED_ON if anything else None, "this_model": _entry_out(engine_key, model, mine) if (mine is not None and measured(mine)) else None,
            "models": [_entry_out(engine_key, m, e) for m, e in rows], "helpers": dict(LABELERS), "note": NOTE + ("" if anything else " " + NOT_MEASURED)}
