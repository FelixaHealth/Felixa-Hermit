"""The measuring tool of the disclosure reading (tests/disclosure_ai_eval.py): its counts, the intervals found by resampling whole chats, the agreement number, the pairing against the gold labels, and the stop rule of the plan.
Small made-up numbers only; no model is called (README, "Disclosure")."""
from __future__ import annotations
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import disclosure_ai_eval as E  # noqa: E402


def row(chat, gold, conf, how=None, set_="s", votes=None):
    return {"chat": chat, "set": set_, "author": "a", "n": 1, "gold": gold, "how": how, "votes": votes if votes is not None else (3 if gold else 0), "unsure": False, "answered_gold": False, "conf": conf, "text": "x"}


ROWS = [row("c1", True, 3, "said"), row("c1", True, 1, "hinted"), row("c1", False, 2), row("c1", False, 0), row("c2", True, 2, "hinted"), row("c2", False, 0), row("c2", False, 1), row("c2", False, 0)]


def test_the_counts_at_a_threshold():
    assert E.counts(ROWS, 2) == (2, 1, 1, 4) and E.counts(ROWS, 1) == (3, 2, 0, 3) and E.counts(ROWS, 3) == (1, 0, 2, 5)


def test_precision_recall_f1_and_the_false_alarms_per_100():
    m = E.metrics(ROWS, 2)
    assert (m["tp"], m["fp"], m["fn"], m["tn"]) == (2, 1, 1, 4)
    assert m["precision"] == pytest.approx(2 / 3) and m["recall"] == pytest.approx(2 / 3) and m["f1"] == pytest.approx(2 / 3) and m["fa100"] == pytest.approx(20.0)


def test_recall_is_given_for_tellings_said_plainly_and_for_hinted_ones():
    m = E.metrics(ROWS, 2)
    assert (m["n_said"], m["recall_said"], m["n_hinted"], m["recall_hinted"]) == (1, 1.0, 2, 0.5)


def test_nothing_to_divide_gives_none_and_never_an_error():
    m = E.metrics([row("c", False, 0)], 2)
    assert m["precision"] is None and m["recall"] is None and m["f1"] == 0.0 and m["recall_said"] is None and m["recall_hinted"] is None
    assert E.metrics([], 2)["fa100"] is None


def test_the_interval_comes_from_whole_chats_and_is_the_same_each_time():
    rows = [row("c%d" % i, g, c) for i in range(12) for g, c in ((True, 3), (True, 3), (False, 0), (False, 0), (True, 3 if i % 3 else 0))]
    a = E.bootstrap(rows, 2); b = E.bootstrap(rows, 2)
    assert a == b and a["chats"] == 12
    lo, hi = a["recall"]; assert 0 <= lo <= E.metrics(rows, 2)["recall"] <= hi <= 1 and lo < hi
    assert a["precision"] == (1.0, 1.0)                                                   # no false alarm in any chat


def test_one_chat_gives_a_point_not_a_range_and_a_chat_is_never_split():
    rows = [row("only", True, 3), row("only", True, 0), row("only", False, 0)]
    a = E.bootstrap(rows, 2, reps=200); assert a["recall"] == (0.5, 0.5) and a["chats"] == 1


def test_chats_of_two_sets_with_the_same_id_are_two_chats():
    rows = [row("c1", True, 3, set_="a"), row("c1", True, 3, set_="b")]
    assert E.bootstrap(rows, 2, reps=50)["chats"] == 2


def test_kappa_of_two_lists():
    assert E.kappa([(True, True), (False, False), (True, True), (False, False)]) == pytest.approx(1.0)
    assert E.kappa([(True, False), (False, True), (True, False), (False, True)]) == pytest.approx(-1.0)
    assert E.kappa([]) is None and E.kappa([(True, True), (True, True)]) is None


def test_the_floor_of_the_stop_rule_is_the_one_of_the_plan():
    assert E.FLOOR == 0.70


def test_load_adds_the_name_of_the_set_to_every_chat(tmp_path):
    p = tmp_path / "s.json"; p.write_text(json.dumps({"set": "mine", "chats": [{"id": "c1", "messages": []}, {"id": "c2", "messages": []}]}), encoding="utf-8")
    assert [c["set"] for c in E.load([str(p)])] == ["mine", "mine"]


def test_the_pairing_sets_the_moment_of_the_reading_against_the_labelers_and_the_stand_in():
    lines = [("Ann", "hello"), ("Bo", "hi"), ("Ann", "my dad is in hospital"), ("Bo", "oh no, that sounds awful"), ("Ann", "thanks"), ("Bo", "ok"), ("Ann", "see you")]
    chat = {"id": "c1", "set": "s", "messages": [{"n": i + 1, "who": w, "text": t, "gold_tells": i == 2, "answered_gold": i == 2, "replies_gold": [4] if i == 2 else [], "tracks_gold": ["empathy"] if i == 3 else []} for i, (w, t) in enumerate(lines)]}
    prepared = {"c1": E.prepare(chat)}; everything = set(range(1, 8))
    per = {"c1": {"read_d": everything, "conf_d": {3: 3}, "read_e": everything, "conf_e": {4: 3}}}
    s = E.gold_stats([chat], prepared, per, 2, 4, 3)[0]
    assert [m["outcome"] for m in s["sys"]] == ["answered"] and s["gold_direct"] == [True] and s["gold_rule"] == [True] and s["gold_groups"] == [[3]]
    per["c1"]["conf_e"] = {}                                                                 # the Empathy reading finds no caring message: the moment is not answered
    assert [m["outcome"] for m in E.gold_stats([chat], prepared, per, 2, 4, 3)[0]["sys"]] == ["none_within"]


def test_the_stop_rule_stops_when_either_lower_end_is_under_the_floor():
    assert E.gate_verdict(0.75, 0.59) is False and E.gate_verdict(0.59, 0.75) is False and E.gate_verdict(0.70, 0.70) is True and E.gate_verdict(0.9, 0.9) is True
    assert E.gate_verdict(None, 0.9) is False and E.gate_verdict(0.9, None) is False


def test_only_final2_and_final3_with_the_settings_of_the_module_and_no_failed_window_get_a_verdict():
    assert E.pre_registered(["final2", "final3"], 2, 30, 3, 0) is True
    for names in (["final3"], ["final2"], ["dev2", "dev3"], ["final2", "final3", "lang"]): assert E.pre_registered(names, 2, 30, 3, 0) is False, names
    assert E.pre_registered(["final2", "final3"], 1, 30, 3, 0) is False and E.pre_registered(["final2", "final3"], 2, 20, 3, 0) is False
    assert E.pre_registered(["final2", "final3"], 2, 30, 2, 0) is False and E.pre_registered(["final2", "final3"], 2, 30, 3, 1) is False


def test_the_gate_is_refused_with_another_wording_or_a_part_of_a_set():
    assert E.main(["nothing.json", "--gate", "--system-file", "x.txt"]) == 2 and E.main(["nothing.json", "--gate", "--limit-chats", "3"]) == 2


def test_a_model_is_looked_up_only_for_the_engine_that_is_used(monkeypatch):
    def boom(*_a, **_k): raise AssertionError("a local Ollama must not be asked")
    monkeypatch.setattr(E.callers, "ollama_models", boom)
    assert E.default_model("claude_cli") and E.default_model("anthropic") and E.default_model("openai")


def test_the_resamples_left_out_are_counted():
    rows = [row("only", True, 3), row("only", True, 0), row("other", False, 0), row("third", False, 0)]               # a resample of the two chats with nothing in them has no recall and no precision
    a = E.bootstrap(rows, 2, reps=300); assert a["dropped"] > 0 and a["chats"] == 3
    assert E.bootstrap([row("c%d" % i, True, 3) for i in range(5)], 2, reps=50)["dropped"] == 0


def test_a_chat_none_of_whose_windows_could_be_read_does_not_stop_the_report(capsys):
    E.pairing_report([{"chat": "c1", "set": "s", "sys": [], "gold_direct": [], "gold_rule": None, "gold_groups": []}], {}, 2)
    assert "moments the reading finds: 0" in capsys.readouterr().out


def test_the_saved_answers_hold_no_path_of_the_folder_they_were_made_in(tmp_path):
    import argparse
    a = argparse.Namespace(out=str(tmp_path / "x.json"), from_out=None, system_file="/some/where/else/w.txt", sets=["s.json"])
    E.save(a, "m", {"c1": {"read_d": {1, 2}, "conf_d": {1: 3}, "read_e": set(), "conf_e": {}, "failed": 0, "stats": {"kept": 1}}})
    d = json.loads((tmp_path / "x.json").read_text(encoding="utf-8"))
    assert d["args"]["out"] == "x.json" and d["args"]["system_file"] == "w.txt" and str(tmp_path) not in json.dumps(d) and d["chats"]["c1"]["stats"] == {"kept": 1} and d["chats"]["c1"]["read_d"] == [1, 2]
