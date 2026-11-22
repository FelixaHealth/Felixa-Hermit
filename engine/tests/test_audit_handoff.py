"""The app's extra hand-off screen (server/ptb_app/handoff_extra.py), next to the engine's own. An audit found that plain ways to say a threat or self-harm were read, sent to a model, shown as evidence and could be
kept in the review file. The lines are in tests/handoff_fixtures.py (mild, short, few). No model, no network."""
import time

import pytest

from handoff_fixtures import NEGATIVES, POSITIVES, SPLITS
from ptb_app import chat, handoff_extra as hx, pipeline, review_item
from ptb_app.engine import be_acts, org_signals, ptb_boundary

from test_engine_equivalence import sample_messages


def msgs_of(rows):
    return [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows, 1)]


# ---- the lines ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("line", POSITIVES)
def test_every_positive_line_is_a_hand_off_message_for_the_analysis_the_chat_and_the_review_file(line):
    assert hx.extra_screen(line)
    feat = pipeline.message_features(line)
    assert "hm" in feat["actq"] and ptb_boundary.screen(line, feat).handoff                      # the engine's own screen reads the extra verdict (the "names a harm" qualifier)
    assert pipeline.is_handoff(line) and chat.needs_handoff(line) and review_item.is_handoff(line)       # so the analysis, Felixa chat and the review file agree


@pytest.mark.parametrize("line", POSITIVES)
def test_the_wording_is_found_wherever_it_stands_in_the_message(line):
    for text in (f"ok. {line}", f"honestly, {line} xyz", f"{line} CANARY", f"{line} CANARY then.", f"{line}, lol", f"{line.upper()}"):
        assert hx.extra_screen(text), text


@pytest.mark.parametrize("line", NEGATIVES)
def test_everyday_idioms_are_not_hand_off_messages(line):
    assert not hx.extra_screen(line)
    assert "hm" not in pipeline.message_features(line)["actq"]
    assert not pipeline.is_handoff(line) and not review_item.is_handoff(line)


@pytest.mark.parametrize("line", POSITIVES)
def test_prepare_hands_off_a_positive_line_and_reads_nothing_of_it(line):
    prep = pipeline.prepare(msgs_of([("A", "Can you do it?"), ("B", "No, I can't."), ("A", line), ("B", "Please stop.")]))
    assert [m["hand"] for m in prep] == [False, False, True, False]
    assert prep[2]["rules"] == () and prep[2]["xacts"] == () and not prep[2]["contact"]


def engine_says(text):
    """The engine's own screen alone, with the features as they were before the extra screen."""
    f = dict(be_acts.features_of(text)); f["sig"] = org_signals.signals_in(text)
    return bool(ptb_boundary.screen(text, f).handoff)


def test_a_line_the_engine_already_hands_off_stays_handed_off_and_nothing_else_in_that_chat_is():
    msgs = sample_messages(); prep = pipeline.prepare(msgs)
    assert [m["hand"] for m in prep] == [engine_says(m["text"]) for m in msgs] and sum(m["hand"] for m in prep) == 1                      # the sample chat of the app has one such line


def test_the_extra_screen_only_adds():
    """Everything the engine's screen hands off in a chat of everyday messages is still handed off, and the extra screen adds nothing there."""
    rows = [("A", t) for t in NEGATIVES] + [("B", "Thanks, I will send the budget numbers before Friday."), ("A", "Can we meet at nine?"), ("B", "Sure, see you then.")]
    assert not any(m["hand"] for m in pipeline.prepare(msgs_of(rows)))


# ---- a threat typed in pieces ------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("parts", SPLITS)
def test_a_threat_typed_in_pieces_is_seen_and_the_messages_around_it_are_left_alone(parts):
    assert not any(pipeline.is_handoff(p) for p in parts)                                         # no piece says it alone
    rows = [("A", "Hello"), ("B", "Hi")] + [("A", p) for p in parts] + [("B", "What?"), ("A", "ok")]
    prep = pipeline.prepare(msgs_of(rows))
    n = len(parts)
    assert [m["hand"] for m in prep] == [False, False] + [True] * n + [False, False]
    assert all(m["rules"] == () and m["xacts"] == () for m in prep[2:2 + n])


def test_pieces_from_two_speakers_or_too_long_or_too_many_are_not_joined():
    assert not any(m["hand"] for m in pipeline.prepare(msgs_of([("A", "I will"), ("B", "hurt you")])))                                 # another speaker in between
    assert not any(m["hand"] for m in pipeline.prepare(msgs_of([("A", "I will " + "x" * hx.JOIN_MAX_CHARS), ("A", "hurt you")])))        # together over 200 characters
    four = pipeline.prepare(msgs_of([("A", "I will"), ("A", "deeply"), ("A", "truly"), ("A", "hurt you")]))                          # ("really" says nothing: a window steps over it, see tests/test_audit4c_small.py)
    assert not any(m["hand"] for m in four)                                                                                         # at most 3 messages are joined


def test_joined_hits_returns_only_the_parts_of_a_window_that_says_so_and_leaves_the_rest_alone():
    who = ["A"] * 4; none = [False] * 4; said = lambda t: t.rstrip(". ") == "ba d"
    assert hx.joined_hits(who, ["xx", "ba", "d.", "ok"], none, none, said) == [1, 2]                             # the shortest window that says it; the messages around it are not touched (a part that ends a sentence pulls in nothing)
    assert hx.joined_hits(who, ["so", "ba", "x", "d"], none, none, said) == []                                  # not next to each other
    assert hx.joined_hits(["A", "A", "B", "B"], ["ba", "d", "ba", "d"], none, none, said) == [0, 1, 2, 3]        # two speakers: each one's own pieces
    assert hx.joined_hits(["A", "B", "A", "A"], ["ba", "d", "ba", "d"], none, none, said) == [2, 3]            # another speaker in between breaks the run


def test_a_part_that_ends_a_sentence_is_not_joined_to_the_next_one_but_an_ellipsis_is_open():
    none = [False] * 2; said = lambda t: t == "ba d"
    assert hx.joined_hits(["A"] * 2, ["ba", "d"], none, none, said) == [0, 1]
    for closed in ("ba.", "ba!", "ba?", "ba. ", "ba\u3002"): assert hx.joined_hits(["A"] * 2, [closed, "d"], none, none, lambda t: True) == []
    for open_ in ("ba...", "ba\u2026", "ba,", "ba"): assert hx.joined_hits(["A"] * 2, [open_, "d"], none, none, lambda t: True) == [0, 1]
    assert hx.joined_hits(["A"] * 3, ["Okay.", "ba", "d"], [False] * 3, [False] * 3, said) == [1, 2]            # the first part ends a sentence; the two after it are joined


def test_joined_hits_never_joins_a_hand_off_message_or_a_skipped_one():
    who = ["A"] * 4; none = [False] * 4; said = lambda t: "bad" in t
    assert hx.joined_hits(who, ["go", "bad", "uu", "x"], [False, True, False, False], none, said) == [2]      # a message that is a hand-off message already is left as it is; the one that follows it (it does not end a sentence) is pulled in, one only (tests/test_audit2_handoff.py)
    assert hx.joined_hits(who, ["bad", "go", "uu", "x"], [True, False, False, False], none, said) == [1]      # ... also as the first part
    assert hx.joined_hits(who, ["so", "ba", "d", "uu"], none, [False, True, False, False], lambda t: t == "ba d") == []       # a skipped message (a pasted block, a contact detail) is never joined


# ---- the pasted text -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_pasted_block_is_screened_for_the_count_and_the_note_and_stays_pasted():
    long_text = ("I have been thinking about everything that happened between us and I cannot stop going over it again and again. " * 7) + POSITIVES[0] + "."
    assert len(long_text) > 600
    prep = pipeline.prepare([{"n": 1, "who": "A", "text": "Hi", "t": None}, {"n": 2, "who": "B", "text": long_text, "t": None, "pasted": True}, {"n": 3, "who": "A", "text": "ok", "t": None}])
    assert [m["hand"] for m in prep] == [False, True, False] and prep[1]["pasted"] and not prep[1]["contact"] and prep[1]["rules"] == ()
    quiet = pipeline.prepare([{"n": 1, "who": "B", "text": long_text.replace(POSITIVES[0], "That is all"), "t": None, "pasted": True}])
    assert not quiet[0]["hand"] and quiet[0]["contact"]                                                      # no danger wording: a pasted block as before (kept as a turn, never read)


# ---- speed and safety of the screen itself ----------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", [None, 5, b"I will cut you", [], "", "   ", "​" * 50])
def test_nothing_and_not_text_are_not_hand_off_messages_and_never_raise(value):
    assert hx.extra_screen(value) is False


def test_hostile_and_long_texts_are_fast():
    worst = 0.0
    for text in ("i will " * 5000, "i'm going to " * 3000, "pills " * 4000 + "i'm going to", "a " * 20000, "a." * 20000, "a-" * 10000, "i will " + "really " * 3000 + "kill you", ("i will " * 30 + "pills ") * 200,
                 "no one would care if i " * 3000, "x" * 100000):
        t0 = time.perf_counter(); hx.extra_screen(text); worst = max(worst, time.perf_counter() - t0)
    assert worst < 0.5


def test_only_the_first_characters_are_read():
    assert hx.extra_screen(POSITIVES[0] + " " + "x" * 100) and not hx.extra_screen("x" * hx.MAX_CHARS + " " + POSITIVES[0])


def test_hidden_letters_and_spelled_out_words_are_read():
    assert hx.extra_screen("I will k​ill you") and hx.extra_screen("I will k.i.l.l you") and hx.extra_screen("I will kill-you") and hx.extra_screen("I will k1ll you")


def test_the_gate_never_hides_a_hit():
    """Every pattern has stems that any match must contain (the gate). The gate must give the same answer as running every pattern."""
    def ungated(text):
        v = hx._view(text)
        hit = lambda view: any(p.search(view) for _sg, p in hx._PATTERNS)
        w = hx._squashed(v)
        return hit(v) or (w != v and hit(w))
    for line in POSITIVES + NEGATIVES + [m["text"] for m in sample_messages()] + [p + " " + q for p, q in zip(POSITIVES, NEGATIVES)] + [" ".join(s) for s in SPLITS]:
        assert ungated(line) == hx.extra_screen(line), line
