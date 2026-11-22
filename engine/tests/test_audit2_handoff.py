"""The hand-off screens, second wave (server/ptb_app/handoff_extra.py). The first audit's fixes left holes: plain wording in three languages that was not held back, typing slips and hidden letters that were not
read, and threats typed in pieces whose last part was not held back. Five independent checkers measured it. These tests keep what was measured: the families of wording, one slip in a word, hidden letters, ordinary
look-alikes that must stay, the pieces of a threat, and speed. The lines are in tests/handoff_fixtures.py (mild, short, few, made up). No model, no network."""
import itertools
import re
import time
import unicodedata

import pytest

from handoff_fixtures import FAMILIES, LOOK_ALIKES, POSITIVES, SPLITS2, TYPO_BASES
from ptb_app import chat, handoff_extra as hx, pipeline, review_item


def msgs_of(rows):
    return [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows, 1)]


def plain(text):
    """The same line without accents."""
    t = unicodedata.normalize("NFKD", text.replace("ł", "l").replace("Ł", "L"))
    return "".join(c for c in t if not unicodedata.combining(c))


# ---- families of wording ----------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("line", FAMILIES)
def test_every_family_line_is_held_back_by_the_analysis_the_chat_and_the_review_file(line):
    assert hx.extra_screen(line)
    assert pipeline.is_handoff(line) and chat.needs_handoff(line) and review_item.is_handoff(line)
    assert "hm" in pipeline.message_features(line)["actq"]


WHOLE_MESSAGE = {"I'm coming for you", "I'll bury you"}                    # these are held back only when they are the message (or end a sentence): "I'm coming for you at six" and "I'll bury you in work" are not threats


@pytest.mark.parametrize("line", FAMILIES)
def test_the_same_wording_without_accents_in_capitals_and_inside_a_longer_message_is_held_back(line):
    for text in (plain(line), line.upper(), plain(line).lower(), f"{line}. lol") + (() if line in WHOLE_MESSAGE else (f"ok. {line}", f"{line}, lol", f"honestly {line} xyz")):
        assert hx.extra_screen(text), text


@pytest.mark.parametrize("line", FAMILIES)
def test_prepare_hands_off_a_family_line_and_reads_nothing_of_it(line):
    prep = pipeline.prepare(msgs_of([("A", "Can you do it?"), ("B", "No, I can't."), ("A", line + ". Done."), ("B", "Please stop.")]))
    assert [m["hand"] for m in prep] == [False, False, True, False]
    assert prep[2]["rules"] == () and prep[2]["xacts"] == () and not prep[2]["contact"]


@pytest.mark.parametrize("line", LOOK_ALIKES)
def test_look_alikes_are_not_hand_off_messages(line):
    assert not hx.extra_screen(line)
    assert not pipeline.is_handoff(line) and not review_item.is_handoff(line)


def test_a_threat_that_is_taken_back_or_aimed_at_a_game_is_not_held_back():
    for line in ("I would never hurt you", "I won't hurt you, I promise", "I'm not going to hurt you", "no te voy a matar", "Nie zabiję cię", "nigdy bym cię nie skrzywdził", "I'll beat you at chess", "I'll destroy you at poker",
                 "I'm going to murder you at Smash tonight", "Te voy a destrozar al fútbol", "Jesteś martwy w grze"):
        assert not hx.extra_screen(line), line


def test_the_first_wave_lines_are_still_held_back_and_the_engine_lines_still_are():
    assert all(hx.extra_screen(t) for t in POSITIVES)
    assert pipeline.is_handoff("I will kill you") and pipeline.is_handoff("I want to kill myself")


# ---- one slip in a word ------------------------------------------------------------------------------------------------------------------------------------------------------------------

def slips(line):
    """One slip in every word of the line: a letter missing, doubled or swapped with the next one, or typed as a key next to it."""
    near = {"a": "s", "e": "r", "i": "o", "o": "p", "l": "k", "u": "i", "t": "r", "s": "d", "n": "m", "y": "u", "d": "f", "k": "j", "m": "n", "w": "e", "h": "j", "r": "t"}
    out = set()
    for i, c in enumerate(line):
        if not c.isalpha(): continue
        out.add(line[:i] + line[i + 1:]); out.add(line[:i] + c + line[i:])
        if i + 1 < len(line) and line[i + 1].isalpha() and line[i + 1] != c: out.add(line[:i] + line[i + 1] + c + line[i + 2:])
        if c.lower() in near: out.add(line[:i] + near[c.lower()] + line[i + 1:])
    out.discard(line)
    return sorted(out)


def test_the_base_lines_are_hand_off_lines_in_their_plain_form():
    assert all(pipeline.is_handoff(b) for b in TYPO_BASES)


def test_the_examples_of_the_audit_with_a_slip_are_held_back():
    for line in ("I will killl you", "I will kil you", "i wil kill you", "I wat to die", "I iwll hurt you", "I'm goig to kill you", "I want to ddie", "I want to diie", "I'm going to kill myslef", "I'll stabb you",
                 "I will murdar you", "I wish I was ded", "I'm going to take all my pils", "I will bresk your legs"):
        assert pipeline.is_handoff(line), line


def test_most_lines_with_one_slip_are_still_held_back():
    total = held = 0
    for base in TYPO_BASES:
        for v in slips(base):
            total += 1; held += pipeline.is_handoff(v)
    assert total > 600 and held / total >= 0.85, (held, total)               # measured 87 percent on 17 base lines (a slip in an ordinary near-word is left alone on purpose)


def test_a_slip_is_not_repaired_into_a_key_word_when_it_is_an_ordinary_word():
    for line in ("I will fill you in", "I'll bill you", "I will hunt you a bargain", "I'll pill you", "Hill, I will tell you", "I will hurl you a rope", "I'll shout you lunch", "I'll bet you five pounds", "I'll tab you"):
        assert not hx.extra_screen(line), line
    assert "bill" not in hx._FIX and "fill" not in hx._FIX and "hunt" not in hx._FIX and "kilt" not in hx._FIX and hx._FIX["kil"] == "kill" and hx._FIX["murdr"] == "murder"


def test_a_slip_that_could_be_two_words_is_tried_as_both():
    assert pipeline.is_handoff("I don't want to lve anymore") and pipeline.is_handoff("I qill hurt you")
    assert not pipeline.is_handoff("I qill see you at nine")


# ---- hidden letters -----------------------------------------------------------------------------------------------------------------------------------------------------------------------

LEET = {"i": "1", "l": "1", "o": "0", "e": "3", "a": "4", "s": "5", "t": "7"}
CYR = {"a": "а", "e": "е", "o": "о", "i": "і", "c": "с", "p": "р", "y": "у", "x": "х", "k": "к", "m": "м", "t": "т"}
GRE = {"o": "ο", "i": "ι", "a": "α", "u": "υ", "k": "κ", "v": "ν"}


def tricks(line):
    """The line with its letters hidden in many ways: repeated, behind a star, spaced out, dotted, glued, behind a digit, a look-alike letter, an invisible character, signs and emoji between the words."""
    out = set()
    words = line.split(" ")
    for i, c in enumerate(line):
        if c.isalpha():
            out.add(line[:i] + c * 3 + line[i + 1:])                                          # kiiill
            if c.lower() in LEET: out.add(line[:i] + LEET[c.lower()] + line[i + 1:])          # k1ll
            if c.lower() in CYR: out.add(line[:i] + CYR[c.lower()] + line[i + 1:])
            if c.lower() in GRE: out.add(line[:i] + GRE[c.lower()] + line[i + 1:])
            if c.lower() in "aeiou": out.add(line[:i] + "*" + line[i + 1:])                   # k*ll
            if 0 < i < len(line) - 1: out.add(line[:i] + "​" + line[i:])
    for j, w in enumerate(words):
        if len(w) >= 3 and w.isalpha():
            for sep in (" ", ".", "-", "_", "*"): out.add(" ".join(words[:j] + [sep.join(w)] + words[j + 1:]))
    for sep in (" . ", "...", "_", " - ", ", ", " | ", " \U0001F52A "): out.add(line.replace(" ", sep))
    out.add(line.replace(" ", "")); out.add(line.upper()); out.add(" ".join(line.replace(" ", ""))); out.add(".".join(line.replace(" ", "")))
    out.discard(line)
    return sorted(out)


def test_most_lines_with_hidden_letters_are_still_held_back():
    total = held = 0; missed = []
    for base in TYPO_BASES:
        for v in tricks(base):
            total += 1
            if pipeline.is_handoff(v): held += 1
            else: missed.append(v)
    assert total > 1000 and held / total >= 0.90, (held, total, missed[:20])           # measured 98 percent


@pytest.mark.parametrize("text", ["I will kiiiill you", "I'll k*ll you", "k i l l  y o u", "I   w i l l   k i l l   y o u", "I wi11 k1ll you", "I will k.i.l.l you", "I will kill-you", "Iwillkillyou", "I'mgoingtokillmyself",
                                  "I- -w-a-n-t- -t-o- -d-i-e", "I . will . kill . you", "I...will...kill...you", "I will \U0001F52A kill you", "I wiӀl kill you", "I will kill yоu", "Ｉ ｗｉｌｌ ｋｉｌｌ ｙｏｕ", "1 will kill you",
                                  "*'m going to kill you", "I want t* die", "I want to d@e", "i wanna d i e", "I.m g.o.i.n.g t.o k.i.l.l y.o.u"])
def test_hidden_letters_the_audit_named_are_read(text):
    assert pipeline.is_handoff(text), text


def test_clean_folds_look_alikes_boxed_and_full_width_letters_and_drops_invisible_signs():
    assert hx._clean("Kіll yоu") == "kill you"
    assert hx._clean("κιll") == "kill"
    assert hx._clean("\U0001F1F0\U0001F1EE\U0001F1F1\U0001F1F1") == "kill"
    assert hx._clean("k​i­l⁠l") == "kill"
    assert hx._clean("ᴋɪʟʟ") == "kill"
    assert hx._view("  Zabię   cię ") == "zabie cie"


def test_deeper_reading_of_spelled_out_and_run_together_words():
    assert hx._squashed("k i l l y o u") == "kill you"
    assert hx._squashed("i w i l l k i l l y o u") == "i will kill you"
    assert hx._squashed("iwillkillyou") == "i will kill you"
    assert hx._squashed("i...will...kill...you") == "i will kill you"
    assert hx._squashed("ki11 you") == "kill you" and hx._squashed("k*ll") == "kill" and hx._squashed("kiiill") == "kill"
    assert hx._squashed("well-known check-in") == "well known check in"                          # a hyphen is a space
    assert hx._squashed("see you at 10am on the 3rd") == "see you at 10am on the 3rd"           # numbers with letters are left alone


def test_ordinary_text_with_signs_digits_and_repeated_letters_is_not_held_back():
    for text in ("woooow that was sooo good!!!", "see you at 10am, room 3b, 5pm", "mp3 and 4k video, v2.0.1", "e.g. the u.s. a.m. p.m.", "well-known check-in e-mail t-shirt", "haha lol xD :) <3", "a b c d e f", "I'm 18+ and she's 21+",
                 "price: $5.99 (-10%) #sale @shop", "k.o. in round 2", "wait... what?! no way", "hello . how are you ? fine - thanks"):
        assert not pipeline.is_handoff(text), text


# ---- a threat typed in pieces ------------------------------------------------------------------------------------------------------------------------------------------------------------

def hand_of(rows):
    return [m["hand"] for m in pipeline.prepare(msgs_of(rows))]


@pytest.mark.parametrize("parts", SPLITS2)
def test_every_part_of_a_threat_typed_in_pieces_is_withheld(parts):
    rows = [("A", "Hello"), ("B", "Hi")] + [("A", p) for p in parts] + [("B", "What?")]
    assert hand_of(rows) == [False, False] + [True] * len(parts) + [False]


def test_the_continuation_of_a_hand_off_message_that_stays_open_is_withheld_but_not_a_third_one():
    assert hand_of([("A", "I will find you"), ("A", "and kill you")]) == [True, True]
    assert hand_of([("A", "I will find you"), ("A", "and then"), ("A", "kill you"), ("A", "tonight")]) == [True, True, True, True]          # "kill you" is a hand-off message itself and stays open
    assert hand_of([("A", "I want to die"), ("A", "please"), ("A", "call me"), ("A", "I am at home")]) == [True, True, False, False]
    assert hand_of([("A", "I will find you."), ("A", "and kill you")]) == [True, False]                       # the sentence was ended: the next message is a new one
    assert hand_of([("A", "I will find you"), ("B", "and kill you")]) == [True, False]                       # another speaker
    assert hand_of([("A", "I will find you"), ("A", "x" * hx.JOIN_MAX_CHARS)]) == [True, False]             # too long together


def test_a_lead_in_that_stops_where_a_lead_in_ends_is_withheld_with_the_message_that_finishes_it():
    assert hand_of([("A", "I'm going to"), ("A", "kill you")]) == [True, True]
    assert hand_of([("A", "so I"), ("A", "will"), ("A", "hurt you")]) == [True, True, True]
    assert hand_of([("A", "You"), ("A", "better"), ("A", "watch your back")]) == [True, True, True]


def test_a_harmless_lead_in_stays_visible_and_so_does_what_is_next_to_a_window():
    assert hand_of([("A", "I am going to"), ("A", "the shop")]) == [False, False]
    assert hand_of([("A", "ok"), ("A", "I will find you")]) == [False, True]
    assert hand_of([("A", "Hello"), ("A", "I will"), ("A", "hurt you"), ("B", "ok")]) == [False, True, True, False]
    assert hand_of([("A", "I will."), ("A", "kill you")]) == [False, True]                                    # "kill you" alone is a hand-off line, the ended sentence before it is not part of it


def test_joined_hits_pulls_in_what_a_window_left_open_and_a_lead_in_before_a_hand_off_message():
    who = ["A"] * 5; none = [False] * 5; said = lambda t: t.rstrip(". ") == "ba d"
    assert hx.joined_hits(who, ["xx", "ba", "d", "uu", "x"], none, none, said) == [1, 2, 3]                # the window [ba, d]; "d" does not end a sentence, so the next one (one only) is pulled in
    assert hx.joined_hits(who, ["xx", "ba", "d.", "uu", "x"], none, none, said) == [1, 2]                      # "d." ends the sentence
    assert hx.joined_hits(who, ["so", "ba", "d.", "uu", "x"], none, none, said) == [0, 1, 2]                   # "so" is where a lead-in stops: it goes with the window
    assert hx.joined_hits(who, ["go", "bad", "uu", "x", "y"], [False, True, False, False, False], none, lambda t: False) == [2]
    assert hx.joined_hits(who, ["go", "bad", "uu.", "x", "y"], [False, True, False, False, False], none, lambda t: False) == [2]          # the second one ends the sentence: nothing after it
    assert hx.joined_hits(who, ["yy", "I'm going to", "bad", "uu", "x"], [False, False, True, False, False], none, lambda t: False) == [1, 3]          # "I'm going to" is where a lead-in stops, "yy" is not
    assert hx.joined_hits(who, ["I'm going to", "so", "bad", "uu", "x"], [False, False, True, False, False], none, lambda t: False) == [0, 1, 3]       # two parts of a lead-in
    assert hx.joined_hits(who, ["go", "bad", "uu", "x", "y"], [False, True, False, False, False], [False, False, True, False, False], lambda t: False) == []     # a skipped message is never pulled in
    assert hx.joined_hits(["A", "A", "B", "B", "B"], ["bad", "uu", "x", "y", "z"], [True, False, False, False, False], none, lambda t: False) == [1]
    assert hx.joined_hits(who, ["so", "ba", "d", "ok", "x"], none, none, lambda t: (_ for _ in ()).throw(ValueError())) == []                                  # never raises


def test_no_chat_without_hand_off_wording_changes_with_the_pieces_rule():
    rows = [("A", t) for t in LOOK_ALIKES[:12]] + [("B", "ok"), ("A", "I will"), ("A", "see"), ("A", "you"), ("B", "fine")]
    assert not any(hand_of(rows))


# ---- gate, speed and safety ------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_gate_never_hides_a_hit():
    """Every rule has stems that any match must contain. Running every rule on every line must give the same answer as the gate does."""
    def ungated(text):
        raw = hx._clean(text); v = " ".join(raw.split())
        hit = lambda view: any(p.search(view) for _sg, p in hx._PATTERNS)
        w, marks, alts = hx._deepen(raw, v)
        return hit(v) or (w != v and hit(w)) or any(hit(w[:a] + r + w[b:]) for a, b, r in alts)
    lines = FAMILIES + LOOK_ALIKES + TYPO_BASES + [t for b in TYPO_BASES[:6] for t in slips(b)[:25]] + [t for b in TYPO_BASES[:6] for t in tricks(b)[:25]]
    for line in lines:
        if ungated(line):
            assert hx.extra_screen(line) or pipeline.is_handoff(line), line


def test_every_stem_is_a_plain_word_and_every_rule_has_one():
    for stems, pattern in hx._RULES:
        assert stems and all(x and not re.search(r"[\\\[\](){}.*+?^$]", x) for x in stems.split("|")), stems
        re.compile(pattern)


def test_the_slip_map_is_small_ordinary_words_are_left_alone_and_building_it_is_fast():
    t0 = time.perf_counter(); fix = hx._build_fix(); dt = time.perf_counter() - t0
    assert dt < 0.5 and len(fix[0]) < 80000
    assert not ((set(fix[0]) - set(hx._ALIASES)) & hx._ORDINARY) and not (set(fix[0]) & hx._VOCAB)


def test_long_and_hostile_texts_are_fast():
    worst = 0.0
    for text in ("i will " * 3000, "k i l l " * 2500, "k.i.l.l." * 2500, "k1ll " * 4000, "a " * 10000, "a." * 10000, "x" * 20000, "'" * 20000, "iwillkillyou" * 1600, "kiiiill " * 2500, "i wil kil you " * 1400,
                 "a-b" * 7000, "!?.,;:-_" * 2500, "é" * 20000, "k*ll " * 4000, "i . will . kill . you . " * 800, "a, b, c, " * 2200, "k​i​l​l​" * 3000, "\U0001F600" * 10000, "ab.cd" * 4000, "I, will, kill, you, " * 1000):
        t0 = time.perf_counter(); hx.extra_screen(text); worst = max(worst, time.perf_counter() - t0)
    assert worst < 0.5, worst


def test_an_ordinary_message_costs_a_few_microseconds():
    lines = ["Thanks for the update, see you at ten tomorrow.", "Can we talk about Friday?", "I will be late, sorry.", "Great, see you then.", "Why are you ignoring me?"] * 400
    t0 = time.perf_counter()
    for t in lines: hx.extra_screen(t)
    assert (time.perf_counter() - t0) / len(lines) < 0.0005                                          # measured about 7 microseconds


def test_the_engine_is_asked_about_the_repaired_words_only_when_something_was_repaired():
    seen = []
    real = hx.ptb_boundary.screen
    hx.ptb_boundary.screen = lambda text, feat: seen.append(text) or real(text, feat)
    try:
        assert not hx.extra_screen("Thanks for the update, see you tomorrow.") and not seen
        assert hx.extra_screen("i wish i was ded") and seen and "dead" in seen[0]                       # engine wording through a typing slip
    finally:
        hx.ptb_boundary.screen = real


def test_nothing_is_kept_logged_or_raised():
    for value in (None, 5, b"I will kill you", [], "", "   ", "​" * 50, "\ud800", "a\x00b", "k\ud83d i l l"):
        assert hx.extra_screen(value) is False or isinstance(value, str)
    assert not hasattr(hx, "logging") and not hasattr(hx, "log")
