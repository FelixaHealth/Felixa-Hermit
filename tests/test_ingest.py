"""Live Source: a sender pushes messages with a key; the text stays in memory, people become P1, P2, P3."""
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
    assert [m["who"] for m in snap] == ["P1", "P2", "P1"]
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
    assert "P1" in json.dumps(j["result"]) or "P2" in json.dumps(j["result"])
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
    snap = ingest.snapshot(j["id"]); assert {m["who"] for m in snap} == {"P1", "P2"} and "Ann" not in json.dumps(snap)


def test_an_uploaded_source_can_be_read_and_removed(client):
    j = up(client, "chat.txt", WA.encode()).json()
    r = client.post(f"/api/sources/{j['id']}/analyse"); assert r.status_code == 200 and wait_done(client, r.json()["job_id"])["state"] == "done"
    assert client.delete(f"/api/sources/{j['id']}").status_code == 200 and client.get("/api/sources").json()["sources"] == []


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


# ---- scraping public comments (no real network: a stand-in answers) ----------------------------------------------------------------------------------------------------------

import httpx


def web(monkeypatch, handler):
    from ptb_app import scrape
    monkeypatch.setattr(scrape, "client_factory", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    return scrape


def yt_handler(request):
    u = str(request.url)
    if "/videos" in u: return httpx.Response(200, json={"items": [{"snippet": {"title": "A video by @someone"}}]})
    item = lambda i, who, text: {"snippet": {"topLevelComment": {"id": f"c{i}", "snippet": {"authorChannelId": {"value": who}, "authorDisplayName": "Ann Lindqvist", "textDisplay": text, "publishedAt": f"2026-11-10T10:0{i}:00Z"}}, "totalReplyCount": 0}}
    return httpx.Response(200, json={"items": [item(i, "UC_a" if i % 2 else "UC_b", t) for i, t in enumerate(["you never listen", "see https://x.y/z or mail ann@ex.com", "whatever", "stop it @bob", "fine then", "ok"])]})


def test_youtube_comments_become_a_source_with_masked_text(client, monkeypatch):
    web(monkeypatch, yt_handler); monkeypatch.setenv("YOUTUBE_API_KEY", "k")
    r = client.post("/api/sources/scrape", json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"}); assert r.status_code == 200, r.text
    j = r.json(); assert j["k"] == "yt" and j["label"] == "YouTube" and j["messages"] == 6 and j["people"] == 2 and j["status"] == "Ready"
    from ptb_app import ingest
    snap = json.dumps(ingest.snapshot(j["id"]))
    assert "ann@ex.com" not in snap and "https://x.y" not in snap and "@bob" not in snap and "UC_a" not in snap and "Lindqvist" not in snap and "P1" in snap
    assert "Lindqvist" not in json.dumps(client.get("/api/sources").json())


def test_reddit_thread_is_read_with_app_keys(client, monkeypatch):
    def h(request):
        if "access_token" in str(request.url): return httpx.Response(200, json={"access_token": "tok"})
        c = lambda n, who, body, replies="": {"kind": "t1", "data": {"author": who, "body": body, "created_utc": 1731000000 + n * 60, "replies": replies}}
        kids = [c(0, "u_one", "that is wrong", {"data": {"children": [c(1, "u_two", "no it is not"), {"kind": "more", "data": {}}]}}), c(2, "u_one", "you always say that"), c(3, "u_two", "[removed]"), c(4, "u_three", "calm down"), c(5, "u_two", "I am calm")]
        return httpx.Response(200, json=[{"data": {"children": [{"data": {"title": "A thread"}}]}}, {"data": {"children": kids}}])
    web(monkeypatch, h); monkeypatch.setenv("REDDIT_CLIENT_ID", "id"); monkeypatch.setenv("REDDIT_CLIENT_SECRET", "secret")
    j = client.post("/api/sources/scrape", json={"url": "https://www.reddit.com/r/x/comments/abc123/title/", "site": "reddit"}).json()
    assert j["k"] == "rd" and j["messages"] == 5 and j["people"] == 3


def test_missing_key_and_bad_links_are_refused_in_plain_words(client, monkeypatch):
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    r = client.post("/api/sources/scrape", json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"}); assert r.status_code == 503 and "Keys" in r.json()["message"]
    for url, word in [("https://www.facebook.com/x/posts/1", "Facebook"), ("https://example.com/a", "does not read"), ("not a link", "full link"), ("https://www.youtube.com/", "does not point")]:
        r = client.post("/api/sources/scrape", json={"url": url}); assert r.status_code == 400 and word in r.json()["message"], url
    assert client.post("/api/sources/scrape", json={"url": "https://www.reddit.com/r/x/comments/abc123/t/", "site": "youtube"}).status_code == 400
    assert client.post("/api/sources/scrape", json={"url": "https://youtu.be/dQw4w9WgXcQ", "extra": 1}).status_code == 422
    assert client.get("/api/sources").json()["sources"] == []


def test_site_errors_are_explained_not_echoed(client, monkeypatch):
    web(monkeypatch, lambda request: httpx.Response(404)); monkeypatch.setenv("YOUTUBE_API_KEY", "k")
    r = client.post("/api/sources/scrape", json={"url": "https://youtu.be/dQw4w9WgXcQ"}); assert r.status_code == 404 and "not be found" in r.json()["message"]
    web(monkeypatch, lambda request: (_ for _ in ()).throw(httpx.ConnectError("down")))
    r = client.post("/api/sources/scrape", json={"url": "https://youtu.be/dQw4w9WgXcQ"}); assert r.status_code == 502 and "Could not reach" in r.json()["message"]


def test_twitch_replay_needs_no_key(client, monkeypatch):
    def h(request):
        body = json.loads(request.content)[0]
        if body["operationName"] == "VideoMetadata": return httpx.Response(200, json=[{"data": {"video": {"title": "Stream", "createdAt": "2026-11-13T10:00:00Z"}}}])
        edges = [{"cursor": f"c{i}", "node": {"id": f"m{i}", "createdAt": f"2026-11-13T10:0{i}:00Z", "commenter": {"id": "u1" if i % 2 else "u2"}, "message": {"fragments": [{"text": t}]}}} for i, t in enumerate(["gg", "you are trash", "no u", "ez", "bad take", "lol"])]
        return httpx.Response(200, json=[{"data": {"video": {"comments": {"edges": edges, "pageInfo": {"hasNextPage": False}}}}}])
    web(monkeypatch, h)
    j = client.post("/api/sources/scrape", json={"url": "https://www.twitch.tv/videos/123456789"}).json()
    assert j["k"] == "tw" and j["messages"] == 6 and j["people"] == 2


def test_scraping_is_locked_behind_the_access_code(client, monkeypatch):
    monkeypatch.setenv("PTB_ACCESS_CODE", "a-long-enough-code")
    from ptb_app import main
    c = TestClient(main.create_app())
    assert c.post("/api/sources/scrape", json={"url": "https://youtu.be/dQw4w9WgXcQ"}, headers={"X-Forwarded-For": "203.0.113.9"}).status_code == 401


def test_keys_are_set_in_memory_and_never_returned(client, monkeypatch, tmp_path):
    from ptb_app import secrets_mem
    for k in ("YOUTUBE_API_KEY", "REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET"): monkeypatch.delenv(k, raising=False)
    for k in ("youtube", "reddit_id", "reddit_secret"): secrets_mem.clear_key(k)
    assert client.get("/api/sources/keys").json() == {"youtube": False, "reddit": False, "twitch": True}
    assert client.put("/api/sources/keys/youtube", json={"key": "short"}).status_code == 422
    assert client.put("/api/sources/keys/youtube", json={"key": "AIza-secret-value-123", "id": "x"}).status_code == 422
    r = client.put("/api/sources/keys/youtube", json={"key": "AIza-secret-value-123"}); assert r.status_code == 200 and r.json()["youtube"] is True
    assert "AIza" not in r.text and "AIza" not in client.get("/api/sources/keys").text
    assert client.put("/api/sources/keys/reddit", json={"id": "abcd1234"}).status_code == 422
    assert client.put("/api/sources/keys/reddit", json={"id": "abcd1234", "secret": "reddit-secret-xyz"}).json()["reddit"] is True
    assert client.put("/api/sources/keys/facebook", json={"key": "AIza-secret-value-123"}).status_code == 422
    for f in (tmp_path).rglob("*"):
        if f.is_file(): assert b"AIza-secret" not in f.read_bytes()
    assert client.delete("/api/sources/keys/youtube").json()["youtube"] is False and client.delete("/api/sources/keys/reddit").json()["reddit"] is False


def test_a_key_given_here_makes_a_scraper_work(client, monkeypatch):
    from ptb_app import secrets_mem
    web(monkeypatch, yt_handler); monkeypatch.delenv("YOUTUBE_API_KEY", raising=False); secrets_mem.clear_key("youtube")
    assert client.post("/api/sources/scrape", json={"url": "https://youtu.be/dQw4w9WgXcQ"}).status_code == 503
    client.put("/api/sources/keys/youtube", json={"key": "AIza-secret-value-123"})
    assert client.post("/api/sources/scrape", json={"url": "https://youtu.be/dQw4w9WgXcQ"}).status_code == 200
    secrets_mem.clear_key("youtube")


def test_keys_are_locked_behind_the_access_code(client, monkeypatch):
    monkeypatch.setenv("PTB_ACCESS_CODE", "a-long-enough-code")
    from ptb_app import main
    c = TestClient(main.create_app()); h = {"X-Forwarded-For": "203.0.113.9"}
    assert c.get("/api/sources/keys", headers=h).status_code == 401 and c.put("/api/sources/keys/youtube", json={"key": "AIza-secret-value-123"}, headers=h).status_code == 401


def test_a_live_reading_names_who_sent_each_message_and_when_but_never_the_text(client):
    j = client.post("/api/sources", json={"label": "Radar bot", "kind": "api"}).json()
    texts = ["can we meet tomorrow", "you always do this", "no I do not", "yes you do", "this is pointless", "ok whatever"]
    msgs = [{"channel": "Channel 1", "person": "p_" + ("a" if i % 2 else "b") * 20, "text": t, "sent_at": f"2026-11-19T20:0{i}:00+00:00"} for i, t in enumerate(texts)]
    assert client.post("/api/ingest", json={"messages": msgs}, headers={"Authorization": "Bearer " + j["key"]}).status_code == 200
    r = client.post(f"/api/sources/{j['id']}/analyse").json()
    assert len(r["meta"]) == 6 and set(m["p"] for m in r["meta"]) == {"P1", "P2"} and all(isinstance(m["t"], float) for m in r["meta"])
    assert not any(t in json.dumps(r) for t in texts) and set(r["meta"][0]) == {"p", "t"}


def test_with_the_owner_dashboard_connected_a_key_is_refused_until_the_owner_allows_it(client, monkeypatch):
    import httpx
    from ptb_app import hermit
    monkeypatch.setenv("HERMIT_URL", "http://hermit.test"); monkeypatch.setenv("HERMIT_INGEST_KEY", "hk"); monkeypatch.setenv("RADAR_ORG_ID", "acme")
    state = {"allowed": False, "registered": [], "up": True}

    def handler(req):
        if not state["up"]: raise httpx.ConnectError("down")
        body = json.loads(req.content)
        if req.headers.get("X-Hermit-Key") != "hk": return httpx.Response(401, json={})
        if req.url.path == "/api/keyreg": state["registered"].append(body); return httpx.Response(200, json={"fingerprint": hermit.fingerprint(body["secret"])})
        assert set(body) == {"fingerprint", "org_id", "workplace"} and body["org_id"] == "acme"          # only the fingerprint and where it is used
        return httpx.Response(200, json={"allowed": state["allowed"]})
    monkeypatch.setattr(hermit, "transport", httpx.MockTransport(handler)); hermit.forget()
    j = client.post("/api/sources", json={"label": "Radar bot", "kind": "discord"}).json(); time.sleep(0.3)
    assert [(r["kind"], r["label"], r["secret"]) for r in state["registered"]] == [("discord_bot", "Radar bot", j["key"])]
    h = {"Authorization": "Bearer " + j["key"]}; msg = {"channel": "C1", "person": "p_" + "a" * 20, "text": "hello there", "sent_at": "2026-11-19T20:00:00+00:00"}
    assert client.post("/api/ingest", json={"messages": [msg]}, headers=h).status_code == 403                  # not allowed yet
    state["allowed"] = True; hermit.forget()
    assert client.post("/api/ingest", json={"messages": [msg]}, headers=h).status_code == 200
    state["allowed"] = False                                                                                   # the owner withdraws it: after the 30 s memory it stops
    assert client.post("/api/ingest", json={"messages": [msg]}, headers=h).status_code == 200
    hermit.forget(); assert client.post("/api/ingest", json={"messages": [msg]}, headers=h).status_code == 403
    state["allowed"] = True; hermit.forget(); assert client.post("/api/ingest", json={"messages": [msg]}, headers=h).status_code == 200
    state["up"] = False                                                                                        # Hermit down: the last answer holds for a while
    hermit._cache[hermit.fingerprint(j["key"])] = (True, time.time() - 100); assert client.post("/api/ingest", json={"messages": [msg]}, headers=h).status_code == 200
    hermit._cache[hermit.fingerprint(j["key"])] = (True, time.time() - 1000); assert client.post("/api/ingest", json={"messages": [msg]}, headers=h).status_code == 403
