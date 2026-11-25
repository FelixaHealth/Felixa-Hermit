"""The second round of the no-category run (the independent review of 2026-11-02): what a run with no category says and does in the places the first round did not look at. The progress line and the seconds left, a dead AI,
the Tracks that the word rules count (the same with or without a category), the big picture that is not written, what Ask Felixa knows about such a result (ready-made replies and what an AI is given), the words of
"not detected" next to a flag that is only less usual for the context, and the sentences of the run that must stay short and plain. No real model, no network."""
import re
from pathlib import Path

import pytest
from conftest import analyse_body, wait_job

from aifakes import PretendModel
from test_tracks_ai import ROWS, CHAT, chat, request, reads_as_entries, api_chat, RULES
from ptb_app import big_picture, callers, categories as cat, chat as chat_mod, chat_topics, config, estimate, pipeline, tracks
from ptb_app.callers import LlmError

NONE = {"categories": [], "questions": [], "free_text": None, "none": True}


def run(model, tracks_wanted, none=True, partial=None, progress=None, meter=None, rows=ROWS, **kw):
    req = request(tracks_wanted, **kw); req["focus"] = dict(NONE) if none else None; req["focus_plan"] = cat.plan_focus(req["focus"])
    return pipeline.run(chat(rows), req, model, progress, partial, meter)


def result_of_none_run():
    return run(PretendModel(tracks=reads_as_entries(RULES)), ["empathy"])


# ---- the progress line and the seconds left -----------------------------------------------------------------------------------------------------------------------------------------

def test_a_run_with_no_category_never_says_it_looks_for_patterns_or_reads_with_the_ai():
    labels: list[tuple[str, int, int]] = []; meters: list[tuple[int, int | None]] = []
    run(PretendModel(tracks=reads_as_entries(RULES)), ["conflict", "empathy"], partial=lambda first: None, progress=lambda s, d, t: labels.append((s, d, t)), meter=lambda p, left: meters.append((p, left)))
    said = [s for s, _d, _t in labels]
    assert "Reading for Tracks" in said and "Looking for patterns" not in said and "Looking for named patterns" not in said and "Reading with the AI" not in said and "Naming patterns" not in said
    assert said[0] == "Choosing the messages" and set(said[said.index("Reading for Tracks"):]) <= {"Reading for Tracks", "Writing the result"}        # the first words of the AI phase are about the Tracks, and only the Tracks follow
    timed = [(p, left) for p, left in meters if isinstance(left, int)]
    assert timed and timed[0][0] == 5 and timed[0][1] > 0                                                              # the seconds left come with the first word of the AI phase (the first look has none yet)
    assert all(left <= timed[0][1] for _p, left in timed[1:])                                                          # and no big picture or check is counted after the Tracks


def test_a_run_with_a_category_still_starts_with_the_reading():
    labels: list[str] = []
    run(PretendModel(tracks=reads_as_entries(RULES)), ["conflict"], none=False, partial=lambda first: None, progress=lambda s, d, t: labels.append(s))
    assert "Looking for patterns" in labels and "Reading with the AI" in labels


# ---- a dead AI ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_dead_ai_ends_a_run_with_no_category_in_the_plain_error_like_any_other_run():
    for code in ("claude_cli_login", "claude_cli_limit"):
        model = PretendModel(fail={"tracks": LlmError(code), "empathy": LlmError(code)})          # both passes: Empathy has its own
        with pytest.raises(pipeline.AnalysisError) as e: run(model, ["conflict", "empathy"])
        assert e.value.code == code, code


def test_a_window_that_could_not_be_read_in_a_run_with_no_category_is_not_an_error_while_another_worked():
    model = PretendModel(tracks=reads_as_entries(RULES)); res = run(model, ["conflict"])
    assert res["tracks_read"]["by"] == "ai" and res["tracks_read"]["windows_failed"] == 0


# ---- the Tracks that the word rules count --------------------------------------------------------------------------------------------------------------------------------------------

def test_the_word_rules_give_the_same_tracks_with_no_category_as_with_all_of_them(client):
    up = client.post("/api/demo").json()["upload_id"]; keys = ["conflict", "escalation", "empathy", "moral", "passive"]
    def tracks_of(**kw):
        r = client.post("/api/analyse", json=analyse_body(up, tracks=keys, **kw)); assert r.status_code == 200, r.text
        return wait_job(client, r.json()["job_id"])["result"]
    every = tracks_of(); nothing = tracks_of(focus=dict(NONE)); one = tracks_of(focus={"categories": ["cat1"], "questions": []})
    assert nothing["tracks"] == every["tracks"] == one["tracks"]                                                       # the engine's own flags count for the word rules, whatever the cards are
    assert nothing["tracks_read"] == every["tracks_read"] and any(t["engine_hits"] for t in every["tracks"])           # (and the chat does have engine flags to count: the check is not vacuous)
    assert nothing["flags"] == [] and every["flags"]


# ---- what the result carries ------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_result_with_no_category_has_no_big_picture_no_level_numbers_and_no_ai_reading_numbers():
    res = result_of_none_run()
    assert res["big_picture"] is None and res["candidates"]["big_picture"] == {} and res["candidates"]["pattern_map"] == [] and res["candidates"]["hints"] == []
    assert res["summary"]["ai_read"] is None                                                                          # nothing was read for a category: the numbers of the Tracks are in tracks_read
    assert res["tracks_read"]["by"] == "ai" and res["tracks_read"]["read"] > 0
    blob = repr(res["summary"]["notes"])
    assert "patterns between people" not in blob and "were not checked" not in blob and "not read for patterns" not in blob and "Patterns describe" not in blob


def test_a_result_with_no_category_keeps_the_keep_in_mind_lines_that_are_true_for_it():
    res = result_of_none_run()
    assert res["principles"] and not any(re.search(r"\bflag|strength|pattern", p, re.I) for p in res["principles"])


def test_the_changes_line_of_a_run_with_no_category_does_not_say_the_first_results_were_kept():
    got = []
    res = run(PretendModel(tracks=reads_as_entries(RULES)), ["empathy"], partial=got.append)
    assert got and res["changes"]["text"] == "No category was read, so the AI changed no flag, hint or pattern."


# ---- Ask Felixa ------------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("question", ["Were there any hints?", "What patterns were found?", "What is the big picture?", "Which question should I ask?", "Should I move the meter up?", "Which depth did this run use?",
                                      "What level am I at?", "Why was the top pattern flagged?", "What is the strongest finding?", "What should I look at first?", "Explain my results"])
def test_every_ready_made_answer_about_a_result_with_no_category_says_that_no_category_was_looked_for(question):
    reply, ideas, _settings = chat_mod.template_reply(question, result_of_none_run(), None)
    assert "No category was picked" in reply, (question, reply)
    assert not re.search(r"Level 2|Balanced|move the meter|Screening|nothing was shown|no flag was raised", reply, re.I), (question, reply)
    assert ideas and not [i for i in ideas if re.search(r"flagged|strength|top pattern", i, re.I)], (question, ideas)


def test_is_it_safe_after_a_run_with_no_category_does_not_talk_about_a_level():
    reply = chat_topics.safe_answer(result_of_none_run())
    assert reply.startswith("Felixa cannot say if a chat is safe or healthy.") and chat_topics.NO_CATEGORY_REPLY in reply and "Level" not in reply and "Nothing was shown" not in reply


def test_an_ai_is_told_that_no_category_was_looked_for_and_is_given_no_big_picture_meter_or_strength():
    res = result_of_none_run(); ctx = chat_mod.result_context(res, None, False)["result"]
    assert ctx["questions"] == [] and ctx["no_category_was_looked_for"] is True
    assert not ({"big_picture", "meter", "strength"} & set(ctx)) and ctx["flags"] == [] and ctx["hints"] == [] and ctx["patterns"] == []
    assert "no_category_was_looked_for" in chat_mod.SYSTEM
    full = chat_mod.result_context(pipeline.run(chat(ROWS), request(["empathy"]), PretendModel(tracks=reads_as_entries(RULES)), None, None, None), None, False)["result"]
    assert "no_category_was_looked_for" not in full and {"big_picture", "meter", "strength"} <= set(full)               # a normal result is given as before


# ---- the request ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_stored_estimate_of_a_job_with_no_category_is_the_tracks_pass_only(client, monkeypatch):
    model = PretendModel(tracks=reads_as_entries(RULES)); monkeypatch.setattr(config, "claude_cli_path", lambda: "/x/claude"); monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: model if key != "rules" else None)
    up = api_chat(client, CHAT); eng = {"key": "claude_cli", "model": "haiku", "mode": "screening", "consent_cloud": True}
    j = wait_job(client, client.post("/api/analyse", json=analyse_body(up, engine=eng, tracks=["conflict", "passive"], focus=dict(NONE))).json()["job_id"])
    assert j["state"] == "done", j
    n = j["result"]["summary"]["messages_in_scope"]
    assert j["estimate_seconds"] == int(round(estimate.seconds(n, "claude_cli", "haiku", "screening", None, 2, categories=False)))
    assert j["estimate_seconds"] < int(round(estimate.seconds(n, "claude_cli", "haiku", "screening", None, 2)))


@pytest.mark.parametrize("focus", [{"categories": ["cat1"], "questions": [], "none": True}, {"categories": [], "questions": [], "free_text": "do replies get shorter", "none": True}])
def test_none_with_a_pick_is_refused_for_that_and_not_for_a_missing_track(client, focus):
    up = client.post("/api/demo").json()["upload_id"]
    r = client.post("/api/analyse", json=analyse_body(up, focus=focus, tracks=["empathy"]))                       # a track IS ticked, so "nothing_to_read" cannot be the reason
    assert r.status_code == 422 and r.json()["code"] != "nothing_to_read", r.text


# ---- the words ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_empty_big_picture_does_not_say_it_looked_when_it_could_not_and_says_at_this_level_when_there_is_more_above():
    names = ["Ana", "Luis"]
    lone = big_picture.build([], ["Ana"], 12, more_above=True, one_speaker="Only one person wrote here.")["paragraph"]
    assert lone.startswith("Only one person wrote here.") and "found no pattern" not in lone and "Not detected" not in lone and "does not mean all is well" in lone
    up = big_picture.build([], names, 12, more_above=True)["paragraph"]
    assert up.startswith("Not detected: we looked at 12 messages and found no pattern at this level.") and up.endswith("Move the meter up to see weaker signs.")
    flat = big_picture.build([], names, 12, more_above=False)["paragraph"]
    assert flat.startswith("Not detected: we looked at 12 messages and found no pattern.") and "at this level" not in flat
    assert big_picture.build([], names, 12)["paragraph"].startswith("Not detected: we looked at 12 messages and found no pattern.")          # not known: as before


def test_a_flag_that_is_only_less_usual_for_the_context_is_not_just_not_detected():
    pool = {b: True for b in cat.behaviours_of("cat1")}
    flag = {"categories": ["cat1"], "in_context": False, "key": "f1", "behaviour": {"id": "A03", "name": "x"}, "risk": {"value": 3, "level": 3, "level_name": "Moderate"}, "actor": "P1", "target": "P2", "occurrences": 2}
    a = cat.answer_for({"category_id": "cat1", "question": "q?", "question_id": None, "behaviours": None}, [flag], pool)
    assert a["state"] == "nothing_reached_threshold" and a["summary"].startswith("Not detected for this question in your context at your Sensitivity.") and "listed apart" in a["summary"]
    b = cat.answer_for({"category_id": "cat1", "question": "q?", "question_id": None, "behaviours": None}, [], pool)
    assert b["summary"].startswith("Not detected for this question at your Sensitivity.") and "in your context" not in b["summary"]


# ---- short and plain sentences (the 30 words of the owner's rule) ---------------------------------------------------------------------------------------------------------------------

def test_the_new_sentences_of_the_run_with_no_category_are_short_and_plain():
    from test_plain_language import check
    res = result_of_none_run()
    items = [("NO_CATEGORY_REPLY", chat_topics.NO_CATEGORY_REPLY), ("NO_CATEGORY_NOTE", pipeline.NO_CATEGORY_NOTE), ("NONE_AI", tracks.NONE_AI), ("NONE_RULES", tracks.NONE_RULES), ("changes", res["changes"]["text"] if "changes" in res else "")]
    items += [("notes", n) for n in res["summary"]["notes"]] + [("tracks_note", res["tracks_note"])] + [(f"say.{k}.{d}", s) for k, d in tracks._SAY.items() for s in d.values()]
    items += [("principles", p) for p in res["principles"]] + [("big_picture", big_picture.build([], ["Ana"], 12, more_above=True, one_speaker="Only one person wrote here.")["paragraph"]), ("safe", chat_topics.safe_answer(res))]
    check([(p, t) for p, t in items if t])
