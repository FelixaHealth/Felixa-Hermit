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


def test_the_period_number_and_level_of_the_steps_are_applied_to_a_source(client):
    from ptb_app import main
    s = make(client); push(client, s["key"], {"messages": talk(20)})
    url = f"/api/sources/{s['id']}/analyse"
    few = client.post(url, json={"volume": {"mode": "last", "n": 3}}); assert few.status_code == 409 and "period" in few.text, few.text
    r = client.post(url, json={"volume": {"mode": "last", "n": 8}, "sensitivity": "sensitive", "timeframe": {"mode": "last_days", "days": 1}}); assert r.status_code == 200, r.text
    j = wait_done(client, r.json()["job_id"]); assert j["state"] == "done", j
    assert j["result"]["summary"]["messages_in_scope"] == 8
    assert j["result"]["summary"]["sensitivity"]["key"] == "sensitive"


def test_reading_is_locked_behind_the_access_code(client, monkeypatch):
    monkeypatch.setenv("PTB_ACCESS_CODE", "a-long-enough-code")
    from ptb_app import main
    c = TestClient(main.create_app()); h = {"X-Forwarded-For": "203.0.113.9"}
    assert c.post("/api/sources/src_x/analyse", headers=h).status_code == 401


# ---- uploaded sources ------------------------------------------------------------------------------------------------------------------------------------------------------

WA = "\n".join(f"12/03/2024, 10:{i:02d} - {'Ann Lindqvist' if i % 2 else 'Bo Strand'}: {t}" for i, t in enumerate(
    ["hello everyone", "you never listen", "that is not what I said", "whatever, nobody asked you", "stop twisting my words", "fine, I am done with this"]))


def up(client, name, data, ctype="application/octet-stream"):
    return client.post("/api/sources/upload", files={"file": (name, data, ctype)})


def test_a_whatsapp_file_becomes_a_source_with_people_as_letters(client):
    r = up(client, "chat.txt", WA.encode()); assert r.status_code == 200, r.text
    j = r.json()
    assert j["kind"] == "upload" and j["k"] == "text" and j["messages"] == 6 and j["people"] == 2 and j["status"] == "Ready" and j["first_at"]
    listed = json.dumps(client.get("/api/sources").json())
    assert "Ann" not in listed and "Lindqvist" not in listed and "hello everyone" not in listed
    from ptb_app import ingest
    snap = ingest.snapshot(j["id"]); assert {m["who"] for m in snap} == {"Person A", "Person B"} and "Ann" not in json.dumps(snap)


def test_an_uploaded_source_can_be_read_and_removed(client):
    j = up(client, "chat.txt", WA.encode()).json()
    r = client.post(f"/api/sources/{j['id']}/analyse"); assert r.status_code == 200 and wait_done(client, r.json()["job_id"])["state"] == "done"
    assert client.delete(f"/api/sources/{j['id']}").status_code == 200 and client.get("/api/sources").json()["sources"] == []


def listed(client):
    return [s["id"] for s in client.get("/api/sources").json()["sources"]]


def test_on_the_hosted_server_an_added_file_is_still_there_after_a_restart(client, tmp_path, monkeypatch):
    monkeypatch.setenv("PTB_KEEP_UPLOADS", "1")
    from ptb_app import ingest
    j = up(client, "chat.txt", WA.encode()).json(); path = tmp_path / "data" / "added" / (j["id"] + ".json")
    assert path.stat().st_mode & 0o777 == 0o600
    on_disk = path.read_text()
    assert "Ann" not in on_disk and "Lindqvist" not in on_disk and "Person A" in on_disk          # what is shown is what is kept, never the names of the writers
    ingest.clear()                                                                                # what a restart does to the memory
    assert listed(client) == [j["id"]] and len(ingest.snapshot(j["id"])) == 6
    assert client.delete(f"/api/sources/{j['id']}").status_code == 200 and not path.exists()
    ingest.clear()
    assert listed(client) == []


def test_who_spoke_is_still_marked_after_a_restart(client, monkeypatch):
    monkeypatch.setenv("PTB_KEEP_UPLOADS", "1")
    from ptb_app import ingest
    j = ingest.add_upload("Voice", "voice", "Voice recording", [{"who": "", "text": t, "t": None} for t in ("one", "two")], needs_speakers=True)
    ingest.clear(); assert client.get("/api/sources").json()["sources"][0]["status"] == "Add who spoke"
    assert client.put(f"/api/sources/{j['id']}/speakers", json={"persons": ["A", "B"]}).status_code == 200
    ingest.clear(); assert client.get("/api/sources").json()["sources"][0]["status"] == "Ready" and [m["who"] for m in ingest.snapshot(j["id"])] == ["Person A", "Person B"]


def test_on_a_persons_own_computer_nothing_of_a_file_reaches_the_disk(client, tmp_path, monkeypatch):
    monkeypatch.delenv("PTB_KEEP_UPLOADS", raising=False)
    from ptb_app import ingest
    assert up(client, "chat.txt", WA.encode()).status_code == 200
    assert not (tmp_path / "data" / "added").exists()
    ingest.clear(); assert listed(client) == []


def test_a_dropped_file_is_sent_again_by_the_device_and_read_as_before(client, monkeypatch):
    monkeypatch.delenv("PTB_KEEP_UPLOADS", raising=False)
    from ptb_app import ingest
    j = up(client, "chat.txt", WA.encode()).json(); sid = j["id"]
    kept = client.get(f"/api/sources/{sid}/copy").json(); before = ingest.snapshot(sid)
    assert kept["id"] == sid and "Ann" not in json.dumps(kept) and "Lindqvist" not in json.dumps(kept)
    ingest.clear()                                                                                # a restart
    assert listed(client) == [] and client.get(f"/api/sources/{sid}/copy").status_code == 404 and client.post(f"/api/sources/{sid}/analyse").status_code == 404
    r = client.post("/api/sources/restore", json=kept); assert r.status_code == 200, r.text
    assert r.json() == j and listed(client) == [sid] and ingest.snapshot(sid) == before
    r = client.post(f"/api/sources/{sid}/analyse"); assert r.status_code == 200 and wait_done(client, r.json()["job_id"])["state"] == "done"
    other = {**kept, "messages": [{"who": "Person A", "text": "something else", "t": None}]}
    assert client.post("/api/sources/restore", json=other).status_code == 200 and ingest.snapshot(sid) == before          # one still here is not replaced
    assert client.post("/api/sources/restore", json={**kept, "id": "up_000000000000", "extra": 1}).status_code == 422


def test_a_file_saved_before_is_still_read_so_the_device_can_take_it(client, tmp_path, monkeypatch):
    monkeypatch.setenv("PTB_KEEP_UPLOADS", "1")
    from ptb_app import ingest
    j = up(client, "chat.txt", WA.encode()).json(); path = tmp_path / "data" / "added" / (j["id"] + ".json")
    monkeypatch.delenv("PTB_KEEP_UPLOADS"); ingest.clear()
    assert listed(client) == [j["id"]] and client.get(f"/api/sources/{j['id']}/copy").status_code == 200
    ingest.sweep_held(); assert listed(client) == [j["id"]] and path.exists()                     # not a held one: it goes when the person removes it
    assert client.delete(f"/api/sources/{j['id']}").status_code == 200 and not path.exists()


def test_held_files_are_dropped_when_unused_and_when_there_are_too_many(client, monkeypatch):
    monkeypatch.delenv("PTB_KEEP_UPLOADS", raising=False)
    from ptb_app import ingest
    monkeypatch.setattr(ingest, "HELD_MOST", 2)
    a, b, c = (up(client, "chat.txt", WA.encode()).json()["id"] for _ in range(3))
    assert listed(client) == [b, c]                                                               # the longest unused made room
    monkeypatch.setattr(ingest, "HELD_SECONDS", -1)
    ingest.sweep_held()
    assert listed(client) == []


def test_a_damaged_kept_file_does_not_take_the_others_with_it(client, tmp_path, monkeypatch):
    monkeypatch.setenv("PTB_KEEP_UPLOADS", "1")
    from ptb_app import ingest
    j = up(client, "chat.txt", WA.encode()).json(); (tmp_path / "data" / "added" / "up_broken.json").write_text("{not json")
    ingest.clear(); assert listed(client) == [j["id"]]


def deci_json(messages, **extra):
    return json.dumps({"schema_version": "felixa.messages.privacy.v1", "source": "apple_messages_local", "privacy_status": "pseudonymized_manual_review_required", "message_count": len(messages),
                       "incomplete_message_count": 2, "record_limit_reached": False, "messages": messages, **extra}).encode()


def test_a_decipher_lab_json_export_is_read_with_its_aliases_and_relative_times(client):
    msgs = [{"sequence": i + 1, "sender_alias": "Person-001" if i % 2 == 0 else "Person-002", "text": t, "seconds_since_start": i * 40, "source_status": "decoded"}
            for i, t in enumerate(["can we meet tomorrow", "you always do this", "no I do not", "yes you do", "this is pointless", "ok whatever"])]
    j = up(client, "export.json", deci_json(msgs)).json()
    assert j["k"] == "dl" and j["label"] == "Decipher Lab" and j["messages"] == 6 and j["people"] == 2 and j["incomplete"] == 2 and j["relative_times"] is True
    assert "Person-001" not in json.dumps(client.get("/api/sources").json())


def test_a_decipher_lab_csv_export_is_read_too(client):
    rows = ["sequence,sender_alias,seconds_since_start,source_status,text"] + [f"{i+1},Person-00{1 + i % 2},{i*30},decoded,{t}" for i, t in enumerate(
        ["hello there", "you never listen", "that is not true at all", "yes it is", "I am leaving now", "bye then"])]
    j = up(client, "export.csv", "\r\n".join(rows).encode()).json()
    assert j["k"] == "dl" and j["messages"] == 6 and j["people"] == 2 and j["relative_times"] is True


def test_a_file_that_is_not_a_chat_is_refused_in_plain_words(client):
    r = up(client, "x.bin", b"\x00\x01\x02\x03" * 50); assert r.status_code in (413, 422) and r.json()["message"]
    assert client.post("/api/sources/upload").status_code == 422 and client.get("/api/sources").json()["sources"] == []


def fake_sound():
    return b"RIFF\x00\x00\x00\x00WAVEfmt " + b"\x00" * 64


def test_a_voice_file_is_turned_into_text_and_waits_for_who_spoke(client, monkeypatch):
    from ptb_app import transcribe
    monkeypatch.setattr(transcribe, "status", lambda: {"available": True, "reason": "", "english": True, "other": False})
    monkeypatch.setattr(transcribe, "transcribe", lambda raw: {"text": "first thing said\nsecond thing said\nthird thing said\nfourth thing said\nfifth thing said", "language": "en", "seconds": 1, "rough": False})
    j = up(client, "talk.wav", fake_sound()).json()
    assert j["k"] == "voice" and j["status"] == "Add who spoke" and j["messages"] == 5
    assert client.post(f"/api/sources/{j['id']}/analyse").status_code == 409                         # not before the speakers are marked
    seg = client.get(f"/api/sources/{j['id']}/segments").json()["segments"]; assert len(seg) == 5 and seg[0]["text"] == "first thing said"
    assert client.put(f"/api/sources/{j['id']}/speakers", json={"persons": ["A", "B"]}).status_code == 422
    assert client.put(f"/api/sources/{j['id']}/speakers", json={"persons": ["A", "B", "A", "b", "A"]}).status_code == 422
    r = client.put(f"/api/sources/{j['id']}/speakers", json={"persons": ["A", "B", "A", "B", "A"]}); assert r.status_code == 200 and r.json()["status"] == "Ready" and r.json()["people"] == 2
    assert client.get(f"/api/sources/{j['id']}/segments").status_code == 404
    r = client.post(f"/api/sources/{j['id']}/analyse"); assert r.status_code == 200 and wait_done(client, r.json()["job_id"])["state"] == "done"


def test_a_voice_file_without_a_speech_program_says_so(client, monkeypatch):
    from ptb_app import transcribe
    monkeypatch.setattr(transcribe, "status", lambda: {"available": False, "reason": "The speech program is not installed.", "english": False, "other": False})
    r = up(client, "talk.wav", fake_sound()); assert r.status_code in (422, 503) and r.json()["message"]
    assert client.get("/api/sources").json()["sources"] == []


def test_uploaded_sources_are_locked_behind_the_access_code(client, monkeypatch):
    monkeypatch.setenv("PTB_ACCESS_CODE", "a-long-enough-code")
    from ptb_app import main
    c = TestClient(main.create_app()); h = {"X-Forwarded-For": "203.0.113.9"}
    assert c.post("/api/sources/upload", files={"file": ("a.txt", WA.encode())}, headers=h).status_code == 401


def test_a_source_reading_gets_the_stage_reading_an_uploaded_file_gets(client):
    """New analysis reads a source: the stage pages, Traction and the forecast are drawn from the escalation track."""
    s = make(client)
    push(client, s["key"], {"messages": [msg("p_a", "you never listen", offset=-60), msg("p_b", "whatever, you idiot", offset=-50), msg("p_a", "shut up", offset=-40),
                                         msg("p_b", "i am done with you", offset=-30), msg("p_c", "please calm down", offset=-20), msg("p_a", "fine, sorry", offset=-10)]})
    r = client.post(f"/api/sources/{s['id']}/analyse"); assert r.status_code == 200, r.text
    res = wait_done(client, r.json()["job_id"])["result"]
    assert res["escalation"] and res["times"] is not None and "talk_flow" in res


def test_a_source_reading_takes_only_known_tracks(client):
    s = make(client)
    push(client, s["key"], {"messages": [msg("p_a", f"line {i}", offset=-60 + i) for i in range(6)]})
    assert client.post(f"/api/sources/{s['id']}/analyse", json={"tracks": ["nonsense"]}).status_code == 422
    r = client.post(f"/api/sources/{s['id']}/analyse", json={"tracks": []}); assert r.status_code == 200, r.text
    assert "escalation" not in wait_done(client, r.json()["job_id"])["result"]
