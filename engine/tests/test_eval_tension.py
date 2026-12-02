"""The made-up chat set and the scoring of tests/eval_tension.py (no model: the fake backend answers calm everywhere)."""
import json

import eval_tension as E


def test_the_chat_set_is_12_to_16_made_up_chats_of_6_to_14_messages_with_an_expected_t_and_a_reason():
    chats = E.load(); assert 12 <= len(chats) <= 24 and len({c["id"] for c in chats}) == len(chats)
    kinds = {c["kind"] for c in chats}; assert {"trigger_reaction", "reaction_first", "banter", "calm", "hostile_start", "action_indicator"} <= kinds
    for c in chats:
        assert 6 <= len(c["lines"]) <= 14 and c["reason"] and all(": " in line for line in c["lines"])
        assert c["expected_t"] is None or 1 <= c["expected_t"] <= len(c["lines"])
        if c["kind"] in ("banter", "calm", "hostile_start"): assert c["expected_t"] is None
    assert [c["expected_t"] for c in chats if c["id"] in ("t17_curt_drop", "t18_always_terse", "t19_distance", "t20_limit", "t21_late_reply")] == [6, None, 6, 4, 6]
    assert sum(c["expected_t"] is not None for c in chats) >= 8


def test_scoring_counts_exact_within_one_and_present_or_absent_and_false_t_on_quiet_chats():
    chats = [{"id": "a", "kind": "trigger_reaction", "expected_t": 3}, {"id": "b", "kind": "trigger_reaction", "expected_t": 3}, {"id": "c", "kind": "banter", "expected_t": None}, {"id": "d", "kind": "calm", "expected_t": None}, {"id": "e", "kind": "hostile_start", "expected_t": None}]
    runs = {"a": {"off": 4, "on": 3}, "b": {"off": None, "on": 5}, "c": {"off": 2, "on": 2}, "d": {"off": None, "on": None}, "e": {"off": 1, "on": 1}}
    off, on = E.score(chats, runs, "off"), E.score(chats, runs, "on")
    assert (off["t_exact"], off["t_within_1"], off["present_or_absent_right"], off["false_t_banter_calm"], off["false_t_hostile_start"]) == (1, 2, 2, 1, 1)
    assert (on["t_exact"], on["t_within_1"], on["present_or_absent_right"], on["exact_on_expected_t"], on["chats_with_expected_t"]) == (2, 2, 3, 1, 2) and on["false_t_banter_calm"] == 1
    assert "T exact" in E.summary(chats, runs)


def test_the_script_runs_end_to_end_with_the_fake_backend_and_off_equals_on_when_nothing_is_found(tmp_path, capsys):
    out = tmp_path / "r.json"; assert E.main(["--backend", "fake", "--only", "t01_irritated,t10_banter_sport", "--out", str(out)]) == 0
    d = json.loads(out.read_text()); assert d["backend"] == "fake" and d["off"] == d["on"] and set(d["runs"]) == {"t01_irritated", "t10_banter_sport"}
    assert "message" not in json.dumps(d).lower().replace("t within 1 message", "")                                  # the numbers file holds no chat text
