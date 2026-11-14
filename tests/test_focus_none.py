"""The Focus step can be left with no category at all: "none". It is asked on purpose (every card unticked), it is not "all" (an empty list still means all), and nothing is read for a category: the AI reads only the Tracks that were
ticked, no flag, hint or pattern is kept or shown, and the result says so (and says "not detected", never "nothing strong enough", for a category that was read and had nothing). No real model, no network."""
import re
from pathlib import Path

import pytest
from conftest import analyse_body, wait_job

from aifakes import PretendModel
from test_tracks_ai import ROWS, chat, request, reads_as_entries, RULES
from ptb_app import categories as cat, chat as chat_mod, chat_topics, estimate, pipeline

APP = Path(__file__).resolve().parent.parent
NOTE = "No category was picked, so none was looked for. Only the tracks you ticked were read."


def run(model, tracks, none=True, engine="claude_cli", **kw):
    req = request(tracks, engine=engine, **kw)
    req["focus"] = {"categories": [], "questions": [], "free_text": None, "none": True} if none else None
    req["focus_plan"] = cat.plan_focus(req["focus"])
    return pipeline.run(chat(ROWS), req, model, None, None, None)


# ---- the request and the plan -------------------------------------------------------------------------------------------------------------------------------------------------------

def test_none_is_a_plan_of_its_own_and_an_empty_list_still_means_all():
    p = cat.plan_focus({"categories": [], "questions": [], "free_text": None, "none": True})
    assert p == {"all": False, "none": True, "categories": [], "questions": [], "free_text": None, "routed": [], "unmatched": False, "asks": []}
    for focus in (None, {}, {"categories": []}, {"categories": [], "questions": []}, {"none": False}):
        q = cat.plan_focus(focus); assert q["all"] is True and q["none"] is False and q["categories"] == list(cat.IDS) and len(q["asks"]) == 12
    assert cat.plan_focus({"categories": ["cat1"]})["none"] is False


def test_none_does_not_survive_a_pick():
    """The request refuses `none` with a pick (the page never sends both); the plan, if it is given both, answers what was picked."""
    p = cat.plan_focus({"categories": ["cat2"], "none": True}); assert p["none"] is False and p["categories"] == ["cat2"]
    qid = next(iter(cat.SUB_BY_ID)); p = cat.plan_focus({"questions": [qid], "none": True}); assert p["none"] is False and qid in p["questions"]
    p = cat.plan_focus({"free_text": "do the replies get shorter", "none": True}); assert p["none"] is False and p["free_text"]


def test_the_focus_of_the_result_has_none_only_when_no_category_was_picked():
    flags = []; assess = cat.run_assessable_map({})
    assert cat.build_focus(cat.plan_focus({"categories": [], "none": True}), flags, assess)["none"] is True
    assert cat.build_focus(cat.plan_focus({"categories": [], "none": True}), flags, assess)["answers"] == []
    assert "none" not in cat.build_focus(cat.plan_focus(None), flags, assess) and "none" not in cat.build_focus(cat.plan_focus({"categories": ["cat1"]}), flags, assess)


def test_the_api_refuses_none_with_a_pick_and_none_with_nothing_else_to_read(client):
    up = client.post("/api/demo").json()["upload_id"]
    r = client.post("/api/analyse", json=analyse_body(up, focus={"categories": ["cat1"], "questions": [], "none": True})); assert r.status_code == 422
    r = client.post("/api/analyse", json=analyse_body(up, focus={"categories": [], "questions": [], "free_text": "x", "none": True})); assert r.status_code == 422
    r = client.post("/api/analyse", json=analyse_body(up, focus={"categories": [], "questions": [], "none": True}))
    assert r.status_code == 422 and r.json()["code"] == "nothing_to_read" and "Pick at least one" in r.json()["message"]
    r = client.post("/api/analyse", json=analyse_body(up, focus={"categories": [], "questions": [], "none": True}, tracks=["empathy"])); assert r.status_code == 200, r.text
    wait_job(client, r.json()["job_id"])


def test_the_word_rules_with_none_give_the_tracks_and_no_category(client):
    up = client.post("/api/demo").json()["upload_id"]
    r = client.post("/api/analyse", json=analyse_body(up, focus={"categories": [], "questions": [], "none": True}, tracks=["empathy", "conflict"])); assert r.status_code == 200
    res = wait_job(client, r.json()["job_id"])["result"]
    assert res["focus"]["none"] is True and res["focus"]["categories"] == [] and res["focus"]["answers"] == []
    assert res["flags"] == [] and res["hints"] == [] and res["patterns"] == [] and res["pattern_map"] == [] and res["candidates"]["flags"] == [] and res["candidates"]["patterns"] == []
    assert [t["key"] for t in res["tracks"]] == ["conflict", "empathy"] and res["tracks_read"]["by"] == "rules"
    assert res["summary"]["notes"][0] == NOTE and all(l["count"] == 0 for l in res["levels"]) and res["summary"]["hints"]["shown"] == 0 and res["summary"]["patterns"]["found"] == 0


def test_the_danger_screen_still_counts_when_no_category_is_read():
    """Set aside is about danger, not about a category: a message with clear words about harm is still counted, still not shown and still not sent."""
    rows = [("Sam", "You never listen to me.")] * 5 + [("Alex", "I will kill you, you will regret it tonight.")] + [("Sam", "Okay.")] * 20
    def go(none):
        model = PretendModel(tracks=reads_as_entries(RULES)); req = request(["conflict"]); req["focus"] = {"categories": [], "questions": [], "none": True} if none else None
        req["focus_plan"] = cat.plan_focus(req["focus"]); return pipeline.run(chat(rows), req, model, None, None, None), model
    with_none, model = go(True); without, _ = go(False)
    assert with_none["summary"]["messages_handoff"] == without["summary"]["messages_handoff"] >= 1
    assert "kill you" not in "\n".join(model.users["tracks"]) and "[message withheld]" in "\n".join(model.users["tracks"])
    assert any("words about danger or hurting someone" in n and "set it aside" in n for n in with_none["summary"]["notes"])          # the note about danger is there as ever


# ---- a run with an AI engine ----------------------------------------------------------------------------------------------------------------------------------------------------------

def test_with_none_the_ai_is_given_only_the_tracks_to_read():
    model = PretendModel(tracks=reads_as_entries(RULES)); res = run(model, ["empathy"])
    assert model.users["empathy"] and not model.users["tracks"] and not model.users["reading"] and not model.users["hints"] and not model.users["patterns"] and not model.users["check"] and not model.users["polish"]          # Empathy alone: only its own pass
    assert model.calls == len(model.users["empathy"]) == 2
    assert res["flags"] == [] and res["hints"] == [] and res["patterns"] == [] and res["focus"]["none"] is True and res["stage"] == "final"
    assert res["tracks_read"]["by"] == "ai" and res["tracks"][0]["source"] == "ai" and res["summary"]["notes"][0] == NOTE
    assert res["summary"]["engine_used"]["llm_read"] == 0                                              # the AI read no message for a category


def test_the_other_notes_do_not_talk_about_a_reading_that_did_not_happen():
    res = run(PretendModel(tracks=reads_as_entries(RULES)), ["empathy"])
    said = " ".join(res["summary"]["notes"])
    for old in ("The AI did not read any messages", "The AI second look", "These are hints from the AI", "Patterns describe", "Screening:", "Level 2 Balanced", "word rules only"):
        assert old not in said, old


def test_a_run_with_a_category_is_what_it_was():
    model = PretendModel(tracks=reads_as_entries(RULES)); res = run(model, ["empathy"], none=False)
    assert model.users["reading"] and model.users["empathy"] and "none" not in res["focus"] and res["focus"]["all"] is True and len(res["focus"]["answers"]) == 12
    assert NOTE not in res["summary"]["notes"]


def test_the_stored_estimate_of_a_run_with_none_is_the_tracks_pass_only():
    full = estimate.seconds(350, "claude_cli", "haiku", "screening", None, 2)
    only = estimate.seconds(350, "claude_cli", "haiku", "screening", None, 2, categories=False)
    assert only < full and only == pytest.approx(estimate.FIXED_S + estimate.PER_MESSAGE_S * 350 + estimate.track_calls(350, "claude_cli", 2) * estimate.track_call_seconds("claude_cli", "haiku") / 3 * estimate.OVERHEAD)
    assert estimate.seconds(350, "claude_cli", "haiku", "screening", None, 2, categories=True) == full
    assert estimate.seconds(350, "rules", None, "screening", None, 2, categories=False) == estimate.seconds(350, "rules", None, "screening", None, 2)


# ---- the words ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_server_and_the_page_say_the_same_sentence():
    assert pipeline.NO_CATEGORY_NOTE == NOTE
    page = (APP / "web" / "js" / "wording.js").read_text()
    assert re.search(r"export const NO_CATEGORY_NOTE = '" + re.escape(NOTE) + "';", page)


def test_ask_felixa_says_that_no_category_was_read_and_does_not_call_it_not_detected():
    res = run(PretendModel(tracks=reads_as_entries(RULES)), ["empathy"])
    assert chat_mod._no_category(res) is True
    assert chat_mod._summary_text(res).startswith("No category was picked, so none was looked for.")
    assert chat_topics.no_flags_answer(res) == chat_topics.NO_CATEGORY_REPLY and chat_topics.NO_CATEGORY_REPLY.startswith(NOTE)
    assert chat_mod._first_look(res)[0] == chat_topics.NO_CATEGORY_REPLY
    assert "not detected" not in chat_mod._category_answer(res, "cat1") and "not looked for" in chat_mod._category_answer(res, "cat1")
    full = run(PretendModel(tracks=reads_as_entries(RULES)), ["empathy"], none=False)
    assert chat_mod._no_category(full) is False and "not detected for this question" in chat_mod._category_answer(full, "cat1")


# ---- "not detected" -----------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_category_that_was_read_and_had_nothing_says_not_detected():
    res = run(PretendModel(tracks=reads_as_entries(RULES)), ["empathy"], none=False)
    nothing = [a for a in res["focus"]["answers"] if a["state"] == "nothing_reached_threshold"]
    assert nothing and all(a["summary"].startswith("Not detected for this question at your Sensitivity.") and "does not mean all is well" in a["summary"] for a in nothing)
    assert not re.search(r"strong enough", " ".join(a["summary"] for a in res["focus"]["answers"]), re.I)


def test_no_text_of_the_app_says_nothing_strong_enough_any_more():
    hits = []
    for path in list((APP / "server" / "ptb_app").glob("*.py")) + list((APP / "web" / "js").glob("*.js")) + list((APP / "web" / "mock").glob("*.json")) + [APP / "web" / "index.html"]:          # (the fake server's results too)
        for n, line in enumerate(path.read_text().splitlines(), 1):
            code = line.split("#", 1)[0] if path.suffix == ".py" else line.split("//", 1)[0]          # a comment may say what the old text was
            if re.search(r"strong enough to show|nothing strong enough", code, re.I): hits.append(f"{path.name}:{n}")
    assert not hits, hits
