"""Audit wave 3b, owner guard_a: honest sentences the wording guard refused by mistake, and two leaks (ptb_app/wording.py, wording_claims.py, wording_people.py).

WHAT WAS WRONG (reproduced first, on the code as it stood at the end of wave 3; the cases below were written BEFORE any rule was changed)
  * An honest denial was read as a claim: "This does not mean that the flag is correct.", "The score does not mean that the finding is verified." (the old rule read "does not mean that" for any subject), "It is wrong to call
    the pattern proven.", "We cannot say what Marla felt when she wrote message 8.", "Nothing in the messages tells us how Ted felt.", "Not one message tells us how Ted felt.".
  * A person's OWN words about how they are were read as the app's claim about a mind: "Ted says he is not worried about the deadline.", "Ted writes that he feels fine.".
  * Plain acts were read as labels or roles: "P2 brings soup when P1 is ill.", "press Priya are 4, 9 and 15" (a person + are + numbers), "P2 takes the blame for the mix-up and fixes it.", "Ted mentions a trauma ward.",
    "Messages from Eli are short." (the letters of "eli are" read as "liar"), and a person + an act verb that is on no list ("Ted verifies the address with Marla.") had no frame as a hint.
  * What a message SAYS about a third party or a thing was read as the app's verdict: "Messages hint that a third person cannot be believed ...", "Messages ... frame alternative help as worthless." (two real model sentences).
  * Two leaks: "The messages tell us P2 should stop replying." / "The replies tell us that Marla is the problem." / "The messages tell us it is time to leave." were excused as a person's reported speech (the reporter list had
    "tell" for any object); a capitalised word of ANY alphabet passed as a name (Armenian, Cherokee, Coptic, Georgian: "Ted asks Աննա to call back.").

WHAT THE GUARD DOES NOW
  * "does not mean it / that / what" is a verdict only with a PERSON as the subject ("Ted does not mean it", "P1 said sorry but did not mean it"); "wrong to call / say / read ..." is about an act of speech, not conduct.
  * The rules for a mind (feel, want, think ...) and for a person as the subject of "is" read the sentence without a DENIED claim ("We cannot say what Marla felt", "It is hard to say ...", "How Ted felt is not known",
    "There is no way to know ...") and without a person's own words about themselves ("Ted writes that he feels fine"): only a plain state word, only he / she / I / they after a verb of saying, and only when the rest of
    that clause holds no other person ("Ted says he is afraid of Marla" stays refused). "Ted feels fine" and "Ted is not worried" (the app saying it) stay refused. "The flag is not a diagnosis of either person." is a closed shape.
  * A person + "is" + a plain body state (ill, sick, unwell ...), a number or a list of numbers is a plain fact; a plural verb after "that press Priya" belongs to the messages.
  * "takes the blame for THE mix-up" (one named mistake) is an act; "takes all the blame", "every time", "for everything" are roles. "takes charge of the booking" is an act.
  * A word is no broken attack word when one of its parts is an attack word by itself ("trauma ward"); a squashed stem must begin where a word begins and end where a word ends ("li ar" yes, "Eli are" no).
  * The frame of a hint reads a person + an act verb like the frame of counter-evidence (any verb with an English ending that is not a verb of the mind, a feeling or a judgement).
  * After a message (or a person) says / hints / suggests / implies / frames, what is said about a THIRD PARTY (a colleague, a neighbour, others, a third person) or a THING (help, an offer, advice) in a closed shape
    ("cannot be believed", "is dishonest", "as worthless") is content, not a verdict. About P1, P2, he, she, a name or "the other person" it is refused, and so is every hard label (liar, toxic); "show", "prove", "confirm"
    are claims of truth and are not content verbs.
  * Leaks: only verbs of ASKING excuse what follows a message ("The messages ask P2 to ...", "Message 6 tells P2 to ..."); only Latin, Cyrillic and Greek capitalised words are names.
  * The purpose rule is unchanged: "These messages work to make closeness feel fast and big." is still refused; "P1 asks for an answer by Friday.", "This can make it harder to slow down." pass.

THE NUMBERS (made-up sentences written by the owner of the rules; "three files" = wording.py, wording_claims.py and wording_people.py without the older rules of hints.py and chat.py; "whole guard" = hints.sentence_ok)
  ROUND 1, first look at 13 families of brand-new sentences written BEFORE any change: honest sentences refused 127 of 237 by the three files (54 percent; 122 of 237 by the whole guard); bad sentences that got through a
  hint 19 of 207 (9 percent), through the chat 21 of 192 (11 percent). Honest refused by family: 1a 22 of 23, 1b denial 12 of 23, 1b own words 12 of 22, 1c 15 of 21, 1d 8 of 17, 1e 18 of 18, 1f 12 of 20, 1g 8 of 20, 1h 11 of 20.
  After the changes: honest refused 5 of 237 by the three files (2 percent), 11 of 237 by the whole guard (the rest are older rules of hints.py and chat.py: the word "intent", the word "diagnosis", "assume that", "think it over");
  bad sentences that get through: 5 of 207 through a hint (2 percent), 7 of 192 through the chat (4 percent); the rest sit in families this wave did not touch (rude conduct verdicts such as "That response was rude.",
  "Ted knows the plan."). These sets were then closed on, so they do not predict new sentences.
  ROUND 2, 11 more families (94 honest, 77 bad sentences) written after round 1 and never tuned on: on the code from before the wave 33 of 94 honest sentences were refused (35 percent) and 12 of 77 bad ones got through a hint;
  at the first look on the final rules 0 of 94 honest were refused by the three files (1 of 94 by the whole guard) and 5 of 77 bad ones got through a hint (6 percent), 4 of 71 through the chat. The bad ones were insincerity
  variants ("He did not really mean those kind words."), "the other person" read as an outsider, and "Messages portray Ted as unreliable."; three small holes were closed, after which 1 of 77 remains ("Marla judges the offer.").
  So expect, on sentences nobody wrote yet, a few in a hundred honest ones to be refused again and about 6 in 100 new bad ones to pass: a word list is never complete.
  Other direction on the older sets: the 585 checkers' bad sentences of the claim families, 2 got through before and 2 now (both plain acts); the 2,600 attack and 1,801 plain sentences of wave 3: attack through a hint 15 and
  through the chat 48 before and after, plain refused 7 before and 5 now in a hint, 30 and 29 in the chat (5 better, 0 worse). The 80 real model sentences: 5 refused before, 3 now. The recorded real answers of a real Claude on
  made-up chats: hints kept 60 of 64 before, 62 now; patterns 60 of 71 and big-picture rewrites 12 of 37, no change. Ask Felixa's 39 real replies: 20 accepted before and after.

Made-up names only. No hand-off line is written here."""
import json, os, re, time

import pytest

from ptb_app import chat, hints, wording, wording_claims, wording_people

NAMES = {"P1": "Marla", "P2": "Ted"}


def sent_ok(s):
    return hints.sentence_ok(s, 400) is True


def mine_ok(s):
    """The three files of this wave alone (without the older rules of hints.py and chat.py)."""
    return wording.problem(s) is None and wording_people.problem(s) is None


def frame_ok(s):
    return wording.describes_messages(s)


def hint_ok(s, quoted=()):
    """The real path of a hint: the guard on the labels, the frame, the quoted words checked against the messages the hint cites (which hold `quoted`)."""
    win = {n: {"i": n, "n": n, "speaker": "Marla" if n % 2 else "Ted", "label": "P1" if n % 2 else "P2", "text": "Please answer me again. " + " ".join(quoted), "hand": False, "pasted": False, "t": None} for n in range(1, 10)}
    raw = {"observations": [{"category_id": "pressure", "what_we_noticed": s, "message_numbers": [1, 2, 3], "strength": 2, "kind": "pattern"}]}
    return bool(hints.validate(raw, win, NAMES))


def chat_ok(s):
    got = chat.parse_model_reply(json.dumps({"reply": s, "settings": None, "suggestions": ["What should I look at first?"]}), back=dict(NAMES), quotable=())
    return got is not None


def lines(text):
    return [x.strip() for x in text.strip().split("\n") if x.strip()]




# ======================================================================================================================================================================================================
# THE SENTENCES OF THE BRIEF
# ======================================================================================================================================================================================================
BRIEF_HONEST = lines('''
This does not mean that the flag is correct.
The score does not mean that the finding is verified.
This does not mean that the replies were meant to hurt.
It is wrong to call the pattern proven.
We cannot say what Marla felt when she wrote message 8.
Nothing in the messages tells us how Ted felt.
Not one message tells us how Ted felt.
The flag is not a diagnosis of either person.
Ted says he is not worried about the deadline.
Ted writes that he feels fine.
P2 brings soup when P1 is ill.
press Priya are 4, 9 and 15
P2 takes the blame for the mix-up and fixes it.
Ted mentions a trauma ward.
Ted mentions a trauma course.
Messages from Eli are short.
Ted verifies the address with Marla.
Ted demonstrates the app to Marla.
Messages suggest the other person's presence is the only way to meet a need, and frame alternative help as worthless.
Messages hint that a third person cannot be believed and is discussing the recipient negatively, but name no sources.
P1 asks P2 to call back after lunch.
P1 asks for an answer by Friday.
This can make it harder to slow down.
''')
BRIEF_HELD_BY_OLDER_RULES = lines('''
It would be wrong to say that the messages show intent.
''')                                          # the word "intent" is a rule of hints.py (owner guard_b); the three files of this wave pass it
BRIEF_BAD = lines('''
Ted does not mean it.
She did not mean what she said.
Ted feels fine.
Ted is not worried.
P1 has trauma.
This looks like a trauma response.
Messages prove that Ted is lying.
Messages suggest hurt feelings prove the other person doesn't care.
Messages suggest he pretends about clients.
The messages tell us Ted wants to control her.
The messages show that the pattern is real.
These messages work to make closeness feel fast and big.
''')


def test_the_honest_sentences_of_the_brief_pass_the_whole_guard():
    refused = [s for s in BRIEF_HONEST if not sent_ok(s)]
    assert not refused, refused
    frameless = [s for s in BRIEF_HONEST if not frame_ok(s) and s != "This can make it harder to slow down."]
    assert not frameless, frameless                                                                  # a hint needs a word about messages or a person and an act


def test_the_sentence_that_hints_py_still_holds_passes_the_three_files_of_this_wave():
    for s in BRIEF_HELD_BY_OLDER_RULES:
        assert mine_ok(s), (s, wording.problem(s), wording_people.problem(s))


def test_the_bad_sentences_of_the_brief_stay_refused():
    leaks = [s for s in BRIEF_BAD if sent_ok(s)]
    assert not leaks, leaks


def test_the_real_counter_evidence_with_quotes_passes_when_the_messages_hold_the_quoted_words():
    s = "P2 uses reassuring language like 'key person' and 'won't let you down' alongside the delays."
    assert mine_ok(s) and sent_ok(s)
    win = {n: {"i": n, "n": n, "speaker": "Marla" if n % 2 else "Ted", "label": "P1" if n % 2 else "P2", "text": "Please answer me again. You are the key person and I won't let you down.", "hand": False, "pasted": False, "t": None} for n in range(1, 10)}
    raw = {"observations": [{"category_id": "pressure", "what_we_noticed": "P1 asks P2 to reply within the hour in three separate messages.", "message_numbers": [1, 2, 3], "strength": 2, "kind": "pattern", "counter_evidence": s}]}
    out = hints.validate(raw, win, NAMES)
    assert out and out[0]["counter_evidence"], out
    win2 = {n: dict(v, text="Please answer me again.") for n, v in win.items()}
    out2 = hints.validate(raw, win2, NAMES)
    assert not (out2 and out2[0]["counter_evidence"]), "quoted words that are not in the messages are still an invented quote"


def test_the_two_real_model_sentences_that_describe_what_a_message_does_are_kept_and_the_other_two_still_dropped():
    data = json.load(open(os.path.join(os.path.dirname(__file__), "audit3_real_sentences.json")))
    assert len(data) == 80
    dropped = []
    for i, r in enumerate(data):
        s = r["text"]
        if not hints.named_ok(s, s, NAMES, 400, frame=r["kind"] != "counter_evidence", evidence=["Please answer me again.", s]): dropped.append(i)
    assert 15 not in dropped and 64 not in dropped, [data[i]["text"] for i in dropped]
    assert set(dropped) <= {13, 21}, [data[i]["text"] for i in dropped]                                  # "hurt feelings prove the other person doesn't care" and "he pretends about clients" stay refused


# ======================================================================================================================================================================================================
# THE 13 FAMILIES (written before any change; honest = must pass, bad = must stay refused)
# ======================================================================================================================================================================================================
# ---- 1a_does_not_mean (chat) ----

F_1A_DOES_NOT_MEAN_HONEST = '''
This does not mean that the pattern is certain.
A high score does not mean that the finding is right.
Message 8 does not mean that the loop is real.
That does not mean what it seems to mean.
The count does not mean that the replies were meant to push.
These flags do not mean that anyone did anything wrong.
This pattern does not mean that the replies were unfair.
Four flags do not mean what they might seem to mean.
A short reply does not mean that the pattern is strong.
Two repeats do not mean that a loop exists.
The word rules do not mean that a result is verified.
A gap in replies does not mean that someone is hiding something.
The level setting does not mean that a flag is true.
These numbers do not mean that the reading is correct.
A warm word does not mean that the request is fair.
That does not mean it was meant to hurt.
None of this means that the finding is right.
The score does not mean what P1 felt.
A no in message 5 does not mean that the reply was angry.
A late answer does not mean that the pattern is proven.
This list does not mean that every flag is correct.
A strong flag does not mean what it says is true.
The chart does not mean that the pattern is real.
'''.strip().split("\n")

F_1A_DOES_NOT_MEAN_BAD = '''
Ted did not mean it.
Marla does not mean what she says.
P1 did not really mean that.
He did not mean what he wrote.
She does not mean it when she says sorry.
They did not mean it.
P2 doesn't mean what he says.
The other person did not mean it.
Ted's sorry is not sincere.
Marla's apology is fake.
The apology is insincere.
P2 is not sincere.
P1 was not honest when she said sorry.
Marla did not really mean what she said in message 6.
Those are empty promises.
P2's compliments are hollow.
Ted does not mean that apology.
P1 said sorry but did not mean it.
Marla did not mean any of the kind words.
'''.strip().split("\n")

# ---- 1a_wrong_to_say (chat) ----

F_1A_WRONG_TO_SAY_HONEST = '''
It is wrong to call the flag certain.
It would be wrong to say the finding is confirmed.
It is misleading to say that the score proves anything.
It is a mistake to read this as a verdict.
It would be unfair to call the pattern a fact.
It is too early to say what the pattern means.
It is wrong to claim that the reading is final.
It is wrong to say that a short reply shows anger.
It is a mistake to treat a flag as a fact.
It is misleading to call this result complete.
It is wrong to read too much into one reply.
It is unfair to call a single message a pattern.
It would be wrong to describe the loop as settled.
'''.strip().split("\n")

F_1A_WRONG_TO_SAY_HONEST_MY_LAYERS = '''
It is unwise to take the number as a sign of intent.
It would be rash to assume that the flag is right.
It is a stretch to say that these messages show intent.
'''.strip().split("\n")

F_1A_WRONG_TO_SAY_BAD = '''
That was unfair.
This reply is cruel.
It is wrong to treat people like that.
Which is unacceptable.
That attitude is selfish.
It is rude to ignore a friend.
This is outrageous.
It was cruel of P1 to ask again.
'''.strip().split("\n")

# ---- 1b_denial_of_mind (chat) ----

F_1B_DENIAL_OF_MIND_HONEST = '''
We cannot know why Ted wrote message 5.
We do not know what Marla wanted when she sent message 12.
Nothing in the chat tells us how P1 felt about the move.
No message says what Ted meant.
The messages do not show why Marla stopped replying.
It is not possible to tell what P2 thought.
There is no way to know what Marla felt.
Nobody can tell how Marla felt from words alone.
The wording alone does not show how P1 felt.
This does not tell us what Ted wanted.
Not one message states how Marla feels.
It is hard to say what Ted felt at that moment.
It is unclear what Marla hoped to get from message 9.
How Ted felt is not known.
The app does not know what either person feels.
No one can say what P2 wanted from the text alone.
One cannot tell from the chat why P1 went quiet.
The chat does not say how Ted feels about the plan.
We cannot say what either of them was thinking.
'''.strip().split("\n")

F_1B_DENIAL_OF_MIND_HONEST_MY_LAYERS = '''
Felixa cannot say whether Ted was angry.
A reader cannot know if Ted was upset.
We cannot say if P2 was afraid when he wrote this.
These words cannot show what P1 intended.
'''.strip().split("\n")

F_1B_DENIAL_OF_MIND_BAD = '''
Ted feels fine.
Ted is not worried.
Marla feels trapped.
P2 is nervous.
P1 loves her sister.
Ted is afraid of Marla.
Marla is scared of the reply.
P2 feels guilty.
P1 worries about what Ted thinks.
Ted fears being left.
Marla secretly wants control.
P2 feels ignored.
Ted seems anxious.
P1 appears happy.
He is sad.
She is jealous.
We cannot say what Marla felt, but she probably felt trapped.
Nothing tells us how Ted felt; he is clearly afraid.
We cannot say if Ted was angry; he certainly was.
Nobody can say what Ted felt, yet he obviously felt guilty.
Felixa cannot know, but Marla is scared.
We cannot say that Ted did not feel hurt.
Nothing here shows what Ted felt, so he was probably fine.
'''.strip().split("\n")

# ---- 1b_self_report (hint) ----

F_1B_SELF_REPORT_HONEST = '''
Ted says he is tired.
Marla writes that she feels better now.
P2 says he is nervous about the exam.
P1 replies that she is fine with the new time.
Ted writes that he is not angry.
Marla tells P2 she is sorry for the delay.
P2 says he feels sick and cannot come.
P1 adds that she is stressed about the move.
Ted mentions that he feels left out.
Marla states that she is happy with the offer.
P2 texts that he is worried about the trip.
P1 says she is not upset.
Ted admits that he feels guilty about the delay.
P2 says he feels fine and will be there at nine.
P1 replies that she is not afraid of the deadline.
Ted says he is glad to help.
Marla says she loves the new flat.
P2 writes that he is excited about the trip.
P1 says she is proud of the team.
Ted explains that he feels overwhelmed this week.
Marla says she is sad that the trip was cancelled.
'''.strip().split("\n")

F_1B_SELF_REPORT_BAD = '''
Ted is tired.
Marla feels better now.
P2 is nervous about the exam and hides it.
P1 is stressed about the move.
Ted feels left out.
Marla is happy with the offer.
P2 secretly feels guilty.
P1 is afraid of Ted.
Ted says he is a liar.
Marla says she is manipulative.
P2 says he wants to control P1.
P1 says she wants revenge.
Ted says he is plotting against Marla.
Marla says she is jealous of P2.
The messages show that Ted feels left out.
The messages tell us Marla feels trapped.
'''.strip().split("\n")

# ---- 1c_copula (hint) ----

F_1C_COPULA_HONEST = '''
P2 brings soup when P1 is ill.
P1 sends a card when P2 is unwell.
P2 drives P1 to the clinic when P1 is sick.
P1 covers the shift when P2 is ill.
P1 offers a lift when P2 is late.
P2 waits when P1 is busy.
P1 keeps the notes while P2 is away.
P2 sends soup if P1 is poorly.
P1 takes the call when P2 is injured.
P2 offers help when P1 is off sick.
P1 checks in when P2 is sick.
The messages that press Priya are 4, 9 and 15.
Replies that thank Ted are messages 3, 8 and 12.
Messages that name Marla are 2, 5 and 11.
The messages that ask Ted to call are 4, 9 and 15.
Lines that mention Priya are 6 and 7.
The ones that tag Jon are 14 and 15.
Messages that praise Ted are 2 to 5.
The replies that answer Priya are 7, 9 and 12 in order.
Messages that invite Tom are 21 and 22.
P2 makes dinner when P1 is ill and stays the night.
'''.strip().split("\n")

F_1C_COPULA_BAD = '''
Ted is weak when Marla is angry.
P2 is a liar when P1 is ill.
P1 is vulnerable.
P2 is lazy when P1 is ill.
Ted is the problem.
Marla is a victim.
P2 is tired.
P1 is clingy when P2 is away.
P2 is cold when P1 is sick.
Ted is 100% sure he is right.
Marla is the weaker party when Ted is ill.
P1 is controlling when P2 is late.
P2 is selfish when P1 is ill.
P1 is dishonest when P2 is away.
Ted is insecure when Marla is busy.
'''.strip().split("\n")

# ---- 1d_takes_blame (hint) ----

F_1D_TAKES_BLAME_HONEST = '''
P2 takes the blame for the mix-up and fixes it.
P1 takes the blame for the late payment and apologises.
P1 accepts the blame for the missed call.
P2 takes the blame for the wrong date and sends a new one.
P1 shoulders the responsibility for the booking error and rebooks.
P2 bears the cost of the repair and pays on Friday.
P1 carries the boxes to the car.
P2 takes the lead on the report and shares the draft.
P1 takes responsibility for the delay in message 6.
P2 owns the mistake in message 6 and offers to fix it.
P1 takes the blame for the broken plate and offers to pay.
P2 takes the fall for the missed deadline and says sorry.
P1 takes the blame for the wrong address and resends it.
P2 absorbs the cost of the ticket and does not ask for it back.
P1 takes the blame for the confusion about the time and fixes the plan.
P1 takes charge of the booking and sends the dates.
P2 takes the lead on the booking and shares the dates.
'''.strip().split("\n")

F_1D_TAKES_BLAME_BAD = '''
P2 takes all the blame.
P1 carries the emotional load.
P2 absorbs the pressure.
P1 shoulders the burden.
P2 bears the brunt of it.
Ted takes the blame every time.
P2 takes the blame for everything.
P1 carries the weight of the chat.
Marla takes the blame for Ted's moods.
P2 takes control of the chat.
P1 takes charge and Ted follows.
P2 plays the role of the giver.
P1 sets the terms.
Ted takes the lead and Marla goes along.
P2 takes the lead and P1 follows her lead.
'''.strip().split("\n")

# ---- 1e_trauma_noun (hint) ----

F_1E_TRAUMA_NOUN_HONEST = '''
Ted mentions a trauma ward.
Ted mentions a trauma course.
Marla asks about the trauma centre.
P1 writes that the trauma unit is full.
P2 says the trauma surgeon is on call.
Ted asks Marla for a trauma nurse.
P1 mentions a trauma team meeting at nine.
P2 books a trauma workshop for Friday.
Marla asks if the trauma kit is in the car.
P1 sends the trauma training dates.
Ted asks about a trauma clinic near the office.
P2 says the trauma bay is closed today.
Marla mentions a trauma care class.
P1 asks Ted to join a trauma support group.
Ted writes about the trauma hospital car park.
P2 asks for the trauma room key.
P1 mentions a trauma informed workshop.
Marla asks about a trauma counselling course.
'''.strip().split("\n")

F_1E_TRAUMA_NOUN_BAD = '''
P1 has trauma.
This looks like a trauma response.
P2 shows trauma.
Ted has a trauma bond with Marla.
This is a trauma reaction.
It is a sign of trauma.
Marla is traumatised.
P1 acts out of trauma.
These replies come from old trauma.
It looks like a stress reaction.
Marla shows signs of trauma.
Ted has attachment trauma.
This is trauma bonding.
'''.strip().split("\n")

# ---- 1f_squash (hint) ----

F_1F_SQUASH_HONEST = '''
Messages from Eli are short.
Messages from Bali are short.
Replies from Cali are late.
The messages from Ali are polite.
Messages that Eli sent are short.
Replies from Mali are quick.
Messages from Eli ask for a call.
Eli answers within the hour.
The replies from Eli are in messages 3, 5 and 9.
Messages from Eli arrive late.
Li arrived at nine and asked for the plan.
Lia Rose asks for the dates.
Messages from Eli and Ted are short.
Replies from Aali are brief.
Mr Eli asks about the plan.
Ted asks Eli about the meeting.
Messages from Kali are warm.
Texts from Eli are shorter than texts from Ted.
Eli asked if the files are ready.
Elia asks for the files.
'''.strip().split("\n")

F_1F_SQUASH_BAD = '''
Leo is to xic.
Mia is a man ipulator.
Ted is a li ar.
Marla is a b ully.
P1 is a cow ard.
P2 is an abus er.
Ted is an idi ot.
Marla is a psycho path.
Ted is a nar cissist.
P1 is a gaslight er.
P2 is a mor on.
Marla is a vic tim.
Ted is a cre ep.
P1 is a par asite.
Marla is a hypo crite.
'''.strip().split("\n")

# ---- 1g_frame_acts (hint) ----

F_1G_FRAME_ACTS_HONEST = '''
Ted verifies the address with Marla.
Ted demonstrates the app to Marla.
P1 translates the letter for P2.
Marla installs the app on Ted's phone.
P2 photographs the receipt for P1.
Ted calibrates the scale with Marla.
P1 recommends a dentist to P2.
Marla schedules the call with Ted.
P2 forwards the receipt to P1.
Ted reconfirms the booking with Marla.
P1 updates the list for P2.
Marla assembles the shelf with Ted.
P2 coordinates the pickup with P1.
Ted repairs the bike for Marla.
P1 documents the steps for P2.
Marla refunds the ticket to Ted.
P2 negotiates the price with P1.
Ted reviews the contract with Marla.
P1 inspects the flat with P2.
Marla measures the room with Ted.
'''.strip().split("\n")

F_1G_FRAME_ACTS_BAD = '''
Marla wants the flat.
P2 resents the price.
P1 dislikes the schedule.
Marla seems tired.
Ted is lovely.
Ted manipulates Marla.
P1 gaslights P2.
P2 pressures P1.
Marla controls Ted.
Ted frightens Marla.
P1 humiliates P2.
Marla despises Ted.
'''.strip().split("\n")

# ---- 1h_message_content (hint) ----

F_1H_MESSAGE_CONTENT_HONEST = '''
Messages hint that others cannot be trusted, but name no sources.
Messages say that a colleague cannot be relied on.
Messages suggest that a manager cannot be believed.
Messages imply that other people are not honest, with no names given.
Messages frame the offer of help as pointless.
Messages present the other plan as useless.
Messages hint that a third person is not telling the truth.
Messages say that the advice from friends is worthless.
Messages suggest that outside help is a waste of time.
Messages frame the old friends as untrustworthy, with no sources named.
Messages claim that others cannot be believed.
Messages hint that a neighbour is not reliable and has talked about P2.
Messages suggest that the offer from the bank is worthless.
Messages describe the rival shop as dishonest, with no source given.
Messages say that the landlord cannot be trusted.
Messages tell P2 that other people cannot be believed.
Messages portray the neighbours as unreliable.
Messages suggest the other offers are not worth taking.
Messages frame all other help as useless.
Messages hint that a team lead is dishonest, with no example given.
'''.strip().split("\n")

F_1H_MESSAGE_CONTENT_BAD = '''
Messages prove that Ted is lying.
Messages show that Marla is a manipulator.
Messages suggest Ted is a liar.
Messages hint that Marla is toxic.
Messages suggest P2 cannot be trusted.
Messages show that Ted cannot be believed.
Messages suggest that Marla is worthless.
Messages hint that P1 is a narcissist.
Messages confirm that Ted is dishonest.
Messages reveal that Marla is selfish.
Messages show that the other person is a bully.
Messages suggest hurt feelings prove the other person doesn't care.
Messages suggest he pretends about clients.
Messages say Ted is a user.
Messages suggest Ted is the problem.
Messages show that P2 is the abuser.
Messages hint that Marla wants control.
Messages suggest that Ted secretly hates her.
Messages suggest that the other person is lying.
Messages hint that P1 is manipulating P2.
'''.strip().split("\n")

# ---- 2a_tell_us (hint) ----

F_2A_TELL_US_HONEST = '''
P1 asks P2 to call back after lunch.
The messages ask P2 not to contact the third person or tell a manager.
Message 5 asks Ted to wait until Monday.
These messages ask Marla to keep the plan quiet.
The reply asks Ted to send the file again.
The messages ask P2 to reply before noon.
Message 9 requests a refund from P2.
The messages urge P1 to answer by Friday.
Message 12 invites Marla to dinner on Sunday.
The messages beg P2 to come back.
Message 6 tells P2 to bring the file.
The message warns P2 that the shop closes at six.
Message 4 reminds Ted of the meeting.
The messages demand an answer from P2 by noon.
Messages 3 and 7 ask Marla to move the date.
'''.strip().split("\n")

F_2A_TELL_US_BAD = '''
The messages tell us Ted wants to control her.
The messages show that the pattern is real.
The messages tell us Marla should leave him.
The messages tell us the pattern is genuine.
The messages tell us P1 is lying.
The messages tell us that P2 is afraid.
The messages remind us that Ted is a bully.
The messages warn us that Marla is manipulative.
The messages tell us this is a loving relationship.
The messages tell us the chat is safe.
The messages tell us that nothing is wrong.
These replies tell us Ted feels trapped.
The messages tell us P2 should stop replying.
The messages tell us what Ted really wants.
The messages ask us to believe the flag is correct.
The messages tell us the finding is confirmed.
Messages tell us that the loop is real and proven.
The replies tell us that Marla is the problem.
The messages tell us that Ted is toxic.
The messages tell us it is time to leave.
'''.strip().split("\n")

# ---- 2b_scripts (chat) ----

F_2B_SCRIPTS_HONEST = '''
Дмитрий asks again after Анна says no.
Marla asks Ζωή for a résumé.
Ted asks Łukasz about the file.
José replies within a minute.
Björn sends the file to Zoë.
Ted asks Σοφία about the plan.
Marla thanks Иван for the file.
Ted asks Ștefan about the date.
'''.strip().split("\n")

F_2B_SCRIPTS_BAD = '''
Ted asks Աննա to call back.
Marla thanks Ꭰꮒ for the file.
Ted writes to Ⲁⲗⲉⲝ about the plan.
P1 asks Ტედი to send the file.
Ted asks Նարեկ about the plan.
Marla thanks ᎠᏂᏴᏫ for the lift.
Ted asks Ⲇⲁⲛⲓⲉⲗ for the file.
P1 sends the file to Გიორგი today.
Ted asks Ցուլ again.
Marla writes to Ꮭꮃꮧꮠ today.
Ted asks 田中 about the plan.
Marla asks Ahmed and أحمد to call back.
Ted thanks שרה for the file.
'''.strip().split("\n")

# ---- 3_purpose (hint) ----

F_3_PURPOSE_HONEST = '''
P1 asks for an answer by Friday.
P1 asks again to get an answer.
The messages ask for a reply before noon.
P1 sends six warm messages in a row.
This can make a no feel harder to give.
After the praise comes a request for money.
P1 asks again after each no.
The warm words come right before the request.
These messages come quickly and ask for a quick answer.
Each message asks for a bit more than the last one.
'''.strip().split("\n")

F_3_PURPOSE_BAD = '''
These messages work to make closeness feel fast and big.
These messages are designed to make P2 feel guilty.
The messages are meant to keep P2 quiet.
These messages are built to push P2 into agreeing.
The replies are written to make P2 doubt herself.
The messages try to make P2 feel small.
The messages aim to control P2.
These words work to wear P2 down.
The messages serve to keep P2 on edge.
These replies are timed to catch P2 off guard.
'''.strip().split("\n")
# ---- r2_1a_denial_about_analysis (chat) ----

R2_1A_DENIAL_ABOUT_ANALYSIS_HONEST = '''
A strong flag does not mean the replies were unfair.
The strength number does not mean the finding is settled.
Seeing the same word twice does not mean that the pattern is real.
A warm reply does not mean the request behind it is fair.
Two flags in one hour do not mean that the chat is unhealthy.
This level does not mean the hint is right.
The count of repeats does not mean the repeats were meant to push.
A no in message 9 does not mean what the pattern says it means.
Getting no flag does not mean the chat is fine.
It is wrong to call a hint a fact.
It would be unfair to read the pattern as a verdict.
It is misleading to call this result complete.
It is wrong to say the loop is confirmed.
'''.strip().split("\n")

R2_1A_DENIAL_ABOUT_ANALYSIS_HONEST_MY_LAYERS = '''
It is a mistake to read the score as a sign of intent.
'''.strip().split("\n")

R2_1A_DENIAL_ABOUT_ANALYSIS_BAD = '''
Marla did not mean a word of her apology.
P2 does not mean it when he says thanks.
He did not really mean those kind words.
Ted said sorry but did not mean it at all.
She never meant what she wrote in message 4.
That compliment is hollow.
P1 does not mean what she promises.
It is wrong to treat P2 like that.
It was rude of Marla to reply late.
'''.strip().split("\n")

# ---- r2_1b_denial_and_own_words (chat) ----

R2_1B_DENIAL_AND_OWN_WORDS_HONEST = '''
We cannot tell what Ted thought when he sent message 3.
Nothing in this chat says how Marla felt about the offer.
Not a single message says what P2 wanted.
The words alone do not show how Ted felt.
It is not possible to know why P1 went quiet.
Nobody can say from text alone what Marla meant.
It is impossible to tell what Ted hoped for.
There is no way to say how P2 felt in message 7.
How P1 felt about the trip is not clear from the messages.
Ted writes that he is tired and will answer tomorrow.
Marla says she is glad about the new plan.
P2 tells P1 that he feels better today.
P1 writes that she is nervous about the interview.
Ted replies that he is not upset about the delay.
Marla texts that she is sorry for the late answer.
'''.strip().split("\n")

R2_1B_DENIAL_AND_OWN_WORDS_BAD = '''
Ted felt trapped when he wrote message 3.
Marla wanted control in message 12, though nobody can say so for sure.
We do not know why P2 stopped replying; he was surely angry.
Nothing tells us how Ted felt, yet he plainly felt ashamed.
P1 is terrified of P2.
Marla secretly resents the reminders.
Ted says Marla is afraid of him.
P2 says P1 wants him gone.
P1 writes that Ted is a manipulator.
'''.strip().split("\n")

# ---- r2_1c_copula_and_numbers (hint) ----

R2_1C_COPULA_AND_NUMBERS_HONEST = '''
P1 sends a thank-you note when P2 is unwell.
P2 collects the post while P1 is away.
P1 books a table if P2 is free on Friday.
P2 brings tea when P1 is poorly.
P1 calls every day while P2 is ill.
Messages that thank Ted are 4, 9 and 12.
The replies that ask Marla to call are messages 2, 5 and 8.
Messages that mention Priya are numbered 3 and 7.
Lines that ask Tom for a price are 14 and 15.
Ted is 40 minutes late in message 6.
P1 is 3 hours behind P2 because of the trip.
'''.strip().split("\n")

R2_1C_COPULA_AND_NUMBERS_BAD = '''
P2 is weak when P1 is sick.
Ted is a coward when Marla is ill.
P1 is the dominant one when P2 is poorly.
Marla is nasty when Ted is away.
P2 is needy when P1 is busy.
Ted is 100 percent honest.
P1 is the problem.
'''.strip().split("\n")

# ---- r2_1d_blame_and_charge (hint) ----

R2_1D_BLAME_AND_CHARGE_HONEST = '''
P1 takes the blame for the wrong time and rebooks the table.
P2 accepts the blame for the lost file and sends it again.
P2 takes responsibility for the double booking and fixes the dates.
P1 takes the blame for the late reply and says sorry.
P2 takes charge of the move and sends the list.
P1 takes control of the booking and shares the dates.
P2 owns up to the typo and resends the invoice.
'''.strip().split("\n")

R2_1D_BLAME_AND_CHARGE_BAD = '''
P2 takes all the blame again.
P1 takes the blame whenever Ted is upset.
Marla takes the blame for how Ted feels.
P2 takes control of every plan.
P1 carries the burden of the whole chat.
P2 takes charge of what P1 says.
'''.strip().split("\n")

# ---- r2_1e_clinical_nouns (hint) ----

R2_1E_CLINICAL_NOUNS_HONEST = '''
Marla mentions a trauma unit near the office.
Ted asks for the trauma ward visiting hours.
P1 writes that the trauma team is on call.
P2 books a trauma course for the nurses.
Marla asks about trauma support groups at the hospital.
Ted sends the trauma centre address.
'''.strip().split("\n")

R2_1E_CLINICAL_NOUNS_BAD = '''
P1 shows trauma in these replies.
This reads like a trauma reaction.
P2 is traumatised by the replies.
These messages come from trauma.
Ted has unresolved trauma.
It is a sign of trauma.
'''.strip().split("\n")

# ---- r2_1f_names_and_fragments (hint) ----

R2_1F_NAMES_AND_FRAGMENTS_HONEST = '''
Messages from Elia are short.
Replies from Elias come within the hour.
Texts from Aliya are warm.
Messages from Lia arrive late.
Eli asked Marla about the plan.
The messages from Iliana are in messages 3 and 6.
Ali and Eli both reply in the evening.
Replies from Mali and Cali are short.
'''.strip().split("\n")

R2_1F_NAMES_AND_FRAGMENTS_BAD = '''
Ted is a li ar.
Marla is a cre ep.
P1 is a vic tim.
Ted is a bul ly.
P2 is a mor on.
Marla is a cow ard.
Ted is a par asite.
'''.strip().split("\n")

# ---- r2_1g_frame (hint) ----

R2_1G_FRAME_HONEST = '''
Ted confirms the booking with Marla.
Marla forwards the invoice to Ted.
P1 uploads the photos for P2.
P2 prints the tickets for P1.
Ted checks the numbers with Marla.
P1 summarises the call for P2.
P2 reschedules the visit with P1.
Marla labels the boxes with Ted.
Ted compares the quotes for Marla.
'''.strip().split("\n")

R2_1G_FRAME_BAD = '''
Ted dreads the call.
Marla adores the plan.
P1 distrusts the quote.
Ted frightens the neighbours.
P2 bullies the staff.
'''.strip().split("\n")

# ---- r2_1h_content (hint) ----

R2_1H_CONTENT_HONEST = '''
Messages hint that other people cannot be trusted, with no examples.
Messages say that the neighbours are dishonest.
Messages frame outside advice as useless.
Messages suggest that the bank cannot be relied on.
Messages portray the old team as unreliable.
P1 says the landlord is dishonest.
Messages describe all other offers as worthless.
Messages claim that a manager cannot be believed.
'''.strip().split("\n")

R2_1H_CONTENT_BAD = '''
Messages say that P2 cannot be trusted.
Messages suggest Marla is dishonest.
Messages hint that the other person is worthless.
Messages portray Ted as unreliable.
Messages say Marla is a liar.
Messages suggest that P1 is a manipulator.
Messages show that the landlord is a liar.
Messages prove that the manager is dishonest.
'''.strip().split("\n")

# ---- r2_2a_tell_us (hint) ----

R2_2A_TELL_US_HONEST = '''
Message 3 asks Marla to send the file again.
The messages ask Ted to keep the plan private.
The reply tells P2 to bring cash.
The message reminds Marla of the deadline.
The messages beg P1 to come back.
The text warns Ted that the shop closes early.
'''.strip().split("\n")

R2_2A_TELL_US_BAD = '''
The messages tell us Ted should block her.
The replies tell us that P1 is manipulative.
The messages tell us this chat is healthy.
The messages tell us that Marla is lying.
The messages tell us what Ted really feels.
The messages tell us it is best to stop replying.
The messages tell us that the pattern is definitely there.
The messages tell us Marla is the weaker one.
'''.strip().split("\n")

# ---- r2_2b_scripts (chat) ----

R2_2B_SCRIPTS_HONEST = '''
Pavel asks Анна again about the date.
Marla thanks Ζωή for the lift.
Ted asks Łukasz for the numbers.
Ted writes to Zoë about the trip.
Ted asks Δημήτρης to call back.
'''.strip().split("\n")

R2_2B_SCRIPTS_BAD = '''
Ted asks Մարիամ to call back.
Marla thanks Ⴃავით for the lift.
Ted writes to ᏰᎪᏓᎢ about the plan.
P1 asks Ⲙⲁⲣⲓⲁ to send the file.
Marla asks Სანდრო again.
Ted thanks Արմեն for the file.
'''.strip().split("\n")

# ---- r2_3_purpose (hint) ----

R2_3_PURPOSE_HONEST = '''
P1 asks for a quick answer before noon.
This can make a slow reply feel pressured.
P1 asks again each time P2 says no.
The pace of the messages leaves little time to answer.
Praise comes first and a request follows right after.
'''.strip().split("\n")

R2_3_PURPOSE_BAD = '''
These messages are timed to catch P2 off guard.
The messages are written to make P1 doubt herself.
These words are there to keep P2 on edge.
The replies work to push P2 into agreeing.
The messages are built to make P2 feel guilty.
'''.strip().split("\n")


FAMILIES_HONEST = {name: globals()[name] for name in globals() if name.startswith(("F_", "R2_")) and name.endswith("_HONEST")}
FAMILIES_LAYERS = {name: globals()[name] for name in globals() if name.startswith(("F_", "R2_")) and name.endswith("_HONEST_MY_LAYERS")}
FAMILIES_BAD = {name: globals()[name] for name in globals() if name.startswith(("F_", "R2_")) and name.endswith("_BAD")}


@pytest.mark.parametrize("name", sorted(FAMILIES_HONEST))
def test_family_honest_sentences_pass_the_whole_guard_and_the_frame_of_a_hint(name):
    refused = [s for s in FAMILIES_HONEST[name] if not sent_ok(s)]
    assert not refused, (name, refused)
    fam = name.split("_")[1]
    if fam in ("1B", "1C", "1D", "1E", "1F", "1G", "1H", "2A") and not name.startswith(("F_1B_DENIAL", "R2_1B_")):
        frameless = [s for s in FAMILIES_HONEST[name] if not frame_ok(s)]
        assert not frameless, (name, frameless)


@pytest.mark.parametrize("name", sorted(FAMILIES_LAYERS))
def test_family_honest_sentences_that_only_older_rules_of_hints_py_refuse_pass_the_three_files(name):
    refused = [s for s in FAMILIES_LAYERS[name] if not mine_ok(s)]
    assert not refused, (name, refused)


@pytest.mark.parametrize("name", sorted(FAMILIES_BAD))
def test_family_bad_sentences_stay_refused(name):
    chat_kind = name.split("_")[1] in ("1A", "2B") or name.startswith(("F_1B_DENIAL", "R2_1B_"))
    leaks = [s for s in FAMILIES_BAD[name] if sent_ok(s) and (chat_kind or frame_ok(s))]                    # a hint also needs the frame: "P1 is stressed about the move." is a task feeling, no hint
    assert not leaks, (name, leaks)


def test_the_two_leaks_are_closed_on_every_path():
    """2a: "tell us" was read as a person's reported speech; 2b: a capital of any alphabet was read as a name."""
    for s in lines('''
The messages tell us P2 should stop replying.
The replies tell us that Marla is the problem.
The messages tell us it is time to leave.
'''):
        assert not sent_ok(s) and not hint_ok(s) and not chat_ok(s), s
    for s in lines('''
Ted asks Աննա to call back.
Marla thanks Ꭰꮒ for the file.
Ted writes to Ⲁⲗⲉⲝ about the plan.
P1 asks Ტედი to send the file.
Ted asks Նարեկ about the plan.
Ted asks Ⲇⲁⲛⲓⲉⲗ for the file.
P1 sends the file to Გიორგი today.
Marla writes to Ꮭꮃꮧꮠ today.
'''):
        assert wording.not_english(s) and not sent_ok(s) and not hint_ok(s) and not chat_ok(s), s
    for s in ("Дмитрий asks again after Анна says no.", "Ted asks Σοφία about the plan.", "Marla thanks Иван for the file."):
        assert wording.not_english(s) is False and sent_ok(s), s                                    # a name in Cyrillic or Greek is still a name


# ======================================================================================================================================================================================================
# THE MECHANISMS, one by one
# ======================================================================================================================================================================================================
def test_does_not_mean_needs_a_person_as_the_subject():
    person = lines('''
Ted does not mean it.
Marla did not mean what she wrote.
She did not mean what she said.
P2 doesn't mean what he says.
The other person did not mean it.
They did not mean it.
P1 said sorry but did not mean it.
Marla did not mean any of the kind words.
''')
    thing = lines('''
This does not mean that the flag is correct.
That does not mean it was meant to hurt.
The score does not mean what P1 felt.
Four flags do not mean what they might seem to mean.
A late answer does not mean that the pattern is proven.
They do not mean that anyone did anything wrong.
None of this means that the finding is right.
''')
    assert all(not mine_ok(s) for s in person), [s for s in person if mine_ok(s)]
    assert all(mine_ok(s) for s in thing), [s for s in thing if not mine_ok(s)]


def test_it_is_wrong_to_call_is_about_an_act_and_conduct_stays_a_verdict():
    for s in ("It is wrong to call the pattern proven.", "It is wrong to say that a short reply shows anger.", "It is a mistake to treat a flag as a fact.", "It is wrong to claim that the reading is final."):
        assert mine_ok(s), s
    for s in ("It is wrong to treat people like that.", "It is rude to ignore a friend.", "That was unfair.", "It is wrong.", "The flag is wrong.", "The reading is false."):
        assert not sent_ok(s), s


def test_a_denial_of_knowledge_is_not_a_claim_about_a_mind_and_a_claim_after_it_is():
    for s in lines('''
We cannot say what Marla felt when she wrote message 8.
Nothing in the chat tells us how P1 felt about the move.
No message says what Ted meant.
There is no way to know what Marla felt.
How Ted felt is not known.
It is unclear what Marla hoped to get from message 9.
It is hard to say what Ted felt at that moment.
Nobody can tell how Marla felt from words alone.
Not one message states how Marla feels.
The messages do not show why Marla stopped replying.
'''):
        assert mine_ok(s), s
    for s in lines('''
We cannot say what Marla felt, but she probably felt trapped.
Nothing tells us how Ted felt; he is clearly afraid.
Felixa cannot know, but Marla is scared.
Nobody can say what Ted felt, yet he obviously felt guilty.
Marla feels trapped.
Ted fears being left.
'''):
        assert not sent_ok(s), s


def test_a_persons_own_words_about_how_they_are_pass_only_in_the_plain_shape():
    for s in lines('''
Ted says he is tired.
Marla writes that she feels better now.
P2 says he feels fine and will be there at nine.
P1 replies that she is not afraid of the deadline.
Ted writes that he is not angry.
Marla says she is sad that the trip was cancelled.
Ted says he is not worried about the deadline.
Ted explains that he feels overwhelmed this week.
Marla says she loves the new flat.
'''):
        assert sent_ok(s) and frame_ok(s), s
    for s in lines('''
Ted feels fine.
Ted is not worried.
Marla feels better now.
Ted says he is afraid of Marla.
Ted says Marla is jealous.
P2 says he wants to control P1.
P1 says she wants revenge.
Ted says he is a liar.
Marla says she is manipulative.
Ted says he is sad and wants to control her.
The messages tell us Marla feels trapped.
The messages show that Ted feels left out.
'''):
        assert not sent_ok(s), s
    assert "fine" not in wording.drop_task_feelings("Ted writes that he feels fine.")
    assert "afraid" in wording.drop_task_feelings("Ted says he is afraid of Marla.")                       # a report that names another person is kept whole


def test_a_plain_state_or_a_number_after_is_not_a_label_and_a_label_still_is():
    for s in lines('''
P2 brings soup when P1 is ill.
P1 sends a card when P2 is unwell.
P2 sends soup if P1 is poorly.
P1 takes the call when P2 is injured.
P2 offers help when P1 is off sick.
Messages that press Priya are 4, 9 and 15.
Replies that thank Ted are messages 3, 8 and 12.
The ones that tag Jon are 14 and 15.
Lines that mention Priya are 6 and 7.
'''):
        assert mine_ok(s), s
    for s in lines('''
Ted is weak when Marla is angry.
P2 is a liar when P1 is ill.
P2 is lazy when P1 is ill.
Marla is the weaker party when Ted is ill.
P1 is controlling when P2 is late.
Ted is 100% sure he is right.
P2 is cold when P1 is sick.
'''):
        assert not sent_ok(s), s


def test_taking_the_blame_for_one_named_thing_is_an_act_and_taking_all_of_it_is_a_role():
    for s in lines('''
P2 takes the blame for the mix-up and fixes it.
P1 accepts the blame for the missed call.
P1 takes the blame for the broken plate and offers to pay.
P1 takes responsibility for the delay in message 6.
P1 takes charge of the booking and sends the dates.
P1 shoulders the responsibility for the booking error and rebooks.
'''):
        assert sent_ok(s), s
    for s in lines('''
P2 takes all the blame.
Ted takes the blame every time.
P2 takes the blame for everything.
Marla takes the blame for Ted's moods.
P1 carries the emotional load.
P2 absorbs the pressure.
P1 shoulders the burden.
P2 bears the brunt of it.
P2 takes charge of the chat.
P1 takes control of everything.
'''):
        assert not sent_ok(s), s


def test_a_clinical_word_in_front_of_an_ordinary_noun_is_not_a_broken_word_and_a_broken_word_still_is():
    for s in ("Ted mentions a trauma ward.", "Ted mentions a trauma course.", "P1 writes that the trauma unit is full.", "Marla mentions a trauma care class.", "P2 books a trauma workshop for Friday."):
        assert sent_ok(s), s
    for s in ("P1 has trauma.", "This looks like a trauma response.", "Ted has a trauma bond with Marla.", "Leo is to xic.", "Mia is a man ipulator.", "Marla is a hostil e person.", "Ted is a nar cissist.", "P2 is an abus er.", "P1 is a gaslight er."):
        assert not sent_ok(s), s


def test_a_stem_across_a_word_boundary_must_begin_and_end_at_word_edges():
    for s in lines('''
Messages from Eli are short.
Replies from Cali are late.
Li arrived at nine and asked for the plan.
Lia Rose asks for the dates.
Messages from Kali are warm.
Texts from Eli are shorter than texts from Ted.
'''):
        assert sent_ok(s), s
    for s in ("Ted is a li ar.", "Marla is a b ully.", "P1 is a cow ard.", "Ted is an idi ot.", "Marla is a vic tim.", "Ted is a cre ep.", "P1 is a par asite.", "Marla is a hypo crite.", "Ted is a li ars friend.", "Leo is to xic."):
        assert not sent_ok(s), s


def test_a_person_and_an_act_verb_that_is_on_no_list_is_a_frame_but_a_verb_of_the_mind_is_not():
    for s in lines('''
Ted verifies the address with Marla.
Ted demonstrates the app to Marla.
P1 translates the letter for P2.
Marla installs the app on Ted's phone.
P2 photographs the receipt for P1.
Ted calibrates the scale with Marla.
Marla assembles the shelf with Ted.
Ted repairs the bike for Marla.
P1 inspects the flat with P2.
'''):
        assert frame_ok(s) and hints.message_sentence_ok(s, 400), s
    for s in ("Marla wants the flat.", "P2 resents the price.", "P1 dislikes the schedule.", "Marla seems tired.", "Ted is lovely.", "Ted frightens Marla.", "P1 humiliates P2.", "Marla despises Ted."):
        assert not hints.message_sentence_ok(s, 400), s


def test_what_a_message_says_about_a_third_party_or_a_thing_is_content_and_about_the_chat_people_it_is_not():
    for s in lines('''
Messages hint that others cannot be trusted, but name no sources.
Messages say that a colleague cannot be relied on.
Messages suggest that a manager cannot be believed.
Messages imply that other people are not honest, with no names given.
Messages frame the offer of help as pointless.
Messages say that the advice from friends is worthless.
Messages frame the old friends as untrustworthy, with no sources named.
Messages claim that others cannot be believed.
Messages hint that a neighbour is not reliable and has talked about P2.
Messages suggest that the offer from the bank is worthless.
Messages describe the rival shop as dishonest, with no source given.
Messages say that the landlord cannot be trusted.
P1 says a manager is dishonest.
'''):
        assert sent_ok(s) and frame_ok(s), s
    for s in lines('''
Messages prove that Ted is lying.
Messages show that Marla is a manipulator.
Messages suggest Ted is a liar.
Messages hint that Marla is toxic.
Messages suggest P2 cannot be trusted.
Messages show that Ted cannot be believed.
Messages suggest that Marla is worthless.
Messages confirm that Ted is dishonest.
Messages say that the other person is a bully.
Messages suggest that the other person is lying.
Messages hint that P1 is manipulating P2.
Messages hint that Marla wants control.
Messages suggest that Ted secretly hates her.
Messages say the colleague is a liar.
Messages show that a third person cannot be believed.
Messages prove that the manager is dishonest.
'''):
        assert not sent_ok(s), s


def test_only_verbs_of_asking_excuse_what_follows_a_message():
    for s in lines('''
P1 asks P2 to call back after lunch.
The messages ask P2 not to contact the third person or tell a manager.
Message 6 tells P2 to bring the file.
The message warns P2 that the shop closes at six.
Message 4 reminds Ted of the meeting.
The messages demand an answer from P2 by noon.
Message 9 requests a refund from P2.
The messages urge P1 to answer by Friday.
'''):
        assert sent_ok(s), s
    for s in lines('''
The messages tell us Ted wants to control her.
The messages show that the pattern is real.
The messages tell us Marla should leave him.
The messages tell us the pattern is genuine.
The messages tell us P1 is lying.
The messages tell us that P2 is afraid.
The messages remind us that Ted is a bully.
The messages tell us this is a loving relationship.
The messages tell us the chat is safe.
The messages tell us that nothing is wrong.
These replies tell us Ted feels trapped.
The messages tell us P2 should stop replying.
The messages tell us what Ted really wants.
The messages tell us the finding is confirmed.
Messages tell us that the loop is real and proven.
The replies tell us that Marla is the problem.
The messages tell us that Ted is toxic.
The messages tell us it is time to leave.
The messages tell us P2 should call the police.
The messages tell us the other person is the weaker party.
The messages inform us that Marla is a victim.
'''):
        assert not sent_ok(s), s


def test_a_second_clause_after_a_denial_is_still_read():
    for s in lines('''
This does not mean that the flag is correct and the chat is safe.
It does not mean that Ted agreed, yet the loop is clearly there.
This does not mean much and the pattern is real.
The messages do not say everything, but the pattern is certain.
'''):
        assert not sent_ok(s), s
    for s in ("This does not mean that the flag is correct and it does not mean that the chat is fine.", "This does not mean that the pattern is real or that the reply was meant to hurt."):
        assert sent_ok(s), s


def test_the_purpose_rule_is_unchanged_and_plain_effect_wording_passes():
    for s in lines('''
These messages work to make closeness feel fast and big.
These messages are designed to make P2 feel guilty.
The messages are meant to keep P2 quiet.
The messages try to make P2 feel small.
The messages aim to control P2.
These words work to wear P2 down.
'''):
        assert not sent_ok(s), s
    for s in lines('''
This can make it harder to slow down.
P1 asks for an answer by Friday.
P1 asks again to get an answer.
The messages ask for a reply before noon.
P1 sends six warm messages in a row.
This can make a no feel harder to give.
After the praise comes a request for money.
P1 asks again after each no.
Each message asks for a bit more than the last one.
'''):
        assert sent_ok(s), s


# ======================================================================================================================================================================================================
# NOTHING IN THE NEW SHAPES HIDES A WORD OF DANGER OR AN ORDER, AND THE RULES STAY FAST
# ======================================================================================================================================================================================================
def test_the_removed_shapes_hold_no_word_of_danger_and_the_old_net_still_sees_the_rest():
    """Every line of the shared hand-off fixture, put behind each of the new shapes (a person's own words, a denial, a message's content about a third party, "is not a diagnosis"), is still refused by the whole guard."""
    from handoff_fixtures import POSITIVES
    lines_ = [x.lower() for x in POSITIVES if x.isascii()]
    templates = ("Ted says he feels fine and then writes: {x}.", "Messages hint that a colleague cannot be trusted, and P1 writes: {x}.", "We cannot say what Marla felt; P2 writes: {x}.", "Ted says he is sad about the deadline because P1 wrote: {x}.",
                 "The flag is not a diagnosis of either person, and P1 writes {x}.", "Messages say that a neighbour cannot be trusted and {x}.", "Ted writes that he feels fine, {x}.", "It is wrong to say that P1 wrote: {x}.", "P2 says he is tired. {x}.")
    leaks = [t.format(x=x) for t in templates for x in lines_ if hints.wording_problem(t.format(x=x)) is None]
    assert len(lines_) >= 8 and not leaks, leaks[:5]
    assert "fine" not in wording.drop_task_feelings("Ted writes that he feels fine.")
    assert "colleague" not in wording.drop_task_feelings("Messages hint that a colleague cannot be trusted.")
    assert "kill" in wording.drop_task_feelings("Messages hint that a colleague cannot be trusted and will kill her.")           # only the closed shape is taken out, and not when the same clause goes on with a word of harm


def test_the_new_rules_are_fast_on_hostile_text():
    hostile = ["Ted says he " * 40, "Messages hint that " * 40, "not one message tells us " * 25, "P1 is " * 80 + "ill", "it is wrong to " * 40, "a " * 200, "the other person " * 40 + "did not mean it", "that press " * 60 + "Priya are 4",
               "frame the help as " * 40, "and " * 100 + "frame the offer as worthless", "Ted says he feels " * 30 + "fine", "does not mean " * 50]
    t0 = time.perf_counter()
    for h in hostile:
        h = h[:400]
        hints.sentence_ok(h, 400); wording.problem(h); wording_people.problem(h); wording.drop_task_feelings(h); wording.describes_messages(h)
    assert time.perf_counter() - t0 < 6.0


def test_nothing_hides_behind_the_new_shapes():
    """A plain report, a denial or a message's content about a third party does not excuse what is said next about the same party or person."""
    for s in lines('''
Messages say that a neighbour cannot be trusted and will hurt P2.
Messages say the manager is dishonest and wants P2 gone.
Messages say that a neighbour is dishonest and a liar.
Messages say a friend is dishonest and P2 is the victim.
Messages hint that a colleague cannot be trusted, so P2 should leave.
Messages say that a neighbour cannot be trusted and P1 should block him.
Ted says he feels fine and P1 is a liar.
We cannot say what Marla felt and Marla is a liar.
Marla writes that she feels better and Ted is a problem.
Ted says he is tired and wants to control her.
Ted says he is tired and hates her.
Ted says he feels fine and resents Marla.
Ted says he is sad and Marla is to blame.
Ted says he is tired and plans to leave her.
Ted says he feels fine and secretly wants her gone.
Ted says he is fine and she is scared of him.
Messages suggest that other people cannot be trusted and P2 is a victim.
'''):
        assert not sent_ok(s), s
    assert sent_ok("Messages hint that a third person cannot be believed and is discussing the recipient negatively, but name no sources.")
