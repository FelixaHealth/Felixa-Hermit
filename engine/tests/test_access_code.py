"""The access code for a copy that is reached from outside this computer (server/ptb_app/access.py). Off by default; made-up code only."""
import pytest
from fastapi.testclient import TestClient

from ptb_app import access
from ptb_app.main import create_app

CODE = "made-up-test-code-123"


def make(monkeypatch, code=CODE, client=("203.0.113.9", 50000)):
    if code is None: monkeypatch.delenv("PTB_ACCESS_CODE", raising=False)
    else: monkeypatch.setenv("PTB_ACCESS_CODE", code)
    access._fails.clear(); access._locked.clear()
    return TestClient(create_app(), client=client, follow_redirects=False)


def test_off_by_default_everything_open(monkeypatch):
    with make(monkeypatch, None) as c:
        assert c.get("/api/health").status_code != 401
        assert c.get("/").status_code == 200
        assert c.get("/api/access").json() == {"gate": False, "remote": True, "signed_in": True}


def test_short_code_stops_the_start(monkeypatch):
    monkeypatch.setenv("PTB_ACCESS_CODE", "short")
    with pytest.raises(RuntimeError, match="at least 10"): create_app()


def test_remote_without_cookie_is_locked(monkeypatch):
    with make(monkeypatch) as c:
        assert c.get("/api/health").status_code == 401
        r = c.get("/"); assert r.status_code == 302 and r.headers["location"] == "/login.html"
        assert c.post("/api/analyze", json={}).status_code == 401
        assert c.get("/login.html").status_code == 200 and c.get("/js/login.js").status_code == 200 and c.get("/css/base.css").status_code == 200
        assert c.get("/api/access").json()["signed_in"] is False


def test_loopback_direct_is_open_but_a_proxy_header_is_not(monkeypatch):
    with make(monkeypatch, client=("127.0.0.1", 50000)) as c:
        assert c.get("/").status_code == 200 and c.get("/api/health").status_code != 401
        assert c.get("/", headers={"X-Forwarded-For": "198.51.100.4"}).status_code == 302
        assert c.get("/api/health", headers={"CF-Connecting-IP": "198.51.100.4"}).status_code == 401


def test_right_code_gives_a_cookie_and_opens_everything(monkeypatch):
    with make(monkeypatch) as c:
        assert c.post("/api/login", json={"code": "nope"}).status_code == 401
        r = c.post("/api/login", json={"code": CODE}); assert r.status_code == 200
        sc = r.headers["set-cookie"].lower()
        assert "httponly" in sc and "samesite=strict" in sc and CODE not in sc
        assert c.get("/api/health").status_code != 401 and c.get("/").status_code == 200
        assert c.get("/api/access").json()["signed_in"] is True
        c.post("/api/logout"); c.cookies.clear()
        assert c.get("/api/health").status_code == 401


def test_secure_cookie_behind_https(monkeypatch):
    with make(monkeypatch) as c:
        r = c.post("/api/login", json={"code": CODE}, headers={"X-Forwarded-Proto": "https"})
        assert "secure" in r.headers["set-cookie"].lower()


def test_tampered_or_expired_cookie_is_refused(monkeypatch):
    with make(monkeypatch) as c:
        good = access.make_token()
        exp, sig = good.split(".")
        for bad in (f"{int(exp) + 999}.{sig}", f"{exp}.{'0' * 64}", "garbage", "", "1.2.3"):
            c.cookies.clear(); c.cookies.set(access.COOKIE, bad)
            assert c.get("/api/health").status_code == 401, bad
        assert not access.valid_token(access.make_token(now=0))              # long expired
        assert access.valid_token(good)


def test_five_wrong_codes_lock_the_address(monkeypatch):
    with make(monkeypatch) as c:
        for _ in range(5): assert c.post("/api/login", json={"code": "wrong-wrong-1"}).status_code == 401
        r = c.post("/api/login", json={"code": CODE})
        assert r.status_code == 429 and r.headers["retry-after"] == "600"       # even the right code waits
        other = c.post("/api/login", json={"code": CODE}, headers={"X-Forwarded-For": "198.51.100.77"})
        assert other.status_code == 200                                          # another address is not locked


def test_bad_body_is_a_wrong_code_not_a_crash(monkeypatch):
    with make(monkeypatch) as c:
        assert c.post("/api/login", content=b"not json").status_code == 401
        assert c.post("/api/login", json=[1, 2]).status_code == 401
