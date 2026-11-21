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


def _fem_chat():
    from ptb_app.felixa_fem import analyze2
    rows = [("A", "You never do your part."), ("B", "That is rich coming from you."), ("A", "Stop making excuses."), ("B", "You are impossible."), ("A", "I am sorry, let us reset."), ("B", "Okay."), ("A", "Thanks."), ("B", "Fine."), ("A", "ok"), ("B", "ok"), ("A", "ok")]
    msgs = [{"n": i + 1, "speaker": s, "text": t, "t": 1000 + 60 * i} for i, (s, t) in enumerate(rows)]
    cands = [{"n": n, "codes": ["ESC-02"], "strength": 2, "target": "B" if n % 2 else "A", "stance": "endorsed"} for n in (1, 2, 3, 4)] + [{"n": 5, "codes": ["ESC-14"], "strength": 1, "target": "B", "stance": "endorsed", "signs": ["repair"]}]          # FEM's own reading (its cool-down needs it); DEM's rungs come from the AI reader only
    return msgs, analyze2.analyze(msgs, cands)


def test_without_the_ai_reader_dem_says_not_read_and_never_calm():
    msgs, res = _fem_chat()
    d = dem.from_results([{"i": m["n"], "label": m["speaker"]} for m in msgs], res, None)
    assert d["status"] == "not_read" and "AI reader" in d["reason"] and "level" not in d


def test_rungs_from_the_ai_reader_only_and_fem_is_unchanged():
    import copy
    msgs, res = _fem_chat(); res["dem_rungs"] = {"5": [3]}; before = copy.deepcopy(res)
    d = dem.from_results([{"i": m["n"], "label": m["speaker"]} for m in msgs], res, None)
    assert res == before and d["status"] == "read" and d["counts"]["accepted"] == 1 and d["max_level"] == 2


def test_a_repair_sign_of_fem_alone_is_not_a_rung():
    from ptb_app.felixa_fem import analyze2
    msgs, _ = _fem_chat()
    cands = [{"n": n, "codes": ["ESC-02"], "strength": 2, "target": "B" if n % 2 else "A", "stance": "endorsed"} for n in (1, 2, 3, 4)] + [{"n": 5, "codes": ["ESC-14"], "strength": 1, "target": "B", "stance": "endorsed", "signs": ["repair"]}]
    res = analyze2.analyze(msgs, cands); res["dem_rungs"] = {}
    d = dem.from_results([{"i": m["n"], "label": m["speaker"]} for m in msgs], res, None)
    assert d["counts"]["tried"] == 0
