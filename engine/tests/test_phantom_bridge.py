"""The Phantom bridge: Phantom's own code runs in a worker process, Hermit's reader answers every model call, nothing is left behind.
The model here is Phantom's own keyword stand-in (engine/phantom/tests/fake_ollama.py), so the numbers mean nothing: these tests check the plumbing."""
import asyncio
import importlib.util
import sys
from pathlib import Path

import pytest

ENGINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ENGINE))
from phantom_bridge import BridgeError, ReaderUnavailable, run_phantom, sync_call  # noqa: E402

FAKE = ENGINE / "phantom" / "tests" / "fake_ollama.py"

CHAT = [
    "Thanks so much for sending the slides, that really helps.", "You're welcome, happy to help anytime.", "Could you please check the numbers again before lunch?",
    "Sure, I will look at them now.", "That was a stupid mistake and you are useless.", "Please keep it respectful, we are all trying here.",
    "oh brilliant, another meeting, per my last email", "I appreciate everyone's effort this week.", "Great work on the launch, well done.",
    "Why is nobody answering me, this is ridiculous!", "I understand it feels frustrating, let me help.", "Thank you, that means a lot.",
]


def units():
    return [{"text": t, "source": "chat", "timestamp": f"2026-03-0{1 + i // 4}T10:{i:02d}:00Z", "role": None, "external_id": f"M{i + 1:03d}"} for i, t in enumerate(CHAT)]


@pytest.fixture()
def fake_model():
    """Phantom's fake model as a plain function (instructions, text, **kw) -> (text, model), loaded without leaving Phantom's flat module names behind."""
    before_modules, before_path, before_bytecode = set(sys.modules), list(sys.path), sys.dont_write_bytecode
    sys.dont_write_bytecode = True                                                                  # the sealed copy gets no __pycache__ folders
    spec = importlib.util.spec_from_file_location("phantom_fake_ollama", FAKE)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["phantom_fake_ollama"] = mod
    spec.loader.exec_module(mod)
    fake = mod.FakeOllama()

    def call(instructions, text, model=None, schema=None):
        state, answer = fake._answer(instructions, text, model or "fake")
        if state != "ok":
            raise ReaderUnavailable("The fake reader failed on purpose.")
        return answer, "fake"
    call.fake = fake
    yield call
    for name in set(sys.modules) - before_modules:
        sys.modules.pop(name, None)
    sys.path[:] = before_path
    sys.dont_write_bytecode = before_bytecode


def test_a_whole_phantom_check_runs_through_hermits_reader_and_leaves_nothing_behind(fake_model, tmp_path):
    seen = []
    result = run_phantom(units(), fake_model, progress=seen.append, workdir_parent=tmp_path)
    assert result["status"] in ("complete",) and result["measures"] and result["metrics"] and result["vibe"]
    assert {"health", "cards", "alerts", "badges"} <= set(result["measures"])
    kinds = fake_model.fake.kinds()
    assert "rating" in kinds and "tracks" in kinds and "guidance" in kinds and "vibe" in kinds       # every model call came through the reader given to the bridge
    assert seen, "progress messages reach Hermit"
    assert list(tmp_path.iterdir()) == []                                                         # the temporary data folder (with Phantom's database) is gone


def test_the_word_rules_ask_no_model(tmp_path):
    result = run_phantom(units(), None, rules=True, workdir_parent=tmp_path)
    assert result["status"] in ("complete", "failed") and list(tmp_path.iterdir()) == []


def test_a_cancel_stops_the_run_and_leaves_nothing_behind(fake_model, tmp_path):
    asked = []

    def cancelled():
        asked.append(1)
        return len(asked) > 1
    result = run_phantom(units(), fake_model, cancelled=cancelled, workdir_parent=tmp_path)
    assert result["status"] == "cancelled" and list(tmp_path.iterdir()) == []


def test_an_unavailable_reader_gives_a_failed_check_with_its_plain_message(tmp_path):
    def down(instructions, text, **kw):
        raise ReaderUnavailable("Ollama is not running.")
    result = run_phantom(units(), down, workdir_parent=tmp_path)
    assert result["status"] == "failed" and result["measures"] is None and "Ollama is not running." in result["message"] and list(tmp_path.iterdir()) == []


def test_a_missing_reader_is_refused_before_anything_starts():
    with pytest.raises(BridgeError):
        run_phantom(units(), None)


def test_the_worker_gets_no_keys(monkeypatch, fake_model, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-should-not-reach-the-worker")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-should-not-reach-the-worker")
    result = run_phantom(units()[:4], fake_model, workdir_parent=tmp_path)
    assert result["status"] in ("complete", "failed")
    from phantom_bridge import host
    src = Path(host.__file__).read_text(encoding="utf-8")
    assert "**os.environ" not in src and "dict(os.environ)" not in src                              # the environment is built from a short list, never copied whole


def test_sync_call_turns_an_async_hermit_caller_into_phantoms_call():
    async def caller(system, user, model, schema):
        return f"{system}|{user}|{model}|{schema is not None}", {"model": "m-real"}
    call = sync_call(caller, "m-default")
    assert call("S", "U", schema={"type": "object"}) == ("S|U|m-default|True", "m-real")
    assert sync_call(caller, "m-default", asyncio.run)("S", "U", model="x")[0] == "S|U|x|False"


def test_the_sealed_copy_is_untouched_after_a_run(fake_model, tmp_path):
    run_phantom(units()[:4], fake_model, workdir_parent=tmp_path)
    import test_phantom_sealed as sealed
    assert not [r for r, h in sealed._manifest().items() if sealed._present().get(r) != h]
