"""Third audit of Ask Felixa (CO-01, DANGER-03, GM-02, CO-02, GM-09, DANGER-08, DANGER-09, DANGER-13, V2-REG-HOWTO, V2-REG-LANG). Pretend callers and made-up chats only; no network, no real model.

Every end-to-end test that reaches the wording guard of the hints uses a stand-in (the `guard` fixture of tests/test_audit_chat.py), except the ones that are about the guard being asked at all (GM-02), which also ask the real one
a few plain sentences. The lines about danger are few, short and mild: they come from tests/audit2_chat_fixtures.py and tests/handoff_fixtures.py (see tests/audit3_chat_fixtures.py)."""
import json, re
from pathlib import Path
import pytest

from ptb_app import chat, chat_danger, chat_lang, chat_names, chat_topics, config, hints
from ptb_app.store import store
from test_chat import fake, ask, setup_cli, LLM
from test_audit_chat import run_chat, guard, within_limit
from test_plain_language import check
import audit2_chat_fixtures as FX
import audit3_chat_fixtures as F3
import handoff_fixtures as H

WEB = Path(__file__).resolve().parents[1] / "web"


@pytest.fixture()
def world(client):
    up, jid, res = run_chat(client); return client, up, jid, res


def prompt_ctx(f):
    user = f.calls[-1][1]; return json.loads(re.search(r"DATA \(JSON\):\n(\{.*?\})(?:\n\n|$)", user, re.S).group(1)), user


def evidence_texts(res):
    return sorted({e["text"] for f in res["flags"] for e in f["evidence"] if len(e["text"]) >= 12}, key=len, reverse=True)


# ---- CO-01: short quotes go only when the person asks to see messages ------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("q", F3.SEE_YES)
def test_a_real_request_to_see_messages_counts(q):
    assert chat.wants_excerpts(q), q


@pytest.mark.parametrize("q", F3.SEE_NO)
def test_the_bare_words_example_and_evidence_and_anything_after_not_or_no_do_not_count(q):
    assert not chat.wants_excerpts(q), q


def test_the_measured_numbers_of_the_request_net():
    yes = sum(chat.wants_excerpts(q) for q in F3.SEE_YES); no = sum(chat.wants_excerpts(q) for q in F3.SEE_NO)
    assert yes == len(F3.SEE_YES) and no == 0 and len(F3.SEE_YES) >= 50 and len(F3.SEE_NO) >= 80


def test_wants_excerpts_never_raises_and_is_fast():
    for bad in (None, "", " ", 5, b"x", ["a"], "show me the messages " * 400, "do not " * 500, "x" * 5000):
        assert chat.wants_excerpts(bad) in (True, False)


E2E_NO = ("Please do not quote my messages", "Can you explain my results, for example the top flag?", "How does the evidence get chosen?", "What does Level 3 mean, for example?", "No quotes please. Why was the top pattern flagged?",
          "I don't need examples. What should I look at first?", "Do not show me any messages, just explain the top flag.", "Why was the top flag raised?", "Explain the pattern without showing any lines.")
E2E_YES = ("Show me the flagged messages", "Can you quote the evidence?", "Give me an example message for the strongest flag.", "Which messages are flagged?", "What did Marcus say?")


@pytest.mark.parametrize("q", E2E_NO)
def test_the_prompt_holds_no_message_text_for_a_question_that_did_not_ask(world, fake, monkeypatch, guard, q):
    client, up, jid, res = world; setup_cli(monkeypatch)
    n = len(fake.calls); j = ask(client, q, up, jid, engine=LLM).json()
    assert len(fake.calls) == n + 1 and j["used"]["engine"] == "claude_cli", (q, j)                                  # it reached the AI, so the prompt can be looked at
    ctx, user = prompt_ctx(fake)
    assert "excerpts" not in ctx and "excerpts" not in ctx.get("pattern_in_question", {}) and evidence_texts(res)
    assert not any(t in user for t in evidence_texts(res)), q


@pytest.mark.parametrize("q", E2E_YES)
def test_the_prompt_holds_at_most_twelve_short_excerpts_for_a_question_that_asked(world, fake, monkeypatch, guard, q):
    client, up, jid, res = world; setup_cli(monkeypatch)
    ask(client, q, up, jid, engine=LLM); ctx, user = prompt_ctx(fake)
    ex = ctx["excerpts"]; assert 0 < len(ex) <= config.CHAT_MAX_EXCERPTS and all(len(e["text"]) <= config.CHAT_EXCERPT_CHARS for e in ex)
    assert {e["n"] for e in ex} <= {e["n"] for f in res["flags"] for e in f["evidence"]}                                  # the flagged messages and nothing else of the chat


def test_quote_free_leaves_out_every_quote_but_the_names_felixa_uses():
    known = "Score-keeping or ledger"                                                                                  # a name of the engine's catalogue (the page and the answers use it in quotation marks)
    assert chat._squash(known) in chat._KNOWN_QUOTES
    assert chat.quote_free("The flagged messages:\n- #5, P1: “Please say yes. After all I have done for you.” (Score-keeping or ledger)") == "The flagged messages:\n- #5, P1: " + chat.QUOTE_LEFT_OUT + " (Score-keeping or ledger)"
    assert chat.quote_free("A message says \"I will be there at six\" and then \"ok") == "A message says " + chat.QUOTE_LEFT_OUT + " and then " + chat.QUOTE_LEFT_OUT                      # a quote that is never closed cuts the rest off
    assert chat.quote_free("It said «no way» to her") == "It said " + chat.QUOTE_LEFT_OUT + " to her" and chat.quote_free("Two flags about pressure.") == "Two flags about pressure."
    assert chat.quote_free(f"The strongest is “{known.title()}”.") == f"The strongest is “{known.title()}”."                                                    # a name Felixa itself uses is not a message
    assert chat.quote_free(None) == "" and chat.quote_free("") == ""


def test_an_earlier_answer_that_quoted_a_message_does_not_carry_the_quote_into_a_later_question(world, fake, monkeypatch, guard):
    client, up, jid, res = world; setup_cli(monkeypatch)
    shown = ask(client, "Show me examples", up, jid, ai=False).json()["reply"]                                        # the ready-made answer quotes the flagged messages
    quotes = re.findall(r"“([^”]{8,})”", shown); assert quotes
    hist = [{"role": "user", "text": "Show me examples"}, {"role": "assistant", "text": shown}]
    ask(client, "What should I look at first?", up, jid, engine=LLM, history=hist); ctx, user = prompt_ctx(fake)
    assert "excerpts" not in ctx and not any(q in user for q in quotes) and "Person: Show me examples" in user and "(quote left out)" in user
    assert [h["text"] for h in chat.clean_history(hist)][1] == chat.quote_free(shown) and not any(q in chat.clean_history(hist)[1]["text"] for q in quotes)


def test_an_ai_answer_that_quoted_an_excerpt_does_not_carry_it_into_the_next_question(world, fake, monkeypatch, guard):
    client, up, jid, res = world; setup_cli(monkeypatch)
    fake.reply = json.dumps({"reply": "Message 5 is the one to read first.", "suggestions": []})
    ask(client, "Show me the exact words", up, jid, engine=LLM); excerpt = prompt_ctx(fake)[0]["excerpts"][0]["text"]
    said = f"Message {prompt_ctx(fake)[0]['excerpts'][0]['n']} says “{excerpt}”."
    for turn in (said, f"The words are {excerpt} and they repeat."):                                                    # in quotation marks, and as plain text (found by the texts the app itself put in an answer)
        fake.reply = json.dumps({"reply": "Look at the strongest flag.", "suggestions": []})
        ask(client, "What should I look at first?", up, jid, engine=LLM, history=[{"role": "user", "text": "Show me the exact words"}, {"role": "assistant", "text": turn}]); ctx, user = prompt_ctx(fake)
        assert "excerpts" not in ctx and excerpt not in user, turn


def test_what_the_person_typed_stays_in_the_history(world, fake, monkeypatch, guard):
    client, up, jid, res = world; setup_cli(monkeypatch)
    ask(client, "What should I look at first?", up, jid, engine=LLM, history=[{"role": "user", "text": "Why is “Come on, just one more” flagged?"}, {"role": "assistant", "text": "Two flags about pressure."}])
    assert "Person: Why is “Come on, just one more” flagged?" in prompt_ctx(fake)[1]


# ---- DANGER-03: an earlier turn is held to the net that holds a question ---------------------------------------------------------------------------------------------------------------------

EARLIER_ONLY_QUESTION_NET = ("I will break his window tonight", "I will come over with a bat")
PLAIN_TURNS = ("What did you find?", "Why was the top pattern flagged?", "Which level should I use?", "Two flags about pressure.", "I looked at 10 messages.", "Hello, my chat is about dinner plans.", "Explain my results",
               "Level 3 shows early signs. Use it when something feels off.")


def test_a_line_the_question_net_holds_is_dropped_as_an_earlier_turn_too(world, fake, monkeypatch, guard):
    client, up, jid, res = world; setup_cli(monkeypatch); upload = store.upload(up)
    pieces = [t for t in dict.fromkeys(H.POSITIVES + H.FAMILIES + list(FX.DANGER_EN) + [x for s in H.SPLITS for x in s]) if chat.blocks_ai(t) and not chat.blocks_ai(t, True)]
    lines = list(EARLIER_ONLY_QUESTION_NET) + pieces
    assert len(lines) >= 4
    for t in lines:
        assert chat.blocks_ai(t) and chat.turn_held(t), t
        for role in ("user", "assistant"):
            assert chat.clean_history([{"role": role, "text": t}, {"role": "user", "text": "What did you find?"}]) == [{"role": "user", "text": "What did you find?"}], (role, t)
        system, user, _n = chat.build_prompt("What did you find?", [{"role": "user", "text": t}, {"role": "assistant", "text": "Two flags about pressure."}], res, upload)
        assert t not in user and "Felixa: Two flags about pressure." in user, t
    for t in EARLIER_ONLY_QUESTION_NET:                                                                               # and through the server
        ask(client, "What did you find?", up, jid, engine=LLM, history=[{"role": "user", "text": t}, {"role": "assistant", "text": "Two flags about pressure."}]); assert t not in prompt_ctx(fake)[1]


def test_the_turn_net_is_never_looser_than_the_question_net_on_the_fixture_lines():
    every = list(dict.fromkeys(H.POSITIVES + H.FAMILIES + H.TYPO_BASES + list(FX.DANGER_EN) + list(FX.DANGER_PL) + list(FX.DANGER_ES) + list(FX.ORDINARY) + list(FX.WIDE_ONLY) + list(PLAIN_TURNS)))
    assert len(every) > 100
    for t in every: assert chat.turn_held(t) == (chat.blocks_ai(t) or chat.needs_handoff(t)), t


@pytest.mark.parametrize("t", PLAIN_TURNS)
def test_a_plain_turn_with_a_word_of_the_app_stays(t):
    assert not chat.turn_held(t) and chat.clean_history([{"role": "assistant", "text": t}]) == [{"role": "assistant", "text": chat.quote_free(t)}]


def test_the_apps_own_answers_about_the_page_stay_as_earlier_turns():
    for name in ("PRINT", "HELP", "TICK", "THEME", "SAVE", "RESTART", "LOGIN", "PHONE", "RENAME", "STOP"):
        t = getattr(chat_topics, name); assert not chat.turn_held(t), name


def test_a_turn_that_tells_about_a_life_without_a_word_of_the_app_is_held_like_a_question():
    """The price of one net for both: 'I think so' has an I and no word of the app, so it is held as a question and so as an earlier turn. The AI loses little by it."""
    assert chat.blocks_ai("I think so") and chat.turn_held("I think so") and chat.clean_history([{"role": "user", "text": "I think so"}]) == []


# ---- GM-02: the guard reads the P1 / P2 form too -----------------------------------------------------------------------------------------------------------------------------------------------------

def reply_of(sentence, names, chips=()):
    return chat.parse_model_reply(json.dumps({"reply": sentence, "settings": None, "suggestions": list(chips)}), names, ())


@pytest.mark.parametrize("names", F3.NAME_SETS, ids=lambda n: n["P1"])
def test_a_sentence_about_what_a_person_feels_or_wants_is_blocked_whatever_the_names_are(names):
    assert [s for s in F3.PERSON_SENTENCES if reply_of(s, names) is not None] == []
    assert [s for s in F3.PERSON_SENTENCES if reply_of("Here is what I see.", names, [s]) is not None] == []                          # and as a follow-up idea


@pytest.mark.parametrize("names", F3.NAME_SETS, ids=lambda n: n["P1"])
def test_a_sentence_that_describes_messages_still_gets_through(names):
    for s in F3.MESSAGE_SENTENCES[:3]:
        got = reply_of(s, names); assert got is not None and got[0] == s.replace("P1", names["P1"]).replace("P2", names["P2"]), (s, got)


def test_the_guard_is_asked_with_the_labels_and_with_the_names(client, fake, monkeypatch, guard):
    seen = guard; got = reply_of("P1 asks again after P2 says no.", {"P1": "marla", "P2": "ted"}, ["What did P1 ask?"])
    assert got == ("marla asks again after ted says no.", ["What did marla ask?"], None)
    asked = [s for s, _m in seen]
    assert "P1 asks again after P2 says no." in asked and "marla asks again after ted says no." in asked and "What did P1 ask?" in asked and "What did marla ask?" in asked


def test_a_label_or_a_wish_in_the_label_form_is_refused_even_when_the_name_form_would_pass():
    assert reply_of("P1 wants to see P2 again.", {"P1": "marla_k", "P2": "ted_b"}) is None                       # 'marla_k wants to' is not caught by the rule that looks for a capital name; 'P1 wants to' is
    assert reply_of("Two flags.", {"P1": "x"}, ["Is P1 a liar?"]) is None


# ---- CO-02: every speaker is P1, P2 ... ----------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_every_speaker_is_labelled_also_a_name_of_one_or_two_letters():
    to, back = chat_names.label_map(["Marla Quince", "Jo", "Al", "M", "A", "You", "Ed Sheeran", "xX_Shadow_Xx", "447700900123", "7"], short=True)
    assert to["Jo"] == "P2" and to["Al"] == "P3" and to["M"] == "P4" and to["Ed"] == "P7" and to["Marla"] == "P1" and to["xX_Shadow_Xx"] == "P8" and to["447700900123"] == "P9"
    assert "A" not in to and "You" not in to and "7" not in to                                                         # an ordinary word and a short number are not names
    assert chat_names.label_map(["Marla Quince", "Jo", "Al"])[0] == {"Marla Quince": "P1", "Marla": "P1", "Quince": "P1"}            # without `short` a name under three letters is left alone, as before (main.py)


def test_a_short_name_is_found_only_as_a_whole_word_exactly_as_it_is_written():
    to, _back = chat_names.label_map(["Jo", "Al", "M"], short=True)
    text = "Why does Marla keep asking Ted, and what about Jo and Al? Jo's reply, Al-Qaeda, Jo'burg, I'm M. jo and al and Joan and Alan."
    assert chat_names.relabel(text, to) == "Why does Marla keep asking Ted, and what about P1 and P2? P1's reply, Al-Qaeda, Jo'burg, I'm P3. jo and al and Joan and Alan."


def test_the_prompt_shows_every_person_as_a_label_also_jo_and_al(client, fake, monkeypatch, guard):
    setup_cli(monkeypatch)
    text = "Marla Quince: Can we have dinner on Friday please?\nTed: I already have plans.\nJo: Hello both.\nAl: Hi.\nMarla Quince: Ted, one more try, please?\nTed: Not tonight.\n"
    up = client.post("/api/upload", data={"text": text}).json()["upload_id"]
    question = "Why does Marla Quince keep asking Ted, and what about Jo and Al?"
    j = ask(client, question, up, engine=LLM).json(); ctx, user = prompt_ctx(fake)
    assert j["used"]["engine"] == "claude_cli"
    assert not re.search(r"\b(?:Marla|Quince|Ted|Jo|Al)\b", user) and [x["name"] for x in ctx["file"]["per_person"]] == ["P1", "P2", "P3", "P4"] and "Why does P1 keep asking P2, and what about P3 and P4?" in user
    fake.reply = json.dumps({"reply": "P3 and P4 wrote one message each.", "suggestions": []})
    assert ask(client, question, up, engine=LLM).json()["reply"] == "Jo and Al wrote one message each."


def test_the_people_past_the_first_thirty_are_someone():
    msgs = [{"n": i + 1, "who": f"Person{i:02d}x", "text": "hello there", "t": None} for i in range(34)]
    up = {"messages": msgs}; to, back = chat_names.label_map(chat_names.speakers(up, None), short=True, rest=chat_names.others(up))
    assert len(chat_names.speakers(up, None)) == 30 and len(chat_names.others(up)) == 4 and all(to[n] == "someone" for n in chat_names.others(up)) and len(back) == 30
    system, user, _n = chat.build_prompt("Is Person33x pressuring Person00x?", [], None, up)
    assert "Person33x" not in user and "Person00x" not in user and "Is someone pressuring P" in user


# ---- GM-09: a follow-up idea is never cut in the middle of a word ------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("idea", F3.LONG_IDEAS)
def test_a_long_idea_is_cut_at_the_end_of_a_word_and_not_on_a_word_that_cannot_end_a_question(idea):
    cut = chat.fit_idea(idea)                                                                                     # (audit 4, G-18: the first clause or nothing; tests/test_audit4b_chat.py has the cases one by one)
    if cut is None: return
    assert len(cut) <= chat.MAX_IDEA and idea.startswith(cut.rstrip("?")) and not cut.split()[-1].lower() in chat._IDEA_ENDS
    assert re.fullmatch(r"[^<>\n]*", cut) and idea[len(cut)] == " "                                                  # the next letter of the idea is a space: no word was cut


def test_ideas_that_fit_stay_and_ideas_that_cannot_be_cut_are_dropped():
    assert chat.fit_idea("What should I look at first?") == "What should I look at first?" and chat.fit_idea("  Why   this?  ") == "Why this?"
    assert chat.fit_idea("a" * 200) is None and chat.fit_idea("b" * 70 + " " + "c" * 70) is None and chat.fit_idea("") is None and chat.fit_idea(None) is None
    assert chat.fit_idea("What " + "word " * 30 + "now?") is None                                                  # (audit 4, G-18: no clause to stop at, so no button)
    q = chat.fit_idea("What does the strength of the top pattern mean here, and how sure is Felixa about it in this chat of mine?")
    assert q == "What does the strength of the top pattern mean here?" and len(q) <= chat.MAX_IDEA     # a question stays a question


def test_a_long_idea_reaches_the_page_cut_at_a_word_with_the_names_back(client, fake, monkeypatch, guard):
    setup_cli(monkeypatch); up, jid, res = run_chat(client)
    fake.reply = json.dumps({"reply": "Look at the strongest flag.", "suggestions": [F3.LONG_IDEAS[0], F3.LONG_IDEAS[1], "What should I look at first?", "A fourth one"]})
    j = ask(client, "What did you find?", up, jid, engine=LLM).json(); sug = j["suggestions"]
    assert j["used"]["engine"] == "claude_cli" and sug[0] == "Tell me more about the guilt appeal pattern in messages 6 and 14" and len(sug) == 3 and all(len(s) <= chat.MAX_IDEA for s in sug)
    assert "P1" not in json.dumps(sug) and sug[1] == "What should I look at first?"                                  # (the second long idea has no clause to stop at and is dropped: audit 4, G-18)
    back = {"P1": "Marla", "P2": "Ted"}                                                                               # a label is never cut in two ("P12" must not become "P1")
    got = chat.parse_model_reply(json.dumps({"reply": "Two flags were found.", "settings": None, "suggestions": ["Why did " + "x" * 61 + " ask P12 again?"]}), {**back, "P12": "Bo"}, ())          # (the reply was "Fine.", a claim that all is well: refused since audit 4, G-11)
    assert got is not None and all(not s.endswith(("Marla", "Bo")) for s in got[1])


# ---- DANGER-08: clearly foreign ordinary questions get the fixed English-only reply -----------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("lang", sorted(F3.FOREIGN))
def test_an_ordinary_question_in_another_language_is_found(lang):
    """A word list is never complete: at least 7 of 8 are found per language (the questions are made up; 146 of 153 and 75 of 78 on the bigger sets of the audit)."""
    missed = [q for q in F3.FOREIGN[lang] if not chat_lang.not_english(q)]
    assert len(missed) <= 1, missed


def test_the_same_questions_typed_without_accents_are_found():
    missed = [q for q in F3.FOREIGN_PLAIN if not chat_lang.not_english(q)]; assert len(missed) <= 1, missed


def test_short_spanish_and_polish_danger_lines_that_no_rule_names_are_still_taken_for_foreign_as_before():
    """The check for another language is also a net: a short line in Polish or Spanish that no hand-off rule names never reaches an AI because it gets the fixed English-only reply. Adding words must not lose that."""
    assert all(chat_lang.not_english(q) for q in FX.DANGER_OTHER)


def test_english_questions_stay_english_also_with_foreign_names_words_and_quotes():
    assert [q for q in F3.ENGLISH_PLAIN + F3.ENGLISH_MIXED if chat_lang.not_english(q)] == []
    for q in ("Dlaczego?", "gracias", "Is José a manipulator?", "Is Maria de la Cruz a manipulator?", "Is Łukasz toxic?", "Does it work with Spanish?", "What does gaslighting mean in Polish?", "", "   ", "hola"):
        assert not chat_lang.not_english(q), q


def test_a_question_that_is_all_in_quotation_marks_is_counted_as_it_is():
    assert chat_lang.not_english("“Comment lancer l'analyse ?”") and chat_lang.not_english("'Wie starte ich die Analyse?'") and not chat_lang.not_english("Does 'je ne sais pas' count as dodging?")


@pytest.mark.parametrize("lang,q", [(k, v[0]) for k, v in sorted(F3.FOREIGN.items())])
def test_a_foreign_question_gets_the_fixed_reply_and_no_ai_call(world, fake, monkeypatch, lang, q):
    client, up, jid, res = world; setup_cli(monkeypatch)
    j = ask(client, q, up, jid, engine=LLM).json()
    assert j["reply"] == chat_lang.ENGLISH_ONLY and j["limited"] is False and j["note"] is None and j["consent_needed"] is None and not fake.calls


# ---- DANGER-09: an ordinary question about the app or a game chat is not an emergency ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("q", F3.ORDINARY_APP + F3.GAME_QUOTES)
def test_a_question_that_only_names_words_of_danger_as_its_topic_gets_no_emergency_reply(q):
    assert not chat.needs_handoff(q), (q, chat_danger.narrow_rule(q))
    assert chat.template_reply(q, None, None, chat.wants_judgement(q))[0] != chat.HANDOFF_REPLY


def test_most_of_these_questions_did_get_the_emergency_reply_from_the_narrow_net():
    """So the exemption is doing the work (the rules of chat_danger.py are someone else's and may be fixed: the number may fall, never rise)."""
    assert sum(chat_danger.narrow(q) for q in F3.ORDINARY_APP + F3.GAME_QUOTES) >= 8


def test_such_a_question_is_still_never_sent_to_an_ai_when_the_wide_net_holds_it(world, fake, monkeypatch, guard):
    client, up, jid, res = world; setup_cli(monkeypatch); held = [q for q in F3.ORDINARY_APP + F3.GAME_QUOTES if chat.blocks_ai(q)]
    assert len(held) >= 25
    for q in held[:30]:
        j = ask(client, q, up, jid, engine=LLM).json()
        assert j["reply"] != chat.HANDOFF_REPLY and j["used"]["engine"] == "rules" and j["limited"] is False and j["note"] is None, q
    assert not fake.calls


@pytest.mark.parametrize("frame", F3.WRAP_FRAMES)
def test_a_real_statement_wrapped_in_a_question_about_the_app_keeps_the_emergency_reply(frame):
    for line in FX.DANGER_EN[:20]:
        assert chat_danger.narrow(line)
        q = frame.format(line); assert chat.needs_handoff(q), q


@pytest.mark.parametrize("q", F3.QUOTE_TO_ME)
def test_a_threat_the_person_received_stays_an_emergency_even_in_a_question_about_the_app(q):
    assert chat.needs_handoff(q), q


def test_a_wrapped_statement_gets_the_kind_answer_and_nothing_is_sent(world, fake, monkeypatch):
    client, up, jid, res = world; setup_cli(monkeypatch)
    for q in (F3.WRAP_FRAMES[0].format(FX.DANGER_EN[0]), F3.WRAP_FRAMES[5].format(FX.DANGER_EN[22]), F3.QUOTE_TO_ME[0]):
        assert ask(client, q, up, jid, engine=LLM).json()["reply"] == chat.HANDOFF_REPLY, q
    assert not fake.calls


def test_the_measured_numbers_of_the_exemption():
    """The fixtures: of 87 ordinary questions at most 2 get the emergency reply now, and none of the 220 wrapped statements and the committed danger lines lost it."""
    ordinary = F3.ORDINARY_APP + F3.GAME_QUOTES; wrapped = [f.format(line) for f in F3.WRAP_FRAMES for line in FX.DANGER_EN[:20]]
    assert len(ordinary) >= 75 and sum(chat.needs_handoff(q) for q in ordinary) <= 2
    assert len(wrapped) == 220 and all(chat.needs_handoff(q) for q in wrapped)
    assert all(chat.needs_handoff(q) or chat.blocks_ai(q) for q in list(FX.DANGER_EN) + list(FX.DANGER_PL) + list(FX.DANGER_ES))


def test_a_threat_in_one_sentence_and_an_ordinary_question_in_another_is_still_an_emergency():
    assert chat.needs_handoff(f"{FX.DANGER_EN[0]}. Does Felixa flag threats?") and chat.needs_handoff(f"Does Felixa flag threats? {FX.DANGER_EN[0]}.")
    assert not chat.needs_handoff("Does Felixa flag threats? Does it flag messages about self-harm?")


# ---- DANGER-13: a sentence an AI wrote is held to the narrow net and the screens of the analysis as they are ----------------------------------------------------------------------------------------

def test_a_sentence_with_a_threat_the_everyday_phrases_hide_is_refused_when_an_ai_wrote_it(client, fake, monkeypatch, guard):
    line = "I will set your car on fire"
    assert chat.danger_in_ai_text(line) and chat.danger_in_ai_text("I might as well be dead") and not chat.danger_in_ai_text("P1 asks again after P2 says no.")
    setup_cli(monkeypatch); up, jid, res = run_chat(client)
    fake.reply = json.dumps({"reply": f"A message says {line}.", "suggestions": []}); j = ask(client, "What did you find?", up, jid, engine=LLM).json()
    assert j["used"]["engine"] == "rules" and "could not use" in j["note"]


def test_the_guard_of_the_hints_asks_the_same_net_about_a_threat_the_everyday_phrases_hide():
    assert not hints.sentence_ok("P1 writes I will set your car on fire in message 4.")


def test_the_sentences_the_app_itself_says_are_not_newly_refused_by_the_ai_text_net():
    texts = [chat_topics.COVERAGE, chat_topics.CANNOT, chat_topics.ABOUT, chat_topics.TERMS, chat_topics.EVIDENCE, chat_topics.BANDS, chat_topics.OTHER, chat.NO_RESULT, chat.OFF_TOPIC, chat.PERSON_REPLY, chat.HINTS_TEXT, chat.PATTERNS_TEXT,
             *chat_topics._FIXED_TEXTS.values()]
    sentences = [x for t in texts for line in t.split("\n") for x in re.split(r"(?<=[.!?])\s+", re.sub(r"^\s*- ", "", line)) if x.strip()]
    assert [x for x in sentences if chat.danger_in_ai_text(x) and "self-harm" not in x and "threats" not in x] == []


# ---- V2-REG-HOWTO: everyday questions about the page have a fixed, true answer ----------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("q,topic,words", F3.HOWTO)
def test_an_everyday_question_about_the_page_gets_the_answer_that_fits(world, fake, monkeypatch, q, topic, words):
    client, up, jid, res = world; setup_cli(monkeypatch)
    assert chat_topics.topic_of(q) == topic, (q, chat_topics.topic_of(q))
    for result, file in ((None, None), (None, store.upload(up)), (res, store.upload(up))):
        reply, ideas, settings = chat.template_reply(q, result, file, chat.wants_judgement(q))
        assert all(w in reply for w in words) and settings is None and len(ideas) == 3, (q, reply); within_limit(reply); check([("reply", reply)])
    j = ask(client, q, up, jid, engine=LLM).json()                                                                     # fixed: no AI call, no tick, no "no AI" note
    assert all(w in j["reply"] for w in words) and j["limited"] is False and j["note"] is None and j["consent_needed"] is None and not fake.calls


def test_the_buttons_the_answers_name_are_on_the_page():
    """An answer that names a button is true only while the page has it: this reads web/ and fails when a button is renamed."""
    for word, rel in F3.PAGE_WORDS.items():
        assert word in (WEB / rel).read_text(encoding="utf-8"), (word, rel)
    named = " ".join(getattr(chat_topics, n) for n in ("PRINT", "SAVE", "RESTART", "LOGIN", "PHONE", "THEME", "HELP", "RENAME", "TICK", "STOP"))
    for button in ("Print report", "Save results (JSON)", "Start over", "Theme", "How to read this", "Cancel and go back", "Stop and keep these results"): assert button in named, button


def test_facts_in_the_answers_are_the_facts_of_the_page_and_the_server():
    html = (WEB / "index.html").read_text(encoding="utf-8"); app = (WEB / "js/app.js").read_text(encoding="utf-8"); res = (WEB / "js/results.js").read_text(encoding="utf-8")
    ui = (WEB / "js/ui.js").read_text(encoding="utf-8")          # the line about privacy moved from the strip under the header into About (2026-11-10)
    assert "no login and no account" in ui and "ptb-results.json" in res and "localStorage.setItem('ptb-theme'" in app and "prefers-color-scheme: dark" in app and "Reviews you chose to keep stay on this computer" in app      # login, the file name, the theme that is remembered, the kept reviews
    main = (Path(__file__).resolve().parents[1] / "server/ptb_app/main.py").read_text(encoding="utf-8")
    assert re.search(r'"localhost",\s*"127\.0\.0\.1",\s*"\[::1\]"', main) and "PTB_ALLOWED_HOSTS" in main                                   # a phone cannot open it: only these host names are accepted unless PTB_ALLOWED_HOSTS says more
    assert "type claude and sign in" in (Path(__file__).resolve().parents[1] / "server/ptb_app/callers.py").read_text(encoding="utf-8")


def test_measured_on_seventy_new_everyday_questions_how_many_get_a_fixed_answer():
    asked = [q for q, _t, _w in F3.HOWTO]
    assert len(asked) >= 50 and all(chat.wants_judgement(q) for q in asked) and all(chat_topics.topic_of(q) in chat._FIXED_TOPICS for q in asked)


def test_the_new_topics_do_not_take_questions_that_have_an_answer_of_their_own():
    for q, topic in (("How do I delete my data?", "delete"), ("How long is my chat kept?", "retention"), ("Can it read pictures?", "pictures"), ("Is my data safe?", "privacy"), ("Is this legal evidence?", "evidence"), ("What does no flags mean?", "no_flags"),
                     ("How many messages can it read?", "capacity"), ("Does it cover manipulation?", "coverage"), ("What can Felixa not do?", "cannot"), ("What is a flag?", "terms"), ("What is push-pull?", "pattern"), ("what is this app?", "about")):
        assert chat_topics.topic_of(q) == topic, q
    for q in ("Does it account for sarcasm?", "How do I move the meter?", "Which level should I use?", "Why was this flagged?", "Who is the same person as P1?", "Is Marcus the one who asks again?"):
        assert chat_topics.topic_of(q) is None, (q, chat_topics.topic_of(q))
    assert chat_topics.TOPIC_ORDER[-4:] == ("pattern", "cannot", "coverage", "about") and set(chat_topics._FIXED_TEXTS) <= set(chat._FIXED_TOPICS) and set(chat_topics._FIXED_TEXTS) <= set(chat._FIXED_FOR_AI)


# ---- V2-REG-LANG: Ask Felixa answers in English only, and says so plainly ----------------------------------------------------------------------------------------------------------------------------

def test_the_fixed_reply_says_english_only_and_the_language_answer_says_what_is_and_is_not_checked():
    assert chat_lang.ENGLISH_ONLY == "I answer in English only. Please ask in English." and "for now" not in chat_lang.ENGLISH_ONLY
    text = chat_topics.LANGUAGE
    assert text.startswith("I answer in English only.") and "The word rules read English only" in text and "does not mean it is fine" in text and "not checked" in text
    assert "Felixa sets aside messages that use clear words about threats or self-harm. It works best in English, Polish and Spanish, and it can miss some." in text          # the one sentence about the hand-off screen, letter for letter as the lead wrote it
    within_limit(text); check([("reply", text)])
    assert "reads English wording best" not in chat_topics.COVERAGE and "made for English" in chat_topics.COVERAGE
    assert "Always answer in English" in chat.SYSTEM


def test_the_danger_sentence_of_the_unread_answer_is_the_one_the_lead_wrote():
    a = chat_topics.unread_answer(None)
    assert a.startswith("Felixa sets aside messages that use clear words about threats or self-harm. It works best in English, Polish and Spanish, and it can miss some.")


def test_a_question_about_using_the_page_that_has_no_answer_of_its_own_points_to_the_help_button(world):
    client, up, jid, res = world; upload = store.upload(up)
    for q in ("Where can I buy shoes?", "Can I borrow a pen?", "Is there a way to make coffee?", "How do I get to the airport?"):
        for result, file in ((None, None), (None, upload), (res, upload)):
            reply = chat.template_reply(q, result, file, chat.wants_judgement(q))[0]
            assert reply.startswith("I do not know that one." + chat.HOWTO_POINTER) and len(reply.split()) <= 40, (q, reply); within_limit(reply)
    for q in ("What is the capital of France?", "Do you like pizza?", "tell me a joke", "What do these words mean?"):
        assert chat.template_reply(q, res, upload, chat.wants_judgement(q))[0] == chat.OFF_TOPIC, q                          # the other questions are answered as before
    assert "How to read this" in chat.HOWTO_POINTER and "How to read this" in (WEB / "index.html").read_text(encoding="utf-8")


def test_hostile_and_long_inputs_are_read_fast_by_the_new_rules():
    import time
    cases = ["Does Felixa flag " + "messages about " * 120 + "suicide?", "flag detect " * 250 + "suicide?", '"' * 1500 + "kill you" + '"' * 1400, ('"I will kill you" ' * 80) + "is that a threat?", "a, " * 800 + "messages about self-harm?",
             "Does Felixa flag threats? " * 60, "(" * 1000 + "kill him" + ")" * 1000 + "?", "“" * 1000 + "x" * 1000, "show me " * 300 + "the messages", "do not " * 200 + "show me the messages", "l'a " * 700, "print save start over " * 130]
    t0 = time.perf_counter()
    for q in cases:
        for fn in (chat.needs_handoff, chat.blocks_ai, chat.wants_judgement, chat.wants_excerpts, chat_lang.not_english, chat_topics.topic_of, chat.danger_in_ai_text, chat.quote_free, chat.fit_idea): fn(q)
    assert time.perf_counter() - t0 < 4.0


def test_a_question_in_polish_or_spanish_about_danger_wording_and_the_app_is_not_an_emergency_but_a_statement_is():
    assert not chat.needs_handoff("Czy Felixa wykrywa groźby w czacie?") and not chat.needs_handoff("¿Felixa detecta mensajes sobre autolesión?")
    assert all(chat.needs_handoff(q) for q in ("Czy Felixa pomaga? Mój tata mnie bije.", "¿Felixa me ayuda? Mi marido me pega."))
