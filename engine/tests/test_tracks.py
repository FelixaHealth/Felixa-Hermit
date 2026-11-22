"""Tracks (Conflict, Escalation, Empathy, Moral disengagement, Passive aggressive): the word-rule reader, the engine flags that count with it, the direction along the chat, the request, the wording of what it says,
and two small made-up labelled sets (tests/track_sets.py).

The sets are written by one author. They say how the word rules do on those lines. They do not say how the rules do on real chats, and no percentage here is a promise: DEV is what the rules were tuned on (so it is the
kind side), FINAL is what they were not tuned on, and it shows how far apart the two are (see README, "Tracks")."""
from __future__ import annotations
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import track_eval  # noqa: E402
import track_sets  # noqa: E402
from ptb_app import hints, levels, tracks as T  # noqa: E402


def _marks(line: str) -> set[str]:
    return {k for k, v in T.read_message(line).items() if v}


def test_every_track_has_a_name_an_about_and_a_colour():
    assert T.KEYS == ("conflict", "escalation", "empathy", "moral", "passive")
    for o in T.options():
        assert o["name"] and o["about"] and 1 <= o["colour"] <= 7
    assert [o["name"] for o in T.options()] == ["Conflict", "Escalation", "Empathy", "Moral disengagement", "Passive aggressive"]
    assert len({o["colour"] for o in T.options()}) == 5


# ---- what the word rules do on the two made-up sets ------------------------------------------------------------------------------------------------------------------------------------

DEV_FLOOR = {"conflict": (0.9, 0.75), "escalation": (0.9, 0.8), "empathy": (0.9, 0.9), "moral": (0.9, 0.9), "passive": (0.85, 0.9)}          # (precision, recall) on DEV: the rules must keep what they were tuned to
# What was measured on FINAL when it was first used (lines the rules were not changed for): precision, recall. A guard against getting worse, and the honest number: the rules find about a fifth of the wording they were not tuned on.
FINAL_MEASURED = {"conflict": (0.62, 0.22), "escalation": (1.0, 0.33), "empathy": (1.0, 0.13), "moral": (0.67, 0.17), "passive": (1.0, 0.07)}


@pytest.mark.parametrize("key", T.KEYS)
def test_dev_set_keeps_what_the_rules_were_tuned_to(key):
    r = track_eval.measure(track_sets.DEV, [key])[key]
    p, rc = DEV_FLOOR[key]
    assert r["precision"] >= p and r["recall"] >= rc, (key, r["precision"], r["recall"], r["misses"], r["false_alarms"])


@pytest.mark.parametrize("key", T.KEYS)
def test_final_set_is_not_worse_than_when_it_was_first_measured(key):
    r = track_eval.measure(track_sets.FINAL, [key])[key]
    p, rc = FINAL_MEASURED[key]
    assert r["precision"] >= p - 0.01 and r["recall"] >= rc - 0.01, (key, r["precision"], r["recall"])


def test_the_two_sets_have_no_line_in_common_and_no_real_chat_marks():
    dev = {t for t, _ in track_sets.DEV}; final = {t for t, _ in track_sets.FINAL}
    assert not (dev & final), sorted(dev & final)
    for text, truth in track_sets.DEV + track_sets.FINAL:
        assert truth <= set(T.KEYS)
        assert not re.search(r"[\w.]+@[\w.]+|\d{6,}|https?://", text), text          # made-up lines carry no address, number or link


def test_the_numbers_are_not_a_promise_and_the_measuring_tool_says_how_little_a_small_set_shows():
    r = track_eval.measure(track_sets.FINAL, ["conflict"])["conflict"]
    lo, hi = r["recall_interval"]
    assert hi - lo > 0.2          # 23 lines with the wording: the 95 percent interval of the recall is wide


# ---- the unit rules --------------------------------------------------------------------------------------------------------------------------------------------------------------------

def msgs(lines, hand=()):
    return [{"i": i + 1, "text": t, "hand": (i + 1) in hand, "contact": False, "pasted": False, "block": False} for i, t in enumerate(lines)]


def test_calm_and_excited_lines_are_not_escalation():
    for line in ("Happy birthday!!!", "WOW SO GOOD!!", "GREAT JOB TEAM!!!", "WE DID IT!!!", "I hate Mondays!!", "I never got the parcel!!", "I absolutely love it!!"):
        assert T.intensity(line) < 2 and "escalation" not in _marks(line), line
    for line in ("YOU ALWAYS DO THIS!!! IDIOT", "NO. STOP. ENOUGH.", "You are useless and selfish.", "Last chance, answer me or we're finished!!"):
        assert T.intensity(line) >= 2 and "escalation" in _marks(line), line


def test_common_polite_phrases_are_not_passive_aggressive():
    for line in ("Thanks a lot for your help!", "Just a reminder that the library closes at five.", "Let me know when you get a chance.", "As I mentioned in the meeting, the deadline is Friday.", "Fine by me, let's do Tuesday.",
                 "Whatever time works for you is good for me.", "Never mind, I found it!", "Good for you, congratulations on the new job!"):
        assert "passive" not in _marks(line), line
    for line in ("Per my last email, the report is due on Friday.", "Must be nice to have so much free time.", "Thanks for finally replying.", "Nice of you to finally join us.", "I'll just do it myself then."):
        assert "passive" in _marks(line), line


def test_negated_or_turned_round_empathy_is_not_empathy():
    for line in ("I don't understand why you did that.", "Sorry, not sorry.", "I'm sorry you feel that way.", "Thanks for nothing.", "I understand the requirements now.", "Are you ok with 5pm?", "I'm sorry I'm late."):
        assert "empathy" not in _marks(line), line
    for line in ("I understand, that sounds really hard.", "I'm so sorry you have to deal with this.", "Are you okay?", "That must be really scary."):
        assert "empathy" in _marks(line), line


def test_rising_conflict_is_said_to_rise():
    lines = ["ok"] * 12 + ["You never listen to me.", "I disagree, that is not true.", "It is your fault.", "Stop blaming me.", "Leave me alone.", "I'm sick of this."] * 2
    out = T.build(msgs(lines), ["conflict"])[0]
    assert out["direction"] == "rose" and out["hits"] == 12 and out["read"] == len(lines)
    assert "more frequent" in out["summary"]


def test_falling_empathy_is_said_to_fall():
    lines = ["I understand, that sounds hard.", "I'm sorry you had a rough day.", "Thank you for telling me.", "Take your time, I'm here for you.", "I hear you.", "How are you feeling?"] * 2 + ["fine"] * 18
    out = T.build(msgs(lines), ["empathy"])[0]
    assert out["direction"] == "fell"


def test_passive_aggressive_follows_the_chat_too():
    lines = ["Okay, thanks."] * 14 + ["Per my last email, the report is due.", "Must be nice to have free time.", "Thanks for finally replying.", "I'll just do it myself then.", "Have fun with that.", "Nice of you to finally join us."] * 2
    out = T.build(msgs(lines), ["passive"])[0]
    assert out["key"] == "passive" and out["name"] == "Passive aggressive" and out["direction"] == "rose" and "veiled dig" in out["summary"]


def test_steady_when_spread_evenly():
    lines = (["You never listen to me.", "ok", "ok", "ok"]) * 8
    assert T.build(msgs(lines), ["conflict"])[0]["direction"] == "steady"


def test_too_few_gives_no_direction():
    out = T.build(msgs(["ok"] * 30 + ["You never listen to me."]), ["conflict"])[0]
    assert out["direction"] == "too_few" and "Too few" in out["summary"]
    out = T.build(msgs(["You never listen to me."] * 3 + ["ok"] * 5), ["conflict"])[0]
    assert out["direction"] == "too_few"


def test_escalation_follows_the_strength_of_the_wording():
    lines = ["Okay, thanks."] * 16 + ["YOU ALWAYS DO THIS!!! IDIOT", "I HATE THIS, WE ARE DONE!!", "You are useless and selfish!!!", "STOP IT NOW!!"] * 2
    out = T.build(msgs(lines), ["escalation"])[0]
    assert out["direction"] == "rose" and "stronger" in out["summary"]
    assert T.intensity("Okay, thanks.") == 0 and T.intensity("YOU ALWAYS DO THIS!!! IDIOT") >= 2


def test_set_aside_messages_are_never_read():
    lines = ["You never listen to me."] * 6 + ["ok"] * 10
    out = T.build(msgs(lines, hand={1, 2, 3, 4, 5, 6}), ["conflict"])[0]
    assert out["hits"] == 0 and out["read"] == 10 and out["evidence"] == []
    rows = msgs(lines); rows[0]["contact"] = True; rows[1]["pasted"] = True; rows[2]["block"] = True
    assert T.build(rows, ["conflict"])[0]["read"] == len(lines) - 3


def test_only_the_wanted_tracks_come_back_in_a_fixed_order():
    out = T.build(msgs(["ok"] * 20), ["passive", "moral", "conflict"])
    assert [t["key"] for t in out] == ["conflict", "moral", "passive"]
    assert T.build(msgs(["ok"] * 20), []) == []


def test_empty_chat_does_not_break():
    out = T.build([], list(T.KEYS))
    assert len(out) == 5 and all(t["series"] == [] and t["direction"] == "too_few" for t in out)


def test_evidence_is_message_numbers_only_and_capped():
    out = T.build(msgs(["You never listen to me."] * 30), ["conflict"])[0]
    assert len(out["evidence"]) == T.EVIDENCE and all(isinstance(n, int) for n in out["evidence"])


# ---- the engine's flags count with the word rules --------------------------------------------------------------------------------------------------------------------------------------

def flag(bid, *ns, level_min=1):
    return {"behaviour": {"id": bid}, "evidence": [{"n": n} for n in ns], "min_level": level_min}


def test_every_engine_behaviour_named_here_exists_in_the_catalogue():
    from ptb_app.engine import ptb_catalogue
    ids = {b["id"] for b in __import__("json").loads((Path(ptb_catalogue.__file__).parent / "data" / "ptb_behaviours.json").read_text(encoding="utf-8"))["behaviours"]}
    for key, table in T.ENGINE_BEHAVIOURS.items():
        assert key in T.KEYS and table
        for bid, why in table.items():
            assert bid in ids and why, (key, bid)
    assert "empathy" not in T.ENGINE_BEHAVIOURS          # the engine looks for hard wording, not warm
    assert "M07" not in T.ENGINE_BEHAVIOURS["escalation"]          # it fires on happy shouting too


def test_a_message_the_engine_flagged_counts_even_when_the_words_do_not():
    lines = ["Okay, thanks."] * 12 + ["Sure, whatever works.", "Hm, interesting.", "Mm-hm.", "If that is how you want it.", "Right.", "Sure."]
    base = T.build(msgs(lines), ["passive"])[0]
    assert base["hits"] == 0 and base["engine_hits"] == 0
    flags = [flag("D01", 13, 15), flag("D05", 16), flag("B02", 17)]
    out = T.build(msgs(lines), ["passive"], flags)[0]
    assert out["hits"] == 4 and out["engine_hits"] == 4 and out["evidence"] == [13, 15, 16, 17]
    assert out["direction"] == "rose"


def test_a_flag_of_another_family_does_not_count_for_a_track():
    lines = ["ok"] * 20
    out = T.build(msgs(lines), ["conflict", "passive"], [flag("K08", 3, 4), flag("G02", 5)])
    assert all(t["hits"] == 0 for t in out)


def test_the_engine_flag_of_a_set_aside_message_is_never_counted():
    out = T.build(msgs(["ok"] * 20, hand={3}), ["passive"], [flag("D01", 3, 4)])[0]
    assert out["evidence"] == [4]


def test_the_engine_level_is_balanced():
    assert T.ENGINE_LEVEL == 2
    flags = [flag("D01", 1, level_min=1), flag("D01", 2, level_min=2), flag("D01", 3, level_min=3)]
    assert [f["evidence"][0]["n"] for f in levels.view(flags, T.ENGINE_LEVEL)] == [1, 2]


BAD = re.compile(r"\b(proof|proves|proved|proven|safe|toxic|abuser|abusive|narcissist|manipulator|guilty|diagnos|he is|she is|they are|you are)\b", re.I)


def test_what_it_says_never_names_a_person_and_claims_no_proof():
    for key, said in T._SAY.items():
        assert set(said) == {"none", "rose", "fell", "steady", "too_few"}          # "none": nothing was found in the messages read ("Not detected")
        for direction, text in said.items():
            assert not BAD.search(text), (key, direction, text)
    assert "not show what anyone meant" in T.NOT_SURE            # the page does not repeat "nothing here is proven": that sentence lives in About
    for o in T.INFO.values(): assert not BAD.search(o["about"])
    assert set(T._SAY) == set(T.KEYS) == set(T.INFO)


def test_only_the_empathy_row_says_what_it_does_not_say():
    assert T.LIMITS == {"empathy": "This counts caring wording. It does not say whether anyone answered."}
    text = T.LIMITS["empathy"]
    assert not BAD.search(text)
    sentences = re.split(r"(?<=[.!?])\s+", text)
    assert len(sentences) == 2 and all(len(s.split()) <= 26 and hints.sentence_ok(s) for s in sentences)            # short and plain, and each sentence passes the guard that a sentence of an AI must pass
    rows = {t["key"]: t for t in T.build(msgs(["I understand, that sounds hard."] * 6 + ["fine"] * 14), list(T.KEYS))}
    assert {k: t["limit"] for k, t in rows.items()} == {"conflict": "", "escalation": "", "empathy": text, "moral": "", "passive": ""}


def test_the_empathy_row_links_its_library_entry_and_no_other_row_does():
    assert T.LIBRARY_LINKS == {"empathy": "F01-P01"}
    rows = {t["key"]: t for t in T.build(msgs(["ok"] * 20), list(T.KEYS))}
    assert {k: t["library_link"] for k, t in rows.items()} == {"conflict": "", "escalation": "", "empathy": "F01-P01", "moral": "", "passive": ""}


def test_a_row_has_these_fields_and_no_others():
    fields = {"key", "name", "about", "colour", "source", "hits", "ai_hits", "engine_hits", "read", "share", "series", "direction", "summary", "peak", "evidence", "limit", "library_link",
              "marked", "clear", "trend", "needs", "examples", "unread"}
    for want in (["empathy"], list(T.KEYS)):
        for row in T.build(msgs(["I understand, that sounds hard."] * 6 + ["fine"] * 14), want):
            assert set(row) == fields | ({"heat"} if row["key"] == "escalation" else set()), row["key"]          # Escalation also says which marked messages are yellow and which are red (the Escalation page)


def test_big_chat_is_fast_enough():
    import time
    rows = msgs(["You never listen to me, I disagree, YOU ALWAYS DO THIS!!! Per my last email, must be nice, I understand, it's no big deal"] * 20000)
    t0 = time.monotonic(); T.build(rows, list(T.KEYS)); assert time.monotonic() - t0 < 20


def test_no_pattern_can_run_away_on_a_long_line():
    import time
    for line in ("you said " * 5000, "a" * 50000, "you " * 20000 + "didn't", "i'm so " * 8000, "sorry " * 10000):
        t0 = time.monotonic(); T.read_message(line); assert time.monotonic() - t0 < 5, line[:20]
