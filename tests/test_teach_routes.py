"""The routes of the teaching files from the Tracks: the tick, the slot beside the job, the check, the consent of the export, strict bodies, the other-site guard, what is written and where, the switch, and the plain words.
Everything is made up; the AI is a pretend Anthropic transport."""
from __future__ import annotations
import json, os, re, stat
from pathlib import Path

import pytest
from conftest import analyse_body, wait_job
from test_tracks_ai import CHAT, api_chat, mocked_anthropic

from ptb_app import config, review_store as RS, teach_routes, tracks_teach as TT
from ptb_app.main import store as jobs

PRIVATE = ("Anna", "Piotr", "Acme", "Warsaw", "Ted", "Marla", "Ewa", "Tesco", "ted.smith", "7700 900123", "example.org", "kill you")
BIG = "\n".join(["Ted: You never listen to me, Marla.", "Marla: I disagree, that is not true.", "Ted: Per my last email, the report is due.", "Marla: Must be nice to have free time.", "Ted: Stop blaming me.", "Marla: Okay then."] * 14)


def body(up, teach=True, **over):
    b = analyse_body(up, engine={"key": "anthropic", "model": "claude-haiku-5-5", "consent_cloud": True, "mode": "screening"}, tracks=["conflict", "passive"])
    if teach is not None: b["teach_keep"] = teach
    b.update(over); return b


def run(client, monkeypatch, text=BIG, **kw):
    sent = mocked_anthropic(monkeypatch); up = api_chat(client, text)
    r = client.post("/api/analyse", json=body(up, **kw)); assert r.status_code == 200, r.text
    j = wait_job(client, r.json()["job_id"]); assert j["state"] == "done", j
    return r.json()["job_id"], j["result"], sent


def url(path, jid, **q):
    return f"/api/teach/tracks/{path}?job_id={jid}" + "".join(f"&{k}={v}" for k, v in q.items())


def mode(p) -> int:
    return stat.S_IMODE(os.stat(p).st_mode)


# ---- the tick and the slot ------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_without_the_tick_nothing_is_kept_and_the_status_says_so(client, monkeypatch):
    jid, _res, _ = run(client, monkeypatch, teach=None)
    s = client.get(url("status", jid)); assert s.status_code == 200 and s.json()["kept"] is False and s.json()["reason"] == "not_kept" and "Tick the box on the Review step" in s.json()["text"]
    assert client.get(url("check", jid, track="conflict")).status_code == 404 and jobs.teach(jid) is None
    assert run(client, monkeypatch, teach=False)[0] and True


def test_with_the_tick_the_slot_is_kept_beside_the_job_and_the_job_answer_is_the_same(client, monkeypatch):
    jid, res, _ = run(client, monkeypatch)
    jid2, res2, _ = run(client, monkeypatch, teach=None)
    strip = lambda r: {k: v for k, v in r.items() if k != "summary"} | {"summary": {k: v for k, v in r["summary"].items() if k != "speed"}}
    assert set(res) == set(res2) and strip(res) == strip(res2)                                           # the result is the same with and without the tick
    j = client.get(f"/api/jobs/{jid}").json(); assert set(j) == {"state", "progress", "result", "estimate_seconds"} and "teach" not in j
    assert not [x for x in ('"msgs"', '"seed"', "masked_for_teacher", '"conf"', '"teacher"') if x in json.dumps(j)]
    s = client.get(url("status", jid)).json()
    assert s["kept"] is True and s["can_teach"] is True and s["refusal"] is None and s["teacher"]["engine"] == "anthropic" and s["messages"] > 0 and s["windows"] >= 1 and s["minutes"] == 60 and s["min_to_show"] == 10
    assert [t["key"] for t in s["tracks"]] == ["conflict", "passive"] and s["few"] and "many hundreds" in s["few"]
    assert s["consent_text"] == teach_routes.EXPORT_CONSENT_TEXT and "Anthropic's terms may limit using Claude's answers to train another model. Read them before you train." in s["consent_text"]
    assert not [x for x in PRIVATE if x in json.dumps(s)]


def test_the_word_rules_keep_nothing_even_with_the_tick(client):
    up = api_chat(client, BIG); r = client.post("/api/analyse", json=analyse_body(up, tracks=["conflict"], teach_keep=True)); assert r.status_code == 200
    jid = r.json()["job_id"]; wait_job(client, jid)
    assert jobs.teach(jid) is None and client.get(url("status", jid)).json()["kept"] is False


def test_a_run_with_no_track_keeps_nothing(client, monkeypatch):
    jid, _res, _ = run(client, monkeypatch, tracks=[]); assert jobs.teach(jid) is None


def test_the_tick_field_is_strict(client, monkeypatch):
    mocked_anthropic(monkeypatch); up = api_chat(client, BIG)
    for bad in ("yes", 1, [True], {"a": 1}): assert client.post("/api/analyse", json=body(up, teach=bad)).status_code == 422, bad
    est = {k: v for k, v in body(up).items() if k in ("upload_id", "timeframe", "volume", "engine", "tracks")} | {"teach_keep": True}
    assert client.post("/api/estimate", json=est).status_code == 422                                      # not part of the estimate


def test_the_slot_goes_with_the_job_after_stop_and_after_an_hour(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch); assert jobs.teach(jid)
    assert client.delete(f"/api/jobs/{jid}").status_code == 200 and jobs.teach(jid) is None and client.get(url("status", jid)).status_code == 404
    jid2, _r, _ = run(client, monkeypatch); assert jobs.teach(jid2)
    monkeypatch.setattr(config, "EXPIRY_SECONDS", -1); assert jobs.teach(jid2) is None
    assert client.get(url("status", jid2)).status_code == 404


def test_the_person_can_forget_the_slot_now_and_the_results_stay(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch)
    r = client.delete(f"/api/teach/tracks?job_id={jid}"); assert r.json() == {"ok": True, "forgot": True} and jobs.teach(jid) is None
    assert client.delete(f"/api/teach/tracks?job_id={jid}").json() == {"ok": True, "forgot": False}
    assert client.get(f"/api/jobs/{jid}").json()["state"] == "done" and client.get(url("status", jid)).json()["kept"] is False


# ---- the check ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_rows_are_masked_and_hold_no_strength_until_answered(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch, text=CHAT)
    c = client.get(url("check", jid, track="conflict")).json()
    assert c["track"] == "conflict" and c["total"] >= 1 and c["rows"] and all(set(r) == {"n", "marked", "before", "who", "text", "answer"} for r in c["rows"])
    assert not [x for x in PRIVATE if x in json.dumps(c)] and "[name]" in json.dumps(c) or "[email]" in json.dumps(c)
    assert c == client.get(url("check", jid, track="conflict")).json()                                    # the same list on a reload
    r = c["rows"][0]
    a = client.put("/api/teach/tracks/check", json={"job_id": jid, "track": "conflict", "n": r["n"], "answer": "right" if r["marked"] else "add"}); assert a.status_code == 200 and a.json()["checked"] == 1
    again = client.get(url("check", jid, track="conflict")).json()["rows"][0]; assert again["answer"] in ("right", "add") and "strength" in again


def test_an_answer_must_fit_the_message_and_the_bodies_are_strict(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch)
    rows = client.get(url("check", jid, track="conflict", limit=20)).json()["rows"]; marked = next(r for r in rows if r["marked"]); unmarked = next(r for r in rows if not r["marked"])
    put = lambda **kw: client.put("/api/teach/tracks/check", json={"job_id": jid, "track": "conflict", **kw})
    assert put(n=marked["n"], answer="add").status_code == 422 and put(n=unmarked["n"], answer="right").status_code == 422 and put(n=99999, answer="add").status_code == 422
    for bad in ({"n": 1, "answer": "maybe"}, {"n": "1", "answer": "right"}, {"n": 0, "answer": "right"}, {"n": 1, "answer": "right", "extra": 1}, {"answer": "right"}):
        assert put(**bad).status_code == 422, bad
    assert client.put("/api/teach/tracks/check", json={"job_id": jid, "track": "anger", "n": 1, "answer": "right"}).status_code == 422
    assert put(n=marked["n"], answer="wrong").status_code == 200 and put(n=marked["n"], answer=None).status_code == 200 and jobs.teach(jid)["answers"]["conflict"] == {}
    assert client.get(url("check", jid, track="empathy")).status_code == 422                               # a track that was not read
    for q in ("&offset=-1", "&limit=0", "&limit=99", "&track=anger"): assert client.get(url("check", jid, track="conflict") + q).status_code == 422, q


def test_the_agreement_comes_from_ten_checked_marks_in_words_that_say_agreed(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch, text=BIG * 3)
    slot = jobs.teach(jid); marks = sorted(slot["conf"]["conflict"])[:10]; assert len(marks) == 10
    for k, n in enumerate(marks):
        r = client.put("/api/teach/tracks/check", json={"job_id": jid, "track": "conflict", "n": n, "answer": "right" if k < 8 else "wrong"}); assert r.status_code == 200, r.text
        if k == 8: assert r.json()["tracks"][0]["agreement"] is None
    s = client.get(url("status", jid)).json(); a = s["tracks"][0]["agreement"]
    assert a == {"agreed": 8, "of": 10, "text": "You agreed with 8 of 10 marks you checked."} and s["checked"] == 10
    assert not re.search(r"accura|verdict|diagnos|precision|recall", json.dumps(s), re.I)


def test_the_sample_shows_windows_as_they_would_be_written(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch, text=CHAT); w = client.get(url("sample", jid)).json()["windows"]
    assert 1 <= len(w) <= 3 and all(set(x) == {"lines", "answer"} and json.loads(x["answer"])["seen"] for x in w) and not [x for x in PRIVATE if x in json.dumps(w)]


# ---- the export -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_export_needs_the_tick_and_writes_nothing_without_it(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch)
    for b in ({"job_id": jid}, {"job_id": jid, "consent": False}):
        r = client.post("/api/teach/tracks/export", json=b); assert r.status_code == 400 and r.json()["code"] == "consent_required"
    assert not RS.exports_dir().exists() and not RS.db_path().exists()
    for bad in ({"job_id": jid, "consent": "yes"}, {"job_id": jid, "consent": True, "extra": 1}, {}):
        assert client.post("/api/teach/tracks/export", json=bad).status_code == 422


def test_the_export_writes_the_files_and_the_chat_code_file_and_says_where(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch, text=BIG * 6)
    assert not RS.db_path().exists()
    r = client.post("/api/teach/tracks/export", json={"job_id": jid, "consent": True}); assert r.status_code == 200, r.text
    d = r.json(); folder = Path(d["folder"]); assert d["ok"] and folder.parent == RS.exports_dir() and mode(folder) == 0o700 and RS.db_path().exists()
    assert sorted(d["files"]) == sorted(["train.jsonl", "valid.jsonl", "eval.jsonl", "manifest.json", "README.txt", "Modelfile.example"]) and all(mode(folder / n) == 0o600 for n in d["files"])
    n = d["counts"]["train"] + d["counts"]["valid"] + d["counts"]["eval"]; assert n >= 1 and d["side"] in ("train", "valid", "eval") and d["few"] and "Teaching a model usually needs many hundreds" in d["few"]
    assert sum(len((folder / f).read_text().splitlines()) for f in ("train.jsonl", "valid.jsonl", "eval.jsonl")) == n
    assert d["manifest"]["teacher"]["engine"] == "anthropic" and d["manifest"]["label_source"] == "model" and d["statement"].startswith("Not proven.")
    side_file = {"train": "train.jsonl", "valid": "valid.jsonl", "eval": "eval.jsonl"}[d["side"]]; assert (folder / side_file).read_text().strip()
    assert RS.store.count() == 0 and not RS.store.consent_given()                                           # no review was made and no consent to keep reviews was given
    again = client.post("/api/teach/tracks/export", json={"job_id": jid, "consent": True}).json(); assert again["folder"] != d["folder"] and again["manifest"]["counts"]["train"] == d["counts"]["train"]
    assert json.loads(Path(again["folder"], "manifest.json").read_text())["split"]["decided_by"] == "chat_code"


def test_the_same_chat_is_on_the_same_side_when_it_is_read_again(client, monkeypatch):
    sides = set()
    for _ in range(2):
        jid, _r, _ = run(client, monkeypatch, text=BIG * 6, volume={"mode": "all"})
        sides.add(client.post("/api/teach/tracks/export", json={"job_id": jid, "consent": True}).json()["side"])
    assert len(sides) == 1


def test_no_file_holds_a_name_a_contact_or_the_danger_line(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch, text=CHAT * 3); d = client.post("/api/teach/tracks/export", json={"job_id": jid, "consent": True}).json(); assert d["ok"], d
    allt = "".join(p.read_text() for p in Path(d["folder"]).iterdir() if p.suffix in (".jsonl", ".json", ".txt"))
    assert not [x for x in PRIVATE if x in allt] and "[message withheld]" in allt


def test_a_teacher_that_may_not_teach_is_refused_in_plain_words_and_nothing_is_written(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch); jobs.teach(jid)["teacher"]["engine"] = "openai"
    r = client.post("/api/teach/tracks/export", json={"job_id": jid, "consent": True}); assert r.status_code == 422 and r.json()["code"] == "not_claude" and not RS.exports_dir().exists()
    s = client.get(url("status", jid)).json(); assert s["can_teach"] is False and s["refusal"]["code"] == "not_claude"
    jobs.teach(jid)["teacher"]["engine"] = "ollama"; assert client.post("/api/teach/tracks/export", json={"job_id": jid, "consent": True}).json()["code"] == "local_teacher"


def test_an_export_for_a_job_that_is_gone_or_running_is_an_error_without_an_echo(client):
    r = client.post("/api/teach/tracks/export", json={"job_id": "no-such-job", "consent": True}); assert r.status_code == 404 and r.json()["code"] == "job_not_found" and "no-such-job" not in r.text
    assert client.get(url("status", "no-such-job")).status_code == 404 and client.put("/api/teach/tracks/check", json={"job_id": "x", "track": "conflict", "n": 1, "answer": "right"}).status_code == 404


def test_every_writing_route_refuses_another_site(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch)
    for method, path, kw in (("PUT", "/api/teach/tracks/check", {"json": {"job_id": jid, "track": "conflict", "n": 1, "answer": "add"}}), ("POST", "/api/teach/tracks/export", {"json": {"job_id": jid, "consent": True}}),
                             ("DELETE", f"/api/teach/tracks?job_id={jid}", {})):
        r = client.request(method, path, headers={"Sec-Fetch-Site": "cross-site"}, **kw); assert r.status_code == 403 and r.json()["code"] == "forbidden", path
    assert jobs.teach(jid) and not RS.exports_dir().exists()


def test_delete_all_removes_the_teaching_files_and_the_status_counts_them(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch, text=BIG * 6); d = client.post("/api/teach/tracks/export", json={"job_id": jid, "consent": True}).json()
    assert client.get("/api/review/status").json()["exports_folder"] == str(RS.exports_dir())
    r = client.delete("/api/review"); assert r.json()["exports_deleted"] == 1 and not Path(d["folder"]).exists()


def test_the_switch_turns_the_feature_off(client, monkeypatch):
    monkeypatch.setenv("PTB_REVIEW", "0")
    jid, _r, _ = run(client, monkeypatch); assert jobs.teach(jid) is None                                   # nothing is held when the feature is off
    assert client.get(url("status", jid)).json() == {"enabled": False, "kept": False}
    assert client.get(url("check", jid, track="conflict")).status_code == 404 and client.post("/api/teach/tracks/export", json={"job_id": jid, "consent": True}).status_code == 404
    assert client.get("/api/teach/tracks/guide").status_code == 404


def test_the_guide_route_gives_the_steps(client):
    g = client.get("/api/teach/tracks/guide").json(); assert g["title"] == TT.guide()["title"] and len(g["steps"]) == 7 and "Nothing in this how-to was run" in g["not_run"]


def test_the_words_of_the_routes_are_plain():
    words = [teach_routes.EXPORT_CONSENT_TEXT, teach_routes.KEEP_TEXT, TT.LEGAL, TT.OTHERS, TT.STATEMENT, TT.CONTAINS, TT.few_text(7), TT.few_text(1)]
    ban = re.compile(r"accuracy|verdict|diagnos|toxic person|threshold|held-out|blind|kappa|\bF1\b|precision|recall", re.I)
    for t in words:
        assert not ban.search(t), t
        for sent in re.split(r"(?<=[.!?])\s+", t): assert len(sent.split()) <= 30, sent
    for why in (TT.Refused("x", "").text,):
        assert why == ""


def test_the_readme_lists_every_teach_route():
    readme = (Path(__file__).resolve().parent.parent / "README.md").read_text("utf-8")
    assert "## Teaching files from the Tracks" in readme
    for r in teach_routes.router.routes: assert r.path in readme, r.path


def test_the_page_and_the_server_say_the_ticks_in_the_same_words():
    wording = (Path(__file__).resolve().parent.parent / "web" / "js" / "wording.js").read_text("utf-8")
    page = lambda name: re.search(rf"export const {name} = ([\"'])(.*?)\1;\n", wording, re.S).group(2).replace("\\'", "'")
    assert page("TEACH_TICK") == teach_routes.KEEP_TEXT
    assert page("TEACH_CONSENT") == teach_routes.EXPORT_CONSENT_TEXT


def test_the_sentences_that_became_untrue_say_teaching_files_too(client):
    root = Path(__file__).resolve().parent.parent
    assert "Nothing is stored unless you keep your reviews, make teaching files or save your organization setup." in (root / "web" / "js" / "ui.js").read_text("utf-8")          # the line moved from the strip under the header into About
    from ptb_app import chat_topics
    assert "Nothing is stored except your reviews, teaching files and saved setup." in chat_topics.privacy_text()


# ---- the independent review of 2026-11-03 ---------------------------------------------------------------------------------------------------------------------------------------------

def test_the_side_of_a_chat_does_not_change_when_the_upload_is_gone_or_the_chat_has_grown(client, monkeypatch):
    """The code of a chat is made at run time from the start of the whole chat (slot["material"]), so a gone upload or a longer export of the same chat gives the same code and the same side."""
    jid, _r, _ = run(client, monkeypatch, text=BIG * 6)
    assert jobs.teach(jid)["material"].startswith("teach:")
    first = client.post("/api/teach/tracks/export", json={"job_id": jid, "consent": True}).json()
    for uid in list(jobs._uploads): jobs.forget_upload(uid)                                                 # the upload expires: only the job is left
    assert not jobs._uploads
    second = client.post("/api/teach/tracks/export", json={"job_id": jid, "consent": True}).json()
    assert first["side"] == second["side"] and first["counts"] == second["counts"]
    jid2, _r2, _ = run(client, monkeypatch, text=BIG * 6 + "\nTed: And one more thing, Marla.\nMarla: Not again, Ted.\n" * 15)            # the same chat, 30 messages longer
    assert jobs.teach(jid2)["material"] == jobs.teach(jid)["material"]
    assert client.post("/api/teach/tracks/export", json={"job_id": jid2, "consent": True}).json()["side"] == first["side"]


def test_a_speaker_who_spoke_only_before_the_time_frame_is_hidden_in_the_files_too(client, monkeypatch):
    text = "Wilhelmina: Hello everyone, it is Wilhelmina here.\n" + BIG * 6
    jid, _r, _ = run(client, monkeypatch, text=text, volume={"mode": "last", "n": 40})
    d = client.post("/api/teach/tracks/export", json={"job_id": jid, "consent": True}).json(); assert d["ok"], d
    allt = "".join(p.read_text() for p in Path(d["folder"]).iterdir() if p.suffix in (".jsonl", ".json", ".txt"))
    assert "Wilhelmina" not in allt
    slot_text = json.dumps(jobs.teach(jid)["msgs"]); assert "Wilhelmina" not in slot_text


def test_a_post_whose_origin_is_another_site_is_refused_also_when_the_browser_sends_no_fetch_header(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch)
    r = client.post("/api/teach/tracks/export", json={"job_id": jid, "consent": True}, headers={"Origin": "http://evil.example"}); assert r.status_code == 403 and r.json()["code"] == "forbidden"
    assert not RS.exports_dir().exists()
    ok = client.post("/api/teach/tracks/export", json={"job_id": jid, "consent": True}, headers={"Origin": "http://testserver", "Host": "testserver"}); assert ok.status_code == 200, ok.text
    q = client.put("/api/teach/tracks/check", json={"job_id": jid, "track": "conflict", "n": 1, "answer": "add"}, headers={"Origin": "http://evil.example"}); assert q.status_code == 403
