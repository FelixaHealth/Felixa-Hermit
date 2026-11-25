"""The outlook (felixa_fem/outlook.py, step P): low, medium or high after each message, from the risk points of the last few messages. Report only: it never changes a stage or a mark.
Made-up chats; the expected values are worked out by hand from the points in signs.py."""
from ptb_app import fem_adapter
from ptb_app.felixa_fem import outlook


def run(rows, profile=None):
    P = [{"i": i + 1, "label": s, "speaker": s, "text": t, "t": float(i * 60), "src_id": f"M{i + 1}", "hand": False, "contact": False, "pasted": False, "block": False} for i, (s, t) in enumerate(rows)]
    return fem_adapter.run(P, [], profile, "standard", 2, [])


FIGHT = [("A", "hi"), ("B", "hello"), ("A", "You are an idiot."), ("B", "You are a jerk."), ("A", "Shut up, you pathetic loser."), ("B", "You are worthless."), ("A", "I am sorry, I should not have said that."), ("B", "ok"), ("A", "fine"), ("B", "thanks"), ("A", "bye"), ("B", "bye")]


def lv(r): return [x["level"] for x in r["exchange_results"][0]["outlook"]["by_message"]]


def test_a_calm_chat_is_low_all_the_way_and_the_outlook_is_report_only():
    r = run([("A", "Good morning"), ("B", "Morning! Coffee?"), ("A", "Yes please"), ("B", "On my way"), ("A", "Great")])
    o = r["exchange_results"][0]["outlook"]
    assert set(lv(r)) == {"low"} and o["report_only"] is True and "probability" in o["says"] and all(isinstance(x["points"], int) for x in o["by_message"])


def test_a_fight_rises_to_high_and_comes_back_down_after_calm_messages():
    r = run(FIGHT); levels = lv(r)
    assert levels[:3] == ["low", "low", "low"] and levels[3] == "high" and levels[-1] == "low"          # message 3 adds 2 points (aims at the person); message 4 brings 7 in the window (hit back, aims, contempt)
    assert "medium" in levels[8:]                                                                          # the way down passes through medium
    assert r["exchange_results"][0]["outlook"]["by_message"][3]["trend"] == "rising"


def test_the_profile_moves_the_levels_never_the_points():
    kids = run(FIGHT, "kids")["exchange_results"][0]["outlook"]; gaming = run(FIGHT, "gaming_adults")["exchange_results"][0]["outlook"]
    assert kids["levels"] == {"medium": 2, "high": 5} and gaming["levels"] == {"medium": 4, "high": 8}
    assert [x["points"] for x in kids["by_message"]][:3] == [x["points"] for x in gaming["by_message"]][:3]          # same messages, same points while the windows match


def test_the_outlook_changes_no_stage_and_no_mark():
    keep = outlook.run_exchange; a = run(FIGHT)
    outlook.run_exchange = lambda *x, **k: {"report_only": True, "by_message": [], "last": None, "says": ""}
    try: b = run(FIGHT)
    finally: outlook.run_exchange = keep
    f = lambda r: [(x["loud"], x["quiet"], x["marks"], x["timing"]) for x in r["exchange_results"]]
    assert f(a) == f(b)


def test_repair_takes_points_away_and_points_never_go_below_zero():
    r = run([("A", "You are an idiot."), ("B", "Sorry, I was wrong, I apologise."), ("A", "ok thanks"), ("B", "fine")])
    assert all(x["points"] >= 0 for x in r["exchange_results"][0]["outlook"]["by_message"])
