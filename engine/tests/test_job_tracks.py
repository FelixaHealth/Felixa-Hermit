"""Reading the tracks of a run that was not asked for them (POST /api/jobs/{id}/tracks): the Escalation and Empathy pages show results without the track having been ticked."""
from conftest import wait_job


def finished(client, **over):
    up = client.post("/api/demo?chat=sentinel").json()["upload_id"]
    body = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced", "engine": {"key": "rules"}, "context": {"key": "workplace", "areas": []}, **over}
    jid = client.post("/api/analyse", json=body).json()["job_id"]; wait_job(client, jid)
    return jid


def test_the_tracks_come_back_for_a_run_that_had_none_and_the_run_is_not_changed(client):
    jid = finished(client)
    before = client.get(f"/api/jobs/{jid}").json()["result"]; assert "tracks" not in before and "escalation" not in before
    r = client.post(f"/api/jobs/{jid}/tracks", json={"tracks": ["escalation", "empathy"]}); assert r.status_code == 200
    j = r.json()
    assert [t["key"] for t in j["tracks"]] == ["escalation", "empathy"] and all(t["source"] == "rules" for t in j["tracks"])
    assert j["escalation"]["summary"]["messages"] == 100 and j["times"]["n"] and j["tracks_read"]["by"] == "rules" and j["tracks_note"]
    assert client.get(f"/api/jobs/{jid}").json()["result"] == before                                 # the run's own results are not touched


def test_it_reads_the_same_messages_as_the_run(client):
    jid = finished(client, volume={"mode": "last", "n": 20})
    j = client.post(f"/api/jobs/{jid}/tracks", json={"tracks": ["escalation"]}).json()
    assert j["escalation"]["summary"]["messages"] == 20 and j["tracks"][0]["read"] <= 20            # the same volume as the run


def test_a_missing_run_a_bad_name_and_an_empty_list_are_refused(client):
    jid = finished(client)
    assert client.post("/api/jobs/nope/tracks", json={"tracks": ["escalation"]}).status_code == 404
    assert client.post(f"/api/jobs/{jid}/tracks", json={"tracks": []}).status_code == 422
    assert client.post(f"/api/jobs/{jid}/tracks", json={"tracks": ["nonsense"]}).status_code == 422
    assert client.post(f"/api/jobs/{jid}/tracks", json={"tracks": ["escalation"], "x": 1}).status_code == 422        # no extra field is taken


def test_it_is_gone_with_the_upload(client):
    up = client.post("/api/demo?chat=sentinel").json()["upload_id"]
    body = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced", "engine": {"key": "rules"}, "context": {"key": "general", "areas": []}}
    jid = client.post("/api/analyse", json=body).json()["job_id"]; wait_job(client, jid)
    client.delete(f"/api/uploads/{up}")
    r = client.post(f"/api/jobs/{jid}/tracks", json={"tracks": ["escalation"]}); assert r.status_code == 404 and r.json()["code"] == "upload_not_found"
