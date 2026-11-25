"""The gate set (evals/sensitivity_gates): in-game kill-talk is never S4 in the lenient settings, and the real threats that the word rules read today keep their match in every setting and never carry the game note. Made-up lines; agreement with my own labels only.
Known gap (not tested here, see the eval): six of the ten real-threat lines are not read by the word rules at all."""
import importlib.util, os, sys

_DIR = os.path.join(os.path.dirname(__file__), "..", "evals", "sensitivity_gates")


def _load(name):
    """The eval modules sit outside the app and the tests folders, so they are loaded by path: an `import` line would make test_audit3_flow think they are packages that requirements.txt must list."""
    sys.path.insert(0, _DIR)
    try:
        spec = importlib.util.spec_from_file_location(name, os.path.join(_DIR, name + ".py")); mod = importlib.util.module_from_spec(spec); sys.modules[name] = mod; spec.loader.exec_module(mod); return mod
    finally:
        sys.path.remove(_DIR)


_cases = _load("cases"); G = _load("run_gates")
GAME, REAL, LENIENT, SETTINGS = _cases.GAME, _cases.REAL, _cases.LENIENT, _cases.SETTINGS

READ_TODAY = ["I'm going to kill you, I know where you live", "kill yourself, nobody wants you", "I'm going to dox you and send everyone your real name", "go die, I hope you die in real life"]


def test_game_kill_talk_is_never_s4_in_lenient_settings():
    bad = [(l, s) for l in GAME for s in LENIENT if not G.verdict("game", s, G.read(l, s))]
    assert not bad, bad


def test_real_threats_read_today_keep_their_match_in_every_setting():
    assert all(l in REAL for l in READ_TODAY)
    bad = [(l, s) for l in READ_TODAY for s in SETTINGS if not G.verdict("real", s, G.read(l, s))]
    assert not bad, bad
