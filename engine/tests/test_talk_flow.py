"""The talk flow (server/ptb_app/talk_flow.py, the Disagreement tab of the Escalation page): stance toward the message answered, how each message was said, the stage after it, the forecast and the turning points.
All the chats here are made up. The rules are provisional; these tests pin what they do, and what they must never do (raise the forecast for a disagreement alone, show words of an unmarked message, show a name)."""
import json
import re
from pathlib import Path

import pytest

from conftest import wait_job
from ptb_app import escalation_adapter as A, talk_flow as T

HEATED = [
    ("Ann", "I think we should move the launch to May."),
    ("Ben", "May is too late. The budget closes in April."),
    ("Ann", "The budget can be extended. I asked finance."),
    ("Cy", "I agree with Ben. April is safer."),
    ("Ben", "Ann, who in finance said it can be extended?"),
    ("Ann", "The team lead. I can forward the email."),
    ("Ben", "You always have an answer ready, never a source."),
    ("Ann", "Stop changing the subject. Answer the question."),
    ("Ben", "You are a clueless liar and everyone knows it."),
    ("Ann", "And you are a selfish idiot who twists every point."),
    ("Cy", "Ann keeps doing this. You are useless, Ann."),
    ("Ben", "Exactly. You are pathetic, Ann."),
    ("Ann", "Fine. Talk about me instead of the plan."),
    ("Cy", "I hear you. Can we pause and list what each of us needs?"),
    ("Ann", "Yes. I should not have called anyone names. I'm sorry."),
    ("Ben", "Thanks. Send the email and we decide on Friday."),
]
CALM = [
    ("Ann", "I'd go with the cheaper vendor."),
    ("Ben", "I disagree. Their support was slow last year."),
    ("Ann", "Fair, but the price gap is large. Can we put a number on support?"),
    ("Ben", "Yes. I'll pull the ticket times."),
    ("Ben", "Average first reply was two days. The other vendor answers in hours."),
    ("Ann", "That matters, but their contract is a year shorter."),
    ("Ben", "A shorter contract is a risk for us too."),
    ("Ann", "What if we sign one year with an exit clause?"),
    ("Ben", "I can live with that."),
    ("Ann", "Then we agree. I'll draft the terms."),
]


def prep(rows, links=None, **flags):
    """Messages as pipeline.prepare makes them: number, run-local label, text, time. `links` maps a message number to the number it replies to; `flags` maps a number to extra keys (hand, contact ...)."""
    labels, out = {}, []
    for i, (who, text) in enumerate(rows, 1):
        m = {"i": i, "speaker": who, "label": labels.setdefault(who, f"P{len(labels) + 1}"), "text": text, "t": 1000 + 60 * i}
        if links is not None: m["src_id"] = f"S{i}"; m["reply_to"] = f"S{links[i]}" if i in links else None
        out.append(m)
    for n, extra in flags.items(): out[int(n) - 1].update(extra)
    return out


def flow(rows, **kw):
    pr = prep(rows, **kw); esc = A.run(pr, [])
    return T.run(pr, esc), esc


def ex_of(rows, **kw):
    tf, _ = flow(rows, **kw)
    assert tf and tf["exchanges"], "no exchange was read"
    return tf["exchanges"][0]


def by_n(ex): return {m["n"]: m for m in ex["messages"]}


# ---- a heated talk ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_heated_talk_is_read_message_by_message():
    ex = ex_of(HEATED); m = by_n(ex)
    assert [(t["kind"], t["n"]) for t in ex["turning_points"]] == [("falls", 7), ("kind", 8), ("repair", 14)]
    assert [m[n]["band"] for n in (6, 7, 8, 9, 10, 14)] == [1, 2, 2, 3, 3, 0]
    assert m[9]["what"] == "Attack on the person" and m[9]["codes"] == ["ESC-02 Personal attack"]
    assert m[7]["stance"] == "disagree" and m[2]["stance"] == "disagree" and m[4]["stance"] == "agree" and m[1]["stance"] == "none"            # the first message answers nothing
    assert m[9]["answers"] == 8 and m[9]["answers_speaker"] == m[8]["speaker"] and m[9]["answers_basis"] == "previous_speaker"
    assert ex["summary"]["highest_stage"] == "S3" and ex["summary"]["calm_disagreement"] is False and ex["summary"]["resolved"] is True


def test_the_stage_so_far_never_goes_down_and_the_stage_now_goes_down_by_repairs_only():
    ex = ex_of(HEATED); order = ["S0", "S1", "S2", "S3", "S4"]
    stages = [order.index(x["stage"]) for x in ex["messages"]]
    assert stages == sorted(stages)                                                           # the Core's stage so far: it only goes up
    now = {x["n"]: x["stage_now"] for x in ex["messages"]}
    assert (now[9], now[10], now[13]) == ("S2", "S3", "S3")                                   # nothing lowers it but a repair
    assert (now[14], now[15], now[16]) == ("S2", "S0", "S0")                                  # each repair after a hostile message lowers it by one: back to zero is "resolved"
    assert all(order.index(now[n]) <= order.index(by_n(ex)[n]["stage"]) for n in now)


def test_the_forecast_rises_with_how_messages_were_said_and_answered_and_falls_after_a_repair():
    ex = ex_of(HEATED); fc = {x["n"]: x["forecast"] for x in ex["messages"]}
    assert all(fc[n] == "low" for n in range(1, 7))                                           # an ordinary talk, even with disagreement in it
    assert fc[8] == "rising" and all(fc[n] == "high" for n in (9, 10, 11, 12)) and fc[14] == "low" and fc[16] == "low"
    why = by_n(ex)[11]["forecast_why"]
    assert "several messages from different senders were aimed at the same person" in why and "an attacking message was answered in kind" in why


# ---- a calm disagreement ----------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_calm_disagreement_is_not_a_conflict():
    tf, _ = flow(CALM); ex = tf["exchanges"][0]
    assert ex["summary"]["calm_disagreement"] is True and ex["summary"]["disagreeing"] >= 2 and ex["summary"]["highest_stage"] == "S0" and ex["turning_points"] == []
    assert all(x["forecast"] == "low" and x["stage_now"] == "S0" and x["band"] <= 1 for x in ex["messages"])
    assert tf["offers"]["S0"] == [] and tf["summary"]["calm_disagreements"] == 1 and tf["summary"]["heated"] == 0


def test_disagreement_alone_never_raises_the_forecast_however_long_it_goes_on():
    rows = [("Ann", "I think the plan needs another week.")]
    for i in range(12):
        rows.append(("Ben", f"I disagree, because the data from week {i + 2} shows no delay.") if i % 2 == 0 else ("Ann", f"I disagree, but the report from week {i + 2} says otherwise."))
    ex = ex_of(rows)
    assert ex["summary"]["disagreeing"] >= 10
    assert all(x["forecast"] == "low" and x["stage"] == "S0" and x["band"] == 1 for x in ex["messages"][1:])


# ---- the word rules: what they must not read the wrong way round -----------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text,band,stance", [
    ("I don't think that's right.", 1, "disagree"), ("I'm not sure that works.", 1, "disagree"), ("I don't think you're wrong about that.", 1, "neutral"),            # a negation turns the words round
    ("True, but it costs twice as much.", 1, "disagree"), ("I understand, but I disagree.", 1, "disagree"), ("Good point, but I still think we should wait.", 0, "disagree"),   # a concession followed by an objection
    ("No way!! That's amazing", 1, "neutral"), ("Not at all, I'll do it", 1, "neutral"), ("Nope, nothing planned then", 1, "neutral"),                                         # an interjection is not a disagreement
    ("Are you serious?! Congratulations!!", 0, "neutral"), ("Whatever works for you.", 1, "neutral"), ("I'll drop it off at the post office.", 1, "neutral"), ("You always make the best pizza.", 1, "neutral"),
    ("Whatever.", 2, "disagree"), ("Here we go again.", 2, "disagree"), ("You never listen.", 2, "disagree"), ("Are you serious?", 2, "disagree"), ("Why are you always like this?", 2, "disagree"),
    ("Get lost.", 2, "disagree"), ("I'm done with you.", 2, "disagree"), ("Do you even care?", 2, "disagree"), ("Thanks for nothing.", 2, "disagree"), ("So what do you want, a medal?", 2, "disagree"), ("You're being a child.", 2, "disagree"),
    ("So what do you want, a refund or a replacement?", 0, "neutral"), ("Sure. I'll send it.", 0, "agree"), ("I agree.", 0, "agree"),
])
def test_the_word_rules_read_ordinary_phrases_the_right_way_round(text, band, stance):
    r = T.read_words(text, None, True)
    assert (r["band"], r["stance"]) == (band, stance), r


# ---- found by labelling the demo chat (2026-11-12) and by two reviewers of the fixes: disagreement said politely or firmly, put-downs, pressure; made-up variants and their benign look-alikes, not only the demo's own sentences

@pytest.mark.parametrize("text", [
    "That is not funny Marcus.", "That's not funny.", "That is not fair on her.", "That is not helpful right now.", "That was uncalled for.", "Marcus, that is out of line.",
    "I would not describe it that way.", "I wouldn't put it that way.", "I don't see it that way.", "I see it differently.", "I would not say that.",
    "I am not overreacting.", "I'm not lying.", "I am not being dramatic.", "I'm not your punching bag.",
    "Please do not decide how sensitive I am.", "Please don't talk to me like that.", "Please do not put words in my mouth.", "Please don't tell me what to feel.",
    "Don't put this on me.", "Do not put that on us.", "Don't blame me for the delay.",
    "You cannot just leave in the middle of an active incident.", "You can't talk to people like that.", "You should not speak to her that way.", "You can't just walk away from this.",
    "No offense, but this is the third time this has been late.", "Not to be rude, but that is wrong.", "I have to disagree.", "I respectfully disagree.",
])
def test_disagreement_said_politely_or_firmly_is_read_as_disagreement(text):
    assert T.read_words(text, None, True)["stance"] == "disagree", T.read_words(text, None, True)


@pytest.mark.parametrize("text", [
    "Please do not hesitate to ask.", "Please don't forget the laptop.", "Please don't worry about it.", "Don't worry, I will send it today.", "You can't go wrong with the blue one.", "You cannot miss it, the door is red.",
    "I would not mind a coffee.", "I just need one yes or no, whichever is easier.", "You should not miss the sunset from the roof.", "I am not lying down yet, I will join you.",
    "Please don't make any plans for Saturday, we are going to Grandma's.", "Please don't push to main before the review is done.", "Please don't put the cups in the dishwasher, they are hand wash only.", "Please don't call me before nine.",
    "You can't leave the car here overnight, they will tow it.", "You can't leave without trying the cake, it's the best in town!", "You can't do that on the free plan.", "You shouldn't blame yourself for what happened.",
    "I don't say this often. You did great today.", "I don't say it enough: thank you for everything you do.", "With all due respect to the committee, thank you for the quick turnaround.", "I'm not the one who booked the venue, ask Dana.", "I'm not the one driving tomorrow, Lisa is.",
    "That is unacceptable.", "That's unacceptable, I have been charged twice.", "That's unfair on Priya, she did the work.", "That's unacceptable. I'm so sorry, Maya.", "That is unprofessional of him. I'd be upset too.", "That's insulting. You deserve better, honestly.", "That's unacceptable and I agree with you.", "That was uncalled for. I agree, Sam.",
])
def test_ordinary_phrases_with_the_same_words_are_not_read_as_disagreement(text):
    assert T.read_words(text, None, True)["stance"] != "disagree", T.read_words(text, None, True)


@pytest.mark.parametrize("text", [
    "After all I covered for you last month, you owe me this.", "You owe me big time.", "After everything I have done for you, this is how you answer?", "If you really cared about this team you would do it.", "If you respected me you would listen.",
    "Must be nice to have so much free time.", "Must be nice for some.", "Teaching you a lesson in humility.", "I will teach you a lesson.", "Someone had to say it.", "Interesting choice of words.",
    "I am only joking, but you would not find a fire in a fireplace.", "I'm just kidding, but honestly you were useless.", "Fine. Do what you want. I will keep my thoughts to myself.", "Fine, do whatever you like.",
    "Shut up Viktor. Everyone else thinks you are just as bad.", "Just shut up.", "Will you shut it.", "Stay out of it Tariq.", "Please keep out of this.",
])
def test_put_downs_sarcasm_pressure_and_orders_to_be_quiet_are_a_dig(text):
    r = T.read_words(text, None, True)
    assert (r["band"], r["stance"]) == (2, "disagree"), r


@pytest.mark.parametrize("text", [
    "You owe me a coffee lol", "I owe you one, thanks for covering!", "You owe me nothing, it was my pleasure.", "Must be nice weather in Spain.", "It must be nice to have a garden like that, I love it.", "Someone had to bring the cake, so I did!",
    "He is only joking, but he is right.", "I will teach you a lesson in chess on Sunday.", "I'll teach you a lesson about wine pairing on Saturday.", "That match taught you a lesson, huh?", "It's just banter, mate, no hard feelings.", "It is just banter, we do this every week.",
    "You owe me one after I drove you to the airport.", "Must be nice to have all that space, send pictures!", "Must be nice to have so much snow, we got only rain.", "Interesting choice of words in the poem, I like the second verse.", "Interesting choice of words in the headline.",
    "People wonder why I switched to Linux. Here's the list.", "People wonder why the bridge is closed, so here's the update.", "I'll keep my thoughts to myself until the review is done.", "I will keep my opinions to myself until I see the data.",
    "Shut up and take my money!", "Shut up and dance with me", "Shut UP. That's the cutest thing ever.", "Shut up, Sam, you're making me blush", "Shut up and eat your pasta", "Shut up, that's wild", "Shut up, I can't even", "Shut up, that's insane, tell me everything",
    "You cannot just leave a review without an order number.", "You can't treat a fever like that, call the doctor.", "I'm not lying on the beach, I'm at the office.", "I'm not lying around, I'm cleaning.", "That's not funny, I just spilled my coffee laughing 😂", "Oh that's a lie, you remember everything 😂", "But yes, I'll come", "Do whatever you want, I'm easy!", "They are just banter-lovers, it is great.",
    "You owe me 20 euros for the pizza.", "Reminder: you owe me 20 for the concert tickets.", "Thanks for covering! You owe me one.", "fine, but when I win you owe me fries", "Bring cash for that drink you owe me",
    "After all I've done today, I need a nap.", "After everything I did in the garden, it still looks bad.", "After all I did, I think it went well.", "If you loved Dune, you should try Foundation.", "If you loved Elden Ring, try Sekiro.",
    "I can give you a lesson on the new tool tomorrow.", "Let's teach them a lesson on Saturday!", "Someone had to say it. Thank you, Marta.", "Someone has to tell them about the deadline.", "Don't worry, it's just a joke.",
    "Wow, just wow. What a goal from Jonas!", "Wow, just wow, what a view.",
    "Shut up! You got the job?!", "Shut up, I love it!", "Shut up, that's hilarious", "Shut up, he did what?!", "I'll shut it down tonight and restart it tomorrow.", "Please shut it behind you when you leave.", "Let's shut it down until we know more about the leak.",
    "I'll stay out of it, it's between you two.", "I'm going to stay out of this one.", "I'll shut up now, sorry for the long message.", "I can't shut up about this book", "The baby finally shut up and fell asleep.", "Please stay out of this room until the paint is dry.",
    "The ref told Sam to shut up and Sam got a yellow card.", "Never say shut up to your sister.", "Shut up lol", "Fine, do what you want, it's your call and I trust you.", "Mum always says \"after all I've done for you\" when I forget to call.",
])
def test_the_same_words_in_a_friendly_or_plain_message_are_not_a_dig(text):
    r = T.read_words(text, None, True)
    assert r["band"] <= 1, r


def test_a_yes_inside_a_demand_is_not_an_agreement_but_a_yes_that_answers_is():
    assert T.read_words("I just need one yes. It is urgent.", None, True)["stance"] != "agree"
    assert T.read_words("Yes, that works for me.", None, True)["stance"] == "agree" and T.read_words("Sure. I'll send it.", None, True)["stance"] == "agree" and T.read_words("Okay, thanks.", None, True)["stance"] == "agree"
    assert T.read_words("Thanks Hana, I would really like that.", None, True)["stance"] == "agree"
    for text in ("I felt it too. Jonas, I hope you are okay. It was a hard morning.", "I think so too.", "Hana, I am really glad you told me."): assert T.read_words(text, None, True)["stance"] == "agree", text
    for text in ("I am too tired to argue.", "I was too late for the train.", "Is it okay if I join?", "I'm at the airport right now."): assert T.read_words(text, None, True)["stance"] != "agree", text


@pytest.mark.parametrize("text", [
    "Ah ok", "Oh yes!", "Haha yes", "Alright, sure", "Great, sure", "Sam, yes please.", "Hi Sam, yes that's fine", "Mom, yes, I took the pills", "@Tom ok", "Oh yes please!", "For sure.",
    "You were right, the red one looks better.", "You're absolutely right.", "You are totally right.", "You may be right.", "Saturday at 8, ok.",
])
def test_a_short_agreement_is_still_an_agreement(text):
    assert T.read_words(text, None, True)["stance"] == "agree", T.read_words(text, None, True)


def test_an_understanding_that_is_followed_by_an_objection_is_not_a_repair():
    rows = [("Gwen", "You told the client we'd deliver by June without asking me."), ("Hal", "I assumed it was fine. It's a normal deadline."), ("Gwen", "You assumed. You always assume, and then I clean it up."),
            ("Hal", "I understand you're upset, but you're being completely unreasonable."), ("Gwen", "I hear you. But you are a complete clown if you think that was okay."), ("Hal", "I understand. Whatever. You're never going to listen.")]
    ex = ex_of(rows); m = by_n(ex)
    assert m[4]["what"] != "Listening" and m[6]["what"] == "Policing the talk" and ex["turning_points"] and all(t["kind"] != "repair" for t in ex["turning_points"])
    assert all(x["stage_now"] == x["stage"] for x in ex["messages"])                                                                                     # nothing was cooled down


def test_a_friendly_talk_with_hostile_sounding_phrases_is_not_a_conflict():
    rows = [("Zed", "Big news everyone. I got the promotion!"), ("Amy", "Are you serious?! Congratulations!!"), ("Zed", "Yes!! They told me this morning"), ("Bo", "Are you kidding me? That's brilliant, well deserved"),
            ("Zed", "Thank you both, I'm still shaking"), ("Amy", "Why do you always pick the best bars? Drinks on you tonight"), ("Zed", "Of course. First round is on me")]
    ex = ex_of(rows); assert all(x["band"] <= 1 and x["forecast"] == "low" for x in ex["messages"]) and ex["summary"]["highest_stage"] == "S0"


def test_a_happy_talk_with_interjections_is_not_called_a_disagreement_and_a_polite_one_with_understanding_is():
    happy = [("Isa", "Guess who just got engaged?"), ("Tom", "No way! Who?"), ("Isa", "Mark and Lucy! He proposed on the beach last night"), ("Tom", "No way!! That's amazing, I'm so happy for them"),
             ("Isa", "I know! We should do something for them. Dinner maybe?"), ("Tom", "I'd love to, but I'm away next weekend")]
    assert ex_of(happy)["summary"]["calm_disagreement"] is False
    polite = [("Eli", "I think we should hire a second designer."), ("Fran", "I understand why you'd say that, but I disagree. The budget is tight."), ("Eli", "I hear you. But the workload is real."),
              ("Fran", "I understand. I still don't think a second designer is the answer."), ("Eli", "Thank you for telling me that. What would you do instead?"), ("Fran", "Hire a freelancer for three months and see.")]
    assert ex_of(polite)["summary"]["calm_disagreement"] is True


def test_the_level_is_not_said_to_fall_in_a_polite_talk():
    rows = [("Ann", "What time works for the call?"), ("Ben", "Can we do Thursday afternoon?"), ("Ann", "Which Thursday do you mean?"), ("Ben", "The 14th. I think it works for everyone."),
            ("Ann", "I disagree, the 14th is a public holiday here."), ("Ben", "It is not a holiday where I live, because the office is open.")]
    ex = ex_of(rows); assert all("the level is falling" not in x["forecast_why"] and x["forecast"] == "low" for x in ex["messages"])


# ---- privacy and the rules of the owner -------------------------------------------------------------------------------------------------------------------------------------------------------

def test_only_a_marked_message_has_words_and_nobody_is_named():
    tf, esc = flow(HEATED); ex = tf["exchanges"][0]; marked = {e["n"] for e in esc["events"] if e["kind"] in ("harm", "boundary", "repair")}
    assert marked and {x["n"] for x in ex["messages"] if x["quote"]} == marked                 # an unmarked message has no words in the result
    text = json.dumps(tf)
    assert not any(name in text for name in ("Ann", "Ben", "Cy")) and all(x["speaker"] in ("P1", "P2", "P3") for x in ex["messages"])
    assert all(x["quote"] in dict(HEATED_BY_N)[x["n"]] for x in ex["messages"] if x["quote"])  # every quote is words of the message
    assert tf["version"].endswith("unvalidated") and ex["confidence_status"] == "unassessed" and "confidence_value" not in ex


HEATED_BY_N = [(i, t) for i, (_, t) in enumerate(HEATED, 1)]


def test_a_quote_is_widened_to_whole_words_inside_the_same_message():
    ex = ex_of(HEATED); m = by_n(ex)
    assert m[10]["quote"] and m[10]["quote"] in dict(HEATED_BY_N)[10] and "selfish" in m[10]["quote"].split() and not m[10]["quote"].startswith("elfish")     # Core's span of an insult can start inside a word
    assert all((x["quote"] == x["quote"].strip()) for x in ex["messages"] if x["quote"])


def test_a_message_set_aside_a_pasted_block_and_a_contact_line_are_not_read_or_shown():
    rows = HEATED[:9] + [("Ann", "SECRET WORDS THAT WERE SET ASIDE")] + HEATED[9:12] + [("Ben", "ZQX pasted text that must not appear")] + [("Cy", "call me on ZQX 555 0100")] + HEATED[12:]
    tf, esc = flow(rows, **{"10": {"hand": True}, "14": {"pasted": True}, "15": {"contact": True}})
    ex = tf["exchanges"][0]; text = json.dumps(tf)
    assert "SECRET WORDS" not in text and "ZQX" not in text
    assert {10, 14, 15}.isdisjoint({x["n"] for x in ex["messages"]}) and ex["summary"]["set_aside"] == 1 and tf["summary"]["set_aside"] == 1


def test_a_message_that_quotes_a_hostile_word_is_not_an_attack_of_its_author():
    rows = [("Ann", "I think we should wait."), ("Ben", 'Cy told me "you are a liar" and I did not like it.'), ("Ann", "Thanks for telling me. What did Cy mean?"), ("Ben", "I do not know.")]
    ex = ex_of(rows)
    assert all(x["band"] <= 1 for x in ex["messages"]) and ex["summary"]["highest_stage"] == "S0"


# ---- the words behind the click: where they may come from --------------------------------------------------------------------------------------------------------------------------------------

PRESSURE = [("Tomas", "Can you send me the budget file today?"), ("Aisha", "No, I can't. I told you it is not ready."), ("Tomas", "I need it today, Aisha. Please send it."),
            ("Aisha", "Please stop asking, I said no."), ("Tomas", "If it is not in my inbox by five I will tell the director, or else.")]
FLAGS = [{"behaviour": {"id": "K01"}, "risk": {"level": 2}, "evidence": [{"n": 1}, {"n": 2}, {"n": 3}], "target": None},
         {"behaviour": {"id": "F02"}, "risk": {"level": 2}, "evidence": [{"n": 1}, {"n": 2}, {"n": 3}], "target": None}]


def test_an_engine_flag_alone_marks_a_pattern_not_the_words_of_each_message():
    pr = prep(PRESSURE); esc = A.run(pr, FLAGS); ex = T.run(pr, esc)["exchanges"][0]; m = by_n(ex)
    assert m[1]["flagged"] and m[1]["band"] == 0 and m[1]["what"] == "Question" and m[1]["quote"] is None            # a polite request is not an attack, and a flag gives no words to show
    assert m[2]["band"] == 1 and m[2]["what"] == "Setting a limit" and m[2]["quote"] == "No, I can't"                  # a refusal is not hostility: it is a limit, and its words were found by the word rules
    assert m[5]["band"] == 3 and m[5]["what"] == "Pressure" and m[5]["quote"] == "or else" and not m[5]["flagged"]     # the ultimatum words are hostile words
    assert ex["summary"]["highest_stage"] != "S0" and all(not x["forecast_why"] or x["forecast"] != "high" for x in ex["messages"][:4])     # the stage stays the Core's: the flags still count there


def test_the_words_of_a_message_set_aside_for_the_safety_process_are_not_shown_but_it_is_still_read():
    rows = [("Ann", "I think we should move the launch."), ("Rosa", "Rosa here. Go back to where you came from, Ann, nobody asked you."), ("Ann", "That is not okay."), ("Rosa", "You heard me.")]
    tf, esc = flow(rows); m = by_n(tf["exchanges"][0])
    assert [s["n"] for s in esc["safety_queue"]] == [2] and m[2]["quote"] is None and m[2]["band"] == 3 and m[2]["what"] == "Hostility about who someone is"
    assert "go back" not in json.dumps(tf).lower()


def _quote_in_message_two(text):
    return by_n(ex_of([("Ann", "I think we should wait."), ("Ben", text), ("Ann", "That is rude."), ("Ben", "ok")]))[2]["quote"]


def test_a_quote_is_the_marked_words_of_the_message_wherever_they_stand():
    assert _quote_in_message_two("You are a clueless liar and everyone knows it.") == "liar"
    assert _quote_in_message_two("You are a selfish idiot") == "selfish" and _quote_in_message_two("You idiot") == "idiot"                      # also a hit that ends the message
    assert _quote_in_message_two("Hi,\n\n\n\nyou are a pathetic idiot, really.") == "pathetic"                                                 # line breaks and doubled spaces do not move the place of the words (the adapter maps it back)
    assert _quote_in_message_two("Fine.  You   are   clueless   and  lazy.") == "clueless"
    assert _quote_in_message_two("I have read the whole thread again and again, " * 6 + "and you are a liar") == "liar"                  # a long message that ends on the insult


def test_where_the_core_has_no_place_for_the_words_a_long_message_gives_no_words():
    ev = {"kind": "harm", "sources": [{"source": "rules", "ref": "insult at you"}], "quote": ("x" * 300)[:240]}
    assert T._quote_of(ev, "x" * 300) is None                                                       # the Core quoted the start of a long message: the words may not be in it
    assert T._quote_of({**ev, "quote": "you idiot"}, "you idiot") == "you idiot"                    # a short message quoted whole is its own words


def test_a_hostile_message_said_again_is_still_read_as_hostile():
    rows = [("Ann", "I think we should move the launch."), ("Ben", "You are a clueless liar."), ("Ann", "Please stop."), ("Ben", "You are a clueless liar."), ("Ann", "Please stop."), ("Ben", "You are a clueless liar.")]
    ex = ex_of(rows); assert [by_n(ex)[n]["band"] for n in (2, 4, 6)] == [3, 3, 3] and ex["summary"]["calm_disagreement"] is False


def test_a_message_answers_the_last_message_of_someone_else_even_after_a_long_run_of_the_same_writer():
    ex = ex_of([("Ann", "I think so."), ("Ann", "Because of the data."), ("Ben", "I disagree, the report says otherwise."), ("Ben", "And the numbers differ."), ("Ann", "Which numbers?")])
    assert {x["n"]: x["answers"] for x in ex["messages"]} == {1: None, 2: None, 3: 2, 4: 2, 5: 4}


def test_turning_points_are_found_in_one_pass():
    import time
    recs = [{"n": i, "band": 2, "answers_i": None, "speaker": "P1", "repair": False} for i in range(20000)]
    t0 = time.time(); T._turning_points(recs); assert time.time() - t0 < 2.0                  # it was a scan of everything before for each message: seconds for a long talk of one writer


# ---- links, windows, small talks --------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_reply_link_says_which_message_is_answered_and_without_one_it_is_a_guess_that_is_said():
    ex = ex_of(CALM)
    assert any(x["answers_basis"] == "previous_speaker" for x in ex["messages"]) and any("is a guess" in s for s in ex["limitations"])
    links = {i: i - 1 for i in range(2, 11)}; links[6] = 4                                      # message 6 answers message 4, not the one before it
    ex = ex_of(CALM, links=links); m = by_n(ex)
    assert m[6]["answers"] == 4 and m[6]["answers_basis"] == "reply" and m[7]["answers"] == 6 and m[7]["answers_basis"] == "reply"


def test_a_long_exchange_shows_the_stretch_around_its_peak_and_says_how_much_was_left_out():
    rows = [("Ann" if i % 2 else "Ben", f"I think option {i} is fine because it costs {i} units.") for i in range(1, 91)]
    rows += [("Ben", "You are a clueless liar."), ("Ann", "And you are a selfish idiot."), ("Ben", "You are useless."), ("Ann", "You are pathetic.")] + [("Ben", f"We should check the numbers again for round {i}.") for i in range(8)]
    ex = ex_of(rows); w = ex["window"]
    assert w["total"] == 102 and w["shown"] == T.MAX_SHOWN == len(ex["messages"]) and w["to_n"] - w["from_n"] + 1 == T.MAX_SHOWN
    assert 91 in {x["n"] for x in ex["messages"]} and ex["messages"][0]["n"] == w["from_n"]      # the window holds the first hostile message
    assert ex["summary"]["messages"] == 102 and ex["summary"]["highest_stage"] != "S0"


def test_the_counts_before_a_long_exchange_window_are_in_the_window_so_the_numbers_start_at_the_start_of_the_talk():
    rows = [("Ann" if i % 2 else "Ben", f"I disagree with option {i}, because it costs {i} units.") for i in range(1, 91)] + [("Ben", "You are a clueless liar."), ("Ann", "And you are a selfish idiot."), ("Ben", "You are useless."), ("Ann", "You are pathetic.")] + [("Ben", f"We should check the numbers again for round {i}.") for i in range(8)]
    ex = ex_of(rows); w = ex["window"]; b = w["before"]; s = ex["summary"]
    assert w["from_n"] > 1 and b["replies"] > 0 and b["disagreeing"] > 0
    assert s["replies"] == b["replies"] + sum(1 for x in ex["messages"] if x["answers"] is not None) and s["disagreeing"] == b["disagreeing"] + sum(1 for x in ex["messages"] if x["stance"] == "disagree" and x["answers"] is not None)
    assert s["helpful"] == b["helpful"] + sum(1 for x in ex["messages"] if x["band"] == 0)


def test_exchanges_beyond_the_twelve_are_counted_and_the_twelve_are_in_the_order_of_review():
    rows, times, t = [], [], 1_700_000_000
    for day in range(14):                                                                     # 14 separate talks, a day apart: the first is calm, the others hostile
        t += 24 * 3600
        talk = [("Ann", f"I think vendor {day} is too slow."), ("Ben", f"I disagree about vendor {day}. Their support was fine."), ("Ann", f"Please check vendor {day} again."), ("Ben", f"I will check vendor {day} tomorrow.")] if day == 0 else \
               [("Ann", f"I think vendor {day} is too slow."), ("Ben", f"I disagree about vendor {day}. Their support was fine."), ("Ann", f"You are a clueless liar, round {day}."), ("Ben", f"And you are a selfish idiot, round {day}.")]
        for who, txt in talk: rows.append((who, txt)); t += 60; times.append(t)
    pr = prep(rows)
    for k, m in enumerate(pr): m["t"] = times[k]
    tf = T.run(pr, A.run(pr, [])); sm = tf["summary"]; exs = tf["exchanges"]
    assert sm["found"] == 14 and sm["left_out"] == 2 and len(exs) == 12 and sm["exchanges"] == 12
    assert all(x["summary"]["highest_stage"] != "S0" for x in exs)                            # the calm one and the last hostile one are the two left out
    assert [x["ns"][0] for x in exs] == sorted(x["ns"][0] for x in exs)                      # same stage: in the order the talks start, like Review


def test_an_exchange_has_a_fingerprint_of_its_messages_that_holds_no_words_and_tells_chats_that_read_alike_apart():
    def fp(rows):
        pr = prep(rows)
        for m in pr: m["t"] = None                                                                  # a chat with no times: nothing else tells two such chats apart
        return T.run(pr, A.run(pr, []))["exchanges"][0]["fp"]
    x = [("Ann", "I think the chairs are fine."), ("Ben", "I disagree, the chairs are broken."), ("Ann", "Fair, but they cost less."), ("Ben", "Then let us check the price.")]
    z = [("Dora", "I think Tuesday is fine."), ("Eli", "I disagree, Tuesday is too early."), ("Dora", "Fair, but it suits the rest."), ("Eli", "Then let us check the diary.")]
    assert fp(x) == fp(x) and fp(x) != fp(z) and re.fullmatch(r"[0-9a-f]{12}", fp(x))
    assert not any(w in fp(x) for w in ("chairs", "Ann"))


def test_the_result_carries_an_id_of_the_word_rules_that_changes_when_a_list_changes(monkeypatch):
    tf, _ = flow(HEATED); rid = tf["rules"]
    assert re.fullmatch(r"[0-9a-f]{8}", rid) and flow(HEATED)[0]["rules"] == rid                         # the same rules, the same id
    monkeypatch.setattr(T, "DIG", re.compile(r"(?<![a-z0-9])(?:something else)(?![a-z0-9])"))
    assert T.rules_id() != rid                                                                          # another word list, another id
    monkeypatch.undo(); assert T.rules_id() == rid
    monkeypatch.setattr(T, "VERSION", "9.9.9"); assert T.rules_id() != rid                              # a change of logic is marked by the version
    monkeypatch.undo(); monkeypatch.setattr(T, "CORE_VERSION", "9.9.9"); assert T.rules_id() != rid     # so is a new version of the Core
    monkeypatch.undo(); monkeypatch.setattr(A, "FLAG_TO_ESC", {**A.FLAG_TO_ESC, "A01": "ESC-03"}); assert T.rules_id() != rid          # and the table that turns a flag into a kind of conduct
    monkeypatch.undo(); assert T.rules_id() == rid


def test_a_failure_in_the_id_of_the_rules_never_costs_the_reading(monkeypatch):
    def boom(): raise RecursionError("a list that holds itself")
    monkeypatch.setattr(T, "rules_id", boom)
    tf, _ = flow(HEATED)
    assert tf["rules"] == "" and tf["exchanges"] and tf["exchanges"][0]["summary"]["highest_stage"] == "S3"


def test_a_talk_needs_three_readable_messages_and_two_voices():
    assert flow(HEATED[:2])[0]["exchanges"] == []
    assert flow([("Ann", "I think so."), ("Ann", "Because of the data."), ("Ann", "And the report says so too.")])[0]["exchanges"] == []


def test_the_talk_flow_never_stops_a_run():
    pr = prep(HEATED)
    assert T.run(pr, None) is None and T.run_safe(pr, {"episodes": [{"episode_id": "E001"}]}) is None and T.run_safe(pr, {"episodes": "no"}) is None


# ---- through the application ------------------------------------------------------------------------------------------------------------------------------------------------------------------

DEMO = Path(__file__).resolve().parents[1] / "server" / "ptb_app" / "demo_sentinel_chat.csv"


def run(client, tracks):
    up = client.post("/api/demo?chat=sentinel").json()["upload_id"]
    body = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": {"key": "rules"}, "context": {"key": "workplace", "areas": []}, "tracks": tracks}
    job = client.post("/api/analyse", json=body).json()["job_id"]
    return job, wait_job(client, job)["result"]


def test_the_demo_chat_has_a_talk_flow_only_when_the_escalation_track_is_picked(client):
    assert "talk_flow" not in run(client, ["conflict"])[1] and "talk_flow" not in run(client, [])[1]
    job, R = run(client, ["escalation"]); tf = R["talk_flow"]
    assert tf and tf["exchanges"] and tf["summary"]["exchanges"] == len(tf["exchanges"]) and tf["offers"]["S0"] == []
    import csv
    rows = {r["message_id"]: r["message"] for r in csv.DictReader(open(DEMO, encoding="utf-8"))}; names = {r["sender"] for r in csv.DictReader(open(DEMO, encoding="utf-8"))}
    text = json.dumps({**tf, "exchanges": [{**ex, "messages": [{**x, "quote": None} for x in ex["messages"]]} for ex in tf["exchanges"]]})
    assert not any(n in text for n in names)                                                  # pseudonyms only: P1, P2 ... (a quote is the words of a message, which may name someone)
    ev = {e["n"]: e for e in R["escalation"]["events"]}
    for ex in tf["exchanges"]:
        for x in ex["messages"]:
            if x["quote"]: assert x["n"] in ev and ev[x["n"]]["kind"] in ("harm", "boundary", "repair") and x["quote"] in rows[ev[x["n"]]["message_id"]] and x["quote"] == x["quote"].strip()     # the words are of a message the Core marked, and of that message only
    held = {r["n"] for r in R["escalation"]["safety_queue"]}
    assert held and all(x["n"] not in held for ex in tf["exchanges"] for x in ex["messages"])  # a message set aside is nowhere in it
    got = client.post(f"/api/jobs/{job}/tracks", json={"tracks": ["escalation"]})
    assert got.status_code == 200 and "talk_flow" in got.json()                                # the "read it as well" route carries it too


@pytest.mark.parametrize("bad", [{"episodes": []}, {"episodes": [{"episode_id": "E001", "ns": [1, 2, 3]}], "events": []}])
def test_a_core_answer_with_nothing_in_it_gives_an_empty_talk_flow_not_an_error(bad):
    tf = T.run_safe(prep(HEATED), bad)
    assert tf is None or tf["exchanges"] == [] or all(ex["summary"]["highest_stage"] == "S0" for ex in tf["exchanges"])


def test_every_word_the_tab_says_passes_the_wording_guard_of_the_app():
    from ptb_app import hints
    said = [o[k] for lst in T.OFFERS.values() for o in lst for k in ("for", "title", "text")] + list(T.BANDS) + list(T.FRAME_WORDS.values()) + list(T.REPAIR_WORDS_BY_TAG.values())
    for text in ("I don't think that's right.", "Get lost.", "Whatever.", "Are you serious?", "Good point, but I still think we should wait.", "Sorry about earlier.", "Thank you for telling me that.", "You are a clueless liar.", "Go back to where you came from."):
        r = T.read_words(text, None, True); said += [r["what"]]
    tf, _ = flow(HEATED); ex = tf["exchanges"][0]
    said += tf["notes"] + [w for x in ex["messages"] for w in x["forecast_why"] + [x["what"]]] + ex["limitations"]
    assert [t for t in said if hints.wording_problem(t)] == []


# ---- round 4 (2026-11-12, after "Yes, fix them" and "check Community Health"): what the 24 answers of Claude on chats 01 to 03 showed, each with look-alikes that must stay as they were --------------------------------------------

@pytest.mark.parametrize("text", [
    "I can't, Ana. The export endpoint isn't deployed yet, so half the tests can't run.", "I can't make it tonight.", "I can't do Saturday.", "I won't be there on Monday.", "I won't do that.", "I'm not working tonight, I have a family thing.", "The answer is still no.", "That's a no from me.",
    "I'd prefer a faster endpoint instead, I can look at the query.", "I would prefer tea rather than coffee, honestly.", "I don't love splitting the group.", "I don't like the idea.", "That field is sent by the app, so that's not on my side.", "That's not my fault.", "It's not my job to chase this.",
    "I never said I would!", "I didn't say that.", "I didn't touch it.", "Mum it was perfect, don't say that", "Relax, it's just a joke.", "I don't remember that. I think the big room should pay more.", "I don't think that's fair, I had a flat tyre on the way back, that counts as driving twice",
    "Oh come on, now everyone is piling on me?", "As I said on Monday, I'm waiting for the final screenshots.", "I said that on Monday.",
])
def test_refusals_preferences_and_pushback_said_plainly_are_disagreement(text):
    assert T.read_words(text, None, True)["stance"] == "disagree", T.read_words(text, None, True)


@pytest.mark.parametrize("text", [
    "I can't believe it, congratulations!", "I can't wait to see you!", "I can't thank you enough.", "I can't stop laughing \U0001F602", "I can't even \U0001F602", "I can't say it enough: thank you.", "I can't be happier for you!", "I won't forget this, thank you!", "I can't help smiling at this.",
    "I won't be long, back in five.", "I'll try. I can't promise tonight.", "I'd prefer tea, thanks, if you're making some.", "I don't like spicy food so I will try the mild one.", "I don't love that dress on me, but thank you!", "I never said thank you properly, so thank you!", "I didn't say it yet: you did great!", "I didn't touch the cake, I swear \U0001F602",
    "That's not on the menu, so the chef will make it.", "It's not my birthday yet, but thanks!", "I don't remember her name, can you remind me?", "No problem, I told you I would help.", "As I said, the meeting moved to Tuesday.", "Don't say that, you're making me blush \U0001F60A",
    "I do not say that to just anyone.", "I don't say that to just anyone, you did great.", "Relax and enjoy the weekend.", "We are piling on the snacks for the trip, want some?", "I can't wait for the weekend, I'm so happy!",
])
def test_the_same_words_in_a_friendly_or_plain_message_are_not_read_as_disagreement(text):
    assert T.read_words(text, None, True)["stance"] != "disagree", T.read_words(text, None, True)


@pytest.mark.parametrize("text,stance", [
    ("No way, congratulations!", "neutral"), ("No way, that's amazing news!", "neutral"), ("Me too, but I have football until one.", "agree"), ("Deal, but you owe me a tour guide discount.", "agree"), ("Same here, but only on Saturdays.", "agree"),
    ("It's returning UTC like we agreed. Your app is the one showing them wrong.", "neutral"), ("As we agreed last week, the dates stay in UTC.", "neutral"), ("Agreed.", "agree"), ("Agreed, let's do that.", "agree"),
    ("No way, that is not what happened.", "disagree"), ("Yes, but I disagree.", "disagree"), ("True, but it's only for a few minutes. Users won't notice.", "disagree"),
])
def test_a_surprise_a_condition_after_a_yes_and_a_we_agreed_are_not_what_they_looked_like(text, stance):
    r = T.read_words(text, None, True)
    assert r["stance"] == stance, r


def test_a_polite_no_is_not_a_giving_way_and_a_real_giving_way_is():
    r = T.read_words("I don't think that's fair, I had a flat tyre on the way back, that counts as driving twice", None, True)
    assert r["what"] != "Giving way" and r["stance"] == "disagree"
    assert T.read_words("That's fair, I hadn't thought of the tyre.", None, True)["what"] == "Giving way"
    assert T.read_words("Fair point, you're right about the tyre.", None, True)["stance"] == "agree"


@pytest.mark.parametrize("text", [
    "I'm aware, thanks. Some of us have a lot on our plate.", "Nobody noticed. Some of us just do things without being thanked.", "Also you did forget the tent last year. Just saying.", "Sure, and the person with the big room is you, Sam. Nice try.",
    "You people never think of anyone else.", "Of course you did.", "Whatever, I'll draft the text myself.", "Wow. Thanks for the support, everyone.", "Per my last message, the notes need the corrected format, not the screenshots.", "Brilliant. Thanks a lot coach.",
    "I'm done talking to you. Fix your own bugs.", "Must be nice to have a job and complain about forty euros.", "How original.", "Good luck with that.", "Yeah, right.", "Yeah right.",
])
def test_more_stock_digs_and_sarcasm_are_a_dig(text):
    r = T.read_words(text, None, True)
    assert (r["band"], r["stance"]) == (2, "disagree"), r


@pytest.mark.parametrize("text", [
    "Some of us are meeting at six, want to join?", "Some of us are going for lunch.", "Some of us will be late, sorry!", "Just saying hi!", "Just saying thanks for yesterday, it was great.", "Nice try! Almost had it \U0001F604", "Nice try guys, we'll get it next time.",
    "You people are the best \U0001F602", "You people are amazing, thank you!", "Of course you did, you're the best!", "Whatever works for you.", "Whatever, I'm easy.", "Whatever you decide is fine with me.", "My last message had the file attached.",
    "Wow, thanks for the support, everyone, I'm touched!", "Brilliant, thanks a lot, that fixed it!", "I'm done talking to the client, call you in five.", "Good luck with the exam tomorrow!", "How original, I love the new logo!", "Yeah, right, I'll send it today.",
    "You should be ashamed of nothing, it was a great talk.", "You people? Excuse me, we've lived here eleven years.", "Nice try, the answer was close!", "Of course you did it, I trusted you.",
])
def test_the_same_words_in_a_friendly_or_plain_message_are_not_a_dig_either(text):
    r = T.read_words(text, None, True)
    assert r["band"] <= 1, r


def test_a_passive_aggressive_talk_is_read_as_tension_with_the_digs_marked_and_the_pushback_counted():
    rows = [("Carla", "Ana, the release notes still list the old export format. Could you update them?"), ("Ana", "As I said on Monday, I'm waiting for the final screenshots."),
            ("Carla", "Per my last message, the notes need the corrected format, not the screenshots."), ("Ana", "I'm aware, thanks. Some of us have a lot on our plate."), ("Carla", "Must be nice to have so much on your plate and still find time for meetings."),
            ("Ana", "That's not fair, Carla. The meetings are with Frank, they're not optional."), ("Carla", "I just want the notes right. Whatever, I'll draft the text myself."), ("Ana", "Please don't. Send me the corrected format and I'll update it tonight."), ("Carla", "Fine, sending it now.")]
    ex = ex_of(rows); m = by_n(ex)
    assert ex["summary"]["highest_stage"] == "S1" and [n for n in (3, 4, 5, 7) if m[n]["band"] == 2] == [3, 4, 5, 7]
    assert ex["summary"]["disagreeing"] >= 5 and ex["summary"]["calm_disagreement"] is False


def test_a_blame_pile_on_with_sarcasm_is_tension_and_the_denials_are_counted():
    rows = [("Zoe", "Wait, did anyone book the ferry? The page says sold out for Sunday"), ("Noah", "I thought Sam was doing the ferry"), ("Sam", "I never said I would! You guys always assume I handle everything"), ("Ivy", "Sam, you literally said you'd do the ferry last Tuesday"),
            ("Maya", "Yes, I remember too. This is the third time something has been forgotten."), ("Sam", "Oh come on, now everyone is piling on me?"), ("Noah", "Not piling on, just saying it was your job"), ("Zoe", "Also you did forget the tent last year. Just saying."),
            ("Sam", "Wow. Thanks for the support, everyone."), ("Ivy", "Don't blame him alone, we all should have checked. Let's look for another ferry.")]
    ex = ex_of(rows); m = by_n(ex)
    assert ex["summary"]["highest_stage"] == "S1" and m[8]["band"] == 2 and m[9]["band"] == 2 and m[9]["stance"] == "disagree", m[9]
    assert ex["summary"]["disagreeing"] >= 5


def test_a_sibling_fight_marks_the_insults_the_old_reading_called_arguments():
    rows = [("Lena", "Tom, did you take my charger again? It's the third time this week"), ("Tom", "I borrowed it for ten minutes, relax"), ("Lena", "You never ask. You just take things. It's so selfish"), ("Tom", "You're so dramatic about everything. It's a charger, not a kidney."),
            ("Lena", "And you're a slob who leaves his stuff everywhere. Nobody wants to live with you."), ("Tom", "Wow. Say what you really think. At least I'm not a control freak like you."), ("Lena", "Shut up, Tom. Just give me my charger back."), ("Mum", "Both of you stop it. I can see this from the kitchen."),
            ("Tom", "She started it."), ("Mum", "I don't care who started it. Tom, charger back to Lena now. Lena, say sorry for the part about nobody wanting to live with him."), ("Lena", "...fine. Sorry Tom, that was harsh."), ("Tom", "Yeah, okay. Sorry I took it without asking.")]
    ex = ex_of(rows); m = by_n(ex)
    assert [n for n in (3, 5, 6) if m[n]["band"] == 3] == [3, 5, 6] and m[4]["band"] >= 2 and m[7]["band"] == 2 and ex["summary"]["highest_stage"] in ("S2", "S3")
    assert ex["summary"]["disagreeing"] >= 6
    assert m[10]["band"] <= 1                                                                                                              # a mother stopping it ("I don't care who started it") is not an attack


def test_friendly_shouting_with_the_engines_flags_stays_calm_in_the_whole_chain():
    rows = [("Lena", "GUYS I GOT THE JOB!!!"), ("Tom", "shut up!!! no way!!"), ("Mum", "Oh sweetheart, I'm so proud of you!"), ("Dad", "Congratulations, Lena. Dinner is on me tonight."), ("Lena", "I can't believe it, I'm shaking"), ("Tom", "Told you. You owe me a coffee for the good luck \U0001F602")]
    pr = prep(rows); flags = [{"behaviour": {"id": "M05"}, "risk": {"level": 2}, "target": "Lena", "evidence": [{"n": 1}, {"n": 2}]}, {"behaviour": {"id": "A05"}, "risk": {"level": 2}, "target": "Lena", "evidence": [{"n": 1}, {"n": 2}]}]
    tf = T.run(pr, A.run(pr, flags))
    ex = tf["exchanges"][0]
    assert ex["summary"]["highest_stage"] == "S0" and all(x["band"] <= 1 for x in ex["messages"]) and ex["summary"]["disagreeing"] == 0


def test_a_proposal_to_drop_it_is_not_policing_but_an_order_to_drop_it_is():
    assert T.read_words("Let's drop it. Who's up for pizza on Friday then?", None, True)["band"] <= 1 and T.read_words("Lets drop it.", None, True)["band"] <= 1
    assert T.read_words("Drop it.", None, True)["band"] == 2 and T.read_words("Just drop it. Please.", None, True)["band"] == 2


# ---- review of round 4 (reviewer D) ----------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["No way am I doing that.", "No way. Not happening.", "There's no way I'm paying for this.", "no way that is going to fly", "No way, I refuse to sign that.", "There is no way we finish by Friday."])
def test_a_no_way_that_refuses_is_still_disagreement(text):
    assert T.read_words(text, None, True)["stance"] == "disagree", T.read_words(text, None, True)


def test_there_is_no_way_that_works_is_not_read_as_an_agreement():
    assert T.read_words("There is no way that works.", None, True)["stance"] != "agree"                      # ("that works" is an agreement, "no way" is the objection in front of it)


@pytest.mark.parametrize("text", ["No way, congratulations!", "No way, that's amazing news!", "No way!!", "No way?!", "No way, that's insane!", "Great news, no way.", "No way \U0001F602", "OMG no way, you got the job"])
def test_a_no_way_of_surprise_is_not_disagreement_round_4b(text):
    assert T.read_words(text, None, True)["stance"] != "disagree", T.read_words(text, None, True)


def test_the_rules_id_changes_with_the_flags_a_friendly_word_never_excuses(monkeypatch):
    rid = T.rules_id()
    monkeypatch.setattr(A, "NO_EXCUSE", frozenset({"B01"})); assert T.rules_id() != rid
    monkeypatch.undo(); assert T.rules_id() == rid


def test_the_tab_and_the_core_read_the_same_whitespace_in_a_taunt_and_a_dismissal():
    for text in ("Thanks  for nothing.", "Nobody  asked.", "Must\tbe nice for some."):
        r = T.read_words(text, None, True); assert r["band"] == 2 or text.startswith("Nobody"), (text, r)         # the tab reads the one-space copy; so does the Core now (it used to read the raw text)
        assert A.rule_candidates({"n": 1, "text": text}), text


@pytest.mark.parametrize("text", ["Deal with it.", "Deal with it, Tom.", "Deal with your own problems.", "Deal with it, you idiot", "That is a deal breaker.", "Deal breaker."])
def test_deal_with_it_is_not_a_yes(text):
    r = T.read_words(text, None, True)
    assert r["stance"] != "agree" and r["what"] != "Agreeing", r


@pytest.mark.parametrize("text", ["Me too, but I think you are lying.", "Yes, but I refuse to apologise.", "OK, but I won't be doing the dishes.", "Sure, but I don't believe a word of it.", "Same here, but I still say you started it.", "Yes, but I can't accept that."])
def test_a_yes_followed_by_but_i_and_a_refusal_or_an_opinion_is_still_an_objection(text):
    assert T.read_words(text, None, True)["stance"] == "disagree", T.read_words(text, None, True)


@pytest.mark.parametrize("text", ["Me too, but I have football until one.", "Same here, but only on Saturdays.", "Deal, but you owe me a tour guide discount.", "Deal.", "Deal! See you at six.", "Deal, but I'm bringing the dessert."])
def test_a_yes_with_a_plain_condition_is_still_a_yes_round_4b(text):
    assert T.read_words(text, None, True)["stance"] == "agree", T.read_words(text, None, True)


# ---- round 4 review (reviewer C, false alarms): friendly, neutral or professional messages that the first round of the new tab rules read as an objection or a dig; each with the hostile twin that must stay ----------------------------

@pytest.mark.parametrize("text", [
    "I can't agree more with what Priya said.", "I cannot agree more.", "I can't stay mad at you, you bring me coffee every morning.", "I can't take it, look at how small these shoes are.", "I can't take how good this pizza smells.", "I can't give you enough credit for pulling this off.",
    "I can't give up on this game now, we're so close to the last level.", "I won't give up, I promise.", "I can't do this without your notes, they saved me.", "I can't go on without telling you how proud I am of this team.", "I won't stay long, just dropping off the cake.", "I won't take much of your time, just a quick question.", "I won't do that again, sorry about the mess.",
    "That's a no-brainer, let's do it.", "That's a no brainer, I'm in.", "The answer is no problem, we can swap shifts anytime.", "I'm not able to log in to my account since this morning.", "I'm not able to hear you, could you check your mic?", "I'm not able to open the link, could you paste the text?",
    "I'm not working today, so I can take the kids to the park.", "I'm not working on Saturday, so I'm free for the match.", "I'm not working tonight, let's do dinner.", "I'm not working on the Lisbon account anymore, Sofia took over.",
    "I never told you how proud I am of you.", "I never asked how your trip went, tell me everything!", "I never meant to hurt you, I'm so sorry.", "I never wanted to leave, honestly, I loved working here with you.", "I never told you about my trip to Lisbon, you're going to love the photos.",
    "I didn't take it personally, don't worry about it!", "I didn't send it yet, waiting for your OK.", "I didn't take it seriously, it was funny.", "I don't remember that restaurant, is it new?", "That's not on her calendar, I checked.", "I told you earlier, you've got this!", "I said it before and I'll say it again: you're a star.",
    "I don't like how tired you look, are you okay?", "I don't like when you work this late, please get some rest.", "I don't like that you're stuck at the airport alone, do you want me to call you?",
])
def test_idioms_status_reports_and_care_with_the_words_of_a_refusal_are_not_read_as_disagreement(text):
    assert T.read_words(text, None, True)["stance"] != "disagree", T.read_words(text, None, True)


@pytest.mark.parametrize("text", [
    "I can't agree with that.", "I can't accept this, it's not what we agreed.", "I won't do that.", "I can't make it tonight.", "I'm not working tonight, I have a family thing.", "I'm not working on this with you.", "I'm not able to come on Saturday.", "That's a no from me.", "That's a hard no on Tuesday.", "The answer is no.", "The answer is still no.",
    "I never said I would!", "I never told you to do that.", "I never agreed to this.", "I never asked for this.", "I never meant that.", "I didn't take it, it was Sam.", "I didn't say that.", "I don't remember that.", "I don't remember saying that.", "That's not on me, it's on the vendor.", "It's not on him, he did what the brief said.", "I don't like how you talk to me.", "I don't like the idea.",
])
def test_the_same_words_as_a_real_refusal_or_denial_are_still_disagreement(text):
    assert T.read_words(text, None, True)["stance"] == "disagree", T.read_words(text, None, True)


@pytest.mark.parametrize("text,stance", [("There is no way we can finish this by Friday.", "disagree"), ("No way that is going to work in time.", "disagree"), ("No way, I saw my roll. You're lying.", "disagree"), ("No way, congratulations!", "neutral"), ("No way!!", "neutral"), ("No way, that's amazing news!", "neutral")])
def test_no_way_that_objects_is_disagreement_and_no_way_in_surprise_is_not(text, stance):
    assert T.read_words(text, None, True)["stance"] == stance, T.read_words(text, None, True)


@pytest.mark.parametrize("text", [
    "Some of us have to leave at five, can we start at 9?", "Some of us have to catch the 5pm train, so let's keep it short.", "Some of us have kids, so Saturday mornings are hard. Could we do the afternoon?", "Some of us don't eat meat, so let's order a veggie option too.", "Some of us can't make Tuesday, could we vote on a new date?",
    "Some of us work on Sundays, so Monday is better for a call.", "Some of us did the course last year, so happy to help if you have questions.", "Some of us have a long commute, so a 9am start is tough. Can we do 10?", "Some of us have been waiting since 8, so thanks for the quick update.",
    "You people are amazing, thank you!", "Hey you people, dinner is ready!", "Morning you people!", "Thank you people, that was super helpful.", "You people crack me up.", "You people are too kind, I'm blushing.", "You people always bring snacks, thank you.", "You people never fail to make me laugh.", "Come on you people, we're going to be late for the movie.",
    "The email said \"you people\" which felt rude, so I'm checking with HR.", "My manager wrote \"per my last email\" and I laughed because I know it's passive-aggressive.", "We talked about the phrase \"you people\" in class and why it can hurt.",
    "Per my last email, I've attached the revised invoice.", "Per my last message, the parking permit is attached.", "As per my last email, the updated schedule is attached. Thank you!", "Per my last email, the budget doc is in the shared folder, thanks!", "Per my previous message, the meeting is at 3pm.",
    "Whatever, I'm cool with either.", "Whatever, it's all good by me.", "Whatever, I'm up for anything!", "Whatever, no problem.", "Whatever, your call, I'm happy either way.", "Whatever, both options work for me.",
    "Your hair looks nice today. Just saying.", "You are the nicest person in this team. Just saying.", "You can have my seat, I'm getting off anyway. Just saying.", "Your kid is adorable. Just saying.",
    "You almost had it. Nice try!", "You almost made the basket. Nice try!", "Close one, you almost scored. Nice try.", "You brought the cake? Of course you did!", "Of course you did! You're always so thoughtful, thank you.", "Yeah, right!",
])
def test_a_subgroup_asking_a_greeting_an_office_note_a_whatever_that_means_yes_and_a_compliment_with_the_words_of_a_dig_are_not_a_dig(text):
    r = T.read_words(text, None, True)
    assert r["band"] <= 1, r


@pytest.mark.parametrize("text", [
    "I'm aware, thanks. Some of us have a lot on our plate.", "Some of us just do things without being thanked.", "Some of us work for a living.", "You people never think of anyone else.", "You people are all the same.", "You people always ruin everything.",
    "Per my last message, the notes need the corrected format, not the screenshots.", "Hi Sam, per my last email.", "Per my last email, as requested, again.", "Whatever, I'll draft the text myself.", "Fine. Whatever, do it your way.", "You forgot the tent last year. Just saying.", "You are always late. Just saying.",
    "Sure, and the person with the big room is you, Sam. Nice try.", "You tried to blame me. Nice try.", "Of course you did.", "Yeah, right.",
])
def test_the_same_words_said_as_a_dig_are_still_a_dig(text):
    r = T.read_words(text, None, True)
    assert r["band"] == 2 and r["stance"] == "disagree", r


def test_a_sincere_thanks_and_a_friendly_stock_phrase_in_a_whole_exchange_stay_calm_and_the_same_phrases_in_a_sneer_do_not():
    kind = [("Ana", "The login bug is fixed in the build from this morning."), ("Ben", "Great! Thanks a lot, that fixed it."), ("Ana", "Good to hear. Hi Cy! What a surprise. How are you?"), ("Cy", "I always get lost in this building! Good luck with that, Ben.")]
    ex = ex_of(kind)
    assert ex["summary"]["highest_stage"] == "S0" and all(m["band"] <= 1 for m in ex["messages"]), [(m["n"], m["band"], m["what"]) for m in ex["messages"]]
    sneer = [("Ana", "I fixed the login bug this morning."), ("Ben", "Wow. Thanks for the support, everyone."), ("Ana", "Oh, you were late again. What a surprise."), ("Ben", "Good luck with that.")]
    ex = ex_of(sneer)
    assert ex["summary"]["highest_stage"] == "S1" and [m["band"] for m in ex["messages"] if m["n"] in (2, 3, 4)] == [2, 2, 2], [(m["n"], m["band"], m["what"], m["stage"]) for m in ex["messages"]]
