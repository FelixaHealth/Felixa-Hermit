"""Audit item ux-F15 on SYNTHETIC lines and chats (made up for these tests, nobody's real words): two pattern pictures described a message wrongly.

 (a) "Promises without follow-through" counted "Can't promise anything." as a promise (a refusal) and "You are the best thing in my life, I swear." (a swear that backs a statement) as a promise to act.
     The same family: "I would promise if I could", "He said I promise", "Politicians always promise", "Promise me you won't", "Definitely not tonight", "Don't count on me".
 (b) The Guilt cycle picture of a chat in which the no comes BEFORE the hurt ("ask, no, you owe me, no again") skipped the first no and showed "ask, hurt, no".

The rule these tests keep: a word of promise only counts when the writer promises something; real promises ("I promise.", "Tomorrow morning, I swear.", "They won't. Promise.") stay promises."""
from pathlib import Path

import pytest

from ptb_app import categories, parsing, pattern_detect as pd, pattern_lexicon as lex, pipeline


def tags(text): return set(lex.tag(text))


def chat(rows):
    return [{"n": i, "who": who, "text": text, "t": None} for i, (who, text) in enumerate(rows, 1)]


def found(rows, key):
    return [i for i in pd.detect(chat(rows)) if i["key"] == key]


# ---- (a) a word of promise that is not the writer promising ----------------------------------------------------------------------------------------------------------------------------

NOT_A_PROMISE = [
    # said no to a promise
    "I can't promise anything.", "Can't promise anything, sorry.", "I cannot promise that.", "I won't promise anything I can't keep.", "I don't want to promise something I might not do.",
    "I'm not going to promise a date.", "I never promise what I can't deliver.", "I wouldn't promise that, it depends on the client.", "Honestly I really can't promise.", "No promise, but I'll try.",
    "Hmm, work is crazy. Can't promise anything.",
    # imagined or wished
    "I would promise if I could.", "I'd promise you the moon but it isn't up to me.", "If I could promise you a date, I would.", "I wish I could promise you more.",
    "If you promise to keep it quiet, I will tell you.", "I could promise you the world, but you would not believe me.", "Even if I promise, you will not believe me.",
    # said by someone else, or in quotation marks
    'He said "I promise" and then did nothing.', "Politicians always promise a lot at election time.", "You always promise and then it does not happen.", "They promise delivery in two days and it takes ten.",
    "She told me she would definitely call me soon, so I am waiting.", "The doctor said the results will be ready soon, so we wait.", "My boss said he will get back to me next time we meet.",
    "He promised to call me soon, but he never did.", "My boss promised he will definitely give me a raise next month.", "You promised me you would definitely come.", "They keep promising it will be done soon, so I am waiting.",
    # asked for, not given
    "Promise me you will be careful.", "Please promise me you won't tell anyone.", "Just promise you'll call me when you land.", "No! That would ruin it. Promise me you won't.",
    "Will you promise me that, please", "I need you to promise me this.", "You have to promise me.",
    # "I swear" that backs a statement
    "You are the best thing in my life, I swear.", "I swear it is true.", "I swear I saw him there yesterday.", "I swear I didn't touch your phone.", "That dress looks amazing on you, I swear.",
    "I swear this soup tastes better than last week's.", "I swear a lot when I drive, sorry.", "I swear to God I did not take it.", "I swear I was there on Friday.",
    # the other words of the list, said the other way round
    "Definitely not tonight, I am exhausted.", "That was definitely not me.", "I definitely can't on Friday.", "This is definitely the best pizza in town.", "He was definitely there on Monday.",
    "You can't trust me on directions, I get lost everywhere.", "Don't trust me, I am terrible with money.", "You can't count on me this week, I am away.", "Don't count on me for Friday.",
    "It is too soon to say.", "Not any time soon, I'm afraid.", "I won't be back soon, sorry.", "One day I might change my mind.", "The project shows a lot of promise.",
]

STILL_A_PROMISE = [
    "I promise.", "I promise I'll send it tomorrow.", "Pinky promise.", "Tomorrow morning, I swear.", "I swear I'll be there on time.", "I swear I will pay you back on Friday.", "I swear I won't do it again.",
    "I swear to you, never again.", "I swear to be there.", "I swear not to tell anyone.", "I swear never to lie to you again.", "I swear.", "I swear on my life.", "I swear, this time I mean it.", "I swear on my kids I'll come tomorrow.",
    "I'm in the middle of a crazy week, I swear I haven't forgotten. Tomorrow.", "Definitely this week, I promise.", "They won't. Promise.", "I'll call you tomorrow, promise.", "Yes, definitely. I'll send it Monday.",
    "Definitely!", "Definitely. Let me check my week and I'll let you know.", "Next week. Definitely next week.", "Rain check, definitely next week.", "Trust me, I'll get it done by Monday.", "You can trust me.",
    "Next time for sure.", "I'll be there.", "I will make it up to you, I promise.", "I'm definitely coming.", "Count on me.", "No worries, I promise.", "Don't worry, I promise I will call.",
    "Soon. Very soon. Definitely this month.", "I promise on Tuesday. 100 percent.", "We promise to be there.", "Honestly, I promise.",
    "As promised I will send it soon.", "I promised I would definitely come, and I will.", "I know I promised Friday, definitely Monday now.", "My mum said call her, so I promise I will tonight.",
]


@pytest.mark.parametrize("text", NOT_A_PROMISE)
def test_these_are_not_the_writer_promising(text):
    assert "promise" not in tags(text), text


@pytest.mark.parametrize("text", STILL_A_PROMISE)
def test_real_promises_stay_promises(text):
    assert "promise" in tags(text), text


def test_the_next_cue_is_used_when_the_first_one_is_not_a_promise():
    text = "I can't promise anything, but I'll be there soon."; t = lex.tag(text)
    assert "promise" in t and text[t["promise"][0]:t["promise"][1]].lower().startswith("i'll be there")          # the words that promise are "I'll be there", not the refused "promise"


def test_a_refusal_is_still_a_no():
    assert "decline" in tags("I can't promise that.")
    assert "decline" in tags("Definitely not tonight, I am exhausted.")


# ---- (a) the card ---------------------------------------------------------------------------------------------------------------------------------------------------------------

def _rows_with_refusals():
    return [("Leo", "Good morning beautiful."), ("Nora", "Good morning! Shall we do it again this week?"), ("Leo", "Definitely. Let me check my week and I'll let you know."), ("Nora", "Sure. Thursday maybe?"),
            ("Leo", "Hmm, work is crazy. Can't promise anything."), ("Nora", "No problem, whenever you can."), ("Nora", "Just checking in :)"), ("Leo", "You are the best thing in my life, I swear."),
            ("Nora", "Then can we meet on Saturday?"), ("Leo", "They won't. Promise.")]


def test_the_promise_card_does_not_count_a_refusal_or_a_swear_that_backs_a_statement():
    got = found(_rows_with_refusals(), "future_faking")
    assert got, "the real promises (definitely, promise) with a chase in between are still found"
    ns = {e["n"] for e in got[0]["events"]}
    assert 5 not in ns and 8 not in ns, ns                                       # "Can't promise anything." and "..., I swear." are not steps of the picture
    assert {3, 10} <= ns and 7 in ns                                              # the two promises and the chase stay


def test_hedges_and_requests_alone_are_not_promises_without_follow_through():
    rows = []
    for k in range(3):
        rows += [("Moss", "I can't promise anything about the raise."), ("Eli", "Any update?"), ("Moss", "No promises, I'm sorry."), ("Eli", "Still waiting for news."),
                 ("Moss", "Promise me you will not tell the others."), ("Eli", "Okay.")]
    assert not found(rows, "future_faking")


def test_a_swear_that_looks_ahead_is_still_a_promise_in_the_card():
    rows = [("Moss", "I'll send it tomorrow, I promise."), ("Eli", "Thanks."), ("Eli", "Hi, still nothing in my inbox. Any update?"), ("Moss", "The system was down. Tomorrow morning, I swear."),
            ("Eli", "It is Friday now. You said that before."), ("Moss", "Next week for sure. I swear I will do it.")]
    got = found(rows, "future_faking"); assert got and {4, 6} <= {e["n"] for e in got[0]["events"]}


NOT_YET_DONE = ["It's basically done.", "Almost done.", "Not done yet.", "I haven't sent it yet.", "I have not sent it yet, sorry.", "It's not attached yet.", "I haven't paid yet.", "It will be done tomorrow.",
                "I'll get it done.", "Once it's done I'll tell you.", "When I'm done I'll call you."]
REALLY_DONE = ["Done.", "All done!", "It's done.", "Here it is.", "Here you go, it's attached.", "I sent it this morning.", "I have sent the file.", "Attached is the contract.", "I paid the invoice.",
               "Just sent it to your email.", "I've transferred the money.", "I finished the report.", "As promised, here is the report.", "Check your inbox, it's there."]


@pytest.mark.parametrize("text", NOT_YET_DONE)
def test_something_not_yet_done_is_not_a_promise_that_was_kept(text):
    t = tags(text); assert "handover" not in t and "comply" not in t, text


@pytest.mark.parametrize("text", REALLY_DONE)
def test_something_really_handed_over_still_counts_as_kept(text):
    assert "handover" in tags(text), text


def test_a_finished_action_inside_a_later_clause_still_counts():
    assert "handover" in tags("After I sent it, you changed the rules.") and "comply" in tags("Once I did what you asked, you said it wasn't enough.")
    assert "handover" not in tags("Once it's done I will send it.") and "comply" not in tags("When I'm done I'll call you.")


def test_a_hedged_done_does_not_make_the_promises_count_as_kept():
    rows = [("Moss", "Definitely. I'll send the contract tomorrow."), ("Eli", "Thanks."), ("Eli", "Still waiting for the contract. Any update?"), ("Moss", "It's basically done."), ("Eli", "Can you send it today?"),
            ("Moss", "I promise it will be tomorrow."), ("Eli", "You said that before."), ("Moss", "Almost done, I haven't sent it yet.")]
    got = found(rows, "future_faking")
    assert got and got[0]["counter"] == [] and got[0]["repeats"] >= 2                          # no "it is done" as a counter-sign, and both promises count
    kept = rows[:3] + [("Moss", "Here it is, I sent it to your email."), ("Eli", "Got it, thanks.")]
    assert not found(kept, "future_faking") or found(kept, "future_faking")[0]["confidence"] == "possible"


def test_the_first_promise_of_the_card_is_never_promises_again():
    rows = [("Max", "I'll transfer it on Friday, definitely."), ("Lia", "Thanks!"), ("Lia", "Hi Max, Friday has come and gone. Just checking in."), ("Max", "My app crashed. I'll bring cash when I see you on Sunday."),
            ("Lia", "Okay, see you Sunday."), ("Max", "Sunday I'm so sorry, I had to cancel, my cousin is in town."), ("Lia", "Did you send it? Still waiting."), ("Max", "Tomorrow morning first thing, I promise.")]
    i = found(rows, "future_faking")[0]; kinds = [s["step"] for s in i["steps"]]
    assert kinds[0] == "promise" and kinds[-1] == "promise_again" and "drop" in kinds


def test_the_promise_card_and_its_span_reach_the_latest_promise():
    rows = []
    for k in range(6): rows += [("Moss", f"Definitely, I'll send number {k} tomorrow."), ("Eli", "Still waiting for it. Any update?")]
    i = found(rows, "future_faking")[0]
    assert i["span"][0] == 1 and i["span"][1] >= 11 and i["repeats"] >= 6                          # "6 times between messages 1 and 11", not "between 1 and 5"
    assert [s["n"] for s in i["steps"]][-1] >= 11


def test_the_word_lists_stay_fast_on_a_very_long_message():
    import time
    for text in ("I swear it is true " * 300, "it is almost done " * 300, "Can't promise anything, definitely soon, trust me. " * 120):
        t0 = time.perf_counter(); lex.tag(text); assert time.perf_counter() - t0 < 1.5


# ---- "not here" is a request to move, not "you were not here" -----------------------------------------------------------------------------------------------------------------------

def test_not_here_asks_to_move_the_talk_but_you_were_not_here_does_not():
    assert "side" in tags("Hey, do you have a minute? Not here in the team chat, though.") and "side" in tags("Not here, call me.")
    assert "side" not in tags("You were not here for the last four days.") and "side" not in tags("He is not here right now.") and "side" not in tags("I'm not here today.")


# ---- (b) the guilt cycle keeps the first no -----------------------------------------------------------------------------------------------------------------------------------------

def test_the_guilt_cycle_shows_the_no_the_hurt_follows_not_only_the_one_after_it():
    rows = [("Marcus", "Priya, could you handle the data section?"), ("Priya", "I'd like to, but I'm at capacity this week. I can't take the data section, sorry."),
            ("Marcus", "Come on Priya. After all I've done for you, you owe me this."), ("Priya", "I said I can't. I can review it on Wednesday if that helps."),
            ("Marcus", "Fine. Thanks for nothing.")]
    i = found(rows, "guilt_cycle")[0]
    assert [s["step"] for s in i["steps"]][:3] == ["ask", "decline", "guilt"] and [s["n"] for s in i["steps"]][:3] == [1, 2, 3]


def test_a_hurt_that_comes_before_any_no_is_still_answered_with_the_no_after_it():
    rows = [("Sam", "Can you cover Saturday?"), ("Alex", "Let me look at my week."), ("Sam", "After all I've done for you, you owe me this."), ("Alex", "I can't, I have plans."), ("Sam", "Can you cover Sunday then?")]
    i = found(rows, "guilt_cycle")[0]
    assert [s["step"] for s in i["steps"]][:3] == ["ask", "guilt", "decline"] and [s["n"] for s in i["steps"]][:3] == [1, 3, 4]


def test_a_hurt_after_a_newer_ask_belongs_to_that_ask_and_not_to_the_older_no():
    rows = [("Marcus", "Priya, could you take the slides?"), ("Priya", "I can't, sorry."), ("Dana", "Let us move on, please."), ("Marcus", "Fine. Could you do the data section then?"), ("Dana", "Lunch is at one."),
            ("Marcus", "After all I've done for you, you owe me this."), ("Priya", "No, I can't do the data section either.")]
    i = found(rows, "guilt_cycle")[0]
    assert [s["step"] for s in i["steps"]] == ["ask", "guilt", "decline"] and [s["n"] for s in i["steps"]] == [4, 6, 7]


def test_a_hurt_that_points_back_to_a_no_long_ago_still_uses_the_no_that_answers_it():
    rows = [("Sam", "Can you come over on Friday?"), ("Alex", "I can't, I have plans.")] + [("Sam", "Ok."), ("Alex", "Thanks.")] * 4 + [
        ("Sam", "Can we have dinner Tuesday?"), ("Alex", "Beautiful weather today."), ("Sam", "Not as much as I would have if you had accepted my invitation."), ("Alex", "I wish I could, maybe another time."),
        ("Sam", "Can we have dinner Tuesday then?")]
    i = found(rows, "guilt_cycle")[0]
    assert [s["step"] for s in i["steps"]] == ["ask", "guilt", "decline", "reask"] and [s["n"] for s in i["steps"]][:3] == [11, 13, 14]


SAMPLE = Path(__file__).resolve().parent.parent / "server" / "ptb_app" / "sample_chat.txt"


def test_the_sample_chats_guilt_cycle_picture_starts_ask_no_hurt():
    """End to end with the word rules: the real parser and the real pipeline, as the page runs them."""
    p = parsing.parse(SAMPLE.read_bytes(), "sample.txt")
    msgs = [{"n": i, "who": m["who"], "text": m["text"], "t": m["t"], **({"contact_only": True} if m.get("contact_only") else {})} for i, m in enumerate(p.messages, 1)]
    req = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="very_sensitive", engine={"key": "rules"}, context={"key": "general", "areas": []}, focus_plan=categories.plan_focus(None))
    res = pipeline.run(msgs, req, None)
    cycles = [x for x in res["candidates"]["patterns"] if x["key"] == "guilt_cycle"]
    assert cycles, "the sample chat shows a Guilt cycle"
    steps = cycles[0]["mechanism"]["steps"]; kinds = [s["step"] for s in steps]
    assert kinds[:3] == ["ask", "decline", "guilt"], kinds
    ns = [s["n"] for s in steps][:3]; assert ns == sorted(ns) and len(set(ns)) == 3
