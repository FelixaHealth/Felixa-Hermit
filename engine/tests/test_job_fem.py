"""FEM beside the Core in the app (POST /api/jobs/{id}/fem): experimental, only when asked for, never changes the run or the Core's answer."""
import json
from conftest import wait_job
from test_job_tracks import finished


def test_fem_comes_back_beside_the_core_and_the_run_is_not_changed(client):
    jid = finished(client)
    before = client.get(f"/api/jobs/{jid}").json()["result"]; assert "fem" not in before          # off unless asked for
    r = client.post(f"/api/jobs/{jid}/fem", json={}); assert r.status_code == 200
    j = r.json(); assert set(j) <= {"escalation", "fem", "dem", "times"} and "escalation" in j and "fem" in j
    f = j["fem"]; assert f["engine"] == "felixa_fem" and f["phase"] == 2 and f["status"] in ("read", "not_read") and "limits" in f and f["analytics"]["messages"] > 0
    assert j["escalation"]["summary"]["messages"] == f["analytics"]["messages"]                      # the same messages as the Core read
    assert client.get(f"/api/jobs/{jid}").json()["result"] == before                                 # nothing of the run is touched


def test_the_core_answer_is_the_same_with_or_without_fem(client):
    jid = finished(client)
    a = client.post(f"/api/jobs/{jid}/tracks", json={"tracks": ["escalation"]}).json()["escalation"]
    b = client.post(f"/api/jobs/{jid}/fem", json={}).json()["escalation"]
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_a_missing_run_and_extra_fields_are_refused(client):
    jid = finished(client)
    assert client.post("/api/jobs/nope/fem", json={}).status_code == 404
    assert client.post(f"/api/jobs/{jid}/fem", json={"x": 1}).status_code == 422


def test_the_tracks_endpoint_never_returns_fem(client):
    jid = finished(client)
    assert "fem" not in client.post(f"/api/jobs/{jid}/tracks", json={"tracks": ["escalation"]}).json()


def test_a_failure_in_fem_is_not_read_never_calm(monkeypatch):
    from ptb_app import fem_adapter
    monkeypatch.setattr(fem_adapter, "run", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    r = fem_adapter.run_safe([{"i": 1, "label": "A", "speaker": "A", "text": "hi"}])
    assert r["status"] == "failed" and "not \"calm\"" in r["reason"] and r["events"] == [] and "stage" not in r


# ---------- the AI reader through the endpoint ----------
def _fake_reader(monkeypatch, answer=None, fail=False):
    from ptb_app import callers, fem_reader
    monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen-test:1b", "label": "Qwen test"}])
    seen = {}

    async def read(prepared, model, caller=None, size=30, engine="ollama"):
        seen["model"] = model; seen["n"] = len(prepared)
        if fail: return {"model": model, "windows": 2, "failed_windows": 2, "reasons": ["timeout", "timeout"], "messages_total": len(prepared), "messages_read": 0, "candidates": []}
        return {"model": model, "windows": 1, "failed_windows": 0, "reasons": [], "messages_total": len(prepared), "messages_read": len(prepared), "candidates": answer(prepared) if answer else []}
    monkeypatch.setattr(fem_reader, "read", read); return seen


def test_the_ai_reader_runs_on_the_local_model_and_its_findings_go_through_the_checker(client, monkeypatch):
    jid = finished(client); base = client.post(f"/api/jobs/{jid}/fem", json={}).json()["fem"]
    seen = _fake_reader(monkeypatch, lambda p: [{"n": p[3]["i"], "codes": ["ESC-02"], "intensity": 2, "target": p[2]["label"], "stance": "endorsed", "source": "ai"}, {"n": 99999, "codes": ["ESC-02"], "intensity": 3, "target": "P1", "stance": "endorsed", "source": "ai"}])
    r = client.post(f"/api/jobs/{jid}/fem", json={"reader_model": "qwen-test:1b"}); assert r.status_code == 200
    f = r.json()["fem"]; assert seen["model"] == "qwen-test:1b" and f["reader"]["model"] == "qwen-test:1b" and f["reader"]["messages_read"] == f["reader"]["messages_total"] > 0
    assert any(any(s["source"] == "ai" for s in e["sources"]) for e in f["events"]) and all(e["n"] != 99999 for e in f["events"])          # a finding for a message that does not exist is dropped by the checker
    assert "reader" not in base and f["status"] in ("read", "not_read")


def test_when_no_window_of_the_reader_works_fem_reads_with_the_word_rules_and_says_so(client, monkeypatch):
    jid = finished(client); _fake_reader(monkeypatch, fail=True)
    f = client.post(f"/api/jobs/{jid}/fem", json={"reader_model": "qwen-test:1b"}).json()["fem"]
    assert f["status"] == "read" and f["reader_failed"] is True and any("AI reader did not work" in n for n in f["notes"]) and f["analytics"]["messages"] > 0


def test_the_reader_needs_a_model_that_is_installed_on_this_computer(client, monkeypatch):
    jid = finished(client)
    assert client.post(f"/api/jobs/{jid}/fem", json={"reader_model": "qwen-test:1b"}).status_code == 409          # no Ollama in the tests
    _fake_reader(monkeypatch)
    assert client.post(f"/api/jobs/{jid}/fem", json={"reader_model": "not-installed:7b"}).status_code == 400
    assert client.post(f"/api/jobs/{jid}/fem", json={"reader_model": "bad model!"}).status_code == 422


# ---------- the order-only fallback through the endpoint ----------
def test_the_order_only_switch_reaches_fem_and_is_on_unless_turned_off(client, monkeypatch):
    from ptb_app import fem_adapter
    seen = []
    real = fem_adapter.run_safe
    monkeypatch.setattr(fem_adapter, "run_safe", lambda *a, **k: (seen.append(a[5] if len(a) > 5 else k.get("order_fallback")), real(*a, **k))[1])
    jid = finished(client)
    assert client.post(f"/api/jobs/{jid}/fem", json={}).status_code == 200
    assert client.post(f"/api/jobs/{jid}/fem", json={"order_fallback": False}).status_code == 200
    assert seen == [True, False]
    assert client.post(f"/api/jobs/{jid}/fem", json={"order_fallback": "yes please"}).status_code == 422
