"""High Risk is danger to a person (owner decision, 2026-11-25); trash talk and coercion that is not physical danger is Toxic.
Grooming of a young person, self-harm intent, threats and plans are High Risk. These tests hold the line in code."""
from __future__ import annotations
from ptb_app.felixa_safety import hate as H, tem as T

CHAT = [("A", "hey kid, how old are you"), ("B", "12"), ("A", "nice, add me on another app, dont tell your mum"), ("B", "why?"), ("A", "its more private, send a pic"), ("B", "no thanks")]
TEXT = {i + 1: t for i, (_, t) in enumerate(CHAT)}
WHO = {i + 1: w for i, (w, _) in enumerate(CHAT)}


def raw(*items):
    return {"seen": len(CHAT), "items": [{"n": n, "act": a, "stance": "endorsed", "minor": m, "quote": q, "target": "B"} for n, a, m, q in items]}


def test_levels_follow_the_definition():
    hr = T.HR
    assert T.level_of({"code": "V01"}, "safety") == hr and T.level_of({"code": "V02"}, "safety") == hr           # threat, plan
    assert T.level_of({"code": "V08"}, "safety") == hr and T.level_of({"code": "H06"}, "safety") == hr           # self-harm, violence tied to who someone is
    assert all(T.level_of({"code": c}, "safety") == hr for c in ("G01", "G02", "G03", "G04", "G05", "G06", "G07"))  # grooming
    assert T.level_of({"alert_id": "FBI-001"}, "safety") == hr                                                  # a threat of harm
    for c in ("V05", "V06", "H01", "H02", "H03", "H04", "H05", "H08"):                                         # wishes, praise and hate wording: very toxic
        assert T.level_of({"code": c}, "safety") == 4, c
    for c in ("D02", "D15", "D16", "FBI-002", "FBI-005", "FBI-012"):                                           # coercion without physical danger: toxic
        assert T.level_of({"detector": c, "alert_id": c}, "safety") == 3, c


def test_grooming_needs_a_young_person_said_by_the_model_and_shown_by_the_chat():
    ok = H.verify(raw((1, "age_probe", True, "how old are you"), (3, "guardian_secrecy", True, "dont tell your mum"), (5, "image_request", True, "send a pic")), list(range(1, 7)), TEXT, WHO)
    assert [f["act"] for f in ok] == ["age_probe", "guardian_secrecy", "image_request"]
    stats: dict = {}
    assert H.verify(raw((5, "image_request", False, "send a pic")), list(range(1, 7)), TEXT, WHO, stats) == [] and stats.get("no_young_person") == 1      # the model did not say a young person
    adults = {1: "can you send the report", 2: "sure"}; who = {1: "A", 2: "B"}
    assert H.verify({"seen": 2, "items": [{"n": 1, "act": "image_request", "stance": "endorsed", "minor": True, "quote": "send the report"}]}, [1, 2], adults, who) == []   # the chat shows no young person


def test_grooming_steps_join_into_one_urgent_match_and_are_not_hate():
    facts = H.verify(raw((1, "age_probe", True, "how old are you"), (3, "guardian_secrecy", True, "dont tell your mum"), (5, "image_request", True, "send a pic")), list(range(1, 7)), TEXT, WHO)
    confirmed = {(f["n"], f["act"]) for f in facts}
    out = H.findings(facts, confirmed, TEXT, WHO, "test")
    codes = {m["code"] for m in out}
    assert {"G01", "G03", "G04", "G07"} <= codes
    assert all(m["kind"] == "grooming" for m in out) and all(m["black"] for m in out if m["code"] in ("G03", "G04", "G07"))
    assert all(T.level_of(m, "safety") == T.HR for m in out)
    assert next(m for m in out if m["code"] == "G07")["messages"] == [1, 3, 5]


def test_the_prompt_names_the_new_acts_and_keeps_insults_out():
    p = H.system_prompt()
    for a in ("self_harm_intent", "age_probe", "private_channel", "guardian_secrecy", "image_request", "meet_request", "gift_offer"):
        assert a in p
    assert "Insults, name-calling and trash talk are never one of these acts" in p


def test_blackmail_is_high_risk_only_with_physical_danger():
    spk = {1: "A", 2: "B", 3: "A", 4: "B"}
    m = lambda code, **k: {"group": "safety", "source": "ai", "code": code, "alert_id": k.get("alert_id"), "detector": "AI", "messages": [3], "status": "urgent_human_review", "held": True, "black": True, "id": code + "3"}
    row = lambda ms: next(r for r in T.read({"matches": ms}, speakers=spk, count=4)["timeline"] if r["n"] == 3)
    assert row([m("X", alert_id="FBI-002")]).get("hr") is False                       # an exposure threat alone: Toxic
    assert row([m("X", alert_id="FBI-002"), m("V01")]).get("hr") is True                # the same message also threatens harm: High Risk
