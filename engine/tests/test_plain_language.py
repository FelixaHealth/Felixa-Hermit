"""Every sentence the server writes for the page is short and plain: no jargon words, no long sentences. Text that comes from the vendored engine data (behaviour names and descriptions, evidence) is not checked here."""
import re
import pytest
from conftest import analyse_body, wait_job

from ptb_app import chat, chat_topics, main, patterns, pipeline

JARGON = re.compile(r"\b(cues?|specs?|specifications?|hand-?off|candidates?|tiers?|in context|shadow|bands?)\b", re.I)
MAX_WORDS = 30
LONG_OK = {re.split(r"(?<=[.!?])\s+", main.CHAT_TICK.format(provider=prov, login=login))[0] for prov, login in (("Anthropic", ""), ("Anthropic", " through my Claude login"), ("OpenAI", ""), ("OpenAI", " through my ChatGPT login"))}          # the first sentence of the tick of Ask Felixa is one exact sentence of 35 and 39 words (audit 4, MC-01). Audit 5 DR2P-05: split it in two sentences in main.py AND web/js/wording.js together (the lead); then this set can be empty


def strings(o, path=""):
    if isinstance(o, str): yield path, o
    elif isinstance(o, dict):
        for k, v in o.items(): yield from strings(v, f"{path}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from strings(v, f"{path}[{i}]")


def check(items):
    bad = []
    for path, text in items:
        if JARGON.search(text): bad.append((path, "jargon", text[:90]))
        for sent in re.split(r"(?<=[.!?])\s+|\n", text):
            if len(sent.split()) > MAX_WORDS and sent not in LONG_OK: bad.append((path, "long", sent[:90]))
    assert not bad, bad


def test_options_are_plain(client):
    o = client.get("/api/options").json()
    check((p, t) for p, t in strings({k: o[k] for k in ("engines", "contexts", "banter_levels", "sensitivities", "timeframes", "volumes")}) if not p.endswith((".key", ".id", ".banter")))
    check(strings([{"c": c["context"], "l": c["looks_for"], "q": c["question"], "s": [q["text"] for q in c["sub_questions"]]} for c in o["categories"]]))


def test_result_texts_are_plain(client):
    up = client.post("/api/demo").json()["upload_id"]
    jid = client.post("/api/analyse", json=analyse_body(up, sensitivity="sensitive")).json()["job_id"]; r = wait_job(client, jid)["result"]
    check(strings({"notes": r["summary"]["notes"], "principles": r["principles"], "focus": [{"s": a["summary"], "q": a["question"]} for a in r["focus"]["answers"]]}))
    assert pipeline.SENSITIVITY_TEXT and check(strings([pipeline.HANDOFF_NOTE, pipeline.HANDOFF_NOTE_ONE, *pipeline.SENSITIVITY_TEXT.values()])) is None


@pytest.mark.parametrize("q", ["Explain my results", "What should I look at first?", "Why was the top pattern flagged?", "What does level 4 mean?", "How sure are you?", "Show me examples",
                               "Is Sam a liar?", "What is the capital of France?", "Pressure", "does it also cover manipulation?", "what does no flags mean", "is it safe", "what can Felixa not do", "what is push-pull?",
                               "Which message was set aside?", "Which question should I ask?", "what is a flag?", "is my data safe?"])
def test_chat_answers_are_plain_and_short(client, q):
    up = client.post("/api/demo").json()["upload_id"]
    jid = client.post("/api/analyse", json=analyse_body(up, sensitivity="sensitive")).json()["job_id"]; wait_job(client, jid)
    j = client.post("/api/chat", json={"message": q, "upload_id": up, "job_id": jid}).json()
    body = j["reply"] if "examples" not in q else ""                     # an example answer quotes the chat itself
    check([("reply", body), ("note", j["note"] or ""), *[("s", s) for s in j["suggestions"]]])
    assert len(j["reply"].split()) <= 80 and len(j["reply"].split("\n")) <= 6          # the limit of a ready-made answer (80 words, 4 bullet lines)


@pytest.mark.parametrize("q", ["Help me choose my settings", "Which question should I ask?", "How many messages should I use?", "What does Sensitivity do?", "Which time frame?", "What is the context?"])
def test_setup_help_is_plain_and_short(client, q):
    up = client.post("/api/demo").json()["upload_id"]
    j = client.post("/api/chat", json={"message": q, "upload_id": up}).json()
    check([("reply", j["reply"])]); assert len(j["reply"].split()) <= 80
    for fixed in (chat.HANDOFF_REPLY, chat.PERSON_REPLY, chat.NO_AI_NOTE, chat.NO_RESULT, chat.NOT_VALIDATED, chat.OFF_TOPIC, chat.LEVELS_TEXT, chat.SURE_TEXT,
                  chat_topics.COVERAGE, chat_topics.CANNOT, chat_topics.ABOUT, chat_topics.TERMS, chat_topics.PRIVACY, chat_topics.THANKS, chat.meter_text(), *[chat_topics.pattern_answer(p) for p in patterns.LIBRARY]):
        check([("fixed", fixed)])
