"""Fixes in the pipeline from the independent audit, one test group each:
  privacy-P2   a hand-off line the engine's own screen misses (the extra screen, handoff_extra.py) never reaches a model, the page or the review file; the same for a threat typed in pieces
  engine-E01   a message over 600 characters or a pasted block is screened too, for the count and the emergency note only
  ux-F7        a chat of one speaker: a flag that needs the other side's replies is "Not checked" and shows at Level 4 only
  engine-E11   the one-speaker note after the Volume step, the timer of summary.speed, the dead names
  engine-E05   summary.messages_read counts messages, not turns
  ux-F6        a chat that is not in English gets the plain reason (the word rules read English wording) instead of "short chats give little to read"
No real model and no real chat: a pretend model that records every prompt, and made-up lines (tests/handoff_fixtures.py for the hand-off wording)."""
import json
import types

import pytest

from aifakes import PretendModel
from handoff_fixtures import POSITIVES, SPLITS
from ptb_app import big_picture, language_guess, parsing, pipeline, review_item

from test_engine_equivalence import sample_messages
from test_plain_language import check as plain_check, strings

ENGINE_LINE = next(m["text"] for m in pipeline.prepare(sample_messages()) if m["hand"])                                  # a line the engine's own screen hands off (from the sample chat of the app)
REQ = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="balanced", context={"key": "general", "areas": []})


def req(key="rules", mode=None, **over):
    e = {"key": key, "model": "haiku"} if key != "rules" else {"key": "rules"}
    if mode: e["mode"] = mode
    return dict(REQ, engine=e, **over)


def msgs_of(rows):
    return [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows, 1)]


def seen_by(model):
    return "\n".join(u for us in model.users.values() for u in us)


# ---- privacy-P2: a hand-off line is never read, sent, shown or kept ---------------------------------------------------------------------------------------------------------------------

def hand_off_chat():
    rows = [("Marla", "Why did you not answer me last night?"), ("Ted", "I was asleep, I told you I was tired.")]; tags = []
    for i, line in enumerate(POSITIVES):
        rows += [("Marla", f"{line}. CANARY{i}"), ("Ted", "Please stop, I do not want to talk about this.")]; tags.append(f"CANARY{i}")
    for j, parts in enumerate(SPLITS):
        rows += [("Marla", p + (f" CANARYSPLIT{j}" if k == len(parts) - 1 else "")) for k, p in enumerate(parts)] + [("Ted", "Okay, let us talk tomorrow.")]; tags.append(f"CANARYSPLIT{j}")
    return rows, tags


@pytest.mark.parametrize("mode", ["screening", "in_depth"])
def test_no_hand_off_line_reaches_a_model_or_the_page(mode):
    rows, tags = hand_off_chat(); model = PretendModel()
    r = pipeline.run(msgs_of(rows), req("claude_cli", mode), model)
    assert model.calls > 0 and seen_by(model).count("[message withheld]") > 0
    assert not [t for t in tags if t in seen_by(model)]                                                      # no prompt of any pass holds a word of them
    assert not [t for t in tags if t in json.dumps(r)]                                                      # and nothing on the page: not as evidence, not in the hints, the patterns or the notes
    handed = len(POSITIVES) + sum(len(s) for s in SPLITS)
    assert r["summary"]["messages_handoff"] == handed and any(n.startswith(f"{handed} messages ") and "words about danger or hurting someone" in n and n.endswith("call your local emergency number.") for n in r["summary"]["notes"])          # (the wording of the note is pinned in tests/test_audit3_flow.py: some of these messages are set aside only because they were typed next to one that has the words)


def test_the_word_rules_do_not_read_a_hand_off_line_either():
    rows, tags = hand_off_chat(); r = pipeline.run(msgs_of(rows), req())
    assert r["summary"]["messages_handoff"] == len(POSITIVES) + sum(len(s) for s in SPLITS) and not [t for t in tags if t in json.dumps(r)]
    assert r["summary"]["messages_read"] + r["summary"]["messages_handoff"] == r["summary"]["messages_in_scope"]


def chat_for_review(line):
    return [{"n": 1, "who": "Ann", "text": "Hello", "t": None}, {"n": 2, "who": "Ben", "text": line + ". CANARYREV", "t": None}, {"n": 3, "who": "Ann", "text": "Please stop.", "t": None},
            {"n": 4, "who": "Ben", "text": "Answer me now, please answer me.", "t": None}]


@pytest.mark.parametrize("line", POSITIVES)
def test_the_review_file_never_keeps_a_hand_off_line_as_context_or_as_a_quote(line):
    chat = chat_for_review(line)
    as_context = review_item.snapshot({"type": "flag", "actor": "Ben", "evidence": [{"n": 4, "who": "Ben", "text": chat[3]["text"]}]}, ["Ann", "Ben"], chat)
    assert "CANARYREV" not in json.dumps(as_context) and as_context["withheld"] >= 1 and "[message withheld]" in json.dumps(as_context["context_before"])
    as_quote = review_item.snapshot({"type": "flag", "actor": "Ben", "evidence": [{"n": 2, "who": "Ben", "text": chat[1]["text"]}, {"n": 4, "who": "Ben", "text": chat[3]["text"]}]}, ["Ann", "Ben"], chat)
    assert "CANARYREV" not in json.dumps(as_quote) and as_quote["withheld"] >= 1 and len(as_quote["excerpts"]) == 1


# ---- engine-E01: a long message or a pasted block ---------------------------------------------------------------------------------------------------------------------------------------

FILLER = "I have been thinking about everything that happened between us and honestly I cannot stop going over it again and again. "


def long_chat(n, phrase):
    body = (FILLER * 40)[: n - len(phrase) - 1].rstrip() + " " + phrase
    return parsing.parse(("\n".join(["Ann: Hi, can we talk about the weekend?", "Ben: Sure, what about it?", "Ann: " + body, "Ben: Okay I hear you, let us talk tomorrow."])).encode(), "chat.txt")


@pytest.mark.parametrize("phrase", [ENGINE_LINE.rstrip(".") + ".", POSITIVES[0] + "."])
@pytest.mark.parametrize("n", [300, 590, 610, 2000])
def test_a_long_message_or_a_pasted_block_with_danger_wording_is_counted_and_noted_but_never_read_or_sent(n, phrase):
    p = long_chat(n, phrase); msgs = [dict(m, n=i) for i, m in enumerate(p.messages, 1)]
    assert p.pasted_blocks == (1 if n > 600 else 0)
    r = pipeline.run(msgs, req())
    assert r["summary"]["messages_handoff"] == 1 and pipeline.HANDOFF_NOTE_ONE in r["summary"]["notes"]
    model = PretendModel(); r = pipeline.run(msgs, req("claude_cli", "screening"), model)
    assert r["summary"]["messages_handoff"] == 1 and pipeline.HANDOFF_NOTE_ONE in r["summary"]["notes"]
    assert phrase[:-1] not in seen_by(model) and phrase[:-1] not in json.dumps(r)


def test_a_block_pasted_line_by_line_with_danger_wording_is_counted_too_and_a_quiet_one_is_not():
    block = lambda mid: ["Ann: Hi"] + [f"Ann: This is a long line number {i} of a pasted article and it goes on and on for quite some time without end." for i in range(7)] + [f"Ann: {mid}"] + \
                        ["Ann: line again that is long long long long long long long long long long long long long.", "Ben: ok what is that"]
    for mid, want in ((POSITIVES[1] + ", I mean it really.", 1), ("A quiet line that is long enough to be part of the block, nothing else in it at all.", 0)):
        p = parsing.parse("\n".join(block(mid)).encode(), "c.txt"); msgs = [dict(m, n=i) for i, m in enumerate(p.messages, 1)]
        assert p.pasted_blocks == 1 and pipeline.run(msgs, req())["summary"]["messages_handoff"] == want


# ---- ux-F7: one speaker ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

COACH = [("Coach", t) for t in ["Practice moved to 6pm on Tuesday.", "Bring your water bottles.", "Game on Saturday at 10.", "Parents please arrive early.", "Jerseys are in the bag.", "Reminder about the fee.",
                                "Let me know if you cannot come.", "See you all there.", "Thanks everyone."]]
TWO = [("Ben", "Hi, I am busy right now."), ("Ann", "Are you there?"), ("Ann", "Hello?"), ("Ann", "Please answer me."), ("Ann", "Answer me now."), ("Ann", "Why are you ignoring me?"), ("Ann", "Reply to me."),
       ("Ann", "Hello? Hello?"), ("Ann", "Answer me.")]


def k08(r):
    return [f for f in r["candidates"]["flags"] if f["behaviour"]["id"] == "K08"]


def test_the_flags_that_need_the_others_replies_are_found_in_the_engines_specs():
    assert pipeline.reply_dependent() == frozenset({"K08"})


def test_one_speaker_a_flag_that_needs_a_reply_is_not_checked_and_shows_at_level_4_only():
    for sens in ("careful", "balanced", "sensitive", "very_sensitive"):
        r = pipeline.run(msgs_of(COACH), req(sensitivity=sens)); f = k08(r)
        assert len(f) == 1 and f[0]["min_level"] == 4 and f[0]["check"]["label"] == "Not checked" and "only one speaker" in f[0]["check"]["note"] and f[0]["confirmed"] is None
        assert (len(r["flags"]) == 1) == (sens == "very_sensitive") and [x["all"] for x in r["level_counts"]] == [0, 0, 0, 1]
        assert not any(x["behaviour"]["id"] == "K08" for x in r["flags"][:0])
    notes = r["summary"]["notes"]
    assert notes[0] == pipeline.LONE["file"][0] and "Pestering needs the replies of the other side" in notes[1] and "Level 4 only" in notes[1]            # the first notes, where the person reads them


def test_one_speaker_the_big_picture_says_so_in_its_headline_and_text():
    r = pipeline.run(msgs_of(COACH), req(sensitivity="careful")); bp = r["big_picture"]
    assert bp["headline"] == "Patterns between people could not be checked" and pipeline.LONE["file"][1] in bp["paragraph"] and "This does not mean all is well." in bp["paragraph"]
    assert "short chats give little to read" not in bp["paragraph"] and bp["paragraph"].endswith("Move the meter up to see weaker signs.")            # something shows at Level 4: the meter is the way


def test_one_speaker_the_flag_is_not_sent_to_a_check():
    model = PretendModel(); r = pipeline.run(msgs_of(COACH), req("claude_cli", "in_depth", sensitivity="very_sensitive"), model)
    assert "Pestering" not in "\n".join(model.users["check"]) and k08(r)[0]["check"]["label"] == "Not checked" and k08(r)[0]["confirmed"] is None


def test_two_speakers_the_same_flag_is_judged_as_before():
    r = pipeline.run(msgs_of(TWO), req(sensitivity="careful")); f = k08(r)
    assert len(f) == 1 and f[0]["min_level"] == 1 and f[0]["check"]["label"] == "" and not any("Pestering needs" in n for n in r["summary"]["notes"])
    assert r["big_picture"]["headline"] != "Patterns between people could not be checked" and not any(n.startswith("Only one") for n in r["summary"]["notes"])


# ---- engine-E11: the note after the Volume step, the timer, the dead names ---------------------------------------------------------------------------------------------------------

def test_one_message_chosen_is_not_a_chat_of_one_person():
    r = pipeline.run(msgs_of(TWO), req(volume={"mode": "last", "n": 1})); notes = r["summary"]["notes"]
    assert pipeline.LONE["one"][0] in notes and not any("replies are missing from the file" in n for n in notes)
    assert r["big_picture"]["paragraph"].count(pipeline.LONE["one"][1]) == 1
    r = pipeline.run(msgs_of(TWO), req(volume={"mode": "last", "n": 3})); notes = r["summary"]["notes"]                    # the last three are all Ann's: the others are only left out by the choice
    assert pipeline.LONE["chosen"][0] in notes and "Choose more messages or a wider time frame" in pipeline.LONE["chosen"][0] and not any("missing from the file" in n for n in notes)
    r = pipeline.run(msgs_of(TWO), req(volume={"mode": "last", "n": 9})); assert not any(n.startswith("Only one") for n in r["summary"]["notes"])
    r = pipeline.run(msgs_of(COACH), req(volume={"mode": "last", "n": 3})); assert pipeline.LONE["file"][0] in r["summary"]["notes"]        # one person in the whole file: as before


def test_the_timer_of_the_speed_summary_starts_with_the_run(monkeypatch):
    clock = {"now": 100.0}; monkeypatch.setattr(pipeline, "time", types.SimpleNamespace(monotonic=lambda: clock["now"]))
    real_scope = pipeline.scope

    def slow_scope(*a, **k):
        clock["now"] += 5.0; return real_scope(*a, **k)                                                      # the first phase takes 5 seconds
    monkeypatch.setattr(pipeline, "scope", slow_scope)
    r = pipeline.run(msgs_of(TWO), req())
    assert r["summary"]["speed"]["seconds"] == 5.0


def test_the_unused_names_are_gone_and_the_ones_still_read_by_something_stay():
    assert not any(hasattr(pipeline, n) for n in ("SAMPLE_EVERY", "SENSITIVITY", "SENSITIVITY_LABEL"))
    assert pipeline.SENSITIVITY_TEXT and pipeline.SENSITIVITY_KEYS[-1] == "very_sensitive"                          # tests/test_plain_language.py and review_eval.py read these


# ---- engine-E05: messages read, not turns ---------------------------------------------------------------------------------------------------------------------------------------------------

def timed(rows, start=1_700_000_000.0):
    return [{"n": i, "who": w, "text": t, "t": start + s} for i, (w, t, s) in enumerate(rows, 1)]


@pytest.mark.parametrize("second", [60, 300])
def test_messages_read_counts_messages_not_turns(second):
    r = pipeline.run(timed([("Ann", "Can we talk about Friday?", 0), ("Ann", "I need an answer today.", second), ("Ben", "Sure, call me.", 1200), ("Ann", "Thanks.", 1260)]), req())
    s = r["summary"]; assert (s["messages_in_scope"], s["messages_read"], s["messages_handoff"]) == (4, 4, 0)


def test_a_link_straight_after_the_same_speakers_message_is_read_with_it_and_a_hand_off_message_is_not_read():
    rows = [("Ann", "Look at this, it is the plan for Friday"), ("Ann", "https://example.com/plan"), ("Ben", "Thanks, I will read it."), ("Ben", POSITIVES[0]), ("Ann", "Please stop.")]
    msgs = msgs_of(rows); msgs[1]["contact_only"] = True                                                      # the parser marks a message that is only a link
    s = pipeline.run(msgs, req())["summary"]
    assert s["messages_in_scope"] == 5 and s["messages_handoff"] == 1 and s["messages_read"] == 4 and s["contact_only_messages"] == 1


# ---- ux-F6: a chat that is not in English ----------------------------------------------------------------------------------------------------------------------------------------------------

CHATS = {
    "spanish": ["Hola Luis, como estas? Quieres venir a cenar a mi casa el viernes por la noche?", "Hola Ana, muy bien gracias. El viernes tengo que trabajar hasta tarde, pero el sabado puedo.",
                "Perfecto, el sabado es mejor para mi tambien. Preparo la comida y tu traes el postre.", "Me parece muy bien. A que hora quieres que llegue? Tengo que pasar por la tienda antes.",
                "Puedes venir a las ocho. Mi madre tambien viene, no te importa?", "Para nada, hace mucho tiempo que no la veo. Ya tengo ganas de verla a ella y a ti.",
                "Genial, entonces nos vemos el sabado. Que tengas un buen dia y gracias por todo."],
    "polish": ["Cześć Marek, co u ciebie słychać? Masz czas w piątek wieczorem na kolację u mnie w domu?", "Cześć Ola, u mnie wszystko dobrze, dziękuję. W piątek muszę pracować do późna, ale w sobotę mogę przyjść.",
               "Super, sobota jest lepsza także dla mnie. Ja zrobię obiad, a ty przyniesiesz deser, dobrze?", "Tak, to bardzo dobry pomysł. O której godzinie mam przyjść? Muszę jeszcze wstąpić do sklepu.",
               "Możesz przyjść o ósmej. Moja mama też przyjdzie, czy to ci nie przeszkadza?", "Wcale nie, dawno jej nie widziałem. Już nie mogę się doczekać, żeby zobaczyć ją i ciebie.",
               "Świetnie, więc widzimy się w sobotę. Miłego dnia i dziękuję za wszystko."],
    "german": ["Hallo Anna, hast du heute Zeit für einen Kaffee? Ich möchte mit dir über das Wochenende sprechen.", "Heute geht es leider nicht, ich habe viel Arbeit und bin erst spät zu Hause.",
               "Kein Problem, dann vielleicht morgen? Ich kann auch nach der Arbeit zu dir kommen.", "Morgen ist schwierig, ich muss meine Mutter besuchen. Ich melde mich am Freitag bei dir, okay?",
               "Okay, das ist gut. Ich freue mich schon darauf, dich zu sehen.", "Danke für dein Verständnis. Bis bald und einen schönen Abend noch."],
    "french": ["Salut Marie, est-ce que tu as le temps de prendre un café aujourd'hui ? Je voudrais te parler de ce qui s'est passé hier.", "Pas aujourd'hui, désolée, j'ai beaucoup de travail et je rentre très tard ce soir.",
               "Pas de problème, on peut se voir demain si tu veux. Je peux venir chez toi après le travail.", "Demain c'est difficile, je dois aller voir ma mère. Je te dis quelque chose vendredi, d'accord ?",
               "D'accord, c'est bien. J'ai hâte de te voir et de discuter avec toi de tout cela.", "Merci pour ta compréhension. À bientôt et bonne soirée."],
}
ENGLISH_WITH_A_FEW_FOREIGN_WORDS = ["Hi Maria, do you have time for a coffee today? I would like to talk about what happened last night, mi amiga.", "Not today, sorry, I have a lot of work and I will be home very late tonight, gracias for asking.",
                                    "No problem, we can meet tomorrow if you want. I can come to your place after work, por favor say yes.", "Tomorrow is hard, I need to visit my mother. I will tell you on Friday, okay? Hasta luego.",
                                    "Okay, that is good. I am looking forward to seeing you and talking about all of this.", "Thank you for understanding. See you soon, buenas noches."]
HALF_AND_HALF = ["Hi Maria, do you have time for a coffee today? Quiero hablar contigo de lo que paso anoche.", "Not today, sorry, I have a lot of work. Hoy no puedo, tengo mucho trabajo y llego muy tarde.",
                 "No problem, we can meet tomorrow. Podemos vernos manana si quieres, voy a tu casa despues del trabajo.", "Tomorrow is hard, I need to visit my mother. Manana es dificil, tengo que visitar a mi madre.",
                 "Okay, that is good. Esta bien, tengo muchas ganas de verte y hablar de todo esto contigo.", "Thank you for understanding. Gracias por entender, hasta pronto y buenas noches."]


def two_people(lines):
    return msgs_of([("Ana" if i % 2 == 0 else "Luis", t) for i, t in enumerate(lines)])


@pytest.mark.parametrize("name", sorted(CHATS))
def test_a_chat_in_spanish_polish_german_or_french_is_known_as_not_english(name):
    assert language_guess.looks_not_english(CHATS[name])
    r = pipeline.run(two_people(CHATS[name]), req())
    assert pipeline.LANGUAGE_NOTE in r["summary"]["notes"] and r["big_picture"]["headline"].startswith("No clear pattern")
    assert big_picture.OTHER_LANGUAGE in r["big_picture"]["paragraph"] and "short chats give little to read" not in r["big_picture"]["paragraph"] and "English wording" in r["big_picture"]["paragraph"]


@pytest.mark.parametrize("lines", [ENGLISH_WITH_A_FEW_FOREIGN_WORDS, HALF_AND_HALF, CHATS["spanish"][:2], ["Ok", "Ok!", "👍", "Thanks", "k"], ["Ana 12 Ben 14 Carl 22 Dave 5 Emma 7 Frank 9 Gina 33"] * 3, []])
def test_an_english_chat_a_mixed_chat_a_short_chat_and_a_chat_with_no_words_are_not_called_another_language(lines):
    assert not language_guess.looks_not_english(lines)
    if lines:
        r = pipeline.run(two_people(lines), req())
        assert pipeline.LANGUAGE_NOTE not in r["summary"]["notes"] and big_picture.OTHER_LANGUAGE not in r["big_picture"]["paragraph"]


def test_letters_that_are_not_latin_are_another_language_and_a_language_not_on_the_list_is_not_guessed():
    assert language_guess.looks_not_english(["Привет, как дела? Хочешь прийти на ужин в пятницу вечером?", "Спасибо, но в пятницу у меня уже есть планы."])
    turkish = ["Merhaba Ayşe, bugün kahve içmek için vaktin var mı? Dün akşam olanlar hakkında seninle konuşmak istiyorum.", "Bugün olmaz, kusura bakma, çok işim var ve bu akşam eve çok geç döneceğim.",
               "Sorun değil, istersen yarın görüşebiliriz. İşten sonra sana gelebilirim.", "Yarın zor olacak, annemi ziyaret etmem gerekiyor. Cuma günü sana haber veririm, olur mu?"]
    assert not language_guess.looks_not_english(turkish)                                                       # not sure which language: no verdict, which reads as English


def test_with_an_ai_engine_the_language_note_is_not_needed_and_the_other_language_is_read_as_it_is():
    model = PretendModel(); r = pipeline.run(two_people(CHATS["spanish"]), req("claude_cli", "screening"), model)
    assert pipeline.LANGUAGE_NOTE not in r["summary"]["notes"] and big_picture.OTHER_LANGUAGE not in r["big_picture"]["paragraph"]
    assert r["summary"]["ai_read"]["read"] == len(CHATS["spanish"])                                            # every message was given to the AI
    reading = "\n".join(model.users["reading"]); assert "Preparo la comida" in reading and "gracias por todo" in reading                        # in the language it was written
    for kind in ("reading", "hints", "patterns"): assert "English" not in model.systems[kind]               # no pass tells the AI the chat is English


def test_the_empty_big_picture_gives_the_reason_that_is_true():
    base = big_picture.build([], ["Ana", "Luis"], 12, more_above=False)["paragraph"]
    assert base.endswith("short chats give little to read.")
    other = big_picture.build([], ["Ana", "Luis"], 12, more_above=False, other_language=True)["paragraph"]
    assert other.endswith(big_picture.OTHER_LANGUAGE) and "short chats" not in other and other.startswith("Not detected: we looked at 12 messages")
    lone = big_picture.build([], ["Ana"], 12, more_above=True, one_speaker="Only one person wrote here.")
    assert lone["headline"] == "Patterns between people could not be checked" and "Only one person wrote here." in lone["paragraph"] and lone["paragraph"].endswith("Move the meter up to see weaker signs.")


def test_every_new_sentence_is_short_and_plain():
    runs = [pipeline.run(msgs_of(COACH), req(sensitivity="very_sensitive")), pipeline.run(msgs_of(TWO), req(volume={"mode": "last", "n": 1})), pipeline.run(msgs_of(TWO), req(volume={"mode": "last", "n": 3})),
            pipeline.run(two_people(CHATS["spanish"]), req())]
    for r in runs: plain_check(strings({"notes": r["summary"]["notes"], "big": r["big_picture"], "flags": [f["check"] for f in r["candidates"]["flags"]]}))
    plain_check(strings([{k: list(v) for k, v in pipeline.LONE.items()}, pipeline.LANGUAGE_NOTE, big_picture.OTHER_LANGUAGE]))
