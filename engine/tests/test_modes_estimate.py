"""Screening and In-depth in the API, the old names (quick and thorough) for old clients, the 2,000 message limit, and the plain time estimate shown before a run."""
import json
import pytest

from conftest import analyse_body, wait_job, engine
from ptb_app import config, estimate, pipeline
from test_claude_cli import fake as fake_claude, demo                       # the pretend `claude` process

ENGINES = ("claude_cli", "ollama", "anthropic", "openai")


def test_options_describe_the_modes_and_the_numbers_behind_the_estimates(client):
    o = client.get("/api/options").json(); m = o["engine_modes"]
    assert m["default"] == "screening" and m["api_default"] == "screening" and [x["key"] for x in m["options"]] == ["screening", "in_depth"] and m["aliases"] == {"quick": "screening", "thorough": "in_depth"}
    assert [x["label"] for x in m["options"]] == ["Screening", "In-depth"] and m["max_ai_messages"] == 2000
    assert m["options"][0]["use_when"] == "A precise first look at the whole chat." and m["options"][1]["use_when"] == "A slower second look for decisions that matter."
    assert [[x["key"] for x in e["modes"]] for e in o["engines"]] == [[], ["screening", "in_depth"], ["screening", "in_depth"], ["screening", "in_depth"], ["screening", "in_depth"], ["screening", "in_depth"]]                # rules, claude_cli, ollama, anthropic, openai
    for e in o["engines"][1:]:
        s, d = e["modes"]; assert set(s) == {"key", "label", "description", "use_when", "reads_up_to", "max_messages", "estimate_per_100_messages_seconds", "by_model", "examples", "free", "cost_points"} and (s["label"], d["label"]) == ("Screening", "In-depth")
        assert s["reads_up_to"] == d["reads_up_to"] == 2000 and s["max_messages"] == d["max_messages"] == -(-2000 // 0.95) and 0 < s["estimate_per_100_messages_seconds"] < d["estimate_per_100_messages_seconds"] and s["by_model"]
        assert s["use_when"] == m["options"][0]["use_when"] and [x["messages"] for x in s["examples"]] == [100, 350, 1000, 2000] and all(x["seconds"] > 0 and x["text"] for x in s["examples"])
        assert [x["seconds"] for x in s["examples"]] == sorted(x["seconds"] for x in s["examples"]) and all(a["seconds"] < b["seconds"] for a, b in zip(s["examples"], d["examples"]))
    cli = engine(o, "claude_cli"); assert [(x["key"], x["reads_up_to"]) for x in cli["modes"]] == [("screening", 2000), ("in_depth", 2000)] and set(cli["modes"][0]["by_model"]) == {"haiku", "sonnet"}
    assert engine(o, "ollama")["modes"][1]["estimate_per_100_messages_seconds"] > 3 * cli["modes"][1]["estimate_per_100_messages_seconds"]          # one call at a time against three: measured about 4.5 times slower on this Mac
    est = m["estimate"]; assert set(est["engines"]) == set(ENGINES) and est["engines"]["claude_cli"]["reads_up_to"] == 2000 == est["engines"]["ollama"]["reads_up_to"]
    assert est["engines"]["claude_cli"]["calls_at_once"] == 3 and est["engines"]["ollama"]["calls_at_once"] == 1 and est["engines"]["claude_cli"]["seconds"]["haiku"]["reading_window"] > 0 and est["engines"]["claude_cli"]["seconds"]["haiku"]["check_call"] > 0
    assert est["fixed_seconds"] > 0 and est["overhead"] >= 1 and 0 < est["share_ai_can_read"] <= 1 and "formula" in est and set(est["passes"]) == {"screening", "in_depth"} and o["limits"]["max_ai_messages"] == 2000


def test_the_mode_is_checked_and_defaults_to_screening_and_the_old_names_still_work(client, fake_claude):
    up = demo(client)
    for bad in ("fast", "QUICK", "Screening", 1, ""):
        r = client.post("/api/analyse", json=analyse_body(up, engine={"key": "claude_cli", "consent_cloud": True, "mode": bad})); assert r.status_code == 422, bad
    got = {}
    for mode in (None, "screening", "in_depth", "quick", "thorough"):
        eng = {"key": "claude_cli", "consent_cloud": True, **({"mode": mode} if mode else {})}
        r = client.post("/api/analyse", json=analyse_body(up, engine=eng)); j = wait_job(client, r.json()["job_id"])
        assert j["state"] == "done", mode; got[mode] = j["result"]["summary"]["engine_used"]["mode"]
        assert j["result"]["summary"]["ai_read"]["cap"] == 2000 and j["result"]["summary"]["depth"]["mode"] == got[mode]
    assert got == {None: "screening", "screening": "screening", "in_depth": "in_depth", "quick": "screening", "thorough": "in_depth"}
    r = client.post("/api/analyse", json=analyse_body(up, engine={"key": "rules", "mode": "quick"})); j = wait_job(client, r.json()["job_id"])                         # the word rules have no modes: ignored
    assert j["state"] == "done" and "mode" not in j["result"]["summary"]["engine_used"] and j["result"]["summary"]["ai_read"] is None and j["result"]["summary"]["depth"] is None


def test_the_names_of_the_modes_in_plain_code():
    assert [estimate.normalise_mode(x) for x in (None, "", "screening", "in_depth", "quick", "thorough", " QUICK ", "nonsense")] == ["screening", "screening", "screening", "in_depth", "screening", "in_depth", "screening", "screening"]
    assert config.MODES == ("screening", "in_depth") and config.DEFAULT_MODE == "screening"


# ---- the estimate -------------------------------------------------------------------------------------------------------------------------------------------------------------------

def post(client, up, key="claude_cli", model=None, **over):
    body = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "engine": {"key": key, **({"model": model} if model else {})}}; body.update(over)
    return client.post("/api/estimate", json=body)


def test_estimate_has_both_modes_in_plain_words(client):
    up = demo(client); n = client.post("/api/demo").json()["messages"]
    j = post(client, up).json(); assert set(j) == {"messages_in_scope", "engine", "modes", "ai_limit"} and j["messages_in_scope"] == n and j["engine"] == "claude_cli" and set(j["modes"]) == {"screening", "in_depth"}
    for mode, e in j["modes"].items():
        assert set(e) == {"mode", "ai_reads", "seconds", "minutes", "text", "first_results_seconds", "cost"} and e["mode"] == mode and e["text"].endswith(" for your chat") and e["seconds"] > 0 and e["minutes"] >= 1 and e["ai_reads"] <= n
    assert j["modes"]["screening"]["seconds"] < j["modes"]["in_depth"]["seconds"] and j["ai_limit"]["over"] == 0 and j["ai_limit"]["text"] == "" and j["ai_limit"]["suggest"] is None
    r = post(client, up, "rules").json(); assert r["modes"] == {} and r["rules"]["text"] == "a few seconds for your chat"


def test_estimate_follows_the_scope_and_the_engine(client):
    text = "\n".join(f"{'Sam Lee' if i % 2 else 'Alex Rowe'}: Please can we meet about the plan number {i}? The budget is {i}K." for i in range(1, 801)) + "\n"
    up = client.post("/api/upload", data={"text": text}).json()["upload_id"]
    whole = post(client, up).json(); small = post(client, up, volume={"mode": "last", "n": 40}).json(); assert small["messages_in_scope"] == 40 and whole["messages_in_scope"] == 800
    assert small["modes"]["in_depth"]["seconds"] < whole["modes"]["in_depth"]["seconds"] and whole["modes"]["in_depth"]["ai_reads"] == 800 and whole["modes"]["screening"]["ai_reads"] == 800        # every message is read
    oll = post(client, up, "ollama").json(); assert oll["modes"]["in_depth"]["seconds"] > 3 * whole["modes"]["in_depth"]["seconds"] and oll["modes"]["screening"]["ai_reads"] == 800                 # a local model is slower (measured: Ollama 426 s, Claude 85 s for 350 messages in In-depth)
    assert ("minutes" in oll["modes"]["in_depth"]["text"] or "hour" in oll["modes"]["in_depth"]["text"]) and oll["modes"]["screening"]["text"].startswith("about ")
    sonnet = post(client, up, "claude_cli", "sonnet").json(); assert sonnet["modes"]["in_depth"]["seconds"] > whole["modes"]["in_depth"]["seconds"]


def test_a_chat_over_the_limit_is_told_so_plainly_with_the_latest_2000_as_the_way_out(client):
    text = "\n".join(f"{'Sam Lee' if i % 2 else 'Alex Rowe'}: Please can we meet about the plan number {i}? The budget is {i}K and it is late." for i in range(1, 2501)) + "\n"
    up = client.post("/api/upload", data={"text": text}).json()["upload_id"]
    j = post(client, up).json(); lim = j["ai_limit"]
    assert j["modes"]["screening"]["ai_reads"] == j["modes"]["in_depth"]["ai_reads"] == 2000 and lim["max_messages"] == 2000 and lim["substantive"] == 2500 and lim["over"] == 500 and lim["suggest"] == {"volume": {"mode": "last", "n": 2000}}
    assert "2,000" in lim["text"] and "latest 2,000" in lim["text"] and "500" in lim["text"] and "word rules only" in lim["text"]
    from test_plain_language import check
    check([("ai_limit", lim["text"])])
    small = post(client, up, volume={"mode": "last", "n": 2000}).json(); assert small["ai_limit"]["over"] == 0 and small["ai_limit"]["suggest"] is None and small["modes"]["screening"]["ai_reads"] == 2000
    assert post(client, up, "rules").json()["ai_limit"]["over"] == 500                                     # the page can say it before an engine is chosen


def test_a_run_over_the_limit_reads_the_strongest_2000_and_says_exactly_how_many_it_read():
    rows = [("Sam Lee" if i % 2 else "Alex Rowe", f"Please can we meet about the project plan number {i}? It was due {i} days ago and the budget is {i}K.") for i in range(1, 2301)]
    from aifakes import PretendModel
    msgs = [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows, 1)]
    req = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="balanced", engine={"key": "claude_cli", "model": "haiku", "mode": "screening"}, context={"key": "general", "areas": []})
    r = pipeline.run(msgs, req, PretendModel()); ar = r["summary"]["ai_read"]; notes = r["summary"]["notes"]
    assert ar["substantive"] == 2300 and ar["read"] == 2000 and ar["over_limit"] == 300 and ar["cap"] == 2000
    assert "This chat has 2,300 messages with something to read. The AI read 2,000 of them, spread over the whole chat. The other 300 used the word rules only." in notes
    assert "To let the AI read every message, choose the latest 2,000 messages." in notes
    last = pipeline.run(msgs[-2000:], req, PretendModel())["summary"]["ai_read"]; assert last["read"] == 2000 and last["over_limit"] == 0         # the latest 2,000: all of them are read


def test_estimate_errors(client):
    assert post(client, "nope").status_code == 404 and post(client, "nope").json()["code"] == "upload_not_found"
    up = demo(client)
    assert client.post("/api/estimate", json={"upload_id": up}).status_code == 422 and post(client, up, "gpt").status_code == 422
    assert client.post("/api/estimate", json={"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "engine": {"key": "rules"}, "extra": 1}).status_code == 422


def test_the_estimate_words_are_plain_and_honest():
    assert estimate.words(3) == "a few seconds" and estimate.words(7) == "a few seconds" and estimate.words(8) == "less than a minute" and estimate.words(30) == "less than a minute" and estimate.words(60) == "about 1 minute" and estimate.words(150) == "about 3 minutes"
    assert estimate.words(3600) == "about 1 hour" and estimate.words(7200) == "about 2 hours" and estimate.words(20000) == "more than 2 hours"
    from test_plain_language import check
    check([("t", estimate.words(s) + " for your chat") for s in (3, 30, 60, 150, 3600, 7200, 20000)])


def test_the_estimate_matches_the_plan_and_grows_with_the_chat():
    last = 0
    for n in (10, 100, 350, 1000, 5000, 20000):
        for key in ENGINES:
            q, t = estimate.seconds(n, key, None, "screening"), estimate.seconds(n, key, None, "in_depth"); assert 0 < q < t
            assert estimate.reads(n, key, "screening") <= config.MAX_AI_MESSAGES and estimate.reads(n, key, "in_depth") <= config.MAX_AI_MESSAGES
        s = estimate.seconds(n, "claude_cli", "haiku", "in_depth"); assert s >= last; last = s
    top = -(-2000 // 0.95); assert abs(estimate.seconds(20000, "claude_cli", "haiku", "in_depth") - estimate.seconds(int(top), "claude_cli", "haiku", "in_depth") - estimate.PER_MESSAGE_S * (20000 - int(top))) < 0.01         # the AI reads no more than 2,000: only the word rules' tiny part grows
    assert estimate.seconds(350, "claude_cli", "haiku", "screening") < estimate.seconds(350, "claude_cli", "haiku", "in_depth") < 150


@pytest.mark.parametrize("n,sub,mode,measured", [(350, 345, "screening", 46.6), (350, 345, "in_depth", 85.2), (1050, 1035, "screening", 103.6), (1050, 1035, "in_depth", 216.6), (2100, 2070, "screening", 187.8), (2100, 2070, "in_depth", 414.5)])
def test_the_estimate_is_close_to_what_the_real_claude_command_took_on_made_up_chats(n, sub, mode, measured):
    """Seconds for the whole run measured with the real `claude` command (Haiku, 3 calls at once) on SYNTHETIC chats (README, Speed). The estimate may run a little high, never far off."""
    e = estimate.seconds(n, "claude_cli", "haiku", mode, sub); assert 0.9 * measured <= e <= 1.25 * measured, (e, measured)


def test_a_real_run_has_the_reads_the_estimate_expected(client, fake_claude):
    up = demo(client); n = client.post("/api/demo").json()["messages"]
    for mode in ("screening", "in_depth"):
        j = wait_job(client, client.post("/api/analyse", json=analyse_body(up, engine={"key": "claude_cli", "consent_cloud": True, "mode": mode})).json()["job_id"])
        assert j["result"]["summary"]["ai_read"]["read"] <= estimate.reads(n, "claude_cli", mode) + 1


def test_the_straight_line_a_page_can_draw_matches_the_estimate_at_the_cap(client):
    o = client.get("/api/options").json()
    for e in o["engines"][1:]:
        for mode in e["modes"]:
            top = mode["max_messages"]; line = mode["estimate_per_100_messages_seconds"] * top / 100.0
            assert abs(line - estimate.seconds(top, e["key"], e.get("default_model"), mode["key"])) <= max(1.0, 0.03 * line)


def test_a_running_ai_job_says_about_how_many_seconds_it_will_take(client, fake_claude):
    up = demo(client)
    for mode in ("screening", "in_depth"):
        jid = client.post("/api/analyse", json=analyse_body(up, engine={"key": "claude_cli", "consent_cloud": True, "mode": mode})).json()["job_id"]; j = wait_job(client, jid)
        n = j["result"]["summary"]["messages_in_scope"]; assert 0 < j["estimate_seconds"] and abs(j["estimate_seconds"] - estimate.seconds(n, "claude_cli", "haiku", mode)) <= 12            # the estimate is told before the run, with the messages that have something to read worked out roughly
    jid = client.post("/api/analyse", json=analyse_body(up)).json()["job_id"]; assert "estimate_seconds" not in wait_job(client, jid)                      # the word rules: no estimate
