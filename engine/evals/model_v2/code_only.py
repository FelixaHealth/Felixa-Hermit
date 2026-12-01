"""The code rules of the model_v2 option on the 24 frozen chats, with NO model: the word rules of the app, the tension layer's action indicators (no AI tags) and the new code rules (felixa_fem/model_v2.py, the held threat, the delay rule, pursuit, the quiet track).
Everything the model reads (the escalation prompt wording, the tense tags TS-01 to TS-06 and the AI's candidates) is NOT here: a chat that needs an AI reading will miss in this run, and that is part of what it shows.
Usage: python code_only.py <outdir> on|off     (writes <outdir>/<id>_<tag>.json with {"state": "done", "result": {"fem": ...}} like run_set.py, so score_set.py reads it)"""
import sys, os, json, pathlib, tempfile
ENG = os.environ.get("HERMIT_ENGINE_SERVER", str(pathlib.Path(__file__).resolve().parents[2] / "server"))
sys.path.insert(0, ENG)
os.environ["PTB_DATA_DIR"] = tempfile.mkdtemp(prefix="hermit-private-")
from ptb_app import config, fem_adapter, pipeline                                  # noqa: E402
import calendar, time as _t                                                          # noqa: E402


def epoch(iso):
    return float(calendar.timegm(_t.strptime(iso, "%Y-%m-%dT%H:%M:%S")))


def read(case, on):
    msgs = [{"n": i, "who": m["who"], "text": m["text"], "t": epoch(m["time"])} for i, m in enumerate(case["messages"], 1)]
    prepared = pipeline.prepare(msgs)
    parts = config.MODEL_V2_PARTS if on else ()
    info = {"model": "none", "windows": 1, "failed_windows": 0, "reasons": [], "messages_total": len(prepared), "messages_read": len(prepared), "candidates": [], "reader": "none", **({"model_v2": True, "model_v2_parts": list(parts)} if on else {})}
    fem = fem_adapter.run_safe(prepared, [], None, "standard", info, True)
    fem_adapter.apply_tension(fem, prepared, [], [m["i"] for m in prepared], indicators=None, fixes=True, model_v2_parts=parts)
    if on: fem_adapter.apply_model_v2(fem, prepared, parts)
    return {"state": "done", "result": {"fem": fem}}


if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); tag = sys.argv[2]
    for case in json.load(open(pathlib.Path(__file__).with_name("frozen_set.json")))["chats"]:
        json.dump(read(case, tag == "on"), open(out / f"{case['id']}_{tag}.json", "w"), default=str); print(case["id"], tag)
