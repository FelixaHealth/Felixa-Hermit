"""Live Source: a sender pushes messages with a key; the text stays in memory, people become Person A, B, C."""
import json, time
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PTB_DATA_DIR", str(tmp_path / "data"))
    from ptb_app import ingest, main
    ingest.clear()
    yield TestClient(main.create_app())
    ingest.clear()


def now_iso(offset=0):
    return datetime.fromtimestamp(time.time() + offset, timezone.utc).isoformat()


def msg(person="p_aaa", text="hello there", channel="channel-1", offset=0, **extra):
    return {"channel": channel, "person": person, "text": text, "sent_at": now_iso(offset), **extra}


def make(client, **kw):
    r = client.post("/api/sources", json={"label": "Game server", **kw}); assert r.status_code == 200, r.text
    return r.json()


def push(client, key, body, **kw):
    return client.post("/api/ingest", json=body, headers={"Authorization": f"Bearer {key}"}, **kw)


def test_key_is_shown_once_and_only_its_hash_is_kept(client, tmp_path):
    s = make(client)
    assert s["key"].startswith("rk_live_")
    assert s["key"] not in json.dumps(client.get("/api/sources").json())
    disk = (tmp_path / "data" / "live_sources.json").read_text()
    assert s["key"] not in disk and "key_sha256" in disk


def test_messages_get_person_labels_in_order(client):
    from ptb_app import ingest
    s = make(client)
    r = push(client, s["key"], {"messages": [msg("p_x", "one"), msg("p_y", "two"), msg("p_x", "three")]})
    assert r.status_code == 200 and r.json()["accepted"] == 3 and r.json()["people"] == 2
    snap = ingest.snapshot(s["id"])
    assert [m["who"] for m in snap] == ["Person A", "Person B", "Person A"]
    assert "p_x" not in json.dumps(snap)


def test_a_single_message_body_is_accepted(client):
    s = make(client)
    assert push(client, s["key"], msg()).json()["accepted"] == 1


def test_wrong_missing_and_revoked_keys_are_401_alike(client):
    s = make(client)
    assert client.post("/api/ingest", json=msg()).status_code == 401
    assert push(client, "rk_live_wrong", msg()).status_code == 401
    assert push(client, "nonsense", msg()).status_code == 401
    assert client.delete(f"/api/sources/{s['id']}").status_code == 200
    r = push(client, s["key"], msg()); assert r.status_code == 401
    assert client.delete(f"/api/sources/{s['id']}").status_code == 404


def test_listing_never_shows_a_message(client):
    s = make(client); push(client, s["key"], msg(text="a secret sentence"))
    body = json.dumps(client.get("/api/sources").json())
    assert "a secret sentence" not in body
    one = client.get("/api/sources").json()["sources"][0]
    assert one["messages_in_window"] == 1 and one["channels"] == ["channel-1"] and one["people"] == 1


def test_nothing_of_a_message_reaches_the_disk(client, tmp_path):
    s = make(client); push(client, s["key"], msg(text="never on disk", person="p_zzz"))
    for f in (tmp_path / "data").rglob("*"):
        if f.is_file(): assert b"never on disk" not in f.read_bytes() and b"p_zzz" not in f.read_bytes()


def test_window_keeps_only_the_last_messages_and_drops_old_ones(client):
    from ptb_app import ingest
    s = make(client, max_messages=10, max_hours=1)
    push(client, s["key"], {"messages": [msg(text=f"m{i}", offset=-i) for i in range(30)]})
    assert len(ingest.snapshot(s["id"])) == 10
    old = push(client, s["key"], msg(text="ancient", offset=-4 * 3600))
    assert old.status_code == 200 and old.json()["rejected"] == 1
    assert all(m["text"] != "ancient" for m in ingest.snapshot(s["id"]))


def test_strict_bodies(client):
    s = make(client)
    bad = [msg(channel="no/slash"), msg(text="   "), {**msg(), "name": "Ann"}, msg(text="x" * 2001), {**msg(), "sent_at": "yesterday"}, msg(offset=3600)]
    for b in bad: assert push(client, s["key"], b).status_code == 422, b
    assert push(client, s["key"], {"messages": []}).status_code == 422
    assert push(client, s["key"], {"messages": [msg()] * 101}).status_code == 422
    assert client.post("/api/ingest", content=b"not json", headers={"Authorization": f"Bearer {s['key']}"}).status_code == 422


def test_errors_do_not_echo_the_message(client):
    s = make(client); r = push(client, s["key"], msg(text="please do not echo me", channel="bad/channel"))
    assert "echo me" not in r.text


def test_rate_limit(client):
    from ptb_app import ingest
    s = make(client)
    assert push(client, s["key"], {"messages": [msg(text=f"m{i}") for i in range(100)]}).status_code == 200
    for _ in range(5): push(client, s["key"], {"messages": [msg() for _ in range(100)]})
    assert push(client, s["key"], {"messages": [msg() for _ in range(100)]}).status_code == 429


def test_works_behind_the_access_code_without_a_cookie(client, monkeypatch):
    monkeypatch.setenv("PTB_ACCESS_CODE", "a-long-enough-code")
    from ptb_app import main
    c = TestClient(main.create_app(), base_url="http://testserver")
    h = {"X-Forwarded-For": "203.0.113.9"}
    assert c.post("/api/sources", json={"label": "x"}, headers=h).status_code == 401      # the owner's routes are locked
    assert c.post("/api/ingest", json=msg(), headers=h).status_code == 401                 # reaches the key check (a body 401, not the cookie lock)
    assert c.post("/api/ingest", json=msg(), headers=h).json()["code"] == "unauthorised"


def test_too_many_sources(client):
    from ptb_app import ingest
    for _ in range(ingest.MAX_SOURCES): make(client)
    assert client.post("/api/sources", json={"label": "one more"}).status_code == 409


# ---- reading a live source -------------------------------------------------------------------------------------------------------------------------------------------------

def wait_done(client, jid, tries=100):
    for _ in range(tries):
        j = client.get(f"/api/jobs/{jid}").json()
        if j["state"] != "running": return j
        time.sleep(0.1)
    raise AssertionError("job did not finish")


def talk(n=12):
    out = []
    for i in range(n):
        who = "p_a" if i % 2 == 0 else "p_b"
        out.append(msg(who, ["you never listen to anything", "that is not what I said at all", "whatever, nobody asked you", "stop twisting my words"][i % 4], offset=-(n - i) * 30))
    return out


def test_a_live_source_can_be_read_with_the_word_rules(client):
    s = make(client); push(client, s["key"], {"messages": talk()})
    r = client.post(f"/api/sources/{s['id']}/analyse"); assert r.status_code == 200, r.text
    assert r.json()["messages"] == 12 and r.json()["people"] == 2
    j = wait_done(client, r.json()["job_id"])
    assert j["state"] == "done", j
    assert "Person A" in json.dumps(j["result"]) or "Person B" in json.dumps(j["result"])
    assert "p_a" not in json.dumps(j["result"])


def test_reading_needs_five_messages_a_real_source_and_some_patience(client):
    s = make(client)
    assert client.post("/api/sources/src_nope/analyse").status_code == 404
    push(client, s["key"], {"messages": talk(3)})
    assert client.post(f"/api/sources/{s['id']}/analyse").status_code == 409
    push(client, s["key"], {"messages": talk(12)})
    assert client.post(f"/api/sources/{s['id']}/analyse").status_code == 200
    assert client.post(f"/api/sources/{s['id']}/analyse").status_code == 429


def test_reading_is_locked_behind_the_access_code(client, monkeypatch):
    monkeypatch.setenv("PTB_ACCESS_CODE", "a-long-enough-code")
    from ptb_app import main
    c = TestClient(main.create_app()); h = {"X-Forwarded-For": "203.0.113.9"}
    assert c.post("/api/sources/src_x/analyse", headers=h).status_code == 401
