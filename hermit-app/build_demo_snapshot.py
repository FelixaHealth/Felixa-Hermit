#!/usr/bin/env python3
"""Runs the Hermit engine on the three sample chats and embeds what it finds in the app, so the app shows computed results even when it is opened from disk.

Input : hermit-app/demo/sample_*.txt: made-up chats of 10 to 59 messages from at most 10 invented people. The chats are INPUT: no number in a snapshot is typed by hand.
How   : names are replaced by Person A, B, C in order of first appearance and each invented name gets a Parent ID, as when a person adds a chat. The engine then runs
        IN-PROCESS: ptb_app.main.create_app() is called and its own routes are used with an in-process client (POST /api/upload, POST /api/analyse, GET /api/jobs/{id}),
        so a snapshot comes from exactly the code a live /api/analyse job runs. The AI reader (the logged-in `claude` command) reads every message and the engine applies the model to what it read. The chats are made up; they are sent to Anthropic.
Output: the block between <!-- DEMO:start --> and <!-- DEMO:end --> in hermit-app/index.html: for each sample two <script type="application/json"> elements,
        demo-result (the job's result, the writers' Parent IDs and a "meta" note) and demo-chat (the messages: n, who, text, at); the second and third end in -2 and -3.
Run from anywhere:  python3 hermit-app/build_demo_snapshot.py [--sensitivity very_sensitive] [--context online_community]
Run it again whenever the engine's patterns or a sample chat change, then build_phantom_demo.py. Needs: fastapi, httpx, pydantic (the engine's requirements)."""
import argparse, datetime, hashlib, json, os, pathlib, re, sys, tempfile, time

here = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "engine" / "server"))
os.environ.setdefault("PTB_DATA_DIR", tempfile.mkdtemp(prefix="hermit-snapshot-"))          # the engine keeps nothing that matters here

ap = argparse.ArgumentParser()
ap.add_argument("--sensitivity", default="very_sensitive", choices=["careful", "balanced", "sensitive", "very_sensitive"], help="very_sensitive shows every pattern the rules found, weak ones labelled Possible")
ap.add_argument("--model", default="haiku")
ap.add_argument("--context", default="online_community")
ap.add_argument("--page", default=str(here / "index.html"))
a = ap.parse_args()

from fastapi.testclient import TestClient            # noqa: E402
from ptb_app import config, callers                  # noqa: E402
from ptb_app.main import create_app                  # noqa: E402

callers.ollama_models = lambda: None                 # no local model is looked for

from ptb_app import offence_record as OR          # noqa: E402

CHATS = [here / "demo" / n for n in ("sample_raid_night.txt", "sample_officers.txt", "sample_open_channel.txt")]
ID_KEY = hashlib.sha256(b"felixa sample chats").digest()          # not a secret: it only makes the invented people's IDs the same at every build
LINE = re.compile(r"^(\S+ \S+) \| ([^:]+): (.*)$")


def snapshot(c, chat):
    names, ids, lines = {}, {}, []
    for line in chat.read_text(encoding="utf-8").splitlines():
        at, name, text = LINE.match(line).groups()
        if name not in names:
            names[name] = "Person " + chr(ord("A") + len(names))
            ids[names[name]] = OR.parent_id(OR._norm(name), ID_KEY)
        lines.append(f"{at} | {names[name]}: {text}")
    r = c.post("/api/upload", files={"file": (chat.name, ("\n".join(lines) + "\n").encode("utf-8"), "text/plain")})
    if r.status_code != 200: sys.exit(f"upload refused: {r.status_code} {r.text}")
    up = r.json()
    body = {"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": a.sensitivity, "engine": {"key": "claude_cli", "reader": "hermit", "model": a.model, "consent_cloud": True},
            "context": {"key": a.context, "areas": []}, "tracks": ["escalation", "empathy"]}
    r = c.post("/api/analyse", json=body)
    if r.status_code != 200: sys.exit(f"analyse refused: {r.status_code} {r.text}")
    jid = r.json()["job_id"]; job = {}
    for _ in range(6000):
        job = c.get(f"/api/jobs/{jid}").json()
        if job["state"] in ("done", "error"): break
        time.sleep(0.2)
    if job.get("state") != "done": sys.exit(f"the engine did not finish: {job}")
    msgs = c.get(f"/api/uploads/{up['upload_id']}/messages").json()["messages"]
    result = job["result"]
    result["writers"] = {"read": [[1, len(msgs)]], "ids": ids}
    from ptb_app import patterns as P, categories as CAT
    result["meta"] = {"source": "snapshot", "file": f"sample {CHATS.index(chat) + 1}", "messages": len(msgs), "engine": "claude_cli", "sensitivity": a.sensitivity, "context": a.context, "tracks": ["escalation", "empathy"],
                      "pattern_library": len(P.KEYS),
                      "categories": [{"id": c["id"], "name": c["name"], "question": c["question"], "short_name": c["short_name"]} for c in CAT.options()],          # the engine's 12 questions (categories.py): the Flags page and the question picker read them from here
                      "built_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "built_by": "hermit-app/build_demo_snapshot.py"}
    return result, msgs


with TestClient(create_app()) as c:
    built = [snapshot(c, chat) for chat in CHATS]

def js(o):          # JSON that cannot end its <script> element or open a comment: every < is escaped
    return json.dumps(o, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")

parts = []
for k, (result, msgs) in enumerate(built, 1):
    end = "" if k == 1 else f"-{k}"
    parts.append(f'<script type="application/json" id="demo-result{end}">' + js(result) + '</script>')
    parts.append(f'<script type="application/json" id="demo-chat{end}">' + js(msgs) + '</script>')
block = "<!-- DEMO:start -->\n" + "\n".join(parts) + "\n<!-- DEMO:end -->"
page = pathlib.Path(a.page); html = page.read_text(encoding="utf-8")
if "<!-- DEMO:start -->" in html:
    new = re.sub(r"<!-- DEMO:start -->.*?<!-- DEMO:end -->", lambda m: block, html, count=1, flags=re.S)
else:               # first run: the block goes just before the page's main script
    anchor = "<script>\nconst $=(s,r=document)=>r.querySelector(s)"
    if html.count(anchor) != 1: sys.exit("could not find where the main script starts")
    new = html.replace(anchor, block + "\n" + anchor, 1)
page.write_text(new, encoding="utf-8")
for chat, (result, msgs) in zip(CHATS, built):
    pats = result.get("patterns", [])
    tem = ((result.get("safety") or {}).get("tem") or {}).get("matches") or []
    print(f"{chat.name}: {len(msgs)} messages, {len(result['writers']['ids'])} people, {len(pats)} patterns, {len(tem)} toxic matches: " + ", ".join(f"{p['key']}" for p in pats))
