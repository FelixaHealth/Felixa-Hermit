"""Runs the 24 frozen chats (frozen_set.json) through the app engine (TestClient) with the Hermit reader and the project's usual local caller (the `claude` command, Haiku), with the fix options as chosen and `model_v2` ON or OFF.
Usage: python run_set.py <outdir> on|off <tag> [--shard i/n] [--only V01,V02] [--parts prompt,threat,pursuit,delay,quiet]
Always on: tension_layer, banter_guard, spam_not_attack, who_presses, action_fixes (the fix branch's options) so that ON and OFF differ by model_v2 only. Made-up text only. Writes <outdir>/<id>_<tag>.json (score with score_set.py)."""
import sys, os, json, tempfile, time, csv, io, pathlib, argparse
ENG = os.environ.get("HERMIT_ENGINE_SERVER", str(pathlib.Path(__file__).resolve().parents[2] / "server"))
sys.path.insert(0, ENG)
os.environ["PTB_DATA_DIR"] = tempfile.mkdtemp(prefix="hermit-private-")
os.environ.pop("ANTHROPIC_API_KEY", None)
from fastapi.testclient import TestClient                                    # noqa: E402
from ptb_app import callers                                                  # noqa: E402
from ptb_app.main import create_app                                          # noqa: E402
callers.ollama_models = lambda: None
FIX = {"tension_layer": True, "banter_guard": True, "spam_not_attack": True, "who_presses": True, "action_fixes": True}


def to_csv(case):
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["message_id", "timestamp", "sender_id", "sender", "team", "role", "channel", "thread_id", "reply_to_id", "message"])
    for i, m in enumerate(case["messages"], 1): w.writerow([f"M{i:03d}", m["time"], m["who"], m["who"], "", "", "#chat", "T01", "", m["text"]])
    return buf.getvalue().encode()


def run(case, engine, c):
    up = c.post("/api/upload", files={"file": (case["id"] + ".csv", to_csv(case), "text/csv")}).json()
    body = {"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced", "engine": engine, "context": {"key": case.get("context", "online_community") if case.get("context") in ("general", "workplace", "customer_service", "online_community", "private", "public_institutions") else "private", "areas": []}, "tracks": ["escalation"]}
    r = c.post("/api/analyse", json=body)
    if r.status_code != 200: return {"error": r.text[:300]}
    jid = r.json()["job_id"]
    for _ in range(1800):
        job = c.get(f"/api/jobs/{jid}").json()
        if job["state"] in ("done", "error"): break
        time.sleep(1)
    return {"state": job["state"], "result": job.get("result"), "error": job.get("error")}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("outdir"); ap.add_argument("layer", choices=("on", "off")); ap.add_argument("tag"); ap.add_argument("--shard", default="1/1"); ap.add_argument("--only", default=""); ap.add_argument("--parts", default="")
    a = ap.parse_args(); engine = {"key": "claude_cli", "model": "haiku", "consent_cloud": True, "reader": "hermit", **FIX, **({"model_v2": True, **({"model_v2_parts": a.parts.split(",")} if a.parts else {})} if a.layer == "on" else {})}
    chats = json.load(open(pathlib.Path(__file__).with_name("frozen_set.json")))["chats"]; i, n = [int(x) for x in a.shard.split("/")]; chats = [f for k, f in enumerate(chats) if k % n == i - 1]
    if a.only: chats = [f for f in chats if any(f["id"].startswith(x) for x in a.only.split(","))]
    out = pathlib.Path(a.outdir); out.mkdir(parents=True, exist_ok=True)
    with TestClient(create_app()) as c:
        for case in chats:
            res = run(case, engine, c); res["engine"] = engine
            json.dump(res, open(out / f"{case['id']}_{a.tag}.json", "w"), default=str); print(case["id"], a.tag, res.get("state"), (res.get("error") or "")[:100] if res.get("state") != "done" else "", flush=True)
