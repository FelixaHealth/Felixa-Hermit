"""S3 (the conflict feeds itself) needs clear attacks from two different writers (rule added 2026-11-22). Made-up chats; behaviour, not accuracy."""
from ptb_app.felixa_fem import analyze2

def _peak(rows, cands):
    msgs = [{"n": i + 1, "speaker": s, "text": t, "t": 1000 + 60 * i} for i, (s, t) in enumerate(rows)]
    res = analyze2.analyze(msgs, cands)
    return max(x["loud"]["peak"] for x in res["exchange_results"])

ROWS = [("A", "You are useless."), ("B", "That is not fair."), ("A", "Go away, you clown."), ("B", "Please stop."), ("A", "You are a joke."), ("B", "I am done.")]

def _c(n, code, strength, target, extra=()):
    return {"n": n, "codes": [code, *extra], "strength": strength, "target": target, "stance": "endorsed"}

def test_one_writer_attacking_again_and_again_stays_s2():
    cands = [_c(1, "ESC-02", 2, "B"), _c(3, "ESC-02", 2, "B"), _c(5, "ESC-02", 2, "B"), {"n": 4, "codes": ["BND"], "strength": 0, "target": "A", "stance": "endorsed"}]
    assert _peak(ROWS, cands) == 2

def test_two_writers_each_attacking_clearly_reach_s3():
    rows = [("A", "You are useless."), ("B", "You are the clueless one."), ("A", "Go away, you clown."), ("B", "Look who is talking, you fraud."), ("A", "You are a joke."), ("B", "So are you.")]
    cands = [_c(1, "ESC-02", 2, "B"), _c(2, "ESC-02", 2, "A"), _c(3, "ESC-02", 2, "B"), _c(4, "ESC-02", 2, "A"), _c(5, "ESC-05", 2, "B"), _c(6, "ESC-02", 2, "A")]
    assert _peak(rows, cands) >= 3
