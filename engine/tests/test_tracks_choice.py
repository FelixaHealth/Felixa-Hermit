"""The person chooses which model reads the Tracks (the owner, 2026-11-03: "In terms of AI model, let me always choose and suggest best alternative."): which ids each engine accepts (`engine.tracks_model`), that the Tracks windows
use the chosen model while every other pass keeps the model of the run, that a weaker model that was chosen is never lifted to the stronger one (time, price, the job's estimate), the list `engines[].tracks_options` that the page
draws, and that the numbers the list quotes are the ones in the logs of the test that measured them. No real model, no network: the pretend model is tests/aifakes.PretendModel."""
import re
from pathlib import Path

import pytest

from aifakes import PretendModel, kind_of
from conftest import analyse_body, wait_job
from test_tracks_ai import ROWS, chat, request, reads_as_entries, RULES, api_chat, CHAT
from ptb_app import callers, config, estimate, pipeline, secrets_mem, tracks_models as TM
from ptb_app.main import store

APP = Path(__file__).resolve().parent.parent
LOGS = APP / "tests" / "track_ai_sets" / "results"
KEYS = ("conflict", "escalation", "empathy", "moral", "passive")
QWEN = [{"id": "qwen2.5:32b", "size_gb": 19.9}, {"id": "qwen2.5:14b", "size_gb": 9.0}, {"id": "qwen2.5:7b", "size_gb": 4.7}]


class Recording(PretendModel):
    """The pretend model, noting the model each call was made with."""
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw); self.models: dict[str, list[str]] = {}

    async def __call__(self, system, user, model, schema):
        self.models.setdefault(kind_of(system), []).append(model)
        return await super().__call__(system, user, model, schema)


def with_choice(tracks, chosen, run_model="haiku", engine="claude_cli"):
    req = request(tracks, engine=engine); req["engine"]["model"] = run_model
    if chosen: req["engine"]["tracks_model"] = chosen
    return req


# ---- which ids an engine accepts -------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("engine, model, installed, want", [
    ("claude_cli", "sonnet", None, True), ("claude_cli", "haiku", None, True), ("claude_cli", "opus", None, False), ("claude_cli", "claude-sonnet-5-5", None, False),
    ("openai", "gpt-5", None, True), ("openai", "gpt-5-mini", None, True), ("openai", "gpt-4o", None, False), ("openai", "sonnet", None, False),
    ("ollama", "qwen2.5:7b", QWEN, True), ("ollama", "qwen2.5:32b", QWEN, True), ("ollama", "llama3.1:8b", QWEN, False), ("ollama", "qwen2.5:7b", [], False), ("ollama", "qwen2.5:7b", None, False),
    ("anthropic", "claude-sonnet-5-5", None, True), ("anthropic", "claude-haiku-5-5", None, True), ("anthropic", "claude-opus-5-5", None, True), ("anthropic", "some-future-id", None, True), ("anthropic", "", None, False),
    ("rules", "sonnet", None, False), ("rules", "", None, False),
])
def test_each_engine_takes_the_models_it_lists(engine, model, installed, want):
    assert TM.allowed(engine, model, installed) is want


def test_the_lists_are_the_ones_the_engine_offers_for_the_run():
    assert [i for i, _ in TM.listed("claude_cli")] == [m for m, _ in config.CLAUDE_CLI_MODELS] and [i for i, _ in TM.listed("openai")] == [m for m, _ in config.OPENAI_MODELS]
    assert [i for i, _ in TM.listed("anthropic")] == [m for m, _ in config.ANTHROPIC_MODELS] and TM.listed("rules") == []
    assert [i for i, _ in TM.listed("ollama", QWEN)] == ["qwen2.5:32b", "qwen2.5:14b", "qwen2.5:7b"] and TM.listed("ollama", None) == []


def test_the_suggestion_is_the_stronger_model_of_the_engine_and_the_word_rules_have_none():
    assert TM.suggested("claude_cli") == "sonnet" and TM.suggested("openai") == "gpt-5" and TM.suggested("anthropic") == "claude-sonnet-5-5"
    assert TM.suggested("ollama", QWEN) == "qwen2.5:32b" and TM.suggested("rules") is None


# ---- through the request ---------------------------------------------------------------------------------------------------------------------------------------------------------------

def start(client, monkeypatch, engine, tracks=("conflict",), model=None):
    """A run of the chat of tests/test_tracks_ai.py with the pretend model; returns (the response, the model)."""
    model = model or Recording(tracks=reads_as_entries(RULES))
    monkeypatch.setattr(config, "claude_cli_path", lambda: "/x/claude"); monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: model if key != "rules" else None)
    up = api_chat(client, CHAT)
    return client.post("/api/analyse", json=analyse_body(up, engine=engine, tracks=list(tracks))), model


def test_the_claude_command_takes_a_listed_model_and_refuses_another(client, monkeypatch):
    r, model = start(client, monkeypatch, {"key": "claude_cli", "model": "sonnet", "consent_cloud": True, "tracks_model": "haiku"}); assert r.status_code == 200, r.text
    j = wait_job(client, r.json()["job_id"]); assert j["state"] == "done", j
    assert set(model.models["tracks"]) == {"haiku"} and set(model.models["reading"]) == {"sonnet"}                 # the run is on Sonnet, the Tracks were read by the model that was chosen
    assert j["result"]["tracks_read"]["model"] == "haiku" and j["result"]["tracks_read"]["model_label"] == "Haiku" and j["result"]["summary"]["engine_used"]["model"] == "sonnet"
    r, _ = start(client, monkeypatch, {"key": "claude_cli", "model": "haiku", "consent_cloud": True, "tracks_model": "opus"})
    assert r.status_code == 400 and r.json()["code"] == "model_not_found"


def test_openai_takes_a_listed_model_and_refuses_another(client, monkeypatch):
    secrets_mem.set_key("sk-test-OPENAI-KEY-0000000000000", "openai")
    try:
        r, _ = start(client, monkeypatch, {"key": "openai", "model": "gpt-5-mini", "consent_cloud": True, "tracks_model": "gpt-4o"}); assert r.status_code == 400 and r.json()["code"] == "model_not_found"
        r, _ = start(client, monkeypatch, {"key": "openai", "model": "gpt-5-mini", "consent_cloud": True, "tracks_model": "gpt-5-mini"}); assert r.status_code == 200, r.text
        wait_job(client, r.json()["job_id"])
    finally: secrets_mem.clear_key("openai")


def test_the_anthropic_route_takes_any_id_that_has_the_right_letters(client, monkeypatch):
    secrets_mem.set_key("sk-ant-api03-TEST-KEY-VALUE-000")
    r, model = start(client, monkeypatch, {"key": "anthropic", "model": "claude-haiku-5-5", "consent_cloud": True, "tracks_model": "claude-opus-5-5"}); assert r.status_code == 200, r.text
    assert wait_job(client, r.json()["job_id"])["state"] == "done" and set(model.models["tracks"]) == {"claude-opus-5-5"} and set(model.models["reading"]) == {"claude-haiku-5-5"}
    r, _ = start(client, monkeypatch, {"key": "anthropic", "model": "claude-haiku-5-5", "consent_cloud": True, "tracks_model": "two words"}); assert r.status_code == 422        # the letters of the field are checked like those of `model`


def test_the_local_engine_takes_an_installed_model_and_refuses_one_that_is_not_installed(client, monkeypatch):
    monkeypatch.setattr(callers, "ollama_models", lambda: QWEN)
    r, _ = start(client, monkeypatch, {"key": "ollama", "model": "qwen2.5:7b", "tracks_model": "llama3.1:8b"}); assert r.status_code == 400 and r.json()["code"] == "model_not_found"
    r, model = start(client, monkeypatch, {"key": "ollama", "model": "qwen2.5:7b", "tracks_model": "qwen2.5:7b"}); assert r.status_code == 200, r.text
    assert wait_job(client, r.json()["job_id"])["state"] == "done" and set(model.models["tracks"]) == {"qwen2.5:7b"}               # the strongest installed one is not put in its place


def test_the_word_rules_ignore_the_field(client, monkeypatch):
    up = api_chat(client, CHAT)
    r = client.post("/api/analyse", json=analyse_body(up, engine={"key": "rules", "tracks_model": "sonnet"}, tracks=["conflict"])); assert r.status_code == 200, r.text
    j = wait_job(client, r.json()["job_id"]); assert j["state"] == "done" and j["result"]["tracks_read"]["by"] == "rules" and "model" not in j["result"]["tracks_read"]
    r = client.post("/api/analyse", json=analyse_body(up, engine={"key": "rules", "tracks_model": "no such model!"}, tracks=["conflict"])); assert r.status_code == 422        # the letters are checked all the same


def test_a_model_that_is_not_a_string_is_refused(client):
    up = api_chat(client, CHAT)
    for bad in (5, ["sonnet"], True, ""):
        r = client.post("/api/analyse", json=analyse_body(up, engine={"key": "rules", "tracks_model": bad}))
        assert r.status_code in (422, 200), bad          # "" is "no choice" (left out); the others are not strings
        if bad != "": assert r.status_code == 422, bad


def test_the_estimate_route_follows_the_choice(client):
    up = api_chat(client, CHAT)
    body = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "tracks": ["conflict", "empathy"]}
    plain = client.post("/api/estimate", json={**body, "engine": {"key": "claude_cli", "model": "haiku"}}).json()
    chosen = client.post("/api/estimate", json={**body, "engine": {"key": "claude_cli", "model": "haiku", "tracks_model": "haiku"}}).json()
    assert plain["tracks"]["model"] == "sonnet" and chosen["tracks"]["model"] == "haiku"
    assert chosen["tracks"]["extra_seconds"] <= plain["tracks"]["extra_seconds"] and chosen["modes"]["screening"]["seconds"] <= plain["modes"]["screening"]["seconds"]


# ---- a whole run ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_tracks_windows_use_the_chosen_model_and_every_other_pass_the_model_of_the_run():
    model = Recording(tracks=reads_as_entries(RULES)); res = pipeline.run(chat(ROWS), with_choice(["conflict", "empathy"], "haiku", run_model="sonnet"), model, None, None, None)
    assert set(model.models["tracks"]) == {"haiku"} and len(model.models["tracks"]) == 2
    assert {"reading", "hints", "patterns"} <= set(model.models) and set(model.models["empathy"]) == {"haiku"}          # Empathy has a pass of its own and is read by the model the person chose for the tracks
    for kind, used in model.models.items():
        if kind not in ("tracks", "empathy"): assert set(used) == {"sonnet"}, (kind, used)
    assert res["tracks_read"]["model"] == "haiku" and res["tracks_read"]["model_label"] == "Haiku" and res["summary"]["engine_used"]["model"] == "sonnet"


def test_a_choice_that_is_the_suggestion_changes_nothing():
    a = Recording(tracks=reads_as_entries(RULES)); b = Recording(tracks=reads_as_entries(RULES))
    ra = pipeline.run(chat(ROWS), with_choice(["conflict"], None), a, None, None, None); rb = pipeline.run(chat(ROWS), with_choice(["conflict"], "sonnet"), b, None, None, None)
    assert a.models == b.models and set(a.models["tracks"]) == {"sonnet"} and ra["tracks"] == rb["tracks"] and ra["tracks_read"] == rb["tracks_read"]


def test_a_weaker_model_that_was_chosen_is_not_lifted_to_the_stronger_one():
    for engine, run_model, weak, strong in (("claude_cli", "haiku", "haiku", "sonnet"), ("claude_cli", "sonnet", "haiku", "sonnet")):
        model = Recording(tracks=reads_as_entries(RULES)); res = pipeline.run(chat(ROWS), with_choice(["conflict"], weak, run_model=run_model, engine=engine), model, None, None, None)
        assert set(model.models["tracks"]) == {weak} and strong not in model.models["tracks"] and res["tracks_read"]["model"] == weak


def test_the_local_engine_reads_with_the_model_that_was_chosen_not_the_strongest_installed(monkeypatch):
    monkeypatch.setattr(callers, "ollama_models", lambda: QWEN)
    model = Recording(tracks=reads_as_entries(RULES)); req = with_choice(["conflict", "empathy"], "qwen2.5:7b", run_model="qwen2.5:7b", engine="ollama")
    res = pipeline.run(chat(ROWS), req, model, None, None, None)
    assert set(model.models["tracks"]) == {"qwen2.5:7b"} and set(model.models["empathy"]) == {"qwen2.5:7b"} and res["tracks_read"]["model"] == "qwen2.5:7b"


# ---- the time and the price follow the choice ---------------------------------------------------------------------------------------------------------------------------------

def test_the_seconds_of_a_call_follow_the_chosen_model_and_are_not_lifted():
    assert estimate.track_call_seconds("claude_cli", "sonnet", "haiku") == estimate.TRACK_SECONDS[("claude_cli", "haiku")] != estimate.track_call_seconds("claude_cli", "sonnet")
    assert estimate.track_call_seconds("claude_cli", "haiku", "haiku") == 4.2 and estimate.track_call_seconds("claude_cli", "haiku") == 4.5          # no choice: the stronger one, as before
    assert estimate.track_call_seconds("openai", "gpt-5", "gpt-5-mini") == 5.5 and estimate.track_call_seconds("openai", "gpt-5-mini") == 7.0
    assert estimate.track_model("claude_cli", "haiku", "haiku") == "haiku" and estimate.track_model("claude_cli", "haiku") == "sonnet"


def test_the_plan_for_a_chat_names_the_chosen_model_and_is_not_dearer_than_the_suggestion():
    plain = estimate.for_chat(1000, "claude_cli", "haiku", None, 5); chosen = estimate.for_chat(1000, "claude_cli", "haiku", None, 5, "haiku")
    assert plain["tracks"]["model"] == "sonnet" and chosen["tracks"]["model"] == "haiku"
    assert chosen["tracks"]["extra_seconds"] < plain["tracks"]["extra_seconds"]
    assert chosen["modes"]["screening"]["cost"]["usd"] < plain["modes"]["screening"]["cost"]["usd"] and chosen["modes"]["screening"]["seconds"] < plain["modes"]["screening"]["seconds"]
    assert estimate.for_chat(1000, "claude_cli", "haiku", None, 5, None) == plain


def test_the_estimate_of_a_job_follows_the_choice(client, monkeypatch):
    monkeypatch.setattr(config, "claude_cli_path", lambda: "/x/claude"); seen = []
    monkeypatch.setattr(store, "set_estimate", lambda jid, seconds: seen.append(seconds)); monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: Recording(tracks=reads_as_entries(RULES)) if key != "rules" else None)
    up = api_chat(client, CHAT * 30)
    for eng in ({"key": "claude_cli", "model": "haiku", "consent_cloud": True}, {"key": "claude_cli", "model": "haiku", "consent_cloud": True, "tracks_model": "haiku"}):
        r = client.post("/api/analyse", json=analyse_body(up, engine=eng, tracks=list(KEYS))); assert r.status_code == 200, r.text
        wait_job(client, r.json()["job_id"])
    assert len(seen) == 2 and seen[1] < seen[0]


def test_the_meter_of_a_run_starts_from_the_seconds_of_the_chosen_model(monkeypatch):
    asked = []; real = estimate.track_call_seconds
    monkeypatch.setattr(estimate, "track_call_seconds", lambda *a, **k: (asked.append(a), real(*a, **k))[1])
    pipeline.run(chat(ROWS), with_choice(["conflict"], "haiku", run_model="sonnet"), Recording(tracks=reads_as_entries(RULES)), None, None, None)
    assert ("claude_cli", "sonnet", "haiku") in asked and real("claude_cli", "sonnet", "haiku") == 4.2


# ---- the list the page draws ---------------------------------------------------------------------------------------------------------------------------------------------------------

OPTION_KEYS = {"id", "label", "suggested", "measured", "why", "seconds_per_call", "usd_per_1000_messages"}


def test_every_engine_but_the_word_rules_has_a_list_with_the_suggestion_first(client, monkeypatch):
    monkeypatch.setattr(callers, "ollama_models", lambda: QWEN + [{"id": "llama3.1:8b", "size_gb": 4.9}])
    by = {e["key"]: e for e in client.get("/api/options").json()["engines"]}
    assert "rules" not in by                                                   # every reader is an AI
    for key in ("claude_cli", "anthropic", "openai", "ollama"):
        opts = by[key]["tracks_options"]
        assert opts and all(set(o) == OPTION_KEYS for o in opts), key
        assert opts[0]["suggested"] and opts[0]["id"] == by[key]["tracks_model"] and [o["suggested"] for o in opts].count(True) == 1, key
    assert [o["id"] for o in by["claude_cli"]["tracks_options"]] == ["sonnet", "haiku"] and sorted(o["id"] for o in by["ollama"]["tracks_options"]) == sorted(m["id"] for m in QWEN + [{"id": "llama3.1:8b"}])
    assert {o["id"] for o in by["claude_cli"]["tracks_options"]} == {m["id"] for m in by["claude_cli"]["models"]}                 # a model that the run cannot use is never offered for the Tracks, and none is left out


def test_the_list_without_ollama_is_empty_for_the_local_engine(client):
    by = {e["key"]: e for e in client.get("/api/options").json()["engines"]}
    assert by["ollama"]["tracks_options"] == []


def test_no_model_comes_before_a_measured_one_unless_it_is_the_suggestion():
    for engine, installed in (("claude_cli", None), ("anthropic", None), ("openai", None), ("ollama", QWEN), ("ollama", [{"id": "qwen2.5:72b"}, {"id": "qwen2.5:32b"}, {"id": "qwen2.5:7b"}, {"id": "llama3.1:8b"}]), ("ollama", [{"id": "llama3.1:8b"}, {"id": "mistral:7b"}])):
        opts = TM.options(engine, installed)
        for i, a in enumerate(opts):
            for b in opts[i + 1:]:
                if b["measured"] is not None and a["measured"] is None: assert a["suggested"], (engine, [o["id"] for o in opts])
                if a["measured"] is not None and b["measured"] is not None and not a["suggested"]: assert a["measured"] >= b["measured"]
        assert opts[0]["suggested"]
    big = TM.options("ollama", [{"id": "qwen2.5:72b"}, {"id": "qwen2.5:32b"}, {"id": "qwen2.5:7b"}])
    assert [o["id"] for o in big] == ["qwen2.5:72b", "qwen2.5:32b", "qwen2.5:7b"] and big[1]["measured"] == 0.57 and big[0]["measured"] is None          # the unmeasured suggestion first, then the measured one, then the rest


def test_a_model_that_was_not_measured_says_so_and_a_measured_one_quotes_its_numbers():
    by = {o["id"]: o for o in TM.options("claude_cli")}
    assert by["sonnet"]["why"].startswith("Suggested.") and "right in 84 of every 100 marks and found 78 of every 100" in by["sonnet"]["why"]
    assert by["haiku"]["why"].startswith("Cheaper and faster.") and "right in 77 of every 100 marks and found 77 of every 100" in by["haiku"]["why"]
    for engine in ("anthropic", "openai"):
        for o in TM.options(engine): assert o["measured"] is None and "has not measured" in o["why"], (engine, o)
    local = {o["id"]: o for o in TM.options("ollama", QWEN)}
    assert "right in 61 of every 100 marks" in local["qwen2.5:32b"]["why"] and "stays on this computer" in local["qwen2.5:32b"]["why"] and "has not measured it" in local["qwen2.5:7b"]["why"]


def test_the_sentences_of_the_list_are_plain_and_short():
    bad_words = re.compile(r"accura|verdict|diagnos|toxic|precision|recall|\bF1\b|kappa|threshold|held-out|\bblind\b", re.I)
    for engine, installed in (("claude_cli", None), ("anthropic", None), ("openai", None), ("ollama", QWEN)):
        for o in TM.options(engine, installed):
            assert not bad_words.search(o["why"]), o["why"]
            for sentence in re.split(r"(?<=[.!?])\s+", o["why"]): assert len(sentence.split()) <= 26, sentence


def test_the_seconds_and_the_price_of_the_list_are_the_estimates_of_the_server():
    by = {o["id"]: o for o in TM.options("claude_cli")}
    assert by["sonnet"]["seconds_per_call"] == 4.5 and by["haiku"]["seconds_per_call"] == 4.2 and by["sonnet"]["usd_per_1000_messages"] > by["haiku"]["usd_per_1000_messages"] > 0
    assert all(o["usd_per_1000_messages"] == 0.0 for o in TM.options("ollama", QWEN))


# ---- the numbers are the ones that were measured -------------------------------------------------------------------------------------------------------------------------------------

def parse(name):
    """(engine, model, mean precision, mean recall, mean F1) of the five tracks of a log, at confidence 2 or more (what the app uses)."""
    text = (LOGS / f"{name}.log").read_text(); head = re.search(r"engine (\w+) ([\w.:]+);", text)
    used = text[text.index("mark counts at confidence 2 or more"):]; used = used[:used.index("confidence 3 or more")]
    rows = [re.search(rf"^  {k} +(\d\.\d\d) +(\d\.\d\d) +(\d\.\d\d) ", used, re.M).groups() for k in KEYS]
    mean = lambda i: sum(float(r[i]) for r in rows) / len(rows)
    return head.group(1), head.group(2), mean(0), mean(1), mean(2)


@pytest.mark.parametrize("log", ["F2_sonnet", "F2_haiku", "F2_qwen32"])
def test_the_measured_numbers_of_the_list_are_the_ones_in_the_logs(log):
    engine, model, p, r, f1 = parse(log)
    assert (engine, model) in TM.MEASURED and TM.MEASURED[(engine, model)] == round(f1, 2), (log, f1)
    assert TM.MEASURED_RATES[(engine, model)] == (round(p * 100), round(r * 100)), (log, p, r)


def test_only_the_models_of_the_logs_are_measured():
    assert set(TM.MEASURED) == set(TM.MEASURED_RATES) == {("claude_cli", "sonnet"), ("claude_cli", "haiku"), ("ollama", "qwen2.5:32b")}
    assert TM.MEASURED_ON == "24 made-up chats, labelled by three AI helpers"
    assert all(re.search(r"final2\.json: 24 chats", (LOGS / f"{n}.log").read_text()) for n in ("F2_sonnet", "F2_haiku", "F2_qwen32"))


def test_the_prices_of_the_list_are_for_a_thousand_messages_and_five_tracks():
    assert TM.PRICE_MESSAGES == 1000
    sonnet = next(o for o in TM.options("claude_cli") if o["id"] == "sonnet")
    assert sonnet["usd_per_1000_messages"] == pytest.approx(estimate.cost(1000, "claude_cli", "sonnet", "screening", None, 5)["usd"] - estimate.cost(1000, "claude_cli", "sonnet", "screening", None, 0)["usd"], abs=0.005)


# ---- the independent review of 2026-11-03 ---------------------------------------------------------------------------------------------------------------------------------------------

def test_the_estimate_route_refuses_a_model_that_is_not_on_the_list_for_the_tracks(client, monkeypatch):
    up = api_chat(client, CHAT)
    body = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "tracks": ["conflict"]}
    for engine, bad in (("claude_cli", "claude-opus-5-5"), ("claude_cli", "gpt-4o"), ("openai", "nonexistent:1b")):
        r = client.post("/api/estimate", json={**body, "engine": {"key": engine, "model": None if engine == "claude_cli" else "gpt-5", "tracks_model": bad}})
        assert r.status_code == 400 and r.json()["code"] == "model_not_found" and bad not in r.text, (engine, bad, r.text)
    ok = client.post("/api/estimate", json={**body, "engine": {"key": "claude_cli", "tracks_model": "haiku"}}); assert ok.status_code == 200 and ok.json()["tracks"]["model"] == "haiku"
    monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:7b", "size_gb": 4.7}])
    assert client.post("/api/estimate", json={**body, "engine": {"key": "ollama", "tracks_model": "mistral:7b"}}).status_code == 400
    assert client.post("/api/estimate", json={**body, "engine": {"key": "ollama", "tracks_model": "qwen2.5:7b"}}).status_code == 200


def test_with_no_qwen_model_the_biggest_local_model_is_suggested_and_an_embedding_model_is_not_offered():
    inst = [{"id": "llama3.1:8b", "size_gb": 4.9}, {"id": "mistral:7b", "size_gb": 4.1}, {"id": "llama3.3:70b", "size_gb": 42.0}, {"id": "nomic-embed-text", "size_gb": 0.3}]
    assert TM.suggested("ollama", inst) == "llama3.3:70b" and [o["id"] for o in TM.options("ollama", inst)] == ["llama3.3:70b", "llama3.1:8b", "mistral:7b"]
    assert "biggest model installed" in TM.options("ollama", inst)[0]["why"] and "strongest" not in TM.options("ollama", inst)[0]["why"]
    qwen = [{"id": "qwen2.5:32b", "size_gb": 19.9}, {"id": "qwen2.5:7b", "size_gb": 4.7}]
    assert TM.suggested("ollama", qwen) == "qwen2.5:32b" and "strongest model installed" in TM.options("ollama", qwen)[0]["why"]
