"""The keyless OpenAI login engine (testing only), through the Codex command. The process is faked: no real `codex` is started. The real command has not been run against this code."""
import subprocess
import pytest
from conftest import analyse_body, wait_job, engine
from test_engines_mocked import reading

from ptb_app import callers, config


class FakeCodex:
    """Stands in for the child: writes the answer to the file named after --output-last-message, as `codex exec` does."""
    def __init__(self, args, answer=None, fail=None, code=0, old=False):
        self.args, self.answer, self.fail, self.code, self.old = args, answer, fail, code, old
        self.killed = False; self.stdin_text = None; self.returncode = None

    def communicate(self, text, timeout=None):
        self.stdin_text = text
        if self.old and "--ephemeral" in self.args: self.returncode = 2; return "", "error: unexpected argument '--ephemeral' found"
        if self.fail is not None: self.returncode = self.code or 1; return "", self.fail
        with open(self.args[self.args.index("--output-last-message") + 1], "w", encoding="utf-8") as f: f.write(self.answer if self.answer is not None else reading(text))
        self.returncode = 0; return "", ""

    def kill(self): self.killed = True
    def poll(self): return self.returncode if self.returncode is not None else (0 if not self.killed else -9)


@pytest.fixture()
def fake(monkeypatch):
    monkeypatch.setitem(callers._CODEX_EPHEMERAL, "on", True)
    class Spawner:
        calls = []; options = {}
    def spawn(args, cwd, env):
        p = FakeCodex(args, **Spawner.options); Spawner.calls.append({"args": args, "cwd": cwd, "env": env, "proc": p}); return p
    monkeypatch.setattr(callers, "_spawn", spawn); monkeypatch.setattr(config, "codex_cli_path", lambda: "/usr/local/bin/codex"); callers.set_stopped(False)
    Spawner.calls = []; Spawner.options = {}; return Spawner


def demo(client): return client.post("/api/demo").json()["upload_id"]
def body(up, **eng): return analyse_body(up, engine={"key": "codex_cli", "consent_cloud": True, **eng}, sensitivity="sensitive")


def test_options_list_the_openai_login_and_the_claude_login_stays_the_default(client, fake, monkeypatch):
    monkeypatch.setattr(config, "claude_cli_path", lambda: "/usr/local/bin/claude")
    o = client.get("/api/options").json(); e = engine(o, "codex_cli")
    assert e["available"] is True and e["label"] == "OpenAI login" and e["default"] is False and o["default_engine"] == "claude_cli"
    assert [m["id"] for m in e["models"]] == ["default"] and e["requires_consent"] is True and "ChatGPT login" in e["consent_text"] and "OpenAI" in e["consent_text"]


def test_options_without_the_command_say_so(client):
    o = client.get("/api/options").json(); e = engine(o, "codex_cli")
    assert e["available"] is False and "not found" in e["note"]


def test_consent_and_availability_are_required(client, monkeypatch):
    up = demo(client)
    r = client.post("/api/analyse", json=analyse_body(up, engine={"key": "codex_cli"})); assert r.status_code == 400 and r.json()["code"] == "consent_required"
    r = client.post("/api/analyse", json=analyse_body(up, engine={"key": "codex_cli", "consent_cloud": True})); assert r.status_code == 400 and r.json()["code"] == "codex_cli_unavailable"
    monkeypatch.setattr(config, "codex_cli_path", lambda: "/x/codex")
    r = client.post("/api/analyse", json=analyse_body(up, engine={"key": "codex_cli", "consent_cloud": True, "model": "gpt"})); assert r.json()["code"] == "model_not_found"


def test_run_uses_read_only_an_empty_folder_no_key_and_the_prompt_on_stdin(client, fake, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-should-not-reach-the-child-000"); monkeypatch.setenv("CODEX_API_KEY", "sk-also-not-000")
    j = wait_job(client, client.post("/api/analyse", json=body(demo(client))).json()["job_id"]); assert j["state"] == "done", j
    assert j["result"]["summary"]["engine_used"]["key"] == "codex_cli" and fake.calls
    for c in fake.calls:
        a = c["args"]
        assert a[:2] == ["/usr/local/bin/codex", "exec"] and a[a.index("--sandbox") + 1] == "read-only" and "--skip-git-repo-check" in a and a[-1] == "-" and "-m" not in a
        assert "ptb-codex-" in c["cwd"] and "OPENAI_API_KEY" not in c["env"] and "CODEX_API_KEY" not in c["env"]
        assert c["proc"].stdin_text and "Alice" not in " ".join(a)


def test_a_model_from_the_environment_is_passed(client, fake, monkeypatch):
    monkeypatch.setenv("PTB_CODEX_MODEL", "some-model")
    wait_job(client, client.post("/api/analyse", json=body(demo(client))).json()["job_id"])
    a = fake.calls[0]["args"]; assert a[a.index("-m") + 1] == "some-model"


def test_a_codex_that_does_not_know_ephemeral_is_asked_again_without_it(client, fake):
    fake.options = {"old": True}
    j = wait_job(client, client.post("/api/analyse", json=body(demo(client))).json()["job_id"]); assert j["state"] == "done", j
    assert any("--ephemeral" not in c["args"] for c in fake.calls)


@pytest.mark.parametrize("said,code", [("Not logged in. Please run codex login", "codex_cli_login"), ("You've hit your usage limit. Resets at 5pm.", "codex_cli_limit"),
                                       ("429 Too Many Requests", "codex_cli_slow"), ("Credit balance is too low", "codex_cli_billing"), ("something odd", "codex_cli_error")])
def test_failures_have_plain_codex_codes(said, code):
    assert callers.codex_failure_code(said) == code and callers.plain(code) and "Claude" not in callers.plain(code)


def test_the_caller_raises_the_codex_code(fake, monkeypatch):
    import asyncio
    fake.options = {"fail": "Not logged in. Please run codex login"}
    c = callers.make_caller("codex_cli"); assert isinstance(c, callers.CodexCliCaller)
    with pytest.raises(callers.LlmError) as e: asyncio.run(c("sys", "user", "default", None))
    assert e.value.code == "codex_cli_login" and e.value.code in callers.FATAL
    assert "codex login" in callers.plain(e.value.code)
