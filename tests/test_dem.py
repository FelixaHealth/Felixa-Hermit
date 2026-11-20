"""DEM version 1 (felixa_fem/dem.py): levels from a stage line, credit, hold, relapse, High Risk never calmed, never calm on silence. Made-up stage lines only."""
from ptb_app.felixa_fem import dem


def fem(stages, reps=(), status="read", start=1):
    ns = list(range(start, start + len(stages)))
    return {"status": status, "exchange_results": [{"exchange_id": 1, "ns": ns, "loud": {"by_message": [{"n": n, "stage": s} for n, s in zip(ns, stages)]}}], "marks": [{"n": n, "mark": "G", "exchange_id": 1} for n in reps]}


def lvl(stages, reps=()):
    return dem.read(fem(stages, reps))["exchanges"][0]


def test_a_chat_that_never_rose_is_d0_and_a_repair_after_the_peak_without_a_fall_is_d1():
    assert lvl([0, 1, 1, 0, 0])["level"] == 0
    assert lvl([0, 2, 3, 3, 3], reps=[4])["level"] == 1


def test_a_fall_of_one_is_easing_and_two_or_to_s1_is_calmed():
    assert lvl([0, 3, 3, 2, 2], reps=[3])["level"] == 2 and lvl([0, 3, 3, 1, 0], reps=[3])["level"] == 3 and lvl([0, 4, 4, 2, 2, 2])["level"] == 3


def test_the_fall_is_credited_to_the_nearest_repair_within_the_window_and_otherwise_said_to_be_without_one():
    a = lvl([0, 3, 3, 3, 2, 2], reps=[4]); assert a["conflict"]["credited"] == 4 and not a["conflict"]["fell_without_behaviour"] and a["conflict"]["speed"]["band"] == "quick"
    b = lvl([0, 3, 3, 3, 3, 3, 3, 2], reps=[2]); assert b["conflict"]["credited"] is None and b["conflict"]["fell_without_behaviour"]          # too far before the fall


def test_a_rise_inside_the_hold_window_is_a_relapse_and_a_chat_that_ends_early_is_unknown():
    r = lvl([0, 3, 3, 2, 2, 3, 3, 3, 3, 3, 3, 3], reps=[3]); assert r["conflict"]["held"] is False and r["conflict"]["relapse_at"] == 6
    assert lvl([0, 3, 3, 2, 2, 2], reps=[3])["conflict"]["held"] is None
    assert lvl([0, 3, 3, 2] + [2] * 12, reps=[3])["conflict"]["held"] is True


def test_resolved_is_not_read_and_high_risk_is_never_calmed():
    out = dem.read(fem([0, 3, 3, 1, 1], reps=[3]), {"timeline": [{"n": n, "stage": s, "hr": n == 3} for n, s in zip(range(1, 6), [0, 3, 5, 3, 3])]})
    ex = out["exchanges"][0]; assert ex["resolved"] == "not_read" and ex["wording"] == {"read": True, "high_risk": True, "last_held_at": 3}


def test_the_wording_line_can_drive_the_fall_and_not_read_stays_not_read():
    out = dem.read(fem([0, 2, 2, 2, 2]), {"timeline": [{"n": n, "stage": s, "hr": False} for n, s in zip(range(1, 6), [0, 4, 4, 2, 1])]})
    assert out["exchanges"][0]["driver"] == "wording" and out["exchanges"][0]["wording"]["fall"] == 3
    for bad in (None, {"status": "failed"}, fem([0, 3], status="not_read")): assert dem.read(bad)["status"] == "not_read"
    assert dem.read({"status": "read", "exchange_results": [{"bad": 1}]})["status"] == "not_read"
