"""The reading of Empathy (empathy_read): every number worked out from a hand-made `found` dict. Pure functions, made-up text only."""
from __future__ import annotations
import json

import pytest

from ptb_app import config, empathy_read as R, tracks as T


def msgs(n, writers="ab", text=None, t0=1_760_000_000.0):
    """n prepared messages written by the people in `writers` in turn (a is P1, b is P2, c is P3 ...)."""
    out = []
    for i in range(1, n + 1):
        w = writers[(i - 1) % len(writers)]
        out.append({"i": i, "text": (text(i) if text else f"message number {i}"), "t": t0 + 60 * i, "speaker": w.upper() + "name", "label": "P" + str("abcdefghijklmnop".index(w) + 1), "hand": False, "contact": False, "pasted": False, "block": False})
    return out


def read_all(p):
    return {m["i"] for m in p}


def moments(p, found, read=None, window=4):
    tags = R.tags_by_message(p, found, read if read is not None else read_all(p))
    return [(x["n"], x["outcome"], x["reply"]["i"] if x["reply"] else None) for x in R.pair_distress(p, tags, read if read is not None else read_all(p), window)]


# ---- the tags of a message ---------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_ten_tags_and_how_they_group():
    assert R.TAGS == ("recognition", "perspective", "validation", "concern", "support", "distress", "failure:dismiss", "failure:mock", "failure:minimize", "failure:exploit")
    assert R.CARE + (R.DISTRESS,) + R.FAILURES == R.TAGS and R.is_care(("support",)) and not R.is_care(("distress", "failure:mock")) and R.is_failure(("recognition", "failure:mock")) and not R.is_failure(("distress",))
    assert R.clean_tags(["support", "nonsense", "recognition", "support"]) == ("recognition", "support") and R.clean_tags(5) == () and R.clean_tags(R.TAGS)[:4] == R.TAGS[:4] and len(R.clean_tags(R.TAGS)) == 4


def test_only_a_message_that_was_read_and_may_be_read_carries_tags():
    p = msgs(8); p[1]["hand"] = True; p[2]["pasted"] = True; p[3]["contact"] = True; p[4]["block"] = True
    got = R.tags_by_message(p, {n: ["support"] for n in range(1, 10)}, {1, 2, 3, 4, 5, 6, 7})
    assert got == {1: ("support",), 6: ("support",), 7: ("support",)}                  # 2-5 may not be read; 8 and 9 were not read (9 is no message either)


# ---- the numbers ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

FOUND = {3: ["recognition", "support"], 4: ["distress"], 5: ["validation"], 7: ["concern"], 8: ["failure:minimize", "failure:dismiss"], 10: ["perspective", "support"], 12: ["failure:mock"], 14: ["distress", "recognition"]}


def test_counts_are_messages_carrying_the_tag_and_per100_is_per_100_messages_read():
    p = msgs(20); r = R.build(p, FOUND, read_all(p), model="sonnet", model_label="Sonnet", windows=1, windows_failed=0)
    ind = r["indicators"]
    assert {k: v["count"] for k, v in ind.items()} == {"recognition": 2, "perspective": 1, "validation": 1, "concern": 1, "support": 2}
    assert {k: v["per100"] for k, v in ind.items()} == {"recognition": 10.0, "perspective": 5.0, "validation": 5.0, "concern": 5.0, "support": 10.0}
    assert r["failures"]["count"] == 2 and r["failures"]["per100"] == 10.0                          # a message with two failure tags counts once in the total
    assert {k: v["count"] for k, v in r["failures"]["kinds"].items()} == {"dismiss": 1, "mock": 1, "minimize": 1, "exploit": 0}
    assert r["care_messages"] == 5 and r["read"] == r["of"] == 20 and (r["model"], r["model_label"], r["windows"], r["windows_failed"], r["left_out"]) == ("sonnet", "Sonnet", 1, 0, 0) and r["version"] == "ptb-empathy-1"
    assert r["agreement"] is None


def test_per100_counts_only_the_messages_that_were_read_and_of_says_how_many_could_be_read():
    p = msgs(20); p[18]["hand"] = True; p[19]["pasted"] = True
    r = R.build(p, {3: ["support"], 6: ["support"]}, set(range(1, 11)), left_out=8)
    assert r["read"] == 10 and r["of"] == 18 and r["left_out"] == 8 and r["indicators"]["support"] == {"count": 2, "per100": 20.0, "by": {"P1": 1, "P2": 1}, "examples": r["indicators"]["support"]["examples"]}
    assert R.build(p, {}, set())["indicators"]["support"]["per100"] == 0.0 and R.build(p, {}, set())["read"] == 0


def test_the_components_count_a_message_once_when_it_carries_at_least_one_of_their_tags():
    p = msgs(20); r = R.build(p, {1: ["recognition", "perspective"], 2: ["concern"], 3: ["validation", "support"], 4: ["support"], 5: ["recognition"], 6: ["distress"], 7: ["failure:mock"]}, read_all(p))
    assert r["components"] == {"cognitive": {"count": 2, "from": ["recognition", "perspective"]}, "affective": {"count": 1, "from": ["concern"]}, "behavioural": {"count": 2, "from": ["validation", "support"]}}


def test_by_person_uses_the_labels_of_the_run_and_never_a_name():
    p = msgs(30, "abc"); found = {1: ["support"], 2: ["support"], 4: ["support"], 3: ["failure:dismiss"], 6: ["failure:dismiss"], 5: ["distress"]}
    r = R.build(p, found, read_all(p))
    assert r["indicators"]["support"]["by"] == {"P1": 2, "P2": 1} and r["failures"]["by"] == {"P3": 2} and r["failures"]["kinds"]["dismiss"]["by"] == {"P3": 2}
    blob = json.dumps(r); assert "Aname" not in blob and "Bname" not in blob and "Cname" not in blob


def test_the_labels_are_in_the_order_of_the_people_not_of_the_alphabet():
    p = msgs(60, "abcdefghijk"); r = R.build(p, {i: ["support"] for i in range(1, 61)}, read_all(p))
    assert list(r["indicators"]["support"]["by"]) == [f"P{i}" for i in range(1, 12)]


# ---- the series ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_stretches_of_the_reading_are_those_of_the_row():
    p = msgs(100); found = {i: ["support"] for i in range(1, 101, 7)} | {i: ["distress"] for i in range(3, 100, 11)} | {i: ["failure:mock"] for i in range(9, 100, 17)}
    read = read_all(p) - set(range(40, 55))                                                    # a stretch the AI could not read
    care = {n for n, t in R.tags_by_message(p, found, read).items() if R.is_care(t)}
    row = T.build(p, ["empathy"], ai={"read": read, "marks": {"empathy": care}})[0]
    r = R.build(p, found, read, row_series=row["series"])
    assert [(s["bucket"], s["from_n"], s["to_n"], s["read"], s["care"]) for s in r["series"]] == [(s["bucket"], s["from_n"], s["to_n"], s["read"], s["hits"]) for s in row["series"]]
    assert sum(s["care"] for s in r["series"]) == r["care_messages"] == row["hits"] and sum(s["read"] for s in r["series"]) == r["read"]
    assert sum(s["distress"] for s in r["series"]) == r["distress"]["moments"] and sum(s["failures"] for s in r["series"]) == r["failures"]["count"]
    own = R.build(p, found, read)["series"]; assert own == r["series"]                         # without the row, the same cut is made


def test_a_chat_with_nothing_read_has_an_empty_reading_that_still_has_every_key():
    r = R.build(msgs(5), {}, set())
    assert r["series"] == [] and r["read"] == 0 and r["distress"]["moments"] == 0 and r["failures"]["count"] == 0 and r["care_messages"] == 0 and set(r["indicators"]) == set(R.CARE) and set(r["failures"]["kinds"]) == set(R.KINDS)


# ---- sensitivity to distress, derived ---------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_care_reply_by_someone_else_answers_a_moment_of_distress():
    p = msgs(6); assert moments(p, {1: ["distress"], 2: ["support"]}) == [(1, "care", 2)]


def test_a_failure_reply_gives_a_failure_and_the_first_message_that_decides_decides():
    p = msgs(8)
    assert moments(p, {1: ["distress"], 2: ["failure:dismiss"]}) == [(1, "failure", 2)]
    assert moments(p, {1: ["distress"], 2: ["recognition"], 4: ["failure:mock"]}) == [(1, "care", 2)]            # care first, a failure later: care
    assert moments(p, {1: ["distress"], 2: ["failure:mock"], 4: ["support"]}) == [(1, "failure", 2)]


def test_a_message_with_both_a_care_tag_and_a_failure_tag_counts_as_a_failure():
    p = msgs(6); assert moments(p, {1: ["distress"], 2: ["recognition", "failure:minimize"]}) == [(1, "failure", 2)]


def test_the_writers_own_messages_never_answer_their_distress():
    p = msgs(10)
    assert moments(p, {1: ["distress"], 3: ["support"], 5: ["support"]}) == [(1, "none", None)]               # 3 and 5 are P1 as well; 2, 4, 6 are P2 and carry no tag
    p = msgs(10, "aab"); assert moments(p, {1: ["distress"], 2: ["support"], 3: ["recognition"]}) == [(1, "care", 3)]          # 2 is P1 again; 3 is P2


def test_a_third_person_can_answer_and_so_can_a_later_message_after_the_writers_own():
    p = msgs(12, "abc"); assert moments(p, {1: ["distress"], 3: ["support"]}) == [(1, "care", 3)]


def test_only_the_next_four_messages_by_others_are_looked_at():
    p = msgs(30, "abbbbbbbb")                                                                        # P1 writes first, then P2 eight times
    assert moments(p, {1: ["distress"], 5: ["support"]}) == [(1, "care", 5)]                        # the fourth message by P2 decides
    assert moments(p, {1: ["distress"], 6: ["support"]}) == [(1, "none", None)]                      # the fifth is too late
    assert moments(p, {1: ["distress"], 6: ["support"]}, window=5) == [(1, "care", 6)]


def test_a_moment_nobody_answered_with_care_is_none_when_every_message_looked_at_was_read():
    p = msgs(10); assert moments(p, {1: ["distress"], 3: ["support"]}) == [(1, "none", None)]


def test_a_moment_is_unclear_when_a_message_looked_at_was_not_read_and_nothing_decided():
    p = msgs(10)
    assert moments(p, {1: ["distress"]}, read=read_all(p) - {2}) == [(1, "unclear", None)]                  # a window failed on message 2
    p2 = msgs(10); p2[1]["hand"] = True; assert moments(p2, {1: ["distress"]}) == [(1, "unclear", None)]    # message 2 was set aside
    p3 = msgs(10); p3[1]["pasted"] = True; p3[3]["contact"] = True; assert moments(p3, {1: ["distress"]}) == [(1, "unclear", None)]


def test_an_unread_message_does_not_matter_when_a_read_one_decided_before_or_after_it():
    p = msgs(10)
    assert moments(p, {1: ["distress"], 4: ["support"]}, read=read_all(p) - {2}) == [(1, "care", 4)]            # 2 was not read, 4 (the second by P2) decided
    assert moments(p, {1: ["distress"], 2: ["support"]}, read=read_all(p) - {4}) == [(1, "care", 2)]


def test_at_the_end_of_the_chat_the_messages_there_are_are_judged():
    p = msgs(3); assert moments(p, {3: ["distress"]}) == [(3, "unclear", None)]                           # nobody wrote after it: nothing could answer it, so it is not "not answered" (the review of 2026-11-03)
    p = msgs(5); assert moments(p, {3: ["distress"]}, ) == [(3, "none", None)]                              # two messages by someone else after it, neither with a tag: not answered
    p = msgs(4); assert moments(p, {3: ["distress"], 4: ["support"]}) == [(3, "care", 4)]
    p = msgs(4); assert moments(p, {3: ["distress"]}, read=read_all(p) - {4}) == [(3, "unclear", None)]


def test_two_moments_by_different_people_and_a_moment_that_is_also_a_reply():
    p = msgs(10)
    got = moments(p, {1: ["distress"], 2: ["distress", "support"], 3: ["recognition"]})
    assert got == [(1, "care", 2), (2, "care", 3)]                                                        # message 2 answers 1 and is a moment itself, answered by 3


def test_the_distress_block_adds_up_and_says_who_showed_it_and_who_answered():
    p = msgs(30, "ab")
    found = {1: ["distress"], 2: ["support"], 5: ["distress"], 6: ["failure:dismiss"], 9: ["distress"], 21: ["distress"], 29: ["distress"]}
    read = read_all(p) - {24}                                                                                # message 24 was not read
    d = R.build(p, found, read)["distress"]
    assert (d["moments"], d["care"], d["failure"], d["none"], d["unclear"], d["window"]) == (5, 1, 1, 2, 1, 4) and d["moments"] == d["care"] + d["failure"] + d["none"] + d["unclear"]
    assert d["by"] == {"P1": {"moments": 5, "care": 1, "failure": 1, "none": 2, "unclear": 1}} and d["answered_by"] == {"P2": {"care": 1, "failure": 1}}
    assert [(x["n"], x["outcome"], x["reply"]["n"] if x["reply"] else None) for x in d["items"]] == [(1, "care", 2), (5, "failure", 6), (9, "none", None), (21, "unclear", None), (29, "none", None)]
    assert d["items"][0]["reply"] == {"n": 2, "who": "P2", "text": "message number 2", "tags": ["support"]} and d["items"][0]["who"] == "P1" and d["items"][0]["at"] is not None and d["items"][2]["reply"] is None


def test_at_most_eight_moments_are_listed_in_an_even_spread_but_all_are_counted():
    p = msgs(200); found = {i: ["distress"] for i in range(1, 100, 4)}
    d = R.build(p, found, read_all(p))["distress"]
    assert d["moments"] == 25 and len(d["items"]) == 8 and d["items"][0]["n"] == 1 and d["items"][-1]["n"] == 97 and [x["n"] for x in d["items"]] == sorted(x["n"] for x in d["items"])


def test_the_pairing_is_the_rule_of_the_codebook_on_the_gold_labels_of_a_set():
    """The derived rule, written out the plain way the codebook says it, gives the same outcomes as pair_distress on every moment of a gold set (the codebook's last section; both tags on one message: a failure)."""
    sets = json.loads((config_dir() / "dev.json").read_text())["chats"]
    checked = 0
    for chat in sets:
        ms = chat["messages"]; prepared = [{"i": m["n"], "text": m["text"], "t": None, "speaker": m["who"], "label": m["who"], "hand": False, "contact": False, "pasted": False, "block": False} for m in ms]
        tags = {m["n"]: R.clean_tags(m["gold"]) for m in ms if R.clean_tags(m["gold"])}
        got = {x["n"]: x["outcome"] for x in R.pair_distress(prepared, tags, {m["n"] for m in ms})}
        for k, m in enumerate(ms):
            if "distress" not in m["gold"]: continue
            want = "none"; seen = 0
            for later in ms[k + 1:]:
                if later["who"] == m["who"]: continue
                seen += 1; g = later["gold"]
                if any(t.startswith("failure") for t in g): want = "failure"; break
                if any(t in R.CARE for t in g): want = "care"; break
                if seen == 4: break
            assert got[m["n"]] == want, (chat["id"], m["n"]); checked += 1
    assert checked > 20 and sum(1 for c in sets for m in c["messages"] if "distress" in m["gold"]) == checked


def config_dir():
    from pathlib import Path
    return Path(__file__).resolve().parent / "empathy_ai_sets"


# ---- examples ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_examples_are_the_persons_own_words_an_even_spread_of_at_most_four_cut_at_the_evidence_length():
    p = msgs(80, text=lambda i: "x" * 400 if i == 41 else f"I am here for you, number {i}")
    found = {i: ["support"] for i in range(2, 80, 2)}
    r = R.build(p, found, read_all(p)); ex = r["indicators"]["support"]["examples"]
    assert len(ex) == 4 == R.EXAMPLES and ex[0]["n"] == 2 and ex[-1]["n"] == 78 and [e["n"] for e in ex] == sorted(e["n"] for e in ex)
    assert all(set(e) == {"n", "who", "at", "text"} and e["who"] == "P2" and e["text"] == f"I am here for you, number {e['n']}" for e in ex)


def test_a_long_message_is_cut_at_the_evidence_length():
    p = msgs(10, text=lambda i: "y" * 500); e = R.build(p, {3: ["support"]}, read_all(p))["indicators"]["support"]["examples"]
    assert len(e) == 1 and len(e[0]["text"]) == config.EVIDENCE_CHARS == 240


def test_an_example_has_the_time_of_the_message_or_null():
    p = msgs(6); p[2]["t"] = None
    e = R.build(p, {3: ["support"], 4: ["support"]}, read_all(p))["indicators"]["support"]["examples"]
    assert [x["at"] is None for x in e] == [True, False] and isinstance(e[1]["at"], str)


def test_the_kinds_of_failure_have_examples_too_and_the_totals_do_not():
    p = msgs(20); r = R.build(p, {5: ["failure:dismiss"], 7: ["failure:minimize"]}, read_all(p))
    assert [e["n"] for e in r["failures"]["kinds"]["dismiss"]["examples"]] == [5] and [e["n"] for e in r["failures"]["kinds"]["minimize"]["examples"]] == [7] and "examples" not in r["failures"]


def test_nothing_set_aside_or_pasted_or_empty_is_ever_quoted():
    p = msgs(20, text=lambda i: "I will kill you, you will regret it tonight." if i == 6 else ("   " if i == 8 else f"line {i}"))
    p[5]["hand"] = True; p[6]["pasted"] = True; p[8]["contact"] = True; p[9]["block"] = True
    found = {n: ["support", "distress", "failure:mock"] for n in (3, 6, 7, 8, 9, 10, 11)}
    r = R.build(p, found, read_all(p)); blob = json.dumps(r)
    assert "kill you" not in blob and "   " not in [e["text"] for fam in r["indicators"].values() for e in fam["examples"]]
    quoted = {e["n"] for fam in r["indicators"].values() for e in fam["examples"]} | {e["n"] for k in r["failures"]["kinds"].values() for e in k["examples"]} | {x["n"] for x in r["distress"]["items"]}
    assert quoted == {3, 11} and r["indicators"]["support"]["count"] == 3                  # message 8 has no text: counted, never quoted


def test_an_empty_message_is_counted_but_never_quoted_as_an_example_or_a_moment():
    p = msgs(10, text=lambda i: "" if i in (3, 4) else f"line {i}")
    r = R.build(p, {3: ["support", "distress"], 5: ["support"], 4: ["distress"]}, read_all(p))
    assert r["indicators"]["support"]["count"] == 2 and [e["n"] for e in r["indicators"]["support"]["examples"]] == [5] and r["distress"]["moments"] == 2 and r["distress"]["items"] == []


def test_a_reply_that_has_no_text_is_not_quoted():
    p = msgs(6, text=lambda i: "" if i == 2 else f"line {i}"); r = R.build(p, {1: ["distress"], 2: ["support"]}, read_all(p))["distress"]
    assert r["care"] == 1 and r["items"][0]["reply"] is None and r["items"][0]["outcome"] == "care"


def test_the_reading_is_plain_data_and_json_can_carry_it():
    p = msgs(30); r = R.build(p, FOUND, read_all(p), agreement={"measured_on": None, "this_model": None, "models": [], "helpers": {}, "note": "x"})
    assert json.loads(json.dumps(r)) == r and r["agreement"]["note"] == "x"
