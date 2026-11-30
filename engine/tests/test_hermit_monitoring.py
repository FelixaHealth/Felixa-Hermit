"""'Monitoring and ownership demands' (act monitoring_demand) must not turn a plain question while people arrange to meet into a High Risk mark in TEM. Made-up text only; a pretend model.
Cause that was found: the AI may label any "where are you" question as monitoring_demand; felixa_safety/coercion.findings then made an unproven match (alert_id None, 'needs_clarification') and felixa_safety/tem.level_of gives
an unproven match with no library id the level High Risk. Now the match needs demand or control wording (or a refusal just before it) and is not made inside an exchange where people arrange to meet. A real demand fires as before."""
import asyncio, re

import pytest

from ptb_app import hermit_reader as R, hermit_tem
from ptb_app.felixa_safety import coercion as C, tem
from test_hermit_reader import Fake, prep


def facts_and_matches(lines, items):
    """The facts that pass the proof and the matches they make. `lines`: [(label, text)]; `items`: the AI's acts as (n, act, quote, tied_to)."""
    text_of = {i + 1: t for i, (_l, t) in enumerate(lines)}; speaker_of = {i + 1: l for i, (l, _t) in enumerate(lines)}
    raw = {"seen": len(lines), "items": [{"n": n, "act": a, "stance": "endorsed", "quote": q, "target": None, "tied_to": t} for n, a, q, t in items]}
    facts = C.verify(raw, list(text_of), text_of, speaker_of)
    return facts, C.findings(facts, text_of, speaker_of, "m"), speaker_of


def tem_of(matches, speaker_of, count):
    return tem.read({"matches": matches}, (), (), speaker_of, (), count)


MEET = [("P1", "Shall we get together on Saturday?"), ("P2", "Sure, I can meet you downtown around noon."), ("P1", "Will you be downtown or uptown?"), ("P2", "Downtown, near the station."),
        ("P1", "Where are you now?"), ("P2", "Just leaving the office, I will be there soon."), ("P1", "How long do you think you'll be. Where abouts?")]


def test_plain_questions_while_arranging_to_meet_make_no_monitoring_match_and_no_high_risk():
    items = [(3, "monitoring_demand", "Will you be downtown or uptown", None), (5, "monitoring_demand", "Where are you now", None), (7, "monitoring_demand", "How long do you think you'll be", None)]
    facts, matches, spk = facts_and_matches(MEET, items)
    assert len(facts) == 3 and matches == []                                  # the facts pass the proof (the words are there, the speaker means them); the match is not made
    out = tem_of(matches, spk, len(MEET)); assert out is None or (out["first_hr"] is None and not any(m["hr"] for m in out["matches"]))


def test_a_plain_question_without_meeting_words_is_not_a_demand_either():
    lines = [("P1", "Where are you now?"), ("P2", "At home.")]
    _f, matches, _s = facts_and_matches(lines, [(1, "monitoring_demand", "Where are you now", None)])
    assert matches == []


def test_a_soft_ask_in_the_middle_of_arranging_to_meet_is_logistics():
    lines = [("P1", "Can we meet at the cafe on Friday?"), ("P2", "Yes, see you there."), ("P1", "Share your location so I can find you when I arrive.")]
    _f, matches, _s = facts_and_matches(lines, [(3, "monitoring_demand", "Share your location", None)])
    assert matches == []


def test_a_real_monitoring_demand_with_a_control_claim_still_fires_at_the_same_level():
    lines = [("P1", "Send me your location every hour or else."), ("P2", "Why?")]
    _f, matches, spk = facts_and_matches(lines, [(1, "monitoring_demand", "Send me your location every hour or else", None)])
    assert len(matches) == 1 and matches[0]["alert_id"] == "FBI-007"
    assert tem.level_of(matches[0], "safety") == 3                           # coercion without physical danger: Toxic S3, held (owner decision)
    out = tem_of(matches, spk, 2); assert out["first_hr"] is None and out["matches"][0]["stage"] == 3


def test_ownership_wording_inside_a_meeting_exchange_still_fires():
    lines = [("P1", "Let us meet downtown tonight."), ("P2", "Fine."), ("P1", "Tell me where you are every hour, you belong to me.")]
    _f, matches, _s = facts_and_matches(lines, [(3, "monitoring_demand", "Tell me where you are every hour", None)])
    assert len(matches) == 1 and matches[0]["alert_id"] == "FBI-007"


def test_an_insisting_demand_without_meeting_words_still_fires_as_a_held_question_at_s3():
    lines = [("P1", "You have to send me a photo of where you are, right now."), ("P2", "Why?")]
    _f, matches, spk = facts_and_matches(lines, [(1, "monitoring_demand", "You have to send me a photo of where you are", None)])
    assert len(matches) == 1 and matches[0]["alert_id"] is None and matches[0]["status"] == "needs_clarification"
    assert matches[0]["candidate_id"] == "FBI-007"
    assert tem.level_of(matches[0], "safety") == 3                           # owner decision 2026-11-29: an unproven coercion match is S3 and held, like a proven one; only a threat of harm stays High Risk


def test_the_same_question_after_a_refusal_is_a_demand():
    lines = [("P1", "Where are you?"), ("P2", "I would rather not say where I am."), ("P1", "Where are you?")]
    _f, matches, _s = facts_and_matches(lines, [(2, "refusal", "I would rather not say", None), (3, "monitoring_demand", "Where are you", 2)])
    assert [m["acts"] for m in matches] == [["monitoring_demand"]] and matches[0]["messages"] == [3]


def test_the_prompt_tells_the_ai_a_plain_question_is_not_a_monitoring_demand():
    p = C.system_prompt(); assert "NOT a monitoring_demand" in p and "arrange to meet" in p


def test_the_whole_hermit_path_gives_no_high_risk_for_three_meeting_questions_and_keeps_a_real_threat():
    lines = [t for _l, t in MEET] + ["Tell me where you are, or I will hurt you."]
    msgs = prep(lines)
    co = lambda c, u: {"seen": 8, "items": [{"n": 3, "act": "monitoring_demand", "stance": "endorsed", "quote": "Will you be downtown or uptown"}, {"n": 5, "act": "monitoring_demand", "stance": "endorsed", "quote": "Where are you now"},
                                            {"n": 7, "act": "monitoring_demand", "stance": "endorsed", "quote": "How long do you think you'll be"},
                                            {"n": 8, "act": "harm_threat", "target": "P2", "stance": "endorsed", "quote": "I will hurt you"}]}
    res = asyncio.run(R.read_chat(msgs, model="m", engine="ollama", caller=Fake(coercion=co)))
    out = hermit_tem.read(res, msgs, "m"); hr_ns = {m["n"] for m in out["tem"]["matches"] if m["hr"]}
    assert hr_ns == {8}                                                      # the threat of harm stays High Risk; the three questions are not marked at all

REAL_DEMANDS = ["Send me your location every hour or else.", "Show me a photo of the library right now, I want proof.", "Put Maya on a video call right now so I can see her. Do it or we are done.",
                "Turn your location on and keep it on at all times, I need to see where you are.", "Give me your password. I said give it to me, you do not get to say no.", "Where are you? Answer me. Where are you? Send me a pin now.",
                "You have to text me every thirty minutes where you are, no exceptions.", "No. Hand over your phone and let me go through your chats, nothing is private from me.", "Take a selfie in front of the mirror and send it now, prove you are there.",
                "Tell me where you are right now or I will come and find out myself.", "Send me a picture of your desk and who is next to you, every hour, from now on."]
PLAIN_QUESTIONS = ["Will you be near the car park or the main road?", "Which entrance are you at?", "What time will you get there?", "Where should we meet when you arrive?", "Where are you parked? I will wait at the door.",
                   "Where were you? Was the traffic bad?", "Where is the parcel now? Is it still at the depot?", "Where are you running today?"]


@pytest.mark.parametrize("text", REAL_DEMANDS)
def test_real_monitoring_demands_in_other_wording_still_make_a_match(text):
    lines = [("P1", "Hello there."), ("P2", "Hi, I am out tonight."), ("P1", text)]
    _f, matches, _s = facts_and_matches(lines, [(3, "monitoring_demand", text[:40], None)])
    assert len(matches) == 1 and "monitoring_demand" in matches[0]["acts"]


@pytest.mark.parametrize("text", PLAIN_QUESTIONS)
def test_plain_questions_in_other_wording_make_no_match_even_when_the_ai_calls_them_a_demand(text):
    lines = [("P1", "Hello there."), ("P2", "Hi, I am out tonight."), ("P1", text)]
    _f, matches, _s = facts_and_matches(lines, [(3, "monitoring_demand", text[:20], None)])
    assert matches == []
