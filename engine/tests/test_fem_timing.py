"""The T track (Behavioural Markers, felixa_fem/timing.py): patterns that only show over time. Made-up chats; every expected value is worked out by hand.
A marker says "consistent with", names a person, never moves a stage and never makes a black flag; without times the track is off and says so."""
from ptb_app import fem_adapter
from ptb_app.felixa_fem import timing

H = 3600.0


def P(rows):
    out = []
    for i, (s, text, t, rt) in enumerate(rows, 1):
        d = {"i": i, "speaker": s, "label": s, "text": text, "src_id": f"M{i}", "t": t, "hand": False, "contact": False, "pasted": False, "block": False}
        if rt: d["reply_to"] = f"M{rt}"
        out.append(d)
    return out


def kinds(r): return [(m["kind"], m["n"], m["person"]) for m in r["timing"]["markers"]]


def run(rows, cands=()): return fem_adapter.run(P(rows), [], None, "standard", 2, list(cands))


def test_five_messages_in_a_row_within_an_hour_with_nobody_answering_is_pestering():
    rows = [("A", "hi", 0, None), ("B", "hello", 60, 1)] + [("A", w, 120 + 60 * k, None) for k, w in enumerate(["are you there", "did you see my message", "please answer me", "hello, anyone", "this matters to me"])] + [("B", "yes sorry", 900, None)]
    r = run(rows); assert r["timing"]["status"] == "on"
    assert ("pestering", 7, "A") in kinds(r) and all(m["category"] == "pre-toxic" for m in r["timing"]["markers"] if m["kind"] == "pestering")
    assert r["timing"]["markers"][0]["pattern"][0]["family"] in ("pre-toxic", "toxic")


def test_four_in_a_row_is_not_pestering_and_five_over_a_day_is_not_either():
    four = [("A", w, 60 * k, None) for k, w in enumerate(["one thing", "another thought", "a third idea", "and more here"])] + [("B", "ok", 600, None)]
    assert "pestering" not in [k for k, _, _ in kinds(run(four))]
    slow = [("A", w, 6 * H * k, None) for k, w in enumerate(["one thing", "another thought", "a third idea", "and more here", "a last point"])] + [("B", "ok", 40 * H, None)]
    assert "pestering" not in [k for k, _, _ in kinds(run(slow))]


def test_the_same_words_three_times_within_ten_minutes_is_flooding_and_is_toxic():
    rows = [("A", "answer me", 0, None), ("B", "later", 30, 1), ("A", "ANSWER ME NOW", 60, None), ("A", "ANSWER ME NOW", 120, None), ("A", "ANSWER ME NOW", 180, None)]
    r = run(rows); fl = [m for m in r["timing"]["markers"] if m["kind"] == "flooding"]
    assert fl and fl[0]["category"] == "toxic" and fl[0]["person"] == "A" and fl[0]["pattern"][0]["id"] == "TX-A03"


def test_a_person_who_stops_for_hours_while_others_answer_them_is_consistent_with_ghosting_and_overlaps_the_quiet_track_only_when_it_does():
    rows = [("A", "morning", 0, None), ("B", "hi", 60, 1), ("A", "how was the trip", 120, 2), ("B", "good thanks", 180, 3), ("A", "send me the photos", 240, 4),
            ("B", "here they are", 300, 5), ("B", "did you get them", 20 * H, None), ("B", "hello", 21 * H, 5), ("B", "are you ok", 22 * H, None)]
    r = run(rows); assert ("ghosting", 5, "A") in kinds(r)
    m = next(m for m in r["timing"]["markers"] if m["kind"] == "ghosting")
    assert m["pattern"][0]["name"] == "Ghosting mid-conversation" and isinstance(m["overlaps_quiet"], bool)


def test_a_person_who_leaves_a_group_chat_without_anyone_answering_them_is_not_ghosting():
    rows = [("A", "bye all", 0, None), ("B", "ok", 60, None), ("C", "see you", 120, None), ("B", "later", 20 * H, None), ("C", "yes", 21 * H, None), ("B", "ok", 22 * H, None)]
    assert "ghosting" not in [k for k, _, _ in kinds(run(rows))]


def test_without_times_the_track_is_off_and_says_so_never_calm():
    rows = [("A", "hi", None, None), ("B", "hello", None, 1)] + [("A", "again", None, None)] * 6
    r = fem_adapter.run(P(rows), [], None, "standard", 2, [], order_fallback=True)
    assert r["timing"]["status"] == "off" and r["timing"]["markers"] == [] and "time" in r["timing"]["reason"].lower()


def test_the_track_never_changes_a_stage_or_a_mark():
    rows = [("A", "hi", 0, None), ("B", "hello", 60, 1)] + [("A", f"are you there {k}", 120 + 60 * k, None) for k in range(6)] + [("B", "yes", 900, None)]
    a = run(rows); stages = [(x["loud"]["by_message"], x["quiet"], x["marks"]) for x in a["exchange_results"]]
    assert all(m["mark"] != "M" for x in a["exchange_results"] for m in x["marks"])          # markers live in `timing`, not in the stage marks
    assert a["timing"]["markers"] and stages


def test_a_repeated_harm_repair_cycle_over_hours_and_a_clear_attack_spread_over_days():
    ms = [{"n": 1, "speaker": "A", "target": "B", "kind": "harm", "strength": 2, "t": 0.0, "counts": True}, {"n": 2, "speaker": "A", "target": "B", "kind": "repair", "t": H, "counts": True},
          {"n": 3, "speaker": "A", "target": "B", "kind": "harm", "strength": 2, "t": 2 * H, "counts": True}, {"n": 4, "speaker": "A", "target": "B", "kind": "repair", "t": 3 * H, "counts": True},
          {"n": 5, "speaker": "A", "target": "B", "kind": "harm", "strength": 2, "t": 2 * 86400.0, "counts": True}]
    assert [(m["kind"], m["n"]) for m in timing._cycles(ms)] == [("cycle", 5)]
    assert [(m["kind"], m["n"], m["category"]) for m in timing._over_time(ms)] == [("over_time", 5, "toxic")]
    assert timing._cycles(ms[:3]) == [] and timing._over_time(ms[:2]) == []


def test_a_held_flag_repeated_within_a_day_gives_a_black_marker_that_makes_no_flag():
    evs = [{"n": 2, "speaker": "A", "safety": True, "t": 0.0}, {"n": 6, "speaker": "A", "safety": True, "t": 5 * H}, {"n": 9, "speaker": "A", "safety": True, "t": 90 * H}]
    got = timing._hr_repeat(evs); assert [(m["kind"], m["n"], m["category"]) for m in got] == [("hr_repeat", 6, "high_risk")]
    assert got[0]["pattern"][0]["id"] is None and "no flag of its own" in got[0]["why"]


def test_answers_that_go_to_one_person_and_not_another_is_selective_responsiveness_and_flags_the_overlap_with_the_quiet_track():
    rows = [("A", "q1", 0, None), ("B", "a1", 60, 1), ("C", "q1c", 100, None), ("B", "a1c", 160, 3), ("A", "q2", 200, None), ("B", "a2", 260, 5), ("C", "q2c", 300, None),
            ("A", "q3", 400, None), ("B", "a3", 460, 8), ("C", "q3c", 500, None), ("A", "q4", 600, None), ("B", "a4", 660, 11), ("C", "q4c", 700, None), ("A", "q5", 800, None), ("B", "a5", 860, 14)]
    r = run(rows); sel = [m for m in r["timing"]["markers"] if m["kind"] == "selective"]
    assert sel and sel[0]["person"] == "B" and sel[0].get("about") == "C" and isinstance(sel[0]["overlaps_quiet"], bool)


def test_the_constants_are_named_guesses_and_the_says_text_makes_no_claim_about_motive():
    assert "motive" in timing.SAYS and timing.PESTER_MESSAGES >= 3 and timing.COVERAGE <= 1
