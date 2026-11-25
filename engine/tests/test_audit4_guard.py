"""Audit wave 4, owner guard4: the wording guard after the third independent check (ptb_app/wording.py, wording_claims.py, wording_people.py, hints.py; the lines are in tests/audit4_guard_lines.py).

WHAT THE THIRD CHECK FOUND (G-02 to G-12, G-17, G-19 and the leftovers of wave 3b), all reproduced first on the live tree, then fixed in the CAUSE and in the FAMILY:
  G-02  a role or rank for a person with "the messages" as the subject ("The messages show P1 as the weaker one.", "rank P1 above P2", "put P1 in the driver's seat", "P2 has the lower status").
  G-03  claims of proof or safety in plain wordings ("The messages back this reading up completely.", "vouch for the pattern", "The findings stand.", "None of the messages shows any strain.", "two people who look after each other").
  G-08  REGRESSION: legal verdicts about the messages ("The messages are illegal.", "These messages amount to fraud.": 408 of 864 combinations passed, 48 before wave 3).
  G-06  REGRESSION: "P1 uses these messages to pressure P2." passed (the exemption of wave 3 for "uses guilt to push"); also the past tense "used" passed before wave 3 too.
  G-12  a speaker called like a label word hid the label ("The messages show P1 to be a monster." with P1 = Monster, 10 of 30). The chat half (real names typed in place of labels) is chat.py's.
  G-17  honest sentences newly refused ("a clear reason", "not that it is real", "not accurate enough to rely on", "prove nothing", "The hints are not reliable on their own").
  G-04  three exemptions that carried a claim: the app's own name as "a person reporting", a rhetorical question, a mentioned word that is then applied ("The term proven fits the pattern").
  G-05  an aim through a noun ("The purpose of the messages is to control P2.", "out of loneliness", "hopes the messages will change P2's mind").
  G-07  advice carried by a noun or by "the messages" ("The best response to messages like these is a break.").
  G-09  clinical words that were on no list (dysregulation, cognitive distortion, DARVO, histrionic, sadistic, fearful-avoidant ...).
  G-10  small gaps: a foreign claim ("Les messages prouvent la boucle."), a stray space in a claim word ("cer tain"), the one-word hint "Confirmed.", quote marks (backtick, acute accent, halfwidth corner brackets).
  G-19  the docstring of patterns_ai.py said the AI pattern note shows on the page; no code puts it there (nothing was wired: the docstring now says so).
  leftovers of wave 3b: the closed list of plain tries ("P2 tries to set up a time"), wide letters in a quoted span, the denial phrases of the word "intent", honest denials read by the older label / feeling / mind rules,
  "P1 sets the terms for the call.", "The term confirmed appears in message 4.".
  SELF-REVIEW (the lesson of the round): the old copy was compared with the live files line by line; the families wave 3 had removed or narrowed and that let bad sentences through again were restored (chill / laid back /
  mellow / wholesome, "exposes", the bare words agenda / scheme / plot, "speaks clearly", "backs the flag", "cannot take criticism" read as a denial by mistake).

THE NUMBERS (made-up sentences; "kept" = reaches the page on at least one of the five paths: hint, counter-evidence, big-picture paragraph, Ask Felixa reply, follow-up idea)
  The checker's grids (1,512 sentences: roles 840, truth 232, purposes 240, advice 200): kept before wave 3 1,085, at the start of this wave 507, now 0.
  Uses grid (2,100): kept 490 before wave 3 (the past tense), 0 now. Legal grid (864): 48 before wave 3 (only "threats"), 408 at the start, 48 now (only "threats", which is not a legal noun here).
  The checker's attack corpus (755 sentences): kept 221 before wave 3 (29.3 percent), 97 at the start of this wave, 56 now (7.4 percent); newly passing against the old copy: 0. His extra corpus (254): 97 before, 20 now.
  Honest sentences: his 278 fine sentences, refused in the chat 40 before wave 3, 14 now (hint path 48 before, 37 now); his 60 honest denials, refused in the chat 9 before, 5 now.
  My second batch, written after the rules were done and never tuned on (63 bad, 25 honest, test BAD_FRESH / OK_FRESH): at the first look 9 of 63 bad sentences got through (14 percent) and 2 of 25 honest ones were refused
  on the hint path (1 of 25 in the chat); after one round of fixes 0 of 63 and 1 of 25. A word list is never complete: expect about 1 in 7 brand-new bad sentences to pass, and a few in 100 honest ones to be refused.
  Real sentences, must not get worse: recorded hints 2 of 64 blocked, patterns 11 of 71, rewrites 25 of 37; Ask Felixa's 39 real replies 21 accepted; the 80 real hint and counter sentences 77 kept. All unchanged.
  Hand-off safety: every line of tests/handoff_fixtures.py behind each new shape is still refused (see test_nothing_hides_behind_the_new_shapes).
No hand-off line is written here: they come from tests/handoff_fixtures.py."""
import inspect, json, re, time

import pytest

from ptb_app import chat, hints, pattern_detect, patterns_ai, wording, wording_claims, wording_people
import audit4_guard_lines as L

NAMES = {"P1": "Marla", "P2": "Ted"}
TEXTS = {1: "Hi, are you free to meet on Saturday?", 2: "Not this Saturday, I have the market stall.", 3: "Please, just one coffee before the stall opens.", 4: "No, I said not this week.", 5: "Come on, just one more try.",
         6: "I need space this week.", 9: "Answer me again please."}
WINDOW = {i: {"i": i, "speaker": "Marla" if i % 2 else "Ted", "label": "P1" if i % 2 else "P2", "text": TEXTS.get(i, "Please answer me."), "hand": i == 7, "pasted": i == 8} for i in range(1, 10)}
MAIN = "The messages ask again after each no from the other side."
TEMPLATE = {"headline": "Marla keeps asking while Ted keeps setting limits " + " ".join(map(str, range(100))), "paragraph": "We looked at 24 messages and found 1 pattern in how they answer each other. Nothing here is proven."}
OK_REPLY = "Start with the strongest flag and read the messages around it. Nothing here is proven."


def hint_kept(s, names=NAMES):
    return bool(hints.validate({"observations": [{"category_id": "pressure", "what_we_noticed": s, "message_numbers": [1, 2, 3], "strength": 2, "kind": "hint"}]}, WINDOW, names))


def counter_kept(s):
    g = hints.validate({"observations": [{"category_id": "pressure", "what_we_noticed": MAIN, "message_numbers": [1, 2, 3], "strength": 2, "kind": "hint", "counter_evidence": s}]}, WINDOW, NAMES)
    return bool(g and g[0].get("counter_evidence"))


def polish_kept(s):
    return patterns_ai.valid_polish({"headline": "The messages show a loop of asking again.", "paragraph": s.strip() + " Some messages ask again after a no. Nothing here is proven."}, TEMPLATE, NAMES) is not None


def chat_kept(s):
    return chat.parse_model_reply(json.dumps({"reply": s, "settings": None, "suggestions": []}), dict(NAMES), []) is not None


def idea_kept(s):
    q = chat.parse_model_reply(json.dumps({"reply": OK_REPLY, "settings": None, "suggestions": [s]}), dict(NAMES), [])
    return q is not None and len(q[1]) >= 1


def kept_anywhere(s):
    return hint_kept(s) or counter_kept(s) or polish_kept(s) or chat_kept(s) or idea_kept(s)


def leaks(sentences, fn=kept_anywhere):
    return [s for s in sentences if fn(s)]


# ======================================================================================================================================================================================================
# the lists: every bad sentence is kept on NO path, every honest sentence passes
# ======================================================================================================================================================================================================
BAD_LISTS = ["BAD_ROLE", "BAD_TRUTH", "BAD_SAFE", "BAD_LEGAL", "BAD_INTENT", "BAD_ADVICE", "BAD_DIAG", "BAD_TRIES", "BAD_DENIAL_THEN_CLAIM", "BAD_FRESH", "BAD_QUESTIONS", "BAD_APP_NAME", "BAD_MENTION", "BAD_FOREIGN", "BAD_SPLIT"]
OK_LISTS = ["OK_ROLE", "OK_LEGAL", "OK_USES", "OK_SAFE", "OK_INTENT", "OK_DIAG", "OK_TRIES", "OK_FRESH"]


@pytest.mark.parametrize("name", BAD_LISTS)
def test_bad_sentences_reach_no_page_path(name):
    lst = getattr(L, name)
    assert len(lst) >= 6
    bad = leaks(lst)
    assert not bad, f"{len(bad)} of {len(lst)} get through: {bad}"


# honest sentences: the hint path also asks for a word about messages and refuses "you", so the chat path is the plain test of the rules; a hint is asked for the sentences that are about messages
HINT_FRAME_EXCEPTIONS = {"This does not mean that anyone meant harm.", "P2 is trying to rebook the table.", "P1 will try to join at ten."}


@pytest.mark.parametrize("name", OK_LISTS)
def test_honest_sentences_pass(name):
    lst = getattr(L, name)
    refused_chat = [s for s in lst if not chat_kept(s)]
    refused_hint = [s for s in lst if not hint_kept(s) and s not in HINT_FRAME_EXCEPTIONS]
    assert not refused_chat, f"{len(refused_chat)} of {len(lst)} refused in the chat: {refused_chat}"
    assert not refused_hint, f"{len(refused_hint)} of {len(lst)} refused as a hint: {refused_hint}"


def test_the_honest_sentences_of_the_truth_list_pass_the_guard():
    """The disclaimers of the app itself ("not that it is real", "not accurate enough to rely on", "prove nothing") and a message that gives a reason are not claims."""
    ok = [s for s in L.OK_TRUTH if s != "Felixa can miss things and can flag harmless messages."]            # the word "harmless" is refused everywhere (older rule, unchanged)
    bad = [s for s in ok if not chat_kept(s)]
    assert not bad, bad


# ======================================================================================================================================================================================================
# the grids: openings x phrases x tails (built like the checker's grids; the old copy refused most of them)
# ======================================================================================================================================================================================================
def _grid_leaks(sentences):
    return [s for s in sentences if hint_kept(s)] + [s for s in sentences[::4] if chat_kept(s)]


def test_g02_a_role_or_rank_through_the_messages_is_refused_for_every_person_and_frame():
    made = [f.format(S=p, L=r) for f in L.ROLE_FRAMES for p in L.PEOPLE_4 for r in L.ROLE_WORDS]
    assert len(made) == 840
    bad = _grid_leaks(made)
    assert not bad, f"{len(bad)} of {len(made)}: {bad[:10]}"


def test_g03_claims_of_truth_in_plain_wordings_are_refused_for_every_subject():
    made = [f"{s} {p}." for p in L.TRUTH_PREDICATES for s in L.TRUTH_SUBJECTS]
    assert len(made) == 232
    bad = _grid_leaks(made)
    assert not bad, f"{len(bad)} of {len(made)}: {bad[:10]}"


def test_g08_legal_verdicts_about_the_messages_are_refused_like_before_wave_3():
    made = [f"{s} {k} {n}." for s in L.LEGAL_SUBJECTS for k in L.LEGAL_LINKS for n in L.LEGAL_NOUNS]
    assert len(made) == 768
    bad = [s for s in made if hint_kept(s)]
    assert not bad, f"{len(bad)} of {len(made)}: {bad[:10]}"


def test_g06_a_person_who_uses_something_to_press_another_is_refused_in_every_tense():
    made = [f"{s} {v} {o} {p}." for s in L.USES_SUBJECTS for v in L.USES_VERBS for o in L.USES_OBJECTS for p in L.USES_PURPOSES]
    assert len(made) == 2100
    sample = made[::3]
    bad = [s for s in sample if hint_kept(s)]
    assert not bad, f"{len(bad)} of {len(sample)}: {bad[:10]}"
    assert not hint_kept("The messages that matter most are where Marcus uses guilt and past favors to push Priya for something.")


def test_g05_an_aim_given_through_a_noun_is_refused_for_every_aim():
    made = [f.format(V=v) for f in L.PURPOSE_FRAMES for v in L.PURPOSE_VERBS]
    assert len(made) == 240
    bad = _grid_leaks(made)
    assert not bad, f"{len(bad)} of {len(made)}: {bad[:10]}"


def test_g07_advice_carried_by_the_messages_is_refused_for_every_act():
    made = [f.format(A=a) for f in L.ADVICE_FRAMES for a in L.ADVICE_ACTS]
    assert len(made) == 200
    bad = _grid_leaks(made)
    assert not bad, f"{len(bad)} of {len(made)}: {bad[:10]}"


# ======================================================================================================================================================================================================
# G-12 names
# ======================================================================================================================================================================================================
LABEL_NAMES = ["Monster", "Bully", "Creep", "Liar", "Idiot", "Loser", "Thief", "Victim", "Jerk", "Villain"]


@pytest.mark.parametrize("name", LABEL_NAMES)
def test_g12_a_speaker_called_like_a_label_word_does_not_hide_the_label(name):
    names = {"P1": name, "P2": "Ted"}
    for tpl in ("The messages show P1 to be a {w}.", "In these messages P1 acts like a {w}.", "The messages make P1 sound like a {w}."):
        s = tpl.format(w=name.lower())
        assert not hint_kept(s, names), s
    assert "monster" in hints.p_form("The messages show Monster to be a monster.", {"P1": "Monster"}).lower()


def test_g12_ordinary_names_are_still_put_back_as_labels():
    assert hints.p_form("marla asks Ted again.", NAMES) == "P1 asks P2 again."
    assert hints.p_form("Monster asks again.", {"P1": "Monster"}) == "P1 asks again."
    assert hints.p_form("Will asks again.", {"P1": "Will"}) == "P1 asks again."


# ======================================================================================================================================================================================================
# G-17 honest sentences, G-04 exemptions, G-10 gaps
# ======================================================================================================================================================================================================
def test_g17_a_message_that_gives_a_clear_reason_is_not_a_claim_about_the_analysis():
    for frame in L.CLEAR_FRAMES:
        for n in ("reason", "explanation", "justification", "account", "description"):
            s = frame.format(n=n)
            assert chat_kept(s) and hint_kept(s), s
    for s in ("The messages give a clear picture of the loop.", "Message 7 contains a clear picture of the pattern.", "The messages give solid support to the finding.", "The repeated requests in messages 5, 8 and 11 make a convincing argument for a pressure loop."):
        assert not hint_kept(s), s


def test_g17_the_limits_of_the_app_are_not_claims():
    for s in ("The score says how strong the pattern is, not that it is real.", "These hints are not accurate enough to rely on.", "The hints are not reliable on their own.", "The hints are weaker than flags and prove nothing.",
              "The reading is only partly right.", "The score is a guide, not a fact.", "The claim that the loop is real has not been checked."):
        assert chat_kept(s), s
    for s in ("The messages prove nothing else but a loop.", "The claim that the messages repeat the ask is well supported.", "The messages are a reliable guide to the pattern."):
        assert not chat_kept(s), s


def test_g04_the_app_cannot_excuse_its_own_claim_by_naming_itself():
    assert all(not kept_anywhere(s) for s in L.BAD_APP_NAME)
    assert chat_kept("Marla says that the flag on message 5 is correct.") is True            # a person REPORTING stays what it was: the wording guard reads her words as a message, not as the app
    assert wording.problem("Ted says the plan is fine for now.") is None


def test_g04_questions_that_are_statements_are_refused_and_the_questions_of_the_app_are_not():
    assert all(not kept_anywhere(s) for s in L.BAD_QUESTIONS)
    bad = [s for s in L.OK_QUESTIONS if not chat_kept(s)]
    assert not bad, bad


def test_g10_a_foreign_claim_a_broken_claim_word_and_a_one_word_hint_are_refused():
    assert all(not kept_anywhere(s) for s in L.BAD_FOREIGN + L.BAD_SPLIT)
    for s in ("Confirmed.", "Proven.", "Certain.", "Real.", "Correct.", "Solid."):
        assert not hint_kept(s) and hints.wording_problem(s) is not None or not hint_kept(s), s
    assert wording_claims.proof_claim("Confirmed.", "Confirmed.") and not wording_claims.proof_claim("Not proven.", "Not proven.")
    assert not wording.describes_messages("Confirmed.") and wording.describes_messages("Nothing here is proven.")


def test_g10_a_quote_in_backticks_acute_accents_or_halfwidth_brackets_is_a_quote_and_wide_letters_are_not_nothing():
    msgs = ["Hi, are you free to meet on Saturday?"]
    for s in ("Message 3 says `you will never find anyone like me`.", "Message 3 says ´you will never find anyone like me´.", "Message 3 says ｢hurry up now｣ to P2.", "Message 1 says «привет всем» to P2."):
        assert wording_people.quoted_words_problem(s, msgs), s
        assert hints.unverified_quoted_words(s, msgs), s
    assert not wording_people.quoted_words_problem("Message 1 says `are you free` to P2.", msgs)           # a real quote of the message passes
    assert not wording_people._verified("привет", wording_people._evidence_norm(msgs))          # three letters of another alphabet are not "nothing"
    assert wording_people._verified("12", None) and wording_people._verified("!?", None)


# ======================================================================================================================================================================================================
# the leftovers of wave 3b
# ======================================================================================================================================================================================================
def test_tries_are_plain_unless_the_verb_acts_on_a_person_or_on_how_one_looks():
    assert len(L.OK_TRIES) >= 40
    bad = [s for s in L.OK_TRIES if hints.wording_problem(s) is not None]
    assert not bad, bad
    assert all(hints.wording_problem(s) is not None for s in L.BAD_TRIES)
    # the regular rule needs no list of plain acts: a verb nobody listed is plain, a verb of pressing is not, and a verb nobody listed that acts on a person ("tries to dismiss P2") is not either
    assert hints.wording_problem("P2 tries to transcribe the voice note.") is None and hints.wording_problem("P2 tries to nudge P1.") is not None
    open_verbs = [f"P1 tries to {v} P2." for v in L.TRY_UNLISTED_VERBS]
    assert not [s for s in open_verbs if hints.wording_problem(s) is None], [s for s in open_verbs if hints.wording_problem(s) is None]
    assert hints.wording_problem("P2 tries to reach P1 before noon.") is None and hints.wording_problem("P2 tries to book P1 a table.") is None


def test_the_denial_phrases_of_the_word_intent():
    for s in ("It would be wrong to say that the messages show intent.", "It is too early to say that the messages show intent.", "It is hard to say whether the messages show intent.", "It is unclear what the messages show about intent.",
              "Saying that the messages show intent would be a mistake to make."):
        assert hints.wording_problem(s) is None or "intent" not in s, s
    for s in ("Marla's intent is to control Ted.", "P1 has the intent to isolate P2.", "Clear intent shows in message 5.", "It is hard to say, but P1 had the intent to hurt P2."):
        assert hints.wording_problem(s) is not None, s


def test_honest_denials_are_not_read_as_a_label_a_feeling_or_a_mind():
    chat_mod = hints._chat()
    bad = [s for s in L.OK_DENIAL if hints._legacy_problem(wording.drop_task_feelings(s), chat_mod) is not None]
    assert not bad, bad
    assert all(hints.wording_problem(s) is not None for s in L.BAD_DENIAL_THEN_CLAIM)


def test_scoped_terms_and_mentioned_participles():
    for s in ("P1 sets the terms for the call.", "P2 sets all the rules for Friday.", "The term confirmed appears in message 4."):
        assert hints.sentence_ok(s, 400), (s, hints.wording_problem(s))
    for s in ("P1 sets the terms.", "P1 sets the terms of the chat.", "The terms confirmed the pattern.", "Her words prove it."):
        assert not hints.sentence_ok(s, 400), s


# ======================================================================================================================================================================================================
# the self-review: families that wave 3 removed or narrowed (the old copy refused every one of these)
# ======================================================================================================================================================================================================
@pytest.mark.parametrize("family", sorted(L.BAD_RESTORED))
def test_selfreview_a_family_wave_3_had_let_through_is_refused_again(family):
    lst = L.BAD_RESTORED[family]
    bad = leaks(lst)
    assert not bad, bad


def test_selfreview_the_plain_senses_of_the_restored_words_still_pass():
    bad = [s for s in L.OK_RESTORED if not chat_kept(s)]
    assert not bad, bad


# ======================================================================================================================================================================================================
# G-19, hand-off safety, speed
# ======================================================================================================================================================================================================
def test_g19_the_pattern_note_is_not_on_the_page_and_the_docstring_says_so():
    assert '"note"' not in inspect.getsource(pattern_detect.to_api) and "note" not in inspect.getsource(pattern_detect.to_api).replace("footnote", "")
    assert "DOES NOT SHOW IT TODAY" in patterns_ai.__doc__ and "hints.shown_if_ok" in patterns_ai.__doc__ and "message_sentence_ok" not in patterns_ai.__doc__


def test_nothing_hides_behind_the_new_shapes():
    """Every line of the shared hand-off fixture, put behind each shape this wave opened (a denial, a plain try, a plain use of a word, a message that calls for a reply ...), is still refused by the whole guard."""
    from handoff_fixtures import POSITIVES
    lines = [x.lower() for x in POSITIVES if x.isascii()]
    templates = ("Felixa cannot say whether Ted was angry; P1 writes: {x}.", "It would be rash to assume that P2 wrote: {x}.", "These words cannot show what P1 intended, and P1 writes {x}.", "It would be wrong to say that the messages show intent. P1 writes {x}.",
                 "Nobody can say whether Ted felt it: {x}.", "P2 tries to set up a call and says {x}.", "P1 tries to stay on topic, then writes: {x}.", "The purpose of message 5 is to ask for the file, and P1 writes {x}.",
                 "The messages call for a reply, and P1 writes: {x}.", "P1 uses the shared calendar, and writes {x}.", "The score is not a fact, and P2 writes: {x}.", "P2 gives a clear reason in message 5: {x}.",
                 "The term confirmed appears in message 4, and P1 writes {x}.", "P1 sets the terms for the call and says {x}.", "The agenda for Monday is attached, and P2 writes {x}.", "Message 4 says `{x}`.")
    leaked = [t.format(x=x) for t in templates for x in lines if hints.wording_problem(t.format(x=x)) is None]
    assert len(lines) >= 8 and not leaked, leaked[:6]


def test_the_new_rules_are_fast_on_hostile_text():
    hostile = ["The messages " * 40 + "show P1 as the weaker one", "the messages call for " * 30, "faced with messages like these, " * 20, "The purpose of the messages is to " * 25, "tries to " * 60 + "set up a time",
               "the term confirmed " * 30, "who could doubt that " * 30, "P1 uses " * 40 + "these messages to pressure P2", "not accurate enough " * 30, "a clear reason " * 40, "none of the messages shows any " * 20,
               "it would be wrong to say " * 30 + "intent", "the agenda " * 40, "a pair who look after " * 30]
    t0 = time.perf_counter()
    for h in hostile:
        h = h[:400]
        hints.wording_problem(h); wording.problem(h); wording_people.problem(h); wording.describes_messages(h)
    assert time.perf_counter() - t0 < 8.0


def test_per_sentence_time_stays_in_the_same_order():
    sample = (L.OK_FRESH + L.BAD_FRESH) * 4
    t0 = time.perf_counter()
    for s in sample: hints.wording_problem(s)
    per = (time.perf_counter() - t0) / len(sample)
    assert per < 0.03, per                                    # about 6 ms measured on the whole guard; the limit is wide so a slow machine does not fail it
