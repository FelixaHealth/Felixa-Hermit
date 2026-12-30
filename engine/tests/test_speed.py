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
