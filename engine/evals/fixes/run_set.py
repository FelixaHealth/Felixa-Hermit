"""Run a folder of made-up chats (engine/evals/cases/C*.json or engine/evals/untouched/U*.json) through the app engine (TestClient), tension layer ON or OFF, with the fix options OFF (the old behaviour) or ON.
Usage: python run_set.py <casedir> <outdir> on|off <tag> [--opts banter_guard,spam_not_attack,who_presses,action_fixes] [--tension-prompt v1|v2] [--shard i/n] [--only C01,C02]
Made-up text only. Needs the Claude login (claude_cli). Same request as engine/evals/cases/run_cases.py (the frozen case-study runner), with the options added. Nothing real is read."""
import sys, os, json, tempfile, time, csv, io, pathlib, argparse
ENG = os.environ.get("HERMIT_ENGINE_SERVER", str(pathlib.Path(__file__).resolve().parents[2] / "server"))
sys.path.insert(0, ENG)
os.environ["PTB_DATA_DIR"] = tempfile.mkdtemp(prefix="hermit-private-")
os.environ.pop("ANTHROPIC_API_KEY", None)
from fastapi.testclient import TestClient                                    # noqa: E402
from ptb_app import callers                                                  # noqa: E402
from ptb_app.main import create_app                                          # noqa: E402
callers.ollama_models = lambda: None
OPTS = ("banter_guard", "spam_not_attack", "who_presses", "action_fixes")


def to_csv(case):
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["message_id", "timestamp", "sender_id", "sender", "team", "role", "channel", "thread_id", "reply_to_id", "message"])
    for i, m in enumerate(case["messages"], 1):
        t = m.get("time") or f"2026-11-02T10:{i:02d}:00"
        if len(t) == 5: t = f"2026-11-02T{t}:00"
        w.writerow([f"M{i:03d}", t, m["who"], m["who"], "", "", "#chat", "T01", "", m["text"]])
    return buf.getvalue().encode()


def run(case, engine, c):
    up = c.post("/api/upload", files={"file": (case["id"] + ".csv", to_csv(case), "text/csv")}).json()
    body = {"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced", "engine": engine,
            "context": {"key": case.get("context", "online_community"), "areas": []}, "tracks": ["escalation"]}
    r = c.post("/api/analyse", json=body)
    if r.status_code != 200: return {"error": r.text[:300]}
    jid = r.json()["job_id"]
    for _ in range(1800):
        job = c.get(f"/api/jobs/{jid}").json()
        if job["state"] in ("done", "error"): break
        time.sleep(1)
    return {"state": job["state"], "result": job.get("result"), "error": job.get("error")}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("casedir"); ap.add_argument("outdir"); ap.add_argument("layer", choices=("on", "off")); ap.add_argument("tag")
    ap.add_argument("--opts", default=""); ap.add_argument("--tension-prompt", choices=("v1", "v2"), default=None); ap.add_argument("--shard", default="1/1"); ap.add_argument("--only", default="")
    a = ap.parse_args(); on = [x for x in a.opts.split(",") if x]; assert all(x in OPTS for x in on)
    engine = {"key": "claude_cli", "consent_cloud": True, "reader": "hermit", "tension_layer": a.layer == "on", **{x: True for x in on}, **({"tension_prompt": a.tension_prompt} if a.tension_prompt else {})}
    files = sorted(pathlib.Path(a.casedir).glob("[CU][0-9]*.json")); i, n = [int(x) for x in a.shard.split("/")]; files = [f for k, f in enumerate(files) if k % n == i - 1]
    if a.only: files = [f for f in files if any(f.name.startswith(x) for x in a.only.split(","))]
    out = pathlib.Path(a.outdir); out.mkdir(parents=True, exist_ok=True)
    with TestClient(create_app()) as c:
        for f in files:
            case = json.load(open(f)); res = run(case, engine, c); res["engine"] = engine
            json.dump(res, open(out / f"{case['id']}_{a.tag}.json", "w")); print(case["id"], a.tag, res.get("state"), flush=True)
