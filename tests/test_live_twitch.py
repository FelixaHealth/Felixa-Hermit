"""Live Twitch: the reader talks to a made-up IRC server on this computer (never to Twitch); people become P1, P2, P3; nothing of a message is kept after a restart."""
import asyncio, time

import pytest
from fastapi.testclient import TestClient

from ptb_app import ingest, live_twitch


def test_parse_message_with_tags():
    line = "@badge-info=;user-id=1234;tmi-sent-ts=1700000000123;display-name=Zed :zed!zed@zed.tmi.twitch.tv PRIVMSG #chan :hello there"
    p = live_twitch.parse(line)
    assert p["kind"] == "msg" and p["user"] == "1234" and p["text"] == "hello there"
    assert abs(p["t"] - 1700000000.123) < 1e-6


def test_parse_action_ping_and_other_lines():
    assert live_twitch.parse(":a!a@a.tmi.twitch.tv PRIVMSG #c :\x01ACTION waves\x01")["text"] == "waves"
    assert live_twitch.parse("PING :tmi.twitch.tv") == {"kind": "ping", "arg": ":tmi.twitch.tv"}
    assert live_twitch.parse(":tmi.twitch.tv 001 justinfan1 :Welcome, GLHF!") is None
    assert live_twitch.parse("@a=b :tmi.twitch.tv NOTICE * :x") is None


def test_anonymous_ids_are_stable_and_hide_the_user():
    a, b = live_twitch.anon("1234"), live_twitch.anon("5678")
    assert a == live_twitch.anon("1234") and a != b and "1234" not in a


@pytest.fixture()
def clean(tmp_path, monkeypatch):
    monkeypatch.setenv("PTB_DATA_DIR", str(tmp_path / "data"))
    ingest.clear(); live_twitch._readers.clear()
    yield
    for sid in list(live_twitch._readers): live_twitch.stop(sid)
    ingest.clear()


def test_reader_fills_a_live_source_from_a_fake_irc_server(clean):
    seen = {}

    async def go():
        async def handle(r, w):
            seen["hello"] = (await r.readuntil(b"JOIN #fakechan\r\n")).decode()
            w.write(b"PING :tmi.twitch.tv\r\n")
            for uid, text in [("11", "first"), ("22", "second"), ("11", "third")]:
                w.write(f"@user-id={uid};tmi-sent-ts={int(time.time()*1000)} :n{uid}!n{uid}@n{uid}.tmi.twitch.tv PRIVMSG #fakechan :{text}\r\n".encode())
            await w.drain()
            seen["pong"] = (await r.readline()).decode()
            await asyncio.sleep(0.3); w.close()
        srv = await asyncio.start_server(handle, "127.0.0.1", 0)
        port = srv.sockets[0].getsockname()[1]
        sid, rd = live_twitch.start_reader("#FakeChan", host="127.0.0.1", port=port, use_tls=False)
        for _ in range(100):
            if len(ingest.snapshot(sid)) >= 3: break
            await asyncio.sleep(0.05)
        snap = ingest.snapshot(sid)
        live_twitch.stop(sid); srv.close()
        return sid, snap

    sid, snap = asyncio.run(go())
    assert "CAP REQ :twitch.tv/tags" in seen["hello"] and "NICK justinfan" in seen["hello"]
    assert seen["pong"].startswith("PONG")
    assert [m["text"] for m in snap] == ["first", "second", "third"]
    assert [m["who"] for m in snap] == ["P1", "P2", "P1"] and {m["channel"] for m in snap} == {"fakechan"}


def test_routes_refuse_bad_names_and_the_source_is_not_written_to_disk(clean, tmp_path):
    from ptb_app import main
    c = TestClient(main.create_app())
    assert c.post("/api/sources/twitch", json={"channel": "no spaces"}).status_code == 422
    assert c.post("/api/sources/twitch", json={"channel": "ab"}).status_code == 422
    orig = live_twitch.Reader.start
    live_twitch.Reader.start = lambda self: None            # no network in this test
    try:
        r = c.post("/api/sources/twitch", json={"channel": "SomeChannel"}); assert r.status_code == 200, r.text
        j = r.json(); assert j["k"] == "twl" and j["label"] == "Twitch live #somechannel"
        assert c.post("/api/sources/twitch", json={"channel": "somechannel"}).status_code == 409
        assert any(s["id"] == j["id"] for s in c.get("/api/sources").json()["sources"])
        p = tmp_path / "data" / "live_sources.json"
        assert (not p.exists()) or j["id"] not in p.read_text()
        assert c.delete(f"/api/sources/{j['id']}").status_code == 200 and not live_twitch._readers
    finally:
        live_twitch.Reader.start = orig
