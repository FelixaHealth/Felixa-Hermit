"""The "close call" hint on the S2-to-S3 border. It only describes how near the stage was to the line; it changes no stage and no mark. Made-up chats only."""
from ptb_app.felixa_fem import analyze
from ptb_app.felixa_fem.analyze2 import close_call


def ev(strength, kind="harm", who="A", target="B"): return {"kind": kind, "strength": strength, "speaker": who, "target": target, "signs": [3], "counts": True}


def back(strength, kind="harm"): return ev(strength, kind, who="B", target="A")


def test_s3_resting_on_one_reply_is_a_close_call():
    r = close_call(3, [ev(2), back(1)])
    assert r["is"] is True and r["clear_attacks"] == 1 and "border" in r["says"]


def test_s3_with_several_replies_is_not():
    assert close_call(3, [ev(2), back(1), back(2)])["is"] is False


def test_s2_although_a_reply_was_found_is_a_close_call():
    assert close_call(2, [ev(2), back(1)])["is"] is True


def test_calm_or_clear_cases_are_not():
    assert close_call(0, [])["is"] is False and close_call(2, [ev(2), ev(3)])["is"] is False and close_call(1, [ev(1)])["says"] is None


def test_only_harm_events_count():
    assert close_call(3, [ev(2), back(1), back(3, "repair"), back(3, "boundary")])["is"] is True


def c(n, strength, target): return {"n": n, "codes": ["ESC-02"], "strength": strength, "target": target, "signs": [], "stance": "endorsed", "source": "rules", "source_ref": None}


def rows(k):
    return [{"n": i, "speaker": "AB"[i % 2], "text": "x", "t": 1000.0 + 60 * i, "message_id": f"M{i}", **({"reply_to": f"M{i - 1}"} if i > 1 else {})} for i in range(1, k + 1)]


def test_the_hint_is_in_the_result_and_changes_nothing_else():
    cs = [c(3, 2, "A"), c(4, 2, "B"), c(5, 1, "A"), c(6, 1, "B")]          # message 3, 5 are by B, 4, 6 by A: each aims at the other person
    r = analyze(rows(6), cs)
    x = r["exchange_results"][0]["loud"]
    assert set(x["close_call"]) == {"is", "clear_attacks", "says"} and x["close_call"]["clear_attacks"] == 2
    assert x["close_call"]["is"] == (x["peak"] == 3)
