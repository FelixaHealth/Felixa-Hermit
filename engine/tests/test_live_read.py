"""POST /api/live/read: the live Radar's word-rule reading of the lines heard so far (no AI, no upload, no job)."""
from conftest import *            # noqa: F401,F403

LINES = ["Can we go over the plan", "Sure, what time", "Ugh, whatever.", "Excuse me? You never tell anyone", "You are such a stupid idiot", "Shut up, you useless loser"]


def ask(client, engine="hermit", lines=LINES):
    msgs = [{"who": f"Speaker {i % 2 + 1}", "text": t, "t": 1790000000 + 6 * i} for i, t in enumerate(lines)]
    return client.post("/api/live/read", json={"engine": engine, "messages": msgs})


def test_the_escalation_model_reads_the_lines_and_nothing_is_stored(client):
    from ptb_app.store import store
    before = (len(store._uploads), len(store._jobs))
    r = ask(client); assert r.status_code == 200, r.text
    res = r.json()["result"]
    assert res["fem"]["status"] == "read" and res["safety"] and res["conflict"]
    assert max(b["stage"] for e in res["fem"]["exchange_results"] for b in e["loud"]["by_message"]) >= 2
    assert (len(store._uploads), len(store._jobs)) == before


def test_phantom_reads_them_by_word_rules(client, monkeypatch):
    monkeypatch.setenv("HERMIT_PHANTOM", "1")
    r = ask(client, "phantom"); assert r.status_code == 200, r.text
    got = r.json()["phantom"]
    assert got["status"] == "complete" and got["flags"]["total_high"] >= 1 and "pages" not in got


def test_an_empty_or_oversized_request_is_refused(client):
    assert ask(client, lines=[]).status_code >= 400
    assert ask(client, lines=["x"] * 121).status_code >= 400


def test_the_sensitivity_is_one_of_the_four(client):
    msgs = [{"who": "A", "text": "You are such a stupid idiot", "t": 1790000000}]
    for level in ("careful", "very_sensitive"):
        assert client.post("/api/live/read", json={"engine": "hermit", "messages": msgs, "sensitivity": level}).status_code == 200
    assert client.post("/api/live/read", json={"engine": "hermit", "messages": msgs, "sensitivity": "anything"}).status_code >= 400
