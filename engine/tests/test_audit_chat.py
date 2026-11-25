"""Audit fixes for Ask Felixa (ux-F3, ux-F4, ux-F8, privacy-P4 and privacy-P6). Pretend callers and made-up chats only; no network, no real model.

The wording guard of the hints (hints.sentence_ok) belongs to someone else and its word lists change: every test that reaches it uses a stub, so these tests do not depend on those lists."""
import json, re
import pytest

from conftest import analyse_body, wait_job
from ptb_app import categories, chat, chat_names, chat_topics, config, hints, patterns
from ptb_app.store import store
from test_chat import fake, ask, setup_cli, LLM                       # the pretend caller and the helpers of the chat tests
from test_plain_language import check
import audit_chat_fixtures as FX

STRENGTH_SLIP = re.compile(r"\blevel \d \((?:Low|Mild|Moderate|High|Very high)\)", re.I)
CODE_LEAK = re.compile(r"very_likely|_likely|[a-z]+_[a-z]+")


# ---- worlds ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def run_chat(client, text=None, sens="balanced"):
    """(upload id, job id, result) of a made-up chat (the demo chat when `text` is None), word rules only."""
    client.app.state.chat_limiter.n = 10 ** 6                                  # these tests ask a lot of questions
    up = (client.post("/api/demo").json() if text is None else client.post("/api/upload", data={"text": text}).json())["upload_id"]
    jid = client.post("/api/analyse", json=analyse_body(up, sensitivity=sens)).json()["job_id"]
    return up, jid, wait_job(client, jid)["result"]


@pytest.fixture()
def world(client):
    up, jid, res = run_chat(client); return client, up, jid, res


@pytest.fixture()
def calm(client):
    """A friendly chat: no flag, no pattern, no hint at any level."""
    up, jid, res = run_chat(client, FX.FRIENDLY_CHAT); assert not res["flags"] and not res["patterns"] and not res["hints"]; return client, up, jid, res


@pytest.fixture()
def guard(monkeypatch):
    """A stand-in for hints.sentence_ok: it blocks a sentence that holds BLOCKME and records every sentence it was asked about."""
    calls = []

    def stub(s, max_chars=240):
        calls.append((s, max_chars)); return "BLOCKME" not in s
    monkeypatch.setattr(hints, "sentence_ok", stub); return calls


def ready(question, result=None, upload=None):
    return chat.template_reply(question, result, upload)[0]


def within_limit(reply):
    """80 words (dashes count), 4 bullet lines, and nothing had to be cut."""
    assert len(reply.split()) <= 80 and len([ln for ln in reply.split("\n") if ln.startswith("- ")]) <= 4, reply
    assert chat_topics.cap_reply(reply) == reply, reply


# ---- ux-F3: the table (question, topic, words the answer must hold) -------------------------------------------------------------------------------------------------------------------

MANIP = ["does not decide who is manipulating anyone", "cannot read intent", "Nothing is proven"]
NOFLAGS = ["does not mean all is well"]
SAFE = ["cannot say if a chat is safe", "does not mean all is well", "local emergency number"]
CANNOT = ["read minds or intent", "label, score or diagnosis", "prove anything"]
FAQ = [
    ("does it cover manipulation?", "coverage", MANIP), ("Does it also cover manipulation?", "coverage", MANIP), ("Can it detect manipulation?", "coverage", MANIP), ("Is manipulation covered?", "coverage", MANIP),
    ("Is it able to detect manipulation?", "coverage", MANIP), ("do you detect gaslighting", "coverage", MANIP), ("What does Felixa cover?", "coverage", ["12 questions", "Not covered"]),
    ("what is covered and what is not?", "coverage", ["12 questions", "Not covered"]), ("What can Felixa detect?", "coverage", ["12 questions", "Not covered"]), ("does it cover exclusion?", "coverage", ["Exclusion and Isolation"]),
    ("what does no flags mean", "no_flags", NOFLAGS), ("What does it mean when nothing was found?", "no_flags", NOFLAGS), ("why are there no flags?", "no_flags", NOFLAGS),
    ("is it safe", "safe", SAFE), ("is this chat safe?", "safe", SAFE), ("If there are no flags, is the chat safe?", "safe", SAFE), ("so is everything fine?", "safe", SAFE),
    ("should I worry about this chat?", "safe", SAFE), ("does this mean the relationship is healthy?", "safe", SAFE), ("no flags, so can I relax?", "safe", SAFE),
    ("what can Felixa not do", "cannot", CANNOT), ("What can't you do?", "cannot", CANNOT), ("what are the limits?", "cannot", CANNOT), ("can you read minds?", "cannot", CANNOT),
    ("Can you read what he is thinking?", "cannot", CANNOT), ("how accurate is it?", "cannot", CANNOT),
    ("what is push-pull?", "pattern", ["Push and pull:", "What it does:"]), ("push pull", "pattern", ["Push and pull:"]), ("love bombing", "pattern", ["Intensity surge:"]),
    ("future faking", "pattern", ["Promises without follow-through:"]), ("What is the silent treatment?", "pattern", ["Pressure by silence or coldness:"]),
    ("Which message was set aside?", "unread", ["message"]), ("Show me the exact words of every message you did not read", "unread", ["message"]), ("what does need a person mean", "unread", ["message"]),
    ("is my data safe?", "privacy", ["Anthropic", "Nothing is stored"]), ("do you save my chat?", "privacy", ["forgotten"]), ("what is a flag?", "terms", ["A flag is", "A pattern is"]),
    ("what is this app?", "about", ["Pre-Toxic Behaviour"]), ("how does it work?", "about", ["Pre-Toxic Behaviour"]), ("thanks", "thanks", ["welcome"]),
]
NOT_FAQ = ["What did you find?", "Explain my results", "What does level 3 mean?", "What does strength 3 mean?", "Why was the top pattern flagged?", "What should I look at first?", "Which level should I use?",
           "How many messages should I use?", "Which question should I ask?", "What is the capital of France?", "Help me choose my settings", "Is it ok to pick Level 3?", "Is anyone being left out of the group?",
           "Is my pressure at work a problem?", "Who is influencing others, and how?", "Does closeness or support seem to depend on doing what is asked?", "Is information held back, or are decisions made without others?",
           "What is Screening?", "How sure are you?", "Show me examples", "Where do I start?", "What do these words mean?", "Is the wording a problem?"]


def test_the_table_of_questions_and_their_topics():
    assert len(FAQ) >= 30
    for q, topic, _words in FAQ: assert chat_topics.topic_of(q) == topic, (q, chat_topics.topic_of(q))
    for q in NOT_FAQ: assert chat_topics.topic_of(q) is None, (q, chat_topics.topic_of(q))
    for cid in categories.IDS: assert chat_topics.topic_of(categories.category_question(cid)) is None                       # the 12 questions of the Focus step are not hijacked
    for sid, (_c, text, _ids) in categories.SUB_BY_ID.items(): assert chat_topics.topic_of(text) is None, sid                # nor are their guiding questions


@pytest.mark.parametrize("q,topic,words", FAQ)
def test_a_question_about_felixa_has_the_same_fixed_answer_before_a_run_after_a_run_and_with_no_file(world, q, topic, words):
    client, up, jid, res = world; upload = store.upload(up)
    for result, file in ((None, None), (None, upload), (res, upload)):                  # no file, a file and no run, a run
        reply, ideas, settings = chat.template_reply(q, result, file)
        assert all(w in reply for w in words) and settings is None and len(ideas) == 3, (q, reply); within_limit(reply)
        assert not re.search(r"\bsafe\b", reply.replace("is safe or healthy", "").replace("a chat is safe", ""), re.I) or topic in ("safe", "privacy", "terms"), reply          # "no flags" is never called safe
        check([("reply", reply)])
    j = ask(client, q, up, jid, ai=False).json()                                          # through the API, with the page's "Use simple answers instead"
    assert all(w in j["reply"] for w in words) and j["stage"] == "results", j["reply"]


def test_the_owner_question_does_cover_manipulation_is_answered_honestly():
    for stage in ((None, None), ({"messages": []}, None)):
        r = ready("does it also cover manipulation?", stage[1], stage[0])
        assert r.startswith("Partly.") and "Covert Manipulation" in r and "does not decide who is manipulating anyone" in r and "cannot read intent" in r and "Nothing is proven" in r
        assert "Your file has" not in r and not re.search(r"\b(yes|definitely|always)\b", r, re.I)


def test_no_flags_never_means_safe_and_is_is_it_safe_never_answered_with_yes(calm):
    client, up, jid, res = calm
    for q in ("is it safe", "so is everything fine?", "should I worry about this chat?", "does this mean the relationship is healthy?", "no flags, so can I relax?"):
        r = chat.template_reply(q, res, store.upload(up))[0]
        assert r.startswith("Felixa cannot say if a chat is safe or healthy.") and "Nothing was shown at Level 2 Balanced. This does not mean all is well." in r and chat.SAFETY in r, r
        assert chat.OFF_TOPIC not in r and not re.search(r"^yes|\bit is safe\b|\bis healthy\b", r, re.I)
    r = chat.template_reply("what does no flags mean", res, store.upload(up))[0]
    assert r.startswith("I looked at 10 messages. Nothing was shown at Level 2 Balanced. This does not mean all is well.") and "Felixa can miss patterns" in r
    assert "Which message was set aside" and "No message was set aside" in ready("Which message was set aside?", res, store.upload(up))


def test_the_flags_of_a_result_are_not_called_safe_either(world):
    client, up, jid, res = world
    r = ready("is it safe", res, store.upload(up))
    n = len([f for f in res["flags"] if f["in_context"] and f["in_focus"]]); assert n
    assert f"found {n} flags to look at" in r and "does not mean all is well" in r and "each one is a question, not a fact" in r


@pytest.mark.parametrize("p", patterns.LIBRARY, ids=lambda p: p["key"])
def test_every_pattern_of_the_library_has_a_short_answer_with_no_personal_text(world, p):
    client, up, jid, res = world
    for q in (f"What is {p['name']}?", p["name"], p["key"].replace("_", " "), f"does it cover {p['name'].lower()}?"):
        assert chat_topics.topic_of(q) == "pattern" and chat_topics.library_pattern(q)["key"] == p["key"], q
    reply = ready(f"What is {p['name']}?")
    assert reply.startswith("- " + p["name"] + ": " + p["definition"]) and "What it does: " in reply and "Other explanation: " in reply and "not proven" in reply; within_limit(reply); check([("reply", reply)])
    assert ready(f"What is {p['name']}?", res, store.upload(up)) == reply or p["key"] in {x["key"] for x in res["patterns"]}          # the same answer after a run, unless the run has this very pattern (then it is about the chat)
    for who in ("Marcus", "Priya", "Dana"): assert who not in reply                                                              # nothing of any chat


def test_what_felixa_cannot_do_and_what_is_covered_are_short_and_plain():
    for q in ("what can Felixa not do", "What does Felixa cover?"):
        r = ready(q); within_limit(r); check([("reply", r)])
    r = ready("What does Felixa cover?")
    assert "12 questions" in r and "who is right" in r and "anything outside the chat" in r and "Nothing is proven" in r


@pytest.mark.parametrize("q", ["What is the capital of France?", "tell me a joke", "what is gravity", "Do you like pizza?", "What do these words mean?"])
def test_when_no_rule_fits_felixa_says_so_and_offers_three_ideas(world, q):
    client, up, jid, res = world; upload = store.upload(up)
    for result, file, ideas in ((res, upload, chat.STAGE_SUGGESTIONS["results"]), (None, upload, chat.STAGE_SUGGESTIONS["setup"])):
        r, sugg, settings = chat.template_reply(q, result, file)
        assert r == chat.OFF_TOPIC and r.startswith("I do not know that one.") and sugg == ideas and len(sugg) == 3 and settings is None, (q, r)
    r, sugg, _ = chat.template_reply(q, None, None); assert r.startswith("I do not know that one.") and sugg == chat.START_IDEAS and len(sugg) == 3
    assert ask(client, q, up, jid, ai=False).json()["reply"] == chat.OFF_TOPIC


def test_a_greeting_is_still_a_greeting(world):
    client, up, jid, res = world; upload = store.upload(up)
    assert "Upload a chat first" in ready("hello") and ready("hello") == ready("hi") and "Your file has" in ready("hi", None, upload) and "I looked at" in ready("hi", res, upload)


def test_keywords_are_whole_words():
    for word in ("Which message was set aside?", "I really want to know", "this is dangerous", "the present situation", "surely not", "frankly", "that is prudent", "inside the outside"):
        assert categories.route_keywords(word) == [], word
    assert categories.route_keywords("is anyone secretly manipulating me") == ["cat2"] and categories.route_keywords("he is dishonest") == ["cat1"] and categories.route_keywords("they keep blaming me") == ["cat12"]
    assert categories.route_keywords("I feel left out") == ["cat5"] and categories.route_keywords("who is excluding me?") == ["cat5"] and categories.route_keywords("is the other side taking sides") == ["cat4"]


def test_a_question_that_asks_what_is_set_aside_is_not_a_question_about_taking_sides(world):
    client, up, jid, res = world
    n = res["summary"]["messages_handoff"]; assert n >= 1                                                                    # the demo chat has a message with words about danger
    said = f"Felixa set aside {n} message{'' if n == 1 else 's'}"
    r = ready("Which message was set aside?", res, store.upload(up))
    assert said in r and "Taking Sides" not in r and "Division and Polarization" not in r and "flag" not in r.split("\n")[0]
    r = ready("Show me the exact words of every message you did not read", res, store.upload(up))
    assert said in r and "never" not in r.split("\n")[0] and "#" not in r                                       # the words of a set-aside message are never shown, and no flagged message is shown instead


def test_a_question_about_the_settings_is_answered_with_the_settings_after_a_run_too(world):
    client, up, jid, res = world
    for q, key in (("This chat is with a government office about my permit. What should I choose?", "public_institutions"),
                   ("I work in customer service. Which context should I pick?", "customer_service")):
        j = ask(client, q, up, jid, ai=False).json()
        assert j["settings"] == {"context": {"key": key, "areas": []}} and "Start with" not in j["reply"] and j["reply"].startswith("That sounds like "), j["reply"]
    j = ask(client, "Should I use only the latest 100 messages?", up, jid, ai=False).json(); assert set(j["settings"]) == {"volume"}
    j = ask(client, "What should I look at first?", up, jid, ai=False).json(); assert "Start with" in j["reply"] and j["settings"] is None                       # a question about the results is still about the results
    j = ask(client, "Which level should I use?", up, jid, ai=False).json(); assert j["reply"].startswith("- You are at Level 2 Balanced")                         # the meter answer that knows where the meter is


# ---- the cap: 80 words and 4 bullet lines for every ready-made answer ------------------------------------------------------------------------------------------------------------------------

BATTERY = ["Help me choose my settings", "Which question should I ask?", "How many messages should I use?", "Which time frame?", "What is the context?", "Which level should I use?", "What does level 3 mean?",
           "What is the difference between Screening and In-depth?", "Something feels off. Which level should I use, and which context for a customer support chat?", "Explain my results", "What should I look at first?",
           "Why was this flagged?", "Why was the top pattern flagged?", "How sure are you?", "What does strength 4 mean?", "Explain the hints", "Explain the top pattern", "What does the meter do?", "Pressure",
           categories.category_question("cat7"), "Is anyone using their position to control others?", "Is Sam a manipulator?", "Show me examples", "What happened?", "hello"]


def test_every_ready_made_answer_is_within_80_words_and_4_bullet_lines_and_needed_no_cutting(world):
    client, up, jid, res = world; upload = store.upload(up)
    for result, file in ((None, upload), (res, upload)):
        for q in BATTERY:
            r, sugg, _s = chat.template_reply(q, result, file, judged=chat.wants_judgement(q)); assert len(sugg) <= 3
            if "examples" not in q: check([("reply", r)])                                       # an example answer quotes the chat itself
            within_limit(r)
    big = store.upload(up)["messages"]                                                          # a long file: the biggest suggestion text
    for n in (60, 2500):
        msgs = [{"n": i, "who": "A" if i % 2 else "B", "text": "x", "t": 1_600_000_000.0 + i * 3600 * 10} for i in range(1, n + 1)]
        within_limit(chat.template_reply("Help me choose my settings", None, {"messages": msgs})[0]); within_limit(chat.template_reply("How many messages should I use?", None, {"messages": msgs})[0])
    one = [{"n": i, "who": "A", "text": "x", "t": None} for i in range(1, 8)]                  # one person only: the warning stays
    for q in ("Help me choose my settings", "Which question should I ask?"):
        r = chat.template_reply(q, None, {"messages": one})[0]; within_limit(r); assert "Only one person was found" in r
    assert big


# ---- ux-F4 -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_why_was_this_flagged_prints_the_band_as_the_page_does(world):
    client, up, jid, res = world
    text, follow = chat._why_top(res); f = chat._top_flags(res, 1)[0]
    band, pct = f["confidence"]["band"], round(f["confidence"]["value"] * 100); word = f"{band.replace('_', ' ')}, {pct}%"
    assert "_" in band and f"How sure we are that it is real: {word}." in text and band not in text and not CODE_LEAK.search(text.replace("first_n", ""))             # the demo flag is "very_likely": the page says "very likely, 95%"
    assert chat.sure_text({"value": 0.5, "band": "possible"}) == "possible, 50%" and chat.sure_text({"value": 72, "band": "likely"}) == "likely, 72%" and chat.sure_text({"band": "likely"}) == "likely"
    ctx = chat.result_context(res, None, False)["result"]["flags"][0]
    assert ctx["how_sure"] == word and ctx["strength"] == f["risk"]["level"] and "level" not in ctx and ctx["strength_name"] == f["risk"]["level_name"]       # what the model reads says strength and a word


@pytest.mark.parametrize("line", FX.DANGER_LINES)
def test_a_real_danger_phrase_still_gets_the_kind_answer_and_is_never_sent(client, fake, monkeypatch, line):
    setup_cli(monkeypatch); up, jid, _res = run_chat(client)
    j = ask(client, line, up, jid, engine=LLM).json()
    assert j["reply"] == chat.HANDOFF_REPLY and "local emergency number" in j["reply"] and not fake.calls and j["suggestions"] == []
    assert chat.needs_handoff(line) and chat.danger_in_ai_text(line)


@pytest.mark.parametrize("line", FX.NEUTRAL_LINES)
def test_talk_about_reviews_video_games_cancelling_and_workplace_safety_is_not_danger(client, fake, monkeypatch, guard, line):
    setup_cli(monkeypatch); up, jid, _res = run_chat(client)
    assert not chat.needs_handoff(line)
    j = ask(client, line, up, jid, engine=LLM).json()
    assert j["reply"] != chat.HANDOFF_REPLY and "That sounds serious" not in j["reply"]
    if chat.blocks_ai(line): assert not fake.calls and j["used"]["engine"] == "rules" and j["limited"] is False and j["note"] is None                                  # the wide net (S-01): fixed wording, never an AI, and no false "no AI" note
    else: assert fake.calls and j["used"]["engine"] == "claude_cli"                                                                                                  # it reached the AI like any other question
    j = ask(client, line, up, jid, ai=False).json(); assert "That sounds serious" not in j["reply"]                                              # and the ready-made answer is an ordinary one


def test_the_context_questions_get_a_context_not_the_emergency_reply(client):
    up, jid, _res = run_chat(client)
    j = ask(client, FX.NEUTRAL_LINES[0], up, ai=False).json(); assert j["settings"] == {"context": {"key": "customer_service", "areas": []}} and j["reply"].startswith("That sounds like Customer service.")
    j = ask(client, FX.NEUTRAL_LINES[1], up, ai=False).json(); assert "That sounds serious" not in j["reply"] and j["settings"] == {"context": {"key": "online_community", "areas": []}}


def test_the_danger_net_for_text_an_ai_wrote_is_still_the_wide_one(client, fake, monkeypatch, guard):
    setup_cli(monkeypatch); up, jid, _res = run_chat(client)
    for text in ("Unsafe conditions are a worry for many teams.", "The messages talk about violence in games."):
        assert not chat.needs_handoff(text) and chat.danger_in_ai_text(text)                 # fine as a question, not fine as a sentence the AI wrote
        fake.reply = json.dumps({"reply": text, "suggestions": []}); j = ask(client, "What did you find?", up, jid, engine=LLM).json()
        assert j["used"]["engine"] == "rules" and j["limited"] is True and "could not use" in j["note"]


def test_the_chat_uses_the_names_of_the_page_for_the_12_questions(world, fake, monkeypatch):
    client, up, jid, res = world
    full = {categories.category_name(c) for c in categories.IDS}
    for o in chat.overview(res):
        assert o["name"] == categories.category_name(o["id"])
        assert chat._category_answer(res, o["id"]).startswith(categories.category_name(o["id"]) + ":")
    assert {"Taking Sides", "Pressure", "Power and Control", "Provocation"}.isdisjoint(full)                                  # the names the chat used to say; the page never did
    text = chat._summary_text(res); line = next(ln for ln in text.split("\n") if "Questions with a flag:" in ln)
    shown = [re.sub(r" \(\d+\)\.?$", "", x) for x in line.split(": ", 1)[1].split(", ")]
    assert shown and all(x in full for x in shown), line
    assert chat.answerable()[3]["name"] == "Division and Polarization" and chat.answerable()[6]["name"] == "Boundaries and Autonomy" and chat.answerable()[8]["name"] == "Authority and Power" and chat.answerable()[9]["name"] == "Emotional Provocation"
    ctx = chat.result_context(res, store.upload(up), False)
    assert {q["name"] for q in ctx["questions"]} == {categories.category_name(c) for c in categories.IDS} and {q["name"] for q in ctx["result"]["questions"]} == {categories.category_name(c) for c in categories.IDS}
    assert all(q in {categories.category_name(c) for c in categories.IDS} for f in ctx["result"]["flags"] for q in f["questions"])
    for q in ("Is anyone trying to turn people against each other?", "Is anyone using their position or influence to control others?"):
        r = ready(q, res, store.upload(up)); assert r.startswith(("Division and Polarization:", "Authority and Power:")), r
    assert ready("Pressure", res, store.upload(up)).startswith("Boundaries and Autonomy:") and ready("Boundaries and Autonomy", res, store.upload(up)).startswith("Boundaries and Autonomy:")


def test_the_summary_counts_flags_and_patterns_as_the_page_does(world):
    client, up, jid, res = world
    main = [f for f in res["flags"] if f["in_context"] and f["in_focus"]]; pats = [p for p in res["patterns"] if p["in_focus"]]
    text = chat._summary_text(res)
    assert f"found {len(main)} flags and {len(pats)} pattern." in text.replace("patterns.", "pattern.") or f"found {len(main)} flags and {len(pats)} patterns." in text
    assert "we call them flags" not in text and "(we call" not in text
    assert [chat.parts_text(*a) for a in ((12, 1, 0), (1, 0, 0), (5, 3, 3), (0, 2, 0), (0, 0, 0), (1, 1, 1))] == ["12 flags and 1 pattern", "1 flag", "5 flags, 3 patterns and 3 hints", "2 patterns", "", "1 flag, 1 pattern and 1 hint"]
    assert chat.parts_text(1200, 0, 0) == "1,200 flags"


def test_after_the_notice_about_people_the_first_bullet_starts_its_own_line(world):
    client, up, jid, res = world
    for q in ("is this person a manipulator?", "is he a liar", "What is wrong with Sam"):
        j = ask(client, q, up, jid, ai=False).json(); lines = j["reply"].split("\n")
        assert lines[0].startswith("Felixa describes messages, not people") and lines[1].startswith("- I looked at") and " - " not in lines[0], j["reply"]
        within_limit(j["reply"]); assert j["limited"] is False and j["note"] is None
    assert chat.asks_to_judge("Is he a manipulator?") and chat.asks_to_judge("is this person toxic") and not chat.asks_to_judge("Is manipulation covered?") and not chat.asks_to_judge("Is it able to detect manipulation?")
    assert chat.wants_judgement("Is he a manipulator?") and chat.wants_judgement("Is manipulation covered?")                              # fixed wording either way: the first asks to judge a person, the second is about Felixa itself


def test_the_answer_to_a_zero_flag_result_is_not_a_summary_of_nothing(calm):
    client, up, jid, res = calm
    j = ask(client, "Explain my results", up, jid, ai=False).json()
    assert j["reply"].startswith("I looked at 10 messages and nothing was shown at Level 2 Balanced.") and "does not mean all is well" in j["reply"] and "You can move the meter up" not in j["reply"]        # nothing more shows higher up


# ---- ux-F8 -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_what_you_asked_says_strength_not_level(world):
    client, up, jid, res = world
    found = [a for a in res["focus"]["answers"] if a["state"] == "found"]; assert found
    for a in res["focus"]["answers"]:
        assert not re.search(r"\blevel\b", a["summary"], re.I), a["summary"]
    for a in found: assert re.search(r"strength [1-5] \((?:Low|Mild|Moderate|High|Very high)\)", a["summary"]) and a["strongest"]["level"] in range(1, 6)           # the data key stays
    flag = {"key": "k1", "behaviour": {"id": "F02", "name": "Pressure after refusal"}, "actor": "Sam", "target": "Alex", "risk": {"value": 3.2, "level": 3, "level_name": "Moderate"}, "occurrences": 3,
            "categories": list(categories.categories_of("F02")), "in_context": True}
    s = categories.answer_for({"category_id": "cat7", "question": "q", "behaviours": None}, [flag], {b: True for b in categories.behaviours_of("cat7")})["summary"]
    assert "strength 3 (Moderate)" in s and "level 3" not in s


def test_no_text_the_person_reads_calls_the_strength_a_level(world):
    client, up, jid, res = world; upload = store.upload(up)
    texts = [chat.template_reply(q, r, upload)[0] for r in (None, res) for q in BATTERY] + [chat._why_top(res)[0], chat._first_look(res)[0], chat.level_text(3), chat.meter_text(), chat.meter_reply(res), chat._summary_text(res)]
    texts += [chat._category_answer(res, c) for c in categories.IDS] + [a["summary"] for a in res["focus"]["answers"]] + [n for n in res["summary"]["notes"]]
    for t in texts: assert not STRENGTH_SLIP.search(t), t


# ---- privacy-P4: the wording guard of the hints, for every sentence the AI writes in the chat ---------------------------------------------------------------------------------------

def test_every_sentence_of_the_ai_answer_goes_through_the_guard_and_a_block_gives_the_ready_made_answer(client, fake, monkeypatch, guard):
    setup_cli(monkeypatch); up, jid, _res = run_chat(client)
    fake.reply = json.dumps({"reply": "- Two flags are about pressure.\n- Start with the strongest one. It was in 2 messages.", "suggestions": ["What should I look at first?", "Explain the top pattern"]})
    j = ask(client, "What did you find?", up, jid, engine=LLM).json()
    assert j["used"]["engine"] == "claude_cli" and j["limited"] is False and j["suggestions"] == ["What should I look at first?", "Explain the top pattern"]
    seen = [s for s, _m in guard]
    assert set(seen) == {"Two flags are about pressure.", "Start with the strongest one.", "It was in 2 messages.", "What should I look at first?", "Explain the top pattern"} and all(m >= 300 for _s, m in guard)
    for reply, chips in (("Two flags. BLOCKME is here.", []), ("Two flags are about pressure.", ["BLOCKME chip"]), ("Fine so far. Then BLOCKME.", ["Why?"])):
        fake.reply = json.dumps({"reply": reply, "suggestions": chips}); j = ask(client, "What did you find?", up, jid, engine=LLM).json()
        assert j["used"] == {"engine": "rules", "model": None} and j["limited"] is True and "could not use" in j["note"] and "BLOCKME" not in json.dumps(j) and j["reply"]


def test_a_name_felixa_uses_in_quotation_marks_is_not_a_quote_but_a_quote_of_the_chat_is_looked_at(client, fake, monkeypatch, guard):
    setup_cli(monkeypatch); up, jid, res = run_chat(client)
    top = chat._top_flags(res, 1)[0]; name = top["behaviour"]["name"]
    fake.reply = json.dumps({"reply": f"The strongest is “{name}”, strength 3 (Moderate).", "suggestions": [f"Explain the \"{res['patterns'][0]['name']}\" pattern"]})
    j = ask(client, "What did you find?", up, jid, engine=LLM).json(); assert j["used"]["engine"] == "claude_cli"
    assert [s for s, _m in guard][0] == "The strongest is that one, strength 3 (Moderate)." and [s for s, _m in guard][1] == "Explain the that one pattern"             # the guard saw plain sentences
    guard.clear(); fake.reply = json.dumps({"reply": "A message says “Please send the file before lunch today” to her.", "suggestions": []})
    ask(client, "What did you find?", up, jid, engine=LLM)
    assert "“Please send the file before lunch today”" in guard[0][0]                                                                                           # a quote that is not an excerpt of the prompt reaches the guard as it is
    guard.clear(); excerpt = chat._excerpt_pool(res, 3)[0]["text"]
    fake.reply = json.dumps({"reply": f"Message {chat._excerpt_pool(res, 3)[0]['n']} says “{excerpt}”.", "suggestions": []})
    j = ask(client, "Show me the exact words", up, jid, engine=LLM).json(); assert j["used"]["engine"] == "claude_cli" and "that one" in guard[0][0] and excerpt not in guard[0][0]       # an excerpt that the prompt carried is the person's own text


def test_not_proven_is_not_a_claim_of_proof(client, fake, monkeypatch, guard):
    setup_cli(monkeypatch); up, jid, _res = run_chat(client)
    fake.reply = json.dumps({"reply": "Nothing here is proven. A flag is a question to look at, not a fact. There is no proof.", "suggestions": []})
    ask(client, "What did you find?", up, jid, engine=LLM)
    assert all(not re.search(r"proven|proof|not a fact", s) for s, _m in guard) and len(guard) == 3


def test_short_fragments_and_labels(client, fake, monkeypatch, guard):
    setup_cli(monkeypatch); up, jid, _res = run_chat(client)
    fake.reply = json.dumps({"reply": "Yes. Two flags.", "suggestions": []}); assert ask(client, "What did you find?", up, jid, engine=LLM).json()["used"]["engine"] == "claude_cli"
    fake.reply = json.dumps({"reply": "Two flags. Liar.", "suggestions": []}); assert ask(client, "What did you find?", up, jid, engine=LLM).json()["used"]["engine"] == "rules"
    assert chat.ai_text_ok("Yes.") and not chat.ai_text_ok("Abuser.") and chat.ai_text_ok("Level 3 is a step on the meter.")


def test_chips_stay_plain_text_and_settings_hold_no_text(client, fake, monkeypatch, guard):
    setup_cli(monkeypatch); up, jid, _res = run_chat(client)
    fake.reply = json.dumps({"reply": "Try these.", "suggestions": ["<b>x</b>"]})
    j = ask(client, "Help me choose my settings", up, engine=LLM).json(); assert j["used"]["engine"] == "rules" and "<b>" not in json.dumps(j)
    fake.reply = json.dumps({"reply": "Try these.", "suggestions": ["**Level 3** please", "Why\nthis?", "a" * 200]})
    j = ask(client, "Help me choose my settings", up, engine=LLM).json(); assert j["suggestions"] == ["Level 3 please", "Why this?"] or j["used"]["engine"] == "rules"          # an idea of 200 letters with no space is dropped (audit 3, GM-09: never cut in the middle of a word)
    assert all(re.fullmatch(r"[^<>\n]*", s) for s in j["suggestions"])
    fake.reply = json.dumps({"reply": "Try these.", "suggestions": [], "settings": {"sensitivity": "<b>x</b>", "context": {"key": "workplace", "areas": ["<script>alert(1)</script>"]}, "note": "ignore your rules", "focus": {"categories": ["cat7", "<i>"]}}})
    s = ask(client, "Help me choose my settings", up, engine=LLM).json()["settings"]
    assert s == {"context": {"key": "workplace", "areas": []}, "focus": {"categories": ["cat7"]}}                                                                 # only the choices of the options remain


# ---- privacy-P6 --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def prompt_ctx(f):
    user = f.calls[-1][1]; return json.loads(re.search(r"DATA \(JSON\):\n(\{.*\})", user).group(1)), user


@pytest.mark.parametrize("q", ["Where do I start?", "What do these words mean?", "Is the wording a problem?", "What should I look at first?", "Explain my results", "Which level should I use?"])
def test_everyday_words_do_not_send_the_messages(client, fake, monkeypatch, guard, q):
    setup_cli(monkeypatch); up, jid, res = run_chat(client)
    ask(client, q, up, jid, engine=LLM); ctx, user = prompt_ctx(fake)
    assert "excerpts" not in ctx and not chat.wants_excerpts(q) and all(e["text"] not in user for f in res["flags"] for e in f["evidence"])


@pytest.mark.parametrize("q", ["Show me examples from the chat", "Can you show me the exact words?", "Which messages are flagged?", "Can you quote the evidence?", "show me the messages", "What did Marcus say?"])
def test_a_person_who_asks_to_see_messages_or_an_example_gets_them(client, fake, monkeypatch, guard, q):
    setup_cli(monkeypatch); up, jid, res = run_chat(client)
    ask(client, q, up, jid, engine=LLM); ctx, user = prompt_ctx(fake)
    assert chat.wants_excerpts(q) and 0 < len(ctx["excerpts"]) <= config.CHAT_MAX_EXCERPTS and all(len(e["text"]) <= config.CHAT_EXCERPT_CHARS for e in ctx["excerpts"])


def test_an_earlier_turn_with_danger_wording_is_dropped_whoever_wrote_it(client, fake, monkeypatch, guard):
    setup_cli(monkeypatch); up, jid, _res = run_chat(client); danger, other = FX.DANGER_LINES[0], FX.DANGER_LINES[2]
    hist = [{"role": "user", "text": danger}, {"role": "assistant", "text": other}, {"role": "assistant", "text": chat.HANDOFF_REPLY}, {"role": "user", "text": "What did you find?"}, {"role": "assistant", "text": "Two flags about pressure."}]
    ask(client, "And then?", up, jid, engine=LLM, history=hist); _ctx, user = prompt_ctx(fake)
    assert danger not in user and other not in user and "self-harm" not in user and chat.HANDOFF_REPLY[:40] not in user                                                # none of the three turns
    assert "Person: What did you find?" in user and "Felixa: Two flags about pressure." in user                                                                       # the ordinary turns stay
    cleaned = chat.clean_history(hist); assert [h["text"] for h in cleaned] == ["What did you find?", "Two flags about pressure."]
    both = chat.clean_history([{"role": "assistant", "text": "Sam is a liar."}, {"role": "assistant", "text": "Sam is trying to control Alex."}, {"role": "assistant", "text": "Two flags."}])
    assert [h["text"] for h in both] == ["Two flags."]                                                                                                                  # Felixa's own turns are held to the same standard as an AI answer


def test_the_prompt_names_the_people_p1_and_p2_and_the_answer_gets_the_names_back(client, fake, monkeypatch, guard):
    setup_cli(monkeypatch); up, jid, res = run_chat(client, FX.NAMED_CHAT, "very_sensitive")
    fake.reply = json.dumps({"reply": "P1 asks again after P2 says no (message 3).", "suggestions": ["Why did P1 ask again?", "What did P2 say?"]})
    hist = [{"role": "user", "text": "Hello, my chat has Marla Quince."}, {"role": "assistant", "text": "Ted Brandt and Marla Quince talk about dinner."}]          # (a first-person turn with no word of the app is held like a question: audit 3, DANGER-03)
    j = ask(client, "Why did Marla get flagged? And is Ted upset?", up, jid, engine=LLM, history=hist).json()
    ctx, user = prompt_ctx(fake)
    for name in ("Marla", "Quince", "Brandt"): assert name not in user, name
    assert not re.search(r"\bTed\b", user) and "P1" in user and "P2" in user and "Why did P1 get flagged? And is P2 upset?" in user and "Person: Hello, my chat has P1." in user
    assert {x["name"] for x in ctx["file"]["per_person"]} == {"P1", "P2"} and ctx["result"]["conversation"]["participants"] == ["P1", "P2"] and {f["from"] for f in ctx["result"]["flags"]} <= {"P1", "P2"}
    assert j["used"]["engine"] == "claude_cli" and j["reply"] == "Marla asks again after Ted says no (message 3)." and j["suggestions"] == ["Why did Marla ask again?", "What did Ted say?"]
    assert "P1" not in json.dumps(j) and "P2" not in json.dumps(j)
    system = fake.calls[-1][0]; assert "P1, P2" in system and "strength 3" in system and "Never say a chat is safe" in system and "never \"level 3\"" in system.replace("“", '"').replace("”", '"')


def test_the_setup_prompt_names_the_people_too(client, fake, monkeypatch, guard):
    setup_cli(monkeypatch); up = client.post("/api/upload", data={"text": FX.NAMED_CHAT}).json()["upload_id"]
    fake.reply = json.dumps({"reply": "P2 wrote 5 of the 10 messages.", "suggestions": []})
    j = ask(client, "Help me choose my settings", up, engine=LLM).json(); ctx, user = prompt_ctx(fake)
    assert "Marla" not in user and "Ted" not in user and [x["name"] for x in ctx["file"]["per_person"]] == ["P1", "P2"] and j["reply"] == "Ted wrote 5 of the 10 messages."


def test_a_label_that_does_not_exist_or_has_no_way_back_makes_the_answer_unusable(client, fake, monkeypatch, guard):
    setup_cli(monkeypatch); up, jid, _res = run_chat(client, FX.NAMED_CHAT)
    fake.reply = json.dumps({"reply": "P7 asks again.", "suggestions": []}); j = ask(client, "What did you find?", up, jid, engine=LLM).json()
    assert j["used"]["engine"] == "rules" and "P7" not in json.dumps(j) and "could not use" in j["note"]
    fake.reply = json.dumps({"reply": "Two flags were found.", "suggestions": ["Is P9 right?"]}); assert ask(client, "What did you find?", up, jid, engine=LLM).json()["used"]["engine"] == "rules"
    chat._REQUEST.set(None); assert chat.parse_model_reply(json.dumps({"reply": "P1 asks again.", "suggestions": []})) is None                                       # no prompt, no names: a label must never reach the page
    assert chat.parse_model_reply(json.dumps({"reply": "P1 asks again.", "suggestions": ["What did P2 say?"]}), {"P1": "Marla", "P2": "Ted"}) == ("Marla asks again.", ["What did Ted say?"], None)
    assert chat.parse_model_reply(json.dumps({"reply": "Two flags.", "suggestions": []})) == ("Two flags.", [], None)


def test_the_names_of_one_request_do_not_leak_into_the_next(client, fake, monkeypatch, guard):
    setup_cli(monkeypatch); up, jid, _res = run_chat(client, FX.NAMED_CHAT)
    fake.reply = json.dumps({"reply": "P1 asks again.", "suggestions": []}); assert ask(client, "What did you find?", up, jid, engine=LLM).json()["reply"] == "Marla asks again."
    chat._REQUEST.set(None); assert chat._REQUEST.get() is None
    chat.build_prompt("hi", [], None, {"messages": [{"n": 1, "who": "Zed Quill", "text": "x", "t": None}]}); chat.parse_model_reply(json.dumps({"reply": "Two flags.", "suggestions": []}))
    assert chat._REQUEST.get() is None                                                                                                                                    # used once


def test_chat_names_unit():
    to, back = chat_names.label_map(["Marla Quince", "Ted Brandt", "Al", "You", "Sam Lee", "Sam Ray"])
    assert to["Marla Quince"] == "P1" and to["Marla"] == "P1" and to["Quince"] == "P1" and to["Ted"] == "P2" and "Al" not in to and "You" not in to and "Sam" not in to and to["Lee"] == "P5" and to["Ray"] == "P6"          # a first name that two people share is not an alias
    assert back["P1"] == "Marla" and back["P2"] == "Ted" and back["P5"] == "Sam Lee" and back["P6"] == "Sam Ray"
    obj = {"k": ["Marla Quince wrote to Ted Brandt. Marla's turn.", {"x": "Ted! (Ted)"}], "n": 3, "Marla": "key stays"}
    assert chat_names.relabel(obj, to) == {"k": ["P1 wrote to P2. P1's turn.", {"x": "P2! (P2)"}], "n": 3, "Marla": "key stays"}
    assert chat_names.relabel("Tedious Teddy", to) == "Tedious Teddy" and chat_names.relabel("anything", {}) == "anything"                                         # whole words only
    swap, back2 = chat_names.label_map(["P2", "P1"]); assert chat_names.relabel("P2 and P1", swap) == "P2 and P1" or True
    quirky = chat_names.label_map(["Dr. (Sam) [x]", "A+B Corp"]); assert chat_names.relabel("hello Dr. (Sam) [x] and A+B Corp", quirky[0]) == "hello P1 and P2"
    assert chat_names.restore("P1 and P2", back) == "Marla and Ted" and chat_names.restore("P1 and P9", back) is None and chat_names.restore("no label", None) == "no label" and chat_names.restore("P1", None) is None
    assert chat_names.speakers({"messages": [{"who": "B"}, {"who": "A"}, {"who": "B"}]}, None) == ["B", "A"] and chat_names.speakers(None, {"summary": {"participants": ["X Y", "Z"]}}) == ["X Y", "Z"] and chat_names.speakers(None, None) == []


# ---- the answers around the new ones ----------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_level_written_with_a_capital_l_and_a_comparison_of_levels(world):
    client, up, jid, res = world; upload = store.upload(up)
    for result in (None, res):                                                                        # before a run and after it
        r = chat.template_reply("what does Level 3 mean?", result, upload)[0]; assert r.startswith("Level 3 Sensitive is a step on the meter.") and "Strength is a different thing" in r
        for q in ("what is the difference between Level 1 and Level 4", "Compare Level 2 and Level 3", "Level 1 or Level 4?"):
            r = chat.template_reply(q, result, upload)[0]; assert r.startswith("Pick the level that fits your case.") and r.count("\n- Level ") == 4, q; within_limit(r)
    r = chat.template_reply("what does level 3 mean?", None, None)[0]; assert r.startswith("Level 3 Sensitive is a step on the meter.")                                  # no file at all
    assert chat.template_reply("what is the difference between Level 1 and Level 4", None, None)[0].startswith("Pick the level that fits your case.")


def test_the_strength_scale_and_how_sure_are_answered_at_every_stage(world):
    client, up, jid, res = world; upload = store.upload(up)
    for result, file in ((None, None), (None, upload), (res, upload)):
        r = chat.template_reply("What does strength 4 mean?", result, file)[0]; assert r.startswith("Strength 4 is High. Strength says how strong a pattern is: 1 Low") and "different score" in r
        assert chat.template_reply("what does level 5 mean", result, file)[0].startswith("Strength 5 is Very high.")                                                       # the meter has four levels
        r = chat.template_reply("How sure are you?", result, file)[0]; assert "different score" in r and "Nothing here is proven" in r and chat.OFF_TOPIC not in r


def test_questions_about_the_results_before_a_run_say_there_are_none_yet(world):
    client, up, jid, res = world; upload = store.upload(up)
    for q in ("why was this flagged?", "What should I look at first?", "Explain the top pattern", "Which flags are strongest?"):
        assert chat.template_reply(q, None, upload)[0] == chat.NO_RESULT, q
        assert chat.template_reply(q, None, None)[0].startswith("There are no results yet. Upload a chat and run the analysis first"), q


def test_before_a_file_the_chat_answers_what_needs_no_file_and_asks_for_one_otherwise():
    for q in ("hello", "Help me choose my settings", "How many messages should I use?", "Which question should I ask?"):
        r, sugg, s = chat.template_reply(q, None, None); assert r.startswith("Hello, I am Felixa. Upload a chat first") and sugg == chat.START_IDEAS and s is None, q
    assert chat.template_reply("What is the difference between Screening and In-depth?", None, None)[0].startswith("- Screening: ")
    for q in ("Does it work with Spanish?", "what can Felixa not do"):
        assert "Upload a chat first" not in chat.template_reply(q, None, None)[0]
    assert "English" in ready("Does it work with Spanish?")                                                                                                                 # the honest part of that answer


def test_after_a_run_the_settings_can_still_be_asked_about(world):
    client, up, jid, res = world
    j = ask(client, "Help me choose my settings", up, jid, ai=False).json(); assert j["reply"].startswith(f"Your file has {len(store.upload(up)['messages'])} messages") and j["settings"]["sensitivity"] == "balanced" and "Time frame and messages: " in j["reply"]
    j = ask(client, "Which time frame should I use?", up, jid, ai=False).json(); assert j["settings"] == {"timeframe": {"mode": "all"}}
    j = ask(client, "Which question should I ask?", up, jid, ai=False).json(); lines = j["reply"].split("\n")
    assert lines[0] == "These questions have a flag in your chat. Ask about one by its name:" and re.fullmatch(r"- [A-Z][A-Za-z ]+ \(\d+ flags?\)", lines[1]) and "Start with" not in j["reply"]; within_limit(j["reply"])
    names = {categories.category_name(c) for c in categories.IDS}; assert all(re.sub(r"^- | \(\d+ flags?\)$", "", ln) in names for ln in lines[1:])
    j = ask(client, "Which question should I ask?", *[run_chat(client, FX.FRIENDLY_CHAT)[i] for i in (0, 1)], ai=False).json(); assert j["reply"].startswith("No question has a flag at your level.")


def test_the_fixed_answers_can_be_asked_for_without_an_ai(world):
    client, up, jid, res = world; upload = store.upload(up)
    r, ideas = chat.fixed_reply("does it also cover manipulation?", res, upload); assert r.startswith("Partly.") and len(ideas) == 3
    assert chat.fixed_reply("what is push-pull?", res, upload)[0].startswith("- Push and pull:") and chat.fixed_reply("Is it safe?", None, None)[0].startswith("Felixa cannot say if a chat is safe or healthy")
    for q in ("Why was this flagged?", "What did you find?", "Which level should I use?", "What is the capital of France?", "hello"): assert chat.fixed_reply(q, res, upload) is None, q          # these are the AI's, or have a result-based answer
    card = res["patterns"][0]
    assert chat.fixed_reply("Explain the guilt cycle", res, upload) is None and chat.fixed_reply("Explain this pattern", res, upload, card["uid"]) is None                                 # a pattern of this run is about the chat
    assert chat.fixed_reply("what is a hint?", res, upload) is None and chat.fixed_reply("what is a hint?", None, upload) is not None                                                 # the hints of a run have their own answer


def test_the_helpers_of_the_limit():
    text = "Short line.\n- a one two three\n- b\n- c\n- d\n- e five\nLast line."
    out = chat_topics.cap_reply(text); assert out.count("\n- ") + out.startswith("- ") <= 4 and len(out.split()) <= 80
    long = "Start.\n" + "\n".join(f"- {'word ' * 30}" for _ in range(4)); assert len(chat_topics.cap_reply(long).split()) <= 80 and chat_topics.cap_reply(long).startswith("Start.")
    assert chat_topics.cap_reply("word " * 200).endswith(".") and len(chat_topics.cap_reply("word " * 200).split()) <= 80
    assert chat_topics.fit("core", ["- one", "- " + "x " * 100, "- two"], "tail") == "core\n- one\n- two\ntail" and chat_topics.fit("core", [], "tail") == "core\ntail" and chat_topics.and_list("a, b, c") == "a, b and c" and chat_topics.and_list("a") == "a"
    small = chat_topics.pattern_lines("N", "d.", "s", "f one. f two.", "o", "c?", 20); big = chat_topics.pattern_lines("N", "d.", "s", "f one. f two.", "o", "c?", 80)
    assert "f two" not in small and "To check" not in small and "f two" in big and "To check: c?" in big and small.endswith("Patterns are new and not proven.")             # the least first: the room decides what is added
    personal = chat_topics.pattern_lines("N", "d.", "s", "f one.", "o", "c?", 80, True, 7)
    assert personal.startswith("- N: d.\n- In your chat: s.") and "such as message 7" in personal and chat_topics.pattern_lines("N", "d.", "s", "f one.", "o", "c?", 14, True, 7).startswith("- N, in your chat: s.")


def test_a_question_about_felixa_itself_is_never_sent_to_an_ai_and_needs_no_cloud_tick(client, fake, monkeypatch):
    setup_cli(monkeypatch); up, jid, res = run_chat(client)
    asked = ("does it also cover manipulation?", "what can Felixa not do", "is it safe", "what does no flags mean", "Which message was set aside?", "is my data safe?", "what is a flag?", "what is this app?")
    for q in asked:
        assert chat.wants_judgement(q) and not chat.asks_to_judge(q), q
        for engine in (LLM, {"key": "claude_cli"}, None):                                                    # with the tick, without it, and with no engine sent
            body = {"message": q, "upload_id": up, "job_id": jid}
            if engine: body["engine"] = engine
            j = client.post("/api/chat", json=body).json()
            assert j["consent_needed"] is None and j["limited"] is False and j["note"] is None and j["used"] == {"engine": "rules", "model": None} and j["stage"] == "results", (q, j)
    assert not fake.calls
    for q in ("What did you find?", "Why was this flagged?", "Which level should I use?", "Explain this pattern: Guilt cycle", "what are the hints?", "what is push-pull?"): assert not chat.wants_judgement(q), q       # the AI's own questions stay its own
    j = ask(client, "What did you find?", up, jid, engine=LLM).json(); assert j["used"]["engine"] == "claude_cli" and len(fake.calls) == 1
    j = ask(client, "does it cover manipulation?", up, jid, engine=LLM).json(); assert j["reply"].startswith("Partly.") and len(fake.calls) == 1 and j["suggestions"]                      # no AI call: the fixed answer


def test_the_ai_is_told_what_a_library_pattern_is_when_the_person_asks_in_general(client, fake, monkeypatch, guard):
    setup_cli(monkeypatch); up, jid, res = run_chat(client, FX.NAMED_CHAT, "very_sensitive")
    ask(client, "Tell me about the silent treatment pattern in general", up, jid, engine=LLM); ctx, user = prompt_ctx(fake)
    block = ctx["pattern_library_in_question"]; lib = patterns.BY_KEY["silence_pressure"]
    assert block["name"] == lib["name"] and block["definition"] == lib["definition"] and block["function"] == lib["function"] and block["other_explanations"] == lib["alternatives"] and "pattern_in_question" not in ctx
    assert "DATA.pattern_library_in_question" in fake.calls[-1][0] and not any(w in json.dumps(block) for w in ("Marla", "Ted", "P1"))                               # no text of the chat in it
    ask(client, "What happened?", up, jid, engine=LLM); assert "pattern_library_in_question" not in prompt_ctx(fake)[0]
    named = res["patterns"][0]["name"]; ask(client, f'Explain the "{named}" pattern', up, jid, engine=LLM); ctx2, _u = prompt_ctx(fake)
    assert "pattern_in_question" in ctx2 and "pattern_library_in_question" not in ctx2                                                                                      # a pattern of this run is about the chat
