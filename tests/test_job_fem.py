"""FEM beside the Core in the app (POST /api/jobs/{id}/fem): experimental, only when asked for, never changes the run or the Core's answer."""
import json
from conftest import wait_job
from test_job_tracks import finished


def test_fem_comes_back_beside_the_core_and_the_run_is_not_changed(client):
    jid = finished(client)
    before = client.get(f"/api/jobs/{jid}").json()["result"]; assert "fem" not in before          # off unless asked for
    r = client.post(f"/api/jobs/{jid}/fem", json={}); assert r.status_code == 200
    j = r.json(); assert set(j) <= {"escalation", "fem", "times"} and "escalation" in j and "fem" in j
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
