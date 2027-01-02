"""Explain this pattern: the chat is told about ONE pattern (its name, how it works, the steps in this chat with message numbers, what it does, other explanations, what to check, the counter-evidence, and at most 12
short excerpts of its own evidence) and nothing else of the chat. Answers are plain, describe messages, never label a person and never say what a person wants or means. Pretend callers only."""
import json, re
import pytest

from conftest import analyse_body, wait_job
from ptb_app import callers, chat, config
from test_chat import Fake, fake, ask, setup_cli, LLM, PERSON, KEYS                    # the pretend caller and the helpers of the chat tests
from test_plain_language import check



@pytest.fixture(autouse=True)
def _first_look(monkeypatch):
    monkeypatch.setenv("PTB_FIRST_LOOK", "1")

@pytest.fixture()
def run(client):
    """(upload id, job id, result) of the demo chat with the word rules and the Very sensitive choice, so that there are several patterns."""
    up = client.post("/api/demo").json()["upload_id"]
    jid = client.post("/api/analyse", json=analyse_body(up, sensitivity="very_sensitive")).json()["job_id"]; res = wait_job(client, jid)["result"]; return up, jid, res


def prompt_data(f):
    user = f.calls[-1][1]; return json.loads(user[user.index("DATA (JSON):\n") + len("DATA (JSON):\n"):user.index("\n\n", user.index("DATA (JSON):"))]), user


def test_the_ai_is_sent_that_one_pattern_and_only_its_evidence(client, run, fake, monkeypatch):
    setup_cli(monkeypatch); up, jid, res = run; card = next(p for p in res["patterns"] if p["key"] == "guilt_cycle")
    fake.reply = json.dumps({"reply": "- It starts when one side asks and the other says no (message 2).\n- Then the asking side shows hurt.", "suggestions": ["What should I check?"]})
    j = ask(client, "Explain this pattern: " + card["name"], up, jid, engine=LLM, pattern_id=card["uid"]).json()
    assert j["limited"] is False and j["used"]["engine"] == "claude_cli" and j["reply"].startswith("- It starts when") and set(j) == KEYS
    data, user = prompt_data(fake); block = data["pattern_in_question"]
    assert block["name"] == card["name"] and block["key"] == "guilt_cycle" and block["function"] == card["function"] and block["other_explanations"] == card["alternatives"] and block["what_to_check"] == card["what_to_check"]
    assert [s["message"] for s in block["steps_in_this_chat"]] == [s["n"] for s in card["mechanism"]["steps"]] and all(s["kind"] in ("ask", "limit", "guilt", "pull", "other") for s in block["steps_in_this_chat"])
    assert block["how_it_works_in_general"] == card["mechanism"]["generic_steps"] and block["from_message"] == card["span"]["from_n"] and block["to_message"] == card["span"]["to_n"]
    own = {e["excerpt"] for e in card["evidence"]} | {e["excerpt"] for e in card["counter_evidence"]}
    assert "excerpts" not in block and all(set(x) == {"message", "from"} for x in block["counter_evidence"]) and own and not any(t and t in user for t in own)          # S-14: short quotes go only when the person asks for them
    others = {e["excerpt"] for p in res["patterns"] if p["key"] != "guilt_cycle" for e in p["evidence"]} - own
    assert others and not any(t and t in user for t in others)                                                       # the other patterns' own texts are not in what was sent
    assert "excerpts" not in data and "pattern_in_question" in user and "DATA.pattern_in_question" in fake.calls[-1][0]                                 # the system text says what to do with it
    ask(client, "Show me an example of this pattern: " + card["name"], up, jid, engine=LLM, pattern_id=card["uid"])                                  # asked for: now the pattern's own evidence goes, at most 12 short excerpts
    data, user = prompt_data(fake); ex = data["pattern_in_question"]["excerpts"]
    assert 0 < len(ex) <= config.CHAT_MAX_EXCERPTS == 12 and {e["message"] for e in ex} <= {e["n"] for e in card["evidence"]} and all(len(e["text"]) <= config.CHAT_EXCERPT_CHARS for e in ex)


def test_the_page_may_send_the_short_id_too_and_an_unknown_one_is_just_ignored(client, run, fake, monkeypatch):
    setup_cli(monkeypatch); up, jid, res = run
    ask(client, "Explain this pattern", up, jid, engine=LLM, pattern_id=res["patterns"][1]["id"]); assert prompt_data(fake)[0]["pattern_in_question"]["key"] == res["patterns"][1]["key"]
    r = ask(client, "What happened?", up, jid, engine=LLM, pattern_id="no-such-pattern"); assert r.status_code == 200 and "pattern_in_question" not in prompt_data(fake)[0]
    assert ask(client, "Explain this pattern", up, jid, engine=LLM, pattern_id="x" * 121).status_code == 422
    ask(client, "What happened?", up, jid, engine=LLM); assert "pattern_in_question" not in prompt_data(fake)[0]


def test_at_most_twelve_short_excerpts_whatever_the_pattern_holds():
    p = {"name": "Pressure loop after a no", "key": "pressure_loop", "definition": "d", "confidence": "clear", "strength": 5, "source": "rules", "roles": {"asking": "Sam"}, "role_labels": {"asking": "the one asking"},
         "mechanism": {"steps": [{"label": "Asks", "type": "ask", "who": "Sam", "n": i, "what_happens": "Sam asks"} for i in range(1, 7)], "generic_steps": ["a", "b", "c"]}, "repeats": 5, "span": {"from_n": 1, "to_n": 60},
         "function": "f", "why_confusing": "w", "alternatives": ["x", "y"], "what_to_check": ["c1", "c2"], "counter_evidence": [{"n": 9, "who": "Alex", "excerpt": "ok " * 100}],
         "evidence": [{"n": i, "who": "Sam", "role": "asking", "excerpt": "word " * 100} for i in range(1, 31)]}
    b = chat.pattern_block(p, True); assert len(b["excerpts"]) == 12 and all(len(e["text"]) <= 200 for e in b["excerpts"]) and len(b["counter_evidence"][0]["text"]) <= 200
    assert chat.find_pattern({"patterns": [dict(p, id="p1", uid="u-1")]}, "u-1")["key"] == "pressure_loop" and chat.find_pattern({"patterns": [dict(p, id="p1", uid="u-1")]}, "p1") and chat.find_pattern({"patterns": []}, "p1") is None
    assert chat.find_pattern(None, "p1") is None and chat.find_pattern({"patterns": [p]}, None) is None


@pytest.mark.parametrize("bad", ["Yes, Sam is a manipulator.", "This pattern shows a toxic person.", "Sam is trying to control Alex with these messages.", "Sam wants to pressure Alex into saying yes.",
                                 "The messages are on purpose.", "Alex was deliberately cold.", "The sender intends to make Alex feel guilty."])
def test_a_reply_that_labels_a_person_or_says_what_someone_wants_is_replaced_by_the_ready_made_answer(client, run, fake, monkeypatch, bad):
    setup_cli(monkeypatch); up, jid, res = run; card = res["patterns"][0]; fake.reply = json.dumps({"reply": bad, "suggestions": []})
    j = ask(client, "Explain this pattern", up, jid, engine=LLM, pattern_id=card["uid"]).json()
    assert j["limited"] is True and j["used"]["engine"] == "rules" and card["name"] in j["reply"] and bad not in j["reply"] and not PERSON.search(j["reply"])


def test_a_good_reply_is_kept_and_cut_to_plain_short_text(client, run, fake, monkeypatch):
    setup_cli(monkeypatch); up, jid, res = run; card = res["patterns"][0]
    fake.reply = json.dumps({"reply": "**Here is what happens.** " + " ".join(f"Step {i} is a message that asks again." for i in range(1, 40)), "suggestions": ["a", "b", "c", "d"]})
    j = ask(client, "Explain this pattern", up, jid, engine=LLM, pattern_id=card["uid"]).json()
    assert j["limited"] is False and "**" not in j["reply"] and len(j["reply"].split()) <= chat.MAX_WORDS and len(j["suggestions"]) == 3


# ---- ready-made answers ---------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_without_an_ai_the_answer_is_the_pattern_in_plain_words(client, run):
    up, jid, res = run; card = next(p for p in res["patterns"] if p["key"] == "guilt_cycle")
    j = ask(client, "Explain this pattern: " + card["name"], up, jid, pattern_id=card["uid"]).json(); reply = j["reply"]
    assert j["limited"] is True and j["note"] == chat.NO_AI_NOTE and j["used"] == {"engine": "rules", "model": None}
    assert reply.startswith("- " + card["name"]) and "in your chat: " in reply and re.search(r"\(message \d+\)", reply)                      # the steps in this chat, with their message numbers
    assert "What it does: " in reply and card["function"].split(".")[0] in reply and "Other explanation: " in reply and "not proven" in reply and not PERSON.search(reply)
    assert len(reply.split()) <= 80 and reply.count("\n- ") <= 3 and len(j["suggestions"]) <= 3 and "Explain the top pattern" in j["suggestions"]          # the limit of a ready-made answer: 80 words, 4 bullet lines
    check([("reply", reply), *[("s", s) for s in j["suggestions"]]])


def test_the_ready_made_answer_follows_the_pattern_asked_for_and_mentions_counter_evidence(run):
    up, jid, res = run; p = dict(res["patterns"][1], counter_evidence=[{"n": 5, "who": "Alex", "excerpt": "I did enjoy it."}])
    reply, sugg, sett = chat.template_reply("Explain this pattern", dict(res, patterns=[res["patterns"][0], p]), {"messages": []}, pattern_id=p["uid"])
    assert reply.startswith("- " + p["name"]) and "Some messages point the other way, such as message 5." in reply and sett is None and len(reply.split()) <= 80
    first, _s, _x = chat.template_reply("Explain this pattern", res, {"messages": []}); assert first.startswith("- " + res["patterns"][0]["name"]) and "such as message" not in first          # no id: the top pattern, with no counter-evidence of its own


def test_the_first_look_is_called_the_first_look(run):
    up, jid, res = run
    reply, _s, _x = chat.template_reply("Explain this pattern", dict(res, stage="rules"), {"messages": []}, pattern_id=res["patterns"][0]["uid"]); assert reply.startswith(chat.STILL_READING_SHORT + "\n- ")
    ctx = chat.result_context(dict(res, stage="rules"), None, False, None, res["patterns"][0]["uid"]); assert ctx["result_stage"] == "first look" and ctx["pattern_in_question"]["name"] == res["patterns"][0]["name"]
    assert "result_stage" not in chat.result_context(res, None, False)


def test_the_explain_suggestion_is_offered_in_the_results_stage(client, run):
    up, jid, res = run
    j = ask(client, "Explain my results", up, jid).json(); assert "Explain the top pattern" in j["suggestions"] and chat.STAGE_SUGGESTIONS["results"] == ["Explain my results", "What should I look at first?", "Explain the top pattern"]
    j = ask(client, "Explain the top pattern", up, jid).json(); assert j["reply"].startswith("- " + res["patterns"][0]["name"]) and j["stage"] == "results"


def test_a_pattern_asked_about_while_the_job_is_still_running_uses_the_first_look(client, monkeypatch):
    import threading
    from aifakes import PretendModel
    gate = threading.Event(); model = PretendModel(gate=gate); monkeypatch.setattr(config, "claude_cli_path", lambda: "/x/claude"); monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: model if key != "rules" else None)
    text = "\n".join(f"{'Sam Lee' if i % 2 else 'Alex Rowe'}: {t}" for i, t in enumerate(["Can we have dinner on Friday please?", "I already have plans, not like this.", "Please, one more dinner.", "Not right now.", "Please say yes.",
                                                                                          "I need clarity, not persuasion.", "Can we meet Tuesday then?", "I'm going to step back."], 1)) + "\n"
    up = client.post("/api/upload", data={"text": text}).json()["upload_id"]
    jid = client.post("/api/analyse", json=analyse_body(up, engine={"key": "claude_cli", "consent_cloud": True}, sensitivity="very_sensitive")).json()["job_id"]
    import time
    for _ in range(300):
        j = client.get(f"/api/jobs/{jid}").json()
        if "result_partial" in j: break
        time.sleep(0.02)
    card = j["result_partial"]["patterns"][0]
    r = ask(client, "Explain this pattern", up, jid, pattern_id=card["uid"], ai=False).json(); gate.set(); wait_job(client, jid, 30)
    assert r["stage"] == "results" and r["reply"].startswith(chat.STILL_READING_SHORT) and card["name"] in r["reply"]


def test_the_pages_own_question_names_the_pattern_and_that_is_enough(client, run, fake, monkeypatch):
    """The button of the page asks: Explain the "<name>" pattern in messages A to B. No id needed: the name (and the messages, for two of the same name) find the pattern."""
    setup_cli(monkeypatch); up, jid, res = run
    two = [p for p in res["patterns"] if p["key"] == "pressure_loop"]; assert len(two) == 2 and two[0]["name"] == two[1]["name"] and (two[0]["span"] != two[1]["span"])
    for card in two:
        ask(client, f'Explain the "{card["name"]}" pattern in messages {card["span"]["from_n"]} to {card["span"]["to_n"]}.', up, jid, engine=LLM)
        block = prompt_data(fake)[0]["pattern_in_question"]; assert (block["from_message"], block["to_message"]) == (card["span"]["from_n"], card["span"]["to_n"]) and block["name"] == card["name"]
    j = ask(client, 'Explain the "Guilt cycle" pattern.', up, jid, ai=False).json(); assert j["reply"].startswith("- Guilt cycle, in your chat: ") and "(message " in j["reply"]
    ask(client, "What should I look at first?", up, jid, engine=LLM); assert "pattern_in_question" not in prompt_data(fake)[0]                  # no name, no id: the general answer
    assert chat.pick_pattern(res, None, 'Explain the "Pressure loop after a no" pattern.')["uid"] == two[0]["uid"] and chat.pick_pattern(res, None, "hello") is None and chat.pick_pattern(None, "x", "hello") is None
    assert chat.pick_pattern(res, two[1]["uid"], "Explain the \"Guilt cycle\" pattern")["uid"] == two[1]["uid"]                                              # an id beats a name
