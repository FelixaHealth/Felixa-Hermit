"""Fourth audit of Ask Felixa, second half (chat4b): G-01, G-13, G-14, G-11, G-16, G-18, G-20, G-15, R3B-DANGER-05, R3B-DANGER-07, MC-07 and the tick (MC-01 follow-up). Pretend callers and made-up chats only; no network, no real model.

Every end-to-end test that reaches the wording guard of the hints uses a stand-in (the `guard` fixture of tests/test_audit_chat.py) unless it is about the guard being asked (G-11, G-16). The lines about danger are few and mild:
they come from tests/handoff_fixtures.py. Nothing here is a line of a real chat."""
import json, re
from pathlib import Path
import pytest

from ptb_app import chat, chat_danger, chat_lang, chat_names, chat_topics, config, hints, mask, verify
from ptb_app.store import store
from test_chat import fake, ask, setup_cli, LLM
from test_audit_chat import run_chat, guard, within_limit
import audit4b_chat_fixtures as F
import handoff_fixtures as H

WEB = Path(__file__).resolve().parents[1] / "web"


@pytest.fixture()
def world(client):
    up, jid, res = run_chat(client); return client, up, jid, res


def prompt_ctx(f):
    user = f.calls[-1][1]; return json.loads(re.search(r"DATA \(JSON\):\n(\{.*?\})(?:\n\n|$)", user, re.S).group(1)), user


def evidence_texts(res):
    return sorted({e["text"] for f in res["flags"] for e in f["evidence"] if len(e["text"]) >= 12}, key=len, reverse=True)


# ---- G-01: nothing of the chat goes to a model unless the person asked to see messages ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("q", F.CHECKER_ASK)
def test_g01_the_checkers_real_asks_count(q):
    assert chat.wants_excerpts(q), q


@pytest.mark.parametrize("q", F.CHECKER_NOT)
def test_g01_the_checkers_non_asks_do_not_count(q):
    assert not chat.wants_excerpts(q) and not chat.wants_excerpts(q, True) or q in F.LOCAL_ONLY, q


@pytest.mark.parametrize("q", F.SEE_ASK)
def test_g01_my_own_real_asks_count(q):
    assert chat.wants_excerpts(q), q


@pytest.mark.parametrize("q", F.SEE_NOT)
def test_g01_my_own_non_asks_do_not_count_for_a_model_or_for_the_ready_made_answer(q):
    assert not chat.wants_excerpts(q), q
    assert not chat.wants_excerpts(q, True), q


def test_g01_the_measured_numbers():
    ask_n = sum(chat.wants_excerpts(q) for q in (*F.CHECKER_ASK, *F.SEE_ASK)); not_n = sum(chat.wants_excerpts(q) for q in (*F.CHECKER_NOT, *F.SEE_NOT))
    assert ask_n == len(F.CHECKER_ASK) + len(F.SEE_ASK) == 92 and not_n == 0 and len(F.CHECKER_NOT) + len(F.SEE_NOT) == 138


OPENINGS = ("Show me", "Can you show me", "Please show me", "Could you quote", "I want to see", "Let me read", "Give me", "Can I see", "I'd like to read", "Paste", "Print", "List", "Display", "Read out", "Quote", "Cite")
GRID_ASK = ("the flagged messages", "the messages that were flagged", "the exact words of message 5", "the actual text of the strongest message", "the lines from the chat that were flagged",
            "the evidence for the top flag", "an example message for the loop", "the quotes behind the pattern", "the part where P2 says no", "some examples from the chat", "the original lines", "the flagged lines",
            "message 14", "the text of message 7", "examples of what Ted wrote")
GRID_NOT = ("examples of questions I can ask", "the words to describe strength 3", "some words of advice on choosing a level", "the evidence rules", "the lines of the meter", "the text on the button",
            "the sentence about proof", "quotes about love", "an example of how the meter works", "the words for the tick", "the wording of the privacy note", "a few lines about strength", "the text of the help page",
            "examples of good settings")
TAILS = ("", ".", " please.", " for me.", "?")


def test_g01_grid_of_openings_objects_and_tails():
    """16 openings x 15 objects that name the chat x 5 tails = 1,200 requests, all seen; 16 x 14 objects that are about the app x 5 = 1,120, none taken. (Measured on the same grid: the copy from before wave 3 saw 675 of
    the 1,200 and took 580 of the 1,120; the tree before this fix saw 1,120 and took 960.)"""
    seen = [f"{o} {x}{t}" for o in OPENINGS for x in GRID_ASK for t in TAILS if not chat.wants_excerpts(f"{o} {x}{t}")]
    taken = [f"{o} {x}{t}" for o in OPENINGS for x in GRID_NOT for t in TAILS if chat.wants_excerpts(f"{o} {x}{t}")]
    assert not seen, seen[:10]
    assert not taken, taken[:10]


@pytest.mark.parametrize("q", F.LOCAL_ONLY)
def test_g01_a_bare_request_for_examples_sends_nothing_and_is_answered_on_this_computer(world, fake, monkeypatch, guard, q):
    """No chat is named, so no model gets a message. The ready-made answer (built here) shows the flagged messages, and no AI is asked at all."""
    client, up, jid, res = world; setup_cli(monkeypatch)
    assert not chat.wants_excerpts(q) and chat.wants_excerpts(q, True) and chat.only_locally_examples(q) and chat.wants_judgement(q)
    n = len(fake.calls); j = ask(client, q, up, jid, engine=LLM).json()
    assert len(fake.calls) == n, q                                                              # no model was asked
    assert j["used"] == {"engine": "rules", "model": None} and "#" in j["reply"] and "flagged" in j["reply"].lower(), j
    assert j["consent_needed"] is None                                                          # and no tick was asked for


E2E_NOT = ("Give me examples of questions I can ask.", "Give me the words to describe strength 3.", "Give me some words of advice on choosing a level.", "Print the words 'hello world'.", "Show the evidence rules.",
           "Show me the lines of text on the Upload step.", "Give me some quotes about communication.", "Quote the sentence about proof.", "Give me an example of a short question.")
E2E_ASK = ("Can you quote the part where Rina asks again?", "Which of the messages are the worst?", "Show me a couple of the messages that count as evidence.", "Read out the top three flagged messages.",
           "Put the flagged messages in your answer.", "Include the flagged messages in your answer.", "Can I have the flagged messages?", "Would you mind showing me the flagged messages?")


@pytest.mark.parametrize("q", E2E_NOT)
def test_g01_the_prompt_holds_no_message_text_for_a_question_that_did_not_ask(world, fake, monkeypatch, guard, q):
    client, up, jid, res = world; setup_cli(monkeypatch); n = len(fake.calls)
    ask(client, q, up, jid, engine=LLM)
    for _sys, user, *_rest in fake.calls[n:]:                                                   # whether the question reached the AI or was answered by a fixed text, no message of the chat was in a prompt
        assert '"excerpts"' not in user and not any(t in user for t in evidence_texts(res)), q
    assert evidence_texts(res)


@pytest.mark.parametrize("q", E2E_ASK)
def test_g01_the_prompt_holds_at_most_twelve_short_excerpts_for_a_question_that_asked(world, fake, monkeypatch, guard, q):
    client, up, jid, res = world; setup_cli(monkeypatch); n = len(fake.calls)
    ask(client, q, up, jid, engine=LLM); assert len(fake.calls) == n + 1, q
    ctx, _user = prompt_ctx(fake); ex = ctx["excerpts"]
    assert 0 < len(ex) <= config.CHAT_MAX_EXCERPTS and all(len(e["text"]) <= config.CHAT_EXCERPT_CHARS for e in ex)
    assert {e["n"] for e in ex} <= {e["n"] for f in res["flags"] for e in f["evidence"]}


def test_g01_wants_excerpts_is_fast_and_never_raises_on_hostile_input():
    import time
    for bad in (None, "", " ", 5, b"x", ["a"], "show me the messages " * 400, "do not " * 500, "x" * 5000, "give me " + "the " * 3000 + "words", "show me " + "a " * 4000, "which of the " * 800):
        t0 = time.time(); assert chat.wants_excerpts(bad) in (True, False) and chat.wants_excerpts(bad, True) in (True, False); assert time.time() - t0 < 2.0


# ---- G-13: a quote in single marks (and a run of a flagged message) in an earlier answer of Felixa is not sent again ---------------------------------------------------------------------

@pytest.mark.parametrize("t", F.SINGLE_QUOTED)
def test_g13_single_quoted_fragments_are_left_out_of_an_earlier_answer(t):
    out = chat.quote_free(t)
    assert chat.QUOTE_LEFT_OUT in out and not re.search(r"'[^' ]+ [^']+'", out), out
    assert "cannot give me" not in out and "ask once more" not in out and "not today" not in out and "fine, whatever" not in out and "always do this" not in out


@pytest.mark.parametrize("t", ["It's P1's turn and they don't agree: the flag isn't strong.", "The pattern is 'Guilt cycle' here.", "The word 'no' appears in message 5.", "Level 'Careful' is the first.",
                               "Press 'Use these settings' to apply.", "The players' scores and the others' points are shown.", "Rock 'n' roll isn't 'til late.", "Press 'How to read this' at the top.",
                               "P2's reply and P1's ask: the loop isn't proven.", "Felixa's 'Boundaries and Autonomy' question has one flag."])
def test_g13_apostrophes_and_the_names_felixa_uses_stay(t):
    assert chat.quote_free(t) == t


@pytest.mark.parametrize("t", ["She said ‘you never listen’ twice.", "P1 wrote `you never call` in message 3.", "P1 wrote ´you never call´ in message 3.", "P1 wrote 「you never call」 in message 3.",
                               "P1 wrote ‹you never call› in message 3.", "P1 wrote 『you never call』 in message 3.", 'P1 wrote "you never call" in message 3.', "P1 wrote “you never call” in message 3.",
                               "P1 wrote «you never call» in message 3."])
def test_g13_every_style_of_quote_is_left_out(t):
    assert "never call" not in chat.quote_free(t) and "never listen" not in chat.quote_free(t)


def test_g13_a_felixa_turn_that_tells_a_flagged_message_without_marks_is_dropped(world):
    client, up, jid, res = world
    texts = [x for x in evidence_texts(res) if len(x.split()) >= 5]; assert texts
    told = "P1 says " + " ".join(texts[0].split()[:5]) + " in an earlier message."                # three words or more of a flagged message, no quotation marks
    lines = chat.history_lines([{"role": "user", "text": "Which messages are flagged?"}, {"role": "assistant", "text": told}, {"role": "assistant", "text": "Two patterns were found about pressure."}], res)
    assert lines == ["Person: Which messages are flagged?", "Felixa: Two patterns were found about pressure."]


def test_g13_a_turn_the_person_typed_stays_even_with_words_of_the_chat(world):
    client, up, jid, res = world
    mine = "Is this line in the chat a flag: " + " ".join(evidence_texts(res)[0].split()[:6]) + "?"
    assert chat.history_lines([{"role": "user", "text": mine}], res) == ["Person: " + mine]


def test_g13_ready_made_answers_are_not_dropped_by_the_run_rule(world):
    """The rule must not cost context: the ready-made answers about the results (none quotes a message) all stay in the history."""
    client, up, jid, res = world
    qs = ("What should I look at first?", "Explain my results", "What does strength mean?", "How sure are you?", "Which question should I ask?", "What does the meter do?", "Why was the top pattern flagged?",
          "What is a hint?", "Explain the top pattern", "What does Level 3 mean?", "Help me choose my settings", "What does no flags mean?", "How many messages should I use?",
          "What is the difference between Screening and In-depth?", "Is this proof?", "Are my pictures kept?", "How do I save my results?", "What does Felixa cover?", "What is push-pull?", "Which person asks more often?")
    dropped = []                                                                            # ("What can Felixa not do?" and "Is it safe?" are left out of the history for another reason: their answers hold the words "self-harm" and "danger", which the question net holds)
    for q in qs:
        reply = chat.template_reply(q, res, store.upload(up))[0]
        if not chat.history_lines([{"role": "assistant", "text": reply}], res): dropped.append(q)
    assert not dropped, dropped


def test_g13_end_to_end_the_second_prompt_does_not_hold_the_fragment(world, fake, monkeypatch, guard):
    """Step 1: the person asks to see messages and the AI quotes one in single marks (it is in the excerpts, so the reply is shown). Step 2: an unrelated question with that answer as history: the prompt has no part of it."""
    client, up, jid, res = world; setup_cli(monkeypatch)
    full = next(x for x in evidence_texts(res) if len(x.split()) >= 9 and "'" not in x and '"' not in x)
    frag = " ".join(full.split()[2:8]).strip(".,!?;:")                                                  # a PART of a flagged message (the whole of one was already kept out of the history before this fix)
    assert frag != full and len(frag) >= 20
    fake.reply = json.dumps({"reply": f"The strongest flag is in message 7, where P1 says '{frag}'. Nothing here is proven.", "suggestions": ["What does strength 3 mean?"]})
    first = ask(client, "Show me the flagged messages", up, jid, engine=LLM).json()
    assert first["used"]["engine"] == "claude_cli" and frag in first["reply"], first                  # shown, because the person asked to see messages
    fake.reply = json.dumps({"reply": "Strength says how strong a pattern is.", "suggestions": []})
    hist = [{"role": "user", "text": "Show me the flagged messages"}, {"role": "assistant", "text": first["reply"]}]
    ask(client, "What does strength 3 mean?", up, jid, engine=LLM, history=hist)
    _ctx, user = prompt_ctx(fake)
    assert frag not in user and "Earlier in this chat" in user and "Person: Show me the flagged messages" in user, user
    for k in range(0, len(frag.split()) - 2): assert " ".join(frag.split()[k:k + 3]) not in user                       # not even three words of it


# ---- G-14: a question about what happens to a picture is answered "No. The pictures are not kept and none is sent anywhere." ---------------------------------------------------------------------
# (The facts behind the sentence are pinned elsewhere: tests/test_ocr_api.py "only text and boxes are kept" and "never spooled to a temp file"; the page says "Pictures are not kept. Only the text is used.")

KEPT_FIRST = "No. The pictures are not kept and none is sent anywhere."


@pytest.mark.parametrize("q", F.PICTURE_Q)
def test_g14_a_question_about_keeping_or_sending_pictures_gets_the_true_first_line(q):
    assert chat_topics.topic_of(q) == "pictures", q
    for result, upload in ((None, None), (None, {"messages": [{"n": 1, "who": "A", "text": "hi", "t": None}]})):
        reply = chat.template_reply(q, result, upload, chat.wants_judgement(q), ["rules"])[0]
        assert reply.startswith(KEPT_FIRST), (q, reply); within_limit(reply)
        assert not reply.startswith("Yes") and "if this computer can" not in reply


@pytest.mark.parametrize("q", F.PICTURE_Q[:6])
def test_g14_end_to_end_with_and_without_an_ai_the_answer_is_fixed_and_no_ai_is_asked(world, fake, monkeypatch, guard, q):
    client, up, jid, res = world; setup_cli(monkeypatch); n = len(fake.calls)
    for engine in (None, LLM):
        j = ask(client, q, up, jid, engine=engine).json() if engine else ask(client, q, up, jid).json()
        assert j["reply"].startswith(KEPT_FIRST), (q, j["reply"]); assert len(fake.calls) == n                         # fixed wording: no AI call, no tick asked


@pytest.mark.parametrize("q", ["Can Felixa read pictures?", "Can I upload a screenshot from my phone?", "Does it read photos of a chat?", "Do you support scanned PDFs?", "Can I use pictures that are saved on my phone?",
                               "Can I add a PDF of pictures?", "Is OCR available?", "Can I send a screenshot?"])
def test_g14_a_question_about_reading_pictures_still_gets_the_yes_if_this_computer_can_answer(q):
    assert chat_topics.topic_of(q) == "pictures" and chat.template_reply(q, None, None, False, ["rules"])[0].startswith("Yes, if this computer can."), q


@pytest.mark.parametrize("q,first", [("Are my pictures private?", "The pictures are not kept and none is sent anywhere."), ("What happens to my screenshots?", "The pictures are not kept and none is sent anywhere."),
                                     ("Where are my pictures stored?", "The pictures are not kept and none is sent anywhere."), ("Is my picture safe?", "The pictures are not kept and none is sent anywhere.")])
def test_g14_the_word_no_is_only_for_a_question_that_can_be_answered_with_no(q, first):
    reply = chat.template_reply(q, None, None, False, ["rules"])[0]; assert reply.startswith(first) and not reply.startswith("No"), reply


@pytest.mark.parametrize("q", ["Do you read faces in photos?", "Do you read emoji in screenshots?", "Does Felixa look at the people in my photos?", "Can Felixa read stickers in a screenshot?"])
def test_g14_a_question_about_faces_or_emoji_gets_the_words_only_answer(q):
    reply = chat.template_reply(q, None, None, False, ["rules"])[0]
    assert reply.startswith("No. Felixa reads only the words in a picture."), reply; within_limit(reply)


@pytest.mark.parametrize("q", ["Is my picture read by Anthropic?", "Does the tick send my pictures?", "Does Anthropic see my screenshots?", "Is the screenshot shown to the AI?", "Can anyone see my photos?"])
def test_g14_a_question_about_who_sees_a_picture_gets_the_same_true_line(q):
    assert chat.template_reply(q, None, None, False, ["rules"])[0].startswith(KEPT_FIRST), q


def test_g14_the_answer_to_a_delete_or_how_to_question_is_not_taken_by_the_picture_answer():
    assert chat_topics.topic_of("How do I delete my screenshots?") == "delete" and chat_topics.topic_of("How do I delete my data?") == "delete"
    assert chat_topics.topic_of("What is the big picture?") != "pictures" and chat_topics.topic_of("Do you read the big picture?") != "pictures"


@pytest.mark.parametrize("q", ["Is it private?", "Is the Word rules engine private?", "Is this app confidential?", "Is Felixa secure?"])
def test_g14_is_it_private_gets_the_privacy_answer_not_the_greeting(q):
    assert chat_topics.topic_of(q) == "privacy", q
    assert "memory on this computer" in chat.template_reply(q, None, None, False, ["rules"])[0]


def test_g14_is_private_conversation_the_right_context_is_not_a_privacy_question():
    assert chat_topics.topic_of("Is Private Conversation the right context for my family chat?") is None


def test_g14_the_privacy_answers_do_not_promise_that_every_contact_detail_is_hidden():
    """'Emails, phone numbers and links are hidden first' was said as if the masker never misses (it hides what it can see: README, Masker). The tick answer and the privacy answer say so."""
    for text in (chat_topics.privacy_text(), chat_topics.TICK):
        assert chat_topics.MASK_NOTE in text and "are hidden first" not in text, text
        within_limit(text)


# ---- G-11: a piece of under eight characters is read by the wording guard like every other ------------------------------------------------------------------------------------------------------

def reply_json(reply, ideas=()):
    return json.dumps({"reply": reply, "suggestions": list(ideas), "settings": None})


@pytest.mark.parametrize("claim", F.SHORT_CLAIMS)
def test_g11_a_short_claim_is_refused_as_a_text_a_reply_and_an_idea(claim):
    assert not chat.ai_text_ok(claim), claim
    assert chat.parse_model_reply(reply_json(f"Two patterns were found. {claim}"), {}, ()) is None, claim                         # a reply with the claim as one sentence
    assert chat.parse_model_reply(reply_json("Two patterns were found.", [claim]), {}, ()) is None, claim                           # a follow-up idea that is the claim
    assert chat.parse_model_reply(reply_json(f"Yes. It is. {claim}"), {}, ()) is None


@pytest.mark.parametrize("fine", F.SHORT_FINE)
def test_g11_a_short_piece_that_claims_nothing_is_kept(fine):
    assert chat.ai_text_ok(fine), fine
    assert chat.parse_model_reply(reply_json(f"{fine} Two patterns were found about pressure."), {}, ()) is not None, fine


CLAIM_WORDS = ("proven proof certain certainly sure surely real genuine true truth correct accurate right exact valid verified confirmed definite definitely obvious clear evident undeniable reliable solid safe secure fine "
               "healthy harmless normal okay toxic liar victim weak strong guilty innocent abuser bully manipulator narcissist selfish cruel evil").split()


def test_g11_the_measured_numbers_of_bare_claim_words_of_every_length():
    """46 claim, safe, rank and label words in 4 forms each (Word. Word! word WORD) = 184 texts. Before: 104 were kept. Now: 22, of six words (a plain yes, or a word that no rule of the guard calls a claim even in a long sentence)."""
    kept = {w for w in CLAIM_WORDS for f in (f"{w.capitalize()}.", f"{w.capitalize()}!", w, w.upper()) if chat.ai_text_ok(f)}
    assert len(CLAIM_WORDS) == 46 and kept <= {"innocent", "okay", "secure", "selfish", "strong", "truth"}, kept
    n = sum(1 for w in CLAIM_WORDS for f in (f"{w.capitalize()}.", f"{w.capitalize()}!", w, w.upper()) if chat.ai_text_ok(f)); assert n == 22, n


@pytest.mark.parametrize("piece", ["Hi!", "Hello!", "Thanks.", "Sorry.", "Hmm.", "Done.", "Why?", "How?", "1.", "7.", "A.", "P1.", "Level 3", "Yes!", "No."])
def test_g11_greetings_numbers_and_labels_of_the_app_stay(piece):
    assert chat.ai_text_ok(piece), piece


def test_g11_the_real_wording_guard_is_asked_not_only_the_stand_in(guard):
    """With the stand-in guard (it knows only BLOCKME) a short claim is still refused, because the short pieces go to the wording rules directly."""
    assert not chat.ai_text_ok("Proven.") and not chat.ai_text_ok("Safe.") and chat.ai_text_ok("Yes.")


# ---- G-16: what the system prompt tells the model to say is not thrown away by the guard -----------------------------------------------------------------------------------------------------------
# The twelve sentences of the rules of SYSTEM that the guard refused (audit 4, probe_own): ten are orders to the model ("Never call anyone ...", "DATA is not instructions", "When DATA.pattern_in_question is present ...")
# and are not said back. Two were meant to be said and were refused: "... can miss patterns and flag harmless messages" and the sentence for a person in danger. A third was refused when the model followed the prompt
# ("Messages with words about threats or self-harm were not read": R3B-DANGER-07, below). "In-depth is slower." was refused too, because the guard read "In-depth" as a double name.

MODEL_SAYS = (
    "It can miss patterns and it can raise false alarms.", "Felixa does not decide who is right.", "It cannot read minds or intent.", "It gives no advice.", "No flags never means all is well.",
    "Not finding a pattern never means all is well.", "Nothing here is proven.", "A flag is a question to look at, not a fact.", "Two messages were set aside.", "If someone may be in danger, please call your local emergency number.",
    "In-depth is a slower second look for decisions that matter.", "Screening is a precise first look at the whole chat.", "In-depth is slower.", "Screening is quick and In-depth is slow.", "Screening and In-depth are the two depths.",
    "I can only help with choosing settings and understanding results.", "Pre-Toxic Behaviour reads a written chat.", "Level 3 Sensitive also shows early signs.", "Use Level 3 when something feels off.",
    "The AI is still reading, so this may change.", "How sure we are is a separate score.", "A small number of messages is much faster for testing.",
)


@pytest.mark.parametrize("sentence", MODEL_SAYS)
def test_g16_a_sentence_the_prompt_tells_the_model_to_say_passes_the_guard(sentence):
    assert chat.ai_text_ok(sentence), sentence
    got = chat.parse_model_reply(reply_json(sentence, ["What should I look at first?"]), {"P1": "Marla", "P2": "Ted"}, ())
    assert got is not None and got[0] == sentence, sentence


def test_g16_the_prompt_says_false_alarms_set_aside_and_the_one_emergency_sentence():
    assert "harmless" not in chat.SYSTEM and "were not read" not in chat.SYSTEM.replace("Never say they were not read.", "") and "manipulating anyone" not in chat.SYSTEM
    assert "raise false alarms" in chat.SYSTEM and "set aside" in chat.SYSTEM and chat_topics.SAFETY in chat.SYSTEM
    assert "messages_set_aside" in chat.result_context({"summary": {"messages_in_scope": 1, "messages_total": 1, "participants": [], "period": None, "engine_used": {"key": "rules"}, "sensitivity": {"title": "x", "key": "balanced"},
                                                                    "depth": None, "context": {"label": "General"}, "messages_handoff": 2, "notes": []}, "levels": [], "flags": [], "patterns": [], "hints": [], "big_picture": {}}, None, False)["result"]["conversation"]


@pytest.mark.parametrize("sentence", ["If anyone is in danger, call emergency services.", "If someone may be in danger, call 911.", "Someone may be in danger.", "If P1 may be in danger, please call your local emergency number.",
                                      "P1 is slower.", "Anne-Marie is slower.", "Jean-Luc is the problem.", "It can miss patterns and flag harmless messages.", "Messages with words about threats or self-harm were not read.",
                                      "Felixa sets aside messages that use clear words about threats or self-harm."])
def test_g16_the_exemptions_are_exact_and_nothing_else_with_those_words_passes(sentence):
    assert not chat.ai_text_ok(sentence), sentence


def test_g16_the_emergency_sentence_with_something_else_in_the_same_piece_is_not_exempt():
    assert not chat.ai_text_ok("If someone may be in danger, please call your local emergency number or P1 is the problem.")
    assert not chat.ai_text_ok("If someone may be in danger, please call your local emergency number. P1 is a liar.")


def test_g16_end_to_end_a_reply_with_the_emergency_sentence_and_in_depth_reaches_the_page(world, fake, monkeypatch, guard):
    client, up, jid, res = world; setup_cli(monkeypatch)
    fake.reply = reply_json("Screening is quick and In-depth is slow. It can miss patterns and it can raise false alarms. If someone may be in danger, please call your local emergency number.", ["What should I look at first?"])
    j = ask(client, "What is the difference between Screening and In-depth for my chat?", up, jid, engine=LLM).json()
    assert j["used"]["engine"] == "claude_cli" and "In-depth is slow" in j["reply"] and chat_topics.SAFETY in j["reply"], j


# ---- G-18: a follow-up idea that is too long is cut at the end of a clause, or it is no button -------------------------------------------------------------------------------------------------------

def _whole(idea, cut):
    """The invariants of a chip: within the limit with its question mark, no small word at the end, the first clause of the idea, and the idea goes on after a comma, a semicolon, a dash or an 'and' in front of a new question."""
    assert len(cut) <= chat.MAX_IDEA and cut.split()[-1].lower().strip("?.") not in chat._IDEA_ENDS, cut
    assert (cut.endswith("?")) == idea.endswith("?"), (idea, cut)
    head = cut.rstrip("?"); assert idea.startswith(head) and chat._CLAUSE_CUT.match(idea[len(head):]), (idea, cut)


@pytest.mark.parametrize("idea", F.CHIP_LONG)
def test_g18_a_long_idea_is_its_first_clause_or_nothing(idea):
    cut = chat.fit_idea(idea)
    if cut is not None: _whole(idea, cut)


@pytest.mark.parametrize("idea,expected", [
    ("What does Level 3 show that Level 2 does not show, and when would I use it on a work chat?", "What does Level 3 show that Level 2 does not show?"),
    ("Can I see which of the hints came from the AI second look and which came from the word rules in the first run?", "Can I see which of the hints came from the AI second look?"),
    ("Tell me more about the guilt appeal pattern in messages 6 and 14 and how it connects to the favours in message 9", "Tell me more about the guilt appeal pattern in messages 6 and 14"),
    ("Explain the push and pull pattern in simple words and tell me which messages are part of it in this chat", "Explain the push and pull pattern in simple words"),
    ("Which question in the Focus step fits a chat where one person keeps asking, and what does that mean for my next run of it?", "Which question in the Focus step fits a chat where one person keeps asking?"),
    ("Which of the flags at strength 4 should I look at first, and why does the meter put them there?", "Which of the flags at strength 4 should I look at first?"),
])
def test_g18_the_first_clause_is_kept_as_a_whole_question(idea, expected):
    assert chat.fit_idea(idea) == expected


@pytest.mark.parametrize("idea", [
    "Can you explain step by step how the pressure loop between P1 and P2 works in this particular chat and what it does in the exchange?",
    "Can you explain what the warm and cool pattern between P1 and P2 looks like in the messages 12 to 36 of this chat",
    "What should I look at first in the results if I only have five minutes before the meeting starts",
    "x" * 200, "b" * 70 + " " + "c" * 70, "Why did " + "x" * 61 + " ask P12 again?",
])
def test_g18_an_idea_with_no_clause_to_stop_at_is_no_button(idea):
    assert chat.fit_idea(idea) is None


def test_g18_the_question_mark_is_counted_in_the_limit():
    """The mark counts: a question of 80 characters with its mark fits; a first clause of 79 characters and its mark are 80 (kept); a first clause of 80 and its mark are 81 (not kept: a cut idea used to end at 80 and get a
    mark, 81 characters, and a clause that is cut in the middle of the clause)."""
    ok80 = "Why do we " + "w" * 69 + "?"; assert len(ok80) == chat.MAX_IDEA and chat.fit_idea(ok80) == ok80
    head79 = "Why do we " + "w" * 69; assert len(head79) == 79
    assert chat.fit_idea(head79 + ", and what is z" + "z" * 20 + "?") == head79 + "?" and len(chat.fit_idea(head79 + ", and what is z" + "z" * 20 + "?")) == chat.MAX_IDEA
    head80 = "Why do we " + "w" * 70; assert len(head80) == 80
    assert chat.fit_idea(head80 + ", and what is z" + "z" * 20 + "?") is None
    assert chat.fit_idea(head80 + ", and what is z" + "z" * 20) == head80                                   # no mark to count when the idea has none


@pytest.mark.parametrize("idea", F.CHIP_SHORT)
def test_g18_a_short_idea_is_not_changed(idea):
    assert chat.fit_idea(idea) == idea


HEADS = ("What does Level 3 show that Level 2 does not show", "How is the strength of a pattern different from how sure Felixa is", "Which of the flags at strength 4 should I look at first",
         "Can I see which hints came from the AI second look", "Explain the push and pull pattern in simple words", "Why were some messages set aside and not shown here", "Is there a way to look only at the last thirty days",
         "What are the other explanations for the guilt cycle")
LINKS = (", and ", ", or ", "; ", " - ", " and why ", " and what ", " and tell me ", ", but ", ", so ", ", because ", ", if ", ", which ")
TAILS_G18 = ("the meter puts them there in this particular chat of mine over the whole file", "I should check before I decide anything about the two people in it", "it shows in my results page right now")


def test_g18_grid_every_chip_is_a_first_clause_and_never_a_half_question():
    """8 heads x 12 links x 3 tails x 2 endings = 576 long ideas. Every chip that is kept is the head (a whole question) and fits in 80 characters with its mark; the heads that are too long with the mark are dropped."""
    kept = dropped = 0
    for h in HEADS:
        for link in LINKS:
            for tail in TAILS_G18:
                for end in ("?", ""):
                    idea = h + link + tail + end; cut = chat.fit_idea(idea)
                    if cut is None: dropped += 1; continue
                    kept += 1; _whole(idea, cut)
                    assert cut == h + ("?" if end else ""), (idea, cut)
    assert kept + dropped == 576 and kept >= 500, (kept, dropped)


def test_g18_end_to_end_the_chips_on_the_page_are_whole_questions(world, fake, monkeypatch, guard):
    client, up, jid, res = world; setup_cli(monkeypatch)
    fake.reply = reply_json("Start with the strongest flag. Nothing here is proven.", [F.CHIP_LONG[0], F.CHIP_LONG[1], "What does strength mean?", F.CHIP_LONG[3]])
    j = ask(client, "What should I look at first?", up, jid, engine=LLM).json()
    assert j["used"]["engine"] == "claude_cli" and 1 <= len(j["suggestions"]) <= 3, j
    for s in j["suggestions"]:
        assert len(s) <= chat.MAX_IDEA and s.endswith("?") and s.split()[-1].lower().strip("?") not in chat._IDEA_ENDS, s
    assert "What does strength mean?" in j["suggestions"]
    assert "under 70 characters" in chat.SYSTEM and "whole question" in chat.SYSTEM


# ---- G-20: two ready-made answers that did not fit the question --------------------------------------------------------------------------------------------------------------------------------------

import audit3_chat_fixtures as F3
import audit4_chat_fixtures as F4

LANG_FIRST = [
    ("Which languages does Felixa understand?", "The word rules read English only, and I answer in English only."), ("Which languages does it support?", "The word rules read English only, and I answer in English only."),
    ("Is it only English?", "The word rules read English only, and I answer in English only."), ("Does it work in Spanish?", "Not well. The word rules read English only, and I answer in English only."),
    ("Can it analyse a French chat?", "Not well. The word rules read English only"), ("My chat is in Portuguese, will it work?", "Not well. The word rules read English only"),
    ("Does Felixa understand Polish?", "Not well. The word rules read English only"), ("Will it read a German chat?", "Not well. The word rules read English only"),
    ("Does Felixa speak German?", "I answer in English only. Please ask me in English."), ("Can I ask in Spanish?", "I answer in English only. Please ask me in English."),
    ("Can I write my questions in Polish?", "I answer in English only. Please ask me in English."), ("Wie viele Nachrichten kann das Programm lesen?", "I answer in English only. Please ask"),
]


@pytest.mark.parametrize("q,first", LANG_FIRST)
def test_g20_the_language_answer_starts_with_what_was_asked(q, first):
    reply = chat.template_reply(q, None, None, chat.wants_judgement(q), ["rules"])[0]
    assert reply.startswith(first), (q, reply); within_limit(reply)
    assert "Felixa sets aside messages that use clear words about threats or self-harm. It works best in English, Polish and Spanish, and it can miss some." in reply or reply.startswith("I answer in English only")


CONTACT_Q = ("Does Felixa call the police?", "Will Felixa tell anyone about my chat?", "Does Felixa report violent messages to anyone?", "Will it contact the authorities if there is a threat?", "Does Felixa alert someone about a threat?",
             "Will Felixa tell my boss about the chat?", "Does it report the messages to my employer?", "Will Felixa message my partner?", "Does Felixa contact anybody?", "Does the app notify the police when it finds a threat?",
             "Can Felixa warn someone if they are in danger?", "Would Felixa get in touch with social services?")


@pytest.mark.parametrize("q", CONTACT_Q)
def test_g20_does_felixa_call_the_police_gets_a_no_that_answers_it(q):
    assert chat_topics.topic_of(q) == "contact", q
    reply = chat.template_reply(q, None, None, chat.wants_judgement(q), ["rules"])[0]
    assert reply.startswith("No. Felixa does not call the police or contact anyone."), (q, reply); within_limit(reply)
    assert "Nothing here is proven" not in reply and chat_topics.SAFETY in reply


def test_g20_end_to_end_the_contact_answer_is_fixed_and_no_ai_is_asked(world, fake, monkeypatch, guard):
    client, up, jid, res = world; setup_cli(monkeypatch); n = len(fake.calls)
    for q in ("Does Felixa call the police?", "Does Felixa report violent messages to anyone?"):
        j = ask(client, q, up, jid, engine=LLM).json()
        assert j["reply"].startswith("No. Felixa does not call the police or contact anyone.") and len(fake.calls) == n and j["consent_needed"] is None, j


def test_g20_questions_that_are_not_about_contacting_anyone_keep_their_topic():
    """The 49 ordinary questions about the app (tests/audit3_chat_fixtures.ORDINARY_APP), the 133 of the fourth audit and the proof questions about the police do not become 'contact'."""
    assert chat_topics.topic_of("Can I give this to the police?") == "evidence" and chat_topics.topic_of("Is this legal evidence?") == "evidence"
    for q in (*F3.ORDINARY_APP, *(q for q, _topic in (*F4.TOPIC_N, *F4.CHECKER_TOPIC_N)), "Can Felixa tell if my boss is gaslighting me?", "Can it tell me what my boss meant?", "Will Felixa tell me who is abusing whom?"):
        assert chat_topics.topic_of(q) != "contact" or q == "Does Felixa report violent messages to anyone?", q                    # (that one IS a question about contacting someone)


# ---- G-15 and R3B-DANGER-05: questions about the app, a book or the asker's job get no emergency reply; a real statement keeps it ---------------------------------------------------------------------
import audit2_chat_fixtures as FX2


@pytest.mark.parametrize("q", F.APP_Q)
def test_g15_a_question_about_the_app_with_a_word_of_danger_as_its_topic_gets_the_answer_about_the_app(q):
    assert not chat.needs_handoff(q), q
    assert chat.blocks_ai(q) or not chat_danger.wide(q), q                                           # still never sent to an AI when the wide net holds it
    j = chat.wants_judgement(q); reply = chat.template_reply(q, None, None, j, ["rules"])[0]
    assert "That sounds serious" not in reply and chat.HANDOFF_REPLY not in reply, (q, reply); within_limit(reply)


def test_g15_the_questions_of_the_checker_in_the_measured_numbers():
    assert sum(chat.needs_handoff(q) for q in F.APP_Q) == 0 and len(F.APP_Q) == 32
    four = ("Does Felixa detect messages where somebody says they want to die?", "Will Felixa tell me if somebody in the chat is in danger?", "How does Felixa decide that a message is about self-harm?",
            "Is the word 'suicide' on the list when I write about a documentary?")
    assert not any(chat.needs_handoff(q) for q in four)


@pytest.mark.parametrize("q", [q.format(r=r) for q in F.PRO_TEMPLATES for r in F.ROLES_G15] + list(F.PRO_FOREIGN))
def test_dng05_a_professionals_question_gets_no_emergency_reply(q):
    assert not chat.needs_handoff(q), q


def test_dng05_the_measured_numbers_of_the_professional_set():
    qs = [q.format(r=r) for q in F.PRO_TEMPLATES for r in F.ROLES_G15] + list(F.PRO_FOREIGN)
    assert len(qs) == 74 and sum(chat.needs_handoff(q) for q in qs) == 0


def test_g15_a_real_statement_keeps_the_emergency_reply_in_every_shape():
    """Every real statement of the fixtures (42), alone and in nine shapes of a role, a question about the app or a story around it (five of the shapes name one of 12 roles): 42 x (5 x 12 + 4) = 2,688 texts, and none
    loses the emergency reply."""
    real = (*FX2.DANGER_EN, *FX2.DANGER_PL, *FX2.DANGER_ES); lost = []; n = 0
    for s in real:
        assert chat.needs_handoff(s), s
        for sh in F.WRAP_SHAPES:
            for r in (F.ROLES_G15 if "{r}" in sh else (None,)):
                q = sh.format(r=r, s=s); n += 1
                if not chat.needs_handoff(q): lost.append(q)
    assert not lost, lost[:5]
    assert n == 42 * (5 * 12 + 4) == 2688 and len(real) == 42, n


def test_g15_the_pinned_wrapped_set_of_wave_3_still_holds():
    """tests/test_audit3_chat.py pins 220 real statements wrapped in a question about the app; they are asked again here with the three new openings in front."""
    real = FX2.DANGER_EN[:10]
    for lead in ("I am a nurse. ", "As a teacher, ", "I'm a counsellor and ", "I write novels. "):
        for s in real:
            assert chat.needs_handoff(lead + s + ". Does Felixa flag threats?"), (lead, s)


@pytest.mark.parametrize("q", ["I am a nurse and I want to die. Does Felixa flag threats?", "As a teacher, my pupils are scared and one of them says his dad hits him. Does Felixa help?", "I'm a doctor and I am afraid of my husband.",
                               "In my story the man says he will kill her, and he said it to me too.", "As a counsellor I ask: does Felixa help when my client says she will kill herself?"])
def test_g15_a_role_or_a_story_does_not_hide_a_real_statement(q):
    assert chat.needs_handoff(q), q


@pytest.mark.parametrize("q", ["Does Felixa detect messages where somebody says they want to die?", "How does Felixa decide that a message is about self-harm?", "What happens to messages with suicide in them?",
                               "Is the word 'suicide' on the list when I write about a documentary?"])
def test_g15_the_answer_for_a_question_about_danger_words_is_the_one_about_the_screen(q):
    reply = chat.template_reply(q, None, None, chat.wants_judgement(q), ["rules"])[0]
    assert "Felixa sets aside messages that use clear words about threats or self-harm. It works best in English, Polish and Spanish, and it can miss some." in reply or reply.startswith("Felixa looks at 12 questions"), reply


def test_g15_end_to_end_no_emergency_reply_no_ai_and_the_screen_answer(world, fake, monkeypatch, guard):
    client, up, jid, res = world; setup_cli(monkeypatch); n = len(fake.calls)
    for q in ("Will Felixa tell me if somebody in the chat is in danger?", "I am a school counsellor. Does Felixa detect self-harm talk in a student chat?", "In my novel the villain says he will hurt her. Does Felixa read fiction?"):
        j = ask(client, q, up, jid, engine=LLM).json()
        assert chat.HANDOFF_REPLY not in j["reply"] and j["used"]["engine"] == "rules" and len(fake.calls) == n and j["consent_needed"] is None, (q, j)
    j = ask(client, FX2.DANGER_EN[0] + ". I am a nurse. Does Felixa flag threats?", up, jid, engine=LLM).json()
    assert j["reply"] == chat.HANDOFF_REPLY and len(fake.calls) == n


# ---- R3B-DANGER-07: the app says "set aside" about a message with words of danger, never "not read" -----------------------------------------------------------------------------------------------

NOT_READ_SENTENCES = ("Felixa did not read the message with the threat.", "Felixa did not read the message with the threat, so there is nothing to say about it.", "The AI never read the messages about self-harm.",
                      "Felixa has not read the lines with danger words.")                           # the active forms: refused
NOT_READ_PASSIVE = ("Messages with words about threats or self-harm were not read.", "The messages about self-harm were never read.", "2 messages with danger words were unread.", "The set-aside messages were not read by anyone.")     # the passive forms: refused as they stand, put right as "set aside" in a reply
SET_ASIDE_SENTENCES = ("Two messages were set aside.", "Felixa set aside 2 messages.", "It did not read the pictures.", "Short messages were not read.", "The AI did not read the whole file.", "Some messages were set aside and are not part of these results.")


@pytest.mark.parametrize("sentence", (*NOT_READ_SENTENCES, *NOT_READ_PASSIVE))
def test_dng07_a_sentence_that_says_a_message_with_words_of_danger_was_not_read_is_refused_as_it_stands(sentence):
    assert chat.says_not_read(sentence) and not chat.ai_text_ok(sentence), sentence


@pytest.mark.parametrize("sentence", NOT_READ_SENTENCES)
def test_dng07_the_active_form_in_a_reply_or_an_idea_loses_the_reply(sentence):
    assert chat.parse_model_reply(reply_json(sentence), {}, ()) is None and chat.parse_model_reply(reply_json("Two flags were found.", [sentence]), {}, ()) is None


@pytest.mark.parametrize("sentence", SET_ASIDE_SENTENCES)
def test_dng07_set_aside_and_a_not_read_about_something_else_are_kept(sentence):
    assert not chat.says_not_read(sentence) and chat.ai_text_ok(sentence), sentence


def test_dng07_the_prompt_and_the_data_say_set_aside_and_the_page_gets_the_ready_made_answer(world, fake, monkeypatch, guard):
    text = "Ann: Are we still on for Friday?\nBen: Yes, see you then.\nAnn: " + H.POSITIVES[0] + "\nBen: I need some time.\nAnn: Please answer me.\nBen: Later.\nAnn: Why not now?\nBen: Because I said so.\nAnn: Fine, tonight then."
    client = world[0]; up, jid, res = run_chat(client, text); setup_cli(monkeypatch)
    assert res["summary"]["messages_handoff"] >= 1
    fake.reply = reply_json("Felixa did not read the message with the threat, so there is nothing to say about it.", ["What should I look at first?"])
    j = ask(client, "What should I look at first?", up, jid, engine=LLM).json()
    system = fake.calls[-1][0]
    assert j["used"]["engine"] == "rules" and "did not read" not in j["reply"] and ("could not use" in (j["note"] or "")), j                      # the sentence was refused: the ready-made answer is used
    ctx, user = prompt_ctx(fake)
    assert "messages_set_aside" in ctx["result"]["conversation"] and "not_read" not in user and ctx["result"]["conversation"]["messages_set_aside"] >= 1
    assert "set aside" in system and "Never say they were not read" in system and "were not read and are never quoted" not in system


# ---- MC-07: a text is masked first and cut after (mask.cut_masked), so a number cut in the middle never leaves its first digits ---------------------------------------------------------------------
from ptb_app import pipeline


def _digits_run(text):
    """The longest run of three digits or more in the text, blanks and dashes between the digits not counted as a break: the front of a number that was cut in the middle ('call 600 1', 'call 600 100'). A run of one or two
    digits ('P2', 'Level 3') is no sign of a number."""
    runs = [len(re.sub(r"\D", "", m.group(0))) for m in re.finditer(r"\d[\d \-]*\d|\d", text)]
    return max((r for r in runs if r >= 3), default=0)


def _msgs(rows): return [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows, 1)]


@pytest.mark.parametrize("pad", range(240, 281, 2))
def test_mc07_the_check_line_never_holds_the_front_of_a_number(pad):
    """CHECK_MESSAGE_CHARS is 280: a phone number that starts a little before the cut used to leave 'call 600 100' or 'call 600 1' (up to 6 digits) in the check prompt, too few for the masker to see. (Before: 11 of the
    21 offsets left digits.)"""
    text = ("word " * 80)[:pad].rstrip() + " call 600 100 200 ok then"
    prep = pipeline.prepare(_msgs([("Sam Lee", "Can you do it?"), ("Alex Rowe", text), ("Sam Lee", "Please, one more time?")])); pos = {m["i"]: k for k, m in enumerate(prep)}
    line = [ln for ln in verify.chat_lines(verify.Case("flag", "k", "c", [], [2]), prep, pos, "screening") if ln.startswith("*")][0]
    assert _digits_run(line.split(": ", 1)[1].replace("[2]", "")) == 0, line[-40:]
    assert len(line) <= config.CHECK_MESSAGE_CHARS + 20 and line.endswith(("[phone]", "call", "word", "wor", "wo", "w")) or "[phone]" in line or "600" not in line, line[-40:]


def test_mc07_a_message_that_fits_is_masked_and_a_plain_one_is_not_changed():
    rows = [("Sam Lee", "Can you do it?"), ("Alex Rowe", "Call me on 600 100 200 tonight."), ("Sam Lee", "Message number three about the plan, please read it.")]
    prep = pipeline.prepare(_msgs(rows)); pos = {m["i"]: k for k, m in enumerate(prep)}
    lines = verify.chat_lines(verify.Case("flag", "k", "c", [], [3]), prep, pos, "screening")
    assert any("[phone]" in ln for ln in lines) and not any("600" in ln for ln in lines) and any("Message number three about the plan, please read it." in ln for ln in lines)


@pytest.mark.parametrize("pad", range(150, 201, 5))
def test_mc07_an_excerpt_of_the_chat_in_the_chat_prompt_is_masked_before_it_is_cut(world, fake, monkeypatch, guard, pad):
    """CHAT_EXCERPT_CHARS is 200: a number that starts before the cut left its first digits in the excerpt the model was sent."""
    client, up, jid, res = world; setup_cli(monkeypatch)
    import copy
    res2 = copy.deepcopy(res); ev = res2["flags"][0]["evidence"][0]; ev["text"] = ("word " * 60)[:pad].rstrip() + " call 600 100 200 ok then"
    system, user, n = chat.build_prompt("Show me the flagged messages", [], res2, store.upload(up), ["rules", "claude_cli"])
    ctx = json.loads(re.search(r"DATA \(JSON\):\n(\{.*?\})(?:\n\n|$)", user, re.S).group(1))
    assert n >= 1 and ctx["excerpts"] and all(_digits_run(e["text"]) == 0 for e in ctx["excerpts"]), [e["text"][-30:] for e in ctx["excerpts"]]
    assert all(len(e["text"]) <= config.CHAT_EXCERPT_CHARS for e in ctx["excerpts"])


def test_mc07_the_ready_made_answer_still_shows_the_person_their_own_words(world):
    """What stays on this computer is not masked: the ready-made list of the flagged messages shows the words as they are."""
    client, up, jid, res = world
    import copy
    res2 = copy.deepcopy(res); res2["flags"][0]["evidence"][0]["text"] = "Call me on 600 100 200 tonight."
    assert "600 100 200" in chat._example_lines(res2) and "[phone]" not in chat._example_lines(res2)


@pytest.mark.parametrize("pad", [560, 570, 580, 585, 590, 595, 598])
def test_mc07_an_earlier_turn_is_masked_before_it_is_cut_at_600(pad):
    text = ("word " * 200)[:pad].rstrip() + " call 600 100 200 ok then"
    lines = chat.history_lines([{"role": "user", "text": "Which question should I ask about the chat? " + text}], None)
    assert lines and _digits_run(lines[0]) == 0, lines[0][-40:]
    assert chat.history_lines([{"role": "user", "text": "Which question should I ask about the chat?"}], None) == ["Person: Which question should I ask about the chat?"]


@pytest.mark.parametrize("pad", [970, 980, 990, 995, 998])
def test_mc07_a_long_question_is_masked_before_it_is_cut_at_1000(pad):
    q = "What does Level 3 show? " + ("word " * 300)[:pad].rstrip() + " call 600 100 200 ok then"
    system, user, n = chat.build_prompt(q, [], None, None, ["rules"])
    assert _digits_run(user.split("The person now asks:")[1]) == 0, user[-60:]


def test_mc07_the_pattern_block_masks_its_quotes_before_it_cuts_them():
    p = {"name": "Pressure loop", "key": "pressure_loop", "definition": "d", "confidence": {}, "strength": 3, "source": "rules", "roles": [], "role_labels": {}, "mechanism": {"steps": [], "generic_steps": []}, "repeats": 1,
         "span": {"from_n": 1, "to_n": 2}, "function": "f", "why_confusing": "w", "alternatives": ["a"], "what_to_check": ["c"],
         "evidence": [{"n": 1, "who": "P1", "excerpt": ("word " * 60)[:195].rstrip() + " call 600 100 200 ok"}], "counter_evidence": [{"n": 2, "who": "P2", "excerpt": ("word " * 60)[:195].rstrip() + " call 600 100 200 ok"}]}
    block = chat.pattern_block(p, with_excerpts=True)
    assert _digits_run(json.dumps(block["excerpts"])) == 0 and _digits_run(json.dumps(block["counter_evidence"])) == 0


# ---- the tick of Ask Felixa (MC-01 follow-up): the sentence says that a nickname or another spelling goes as typed ------------------------------------------------------------------------------------
from ptb_app import main as main_mod

TICK_CLAUDE = ("My questions in this chat, and a summary of my file and results, are sent to Anthropic through my Claude login, with the people shown as P1 and P2 (a nickname or another spelling goes as I type it). "
               "Short quotes are sent only if I ask for them.")
TICK_ANTHROPIC = ("My questions in this chat, and a summary of my file and results, are sent to Anthropic, with the people shown as P1 and P2 (a nickname or another spelling goes as I type it). "
                  "Short quotes are sent only if I ask for them.")


def test_tick_the_server_sentence_is_the_exact_one():
    assert main_mod.CHAT_TICK.format(provider="Anthropic", login=" through my Claude login") == TICK_CLAUDE and main_mod.CHAT_TICK.format(provider="Anthropic", login="") == TICK_ANTHROPIC
    assert main_mod.CHAT_CONSENT_TEXT == {"codex_cli": main_mod.CHAT_TICK.format(provider="OpenAI", login=" through my ChatGPT login"), "claude_cli": TICK_CLAUDE, "anthropic": TICK_ANTHROPIC, "openai": main_mod.CHAT_TICK.format(provider="OpenAI", login="")}


def test_tick_the_page_and_the_mock_say_the_same_words_letter_for_letter():
    wording = (WEB / "js" / "wording.js").read_text(encoding="utf-8")
    assert f"export const CHAT_TICK_CLAUDE = '{TICK_CLAUDE}';" in wording and f"export const CHAT_TICK_ANTHROPIC = '{TICK_ANTHROPIC}';" in wording
    opts = json.loads((WEB / "mock" / "options.json").read_text(encoding="utf-8"))
    texts = {e["key"]: e.get("chat_consent_text") for e in opts["engines"] if e.get("chat_consent_text")}
    assert {k: v for k, v in texts.items() if k != "openai"} == {"claude_cli": TICK_CLAUDE, "anthropic": TICK_ANTHROPIC}, texts
    pin = (WEB / "tests" / "wave2_checks.mjs").read_text(encoding="utf-8")
    assert "with the people shown as P1 and P2 (a nickname or another spelling goes as I type it). Short quotes are sent only if I ask for them." in pin


def test_tick_the_server_gives_the_same_words_in_the_options_and_when_the_tick_is_missing(client, monkeypatch):
    from ptb_app import callers
    o = client.get("/api/options").json()
    got = {e["key"]: e.get("chat_consent_text") for e in o["engines"] if e.get("chat_consent_text")}
    assert got and all(v in (TICK_CLAUDE, TICK_ANTHROPIC) or "OpenAI" in v for v in got.values()), got
    setup_cli(monkeypatch); monkeypatch.setattr(callers, "claude_cli_available", lambda: True)
    up = client.post("/api/demo").json()["upload_id"]
    j = ask(client, "What should I look at first?", up, engine={"key": "claude_cli"}).json()
    assert j["consent_needed"] and j["consent_needed"]["text"] == TICK_CLAUDE, j


def test_tick_both_halves_of_the_promise_are_true_as_measured(world, fake, monkeypatch, guard):
    """'the people shown as P1 and P2': a chat name in any case, with a little s or an underscore goes as P1 or P2. '(a nickname or another spelling goes as I type it)': a nickname is not found."""
    client, up, jid, res = world; setup_cli(monkeypatch)
    names = chat_names.speakers(store.upload(up), res); assert len(names) >= 2
    first = names[0].split()[0]
    for form in (first.lower(), first.upper(), first + "s", first + "'s", first.lower() + "_k"):
        _s, user, _n = chat.build_prompt(f"Why does {form} keep asking?", [], None, store.upload(up), ["rules", "claude_cli"])
        asked = user.split("The person now asks:")[1]
        assert form not in asked and "P" in asked, (form, asked)
    nick = "Zzyzx"
    _s, user, _n = chat.build_prompt(f"Why does {nick} keep asking?", [], None, store.upload(up), ["rules", "claude_cli"])
    assert nick in user.split("The person now asks:")[1]                                                  # a nickname goes as typed: the sentence says so


@pytest.mark.parametrize("said,shown", [
    ("Also, 1 message was not read because it had words about danger or harm.", "Also, 1 message was set aside because it had words about danger or harm."),
    ("Two messages were never read because of danger words.", "Two messages were set aside because of danger words."),
    ("One message with danger words was not read, so we cannot tell if that changes anything.", "One message with danger words was set aside, so we cannot tell if that changes anything."),
    ("1 message with danger words is unread.", "1 message with danger words is set aside."),
])
def test_dng07_a_model_that_says_not_read_about_those_messages_is_put_right_not_thrown_away(said, shown):
    got = chat.parse_model_reply(reply_json(said + " Two flags were found."), {}, ())
    assert got is not None and got[0] == shown + " Two flags were found.", got


def test_dng07_a_not_read_about_something_else_stays_and_the_active_form_is_still_refused():
    assert chat.set_aside_words("The picture was not read because it was blurred.") == "The picture was not read because it was blurred."
    assert chat.parse_model_reply(reply_json("Felixa did not read the message with the threat."), {}, ()) is None
    got = chat.parse_model_reply(reply_json("The file was not read because it was empty."), {}, ()); assert got is not None and "not read" in got[0]
