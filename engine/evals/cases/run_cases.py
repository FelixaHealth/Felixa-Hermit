"""Run the made-up chats in this folder through the app engine (TestClient), tension layer ON or OFF.
Usage: HERMIT_ENGINE_SERVER=<engine/server> python run_cases.py <outdir> on|off <tag> C*.json
Made-up text only. Needs the Claude login (claude_cli)."""
import sys, os, json, tempfile, time, csv, io, pathlib
ENG = os.environ.get("HERMIT_ENGINE_SERVER", "engine/server")   # point at the engine worktree, e.g. a checkout of engine-tension
sys.path.insert(0, ENG)
os.environ["PTB_DATA_DIR"] = tempfile.mkdtemp(prefix="hermit-private-")
os.environ.pop("ANTHROPIC_API_KEY", None)
from fastapi.testclient import TestClient
from ptb_app import callers
from ptb_app.main import create_app
callers.ollama_models = lambda: None
def to_csv(case):
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["message_id","timestamp","sender_id","sender","team","role","channel","thread_id","reply_to_id","message"])
    ids = {}
    for i, m in enumerate(case["messages"], 1):
        t = m.get("time") or f"2026-11-02T10:{i:02d}:00"
        if len(t) == 5: t = f"2026-11-02T{t}:00"
        w.writerow([f"M{i:03d}", t, m["who"], m["who"], "", "", "#chat", "T01", "", m["text"]])
    return buf.getvalue().encode()
def run(case, tension, c):
    data = to_csv(case)
    r = c.post("/api/upload", files={"file": (case["id"]+".csv", data, "text/csv")})
    up = r.json()
    body = {"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced",
            "engine": {"key": "claude_cli", "consent_cloud": True, "reader": "hermit", "tension_layer": tension},
            "context": {"key": case.get("context","online_community"), "areas": []}, "tracks": ["escalation"]}
    r = c.post("/api/analyse", json=body)
    if r.status_code != 200: return {"error": r.text[:300]}
    jid = r.json()["job_id"]
    for _ in range(1800):
        job = c.get(f"/api/jobs/{jid}").json()
        if job["state"] in ("done","error"): break
        time.sleep(1)
    return {"state": job["state"], "result": job.get("result"), "error": job.get("error")}
if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    tension = sys.argv[2] == "on"; tag = sys.argv[3]
    files = sys.argv[4:]
    with TestClient(create_app()) as c:
        for f in files:
            case = json.load(open(f))
            res = run(case, tension, c)
            json.dump(res, open(out / f"{case['id']}_{tag}.json", "w"))
            print(case["id"], tag, res.get("state"), flush=True)
