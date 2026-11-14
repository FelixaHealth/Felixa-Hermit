"""Ollama and Anthropic with the HTTP layer mocked: no real network is used."""
import json, re
import httpx
import pytest
from conftest import analyse_body, wait_job

from ptb_app import callers, secrets_mem

LINE = re.compile(r"^>>(\d+)\. [A-Z]: (.*)$", re.M)
SECRET = "sk-ant-api03-SECRET-KEY-VALUE-000"


def reading(user: str) -> str:
    """A pretend model: marks 'Whatever' as a resentful agreement in every labelled turn."""
    turns = [(int(n), t) for n, t in LINE.findall(user)]
    r = [{"n": n, "c": [{"id": "pas.resentful_agree", "k": 2, "p": 3}]} for n, t in turns if "whatever" in t.lower()]
    return json.dumps({"seen": max((n for n, _ in turns), default=0), "r": r})


class Net:
    def __init__(self, ollama=True, anthropic_status=200, tags=None):
        self.requests: list[httpx.Request] = []; self.ollama = ollama; self.status = anthropic_status

    def handler(self, req: httpx.Request) -> httpx.Response:
        self.requests.append(req); body = json.loads(req.content) if req.content else {}
        if req.url.host == "127.0.0.1" and req.url.path == "/api/chat":
            if not self.ollama: raise httpx.ConnectError("down")
            return httpx.Response(200, json={"message": {"role": "assistant", "content": reading(body["messages"][1]["content"])}, "done_reason": "stop", "prompt_eval_count": 10, "eval_count": 5})
        if req.url.host == "api.anthropic.com":
            if self.status != 200: return httpx.Response(self.status, json={"type": "error", "error": {"type": {401: "authentication_error", 429: "rate_limit_error", 404: "not_found_error", 529: "overloaded_error"}.get(self.status, "api_error"), "message": "x"}})
            txt = reading(body["messages"][0]["content"])
            return httpx.Response(200, json={"content": [{"type": "text", "text": "```json\n" + txt + "\n```"}], "stop_reason": "end_turn", "usage": {"input_tokens": 9, "output_tokens": 4}})
        return httpx.Response(500)


@pytest.fixture()
def net(monkeypatch):
    n = Net(); monkeypatch.setattr(callers, "_TRANSPORT", httpx.MockTransport(n.handler)); return n


def demo(client): return client.post("/api/demo").json()["upload_id"]


def test_ollama_run_reports_llm_read_and_uses_local_chat_only(client, net, monkeypatch):
    monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:7b", "label": "qwen2.5:7b"}])
    r = client.post("/api/analyse", json=analyse_body(demo(client), engine={"key": "ollama"}, sensitivity="sensitive")); assert r.status_code == 200
    j = wait_job(client, r.json()["job_id"]); assert j["state"] == "done", j
    s = j["result"]["summary"]
    assert s["engine_used"]["key"] == "ollama" and s["engine_used"]["model"] == "qwen2.5:7b" and s["engine_used"]["llm_read"] > 0
    assert not any("local model was not used" in n for n in s["notes"])
    assert net.requests and all(q.url.host == "127.0.0.1" and q.url.port is None or q.url.port == 11434 for q in net.requests)
    p = json.loads(net.requests[0].content); assert p["format"] == "json" and p["options"]["temperature"] == 0 and p["stream"] is False
    assert not any("watch your back" in json.dumps(json.loads(q.content)) for q in net.requests)
    assert j["result"]["flags"]


def test_ollama_model_read_changes_the_cues(client, net, monkeypatch):
    monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:7b", "label": "qwen2.5:7b"}])
    up = demo(client)
    base = wait_job(client, client.post("/api/analyse", json=analyse_body(up, sensitivity="sensitive")).json()["job_id"])["result"]
    ll = wait_job(client, client.post("/api/analyse", json=analyse_body(up, engine={"key": "ollama", "model": "qwen2.5:7b"}, sensitivity="sensitive")).json()["job_id"])["result"]
    assert base["flags"] != ll["flags"] or base["summary"]["engine_used"] != ll["summary"]["engine_used"]
    assert ll["summary"]["engine_used"]["llm_read"] <= 400


def test_ollama_unavailable_and_missing_model_are_clear_400s(client, monkeypatch):
    up = demo(client)
    r = client.post("/api/analyse", json=analyse_body(up, engine={"key": "ollama"}))
    assert r.status_code == 400 and r.json()["code"] == "ollama_unavailable"
    monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "llama3:8b", "label": "llama3:8b"}])
    r = client.post("/api/analyse", json=analyse_body(up, engine={"key": "ollama", "model": "nope:1b"}))
    assert r.status_code == 400 and r.json()["code"] == "model_not_found"


def test_ollama_goes_down_during_run_falls_back_to_rules_with_note_or_error(client, net, monkeypatch):
    monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:7b", "label": "qwen2.5:7b"}]); net.ollama = False
    j = wait_job(client, client.post("/api/analyse", json=analyse_body(demo(client), engine={"key": "ollama"})).json()["job_id"])
    assert j["state"] == "error" and j["error"]["code"] == "ollama_unreachable" and "could not be reached" in j["error"]["message"]


def test_ollama_remote_url_refused(monkeypatch):
    monkeypatch.setenv("OLLAMA_URL", "http://192.168.1.50:11434"); monkeypatch.delenv("PTB_ALLOW_REMOTE_OLLAMA", raising=False)
    with pytest.raises(callers.LlmError): callers.ollama_base()
    assert callers.ollama_models() is None


def test_anthropic_requires_consent_then_key(client, net):
    up = demo(client)
    r = client.post("/api/analyse", json=analyse_body(up, engine={"key": "anthropic"})); assert r.status_code == 400 and r.json()["code"] == "consent_required"
    r = client.post("/api/analyse", json=analyse_body(up, engine={"key": "anthropic", "consent_cloud": False})); assert r.json()["code"] == "consent_required"
    r = client.post("/api/analyse", json=analyse_body(up, engine={"key": "anthropic", "consent_cloud": True})); assert r.status_code == 400 and r.json()["code"] == "no_key"
    assert not net.requests


def test_anthropic_run_headers_model_and_no_key_leak(client, net, caplog):
    client.put("/api/anthropic-key", json={"key": SECRET}); up = demo(client)
    r = client.post("/api/analyse", json=analyse_body(up, engine={"key": "anthropic", "consent_cloud": True}, sensitivity="sensitive"))
    j = wait_job(client, r.json()["job_id"]); assert j["state"] == "done", j
    s = j["result"]["summary"]; assert s["engine_used"]["key"] == "anthropic" and s["engine_used"]["model"] == "claude-haiku-5-5" and s["engine_used"]["llm_read"] > 0
    q = net.requests[0]; assert str(q.url) == "https://api.anthropic.com/v1/messages" and q.headers["x-api-key"] == SECRET and q.headers["anthropic-version"] == "2023-06-01"
    b = json.loads(q.content); assert b["model"] == "claude-haiku-5-5" and 0 < b["max_tokens"] <= 2048 and "JSON" in b["system"]
    assert SECRET not in json.dumps(j) and SECRET not in caplog.text and SECRET not in client.get("/api/options").text
    r = client.post("/api/analyse", json=analyse_body(up, engine={"key": "anthropic", "model": "claude-sonnet-5-5", "consent_cloud": True}))
    wait_job(client, r.json()["job_id"]); assert json.loads(net.requests[-1].content)["model"] == "claude-sonnet-5-5"
    assert not any("watch your back" in json.dumps(json.loads(x.content)) for x in net.requests)


def test_anthropic_key_from_environment(client, net, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", SECRET)
    assert next(e for e in client.get("/api/options").json()["engines"] if e["key"] == "anthropic")["available"] is True
    j = wait_job(client, client.post("/api/analyse", json=analyse_body(demo(client), engine={"key": "anthropic", "consent_cloud": True})).json()["job_id"]); assert j["state"] == "done"


@pytest.mark.parametrize("status,code", [(401, "anthropic_key_rejected"), (429, "anthropic_rate_limited"), (404, "anthropic_model_not_found"), (529, "anthropic_overloaded")])
def test_anthropic_errors_become_plain_messages(client, net, status, code):
    net.status = status; client.put("/api/anthropic-key", json={"key": SECRET})
    j = wait_job(client, client.post("/api/analyse", json=analyse_body(demo(client), engine={"key": "anthropic", "consent_cloud": True})).json()["job_id"])
    assert j["state"] == "error" and j["error"]["code"] == code and j["error"]["message"] == callers.PLAIN[code] and SECRET not in json.dumps(j)


def test_anthropic_unreachable(client, monkeypatch):
    def boom(req): raise httpx.ConnectError("no")
    monkeypatch.setattr(callers, "_TRANSPORT", httpx.MockTransport(boom)); client.put("/api/anthropic-key", json={"key": SECRET})
    j = wait_job(client, client.post("/api/analyse", json=analyse_body(demo(client), engine={"key": "anthropic", "consent_cloud": True})).json()["job_id"])
    assert j["state"] == "error" and j["error"]["code"] == "anthropic_unreachable"


def test_clean_json_text():
    assert callers._clean_json_text('```json\n{"a": 1}\n```') == '{"a": 1}'
    assert callers._clean_json_text('Here you go: {"a": 1} thanks') == '{"a": 1}'
    assert callers._clean_json_text('{"a": 1}') == '{"a": 1}'


def test_window_plan_caps_the_model_work():
    from ptb_app import pipeline
    msgs = [{"n": i, "who": "AB"[i % 2], "text": "You always do this. You never listen.", "t": None} for i in range(1, 1001)]
    prepared = pipeline.prepare(msgs); chosen = pipeline.select_for_model(prepared, 400)
    assert chosen == sorted(chosen) and 0 < len(chosen) <= 400
