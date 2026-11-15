"""The Core-vs-FEM comparison script (evals/fem_compare): it runs, covers every chat, labels itself a development look, and is deterministic. It does not assert who is right: there are no human labels."""
import importlib.util, json
from pathlib import Path

DIR = Path(__file__).resolve().parents[1] / "evals" / "fem_compare"
spec = importlib.util.spec_from_file_location("fem_compare", DIR / "compare.py"); C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)


def test_runs_on_every_chat_and_is_labelled_a_development_look():
    rows = C.compare(); assert [r["id"] for r in rows] == [c["id"] for c in C.DEV_CHATS] and len(rows) >= 14
    t = C.table(rows); assert "NOT A SCORE" in t and all(r["id"] in t for r in rows)
    assert json.dumps(rows, sort_keys=True) == json.dumps(C.compare(), sort_keys=True)


def test_the_designed_differences_show_up():
    r = {x["id"]: x for x in C.compare()}
    assert r["calm"]["core"]["stage"] == "S0" and r["calm"]["fem"]["stage"] == "S0" and r["banter"]["fem"]["stage"] == "S0"
    assert r["no_timing"]["fem"]["status"] == "read" and r["no_timing"]["core"]["stage"] != "S0"          # no times: both read; FEM from words and message order only, and says so
    assert r["quiet_harm"]["fem"]["quiet"] == 2 and r["quiet_harm"]["fem"]["stage"] == "S0"                  # only FEM sees the quiet pattern, and the loud track stays S0
    assert r["busy_late"]["fem"]["quiet"] == 0 and r["refusal_only"]["fem"]["stage"] == "S0" and r["quote_negation"]["fem"]["stage"] == "S0"
    assert r["slow_burn"]["fem"]["W"] is not None and r["slow_burn"]["core"]["stage"] == "S0"                 # an early warning where the Core says nothing
    assert r["first_message_insult"]["fem"]["stage"] == "S0"                                                  # no target: FEM does not count it
