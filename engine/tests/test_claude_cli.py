"""The keyless Claude engine (testing only). The process is faked: no real `claude` is started, except in the one smoke test that needs PTB_RUN_CLAUDE_SMOKE=1."""
import asyncio, json, os, shutil, subprocess, threading, time
import pytest
from conftest import analyse_body, wait_job, engine
from test_engines_mocked import reading

from ptb_app import callers, config


class FakeProc:
    def __init__(self, answer=None, stdout=None, stderr="", block=None, timeout=False):
        self.answer, self.stdout, self.stderr, self.block, self.timeout = answer, stdout, stderr, block, timeout
        self.killed = False; self.stdin_text = None; self.returncode = None

    def communicate(self, text, timeout=None):
        self.stdin_text = text
        if self.block is not None: self.block.wait(5)
        if self.killed: return "", ""
        if self.timeout: raise subprocess.TimeoutExpired("claude", timeout)
        out = self.stdout if self.stdout is not None else json.dumps({"type": "result", "is_error": False, "result": self.answer if self.answer is not None else reading(text)})
        return out, self.stderr

    def kill(self):
        self.killed = True
        if self.block is not None: self.block.set()

    def poll(self): return 0 if not self.killed else -9


@pytest.fixture()
def fake(monkeypatch):
    class Spawner:
        calls = []; make = staticmethod(lambda: FakeProc())
    def spawn(args, cwd, env):
        p = Spawner.make(); Spawner.calls.append({"args": args, "cwd": cwd, "env": env, "proc": p}); return p
    monkeypatch.setattr(callers, "_spawn", spawn); monkeypatch.setattr(config, "claude_cli_path", lambda: "/usr/local/bin/claude"); callers.set_stopped(False)
    Spawner.calls = []; return Spawner


def demo(client): return client.post("/api/demo").json()["upload_id"]


def body(up, **eng): return analyse_body(up, engine={"key": "claude_cli", "consent_cloud": True, **eng}, sensitivity="sensitive")


def test_options_default_engine_is_claude_cli_when_available(client, fake):
    o = client.get("/api/options").json(); e = engine(o, "claude_cli")
    assert e["available"] is True and e["label"] == "Claude" and o["default_engine"] == "claude_cli" and e["default"] is True and "rules" not in [x["key"] for x in o["engines"]]
    assert [m["id"] for m in e["models"]] == ["haiku", "sonnet"] and e["default_model"] == "haiku" and e["requires_consent"] is True
    assert e["consent_text"] == "My chat text and any question I type go to Anthropic through my Claude login. People are shown as P1 and P2, and names written inside a message are replaced where they can be found, not every name. Common emails, phone numbers, links and addresses are hidden, not every kind."          # what really leaves (tests/test_audit2_words.py)
    assert engine(o, "anthropic")["hidden"] is False and engine(o, "anthropic")["available"] is False and engine(o, "anthropic")["label"] == "Anthropic API"


def test_options_without_the_command_fall_back_to_ollama(client):
    o = client.get("/api/options").json(); assert engine(o, "claude_cli")["available"] is False and o["default_engine"] == "ollama"


def test_consent_and_availability_are_required(client, monkeypatch):
    up = demo(client)
    r = client.post("/api/analyse", json=analyse_body(up, engine={"key": "claude_cli"})); assert r.status_code == 400 and r.json()["code"] == "consent_required"
    r = client.post("/api/analyse", json=analyse_body(up, engine={"key": "claude_cli", "consent_cloud": False})); assert r.json()["code"] == "consent_required"
    r = client.post("/api/analyse", json=analyse_body(up, engine={"key": "claude_cli", "consent_cloud": True})); assert r.status_code == 400 and r.json()["code"] == "claude_cli_unavailable"
    monkeypatch.setattr(config, "claude_cli_path", lambda: "/x/claude")
    r = client.post("/api/analyse", json=analyse_body(up, engine={"key": "claude_cli", "consent_cloud": True, "model": "gpt"})); assert r.json()["code"] == "model_not_found"


def test_run_uses_exact_arguments_tempdir_stdin_and_hybrid_reader(client, fake, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-should-not-reach-the-child-000")
    j = wait_job(client, client.post("/api/analyse", json=body(demo(client))).json()["job_id"]); assert j["state"] == "done", j
    s = j["result"]["summary"]; assert s["engine_used"] == {"key": "claude_cli", "model": "haiku", "mode": "screening", "llm_read": s["engine_used"]["llm_read"]} and 0 < s["engine_used"]["llm_read"] <= config.MAX_AI_MESSAGES
    assert j["result"]["flags"] and fake.calls
    c = fake.calls[0]
    assert c["args"] == ["/usr/local/bin/claude", "-p", "--output-format", "json", "--model", "haiku", "--tools", "", "--no-session-persistence", "--permission-mode", "dontAsk",
                         "--strict-mcp-config", "--disable-slash-commands", "--system-prompt", callers.LEAN_SYSTEM]
    assert "ptb-claude-" in c["cwd"] and "PTB-app" not in c["cwd"] and "ANTHROPIC_API_KEY" not in c["env"] and c["env"]["MAX_THINKING_TOKENS"] == "0"          # the model's hidden thinking is off: that was what made every call take minutes
    assert all("sk-ant" not in a and "Whatever" not in a for a in c["args"]) and c["proc"].stdin_text and "JSON" in c["proc"].stdin_text
    assert callers.live_children() == 0
    j2 = wait_job(client, client.post("/api/analyse", json=body(demo(client), model="sonnet")).json()["job_id"]); assert "sonnet" in fake.calls[-1]["args"] and j2["state"] == "done"


@pytest.mark.parametrize("make,code", [
    (lambda: FakeProc(stdout=json.dumps({"is_error": True, "result": "Not logged in - Please run /login"})), "claude_cli_login"),
    (lambda: FakeProc(stdout="", stderr="Invalid API key, please login"), "claude_cli_login"),
    (lambda: FakeProc(timeout=True), "claude_cli_timeout"),
    (lambda: FakeProc(stdout="garbage"), "claude_cli_error"),
    (lambda: FakeProc(stdout=json.dumps({"is_error": True, "result": "something odd"})), "claude_cli_error")])
def test_errors_become_plain_messages(client, fake, make, code):
    fake.make = staticmethod(make)
    j = wait_job(client, client.post("/api/analyse", json=body(demo(client))).json()["job_id"])
    assert j["state"] == "error" and j["error"]["code"] == code and j["error"]["message"] == callers.plain(code)
    assert callers.live_children() == 0
    if code == "claude_cli_timeout": assert fake.calls[0]["proc"].killed


def test_command_missing_at_spawn(client, fake, monkeypatch):
    def gone(args, cwd, env): raise FileNotFoundError()
    monkeypatch.setattr(callers, "_spawn", gone)
    j = wait_job(client, client.post("/api/analyse", json=body(demo(client))).json()["job_id"])
    assert j["state"] == "error" and j["error"]["code"] == "claude_cli_missing" and "not found" in j["error"]["message"]


def test_cancel_kills_the_child(fake):
    gate = threading.Event(); p = FakeProc(block=gate); fake.make = staticmethod(lambda: p)
    caller = callers.ClaudeCliCaller(timeout=30)

    async def go():
        t = asyncio.create_task(caller("s", "u", "haiku", None))
        for _ in range(100):
            if fake.calls: break
            await asyncio.sleep(0.01)
        assert callers.live_children() == 1
        t.cancel()
        with pytest.raises(asyncio.CancelledError): await t
    asyncio.run(go()); time.sleep(0.1)
    assert p.killed and callers.live_children() == 0


def test_server_stop_kills_live_children(fake):
    gate = threading.Event(); p = FakeProc(block=gate); fake.make = staticmethod(lambda: p)
    caller = callers.ClaudeCliCaller(timeout=30); out = {}
    th = threading.Thread(target=lambda: out.setdefault("r", _try(caller)), daemon=True); th.start()
    for _ in range(100):
        if callers.live_children(): break
        time.sleep(0.01)
    assert callers.kill_live_children() == 1; th.join(3)
    assert p.killed and out["r"] == "claude_cli_error"


def _try(caller):
    try: asyncio.run(caller("s", "u", "haiku", None)); return "ok"
    except callers.LlmError as e: return e.code


def test_app_shutdown_kills_children(monkeypatch, fake):
    from fastapi.testclient import TestClient
    from ptb_app.main import create_app
    gate = threading.Event(); p = FakeProc(block=gate); fake.make = staticmethod(lambda: p)
    th = None
    with TestClient(create_app()):
        th = threading.Thread(target=lambda: _try(callers.ClaudeCliCaller(timeout=30)), daemon=True); th.start()
        for _ in range(100):
            if callers.live_children(): break
            time.sleep(0.01)
    th.join(3); assert p.killed and callers.live_children() == 0
    callers.set_stopped(False)


def test_anthropic_engine_is_listed_without_key_and_ready_with_env(client, monkeypatch):
    e0 = engine(client.get("/api/options").json(), "anthropic"); assert e0["hidden"] is False and e0["available"] is False
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-0123456789")
    e = engine(client.get("/api/options").json(), "anthropic"); assert e["hidden"] is False and e["available"] is True


def test_ollama_default_model_is_qwen_not_first(monkeypatch):
    assert callers.default_ollama_model([{"id": "aaa:1b"}, {"id": "qwen2.5:7b"}, {"id": "qwen2.5:3b"}]) == "qwen2.5:7b"
    assert callers.default_ollama_model([{"id": "aaa:1b"}, {"id": "qwen2.5:3b"}]) == "qwen2.5:3b"


@pytest.mark.skipif(os.getenv("PTB_RUN_CLAUDE_SMOKE") != "1" or not shutil.which("claude"), reason="real smoke test: set PTB_RUN_CLAUDE_SMOKE=1 and sign in to the claude command")
def test_real_claude_smoke(monkeypatch):
    monkeypatch.setattr(config, "claude_cli_path", lambda: shutil.which("claude")); callers.set_stopped(False)
    text, meta = asyncio.run(callers.ClaudeCliCaller(timeout=90)("You answer with JSON only.", 'Return {"ok": true} and nothing else.', "haiku", None))
    assert json.loads(text)["ok"] is True and callers.live_children() == 0


def test_deleting_a_job_cancels_its_caller(client):
    from ptb_app import main
    hit = []
    jid = main.store.new_job("u1")
    main._cancellers[jid] = lambda: hit.append(1)
    assert client.delete(f"/api/jobs/{jid}").json() == {"ok": True}
    assert hit == [1] and jid not in main._cancellers
    assert client.get(f"/api/jobs/{jid}").status_code == 404
