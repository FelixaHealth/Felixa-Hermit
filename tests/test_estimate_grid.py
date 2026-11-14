"""The time and the price that the PAGE shows (web/js/live.js and web/js/live_estimate.js) must be the ones the SERVER works out (server/ptb_app/estimate.py), for every combination of engine, model, depth, chat length,
ticked tracks (none; Empathy alone; Empathy and others; others without Empathy) and model chosen for the tracks. This test builds that grid with the real `estimate` functions and writes it to
web/tests/fixtures/estimate_grid.json, with the numbers the page is given (GET /api/options: engine_modes and each engine's modes). `node web/tests/live_checks.mjs` (also run by check.mjs) loads the file and holds the page's
functions to it. So: change estimate.py, run this test (it rewrites the file), run the Node check; the two cannot drift. Nothing here reads a chat."""
import json
from pathlib import Path

import pytest

from ptb_app import config, estimate

APP = Path(__file__).resolve().parent.parent
FIXTURE = APP / "web" / "tests" / "fixtures" / "estimate_grid.json"
ENGINES = ("claude_cli", "anthropic", "openai", "ollama")
LENGTHS = (1, 40, 100, 350, 1000, 2000, 3000)
# (tracks ticked, Empathy among them): no track; Empathy alone; Empathy and 2 others; all five; others without Empathy (1 and 4)
COMBOS = ((0, False), (1, True), (3, True), (5, True), (1, False), (4, False))
MODELS = {k: [m for kk, m in estimate.CALL_SECONDS if kk == k] for k in ENGINES}
DEFAULT_MODEL = {"claude_cli": "haiku", "anthropic": "claude-haiku-5-5", "openai": "gpt-5-mini", "ollama": "default"}
# the model chosen for the tracks: none (the stronger model of the engine reads), or one of the engine's own, or (Ollama) an installed tag
CHOSEN = {k: [None] + MODELS[k] for k in ("claude_cli", "anthropic", "openai")} | {"ollama": [None, "qwen2.5:32b"]}


def the_options() -> dict:
    """What the page is given: engine_modes (options_block) and the modes of each engine (mode_options, as main.py fills `engines[].modes`)."""
    return {"engine_modes": estimate.options_block(), "modes": {k: estimate.mode_options(k, DEFAULT_MODEL[k]) for k in ENGINES}}


def build() -> dict:
    cases = []
    for key in ENGINES:
        for model in MODELS[key]:
            for mode in config.MODES:
                for n in LENGTHS:
                    for ticked, emp in COMBOS:
                        for chosen in (CHOSEN[key] if ticked else [None]):
                            c = estimate.cost(n, key, model, mode, None, ticked, chosen, emp); base = estimate.cost(n, key, model, mode)
                            cases.append({"engine": key, "model": model, "mode": mode, "n": n, "ticked": ticked, "empathy": emp, "chosen": chosen,
                                          "seconds": estimate.seconds(n, key, model, mode, None, ticked, tracks_model=chosen, empathy=emp),
                                          "usd": c["usd"] if c else None,
                                          "none_seconds": estimate.seconds(n, key, model, mode, None, ticked, categories=False, tracks_model=chosen, empathy=emp),
                                          "none_usd": round(c["usd"] - base["usd"], 4) if c else None})          # no category is read: the price of the tracks alone (the server's /api/estimate does not take that case; the page does)
    return {"note": "Written by tests/test_estimate_grid.py from server/ptb_app/estimate.py. Do not edit by hand.", "options": the_options(), "cases": cases}


def test_the_grid_is_written_for_the_page_check():
    grid = build()
    FIXTURE.parent.mkdir(parents=True, exist_ok=True)
    FIXTURE.write_text(json.dumps(grid, indent=None, separators=(",", ":"), sort_keys=False) + "\n", encoding="utf-8")
    assert len(grid["cases"]) > 1000 and json.loads(FIXTURE.read_text(encoding="utf-8"))["cases"] == grid["cases"]


def test_the_grid_has_the_cases_the_page_must_get_right():
    cases = build()["cases"]
    pick = lambda **kw: [c for c in cases if all(c[k] == v for k, v in kw.items())]
    assert {(c["ticked"], c["empathy"]) for c in cases} == set(COMBOS) and {c["engine"] for c in cases} == set(ENGINES)
    assert any(c["chosen"] is None and c["ticked"] for c in cases) and any(c["chosen"] for c in cases) and {c["mode"] for c in cases} == {"screening", "in_depth"}
    # Empathy and other tracks take two passes, so more time than the same number of tracks in one pass; Empathy alone takes one pass
    for key, model in (("claude_cli", "haiku"), ("anthropic", "claude-sonnet-5-5"), ("openai", "gpt-5"), ("ollama", "default")):
        one, emp, mix, flat = (pick(engine=key, model=model, mode="screening", n=1000, ticked=t, empathy=e, chosen=None)[0] for t, e in ((0, False), (1, True), (5, True), (4, False)))
        assert emp["seconds"] > one["seconds"] and mix["seconds"] > emp["seconds"] and mix["seconds"] > flat["seconds"], key
        if key != "ollama": assert mix["usd"] > flat["usd"] > one["usd"] and emp["usd"] > one["usd"], key
    assert all(c["usd"] == 0.0 for c in pick(engine="ollama"))


def test_the_options_block_keeps_every_old_key_and_adds_the_empathy_numbers():
    b = estimate.options_block()
    assert {"default", "api_default", "aliases", "max_ai_messages", "tracks", "options", "estimate"} <= set(b) and set(b["tracks"]) == {"messages_per_call", "seconds_per_call", "chars", "output_share", "share_read", "model"}
    assert b["empathy"] == {"messages_per_call": estimate.TRACK_MESSAGES, "chars": {"base": estimate.EMPATHY_CHARS_BASE, "per_message": estimate.EMPATHY_CHARS_PER_MESSAGE}} and b["empathy"]["messages_per_call"] == b["tracks"]["messages_per_call"]
