"""engine.family: "hermit" (the default) is the run as it always was; "phantom" and "both" add the Phantom engine (the sealed copy in engine/phantom/, run by engine/phantom_bridge/) through Hermit's own reader.
The model is Phantom's keyword stand-in, so the numbers mean nothing: these tests check the plumbing and that Hermit's own result stays as it was."""
import asyncio
import json
import sys
from pathlib import Path

import httpx
import pytest

from conftest import wait_job
from ptb_app import callers, config, parsing, phantom_family, pipeline
from test_phantom_bridge import fake_model  # noqa: F401  (a fixture)

pytest.importorskip("reportlab"); pytest.importorskip("jinja2")                       # what the Phantom worker needs (engine/phantom/requirements.txt)

SAMPLE = Path(pipeline.__file__).parent / "sample_chat.txt"
ENGINE = Path(__file__).resolve().parent.parent


def messages():
    p = parsing.parse(SAMPLE.read_bytes(), "s.txt")
    return [dict(m, n=i) for i, m in enumerate(p.messages, 1)]


def request(**engine):
    return dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="careful", engine={"key": "rules", **engine}, context={"key": "general", "areas": []})


def steady(result):
    """A result without what changes from run to run (timings)."""
    r = json.loads(json.dumps(result, default=str))
    r.get("summary", {}).pop("speed", None); r.pop("speed", None)
    return r


def test_no_family_and_hermit_give_the_same_result_as_before():
    plain = pipeline.run(messages(), request())
    assert steady(plain) == steady(pipeline.run(messages(), request(family="hermit"))) == steady(pipeline._run_hermit(messages(), request()))
    assert "phantom" not in plain and "family" not in plain


def test_both_keeps_hermits_result_and_adds_phantoms():
    base = pipeline.run(messages(), request())
    out = pipeline.run(messages(), request(family="both"))
    assert out["family"] == "both" and out["phantom"]["status"] in ("complete", "failed") and out["phantom"]["reader"] == "word_rules"
    assert steady({k: v for k, v in out.items() if k not in ("phantom", "family")}) == steady(base)           # Hermit's own fields are untouched
    assert out["phantom"]["read"] + out["phantom"]["set_aside"] == base["summary"]["messages_in_scope"]


def test_phantom_alone_reads_with_hermits_reader_and_runs_no_hermit_ai(fake_model):
    seen = []

    async def caller(system, user, model, schema):
        seen.append(model)
        return fake_model(system, user, model=model, schema=schema)[0], {"model": "fake"}
    out = pipeline.run(messages(), request(key="ollama", model="some-model", family="phantom"), caller)
    assert out["family"] == "phantom" and out["phantom"]["status"] == "complete" and out["phantom"]["reader"] == "ollama"
    assert out["phantom"]["measures"]["health"]["score"] is not None and out["phantom"]["vibe"]["status"] == "ok"
    assert set(seen) == {"some-model"} and {"rating", "tracks", "guidance", "vibe"} <= set(fake_model.fake.kinds())      # every Phantom model call went through Hermit's caller
    assert out["summary"]["messages_in_scope"] > 0                                                      # the word-rule shell Master reads


def test_messages_set_aside_by_the_hand_off_screen_are_never_given_to_phantom():
    units, set_aside = phantom_family.units_of(messages(), request())
    assert set_aside == 1 and len(units) == len(messages()) - 1                                        # the sample has one hand-off message (see test_engine_equivalence), and it is not given to Phantom
    assert all(u["sender"].startswith("P") for u in units)                                                # run-local labels, never the names in the chat
    names = {m["who"] for m in messages()}
    assert not (names & {u["sender"] for u in units})


def test_when_phantom_fails_the_hermit_result_is_kept(monkeypatch):
    def broken(req, all_msgs, caller, say): raise pipeline.AnalysisError("phantom_failed", "Phantom stopped.")
    monkeypatch.setattr(phantom_family, "read", broken)
    out = pipeline.run(messages(), request(family="both"))
    assert out["phantom"] == {"version": phantom_family.VERSION, "status": "failed", "message": "Phantom stopped.", "code": "phantom_failed"} and out["summary"]["messages_in_scope"] > 0


def test_a_computer_without_the_phantom_folders_says_so(monkeypatch, tmp_path):
    monkeypatch.setattr(phantom_family, "ENGINE_DIR", tmp_path)
    with pytest.raises(pipeline.AnalysisError) as e: pipeline.run(messages(), request(family="phantom"))
    assert e.value.code == "phantom_missing"


def test_the_route_refuses_phantom_until_it_is_switched_on(client, monkeypatch):
    up = client.post("/api/demo?chat=gaming").json()
    body = {"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": {"key": "rules", "family": "phantom"}, "context": {"key": "general", "areas": []}}
    monkeypatch.delenv("HERMIT_PHANTOM", raising=False)
    r = client.post("/api/analyse", json=body); assert r.status_code == 400 and "phantom_off" in r.text
    assert client.post("/api/analyse", json={**body, "engine": {"key": "rules", "family": "nonsense"}}).status_code == 422
    monkeypatch.setenv("HERMIT_PHANTOM", "1")
    r = client.post("/api/analyse", json={**body, "engine": {"key": "rules", "family": "both"}}); assert r.status_code == 200
    job = r.json()["job_id"]; wait_job(client, job)
    res = client.get(f"/api/jobs/{job}").json()
    assert res["state"] == "done" and res["result"]["family"] == "both" and "phantom" in res["result"]


def test_the_commit_named_in_the_code_is_the_one_in_the_source_note():
    assert f"`{phantom_family.SOURCE_COMMIT}" in (ENGINE / "PHANTOM_SOURCE.md").read_text(encoding="utf-8")


def test_the_engine_says_which_families_it_can_run(client, monkeypatch):
    monkeypatch.delenv("HERMIT_PHANTOM", raising=False)
    assert client.get("/api/options").json()["families"] == ["hermit"] and not phantom_family.available()
    monkeypatch.setenv("HERMIT_PHANTOM", "1")
    assert client.get("/api/options").json()["families"] == ["hermit", "phantom"] and phantom_family.available()


def test_phantom_is_not_available_without_its_folders(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMIT_PHANTOM", "1"); monkeypatch.setattr(phantom_family, "ENGINE_DIR", tmp_path)
    assert not phantom_family.available()


def test_hermits_sensitivity_sets_phantoms_sensitivity(monkeypatch):
    """One control for the client: Hermit's four levels map onto Phantom's three."""
    bridge = phantom_family._bridge(); seen = []
    monkeypatch.setattr(bridge, "run_phantom", lambda units, call, **kw: seen.append(kw["sensitivity"]) or {"status": "complete", "message": "", "metrics": {}})
    for level in ("careful", "balanced", "sensitive", "very_sensitive"):
        phantom_family.read({**request(), "sensitivity": level}, messages(), None, lambda *a: None)
    assert seen == ["low", "medium", "medium", "high"]


def test_the_local_model_must_follow_phantoms_template_only_during_a_phantom_reading(monkeypatch):
    """Without the template a small model leaves ratings out and the whole Community side stays empty; Hermit's own reading is asked as before."""
    seen = []

    def answer(req):
        seen.append(json.loads(req.content)); return httpx.Response(200, json={"message": {"content": "{\"a\": 1}"}, "done_reason": "stop"})
    monkeypatch.setattr(callers, "_TRANSPORT", httpx.MockTransport(answer))
    caller, schema = callers.OllamaCaller(), {"type": "object"}
    bridge = phantom_family._bridge()

    def run_phantom(units, call, **kw):
        call("rate these", "[]", schema=schema)
        return {"status": "complete", "message": "The model gave an incomplete or invalid rating.", "metrics": []}
    monkeypatch.setattr(bridge, "run_phantom", run_phantom)
    got = phantom_family.read(request(key="ollama", model="m"), messages(), caller, lambda *a: None)
    asyncio.run(caller("hermit", "text", "m", schema))                                  # Hermit, afterwards, with the same caller
    assert [(p["format"], p["options"]["num_predict"]) for p in seen] == [(schema, 2600), ("json", 700)]
    assert got["status"] == "failed" and "rating" in got["message"]                     # no scores: never reported as a finished reading
