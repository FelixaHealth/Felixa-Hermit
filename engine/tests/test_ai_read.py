"""POST /api/ai/read: one AI answer for the Environment research of the Hermit app. Pretend callers only; no network, no real model."""
import json
import pytest

from ptb_app import callers, config
from test_chat import fake, setup_cli, LLM, Fake

PROMPT = 'Build a profile. Return JSON only: {"rows":[]}\n\nSOURCE S1: The guild is friendly and plays at night.'


def read(client, prompt=PROMPT, engine=None):
    body = {"prompt": prompt}
    if engine is not None: body["engine"] = engine
    return client.post("/api/ai/read", json=body)


def test_it_answers_through_the_chosen_engine_and_sends_only_the_text_it_was_given(client, fake, monkeypatch):
    setup_cli(monkeypatch); fake.reply = '{"rows": []}'
    r = read(client, engine=LLM); j = r.json()
    assert r.status_code == 200 and j["text"] == '{"rows": []}' and j["consent_needed"] is None and j["used"]["engine"] == "claude_cli"
    system, user, model, schema = fake.calls[-1]
    assert user == PROMPT and schema is None and "Never describe or judge an individual person" in system


def test_a_cloud_ai_without_the_tick_asks_for_it_and_sends_nothing(client, fake, monkeypatch):
    setup_cli(monkeypatch)
    for engine in (None, {"key": "claude_cli"}):
        j = read(client, engine=engine).json()
        assert j["text"] is None and j["used"] is None and j["consent_needed"]["engine"] == "claude_cli" and "No chat is sent" in j["consent_needed"]["text"]
    assert not fake.calls


def test_with_no_ai_set_up_it_says_so_in_plain_words(client, fake):
    r = read(client)
    assert r.status_code == 409 and r.json()["code"] == "no_ai" and "No AI is set up" in r.json()["message"]
    assert not fake.calls


def test_the_word_rules_are_not_an_ai(client, fake):
    r = read(client, engine={"key": "rules"})
    assert r.status_code == 409 and r.json()["code"] == "no_ai"


def test_a_failing_ai_gives_a_plain_message_and_not_a_trace(client, monkeypatch):
    setup_cli(monkeypatch)
    monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: Fake(boom=callers.LlmError("claude_cli_limit")))
    r = read(client, engine=LLM)
    assert r.status_code == 502 and r.json()["message"] == callers.plain("claude_cli_limit")
    monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: Fake(boom=RuntimeError("secret detail")))
    r = read(client, engine=LLM)
    assert r.status_code == 504 and "secret detail" not in r.text


@pytest.mark.parametrize("prompt", ["", "   ", "x" * 60001])
def test_an_empty_or_huge_prompt_is_refused(client, fake, monkeypatch, prompt):
    setup_cli(monkeypatch)
    assert read(client, prompt=prompt, engine=LLM).status_code == 422 and not fake.calls
