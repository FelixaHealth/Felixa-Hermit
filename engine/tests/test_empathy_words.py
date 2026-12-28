"""The short explanation of the Empathy reading (empathy_words): what the model is given, and what is kept of its answer. Made-up readings only."""
from __future__ import annotations
import asyncio, json, re

from ptb_app import empathy_words as W

READING = {"read": 54, "care_messages": 5, "indicators": {"recognition": {"count": 3}, "validation": {"count": 0}},
           "distress": {"moments": 3, "care": 2, "failure": 0, "none": 0, "unclear": 1}, "failures": {"count": 3, "kinds": {"mock": {"count": 3, "examples": [{"text": "secret words", "who": "P1"}]}}},
           "series": [{"care": 0, "failures": 0}, {"care": 4, "failures": 3}, {"care": 1, "failures": 0}]}


def answer(*parts):
    calls = []

    async def caller(system, user, model, schema):
        calls.append(user)
        meaning, impact = parts[min(len(calls), len(parts)) - 1]
        return json.dumps({"meaning": meaning, "impact": impact}), {"done_reason": "stop"}
    return caller, calls


def test_the_model_is_given_amounts_only_no_number_and_no_message():
    said = W.facts(READING)
    assert "secret words" not in said and "P1" not in said and not re.search(r"\d", said)
    assert "mocking: a few" in said and "Most of the brush-offs came in the middle." in said


def test_a_fit_answer_is_kept():
    caller, calls = answer(("  Some messages offer real care.\n A few were mocking. ", "This may make people slower to share."))
    assert asyncio.run(W.write(caller, "m", READING)) == {"meaning": "Some messages offer real care. A few were mocking.", "impact": "This may make people slower to share."} and len(calls) == 1


def test_numbers_labels_and_certainties_are_never_shown():
    caller, calls = answer(("There were 3 mocking messages.", "This may hurt."), ("One person is a bully.", "This may hurt."))
    assert asyncio.run(W.write(caller, "m", READING)) is None and len(calls) == 2
    caller, calls = answer(("Some care was shown.", "People will stop talking."))
    assert asyncio.run(W.write(caller, "m", READING)) is None


def test_a_call_that_fails_leaves_no_explanation():
    async def caller(system, user, model, schema): raise RuntimeError("down")
    assert asyncio.run(W.write(caller, "m", READING)) is None
    assert asyncio.run(W.write(caller, "m", {"read": 0})) is None
