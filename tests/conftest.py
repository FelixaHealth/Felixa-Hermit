import sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def review_data_dir(tmp_path_factory, monkeypatch):
    """No test may write a review file into the real data folder of the app: every test gets its own empty folder (made only when something is saved). The folder is not created here."""
    monkeypatch.setenv("PTB_DATA_DIR", str(tmp_path_factory.mktemp("ptbdata") / "data")); monkeypatch.delenv("PTB_REVIEW", raising=False)
    from ptb_app import review_eval
    review_eval.clear()


@pytest.fixture(autouse=True)
def core_stages_by_default(monkeypatch):
    """FEM's stages are the app's default since 2026-11-16, but the older tests were written for the Core's, so this pins the Core for every test (an environment variable cannot change them); test_fem_as_core.py checks the default itself; tests of FEM's stages set PTB_ESCALATION_ENGINE=fem themselves (tests/test_fem_as_core.py)."""
    monkeypatch.setenv("PTB_ESCALATION_ENGINE", "core")


@pytest.fixture(autouse=True)
def strict_files(request, monkeypatch):
    """Every file is taken in (owner request 2026-11-09). The older tests check the refusals of a file that is not a chat, so they run with PTB_STRICT_FILES=1 (the old answers); tests/test_accept_any_file.py runs without it."""
    if "test_accept_any_file" in request.node.nodeid: monkeypatch.delenv("PTB_STRICT_FILES", raising=False)
    else: monkeypatch.setenv("PTB_STRICT_FILES", "1")


@pytest.fixture(autouse=True)
def no_real_ollama(monkeypatch):
    """No test may ask the Ollama of the machine it runs on which models are installed (the Tracks of a local run look for the strongest one): the list is asked through a transport that cannot connect, so the answer is
    "Ollama does not answer" unless a test sets its own list (its own transport, or its own `ollama_models`)."""
    import httpx
    from ptb_app import callers

    def down(request): raise httpx.ConnectError("no Ollama in tests", request=request)
    monkeypatch.setattr(callers, "_SYNC_TRANSPORT", httpx.MockTransport(down))


@pytest.fixture()
def client(monkeypatch):
    from ptb_app import callers, config, secrets_mem
    from ptb_app.main import create_app
    secrets_mem.clear_key(); monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(callers, "ollama_models", lambda: None)          # no real Ollama in tests unless a test sets it
    monkeypatch.setattr(config, "claude_cli_path", lambda: None)             # no real `claude` in tests unless a test sets it
    import ocrfakes
    from ptb_app import ocr
    monkeypatch.setattr(ocr, "reader", ocrfakes.FakeReader())                # no real Vision in tests unless a test says so (tests/test_ocr_real.py); the fake says "available"
    with TestClient(create_app()) as c:
        yield c
    secrets_mem.clear_key()


def wait_job(client, job_id, timeout=60):
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = client.get(f"/api/jobs/{job_id}").json()
        if j["state"] != "running": return j
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def analyse_body(upload_id, **over):
    body = {"upload_id": upload_id, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced", "engine": {"key": "rules"}, "context": {"key": "general", "areas": []}}
    body.update(over); return body


def engine(options, key):
    return next(e for e in options["engines"] if e["key"] == key)
