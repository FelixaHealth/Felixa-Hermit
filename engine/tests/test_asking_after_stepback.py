"""Asking on after a clear step back: its own named pattern, found locally (no model) when a clear step back is followed by one or more asks or invitations from the other side. The step back counts until the same
person takes it back with warm words. Strength, confidence, counter-evidence, the two-box diagram, the step types and the AI pass."""
import json
import pytest

from ptb_app import categories, pattern_detect as pd, patterns, pipeline
from ptb_app import patterns_ai as pai
from test_patterns_ai import prepared_for, window_of

KEY = "asking_after_stepback"


def msgs_of(rows):
    return [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows, 1)]


def found(rows):
    return [i for i in pd.detect(msgs_of(rows)) if i["key"] == KEY]


STEP = ("Alex Rowe", "I'm going to step back from this. I'm not open to meeting.")
HELLO = [("Sam Lee", "Hi, free for dinner on Friday?"), ("Alex Rowe", "I already have plans.")]


def test_one_ask_after_a_clear_step_back_is_a_possible_pattern():
    got = found(HELLO + [STEP, ("Sam Lee", "Can we at least talk tonight? I'll call at eight.")])
    assert len(got) == 1 and got[0]["confidence"] == "possible" and got[0]["repeats"] == 1 and got[0]["roles"] == {"asking": "Sam Lee", "answering": "Alex Rowe"} and got[0]["source"] == "rules"
    assert [s["step"] for s in got[0]["steps"]] == ["stepback", "ask_after"] and [s["n"] for s in got[0]["steps"]] == [3, 4] and got[0]["span"] == (3, 4)


def test_more_asks_make_it_stronger_and_surer():
    one = found(HELLO + [STEP, ("Sam Lee", "Can we talk tonight?")])[0]
    two = found(HELLO + [STEP, ("Sam Lee", "Can we talk tonight?"), ("Alex Rowe", "I would rather not."), ("Sam Lee", "Are you free this weekend?")])[0]
    four = found(HELLO + [STEP] + [x for i in range(4) for x in (("Sam Lee", f"Are you free on day {i}? Please?"), ("Alex Rowe", "I would rather not."))])[0]
    assert (one["confidence"], two["confidence"], four["confidence"]) == ("possible", "likely", "clear")
    assert one["strength"] < two["strength"] <= four["strength"] <= 5 and (one["repeats"], two["repeats"], four["repeats"]) == (1, 2, 4)
    assert four["loop"] and four["loop"]["repeats"] == 4 and four["loop"]["from_n"] == 3 and one["loop"] is None


def test_asking_again_after_a_second_step_back_is_stronger_still():
    plain = found(HELLO + [STEP, ("Sam Lee", "Can we talk tonight?"), ("Alex Rowe", "I would rather not."), ("Sam Lee", "Are you free this weekend?")])[0]
    again = found(HELLO + [STEP, ("Sam Lee", "Can we talk tonight?"), ("Alex Rowe", "I'm not interested, please stop asking."), ("Sam Lee", "Are you free this weekend?")])[0]
    assert again["strength"] > plain["strength"] and [s["step"] for s in again["steps"]] == ["stepback", "ask_after", "stepback_again", "ask_again"]


@pytest.mark.parametrize("ask", ["Can we talk tonight?", "Come over tonight?", "Would you like to have coffee on Sunday?", "Please call me.", "Answer me, please.", "How about a quick coffee instead?"])
def test_an_ask_or_an_invitation_counts(ask):
    assert len(found(HELLO + [STEP, ("Sam Lee", ask)])) == 1


@pytest.mark.parametrize("rows", [
    HELLO + [STEP],                                                                                                            # no ask after it
    HELLO + [STEP, ("Sam Lee", "Okay, I understand."), ("Alex Rowe", "Thank you.")],                                            # a reply is not an ask
    [("Sam Lee", "Can we talk tonight?"), ("Alex Rowe", "Not right now."), ("Sam Lee", "Okay.")],                              # "not right now" is not a clear step back
    [("Sam Lee", "Can we talk tonight?"), STEP],                                                                              # the ask came before the step back
    [("Sam Lee", "Hi"), ("Alex Rowe", "I'm going to step back from this, can we talk tonight?"), ("Sam Lee", "Sure.")]])      # a step back that is itself an ask is not one
def test_these_are_not_the_pattern(rows):
    assert found(rows) == []


def test_a_step_back_taken_back_with_warmth_is_counter_evidence_and_lowers_the_confidence():
    asks = [("Sam Lee", "Can we talk tonight?"), ("Alex Rowe", "I would rather not."), ("Sam Lee", "Are you free this weekend?")]
    plain = found(HELLO + [STEP] + asks)[0]
    taken = found(HELLO + [STEP] + asks + [("Alex Rowe", "I'm sorry I was so harsh last month. I would love to see you on Saturday.")])[0]
    assert plain["counter"] == [] and taken["confidence"] == "possible" and plain["confidence"] == "likely"                    # one step down
    assert [c["n"] for c in taken["counter"]] == [7] and taken["counter"][0]["who"] == "Alex Rowe" and "harsh" in taken["counter"][0]["excerpt"] and taken["repeats"] == 2


def test_asks_after_the_step_back_was_taken_back_are_not_counted_and_a_step_back_taken_back_first_is_nothing():
    rows = HELLO + [STEP, ("Sam Lee", "Can we talk tonight?"), ("Alex Rowe", "Yes, I've changed my mind. Let's try again, I would love to see you."), ("Sam Lee", "Great! Dinner Friday?"), ("Sam Lee", "Or Saturday?")]
    got = found(rows); assert len(got) == 1 and got[0]["repeats"] == 1 and got[0]["span"] == (3, 4) and [c["n"] for c in got[0]["counter"]] == [5]
    assert found(HELLO + [STEP, ("Alex Rowe", "Actually I'm sorry, I was too harsh. I would love to see you."), ("Sam Lee", "Can we talk tonight?")]) == []


def test_the_other_side_can_be_the_one_who_asks_on_and_a_group_works_too():
    rows = [("Alex Rowe", "Hi, are you free tonight?"), ("Sam Lee", "I'm not interested in that, sorry. I'm going to step back."), ("Alex Rowe", "Come over tonight?"), ("Jo Fox", "Hello all")]
    got = found(rows); assert len(got) == 1 and got[0]["roles"] == {"asking": "Alex Rowe", "answering": "Sam Lee"}


def test_wording_that_needs_human_attention_is_never_read_as_a_step_back():
    rows = HELLO + [("Alex Rowe", "I can't go on with this."), ("Sam Lee", "Can we talk tonight?")]
    req = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="very_sensitive", engine={"key": "rules"}, context={"key": "general", "areas": []})
    r = pipeline.run(msgs_of(rows), req)                                                                                      # the hand-off screen holds the message back before any detector sees it
    assert r["summary"]["messages_handoff"] == 1 and not any(p["key"] == KEY for p in r["patterns"]) and "I can't go on" not in json.dumps(r)


# ---- the card ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

CHAT = "\n".join(f"{w}: {t}" for w, t in HELLO + [STEP, ("Sam Lee", "Can we at least talk tonight? Please."), ("Alex Rowe", "I'm not interested, please stop asking."), ("Sam Lee", "Are you free this weekend?")]) + "\n"


def test_in_the_result_it_is_a_named_card_with_a_two_box_diagram_and_step_types():
    from ptb_app import parsing
    p = parsing.parse(CHAT.encode(), "c.txt"); rows = [{"n": i, "who": m["who"], "text": m["text"], "t": m["t"]} for i, m in enumerate(p.messages, 1)]
    req = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="very_sensitive", engine={"key": "rules"}, context={"key": "general", "areas": []})
    r = pipeline.run(rows, req)
    card = next(p for p in r["patterns"] if p["key"] == KEY)
    assert card["name"] == "Asking on after a clear step back" and card["role_labels"] == {"asking": "the one asking on", "answering": "the one who stepped back"} and card["uid"].startswith(KEY + "-")
    steps = card["mechanism"]["steps"]; assert [s["step"] for s in steps][:2] == ["stepback", "ask_after"] and [s["type"] for s in steps][:2] == ["limit", "ask"] and [s["label"] for s in steps][:2] == ["States a limit", "Asks anyway"]
    assert steps[0]["role"] == "answering" and steps[1]["role"] == "asking" and "stepping back" in steps[0]["what_happens"] and card["function"].startswith("It treats a clear no as if it had not been said")
    assert 1 <= len(card["mechanism"]["generic_steps"]) <= 6 and card["categories"] == [categories.ID_OF["pressure"], categories.ID_OF["influence"]] and card["source"] == "rules"
    assert len(card["alternatives"]) == 3 and "?" in " ".join(card["what_to_check"]) and r["big_picture"]["headline"]
    assert any(d["label"] == "Asking on after a clear step back" for d in r["big_picture"]["dynamics"]) or r["patterns"][0]["key"] != KEY
    json.dumps(r)


def test_the_library_entry_is_in_the_options_with_step_types(client):
    o = client.get("/api/options").json(); e = next(p for p in o["patterns"] if p["key"] == KEY)
    assert e["name"] == "Asking on after a clear step back" and [(s["key"], s["type"]) for s in e["steps"]] == [("stepback", "limit"), ("ask_after", "ask"), ("stepback_again", "limit"), ("ask_again", "ask")]
    assert KEY in patterns.KEYS and patterns.BY_KEY[KEY]["min_steps"] == 2


def test_the_ai_may_name_it_with_the_same_checks():
    prep = prepared_for([("Sam Lee", "Free for dinner?"), ("Alex Rowe", "I'm going to step back from this."), ("Sam Lee", "Can we talk tonight?"), ("Alex Rowe", "I would rather not."), ("Sam Lee", "Please?")])
    win = window_of(prep); good = {"patterns": [{"key": KEY, "steps": [{"n": 2, "step": "stepback"}, {"n": 3, "step": "ask_after"}, {"n": 4, "step": "stepback_again"}, {"n": 5, "step": "ask_again"}], "strength": 2}]}
    got = pai.validate(good, win, {"P1": "Sam", "P2": "Alex"}); assert len(got) == 1 and got[0]["roles_who"] == {"answering": "Alex Rowe", "asking": "Sam Lee"}
    inst = pai.to_instance(got[0], {m["i"]: m for m in prep}, ["Sam Lee", "Alex Rowe"]); assert inst["key"] == KEY and inst["source"] == "ai" and inst["span"] == (2, 5)
    assert KEY in pai.system_prompt() and "asking_after_stepback = asks that go on after a clear step back" in pai.system_prompt()


def test_an_apology_that_asks_for_nothing_is_not_asking_on():
    sorry = ("Sam Lee", "I was out of line yesterday. I am sorry.")
    assert found(HELLO + [STEP, sorry]) == []
    got = found(HELLO + [STEP, ("Sam Lee", "Can we talk tonight?"), sorry])
    assert got[0]["repeats"] == 1 and [s["n"] for s in got[0]["steps"]] == [3, 4]
    assert found(HELLO + [STEP, ("Sam Lee", "I'm sorry. Please talk to me.")])
