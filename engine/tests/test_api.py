import io, json
import pytest
from conftest import analyse_body, wait_job, engine

CHAT = "Sam: Can you cover Saturday?\nAlex: No, sorry, I can't.\nSam: Come on, after all I've done for you, you owe me this.\nAlex: I said no.\nSam: If you really cared about this team you would do it.\n"


def test_options_contract(client):
    r = client.get("/api/options"); assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    o = r.json()
    assert [e["key"] for e in o["engines"]] == ["rules", "claude_cli", "ollama", "anthropic", "openai", "codex_cli"]
    rules, cli, ollama, anth, _openai, _codex = o["engines"]
    assert rules["available"] is True and cli["available"] is False and ollama["available"] is False and anth["available"] is False
    assert o["default_engine"] == "rules" and [e["key"] for e in o["engines"] if e["default"]] == ["rules"]
    assert cli["label"] == "Claude" and cli["requires_consent"] is True and cli["default_model"] == "haiku" and anth["label"] == "Anthropic API" and anth["hidden"] is False
    assert anth["models"] == [{"id": "claude-haiku-5-5", "label": "Haiku 5.5 (fast, cheap)"}, {"id": "claude-sonnet-5-5", "label": "Sonnet 5.5"}]
    assert anth["note"] == "Sends your text to Anthropic. Needs your own API key. It is not free."
    assert [c["key"] for c in o["contexts"]] == ["general", "workplace", "customer_service", "online_community", "private", "public_institutions"]            # "government" is only an alias of public_institutions: never listed
    assert o["contexts"][0]["areas"] == [] and all(c["areas"] for c in o["contexts"][1:])
    assert all({"key", "label"} == set(a) for c in o["contexts"] for a in c["areas"])
    assert [(s["key"], s["show_from"]) for s in o["sensitivities"]] == [("careful", 0.8), ("balanced", 0.7), ("sensitive", 0.6), ("very_sensitive", 0.5)]
    assert [t["key"] for t in o["timeframes"]] == ["all", "last_days", "range"] and o["timeframes"][1]["options"] == [7, 30, 90, 365]
    assert o["volumes"][1]["options"] == [10, 20, 50, 100, 200, 500] and o["volumes"][2]["options"] == [10, 20, 50, 100, 200, 500] and o["volumes"][1]["max"] == 20000 and o["volumes"][1]["min"] == 1 and "small number while testing" in o["volumes"][1]["hint"] and o["limits"]["max_messages"] == 20000
    assert o["limits"] == {"max_upload_mb": None, "max_messages": 20000, "min_messages": 1, "max_ai_messages": 2000} and set(o["version"]) == {"app", "engine", "cues", "risk"}
    names = {a["label"] for c in o["contexts"] if c["key"] == "workplace" for a in c["areas"]}
    assert {"Project work", "Conflict between colleagues", "Performance and feedback", "Meetings"} <= names


def test_options_lists_ollama_models_when_up(client, monkeypatch):
    from ptb_app import callers
    monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "llama3:8b", "label": "llama3:8b", "size_gb": 4.7}, {"id": "qwen2.5:7b", "label": "qwen2.5:7b", "size_gb": 4.4}])
    e = engine(client.get("/api/options").json(), "ollama")
    assert e["available"] is True and len(e["models"]) == 2 and e["default_model"] == "qwen2.5:7b"


def test_key_put_delete_flips_availability_and_is_never_returned(client):
    assert client.put("/api/anthropic-key", json={"key": "sk-ant-test-0123456789"}).json() == {"ok": True}
    o = client.get("/api/options"); assert engine(o.json(), "anthropic")["available"] is True and engine(o.json(), "anthropic")["hidden"] is False and "sk-ant" not in o.text
    assert client.delete("/api/anthropic-key").json() == {"ok": True}
    assert engine(client.get("/api/options").json(), "anthropic")["available"] is False
    assert client.put("/api/anthropic-key", json={"key": "short"}).status_code == 422
    assert client.put("/api/anthropic-key", json={"key": "has space in it 12345", }).status_code == 422
    assert client.put("/api/anthropic-key", json={"key": "sk-ant-test-0123456789", "extra": 1}).status_code == 422


def check_upload_shape(j, n):
    assert set(j) == {"upload_id", "filename", "format", "messages", "participants", "ignored_lines", "contact_only", "pasted_blocks", "repeated_messages", "first_at", "last_at", "has_times", "preview", "warnings"}
    assert j["messages"] == n and isinstance(j["upload_id"], str)
    assert all(set(p) == {"name", "messages"} for p in j["participants"])
    assert all(set(p) == {"n", "who", "text", "at"} for p in j["preview"]) and len(j["preview"]) <= 6


def test_upload_file_and_text(client):
    r = client.post("/api/upload", files={"file": ("chat.txt", CHAT.encode(), "text/plain")}); assert r.status_code == 200
    j = r.json(); check_upload_shape(j, 5)
    assert j["format"] == "plain" and j["has_times"] is False and j["first_at"] is None and j["participants"] == [{"name": "Sam", "messages": 3}, {"name": "Alex", "messages": 2}]
    assert j["filename"] == "chat.txt" and j["preview"][0] == {"n": 1, "who": "Sam", "text": "Can you cover Saturday?", "at": None}
    r = client.post("/api/upload", data={"text": CHAT}); assert r.status_code == 200; check_upload_shape(r.json(), 5)


def test_upload_unreadable_and_empty_and_no_echo(client):
    r = client.post("/api/upload", files={"file": ("x.txt", b"hello secret nothing to see here", "text/plain")})
    assert r.status_code == 422 and r.json()["code"] == "unreadable" and "secret" not in r.text and set(r.json()) == {"code", "message"}
    assert client.post("/api/upload").status_code == 422
    assert client.post("/api/upload", data={"text": "   "}).json()["code"] == "unreadable"


def test_upload_too_large(client, monkeypatch):
    from ptb_app import config
    monkeypatch.setenv("PTB_MAX_UPLOAD_MB", "0.01")
    big = ("Ann: " + "x" * 100 + "\nBob: y\n") * 400
    r = client.post("/api/upload", files={"file": ("big.txt", big.encode(), "text/plain")})
    assert r.status_code == 413 and r.json() == {"code": "too_large", "message": "This file is over the size limit set for this app, 0.01 MB. Choose a smaller file, or ask whoever set up Felixa to raise the limit."}
    r = client.post("/api/analyse", content=b"x" * 100_000, headers={"content-type": "application/json"})
    assert r.status_code == 413


def test_demo_shape(client):
    r = client.post("/api/demo"); assert r.status_code == 200
    j = r.json(); check_upload_shape(j, j["messages"])
    assert 36 <= j["messages"] <= 44 and len(j["participants"]) == 3 and j["has_times"] is True and j["first_at"] < j["last_at"]


def test_analyse_job_result_shape(client):
    up = client.post("/api/demo").json()
    r = client.post("/api/analyse", json=analyse_body(up["upload_id"], sensitivity="sensitive")); assert r.status_code == 200
    job = wait_job(client, r.json()["job_id"]); assert job["state"] == "done" and set(job) == {"state", "progress", "result"}
    assert set(job["progress"]) == {"stage", "done", "total", "percent", "eta_seconds"} and job["progress"]["percent"] == 100 and job["progress"]["eta_seconds"] == 0
    res = job["result"]
    assert set(res) == {"stage", "summary", "levels", "flags", "families", "timeline", "focus", "principles", "hints", "patterns", "pattern_map", "big_picture", "level_counts", "candidates", "safety", "conflict", "policy", "writers"} and res["stage"] == "final"       # a run with the word rules has no `changes` and no first look
    s = res["summary"]
    assert set(s) == {"messages_total", "messages_in_scope", "messages_read", "messages_handoff", "participants", "period", "engine_used", "context", "sensitivity", "notes", "not_assessable", "validated", "volume", "ai_read", "ignored_lines", "contact_only_messages", "hints", "patterns",
                      "sung_or_list_blocks", "speed", "depth"}
    assert set(s["speed"]) == {"seconds", "ai_seconds", "ai_calls", "calls_at_once", "mode"} and s["speed"]["ai_calls"] == 0 and s["speed"]["mode"] is None
    assert s["validated"] is False and s["messages_handoff"] == 1 and s["engine_used"] == {"key": "rules", "model": None, "llm_read": 0}
    assert s["messages_total"] == s["messages_in_scope"] == up["messages"] and set(s["period"]) == {"from", "to"}
    assert any(n == "No AI was used, so hints that are not said directly were not checked." for n in s["notes"])
    assert [l["level"] for l in res["levels"]] == [1, 2, 3, 4, 5] and [l["name"] for l in res["levels"]] == ["Low", "Mild", "Moderate", "High", "Very high"]
    assert res["flags"]
    for f in res["flags"]:
        assert set(f) == {"key", "behaviour", "actor", "target", "risk", "confidence", "occurrences", "first_n", "last_n", "what_we_noticed", "question", "in_context", "evidence", "categories", "in_focus", "min_level", "confirmed", "check"}
        assert 1 <= f["min_level"] <= 3 and f["confirmed"] is None and f["check"]["verdict"] == "unchecked"                  # shown at Level 3 (sensitive): the flag starts at Level 3 or earlier
        assert set(f["behaviour"]) == {"id", "name", "family", "family_name", "shows"} and set(f["risk"]) == {"value", "level", "level_name"} and set(f["confidence"]) == {"value", "band"}
        assert 1.0 <= f["risk"]["value"] < 5.0 and 1 <= f["risk"]["level"] <= 5 and 0 <= f["confidence"]["value"] <= 1 and f["confidence"]["band"] in ("possible", "likely", "very_likely")
        assert f["evidence"] and all(set(e) == {"n", "who", "at", "text", "cue"} and len(e["text"]) <= 240 for e in f["evidence"])
        assert f["first_n"] <= f["last_n"] and f["in_context"] is True
    assert [f["risk"]["value"] for f in res["flags"]] == sorted((f["risk"]["value"] for f in res["flags"]), reverse=True)
    assert all(set(x) == {"id", "name", "count", "max_level"} for x in res["families"])
    assert all(set(t) == {"bucket", "from_n", "to_n", "max_level", "count"} for t in res["timeline"])
    assert "Felixa describes messages, never people." in res["principles"] and any("proven" in p.lower() for p in res["principles"])


def test_error_states_and_bad_bodies(client):
    assert client.get("/api/jobs/nope").status_code == 404
    assert client.post("/api/analyse", json=analyse_body("nope")).json()["code"] == "upload_not_found"
    up = client.post("/api/demo").json()["upload_id"]
    for bad in [dict(sensitivity="loud"), dict(engine={"key": "gpt"}), dict(timeframe={"mode": "last_days"}), dict(volume={"mode": "last"}), dict(timeframe={"mode": "range"}),
                dict(context={"key": "private", "areas": ["nonsense"]}), dict(context={"key": "mars", "areas": []}), dict(extra=1), dict(timeframe={"mode": "range", "from": "2024-05-01", "to": "2024-01-01"})]:
        r = client.post("/api/analyse", json=analyse_body(up, **bad)); assert r.status_code == 422, bad
        assert set(r.json()) == {"code", "message"}
    r = client.post("/api/analyse", json=analyse_body(up, context={"key": "private", "areas": ["leak-me-123"]}))
    assert "leak-me-123" not in r.text


def test_timeframe_range_and_volume_through_api(client):
    up = client.post("/api/demo").json()["upload_id"]
    r = client.post("/api/analyse", json=analyse_body(up, timeframe={"mode": "range", "from": "2024-03-12", "to": "2024-03-12"}, volume={"mode": "last", "n": 10}))
    s = wait_job(client, r.json()["job_id"])["result"]["summary"]
    assert s["messages_in_scope"] == 10 and s["messages_total"] > 10
    assert s["period"]["from"].startswith("2024-03-12") and s["period"]["to"].startswith("2024-03-12")
    r = client.post("/api/analyse", json=analyse_body(up, timeframe={"mode": "last_days", "days": 1}))
    s = wait_job(client, r.json()["job_id"])["result"]["summary"]; assert 0 < s["messages_in_scope"] < s["messages_total"]
    r = client.post("/api/analyse", json=analyse_body(up, timeframe={"mode": "range", "from": "2030-01-01"}))
    j = wait_job(client, r.json()["job_id"]); assert j["state"] == "error" and j["error"]["code"] == "nothing_in_scope"


def test_no_times_timeframe_ignored_with_note(client):
    up = client.post("/api/upload", data={"text": CHAT}).json()["upload_id"]
    r = client.post("/api/analyse", json=analyse_body(up, timeframe={"mode": "last_days", "days": 7}))
    s = wait_job(client, r.json()["job_id"])["result"]["summary"]
    assert s["messages_in_scope"] == 5 and any("time frame was skipped" in n for n in s["notes"]) and s["period"] is None


def test_forget_upload_and_expiry(client, monkeypatch):
    from ptb_app import store as st
    up = client.post("/api/demo").json()["upload_id"]
    assert client.delete(f"/api/uploads/{up}").json() == {"ok": True}
    assert client.post("/api/analyse", json=analyse_body(up)).status_code == 404
    up = client.post("/api/demo").json()["upload_id"]
    jid = client.post("/api/analyse", json=analyse_body(up)).json()["job_id"]; wait_job(client, jid)
    now = [0.0]; real = st.store._clock
    st.store._clock = lambda: real() + 61 * 60
    try:
        assert client.get(f"/api/jobs/{jid}").status_code == 404 and client.post("/api/analyse", json=analyse_body(up)).status_code == 404
    finally: st.store._clock = real


def test_security_headers_no_cors_and_host_check(client):
    r = client.get("/api/options", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in r.headers
    assert client.get("/api/options", headers={"Host": "evil.example"}).status_code == 400
    assert client.options("/api/options", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"}).status_code in (400, 405)


def test_nothing_written_to_disk(client, tmp_path, monkeypatch):
    import os
    monkeypatch.chdir(tmp_path)
    up = client.post("/api/demo").json()["upload_id"]; wait_job(client, client.post("/api/analyse", json=analyse_body(up)).json()["job_id"])
    assert list(tmp_path.iterdir()) == []


def test_single_speaker_note_in_result(client):
    text = "\n".join(f"Alex: message {i} about the plan" for i in range(12))
    up = client.post("/api/upload", data={"text": text}).json()["upload_id"]
    j = wait_job(client, client.post("/api/analyse", json=analyse_body(up)).json()["job_id"])
    assert any("Only one speaker" in n for n in j["result"]["summary"]["notes"])


@pytest.mark.parametrize("n,ok", [(1, True), (10, True), (37, True), (20000, True), (0, False), (-5, False), (20001, False)])
def test_volume_accepts_any_number_from_one_to_the_cap(client, n, ok):
    up = client.post("/api/demo").json()["upload_id"]
    for mode in ("last", "sample"):
        r = client.post("/api/analyse", json=analyse_body(up, volume={"mode": mode, "n": n}))
        assert (r.status_code == 200) is ok and (ok or r.status_code == 422)
        if ok:
            j = wait_job(client, r.json()["job_id"]); assert j["state"] == "done" and j["result"]["summary"]["messages_in_scope"] == min(n, j["result"]["summary"]["messages_total"])
            assert j["result"]["summary"]["volume"] == {"mode": mode, "n": n}
    assert client.post("/api/analyse", json=analyse_body(up, volume={"mode": "last", "n": 5.5})).status_code == 422
    assert client.post("/api/analyse", json=analyse_body(up, volume={"mode": "last", "n": "10"})).status_code == 422
