"""Evaluate against my reviews: the word rules and (gated, mocked here) an AI on the held-back examples. No real model, no network."""
import json, re, threading, time

import pytest
from test_review_export import rid, row

from ptb_app import callers, config, review_eval as RE, review_export as RX, review_vocab as V

GUILT = [{"who": "P1", "text": "If you really cared about this team you would do it. Wow, thanks for nothing."}, {"who": "P1", "text": "I covered for you last quarter so you owe me. If you cared you would send them tonight."}]
LUNCH = [{"who": "P1", "text": "Lunch on Friday? I booked the usual place."}, {"who": "P2", "text": "Sounds great, see you there."}]
CTX = [{"who": "P2", "text": "I said I can't. I can review it on Wednesday if that helps."}]


def held(i, verdict, quotes, item_type="flag", key="F01", context=None, **kw):
    r = row(i, verdict, held=True, item_type=item_type, item_key=key, quotes=quotes, context=CTX if context is None else context, **kw); r["run_hash"] = rid(True, i); return r


def pairs_of(rows):
    return RX.split(rows)["eval"]


class FakeAI:
    """A pretend model for the second look: answers each example from a function of the user text."""
    def __init__(self, answer):
        self.answer = answer; self.calls = []; self.lock = threading.Lock()

    async def __call__(self, system, user, model, schema):
        with self.lock: self.calls.append((system, user, model, schema))
        a = self.answer(user) if callable(self.answer) else self.answer
        return (a if isinstance(a, str) else json.dumps(a)), {"done_reason": "stop"}


def use(monkeypatch, fake):
    monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: fake if key != "rules" else None)


def wait(rid_, timeout=20):
    t = time.time()
    while time.time() - t < timeout:
        v = RE.get(rid_)
        if v["state"] != "running": return v
        time.sleep(0.02)
    raise AssertionError("the test did not finish")


# ---- the scoring ----------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("label,said,pts", [("right", "shown", 1), ("right", "partly", 0.5), ("right", "not_shown", 0), ("partly", "partly", 1), ("partly", "shown", 0.5), ("partly", "not_shown", 0.5),
                                            ("wrong", "not_shown", 1), ("wrong", "partly", 0.5), ("wrong", "shown", 0)])
def test_the_same_answer_scores_one_a_step_apart_a_half_and_opposite_answers_zero(label, said, pts):
    assert RE.points(label, said) == pts


def test_numbers_of_a_second_look():
    sc = [(row(1, "right"), "shown"), (row(2, "right"), "not_shown"), (row(3, "wrong"), "not_shown"), (row(4, "wrong"), "shown"), (row(5, "partly"), "partly"), (row(6, "partly"), "shown")]
    s = RE.summarise("second_look", {"key": "ollama", "model": "m"}, sc, {}, 6)
    assert s["examples"] == 6 and s["agreement"] == {"rate": 0.583, "points": 3.5, "scored": 6, "then_rate": 0.5, "caution": "only 6 examples: too few to trust"}
    assert s["by_label"]["right"] == {"n": 2, "said": {"not_shown": 1, "partly": 0, "shown": 1}, "points": 1.0, "rate": 0.5} and s["by_label"]["wrong"]["rate"] == 0.5 and s["by_label"]["partly"]["rate"] == 0.75
    assert s["engine"] == {"key": "ollama", "model": "m"} and s["state"] == "done" and s["method"] == "second_look" and s["heldout"] == 6 and s["capped"] is False and s["statement"].startswith("Not proven. Small data.")
    assert s["text"] == "You and the AI agree on 58 percent of 6 held-back examples. When you reviewed, you and the engine agreed on 50 percent of the same ones. (only 6 examples: too few to trust)"
    assert [b["key"] for b in s["by_item"]] == ["F01"] and s["by_item"][0]["n"] == 6 and s["by_item"][0]["name"] == "Guilt appeal attached to a request"


def test_a_yes_or_no_engine_leaves_partly_right_out_of_its_rate():
    sc = [(row(1, "right"), "shown"), (row(2, "wrong"), "not_shown"), (row(3, "wrong"), "shown"), (row(4, "partly"), "shown"), (row(5, "partly"), "not_shown")]
    s = RE.summarise("rules", {"key": "rules", "model": None}, sc, {"needs_an_ai": 2}, 7)
    assert s["examples"] == 3 and s["agreement"]["rate"] == 0.667 and s["agreement"]["then_rate"] == 0.333 and s["skipped"] == {"needs_an_ai": 2} and s["heldout"] == 7
    assert s["by_label"]["partly"] == {"n": 2, "said": {"not_shown": 1, "partly": 0, "shown": 1}, "points": None, "rate": None}


def test_nothing_to_score_is_said_plainly():
    s = RE.summarise("rules", {"key": "rules"}, [], {"needs_an_ai": 3}, 3)
    assert s["agreement"]["rate"] is None and s["agreement"]["caution"] == "no examples" and s["text"] == "The word rules could not be tested on any held-back example." and s["by_item"] == []
    assert RE.caution(1) == "only 1 example: too few to trust" and RE.caution(9) == "only 9 examples: too few to trust" and RE.caution(10) is None


# ---- the word rules ------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_rules_read_the_masked_quotes_and_say_if_they_find_the_item_again():
    assert RE.rules_found(held(1, "right", GUILT)) is True and RE.rules_found(held(2, "wrong", LUNCH)) is False
    assert RE.rules_found(held(3, "right", GUILT, key="K08")) is False and RE.rules_found(held(4, "right", GUILT, key="not-in-library")) is False
    assert RE.rules_found(held(5, "right", [], context=[])) is None                                                       # nothing to read


def test_a_pattern_is_found_again_from_its_quotes():
    q = [{"who": "P1", "text": "Priya, could you handle the data section?"}, {"who": "P2", "text": "I can't, sorry."}, {"who": "P1", "text": "After all I've done for you, you owe me this."}, {"who": "P2", "text": "I said I can't."},
         {"who": "P1", "text": "I covered for you last quarter so you owe me."}]
    assert RE.rules_found(held(1, "right", q, item_type="pattern", key="guilt_cycle", context=[])) is True and RE.rules_found(held(2, "right", LUNCH, item_type="pattern", key="guilt_cycle", context=[])) is False


def test_a_hint_needs_an_ai_so_the_rules_leave_it_out():
    assert RE.rules_found(held(1, "right", GUILT, item_type="hint", key="pressure")) is None
    r = RE.evaluate_rules(pairs_of([held(1, "right", GUILT), held(2, "right", GUILT, item_type="hint", key="pressure")]))
    assert r["examples"] == 1 and r["skipped"] == {"needs_an_ai": 1} and r["heldout"] == 2


def test_the_rules_are_scored_on_the_held_back_examples():
    rows = [held(1, "right", GUILT), held(2, "right", LUNCH), held(3, "wrong", LUNCH), held(4, "wrong", GUILT), held(5, "partly", GUILT)]
    r = RE.evaluate_rules(pairs_of(rows))
    assert r["method"] == "rules" and r["engine"] == {"key": "rules", "model": None} and r["examples"] == 4 and r["agreement"]["rate"] == 0.5 and r["agreement"]["then_rate"] == 0.5 and r["heldout"] == 5
    assert r["by_label"]["right"]["said"] == {"not_shown": 1, "partly": 0, "shown": 1} and r["by_label"]["wrong"]["said"] == {"not_shown": 1, "partly": 0, "shown": 1} and r["by_label"]["partly"]["said"]["shown"] == 1


def test_a_failure_of_the_rules_is_skipped_not_scored(monkeypatch):
    from ptb_app import pipeline
    monkeypatch.setattr(pipeline, "run", lambda *a, **k: 1 / 0)
    r = RE.evaluate_rules(pairs_of([held(1, "right", GUILT)])); assert r["examples"] == 0 and r["skipped"] == {"could_not_run": 1}


def test_the_rules_never_see_more_than_the_masked_quotes():
    seen = []
    from ptb_app import pipeline
    real = pipeline.run
    def spy(msgs, req, *a, **k): seen.append((list(msgs), req)); return real(msgs, req, *a, **k)
    import pytest as _p
    with _p.MonkeyPatch.context() as mp:
        mp.setattr(pipeline, "run", spy); RE.rules_found(held(1, "right", GUILT + [{"who": "P1", "text": "You had better watch your back, Priya."}], context=CTX + [{"who": "P3", "text": RX.RI.WITHHELD}]))
    msgs, req = seen[0]
    assert [m["who"] for m in msgs] == ["P2", "P1", "P1"] and all(m["t"] is None for m in msgs) and req["engine"]["key"] == "rules" and "watch your back" not in json.dumps(msgs) and "[message withheld]" not in json.dumps(msgs)


# ---- the AI second look (mocked) -----------------------------------------------------------------------------------------------------------------------------------------------

def test_an_ai_is_asked_the_task_the_files_teach_and_scored(monkeypatch):
    rows = [held(1, "right", GUILT), held(2, "wrong", LUNCH), held(3, "partly", GUILT, reasons=["too_strong"])]
    fake = FakeAI(lambda u: {"decision": "shown", "level": 3, "strength": "same", "reasons": ["quote_shows_it"]} if "Quote" not in u and "cared" in u else {"decision": "not_shown", "level": 0, "strength": "same", "reasons": []}); use(monkeypatch, fake)
    v = RE.start(rows, {"key": "ollama", "model": "qwen2.5:7b"}); assert v["state"] == "running" and v["ai"]["state"] == "running" and v["ai"]["progress"] == {"done": 0, "total": 3} and v["rules"]["examples"] == 2 and v["rules"]["heldout"] == 3
    v = wait(v["id"]); ai = v["ai"]
    assert v["state"] == "done" and ai["state"] == "done" and ai["error"] is None and ai["progress"] == {"done": 3, "total": 3} and ai["engine"] == {"key": "ollama", "model": "qwen2.5:7b"}
    assert len(fake.calls) == 3 and all(c[0] == RX.SYSTEM_PROMPT and c[2] == "qwen2.5:7b" and c[3] == RX.ANSWER_SCHEMA for c in fake.calls)                       # the same system part as the teaching files
    ex = {e["meta"]["id"]: e for _, e in pairs_of(rows)}
    assert sorted(c[1] for c in fake.calls) == sorted(e["messages"][1]["content"] for e in ex.values())                                                     # and the same user part
    r = ai["result"]; assert r["method"] == "second_look" and r["examples"] == 3 and r["agreement"]["points"] == 2.5 and r["by_label"]["right"]["said"]["shown"] == 1 and r["capped"] is False
    assert json.dumps(v).count("cared") == 0 and "quote" not in json.dumps(ai["result"]["by_item"]).lower()                                                   # numbers and names of behaviours, never a quote


def test_an_answer_that_cannot_be_used_is_counted_not_scored(monkeypatch):
    seq = iter(['{"decision": "maybe"}', "not json at all", '{"decision": "shown"}', '["shown"]'])
    use(monkeypatch, FakeAI(lambda u: next(seq)))
    v = wait(RE.start([held(i, "right", GUILT) for i in range(1, 5)], {"key": "ollama", "model": "m"})["id"])
    r = v["ai"]["result"]; assert r["examples"] == 1 and r["skipped"] == {"no_usable_answer": 3} and r["agreement"]["points"] == 1.0


def test_at_most_forty_examples_are_asked(monkeypatch):
    fake = FakeAI({"decision": "shown", "level": 3, "strength": "same", "reasons": []}); use(monkeypatch, fake)
    rows = [held(i, "right", GUILT) for i in range(1, 56)]
    v = wait(RE.start(rows, {"key": "ollama", "model": "m"})["id"])
    assert len(fake.calls) == RE.AI_MAX == 40 and v["ai"]["result"]["capped"] is True and v["ai"]["result"]["heldout"] == 55 and v["ai"]["progress"]["total"] == 40 and v["rules"]["examples"] == 55


def test_the_forty_are_spread_over_all_the_held_back_examples_not_only_the_oldest(monkeypatch):
    assert RE.spread(list(range(100)), 40)[:3] == [0, 2, 5] and RE.spread(list(range(100)), 40)[-1] == 97 and RE.spread([1, 2, 3], 40) == [1, 2, 3] and len(RE.spread(list(range(7)), 3)) == 3
    fake = FakeAI({"decision": "shown", "level": 3, "strength": "same", "reasons": []}); use(monkeypatch, fake)
    rows = [held(i, "right", [{"who": "P1", "text": f"If you cared you would do number {i}. Thanks for nothing."}], ref=f"r{i}") for i in range(1, 101)]
    wait(RE.start(rows, {"key": "ollama", "model": "m"})["id"])
    seen = sorted(int(re.search(r"number (\d+)\.", c[1]).group(1)) for c in fake.calls)
    assert seen == [1 + (i * 100) // 40 for i in range(40)] and seen[0] == 1 and seen[-1] > 90                              # the whole length of the list, not the first 40


def test_the_rules_read_at_most_500_and_say_so(monkeypatch):
    monkeypatch.setattr(RE, "RULES_MAX", 5)
    r = RE.start([held(i, "right", GUILT, ref=f"r{i}") for i in range(1, 12)])["rules"]
    assert r["examples"] == 5 and r["heldout"] == 11 and r["capped"] is True and RE.RULES_MAX == 5


def test_an_ai_that_cannot_be_used_ends_the_test_with_a_plain_error(monkeypatch):
    class Down:
        async def __call__(self, system, user, model, schema): raise callers.LlmError("ollama_model_missing")
    use(monkeypatch, Down())
    v = wait(RE.start([held(i, "right", GUILT) for i in range(1, 4)], {"key": "ollama", "model": "m"})["id"])
    assert v["ai"]["state"] == "error" and v["ai"]["result"] is None and v["ai"]["error"]["code"] == "ollama_model_missing" and "model" in v["ai"]["error"]["message"].lower() and v["rules"]["examples"] == 3


def test_a_crash_in_the_test_is_a_plain_error_without_details(monkeypatch):
    monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: 1 / 0)
    v = wait(RE.start([held(1, "right", GUILT)], {"key": "claude_cli", "model": "haiku"})["id"])
    assert v["ai"]["error"] == {"code": "internal", "message": "The test could not be finished. Nothing was saved."}


def test_the_rules_only_test_is_done_at_once_and_holds_no_ai_part():
    v = RE.start([held(1, "right", GUILT), held(2, "wrong", LUNCH)])
    assert v["state"] == "done" and v["ai"] is None and v["rules"]["examples"] == 2 and v["heldout"] == {"examples": 2, "runs": 2} and RE.get(v["id"]) == v
    assert RE.start([held(1, "right", GUILT)], {"key": "rules"})["ai"] is None                                                                  # "rules" is not an AI


def test_nothing_held_back_is_nothing_to_test():
    with pytest.raises(RE.NoHeldOut): RE.start([row(i, held=False) for i in range(40)])
    with pytest.raises(RE.NoHeldOut): RE.start([])


def test_a_test_is_remembered_for_an_hour_and_not_more_than_a_few():
    ids = [RE.start([held(1, "right", GUILT)])["id"] for _ in range(RE.MAX_RUNS + 3)]
    assert RE.get(ids[0]) is None and RE.get(ids[-1]) is not None and RE.get("nope") is None
    RE.clear(); assert RE.get(ids[-1]) is None


# ---- which engine may be asked -------------------------------------------------------------------------------------------------------------------------------------------------

def test_an_engine_is_checked_the_same_way_as_for_an_analysis(monkeypatch):
    from ptb_app import secrets_mem
    monkeypatch.setattr(callers, "ollama_models", lambda: None); monkeypatch.setattr(config, "claude_cli_path", lambda: None); secrets_mem.clear_key()
    assert RE.resolve("ollama", None)[1][0] == "ollama_unavailable" and RE.resolve("claude_cli", None)[1][0] == "claude_cli_unavailable" and RE.resolve("anthropic", None)[1][0] == "no_key" and RE.resolve("rules", None)[1][0] == "invalid_request"
    monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "llama3:8b", "label": "x"}, {"id": "qwen2.5:7b", "label": "y"}])
    assert RE.resolve("ollama", None) == ({"key": "ollama", "model": "qwen2.5:7b"}, None) and RE.resolve("ollama", "llama3:8b")[0]["model"] == "llama3:8b" and RE.resolve("ollama", "other")[1][0] == "model_not_found"
    monkeypatch.setattr(config, "claude_cli_path", lambda: "/x/claude")
    assert RE.resolve("claude_cli", None) == ({"key": "claude_cli", "model": "haiku"}, None) and RE.resolve("claude_cli", "sonnet")[0]["model"] == "sonnet" and RE.resolve("claude_cli", "gpt")[1][0] == "model_not_found"
    secrets_mem.set_key("sk-ant-test-0123456789"); assert RE.resolve("anthropic", None)[0] == {"key": "anthropic", "model": config.ANTHROPIC_DEFAULT_MODEL}; secrets_mem.clear_key()
