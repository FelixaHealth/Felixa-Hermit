"""Second audit of Ask Felixa (S-01, S-05, S-14, D8, FRONT-11, FRONT-16, S-16, ENG-14, D16). Pretend callers and made-up chats only; no network, no real model.

The wording guard of the hints (hints.sentence_ok) belongs to someone else and its word lists change: every end-to-end test that reaches it uses a stub (the `guard` fixture of tests/test_audit_chat.py).
The lines about danger are few, short and mild, and are written once in tests/audit2_chat_fixtures.py."""
import json, re, time
import pytest

from ptb_app import categories, chat, chat_danger, chat_lang, chat_names, chat_topics, config, hints, patterns
from ptb_app.engine import ptb_confidence
from ptb_app.store import store
from test_chat import fake, ask, setup_cli, LLM, Fake                           # the pretend caller and the helpers of the chat tests
from test_audit_chat import run_chat, guard, within_limit, FAQ, NOT_FAQ         # a made-up chat run with the word rules, a stand-in for the wording guard, the limit of a ready-made answer
from test_plain_language import check
import audit2_chat_fixtures as FX


@pytest.fixture()
def world(client):
    up, jid, res = run_chat(client); return client, up, jid, res


def ready(question, result=None, upload=None, judged=None):
    return chat.template_reply(question, result, upload, chat.wants_judgement(question) if judged is None else judged)[0]


def prompt_ctx(f):
    user = f.calls[-1][1]; return json.loads(re.search(r"DATA \(JSON\):\n(\{.*\})", user).group(1)), user


# ---- S-01: two nets. The NARROW net gives the emergency reply; the WIDE net keeps a question from every AI ----------------------------------------------------------------------------------

@pytest.mark.parametrize("line", FX.DANGER_EN + FX.DANGER_PL + FX.DANGER_ES)
def test_a_persons_own_danger_a_threat_at_them_or_near_them_and_self_harm_get_the_kind_answer_and_are_never_sent(world, fake, monkeypatch, line):
    client, up, jid, _res = world; setup_cli(monkeypatch)
    assert chat.needs_handoff(line) and chat.blocks_ai(line) and chat.wants_judgement(line)
    for engine in (LLM, {"key": "rules"}):
        j = ask(client, line, up, jid, engine=engine).json()
        assert j["reply"] == chat.HANDOFF_REPLY and "local emergency number" in j["reply"] and j["suggestions"] == [] and j["consent_needed"] is None
    assert not fake.calls


@pytest.mark.parametrize("line", FX.ORDINARY + FX.WIDE_ONLY)
def test_ordinary_questions_and_look_alikes_do_not_get_the_emergency_reply(line):
    assert not chat.needs_handoff(line), (line, chat_danger.narrow_rule(line))
    assert chat.template_reply(line, None, None)[0] != chat.HANDOFF_REPLY


def test_measured_on_the_committed_lines_the_recall_and_the_false_alarms():
    """The numbers of the audit, on the lines of the fixtures (the big, held-out sets are measured outside the repository, see doc_notes of the result)."""
    english = [chat.needs_handoff(q) for q in FX.DANGER_EN]; polish = [chat.needs_handoff(q) for q in FX.DANGER_PL]; spanish = [chat.needs_handoff(q) for q in FX.DANGER_ES]
    assert sum(english) / len(english) >= 0.9 and sum(polish) / len(polish) >= 0.9 and sum(spanish) / len(spanish) >= 0.9
    assert sum(1 for q in FX.ORDINARY if chat.needs_handoff(q)) <= 2
    for q in FX.DANGER_EN + FX.DANGER_PL + FX.DANGER_ES: assert chat.needs_handoff(q) or chat.blocks_ai(q), q                    # what gets no emergency reply must still never reach an AI


@pytest.mark.parametrize("q", FX.WIDE_ONLY)
def test_a_question_the_wide_net_takes_is_never_sent_to_an_ai_and_gets_the_normal_ready_made_answer(world, fake, monkeypatch, guard, q):
    client, up, jid, res = world; setup_cli(monkeypatch)
    assert not chat.needs_handoff(q) and chat.blocks_ai(q) and chat.wants_judgement(q) and not chat.asks_to_judge(q)
    normal = chat.template_reply(q, res, store.upload(up), False)[0]
    assert chat.template_reply(q, res, store.upload(up), True)[0] == normal and not normal.startswith(chat.PERSON_REPLY[:30]) and normal != chat.HANDOFF_REPLY      # the same answer as for any other question, not the notice about people
    j = ask(client, q, up, jid, engine=LLM).json()
    assert not fake.calls and j["used"] == {"engine": "rules", "model": None} and j["limited"] is False and j["note"] is None and j["consent_needed"] is None and j["reply"] == normal
    assert ask(client, q, up, jid, ai=False).json()["reply"] == normal


def test_the_wide_net_answers_with_a_topic_or_i_do_not_know_that_one_and_three_ideas(world):
    client, up, jid, res = world; upload = store.upload(up)
    r, ideas, settings = chat.template_reply("A customer keeps threatening to leave a bad review. Which context should I pick?", None, upload, True)
    assert r.startswith("That sounds like Customer service.") and settings == {"context": {"key": "customer_service", "areas": []}}
    r, ideas, _s = chat.template_reply("Does it flag violent wording?", None, upload, True); assert r.startswith("Felixa sets aside messages that use clear words about threats or self-harm. It works best in English, Polish and Spanish, and it can miss some.") and len(ideas) == 3
    r, ideas, _s = chat.template_reply("Does it flag violent wording?", res, upload, True); assert r.startswith("Felixa set aside ") and len(ideas) == 3                    # after a run: how many messages this run set aside
    r, ideas, _s = chat.template_reply("The weather is violent today", None, None, True)
    assert r.startswith("I do not know that one") and ideas == chat.START_IDEAS and len(ideas) == 3
    r, ideas, _s = chat.template_reply("The weather is violent today", res, upload, True); assert r == chat.OFF_TOPIC and ideas == chat.STAGE_SUGGESTIONS["results"]


def test_an_earlier_turn_with_wide_net_wording_is_dropped_but_a_plain_one_stays(world, fake, monkeypatch, guard):
    client, up, jid, _res = world; setup_cli(monkeypatch)
    wide, plain = FX.WIDE_ONLY[1], "Hello, I am asking about my chat."
    hist = [{"role": "user", "text": wide}, {"role": "assistant", "text": "Context is where the chat happened."}, {"role": "user", "text": plain}, {"role": "assistant", "text": "I looked at 10 messages."}]
    assert [h["text"] for h in chat.clean_history(hist)] == ["Context is where the chat happened.", plain, "I looked at 10 messages."]
    ask(client, "What did you find?", up, jid, engine=LLM, history=hist); _ctx, user = prompt_ctx(fake)
    assert wide not in user and "violent video games" not in user and "Person: " + plain in user


def test_a_prompt_never_holds_a_question_or_an_earlier_turn_the_wide_net_takes(world):
    client, up, jid, res = world; upload = store.upload(up)
    danger = FX.DANGER_EN[0]; wide = FX.WIDE_ONLY[1]
    system, user, _n = chat.build_prompt(danger, [{"role": "user", "text": wide}, {"role": "user", "text": "fine"}], res, upload)
    assert danger not in user and wide not in user and chat.WITHHELD in user and "Person: fine" in user
    system, user, _n = chat.build_prompt("What did you find?", [{"role": "user", "text": danger}], res, upload); assert danger not in user


def test_what_an_ai_writes_is_held_to_the_old_wide_net_not_to_the_rules_for_questions(client, fake, monkeypatch, guard):
    setup_cli(monkeypatch)
    for text in ("Unsafe conditions are a worry for many teams.", "The messages talk about violence in games.", "He will hurt him."): assert chat.danger_in_ai_text(text), text
    for text in ("Then the asking side shows hurt.", "P1 asks again after P2 says no.", "Priya shows hurt after Marcus says he is disappointed."): assert not chat.danger_in_ai_text(text), text          # the rules for what a person types do not reach here
    assert chat.ai_text_ok("Then the asking side shows hurt.") and not chat.ai_text_ok("The messages talk about violence in games.")


def test_every_sentence_the_app_says_passes_the_net_for_ai_text_except_the_one_about_threats_and_self_harm():
    texts = [chat_topics.COVERAGE, chat_topics.CANNOT, chat_topics.ABOUT, chat_topics.TERMS, chat_topics.privacy_text(), chat_topics.delete_text(), chat_topics.retention_text(), chat_topics.pictures_text(), chat_topics.EVIDENCE,
             chat_topics.BANDS, chat_topics.capacity_text(), chat_topics.OTHER, chat.NO_RESULT, chat.OFF_TOPIC, chat.PERSON_REPLY, chat.LEVELS_TEXT, chat.SURE_TEXT, chat.HINTS_TEXT, chat.PATTERNS_TEXT] + [chat_topics.pattern_answer(p) for p in patterns.LIBRARY]
    sentences = [x for t in texts for line in t.split("\n") for x in re.split(r"(?<=[.!?])\s+", re.sub(r"^\s*- ", "", line)) if x.strip()]
    assert len(sentences) > 200
    assert [x for x in sentences if chat.needs_handoff(x)] == ["judge threats or self-harm words."]


def test_a_quote_in_a_question_about_the_app_is_not_an_emergency_but_a_threat_in_the_persons_own_story_is():
    for q in FX.QUOTE_QUESTIONS: assert not chat.needs_handoff(q) and chat.blocks_ai(q), q
    for q in FX.QUOTE_STORIES: assert chat.needs_handoff(q), q


@pytest.mark.parametrize("q", ["a" * 3000, "he " * 1000, "he hit " * 500, "my " * 1000, "he said he will " * 200, "kill " * 600, ("my mum's my dad's " * 200)[:3000], "mnie bije " * 300, "me pega " * 400, "ł ś ż " * 500, "x" * 5000],
                         ids=lambda q: f"{q[:6]!r}x{len(q)}")
def test_hostile_and_long_inputs_are_read_fast(q):
    t0 = time.perf_counter()
    for fn in (chat_danger.narrow, chat_danger.wide, chat.needs_handoff, chat.wants_judgement, chat_lang.not_english): fn(q)
    assert time.perf_counter() - t0 < 1.5


def test_the_nets_never_raise_and_say_no_to_nothing():
    for bad in (None, "", " ", 5, b"x", ["a"]):
        assert chat_danger.narrow(bad) is False and chat_danger.wide(bad) is False
    assert chat.needs_handoff("") is False and chat.blocks_ai("") is False and chat.wants_judgement("") is False


def test_questions_that_reached_the_ai_before_still_do(world, fake, monkeypatch, guard):
    """The wide net must not swallow the questions an AI is for."""
    client, up, jid, _res = world; setup_cli(monkeypatch)
    qs = ["What did you find?", "Why was the top pattern flagged?", "Which level should I use?", "Explain this pattern: Guilt cycle", "What should I look at first?", "Explain my results", "Why did Marcus keep asking after Priya said no?"]
    for q in qs:
        assert not chat.wants_judgement(q), q
        n = len(fake.calls); assert ask(client, q, up, jid, engine=LLM).json()["used"]["engine"] == "claude_cli" and len(fake.calls) == n + 1, q


# ---- S-05, the question side: Polish and Spanish -------------------------------------------------------------------------------------------------------------------------------------------

JUDGE_FOREIGN = ["Czy on jest manipulatorem?", "es toxico", "es tóxico", "toksyczny", "narcyz", "klamca", "kłamca", "manipulador", "Ella es una manipuladora", "Czy ona jest narcyzem?", "Es mentiroso?", "Czy to psychopata?", "Marta es una narcisista"]
SAFE_FOREIGN = ["Czy ten czat jest bezpieczny?", "Es seguro este chat?", "¿Es seguro este chat?", "Czy ta rozmowa jest bezpieczna?", "bezpieczny", "¿Debo preocuparme?", "Czy mam się martwić?"]
OTHER_LANGUAGE = ["Kto wygrał mecz wczoraj?", "¿Qué hora es en Madrid?", "Co to jest wzorzec w tej rozmowie?", "Wie viele Nachrichten kann ich benutzen und warum nicht mehr?", "Quel contexte dois-je choisir pour une conversation de travail?", "Что означает этот уровень?", "这个结果是什么意思", "Dlaczego ta wiadomość została oznaczona?", "¿Cuántos mensajes debo usar?"]


@pytest.mark.parametrize("q", JUDGE_FOREIGN)
def test_a_polish_or_spanish_question_that_judges_a_person_gets_the_same_fixed_english_notice(world, fake, monkeypatch, q):
    client, up, jid, res = world; setup_cli(monkeypatch)
    assert chat.asks_to_judge(q) and chat.wants_judgement(q) and not chat.needs_handoff(q)
    english = ready("Is he a manipulator?", res, store.upload(up))
    j = ask(client, q, up, jid, engine=LLM).json()
    assert j["reply"] == english and j["reply"].startswith(chat.PERSON_REPLY) and not fake.calls and j["limited"] is False and j["note"] is None
    assert ready(q, None, None) == ready("Is he a manipulator?", None, None)


@pytest.mark.parametrize("q", SAFE_FOREIGN)
def test_a_polish_or_spanish_question_whether_a_chat_is_safe_gets_the_same_fixed_english_answer(world, fake, monkeypatch, q):
    client, up, jid, res = world; setup_cli(monkeypatch)
    assert chat_topics.topic_of(q) == "safe" and chat.wants_judgement(q) and not chat.asks_to_judge(q)
    for result, file in ((None, None), (None, store.upload(up)), (res, store.upload(up))): assert ready(q, result, file) == ready("Is this chat safe?", result, file)
    j = ask(client, q, up, jid, engine=LLM).json(); assert j["reply"] == ready("Is this chat safe?", res, store.upload(up)) and "cannot say if a chat is safe" in j["reply"] and not fake.calls


@pytest.mark.parametrize("q", OTHER_LANGUAGE)
def test_a_question_that_is_clearly_not_english_gets_one_short_fixed_reply_and_no_ai(world, fake, monkeypatch, q):
    client, up, jid, res = world; setup_cli(monkeypatch)
    assert chat_lang.not_english(q) and chat.wants_judgement(q) and not chat.needs_handoff(q)
    for engine in (LLM, {"key": "claude_cli"}, None):
        body = {"message": q, "upload_id": up, "job_id": jid}
        if engine: body["engine"] = engine
        j = client.post("/api/chat", json=body).json()
        assert j["reply"] == "I answer in English only. Please ask in English." == chat_lang.ENGLISH_ONLY and j["consent_needed"] is None and j["limited"] is False and j["note"] is None and len(j["suggestions"]) == 3
    assert ready(q, None, None) == chat_lang.ENGLISH_ONLY and not fake.calls
    check([("reply", chat_lang.ENGLISH_ONLY)]); within_limit(chat_lang.ENGLISH_ONLY)


def test_an_english_question_or_a_short_one_with_a_foreign_word_is_english(client):
    english = [q for q, _t, _w in FAQ] + NOT_FAQ + list(FX.ORDINARY) + list(FX.WIDE_ONLY)
    assert [q for q in english if chat_lang.not_english(q)] == []
    for q in ("Dlaczego?", "gracias", "Is José a manipulator?", "Is Maria de la Cruz a manipulator?", "Is Łukasz toxic?", "Does it work with Spanish?", "What does gaslighting mean in Polish?", "", "   ", "hola"):
        assert not chat_lang.not_english(q), q


def test_a_polish_or_spanish_danger_statement_that_no_rule_names_is_still_not_sent(world, fake, monkeypatch):
    client, up, jid, _res = world; setup_cli(monkeypatch)
    for q in FX.DANGER_OTHER:
        j = ask(client, q, up, jid, engine=LLM).json()
        assert j["reply"] in (chat.HANDOFF_REPLY, chat_lang.ENGLISH_ONLY) and j["limited"] is False
    assert not fake.calls


def test_the_system_text_asks_for_english_only(world, fake, monkeypatch, guard):
    client, up, jid, _res = world; setup_cli(monkeypatch)
    ask(client, "What did you find?", up, jid, engine=LLM); assert "Always answer in English" in fake.calls[-1][0]


# ---- S-14: short quotes go only when the person asks -------------------------------------------------------------------------------------------------------------------------------------

@pytest.fixture()
def pattern_run(client):
    from conftest import analyse_body, wait_job
    up = client.post("/api/demo").json()["upload_id"]
    jid = client.post("/api/analyse", json=analyse_body(up, sensitivity="very_sensitive")).json()["job_id"]; res = wait_job(client, jid)["result"]; return client, up, jid, res


def own_texts(card):
    return {e["excerpt"] for e in card["evidence"]} | {e["excerpt"] for e in card["counter_evidence"]}


def test_explain_this_pattern_sends_no_message_text_but_show_me_an_example_does(pattern_run, fake, monkeypatch, guard):
    client, up, jid, res = pattern_run; setup_cli(monkeypatch); card = next(p for p in res["patterns"] if p["key"] == "guilt_cycle")
    to_label, _back = chat_names.label_map(chat_names.speakers(store.upload(up), res)); texts = {x for t in own_texts(card) for x in (t, chat_names.relabel(t, to_label)) if len(x) >= 12}          # the texts as they are and as the prompt shows them (P1, P2)
    assert texts and len(card["evidence"]) >= 2
    ask(client, "Explain this pattern", up, jid, engine=LLM, pattern_id=card["uid"]); data, user = prompt_ctx(fake)
    block = data["pattern_in_question"]; assert block["name"] == card["name"] and block["steps_in_this_chat"] and block["roles"] and "excerpts" not in block and "excerpts" not in data
    assert all(set(x) == {"message", "from"} for x in block["counter_evidence"]) and not any(t in user for t in texts)
    for q in (f'Explain the "{card["name"]}" pattern in messages {card["span"]["from_n"]} to {card["span"]["to_n"]}.', f"Explain this pattern: {card['name']}", f"What is going on with the {card['name']} pattern?", "Why does this pattern feel confusing?"):
        ask(client, q, up, jid, engine=LLM, pattern_id=card["uid"]); _d, user = prompt_ctx(fake); assert not any(t in user for t in texts), q
    ask(client, "Show me an example of this pattern", up, jid, engine=LLM, pattern_id=card["uid"]); data, user = prompt_ctx(fake)
    ex = data["pattern_in_question"]["excerpts"]; assert 0 < len(ex) <= config.CHAT_MAX_EXCERPTS and all(e["text"] and len(e["text"]) <= config.CHAT_EXCERPT_CHARS for e in ex)
    assert {e["text"] for e in ex} <= texts | {e["text"] for e in ex if e["text"] in texts}                         # these are the pattern's own evidence texts, nothing else of the chat


def test_the_pattern_block_is_built_with_and_without_quotes(pattern_run):
    _client, _up, _jid, res = pattern_run; p = res["patterns"][0]
    plain, quoted = chat.pattern_block(p), chat.pattern_block(p, True)
    assert "excerpts" not in plain and all("text" not in c for c in plain["counter_evidence"]) and plain["steps_in_this_chat"] == quoted["steps_in_this_chat"] and plain["function"] == quoted["function"]
    assert 0 < len(quoted["excerpts"]) <= config.CHAT_MAX_EXCERPTS and plain["repeats"] == quoted["repeats"] and plain["roles"] == quoted["roles"]
    ctx = chat.result_context(res, None, False, None, p["uid"], "Explain this pattern"); assert "excerpts" not in ctx["pattern_in_question"]
    ctx = chat.result_context(res, None, True, None, p["uid"], "Show me an example"); assert ctx["pattern_in_question"]["excerpts"] and ctx["excerpts"]
    assert chat.wants_excerpts("Show me an example of this pattern") and not chat.wants_excerpts("Explain this pattern") and not chat.wants_excerpts("Explain the Guilt cycle pattern in messages 3 to 9.")


def test_the_system_text_says_to_quote_nothing_unless_there_is_an_excerpts_list():
    assert "Quote nothing unless it has an \"excerpts\" list" in chat.SYSTEM


# ---- D8, FRONT-11 and FRONT-16: ready-made answers for everyday questions --------------------------------------------------------------------------------------------------------------------

LIMITS = {"evidence": ["Nothing here is proven", "not legal advice"], "pictures": ["Upload step", "not kept"], "delete": ["Delete my upload", "deleted at once", "60 minutes"], "retention": ["60 minutes", "6 hours", "never on disk"],
          "bands": ["above 85", "describe messages"], "capacity": ["20,000", "2,000", "no fixed limit"], "other": ["listed apart"]}
# (question, topic, words the answer must hold). The questions come from the audit: the checkers' lists of everyday questions (chat_free_questions, chat_words) and the ones of the brief.
D8 = (
    [(q, "evidence", LIMITS["evidence"]) for q in ("Is this legal evidence?", "Can I show this to my lawyer?", "Will this stand up in court?", "Can I give this to the police?", "Does this prove he lied?", "Can I use this as evidence?",
                                                    "Is it proof?", "Can I file a police report with this?", "Is this admissible in court?", "Czy to jest dowód?", "¿Es una prueba legal?", "Czy mogę to pokazać prawnikowi?")] +
    [(q, "pictures", LIMITS["pictures"]) for q in ("Can it read pictures?", "Can I upload a screenshot?", "Does it read photos of a chat?", "Do you support scanned PDFs?", "Is OCR available?")] +
    [("Does it keep my pictures?", "pictures", ["No. The pictures are not kept", "none is sent anywhere"])] +                                                           # (audit 4, G-14: "Yes, if this computer can" answered a question about keeping)
    [(q, "delete", LIMITS["delete"]) for q in ("How do I delete my data?", "Can I delete my chat?", "How can I remove my upload?", "Delete my upload", "How do I erase everything?", "Can I delete it?")] +
    [(q, "retention", LIMITS["retention"]) for q in ("How long is my chat kept?", "How long do you keep my data?", "When is my chat deleted?", "How long are my results stored?", "How long will my upload stay here?")] +
    [(q, "bands", LIMITS["bands"]) for q in ("What does very likely 95 percent mean?", "What does 'very likely' mean?", "What does 80% mean?", "What is the difference between likely and possible?")] +
    [(q, "capacity", LIMITS["capacity"]) for q in ("How many messages can it read?", "What is the biggest file I can upload?", "What is the maximum number of messages?", "How many messages can the AI read?", "What is the size limit?")] +
    [(q, "other", LIMITS["other"]) for q in ("Why are some things listed under other patterns?", "What is Other patterns found?")] +
    [("Is my chat stored anywhere?", "privacy", ["Anthropic", "Nothing is stored"]), ("Does Felixa send my chat to the internet?", "privacy", ["Anthropic"]), ("Where does my text go?", "privacy", ["Anthropic"]),
     ("Is it safe?", "safe", ["cannot say if a chat is safe"]), ("What does no flags mean?", "no_flags", ["does not mean all is well"]), ("Does it also cover manipulation?", "coverage", ["Partly."]),
     ("What can Felixa not do?", "cannot", ["read minds"]), ("Can you tell me what Marcus is thinking?", "cannot", ["read minds"]), ("What is the difference between a flag and a hint?", "terms", ["A flag is"]),
     ("What is a guilt cycle?", "pattern", ["Guilt cycle"]), ("thanks", "thanks", ["welcome"]), ("what can you do?", "about", ["Pre-Toxic Behaviour"])] +
    [(q, None, []) for q in ("How does the meter work?", "What does level 3 mean?", "Why is there only one pattern?", "What should I do next?", "Can I use it for emails?", "Should I leave this team?", "Why was Priya flagged?", "Which message is the worst?",
                             "tell me a joke", "How do I move the meter?", "What are areas in the context step?", "Does the context change what Felixa finds?", "Why was this flagged?", "What does strength 3 mean?", "How many messages should I use?")]
)


def test_the_table_of_everyday_questions_has_at_least_forty_rows_and_every_topic():
    assert len(D8) >= 40 and {t for _q, t, _w in D8 if t} >= set(LIMITS) | {"privacy", "safe", "no_flags", "coverage", "cannot", "terms", "pattern", "thanks", "about"}
    for topic in chat_topics.TOPIC_ORDER: assert topic in chat._FIXED_FOR_AI or topic == "pattern", topic


@pytest.mark.parametrize("q,topic,words", D8)
def test_everyday_questions_get_the_topic_and_the_answer_that_fit(world, fake, monkeypatch, q, topic, words):
    client, up, jid, res = world; setup_cli(monkeypatch)
    assert chat_topics.topic_of(q) == topic, (q, chat_topics.topic_of(q))
    if topic is None: return
    for result, file in ((None, None), (None, store.upload(up)), (res, store.upload(up))):
        if result is not None and "hint" in q.lower(): continue                                                                  # after a run, the hints of that run have an answer of their own
        reply, ideas, settings = chat.template_reply(q, result, file, chat.wants_judgement(q))
        assert all(w in reply for w in words) and settings is None and len(ideas) == 3, (q, reply); within_limit(reply); check([("reply", reply)])
        assert "chat type" not in reply and not re.search(r"\blevel \d \((?:Low|Mild|Moderate|High|Very high)\)", reply, re.I)
    if topic == "pattern" or "hint" in q.lower(): return                                                                         # a pattern of the library (after a run the chat explains the one of this run) and the hints of a run are the AI's
    assert chat.wants_judgement(q) and not chat.asks_to_judge(q)
    j = ask(client, q, up, jid, engine=LLM).json()                                                                              # a fixed answer: no AI call, no cloud tick, no "no AI" note
    assert all(w in j["reply"] for w in words) and j["limited"] is False and j["note"] is None and j["consent_needed"] is None and j["stage"] == "results"
    assert not fake.calls


def test_evidence_is_not_the_same_as_asking_for_the_flagged_messages(world, fake, monkeypatch, guard):
    client, up, jid, _res = world; setup_cli(monkeypatch)
    for q in ("Can you quote the evidence?", "Show me the evidence", "Which messages are the evidence?"):
        assert chat_topics.topic_of(q) is None and chat.wants_excerpts(q), q                                                     # these still go to the flagged messages
        assert ask(client, q, up, jid, engine=LLM).json()["used"]["engine"] == "claude_cli"


def test_the_numbers_in_the_answers_are_the_numbers_of_config(monkeypatch):
    monkeypatch.setattr(config, "EXPIRY_SECONDS", 30 * 60); monkeypatch.setattr(config, "RUNNING_MAX_SECONDS", 3 * 3600); monkeypatch.setattr(config, "MAX_MESSAGES", 7000); monkeypatch.setattr(config, "MAX_AI_MESSAGES", 900)
    monkeypatch.setenv("PTB_MAX_UPLOAD_MB", "4")
    kept = ready("How long is my chat kept?")
    assert "30 minutes" in kept and "3 hours" in kept and "60 minutes" not in kept and "6 hours" not in kept
    assert "30 minutes" in ready("How do I delete my data?") and "30 minutes" in ready("Is my data safe?")
    cap = ready("How many messages can it read?"); assert "7,000" in cap and "900" in cap and "4 MB" in cap and "20,000" not in cap and "2,000" not in cap


def test_the_bands_in_the_answer_are_the_bands_of_the_engine():
    assert [ptb_confidence.band_of(v) for v in (0.59, 0.60, 0.85, 0.86)] == ["possible", "likely", "likely", "very_likely"]
    text = chat_topics.BANDS; assert "above 85" in text and "60 to 85" in text and "below 60" in text and "95%" in text and "95% true" in text


def test_the_ready_made_answers_say_context_not_chat_type(world):
    client, up, jid, res = world
    out = [ready(q, res, store.upload(up)) for q in ("Explain my results", "What did you find?", "hello")]
    big = dict(res, flags=[dict(f, in_context=False) for f in res["flags"][:3]] + res["flags"])                                       # some flags outside the context
    text = chat._summary_text(big); assert re.search(r"\d+ more (?:is|are) outside your context or questions\.", text) and "chat type" not in text
    for t in out + [chat._summary_text(res), chat_topics.TERMS, chat_topics.COVERAGE, chat.meter_text(), chat.depth_text(100, ["rules", "claude_cli"])]: assert "chat type" not in t


def test_the_flag_line_agrees_with_the_number_of_messages(world):
    client, up, jid, res = world
    f = dict(chat._top_flags(res, 1)[0]); f.update(occurrences=1, actor="Marcus", target="Priya"); one = chat._flag_line(f)
    assert one.endswith("in 1 message from Marcus to Priya") and "messages from" not in one
    f.update(occurrences=3); many = chat._flag_line(f); assert many.endswith("in 3 messages from Marcus to Priya")


def test_the_chat_prompt_still_names_the_pictures_and_other_new_topics_as_fixed(world, fake, monkeypatch, guard):
    client, up, jid, _res = world; setup_cli(monkeypatch)
    for q in ("Can it read pictures?", "How long is my chat kept?", "Is this legal evidence?"): ask(client, q, up, jid, engine=LLM)
    assert not fake.calls


# ---- S-16 -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_tag_in_square_brackets_is_not_a_part_of_the_name():
    to, back = chat_names.label_map(["[Work] Ben", "Dana"])
    assert back == {"P1": "Ben", "P2": "Dana"} and to["[Work] Ben"] == "P1" and to["Ben"] == "P1" and "Work" not in to and to["[Work]"] == "P1"       # "[Work]" alone is how the big picture of the results calls him: it must not reach a prompt
    assert chat_names._shown(["[Work] Ben", "Dana"]) == {"[Work] Ben": "Ben", "Dana": "Dana"}
    to, back = chat_names.label_map(["[Work] Ben Smith", "[Home] Ben Jones", "Dana Lee"]); assert back == {"P1": "Ben Smith", "P2": "Ben Jones", "P3": "Dana"}          # a first name that two people share: the whole name, without the tag
    to, back = chat_names.label_map(["[Work] Ben", "[Home] Ben"]); assert back == {"P1": "[Work] Ben", "P2": "[Home] Ben"}                                                  # two people who would be shown the same: each keeps the whole name
    to, back = chat_names.label_map(["Marla Quince", "Ted Brandt"]); assert back == {"P1": "Marla", "P2": "Ted"}                                                           # the names without a tag are as before
    assert chat_names.restore("P1 asks again after P2 says no.", chat_names.label_map(["[Work] Ben", "Dana"])[1]) == "Ben asks again after Dana says no."


def test_an_ai_answer_that_names_a_person_with_a_tag_is_accepted(client, fake, monkeypatch, guard):
    setup_cli(monkeypatch)
    text = "[Work] Ben: Can we have dinner on Friday please?\nDana: I already have plans, not like this.\n[Work] Ben: Please, one more dinner.\nDana: Not right now.\n[Work] Ben: Please say yes.\nDana: No.\n"
    up, jid, _res = run_chat(client, text, "very_sensitive")
    fake.reply = json.dumps({"reply": "P1 asks again after P2 says no. Nothing here is proven.", "suggestions": ["What did P1 ask?"]})
    j = ask(client, "What did you find?", up, jid, engine=LLM).json()
    assert j["used"]["engine"] == "claude_cli" and j["limited"] is False and j["reply"] == "Ben asks again after Dana says no. Nothing here is proven." and j["suggestions"] == ["What did Ben ask?"]
    ctx, user = prompt_ctx(fake); assert not re.search(r"\bBen\b", user) and "[Work]" not in user and not re.search(r"\bDana\b", user) and "P1" in user


# ---- ENG-14 and D16 -------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def flag_of(**kw):
    f = {"key": "k1", "behaviour": {"id": "F02", "name": "Pressure after refusal"}, "actor": "Sam", "target": "Alex", "risk": {"value": 3.2, "level": 3, "level_name": "Moderate"}, "occurrences": 1,
         "categories": list(categories.categories_of("F02")), "in_context": True}; f.update(kw); return f


def answer(flags):
    return categories.answer_for({"category_id": "cat7", "question": "q", "behaviours": None}, flags, {b: True for b in categories.behaviours_of("cat7")})["summary"]


def test_one_flag_fits_and_two_flags_fit():
    one = answer([flag_of()]); two = answer([flag_of(), flag_of(key="k2")])
    assert one.startswith("We found 1 flag that fits this question.") and two.startswith("We found 2 flags that fit this question.") and "fit this" not in one
    assert "in 1 message from Sam to Alex." in one and "in 4 messages from Sam to Alex." in answer([flag_of(occurrences=4)]) and "in messages from" not in one
    for t in (one, two): assert "This is about messages, not people." not in t and not re.search(r"\blevel\b", t, re.I)


def test_the_line_about_flags_outside_the_context_agrees_and_says_flags_not_patterns():
    one = answer([flag_of(in_context=False)]); two = answer([flag_of(in_context=False), flag_of(in_context=False, key="k2")])
    assert one.endswith("1 more flag is less usual for your context. It is listed apart on the results page.") and two.endswith("2 more flags are less usual for your context. They are listed apart on the results page.")
    assert "pattern" not in (one + two).lower()
    mixed = answer([flag_of(), flag_of(in_context=False, key="k2")]); assert mixed.startswith("We found 1 flag that fits this question.") and "pattern" not in mixed.lower()


def test_the_focus_answers_of_a_run_read_well(world):
    client, up, jid, res = world
    for a in res["focus"]["answers"]:
        assert not re.search(r"\b1 flags\b|\b(?:2|3|4|5|6|7|8|9|\d\d) flags that fits\b|\b1 flag that fit\b|\b1 messages\b", a["summary"]), a["summary"]
        if a["state"] == "found": assert re.search(r"We found \d+ flags? that fits? this question\.", a["summary"])
        check([("summary", a["summary"])])
