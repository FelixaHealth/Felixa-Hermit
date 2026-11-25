"""The order-only fallback: a chat with too few times and reply links is read from words and message order only, when the caller asks. Made-up chats only.
It is off by default, it never gives a quiet stage, it says so in the result, and a chat that passes the gate is read exactly as before."""
from ptb_app import fem_adapter
from ptb_app.felixa_fem import analyze, analyze_phase1


def bare(rows):
    return [{"n": i, "speaker": s, "text": t} for i, (s, t) in enumerate(rows, 1)]


def cand(n, codes=(), strength=1, target=None, signs=(), stance="endorsed"):
    return {"n": n, "codes": list(codes), "strength": strength, "target": target, "signs": list(signs), "stance": stance, "source": "rules", "source_ref": None}


ROWS = [("A", "Plan for Friday?"), ("B", "Fine by me."), ("A", "You are clueless."), ("B", "And you are an idiot."), ("A", "Shut up, loser."), ("B", "Make me."), ("A", "You are pathetic."), ("B", "You are worse.")]
CANDS = [cand(3, ["ESC-02"], 2, "B"), cand(4, ["ESC-02"], 2, "A"), cand(5, ["ESC-02"], 2, "B"), cand(7, ["ESC-02"], 3, "B"), cand(8, ["ESC-02"], 3, "A")]


def test_the_package_keeps_the_gate_unless_asked_and_the_app_asks():
    r = analyze(bare(ROWS), CANDS)
    assert r["status"] == "not_read" and r["mode"] == "full" and r["read_basis"] is None and r["exchange_results"] == []


def test_the_fallback_reads_the_loud_track_and_says_so():
    r = analyze(bare(ROWS), CANDS, order_fallback=True)
    assert r["status"] == "read" and r["mode"] == "order_only" and "words and message order only" in r["read_basis"]
    assert r["gate"]["passed"] is False                                       # the gate result is kept as it was: the fallback does not pretend the chat had times
    ex = r["exchange_results"][0]
    assert ex["loud"]["peak"] >= 3 and any(m["mark"] == "E" for m in ex["marks"])
    assert any("words and message order only" in n for n in r["notes"])


def test_the_loud_stage_does_not_depend_on_times_or_links():
    timed = [{**m, "t": 1000.0 + 60 * m["n"], "message_id": f"M{m['n']}", **({"reply_to": f"M{m['n'] - 1}"} if m["n"] > 1 else {})} for m in bare(ROWS)]
    a = analyze(timed, CANDS); b = analyze(bare(ROWS), CANDS, order_fallback=True)
    assert a["mode"] == "full" and b["mode"] == "order_only"
    assert [x["stage"] for x in a["exchange_results"][0]["loud"]["by_message"]] == [x["stage"] for x in b["exchange_results"][0]["loud"]["by_message"]]
    assert [(m["n"], m["mark"]) for m in a["exchange_results"][0]["marks"] if m["track"] == "loud"] == [(m["n"], m["mark"]) for m in b["exchange_results"][0]["marks"] if m["track"] == "loud"]


def test_the_quiet_track_is_off_without_times():
    rows = [("A", "Anyone up for a game?"), ("B", "sure"), ("C", "yes"), ("A", "Great, 8pm?"), ("B", "ok"), ("C", "ok"), ("D", "can I join too?"), ("A", "so, 8pm then"), ("B", "yes"), ("C", "yes"), ("D", "hello? I can join?"), ("A", "who has the map"), ("B", "me"), ("C", "ok"), ("D", "anyone?")]
    r = analyze(bare(rows), [], order_fallback=True)
    assert r["status"] == "read" and r["exchange_results"][0]["quiet"] == [] and not any(m["mark"] == "Q" for m in r["marks"])


def test_a_chat_that_passes_the_gate_is_read_in_full_mode_with_the_fallback_on():
    timed = [{**m, "t": 1000.0 + 60 * m["n"]} for m in bare(ROWS)]
    r = analyze(timed, CANDS, order_fallback=True)
    assert r["status"] == "read" and r["mode"] == "full" and r["read_basis"] is None and r["gate"]["passed"] is True


def test_with_no_speech_at_all_there_is_nothing_to_read_even_with_the_fallback():
    assert analyze_phase1([], [], order_fallback=True)["status"] == "not_read"
    assert analyze_phase1([{"n": 1, "speaker": "A", "text": "", "presence": "joined"}], [], order_fallback=True)["status"] == "not_read"


def test_the_adapter_passes_the_switch_and_keeps_the_default():
    from ptb_app import pipeline
    prepared = pipeline.prepare([{"n": i, "who": s, "text": t, "t": None} for i, (s, t) in enumerate(ROWS, 1)])
    on = fem_adapter.run(prepared, [], None, "standard", 2)                                              # the app's default: FEM always reads
    off = fem_adapter.run(prepared, [], None, "standard", 2, order_fallback=False)                       # the gate of the spec, as a switch
    assert off["status"] == "not_read" and on["status"] == "read" and on["mode"] == "order_only"
    assert fem_adapter.run_safe(prepared)["status"] == "read" and fem_adapter.run_safe(prepared, order_fallback=False)["status"] == "not_read"
    assert fem_adapter.Live().add({"i": 1, "label": "P1", "speaker": "A", "text": "hi", "t": None})["status"] == "read"          # the live reader reads too
