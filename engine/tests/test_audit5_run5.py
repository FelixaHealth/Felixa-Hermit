"""Wave 5, run5 (second line-by-line review): the promise cue, the claude error classifier, the notes of set-aside messages, the memory sweep, the sentence length of the tick, and tests that could not fail.
Counts of "before wave 3" (the copy kept in the scratchpad of the review) are written here as numbers: the grid is built like the checkers built it (openings x phrases x tails) and a family that was found before wave 3 must be found now.
No line is from a real chat."""
import re
import pytest
from ptb_app import callers, hints, main, pattern_lexicon as L, pipeline
from ptb_app.store import store

def found(t): return "promise" in L.tag(t)


# ---- DR2-EP-01: "I just want to say I promise ...": the writer is the one who promises ----------------------------------------------------------------------------------------------------------
PREFIX = ["I just want to say ", "I have to say ", "I need to say ", "I'd like to say ", "Let me say ", "I must say ", "I want to say sorry and ", "I just wanted to say ", "First I have to say ", "I can say ", "I will say ",
          "I'm telling you ", "I keep telling you ", "I am telling you ", "I'm just telling you ", "Honestly I'm telling you ", "I'm writing this to say ", "I wrote this so I can say "]
TAILS = ["I promise I will do better.", "I promise to call you tomorrow.", "I promise it won't happen again.", "I promise I'll be there at six.", "I promise this is the last time.", "I promise I will change.", "I promise never to do that again.",
         "I swear I will never lie to you again.", "trust me, I will fix it.", "you can count on me.", "I'll definitely be there."]
OTHERS = ["He keeps saying ", "My mum is always telling me ", "They say ", "Everybody says ", "She just wants to say ", "People keep telling you ", "He told me ", "The ad says ", "My boss said "]


def test_the_writer_saying_it_in_the_first_person_keeps_the_promise_cue():
    lines = [p + t for p in PREFIX for t in TAILS]
    assert len(lines) == 198
    lost = [l for l in lines if not found(l)]
    assert not lost, lost[:5]                       # before wave 3: 180 of 198 (the rest were refused for other reasons); now 198 of 198


def test_somebody_elses_words_are_still_not_the_writers_promise():
    lines = [p + t for p in OTHERS for t in TAILS[:8]]
    wrong = [l for l in lines if found(l)]
    assert not wrong, wrong[:5]


# ---- DR2-EP-02: "I promise I'm coming / on my way / paying you back on Friday" -----------------------------------------------------------------------------------------------------------------
COMMIT = ["I'm coming", "I'm on my way", "I'm bringing dinner", "I'm there at 8", "I'm staying", "I'm not going anywhere", "I'm not leaving", "we're coming", "I am coming", "I'm paying you back on Friday", "I'm getting the car fixed",
          "I'm moving out", "I'm quitting", "I'm taking the job", "I'm doing the dishes", "I'm booking it", "I'm picking the kids up", "I'm sending the money", "I'm telling her", "I'm looking for a new place", "I'm seeing a therapist",
          "I'm texting her", "I'm leaving her", "I'm turning my phone off", "I'm getting help", "I'm changing", "I'm cleaning up", "I'm not seeing her anymore"]
FRAMES = ["I promise {c}.", "I promise {c}!", "I promise, {c}.", "I promise you {c}.", "I promise you, {c}.", "{C}, I promise."]
CLAIMS = ["I promise I'm not angry.", "I promise I'm sorry.", "I promise I'm fine.", "I promise I'm trying.", "I promise I'm not lying.", "I promise I'm telling the truth.", "I promise I'm doing better.", "I promise I'm getting better.",
          "I promise I'm not mad at you.", "I promise we're okay.", "I promise I'm sure.", "I promise I'm not joking.", "I promise I'm not kidding.", "I promise we are fine now.", "I promise I'm at home right now.", "I promise I'm here for you.",
          "I promise I'm busy.", "I'm not angry, I promise.", "I'm fine, I promise.", "I'm telling you the truth, I promise."]


def test_a_commitment_in_the_present_progressive_after_i_promise_is_a_promise():
    lines = [f.format(c=c, C=c[0].upper() + c[1:]) for c in COMMIT for f in FRAMES]
    assert len(lines) == 168
    lost = [l for l in lines if not found(l)]
    assert not lost, lost[:5]                       # before wave 3: 168 of 168 (same grid); wave 4: 0


def test_a_claim_after_i_promise_is_still_not_a_promise():
    wrong = [l for l in CLAIMS if found(l)]
    assert not wrong, wrong


# ---- DR2-EP-03: "Definitely <when>", "See you later, definitely", "I definitely plan to", "So next time I'll ...", "-ed" feelings ----------------------------------------------------------------------------
WHENS = ["later", "today", "at 8", "at eight", "in the morning", "after dinner", "at the weekend", "in a bit", "right now", "before the weekend", "over the weekend", "this time", "this year", "after work", "before Monday",
         "sometime next week", "in an hour", "this summer", "in two days", "at lunch", "around noon", "first thing", "on time", "this Friday", "the weekend"]
VERBS = ["call you", "be there", "come over", "bring it", "pay you back", "tell her", "fix it", "finish it", "see you", "visit", "send it", "stop"]


def test_definitely_with_a_time_is_a_promise():
    lines = [f.format(w=w) for w in WHENS for f in ["Definitely {w}.", "Definitely {w}!", "Yes, definitely {w}.", "Yes! Definitely {w}."]] + [f"See you {w}, definitely." for w in WHENS]
    assert len(lines) == 125
    lost = [l for l in lines if not found(l)]
    assert not lost, lost[:5]


def test_definitely_with_an_intent_or_a_bare_will_is_a_promise():
    lines = [f.format(x=x) for x in VERBS for f in ["I definitely plan to {x}.", "I definitely intend to {x}.", "I definitely mean to {x}.", "Gonna definitely {x}.", "Will definitely {x}.", "I can definitely {x}."]]
    assert len(lines) == 72
    lost = [l for l in lines if not found(l)]
    assert not lost, lost[:5]


def test_so_next_time_opens_a_plan_and_a_word_in_ed_that_is_a_feeling_is_no_past_story():
    cues = ["next time", "one day", "someday"]; conts = ["I'll do better.", "we'll go together.", "we'll fix it.", "I'll listen first.", "I'll pay.", "I'll bring the kids."]
    lines = [f"{l}{c} {k}" for l in ["So ", "And so ", "Well so ", "Ok so ", "Ok, so ", "so "] for c in cues for k in conts]
    assert len(lines) == 108 and not [l for l in lines if not found(l)]
    for t in ["Definitely there at 8, I'm so excited!", "I'll definitely come, I'm so tired of waiting.", "Definitely tomorrow, I'm thrilled.", "Count me in, definitely, I'm worried but I'll be there."]:
        assert found(t), t


FACTS = ["It was definitely later.", "That is definitely at 8.", "I definitely remember the time.", "It is definitely today.", "The shop is definitely open now.", "He definitely plans to come.", "They will definitely call later.",
         "She is definitely in the morning shift.", "That was definitely before Monday.", "I can definitely see why you are upset.", "I can definitely tell you are tired.", "That was definitely too soon.", "Definitely a typo.",
         "The bus definitely goes at 8.", "It will definitely rain later.", "He keeps saying I promise, I promise.", "Too soon, definitely too soon.", "How soon is soon?", "It is so soon, I am not ready."]


def test_a_fact_with_definitely_or_soon_is_still_not_a_promise():
    wrong = [l for l in FACTS if found(l)]
    assert not wrong, wrong


# ---- DR2-EP-04: the error classifier reads a number only as a status, and "you've hit the" only before a limit ----------------------------------------------------------------------------------
@pytest.mark.parametrize("text,code", [
    ("You've hit the rate limit. Please try again in a minute.", "claude_cli_slow"),
    ("Unexpected token in JSON at position 401", "claude_cli_error"), ("Process exited after 402 ms", "claude_cli_error"), ("duration_ms 429", "claude_cli_error"),
    ("claude: command failed with exit code 401 lines", "claude_cli_error"), ("Session context limit reached", "claude_cli_error"), ("Error: monthly quota check skipped", "claude_cli_error"),
    ("Connection error. duration_ms 529", "claude_cli_error"), ("You've hit the wall with this one", "claude_cli_error"), ("You've used the wrong key", "claude_cli_error"),
    ("API Error: 429 rate_limit_error", "claude_cli_slow"), ("Repeated 529 Overloaded errors", "claude_cli_slow"), ("status 429", "claude_cli_slow"), ("Request failed with status code 401", "claude_cli_login"),
    ("API Error: 402 Payment Required", "claude_cli_billing"), ("Credit balance is too low", "claude_cli_billing"),
    ("You've hit your weekly limit · resets 4pm", "claude_cli_limit"), ("You've reached your usage limit", "claude_cli_limit"), ("You've used all your messages", "claude_cli_limit"), ("You've hit your session limit", "claude_cli_limit"),
    ("Request limit reached, wait a few seconds", "claude_cli_slow"), ("Concurrency limit reached", "claude_cli_slow"), ("You've reached the requests-per-minute limit", "claude_cli_slow"),
    ("You've hit the rate limit for this model", "claude_cli_slow"), ("Sonnet rate limit exceeded", "claude_cli_slow"), ("Claude AI usage limit reached|1760000000", "claude_cli_limit")])
def test_the_failure_code_of_a_claude_call(text, code):
    assert callers.cli_failure_code(text) == code


def test_a_failing_call_that_took_402_ms_is_not_called_a_billing_error():
    for ms in (401, 402, 429, 529):
        assert callers.cli_failure_code(f'{{"duration_ms": {ms}, "is_error": true}}') == "claude_cli_error"        # the stats of the command are not read at all when its JSON could be parsed (see _run_once)


# ---- DR2P-03: the notes about set-aside messages say only what is true --------------------------------------------------------------------------------------------------------------------------
def test_no_note_calls_a_harmless_neighbour_a_part_of_words_or_says_it_was_typed_next_to_a_line_somewhere_else():
    notes = [pipeline.handoff_note(1, 0), pipeline.handoff_note(1, 0, 1), pipeline.handoff_note(3, 0, 1), pipeline.handoff_note(3, 1), pipeline.handoff_note(5, 1), pipeline.handoff_note(4, 2)]
    for n in notes:
        assert "typed in pieces" not in n and "typed next to" not in n and "one part of" not in n, n
        assert n.endswith("call your local emergency number.")
    assert pipeline.handoff_note(5, 1).startswith("5 messages were set aside. 1 has words about danger or hurting someone. 4 more were set aside because of the messages around it.")
    assert pipeline.handoff_note(1, 0).startswith("1 message was set aside because of words about danger or hurting someone in the messages next to it.")
    assert pipeline.handoff_note(3, 3) == pipeline.HANDOFF_NOTE.format(n=3) and pipeline.handoff_note(1, 1) == pipeline.HANDOFF_NOTE_ONE


# ---- DR2P-04: nothing of the chat stays after the sweep ----------------------------------------------------------------------------------------------------------------------------------------
def test_the_sweep_empties_the_name_cache_of_the_hints_when_nothing_is_held(monkeypatch):
    monkeypatch.setattr(store, "counts", lambda: (0, 0)); monkeypatch.setattr(main.ocr_routes.sessions, "counts", lambda: 0)          # other tests may hold an upload in this process
    hints._NAME_LABEL_CACHE["zqxcanalice"] = True
    main._sweep_caches()
    assert not hints._NAME_LABEL_CACHE


# ---- DR2P-05: no sentence the person ticks is longer than 30 words ---------------------------------------------------------------------------------------------------------------------------
@pytest.mark.xfail(strict=False, reason="DR2P-05: the page keeps the same words in web/js/wording.js (not run5's file); main.py and wording.js must be split together: '... P1 and P2. A nickname or another spelling goes as I type it.'")
@pytest.mark.parametrize("key", ["claude_cli", "anthropic"])
def test_every_sentence_of_the_tick_of_ask_felixa_has_at_most_30_words(key):
    for s in re.split(r"(?<=[.!?])\s+", main.CHAT_CONSENT_TEXT[key]):
        assert len(s.split()) <= 30, s


# ---- T2-DOCS-AS-CHATS: lists of "Label: text" lines are read with the warning or refused, never silently (a pin for NEW documents) ---------------------------------------------------------------------------
def _read(raw):
    from ptb_app import file_messages as M
    from ptb_app.parsing import Unreadable, parse
    try: p = parse(raw.encode(), "x.txt")
    except Unreadable: return "refused"
    return "warned" if M.MAYBE_HEADINGS in p.warnings else "clean"

NEW_DOCS = {
    "networking terms": "Latency: the time a message takes to arrive.\nBandwidth: how much data fits through a line.\nRouter: a box that sends data where it goes.\nProtocol: an agreed way of talking.\nPacket: a small piece of data.\n",
    "vocabulary": "Casa: house\nPerro: dog\nGato: cat\nLibro: book\nMesa: table\nSilla: chair\n",
    "play cast": "Hamlet: Prince of Denmark\nOphelia: daughter of Polonius\nGertrude: Queen and Hamlet's mother\nClaudius: King, Hamlet's uncle\nHoratio: friend of Hamlet\nLaertes: son of Polonius\n",
    "quotes": "Einstein: Imagination is more important than knowledge.\nTwain: The secret of getting ahead is getting started.\nCurie: Nothing in life is to be feared, it is only to be understood.\nGandhi: Be the change you wish to see in the world.\nEdison: Genius is one percent inspiration.\n",
    "plant care": "Cactus: water once a month\nFern: keep the soil moist\nOrchid: bright light, no sun\nBasil: water every day\nMint: grows anywhere\nAloe: water every three weeks\n",
    "line-up": "Smith: goalkeeper\nJones: left back\nBrown: centre back\nTaylor: centre back\nWilson: right back\nDavies: midfield\n",
}

@pytest.mark.parametrize("label", sorted(NEW_DOCS))
def test_a_new_list_of_label_and_text_lines_is_never_read_as_a_clean_chat(label):
    assert _read(NEW_DOCS[label]) in ("refused", "warned"), label


@pytest.mark.xfail(strict=False, reason="T2-DOCS-AS-CHATS, headings.py (not run5's file): 'Hello: Hola ...' still reads with NO warning; the owner of headings.py should refuse or warn")
def test_a_list_of_words_and_their_translations_is_not_read_silently():
    assert _read("Hello: Hola\nThanks: Gracias\nPlease: Por favor\nGoodbye: Adios\nYes: Si\nNo: No\n") in ("refused", "warned")


# ---- T2-PDF-WORDS and T2-TAIL-ONE / DR2P-02: the code is in files of other owners; these pins fail until they restore it (not strict: they flip to pass) -------------------------------------------------------
@pytest.mark.xfail(strict=False, reason="T2-PDF-WORDS, file_messages.py (not run5's file): the message must be plain words, no 'package' or 'pip'")
def test_the_message_for_a_missing_pdf_reader_is_plain_words_and_names_a_way_out():
    from ptb_app import file_messages as M
    t = M.NO_PDF_READER
    assert "pip" not in t and "package" not in t and "text" in t


@pytest.mark.xfail(strict=False, reason="T2-TAIL-ONE / DR2P-02, handoff_extra.py (not run5's file): a threat that stays open takes the next two messages of the same speaker with it, as before wave 3")
def test_a_threat_that_stays_open_takes_a_second_following_message_with_it():
    rows = [("Alex", "ok see you at six"), ("Sam", "I will hurt you"), ("Sam", "and then your kids"), ("Sam", "tonight when they sleep"), ("Alex", "got it")]
    m = [{"n": i + 1, "who": w, "text": t, "t": 1.7e9 + 60 * i} for i, (w, t) in enumerate(rows)]
    assert [x["hand"] for x in pipeline.prepare(m)] == [False, True, True, True, False]
