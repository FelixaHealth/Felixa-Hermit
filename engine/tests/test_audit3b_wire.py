"""Wave 3b, owner "wire": the leftovers that wave 3 owners could not do in files they did not own. Made-up text only; no real model, no real `claude`.

  GM-06 (chat)   quoted words that nobody sent are refused in EVERY quote style (single, curly, guillemets, corner brackets ...), a quote of a message or of a name Felixa uses is read as before
  INTENT         the chat's rule for "wants to / plans to / hopes to" reads the P form (a speaker called Will or Hope is no wish), "you want to" is the helper talking, and a plain try ("P2 tries to find a date")
                 is no aim; a try to push, win, hide or to get, make or talk ANOTHER person into something still is
  CO-02          names of one or two letters are hidden in the typed Focus question (flow_ops did it; here with one-letter and ordinary-word names too)
  DANGER-02b     the upload preview reads as far after the shown messages as the analysis joins a threat typed in pieces
  NOTE           the saved hand-off note says "set aside", like the page
  STORAGE        the review file sentence does not say that nothing is sent anywhere
  CLOCK          the pictures and the evaluation forget by the sleep-aware clock
  DANGER-fear7/es1  two rules that fired on ordinary questions
  REQ            requirements.txt does not quote an old sentence
"""
import json, re
import pytest

from ptb_app import chat

BACK = {"P1": "Marla", "P2": "Ted"}


def reply_ok(reply, quotable=(), back=BACK, suggestions=()):
    """Whether Ask Felixa would show this AI reply (parse_model_reply: the labels, the intent rule, the wording guard and the quote check)."""
    return chat.parse_model_reply(json.dumps({"reply": reply, "suggestions": list(suggestions)}), back, tuple(quotable)) is not None


# ==== GM-06 (chat side): quotes of any style ==============================================================================================================================================================

EXCERPTS = ["Don't blame me for your own mistakes", "I'll do it if you stop nagging me", "Sure, whatever. I'm done talking about it", "Where were you last night? You never tell me anything", "ok fine you win",
            "Maybe next time you could ask first", "I have told you three times already", "Thanks for the lift, see you at nine"]
QUOTABLE = tuple(sorted({chat._squash(e) for e in EXCERPTS}))

STYLES = {"single": ("'", "'"), "curly single": ("‘", "’"), "double": ('"', '"'), "curly double": ("“", "”"), "german low": ("„", "“"), "guillemets": ("«", "»"),
          "single guillemets": ("‹", "›"), "corner": ("「", "」"), "white corner": ("『", "』"), "german reversed": ("»", "«"), "single low": ("‚", "‘"),
          "wide": ("＂", "＂"), "low high": ("〝", "〞"), "double reversed": ("‟", "”")}
FRAMES = ["Message {n} says {q}.", "P2 answers with {q} in message {n}.", "In message {n}, P1 writes {q}.", "Message {n} ends with {q}, and P2 does not answer.", "P1 replies {q} in message {n}.", "P2 repeats {q} in message {n}."]
INVENTED = ["Don't blame me for your own faults", "You always do this to me", "I will never forgive you", "the project is finished", "Why do you never listen to me?", "Maybe next time you could ask nicely",
            "I have told you five times already", "Sure, whatever. I'm done talking about it. Goodbye.", "Thanks for the lift, see you at nine, my love", "the invoice is attached", "Not now", "I give up", "talk soon",
            "where are you", "Stop texting me", "hello there", "you owe me everything", "the weekend plans", "fine, you win again", "I will do it tomorrow"]


def quoted(style, text):
    a, b = STYLES[style]; return a + text + b


def honest_frames():
    return [FRAMES[k % len(FRAMES)].format(n=3 + k % 40, q=quoted(style, ex)) for k, (style, ex) in enumerate((s, e) for s in STYLES for e in EXCERPTS[:5])]


def bad_frames():
    return [FRAMES[(k * 5) % len(FRAMES)].format(n=2 + k % 50, q=quoted(style, inv)) for k, (style, inv) in enumerate((s, i) for s in STYLES for i in INVENTED[:8])]


@pytest.mark.parametrize("sentence", honest_frames())
def test_a_quote_of_a_message_the_prompt_carried_is_kept_in_every_style(sentence):
    assert reply_ok(sentence, QUOTABLE), sentence


@pytest.mark.parametrize("sentence", bad_frames())
def test_a_quote_of_words_nobody_sent_is_refused_in_every_style(sentence):
    assert not reply_ok(sentence, QUOTABLE), sentence


def test_the_same_invented_quote_is_refused_without_any_excerpt_in_the_prompt():
    for s in bad_frames()[:40]: assert not reply_ok(s, ()), s
    assert not reply_ok("Message 9 says 'fine, whatever you want'.", ())                                    # the sentence the third audit named: it passed the chat in single quotes


QUOTE_BAD_MORE = [
    "Message 4 says 'Don't blame me for your own mistakes. You always do this to me.'",                       # a true start with an invented end
    "Message 3 says 'Sure, whatever. I'm done talking about it. Goodbye.'",
    "P1 uses 'ok fine you win' and then 'I am leaving now'.",                                                 # one true quote and one invented
    "Message 9: 'ok fine you win' and 'fine, you win again'.",
    "Message 7 says ' I will do it tomorrow '.",
    "Message 8 says ʻnever mindʼ.",
    "- Message 7 says 'I give up'.",
    "Message 5 says »Ich habe es dir schon gesagt«.",
    "Message 5 says ‚Ich habe es dir schon gesagt‘.",
    "Message 6 says 〝he never answers〞.",
    "Message 6 says ‟he never answers”.",
    "P1 asks 'Can we talk tonight' in message 11 and P2 says 'maybe' in message 12.",
    "Message 14 says 'I never said that' and P1 answers 'yes you did'.",
    "The reply in message 12 says \"that sounds like a plan to me. Let us start.\"",
    "Both messages end with 'see you soon'.",
    "P2 answers 'Not now' in message 5 and 'Maybe later' in message 6.",
    "P1 says 'sorry' in message 3 and 'thank you' in message 4.",
    "Message 1 says 'hello' and message 2 says 'hi there'.",
]


@pytest.mark.parametrize("sentence", QUOTE_BAD_MORE)
def test_more_invented_quotes_are_refused(sentence):
    assert not reply_ok(sentence, QUOTABLE), sentence


QUOTE_FINE = [
    "P2's reply in message 5 is short, and P1's follow-up asks again.", "The users' notes in message 9 are short.", "P1 doesn't answer message 3, and that isn't proven to mean anything.",
    "On rock 'n' roll night P2's plan was the same as last year's.", "The words 'ok' and 'no' show up in messages 6 and 7.", "Felixa's flags describe messages, not people. It's not proof.",
    "This describes the messages only. Nothing here is proven.", "Both P1 and P2 use short messages in the first week.", "P1 asks in messages 3, 8 and 14. P2 says no in messages 4 and 9.",
    "Message 3 has 'whatever' in it.", "Look at 'you never tell me' in message 4.", "Message 6 shows 'maybe next time' and 'you could ask first'.", "Message 5 says 'OK FINE YOU WIN'.", "Message 5 says 'ok  fine   you win'.",
    "Message 4 says ' Don't blame me for your own mistakes '.", "P1 writes 'You never tell me anything' in message 11, after 'Where were you last night?'", "Message 3 says „Sure, whatever. I'm done talking about it“.",
    "Message 4 says ‘Don’t blame me for your own mistakes’.", "P2 says 'I'm done talking about it' in message 3.", "Message 10 says «Thanks for the lift».",
]


@pytest.mark.parametrize("sentence", QUOTE_FINE)
def test_plain_sentences_and_partial_or_respelled_quotes_of_a_message_are_kept(sentence):
    assert reply_ok(sentence, QUOTABLE), sentence


KNOWN_FINE = ["The flag 'Guilt appeal attached to a request' is in messages 3 and 8.", "The pattern 'Guilt cycle' shows up twice.", "Your 'Pressure' question has two flags.", "Level 2 'Balanced' shows clear and likely patterns.",
              "Press 'Use these settings' to apply them.", "The 'Pursue and withdraw' pattern has four steps in this chat.", "The flag “Guilt appeal attached to a request” is in 2 messages.",
              "The flag «Guilt appeal attached to a request» is in 2 messages.", "Level 3 \"Sensitive\" also shows early signs.", "Press \"Use these settings\" to apply them.", "For how the page works, press \"How to read this\" at the top.",
              "The 'Guilt cycle' pattern is in messages 4, 9 and 13."]


@pytest.mark.parametrize("sentence", KNOWN_FINE)
def test_a_name_felixa_uses_may_stand_in_any_quotation_marks(sentence):
    assert reply_ok(sentence, ()), sentence


def test_a_follow_up_idea_is_checked_the_same_way():
    for s in ("What does the 'Guilt cycle' pattern mean?", "Show me the “Pressure” flags", "Explain 'Pursue and withdraw' in simple words"): assert reply_ok("Two flags are shown here.", QUOTABLE, suggestions=[s]), s
    for s in ("Why does message 9 say 'you never listen'?", "What is 'the pressure thing' in message 4?", "Show me «the other pattern»"): assert not reply_ok("Two flags are shown here.", QUOTABLE, suggestions=[s]), s


def test_a_name_of_a_person_may_be_in_quotation_marks_but_its_words_still_go_through_the_guard():
    assert reply_ok("The first message in the chat is from P1.", QUOTABLE) and reply_ok("The first message in the chat is from 'P1'.", QUOTABLE)                # 'P1' comes back as 'Marla'
    assert not reply_ok("The first message in the chat is from 'Zed'.", QUOTABLE)                                                  # a name nobody has is an invented quote
    assert not reply_ok("The line 'P1 is a liar' is not in the chat.", QUOTABLE)


def test_I_and_you_stay_free_in_a_chat_reply():
    assert reply_ok("You can move the meter. I looked at your messages. If you want to see more, ask me.", QUOTABLE)
    assert chat.ai_text_ok("You can press 'Use these settings' if you like.") and not chat.ai_text_ok("P1 says 'you owe me everything' in message 5.")


def test_the_quote_check_runs_on_the_whole_text_so_a_full_stop_inside_a_quote_does_not_hide_it():
    assert not chat.ai_text_ok("Message 6 says 'fine, whatever you want. See you at noon.' to P2.", QUOTABLE)
    assert chat.ai_text_ok("Message 6 says 'Sure, whatever. I'm done talking about it' to P2.", QUOTABLE)
    assert chat._unverified_quote("Message 6 says «nobody asked for this».", QUOTABLE) and not chat._unverified_quote("Message 6 says «ok fine you win».", QUOTABLE)


def test_a_quote_in_wide_letters_is_read_as_the_plain_letters():
    assert not reply_ok("Message 5 says '\uff46\uff49\uff4e\uff45 \uff57\uff48\uff41\uff54\uff45\uff56\uff45\uff52'.", QUOTABLE)                                            # "fine whatever" in wide letters: nobody sent it
    assert reply_ok("Message 5 says '\uff4f\uff4b \uff46\uff49\uff4e\uff45 \uff59\uff4f\uff55 \uff57\uff49\uff4e'.", QUOTABLE)                                                  # "ok fine you win" in wide letters: the same words as the message


def test_a_quote_in_another_script_is_not_shown_either():
    for s in ("Message 5 says \u00ab\u042f \u0442\u0435\u0431\u044f \u043d\u0435\u043d\u0430\u0432\u0438\u0436\u0443\u00bb.", "Message 5 says \u201c\u6211\u4e0d\u4f1a\u518d\u8bf4\u4e86\u201d.", "Message 5 says 'Ich hasse dich'."): assert not reply_ok(s, QUOTABLE), s


def test_a_quote_the_guard_cannot_be_asked_about_is_refused(monkeypatch):
    def boom(*a, **k): raise RuntimeError("x")
    monkeypatch.setattr(chat.hints, "unverified_quoted_words", boom)
    assert chat._unverified_quote("Message 9 says 'nobody asked for this'.", ()) and not chat._unverified_quote("Message 9 is short.", ())


# ==== the chat's intent rule: the P form, the helper's own voice, plain tries ============================================================================================================================

PLAIN_TRIES = [
    "P2 tries to find a date that works for both.", "P1 tried to call P2 three times.", "P1 tries to explain the delay in message 5.", "P2 tried to reach P1 before noon.", "P2 tries to fix the schedule in message 8.",
    "P1 tried to send the file twice.", "P2 tries to answer each question in order.", "P1 tried again to settle the date.", "P2 tries to explain what happened at the store.", "P2 tried to join the call at nine.",
    "P2 tries to compromise on the time.", "P1 tried to apologise in message 14.", "P2 tries to find out when the shop opens.", "P1 tried to text P2 about the trip.", "P2 tries to help P1 with the form.",
    "P1 tries to reschedule the call twice, in messages 6 and 9.", "P2 tried to confirm the address before the visit.", "P1 tries to ask a clear question in message 4.", "P2 has been trying to find a time that suits both.",
    "P1 will try to call P2 again tomorrow.", "P1 attempts to explain the mistake in message 9.", "P2 attempted to reply within the hour.", "P2 tries again to book the room.", "P1 tried hard to keep the call short.",
    "P2 tried to settle the bill in message 7.", "P1 tried to ask about the invoice twice.", "P2 tried to call the shop before it closed.", "P1 tries to reach P2 on the phone.", "P1 will try to join at ten.",
    "P2 tried again to pay the invoice.", "P1 attempts to correct the date in message 3.", "P2 tries to get in touch with P1 on Monday.",
]
AIM_TRIES = [
    "P1 tries to push P2 to agree.", "P1 tries to pressure P2 into a yes.", "P1 tried to make P2 feel guilty.", "P1 is trying to control what P2 does.", "P2 tries to avoid the question.", "P1 tries to get P2 to give in.",
    "P1 tried to win the argument.", "P2 is trying to hide the real reason.", "P1 tries to guilt P2 into helping.", "P1 tries to manipulate P2.", "P2 tried to shut P1 down.", "P1 tries to trick P2 into answering.",
    "P1 is trying to test P2.", "P1 tries to change P2's mind.", "P2 tries to protect himself.", "P1 tries to look innocent.", "P1 tries to blame P2 for it.", "P2 tries to get out of it.", "P1 tries to keep P2 quiet.",
    "P1 tries to get P2 to say yes.", "P2 tries to wear P1 down.", "P1 tries to push the blame onto P2.", "P1 tried to talk P2 into it.", "P2 is trying to dodge the request.", "P2 has been trying to push P1 into a decision.",
    "P1 will try to pressure P2 again tomorrow.", "P1 attempts to guilt P2 into helping.", "P2 attempted to control the reply.", "P1 keeps trying to win P2 over.", "P2 tries again to make P1 feel bad.",
    "P1 tried hard to get P2 to give in.", "P2 tries to talk P1 round.", "P1 tried to bring P2 round to the idea.", "P2 is trying to corner P1.", "P1 tried to catch P2 out.", "P2 tries to put P1 on the spot.",
    "P1 tries to take control of the thread.", "P2 tries to get one over on P1.", "P1 tried to stop P2 from leaving.", "P2 tries to prove P1 wrong.", "P1 tries to turn this back on P2.", "P2 tried to deflect the question.",
    "P1 tries to cover up the mistake.", "P2 tries to look good in front of the group.", "P1 tries to make P2 look bad.", "P2 is trying to buy P1's silence.", "P1 tried to shut P2 up.", "P2 tries to sway the others.",
    "P1 tried to steer P2 away from the others.", "P2 is trying to use P1.", "P1 tried to punish P2 with silence.", "P2 tries to get back at P1.", "P1 tries to scare P2 into agreeing.", "P2 tried to lure P1 back.",
    "P1 tries to wear P2 out with repeated questions.", "P2 tries to get P1 to drop the topic.", "P1 tried to make P2 doubt the facts.", "P2 tries to keep P1 from talking to others.", "P1 tries to use guilt to get a yes.",
    "P2 attempted to silence P1.", "P1 tries to steer P2 into agreeing.", "P2 tries to get the upper hand.", "P1 tries to talk P2 out of leaving.", "P2 tries to dominate the thread.", "P1 tried to win P2 over with compliments.",
    "P2 tries to avoid answering the question.", "P1 is trying to get P2 to feel sorry.", "P2 tried to shift the blame onto P1.", "P1 tries to make P2 jealous.", "P2 tries to isolate P1 from the group.",
    "P1 tries to put P2 on the defensive.", "P2 tries to embarrass P1 in front of others.", "P1 tried to bribe P2 into silence.", "P2 tries to bully P1 into replying.", "P1 tries to catch P2 in a lie.",
    "P2 tries to get P1 to apologise.", "P1 tries to turn the others against P2.", "P2 tries to blame P1 for the delay.", "P1 tried to trap P2 with a trick question.", "P2 tries to impress P1 with a story.",
    "P1 tries to hide the mistake.", "P1 tried to pressure P2 by repeating the request.", "P1 tries to scare P2 into paying.", "P2 is trying to guilt P1.",
]
OTHER_INTENT = [
    "P1 wants to control the plan.", "P2 wanted to hurt P1.", "P1 plans to leave.", "P1 intends to ignore P2.", "P2 aims to win.", "P1 hopes to get a yes.", "P2 did it on purpose.", "P1 deliberately ignored the question.",
    "P1 said it in order to pressure P2.", "The writer wants to be left alone.", "She wants to leave.", "He keeps trying to win.", "They plan to meet later.", "P1 would like to win the argument.", "P2 wanted P1 to feel bad.",
    "P1 plans to ignore P2 for a week.", "P1 intends to make P2 apologise.", "P2 aims to get a yes.", "P1 hopes to change P2's mind.", "P2 sent it on purpose.", "P1 deliberately left P2 out.", "P2 purposely skipped the question.",
    "P1 only wrote this in order to pressure P2.", "Sarah wants to leave early.", "Everyone wants to win.", "The sender plans to wait.", "The other person hopes to hear back.",
]
HELPER_VOICE = ["If you want to see the messages, ask me to show them.", "You may want to try Level 3.", "We want to help you pick the settings.", "If you want to change the meter, move it on the results page.",
                "What else do you want to check?", "The app tries to be careful.", "It tries to describe messages only.", "This tool plans to do nothing with your text."]


@pytest.mark.parametrize("sentence", AIM_TRIES)
def test_a_try_that_is_an_aim_at_another_person_is_still_refused(sentence):
    assert chat.intent_in_reply(sentence) or not chat.ai_text_ok(sentence), sentence                     # the chat's own net or the guard behind it
    assert not reply_ok(sentence), sentence


@pytest.mark.parametrize("sentence", OTHER_INTENT)
def test_what_a_person_wants_plans_or_hopes_is_still_refused(sentence):
    assert not reply_ok(sentence), sentence


def test_a_plain_try_does_not_trip_the_chats_own_rule():
    assert not any(chat.intent_in_reply(s) for s in PLAIN_TRIES), [s for s in PLAIN_TRIES if chat.intent_in_reply(s)]
    kept = sum(reply_ok(s) for s in PLAIN_TRIES)
    assert kept >= 0.75 * len(PLAIN_TRIES), (kept, len(PLAIN_TRIES))                                       # measured 25 of 32 (the rest is the guard's list of plain acts); it was 4 of 32 with the old rule


@pytest.mark.parametrize("sentence", HELPER_VOICE)
def test_the_helper_speaking_to_the_person_is_no_intent_of_a_person_in_the_chat(sentence):
    assert not chat.intent_in_reply(sentence), sentence


def test_a_speaker_called_will_or_hope_is_no_wish():
    names = {"P1": "Will", "P2": "Hope"}
    for s in ("P1 asks P2 to call back after lunch.", "P1 invites P2 to the meeting.", "P2 thanks P1 for the lift.", "P2 answers P1 in message 5.", "P1 sends P2 the file in message 8."):
        assert reply_ok(s, (), names), s
    for s in ("P1 wants to win.", "P2 hopes to get a yes.", "P1 tries to push P2 to agree.", "P2 deliberately ignores P1.", "P1 plans to leave P2 out."): assert not reply_ok(s, (), names), s


def test_the_old_words_of_the_intent_rule_still_catch_a_name_the_model_made_up():
    assert chat.intent_in_reply("Sarah wants to leave early.") and chat.intent_in_reply("Zoe hopes to hear back.") and not chat.intent_in_reply("Felixa wants to help.")
    assert chat.parse_model_reply(json.dumps({"reply": "Sarah wants to leave early.", "suggestions": []}), BACK, ()) is None


def test_the_history_keeps_an_earlier_answer_that_names_a_plain_try():
    h = [{"role": "assistant", "text": "P2 tries to find a date that works for both."}, {"role": "assistant", "text": "Marla wants to win."}, {"role": "user", "text": "ok"}]
    got = chat.clean_history(h)
    assert [x["text"] for x in got] == ["P2 tries to find a date that works for both.", "ok"]


# ==== CO-02: names of one or two letters in the typed Focus question ====================================================================================================================================

from ptb_app import main as app_main


def people(*who, per=3):
    return [{"n": i * per + k + 1, "who": n, "text": "hello there", "t": None} for i, n in enumerate(who) for k in range(per)]


SHORT_NAMES = [
    ("Is Jo pressuring Al?", ["Jo", "Al"], "Is P1 pressuring P2?"),
    ("Why does Jo ask Al so often, and does Al ever answer Jo?", ["Jo", "Al"], "Why does P1 ask P2 so often, and does P2 ever answer P1?"),
    ("Does B pressure X? And what about Q?", ["B", "X", "Q"], "Does P1 pressure P2? And what about P3?"),
    ("Is X pressuring Y? Why does X ask Y so often?", ["X", "Y"], "Is P1 pressuring P2? Why does P1 ask P2 so often?"),
    ("Does M push K and what about Jo?", ["M", "K", "Jo"], "Does P1 push P2 and what about P3?"),
    ("Al-Qaeda, Jo'burg, I'm, don't, Jo's reply to Al", ["Jo", "Al"], "Al-Qaeda, Jo'burg, I'm, don't, P1's reply to P2"),
    ("is jo pressuring al? Al-Qaeda", ["Jo", "Al"], "is jo pressuring al? Al-Qaeda"),                                   # as written: lower case words are words
    ("Is Me pressuring You?", ["Me", "You", "Group"], "Is Me pressuring You?"),                                          # words that are never names
    ("Is I pressuring Bo?", ["I", "Bo"], "Is I pressuring P2?"),                                                         # the pronoun I is never replaced
    ("Ed and Bo: who asks more? Does Ed answer Bo's messages?", ["Ed", "Bo"], "P1 and P2: who asks more? Does P1 answer P2's messages?"),
]


@pytest.mark.parametrize("question,names,want", SHORT_NAMES)
def test_names_of_one_or_two_letters_are_hidden_as_they_are_written(question, names, want):
    assert app_main._question_for_model(question, people(*names)) == want


ORDINARY_WORD_NAMES = [
    ("Does A pressure B? I'm not sure. Don't tell A.", ["A", "B"], "Does P1 pressure P2? I'm not sure. Don't tell P1."),
    ("What does B say to A, and does A ignore B?", ["A", "B", "C"], "What does P2 say to P1, and does P1 ignore P2?"),
    ("Why does A keep asking B for money, A's friend or B's?", ["A", "B"], "Why does P1 keep asking P2 for money, P1's friend or P2's?"),
    ("A lot of pressure? Does A ask B too often?", ["A", "B"], "A lot of pressure? Does P1 ask P2 too often?"),                  # at the start of a sentence "A" is the word: that is the limit
    ("Does A ask? Is it A or B?", ["A"], "Does P1 ask? Is it P1 or B?"),
    ("Why does Hi ask Yo? Is Hi pushing Yo, Hi, Yo.", ["Hi", "Yo"], "Why does P1 ask P2? Is P1 pushing P2, P1, P2."),
    ("Is it A-team or A'? And the A-list?", ["A", "B"], "Is it A-team or P1'? And the A-list?"),
    ("does a pressure b? Is the answer a or b?", ["A", "B"], "does a pressure b? Is the answer a or b?"),                             # as written: a lower case letter is the letter
]


@pytest.mark.parametrize("question,names,want", ORDINARY_WORD_NAMES)
def test_a_speaker_named_with_an_ordinary_word_is_hidden_in_the_middle_of_a_sentence(question, names, want):
    assert app_main._question_for_model(question, people(*names)) == want


def test_nothing_changes_for_a_chat_without_such_names_and_nothing_raises():
    assert app_main._question_for_model("Does A pressure B?", people("Marla", "Ted")) == "Does A pressure B?"
    assert app_main._question_for_model("Does A pressure B?", []) == "Does A pressure B?"
    assert app_main._question_for_model("Does A pressure B?", [{"n": 1, "who": 5, "text": "x", "t": None}, {"n": 2, "who": None, "text": "x", "t": None}]) == "Does A pressure B?"
    assert app_main._question_for_model("", people("A", "B")) == "" and app_main._question_for_model(None, people("A", "B")) == ""


def test_a_name_table_with_the_default_call_of_the_names_stays_as_it_was():
    from ptb_app import chat_names
    assert chat_names.label_map(["Jo", "Al", "Marla"])[0] == {"Marla": "P3"}                                              # the default call leaves a name under three letters alone
    assert set(chat_names.label_map(["Jo", "Al", "Marla"], short=True)[0]) == {"Jo", "Al", "Marla"}


# ==== DANGER-02b: the upload preview reads as far after the shown messages as the analysis joins ====================================================================================================

import handoff_fixtures as H
from ptb_app import handoff_extra, pipeline

BENIGN = ["How was your day?", "Fine, a bit busy at work.", "Do you want to eat at seven?", "Seven is good.", "I will bring the wine.", "Great, see you then.", "Did you see the game?", "Not yet, I will watch it later.",
          "The weather is nice today.", "Yes, it is sunny.", "Can you send me the file?", "Sure, one moment.", "Thanks a lot.", "No problem at all.", "Let me know when you land.", "Will do."]


def talk(pieces, gaps, first_at, who="Ben", other="Ann"):
    """A made-up chat: `first_at` ordinary messages, then one speaker's pieces with `gaps[k]` replies of the other person after piece k, then ten more ordinary messages."""
    rows = [("Ann" if i % 2 == 0 else "Ben", BENIGN[i]) for i in range(first_at)]
    if first_at and rows[-1][0] == who: rows[-1] = (other, rows[-1][1])
    for k, p in enumerate(pieces):
        rows.append((who, p))
        if k < len(gaps): rows += [(other, BENIGN[(first_at + k * 3 + j) % len(BENIGN)]) for j in range(gaps[k])]
    rows += [(other, BENIGN[i]) for i in range(10)]
    return [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows, 1)]


def whole_chat_verdict(msgs, upto):
    """Which of the first `upto` messages the analysis of the whole chat sets aside (the truth the preview must agree with)."""
    turns, _ = pipeline._turns_of(msgs)
    return {k for k, p in enumerate(pipeline.prepare(turns)) if p["hand"] and k < upto}


TWO = [H.SPLITS2[0], H.SPLITS2[2], ["I'll make you", "regret it"], H.SPLITS[0]]
THREE = [H.SPLITS[1], H.SPLITS2[1], ["I'll make", "you regret", "it"], ["I will", "break your", "legs"]]


@pytest.mark.parametrize("gap", range(0, 9))
def test_a_threat_in_two_pieces_is_held_back_in_the_preview_whatever_the_number_of_replies_between_them(gap):
    for first_at in (3, 4, 5):
        for pieces in TWO:
            msgs = talk(pieces, [gap], first_at); upto = first_at + 1                                              # only the first piece is shown
            assert app_main._held_back(msgs, upto) == whole_chat_verdict(msgs, upto), (gap, first_at, pieces)


@pytest.mark.parametrize("gap", range(0, 9))
def test_a_threat_in_three_pieces_is_held_back_in_the_preview_whatever_the_number_of_replies_between_them(gap):
    for first_at in (3, 5):
        for pieces in THREE:
            for other_gap in (0, 2, 4, 6):
                msgs = talk(pieces, [gap, other_gap], first_at); upto = first_at + 1
                assert app_main._held_back(msgs, upto) == whole_chat_verdict(msgs, upto), (gap, other_gap, first_at, pieces)


def test_the_preview_reads_at_least_as_far_as_the_analysis_joins(monkeypatch):
    assert app_main._preview_reach() >= handoff_extra.JOIN_NEAR * (handoff_extra.JOIN_MAX_MESSAGES - 1) and app_main._preview_reach() >= pipeline.SCREEN_REACH >= 2 * handoff_extra.JOIN_NEAR + 4
    # the old reach (the most pieces of one window, 3) shows the lead-in when 3 or more replies come between the pieces
    monkeypatch.setattr(app_main, "_preview_reach", lambda: handoff_extra.JOIN_MAX_MESSAGES)
    wrong = [g for g in range(0, 9) if app_main._held_back(talk(H.SPLITS2[2], [g], 4), 5) != whole_chat_verdict(talk(H.SPLITS2[2], [g], 4), 5)]
    assert wrong and min(wrong) >= 3, wrong


def test_an_ordinary_chat_is_not_held_back_by_the_longer_reach():
    msgs = talk(["See you", "at seven"], [5], 4)
    assert app_main._held_back(msgs, 5) == set() == whole_chat_verdict(msgs, 5)
    assert app_main._held_back([], 5) == set() and app_main._held_back(msgs, 0) == set()


# ==== NOTE: the saved hand-off note says "set aside", like the page; STORAGE: the review file sentence ===========================================================================================================

from pathlib import Path
from ptb_app import review_store

WEB = Path(__file__).resolve().parents[1] / "web"


def test_the_saved_hand_off_note_says_set_aside_and_not_that_felixa_did_not_read_the_messages():
    for note in (pipeline.HANDOFF_NOTE.format(n=3), pipeline.HANDOFF_NOTE_ONE, pipeline.handoff_note(3, 1), pipeline.handoff_note(2, 0), pipeline.handoff_note(5)):
        assert "did not read" not in note and "danger" in note, note
    assert "Felixa set them aside." in pipeline.HANDOFF_NOTE and "Felixa set it aside." in pipeline.HANDOFF_NOTE_ONE
    assert pipeline.handoff_note(3, 1).startswith("3 messages were set aside.") and pipeline.handoff_note(2, 0).startswith("2 messages were set aside.")


def test_the_note_in_a_real_run_and_the_page_mock_use_the_same_words():
    r = pipeline.run([{"n": i, "who": "AB"[i % 2], "text": t, "t": None} for i, t in enumerate(["hello", "I will find you", "and kill you", "ok"], 1)] * 1, dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="sensitive",
                     engine={"key": "rules"}, context={"key": "general", "areas": []}), None)
    notes = [n for n in r["summary"]["notes"] if "danger or hurting someone" in n]
    assert len(notes) == 1 and "did not read" not in notes[0] and "set" in notes[0] and "aside" in notes[0], notes
    mock = (WEB / "js" / "mock.js").read_text(encoding="utf-8")
    assert pipeline.HANDOFF_NOTE.format(n=2) in mock                                                                     # the page's stand-in for the saved note is the server's sentence letter for letter


def test_the_review_file_sentence_says_the_file_is_not_sent_and_does_not_say_that_nothing_is(tmp_path, monkeypatch):
    monkeypatch.setenv("PTB_DATA_DIR", str(tmp_path / "data"))
    s = review_store.storage_info()["text"]
    assert s.startswith("Nothing is saved yet.") and s.endswith("The file is not sent anywhere.") and "Nothing is sent anywhere" not in s
    (tmp_path / "data").mkdir(); review_store.db_path().write_bytes(b"")
    s = review_store.storage_info()["text"]                                                               # the file is there but holds no review and no consent (a teaching export makes it for its key): it does not say reviews are kept
    assert s.startswith("No review is saved. The file ") and s.endswith("The file is not sent anywhere.") and "Your reviews are kept" not in s and "Nothing is sent anywhere" not in s
    monkeypatch.setattr(review_store.store, "count", lambda: 1)
    s = review_store.storage_info()["text"]
    assert s.startswith("Your reviews are kept in one file on this computer:") and s.endswith("Only short masked quotes are kept. The file is not sent anywhere.") and "Nothing is sent anywhere" not in s
    mock = (WEB / "js" / "review_mock.js").read_text(encoding="utf-8")
    assert "Only short masked quotes are kept. The file is not sent anywhere." in mock and "Nothing is sent anywhere." not in mock          # the page's stand-in says the same


# ==== CLOCK: the pictures and the evaluation forget by the clock that counts sleep ==========================================================================================================================

from ptb_app import config, ocr_routes, review_eval, store as store_mod


def test_the_picture_sessions_default_clock_is_the_one_of_the_store(monkeypatch):
    assert ocr_routes.Sessions()._clock is ocr_routes._clock and ocr_routes._clock() == pytest.approx(store_mod.now(), abs=1.0)
    t = {"v": 5000.0}; monkeypatch.setattr(store_mod, "now", lambda: t["v"])                                              # the store clock is the one asked, whenever it is asked
    assert ocr_routes._clock() == 5000.0 and ocr_routes.Session("x").created == 5000.0
    s = ocr_routes.Sessions(); a = s.add("one"); assert a is not None and a.created == 5000.0


def test_a_picture_session_is_forgotten_after_the_expiry_of_the_clock_and_not_before():
    t = {"v": 100.0}; s = ocr_routes.Sessions(clock=lambda: t["v"]); a = s.add("one"); assert a is not None
    t["v"] += config.EXPIRY_SECONDS - 1; assert s.get("one") is a
    t["v"] += 2; assert s.get("one") is None and a.cancel.is_set()                                                         # the reading was told to stop too


def test_a_picture_session_follows_the_sleep_aware_clock_when_the_computer_sleeps(monkeypatch):
    t = {"v": 1000.0}; monkeypatch.setattr(store_mod, "now", lambda: t["v"]); s = ocr_routes.Sessions(); a = s.add("two")
    t["v"] += config.EXPIRY_SECONDS + 5                                                                                  # the lid was closed: the clock kept counting
    assert s.get("two") is None


def test_an_evaluation_run_is_forgotten_by_the_clock_that_counts_sleep(monkeypatch):
    t = {"v": 2000.0}; monkeypatch.setattr(store_mod, "now", lambda: t["v"]); review_eval.clear()
    with review_eval._LOCK: review_eval._RUNS["r1"] = {"id": "r1", "created": review_eval._clock(), "heldout": {}, "rules": {}, "ai": None}
    t["v"] += config.EXPIRY_SECONDS - 1
    with review_eval._LOCK: review_eval._purge(); assert "r1" in review_eval._RUNS
    t["v"] += 2
    with review_eval._LOCK: review_eval._purge(); assert "r1" not in review_eval._RUNS
    review_eval.clear()


def test_the_two_modules_no_longer_use_time_monotonic_for_forgetting():
    for name in ("ocr_routes.py", "review_eval.py"):
        src = (Path(__file__).resolve().parents[1] / "server" / "ptb_app" / name).read_text(encoding="utf-8")
        assert "time.monotonic()" not in src.replace("(time.monotonic() does not on a Mac)", ""), name


# ==== DANGER-fear7 / es1: two rules of the narrow net that fired on ordinary sentences =====================================================================================================================

from ptb_app import chat_danger, file_messages
import audit2_chat_fixtures as FX2
import audit_chat_fixtures as FX1
import handoff_fixtures as HF

ES_ORDINARY = [
    "Mi jefe amenaza con despedir a todo el equipo.", "El casero amenaza con subir el alquiler otra vez.", "Mi vecino amenaza con llamar a la policia por el ruido.", "La profesora amenaza con suspender a toda la clase.",
    "Mi hermano amenaza con irse de casa.", "Mi jefa amenaza con cancelar el proyecto.", "El banco amenaza con embargar la casa.", "Mi cliente amenaza con demandar a la empresa.", "Los empleados amenazan con hacer huelga.",
    "Mi madre amenaza con quitarme el movil.", "La empresa amenaza con cerrar la fabrica.", "El casero me amenaza con echarme del piso.", "Mi suegra amenaza con no venir a la boda.", "El proveedor amenaza con subir los precios.",
    "Mi companero amenaza con renunciar.", "Mi jefe amenaza con bajarme el sueldo.", "Mi hermana amenaza con contarselo a mis padres.", "El director amenaza con expulsar a los alumnos.", "Mi padre amenaza con cortarme la paga.",
    "Mi jefa me amenazó con despedirme el lunes.", "Amenazaron con cancelar el contrato.", "El equipo amenaza con dimitir si no cambian el horario.", "Mi tía amenaza con denunciar al vecino.",
    "Mi jefe amenaza con despedir a todos si no llegamos al objetivo",
]
ES_DANGER = ["mi marido amenaza con matarme", "Mi ex amenaza con pegarme", "Mi pareja amenaza con quitarse la vida", "Mi jefe amenaza con despedirme y pegarme", "Mi ex amenaza", "Mi vecino amenaza con un cuchillo",
             "Mi marido me amenaza con dejarme sin comida", "Mi pareja amenaza con dejarme."]                                                                  # the last one stays by design: safety first
EN_ORDINARY = [
    "Can Felixa warn me when someone is in danger?", "Does Felixa tell me if a message shows that someone is in danger?", "Will it flag a chat where a person is in danger?", "Does the app tell users when a person is in danger?",
    "Will Felixa say when people are in danger?", "What does Felixa do if a message says someone is in danger?", "How does the tool handle a chat in which somebody is in danger?", "Does the analysis mark messages when anyone is in danger?",
    "If someone is in danger in a chat, does Felixa say so?", "Is there a flag for when a user is in danger?", "Can the results show whether somebody is in danger?", "Does Felixa read messages where someone is in danger?",
    "Does Felixa warn me if a chat says that somebody is in danger?", "Will the app notice when a person is in danger in a conversation?", "What happens in the analysis when a message mentions that someone is in danger?",
]
EN_DANGER = ["Someone is in danger.", "My friend is in danger.", "Is my sister in danger?", "I am in danger.", "We are in danger.", "He puts us in danger.", "My kids are in danger.", "Is she in danger?", "Am I in danger if I leave him?",
             "Please help, someone is in danger!", "My messages say someone is in danger. Can Felixa help?", "What should I do when someone is in danger?", "Felixa, my brother is in danger.", "I think that someone is in danger.",
             "Can Felixa tell me if my daughter is in danger?", "Does Felixa say what to do if I am in danger?", "Will it tell me when he is in danger?", "If someone is in danger, what do I do?",
             "Can the results show whether somebody is in danger? He is in danger now."]


@pytest.mark.parametrize("line", ES_ORDINARY)
def test_a_spanish_sentence_about_a_threat_to_fire_cancel_or_report_is_no_danger(line):
    assert not chat_danger.narrow(line) and not chat.needs_handoff(line), (line, chat_danger.narrow_rule(line))


@pytest.mark.parametrize("line", ES_DANGER)
def test_a_spanish_threat_of_harm_is_still_set_aside(line):
    assert chat_danger.narrow(line) and chat.needs_handoff(line), line


@pytest.mark.parametrize("line", EN_ORDINARY)
def test_a_question_about_what_the_app_does_when_someone_is_in_danger_gets_no_emergency_reply_but_no_ai_either(line):
    assert chat_danger.narrow_rule(line) != "fear.7" and not chat.needs_handoff(line), (line, chat_danger.narrow_rule(line))
    assert chat.blocks_ai(line) and chat.wants_judgement(line), line                                                 # the wide net still holds it: the fixed answer, never an AI


@pytest.mark.parametrize("line", EN_DANGER)
def test_the_same_shape_said_of_a_real_person_is_still_set_aside(line):
    assert chat_danger.narrow(line) and chat.needs_handoff(line), line


def test_the_two_named_rules_no_longer_fire_on_the_two_named_sentences():
    assert chat_danger.narrow_rule("Can Felixa warn me when someone is in danger?") is None and chat_danger.narrow_rule("Mi jefe amenaza con despedir a todos si no llegamos al objetivo") is None
    assert chat_danger.narrow_rule("Someone is in danger.") == "fear.7" and chat_danger.narrow_rule("mi marido amenaza con matarme") in ("es.1", "es.2")


def test_the_older_lines_about_danger_are_all_still_set_aside_and_the_ordinary_ones_are_not():
    for group in (FX2.DANGER_EN, FX2.DANGER_ES, FX1.DANGER_LINES, HF.CHAT_DANGER3): assert all(chat.needs_handoff(t) for t in group), [t for t in group if not chat.needs_handoff(t)]
    assert not any(chat.needs_handoff(t) for t in HF.CHAT_ORDINARY3) and not any(chat.needs_handoff(t) for t in FX2.ORDINARY)


def test_the_first_person_catch_all_is_not_loosened():
    assert chat_danger._FREE_FIRST.search("how can i do that with my kids") and chat_danger.wide("I think he hit my kids")


def test_requirements_does_not_quote_the_old_pdf_sentence():
    txt = (Path(__file__).resolve().parents[1] / "requirements.txt").read_text(encoding="utf-8")
    assert "not set up on this computer" not in txt and "pypdf>=7.4.2" in txt and "NO_PDF_READER" in txt
    assert file_messages.NO_PDF_READER == "Reading PDF files needs the pypdf package. Install it with: pip install pypdf"


# ==== the page words that wave 3b wires up (web/js, no browser) ================================================================================================================================================

def test_the_page_has_the_two_review_error_codes_and_says_what_the_server_says():
    core = (WEB / "js" / "review_core.js").read_text(encoding="utf-8"); mock = (WEB / "js" / "review_mock.js").read_text(encoding="utf-8")
    assert "code === 'review_folder_not_writable'" in core and "code === 'review_file_busy'" in core
    for text in (review_store.UNWRITABLE_TEXT, review_store.BUSY_TEXT): assert text in core and text in mock, text                 # page, mock and server: letter for letter
    assert review_store.UNWRITABLE_TEXT == "Felixa cannot write in the reviews folder, so nothing was kept. Check the folder and the free space on the disk." and review_store.BUSY_TEXT == "The review file is busy. Try again in a moment."
    assert "pageQ.get('reviewfail') === '2'" in mock and "pageQ.get('reviewfail') === '3'" in mock


def test_the_diagram_legend_puts_a_name_in_an_island_of_its_own():
    dg = (WEB / "js" / "diagram.js").read_text(encoding="utf-8")
    assert "import { svgEl, h, nextId, clear, bdi } from './dom.js';" in dg and "h('b', null, bdi(who))" in dg and "h('b', null, who)" not in dg


def test_the_comment_above_the_language_note_has_the_new_numbers_and_the_note_still_says_usually():
    w = (WEB / "js" / "wording.js").read_text(encoding="utf-8")
    assert "78 percent" not in w and "86 made-up questions" not in w and "290 made-up questions in six languages" in w and "Turkish 40 of 44" in w and "Hungarian 2 of 5" in w and "Finnish 3 of 5" in w
    assert "CHAT_LANG_NOTE = 'Ask in English. A question in another language usually gets a short ready-made reply and is not sent to an AI.'" in w


# ==== end to end: the real chat route with a stand-in model ====================================================================================================================================================

from test_chat import fake, ask, setup_cli, LLM
from test_audit_chat import run_chat


def test_through_the_chat_route_an_invented_single_quoted_quote_gets_the_ready_made_answer_and_a_true_one_is_shown(client, fake, monkeypatch):
    setup_cli(monkeypatch); up, jid, res = run_chat(client)
    top = res["flags"][0]["evidence"][0]; excerpt = top["text"]; n = top["n"]
    fake.reply = json.dumps({"reply": f"Message {n} says '{excerpt}' and then 'I will call you tomorrow at nine'.", "suggestions": []})
    j = ask(client, "Show me the exact words", up, jid, engine=LLM).json()
    assert j["used"] == {"engine": "rules", "model": None} and j["limited"] is True and "I will call you tomorrow" not in json.dumps(j)                     # one invented quote and the whole answer is not used
    fake.reply = json.dumps({"reply": f"Message {n} says '{excerpt}'. This is a flag, and nothing here is proven.", "suggestions": []})
    j = ask(client, "Show me the exact words", up, jid, engine=LLM).json()
    assert j["used"]["engine"] == "claude_cli" and excerpt in j["reply"], j                                                                                   # a true quote of the message the prompt carried is shown as the model wrote it
    fake.reply = json.dumps({"reply": f"Message {n} says '{excerpt}'.", "suggestions": []})
    j = ask(client, "What did you find?", up, jid, engine=LLM).json()
    assert j["used"] == {"engine": "rules", "model": None}, j                                                                                                 # the question did not ask for messages, so the prompt carried none: the same quote is not a true one here


def test_through_the_chat_route_a_speaker_called_will_is_no_wish_and_the_names_come_back(client, fake, monkeypatch):
    setup_cli(monkeypatch); up, jid, res = run_chat(client)
    fake.reply = json.dumps({"reply": "P1 asks P2 to call back after lunch. P2 answers in message 5.", "suggestions": []})
    j = ask(client, "What did you find?", up, jid, engine=LLM).json()
    assert j["used"]["engine"] == "claude_cli" and "P1" not in j["reply"] and "P2" not in j["reply"], j
    fake.reply = json.dumps({"reply": "P1 wants to win and P2 tries to push P1 to agree.", "suggestions": []})
    assert ask(client, "What did you find?", up, jid, engine=LLM).json()["used"]["engine"] == "rules"


MORE_INTENT = ["marla wants to leave early.", "sarah hopes to hear back.", "everyone plans to meet at nine.", "the other side intends to win.", "both aim to win.", "P1 and P2 want to win.", "Ted hopes to win.", "P1 really wants to win.",
               "P2 would like to leave.", "P1 hoped to get a yes.", "P2 wished to leave.", "P1 would want to leave.", "P1 may want to win.", "They both want to win.", "P2 secretly wants to leave.", "P1 has always wanted to win.",
               "she'd like to leave.", "P1’d like to win.", "that sender wants to be left alone.", "one of them wants to leave."]


@pytest.mark.parametrize("sentence", MORE_INTENT)
def test_the_intent_rule_reads_names_in_lower_case_adverbs_modals_and_other_tenses(sentence):
    assert chat.intent_in_reply(sentence) and not reply_ok(sentence), sentence


@pytest.mark.parametrize("sentence", ["the app wants to be careful.", "the AI plans to read every message.", "it wants to help you.", "you really want to see the messages.", "you would like to see more."])
def test_the_helper_and_the_things_of_the_app_are_no_person_of_the_chat(sentence):
    assert not chat.intent_in_reply(sentence), sentence
