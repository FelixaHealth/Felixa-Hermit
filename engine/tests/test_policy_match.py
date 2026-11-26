"""policy_match.py on made-up results: the mapping tables, each source of findings, and the one-finding-for-one-message rule."""
import json
from pathlib import Path

from ptb_app import offence_policy as OP, patterns, policy_match as PM

ALL = ["threats", "harassment", "pressure", "provocation", "retaliation", "spam", "toxic_wording"]
PL = OP.PolicyList.make("v1", [{"id": "all", "categories": ALL}])


def test_every_pattern_key_is_mapped_or_named_as_describing_only():
    keys = set(patterns.KEYS)
    assert keys == set(PM.PATTERN_CATEGORY) | PM.PATTERN_DESCRIBING, sorted(keys ^ (set(PM.PATTERN_CATEGORY) | PM.PATTERN_DESCRIBING))
    assert not (set(PM.PATTERN_CATEGORY) & PM.PATTERN_DESCRIBING) and set(PM.PATTERN_CATEGORY.values()) <= set(OP.CATEGORIES) - {"hr_safety"}


def test_every_flag_behaviour_in_the_tables_exists_and_has_a_real_category():
    ids = {b["id"] for b in json.loads((Path(PM.__file__).parent / "engine" / "data" / "ptb_behaviours.json").read_text())["behaviours"]}
    assert set(PM.FLAG_CATEGORY_EXTRA) <= ids and not (set(PM.FLAG_CATEGORY_EXTRA) & set(PM.FLAG_TO_ESC))
    assert set(PM.FLAG_CATEGORY_EXTRA.values()) <= set(OP.CATEGORIES) - {"hr_safety"}
    for b in ids: assert PM.flag_category(b) in (None, *OP.CATEGORIES)
    assert PM.flag_category("K01") == "pressure" and PM.flag_category("A01") == "provocation" and PM.flag_category("E04") is None and PM.flag_category("zzz") is None


def test_toxic_and_safety_ids_that_tem_counts_are_toxic_wording_and_high_risk_wins():
    for i in ("T001", "GM-14", "S005", "A010", "H003"): assert OP.category_of(i, False) == "toxic_wording"
    assert OP.category_of("T001", True) == "hr_safety" and OP.category_of("hope", False) is None and OP.category_of("T1", False) is None


def test_each_source_gives_findings_and_describing_marks_are_only_counted():
    res = {
        "safety": {"tem": {"matches": [{"n": 5, "hr": True, "id": "S001", "stage": None, "counted": True}, {"n": 6, "hr": False, "id": "T001", "stage": 3, "counted": True}, {"n": 7, "hr": False, "id": "T002", "stage": 2, "counted": False}]}},
        "fem": {"events": [{"n": 8, "speaker": "P2", "codes": ["ESC-06", "BND"], "strength": 3, "counts": True, "stance": "endorsed"}, {"n": 9, "speaker": "P2", "codes": ["ESC-02"], "strength": 2, "counts": False, "stance": "endorsed"},
                           {"n": 10, "speaker": "P2", "codes": ["ESC-02"], "strength": None, "counts": True, "stance": "quoted"}, {"n": 11, "speaker": "P1", "codes": ["ESC-14"], "strength": 0, "counts": True, "stance": "endorsed"}],
                "timing": {"markers": [{"n": 12, "kind": "pressure", "person": "P1"}, {"n": 13, "kind": "ghosting", "person": "P1"}, {"n": 14, "kind": "flooding", "person": "P2"}]}},
        "flags": [{"behaviour": {"id": "K01"}, "actor": "Kaz", "risk": {"level": 3}, "first_n": 15, "evidence": [{"n": 15, "who": "Kaz"}, {"n": 16, "who": "Juno"}, {"n": 17, "who": "Kaz"}]},
                  {"behaviour": {"id": "E04"}, "actor": "Kaz", "risk": {"level": 2}, "first_n": 20, "evidence": []}],
        "patterns": [{"key": "conditional_threat", "strength": 1, "mechanism": {"steps": [{"n": 31, "who": "Kaz"}, {"n": 30, "who": "Juno"}]}}, {"key": "pursue_withdraw", "strength": 2, "span": {"from_n": 40, "to_n": 44}}],
    }
    fs, desc = PM.findings(res); got = {(f["n"], f["category"], f["source"], f["mark"]) for f in fs}
    assert got == {(5, "hr_safety", "tem", "S001"), (6, "toxic_wording", "tem", "T001"), (8, "threats", "fem", "ESC-06"), (12, "pressure", "timing", "pressure"), (14, "spam", "timing", "flooding"),
                   (15, "pressure", "flag", "K01"), (17, "pressure", "flag", "K01"), (30, "threats", "pattern", "conditional_threat")}, got
    assert desc == 4                                                                         # ESC-14, ghosting, flag E04, pattern pursue_withdraw
    assert [f["n"] for f in fs] == sorted(f["n"] for f in fs) and next(f for f in fs if f["n"] == 30)["person"] == "Juno"       # a pattern sits at its first step by number


def test_one_message_with_one_category_is_one_finding_and_keeps_every_mark():
    res = {"fem": {"events": [{"n": 20, "speaker": "P1", "codes": ["ESC-04"], "strength": 2, "counts": True, "stance": "endorsed"}], "timing": {"markers": [{"n": 20, "kind": "pressure", "person": "P1"}]}},
           "flags": [{"behaviour": {"id": "F02"}, "actor": "Kaz", "risk": {"level": 3}, "first_n": 20, "evidence": [{"n": 20, "who": "Kaz"}]}]}
    fs, _ = PM.findings(res); assert len(fs) == 1 and fs[0]["source"] == "fem" and fs[0]["mark"] == "ESC-04" and fs[0]["marks"] == ["ESC-04", "pressure", "F02"] and fs[0]["id"] == "20:pressure"
    b = PM.block(res, PL); assert b["findings"] == 1 and b["matched"] == 1 and b["unmatched"] == 0 and b["policies"][0]["count"] == 1
    assert PM.block(res)["unmatched"] == 1 and PM.block(res)["matched"] == 0                 # the default list has no policy for pressure
