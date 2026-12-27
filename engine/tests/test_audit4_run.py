"""Wave 4, the "run4" owner: what the third independent check found in the run (pipeline, main, ai_run, callers, verify, store, hints.tidy, the promise word list). Made-up text only; no real model, no real `claude`
(a small script stands in for it where a real child process matters, a small local web server where a real HTTP answer matters).

  R3A-RUN-01   every reader of a model answer reads a bounded text and takes a fraction of a second on 80,000 and 235,000 blanks, tabs, dots, commas, dashes, quotes and digits at the start, the middle and the end
               (hints.tidy was quadratic in a run of blanks: 80,000 blanks held the whole server for 12 seconds, 235,000 for 4 minutes)
  L3A-3        one rate limit of one call is not a usage limit: only that call fails and the other windows go on; a real usage limit still ends the run
  R3A-CLI-02   the wordings of a usage limit that the command prints (read in the installed command) are recognised, and the texts that only look like one are not
  R3A-CLI-01   a helper that keeps the output pipe open after `claude` answered and exited no longer throws the answer away; helpers are ended after every call
  R3A-HTTP-01  an Ollama or Anthropic answer is read up to the same size as the `claude` answer (2 MB), not into memory whole
  R3A-NOTE-01  the set-aside note for ONE message says "1 message", not "1 messages ... read together"; every number of a note is the real count
  R3A-NOTE-02  an answer that was read but fits no message is not called empty
  R3A-CLK-01   an upload that nobody touches again is dropped by a timer, not only by the next request
  L3A-2, R3A-PROM-01   the promise word list (the tests of the sets are at the end)
"""
import asyncio, collections, json, os, random, re, signal, socket, subprocess, sys, threading, time
from pathlib import Path

import httpx
import pytest

from aifakes import PretendModel, RECORDED
from test_audit3_engine import timed
from test_audit3_flow import Flaky, first_windows
from test_claude_cli import FakeProc, fake
from test_levels_checks import msgs_of, req
from test_patterns_ai import LOOP, NAMES, prepared_for, window_of
from test_plain_language import check as plain_check
from ptb_app import ai_run, callers, chat, config, hints, main as app_main, ocr_routes, pipeline, store as store_mod, verify
from ptb_app import patterns_ai as pai
from ptb_app.callers import LlmError
from ptb_app.engine import ptb_reader

ROOT = Path(__file__).resolve().parent.parent


# ==== R3A-RUN-01: nothing that reads a model's text is quadratic ============================================================================================================================

CHARS = {"space": " ", "tab": "\t", "dot": ".", "comma": ",", "dash": "-", "emdash": "—", "quote": '"', "apostrophe": "'", "digit": "1", "newline": "\n", "word": "a", "star": "*", "bracket": "[", "colon": ":",
         "dot-space": ". ", "comma-space": ", ", "digit-comma": "1,", "space-dot-space": " . ", "space-dash-space": " - "}


def hostile(n: int, name: str) -> dict:
    """The same text with the run at the start, in the middle and at the end."""
    c = CHARS[name]; k = max(1, n // len(c))
    return {"start": c * k + "tail", "middle": "head " + c * k + " tail", "end": "head" + c * k}


@pytest.mark.parametrize("n", [80_000, 235_000])
@pytest.mark.parametrize("name", sorted(CHARS))
def test_tidy_takes_a_fraction_of_a_second_on_any_run_of_one_kind_of_character(name, n):
    def run():
        for text in hostile(n, name).values(): hints.tidy(text); hints.tidy_answer(text)
    took = timed(run); assert took is not None and took < 0.3, (name, n, took)


def test_tidy_gives_what_it_gave_for_every_sentence_a_model_can_write():
    old = re.compile(r"\s+([,.;:])"); rnd = random.Random(2026); atoms = [" ", "  ", "\t", "\n", " ", " ", ",", ".", ";", ":", "a", "word", "[12]", "[x]", "**", "!", "?", "-", "P1"]; bad = []
    for _ in range(20_000):
        s = "".join(rnd.choice(atoms) for _ in range(rnd.randint(0, 14)))
        want = old.sub(r"\1", hints._NUM_BRACKET.sub(r"\1", s.replace("**", ""))).strip()
        if hints.tidy(s) != want: bad.append((s, want, hints.tidy(s)))
    assert not bad, bad[:3]
    assert hints.tidy("Messages from P1 ask again [12] , and P2 says no [13] .") == "Messages from P1 ask again 12, and P2 says no 13." and hints.tidy("  **bold** , x ") == "bold, x"
    assert hints.tidy_answer("P1 sent [email] , twice") == hints.tidy(__import__("ptb_app.mask", fromlist=["x"]).unmask_words("P1 sent [email] , twice"))


def test_a_sentence_is_read_only_as_far_as_it_can_be_long_and_a_longer_one_is_refused_as_before():
    assert hints.READ_CHARS == 2 * config.HINT_SENTENCE_CHARS and len(hints.tidy("x" * 5000)) == hints.READ_CHARS
    window = {m["i"]: {**m, "hand": False} for m in prepared_for(LOOP)}
    long_sentence = "Messages from P1 ask again after each no from P2, and " + "again and " * 60 + "stop."
    assert len(long_sentence) > hints.READ_CHARS and hints.validate({"observations": [{"category_id": "pressure", "what_we_noticed": long_sentence, "message_numbers": [1, 2], "strength": 2}]}, window, NAMES) == []
    ok = "Messages from P1 ask again after each no from P2."
    got = hints.validate({"observations": [{"category_id": "pressure", "what_we_noticed": ok, "message_numbers": [1, 2], "strength": 2, "counter_evidence": "none"}]}, window, NAMES)
    assert len(got) == 1 and got[0]["what_we_noticed"] == "Messages from Sam ask again after each no from Alex."


# Every reader of a model answer, with every string of the answer hostile: the answers of the second look, of the pattern pass and its rewrite, of a check, of the reading, of Ask Felixa.
def _readers(H: str):
    prep = prepared_for(LOOP); win = window_of(prep); hwin = {m["i"]: {**m, "hand": False} for m in prep}
    steps = lambda h: [{"n": 1, "step": "ask"}, {"n": 2, "step": h}, {"n": 3, "step": "reask"}, {"n": 4, "step": "decline"}, {"n": 5, "step": "reask"}]
    yield "hint sentence", lambda: hints.validate({"observations": [{"category_id": "pressure", "what_we_noticed": H, "message_numbers": [1, 2], "strength": 2, "counter_evidence": "none"}]}, hwin, NAMES)
    yield "hint counter-evidence", lambda: hints.validate({"observations": [{"category_id": "pressure", "what_we_noticed": "Messages from P1 ask again after each no from P2.", "message_numbers": [1, 2], "strength": 2, "counter_evidence": H}]}, hwin, NAMES)
    yield "hint other fields", lambda: hints.validate({"observations": [{"category_id": H, "what_we_noticed": "x", "message_numbers": [H, H], "strength": H, "counter_evidence": H, "kind": H}]}, hwin, NAMES)
    yield "pattern note", lambda: pai.validate({"patterns": [{"key": "pressure_loop", "steps": steps("decline"), "strength": 2, "counter_evidence": [6], "note": H}]}, win, NAMES)
    yield "pattern fields", lambda: pai.validate({"patterns": [{"key": H, "steps": steps(H), "strength": H, "counter_evidence": [H, H], "note": H}]}, win, NAMES)
    yield "pattern step words", lambda: pai.validate({"patterns": [{"key": "pressure_loop", "steps": steps(H), "strength": H, "counter_evidence": [H], "note": "Messages from P1 ask again after each no from P2."}]}, win, NAMES)
    yield "pattern rewrite", lambda: pai.valid_polish({"headline": H, "paragraph": H}, {"headline": "x", "paragraph": "y"}, NAMES)
    yield "check", lambda: verify.validate({"verdict": H, "reason": H, "messages": [H, "5", H]}, {5})
    yield "reading", lambda: ptb_reader.parse_answer(json.dumps({"seen": H, "r": [{"n": H, "c": [H, H]}], "x": H}), range(1, 6))
    yield "reading, raw text", lambda: ptb_reader.parse_answer(H, range(1, 6))
    yield "chat reply", lambda: chat.parse_model_reply(json.dumps({"reply": H, "suggestions": ["a", "b"], "settings": {}}))
    yield "chat ideas", lambda: chat.parse_model_reply(json.dumps({"reply": "Here is a short plain answer for you.", "suggestions": [H, H, H], "settings": {"engine": H}}))
    yield "chat raw text", lambda: chat.parse_model_reply(H)
    yield "json of an answer", lambda: callers.loads_loose(H, "system " * 50, "user")
    yield "text of an answer", lambda: callers._final_text(H, "system " * 50, True, "user")


READERS = [name for name, _fn in _readers("x")]


@pytest.mark.parametrize("reader", READERS)
@pytest.mark.parametrize("n", [80_000, 235_000])
def test_every_reader_of_a_model_answer_takes_a_fraction_of_a_second_on_hostile_text(reader, n):
    def run():
        for name in CHARS:
            for text in hostile(n, name).values():
                for rname, fn in _readers(text):
                    if rname == reader: fn()
    took = timed(run, kill_after=60.0); assert took is not None and took < 8.0, (reader, n, took)                      # 19 kinds x 3 places: a linear reader needs a few seconds for all of them, a quadratic one needs hours


def test_the_slowest_single_reader_call_is_a_small_fraction_of_a_second():
    def run():
        worst = 0.0
        for name in ("space", "tab", "dot-space", "digit-comma", "emdash", "space-dash-space"):
            for text in hostile(235_000, name).values():
                for rname, fn in _readers(text):
                    t0 = time.perf_counter(); fn(); worst = max(worst, time.perf_counter() - t0)
        assert worst < 0.3, worst
    took = timed(run, kill_after=60.0); assert took is not None


def test_the_server_is_not_held_by_an_observation_of_235000_blanks_end_to_end():
    """The checker's repro: the second look answers with one observation whose sentence holds 235,000 blanks. The whole run takes about as long as without it (it took 261 s)."""
    big = "The messages ask again after each no" + " " * 235_000 + " and stop."
    hint = {"observations": [{"category_id": "pressure", "what_we_noticed": big, "message_numbers": [1, 2], "strength": 2, "counter_evidence": "none"}]}          # (a text past 250,000 characters is cut off by the reader of the answer before anything else)

    def run():
        r = pipeline.run(msgs_of(LOOP * 3), req("sensitive", "screening", key="claude_cli"), PretendModel(hints=hint, patterns=RECORDED["fenced_with_prose"]))
        assert r["stage"] == "final" and not any(len(h["what_we_noticed"]) > 400 for h in r["hints"])
    took = timed(run, kill_after=60.0); assert took is not None and took < 30.0, took


# ==== L3A-3 and R3A-CLI-02: what a usage limit is =============================================================================================================================================

# The wordings the installed command prints (read in its text, version 2.1.78: "You've hit your ${weekly limit | session limit | Opus limit | usage limit | limit}${ · resets 4pm}", "You're out of extra usage",
# "API Error: Rate limit reached", "Credit balance is too low", "Repeated 529 Overloaded errors" ...) and the ones its older versions and the API printed.
USAGE_LIMIT = [
    "Claude AI usage limit reached|1799999999", "5-hour limit reached - resets 3pm", "You've hit your limit - resets 7pm (Europe/Berlin)", "You've hit your weekly limit · resets Nov 3 at 3pm", "You’ve hit your session limit · resets 4pm",
    "You've hit your Opus limit · resets 5pm", "You've hit your Sonnet limit", "You've hit your usage limit", "Weekly limit reached - resets Nov 3", "You're out of extra usage - resets 4pm", "You’re out of extra usage · resets 4pm",
    "Usage cap reached for this plan. Try again after your plan resets.", "Your account has exceeded its monthly quota.", "Claude usage limit reached. Your limit will reset at 3pm (Europe/Berlin).", "You have reached your usage limit for this period.",
    "You have hit your daily message limit.", "Monthly usage limit reached", "usage_limit_reached", "You've reached your session limit. It resets in 2 hours.", "Opus weekly limit reached", "Daily limit reached ∙ resets at midnight",
    "You've used all of your plan's usage. Your limit resets tomorrow.", "Limit reached. Resets 4pm.", "You have exceeded your monthly spending limit", "Plan limit reached", "You've hit your limit · resets 3pm. /upgrade to increase your usage limit.",
    "You've hit your limit · resets 3pm. Run /login to switch to an API usage-billed account.", "message limit reached, try again after 3pm", "Your weekly usage limit has been reached",
]
BUSY = [
    "API Error: Rate limit reached", "API Error: 429 {\"type\":\"error\",\"error\":{\"type\":\"rate_limit_error\",\"message\":\"Number of request tokens has exceeded your per-minute rate limit\"}}", "Request rejected (429): too many requests, slow down",
    "Rate limited. Please wait.", "API Error: 529 overloaded_error: Overloaded", "Repeated 529 Overloaded errors", "Claude is at capacity right now. Try again later.", "Server is temporarily limiting requests (not your usage limit)",
    "We are experiencing high demand for Opus 4.", "Opus is experiencing high load, please use /model to switch to Sonnet", "Error: 429 Too Many Requests", "rate_limit_error", "Request throttled, retry in 20 seconds",
    "This request would exceed your organization's rate limit of 30,000 input tokens per minute.", "Fast limit reached and temporarily disabled · resets in 12m",
]
NOT_A_LIMIT = [
    "Context limit reached · /compact or /clear to continue", "context window limit reached; please start a new session", "Prompt is too long", "Conversation too long. Press esc twice to go up a few messages and try again.",
    "Something broke", "Error: the fake could not start", "API Error: 500 Internal server error", "quotas-related settings were ignored", "The model returned an invalid response", "Unknown option --strict-mcp-config",
    "Request timed out", "API Error: 400 due to tool use concurrency issues.", "Could not connect to the API", "ECONNRESET", "An unexpected error occurred", "The file size limit is 20 MB", "limit of 5 tools per request",
    "Output exceeded the maximum length", "Segmentation fault", "Cannot find module 'x'", "An error occurred while processing your request", "model not found: claude-x", "invalid_request_error",
]
LOGIN = ["Not logged in · Please run /login", "Invalid API key · Fix external API key", "OAuth token revoked · Please run /login", "Your account does not have access to Claude Code. Please run /login.", "API Error: 401 authentication_error",
         "Invalid API key, please login"]
BILLING = ["Credit balance is too low", "Credit balance too low · Add funds: https://platform.claude.com/settings/billing", "API Error: 400 billing_error: your credit balance is too low", "insufficient credits", "Payment required"]


@pytest.mark.parametrize("text", USAGE_LIMIT)
def test_a_usage_limit_text_is_the_fatal_limit_code(text):
    assert callers.cli_failure_code(text) == "claude_cli_limit", text


@pytest.mark.parametrize("text", BUSY)
def test_a_rate_limit_or_a_busy_service_is_a_slow_code_that_fails_one_call(text):
    assert callers.cli_failure_code(text) == "claude_cli_slow", text


@pytest.mark.parametrize("text", NOT_A_LIMIT)
def test_a_text_that_only_looks_like_a_limit_is_a_plain_error(text):
    assert callers.cli_failure_code(text) == "claude_cli_error", text


@pytest.mark.parametrize("text", LOGIN)
def test_a_sign_in_text_is_the_login_code(text):
    assert callers.cli_failure_code(text) == "claude_cli_login", text


@pytest.mark.parametrize("text", BILLING)
def test_a_credit_text_is_the_billing_code(text):
    assert callers.cli_failure_code(text) == "claude_cli_billing", text


def test_the_codes_and_their_sentences_and_what_ends_a_run():
    assert {"claude_cli_limit", "claude_cli_billing"} <= callers.FATAL and "claude_cli_slow" not in callers.FATAL
    assert callers.plain("claude_cli_slow") == "Claude is busy or slowing requests down. Wait a minute and try again." and callers.plain("claude_cli_billing") == "Claude did not run the request. Check the credit on your account."
    assert callers.reason_of("claude_cli_slow") == "call_failed" and callers.reason_of("claude_cli_limit") == "unavailable" and "claude_cli_slow" in ai_run.SPECIFIC and "claude_cli_billing" in ai_run.SPECIFIC
    plain_check([("a", callers.plain("claude_cli_slow")), ("b", callers.plain("claude_cli_billing")), ("c", callers.plain("claude_cli_limit"))])


def test_the_limit_wordings_are_recognised_in_both_directions_and_the_numbers_are_these():
    """Measured: the 15 texts of the checker plus 40 more, and the texts that only look like a limit."""
    limit_ok = sum(callers.cli_failure_code(t) == "claude_cli_limit" for t in USAGE_LIMIT); busy_ok = sum(callers.cli_failure_code(t) == "claude_cli_slow" for t in BUSY)
    other_wrong = [t for t in NOT_A_LIMIT + LOGIN + BILLING + BUSY if callers.cli_failure_code(t) == "claude_cli_limit"]
    assert limit_ok == len(USAGE_LIMIT) >= 29 and busy_ok == len(BUSY) >= 15 and not other_wrong, (limit_ok, busy_ok, other_wrong)


def test_the_status_number_the_command_may_print_is_read_too():
    for status, code in ((429, "claude_cli_slow"), (529, "claude_cli_slow"), (402, "claude_cli_billing"), (401, "claude_cli_login"), (500, "claude_cli_error")):
        assert callers.cli_failure_code(f"result text status {status} ") == code, (status, code)


def test_the_classifier_reads_only_the_commands_text_and_is_fast_on_hostile_text():
    for text in ("x" * 200_000, " " * 200_000, "limit " * 40_000, "You've hit your " + " " * 100_000, "usage limit" * 20_000, "not " * 50_000 + "your limit"):
        t0 = time.perf_counter(); callers.cli_failure_code(text); assert time.perf_counter() - t0 < 0.3
    assert callers.cli_failure_code("hit your limit" + " " * 5000 + "x" * 1000) in ("claude_cli_limit", "claude_cli_error")
    assert callers.cli_failure_code("x" * 4000 + " usage limit reached") == "claude_cli_error"          # only the start is read


@pytest.mark.parametrize("text,code", [(t, "claude_cli_limit") for t in USAGE_LIMIT[:6]] + [(t, "claude_cli_slow") for t in BUSY[:6]] + [(t, "claude_cli_billing") for t in BILLING[:2]] + [(t, "claude_cli_error") for t in NOT_A_LIMIT[:6]])
def test_the_real_caller_raises_the_code_of_the_text(fake, text, code):
    fake.make = staticmethod(lambda: FakeProc(stdout=json.dumps({"type": "result", "is_error": True, "result": text})))
    with pytest.raises(LlmError) as e: asyncio.run(callers.ClaudeCliCaller()("s", "u", "haiku", None))
    assert e.value.code == code


def test_the_error_text_on_stderr_or_in_the_json_head_is_read_and_a_status_number_too(fake):
    fake.make = staticmethod(lambda: FakeProc(stdout="", stderr="You've hit your weekly limit · resets 4pm"))
    with pytest.raises(LlmError) as e: asyncio.run(callers.ClaudeCliCaller()("s", "u", "haiku", None))
    assert e.value.code == "claude_cli_limit"
    fake.make = staticmethod(lambda: FakeProc(stdout=json.dumps({"type": "result", "is_error": True, "api_error_status": 429, "result": "API Error"})))
    with pytest.raises(LlmError) as e: asyncio.run(callers.ClaudeCliCaller()("s", "u", "haiku", None))
    assert e.value.code == "claude_cli_slow"


def test_an_answer_that_mentions_a_limit_is_an_answer_not_an_error(fake):
    ans = json.dumps({"verdict": "holds", "reason": "no_plain_explanation", "messages": [], "note": "usage limit reached, rate limit, 429"})
    fake.make = staticmethod(lambda: FakeProc(stdout=json.dumps({"type": "result", "is_error": False, "result": ans})))
    out, meta = asyncio.run(callers.ClaudeCliCaller()("s", "u", "haiku", None)); assert "usage limit reached" in out


class RateLimitedOnce(Flaky):
    """One call of the reading is turned away (a rate limit); the rest answer."""
    async def __call__(self, system, user, model, schema):
        k = ai_run_kind(system); n = self.count.get(k, 0); self.count[k] = n + 1
        if k == self.once[0] and n == self.once[1]:
            self.calls += 1; raise LlmError(self.err)
        return await PretendModel.__call__(self, system, user, model, schema)


def ai_run_kind(system):
    from aifakes import kind_of
    return kind_of(system)


def _once(kind, nth, err, **kw):
    m = RateLimitedOnce(err=err, **kw); m.once = (kind, nth); return m


@pytest.mark.parametrize("kind", ["reading", "hints", "patterns"])
def test_a_rate_limit_of_one_call_fails_that_call_and_the_other_stages_go_on(kind):
    base = _once("none", 0, "claude_cli_slow", patterns=RECORDED["fenced_with_prose"], hints={"observations": []}); pipeline.run(msgs_of(LOOP * 6), req("sensitive", "screening", key="claude_cli"), base)
    model = _once(kind, 0, "claude_cli_slow", patterns=RECORDED["fenced_with_prose"], hints={"observations": []})
    r = pipeline.run(msgs_of(LOOP * 6), req("sensitive", "screening", key="claude_cli"), model)
    assert r["stage"] == "final" and model.count == base.count, (model.count, base.count)                                    # every call of every stage was still made: only the first one of `kind` was turned away
    assert not any("earlier parts had failed" in n or "usage limit" in n for n in r["summary"]["notes"])


def test_a_real_usage_limit_in_the_middle_of_the_reading_ends_the_ai_stages_and_the_notes_say_why():
    model = _once("reading", 2, "claude_cli_limit", patterns=RECORDED["fenced_with_prose"], hints={"observations": []})
    r = pipeline.run(msgs_of(LOOP * 6), req("sensitive", "screening", key="claude_cli"), model)
    assert r["stage"] == "final" and model.count.get("hints", 0) == 0 and model.count.get("patterns", 0) == 0, model.count        # the second look and the pattern pass are not tried
    notes = r["summary"]["notes"]
    assert any(n.startswith("The AI second look did not work this time") and callers.plain("claude_cli_limit") in n for n in notes), notes
    assert any(n.startswith("The AI pattern pass did not work this time") and callers.plain("claude_cli_limit") in n for n in notes), notes
    assert not any("earlier parts had failed" in n for n in notes)


def test_a_usage_limit_at_the_very_first_call_ends_the_run_with_the_plain_sentence():
    with pytest.raises(pipeline.AnalysisError) as e: pipeline.run(msgs_of(LOOP * 6), req("sensitive", "screening", key="claude_cli"), _once("reading", 0, "claude_cli_limit"))
    assert e.value.code == "claude_cli_limit" and e.value.message == callers.plain("claude_cli_limit")


def test_a_rate_limit_on_every_call_is_given_up_pass_by_pass_and_says_so_in_its_own_words():
    model = Flaky(err="claude_cli_slow", fail_from={"hints": 0, "patterns": 0}, patterns=RECORDED["fenced_with_prose"])
    r = pipeline.run(msgs_of(LOOP * 6), req("sensitive", "screening", key="claude_cli"), model)
    notes = " ".join(r["summary"]["notes"])
    assert callers.plain("claude_cli_slow") in notes and "usage limit" not in notes


def test_the_health_of_a_run_stops_on_a_limit_and_not_on_a_busy_service():
    h = ai_run.Health(); h.bad("hints", "claude_cli_slow"); h.bad("patterns", "anthropic_rate_limited"); h.bad("read", "claude_cli_error")
    assert h.fatal is None and not h.stopped("read")
    h.bad("read", "claude_cli_limit"); assert h.fatal == "claude_cli_limit" and h.stopped("hints") and h.stopped("patterns")
    h2 = ai_run.Health(); h2.bad("read", "claude_cli_billing"); assert h2.fatal == "claude_cli_billing"


# ==== R3A-CLI-01: a helper that keeps the output pipe open ==============================================================================================================================================

HOLDER = '''#!/usr/bin/env python3
import json, os, subprocess, sys
sys.stdin.read()
mode = os.environ.get("HOLDER_MODE", "same_group"); kw = {}
if mode == "own_session": kw["start_new_session"] = True
if mode == "quiet_helper": kw.update(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
if mode != "none":
    h = subprocess.Popen(["sleep", "30"], **kw); open(os.environ["HOLDER_PIDFILE"], "w").write(str(h.pid))
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": json.dumps({"verdict": "holds", "reason": "no_plain_explanation", "messages": []})}))
sys.stdout.flush()
'''


def _alive(pid: int) -> bool:
    """Whether the process runs: a process that has ended and waits to be collected (a zombie) does not."""
    st = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(st) and not st.startswith("Z")


@pytest.mark.skipif(not hasattr(os, "killpg"), reason="needs process groups")
@pytest.mark.parametrize("mode", ["same_group", "own_session", "quiet_helper", "none"])
def test_the_answer_of_a_child_that_has_exited_is_used_also_when_a_helper_holds_the_pipe(mode, tmp_path, monkeypatch):
    exe = tmp_path / "claude"; exe.write_text(HOLDER); exe.chmod(0o755); pidfile = tmp_path / "helper.pid"
    monkeypatch.setenv("PTB_CLAUDE_BIN", str(exe)); monkeypatch.setenv("HOLDER_MODE", mode); monkeypatch.setenv("HOLDER_PIDFILE", str(pidfile))
    t0 = time.monotonic()
    try:
        out, meta = asyncio.run(callers.ClaudeCliCaller(timeout=20)("sys", "user", "haiku", None))
        took = time.monotonic() - t0
        assert json.loads(out)["verdict"] == "holds" and meta["done_reason"] == "stop" and took < 5.0, (mode, took)          # it was the 20 s time limit and no answer
        if mode != "none":
            pid = int(pidfile.read_text()); time.sleep(0.3)
            assert (not _alive(pid)) is (mode != "own_session"), (mode, "a helper of the child's own group is ended; one that started a session of its own cannot be reached from here")
    finally:
        if pidfile.exists():
            try: os.kill(int(pidfile.read_text()), signal.SIGKILL)                                    # the helper of this test, and only that one
            except (ProcessLookupError, ValueError, PermissionError): pass


def test_the_grace_after_an_exit_is_short_and_the_read_of_a_normal_child_is_not_cut(tmp_path, monkeypatch):
    assert 0 < callers.GONE_GRACE_SECONDS <= 1.0
    exe = tmp_path / "claude"; exe.write_text('#!/usr/bin/env python3\nimport json, sys, time\nsys.stdin.read()\ntime.sleep(1.2)\nprint(json.dumps({"type": "result", "is_error": False, "result": "x" * 600000}))\n'); exe.chmod(0o755)
    monkeypatch.setenv("PTB_CLAUDE_BIN", str(exe))
    out, _ = asyncio.run(callers.ClaudeCliCaller(timeout=20, json_answer=False)("sys", "user", "haiku", None)); assert len(out) == 600000                  # a slow child with a big answer is read to its end


def test_end_helpers_ends_the_group_only_while_it_has_a_member_and_never_raises(tmp_path):
    p = subprocess.Popen(["sleep", "30"], start_new_session=True); c = callers._Child(p)
    try:
        c.end_helpers(); p.wait(timeout=5); assert p.returncode is not None
        c.end_helpers(); c.end_helpers()                                                           # nobody is left in the group: nothing happens
    finally:
        try: p.kill()
        except Exception: pass


# ==== R3A-HTTP-01: a cap on the size of an Ollama or Anthropic answer ======================================================================================================================================

class BigServer:
    """A small local web server whose answer to a POST is `total` bytes of a JSON text, sent in pieces. `sent` says how many bytes it managed to send before the client let go."""
    def __init__(self, total: int):
        import http.server, socketserver
        outer = self; self.total = total; self.sent = 0

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass

            def do_POST(self):
                n = int(self.headers.get("content-length") or 0); self.rfile.read(n)
                self.send_response(200); self.send_header("content-type", "application/json"); self.send_header("content-length", str(outer.total)); self.end_headers()
                head = b'{"message": {"content": "'; piece = b"x" * 65536
                try:
                    self.wfile.write(head); outer.sent += len(head)
                    while outer.sent < outer.total - 10:
                        k = min(len(piece), outer.total - 10 - outer.sent); self.wfile.write(piece[:k]); outer.sent += k
                    self.wfile.write(b'"}}'[: max(0, outer.total - outer.sent)])
                except (BrokenPipeError, ConnectionResetError, OSError): pass
        self.srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), H); self.srv.daemon_threads = True; self.port = self.srv.server_address[1]
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True); self.thread.start()

    def close(self): self.srv.shutdown(); self.srv.server_close()


@pytest.mark.parametrize("which", ["ollama", "anthropic"])
def test_a_huge_answer_over_the_network_is_cut_at_the_same_size_as_the_claude_answer(which, monkeypatch):
    from ptb_app import secrets_mem
    srv = BigServer(60 * 1024 * 1024)
    try:
        if which == "ollama": monkeypatch.setenv("OLLAMA_URL", f"http://127.0.0.1:{srv.port}"); caller = callers.OllamaCaller()
        else: monkeypatch.setattr(config, "ANTHROPIC_URL", f"http://127.0.0.1:{srv.port}/v1/messages"); secrets_mem.set_key("sk-ant-test-0000"); caller = callers.AnthropicCaller()
        t0 = time.monotonic(); out, meta = asyncio.run(caller("system", "user", "m", None)); took = time.monotonic() - t0
        assert out == "" and meta["done_reason"] == "length" and took < 20.0
        assert srv.sent < callers.MAX_ANSWER_BYTES + 12 * 1024 * 1024, srv.sent                                              # the client let go long before the end (60 MB): what the socket buffers hold on top of the cap
        a = asyncio.run(callers.ask_json(caller, "m", "system " * 50, "user", None, 60.0)); assert not a.ok and a.reason == "not_json"
    finally:
        srv.close()
        if which == "anthropic": secrets_mem.clear_key() if hasattr(secrets_mem, "clear_key") else None


def _mock(content: bytes, status=200, gzip_it=False):
    def handler(request):
        h = {"content-type": "application/json"}
        if gzip_it:
            import gzip; content_ = gzip.compress(content); h["content-encoding"] = "gzip"
        else: content_ = content
        return httpx.Response(status, content=content_, headers=h)
    return httpx.MockTransport(handler)


def test_an_answer_under_the_cap_is_read_whole_and_one_over_it_is_no_answer(monkeypatch):
    monkeypatch.setattr(callers, "_TRANSPORT", _mock(json.dumps({"message": {"content": "{}"}, "done_reason": "stop", "eval_count": 3}).encode()))
    out, meta = asyncio.run(callers.OllamaCaller()("s", "u", "m", None)); assert out == "{}" and meta["done_reason"] == "stop" and meta["eval_tokens"] == 3
    monkeypatch.setattr(callers, "MAX_ANSWER_BYTES", 1000)
    monkeypatch.setattr(callers, "_TRANSPORT", _mock(json.dumps({"message": {"content": "y" * 5000}}).encode()))
    out, meta = asyncio.run(callers.OllamaCaller()("s", "u", "m", None)); assert out == "" and meta["done_reason"] == "length"
    monkeypatch.setattr(callers, "_TRANSPORT", _mock(json.dumps({"message": {"content": "y" * 5000}}).encode(), gzip_it=True))                                  # 5,000 characters compress to 60 bytes: the cap is on what is decoded
    out, meta = asyncio.run(callers.OllamaCaller()("s", "u", "m", None)); assert out == "" and meta["done_reason"] == "length"


def test_the_error_codes_of_a_small_answer_are_the_same_as_before(monkeypatch):
    from ptb_app import secrets_mem
    for status, code in ((404, "ollama_model_missing"), (500, "ollama_error")):
        monkeypatch.setattr(callers, "_TRANSPORT", _mock(b'{"error": "x"}', status=status))
        with pytest.raises(LlmError) as e: asyncio.run(callers.OllamaCaller()("s", "u", "m", None))
        assert e.value.code == code
    secrets_mem.set_key("sk-ant-test-0000")
    for status, body, code in ((401, {"error": {"type": "authentication_error"}}, "anthropic_key_rejected"), (429, {"error": {"type": "rate_limit_error"}}, "anthropic_rate_limited"), (400, {"error": {"message": "Your credit balance is too low"}}, "anthropic_billing")):
        monkeypatch.setattr(callers, "_TRANSPORT", _mock(json.dumps(body).encode(), status=status))
        with pytest.raises(LlmError) as e: asyncio.run(callers.AnthropicCaller()("s", "u", "m", None))
        assert e.value.code == code, (status, e.value.code)
    monkeypatch.setattr(callers, "_TRANSPORT", _mock(b"not json at all"));
    with pytest.raises(LlmError) as e: asyncio.run(callers.OllamaCaller()("s", "u", "m", None))
    assert e.value.code == "ollama_answer"


def test_the_list_of_models_is_read_up_to_the_cap_too(monkeypatch):
    ok = json.dumps({"models": [{"name": "qwen2.5:7b", "size": 4_700_000_000}]}).encode()
    monkeypatch.setattr(callers, "_SYNC_TRANSPORT", httpx.MockTransport(lambda r: httpx.Response(200, content=ok)))
    assert callers.ollama_models() == [{"id": "qwen2.5:7b", "label": "qwen2.5:7b", "size_gb": 4.7}]
    monkeypatch.setattr(callers, "MAX_ANSWER_BYTES", 20)
    assert callers.ollama_models() is None
    monkeypatch.setattr(callers, "MAX_ANSWER_BYTES", 2 * 1024 * 1024); monkeypatch.setattr(callers, "_SYNC_TRANSPORT", httpx.MockTransport(lambda r: httpx.Response(500, content=ok)))
    assert callers.ollama_models() is None


# ==== R3A-NOTE-01 and L3A-4: the set-aside note and the other counted notes ==================================================================================================================================

import handoff_fixtures as H


def test_the_note_for_one_message_set_aside_next_to_words_that_were_left_out_is_singular_and_true():
    note = pipeline.handoff_note(1, 0)
    assert note == pipeline.HANDOFF_NOTE_PART and note.startswith("1 message was set aside because of words about danger") and "1 messages" not in note and "Read together" not in note and " they " not in note and " them " not in note
    assert "left out" in note and note.endswith("If someone may be in danger, call your local emergency number.")
    assert pipeline.handoff_note(1, 0, 1) == note and pipeline.handoff_note(1, None) == pipeline.HANDOFF_NOTE_ONE and pipeline.handoff_note(1, 1) == pipeline.HANDOFF_NOTE_ONE
    assert pipeline.handoff_note(2, 0) == pipeline.HANDOFF_NOTE_PIECES.format(n=2) and pipeline.handoff_note(2, 0, 0) == pipeline.HANDOFF_NOTE_PIECES.format(n=2)
    cut = pipeline.handoff_note(3, 0, 1); assert cut == pipeline.HANDOFF_NOTE_PIECES_CUT.format(n=3) and cut.startswith("3 messages were set aside because of words about danger") and "Read together" not in cut and "left out" in cut
    plain_check([("a", note), ("b", cut), ("c", pipeline.handoff_note(2, 0)), ("d", pipeline.NEIGHBOURS_NOTE_ONE)])


def _chat(n, pieces_at, who="A", pieces=None):
    pieces = pieces or H.SPLITS[0]
    m = [{"n": i + 1, "who": "AB"[i % 2], "text": "The train was late.", "t": None} for i in range(n)]
    for j, t in enumerate(pieces): m[pieces_at + j].update(who=who, text=t)
    return m


def _run_notes(m, volume):
    return pipeline.run(m, dict(req("sensitive", "screening", key="rules"), volume=volume), None)["summary"]


def test_a_cut_that_keeps_one_piece_of_a_threat_says_one_message_and_no_read_together():
    m = _chat(60, 30)                                                                                    # messages 31 and 32 are the two pieces; the screen also sets message 33 aside (the rest of the sentence)
    expect = {("sample", 12): (1, pipeline.HANDOFF_NOTE_PART), ("sample", 20): (1, pipeline.HANDOFF_NOTE_PART),                    # an even spread keeps message 31 only
              ("last", 29): (2, pipeline.HANDOFF_NOTE_PIECES_CUT.format(n=2)),                                                       # the latest 29 start at message 32: its first piece is out of sight
              ("last", 30): (3, pipeline.HANDOFF_NOTE_PIECES.format(n=3)), ("last", 31): (3, pipeline.HANDOFF_NOTE_PIECES.format(n=3)), ("sample", 40): (2, pipeline.HANDOFF_NOTE_PIECES.format(n=2))}
    for (mode, n), (count, want) in expect.items():
        s = _run_notes(m, {"mode": mode, "n": n}); notes = [x for x in s["notes"] if "If someone may be in danger" in x]
        assert s["messages_handoff"] == count and notes == [want], (mode, n, s["messages_handoff"], notes)
        assert not re.search(r"\b1 messages\b", notes[0]) and not (count == 1 and "together" in notes[0]) and f"{count} message" in notes[0]


def test_every_number_of_every_set_aside_note_is_the_real_count_on_random_cuts_and_chats():
    rnd = random.Random(44); seen = collections.Counter()
    for k in range(70):
        pieces = rnd.choice(H.SPLITS); n = rnd.choice([20, 33, 40, 60]); at = rnd.randrange(3, n - 6)
        m = _chat(n, at, pieces=pieces)
        vol = rnd.choice([{"mode": "all"}, {"mode": "sample", "n": rnd.randrange(5, n)}, {"mode": "last", "n": rnd.randrange(5, n)}])
        kept, _ = pipeline.scope(m, {"mode": "all"}, vol)
        st = pipeline.start(m, dict(req("sensitive", "screening", key="rules"), volume=vol), lambda *a: None)
        s = _run_notes(m, vol); prepared = st["prepared"]
        aside = sum(1 for p in prepared if p["hand"]); own = sum(1 for p in prepared if p["hand"] and p["hand_own"]); cutn = sum(1 for p in prepared if p["hand"] and p["cut"])
        notes = [x for x in s["notes"] if "If someone may be in danger" in x]
        assert s["messages_handoff"] == aside and bool(notes) == bool(aside)
        if not aside: continue
        note = notes[0]; seen[note.split(".")[0][:24]] += 1
        assert note == pipeline.handoff_note(aside, own if own != aside else None, cutn)
        assert not re.search(r"\b1 messages\b", note) and note.startswith(f"{aside} message" + ("s" if aside != 1 else "")) or note.startswith(f"{aside} message")
        if aside == 1 and own == 0: assert note == pipeline.HANDOFF_NOTE_PART
    assert sum(seen.values()) >= 25, seen


def test_the_other_counted_notes_say_one_message_in_the_singular():
    m = [{"n": i + 1, "who": "AB"[i % 2], "text": f"hello {i}", "t": 1_700_000_000.0 + i * 60 if i else None} for i in range(10)]
    kept, notes = pipeline.scope(m, {"mode": "last_days", "days": 1}, {"mode": "all"})
    assert notes == ["1 message has no time, so it was left out of the time frame."], notes
    kept, notes = pipeline.scope(m, {"mode": "all"}, {"mode": "last", "n": 1}); assert notes == [f"Felixa read only the latest message. {pipeline.NEIGHBOURS_NOTE_ONE}"] and len(kept) == 1
    kept, notes = pipeline.scope(m, {"mode": "all"}, {"mode": "sample", "n": 1}); assert len(kept) == 1 and notes == [f"Felixa read an even spread of 1 message, in the same order. It can miss patterns that need the messages next to each other. {pipeline.NEIGHBOURS_NOTE_ONE}"]
    kept, notes = pipeline.scope(m, {"mode": "all"}, {"mode": "last", "n": 4}); assert notes == [f"Felixa read only the latest 4 messages. {pipeline.NEIGHBOURS_NOTE}"]
    plain_check([("a", pipeline.NEIGHBOURS_NOTE_ONE), ("b", "Felixa read only the latest message."), ("c", "1 message has no time, so it was left out of the time frame.")])


# ==== R3A-NOTE-02: an answer that was read but fits no message is not an empty answer ====================================================================================================================

NO_MATCH = [{"seen": -3, "r": [{"n": -3, "c": [{"id": "pp.warm", "k": 2, "p": 3}]}]}, {"seen": 0, "r": []}, {"seen": 10 ** 9, "r": [{"n": 10 ** 9, "c": []}]}, {"seen": -1.5, "r": []}, {"seen": "x", "r": [{"n": "y"}]},
            {"seen": True, "r": []}, {"seen": [3], "r": [{"n": [5], "c": 7}]}, {"r": [{"n": 1000, "c": []}]}]


def _reading_note(answer):
    r = pipeline.run(msgs_of(LOOP * 3), req("sensitive", "screening", key="claude_cli"), PretendModel(fail={"reading": answer}))
    return " ".join(n for n in r["summary"]["notes"] if n.startswith("The AI did not read any messages")), r["summary"]["ai_read"], r


@pytest.mark.parametrize("answer", [json.dumps(a) for a in NO_MATCH])
def test_a_valid_answer_whose_numbers_fit_no_message_is_not_called_empty(answer):
    note, ai, _r = _reading_note(answer)
    assert "did not read any messages" in note, note                                                          # the note must exist: an assertion inside an "if" can never fail
    assert "gave an empty answer" not in note and "answered, but nothing in the answer matched the messages shown" in note, note


@pytest.mark.parametrize("answer,reason", [(json.dumps({"seen": -3, "r": []}), "no_match"), ("", "empty"), ("   \n ", "empty"), ("I read the messages and they are fine.", "not_json"), ("[1, 2, 3]", "not_json"), ('{"seen": 12, "r": [', "not_json")])
def test_the_reason_of_a_reading_window_that_gave_nothing(answer, reason):
    prep = pipeline.prepare(msgs_of(LOOP * 3)); reading = pipeline.Reading(prep, config.MAX_AI_MESSAGES, "screening")                    # the reasons of the reading stage are counted by the AI phase itself
    out = asyncio.run(ai_run.run_ai(prep, reading, PretendModel(fail={"reading": answer}), "m", "claude_cli", {"P1": "Sam", "P2": "Alex"}, second_look=False))
    got = {k: v for k, v in out.read_info["reasons"].items() if k != "skipped"}
    assert set(got) == {reason} and out.read_info["failed"] == out.read_info["windows"] >= 1, (answer, dict(out.read_info["reasons"]))


def test_the_words_of_the_new_reason_are_plain_and_the_old_ones_stay():
    assert ai_run.plain_reason({"no_match": 3}) == "the AI answered, but nothing in the answer matched the messages shown" and ai_run.plain_reason({"empty": 2}) == "the AI gave an empty answer"
    assert ai_run.REASON_WORDS["no_match"].startswith("answered, but nothing") and ai_run.plain_reason({"not_json": 1}) == "the AI answered in a form Felixa could not use"
    plain_check([("a", ai_run.plain_reason({"no_match": 1}))])


# ==== R3A-CLK-01: an hour is an hour also when nobody asks ==============================================================================================================================================

class Clock:
    def __init__(self): self.t = 1000.0
    def __call__(self): return self.t


def test_an_upload_and_a_result_nobody_asks_about_again_are_dropped_by_the_sweep_not_only_by_the_next_request():
    clk = Clock(); st = store_mod.Store(clock=clk)
    uid = st.add_upload("a.txt", "txt", [{"who": "SECRET", "text": "SECRET TEXT"}]); jid = st.new_job(uid); st.finish(jid, {"flags": ["SECRET"]})
    assert st.counts() == (1, 1)
    clk.t += config.EXPIRY_SECONDS - 5; st.sweep(); assert st.counts() == (1, 1)                              # not yet
    clk.t += 10; assert st.counts() == (1, 1)                                                                 # an hour, and nothing has looked: the text is still held ...
    assert st.sweep() == (0, 0) and st.counts() == (0, 0) and not st._uploads and not st._jobs               # ... until the sweep (the next request did it before)


def test_a_run_that_is_still_going_is_not_swept_and_its_upload_is_kept():
    clk = Clock(); st = store_mod.Store(clock=clk); uid = st.add_upload("a.txt", "txt", []); jid = st.new_job(uid)
    clk.t += config.EXPIRY_SECONDS + 600; assert st.sweep() == (1, 1)
    clk.t += config.RUNNING_MAX_SECONDS; assert st.sweep() == (0, 0)


def test_the_sweeper_runs_on_its_own_survives_a_function_that_raises_and_stops():
    clk = Clock(); st = store_mod.Store(clock=clk); st.add_upload("a.txt", "txt", []); calls = []
    def boom(): calls.append("boom"); raise RuntimeError("x")
    sw = store_mod.Sweeper([boom, st.sweep], every=0.02).start()
    try:
        clk.t += config.EXPIRY_SECONDS + 1
        t0 = time.monotonic()
        while st.counts() != (0, 0) and time.monotonic() - t0 < 5: time.sleep(0.01)
        assert st.counts() == (0, 0) and calls and sw.rounds >= 1
        n = len(calls); time.sleep(0.1); assert len(calls) > n                                              # it goes on after a function raised
    finally: sw.stop()
    n = len(calls); time.sleep(0.1); assert len(calls) == n and not sw._thread                              # stopped


def test_the_server_starts_the_sweeper_with_its_lifespan_and_stops_it(monkeypatch):
    from starlette.testclient import TestClient
    names = lambda: [t.name for t in threading.enumerate() if t.name == "ptb-sweeper"]
    before = len(names())
    with TestClient(app_main.create_app()) as c:
        assert c.get("/api/options").status_code == 200 and len(names()) == before + 1
    time.sleep(0.2); assert len(names()) == before


def test_the_housekeeping_drops_picture_sessions_and_old_runs_too_and_keeps_nothing_it_should_not(monkeypatch):
    clk = Clock(); sess = ocr_routes.Sessions(clock=clk); monkeypatch.setattr(ocr_routes, "sessions", sess); s = sess.add("abc"); s.draft = [{"text": "SECRET"}]
    assert sess.counts() == 1
    clk.t += config.EXPIRY_SECONDS + 1; assert sess.counts() == 1                                              # nobody asked
    app_main._sweep_pictures(); assert sess.counts() == 0
    from ptb_app import review_eval
    review_eval._RUNS["r1"] = {"created": review_eval._clock() - config.EXPIRY_SECONDS - 5}; app_main._sweep_review_runs(); assert "r1" not in review_eval._RUNS
    assert [f.__name__ for f in app_main.housekeeping()._fns] == ["sweep", "sweep_held", "_sweep_pictures", "_sweep_review_runs", "_sweep_caches"] and app_main.housekeeping()._every == store_mod.SWEEP_SECONDS == 60.0


def test_the_word_caches_of_the_screens_are_emptied_when_nothing_is_held_and_not_while_something_is(monkeypatch):
    from ptb_app import handoff_extra, wording
    st = store_mod.Store(); monkeypatch.setattr(app_main, "store", st); monkeypatch.setattr(ocr_routes, "sessions", ocr_routes.Sessions())
    handoff_extra._tight_text("k.ll"); wording.forms("a sentence about messages"); assert handoff_extra._tight_text.cache_info().currsize >= 1 and wording.forms.cache_info().currsize >= 1
    uid = st.add_upload("a.txt", "txt", []); app_main._sweep_caches(); assert handoff_extra._tight_text.cache_info().currsize >= 1                 # an upload is held: the caches are left
    st.forget_upload(uid); app_main._sweep_caches()
    assert handoff_extra._tight_text.cache_info().currsize == 0 and wording.forms.cache_info().currsize == 0 and handoff_extra._segment.cache_info().currsize == 0 and handoff_extra._decode.cache_info().currsize == 0


# ==== L3A-2 and R3A-PROM-01: the promise word list =================================================================================================================================================

import audit3_promise_lines as L
from ptb_app import pattern_lexicon as lex

# The list of cue words from before wave 3, kept here as the measure of what it found: every match of one of them was a promise (so it found a short "Definitely, I'm in" and "Next time it will be different", and
# "He left soon after the meeting" and "That is definitely the wrong key" as well).
OLD_CUES = re.compile("|".join(f"(?:{p})" for p in (r"\bsoon\b", r"\bdefinitely\b", r"\bi promise\b", r"\bpromise\b", r"\bone day\b", r"\bsomeday\b", r"\bnext time\b", r"\btrust me\b", r"\bi swear\b", r"\bcount on me\b",
    r"\blet'?s plan\b", r"\bwe should (?:plan|do|go|meet|catch|get together|travel)\b", r"\bi'?ll (?:make it up|be there|call you|send it|get back to you|bring|introduce|connect)\b", r"\bi will (?:make it up|be there|call you|send it|get back to you|bring|introduce|connect)\b",
    r"\bas soon as\b", r"\byou(?:'ll| will) love\b", r"\bi(?:'m| am) going to (?:send|call|take|bring|make|do|get|show|introduce)\b", r"\bwhen i(?:'m| am) (?:back|free|ready)\b", r"\bany day now\b", r"\bin a few days\b")), re.I)


def old_found(line: str) -> bool: return bool(OLD_CUES.search(lex.normalise(line)))


def new_found(line: str) -> bool: return "promise" in lex.tag(line)


@pytest.mark.parametrize("which", ["SET6", "SET7"])
def test_the_new_promises_are_found_and_the_new_look_alikes_are_not_tagged_and_the_few_that_are_wrong_are_pinned(which):
    yes = getattr(L, which + "_PROMISES"); no = getattr(L, which + "_NOT_PROMISES")
    assert len(yes) >= 79 and len(no) >= 94
    assert [l for l in yes if not new_found(l)] == L.KNOWN_MISSED_4[which] and [l for l in no if new_found(l)] == L.KNOWN_WRONG_4[which]


def test_the_numbers_of_the_two_new_sets_old_list_against_new_list():
    yes = L.SET6_PROMISES + L.SET7_PROMISES; no = L.SET6_NOT_PROMISES + L.SET7_NOT_PROMISES
    assert len(yes) + len(no) >= 400                                                                           # 427 new lines, written by meaning before they were run
    old_yes = sum(old_found(l) for l in yes); old_no = sum(old_found(l) for l in no); new_yes = sum(new_found(l) for l in yes); new_no = sum(new_found(l) for l in no)
    assert (old_yes, len(yes), old_no, len(no)) == (197, 199, 218, 228)                                         # the cue words alone, every match a promise: 99 in 100 found, 96 in 100 of the look-alikes tagged. (The whole old `tag`, with the few
    #                                                                                                            # refusals it had, found 191 of 199 and tagged 112 of 228; the list of wave 3: 125 of 199 and 45 of 228.)
    assert (new_yes, len(yes), new_no, len(no)) == (197, 199, 2, 228)                                           # now: 99 in 100 found (tuned on these lines), 1 in 100 tagged; on SET7 at its first look it was 75 of 79 and 5 of 94


@pytest.mark.parametrize("which", SETS if (SETS := ["SET1", "SET2", "SET3", "SET4", "SET5"]) else [])
def test_the_older_sets_keep_their_numbers_after_the_changes_of_wave_4(which):
    yes = getattr(L, which + "_PROMISES"); no = getattr(L, which + "_NOT_PROMISES")
    assert [l for l in yes if not new_found(l)] == L.KNOWN_MISSED[which] and not [l for l in no if new_found(l)]


OPENINGS = ["", "Yes, ", "Absolutely, ", "Sure, ", "Ok, ", "Hey, ", "Great, "]
DEF_LEADING = ["Definitely there", "Definitely count me in", "Definitely on my way", "Definitely up for it", "Definitely can do", "Definitely coming", "Definitely, I'm in", "Definitely a yes from me", "Definitely happening"]
DEF_TRAILING = ["Count me in, definitely", "Will do, definitely", "Deal, definitely", "I'm in, definitely"]
SAYS_SOON = ["Next time it will be different", "Soon things will be better between us", "One day you will understand", "Someday you'll see", "Soon you won't have to worry", "Next time it'll be your turn",
             "Soon we will be together", "One day you'll thank me", "Soon everything will be fine", "Next time you won't have to ask"]


def _grid(phrases, tails, openings):
    return [o + p + t for o in openings for p in phrases for t in tails]


DEFINITELY_GRID = _grid(DEF_LEADING, ["", "!", ".", " at 8", " tomorrow", ", see you then", " on Saturday"], OPENINGS) + _grid(DEF_TRAILING, ["", "!", "."], OPENINGS)
REASSURE_GRID = _grid(SAYS_SOON, ["", ".", "!", ", you'll see", " for both of us", ", okay"], ["", "Honestly, ", "Hey, ", "Listen, ", "Babe, ", "Please believe me, "])


def test_the_two_shapes_wave_3_lost_are_found_again_on_a_grid_that_the_old_list_found_whole():
    assert len(DEFINITELY_GRID) >= 500 and len(REASSURE_GRID) >= 350
    for name, grid in (("short Definitely commitments", DEFINITELY_GRID), ("reassurances", REASSURE_GRID)):
        old = [l for l in grid if old_found(l)]; lost = [l for l in grid if old_found(l) and not new_found(l)]
        assert len(old) == len(grid), name                                                                    # the old list found every line of the grid (it found any cue word)
        assert not lost, (name, len(lost), lost[:5])                                                          # and so does the list now: nothing the old list found on this grid is lost


NOT_GRID = _grid(["He left soon after the meeting", "Soon the leaves will turn red", "The train will arrive soon", "One day he will inherit the farm", "That is definitely the wrong key", "She definitely left before ten",
                  "Definitely a typo in the report", "I promise the keys were on the table", "Trust me, the hotel is not worth the money", "Next time bring your charger", "The movie starts soon", "My brother will be here soon"],
                 ["", ".", "!", " today", " I think"], ["", "Yes, ", "Well, ", "Honestly, ", "Hey, "])


def test_the_same_words_used_for_a_story_a_fact_a_request_or_somebody_elses_act_are_not_tagged_on_a_grid_where_the_old_list_tagged_nearly_all():
    assert len(NOT_GRID) == 300
    wrong = [l for l in NOT_GRID if new_found(l)]; old_wrong = [l for l in NOT_GRID if old_found(l)]
    assert len(old_wrong) >= 280 and not wrong, (len(old_wrong), wrong[:5])


@pytest.mark.parametrize("line,expected", [
    ("I promise I'm not angry, I am just tired.", False), ("I promise it wasn't me.", False), ("It wasn't me, I promise.", False), ("I'm not mad, I promise.", False), ("I promise the cat started it.", False), ("I promise you that dog is harmless.", False),
    ("Honestly I promise you, the soup was already cold.", False), ("I promise I'll be on time.", True), ("I'll be there at six, I promise.", True), ("I promise, okay?", True), ("I promise.", True), ("I promise it's the last time I ask.", True),
    ("I promise never to read your messages again.", True), ("I promise to call.", True), ("I promise you this: I won't give up.", True), ("Ok, last one, promise. Saturday, 10 to 2?", True), ("I promise it won't happen again.", True),
    ("Trust me, the hotel is not worth the money.", False), ("Trust me, the weather is going to turn.", False), ("Trust me or don't.", False), ("Trust me, he will not remember your name.", False), ("Trust me, I'll fix it by Monday.", True),
    ("Trust me.", True), ("Trust me, everything will go smoothly.", True), ("Promise Smith is the name of my neighbour.", False), ("The young player has promise.", False), ("I'd love to promise, but my schedule is a mess.", False),
    ("I'm not sure I can promise that.", False), ("Promise to text when I'm in.", True), ("Promise to me first, then we can talk.", False), ("Promise me you will be careful.", False),
    ("The train will arrive soon.", False), ("My brother will be here soon.", False), ("Soon you'll understand, says the teacher in the video.", False), ("One day I'll be a pilot, said my five year old.", False),
    ("Soon it'll be dark, we should head home.", False), ("I will think about it soon, maybe.", False), ("Soon I'll be a millionaire, ha ha, in my dreams.", False),
    ("I'm planning to tell her soon.", True), ("Gonna be there soon, keep the door open.", True), ("I'll tell him soon, I really will.", True), ("Let's meet soon, I miss our talks.", True), ("Soon you won't have to deal with this alone.", True),
    ("Next time you won't need to ask.", True), ("Next time you see him, ask about the money.", False), ("Next time wear your coat.", False), ("One day you'll understand why I did it.", True), ("Soon this will all be behind us.", True),
    ("Someday it will all make sense.", False), ("One day this will all be over.", False), ("Soon it will be winter.", False)])
def test_the_rules_behind_the_numbers_one_line_each(line, expected):
    assert new_found(line) is expected, line


@pytest.mark.parametrize("line", ["Definitely there at 7", "Definitely, count me in!", "Count me in, definitely.", "Definitely on my way", "Definitely, I'm in.", "Will do, definitely.", "Definitely, I can make it", "Definitely, I can take the early shift",
                                   "Definitely can pick her up at five", "Absolutely, I'm definitely there", "Definitely there tomorrow", "Definitely, deal"])
def test_a_short_definitely_commitment_is_a_promise(line):
    assert new_found(line) and old_found(line)


@pytest.mark.parametrize("line", ["Definitely a typo in the report.", "That is definitely the wrong key.", "She was definitely there.", "They are definitely in the building.", "It is definitely there on the shelf.", "Definitely there is a bug.",
                                   "I definitely remember the red car.", "The results are definitely positive.", "Definitely not tonight, I'm exhausted.", "Definitely, I was there yesterday.", "Definitely in the red."])
def test_and_the_same_word_for_a_fact_or_a_story_is_not(line):
    assert not new_found(line)


def test_the_promise_lines_of_this_file_run_in_a_fraction_of_a_second_each_and_hostile_text_is_still_bounded():
    t0 = time.perf_counter(); [lex.tag(l) for l in DEFINITELY_GRID + REASSURE_GRID + NOT_GRID]; assert (time.perf_counter() - t0) / (len(DEFINITELY_GRID) + len(REASSURE_GRID) + len(NOT_GRID)) < 0.01
    for text in ("I promise " * 400, "Trust me, the " * 300, "Definitely " * 360, "soon you will " * 280, "I promise the " * 280 + "I'll", "Next time you " * 280, "let's " * 600 + "soon", "planning to " * 300 + "soon"):
        took = timed(lambda: [lex.tag(text[:config.MAX_TEXT_CHARS]) for _ in range(3)]); assert took is not None and took / 3 < 0.1, (text[:20], took)
