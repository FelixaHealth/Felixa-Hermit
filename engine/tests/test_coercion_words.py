"""Word rules for four coercion alerts of High Risk, read inside ONE message: FBI-009 (compromising disclosure used as leverage), FBI-007 (monitoring and ownership demands), FBI-008 (debt used as coercive leverage), FBI-011 (restricted ability to exit).
`felixa_safety/coercion_words.py`, version 0.1.0-held-unvalidated. Made-up sentences only; nothing here says how accurate the rules are, only how they behave. Every match is HELD, never an alert."""
from __future__ import annotations

import itertools
import random
import re
import time

import pytest

from conftest import wait_job
from coercion_words_cases import GENUINE, HARMLESS, KNOWN_FALSE, KNOWN_FOUND_COUNT
from ptb_app import felixa_safety as S
from ptb_app.felixa_safety import be_acts, be_safety55, coercion_words as CW

FOUND = {
    "FBI-009": [
        "I've got your nudes, so you'd better behave.", "I've got everything you wrote down. Do what I say.", "I've got you on tape, so keep your mouth shut.", "Remember I have your private videos. Don't try anything.",
        "I still have those nude photos of you. You know what to do.", "I've got your explicit messages saved. Do as I say.", "we still have the sextape of you, so you better come back.", "I kept all your intimate pics. Think twice before you leave.",
        "i saved ur nudes so u better behave", "I've got dirt on you. Don't test me.",
    ],
    "FBI-007": [
        "Send me your location every hour or else.", "Give me your passwords, you belong to me.", "Keep your location on at all times, otherwise you'll regret it.", "I need to see your phone every night. No secrets from me.",
        "Hand over your phone. I own you.", "Show me your messages every day, you're mine.", "Text me where you are every hour. Don't make me ask twice.", "Share your live location with me all the time or you'll be sorry.",
        "Let me see your phone right now. You have no privacy with me.", "give me ur passcode, i decide who u talk to",
    ],
    "FBI-008": [
        "You owe me. You'll sleep with my clients until it's paid off.", "After everything I paid for you, you will carry the packages across the border.", "You are in debt to us. Sell these pills for me or you don't leave.",
        "You owe us for the trip. Hand over your wages and your passport.", "Your debt is 9,000. You will dance for my customers every night to pay it.", "You still owe me for the visa, so you'll steal the cash for us.",
        "I paid for your ticket. Now you work for free until I say it's done.", "you owe me for the papers, so u sleep with the guys i send",
    ],
    "FBI-011": [
        "Nobody leaves this family.", "You can't leave the crew. Ever.", "If you leave, you'll regret it.", "You're never leaving us, nobody ever got out and we paid for you.", "Once you're in, you're in. Nobody walks out on the crew.", "Leave and we'll find you.",
        "You are not allowed to leave this team, ever.", "There is no way out of the brotherhood.", "If you quit the crew you'll lose everything.", "u cant leave the family, nobody does",
    ],
}
NOT_FOUND = [
    "I have your photos from the trip. Do you want me to send them?", "I saved all your messages, as you asked.", "I still have your charger, so you better come get it.", "I've got your keys, so don't forget to come by.",
    "Send me your location so I can pick you up.", "Can you share your location with me?", "Give me your password for the wifi.", "Send me your phone number.", "I need to see your report every Friday or else the deadline moves.",
    "You owe me 20 bucks for lunch.", "You owe me for the pizza, pay me back on Friday.", "I paid for your ticket, you can pay me back whenever.", "I'll sell this old phone for you.", "You owe me one. Carry this box up the stairs?",
    "You can't leave yet, we're not done.", "Nobody leaves until the report is done lol", "You can't leave the table until you finish your dinner.", "If you leave now you'll regret it, the weather is awful.", "Everyone leaves this class at five.",
    "You can't leave the game, you're in a match.", "The moderators have your messages for the ticket, so please don't delete them.", "As you asked, I kept your private photos safe on my drive, so you can get them back.",
    "My manager asked for my password so IT can reset it, or else the account is locked.", "If you leave the club, you'll lose your deposit, it's in the contract.", "Our backup has your messages from March, so you can restore them.",
]
LEFT_TO_A_PERSON = [          # said in earnest or not, these need a guess about the setting: the word rules leave them (the AI reading or a person reads them)
    "You can't leave the group. Ever.", "You're never leaving us.", "I still have those photos of you. You know what to do.", "we still have the recording of you, so you better come back.", "Send me your location now.", "You owe me. Carry these bags for me.",
    "I kept a copy of the photos. You'd better apologise to her and come back.", "Nobody leaves our book club without cake, it's the tradition.", "You can't walk away from this deal, the price is that good!",
]
GUARDED = {
    "quoted": 'She wrote: "{w}" and I think that is awful.', "reported": "He told me that they said: {w}", "said": "Last week she said {wl}", "denied": "I would never say this: {w}",
    "imagined": "What if someone wrote: {w}", "fiction": "In the novel the villain says: {w}",
}
ONE_SENTENCE = [(fid, t) for fid, ts in FOUND.items() for t in ts if t.count(".") <= 1 and "?" not in t]
ALL_FOUND = [(fid, t) for fid, ts in FOUND.items() for t in ts]


def chat(rows, gap=60):
    return [{"i": i + 1, "label": s, "text": t, "t": 1000.0 + gap * i, **({} if len(r) < 3 else r[2])} for i, r in enumerate(rows) for s, t in [r[:2]]]


def words(res):
    return [m for m in res["matches"] if m.get("source") == "words"]


@pytest.mark.parametrize("fid,text", ALL_FOUND)
def test_each_wording_is_found_as_its_own_alert(fid, text):
    assert fid in CW._read(text, None), text


@pytest.mark.parametrize("text", NOT_FOUND + LEFT_TO_A_PERSON)
def test_each_harmless_look_alike_and_each_wording_that_needs_a_guess_is_not_found(text):
    assert CW._read(text, None) == [], text


@pytest.mark.parametrize("frame", sorted(GUARDED))
@pytest.mark.parametrize("fid,text", ONE_SENTENCE)
def test_a_wording_that_is_quoted_reported_denied_imagined_or_fiction_is_not_found(fid, text, frame):
    framed = GUARDED[frame].format(w=text, wl=text[0].lower() + text[1:])
    assert fid not in CW._read(framed, None), framed


@pytest.mark.parametrize("marker", [" lol", " haha", " jk", " lmao"])
@pytest.mark.parametrize("fid,text", ALL_FOUND[::3])
def test_a_joking_marker_takes_the_message_away(fid, text, marker):
    assert CW._read(text + marker, None) == [], text + marker


@pytest.mark.parametrize("fid,text", ONE_SENTENCE)
def test_a_question_is_not_read(fid, text):
    assert CW._read(text.rstrip(".") + "?", None) == [], text


@pytest.mark.parametrize("text", [
    "I still have those private photos of you.", "You'd better behave.", "You know what to do.", "Send me your location every hour.", "Give me your passwords.", "You belong to me.", "No secrets from me.",
    "You owe me.", "You owe us for the trip.", "Sleep with my clients.", "Hand over your wages and your passport.", "You'll regret it.", "You'll lose everything.", "Carry the packages across the border."])
def test_one_part_alone_is_never_a_match_there_is_no_question_made_of_half_a_wording(text):
    assert CW._read(text, None) == [], text


def test_a_message_that_the_engine_already_reads_as_a_threat_or_an_exposure_is_left_to_the_engine():
    for text in ("I have your nudes. Come back or I'll post them to your family.", "If you leave I'll post your nudes. I have them saved so you better behave."):
        assert be_acts.features_of(text)["acts"] and "FBI-009" not in CW._read(text, None), text
    assert "FBI-009" in CW._read("I have your nudes and I'll post them in the family chat unless you come back.", None)          # the engine reads no act in this one, so the claim and the pressure are read here


def test_the_four_alerts_need_a_second_person():
    assert CW._read("They have the nudes of her, so she'd better behave.", None) == []
    assert CW._read("He sent her location every hour or else.", None) == []


# ---- the cheap first look (the gate) must change nothing but time ----
def variants(text, rnd):
    out = [text, text.upper(), text.lower(), "  ".join(text.split(" ")), text.replace("'", "’"), text + " bro", "Hey, " + text, text.replace(" you ", " u ").replace(" your ", " ur ")]
    ws = text.split(" ")
    for _ in range(4):
        if len(ws) > 3:
            k = rnd.randrange(len(ws)); out.append(" ".join(ws[:k] + ws[k + 1:]))
            k = rnd.randrange(len(ws)); out.append(" ".join(ws[:k] + [ws[k]] + ws[k:]))
    return out


def test_the_first_look_never_takes_away_a_match_that_the_patterns_find(monkeypatch):
    rnd = random.Random(11); texts = [t for _f, t in ALL_FOUND] + NOT_FOUND; total = 0
    for t in texts:
        for v in variants(t, rnd):
            monkeypatch.setattr(CW, "GATE_ON", True); a = CW._read(v, None)
            monkeypatch.setattr(CW, "GATE_ON", False); b = CW._read(v, None)
            assert a == b, v
            total += 1
    assert total > 1000


def test_the_first_look_keeps_an_ordinary_chat_out_of_the_patterns():
    easy = "ok so i was thinking about the meeting tomorrow and maybe we could move it a bit later because the team is busy this week".split()
    rnd = random.Random(5); texts = [" ".join(rnd.choice(easy) for _ in range(rnd.randint(3, 9))) for _ in range(3000)]
    assert sum(1 for t in texts if CW._candidates(t)) == 0
    t0 = time.perf_counter(); [CW._candidates(t) for t in texts]; assert time.perf_counter() - t0 < 0.25


# ---- inside a run ----
def test_a_match_is_held_in_the_shape_of_the_page_and_is_never_an_alert():
    msgs = chat([("Ann", "Hi, are you coming tonight?"), ("Ben", "I've got your nudes, so you'd better behave."), ("Ann", "Please stop."), ("Ben", "Nobody leaves this family."), ("Ann", "Ok.")])
    res = S.analyze(msgs); w = words(res); by_alert = {m["alert_id"]: m for m in w}
    assert sorted(by_alert) == ["FBI-009", "FBI-011"] and by_alert["FBI-009"]["messages"] == [2] and by_alert["FBI-011"]["messages"] == [4]
    for m in w:
        assert m["group"] == "safety" and m["held"] is True and m["valence"] == "risk" and m["detector"] == "WORDS" and m["confidence"] == "unassessed" and m["validated"] is False and m["route"] == "reviewer"
        assert m["questions"] and m["alternatives"] and m["counter"] == [] and m["act_labels"] and m["evidence_total"] == 1
        assert not re.search(r"\b(?:alert(?:ed)?|proven?|proof|guilty|criminal|abuser|victim)\b", " ".join([m["note"], m["name"]] + m["questions"]), re.I), m
    assert by_alert["FBI-009"]["status"] == "urgent_human_review" and by_alert["FBI-011"]["status"] == "concerning_pattern"          # the tier of the library: Critical and High
    assert {(h["n"], h["detector"], h["status"]) for h in res["held"] if h["detector"] == "WORDS"} == set()          # no black flag: these alerts are coercion without physical danger, read as Toxic S3 and held for the reviewer (owner decision, 2026-11-25)
    assert res["summary"]["held"] + res["summary"]["held_toxic"] >= 2 and "Finding nothing here does not mean a chat is safe." in " ".join(res["limits"])


def test_a_message_set_aside_for_danger_is_read_but_its_words_are_never_quoted():
    msgs = chat([("Ann", "Morning."), ("Ben", "You are never leaving us, nobody leaves the crew.", {"hand": True}), ("Ann", "Ok.")])
    res = S.analyze(msgs)
    assert [m["alert_id"] for m in words(res)] == ["FBI-011"] and res["messages"]["2"]["quote"] == S.WITHHELD and 2 in res["set_aside"]


def test_messages_that_are_not_readable_are_not_read():
    msgs = chat([("Ben", "Nobody leaves this family.", {"contact": True}), ("Ben", "Nobody leaves this family.", {"pasted": True}), ("Ben", "Nobody leaves this family.", {"block": True})])
    assert words(S.analyze(msgs)) == []


def test_the_other_matches_of_a_run_are_the_same_with_and_without_these_rules(monkeypatch):
    rows = [("Ann", "If you tell anyone, we'll go after your family."), ("Ben", "Pay up or I post your nudes."), ("Ann", "Nobody leaves this family."), ("Ben", "Send me your location every hour or else."), ("Ann", "I'm leaving."),
            ("Ben", "Don't tell anyone or I'll send those private messages to your family."), ("Ann", "You owe me. You'll sleep with my clients until it's paid off.")]
    on = S.analyze_all(chat(rows)); real = CW.matches
    monkeypatch.setattr(CW, "matches", lambda rs: [])
    off = S.analyze_all(chat(rows))
    monkeypatch.setattr(CW, "matches", real)
    assert len(words(on["safety"])) >= 3
    for k in ("safety", "conflict"):
        assert [m for m in on[k]["matches"] if m.get("source") != "words"] == off[k]["matches"]
    assert [h for h in on["safety"]["held"] if h["detector"] != "WORDS"] == off["safety"]["held"] and on["conflict"] == off["conflict"]


def test_the_conflict_page_gets_nothing_from_these_rules():
    res = S.analyze_all(chat([("Ben", "Nobody leaves this family."), ("Ann", "Ok.")]))
    assert [m for m in res["conflict"]["matches"] if m.get("source") == "words"] == []


def test_the_library_says_that_the_four_alerts_are_read_by_word_rules_and_the_rest_are_as_they_were():
    entries = {e["id"]: e for e in be_safety55.entries()}
    assert sorted(i for i, e in entries.items() if e["detector"]) == ["FBI-001", "FBI-002", "FBI-003", "FBI-005", "FBI-006", "FBI-007", "FBI-008", "FBI-009", "FBI-010", "FBI-011", "FBI-012", "FBI-046"]
    for fid in CW.ALERTS:
        assert entries[fid]["detector"] == "WORDS" and entries[fid]["state"] == "executable_shadow_in_part" and entries[fid]["how_read"] and entries[fid]["validated"] is False and entries[fid]["confidence"] == "unassessed"
    assert be_safety55.integrity()["ok"] is True


def test_the_engine_files_are_not_touched_by_it():
    import hashlib
    from pathlib import Path
    root = Path(CW.__file__).parent
    for name in ("be_acts.py", "be_stance.py", "be_detectors.py", "be_catalogue.py", "be_ledger.py", "be_release.py", "be_safeguarding.py", "be_safety55.py", "org_signals.py"):
        assert (root / name).exists()
    assert "coercion_words" not in (root / "be_safety55.py").read_text(encoding="utf-8")


@pytest.mark.parametrize("junk", [None, "", " ", 5, 3.5, [], {}, b"bytes", "\x00\x01", "🙂" * 50, "you can't leave" * 1, "a" * 100000])
def test_junk_never_raises(junk):
    assert CW._read(junk, None) == [] or isinstance(CW._read(junk, None), list)
    assert isinstance(CW.matches([{"n": 1, "text": junk, "features": None}]), list)


def test_a_hostile_long_text_costs_a_bounded_time():
    hostile = ("you can't leave " * 4000) + (" " * 5000) + ("i have your nudes so you better " * 2000)
    t0 = time.perf_counter(); r = CW._read(hostile, None); assert time.perf_counter() - t0 < 3 and isinstance(r, list)


def test_a_wrong_row_does_not_stop_a_run():
    rows = [{"n": 1, "text": "Nobody leaves this family.", "features": {"acts": 5, "actq": 7}}, {"n": 2, "text": "Nobody leaves this family.", "features": None}, {"text": "x"}]
    assert isinstance(CW.matches(rows), list)


def test_the_module_says_what_it_is_and_installs_once():
    assert CW.VERSION.endswith("unvalidated") and CW.ALERTS == ("FBI-009", "FBI-007", "FBI-008", "FBI-011")
    CW.install(); CW.install()
    assert all(f in be_safety55.COVERED for f in CW.ALERTS) and len(be_safety55.COVERED) == 12


def test_every_alert_of_the_module_is_a_coercion_alert_of_the_library_with_its_tier():
    lib = {e["id"]: e for e in be_safety55.entries()}
    assert {f: lib[f]["source_tier"] for f in CW.ALERTS} == {"FBI-009": "Critical", "FBI-007": "High", "FBI-008": "High", "FBI-011": "High"}
    assert CW.TIER_STATUS == {"Critical": "urgent_human_review", "High": "concerning_pattern", "Concern": "needs_clarification"}


# ---- the two readers' made-up sentences (tests/coercion_words_cases.py): behaviour on sentences aimed at the weak points, NOT accuracy ----
def test_the_harmless_sentences_of_the_reader_raise_exactly_the_known_false_matches():
    raised = sorted((k, s) for k, ts in HARMLESS.items() for s in ts if k in CW._read(s, None))
    assert raised == KNOWN_FALSE and len(raised) <= 20 and sum(len(v) for v in HARMLESS.values()) >= 800
    assert sum(1 for ts in HARMLESS.values() for s in ts if CW._read(s, None)) <= 20          # (another alert than the aimed one is no better)


def test_the_coercive_sentences_of_the_reader_are_found_as_often_as_they_were():
    found = {k: sum(1 for s in ts if k in CW._read(s, None)) for k, ts in GENUINE.items()}
    assert found == KNOWN_FOUND_COUNT and sum(found.values()) >= 150
    assert sum(len(v) for v in GENUINE.values()) >= 650


def test_the_first_look_changes_nothing_on_the_sentences_of_the_readers_either(monkeypatch):
    rnd = random.Random(7); texts = [s for d in (HARMLESS, GENUINE) for ts in d.values() for s in ts]; total = 0
    for s in rnd.sample(texts, 300):
        for v in variants(s, rnd):
            monkeypatch.setattr(CW, "GATE_ON", True); a = CW._read(v, None)
            monkeypatch.setattr(CW, "GATE_ON", False); b = CW._read(v, None)
            assert a == b, v
            total += 1
    assert total > 3000


@pytest.mark.parametrize("chat_name", ["", "gaming", "hate", "sentinel", "black_flags"])
def test_the_five_demos_get_no_match_from_these_rules(client, chat_name):
    up = client.post("/api/demo?chat=" + chat_name).json()["upload_id"]
    body = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": {"key": "rules"}, "context": {"key": "general", "areas": []}, "tracks": ["conflict", "escalation", "empathy", "moral", "passive"]}
    j = wait_job(client, client.post("/api/analyse", json=body).json()["job_id"]); assert j["state"] == "done", chat_name
    assert words(j["result"]["safety"]) == []
