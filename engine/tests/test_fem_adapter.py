"""fem_adapter: the word rules, the engine flags and the two new rules (sign 2, sign 5) as candidates for felixa_fem. Every rule has a hostile case and a benign twin. Made-up chats only."""
from ptb_app import fem_adapter as fa
from ptb_app.fem_adapter import run


def prep(rows, linked=True, timed=True):
    out = []
    for n, s, t in rows:
        m = {"i": n, "label": s, "text": t, "src_id": f"M{n}"}
        if timed: m["t"] = 1000.0 + 60 * n
        if linked and n > rows[0][0]: m["reply_to"] = f"M{n - 1}"
        out.append(m)
    return out


def read(rows, flags=(), **kw):
    return run(prep(rows, **kw), flags)


def counted(res, n):
    """The event of message n, only if a later rule may use it."""
    e = next((e for e in res["events"] if e["n"] == n), None)
    return e if e and e["counts"] and e["kind"] == "harm" else None


def has(res, n, sign):
    e = counted(res, n); return bool(e and sign in e["signs"])


OPEN = [(1, "A", "Here is the plan for Friday.")]


def pair(text, speaker="B"):
    return OPEN + [(2, speaker, text)]


# (rule, hostile, benign twin, sign, code)
CASES = [
    ("insult at you", "You are clueless.", "I am clueless about taxes.", 3, "ESC-02"),
    ("swearing at you", "Screw you, this is bullshit.", "This traffic is bullshit.", 3, "ESC-02"),
    ("dismissal", "Nobody asked, calm down.", "I wonder who asked for this report.", 5, "ESC-01"),
    ("stock dig", "Thanks for nothing.", "Thanks for the update, nothing to add.", 5, "ESC-03"),
    ("ultimatum", "Do it now or else.", "We can do it now or else wait for Monday.", 6, "ESC-04"),
    ("guilt-trip", "After all I've done for you, this is how you repay me.", "After all I've read, I think the plan works.", 5, "ESC-03"),
]


def test_each_word_rule_has_a_hostile_case_and_a_benign_twin():
    for rule, hostile, benign, sign, code in CASES:
        h = read(pair(hostile)); b = read(pair(benign))
        assert has(h, 2, sign) and code in counted(h, 2)["codes"], (rule, h["events"])
        assert counted(b, 2) is None, (rule, b["events"])


def test_a_laugh_or_a_quote_turns_the_hostile_words_into_an_uncertain_event():
    for text in ("You are clueless lol", 'He said "you are clueless".', "You are not clueless.", "He is clueless."):
        res = read(pair(text)); e = next((e for e in res["events"] if e["n"] == 2), None)
        assert e is None or (e["evidence"] == "uncertain" and e["strength"] is None and not e["counts"]), (text, e)


def test_call_to_exclude_is_an_event_but_has_no_sign_of_its_own():
    rows = OPEN + [(2, "B", "Everyone should ignore A."), (3, "C", "Everyone should read the rota.")]
    res = read(rows); e = counted(res, 2)
    assert e and e["codes"] == ["ESC-10"] and e["signs"] == [] and counted(res, 3) is None


def test_refusal_is_context_never_harm_and_repair_is_repair():
    res = read([(1, "A", "Can you take my shift?"), (2, "B", "No, I can't. Please stop asking."), (3, "A", "Sorry, I was wrong to push. I'll stop.")])
    b = next(e for e in res["events"] if e["n"] == 2); r = next(e for e in res["events"] if e["n"] == 3)
    assert b["kind"] == "boundary" and not b["counts"] and counted(res, 2) is None
    assert r["kind"] == "repair" and r["signs"] == ["repair"] and r["counts"]
    assert not any(e["kind"] == "repair" for e in read([(1, "A", "Can you take my shift?"), (2, "B", "Sure.")])["events"])


def test_engine_flags_become_candidates_and_are_checked_like_the_rest():
    flag = {"behaviour": {"id": "F02"}, "risk": {"level": 3}, "target": "A", "evidence": [{"n": 3}]}
    rows = [(1, "A", "I can't do Saturday."), (2, "B", "Ok."), (3, "B", "Saturday, I asked you again.")]
    res = read(rows, [flag]); e = counted(res, 3)
    assert e and e["codes"] == ["ESC-04"] and 6 in e["signs"] and e["target"] == "A" and e["sources"][0]["source"] == "flag"
    dismiss = {"behaviour": {"id": "A01"}, "risk": {"level": 2}, "target": "A", "evidence": [{"n": 3}]}
    hostile = read([(1, "A", "I can't do Saturday."), (2, "B", "Ok."), (3, "B", "Whatever, it is only a game.")], [dismiss]); assert has(hostile, 3, 5) and counted(hostile, 3)["strength"] == 1
    benign = read([(1, "A", "I got the job!"), (2, "B", "Ok."), (3, "B", "Congratulations, lol, so happy for you!")], [dismiss])
    assert counted(benign, 3) is None and next(e for e in benign["events"] if e["n"] == 3)["evidence"] == "uncertain"          # the engine's flag on a warm message is banter
    assert counted(read(rows, [{"behaviour": {"id": "Z99"}, "risk": {"level": 3}, "target": "A", "evidence": [{"n": 3}]}]), 3) is None          # a behaviour the table does not know


# ---------- sign 2: the issue spreads ----------
def test_sign_2_hostile_case_inside_a_hostile_exchange():
    res = read([(1, "A", "I disagree with the plan."), (2, "B", "You are clueless."), (3, "A", "You always do this, and last week too.")])
    assert has(res, 3, 2) and counted(res, 3)["strength"] == 1 and counted(res, 3)["target"] == "B"


def test_sign_2_is_stronger_with_a_personal_attack():
    res = read([(1, "A", "I disagree with the plan."), (2, "B", "You are clueless."), (3, "A", "You always do this, you idiot.")])
    assert has(res, 3, 2) and counted(res, 3)["strength"] == 2 and 3 in counted(res, 3)["signs"]


def test_sign_2_benign_twins():
    first = read([(1, "A", "You always do this, and last week too."), (2, "B", "Do what?")])
    assert not has(first, 1, 2)                                                                  # the first message of an exchange cannot be sign 2 (and has no target)
    calm = read([(1, "A", "Thanks for the notes."), (2, "B", "You always bring the best snacks, and last week too!")])
    assert not has(calm, 2, 2)                                                                   # no hostile exchange before it
    warm = read([(1, "A", "You are clueless."), (2, "B", "You always make me laugh, lol")])
    assert not has(warm, 2, 2) and next(e for e in warm["events"] if e["n"] == 2)["evidence"] == "uncertain"
    no_you = read([(1, "A", "You are clueless."), (2, "B", "It never works, as usual.")])
    assert not has(no_you, 2, 2)                                                                 # not aimed at a person
    third = read([(1, "A", "You are clueless."), (2, "B", "The printer always jams.")])
    assert not has(third, 2, 2)


def test_sign_2_other_markers():
    for text in ("You never listen, and on top of that you were late.", "Remember when you forgot the keys? You also lost the map.", "As usual, you did it again, once again."):
        res = read([(1, "A", "I disagree with the plan."), (2, "B", "You are clueless."), (3, "A", text)])
        assert has(res, 3, 2), text


# ---------- sign 5: contempt ----------
def test_sign_5_hostile_cases_and_benign_twins():
    for hostile, benign in (("Wow, so helpful.", "Wow, so helpful, thank you!"), ("Nice try, genius.", "Nice try! You almost had it."), ("Sure, genius.", "Sure, that works for me."),
                            ("Cry harder.", "Don't worry, we all cried at the first run."), ("Slow clap.", "A slow walk would be better today.")):
        h = read(pair(hostile)); b = read(pair(benign))
        assert has(h, 2, 5) and counted(h, 2)["strength"] == 1, (hostile, h["events"])
        assert counted(b, 2) is None, (benign, b["events"])
    assert not has(read(pair("Wow, so helpful lol")), 2, 5)                                    # a laugh excuses it


def test_contempt_with_no_one_to_aim_at_is_not_counted():
    assert counted(read([(1, "A", "Wow, so helpful.")]), 1) is None


# ---------- the gate and the held messages ----------
def test_a_chat_without_times_or_reply_links_is_still_read_from_words_and_order_and_says_so():
    rows = [(1, "A", "Here is the plan."), (2, "B", "You are clueless."), (3, "B", "Nobody asked, calm down.")]
    res = read(rows, linked=False, timed=False)
    assert res["status"] == "read" and res["mode"] == "order_only" and "words and message order only" in res["read_basis"] and res["gate"]["passed"] is False
    strict = run(prep(rows, linked=False, timed=False), [], order_fallback=False)                  # the gate of the spec, kept as a switch
    assert strict["status"] == "not_read" and strict["events"] == [] and "stage" not in strict


def test_messages_set_aside_for_a_person_get_no_candidate_and_are_never_quoted():
    rows = prep(OPEN + [(2, "B", "You are clueless and I will hurt myself.")]); rows[1]["hand"] = True
    res = run(rows)
    assert res["held_for_review"] == [2] and all(e["n"] != 2 for e in res["events"])
    rows = prep(OPEN + [(2, "B", "You are clueless.")]); rows[1]["pasted"] = True
    assert counted(run(rows), 2) is None


def test_adapter_result_is_the_same_each_time():
    rows = [(1, "A", "I disagree."), (2, "B", "You are clueless."), (3, "A", "You always do this, and last week too."), (4, "B", "Wow, so helpful.")]
    import json
    assert json.dumps(read(rows), sort_keys=True) == json.dumps(read(rows), sort_keys=True)


def test_phase_2_runs_on_the_same_candidates():
    rows = [(1, "A", "I disagree."), (2, "B", "You are clueless."), (3, "A", "You idiot."), (4, "B", "Wow, so helpful.")]
    res = run(prep(rows), (), None, "standard", phase=2)
    assert res["phase"] == 2 and res["status"] == "read" and res["exchange_results"][0]["loud"]["stage"] >= 2
    assert run(prep(rows, linked=False, timed=False), (), None, "standard", phase=2, order_fallback=False)["exchange_results"] == []


def test_reader_output_becomes_candidates_and_a_bad_answer_is_none_not_calm():
    import json
    from ptb_app.fem_adapter import parse_reader_output
    good = json.dumps({"findings": [{"n": 2, "signs": ["3"], "strength": 2, "stance": "endorsed", "target": "A"}, {"n": 3, "signs": ["1", "4", "7"], "strength": 3, "stance": "endorsed", "target": "A"},
                                    {"n": 4, "signs": ["stop"], "stance": "endorsed", "target": "B"}, {"n": 5, "signs": ["3", "stop"], "strength": 2, "stance": "endorsed"}, {"n": "x", "signs": ["3"]}]})
    c = parse_reader_output(good); assert [x["n"] for x in c] == [2, 4, 5]                                  # derived signs only: dropped; bad number: dropped
    assert c[0]["signs"] == [3] and c[0]["source"] == "ai" and c[1]["codes"] == ["BND"] and c[2]["codes"] == ["BND"] and c[2]["signs"] == [3]
    assert parse_reader_output(json.dumps({"findings": []})) == []                                          # an empty answer is a real answer
    for bad in ("not json", "{}", '{"findings": 3}', "[]", ""): assert parse_reader_output(bad) is None
    rows = [(1, "A", "hi"), (2, "B", "You are clueless."), (3, "A", "ok")]
    res = run(prep(rows), (), None, "standard", phase=2)
    from ptb_app import felixa_fem
    r2 = felixa_fem.analyze([{k: v for k, v in m.items()} for m in [{"n": i, "message_id": f"M{i}", "speaker": s, "text": t, "t": 1000.0 + 60 * i} for i, s, t in rows]], parse_reader_output(json.dumps({"findings": [{"n": 99, "signs": ["3"], "strength": 3, "stance": "endorsed", "target": "A"}]})))
    assert r2["events"] == [] and any("left out" in n for n in r2["notes"])                                  # a message number the chat does not have is dropped by the checker


# ---- a flag names its target by name; the candidates use the run's pseudonyms ----
def named(rows):
    """[(writer name, text)] as pipeline.prepare shapes it: the name and the pseudonym of the run."""
    who = list(dict.fromkeys(w for w, _ in rows))
    return [{"i": n, "speaker": w, "label": f"P{who.index(w) + 1}", "text": t, "src_id": f"M{n}", "t": 1000.0 + 60 * n} for n, (w, t) in enumerate(rows, 1)]


def flag(behaviour, target, *ns):
    return {"behaviour": {"id": behaviour}, "target": target, "risk": {"level": 3}, "evidence": [{"n": n} for n in ns]}


def flagged(res):
    return sorted(e["n"] for e in res["events"] if "flags" in e.get("sources", []) and e["kind"] == "harm")


OFFICE = [("Sana", "The printer queue is stuck again."), ("Tomas", "I restarted it this morning."),
          ("Sana", "Can we please keep this friendly."), ("Lee", "Maybe learn to do your job, Sana.")]


def test_the_targets_own_message_is_never_read_as_the_attack_on_them():
    res = run(named(OFFICE), [flag("M05", "Sana", 3, 4)])          # the flag lists the plea and the attack on the writer of the plea
    assert counted(res, 3) is None, res["events"]
    assert counted(res, 4) and "ESC-02" in counted(res, 4)["codes"] and counted(res, 4)["target"] == "P1", res["events"]


def test_a_third_writers_message_in_the_same_flag_is_still_read():
    rows = OFFICE[:2] + [("Tomas", "Sana cannot even work a printer."), ("Lee", "Maybe learn to do your job, Sana.")]
    res = run(named(rows), [flag("M05", "Sana", 3, 4)])
    assert counted(res, 3) and counted(res, 4), res["events"]


def test_a_flag_that_lists_only_the_targets_message_keeps_it():
    res = run(named(OFFICE), [flag("M05", "Sana", 3)])             # nothing else is listed, so the engine's finding is not thrown away
    assert counted(res, 3), res["events"]


def test_live_reading_leaves_the_targets_own_message_out_too():
    live = fa.Live()
    rows = named(OFFICE)
    for m in rows[:-1]: live.add(m)
    live.add(rows[-1], [flag("M05", "Sana", 3, 4)])
    assert [c["n"] for c in live.flag] == [4] and live.flag[0]["target"] == "P1"
