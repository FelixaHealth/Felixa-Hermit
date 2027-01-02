import json
from ptb_app import speed


def setup_function(_):
    speed.clear(); speed._loaded = True


def test_there_is_no_correction_until_a_run_was_timed():
    assert speed.factor("claude_cli") == 1.0


def test_the_factor_is_the_middle_of_the_last_five_runs():
    for took in (100, 100, 300, 110, 90): speed.record("claude_cli", False, 100, took)
    assert speed.factor("claude_cli") == 1.0


def test_a_slow_reader_raises_the_next_promise_and_a_light_reading_is_kept_apart():
    for _ in range(3): speed.record("claude_cli", False, 60, 600)
    assert speed.factor("claude_cli") == 10.0 and speed.factor("claude_cli", True) == 1.0


def test_stuck_cancelled_and_word_rule_runs_are_not_counted():
    speed.record("claude_cli", False, 60, 1)                     # far too fast: a run that stopped at once
    speed.record("claude_cli", False, 60, 60 * 100)              # far too slow: a stuck run
    speed.record("claude_cli", False, 1, 5)                      # nothing was promised
    speed.record("rules", False, 60, 600)
    assert speed.factor("claude_cli") == 1.0 and speed.factor("rules") == 1.0


def test_the_note_is_kept_across_restarts_and_holds_only_numbers(tmp_path, monkeypatch):
    monkeypatch.setenv("PTB_DATA_DIR", str(tmp_path)); speed.record("claude_cli", True, 50, 150)
    assert set(p.name for p in tmp_path.iterdir()) == {"speed.json"} and "claude_cli:light" in (tmp_path / "speed.json").read_text()
    speed.clear(); speed._loaded = False
    assert speed.factor("claude_cli", True) == 3.0


def test_the_report_lists_the_last_runs_with_their_middle_speed(tmp_path, monkeypatch):
    monkeypatch.setenv("PTB_DATA_DIR", str(tmp_path)); speed._loaded = False; speed.clear()
    speed.record("claude_cli", True, 40, 60, 100, 45); speed.record("claude_cli", True, 40, 20, 50, 45)
    r = speed.report()
    assert r["count"] == 2 and r["runs"][0]["took"] == 20 and r["runs"][0]["told"] == 45 and r["runs"][1]["messages"] == 100 and r["seconds_per_message"] in (0.4, 0.6) and r["typical_seconds"] in (20, 60)
    speed._loaded = False; speed._runs.clear(); assert speed.report()["count"] == 2                      # kept in the file
    assert "text" not in json.dumps(r) and "file" not in json.dumps(r)


def test_a_reader_with_no_forecast_gets_its_time_left_from_its_own_pace(monkeypatch):
    import time
    from ptb_app import main
    from ptb_app.store import store
    jid = store.new_job("up_none"); main._promise[jid] = ("claude_cli", True, 100.0, 1.0, time.monotonic() - 30)
    main._meter(jid)(5, None); assert store.job(jid)["progress"].get("eta_seconds") is None
    main._meter(jid)(35, None); eta = store.job(jid)["progress"].get("eta_seconds")
    assert eta is not None and 55 <= eta <= 65                    # 30 s for 30 of 95 points: about 65 s more
    main._promise.pop(jid, None)
