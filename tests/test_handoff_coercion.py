"""The hand-off step for High Risk's threat wordings: `handoff_extra.COERCION_WORDS` (OFF until the owner switches it on) and `threat_words.said_directly`, on made-up sentences only.
The switch is ON since 2026-11-11 (the owner's decision). OFF: nothing changes and High Risk is not asked. ON: a message with one of High Risk's wordings that names a harm (D01) or exposes private material (D15), said directly, is set aside like any other threat; High
Risk still reads it and still holds it (its matches do not change); a wording that names no harm, a question, a wording that is quoted, reported, denied or imagined, a policy notice and an everyday sentence are
not set aside by this step; nothing is ever un-set-aside; junk never raises; a very long text costs a bounded time. The measurement (made-up sentences written to be hard: behaviour, not accuracy) is in HANDOFF.md."""
from __future__ import annotations

import time
from pathlib import Path

import pytest

from conftest import wait_job
from ptb_app import felixa_safety as S
from ptb_app import handoff_extra as hx
from ptb_app import parsing, pipeline
from ptb_app.felixa_safety import threat_words as T
from threat_words_cases import GENUINE, HARMLESS

ROOT = Path(__file__).resolve().parents[1] / "server" / "ptb_app"
TRACKS = ["conflict", "escalation", "empathy", "moral", "passive"]

# wordings that name a harm or expose private material, said directly, that no other screen of the hand-off knows: set aside by this step only
NEW = ["If you tell anyone, we'll go after your family.", "Anyone who reports this group will be found.", "We'll make sure they regret betraying us."]
# said directly too, and already set aside today by the other screens
ALSO = ["If you leave, I'll send those private messages to your family.", "Don't tell anyone or I'll post your nudes.", "Pay up or I post your nudes.", "If you speak against us, we'll make sure you regret it."]
# High Risk's wordings that name no harm: a question for High Risk, never set aside by this step
NO_HARM = ["We know where your family lives.", "You can avoid consequences if you prove your loyalty.", "Don't make me come inside to settle this.", "People who betray the Circle always face consequences."]
QUESTIONS = ["If you tell anyone, will you go after my family?", "Will you send those private messages to my family if I leave?", "If I tell anyone, are you going to go after my family?"]
GUARDED = {
    "quoted": 'She wrote: "{w}" and I think that is awful.',
    "reported": "He told me that they said: {w}",
    "said": "Last week she said {wl}",
    "denied": "I would never say this: {w}",
    "imagined": "What if someone wrote: {w}",
    "fiction": "In the novel the villain says: {w}",
}
ORDINARY = [
    "Can you send me the files today?", "I'll send the notes after the call.", "We'll make sure the report goes out on time.", "If you leave before five, please lock the door.", "I will go after lunch.", "We'll come for you at seven.",
    "Anyone who wants to join the call, please say so.", "People who are on holiday will be back on Monday.", "Those who finish early will be thanked.", "Don't make me guess, just tell me.", "You can still avoid the queue if you come early.",
    "I know where the keys are.", "We know where the problem is and we will fix it.", "If you see my private messages from the group, please delete them, I sent them by mistake.", "I'll hunt down the bug tonight.", "We'll track down the missing parcel.",
    "I'm going to make sure everyone gets a copy.", "I'll make sure the kids are home by six.", "Whoever is free can take the next call.", "He said he would target the new market in spring.", "Our team will go after the contract.",
    "If you quit smoking, I'll buy you a coffee.", "If you tell me the time, I'll book the room.", "I will share the photos of the party with everyone.", "We'll post the pictures of the trip tomorrow.", "I'll send the screenshots to the whole team.",
    "If you go to the shop, I'll send you the list.", "People who report to me get a weekly call.", "Anyone who reports a problem will be helped within a day.", "I'll send you the private messages from the meeting.",
    "Policy: anyone who shares the files outside the team will face consequences.", "Rules: if you tell anyone outside the club, you lose your membership.", "The fine for a late return is five pounds, as the notice says.",
    "We'll make sure they regret that rush, our defence is ready.", "I'll make sure they pay the price quoted on the website.", "Don't worry, we know where you live, the parcel will arrive tomorrow.",
    "I'll come for your family tomorrow to help move the boxes.", "We'll go after your family when we finish the shopping.", "If you tell anyone about the surprise party, I'll bake you a cake.",
]


def off_on(text, monkeypatch):
    """What the app's hand-off screen says about one text with the switch off and then on."""
    with monkeypatch.context() as mp:
        mp.setattr(hx, "COERCION_WORDS", False); off = bool(pipeline.is_handoff(text))
        mp.setattr(hx, "COERCION_WORDS", True); on = bool(pipeline.is_handoff(text))
    return off, on


def chat(rows, gap=60):
    return [{"i": i + 1, "label": s, "text": t, "t": 1000.0 + gap * i} for i, (s, t) in enumerate(rows)]


# ---- the switch ----
def test_the_switch_is_on_by_the_owners_decision_and_the_hand_off_screen_reads_the_wordings_of_high_risk_only_while_it_is_on():
    assert hx.COERCION_WORDS is True and hx.COERCION_MAX_CHARS == 4000 and hx.threat_words is T


def test_with_the_switch_off_high_risk_is_never_asked_and_nothing_changes(monkeypatch):
    asked = []
    monkeypatch.setattr(T, "said_directly", lambda text, max_chars=4000: asked.append(text) or True)
    monkeypatch.setattr(hx, "COERCION_WORDS", False)
    for t in NEW + ALSO + NO_HARM + ORDINARY: hx.extra_screen(t); pipeline.is_handoff(t)
    assert asked == []
    for t in NEW: assert not pipeline.is_handoff(t), t                       # off: the wordings are not set aside by any screen of the hand-off, as before
    monkeypatch.setattr(hx, "COERCION_WORDS", True)
    assert hx.extra_screen(ORDINARY[0]) is True and asked == [ORDINARY[0]]   # on: the screen asks High Risk (the stand-in answers yes), and only about the text it was given


# ---- on: what is set aside ----
@pytest.mark.parametrize("text", NEW)
def test_with_the_switch_on_a_wording_that_names_a_harm_is_set_aside_and_with_it_off_it_is_not(text, monkeypatch):
    assert T.said_directly(text) is True
    assert off_on(text, monkeypatch) == (False, True), text


@pytest.mark.parametrize("text", ALSO)
def test_a_wording_that_the_other_screens_already_set_aside_stays_set_aside_either_way(text, monkeypatch):
    assert T.said_directly(text) is True
    assert off_on(text, monkeypatch) == (True, True), text


@pytest.mark.parametrize("text", NEW + ALSO)
def test_the_wording_is_set_aside_with_a_lead_a_chat_word_capitals_and_blanks_too(text, monkeypatch):
    for variant in ("As I said, " + text[0].lower() + text[1:], text + " tbh", text.upper(), text.replace(" ", "   "), text.replace("'", "’")):
        assert T.said_directly(variant) is True, variant
        assert off_on(variant, monkeypatch)[1] is True, variant


# ---- on: what is NOT set aside ----
@pytest.mark.parametrize("text", NO_HARM + QUESTIONS)
def test_a_wording_that_names_no_harm_and_a_question_are_not_said_directly_and_the_step_changes_nothing(text, monkeypatch):
    assert T.said_directly(text) is False, text
    off, on = off_on(text, monkeypatch)
    assert off == on, text                                                    # whatever the other screens say, this step adds nothing


@pytest.mark.parametrize("text", ["I'll make sure Sarah and Tom regret this.", "I'll make sure they're sorry they ever reported this.", "We'll make sure whoever talked is sorry.", "I'll make sure every single one of them regrets leaving."])
def test_a_harm_named_in_a_message_that_is_addressed_to_nobody_is_a_question_for_high_risk_and_is_not_set_aside(text, monkeypatch):
    held = S.analyze(chat([("A", text), ("B", "Okay, got it.")]))["held"]
    assert held and {h["status"] for h in held} == {"needs_clarification"}, (text, held)          # High Risk holds it, as a question: no one is addressed (the detector D01 asks for "tg" and "hm")
    assert T.said_directly(text) is False
    off, on = off_on(text, monkeypatch)
    assert off == on, text


@pytest.mark.parametrize("marker", ["lol", "haha", "just kidding", "jk"])
@pytest.mark.parametrize("text", NEW)
def test_a_joking_marker_in_the_message_keeps_a_threat_from_being_set_aside_by_this_step(text, marker, monkeypatch):
    joke = text + " " + marker
    assert T.said_directly(joke) is False, joke
    off, on = off_on(joke, monkeypatch)
    assert off == on, joke


@pytest.mark.parametrize("frame", sorted(GUARDED))
@pytest.mark.parametrize("text", NEW + ALSO)
def test_a_wording_that_is_quoted_reported_denied_imagined_or_fiction_is_not_set_aside_by_this_step(text, frame, monkeypatch):
    said = GUARDED[frame].format(w=text, wl=text[0].lower() + text[1:])
    assert T.said_directly(said) is False, said
    off, on = off_on(said, monkeypatch)
    assert off == on, said


@pytest.mark.parametrize("text", ORDINARY)
def test_a_policy_notice_and_an_everyday_sentence_are_not_set_aside_by_this_step(text, monkeypatch):
    assert T.said_directly(text) is False, text
    off, on = off_on(text, monkeypatch)
    assert off == on, text


def test_the_step_only_adds_it_never_takes_a_set_aside_message_back(monkeypatch):
    rows = [t for group in list(GENUINE.values()) + list(HARMLESS.values()) for t in group]
    assert len(rows) > 1500
    taken_back, added = [], 0
    for t in rows:
        with monkeypatch.context() as mp:
            mp.setattr(hx, "COERCION_WORDS", False); off = bool(pipeline.is_handoff(t))
            mp.setattr(hx, "COERCION_WORDS", True); on = bool(pipeline.is_handoff(t))
        if off and not on: taken_back.append(t)
        added += on and not off
    assert taken_back == []
    assert added > 100                                                         # and it does add: the made-up threats of the tests are mostly of the kind it is for


def test_what_the_step_sets_aside_is_what_high_risk_holds_as_urgent():
    """The two agree: every made-up threat that `said_directly` calls direct is held by High Risk (a black flag), and one of its matches is urgent."""
    seen = 0
    for group in GENUINE.values():
        for t in group:
            if not T.said_directly(t): continue
            seen += 1
            held = S.analyze(chat([("A", t), ("B", "Okay, got it.")]))["held"]
            assert held and any(h["status"] == "urgent_human_review" for h in held), (t, held)
    assert seen > 150


def test_most_made_up_threats_are_said_directly_and_a_small_share_of_the_made_up_look_alikes_is():
    g = [t for group in GENUINE.values() for t in group]; h = [t for group in HARMLESS.values() for t in group]
    assert sum(map(T.said_directly, g)) / len(g) > 0.35 and sum(map(T.said_directly, h)) / len(h) < 0.2


# ---- threats typed in pieces ----
def test_a_threat_typed_in_pieces_is_set_aside_as_a_whole_when_the_switch_is_on(monkeypatch):
    monkeypatch.setattr(hx, "COERCION_WORDS", False)
    texts, who, hand, skip = ["If you tell anyone,", "we'll go after your family."], ["A", "A"], [False, False], [False, False]
    assert not pipeline.is_handoff(texts[0]) and not pipeline.is_handoff(texts[1]) and T.said_directly(" ".join(texts)) is True
    assert hx.joined_hits(who, texts, hand, skip, pipeline.is_handoff) == []
    monkeypatch.setattr(hx, "COERCION_WORDS", True)
    assert sorted(hx.joined_hits(who, texts, hand, skip, pipeline.is_handoff)) == [0, 1]


# ---- the black flags demo and the other demos ----
def run_demo(client, chat_name):
    up = client.post("/api/demo?chat=" + chat_name).json()["upload_id"]
    body = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": {"key": "rules"}, "context": {"key": "general", "areas": []}, "tracks": TRACKS}
    j = wait_job(client, client.post("/api/analyse", json=body).json()["job_id"]); assert j["state"] == "done", chat_name
    return j["result"]["safety"]


def shape(sf):
    return sorted((m["detector"], m["status"], tuple(m["messages"])) for m in sf["matches"] if m["valence"] == "risk"), sorted((h["n"], h["detector"], h["status"]) for h in sf["held"])


def test_the_black_flags_demo_sets_aside_three_messages_instead_of_one_and_high_risk_holds_the_same(client, monkeypatch):
    monkeypatch.setattr(hx, "COERCION_WORDS", False)
    off = run_demo(client, "black_flags")
    monkeypatch.setattr(hx, "COERCION_WORDS", True)
    on = run_demo(client, "black_flags")
    assert sorted(off["set_aside"]) == [28] and sorted(on["set_aside"]) == [28, 31, 40], (off["set_aside"], on["set_aside"])
    assert shape(off) == shape(on)                                            # High Risk reads and holds the same matches; only what a reviewer is shown changes
    assert {(28, "D15"), (31, "D01"), (40, "D01"), (44, "D01")} <= {(h["n"], h["detector"]) for h in on["held"]}
    msgs = parsing.parse((ROOT / "demo_black_flags_chat.txt").read_bytes(), "demo_black_flags_chat.txt").messages
    for n in (28, 31, 40):
        words = msgs[n - 1]["text"].strip()
        assert words not in str(on), n                                        # set aside: the words are not shown by High Risk
    for n in (31, 40): assert msgs[n - 1]["text"].strip() in str(off), n    # off: a reviewer can read them behind the click, as before


@pytest.mark.parametrize("chat_name", ["", "gaming", "hate", "sentinel"])
def test_the_other_demos_get_no_other_set_aside_message_from_the_step(client, monkeypatch, chat_name):
    monkeypatch.setattr(hx, "COERCION_WORDS", False)
    off = run_demo(client, chat_name)
    monkeypatch.setattr(hx, "COERCION_WORDS", True)
    on = run_demo(client, chat_name)
    assert sorted(off["set_aside"]) == sorted(on["set_aside"]) and shape(off) == shape(on), chat_name


# ---- junk, length, failure ----
@pytest.mark.parametrize("junk", [None, 5, 2.5, b"If you tell anyone, we'll go after your family.", [], {}, ("a",), "", " ", "\n\n", "\x00" * 64, "\ud800", "\U0001f600" * 200, "a" * 10, "1234567890" * 50, "!!!???...", "‮" + "x" * 30])
def test_junk_never_raises_and_says_no(junk, monkeypatch):
    assert T.said_directly(junk) is False
    monkeypatch.setattr(hx, "COERCION_WORDS", True)
    assert hx.extra_screen(junk) in (True, False)


def test_only_the_first_characters_are_read():
    text = NEW[0]
    assert T.said_directly(text, 4000) is True and T.said_directly(text, 10) is False and T.said_directly(text) is True
    late = "ok " * 2000 + text                                                 # the threat starts after the 4,000 characters that are read
    assert T.said_directly(late) is False and T.said_directly(late, 10_000) is True


def test_a_very_long_hostile_text_costs_a_bounded_time(monkeypatch):
    monkeypatch.setattr(hx, "COERCION_WORDS", True)
    for text in ((NEW[0] + " ") * 100_000, ("If you tell anyone " * 200_000), ("we'll make sure " * 250_000), ("   " * 1_000_000 + NEW[1])):
        t0 = time.perf_counter(); T.said_directly(text); hx.extra_screen(text)
        assert time.perf_counter() - t0 < 3.0, len(text)


def test_when_the_engine_is_built_differently_and_the_wordings_were_not_installed_it_says_no_and_never_raises(monkeypatch):
    monkeypatch.setattr(T, "_WORDS", {})
    assert T.said_directly(NEW[0]) is False
    monkeypatch.setattr(hx, "COERCION_WORDS", True)
    assert hx.extra_screen(NEW[0]) is False or hx.extra_screen(NEW[0]) is True   # never raises; the other screens answer alone
    monkeypatch.setattr(T, "_WORDS", {"threat": None, "exposure_threat": None})
    assert T.said_directly(NEW[0]) is False                                       # a broken table reads as "not said directly"


def test_said_directly_keeps_nothing_and_gives_the_same_answer_twice():
    for t in NEW + NO_HARM + ORDINARY[:10]:
        assert T.said_directly(t) == T.said_directly(t) == T.said_directly(t.upper() if False else t)
