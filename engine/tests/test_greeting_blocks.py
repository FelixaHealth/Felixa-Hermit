"""The false flag: a burst of very short lines that is a sung greeting, a list or a quote must not be read as Pestering (K08, four or more messages in a row from one person that the engine reads).
A real pressure burst still must. The sung greeting here is a made-up version of the one that raised a false flag in a real chat. Synthetic text only."""
import pytest

from ptb_app import config, pipeline

REQ = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="very_sensitive", engine={"key": "rules"}, context={"key": "general", "areas": []})


def run(rows, times=None, req=None):
    msgs = [{"n": i, "who": w, "text": t, "t": (times[i - 1] if times else None)} for i, (w, t) in enumerate(rows, 1)]
    return pipeline.run(msgs, req or REQ)


def k08(r): return [f for f in r["flags"] if f["behaviour"]["id"] == "K08"]


def clock(rows, gap):
    return [1_700_000_000.0 + i * gap for i in range(len(rows))]


SONG = [("Dana Reed", "How are you today?"), ("Theo Marsh", "Don't know"), ("Theo Marsh", "I wish it was a message from you"), ("Theo Marsh", "Happy birthday to you"), ("Theo Marsh", "Happy birthday to you"),
        ("Theo Marsh", "Happy birthday dear Dana"), ("Theo Marsh", "Happy birthday to you"), ("Dana Reed", "Thank you, that is kind.")]
PRESSURE = [("Dana Reed", "I need some time to think."), ("Theo Marsh", "Hello?"), ("Theo Marsh", "Are you there?"), ("Theo Marsh", "Answer me"), ("Theo Marsh", "Why are you ignoring me?"),
            ("Theo Marsh", "Pick up the phone"), ("Dana Reed", "Please stop.")]


# ---- the sung greeting ---------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_sung_greeting_is_not_pestering_with_and_without_times():
    for times in (None, clock(SONG, 200.0), clock(SONG, 10.0)):                                    # no times, three minutes apart (so the 120 second collapse does not join them), seconds apart
        r = run(SONG, times); assert k08(r) == [], times
        assert r["summary"]["sung_or_list_blocks"] == 1 and "1 sung greeting or list of short lines was set aside and not read for patterns." in r["summary"]["notes"]


def test_the_same_lines_without_the_greeting_words_are_pestering_so_the_test_is_meaningful(monkeypatch):
    monkeypatch.setattr(pipeline, "mark_blocks", lambda msgs: 0)                                     # the old behaviour
    assert k08(run(SONG, clock(SONG, 200.0)))
    assert k08(run(SONG))


def test_the_lines_of_a_block_are_one_unread_turn_and_the_rest_still_count():
    prep = pipeline.prepare([{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(SONG, 1)])
    assert [bool(m.get("block")) for m in prep] == [False, False, False, True, True, True, True, False] and [bool(m.get("block_join")) for m in prep] == [False] * 4 + [True] * 3 + [False]
    recs = pipeline.build_records(prep, {}); assert [r.status for r in recs].count("unread") == 4
    turns, members = pipeline.collapse_records(recs, join={k for k, m in enumerate(prep) if m.get("block_join")})
    assert len(turns) == 5 and [t.status for t in turns] == ["ok", "ok", "ok", "unread", "ok"] and members[4] == [4, 5, 6, 7] and members[1] == [1]
    for m in prep[3:7]: assert m["rules"] == () and m["xacts"] == ()                              # a block is never read for cues


def test_a_block_is_never_chosen_for_the_ai_and_no_pattern_detector_reads_it():
    prep = pipeline.prepare([{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(SONG * 8, 1)])
    chosen = pipeline.select_for_model(prep, 300); assert not any(prep[k].get("block") for k in chosen)
    r = run(SONG * 3); assert not any("birthday" in e["excerpt"].lower() for p in r["patterns"] for e in p["evidence"])


# ---- lists and quotes -----------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_numbered_or_bulleted_list_is_one_block_and_a_quote_too():
    for lines in (["1. buy milk", "2. buy eggs", "3. buy bread", "4. buy rice", "5. buy tea", "6. buy salt"], ["- milk", "- eggs", "- bread", "- rice", "- tea", "- salt"], ["\"Roses are red\"", "\"Violets are blue\"", "\"Sugar is sweet\"", "\"And so are you\""]):
        rows = [("Dana Reed", "What do we need?")] + [("Theo Marsh", t) for t in lines] + [("Dana Reed", "Thanks.")]
        r = run(rows); assert k08(r) == [] and r["summary"]["sung_or_list_blocks"] == 1, lines
    # the same four short lines with no mark are not a list
    rows = [("Dana Reed", "What do we need?")] + [("Theo Marsh", t) for t in ["buy milk", "buy eggs", "buy bread", "buy rice", "buy tea", "buy salt"]] + [("Dana Reed", "Thanks.")]
    r = run(rows); assert r["summary"]["sung_or_list_blocks"] == 0 and k08(r)


def test_what_makes_a_block_and_what_does_not():
    def blocks(rows):
        prep = pipeline.prepare([{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows, 1)]); return [k for k, m in enumerate(prep) if m.get("block")]
    A, B = "Theo Marsh", "Dana Reed"
    assert blocks([(A, "Happy birthday to you")] * 2) == []                                                       # two lines are not enough
    assert blocks([(A, "Happy birthday to you")] * 3) == [0, 1, 2]
    assert blocks([(A, "Happy birthday to you"), (A, "Happy birthday to you"), (B, "Thanks!"), (A, "Happy birthday to you")]) == []         # another person's message ends the run
    assert blocks([(A, "Happy birthday to you")] * 3 + [(A, "You better watch your back")]) == [0, 1, 2]       # a message with words about danger is never part of a block (it is held back first)
    assert blocks([(A, "Happy birthday to you"), (A, "Happy birthday?"), (A, "Happy birthday to you"), (A, "Happy birthday to you")]) == []          # a question in the middle splits it into pieces of fewer than three
    assert blocks([(A, "Happy birthday to you please call me")] * 3) == []                                       # 40 characters or more is a message
    assert blocks([(A, "Happy birthday, answer me"), (A, "Happy birthday, please reply"), (A, "Happy birthday, call me")]) == []        # a line that asks for a reply is never part of a block
    assert blocks([(A, "Congratulations!"), (A, "Well done!"), (A, "Bravo!")]) == [0, 1, 2]


# ---- real pressure bursts still count ---------------------------------------------------------------------------------------------------------------------------------------------

def test_real_pressure_bursts_are_still_pestering():
    for times in (None, clock(PRESSURE, 400.0), clock(PRESSURE, 4000.0)):
        r = run(PRESSURE, times); assert k08(r), times
        assert r["summary"]["sung_or_list_blocks"] == 0


@pytest.mark.parametrize("lines", [["Reply", "Reply", "Reply", "Reply", "Reply"], ["Hey", "Hey", "Hey", "Hey"], ["Answer me", "Answer me", "Answer me", "Answer me"], ["Call me back", "Call me back now", "Call me back please", "Call me"]])
def test_repeated_lines_without_greeting_words_are_still_pestering(lines):
    rows = [("Dana Reed", "Not now.")] + [("Theo Marsh", t) for t in lines]
    assert k08(run(rows)), lines


def test_a_burst_that_mixes_greeting_words_and_demands_is_still_pestering():
    rows = [("Dana Reed", "Not now.")] + [("Theo Marsh", t) for t in ["Happy birthday!", "Answer me", "Happy birthday??", "Why do you not reply?", "Hello?"]]
    r = run(rows); assert k08(r) and r["summary"]["sung_or_list_blocks"] == 0


def test_a_greeting_block_before_a_real_burst_does_not_hide_the_burst():
    rows = SONG[:-1] + [("Dana Reed", "Thanks, I need some quiet now.")] + PRESSURE[1:5]
    r = run(rows); flags = k08(r); assert flags and r["summary"]["sung_or_list_blocks"] == 1
    assert all(e["n"] >= 9 for f in flags for e in f["evidence"])                                       # only the burst after the greeting is shown


def test_message_numbers_stay_the_same():
    r = run(SONG + PRESSURE[1:5]); nums = {e["n"] for f in r["flags"] for e in f["evidence"]}
    assert nums and all(1 <= n <= len(SONG) + 4 for n in nums) and r["summary"]["messages_total"] == len(SONG) + 4
