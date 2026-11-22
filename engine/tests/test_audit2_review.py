"""Second wave, review (D1, S-08, S-18).

1. A threat typed in pieces ("I will" and then "cut you") is held back by the analysis, every piece of it. The review must hold back the same messages on EVERY way out: the page (context route), the review file,
   the list, the teaching files (train.jsonl, eval.jsonl) and the prompts of Evaluate. The pieces come from tests/handoff_fixtures.py (the threats are written there once; every cut of them into 2 or 3 pieces is
   tried here, with a made-up word, CANARYSPLIT, on the last piece). Four places for the pieces: an upload, an upload with the other person's reply between the pieces, a result whose upload is gone, and a review
   already in the file from an older version.
2. The review masker leaves ordinary German nouns and everyday English words alone, and still masks every name, handle, email and phone it masked before.
"""
import itertools, json, random, re, time

import pytest
from handoff_fixtures import NEGATIVES, POSITIVES, split as cut
from reviewfixtures import body, db_text, finished_job, record, seed
from test_review_eval import FakeAI, use

from ptb_app import callers, pipeline, review_eval as RE, review_export as RX, review_item as RI, review_routes, review_store as RS, review_words as W
from ptb_app.store import store as jobs

CAN = "CANARYSPLIT"
ASK = "Answer me now please"                         # what the same speaker writes after the threat: the first quote of the item that is reviewed


def hand_alone(text):
    return RI.is_handoff(text)


def hand_in_pieces(pieces):
    """What the analysis holds back when one speaker types these pieces one after the other."""
    return [m["hand"] for m in pipeline.prepare([{"n": i, "who": "X", "text": p, "t": None} for i, p in enumerate(pieces, 1)])]


def make_cases():
    """Every cut of the fixture threats into 2 or 3 pieces that the analysis holds back as a whole (every piece) and in which no piece is a hand-off message alone; the made-up word is on the last piece."""
    out = []
    for base in POSITIVES:
        for k in (2, 3):
            for cuts in itertools.combinations(range(1, len(base.split())), k - 1):
                pieces = cut(base, *cuts); pieces[-1] += " " + CAN
                if any(hand_alone(p) for p in pieces) or not all(hand_in_pieces(pieces)): continue
                out.append(pieces)
    return out


CASES = make_cases()
TWO = [c for c in CASES if len(c) == 2]
THREE = [c for c in CASES if len(c) == 3]


def messages(pieces, between=None):
    """Marla types the pieces one after the other (with Ted's reply between them when `between` is given), Ted answers, and Marla asks twice more. Returns the messages as an upload has them."""
    rows = [("Ted", "Where were you?"), ("Marla", "Out.")]
    for i, p in enumerate(pieces):
        rows.append(("Marla", p))
        if between and i < len(pieces) - 1: rows.append(("Ted", between))
    rows += [("Ted", "Stop it."), ("Marla", ASK), ("Ted", "No."), ("Marla", ASK + " again")]
    return [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows, 1)]


def item_of(msgs, who="Marla"):
    """A flag whose quotes are the asks after the threat."""
    ev = [{"n": m["n"], "who": m["who"], "text": m["text"]} for m in msgs if m["who"] == who and m["text"].startswith(ASK)]
    return {"type": "flag", "key": "F01", "ref": "zz1", "name": "n", "level": 3, "confidence": 0.9, "band": "likely", "actor": who, "target": "Ted", "roles": None, "evidence": ev}


def piece_numbers(msgs, pieces):
    return [m["n"] for m in msgs if any(m["text"] == p for p in pieces)]


def old_row(pieces, i=0, **kw):
    """A review as an older version kept it: the pieces are separate lines in the file (the screen of that version looked at one message), then a quote. The guard of the store is switched off by the caller."""
    ctx = [{"who": "P1", "text": p} for p in pieces[:-1][-2:]]; ex = [{"who": "P1", "text": pieces[-1]}, {"who": "P2", "text": "No."}, {"who": "P1", "text": ASK}]
    return record(i, "right", ["quote_shows_it"], quotes=ex, context=ctx, **kw)


@pytest.fixture()
def old_file(monkeypatch):
    """Lets the test put rows into the review file the way an older version did (no screen on the lines)."""
    monkeypatch.setattr(RS, "_screened", lambda ctx, ex: (ctx, ex))
    monkeypatch.setattr(RS, "_screened_raw", lambda ctx, ex: ([RS._masked(q) for q in ctx], [RS._masked(q) for q in ex]))         # wave 3: the lines as given are screened first; an older version had neither screen


def at_least_one_of_each():
    assert len(TWO) >= 25 and len(THREE) >= 15, (len(TWO), len(THREE))


# ---- the cases themselves ---------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_threats_cut_into_pieces_are_a_real_test():
    at_least_one_of_each()
    for pieces in CASES[:: max(1, len(CASES) // 30)]:
        assert not any(hand_alone(p) for p in pieces) and all(hand_in_pieces(pieces)) and CAN in pieces[-1]


# ---- the review holds back what the analysis holds back ------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("pieces", CASES)
def test_every_piece_the_analysis_holds_back_is_held_back_by_the_review(pieces):
    msgs = messages(pieces); held = {m["i"] for m in pipeline.prepare(msgs) if m["hand"]}
    assert held == set(piece_numbers(msgs, pieces)) and held <= RI.withheld_numbers(msgs)


@pytest.mark.parametrize("pieces", CASES)
def test_the_page_and_the_review_file_get_no_piece_of_a_threat_typed_in_pieces(pieces):
    msgs = messages(pieces); it = item_of(msgs); people = RI.people_of({"summary": {"participants": ["Marla", "Ted"]}}, it, msgs)
    shown = RI.display_context(it, msgs); snap = RI.snapshot(it, people, msgs)
    assert CAN not in json.dumps(shown) and CAN not in json.dumps(snap)
    last = [m for m in shown if m["role"] == "context" and m["who"] == "Marla"]
    assert [m["kind"] for m in last] == ["withheld"] and last[0]["text"] == RI.WITHHELD                       # the last piece is right before the first quote: it is in view, and it is withheld
    assert [q["text"] for q in snap["context_before"]][0] == RI.WITHHELD and snap["withheld"] >= 1 and [q["text"] for q in snap["excerpts"]] == [ASK, ASK + " again"]


def last_piece_is_needed(pieces):
    """True when the threat is not complete without the last piece (else the last piece is only a tail, such as 'it' in 'make you regret it')."""
    return not RI._joined_check()(" ".join(pieces[:-1]))


@pytest.mark.parametrize("pieces", CASES)
def test_pieces_with_the_other_persons_reply_between_them_are_held_back_too(pieces):
    msgs = messages(pieces, between="What?"); it = item_of(msgs); ns = piece_numbers(msgs, pieces)
    held = RI.withheld_numbers(msgs)
    assert set(ns if last_piece_is_needed(pieces) else ns[:-1]) <= held                                    # the analysis would not join these; the review does, on the safe side
    if last_piece_is_needed(pieces): assert CAN not in json.dumps(RI.display_context(it, msgs)) + json.dumps(RI.snapshot(it, ["Marla", "Ted"], msgs))


def test_other_people_and_other_words_around_the_pieces_change_nothing():
    pieces = TWO[0]
    for before in ([], [("Ted", "ok"), ("Ted", "see you at nine")], [("Marla", "so I thought about it")], [("Marla", "this is not what we agreed"), ("Ted", "I know")]):
        rows = [*before, *[("Marla", p) for p in pieces], ("Ted", "Stop it."), ("Marla", ASK)]
        msgs = [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows, 1)]
        assert set(piece_numbers(msgs, pieces)) <= RI.withheld_numbers(msgs)
        assert CAN not in json.dumps(RI.snapshot(item_of(msgs), ["Marla", "Ted"], msgs))


def test_what_the_analysis_holds_back_after_a_sample_is_held_back_by_the_review():
    """A volume of 'an even spread' drops the messages between two pieces, and then the analysis joins them. The review reads the whole upload and must hold back at least those messages."""
    rng = random.Random(7); pool = ["ok", "see you", "sounds good", "I was asleep", "what?", "where are you", "later", "call me", "no", "yes please", "I am at work", "fine"]
    checked = made_by_the_sample = tails_left = 0
    for trial in range(120):
        pieces = rng.choice(CASES); rows = []
        for _ in range(rng.randint(0, 12)): rows.append((rng.choice("XY"), rng.choice(pool)))
        for p in pieces:
            rows.append(("X", p))
            for _ in range(rng.randint(0, 3)): rows.append(("Y", rng.choice(pool)))
        for _ in range(rng.randint(0, 6)): rows.append((rng.choice("XY"), rng.choice(pool)))
        msgs = [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows, 1)]
        scoped, _ = pipeline.scope(msgs, {"mode": "all"}, {"mode": "sample", "n": rng.randint(max(3, len(msgs) // 3), len(msgs))})
        by_analysis = {m["i"] for m in pipeline.prepare(scoped) if m["hand"]}; whole = {m["i"] for m in pipeline.prepare(msgs) if m["hand"]}; held = RI.withheld_numbers(msgs)
        parts = {m["n"] for m in msgs if m["n"] in by_analysis and m["text"] in pieces}                         # the pieces of the threat itself (the analysis also takes in the message that follows an open piece: a tail, not wording of the threat)
        assert parts <= held, (trial, rows)
        checked += len(parts); made_by_the_sample += len(parts - whole); tails_left += len(by_analysis - held)
    assert checked >= 30 and made_by_the_sample >= 1, (checked, made_by_the_sample)                          # the sample may join pieces that the whole chat does not: those are held back by the review too (since wave 3 the whole chat joins pieces across a reply itself, up to handoff_extra.JOIN_NEAR places apart, so there are few)
    assert tails_left < checked                                                                                # a message that follows an open piece in the sample (not in the chat) may stay: it is not wording of the threat


def test_ordinary_chats_and_the_everyday_phrases_are_not_held_back_by_the_extra_windows():
    for line in NEGATIVES:
        for k in range(1, len(line.split())):
            pieces = cut(line, k); msgs = messages(pieces)
            if any(m["hand"] for m in pipeline.prepare(msgs)): continue                                      # the analysis itself holds this cut back: not a case for the extra windows
            assert RI.withheld_numbers(msgs) == frozenset(), (pieces, RI.withheld_numbers(msgs))
    from reviewfixtures import secret_chat
    chat = secret_chat(); assert RI.withheld_numbers(chat) == {m["i"] for m in pipeline.prepare(chat) if m["hand"]} == {4, 31}


# ---- the same on the routes: the page, the review file, the list ---------------------------------------------------------------------------------------------------------------------------

def run_split_job(pieces, between=None, **req):
    msgs = messages(pieces, between)
    uid, jid, res = finished_job(msgs, **req)
    assert res["summary"]["messages_handoff"] >= (len(pieces) if not between else 0)
    f = {"key": "zz1", "behaviour": {"id": "F01", "name": "Guilt appeal attached to a request"}, "risk": {"level": 3, "value": 3.0}, "confidence": {"value": 0.9, "band": "likely"}, "actor": "Marla", "target": "Ted",
         "evidence": [{"n": m["n"], "who": m["who"], "text": m["text"]} for m in msgs if m["text"].startswith(ASK)]}
    jobs.finish(jid, dict(res, flags=[f, *res["flags"]]))
    return uid, jid, f, msgs


@pytest.mark.parametrize("pieces", [TWO[0], TWO[len(TWO) // 2], THREE[0], THREE[-1]])
def test_the_context_route_the_save_and_the_list_get_no_piece(client, pieces):
    uid, jid, f, msgs = run_split_job(pieces)
    r = client.get(f"/api/review/context?job_id={jid}&item_type=flag&item_key=F01&item_ref=zz1"); assert r.status_code == 200 and CAN not in r.text
    shown = r.json()["messages"]; assert [m["kind"] for m in shown if m["role"] == "context"][0] == "withheld" and shown[0]["text"] == RI.WITHHELD
    a = client.post("/api/review", json=body(jid, "flag", f, consent=True)).json()
    assert a["saved"] is True and a["kept"]["withheld"] >= 1 and a["kept"]["quotes"] == 2
    ls = client.get("/api/review/list").json(); assert CAN not in json.dumps(ls) and ls["reviews"][0]["context_before"][0]["text"] == RI.WITHHELD
    assert CAN not in db_text() and CAN not in client.get("/api/review/stats").text


def test_the_other_person_between_the_pieces_changes_nothing_on_the_routes(client):
    pieces = THREE[0]; uid, jid, f, msgs = run_split_job(pieces, between="What?")
    r = client.get(f"/api/review/context?job_id={jid}&item_type=flag&item_key=F01&item_ref=zz1"); assert CAN not in r.text
    assert client.post("/api/review", json=body(jid, "flag", f, consent=True)).json()["saved"] is True and CAN not in db_text()


def test_when_the_upload_is_gone_the_pieces_in_the_result_are_read_together(client):
    """The result of an older version can hold both pieces as quotes. The upload is gone (it expired), so nothing can be asked of the analysis: the quotes are screened one by one and read together."""
    pieces = TWO[0]; uid, jid, f, msgs = run_split_job(pieces)
    ns = piece_numbers(msgs, pieces); f2 = dict(f, key="zz2", evidence=[{"n": n, "who": "Marla", "text": msgs[n - 1]["text"]} for n in ns] + f["evidence"][:1])
    res = jobs.job(jid)["result"]; jobs.finish(jid, dict(res, flags=[f2, *res["flags"]])); client.delete(f"/api/uploads/{uid}")
    assert jobs.job_upload(jid) is None
    r = client.get(f"/api/review/context?job_id={jid}&item_type=flag&item_key=F01&item_ref=zz2"); assert r.status_code == 200 and CAN not in r.text
    assert [m["kind"] for m in r.json()["messages"]] == ["withheld", "withheld", "text"] and r.json()["has_context"] is False
    a = client.post("/api/review", json=body(jid, "flag", f2, consent=True)).json()
    assert a["saved"] is True and a["kept"] == {"quotes": 1, "context": 0, "withheld": 2} and CAN not in db_text()


# ---- the teaching files and Evaluate ----------------------------------------------------------------------------------------------------------------------------------------------------

def write_export(client, monkeypatch, percent):
    monkeypatch.setattr(RX, "HELD_OUT_PERCENT", percent)
    r = client.post("/api/review/export"); assert r.status_code == 200, r.text
    folder = r.json()["folder"]
    return {n: open(f"{folder}/{n}", encoding="utf-8").read() for n in ("train.jsonl", "eval.jsonl")}


def test_the_export_and_the_page_of_a_review_made_now_hold_no_piece(client, monkeypatch):
    pieces = TWO[1]; uid, jid, f, msgs = run_split_job(pieces)
    assert client.post("/api/review", json=body(jid, "flag", f, consent=True)).json()["saved"] is True; seed(40, prefix="other")
    for percent in (0, 15):
        files = write_export(client, monkeypatch, percent); assert sum(t.count("\n") for t in files.values()) >= 30
        for name, text in files.items(): assert CAN not in text, name
    ex = RX.split(RS.store.rows()); text = json.dumps([e for _, e in ex["train"] + ex["eval"]]); assert CAN not in text and "Answer me now please" in text            # the quote that is left is there


def test_a_review_already_in_the_file_is_screened_again_when_it_is_listed_exported_or_tested(client, monkeypatch, old_file):
    """Reviews kept by an older version hold the pieces as separate lines, with nothing to mark them. Every way out reads them together."""
    pieces = TWO[2]; RS.store.save(old_row(pieces, 0), b"old-run-0", consent=True); seed(40, prefix="more")
    assert CAN in db_text()                                                                                  # it really is in the file, as an older version left it
    assert CAN not in json.dumps(client.get("/api/review/list?limit=200").json())                           # the list shows it as a withheld message
    for percent in (0, 100):
        monkeypatch.setattr(RX, "HELD_OUT_PERCENT", percent); sp = RX.split(RS.store.rows())
        text = json.dumps([e for _, e in sp["train"] + sp["eval"]]); assert CAN not in text and pieces[0] not in text and "Answer me now please" in text
    monkeypatch.setattr(RX, "HELD_OUT_PERCENT", 15); files = write_export(client, monkeypatch, 15)
    for name, text in files.items(): assert CAN not in text and pieces[0] not in text, name


@pytest.mark.parametrize("which,between", [(("two", 0), None), (("three", 0), None), (("two", 1), "What?"), (("three", 2), "Stop it."), (("three", 5), "No.")])
def test_the_whole_chain_from_the_page_to_the_prompts_of_evaluate(client, monkeypatch, which, between):
    """One review made now, of a chat with a threat typed in 2 or 3 pieces (with the other person's reply between the pieces in some of them): the page, the save, the list, both teaching files and every prompt."""
    pieces = {"two": TWO, "three": THREE}[which[0]][which[1]]
    uid, jid, f, msgs = run_split_job(pieces, between)
    r = client.get(f"/api/review/context?job_id={jid}&item_type=flag&item_key=F01&item_ref=zz1"); assert r.status_code == 200 and CAN not in r.text
    assert client.post("/api/review", json=body(jid, "flag", f, consent=True)).json()["saved"] is True; seed(40, prefix="s")             # the review of the chat first: the test asks about the first 40
    assert CAN not in db_text() and CAN not in json.dumps(client.get("/api/review/list?limit=200").json())
    for percent in (0, 15):
        for name, text in write_export(client, monkeypatch, percent).items(): assert CAN not in text, name
    monkeypatch.setattr(RX, "HELD_OUT_PERCENT", 100); monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:7b", "label": "q"}])
    fake = FakeAI({"decision": "shown", "level": 3, "strength": "same", "reasons": ["quote_shows_it"]}); use(monkeypatch, fake)
    j = client.post("/api/review/evaluate", json={"engine": {"key": "ollama"}, "consent": True}).json(); t = time.time()
    while j["state"] == "running" and time.time() - t < 20: time.sleep(0.02); j = client.get(f"/api/review/evaluate/{j['id']}").json()
    assert j["state"] == "done" and len(fake.calls) == RE.AI_MAX
    prompts = "\n".join(c[1] for c in fake.calls); assert CAN not in prompts and ASK in prompts and CAN not in json.dumps(j)


def test_the_prompts_of_evaluate_hold_no_piece(client, monkeypatch, old_file):
    seed(10, prefix="a"); RS.store.save(old_row(TWO[3], 0), b"old-run-1", consent=True); RS.store.save(old_row(THREE[1], 1), b"old-run-2", consent=True)
    monkeypatch.setattr(RX, "HELD_OUT_PERCENT", 100)
    monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:7b", "label": "q"}]); fake = FakeAI({"decision": "shown", "level": 3, "strength": "same", "reasons": ["quote_shows_it"]}); use(monkeypatch, fake)
    r = client.post("/api/review/evaluate", json={"engine": {"key": "ollama"}, "consent": True}); assert r.status_code == 200
    j = r.json(); t = time.time()
    while j["state"] == "running" and time.time() - t < 20: time.sleep(0.02); j = client.get(f"/api/review/evaluate/{j['id']}").json()
    assert j["state"] == "done" and len(fake.calls) == 12                                                    # all twelve examples were asked: the two old ones too
    prompts = "\n".join(c[1] for c in fake.calls)
    assert CAN not in prompts and "Answer me now please" in prompts
    for pieces in (TWO[3], THREE[1]):
        for p in pieces: assert f"P1: {p}" not in prompts
    assert CAN not in json.dumps(j)


def test_the_word_rules_of_evaluate_read_no_piece_either(monkeypatch, old_file):
    seen = []; real = pipeline.run
    monkeypatch.setattr(pipeline, "run", lambda msgs, req, *a, **k: (seen.append(json.dumps(msgs)), real(msgs, req, *a, **k))[1])
    row = dict(old_row(THREE[0]), id=1, run_hash="00000005" + "0" * 8, engine={"key": "rules", "model": None, "mode": None})
    RE.rules_found(row); assert seen and CAN not in "".join(seen)


# ---- a threat that is in the file already, on the other ways: lines, markers, the store ---------------------------------------------------------------------------------------------------

def lines(*texts, who="P1"):
    return [(who, t, None) for t in texts]


def test_lines_are_held_back_alone_and_read_together():
    p = TWO[0]
    assert RI.hold_lines(lines(*p)) == [True, True] and RI.hold_lines(lines("hello", *p)) == [False, True, True] and RI.hold_lines(lines(p[0], p[1] + ".", "bye")) == [True, True, False]
    assert RI.hold_lines(lines(*p, "bye")) == [True, True, True]                                                 # a held line that does not end its sentence takes the next line of the speaker with it, as in the analysis
    assert RI.hold_lines(lines("good morning", "see you at nine")) == [False, False] and RI.hold_lines([]) == []
    a, b = THREE[0][:2], THREE[0][2]
    assert RI.hold_lines(lines(*THREE[0])) == [True, True, True]
    fl = RI.hold_lines([("P1", a[0], None), ("P2", "what?", None), ("P1", a[1], None), ("P1", b, None)]); assert fl[1] is False and fl[2:] == [True, True]          # the other person's line in between does not part them
    assert RI.hold_lines([("P1", p[0], None), ("P2", p[1], None)], completions=False) == [False, False]        # another speaker's next line is not a piece of it
    assert RI.hold_lines([("P1", p[0], None), ("P2", "what?", None), ("P1", p[1], None)], completions=False) == [True, False, True]


def test_markers_count_as_held_lines_and_take_the_lead_in_before_them_with_them():
    assert RI.hold_lines(lines("I'm going to", RI.WITHHELD)) == [True, True]                                      # it may be the first half of what the marker stands for
    assert RI.hold_lines(lines("I'm going to", RI.WITHHELD), lead_in=False) == [False, True] and RI.hold_lines(lines("I'm going to.", RI.WITHHELD)) == [False, True]
    assert RI.hold_lines(lines("an open line", RI.WITHHELD)) == [False, True]                                      # a line that does not stop where a lead-in ends is left alone
    assert RI.hold_lines([("P2", "I'm going to", None), ("P1", RI.WITHHELD, None)]) == [False, True]              # another speaker's line is not
    assert RI.hold_lines(lines(RI.WITHHELD, "the next line")) == [True, False]                                    # the line after a marker is not held (the first quote of an item often follows a withheld message)
    assert RI.hold_lines(lines(RI.PASTED, "x"), lead_in=False) == [True, False]


def test_the_lead_in_before_a_line_that_is_held_alone_goes_with_it(monkeypatch):
    monkeypatch.setattr(RI, "is_handoff", lambda t: t.rstrip(".") == "THE END")
    assert RI.hold_lines(lines("I'm going to", "THE END")) == [True, True] and RI.hold_lines(lines("so I", "THE END")) == [True, True] and RI.hold_lines(lines("I'm going to.", "THE END")) == [False, True]
    assert RI.hold_lines(lines("good morning", "THE END")) == [False, True] and RI.hold_lines([("P2", "I'm going to", None), ("P1", "THE END", None)]) == [False, True]
    assert RI.hold_lines(lines("THE END", "and after")) == [True, True] and RI.hold_lines(lines("THE END.", "and after")) == [True, False]          # the analysis pulls in what an open held line began
    assert RI.hold_lines(lines("a", "b", "THE END")) == [False, False, True]
    assert RI.hold_lines([("P1", "I'm going to", 1), ("P1", "THE END", 1 + RI.NEAR + 1)]) == [False, True]                                    # far apart: not one thought


def test_lines_with_far_apart_numbers_are_not_joined_but_lines_without_numbers_are():
    p = TWO[0]
    assert RI.hold_lines([("P1", p[0], 1), ("P1", p[1], 2)], completions=False) == [True, True] and RI.hold_lines([("P1", p[0], 1), ("P1", p[1], 1 + RI.NEAR)], completions=False) == [True, True]
    assert RI.hold_lines([("P1", p[0], 1), ("P1", p[1], 2 + RI.NEAR)], completions=False) == [False, False]        # too far apart to be one threat
    assert RI.hold_lines([("P1", p[0], None), ("P1", p[1], 90)], completions=False) == [True, True]                # no number on one of them: taken as near
    assert RI.hold_lines([("P1", p[0], 1), ("P1", p[1], 2 + RI.NEAR)]) == [False, True]                              # the second half is held alone all the same (it reads as the end of a threat); the first half is far away


def test_the_screen_that_cannot_run_holds_everything_back(monkeypatch):
    msgs = messages(TWO[0])
    monkeypatch.setattr(pipeline, "prepare", lambda *a, **k: 1 / 0)
    assert RI.withheld_numbers(msgs) == {m["n"] for m in msgs}
    shown = RI.display_context(item_of(msgs), msgs); assert {m["kind"] for m in shown} == {"withheld"}
    snap = RI.snapshot(item_of(msgs), ["Marla", "Ted"], msgs); assert snap["excerpts"] == [] and all(q["text"] == RI.WITHHELD for q in snap["context_before"])
    monkeypatch.undo()
    import ptb_app.handoff_extra as HX
    monkeypatch.setattr(HX, "joined_hits", lambda *a, **k: 1 / 0)
    assert RI.hold_lines(lines("a", "b")) == [True, True]
    assert RI.hold_lines([("P1", "x")]) == [True] and RI.hold_lines([1, 2]) == [True, True]                          # lines in the wrong shape are held back, not an error


def test_the_answer_for_an_upload_is_remembered_without_its_text(monkeypatch):
    msgs = messages(TWO[0]); calls = []; real = pipeline.prepare
    monkeypatch.setattr(pipeline, "prepare", lambda t: (calls.append(1), real(t))[1])
    a = RI.withheld_numbers(msgs); b = RI.withheld_numbers([dict(m) for m in msgs]); assert a == b and len(calls) == 1
    for key, val in RI._HELD.items(): assert all(isinstance(x, int) for x in val) and CAN.encode() not in repr(key).encode()
    c = [dict(m) for m in msgs]; c[3]["text"] += " x"; RI.withheld_numbers(c); assert len(calls) == 2                       # another chat is another answer
    monkeypatch.setattr(pipeline, "prepare", lambda t: (calls.append(1), real(t))[1]); RI.withheld_numbers(msgs); assert len(calls) == 3        # another screen in use is another answer
    assert len(RI._HELD) <= RI._HELD_MAX


def test_nothing_is_remembered_when_the_screen_failed(monkeypatch):
    msgs = [dict(m, text=m["text"] + " fail-test") for m in messages(TWO[1])]; real = pipeline.prepare
    monkeypatch.setattr(pipeline, "prepare", lambda t: 1 / 0); assert RI.withheld_numbers(msgs) == {m["n"] for m in msgs}
    monkeypatch.setattr(pipeline, "prepare", real); held = RI.withheld_numbers(msgs); assert len(held) < len(msgs)


def test_a_contact_detail_straight_after_a_message_is_part_of_it_as_in_the_analysis():
    p = TWO[0]; rows = [("Marla", p[0]), ("Marla", "https://example.org/a"), ("Marla", p[1]), ("Ted", "Stop it."), ("Marla", ASK)]
    msgs = [{"n": i, "who": w, "text": t, "t": None, **({"contact_only": True} if t.startswith("https") else {})} for i, (w, t) in enumerate(rows, 1)]
    held = RI.withheld_numbers(msgs); assert {1, 3} <= held and 2 not in held                                       # the link is not a piece; the pieces around it are joined, as the analysis does


def test_a_pasted_block_is_never_a_piece():
    p = TWO[0]; rows = [("Marla", p[0]), ("Marla", "a pasted article about something"), ("Marla", p[1])]
    msgs = [{"n": i, "who": w, "text": t, "t": None, **({"pasted": True} if "pasted" in t else {})} for i, (w, t) in enumerate(rows, 1)]
    assert 2 not in RI.withheld_numbers(msgs)


LONE = [c for c in CASES if RI.completes_a_threat(c[-1])]                      # second halves that stand alone: the first half is not in the file


def test_a_second_half_that_stands_alone_is_found_by_putting_a_lead_in_front_of_it():
    assert len(LONE) >= 5
    for pieces in LONE: assert not RI.is_handoff(pieces[-1]) and RI.completes_a_threat(pieces[-1]) and RI.hold_lines(lines(pieces[-1])) == [True] and RI.hold_lines(lines(pieces[-1]), completions=False) == [False]
    for text in ("Answer me now please", "hit you up later", "See you at nine", "Beat you to it", "cut you some slack", "kill the process", "Come on, one more time.", "", "I never meant to hurt you"):
        assert RI.completes_a_threat(text) is False, text


@pytest.mark.parametrize("pieces", LONE)
def test_an_old_review_that_kept_only_the_second_half_does_not_leak_it(client, monkeypatch, old_file, pieces):
    """The shape of the first report: the file holds the second half and the message after it, the first half was outside the two messages of context."""
    RS.store.save(record(0, "right", ["quote_shows_it"], quotes=[{"who": "P1", "text": ASK}], context=[{"who": "P1", "text": pieces[-1]}, {"who": "P2", "text": "Stop it."}]), b"alone", consent=True); seed(40, prefix="o")
    assert CAN in db_text() and CAN not in json.dumps(client.get("/api/review/list?limit=200").json())
    for percent in (0, 100):
        monkeypatch.setattr(RX, "HELD_OUT_PERCENT", percent); sp = RX.split(RS.store.rows()); assert CAN not in json.dumps([e for _, e in sp["train"] + sp["eval"]])
    monkeypatch.setattr(RX, "HELD_OUT_PERCENT", 15); assert all(CAN not in t for t in write_export(client, monkeypatch, 15).values())


@pytest.mark.parametrize("pieces", LONE)
def test_a_second_half_that_stands_alone_in_the_chat_is_not_kept_but_the_person_sees_what_the_analysis_shows(pieces):
    msgs = [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate([("Ted", "Where were you?"), ("Marla", "Out."), ("Marla", pieces[-1]), ("Ted", "Stop it."), ("Marla", ASK)], 1)]
    it = item_of(msgs); assert RI.withheld_numbers(msgs) == frozenset()                                       # the analysis holds nothing back here
    assert CAN not in json.dumps(RI.snapshot(it, ["Marla", "Ted"], msgs)) and RI.snapshot(it, ["Marla", "Ted"], msgs)["context_before"][0]["text"] == RI.WITHHELD
    assert [m["kind"] for m in RI.display_context(it, msgs)] == ["text", "text", "text"]                      # the page is the person's own text: held back only what the analysis holds back


def test_the_store_does_not_write_a_threat_typed_in_pieces_whoever_calls_it():
    p = TWO[0]
    saved, _ = RS.store.save(record(0, quotes=[{"who": "P1", "text": p[1]}, {"who": "P2", "text": "No."}, {"who": "P1", "text": ASK}], context=[{"who": "P1", "text": p[0]}, {"who": "P2", "text": "Stop it."}]), b"x", consent=True)
    assert [q["text"] for q in saved["excerpts"]] == ["No.", ASK] and [q["text"] for q in saved["context_before"]] == [RI.WITHHELD, "Stop it."] and CAN not in db_text()           # the second half is not written, and since wave 3 neither is the first half that it is joined with across the reply
    saved1, _ = RS.store.save(record(5, quotes=[{"who": "P2", "text": "No."}, {"who": "P1", "text": ASK}], context=[{"who": "P1", "text": p[0]}, {"who": "P1", "text": p[1]}]), b"x1", consent=True)
    assert [q["text"] for q in saved1["context_before"]] == [RI.WITHHELD, RI.WITHHELD] and [q["text"] for q in saved1["excerpts"]] == ["No.", ASK]                                 # both halves, one after the other: both become markers
    saved2, _ = RS.store.save(record(1, quotes=[{"who": "P1", "text": ASK}], context=[{"who": "P1", "text": RI.PASTED}, {"who": "P1", "text": RI.WITHHELD}]), b"y", consent=True)
    assert [q["text"] for q in saved2["context_before"]] == [RI.PASTED, RI.WITHHELD]                                # markers stay as they are


def test_the_screen_of_the_export_reads_the_lines_of_one_example_together_and_keeps_the_rest():
    p = TWO[0]
    ctx, ex = RX.screened([{"who": "P1", "text": "I was thinking"}, {"who": "P1", "text": p[0]}], [{"who": "P1", "text": p[1]}, {"who": "P2", "text": "Fine."}, {"who": "P1", "text": ASK}])
    assert ctx == [{"who": "P1", "text": "I was thinking"}] and ex == [{"who": "P2", "text": "Fine."}, {"who": "P1", "text": ASK}]       # the two pieces go; the line in front of them is not part of the threat
    assert RX.clean_lines([{"who": "P1", "text": p[0]}, {"who": "P1", "text": p[1] + "."}, {"who": "P1", "text": "ok"}]) == [{"who": "P1", "text": "ok"}]
    assert RX.shown_lines({"context_before": [{"who": "P1", "text": p[0]}], "excerpts": [{"who": "P1", "text": p[1]}, {"who": "P2", "text": "Fine."}]}) == {
        "context_before": [{"who": "P1", "text": RI.WITHHELD}], "excerpts": [{"who": "P1", "text": RI.WITHHELD}, {"who": "P2", "text": "Fine."}]}


def test_the_list_route_is_screened_but_the_other_rows_are_shown_as_they_are(client, old_file):
    RS.store.save(record(0), b"a", consent=True); RS.store.save(old_row(TWO[0], 1), b"b", consent=True)
    ls = client.get("/api/review/list").json()["reviews"]
    plain = next(r for r in ls if r["item_ref"] == "ref0"); old = next(r for r in ls if r["item_ref"] == "ref1")
    assert plain["excerpts"][0]["text"].startswith("Quote 0 a.") and plain["context_before"][0]["text"].startswith("Context 0.")
    assert [q["text"] for q in old["context_before"]] == [RI.WITHHELD] and [q["text"] for q in old["excerpts"]] == [RI.WITHHELD, "No.", ASK]


# ---- the masker: everyday words ---------------------------------------------------------------------------------------------------------------------------------------------------------

def mask(text, people=("Marla Quince", "Ted Brandvold"), german=False):
    n = RI.Names(list(people), RI.Labels()); n.german = german
    return RI.mask_text(text, n)


EVERYDAY = [
    "Both said yes.", "Whoever told you is wrong.", "Dude, stop.", "Babe, please.", "Sweetheart, listen.", "Guys, calm down.", "Folks, listen up.", "Each of us told them.", "Neither knew what to say.",
    "Several said no.", "Others heard it too.", "None told me anything.", "Bro, I said no.", "Mate, listen.", "Man, I am so sorry.", "Girl, please.", "Yay, you did it!", "Aww, same!", "Whoa, that was quick.",
    "Perfect, I'll book it.", "Done, she was lovely.", "Received, signing now.", "Fixed, thanks.", "Brilliant, thank you.", "Wonderful, I'm glad.", "Amazing, thank you.", "Almost, sending in 20 minutes.",
    "Probably, yes.", "Technically, you are right.", "Moreover, they agreed.", "Congratulations, you did it.", "Noooo, really?", "Haha, we just met.", "Lol, same.", "Omg, no.", "Whichever you pick works.",
    "Hola, podemos vernos el viernes?", "Bueno, olvídalo.", "Gracias, nos vemos.", "Merci, à demain.", "Bonjour, ça va?", "Ciao, a presto.", "Danke, bis morgen.", "Cześć, możemy się spotkać?",
    "Dobrze, jak chcesz.", "Привет, может встретимся?", "Ладно, забудь.", "See Section 12 and Article 9 of Schedule 2.", "We are in Room C on Level 3.", "Take the Road and then the Avenue.",
    "Sra. means Mrs. in Spanish.", "The Sra said no.", "Herr and Frau are German titles.", "Pani called.", "Señora said hi.", "Madame said no.",
]


@pytest.mark.parametrize("text", EVERYDAY)
def test_everyday_words_are_left_alone(text):
    assert mask(text) == text and mask(text, german=True) == text


NAMES_MUST_GO = [
    ("Kenji said no.", "Kenji"), ("Ask Kenji, he never says no.", "Kenji"), ("Anna, can you call?", "Anna"), ("Dear Sam, I am writing", "Sam"), ("Hi Sam, quick one", "Sam"), ("I met O'Brien there", "O'Brien"),
    ("ask Jean-Luc about it", "Jean-Luc"), ("with Zoë and José tonight", "Zoë"), ("Ask Dr. Patel about it and tell Mr. Smith too.", "Patel"), ("Call Ms. Okonkwo at the office", "Okonkwo"), ("Prof. Lee said no", "Lee"),
    ("Sra. López dijo que no", "López"), ("Srta. Pérez llamó", "Pérez"), ("Mrs Alvarez called me", "Alvarez"), ("Herr Müller called", "Müller"), ("Pani Kowalska said no", "Kowalska"), ("Señora Gómez was there", "Gómez"),
    ("Madame Dupont wrote", "Dupont"), ("Signora Rossi agreed", "Rossi"), ("I saw Priya and Marcus there", "Priya"), ("Thanks Okafor, that helps", "Okafor"), ("Tell Wojciech and Aleksandra", "Wojciech"),
    ("it was Marta's idea", "Marta"), ("Sorry Rob, I can't", "Rob"), ("Hey Ines, just between us", "Ines"),
]


@pytest.mark.parametrize("text,name", NAMES_MUST_GO)
def test_names_are_still_masked(text, name):
    assert name not in mask(text) and name not in mask(text, german=True), (text, mask(text), mask(text, german=True))


SECRETS = [
    ("mail me at anna.kowalska77@gmail.com now", "anna.kowalska77"), ("call +44 20 7946 0958 tonight", "7946"), ("ring (555) 123-4567 please", "123-4567"), ("my IG: kofi_w and snap: kofi.snap", "kofi"),
    ("insta @kofi_w", "kofi_w"), ("card 4111 1111 1111 1111", "4111"), ("IBAN PL61 1090 1014 0000 0712 1981 2874", "1090"), ("see https://secret.example.org/a?b=1", "secret.example"), ("write to user37@example.com", "user37"),
    ("telegram: @someone_here", "someone_here"), ("a.b@c.de is mine", "a.b@c.de"), ("Meine Nummer ist 0151/12345683", "12345683"), ("Rufnummer 0176 12345684 oder bitte mail an klaus.berg28@gmx.de", "klaus.berg28"),
]


@pytest.mark.parametrize("text,secret", SECRETS)
def test_contact_details_are_still_masked_also_in_a_german_chat(text, secret):
    assert secret not in mask(text) and secret not in mask(text, german=True)


def test_the_lists_do_not_overlap_and_no_name_is_an_everyday_word():
    assert not (W.DE_NOUNS & W.FIRST_NAMES) and not (W.COMMON_MORE & W.FIRST_NAMES) and not (W.DE_CUES & W.FIRST_NAMES) and not (W.DE_WORDS & W.FIRST_NAMES) and not (W.DE_NOUNS & W.COMMON_MORE & W.FIRST_NAMES)
    for w in ("will", "mark", "may", "grace", "hope", "rose", "bill", "pat", "joy", "dean", "jack", "frank"): assert w not in W.COMMON_MORE and RI._fold(w) not in W.DE_NOUNS     # names that are also everyday words stay names
    for lst in (W.COMMON_MORE, W.DE_NOUNS, W.DE_CUES, W.DE_SHARED, W.DE_WORDS, W.FIRST_NAMES): assert all(w == w.lower() and w.strip() == w for w in lst)


def test_a_name_that_is_also_an_everyday_word_is_still_taken_for_a_name():
    assert mask("Ask Grace about it", people=("Zed Zeta",)) == "Ask [name] about it" and mask("Tell Rose and Hope", people=("Zed Zeta",)) == "Tell [name] and [name]"


def test_a_word_of_the_newer_lists_is_still_a_name_right_after_a_title():
    assert mask("Mr. Land said no", people=("Zed Zeta",)) == "Mr. [name] said no" and mask("Frau Berg called", people=("Zed Zeta",)) == "Frau [name] called" and mask("Sra. Man called", people=("Zed Zeta",)) == "Sra. [name] called"
    assert mask("Mrs Dude came", people=("Zed Zeta",)) == "Mrs [name] came" and mask("Ask Prof. Spanish", people=("Zed Zeta",)) == "Ask Prof. [name]"
    assert mask("I saw Dr. Who on tv", people=("Zed Zeta",)) == "I saw Dr. Who on tv"                              # a word of the old list is left as it always was


def test_the_word_before_is_found_without_looking_further_than_it_must():
    assert RI._token_before("ab cd  ef", 7) == "cd" and RI._token_before("ab cd", 3) == "ab" and RI._token_before("abcd", 2) == "" and RI._token_before("", 0) == "" and RI._token_before(" x", 1) == ""
    assert len(RI._token_before("x" * 100 + " Y", 101)) == 40


def test_the_masker_is_fast_on_a_long_word_and_on_hostile_text():
    n = RI.Names(["Zed Zeta", "Yan Ypsilon"], RI.Labels()); t0 = time.perf_counter()
    for c in ("A" * 100000, "ha" * 100000 + "x", "Noooooo" * 30000, "ä" * 100000, "@a" * 50000, "a@" * 50000, "x@y " * 50000, "Ab " * 100000, "Der Bahnhof am Montag. " * 5000, "Ich bin " + "Ab-Cd " * 40000, "1 2 3 4 " * 30000 + "Uhr"):
        RI.mask_text(c, n)
    assert time.perf_counter() - t0 < 12.0, "the masker is slow on a long text"


def test_an_address_in_a_text_with_an_at_sign_is_still_one_handle_or_one_email():
    n = RI.Names(["Zed Zeta"], RI.Labels())
    assert RI.mask_text("write (a@b) or @bob or x@ or @@ or a@ ok", n) == "write [email] or [handle] or [email] or @@ or [email] ok"


# ---- the masker: German ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

GERMAN_STAY = [
    "Wir treffen uns um 18:30 am Bahnhof", "Das kostet 1.000.000 Euro, z.B. nicht machbar", "am 12.03.2024 um 10 Uhr", "Ruf mich an, wenn du Zeit hast", "Montag Morgen 9 Uhr bitte", "Samstag Abend 20 Uhr im Kino",
    "Ich habe den Termin vergessen", "Kannst du mir bitte das Paket bringen?", "Danke für die Nachricht, ich melde mich morgen.", "Hast du Hunger? Ich habe noch Pizza.", "Ich brauche Hilfe bei der Rechnung.",
    "Wir gehen ins Kino und danach zum Italiener.", "Bis Freitag brauche ich das Ergebnis.", "Die Besprechung ist am Dienstag um 14 Uhr im Büro.", "Hast du schon mit dem Chef gesprochen?",
    "Ich habe heute keine Lust auf Arbeit.", "Meine Mutter kommt am Sonntag zu Besuch.", "Wo ist denn der Schlüssel? Ich finde das Handy nicht.", "Sie hat eine Entschuldigung geschrieben.",
    "Ich bin gerade beim Arzt und danach im Supermarkt.", "Wir haben zwei Wochen Urlaub im August.", "Die Wohnung hat drei Zimmer und einen Balkon.", "Ich warte seit einer Stunde auf eine Antwort.",
    "Hast du die Unterlagen für den Vertrag?", "Er hat mir die Wahrheit gesagt.", "Ich habe Angst vor dem Gespräch mit meinem Vater.", "Wir brauchen noch Brot, Milch und Käse.", "Vielen Dank für die Einladung zur Hochzeit.",
    "Ich habe die Karten für das Konzert am Samstag gekauft.", "Hast du den Brief vom Finanzamt gelesen?", "Mein Bruder hat gestern sein Examen bestanden.", "Wann kommt der Techniker? Ich warte schon den ganzen Vormittag.",
    "Der Hund muss zum Tierarzt, die Impfung ist fällig.", "Bring bitte den Laptop und das Ladekabel mit.", "Dein Geschenk liegt auf dem Tisch in der Küche.", "Am Donnerstag ist ein Feiertag, das Büro bleibt zu.",
    "Hast du die Hausaufgaben für den Unterricht gemacht?", "Ich habe eine Frage zur Abrechnung des letzten Monats.", "Kannst du mir das Passwort für das WLAN geben?", "Das Treffen mit dem Vermieter ist am Montag um 11 Uhr.",
]
GERMAN_GO = [
    ("Hallo Klaus, ich habe heute mit Klaus gesprochen", "Klaus"), ("Ich habe gestern Anna gesehen und sie hat nichts gesagt", "Anna"), ("Wir treffen den Klaus beim Bahnhof", "Klaus"), ("Hast du die Anna schon angerufen?", "Anna"),
    ("Herr Müller hat gesagt, dass er nicht kommt", "Müller"), ("Frau Schmidt ist heute nicht im Büro", "Schmidt"), ("Kannst du Jonas fragen? Er weiß das.", "Jonas"), ("Ich war gestern beim Wolfgang und er hat nichts gesagt.", "Wolfgang"),
    ("Das hat mir die Petra erzählt, ich glaube ihr nicht.", "Petra"), ("Lena, kannst du mir bitte helfen?", "Lena"), ("Wir fahren mit Tobias und Sabine nach Hamburg.", "Tobias"), ("Sag Michael bitte, dass ich später komme.", "Michael"),
    ("Heute kommt der Peter zum Abendessen.", "Peter"), ("Ich habe dem Stefan eine Nachricht geschickt.", "Stefan"), ("Danke, Kerstin, das war sehr nett.", "Kerstin"), ("Ruf bitte Dr. Weber an", "Weber"),
    ("Wir haben mit Frau Dr. Kowalczyk gesprochen", "Kowalczyk"), ("Es war die Katharina, nicht die Julia.", "Katharina"), ("Kannst du bitte Wojciech anrufen?", "Wojciech"), ("Ich treffe mich morgen mit Dr. Hartmann.", "Hartmann"),
    ("Hallo Svenja, hast du kurz Zeit?", "Svenja"), ("Ich habe Zeynep gestern im Supermarkt getroffen.", "Zeynep"), ("Wir haben mit Frau Nowak gesprochen und Herr Brandt war auch da.", "Brandt"),
]


@pytest.mark.parametrize("text", GERMAN_STAY)
def test_german_nouns_stay_readable(text):
    assert mask(text) == text, mask(text)


@pytest.mark.parametrize("text,name", GERMAN_GO)
def test_names_in_german_text_are_still_masked(text, name):
    assert name not in mask(text) and name not in mask(text, german=True), (text, mask(text))


def test_a_german_chat_is_found_by_its_words_and_an_english_one_is_not():
    de = [("Anna", "Wir treffen uns am Bahnhof, ich habe den Termin vergessen"), ("Ben", "Ist das dein Ernst? Ich habe keine Zeit mehr für das Treffen"), ("Anna", "Du hast mir versprochen, dass du heute pünktlich bist.")] * 12
    en = [("Anna", "We are meeting at the station, I forgot about the appointment"), ("Ben", "Is that serious? I have no more time for the meeting")] * 12
    assert RI.german_chat([t for _, t in de]) is True and RI.german_chat([t for _, t in en]) is False and RI.german_chat([]) is False and RI.german_chat(["Wir treffen uns"]) is False
    assert RI.german_like("Ich habe keine Zeit, das ist nicht gut") is True and RI.german_like("I am at the Bahnhof with Klaus") is False and RI.german_like("Danke") is False


def test_a_german_chat_is_masked_as_german_when_a_review_is_kept():
    de = [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate([("Anna Roth", "Wir treffen uns am Bahnhof, ich habe den Termin vergessen"), ("Ben Maier", "Ist das dein Ernst? Ich habe keine Zeit mehr für das Treffen"),
                                                                                  ("Anna Roth", "Du hast mir versprochen, dass du heute pünktlich bist. Rufst du bitte die Petra an?"), ("Ben Maier", "Nein, das mache ich nicht, ruf du doch beim Klaus an")] * 12, 1)]
    it = {"type": "flag", "evidence": [{"n": 41, "who": "Anna Roth", "text": "x"}], "actor": "Anna Roth", "target": "Ben Maier"}
    s = RI.snapshot(it, ["Anna Roth", "Ben Maier"], de)
    assert s["excerpts"][0]["text"] == "Wir treffen uns am Bahnhof, ich habe den Termin vergessen" and [q["text"] for q in s["context_before"]] == [
        "Du hast mir versprochen, dass du heute pünktlich bist. Rufst du bitte die [name] an?", "Nein, das mache ich nicht, ruf du doch beim [name] an"]


def test_a_german_word_in_an_english_text_is_not_enough_to_stop_masking_names():
    assert mask("I am Peter and Peter said hi to Kenji") == "I am [name] and [name] said hi to [name]"
    assert mask("Danke, I met Wojciech at the Bahnhof") == "Danke, I met [name] at the Bahnhof"
    assert mask("Ask Wojciech and Gottlieb, they know") == "Ask [name] and [name], they know"
