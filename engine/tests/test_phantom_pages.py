"""Phantom's own result pages in the Hermit app: drawn by Phantom's own app in the worker, kept beside the job, served by the engine with only the links and Phantom's sidebar and top bar changed."""
import re

import pytest

from conftest import wait_job

pytest.importorskip("reportlab"); pytest.importorskip("jinja2"); pytest.importorskip("httpx")


@pytest.fixture()
def phantom_job(client, monkeypatch):
    monkeypatch.setenv("HERMIT_PHANTOM", "1")
    up = client.post("/api/demo?chat=gaming").json()
    body = {"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "careful", "engine": {"key": "rules", "family": "phantom"}, "context": {"key": "general", "areas": []}}
    job = client.post("/api/analyse", json=body).json()["job_id"]; wait_job(client, job, 180)
    res = client.get(f"/api/jobs/{job}").json()
    assert res["state"] == "done", res
    return job, res["result"]


def test_the_result_points_to_the_pages_and_does_not_carry_them(phantom_job):
    job, result = phantom_job
    ph = result["phantom"]
    assert ph["status"] == "complete" and ph["pages_base"] == f"/api/jobs/{job}/phantom/" and "pages" not in ph
    assert len(str(result)) < 400_000                                                   # the pages (over a megabyte) are not in the result the app downloads


def test_a_page_is_phantoms_own_page_with_only_the_links_and_the_chrome_changed(client, phantom_job):
    job, result = phantom_job; base = result["phantom"]["pages_base"]
    r = client.get(base + "results"); html = r.text
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert r.headers["x-frame-options"] == "SAMEORIGIN" and "frame-ancestors 'self'" in r.headers["content-security-policy"]
    for card in ("Vibe Check", "Health Score", "Sentiment", "Heated language", "Conflict", "Empathy", "Passive-aggressive", "Tones"):          # the cards of Phantom's results page
        assert card in html, card
    assert "/phantom-static/style.css" in html and 'href="/static/' not in html and 'src="/static/' not in html          # Phantom's own styles, served from its own folder
    assert "welcome.js" not in html and "vault.js" not in html and 'rel="manifest"' not in html                              # its first-run screen, vault and install files are left out
    assert 'id="hermit-embed"' in html and "#side" in html and "#welcome" in html                                           # its sidebar, top bar and first-run welcome screen are hidden, nothing else
    assert f'href="{base}results/health"' in html                                                                            # a link to another page of the run goes to the Hermit route
    assert not re.search(r'href="/analysis/', html) and not re.search(r'action="/(?!phantom|api)', html)                      # nothing points into Phantom's own app any more


def test_every_screen_the_hub_links_to_is_there_and_unknown_pages_are_not(client, phantom_job):
    job, result = phantom_job; base = result["phantom"]["pages_base"]
    for page in ("results/health", "results/alerts", "results/vibe", "results/sentiment", "track/trends", "track/escalation", "track/conflict", "track/empathy", "report"):
        r = client.get(base + page); assert r.status_code == 200 and "<html" in r.text, page
    for page in ("workspace", "analytics", "settings", "nope", "export"):                                                       # Phantom's own set-up pages are not part of what Hermit shows
        assert client.get(base + page).status_code == 404, page
    assert client.get("/api/jobs/job_nonexistent/phantom/results").status_code == 404


def test_phantoms_own_styles_and_scripts_are_served_read_only(client, phantom_job):
    r = client.get("/phantom-static/style.css"); assert r.status_code == 200 and r.headers["content-type"].startswith("text/css") and len(r.content) > 10_000
    assert client.get("/phantom-static/app.js").status_code == 200 and client.get("/phantom-static/icon-192.png").status_code == 200
    for bad in ("welcome.js", "vault.js", "../app.py", "%2e%2e/app.py", "nope.css", "..%2fstore.py"):
        assert client.get("/phantom-static/" + bad).status_code == 404, bad


def test_the_pages_go_with_the_job(client, phantom_job):
    from ptb_app.store import store
    job, result = phantom_job; assert store.pages(job)
    store.forget_job(job); assert store.pages(job) is None and client.get(result["phantom"]["pages_base"] + "results").status_code == 404
