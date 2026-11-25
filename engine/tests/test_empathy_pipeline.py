"""A whole run with the Empathy pass: pipeline.run with a pretend model. The Empathy row has a reading, the other four tracks read as before, the shape of the result is the one it was, Stop works, a failed pass falls back to the
word-count row, Incognito and masking go through the caller, the model chosen for the Tracks reads Empathy, the word rules give no reading, and the time and price count the pass. No real model; made-up chats only."""
from __future__ import annotations
import asyncio, json, math, re

import pytest

from aifakes import PretendModel
from empathy_fakes import empathy_reads_as
from test_tracks_ai import RULES, reads_as, reads_as_entries, request, chat
from test_tracks_model import Recording
from ptb_app import ai_run, callers, config, empathy_ai as E, empathy_models, empathy_read as R, estimate, hints, incognito, pipeline, tracks as T, tracks_ai as A
from ptb_app.callers import LlmError

SAY = {"distress": lambda t: "failing" in t or "alone again" in t, "recognition": lambda t: "sounds really hard" in t or "sorry that hurt" in t, "support": lambda t: "I am here" in t,
       "failure:dismiss": lambda t: "Get over it" in t, "failure:mock": lambda t: "Cry me a river" in t}
BLOCK = [("Sam", "I feel like I am failing at this."), ("Alex", "That sounds really hard. I am here if you want to talk."), ("Sam", "thanks."), ("Alex", "Anytime."),
         ("Sam", "guess I'll be alone again tonight"), ("Alex", "Get over it."), ("Sam", "wow."), ("Alex", "Cry me a river."),
         ("Sam", "Can you send the file?"), ("Alex", "Sure, sending it now."), ("Sam", "Thanks, got it."), ("Alex", "You never listen to me."), ("Sam", "Stop blaming me."), ("Alex", "Must be nice to have free time.")]
ROWS = BLOCK * 6                                                                                  # 84 messages: 3 windows of 30
N = len(ROWS)


def model(**kw):
    return PretendModel(tracks=reads_as_entries(RULES), empathy=empathy_reads_as(SAY), **kw)


def run(rows, m, tracks, progress=None, partial=None, **kw):
    return pipeline.run(chat(rows), request(tracks, **kw), m, progress, partial, None)


def emp(res):
    return next(t for t in res["tracks"] if t["key"] == "empathy")


# ---- the row and the reading --------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_empathy_row_has_a_reading_built_from_the_tags_and_is_marked_by_the_care_messages():
    m = model(); res = run(ROWS, m, ["empathy"]); row = emp(res); rd = row["reading"]
    care = [i for i, (_w, t) in enumerate(ROWS, 1) if SAY["recognition"](t) or SAY["support"](t)]
    assert row["source"] == "ai" and row["marked"] == care and row["hits"] == len(care) and row["read"] == N and row["clear"] == []
    assert rd["version"] == "ptb-empathy-1" and rd["read"] == rd["of"] == N and (rd["windows"], rd["windows_failed"], rd["left_out"]) == (3, 0, 0) and rd["care_messages"] == len(care)
    assert (rd["model"], rd["model_label"]) == ("sonnet", "Sonnet")                                # the run asked for Haiku; the model chosen for the Tracks (the suggestion: Sonnet) reads Empathy
    assert rd["indicators"]["recognition"]["count"] == 6 and rd["indicators"]["support"]["count"] == 6 and rd["indicators"]["concern"]["count"] == 0
    assert rd["failures"]["count"] == 12 and rd["failures"]["kinds"]["dismiss"]["count"] == 6 and rd["failures"]["kinds"]["mock"]["count"] == 6
    d = rd["distress"]; assert (d["moments"], d["care"], d["failure"], d["none"], d["unclear"]) == (12, 6, 6, 0, 0) and d["by"] == {"P1": {"moments": 12, "care": 6, "failure": 6, "none": 0, "unclear": 0}} and d["answered_by"] == {"P2": {"care": 6, "failure": 6}}
    assert [(s["bucket"], s["from_n"], s["to_n"], s["read"], s["care"]) for s in rd["series"]] == [(s["bucket"], s["from_n"], s["to_n"], s["read"], s["hits"]) for s in row["series"]]
    assert rd["components"]["cognitive"]["count"] == 6 and rd["components"]["behavioural"]["count"] == 6 and rd["components"]["affective"]["count"] == 0
    assert row["examples"] and all(e["n"] in care for e in row["examples"]) and len(m.users["empathy"]) == 3 and not m.users["tracks"]
    assert rd["agreement"]["models"][0]["id"] == "sonnet" and rd["agreement"]["this_model"] is None or rd["agreement"]["this_model"]["id"] == "sonnet"
    assert json.loads(json.dumps(res)) == res


def test_empathy_ticked_alone_does_not_run_the_old_tracks_pass_at_all():
    m = model(); res = run(ROWS, m, ["empathy"])
    assert not m.users["tracks"] and len(m.users["empathy"]) == 3 and [t["key"] for t in res["tracks"]] == ["empathy"]
    assert res["tracks_read"] == {"by": "ai", "stage": "final", "read": N, "of": N, "windows": 3, "windows_failed": 0, "left_out": 0, "model": "sonnet", "model_label": "Sonnet"}
    assert res["tracks_note"] == T.NOT_SURE_AI


def test_the_old_pass_is_no_longer_asked_about_empathy_and_reads_the_other_four_as_before():
    m = model(); res = run(ROWS, m, list(T.KEYS)); system = m.systems["tracks"]
    assert "- empathy:" not in system and system == A.system_prompt([k for k in T.KEYS if k != "empathy"]) and len(m.users["tracks"]) == 3 and len(m.users["empathy"]) == 3
    assert [t["key"] for t in res["tracks"]] == list(T.KEYS)
    assert res["tracks_read"] == {"by": "ai", "stage": "final", "read": N, "of": N, "windows": 6, "windows_failed": 0, "left_out": 0, "model": "sonnet", "model_label": "Sonnet"}          # the windows of both passes
    assert res["tracks_note"] == T.NOT_SURE_AI


def test_the_other_four_tracks_are_exactly_what_they_were_without_empathy_ticked():
    four = [k for k in T.KEYS if k != "empathy"]
    with_emp = run(ROWS, model(), list(T.KEYS)); without = run(ROWS, model(), four)
    assert [t for t in with_emp["tracks"] if t["key"] != "empathy"] == without["tracks"]
    for k in ("tracks_note",): assert with_emp[k] == without[k]
    a, b = dict(with_emp["tracks_read"]), dict(without["tracks_read"]); assert a.pop("windows") == b.pop("windows") * 2 and a == b
    assert "reading" not in without["tracks"][0] and all("reading" not in t for t in with_emp["tracks"] if t["key"] != "empathy")


def test_the_keys_of_the_result_the_tracks_read_and_the_row_are_the_keys_they_were():
    base = run(ROWS, model(), ["conflict"]); res = run(ROWS, model(), list(T.KEYS))
    assert set(res) == set(base) | {"escalation", "talk_flow"} and set(res["tracks_read"]) == set(base["tracks_read"]) == {"by", "stage", "read", "of", "windows", "windows_failed", "left_out", "model", "model_label"}
    fields = {"key", "name", "about", "colour", "source", "hits", "ai_hits", "engine_hits", "read", "share", "series", "direction", "summary", "peak", "evidence", "limit", "library_link", "marked", "clear", "trend", "needs", "examples", "unread"}
    assert set(emp(res)) == fields | {"reading"} and all(set(t) == fields | ({"heat"} if t["key"] == "escalation" else set()) for t in res["tracks"] if t["key"] != "empathy")
    assert set(emp(res)["reading"]) == {"version", "model", "model_label", "read", "of", "windows", "windows_failed", "left_out", "indicators", "failures", "distress", "components", "series", "care_messages", "agreement"}


def test_the_first_look_of_the_ai_has_the_word_count_row_and_no_reading_and_the_final_result_has_one():
    firsts = []; res = run(ROWS, model(), ["empathy", "conflict"], partial=firsts.append)
    assert emp(firsts[0])["source"] == "rules" and emp(firsts[0])["reading"] is None and emp(res)["reading"] is not None


def test_the_word_rules_give_no_reading_and_the_old_row():
    res = run(ROWS, None, ["empathy", "conflict"], engine="rules"); row = emp(res)
    old = T.build(pipeline.prepare(chat(ROWS)), ["empathy"], [], ai=None)[0]
    assert row["reading"] is None and {k: v for k, v in row.items() if k != "reading"}.keys() == old.keys() and row["source"] == "rules" and row["hits"] == old["hits"] and row["marked"] == old["marked"]
    assert res["tracks_read"]["by"] == "rules" and "model" not in res["tracks_read"] and res["tracks_note"] == T.NOT_SURE


# ---- failures -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_failed_empathy_pass_falls_back_to_the_word_count_row_with_the_plain_note():
    res = run(ROWS, model(fail={"empathy": LlmError("claude_cli_error")}), ["empathy"]); row = emp(res)
    assert row["source"] == "rules" and row["reading"] is None and row["hits"] == T.build(pipeline.prepare(chat(ROWS)), ["empathy"], [])[0]["hits"]
    assert res["tracks_read"] == {"by": "rules", "stage": "final", "read": N, "of": N, "windows": 3, "windows_failed": 3, "left_out": 0}
    assert res["tracks_note"] == f"The AI could not read the messages for this (the AI could not be reached), so it used word rules only. {T.NOT_SURE}"


def test_a_dead_ai_note_is_the_plain_text_of_the_error():
    res = run(ROWS, model(fail={"empathy": LlmError("claude_cli_login")}), ["empathy"])
    assert res["tracks_note"] == f"The AI could not read the messages for this, so it used word rules only. {callers.plain('claude_cli_login')} {T.NOT_SURE}"


def test_when_only_the_empathy_pass_fails_the_other_tracks_stay_read_by_the_ai_and_the_note_says_which_row_did_not():
    res = run(ROWS, model(fail={"empathy": LlmError("claude_cli_timeout")}), ["conflict", "empathy"])
    assert [t["source"] for t in res["tracks"]] == ["ai", "rules"] and res["tracks"][1]["reading"] is None and res["tracks_read"]["by"] == "ai" and res["tracks_read"]["windows"] == 6 and res["tracks_read"]["windows_failed"] == 3
    assert res["tracks_note"] == T.NOT_SURE_AI + " The AI could not read the messages for Empathy (the AI took too long to answer), so that row uses word rules only."


def test_when_only_the_old_pass_fails_empathy_is_still_read_and_the_note_says_so():
    res = run(ROWS, model(fail={"tracks": LlmError("claude_cli_error")}), ["conflict", "empathy"])
    assert [t["source"] for t in res["tracks"]] == ["rules", "ai"] and res["tracks"][1]["reading"] is not None and res["tracks_read"]["by"] == "ai" and res["tracks_read"]["read"] == N and res["tracks_read"]["windows_failed"] == 3
    assert res["tracks_note"].endswith(" The AI read Empathy. The other rows use word rules only.") and "word rules only" in res["tracks_note"]


def test_a_window_that_fails_leaves_its_messages_out_and_says_so():
    reader = empathy_reads_as(SAY)
    res = run(ROWS, PretendModel(tracks=reads_as_entries(RULES), empathy=lambda user: "no json for you" if ASKED_LO(user) == 31 else reader(user)), ["empathy"]); rd = emp(res)["reading"]
    assert rd["windows"] == 3 and rd["windows_failed"] == 1 and rd["read"] == N - 30 and rd["of"] == N and emp(res)["unread"] == [[31, 60]]
    assert "The AI read 54 of 84 messages (the AI answered in a form Felixa could not use). The others are left out." in res["tracks_note"]
    assert rd["distress"]["moments"] == 8 and rd["distress"]["unclear"] == 0 and res["tracks_read"]["windows_failed"] == 1 and res["tracks_read"]["read"] == 54


def ASKED_LO(user):
    return int(re.search(r"Read the messages from \[(\d+)\] to \[\d+\]", user).group(1))


def test_a_moment_whose_replies_were_not_read_is_unclear_in_a_whole_run():
    rows = [("Sam", "I feel like I am failing at this.")] + [("Alex", "ok"), ("Sam", "hm")] * 40
    reader = empathy_reads_as(SAY)
    m = PretendModel(empathy=lambda user: "no json" if ASKED_LO(user) > 1 else reader(user))             # the second window (the replies) fails
    res = run(rows, m, ["empathy"]); d = emp(res)["reading"]["distress"]
    assert d["moments"] == 1 and d["unclear"] == 0 and d["none"] == 1                                    # the first four replies are in the first window: they were read
    rows2 = [("Sam", "ok")] * 29 + [("Sam", "I feel like I am failing at this.")] + [("Alex", "ok"), ("Sam", "hm")] * 10
    m2 = PretendModel(empathy=lambda user: "no json" if ASKED_LO(user) > 1 else reader(user)); d2 = emp(run(rows2, m2, ["empathy"]))["reading"]["distress"]
    assert d2["moments"] == 1 and d2["unclear"] == 1 and d2["none"] == 0


def test_stop_during_the_empathy_pass_starts_no_further_call(monkeypatch):
    monkeypatch.setitem(config.AI_PARALLEL, "claude_cli", 1)
    class Stop(BaseException): pass
    m = model()

    def progress(stage, done, total):
        if stage == "Reading for Empathy" and done >= 1: raise Stop()
    with pytest.raises(Stop): run(ROWS, m, ["empathy"], progress)
    assert len(m.users["empathy"]) == 1


def test_the_progress_line_of_the_pass_counts_one_window_at_a_time(monkeypatch):
    monkeypatch.setitem(config.AI_PARALLEL, "claude_cli", 1); seen = []
    run(ROWS, model(), ["empathy"], lambda s, d, t: seen.append((s, d, t)))
    steps = [(d, t) for s, d, t in seen if s == "Reading for Empathy"]
    assert [x for i, x in enumerate(steps) if i == 0 or x != steps[i - 1]] == [(i, 3) for i in range(4)]
    assert ai_run.KINDS[-2:] == ("empathy", "tracks") and ai_run.STAGE_LABEL[-2] == ("empathy", "Reading for Empathy")


def test_the_run_asks_for_a_window_of_each_pass_side_by_side_and_the_engine_findings_do_not_wait():
    m = PretendModel(tracks=reads_as_entries(RULES), empathy=empathy_reads_as(SAY), delay=0.01, jitter=True); run(ROWS * 2, m, list(T.KEYS))
    ev = m.events; firsts = {k: next(i for i, (kk, w, _t) in enumerate(ev) if kk == k and w == "start") for k in ("reading", "hints", "empathy", "tracks")}
    assert firsts["reading"] < firsts["empathy"] and firsts["empathy"] < firsts["tracks"] and m.peak > 1


def test_with_no_category_the_empathy_pass_counts_as_a_read_of_the_tracks():
    req = request(["empathy"]); req["focus"] = {"categories": [], "questions": [], "none": True}
    from ptb_app import categories as cat
    req["focus_plan"] = cat.plan_focus(req["focus"]); m = model()
    res = pipeline.run(chat(ROWS), req, m, None, None, None)
    assert m.users["empathy"] and not m.users["reading"] and not m.users["tracks"] and emp(res)["reading"] is not None and res["summary"]["engine_used"]["llm_read"] == 0
    for code in ("claude_cli_login", "claude_cli_limit"):
        dead = PretendModel(fail={"empathy": LlmError(code), "tracks": LlmError(code)})
        with pytest.raises(pipeline.AnalysisError) as e: pipeline.run(chat(ROWS), req, dead, None, None, None)
        assert e.value.code == code
    ok = pipeline.run(chat(ROWS), req, PretendModel(fail={"tracks": LlmError("claude_cli_login")}, empathy=empathy_reads_as(SAY)), None, None, None)       # the Empathy pass worked: the run is not an error
    assert emp(ok)["source"] == "ai"


# ---- the model ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_model_chosen_for_the_tracks_reads_the_empathy_windows_and_the_model_of_the_run_reads_the_rest():
    m = Recording(tracks=reads_as_entries(RULES), empathy=empathy_reads_as(SAY)); res = run(ROWS, m, ["conflict", "empathy"])          # the run asks for Haiku
    assert set(m.models["empathy"]) == {"sonnet"} and len(m.models["empathy"]) == 3 and set(m.models["tracks"]) == {"sonnet"} and set(m.models["reading"]) == {"haiku"}
    assert emp(res)["reading"]["model"] == "sonnet" and res["tracks_read"]["model"] == "sonnet"
    chosen = request(["conflict", "empathy"]); chosen["engine"]["tracks_model"] = "haiku"; chosen["engine"]["model"] = "sonnet"
    m2 = Recording(tracks=reads_as_entries(RULES), empathy=empathy_reads_as(SAY)); res2 = pipeline.run(chat(ROWS), chosen, m2, None, None, None)
    assert set(m2.models["empathy"]) == {"haiku"} and set(m2.models["tracks"]) == {"haiku"} and set(m2.models["reading"]) == {"sonnet"} and emp(res2)["reading"]["model_label"] == "Haiku"
    assert emp(res2)["reading"]["agreement"]["models"][0]["id"] == "haiku"


def test_the_local_engine_reads_empathy_with_the_strongest_installed_model(monkeypatch):
    monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:7b", "label": "qwen2.5:7b"}, {"id": "qwen2.5:32b", "label": "qwen2.5:32b"}])
    m = Recording(empathy=empathy_reads_as(SAY)); req = request(["empathy"], engine="ollama"); req["engine"]["model"] = "qwen2.5:7b"
    res = pipeline.run(chat(ROWS), req, m, None, None, None)
    assert set(m.models["empathy"]) == {"qwen2.5:32b"} and emp(res)["reading"]["model"] == "qwen2.5:32b" and emp(res)["reading"]["agreement"]["models"][0]["id"] == "qwen2.5:32b"


# ---- what leaves the computer ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_whole_run_hides_names_and_contact_details_through_the_caller_and_never_sends_a_message_set_aside():
    sent = []

    class Caller:
        last_error = None; calls = 0

        def __init__(self): self.incognito = incognito.build([{"who": "Anna", "text": "hello from Anna"}, {"who": "Piotr", "text": "hello from Piotr"}])

        async def __call__(self, system, user, model, schema):
            self.calls += 1
            if "online empathy" in system: sent.append(callers._outgoing(self, user))
            return json.dumps({"seen": max(int(n) for n in re.findall(r"^\[(\d+)\]", user, re.M)), "r": []}), {"done_reason": "stop"}
    rows = [("Anna", "Piotr, call me on +44 7700 900123 or mail anna.k@example.org"), ("Piotr", "I will kill you, you will regret it tonight."), ("Anna", "Warsaw was cold today."), ("Piotr", "ok")] * 4
    pipeline.run(chat(rows), request(["empathy"]), Caller(), None, None, None)
    text = "\n".join(sent)
    assert sent and "7700" not in text and "anna.k@example.org" not in text and "Anna" not in text and "Piotr" not in text and "Warsaw" in text and "kill you" not in text and "[message withheld]" in text


def test_a_message_set_aside_is_never_tagged_or_quoted_in_a_whole_run():
    threat = "I will kill you, you will regret it tonight."
    rows = [("Sam", "You never listen to me.")] * 5 + [("Alex", threat)] + [("Sam", "I feel like I am failing at this.")] * 4 + [("Alex", "That sounds really hard. I am here if you want to talk.")] * 20
    m = PretendModel(empathy=lambda user: {"seen": 30, "r": [{"n": n, "t": ["distress", "support"]} for n in range(1, 31)]})            # the AI cites message 6 as well, which it was never asked about
    res = run(rows, m, ["empathy"]); blob = json.dumps(emp(res))
    assert "kill you" not in blob and 6 not in emp(res)["marked"] and all(e["n"] != 6 for e in emp(res)["examples"])
    rd = emp(res)["reading"]; assert rd["read"] == 29 and rd["of"] == 29 and all(x["n"] != 6 for x in rd["distress"]["items"])
    assert "Sam" not in blob and "Alex" not in blob


# ---- time and price -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("key, mdl", [("claude_cli", "haiku"), ("anthropic", "claude-haiku-5-5"), ("openai", "gpt-5-mini"), ("ollama", None)])
def test_the_estimate_counts_the_empathy_pass_as_windows_of_30_with_the_model_chosen_for_the_tracks(key, mdl):
    n = 350; calls = math.ceil(estimate.track_reads(n) / 30); secs = estimate.track_call_seconds(key, mdl); par = config.ai_parallel(key)
    a = estimate.for_chat(n, key, mdl, None, 0); b = estimate.for_chat(n, key, mdl, None, 1, None, True)                       # Empathy alone
    assert b["tracks"] == {"ticked": 1, "model": estimate.track_model(key, mdl), "reads": estimate.track_reads(n), "calls": calls, "extra_seconds": int(round(calls * secs / par))}
    for mode in config.MODES:
        assert estimate.seconds(n, key, mdl, mode, None, 1, empathy=True) - estimate.seconds(n, key, mdl, mode) == pytest.approx(calls * secs / par * estimate.OVERHEAD)
        if key != "ollama": assert b["modes"][mode]["cost"]["usd"] > a["modes"][mode]["cost"]["usd"]
    both = estimate.for_chat(n, key, mdl, None, 2, None, True)                                                                  # Empathy and one other track: two passes
    assert both["tracks"]["calls"] == 2 * calls and both["tracks"]["extra_seconds"] == int(round(2 * calls * secs / par)) and both["tracks"]["ticked"] == 2


def test_without_empathy_the_estimate_is_what_it_was_and_the_word_rules_cost_nothing_for_it():
    for key, mdl in (("claude_cli", "haiku"), ("ollama", None)):
        assert estimate.for_chat(350, key, mdl, None, 3) == estimate.for_chat(350, key, mdl, None, 3, None, False)
        assert estimate.seconds(350, key, mdl, "screening", None, 3, empathy=False) == estimate.seconds(350, key, mdl, "screening", None, 3)
    assert estimate.empathy_calls(350, "rules", True) == 0 and estimate.empathy_chars(350, "rules", True) == 0 and estimate.empathy_calls(0, "claude_cli", True) == 0
    assert "tracks" not in estimate.for_chat(350, "claude_cli", "haiku", None, 0, None, False)


def test_with_no_category_the_estimate_is_the_empathy_pass_only():
    one = estimate.seconds(350, "claude_cli", "haiku", "screening", None, 1, categories=False, empathy=True); calls = math.ceil(estimate.track_reads(350) / 30)
    assert one == pytest.approx(estimate.FIXED_S + estimate.PER_MESSAGE_S * 350 + calls * estimate.track_call_seconds("claude_cli", "haiku") / config.ai_parallel("claude_cli") * estimate.OVERHEAD)


def test_the_characters_of_the_estimate_are_within_a_quarter_of_what_the_empathy_windows_send():
    for n in (60, 200):
        p = [{"i": i + 1, "speaker": "S", "label": "P1" if i % 2 else "P2", "text": (f"m{i:04d} " + "word " * 40)[:90], "hand": False, "contact": False, "pasted": False, "block": False} for i in range(n)]
        sent = sum(len(E.system_prompt()) + len(E.user_prompt([(p[k]["i"], p[k]["label"], hints.shown_line(p[k])) for k in w["shown"]], p[w["read"][0]]["i"], p[w["read"][-1]]["i"])) for w in E.make_windows(p))
        assert 0.8 <= estimate.empathy_chars(n, "claude_cli", True) / sent <= 1.25, (n, sent)
    assert abs(estimate.EMPATHY_CHARS_BASE - (len(E.system_prompt()) + 480)) < 300


def test_the_estimate_route_counts_empathy_and_the_estimate_stored_with_a_job_is_the_same(client, monkeypatch):
    up = client.post("/api/demo").json()["upload_id"]; base = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "engine": {"key": "claude_cli", "model": "haiku"}}
    a = client.post("/api/estimate", json={**base, "tracks": ["conflict"]}).json(); b = client.post("/api/estimate", json={**base, "tracks": ["conflict", "empathy"]}).json()
    assert b["tracks"]["ticked"] == 2 and b["tracks"]["calls"] == 2 * a["tracks"]["calls"] and b["modes"]["screening"]["seconds"] > a["modes"]["screening"]["seconds"] and b["modes"]["screening"]["cost"]["usd"] > a["modes"]["screening"]["cost"]["usd"]
    from conftest import analyse_body, wait_job
    from test_tracks_ai import api_chat, CHAT
    m = model(); monkeypatch.setattr(config, "claude_cli_path", lambda: "/x/claude"); monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: m if key != "rules" else None)
    up = api_chat(client, CHAT); eng = {"key": "claude_cli", "model": "haiku", "mode": "screening", "consent_cloud": True}
    asked = client.post("/api/estimate", json={"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "engine": eng, "tracks": ["empathy"]}).json()["modes"]["screening"]["seconds"]
    j = wait_job(client, client.post("/api/analyse", json=analyse_body(up, engine=eng, tracks=["empathy"])).json()["job_id"]); assert j["state"] == "done", j
    assert j["estimate_seconds"] == asked and j["result"]["tracks"][0]["reading"]["read"] > 0 and m.users["empathy"] and not m.users["tracks"]


def test_a_result_with_a_reading_is_the_same_whatever_the_order_the_tracks_were_ticked():
    a = run(ROWS, model(), ["empathy", "conflict"]); b = run(ROWS, model(), ["conflict", "empathy"])
    assert [t["key"] for t in a["tracks"]] == [t["key"] for t in b["tracks"]] == ["conflict", "empathy"] and a["tracks"] == b["tracks"]
