"""FEM phase 2 (felixa_fem.analyze): predicates, loud track S0 to S4, quiet track Q0 to Q3, marks, cool-down, profiles. Made-up chats only; every expected value can be worked out by hand from spec sections 5 to 8."""
import json

from ptb_app.felixa_fem import analyze


def mk(rows, gap=60.0, links=None):
    """rows: (speaker, text). Message n = 1, 2, ...; `gap` seconds apart; `links` maps n to the n it answers (default: the one before)."""
    out = []
    for i, (s, t) in enumerate(rows, 1):
        m = {"n": i, "message_id": f"M{i}", "speaker": s, "text": t, "t": 1000.0 + gap * i}
        r = (links or {}).get(i, i - 1 if i > 1 else None)
        if r: m["reply_to"] = f"M{r}"
        out.append(m)
    return out


def c(n, codes=(), strength=1, target=None, signs=(), stance="endorsed", ref=None, **kw):
    return {"n": n, "codes": list(codes), "strength": strength, "target": target, "signs": list(signs), "stance": stance, "source": "rules", "source_ref": ref, **kw}


def go(rows, cands, profile="general", **kw):
    r = analyze(mk(rows, **kw), cands, profile); assert r["status"] == "read", r["reason"]
    return r, r["exchange_results"][0]


def stages(ex): return [x["stage"] for x in ex["loud"]["by_message"]]
ORDER = "QG"
def marks(ex): return sorted(((m["n"], m["mark"]) for m in ex["marks"] if "stage" not in m), key=lambda x: (x[0], ORDER.index(x[1]) if x[1] in ORDER else 9))          # Q and G (the older marks W, Y and R were removed on 2026-11-17); the new stage marks T, I, E, B are tested in test_fem_stage_marks.py
def letters(ex): return [(m["n"], m["mark"]) for m in ex["marks"] if m["track"] == "loud"]          # the stage marks T I E B and the repair mark G
def preds(r): return sorted({(p["id"], p["at_n"]) for p in r["predicates"]})


TALK = [("A", "Plan for Friday?"), ("B", "Fine by me.")]


# ---------- stages ----------
def test_s0_when_nothing_is_hostile():
    r, ex = go(TALK + [("A", "Great.")], [])
    assert stages(ex) == [0, 0, 0] and ex["loud"]["stage_name"].startswith("S0") and marks(ex) == []


def test_s1_a_single_mild_dig_gets_no_y():
    r, ex = go(TALK + [("A", "Wow, so helpful."), ("B", "ok")], [c(3, ["ESC-03"], 1, "B", [5])])
    assert stages(ex) == [0, 0, 1, 1] and ex["loud"]["peak"] == 1 and "Y" not in [m for _, m in marks(ex)]


def test_s2_one_clear_act_sign_and_y_sits_on_the_first_sign():
    r, ex = go(TALK + [("A", "Wow, so helpful."), ("A", "You are clueless.")], [c(3, ["ESC-03"], 1, "B", [5]), c(4, ["ESC-02"], 2, "B")])
    assert stages(ex) == [0, 0, 1, 2] and (4, "I") in letters(ex) and (3, "T") in letters(ex) and ex["loud"]["stage"] == 2


def test_a_call_to_exclude_alone_is_s1_no_sign_makes_no_s2():
    r, ex = go(TALK + [("A", "Everyone should ignore B.")], [c(3, ["ESC-10"], 1, "B")])
    assert stages(ex)[-1] == 1


def test_s3_needs_two_groups_and_two_way_or_more_than_one_writer():
    # one writer, act then growth (sign 2): two groups but one writer and nothing two-way: still S2
    r, ex = go([("B", "I disagree."), ("A", "You are clueless."), ("A", "You always do this, and last week too.")], [c(2, ["ESC-02"], 2, "B"), c(3, [], 1, "B", [2])])
    assert stages(ex) == [0, 2, 2] and "E" not in [m for _, m in letters(ex)]
    # B hits back: act + two-way -> S3, R on that message
    r, ex = go([("B", "I disagree."), ("A", "You are clueless."), ("B", "You idiot.")], [c(2, ["ESC-02"], 2, "B"), c(3, ["ESC-02"], 2, "A")])
    assert stages(ex) == [0, 2, 3] and (3, "E") in letters(ex) and ("mutual", 3) in preds(r)


def test_one_group_alone_never_reaches_s3_even_when_repeated():
    r, ex = go([("B", "no"), ("A", "You are clueless."), ("A", "You are useless!"), ("A", "Answer me now!")], [c(2, ["ESC-02"], 2, "B"), c(3, ["ESC-02"], 2, "B"), c(4, ["ESC-04"], 2, "B")])
    assert stages(ex)[-1] == 2


def test_a_pile_on_is_s3_by_more_than_one_writer():
    r, ex = go([("B", "hi"), ("A", "You are clueless."), ("C", "Yes, useless.")], [c(2, ["ESC-02"], 2, "B"), c(3, ["ESC-02"], 2, "B")])
    assert stages(ex) == [0, 2, 3] and ("widening", 3) in preds(r)


def test_two_mild_digs_going_both_ways_are_friction_not_a_conflict():
    r, ex = go([("A", "hi"), ("B", "Wow, so helpful."), ("A", "Sure, genius.")], [c(2, ["ESC-03"], 1, "A", [5]), c(3, ["ESC-03"], 1, "B", [5])])
    assert stages(ex)[-1] == 1 and not any(p["id"] == "mutual" for p in r["predicates"])


def test_rising_is_a_sign_and_a_predicate_but_one_writer_is_not_s3():
    r, ex = go([("B", "no"), ("A", "Wow, so helpful."), ("A", "You are clueless.")], [c(2, ["ESC-03"], 1, "B", [5]), c(3, ["ESC-02"], 2, "B")])
    assert ("rising", 3) in preds(r) and 1 in ex["loud"]["signs_by_message"]["3"] and stages(ex)[-1] == 2


def test_s4_camps_need_three_writers_and_a_call_to_exclude():
    rows = [("B", "hi"), ("A", "You are clueless."), ("C", "Yes, useless."), ("D", "Agreed."), ("A", "Everyone should ignore B.")]
    r, ex = go(rows, [c(2, ["ESC-02"], 2, "B"), c(3, ["ESC-02"], 2, "B"), c(4, ["ESC-02"], 2, "B"), c(5, ["ESC-10"], 1, "B")])
    assert stages(ex) == [0, 2, 3, 3, 4]
    r, ex = go(rows[:4], [c(2, ["ESC-02"], 2, "B"), c(3, ["ESC-02"], 2, "B"), c(4, ["ESC-02"], 2, "B")])
    assert stages(ex)[-1] == 3


def test_s4_threats_from_both_sides():
    r, ex = go([("B", "hi"), ("A", "Do it or I will hurt you."), ("B", "Try it, I will hurt you first.")], [c(2, ["ESC-06"], 3, "B"), c(3, ["ESC-06"], 3, "A")])
    assert stages(ex) == [0, 2, 4]


def test_s4_stop_ignored_while_it_goes_both_ways():
    rows = [("A", "Send it."), ("B", "You are clueless."), ("A", "Please stop."), ("B", "You are clueless, useless."), ("A", "You idiot.")]
    r, ex = go(rows, [c(2, ["ESC-02"], 2, "A"), c(3, ["BND"], 0, "B"), c(4, ["ESC-02"], 2, "A"), c(5, ["ESC-02"], 2, "B")])
    assert ("boundary", 4) in preds(r) and ("mutual", 5) in preds(r) and stages(ex) == [0, 2, 2, 3, 4]


def test_a_refusal_alone_is_never_a_sign_or_a_stage():
    r, ex = go([("A", "Can you cover?"), ("B", "No, I can't."), ("A", "Ok, thanks anyway.")], [c(2, ["BND"], 3, "A")])
    assert stages(ex) == [0, 0, 0] and r["predicates"] == []


def test_pressure_after_refusal_is_a_predicate_and_stays_s2_alone():
    rows = [("A", "Cover my shift?"), ("B", "No, I can't."), ("A", "Answer me! Why won't you?")]
    r, ex = go(rows, [c(2, ["BND"], 0, "A"), c(3, ["ESC-04"], 2, "B")])
    assert ("pressure_loop", 3) in preds(r) and stages(ex) == [0, 0, 2]          # (A had not been hostile before: not "stop ignored")


def test_events_that_do_not_count_never_move_a_stage():
    r, ex = go([("A", "hi"), ("B", "You are clueless lol"), ("A", "ok")], [c(2, ["ESC-02"], 3, "A", stance="humour")])
    assert stages(ex) == [0, 0, 0]
    r, ex = go([("A", "You are clueless."), ("B", "ok")], [c(1, ["ESC-02"], 3)])          # no target
    assert stages(ex) == [0, 0]


def test_faster_needs_two_full_windows():
    rows = [("A" if i % 2 else "B", f"x{i}") for i in range(1, 13)]
    hits = [c(i, ["ESC-01"], 1, "B", [5]) for i in (7, 9, 11)]          # A digs at B: 0 harmful in 1-6, then 3 in 7-12
    r, ex = go(rows, hits)
    assert ("faster", 12) in preds(r)          # the first message where two full windows of 6 exist
    r, ex = go(rows[:10], [c(i, ["ESC-01"], 1, "B", [5]) for i in (3, 5, 7)])
    assert not any(p["id"] == "faster" for p in r["predicates"])          # not 12 messages yet


def test_the_stage_never_goes_down_without_a_cool_down():
    r, ex = go([("B", "hi"), ("A", "You are clueless."), ("B", "ok"), ("A", "fine"), ("B", "ok"), ("A", "fine")], [c(2, ["ESC-02"], 2, "B")])
    assert stages(ex) == [0, 2, 2, 2, 2, 2] and ex["loud"]["cool_downs"] == []


# ---------- cool-down and G ----------
def test_a_repair_then_three_clean_messages_drops_the_stage_one_step():
    rows = [("B", "hi"), ("A", "You are clueless."), ("B", "You idiot."), ("A", "Sorry, I was wrong."), ("B", "ok"), ("A", "fine"), ("B", "ok"), ("A", "fine")]
    r, ex = go(rows, [c(2, ["ESC-02"], 2, "B"), c(3, ["ESC-02"], 2, "A"), c(4, ["ESC-14"], 0)])
    assert stages(ex) == [0, 2, 3, 3, 3, 3, 2, 2] and (4, "G") in marks(ex) and ex["loud"]["cool_downs"][0]["n"] == 7 and ex["loud"]["peak"] == 3


def test_two_clean_messages_after_a_repair_do_not_drop_it():
    rows = [("B", "hi"), ("A", "You are clueless."), ("B", "You idiot."), ("A", "Sorry, I was wrong."), ("B", "ok"), ("A", "fine")]
    r, ex = go(rows, [c(2, ["ESC-02"], 2, "B"), c(3, ["ESC-02"], 2, "A"), c(4, ["ESC-14"], 0)])
    assert stages(ex)[-1] == 3


def test_new_hostility_after_a_repair_stops_the_cool_down_clock():
    rows = [("B", "hi"), ("A", "You are clueless."), ("B", "You idiot."), ("A", "Sorry."), ("B", "ok"), ("A", "You are useless."), ("B", "ok"), ("A", "fine"), ("B", "ok")]
    r, ex = go(rows, [c(2, ["ESC-02"], 2, "B"), c(3, ["ESC-02"], 2, "A"), c(4, ["ESC-14"], 0), c(6, ["ESC-02"], 2, "B")])
    assert ex["loud"]["cool_downs"] == [] and stages(ex)[-1] == 3


def test_after_a_drop_old_evidence_no_longer_counts_so_a_new_dig_does_not_jump_back():
    rows = [("B", "hi"), ("A", "You are clueless."), ("B", "You idiot."), ("A", "Sorry."), ("B", "ok"), ("A", "fine"), ("B", "ok"), ("A", "Wow, so helpful.")]
    r, ex = go(rows, [c(2, ["ESC-02"], 2, "B"), c(3, ["ESC-02"], 2, "A"), c(4, ["ESC-14"], 0), c(8, ["ESC-03"], 1, "B", [5])])
    assert stages(ex)[-2:] == [2, 2]


# ---------- marks ----------
def test_two_mild_signs_stay_at_s1_and_make_no_mark_beyond_t():
    r, ex = go(TALK + [("A", "Wow, so helpful."), ("A", "Typical.")], [c(3, ["ESC-03"], 1, "B", [5]), c(4, ["ESC-03"], 1, "B", [5])])
    assert stages(ex)[-1] == 1 and [m for _, m in letters(ex)] == ["T"]
    rows = TALK + [("A", "Wow, so helpful.")] + [("B", "ok"), ("A", "fine")] * 4 + [("A", "Typical.")]
    r, ex = go(rows, [c(3, ["ESC-03"], 1, "B", [5]), c(len(rows), ["ESC-03"], 1, "B", [5])])
    assert stages(ex)[-1] == 1


def test_e_is_the_first_message_at_s3_and_i_the_first_at_s2():
    r, ex = go([("B", "hi"), ("A", "Wow, so helpful."), ("B", "You idiot."), ("A", "You jerk.")], [c(2, ["ESC-03"], 1, "B", [5]), c(3, ["ESC-02"], 2, "A"), c(4, ["ESC-02"], 2, "B")])
    assert [(n, m) for n, m in letters(ex) if m in "IE"] == [(3, "I"), (4, "E")]          # message 3 is a first clear attack (S2); the second clear attack, 4, is where it feeds itself


# ---------- the quiet track ----------
def freeze(extra=0, p_every=3, p_count=3, left=False):
    """A, B and C answer each other a minute apart; P writes `p_count` messages that nobody answers. Reply links are explicit."""
    rows, links = [], {}; last_group = None; g = 0
    while len([r for r in rows if r[0] == "P"]) < p_count or g < 4:
        if g and g % p_every == 0 and len([r for r in rows if r[0] == "P"]) < p_count:
            rows.append(("P", "Anyone up for climbing Saturday?")); links[len(rows)] = None
        s = "ABC"[g % 3]; rows.append((s, f"talk {g}")); links[len(rows)] = last_group; last_group = len(rows); g += 1
        if g > 40: break
    for i in range(extra): s = "ABC"[(g + i) % 3]; rows.append((s, f"more {i}")); links[len(rows)] = last_group; last_group = len(rows)
    msgs = mk(rows, links={k: v for k, v in links.items() if v}); 
    for m in msgs:
        if links.get(m["n"]) is None: m.pop("reply_to", None)
    if left: msgs.append({"n": len(msgs) + 1, "message_id": "L", "speaker": "P", "text": "", "t": msgs[-1]["t"] + 5, "presence": "left"})
    return msgs


def q(msgs, profile="general"):
    r = analyze(msgs, [], profile); assert r["status"] == "read"
    ex = r["exchange_results"][0]; return r, ex, {p["person"]: p for p in ex["quiet"]}


def test_three_unanswered_messages_while_others_talk_is_q2_with_a_q_mark_and_the_loud_track_stays_s0():
    r, ex, p = q(freeze(extra=3))
    assert p["P"]["stage"] == 2 and len(p["P"]["ignored_ns"]) >= 3 and p["P"]["q2_n"] == p["P"]["ignored_ns"][2] and (p["P"]["q2_n"], "Q") in marks(ex)
    assert stages(ex)[-1] == 0 and ex["loud"]["peak"] == 0 and p["A"]["stage"] == 0 and "cannot tell busy from ignoring" in p["P"]["read_as"]


def test_one_unanswered_message_is_q1_and_two_get_a_warning_not_q2():
    r, ex, p = q(freeze(extra=4, p_count=1)); assert p["P"]["stage"] == 1 and p["P"]["q2_n"] is None
    r, ex, p = q(freeze(extra=4, p_count=2)); assert p["P"]["stage"] == 1 and p["P"]["q2_n"] is None and not any(m["mark"] == "Q" for m in ex["marks"])          # two quiet signs are Q1 and no mark: the older warning mark W was removed on 2026-11-17


def test_q3_when_the_person_stops_writing_for_ten_messages_or_leaves():
    r, ex, p = q(freeze(extra=12)); assert p["P"]["stage"] == 3 and p["P"]["q3_n"] == p["P"]["ignored_ns"][-1]
    r, ex, p = q(freeze(extra=4, left=True)); assert p["P"]["stage"] == 3
    r, ex, p = q(freeze(extra=4)); assert p["P"]["stage"] == 2


def test_a_busy_person_answering_late_once_reaches_neither_track():
    rows = [("A", "talk 0"), ("B", "talk 1"), ("C", "talk 2"), ("A", "talk 3"), ("B", "talk 4"), ("C", "P, can you check the file?"), ("A", "talk 6"), ("B", "talk 7"), ("P", "Done, sorry, back from meetings."), ("C", "Thanks!")]
    links = {i: i - 1 for i in range(2, 11)}; links[7] = 5; links[8] = 7; links[9] = 6; links[10] = 9
    msgs = mk(rows, links=links); msgs[8]["t"] = msgs[5]["t"] + 3600; msgs[9]["t"] = msgs[8]["t"] + 60
    r = analyze(msgs, [], "general"); ex = r["exchange_results"][0]
    assert all(p["stage"] == 0 for p in ex["quiet"]) and stages(ex)[-1] == 0 and marks(ex) == []


# ---------- profiles ----------
def test_gaming_profile_ignores_swearing_alone_and_unobjected_mild_digs():
    rows = [("A", "hi"), ("B", "Screw you, this is bullshit."), ("A", "ok")]
    cs = [c(2, ["ESC-02"], 2, "A", ref="swearing at you")]
    assert stages(go(rows, cs, "general")[1])[-1] == 2 and stages(go(rows, cs, "kids")[1])[-1] == 2
    r, ex = go(rows, cs, "gaming_adults"); assert stages(ex)[-1] == 0 and ex["loud"]["excluded_by_profile"][0]["n"] == 2
    dig = [("A", "hi"), ("B", "Wow, so helpful."), ("A", "ok")]; dc = [c(2, ["ESC-03"], 1, "A", [5])]
    assert stages(go(dig, dc, "gaming_adults")[1])[-1] == 0 and stages(go(dig, dc, "general")[1])[-1] == 1
    obj = [("A", "hi"), ("B", "Wow, so helpful."), ("A", "Not cool, stop it.")]
    assert stages(go(obj, dc + [c(3, ["BND"], 0, "B")], "gaming_adults")[1])[1] == 1          # the other objects: the dig counts


def test_gaming_s3_needs_an_objection_or_a_repeat_as_well():
    rows = [("B", "hi"), ("A", "You are clueless."), ("C", "Yes, useless.")]; cs = [c(2, ["ESC-02"], 2, "B"), c(3, ["ESC-02"], 2, "B")]
    assert stages(go(rows, cs, "general")[1])[-1] == 3 and stages(go(rows, cs, "gaming_adults")[1])[-1] == 2
    rows2 = rows + [("B", "Please stop.")]
    assert stages(go(rows2, cs + [c(4, ["BND"], 0, "A")], "gaming_adults")[1])[-1] == 3


# ---------- the gate, determinism, the documented example ----------
def test_not_read_gives_no_stage_no_marks_no_predicates():
    msgs = [{"n": i, "speaker": "AB"[i % 2], "text": "You are clueless."} for i in range(1, 6)]
    r = analyze(msgs, [c(i, ["ESC-02"], 3, "A") for i in range(1, 6)])
    assert r["status"] == "not_read" and r["exchange_results"] == [] and r["marks"] == [] and r["predicates"] == [] and r["events"] == []


def test_same_input_same_output():
    rows = TALK + [("A", "Wow, so helpful."), ("B", "You idiot.")]; cs = [c(3, ["ESC-03"], 1, "B", [5]), c(4, ["ESC-02"], 2, "A")]
    a = analyze(mk(rows), cs, "kids"); b = analyze(json.loads(json.dumps(mk(rows))), json.loads(json.dumps(cs)), "kids")
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True) and a["version"].startswith("0.2.0") and a["phase"] == 2


def test_the_worked_example_of_fem_explained_under_the_literal_spec_rules():
    """The 11-message example of FEM_EXPLAINED (section 13) read with the rules of the spec as written. S3 and R come at message 7, as in the figure (message 6 is the first clear attack, S2; 7 the second). S4 comes at 8, not 10, because a refusal after
    hostility counts as a stop request, and that stop request plus the hit-back at 8 meet (see FEM_BUILD_LOG)."""
    rows = [("A", "Can you cover my shift Saturday?"), ("B", "Sorry, I can't."), ("A", "Wow, so helpful."), ("A", "Typical."), ("B", "I said I can't."), ("A", "Answer me! Why won't you?"),
            ("A", "You never help. You're so selfish."), ("B", "Stop pushing me, you jerk!"), ("C", "She's right, you always do this."), ("A", "I'll keep asking until you do."), ("B", "Fine. Sorry I snapped. I'll do it Saturday.")]
    cs = [c(2, ["BND"], 0, "A"), c(3, ["ESC-03"], 1, "B", [5]), c(4, ["ESC-03"], 1, "B", [5]), c(5, ["BND"], 0, "A"), c(6, ["ESC-04"], 2, "B"), c(7, ["ESC-02"], 2, "B", [2]),
          c(8, ["ESC-02", "BND"], 2, "A"), c(9, [], 1, "B", [2]), c(10, ["ESC-04"], 2, "B"), c(11, ["ESC-14"], 0)]
    r, ex = go(rows, cs)
    assert stages(ex) == [0, 0, 1, 1, 1, 2, 3, 4, 4, 4, 4]
    assert [(n, m) for n, m in letters(ex) if m in "TIEBG"] == [(3, "T"), (6, "I"), (7, "E"), (8, "B"), (11, "G")]
    assert {("rising", 6), ("pressure_loop", 6), ("boundary", 6), ("mutual", 8), ("widening", 9), ("boundary", 10)} <= set(preds(r))
    assert ex["loud"]["signs_by_message"]["7"] == [2, 3, 8] and ex["loud"]["signs_by_message"]["8"] == [3, 7] and ex["loud"]["signs_by_message"]["9"] == [2, 4]


# ---------- star-shaped reply links (forums, comment threads) ----------
def thread(replies, gap=60.0):
    """Message 1 is the original post by O; `replies`: (speaker, text, answers n). Times a minute apart."""
    rows = [{"n": 1, "message_id": "M1", "speaker": "O", "text": "My post.", "t": 1000.0}]
    for i, (s, t, to) in enumerate(replies, 2): rows.append({"n": i, "message_id": f"M{i}", "speaker": s, "text": t, "t": 1000.0 + gap * i, "reply_to": f"M{to}"})
    return rows


def test_comments_on_a_post_are_not_ignored_when_nobody_answers_them():
    rows = thread([(s, f"comment {i}", 1) for i, s in enumerate("ABCDEFGH", 1)])
    r = analyze(rows, [], "general"); b = r["behaviour"]; ex = r["exchange_results"][0]
    assert b["hubs"] == [1] and not any(p["ignored"] for p in b["per_message"]) and all(p["stage"] == 0 for p in ex["quiet"]) and marks(ex) == []
    assert {p["answer_state"] for p in b["per_message"] if p["n"] > 1} == {"comment_on_post"}


def test_a_person_unanswered_in_a_real_back_and_forth_under_a_post_is_still_q2():
    # A, B, C comment on the post and answer each other; P answers B three times and nobody answers P
    rows = thread([("A", "c1", 1), ("B", "c2", 1), ("C", "c3", 1), ("P", "I disagree with B", 3), ("A", "to B", 3), ("B", "to A", 6), ("C", "to B", 7), ("P", "B, are you there?", 3), ("A", "to C", 8), ("B", "to A", 10), ("C", "to B", 11), ("P", "Hello?", 3), ("A", "to C", 12), ("B", "to A", 14), ("C", "to B", 15), ("A", "to B", 16)])
    r = analyze(rows, [], "general"); p = {x["person"]: x for x in r["exchange_results"][0]["quiet"]}
    assert r["behaviour"]["hubs"] == []          # three people reply to the post: a small group, not a forum thread (a hub needs four). Message 4 is answered by one person only: not a hub either, however often P replies to it
    assert p["P"]["stage"] == 2 and p["A"]["stage"] == 0 and p["B"]["stage"] == 0 and p["C"]["stage"] == 0


# ---------- the quiet track compares a person with the group, and handles the end of a chat ----------
def test_a_person_unanswered_about_as_often_as_everyone_else_is_not_reported():
    # A, B, C: only every second message gets a reply, for everybody. Nobody is singled out.
    rows = mk([(s, f"line {i}") for i, s in enumerate("ABCABCABCABC", 1)], links={i: i - 1 for i in range(2, 13, 2)})
    for m in rows:
        if m["n"] % 2: m.pop("reply_to", None)
    r = analyze(rows, [], "general"); ex = r["exchange_results"][0]
    assert all(p["stage"] == 0 for p in ex["quiet"]) and not any(m["track"] == "quiet" for m in ex["marks"])


def test_one_message_left_unanswered_by_chance_is_not_q1_for_a_person_who_is_usually_answered():
    rows = mk([(s, f"line {i}") for i, s in enumerate("ABCBACBACABC", 1)], links={i: i - 1 for i in range(3, 13)})
    r = analyze(rows, [], "general"); ex = r["exchange_results"][0]
    assert all(p["stage"] == 0 for p in ex["quiet"] if p["unanswered_share"] is not None and p["unanswered_share"] < 2 / 3)          # below two thirds: nothing is reported, even if a message was left


def test_the_third_unanswered_message_near_the_end_of_a_chat_still_counts():
    # P writes messages 5, 9 and 13; the chat ends two messages after the last one. After message 13 only one later message of the others is answered, and nothing that was due is missing.
    rows = [("A", "talk"), ("B", "talk"), ("C", "talk"), ("A", "talk"), ("P", "Anyone up for climbing?"), ("B", "talk"), ("C", "talk"), ("A", "talk"), ("P", "Hello?"), ("B", "talk"), ("C", "talk"), ("A", "talk"), ("P", "I'll bring snacks"), ("B", "talk"), ("C", "talk")]
    links = {2: 1, 3: 2, 4: 3, 6: 4, 7: 6, 8: 7, 10: 8, 11: 10, 12: 11, 14: 12, 15: 14}
    r = analyze(mk(rows, links=links), [], "general"); p = {x["person"]: x for x in r["exchange_results"][0]["quiet"]}
    assert p["P"]["ignored_ns"] == [5, 9, 13] and p["P"]["stage"] == 2 and p["P"]["q2_n"] == 13 and all(p[x]["stage"] == 0 for x in "ABC")


def test_q1_is_only_a_hint_and_q2_is_the_pattern():
    r, ex, p = q(freeze(extra=4, p_count=1))
    assert p["P"]["stage"] == 1 and p["P"]["confidence"] == "possible"
    assert p["P"]["stage_name"] == "Q1 Possibly ignored" and "only a hint" in p["P"]["read_as"] and "frozen out" not in p["P"]["read_as"].lower() and not any(m["track"] == "quiet" for m in ex["marks"])
    r, ex, p = q(freeze(extra=3)); assert p["P"]["stage"] == 2 and p["P"]["confidence"] == "pattern" and "frozen out" in p["P"]["read_as"].lower() and p["A"]["confidence"] is None


def test_mild_digs_from_several_people_are_not_s3_until_one_attack_is_clear():
    rows = [("B", "I think we should wait."), ("A", "Wow, so helpful."), ("C", "Typical."), ("D", "Sure, genius.")]
    mild = [c(2, ["ESC-03"], 1, "B", [5]), c(3, ["ESC-03"], 1, "B", [5]), c(4, ["ESC-03"], 1, "B", [5])]
    r, ex = go(rows, mild)
    assert ("widening", 3) in preds(r) and stages(ex) == [0, 1, 1, 1] and "R" not in [m for _, m in marks(ex)]          # three people at one target, all mild: still S1
    r, ex = go(rows + [("A", "You are clueless."), ("C", "You are useless.")], mild + [c(5, ["ESC-02"], 2, "B"), c(6, ["ESC-02"], 2, "B")])
    assert stages(ex)[-2:] == [2, 3]                                                                                   # one clear attack is S2; the second one is where it feeds itself


def test_the_q_mark_carries_a_description_of_what_was_seen_never_a_claim_about_why():
    r, ex, p = q(freeze(extra=3))
    qm = next(m for m in ex["marks"] if m["mark"] == "Q")
    assert qm["pattern"] == [{"id": None, "name": "Not answered while others keep talking", "family": "quiet"}] or qm["pattern"][0]["name"] in ("Asked again, still not answered", "Not answered, then left")
    assert all(set(x) == {"id", "name", "family"} for x in qm["pattern"])
    banned = ("stonewall", "ghost", "silent treatment", "ignoring you")          # these say someone did it on purpose
    assert not any(b in qm["pattern"][0]["name"].lower() for b in banned)
    assert not any("pattern" in m for m in ex["marks"] if m["track"] == "quiet" and m["mark"] != "Q")
