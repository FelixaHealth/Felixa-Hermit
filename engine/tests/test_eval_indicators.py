"""The practice test of the T indicators (tests/eval_indicators.py): the made-up chats are well formed, every indicator has enough cases, and the runner scores a rules-only run (no model, no network)."""
import json

import eval_indicators as EI


def test_every_chat_has_6_to_14_messages_a_unique_id_and_a_one_line_reason():
    cases = EI.load("all"); ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids)) and len(cases) >= 150
    for c in cases:
        assert 6 <= len(c["lines"]) <= 14 and all(": " in l for l in c["lines"]), c["id"]
        assert c["role"] in ("positive", "negative", "baseline", "heldout") and "\n" not in c["reason"] and c["reason"], c["id"]
        assert all(1 <= n <= len(c["lines"]) for _, n in c["expected_codes"]) and all(1 <= n <= len(c["lines"]) for n, _ in c["expected_tense"]) and (c["expected_t"] is None or 1 <= c["expected_t"] <= len(c["lines"]))


def test_every_indicator_has_at_least_four_positives_four_negatives_and_two_baselines_and_the_heldout_set_is_apart():
    cases = EI.load("main")
    for code in EI.INDICATORS:
        mine = [c for c in cases if code in c["for"]]
        for role, need in (("positive", 4), ("negative", 4), ("baseline", 2)): assert sum(1 for c in mine if c["role"] == role) >= need, (code, role)
    held = EI.load("heldout"); assert len(held) >= 10 and not {c["id"] for c in held} & {c["id"] for c in cases}


def test_a_rules_only_run_scores_and_the_verdict_rule_is_80_percent_hits_and_one_false_alarm_per_four_negatives():
    cases = EI.load("main", ["ta10_p1", "ta10_p2", "ta10_p3", "ta10_p4", "ta10_n1", "ta10_n2", "ta10_n3", "ta10_n4", "ta10_n5", "ta10_b1"])
    runs = EI.run_all(cases, "fake", "fake", 2); assert all(not r.get("error") for r in runs.values())
    s = EI.score_run(cases, runs)["per"]["TA-10"]; assert s["positives"] == 4 and s["hits"] == 4 and s["false_alarms"] == 0
    assert EI.verdict({"positives": 4, "negatives": 4, "baselines": 2, "hits": 4, "false_alarms": 1}) == "PASSES" and EI.verdict({"positives": 4, "negatives": 4, "baselines": 2, "hits": 3, "false_alarms": 0}) == "FAILS"
    assert EI.verdict({"positives": 4, "negatives": 4, "baselines": 2, "hits": 4, "false_alarms": 2}) == "FAILS" and EI.verdict({"positives": 3, "negatives": 4, "baselines": 2, "hits": 3, "false_alarms": 0}) == "NOT ENOUGH CASES"
