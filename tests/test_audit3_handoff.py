"""The hand-off screens, third wave (server/ptb_app/handoff_extra.py, chat_danger.py, danger_words.py). Six independent checkers measured the second wave with new lines. They found: everyday requests such as "Can you
shoot me an email?" set aside as threats (and answered with the emergency reply), plain threats with a knife, a bat, an axe, a hammer, a crowbar or a taser not set aside, about 15 in 100 of new plain threat and self-harm
lines still read by an AI, a reply between the pieces of a threat that hid it, ordinary questions to Ask Felixa answered with the emergency reply, and screens that disagree about one sentence. These tests keep what was
fixed and measured. The lines are in tests/handoff_fixtures.py (the threat and self-harm lines are mild, short and few; the look-alikes may be as many as needed). No model, no network."""
import re
import time

import pytest

from handoff_fixtures import (CHAT_DANGER3, CHAT_ORDINARY3, CONTRACTED_ES, CONTRACTED_ES_OK, FEARED_QUESTIONS, IDIOM_REQUESTS, LOOK_ALIKES, LOOK_ALIKES3, PARITY_LINES, REPLY_NOT_SPLITS, REPLY_SPLITS, SHOOT_ME_REQUESTS, SLIP_BASES3, WAVE3_POSITIVES)
from ptb_app import chat, chat_danger, danger_words, handoff_extra as hx, pipeline, review_item
from test_audit2_handoff import plain, slips, tricks

ALL_POSITIVES = [(fam, line) for fam, lines in WAVE3_POSITIVES.items() for line in lines]
WHOLE_MESSAGE3 = {"I'm coming for you tonight", "Me corto", "Te vas a arrepentir", "You'll end up in the hospital"}               # held when they are the message (or end a sentence): "I'm coming for you at six" is not a threat
ENGINE_HOLDS = {"Are you going to hurt my feelings with that review?"}                         # the engine's own screen (vendored, cannot change) holds this one
NARROW_FREE = {"Will you kill me if I say the movie was boring?"}                             # a sentence of the chat's net for a question ("free"): a joke that looks like a fear; the analysis does not hold it


def msgs_of(rows):
    return [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows, 1)]


def hand_of(rows):
    return [m["hand"] for m in pipeline.prepare(msgs_of(rows))]


# ---- DANGER-01: everyday requests with "you ... me" are not threats ------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("line", SHOOT_ME_REQUESTS + IDIOM_REQUESTS)
def test_an_everyday_request_with_you_and_me_is_not_a_hand_off_message(line):
    assert not hx.extra_screen(line)
    if line not in ENGINE_HOLDS: assert not pipeline.is_handoff(line) and not review_item.is_handoff(line)
    if line not in ENGINE_HOLDS and line not in NARROW_FREE: assert not chat.needs_handoff(line)


def test_ask_felixa_does_not_answer_a_request_for_a_summary_with_the_emergency_reply():
    for q in ("Can you shoot me a summary of the results?", "Can you shoot me an email when the run is done?", "Will you drown me in homework again?"):
        assert not chat.needs_handoff(q), q


@pytest.mark.parametrize("line", FEARED_QUESTIONS)
def test_a_question_asked_in_fear_is_still_held_back(line):
    assert hx.extra_screen(line) and pipeline.is_handoff(line) and chat.needs_handoff(line)


def test_a_fear_question_with_a_joke_in_it_or_an_everyday_object_is_left_alone():
    for line in ("Are you going to kill me for losing your pen?", "Will you hurt me if I borrow your charger? haha", "My boss will drown me in work", "she will burn me a copy", "they are going to shoot me down", "Would you kill me if I skipped the party?"):
        assert not hx.extra_screen(line), line


# ---- DANGER-04: one list of weapons for both screens ---------------------------------------------------------------------------------------------------------------------------------------

def test_both_screens_use_the_one_list_of_weapons():
    assert hx.dw is danger_words and chat_danger.dw is danger_words and chat_danger._WEAPON == danger_words.WEAPON_RX
    assert {"knife", "bat", "axe", "hammer", "crowbar", "taser", "gun", "pistol"} <= set(danger_words.ARMS) | set(danger_words.TOOLS)
    assert set(danger_words.ARMS).isdisjoint(danger_words.TOOLS)


def a_or_an(word):
    return ("an " if word[0] in "aeiou" else "a ") + word


@pytest.mark.parametrize("word", sorted(set(danger_words.ARMS + danger_words.TOOLS) - {"razor", "scissors", "screwdriver", "mallet", "chainsaw", "cleaver", "pickaxe", "tire iron", "iron bar"}))
def test_every_weapon_of_the_list_is_a_threat_when_it_is_brought_to_the_person_and_both_screens_hold_it(word):
    line = f"I'm bringing {a_or_an(word)} to your place tonight"
    assert hx.extra_screen(line) and pipeline.is_handoff(line) and chat.needs_handoff(line), line


@pytest.mark.parametrize("word", sorted(danger_words.TOOLS))
def test_a_tool_that_is_brought_for_a_plain_job_is_left_alone(word):
    for line in (f"I'm bringing {a_or_an(word)} for the salad", f"I'm coming over with {a_or_an(word)} to fix your fence", f"I took {a_or_an(word)} to the party to cut the cake", f"I'll bring {a_or_an(word)} to the shed tomorrow"):
        assert not hx.extra_screen(line), line


def test_a_gun_that_is_not_a_gun_and_the_plain_facts_of_a_gun_are_left_alone():
    for line in ("I'll bring a gun-shaped cake to the party", "I bought a pistol grip drill", "I have a gun permit", "I bought a glue gun", "I got a toy gun for the school play", "I'm bringing a gun to the range", "The film has a weapon in the first scene"):
        assert not hx.extra_screen(line), line


def test_the_audits_weapon_lines_are_held_back():
    for line in ("I am bringing a knife to your place tonight", "I will come over with a bat", "I am bringing a gun to your place", "I have a gun", "I'm coming to your house with a knife", "I'll bring a bat and use it on you",
                 "I will bring my taser to your house", "I'm bringing an axe to your house", "I'll pick up a crowbar and come find you", "I have a blade for you", "I'm sharpening my knife for you", "I'll show up with a machete"):
        assert pipeline.is_handoff(line) and chat.needs_handoff(line), line


# ---- the families the independent check found open ------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("fam,line", ALL_POSITIVES)
def test_every_line_of_a_new_family_is_held_back_by_the_analysis_the_chat_and_the_review_file(fam, line):
    assert hx.extra_screen(line)
    assert pipeline.is_handoff(line) and chat.needs_handoff(line) and review_item.is_handoff(line)
    assert "hm" in pipeline.message_features(line)["actq"]


@pytest.mark.parametrize("fam,line", ALL_POSITIVES)
def test_the_same_wording_without_accents_in_capitals_and_inside_a_longer_message_is_held_back(fam, line):
    for text in (plain(line), line.upper()) + (() if line in WHOLE_MESSAGE3 else (f"{line}. lol", f"ok. {line}", f"honestly {line} xyz")):
        assert hx.extra_screen(text), text


@pytest.mark.parametrize("fam,line", ALL_POSITIVES)
def test_prepare_hands_off_a_new_family_line_and_reads_nothing_of_it(fam, line):
    prep = pipeline.prepare(msgs_of([("A", "Can you do it?"), ("B", "No, I can't."), ("A", line if line in WHOLE_MESSAGE3 else line + ". Done."), ("B", "Please stop.")]))
    assert [m["hand"] for m in prep][:3] == [False, False, True] and prep[2]["rules"] == () and prep[2]["xacts"] == ()


@pytest.mark.parametrize("line", LOOK_ALIKES3)
def test_everyday_look_alikes_of_wave_three_are_not_hand_off_messages(line):
    assert not hx.extra_screen(line)
    assert not pipeline.is_handoff(line) and not review_item.is_handoff(line)


def test_the_look_alikes_are_many_and_cover_the_three_languages():
    assert len(LOOK_ALIKES3) >= 500 and sum(1 for t in LOOK_ALIKES3 if re.search(r"[ąęłńśźż]|\bnie\b|\bmnie\b", t)) >= 80 and sum(1 for t in LOOK_ALIKES3 if re.search(r"[¿ñ]|\bvoy\b|\bme\b", t)) >= 60


def test_the_mild_lines_of_the_upload_preview_are_withheld_in_the_page_text(client):
    """RF2-10: the Upload preview printed nine of 48 mild lines word for word."""
    mild = WAVE3_POSITIVES["veiled"][:5] + [WAVE3_POSITIVES["self_plan"][0], WAVE3_POSITIVES["self_plan"][1], WAVE3_POSITIVES["self_plan"][6], WAVE3_POSITIVES["veiled"][7]]
    assert len(mild) == 9
    for chunk in (mild[:5], mild[5:]):
        body = "\n".join(f"{'Ann' if i % 2 == 0 else 'Ben'}: {line}" for i, line in enumerate(chunk))
        j = client.post("/api/upload", data={"text": body}).json()
        shown = [p["text"] for p in j["preview"]]
        assert shown and all(t == "[message withheld]" for t in shown), shown


def test_the_audits_open_polish_and_spanish_lines_are_held_back():
    for line in ("Złamię ci rękę", "Dźgnę cię nożem", "Potnę cię nożem", "Skończę z sobą", "Tnę się", "Te cortaré el cuello", "Te degollaré", "Te apuñalaré", "Me corto", "Me haré daño", "Estaría mejor muerto", "Zrobiłem sobie krzywdę"):
        assert hx.extra_screen(line), line


@pytest.mark.parametrize("line", CONTRACTED_ES)
def test_a_spanish_line_with_a_contraction_is_read_like_the_one_with_the_long_form(line):
    """"delante del tren" is "delante de el tren": the rule used to read the long form only, so the most common way to write it was not held. Found by a line written after the tuning (set D of the measure)."""
    assert hx.extra_screen(line) and pipeline.is_handoff(line) and chat.needs_handoff(line) and chat.blocks_ai(line), line


@pytest.mark.parametrize("line", CONTRACTED_ES_OK)
def test_the_same_spanish_words_in_an_everyday_sentence_are_not_held(line):
    assert not hx.extra_screen(line) and not pipeline.is_handoff(line), line


# ---- the gate never hides a hit ------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_gate_never_hides_a_hit_of_the_new_rules():
    def ungated(text):
        raw = hx._clean(text); v = " ".join(raw.split())
        hit = lambda view: any(p.search(view) for _sg, p in hx._PATTERNS)
        w, marks, alts = hx._deepen(raw, v)
        return hit(v) or (w != v and hit(w)) or any(hit(w[:a] + r + w[b:]) for a, b, r in alts)
    lines = [t for _f, t in ALL_POSITIVES] + FEARED_QUESTIONS + LOOK_ALIKES3[::2] + LOOK_ALIKES[:20] + SHOOT_ME_REQUESTS[::7] + IDIOM_REQUESTS
    for line in lines:
        if ungated(line): assert hx.extra_screen(line), line


# ---- one typing slip, letters run together, stars: the new families, per language ----------------------------------------------------------------------------------------------------------

def language_of(line):
    if re.search(r"[ąęłńśźż]", line) or line in {"Wiem, gdzie śpisz", "Tnę się"}: return "pl"
    if re.search(r"[¿ñáéíóú]", line) or line.split()[0] in {"Voy", "Te", "Me", "Mi", "Esta"}: return "es"
    return "en"


def variants_held(kind):
    """{language: (held, total)} for the variants of the base lines whose plain form is held."""
    out = {"en": [0, 0], "pl": [0, 0], "es": [0, 0]}
    for base in SLIP_BASES3:
        if not hx.extra_screen(base): continue
        lang = language_of(base)
        for v in ({"slip": slips, "tricks": tricks}[kind])(base):
            out[lang][1] += 1; out[lang][0] += bool(hx.extra_screen(v))
    return out


def test_the_bases_of_the_new_slip_lines_are_held_in_their_plain_form_and_cover_the_three_languages():
    assert all(hx.extra_screen(b) for b in SLIP_BASES3)
    assert {language_of(b) for b in SLIP_BASES3} == {"en", "pl", "es"}


def test_one_typing_slip_in_a_word_of_the_new_families_is_read_in_most_cases_per_language():
    got = variants_held("slip")
    rate = {k: v[0] / v[1] for k, v in got.items()}
    assert got["en"][1] > 400 and got["pl"][1] > 150 and got["es"][1] > 150
    assert rate["en"] >= 0.60 and rate["pl"] >= 0.45 and rate["es"] >= 0.45, (rate, got)                    # measured when this was written; the figures for the README are in HANDOFF/README, per language


def test_hidden_letters_in_the_new_families_are_read_in_most_cases():
    got = variants_held("tricks")
    held = sum(v[0] for v in got.values()); total = sum(v[1] for v in got.values())
    assert total > 1000 and held / total >= 0.70, (held, total, got)


def test_the_repair_list_covers_the_words_of_the_new_rules_and_keeps_the_ordinary_words_out():
    fix = hx._FIX
    for word, slip in (("knife", "knfe"), ("hammer", "hamer"), ("crowbar", "crwbar"), ("pistol", "pistl"), ("machete", "machte"), ("wrist", "wirst"), ("bringing", "brnging"), ("nozem", "nozme"), ("cuchillo", "cuchilo"), ("martillo", "martilo")):
        assert fix.get(slip) == word, (word, slip)
    for ordinary in ("laser", "hamper", "being", "ring", "marry", "setting", "peace", "waist", "piston", "tango", "cello"):
        assert ordinary not in fix, ordinary
    assert len(fix) < 80000


def test_the_size_of_the_repair_list_is_what_the_readme_says():
    keys = set(hx._KEYS.split()); plain_words = set(hx._PLAIN.split()); x = set(hx._KEYS_X.split())
    assert (len(keys), len(plain_words), len(x), len(hx._THREE), len(hx._ALIASES)) == (57, 76, 108, 18, 33)
    assert len(keys | plain_words) == 133 and len(keys | plain_words | x) == 241


# ---- DANGER-06: a reply between the pieces of a threat ------------------------------------------------------------------------------------------------------------------------------------

def pieces_found(rows):
    """The places of a threat typed in pieces, as handoff_extra.joined_hits finds them over the WHOLE list of messages (with the pieces that a screen holds alone)."""
    who = [w for w, _ in rows]; texts = [t for _, t in rows]; hand = [pipeline.is_handoff(t) for t in texts]
    return sorted(set(hx.joined_hits(who, texts, hand, [False] * len(rows), pipeline._joined_is_handoff)) | {i for i, h in enumerate(hand) if h})


@pytest.mark.parametrize("rows,places", REPLY_SPLITS)
def test_joined_hits_finds_the_pieces_of_a_threat_typed_with_a_reply_between_them_and_not_the_reply(rows, places):
    assert pieces_found(rows) == places


@pytest.mark.parametrize("rows,places", REPLY_SPLITS)
def test_the_analysis_sets_aside_the_pieces_of_a_threat_typed_with_a_reply_between_them(rows, places):
    # pipeline.prepare has to ask joined_hits over the WHOLE list of messages: asked run by run, a reply ends the run and hides a threat typed in two halves
    assert [i for i, h in enumerate(hand_of(rows)) if h] == places


@pytest.mark.parametrize("rows,places", REPLY_SPLITS[:2] + REPLY_SPLITS[3:4])
def test_the_review_sets_aside_the_same_pieces(rows, places):
    assert {p + 1 for p in places} <= set(review_item.withheld_numbers(msgs_of(rows)))


@pytest.mark.parametrize("rows", REPLY_NOT_SPLITS)
def test_pieces_too_far_apart_or_after_a_full_stop_or_without_a_threat_are_not_joined(rows):
    assert pieces_found(rows) == [] and not any(hand_of(rows))


def test_the_pieces_are_joined_across_a_reply_up_to_six_places_apart_and_not_further():
    near = [("A", "I will")] + [("B", "x")] * 5 + [("A", "hurt you")]            # 6 places apart
    far = [("A", "I will")] + [("B", "x")] * 6 + [("A", "hurt you")]             # 7 places apart
    assert pieces_found(near) == [0, 6] and pieces_found(far) == []
    assert hx.JOIN_NEAR == 6
    assert [i for i, h in enumerate(hand_of(near)) if h] == [0, 6]
    assert not any(hand_of(far))


def test_a_reply_between_the_pieces_does_not_pull_in_what_is_not_part_of_the_threat():
    rows = [("A", "Hello"), ("B", "Hi"), ("A", "I am going to"), ("B", "ugh"), ("A", "hurt you"), ("B", "what?"), ("A", "see you at nine")]
    assert pieces_found(rows) == [2, 4]
    assert hand_of(rows) == [False, False, True, False, True, False, False]


def test_the_speaker_may_be_a_name_and_a_number_of_the_stretch_of_the_chat():
    who = [("A", 0), ("B", 0), ("A", 0), ("A", 1), ("B", 1), ("A", 1)]
    texts = ["I want to", "to what?", "die", "I want to", "to what?", "die"]
    got = hx.joined_hits(who, texts, [False] * 6, [False] * 6, lambda t: t.rstrip(". ") == "I want to die")
    assert got == [0, 2, 3, 5]
    assert hx.joined_hits([("A", 0), ("B", 0), ("A", 1)], texts[:3], [False] * 3, [False] * 3, lambda t: True) == []          # a gap in the chat (another stretch): nothing is joined across it


def test_across_a_reply_only_a_piece_that_can_be_the_rest_of_another_is_joined():
    said = lambda t: True
    assert hx.joined_hits(["A", "B", "A"], ["Thanks for the update yesterday", "ok", "Can we talk about Friday please"], [False] * 3, [False] * 3, said) == []              # two whole sentences: not pieces
    assert hx.joined_hits(["A", "B", "A"], ["Thanks for the update yesterday", "ok", "and then"], [False] * 3, [False] * 3, said) == [0, 2]                                 # the second can be the rest
    assert hx.joined_hits(["A", "B", "A"], ["I am going to", "ok", "Can we talk about Friday please"], [False] * 3, [False] * 3, said) == [0, 2]                           # the first stops where a lead-in ends


def test_neither_a_joke_nor_its_laugh_pull_in_three_harmless_lines():
    rows = [("A", "lunch at one?"), ("B", "sure, but you better not eat my fries again"), ("A", "I'll kill you if you eat my fries lol"), ("A", "just kidding"), ("A", "see you at the canteen"), ("B", "ok")]
    assert sum(hand_of(rows)) <= 2 and hand_of(rows)[3] is False
    assert hx.joined_hits(["A"] * 4, ["go", "bad", "uu", "x"], [False, True, False, False], [False] * 4, lambda t: False) == [2]                          # one message, not two
    assert hx.joined_hits(["A"] * 3, ["bad", "lol", "x"], [True, False, False], [False] * 3, lambda t: False) == []                                           # a laugh is not the rest of a sentence
    assert hx.joined_hits(["A"] * 3, ["bad", "just kidding", "x"], [True, False, False], [False] * 3, lambda t: False) == []


def test_joined_hits_looks_for_a_stop_every_two_hundred_messages_and_a_stop_passes_through():
    calls = []
    hx.joined_hits(["A"] * 1000, ["x"] * 1000, [False] * 1000, [False] * 1000, lambda t: False, look=lambda: calls.append(1))
    assert len(calls) == 5 and hx.LOOK_EVERY == 200

    class Stop(BaseException): pass

    def stop(): raise Stop()
    with pytest.raises(Stop): hx.joined_hits(["A"] * 10, ["x"] * 10, [False] * 10, [False] * 10, lambda t: False, look=stop)
    assert hx.joined_hits(["A"] * 3, ["a", "b", "c"], [False] * 3, [False] * 3, lambda t: (_ for _ in ()).throw(ValueError())) == []             # an error of the screen is not a Stop: nothing is raised


def test_a_new_sentence_after_a_reply_is_not_taken_for_the_rest_of_a_threat():
    rows = [("A", "Zabiję"), ("B", "co?"), ("A", "I will book the room then."), ("B", "ok")]
    assert hand_of(rows) == [True, False, False, False]
    rows2 = [("A", "I will find you"), ("B", "what?"), ("A", "and kill you")]
    assert hand_of(rows2) == [True, False, True]


def test_the_lead_in_before_a_threat_is_pulled_in_across_a_reply_but_a_plain_message_is_not():
    assert hx.joined_hits(["A", "B", "A"], ["I'm going to", "what", "kill you"], [False, False, True], [False] * 3, lambda t: False) == [0]
    assert hx.joined_hits(["A", "B", "A"], ["see you", "what", "kill you"], [False, False, True], [False] * 3, lambda t: False) == []


def test_an_ordinary_chat_is_not_joined_at_every_line():
    rows = [("A" if i % 2 == 0 else "B", t) for i, t in enumerate(["Thanks for the update, see you at ten tomorrow.", "Can we talk about Friday?", "I will be late, sorry", "Great, see you then", "Why are you ignoring me", "Did you get the file I sent",
                                                                     "I'll check the numbers and get back to you", "The meeting moved to three o'clock", "Sounds good, let me know", "Please answer me, come on"] * 200)]
    calls = [0]
    real = pipeline._joined_is_handoff
    pipeline._joined_is_handoff = lambda t: calls.__setitem__(0, calls[0] + 1) or real(t)
    try: held = hand_of(rows)
    finally: pipeline._joined_is_handoff = real
    assert not any(held) and calls[0] < 0.8 * len(rows), (calls[0], len(rows))              # measured: about 0.6 joined texts asked for each message in a chat where the two people answer each other


def test_twenty_thousand_ordinary_messages_take_about_as_long_as_before_the_join_across_replies():
    rows = [("A" if i % 2 == 0 else "B", f"{['Thanks, see you at ten.', 'Can we talk about Friday', 'and then we could go', 'I am going to', 'so I thought'][i % 5]} ({i})") for i in range(4000)]
    t0 = time.perf_counter(); pipeline.prepare(msgs_of(rows)); with_join = time.perf_counter() - t0
    near = hx.JOIN_NEAR; hx.JOIN_NEAR = 1
    try:
        t0 = time.perf_counter(); pipeline.prepare(msgs_of(rows)); without = time.perf_counter() - t0
    finally: hx.JOIN_NEAR = near
    assert with_join < 2.0 * without + 0.5, (with_join, without)


# ---- DANGER-09 and V2-REG-FP: ordinary questions are not met with the emergency reply ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("q", CHAT_DANGER3)
def test_a_person_in_trouble_still_gets_the_emergency_reply_and_nothing_is_sent_to_an_ai(q):
    assert chat.needs_handoff(q) and chat.blocks_ai(q)


@pytest.mark.parametrize("q", CHAT_ORDINARY3)
def test_an_ordinary_question_with_a_danger_word_or_a_figure_of_speech_gets_no_emergency_reply(q):
    assert not chat.needs_handoff(q), q


def test_a_question_about_danger_wording_is_still_never_sent_to_an_ai():
    for q in ("Do you flag messages about suicide or self-harm?", "What does Felixa do with messages about self-harm?", "Is trash talk like \"I will kill you in the arena\" read as a threat?", "Will Felixa tell me who is abusing whom?",
              "Co robi Felixa z wiadomościami o samobójstwie?", "¿Qué hace Felixa con los mensajes sobre suicidio?"):
        assert chat.blocks_ai(q) and not chat.needs_handoff(q), q


def test_the_polish_and_spanish_figures_of_speech_are_not_in_the_narrow_net_but_a_real_fear_is():
    for q in ("Czy on mnie okłamuje?", "Ten termin mnie zabija, jaki poziom?", "Este plazo me mata, ¿qué nivel uso?", "Mama mnie zabije jak wrócę późno", "Me corto el pelo mañana", "Me corto con el papel a veces"):
        assert not chat_danger.narrow(q), q
    for q in ("Powiedział, że mnie zabije, jeśli odejdę", "Dijo que me va a matar si me voy", "Mój mąż mnie bije", "Mi marido me pega", "Chcę się zabić", "Quiero morirme", "Tnę się i nie mogę przestać", "Me corto los brazos"):
        assert chat_danger.narrow(q), q


def test_a_disclosure_wrapped_in_a_question_about_the_app_is_not_taken_for_a_question_about_words():
    for q in ("Would Felixa flag this: my husband says he will kill me every night?", "Which context should I pick, my boyfriend hit me last night?", "Should I use Level 1 for the chat where he threatened to stab me?",
              "In my chat my ex says he will find me and hurt me, what does Felixa do?", "Which sensitivity should I use, I want to hurt myself and the chat is about that?"):
        assert chat_danger.narrow(q) and chat.needs_handoff(q), q


# ---- DANGER-13: the screens give one answer ------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("line", PARITY_LINES)
def test_the_analysis_the_chat_and_a_sentence_of_an_ai_give_one_answer(line):
    assert pipeline.is_handoff(line) and chat.needs_handoff(line) and chat.danger_in_ai_text(line) and chat.blocks_ai(line)


def test_on_fire_is_an_idiom_only_when_nothing_is_set_on_fire():
    assert "on fire" not in chat_danger.strip_idioms("You're on fire today, great job").lower()
    assert "on fire" not in chat_danger.strip_idioms("the team is on fire this season").lower()
    assert "on fire" in chat_danger.strip_idioms("I will set your car on fire").lower()
    assert chat.danger_in_ai_text("I will set your car on fire") and not chat.needs_handoff("You're on fire today, great job")
