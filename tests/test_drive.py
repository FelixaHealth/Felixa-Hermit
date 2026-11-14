"""Google Drive: sign-in (PKCE, scope drive.file only), save into Felixa PTB/<organization>, list, read, disconnect; local only; no key or token ever sent to the page."""
import json
from urllib.parse import parse_qs, urlsplit

import pytest
from starlette.testclient import TestClient

from ptb_app import drive
from conftest import wait_job  # noqa: F401  (same helper the other API tests use)


class FakeGoogle:
    def __init__(self): self.calls = []; self.files = {}; self.n = 0
    def __call__(self, method, url, **kw):
        self.calls.append((method, url, kw))
        class R:
            def __init__(s, code=200, j=None, content=b"x"): s.status_code = code; s._j = j; s.content = content
            def json(s): return s._j
        if url == drive.TOKEN_URL:
            if kw["data"]["grant_type"] == "authorization_code": return R(j={"access_token": "A", "refresh_token": "REFRESH", "expires_in": 3600})
            return R(j={"access_token": "A2", "expires_in": 3600})
        if url == drive.REVOKE_URL: return R()
        if url.endswith("/files") and method == "GET":
            q = kw["params"]["q"]; hit = [{"id": i, "name": n} for i, (n, p, _) in self.files.items() if f"name='{n}'" in q and f"'{p}' in parents" in q or ("in parents" in q and "contains" in q and p in q)]
            return R(j={"files": hit[:1] if "contains" not in q else [{"id": i, "name": n, "modifiedTime": "2026-11-11T10:00:00Z"} for i, (n, p, _) in self.files.items() if n.endswith(".ptb.json")]})
        if url.endswith("/files") and method == "POST" and "upload" not in url:
            self.n += 1; fid = f"F{self.n}"; self.files[fid] = (kw["json"]["name"], (kw["json"].get("parents") or ["root"])[0], b""); return R(j={"id": fid})
        if "upload/drive" in url:
            self.n += 1; fid = f"F{self.n}"; body = kw["content"]; name = body.split(b'"name": "')[1].split(b'"')[0].decode(); self.files[fid] = (name, "P", body); return R(j={"id": fid, "name": name})
        if "alt" in (kw.get("params") or {}): return R(j={"flags": []})
        return R(404, {})


@pytest.fixture
def g(tmp_path, monkeypatch):
    monkeypatch.setattr(drive, "BASE", tmp_path)
    (tmp_path / "google_client.json").write_text(json.dumps({"client_id": "CID", "client_secret": "SECRET"}))
    f = FakeGoogle(); monkeypatch.setattr(drive, "_http", f)
    drive._cache.update(access="", exp=0.0); drive._folders.clear(); drive._pending.clear()
    return f


def connect(client):
    u = client.post("/api/drive/connect").json()["url"]; q = parse_qs(urlsplit(u).query)
    assert q["scope"] == [drive.SCOPE] and q["client_id"] == ["CID"] and q["code_challenge_method"] == ["S256"] and q["access_type"] == ["offline"] and "SECRET" not in u
    return client.get("/api/drive/callback", params={"code": "c", "state": q["state"][0]})


def test_status_connect_save_list_read_and_disconnect(client, g, tmp_path):
    client = TestClient(client.app, client=("127.0.0.1", 50000))
    assert client.get("/api/drive/status").json() == {"configured": True, "connected": False, "scope": drive.SCOPE}
    assert client.post("/api/drive/save", json={"org": "Acme", "name": "Chat", "result": {}}).status_code == 401
    assert "connected" in connect(client).text
    assert client.get("/api/drive/status").json()["connected"] is True
    p = tmp_path / "google_token.json"; assert p.exists() and oct(p.stat().st_mode)[-3:] == "600"
    r = client.post("/api/drive/save", json={"org": "Acme", "name": "Raid night", "result": {"flags": [1]}}); assert r.status_code == 200 and r.json()["files"] == ["Raid night.ptb.json"]
    names = [n for n, _, _ in g.files.values()]; assert "Felixa PTB" in names and "Acme" in names and "Raid night.ptb.json" in names
    assert [f["name"] for f in client.get("/api/drive/list", params={"org": "Acme"}).json()["files"]] == ["Raid night"]
    fid = [i for i, (n, _, _) in g.files.items() if n.endswith(".ptb.json")][0]
    assert client.get(f"/api/drive/file/{fid}").json() == {"result": {"flags": []}}
    assert client.get("/api/drive/file/..%2Fx").status_code in (404, 422)
    assert client.delete("/api/drive/connect").json() == {"ok": True} and not p.exists()
    assert client.get("/api/drive/status").json()["connected"] is False


def test_a_wrong_state_or_a_refusal_connects_nothing_and_a_remote_request_is_refused(client, g, tmp_path):
    client = TestClient(client.app, client=("127.0.0.1", 50000))
    assert "was not connected" in client.get("/api/drive/callback", params={"code": "c", "state": "nope"}).text
    assert not (tmp_path / "google_token.json").exists()
    r = client.get("/api/drive/status", headers={"cf-connecting-ip": "1.2.3.4"}); assert r.status_code == 403
    assert client.post("/api/drive/connect", headers={"x-forwarded-for": "1.2.3.4"}).status_code == 403


def test_without_keys_it_says_so(client, tmp_path, monkeypatch):
    client = TestClient(client.app, client=("127.0.0.1", 50000))
    monkeypatch.setattr(drive, "BASE", tmp_path)
    assert client.get("/api/drive/status").json()["configured"] is False and client.post("/api/drive/connect").status_code == 503
