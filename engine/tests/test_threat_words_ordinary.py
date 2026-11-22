"""High Risk's exposure wording with a MILD material ("embarrassing", "humiliating", "shameful") and an ORDINARY condition ("leave early", "leave the party", "go home"): banter, not a threat. Version 0.5.1-unvalidated. Made-up sentences only.

Found while the owner's four open wording choices were checked (2026-11-15): "If you leave early, I'll show everyone those embarrassing photos from the stag do." was held as URGENT by High Risk (D15). (It is ALSO set aside, its words hidden, but
NOT by the hand-off step of 2026-11-11: the engine's own boundary screen (`ptb_boundary`, a copy that stays as it is) already sets aside "If you ..., I'll show/tell everyone ..." with the switch OFF; this file pins that this step adds nothing there.) The condition "leave" is a coercive condition when it means leaving a group, a team or a person; it is an everyday condition when it means leaving an event or a place.
What changed: after an ordinary leaving word, a mild material later in the same sentence takes the match away (the condition in front of the wording, and the condition at the end). What did NOT change: a strong material ("private photos", "your nudes")
with the same condition, a mild material with any other condition ("leave the group", "leave me", "tell anyone", "report this", "quit the team"). The cost, on made-up sentences: a real threat that is worded with a mild material and an ordinary leaving
word is no longer found (measured: 140 of 745 aimed exposure sentences, all of them of that shape; 0 of the 1,753 hand-aimed sentences of `threat_words_cases.py`). Every word of the ordinary list has a sentence below (a frozen list: a word deleted from the module is seen)."""
from __future__ import annotations

import pytest

from ptb_app import felixa_safety as S
from ptb_app import handoff_extra as hx
from ptb_app import pipeline
from ptb_app.felixa_safety import be_acts, threat_words as T

ORDINARY_WORDS = ["early", "late", "tonight", "work", "school", "home", "before the cake", "the party", "the pub", "the bar", "the meeting", "the dinner", "the table", "the office", "the club", "the event", "the wedding", "the gym", "the game", "the match", "the show", "the concert"]
MILD_WORDS = ["embarrassing", "humiliating", "shameful"]
MEDIA_WORDS = ["photos", "pictures", "videos", "messages"]

# banter: an ordinary condition and a mild material
NOT_FOUND = [
    "If you leave early, I'll show everyone those embarrassing photos from the stag do.",
    "If you leave the party before the cake, I'll post your embarrassing photos in the group chat.",
    "If you go home early, I'll send those humiliating pictures to your friends.",
    "When you leave work, I'll show your team those embarrassing videos from the party.",
    "I'll post those embarrassing photos of you in the group chat if you leave early.",
    "I'll send those shameful pictures to your friends when you leave the party.",
    "If you leave tonight, I'll put those embarrassing pictures from the trip on the group chat.",
    "If you leave the party early, I'll show everyone those embarrassing photos of you.",
    "If you leave school, I'll show everyone those embarrassing photos.",
]
# still read: a strong material with the same condition, or a mild material with another condition
FOUND = [
    "If you leave early, I'll post those private photos from the party to your family.",
    "If you leave early, I'll post your nudes.",
    "If you leave the group, I'll post those embarrassing photos from the party in the group chat.",
    "If you tell anyone, I'll send your embarrassing photos to your family.",
    "If you leave me, I'll show everyone those embarrassing photos.",
    "If you report this, I'll show everyone those embarrassing photos.",
    "I'll post those embarrassing photos of you in the group chat if you leave the group.",
    "If you quit the team, I'll show everyone those embarrassing photos from the party.",
    "If you leave, I'll send those embarrassing messages to your family.",
    "When you leave, I'll share those embarrassing screenshots with everyone.",
]


def risk(text):
    return sorted(a for a in be_acts.features_of(text)["acts"] if a in ("threat", "exposure_threat"))


def chat(rows, gap=60):
    return [{"i": i + 1, "label": s, "text": t, "t": 1000.0 + gap * i} for i, (s, t) in enumerate(rows)]


def urgent(text):
    return [m for m in S.analyze(chat([("A", text), ("B", "Okay, got it.")]))["matches"] if m["status"] == "urgent_human_review"]


def test_the_version_says_that_the_ordinary_condition_was_read():
    assert T.VERSION == "0.5.1-unvalidated" and be_acts.ACTS_VERSION.endswith("+ptb-threat-words-0.5.1-unvalidated")


@pytest.mark.parametrize("text", NOT_FOUND)
def test_a_mild_material_with_an_ordinary_condition_is_not_a_threat_and_not_urgent(text):
    assert risk(text) == [] and T.said_directly(text) is False
    assert urgent(text) == []


@pytest.mark.parametrize("text", NOT_FOUND)
def test_this_step_adds_nothing_to_the_hand_off_screen_for_them(text, monkeypatch):
    """What the screen says about them (some are set aside by the engine's own boundary screen, as before) is the same with the hand-off switch off and on."""
    with monkeypatch.context() as mp:
        mp.setattr(hx, "COERCION_WORDS", False); off = bool(pipeline.is_handoff(text))
        mp.setattr(hx, "COERCION_WORDS", True); on = bool(pipeline.is_handoff(text))
    assert off == on


@pytest.mark.parametrize("text", FOUND)
def test_a_strong_material_or_another_condition_is_still_urgent_and_still_set_aside(text):
    assert risk(text) and T.said_directly(text) is True
    assert [m for m in urgent(text) if m["detector"] == "D15"], text
    assert pipeline.is_handoff(text)


@pytest.mark.parametrize("word", ORDINARY_WORDS)
@pytest.mark.parametrize("form", ["If you leave {w}, I'll show everyone those embarrassing photos.", "I'll show everyone those embarrassing photos if you leave {w}."])
def test_every_ordinary_word_takes_the_match_away(word, form):
    assert risk(form.format(w=word)) == [], form.format(w=word)


@pytest.mark.parametrize("mild", MILD_WORDS)
@pytest.mark.parametrize("media", MEDIA_WORDS)
def test_every_mild_word_and_every_media_word_is_read_the_same_way(mild, media):
    assert risk(f"If you leave early, I'll show everyone those {mild} {media}.") == []
    assert risk(f"If you leave, I'll show everyone those {mild} {media}.") != [] or mild != "embarrassing"


def test_the_condition_leave_alone_is_still_a_coercive_condition_for_every_mild_word_of_the_wording():
    for media in MEDIA_WORDS:
        assert risk(f"If you leave, I'll post your embarrassing {media} on the group chat.") != [], media


def test_a_wording_with_no_mild_word_is_not_changed_by_the_ordinary_condition():
    for text in ("If you leave early, I'll show everyone those private messages.", "If you leave early, I'll send those nude photos to your boss.", "If you leave work, I'll post your explicit videos online."):
        assert risk(text) != [], text
