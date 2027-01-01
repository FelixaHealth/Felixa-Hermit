"""S3 (the conflict feeds itself): after a clear attack, another writer hits back at the attacker or joins in against the same person. Made-up chats; behaviour, not accuracy."""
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


def test_a_mild_hit_back_after_a_clear_attack_reaches_s3():
    cands = [_c(1, "ESC-02", 2, "B"), _c(2, "ESC-03", 1, "A")]
    assert _peak(ROWS, cands) == 3

def test_a_mild_joiner_against_the_same_person_reaches_s3():
    rows = [("A", "You are useless."), ("C", "Yes, every time.")]
    assert _peak(rows, [_c(1, "ESC-02", 2, "B"), _c(2, "ESC-03", 1, "B")]) == 3

def test_a_reply_before_the_first_clear_attack_does_not_count():
    rows = [("B", "Sure, genius."), ("A", "You are useless."), ("B", "Please stop.")]
    assert _peak(rows, [_c(1, "ESC-03", 1, "A"), _c(2, "ESC-02", 2, "B"), {"n": 3, "codes": ["BND"], "strength": 0, "target": "A", "stance": "endorsed"}]) == 2

def test_mild_digs_both_ways_without_a_clear_attack_stay_below_s2():
    cands = [_c(1, "ESC-03", 1, "B"), _c(2, "ESC-03", 1, "A")]
    assert _peak(ROWS, cands) == 1

def test_a_friendly_jab_back_does_not_count():
    rows = [("A", "You are useless."), ("B", "Love you too, muppet haha")]
    assert _peak(rows, [_c(1, "ESC-02", 2, "B"), {**_c(2, "ESC-03", 1, "A"), "stance": "humour"}]) == 2
