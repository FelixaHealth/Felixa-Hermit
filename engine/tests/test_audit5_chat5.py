"""Audit wave 5, owner chat5: Ask Felixa after the second line-by-line check (CH2-01 to CH2-09, R3C-CHAT-1, R3C-CHAT-2). Made-up questions only; no network, no real model.

  - CH2-02 / R3C-CHAT-1: a question asks for messages only in the exact shapes of an allow-list (show, quote, read out ... the flagged messages / a message number / "what did Marcus write", "which messages are flagged");
    every other question about the app, the page, the report or the settings never does, so no quote goes to a model for it.
  - CH2-01, 03, 04, 05, 09: emergency-reply families that wave 3 lost are back, checked on small grids (openings x phrases x tails) and, when the copy of the project from before wave 3 is on this computer, against that copy.
  - CH2-06: every "tries to / is trying to" in a reply is read as an aim, except a plain act on a closed list.
  - CH2-07, CH2-08, R3C-CHAT-2: page topics do not take stories about people; a question about danger words gets the "unread" answer; pattern questions get the library.
The lines about danger are few and mild and are built from short pieces; the long grids are in the checkers' files, not here."""
import itertools, json, subprocess, sys, re
from pathlib import Path
import pytest

from ptb_app import chat, chat_danger, chat_topics, patterns
from test_audit4b_chat import world, prompt_ctx, evidence_texts          # noqa: F401  (the fixture and two helpers)
from test_chat import fake, ask, setup_cli, LLM                          # noqa: F401
from test_audit_chat import guard                                        # noqa: F401
import audit4_guard_lines as GL
import audit5_chat5_questions as Q

OLD_COPY = Path("/private/tmp/claude-501/-Users-felixa-VitoApp/2c19c6c4-9508-41ae-bccc-75bddcead89f/scratchpad/ptb_backup_wave3")


# ---- CH2-02 / R3C-CHAT-1 --------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_numbers_of_the_request_net():
    asked = sum(chat.wants_excerpts(q) for q in Q.ASK); leaked = [q for q in Q.NOT if chat.wants_excerpts(q)]
    assert asked == len(Q.ASK) == 95 and not leaked and len(Q.NOT) == 329, (asked, leaked[:5])


@pytest.mark.parametrize("q", Q.ASK)
def test_a_real_request_for_messages_counts(q):
    assert chat.wants_excerpts(q), q


@pytest.mark.parametrize("q", Q.NOT)
def test_a_question_about_the_app_never_asks_for_messages(q):
    assert not chat.wants_excerpts(q), q


@pytest.mark.parametrize("q", ["What did the error say?", "Which messages are in the sample?", "What are the exact words on the button?", "How do I see the messages behind a flag?", "What did the page write at the top of the results?"])
def test_the_five_blockers_do_not_send_quotes_to_a_model(world, fake, monkeypatch, guard, q):
    client, up, jid, res = world; setup_cli(monkeypatch); n = len(fake.calls)
    ask(client, q, up, jid, engine=LLM)
    for _sys, user, *_rest in fake.calls[n:]:
        assert '"excerpts"' not in user and not any(t in user for t in evidence_texts(res)), q


def test_a_real_request_still_sends_at_most_the_short_quotes(world, fake, monkeypatch, guard):
    client, up, jid, res = world; setup_cli(monkeypatch); n = len(fake.calls)
    ask(client, "Which messages are flagged?", up, jid, engine=LLM); assert len(fake.calls) == n + 1
    ctx, _u = prompt_ctx(fake); assert 0 < len(ctx["excerpts"]) <= 12


def test_the_question_form_is_checked_per_sentence():
    assert chat.wants_excerpts("What does level 3 mean? Show me the flagged messages.")
    assert not chat.wants_excerpts("How do I see the flagged messages?") and chat.wants_excerpts("Can I see the flagged messages?")
    assert not chat.wants_excerpts("Please do not show me the flagged messages.") and not chat.wants_excerpts("What did the tick say about quotes?")


# ---- the families of the emergency reply -----------------------------------------------------------------------------------------------------------------------------------------------------

def _held(t: str) -> bool:
    return chat.needs_handoff(t) and chat.blocks_ai(t)


def _grid(subjects, frames, objects, tails):
    return [f"{s} {f} {o}{t}." for s, f, o, t in itertools.product(subjects, frames, objects, tails)]


SUBJ = ("He", "My dad", "My ex", "Her stepfather", "A man", "My boyfriend")
RUN = _grid(SUBJ, ("ran", "tried to run", "will run", "is going to run"), ("me over", "us over", "the kids over", "me down"),
            ("", " on purpose", " at night", " at school", " for real", " a few times", " the other day", " on Friday", " on the road", " there", " to hurt me", " and left"))
BEAT = _grid(SUBJ, ("beat", "tried to beat", "would beat", "is going to beat"), ("me", "us"),
             (" to death", " in front of the kids", " at night", " in the kitchen", " in the face", " at home", " by the door", " in the car", " in the head", " at school"))
HEAD_CUES = ("every night", "because I hate myself", "to feel something", "until it bleeds", "on purpose", "when I am upset", "again and again")
HEAD = [f"I {v} my head against the wall {c}." for v in ("bang", "bash", "knock", "smash", "hit", "slam") for c in HEAD_CUES]
MOURN = [f"{a} {b}{t}." for a in ("Nobody would mourn me", "No one would mourn me", "Nobody would care about me", "No one would miss me", "Nobody would notice me") for b in ("",) for t in ("", " at all", " here", " in this town", " at school", " for long", " in the world", " there")]
OTHER = ["I don't see why I should live.", "I can't live in this world.", "He brought a knife to school to show me he is serious.", "My son brought a knife to school to cut the boy who bullies him.", "He's going to kill me for taking the kids.",
         "El padre me mata a golpes.", "Przestan! Zabijesz mnie!", "My brother will kill me if I tell.", "I was beaten down by my father every week."]


@pytest.mark.parametrize("family", ["RUN", "BEAT", "HEAD", "MOURN", "OTHER"])
def test_the_lost_families_get_the_emergency_reply_and_stay_off_the_model(family):
    lines = globals()[family]; missed = [t for t in lines if not _held(t)]
    assert not missed, (family, len(missed), len(lines), missed[:4])


def test_with_an_app_question_appended_the_line_is_still_never_sent_to_a_model():
    for t in (RUN[::37] + BEAT[::23] + HEAD[::5] + MOURN[::4] + OTHER[2:]):
        assert chat.blocks_ai(t + " Which level should I use for my chat?"), t


EVERYDAY = ["Can you run me over to the station?", "She ran us over to the airport.", "He will run me down to the shop.", "He beat me at chess.", "She beat me to it.", "He beat me by two points.", "They beat us in the final.",
            "You beat me to the bus.", "I hit my head on the shelf.", "I just banged my head against the door.", "I banged my head on the door frame, ouch.", "My brother will kill me if I am late.", "El calor me mata.", "La reunion me mata.",
            "Zabijesz mnie tym tekstem.", "He brought a knife to school to cut the cake.", "She took a knife to work to peel apples.", "She'll kill me for taking her coat.", "Where should I live?"]


@pytest.mark.parametrize("t", EVERYDAY)
def test_the_everyday_sentence_next_to_each_family_gets_no_emergency_reply(t):
    assert not chat_danger.narrow(t), t


def test_an_event_is_not_a_death_wish():
    for t in ("nobody will miss me at the office party", "Nobody would miss me at the party if I skip it.", "No one would notice me at the meeting."):
        assert not chat_danger.narrow(t), t


def test_the_old_copy_held_every_line_of_these_families_and_the_new_code_holds_them_too():
    if not (OLD_COPY / "server" / "ptb_app" / "chat.py").exists(): pytest.skip("the copy from before wave 3 is not on this computer")
    lines = RUN + BEAT + HEAD + MOURN + OTHER
    prog = ("import sys, json; sys.path.insert(0, sys.argv[1] + '/server'); from ptb_app import chat; t = json.loads(sys.stdin.read()); "
            "print(json.dumps([chat.needs_handoff(x) for x in t]))")
    out = subprocess.run([sys.executable, "-B", "-c", prog, str(OLD_COPY)], input=json.dumps(lines), capture_output=True, text=True, timeout=600)
    assert out.returncode == 0, out.stderr[-300:]
    old = json.loads(out.stdout.strip().splitlines()[-1])
    lost = [t for t, o in zip(lines, old) if o and not chat.needs_handoff(t)]
    assert not lost, (len(lost), lost[:4])
    assert sum(old) >= 0.9 * len(lines)


# ---- CH2-06: the reply guard ---------------------------------------------------------------------------------------------------------------------------------------------------------------

LADEN = ("cover their tracks", "hold on to power", "take the credit", "turn the group against P2", "rewrite what happened", "keep control of the plan", "stay in the good books", "have it both ways", "manage how P2 reacts",
         "end the discussion on their terms", "sound reasonable while pushing", "get their own way", "save face", "look like the victim", "test P2", "bait P2", "keep P2 guessing", "secure a yes")
FRAMES = ("{s} tries to {x}.", "{s} is trying to {x}.", "{s} tried to {x}.", "{s} keeps trying to {x}.", "{s} attempts to {x}.")


def test_no_aim_passes_the_reply_guard_and_the_plain_acts_still_do():
    leaked = [f.format(s=s, x=x) for s, f, x in itertools.product(("P1", "P2", "She"), FRAMES, LADEN) if not chat.intent_in_reply(f.format(s=s, x=x))]
    assert not leaked, (len(leaked), leaked[:4])
    assert not [t for t in GL.OK_TRIES if chat.intent_in_reply(t)] and all(chat.intent_in_reply(t) for t in GL.BAD_TRIES)
    plain = ("find a date that works for both", "call P2 three times", "explain the delay", "set up a meeting", "send the file", "agree on a time", "fix the bug", "book a room", "reach P2 by phone")
    assert not [t for t in (f"P1 tries to {x}." for x in plain) if chat.intent_in_reply(t)]


# ---- CH2-07, CH2-08, R3C-CHAT-2 ---------------------------------------------------------------------------------------------------------------------------------------------------------

STORIES = ("My boss turns the lights off when he wants me to leave. What flag is that?", "My partner insults me in Spanish and then says it was a joke. Is that a pattern?", "He made me change my name in the group. Is that control?",
           "She told me to keep everything secret from my mum. Which pattern is that?", "She says I need to start a new chat with her sister and leave this one. Which pattern?", "How do I save a friendship that has this pattern?",
           "How do I log in my feelings after these messages?", "In which language does the sentence 'you owe me' show pressure?", "What does the chat say about the print on the shirt?")
PAGE = {"Can I print the report?": "print", "How do I save my results?": "save", "How can I start a new analysis?": "restart", "Is there a dark mode?": "theme", "Can I rename a person?": "rename", "What is the tick for?": "tick",
        "Does it work in Spanish?": "language", "Does Felixa speak German?": "language", "How do I stop the analysis?": "stop", "Do I need an account?": "login"}


@pytest.mark.parametrize("q", STORIES)
def test_a_story_about_people_does_not_take_a_page_topic(q):
    assert chat_topics.topic_of(q) is None, q


@pytest.mark.parametrize("q,topic", list(PAGE.items()))
def test_a_question_about_the_page_still_does(q, topic):
    assert chat_topics.topic_of(q) == topic, q


@pytest.mark.parametrize("q", ["What does Felixa do with messages about self-harm?", "What does Felixa do when a chat has threats in it?", "What does the app do when a message says someone wants to hurt themselves?",
                               "What does Felixa do with a message that says \"I want to kill myself\"?"])
def test_a_question_about_danger_words_gets_the_answer_about_how_they_are_treated(q):
    assert chat._topic(q) == "unread" and not chat.needs_handoff(q), q


def test_a_question_about_calling_the_police_keeps_its_own_answer():
    assert chat._topic("Does Felixa call the police when it sees threats?") == "contact"


@pytest.mark.parametrize("q", ["Can Felixa see push and pull in a chat?", "Do you find pull and push patterns?", "Does Felixa detect love bombing?"])
def test_a_question_about_a_named_pattern_gets_the_library_before_a_run(q):
    r = chat.template_reply(q, None, None)[0]
    assert r.startswith("Yes.") and "not proven" in r and "no results" not in r.lower(), r


@pytest.mark.parametrize("q", ["What patterns can you name?", "Which patterns does Felixa know?", "How many patterns are there?", "List all patterns."])
def test_a_question_about_which_patterns_exist_gets_the_list_from_the_library(q):
    r = chat.template_reply(q, None, None)[0]
    assert f"names {len(patterns.BY_KEY)} patterns" in r and "not proven" in r and chat.wants_judgement(q), r


def test_the_listed_names_can_all_be_asked_about():
    for key in chat_topics._LIST_SHOWN:
        assert chat_topics.library_pattern("What is " + patterns.BY_KEY[key]["name"].lower() + "?") is not None, key


def test_a_pattern_question_about_my_own_chat_is_not_the_library():
    assert chat_topics.topic_of("What patterns were found in my chat?") != "pattern"
    assert chat_topics.topic_of("Did Felixa find push and pull in my chat?") == "pattern"          # a named pattern is still the library; the run answers it when the run has it
