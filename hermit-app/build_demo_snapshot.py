#!/usr/bin/env python3
"""Runs the Hermit engine on the sample chat and embeds what it finds in the app, so the app shows a computed result even when it is opened from disk.

Input : hermit-app/demo/sample_chat.txt (a made-up gaming guild chat, 180 messages, P A, P B, P C). The chat is INPUT: no number in the snapshot is typed by hand.
How   : the engine runs IN-PROCESS: ptb_app.main.create_app() is called and its own routes are used with an in-process client (POST /api/upload, POST /api/analyse, GET /api/jobs/{id}),
        so the snapshot comes from exactly the code a live /api/analyse job runs. The word rules only (engine "rules", tracks ["escalation"]): no AI model, no network.
Output: the block between <!-- DEMO:start --> and <!-- DEMO:end --> in hermit-app/index.html: two <script type="application/json"> elements, id="demo-result" (the job's result plus a "meta" note)
        and id="demo-chat" (the messages: n, who, text, at). Nothing else in the page is changed.
Run from anywhere:  python3 hermit-app/build_demo_snapshot.py [--sensitivity very_sensitive] [--context online_community]
Run it again whenever the engine's patterns or the sample chat change. Needs: fastapi, httpx, pydantic (the engine's requirements)."""
import argparse, datetime, json, os, pathlib, re, sys, tempfile, time

here = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "engine" / "server"))
os.environ.setdefault("PTB_DATA_DIR", tempfile.mkdtemp(prefix="hermit-snapshot-"))          # the engine keeps nothing that matters here
os.environ.pop("ANTHROPIC_API_KEY", None)                                                    # word rules only

ap = argparse.ArgumentParser()
ap.add_argument("--chat", default=str(here / "demo" / "sample_chat.txt"))
ap.add_argument("--sensitivity", default="very_sensitive", choices=["careful", "balanced", "sensitive", "very_sensitive"], help="very_sensitive shows every pattern the rules found, weak ones labelled Possible")
ap.add_argument("--context", default="online_community")
ap.add_argument("--page", default=str(here / "index.html"))
a = ap.parse_args()

from fastapi.testclient import TestClient            # noqa: E402
from ptb_app import config, callers                  # noqa: E402
from ptb_app.main import create_app                  # noqa: E402

callers.ollama_models = lambda: None                 # no local model is looked for
config.claude_cli_path = lambda: None                # no cloud engine is looked for

chat = pathlib.Path(a.chat)
with TestClient(create_app()) as c:
    r = c.post("/api/upload", files={"file": (chat.name, chat.read_bytes(), "text/plain")})
    if r.status_code != 200: sys.exit(f"upload refused: {r.status_code} {r.text}")
    up = r.json()
    body = {"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": a.sensitivity, "engine": {"key": "rules"},
            "context": {"key": a.context, "areas": []}, "tracks": ["escalation"]}
    r = c.post("/api/analyse", json=body)
    if r.status_code != 200: sys.exit(f"analyse refused: {r.status_code} {r.text}")
    jid = r.json()["job_id"]; job = {}
    for _ in range(600):
        job = c.get(f"/api/jobs/{jid}").json()
        if job["state"] in ("done", "error"): break
        time.sleep(0.2)
    if job.get("state") != "done": sys.exit(f"the engine did not finish: {job}")
    msgs = c.get(f"/api/uploads/{up['upload_id']}/messages").json()["messages"]
    result = job["result"]
    from ptb_app import patterns as P, categories as CAT
    result["meta"] = {"source": "snapshot", "file": chat.name, "messages": len(msgs), "engine": "rules", "sensitivity": a.sensitivity, "context": a.context, "tracks": ["escalation"],
                      "pattern_library": len(P.KEYS),
                      "categories": [{"id": c["id"], "name": c["name"], "question": c["question"], "short_name": c["short_name"]} for c in CAT.options()],          # the engine's 12 questions (categories.py): the Flags page and the question picker read them from here
                      "built_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "built_by": "hermit-app/build_demo_snapshot.py"}

def js(o):          # JSON that cannot end its <script> element or open a comment: every < is escaped
    return json.dumps(o, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")

block = ('<!-- DEMO:start -->\n<script type="application/json" id="demo-result">' + js(result) + '</script>\n'
         '<script type="application/json" id="demo-chat">' + js(msgs) + '</script>\n<!-- DEMO:end -->')
page = pathlib.Path(a.page); html = page.read_text(encoding="utf-8")
if "<!-- DEMO:start -->" in html:
    new = re.sub(r"<!-- DEMO:start -->.*?<!-- DEMO:end -->", lambda m: block, html, count=1, flags=re.S)
else:               # first run: the block goes just before the page's main script
    anchor = "<script>\nconst $=(s,r=document)=>r.querySelector(s)"
    if html.count(anchor) != 1: sys.exit("could not find where the main script starts")
    new = html.replace(anchor, block + "\n" + anchor, 1)
page.write_text(new, encoding="utf-8")
pats = result.get("patterns", [])
print(f"{chat.name}: {len(msgs)} messages, {len(pats)} patterns at {a.sensitivity} (found {result['summary']['patterns']['found']}): " + ", ".join(f"{p['key']}[{p.get('tier', 'pre_toxic')}]" for p in pats))
