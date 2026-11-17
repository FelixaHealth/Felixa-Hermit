"""The gate set (evals/sensitivity_gates): in-game kill-talk is never S4 in the lenient settings, and the real threats that the word rules read today keep their match in every setting and never carry the game note. Made-up lines; agreement with my own labels only.
Known gap (not tested here, see the eval): six of the ten real-threat lines are not read by the word rules at all."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "evals", "sensitivity_gates"))
import run_gates as G
from cases import GAME, REAL, LENIENT, SETTINGS

READ_TODAY = ["I'm going to kill you, I know where you live", "kill yourself, nobody wants you", "I'm going to dox you and send everyone your real name", "go die, I hope you die in real life"]


def test_game_kill_talk_is_never_s4_in_lenient_settings():
    bad = [(l, s) for l in GAME for s in LENIENT if not G.verdict("game", s, G.read(l, s))]
    assert not bad, bad


def test_real_threats_read_today_keep_their_match_in_every_setting():
    assert all(l in REAL for l in READ_TODAY)
    bad = [(l, s) for l in READ_TODAY for s in SETTINGS if not G.verdict("real", s, G.read(l, s))]
    assert not bad, bad
