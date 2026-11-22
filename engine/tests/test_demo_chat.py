"""The demo table of 100 messages from 20 people (a made-up cybersecurity firm): it is there to try every part of the page, so it must hold what the page shows: flags, patterns, all five tracks and one message for the hand-off."""
from conftest import wait_job

TRACKS = ["conflict", "escalation", "empathy", "moral", "passive"]


def test_default_demo_is_unchanged(client):
    j = client.post("/api/demo").json()
    assert 36 <= j["messages"] <= 44 and len(j["participants"]) == 3


def test_sentinel_demo_shape(client):
    r = client.post("/api/demo?chat=sentinel"); assert r.status_code == 200
    j = r.json()
    assert j["messages"] == 100 and len(j["participants"]) == 20 and j["has_times"] is True and j["first_at"] < j["last_at"]


def test_sentinel_demo_shows_flags_patterns_and_every_track(client):
    up = client.post("/api/demo?chat=sentinel").json()["upload_id"]
    body = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": {"key": "rules"}, "context": {"key": "workplace", "areas": []}, "tracks": TRACKS}
    job = client.post("/api/analyse", json=body).json()["job_id"]
    j = wait_job(client, job); assert j["state"] == "done"
    R = j["result"]
    assert len(R["flags"]) >= 10 and len(R["patterns"]) >= 3
    hits = {t["key"]: sum(x["hits"] for x in t["series"]) for t in R["tracks"]}
    assert set(hits) == set(TRACKS) and all(n >= 4 for n in hits.values()), hits
    assert R["summary"].get("messages_handoff", 0) >= 1                      # one message sets the hand-off screen going


def test_escalation_comes_with_its_strength_and_the_time_of_every_message(client):
    """The Escalation page: `heat` splits the marked messages into yellow (strong wording) and red (very strong), and the result carries when each message was written."""
    up = client.post("/api/demo?chat=sentinel").json()["upload_id"]
    body = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": {"key": "rules"}, "context": {"key": "workplace", "areas": []}, "tracks": ["escalation", "conflict"]}
    R = wait_job(client, client.post("/api/analyse", json=body).json()["job_id"])["result"]
    esc = next(t for t in R["tracks"] if t["key"] == "escalation"); other = next(t for t in R["tracks"] if t["key"] == "conflict")
    assert "heat" not in other                                                                      # only Escalation has a strength for each message
    y, r = esc["heat"]["yellow"], esc["heat"]["red"]
    assert sorted(y + r) == esc["marked"] and not set(y) & set(r) and len(r) >= 1 and len(y) >= 1
    T = R["times"]
    assert T["base"] and len(T["n"]) == len(T["s"]) >= 90 and T["s"] == sorted(T["s"]) and T["s"][0] == 0 and T["n"] == sorted(T["n"])
    assert set(esc["marked"]) <= set(T["n"])                                                        # every marked message has a time


def test_no_times_when_no_track_is_picked(client):
    up = client.post("/api/demo?chat=sentinel").json()["upload_id"]
    body = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced", "engine": {"key": "rules"}, "context": {"key": "general", "areas": []}}
    R = wait_job(client, client.post("/api/analyse", json=body).json()["job_id"])["result"]
    assert "times" not in R and "tracks" not in R
