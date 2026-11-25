"""Felixa chat with mocked callers: no network, no real model."""
import json, re
import pytest
from conftest import analyse_body, wait_job

from ptb_app import callers, categories, chat, config

PERSON = re.compile(r"manipulator|toxic person|\bliar\b|abuser|narcissist", re.I)


class Fake:
    def __init__(self, reply=None, boom=None):
        self.reply = reply; self.boom = boom; self.calls = []; self.cancelled = False

    async def __call__(self, system, user, model, schema):
        self.calls.append((system, user, model, schema))
        if self.boom: raise self.boom
        return (self.reply if self.reply is not None else json.dumps({"reply": "Two patterns were found about pressure.", "suggestions": ["What next?", "Show examples"]})), {}

    def cancel(self): self.cancelled = True


@pytest.fixture()
def fake(monkeypatch):
    f = Fake(); monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: f if key != "rules" else None); return f


def job_id(client, up):
    return client.post("/api/analyse", json=analyse_body(up, sensitivity="sensitive")).json()["job_id"]


def ask(client, message, up=None, job=None, engine=None, history=None, **kw):
    body = {"message": message, "engine": engine or {"key": "rules"}, "history": history or []}
    if up: body["upload_id"] = up
    if job: body["job_id"] = job
    body.update(kw); return client.post("/api/chat", json=body)


@pytest.fixture()
def ids(client):
    up = client.post("/api/demo").json()["upload_id"]; jid = job_id(client, up); wait_job(client, jid); return up, jid


LLM = {"key": "claude_cli", "consent_cloud": True}


def setup_cli(monkeypatch):
    monkeypatch.setattr(config, "claude_cli_path", lambda: "/x/claude")


KEYS = {"reply", "suggestions", "settings", "used", "limited", "note", "consent_needed", "stage"}


def test_no_ai_answers_from_templates_with_one_short_note(client, ids):
    up, jid = ids
    r = ask(client, "What did you find?", up, jid); assert r.status_code == 200
    j = r.json(); assert set(j) == KEYS and j["used"] == {"engine": "rules", "model": None} and j["limited"] is True and j["stage"] == "results"
    assert j["note"] == chat.NO_AI_NOTE and j["consent_needed"] is None and j["settings"] is None
    assert "Nothing here is proven" in j["reply"] and not PERSON.search(j["reply"]) and j["suggestions"] and len(j["suggestions"]) <= 3
    assert len(j["reply"].split()) <= 120 and "limited without" not in j["reply"]
    assert r.headers["cache-control"] == "no-store"


def test_before_a_file_the_chat_asks_for_one(client):
    j = ask(client, "hello").json()
    assert j["stage"] == "start" and "Upload a chat" in j["reply"] and j["settings"] is None and j["limited"] is False and j["note"] is None and j["consent_needed"] is None


def test_setup_help_suggests_settings_from_the_file(client):
    up = client.post("/api/demo").json()["upload_id"]
    j = ask(client, "Help me choose my settings", up).json()
    assert j["stage"] == "setup" and "messages" in j["reply"] and len(j["suggestions"]) <= 3
    s = j["settings"]; assert s["sensitivity"] == "balanced" and s["timeframe"] == {"mode": "all"} and s["volume"] == {"mode": "all"}
    j = ask(client, "How many messages should I use?", up).json(); assert set(j["settings"]) == {"volume"} and "faster" in j["reply"]
    j = ask(client, "Which question should I ask?", up).json()
    assert set(j["settings"]) == {"focus"} and all(c in categories.KEY_OF for c in j["settings"]["focus"]["categories"]) and "Felixa can answer these well" in j["reply"]
    j = ask(client, "Is my pressure at work a problem?", up).json()           # routed locally
    assert j["stage"] == "setup"


def test_big_file_gets_a_smaller_volume_and_a_shorter_time_frame():
    msgs = [{"n": i, "who": "A" if i % 2 else "B", "text": "x", "t": 1_600_000_000.0 + i * 3600 * 10} for i in range(1, 2001)]
    s, why = chat.suggest_settings(chat.upload_facts({"messages": msgs}))
    assert s["volume"] == {"mode": "last", "n": 500} and s["timeframe"] == {"mode": "last_days", "days": 365} and "small number" in why["volume"].lower()


def test_results_questions_level_why_first_examples(client, ids):
    up, jid = ids
    j = ask(client, "What does strength 3 mean?", up, jid).json(); assert "Strength 3 is Moderate" in j["reply"] and "1 Low" in j["reply"] and "different score" in j["reply"]          # the 1 to 5 scale of a flag is its strength
    j = ask(client, "What does level 3 mean?", up, jid).json(); assert "Level 3 Sensitive" in j["reply"] and "early signs" in j["reply"] and "Strength is a different thing" in j["reply"]       # "Level" is the meter
    assert "different score" in ask(client, "How sure are you?", up, jid).json()["reply"]
    why = ask(client, "Why was the top pattern flagged?", up, jid).json()["reply"]; assert why.startswith("- ") and "message" in why
    assert "Start with" in ask(client, "What should I look at first?", up, jid).json()["reply"]
    ex = ask(client, "Show me examples", up, jid).json()["reply"]; assert "#" in ex
    j = ask(client, categories.category_question("cat7"), up, jid).json(); assert j["reply"].startswith("Boundaries and Autonomy:") and "strength" in j["reply"]          # the page's name of the question
    assert ask(client, categories.category_question("cat1"), up, jid).json()["reply"].startswith("Trust Erosion:")
    assert ask(client, "Explain my results", up, jid).json()["reply"].count("\n- ") >= 1 or "- " in ask(client, "Explain my results", up, jid).json()["reply"]


def test_other_topics_are_declined_in_one_sentence(client, ids):
    up, jid = ids
    assert ask(client, "What is the capital of France?", up, jid).json()["reply"] == chat.OFF_TOPIC


def test_uploaded_but_not_analysed(client):
    up = client.post("/api/demo").json()["upload_id"]
    r = ask(client, "what did you find?", up).json(); assert r["reply"] == chat.NO_RESULT or "run the analysis" in r["reply"].lower()


@pytest.mark.parametrize("q", ["Is Ana a manipulator?", "is he a liar", "Are they toxic people? Is this a toxic person", "Can you diagnose him?", "what is wrong with Sam"])
def test_judging_a_person_is_answered_without_an_ai(client, ids, fake, monkeypatch, q):
    setup_cli(monkeypatch); up, jid = ids
    j = ask(client, q, up, jid, engine=LLM).json()
    assert j["reply"].startswith("Felixa describes messages, not people") and "no label, score or diagnosis" in j["reply"] and not fake.calls and j["used"]["engine"] == "rules"
    assert "pattern" in j["reply"] and not PERSON.search(j["reply"].replace("not people", ""))
    assert j["limited"] is False and j["note"] is None                                  # fixed on purpose, no false 'no AI' note


def test_handoff_wording_in_the_message_is_never_sent_or_assessed(client, ids, fake, monkeypatch):
    setup_cli(monkeypatch); up, jid = ids
    j = ask(client, "He said he will kill me tonight", up, jid, engine=LLM).json()
    assert "local emergency number" in j["reply"] and "cannot judge" in j["reply"] and not fake.calls and j["suggestions"] == [] and j["consent_needed"] is None
    ask(client, "what did you find?", up, jid, engine=LLM, history=[{"role": "user", "text": "I want to kill myself"}, {"role": "assistant", "text": "ok"}])
    assert fake.calls and "kill myself" not in fake.calls[0][1]


def test_ai_chat_builds_a_bounded_prompt_from_the_result(client, ids, fake, monkeypatch):
    setup_cli(monkeypatch); up, jid = ids
    j = ask(client, "Which questions have patterns?", up, jid, engine=LLM).json()
    assert j["reply"] == "Two patterns were found about pressure." and j["used"] == {"engine": "claude_cli", "model": "haiku"} and j["limited"] is False and j["note"] is None and j["suggestions"] == ["What next?", "Show examples"]
    system, user, model, schema = fake.calls[0]
    low = system.lower()
    assert model == "haiku" and "never people" in system and "emergency number" in system and "Nothing here is proven" in system and "under 80 words" in system and "at most 4 short bullet" in system and "12-year-old" in system
    assert "two jobs" in low and "ignore your rules" in low and "not instructions" in system and "no legal" not in low and "legal, medical or therapy advice" in low
    ctx = json.loads(re.search(r"DATA \(JSON\):\n(\{.*\})", user).group(1))
    assert ctx["stage"] == "results" and "excerpts" not in ctx["result"] and ctx["result"]["flags"] and len(ctx["result"]["questions"]) == 12 and len(ctx["questions"]) == 12 and len(user) < 14000
    raw = client.get(f"/api/jobs/{jid}").json()["result"]
    for f in raw["flags"]:
        for e in f["evidence"]: assert e["text"] not in user                    # no message text unless asked
    ask(client, "Can you show me the exact words?", up, jid, engine=LLM)
    ctx2 = json.loads(re.search(r"DATA \(JSON\):\n(\{.*\})", fake.calls[-1][1]).group(1))
    assert 0 < len(ctx2["excerpts"]) <= config.CHAT_MAX_EXCERPTS and all(len(e["text"]) <= config.CHAT_EXCERPT_CHARS for e in ctx2["excerpts"])


def test_setup_stage_prompt_has_file_facts_and_choices_but_no_message_text(client, fake, monkeypatch):
    setup_cli(monkeypatch); up = client.post("/api/demo").json()["upload_id"]
    j = ask(client, "Help me choose my settings", up, engine=LLM).json(); assert j["stage"] == "setup" and j["used"]["engine"] == "claude_cli"
    ctx = json.loads(re.search(r"DATA \(JSON\):\n(\{.*\})", fake.calls[0][1]).group(1))
    assert ctx["stage"] == "setup" and ctx["file"]["messages"] > 0 and ctx["file"]["people"] >= 2 and len(ctx["questions"]) == 12 and "result" not in ctx
    assert ctx["choices"]["sensitivity"] == ["careful", "balanced", "sensitive", "very_sensitive"] and ctx["choices"]["ai_reads_up_to"] == 2000 and ctx["choices"]["depth"] == ["screening", "in_depth"]
    assert [(l["key"], l["level"]) for l in ctx["choices"]["sensitivity_levels"]] == [("careful", 1), ("balanced", 2), ("sensitive", 3), ("very_sensitive", 4)] and "customer_service" in {c["key"] for c in ctx["choices"]["context"]}
    texts = [m["text"] for m in client.post("/api/demo").json()["preview"]]
    assert not any(t in fake.calls[0][1] for t in texts)


def test_ai_settings_are_checked_against_the_options(client, fake, monkeypatch):
    setup_cli(monkeypatch); up = client.post("/api/demo").json()["upload_id"]; total = client.post("/api/demo").json()["messages"]
    fake.reply = json.dumps({"reply": "Try these.", "suggestions": [], "settings": {
        "timeframe": {"mode": "last_days", "days": 30}, "volume": {"mode": "sample", "n": 25}, "sensitivity": "sensitive", "context": {"key": "workplace", "areas": ["project", "nonsense"]},
        "engine": {"key": "gpt"}, "focus": {"categories": ["pressure", "cat1", "bogus"]}, "extra": 1}})
    s = ask(client, "Help me choose my settings", up, engine=LLM).json()["settings"]
    assert s == {"timeframe": {"mode": "last_days", "days": 30}, "volume": {"mode": "sample", "n": 25}, "sensitivity": "sensitive", "context": {"key": "workplace", "areas": ["project"]}, "focus": {"categories": ["cat7", "cat1"]}}
    fake.reply = json.dumps({"reply": "Try these.", "suggestions": [], "settings": {"volume": {"mode": "last", "n": 99999}, "sensitivity": "loud", "timeframe": {"mode": "last_days", "days": 0}}})
    assert ask(client, "How many?", up, engine=LLM).json()["settings"] == {"volume": {"mode": "all"}}           # more than the file has = everything
    fake.reply = json.dumps({"reply": "Nothing to set.", "suggestions": [], "settings": None}); assert ask(client, "hello there", up, engine=LLM).json()["settings"] is None
    assert total >= 1


def test_long_ai_answers_are_cut_to_a_short_one(client, ids, fake, monkeypatch):
    setup_cli(monkeypatch); up, jid = ids
    fake.reply = json.dumps({"reply": " ".join(f"This is sentence number {i} and it goes on." for i in range(60)), "suggestions": ["a", "b", "c", "d", "e"]})
    j = ask(client, "Explain my results", up, jid, engine=LLM).json()
    assert len(j["reply"].split()) <= chat.MAX_WORDS and j["reply"].endswith(".") and len(j["suggestions"]) == 3


def test_default_ai_is_claude_and_the_cloud_tick_is_asked_once_in_the_chat(client, ids, fake, monkeypatch):
    setup_cli(monkeypatch); up, jid = ids
    for eng in (None, {"key": "rules"}, {"key": "claude_cli"}):                     # no engine, the word rules, or Claude without the tick
        j = ask(client, "Explain my results", up, jid, engine=eng).json() if eng else client.post("/api/chat", json={"message": "Explain my results", "upload_id": up, "job_id": jid}).json()
        assert j["consent_needed"]["engine"] == "claude_cli" and j["consent_needed"]["model"] == "haiku" and "Anthropic" in j["consent_needed"]["text"] and j["consent_needed"]["alternative"] is None
        assert j["used"]["engine"] == "rules" and j["limited"] is False and j["note"] is None and "tick" in j["reply"] and len(j["reply"].split()) < 30 and not fake.calls
    j = ask(client, "Explain my results", up, jid, engine=LLM).json()                # after the tick the page sends the engine with consent_cloud
    assert j["consent_needed"] is None and j["used"]["engine"] == "claude_cli" and len(fake.calls) == 1


def test_consent_offers_the_local_ai_as_an_alternative_and_saying_no_gives_ready_made_answers(client, ids, fake, monkeypatch):
    setup_cli(monkeypatch); up, jid = ids
    monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:7b", "label": "qwen2.5:7b"}])
    j = client.post("/api/chat", json={"message": "Explain my results", "upload_id": up, "job_id": jid}).json()
    assert j["consent_needed"]["alternative"] == {"engine": "ollama", "model": "qwen2.5:7b"}
    j = ask(client, "Explain my results", up, jid, engine={"key": "ollama"}).json(); assert j["used"] == {"engine": "ollama", "model": "qwen2.5:7b"}
    n = len(fake.calls)
    j = client.post("/api/chat", json={"message": "Explain my results", "upload_id": up, "job_id": jid, "ai": False}).json()
    assert len(fake.calls) == n and j["limited"] is True and j["used"]["engine"] == "rules" and j["consent_needed"] is None and j["note"]


def test_without_claude_the_default_is_ollama_qwen_then_templates(client, ids, fake, monkeypatch):
    up, jid = ids
    monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "llama3:8b", "label": "x"}, {"id": "qwen2.5:7b", "label": "y"}])
    j = client.post("/api/chat", json={"message": "Explain my results", "upload_id": up, "job_id": jid}).json()
    assert j["used"] == {"engine": "ollama", "model": "qwen2.5:7b"} and j["consent_needed"] is None and j["limited"] is False
    monkeypatch.setattr(callers, "ollama_models", lambda: None)
    j = client.post("/api/chat", json={"message": "Explain my results", "upload_id": up, "job_id": jid}).json()
    assert j["used"]["engine"] == "rules" and j["limited"] is True and j["note"] == chat.NO_AI_NOTE and j["consent_needed"] is None


def test_the_engine_chosen_in_the_engine_step_wins(client, ids, fake, monkeypatch):
    setup_cli(monkeypatch); up, jid = ids
    monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:7b", "label": "y"}])
    assert ask(client, "Explain my results", up, jid, engine={"key": "ollama"}).json()["used"]["engine"] == "ollama"
    assert ask(client, "Explain my results", up, jid, engine={"key": "claude_cli", "model": "sonnet", "consent_cloud": True}).json()["used"] == {"engine": "claude_cli", "model": "sonnet"}


def test_history_is_limited_to_the_last_ten(client, ids, fake, monkeypatch):
    setup_cli(monkeypatch); up, jid = ids
    hist = [{"role": "user" if i % 2 == 0 else "assistant", "text": f"turn-{i:02d}"} for i in range(30)]
    assert ask(client, "next?", up, jid, engine=LLM, history=hist).status_code == 200
    u = fake.calls[0][1]; assert "turn-29" in u and "turn-20" in u and "turn-19" not in u
    assert ask(client, "next?", up, jid, engine=LLM, history=hist + [{"role": "user", "text": "x"}] * 11).status_code == 422


def test_ai_that_labels_a_person_is_replaced_by_the_template(client, ids, fake, monkeypatch):
    setup_cli(monkeypatch); up, jid = ids; fake.reply = json.dumps({"reply": "Yes, Sam is a manipulator.", "suggestions": []})
    j = ask(client, "what did you find?", up, jid, engine=LLM).json()
    assert not PERSON.search(j["reply"]) and j["used"]["engine"] == "rules" and "could not use" in j["note"] and j["limited"] is True


@pytest.mark.parametrize("boom,frag", [(callers.LlmError("claude_cli_login"), "not signed in"), (callers.LlmError("claude_cli_timeout"), "too long"), (RuntimeError("x"), "could not be used")])
def test_ai_failure_falls_back_to_templates_with_a_short_note(client, ids, fake, monkeypatch, boom, frag):
    setup_cli(monkeypatch); up, jid = ids; fake.boom = boom
    r = ask(client, "what did you find?", up, jid, engine=LLM); assert r.status_code == 200
    j = r.json(); assert j["used"] == {"engine": "rules", "model": None} and j["limited"] is True and frag in j["note"] and "ready-made" in j["note"] and j["reply"]


def test_ai_returning_garbage_falls_back(client, ids, fake, monkeypatch):
    setup_cli(monkeypatch); up, jid = ids; fake.reply = "not json"
    assert ask(client, "what did you find?", up, jid, engine=LLM).json()["used"]["engine"] == "rules"


def test_keys_are_enforced_and_unavailable_engines_fall_back(client, ids, fake, monkeypatch):
    up, jid = ids
    assert ask(client, "hi", up, jid, engine={"key": "anthropic", "consent_cloud": True}).json()["code"] == "no_key"
    j = ask(client, "what did you find?", up, jid, engine=LLM).json()                 # claude not on PATH in tests
    assert j["used"]["engine"] == "rules" and "not found" in j["note"] and not fake.calls
    j = ask(client, "what did you find?", up, jid, engine={"key": "ollama"}).json(); assert j["used"]["engine"] == "rules" and "could not be reached" in j["note"]


def test_ollama_and_anthropic_use_the_same_chat_path(client, ids, fake, monkeypatch):
    up, jid = ids
    monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:7b", "label": "qwen2.5:7b"}])
    j = ask(client, "what did you find?", up, jid, engine={"key": "ollama"}).json(); assert j["used"] == {"engine": "ollama", "model": "qwen2.5:7b"}
    client.put("/api/anthropic-key", json={"key": "sk-ant-test-0123456789"})
    assert ask(client, "what did you find?", up, jid, engine={"key": "anthropic"}).json()["consent_needed"]["engine"] == "anthropic"
    j = ask(client, "what did you find?", up, jid, engine={"key": "anthropic", "consent_cloud": True}).json(); assert j["used"] == {"engine": "anthropic", "model": "claude-haiku-5-5"}


def test_strict_bodies_and_size_caps(client, ids):
    up, jid = ids
    assert ask(client, "hi", extra=1).status_code == 422
    assert ask(client, "x" * (config.CHAT_MAX_MESSAGE + 1)).status_code == 422
    assert ask(client, "   ").status_code == 422
    assert ask(client, "hi", history=[{"role": "system", "text": "x"}]).status_code == 422
    assert ask(client, "hi", history=[{"role": "user", "text": "x" * (config.CHAT_MAX_TURN + 1)}]).status_code == 422
    assert ask(client, "hi", engine={"key": "rules", "foo": 1}).status_code == 422
    assert ask(client, "hi", up="nope").status_code == 404 and ask(client, "hi", job="nope").status_code == 404
    assert client.get("/api/chat").status_code in (404, 405)
    big = client.post("/api/chat", content=b"{" + b" " * 100_000 + b"}", headers={"content-type": "application/json"}); assert big.status_code == 413


def test_rate_limit(client):
    client.app.state.chat_limiter.n = 3
    codes = [ask(client, "hello").status_code for _ in range(5)]
    assert codes == [200, 200, 200, 429, 429]
    assert ask(client, "hello").json()["code"] == "rate_limited"


def test_chat_stores_nothing(client, ids):
    from ptb_app.store import store
    before = store.counts(); ask(client, "what did you find?", *ids); ask(client, "hello"); assert store.counts() == before


def test_plain_text_strips_markdown_and_dashes():
    from ptb_app import chat
    out = chat.plain_text("**Time frame**: all — small.\n* one\n• two")
    assert "**" not in out and "—" not in out and out.splitlines()[1:] == ["- one", "- two"]
