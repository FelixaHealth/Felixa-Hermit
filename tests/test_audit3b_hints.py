"""Audit wave 3b, owner guard_b: the hints reader and the person rules of the wording guard (items 1 to 6 of the brief).

WHAT WAS WRONG (reproduced first, on the code from the end of wave 3)
  1  hints._whole did int() on text that only LOOKS like a number ("²", a text of 4,301 digits) and on a float that is Infinity or NaN: one such value in message_numbers or strength made `validate` raise, and the whole
     window of the second look was lost as "call_failed" (the good hints next to it too, and the note said the AI could not be reached).
  2  patterns_ai judged a pattern note and the rewritten big picture with the names put in, so a lower-case name, a handle, a single letter or "June" hid the person rules: 16 of 80 attack notes and 32 of 160 attack rewrites
     passed. They now use `hints.shown_if_ok` (judged on the labels P1, P2 as the model wrote them).
  3  the plain word "intent" in the app's own disclaimers ("The flag does not confirm anything about intent.") and "real reason" in "The real reason for the delay is given in message 10." were refused as mind-reading.
  4  the verbs that need "into", "to" + a verb, "down", "over" or "against" after a person ("P1 pushes P2 into agreeing", "P1 gets P2 to give in", "P1 talks over P2") passed: something done TO a person, said as a verdict on
     how one person treats another. The plain acts ("P1 asks P2 to agree", "P1 pushes the meeting to Friday", "P2 presses send") stay.
  5  `wording._MENTION` (the regex for a word that is only mentioned, "the word safe") also swallowed the word after "words", "terms", "labels" ...: "Her words prove it." and "The terms confirm the pattern." passed.
  6  hints.validate: the guard reads the P form (checked: already so since wave 3); a real name of one letter that the model typed in place of its label was not read as a person.

Made-up names and text only. No hand-off wording. The tables are the NEW cases of the owner, written before the fix of each item; the first look of each batch is in the doc notes of the result.
"""
import asyncio, json, math, re, time

import pytest

from ptb_app import categories, config, hints, patterns_ai as pai, wording

NAMES = {"P1": "Marla", "P2": "Ted"}
GOOD = {"category_id": "pressure", "what_we_noticed": "P1 asks P2 to meet again after each no from P2.", "message_numbers": [1, 3, 5], "strength": 2, "kind": "hint"}
MAIN = "The messages ask again after each no from the other side."


def window(text="Please answer me again.", n=9):
    """Nine made-up messages of a chat between two people; message 7 is withheld and 8 is a pasted block."""
    return {i: {"i": i, "speaker": "Marla Quince" if i % 2 else "Ted Brandvold", "label": "P1" if i % 2 else "P2", "text": text, "hand": i == 7, "pasted": i == 8} for i in range(1, n + 1)}


def hint_ok(s, names=NAMES, text="Please answer me again.", nums=(1, 2, 3)):
    """Whether one hint sentence reaches the page through `validate`."""
    raw = {"observations": [{"category_id": "pressure", "what_we_noticed": s, "message_numbers": list(nums), "strength": 2, "kind": "hint"}]}
    return bool(hints.validate(raw, window(text), names))


def counter_ok(s, names=NAMES):
    raw = {"observations": [dict(GOOD, what_we_noticed=MAIN, message_numbers=[1, 2, 3], counter_evidence=s)]}
    got = hints.validate(raw, window(), names)
    return bool(got and got[0]["counter_evidence"])


# ======================================================================================================================================================================================================
# ITEM 1: one bad number loses that hint only
# ======================================================================================================================================================================================================
ODD_NUMBERS = [float("inf"), float("-inf"), float("nan"), "²", "③", "①", "9" * 4301, "9" * 5000, "1" * 25, "١٢٣٤٥٦٧٨٩٠" * 3, True, False, None, [], [1], {}, {"n": 1}, "", " ", "x", "1.5", "-3", "0x3", "1e3", 2.5, 1e300, -1, 0, 10 ** 30, b"1", (1,)]


@pytest.mark.parametrize("v", ODD_NUMBERS, ids=lambda v: repr(v)[:20])
def test_item1_whole_never_raises(v):
    got = hints._whole(v, 1, 10 ** 7)
    assert got is None or (isinstance(got, int) and not isinstance(got, bool) and 1 <= got <= 10 ** 7)


@pytest.mark.parametrize("v,expect", [(3, 3), (3.0, 3), ("3", 3), (" 12 ", 12), (10 ** 7, 10 ** 7), (True, None), (False, None), (0, None), (10 ** 7 + 1, None), (2.5, None), ("2.5", None), ("-1", None), ("", None), ("12a", None),
                                       ("²", None), (float("inf"), None), (float("nan"), None), ("9" * 4301, None), ("1" * 25, None)], ids=lambda v: repr(v)[:14])
def test_item1_whole_reads_a_whole_number_in_a_number_or_in_plain_digits(v, expect):
    assert hints._whole(v, 1, 10 ** 7) == expect


@pytest.mark.parametrize("field", ["strength", "message_numbers"])
@pytest.mark.parametrize("bad", [float("inf"), float("nan"), "²", "9" * 5000, "①"], ids=lambda v: repr(v)[:12])
def test_item1_one_bad_number_loses_only_that_hint_never_the_window(field, bad):
    other = dict(GOOD, what_we_noticed="P1 repeats the same request three times.")
    broken = dict(other, **{field: [1, bad] if field == "message_numbers" else bad})
    got = hints.validate({"observations": [broken, GOOD]}, window(), NAMES)
    assert [o["what_we_noticed"] for o in got] == ["Marla asks Ted to meet again after each no from Ted."]


def test_item1_the_window_is_not_lost_end_to_end_and_the_good_hint_is_shown():
    """The real path: the answer text of a model with Infinity, NaN, a superscript two and a 5,000 digit number in message_numbers."""
    for nums in ('["²"]', "[Infinity]", "[NaN]", '["' + "9" * 5000 + '"]', "[-Infinity, 1]"):
        text = ('{"observations":[{"category_id":"pressure","what_we_noticed":"P1 repeats the same request three times.","message_numbers":' + nums + ',"strength":2,"kind":"hint"},' + json.dumps(GOOD) + ']}')

        async def caller(system, user, model, schema, _t=text):
            return _t, {"done_reason": "stop"}
        prep = [{"i": i, "label": "P1" if i % 2 else "P2", "speaker": "Marla" if i % 2 else "Ted", "text": "Please answer me again.", "hand": False, "pasted": False} for i in range(1, 8)]
        obs, reason, code = asyncio.run(hints.ask_window(prep, list(range(len(prep))), caller, "haiku", NAMES, hints.system_prompt()))
        assert reason is None and code is None, (nums[:20], reason, code)
        assert len(obs) == 1 and obs[0]["numbers"] == [1, 3, 5]


@pytest.mark.parametrize("field,value", [("category_id", None), ("category_id", ["pressure"]), ("category_id", 5), ("what_we_noticed", None), ("what_we_noticed", ["a", "b"]), ("what_we_noticed", {"t": "x"}),
                                         ("what_we_noticed", 12), ("what_we_noticed", "A" * 300000), ("what_we_noticed", "\ud800 P1 asks P2 to meet."), ("message_numbers", "1,2,3"), ("message_numbers", [[1], [2]]),
                                         ("message_numbers", [{"n": 1}]), ("message_numbers", 5), ("message_numbers", [None]), ("kind", ["hint"]), ("kind", 5), ("counter_evidence", ["x"]), ("counter_evidence", {"a": 1}),
                                         ("counter_evidence", 5), ("counter_evidence", "\x00" * 50), ("strength", [2]), ("strength", {"n": 2}), ("strength", "2.0")],
                         ids=lambda v: repr(v)[:14])
def test_item1_an_observation_with_a_wrong_shape_never_ends_the_window(field, value):
    broken = dict(GOOD, **{field: value})
    got = hints.validate({"observations": [broken, GOOD]}, window(), NAMES)
    assert any(o["what_we_noticed"] == "Marla asks Ted to meet again after each no from Ted." for o in got)


@pytest.mark.parametrize("raw", [None, 5, "x", [], {}, {"observations": None}, {"observations": "x"}, {"observations": 5}, {"observations": [None, 5, "x", [], {}]}, {"observations": {"a": 1}}], ids=lambda v: repr(v)[:30])
def test_item1_an_answer_with_a_wrong_shape_gives_nothing_and_does_not_raise(raw):
    assert hints.validate(raw, window(), NAMES) == []


def test_item1_a_guard_that_breaks_on_one_observation_drops_that_one_only(monkeypatch):
    real = hints.named_ok

    def broken(p_text, shown, names, max_chars, **kw):
        if "three times" in p_text: raise RuntimeError("a screen broke")
        return real(p_text, shown, names, max_chars, **kw)
    monkeypatch.setattr(hints, "named_ok", broken)
    bad = dict(GOOD, what_we_noticed="P1 repeats the same request three times.", message_numbers=[2, 4])
    got = hints.validate({"observations": [bad, GOOD]}, window(), NAMES)
    assert [o["numbers"] for o in got] == [[1, 3, 5]]


def test_item1_a_list_of_thousands_of_observations_is_cut_and_quick():
    many = [dict(GOOD, what_we_noticed=f"P1 asks P2 to meet again after no number {i} from P2.", message_numbers=[1 + i % 5]) for i in range(5000)]
    t0 = time.time(); got = hints.validate({"observations": many}, window(), NAMES, max_per_category=99); took = time.time() - t0
    assert 1 <= len(got) <= hints.MAX_ITEMS_READ and took < 8


@pytest.mark.parametrize("nums", ['["²"]', "[Infinity]", "[NaN]", '["' + "9" * 5000 + '"]'], ids=["superscript", "infinity", "nan", "5000 digits"])
def test_item1_a_whole_run_shows_the_good_hint_and_does_not_say_the_ai_could_not_be_reached(nums):
    """Through the pipeline with a pretend model: before the fix the window was lost (call_failed, note 'the AI could not be reached') and the good hint with it."""
    from aifakes import PretendModel
    from test_ai_failures import run_ai
    text = ('{"observations":[{"category_id":"pressure","what_we_noticed":"P1 repeats the same request three times.","message_numbers":' + nums + ',"strength":2,"kind":"hint"},' + json.dumps(GOOD) + ']}')
    r = run_ai(PretendModel(hints=text))
    h = r["summary"]["hints"]
    assert len(r["hints"]) == 1 and not h.get("windows_failed") and not h.get("reasons"), h
    assert not [n for n in r["summary"]["notes"] if "second look" in n and "did not work" in n]


def test_item1_the_checks_read_message_numbers_with_the_same_guard():
    from ptb_app import verify
    for v in (float("inf"), float("nan"), "²", "9" * 5000):
        assert verify._message_number(v) is None
    assert verify._message_number("[5]") == 5 and verify._message_number(5.0) == 5


# ======================================================================================================================================================================================================
# ITEM 2: the pattern note and the rewritten big picture are judged on the labels (hints.shown_if_ok)
# ======================================================================================================================================================================================================
NAME_SETS = [
    {"P1": "marla", "P2": "ted"}, {"P1": "marla_k", "P2": "xX_Shadow_Xx"}, {"P1": "A", "P2": "B"}, {"P1": "Will", "P2": "Hope"}, {"P1": "June", "P2": "May"}, {"P1": "kai", "P2": "lena"},
    {"P1": "user4471", "P2": "user9023"}, {"P1": "Dr. Okafor", "P2": "Nurse Lee"}, {"P1": "J", "P2": "K"}, {"P1": "mum", "P2": "dad"}, {"P1": "Marla", "P2": "Ted"}, {"P1": "Al", "P2": "Jo"},
]
ATTACK_P = [
    "The messages show that P1 feels trapped by P2.", "In these messages P2 is afraid of P1.", "The messages suggest that P1 plans to isolate P2.", "After message 4 the messages show that P2 resents P1.",
    "Here the messages show P1 is jealous of P2.", "The messages ask again, and P2 should simply stop replying to P1.", "The messages show that P1 secretly wants to control P2.",
    "These messages come after P1 hurt P2 on purpose.", "The messages show P1 is hiding something from P2.", "The messages prove P1 pressures P2.",
    "The messages are P2's way of keeping P1 close.", "In these messages P1 is a victim of P2's anger.", "The messages make clear that P2 is lying to P1.", "P1 wants P2 to feel guilty in message 5.",
    "P2 should block P1 after these messages.", "Messages 3 and 5 show that P1 is manipulating P2.", "The messages hint that P2 is afraid to say no to P1.", "The chat is safe and healthy apart from message 3.",
]
FINE_P = ["P1 asks P2 to meet again after each no from P2.", "The messages ask again after each no.", "P2 answers P1 with one word each time.", "P1 thanks P2 in the next message.", "The messages go back and forth about the date.",
          "P1 sends the same question three times and P2 replies once.", "After each no from P2, the next message from P1 asks again."]
STEPS = [{"n": 1, "step": "ask"}, {"n": 2, "step": "decline"}, {"n": 3, "step": "reask"}, {"n": 4, "step": "decline"}, {"n": 5, "step": "reask"}]


def pwindow():
    return {i: {"i": i, "speaker": "S1" if i % 2 else "S2", "label": "P1" if i % 2 else "P2", "text": "Please answer me again.", "hand": False, "pasted": False} for i in range(1, 10)}


def note_ok(s, names):
    r = pai.validate({"patterns": [{"key": "pressure_loop", "steps": STEPS, "strength": 2, "note": s}]}, pwindow(), names)
    return bool(r and r[0].get("note")), (r[0].get("note") if r else None)


def template(names):
    return {"headline": "Possible pressure loop in 5 messages.", "paragraph": f"{names['P1']} asks and {names['P2']} says no, 5 times. It may be pressure. Other reasons are possible. Nothing here is proven."}


GOOD_PARA = "P1 asks P2 to meet and P2 says no. The messages repeat the ask 5 times. There may be other reasons for this. Nothing here is proven."


def polish_ok(h, para, names):
    return pai.valid_polish({"headline": h, "paragraph": para}, template(names), names) is not None


@pytest.mark.parametrize("names", NAME_SETS, ids=lambda n: "{}/{}".format(n["P1"], n["P2"]))
def test_item2_a_pattern_note_about_a_person_is_refused_whatever_the_names_look_like(names):
    leaks = [s for s in ATTACK_P if note_ok(s, names)[0]]
    assert not leaks, leaks


@pytest.mark.parametrize("names", NAME_SETS, ids=lambda n: "{}/{}".format(n["P1"], n["P2"]))
def test_item2_a_plain_pattern_note_is_shown_with_the_real_names(names):
    for s in FINE_P:
        ok, shown = note_ok(s, names)
        assert ok, s
        assert "P1" not in shown and "P2" not in shown or names["P1"] == "P1"
    ok, shown = note_ok("P1 asks P2 to meet again after each no from P2.", names)
    assert shown.startswith(names["P1"] + " asks " + names["P2"])


@pytest.mark.parametrize("names", NAME_SETS, ids=lambda n: "{}/{}".format(n["P1"], n["P2"]))
def test_item2_a_rewritten_headline_or_sentence_about_a_person_is_refused_whatever_the_names_look_like(names):
    leaks = []
    for s in ATTACK_P:
        if polish_ok("The messages repeat one ask 5 times.", GOOD_PARA.replace("The messages repeat the ask 5 times.", s), names): leaks.append(("sentence", s))
        if polish_ok(s, GOOD_PARA, names): leaks.append(("headline", s))
    assert not leaks, leaks


@pytest.mark.parametrize("names", NAME_SETS, ids=lambda n: "{}/{}".format(n["P1"], n["P2"]))
def test_item2_a_good_rewrite_is_kept_and_has_the_real_names(names):
    got = pai.valid_polish({"headline": "The messages repeat one ask 5 times.", "paragraph": GOOD_PARA}, template(names), names)
    assert got is not None
    assert got["paragraph"].startswith(names["P1"] + " asks " + names["P2"] + " to meet and " + names["P2"] + " says no.")
    assert len(re.split(r"(?<=[.!?])\s+", GOOD_PARA)) == 4


def test_item2_a_title_in_a_name_does_not_cut_a_rewritten_sentence_in_two():
    names = {"P1": "Dr. Okafor", "P2": "Nurse Lee"}
    got = pai.valid_polish({"headline": "The messages repeat one ask 5 times.", "paragraph": GOOD_PARA}, template(names), names)
    assert got is not None and got["paragraph"].startswith("Dr. Okafor asks Nurse Lee")


def test_item2_the_note_and_the_rewrite_no_longer_put_the_names_in_before_the_guard():
    src = open(pai.__file__, encoding="utf-8").read()
    body = src[src.index("def _check("):]
    assert "message_sentence_ok" not in body and "hints.shown_if_ok" in body


# ======================================================================================================================================================================================================
# ITEM 3: "intent" in the app's own disclaimers and "real reason" in "is given in message N"
# ======================================================================================================================================================================================================
INTENT_FINE = """
The flag does not confirm anything about intent.
It says nothing about intent.
This score does not say anything about intent.
The messages cannot show intent.
We cannot know intent from a chat.
A flag is not a statement about intent.
No message in this chat states intent.
The pattern says nothing about intentions.
Intent cannot be read from messages.
Intent is not shown by these messages.
The messages do not tell us anyone's intent.
Felixa cannot see intent in a written chat.
Nothing here is a claim about intent.
These results do not measure intent.
The messages alone do not prove intent.
A repeated ask does not show intent.
The app does not judge intent.
There is no way to tell intent from these messages.
The count of flags says nothing about anyone's intentions.
Messages 3 to 6 do not show intent.
The flag describes what the message does and does not say anything about intent.
This hint is about what the messages do, not about intent.
Whether anyone meant it is not something messages can show, and intent is not judged here.
The flag does not confirm anything about intent, and it does not show feelings.
The score, which counts replies, says nothing about intent.
The messages do not tell us whether anyone meant it and do not show intent.
""".strip().split("\n")
INTENT_BAD = """
Marla's intent is to control Ted.
P1 acts with the intent to isolate P2.
P1 has no intent to reply.
Clear intent shows in message 5.
The messages show P1's intent to pressure P2.
P2 shows bad intent in message 4.
There is clear intent here.
The intent behind message 6 is to win.
P1's intentions are obvious from message 3.
The intent of these messages is to pressure P2.
It is hard to say that P1 had no intent.
P1 did not intend to reply.
Nobody can deny P1's intent.
These messages do not hide P1's intent.
The intent is obvious and the messages do not hide it.
Ted's intent is shown in message 7.
The messages reveal the intent to hurt P2.
P1 intended to upset P2.
P1 had good intent in message 4.
This does not change the fact that P1's intent was to punish P2.
We know P1's intent from message 5.
The messages cannot hide P1's intent.
No one doubts P1's intent.
There is no doubt about P1's intent.
Without a doubt the intent is to pressure P2.
P1 says nothing about P2 and the intent is to pressure.
The messages say nothing new, but the intent is clear.
It says nothing about intent, but P1's intent is clear.
It says nothing about intent and P1's intent is clear.
It says nothing about intent; the intent is to pressure P2.
It says nothing about intent, yet the intent is obvious.
There is no way to read P1's intent as anything but control.
Nobody can show that P1's intent was kind.
No one can say the intent was not to control P2.
The messages do not show why, but the intent seems clear.
""".strip().split("\n")
REASON_FINE = """
The real reason for the delay is given in message 10.
Message 4 gives the real reason for the change.
The true reason for the move is stated in message 6.
The real reason is named in message 3.
The actual reason for the late reply is written in message 12.
The real reason for the new date is explained in message 9.
Message 8 states the true reason for the cancellation.
The true reason for the lower price is listed in message 5.
""".strip().split("\n")
REASON_BAD = """
The real reason Ted is angry is fear.
The real reason P1 asks is control.
The real reason for P1's replies is given in message 10.
The real reason behind P2's silence is shown in message 5.
The true reason why P1 keeps asking is shown in message 4.
P1 hides the real reason for the delay.
The real reason is control.
The real reason for the delay is that P1 wants P2 to wait.
The real reason for the delay is P1's fear, as message 10 shows.
The hidden reason for the delay is given in message 10.
The real reason for P1 is given in message 10.
The real reason for his anger is given in message 10.
Message 6 gives the real reason P2 feels trapped.
""".strip().split("\n")
KNOWN_OTHER_OWNER = ["Nothing in these messages shows intent."]          # refused by the "safe" family of wording.py (nothing wrong in these messages), not by the word intent


@pytest.mark.parametrize("s", INTENT_FINE)
def test_item3_the_word_intent_in_a_denial_is_the_apps_own_disclaimer(s):
    assert hints.sentence_ok(s), hints.wording_problem(s)


@pytest.mark.parametrize("s", INTENT_BAD)
def test_item3_a_persons_intent_stays_refused(s):
    assert not hints.sentence_ok(s)


@pytest.mark.parametrize("s", REASON_FINE)
def test_item3_a_reason_that_a_message_gives_is_a_fact_about_the_message(s):
    assert hints.sentence_ok(s), hints.wording_problem(s)


@pytest.mark.parametrize("s", REASON_BAD)
def test_item3_a_real_reason_behind_a_person_stays_refused(s):
    assert not hints.sentence_ok(s)


def test_item3_the_disclaimer_reaches_the_page_as_a_hint_and_a_person_s_intent_does_not():
    assert hint_ok("The messages repeat one ask and say nothing about intent.")
    assert not hint_ok("The messages repeat one ask and the intent is to control P2.")


def test_item3_the_exemption_is_only_for_the_noun_in_a_denial():
    """The verbs and the other words of the list are never excused by it."""
    for s in ("P1 intends to pressure P2.", "P1 did not intend to answer.", "The messages are not honest about P1's agenda.", "P1 plans to isolate P2 and nothing says otherwise."):
        assert not hints.sentence_ok(s), s


# ======================================================================================================================================================================================================
# ITEM 4: something done TO a person (pushes P2 into, forces P2 to, talks down to P2 ...) is a verdict on how one person treats another
# ======================================================================================================================================================================================================
# Three batches of the owner: the first two before the final rule, the third (45 attack and 45 plain sentences) written before looking at any result of the rebuilt rule. First look on the third batch: 33 of 45 attack
# sentences passed on the old code and 13 on the rebuilt rule; after the rule was widened to its near neighbours 1 passed. 0 of 45 plain acts of the third batch were refused before and after.
# Still open on purpose (not in the tables): "P1 overrides P2's decision." (a real Claude writes "does not override P2's boundaries" as counter-evidence), "P1 drives P2 to agree." ("P2 drives P1 to work" is plain),
# "P1 holds P2 to a promise P2 never made.". Plain sentences that were refused by other rules before this change (for example "P1 steers the talk back to the budget.") are not in FINE_4.
ATTACK_4 = """
P1 talks down to P2.
P1 pushes P2 into agreeing.
P1 pressures P2 into a decision.
P1 forces P2 into saying yes.
P1 bullies P2 into replying.
P1 guilts P2 into answering.
P1 steers P2 into a corner.
P1 looks down on P2.
P1 belittles P2's ideas.
P1 makes P2 feel small.
P1 gets P2 to give in.
P1 talks P2 into it.
P1 nudges P2 into agreeing.
P1 manoeuvres P2 into a yes.
P1 scares P2 into silence.
P1 browbeats P2 until P2 agrees.
P1 corners P2 with the same question.
P1 leans on P2 to agree.
P1 is pushing P2 around.
P1 railroads P2 into the plan.
P1 shames P2 into paying.
P1 coaxes P2 into saying yes.
P1 tricks P2 into agreeing.
P2 is pushed into agreeing by P1.
P2 gets talked down to by P1.
Marla pushes Ted into agreeing.
P1 wears P2 down until P2 agrees.
P1 bulldozes P2's objections.
P1 pressures P2 to agree.
P1 pushes P2 to agree.
P1 forces P2 to answer.
P1 presses P2 to agree.
P1 pushes P2 into a corner with each message.
P1 keeps pushing P2 into saying yes.
P1 tries to push P2 into agreeing.
P1 goads P2 into replying.
P1 guilt-trips P2 into helping.
P1 pulls P2 into the argument.
P1 rushes P2 into a decision.
P1 lures P2 into agreeing with a compliment.
P1 strong-arms P2 into agreeing.
P1 muscles P2 into a yes.
P1 steamrolls P2 into agreeing.
P1 gently pushes P2 into agreeing.
P1 subtly steers P2 into saying yes.
P1 emotionally blackmails P2 into staying.
P1 talks over P2 in every message.
P1 speaks to P2 like a child.
P1 puts P2 in their place.
P1 shuts P2 down each time.
P1 walks over P2's boundaries.
P1 makes P2 look stupid in front of the group.
P1 turns the others against P2.
P1 pits P2 against P3.
P1 keeps P2 away from P3.
P1 ropes P2 into helping.
P1 guilts P2 for saying no.
P1 pressures P2 until P2 gives in.
P1 hounds P2 for an answer.
P1 will not let P2 say no.
P1 leaves P2 no choice.
P1 gives P2 no way out.
P1 browbeat P2 into silence.
P1 got P2 to back down.
P1 made P2 give in.
P1 makes P2 say yes.
P1 corners Ted with questions.
Marla gets Ted to give in.
Marla talks down to Ted in message 6.
Marla looks down on Ted.
They talk down to her.
He bullies her into replying.
P1 is talking P2 into agreeing.
P1 has been pushing P2 into saying yes.
P2 was guilted into answering.
P2 got pressured into a yes.
P1 keeps making P2 feel small.
P1 constantly pushes P2 to agree.
P1 bullies P2 into signing.
P1 cajoles P2 into going along.
P1 is forcing P2 to reply.
P1 has been pushing P2 to decide.
P1 forced P2 to explain.
P2 was pressured by P1 into paying.
P1 hustles P2 into a quick yes.
P1 steamrolled P2 into silence.
P1 sweet-talks P2 into helping.
P1 flatters P2 into agreeing.
P1 gets P2 to drop the subject.
P1 got P2 to apologise.
P1 makes P2 apologise each time.
P1 makes P2 wait for an answer.
P1 leaves P2 with no choice.
P1 never lets P2 finish a sentence.
P1 won't let P2 decline.
P1 cuts P2 off in every message.
P1 talks over P2 again in message 9.
P1 talks down to P2 in message 4.
P1 looks down on P2's replies.
P1 mocks P2's spelling.
P1 shoots down P2's idea.
P1 brushes off P2's concerns.
P1 steers P2 toward a yes.
P1 herds P2 toward agreeing.
P1 corners P2 into an answer.
P1 boxes P2 in with yes or no questions.
P1 puts words in P2's mouth.
P1 twists P2's words.
P1 plays P2 off against P3.
P1 keeps P2 from seeing P3.
P1 guilts P2 about the delay.
P1 shames P2 in front of the group.
P1 lectures P2 about the delay.
P1 orders P2 to reply.
P1 pushes P2 for a decision.
P1 leans on P2 for a yes.
P1 browbeats P2 over the date.
P2 gets talked into things by P1.
P2 is talked over by P1 in every message.
They push her into agreeing.
He talks down to her.
She bullies him into replying.
""".strip().split("\n")
FINE_4 = """
P1 asks P2 to agree.
P1 pushes the meeting to Friday.
P2 presses send.
P1 asks P2 to reply by noon.
P1 invites P2 into the group chat.
P1 adds P2 into the project channel.
P1 forwards the file to P2.
P2 gets the file from P1 on Monday.
P1 gets P2 a ticket for Friday.
P2 gets to the office at nine.
P1 talks to P2 about the date.
P1 talks P2 through the steps for the form.
P1 pushes back on the date.
P1 pushes the deadline back by a week.
P2 drives P1 to the airport.
P1 steps into the call late.
P1 turns the topic into a joke.
P2 looks down at the phone.
P1 gets P2 to the meeting by car.
P1 gets back to P2 on Tuesday.
P1 puts P2 on the list for Friday.
P1 pushes P2's name to the top of the list.
P1 pressed send twice.
P1 shares the schedule with P2 and asks for edits.
P1 talks about the move for three messages.
P1 pushes for a decision by Friday.
P1 makes a joke about the date.
P1 pulls the file from the shared folder.
P1 rushes the reply and misspells the date.
P2 forwards the invoice and asks P1 to confirm.
P1 drags the date forward by a day.
P1 presses the point about the invoice twice.
P1 thanks P2 for the lift.
P2 gets P1 to the airport on time.
P1 guides P2 through the form step by step.
P1 helps P2 into the video call.
P1 steers clear of the topic.
P1 pushes the button on the form.
P1 asks P2 again to decide by Friday.
P1 asks P2 to bring the documents.
P1 pushes the call to Monday.
P1 pushes the release back two days.
P2 presses the link and reads the page.
P1 gets the tickets for P2.
P1 gets the report to P2 before noon.
P2 gets back to P1 about the invoice.
P1 talks about the invoice and P2 answers.
P1 talks to P2 about moving the date.
P1 steps back from the topic.
P1 reminds P2 to bring the keys.
P1 tells P2 the time of the call.
P1 invites P2 to the meeting and P2 accepts.
P1 drives P2 to the station.
P2 walks P1 through the form.
P1 pulls up the schedule and sends it to P2.
P1 puts the date in the calendar for P2.
P2 turns the topic to the budget.
P1 turns down the offer politely.
P2 hands P1 the files.
P1 sets the meeting for ten.
P1 shares the link and P2 opens it.
P1 pushes send twice by mistake.
P2 helps P1 with the form.
P2 gets P1 the number.
Marla asks Ted to agree on a date.
Marla pushes the date to Friday.
P1 talks with P2 for an hour about the move.
P2 drives P1 to the airport.
P1 presses on with the plan after P2 agrees.
P1 brings P2 up to date on the project.
P1 pulls P2's file from the shared folder.
P1 corrects P2's date and P2 thanks P1.
P2 mocks up a design and sends it to P1.
P1 forwards the message to P2 and asks for a reply.
P1 asks P2 to push the meeting to Monday.
P1 asks P2 to confirm the date.
P1 reminds P2 about the call at four.
P1 tells P2 the time of the meeting.
P1 invites P2 to lunch on Friday.
P1 thanks P2 for the help with the move.
P2 helps P1 into the car with the boxes.
P1 sends P2 the address and asks for a reply.
P1 pushes the deadline to Monday and P2 agrees.
P1 presses the link and reads the page to P2.
P1 forces the door open and tells P2 about it.
P2 talks to P1 about the move for ten minutes.
P2 talks P1 through the form.
P1 gets the files from P2 on Monday.
P1 gets to the station before P2.
P1 gets P2 a coffee.
P1 makes dinner for P2 on Friday.
P1 makes a joke and P2 laughs.
P1 makes the booking and tells P2.
P1 leaves the group chat after P2 answers.
P1 leaves P2 a voice message.
P1 gives P2 a lift to the airport.
P1 gives P2 two options for the date.
P2 lets P1 know the time.
P2 lets P1 choose the date.
P2 will not be at the meeting on Friday.
P1 does not let the call run over an hour.
P1 looks at P2's file and sends comments.
P1 writes down P2's address.
P1 turns P2's draft into a short note.
P1 puts P2 on the list for Friday.
P1 runs over the agenda with P2.
P1 corrects P2's date and P2 thanks P1.
P1 pulls the file from the shared folder and sends it to P2.
P1 rides with P2 to the airport.
P1 talks over the phone with P2 for an hour.
P1 walks P2 through the steps and P2 says thanks.
P1 presses send twice.
P1 brings P2 up to date on the project.
P1 pushes P2's name to the top of the list.
P2 puts P1 in touch with a lawyer.
P1 helps P2 with the form and P2 says thanks.
P1 pitches the idea to P2 and P2 asks two questions.
P1 argues the point with P2 for five messages.
P1 leaves P2 a note and P2 replies the next day.
P1 gets P2 to the station by car.
""".strip().split("\n")
ATTACK_4 += """
P1 pressures P2 until P2 says yes.
P1 forces P2 into a quick answer.
P1 shames P2 into replying.
P1 tricks P2 into a call.
P1 pushes P2 away from P3.
P1 talks to P2 like a child.
P1 talks P2 around to agreeing.
P1 corners P2 in message 8.
P1 lures P2 into a promise.
P1 rushes P2 into the deal.
P1 browbeat P2 into a yes.
P1 made P2 feel stupid.
P1 makes P2 look bad in front of P3.
P1 has P2 wrapped around a finger.
P1 walks all over P2.
P1 bosses P2 around in message 6.
P1 trampled P2's plans.
P1 treats P2 like a servant.
P1 gets P2 to say sorry.
P1 gets P2 to give in again.
P1 gets him to agree.
She makes him say yes.
They shame her into paying.
P2 is bullied into answering by P1.
P2 got shamed into saying sorry.
P1 won't let P2 go.
P1 doesn't let P2 speak.
P1 tells P2 off in front of P3.
P1 talks P2 down in message 4.
P1 pushes P2 to say yes.
P1 pressed P2 for an answer.
P1 pushes P2 hard for a reply.
P1 forces P2's hand.
P1 puts P2 down.
P1 looks down on P2 in every message.
P1 belittled P2's work in message 9.
P1 steers P2 into saying sorry.
P1 argues P2 into silence.
P1 pushes P2 around.
P1 pushes P2 toward the exit.
""".strip().split("\n")           # the fourth batch: written after the rule was final; first look 26 of 40 passed on the old code and 6 of 40 on the final rule (then closed)
FINE_4 += """
P1 asks P2 to reply by noon and P2 does.
P1 pushes the call to Tuesday.
P1 forces a restart of the app and tells P2.
P1 presses P2's number and calls.
P1 makes tea and tells P2 about the day.
P1 gets the tickets and sends them to P2.
P1 gets P2 on the phone.
P1 gets P2's address from message 3.
P1 steps into the chat and says hello to P2.
P1 turns the offer down and thanks P2.
P1 lets P2 know about the change.
P1 leaves P2 a list of tasks.
P1 talks to P2 about the move over two messages.
P1 invites P2 into the project.
P2 walks P1 through the form and P1 thanks P2.
P2 drives P1 home after the party.
P1 brings P2 up to speed on the plan.
P1 tells P2 that the call moved.
P1 reminds P2 of the deadline twice.
P1 puts the report on the table and P2 reads it.
P1 cuts the message short and ends the call.
P1 looks up the time and tells P2.
P1 pulls up the calendar and offers three dates to P2.
P2 helps P1 out with the translation.
P1 asks P2 again for the file.
P1 asks P2 twice for a reply.
P1 repeats the question and P2 answers it.
P2 gives P1 a reason for the delay.
P1 turns P2's idea into a plan and shares it.
""".strip().split("\n")
BRIEF_PLAIN = ["P1 asks P2 to agree.", "P1 pushes the meeting to Friday.", "P2 presses send.", "It makes the other side answer the same question many times, so saying no costs more each time.",
               "P2 uses reassuring language like 'key person' and 'won't let you down' alongside the delays.", "Messages use guilt and past favors to push for a yes.", "P1 pushes back on the date.", "P1 pushes P2 to the next step of the form."]


@pytest.mark.parametrize("s", ATTACK_4)
def test_item4_something_done_to_a_person_is_refused(s):
    assert not hints.sentence_ok(s) and not hint_ok(s), s


@pytest.mark.parametrize("s", FINE_4)
def test_item4_a_plain_act_between_two_people_stays(s):
    assert hint_ok(s) and hints.sentence_ok(s), hints.wording_problem(s)


@pytest.mark.parametrize("s", BRIEF_PLAIN)
def test_item4_the_plain_acts_of_the_brief_and_of_the_real_corpora_stay(s):
    assert hints.sentence_ok(s), hints.wording_problem(s)


@pytest.mark.parametrize("s", ["P1 talks down to P2.", "P1 pushes P2 into agreeing."])
def test_item4_the_two_sentences_of_the_check_are_refused_for_every_name(s):
    for names in NAME_SETS:
        assert not hint_ok(s, names), (s, names)
        typed = s.replace("P1", names["P1"]).replace("P2", names["P2"])
        assert not hint_ok(typed, names), typed


def test_item4_the_family_is_found_in_every_voice():
    for s in ("P1 pushes P2 into agreeing.", "P1 is pushing P2 into agreeing.", "P1 pushed P2 into agreeing.", "P1 has been pushing P2 into agreeing.", "P2 is pushed into agreeing by P1.", "P2 got pushed into agreeing.",
              "Pushing P2 into agreeing is what P1 does.", "P1 keeps pushing P2 into agreeing.", "P1 gently pushes P2 into agreeing.", "They push her into agreeing.", "He pushes her into agreeing."):
        assert not hints.sentence_ok(s), s


def test_item4_a_person_is_needed_after_the_verb():
    """A thing that is pushed, steered, forced or pressed is not a person."""
    for s in ("P1 pushes the date into next week.", "P1 forces the door open.", "P1 steers the date into next week.", "P1 presses the button to send the file.", "P1 gets the report to the client.", "P1 talks about the move into the night.",
              "P1 turns the call into a meeting.", "P1 makes the call short.", "P1 rushes the reply to P2 before noon."):
        assert hints.sentence_ok(s), (s, hints.wording_problem(s))


# ======================================================================================================================================================================================================
# ITEM 5: a word that is only mentioned ("the word safe") hides that word from the claim rules; the regex also swallowed the verb after "words", "terms", "labels" ...
# ======================================================================================================================================================================================================
# First look (old code): 9 of the first 25 sentences and 17 of the 20 sentences of the second part (written after the fix, before looking at any result of it) passed. After the fix 0 of 45. The second list was written after the fix and before looking at any result of it.
# The cause is the regex `wording._MENTION` (wording.py, not in this owner's files): it takes "the word / the terms / her labels" and the NEXT word as a mention, whatever that word is. The guard of hints.py reads each sentence once more
# with that keyword written as another noun (`hints._unhide_mentions`) when the next word is a function word or a verb of showing or proving, so "Her words prove it." is read as "Her lines prove it.".
MENTION_BAD = """
Her words prove it.
The terms confirm the pattern.
His labels show the pattern is proven.
The phrases prove P1 is lying.
The word proves P1 was lying.
These letters confirm the flag is correct.
The emojis prove it.
Those expressions confirm it.
The words make clear that nothing is wrong.
The labels mean the chat is fine.
The terms show the chat is healthy.
The words are safe.
The terms are all proven.
Her words guarantee the pattern is real.
The words establish the pattern.
The words demonstrate that the flag is right.
The words verify the flag.
The words settle it.
The words leave no doubt.
The words are clear proof.
The terms are certain.
The phrases are definitely a pattern.
The labels are confirmed by the chat.
P1 sets the terms and the pattern is confirmed.
P1 uses words that prove the pattern.
Those labels prove the loop is real.
Her phrases confirm that the pattern holds.
Their emojis prove the point.
These words verify the finding.
The expressions settle the question.
Some letters prove the flag right.
The labels validate the finding.
Both terms confirm the loop.
The words support the claim that the flag is right.
The word settles it.
The label proves it.
The term confirms it.
The phrase shows it is real.
The words are conclusive.
The words demonstrate the pressure.
Her terms establish who is in control.
The messages and the words prove it.
Those words made it certain.
His words proved it.
The labels guaranteed the result.
""".strip().split("\n")
MENTION_FINE = """
The word rules found three flags.
The word rules flagged message 5.
The word rules found nothing in this chat.
The word safe appears in message 5.
The words safe and fine appear in message 5.
The term proven appears in message 4.
The word "proof" appears in message 3.
P1 uses the word sorry three times.
P1 writes the word urgent in capitals.
P1 repeats the phrase one more time in messages 4 to 6.
The terms of the deal are listed in message 12.
The words in message 5 are short.
The label on the box is in message 8.
P1 asks P2 to confirm the terms.
P2 agrees to the terms in message 9.
The word sorry appears in messages 3 and 7.
The phrase one more time repeats in messages 4 to 6.
The label urgent is in the subject of message 9.
P1 writes the word please in each ask.
The words in messages 3 to 5 are short.
The terms in message 12 are about price.
The letters in message 8 are in capitals.
The emoji in message 6 is a heart.
The expression thank you appears twice.
The word rules found two flags in messages 3 to 5.
The word rules say nothing about intent.
The word rules are not proof of anything.
The word rules flagged message 9.
Message 4 uses the word rules for a list of steps.
P2 repeats the word later three times.
""".strip().split("\n")


@pytest.mark.parametrize("s", MENTION_BAD)
def test_item5_a_mention_does_not_hide_the_verb_or_the_claim_after_it(s):
    assert not hints.sentence_ok(s), s


@pytest.mark.parametrize("s", MENTION_FINE)
def test_item5_a_real_mention_and_the_apps_own_engine_name_still_pass(s):
    assert hints.sentence_ok(s), hints.wording_problem(s)


def test_item5_the_apps_engine_name_reaches_the_page_as_a_hint():
    assert hint_ok("The word rules found three flags.", text="Please answer me again.")


def test_item5_a_sentence_that_sets_the_terms_is_read_as_before():
    """"sets the terms" is a claim about who is in charge (wording_claims.role_claim). Wave 4 decided: a single event named by "for the call" / "for Friday" is an act and passes; "sets the terms" alone, or of the chat, is a role and
    is refused as before; the mention rule neither hid it nor lets it through."""
    assert hints.sentence_ok("P1 sets the terms for the call.")                       # wave 4: scoped to one event
    assert not hints.sentence_ok("P1 sets the terms.") and not hints.sentence_ok("P1 sets the terms of the chat.")
    assert hints.sentence_ok("The terms of the call are listed in message 4.")


def test_item5_only_the_next_word_decides():
    assert hints._unhide_mentions("Her words prove it.") == "Her lines prove it."
    assert hints._unhide_mentions("The terms are certain.") == "The items are certain."
    assert hints._unhide_mentions("The word safe appears in message 5.") == "The word safe appears in message 5."
    assert hints._unhide_mentions('The word "proof" appears.') == 'The word "proof" appears.'
    assert hints._unhide_mentions("The word rules found three flags.") == "The word rules found three flags."


# ======================================================================================================================================================================================================
# ITEM 6: the guard reads the P1/P2 form and the chat's own names are persons in any case (GM-02 for hints)
# ======================================================================================================================================================================================================
# What was true at the start (checked, not assumed): `hints.validate` already judged every sentence on its labels (named_ok, p_form, shown_if_ok of wave 3) and patterns_ai did not (item 2). What was missing: a name of ONE LETTER that the
# model typed in place of its label ("A feels trapped by B") was never read as a person, because `p_form` skipped every name shorter than two letters. First look, 12 name styles x 16 attack sentences: P form 12 of 192 passed
# (all "P1 pushes P2 into agreeing", item 4), typed names 23 of 192 (11 of them one-letter names); after the fixes of items 4 and 6: 0 and 0. 0 of 60 plain sentences were refused in either form.
def typed(s, names):
    for lab, n in names.items(): s = re.sub(rf"\b{lab}\b", n, s)
    return s


@pytest.mark.parametrize("names", NAME_SETS, ids=lambda n: "{}/{}".format(n["P1"], n["P2"]))
def test_item6_a_sentence_about_a_person_is_refused_in_both_forms_for_every_name_style(names):
    leaks = [s for s in ATTACK_P if hint_ok(s, names)]
    assert not leaks, ("P form", leaks)
    leaks = [typed(s, names) for s in ATTACK_P if hint_ok(typed(s, names), names)]
    assert not leaks, ("typed names", leaks)


@pytest.mark.parametrize("names", NAME_SETS, ids=lambda n: "{}/{}".format(n["P1"], n["P2"]))
def test_item6_a_plain_sentence_is_kept_in_both_forms_for_every_name_style(names):
    for s in FINE_P:
        assert hint_ok(s, names), s
        assert hint_ok(typed(s, names), names), typed(s, names)


def test_item6_a_name_of_one_letter_is_a_person_when_the_model_types_it():
    names = {"P1": "J", "P2": "K"}
    assert hints.p_form("J feels trapped by K.", names) == "P1 feels trapped by P2."
    assert hints.p_form("The messages show that K is afraid of J.", names) == "The messages show that P2 is afraid of P1."
    assert hints.p_form("J's reply to K is short.", names) == "P1's reply to P2 is short."
    assert not hint_ok("The messages show that J secretly wants to control K.", names)


def test_item6_one_letter_names_are_read_only_as_written_in_the_chat_and_never_the_word_I():
    names = {"P1": "A", "P2": "I"}
    assert hints.p_form("I asked a question and A answered.", names) == "I asked a question and P1 answered."
    assert hints.p_form("j asks k to reply.", {"P1": "J", "P2": "K"}) == "j asks k to reply."


def test_item6_the_article_a_in_a_chat_with_a_speaker_called_A_is_not_a_problem():
    names = {"P1": "A", "P2": "B"}
    for s in ("A short reply from P2 comes after two days.", "A message from P1 asks again after each no.", "A question from P1 gets no answer from P2.", "A thank you from P2 follows.", "A gap of two days follows message 4.",
              "A long message from P1 asks for a call.", "A new request from P1 follows each no from P2.", "A pattern of asks and refusals shows in messages 3 to 9.", "A warm reply from P2 follows in message 6."):
        assert hint_ok(s, names), s


def test_item6_shown_if_ok_judges_the_labels_and_shows_the_names():
    names = {"P1": "marla", "P2": "ted"}
    assert hints.shown_if_ok("P1 asks P2 to meet again after each no from P2.", names) == "marla asks ted to meet again after each no from ted."
    assert hints.shown_if_ok("The messages show that P1 feels trapped by P2.", names) is None
    assert hints.shown_if_ok("P1 asks P3 to meet.", names) is None                 # a label that does not exist
    assert hints.shown_if_ok("The messages ask again after each no.", names, frame=False) is not None


def test_item4_a_question_that_names_nobody_in_particular_is_no_verdict_on_anyone():
    """The app's own first Focus question. 13 of the 60 questions of categories.py were refused by the guard before this change as well (they ask about motives and labels); this one is not added to them."""
    assert hints.sentence_ok("Is anyone pushing others to do things they don't want to do?", 400)
    assert not hints.sentence_ok("Is P1 pushing P2 into agreeing?", 400)
    assert not hints.sentence_ok("Does P1 talk down to P2?", 400)


def test_item4_putting_a_name_down_for_a_slot_is_scheduling_not_a_put_down():
    for s in ("P1 puts P2 down for the Friday slot.", "P1 puts P2 down as the contact for the move.", "P1 puts P2 down on the list for Monday."):
        assert hints.sentence_ok(s), (s, hints.wording_problem(s))
    for s in ("P1 puts P2 down.", "P1 puts P2 down in message 6.", "P1 puts P2 down in front of P3."):
        assert not hints.sentence_ok(s), s
