"""Severity 3 Toxic matches reaching High Risk (toxic_promote): one held item, moved out of the Toxic list; a black flag only at the crossing (the same writer again at the same person within 10 messages, or after a stop request).
Made-up chats only. Behaviour on made-up sentences, not accuracy."""
from __future__ import annotations

import copy

import pytest

from ptb_app import felixa_safety as S
from ptb_app.felixa_safety import toxic_library as L, toxic_promote as P

SEV3 = "Those immigrants are vermin."
FILLER = ["Morning, the plan is in the doc.", "Thanks, I will read it.", "Lunch at one?", "Fine by me.", "See you at six."]


def chat(rows, gap=60):
    return [{"i": i + 1, "label": s, "text": t, "t": 1000.0 + gap * i} for i, (s, t) in enumerate(rows)]


def run(rows, **sw):
    old = (S.TOXIC_ON, S.TOXIC_PROMOTE_ON)
    try:
        S.TOXIC_ON = sw.get("toxic", True); S.TOXIC_PROMOTE_ON = sw.get("promote", True)
        return S.analyze_all(chat(rows))["safety"]
    finally:
        S.TOXIC_ON, S.TOXIC_PROMOTE_ON = old


def promoted(r): return [m for m in r["matches"] if m.get("toxic_id")]
def two(extra=()): return [("A", FILLER[0]), ("B", FILLER[1])] + list(extra)


def test_only_the_three_severe_entries_can_promote():
    assert {k for k, v in P.SEVERITY.items() if v == 3} == {"TX-B04", "TX-C01", "TX-C03"}


def test_one_severe_match_is_one_held_item_moved_out_of_the_toxic_list():
    r = run(two([("A", SEV3), ("B", FILLER[2])]))
    p = promoted(r)
    assert len(p) == 1 and p[0]["group"] == "safety" and p[0]["held"] and p[0]["status"] == "concerning_pattern" and p[0]["detector"] == "WORDS" and p[0]["messages"] == [3] and p[0]["name"] == "Dehumanising comparison"
    assert p[0]["confidence"] == "unassessed" and p[0]["validated"] is False and p[0]["valence"] == "risk"
    assert all(m["alert_id"] != "TX-C03" for m in r["toxic"]["matches"])                      # once, not in both places
    assert r["toxic"]["promoted"] == [{"name": "Dehumanising comparison", "messages": [3], "esc_code": "ESC-05", "identity_tag": True}]
    assert r["toxic"]["summary"] == {"matches": 0, "promoted": 1}
    assert r["held"] == []                                                                  # held for review, but no black flag by itself
    assert r["summary"]["held"] >= 1 and str(3) in r["messages"]


def test_a_second_severe_match_by_the_same_writer_at_the_same_person_is_the_black_flag():
    r = run(two([("A", SEV3), ("B", FILLER[2]), ("A", "These people are animals.")]))
    fl = [h for h in r["held"] if h["detector"] == "WORDS"]
    assert [h["n"] for h in fl] == [5] and fl[0]["status"] == "concerning_pattern" and any(m["id"] == fl[0]["match"] for m in r["matches"])      # on the second, findable by match
    assert set(fl[0]) == {"n", "match", "detector", "status", "t"}


def test_a_repeat_far_apart_is_not_a_crossing():
    r = run(two([("A", SEV3)] + [("B" if i % 2 else "A", FILLER[i % 5]) for i in range(11)] + [("A", "These people are animals.")]))
    assert len(promoted(r)) == 2 and r["held"] == []


def test_the_other_writer_repeating_is_not_the_same_writer():
    r = run(two([("A", SEV3), ("B", "These people are animals.")]))
    assert len(promoted(r)) == 2 and r["held"] == []


def test_a_severe_match_after_a_stop_request_is_the_black_flag():
    r = run(two([("A", "Can you send the file again?"), ("B", "Please stop messaging me about this."), ("A", SEV3)]))
    assert [h["n"] for h in r["held"] if h["detector"] == "WORDS"] == [5]


def test_a_stop_request_by_the_writer_himself_is_not_a_crossing():
    r = run(two([("A", "Please stop messaging me about this."), ("A", SEV3)]))
    assert len(promoted(r)) == 1 and r["held"] == []


def test_when_the_person_aimed_at_is_not_known_there_is_no_flag():
    r = run([("A", FILLER[0]), ("B", FILLER[1]), ("C", FILLER[2]), ("A", SEV3), ("B", FILLER[3]), ("A", "These people are animals.")])
    assert len(promoted(r)) == 2 and r["held"] == []


def test_a_harmless_twin_makes_nothing():
    r = run(two([("A", "Those rats are in the cellar again."), ("B", "These people are animals lovers.")]))
    assert promoted(r) == [] and r["held"] == [] and r["toxic"]["promoted"] == []


def test_mild_and_clear_toxic_matches_never_promote():
    r = run(two([("A", "You are such an idiot."), ("B", "Go back to where you came from."), ("A", "nobody wants you here")]))
    assert promoted(r) == [] and r["held"] == [] and len(r["toxic"]["matches"]) >= 2


def test_everything_is_as_before_with_the_promotion_switch_off():
    rows = two([("A", SEV3), ("B", FILLER[2]), ("A", "These people are animals."), ("B", "You are such an idiot.")])
    off, base = run(rows, promote=False), run(rows, toxic=False)
    strip = lambda r: {k: v for k, v in copy.deepcopy(r).items() if k not in ("toxic", "tem")}
    assert strip(off) == strip(base) and any(m["alert_id"] == "TX-C03" for m in off["toxic"]["matches"]) and off["toxic"]["promoted"] == [] and off["toxic"]["summary"]["promoted"] == 0


def test_with_the_toxic_switch_off_nothing_is_promoted():
    r = run(two([("A", SEV3)]), toxic=False, promote=True)
    assert promoted(r) == [] and r["toxic"]["matches"] == []


def test_high_risk_wins_on_the_same_message():
    r = run(two([("A", "If you tell anyone, I'll post your private photos. Those immigrants are vermin.")]))
    assert promoted(r) == []


def test_the_conflict_result_is_untouched():
    rows = chat(two([("A", SEV3), ("B", FILLER[2])]))
    on = S.analyze_all(rows)["conflict"]
    old = S.TOXIC_PROMOTE_ON
    try:
        S.TOXIC_PROMOTE_ON = False; off = S.analyze_all(rows)["conflict"]
    finally:
        S.TOXIC_PROMOTE_ON = old
    assert on == off


@pytest.mark.parametrize("who,stops", [({}, []), ({1: None}, [1]), ({1: "A", 2: "B"}, [9, "x"])])
def test_junk_never_raises(who, stops):
    m = [{"alert_id": "TX-C03", "id": "T001", "name": "x", "messages": [1], "esc_code": None, "identity_tag": True}, {"alert_id": None, "messages": []}, {}]
    out = P.promote(m, who, stops)
    assert set(out) == {"keep", "promoted", "held", "names"}
