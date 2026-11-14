"""The `claude` command caller after the speed work: the hidden thinking is off, the start is lean (and falls back on an older `claude`), the text is only on stdin, and no more than 3 children live at once in the
whole server. The process is faked: no real `claude` is started."""
import asyncio, json, threading, time
import pytest

from ptb_app import callers, config, mask
from test_claude_cli import FakeProc, fake                                    # the fake process and its fixture

JSON_ANSWER = json.dumps({"seen": 3, "r": []})


@pytest.fixture(autouse=True)
def lean_on():
    callers._LEAN["on"] = True; yield; callers._LEAN["on"] = True


def call(caller=None, system="s", user="u", model="haiku", schema=None):
    return asyncio.run((caller or callers.ClaudeCliCaller())(system, user, model, schema))


def test_the_child_gets_thinking_off_and_no_key_and_the_lean_start(fake, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-never-sent-000"); monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "never")
    fake.make = staticmethod(lambda: FakeProc(answer=JSON_ANSWER)); text, meta = call(); c = fake.calls[0]
    assert text == JSON_ANSWER and meta["done_reason"] == "stop" and c["env"]["MAX_THINKING_TOKENS"] == "0" and "ANTHROPIC_API_KEY" not in c["env"] and "ANTHROPIC_AUTH_TOKEN" not in c["env"]
    assert c["env"]["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] == "1"                 # no empty folder per call in ~/.claude/projects (found by the integration check: 624 of them)
    assert c["args"] == callers.cli_args("/usr/local/bin/claude", "haiku", True)
    assert "--strict-mcp-config" in c["args"] and "--disable-slash-commands" in c["args"] and c["args"][c["args"].index("--system-prompt") + 1] == callers.LEAN_SYSTEM


def test_only_a_fixed_sentence_is_on_the_command_line_and_all_text_is_on_stdin(fake):
    fake.make = staticmethod(lambda: FakeProc(answer=JSON_ANSWER)); call(system="SYSTEM-TEXT with ting@example.com", user="USER-TEXT 226 898 5922")
    c = fake.calls[0]; argv = " ".join(c["args"]); stdin = c["proc"].stdin_text
    assert "SYSTEM-TEXT" not in argv and "USER-TEXT" not in argv and "ting@" not in argv and "SYSTEM-TEXT" in stdin and "USER-TEXT" in stdin
    assert "[email]" in stdin and "[phone]" in stdin and "ting@example.com" not in stdin and "898 5922" not in stdin                       # masked before it leaves


def test_the_long_schema_is_not_sent_again(fake):
    from ptb_app.engine import ptb_prompt
    fake.make = staticmethod(lambda: FakeProc(answer=JSON_ANSWER)); schema = ptb_prompt.json_schema(14); call(schema=schema)
    stdin = fake.calls[0]["proc"].stdin_text; assert "JSON schema of the reply" not in stdin and len(stdin) < 400 and "Reply with one JSON object only" in stdin


def test_an_older_claude_that_does_not_know_the_flags_gets_the_plain_command_once(fake):
    state = {"n": 0}

    def make():
        state["n"] += 1
        return FakeProc(stdout="", stderr="error: unknown option '--strict-mcp-config'") if state["n"] == 1 else FakeProc(answer=JSON_ANSWER)
    fake.make = staticmethod(make); text, _ = call()
    assert text == JSON_ANSWER and len(fake.calls) == 2 and "--strict-mcp-config" in fake.calls[0]["args"] and "--strict-mcp-config" not in fake.calls[1]["args"] and "--system-prompt" not in fake.calls[1]["args"]
    assert callers._LEAN["on"] is False
    fake.make = staticmethod(lambda: FakeProc(answer=JSON_ANSWER)); fake.calls.clear(); call(); assert "--strict-mcp-config" not in fake.calls[0]["args"] and len(fake.calls) == 1        # and it remembers


def test_other_errors_do_not_turn_the_lean_start_off(fake):
    fake.make = staticmethod(lambda: FakeProc(stdout=json.dumps({"is_error": True, "result": "Not logged in - Please run /login"})))
    with pytest.raises(callers.LlmError) as e: call()
    assert e.value.code == "claude_cli_login" and callers._LEAN["on"] is True and len(fake.calls) == 1


def test_no_more_than_three_children_live_at_once_in_the_whole_server(fake, monkeypatch):
    live = {"now": 0, "peak": 0}; lock = threading.Lock()

    class Slow(FakeProc):
        def communicate(self, text, timeout=None):
            with lock: live["now"] += 1; live["peak"] = max(live["peak"], live["now"])
            time.sleep(0.05)
            with lock: live["now"] -= 1
            return super().communicate(text, timeout)
    fake.make = staticmethod(lambda: Slow(answer=JSON_ANSWER))

    async def many():
        c = callers.ClaudeCliCaller(); d = callers.ClaudeCliCaller()                                         # two callers = two runs
        await asyncio.gather(*[(c if i % 2 else d)("s", "u", "haiku", None) for i in range(12)])
    asyncio.run(many())
    assert live["peak"] == config.CLI_GLOBAL_SLOTS == 3 and len(fake.calls) == 12 and callers.live_children() == 0


def test_the_caller_counts_its_calls_and_their_seconds_and_nothing_else(fake):
    fake.make = staticmethod(lambda: FakeProc(answer=JSON_ANSWER)); c = callers.ClaudeCliCaller(); call(c); call(c)
    assert c.calls == 2 and 0 <= c.seconds < 5 and set(vars(c)) >= {"calls", "seconds", "last_error"}


def test_an_answer_with_a_fence_and_text_around_it_is_still_json(fake):
    fake.make = staticmethod(lambda: FakeProc(answer="Sure, here it is:\n```json\n" + JSON_ANSWER + "\n```\nAnything else?")); text, _ = call(); assert json.loads(text) == {"seen": 3, "r": []}


def test_ask_json_reasons_for_every_kind_of_failure():
    async def run(fn):
        async def caller(s, u, m, sc): return await fn()
        return await callers.ask_json(caller, "m", "s", "u", None, 0.2)

    async def boom(exc):
        async def f(): raise exc
        return await run(f)

    async def text(t):
        async def f(): return t, {}
        return await run(f)
    got = asyncio.run(text('{"a": 1}')); assert got.ok and got.value == {"a": 1}
    assert asyncio.run(text("")).reason == "empty" and asyncio.run(text("words")).reason == "not_json"
    assert asyncio.run(boom(callers.LlmError("claude_cli_timeout"))).reason == "timeout" and asyncio.run(boom(callers.LlmError("claude_cli_login"))).reason == "unavailable"
    assert asyncio.run(boom(callers.LlmError("ollama_error"))).reason == "call_failed" and asyncio.run(boom(RuntimeError("secret words"))).code == "call_failed"

    async def slow():
        await asyncio.sleep(1); return "{}", {}
    assert asyncio.run(run(slow)).reason == "timeout"
    assert callers.reason_of(None) == "call_failed" and callers.reason_of("anthropic_billing") == "unavailable" and callers.reason_of("anthropic_timeout") == "timeout"
