"""The agreement table (empathy_models): its shape, that every figure is None until the measurement is run, that the figures equal the logs in tests/empathy_ai_sets/results/ once the lead has put them there, that the
numbers about the three AI helpers equal the set they come from, and what the table says in words. Made-up data only; no model."""
from __future__ import annotations
import json, re
from pathlib import Path

import pytest

import empathy_ai_eval as EV
from ptb_app import config, empathy_models as M, empathy_read as R

SETS = Path(__file__).resolve().parent / "empathy_ai_sets"
RESULTS = SETS / "results"


def log_name(engine, model):
    """The log of a model measured on the final set: results/final_<engine>_<model>.log (a colon in the model becomes a dash)."""
    return RESULTS / f"final_{engine}_{model.replace(':', '-')}.log"


def figures(entry):
    return [entry[g][k] for g in M.GROUPS for k in ("found", "right")] + [v[k] for v in entry["tags"].values() for k in ("found", "right")]


# ---- the shape ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_table_has_the_models_measured_for_the_tracks_and_every_entry_has_the_same_shape():
    from ptb_app import tracks_models
    assert set(M.MEASURED) == set(tracks_models.MEASURED)
    for key, e in M.MEASURED.items():
        assert set(e) == {"care", "failure", "distress", "tags"} and all(set(e[g]) == {"found", "right"} for g in M.GROUPS), key
        assert set(e["tags"]) == set(M.TAG_MARKS) and all(set(v) == {"found", "right", "of"} for v in e["tags"].values())


def test_the_tags_listed_on_their_own_are_those_the_helpers_marked_at_least_twenty_times_in_the_final_set():
    marks = {}
    for c in json.loads((SETS / "final.json").read_text())["chats"]:
        for m in c["messages"]:
            for t in m["gold"]: marks[t] = marks.get(t, 0) + 1
    assert M.TAG_MARKS == {t: n for t, n in marks.items() if n >= R.MIN_PER_TAG} and R.MIN_PER_TAG == 20
    assert all(t in R.TAGS for t in M.TAG_MARKS)
    assert all(e["tags"][t]["of"] == n for e in M.MEASURED.values() for t, n in M.TAG_MARKS.items())
    assert "2,800" in M.MEASURED_ON and sum(len(c["messages"]) for c in json.loads((SETS / "final.json").read_text())["chats"]) == 2800


def test_what_is_said_about_the_helpers_is_worked_out_from_the_final_set():
    h = EV.helper_agreement(json.loads((SETS / "final.json").read_text())["chats"])
    assert {g: round(100 * v) for g, v in h.items()} == M.LABELERS and set(M.LABELERS) == set(M.GROUPS) and all(0 <= v <= 100 for v in M.LABELERS.values())


# ---- the figures are the logs' ----------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("engine, model", sorted(M.MEASURED))
def test_every_figure_is_none_until_there_is_a_log_and_then_it_is_the_logs(engine, model):
    e = M.MEASURED[(engine, model)]; path = log_name(engine, model)
    if not path.exists():
        assert all(x is None for x in figures(e)) and not M.measured(e), f"no log {path.name}: every figure must be None (the page says 'not measured yet')"
        return
    got = EV.parse_log(path.read_text())
    assert (got["engine"], got["model"]) == (engine, model) and got["prompt"] == __import__("ptb_app.empathy_ai", fromlist=["x"]).PROMPT_SHA, "the log was made with another prompt or model"
    for g in M.GROUPS: assert e[g] == {"found": got[g]["found"], "right": got[g]["right"]}, g
    assert {t: {"found": v["found"], "right": v["right"], "of": v["of"]} for t, v in got["tags"].items()} == e["tags"]
    assert got["helpers"] == M.LABELERS


def test_no_log_of_a_model_that_is_not_in_the_table():
    names = {log_name(*k).name for k in M.MEASURED}
    assert {p.name for p in RESULTS.glob("final_*.log")} <= names if RESULTS.exists() else True


# ---- what the reading carries -----------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_agreement_of_a_run_lists_the_model_that_read_it_first_and_says_not_measured_yet_where_it_is_none():
    a = M.agreement("claude_cli", "sonnet")
    assert set(a) == {"measured_on", "this_model", "models", "helpers", "note"} and [m["id"] for m in a["models"]] == ["sonnet", "haiku"] and a["models"][0]["label"] == "Sonnet"
    assert M.agreement("claude_cli", "haiku")["models"][0]["id"] == "haiku" and M.agreement("ollama", "qwen2.5:32b")["models"][0]["id"] == "qwen2.5:32b" and [m["id"] for m in M.agreement("ollama", "qwen2.5:7b")["models"]] == ["qwen2.5:32b"]
    if not any(log_name(*k).exists() for k in M.MEASURED):
        assert a["measured_on"] is None and a["this_model"] is None and "Not measured yet." in a["note"]
        assert all(all(x is None for x in figures(m)) for m in a["models"])
    assert a["helpers"] == M.LABELERS and a["helpers"] is not M.LABELERS
    for m in a["models"]: assert set(m) == {"id", "label", "care", "failure", "distress", "tags"} and set(m["care"]) == {"found", "right"}


def test_a_model_that_is_not_in_the_table_has_no_figures_of_its_own_and_the_word_rules_have_no_table():
    a = M.agreement("openai", "gpt-5-mini"); assert a["this_model"] is None and a["models"] == []
    assert M.agreement("anthropic", "claude-sonnet-5-5")["this_model"] is None and M.agreement("rules", None) is None


def test_the_figures_of_a_measured_model_reach_the_agreement_of_a_run(monkeypatch):
    filled = {"care": {"found": 71, "right": 80}, "failure": {"found": 50, "right": 60}, "distress": {"found": 90, "right": 85}, "tags": {"support": {"found": 80, "right": 70, "of": 132}}}
    monkeypatch.setitem(M.MEASURED, ("claude_cli", "sonnet"), filled); monkeypatch.setitem(M.MEASURED, ("claude_cli", "haiku"), M._empty_entry())          # whatever the logs hold, haiku is "not measured" here
    a = M.agreement("claude_cli", "sonnet")
    assert a["measured_on"] == M.MEASURED_ON and a["this_model"]["care"] == {"found": 71, "right": 80} and a["this_model"]["tags"]["support"]["of"] == 132 and a["models"][0]["id"] == "sonnet" and "Not measured yet" not in a["note"]
    assert M.agreement("claude_cli", "haiku")["this_model"] is None and M.agreement("claude_cli", "haiku")["models"][0]["id"] == "haiku"        # haiku is still not measured; sonnet is listed after it


def test_the_wording_of_the_note_is_plain_and_never_says_accuracy_or_verdict():
    for text in (M.NOTE, M.NOT_MEASURED, M.MEASURED_ON):
        assert not re.search(r"accura|verdict|diagnos|kappa|recall|precision|held-out|threshold|\bF1\b", text, re.I), text
        for sentence in re.split(r"(?<=[.!?])\s+", text): assert len(sentence.split()) <= 30, sentence
    assert "agreement with three AI helpers" in M.NOTE and "No person marked" in M.NOTE and "made-up" in M.NOTE and "Found" in M.NOTE and "Right" in M.NOTE and "three AI helpers" in M.MEASURED_ON


def test_the_labels_of_the_models_are_the_ones_the_page_shows_elsewhere():
    for (engine, model) in M.MEASURED:
        assert M.agreement(engine, model)["models"][0]["label"] == config.model_label(engine, model)
