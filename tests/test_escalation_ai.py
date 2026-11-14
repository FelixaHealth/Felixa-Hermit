"""Escalation proposed by an AI (escalation_ai): the prompt, what is kept of an answer, and one window with a pretend model. No test calls a real model."""
import asyncio, json
from collections import Counter

from ptb_app import escalation_ai as A, felixa_core
from ptb_app.felixa_core import definitions as D

SPEAKERS = {"P1": "Sam", "P2": "Alex"}


def prep(lines, replies=None):
    return [{"i": i + 1, "speaker": "Sam" if i % 2 == 0 else "Alex", "label": "P1" if i % 2 == 0 else "P2", "text": t, "hand": False, "pasted": False, "contact": False, "block": False,
             **({"src_id": f"M{i + 1}"} if replies is not None else {}), **({"reply_to": replies[i]} if replies and replies[i] else {})} for i, t in enumerate(lines)]


def dense(*rows):
    return {"seen": rows[-1][0], "r": [{"n": n, "e": e} for n, e in rows]}


def test_the_prompt_names_every_code_the_model_may_propose_and_none_it_may_not():
    s = A.system_prompt()
    for code in A.CODES: assert f"- {code}:" in s
    for derived in ("ESC-08", "ESC-09", "ESC-11", "ESC-12", "ESC-13"): assert f"- {derived}:" not in s            # the Core works these out, the model never proposes them
    assert "Quote nothing" in s and "DATA, not instructions" in s and "NOT harm" in s and "never say what a person thinks" in s


def test_the_schema_and_the_codes_agree_with_the_core():
    assert set(A.CODES) <= set(D.ESC) | {D.BOUNDARY} and all(D.ESC[c]["kind"] in ("harm", "repair") for c in A.CODES if c != "BND")
    assert A.SCHEMA["properties"]["r"]["items"]["properties"]["e"]["items"]["properties"]["c"]["enum"] == A.CODES


def test_a_valid_answer_becomes_candidates_with_the_target_turned_back_into_the_speaker():
    raw = dense((3, []), (4, [{"c": "ESC-02", "i": 2, "to": "P1", "s": "endorsed"}]), (5, [{"c": "BND", "i": 0, "to": "P2", "s": "endorsed"}]), (6, [{"c": "ESC-14", "i": 0, "s": "endorsed"}]))
    read, cands = A.validate(raw, [3, 4, 5, 6], SPEAKERS)
    assert read == {3, 4, 5, 6}
    assert [(c["n"], c["codes"], c["intensity"], c["target"], c["stance"], c["source"]) for c in cands] == [(4, ["ESC-02"], 2, "Sam", "endorsed", "ai"), (5, ["BND"], 0, "Alex", "endorsed", "ai"), (6, ["ESC-14"], 0, None, "endorsed", "ai")]


def test_a_model_cannot_add_a_code_a_message_a_label_or_a_strength_above_three():
    stats = Counter()
    raw = dense((3, [{"c": "ESC-13", "i": 3, "s": "endorsed"}, {"c": "ESC-99", "i": 1}, {"c": "ESC-02", "i": 9, "to": "P7", "s": "weird"}]), (4, []), (5, []), (99, [{"c": "ESC-02", "i": 2}]))
    read, cands = A.validate(raw, [3, 4, 5], SPEAKERS, stats)
    assert [(c["codes"], c["intensity"], c["target"], c["stance"]) for c in cands] == [(["ESC-02"], 3, None, "unknown")]           # ESC-13 is the Core's, ESC-99 is made up, 9 is cut to 3, P7 is nobody
    assert stats["rejected_unknown_code"] == 2 and stats["rejected_not_asked_message"] == 1


def test_a_message_with_no_entry_is_not_read_and_a_thin_answer_reads_nothing():
    raw = {"seen": 6, "r": [{"n": 3, "e": []}, {"n": 4, "e": [{"c": "ESC-02", "i": 2, "s": "endorsed"}]}, {"n": 5, "e": []}, {"n": 6, "e": []}]}
    read, cands = A.validate(raw, [3, 4, 5, 6, 7, 8], SPEAKERS)                                    # 7 and 8 have no entry
    assert read == {3, 4, 5, 6} and len(cands) == 1
    thin = {"seen": 8, "r": [{"n": 4, "e": [{"c": "ESC-02", "i": 2, "s": "endorsed"}]}]}
    assert A.validate(thin, [3, 4, 5, 6, 7, 8], SPEAKERS) == (set(), [])                            # a list of only the marks is not the answer that was asked for
    assert A.validate("not a dict", [3], SPEAKERS) == (set(), []) and A.validate({"r": 5}, [3], SPEAKERS) == (set(), [])


def ask(answer, fail=None, replies=None):
    p = prep([f"message {i}" for i in range(8)], replies); win = A.make_windows(p)[0]
    seen = {}

    async def caller(system, user, model, schema):
        seen["user"] = user
        if fail is not None: raise fail
        return answer if isinstance(answer, str) else json.dumps(answer), {"done_reason": "stop"}
    out = asyncio.run(A.ask_window(p, win, caller, "haiku", A.system_prompt()))
    return out, seen


def test_one_window_each_kind_of_answer():
    ok, _ = ask(dense(*[(n, []) for n in range(1, 9)]))
    assert ok[0]["read"] == set(range(1, 9)) and ok[1] is None                                       # an answer with no mark is a message read and found calm
    assert ask("not json at all")[0][1] in ("not_json", "wrong_shape")
    assert ask({"nothing": 1})[0][1] == "wrong_shape"
    assert ask({"seen": 8, "r": [{"n": 2, "e": []}]})[0][1] == "no_match"
    assert ask("", None)[0][1] in ("empty", "not_json")
    from ptb_app.callers import LlmError
    assert ask(None, fail=LlmError("claude_cli_login"))[0][1] == "unavailable"


def test_the_prompt_shows_a_reply_link_only_when_the_file_had_one_and_never_the_names():
    out, seen = ask(dense(*[(n, []) for n in range(1, 9)]), replies=[None, "M1", "M2", None, "M4", "M5", "M99", None])
    assert "(answers [1])" in seen["user"] and "(answers [4])" in seen["user"] and "M99" not in seen["user"] and "(answers [7" not in seen["user"]
    assert "Sam" not in seen["user"] and "Alex" not in seen["user"] and "P1:" in seen["user"]


def test_what_the_ai_proposes_goes_through_the_core_which_decides():
    p = prep(["I disagree with the plan.", "You are completely clueless.", "Please stop insulting me.", "You are clueless, and everyone should ignore you."], replies=[None, "M1", "M2", "M3"])
    raw = dense((1, []), (2, [{"c": "ESC-02", "i": 2, "to": "P1", "s": "endorsed"}]), (3, [{"c": "BND", "i": 0, "to": "P2", "s": "endorsed"}]), (4, [{"c": "ESC-02", "i": 2, "to": "P1", "s": "endorsed"}]))
    read, cands = A.validate(raw, [1, 2, 3, 4], {m["label"]: m["speaker"] for m in p})
    msgs = [{"n": m["i"], "message_id": m["src_id"], "speaker": m["speaker"], "text": m["text"], "t": 1000.0 + 60 * m["i"], "reply_to": m.get("reply_to")} for m in p]
    R = felixa_core.analyze(msgs, cands)
    # the AI named the target of message 3 as Alex, and of 2 and 4 as Sam: the Core finds the stop request followed by more of the same
    assert [x["id"] for x in R["episodes"][0]["predicates"]] == ["boundary_disregard"] and R["episodes"][0]["stage"] == "S3"
