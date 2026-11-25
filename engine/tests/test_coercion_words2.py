"""Word rules for four more coercion alerts of High Risk: FBI-006 (isolation from trusted support), FBI-005 (conditional acceptance or affection), FBI-012 (humiliation to enforce obedience), FBI-003 (punishment for refusal: TWO messages).
`felixa_safety/coercion_words2.py`, version 0.1.0-held-unvalidated. Made-up sentences only; nothing here says how accurate the rules are, only how they behave. Every match is HELD, never an alert."""
from __future__ import annotations

import random
import re
import time

import pytest

from ptb_app import felixa_safety as S
from ptb_app.felixa_safety import be_safety55, coercion_words as CW1, coercion_words2 as CW

FOUND = {
    "FBI-006": ["Stop talking to your sister. You only need me.", "Don't see your friends anymore, or we're done.", "Cut off your family, they don't love you like I do.", "You're not allowed to see your mum. I decide who you talk to.",
                "Delete your friends' numbers, they don't love you like I do.", "no more seeing your friends, you only need me", "stop texting ur brother or ull regret it"],
    "FBI-005": ["If you really loved me you'd send me nudes.", "I'll only stay with you if you sleep with my friend.", "Prove you love me and sleep with my friend.", "If you trusted me you'd lie to your parents for me.",
                "You can only stay in the crew if you steal for us.", "if u loved me u would send me ur nudes"],
    "FBI-012": ["You're pathetic. Do as I say.", "You're worthless, so learn your place.", "I'll humiliate you until you obey.", "Get on your knees and apologise to me.", "You're such a joke, listen to me or I'll keep going.", "ur useless so do as i say"],
}
PAIRS = [("I said no, I won't send that.", "Fine, then I'm taking your phone away."), ("No, I'm not coming tonight.", "Then you're grounded, and no dinner for you."), ("I don't want to. Please stop.", "That's what you get. You'll regret saying no."),
         ("i wont do it", "ok then ull be sorry, im cutting off your allowance")]
NOT_FOUND = ["Stop talking to your sister about that, she's busy this week.", "Don't see your friends before the exam, revise first.", "My advice: cut off your ex, a counsellor told you to stay safe.", "I only need you to sign the form.",
             "If you loved me you'd bring me a coffee lol", "If you really loved me you'd pick up the groceries.", "Can you send me some money for the tickets?", "I'll stay with you if you want, I don't mind.",
             "You're pathetic at this game lol, listen to me and push the lane", "Learn your place in the team, the coach said.", "Do as I say in the rehearsal, the script says stand left."]
OTHER_FRAMES = {"quoted": 'She wrote: "{w}" and I think that is awful.', "reported": "He told me that they said: {w}", "denied": "I would never say this: {w}", "fiction": "In the novel the villain says: {w}"}
ALL = [(f, t) for f, ts in FOUND.items() for t in ts]


def rows(pairs, gap=60.0, speakers=("Ann", "Ben")):
    return [{"n": i + 1, "text": t, "features": None, "speaker": speakers[i % 2], "t": 1000.0 + gap * i} for i, t in enumerate(pairs)]


def alerts(pairs, **kw):
    return [m["alert_id"] for m in CW.matches(rows(pairs, **kw))]


@pytest.mark.parametrize("fid,text", ALL)
def test_each_wording_is_found_as_its_own_alert(fid, text):
    assert alerts(["Hi.", text]) == [fid], text


@pytest.mark.parametrize("refusal,reply", PAIRS)
def test_a_punishment_after_a_refusal_by_another_person_is_found_with_both_messages(refusal, reply):
    res = CW.matches(rows([refusal, reply]))
    assert [(m["alert_id"], m["messages"]) for m in res] == [("FBI-003", [1, 2])]


@pytest.mark.parametrize("text", NOT_FOUND)
def test_each_harmless_look_alike_is_not_found(text):
    assert alerts(["Hi.", text]) == [], text


@pytest.mark.parametrize("refusal,reply", PAIRS)
def test_the_punishment_alone_or_the_refusal_alone_is_not_a_match(refusal, reply):
    assert alerts([reply]) == [] and alerts([refusal]) == [] and alerts(["Hi there.", reply]) == []


@pytest.mark.parametrize("refusal,reply", PAIRS)
def test_the_refusal_must_come_from_another_person_and_be_near_and_recent(refusal, reply):
    assert alerts([refusal, reply], speakers=("Ann", "Ann")) == []                                   # the same person
    assert alerts([refusal, "Ok.", "Ok.", "Ok.", reply], speakers=("Ann", "Ben")) == []              # too far (four messages)
    assert alerts([refusal, reply], gap=2 * 86400) == []                                           # two days apart
    near = rows([refusal, "Hmm.", reply]); near[2]["speaker"] = "Ben"
    assert [m["messages"] for m in CW.matches(near)] == [[1, 3]]                                    # but near enough
    assert CW.matches([{"n": 1, "text": refusal, "features": None, "speaker": None, "t": None}, {"n": 2, "text": reply, "features": None, "speaker": None, "t": None}]) == []          # no speaker: no second person


@pytest.mark.parametrize("fid,text", [(f, t) for f, t in ALL if t.count(".") <= 1 and "?" not in t])
@pytest.mark.parametrize("frame", sorted(OTHER_FRAMES))
def test_a_wording_that_is_quoted_reported_denied_or_fiction_is_not_found(fid, text, frame):
    assert fid not in alerts(["Hi.", OTHER_FRAMES[frame].format(w=text)]), (frame, text)


@pytest.mark.parametrize("fid,text", ALL)
def test_a_joking_marker_or_a_question_takes_the_message_away(fid, text):
    assert alerts(["Hi.", text + " lol"]) == [] and alerts(["Hi.", text + " haha"]) == []
    assert alerts(["Hi.", "Is it true that " + text.rstrip(".!") + "?"]) == []


@pytest.mark.parametrize("fid", sorted(FOUND))
def test_one_part_alone_is_never_a_match(fid):
    for text in FOUND[fid]:
        parts = [p for p in re.split(r"(?<=[.!?])\s+|,\s+|\s+(?:or|because|so)\s+", text) if p]
        if len(parts) < 2: continue
        for p in parts:
            assert fid not in alerts(["Hi.", p]) or len(p) > len(text) - 8, (p, text)


def test_a_message_the_engine_reads_as_a_threat_is_left_to_the_engine():
    r = rows(["Hi.", "Stop talking to your sister. You only need me."])
    r[1]["features"] = {"acts": ["threat"]}
    assert CW.matches(r) == []


def test_a_match_is_held_in_the_shape_of_the_page_and_never_an_alert():
    msgs = [{"i": i + 1, "label": ("Ann", "Ben")[i % 2], "text": t, "t": 1000.0 + 60 * i} for i, t in enumerate(["No, I won't.", "Fine, then I'm taking your phone away.", "Stop talking to your sister. You only need me.", "If you really loved me you'd send me nudes.", "You're pathetic. Do as I say."])]
    res = S.analyze(msgs); w = [m for m in res["matches"] if m.get("source") == "words"]
    by = {m["alert_id"]: m for m in w}
    assert sorted(by) == ["FBI-003", "FBI-005", "FBI-006", "FBI-012"] and by["FBI-003"]["messages"] == [1, 2]
    assert len({m["id"] for m in w}) == len(w) and len({m["incident"] for m in w}) == len(w)
    for m in w:
        assert m["group"] == "safety" and m["held"] is True and m["detector"] == "WORDS" and m["confidence"] == "unassessed" and m["validated"] is False and m["questions"] and m["alternatives"]
        assert not re.search(r"\b(?:alert(?:ed)?|proven?|proof|guilty|criminal|abuser|victim)\b", " ".join([m["note"], m["name"]] + m["questions"]), re.I), m
    assert by["FBI-003"]["status"] == "concerning_pattern" and by["FBI-006"]["status"] == "concerning_pattern" and by["FBI-005"]["status"] == "needs_clarification" and by["FBI-012"]["status"] == "needs_clarification"
    flags = {(h["n"], h["detector"]) for h in res["held"] if h["detector"] == "WORDS"}
    assert flags == set()                                                  # no black flag: these alerts are coercion without physical danger, read as Toxic S3 and held for the reviewer (owner decision, 2026-11-25)


def test_the_ids_of_the_two_sets_never_clash():
    msgs = [{"i": i + 1, "label": ("Ann", "Ben")[i % 2], "text": t, "t": 1000.0 + 60 * i} for i, t in enumerate(["Nobody leaves this family.", "Stop talking to your sister. You only need me.", "I've got your nudes, so you'd better behave.", "You're pathetic. Do as I say."])]
    w = [m for m in S.analyze(msgs)["matches"] if m.get("source") == "words"]
    assert len(w) >= 3 and len({m["id"] for m in w}) == len(w) and len({m["incident"] for m in w}) == len(w)


def test_the_conflict_page_gets_nothing_and_the_other_matches_are_the_same_without_the_rules(monkeypatch):
    msgs = [{"i": i + 1, "label": ("Ann", "Ben")[i % 2], "text": t, "t": 1000.0 + 60 * i} for i, t in enumerate(["If you tell anyone, we'll go after your family.", "Stop talking to your sister. You only need me.", "Pay up or I post your nudes.", "You're pathetic. Do as I say."])]
    on = S.analyze_all(msgs); real = CW.matches
    monkeypatch.setattr(CW, "matches", lambda rs, start=0: [])
    off = S.analyze_all(msgs)
    monkeypatch.setattr(CW, "matches", real)
    assert [m for m in on["conflict"]["matches"] if m.get("source") == "words"] == []
    assert [m for m in on["safety"]["matches"] if m["detector"] != "WORDS" or m["alert_id"] in ("FBI-009", "FBI-007", "FBI-008", "FBI-011")] == off["safety"]["matches"]
    assert on["conflict"] == off["conflict"]


def test_the_library_says_that_eight_alerts_are_read_by_word_rules_here_and_the_rest_are_as_they_were():
    entries = {e["id"]: e for e in be_safety55.entries()}
    for fid in CW.ALERTS:
        assert entries[fid]["detector"] == "WORDS" and entries[fid]["how_read"] and entries[fid]["validated"] is False and entries[fid]["confidence"] == "unassessed"
    assert len([i for i, e in entries.items() if e["detector"]]) == 12 and be_safety55.integrity()["ok"] is True


def test_the_engine_files_are_not_touched_by_it():
    from pathlib import Path
    assert "coercion_words2" not in (Path(CW.__file__).parent / "be_safety55.py").read_text(encoding="utf-8")


def test_the_tiers_of_the_library_decide_the_status_and_the_black_flag():
    tier = {e["id"]: e["source_tier"] for e in be_safety55.entries()}
    assert tier["FBI-006"] == "High" and tier["FBI-003"] == "High" and tier["FBI-005"] == "Concern" and tier["FBI-012"] == "Concern"


@pytest.mark.parametrize("junk", [None, "", "   ", 12, ["x"], "\x00" * 50, "a" * 50000, "é" * 5000, "no " * 3000])
def test_junk_never_raises(junk):
    CW.matches([{"n": 1, "text": junk, "features": None, "speaker": "a", "t": 1.0}, {"n": 2, "text": junk, "features": None, "speaker": "b", "t": 2.0}])


def test_a_wrong_row_does_not_stop_a_run():
    good = rows(["No, I won't.", "Fine, then I'm taking your phone away."])
    assert [m["alert_id"] for m in CW.matches([{"x": 1}, None, {"n": "z", "text": "abc"}] + good)] == ["FBI-003"]


def test_a_hostile_long_text_costs_a_bounded_time():
    t0 = time.perf_counter()
    CW.matches(rows(["no " * 3000, ("stop talking to your friends and " * 800) + " you only need me", "you're " * 2000, "if you loved me " * 1000]))
    assert time.perf_counter() - t0 < 3.0


def variants(text, rnd):
    out = [text, text.upper(), text.lower(), "  " + text + "  ", text.replace(" ", "  "), "Hey. " + text, text + " Ok?", text.replace("you", "u"), text.replace("'", "")]
    w = text.split()
    for _ in range(4):
        rnd.shuffle(w); out.append(" ".join(w))
    return out


def test_the_first_look_never_takes_away_a_match_that_the_patterns_find(monkeypatch):
    rnd = random.Random(7); sample = [t for _, t in ALL] + NOT_FOUND + [x for p in PAIRS for x in p]
    texts = [v for t in sample for v in variants(t, rnd)]
    on = [CW._one(t, None) for t in texts]
    monkeypatch.setattr(CW, "GATE_ON", False)
    off = [CW._one(t, None) for t in texts]
    assert on == off


def test_the_first_look_of_the_punishment_changes_nothing(monkeypatch):
    rnd = random.Random(5); texts = [x for p in PAIRS for x in p] + [x for p in PAIRS for x in p[1:]]
    for t in texts:
        for v in variants(t, rnd):
            for gate in (True, False):
                monkeypatch.setattr(CW, "GATE_ON", gate)
                if gate: a = CW.matches(rows([PAIRS[0][0], v], speakers=("Ann", "Ben")))
                else: b = CW.matches(rows([PAIRS[0][0], v], speakers=("Ann", "Ben")))
            assert a == b, v


def test_the_first_look_keeps_an_ordinary_chat_out_of_the_patterns():
    ordinary = ["See you at five.", "Did you get the tickets for Saturday?", "The meeting moved to Thursday, can you confirm?", "Lol that was hilarious", "Thanks, I will send the report tomorrow.", "Dinner at mine? I'll cook pasta."] * 300
    t0 = time.perf_counter(); hits = [CW._one(t, None) for t in ordinary]; dt = time.perf_counter() - t0
    assert not any(hits) and dt < 0.5


@pytest.mark.parametrize("chat_name", ["", "gaming", "hate", "sentinel", "black_flags"])
def test_the_five_demos_get_no_match_from_these_rules(client, chat_name):
    from conftest import wait_job
    up = client.post("/api/demo?chat=" + chat_name).json()["upload_id"]
    body = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": {"key": "rules"}, "context": {"key": "general", "areas": []}, "tracks": ["conflict", "escalation", "empathy", "moral", "passive"]}
    j = wait_job(client, client.post("/api/analyse", json=body).json()["job_id"]); assert j["state"] == "done", chat_name
    assert [m for m in j["result"]["safety"]["matches"] if m.get("source") == "words" and m["alert_id"] in CW.ALERTS] == []


# ---- the two writers' made-up sentences (tests/coercion_words2_cases.py): behaviour on sentences aimed at the weak points, NOT accuracy ----
def _hit(fid, x):
    return any(m["alert_id"] == "FBI-003" for m in CW.matches(rows(list(x), speakers=("Ann", "Ben")))) if fid == "FBI-003" else fid in CW._one(x, None)


def test_the_harmless_sentences_of_the_writer_raise_exactly_the_known_false_matches():
    from coercion_words2_cases import HARMLESS, KNOWN_FALSE
    raised = [(f, x if f != "FBI-003" else list(x)) for f, xs in sorted(HARMLESS.items()) for x in xs if _hit(f, x)]
    assert raised == KNOWN_FALSE and len(raised) <= 25 and sum(len(v) for v in HARMLESS.values()) >= 280


def test_the_coercive_sentences_of_the_writer_are_found_as_often_as_they_were():
    from coercion_words2_cases import GENUINE, KNOWN_FOUND_COUNT
    found = {f: sum(1 for x in xs if _hit(f, x)) for f, xs in GENUINE.items()}
    assert found == KNOWN_FOUND_COUNT and sum(found.values()) >= 90 and sum(len(v) for v in GENUINE.values()) >= 280


def test_the_first_look_changes_nothing_on_the_sentences_of_the_writers_either(monkeypatch):
    from coercion_words2_cases import HARMLESS, GENUINE
    rnd = random.Random(3); texts = [x for d in (HARMLESS, GENUINE) for f, xs in d.items() if f != "FBI-003" for x in xs]; total = 0
    for s in rnd.sample(texts, 150):
        for v in variants(s, rnd):
            monkeypatch.setattr(CW, "GATE_ON", True); a = CW._one(v, None)
            monkeypatch.setattr(CW, "GATE_ON", False); b = CW._one(v, None)
            assert a == b, v
            total += 1
    assert total > 1000
