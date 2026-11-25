"""The word lists on SYNTHETIC sentences: what a message is tagged as. Each case here was a false alarm or a miss when the detectors were first tried on long real chats."""
import pytest

from ptb_app import pattern_lexicon as lex


def tags(text): return set(lex.tag(text))


@pytest.mark.parametrize("text", ["no worries 🙂", "No problem at all", "remember, no one will take care of you like you do", "I can't wait to see you", "Please don't feel obligated to answer today",
                                  "Please take a good care of yourself.", "I know that everyone is busy this week"])
def test_these_are_not_a_no_and_not_an_ask(text):
    t = tags(text); assert "decline" not in t and "ask" not in t, t


@pytest.mark.parametrize("text", ["No. I said no.", "No, thank you", "Not like this", "I can't tonight", "I'm not open to anything romantic or physical"])
def test_these_are_a_no(text):
    assert "decline" in tags(text)


def test_ok_is_a_yes_and_a_bare_ok_with_a_full_stop_is_the_only_cold_one():
    assert "accept" in tags("Ok 👍") and "cold" not in tags("Ok 👍") and "cold" not in tags("sure 🙂")
    assert "cold" in tags("Fine.") and "cold" in tags("Whatever") and "cold" not in tags("Fine, see you at six")


def test_words_inside_a_link_are_not_read():
    t = tags("Just found it: https://example.com/posts/please-send-and-share-and-connect-with-me-today")
    assert "ask" not in t and "business" not in t


def test_asks_that_were_missed():
    for text in ["I'll try again.", "Please invite me", "I want to go with you", "Nath was wondering if you could help with the quote", "If you could send me the numbers that would help"]:
        assert "askx" in tags(text), text
    assert "askx" not in tags("Safely home now - how about you?")                   # a friendly question is an ask, but not a request for something
    assert "ask" in tags("Safely home now - how about you?")


def test_honest_is_an_answer_not_a_request_for_clarity():
    assert "clarity" not in tags("to be honest, I never had the chance to go through the plan") and "clarity" in tags("Please be clear about where this is going")


def test_blame_needs_a_complaint_not_a_compliment():
    assert "blame" not in tags("You always choose nice places") and "blame" in tags("You always make it about you")


def test_only_the_first_person_cancels_a_plan():
    assert "cancel" in tags("I have to cancel tonight, sorry") and "cancel" in tags("Something came up, I can't make it")
    assert "cancel" not in tags("The meeting has been rescheduled to Monday") and "cancel" not in tags("I think cancel the booking, it is fine")


def test_never_had_the_chance_is_not_intense():
    assert "intense" not in tags("We never had the chance to talk to you about it") and "intense" in tags("I never felt anything like this with you")


def test_strong_pull_is_words_not_pet_names_or_emoji():
    assert "pull" in tags("Hello my dear 🥰") and "strong_pull" not in tags("Hello my dear 🥰")
    assert "strong_pull" in tags("I dream of you and I need to see you")


def test_slip_probe_and_small_ask_tags():
    assert {"slip", "apology"} <= tags("Sorry. Just dreaming.") and "slip" in tags("Sorry. I got excited there.")
    assert "probe" in tags("Have you received your fee yet?") and "probe" in tags("Did she have any ownership of the company?") and "probe" in tags("by any chance, did you get your payment back?")
    assert "probe" not in tags("Could you tell me how much to put on the invoice?") and "probe" not in tags("Did you send the invoice?")
    assert "smallask" in tags("Please. One more dinner.") and "smallask" in tags("Just a quick coffee?") and "smallask" not in tags("Can we meet at seven?")


def test_a_limit_is_about_the_two_of_them():
    for text in ["Just not like this.", "I need clarity first.", "I'd rather wait until things are more settled.", "Once your situation is clear, we can talk."]:
        assert "limit" in tags(text), text
    assert "limit" not in tags("I can't tonight, I am at the gym")


def test_hurt_that_points_back_at_an_earlier_no():
    assert "guiltback" in tags("Not as much as I would have if you had accepted my invitation.") and "guiltback" not in tags("My loss.")
    assert "guilt" in tags("My loss.")


def test_a_short_question_that_repeats_a_no_is_a_protest_not_a_no():
    t = tags("Not tonight?!?!"); assert "decline" not in t and "protest" in t
    assert "decline" in tags("Not tonight, sorry")


def test_need_some_space_and_just_as_friends():
    assert {"decline", "stepback"} <= tags("I need some space this week.")
    assert "limit" in tags("Happy to meet as friends though.") and "limit" not in tags("My friends are coming to the party")


def test_a_one_word_sentence_takes_its_neighbour_along_so_the_quote_makes_sense():
    t = "But Monday was incredible. Can't we meet again? Please"
    assert lex.sentence_around(t, lex.tag(t)["ask"], 80) == "Can't we meet again? Please"
    assert lex.sentence_around("Sorry. Just dreaming. Anyway.", lex.tag("Sorry. Just dreaming. Anyway.")["slip"], 80) == "Sorry. Just dreaming."
    assert lex.sentence_around("Can we meet on Friday evening at the new place?", None, 80) == "Can we meet on Friday evening at the new place?"        # a full sentence stays as it is
    assert len(lex.sentence_around("x " * 200, (0, 1), 80)) <= 80
