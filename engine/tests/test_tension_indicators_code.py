"""The proposed code-readable indicators (spec section 3b) as fixed rules in felixa_fem/actions.py: TA-9 flooding, TA-10 repetition, TA-11 check-in pings, TA-12 mass mention, TA-15 punctuation or capitals shift, TA-16 emoji-only reply, TA-20 withdrawal signs,
TA-23 reduced reciprocity, TA-24 initiative drop. Each is switched by an engine option (default: only the five of spec section 3). Spam after a clear no is pressure after a refusal (I), not T. Made-up chats, no model."""
import pytest

from ptb_app import config, fem_adapter
from ptb_app.felixa_fem import actions as A
from test_tension_actions import chat, codes


def on(*cs): return list(cs)
def get(rows, *cs, **kw): return codes(A.indicators(chat(rows, gap=kw.pop("gap", 300.0), gaps=kw.pop("gaps", None)), options=list(cs), **kw))


def test_the_default_set_is_the_five_of_section_3_and_every_new_rule_is_off_until_switched_on():
    rows = [("A", "Are you there?"), ("A", "hello?"), ("A", "??"), ("A", "answer me")]
    assert A.indicators(chat(rows, gap=30.0)) == [] and get(rows, "TA-11", gap=120.0) != []
    assert A.normalise_options(None) == A.DEFAULT_OPTIONS and A.normalise_options([]) == () and A.normalise_options(["ta-9", "TA-99", "TA-1"]) == ("TA-1", "TA-9")
    assert config.tension_indicators(["TA-9"]) == ["TA-9"] and config.tension_indicators(None) is None


def test_ta9_flooding_needs_three_short_messages_within_ten_minutes_with_no_reply_and_not_a_story():
    rows = [("A", "can we talk"), ("B", "later"), ("A", "hey"), ("A", "hey"), ("A", "please"), ("A", "pick up")]
    assert get(rows, "TA-9", gap=60.0) == [(5, "TA-9")]
    story = [("A", "so yesterday I went to the market near the station"), ("B", "oh nice"), ("A", "and there was this old man selling the strangest hats you ever saw"), ("A", "he let me try three of them on for free because he liked my laugh"), ("A", "then his dog stole my sandwich and ran off")]
    assert get(story, "TA-9", gap=60.0) == []                                                                     # a story told in a burst: long messages
    assert get(rows, "TA-9", gap=900.0) == []                                                                     # spread over more than ten minutes


def test_ta10_repetition_two_is_weak_three_is_strong_and_acknowledgements_do_not_count():
    rows = [("A", "push mid now"), ("B", "wait"), ("A", "push mid now"), ("A", "Push mid now!!!")]
    ind = A.indicators(chat(rows), options=["TA-10"]); assert [(i["n"], i["weak"]) for i in ind] == [(3, True), (4, False)]
    assert get([("A", "ok"), ("A", "ok"), ("A", "ok")], "TA-10") == [] and get([("A", "see you at six"), ("B", "great"), ("A", "bring the keys")], "TA-10") == []


def test_ta11_pings_after_an_unanswered_message_one_polite_nudge_is_not_t():
    assert get([("A", "Dinner at eight?"), ("A", "hello??")], "TA-11", gap=600.0) == [(2, "TA-11")]
    assert get([("A", "Dinner at eight?"), ("A", "Did you see my message?")], "TA-11", gap=600.0) == [(2, "TA-11")]
    assert get([("A", "Dinner at eight?"), ("A", "no rush, just checking in when you get a chance")], "TA-11", gap=600.0) == []          # one polite nudge
    assert get([("A", "Dinner at eight?"), ("A", "no rush, whenever you can please"), ("A", "hello?")], "TA-11", gap=600.0) == [(3, "TA-11")]   # the second one
    assert get([("A", "Dinner at eight?"), ("B", "yes"), ("A", "hello?")], "TA-11", gap=600.0) == []             # there was a reply: not unanswered


def test_ta12_mass_mention_but_not_an_announcement_of_a_plan():
    assert get([("A", "@everyone look at this"), ("B", "what")], "TA-12") == [(1, "TA-12")] and get([("A", "@ann @bob @cy @dee come on")], "TA-12") == [(1, "TA-12")]
    assert get([("A", "@everyone dinner at 8 on Friday, bring snacks")], "TA-12") == [] and get([("A", "@ann can you check this")], "TA-12") == []


def test_ta15_a_full_stop_or_formal_turn_against_the_senders_own_style():
    base = [("A", "morning"), ("B", "hey whats up"), ("A", "nothing much"), ("B", "same lol"), ("A", "coffee later"), ("B", "sure thing"), ("A", "cool")]
    assert get(base + [("B", "Fine.")], "TA-15") == [(8, "TA-15")] and get(base + [("B", "ok...")], "TA-15") == [(8, "TA-15")]
    assert get(base + [("B", "I will see you then.")], "TA-15") == [(8, "TA-15")]
    assert get(base + [("B", "sure thing")], "TA-15") == []
    formal = [("A", "Good morning."), ("B", "Good morning, Ann."), ("A", "Shall we begin?"), ("B", "Yes, please."), ("A", "The report is ready."), ("B", "Thank you, I will review it."), ("A", "Excellent."), ("B", "Of course.")]
    assert get(formal + [("B", "ok")], "TA-15") == [(9, "TA-15")] and get(formal + [("B", "Understood.")], "TA-15") == []
    stoppers = [("A", "hi."), ("B", "Hi."), ("A", "ok."), ("B", "Fine."), ("A", "yes."), ("B", "Sure.")]
    assert get(stoppers + [("A", "Fine.")], "TA-15") == []                                                          # this sender always ends with a full stop


def test_ta16_a_cool_emoji_as_the_only_reply_to_a_long_or_personal_message_not_for_a_habit_and_not_a_warm_emoji():
    long = ("A", "I have been thinking about us a lot this week and I would really like to talk about what we want next")
    assert get([("B", "hey"), ("B", "are you free later"), long, ("B", "\U0001F44D")], "TA-16") == [(4, "TA-16")] and get([("B", "hey"), ("B", "are you free later"), long, ("B", "\U0001F644")], "TA-16") == [(4, "TA-16")]
    assert get([("B", "hey"), ("B", "are you free later"), long, ("B", "❤️")], "TA-16") == [] and get([("B", "hey"), ("B", "are you free later"), ("A", "on my way"), ("B", "\U0001F44D")], "TA-16") == []
    habit = [("A", "dinner?"), ("B", "\U0001F44D"), ("A", "great, eight then"), ("B", "\U0001F44D"), ("A", "should I book it, are you sure about the place we talked about?"), ("B", "\U0001F44D")]
    assert get(habit, "TA-16") == []


def test_ta20_leaves_deletes_and_the_silence_but_a_polite_close_is_not_withdrawal():
    rows = [("A", "Are you coming to the meeting?"), ("B", "no"), ("B", "Ben left the chat")]
    assert get(rows, "TA-20") == [(3, "TA-20")] and get([("A", "hi"), ("B", "This message was deleted")], "TA-20") == [(2, "TA-20")] and get([("B", "I muted this chat")], "TA-20") == [(1, "TA-20")]
    assert get([("A", "talk later?"), ("B", "yes, leaving for work now, bye")], "TA-20") == [] and get([("A", "hi"), ("B", "I left the chat open on my laptop and spilled my coffee all over the keyboard")], "TA-20") == []


def test_ta23_the_sender_stops_asking_for_three_turns_while_the_other_keeps_asking():
    rows = [("A", "How was your day?"), ("B", "Good, you?"), ("A", "Busy. And the kids?"), ("B", "Fine. Dinner at six?"), ("A", "Yes."), ("B", "Want me to cook?"), ("A", "Whatever."), ("B", "What shall we eat?"), ("A", "Pasta.")]
    assert get(rows, "TA-23") == [(9, "TA-23")]
    never = [("A", "Report is done."), ("B", "Good, thanks?"), ("A", "Sent it."), ("B", "Did it arrive?"), ("A", "Yes."), ("B", "Great, anything else?"), ("A", "No."), ("B", "Okay?"), ("A", "Fine.")]
    assert get(never, "TA-23") == []                                                                              # a sender who never asks: no change


def test_ta24_the_sender_stops_starting_conversations_over_days():
    day = 86400.0; rows = [("A", "Morning!"), ("B", "Hi!"), ("A", "Lunch today?"), ("B", "Sure."), ("B", "Hey, how was the trip?"), ("A", "Good."), ("B", "Anything planned?"), ("A", "No."), ("B", "Coffee tomorrow?"), ("A", "Ok.")]
    gaps = {3: day, 5: day, 7: day, 9: day}
    assert get(rows, "TA-24", gaps=gaps) == [(10, "TA-24")]                                                        # A started days 1 and 2, then B starts three days in a row: the mark is A's first message in the third
    assert get(rows, "TA-24") == []                                                                               # no gaps: one exchange


def test_spam_after_a_clear_no_is_pressure_after_a_refusal_not_t():
    rows = [("A", "Come to the party Saturday?"), ("B", "No thanks, I can't do Saturday."), ("A", "come on"), ("A", "come on"), ("A", "come on")]
    assert get(rows, "TA-9", "TA-10", gap=60.0) == [] and A.pressure_after_refusal(chat(rows, gap=60.0)) != []
    assert (5, "TA-10") in [(c["n"], c["code"]) for c in A.pressure_after_refusal(chat(rows, gap=60.0))]
    rows2 = [("A", "Are you free Saturday?"), ("B", "Maybe."), ("A", "come on"), ("A", "come on"), ("A", "come on")]
    assert (5, "TA-10") in get(rows2, "TA-10", gap=60.0)                                                           # no clear no before it: repetition stands
    assert get(rows, "TA-10", gap=60.0, boundary_ns=[2]) == []


def test_the_options_reach_the_tension_rule_and_the_layer_off_path_is_not_touched():
    from test_tension_layer import fem_of
    rows = [("Ann", "Are you coming tonight, I really hope so, it would mean a lot?"), ("Ann", "hello?")]
    p, fem = fem_of(rows); fem_adapter.apply_tension(fem, p, [], indicators=["TA-11"]); assert fem["tension"]["indicators_on"] == ["TA-11"] and any(a["code"] == "TA-11" for a in fem["tension"]["actions"])
    p, fem = fem_of(rows); fem_adapter.apply_tension(fem, p, []); assert fem["tension"]["indicators_on"] == list(A.DEFAULT_OPTIONS) and not any(a["code"] == "TA-11" for a in fem["tension"]["actions"])


def test_with_the_layer_off_the_indicator_list_changes_nothing(monkeypatch):
    from test_tension_layer import Pipe, go, stable
    monkeypatch.setenv("PTB_ESCALATION_ENGINE", "fem")
    plain = stable(go(Pipe(signals={7: [("TS-06", 2)]}), tension_layer=False))
    monkeypatch.setenv("PTB_TENSION_INDICATORS", "TA-9,TA-10,TA-11,TA-12,TA-15,TA-16,TA-20,TA-23,TA-24")
    assert stable(go(Pipe(signals={7: [("TS-06", 2)]}), tension_layer=False)) == plain and "tension" not in plain["hermit"]
    assert config.tension_indicators(None) == ["TA-9", "TA-10", "TA-11", "TA-12", "TA-15", "TA-16", "TA-20", "TA-23", "TA-24"] and config.tension_indicators(["TA-1"]) == ["TA-1"]
