"""Phone mode: `./run.sh --phone` locks the app with an access code (access.py) and the engine serves its own sign-in page for the Hermit app. Made-up code, no network."""
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

CODE = "made-up-code-1234"
RUN = Path(__file__).resolve().parent.parent / "run.sh"


@pytest.fixture()
def locked(monkeypatch):
    monkeypatch.setenv("PTB_ACCESS_CODE", CODE)
    from ptb_app.main import create_app
    with TestClient(create_app(), follow_redirects=False) as c:          # the test client does not come from 127.0.0.1: it counts as a phone
        yield c


def test_a_phone_without_the_code_is_sent_to_the_sign_in_page_and_cannot_use_the_api(locked):
    r = locked.get("/"); assert r.status_code == 302 and r.headers["location"] == "/login.html"
    assert locked.get("/api/options").status_code == 401


def test_the_sign_in_page_is_open_and_reads_the_code_after_the_hash_without_sending_it(locked):
    r = locked.get("/login.html")
    assert r.status_code == 200 and "Access code" in r.text and "location.hash" in r.text and "no-store" in r.headers["cache-control"]
    assert CODE not in r.text


def test_a_wrong_code_is_refused_and_the_right_one_opens_the_app(locked):
    assert locked.post("/api/login", json={"code": "nope"}).status_code == 401
    ok = locked.post("/api/login", json={"code": CODE}); assert ok.status_code == 200 and "ptb_session" in ok.headers["set-cookie"]
    assert locked.get("/").status_code == 200 and locked.get("/api/options").status_code == 200


def test_without_a_code_set_the_page_is_open_as_before(monkeypatch):
    monkeypatch.delenv("PTB_ACCESS_CODE", raising=False)
    from ptb_app.main import create_app
    with TestClient(create_app(), follow_redirects=False) as c:
        assert c.get("/").status_code == 200 and c.get("/api/options").status_code == 200


def test_run_sh_names_its_one_option_and_refuses_others():
    r = subprocess.run(["bash", str(RUN), "--nope"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 1 and "--phone" in r.stderr
