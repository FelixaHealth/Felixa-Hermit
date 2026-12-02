"""The action indicators of T (felixa_fem/actions.py: TA-1, TA-3, TA-6, TA-7 by word and number rules, TA-8 from the AI's tags) and how they place T with the reaction rule. Made-up text, no model."""
import copy

from ptb_app import fem_adapter, config
from ptb_app.felixa_fem import actions as A, tension as T
from test_tension_layer import Pipe, fem_of, go, mark_of, prepared, sigs, t_of, t_marks, react_only


def chat(rows, gap=300.0, gaps=None):
    t = 1_000_000.0; out = []
    for i, (who, text) in enumerate(rows, 1):
        t += (gaps or {}).get(i, gap); out.append({"n": i, "speaker": who, "text": text, "t": t})
    return out


LONG = [("A", "Hi! Did you get a chance to look at the draft I sent on Monday? I would love your thoughts."), ("B", "Hey! Yes, I read it this morning and the second section is really strong."),
        ("A", "Great, thank you so much! Could you also check the numbers before Friday?"), ("B", "Of course, I will go through them tonight and send you notes tomorrow morning.")]


def codes(ind): return [(i["n"], i["code"]) for i in ind]


def test_ta1_is_a_curt_word_or_a_short_reply_against_the_senders_own_usual_length():
    assert codes(A.indicators(chat(LONG + [("A", "Wonderful, thanks again."), ("B", "ok")]))) == [(6, "TA-1")]
    assert codes(A.indicators(chat(LONG + [("A", "Wonderful, thanks again."), ("B", "Maybe later.")]))) == [(6, "TA-1")]          # at most half the usual length and at most 4 words
    assert A.indicators(chat(LONG + [("A", "Wonderful, thanks again."), ("B", "Thanks a lot!")])) == [] and A.indicators(chat(LONG + [("A", "Wonderful, thanks again."), ("B", "Which day?")])) == []          # short but friendly, or a question: not less effort
    assert A.indicators(chat(LONG[:3] + [("B", "ok")])) == [] or codes(A.indicators(chat(LONG[:3] + [("B", "ok")]))) == []            # B has only one earlier message: no baseline yet
    assert A.indicators(chat([("B", "ok")] + LONG)) == []                                                                              # the first message of the chat has no baseline


def test_an_always_terse_person_does_not_trigger_ta1_by_being_terse():
    terse = [("A", "Are you coming tonight?"), ("B", "yes"), ("A", "Should I bring the drinks?"), ("B", "ok"), ("A", "And the snacks?"), ("B", "sure"), ("A", "See you at eight then."), ("B", "ok")]
    assert A.indicators(chat(terse)) == []


def test_ta3_distance_wording_and_ta6_a_limit_are_read_and_ta2_ta4_ta5_are_not():
    ind = A.indicators(chat([("A", "Morning, love!"), ("B", "Morning!"), ("A", "Dinner tonight?"), ("B", "As per my last message, let us keep it professional.")]))
    assert (4, "TA-3") in codes(ind) and all(not i["weak"] for i in ind if i["code"] == "TA-3")
    assert (2, "TA-3") in codes(A.indicators(chat([("A", "Morning!"), ("B", "I need some space for a while.")]))) and A.indicators(chat([("A", "Morning!"), ("B", "Morning, how are you?")])) == []
    assert codes(A.indicators(chat([("A", "Cover Sunday too?"), ("B", "I cannot do Sunday, please stop asking.")]), boundary_ns=[2])) == [(2, "TA-6")]
    assert codes(A.indicators(chat([("A", "Cover Sunday too?")]), boundary_ns=[1])) == [(1, "TA-6")]                                       # the first message can carry TA-6 (and TA-8) only
    assert A.NOT_READ == ("TA-2", "TA-4", "TA-5")


def test_ta7_a_late_reply_needs_times_and_three_times_the_usual_gap():
    rows = [("A", "Lunch?"), ("B", "Sure, noon?"), ("A", "Perfect."), ("B", "Great."), ("A", "See you there."), ("B", "Yes sorry, busy day.")]
    assert (6, "TA-7") in codes(A.indicators(chat(rows, gaps={6: 3600.0})))                                                               # an hour inside one exchange (the chat's clock reads the middle of a day)
    assert A.indicators(chat(rows)) == [] and A.indicators(chat(rows, gaps={6: 600.0})) == []                                             # no big gap, or under 3 times the usual
    assert A.indicators(chat(rows, gaps={6: 21600.0})) == []                                                                              # 6 hours is a new exchange (owner rule 2026-12-01): never measured across a long break
    no_times = [{**m, "t": None} for m in chat(rows, gaps={6: 3600.0})]; assert A.indicators(no_times) == []                              # no times: no TA-7


def test_ta8_is_a_tense_tag_on_a_message_that_is_not_an_attack_and_banter_has_no_indicator():
    msgs = chat([("A", "Sure, if you say so."), ("B", "Okay."), ("A", "Whatever.")]); assert (1, "TA-8") in codes(A.indicators(msgs, tags={1: ["sarcasm"]})) and (1, "TA-8") not in codes(A.indicators(msgs, tags={1: ["sarcasm"]}, attack_ns=[1]))
    assert A.indicators(chat(LONG + [("A", "haha nice one"), ("B", "ok lol")]), is_banter=fem_adapter.is_banter) == [] and codes(A.indicators(chat(LONG + [("A", "Right, noted, that works for me too.")]+[("B", "ok lol")]))) == [(6, "TA-1")]


def test_a_weak_indicator_stands_only_when_the_next_reply_is_not_warm():
    msgs = chat(LONG + [("A", "Wonderful, thanks again."), ("B", "ok"), ("A", "Thanks, you are the best!")]); ind = A.indicators(msgs)[0]
    assert ind["weak"] and A.stands(ind, msgs) is False                                                                                       # one "ok" when the reply stays warm
    msgs = chat(LONG + [("A", "Wonderful, thanks again."), ("B", "ok"), ("A", "Is everything alright?")]); assert A.stands(A.indicators(msgs)[0], msgs) is True
    msgs = chat(LONG + [("A", "Wonderful, thanks again."), ("B", "ok")]); assert A.stands(A.indicators(msgs)[0], msgs) is True               # no reply yet: it stands alone


def ind_fem(rows, attacks=None):
    return fem_of(rows, attacks)


DROP = [("Ann", "Hi! Did you get a chance to look at the draft I sent over on Monday? I would love your thoughts."), ("Bob", "Hey! Yes, I read it this morning and the second section is really strong."),
        ("Ann", "Great, thank you so much! Could you also check the numbers in the table before Friday?"), ("Bob", "Of course, I will go through them tonight and send you notes tomorrow morning."),
        ("Ann", "Wonderful, thanks again, I really appreciate it."), ("Bob", "ok"), ("Ann", "Is everything alright?"), ("Bob", "fine")]


def test_an_action_indicator_places_t_with_no_ai_tag_at_all_and_says_which_one():
    p, fem = ind_fem(DROP); assert t_of(fem) is None
    fem_adapter.apply_tension(fem, p, [])
    assert t_of(fem) == 6 and fem["tension"]["applied"] is True and fem["tension"]["placed"][0]["via"] == "action" and fem["tension"]["placed"][0]["action"] == {"n": 6, "code": "TA-1"}
    assert {"n": 6, "code": "TA-1", "stands": True} in fem["tension"]["actions"] and fem["exchange_results"][0]["marks"][0]["via"] == "action" and fem["tension"]["t_react"] == []
    p, fem = ind_fem(DROP); fem_adapter.apply_tension(fem, p, [], use_actions=False); assert t_of(fem) is None                                    # the reaction rule alone finds nothing


def test_t_is_the_earlier_of_the_action_and_the_trigger_of_the_reaction_and_the_order_rule_still_holds():
    p, fem = ind_fem(DROP); fem_adapter.apply_tension(fem, p, sigs((7, "TS-06", 2)))
    assert t_of(fem) == 6 and fem["tension"]["placed"][0]["via"] == "action"                                                                 # the action (6) is earlier than the trigger of the reaction at 7 (which would be 6 too)
    p, fem = ind_fem(DROP); fem_adapter.apply_tension(fem, p, sigs((2, "TS-02", 2))); assert t_of(fem) == 1 and fem["tension"]["placed"][0]["via"] == "reaction"        # an earlier reaction wins
    rows = DROP + [("Ann", "You never listen, you are useless."), ("Bob", "Wow, at least I do my job.")]
    p, fem = ind_fem(rows, {9: 2, 10: 2}); fem_adapter.apply_tension(fem, p, []); assert t_of(fem) == 6 and mark_of(fem, "I") == 9 and mark_of(fem, "E") == 10     # T < I <= E
    rows2 = [("Ann", "You are useless, you never listen."), ("Bob", "ok"), ("Ann", "Still useless."), ("Bob", "Wow.")]
    p, fem = ind_fem(rows2, {1: 2, 3: 2, 4: 2}); old = copy.deepcopy(fem["marks"]); fem_adapter.apply_tension(fem, p, []); assert fem["marks"] == old                    # a hostile start: no action before the first I, so the old T stays


def test_an_action_on_the_i_message_or_after_it_never_places_t():
    rows = [("Ann", "Hello there, how was your weekend? Mine was lovely, we went hiking."), ("Bob", "Good thanks, quiet weekend at home with the family and the dog."), ("Ann", "You are useless, you never listen."), ("Bob", "ok"), ("Ann", "Still useless."), ("Bob", "Wow.")]
    p, fem = ind_fem(rows, {3: 2, 5: 2, 6: 2}); fem_adapter.apply_tension(fem, p, []); assert t_of(fem) == mark_of(fem, "I") == 3 and fem["tension"]["applied"] is False


def test_the_run_exposes_the_action_indicators_the_tags_and_t_prime_and_says_so_in_the_notes(monkeypatch):
    monkeypatch.setenv("PTB_ESCALATION_ENGINE", "fem")
    rows = [("Ann Lee", "Hi! Did you get a chance to look at the draft I sent over on Monday? I would love your thoughts."), ("Bob Roe", "Hey! Yes, I read it this morning and the second section is really strong."),
            ("Ann Lee", "Great, thank you so much! Could you also check the numbers in the table before Friday?"), ("Bob Roe", "Of course, I will go through them tonight and send you notes tomorrow morning."),
            ("Ann Lee", "Wonderful, thanks again, I really appreciate it."), ("Bob Roe", "ok"), ("Ann Lee", "Is everything alright?"), ("Bob Roe", "fine")]
    res = go(Pipe(signals={7: [("TS-06", 2)]}), tension_layer=True, rows=rows); h = res["hermit"]["tension"]
    assert t_marks(res) == [6] and h["t"] == 6 and {"n": 6, "code": "TA-1", "stands": True} in h["actions"] and h["T_react"] == [{"n": 7, "kind": "confused"}] and h["candidates"] == [{"n": 7, "code": "TS-06", "strength": 2}]
    assert any(n.startswith("Word rules also looked for cooling actions") for n in res["summary"]["notes"]) and any("tense signals" in n for n in res["summary"]["notes"])
    off = go(Pipe(signals={7: [("TS-06", 2)]}), tension_layer=False, rows=rows); assert "tension" not in off["hermit"] and not any("cooling actions" in n for n in off["summary"]["notes"])
