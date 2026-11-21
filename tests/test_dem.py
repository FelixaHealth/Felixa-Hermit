"""DEM v0.1 on the 40 made-up exchanges (tests/dem_cases.py). Behaviour on made-up sentences, not accuracy."""
from __future__ import annotations
import pytest
from ptb_app.felixa_fem import dem
from dem_cases import CASES, check


@pytest.mark.parametrize("c", CASES, ids=lambda c: f"{c['id']:02d} {c['title']}")
def test_case(c): check(c)


def test_no_messages_gives_none(): assert dem.read([]) is None
def test_input_is_not_changed():
    import copy; m = CASES[6]["messages"]; before = copy.deepcopy(m); dem.read(m); assert m == before


def test_from_fem_result_changes_nothing_and_reads_the_repair():
    import copy
    from ptb_app.felixa_fem import analyze2
    rows = [("A", "You never do your part."), ("B", "That is rich coming from you."), ("A", "Stop making excuses."), ("B", "You are impossible."), ("A", "I am sorry, let us reset."), ("B", "Okay."), ("A", "Thanks."), ("B", "Fine."), ("A", "ok"), ("B", "ok"), ("A", "ok")]
    msgs = [{"n": i + 1, "speaker": s, "text": t, "t": 1000 + 60 * i} for i, (s, t) in enumerate(rows)]
    cands = [{"n": n, "codes": ["ESC-02"], "strength": 2, "target": "B" if n % 2 else "A", "stance": "endorsed"} for n in (1, 2, 3, 4)] + [{"n": 5, "codes": ["ESC-14"], "strength": 1, "target": "B", "stance": "endorsed", "signs": ["repair"]}]
    res = analyze2.analyze(msgs, cands); before = copy.deepcopy(res)
    d = dem.from_results([{"i": m["n"], "label": m["speaker"]} for m in msgs], res, None)
    assert res == before and d["counts"]["accepted"] == 1 and d["max_level"] == 2


def _timed(rows, step):
    ms = dem_cases_parse(rows)
    for i, m in enumerate(ms): m["t"] = 1000 + step * i
    return ms


from dem_cases import parse as dem_cases_parse, C2

CALM = ["A 2 r3@B | I am sorry, let us reset.", "B 1 | Okay.", "A 1 | Fine."]


def test_resolved_needs_five_minutes_without_escalation():
    rows = C2 + CALM + ["B 1 | ok", "A 1 | ok", "B 1 | ok", "A 1 | ok"]
    four = dem.read(_timed(rows, 40))            # last escalation at message 4: about 3.5 minutes by message 11
    five = dem.read(_timed(rows, 60))            # 7 messages after it: 7 minutes
    assert four["resolve_basis"] == "minutes" and four["max_level"] < 4
    assert five["max_level"] == 4 and five["resolved_at"] is not None


def test_thanks_do_not_close_the_case_and_are_not_needed():
    thanks = C2 + ["A 2 r3@B | I am sorry.", "B 2 r3 | Thank you, I hear you.", "A 2 | ok"]
    r = dem.read(_timed(thanks, 30))             # about 2 minutes after the last escalation: thanks, but not resolved
    assert r["max_level"] < 4
    silent = C2 + ["A 1 | ok"] + ["B 1 | ok", "A 1 | ok"] * 6          # no apology, no thanks, long quiet after the fall
    assert dem.read(_timed(silent, 60))["max_level"] == 4


def test_a_new_sign_inside_the_five_minutes_starts_the_clock_again():
    rows = C2 + CALM + ["B 1 | ok", "A 1 | ok"] + ["B 2 h@A | Again?"] + ["A 1 | ok", "B 1 | ok"]
    r = dem.read(_timed(rows, 60))
    assert r["relapses"] and r["level"] < 4


def test_resolved_needs_stage_s1_or_lower_and_no_high_risk_held():
    rows = ["A 3 h@B | Stop it.", "B 3 h@A | No.", "A 2 | ok", "B 2 | ok"] + ["A 2 | ok", "B 2 | ok"] * 6
    assert dem.read(_timed(rows, 60))["max_level"] < 4                     # five minutes quiet, but the stage is still S2
    low = ["A 3 h@B | Stop it.", "B 3 h@A | No.", "A 1 | ok", "B 1 | ok"] + ["A 1 | ok", "B 1 | ok"] * 6
    assert dem.read(_timed(low, 60))["max_level"] == 4
    assert dem.read(_timed(low, 60), hr_last=2)["max_level"] < 4          # a held High Risk message: never resolved
