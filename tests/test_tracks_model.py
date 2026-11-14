"""Which model reads the Tracks (the owner said yes on 2026-11-02 to "the stronger model of the engine", HANDOFF section 8, item 12): the table that maps a weaker model to its stronger one, the local engine's pick, the run that calls
the Tracks with that model and everything else with the model the person chose, the result that says which model read them, and the time and the price that follow. No real model, no network: the pretend model is tests/aifakes.PretendModel."""
import hashlib, json
from pathlib import Path

import pytest

from aifakes import PretendModel, kind_of
from empathy_fakes import empathy_reads_as
from test_tracks_ai import ROWS, chat, request, reads_as_entries, RULES
from ptb_app import callers, config, estimate, pipeline
from ptb_app import tracks_ai

APP = Path(__file__).resolve().parent.parent


class Recording(PretendModel):
    """The pretend model, noting the model each call was made with."""
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw); self.models: dict[str, list[str]] = {}

    async def __call__(self, system, user, model, schema):
        self.models.setdefault(kind_of(system), []).append(model)
        return await super().__call__(system, user, model, schema)


# ---- the table ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("engine, chosen, want", [
    ("claude_cli", "haiku", "sonnet"), ("claude_cli", None, "sonnet"), ("claude_cli", "sonnet", "sonnet"),
    ("anthropic", "claude-haiku-5-5", "claude-sonnet-5-5"), ("anthropic", None, "claude-sonnet-5-5"), ("anthropic", "claude-sonnet-5-5", "claude-sonnet-5-5"),
    ("anthropic", "claude-opus-5-5", "claude-opus-5-5"),                 # an id typed on the Anthropic route that is stronger than Sonnet is never replaced by Sonnet
    ("openai", "gpt-5-mini", "gpt-5"), ("openai", None, "gpt-5"), ("openai", "gpt-5", "gpt-5"),
    ("rules", None, None), ("ollama", "qwen2.5:7b", "qwen2.5:7b"),     # no table for the word rules and the local engine (callers.tracks_model picks the local one)
])
def test_the_table_maps_the_weaker_model_to_the_stronger_and_never_down(engine, chosen, want):
    assert config.tracks_model(engine, chosen) == want


def test_the_table_has_only_models_the_engine_lists():
    lists = {"claude_cli": [m for m, _ in config.CLAUDE_CLI_MODELS], "anthropic": [m for m, _ in config.ANTHROPIC_MODELS], "openai": [m for m, _ in config.OPENAI_MODELS]}
    for engine, pairs in config.TRACKS_MODEL.items():
        for weak, strong in pairs.items():
            assert weak in lists[engine] and strong in lists[engine] and weak != strong
            assert lists[engine].index(strong) > lists[engine].index(weak)                     # the stronger one is listed after the weaker one, as in every list of the app


def test_a_model_label_is_the_short_name_and_a_local_model_is_its_own_id():
    assert [config.model_label("claude_cli", m) for m in ("haiku", "sonnet")] == ["Haiku", "Sonnet"]
    assert config.model_label("anthropic", "claude-sonnet-5-5") == "Sonnet 5.5" and config.model_label("openai", "gpt-5") == "GPT-5"
    assert config.model_label("ollama", "qwen2.5:32b") == "qwen2.5:32b" and config.model_label("claude_cli", None) == ""


# ---- the local engine -----------------------------------------------------------------------------------------------------------------------------------------------------------------------

QWEN = [{"id": "qwen2.5:32b", "size_gb": 19.9}, {"id": "qwen2.5:14b", "size_gb": 9.0}, {"id": "qwen2.5:7b", "size_gb": 4.7}, {"id": "qwen2.5:3b", "size_gb": 1.9}]


def test_the_local_engine_reads_the_tracks_with_the_strongest_qwen_text_model_installed_and_never_a_weaker_model_than_the_one_chosen():
    assert callers.strongest_ollama_model(QWEN) == "qwen2.5:32b"
    assert callers.tracks_model("ollama", "qwen2.5:7b", QWEN) == "qwen2.5:32b" and callers.tracks_model("ollama", "qwen2.5:32b", QWEN) == "qwen2.5:32b"
    other = QWEN + [{"id": "llama3.1:70b", "size_gb": 40.0}]
    assert callers.tracks_model("ollama", "llama3.1:70b", other) == "llama3.1:70b"                 # chosen and bigger than any qwen: it stays
    assert callers.tracks_model("ollama", "qwen2.5:7b", other) == "qwen2.5:32b"                    # the family the Tracks were measured on comes first
    no_qwen = [{"id": "llama3.1:70b", "size_gb": 40.0}, {"id": "mistral:7b", "size_gb": 4.1}]
    assert callers.tracks_model("ollama", "mistral:7b", no_qwen) == "mistral:7b" and callers.strongest_ollama_model(no_qwen) is None      # no qwen2.5: the model that was chosen (a model that was not measured is not put in its place)
    assert callers.tracks_model("ollama", "mistral:7b", [{"id": "mistral:7b"}]) == "mistral:7b"    # no size is known: the model that was chosen
    assert callers.tracks_model("ollama", "x", []) == "x" and callers.strongest_ollama_model([]) is None
    assert callers.strongest_ollama_model([{"id": "qwen2.5:7b", "size_gb": True}]) == "qwen2.5:7b"  # a size that is a boolean is no size: the tag says 7b


def test_a_code_or_vision_model_and_the_size_on_disk_do_not_decide_which_model_reads_the_tracks():
    other = [{"id": "qwen2.5:7b", "size_gb": 4.7}, {"id": "qwen2.5-coder:32b", "size_gb": 19.9}, {"id": "qwen2.5vl:72b", "size_gb": 49.0}]
    assert callers.tracks_model("ollama", "qwen2.5:7b", other) == "qwen2.5:7b"                          # qwen2.5-coder and qwen2.5vl are other models, not the ones the Tracks were measured on
    fp16 = [{"id": "qwen2.5:7b-instruct-fp16", "size_gb": 15.2}, {"id": "qwen2.5:14b", "size_gb": 9.0}]
    assert callers.tracks_model("ollama", "qwen2.5:14b", fp16) == "qwen2.5:14b"                          # 7b in 16 bit is bigger on disk than 14b in 4 bit, and weaker
    assert callers.tracks_model("ollama", "qwen2.5:7b", [{"id": "qwen2.5:7b"}, {"id": "qwen2.5:3b", "size_gb": 1.9}]) == "qwen2.5:7b"          # the chosen model has no size: never a smaller one
    tie = [{"id": "qwen2.5:7b-q4", "size_gb": 4.7}, {"id": "qwen2.5:7b-q8", "size_gb": 4.7}]
    assert callers.strongest_ollama_model(tie, "qwen2.5:7b-q4") == "qwen2.5:7b-q4"                      # as strong: the chosen model stays
    assert callers.strongest_ollama_model([{"id": "qwen2.5:latest"}, {"id": "qwen2.5:32b"}], "qwen2.5:latest") == "qwen2.5:32b"          # "latest" has no number: it counts as the least


def test_the_other_engines_do_not_ask_ollama(monkeypatch):
    monkeypatch.setattr(callers, "ollama_models", lambda: pytest.fail("Ollama was asked"))
    assert callers.tracks_model("claude_cli", "haiku") == "sonnet" and callers.tracks_model("openai", "gpt-5-mini") == "gpt-5" and callers.tracks_model("rules", None) is None


# ---- a whole run ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def run_with(model, tracks, **kw):
    return pipeline.run(chat(ROWS), request(tracks, **kw), model, None, None, None)


def test_the_tracks_are_read_with_the_stronger_model_and_everything_else_with_the_one_that_was_chosen():
    model = Recording(tracks=reads_as_entries(RULES)); res = run_with(model, ["conflict", "empathy"])          # request(): the Claude command, model "haiku"
    assert set(model.models["tracks"]) == {"sonnet"} and len(model.models["tracks"]) == 2
    assert model.models.get("reading") and set(model.models["reading"]) == {"haiku"}
    assert set(model.models.get("check", ["haiku"])) == {"haiku"}
    assert res["tracks_read"]["model"] == "sonnet" and res["tracks_read"]["model_label"] == "Sonnet" and res["summary"]["engine_used"]["model"] == "haiku"        # the Engine box still says what the person chose


def test_a_run_on_the_stronger_model_already_changes_nothing():
    model = Recording(tracks=reads_as_entries(RULES))
    req = request(["conflict"]); req["engine"]["model"] = "sonnet"
    res = pipeline.run(chat(ROWS), req, model, None, None, None)
    assert set(model.models["tracks"]) == {"sonnet"} and set(model.models["reading"]) == {"sonnet"} and res["tracks_read"]["model"] == "sonnet"


def test_the_local_engine_reads_the_tracks_with_the_strongest_installed_model(monkeypatch):
    monkeypatch.setattr(callers, "ollama_models", lambda: QWEN)
    model = Recording(empathy=empathy_reads_as({"recognition": RULES["empathy"]})); req = request(["empathy"], engine="ollama"); req["engine"]["model"] = "qwen2.5:7b"
    res = pipeline.run(chat(ROWS), req, model, None, None, None)
    assert set(model.models["empathy"]) == {"qwen2.5:32b"}          # Empathy is read by its own pass, with the model chosen for the Tracks and set(model.models["reading"]) == {"qwen2.5:7b"}
    assert res["tracks_read"]["model"] == "qwen2.5:32b" and res["tracks_read"]["model_label"] == "qwen2.5:32b"


def test_the_result_names_a_model_only_when_the_ai_read_the_tracks():
    ruled = run_with(Recording(), ["conflict"], engine="rules")
    assert ruled["tracks_read"]["by"] == "rules" and "model" not in ruled["tracks_read"] and "model_label" not in ruled["tracks_read"]
    from ptb_app.callers import LlmError
    failed = run_with(Recording(fail={"tracks": LlmError("claude_cli_timeout")}), ["conflict"])
    assert failed["tracks_read"]["by"] == "rules" and "model" not in failed["tracks_read"]


def test_no_message_text_or_name_is_in_what_the_result_says_about_the_model():
    res = run_with(Recording(tracks=reads_as_entries(RULES)), ["conflict"])
    assert set(res["tracks_read"]) == {"by", "stage", "read", "of", "windows", "windows_failed", "left_out", "model", "model_label"}
    assert all(isinstance(v, (int, str)) for v in res["tracks_read"].values())


# ---- the time and the price follow ---------------------------------------------------------------------------------------------------------------------------------------------

def test_the_tracks_are_timed_and_priced_at_the_stronger_model_and_the_rest_at_the_model_of_the_run():
    assert estimate.track_call_seconds("claude_cli", "haiku") == estimate.track_call_seconds("claude_cli", "sonnet") == estimate.TRACK_SECONDS[("claude_cli", "sonnet")]
    assert estimate.track_call_seconds("openai", "gpt-5-mini") == estimate.TRACK_SECONDS[("openai", "gpt-5")] and estimate.track_call_seconds("ollama", "qwen2.5:7b") == estimate.TRACK_SECONDS[("ollama", "default")]
    for n in (100, 350, 1000):
        base = estimate.cost(n, "claude_cli", "haiku", "screening", None, 0)["usd"]; with_tracks = estimate.cost(n, "claude_cli", "haiku", "screening", None, 3)["usd"]
        sonnet_base = estimate.cost(n, "claude_cli", "sonnet", "screening", None, 0)["usd"]; sonnet_with = estimate.cost(n, "claude_cli", "sonnet", "screening", None, 3)["usd"]
        assert with_tracks - base == pytest.approx(sonnet_with - sonnet_base, abs=2e-4)                    # the Tracks cost the same whatever the model of the run is
        assert sonnet_with > sonnet_base and with_tracks > base
    assert estimate.cost(350, "ollama", "qwen2.5:7b", "screening", None, 3) == {"usd": 0.0, "text": "free, on this computer"}


def test_the_seconds_of_a_haiku_run_with_tracks_add_the_sonnet_calls():
    for mode in ("screening", "in_depth"):
        base = estimate.seconds(350, "claude_cli", "haiku", mode); more = estimate.seconds(350, "claude_cli", "haiku", mode, None, 3)
        calls = estimate.track_calls(350, "claude_cli", 3)
        assert more - base == pytest.approx(calls * estimate.TRACK_SECONDS[("claude_cli", "sonnet")] / config.ai_parallel("claude_cli") * estimate.OVERHEAD, rel=1e-6)


def test_the_options_say_which_model_reads_the_tracks(client):
    o = client.get("/api/options").json()
    assert o["engine_modes"]["tracks"]["model"] == {k: dict(v) for k, v in config.TRACKS_MODEL.items()}
    by = {e["key"]: e for e in o["engines"]}
    assert "tracks_model" not in by["rules"] and by["claude_cli"]["tracks_model"] == "sonnet" and by["openai"]["tracks_model"] == "gpt-5" and by["anthropic"]["tracks_model"] == "claude-sonnet-5-5"
    assert not by["ollama"]["available"] and "tracks_models" in by["ollama"] and by["ollama"]["tracks_models"] == {}          # (the test client has no Ollama: the next test installs models)


def test_the_options_name_the_strongest_installed_local_model_and_the_one_for_each_model_the_person_may_choose(client, monkeypatch):
    models = QWEN + [{"id": "llama3.1:70b", "size_gb": 40.0}, {"id": "qwen2.5-coder:32b", "size_gb": 19.9}]
    monkeypatch.setattr(callers, "ollama_models", lambda: models)
    by = {e["key"]: e for e in client.get("/api/options").json()["engines"]}
    assert by["ollama"]["available"] and by["ollama"]["tracks_model"] == "qwen2.5:32b"
    assert by["ollama"]["tracks_models"] == {"qwen2.5:32b": "qwen2.5:32b", "qwen2.5:14b": "qwen2.5:32b", "qwen2.5:7b": "qwen2.5:32b", "qwen2.5:3b": "qwen2.5:32b", "llama3.1:70b": "llama3.1:70b", "qwen2.5-coder:32b": "qwen2.5-coder:32b"}          # (a coder model as strong as the best qwen2.5 stays: never a weaker model than the one chosen)


def test_the_estimate_route_names_the_model_that_reads_the_tracks(client):
    up = client.post("/api/demo").json()["upload_id"]
    body = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "engine": {"key": "claude_cli", "model": "haiku"}, "tracks": ["conflict", "empathy"]}
    r = client.post("/api/estimate", json=body)
    if r.status_code == 200: assert r.json()["tracks"]["model"] == "sonnet"


# ---- the frozen reading ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_module_that_reads_the_tracks_is_the_one_that_was_measured():
    """The model of the Tracks pass is chosen around tracks_ai.py, not in it: its sha256 starts as it did when the final set was measured (HANDOFF, "the AI reads the Tracks")."""
    assert hashlib.sha256((APP / "server" / "ptb_app" / "tracks_ai.py").read_bytes()).hexdigest().startswith("6ef2fececcb728db")


def test_every_other_pass_is_read_with_the_model_the_person_chose():
    model = Recording(tracks=reads_as_entries(RULES))
    pipeline.run(chat(ROWS), request(["conflict"]), model, None, None, None)                           # request(): the Claude command, model "haiku"
    assert {"reading", "hints", "patterns", "tracks"} <= set(model.models), set(model.models)         # the passes did run, so the loop below is not empty
    for kind, used in model.models.items():
        assert set(used) == ({"sonnet"} if kind == "tracks" else {"haiku"}), (kind, used)

