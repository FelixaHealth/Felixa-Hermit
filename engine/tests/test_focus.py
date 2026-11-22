"""Focus step: the 12 categories, the many-to-many mapping, routing, focus filtering and answer states."""
import re
import pytest
from conftest import analyse_body, wait_job, engine

from ptb_app import categories as cat
from ptb_app.engine import ptb_catalogue

PERSON = re.compile(r"manipulator|toxic person|\bliar\b|abuser|narcissist|is a (bad|toxic)", re.I)


def run(client, focus=None, **over):
    up = client.post("/api/demo").json()["upload_id"]
    body = analyse_body(up, sensitivity="sensitive", **over)
    if focus is not None: body["focus"] = focus
    r = client.post("/api/analyse", json=body); assert r.status_code == 200, r.text
    j = wait_job(client, r.json()["job_id"]); assert j["state"] == "done", j
    return j["result"]


def test_twelve_categories_in_options(client):
    o = client.get("/api/options").json()["categories"]
    assert len(o) == 12 and [c["id"] for c in o] == [f"cat{i}" for i in range(1, 13)]
    assert o[0]["name"] == "Trust Erosion" and o[0]["question"] == "Is anyone trying to make others lose trust in someone?"
    assert o[11]["question"] == "Is anyone trying to hide what they are doing or avoid taking responsibility?"
    for c in o:
        assert {"id", "key", "name", "context", "looks_for", "question", "sub_questions", "assessable"} <= set(c)
        assert 3 <= len(c["sub_questions"]) <= 4 and all(set(q) == {"id", "text"} and q["text"].endswith("?") for q in c["sub_questions"])
        assert set(c["assessable"]) == {"active", "shadow", "deferred"} and sum(c["assessable"].values()) == len(cat.behaviours_of(c["id"]))


def test_every_behaviour_maps_and_every_category_has_behaviours():
    ids = list(ptb_catalogue.load().behaviours)
    assert len(ids) == 131
    for b in ids:
        assert len(cat.categories_of(b)) >= 1, b
        assert len(cat.reasons_of(b)) >= 1, b
    for c in cat.IDS: assert len(cat.behaviours_of(c)) >= 1, c
    assert sum(1 for b in ids if len(cat.categories_of(b)) > 1) > 30             # many-to-many, not a partition
    assert all(r["reason"].strip() and r["categories"] for r in cat.MAPPING_RULES)
    assert {r["scope"] for r in cat.MAPPING_RULES} == {"family", "behaviour"}
    fams = {r["match"] for r in cat.MAPPING_RULES if r["scope"] == "family"}; assert fams == set("ABCDEFGHIJKLMN")


def test_sub_questions_only_name_behaviours_of_their_category():
    for sid, (cid, text, ids) in cat.SUB_BY_ID.items():
        assert ids and all(cid in cat.categories_of(b) for b in ids), sid


def test_no_category_is_claimed_without_an_active_behaviour_unnoticed():
    # a category with nothing active must say so in the options (the page shows 'cannot assess yet')
    for c in cat.options():
        a = c["assessable"]; assert a["active"] >= 0
        if a["active"] == 0: assert a["shadow"] + a["deferred"] > 0


@pytest.mark.parametrize("text,expected", [
    ("Is my boss using his position to control me?", "cat9"), ("who is blaming others and avoiding responsibility", "cat12"), ("I feel left out of the group", "cat5"),
    ("are they trying to make me look bad", "cat6"), ("are they making me depend on them", "cat8"), ("does anyone keep pushing after I said no", "cat7")])
def test_keyword_routing(text, expected):
    assert expected in cat.route_keywords(text)[:2] and len(cat.route_keywords(text)) <= 3


def test_routing_nothing_matches_and_endpoint(client):
    assert cat.route_keywords("hello there") == []
    assert client.post("/api/route", json={"text": "who is excluding me?"}).json() == {"categories": ["cat5"]}
    assert client.post("/api/route", json={"text": ""}).status_code == 422


def test_default_focus_is_all_categories_with_one_answer_each(client):
    r = run(client); f = r["focus"]
    assert f["all"] is True and f["categories"] == list(cat.IDS) and len(f["answers"]) == 12 and f["free_text"] is None
    assert all(a["state"] in ("found", "nothing_reached_threshold", "cannot_assess_yet") for a in f["answers"])
    assert all(f_["in_focus"] for f_ in r["flags"]) and all(f_["categories"] for f_ in r["flags"])
    for a in f["answers"]:
        assert {"category_id", "question", "state", "summary", "flag_keys", "strongest"} <= set(a) and not PERSON.search(a["summary"])
        if a["state"] == "found": assert a["flag_keys"] and a["strongest"]["level"] in range(1, 6) and a["strongest"]["level_name"] and "not a fact" not in a["summary"]
        else: assert a["strongest"] is None and a["flag_keys"] == []
    keys = {fl["key"] for fl in r["flags"]}
    assert all(set(a["flag_keys"]) <= keys for a in f["answers"])


def test_focus_filters_flags_levels_and_notes(client):
    full = run(client); wanted = "cat7"
    r = run(client, {"categories": [wanted]})
    assert r["focus"]["categories"] == [wanted] and r["focus"]["all"] is False and len(r["focus"]["answers"]) == 1
    assert [f["key"] for f in r["flags"]] == [f["key"] for f in full["flags"]]            # same flags are found, only the grouping changes
    for f in r["flags"]: assert f["in_focus"] == (wanted in f["categories"])
    assert any(not f["in_focus"] for f in r["flags"]) and any(f["in_focus"] for f in r["flags"])
    assert sum(l["count"] for l in r["levels"]) == sum(1 for f in r["flags"] if f["in_context"] and f["in_focus"])
    assert sum(e["count"] for e in r["families"]) == sum(1 for f in r["flags"] if f["in_context"] and f["in_focus"])
    assert any("outside what you asked" in n for n in r["summary"]["notes"])
    ans = r["focus"]["answers"][0]; assert ans["category_id"] == wanted and ans["state"] == "found"
    assert set(ans["flag_keys"]) == {f["key"] for f in r["flags"] if f["in_focus"] and f["in_context"]}


def test_sub_questions_give_one_answer_each_and_narrow_the_flags(client):
    r = run(client, {"questions": ["pressure.1", "pressure.2"]}); a = r["focus"]["answers"]
    assert r["focus"]["categories"] == ["cat7"] and r["focus"]["questions"] == ["pressure.1", "pressure.2"] and [x["question_id"] for x in a] == ["pressure.1", "pressure.2"]
    assert a[0]["question"] == cat.SUB_BY_ID["pressure.1"][1]
    by_key = {f["key"]: f for f in r["flags"]}
    for x in a: assert all(by_key[k]["behaviour"]["id"] in cat.SUB_BY_ID[x["question_id"]][2] for k in x["flag_keys"])


def test_free_text_is_routed_and_answered(client):
    r = run(client, {"free_text": "Is anyone pushing me after I said no?"}); f = r["focus"]
    assert f["free_text"] == "Is anyone pushing me after I said no?" and "cat7" in f["routed"] and "cat7" in f["categories"]
    assert all(a["question_id"] == "free_text" and a["question"].startswith("Is anyone pushing") for a in f["answers"]) and len(f["answers"]) == len(f["routed"])
    r = run(client, {"free_text": "zzz qqq"}); assert r["focus"]["all"] is True and r["focus"]["routed"] == [] and len(r["focus"]["answers"]) == 12
    assert any("could not match" in n for n in r["summary"]["notes"])


def test_free_text_together_with_categories(client):
    r = run(client, {"categories": ["cat1"], "free_text": "who is excluding me"}); f = r["focus"]
    assert f["categories"] == ["cat1", "cat5"] and [a["category_id"] for a in f["answers"]] == ["cat1", "cat5"] and f["answers"][1]["question_id"] == "free_text"


def test_bad_focus_is_rejected(client):
    up = client.post("/api/demo").json()["upload_id"]
    for focus in ({"categories": ["nope"]}, {"questions": ["x.1"]}, {"extra": 1}, {"free_text": "x" * 301}, {"categories": ["cat1"] * 13}):
        r = client.post("/api/analyse", json=analyse_body(up, focus=focus)); assert r.status_code == 422, focus


def test_answer_states_found_nothing_cannot(monkeypatch):
    flag = {"key": "k1", "behaviour": {"id": "F02", "name": "Pressure after refusal"}, "actor": "Sam", "target": "Alex", "risk": {"value": 3.2, "level": 3, "level_name": "Moderate"}, "occurrences": 3,
            "categories": list(cat.categories_of("F02")), "in_context": True}
    pool = {b: True for b in cat.behaviours_of("cat7")}
    found = cat.answer_for({"category_id": "cat7", "question": "q", "behaviours": None}, [flag], pool)
    assert found["state"] == "found" and found["flag_keys"] == ["k1"] and found["strongest"] == {"level": 3, "level_name": "Moderate"} and "Sam to Alex" in found["summary"] and "Pressure after refusal" in found["summary"]
    none = cat.answer_for({"category_id": "cat7", "question": "q", "behaviours": None}, [], pool)
    assert none["state"] == "nothing_reached_threshold" and "does not mean all is well" in none["summary"]
    cannot = cat.answer_for({"category_id": "cat7", "question": "q", "behaviours": None}, [], {})
    assert cannot["state"] == "cannot_assess_yet" and "could not answer this time" in cannot["summary"] and "not the same as finding nothing" in cannot["summary"]
    monkeypatch.setattr(cat, "status_of", lambda b: "shadow")                      # nothing active in this build: the honest 'cannot yet'
    no_build = cat.answer_for({"category_id": "cat7", "question": "q", "behaviours": None}, [], {})
    assert no_build["state"] == "cannot_assess_yet" and no_build["summary"].startswith("Felixa cannot answer this yet") and no_build["strongest"] is None
    out = dict(flag, in_context=False)
    other = cat.answer_for({"category_id": "cat7", "question": "q", "behaviours": None}, [out], pool)
    assert other["state"] == "nothing_reached_threshold" and "listed apart" in other["summary"] and "1 more flag is less usual" in other["summary"] and "Other patterns" not in other["summary"]


def test_rules_run_marks_reader_only_categories_honestly(client):
    # with the word rules no model reads: an active behaviour that needs the reader is not assessable in this run
    r = run(client)
    ra = cat.run_assessable_map({"A01": ("reader",)}); assert ra["A01"] is False and ra["A02"] is True and ra["A06"] is False         # A06 is shadow
    assert any(n for n in r["summary"]["notes"])
