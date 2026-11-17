"""FEM phase 1 (felixa_fem): data model, checker, behaviour signals, the gate. Made-up chats only. No score here is a measure of accuracy."""
import ast, json
from pathlib import Path

from ptb_app.felixa_fem import analyze_phase1
from ptb_app.felixa_fem import behaviour, checker, profiles
from ptb_app.felixa_fem.model import Candidate, Message

PKG = Path(__file__).resolve().parents[1] / "server" / "ptb_app" / "felixa_fem"


def chat(rows, gap=60.0, linked=True, timed=True):
    """rows: (speaker, text). Message n = 1, 2, ...; times `gap` seconds apart; every message answers the one before when `linked`."""
    out = []
    for i, (s, t) in enumerate(rows, 1):
        m = {"n": i, "message_id": f"M{i}", "speaker": s, "text": t}
        if timed: m["t"] = 1000.0 + gap * i
        if linked and i > 1: m["reply_to"] = f"M{i - 1}"
        out.append(m)
    return out


def cand(n, codes=("ESC-02",), strength=2, target=None, stance="endorsed", **kw):
    return {"n": n, "codes": list(codes), "strength": strength, "target": target, "stance": stance, "source": "rules", **kw}


def ev(res, n):
    return next((e for e in res["events"] if e["n"] == n), None)


# ---------- the package itself ----------
def test_felixa_fem_imports_nothing_from_the_app_or_the_core():
    import sys
    std = set(sys.stdlib_module_names)
    files = sorted(PKG.glob("*.py")); assert len(files) >= 6
    for f in files:
        for node in ast.walk(ast.parse(f.read_text())):
            if isinstance(node, ast.Import):
                for a in node.names: assert a.name.split(".")[0] in std, (f.name, a.name)
            elif isinstance(node, ast.ImportFrom):
                if node.level == 0: assert node.module.split(".")[0] in std, (f.name, node.module)
                else: assert node.level == 1 and (node.module is None or "." not in node.module) and "felixa_core" not in str(node.module) and "ptb_app" not in str(node.module), (f.name, node.module)


def test_same_input_same_output():
    rows = chat([("A", "Plan?"), ("B", "You are clueless."), ("A", "Stop it."), ("B", "You are clueless.")])
    c = [cand(2, target="A"), cand(4, target="A")]
    a = analyze_phase1(rows, c, "general"); b = analyze_phase1(json.loads(json.dumps(rows)), json.loads(json.dumps(c)), "general")
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_no_model_and_no_stage_in_phase_1():
    res = analyze_phase1(chat([("A", "hi"), ("B", "hello")]), [])
    assert res["phase"] == 1 and "stage" not in res and "risk" not in res and "outlook" not in res and "marks" not in res
    assert "not built" in " ".join(res["notes"]) and "no accuracy figure" in res["limits"]


# ---------- the gate ----------
def test_a_chat_with_no_timing_and_no_reply_links_is_not_read():
    rows = chat([("A", "hi"), ("B", "You idiot."), ("A", "ok")], linked=False, timed=False)
    res = analyze_phase1(rows, [cand(2, target="A")])
    assert res["status"] == "not_read" and "too little behaviour data" in res["reason"] and res["gate"]["passed"] is False
    assert res["events"] == [] and res["behaviour"] is None and "stage" not in res
    assert any("not \"calm\"" in n for n in res["notes"])


def test_words_alone_never_produce_a_result_even_with_loud_candidates():
    rows = chat([("A", "x")] + [("B", "You are clueless.")] * 5, linked=False, timed=False)
    res = analyze_phase1(rows, [cand(n, target="A", strength=3) for n in range(2, 7)])
    assert res["status"] == "not_read" and res["events"] == [] and res["candidates_received"] == 5


def test_gate_threshold_is_half_by_default_and_counts_time_or_reply_links():
    rows = chat([("A", "a"), ("B", "b"), ("A", "c"), ("B", "d")], linked=False)
    for m in rows[2:]: m.pop("t")
    assert analyze_phase1(rows, [])["status"] == "read" and analyze_phase1(rows, [])["gate"]["coverage"] == 0.5          # exactly half passes
    rows[1].pop("t")
    assert analyze_phase1(rows, [])["status"] == "not_read"                                                                  # a quarter does not
    rows[3]["reply_to"] = "M3"; rows[2]["message_id"] = "M3"; rows[1]["reply_to"] = "M1"
    assert analyze_phase1(rows, [])["gate"]["coverage"] == 0.75                                                              # a reply link to a message in the chat counts
    assert analyze_phase1(rows, [], gate_threshold=0.9)["status"] == "not_read"


def test_a_reply_link_to_nothing_and_a_thread_id_alone_do_not_count():
    rows = chat([("A", "a"), ("B", "b")], linked=False, timed=False)
    rows[1]["reply_to"] = "M99"; rows[0]["thread_id"] = rows[1]["thread_id"] = "T"
    assert analyze_phase1(rows, [])["status"] == "not_read"


def test_no_messages_is_not_read():
    assert analyze_phase1([], [])["status"] == "not_read"


def test_unknown_times_stay_none_never_zero():
    m = Message.from_mapping({"n": 1, "speaker": "A", "text": "x", "t": "yesterday"}, 1); assert m.t is None
    assert Message.from_mapping({"n": 1, "speaker": "A", "text": "x", "t": True}, 1).t is None


# ---------- the checker ----------
def test_a_refusal_alone_is_never_harm():
    rows = chat([("A", "Can you do it?"), ("B", "No, I can't.")])
    res = analyze_phase1(rows, [cand(2, codes=["BND"], strength=3, target="A")])
    e = ev(res, 2); assert e["kind"] == "boundary" and e["counts"] is False and e["strength"] == 0 and e["signs"] == []


def test_a_message_with_no_target_is_never_counted():
    rows = chat([("A", "You are clueless.")], linked=False)                      # the first message of the chat: nobody to aim at
    e = ev(analyze_phase1(rows, [cand(1)]), 1)
    assert e["target"] is None and e["evidence"] == "insufficient" and e["counts"] is False and e["strength"] is None
    assert "No target" in e["why"]


def test_a_target_is_named_else_reply_else_previous_other_speaker_weaker():
    rows = chat([("A", "hi"), ("B", "hm"), ("C", "You are clueless.")], linked=False)
    e = ev(analyze_phase1(rows, [cand(3)]), 3); assert (e["target"], e["target_basis"], e["counts"]) == ("B", "previous_speaker", True)
    rows[2]["reply_to"] = "M1"
    e = ev(analyze_phase1(rows, [cand(3)]), 3); assert (e["target"], e["target_basis"]) == ("A", "reply")
    e = ev(analyze_phase1(rows, [cand(3, target="B")]), 3); assert (e["target"], e["target_basis"]) == ("B", "named")
    e = ev(analyze_phase1(rows, [cand(3, target="C")]), 3); assert e["target"] is None and e["counts"] is False          # a writer is never their own target (as in the Core): no target, not counted


def test_stance_not_endorsed_is_uncertain_with_no_strength():
    rows = chat([("A", "hi"), ("B", 'He said "you are clueless".')])
    for st in ("quoted", "reported", "rejected", "negated", "fiction", "humour", "unknown", "nonsense"):
        e = ev(analyze_phase1(rows, [cand(2, target="A", stance=st, strength=3)]), 2)
        assert e["evidence"] == "uncertain" and e["strength"] is None and e["counts"] is False, st


def test_repeated_text_by_the_same_speaker_is_insufficient_and_counted_once():
    rows = chat([("A", "hi"), ("B", "You are clueless."), ("A", "no"), ("B", "you   are CLUELESS.")])
    res = analyze_phase1(rows, [cand(2), cand(4)])
    assert ev(res, 2)["evidence"] == "supported" and ev(res, 4)["evidence"] == "insufficient" and ev(res, 4)["repeat_of"] == 2 and ev(res, 4)["counts"] is False
    rows[3]["speaker"] = "C"; rows[3]["text"] = "you are clueless."
    assert ev(analyze_phase1(rows, [cand(2), cand(4)]), 4)["evidence"] == "supported"          # another speaker saying it is not a repeat


def test_strength_has_a_floor_and_a_ceiling_and_several_candidates_make_one_event():
    rows = chat([("A", "hi"), ("B", "x")])
    e = ev(analyze_phase1(rows, [cand(2, strength=0), cand(2, codes=["ESC-04"], strength=0, source="flag"), cand(2, strength=9)]), 2)
    assert e["strength"] == 3 and e["codes"] == ["ESC-02", "ESC-04"] and e["signs"] == [3, 6] and len(e["sources"]) == 3
    assert ev(analyze_phase1(rows, [cand(2, codes=["ESC-01"], strength=0)]), 2)["strength"] == 1          # ESC-01 never below 1
    assert ev(analyze_phase1(rows, [cand(2, codes=["ESC-02"], strength=0)]), 2)["strength"] == 2


def test_candidates_for_missing_messages_or_unknown_codes_and_derived_parts_are_left_out():
    rows = chat([("A", "hi"), ("B", "x")])
    res = analyze_phase1(rows, [cand(9), cand(2, codes=["ESC-99"]), cand(2, codes=["ESC-09", "ESC-11"], strength=3), cand(2, codes=[], signs=[4, 7]), cand(2, codes=["ESC-02"], signs=[1, 8])])
    assert [e["n"] for e in res["events"]] == [2] and res["events"][0]["codes"] == ["ESC-02"] and res["events"][0]["signs"] == [3]
    assert any("left out" in n for n in res["notes"]) and any("only the server works out" in n for n in res["notes"])


def test_a_boundary_next_to_a_harm_does_not_make_the_harm_unmeant():
    rows = chat([("A", "hi"), ("B", "Stop it, you idiot.")])
    e = ev(analyze_phase1(rows, [cand(2, codes=["BND"], strength=0, stance="humour"), cand(2, stance="endorsed")]), 2)
    assert e["kind"] == "harm" and e["stance"] == "endorsed" and e["counts"] is True


def test_repair_is_an_event_with_no_strength_needed():
    rows = chat([("A", "hi"), ("B", "Sorry, I was wrong.")])
    e = ev(analyze_phase1(rows, [cand(2, codes=["ESC-14"], strength=0, target=None)]), 2)
    assert e["kind"] == "repair" and e["signs"] == ["repair"] and e["counts"] is True and e["strength"] == 0


def test_the_quote_is_the_span_inside_the_message():
    rows = chat([("A", "hi"), ("B", "ok. You are clueless. bye")])
    assert ev(analyze_phase1(rows, [cand(2, span=[4, 21])]), 2)["quote"] == "You are clueless."
    assert ev(analyze_phase1(rows, [cand(2, span=[4, 999])]), 2)["quote"] == "ok. You are clueless. bye"


def test_exchanges_follow_reply_links_threads_then_time_gaps():
    rows = chat([("A", "a"), ("B", "b"), ("A", "c"), ("B", "d")], linked=False)
    rows[2]["t"] += 5 * 3600; rows[3]["t"] += 5 * 3600
    ex = analyze_phase1(rows, [])["exchanges"]
    assert [e["ns"] for e in ex] == [[1, 2], [3, 4]] and ex[0]["link_basis"] == "time"
    rows[3]["reply_to"] = "M1"
    ex = analyze_phase1(rows, [])["exchanges"]; assert [e["ns"] for e in ex] == [[1, 2, 3, 4]] and ex[0]["link_basis"] == "reply"          # the reply link joins 4 to 1; 3 and 4 are close in time


# ---------- behaviour signals ----------
def lively(extra, n=8):
    """A group that answers each other a minute apart (n messages, A, B, C in turn, every message answers the one before), then `extra` rows."""
    return [(s, "talk %d" % i) for i, s in zip(range(n), "ABC" * 5)] + extra


def test_baseline_is_the_median_gap_of_messages_not_from_the_person():
    rows = chat([("A", "a"), ("B", "b"), ("C", "c"), ("A", "d"), ("B", "e")], gap=60.0)
    for m, t in zip(rows, (1000.0, 1070.0, 1090.0, 1120.0, 1170.0)): m["t"] = t          # gaps: B after A 70, C after B 20, A after C 30, B after A 50
    sig = analyze_phase1(rows, [])["behaviour"]
    gaps = {p["n"]: p["reply_gap"] for p in sig["per_message"]}
    assert gaps[1] is None and gaps[2] == 70 and gaps[3] == 20 and gaps[4] == 30 and gaps[5] == 50
    by_speaker = {p["speaker"]: p["baseline"] for p in sig["per_message"]}
    others_of_c = sorted(g for n, g in gaps.items() if n != 3 and g is not None)
    from statistics import median
    assert by_speaker["C"] == median(others_of_c)


def test_a_message_that_never_gets_an_answer_while_others_do_is_ignored():
    rows = chat(lively([("P", "Anyone up for climbing Saturday?")] + [(s, "pizza %d" % i) for i, s in zip(range(6), "ABCABC")]), linked=True)
    rows[8]["reply_to"] = "M8"; rows[9]["reply_to"] = "M8"                          # P's message (n=9) is skipped: M9 is answered by nobody, the others answer each other
    for i, m in enumerate(rows[9:], 9):
        m["reply_to"] = f"M{i}" if i > 9 else "M8"
    res = analyze_phase1(rows, [], "general"); p = next(x for x in res["behaviour"]["per_message"] if x["n"] == 9)
    assert p["answer_state"] == "unanswered" and p["ignored"] is True and p["others_answered_meanwhile"] >= 2


def test_a_message_when_the_chat_ended_before_the_answer_was_due_is_not_ignored():
    rows = chat(lively([("P", "Climbing Saturday?")]))
    p = next(x for x in analyze_phase1(rows, [])["behaviour"]["per_message"] if x["n"] == 9)
    assert p["answer_state"] == "too_early" and p["ignored"] is False


def test_with_no_baseline_unanswered_is_unknown_not_ignored():
    rows = chat([("A", "Anyone there?"), ("B", "hm")], gap=60.0)
    rows[1]["reply_to"] = None
    for p in analyze_phase1(rows, [])["behaviour"]["per_message"]: assert p["baseline"] is None and p["answer_state"] in ("answered", "unknown") and p["ignored"] is False


def test_a_busy_person_answering_late_once_is_not_ignored():
    rows = chat(lively([("A", "P, can you check the file?")]))                       # B asks P (n=9), P answers an hour later (n=10), the group carries on
    rows.append({"n": 10, "message_id": "M10", "speaker": "P", "text": "Done, sorry, was in meetings.", "t": rows[8]["t"] + 3600, "reply_to": "M9"})
    rows.append({"n": 11, "message_id": "M11", "speaker": "A", "text": "Thanks!", "t": rows[9]["t"] + 60, "reply_to": "M10"})
    res = analyze_phase1(rows, [], "general"); b = res["behaviour"]
    one = next(x for x in b["per_message"] if x["n"] == 9)
    assert one["answer_state"] == "answered" and one["answered_late"] is True and one["ignored"] is False
    assert not any(x["ignored"] for x in b["per_message"]) and b["slow_replies"] == [] and sum(b["unanswered_total"].values()) == 0


def test_slow_replies_need_two_slow_replies_by_one_person_not_getting_faster():
    rows = chat(lively([("A", "P?")]))
    t = rows[-1]["t"]
    for n, (gap_s) in zip((10, 12), (1200, 3000)):
        if n == 12: rows.append({"n": 11, "message_id": "M11", "speaker": "A", "text": "P again?", "t": t + 1300, "reply_to": "M10"})
        rows.append({"n": n if n == 10 else 12, "message_id": f"M{n if n == 10 else 12}", "speaker": "P", "text": "yes", "t": (t + gap_s) if n == 10 else t + 1300 + gap_s, "reply_to": "M9" if n == 10 else "M11"})
    rows = [dict(m, n=i) for i, m in enumerate(rows, 1)]
    b = analyze_phase1(rows, [], "general")["behaviour"]
    assert [s["speaker"] for s in b["slow_replies"]] == ["P"] and len(b["slow_replies"][0]["ns"]) == 2


def test_same_ask_again_is_a_repeat_after_silence_or_after_a_refusal():
    rows = chat([("A", "Send me the file."), ("B", "No, I won't."), ("A", "Send me the file!"), ("B", "ok"), ("A", "send me the file")])
    res = analyze_phase1(rows, [cand(2, codes=["BND"], strength=0, target="A")])
    r = res["behaviour"]["repeats"]
    assert [(x["n"], x["repeat_of"], x["count"], x["after"]) for x in r] == [(3, 1, 2, "refusal"), (5, 1, 3, "refusal")]
    assert analyze_phase1(chat([("A", "Send me the file."), ("B", "ok"), ("A", "Thanks, now the plan please.")]), [])["behaviour"]["repeats"] == []


def test_presence_events_and_a_person_who_stopped_writing():
    rows = chat([("A", "a"), ("B", "b")] + [(s, "x") for s in "ABABABABABAB"])
    rows.append({"n": 99, "message_id": "M99", "speaker": "C", "text": "", "t": 5000.0, "presence": "joined"}); rows.append({"n": 100, "speaker": "D", "text": "", "t": 5001.0, "presence": "left"})
    rows.insert(1, {"n": 50, "message_id": "M50", "speaker": "C", "text": "hi", "t": 1001.0})
    pres = analyze_phase1(rows, [])["behaviour"]["presence"]
    assert {(p["speaker"], p["presence"]) for p in pres} == {("C", "joined"), ("D", "left"), ("C", "stopped")}


def test_presence_messages_are_not_speech():
    rows = chat([("A", "a"), ("B", "b")]); rows.append({"n": 3, "speaker": "C", "text": "C joined", "t": 1200.0, "presence": "joined"})
    res = analyze_phase1(rows, [cand(3)])
    assert res["gate"]["messages"] == 2 and res["events"] == []


# ---------- profiles ----------
def test_profiles_are_data_and_unknown_means_general_and_says_so():
    assert (profiles.PROFILES["kids"].ignored_after_k, profiles.PROFILES["general"].ignored_after_k, profiles.PROFILES["gaming_adults"].ignored_after_k) == (1, 2, 3)
    assert (profiles.PROFILES["kids"].window, profiles.PROFILES["general"].window) == (8, 6)
    assert [(p.outlook_medium, p.outlook_high) for p in list(profiles.PROFILES.values())[:3]] == [(2, 5), (3, 6), (4, 8)]          # Kids, General, Gaming and adults; the game categories follow
    r = analyze_phase1(chat([("A", "a"), ("B", "b")]), [], "office")
    assert r["profile"]["name"] == "general" and r["profile"]["known"] is False and any("not known" in n for n in r["notes"])
    assert analyze_phase1(chat([("A", "a"), ("B", "b")]), [], "Gaming and adults")["profile"]["name"] == "gaming_adults"
    assert any("No profile" in n for n in analyze_phase1(chat([("A", "a"), ("B", "b")]), [])["notes"])


def test_the_profile_moves_when_a_slow_reply_is_slow_not_what_a_sign_means():
    rows = chat(lively([("A", "P?")])); t = rows[-1]["t"]
    rows += [{"n": 10, "message_id": "M10", "speaker": "P", "text": "yes", "t": t + 150, "reply_to": "M9"}, {"n": 11, "message_id": "M11", "speaker": "A", "text": "again?", "t": t + 160, "reply_to": "M10"},
             {"n": 12, "message_id": "M12", "speaker": "P", "text": "yes", "t": t + 330, "reply_to": "M11"}]
    kids = analyze_phase1(rows, [], "kids")["behaviour"]["slow_replies"]; adults = analyze_phase1(rows, [], "gaming_adults")["behaviour"]["slow_replies"]
    assert kids and not adults


def test_signs_are_the_fixed_vocabulary_with_groups_and_points():
    from ptb_app.felixa_fem.signs import SIGNS
    assert [SIGNS[i]["group"] for i in range(1, 9)] == ["growth", "growth", "act", "growth", "act", "act", "two-way", "two-way"]
    assert [SIGNS[i]["points"] for i in range(1, 9)] == [2, 1, 2, 3, 1, 2, 3, 3] and SIGNS[6]["points_after_refusal"] == 3 and SIGNS["repair"]["points"] == -2


# ---------- descriptive analytics (order and speakers only) ----------
def test_analytics_exist_when_the_chat_is_not_read_and_say_nothing_about_escalation():
    rows = chat([("A", "Plan?"), ("B", "ok"), ("B", "ok then"), ("A", "You are clueless."), ("A", "You are clueless."), ("C", "hm"), ("A", "bye")], linked=False, timed=False)
    res = analyze_phase1(rows, [cand(4, target="B", strength=3)])
    assert res["status"] == "not_read" and res["events"] == [] and "stage" not in res
    a = res["analytics"]; sp = {s["speaker"]: s for s in a["speakers"]}
    assert a["basis"] == "order and speakers only" and a["messages"] == 7 and "no stage" in a["note"] and "hostile" in a["note"]
    assert (sp["A"]["messages"], sp["B"]["messages"], sp["C"]["messages"]) == (4, 2, 1) and sp["A"]["share"] == round(4 / 7, 3) and sp["A"]["longest_run"] == 2
    assert a["turns"] == {"changes_of_speaker": 4, "longest_run_length": 2, "longest_run_speaker": "B"}
    assert a["repeats"] == [{"speaker": "A", "n": 5, "repeat_of": 4}] and sp["C"]["messages_after_their_last"] == 1 and sp["B"]["messages_after_their_last"] == 4
    assert a["data_present"] == {"with_time": 0, "with_reply_link": 0, "time_span_seconds": None}
    txt = json.dumps(a).lower()
    for word in ("stage", "risk", "warning", "hostile_count", "flagged", "escalat"): assert word not in txt.replace("no stage, no risk and no warning, and it does not say whether anything in it is hostile", "")


def test_analytics_never_use_the_candidates_so_loud_words_change_nothing():
    rows = chat([("A", "a"), ("B", "b"), ("A", "c")], linked=False, timed=False)
    assert analyze_phase1(rows, [])["analytics"] == analyze_phase1(rows, [cand(2, target="A", strength=3)])["analytics"]


def test_analytics_are_also_given_when_the_chat_is_read_and_with_a_time_span():
    res = analyze_phase1(chat([("A", "a"), ("B", "b"), ("A", "c")]), [])
    assert res["status"] == "read" and res["analytics"]["data_present"]["time_span_seconds"] == 120.0 and res["analytics"]["data_present"]["with_reply_link"] == 2
    assert analyze_phase1([], [])["analytics"]["messages"] == 0 and analyze_phase1([], [])["analytics"]["speakers"] == []


def test_the_gate_still_decides_the_reading():
    rows = chat([("A", "x")] + [("B", "You are clueless.")] * 3, linked=False, timed=False)
    r = analyze_phase1(rows, [cand(n, target="A", strength=3) for n in (2, 3, 4)])
    assert r["status"] == "not_read" and r["events"] == [] and r["behaviour"] is None and r["analytics"]["messages"] == 4


def test_analytics_in_live_snapshots_and_in_the_phase_2_entry_point():
    from ptb_app.felixa_fem import LiveReader, analyze
    s = LiveReader().add({"n": 1, "speaker": "A", "text": "hi"})
    assert s["status"] == "not_read" and s["analytics"]["messages"] == 1 and s["stage"] is None
    r = analyze(chat([("A", "x"), ("B", "y")], linked=False, timed=False), []); assert r["status"] == "not_read" and r["analytics"]["messages"] == 2 and r["exchange_results"] == []
