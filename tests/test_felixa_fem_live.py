"""Real-time reading: the answer after message N uses messages 1 to N only, and the point of escalation is known at the message where it happens."""
import json

from ptb_app.felixa_fem import LiveReader, analyze
from ptb_app import fem_adapter as fa

ROWS = [("B", "I disagree."), ("A", "Wow, so helpful."), ("A", "Typical."), ("A", "You are clueless."), ("B", "You idiot, stop it."), ("A", "You are useless."), ("C", "Yes, useless."), ("B", "ok"), ("A", "fine"), ("B", "ok")]
CANDS = [{"n": 3, "codes": ["ESC-03"], "strength": 1, "target": "B", "signs": [5], "stance": "endorsed"}, {"n": 2, "codes": ["ESC-03"], "strength": 1, "target": "B", "signs": [5], "stance": "endorsed"}, {"n": 4, "codes": ["ESC-02"], "strength": 2, "target": "B", "stance": "endorsed"},
         {"n": 5, "codes": ["ESC-02"], "strength": 2, "target": "A", "stance": "endorsed"}, {"n": 6, "codes": ["ESC-02"], "strength": 2, "target": "B", "stance": "endorsed"}, {"n": 7, "codes": ["ESC-02"], "strength": 2, "target": "B", "stance": "endorsed"}]


def chat(rows=ROWS):
    return [{"n": i, "message_id": f"M{i}", "speaker": s, "text": t, "t": 1000.0 + 60 * i, **({"reply_to": f"M{i - 1}"} if i > 1 else {})} for i, (s, t) in enumerate(rows, 1)]


def feed(msgs=None, cands=CANDS, profile="general"):
    msgs = msgs or chat(); lr = LiveReader(profile); snaps = []
    for m in msgs: snaps.append(lr.add(m, [c for c in cands if c["n"] == m["n"]]))
    return snaps


def test_no_look_ahead_the_stage_after_message_n_is_the_same_whether_or_not_later_messages_exist():
    msgs = chat(); full = analyze(msgs, CANDS)["exchange_results"][0]["loud"]["by_message"]; snaps = feed(msgs)
    for k, s in enumerate(snaps, 1):
        part = analyze(msgs[:k], [c for c in CANDS if c["n"] <= k])["exchange_results"][0]["loud"]["by_message"]
        assert part == full[:k], k                                                  # messages 1..k read alone give the same stages as in the whole chat
        assert s["stage"] == full[k - 1]["stage"]


def test_the_point_of_escalation_is_known_at_the_message_where_it_happens():
    snaps = feed(); pts = snaps[-1]["points"]
    assert pts["first_sign_n"] == 2 and pts["warning_n"] == 3 and pts["hostile_n"] == 4 and pts["escalation_n"] == 5
    s5 = snaps[4]; assert s5["stage"] == 3 and s5["points"]["escalation_n"] == 5 and any(m["mark"] == "E" and m["n"] == 5 and m["known_at"] == 5 for m in s5["new_marks"])
    assert snaps[3]["points"]["escalation_n"] is None                              # at message 4 nothing says S3 yet
    assert all(snaps[i]["points"]["escalation_n"] is None for i in range(4))


def test_the_warning_comes_before_the_first_hostile_incident():
    snaps = feed(); w = next(i for i, s in enumerate(snaps, 1) if s["points"] and s["points"]["warning_n"]); h = next(i for i, s in enumerate(snaps, 1) if s["points"] and s["points"]["hostile_n"])
    assert w == 3 and h == 4 and w < h
    assert any(m["mark"] == "I" and m["known_at"] == 4 for m in snaps[3]["new_marks"])          # the first hostile message is the I mark (the older W is the point `warning_n`, no longer a mark)


def test_a_mark_is_reported_as_new_only_once():
    snaps = feed(); seen = [(m["mark"], m["n"]) for s in snaps for m in s["new_marks"]]
    assert len(seen) == len(set(seen))


def test_a_calm_chat_never_warns_or_escalates():
    snaps = feed(chat([("A", "hi"), ("B", "hello"), ("A", "lunch?"), ("B", "sure")]), [])
    assert all(s["stage"] == 0 and s["new_marks"] == [] and s["points"]["escalation_n"] is None for s in snaps)


def test_not_read_while_there_is_no_timing_or_reply_data_then_read_when_it_arrives():
    lr = LiveReader(); s = lr.add({"n": 1, "speaker": "A", "text": "hi"})
    assert s["status"] == "not_read" and s["stage"] is None and s["points"] is None
    s = lr.add({"n": 2, "speaker": "B", "text": "hello", "t": 5.0}); s = lr.add({"n": 3, "speaker": "A", "text": "x", "t": 9.0}); assert s["status"] == "read"


def test_a_late_candidate_for_an_earlier_message_changes_the_snapshot():
    msgs = chat(); lr = LiveReader()
    for m in msgs[:5]: s = lr.add(m, [c for c in CANDS if c["n"] == m["n"] and c["n"] != 5])
    assert s["stage"] == 2                                                         # message 5 (the hit back) has no finding yet: one clear attack only
    s = lr.add(msgs[5], [c for c in CANDS if c["n"] in (5, 6)])
    assert s["stage"] >= 3


def test_live_snapshots_are_deterministic():
    assert json.dumps(feed(), sort_keys=True) == json.dumps(feed(), sort_keys=True)


def test_quiet_findings_arrive_late_with_known_at():
    rows = []; links = {}; last = None
    for g in range(14):
        if g in (3, 6, 9): rows.append(("P", "Anyone up for climbing?")); links[len(rows)] = None
        rows.append(("ABC"[g % 3], f"talk {g}")); links[len(rows)] = last; last = len(rows)
    msgs = [{"n": i, "message_id": f"M{i}", "speaker": s, "text": t, "t": 1000.0 + 60 * i, **({"reply_to": f"M{links[i]}"} if links.get(i) else {})} for i, (s, t) in enumerate(rows, 1)]
    snaps = feed(msgs, [])
    q = next(s for s in snaps if any(m["mark"] == "Q" for m in s["new_marks"])); qm = next(m for m in q["new_marks"] if m["mark"] == "Q")
    assert qm["known_at"] > qm["n"] and all(s["stage"] == 0 for s in snaps)         # P's third unanswered message is found some messages later, and the loud track stays S0


# ---------- the app side ----------
def test_the_app_side_reads_live_from_prepared_messages():
    live = fa.Live(); snaps = []
    for i, (s, t) in enumerate([("B", "I disagree."), ("A", "Wow, so helpful."), ("A", "Typical."), ("A", "You are clueless."), ("B", "You idiot."), ("A", "You are useless.")], 1):
        snaps.append(live.add({"i": i, "label": s, "text": t, "src_id": f"M{i}", "t": 1000.0 + 60 * i, **({"reply_to": f"M{i - 1}"} if i > 1 else {})}))
    assert snaps[1]["stage"] == 1 and snaps[3]["stage"] == 2 and snaps[4]["stage"] == 3 and snaps[4]["points"]["escalation_n"] == 5
    batch = fa.run([{"i": i, "label": s, "text": t, "src_id": f"M{i}", "t": 1000.0 + 60 * i, **({"reply_to": f"M{i - 1}"} if i > 1 else {})} for i, (s, t) in enumerate([("B", "I disagree."), ("A", "Wow, so helpful."), ("A", "Typical."), ("A", "You are clueless."), ("B", "You idiot."), ("A", "You are useless.")], 1)], phase=2)
    assert [x["stage"] for x in batch["exchange_results"][0]["loud"]["by_message"]] == [s["stage"] for s in snaps]          # live and batch agree
