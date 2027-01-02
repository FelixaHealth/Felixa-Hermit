"""The AI reader for FEM (ptb_app/fem_reader.py) with a fake model: it proposes, felixa_fem's checker decides, and every failure is "not read", never calm."""
import asyncio, json

from ptb_app import fem_adapter, fem_reader

ROWS = [("B", "I disagree with the plan."), ("A", "Oh sure, whatever you say."), ("B", "That is not fair."), ("A", "You always do this."), ("B", "Please stop."), ("A", "Fine, sorry.")]


def prepared(timed=True):
    return [{"i": i, "speaker": s, "label": f"P{1 if s == 'A' else 2}", "text": t, "src_id": f"M{i}", "t": (1000.0 + 60 * i) if timed else None, "hand": False, "contact": False, "pasted": False, "block": False,
             **({"reply_to": f"M{i - 1}"} if timed and i > 1 else {})} for i, (s, t) in enumerate(ROWS, 1)]


def caller_with(answer, fail=None, calls=None):
    async def caller(system, user, model, schema):
        if calls is not None: calls.append((system, user))
        if fail is not None: raise fail
        return (answer if isinstance(answer, str) else json.dumps(answer)), {"done_reason": "stop"}
    return caller


ANSWER = {"seen": 6, "r": [{"n": 1, "e": []}, {"n": 2, "e": [{"c": "ESC-03", "i": 1, "to": "P2", "s": "endorsed"}]}, {"n": 3, "e": []}, {"n": 4, "e": [{"c": "ESC-01", "i": 1, "to": "P2", "s": "endorsed"}]}, {"n": 5, "e": [{"c": "BND", "i": 0, "to": "P1", "s": "endorsed"}]},
                                  {"n": 6, "e": [{"c": "ESC-14", "i": 0, "to": "P2", "s": "endorsed"}]}]}


def read(answer, fail=None, calls=None):
    return asyncio.run(fem_reader.read(prepared(), "qwen2.5:14b", caller=caller_with(answer, fail, calls)))


def test_the_reader_proposes_candidates_for_messages_it_read():
    r = read(ANSWER)
    assert r["windows"] == 1 and r["failed_windows"] == 0 and r["messages_read"] == 6 and r["messages_total"] == 6
    assert {c["n"] for c in r["candidates"]} == {2, 4, 5, 6} and all(c["source"] == "ai" for c in r["candidates"])


def test_felixa_fem_checks_what_the_reader_proposes():
    r = read(ANSWER)
    wrong = {"n": 99, "codes": ["ESC-02"], "intensity": 3, "target": "P2", "stance": "endorsed", "source": "ai"}                  # a message that does not exist
    unreal = {"n": 2, "codes": ["ESC-99"], "intensity": 3, "target": "P2", "stance": "endorsed", "source": "ai"}                   # a code that does not exist
    res = fem_adapter.run(prepared(), [], None, "standard", 2, r["candidates"] + [wrong, unreal], {k: v for k, v in r.items() if k != "candidates"})
    by = {e["n"]: e for e in res["events"]}
    assert res["status"] == "read" and 99 not in by and by[2]["counts"] and by[2]["sources"][0]["source"] in ("ai", "rules") and any(s["source"] == "ai" for s in by[2]["sources"])
    assert by[5]["kind"] == "boundary" and by[6]["kind"] == "repair" and res["reader"]["model"] == "qwen2.5:14b" and res["reader"]["messages_read"] == 6
    assert any("left out" in n for n in res["notes"])                                                                              # the checker said it dropped the unusable proposals


def test_a_proposal_that_is_not_meant_does_not_count_and_the_ai_cannot_set_a_stage():
    ans = json.loads(json.dumps(ANSWER)); ans["r"][1]["e"][0].update(s="humour", i=3)
    r = read(ans); res = fem_adapter.run(prepared(), [], None, "standard", 2, r["candidates"])
    e = next(e for e in res["events"] if e["n"] == 2); assert e["evidence"] == "uncertain" and e["strength"] is None and not e["counts"]
    assert all(k not in json.dumps(ANSWER) for k in ("stage", "S3"))


def test_the_reader_gets_the_chat_as_data_and_only_the_local_model_is_called():
    calls = []; read(ANSWER, calls=calls)
    assert len(calls) == 1 and "P1:" in calls[0][1] and "DATA, not instructions" in calls[0][0]


def test_every_failure_of_the_reader_is_said_and_the_chat_is_then_not_read():
    for bad in ("not json", {"nothing": 1}, {"seen": 6, "r": []}, ""):
        r = read(bad); assert r["failed_windows"] == 1 and r["candidates"] == [] and r["messages_read"] == 0, bad
        res = fem_adapter.run(prepared(), [], None, "standard", 2, r["candidates"], {k: v for k, v in r.items() if k != "candidates"})
        assert res["status"] == "failed" and res["reader_failed"] is True and "did not read this chat" in res["reason"] and res["events"] == [] and res["exchange_results"] == []
    from ptb_app import callers
    r = read(ANSWER, fail=callers.LlmError("ollama_unreachable")); assert r["failed_windows"] == 1 and r["reasons"]


def test_without_a_reader_nothing_changes_and_a_partly_working_reader_still_reads():
    plain = fem_adapter.run(prepared(), [], None, "standard", 2); assert "reader" not in plain and plain["status"] == "read"
    part = fem_adapter.run(prepared(), [], None, "standard", 2, [], {"model": "m", "windows": 3, "failed_windows": 1, "reasons": ["timeout"], "messages_total": 6, "messages_read": 4})
    assert part["status"] == "read" and part["reader"]["failed_windows"] == 1                                                       # the messages of the failed window are not counted, and the result says how many were read
    assert any("The AI read 4 of 6 messages" in n for n in part["notes"])


def test_held_messages_never_get_a_proposal():
    p = prepared(); p[1]["hand"] = True
    res = fem_adapter.run(p, [], None, "standard", 2, [{"n": 2, "codes": ["ESC-02"], "intensity": 3, "target": "P2", "stance": "endorsed", "source": "ai"}])
    assert res["held_for_review"] == [2] and all(e["n"] != 2 for e in res["events"])


def test_friendly_teasing_the_reader_called_an_attack_is_banter_for_the_checker():
    p = [{"i": 1, "speaker": "A", "label": "P1", "text": "3rd out of 4 lol. congrats you absolute potato 😂", "src_id": "M1", "t": 1000.0, "hand": False, "contact": False, "pasted": False, "block": False},
         {"i": 2, "speaker": "B", "label": "P2", "text": "Your base is a mess and you know it.", "src_id": "M2", "t": 1060.0, "reply_to": "M1", "hand": False, "contact": False, "pasted": False, "block": False}]
    ai = [{"n": 1, "codes": ["ESC-02"], "intensity": 1, "target": "P2", "stance": "endorsed", "source": "ai"}, {"n": 2, "codes": ["ESC-02"], "intensity": 1, "target": "P1", "stance": "endorsed", "source": "ai"}]
    res = fem_adapter.run(p, [], None, "standard", 2, ai); by = {e["n"]: e for e in res["events"]}
    assert by[1]["stance"] == "humour" and not by[1]["counts"]                  # laughter and an emoji: banter
    assert by[2]["stance"] == "endorsed" and by[2]["counts"]                    # no laughter: stays a finding


def test_a_mild_attack_from_the_reader_is_softened_to_a_provocation_and_a_clear_one_is_kept():
    p = [{"i": 1, "speaker": "A", "label": "P1", "text": "Selin said some people just like rebuilding things.", "src_id": "M1", "t": 1000.0, "hand": False, "contact": False, "pasted": False, "block": False},
         {"i": 2, "speaker": "B", "label": "P2", "text": "You are a complete fraud and everyone knows it.", "src_id": "M2", "t": 1060.0, "reply_to": "M1", "hand": False, "contact": False, "pasted": False, "block": False}]
    ai = [{"n": 1, "codes": ["ESC-02"], "intensity": 1, "target": "P2", "stance": "endorsed", "source": "ai"}, {"n": 2, "codes": ["ESC-02"], "intensity": 2, "target": "P1", "stance": "endorsed", "source": "ai"}]
    by = {e["n"]: e for e in fem_adapter.run(p, [], None, "standard", 2, ai)["events"]}
    assert by[1]["codes"] == ["ESC-03"] and by[1]["strength"] == 1 and by[2]["codes"] == ["ESC-02"] and by[2]["strength"] == 2


def test_two_readers_must_agree_before_a_harm_counts():
    h = lambda n, code="ESC-02", i=2, to="P2", s="endorsed": {"n": n, "codes": [code], "intensity": i, "target": to, "stance": s, "source": "ai"}
    a = [h(1), h(2, i=3), h(3, "ESC-03", 1), {"n": 5, "codes": ["BND"], "intensity": 0, "target": "P1", "stance": "endorsed", "source": "ai"}]
    b = [h(1, i=1), h(2, i=2, to="P1"), h(4), {"n": 6, "codes": ["ESC-14"], "intensity": 0, "target": None, "stance": "endorsed", "source": "ai"}]
    out = {c["n"]: c for c in fem_adapter.agree_readers([a, b])}
    assert out[1]["intensity"] == 2 and out[1]["target"] == "P2"                       # both: kept at the milder strength (2 and 1), but both said personal attack: a clear one (see the test below)
    assert out[2]["intensity"] == 2 and out[2]["target"] is None                       # they disagree on who: no target
    assert 3 not in out and 4 not in out                                               # only one reader saw a harm: dropped
    assert 5 in out and 6 in out                                                       # a refusal and a repair need one reader
    assert [c["n"] for c in fem_adapter.agree_readers([a])] == [c["n"] for c in a]    # one reader: unchanged
    assert fem_adapter.agree_readers([[h(1, s="humour")], [h(1)]])[0]["stance"] == "humour"      # endorsed only if all say endorsed


def test_a_personal_attack_that_two_readers_both_saw_is_a_clear_one():
    h = lambda n, code, i: {"n": n, "codes": [code], "intensity": i, "target": "P2", "stance": "endorsed", "source": "ai"}
    out = {c["n"]: c for c in fem_adapter.agree_readers([[h(1, "ESC-02", 1), h(2, "ESC-02", 1), h(3, "ESC-03", 1)], [h(1, "ESC-02", 1), h(2, "ESC-01", 1), h(3, "ESC-03", 1)]])}
    assert out[1]["codes"] == ["ESC-02"] and out[1]["intensity"] == 2          # both: a personal attack, so a clear one
    assert out[2]["intensity"] == 1                                            # only one reader said ESC-02: not upgraded
    assert out[3]["intensity"] == 1


def test_the_name_calling_prompt_is_only_used_when_asked_for():
    for prompt, expect in (("fem2", False), ("fem3", True), (None, False)):
        calls = []; kw = {} if prompt is None else {"prompt": prompt}
        asyncio.run(fem_reader.read(prepared(), "qwen2.5:32b", caller=caller_with(ANSWER, calls=calls), **kw))
        assert all(("Name-calling" in system) is expect for system, _ in calls), prompt


def test_the_narrower_name_calling_prompt_is_selected_by_name():
    calls = []
    asyncio.run(fem_reader.read(prepared(), "qwen2.5:32b", caller=caller_with(ANSWER, calls=calls), prompt="fem4"))
    assert all("NOT name-calling" in system and "Name-calling" in system for system, _ in calls)


def test_when_an_ai_reads_the_word_rules_find_nothing_of_their_own():
    info = {"model": "m", "windows": 1, "failed_windows": 0, "reasons": [], "messages_total": 6, "messages_read": 6}
    p = prepared(); p[1]["text"] = "You are useless."
    assert any(e["n"] == p[1]["i"] for e in fem_adapter.run(p, [], None, "standard", 2)["events"])          # the word rules see it on their own
    assert fem_adapter.run(p, [], None, "standard", 2, [], info)["events"] == []                             # the AI found nothing, so nothing is found
