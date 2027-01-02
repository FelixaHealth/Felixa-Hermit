"""Ollama beside the chosen reader (alongside.py, owner rule 2026-12-22): the chosen reader's result is the result; what only Ollama marked is listed apart and changes nothing. Pretend models only."""
import time

from conftest import wait_job
from test_hermit_reader import Fake
from ptb_app import alongside, callers

CHAT = "[18:00] Robin: hey are we on tonight\n[18:01] Sam: yes at nine\n[18:02] Robin: you are useless honestly\n[18:03] Sam: please stop\n[18:04] Robin: or what\n[18:05] Sam: I am leaving\n"


class Pretend(Fake):
    def cancel(self): pass


def upload(client):
    return client.post("/api/upload", files={"file": ("chat.txt", CHAT.encode())}).json()["upload_id"]


def body(uid, **over):
    b = {"upload_id": uid, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced", "context": {"key": "online_community", "areas": []}, "tracks": [],
         "engine": {"key": "claude_cli", "reader": "hermit", "model": "sonnet", "consent_cloud": True}, "alongside": "ollama"}
    b.update(over); return b


def beside(client, job):
    for _ in range(400):
        s = client.get(f"/api/jobs/{job}/alongside").json()
        if s["state"] != "reading": return s
        time.sleep(0.05)
    raise AssertionError("still reading")


def readers(monkeypatch, claude, local):
    monkeypatch.setattr(callers, "claude_cli_available", lambda: True)
    monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:14b", "label": "q"}])
    monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: claude if key == "claude_cli" else local)


def insult(_call, user):
    nums = [int(line.split(".")[0][2:]) for line in user.splitlines() if line.startswith(">>")]
    return {"seen": max(nums), "r": [{"n": 3, "c": [{"id": "ag.insult", "k": 2, "p": 3}]}] if 3 in nums else []}


def test_what_only_the_second_reader_marked_is_listed_apart_and_changes_nothing(client, monkeypatch):
    readers(monkeypatch, Pretend(), Pretend(cues=insult))
    job = client.post("/api/analyse", json=body(upload(client))).json()["job_id"]
    main = wait_job(client, job)
    second = beside(client, job)
    assert second["state"] == "done"
    assert main["result"]["flags"] == client.get(f"/api/jobs/{job}").json()["result"]["flags"]
    assert main["result"]["summary"]["engine_used"]["key"] == "claude_cli"
    assert second["total"] == len(second["items"])


def test_only_messages_the_main_reading_did_not_mark_are_listed():
    flag = lambda n, name: {"behaviour": {"name": name}, "evidence": [{"n": n, "who": "P1", "text": f"m{n}"}]}
    main = {"flags": [flag(1, "a")], "candidates": {"flags": [flag(1, "a"), flag(2, "b")]}}
    second = {"flags": [flag(1, "a"), flag(2, "b"), flag(3, "c")], "safety": {"matches": [{"name": "d", "messages": [4]}], "messages": {"4": {"speaker": "P2", "quote": "m4"}}}}
    items, total = alongside.only_second(main, second)
    assert total == 2 and [(x["n"], x["who"], x["text"], x["for"]) for x in items] == [(3, "P1", "m3", ["c"]), (4, "P2", "m4", ["d"])]


def test_without_ollama_the_main_reading_runs_and_says_ollama_did_not(client, monkeypatch):
    readers(monkeypatch, Pretend(), Pretend())
    monkeypatch.setattr(callers, "ollama_models", lambda: None)
    job = client.post("/api/analyse", json=body(upload(client))).json()["job_id"]
    assert wait_job(client, job)["state"] == "done"
    assert beside(client, job)["state"] == "unavailable"


def test_a_failing_second_reader_never_spoils_the_result(client, monkeypatch):
    broken = Pretend(**{k: (lambda c, u: callers.LlmError("claude_cli_error")) for k in ("cues", "confirm", "escalation", "toxic", "dem", "coercion")})
    readers(monkeypatch, Pretend(), broken)
    job = client.post("/api/analyse", json=body(upload(client))).json()["job_id"]
    assert wait_job(client, job)["state"] == "done"
    assert beside(client, job)["state"] == "failed"


def test_no_second_reader_unless_asked_and_never_beside_the_word_rules(client, monkeypatch):
    readers(monkeypatch, Pretend(), Pretend())
    uid = upload(client)
    for over in ({"alongside": None}, {"engine": {"key": "rules"}}):
        job = client.post("/api/analyse", json=body(uid, **over)).json()["job_id"]; wait_job(client, job)
        assert client.get(f"/api/jobs/{job}/alongside").json() == {"state": "off"}


def test_a_source_is_read_with_the_named_reader_and_without_one_with_the_word_rules(client, monkeypatch):
    readers(monkeypatch, Pretend(), Pretend())
    sid = client.post("/api/sources/upload", files={"file": ("chat.txt", CHAT.encode())}).json()["id"]
    r = client.post(f"/api/sources/{sid}/analyse", json={"engine": {"key": "claude_cli", "reader": "hermit", "consent_cloud": True}, "alongside": "ollama"}).json()
    got = wait_job(client, r["job_id"])
    assert got["result"]["summary"]["engine_used"]["key"] == "claude_cli" and beside(client, r["job_id"])["state"] == "done"
    assert got["reader"]["key"] == "claude_cli"                        # a run of a source tells which reader reads it, like an upload does
    assert client.post(f"/api/sources/{sid}/analyse", json={"engine": {"key": "claude_cli"}}).status_code == 400      # no tick: nothing goes out
