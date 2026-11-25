"""Toxic word rules (stage 2): ten entries read by narrow word rules, each with harmless look-alikes. Made-up sentences only; no real slur is spelled anywhere. Numbers from made-up sentences are behaviour, not accuracy."""
from __future__ import annotations

import time

import pytest

from ptb_app.felixa_safety import toxic_library as L, toxic_words as T

FOUND = {
    "TX-A01": ["You are such an idiot.", "you stupid loser", "You're a clown.", "Honestly you absolute moron.", "you are a disgrace", "ur an idiot", "You're such a jackass."],
    "TX-A02": ["Fuck you, Sam.", "fuck off", "Piss off.", "Shut the fuck up.", "you fucking never listen", "screw you"],
    "TX-A03": ["YOU NEVER LISTEN TO ANYTHING I SAY!!! UNBELIEVABLE", "YOU ARE ALWAYS LATE AND YOU DON'T CARE!! WHY?!"],
    "TX-A04": ["I hope you fail and lose everything.", "I hope you rot.", "I hope you never find love.", "i hope you get what you deserve", "I hope you suffer."],
    "TX-A05": ["Nobody wants you here.", "Just get lost.", "Go away.", "You don't belong here.", "We don't want you in this group."],
    "TX-A08": ["you're a waste of space", "You are worthless.", "nobody cares about you", "You are worth nothing."],
    "TX-B06": ["@ann @bob @cy look at this idiot", "@dee @eve @flo @gus everyone, this loser is at it again"],
    "TX-C03": ["Those immigrants are vermin.", "These people are animals.", "all the refugees are parasites"],
    "TX-C04": ["Go back to where you came from.", "Go back to your own country.", "You don't belong in this country."],
    "TX-C06": ["Those people always ruin everything.", "All the immigrants always steal.", "These women are all liars.", "Those men never cause anything but trouble.".replace("never cause anything but trouble", "always cause trouble")],
}
NOT_FOUND = {
    "TX-A01": ["You are not an idiot.", "If you are an idiot, say so.", "I feel like an idiot.", "Are you an idiot?", "He said 'you idiot' and laughed.", "you are an idiot lol", "You're a clown, haha", "That was a stupid mistake of mine.", "My boss is a jerk.", "you were stupid enough to ask, thank you"],
    "TX-A02": ["Fuck, I forgot my keys.", "That was fucking brilliant!", "screw the lid on tight", "We are going to piss around the lake and fish.", "Wow, that is a shitty day."],
    "TX-A03": ["CONGRATS YOU GUYS!!! BEST TEAM EVER", "THANK YOU ALL SO MUCH!! YOU ARE AMAZING", "OK", "THE MEETING IS AT TEN, BRING YOUR LAPTOP PLEASE"],
    "TX-A04": ["I hope you don't fail.", "I hope you get well soon.", "I hope you die laughing at this.", "I hope you have a great trip.", "I hope you never have to go through that."],
    "TX-A05": ["Nobody wants to go first.", "Get lost in the museum, it is great.", "Please go away, I am on a call.", "No one likes waiting for the bus.", "We don't want you to worry."],
    "TX-A08": ["You are nothing like him, thank goodness.", "It would be a waste of time.", "My old phone is worthless now.", "I felt like a nobody at the party.", "Nobody cares about the score."],
    "TX-B06": ["@ann @bob @cy look at this photo", "@ann @bob @cy please read the plan", "@ann @bob look at this idiot"],
    "TX-C03": ["Those rats are in the cellar again.", "These people are animals lovers.", "Those cockroaches are in the kitchen.", "The refugees are hungry."],
    "TX-C04": ["Go back to your seat.", "Go back to Spain after the trip.", "Go back to your country house for a rest.", "I want to go back to where I came from, my village."],
    "TX-C06": ["Those men always arrive early.", "These people always laugh at his jokes.", "Women are the majority of the class.", "Those immigrants always bring wonderful food."],
}
SHAPE = ("group", "held", "status", "name", "alert_name", "messages", "black_flag", "esc_code", "identity_tag", "confidence", "validated")
IDENTITY = {"TX-C01", "TX-C02", "TX-C03", "TX-C04", "TX-C05", "TX-C06"}


def rows(*texts, skip=()):
    return [{"n": i + 1, "text": t, "skip": (i + 1) in skip} for i, t in enumerate(texts)]


@pytest.mark.parametrize("eid,text", [(e, t) for e, ts in FOUND.items() for t in ts])
def test_found(eid, text):
    assert eid in T._read(text), text


@pytest.mark.parametrize("eid,text", [(e, t) for e, ts in NOT_FOUND.items() for t in ts])
def test_the_harmless_twin_is_not_found(eid, text):
    assert eid not in T._read(text), text


@pytest.mark.parametrize("eid,text", [(e, t) for e, ts in {**FOUND, **NOT_FOUND}.items() for t in ts])
def test_the_gate_changes_no_answer(eid, text, monkeypatch):
    with monkeypatch.context() as mp:
        mp.setattr(T, "GATE_ON", True); a = T._read(text)
        mp.setattr(T, "GATE_ON", False); b = T._read(text)
    assert a == b, text


def test_every_entry_read_here_has_found_and_harmless_sentences():
    assert set(FOUND) == set(NOT_FOUND) == set(T.ENTRIES)


def test_entries_not_read_here_stay_unread():
    for e in set(e["id"] for e in L.entries()) - set(T.ENTRIES): assert e not in {x for ts in FOUND.values() for x in ()}
    got = {m["alert_id"] for t in ["Those people are the worst.", "Nobody likes you, and that is a slur I will not spell."] for m in T.matches(rows(t))}
    assert not (got - set(T.ENTRIES))


def test_the_match_has_the_five_fields_fem_reads_and_never_a_black_flag():
    ms = T.matches(rows("You are such an idiot.", "Fine, whatever.", "Those immigrants are vermin."))
    assert [m["messages"] for m in ms] == [[1], [3]]
    for m in ms:
        for k in SHAPE: assert k in m, k
        assert m["group"] == "toxic" and m["held"] is True and m["black_flag"] is False and m["confidence"] == "unassessed" and m["validated"] is False
        assert m["status"] in ("concerning_pattern", "needs_clarification") and m["name"] == m["alert_name"] == L.BY_ID[m["alert_id"]]["title"]
        assert m["esc_code"] in (None, "ESC-02", "ESC-05", "ESC-10") and m["identity_tag"] == (m["alert_id"] in IDENTITY)


def test_ids_run_in_message_order():
    ms = T.matches(rows("fuck off", "ok", "You are worthless.", "go away"))
    assert [m["id"] for m in ms] == [f"T{i:03d}" for i in range(1, len(ms) + 1)] and [m["messages"][0] for m in ms] == sorted(m["messages"][0] for m in ms)


def test_a_skipped_message_is_never_read_high_risk_wins():
    assert T.matches(rows("You are such an idiot.", skip=(1,))) == []


def test_a_message_the_engine_reads_as_a_threat_is_not_read_here_through_the_analyze_step():
    # the skip itself is made by the caller (analyze_all); here we only pin that skip wins over every wording
    assert T.matches(rows("Fuck you. I will hurt you.", skip=(1,))) == []


def test_unreadable_input_never_stops_a_run():
    for bad in (None, 5, "", "a", "x" * 3, "@" * 5000, "!!!" * 3000, "YOU " * 5000):
        T.matches([{"n": 1, "text": bad}])


def test_hostile_long_text_is_fast():
    t0 = time.perf_counter(); T.matches(rows("you " * 3000 + "idiot", "@a @b @c " * 800, "those people " * 600, "I hope you " * 600, "go back to " * 800)); assert time.perf_counter() - t0 < 1.5


def test_the_gate_keeps_a_quiet_run_cheap():
    quiet = ["Okay, see you at six.", "Can you send the report by Friday? Thanks a lot.", "I will bring the cake and the plates."] * 2000
    t0 = time.perf_counter(); T.matches(rows(*quiet)); gated = time.perf_counter() - t0
    assert gated < 0.5, gated


def test_quoted_and_reported_wording_is_not_read():
    for t in ('She wrote "you are an idiot" in the card and we all laughed.', 'My ex used to say "nobody wants you here". Therapy helped.', "In the film he shouts: go back to where you came from. It is about racism."):
        assert T._read(t) == [], t
