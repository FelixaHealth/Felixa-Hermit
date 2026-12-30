"""The Hermit AI reading as a route (POST/GET/DELETE /api/jobs/{id}/hermit/read): the Claude login is the default and needs the tick; the result says what was not read. A pretend model only."""
import time
from conftest import wait_job
from test_hermit_reader import Fake
import pytest
from ptb_app import callers, secrets_mem


class Pretend(Fake):
    def cancel(self): pass


def make_job(client):
    up = client.post("/api/demo?chat=gaming").json()
    body = {"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": {"key": "rules"}, "context": {"key": "workplace", "areas": []}, "tracks": []}
    job = client.post("/api/analyse", json=body).json()["job_id"]; wait_job(client, job); return job


def finish(client, job):
    for _ in range(200):
        s = client.get(f"/api/jobs/{job}/hermit/read").json()
        if s["state"] != "running": return s
        time.sleep(0.05)
    raise AssertionError("still running")


def test_the_claude_login_needs_the_tick_and_the_command(client, monkeypatch):
    assert client.post("/api/jobs/nope/hermit/read", json={}).status_code == 404
    job = make_job(client)
    monkeypatch.setattr(callers, "claude_cli_available", lambda: False)
    assert client.post(f"/api/jobs/{job}/hermit/read", json={"consent": True}).status_code == 400
    monkeypatch.setattr(callers, "claude_cli_available", lambda: True)
    r = client.post(f"/api/jobs/{job}/hermit/read", json={}); assert r.status_code == 400 and "consent_required" in r.text          # the default engine is the Claude login: no tick, no call
    assert client.post(f"/api/jobs/{job}/hermit/read", json={"consent": True, "model": "nope"}).status_code == 422
    assert client.get(f"/api/jobs/{job}/hermit/read").status_code == 404


def test_a_reading_with_the_tick_reads_every_message_and_says_nothing_was_missed(client, monkeypatch):
    f = Pretend(); monkeypatch.setattr(callers, "claude_cli_available", lambda: True); monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: f)
    job = make_job(client)
    assert client.post(f"/api/jobs/{job}/hermit/read", json={"consent": True}).status_code == 200
    s = finish(client, job); assert s["state"] == "done" and s["total"] >= 3 and s["done"] == s["total"]
    res = s["result"]; hr = res["high_risk"]
    assert hr["complete"] and hr["notice"] is None and hr["not_read"] == [] and res["not_read"] == {"cues": [], "escalation": [], "toxic": [], "dem": [], "high_risk": []}
    assert res["status_counts"]["cues"]["ok"] == res["messages"] and res["info"]["engine"] == "claude_cli"
    assert client.post(f"/api/jobs/{job}/hermit/read", json={"consent": True}).status_code == 200          # a second start after the first one ended is allowed


def test_a_high_risk_failure_is_said_in_the_result(client, monkeypatch):
    f = Pretend(coercion=lambda c, u: callers.LlmError("claude_cli_timeout")); monkeypatch.setattr(callers, "claude_cli_available", lambda: True); monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: f)
    job = make_job(client); client.post(f"/api/jobs/{job}/hermit/read", json={"consent": True}); res = finish(client, job)["result"]
    assert not res["high_risk"]["complete"] and res["high_risk"]["not_read"] and "could not read" in res["high_risk"]["notice"] and res["status_counts"]["cues"]["ok"] == res["messages"]


def test_the_local_model_needs_no_tick_and_a_reading_can_be_stopped(client, monkeypatch):
    f = Pretend(); monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:14b", "label": "q"}]); monkeypatch.setattr(callers, "OllamaCaller", lambda **kw: f)
    job = make_job(client)
    r = client.post(f"/api/jobs/{job}/hermit/read", json={"engine": "ollama"}); assert r.status_code == 200 and r.json()["model"] == "qwen2.5:14b"
    assert finish(client, job)["state"] == "done" and client.delete(f"/api/jobs/{job}/hermit/read").json() == {"ok": True}


def analyse(client, engine, tracks=()):
    up = client.post("/api/demo?chat=gaming").json()
    body = {"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": engine, "context": {"key": "workplace", "areas": []}, "tracks": list(tracks)}
    return client.post("/api/analyse", json=body)


def test_the_hermit_engine_option_runs_the_whole_analysis_with_the_hermit_reader(client, monkeypatch):
    from ptb_app.engine import ptb_cues
    cue = ptb_cues.cue_ids()[0]
    def cues(c, u):
        import re; return {"seen": max(int(x) for x in re.findall(r"^>>(\d+)\.", u, re.M)), "r": [{"n": 1, "c": [{"id": cue, "k": 2, "p": 3}]}]}
    f = Pretend(cues=cues); monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:14b", "label": "q"}]); monkeypatch.setattr(callers, "OllamaCaller", lambda **kw: f); monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: f)
    r = analyse(client, {"key": "ollama", "model": "qwen2.5:14b", "reader": "hermit"}); assert r.status_code == 200, r.text
    job = r.json()["job_id"]; wait_job(client, job); res = client.get(f"/api/jobs/{job}").json()
    assert res["state"] == "done", res
    out = res["result"]; h = out["hermit"]
    assert not any("Felixa set them aside" in n for n in out["summary"]["notes"]) and h["high_risk"]["complete"] and h["notice"] is None and h["not_read"] == {"cues": [], "escalation": [], "toxic": [], "dem": [], "high_risk": []} and any("Hermit AI reader read every message" in n for n in out["summary"]["notes"])
    assert f.n["cues"] >= 1 and f.n["escalation"] >= 1 and f.n["coercion"] >= 1 and f.n["hate"] >= 1 and f.n["toxic"] >= 1 and f.n["dem"] >= 1 and h["tem"] is not None           # all layers ran and TEM was fed


def test_the_hermit_option_is_refused_for_the_word_rules_and_needs_the_consent_tick_for_an_api_engine(client):
    assert analyse(client, {"key": "rules", "reader": "hermit"}).status_code == 400
    r = analyse(client, {"key": "anthropic", "reader": "hermit"}); assert r.status_code == 400 and "consent_required" in r.text


@pytest.mark.parametrize("key,model", [("anthropic", "claude-haiku-5-5"), ("openai", "gpt-5-mini")])
def test_an_api_engine_reads_with_the_hermit_reader_and_says_how_many_tokens_it_used(client, monkeypatch, key, model):
    f = Pretend(); f.tokens_in, f.tokens_out, f.calls = 1200, 340, 7; monkeypatch.setattr(callers, "make_caller", lambda k, chat=False: f); monkeypatch.setattr(secrets_mem, "has_key", lambda which="anthropic": True)
    r = analyse(client, {"key": key, "consent_cloud": True, "reader": "hermit"}); assert r.status_code == 200, r.text
    job = r.json()["job_id"]; wait_job(client, job); j = client.get(f"/api/jobs/{job}").json()
    assert j["state"] == "done" and j["result"]["hermit"]["not_read"]["cues"] == [] and j["usage"] == {"model": model, "calls": f.calls, "tokens_in": 1200, "tokens_out": 340}


def test_fem_reads_the_escalation_candidates_hermit_proposed_and_says_when_the_reader_failed(client, monkeypatch):
    monkeypatch.setenv("PTB_ESCALATION_ENGINE", "fem")
    import re
    def esc(c, u):
        nums = [int(x) for x in re.findall(r"^\[(\d+)\]", u, re.M)]; lo, hi = [int(x) for x in re.search(r"from \[(\d+)\] to \[(\d+)\]", u).groups()]; rng = [n for n in nums if lo <= n <= hi]
        return {"seen": max(rng), "r": [{"n": n, "e": [{"c": "ESC-02", "i": 2, "to": "P1", "s": "endorsed"}] if n == rng[1] else []} for n in rng]}
    f = Pretend(escalation=esc); monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:14b", "label": "q"}]); monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: f)
    job = analyse(client, {"key": "ollama", "model": "qwen2.5:14b", "reader": "hermit"}, ["escalation"]).json()["job_id"]; wait_job(client, job); out = client.get(f"/api/jobs/{job}").json()["result"]
    assert out["fem"]["reader"]["reader"] == "hermit" and out["fem"]["reader"]["messages_read"] > 0 and not out["fem"].get("reader_failed")
    f = Pretend(escalation=lambda c, u: callers.LlmError("claude_cli_error")); monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: f)
    job = analyse(client, {"key": "ollama", "model": "qwen2.5:14b", "reader": "hermit"}, ["escalation"]).json()["job_id"]; wait_job(client, job); out = client.get(f"/api/jobs/{job}").json()["result"]
    assert out["fem"].get("reader_failed") and out["hermit"]["not_read"]["escalation"]


def test_dem_describes_the_falls_from_the_hermit_fed_fem_and_tem(client, monkeypatch):
    monkeypatch.setenv("PTB_ESCALATION_ENGINE", "fem")
    f = Pretend(); monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:14b", "label": "q"}]); monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: f)
    job = analyse(client, {"key": "ollama", "model": "qwen2.5:14b", "reader": "hermit"}, ["escalation"]).json()["job_id"]; wait_job(client, job); out = client.get(f"/api/jobs/{job}").json()["result"]
    assert out["dem"]["status"] in ("read", "not_read") and out["dem"]["version"].startswith("0.2.0") and out["dem"].get("rungs_read") is True and all(e["resolved"] == "no" for e in out["dem"]["exchanges"])


def test_the_hermit_high_risk_and_toxic_matches_join_the_safety_list_and_say_what_was_not_read(client, monkeypatch):
    co = lambda c, u: {"seen": 99, "items": [{"n": 1, "act": "harm_threat", "target": "P2", "stance": "endorsed", "quote": "x"}]}
    f = Pretend(); monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:14b", "label": "q"}]); monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: f)
    job = analyse(client, {"key": "ollama", "model": "qwen2.5:14b", "reader": "hermit"}).json()["job_id"]; wait_job(client, job); out = client.get(f"/api/jobs/{job}").json()["result"]
    s = out["safety"]; assert s["hermit_notice"] is None and s["hermit_not_read"] == [] and s["tem"] is not None and s["summary"]["matches"] == len(s["matches"])
    f = Pretend(coercion=lambda c, u: callers.LlmError("claude_cli_timeout"))
    monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: f)
    job = analyse(client, {"key": "ollama", "model": "qwen2.5:14b", "reader": "hermit"}).json()["job_id"]; wait_job(client, job); s = client.get(f"/api/jobs/{job}").json()["result"]["safety"]
    assert s["hermit_not_read"] and "could not read" in s["hermit_notice"] and s["hermit_notice"] in s["limits"]


def test_teaching_examples_are_kept_only_when_asked_and_saved_in_a_separate_step(client, monkeypatch, tmp_path):
    from ptb_app import review_store
    monkeypatch.setattr(review_store, "exports_dir", lambda: tmp_path)
    f = Pretend(); monkeypatch.setattr(callers, "claude_cli_available", lambda: True); monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: f)
    job = make_job(client)
    client.post(f"/api/jobs/{job}/hermit/read", json={"consent": True}); s = finish(client, job)
    assert "teach_count" not in s and client.post(f"/api/jobs/{job}/hermit/teach").status_code == 404          # off by default: nothing kept, nothing to save
    client.post(f"/api/jobs/{job}/hermit/read", json={"consent": True, "teach": True}); s = finish(client, job)
    assert s["teach_count"] > 0 and not list(tmp_path.iterdir())                                                # held in memory, not written yet
    r = client.post(f"/api/jobs/{job}/hermit/teach").json(); assert r["ok"] and r["count"] == s["teach_count"]
    assert len(list(tmp_path.rglob("hermit_teacher.jsonl"))) == 1 and client.get(f"/api/jobs/{job}/hermit/read").json()["teach_count"] == 0


def test_a_light_reading_leaves_the_high_risk_layer_out(client, monkeypatch):
    f = Pretend(); monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:14b", "label": "q"}]); monkeypatch.setattr(callers, "OllamaCaller", lambda **kw: f); monkeypatch.setattr(callers, "make_caller", lambda key, **kw: f)
    up = client.post("/api/demo?chat=gaming").json()
    body = {"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced", "engine": {"key": "ollama", "model": "qwen2.5:14b", "reader": "hermit"}, "context": {"key": "workplace", "areas": []}, "light": True}
    r = client.post("/api/analyse", json=body); assert r.status_code == 200, r.text
    job = r.json()["job_id"]; wait_job(client, job); res = client.get(f"/api/jobs/{job}").json()
    assert res["state"] == "done", res
    assert f.n.get("cues", 0) >= 1 and f.n.get("escalation", 0) >= 1, f.n
    assert not f.n.get("hate") and not f.n.get("toxic") and not f.n.get("dem"), f.n


def test_a_job_tells_which_reader_reads_it(client, monkeypatch):
    f = Pretend(); monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:14b", "label": "q"}]); monkeypatch.setattr(callers, "OllamaCaller", lambda **kw: f); monkeypatch.setattr(callers, "make_caller", lambda key, **kw: f)
    up = client.post("/api/demo?chat=gaming").json()
    body = {"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced", "engine": {"key": "ollama", "model": "qwen2.5:14b", "reader": "hermit"}, "context": {"key": "workplace", "areas": []}}
    job = client.post("/api/analyse", json=body).json()["job_id"]; wait_job(client, job)
    assert client.get(f"/api/jobs/{job}").json()["reader"] == {"key": "ollama", "model": "qwen2.5:14b"}


def test_the_promised_time_follows_the_measured_speed_and_a_finished_run_is_timed(client, monkeypatch):
    from ptb_app import speed
    f = Pretend(); monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:14b", "label": "q"}]); monkeypatch.setattr(callers, "OllamaCaller", lambda **kw: f); monkeypatch.setattr(callers, "make_caller", lambda key, **kw: f)
    up = client.post("/api/demo?chat=gaming").json()
    body = {"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced", "engine": {"key": "ollama", "model": "qwen2.5:14b", "reader": "hermit"}, "context": {"key": "workplace", "areas": []}}
    monkeypatch.setattr(speed, "factor", lambda k, light=False: 1.0)
    j1 = client.post("/api/analyse", json=body).json()["job_id"]; wait_job(client, j1); base = client.get(f"/api/jobs/{j1}").json()["estimate_seconds"]
    seen = []; monkeypatch.setattr(speed, "factor", lambda k, light=False: 3.0); monkeypatch.setattr(speed, "record", lambda *a: seen.append(a))
    j2 = client.post("/api/analyse", json=body).json()["job_id"]; wait_job(client, j2); r = client.get(f"/api/jobs/{j2}").json()
    assert abs(r["estimate_seconds"] - 3 * base) <= 3 and len(seen) == 1 and seen[0][0] == "ollama" and seen[0][1] is False


def test_a_mood_run_says_when_the_mood_pass_could_not_read(client, monkeypatch):
    f = Pretend(); monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:14b", "label": "q"}]); monkeypatch.setattr(callers, "OllamaCaller", lambda **kw: f); monkeypatch.setattr(callers, "make_caller", lambda key, **kw: f)
    from ptb_app import mood_ai
    async def boom(*a, **k): raise RuntimeError("down")
    monkeypatch.setattr(mood_ai, "read", boom)
    up = client.post("/api/demo?chat=gaming").json()
    body = {"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced", "engine": {"key": "ollama", "model": "qwen2.5:14b", "reader": "hermit"}, "context": {"key": "workplace", "areas": []}, "mood": True}
    job = client.post("/api/analyse", json=body).json()["job_id"]; wait_job(client, job); res = client.get(f"/api/jobs/{job}").json()
    assert res["state"] == "done" and res["result"]["mood"]["status"] == "unavailable"
    body.pop("mood"); job = client.post("/api/analyse", json=body).json()["job_id"]; wait_job(client, job)
    assert "mood" not in client.get(f"/api/jobs/{job}").json()["result"]
