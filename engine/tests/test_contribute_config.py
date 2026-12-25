"""Contributing chats (docs/CONTRIBUTE_API.md), engine side: the master address is OFF unless PTB_MASTER_URL is set. Off: the page headers and the routes are exactly as before. On: one extra origin in connect-src and a config route."""
import pytest

APP_CSP_OLD = "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; frame-src 'self' data: blob:; frame-ancestors 'none'"
API_CSP_OLD = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'"


def test_unset_changes_nothing(client, monkeypatch):
    monkeypatch.delenv("PTB_MASTER_URL", raising=False)
    page = client.get("/")
    assert page.status_code == 200
    assert page.headers["content-security-policy"] == APP_CSP_OLD
    api = client.get("/api/options")
    assert api.headers["content-security-policy"] == API_CSP_OLD
    r = client.get("/api/contribute/config")
    assert r.status_code == 404
    for path in ("/api/contribute/terms", "/api/contribute/status"):
        assert client.get(path).status_code == 404


@pytest.mark.parametrize("bad", ["", "   ", "http://example.com", "ftp://example.com", "https://", "javascript:alert(1)", "https://user:pw@example.com", "master.example.com"])
def test_bad_address_counts_as_unset(client, monkeypatch, bad):
    monkeypatch.setenv("PTB_MASTER_URL", bad)
    assert client.get("/api/contribute/config").status_code == 404
    assert client.get("/").headers["content-security-policy"] == APP_CSP_OLD


@pytest.mark.parametrize("given,origin", [
    ("https://hermit.example.com", "https://hermit.example.com"),
    ("https://hermit.example.com/some/path?x=1", "https://hermit.example.com"),
    ("http://127.0.0.1:8821", "http://127.0.0.1:8821"),
    ("http://localhost:8821/", "http://localhost:8821"),
])
def test_set_adds_one_origin(client, monkeypatch, given, origin):
    monkeypatch.setenv("PTB_MASTER_URL", given)
    r = client.get("/api/contribute/config")
    assert r.status_code == 200 and r.json() == {"master_url": origin}
    assert client.get("/").headers["content-security-policy"] == APP_CSP_OLD.replace("connect-src 'self'", "connect-src 'self' " + origin)
    assert client.get("/api/options").headers["content-security-policy"] == API_CSP_OLD.replace("connect-src 'self'", "connect-src 'self' " + origin)
