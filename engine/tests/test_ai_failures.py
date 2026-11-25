"""Why an AI window fails, said in a code and in plain words. One recorded (synthetic) model answer of each failure type goes through the pattern pass, the second look and a whole run. The root cause of the
owner's failed pattern pass (every window "did not work") was TIME: with the model's hidden thinking on, one window took 100 to 120 seconds and hit the 120 second limit. These tests keep the other causes honest:
answers that are fenced, wrapped in prose, shaped wrongly, empty, or full of names the closed list does not know."""
import asyncio, json
import pytest

from aifakes import PretendModel, RECORDED
from ptb_app import ai_run, callers, hints, patterns_ai as pai, pipeline
from ptb_app.callers import LlmError
from test_patterns_ai import LOOP, NAMES, prepared_for, window_of, GOOD

SYSTEM = pai.system_prompt()


def ask(answer, prep=None, fail=None):
    """The pattern pass on one window of the LOOP chat with a pretend model that answers with `answer` (text) or raises `fail`."""
    prep = prep or prepared_for(LOOP)

    async def caller(system, user, model, schema):
        if fail is not None: raise fail
        return answer, {"done_reason": "stop"}
    return asyncio.run(pai.ask_window(prep, list(range(len(prep))), caller, "haiku", NAMES, SYSTEM))


# ---- reading what the model wrote ---------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text,expect", [
    ('```json\n{"a": 1}\n```', {"a": 1}), ('Here you go: {"a": 1} thanks', {"a": 1}), ('{"a": 1}', {"a": 1}), ('[{"a":1},{"b":2}] and more', [{"a": 1}, {"b": 2}]), ('{"a": [1, 2,],}', {"a": [1, 2]}),
    ('Sure!\n```\n{"a": 1}\n```', {"a": 1}), ('text {"a": 1} and {"b": 2}', {"a": 1}), ("null", None)])
def test_loose_json_reads_what_a_model_really_writes(text, expect):
    got, how = callers.loads_loose(text); assert how == "ok" and got == expect


@pytest.mark.parametrize("text,how", [("", "empty"), ("   \n", "empty"), ("no json at all", "not_json"), ('{"a": [1, 2', "not_json"), (None, "empty"), (5, "empty")])
def test_loose_json_says_why_not(text, how):
    assert callers.loads_loose(text) == (None, how)


# ---- one window, each kind of answer ------------------------------------------------------------------------------------------------------------------------------------------

def test_an_answer_wrapped_in_a_fence_and_prose_is_used():
    got, reason, code, stats = ask(RECORDED["fenced_with_prose"])
    assert reason is None and code is None and len(got) == 1 and got[0]["key"] == "pressure_loop" and stats["kept"] == 1 and stats["items"] == 1 and got[0]["counter"][0]["n"] == 6


def test_a_trailing_comma_is_repaired_by_the_reader_not_a_failure():
    got, reason, _c, stats = ask(RECORDED["trailing_comma"]); assert reason is None and len(got) == 1 and stats["kept"] == 1


@pytest.mark.parametrize("name,reason", [("prose_only", "not_json"), ("empty", "empty"), ("reading_shape", "wrong_shape")])
def test_each_failed_answer_has_its_reason_code(name, reason):
    got, why, code, stats = ask(RECORDED[name]); assert got == [] and why == reason and code is None and stats["kept"] == 0


@pytest.mark.parametrize("exc,reason", [(LlmError("claude_cli_timeout"), "timeout"), (LlmError("ollama_timeout"), "timeout"), (LlmError("claude_cli_login"), "unavailable"), (LlmError("claude_cli_missing"), "unavailable"),
                                       (LlmError("claude_cli_error"), "call_failed"), (RuntimeError("boom"), "call_failed"), (asyncio.TimeoutError(), "timeout")])
def test_a_call_that_raises_has_a_reason_and_a_code(exc, reason):
    got, why, code, _s = ask("", fail=exc); assert got == [] and why == reason and (code == getattr(exc, "code", None) or reason in ("timeout", "call_failed"))
    assert "boom" not in json.dumps([why, code])                                                         # never the text of an error


def test_nothing_found_is_not_a_failure():
    for name in ("nothing", "null"):
        got, why, _c, stats = ask(RECORDED[name]); assert got == [] and why is None and stats["items"] == 0
    got, why, _c, stats = ask("{}"); assert why is None and got == []


def test_everything_rejected_is_not_a_failure_but_is_counted_by_reason():
    got, why, _c, stats = ask(RECORDED["unknown_key"]); assert got == [] and why is None and stats["items"] == 1 and dict(stats["rejected"]) == {"unknown_key": 1}
    got, why, _c, stats = ask(RECORDED["borrowed_step_names"]); assert why is None and len(got) == 1 and stats["repaired"] == 1               # the step the AI borrowed from another pattern is dropped, the rest stays
    assert [sk for _n, sk in got[0]["steps_raw"]] == ["ask", "decline", "guilt"]
    got, why, _c, stats = ask(RECORDED["unsorted"]); assert why is None and [n for n, _s in got[0]["steps_raw"]] == [1, 2, 3, 4] and stats["repaired"] == 1


def test_a_withheld_or_pasted_message_in_an_answer_drops_the_pattern_and_says_so():
    prep = prepared_for(LOOP, hand={2}); got, why, _c, stats = ask(RECORDED["fenced_with_prose"], prep)
    assert got == [] and why is None and dict(stats["rejected"]) == {"withheld_or_pasted": 1}
    prep = prepared_for(LOOP, pasted={3}); got, why, _c, stats = ask(RECORDED["fenced_with_prose"], prep); assert got == [] and dict(stats["rejected"]) == {"withheld_or_pasted": 1}


def test_a_number_the_model_made_up_drops_the_pattern_and_says_so():
    ans = json.dumps({"patterns": [{"key": "pressure_loop", "steps": [{"n": 1, "step": "ask"}, {"n": 2, "step": "decline"}, {"n": 999, "step": "reask"}], "strength": 2}]})
    got, why, _c, stats = ask(ans); assert got == [] and why is None and dict(stats["rejected"]) == {"number_not_shown": 1}


def test_the_same_checks_for_the_second_look():
    prep = prepared_for(LOOP); names = NAMES; system = hints.system_prompt()

    def run(answer, fail=None):
        async def caller(s, u, m, sc):
            if fail is not None: raise fail
            return answer, {}
        return asyncio.run(hints.ask_window(prep, list(range(len(prep))), caller, "haiku", names, system))
    assert run("prose")[1] == "not_json" and run("")[1] == "empty" and run(RECORDED["reading_shape"])[1] == "wrong_shape" and run("{}")[1] is None and run("{}")[0] == []
    assert run("", fail=LlmError("claude_cli_timeout"))[1:] == ("timeout", "claude_cli_timeout")
    good = {"observations": [{"category_id": "pressure", "what_we_noticed": "Messages [1], [3] ask to meet again after each no.", "message_numbers": [1, 3], "strength": 2, "kind": "pattern"}]}
    got, reason, _c = run("```json\n" + json.dumps(good) + "\n```"); assert reason is None and len(got) == 1                 # a number in brackets in the sentence was the reason every hint was dropped with the quick model
    assert got[0]["what_we_noticed"] == "Messages 1, 3 ask to meet again after each no."


# ---- the whole run: what the result says --------------------------------------------------------------------------------------------------------------------------------------

def run_ai(model, rows=None, mode="screening", sens="sensitive"):
    msgs = [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows or LOOP, 1)]
    req = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity=sens, engine={"key": "claude_cli", "model": "haiku", "mode": mode}, context={"key": "general", "areas": []})
    return pipeline.run(msgs, req, model)


def pattern_notes(r): return [n for n in r["summary"]["notes"] if "pattern pass" in n or "named patterns" in n]


@pytest.mark.parametrize("fail,reason,words", [
    ({"patterns": "I think there is a loop of asking here, but I will not write JSON."}, "not_json", "the AI answered in a form Felixa could not use"),
    ({"patterns": ""}, "empty", "the AI gave an empty answer"),
    ({"patterns": RECORDED["reading_shape"]}, "wrong_shape", "the AI answered in a form Felixa could not use"),
    ({"patterns": LlmError("claude_cli_timeout")}, "timeout", "the AI took too long to answer"),
    ({"patterns": LlmError("claude_cli_error")}, "call_failed", "the AI could not be reached")])
def test_a_failed_pattern_pass_says_why_in_plain_words_and_the_run_goes_on(fail, reason, words):
    r = run_ai(PretendModel(fail=fail))
    ai = r["summary"]["patterns"]["ai"]; assert ai["ran"] and ai["windows_failed"] == ai["windows"] >= 1 and ai["reasons"] == {reason: ai["windows"]} and ai["found"] == 0
    note = f"The AI pattern pass did not work this time: {words}. The word rules found the patterns shown."
    assert note in r["summary"]["notes"]
    assert any(p["key"] == "pressure_loop" and p["source"] == "rules" for p in r["patterns"]) and r["stage"] == "final"
    assert "Sam" not in json.dumps(ai) and "Please" not in json.dumps(ai)                               # codes and counts only


def test_a_pass_that_answered_but_was_not_accepted_is_a_different_note():
    r = run_ai(PretendModel(patterns=RECORDED["unknown_key"]))
    ai = r["summary"]["patterns"]["ai"]; assert ai["windows_failed"] == 0 and ai["found"] == 0 and ai["rejected"] == {"unknown_key": 1}
    assert "The AI named patterns, but none passed Felixa's checks, so none were added." in r["summary"]["notes"] and not any("did not work" in n for n in pattern_notes(r))


def test_a_recorded_good_answer_is_found_and_merged_with_the_word_rules():
    r = run_ai(PretendModel(patterns=RECORDED["fenced_with_prose"]))
    loops = [p for p in r["patterns"] if p["key"] == "pressure_loop"]; assert len(loops) == 1 and loops[0]["source"] == "both" and r["summary"]["patterns"]["ai"]["found"] == 1
    assert not any("did not work" in n for n in pattern_notes(r))


def test_the_second_look_and_the_reading_say_why_too():
    r = run_ai(PretendModel(fail={"hints": LlmError("claude_cli_timeout")}))
    assert "The AI second look did not work this time: the AI took too long to answer. Your flags are not affected." in r["summary"]["notes"] and r["summary"]["hints"]["reasons"] == {"timeout": r["summary"]["hints"]["windows"]}
    r = run_ai(PretendModel(fail={"reading": "I read the messages and found nothing in particular."}))
    assert r["summary"]["engine_used"]["llm_read"] == 0 and any(n.startswith("The AI did not read any messages.") and "answered in a form Felixa could not use" in n for n in r["summary"]["notes"])


def test_a_window_waits_for_its_turn_before_its_time_starts_and_slow_calls_do_not_pile_up():
    """Many windows, three at a time: none is cut off for waiting. (The old way started each window's clock when it was queued.)"""
    m = PretendModel(delay=0.03); r = run_ai(m, rows=LOOP * 12, mode="screening")
    assert m.peak == 3 and r["summary"]["patterns"]["ai"]["windows_failed"] == 0 and r["summary"]["hints"]["windows_failed"] == 0


# ---- the stop rules -----------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_three_failed_windows_in_a_row_stop_the_rest_of_that_pass_without_more_calls():
    rows = [("Sam Lee" if i % 2 else "Alex Rowe", f"Please can we meet at {i} o'clock about the project plan? It is {i} days late.") for i in range(1, 400)]
    m = PretendModel(fail={"patterns": LlmError("claude_cli_timeout")}); r = run_ai(m, rows=rows, mode="screening")
    ai = r["summary"]["patterns"]["ai"]; assert ai["windows"] >= 5 and ai["windows_failed"] == ai["windows"]
    tried = ai["reasons"]["timeout"]; assert 3 <= tried <= 3 + 2 and ai["reasons"]["skipped"] == ai["windows"] - tried          # three failed, up to two more were already running; the rest were never asked
    assert m.kinds("start").count("patterns") == tried and "the AI took too long to answer" in " ".join(r["summary"]["notes"])


def test_a_fatal_fault_stops_everything_at_once_and_the_run_ends_with_a_plain_error():
    m = PretendModel(fail={"reading": LlmError("claude_cli_login"), "hints": LlmError("claude_cli_login"), "patterns": LlmError("claude_cli_login")})
    m.last_error = "claude_cli_login"
    with pytest.raises(pipeline.AnalysisError) as e: run_ai(m, rows=LOOP * 20)
    assert e.value.code == "claude_cli_login" and e.value.message == callers.plain("claude_cli_login")
    assert m.calls <= 3 + 3                                                                              # only the calls already running; no new ones after the fault


def test_the_ai_phase_reports_numbers_only():
    m = PretendModel(patterns=RECORDED["fenced_with_prose"]); r = run_ai(m)
    s = r["summary"]; blob = json.dumps({"hints": s["hints"], "patterns": s["patterns"], "speed": s["speed"]})
    assert set(s["speed"]) == {"seconds", "ai_seconds", "ai_calls", "calls_at_once", "mode"} and s["speed"]["calls_at_once"] == 3
    assert all(w not in blob for w in ("Sam", "Alex", "Please", "dinner"))


def test_reason_words_are_plain():
    from test_plain_language import check
    check([("w", f"The AI second look did not work this time: {ai_run.plain_reason({k: 1})}.") for k in ai_run.REASON_WORDS])
    assert ai_run.plain_reason({}) == "" and ai_run.plain_reason({"skipped": 3, "timeout": 1}) == "the AI took too long to answer" and ai_run.plain_reason({"skipped": 3}) == "earlier parts had failed"


def test_every_note_a_failed_pass_adds_is_short_and_plain():
    from test_plain_language import check, strings
    for fail in ({"patterns": "prose"}, {"patterns": ""}, {"patterns": LlmError("claude_cli_timeout")}, {"hints": LlmError("claude_cli_error")}, {"reading": "words"}, {"patterns": RECORDED["unknown_key"]}):
        r = run_ai(PretendModel(fail=fail), rows=LOOP * 12); check(strings({"notes": r["summary"]["notes"]}))
    r = run_ai(PretendModel(patterns=RECORDED["unknown_key"])); check(strings({"notes": r["summary"]["notes"]}))
    r = run_ai(PretendModel(), mode="screening"); check(strings({"notes": r["summary"]["notes"]}))
    seen = []; pipeline.run([{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(LOOP, 1)], dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="sensitive", engine={"key": "claude_cli", "model": "haiku"},
                                                                                                                context={"key": "general", "areas": []}), PretendModel(), partial=seen.append)
    check(strings({"notes": seen[0]["summary"]["notes"]}))


def test_a_window_that_breaks_in_an_unexpected_way_never_takes_the_others_with_it(monkeypatch):
    real = pai.ask_window; calls = {"n": 0}

    async def flaky(prepared, idx, caller, model, names, system):
        calls["n"] += 1
        if calls["n"] == 1: raise ValueError("a bug in one window")
        return await real(prepared, idx, caller, model, names, system)
    monkeypatch.setattr(pai, "ask_window", flaky); m = PretendModel(patterns=RECORDED["nothing"])
    r = run_ai(m, rows=LOOP * 14, mode="screening")
    ai = r["summary"]["patterns"]["ai"]; assert ai["windows"] >= 2 and ai["windows_failed"] == 1 and ai["reasons"] == {"call_failed": 1} and r["stage"] == "final"
    assert m.kinds("start").count("patterns") == ai["windows"] - 1 and "a bug in one window" not in json.dumps(r)                 # the other windows were asked and answered


# ---- the checks of the findings fail in their own way ------------------------------------------------------------------------------------------------------------------------------

def run_sample(model, sens="sensitive", mode="screening"):
    from test_engine_equivalence import sample_messages
    req = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity=sens, engine={"key": "claude_cli", "model": "haiku", "mode": mode}, context={"key": "general", "areas": []})
    return pipeline.run(sample_messages(), req, model)


def test_a_check_that_fails_leaves_the_finding_as_it_was_and_the_note_says_how_many():
    for fail in ({"check": "I looked at the messages and I see nothing odd."}, {"check": LlmError("claude_cli_timeout")}, {"check": ""}):
        r = run_sample(PretendModel(patterns=RECORDED["fenced_with_prose"], fail=fail))
        assert r["stage"] == "final" and r["flags"] and all(f["confirmed"] is None and f["check"]["verdict"] == "unchecked" for f in r["candidates"]["flags"] + r["candidates"]["patterns"])
        d = r["summary"]["depth"]["check"]; assert d["ran"] and d["failed"] >= 1 and d["held"] == d["weaker"] == d["not_confirmed"] == 0
        assert any(n.startswith("The AI check could not be used for ") and n.endswith(" level.") for n in r["summary"]["notes"]), fail
        assert pipeline.SCREENING_NOTE not in r["summary"]["notes"], fail             # not one check could be used: nothing was checked


def test_three_failed_checks_in_a_row_stop_the_rest_of_the_checks():
    r = run_sample(PretendModel(fail={"check": LlmError("claude_cli_timeout")}), sens="very_sensitive")
    d = r["summary"]["depth"]["check"]; assert d["planned"] > 8 and d["asked"] < d["planned"] and d["not_checked"] == d["planned"]
    assert 3 <= d["asked"] <= 3 + 2                                                                       # three in a row, up to two more were already running; the rest were never asked
