"""The person sets how many messages a track needs before it says up or down (the owner, 2026-11-03: "Minimum data means minimum number of messages that indicates certain pattern."): `tracks.minimums`, `tracks.build` at the
defaults and with the person's numbers, what `needs` of each row says, the request field `tracks_min`, a whole run (the first look and the final result), and `tracks.chance_direction`, the exact chance that few messages look like a
direction by luck (the page quotes two of its numbers). No real model, no network."""
import itertools, math, re
from pathlib import Path

import pytest

from aifakes import PretendModel
from conftest import analyse_body, wait_job
from test_tracks_ai import ROWS, chat, request, reads_as_entries, RULES, api_chat, CHAT
from ptb_app import pipeline, tracks as T

APP = Path(__file__).resolve().parent.parent
HIT = "You never listen to me."


def msgs(lines):
    return [{"i": i + 1, "text": t, "hand": False, "contact": False, "pasted": False, "block": False} for i, t in enumerate(lines)]


def row(lines, **kw):
    return T.build(msgs(lines), ["conflict"], **kw)[0]


# ---- the numbers ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_defaults_and_the_ranges():
    assert T.minimums() == (4, 12) and T.minimums(None, None) == (4, 12) and T.MIN_HITS_RANGE == (1, 200) and T.MIN_READ_RANGE == (3, 5000)
    assert T.minimums(1, 3) == (1, 3) and T.minimums(200, 5000) == (200, 5000)


def test_the_numbers_are_kept_inside_their_ranges():
    assert T.minimums(0, 0) == (1, 3) and T.minimums(-5, 1) == (1, 3) and T.minimums(999, 99999) == (200, 5000)


def test_messages_with_the_wording_are_some_of_the_messages_read_so_hits_above_read_lifts_read():
    assert T.minimums(20, None) == (20, 20) and T.minimums(30, 10) == (30, 30) and T.minimums(4, 12) == (4, 12) and T.minimums(None, 2) == (4, 4)


# ---- build at the defaults is what it was ----------------------------------------------------------------------------------------------------------------------------------------

DEFAULT_CASES = [
    ["ok"] * 12 + ["You never listen to me.", "I disagree, that is not true.", "It is your fault.", "Stop blaming me.", "Leave me alone.", "I'm sick of this."] * 2,
    ["ok"] * 30 + [HIT], [HIT] * 3 + ["ok"] * 5, (["You never listen to me.", "ok", "ok", "ok"]) * 8, [], ["ok"] * 11, ["I understand, that sounds hard.", "I'm sorry you had a rough day."] * 3 + ["fine"] * 18,
]


@pytest.mark.parametrize("lines", DEFAULT_CASES)
def test_build_at_the_defaults_equals_build_with_the_defaults_said_out_loud(lines):
    plain = T.build(msgs(lines), list(T.KEYS)); said = T.build(msgs(lines), list(T.KEYS), min_hits=4, min_read=12); none = T.build(msgs(lines), list(T.KEYS), min_hits=None, min_read=None)
    assert plain == said == none
    assert all(r["needs"] == T.NEEDS for r in plain)


def test_the_pinned_cases_of_today_still_hold():
    assert row(["ok"] * 12 + ["You never listen to me.", "I disagree, that is not true.", "It is your fault.", "Stop blaming me.", "Leave me alone.", "I'm sick of this."] * 2)["direction"] == "rose"
    assert row(["ok"] * 30 + [HIT])["direction"] == "too_few" and row([HIT] * 3 + ["ok"] * 5)["direction"] == "too_few" and row((["You never listen to me.", "ok", "ok", "ok"]) * 8)["direction"] == "steady"


# ---- a lowered number flips the case --------------------------------------------------------------------------------------------------------------------------------------------------

def test_11_messages_read_are_too_few_at_the_default_and_enough_when_the_number_is_lowered():
    lines = ["ok"] * 6 + [HIT, "ok", HIT, HIT, HIT]; assert len(lines) == 11          # 4 messages with the wording, 3 of them in the last third
    assert row(lines)["hits"] == 4 and row(lines)["direction"] == "too_few"
    assert row(lines, min_read=11)["direction"] == "rose" and row(lines, min_read=3)["direction"] == "rose"
    assert row(lines + ["ok"])["direction"] != "too_few"                                # the 12th message makes the default enough


def test_3_messages_with_the_wording_are_too_few_at_the_default_and_enough_when_the_number_is_lowered():
    lines = ["ok"] * 21 + [HIT] * 3 + ["ok"] * 6; assert len(lines) == 30
    r = row(lines); assert r["hits"] == 3 and r["direction"] == "too_few"
    assert row(lines, min_hits=3)["direction"] == "rose" and row(lines, min_hits=1)["direction"] == "rose"
    assert row(lines, min_hits=4)["direction"] == "too_few"


def test_a_higher_number_makes_a_row_that_spoke_say_too_few():
    lines = ["ok"] * 12 + ["You never listen to me.", "I disagree, that is not true.", "It is your fault.", "Stop blaming me.", "Leave me alone.", "I'm sick of this."] * 2
    assert row(lines)["direction"] == "rose" and row(lines, min_hits=13)["direction"] == "too_few" and row(lines, min_read=len(lines) + 1)["direction"] == "too_few"


def test_a_lowered_number_does_not_move_the_floor_of_the_eight_points():
    lines = ["ok"] * 119 + [HIT]                                                          # one message in a chat of 120: an eighth of a stretch is less than 8 points of the messages
    assert row(lines, min_hits=1, min_read=3)["direction"] == "steady"                   # "too few" is gone, and the rule still says the change is too small to count


def test_the_other_things_a_row_carries_do_not_change_with_the_numbers():
    lines = ["ok"] * 21 + [HIT] * 3 + ["ok"] * 6; a = row(lines); b = row(lines, min_hits=1, min_read=3)
    assert {k: v for k, v in a.items() if k not in ("direction", "summary", "needs")} == {k: v for k, v in b.items() if k not in ("direction", "summary", "needs")}
    assert set(a) == set(b)


# ---- needs ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_needs_carries_the_numbers_of_the_run_and_the_rest_of_the_table_as_it_was():
    lines = ["ok"] * 20
    r = row(lines, min_hits=2, min_read=9); assert r["needs"] == {**T.NEEDS, "hits": 2, "read": 9}
    r = row(lines, min_hits=20, min_read=5); assert r["needs"]["hits"] == 20 and r["needs"]["read"] == 20             # the read minimum is never lower than the hits minimum
    assert row(lines)["needs"] == {"read": 12, "hits": 4, "stretches": 3, "points": 8, "ratio": 1.5}
    assert set(row(lines, min_hits=2)["needs"]) == set(T.NEEDS)


def test_the_meaning_of_the_other_three_numbers_was_not_touched():
    assert (T.MIN_STRETCHES, T.MIN_POINTS, T.MIN_RATIO) == (3, 0.08, 1.5) and T.NEEDS == {"read": 12, "hits": 4, "stretches": 3, "points": 8, "ratio": 1.5}


# ---- the request ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def post(client, up, tracks_min, **over):
    return client.post("/api/analyse", json={**analyse_body(up, tracks=["conflict"]), "tracks_min": tracks_min, **over})


def test_the_request_refuses_a_number_outside_its_range_a_string_and_a_field_it_does_not_know(client):
    up = api_chat(client, CHAT)
    for bad in ({"hits": 0}, {"hits": -1}, {"hits": 201}, {"read": 2}, {"read": 5001}, {"read": 0}, {"hits": "4"}, {"read": "12"}, {"hits": 4.5}, {"hits": True}, {"hits": None, "extra": 1}, {"minutes": 3}, "4", [4], 4):
        r = post(client, up, bad); assert r.status_code == 422, (bad, r.status_code)


def test_the_request_takes_a_number_inside_its_range_or_none_at_all(client):
    up = api_chat(client, CHAT)
    for good in (None, {}, {"hits": 1}, {"hits": 200}, {"read": 3}, {"read": 5000}, {"hits": 3, "read": 9}, {"hits": 50, "read": 20}):
        r = post(client, up, good); assert r.status_code == 200, (good, r.text); wait_job(client, r.json()["job_id"])


def test_a_whole_job_puts_the_numbers_in_every_row(client):
    up = api_chat(client, CHAT)
    r = post(client, up, {"hits": 2, "read": 9}); j = wait_job(client, r.json()["job_id"]); assert j["state"] == "done"
    assert all(t["needs"] == {**T.NEEDS, "hits": 2, "read": 9} for t in j["result"]["tracks"])
    r = post(client, up, {"hits": 30, "read": 5}); j = wait_job(client, r.json()["job_id"])
    assert all(t["needs"]["hits"] == 30 and t["needs"]["read"] == 30 for t in j["result"]["tracks"])                  # hits above read: read is lifted
    r = client.post("/api/analyse", json=analyse_body(up, tracks=["conflict"])); j = wait_job(client, r.json()["job_id"])
    assert all(t["needs"] == T.NEEDS for t in j["result"]["tracks"])


def test_the_estimate_route_takes_no_minimum(client):
    up = api_chat(client, CHAT)
    r = client.post("/api/estimate", json={"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "engine": {"key": "rules"}, "tracks_min": {"hits": 2}}); assert r.status_code == 422


def test_a_whole_run_puts_the_numbers_in_the_rows_of_the_first_look_and_of_the_final_result():
    firsts = []; req = request(["conflict", "empathy"]); req["tracks_min"] = {"hits": 2, "read": 9}
    res = pipeline.run(chat(ROWS), req, PretendModel(tracks=reads_as_entries(RULES)), None, lambda first: firsts.append(first), None)
    assert firsts and firsts[0]["stage"] == "rules" and res["stage"] == "final"
    for r in (firsts[0], res):
        assert [t["needs"] for t in r["tracks"]] == [{**T.NEEDS, "hits": 2, "read": 9}] * 2
    plain = pipeline.run(chat(ROWS), request(["conflict"]), PretendModel(tracks=reads_as_entries(RULES)), None, None, None)
    assert plain["tracks"][0]["needs"] == T.NEEDS


def test_a_lowered_number_changes_the_direction_in_a_whole_run():
    rows = [("Sam", "ok")] * 21 + [("Alex", HIT)] * 3 + [("Sam", "ok")] * 6; req = request(["conflict"], engine="rules")
    plain = pipeline.run(chat(rows), req, None, None, None, None); req2 = request(["conflict"], engine="rules"); req2["tracks_min"] = {"hits": 3}
    low = pipeline.run(chat(rows), req2, None, None, None, None)
    assert plain["tracks"][0]["direction"] == "too_few" and low["tracks"][0]["direction"] == "rose"


# ---- the chance that few messages look like a direction by luck --------------------------------------------------------------------------------------------------------------------

# what the exact count gives (tests of the scratch script exact_scatter.py: the same rule, the same layout of stretches), whole percent
EXACT = {(12, 1): 67, (12, 4): 73, (30, 2): 66, (30, 3): 71, (30, 4): 74, (45, 2): 20, (45, 4): 48, (60, 2): 21, (60, 3): 29, (60, 4): 36, (60, 6): 44, (90, 3): 6, (90, 4): 15, (120, 4): 2, (120, 6): 7, (120, 10): 16, (200, 4): 0, (200, 10): 3, (300, 10): 0}


@pytest.mark.parametrize("n, h", sorted(EXACT))
def test_the_chance_is_the_exact_number_the_script_gave(n, h):
    got = T.chance_direction(n, h)
    assert abs(got - EXACT[(n, h)]) < 1.0, (n, h, got)          # the script printed whole percent; the exact value is within one point of it


def brute(n, h):
    """Every way to put h messages among n, called by the real rule of the module (the minimums off): the share of the ways that say rose or fell."""
    size = max(1, math.ceil(n / T.BUCKETS)); count = math.ceil(n / size); n_ways = 0; said = 0
    for where in itertools.combinations(range(n), h):
        marks = set(where); rates = []; widths = []
        for b in range(count):
            lo, hi = b * size, min(n, (b + 1) * size); rates.append(sum(1 for i in range(lo, hi) if i in marks) / (hi - lo)); widths.append(hi - lo)
        n_ways += 1; said += T._direction(rates, widths, h, n, 0, 0) in ("rose", "fell")
    return 100.0 * said / n_ways


@pytest.mark.parametrize("n, h", [(12, 1), (12, 3), (15, 2), (20, 3), (24, 4), (30, 2), (36, 2), (13, 5)])
def test_the_chance_equals_a_count_of_every_way_by_the_rule_of_the_module_itself(n, h):
    assert T.chance_direction(n, h) == pytest.approx(brute(n, h), abs=1e-9)


def test_the_chance_edges():
    assert T.chance_direction(60, 0) == 0.0 and T.chance_direction(2, 1) == 0.0 and T.chance_direction(200, 4) < 0.5
    assert 0.0 <= T.chance_direction(50, 50) <= 100.0 and T.chance_direction(1, 1) == 0.0
    for bad in ((0, 0), (10, 11), (10, -1)):
        with pytest.raises(ValueError): T.chance_direction(*bad)
    assert T.chance_direction(120, 4) < T.chance_direction(60, 4) < T.chance_direction(30, 4)           # a longer chat makes luck less likely to look like a direction


def test_the_chance_function_is_not_used_by_build():
    src = (APP / "server" / "ptb_app" / "tracks.py").read_text(); body = src[src.index("def build("):src.index("def chance_direction(")]
    assert "chance_direction" not in body


def test_the_sentence_the_page_quotes_is_the_one_the_function_gives():
    js = (APP / "web" / "js" / "settings_core.js").read_text()
    m = re.search(r"export const MIN_CHANCE = 'With few messages, chance alone can look like a direction\. A calculation, not a test: (\d+) messages with the wording, placed at random among (\d+), are called up or down about 1 time in (\d+)\. Among (\d+) it is about 1 time in (\d+)\.';", js)
    assert m, "the MIN_CHANCE line of web/js/settings_core.js"
    h, n1, in1, n2, in2 = map(int, m.groups())
    assert abs(100 / in1 - T.chance_direction(n1, h)) < 4 and abs(100 / in2 - T.chance_direction(n2, h)) < 0.2, (T.chance_direction(n1, h), T.chance_direction(n2, h))
    assert (h, n1, in1, n2, in2) == (4, 60, 3, 120, 45)
    assert all(len(sentence.split()) <= 26 for sentence in re.split(r"(?<=[.!?])\s+", m.group(0)[len("export const MIN_CHANCE = '"):-2]))


def test_a_change_of_exactly_eight_points_counts_as_at_least_eight_points():
    """The reviewer's finding (2026-11-03): 4 of 100 in the first third and 12 of 100 in the last is 8 points and three times as much, but 0.12 - 0.04 is 0.07999999999999999 in floats and the answer was "steady"."""
    rates = [0.04] * 3 + [0.08] * 3 + [0.12] * 3
    assert T._direction(rates, [100] * 9, 24, 900) == "rose" and T._direction(rates[::-1], [100] * 9, 24, 900) == "fell"
    assert T._direction([0.04] * 3 + [0.08] * 3 + [0.1199] * 3, [100] * 9, 24, 900) == "steady"                 # just under 8 points is still not enough
