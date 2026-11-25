"""Tracks through the API: the request field, the result block, and that nothing else in the result changes when a track is ticked."""
from __future__ import annotations
import pytest

from conftest import analyse_body, wait_job
from ptb_app import levels, tracks as T

LINES = (["Sam: Can you send the file?", "Alex: Sure, sending it now.", "Sam: Thanks, got it."] * 4
         + ["Sam: You never listen to me.", "Alex: I disagree, that is not true.", "Sam: Per my last email, the report is due.", "Alex: Must be nice to have free time.",
            "Sam: Stop blaming me.", "Alex: It's not my fault, I was told to do it.", "Sam: YOU ALWAYS DO THIS!!! IDIOT", "Alex: I understand, that sounds hard.",
            "Sam: Leave me alone.", "Alex: Everyone does it, it's no big deal.", "Sam: STOP IT NOW!!", "Alex: Thanks for finally replying."] * 2)
CHAT = "\n".join(LINES)


def upload(client, text=CHAT):
    r = client.post("/api/upload", data={"text": text}); assert r.status_code == 200, r.text
    return r.json()["upload_id"]


def run(client, up, **over):
    r = client.post("/api/analyse", json=analyse_body(up, **over)); assert r.status_code == 200, r.text
    j = wait_job(client, r.json()["job_id"]); assert j["state"] == "done", j
    return j["result"]


def test_options_list_the_five_tracks_in_order(client):
    t = client.get("/api/options").json()["tracks"]
    assert [x["key"] for x in t] == ["conflict", "escalation", "empathy", "moral", "passive"]
    assert [x["name"] for x in t] == ["Conflict", "Escalation", "Empathy", "Moral disengagement", "Passive aggressive"]
    assert all(set(x) == {"key", "name", "about", "colour"} for x in t)


def test_no_track_ticked_adds_nothing_to_the_result(client):
    up = upload(client)
    plain = run(client, up)
    assert "tracks" not in plain and "tracks_note" not in plain
    assert "tracks" not in run(client, up, tracks=[])


def test_ticked_tracks_come_back_in_the_fixed_order_with_the_note(client):
    up = upload(client)
    res = run(client, up, tracks=["passive", "conflict", "empathy"])
    assert [t["key"] for t in res["tracks"]] == ["conflict", "empathy", "passive"]
    assert res["tracks_note"] == T.NOT_SURE
    for t in res["tracks"]:
        assert t["read"] == len(LINES) and sum(s["read"] for s in t["series"]) == t["read"] and sum(s["hits"] for s in t["series"]) == t["hits"]
        assert t["direction"] in ("rose", "fell", "steady", "too_few") and t["summary"] and 1 <= t["colour"] <= 7
        assert all(isinstance(n, int) and 1 <= n <= len(LINES) for n in t["evidence"])
    conflict = res["tracks"][0]
    assert conflict["hits"] >= sum(1 for line in LINES if T.read_message(line.split(": ", 1)[1])["conflict"]) and conflict["direction"] == "rose"


def test_the_empathy_row_says_what_it_does_not_say_and_no_other_row_does(client):
    up = upload(client)
    rows = {t["key"]: t for t in run(client, up, tracks=["conflict", "empathy", "passive"])["tracks"]}
    assert rows["empathy"]["limit"] == T.LIMITS["empathy"] and rows["empathy"]["library_link"] == "F01-P01"
    assert all(rows[k]["limit"] == "" and rows[k]["library_link"] == "" for k in ("conflict", "passive"))
    assert "limit" not in client.get("/api/options").json()["tracks"][2]                    # the Focus step lists the tracks as before


def test_ticking_a_track_changes_nothing_else_in_the_result(client):
    up = upload(client)
    plain = run(client, up); with_tracks = run(client, up, tracks=list(T.KEYS))
    for key in ("flags", "patterns", "hints", "levels", "families", "timeline", "pattern_map", "big_picture", "level_counts", "focus"):
        assert plain[key] == with_tracks[key], key
    assert {k: v for k, v in plain["summary"].items() if k != "speed"} == {k: v for k, v in with_tracks["summary"].items() if k != "speed"}


def test_the_meter_level_does_not_move_the_tracks(client):
    up = client.post("/api/demo").json()["upload_id"]                                    # a chat whose engine flags are not the same at every level
    a = run(client, up, tracks=["conflict", "passive"], sensitivity="careful"); b = run(client, up, tracks=["conflict", "passive"], sensitivity="very_sensitive")
    assert {f["key"] for f in a["flags"]} != {f["key"] for f in b["flags"]}
    assert a["tracks"] == b["tracks"]


def test_an_unknown_or_repeated_track_is_refused(client):
    up = upload(client)
    for bad in (["anger"], ["conflict", "conflict"], ["conflict", ""], ["x"] * 6, "conflict", [1]):
        r = client.post("/api/analyse", json=analyse_body(up, tracks=bad)); assert r.status_code == 422, bad


def test_a_message_set_aside_is_never_read_for_a_track(client):
    text = "\n".join(["Sam: You never listen to me.", "Alex: I will kill you.", "Sam: Stop blaming me.", "Alex: Okay."] * 4)
    up = upload(client, text)
    res = run(client, up, tracks=["conflict"])
    aside = res["summary"]["messages_handoff"]
    assert aside >= 1 and res["tracks"][0]["read"] == res["summary"]["messages_in_scope"] - aside
    for n in res["tracks"][0]["evidence"]:
        assert text.splitlines()[n - 1] != "Alex: I will kill you."


def test_the_tracks_use_the_engines_flags_of_level_2_whatever_the_meter_says(client):
    up = client.post("/api/demo").json()["upload_id"]; results = {sens: run(client, up, sensitivity=sens, tracks=list(T.KEYS)) for sens in ("careful", "balanced", "very_sensitive")}
    cands = results["balanced"]["candidates"]["flags"]; mapped = {bid for table in T.ENGINE_BEHAVIOURS.values() for bid in table}
    spread = {f["min_level"] for f in cands if f["behaviour"]["id"] in mapped}
    assert any(l <= T.ENGINE_LEVEL for l in spread) and any(l > T.ENGINE_LEVEL for l in spread)                                    # the chat can tell Level 2 from the other levels
    want = T.engine_marks(levels.view(cands, T.ENGINE_LEVEL))
    for sens, res in results.items():
        assert res["tracks"] == results["balanced"]["tracks"], sens
        assert {t["key"]: t["engine_hits"] for t in res["tracks"]} == {k: len(v) for k, v in want.items()}, sens
    assert sum(len(v) for v in want.values()) > 0


def test_the_engine_files_are_not_touched():
    from pathlib import Path
    note = (Path(__file__).resolve().parent.parent / "server" / "ptb_app" / "engine" / "VENDORED.md").read_text(encoding="utf-8")
    assert "tracks" not in note.lower()
    assert not list((Path(__file__).resolve().parent.parent / "server" / "ptb_app" / "engine").glob("*tracks*"))
