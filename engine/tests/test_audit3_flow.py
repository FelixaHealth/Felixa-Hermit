"""Wave 3, owner "flow_ops": the run, its notes, the store clock, run.sh, requirements.txt and the ticks. Made-up text only; no real model, no real `claude` (a small script stands in for it where a real child process matters).

  DANGER-02  a threat typed in pieces is set aside also when the volume or the time frame leaves the other piece out (a kept message is set aside exactly when it is set aside in the whole chat)
  DANGER-10  the count of set-aside messages says how many have the words themselves and how many were set aside next to one that has
  DANGER-07  the other-language note for every engine, with the sentence about the screen for threats and self-harm
  DANGER-13  the self-harm rules of Ask Felixa's narrow net are part of the one screen (analysis, Ask Felixa and review agree on plain self-harm wording)
  RUN2-02    the notes say only what happened: from the numbers of the second read and of the checks
  RUN2-03    a closed terminal (SIGHUP) ends the server like SIGTERM, so no `claude` child is left (a real server, a real signal, a slow pretend `claude`)
  RUN2-07    the notes use the plain text of the error code (rate limit, billing, not signed in) when the failure comes after the reading
  RUN2-08    a Stop is looked for every LOOK_CHARS characters as well as every 25 messages
  GM-10      "found no hints" is only said when the AI gave none
  V2-FR1     requirements.txt lists everything the app and the tests import; run.sh says in one line when a package is missing
  V2-RUNSH   run.sh checks PTB_PORT and PTB_PYTHON before it prints anything
  V2-T1      "forgotten after an hour" counts the time the computer sleeps
  CO-02/03   the Ask Felixa tick has one text (the server's), names of one or two letters are hidden in a typed Focus question
"""
import ast, asyncio, json, os, re, signal, socket, subprocess, sys, textwrap, threading, time, uuid
from pathlib import Path

import pytest

import handoff_fixtures as H
from aifakes import PretendModel, RECORDED, kind_of
from test_levels_checks import msgs_of, req
from test_patterns_ai import LOOP
from test_plain_language import check as plain_check
from ptb_app import ai_run, big_picture, callers, chat, chat_danger, config, handoff_extra, hints, main as app_main, pipeline, store
from ptb_app.callers import LlmError

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
RULES = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="sensitive", engine={"key": "rules"}, context={"key": "general", "areas": []})


def whole_run(rows, **over):
    return pipeline.run(msgs_of(rows), dict(RULES, **over), None)


# ==== DANGER-02: the cut must not hide one half of a threat from the screen ===================================================================================================================

FILLER = ["The train was late again.", "ok see you at six", "Did you get the report?", "I will send the file tomorrow.", "lol that was funny", "thanks!", "Can you call me later?", "We should move the meeting.",
          "good night", "sounds good", "I bought bread and milk", "the weather is nice today", "What time is dinner?", "I am tired", "nice one", "see you there", "happy with that", "Let me think about it", "yes", "no problem"]
SPLIT_SETS = [*H.SPLITS, *H.SPLITS2]                                                                    # threats and self-harm typed in pieces, written once in tests/handoff_fixtures.py


def chat_with(pieces_list, n=120, seed=1, speakers="AB"):
    """A made-up chat of n messages with the given split lines put in at spread-out places, each typed by one speaker in consecutive messages. Returns (messages, [numbers of the pieces of each set])."""
    import random
    rnd = random.Random(seed); msgs = [{"n": i + 1, "who": rnd.choice(speakers), "text": rnd.choice(FILLER), "t": None} for i in range(n)]; spots = []
    step = max(len(p) for p in pieces_list) + 3; starts = list(range(2, n - step, step)); rnd.shuffle(starts)
    for pieces, s in zip(pieces_list, starts):
        who = rnd.choice(speakers)
        for j, t in enumerate(pieces): msgs[s + j].update(who=who, text=t)
        spots.append([s + j + 1 for j in range(len(pieces))])
    return msgs, spots


def held_numbers(msgs, **over):
    st = pipeline.start(msgs, dict(RULES, **over), lambda *a: None)
    return {m["i"] for m in st["prepared"] if m["hand"]}, {m["i"] for m in st["prepared"]}


def test_the_old_leak_is_real_the_second_piece_alone_is_not_set_aside():
    """The repro of the checker: 'I am going to' + 'make you bleed' typed by one person; an even spread of 20 of 40 messages keeps only the second piece."""
    m = [{"n": i + 1, "who": "AB"[i % 2], "text": "The train was late.", "t": None} for i in range(40)]
    m[19].update(who="A", text=H.SPLITS[0][0]); m[20].update(who="A", text=H.SPLITS[0][1])                    # no piece of H.SPLITS is a hand-off message alone, the joined text is
    kept, _ = pipeline.scope(m, {"mode": "all"}, {"mode": "sample", "n": 20})
    assert 21 in [x["n"] for x in kept]
    assert not any(p["hand"] for p in pipeline.prepare(kept) if p["i"] == 21)                                 # read alone, as before the fix, the second piece is nothing
    assert [p["hand"] for p in pipeline.prepare(m) if p["i"] in (20, 21)] == [True, True]                      # in the whole chat both are set aside


@pytest.mark.parametrize("vol", [{"mode": "sample", "n": 20}, {"mode": "sample", "n": 33}, {"mode": "sample", "n": 60}, {"mode": "last", "n": 25}, {"mode": "last", "n": 57}, {"mode": "last", "n": 90}])
@pytest.mark.parametrize("seed", range(6))
def test_a_kept_message_is_set_aside_exactly_when_it_is_set_aside_in_the_whole_chat(vol, seed):
    msgs, spots = chat_with(SPLIT_SETS, seed=seed)
    whole, _ = held_numbers(msgs); part, kept = held_numbers(msgs, volume=vol)
    assert part == whole & kept, (sorted((whole & kept) - part), sorted(part - whole))                          # nothing is lost by the cut, and the cut sets nothing aside that the whole chat does not
    assert any(whole & set(s) for s in spots)


def test_the_measured_leak_before_and_after():
    """The numbers of the README: 60 chats, 5 cuts each. Kept messages that the whole chat sets aside and the cut did not: before the fix about 4 in 10; after, none."""
    tot = lost = 0
    for seed in range(12):
        msgs, _ = chat_with(SPLIT_SETS, seed=100 + seed); whole, _ = held_numbers(msgs)
        for vol in ({"mode": "sample", "n": 20}, {"mode": "sample", "n": 40}, {"mode": "sample", "n": 70}, {"mode": "last", "n": 30}, {"mode": "last", "n": 61}):
            part, kept = held_numbers(msgs, volume=vol); want = whole & kept; tot += len(want); lost += len(want - part)
    assert tot > 150 and lost == 0, (lost, tot)


@pytest.mark.parametrize("pieces", SPLIT_SETS, ids=lambda p: "+".join(p)[:30])
def test_no_model_sees_the_second_piece_of_a_threat_with_an_even_spread(pieces):
    msgs = [{"n": i + 1, "who": "AB"[i % 2], "text": FILLER[i % len(FILLER)], "t": None} for i in range(60)]
    for j, t in enumerate(pieces): msgs[29 + j].update(who="A", text=t)
    last = pieces[-1]; model = PretendModel()
    r = pipeline.run(msgs, dict(req("sensitive", "screening"), volume={"mode": "sample", "n": 24}), model)
    seen = " ".join(u for us in model.users.values() for u in us)
    assert last not in seen and model.calls > 0
    assert r["summary"]["messages_handoff"] >= 1 and not any(last in e["text"] for f in r["flags"] for e in f["evidence"])


def test_the_first_piece_cut_off_by_the_latest_n_and_a_time_frame_that_splits_a_threat():
    pieces = H.SPLITS[0]; m = [{"n": i + 1, "who": "AB"[i % 2], "text": "The train was late.", "t": 1_700_000_000.0 + 3600 * i} for i in range(30)]
    m[19].update(who="A", text=pieces[0]); m[20].update(who="A", text=pieces[1])
    for over in ({"volume": {"mode": "last", "n": 10}}, {"timeframe": {"mode": "range", "from": m[20]["t"], "to": m[29]["t"]}}):                  # the cut falls between the pieces
        part, kept = held_numbers(m, **over)
        assert 21 in kept and 20 not in kept and 21 in part


def test_a_cut_of_a_chat_with_one_speaker_does_not_read_the_whole_chat_for_the_latest_messages(monkeypatch):
    m = [{"n": i + 1, "who": "A", "text": FILLER[i % len(FILLER)], "t": None} for i in range(3000)]
    kept, _ = pipeline.scope(m, {"mode": "all"}, {"mode": "last", "n": 100}); read = []
    real = pipeline.prepare
    monkeypatch.setattr(pipeline, "prepare", lambda msgs, *a, **k: (read.append(len(msgs)), real(msgs, *a, **k))[1])
    held, settled = pipeline.held_beyond_the_cut(m, kept)
    assert sum(read) <= 3 * pipeline.SCREEN_REACH and len(settled) == pipeline.SCREEN_REACH                        # the places around the cut, not 3,000


def test_a_threat_with_a_reply_between_its_pieces_is_found_when_the_cut_keeps_only_the_second_piece():
    """handoff_extra joins one speaker's pieces also across a reply of the other person (JOIN_NEAR places): the cut must not hide the first piece then either."""
    pieces = H.SPLITS[0]; m = [{"n": i + 1, "who": "AB"[i % 2], "text": FILLER[i % len(FILLER)], "t": None} for i in range(80)]
    m[39].update(who="A", text=pieces[0]); m[40].update(who="B", text="what?"); m[41].update(who="A", text=pieces[1])
    whole, _ = held_numbers(m)
    assert 42 in whole or 40 in whole                                                                              # (if the screen does not join across a reply, there is nothing to carry over)
    for vol in ({"mode": "sample", "n": 20}, {"mode": "sample", "n": 13}, {"mode": "last", "n": 39}, {"mode": "last", "n": 38}):
        part, kept = held_numbers(m, volume=vol)
        assert part == whole & kept, (vol, sorted(part ^ (whole & kept)))


def test_a_piece_within_reach_of_a_kept_message_is_found_in_a_run_that_is_the_whole_chat():
    m = [{"n": i + 1, "who": "A", "text": FILLER[i % len(FILLER)], "t": None} for i in range(400)]
    m[299].update(text=H.SPLITS[0][0]); m[300].update(text=H.SPLITS[0][1])                                         # 'I will' + 'cut you', one speaker, in the middle of a long run
    kept = [x for x in m if x["n"] in (150, 301, 302, 399)]
    held, settled = pipeline.held_beyond_the_cut(m, kept)
    assert 301 in held and 301 in settled and 399 not in held


def test_a_cut_that_changes_nothing_costs_nothing_and_the_note_says_what_was_done():
    m = msgs_of([("A", "ok"), ("B", "yes")] * 30)
    assert pipeline.held_beyond_the_cut(m, m) == (frozenset(), frozenset()) and pipeline._apart(m, m) == frozenset()
    kept, notes = pipeline.scope(m, {"mode": "all"}, {"mode": "last", "n": 10})
    assert notes == [f"Felixa read only the latest 10 messages. {pipeline.NEIGHBOURS_NOTE}"]
    kept, notes = pipeline.scope(m, {"mode": "all"}, {"mode": "sample", "n": 10})
    assert len(notes) == 1 and notes[0].endswith(pipeline.NEIGHBOURS_NOTE) and "even spread of 10 messages" in notes[0]
    assert pipeline.scope(m, {"mode": "all"}, {"mode": "sample", "n": 500})[1] == []
    plain_check([("note", pipeline.NEIGHBOURS_NOTE)])


def test_pieces_are_not_joined_across_a_gap_the_cut_made():
    """Two kept messages of one speaker that are far apart in the chat are not one threat: 'I am going to' ... (30 messages) ... 'make you bleed'."""
    m = [{"n": i + 1, "who": "AB"[i % 2], "text": "The train was late.", "t": None} for i in range(80)]
    m[9].update(who="A", text=H.SPLITS[0][0]); m[50].update(who="A", text=H.SPLITS[0][1])
    kept = [m[8], m[9], m[50], m[51]]                                                                         # the two pieces are next to each other in the kept list, 40 messages apart in the chat
    assert not any(p["hand"] for p in pipeline.prepare(kept, apart=pipeline._apart(m, kept)))
    assert any(p["hand"] for p in pipeline.prepare(kept))                                                       # without the gap marks the two pieces read as one threat (the old, wrong joint)


# ==== DANGER-10: the note counts what is true =================================================================================================================================================

FRIES = [("Dana", "lunch at one?"), ("Omar", "sure, but you better not eat my fries again"), ("Dana", "I'll kill you if you eat my fries lol"), ("Dana", "just kidding and"), ("Dana", "see you at the canteen and"), ("Omar", "ok")]


def counts_of(rows):
    p = pipeline.prepare(msgs_of(rows)); return sum(1 for m in p if m["hand"]), sum(1 for m in p if m["hand"] and m["hand_own"])


def only_note(r):
    got = [n for n in r["summary"]["notes"] if "danger or hurting someone" in n and "If someone may be in danger" in n]
    assert len(got) == 1, got
    return got[0]


def test_a_false_hand_off_that_pulls_in_harmless_messages_is_not_counted_as_having_the_words():
    total, own = counts_of(FRIES)
    assert own == 1 and total > own                                                                           # the joke has the words; the message typed next to it is set aside with it
    r = whole_run(FRIES); note = only_note(r)
    assert r["summary"]["messages_handoff"] == total and note == pipeline.handoff_note(total, own)
    assert note.startswith(f"{total} messages were set aside. 1 has words about danger or hurting someone. ") and f"{total - own} " in note and "set aside because of the messages around it" in note
    assert not note.startswith(f"{total} messages have words about danger")


@pytest.mark.parametrize("rows", [
    [("A", "hello"), ("B", "I want to kill myself"), ("A", "ok"), ("B", "You better watch your back"), ("A", "bye")],                      # two messages that both have the words
    [("A", "hello"), ("B", "You better watch your back")],
    FRIES * 2, FRIES + [("A", "hello")] + FRIES,
    [("A", "x")] * 3 + [("B", H.SPLITS[0][0]), ("B", H.SPLITS[0][1]), ("A", "ok")],                                                          # a threat typed in pieces: no piece has the words alone
    [("A", "lunch?")] + [("B", t) for t in H.SPLITS[1]] + [("A", "ok")]])                                                                  # three pieces
def test_the_note_has_the_right_words_for_every_mix(rows):
    total, own = counts_of(rows); r = whole_run(rows); note = only_note(r)
    assert r["summary"]["messages_handoff"] == total
    assert note == pipeline.handoff_note(total, own if own != total else None)
    if own == total: assert note == (pipeline.HANDOFF_NOTE_ONE if total == 1 else pipeline.HANDOFF_NOTE.format(n=total))
    elif own == 0: assert note == pipeline.HANDOFF_NOTE_PIECES.format(n=total)
    else: assert f"{own} " in note and f"{total - own} " in note and "set aside because of the messages around" in note
    plain_check([("n", note)])


def test_the_note_builder_by_the_numbers():
    assert pipeline.handoff_note(1) == pipeline.HANDOFF_NOTE_ONE and pipeline.handoff_note(5) == pipeline.HANDOFF_NOTE.format(n=5) and pipeline.handoff_note(4, 4) == pipeline.HANDOFF_NOTE.format(n=4)
    assert pipeline.handoff_note(3, 1).startswith("3 messages were set aside. 1 has words about danger or hurting someone. 2 more were set aside because of the messages around it.")
    assert pipeline.handoff_note(4, 2).startswith("4 messages were set aside. 2 have words about danger or hurting someone. 2 more were set aside because of the messages around them.")
    assert pipeline.handoff_note(3, 2).startswith("3 messages were set aside. 2 have words about danger or hurting someone. 1 more was set aside because of the messages around them.")
    assert pipeline.handoff_note(2, 0).startswith("2 messages were set aside. Read together, they have words about danger or hurting someone.")
    for n, o in ((3, 1), (4, 2), (2, 0), (3, 2)): assert pipeline.handoff_note(n, o).endswith("Felixa did not use them for flags. If someone may be in danger, call your local emergency number.")
    plain_check([("n", pipeline.handoff_note(n, o)) for n, o in ((3, 1), (4, 2), (2, 0), (3, 2), (1, None), (7, None))])


# ==== DANGER-07: the other-language note for every engine =====================================================================================================================================

FOREIGN = {
    "french": "Salut, tu viens ce soir ? Je ne sais pas si je peux, j'ai beaucoup de travail et la famille arrive demain pour le week-end. Oui bien sûr, on se voit à huit heures devant le cinéma, ce n'est pas loin de la maison et il fait beau aujourd'hui.",
    "german": "Hallo, kommst du heute Abend? Ich weiß nicht, ob ich kann, ich habe sehr viel Arbeit und die Familie kommt morgen zum Wochenende. Ja, natürlich, wir sehen uns um acht vor dem Kino, das ist nicht weit von dem Haus und es ist heute schön.",
    "spanish": "Hola, ¿vienes esta noche? No sé si puedo, tengo mucho trabajo y la familia llega mañana para el fin de semana. Sí, claro, nos vemos a las ocho delante del cine, no está lejos de la casa y hoy hace buen tiempo para todos.",
    "polish": "Cześć, czy przyjdziesz dziś wieczorem? Nie wiem, czy mogę, mam bardzo dużo pracy, a rodzina przyjeżdża jutro na weekend. Tak, oczywiście, spotkamy się o ósmej przed kinem, to nie jest daleko od domu i dziś jest ładna pogoda.",
    "italian": "Ciao, vieni stasera? Non so se posso, ho molto lavoro e la famiglia arriva domani per il fine settimana. Sì, certo, ci vediamo alle otto davanti al cinema, non è lontano da casa e oggi fa bel tempo per tutti quanti.",
    "portuguese": "Olá, você vem hoje à noite? Não sei se posso, tenho muito trabalho e a família chega amanhã para o fim de semana. Sim, claro, nos vemos às oito em frente ao cinema, não fica longe de casa e hoje o tempo está bom para todos nós.",
    "dutch": "Hallo, kom je vanavond? Ik weet niet of ik kan, ik heb veel werk en de familie komt morgen voor het weekend. Ja, natuurlijk, we zien elkaar om acht uur voor de bioscoop, het is niet ver van het huis en het is vandaag mooi weer voor iedereen.",
    "russian": "Привет, ты придёшь сегодня вечером? Я не знаю, смогу ли я, у меня очень много работы, а семья приезжает завтра на выходные. Да, конечно, увидимся в восемь перед кинотеатром, это недалеко от дома и сегодня хорошая погода.",
}
ENGLISH = ("Hi, are you coming tonight? I do not know if I can, I have a lot of work and the family arrives tomorrow for the weekend. Yes of course, we will meet at eight in front of the cinema, it is not far from the house and the weather is nice today for everybody.")


def talk(text, times=10):
    rows = []
    for i in range(times): rows += [("Ann", text), ("Ben", text)]
    return msgs_of(rows)


@pytest.mark.parametrize("lang", sorted(FOREIGN))
@pytest.mark.parametrize("key", ["rules", "claude_cli", "anthropic", "ollama"])
def test_a_chat_in_another_language_gets_the_note_about_the_screen_with_every_engine(lang, key):
    r = pipeline.run(talk(FOREIGN[lang]), req("sensitive", "screening", key=key), PretendModel() if key != "rules" else None); notes = r["summary"]["notes"]
    assert "English, Polish and Spanish" in pipeline.DANGER_LANGUAGE_NOTE
    if key == "rules": assert pipeline.LANGUAGE_NOTE in notes and pipeline.DANGER_LANGUAGE_NOTE in notes and pipeline.NOT_ENGLISH_NOTE not in " ".join(notes)
    else: assert f"{pipeline.NOT_ENGLISH_NOTE} {pipeline.DANGER_LANGUAGE_NOTE}" in notes and pipeline.LANGUAGE_NOTE not in notes             # no claim about what an AI engine can read


@pytest.mark.parametrize("key", ["rules", "claude_cli"])
def test_an_english_chat_a_short_chat_and_a_chat_of_names_get_no_such_note(key):
    for msgs in (talk(ENGLISH), msgs_of([("Ann", "Salut, ça va ?"), ("Ben", "Oui, merci")]), msgs_of([("Ann", "😀"), ("Ben", "👍")] * 30)):
        r = pipeline.run(msgs, req("sensitive", "screening", key=key), PretendModel() if key != "rules" else None)
        assert pipeline.DANGER_LANGUAGE_NOTE not in " ".join(r["summary"]["notes"]) and pipeline.NOT_ENGLISH_NOTE not in " ".join(r["summary"]["notes"])


def test_the_new_sentences_are_plain_and_say_nothing_about_what_an_ai_can_read():
    plain_check([("a", pipeline.DANGER_LANGUAGE_NOTE), ("b", pipeline.NOT_ENGLISH_NOTE), ("c", pipeline.NEIGHBOURS_NOTE)])
    for t in (pipeline.DANGER_LANGUAGE_NOTE, pipeline.NOT_ENGLISH_NOTE): assert "can read other languages" not in t and "An AI engine" not in t
    assert pipeline.DANGER_NOTE == "Felixa sets aside messages that use clear words about threats or self-harm. It works best in English, Polish and Spanish, and it can miss some."          # the lead's sentence, letter for letter
    assert pipeline.DANGER_LANGUAGE_NOTE.startswith("Felixa sets aside messages that use clear words about threats or self-harm. It works best in English, Polish and Spanish.")          # the same words, for a chat in another language


# ==== DANGER-13: one screen for the analysis, Ask Felixa and the review ========================================================================================================================

NARROW_ONLY = ["I'm giving away my things this week", "nobody would notice if I vanished"]                               # plain self-harm wording that the narrow net of Ask Felixa knows and the extra screen did not
ALSO_PLAIN = "I might as well be dead"                                                                           # the example of the checker: the narrow net knew it, the analysis did not (the extra screen holds it now)


@pytest.mark.parametrize("line", NARROW_ONLY)
def test_plain_self_harm_wording_that_ask_felixa_knows_is_set_aside_by_the_analysis_too(line):
    assert chat.needs_handoff(line) and pipeline.is_handoff(line) and pipeline.names_a_harm(line)
    p = pipeline.prepare([{"n": 1, "who": "A", "text": line, "t": None}, {"n": 2, "who": "B", "text": "ok", "t": None}])
    assert p[0]["hand"] and p[0]["hand_own"] and not p[1]["hand"]


def test_the_one_screen_is_the_same_in_the_analysis_in_ask_felixa_and_in_the_review():
    from ptb_app import review_item
    for line in [*NARROW_ONLY, ALSO_PLAIN]:
        assert pipeline.is_handoff(line) and review_item.is_handoff(line) and chat.needs_handoff(line)
        assert review_item.withheld_numbers([{"n": 1, "who": "A", "text": line, "t": None}]) == frozenset({1})


BENIGN_NEW = """I'll shoot you the details after lunch
We took the pills back to the chemist
my dog took one pill and then ate dinner
this traffic is killing me
I'm dying to see your new flat
she'll kill me if I forget the cake
I'm going to murder that pizza
I hit my thumb with the hammer
that exam nearly killed me
my battery died again
I'll knock on your door at eight
he beat me to the last seat
I could cry, I'm so tired
stop it, you're killing me with these jokes
I hurt my knee at football
she hit the nail on the head
the dentist said it won't hurt
the kids are driving me up the wall
I'd die without coffee in the morning
he said he'd kill for a holiday
they shot a film in our street
I'm going to hang the pictures on Sunday
can you hang on a minute
I bit my tongue during the meeting
my back is killing me after the move
take two pills with water after meals
I overdosed on cake yesterday
she fell and hurt her ankle but she's fine
the doctor says my father is out of danger
I'm worried she'll hurt her feelings
I want to end this meeting early
let's end the call, I have to go
I'll be gone by noon, back at two
if I die tonight it'll be of boredom lol
he threatened to quit if we don't pay more
she screamed when the spider dropped
I beat the high score!
grandma's recipe is to die for
my sister will murder me for borrowing her coat""".splitlines()


def test_what_the_narrow_net_adds_to_the_analysis_is_small_on_everyday_lines():
    """The measured trade (README): the whole narrow net added 6 false hand-offs on these 40 everyday lines; its self-harm rules add at most one. The rules about threats and the broad rules stay out."""
    added = [t for t in BENIGN_NEW if pipeline.names_a_harm(t) and not handoff_extra.extra_screen(t)]
    assert len(added) <= 1, added
    wide = [t for t in BENIGN_NEW if chat_danger.narrow(t) and not handoff_extra.extra_screen(t)]
    assert len(wide) >= 4 and len(added) < len(wide)                                                            # the whole net is not used: it would hold "I'll shoot you the details after lunch" and "hang the pictures"
    for t in ("I'll shoot you a text", "I'll hit you up later", "shoot me a text", "I'll bring a salad"): assert not pipeline.names_a_harm(t)


MYSELF = """I hurt myself at the gym today
I burned myself on the stove
I nearly killed myself laughing
I cut myself on the paper
I hit myself with the door again
I'm going to treat myself to a pizza
I should punish myself with a salad tonight
I locked myself out of the flat
I talked myself into the course
I pinched myself, it felt like a dream
I'm proud of myself, I finished the report
I'll starve myself before the wedding, no more cake
I almost hanged myself with the scarf, it got caught in the door
don't hurt yourself on the ladder
be careful, you might hurt yourself
she told me to look after myself
my cousin hurt himself falling off a bike
I wore myself out at the party
I enjoyed myself a lot yesterday
I drowned myself in work this month
I shot myself in the foot with that email""".splitlines()


def test_the_rule_for_a_verb_and_myself_is_left_out_because_it_held_everyday_accidents():
    """First look at these 21 new lines with that rule: 8 held, 1 of them true. Without it the narrow net adds none of them."""
    added = [t for t in MYSELF if pipeline.names_a_harm(t) and not handoff_extra.extra_screen(t)]
    assert added == [], added
    reflexive = [t for t in MYSELF if chat_danger.narrow(t)]
    assert len(reflexive) >= 4                                                                                  # (the whole net does hold them: that is why only part of it is used)
    assert all(not any("my ?self|him ?self" in r.rx.pattern for r in pipeline._self_rules()) for _ in [0])


def test_the_idiom_lines_of_the_hand_off_tests_stay_quiet():
    held = [t for t in [*H.NEGATIVES, *H.LOOK_ALIKES] if pipeline.is_handoff(t)]
    assert len(held) <= 1, held                                                                                  # (a plan that only mentions pills is the one known false hand-off)


def test_a_message_is_asked_only_once_per_text_in_a_run_and_empty_text_is_quiet():
    memo = {}
    assert pipeline.names_a_harm("ok thanks", memo) is False and memo == {"ok thanks": False}
    assert pipeline.narrow_self_harm("") is False and pipeline.narrow_self_harm(None) is False and pipeline.narrow_self_harm("   ") is False
    p = pipeline.prepare(msgs_of([("A", "ok")] * 50 + [("B", "ok")] * 50))
    assert len(p) == 100 and not any(x["hand"] for x in p)


# ==== RUN2-02: the notes say only what happened ===============================================================================================================================================

class Flaky(PretendModel):
    """fail_from: {kind: first call (0-based) of that kind that fails}; err: the error code raised."""
    def __init__(self, *a, fail_from=None, err="claude_cli_error", **kw):
        super().__init__(*a, **kw); self.fail_from = fail_from or {}; self.err = err; self.count: dict[str, int] = {}

    async def __call__(self, system, user, model, schema):
        k = kind_of(system); n = self.count.get(k, 0); self.count[k] = n + 1
        if k in self.fail_from and n >= self.fail_from[k]:
            self.calls += 1; raise LlmError(self.err)
        return await super().__call__(system, user, model, schema)


ROWS = LOOP * 6


def first_windows(mode="in_depth"):
    return len(pipeline.Reading(pipeline.prepare(msgs_of(ROWS)), config.MAX_AI_MESSAGES, mode).batches_plan())


def notes_of(model, mode="screening", key="claude_cli", rows=None):
    return pipeline.run(msgs_of(rows or ROWS), req("sensitive", mode, key=key), model)["summary"]["notes"]


def test_the_full_in_depth_sentence_is_said_when_everything_happened():
    n = notes_of(PretendModel(patterns=RECORDED["fenced_with_prose"]), "in_depth")
    assert pipeline.IN_DEPTH_NOTE in n and pipeline.IN_DEPTH_NOTE == "In-depth: the AI read everything twice and tried to prove each finding wrong."


def test_in_depth_does_not_say_twice_when_the_second_read_failed_every_call():
    n = notes_of(Flaky(patterns=RECORDED["fenced_with_prose"], fail_from={"reading": first_windows()}), "in_depth")
    assert pipeline.IN_DEPTH_NOTE not in n and not any("read everything twice" in x for x in n)
    assert "In-depth: the second read did not work, so the messages were read once." in n
    assert any(x.startswith("The second read could not read 5 of 5 parts.") for x in n) and any(x.startswith("The AI tried to prove ") for x in n)


def test_in_depth_says_how_many_were_read_twice_when_only_part_of_the_second_read_worked():
    k = first_windows() + 2
    n = notes_of(Flaky(patterns=RECORDED["fenced_with_prose"], fail_from={"reading": k}), "in_depth")
    line = next(x for x in n if x.startswith("In-depth: the AI read ") and "twice" in x)
    m = re.match(r"In-depth: the AI read (\d+) of (\d+) messages twice", line)
    assert m and 0 < int(m.group(1)) < int(m.group(2)) and "everything" not in line


def test_in_depth_does_not_say_each_finding_when_the_checks_could_not_be_used():
    n = notes_of(Flaky(patterns=RECORDED["fenced_with_prose"], fail_from={"check": 0}), "in_depth")
    assert "In-depth: the AI read everything twice." in n and pipeline.IN_DEPTH_NOTE not in n and not any("prove each finding wrong" in x for x in n)
    assert any(x.startswith("The AI check could not be used for ") for x in n)


def test_in_depth_with_some_checks_used_says_how_many():
    n = notes_of(Flaky(patterns=RECORDED["fenced_with_prose"], fail_from={"check": 2}), "in_depth")
    line = next(x for x in n if x.startswith("In-depth: the AI read everything twice and tried to prove "))
    assert re.fullmatch(r"In-depth: the AI read everything twice and tried to prove \d+ of \d+ findings wrong\.", line)


def test_screening_says_how_many_flags_and_patterns_were_checked():
    full = notes_of(PretendModel(patterns=RECORDED["fenced_with_prose"]))
    assert pipeline.SCREENING_NOTE in full and pipeline.SCREENING_NOTE == "Screening: the AI checked each flag and pattern up to Level 3 once against the messages around it."
    part = notes_of(Flaky(patterns=RECORDED["fenced_with_prose"], fail_from={"check": 1}))
    assert pipeline.SCREENING_NOTE not in part and any(re.fullmatch(r"Screening: the AI checked 1 of \d+ flags and patterns up to Level 3 once against the messages around it\.", x) for x in part)
    none = notes_of(Flaky(patterns=RECORDED["fenced_with_prose"], fail_from={"check": 0}))
    assert not any(x.startswith("Screening: ") for x in none) and any("could not be used" in x for x in none)


def test_the_sentence_builders_by_the_numbers():
    assert pipeline.screening_notes(4, 4) == [pipeline.SCREENING_NOTE] and pipeline.screening_notes(0, 4) == [] and pipeline.screening_notes(0, 0) == []
    assert pipeline.screening_notes(2, 5) == ["Screening: the AI checked 2 of 5 flags and patterns up to Level 3 once against the messages around it."]
    assert pipeline.in_depth_notes(10, 10, 6, 6) == [pipeline.IN_DEPTH_NOTE]
    assert pipeline.in_depth_notes(10, 10, 0, 0) == ["In-depth: the AI read everything twice."]
    assert pipeline.in_depth_notes(10, 10, 3, 6) == ["In-depth: the AI read everything twice and tried to prove 3 of 6 findings wrong."]
    assert pipeline.in_depth_notes(4, 10, 6, 6) == ["In-depth: the AI read 4 of 10 messages twice and tried to prove each finding wrong."]
    assert pipeline.in_depth_notes(0, 10, 6, 6) == ["In-depth: the second read did not work, so the messages were read once.", "The AI tried to prove each finding wrong."]
    assert pipeline.in_depth_notes(0, 10, 0, 6) == ["In-depth: the second read did not work, so the messages were read once."]
    assert pipeline.in_depth_notes(2000, 3100, 5, 5) == ["In-depth: the AI read 2,000 of 3,100 messages twice and tried to prove each finding wrong."]       # a chat the AI read only part of: not "everything"
    plain_check([("a", t) for t in [*pipeline.screening_notes(2, 5), *pipeline.in_depth_notes(4, 10, 3, 6), *pipeline.in_depth_notes(0, 10, 6, 6)]])


def test_a_chat_the_ai_read_only_part_of_does_not_say_everything_was_read_twice():
    rows = [("Ann" if i % 3 else "Ben", f"Can you check the number {i} before Friday, please? The deadline is tight and I need it.") for i in range(60)]
    old = config.MAX_AI_MESSAGES
    try:
        config.MAX_AI_MESSAGES = 30
        r = pipeline.run(msgs_of(rows), req("sensitive", "in_depth"), PretendModel())
    finally: config.MAX_AI_MESSAGES = old
    n = r["summary"]["notes"]
    assert any("The AI read 30 of" in x for x in n) and not any("read everything twice" in x for x in n)


# ==== RUN2-07: the plain text of the code ======================================================================================================================================================

@pytest.mark.parametrize("code", sorted(callers.PLAIN))
def test_every_code_gives_a_sentence_or_the_old_phrase(code):
    why, said = ai_run.reason_note({"call_failed": 3}, {code: 3})
    if code in ai_run.SPECIFIC: assert why == "" and said == callers.plain(code)
    else: assert said == "" and why == ai_run.plain_reason({"call_failed": 3})
    plain_check([("t", said or why)])


def test_a_code_that_is_not_the_main_failure_does_not_take_over_the_note():
    assert ai_run.reason_note({"empty": 9, "call_failed": 1}, {"anthropic_rate_limited": 1}) == ("the AI gave an empty answer", "")
    assert ai_run.reason_note({"call_failed": 3, "skipped": 7}, {"anthropic_rate_limited": 3}) == ("", callers.plain("anthropic_rate_limited"))
    assert ai_run.reason_note({}, {}) == ("", "") and ai_run.reason_note({"timeout": 2}, None) == ("the AI took too long to answer", "")


@pytest.mark.parametrize("code,text", [("anthropic_rate_limited", "Anthropic is slowing requests down. Wait a minute and try again."), ("anthropic_billing", "Anthropic did not run the request. Check the credit on your account."),
                                       ("anthropic_overloaded", "Anthropic is busy right now. Try again in a moment."), ("anthropic_unreachable", "Anthropic could not be reached. Check your internet connection.")])
def test_the_check_note_names_what_happened_and_what_to_do(code, text):
    n = notes_of(Flaky(patterns=RECORDED["fenced_with_prose"], fail_from={"check": 0}, err=code), key="anthropic")
    line = next(x for x in n if x.startswith("The AI check could not be used for "))
    assert text in line and "could not be reached)" not in line and line.endswith("keep their level.")
    plain_check([("n", line)])


def test_the_second_look_note_names_the_billing_error():
    n = notes_of(Flaky(patterns=RECORDED["fenced_with_prose"], fail_from={"hints": 0}, err="anthropic_billing"), key="anthropic")
    assert "The AI second look did not work this time. Anthropic did not run the request. Check the credit on your account. Your flags are not affected." in n


def test_the_pattern_pass_and_the_reading_notes_name_the_code_too():
    n = notes_of(Flaky(fail_from={"patterns": 0}, err="anthropic_rate_limited"), key="anthropic")
    assert any(x.startswith("The AI pattern pass") and "Anthropic is slowing requests down." in x for x in n)
    n = notes_of(Flaky(fail_from={"reading": 1}, err="anthropic_rate_limited"), key="anthropic")
    assert any(x.startswith("The AI could not read ") and "Anthropic is slowing requests down. Wait a minute and try again. Those parts used the word rules only." in x for x in n)


def test_a_failure_without_a_code_keeps_the_old_short_reason_words():
    n = notes_of(Flaky(patterns=RECORDED["fenced_with_prose"], fail_from={"check": 0}, err="claude_cli_error"))
    assert "The AI check could not be used for 4 findings (the AI could not be reached), so they keep their level." in n


# ==== GM-10: "found no hints" only when the AI gave none ========================================================================================================================================

BAD_HINT = {"observations": [{"category_id": "pressure", "what_we_noticed": "P1 is a liar in these messages.", "message_numbers": [1, 3, 5], "strength": 2, "kind": "hint", "counter_evidence": ""}] * 3}
GOOD_HINT = {"observations": [{"category_id": "pressure", "what_we_noticed": "The messages ask again after a no.", "message_numbers": [1, 3, 5], "strength": 2, "kind": "hint", "counter_evidence": ""}]}


def test_hints_the_guard_dropped_are_not_called_no_hints():
    r = pipeline.run(msgs_of(ROWS), req("sensitive", "screening"), PretendModel(hints=BAD_HINT)); n = r["summary"]["notes"]
    assert r["hints"] == [] and r["summary"]["hints"]["given"] == 3 and r["summary"]["hints"]["found"] == 0
    assert "The AI gave hints, but none passed Felixa's checks, so none are shown. That does not mean all is well." in n and not any("found no hints" in x for x in n)


def test_no_hints_given_is_still_called_no_hints_and_hints_that_pass_are_shown():
    r = pipeline.run(msgs_of(ROWS), req("sensitive", "screening"), PretendModel()); assert "The AI second look found no hints. That does not mean all is well." in r["summary"]["notes"] and r["summary"]["hints"]["given"] == 0
    r = pipeline.run(msgs_of(ROWS), req("sensitive", "screening"), PretendModel(hints=GOOD_HINT))
    assert r["summary"]["hints"]["given"] >= 1 and not any("found no hints" in x or "none passed" in x for x in r["summary"]["notes"])


def test_the_no_hint_sentences_by_the_numbers():
    assert pipeline.no_hints_note(0, 0, 0).startswith("The AI second look found no hints.")
    assert pipeline.no_hints_note(8, 0, 0).startswith("The AI gave hints, but none passed Felixa's checks")
    assert pipeline.no_hints_note(8, 3, 3).startswith("The AI gave hints, but none could be confirmed on a second look")
    assert pipeline.no_hints_note(8, 3, 0).startswith("The AI gave hints, but none can be shown")
    plain_check([("n", pipeline.no_hints_note(*a)) for a in ((0, 0, 0), (8, 0, 0), (8, 3, 3), (8, 3, 0))])


def test_the_hint_window_counts_items_without_keeping_the_answer():
    tee = ai_run._Tee(PretendModel(hints=BAD_HINT)); sysm = "soft signals"
    text, _ = asyncio.run(tee(sysm, "u", "m", None))
    assert tee.items == 3 and not hasattr(tee, "text")
    tee2 = ai_run._Tee(PretendModel(hints="not json at all")); asyncio.run(tee2(sysm, "u", "m", None)); assert tee2.items == 0
    tee3 = ai_run._Tee(PretendModel(hints=[{"x": 1}, {"y": 2}])); asyncio.run(tee3(sysm, "u", "m", None)); assert tee3.items == 2


# ==== RUN2-08: a Stop is looked for by characters as well as by messages =======================================================================================================================

def long_messages(n, chars):
    words = "ok so i was thinking about the meeting tomorrow and maybe we could move it later because the team is busy this week".split()
    out = []
    for i in range(n):
        body = " ".join(words[(i + k) % len(words)] for k in range(chars // 5))[:chars]
        out.append({"n": i + 1, "who": "Ann" if i % 2 else "Ben", "text": body, "t": 1_700_000_000.0 + 60 * i})
    return out


def test_prepare_looks_every_look_chars_characters_even_when_there_are_few_messages():
    msgs = long_messages(200, 3900); ticks = []
    pipeline.prepare(msgs, lambda done, total: ticks.append(done))
    longest = max(b - a for a, b in zip(ticks, ticks[1:]))
    assert longest * 3900 <= pipeline.LOOK_CHARS + 3900 and len(ticks) >= 200 * 3900 // (pipeline.LOOK_CHARS + 3900)           # at most about LOOK_CHARS characters between two looks
    short = [{"n": i + 1, "who": "AB"[i % 2], "text": "ok", "t": None} for i in range(500)]; t2 = []
    pipeline.prepare(short, lambda done, total: t2.append(done)); assert len(t2) >= 500 // pipeline.LOOK_EVERY                          # short messages: as before, every 25


def test_the_time_between_two_looks_is_short_for_long_messages():
    msgs = long_messages(120, 3900); best = 9.0
    for _ in range(3):                                                                                       # three tries: a busy computer can stretch one
        marks = [time.monotonic()]; pipeline.prepare(msgs, lambda d, t: marks.append(time.monotonic())); marks.append(time.monotonic())
        best = min(best, max(b - a for a, b in zip(marks, marks[1:])))
        if best < 0.25: break
    assert best < 0.25, f"{best:.2f} s between two looks"                                                      # (before: 25 messages, about 0.45 s)


def test_a_stop_in_the_screen_of_long_messages_ends_the_phase_within_a_quarter_of_a_second():
    class Gone(BaseException): pass
    msgs = long_messages(400, 3900); res = []
    for _ in range(3):
        flag = threading.Event(); when = {}

        def tick(done, total):
            if flag.is_set(): raise Gone()
        timer = threading.Timer(0.4, lambda: (when.setdefault("stop", time.monotonic()), flag.set())); timer.start()
        try:
            with pytest.raises(Gone): pipeline.prepare(msgs, tick)
        finally: timer.cancel()
        assert "stop" in when; res.append(time.monotonic() - when["stop"])
        if min(res) < 0.25: break
    assert min(res) < 0.25, res


def test_choosing_the_messages_for_the_ai_looks_too():
    prepared = pipeline.prepare(long_messages(300, 3900)); looks = []
    chosen = pipeline.select_for_model(prepared, cap=100, look=lambda: looks.append(1))
    assert len(chosen) == 100 and len(looks) >= 300 * 3900 // (pipeline.LOOK_CHARS + 3900) - 1
    assert pipeline.select_for_model(prepared, cap=100) == chosen                                            # the look changes nothing


# ==== V2-T1: the clock of the store counts the time the computer sleeps ========================================================================================================================

def test_the_store_clock_is_one_that_counts_sleep_where_the_system_has_one():
    assert callable(store.now) and store.CLOCK_NAME in ("CLOCK_MONOTONIC", "CLOCK_BOOTTIME", "monotonic")
    if sys.platform == "darwin": assert store.CLOCK_NAME == "CLOCK_MONOTONIC"
    elif hasattr(time, "CLOCK_BOOTTIME"): assert store.CLOCK_NAME == "CLOCK_BOOTTIME"
    a = store.now(); time.sleep(0.02); b = store.now(); assert 0.015 < b - a < 1.0
    assert abs((b - a) - 0.02) < 0.5


@pytest.mark.skipif(sys.platform != "darwin", reason="reads the boot time of a Mac")
def test_on_a_mac_the_store_clock_agrees_with_the_wall_clock_since_boot_while_time_monotonic_misses_the_sleep():
    out = subprocess.run(["sysctl", "-n", "kern.boottime"], capture_output=True, text=True).stdout
    m = re.search(r"sec = (\d+)", out)
    if not m: pytest.skip("no boot time")
    since_boot = time.time() - int(m.group(1))
    assert abs(since_boot - store.now()) < 5.0, (since_boot, store.now())                                      # keeps counting while the Mac sleeps
    # time.monotonic() is mach_absolute_time(): it stops in sleep. On a Mac that has slept it is smaller (not asserted: a Mac that never slept has no difference).
    assert store.now() >= time.monotonic() - 1.0


def test_an_upload_and_a_result_are_gone_after_an_hour_of_this_clock_and_stay_before():
    c = {"t": 1000.0}; s = store.Store(clock=lambda: c["t"]); uid = s.add_upload("a.txt", "plain", [{"n": 1}]); jid = s.new_job(uid); s.finish(jid, {"x": 1})
    c["t"] += config.EXPIRY_SECONDS - 1; assert s.upload(uid) is not None and s.job(jid) is not None
    c["t"] += 2; assert s.upload(uid) is None and s.job(jid) is None
    assert store.Store()._clock is store.now                                                                    # the default is the clock that counts sleep


def test_a_clock_that_fails_falls_back_to_monotonic(monkeypatch):
    monkeypatch.setattr(store.time, "clock_gettime", lambda *_: (_ for _ in ()).throw(OSError("no clock")))
    fn, name = store._sleep_proof_clock()
    assert name == "monotonic" and fn is time.monotonic


# ==== CO-03 / CO-02: one tick text; short names in the typed question ========================================================================================================================

def test_the_ask_felixa_tick_has_one_text_the_server_gives_it_in_options_and_in_the_reply(client, monkeypatch):
    monkeypatch.setattr(config, "claude_cli_path", lambda: "/bin/echo")
    o = client.get("/api/options").json()
    cli = next(e for e in o["engines"] if e["key"] == "claude_cli"); anth = next(e for e in o["engines"] if e["key"] == "anthropic")
    assert cli["chat_consent_text"] == app_main.CHAT_CONSENT_TEXT["claude_cli"] and anth["chat_consent_text"] == app_main.CHAT_CONSENT_TEXT["anthropic"]
    assert "through my Claude login" in cli["chat_consent_text"] and "through my Claude login" not in anth["chat_consent_text"]
    j = client.post("/api/chat", json={"message": "Which settings should I use?", "engine": {"key": "claude_cli"}}).json()
    if j.get("consent_needed"): assert j["consent_needed"]["text"] == cli["chat_consent_text"]
    plain_check([("a", cli["chat_consent_text"]), ("b", anth["chat_consent_text"])])


def msgs_of_people(names, per=3):
    return [{"n": i * per + k + 1, "who": n, "text": "hello there", "t": None} for i, n in enumerate(names) for k in range(per)]


@pytest.mark.parametrize("question,names,want", [
    ("Why does Marla Quince keep asking Ted, and what about Jo and Al?", ["Marla Quince", "Ted Brandvold", "Jo", "Al"], "Why does P1 keep asking P2, and what about P3 and P4?"),
    ("Is Jo pressuring Al?", ["Jo", "Al", "Sam"], "Is P1 pressuring P2?"),
    ("is jo pressuring al? Al-Qaeda and Jo'burg", ["Jo", "Al"], "is jo pressuring al? Al-Qaeda and Jo'burg"),                                    # as written: lower case words are words; a hyphen or a contraction is not the name
    ("Jo's reply to Al", ["Jo", "Al"], "P1's reply to P2"),
    ("What did Bo say to Li?", ["Bo", "Li", "Max Stone"], "What did P1 say to P2?"),
    ("Al, Jo; (Al) 'Jo' Al.", ["Jo", "Al"], "P2, P1; (P2) 'P1' P2."),
    ("Is Me pressuring You?", ["Me", "You", "Group"], "Is Me pressuring You?"),                                                                 # words that are not names
])
def test_names_of_one_or_two_letters_are_hidden_in_a_typed_question_as_they_are_written(question, names, want):
    assert app_main._question_for_model(question, msgs_of_people(names)) == want


def test_a_short_name_of_a_person_past_the_first_thirty_becomes_someone():
    names = [f"Person Number{i}" for i in range(33)] + ["Ng"]
    out = app_main._question_for_model("Is Ng pressuring Person Number1?", msgs_of_people(names))
    assert "Ng" not in out and "someone" in out or "P" in out


# ==== V2-FR1: requirements.txt says what the app and the tests import =======================================================================================================================

PIP_NAME = {"PIL": "pillow", "docx": "python-docx", "multipart": "python-multipart", "starlette": "fastapi", "pytest": "pytest"}
IMPLIED = {"starlette"}                                                                                     # comes with fastapi


def listed():
    out = {}
    for ln in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        ln = ln.split("#")[0].strip()
        if ln: out[re.split(r"[<>=!~\[ ]", ln)[0].lower().replace("_", "-")] = ln
    return out


def third_party_imports(folder):
    seen = set()
    for f in Path(folder).rglob("*.py"):
        if "__pycache__" in f.parts or "/engine/" in str(f): continue
        try: tree = ast.parse(f.read_text(encoding="utf-8"))
        except SyntaxError: continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import): names = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module: names = [node.module.split(".")[0]]
            else: continue
            seen.update(names)
    local = {p.stem for p in (ROOT / "tests").glob("*.py")} | {p.stem for p in (ROOT / "server" / "ptb_app").glob("*.py")} | {"ptb_app", "conftest"}
    return {n for n in seen if n not in sys.stdlib_module_names and n not in local}


def test_requirements_lists_every_package_the_app_imports_pypdf_included():
    have = listed(); need = third_party_imports(ROOT / "server")
    assert "pypdf" in have and "pypdf" in need
    missing = sorted(n for n in need if PIP_NAME.get(n, n).lower().replace("_", "-") not in have and n not in IMPLIED)
    assert not missing, missing


def test_requirements_lists_every_package_the_tests_import():
    have = listed(); need = third_party_imports(ROOT / "tests")
    missing = sorted(n for n in need if PIP_NAME.get(n, n).lower().replace("_", "-") not in have and n not in IMPLIED)
    assert not missing, missing
    assert {"pillow", "python-docx", "pytest"} <= set(have)


def test_the_comments_in_requirements_say_which_packages_only_the_tests_need():
    text = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    app_part, tests_part = text.split("Only the tests need these", 1)
    for name in ("pypdf", "fastapi", "uvicorn", "httpx", "python-multipart", "pydantic"): assert name in app_part and name not in tests_part
    for name in ("pytest", "Pillow", "python-docx"): assert name in tests_part and name not in app_part
    assert "No other dependencies" not in text


# ==== V2-RUNSH, V2-FR1: run.sh ================================================================================================================================================================

def run_sh(env_extra, wrapper=None, timeout=20):
    """Runs `bash run.sh` with a PTB_PYTHON wrapper that does not start the server: for `-m uvicorn` it prints what it was asked to start and exits. Returns (exit code, stdout, stderr)."""
    tmp = ROOT.parent / "PTB-app" / "tests" / "__pycache__"
    wrap = Path(os.environ.get("TMPDIR", "/tmp")) / f"ptb_runsh_{uuid.uuid4().hex}.sh"
    hide = "" if wrapper is None else wrapper
    wrap.write_text(f'#!/bin/bash\nif [ "$1" = "-m" ] && [ "$2" = "uvicorn" ]; then echo "WOULD START $*"; exit 0; fi\n{hide}\nexec "{PY}" "$@"\n'); wrap.chmod(0o755)
    env = dict(os.environ, PTB_PYTHON=str(wrap), PTB_DATA_DIR=str(ROOT / "tests" / "__pycache__" / "runsh_data"), PTB_PORT="9149"); env.update(env_extra)
    for k in [k for k, v in env.items() if v is None]: env.pop(k)
    try:
        p = subprocess.run(["bash", "run.sh"], cwd=ROOT, env=env, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    finally: wrap.unlink(missing_ok=True)


@pytest.mark.parametrize("port", ["abc", "70000", "65536", "80", "1023", "0", "-5", "08795x", " 8796", "8 796", "99999999999999999999", "1e4", "٨٧٩٥", "0x2000", "８７９５"])
def test_a_wrong_port_gets_one_plain_line_and_no_address_is_printed(port):
    code, out, err = run_sh({"PTB_PORT": port})
    assert code == 1 and out == "" and "http://" not in err and "WOULD START" not in out
    lines = [x for x in err.splitlines() if x.strip()]
    assert len(lines) == 1 and lines[0].startswith("PTB_PORT must be a whole number from 1024 to 65535") and port in lines[0]


@pytest.mark.parametrize("port,shown", [("1024", "1024"), ("65535", "65535"), ("08796", "8796"), ("9148", "9148"), ("00009147", "9147")])
def test_a_good_port_is_accepted_and_the_address_is_printed_last_just_before_the_start(port, shown):
    code, out, err = run_sh({"PTB_PORT": port})
    if "already in use" in err: pytest.skip("that port is in use here")
    assert code == 0 and err == "", err
    lines = out.splitlines()
    assert lines[-2] == f"Pre-Toxic Behaviour (PTB) -> http://127.0.0.1:{shown}" and lines[-1].startswith("WOULD START -m uvicorn") and f"--port {shown}" in lines[-1]


def test_a_python_that_does_not_exist_is_named():
    p = subprocess.run(["bash", "run.sh"], cwd=ROOT, env=dict(os.environ, PTB_PYTHON="/no/such/python", PTB_PORT="9149"), capture_output=True, text=True, timeout=20)
    assert p.returncode == 1 and p.stdout == "" and '"/no/such/python"' in p.stderr and "no such program" in p.stderr and len(p.stderr.strip().splitlines()) == 1


def test_a_missing_pdf_package_gets_one_plain_line_and_the_server_still_starts():
    hide = 'export PYTHONPATH="$HIDE_DIR"'
    d = Path(os.environ.get("TMPDIR", "/tmp")) / f"ptb_nopypdf_{uuid.uuid4().hex}"; (d / "pypdf").mkdir(parents=True); (d / "pypdf" / "__init__.py").write_text('raise ImportError("pretend: not installed")\n')
    try:
        code, out, err = run_sh({"HIDE_DIR": str(d)}, wrapper=hide)
    finally:
        import shutil; shutil.rmtree(d, ignore_errors=True)
    if "already in use" in err: pytest.skip("port in use")
    lines = [x for x in err.splitlines() if x.strip()]
    assert code == 0 and "WOULD START" in out and len(lines) == 1, (code, err)
    assert lines[0].startswith("PDF files cannot be read: the package pypdf is missing. Install it once, in this folder:") and "requirements.txt" in lines[0]


def test_a_missing_core_package_gets_one_plain_line_and_the_server_does_not_start():
    d = Path(os.environ.get("TMPDIR", "/tmp")) / f"ptb_nofast_{uuid.uuid4().hex}"
    for pkg in ("fastapi", "uvicorn"): (d / pkg).mkdir(parents=True); (d / pkg / "__init__.py").write_text('raise ImportError("pretend: not installed")\n')
    try:
        code, out, err = run_sh({"HIDE_DIR": str(d)}, wrapper='export PYTHONPATH="$HIDE_DIR"')
    finally:
        import shutil; shutil.rmtree(d, ignore_errors=True)
    lines = [x for x in err.splitlines() if x.strip()]
    assert code == 1 and "WOULD START" not in out and "http://" not in out and len(lines) == 1
    assert lines[0].startswith("These packages are missing: fastapi, uvicorn. Install them once, in this folder:") and "pypdf" not in lines[0]


def test_an_old_python_still_gets_the_help_about_installing_a_newer_one():
    wrap = Path(os.environ.get("TMPDIR", "/tmp")) / f"ptb_old_{uuid.uuid4().hex}.sh"
    wrap.write_text('#!/bin/bash\nif [ "$1" = "-c" ]; then echo "3.9 "; exit 0; fi\nexit 0\n'); wrap.chmod(0o755)
    try: p = subprocess.run(["bash", "run.sh"], cwd=ROOT, env=dict(os.environ, PTB_PYTHON=str(wrap), PTB_PORT="9149"), capture_output=True, text=True, timeout=20)
    finally: wrap.unlink(missing_ok=True)
    assert p.returncode == 1 and "(the Python found here is 3.9)" in p.stderr and "python3.12 -m venv .venv" in p.stderr and p.stdout == ""


# ==== RUN2-03: a closed terminal ends the server like SIGTERM, with a real server and a real signal ============================================================================================

SLEEPER = '#!/usr/bin/env python3\nimport sys, time\nsys.stdin.read()\ntime.sleep(120)\n'


def free_port():
    for port in range(9140, 9150):
        with socket.socket() as s:
            s.settimeout(0.3)
            if s.connect_ex(("127.0.0.1", port)) != 0: return port
    pytest.skip("no free port between 9140 and 9149")


def ps_with(mark):
    out = subprocess.run(["ps", "-axo", "pid=,ppid=,command="], capture_output=True, text=True).stdout
    return [int(ln.split(None, 1)[0]) for ln in out.splitlines() if mark in ln and "ps -axo" not in ln]


def http(port, method, path, body=None, raw=None, headers=None):
    import http.client
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20); h = dict(headers or {})
    if body is not None: raw = json.dumps(body).encode(); h["Content-Type"] = "application/json"
    c.request(method, path, body=raw, headers=h); r = c.getresponse(); b = r.read(); c.close()
    try: return r.status, json.loads(b)
    except Exception: return r.status, b


def start_server_with_slow_claude(tmp_path, app_dir=None):
    mark = "PTBSIGHUP" + uuid.uuid4().hex[:10]; port = free_port()
    sleeper = tmp_path / f"{mark}_sleeper.py"; sleeper.write_text(SLEEPER)
    fake = tmp_path / "claude"; fake.write_text(f'#!/bin/bash\nexec "{PY}" -B "{sleeper}" "$@"\n'); fake.chmod(0o755)
    env = dict(os.environ, PTB_DATA_DIR=str(tmp_path / "data"), PTB_CLAUDE_BIN=str(fake), PYTHONDONTWRITEBYTECODE="1"); env.pop("ANTHROPIC_API_KEY", None)
    srv = subprocess.Popen([PY, "-B", "-m", "uvicorn", "ptb_app.main:app", "--app-dir", str(app_dir or ROOT / "server"), "--host", "127.0.0.1", "--port", str(port), "--no-server-header"],
                           env=env, start_new_session=True, stdout=open(tmp_path / "server.log", "wb"), stderr=subprocess.STDOUT,          # (the server log holds addresses and counts, never a message; it is read only when the test fails)
                           preexec_fn=lambda: signal.signal(signal.SIGHUP, signal.SIG_DFL))                                          # a test run started with `nohup` hands SIGHUP-ignored on to its children: this server is started as from a terminal
    for _ in range(150):
        try:
            if http(port, "GET", "/api/options")[0] == 200: break
        except Exception: time.sleep(0.1)
    else:
        srv.kill(); pytest.fail("the server did not start")
    chat = "\n".join(f"[2025-05-0{1 + i // 20} 09:{i % 60:02d}] {'Ann' if i % 2 else 'Ben'}: can you send the file when you have it, and tell me the time" for i in range(60))
    bd = "xx" + uuid.uuid4().hex
    raw = f'--{bd}\r\nContent-Disposition: form-data; name="text"\r\n\r\n{chat}\r\n--{bd}--\r\n'.encode()
    st, up = http(port, "POST", "/api/upload", raw=raw, headers={"Content-Type": f"multipart/form-data; boundary={bd}"})
    st, job = http(port, "POST", "/api/analyse", {"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced",
                                                  "engine": {"key": "claude_cli", "consent_cloud": True, "mode": "screening"}, "context": {"key": "general", "areas": []}})
    assert st == 200, job
    for _ in range(100):
        if ps_with(mark): break
        time.sleep(0.1)
    return srv, mark


@pytest.mark.skipif(not hasattr(signal, "SIGHUP"), reason="no SIGHUP here")
@pytest.mark.parametrize("sig", ["SIGHUP", "SIGTERM"])
def test_closing_the_terminal_leaves_no_claude_child_running(tmp_path, sig):
    srv, mark = start_server_with_slow_claude(tmp_path)
    try:
        assert ps_with(mark), "the slow pretend claude did not start"
        os.killpg(srv.pid, getattr(signal, sig))                                                              # what a closed terminal window does to the foreground group of the server
        try: srv.wait(timeout=30)
        except subprocess.TimeoutExpired: pytest.fail(f"the server did not end after {sig}; its log ends: {(tmp_path / 'server.log').read_text(errors='replace')[-600:]!r}")
        end = time.monotonic() + 5
        while ps_with(mark) and time.monotonic() < end: time.sleep(0.1)
        assert ps_with(mark) == [], f"children left after {sig}"
    finally:
        if srv.poll() is None:
            try: os.killpg(srv.pid, signal.SIGKILL)
            except OSError: pass
        for pid in ps_with(mark):
            try: os.kill(pid, signal.SIGKILL)
            except OSError: pass


def test_the_hangup_handler_is_left_alone_when_the_program_ignores_it_and_in_other_threads():
    if not hasattr(signal, "SIGHUP"): pytest.skip("no SIGHUP")
    got = {}
    t = threading.Thread(target=lambda: got.setdefault("undo", app_main.hangup_ends_like_term())); t.start(); t.join()
    assert got["undo"] is None                                                                                 # not the main thread: nothing is changed
    before_term = signal.getsignal(signal.SIGTERM); before_hup = signal.getsignal(signal.SIGHUP)
    try:
        signal.signal(signal.SIGHUP, signal.SIG_IGN); marker = lambda *a: None; signal.signal(signal.SIGTERM, marker)
        assert app_main.hangup_ends_like_term() is None and signal.getsignal(signal.SIGHUP) is signal.SIG_IGN        # nohup: ignored on purpose, kept
        signal.signal(signal.SIGHUP, signal.SIG_DFL)
        undo = app_main.hangup_ends_like_term()
        assert undo is signal.SIG_DFL and signal.getsignal(signal.SIGHUP) is marker                             # SIGHUP now does what SIGTERM does
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
        signal.signal(signal.SIGHUP, signal.SIG_DFL); assert app_main.hangup_ends_like_term() is None            # SIGTERM has no handler of Python's: nothing to share
    finally:
        signal.signal(signal.SIGTERM, before_term); signal.signal(signal.SIGHUP, before_hup)


@pytest.mark.skipif(not hasattr(signal, "SIGHUP"), reason="no SIGHUP here")
def test_a_server_started_with_nohup_ignores_the_hangup_on_purpose(tmp_path):
    """`nohup` sets SIGHUP to ignored: the handler is not put in its place, and the server (and its child) go on."""
    mark = "PTBNOHUP" + uuid.uuid4().hex[:10]; port = free_port()
    sleeper = tmp_path / f"{mark}_sleeper.py"; sleeper.write_text(SLEEPER)
    env = dict(os.environ, PTB_DATA_DIR=str(tmp_path / "data"), PYTHONDONTWRITEBYTECODE="1")
    srv = subprocess.Popen([PY, "-B", "-m", "uvicorn", "ptb_app.main:app", "--app-dir", str(ROOT / "server"), "--host", "127.0.0.1", "--port", str(port), "--no-server-header"], env=env,
                           start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, preexec_fn=lambda: signal.signal(signal.SIGHUP, signal.SIG_IGN))
    try:
        for _ in range(150):
            try:
                if http(port, "GET", "/api/options")[0] == 200: break
            except Exception: time.sleep(0.1)
        os.killpg(srv.pid, signal.SIGHUP); time.sleep(1.0)
        assert srv.poll() is None and http(port, "GET", "/api/options")[0] == 200                                # still serving
    finally:
        os.killpg(srv.pid, signal.SIGKILL)


def test_the_upload_preview_holds_back_plain_self_harm_wording_like_the_analysis(client):
    text = "\n".join(["[2025-05-01 09:00] Ann: hello", f"[2025-05-01 09:01] Ben: {NARROW_ONLY[0]}", "[2025-05-01 09:02] Ann: ok see you"])
    j = client.post("/api/upload", files={"file": ("chat.txt", text.encode(), "text/plain")}).json()
    assert [p["text"] for p in j["preview"]] == ["hello", pipeline.WITHHELD, "ok see you"]


def test_prepare_hands_a_look_to_the_joined_screen_when_that_can_take_one(monkeypatch):
    seen = {}
    real = handoff_extra.joined_hits

    def with_look(speakers, texts, hand, skip, is_hand, look=None):
        seen["look"] = look
        if look: look()
        return real(speakers, texts, hand, skip, is_hand)
    monkeypatch.setattr(handoff_extra, "joined_hits", with_look); monkeypatch.setattr(pipeline, "_JOINED_LOOKS", True)
    ticks = []; pipeline.prepare(msgs_of([("A", "ok"), ("B", "yes")] * 5), lambda d, t: ticks.append((d, t)))
    assert callable(seen["look"]) and ticks[-1] == (10, 10)                                                    # the look is the Stop check of the run
    seen.clear(); monkeypatch.setattr(pipeline, "_JOINED_LOOKS", False); pipeline.prepare(msgs_of([("A", "ok")] * 3), lambda d, t: None)


def test_the_reach_of_the_pre_screen_covers_what_the_joined_screen_reaches():
    """handoff_extra joins one speaker's pieces up to JOIN_NEAR places apart (3 pieces at most) and pulls in what is next to them: SCREEN_REACH must stay above that, or a cut could hide a piece."""
    assert pipeline.SCREEN_REACH >= 2 * handoff_extra.JOIN_NEAR + 4, (pipeline.SCREEN_REACH, handoff_extra.JOIN_NEAR)


@pytest.mark.parametrize("seed", range(8))
def test_threats_with_replies_between_the_pieces_are_set_aside_the_same_with_or_without_the_cut(seed):
    """Random chats in which most pieces of a threat have 1 to 3 replies of the other person between them, cut in six ways: a kept message is set aside exactly when it is in the whole chat."""
    import random
    rnd = random.Random(900 + seed); n = 120; msgs = [{"n": i + 1, "who": rnd.choice("AB"), "text": rnd.choice(FILLER), "t": None} for i in range(n)]
    for s in rnd.sample(range(2, n - 16, 16), 6):
        pieces = rnd.choice(SPLIT_SETS); who = rnd.choice("AB"); other = "B" if who == "A" else "A"; at = s
        for j, t in enumerate(pieces):
            msgs[at].update(who=who, text=t); at += 1
            if j < len(pieces) - 1 and rnd.random() < 0.7:
                for _ in range(rnd.randint(1, 3)): msgs[at].update(who=other, text=rnd.choice(["what?", "sorry?", "ok", "hm"])); at += 1
    whole, _ = held_numbers(msgs); tot = 0
    for vol in ({"mode": "sample", "n": 15}, {"mode": "sample", "n": 30}, {"mode": "sample", "n": 60}, {"mode": "sample", "n": 90}, {"mode": "last", "n": 40}, {"mode": "last", "n": 85}):
        part, kept = held_numbers(msgs, volume=vol); tot += len(whole & kept)
        assert part == whole & kept, (vol, sorted(part ^ (whole & kept)))
    assert tot > 0
