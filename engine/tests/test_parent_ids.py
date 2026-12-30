"""Parent IDs: one person, one ID; a record only when it is confirmed; nothing kept on the server; no name anywhere."""
from __future__ import annotations
import json, sys
from datetime import date, timedelta
from pathlib import Path

import pytest
from conftest import analyse_body, wait_job
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1] / "server"
sys.path.insert(0, str(ROOT))
from ptb_app import atrest, ingest, offence_record as OR, parents          # noqa: E402
from ptb_app.main import create_app                                       # noqa: E402

A, B = {"X-Hermit-Org": "org_a"}, {"X-Hermit-Org": "org_b"}
CHAT = "".join(f"[2026-03-0{1 + i // 3}, 10:0{i}:00] {who}: {text}\n" for i, (who, text) in enumerate(
    [("Jane Doe", "are we playing tonight"), ("Bob", "yes at eight"), ("Jane Doe", "I will kill you after the match"),
     ("Bob", "calm down"), ("Jane Doe", "you are dead if you quit again"), ("Bob", "stop it")]))


@pytest.fixture()
def app(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMIT_DATA_KEY", "k" * 43); monkeypatch.setenv("HERMIT_DATA", str(tmp_path)); monkeypatch.setenv("PTB_DATA_DIR", str(tmp_path))
    ingest._uploads.clear(); ingest._held.clear()
    with TestClient(create_app(), base_url="http://localhost") as c: yield c


def add(c, org):
    r = c.post("/api/sources/upload", files={"file": ("chat.txt", CHAT.encode())}, headers=org)
    assert r.status_code == 200, r.text
    return c.get(f"/api/sources/{r.json()['id']}/copy", headers=org).json()


def test_one_person_one_id_per_organization_and_no_name_is_kept(app):
    first, again, other = add(app, A), add(app, A), add(app, B)
    ids = lambda copy: [m.get("pid") for m in copy["messages"]]
    assert ids(first) == ids(again) and ids(first)[0] == ids(first)[2] != ids(first)[1]
    assert set(ids(first)).isdisjoint(ids(other))
    assert "Jane Doe" not in json.dumps(first) and [m["who"] for m in first["messages"]][:2] == ["Person A", "Person B"]
    assert all(p.startswith("P-") and len(p) == 14 for p in ids(first))


def test_a_label_is_not_a_person():
    make = parents.maker()
    assert make("") == make("Person A") == make("Speaker 2") == make("Unknown") == make("zzspk0001") == ""
    assert make("@Jane Doe") == make("jane doe") != ""


def test_an_unnamed_writer_gets_an_id_for_one_chat_only():
    chat = lambda first: [{"who": w, "text": t, "t": None} for w, t in (("Speaker 1", first), ("Speaker 2", "yes"), ("You", "ok"), ("Unknown", "?"))]
    one, more, other = (parents.maker(chat=c) for c in (chat("hello"), chat("hello") + chat("later") * 2, chat("good evening")))
    assert one("Speaker 1").startswith("T-") and len(one("Speaker 1")) == 14
    assert one("Speaker 1") != one("Speaker 2") != one("You")
    assert one("Speaker 1") != other("Speaker 1")          # two chats are never linked
    assert one("Unknown") == one("Deleted User") == ""     # a label that may cover several people gets none
    assert parents.RecordIn(pid=one("You"), policy="A", kind="threats", ref="ABCDEFGHIJKL")


def test_a_device_can_send_a_file_back_with_its_ids(app):
    copy = add(app, A); ingest._uploads.clear()
    assert app.post("/api/sources/restore", json=copy, headers=A).status_code == 200
    assert app.get(f"/api/sources/{copy['id']}/copy", headers=A).json()["messages"][0]["pid"] == copy["messages"][0]["pid"]


def test_findings_carry_the_same_id_on_both_ways_in(app, monkeypatch):
    monkeypatch.setenv("PTB_ESCALATION_ENGINE", "fem")
    demo = app.post("/api/demo?chat=gaming", headers=A).json()
    body = analyse_body(demo["upload_id"], sensitivity="very_sensitive", tracks=["escalation"])
    body["policies"] = {"version": "v1", "items": [{"id": "ALL", "categories": ["threats", "harassment", "pressure", "provocation", "retaliation", "spam", "toxic_wording"], "enabled": True}]}
    r = app.post("/api/analyse", json=body, headers=A); assert r.status_code == 200, r.text
    result = wait_job(app, r.json()["job_id"])["result"]
    found = [f for p in result["policy"]["policies"] for f in p["findings"]]
    msgs = app.get(f"/api/uploads/{demo['upload_id']}/messages", headers=A).json()["messages"]
    monkeypatch.setattr(parents, "ORG", parents.ORG); parents.ORG.set("org_a"); make = parents.maker()
    assert found and all(f["pid"] == make(next(m["who"] for m in msgs if m["n"] == f["n"])) and f["ref"] for f in found)
    # the same chat added as a file: the names are replaced, the IDs are the same, and the findings carry them
    text = "\n".join(f"12/03/2024, {10 + i // 60:02d}:{i % 60:02d} - {m['who']}: {' '.join(m['text'].split())}" for i, m in enumerate(msgs))
    sid = app.post("/api/sources/upload", files={"file": ("chat.txt", text.encode())}, headers=A).json()["id"]
    copy = app.get(f"/api/sources/{sid}/copy", headers=A).json()
    assert {m["pid"] for m in copy["messages"]} == {make(m["who"]) for m in msgs}
    r = app.post(f"/api/sources/{sid}/analyse", json={"policies": body["policies"]}, headers=A); assert r.status_code == 200, r.text
    again = [f for p in wait_job(app, r.json()["job_id"])["result"]["policy"]["policies"] for f in p["findings"]]
    assert again and all(f["pid"] == copy["messages"][f["n"] - 1]["pid"] for f in again)


def test_without_a_storage_key_an_analysis_writes_nothing(monkeypatch, tmp_path):
    monkeypatch.delenv("HERMIT_DATA_KEY", raising=False); monkeypatch.delenv("HERMIT_DATA", raising=False); monkeypatch.setenv("PTB_DATA_DIR", str(tmp_path))
    msgs = [{"n": 1, "who": "Jane Doe", "text": "hi", "t": None}]
    assert parents.of_messages(msgs) == {} and list(tmp_path.iterdir()) == []
    assert parents.maker()("Jane Doe") != "" and [p.name for p in tmp_path.iterdir()] == [OR.KEY_NAME]          # adding a source makes the key once
    assert parents.of_messages(msgs)[1][0] == parents.maker()("jane doe")


def rec(**kw):
    return {"pid": "P-ABCDEFGHIJKL", "day": "2026-03-01", "policy": "NO-THREATS", "kind": "threats", "ref": "ABCDEFGHIJKL", **kw}


def test_a_record_is_sealed_opens_only_for_its_organization_and_expires(app, monkeypatch):
    r = app.post("/api/parents/record", json=rec(), headers=A).json()
    assert r["sealed"].startswith(atrest.TEXT) and "P-ABCDEFGHIJKL" not in r["sealed"] and "org" not in r["record"]
    assert app.post("/api/parents/read", json={"sealed": [r["sealed"]]}, headers=A).json()["records"][0]["pid"] == "P-ABCDEFGHIJKL"
    assert app.post("/api/parents/read", json={"sealed": [r["sealed"]]}, headers=B).json()["records"] == []
    assert app.post("/api/parents/read", json={"sealed": [r["sealed"][:-8] + "AAAAAAAA", "junk"]}, headers=A).json()["records"] == []
    monkeypatch.setattr(parents, "_today", lambda: date.today() + timedelta(days=OR.RETENTION_DAYS + 1))
    assert app.post("/api/parents/read", json={"sealed": [r["sealed"]]}, headers=A).json()["records"] == [{"i": 0, "expired": True}]


def test_a_record_has_no_place_for_words_or_names(app):
    assert app.post("/api/parents/record", json=rec(text="hello"), headers=A).status_code == 422
    assert app.post("/api/parents/record", json=rec(pid="Jane"), headers=A).status_code == 422


def test_writers_counts_only_what_was_read_and_never_guesses_an_id():
    msgs = [{"n": n, "who": who} for n, who in enumerate(["Ann", "Bo", "Ann", "Bo", "Cy", "Cy"], 1)]
    people = {1: ["P-AAAAAAAAAAAA", "", "x"], 3: ["P-AAAAAAAAAAAA", "", "x"], 2: ["P-BBBBBBBBBBBB", "", "x"], 4: ["P-CCCCCCCCCCCC", "", "x"]}
    got = parents.writers(msgs, [msgs[1], msgs[2], msgs[4], msgs[5]], people)
    assert got["read"] == [[2, 3], [5, 6]]
    assert got["ids"] == {"Ann": "P-AAAAAAAAAAAA"}          # Bo's messages carry two IDs, Cy's carry none


def test_a_run_of_part_of_a_chat_says_which_messages_it_read(app, monkeypatch):
    monkeypatch.setenv("PTB_ESCALATION_ENGINE", "fem")
    demo = app.post("/api/demo?chat=gaming", headers=A).json()
    msgs = app.get(f"/api/uploads/{demo['upload_id']}/messages", headers=A).json()["messages"]
    def run(**more):
        r = app.post("/api/analyse", json=analyse_body(demo["upload_id"], tracks=["escalation"], **more), headers=A); assert r.status_code == 200, r.text
        return wait_job(app, r.json()["job_id"])["result"]
    whole, part = run(), run(volume={"mode": "last", "n": 12})
    assert whole["writers"]["read"] == [[1, len(msgs)]]
    assert part["writers"]["read"] == [[len(msgs) - 11, len(msgs)]]
    assert part["summary"]["messages_in_scope"] == 12 == sum(b - a + 1 for a, b in part["writers"]["read"])
    parents.ORG.set("org_a"); make = parents.maker()
    assert whole["writers"]["ids"] == {m["who"]: make(m["who"]) for m in msgs}
