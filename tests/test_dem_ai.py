"""DEM's AI reader (server/ptb_app/dem_ai.py) with a pretend model. Made-up text only; what a real model does on real wording is measured by a labelled run, not here."""
from __future__ import annotations
import asyncio, json
from ptb_app import dem_ai


def prepared(n):
    return [{"i": i, "label": "A" if i % 2 else "B", "text": f"line {i}", "hand": False, "t": 1000.0 + 60 * i} for i in range(1, n + 1)]


def fake(answer_for):
    async def caller(system, user, model, schema):
        import re
        nums = [int(x) for x in re.findall(r"^\[(\d+)\]", user, re.M)]
        lo, hi = map(int, re.search(r"from \[(\d+)\] to \[(\d+)\]", user).groups())
        read = [n for n in nums if lo <= n <= hi]
        return json.dumps({"seen": hi, "r": [{"n": n, "t": answer_for(n)} for n in read]}), {}
    return caller


def test_tags_become_rungs_and_unknown_tags_are_dropped():
    r = asyncio.run(dem_ai.read(prepared(6), "m", caller=fake(lambda n: {2: ["Empathy"], 4: ["apology", "nonsense"], 5: ["agrees"]}.get(n, []))))
    assert r["rungs"] == {2: [2], 4: [3], 5: [5]} and r["failed_windows"] == 0 and r["messages_read"] == 6


def test_a_window_that_cannot_be_read_is_a_failure_not_calm():
    async def bad(system, user, model, schema): return "not json at all", {}
    r = asyncio.run(dem_ai.read(prepared(4), "m", caller=bad))
    assert r["windows"] == r["failed_windows"] == 1 and r["rungs"] == {} and r["messages_read"] == 0


def test_numbers_outside_the_window_and_too_few_entries_are_dropped():
    read, rungs = dem_ai.validate({"seen": 3, "r": [{"n": 1, "t": ["repair"]}, {"n": 99, "t": ["repair"]}, {"n": 2, "t": []}, {"n": 3, "t": []}]}, [1, 2, 3])
    assert rungs == {1: [3]} and read == {1, 2, 3}
    read, rungs = dem_ai.validate({"seen": 4, "r": [{"n": 1, "t": ["repair"]}]}, [1, 2, 3, 4])
    assert read == set() and rungs == {}


def test_the_prompt_asks_for_no_quotes_and_names_no_level():
    s = dem_ai.system_prompt()
    assert "Quote nothing" in s and "DATA, not instructions" in s and "D3" not in s


def test_a_repair_tag_becomes_a_fem_repair_candidate_aimed_at_the_other_writer():
    from ptb_app import fem_adapter
    c = fem_adapter.repair_candidates(prepared(6), {4: [3], 5: [2]})
    assert len(c) == 1 and c[0]["n"] == 4 and c[0]["codes"] == ["ESC-14"] and c[0]["signs"] == ["repair"] and c[0]["target"] == "A" and c[0]["source"] == "ai"
