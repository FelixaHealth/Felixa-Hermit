import json
from starlette.testclient import TestClient
from conftest import wait_job
from ptb_app import callers, predict_ai


def test_only_reasons_that_point_at_real_messages_and_make_no_promise_are_kept():
    items = [{"card": "escalation", "text": "Replies get sharper from message 12.", "messages": [12, 99]},
             {"card": "escalation", "text": "It will certainly get worse.", "messages": [12]},
             {"card": "conflict", "text": "A 70% chance of a fight.", "messages": [12]},
             {"card": "conflict", "text": "No real message here.", "messages": [500]},
             {"card": "bogus", "text": "Wrong card.", "messages": [12]},
             {"card": "healthy", "text": "Thanks appear again.", "messages": [14, 14]},
             {"card": "empathy", "text": " ".join(["word"] * 30), "messages": [12]}]
    got = predict_ai.verify(items, [10, 11, 12, 13, 14])
    assert got == [{"card": "escalation", "text": "Replies get sharper from message 12.", "messages": [12]}, {"card": "healthy", "text": "Thanks appear again.", "messages": [14]}]
    assert len(predict_ai.verify([{"card": "escalation", "text": f"Reason {i}.", "messages": [12]} for i in range(9)], [12])) == 3


class Pretend:
    def __init__(self): self.user = ""
    def cancel(self): pass
    async def __call__(self, system, user, model, schema):
        self.user = user
        return json.dumps({"reasons": [{"card": "escalation", "text": "Replies get sharper.", "messages": [30]}, {"card": "healthy", "text": "Invented.", "messages": [9999]}]}), {"done_reason": "stop"}


def test_the_route_needs_the_tick_for_claude_and_returns_only_verified_reasons(client, monkeypatch):
    client = TestClient(client.app, client=("127.0.0.1", 50000))
    up = client.post("/api/demo?chat=gaming").json()
    body = {"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": {"key": "rules"}, "context": {"key": "workplace", "areas": []}, "tracks": ["escalation"]}
    job = client.post("/api/analyse", json=body).json()["job_id"]; wait_job(client, job)
    url = f"/api/jobs/{job}/predict/reasons"
    monkeypatch.setattr(callers, "claude_cli_available", lambda: False)
    assert client.post(url, json={"model": "haiku", "engine": "claude_cli", "consent": True}).status_code == 400
    monkeypatch.setattr(callers, "claude_cli_available", lambda: True)
    pretend = Pretend(); monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: pretend)
    assert client.post(url, json={"model": "haiku", "engine": "claude_cli"}).status_code == 400
    r = client.post(url, json={"model": "haiku", "engine": "claude_cli", "consent": True, "forecast": {"escalation": {"label": "Likely to rise", "p": 0.62}}})
    assert r.status_code == 200, r.text
    assert r.json()["reasons"] == [{"card": "escalation", "text": "Replies get sharper.", "messages": [30]}]
    assert "Likely to rise" in pretend.user and "0.62" not in pretend.user
    assert client.post("/api/jobs/nope/predict/reasons", json={"model": "x"}).status_code == 404
