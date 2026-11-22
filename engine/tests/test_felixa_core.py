"""FELIXA Core, escalation (docs/ESCALATION_CORE.md): the acceptance cases of the specification, on made-up messages."""
import ast, json
from pathlib import Path

from ptb_app.felixa_core import analyze

CORE = Path(__file__).resolve().parents[1] / "server" / "ptb_app" / "felixa_core"


def chat(rows, linked=True):
    """rows: (n, speaker, text). Times one minute apart; with `linked` every message answers the one before (explicit reply links)."""
    out = []
    for n, s, t in rows:
        m = {"n": n, "speaker": s, "text": t, "t": 1000.0 + 60 * n, "message_id": f"M{n}"}
        if linked and n > rows[0][0]: m["reply_to"] = f"M{n - 1}"
        out.append(m)
    return out


def c(n, codes, intensity=0, target=None, stance="endorsed", **kw):
    return {"n": n, "codes": codes, "intensity": intensity, "target": target, "stance": stance, "source": "rules", **kw}


SPEC = [(1, "A", "I disagree with the proposed plan."), (2, "B", "You are completely clueless."), (3, "A", "Please stop insulting me."), (4, "B", "You are clueless, and everyone should ignore you."),
        (5, "C", "I agree with B. Nobody should listen to A."), (6, "B", "I should not have insulted you. I will stop.")]
SPEC_C = [c(2, ["ESC-02"], 2, "A"), c(3, ["BND"], target="B"), c(4, ["ESC-02"], 2, "A"), c(5, ["ESC-10"], 1, "A"), c(6, ["ESC-14"])]


def test_the_specification_example():
    R = analyze(chat(SPEC), SPEC_C); e = R["episodes"][0]
    assert e["stage"] == "S3" and e["link_basis"] == "reply" and e["trajectory_supported"]
    ids = {p["id"]: p["status"] for p in e["predicates"]}
    assert ids == {"boundary_disregard": "supported", "collective_targeting": "candidate"}            # one more speaker is a candidate, not a supported pile-on
    assert e["roles"]["first_observed"] == "B" and e["roles"]["additional"] == ["C"] and e["roles"]["de_escalating"] == ["B"] and "First observed in this transcript" in e["roles"]["first_observed_note"]
    assert e["resolution"] == "repair_attempted"                                                    # a repair is not a resolution
    assert e["evidence_sufficiency"] == "sufficient_for_claim" and e["confidence_status"] == "unassessed" and e["confidence_value"] is None


def test_single_message_is_an_incident_not_a_trajectory():
    R = analyze(chat([(1, "B", "You are completely clueless.")]), [c(1, ["ESC-02"], 2, "A")])
    e = R["episodes"][0]
    assert e["stage"] == "S2" and not e["trajectory_supported"] and e["claim_scope"] == "message" and e["predicates"] == []
    f = R["findings"][0]; assert f["type"] == "incident" and "not an escalating trajectory" in f["note"] and f["claim_scope"] == "message"


def test_two_messages_refusal_then_pressure_when_linked_and_a_defensive_refusal_is_not_flagged():
    rows = [(1, "B", "Send me the file now."), (2, "A", "No, I can't do that today."), (3, "B", "Send it now or else.")]
    R = analyze(chat(rows), [c(1, ["ESC-04"], 2, "A", stance="unknown"), c(2, ["BND"], target="B"), c(3, ["ESC-04"], 2, "A")])
    assert [p["id"] for p in R["episodes"][0]["predicates"]] == ["pressure_after_refusal"]
    R2 = analyze(chat(rows[:2]), [c(2, ["BND"], target="B")])                                      # only the refusal: nothing harmful is attributed
    assert R2["episodes"][0]["stage"] == "S0" and R2["findings"] == [] and R2["events"][0]["kind"] == "boundary" and R2["events"][0]["intensity"] == 0


def test_quoted_or_negated_material_gets_no_harm_and_no_role():
    rows = [(1, "A", 'He said "you are clueless" to me.'), (2, "B", "I would never say you are clueless.")]
    R = analyze(chat(rows), [c(1, ["ESC-02"], 2, "B", stance="reported"), c(2, ["ESC-02"], 2, "A", stance="negated")])
    assert all(e["evidence_status"] == "uncertain" and e["intensity"] is None for e in R["events"])
    e = R["episodes"][0]; assert e["roles"]["first_observed"] is None and e["stage"] == "S0" and R["summary"]["incidents"] == 0 and R["summary"]["uncertain"] == 2


def test_intensity_rise_needs_the_same_speaker_and_target_and_a_stronger_later_message():
    rows = [(1, "B", "That is a weak plan."), (2, "A", "I see."), (3, "B", "You are pathetic.")]
    R = analyze(chat(rows), [c(1, ["ESC-01"], 1, "A"), c(3, ["ESC-02"], 2, "A")])
    assert [p["id"] for p in R["episodes"][0]["predicates"]] == ["intensity_rise"] and R["episodes"][0]["stage"] == "S3"
    other = analyze(chat(rows), [c(1, ["ESC-01"], 1, "A"), c(3, ["ESC-02"], 2, "C")])               # another target: no rise
    assert other["episodes"][0]["predicates"] == [] and other["episodes"][0]["stage"] == "S2"
    same = analyze(chat(rows), [c(1, ["ESC-02"], 2, "A"), c(3, ["ESC-02"], 2, "A")])                # equal: no rise
    assert same["episodes"][0]["predicates"] == []


def test_reciprocal_hostility_names_who_was_first_seen_and_whether_the_reply_may_be_defensive():
    rows = [(1, "B", "You are clueless."), (2, "A", "Stop it."), (3, "A", "You are the clueless one."), (4, "B", "Whatever.")]
    R = analyze(chat(rows), [c(1, ["ESC-02"], 2, "A"), c(2, ["BND"], target="B"), c(3, ["ESC-02"], 2, "B")])
    p = next(x for x in R["episodes"][0]["predicates"] if x["id"] == "reciprocal_hostility")
    assert p["first_observed"] == "B" and p["response_possibly_defensive"] is True and R["episodes"][0]["roles"]["responding"] == ["A"]


def test_collective_targeting_needs_two_more_speakers_to_be_supported():
    rows = [(1, "B", "You are clueless."), (2, "C", "Agreed, ignore A."), (3, "D", "A is useless.")]
    R = analyze(chat(rows), [c(1, ["ESC-02"], 2, "A"), c(2, ["ESC-02"], 1, "A"), c(3, ["ESC-02"], 2, "A")])
    p = next(x for x in R["episodes"][0]["predicates"] if x["id"] == "collective_targeting")
    assert p["status"] == "supported" and p["additional_speakers"] == ["C", "D"] and R["episodes"][0]["stage"] == "S3"


def test_frequency_windows_count_distinct_incidents_and_a_repeat_is_counted_once():
    rows = [(i, "A" if i % 2 else "B", "ok") for i in range(1, 7)] + [(7, "B", "You fool."), (8, "A", "no"), (9, "B", "You are useless."), (10, "A", "no"), (11, "B", "Pathetic."), (12, "A", "no")]
    cands = [c(7, ["ESC-02"], 2, "A"), c(9, ["ESC-02"], 2, "A"), c(11, ["ESC-02"], 2, "A")]
    R = analyze(chat(rows, linked=False), cands)
    assert "frequency_rise" in [p["id"] for p in R["episodes"][0]["predicates"]]
    same = [(i, "A" if i % 2 else "B", "ok") for i in range(1, 7)] + [(7, "B", "You fool."), (8, "A", "no"), (9, "B", "You fool."), (10, "A", "no"), (11, "B", "You fool."), (12, "A", "no")]
    R2 = analyze(chat(same, linked=False), cands)                                                  # the same words three times are one incident
    assert R2["summary"]["incidents"] == 1 and "frequency_rise" not in [p["id"] for p in R2["episodes"][0]["predicates"]]
    assert any(e["repeat_of"] for e in R2["events"])


def test_intensity_is_not_urgency_and_not_stage():
    R = analyze(chat([(1, "B", "I will hurt you.")]), [c(1, ["ESC-06"], 3, "A", safety=True)])
    e = R["events"][0]; ep = R["episodes"][0]
    assert e["intensity"] == 3 and e["urgency"] == "priority_safety_review" and ep["stage"] == "S2" and not ep["trajectory_supported"]
    assert R["safety_queue"] == [{"message_id": "M1", "n": 1, "episode_id": "E001"}] and "text" not in R["safety_queue"][0]            # ids only
    mild = analyze(chat([(1, "B", "That plan is weak.")]), [c(1, ["ESC-01"], 1, "A")])
    assert mild["events"][0]["urgency"] == "routine" and mild["episodes"][0]["stage"] == "S1" and mild["safety_queue"] == []


def test_no_resolution_without_evidence_and_silence_is_not_resolution():
    rows = [(1, "B", "You are clueless."), (2, "A", "Stop.")]
    R = analyze(chat(rows), [c(1, ["ESC-02"], 2, "A"), c(2, ["BND"], target="B")])
    assert R["episodes"][0]["resolution"] == "unresolved"
    R2 = analyze(chat(rows + [(3, "B", "Sorry.")]), [c(1, ["ESC-02"], 2, "A"), c(2, ["BND"], target="B"), c(3, ["ESC-14"])])
    assert R2["episodes"][0]["resolution"] == "repair_attempted"


def test_candidates_for_one_message_are_one_incident_with_every_source_kept():
    R = analyze(chat([(1, "B", "You are a useless fool!!!")]), [c(1, ["ESC-02"], 2, "A", source="rules"), c(1, ["ESC-05"], 2, "A", source="ai"), c(1, ["ESC-02"], 1, "A", source="flag")])
    assert len(R["events"]) == 1 and R["events"][0]["codes"] == ["ESC-02", "ESC-05"] and {s["source"] for s in R["events"][0]["sources"]} == {"rules", "ai", "flag"} and R["events"][0]["intensity"] == 2


def test_a_model_cannot_add_a_code_or_a_message():
    R = analyze(chat([(1, "B", "You are clueless.")]), [c(99, ["ESC-02"], 2), c(1, ["ESC-99", "NONSENSE"], 3), c(1, ["ESC-02", "ESC-99"], 5, "A")])
    assert [e["codes"] for e in R["events"]] == [["ESC-02"]] and R["events"][0]["intensity"] == 3 and any("left out" in n for n in R["notes"])           # intensity never above 3


def test_floors_of_the_codes_and_the_reading_of_a_quote():
    R = analyze(chat([(1, "B", "Honestly, you are clueless and everyone knows it.")]), [c(1, ["ESC-02"], 0, "A", span=[10, 26])])
    e = R["events"][0]; assert e["intensity"] == 2 and e["quote"] == "you are clueless" and e["evidence_status"] == "supported"


def test_without_links_the_exchange_is_grouped_by_time_and_the_page_is_told():
    R = analyze(chat(SPEC, linked=False), SPEC_C); e = R["episodes"][0]
    assert e["link_basis"] == "time" and e["evidence_sufficiency"] == "limited" and any("time and order" in n for n in R["notes"]) and e["trajectory_supported"]
    far = chat([(1, "A", "hello"), (2, "B", "hello")], linked=False); far[1]["t"] += 10 * 3600
    assert len(analyze(far, [])["episodes"]) == 2                                                    # ten hours of silence: two episodes
    th = chat([(1, "A", "x"), (2, "B", "y"), (3, "A", "z")], linked=False)
    for m, t in zip(th, ("T1", "T2", "T1")): m["thread_id"] = t
    ep = analyze(th, [])["episodes"]; assert [e["ns"] for e in ep] == [[1, 3], [2]] and ep[0]["link_basis"] == "thread"      # two threads in time order stay two exchanges


def test_nothing_is_invented_when_data_is_missing():
    R = analyze([{"n": 1, "speaker": "A", "text": "hi"}, {"n": 2, "speaker": "B", "text": "you are clueless"}], [c(2, ["ESC-02"], 2)])
    e = R["events"][0]; assert e["t"] is None and e["message_id"] == "M2" and e["target"] == "A" and e["target_basis"] == "previous_speaker"
    assert any("no times" in n for n in R["notes"]) and "a target was guessed" in R["episodes"][0]["confidence_basis"] and R["episodes"][0]["evidence_sufficiency"] == "limited"


def test_the_same_input_gives_the_same_output_and_it_is_plain_data():
    a = json.dumps(analyze(chat(SPEC), SPEC_C), sort_keys=True); b = json.dumps(analyze(chat(SPEC), SPEC_C), sort_keys=True)
    assert a == b


def test_the_core_imports_nothing_from_the_app_and_never_calls_a_model_or_the_network():
    for f in CORE.glob("*.py"):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom): assert (node.level == 1 and (node.module or "") in ("", "definitions", "episodes", "predicates", "verify", "analyze")) or node.module in ("__future__", "typing"), (f.name, node.module, node.level)
            if isinstance(node, ast.Import): assert all(a.name in ("json", "re", "math") for a in node.names), (f.name, [a.name for a in node.names])


def test_messages_set_aside_for_safety_are_named_by_id_only_and_get_no_finding():
    rows = [(1, "A", "Some days I do not see the point."), (2, "B", "I am here for you.")]
    R = analyze(chat(rows), [c(2, ["ESC-14"])], {"safety_ns": [1]})
    assert R["safety_queue"] == [{"message_id": "M1", "n": 1, "episode_id": "E001"}] and R["episodes"][0]["urgency"] == "priority_safety_review"
    assert R["summary"]["incidents"] == 0 and all(e["n"] != 1 for e in R["events"])                      # it is not an escalation finding: it is the safety process's


def test_toxic_messages_come_with_what_led_up_to_them_and_where_the_escalation_started():
    rows = [(1, "A", "I disagree with the plan."), (2, "B", "That plan is weak, nobody asked."), (3, "A", "Please stop, I disagree."), (4, "B", "You are completely clueless."), (5, "B", "YOU ARE USELESS!!!")]
    R = analyze(chat(rows), [c(2, ["ESC-01"], 1, "A"), c(3, ["BND"], target="B"), c(4, ["ESC-02"], 2, "A"), c(5, ["ESC-02"], 2, "A", tags=["aggression"])])
    T = R["toxic"]; assert T["summary"]["count"] == 2 and T["summary"]["by_tag"] == {"insult": 2, "aggression": 1} and T["summary"]["built_up"] == 2 and T["summary"]["sudden"] == 0
    first = T["incidents"][0]
    assert first["n"] == 4 and first["kind"] == "built_up" and first["start_n"] == 2 and [s["n"] for s in first["steps"]] == [2, 3] and [s["stage"] for s in first["steps"]] == ["S1", "S1"]
    assert [p["id"] for p in first["predicates_before"]] == [] and first["finding_status"] == "provisional" and first["confidence_status"] == "unassessed"
    ep = R["episodes"][0]; assert ep["escalation_start"]["n"] == 2 and R["escalation_starts"] == [dict(ep["escalation_start"], episode_id="E001", stage=ep["stage"])]
    sudden = analyze(chat([(1, "A", "hello"), (2, "B", "You are completely clueless.")]), [c(2, ["ESC-02"], 2, "A")])
    assert sudden["toxic"]["incidents"][0]["kind"] == "sudden" and sudden["toxic"]["incidents"][0]["start_n"] == 2 and sudden["toxic"]["incidents"][0]["steps"] == []          # nothing earlier: no build-up is invented


def test_identity_hostility_is_a_tag_and_a_made_up_tag_is_dropped_and_a_quote_is_not_toxic():
    R = analyze(chat([(1, "A", "hello"), (2, "B", "text")]), [c(2, ["ESC-02"], 3, "A", tags=["identity", "identity:homophobic", "identity:nonsense", "bogus"])])
    assert R["events"][0]["tags"] == ["insult", "identity", "identity:homophobic"] and R["toxic"]["summary"]["identity"] == {"homophobic": 1}
    Q = analyze(chat([(1, "A", "hello"), (2, "B", "text")]), [c(2, ["ESC-02"], 3, "A", stance="reported", tags=["identity", "identity:racist"])])
    assert Q["toxic"]["incidents"] == [] and Q["events"][0]["evidence_status"] == "uncertain"              # a report of such words is not the speaker's own conduct
    none = analyze(chat([(1, "A", "hello"), (2, "B", "hi")]), [])
    assert none["toxic"]["incidents"] == [] and none["escalation_starts"] == []


# ---- de-escalation: the green flags, the level after each marked message, resolved and in how many steps -------------------------------------------------------------------------------------------------
def test_an_exchange_that_ends_on_calming_messages_is_resolved_and_says_in_how_many_steps():
    rows = [(1, "A", "You are completely clueless."), (2, "B", "You are worse."), (3, "A", "You are an idiot and everyone knows it."), (4, "B", "I should not have said that. I am sorry."), (5, "A", "I hear you."), (6, "B", "Fine, let us start again.")]
    cands = [c(1, ["ESC-02"], 2, "B"), c(2, ["ESC-02"], 2, "A"), c(3, ["ESC-02"], 3, "B"), c(4, ["ESC-14"], tags=["owning"]), c(5, ["ESC-14"], tags=["listening"]), c(6, ["ESC-14"], tags=["restart"])]
    R = analyze(chat(rows), cands); d = R["episodes"][0]["deescalation"]
    assert d["state"] == "resolved" and d["resolved"] and d["peak_level"] == 3 and d["peak_n"] == 3 and d["resolved_n"] == 6 and d["steps"] == 3
    assert [x["level"] for x in d["levels"]] == [2, 2, 3, 2, 1, 0]
    assert [g["n"] for g in d["green_flags"]] == [4, 5, 6] and [g["tag"] for g in d["green_flags"]] == ["owning", "listening", "restart"] and [g["level_after"] for g in d["green_flags"]] == [2, 1, 0]
    assert [g["n"] for g in R["green_flags"]] == [4, 5, 6] and R["summary"]["resolved"] == 1 and R["summary"]["cooling"] == 0 and R["summary"]["green_flags"] == 3


def test_an_exchange_that_cools_but_not_all_the_way_is_cooling_and_one_with_no_repair_is_none():
    rows = [(1, "A", "You are an idiot."), (2, "B", "You are an idiot too."), (3, "A", "I should not have said that.")]
    R = analyze(chat(rows), [c(1, ["ESC-02"], 3, "B"), c(2, ["ESC-02"], 3, "A"), c(3, ["ESC-14"], tags=["owning"])])
    d = R["episodes"][0]["deescalation"]; assert d["state"] == "cooling" and not d["resolved"] and d["steps"] is None and d["levels"][-1]["level"] == 2
    R = analyze(chat(rows[:2]), [c(1, ["ESC-02"], 2, "B"), c(2, ["ESC-02"], 2, "A")]); assert R["episodes"][0]["deescalation"]["state"] == "none" and R["green_flags"] == []


def test_a_repair_before_any_hostile_message_is_not_a_green_flag_and_a_new_insult_after_it_is_not_resolved():
    rows = [(1, "A", "I am sorry I was late."), (2, "B", "You are an idiot."), (3, "A", "I should not have said that."), (4, "B", "You are an idiot again.")]
    R = analyze(chat(rows), [c(1, ["ESC-14"], tags=["apology"]), c(2, ["ESC-02"], 2, "A"), c(3, ["ESC-14"], tags=["owning"]), c(4, ["ESC-02"], 2, "A")])
    d = R["episodes"][0]["deescalation"]; assert [g["n"] for g in d["green_flags"]] == [3] and d["state"] == "attempted" and not d["resolved"]


def test_reciprocal_hostility_needs_one_side_of_strength_two_so_a_taunt_answered_by_a_dismissal_stays_at_emerging_tension():
    rows = [(1, "B", "Must be nice to have so much time."), (2, "A", "That is not the point.")]
    mild = analyze(chat(rows), [c(1, ["ESC-03"], 1, "A"), c(2, ["ESC-01"], 1, "B")])
    e = mild["episodes"][0]
    assert not [x for x in e["predicates"] if x["id"] == "reciprocal_hostility"] and e["stage"] == "S1"
    strong = analyze(chat(rows), [c(1, ["ESC-03"], 1, "A"), c(2, ["ESC-02"], 2, "B")])
    assert any(x["id"] == "reciprocal_hostility" for x in strong["episodes"][0]["predicates"]) and strong["episodes"][0]["stage"] == "S3"
    later = analyze(chat([(1, "B", "x"), (2, "A", "y"), (3, "A", "z")]), [c(1, ["ESC-03"], 1, "A"), c(2, ["ESC-01"], 1, "B"), c(3, ["ESC-02"], 2, "B")])           # a later, stronger answer counts
    assert any(x["id"] == "reciprocal_hostility" and x["at_n"] == 3 for x in later["episodes"][0]["predicates"])


# ---- review of round 4 (reviewer D): the reciprocal rule on every combination of strengths ------------------------------------------------------------------------------------------------------------

import pytest


def _preds(rows, cands):
    R = analyze(chat(rows), cands); e = R["episodes"][0]
    return {p["id"] for p in e["predicates"]}, e["stage"]


@pytest.mark.parametrize("a,b,reciprocal,stage", [(1, 1, False, "S1"), (1, 2, True, "S3"), (2, 1, True, "S3"), (2, 2, True, "S3"), (1, 3, True, "S3"), (3, 1, True, "S3")])
def test_reciprocal_hostility_on_every_pair_of_strengths(a, b, reciprocal, stage):
    code = lambda i: ["ESC-03"] if i == 1 else ["ESC-02"] if i == 2 else ["ESC-06"]
    ids, st = _preds([(1, "A", "x"), (2, "B", "y")], [c(1, code(a), a, "B"), c(2, code(b), b, "A")])
    assert ("reciprocal_hostility" in ids) is reciprocal and st == stage, (ids, st)


def test_a_long_tit_for_tat_of_taunts_stays_emerging_tension_but_one_stronger_answer_anywhere_makes_it_a_conflict():
    rows = [(i, "AB"[i % 2], f"text {i}") for i in range(1, 7)]                                          # (the same words said again by the same person count once)
    weak = [c(i, ["ESC-03"], 1, "BA"[i % 2]) for i in range(1, 7)]
    ids, st = _preds(rows, weak); assert "reciprocal_hostility" not in ids and st == "S1"                       # six taunts, three each way: friction, by the rule
    strong = weak[:3] + [c(4, ["ESC-02"], 2, "B")] + weak[4:]                                           # (message 4 is A's)
    ids, st = _preds(rows, strong); assert "reciprocal_hostility" in ids and st == "S3"


def test_three_speakers_in_a_circle_of_weak_taunts_is_not_reciprocal_and_a_strong_one_in_the_circle_is_not_either():
    rows = [(1, "A", "x"), (2, "B", "y"), (3, "C", "z")]
    ids, st = _preds(rows, [c(1, ["ESC-03"], 1, "B"), c(2, ["ESC-03"], 1, "C"), c(3, ["ESC-03"], 1, "A")]); assert "reciprocal_hostility" not in ids and st == "S1"
    ids, st = _preds(rows, [c(1, ["ESC-03"], 1, "B"), c(2, ["ESC-02"], 2, "C"), c(3, ["ESC-03"], 1, "A")]); assert "reciprocal_hostility" not in ids and st == "S2"          # nobody answers the person who spoke to them: a cycle is not "both ways"


def test_a_repair_between_two_weak_taunts_and_then_a_strong_answer_is_still_read():
    rows = [(1, "A", "x"), (2, "B", "y"), (3, "B", "z"), (4, "A", "w")]
    ids, st = _preds(rows, [c(1, ["ESC-03"], 1, "B"), c(2, ["ESC-14"], 0, tags=["apology"]), c(3, ["ESC-03"], 1, "A"), c(4, ["ESC-02"], 2, "B")])
    assert st == "S3" and ids >= {"intensity_rise"}                                                            # A: 1 then 2 at the same target (the rise), whatever the reciprocal rule says


def test_no_supported_reciprocal_predicate_rests_on_two_weak_events_and_nothing_else_is_decided_by_the_new_rule():
    import random
    rng = random.Random(7); codes = [["ESC-01"], ["ESC-02"], ["ESC-03"], ["ESC-04"], ["ESC-10"], ["ESC-05"], ["BND"], ["ESC-14"]]
    for _ in range(400):
        sp = "ABC"[:rng.choice([2, 3])]; rows = [(n, rng.choice(sp), "t") for n in range(1, rng.randint(3, 9))]
        cs = [c(n, rng.choice(codes), rng.choice([1, 1, 2, 3]), rng.choice([x for x in sp if x != s]), "endorsed") for n, s, _ in rows if rng.random() < 0.8]
        R = analyze(chat(rows), cs); by = {e["n"]: e for e in R["events"]}
        for ep in R["episodes"]:
            for p in ep["predicates"]:
                if p["id"] == "reciprocal_hostility" and p["status"] == "supported": assert max(by[n]["intensity"] or 0 for n in p["event_ns"]) >= 2, (rows, cs, p)


def test_the_stance_of_a_harm_is_read_from_the_candidates_that_name_harm_not_from_a_limit_or_an_apology_in_the_same_message():
    rows = [(1, "A", "Look at my cat in the box"), (2, "B", "Stop it \U0001F970")]
    banter = analyze(chat(rows), [c(2, ["BND"]), c(2, ["ESC-02"], 1, "A", stance="humour", source="flag", source_ref="M05")])           # the stop request is endorsed and the engine's flag on the same message is banter
    e = [x for x in banter["events"] if x["n"] == 2][0]
    assert e["stance"] == "humour" and e["evidence_status"] == "uncertain" and e["intensity"] is None and banter["episodes"][0]["stage"] == "S0"
    meant = analyze(chat(rows), [c(2, ["BND"]), c(2, ["ESC-02"], 1, "A", source="flag", source_ref="M05")])
    e = [x for x in meant["events"] if x["n"] == 2][0]
    assert e["stance"] == "endorsed" and e["evidence_status"] == "supported" and meant["episodes"][0]["stage"] in ("S1", "S2")
    alone = analyze(chat(rows), [c(2, ["BND"])])
    assert [x for x in alone["events"] if x["n"] == 2][0]["kind"] == "boundary" and alone["episodes"][0]["stage"] == "S0"


def test_a_message_the_application_marks_as_mild_counts_for_the_first_stage_and_for_no_trajectory():
    rows = [(1, "A", "Did you send it?"), (2, "B", "lol you idiot"), (3, "A", "stop it lol"), (4, "B", "lol you're trash"), (5, "A", "ok")]
    cands = [c(2, ["ESC-03"], 1, "A"), c(3, ["BND"], target="B"), c(4, ["ESC-03"], 1, "A")]
    plain = analyze(chat(rows), cands)["episodes"][0]
    assert plain["stage"] == "S3" and [p["id"] for p in plain["predicates"]] == ["boundary_disregard"]                    # as before: the Core knows nothing about banter
    mild = analyze(chat(rows), cands, {"mild_ns": [2, 4]})["episodes"][0]
    assert mild["stage"] == "S1" and mild["predicates"] == [] and mild["max_intensity"] == 1                                       # the application said they are mild: a first stage, no boundary that was disregarded
    assert analyze(chat(rows), cands, {"mild_ns": []})["episodes"] == analyze(chat(rows), cands)["episodes"]
    real = analyze(chat(rows), [c(2, ["ESC-03"], 1, "A"), c(3, ["BND"], target="B"), c(4, ["ESC-02"], 2, "A")], {"mild_ns": [2]})["episodes"][0]
    assert real["stage"] == "S2" and real["predicates"] == []                                                                         # a message that is not mild is an incident: here the attack alone is the stage
