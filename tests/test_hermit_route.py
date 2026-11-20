"""The Hermit AI reading as a route (POST/GET/DELETE /api/jobs/{id}/hermit/read): the Claude login is the default and needs the tick; the result says what was not read. A pretend model only."""
import time
from conftest import wait_job
from test_hermit_reader import Fake
from ptb_app import callers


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
    assert hr["complete"] and hr["notice"] is None and hr["not_read"] == [] and res["not_read"] == {"cues": [], "escalation": [], "high_risk": []}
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
