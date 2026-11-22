"""Fourth audit of Ask Felixa (round of chat4): R3A-RUN-01 (the long dash expression of plain_text was quadratic in a run of blanks; a model idea of 100,000 blanks held the server for 21 seconds),
L3A-1 (plain English questions refused as "not English" because the new foreign word lists held English words), L3A-5 (ordinary questions about the analysis taken by a page-use topic and answered with an unrelated
fixed text that starts with "No."), MC-01 (the tick says the people are P1 and P2, but a chat name typed in small letters, capitals or with a little s went to the model as typed).
Made-up text only; no network, no real model. The questions are in tests/audit4_chat_fixtures.py. Where the lead asked to pin the old behaviour, the old verdict is worked out here from the pieces of the module
that are still the lists of that time (`old_not_english`, checked against the copy of the project from before the third audit on 1,864 questions: no difference on an English one)."""
import itertools, json, random, re, signal, time
from pathlib import Path
import pytest

from ptb_app import chat, chat_lang, chat_names, chat_topics, config
from ptb_app.store import store
from test_chat import fake, ask, setup_cli, LLM
from test_audit_chat import run_chat, guard
import audit4_chat_fixtures as F4

BLANKS = {"space": " ", "tab": "\t", "newline": "\n", "nbsp": " "}
MARKS = {**BLANKS, "em dash": "—", "en dash": "–", "double quote": '"', "apostrophe": "'", "digit": "1", "curly quote": "“"}


class TooSlow(Exception):
    pass


def _alarm(*_a):
    raise TooSlow()


def fast(fn, *args, limit=3.0):
    """fn(*args), and the test fails when it takes longer than `limit` seconds (the alarm cuts a slow expression off: a quadratic one would run for minutes)."""
    signal.signal(signal.SIGALRM, _alarm); signal.setitimer(signal.ITIMER_REAL, limit); t0 = time.time()
    try:
        out = fn(*args)
    except TooSlow:
        pytest.fail(f"{getattr(fn, '__name__', fn)} took more than {limit} s")
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    return out, time.time() - t0


def shape(kind_char, pos, n, base="What should I look at first in my chat"):
    run = kind_char * n
    return {"start": run + base, "middle": base + run + base, "end": base + run}[pos]


# ---- R3A-RUN-01: nothing that reads a text of the model is slow on a long run of blanks --------------------------------------------------------------------------------------------------------------------

def _old_plain_text(text):
    text = re.sub(r"\*\*|__|`", "", text); text = re.sub(r"(?m)^[ \t]*[*•][ \t]+", "- ", text)
    return re.sub(r"\s*[—–]\s*", ", ", text)


def test_plain_text_gives_the_text_the_old_expression_gave():
    rnd = random.Random(7); alphabet = [" ", " ", "\t", "\n", " ", " ", "​", "\x1c", "—", "–", "a", "b", "-", ".", ",", "*", "•", "_", "`", "　", "\u0085"]
    for _ in range(20000):
        s = "".join(rnd.choice(alphabet) for _ in range(rnd.randint(0, 14)))
        assert chat.plain_text(s) == _old_plain_text(s), repr(s)
    assert chat.plain_text("a — b – c") == "a, b, c" and chat.plain_text("a — — b") == "a, , b" and chat.plain_text("**bold** and `code`\n* item") == "bold and code\n- item"


@pytest.mark.parametrize("kind", sorted(BLANKS))
@pytest.mark.parametrize("pos", ("start", "middle", "end"))
def test_plain_text_is_fast_on_235000_blanks(kind, pos):
    text = shape(BLANKS[kind], pos, 235000, "a — b")
    out, dt = fast(chat.plain_text, text)
    assert dt < 1.0 and ", " in out and "—" not in out


def _model(reply="Two flags were found.", suggestions=(), settings=None):
    return json.dumps({"reply": reply, "suggestions": list(suggestions), "settings": settings})


@pytest.mark.parametrize("kind", sorted(BLANKS))
def test_one_model_idea_of_235000_blanks_is_read_at_once_and_means_what_it_meant(kind):
    idea = "The messages ask again" + BLANKS[kind] * 235000 + " and stop."
    got, dt = fast(chat.parse_model_reply, _model(suggestions=[idea]), {"P1": "Marla"}, ())
    assert dt < 1.0 and got is not None and got[1] == ["The messages ask again and stop."]


@pytest.mark.parametrize("kind", sorted(BLANKS))
def test_a_reply_of_235000_blanks_is_cut_first_and_read_fast(kind):
    got, dt = fast(chat.parse_model_reply, _model(reply="Two flags were found." + BLANKS[kind] * 235000 + " Nothing here is proven."), {}, ())
    assert dt < 1.0 and got is not None and got[0] == "Two flags were found."


def test_an_idea_of_many_words_is_dropped_and_the_answer_is_still_used():
    long_idea = " ".join(["why"] * 600)                                                         # 2,399 characters: more than MAX_IDEA_READ
    got = chat.parse_model_reply(_model(suggestions=[long_idea, "What does Level 3 mean?"]), {}, ())
    assert got is not None and got[1] == ["What does Level 3 mean?"] and chat.MAX_IDEA_READ == 1000
    ok = "Why do the messages in the second half of the chat ask again after each no, and what does that show about the exchange?"          # a long idea under the bound is cut at the end of a word, as before
    got = chat.parse_model_reply(_model(suggestions=[ok]), {}, ())
    assert got is not None and len(got[1]) == 1 and len(got[1][0]) <= chat.MAX_IDEA and got[1][0].endswith("?") and got[1][0] == chat.fit_idea(ok)


def test_a_normal_answer_is_unchanged_by_the_cuts():
    got = chat.parse_model_reply(_model(reply="Start with the strongest flag.\n- It was in 4 messages.\n- Nothing here is proven.", suggestions=["What does Level 3 mean?", "Show examples", "What next?", "A fourth one"]), {}, ())
    assert got is not None and got[0].startswith("Start with the strongest flag.") and got[1] == ["What does Level 3 mean?", "Show examples", "What next?"]


def test_an_answer_nested_a_hundred_thousand_levels_deep_is_not_used_and_does_not_crash():
    assert chat.parse_model_reply("[" * 100000 + "]" * 100000, {}, ()) is None
    assert chat.parse_model_reply('{"reply": ' + "[" * 100000, {}, ()) is None


def test_the_texts_of_the_model_are_bounded_where_they_are_read():
    assert chat.ai_text_ok("Yes.") and chat.ai_text_ok("Level 3 is a step on the meter.") and not chat.ai_text_ok("word " * 2000, (), ())          # more than MAX_AI_TEXT: not used
    assert chat.MAX_AI_TEXT == 6000 and chat.MAX_SENTENCES == 120
    assert chat.danger_in_ai_text("word " * 2000) and not chat.danger_in_ai_text("P1 asks again after P2 says no.")                 # a sentence of an AI longer than that is held (the careful side), a plain one is not
    assert chat._only_ordinary_questions("Does Felixa flag threats? " * 500) is False
    lines = chat.history_lines([{"role": "user", "text": "x " * 100000}])
    assert len(lines) == 1 and len(lines[0]) <= 620
    cleaned, dt = fast(chat.clean_settings, {"focus": {"categories": ["pressure"] * 100000}, "context": {"key": "workplace", "areas": ["project"] * 100000}}, None)          # at most 64 of a list a model wrote
    assert dt < 0.5 and cleaned == {"context": {"key": "workplace", "areas": ["project"]}, "focus": {"categories": ["cat7"]}}


SWEEP = {
    "chat.plain_text": chat.plain_text, "chat.shorten": chat.shorten, "chat.quote_free": chat.quote_free, "chat.fit_idea": chat.fit_idea, "chat._squash": chat._squash, "chat._qnorm": chat._qnorm,
    "chat.intent_in_reply": chat.intent_in_reply, "chat.wants_excerpts": chat.wants_excerpts, "chat.suggest_context": chat.suggest_context, "chat.ai_text_ok": lambda t: chat.ai_text_ok(t, (), ()),
    "chat.parse reply": lambda t: chat.parse_model_reply(_model(reply=t), {}, ()), "chat.parse idea": lambda t: chat.parse_model_reply(_model(suggestions=[t]), {}, ()),
    "chat.parse settings": lambda t: chat.parse_model_reply(_model(settings={"context": {"key": t, "areas": [t]}, "engine": {"key": t, "mode": t}, "focus": {"categories": [t]}, "sensitivity": t, "timeframe": {"mode": "range", "from": t, "to": t}}), {}, ()),
    "topics.norm": chat_topics.norm, "topics.topic_of": chat_topics.topic_of, "topics.library_pattern": chat_topics.library_pattern, "topics.asks_about_scope": chat_topics.asks_about_scope, "topics.cap_reply": chat_topics.cap_reply,
    "lang.fold": chat_lang.fold, "lang.not_english": chat_lang.not_english, "lang.judge_words": chat_lang.judge_words, "lang.safe_words": chat_lang.safe_words, "lang.evidence_words": chat_lang.evidence_words,
    "names.relabel loose": lambda t: chat_names.relabel(t, chat_names.label_map(["Anna Kowalska", "Marek Nowak", "Jo"], short=True)[0], loose=True),
    "names.restore": lambda t: chat_names.restore(t, {"P1": "Anna", "P2": "Marek"}), "names._tokens": chat_names._tokens, "names._bare": chat_names._bare,
}


@pytest.mark.parametrize("name", sorted(SWEEP))
def test_no_reader_of_a_text_is_slow_on_a_long_run_of_blanks_marks_or_digits(name):
    """The sweep of the audit in small (65 readers x 17 kinds x 3 places, at 80,000 and 235,000 characters): the readers of a text of the model, and the cheap readers of a question."""
    worst = 0.0
    for kind, ch in MARKS.items():
        for pos in ("start", "middle", "end"):
            _out, dt = fast(SWEEP[name], shape(ch, pos, 235000), limit=4.0); worst = max(worst, dt)
    assert worst < 2.0, (name, worst)


# ---- L3A-1: plain English questions are English ----------------------------------------------------------------------------------------------------------------------------------------------------------

def old_not_english(text):
    """chat_lang.not_english as it was before the lists of the third audit, from the pieces of the module that are still the lists of that time (for an English question this is the real old verdict)."""
    t = str(text or ""); letters = [c for c in t if c.isalpha()]
    if len(letters) >= chat_lang.MIN_NON_LATIN and sum(1 for c in letters if not chat_lang._latin(c)) >= 0.6 * len(letters): return True
    words = chat_lang._WORD.findall(chat_lang.fold(t))
    if len(words) >= 40 and chat_lang.language_guess.looks_not_english([t]): return True
    if len(words) < 2 and not chat_lang._SPANISH_MARKS.search(t): return False
    foreign = sum(1 for w in words if w in chat_lang._FOREIGN_BEFORE and w not in chat_lang._ENGLISH); english = sum(1 for w in words if w in chat_lang._ENGLISH)
    if chat_lang._SPANISH_MARKS.search(t): foreign += 2
    if chat_lang._POLISH_LETTERS.search(t.lower()): foreign += 1
    return foreign >= 2 and foreign > english


OPEN = ["", "Can you ", "Please ", "How do I ", "Does Felixa ", "Is it ok to ", "Why does the app ", "I want to ", "What if I ", "Do I need to "]
PHRASES = ["analyse the data", "analyse my data", "program login", "program data", "login data", "signal data", "care about the data", "mine the data", "mate chat", "chef chat", "rapport data", "monster chat", "motor program", "visa data",
           "internet login", "come back to the data", "till the end", "halo group", "programme data", "sans names", "surer data", "plus data", "plus comment", "comment on data"]
TAILS = ["", "?", " please", " now", " again", " first"]
GRID = [o + p + t for o, p, t in itertools.product(OPEN, PHRASES, TAILS)]


def test_the_grid_of_english_questions_is_refused_no_more_than_before_the_third_audit():
    """openings x phrases x tails = 1,440 questions built on the words the new lists shared with English. The copy from before the third audit refused 10 (two words of its own lists: "plus comment ..."); before this
    round the lists refused 128. Now none is refused that the old lists did not refuse."""
    assert len(GRID) == 1440
    refused = [q for q in GRID if chat_lang.not_english(q)]
    assert [q for q in refused if not old_not_english(q)] == [] and len(refused) <= 10, refused[:5]
    assert all("plus" in q.lower() and "comment" in q.lower() for q in refused)                             # what is left: two words of the older lists in one tiny question, as before


@pytest.mark.parametrize("name", ("EN_HOM", "EN_PLAIN", "EN_MIXED", "HELD_ENGLISH", "CHECKER_EN"))
def test_english_questions_are_not_taken_for_foreign(name):
    qs = getattr(F4, name); refused = [q for q in qs if chat_lang.not_english(q)]
    assert [q for q in refused if not old_not_english(q)] == [], refused
    assert len(refused) <= (7 if name == "EN_HOM" else 0), refused


def test_the_measured_numbers_of_the_english_check():
    sets = [F4.EN_HOM, F4.EN_PLAIN, F4.EN_MIXED, F4.HELD_ENGLISH, F4.CHECKER_EN]
    n = sum(len(x) for x in sets); refused = sum(chat_lang.not_english(q) for x in sets for q in x)
    assert n >= 200 and refused <= 7                                                                      # 249 English questions, 7 refused (all in EN_HOM, all two words of the older lists), as the copy before the third audit


NAMES = ["Łukasz", "Søren", "Åse", "Zoë", "Jürgen", "Ægir", "Þór", "D'Angelo", "D'Arcy", "N'Golo", "L'Oreal", "O'Brien", "Müller", "Noël", "Schäfer", "Çağla"]
NAME_FORMS = ["{a} or {b}?", "{a} and {b}", "Is {a} flagged more than {b}?", "{a}, {b}", "{a} vs {b}", "Why {a} and {b}?", "{a}/{b}"]


def test_two_names_with_special_letters_or_an_apostrophe_are_not_a_language():
    """"Lukasz or Soren?" and "D'Angelo or D'Arcy?" were refused as not English (one point for each kind of letter, one for each name like D'Angelo). The copy before the third audit refused none."""
    qs = [f.format(a=a, b=b) for f in NAME_FORMS for a, b in itertools.permutations(NAMES, 2)]
    refused = [q for q in qs if chat_lang.not_english(q)]
    assert len(qs) > 1500 and refused == [] and [q for q in qs if old_not_english(q)] == []
    assert chat_lang.not_english("Comment lancer l'analyse ?") and chat_lang.not_english("Qu'est-ce que c'est ? C'est l'analyse d'un chat.")            # a real French elision still counts


def test_the_words_that_are_also_english_are_taken_out_of_the_lists():
    named = frozenset("analyse care chef come data halo internet login mate mine monster motor program programme rapport sans signal surer till visa".split())
    assert chat_lang._ALSO_ENGLISH == named
    assert all(w not in chat_lang._FOREIGN or w in chat_lang._ENGLISH for w in named)
    assert not (named & chat_lang._FOREIGN_MORE)
    for q in ("Analyse the data", "Analyse my data", "Program login help", "Is mine data or program output?", "Plus data?", "Can I analyse login data?", "Care about signal data?", "Chef and mate chat"):
        assert not chat_lang.not_english(q), q


KEPT_RARE = frozenset("""aide aider anda bara bare cand cate changer cine connexion conserve conserver dari dere doit donne dura dure effacer fare filer hade inca kell lancer lasa lingua lire mange mina mitt mudar muster pagina plait
programma quale quanta redan salvo saya sida sina sinal skal sunt tack unde usar vain vill yang""".split())
WORDS = Path("/usr/share/dict/words")


@pytest.mark.skipif(not WORDS.exists(), reason="the large English word list is not installed here")
def test_no_word_of_the_new_lists_is_an_english_word_unless_it_is_named_as_rare():
    """The check of the audit again: every word of four letters or more of the new lists against the large English word list. What the list has and the lists keep is named (old, rare or technical English words
    that nobody types in a question about a chat, and real words of another language); a new English word in the lists fails here."""
    english = {w.strip().lower() for w in WORDS.read_text(encoding="latin-1").splitlines()}
    hits = {w for w in chat_lang._FOREIGN_MORE if len(w) >= 4 and w in english}
    assert hits <= KEPT_RARE, sorted(hits - KEPT_RARE)
    assert len(KEPT_RARE) == 52


def test_the_questions_in_six_languages_are_still_found():
    """The gain of the third audit stays: the lists found 57 in 100 before it. Here: my 74 questions in the six languages, and 60 written after the lists were final."""
    six = ("de", "fr", "it", "pt", "sv", "tr")
    mine = [q for k in six for q in F4.FOREIGN[k]]; held = [q for k in six for q in F4.HELD_FOREIGN[k]]
    assert len(mine) == 74 and len(held) == 60
    assert sum(chat_lang.not_english(q) for q in mine) >= 73 and sum(chat_lang.not_english(q) for q in held) >= 56
    for lang in six: assert sum(chat_lang.not_english(q) for q in F4.HELD_FOREIGN[lang]) >= 8, lang
    others = [q for k in F4.FOREIGN if k not in six for q in F4.FOREIGN[k]]; held_others = [q for k in F4.HELD_FOREIGN if k not in six for q in F4.HELD_FOREIGN[k]]
    assert len(others) == 41 and sum(chat_lang.not_english(q) for q in others) >= 25 and sum(chat_lang.not_english(q) for q in held_others) >= 32          # smaller languages: about 6 in 10 (the lists are incomplete)
    for k in ("nl", "es", "pl"): assert all(chat_lang.not_english(q) for q in F4.FOREIGN[k] + F4.HELD_FOREIGN[k]), k


def test_the_polish_and_spanish_danger_lines_are_still_taken_for_foreign():
    import audit2_chat_fixtures as FX
    assert all(chat_lang.not_english(q) for q in FX.DANGER_OTHER)


@pytest.fixture()
def world(client):
    up, jid, res = run_chat(client); return client, up, jid, res


def test_an_english_question_with_data_and_analyse_is_answered_not_refused(world, fake, monkeypatch):
    client, up, jid, res = world; setup_cli(monkeypatch)
    for q in ("Analyse the data", "Program login help", "Analyse my data"):
        j = ask(client, q, None, None, engine={"key": "rules"}).json()
        assert j["reply"] != chat_lang.ENGLISH_ONLY, q
    j = ask(client, "Analyse program data", up, jid, engine=LLM).json()
    assert j["used"]["engine"] == "claude_cli" and fake.calls                                           # not a fixed reply: the AI is asked
    fake.calls.clear()
    j = ask(client, F4.FOREIGN["de"][0], up, jid, engine=LLM).json()
    assert j["reply"] == chat_lang.ENGLISH_ONLY and not fake.calls


# ---- L3A-5: a page-use topic needs a question about the page ---------------------------------------------------------------------------------------------------------------------------------------------

PAGE_TOPICS = {"print", "save", "restart", "login", "phone", "theme", "help", "rename", "tick", "stop", "language"}


def test_a_question_that_is_not_about_the_page_keeps_the_topic_it_had_before_the_page_topics():
    """133 ordinary questions (75 of mine, 58 of the checker's) in which account, profile, manual, tutorial, reset, stop, download, email address, login or phone mean something else: each keeps the topic that the copy
    from before the third audit gave it (None, or an old one such as coverage or privacy). Before this round 47 of my 75 and 9 of the checker's 58 got a page topic."""
    pairs = F4.TOPIC_N + F4.CHECKER_TOPIC_N
    assert len(pairs) == 133 and all(t not in PAGE_TOPICS for _q, t in pairs)
    wrong = [(q, old, chat_topics.topic_of(q)) for q, old in pairs if chat_topics.topic_of(q) != old]
    assert wrong == [], wrong


def test_a_question_about_using_the_page_gets_its_page_topic():
    assert len(F4.TOPIC_P) == 66
    wrong = [(q, t, chat_topics.topic_of(q)) for q, t in F4.TOPIC_P if chat_topics.topic_of(q) != t]
    assert wrong == [], wrong


def test_a_question_that_looks_like_a_page_question_but_talks_about_people_and_messages_gets_no_page_topic():
    """20 hard cases (can I, how do I, is there, do I have to ... with a story about someone's password, reset, stop or start over). Written after the first version of the frame: 13 of them still took a page topic then; they are
    tuned on, not held out."""
    assert len(F4.TOPIC_FRAMED_N) == 20
    taken = [(q, chat_topics.topic_of(q)) for q in F4.TOPIC_FRAMED_N if chat_topics.topic_of(q) in PAGE_TOPICS]
    assert taken == [], taken


GRID_OPEN = ["", "Hi, ", "Quick question: ", "Please tell me, ", "I wonder, ", "Sorry, but "]
GRID_TAIL = ["", " in my chat", " here", " please", " at all", " for work"]
GRID_OTHER = ["does it cover manipulation", "what can felixa not do", "what is a flag", "what does no flags mean", "is it safe", "what is push and pull", "how accurate is the analysis", "can felixa read minds",
              "does the tool detect gaslighting", "is a profile of each person built", "does felixa keep an account of every message", "is a manual review part of the analysis", "does the tutorial pattern count as a flag",
              "is a reset after a fight a pattern", "does stop texting me count as a boundary", "is a download link in a message flagged", "is an email address in a message hidden", "does a login message matter",
              "does a subscription renewal message count as pressure", "is a password in a message sent to the AI", "does felixa flag messages that tell someone to stop", "can felixa tell if a person will not stop asking",
              "does the app read my phone messages", "does it see the messages on my phone", "is an iphone chat read the same", "can felixa explain what a tutorial is", "does felixa read a user guide that is pasted in",
              "what is the account of the story worth", "is the documentation chat a work chat", "does a restart message count", "is my chat safe", "how many messages can it read", "what is the strongest flag",
              "who is telling the truth", "is the manual process of labelling kept", "does it know who is lying", "can it tell whether a message is a joke", "what does gaslighting mean"]
GRID_PAGE = [("how do i reset everything", "restart"), ("do i need an account", "login"), ("is there a manual", "help"), ("how do i stop the analysis", "stop"), ("where is the download button", "save"), ("can i use it on my iphone", "phone"),
             ("is there a tutorial", "help"), ("do i have to sign up", "login"), ("how do i start over", "restart"), ("can i save the results", "save"), ("is there a dark mode", "theme"), ("how do i print the report", "print")]


def _grid(cores):
    for o, c, t in itertools.product(GRID_OPEN, cores, GRID_TAIL):
        yield (o + c + t).strip()[:1].upper() + (o + c + t).strip()[1:] + "?" if not o else o + c + t + "?"


def test_the_grid_of_questions_about_the_analysis_gets_no_page_topic():
    """openings x cores x tails = 1,368 questions. Before this round 540 of them had a different topic than before the third audit (a page topic); now none has one (the old topics were None, coverage, privacy ...)."""
    qs = list(_grid(GRID_OTHER)); assert len(qs) == 1368
    taken = [(q, chat_topics.topic_of(q)) for q in qs if chat_topics.topic_of(q) in PAGE_TOPICS]
    assert taken == [], taken[:5]


def test_the_grid_of_questions_about_the_page_still_gets_its_topic():
    qs = [(q, t) for (c, t) in GRID_PAGE for q in _grid([c])]; assert len(qs) == 12 * 36
    wrong = [(q, t, chat_topics.topic_of(q)) for q, t in qs if chat_topics.topic_of(q) != t]
    assert wrong == [], wrong[:5]


def test_the_login_and_rename_answers_begin_with_no_only_for_a_question_that_can_be_answered_with_no():
    for q in ("Do I need an account?", "Is there a login?", "Do I have to sign up?", "Does Felixa know who I am?", "Can I rename a person?", "Can Felixa change the names in my file?"):
        topic = chat_topics.topic_of(q); text = chat_topics.answer(topic, q, None)[0]
        assert topic in ("login", "rename") and text.startswith("No. PTB "), (q, text)
    for q in ("What is the password?", "Where do I register?", "How do I log in?", "How do I fix a wrong name?", "Where can I fix the names?"):
        topic = chat_topics.topic_of(q); text = chat_topics.answer(topic, q, None)[0]
        assert topic in ("login", "rename") and text.startswith("PTB ") and not text.startswith("No"), (q, text)
        assert "no login" in text or "cannot rename" in text
    assert chat_topics.LOGIN.startswith("No. PTB has no login") and chat_topics.RENAME.startswith("No. PTB takes the names")                 # the constants (the buttons test reads them) are as they were


def test_the_checkers_questions_get_the_answer_of_the_old_topic(world, fake, monkeypatch):
    client, up, jid, res = world; setup_cli(monkeypatch)
    for q in ("Is my account of the story included in the analysis?", "Can Felixa build an account of what happened between us?", "Does Felixa have a tutorial about gaslighting?", "What is a reset in a relationship?",
              "Does Felixa follow a manual process to review flags?", "What if I want it to stop flagging jokes?", "What is a login attempt pattern?", "Does it keep a copy of what I download?"):
        for result in (None, res):
            reply, _ideas, _s = chat.template_reply(q, result, store.upload(up), chat.wants_judgement(q))
            assert "no login" not in reply and "Start over" not in reply and "Cancel and go back" not in reply and "Save results (JSON)" not in reply or q.startswith("Does it keep a copy"), (q, reply)
    j = ask(client, "Is my account of the story included in the analysis?", up, jid).json()
    assert j["reply"].startswith("Felixa looks at 12 questions") or "12 questions" in j["reply"], j["reply"]


# ---- MC-01: the chat names go as P1 and P2 whatever the case ---------------------------------------------------------------------------------------------------------------------------------------------

FORMS = {
    "Why does Anna keep asking Marek?": "Why does P1 keep asking P2?", "why does anna keep asking marek?": "why does P1 keep asking P2?", "WHY DOES ANNA KEEP ASKING MAREK?": "WHY DOES P1 KEEP ASKING P2?",
    "Is Anna's tone a problem?": "Is P1's tone a problem?", "is annas tone a problem": "is P1s tone a problem", "Is ANNA'S tone a problem?": "Is P1'S tone a problem?", "Is Anna’s tone a problem?": "Is P1’s tone a problem?",
    "why does kowalska keep asking": "why does P1 keep asking", "Is marek nowak being pushed?": "Is P2 being pushed?", "does Anna push Marek? anna says no": "does P1 push P2? P1 says no", "anna?": "P1?", "Marek and anna": "P2 and P1",
    "ask anna_k about it": "ask P1_k about it", "What is going on between A. Kowalska and M. Nowak?": "What is going on between A. P1 and M. P2?", "Is MAREK  NOWAK pushed?": "Is P2 pushed?",
}
STAYS = ("Annabelle asks again", "the market is open", "Marekk and Annas2", "Nowakowski wrote", "annakowalska", "Anna2")


def test_a_chat_name_is_found_in_any_case_with_a_little_s_and_beside_an_underscore():
    to, _back = chat_names.label_map(["Anna Kowalska", "Marek Nowak"], short=True)
    for text, want in FORMS.items():
        assert chat_names.relabel(text, to, loose=True) == want, text
    for text in STAYS[:4]: assert chat_names.relabel(text, to, loose=True) in (text, text.replace("Annas2", "Annas2")), text
    assert chat_names.relabel("Annabelle asks again", to, loose=True) == "Annabelle asks again" and chat_names.relabel("annakowalska", to, loose=True) == "annakowalska" and chat_names.relabel("Anna2", to, loose=True) == "Anna2"
    assert chat_names.relabel("Anna Kowalska wrote", to) == "P1 wrote" and chat_names.relabel("anna wrote", to) == "anna wrote"                      # without `loose` it is as it was: the exact case


def test_accents_are_not_needed_and_the_letters_with_a_stroke_are_the_plain_letters():
    to, _back = chat_names.label_map(["Zoë Brandt", "Łukasz Nowak"], short=True)
    assert chat_names.relabel("why does zoe ask lukasz? ZOE, ZoË, łukasz, LUKASZ", to, loose=True) == "why does P1 ask P2? P1, P1, P2, P2"
    to2, _ = chat_names.label_map(["Zoe Brandt"], short=True); assert chat_names.relabel("Zoë asks", to2, loose=True) == "P1 asks"


def test_a_name_of_one_or_two_letters_stays_exact():
    to, _back = chat_names.label_map(["Jo", "Al", "Marla Quince"], short=True)
    assert chat_names.relabel("Jo and Al, jo and al, JO, Joan, Alan, Jo's, Al-Qaeda, marla", to, loose=True) == "P1 and P2, jo and al, JO, Joan, Alan, P1's, Al-Qaeda, P3"


def test_a_name_that_is_an_everyday_word_is_found_too_the_promise_comes_first():
    to, _back = chat_names.label_map(["Will Harper", "Hope Quill"], short=True)
    assert chat_names.relabel("why does will ask hope again", to, loose=True) == "why does P1 ask P2 again"


def test_names_that_two_people_share_are_not_aliases():
    to, _back = chat_names.label_map(["Sam Lee", "Sam Ray"], short=True)
    assert chat_names.relabel("sam asked lee and ray", to, loose=True) == "sam asked P1 and P2"


def _prompt_after(user: str, marker: str) -> str:
    return user.split(marker)[1].split("\n\nThe person now asks:")[0] if marker == "Earlier in this chat:\n" else user.split(marker)[1]


NAMES_CHAT = "[12/05/2024, 10:30:15] Anna Kowalska: hey, can you send me the report?\n[12/05/2024, 10:31:02] Marek Nowak: sure, give me 5 minutes\n[12/05/2024, 10:35:44] Anna Kowalska: you never send anything\n[12/05/2024, 10:36:10] Marek Nowak: please stop pushing me\n[12/05/2024, 10:37:20] Anna Kowalska: just one more thing\n[12/05/2024, 10:38:01] Marek Nowak: whatever\n"


def test_the_prompt_holds_no_chat_name_typed_in_small_letters_capitals_or_with_a_little_s(client, fake, monkeypatch):
    setup_cli(monkeypatch); up, jid, res = run_chat(client, NAMES_CHAT)
    for q in ("why does anna keep asking marek?", "WHY DOES ANNA KEEP ASKING MAREK?", "is annas tone a problem", "why does kowalska keep asking", "Is marek nowak being pushed?", "anna?"):
        fake.calls.clear(); j = ask(client, q, up, jid, engine=LLM).json()
        if not fake.calls: continue                                                                       # a fixed answer: nothing was sent
        asked = fake.calls[-1][1].split("The person now asks:\n")[1]
        assert not re.search(r"(?i)anna|marek|kowalska|nowak", asked) and "P1" in asked or "P2" in asked, (q, asked)
    fake.calls.clear(); ask(client, "why does anna keep asking marek?", up, jid, engine=LLM)
    assert fake.calls and "why does P1 keep asking P2?" in fake.calls[-1][1]


def test_the_prompt_holds_no_chat_name_in_an_earlier_turn_typed_in_small_letters(client, fake, monkeypatch):
    setup_cli(monkeypatch); up, jid, res = run_chat(client, NAMES_CHAT)
    history = [{"role": "user", "text": "why does anna keep asking marek?"}, {"role": "assistant", "text": "P1 asks again after P2 says no."}]
    ask(client, "and the second pattern?", up, jid, engine=LLM, history=history)
    assert fake.calls
    earlier = fake.calls[-1][1].split("Earlier in this chat:\n")[1].split("\n\nThe person now asks:")[0]
    assert "why does P1 keep asking P2?" in earlier and not re.search(r"(?i)anna|marek", earlier)


def test_a_name_inside_a_short_quote_of_the_chat_is_hidden_in_any_case_and_the_model_may_quote_it_back():
    to, back = chat_names.label_map(["Marla Quince", "Ted Brandt"], short=True)
    ctx = {"excerpts": [{"n": 3, "who": "Marla Quince", "text": "ted, please answer. MARLA is waiting", "flag": "x"}], "pattern_in_question": {"excerpts": [{"message": 4, "from": "Ted Brandt", "text": "marla's turn"}], "counter_evidence": [{"message": 5, "from": "Ted Brandt", "text": "ok, ted here"}]}}
    shown = chat_names.relabel(ctx, to); chat._quotes_loose(shown, to)
    assert shown["excerpts"][0]["text"] == "P2, please answer. P1 is waiting" and shown["excerpts"][0]["who"] == "P1"
    assert shown["pattern_in_question"]["excerpts"][0]["text"] == "P1's turn" and shown["pattern_in_question"]["counter_evidence"][0]["text"] == "ok, P2 here"
    quotable = chat._quotable_texts(ctx, to, back)
    assert "p2, please answer. p1 is waiting" in quotable and "ted, please answer. marla is waiting" in quotable and "ok, p2 here" in quotable


def test_a_nickname_or_another_spelling_is_the_limit_and_the_tick_must_not_promise_it(client, fake, monkeypatch):
    """"Ania" for "Anna" cannot be found. This test keeps the limit visible: if it ever passes the other way, the tick may say more."""
    setup_cli(monkeypatch); up, jid, res = run_chat(client, NAMES_CHAT)
    ask(client, "Why does Ania keep asking Marek?", up, jid, engine=LLM)
    assert fake.calls and "Ania" in fake.calls[-1][1].split("The person now asks:\n")[1] and "Marek" not in fake.calls[-1][1].split("The person now asks:\n")[1]
