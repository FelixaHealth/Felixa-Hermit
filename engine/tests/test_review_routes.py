"""The review routes: shapes, consent, masking, closed lists, 404 and 422 without an echo, the switch, the teaching files, the test against my reviews, deleting."""
import json, os, stat, time

import pytest
from reviewfixtures import SECRETS, body, db_text, finished_job, first_flag, first_pattern, seed
from test_plain_language import check, strings
from test_review_eval import FakeAI, use

from ptb_app import callers, config, review_eval as RE, review_export as RX, review_store as RS, review_vocab as V
from ptb_app.store import store as jobs

CANARY = "CANARYECHO123"


def mode(p) -> int:
    return stat.S_IMODE(os.stat(p).st_mode)


def post(client, jid, item_type, item, verdict="right", reasons=("quote_shows_it",), **over):
    return client.post("/api/review", json=body(jid, item_type, item, verdict, reasons, **over))


@pytest.fixture()
def job():
    uid, jid, res = finished_job(); return uid, jid, res


def with_hints(jid, res):
    """The same job with two hints, as an AI run would have (the shape of hints.finish)."""
    ev = lambda ns: [{"n": n, "who": "Marcus", "at": None, "text": [m for m in res["flags"][0]["evidence"] if m["n"] == n][0]["text"] if n in (6, 14) else "x"} for n in ns]
    hints = [{"category_id": "cat7", "category_key": "pressure", "category_name": "Boundaries and Autonomy", "what_we_noticed": "Asked again after a no.", "strength": 2, "kind": "hint", "evidence": ev([6, 14]), "counter_evidence": "", "in_focus": True},
             {"category_id": "cat7", "category_key": "pressure", "category_name": "Boundaries and Autonomy", "what_we_noticed": "Again.", "strength": 1, "kind": "hint", "evidence": ev([14]), "counter_evidence": "", "in_focus": True}]
    for i, h in enumerate(hints): h["min_level"] = 3 + i % 2                                                                # as the sensitivity meter gives them: Level 3 and Level 4
    jobs.finish(jid, dict(res, hints=hints, candidates=dict(res.get("candidates") or {}, hints=hints))); return hints


# ---- status and vocabulary ---------------------------------------------------------------------------------------------------------------------------------------------------------

def test_status_says_where_reviews_go_and_makes_nothing(client):
    r = client.get("/api/review/status"); assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    s = r.json()
    assert s["enabled"] is True and s["consent_given"] is False and s["count"] == 0 and s["reviewer"] == "Me" and s["consent_text"] == RS.CONSENT_TEXT and s["exists"] is False and s["problem"] is None
    assert s["folder"] == str(RS.data_dir()) and s["file"] == "ptb_reviews.db" and s["path"] == str(RS.db_path()) and s["exports_folder"] == str(RS.exports_dir()) and s["min_to_teach"] == 30
    assert s["storage_text"].startswith("Nothing is saved yet.") and str(RS.db_path()) in s["storage_text"] and "The file is not sent anywhere." in s["storage_text"] and "Nothing is sent anywhere" not in s["storage_text"]
    assert not RS.data_dir().exists()
    client.post("/api/review", json={})                                                                                    # even a refused request makes nothing
    assert not RS.data_dir().exists()


def test_vocab_is_the_four_verdicts_and_their_reasons_and_nothing_else(client):
    v = client.get("/api/review/vocab").json()
    assert [(x["key"], x["code"], x["label"], x["shortcut"]) for x in v["verdicts"]] == [("right", "right", "Right", "1"), ("partly", "partly", "Partly right", "2"), ("wrong", "wrong", "Wrong", "3"), ("not_sure", "not_sure", "Not sure", "4")]
    assert [r["label"] for r in v["verdicts"][0]["reasons"]] == ["The quote shows it", "The pattern repeats", "The mechanism fits"]
    assert [r["label"] for r in v["verdicts"][1]["reasons"]] == ["Real but too strong", "Real but too weak", "Right idea, wrong person", "Needs more context"]
    assert [r["label"] for r in v["verdicts"][2]["reasons"]] == ["Friendly or joking", "Normal request", "Not what the words mean", "Wrong person", "Quote taken out of context", "Just a media or system line"]
    assert [r["label"] for r in v["verdicts"][3]["reasons"]] == ["Need earlier messages", "Need to know the people", "Cannot tell"]
    assert v["max_reasons"] == 3 and v["min_reasons"] == 0 and v["item_types"] == ["flag", "hint", "pattern"] and v["reasons"]["wrong"] == v["verdicts"][2]["reasons"]
    assert all("free" not in k for k in v)


def test_the_whole_feature_can_be_switched_off(client, monkeypatch, job):
    uid, jid, res = job; monkeypatch.setenv("PTB_REVIEW", "0")
    assert client.get("/api/review/status").json() == {"enabled": False, "consent_given": False, "count": 0}
    gone = [client.get("/api/review/vocab"), client.post("/api/review", json=body(jid, "flag", first_flag(res))), client.get(f"/api/review/session?job_id={jid}"), client.get("/api/review/stats"), client.get("/api/review/list"),
            client.get("/api/review/guide"), client.get("/api/review/export"), client.post("/api/review/export"), client.post("/api/review/evaluate"), client.get("/api/review/evaluate/x"), client.delete("/api/review"),
            client.delete("/api/review/1"), client.get(f"/api/review/context?job_id={jid}&item_type=flag&item_key=F01")]
    assert [r.status_code for r in gone] == [404] * len(gone) and all(r.json() == {"code": "not_found", "message": "Not found."} for r in gone) and not RS.data_dir().exists()
    monkeypatch.delenv("PTB_REVIEW"); assert client.get("/api/review/status").json()["enabled"] is True


# ---- one review -------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_without_the_tick_the_answer_is_not_kept_and_nothing_is_written(client, job):
    uid, jid, res = job; f = first_flag(res)
    r = post(client, jid, "flag", f, "wrong", ["friendly_or_joking"]); assert r.status_code == 200
    assert r.json() == {"ok": True, "saved": False, "id": None, "created": False, "verdict": "wrong", "reasons": ["friendly_or_joking"], "consent_given": False, "count": 0,
                        "item": {"type": "flag", "key": "F01", "ref": f["key"], "name": "Guilt appeal attached to a request"}, "engine": {"key": "rules", "model": None, "mode": None},
                        "agreement": {"engine_level": 3, "engine_confidence": 0.95, "engine_band": "very_likely", "agrees": False, "text": "You see it differently."}}
    assert not RS.data_dir().exists() and client.get("/api/review/status").json()["count"] == 0


def test_with_the_tick_the_review_is_kept_and_the_tick_is_remembered(client, job):
    uid, jid, res = job; f = first_flag(res)
    r = post(client, jid, "flag", f, "right", ["quote_shows_it", "mechanism_fits"], consent=True, reviewer="Sam Lee").json()
    assert r["saved"] is True and r["id"] == 1 and r["created"] is True and r["consent_given"] is True and r["count"] == 1 and r["reviewer"] == "Sam Lee" and r["kept"] == {"quotes": 2, "context": 2, "withheld": 1}
    assert r["agreement"] == {"engine_level": 3, "engine_confidence": 0.95, "engine_band": "very_likely", "agrees": True, "text": "You and the engine agree."} and r["reasons"] == ["quote_shows_it", "mechanism_fits"]
    assert mode(RS.data_dir()) == 0o700 and mode(RS.db_path()) == 0o600
    s = client.get("/api/review/status").json(); assert s["consent_given"] is True and s["count"] == 1 and s["reviewer"] == "Sam Lee" and s["exists"] is True and s["storage_text"].startswith("Your reviews are kept in one file on this computer:")
    r2 = post(client, jid, "pattern", first_pattern(res), "partly", ["too_strong"]).json()                            # no tick needed any more; the name is the last one used
    assert r2["saved"] is True and r2["id"] == 2 and r2["reviewer"] == "Sam Lee" and r2["agreement"]["agrees"] is False and r2["item"]["type"] == "pattern" and r2["agreement"]["engine_band"] == "clear"


def test_the_tick_has_a_second_name(client, job):
    uid, jid, res = job; r = post(client, jid, "flag", first_flag(res), consent_keep=True).json(); assert r["saved"] is True


def test_a_change_of_verdict_changes_the_review_and_the_last_one_counts(client, job):
    uid, jid, res = job; f = first_flag(res)
    a = post(client, jid, "flag", f, "right", ["quote_shows_it"], consent=True).json()
    b = post(client, jid, "flag", f, "wrong", ["normal_request"]).json()
    assert a["id"] == b["id"] == 1 and a["created"] is True and b["created"] is False and b["count"] == 1 and b["agreement"]["agrees"] is False
    s = client.get(f"/api/review/session?job_id={jid}").json(); assert s["count"] == 1 and s["items"][0]["verdict"] == "wrong" and s["items"][0]["reasons"] == ["normal_request"]
    st = client.get("/api/review/stats").json(); assert st["totals"]["wrong"] == 1 and st["totals"]["right"] == 0 and st["totals"]["reviews"] == 1


def test_not_sure_and_partly_with_more_context_say_nothing_about_agreement(client, job):
    uid, jid, res = job; f = first_flag(res)
    ns = post(client, jid, "flag", f, "not_sure", ["cannot_tell"], consent=True).json(); assert ns["saved"] and ns["agreement"]["agrees"] is None and ns["agreement"]["text"] == ""
    pm = post(client, jid, "flag", f, "partly", ["needs_more_context"]).json(); assert pm["agreement"]["agrees"] is None
    pw = post(client, jid, "flag", f, "partly", ["too_weak"]).json(); assert pw["agreement"]["agrees"] is False
    assert post(client, jid, "flag", f, "right", []).json()["reasons"] == [] and client.get("/api/review/stats").json()["totals"]["reviews"] == 1


def test_the_run_has_two_names_and_exactly_one_is_needed(client, job):
    uid, jid, res = job; f = first_flag(res); b = body(jid, "flag", f); del b["job_id"]
    assert client.post("/api/review", json=dict(b, run_ref=jid, consent=True)).json()["saved"] is True
    assert client.post("/api/review", json=dict(b, run_ref=jid, job_id=jid)).status_code == 200
    assert client.post("/api/review", json=dict(b, run_ref=jid, job_id=jid + "x")).status_code == 422 and client.post("/api/review", json=b).status_code == 422


def test_an_item_can_be_named_the_way_the_page_has_it(client, job):
    uid, jid, res = job; f = first_flag(res); p = first_pattern(res); hints = with_hints(jid, res)
    first = lambda b: client.post("/api/review", json=dict(b, consent=True))
    assert first({"job_id": jid, "item_type": "flag", "item_key": "F01", "verdict": "right", "reasons": []}).json()["item"]["ref"] == f["key"]                          # the behaviour: the strongest of them
    assert first({"job_id": jid, "item_type": "flag", "item_key": f["key"], "verdict": "right", "reasons": []}).json()["item"]["key"] == "F01"                          # the flag's own key
    assert first({"job_id": jid, "item_type": "pattern", "item_key": p["id"], "verdict": "right", "reasons": []}).json()["item"]["ref"] == p["uid"]                      # the pattern's number
    assert first({"job_id": jid, "item_type": "pattern", "item_key": p["key"], "item_ref": p["uid"], "verdict": "right", "reasons": []}).json()["item"]["key"] == "guilt_cycle"
    h = first({"job_id": jid, "item_type": "hint", "item_key": "pressure", "verdict": "partly", "reasons": ["too_weak"]}).json(); assert h["item"] == {"type": "hint", "key": "pressure", "ref": "pressure-6", "name": "Boundaries and Autonomy"}
    assert h["agreement"]["engine_level"] == 2 and h["agreement"]["engine_confidence"] is None and h["agreement"]["engine_band"] is None
    assert first({"job_id": jid, "item_type": "hint", "item_key": "1", "verdict": "right", "reasons": []}).json()["item"]["ref"] == "pressure-14"                              # the hint's place in the list
    assert first({"job_id": jid, "item_type": "hint", "item_key": "pressure", "item_ref": "pressure-14-2", "verdict": "right", "reasons": []}).status_code == 404
    assert client.get("/api/review/status").json()["count"] == 4                                                         # the flag, the pattern and the two hints: the same item named twice is one review


def test_a_first_look_of_a_running_job_can_be_reviewed(client):
    uid, jid, res = finished_job(); j2 = jobs.new_job(uid)
    assert post(client, j2, "flag", first_flag(res)).status_code == 409 and post(client, j2, "flag", first_flag(res)).json() == {"code": "result_not_ready", "message": "There is no result to review yet. Try again in a moment."}
    jobs.set_partial(j2, dict(res, stage="rules")); r = post(client, j2, "flag", first_flag(res), "right", [], consent=True).json()
    assert r["saved"] is True and r["engine"] == {"key": "rules", "model": None, "mode": None}
    jobs.fail(j2, "claude_cli_login", "x"); assert post(client, j2, "flag", first_flag(res), "wrong", ["normal_request"]).json()["created"] is False       # a run that ended in an error keeps its first look
    j3 = jobs.new_job(uid); jobs.fail(j3, "internal", "x"); assert post(client, j3, "flag", first_flag(res)).status_code == 409


def test_the_engine_of_the_result_is_what_the_review_says(client):
    uid, jid, res = finished_job(); ai = dict(res, stage="final", summary=dict(res["summary"], engine_used={"key": "ollama", "model": "qwen2.5:7b", "llm_read": 40, "mode": "quick"})); jobs.finish(jid, ai)
    r = post(client, jid, "flag", first_flag(res), consent=True).json(); assert r["engine"] == {"key": "ollama", "model": "qwen2.5:7b", "mode": "quick"}
    row = RS.store.rows()[0]; assert row["engine"] == {"key": "ollama", "model": "qwen2.5:7b", "mode": "quick"} and row["versions"]["engine"] == "ptb-engine-1.0.0" and set(row["versions"]) == {"app", "engine", "cues", "risk"} and row["engine_level"] == 3 and row["engine_confidence"] == 0.95


def test_a_review_from_the_other_engine_of_the_same_chat_is_another_review_and_each_session_shows_its_own(client):
    uid, jid, res = finished_job(); j2 = jobs.new_job(uid)
    jobs.finish(j2, dict(res, summary=dict(res["summary"], engine_used={"key": "ollama", "model": "m", "llm_read": 10})))
    a = post(client, jid, "flag", first_flag(res), "right", [], consent=True).json(); b = post(client, j2, "flag", first_flag(res), "wrong", ["normal_request"]).json()
    assert a["id"] != b["id"] and client.get("/api/review/status").json()["count"] == 2
    assert [i["verdict"] for i in client.get(f"/api/review/session?job_id={jid}").json()["items"]] == ["right"] and [i["verdict"] for i in client.get(f"/api/review/session?job_id={j2}").json()["items"]] == ["wrong"]
    assert len({r["run_hash"] for r in RS.store.rows()}) == 1                                                       # the same chat is one run


# ---- what is kept ------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_review_file_holds_none_of_the_secrets_of_the_chat(client, job):
    uid, jid, res = job; with_hints(jid, res)
    n = 0
    for f in res["flags"]: n += post(client, jid, "flag", f, "wrong", ["friendly_or_joking"], consent=True).json()["saved"]
    for p in res["patterns"]: n += post(client, jid, "pattern", p, "right", ["mechanism_fits"]).json()["saved"]
    n += client.post("/api/review", json={"job_id": jid, "item_type": "hint", "item_key": "pressure", "verdict": "right", "reasons": []}).json()["saved"]
    assert n == len(res["flags"]) + len(res["patterns"]) + 1 > 20
    stored = db_text() + json.dumps(client.get("/api/review/list?limit=200").json()) + json.dumps(client.get("/api/review/stats").json())
    for secret in ("Marcus", "Priya", "Dana", SECRETS["email"], SECRETS["phone"], SECRETS["link"], SECRETS["handle"], SECRETS["third"], SECRETS["danger"], SECRETS["pasted"], "I said I can't"):
        assert secret not in stored, secret
    assert "[email]" in stored and "[phone]" in stored and "[link]" in stored and "[handle]" in stored and "[name]" in stored and "[message withheld]" in stored and "[pasted text]" in stored
    assert "Come on" not in db_text() or "Come on P" in db_text()


def test_the_page_never_sends_text_and_the_server_never_takes_any(client, job):
    uid, jid, res = job; f = first_flag(res)
    for extra in ({"excerpts": ["x"]}, {"text": "x"}, {"quote": "x"}, {"note": "x"}, {"comment": "x"}, {"context_before": []}, {"engine": {"key": "rules"}}, {"engine_level": 5}, {"run_hash": "abc"}):
        assert client.post("/api/review", json=dict(body(jid, "flag", f, consent=True), **extra)).status_code == 422, extra
    assert not RS.data_dir().exists()


def test_without_the_chat_in_memory_the_quotes_come_from_the_result_and_are_masked(client, job):
    uid, jid, res = job; client.delete(f"/api/uploads/{uid}")
    r = post(client, jid, "flag", first_flag(res), "right", [], consent=True).json()
    assert r["saved"] is True and r["kept"] == {"quotes": 2, "context": 0, "withheld": 0}
    for secret in ("Marcus", SECRETS["email"], SECRETS["phone"], SECRETS["link"], SECRETS["handle"], SECRETS["third"]): assert secret not in db_text()


def test_the_list_shows_what_is_kept_masked_and_can_be_paged(client, job):
    uid, jid, res = job
    for f in res["flags"][:4]: post(client, jid, "flag", f, "right", [], consent=True)
    ls = client.get("/api/review/list").json(); assert ls["total"] == 4 and ls["limit"] == 50 and ls["offset"] == 0 and [r["id"] for r in ls["reviews"]] == [4, 3, 2, 1]
    r = ls["reviews"][0]; assert set(r) == {"id", "created_at", "updated_at", "reviewer", "item_type", "item_key", "item_ref", "engine", "versions", "engine_level", "engine_confidence", "engine_band", "verdict", "reasons", "excerpts", "context_before",
                                            "run", "name", "agreement"} and len(r["run"]) == 8 and r["excerpts"] and all(q["who"].startswith("P") for q in r["excerpts"])
    assert [r["id"] for r in client.get("/api/review/list?limit=2&offset=1").json()["reviews"]] == [3, 2] and client.get("/api/review/list?offset=10").json()["reviews"] == []
    for bad in ("limit=0", "limit=201", "limit=x", "offset=-1", "offset=x"): assert client.get(f"/api/review/list?{bad}").status_code == 422


def test_the_page_can_ask_for_the_messages_of_an_item_with_the_two_before(client, job):
    uid, jid, res = job; f = first_flag(res)
    r = client.get(f"/api/review/context?job_id={jid}&item_type=flag&item_key=F01&item_ref={f['key']}"); assert r.status_code == 200
    j = r.json(); assert j["item"] == {"type": "flag", "key": "F01", "ref": f["key"], "name": "Guilt appeal attached to a request"} and j["has_context"] is True
    assert [(m["n"], m["role"], m["kind"]) for m in j["messages"]] == [(4, "context", "withheld"), (5, "context", "pasted"), (6, "evidence", "text"), (14, "evidence", "text")]
    assert j["messages"][0]["text"] == "[message withheld]" and j["messages"][1]["text"] == "[pasted text]" and j["messages"][2]["who"] == "Marcus" and SECRETS["email"] in j["messages"][2]["text"]        # the person's own text, on their own page
    assert SECRETS["danger"] not in r.text and SECRETS["pasted"] not in r.text and set(j["messages"][2]) == {"n", "who", "at", "text", "role", "kind"}
    assert not RS.data_dir().exists()                                                                                  # looking is never saving
    assert client.get(f"/api/review/context?job_id={jid}&item_type=flag&item_key=Z99").status_code == 404 and client.get("/api/review/context?job_id=nope&item_type=flag&item_key=F01").status_code == 404
    assert client.get(f"/api/review/context?job_id={jid}&item_type=person&item_key=F01").status_code == 422 and client.get("/api/review/context").status_code == 422


# ---- refusals, and never an echo -----------------------------------------------------------------------------------------------------------------------------------------------

def test_missing_things_are_a_404_with_fixed_words(client, job):
    uid, jid, res = job; f = first_flag(res)
    r = client.post("/api/review", json=dict(body("nojob" + CANARY, "flag", f))); assert r.status_code == 404 and r.json() == {"code": "job_not_found", "message": "That result is gone. Please run the analysis again."}
    r = client.post("/api/review", json=dict(body(jid, "flag", f), item_key=CANARY, item_ref=None)); assert r.status_code == 404 and r.json() == {"code": "item_not_found", "message": "Felixa could not find that item in the results."}
    r = client.post("/api/review", json=dict(body(jid, "flag", f), item_ref=CANARY)); assert r.status_code == 404 and CANARY not in r.text
    r = client.post("/api/review", json=dict(body(jid, "hint", {"category_key": "trust"}))); assert r.status_code == 404                                  # this result has no hints
    assert client.get(f"/api/review/session?job_id=nojob{CANARY}").status_code == 404 and CANARY not in client.get(f"/api/review/session?job_id=nojob{CANARY}").text


@pytest.mark.parametrize("change", [
    {"verdict": "agree"}, {"verdict": 3}, {"verdict": None}, {"item_type": "person"}, {"item_type": 1}, {"reasons": ["friendly_or_joking"]}, {"reasons": "quote_shows_it"}, {"reasons": [1]}, {"reasons": ["quote_shows_it", "pattern_repeats", "mechanism_fits", "x"]},
    {"reasons": [CANARY]}, {"reasons": ["quote_shows_it"] * 4}, {"reasons": ["x" * 80]}, {"reviewer": CANARY + "@x.com"}, {"reviewer": "x" * 25}, {"reviewer": 5}, {"item_key": ""}, {"item_key": "k" * 121}, {"item_key": 5},
    {"consent": "yes"}, {"consent": 1}, {"job_id": ""}, {"job_id": "j" * 65}, {"job_id": 5}, {"unknown": CANARY}, {"verdict": CANARY}])
def test_a_body_that_is_not_in_the_closed_shape_is_a_422_that_repeats_nothing(client, job, change):
    uid, jid, res = job; r = client.post("/api/review", json=dict(body(jid, "flag", first_flag(res), reasons=["quote_shows_it"]), **change))
    assert r.status_code == 422 and r.json() == {"code": "invalid_request", "message": "That did not work. Check your choices and try again."} and CANARY not in r.text and not RS.data_dir().exists()


def test_a_body_that_is_not_json_or_not_an_object_is_a_422(client):
    for content in (b"not json", b"[]", b"5", b'"x"', b""):
        r = client.post("/api/review", content=content, headers={"content-type": "application/json"}); assert r.status_code == 422 and r.json()["code"] == "invalid_request"
    assert client.post("/api/review", data={"verdict": "right"}).status_code == 422


def test_a_big_body_is_refused(client):
    r = client.post("/api/review", content=b"{" + b" " * 70000 + b"}", headers={"content-type": "application/json"}); assert r.status_code == 413


def test_the_wrong_method_is_not_allowed_or_not_found(client):
    assert client.put("/api/review", json={}).status_code in (404, 405) and client.get("/api/review").status_code in (404, 405) and client.post("/api/review/status").status_code in (404, 405)


def test_a_blank_name_is_no_name(client, job):
    uid, jid, res = job; f = first_flag(res)
    assert post(client, jid, "flag", f, consent=True, reviewer="   ").json()["reviewer"] == "Me" and post(client, jid, "pattern", first_pattern(res), reviewer="").json()["reviewer"] == "Me"
    assert post(client, jid, "flag", f, reviewer="Sam").json()["reviewer"] == "Sam" and post(client, jid, "pattern", first_pattern(res)).json()["reviewer"] == "Sam"                    # the last name used is the default


# ---- what can be reviewed ----------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_everything_that_can_be_reviewed_is_listed_with_the_reference_to_send_back(client, job):
    uid, jid, res = job; with_hints(jid, res)
    r = client.get(f"/api/review/items?job_id={jid}"); assert r.status_code == 200
    j = r.json(); nf, np_ = len(res["flags"]), len(res["patterns"])
    assert j["job_id"] == jid and j["engine"] == {"key": "rules", "model": None, "mode": None} and j["count"] == nf + np_ + 2 == len(j["items"])
    assert [i["item_type"] for i in j["items"]] == ["flag"] * nf + ["pattern"] * np_ + ["hint"] * 2 and [i["index"] for i in j["items"] if i["item_type"] == "flag"] == list(range(nf))
    f = first_flag(res); assert j["items"][0] == {"item_type": "flag", "item_key": "F01", "item_ref": f["key"], "name": "Guilt appeal attached to a request", "index": 0, "engine_level": 3, "engine_confidence": 0.95, "engine_band": "very_likely", "min_level": f.get("min_level"), "first_n": 6}
    p = j["items"][nf]; assert p["item_type"] == "pattern" and p["item_key"] == res["patterns"][0]["key"] and p["item_ref"] == res["patterns"][0]["uid"] and p["engine_level"] == res["patterns"][0]["strength"] and p["engine_confidence"] is None and p["first_n"] == 2
    assert [(i["item_key"], i["item_ref"], i["engine_level"], i["first_n"]) for i in j["items"][-2:]] == [("pressure", "pressure-6", 2, 6), ("pressure", "pressure-14", 1, 14)]
    for it in j["items"]:                                                                                                  # every item can be reviewed with exactly what the list says
        a = client.post("/api/review", json={"job_id": jid, "item_type": it["item_type"], "item_key": it["item_key"], "item_ref": it["item_ref"], "verdict": "right", "reasons": [], "consent": True}).json()
        assert a["saved"] is True and a["item"]["ref"] == it["item_ref"] and a["item"]["key"] == it["item_key"] and a["agreement"]["engine_level"] == it["engine_level"]
    assert client.get("/api/review/status").json()["count"] == j["count"] and client.get(f"/api/review/session?job_id={jid}").json()["count"] == j["count"]


def test_the_items_follow_the_sensitivity_meter_and_any_of_them_can_be_reviewed(client):
    uid, jid, res = finished_job(sensitivity="careful")
    plain = client.get(f"/api/review/items?job_id={jid}").json(); assert plain["level"] is None and [i["item_type"] for i in plain["items"]].count("flag") == len(res["flags"]) < len(res["candidates"]["flags"])
    by_level = {n: client.get(f"/api/review/items?job_id={jid}&level={n}").json() for n in (1, 2, 3, 4)}
    counts = {n: [sum(1 for i in by_level[n]["items"] if i["item_type"] == t) for t in ("flag", "pattern", "hint")] for n in by_level}
    assert counts[1] == [len(res["flags"]), len(res["patterns"]), 0] and counts[4] == [len(res["candidates"]["flags"]), len(res["candidates"]["patterns"]), 0] and counts[1][0] < counts[2][0] <= counts[3][0] < counts[4][0]
    assert by_level[4]["level"] == 4 and all(i["min_level"] is not None and i["min_level"] <= 4 for i in by_level[4]["items"]) and all(i["min_level"] <= 2 for i in by_level[2]["items"])
    assert {i["item_ref"] for i in plain["items"]} <= {i["item_ref"] for i in by_level[4]["items"]}
    weak = next(i for i in by_level[4]["items"] if i["item_type"] == "flag" and i["min_level"] == 4); assert weak["item_ref"] not in {i["item_ref"] for i in by_level[1]["items"]}
    r = client.post("/api/review", json={"job_id": jid, "item_type": "flag", "item_key": weak["item_key"], "item_ref": weak["item_ref"], "verdict": "wrong", "reasons": ["normal_request"], "consent": True}).json()
    assert r["saved"] is True and r["item"]["ref"] == weak["item_ref"] and r["agreement"]["engine_level"] == weak["engine_level"]                                  # an item only a higher level shows
    assert client.get(f"/api/review/session?job_id={jid}").json()["items"][0]["item_ref"] == weak["item_ref"]
    for bad in ("level=0", "level=5", "level=x", "level=2.5"): assert client.get(f"/api/review/items?job_id={jid}&{bad}").status_code == 422


def test_the_list_of_items_has_the_same_errors_as_the_rest(client, job):
    uid, jid, res = job
    assert client.get("/api/review/items?job_id=nope").status_code == 404 and client.get("/api/review/items").status_code == 422 and client.get("/api/review/items?job_id=" + "x" * 65).status_code == 422
    assert client.get(f"/api/review/items?job_id={jobs.new_job(uid)}").status_code == 409 and not RS.data_dir().exists()


# ---- the session --------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_session_lists_what_this_run_has_already_been_given(client, job):
    uid, jid, res = job; f = first_flag(res); p = first_pattern(res)
    assert client.get(f"/api/review/session?job_id={jid}").json() == {"job_id": jid, "count": 0, "items": []}                  # no file yet: nothing, and still no file
    assert not RS.data_dir().exists()
    post(client, jid, "flag", f, "right", ["quote_shows_it"], consent=True); post(client, jid, "pattern", p, "partly", ["too_strong"], reviewer="Ann")
    s = client.get(f"/api/review/session?job_id={jid}").json(); assert s["count"] == 2 and s["job_id"] == jid
    assert s["items"][0] == {"id": 1, "item_type": "flag", "item_key": "F01", "item_ref": f["key"], "verdict": "right", "reasons": ["quote_shows_it"], "reviewer": "Me", "updated_at": s["items"][0]["updated_at"],
                             "agreement": {"engine_level": 3, "engine_confidence": 0.95, "engine_band": "very_likely", "agrees": True, "text": "You and the engine agree."}}
    assert s["items"][1]["item_type"] == "pattern" and s["items"][1]["item_ref"] == p["uid"] and s["items"][1]["reviewer"] == "Ann"
    other = jobs.new_job(uid); assert client.get(f"/api/review/session?job_id={other}").json()["items"] == []                      # a run that has nothing yet has no reviews yet
    assert client.get("/api/review/session").status_code == 422 and client.get("/api/review/session?job_id=").status_code == 422


def test_the_session_follows_the_chat_not_the_settings(client):
    uid, jid, res = finished_job(); j2 = jobs.new_job(uid); jobs.finish(j2, dict(res))                                          # the same chat, a second run
    post(client, jid, "flag", first_flag(res), "right", [], consent=True)
    assert client.get(f"/api/review/session?job_id={j2}").json()["count"] == 1


# ---- numbers --------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_stats_have_the_counts_the_caution_and_what_can_be_chosen(client, job):
    uid, jid, res = job
    for i, f in enumerate(res["flags"][:8]): post(client, jid, "flag", f, ["right", "partly", "wrong"][i % 3], [V.REASONS[["right", "partly", "wrong"][i % 3]][0][0]], consent=True)
    s = client.get("/api/review/stats").json()
    assert s["totals"]["reviews"] == 8 and s["totals"]["decided"] == 8 and s["totals"]["runs"] == 1 and s["consent_given"] is True and s["count"] == 8 and s["reviewer"] == "Me" and s["storage"]["exists"] is True
    assert s["agreement"]["caution"] == "only 8 reviews: too few to trust" and s["thresholds"] == {"trust": 10, "weakest": 5} and s["teach"] == {"have": 8, "need": 30, "ready": False, "text": "Too few reviews to teach anything yet: 8 of 30"}
    assert s["exports"] == [] and [t["item_type"] for t in s["by_type"]] == ["flag", "pattern", "hint"] and s["available"]["engines"] == [{"key": "rules", "count": 8}] and s["filter"]["engine"] is None
    assert all(e["bar"] and e["text"] and "name" in e for e in s["by_key"]) and "Not sure is left out" in s["how"] and s["weakest"] == [] or s["weakest"]
    assert client.get("/api/review/stats?engine=ollama").json()["totals"]["reviews"] == 0 and client.get("/api/review/stats?engine=rules&item_type=flag&version=ptb-engine-1.0.0").json()["totals"]["reviews"] == 8
    assert client.get("/api/review/stats?item_type=pattern").json()["totals"]["reviews"] == 0 and client.get("/api/review/stats?engine=ollama").json()["available"]["engines"] == [{"key": "rules", "count": 8}]
    for bad in ("engine=bogus", "item_type=person", "model=a b", "version=" + "x" * 61, "engine=rules&engine=ollama&item_type=x"): assert client.get(f"/api/review/stats?{bad}").status_code == 422, bad


def test_stats_with_nothing_kept_are_empty_and_make_nothing(client):
    s = client.get("/api/review/stats").json()
    assert s["totals"]["reviews"] == 0 and s["agreement"]["rate"] is None and s["agreement"]["caution"] == "no reviews yet" and s["by_key"] == [] and s["weakest"] == [] and s["wrong_reasons"] == [] and s["consent_given"] is False
    assert s["teach"]["text"] == "Too few reviews to teach anything yet: 0 of 30" and not RS.data_dir().exists()


# ---- the teaching files ---------------------------------------------------------------------------------------------------------------------------------------------------------

def test_too_few_reviews_to_teach_says_how_many_of_how_many(client):
    seed(12)
    for r in (client.get("/api/review/export"), client.post("/api/review/export")):
        assert r.status_code == 422 and r.json() == {"code": "too_few_reviews", "message": "Too few reviews to teach anything yet: 12 of 30", "have": 12, "need": 30}
    assert not RS.exports_dir().exists()


def test_the_teaching_files_are_made_on_request_and_the_page_is_told_where(client):
    seed(120)                                                                                                   # about 18 of 120 chats are held back: all 120 in one side is not going to happen
    r = client.get("/api/review/export"); assert r.status_code == 200
    j = r.json(); folder = RS.exports_dir() / j["name"]
    assert j["ok"] is True and j["folder"] == str(folder) and j["files"] == ["train.jsonl", "eval.jsonl", "manifest.json", "README.txt", "Modelfile.example"] and set(j) == {"ok", "folder", "name", "files", "sizes", "counts", "manifest", "text", "statement"}
    assert j["counts"]["train"] + j["counts"]["eval"] == 120 and j["counts"]["train"] > j["counts"]["eval"] > 0 and j["manifest"]["counts"]["train"] == j["counts"]["train"] and j["manifest"]["versions"]["engine"] == "ptb-engine-1.0.0"
    assert mode(folder) == 0o700 and all(mode(folder / f) == 0o600 for f in j["files"]) and j["statement"].startswith("Not proven. Small data.")
    r2 = client.post("/api/review/export"); assert r2.status_code == 200 and r2.json()["name"] != j["name"] and r2.json()["counts"] == j["counts"]                         # the same split every time
    st = client.get("/api/review/stats").json(); assert [e["name"] for e in st["exports"]][0] == r2.json()["name"] and st["teach"]["ready"] is True and st["teach"]["have"] == 120


def test_the_files_can_be_made_from_one_engine_only(client):
    seed(40, prefix="a"); seed(30, prefix="b", engine={"key": "ollama", "model": "qwen2.5:7b", "mode": "quick"})
    assert client.get("/api/review/export?engine=ollama").json()["manifest"]["filter"] == {"engine": "ollama", "version": None} and client.get("/api/review/export?engine=anthropic").status_code == 422
    assert client.get("/api/review/export?engine=bogus").status_code == 422 and client.get("/api/review/export?version=" + "x" * 61).status_code == 422


def test_another_site_may_not_make_the_files(client):
    seed(40)
    assert client.get("/api/review/export", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403 and client.post("/api/review/export", headers={"Sec-Fetch-Site": "same-site"}).status_code == 403
    assert client.get("/api/review/export", headers={"Sec-Fetch-Site": "cross-site"}).json() == {"code": "forbidden", "message": "That is not allowed from another site."} and not RS.exports_dir().exists()
    assert client.get("/api/review/export", headers={"Sec-Fetch-Site": "same-origin"}).status_code == 200 and client.get("/api/review/export", headers={"Sec-Fetch-Site": "none"}).status_code == 200


def test_every_review_in_a_held_back_chat_is_a_plain_refusal(client, monkeypatch):
    seed(40); monkeypatch.setattr(RX, "HELD_OUT_PERCENT", 100)
    r = client.get("/api/review/export"); assert r.status_code == 422 and r.json()["code"] == "nothing_to_train" and "held back for testing" in r.json()["message"] and CANARY not in r.text


def test_a_failure_to_write_is_a_plain_error(client, monkeypatch):
    seed(40)
    def boom(*a, **k): raise PermissionError("secret path /x/y")
    monkeypatch.setattr(RX, "write", boom); r = client.get("/api/review/export")
    assert r.status_code == 500 and r.json() == {"code": "export_failed", "message": "The teaching files could not be written. Nothing was changed."} and "secret" not in r.text


def test_the_guide_is_served(client):
    g = client.get("/api/review/guide").json(); assert g["title"] == "How to teach your local AI" and len(g["steps"]) == 6 and g == RX.guide()


# ---- the test against my reviews ------------------------------------------------------------------------------------------------------------------------------------------------

def test_with_no_chat_held_back_there_is_nothing_to_test(client, monkeypatch):
    seed(10); monkeypatch.setattr(RX, "HELD_OUT_PERCENT", 0)
    r = client.post("/api/review/evaluate"); assert r.status_code == 422 and r.json() == {"code": "no_heldout", "message": "No chats are held back yet, so there is nothing to test on. Review more chats first."}


def test_the_word_rules_are_tested_without_any_tick(client, monkeypatch):
    seed(10); monkeypatch.setattr(RX, "HELD_OUT_PERCENT", 100)
    asked = []; monkeypatch.setattr(callers, "make_caller", lambda *a, **k: asked.append(1))
    for payload in (None, {}, {"engine": {"key": "rules"}}, {"engine": None}):
        r = client.post("/api/review/evaluate", **({"json": payload} if payload is not None else {})); assert r.status_code == 200, payload
        j = r.json()
        assert set(j) == {"id", "state", "heldout", "rules", "ai", "statement"} and j["state"] == "done" and j["ai"] is None and j["heldout"] == {"examples": 10, "runs": 10} and j["rules"]["method"] == "rules" and j["rules"]["heldout"] == 10
        assert client.get(f"/api/review/evaluate/{j['id']}").json() == j
    assert asked == []


def test_an_ai_is_tested_only_with_the_tick_and_only_when_it_can_be_used(client, monkeypatch):
    from ptb_app import secrets_mem
    seed(10); monkeypatch.setattr(RX, "HELD_OUT_PERCENT", 100); asked = []; monkeypatch.setattr(callers, "make_caller", lambda *a, **k: asked.append(1))
    cloud = client.post("/api/review/evaluate", json={"engine": {"key": "claude_cli"}}); local = client.post("/api/review/evaluate", json={"engine": {"key": "ollama"}, "consent": False})
    assert cloud.status_code == local.status_code == 400 and cloud.json()["code"] == local.json()["code"] == "consent_required" and "sent to Anthropic" in cloud.json()["message"] and "stay on this computer" in local.json()["message"]
    assert client.post("/api/review/evaluate", json={"engine": {"key": "ollama"}, "consent": True}).json()["code"] == "ollama_unavailable"
    assert client.post("/api/review/evaluate", json={"engine": {"key": "claude_cli"}, "consent": True}).json()["code"] == "claude_cli_unavailable"
    secrets_mem.clear_key(); assert client.post("/api/review/evaluate", json={"engine": {"key": "anthropic"}, "consent": True}).json()["code"] == "no_key"
    monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:7b", "label": "q"}])
    assert client.post("/api/review/evaluate", json={"engine": {"key": "ollama", "model": "other"}, "consent": True}).json()["code"] == "model_not_found" and asked == []


def test_an_ai_is_tested_in_the_background_and_the_page_asks_again(client, monkeypatch):
    seed(10); monkeypatch.setattr(RX, "HELD_OUT_PERCENT", 100)
    monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:7b", "label": "q"}]); fake = FakeAI({"decision": "shown", "level": 3, "strength": "same", "reasons": ["quote_shows_it"]}); use(monkeypatch, fake)
    r = client.post("/api/review/evaluate", json={"engine": {"key": "ollama"}, "consent": True}); assert r.status_code == 200
    j = r.json(); assert j["ai"]["engine"] == {"key": "ollama", "model": "qwen2.5:7b"} and j["rules"]["examples"] > 0
    t = time.time()
    while j["state"] == "running" and time.time() - t < 20: time.sleep(0.02); j = client.get(f"/api/review/evaluate/{j['id']}").json()
    assert j["state"] == "done" and j["ai"]["state"] == "done" and j["ai"]["result"]["method"] == "second_look" and j["ai"]["result"]["examples"] == 10 and len(fake.calls) == 10
    assert j["ai"]["progress"] == {"done": 10, "total": 10} and "agree" in j["ai"]["result"]["text"] and j["statement"] == RE.NOT_PROVEN


def test_another_site_may_not_start_a_test(client, monkeypatch):
    seed(10); monkeypatch.setattr(RX, "HELD_OUT_PERCENT", 100); asked = []; monkeypatch.setattr(callers, "make_caller", lambda *a, **k: asked.append(1))
    monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:7b", "label": "q"}])
    r = client.post("/api/review/evaluate", json={"engine": {"key": "ollama"}, "consent": True}, headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403 and r.json() == {"code": "forbidden", "message": "That is not allowed from another site."} and asked == []
    assert client.post("/api/review/evaluate", headers={"Sec-Fetch-Site": "same-origin"}).status_code == 200


def test_a_test_that_is_not_there_is_a_404_and_a_bad_body_a_422(client):
    assert client.get("/api/review/evaluate/nope").status_code == 404 and client.get("/api/review/evaluate/" + "x" * 41).status_code == 404
    for bad in ({"engine": {"key": "gpt"}}, {"engine": {"key": "rules", "model": "a b"}}, {"engine": {"key": "ollama", "extra": 1}}, {"consent": "yes"}, {"unknown": 1}, {"engine": "ollama"}, {"engine": {"key": "ollama", "model": CANARY + " x"}}):
        r = client.post("/api/review/evaluate", json=bad); assert r.status_code == 422 and CANARY not in r.text, bad


# ---- deleting -------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_delete_one_review(client, job):
    uid, jid, res = job; post(client, jid, "flag", first_flag(res), consent=True); post(client, jid, "pattern", first_pattern(res))
    assert client.delete("/api/review/1").json() == {"ok": True} and client.delete("/api/review/1").status_code == 404 and client.delete("/api/review/1").json() == {"code": "not_found", "message": "Not found."}
    assert client.get("/api/review/status").json()["count"] == 1 and client.delete("/api/review/abc").status_code == 422 and client.delete("/api/review/-5").status_code == 404
    assert client.get(f"/api/review/session?job_id={jid}").json()["count"] == 1


def test_delete_all_removes_everything_and_the_person_has_to_agree_again(client, job):
    uid, jid, res = job; seed(40, prefix="x"); client.get("/api/review/export"); post(client, jid, "flag", first_flag(res))
    assert RS.exports_dir().exists() and RS.db_path().exists()
    r = client.delete("/api/review"); assert r.status_code == 200 and r.json() == {"ok": True, "deleted": 41, "exports_deleted": 1}
    assert not RS.db_path().exists() and not RS.exports_dir().exists() and client.get("/api/review/status").json()["consent_given"] is False and client.get("/api/review/status").json()["count"] == 0
    again = post(client, jid, "flag", first_flag(res)).json(); assert again["saved"] is False                                         # the tick is asked for again
    assert client.delete("/api/review").json() == {"ok": True, "deleted": 0, "exports_deleted": 0}


def test_delete_all_works_when_the_file_is_damaged_and_the_page_is_told(client, job):
    uid, jid, res = job; RS.private_dir(RS.data_dir()); RS.db_path().write_bytes(b"garbage" * 200)
    s = client.get("/api/review/status"); assert s.status_code == 200 and s.json()["problem"] and s.json()["count"] == 0 and "Delete all my reviews" in s.json()["problem"]
    for r in (post(client, jid, "flag", first_flag(res), consent=True), client.get("/api/review/stats"), client.get("/api/review/list"), client.get(f"/api/review/session?job_id={jid}"), client.delete("/api/review/1")):
        assert r.status_code == 500 and r.json()["code"] == "review_file_unreadable" and "garbage" not in r.text
    assert client.delete("/api/review").status_code == 200 and not RS.db_path().exists() and post(client, jid, "flag", first_flag(res), consent=True).json()["saved"] is True


# ---- the rest of the app ------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_page_is_still_served_and_the_api_is_never_cached(client):
    assert client.get("/").status_code == 200 and "text/html" in client.get("/").headers["content-type"] and client.get("/api/review/guide").headers["cache-control"] == "no-store"
    assert client.get("/api/review/nothing-here").status_code in (404, 422)
    h = client.get("/api/review/status").headers; assert h["x-content-type-options"] == "nosniff" and "default-src 'self'" in h["content-security-policy"]


def test_a_foreign_host_is_refused_like_everywhere_else(client):
    assert client.get("/api/review/status", headers={"host": "evil.example.com"}).status_code == 400


def test_the_words_the_server_writes_for_the_review_feature_are_plain(client, job, monkeypatch):
    uid, jid, res = job
    for f in res["flags"][:3]: post(client, jid, "flag", f, "wrong", ["friendly_or_joking"], consent=True)
    seed(40, prefix="p"); out = []
    def words(o, skip=()): return [(p, t) for p, t in strings(o) if not any(p.endswith(k) for k in skip)]
    skip = (".key", ".code", ".path", ".folder", ".file", ".exports_folder", ".name", ".id", ".created_at", ".updated_at", ".command", ".engine", ".model", ".item_key", ".item_ref", ".item_type", ".ref", ".type", ".run", ".verdict", ".label", ".reviewer", ".version")
    s = client.get("/api/review/status").json(); out += words({k: s[k] for k in ("consent_text", "storage_text")})
    st = client.get("/api/review/stats").json(); out += words({"how": st["how"], "teach": st["teach"], "agreement": st["agreement"], "by_type": [t["text"] for t in st["by_type"]], "by_key": [k["text"] for k in st["by_key"]], "weakest": [w["text"] for w in st["weakest"]],
                                                                 "caution": [k["caution"] or "" for k in st["by_key"]]})
    out += words(client.get("/api/review/guide").json(), skip)
    ex = client.get("/api/review/export").json(); out += words({"text": ex["text"], "statement": ex["statement"], "split": ex["manifest"]["split"]["rule"], "contains": ex["manifest"]["contains"]})
    out += words(client.get("/api/review/export?engine=anthropic&x=1").json() if False else {})
    monkeypatch.setattr(RX, "HELD_OUT_PERCENT", 100); ev = client.post("/api/review/evaluate").json(); out += words({"how": ev["rules"]["how"], "text": ev["rules"]["text"], "statement": ev["statement"]})
    errs = [client.post("/api/review", json={}).json(), client.get("/api/review/export", headers={"Sec-Fetch-Site": "cross-site"}).json(), client.post("/api/review/evaluate", json={"engine": {"key": "ollama"}}).json(),
            client.post("/api/review/evaluate", json={"engine": {"key": "claude_cli"}}).json(), client.post("/api/review", json=body("x", "flag", {"behaviour": {"id": "F01"}, "key": "k"})).json()]
    out += words(errs, (".code",)); seed(1, prefix="late")
    assert len(out) > 25; check(out)


def test_the_readme_lists_every_review_route():
    from pathlib import Path
    from ptb_app import review_routes
    readme = (Path(__file__).resolve().parent.parent / "README.md").read_text("utf-8")
    assert "## Review and teaching" in readme
    for r in review_routes.router.routes:
        path = r.path.replace("{rid}", "{id}").replace("{eval_id}", "{id}")
        assert path in readme, path
    for must in ("PTB_REVIEW=0", "PTB_DATA_DIR", "Too few reviews to teach anything yet: 12 of 30", "Not proven. Small data.", "never kept", "held-back"):
        assert must in readme or must.replace("never kept", "never kept:") in readme, must
