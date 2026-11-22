"""The T track, version 2 (felixa_fem/timing2.py and warmth.py): twelve more patterns that need time. Made-up messages; every expected value is worked out by hand.
Each pattern has a chat that shows it and a twin that looks similar and must not fire. A marker never moves a stage and names no motive."""
from ptb_app import fem_adapter
from ptb_app.felixa_fem import timing2 as T2, warmth as W
from ptb_app.felixa_fem.model import Message

H, D = 3600.0, 86400.0


def M(rows):
    return [Message(f"M{i}", i, s, text, float(t), None, None, None) for i, (s, text, t) in enumerate(rows, 1)]


def kinds(markers): return [(m["kind"], m["n"], m["person"]) for m in markers]


def ev(n, speaker, kind, t, target=None, codes=(), counts=True, strength=2): return {"n": n, "speaker": speaker, "kind": kind, "t": float(t), "target": target, "codes": list(codes), "counts": counts, "strength": strength}


def test_warmth_word_rules_and_negation():
    assert W.warm("I love you") and W.warm("I miss you so much") and W.warm("you are amazing") and W.warm("so happy ❤")
    assert not W.warm("I don't love you") and not W.warm("I never said I miss you") and not W.warm("the meeting is at noon")
    assert W.cold("ok") and W.cold("whatever") and not W.cold("ok, I can come on Friday if that works for everyone")
    assert W.distance("I'm not sure about us") and W.noncommittal("maybe, we'll see") and W.plan("let's meet for dinner on friday") and W.checkin("any update?") and W.agitated("WHY ARE YOU DOING THIS")


def test_breadcrumbing_short_messages_days_apart_with_no_plan():
    rows = [("A", "hey you", 0), ("B", "Hi! How was your week? Mine was busy but good, we should catch up properly", 3600), ("A", "thinking of u", 1 * D), ("A", "hey", 2.5 * D), ("A", "miss this chat", 4 * D), ("A", "hi stranger", 5.5 * D)]
    assert ("breadcrumbing", 5, "A") in kinds(T2.run(M(rows), []))
    twin = rows[:3] + [("A", "dinner on friday at 7?", 2.5 * D)] + rows[4:]
    assert not any(k[0] == "breadcrumbing" for k in kinds(T2.run(M(twin), [])))
    close = [("A", w, 600 * i) for i, w in enumerate(["hey", "hi", "yo", "sup", "hey"])]
    assert not any(k[0] == "breadcrumbing" for k in kinds(T2.run(M(close), [])))


def test_benching_non_committal_answers_after_a_plan():
    rows = [("B", "let's meet for dinner on friday", 0), ("A", "maybe", 1 * H), ("B", "shall we go to the movie then", 5 * H), ("A", "we'll see", 20 * H), ("A", "let's see how the week goes", 30 * H)]
    assert ("benching", 5, "A") in kinds(T2.run(M(rows), []))
    assert not any(k[0] == "benching" for k in kinds(T2.run(M(rows[:3]), [])))


def test_initiator_imbalance():
    rows = [("A", "hi", 0), ("B", "hello", 60), ("A", "morning", 10 * H), ("B", "hi", 10 * H + 60), ("A", "evening", 20 * H), ("A", "again", 30 * H), ("B", "yes", 30 * H + 60), ("A", "next day", 45 * H), ("B", "hm", 45 * H + 60)]
    assert ("initiator", 8, "A") in kinds(T2.run(M(rows), []))
    even = [("A", "hi", 0), ("B", "hello", 60), ("B", "morning", 10 * H), ("A", "hi", 10 * H + 60), ("A", "evening", 20 * H), ("B", "hey", 30 * H), ("A", "hi", 40 * H), ("B", "yo", 50 * H)]
    assert not any(k[0] == "initiator" for k in kinds(T2.run(M(even), [])))


def test_hoovering_warmth_soon_after_a_boundary_aimed_at_the_writer():
    rows = [("A", "I keep calling because I need you", 0), ("B", "Please stop contacting me.", 100), ("A", "ok", 200), ("A", "I miss you so much, come back", 2 * D)]
    e = [ev(2, "B", "boundary", 100, target="A", strength=0)]
    assert ("hoovering", 4, "A") in kinds(T2.run(M(rows), e))
    assert not any(k[0] == "hoovering" for k in kinds(T2.run(M(rows[:3]), e)))
    assert not any(k[0] == "hoovering" for k in kinds(T2.run(M(rows), [])))


def test_love_bombing_many_warm_messages_in_a_day_much_more_than_the_other_side():
    rows = [("A", f"I love you so much {k}", 600 * k) for k in range(12)] + [("B", "thanks", 7500)]
    assert ("lovebomb", 12, "A") in kinds(T2.run(M(rows), []))
    mutual = [("A", f"I love you {k}", 900 * k) if k % 2 == 0 else ("B", f"I love you too {k}", 900 * k) for k in range(24)]
    assert not any(k[0] == "lovebomb" for k in kinds(T2.run(M(mutual), [])))
    slow = [("A", f"I love you {k}", 3 * D * k) for k in range(12)]
    assert not any(k[0] == "lovebomb" for k in kinds(T2.run(M(slow), [])))


def test_idealise_then_devalue_warm_harm_warm_within_a_day():
    rows = [("A", "you are amazing", 0), ("A", "you are useless and pathetic", 4 * H), ("A", "I love you, sorry", 8 * H)]
    e = [ev(2, "A", "harm", 4 * H, target="B")]
    assert ("swing", 2, "A") in kinds(T2.run(M(rows), e))
    assert not any(k[0] == "swing" for k in kinds(T2.run(M(rows[:2]), e)))
    assert not any(k[0] == "swing" for k in kinds(T2.run(M(rows), [ev(2, "A", "harm", 4 * H, target="B", counts=False)])))


def test_mixed_signals_warm_then_holding_back_within_a_day():
    rows = [("A", "I love you", 0), ("A", "I'm not sure about us", 5 * H)]
    assert ("mixed", 2, "A") in kinds(T2.run(M(rows), []))
    assert not any(k[0] == "mixed" for k in kinds(T2.run(M([("A", "I love you", 0), ("A", "I'm not sure about us", 3 * D)]), [])))


def test_sudden_warmth_drop_against_the_writers_own_baseline():
    base = [("A", "I love talking to you, today was really lovely and long", 600 * k) for k in range(4)]
    rows = base + [("A", "ok", 3000), ("A", "fine", 3600), ("A", "k", 4200)]
    assert ("warmth_drop", 7, "A") in kinds(T2.run(M(rows), []))
    assert not any(k[0] == "warmth_drop" for k in kinds(T2.run(M(rows[:6]), [])))
    assert not any(k[0] == "warmth_drop" for k in kinds(T2.run(M([("A", "ok", 60 * k) for k in range(8)]), [])))


def test_excess_checking_by_message_with_few_answers():
    rows = [("A", "any update?", 0), ("A", "where are you", 1000), ("B", "busy", 1500), ("A", "did you see my message", 2500), ("A", "are you there", 4000)]
    assert ("checking", 5, "A") in kinds(T2.run(M(rows), []))
    answered = [("A", "any update?", 0), ("B", "working on it", 100), ("A", "where are you", 1000), ("B", "here", 1100), ("A", "did you see my message", 2500), ("B", "yes", 2600), ("A", "are you there", 4000), ("B", "yes", 4100)]
    assert not any(k[0] == "checking" for k in kinds(T2.run(M(answered), [])))


def test_withdrawal_after_a_complaint_the_person_never_answers():
    rows = [("B", "hi", 0), ("B", "hello?", 60), ("A", "you never listen and I am hurt", 120), ("B", "ok", 180), ("A", "ok so?", 1 * D)]
    # A's complaint is aimed at B; B writes nothing more although the chat goes on
    e = [ev(3, "A", "boundary", 120, target="B", strength=0)]
    assert ("withdrawal", 3, "B") in kinds(T2.run(M(rows[:3] + [("A", "hello again", 1 * D)]), e))
    assert not any(k[0] == "withdrawal" for k in kinds(T2.run(M(rows), e)))


def test_pressure_after_refusal_two_demands_within_an_hour():
    rows = [("A", "send it now", 0), ("B", "no", 60), ("A", "I said send it", 600), ("A", "send it or else", 1200)]
    e = [ev(3, "A", "harm", 600, target="B", codes=["ESC-04"]), ev(4, "A", "harm", 1200, target="B", codes=["ESC-04"])]
    assert ("pressure", 4, "A") in kinds(T2.run(M(rows), e))
    far = [ev(3, "A", "harm", 600, target="B", codes=["ESC-04"]), ev(4, "A", "harm", 600 + 3 * H, target="B", codes=["ESC-04"])]
    assert not any(k[0] == "pressure" for k in kinds(T2.run(M(rows), far)))


def test_agitation_cues_four_loud_messages_in_two_minutes():
    rows = [("A", "WHY ARE YOU DOING THIS", 0), ("A", "ANSWER ME!!!", 30), ("A", "what is wrong with you???", 60), ("A", "I CANNOT BELIEVE THIS", 90)]
    assert ("agitation", 4, "A") in kinds(T2.run(M(rows), []))
    assert not any(k[0] == "agitation" for k in kinds(T2.run(M([("A", "ok", 0), ("A", "fine", 30), ("A", "sure", 60), ("A", "yes", 90)]), [])))


def test_the_markers_ride_in_the_fem_result_describe_timing_and_change_no_stage():
    rows = [{"i": i + 1, "speaker": s, "label": s, "text": t, "src_id": f"M{i + 1}", "t": float(ts), "hand": False, "contact": False, "pasted": False, "block": False} for i, (s, t, ts) in enumerate(
        [("A", "I love you", 0), ("B", "hello", 60), ("A", "I'm not sure about us", 1000), ("B", "ok", 1060)])]
    r = fem_adapter.run(rows, [], None, "standard", 2, [])
    mm = [m for m in r["timing"]["markers"] if m["kind"] == "mixed"]
    assert mm and mm[0]["category"] == "pre-toxic" and mm[0]["pattern"][0]["id"] == "G06" and mm[0]["track"] == "timing"
    base = fem_adapter.run(rows, [], None, "standard", 2, [])["exchange_results"][0]["loud"]["by_message"]
    assert base == r["exchange_results"][0]["loud"]["by_message"] and all(s["stage"] == 0 for s in base)          # a timing marker never moves a stage
