"""The OpenAI engine (a fake network: no real call), the price of a run, and the engine list. Made-up text only."""
from __future__ import annotations

import asyncio
import json
import os
import tempfile

import httpx
import pytest
from fastapi.testclient import TestClient

from ptb_app import callers, config, estimate, main, secrets_mem


def run(coro): return asyncio.run(coro)


def test_openai_caller_sends_the_key_and_reads_the_answer(monkeypatch):
    seen = {}

    def handler(req: httpx.Request):
        seen["auth"] = req.headers.get("authorization"); seen["body"] = json.loads(req.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "{\"ok\": true}"}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 11, "completion_tokens": 3}})
    monkeypatch.setattr(callers, "_TRANSPORT", httpx.MockTransport(handler)); secrets_mem.set_key("sk-test-1234", "openai")
    c = callers.make_caller("openai")
    text, meta = run(c("system words", "user words Call 0412345678", "gpt-5-mini", {"type": "object"}))
    assert json.loads(text) == {"ok": True} and meta["prompt_tokens"] == 11 and meta["eval_tokens"] == 3
    assert seen["auth"] == "Bearer sk-test-1234" and seen["body"]["model"] == "gpt-5-mini"
    assert "0412345678" not in json.dumps(seen["body"])                                  # contact details are hidden before anything leaves
    secrets_mem.clear_key("openai")


@pytest.mark.parametrize("status,body,code", [(401, {"error": {"code": "invalid_api_key"}}, "openai_key_rejected"), (429, {"error": {"code": "rate_limit_exceeded"}}, "openai_rate_limited"),
                                              (429, {"error": {"code": "insufficient_quota"}}, "openai_billing"), (404, {"error": {"code": "model_not_found"}}, "openai_model_not_found"), (503, {}, "openai_overloaded")])
def test_openai_errors_have_plain_codes(monkeypatch, status, body, code):
    monkeypatch.setattr(callers, "_TRANSPORT", httpx.MockTransport(lambda r: httpx.Response(status, json=body))); secrets_mem.set_key("sk-test-1234", "openai")
    with pytest.raises(callers.LlmError) as e: run(callers.make_caller("openai")("s", "u", "gpt-5-mini", None))
    assert e.value.code == code and callers.plain(code)
    secrets_mem.clear_key("openai")


def test_the_two_keys_do_not_mix():
    secrets_mem.clear_key("anthropic"); secrets_mem.clear_key("openai"); secrets_mem.set_key("sk-a-1234567", "anthropic")
    assert secrets_mem.has_key("anthropic") and not secrets_mem.has_key("openai")
    secrets_mem.clear_key("anthropic")


def test_the_price_of_a_run_grows_with_the_chat_and_the_depth_and_follows_the_model():
    c = lambda n, k, m, mode: estimate.cost(n, k, m, mode)["usd"]
    assert c(100, "anthropic", "claude-haiku-5-5", "screening") < c(1000, "anthropic", "claude-haiku-5-5", "screening") < c(1000, "anthropic", "claude-haiku-5-5", "in_depth")
    assert c(350, "anthropic", "claude-sonnet-5-5", "screening") > 5 * c(350, "anthropic", "claude-haiku-5-5", "screening")
    assert c(350, "openai", "gpt-5", "screening") > c(350, "openai", "gpt-5-mini", "screening")
    assert estimate.cost(350, "ollama", None, "screening") == {"usd": 0.0, "text": "free, on this computer"} and estimate.cost(350, "rules", None, "screening") is None


def test_options_show_the_engines_the_models_and_the_prices():
    os.environ["PTB_DATA_DIR"] = tempfile.mkdtemp()
    with TestClient(main.create_app()) as cl:
        o = cl.get("/api/options").json()
        engines = {e["key"]: e for e in o["engines"]}
        assert engines["ollama"]["label"] == "Felixa PTB engine" and {"anthropic", "openai", "claude_cli"} <= set(engines)
        assert not engines["anthropic"]["hidden"] and not engines["openai"]["hidden"]
        assert [m["id"] for m in engines["openai"]["models"]] == [m for m, _ in config.OPENAI_MODELS]
        for k in ("claude_cli", "anthropic", "openai"):
            for mode in engines[k]["modes"]:
                assert mode["cost_points"] and all(len(p) == 2 for pts in mode["cost_points"].values() for p in pts)
        assert "Testing only" not in json.dumps(o) and "testing only" not in json.dumps(o)


def test_openai_needs_the_tick_and_a_key():
    os.environ["PTB_DATA_DIR"] = tempfile.mkdtemp(); secrets_mem.clear_key("openai")
    with TestClient(main.create_app()) as cl:
        up = cl.post("/api/demo", json={}).json()["upload_id"]
        body = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced", "engine": {"key": "openai"}, "context": {"key": "general", "areas": []}}
        assert cl.post("/api/analyse", json=body).json()["code"] == "consent_required"
        body["engine"]["consent_cloud"] = True
        assert cl.post("/api/analyse", json=body).json()["code"] == "no_key"
        assert cl.put("/api/openai-key", json={"key": "sk-test-1234"}).status_code == 200
        r = cl.post("/api/analyse", json=body)
        assert r.status_code == 200 and "job_id" in r.json()
        cl.delete("/api/openai-key"); cl.delete(f"/api/jobs/{r.json()['job_id']}")
