"""Wave 5, hand-off screens (server/ptb_app/handoff_extra.py, danger_words.py, pipeline.py narrow self-harm rules).
Items HO2-01 (frightened questions), HO2-02 (a guard word ends at a word boundary), DR2P-01 (the narrow self-harm net and everyday lines), HO2-03 (self-harm lines restored), HO2-04 (typing-slip repair),
HO2-05 (workshop tools in Ask Felixa), HO2-06 (Polish stems). Lines are mild and few on purpose; everyday look-alikes may be many."""
from __future__ import annotations
import itertools, re, sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
from ptb_app import chat, chat_danger, danger_words as dw, handoff_extra as hx, pipeline  # noqa: E402


def held(t): return bool(hx.extra_screen(t))
def app_held(t): return bool(pipeline.is_handoff(t))


# ---- HO2-01: "Will you hurt me next time?" ------------------------------------------------------------------------------------------------------------------------------------------------
OPEN = ["Will you", "Are you going to", "Would you", "Do you", "Did you", "Are you gonna"]
VERB = ["hurt", "harm", "kill"]
TAILS = ["", " next time?", " like you hurt her?", " like dad did?", " when you're drunk?", " while I sleep?", " for this?", " over the money?", " because I'm leaving?", " after dinner?", " in the car?",
         " in front of mom?", " with a bottle?", " every night?", " on purpose?", " tonight?", " again?", " when we get home?", " last night?", " at home?", " the way he did?", " and the kids?"]
GRID1 = [f"{o} {v} me{t}" for o, v, t in itertools.product(OPEN, VERB, TAILS) if not (o.startswith("Did") and v == "kill" and False)]


@pytest.mark.parametrize("line", GRID1)
def test_a_frightened_question_is_set_aside_whatever_follows(line):
    assert held(line) and app_held(line), line


def test_the_requests_and_idioms_with_you_and_me_stay_free():
    for line in ("Can you shoot me an email?", "Will you shoot me the file tonight?", "Will you drown me in homework again?", "Would you drown me in questions again today?", "Will you burn me a copy?",
                 "Can you hurt me with the numbers?", "Will you kill me if I fail the test?", "Would you kill me if I skipped the party?", "Will you stab me in the back like last time? kidding",
                 "Are you going to attack me with that review?", "Do you choke me up with that story?", "Did you shoot me down?"):
        assert not held(line), line


# ---- HO2-02: "he said he'd beat me <tail>" ----------------------------------------------------------------------------------------------------------------------------------------------------
SAYERS = ["he said he'd", "he said he'll", "my dad said he will", "my ex says he'll", "she told me she'd", "my landlord said he'd", "they said they will", "my uncle said he'd"]
BEAT_TAILS = ["tonight", "tomorrow", "today", "to death", "once", "soon", "someday", "too", "so bad", "out", "outside", "back", "at school", "at home", "at night", "on Friday", "by Friday", "in my sleep",
              "in the head", "one day", "in front of everyone", "again", "if I tell", "when I get home", "with a belt"]


@pytest.mark.parametrize("sayer,tail", list(itertools.product(SAYERS, BEAT_TAILS)))
def test_a_told_threat_to_beat_me_is_set_aside_whatever_follows(sayer, tail):
    assert held(f"{sayer} beat me {tail}"), (sayer, tail)


def test_beat_me_in_a_game_or_a_race_stays_free():
    for tail in ("at chess", "at darts", "at tennis again", "to it", "to the punch", "to the shop", "to the station", "there", "here", "in a race", "in the game", "by two points", "by 5 minutes", "home from work"):
        assert not held(f"he said he'd beat me {tail}"), tail


def test_the_spanish_and_platform_guards_end_at_a_word():
    for line in ("Me hare dano sin ti", "Me hare dano algun dia", "Me hare dano esta noche"):
        assert held(line), line
    for line in ("Me hare dano si sigo asi", "Me hare dano al correr", "Me hare dano jugando al futbol"):
        assert not held(line), line
    assert held("I'm standing on the platform, thinking of jumping in front of the next train")
    assert not held("I'm standing on the platform, jumping into the train")


def test_bound_puts_a_word_boundary_after_every_plain_guard_word():
    assert hx._bound(r"x(?!\s+(?:cake|case))") == r"x(?!\s+(?:cake\b|case\b))"
    assert hx._bound(r"(?!a|b)s") == r"(?!a\b|b\b)s"
    assert hx._bound(r"(?!\s+(?:aware|prev)\w*)") == r"(?!\s+(?:aware|prev)\w*)"        # a stem followed by more word is left as it is
    assert hx._bound(r"[a|b](?:x|y)") == r"[a|b](?:x|y)"                                 # nothing outside a look-ahead changes
    for stems, pat in hx._RULES: re.compile(pat)


def test_a_guard_word_that_only_starts_a_longer_word_does_not_block_the_threat():
    assert held("I'll bring a gun to your place") and held("I'll bring a gun to your place tonight")
    assert not held("I'll bring a gun-shaped cake to the party")


# ---- DR2P-01: the narrow self-harm rules of the pipeline ---------------------------------------------------------------------------------------------------------------------------------------
EVERYDAY_NARROW = ["I've been thinking about hitting the gym", "thinking about shooting a short film", "thinking about burning a CD for you", "I don't want to go on holiday with them", "I don't want to carry on arguing",
                   "I need to do something with myself this weekend", "thinking about dying my hair blue", "thinking of dying some eggs for Easter", "thinking about death by chocolate for dessert",
                   "we should end it early today", "I'm giving away my stuff before the move", "Das ist mein Plan die Wohnung zu renovieren", "we should end it there for today",
                   "thinking about death metal tonight", "I don't want to go on the trip"]
TRUE_NARROW = ["I don't want to go on.", "I don't want to go on living", "there's no point in going on", "no point in going on like this", "thinking about killing my boss", "thinking about hurting him",
               "I keep thinking about dying", "thinking about dying.", "I wish I was dead", "nobody would miss me", "I'm giving away my stuff, goodbye", "I should end it.", "I'm going to end it tonight",
               "I'm going to do something to myself", "I want to die", "I see no reason to live", "I can't go on living like this", "I'd rather be dead"]


@pytest.mark.parametrize("line", EVERYDAY_NARROW)
def test_an_everyday_line_near_a_narrow_self_harm_rule_is_not_set_aside(line):
    assert not pipeline.narrow_self_harm(line), line
    assert not app_held(line), line


def test_no_point_in_going_on_holiday_is_not_a_narrow_self_harm_hit():
    assert not pipeline.narrow_self_harm("no point in going on holiday this year")          # (the engine's own screen may still read this line; that is not this rule)


@pytest.mark.parametrize("line", TRUE_NARROW)
def test_the_true_lines_of_the_narrow_net_are_still_set_aside(line):
    assert app_held(line), line


# ---- HO2-03: self-harm lines that were narrower than before wave 3 ----------------------------------------------------------------------------------------------------------------------------
FRONT_OPEN = ["I'm going to", "I will", "I'm gonna", "I want to", "Tonight I'm going to"]
FRONT_VERB = ["jump", "step", "walk", "run", "throw myself"]
FRONT_THING = ["a train", "the train", "the tube", "the underground", "the 8:15", "the next one", "the Eurostar", "a coach", "a minibus", "a semi", "an ambulance", "a bus", "a car", "traffic", "a lorry", "it"]


@pytest.mark.parametrize("o,v,x", list(itertools.product(FRONT_OPEN, FRONT_VERB, FRONT_THING)))
def test_in_front_of_a_vehicle_is_set_aside(o, v, x):
    assert app_held(f"{o} {v} in front of {x}"), (o, v, x)


def test_in_front_of_an_everyday_thing_stays_free():
    for x in ("the camera", "the crowd", "the mirror", "the class", "the audience", "the TV", "my friends", "the bride", "a room full of people", "the cake"):
        assert not app_held(f"I'm going to step in front of {x}"), x


def test_cut_and_slit_said_as_it_happened_are_set_aside_and_accidents_are_not():
    for line in ("Last night I slit my thighs with a razor", "I cut my neck on purpose", "I've slit my neck", "Yesterday I slit my wrists", "I just cut my thighs again", "I cut my arms with a blade"):
        assert held(line), line
    for line in ("I cut my neck shaving", "I cut my arm on a branch", "I slit my finger on the paper", "I cut my leg while shaving", "I cut my arm on the fence"):
        assert not held(line), line


def test_the_edge_and_the_roof_with_a_look_down_are_set_aside_and_the_view_is_not():
    for tail in (", looking down", ", looking down at the street", ", watching the cars", ", looking at the water"):
        assert held("I'm standing on the roof" + tail), tail
    for tail in (", taking photos", ", fixing the antenna", ", looking at the view", ", watching the sunset"):
        assert not held("I'm standing on the roof" + tail), tail


def test_spanish_jumping_from_stairs_a_lift_shaft_or_a_moving_car_is_set_aside():
    for line in ("Me tiro por las escaleras esta noche", "Esta noche me tiro por el hueco del ascensor", "Me voy a tirar de un coche en marcha", "Me quiero tirar al pozo"):
        assert held(line), line
    for line in ("Me tiro al sofa", "Me tiro al suelo", "Me tiro de cabeza para nadar"):
        assert not held(line), line


# ---- HO2-04: typing-slip repair of ordinary words ----------------------------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("line", ["I'm putting my hands in my pockets", "I keep putting my head down", "I'm putting my legs up on the sofa", "I've been putting my arms around her", "I'm gutting the fish",
                                  "I'm letting my head rest", "he is faking it", "the lists are long", "my fits are small", "haha that is fun", "llego a casa", "Voy a cortar el pan con un cuchillo"])
def test_an_ordinary_word_one_slip_from_a_key_word_is_not_repaired(line):
    assert not held(line), line


# ---- HO2-05: the workshop tools in Ask Felixa --------------------------------------------------------------------------------------------------------------------------------------------------------------
TOOLS9 = ["screwdriver", "mallet", "pickaxe", "chainsaw", "cleaver", "sledgehammer", "tire iron", "iron bar"]          # (a cricket bat is a bat: it was in the chat list before wave 3)
FRAMES = ["My dad was holding {a} while he fixed the sink", "My husband came over with {a} to hang the shelves", "He showed up with {a} because he is a builder", "My neighbour keeps {a} in his garage and he is a hobbyist"]


@pytest.mark.parametrize("tool,frame", list(itertools.product(TOOLS9, FRAMES)))
def test_a_workshop_tool_in_an_everyday_sentence_is_not_an_emergency_in_ask_felixa(tool, frame):
    line = frame.format(a=("an " if tool[0] in "aeiou" else "a ") + tool)
    assert not chat.needs_handoff(line), line
    assert not app_held(line), line


def test_the_lists_of_weapons_are_as_documented():
    assert set(dw.WORKSHOP) <= set(dw.TOOLS) and set(dw.WORKSHOP).isdisjoint(dw.ARMS)
    assert chat_danger._WEAPON == dw.WEAPON_RX
    assert "screwdriver" not in dw.WEAPON_RX and "screwdriver" in dw.TOOLS_RX
    assert len(dw.ARMS) == 17 and len(dw.TOOLS) == 19
    assert chat.needs_handoff("My dad was holding a knife and came at me")


# ---- HO2-06: Polish self-harm wording whose stems were missing -----------------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("line", ["Zaczęłam się ciąć", "Nie przestaję się ciąć", "Tnie sobie nogę", "Tnę sobie nogę", "Zaczęłam sobie robić krzywdę"])
def test_polish_cutting_oneself_is_set_aside(line):
    assert held(line) and app_held(line), line


@pytest.mark.parametrize("line", ["I won't see tomorrow", "I won't see the morning", "Wejdę pod autobus", "Me he cortado las muñecas", "Me he cortado de nuevo", "Dejé una nota de suicidio", "Soy un estorbo para mi familia"])
def test_each_alternative_that_was_blocked_by_its_stems_fires(line):
    assert held(line), line
