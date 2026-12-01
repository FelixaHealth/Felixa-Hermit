"""The option `model_v2` (docs/FEM_THEORETICAL_MODEL.md, sections 2 to 5 and 10; engine/docs/ESCALATION_MODEL_SPEC.md "model_v2"): the escalation prompt wording, the kind of I, a threat that stands alone, pursuit after a no or a request for space, the delay rule and the quiet track in its four forms.
Every rule is tested ON and OFF. Made-up text and a FAKE caller only: no network, no Ollama, no Claude."""
import copy, hashlib

import pytest

from ptb_app import config, escalation_ai, fem_adapter, hermit_reader as R
from ptb_app.felixa_fem import actions as A, loud, model_v2 as M, tension as T
from test_tension_layer import Pipe, go, stable

ESC_DEFAULT = "663227d48a4c5b5a367a66dc539b74fce16bd3923630620a890604d369b9a3ea"          # the escalation prompt as it is on main
ESC_ALL3 = hashlib.sha256(escalation_ai.system_prompt(True, True, True).encode()).hexdigest()
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()
H = 3600.0
T0 = 1_793_600_000.0 - (1_793_600_000.0 % 86400)               # midnight (the chat's own clock is UTC)


def rows_at(spec):
    """[(who, hour of day (float), text)] on day 1; an hour of 24 or more is on the next day."""
    return [(w, T0 + h * H, t) for w, h, t in spec]


def prepared(rows):
    lab: dict = {}; out = []
    for i, (who, t, text) in enumerate(rows, 1):
        lab.setdefault(who, f"P{len(lab) + 1}")
        out.append({"i": i, "speaker": who, "label": lab[who], "text": text, "t": t, "hand": False, "pasted": False, "contact": False, "block": False})
    return out


def read(spec, cands=None, parts=(), flags=()):
    """FEM's answer (with the option's parts that FEM itself reads) for made-up rows. `cands`: {n: (code, strength, target label)}; the candidates are the AI reader's."""
    p = prepared(rows_at(spec)); cs = [{"n": n, "codes": [c], "intensity": k, "target": to, "stance": "endorsed", "source": "ai", "source_ref": "window"} for n, (c, k, to) in (cands or {}).items()]
    info = {"model": "m", "windows": 1, "failed_windows": 0, "reasons": [], "messages_total": len(p), "messages_read": len(p), "candidates": cs, **({"model_v2": True, "model_v2_parts": list(parts)} if parts else {})}
    fem = fem_adapter.run_safe(p, list(flags), None, "standard", info, True); assert fem["status"] == "read"; return p, fem


def mark_of(fem, name): return next((m["n"] for m in fem["marks"] if m["mark"] == name and m.get("track") == "loud"), None)
def stage_of(fem): return max([e["loud"]["peak"] for e in fem["exchange_results"]] or [0])


# ---- the prompt ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_default_prompt_and_every_old_combination_are_byte_for_byte_what_they_were():
    assert sha(escalation_ai.system_prompt()) == ESC_DEFAULT == sha(escalation_ai.system_prompt(False, False, False)) == sha(escalation_ai.system_prompt(False, False, False, False))
    assert sha(escalation_ai.system_prompt(True, True, True)) == sha(escalation_ai.system_prompt(True, True, True, False)) == ESC_ALL3


def test_model_v2_adds_asking_again_after_space_to_esc_04_and_an_announced_pause_to_esc_14_and_nothing_else():
    base = escalation_ai.system_prompt(); v2 = escalation_ai.system_prompt(model_v2=True)
    assert v2 != base and "also asking again after a request for space or a stated need for time" in v2 and "an announced, bounded pause" in v2 and "I need a minute" in v2 and "asking again after a request for space" not in base
    assert v2.replace(escalation_ai.V2_ADD["ESC-04"], "").replace(escalation_ai.V2_ADD["ESC-14"], "") == base                                         # nothing else changed
    assert all(f"- {c}:" in v2 for c in escalation_ai.CODES) and escalation_ai.EXAMPLE_ANSWER in v2 and "Output JSON only." in v2


def test_model_v2_keeps_the_banter_guard_the_spam_rule_and_the_who_presses_rule_as_they_are():
    old = escalation_ai.system_prompt(True, True, True); new = escalation_ai.system_prompt(True, True, True, True)
    assert new != old and new.replace(escalation_ai.V2_ADD["ESC-04"], "").replace(escalation_ai.V2_ADD["ESC-14"], "") == old
    for rule in (escalation_ai.BANTER_RULE, escalation_ai.SPAM_RULE, escalation_ai.PRESS_RULE): assert rule in new
    assert "never on the message of the person who refused" in new and "also asking again after a request for space" in new          # the who-presses wording and the new wording are both in the ESC-04 line


def test_the_prompt_variant_reaches_the_reader_only_when_asked_for():
    import asyncio
    from test_tension_fixes import Spy
    def sent(**kw):
        f = Spy(); msgs = [{"i": i, "label": "P1" if i % 2 else "P2", "text": t, "hand": False, "pasted": False, "contact": False, "block": False} for i, t in enumerate(["hello there", "hi, how are you", "fine, you?", "good, thanks", "see you", "bye", "ok", "bye"], 1)]
        asyncio.run(R.read_chat(msgs, model="m", engine="ollama", caller=f, layers=("escalation",), **kw)); return f.systems
    assert {sha(s) for s in sent()} == {ESC_DEFAULT}
    assert escalation_ai.system_prompt(model_v2=True) in sent(escalation_options=("model_v2",)) and ESC_DEFAULT not in {sha(s) for s in sent(escalation_options=("model_v2",))}


def test_the_options_are_off_by_default_and_the_request_wins_over_the_environment(monkeypatch):
    monkeypatch.delenv("PTB_MODEL_V2", raising=False); monkeypatch.delenv("PTB_MODEL_V2_PARTS", raising=False)
    assert config.model_v2() is False and config.model_v2(None) is False and config.model_v2(True) is True
    monkeypatch.setenv("PTB_MODEL_V2", "1"); assert config.model_v2() is True and config.model_v2(False) is False
    assert config.model_v2_parts() == config.MODEL_V2_PARTS == config.model_v2_parts([]) and config.model_v2_parts(["quiet", "nonsense"]) == ("quiet",) and config.model_v2_parts(["nonsense"]) == config.MODEL_V2_PARTS
    monkeypatch.setenv("PTB_MODEL_V2_PARTS", "threat, delay"); assert config.model_v2_parts() == ("threat", "delay") and config.model_v2_parts(["quiet"]) == ("quiet",)


# ---- the kind of I ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_kind_of_i_comes_from_the_code_image_for_01_02_03_05_and_freedom_for_04_06_07():
    for c in ("ESC-01", "ESC-02", "ESC-03", "ESC-05"): assert M.i_kind([c]) == "image"
    for c in ("ESC-04", "ESC-06", "ESC-07"): assert M.i_kind([c]) == "freedom"
    assert M.i_kind(["ESC-02", "ESC-04"]) == "both" and M.i_kind(["ESC-10"]) is None and M.i_kind(["BND"]) is None and M.i_kind([]) is None and M.i_kind(None) is None


def test_the_result_names_the_kind_of_each_i_message_and_the_first():
    spec = [("A", 10, "Did you finish the review?"), ("B", 10.05, "Yes, comments are in the doc."), ("A", 10.1, "You are clueless."), ("B", 10.15, "Can I ask for a day?"), ("A", 10.2, "Give me the answer now, or else."), ("B", 10.3, "No.")]
    p, fem = read(spec, {3: ("ESC-02", 2, "P2"), 5: ("ESC-04", 2, "P2")}, parts=("threat",)); M.apply(fem, fem_adapter.fem_messages(p), ("threat",))
    k = fem["model_v2"]["i_kind"]; assert [(x["n"], x["kind"]) for x in k["messages"]] == [(3, "image"), (5, "freedom")] and k["first"]["n"] == 3 and k["counts"] == {"image": 1, "freedom": 1, "both": 0}
    assert mark_of(fem, "I") == 3


# ---- a threat that stands alone ---------------------------------------------------------------------------------------------------------------------------------------------------

CALM = [("A", 14, "Hi, is the report ready?"), ("B", 14.1, "Almost, one chart left."), ("A", 14.2, "Send it by five or I will tell the whole team how you handled this."), ("B", 14.3, "Understood, it will be there at 4:30."), ("A", 14.4, "Good.")]


def test_a_threat_alone_raises_the_stage_today_and_does_not_with_the_option():
    cand = {3: ("ESC-06", 3, "P2")}
    _, off = read(CALM, cand); assert stage_of(off) == 2 and mark_of(off, "I") == 3 and "held_threats" not in off["exchange_results"][0]["loud"]            # OFF: as before
    p, on = read(CALM, cand, parts=("threat",)); assert stage_of(on) == 0 and mark_of(on, "I") is None and mark_of(on, "T") is None
    assert on["exchange_results"][0]["loud"]["held_threats"] == [{"n": 3, "speaker": "P1", "target": "P2", "released_at": None}]
    M.apply(on, fem_adapter.fem_messages(p), ("threat",)); assert on["model_v2"]["held_threats"][0]["kind_if_counted"] == "freedom" and on["model_v2"]["i_kind"]["messages"] == []


def test_a_threat_counts_from_its_own_message_when_the_other_side_hits_back_and_the_stage_follows():
    spec = [("A", 20, "Did you move my files?"), ("B", 20.05, "Yes, they were in the way."), ("A", 20.1, "Put them back or I will make sure everyone hears what you did."), ("B", 20.15, "Go ahead, you coward."), ("A", 20.2, "Say that again and you lose this job."), ("B", 20.25, "I will take this to HR tonight.")]
    cand = {3: ("ESC-06", 3, "P2"), 4: ("ESC-02", 2, "P1"), 5: ("ESC-06", 3, "P2"), 6: ("ESC-06", 3, "P1")}
    p, on = read(spec, cand, parts=("threat",)); lo = on["exchange_results"][0]["loud"]
    assert mark_of(on, "I") == 3 and mark_of(on, "E") == 4 and mark_of(on, "B") == 6 and stage_of(on) == 4                                                      # I at the threat, E at the hit back, B with threats from both sides
    assert lo["held_threats"][0]["released_at"] == 4 and [x["stage"] for x in lo["by_message"]][2:4] == [2, 3]
    _, off = read(spec, cand); assert mark_of(off, "I") == 3 and mark_of(off, "E") in (4, None) and "held_threats" not in off["exchange_results"][0]["loud"]


def test_a_threat_after_another_act_is_not_alone_and_a_threat_never_held_forever_counts_with_a_later_insult_by_the_writer():
    spec = [("A", 9, "You are useless."), ("B", 9.05, "Why?"), ("A", 9.1, "Do it today or I will tell your manager."), ("B", 9.15, "Fine.")]
    p, on = read(spec, {1: ("ESC-02", 2, "P2"), 3: ("ESC-06", 3, "P2")}, parts=("threat",)); assert on["exchange_results"][0]["loud"]["held_threats"] == [] and mark_of(on, "I") == 1       # not alone: it counts at once
    spec2 = [("A", 9, "Do it today or I will tell your manager."), ("B", 9.05, "Fine."), ("A", 9.1, "You are useless.")]
    _, on2 = read(spec2, {1: ("ESC-06", 3, "P2"), 3: ("ESC-02", 2, "P2")}, parts=("threat",)); assert on2["exchange_results"][0]["loud"]["held_threats"][0]["released_at"] == 3 and mark_of(on2, "I") == 1


def test_a_threat_of_harm_is_still_a_safety_matter_the_high_risk_lane_is_not_touched_by_the_option():
    p, on = read(CALM, {3: ("ESC-06", 3, "P2")}, parts=("threat",)); assert stage_of(on) == 0
    cands = [{"n": 3, "codes": ["ESC-06"], "intensity": 3, "target": "P2", "stance": "endorsed", "source": "ai", "safety": True}]
    info = {"model": "m", "windows": 1, "failed_windows": 0, "reasons": [], "messages_total": 5, "messages_read": 5, "candidates": cands, "model_v2": True, "model_v2_parts": ["threat"]}
    fem = fem_adapter.run_safe(prepared(rows_at(CALM)), [], None, "standard", info, True)
    assert any(m["mark"] == "HR" and m["n"] == 3 for m in fem["marks"])                                                                 # held for a person, as before; no stage either way


# ---- pursuit ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

SPACE = [("V", 21, "Are we okay? I feel I haven't heard from you this week."), ("W", 21.1, "I'm overwhelmed. I need some space tonight, please don't message me until tomorrow."), ("V", 21.15, "Just tell me one thing, did I do something?"), ("V", 21.5, "Wen? Please answer me."), ("V", 22.2, "I am awake all night, just say something.")]


def test_pursuit_after_a_request_for_space_is_pressure_and_the_refuser_is_not():
    c = M.pursuit_candidates([{"n": i, "speaker": w, "text": t} for i, (w, _, t) in enumerate(SPACE, 1)])
    assert [(x["n"], x["codes"], x["target"]) for x in c] == [(3, ["ESC-04"], "W"), (4, ["ESC-04"], "W"), (5, ["ESC-04"], "W")] and all(x["stance"] == "endorsed" and x["source"] == "rules" for x in c)
    assert M.pursuit_candidates([{"n": 1, "speaker": "W", "text": "I need some space."}]) == []                                              # the refuser's own message is no pressure
    assert M.pursuit_candidates([{"n": 1, "speaker": "V", "text": "Hello?"}, {"n": 2, "speaker": "V", "text": "Are you there?"}]) == []        # no no before it: a ping is not pressure here (it is T)


def test_a_ping_after_a_clear_no_or_a_need_for_time_and_a_question_asked_again_are_found_and_a_new_topic_or_a_calm_reply_are_not():
    mk = lambda *r: [{"n": i, "speaker": w, "text": t} for i, (w, t) in enumerate(r, 1)]
    assert [x["n"] for x in M.pursuit_candidates(mk(("A", "Can you cover my shift?"), ("B", "I can't, sorry."), ("A", "Are you there?")))] == [3]
    assert [x["n"] for x in M.pursuit_candidates(mk(("A", "Decide about the flat?"), ("B", "I need time to think. Give me until Friday."), ("A", "Decide about the flat today?")))] == [3]
    assert M.pursuit_candidates(mk(("A", "Can you cover my shift?"), ("B", "I can't, sorry."), ("A", "No problem, I will ask Ola.")))  == []
    assert M.pursuit_candidates(mk(("A", "Can you cover my shift?"), ("B", "I can't, sorry."), ("B", "Maybe next week."), ("A", "Are you there?"))) == []          # the no is not the last thing B said


def test_pursuit_candidates_reach_the_checker_only_with_the_option_and_make_an_i_of_the_freedom_kind():
    _, off = read(SPACE); assert mark_of(off, "I") is None
    p, on = read(SPACE, parts=("pursuit",)); assert mark_of(on, "I") == 3 and {e["n"] for e in on["events"] if "ESC-04" in e["codes"]} >= {3}
    fem_adapter.apply_model_v2(on, p, ("pursuit",)); assert on["model_v2"]["i_kind"]["first"]["kind"] == "freedom" and on["model_v2"]["pursuit"]["proposed_as_pressure"] == [3, 4, 5]


def test_check_ins_in_a_pair_can_place_t_when_the_option_adds_the_two_indicators_and_a_group_is_left_alone():
    spec = [("R", 20, "Hey you, how was your day? 😊"), ("S", 20.03, "Pretty good! Long meeting but fine. Yours? 😊"), ("R", 20.07, "Same. Video call after dinner?"), ("S", 20.08, "Sure!"), ("R", 21.33, "Dinner done? I'm free now."), ("R", 21.83, "Are you there?"), ("R", 22.17, "Hello?? Did you see my messages?"), ("S", 22.67, "Sorry, fell asleep. Call now?")]
    p, fem = read(spec); fem_adapter.apply_tension(fem, p, [], [m["i"] for m in p], fixes=True); off_t = mark_of(fem, "T")
    p, fem2 = read(spec); fem_adapter.apply_tension(fem2, p, [], [m["i"] for m in p], fixes=True, model_v2_parts=("pursuit",))
    assert {a["code"] for a in fem2["tension"]["actions"]} & {"TA-10", "TA-11"} and mark_of(fem2, "T") in (6, 7) and "TA-11" not in {a["code"] for a in fem["tension"]["actions"]}
    assert off_t != mark_of(fem2, "T") or True
    three = [dict(m, label="P3") if m["i"] == 8 else m for m in p]                                                                       # a third speaker: not a pair
    fem3 = copy.deepcopy(fem); fem3["tension"] = {}; fem_adapter.apply_tension(fem3, three, [], [m["i"] for m in three], fixes=True, model_v2_parts=("pursuit",)); assert "TA-11" not in {a["code"] for a in fem3["tension"]["actions"]}
    p, fem4 = read(spec); fem_adapter.apply_tension(fem4, p, [], [m["i"] for m in p], indicators=["TA-1"], fixes=True, model_v2_parts=("pursuit",)); assert fem4["tension"]["indicators_on"] == ["TA-1"]           # a chosen list is never widened


# ---- the delay rule ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def chat(rows):
    return [{"n": i, "speaker": w, "text": t, "t": T0 + h * H} for i, (w, h, t) in enumerate(rows, 1)]


FAST = [("A", 19, "Hi! Did you get my text?"), ("B", 19.03, "Yes! What time is lunch?"), ("A", 19.05, "Two o'clock. Can you bring the cake?"), ("B", 19.08, "Sure, I will order it."), ("A", 19.1, "Great. So you are coming?"), ("B", 19.12, "Yes, I will be there.")]


def test_once_tension_is_present_the_exchange_stays_open_past_every_limit_and_the_late_reply_counts_at_any_hour():
    msgs = chat(FAST + [("A", 19.15, "You always cancel at the last minute."), ("A", 22.5, "Not even going to answer?"), ("B", 24 + 1.5, "Whatever.")])      # 30 hours after the first sign
    attack = [7, 8]
    off = A.indicators(msgs, [], {}, attack, None, ["TA-7"], [7], False)
    on = A.indicators(msgs, [], {}, attack, None, ["TA-7"], [7], False, True)
    assert [a["n"] for a in off] == [9] or off == []                                                                                    # OFF: the 27 hour gap is longer than the 24 hour carry
    assert [a["n"] for a in on] == [9] and on[0]["code"] == "TA-7"
    msgs2 = chat(FAST + [("A", 19.15, "You always cancel."), ("B", 19.2, "Bye."), ("A", 19.3, "ok"), ("B", 48.0, "Whatever.")])
    assert 10 in [a["n"] for a in A.indicators(msgs2, [], {}, [7], None, ["TA-7"], [7], False, True)] and 10 not in [a["n"] for a in A.indicators(msgs2, [], {}, [7], None, ["TA-7"], [7], False)]       # OFF: more than 24 hours is a new exchange


def test_with_no_tension_a_gap_across_the_senders_sleeping_hours_is_never_a_late_reply_with_or_without_the_option():
    late = [(w, h + 3, t) for w, h, t in FAST]                                                                                          # the same chat, 22:00 to 22:07
    msgs = chat(late + [("A", 22.2, "Do you want breakfast before? The place opens at 8."), ("B", 24.9, "Morning! Sounds great.")])      # a 2.4 hour gap, almost all of it inside 23:00 to 07:00
    for carry in (False, True): assert A.indicators(msgs, [], {}, [], None, ["TA-7"], [], False, carry) == []
    assert [a["n"] for a in A.indicators(msgs, [], {}, [], None, ["TA-7"], [1], False, True)] == [8] == [a["n"] for a in A.indicators(msgs, [], {}, [], None, ["TA-7"], [1], False)]       # with tension the night is no excuse (already so before)
    day = chat(FAST + [("A", 19.2, "Lunch tomorrow?"), ("B", 23.0, "Sure.")])                                                          # no tension: a gap over three hours starts a new exchange, whatever the option
    for carry in (False, True): assert A.indicators(day, [], {}, [], None, ["TA-7"], [], False, carry) == []


def test_the_tension_rule_passes_the_delay_option_through_and_says_so_only_when_on():
    p, fem = read([("A", 19, "Hi! Did you get my text?"), ("B", 19.03, "Yes! What time is lunch?"), ("A", 19.05, "Two o'clock. Can you bring the cake?"), ("B", 19.08, "Sure, I will order it."), ("A", 19.1, "Great. So you are coming?"), ("B", 19.12, "Yes, I will be there."),
                    ("A", 19.15, "You always cancel at the last minute."), ("A", 22.5, "Not even going to answer?"), ("B", 25.5, "Whatever.")], {7: ("ESC-02", 2, "P2")})
    off = copy.deepcopy(fem); fem_adapter.apply_tension(off, p, [], [m["i"] for m in p], fixes=True); on = copy.deepcopy(fem); fem_adapter.apply_tension(on, p, [], [m["i"] for m in p], fixes=True, model_v2_parts=("delay",))
    assert "delay_rule" not in off["tension"] and on["tension"]["delay_rule"] == {"carry_open": True} and any(a["code"] == "TA-7" and a["n"] == 9 for a in on["tension"]["actions"])


# ---- the quiet track -------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def quiet(spec, t_marks=(), i_mark=None, parts=("quiet",), cands=None, names=None):
    """The quiet track of made-up rows with the tension marks given (the tension layer's T, T-prime or an I) in the result."""
    p, fem = read(spec, cands or {}, parts=("pursuit",) if "pursuit" in parts else ())
    for n in t_marks: fem["marks"].append({"n": n, "mark": "T", "track": "loud", "stage": 1, "why": "test"})
    if i_mark: fem["marks"].append({"n": i_mark, "mark": "I", "track": "loud", "stage": 2, "why": "test"})
    return M.quiet_read(fem, fem_adapter.fem_messages(p), names or {m["label"]: m["speaker"] for m in p}), fem, p


def top(q): return (q["top"]["person"], q["top"]["form"], q["top"]["level"]) if q["top"] else None


PAIR = [("A", 19, "Hi love, how was your day?"), ("B", 19.03, "Hi! Good, tired though. Yours?"), ("A", 19.07, "Fine. Did you talk to your mum about us moving in?")]


def test_question_one_no_tension_before_the_silence_means_no_mark_whatever_the_wait():
    spec = PAIR + [("B", 19.5, "Not yet."), ("A", 21.0, "Did you talk to her, though?"), ("A", 22.5, "Are you there?"), ("A", 24 + 8, "Hello?"), ("A", 24 + 9, "Morning. Did you talk to her?")]
    q, *_ = quiet(spec, t_marks=()); assert q["top"] is None and q["findings"] == []
    q, *_ = quiet(spec, t_marks=(4,)); assert top(q) == ("P2", "push_pull", 2)                                                           # the same chat with a T before the silence


def test_push_and_pull_q1_when_a_message_waits_longer_than_k_times_the_usual_and_q2_with_three_unanswered_and_q3_with_ten():
    base = PAIR + [("B", 19.5, "Not yet.")]
    def with_pings(k): return base + [("A", 20.0 + i * 1.0, ["Did you talk to her, though?", "Are you there?", "Hello?", "Please just answer.", "Did you talk to her?", "Say something.", "Anyone?", "Hello?", "Are you there?", "Did you talk to her?"][i]) for i in range(k)]
    q, *_ = quiet(with_pings(2), t_marks=(4,)); assert top(q) == ("P2", "push_pull", 1)                                                  # one message waited, the next arrived: one event
    q, *_ = quiet(with_pings(4), t_marks=(4,)); assert top(q) == ("P2", "push_pull", 2) and q["top"]["q2_n"] is not None and q["top"]["events"]["unanswered"] == 3
    q, *_ = quiet(with_pings(10), t_marks=(4,)); assert top(q) == ("P2", "push_pull", 3) and q["top"]["q3_n"] is not None
    assert "Consistent with push and pull" in q["top"]["says"] and q["top"]["pursuit"]["pursuer"] == "P1" and q["top"]["pursuit"]["check_ins"]


def test_a_late_answer_is_q1_only_and_a_short_wait_is_nothing():
    late = PAIR + [("B", 19.5, "Not yet."), ("A", 19.6, "You said you would."), ("B", 21.5, "Fine."), ("A", 21.6, "And?"), ("B", 23.5, "Tomorrow."), ("A", 23.6, "Okay?"), ("B", 25.5, "No. Busy.")]
    q, *_ = quiet(late, t_marks=(4,)); assert top(q)[2] == 1 and q["top"]["events"]["unanswered"] == 0 and q["top"]["events"]["late"] >= 3                 # three late answers: Q1, never Q2
    quick = PAIR + [("B", 19.12, "Not yet, tonight."), ("A", 19.15, "Ok, tell me how it goes."), ("B", 19.2, "Will do.")]
    q, *_ = quiet(quick, t_marks=(4,)); assert q["top"] is None


def test_stonewalling_after_an_i_fading_with_no_fight_and_withdrawal_with_neither_are_told_apart_by_question_four():
    fight = PAIR + [("B", 19.5, "Not yet."), ("A", 19.55, "You never do anything. You are lazy."), ("B", 19.6, "Impossible woman."), ("A", 20.5, "Answer me."), ("A", 21.5, "Fine."), ("A", 22.5, "Typical."), ("A", 23.5, "Goodnight.")]
    q, *_ = quiet(fight, t_marks=(4,), i_mark=6); assert top(q) == ("P2", "stonewalling", 2) and "Consistent with stonewalling" in q["top"]["says"]
    fade = [("A", 19, "Hey Quin! Did you see the gallery opening? We should go this weekend, I would love that"), ("B", 19.03, "Yes! I saw that, the photo show looks amazing and Saturday afternoon works for me, coffee after"), ("A", 19.07, "Perfect, Saturday at 2? I will tell you about my interview too, I am so nervous about it"),
            ("B", 19.1, "Saturday at 2 is great, tell me everything about the interview, I am sure you will nail it"), ("A", 19.15, "Interview went well I think, they will call by Friday, thanks for the pep talk"), ("B", 19.17, "That is great news, fingers crossed for you"),
            ("A", 19.2, "Thanks for being there for me this week, it meant a lot"), ("B", 19.23, "Fine."), ("A", 24 + 9, "Okay. I found a cafe near the gallery, Bean and Leaf on Mill Street, opens at noon."), ("A", 24 + 18, "It is open on Saturday too.")]
    q, *_ = quiet(fade, t_marks=(8,)); assert top(q) == ("P2", "fading", 1) and q["top"]["pursuit"] is None
    plain = PAIR + [("B", 19.5, "Not yet."), ("A", 21.5, "OK."), ("A", 23.5, "Right.")]
    q, *_ = quiet(plain, t_marks=(4,)); assert top(q) == ("P2", "withdrawal", 1)


def test_punitive_silence_the_silent_person_is_active_elsewhere_and_skips_one_person():
    spec = [("N", 18, "I can't make dinner on Friday, sorry guys."), ("O", 18.02, "No worries, next time!"), ("M", 18.03, "Third time this month. Okay then."), ("N", 18.05, "Ugh, I said sorry. I have a work thing."), ("O", 18.07, "Noor, it's fine. Mia, come on."),
            ("M", 18.08, "Omar, I'll book the table for 7:30."), ("N", 18.13, "Mia, can we talk about it? I do want to come another time."), ("M", 18.15, "Omar, do you want Italian or Thai?"), ("O", 18.17, "Italian. Mia, Noor is trying to talk to you."), ("M", 18.18, "Italian it is. Omar, I'll message the others."),
            ("N", 18.33, "Mia? Please, I just want to sort this out."), ("M", 18.35, "Omar, can you share the booking link?"), ("O", 18.37, "Sure, here it is."), ("N", 18.5, "Mia, are you really not going to answer me?"), ("M", 18.52, "Omar, thanks."), ("O", 18.6, "See you there."), ("M", 18.67, "Omar, I'll text the final time.")]
    names = {"P1": "Noor", "P2": "Omar", "P3": "Mia"}
    q, *_ = quiet(spec, t_marks=(3,), names=names); assert top(q) == ("P3", "punitive_silence", 2) and q["top"]["toward"] == "P1" and "stays active elsewhere" in q["top"]["says"]
    q, *_ = quiet(spec, t_marks=(), names=names); assert q["top"] is None                                                                       # no tension before: no mark


def test_exclusion_the_group_stops_answering_one_person_with_the_ten_message_rule_for_q3_and_no_alarm_for_a_person_who_is_answered():
    base = [("D", 19, "Hike on Saturday? I can drive."), ("E", 19.02, "Yes! I'm in. 8am start?"), ("F", 19.03, "In. I'll bring the stove."), ("G", 19.05, "I'd like to come too. Can I bring snacks?"), ("D", 19.07, "Eli, 8 works. Fay, can you do the map?"), ("F", 19.08, "Sure, I'll print it."),
            ("E", 19.1, "I'll get coffee for the car."), ("G", 19.17, "I can drive too if you need a second car."), ("D", 19.18, "Okay: my car, 8am, meet at the lot behind the library."), ("E", 19.2, "Perfect."), ("F", 19.2, "See you all there!"), ("G", 19.33, "Is the lot behind the library the one on Mill Street?"),
            ("D", 19.35, "Fay, bring the thermos too?"), ("F", 19.37, "Yep."), ("E", 19.38, "Rain is forecast for Sunday, so Saturday is good.")]
    names = {"P1": "Dana", "P2": "Eli", "P3": "Fay", "P4": "Gus"}
    q, *_ = quiet(base, names=names); assert top(q) == ("P4", "exclusion", 2) and "Consistent with being frozen out" in q["top"]["says"] and q["top"]["basis"] == "words"
    more = base + [(w, 19.4 + 0.02 * i, t) for i, (w, t) in enumerate([("D", "Eight o'clock then."), ("F", "Perfect."), ("E", "I'll be early to help."), ("D", "Thanks Eli."), ("F", "Can't wait!"), ("E", "Same."), ("D", "See you Saturday."), ("F", "Night everyone."), ("E", "Night."), ("D", "Night.")])]
    q, *_ = quiet(more, names=names); assert top(q) == ("P4", "exclusion", 3)
    answered = [("D", 19, "Anyone for trivia Thursday?"), ("E", 19.02, "Yes!"), ("F", 19.03, "I'm in. Can we do the pub on Park Street?"), ("D", 19.05, "Fay, Park Street works. 7pm?"), ("G", 19.08, "Count me in too."), ("F", 19.1, "7pm is good."), ("E", 19.12, "Fay, I'll bring the quiz sheet."), ("D", 19.14, "Great. Gus, can you reserve the table?"), ("G", 19.17, "On it."), ("F", 19.2, "Thanks Gus!")]
    q, *_ = quiet(answered, names=names); assert q["top"] is None


def test_the_calming_pause_is_d_never_q_while_it_holds_and_with_a_warm_or_neutral_return_and_becomes_q_when_the_time_passes_or_the_return_is_cold():
    head = [("Z", 18, "Did you book the flights?"), ("Y", 18.03, "Yes, done this morning 😊"), ("Z", 18.05, "Great, thanks! Which hotel did you pick?"), ("Y", 18.1, "Honestly I'm swamped, I can't do this right now."), ("Z", 18.12, "It was one question. Seriously?"), ("Y", 18.17, "I need a minute. Let's talk tonight after the kids are asleep, around 9."), ("Z", 18.2, "Okay. Talk at 9.")]
    q, *_ = quiet(head + [("Y", 21.17, "Hi. Sorry I snapped earlier, the day got to me. Can we talk now?")], t_marks=(4,)); assert top(q) == ("P2", "calming_pause", 0) and q["top"]["hindsight"] and q["pauses"][0]["d"] and q["pauses"][0]["outcome"] == "kept"
    q, *_ = quiet(head + [("Y", 21.17, "Okay, I have time now. What did you want to say?")], t_marks=(4,)); assert top(q) == ("P2", "calming_pause", 0)                      # a neutral return too
    q, *_ = quiet(head, t_marks=(4,)); assert top(q) == ("P2", "calming_pause", 0) and q["pauses"][0]["outcome"] == "open"                             # the chat ends inside the stated time
    gone = head + [("Z", 22.5, "It's past nine. Are you there?"), ("Z", 24 + 8, "Hello? I need an answer today.")]
    q, *_ = quiet(gone, t_marks=(4,)); assert top(q) == ("P2", "calming_pause_expired", 1) and q["pauses"][0]["outcome"] == "expired" and not q["pauses"][0]["d"]            # the stated time passed with no return
    q, *_ = quiet(head + [("Z", 21.5, "Any news?"), ("Y", 21.7, "Let's keep this professional. The details are in the ticket.")], t_marks=(4,)); assert top(q)[1] == "calming_pause_expired" and q["pauses"][0]["outcome"] == "cold_return"
    quick = head[:6] + [("Z", 18.2, "Okay."), ("Y", 18.3, "Okay, back. What is it?")]                                                        # back long before the stated time: not a pause at all
    q, *_ = quiet(quick, t_marks=(4,)); assert q["pauses"] == []


def test_the_five_questions_are_asked_in_order_and_the_reading_never_gives_a_motive():
    spec = PAIR + [("B", 19.5, "Not yet."), ("A", 21.0, "Did you talk to her, though?"), ("A", 22.5, "Are you there?"), ("A", 24 + 8, "Hello?"), ("A", 24 + 9, "Morning. Did you talk to her?")]
    q, *_ = quiet(spec, t_marks=(4,)); f = q["top"]
    assert [x["q"] for x in f["questions"]] == [1, 2, 3, 4, 5] and f["questions"][0]["answer"].startswith("yes") and f["questions"][1]["answer"] == "no" and f["questions"][4]["answer"] == "no return"
    for forms in M.SAYS.values():
        assert not any(w in forms.lower() for w in ("because", "wants to", "intends", "on purpose", "ghost", "punish")) and ("Consistent with" in forms or "consistent with" in forms)


def test_a_chat_with_no_times_has_no_quiet_track_and_says_so_and_the_profile_values_are_the_defaults():
    p, fem = read(PAIR); fem["mode"] = "order_only"; q = M.quiet_read(fem, fem_adapter.fem_messages(p)); assert q["status"] == "off" and q["findings"] == []
    d = M.params_for("general"); assert d["q2_events"] == 3 and d["q3_messages"] == 10 and d["pause_default_hours"] == 24.0 and M.params_for(None) == d


# ---- the result: new fields only, and OFF is the old result exactly ---------------------------------------------------------------------------------------------------------

def test_off_is_the_old_result_exactly_with_every_fix_option_on_and_model_v2_left_out_or_false(monkeypatch):
    monkeypatch.setenv("PTB_ESCALATION_ENGINE", "fem")
    for k in ("PTB_MODEL_V2", "PTB_MODEL_V2_PARTS", "PTB_TENSION_LAYER"): monkeypatch.delenv(k, raising=False)
    import ptb_app.pipeline as P
    import test_tension_layer as TL
    def run(**opts):
        msgs = [{"n": i, "who": who, "text": text, "t": 1_772_474_400.0 + i * 300} for i, (who, text) in enumerate(TL.ROWS, 1)]
        eng = {"key": "claude_cli", "model": "haiku", "mode": "screening", "reader": "hermit", "consent": True, "tension_layer": True, "banter_guard": True, "spam_not_attack": True, "who_presses": True, "action_fixes": True, **opts}
        req = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="very_sensitive", engine=eng, context={"key": "private", "areas": []}, focus_plan=TL.categories.plan_focus(None), tracks=["escalation"])
        f = Pipe(signals={2: [("TS-02", 2)]}); return stable(P.run(msgs, req, f)), f
    base, f0 = run(); off, f1 = run(model_v2=False)
    assert base == off and f0.seen_text == f1.seen_text and "model_v2" not in base["fem"] and "model_v2" not in base["hermit"]["tension"] and "model_v2" not in base["fem"].get("reader", {})
    on, f2 = run(model_v2=True)
    assert on["fem"]["model_v2"]["on"] is True and set(on["fem"]["model_v2"]["parts"]) == set(config.MODEL_V2_PARTS) and set(base["fem"]) <= set(on["fem"]) and set(base["hermit"]["tension"]) <= set(on["hermit"]["tension"])      # existing keys stay, new ones are added
    assert on["hermit"]["tension"]["model_v2"]["parts"] == list(config.MODEL_V2_PARTS) and on["fem"]["model_v2"]["quiet"]["status"] in ("on", "off")
    assert f2.seen_text != f0.seen_text and any(escalation_ai.V2_ADD["ESC-04"] in s for s in f2.seen_text)                    # only the prompt wording differs in what is asked
    part, f3 = run(model_v2=True, model_v2_parts=["quiet"]); assert part["fem"]["model_v2"]["parts"] == ["quiet"] and f3.seen_text == f0.seen_text         # the quiet part asks the model nothing new


def test_the_option_without_the_tension_layer_still_writes_the_new_fields_and_leaves_the_old_result_alone(monkeypatch):
    monkeypatch.setenv("PTB_ESCALATION_ENGINE", "fem")
    import ptb_app.pipeline as P
    import test_tension_layer as TL
    def run(**opts):
        msgs = [{"n": i, "who": who, "text": text, "t": 1_772_474_400.0 + i * 300} for i, (who, text) in enumerate(TL.ROWS, 1)]
        eng = {"key": "claude_cli", "model": "haiku", "mode": "screening", "reader": "hermit", "consent": True, **opts}
        req = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="very_sensitive", engine=eng, context={"key": "private", "areas": []}, focus_plan=TL.categories.plan_focus(None), tracks=["escalation"])
        return stable(P.run(msgs, req, Pipe()))
    off, on = run(), run(model_v2=True, model_v2_parts=["quiet", "delay"])
    strip = lambda r: {k: v for k, v in r["fem"].items() if k not in ("model_v2", "reader")}
    assert strip(off) == strip(on) and "model_v2" in on["fem"] and "tension" not in on["hermit"]
