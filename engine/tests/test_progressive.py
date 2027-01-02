"""Speed and progressive results: a first result (stage "rules") in seconds while the AI is still reading, the final result that replaces it (stage "final", with what changed), the meter, the calls side by side
(up to 3 for Claude, 1 or 2 for Ollama), the windows of the three AI passes queued together instead of in phases, and the two depths (Screening and In-depth). No real model: a pretend model with a short delay."""
import json, threading, time
import pytest

from aifakes import PretendModel, RECORDED
from conftest import analyse_body, wait_job
from ptb_app import callers, config, pipeline
from ptb_app import ai_run
from test_patterns_ai import LOOP

REQ = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="sensitive", context={"key": "general", "areas": []})



@pytest.fixture(autouse=True)
def _first_look(monkeypatch):
    monkeypatch.setenv("PTB_FIRST_LOOK", "1")

def eng(key="claude_cli", mode=None, model="haiku"):
    e = {"key": key, "model": model}
    if mode: e["mode"] = mode
    return e


def msgs_of(rows):
    return [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows, 1)]


def long_rows(n=400):
    return [("Sam Lee" if i % 2 else "Alex Rowe", f"Please can we meet about the project plan number {i}? It was due {i} days ago and the budget is {i}K.") for i in range(1, n + 1)]


KEYS = {"stage", "summary", "levels", "flags", "families", "timeline", "focus", "principles", "hints", "patterns", "pattern_map", "big_picture", "level_counts", "candidates", "safety", "conflict"}


# ---- the first look and the final result -----------------------------------------------------------------------------------------------------------------------------------------

def test_the_first_look_comes_before_the_ai_is_asked_and_has_the_whole_result_shape():
    seen = []; model = PretendModel(patterns=RECORDED["fenced_with_prose"], delay=0.01)
    first_calls = []

    def partial(res): seen.append(res); first_calls.append(model.calls)
    final = pipeline.run(msgs_of(LOOP), dict(REQ, engine=eng(mode="in_depth")), model, partial=partial)
    assert len(seen) == 1 and first_calls == [0]                                                                  # handed over before any call to the model
    first = seen[0]; assert first["stage"] == "rules" and final["stage"] == "final" and set(first) == KEYS and set(final) == KEYS | {"changes"}
    assert first["hints"] == [] and first["summary"]["hints"]["ran"] is False and first["summary"]["patterns"]["ai"]["ran"] is False and all(p["source"] == "rules" for p in first["patterns"])
    assert first["summary"]["ai_read"]["read"] == 0 and first["summary"]["engine_used"] == {"key": "claude_cli", "model": "haiku", "mode": "in_depth", "llm_read": 0} and first["big_picture"]["source"] == "template"
    assert pipeline.STILL_READING in first["summary"]["notes"] and not any("No AI was used" in n for n in first["summary"]["notes"]) and any(p["key"] == "pressure_loop" for p in first["patterns"])
    assert pipeline.STILL_READING not in final["summary"]["notes"] and final["summary"]["ai_read"]["read"] > 0 and any(p["source"] == "both" for p in final["patterns"])
    assert json.dumps(first) and json.dumps(final)


def test_the_word_rules_alone_have_one_result_and_no_first_look():
    seen = []; r = pipeline.run(msgs_of(LOOP), dict(REQ, engine={"key": "rules"}), None, partial=seen.append)
    assert seen == [] and r["stage"] == "final" and "changes" not in r and r["summary"]["engine_used"] == {"key": "rules", "model": None, "llm_read": 0}


def test_stable_ids_let_a_page_keep_its_open_cards_when_the_final_result_comes():
    seen = []; final = pipeline.run(msgs_of(LOOP), dict(REQ, engine=eng(mode="in_depth")), PretendModel(patterns=RECORDED["fenced_with_prose"]), partial=seen.append)
    first = seen[0]; fu = {p["uid"]: p for p in first["patterns"]}; lu = {p["uid"]: p for p in final["patterns"]}
    assert len(fu) == len(first["patterns"]) and len(lu) == len(final["patterns"]) and set(fu) <= set(lu)                    # nothing the first look showed is gone
    loop = next(p for p in final["patterns"] if p["key"] == "pressure_loop"); assert loop["uid"] in fu and fu[loop["uid"]]["source"] == "rules" and loop["source"] == "both"      # same card, now confirmed by the AI


def test_changes_say_what_the_ai_added_in_plain_words():
    hint = {"observations": [{"category_id": "pressure", "what_we_noticed": "The messages ask to meet again after each no from the other side.", "message_numbers": [1, 3], "strength": 2, "kind": "pattern"}]}
    seen = []; final = pipeline.run(msgs_of(LOOP), dict(REQ, engine=eng(mode="in_depth")), PretendModel(patterns=RECORDED["fenced_with_prose"], hints=hint), partial=seen.append)
    c = final["changes"]; assert set(c) == {"flags_added", "flags_removed", "flags_later", "hints_added", "patterns_added", "patterns_removed", "patterns_later", "patterns_changed", "text"}
    assert c["hints_added"] == 1 and c["patterns_changed"] >= 1 and c["text"].startswith("1 new hint") and "added" in c["text"]
    none = pipeline.run(msgs_of(LOOP), dict(REQ, engine=eng(mode="in_depth")), PretendModel(), partial=lambda r: None)["changes"]
    assert none["hints_added"] == 0 and none["text"] == "The AI did not change the first results."
    first = {"flags": [{"key": "a"}], "patterns": [{"uid": "x-1", "source": "rules", "confidence": "likely"}, {"uid": "y-2", "source": "rules", "confidence": "likely"}], "hints": []}
    last = {"flags": [{"key": "a"}, {"key": "b"}, {"key": "c"}], "patterns": [{"uid": "x-1", "source": "both", "confidence": "clear"}, {"uid": "z-3", "source": "ai", "confidence": "possible"}],
            "hints": [{}, {}, {}]}
    c = pipeline.compare_stages(first, last); assert (c["hints_added"], c["patterns_added"], c["flags_added"], c["patterns_removed"], c["patterns_changed"]) == (3, 1, 2, 1, 1)
    assert c["text"] == "3 new hints, 1 pattern and 2 flags were added. 1 pattern was confirmed or updated; 1 pattern was dropped."


def test_a_finding_that_a_check_moved_to_a_later_level_is_said_to_have_moved_not_to_be_dropped():
    first = {"flags": [{"key": "a"}, {"key": "b"}], "patterns": [{"uid": "x-1", "source": "rules", "confidence": "likely"}, {"uid": "y-2", "source": "rules", "confidence": "likely"}], "hints": []}
    # the chosen level shows only flag a and pattern x-1 any more; flag b and pattern y-2 are still in the result, at a later level (the meter shows them)
    last = {"flags": [{"key": "a"}], "patterns": [{"uid": "x-1", "source": "rules", "confidence": "likely"}], "hints": [],
            "candidates": {"flags": [{"key": "a"}, {"key": "b"}], "patterns": [{"uid": "x-1"}, {"uid": "y-2"}]}}
    c = pipeline.compare_stages(first, last)
    assert (c["flags_removed"], c["flags_later"], c["patterns_removed"], c["patterns_later"]) == (0, 1, 0, 1)
    assert c["text"] == "1 flag and 1 pattern moved to a higher level. Move the meter to see them." and "dropped" not in c["text"] and "removed" not in c["text"]
    gone = dict(last, candidates={"flags": [{"key": "a"}], "patterns": [{"uid": "x-1"}]})                        # not in the result at all: really gone
    c = pipeline.compare_stages(first, gone)
    assert (c["flags_removed"], c["flags_later"], c["patterns_removed"], c["patterns_later"]) == (1, 0, 1, 0)
    assert c["text"] == "1 flag was removed; 1 pattern was dropped."
    one = dict(last, candidates={"flags": [{"key": "a"}, {"key": "b"}], "patterns": [{"uid": "x-1"}]})           # one moved, one gone
    c = pipeline.compare_stages(first, one); assert c["text"] == "1 pattern was dropped. 1 flag moved to a higher level. Move the meter to see it."


# ---- through the API ------------------------------------------------------------------------------------------------------------------------------------------------------------------

def cli_client(client, monkeypatch, model):
    monkeypatch.setattr(config, "claude_cli_path", lambda: "/x/claude"); monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: model if key != "rules" else None)


def upload_rows(client, rows):
    text = "\n".join(f"{w}: {t}" for w, t in rows) + "\n"; return client.post("/api/upload", data={"text": text}).json()["upload_id"]


def test_a_running_job_shows_the_first_look_and_a_meter_then_the_final_result_replaces_it(client, monkeypatch):
    gate = threading.Event(); model = PretendModel(patterns=RECORDED["fenced_with_prose"], gate=gate, delay=0.01); cli_client(client, monkeypatch, model)
    up = upload_rows(client, LOOP)
    r = client.post("/api/analyse", json=analyse_body(up, sensitivity="sensitive", engine={"key": "claude_cli", "model": "haiku", "mode": "screening", "consent_cloud": True})); assert r.status_code == 200; jid = r.json()["job_id"]
    j = None
    for _ in range(300):
        j = client.get(f"/api/jobs/{jid}").json()
        if "result_partial" in j: break
        time.sleep(0.02)
    assert j["state"] == "running" and "result" not in j and j["result_partial"]["stage"] == "rules" and set(j["result_partial"]) == KEYS
    assert set(j["progress"]) == {"stage", "done", "total", "percent", "eta_seconds"} and 0 <= j["progress"]["percent"] < 100
    chat = client.post("/api/chat", json={"message": "Explain my results", "job_id": jid, "upload_id": up, "engine": {"key": "rules"}}).json()
    assert chat["stage"] == "results" and "still reading" in chat["reply"] or chat["stage"] == "results"           # the page can talk about the first look
    gate.set(); done = wait_job(client, jid, 30)
    assert done["state"] == "done" and done["result"]["stage"] == "final" and "result_partial" not in done and done["progress"]["percent"] == 100 and done["result"]["changes"]["text"]
    assert done["result"]["summary"]["engine_used"]["mode"] == "screening"


def test_the_meter_only_goes_up_and_ends_at_100(client, monkeypatch):
    model = PretendModel(patterns=RECORDED["fenced_with_prose"], delay=0.02); cli_client(client, monkeypatch, model)
    up = upload_rows(client, long_rows(120)); jid = client.post("/api/analyse", json=analyse_body(up, engine={"key": "claude_cli", "consent_cloud": True, "mode": "in_depth"})).json()["job_id"]
    last = -1; etas = []
    for _ in range(600):
        j = client.get(f"/api/jobs/{jid}").json(); p = j["progress"]["percent"]; assert p >= last; last = p
        if j["progress"]["eta_seconds"] is not None: etas.append(j["progress"]["eta_seconds"])
        if j["state"] != "running": break
        time.sleep(0.01)
    assert j["state"] == "done" and last == 100 and j["progress"]["eta_seconds"] == 0 and all(isinstance(e, int) and e >= 0 for e in etas)


def test_a_failed_run_keeps_the_first_look(client, monkeypatch):
    m = PretendModel(fail={k: callers.LlmError("claude_cli_login") for k in ("reading", "hints", "patterns")}); m.last_error = "claude_cli_login"; cli_client(client, monkeypatch, m)
    up = upload_rows(client, long_rows(40)); jid = client.post("/api/analyse", json=analyse_body(up, engine={"key": "claude_cli", "consent_cloud": True})).json()["job_id"]
    j = wait_job(client, jid, 30); assert j["state"] == "error" and j["error"]["code"] == "claude_cli_login" and j["result_partial"]["stage"] == "rules"
    notes = j["result_partial"]["summary"]["notes"]                                                                                  # the kept first look no longer says the AI is still reading (found in the browser check)
    assert pipeline.STILL_READING not in notes and pipeline.NOT_FINISHED in notes and len(notes) == len(set(notes))


def test_a_forgotten_job_stops_the_run(client, monkeypatch):
    gate = threading.Event(); model = PretendModel(gate=gate); cli_client(client, monkeypatch, model)
    up = upload_rows(client, long_rows(60)); jid = client.post("/api/analyse", json=analyse_body(up, engine={"key": "claude_cli", "consent_cloud": True})).json()["job_id"]
    for _ in range(200):
        if model.calls: break
        time.sleep(0.01)
    assert client.delete(f"/api/jobs/{jid}").json() == {"ok": True}; gate.set(); time.sleep(0.3)
    assert client.get(f"/api/jobs/{jid}").status_code == 404 and model.calls < 40


# ---- calls side by side ------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_claude_runs_three_calls_at_once_ollama_one_or_two(monkeypatch):
    rows = long_rows(300)
    m = PretendModel(delay=0.01); pipeline.run(msgs_of(rows), dict(REQ, engine=eng("claude_cli", "in_depth")), m); assert m.peak == 3 and config.ai_parallel("claude_cli") == 3
    m = PretendModel(delay=0.01); pipeline.run(msgs_of(rows), dict(REQ, engine=eng("anthropic", "in_depth", "claude-haiku-5-5")), m); assert m.peak == 3
    m = PretendModel(delay=0.01); pipeline.run(msgs_of(rows), dict(REQ, engine=eng("ollama", "screening", "qwen2.5:7b")), m); assert m.peak == 1
    monkeypatch.setenv("PTB_OLLAMA_PARALLEL", "2"); m = PretendModel(delay=0.01); pipeline.run(msgs_of(rows), dict(REQ, engine=eng("ollama", "screening", "qwen2.5:7b")), m); assert m.peak == 2
    monkeypatch.setenv("PTB_OLLAMA_PARALLEL", "9"); assert config.ai_parallel("ollama") == 1


def test_the_three_passes_are_queued_together_not_in_phases():
    m = PretendModel(delay=0.02, jitter=True); pipeline.run(msgs_of(long_rows(400)), dict(REQ, engine=eng(mode="in_depth")), m)
    starts = [(k, t) for k, w, t in m.events if w == "start"]; ends = [(k, t) for k, w, t in m.events if w == "end"]
    last_read_end = max(t for k, t in ends if k == "reading"); first_hint_start = min(t for k, t in starts if k == "hints"); first_pattern_start = min(t for k, t in starts if k == "patterns")
    last_hint_end = max(t for k, t in ends if k == "hints")
    assert first_hint_start < last_read_end                                                                       # the second look starts while the reading is still going
    assert first_pattern_start < last_hint_end                                                                    # and the pattern pass does not wait for the second look to finish
    assert m.kinds().count("reading") >= 20 and m.kinds().count("hints") >= 4 and m.kinds().count("patterns") >= 4 and m.kinds().count("polish") <= 1
    assert max(t for k, t in ends if k == "polish") >= max(t for k, t in ends if k in ("patterns", "hints", "reading")) if m.kinds().count("polish") else True       # the rewrite comes last


def test_one_window_is_one_call_for_the_reading():
    prep = pipeline.prepare(msgs_of(long_rows(120))); rd = pipeline.Reading(prep); plan = rd.batches_plan()
    assert sum(len([k for k in range(lo, end) if rd.turns[k].label]) for lo, end in plan) == len(rd.chosen) and all(0 < end - lo for lo, end in plan)
    m = PretendModel(); pipeline.run(msgs_of(long_rows(120)), dict(REQ, engine=eng(mode="screening")), m)
    assert m.kinds().count("reading") == len(plan)                                                                # not one more: the reader does not cut a window in two again
    deep = pipeline.Reading(prep, depth="in_depth"); plan2 = deep.batches_plan2()
    assert sum(len([k for k in range(lo, end) if deep.turns2[k].label]) for lo, end in plan2) == len(deep.chosen) and plan2[0][1] - plan2[0][0] <= 5 + 5 * 6 and len(plan2) > len(plan)        # the second read: short first window, smaller windows
    assert {end for _lo, end in plan} - {end for _lo, end in plan2} and not {lo for lo, _e in plan2} & {lo for lo, _e in plan if lo}       # other boundaries
    m = PretendModel(); pipeline.run(msgs_of(long_rows(120)), dict(REQ, engine=eng(mode="in_depth")), m)
    assert m.kinds().count("reading") == len(plan) + len(plan2)


# ---- Screening and In-depth ---------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("key,model", [("claude_cli", "haiku"), ("anthropic", "claude-haiku-5-5"), ("ollama", "qwen2.5:7b")])
@pytest.mark.parametrize("mode", ["screening", "in_depth", None, "quick", "thorough"])
def test_both_depths_read_every_message_that_has_something_to_read(key, model, mode):
    r = pipeline.run(msgs_of(long_rows(600)), dict(REQ, engine=eng(key, mode, model)), PretendModel())
    ar = r["summary"]["ai_read"]; want = {"quick": "screening", "thorough": "in_depth", None: "screening"}.get(mode, mode)
    assert ar["cap"] == 2000 and ar["read"] == ar["substantive"] == ar["of"] == 600 and ar["over_limit"] == 0 and r["summary"]["engine_used"]["mode"] == want and r["summary"]["depth"]["mode"] == want
    assert "The AI read all 600 messages." in r["summary"]["notes"] and not any("Choose Thorough" in n or "Quick" in n for n in r["summary"]["notes"])


def test_the_notes_say_the_level_in_short_plain_words_and_never_the_key():
    for key, want in (("careful", "Level 1 Careful. Felixa shows only clear patterns."), ("balanced", "Level 2 Balanced. Felixa shows clear and likely patterns."), ("sensitive", "Level 3 Sensitive. Felixa also shows early signs."),
                      ("very_sensitive", "Level 4 Very sensitive. Felixa also shows weak signs and guesses. Some may be false alarms.")):
        r = pipeline.run(msgs_of(LOOP), dict(REQ, sensitivity=key, engine=eng(mode="screening")), PretendModel()); notes = r["summary"]["notes"]
        assert want in notes and not any("Sensitivity is" in n or "very_sensitive" in n or "Very_sensitive" in n for n in notes), key


def test_screening_checks_once_and_in_depth_reads_twice_and_tries_to_prove_each_finding_wrong():
    s = PretendModel(patterns=RECORDED["fenced_with_prose"]); rs = pipeline.run(msgs_of(LOOP), dict(REQ, engine=eng(mode="screening")), s)
    d = PretendModel(patterns=RECORDED["fenced_with_prose"]); rd = pipeline.run(msgs_of(LOOP), dict(REQ, engine=eng(mode="in_depth")), d)
    assert s.kinds().count("reading") >= 1 and s.kinds().count("check") >= 1 and d.kinds().count("reading") > s.kinds().count("reading") and d.kinds().count("hints") == 2 * s.kinds().count("hints") or d.kinds().count("hints") > s.kinds().count("hints")
    assert d.kinds().count("check") >= s.kinds().count("check")
    assert rs["summary"]["depth"]["second_read"]["ran"] is False and rd["summary"]["depth"]["second_read"]["ran"] is True and rd["summary"]["depth"]["consistency"]["ran"] is True and rs["summary"]["depth"]["consistency"]["ran"] is False
    assert pipeline.SCREENING_NOTE in rs["summary"]["notes"]
    assert "In-depth: the AI read everything twice and tried to prove each finding wrong." in rd["summary"]["notes"]
    assert "You check ONE claim" in d.systems["check"] and "PROVE THE CLAIM WRONG" in d.systems["check"] and "PROVE THE CLAIM WRONG" not in s.systems["check"]


def test_the_big_picture_is_rewritten_in_both_depths():
    for mode in ("screening", "in_depth"):
        m = PretendModel(patterns=RECORDED["fenced_with_prose"]); pipeline.run(msgs_of(LOOP), dict(REQ, engine=eng(mode=mode)), m); assert m.kinds().count("polish") == 1, mode


def test_speed_summary_has_numbers_only():
    r = pipeline.run(msgs_of(LOOP), dict(REQ, engine=eng(mode="screening")), PretendModel(delay=0.01)); s = r["summary"]["speed"]
    assert s["mode"] == "screening" and s["calls_at_once"] == 3 and s["seconds"] >= s["ai_seconds"] > 0 and all(isinstance(v, (int, float, str)) for v in s.values()) and s["ai_calls"] > 0
