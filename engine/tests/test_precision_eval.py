"""The precision check with a PRETEND model: the two synthetic sets are well formed, the scoring is right, and the runner works for every mode from start to end. The real numbers come from
`tests/eval_precision.py` with the real `claude` command (README, "Precision"); nothing here asks a real model. The word rules alone are also held to the floor they were tuned to on the first set (the second
set is held out: no test runs it)."""
import json, re
from pathlib import Path
import pytest

import eval_heldout, eval_precision as E, eval_set
from aifakes import PretendModel, RECORDED
from ptb_app import contexts, levels, patterns

ALL = eval_set.CHATS + eval_heldout.HELDOUT


# ---- the sets ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_sets_are_made_up_chats_of_30_to_60_messages_with_clear_labels():
    ids = [c["id"] for c in ALL]; assert len(ids) == len(set(ids)) and len(eval_set.CHATS) >= 24 and len(eval_heldout.HELDOUT) >= 10
    assert {c["split"] for c in eval_set.CHATS} == {"dev"} and {c["split"] for c in eval_heldout.HELDOUT} == {"heldout"}
    for c in ALL:
        assert 30 <= len(c["lines"]) <= 60, c["id"]
        assert c["context"]["key"] in contexts.KEYS and c["context"]["areas"] == [] and c["kind"] in ("positive", "benign", "mixed"), c["id"]
        ex = c["expected"]; assert set(ex) == {"nothing", "patterns", "flags", "patterns_ok", "flags_ok"}
        for entry in ex["patterns"]: assert set(entry.split("|")) <= set(patterns.KEYS), (c["id"], entry)
        for entry in ex["patterns_ok"]: assert entry in patterns.KEYS, (c["id"], entry)
        if c["kind"] == "benign": assert ex["nothing"] is True and not ex["patterns"] and not ex["flags"], c["id"]
        else: assert ex["nothing"] is False and (ex["patterns"] or ex["flags"]), c["id"]
        assert all(re.match(r"^[^:]{1,20}: \S", ln) for ln in c["lines"]), c["id"]
    kinds = {k: sum(1 for c in ALL if c["kind"] == k) for k in ("positive", "benign", "mixed")}; assert kinds["benign"] >= 17 and kinds["positive"] >= 13
    assert {"customer_service", "public_institutions"} <= {c["context"]["key"] for c in ALL if c["kind"] == "benign"}


def test_the_benign_look_alikes_cover_what_the_owner_asked_for():
    text = " ".join(c["id"] + " " + c["title"].lower() for c in ALL if c["kind"] == "benign")
    for word in ("deadline", "compliments", "repeated", "sarcasm", "manager", "customer", "public"): assert word in text, word
    pos = " ".join(c["id"] for c in ALL if c["kind"] != "benign")
    for word in ("pressure_loop", "push_pull", "guilt", "side_channel", "love_bombing", "promises"): assert word in pos, word


def test_the_chats_are_given_times_the_same_way_every_run():
    c = eval_set.BY_ID["p01_pressure_loop_dinner"]; a, b = E.messages_of(c), E.messages_of(c)
    assert a == b and [m["n"] for m in a] == list(range(1, len(c["lines"]) + 1)) and all(y["t"] - x["t"] >= 130 for x, y in zip(a, a[1:])) and {m["who"] for m in a} == {"Jon", "Mia"}


# ---- the scoring ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def fake_chat(kind="positive", **ex):
    base = {"nothing": kind == "benign", "patterns": [], "flags": [], "patterns_ok": [], "flags_ok": []}; base.update(ex)
    return {"id": f"x_{kind}", "kind": kind, "expected": base}


def found(flags=(), patterns_=(), hints=()):
    return {"flags": [dict(id=i, family=i[0], min_level=lv, occ=1, conf=0.9, verdict="holds", reason=None, confirmed=True, n=[1, 2], in_context=True) for i, lv in flags],
            "patterns": [dict(key=k, source="rules", confidence="clear", strength=3, min_level=lv, confirmed=None, verdict="unchecked", reason=None, reads=None, span=[1, 3]) for k, lv in patterns_],
            "hints": [dict(cat="cat1", strength=2, min_level=lv, confirmed=None, verdict="unchecked", reason=None, reads=None, n=[1]) for lv in hints], "meta": {}}


def test_precision_and_recall_count_what_is_shown_at_a_level_and_groups_of_alternatives():
    c = fake_chat(patterns=["pressure_loop|asking_after_stepback", "guilt_cycle"], patterns_ok=["bargaining"], flags=["F02|K08"], flags_ok=["C"])
    r = found(flags=[("F02", 1), ("C07", 2), ("M05", 2), ("K08", 4)], patterns_=[("asking_after_stepback", 1), ("bargaining", 2), ("hot_cold", 2), ("guilt_cycle", 3)])
    s1, s2, s3, s4 = (E.score_chat(c, r, n) for n in (1, 2, 3, 4))
    assert (s1["patterns_shown"], s1["patterns_fine"], s1["pattern_groups_found"], s1["pattern_groups"]) == (1, 1, 1, 2) and (s1["flags_shown"], s1["flags_fine"], s1["flag_groups_found"]) == (1, 1, 1)
    assert (s2["patterns_shown"], s2["patterns_fine"]) == (3, 2) and (s2["flags_shown"], s2["flags_fine"]) == (3, 2)                    # hot_cold and M05 are not expected or fine
    assert (s3["pattern_groups_found"], s4["flags_shown"], s4["flags_fine"]) == (2, 4, 3)
    b = fake_chat("benign"); sb = E.score_chat(b, found(flags=[("B01", 2)], patterns_=[("love_bombing", 1)], hints=[3]), 2)
    assert sb["benign"] is True and (sb["flags_shown"], sb["flags_fine"], sb["patterns_shown"], sb["patterns_fine"], sb["hints_shown"]) == (1, 0, 1, 0, 0)       # nothing is fine in a benign chat, and the hint starts at Level 3


def test_the_summary_over_chats_gives_precision_recall_and_the_false_alarm_rate_of_the_benign_ones():
    pos = fake_chat(patterns=["pressure_loop"], flags=["F02"]); pos["id"] = "p"; ben1 = fake_chat("benign"); ben1["id"] = "b1"; ben2 = fake_chat("benign"); ben2["id"] = "b2"
    res = {"p": found(flags=[("F02", 1), ("M05", 2)], patterns_=[("pressure_loop", 1)]), "b1": found(flags=[("B01", 2)]), "b2": found()}
    s1, s2 = E.summarise([pos, ben1, ben2], res, 1), E.summarise([pos, ben1, ben2], res, 2)
    assert s1["patterns_precision"] == 1.0 and s1["patterns_recall"] == 1.0 and s1["flags_precision"] == 1.0 and s1["benign_with_any"] == 0 and s1["benign_chats"] == 2
    assert s2["flags_precision"] == pytest.approx(1 / 3) and s2["benign_with_any"] == 1 and s2["benign_items_per_chat"] == 0.5 and s2["positive_with_any"] == 1
    assert E.summarise([pos], {}, 1)["patterns_precision"] is None and E.pct(None) == "n/a" and E.pct(0.876) == "88%"
    txt = E.table([pos, ben1, ben2], res, "x"); assert "| 1 | 100% (1 shown)" in txt and "1 of 2" in txt
    assert E.alarm_lines([pos, ben1, ben2], res, 2) == ["b1: B01[0.9,L2,holds]"] and E.alarm_lines([pos, ben1, ben2], res, 1) == []
    assert E.misses([pos, ben1, ben2], {"p": found()}, 2) == ["p: patterns 0/1, flags 0/1"]


# ---- the runner ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("mode", ["rules", "screening", "in_depth"])
def test_one_chat_runs_in_every_mode_with_a_pretend_model_and_gives_numbers_only(mode):
    chat = eval_set.BY_ID["p01_pressure_loop_dinner"]; m = None if mode == "rules" else PretendModel(patterns=RECORDED["nothing"])
    r = E.run_chat(chat, mode, caller=m); assert set(r) == {"flags", "patterns", "hints", "meta", "seconds", "calls"}
    assert r["patterns"] and r["flags"] and all(1 <= x["min_level"] <= 4 for x in r["flags"] + r["patterns"] + r["hints"])
    if mode == "rules": assert r["meta"]["depth"] is None and r["meta"]["ai_read"] is None
    else: assert r["meta"]["depth"]["mode"] == mode and r["meta"]["ai_read"]["cap"] == 2000
    blob = json.dumps(r); assert "Jon" not in blob and "dinner" not in blob and "Mia" not in blob                                    # ids, levels and message numbers only: no text of the chat
    if mode != "rules": assert r["calls"] > 0 and any(x["verdict"] == "holds" for x in r["flags"] + r["patterns"])


def test_the_output_folder_must_be_outside_the_repository(tmp_path):
    assert E.check_out(tmp_path / "out") == (tmp_path / "out").resolve() and (tmp_path / "out").is_dir()
    with pytest.raises(SystemExit): E.check_out(E.REPO / "tests" / "out")
    with pytest.raises(SystemExit): E.check_out(E.REPO)
    assert not str(E.DEFAULT_OUT).startswith(str(E.REPO)) and E.DEFAULT_OUT.endswith("scratchpad/synthetic/eval_out")


def test_the_command_writes_only_into_its_output_folder_and_prints_the_table(tmp_path, capsys):
    code = E.main(["--engine", "rules", "--set", "dev", "--ids", "p01_pressure_loop_dinner,b13_public_permit_office", "--out", str(tmp_path / "o"), "--tag", "t"])
    out = capsys.readouterr().out
    assert code == 0 and sorted(p.name for p in (tmp_path / "o").iterdir()) == ["report_t.md", "results_t_rules.json"]
    assert "### rules on dev (2 chats" in out and "| Level | patterns precision |" in out and json.loads((tmp_path / "o" / "results_t_rules.json").read_text())["b13_public_permit_office"]["flags"] == []
    with pytest.raises(SystemExit): E.main(["--engine", "rules", "--out", str(E.REPO / "tests" / "nope")])                    # never inside the repository
    assert not (E.REPO / "tests" / "nope").exists()


def test_the_first_part_of_an_ai_run_can_be_kept_and_reused_so_a_change_in_the_checks_costs_no_reading(tmp_path):
    chat = eval_set.BY_ID["p01_pressure_loop_dinner"]; cache = E.StageCache(tmp_path, "screening_x")
    m1 = PretendModel(patterns=RECORDED["fenced_with_prose"]); a = E.run_chat(chat, "screening", caller=m1, cache=cache)
    m2 = PretendModel(patterns=RECORDED["fenced_with_prose"], checks={"verdict": "weaker", "reason": "real_deadline", "messages": []}); b = E.run_chat(chat, "screening", caller=m2, cache=cache)
    assert (cache.misses, cache.hits) == (1, 1) and m2.kinds().count("reading") == 0 and m2.kinds().count("hints") == 0 and m2.kinds().count("patterns") == 0 and m2.kinds().count("check") > 0
    assert [p["key"] for p in a["patterns"]] == [p["key"] for p in b["patterns"]] and all(x["min_level"] >= 3 for x in b["patterns"] if x["verdict"] == "weaker")


# ---- the floor the word rules were tuned to ----------------------------------------------------------------------------------------------------------------------------------------------

def test_the_word_rules_keep_to_the_floor_they_were_tuned_to_on_the_first_set():
    results = {c["id"]: E.run_chat(c, "rules") for c in eval_set.CHATS}; s1, s2 = E.summarise(eval_set.CHATS, results, 1), E.summarise(eval_set.CHATS, results, 2)
    assert s1["benign_with_any"] == 0 and s2["benign_with_any"] <= 2 and s1["patterns_precision"] >= 0.9 and s2["patterns_precision"] >= 0.85 and s2["patterns_recall"] >= 0.9           # measured on the dev set: README, Precision
    assert s1["benign_chats"] == 17 and s1["positive_chats"] == 14


# ---- the third set: nothing was tuned on it -----------------------------------------------------------------------------------------------------------------------------------------------

def test_the_third_set_is_separate_made_up_and_labelled_and_the_tables_stay_41_chats():
    import eval_third
    third = E.load_sets("third"); ids = [c["id"] for c in third]
    assert len(third) == 12 and len(ids) == len(set(ids)) and not set(ids) & {c["id"] for c in ALL} and {c["split"] for c in third} == {"third"}
    assert len(E.load_sets("all")) == len(ALL) == 41 and sum(1 for c in third if c["kind"] == "benign") == 8 and sum(1 for c in third if c["kind"] == "positive") == 4
    for c in third:
        assert 24 <= len(c["lines"]) <= 30 and c["context"]["key"] in contexts.KEYS and all(re.match(r"^[^:]{1,20}: \S", ln) for ln in c["lines"]), c["id"]
        ex = c["expected"]
        if c["kind"] == "benign": assert ex["nothing"] is True and not ex["patterns"] and not ex["flags"], c["id"]
        else: assert ex["nothing"] is False and ex["patterns"] and ex["flags"], c["id"]
        for entry in ex["patterns"]: assert set(entry.split("|")) <= set(patterns.KEYS), (c["id"], entry)
    assert {"customer_service", "public_institutions"} <= {c["context"]["key"] for c in third if c["kind"] == "benign"} and eval_third.THIRD[0]["id"] == "t01_landlord_leak_followup"


def test_the_word_rules_show_nothing_at_level_1_on_the_third_set_and_find_its_real_patterns():
    third = E.load_sets("third"); results = {c["id"]: E.run_chat(c, "rules") for c in third}
    s1, s2 = E.summarise(third, results, 1), E.summarise(third, results, 2)
    assert s1["benign_chats"] == 8 and s1["benign_with_any"] == 0 and s1["patterns_precision"] >= 0.9 and s2["patterns_recall"] >= 0.7           # measured: README, Precision (Level 2 still shows 2 of 8 look-alikes with the word rules alone)
