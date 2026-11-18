"""Incognito (names and personal details replaced before text goes to an AI) and Transcribe (a voice file becomes text on this computer). Made-up text only; no real model."""
from __future__ import annotations

import asyncio
import io
import os
import subprocess
import tempfile
import wave

import pytest
from fastapi.testclient import TestClient

from ptb_app import callers, incognito, main, transcribe

MSGS = [{"who": "Ted", "text": "I told Anna and my sister Maria that Dr. Brown from Acme lives in Warsaw"},
        {"who": "Marla", "text": "Ted, you promised to come to Krakow with Piotr on Friday, call 0412345678"},
        {"who": "Ted", "text": "ok thanks Ewa! see you at Tesco on Monday, Marla"}]


def test_names_in_messages_are_replaced_and_labels_kept():
    hide = incognito.build(MSGS)
    out = hide("SYSTEM: Read the chat. Will you?\n1. P1: I told Anna and my sister Maria that Dr. Brown from Acme lives in Warsaw\n2. P2: Ted, you promised to come to Krakow with Piotr")
    for name in ("Anna", "Maria", "Brown", "Acme", "Warsaw", "Krakow", "Piotr"): assert name not in out
    assert "[name]" in out and "P1, you promised" in out
    assert out.startswith("SYSTEM: Read the chat. Will you?")                      # the app's own words are not touched


def test_no_names_means_no_change():
    f = incognito.build([{"who": "A", "text": "ok see you then"}, {"who": "B", "text": "fine"}])
    assert f("Read this: ok see you then") == "Read this: ok see you then"


def test_the_outgoing_text_of_a_caller_is_cleaned_only_when_asked():
    class C: pass
    c = C()
    assert callers._outgoing(c, "I told Anna. Call 0412345678") == "I told Anna. Call [phone]"
    c.incognito = incognito.build(MSGS)
    assert callers._outgoing(c, "I told Anna. Call 0412345678") == "I told [name]. Call [phone]"


def test_the_incognito_field_is_accepted_and_the_word_rules_ignore_it():
    os.environ["PTB_DATA_DIR"] = tempfile.mkdtemp()
    with TestClient(main.create_app()) as c:
        up = c.post("/api/demo", json={}).json()["upload_id"]
        r = c.post("/api/analyse", json={"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced", "engine": {"key": "rules", "incognito": True}, "context": {"key": "general", "areas": []}})
        assert r.status_code == 200 and "job_id" in r.json()


def test_options_tell_the_page_if_transcribe_is_possible():
    os.environ["PTB_DATA_DIR"] = tempfile.mkdtemp()
    with TestClient(main.create_app()) as c:
        t = c.get("/api/options").json()["transcribe"]
        assert set(t) == {"available", "reason", "english", "other"}


@pytest.mark.skipif(not transcribe.status()["available"], reason="no speech program or model on this computer")
def test_a_spoken_file_becomes_text_and_nothing_is_written_to_disk(tmp_path, monkeypatch):
    f = tmp_path / "a.aiff"
    subprocess.run(["say", "-o", str(f), "Hello, I will call you on Friday."], check=True)
    raw = f.read_bytes(); f.unlink()
    before = set(os.listdir(tempfile.gettempdir()))
    os.environ["PTB_DATA_DIR"] = tempfile.mkdtemp()
    with TestClient(main.create_app()) as c:
        r = c.post("/api/transcribe", files={"file": ("a.aiff", raw, "audio/aiff")})
        assert r.status_code == 200, r.text
        assert "call you on friday" in r.json()["text"].lower()
    assert not [x for x in set(os.listdir(tempfile.gettempdir())) - before if x.endswith((".aiff", ".wav", ".mp3"))]


def test_a_file_that_is_not_sound_is_refused_in_plain_words():
    os.environ["PTB_DATA_DIR"] = tempfile.mkdtemp()
    with TestClient(main.create_app()) as c:
        r = c.post("/api/transcribe", files={"file": ("a.mp3", b"this is not sound at all" * 50, "audio/mpeg")})
        assert r.status_code in (422, 503) and r.json()["code"] in ("not_sound", "transcribe_unavailable")


def test_unavailable_gives_a_plain_reason(monkeypatch):
    monkeypatch.setattr(transcribe, "status", lambda: {"available": False, "reason": "No speech model was found on this computer. Nothing is downloaded for you.", "english": False, "other": False})
    os.environ["PTB_DATA_DIR"] = tempfile.mkdtemp()
    with TestClient(main.create_app()) as c:
        r = c.post("/api/transcribe", files={"file": ("a.mp3", b"x", "audio/mpeg")})
        assert r.status_code == 503 and "No speech model" in r.json()["message"]


def test_end_to_end_no_name_reaches_the_ai_with_incognito(tmp_path, monkeypatch):
    log = tmp_path / "prompts.log"
    fake = tmp_path / "claude"
    fake.write_text(f'#!/bin/bash\ncat >> "{log}"\necho \'{{"type":"result","subtype":"success","is_error":false,"result":"{{\\"windows\\":[]}}"}}\'\n'); fake.chmod(0o755)
    monkeypatch.setenv("PTB_CLAUDE_BIN", str(fake)); monkeypatch.setenv("PTB_DATA_DIR", str(tmp_path / "d"))
    chat = ("Ted: Anna told me that Piotr from Acme will meet us in Warsaw.\nMarla: Ted, you never listen. Call Ewa at Tesco.\nTed: Why do you always do this, Marla?\n"
            "Marla: You promised Anna and Piotr. Where is the report?\nTed: I will send it tomorrow.\nMarla: You said that last week too.\n")
    import time
    with TestClient(main.create_app()) as c:
        up = c.post("/api/upload", data={"text": chat}).json()["upload_id"]
        body = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced", "engine": {"key": "claude_cli", "consent_cloud": True, "incognito": True}, "context": {"key": "general", "areas": []}}
        jid = c.post("/api/analyse", json=body).json()["job_id"]
        for _ in range(120):
            if c.get(f"/api/jobs/{jid}").json()["state"] in ("done", "error"): break
            time.sleep(1)
    sent = log.read_text()
    assert len(sent) > 1000 and not [n for n in ("Anna", "Piotr", "Acme", "Warsaw", "Ewa", "Tesco") if n in sent]


@pytest.mark.parametrize("incognito", [None, False, True])
def test_names_are_always_hidden_whatever_the_old_incognito_field_says(tmp_path, monkeypatch, incognito):
    """The Incognito tick was removed on 2026-11-18 (privacy plan, step 7): a name inside a message never reaches a cloud AI, with the field left out, false or true."""
    log = tmp_path / "prompts.log"; fake = tmp_path / "claude"
    fake.write_text(f'#!/bin/bash\ncat >> "{log}"\necho \'{{"type":"result","subtype":"success","is_error":false,"result":"{{\\"windows\\":[]}}"}}\'\n'); fake.chmod(0o755)
    monkeypatch.setenv("PTB_CLAUDE_BIN", str(fake)); monkeypatch.setenv("PTB_DATA_DIR", str(tmp_path / "d"))
    chat = ("Ted: Anna told me that Piotr from Acme will meet us in Warsaw.\nMarla: Ted, you never listen. Call Ewa at Tesco.\nTed: Why do you always do this, Marla?\n"
            "Marla: You promised Anna and Piotr. Where is the report?\nTed: I will send it tomorrow.\nMarla: You said that last week too.\n")
    import time
    with TestClient(main.create_app()) as c:
        up = c.post("/api/upload", data={"text": chat}).json()["upload_id"]
        eng = {"key": "claude_cli", "consent_cloud": True}
        if incognito is not None: eng["incognito"] = incognito
        jid = c.post("/api/analyse", json={"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced", "engine": eng, "context": {"key": "general", "areas": []}}).json()["job_id"]
        for _ in range(120):
            if c.get(f"/api/jobs/{jid}").json()["state"] in ("done", "error"): break
            time.sleep(1)
    sent = log.read_text()
    assert len(sent) > 1000 and not [n for n in ("Anna", "Piotr", "Acme", "Warsaw", "Ewa", "Tesco") if n in sent]
