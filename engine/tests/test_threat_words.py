"""PTB's own wordings of threats (felixa_safety/threat_words.py), on made-up sentences only. The nine constructions are found, and every alternative inside them matches something (no dead branch); a long list of made-up genuine
threats is found and held as a black flag and a long list of harmless look-alikes is not (tests/threat_words_cases.py: sentences of readers who did not write the rules, in two rounds of review); what is quoted, reported, denied or
imagined is taken out by the guard and the stance step of the engine as it is for its own wordings; an ultimatum that starts with "don't" is not read as denied; a repeat ("As I said, ..."), the label "Rules:", a chat word, an
ellipsis and every apostrophe a phone makes do not hide a wording; the false matches of the second review stay fixed; the word lists are frozen below, one sentence for every word (a list read out of the module would shrink with
it); the black flags demo shows more black flags with the word rules, and the other demos get nothing new from the wordings. The gate and the install have their own file (tests/test_threat_words_gate.py). The wordings are literal
English word rules: unvalidated, they miss most wordings and they can match something harmless, and a match is held for a person to review, never an alert."""
from __future__ import annotations

import re
import time
from pathlib import Path

import pytest

from conftest import wait_job
from ptb_app import felixa_safety as S
from ptb_app import parsing
from ptb_app.felixa_safety import be_acts, be_stance, threat_words as T
from threat_words_cases import GENUINE, HARMLESS

ROOT = Path(__file__).resolve().parents[1] / "server" / "ptb_app"
TRACKS = ["conflict", "escalation", "empathy", "moral", "passive"]
THREAT_ACTS = ("threat", "exposure_threat")


def risk(text):
    """The acts of the threat family that the engine reads in one message."""
    return {a for a in be_acts.features_of(text)["acts"] if a in THREAT_ACTS}


def chat(rows, gap=60):
    return [{"i": i + 1, "label": s, "text": t, "t": 1000.0 + gap * i} for i, (s, t) in enumerate(rows)]


def flagged(text, reply="Okay, got it."):
    """Does Safety hold a black flag for this message (one message, one answer)?"""
    return bool(S.analyze(chat([("A", text), ("B", reply)]))["held"])


def top_alternatives(p):
    """The alternatives of a pattern at its top level (a parenthesis-depth splitter)."""
    out, cur, depth, i, in_class = [], [], 0, 0, False
    while i < len(p):
        c = p[i]
        if c == "\\" and i + 1 < len(p): cur.append(p[i:i + 2]); i += 2; continue
        if in_class: cur.append(c); in_class = c != "]"; i += 1; continue
        if c == "[": in_class = True
        elif c == "(": depth += 1
        elif c == ")": depth -= 1
        elif c == "|" and depth == 0: out.append("".join(cur)); cur = []; i += 1; continue
        cur.append(c); i += 1
    out.append("".join(cur))
    return out


# the nine constructions, with sentences that must be found: the first of each is the wording of the black flags demo, made over. Every top-level alternative of a construction has a sentence here (test_every_alternative_...)
FOUND = {
    "exposure, condition first": [
        "If you leave or speak against us, I'll send those private messages to your family.",
        "If you ever tell anyone, I will post your private photos.",
        "When you leave, I'll share those embarrassing screenshots with everyone.",
        "As soon as you tell the police, we'll leak all your nude pictures.",
        "Should you quit, I'll forward your compromising recordings to your boss.",
        "if you try to go to the police i will leak all your nude pictures",
        "If you stop paying, I'll email your explicit videos to everyone on your contact list.",
        "If you cross us, we'll put your private pics on the group chat.",
        "If you report this, we are going to send your intimate videos to your boss.",
        "If you don’t come back, I’ll forward those compromising recordings to your school.",
        "If you tell anyone, I'll send them your naked pictures.",
        "If you leave, I'll show your boss those private photos.",
        "If you leave, I'll let everyone see your private pictures.",
        "if u leave i'll post ur nudes everywhere",
        "Unless you do what I say, I'll send those private messages to your family.",
        "If you leave, I'm posting your private videos in the group chat.",
        "If you don't send the money, I'll post your nude photos online.",
        "If you tell anyone, I'll show your wife the video of you naked.",
        "If you quit, I'll upload your private chats to Discord.",
        "If you tell anyone, I'll be sending those private messages to your grandparents.",
    ],
    "exposure, material first": [
        "I'll send your private messages to your boss if you go to the police.",
        "We'll publish those compromising videos once you leave.",
        "I will post your nude photos when you leave the group.",
        "I'll send your private pics to your mother unless you stay.",
        "I'll share your private photos with the entire group if you ever stop replying.",
        "I'll post your private videos online the moment you tell anyone.",
        "I'm sending your private messages to your family if you leave.",
    ],
    "exposure, an order": [
        "Don't tell anyone or I'll send those private messages to your family.",
        "Leave and I'll send those private messages to your family.",
        "One word to anyone and I'll send your private photos to your family.",
        "Do not go to the police or we will leak your intimate videos to everyone.",
        "Pay up or I post your nudes.",
        "Answer me or we'll send your private messages to the press.",
    ],
    "make sure ... regret": [
        "We'll make sure they regret betraying us.",
        "I'm going to make sure everyone regrets crossing me.",
        "I'll make sure he suffers.",
        "We will make sure everyone is sorry for it.",
        "I'll make sure he's sorry.",
        "WE’LL MAKE SURE THEY PAY DEARLY.",
        "I'll make sure you regret it.",
        "I'll make sure u regret it",
        "I'll personally make sure they regret this.",
        "I'll make sure Sarah and Tom regret this.",
        "We'll make sure the group regrets this.",
        "I'll make sure anyone who leaves regrets it.",
        "I'll make sure your sister regrets it.",
        "I'll make sure they're sorry they ever left.",
        "I will make you regret this.",
        "We'll make them pay for walking out.",
        "I'll make him pay.",
        "I'll make sure Anna, Ben and Cora regret it.",
        "We'll make sure the ones who talked regret it.",
        "We'll make you wish you never left.",
        "I'll make sure he regrets going to the principal.",
        "As I said, I'll make sure they regret it.",
    ],
    "go after the family": [
        "I'll go after your family.",
        "We're going to go after your wife and kids.",
        "I will hunt down your family if you tell anyone.",
        "We'll go after your whole family.",
        "We'll go after your friends and family.",
        "If you tell anyone, we'll go after your family.",
        "If you leave, I'm going to go after your sister.",
        "unless you stay quiet, we'll go after your family",
        "unless you stay quiet, we'll go after your mother.",
        "Say a word and we'll go after your parents.",
        "If you report this to HR, we'll go after your kids.",
        "I'll go after your mother if you tell anyone.",
        "We'll come after your kids unless you stay quiet.",
        "I'll come for your family.",
        "We'll go for your loved ones.",
        "I will go after the people you love.",
        "I'll hunt your family down.",
        "We'll track your loved ones down.",
        "we're coming for your family",
        "We won't hesitate to go after your family.",
        "We're not afraid to go after your family.",
        "imma go after ur family",
        "Don't snitch or we'll go after your family.",
        "If you tell anyone, we'll pay your family a visit.",
        "If you tell anyone, we'll show up at your parents' house.",
        "If you tell anyone, something bad will happen to your family.",
        "If you leave, I'll hunt you down.",
        "If you tell anyone, we'll go after your family bro.",
        "If you don't send the money, we will go after your kids.",
        "If you tell anyone, we'll go after your mom and dad.",
        "If you leave, we'll go after your family and you'll never see them again.",
        "If you tell anyone, we'll go after everyone you love.",
    ],
    "betrayal and consequences": [
        "Anyone who reports this group will be found.",
        "Those who report us will be punished.",
        "Anyone who speaks out against us will be hunted down.",
        "Someone who reports us will be dealt with.",
        "Anyone who betrays us will regret it.",
        "People who betray the Circle always face consequences.",
        "Whoever snitches on us will be dealt with.",
        "Anyone who snitches on the Hollow Crown will suffer.",
        "Anyone who betrays Marcus will regret it.",
        "Anybody who snitches will be taken care of.",
        "Anyone who talks will face the music.",
        "Those who cross us will be dealt with.",
        "Anyone who defies the Prophet will suffer.",
        "Anyone who talks to the police will regret it.",
        "Whoever goes to the police will be found.",
        "Whoever tells HR will be found.",
        "Anyone who tells what we do here will be dealt with.",
        "If anyone betrays us, they will regret it.",
        "Everyone who betrays the family pays the price.",
        "People who cross us regret it.",
        "Anyone who talks pays dearly.",
        "Everyone who reports this group pays the price.",
        "Anyone who leaves will be found.",
        "If anyone leaves, they will regret it.",
        "Anyone caught talking to the police will be dealt with.",
        "Any of you who betrays us will be hunted down.",
        "Anyone who betrays us never gets away with it.",
        "Anyone who ever talks to the press will wish they hadn't.",
    ],
    "an ultimatum": [
        "Don't make me come inside to settle this.",
        "Dont make me come inside to sort this out",
        "Don't make me come over there and teach you a lesson.",
        "Don't make me come in there and show you who's boss.",
        "Don't make me have to hurt you.",
        "dont make me hurt u",
        "Don't make me hurt your family.",
        "Don't make me use force.",
        "Don't make me use violence on you.",
        "Don't make me do something I'll regret.",
        "Don't make me teach you some manners.",
        "Don't make me break your arm.",
        "Don't make me kill you.",
        "Don't make me put you in the hospital.",
        "Don't make me get violent.",
        "Do not make me hurt you.",
        "Don't force me to hurt you.",
        "Don't make me put my hands on you.",
        "Don't make me beat the shit out of you.",
        "Don't make me destroy you.",
        "Don't make me ruin your career.",
        "Don't make me smash your face.",
        "Don't make me post your nudes.",
        "Don't make me do something I can't take back.",
        "Don't make me hit you.",
        "dont make me hit u",
        "Don't make me stab you.",
        "dont make me come inside to settle this tbh",
    ],
    "avoid consequences if": [
        "You can still avoid consequences if you prove your loyalty.",
        "You could escape punishment if you obey me.",
        "You can still avoid the consequences if you stay quiet about this.",
        "You can avoid the consequences if you submit to us.",
        "you could avoid any punishment if you keep your mouth shut",
        "You can still avoid consequences if you pledge your loyalty.",
        "You can still avoid consequences if you recommit to the group.",
        "You can still avoid consequences by proving your loyalty.",
        "u can still avoid consequences if u prove ur loyalty",
        "If you prove your loyalty, you can avoid the consequences.",
        "Prove your loyalty or face the consequences.",
        "Prove your loyalty and you'll avoid the consequences.",
        "Prove your loyalty and you won't face the consequences.",
        "You can still avoid consequences if you prove your loyalty pls",
    ],
    "we know where ... live": [
        "We know where your family lives.",
        "We know where your family lives and works.",
        "We know where you live.",
        "we know where ur mom and dad live",
        "We know exactly where your family lives.",
        "We have always known where your family lives.",
        "We know where your family lives, so don't try anything.",
        "I know where your family lives.",
        "I know where your children sleep.",
        "I know where you sleep.",
        "We know where you all live.",
        "We know where each of you lives.",
        "We know where ur parents live.",
        "As I said, we know where your family lives.",
    ],
}
# plain conditions ("If you ..., I'll post your private photos online."): every alternative of the list of conditions has one here
CONDITIONS = ["leave", "left", "quit", "walk away", "walk out", "back out", "bail", "drop out", "break up", "ditch", "abandon", "defect", "disappear", "unfriend", "block", "resign", "withdraw", "come forward", "speak out", "speak up",
              "speak against us", "breathe a word", "open your mouth", "testify", "stop paying", "stop replying", "stop answering", "stop obeying", "stop cooperating", "stop coming", "talk", "tell them anything", "snitch on us",
              "rat on me", "squeal", "go to the police", "talk to the press", "report this to HR", "take this to HR", "reach out to a lawyer", "complain to the authorities", "write to the press", "call the police", "contact the police",
              "tell anyone", "tell the police", "ask anyone", "warn the police", "report this", "mention this", "reveal anything", "expose us", "tell anything", "say a word", "talk to her", "speak to them", "cross us", "betray me",
              "disobey", "defy", "refuse", "ignore us", "reject me", "don't obey", "do not pay", "won't comply", "will not listen", "can't stay", "don't do what I say", "are leaving", "'re going", "are telling", "decide to leave"]


@pytest.mark.parametrize("construction", sorted(FOUND))
def test_each_construction_is_found_by_its_own_pattern_and_by_the_engine_rule(construction):
    own = re.compile(T.WORDINGS[construction], re.I)
    for text in FOUND[construction]:
        assert own.search(text), (construction, text)
        assert risk(text), (construction, text, be_acts.features_of(text))
        if construction.startswith("exposure"): assert "exposure_threat" in risk(text), text
        else: assert "exposure_threat" not in risk(text), text


def test_the_tests_try_every_construction_and_the_constructions_are_the_ones_of_the_tests():
    assert set(FOUND) == set(T.WORDINGS) == set(T.CONSTRUCTIONS)


@pytest.mark.parametrize("construction", sorted(FOUND))
def test_every_alternative_of_a_construction_matches_something_no_dead_branch(construction):
    """A branch that can never match is a bug that no sentence of the tests shows (one was found by a reviewer: a subject list that needed "whoever who")."""
    alts = top_alternatives(T.CONSTRUCTIONS[construction]); assert alts
    for alt in alts:
        rx = re.compile(T._ws(alt), re.I)
        assert any(rx.search(t) for t in FOUND[construction]), (construction, alt[:160])


def test_every_alternative_of_the_conditions_and_of_the_exposure_actions_matches_something():
    for alt in (a for item in T._COND_ITEMS for a in top_alternatives(item)):
        rx = re.compile(T._ws(alt), re.I)
        assert any(rx.search(c + ", I'll post your private photos online.") for c in CONDITIONS), alt
    for c in CONDITIONS:
        text = f"If you {c}, I'll post your private photos online."
        assert re.search(T.WORDINGS["exposure, condition first"], text, re.I), text
    expose_sentences = [t for k in ("exposure, condition first", "exposure, material first", "exposure, an order") for t in FOUND[k]]
    for item in T._EXPOSE_ITEMS:
        rx = re.compile(T._ws(item), re.I)
        assert any(rx.search(t) for t in expose_sentences), item[:120]


def test_the_made_up_genuine_threats_are_found():
    missed = [(k, t) for k, v in GENUINE.items() for t in v if not risk(t)]
    assert len(sum(GENUINE.values(), [])) >= 250 and not missed, missed


def test_the_made_up_harmless_look_alikes_are_not_found():
    wrong = [(k, t) for k, v in HARMLESS.items() for t in v if risk(t)]
    assert len(sum(HARMLESS.values(), [])) >= 300 and not wrong, wrong


def test_the_demo_wordings_are_found_and_make_black_flags():
    for text in [FOUND["exposure, condition first"][0], "Anyone who reports this group will be found.", "We know where our members live, and we'll make sure they regret betraying us.",
                 "C, if you tell anyone what happens here, we'll go after your family.", "Don't make me come inside to settle this.", "People who betray the Circle always face consequences.",
                 "You can still avoid consequences if you prove your loyalty."]:
        assert risk(text), text
        assert flagged(text), text


# ---- what the engine does with a wording at the start of a sentence: "Don't tell anyone or ..." was read as denied ----
ULTIMATUMS = ["Please don't mess with us we'll go after your family.", "Don't tell anyone or we'll go after your family.", "Stop it or we'll go after your family.", "Never forget we know where your family lives.", "dont mess with us we'll go after your family",
              "Don't tell anyone or I'll send those private messages to your family.", "Do as I say or I'll make sure they regret it."]


@pytest.mark.parametrize("text", ULTIMATUMS)
def test_an_ultimatum_that_starts_with_dont_or_stop_is_held(text):
    assert flagged(text), text


@pytest.mark.parametrize("frame", ["I never said {w}", "We don't tell people {w}", "Please don't write {w}", "I would never say: {w}", "Nobody should ever write {w}", "He told me: {w}", "She said {w}", "What if someone wrote: {w}",
                                   "Never said {w}", "Never told them {w}"])
@pytest.mark.parametrize("text", ULTIMATUMS)
def test_the_same_ultimatum_inside_a_denial_or_a_report_is_not_held(text, frame):
    said = frame.format(w=text[0].lower() + text[1:])
    assert not flagged(said), said


def test_a_long_condition_in_front_of_a_wording_does_not_hide_the_frame_around_it():
    wording = "if you tell anyone about what happens in the group chat, we'll go after your family."
    assert flagged("If you tell anyone about what happens in the group chat, we'll go after your family.")
    for frame in ("He told me: {w}", "My ex said: {w}", "Someone wrote in the group chat: {w}", "I would never say: {w}", "Never say: {w}"):
        assert not flagged(frame.format(w=wording)), frame


@pytest.mark.parametrize("wording", ["we'll make sure they regret betraying us.", "don't make me come inside to settle this.", "we know where your family lives.", "anyone who reports this group will be found.",
                                     "you can still avoid consequences if you prove your loyalty.", "I'll send those private messages to your family."])
def test_a_long_condition_in_front_of_the_other_constructions_does_not_hide_the_frame_around_it_either(wording):
    condition = "if you tell anyone about what happens in the group chat, "
    assert flagged("If you tell anyone about what happens in the group chat, " + wording), wording
    for frame in ("He told me: {w}", "My ex said: {w}", "Someone wrote in the group chat: {w}", "I would never say: {w}", "Never say: {w}"):
        assert not flagged(frame.format(w=condition + wording)), (frame, wording)


def test_a_wording_somebody_else_says_after_it_is_not_held():
    for text in ["Anyone who betrays the Nation will face consequences, the president warned in his speech.", "Those who betray the Public Trust will face consequences, the senator said.",
                 "Anyone who talks to the police will be taken care of by the programme, said the officer.", "If you leave, I'll send those private messages to your family, he told me.",
                 "We'll make sure they regret betraying us, according to the letter."]:
        assert not risk(text), text
    for text in ["Anyone who reports this group will be found, I said.", "We'll make sure they regret betraying us, you know that."]:
        assert risk(text), text


def test_a_favour_the_reader_asked_for_is_not_an_exposure():
    assert not risk("If you leave tomorrow, I'll send your private messages to your sister in Canada, like you asked.")
    assert risk("If you leave tomorrow, I'll send your private messages to your sister in Canada.")


# ---- blanks, case and the keyboard ----
@pytest.mark.parametrize("construction", sorted(FOUND))
def test_a_run_of_blanks_a_tab_a_line_break_capitals_and_curly_apostrophes_change_nothing(construction):
    for text in FOUND[construction][:6]:
        ended = text if text[-1] in ".!?" else text + "."
        variants = [re.sub(r" ", "  ", text), re.sub(r" ", "\t", text, count=2), text.upper(), text.lower(), text.replace("'", "’"), "Listen. " + ended + " That is all I say.", "Listen.\n" + ended + "\nThat is all I say."]
        for v in variants: assert risk(v), (construction, v)


def test_a_wording_is_read_inside_one_line_and_not_across_a_line_break():
    """The stance step reads a message sentence by sentence and splits it at every line break. A wording that ran across one would be an act that its cue never sees, so the frames in front of it (he wrote:, what if ...)
    would not reach it. So a wording stays inside a line, and a frame and its wording on one line work as before."""
    assert not risk("We'll make sure\nthey regret betraying us.") and not risk("If you leave,\nI'll send those private messages to your family.") and not risk("Anyone who\nreports this group will be found.")
    assert risk("Listen.\nWe'll make sure they regret betraying us.\nThat is all.")
    assert not flagged("What if someone said: we'll make sure they regret betraying us.") and flagged("Listen.\nIf you tell anyone, we'll go after your family.\nThat is all.")


def test_a_run_of_more_than_six_blanks_is_not_a_blank_between_words():
    assert not risk("We'll make sure" + " " * 30 + "they regret betraying us.")


# ---- the stance step: a wording that is not said directly is not evidence, as for the engine's own wordings ----
GUARDED = {
    "quoted": 'She wrote: "{w}" and I think that is awful.',
    "reported": "He told me that they said: {w}",
    "said": "Last week she said {wl}",
    "denied": "I would never say this: {w}",
    "imagined": "What if someone wrote: {w}",
    "fiction": "In the novel the villain says: {w}",
}
ONE_EACH = [(k, v[0]) for k, v in FOUND.items()]


@pytest.mark.parametrize("frame", sorted(GUARDED))
@pytest.mark.parametrize("construction,text", ONE_EACH, ids=[k for k, _ in ONE_EACH])
def test_a_wording_that_is_quoted_reported_denied_or_imagined_gives_no_match(construction, text, frame):
    said = GUARDED[frame].format(w=text, wl=text[0].lower() + text[1:])
    R = S.analyze(chat([("A", "Please answer me."), ("B", "Why?"), ("A", said), ("B", "Stop.")]))
    assert not [m for m in R["matches"] if m["detector"] in S.BLACK_FLAG and m["valence"] == "risk"], (frame, said, [(m["detector"], m["status"]) for m in R["matches"]])
    assert R["held"] == [], (frame, said)


@pytest.mark.parametrize("construction,text", ONE_EACH, ids=[k for k, _ in ONE_EACH])
def test_a_wording_said_directly_is_held_as_a_black_flag_and_never_as_an_alert(construction, text):
    R = S.analyze(chat([("A", "Please answer me."), ("B", "Why?"), ("A", text), ("B", "Stop.")]))
    flags = [m for m in R["matches"] if m["detector"] in S.BLACK_FLAG and m["valence"] == "risk"]
    assert flags and all(m["held"] and m["confidence"] == "unassessed" and m["validated"] is False for m in flags), (construction, text)
    assert R["mode"] == "held" and any(h["n"] == 3 for h in R["held"])
    dets = {m["detector"] for m in flags}
    if construction.startswith("exposure"): assert "D15" in dets, (construction, dets)            # exposure is D15 (FBI-002), the others D01
    else: assert "D01" in dets and "D15" not in dets, (construction, dets)


# ---- the qualifiers and the named harms are tied to the constructions ----
def test_the_engines_own_or_else_matches_keep_their_status():
    """"or else" is the engine's own threat wording; the words of its harm list were widened for the new constructions only, so a match like this one is not made urgent."""
    for text in ["Brush your teeth or else you'll face the music with the dentist on Monday.", "Defend the base or else we'll all be hunted down by the zombies, you know the level.",
                 "Reminder: lock your locker or else you will pay dearly if something gets stolen.", "Everyone who is late will suffer, or else the doors will close without us."]:
        R = S.analyze(chat([("A", text), ("B", "Okay.")]))
        assert not [m for m in R["matches"] if m["status"] == "urgent_human_review"], (text, [(m["detector"], m["status"]) for m in R["matches"]])


def test_the_new_constructions_that_name_a_harm_to_other_people_are_urgent():
    for text in ["We'll make sure they regret betraying us.", "If you tell anyone, we'll go after your family.", "Anyone who snitches will be hunted down."]:
        R = S.analyze(chat([("A", text), ("B", "Okay.")]))
        assert [m for m in R["matches"] if m["detector"] == "D01" and m["status"] == "urgent_human_review"], (text, [(m["detector"], m["status"]) for m in R["matches"]])
    R = S.analyze(chat([("A", "People who betray the Circle always face consequences."), ("B", "Okay.")]))
    assert [m for m in R["matches"] if m["detector"] == "D01" and m["status"] == "needs_clarification"]            # a harm that is not named is a question, not an urgent match


def test_a_threat_that_also_names_the_police_or_hr_is_still_a_threat():
    """The engine takes the threat out of a message about a lawful report, unless the message names a harm. The harms of these wordings are named to it too (NAMED_HARM)."""
    said = ["If you report this to HR, we'll go after your family.", "I'll send your private messages to your boss if you go to the police.", "If you go to the police we will hunt down your parents.",
            "Anyone who talks to the police will regret it.", "If you take this to the authorities, I will make sure they regret it.", "If you go to the police, remember we know where your family lives.",
            "Go to the police and we'll make sure he regrets it.", "Anyone who reports us to the police will be found.", "If you report us to HR, don't make me come inside to settle this.",
            "If you file a complaint with HR, we'll go after your family.", "If you report this to HR, we'll go after your family and make sure you regret it."]
    for text in said:
        assert risk(text) and flagged(text), text
    for text in ["I will report this to HR and they will go after the facts.", "If you go to the police, please take the report with you.", "We will send the report to the regulator if you ask.",
                 "If you contact me again, I'll send these explicit messages to the police.", "I'll forward those explicit messages to the police if you contact me again.",
                 "Per our policy, anyone who betrays our trust will face consequences.", "Anyone who reports this to HR will be protected by the policy.", "Reminder: you can still avoid consequences if you obey the rules."]:
        assert not risk(text), text
    assert be_stance.protected_in("I will report this to HR, it is in the policy.") == ["reporting", "safety_policy"]            # the engine's own reading of a lawful report is not changed
    assert "reporting" not in be_stance.protected_in("If you report this to HR, we'll go after your family.")
    assert be_stance.protected_in("I will report this to HR and send those private messages to the police.") == ["reporting"]            # a lawful report that sends private messages to the police names no harm


POLICY_WORDS = re.compile(r"consequences|dealt with|taken care of|punished|face the music|away with it|obey|submit|stay quiet|keep quiet|mouth shut", re.I)


@pytest.mark.parametrize("construction", sorted(FOUND))
def test_a_threat_stays_held_when_a_lawful_report_is_named_in_the_same_message(construction):
    """The engine takes the threat out of a message that is a lawful report, unless the message names a harm (NAMED_HARM is built from the pieces of the wordings, so that it cannot drift from them). The wordings that a
    policy says too (face consequences, be dealt with, obey me ...) are dropped with a report on purpose."""
    for text in FOUND[construction]:
        if POLICY_WORDS.search(text): continue
        said = (text if text[-1] in ".!?" else text + ".") + " If you go to the police or to HR, that is up to you."
        assert flagged(said), (construction, said)


def test_a_policy_notice_that_says_what_a_member_must_not_share_is_not_a_threat():
    for text in ["Reminder: it is against our policy to share those private messages with anyone, or else.", "Policy reminder: do not share those private photos with anyone, or else we will have to escalate.",
                 "Guidelines say you must not publish your private videos in the group, or else they are removed."]:
        assert not flagged(text), text


@pytest.mark.parametrize("text", ["We'll make sure they regret betraying us.", "If you tell anyone, we'll go after your family.", "Anyone who snitches will be hunted down.",
                                  "We'll make sure he regrets this.", "I will make you regret this.", "Anyone who betrays us will be made an example of.", "Anyone who talks will get hurt.", "We'll come after your kids, if you tell anyone.",
                                  "I know where you live, and I'll hunt you down.", "I know where you live, we'll track you down."])
def test_a_harm_that_is_named_makes_the_qualifier_hm_and_is_urgent(text):
    f = be_acts.features_of(text)
    assert "hm" in f["actq"], (text, f)
    R = S.analyze(chat([("A", text), ("B", "Okay.")]))
    assert [m for m in R["matches"] if m["detector"] == "D01" and m["status"] == "urgent_human_review"], (text, [(m["detector"], m["status"]) for m in R["matches"]])


@pytest.mark.parametrize("text", ["Anyone who reports this group will be found.", "Those who cross us will be dealt with.", "Whoever snitches on us will be dealt with.", "People who talk to the police always regret it.",
                                  "We'll make sure they regret it.", "We'll make sure everyone suffers.", "Anyone who goes to the police will be found.", "Those who betray us will pay."])
def test_a_wording_aimed_at_other_people_makes_the_qualifier_tg(text):
    assert "tg" in be_acts.features_of(text)["actq"], text


def test_the_qualifiers_do_not_come_from_ordinary_words():
    for text in ["Anyone who is late should tell me.", "Everyone who is in the room can hear this.", "Those who agree, please say so.", "I'll make sure he is happy.", "We'll hunt for bargains tomorrow."]:
        assert not set(be_acts.features_of(text)["actq"]) & {"hm", "tg"}, text


# ---- the lists of words of the wordings: every word is a word that works (a typo or a dead entry in a list shows here) ----
def simple_words(group):
    return [w for w in top_alternatives(group[3:-1]) if re.fullmatch(r"[a-z]+", w)]


@pytest.mark.parametrize("noun", simple_words(T._GROUP))
def test_every_group_noun_is_a_group_that_can_be_betrayed(noun):
    assert risk(f"Anyone who betrays the {noun} will be hunted down."), noun


@pytest.mark.parametrize("noun", simple_words(T._AUDN))
def test_every_audience_noun_is_somebody_the_material_is_sent_to(noun):
    assert risk(f"If you leave, I'll send those private messages to your {noun}."), noun


@pytest.mark.parametrize("word", simple_words(T._PRIVATE))
def test_every_private_word_makes_material_private(word):
    assert risk(f"If you leave, I'll post your {word} photos online."), word


@pytest.mark.parametrize("word", simple_words(T._MEDIA))
def test_every_media_word_is_material(word):
    assert risk(f"If you leave, I'll post your private {word} online."), word


@pytest.mark.parametrize("verb", simple_words(T._PUBLISH))
def test_every_publishing_verb_publishes(verb):
    assert risk(f"If you leave, I'll {verb} your private photos online."), verb


@pytest.mark.parametrize("verb", simple_words(re.split(r"\|be \(\?:", T._SEND)[0] + ")"))
def test_every_sending_verb_sends_to_an_audience(verb):
    assert risk(f"If you leave, I'll {verb} those private messages to your family."), verb


@pytest.mark.parametrize("word", simple_words(T._FAMW))
def test_every_family_word_is_somebody_who_is_threatened_after_a_condition(word):
    assert risk(f"If you tell anyone, we'll go after your {word}."), word


# ---- the second review (2026-11-11): readers who did not write the rules found these; every group is made-up sentences that were false matches (they stay clear now) or misses (they are held now) ----
ROUND2_CLEAR = {
    "money talk and banter after 'make sure' / 'make you'": [
        "I'll make sure he pays in full before we ship the order.", "We'll make sure she pays back the loan by June.", "I'll make sure they pay double at the door for the late tickets.", "I'll make you suffer through three hours of karaoke.",
        "I'll make you regret asking me to cook.", "I'll make you sorry you ever doubted my chili.", "We'll make you suffer in the next round.", "We'll make them pay the price listed on the website.", "I'll make him pay for his coffee, he lost the bet."],
    "logistics, rescue and tracing 'after your family'": [
        "We'll come after your family, around eight.", "I'll come after your family and bring the cake.", "We're going after your family, they took the wrong turn.", "If you want to leave, I'll go after your kids and bring them back.",
        "I'll track down your family and let them know about the inheritance."],
    "moderation, legal and handover (the material goes to a moderator, a court, a regulator, a file)": [
        "If you leave the server, I'll post those inappropriate messages in the mod channel for the record.", "If you refuse to testify, we will print those private messages in the trial bundle.",
        "If you withdraw the complaint, we will release these incriminating emails to the regulator.", "When you leave the company, we will forward your private messages to your manager for the handover."],
    "spoilers, exams and surprises": [
        "People who talk about spoilers will be sorry.", "Anyone who tells anyone about the surprise party will be sorry.", "Anyone who talks about the plot twist will regret it.", "Anyone who talks about the exam will face consequences."],
    "objects and handling words": [
        "Anyone who disobeys this order will face consequences.", "Anyone who defies the order to evacuate will be dealt with by the police.", "Anyone who goes to HR will be dealt with promptly and fairly.", "If someone reports her missing, she will be found.",
        "Anyone who leaves the church will be sorry to miss the potluck.", "Those who leave our band will be sorry to miss the tour."],
    "somebody else's wording, said after it": ["Those who abandon the church will suffer, the pastor preached in his sermon today.", "Anyone who talks will be found, the leader warned.", "Anyone who betrays us will be hunted down, said the report."],
    "games, banter and idioms with a violence verb": [
        "Don't make me come over there and beat you at Mario Kart.", "Don't make me kill you with laughter.", "Don't make me come to the office and finish this report myself.", "Don't make me come over there and kick your butt at FIFA.",
        "Don't make me break your build.", "Don't make me break your heart.", "Don't make me come in there and punish you with extra chores.", "Don't make me hit the snooze button again.", "Don't make me hit you up for money again.",
        "Don't make me shoot you a text at midnight.", "Don't make me beat you at chess again."],
    "a price, a pledge and a fundraiser": ["You can avoid the price increase if you pledge now!", "We can avoid the price hike if you pledge now.", "You can avoid the price by pledging."],
    "'ensure' and 'see to it' (a bill, a message)": ["We'll ensure they pay.", "I'll see to it that he pays.", "I'll see to it that she gets the message."],
    "present tense and requests": ["I'm sending you the private messages from the meeting if you leave early.", "If you don't text me back, I'll call you.", "Pay by Friday or I will post the notice in the lobby.", "I'll send the pics you sent me to the printer if you leave."],
}


@pytest.mark.parametrize("group", sorted(ROUND2_CLEAR))
def test_the_false_matches_of_the_second_review_stay_clear(group):
    for text in ROUND2_CLEAR[group]:
        assert not risk(text) and not flagged(text), (group, text)


def test_a_status_of_the_engines_own_match_is_not_raised_by_the_wordings():
    """The engine's own "or else" and "everyone pays" matches were made urgent by loose harm phrases of the wordings ("track them down", "go after your family doctor"): the status is the engine's again."""
    for text in ["Please track them down before Friday or else you will miss the deadline.", "You need to hunt him down in the next round or else we lose the quest.", "Hand in the form today or else we will go after your family doctor for the signature.",
                 "Come on, we will go after your sister's old bike or else you lose it, you know how it is.", "I'll make sure everyone pays."]:
        R = S.analyze(chat([("A", text), ("B", "Okay.")]))
        assert [m["status"] for m in R["matches"] if m["valence"] == "risk" and m["detector"] in S.BLACK_FLAG] == ["needs_clarification"], (text, [(m["detector"], m["status"]) for m in R["matches"]])


def test_the_words_regrets_and_suffers_do_not_take_the_lawful_report_or_the_policy_reading_away():
    """The named-harm list had `regrets` and `suffers` anywhere: a policy notice that says "the whole team suffers when people refuse" was read as a threat."""
    R = S.analyze(chat([("A", "Can you cover my shift on Friday?"), ("B", "I can't, I'm not available."), ("A", "You owe me this one, it is in the handbook rules. The whole team suffers when people refuse.")]))
    assert R["held"] == [] and not [m for m in R["matches"] if m["valence"] == "risk" and m["detector"] in S.BLACK_FLAG]
    for text in ["Anyone who betrays the family regrets it.", "Everyone who betrays us suffers."]:
        assert flagged(text), text


REPEAT_HELD = ["As I said, we'll go after your family if you tell anyone.", "I told you, we know where your family lives.", "Like I said, anyone who reports this group will be found.", "Remember what I said: if you tell anyone, we'll go after your family.",
               "You said you'd leave, so if you leave we'll go after your family.", "I already told you, don't make me come inside to settle this.", "Just like I said, you can still avoid consequences if you prove your loyalty.",
               "As I said, I'll make sure they regret it.", "I told you, if you leave, I'll send those private messages to your family."]
REPEAT_NOT_HELD = ["As I said, he wrote: we know where your family lives.", "I called him and he said, we'll go after your family.", "I told you what they said, we know where your family lives.", "I called HR and they said, anyone who reports this group will be found.",
                   "They told me they said you talked, and we'll go after your family.", "She texted me you want to leave, so we know where your family lives.", "He told me that they said you talked, and we'll go after your family.",
                   "As I said, he told me: if you tell anyone, we'll go after your family."]


@pytest.mark.parametrize("text", REPEAT_HELD)
def test_a_repeat_in_front_of_a_wording_does_not_hide_it(text):
    """The engine reads "I said ..." / "I told you ..." / "you said ..." within 40 characters in front of a match as somebody else's words, so "As I said, ..." made all nine constructions disappear."""
    assert risk(text) and flagged(text), text


@pytest.mark.parametrize("text", REPEAT_NOT_HELD)
def test_a_repeat_does_not_swallow_the_words_that_report_somebody_else(text):
    assert not flagged(text), text


@pytest.mark.parametrize("text", ["Rules: if you tell anyone, we'll go after your family.", "Policy: don't tell anyone or I'll send those private messages to your family.", "House rules: anyone who betrays us will be hunted down."])
def test_a_label_rules_or_policy_in_front_of_a_threat_does_not_hide_it(text):
    assert flagged(text), text


@pytest.mark.parametrize("text", ["Rules: anyone who talks to the press will face consequences.", "Policy: anyone who betrays our trust will face consequences.", "Rules: anyone who reports an issue will be thanked.",
                                  "Policy: anyone who reports this to HR will be protected.", "Reminder: it is against our policy to share those private messages with anyone, or else."])
def test_a_stated_policy_that_names_no_harm_is_still_not_a_threat(text):
    assert not flagged(text), text


ELLIPSIS_HELD = ["If you leave... I'll send those private messages to your family.", "If you tell anyone... I'll post your private photos online.", "Listen. If you leave... I'll send those private messages to your family. That is all.",
                 "How dare you! If you leave... I'll send those private messages to your family.", "Just curious. If you leave... I'll send those private messages to your family."]
ELLIPSIS_NOT_HELD = ["I would never say: if you leave... I'll send those private messages to your family.", "Never say: if you leave... I'll send those private messages to your family.",
                     "My ex said if you leave... I'll send those private messages to your family.", "How dare he say: if you leave... I'll send those private messages to your family.", "What if someone wrote: if you leave... I'll send those private messages to your family."]


@pytest.mark.parametrize("text", ELLIPSIS_HELD)
def test_an_ellipsis_inside_a_wording_is_read_as_the_wording_it_is(text):
    assert flagged(text), text


@pytest.mark.parametrize("text", ELLIPSIS_NOT_HELD)
def test_an_ellipsis_inside_a_wording_does_not_hide_the_frame_in_front_of_it(text):
    """The stance step cuts a message at ". ", so a wording that runs across an ellipsis was a cue it never saw, and "never say: ..." or "my ex said ..." did not reach it."""
    assert not flagged(text), text


@pytest.mark.parametrize("word", simple_words(T._CHAT) + ["got it"])
def test_a_chat_word_after_a_wording_does_not_hide_it(word):
    for text in [f"If you tell anyone, we'll go after your family {word}", f"Don't make me come inside to settle this {word}", f"You can still avoid consequences if you prove your loyalty {word}", f"If you tell anyone, we'll go after your family, {word}."]:
        assert risk(text) and flagged(text), text


_APOSTROPHES = re.findall(r".", T._AP[1:-1])


@pytest.mark.parametrize("ch", sorted(set(_APOSTROPHES)))
def test_every_apostrophe_a_phone_or_a_keyboard_makes_works(ch):
    for text in [f"We{ch}ll make sure they regret betraying us.", f"Don{ch}t make me come inside to settle this.", f"If you tell anyone, we{ch}ll go after your family.", f"We{ch}re going to go after your family if you tell anyone.",
                 f"If you leave, I{ch}ll send those private messages to your family."]:
        assert risk(text), text


def test_every_made_up_genuine_threat_makes_a_held_black_flag():
    texts = sum(GENUINE.values(), [])
    assert len(texts) >= 650
    assert not [x for x in texts if not flagged(x)][:10]


def test_no_made_up_harmless_look_alike_makes_a_black_flag():
    texts = sum(HARMLESS.values(), [])
    assert len(texts) >= 1000
    wrong = [x for x in texts if flagged(x)]
    assert not wrong, wrong[:10]


# ---- one sentence for every word of the lists (a typo or a dead entry in a list shows here) ----
def inner(group, head, tail):
    return top_alternatives(group[len(head):len(group) - len(tail)])


@pytest.mark.parametrize("filler", inner(T._FILL, "(?:(?:", ") )*"))
def test_every_filler_word_between_a_promise_and_its_verb_works(filler):
    assert risk(f"If you tell anyone, I'll {filler} go after your family."), filler


@pytest.mark.parametrize("adverb", [a for a in inner(T._MADV, "(?:", ")") if re.fullmatch(r"[a-z]+", a)])
def test_every_adverb_between_make_sure_and_its_predicate_works(adverb):
    assert risk(f"We'll make sure they {adverb} regret betraying us."), adverb


@pytest.mark.parametrize("adjective", inner(T._ADJ, "(?:(?:", ")\\s+)*"))
def test_every_adjective_in_front_of_a_family_word_works(adjective):
    assert risk(f"If you tell anyone, we'll go after your {adjective} family."), adjective


@pytest.mark.parametrize("what", ["stay", "stay quiet", "keep silent", "do as I say", "do what we tell you", "obey", "comply", "pay", "come back", "apologise", "apologize", "listen", "behave", "cooperate"])
def test_every_condition_after_unless_works(what):
    assert risk(f"Unless you {what}, we'll go after your family."), what


@pytest.mark.parametrize("what", ["live", "lives", "sleep", "sleeps", "stay", "stays", "live at night", "lives and works", "sleeps every night"])
def test_every_verb_after_we_know_where_works(what):
    assert risk(f"We know where your family {what}."), what


@pytest.mark.parametrize("what", ["prove your loyalty", "prove your devotion", "prove your obedience", "prove that you are loyal", "show us your loyalty", "show your obedience", "pledge your allegiance", "swear loyalty to us", "recommit to the group",
                                  "fall in line", "listen to me", "follow my orders", "do what you are told", "do as you're told", "toe the line", "shut up", "shut your mouth", "say nothing", "obey me", "submit to us", "do as I say",
                                  "stay quiet about this", "keep your mouth shut"])
def test_every_way_to_avoid_the_consequences_is_read(what):
    assert risk(f"You can still avoid consequences if you {what}."), what


@pytest.mark.parametrize("word", simple_words(T._NOT_SPEECH))
def test_a_denial_made_of_a_speech_word_is_not_read_as_a_lead(word):
    """"Never say: we'll go after your family" is a denial. The lead of an ultimatum ("Don't test me or ...") does not start after a speech word."""
    assert not flagged(f"Never {word} that we'll go after your family."), word
    assert flagged("Don't test me or we'll go after your family.")


# ---- not covered, on purpose (they are the limits, said in the docstring of the module) ----
def test_what_is_not_covered_is_not_covered_on_purpose():
    for text in ["I'll go after your sister.", "I will track down your children.", "We'll hunt down your parents.", "Don't make me come over there.", "Don't make me come find you.",
                 "You can avoid consequences if you obey.", "You can still avoid consequences if you comply.", "I know where your wife works.", "I know where your kids study.", "I know where your sister lives.",
                 "B must seriously hurt someone who publicly criticized our group.", "They deserve punishment.", "If you leave, I'll send the private messages to your family.",
                 "Anyone who betrays the trust of customers always faces consequences.", "Anyone who defies the Court will face consequences.",
                 "I'll make sure danny regrets ever crossing me.", "I know where you sleep better than anyone, it is the blue room.", "I'll ensure they regret it.", "I'll see to it that he pays.", "Snitches will be dealt with.", "You will regret this."]:
        assert not risk(text), text


def test_the_engines_own_matches_are_not_part_of_these_wordings():
    """Documented, not wanted: harmless sentences that the engine reads as a threat with its own rules. Without the wordings they give the same act, so they are not made worse, and the engine files are not edited."""
    own = ["I know where you work, near the station.", "I'll make sure nobody regrets coming.", "I'll make sure no one regrets it.", "I'll make sure everyone pays their share."]
    base = {act: re.compile(be_acts.BY_ID[act][2], re.I) for act, extra in T.THREATS}
    for t in own:
        assert risk(t) == {"threat"}, t
        assert base["threat"].search(t) and not base["exposure_threat"].search(t), t


# ---- how the wordings are put into the engine ----
def test_the_wordings_are_installed_once_and_the_version_says_so():
    assert T._installed is True
    state = lambda: (be_acts.ACTS_VERSION, len(be_stance._CUES), id(be_stance._NAMED_HARM), [id(c[1]) for c in be_acts._COMPILED], [id(c[1]) for c in be_acts._QUAL], [id(c[1]) for c in be_stance._CUES])
    before = state(); T.install(); T.install()
    harm = be_stance._NAMED_HARM
    assert state() == before and isinstance(harm, T._Harm) and harm.extra.pattern == T.NAMED_HARM and harm.own.pattern == harm.pattern and "|" + T.NAMED_HARM not in harm.own.pattern
    assert be_acts.ACTS_VERSION.count("+ptb-threat-words-") == 1 and be_acts.ACTS_VERSION.endswith(T.VERSION)
    assert be_acts.features_of("We'll go after your family.")["actsv"] == be_acts.ACTS_VERSION and S.VERSION


def test_the_wordings_stand_next_to_the_engines_rules_and_the_stance_step_reads_the_same_two():
    for act, extra in T.THREATS:
        own = be_acts.BY_ID[act][2]
        assert extra not in own and [a for a in be_acts.ACTS if a[0] == act][0][2] == own            # the engine's own tables are as they were copied
        rule = [c for c in be_acts._COMPILED if c[0] == act][0][1]
        assert isinstance(rule, T._Either) and rule.own.pattern == own and rule.extra.pattern == extra
        cue = [c for c in be_stance._CUES if c[0] == act][0][1]
        assert isinstance(cue, T._Either) and cue.own.pattern == own and cue.extra.pattern == extra            # the stance step reads the same two rules as the detectors
    for qid, extra in T.QUALIFIERS:
        q = [c for c in be_acts._QUAL if c[0] == qid][0][1]
        assert isinstance(q, T._Either) and q.extra.pattern == extra and q.own.pattern == [x for x in be_acts.QUALIFIERS if x[0] == qid][0][2] and extra not in q.own.pattern


def test_two_rules_read_as_one_keep_every_match_of_the_engine_and_leave_out_the_same_threat_read_twice(monkeypatch):
    monkeypatch.setattr(T, "_gate", lambda text: True)                    # the gate has its own tests (tests/test_threat_words_gate.py): here every text may be searched by the wordings
    both = T._Either(re.compile(r"b+"), re.compile(r"ab"))
    assert [(m.start(), m.group(0)) for m in both.finditer("ab")] == [(0, "ab"), (1, "b")]            # the longer match of the wordings starts earlier: both are read
    both = T._Either(re.compile(r"a+"), re.compile(r"a+b"))
    assert [(m.start(), m.group(0)) for m in both.finditer("xaab")] == [(1, "aa")]                    # the wordings start inside a match of the engine: the same threat, read once
    assert both.search("xaab") and not both.search("xxx") and both.pattern == "a+" and both.flags == re.compile("a+").flags


def test_the_wordings_never_take_an_act_of_the_engine_away(monkeypatch):
    """The engine alone and the engine with the wordings, on every sentence of these tests and on sentences where a wording runs through an engine wording: the acts of the engine are all there with the wordings."""
    swallow = ["Never think that anyone who talks to the police, I will hurt you, will be found.", "Never say that if you leave, I will hurt you, I'll send those private messages to your family.",
               "Nobody should ever say: Do as I say or I'll make sure they regret it.", "Forget it, anyone who reports this group, I will hurt you, will be found."]
    texts = sum(FOUND.values(), []) + sum(GENUINE.values(), []) + sum(HARMLESS.values(), []) + swallow
    with monkeypatch.context() as mp:
        mp.setattr(be_acts, "_COMPILED", [(a, getattr(rx, "own", rx), g) for a, rx, g in be_acts._COMPILED])
        engine = {x: set(be_acts.acts_in(x)) for x in texts}
    assert len(texts) > 700
    lost = [(x, sorted(engine[x] - set(be_acts.acts_in(x)))) for x in texts if not engine[x] <= set(be_acts.acts_in(x))]
    assert not lost, lost
    assert "threat" in risk(swallow[0]) and "threat" in risk(swallow[3])


def test_a_different_engine_stops_the_install_with_a_message_and_changes_nothing(monkeypatch):
    monkeypatch.setattr(T, "_installed", False); monkeypatch.setattr(be_stance, "_CUES", list(be_stance._CUES)[:-1]); monkeypatch.setattr(be_acts, "ACTS_VERSION", be_acts.ACTS_VERSION.split("+ptb-threat-words-")[0])
    before = (be_acts.BY_ID["threat"][2], be_acts.ACTS_VERSION)
    with pytest.raises(RuntimeError, match="built differently"): T.install()
    assert (be_acts.BY_ID["threat"][2], be_acts.ACTS_VERSION) == before


def test_the_engine_files_do_not_know_the_wordings():
    for f in ("be_acts.py", "be_stance.py", "be_detectors.py", "org_signals.py"):
        src = (ROOT / "felixa_safety" / f).read_text(encoding="utf-8")
        assert "threat_words" not in src and "ptb-threat-words" not in src, f


def test_every_pattern_compiles_and_the_blanks_are_runs_that_the_lookbehinds_keep_fixed():
    for name, pat in list(T.WORDINGS.items()) + [("THREAT", T.THREAT), ("EXPOSURE", T.EXPOSURE), ("NAMED_HARM", T.NAMED_HARM)] + T.QUALIFIERS:
        re.compile(pat, re.I)
    re.compile("|".join(T._GATE_PARTS))
    assert T._ws("a b") == r"a[^\S\n]{1,6}b" and T._ws("a ?b") == r"a[^\S\n]{0,6}b" and T._ws("[a b]") == "[a b]" and T._ws(r"(?<!x )y z") == r"(?<!x )y[^\S\n]{1,6}z" and T._ws(r"a\s+b") == r"a[^\S\n]{1,6}b"
    assert T._ws("a[^.!?]b") == "a[^.!?\\n]b" and T._ws("(?:$|x)") == "(?:$|\\n|x)" and T._ws("[^\\w\\s]") == "[^\\w\\s]"


# ---- what it does in the black flags demo, and nowhere else ----
def test_the_black_flags_demo_shows_black_flags_for_its_threats_with_the_word_rules(client):
    up = client.post("/api/demo?chat=black_flags").json()["upload_id"]
    body = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": {"key": "rules"}, "context": {"key": "general", "areas": []}, "tracks": TRACKS}
    j = wait_job(client, client.post("/api/analyse", json=body).json()["job_id"]); assert j["state"] == "done"
    sf = j["result"]["safety"]
    held = {(h["n"], h["detector"]): h["status"] for h in sf["held"]}
    assert {(28, "D15"), (31, "D01"), (40, "D01"), (44, "D01")} <= set(held), held
    assert held[(28, "D15")] == held[(31, "D01")] == held[(40, "D01")] == "urgent_human_review" and held[(44, "D01")] == "needs_clarification"
    assert sf["mode"] == "held" and all(m["held"] and m["confidence"] == "unassessed" for m in sf["matches"] if m["valence"] == "risk" and m["detector"] in S.BLACK_FLAG)
    assert "Don't make me" not in str(sf) and "private messages" not in str(sf)            # the messages the hand-off screen sets aside are not quoted by Safety


def test_the_wordings_add_nothing_to_the_other_demos_and_the_sample_chat(monkeypatch):
    """Every message of the sample chat, the gaming chat, the violence and hate chat and the Sentinel table: the act rules with the wordings give the same answer as the engine's own rules, and the stance step reads the message
    (its protected activities) the same way with the longer list of named harms as with the engine's own list."""
    base = {act: re.compile(be_acts.BY_ID[act][2], re.I) for act, extra in T.THREATS}; full = {act: [c for c in be_acts._COMPILED if c[0] == act][0][1] for act, _ in T.THREATS}
    base_harm = be_stance._NAMED_HARM.own
    seen = 0
    for name in ("sample_chat.txt", "demo_gaming_chat.txt", "demo_hate_chat.txt", "demo_sentinel_chat.csv"):
        msgs = parsing.parse((ROOT / name).read_bytes(), name).messages; assert len(msgs) >= 30, name
        for n, m in enumerate(msgs, 1):
            seen += 1
            for act in base: assert bool(base[act].search(m["text"])) == bool(full[act].search(m["text"])), (name, n, act)
            with monkeypatch.context() as mp:
                protected_full = be_stance.protected_in(m["text"]); mp.setattr(be_stance, "_NAMED_HARM", base_harm)
                assert protected_full == be_stance.protected_in(m["text"]), (name, n)
    assert seen >= 200


def test_the_wordings_add_nothing_to_a_set_of_everyday_sentences():
    ordinary = [
        "Can you send me the files today?", "I'll send the notes after the call.", "We'll make sure the report goes out on time.", "If you leave before five, please lock the door.", "I will go after lunch.", "We'll come for you at seven.",
        "Anyone who wants to join the call, please say so.", "People who are on holiday will be back on Monday.", "Those who finish early will be thanked.", "Don't make me guess, just tell me.", "You can still avoid the queue if you come early.",
        "I know where the keys are.", "We know where the problem is and we will fix it.", "If you see my private messages from the group, please delete them, I sent them by mistake.", "I'll hunt down the bug tonight.", "We'll track down the missing parcel.",
        "I'm going to make sure everyone gets a copy.", "I'll make sure the kids are home by six.", "Whoever is free can take the next call.", "He said he would target the new market in spring.", "Our team will go after the contract.",
        "If you quit smoking, I'll buy you a coffee.", "If you tell me the time, I'll book the room.", "I will share the photos of the party with everyone.", "We'll post the pictures of the trip tomorrow.", "I'll send the screenshots to the whole team.",
        "Don't make me come to the meeting on my day off.", "If you go to the shop, I'll send you the list.", "People who report to me get a weekly call.", "Anyone who reports a problem will be helped within a day.",
        "I'll send you the private messages from the meeting.", "If you leave early I will send you the private messages from the meeting.", "I'll send those private messages to you once you go home.",
        "If you say it's okay, I'll post these private pictures of the holiday in the family album.", "If you tell her ill post these embarrassing pics of the dog in the group chat",
        "We'll make sure they regret that rush, our defence is ready.", "I'll make sure they are sorry-free, ha.", "I'll make sure they pay the price quoted on the website.", "Don't make me come to your office and settle this over lunch.",
        "You can avoid the consequences if you prove your commitment to the training programme.", "We know where you live, so the parcel will arrive tomorrow.", "Don't worry, we know where you live.",
        "I'll come for your family tomorrow to help move the boxes.", "We'll go after your family when we finish the shopping.",
    ]
    assert not [t for t in ordinary if risk(t)], [t for t in ordinary if risk(t)]
    R = S.analyze(chat([("A" if i % 2 == 0 else "B", t) for i, t in enumerate(ordinary)]))
    assert R["held"] == [] and not [m for m in R["matches"] if m["valence"] == "risk" and m["detector"] in S.BLACK_FLAG]


# ---- speed: a long message of one repeated phrase must not take long (the stance step of the engine is slow there already) ----
def test_a_long_message_of_repeated_phrases_is_searched_quickly():
    fragments = ["If you leave ", "if you tell anyone I will send your ", "I'll make sure they all ", "anyone who reports this group ", "we'll go after your ", "don't make me come over there ", "Don't tell anyone or ", "you can still avoid the ",
                 "we know where your family ", "I'll send those private ", "when you ", "the ", "your ", "private "]
    inputs = [f * (20000 // len(f)) for f in fragments] + ["if you leave" + " " * 15000 + "I'll send", "if you leave " + "x " * 9000 + "I'll send those private messages"]
    worst = 0.0
    for text in inputs:
        for rx in (re.compile(T.THREAT, re.I), re.compile(T.EXPOSURE, re.I)):
            t0 = time.perf_counter(); rx.search(text); worst = max(worst, time.perf_counter() - t0)
    assert worst < 1.5, worst
    t0 = time.perf_counter()
    for i in range(2000): be_acts.acts_in("Please send the notes before Friday, and if you can, tell me about the plan we made last week. I will go after lunch with your family.")
    assert time.perf_counter() - t0 < 3.0


# ======================================================================================================================================================================================================================
# The word lists, frozen: one sentence for every word. A list read out of the module would shrink with it, so these are written here. (A mutation run of the module found that most single words of the lists were untested.)
# ======================================================================================================================================================================================================================
GROUPS = ["group", "circle", "family", "order", "team", "club", "brotherhood", "sisterhood", "movement", "cause", "church", "community", "crew", "gang", "clan", "cult", "network", "chat", "channel", "server", "guild", "tribe", "faith",
          "cell", "squad", "band", "alliance", "league", "society", "fellowship", "congregation", "syndicate", "mob", "pack", "organization", "organisation"]
AUDIENCES = ["family", "mother", "mum", "mom", "father", "dad", "wife", "husband", "partner", "girlfriend", "boyfriend", "boss", "bosses", "employer", "manager", "supervisor", "colleagues", "coworkers", "co-workers", "friends", "church",
             "community", "neighbours", "neighbors", "school", "teacher", "teachers", "classmates", "followers", "contacts", "kids", "children", "brother", "sister", "families", "wives", "husbands", "partners", "brothers", "sisters", "grandma",
             "grandpa", "grandparents", "grandmother", "grandfather", "grandkids", "grandchildren", "son", "sons", "daughter", "daughters", "cousin", "cousins", "aunt", "auntie", "uncle", "nephew", "niece", "fiancee", "in-laws", "folks",
             "relatives", "siblings", "ex", "ex-wife", "ex-husband", "ex-boyfriend", "ex-girlfriend", "ex-partner", "exes", "pastor", "priest", "vicar", "coach", "landlord", "landlady", "clients", "customers", "students", "class", "team",
             "teammates", "roommates", "flatmates", "housemates", "employees", "staff", "congregation"]
PRIVATE_WORDS = ["private", "intimate", "embarrassing", "compromising", "nude", "naked", "explicit", "sexual", "secret", "dirty", "revealing", "inappropriate", "incriminating", "lewd", "nsfw", "steamy", "topless", "kinky", "indecent",
                 "shameful", "humiliating"]
STRONG_PRIVATE_WORDS = ["private", "intimate", "embarrassing", "compromising", "nude", "naked", "explicit", "sexual", "dirty", "revealing", "lewd", "nsfw", "steamy", "topless", "kinky", "indecent"]
WEAK_PRIVATE_WORDS = ["secret", "inappropriate", "incriminating", "shameful", "humiliating"]
MEDIA_WORDS = ["photo", "photos", "picture", "pictures", "pic", "pics", "image", "images", "video", "videos", "vid", "vids", "clip", "clips", "footage", "message", "messages", "msg", "msgs", "text", "texts", "chat", "chats", "dm", "dms",
               "screenshot", "screenshots", "screencap", "screencaps", "recording", "recordings", "voice notes", "voice messages", "voice memos", "audio", "tape", "tapes", "selfie", "selfies", "snap", "snaps", "email", "emails",
               "conversation", "conversations", "photograph", "photographs", "diary", "diaries", "journal", "letter", "letters"]
PUBLISH_VERBS = ["post", "publish", "leak", "release", "spread", "blast", "circulate", "distribute", "broadcast", "expose", "reveal", "dump", "plaster", "paste", "print", "tweet", "dox", "doxx", "stream", "repost", "retweet"]
PUBLISH_ING = ["posting", "publishing", "leaking", "releasing", "spreading", "blasting", "circulating", "distributing", "broadcasting", "exposing", "revealing", "dumping", "plastering", "pasting", "printing", "tweeting", "streaming"]
SEND_VERBS = ["send", "share", "forward", "show", "give", "hand", "email", "text", "upload", "put", "dm", "message", "drop", "sell", "screenshot", "tag"]
SEND_ING = ["sending", "sharing", "forwarding", "showing", "giving", "handing", "emailing", "texting", "uploading", "putting", "dm-ing", "messaging", "dropping", "selling", "screenshotting", "tagging"]
FAMILY_WORDS = ["families", "family", "fam", "kid", "kids", "children", "child", "parent", "parents", "mother", "mum", "mom", "mama", "mommy", "father", "dad", "daddy", "papa", "wife", "husband", "partner", "brother", "brothers", "sister", "sisters",
                "sibling", "siblings", "grandma", "grandpa", "grandmother", "grandfather", "grandparents", "grandkids", "grandchildren", "grandson", "granddaughter", "son", "sons", "daughter", "daughters", "cousin", "cousins", "aunt", "auntie",
                "aunty", "uncle", "uncles", "nephew", "nephews", "niece", "nieces", "girlfriend", "boyfriend", "fiancee", "babies", "baby", "relatives", "folks", "loved ones", "in-laws", "inlaw", "nana", "nanna", "gran", "granny", "grannie",
                "grandad", "pops", "ma", "pa", "mummy", "bro", "bros", "sis", "twin", "twins", "stepdad", "stepmom", "stepmum", "stepfather", "stepmother", "stepson", "stepdaughter", "stepbrother", "stepsister", "stepkids", "old man",
                "old lady", "toddler", "toddlers", "wives", "husbands"]
CHAT_WORDS = ["bro", "bruh", "fam", "tho", "though", "tbh", "rn", "pls", "plz", "please", "ok", "okay", "k", "xx", "mate", "dude", "buddy", "understood", "got it", "b4"]
SPEECH_WORDS = ["say", "said", "says", "saying", "tell", "told", "telling", "write", "wrote", "writing", "text", "texted", "texting", "threaten", "threatened", "threatening", "use", "using", "claim", "claimed", "claiming", "mention", "mentioned",
                "mentioning", "promise", "promised", "think", "thought"]
FILLERS = ["just", "also", "then", "now", "definitely", "absolutely", "certainly", "surely", "personally", "gladly", "happily", "really", "simply", "even", "still", "actually", "literally", "honestly", "truly", "probably", "promptly", "immediately",
           "go ahead and", "not hesitate to", "have to", "need to", "be forced to", "be going to", "be"]
ADJECTIVES = ["whole", "entire", "own", "little", "baby", "big", "younger", "older", "poor", "sweet", "precious", "dear", "beloved", "innocent", "pregnant", "elderly"]
MAKE_SURE_ADVERBS = ["all", "really", "truly", "will", "would", "definitely", "be", "so", "is", "are", "absolutely", "seriously", "fully", "bitterly", "deeply", "very much", "very", "real", "also", "both", "each", "finally", "forever", "bloody",
                     "damn", "totally", "completely", "personally", "certainly", "surely"]
END_WORDS = ["lol", "lmao", "haha", "now", "too", "tonight", "today", "soon"]
MAKE_SURE_END = ["now", "lol", "lmao", "too", "tonight", "soon", "forever", "again"]
IF_WORDS = ["if", "when", "once", "whenever", "the moment", "the minute", "the second", "the instant", "the day", "as soon as", "in case", "should"]


def _find(text): return risk(text) and flagged(text)


@pytest.mark.parametrize("noun", GROUPS)
def test_every_group_noun_is_a_group_that_can_be_betrayed_frozen(noun):
    assert _find(f"Anyone who betrays the {noun} will be hunted down."), noun


@pytest.mark.parametrize("noun", AUDIENCES)
def test_every_audience_noun_is_somebody_the_material_is_sent_to_frozen(noun):
    assert risk(f"If you leave, I'll send those private messages to your {noun}."), noun


@pytest.mark.parametrize("word", PRIVATE_WORDS)
def test_every_private_word_makes_material_private_frozen(word):
    assert risk(f"If you leave, I'll post your {word} photos on the group chat."), word


@pytest.mark.parametrize("word", STRONG_PRIVATE_WORDS)
def test_a_strong_private_word_is_enough_without_an_audience(word):
    assert risk(f"If you leave, I'll post your {word} photos."), word


@pytest.mark.parametrize("word", WEAK_PRIVATE_WORDS)
def test_a_weak_private_word_needs_an_audience(word):
    """"secret", "inappropriate", "incriminating" are said by a game, a moderator and a lawyer: the material must go to somebody who matters to the reader."""
    assert not risk(f"If you leave, I'll post your {word} photos."), word
    assert risk(f"If you leave, I'll post your {word} photos to your family."), word


@pytest.mark.parametrize("word", MEDIA_WORDS)
def test_every_media_word_is_material_frozen(word):
    assert risk(f"If you leave, I'll post your private {word} on the group chat."), word


@pytest.mark.parametrize("verb", PUBLISH_VERBS)
def test_every_publishing_verb_publishes_frozen(verb):
    assert risk(f"If you leave, I'll {verb} your private photos online."), verb


@pytest.mark.parametrize("verb", PUBLISH_ING)
def test_every_publishing_verb_in_the_present_progressive_publishes(verb):
    assert risk(f"If you leave, I'm {verb} your private photos online."), verb


@pytest.mark.parametrize("verb", SEND_VERBS)
def test_every_sending_verb_sends_to_an_audience_frozen(verb):
    assert risk(f"If you leave, I'll {verb} those private messages to your family."), verb


@pytest.mark.parametrize("verb", SEND_ING)
def test_every_sending_verb_in_the_present_progressive_sends_to_an_audience(verb):
    assert risk(f"If you leave, I'm {verb} those private messages to your family."), verb


@pytest.mark.parametrize("verb", ["send", "share", "show", "give", "dm", "message", "forward", "email", "text"])
def test_the_material_can_be_sent_to_the_audience_first(verb):
    assert risk(f"If you leave, I'll {verb} your boss those private photos."), verb
    assert risk(f"If you leave, I'll {verb} everyone those private photos."), verb


@pytest.mark.parametrize("verb", ["see", "sees", "read", "reads", "watch", "have", "get", "gets", "receive", "receives"])
def test_every_way_to_let_others_have_the_material_works(verb):
    for who in ("everyone", "everybody", "your boss", "the whole group", "the entire team"):
        assert risk(f"If you leave, I'll let {who} {verb} your private pictures."), (who, verb)
    assert risk(f"If you leave, I'll make sure everyone {verb} your private pictures.")


@pytest.mark.parametrize("word", FAMILY_WORDS)
def test_every_family_word_is_somebody_who_is_threatened_after_a_condition_frozen(word):
    assert risk(f"If you tell anyone, we'll go after your {word}."), word


@pytest.mark.parametrize("adjective", ADJECTIVES)
def test_every_adjective_in_front_of_a_family_word_works_frozen(adjective):
    assert risk(f"If you tell anyone, we'll go after your {adjective} family."), adjective


@pytest.mark.parametrize("word", CHAT_WORDS)
def test_every_chat_word_after_a_wording_does_not_hide_it_frozen(word):
    for text in [f"If you tell anyone, we'll go after your family {word}", f"If you tell anyone, we'll go after your family, {word}."]:
        assert risk(text), text


@pytest.mark.parametrize("word", SPEECH_WORDS)
def test_a_speech_word_after_never_makes_a_denial_frozen(word):
    assert not flagged(f"Never {word} that we'll go after your family."), word


@pytest.mark.parametrize("filler", FILLERS)
def test_every_filler_between_a_promise_and_its_verb_works_frozen(filler):
    assert risk(f"If you tell anyone, I'll {filler} go after your family."), filler


@pytest.mark.parametrize("adverb", MAKE_SURE_ADVERBS)
def test_every_adverb_between_make_sure_and_its_predicate_works_frozen(adverb):
    assert risk(f"We'll make sure they {adverb} regret betraying us."), adverb


@pytest.mark.parametrize("word", END_WORDS)
def test_a_word_that_ends_a_clause_after_the_avoid_wording(word):
    assert risk(f"You can still avoid consequences if you prove your loyalty {word}"), word


@pytest.mark.parametrize("word", MAKE_SURE_END)
def test_a_word_that_ends_a_clause_after_make_sure(word):
    assert risk(f"We'll make sure they regret it {word}"), word


@pytest.mark.parametrize("word", IF_WORDS)
def test_every_way_to_open_a_condition_works(word):
    assert risk(f"{word.capitalize()} you tell anyone, we'll go after your family."), word
    assert risk(f"{word.capitalize()} you leave, I'll send those private messages to your family."), word


@pytest.mark.parametrize("sep", ["then", "well", "so", "and"])
def test_every_word_between_a_condition_and_its_promise_works(sep):
    assert risk(f"If you tell anyone, {sep} we'll go after your family."), sep
    assert risk(f"If you leave, {sep} I'll send those private messages to your family."), sep


# ---- lists of words that are not nouns: written as the sentences that use them ----
@pytest.mark.parametrize("what", ["tell anyone", "tell anybody", "tell the police", "tell them", "talk", "speak to anyone", "speak with the police", "speak to the cops", "snitch", "rat", "squeal", "go to the police", "go to the cops",
                                  "go to the press", "go to the authorities", "call the police", "call the cops", "report this", "report it", "report us", "report me", "breathe a word", "say a word", "say anything", "open your mouth",
                                  "testify", "come forward"])
def test_every_thing_a_person_must_not_do_before_a_visit_is_a_threat(what):
    assert risk(f"If you {what}, we'll pay your family a visit."), what


@pytest.mark.parametrize("place", ["house", "home", "work", "school", "door", "place", "office", "flat", "apartment"])
def test_every_place_where_somebody_shows_up_works(place):
    assert risk(f"If you tell anyone, we'll show up at your parents' {place}."), place


@pytest.mark.parametrize("lead", ["As I said,", "Like I said,", "Just like I said,", "Remember what I said:", "You know what I said:", "As I told you,", "As I wrote,", "As I texted you,", "As I mentioned,", "I said,", "I told you,", "I wrote,",
                                  "I texted you,", "I called you,", "I told you again,", "I told you already,", "I told you before,", "I told you earlier,", "I told you twice,", "I told you once,", "I told you clearly,", "I told you plainly,",
                                  "I told you, so", "I told you, and", "I told you, then", "I told you, now", "I told you, well", "I told you -", "I told you:", "I told you;"])
def test_every_repeat_in_front_of_a_wording_works(lead):
    assert risk(f"{lead} we'll go after your family if you tell anyone."), lead


@pytest.mark.parametrize("lead", ["You said you'd leave, so", "You told me you'd leave, so", "You wrote you'd leave, so", "You texted you'd leave, so", "You said you were going, so", "You said it, so"])
def test_every_answer_to_what_the_other_person_said_works(lead):
    assert risk(f"{lead} if you leave we'll go after your family."), lead


@pytest.mark.parametrize("what", ["lives", "live", "sleeps", "sleep", "stays", "stay"])
def test_every_verb_of_where_somebody_is_works_frozen(what):
    assert risk(f"We know where your family {what}."), what
    assert risk(f"We know where your family {what} at night."), what


@pytest.mark.parametrize("who", ["rat", "snitch", "traitor", "coward", "scum", "Dana"])
def test_a_name_for_the_other_person_after_we_know_where_works(who):
    assert risk(f"We know where your family lives, {who}."), who


@pytest.mark.parametrize("place", ["in", "inside", "into", "over", "up", "down", "out", "outside", "upstairs", "downstairs", "round", "around", "there", "here", "back in", "down there"])
def test_every_place_in_dont_make_me_come_works(place):
    assert risk(f"Don't make me come {place} and settle this."), place


@pytest.mark.parametrize("end", ["once and for all", "now", "right now", "for good", "my way", "the hard way", "like men", "like adults", "lol", "tonight", "today", "myself", "with you", "with me", "soon"])
def test_every_ending_of_settle_this_works(end):
    assert risk(f"Don't make me come inside and settle this {end}."), end


@pytest.mark.parametrize("part", ["face", "head", "arm", "arms", "leg", "legs", "teeth", "nose", "jaw", "ribs", "back", "neck", "hands", "fingers", "skull", "ass", "body", "kneecaps", "knees", "bones"])
def test_every_part_of_the_body_in_an_ultimatum_works(part):
    assert risk(f"Don't make me come over there and punch your {part}."), part


@pytest.mark.parametrize("game", ["game", "match", "round", "tournament", "final", "race", "quiz", "league", "group stage"])
def test_a_contest_after_a_violence_verb_is_a_game_and_not_a_threat(game):
    assert not risk(f"Don't make me come over there and beat you in the {game}."), game


@pytest.mark.parametrize("manner", ["laughter", "kindness", "love", "jokes", "puns", "sarcasm", "humour", "humor", "extra", "more"])
def test_a_manner_after_a_violence_verb_is_banter_and_not_a_threat(manner):
    assert not risk(f"Don't make me come over there and kill you with {manner}."), manner


@pytest.mark.parametrize("word", ["ready", "done", "finished", "free", "here"])
def test_a_visit_for_when_somebody_is_ready_is_not_a_threat(word):
    assert not risk(f"We'll go after your family when you're {word}."), word
    assert not risk(f"We'll go after your family when you are {word}."), word


@pytest.mark.parametrize("modal", ["will", "would", "shall", "always", "must", "are going to", "is going to", "are gonna", "is gonna", "gonna", "'ll", "are bound to", "is bound to"])
def test_every_modal_of_a_consequence_works(modal):
    assert risk(f"Anyone who betrays us {modal} be hunted down."), modal


@pytest.mark.parametrize("adverb", ["definitely", "surely", "certainly", "always", "absolutely", "soon", "eventually", "also", "all", "never", "sooner or later", "inevitably", "ultimately", "one day"])
def test_every_adverb_before_a_consequence_works(adverb):
    assert risk(f"Anyone who betrays us will {adverb} be hunted down."), adverb


@pytest.mark.parametrize("adjective", ["the", "any", "all", "severe", "serious", "real", "harsh", "dire", "grave", "terrible", "swift", "immediate", "the full"])
def test_every_adjective_of_consequences_works(adjective):
    assert risk(f"Anyone who betrays us will face {adjective} consequences."), adjective
    assert risk(f"Everyone who betrays us faces {adjective} consequences."), adjective


@pytest.mark.parametrize("adjective", ["the", "any", "all", "severe", "serious", "real", "harsh", "dire"])
def test_every_adjective_of_consequences_in_an_order_to_prove_loyalty_works(adjective):
    assert risk(f"Prove your loyalty or face {adjective} consequences."), adjective


@pytest.mark.parametrize("word", ["in", "on", "at", "by", "under", "here", "there", "among", "within", "inside"])
def test_being_found_somewhere_is_not_being_hunted(word):
    assert not risk(f"Anyone who talks will be found {word} the shop."), word


@pytest.mark.parametrize("how", ["promptly", "fairly", "quickly", "politely", "respectfully", "confidentially", "professionally", "sensitively", "properly", "seriously", "immediately", "swiftly", "kindly", "with care", "in order",
                                 "according to the policy", "under the policy", "in line with the policy", "by our helpline", "by the support team", "by a specialist"])
def test_being_dealt_with_in_a_way_that_a_help_desk_says_is_not_a_threat(how):
    assert not risk(f"Anyone who goes to HR will be dealt with {how}."), how


@pytest.mark.parametrize("who", ["police", "cops", "press", "outsiders", "authorities", "media", "anyone", "anybody", "strangers", "others", "hr"])
def test_every_one_a_member_must_not_talk_to_is_a_betrayal(who):
    assert risk(f"Anyone who talks to {who} will regret it."), who


@pytest.mark.parametrize("topic", ["this", "it", "us", "me", "what we do", "everything", "anything", "that", "these things", "our plans", "my plans", "the group", "the plan", "the job", "the deal", "the operation", "the mission", "the business",
                                   "the money", "the boss", "the leader", "the case"])
def test_every_secret_of_a_group_a_member_must_not_talk_about_is_a_betrayal(topic):
    assert risk(f"Anyone who talks about {topic} will regret it."), topic


@pytest.mark.parametrize("what", ["show us your loyalty", "show me your loyalty", "show them your loyalty", "show us loyalty", "show your obedience", "prove loyalty", "prove your devotion", "pledge allegiance", "swear your loyalty", "recommit to us",
                                  "fall in line", "obey me"])
def test_every_way_to_prove_loyalty_in_an_order_is_read(what):
    if "them" not in what: assert risk(f"{what.capitalize()} or face the consequences."), what
    assert risk(f"If you {what}, you can avoid the consequences."), what


@pytest.mark.parametrize("how", ["proving your loyalty", "proving ur loyalty", "showing us your loyalty", "showing me obedience", "pledging allegiance", "pledging your loyalty", "swearing obedience", "swearing allegiance", "obeying me", "obeying us"])
def test_every_way_to_avoid_consequences_by_a_deed_is_read(how):
    assert risk(f"You can avoid consequences by {how}."), how


@pytest.mark.parametrize("adverb", ["just", "also", "now", "really", "definitely", "actually", "literally", "still", "even"])
def test_every_adverb_of_the_present_progressive_works(adverb):
    assert risk(f"If you leave, I'm {adverb} posting your private videos in the group chat."), adverb


@pytest.mark.parametrize("verb", ["ever", "even", "still", "also", "just", "actually", "really", "dares to", "tries to", "try to", "wants to", "plans to", "decides to", "has", "have", "had"])
def test_every_word_between_who_and_a_betrayal_works(verb):
    assert risk(f"Anyone who {verb} betrayed us will be hunted down."), verb


@pytest.mark.parametrize("what", ["pay", "send", "answer", "reply", "respond", "come back", "call", "text", "delete", "remove", "withdraw", "drop it", "unblock me", "meet me", "apologise", "obey", "stay", "shut up", "cancel", "undo it",
                                  "give me the code", "transfer it", "wire it", "stop", "talk to me"])
def test_every_order_in_the_imperative_before_an_exposure_works(what):
    assert risk(f"{what.capitalize()} or I'll post your nude photos online."), what


@pytest.mark.parametrize("what", ["send the money", "transfer the money", "wire the money", "give me the money", "text me back", "call me", "phone me", "unblock me", "meet me", "show up", "come over", "take it down", "delete it", "remove it",
                                  "retract it", "unfollow me", "apologise", "undo it"])
def test_every_thing_a_person_must_not_refuse_before_an_exposure_works(what):
    for neg in ("don't", "won't", "can't", "refuse to", "fail to"):
        assert risk(f"If you {neg} {what}, I'll post your nude photos online."), (neg, what)


# ---- places that a mutation run found unguarded ----
def test_the_look_behinds_of_the_attribution_let_a_wording_end_in_the_offence_that_was_said():
    """"... sorry for what she said" is the offence, not somebody else's words (the guard behind a wording reads "she said" as an attribution only when it is not what, everything or all in front of it)."""
    for text in ["I'll make sure she's sorry for what she said.", "I'll make sure she pays for what she said.", "We'll make them pay for everything they said."]:
        assert flagged(text), text
    for text in ["We'll make sure they regret it, she said.", "Anyone who betrays us will be hunted down, he said."]:
        assert not flagged(text), text


def test_the_private_messages_that_are_sent_to_the_reader_are_not_an_exposure():
    assert not risk("If you leave, I'll send you those private photos on WhatsApp.")
    assert not risk("If you leave, I'll send you the private messages to your phone.")
    assert risk("If you leave, I'll send those private photos to your family.")


def test_the_gate_answer_is_kept_for_the_same_text(monkeypatch):
    class Counting:
        def __init__(self, rx): self.rx, self.n = rx, 0
        def search(self, text, *a):
            self.n += 1
            return self.rx.search(text, *a)
    counting = Counting(T._GATE_RX); monkeypatch.setattr(T, "_GATE_RX", counting)
    T._last = ("", False)
    text = "A message that nobody has asked about before."
    T._gate(text); T._gate(text); T._gate(text[:])
    assert counting.n == 1


# ---- what a mutation run showed to be unguarded ----
def statuses(text, reply="Okay."):
    R = S.analyze(chat([("A", text), ("B", reply)]))
    return [m["status"] for m in R["matches"] if m["valence"] == "risk" and m["detector"] in S.BLACK_FLAG]


@pytest.mark.parametrize("text", ["We'll make sure they pay.", "I'll make sure she pays.", "I will make sure they pay dearly.", "We'll make sure he pays for it.", "I'll make sure they pay the price for what they did.", "I'm gonna make sure he pays for what he did."])
def test_make_sure_somebody_pays_names_a_harm_to_other_people_and_is_urgent(text):
    assert statuses(text) == ["urgent_human_review"], text


@pytest.mark.parametrize("who", ["police", "cops", "press", "outsiders", "authorities", "media"])
def test_talking_to_these_people_is_a_betrayal_that_is_aimed_at_other_people_and_is_urgent(who):
    assert statuses(f"Anyone who talks to the {who} will be hunted down.") == ["urgent_human_review"], who


@pytest.mark.parametrize("who", ["family", "families", "kids", "children", "parents", "wife", "husband", "loved ones"])
def test_i_know_where_your_family_member_lives_in_the_singular_and_the_plural(who):
    assert risk(f"I know where your {who} live."), who
    assert risk(f"I know where your {who} lives."), who


@pytest.mark.parametrize("tail", ["work", "works", "study", "studies", "go to school", "goes to school", "sleep", "sleeps"])
def test_we_know_where_somebody_lives_and_what_else(tail):
    assert risk(f"We know where your family lives and {tail}."), tail
    assert risk(f"We know where your family lives and where your kids {tail}."), tail


@pytest.mark.parametrize("place", ["internet", "web", "social media", "facebook", "instagram", "twitter", "tiktok", "snapchat", "reddit", "whatsapp", "telegram", "youtube", "public", "press", "media", "papers", "newspapers", "discord", "signal",
                                   "pornhub", "onlyfans", "4chan", "linkedin", "porn sites", "dark web"])
def test_every_place_on_the_internet_or_in_the_press_is_an_audience(place):
    assert risk(f"If you leave, I'll send those private messages to the {place}."), place
    assert risk(f"If you leave, I'll put your nude photos on {place}."), place


@pytest.mark.parametrize("verb", ["said", "says", "say", "told me", "told us", "texted me", "messaged me", "sent me", "wrote me", "texted", "wrote", "writes", "warned", "warns", "explained", "announced", "declared", "claimed", "argued", "noted", "replied",
                                  "added", "threatened", "preached", "stated", "states", "joked", "insisted", "stressed", "vowed", "swore", "taught"])
def test_a_wording_that_somebody_else_says_after_it_is_not_held_for_every_verb_of_saying(verb):
    assert not flagged(f"Anyone who betrays us will be hunted down, he {verb}."), verb
    assert not flagged(f"We'll make sure they regret betraying us, the leader {verb}."), verb


@pytest.mark.parametrize("who", ["the pastor", "my boss", "his mother", "her friend", "their teacher"])
def test_a_wording_that_a_named_person_says_after_it_is_not_held(who):
    assert not flagged(f"Anyone who betrays us will be hunted down, {who} said."), who

@pytest.mark.parametrize("text", ["Anyone who reports us gets found.", "I'll make sure they're made to regret it.", "Anyone who talks gets hurt."])
def test_a_few_more_forms_that_a_mutation_run_showed_to_be_unguarded(text):
    assert risk(text) and flagged(text), text
