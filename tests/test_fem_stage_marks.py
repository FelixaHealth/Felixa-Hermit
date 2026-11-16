"""One mark per stage (added 2026-11-16): T Tension (S1), I Incident (S2), E Escalation (S3), B Breakdown (S4) sit on the first message that reaches that stage. The High Risk mark is "HR", never "B"."""
from ptb_app import fem_adapter
from test_fem_reference import CANDS, prepared


def test_each_stage_mark_sits_on_the_first_message_that_reaches_the_stage():
    res = fem_adapter.run(prepared(), [], None, "standard", 2, CANDS)
    for ex in res["exchange_results"]:
        series = ex["loud"]["by_message"]; got = {m["mark"]: m for m in ex["marks"] if m["track"] == "loud" and "stage" in m}
        for stage, letter in ((1, "T"), (2, "I"), (3, "E"), (4, "B")):
            first = next((x["n"] for x in series if x["stage"] >= stage), None)
            assert (got[letter]["n"] if letter in got else None) == first, (letter, first)
            if letter in got: assert got[letter]["stage"] == stage
    assert any(m["mark"] == "I" for ex in res["exchange_results"] for m in ex["marks"])          # this made-up chat reaches S2


def test_stage_marks_are_one_per_stage_and_never_change_a_stage_or_the_old_marks():
    res = fem_adapter.run(prepared(), [], None, "standard", 2, CANDS)
    for ex in res["exchange_results"]:
        letters = [m["mark"] for m in ex["marks"] if m["track"] == "loud" and "stage" in m]; assert len(letters) == len(set(letters))
        old = ex["legacy_marks"]
        assert all("stage" not in m and m["mark"] in ("Y", "W", "R") for m in old)
        assert not any(m["mark"] in ("Y", "W", "R") for m in ex["marks"])          # the older marks are not shown any more
    r = [m for ex in res["exchange_results"] for m in ex["legacy_marks"] if m["mark"] == "R"]; e = [m for ex in res["exchange_results"] for m in ex["marks"] if m["mark"] == "E"]
    assert [m["n"] for m in r] == [m["n"] for m in e]          # E is the old "feeds itself" point under its new name


def test_the_high_risk_mark_is_hr():
    prep = prepared(); res = fem_adapter.run(prep, [], None, "standard", 2, CANDS)
    assert not any(m["mark"] == "B" and m["track"] == "high_risk" for ex in res["exchange_results"] for m in ex["marks"])
