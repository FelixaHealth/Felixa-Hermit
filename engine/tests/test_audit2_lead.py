"""Leftovers of the second fix wave, found when the lead put the owners' work together: words that must be the same on the server and on the page, an example given back by a model, a loop of three steps,
a name with a tag, a question about danger sent to the route model. Pretend callers and made-up text only; no network, no real model."""
import asyncio, json, re
from pathlib import Path
import pytest

from ptb_app import big_picture, callers, categories, chat, chat_topics, hints, main as app_main, pattern_detect as pd, patterns_ai as pai
from test_patterns_ai import prepared_for, window_of, NAMES, LOOP

WEB = Path(__file__).resolve().parent.parent / "web"


# ---- one name for the Claude command, everywhere the person reads it ------------------------------------------------------------------------------------------------------------------------

def test_the_claude_command_is_called_the_claude_command_in_every_server_sentence():
    assert callers.plain("claude_cli_missing") == "The Claude command was not found on this computer."
    src = (Path(app_main.__file__)).read_text(encoding="utf-8")
    assert "Claude app" not in src and "Uses the Claude command on this computer and your own Claude login." in src and "The Claude command was not found on this computer." in src


# ---- the Ask Felixa tick says what the prompt holds ---------------------------------------------------------------------------------------------------------------------------------------

def test_the_chat_tick_names_the_earlier_questions_and_the_facts_of_the_file():
    for claude in (True, False):
        t = app_main_chat_tick(claude)
        assert "My questions in this chat" in t and "a summary of my file and results" in t and "P1 and P2" in t and "Short quotes are sent only if I ask for them." in t
        assert ("through my Claude login" in t) is claude
    js = (WEB / "js" / "wording.js").read_text(encoding="utf-8")
    assert app_main.CHAT_CONSENT_TEXT["claude_cli"] in js and app_main.CHAT_CONSENT_TEXT["anthropic"] in js            # the page keeps the server's words letter for letter (it also takes them from /api/options, `chat_consent_text`)


def app_main_chat_tick(claude):
    """The words `_consent` of main.py writes (the function lives inside create_app; its text is built from these pieces)."""
    return app_main.CHAT_CONSENT_TEXT["claude_cli" if claude else "anthropic"]                    # one text, written in main.py (CHAT_TICK), given to the page in /api/options and again in `consent_needed`


# ---- a question with wording about danger is never sent to the route model (the Focus question) ---------------------------------------------------------------------------------

def _plan(free, calls):
    async def caller(system, user, model, schema):
        calls.append(user); return json.dumps({"categories": ["pressure"]}), None
    return app_main._focus_plan({"engine": {"key": "claude_cli", "model": "m"}, "focus": {"free_text": free}}, caller)


@pytest.mark.parametrize("free", ["Is he going to hurt me if I say no?", "Did she threaten to kill someone in these messages?", "He says he will beat him up. Which question is this?"])
def test_a_focus_question_with_danger_wording_does_not_reach_the_route_model(free):
    calls = []; plan = _plan(free, calls)
    assert calls == [] and plan["free_text"] == free


def test_an_ordinary_focus_question_still_reaches_the_route_model():
    calls = []; plan = _plan("Does anyone keep asking after a no?", calls)
    assert len(calls) == 1 and "pressure" in plan["routed"] or categories.ID_OF["pressure"] in plan["routed"]


# ---- the promise about messages with danger words says it can miss some -----------------------------------------------------------------------------------------------------------------

def test_no_answer_promises_that_messages_with_danger_words_are_not_read():
    assert "does not read" not in chat.HANDOFF_REPLY and "I did not read or keep" not in chat.HANDOFF_REPLY and "Nothing you wrote was sent to an AI." in chat.HANDOFF_REPLY
    a = chat_topics.unread_answer(None)
    assert a.startswith("Felixa sets aside messages that use clear words about threats or self-harm. It works best in English, Polish and Spanish, and it can miss some.") and "does not read" not in a
    res = {"summary": {"messages_handoff": 2, "not_assessable": 0, "ignored_lines": 0}}
    b = chat_topics.unread_answer(res)
    assert "Felixa set aside 2 messages" in b and "They are not analysed and not shown." in b and "Felixa does not read, keep or show" not in b
    c = chat_topics.unread_answer({"summary": {"messages_handoff": 1, "not_assessable": 0, "ignored_lines": 0}})
    assert "It is not analysed and not shown." in c


# ---- a name with a tag in square brackets ---------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_tag_in_square_brackets_is_not_part_of_the_short_name():
    assert big_picture.first_names(["[Work] Ben", "Ann Lee"]) == {"[Work] Ben": "Ben", "Ann Lee": "Ann"}
    assert big_picture.first_names(["[Work] Ben Hall", "Ann Lee"]) == {"[Work] Ben Hall": "Ben", "Ann Lee": "Ann"}
    assert big_picture.first_names(["[Work] Ben", "Ben"]) == {"[Work] Ben": "[Work] Ben", "Ben": "Ben"}          # two people would be "Ben": the whole names stay
    assert big_picture.first_names(["Ann Lee", "Ann Kim", "Bo"]) == {"Ann Lee": "Ann Lee", "Ann Kim": "Ann Kim", "Bo": "Bo"}
    assert big_picture.first_names(["[Work]", "Ann"]) == {"[Work]": "[Work]", "Ann": "Ann"}                       # nothing is left of the name: it stays as it is
    assert big_picture.first_names([]) == {}


def test_the_headline_of_the_big_picture_does_not_start_with_a_tag():
    rows = [(("[Work] Ben" if w == "Sam Lee" else "Ann Lee"), t) for w, t in LOOP]
    msgs = [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows, 1)]
    plist = pd.to_api(pd.select(pd.detect(msgs), "balanced"), [])[0]
    bp = big_picture.build(plist, ["[Work] Ben", "Ann Lee"], 9)
    assert bp["headline"] == "Ben keeps asking while Ann keeps setting limits" and "[Work]" not in bp["paragraph"]


# ---- the example of a prompt, given back with other spacing, is not a finding -----------------------------------------------------------------------------------------------------------

def _example_window():
    rows = [("Sam Lee", "Hello"), ("Alex Rowe", "Hi"), ("Sam Lee", "Can we meet on Friday?"), ("Alex Rowe", "Not this week."), ("Sam Lee", "Please, just one coffee."),
            ("Alex Rowe", "No, I said not now."), ("Sam Lee", "One more try, please?"), ("Alex Rowe", "No.")]
    return window_of(prepared_for(rows))


def test_the_example_pattern_of_the_prompt_given_back_is_refused_and_a_different_one_is_kept():
    win = _example_window(); stats = {}                                                                     # (wave 3: the example cites message numbers no chat has, -4 to 0; a real loop on messages 3 to 7 is no copy)
    copy = {"patterns": [{"key": "pressure_loop", "strength": 2, "counter_evidence": [], "steps": [{"n": n, "step": s} for n, s in pai.EXAMPLE_STEPS]}]}
    assert pai.validate(copy, win, NAMES, stats=stats) == [] and stats["rejected"]["example_copy"] == 1
    real = {"patterns": [{"key": "pressure_loop", "strength": 2, "counter_evidence": [], "steps": [{"n": n, "step": s} for n, s in zip(range(3, 8), ("ask", "decline", "reask", "decline", "reask"))]}]}
    assert len(pai.validate(real, win, NAMES)) == 1                                                        # the messages of the OLD example, strength 2, no counter-evidence: a real answer on this chat, kept
    four = json.loads(json.dumps(real)); four["patterns"][0]["steps"] = four["patterns"][0]["steps"][:4]
    assert len(pai.validate(four, win, NAMES)) == 1                                                        # four of the five steps is a pattern as well


def test_the_example_hint_of_the_prompt_given_back_is_refused_and_the_same_words_on_other_messages_are_kept():
    win = _example_window()
    obs = {"category_id": "pressure", "what_we_noticed": hints.EXAMPLE_SENTENCE, "message_numbers": [3, 5, 7], "strength": 2, "kind": "pattern", "counter_evidence": "Another message shows a warm reply."}
    assert hints.validate({"observations": [obs]}, win, {}) == []
    assert hints.validate({"observations": [dict(obs, what_we_noticed=hints.EXAMPLE_SENTENCE.replace(".", " "))]}, win, {}) == []      # other spacing and marks
    assert len(hints.validate({"observations": [dict(obs, message_numbers=[3, 5])]}, win, {})) == 1
    assert len(hints.validate({"observations": [dict(obs, category_id="trust")]}, win, {})) == 1
    assert hints.EXAMPLE_SENTENCE in hints.system_prompt() and "[3,5,7]" in hints.system_prompt().replace(" ", "")          # the constants are the example of the prompt


# ---- a loop of three steps does not run "from message 5 to message 5" -------------------------------------------------------------------------------------------------------------------

def test_a_loop_of_three_steps_runs_from_the_first_step_to_the_last():
    rows = [("Sam Lee", "You are wonderful."), ("Alex Rowe", "Thanks."), ("Sam Lee", "You are the best thing."), ("Alex Rowe", "Ok."), ("Sam Lee", "I have never felt like this.")]
    by_n = window_of(prepared_for(rows)); v = {"key": "love_bombing", "roles_who": {"sender": "Sam Lee"}, "steps_raw": [(1, "pull"), (3, "pull"), (5, "pull")], "strength": 2, "counter": [], "note": None}
    inst = pai.to_instance(v, by_n, ["Sam Lee", "Alex Rowe"])
    assert inst["loop"] == {"repeats": 2, "from_n": 1, "to_n": 5}
    v5 = dict(v, steps_raw=[(1, "pull"), (2, "reply"), (3, "pull"), (4, "reply"), (5, "pull")]); inst5 = pai.to_instance(v5, by_n, ["Sam Lee", "Alex Rowe"])
    assert inst5["loop"] is not None and inst5["loop"]["from_n"] == 3 and inst5["loop"]["to_n"] == 5               # five steps: the loop is the last three, as before
