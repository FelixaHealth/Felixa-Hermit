"""Builds the built-in demo result of PTB (web/demo/showcase_result.json): one made-up chat that shows every page.
The chat is the 100-message cybersecurity-firm table, followed by an evening incident (pressure, exposure and harm threats) and a closed channel (isolation, hateful claims), all made up and
mapped onto the same people. It is read by the real pipeline (word rules for the structure, the local Ollama for High Risk), and the result is saved as JSON for the page to show until a real analysis runs.
Run: venv/bin/python evals/build_demo_snapshot.py [--no-ai]   (needs the PTB Python environment; Ollama with qwen2.5:14b for the AI part)"""
import csv, io, json, re, sys, time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "server"))
from starlette.testclient import TestClient          # noqa: E402
from ptb_app.main import create_app                  # noqa: E402

SRC = ROOT / "server" / "ptb_app"
OUT = ROOT / "web" / "demo" / "showcase_result.json"
GAMING = {"Kaz": "Diego", "Juno": "Ravi", "Mira": "Hana", "Drex": "Omar", "Sable": "Sam", "Bolt": "Kofi"}
HATE = {"Arden": "Jonas", "Bex": "Elena", "Cato": "Ben", "Dara": "Sofia", "Eli": "Lena", "Fynn": "Nora"}
WORDS = [("500 gold", "500 euros"), ("gold", "euros"), ("guild", "team"), ("ranked", "the release"), ("climb", "ship")]


def tail(path, names, shift_days, channel, thread0):
    rows = []
    for line in path.read_text().splitlines():
        m = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) \| ([^:]+): (.*)", line)
        if not m: continue
        t = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S") + timedelta(days=shift_days)
        text = m.group(3)
        for a, b in WORDS: text = text.replace(a, b)
        rows.append((t, names[m.group(2)], text, channel))
    return rows


def build() -> bytes:
    base = list(csv.DictReader((SRC / "demo_sentinel_chat.csv").open()))
    who = {r["sender"]: (r["sender_id"], r["team"], r["role"]) for r in base}
    rows = tail(SRC / "demo_gaming_chat.txt", GAMING, 4, "#after-hours", 20) + tail(SRC / "demo_hate_chat.txt", HATE, 6, "#closed-circle", 30)
    out = io.StringIO(); w = csv.writer(out); w.writerow(["message_id", "timestamp", "sender_id", "sender", "team", "role", "channel", "thread_id", "reply_to_id", "message"])
    for r in base: w.writerow([r[k] for k in ("message_id", "timestamp", "sender_id", "sender", "team", "role", "channel", "thread_id", "reply_to_id", "message")])
    for i, (t, name, text, ch) in enumerate(rows):
        sid, team, role = who[name]; w.writerow([f"M{101 + i:03d}", t.strftime("%Y-%m-%dT%H:%M:%S"), sid, name, team, role, ch, "T20" if ch == "#after-hours" else "T30", "", text])
    return out.getvalue().encode()


def main() -> int:
    ai = "--no-ai" not in sys.argv
    client = TestClient(create_app(), client=("127.0.0.1", 50000))
    csv_bytes = build(); (SRC / "demo_showcase_chat.csv").write_bytes(csv_bytes)
    up = client.post("/api/upload", files={"file": ("showcase.csv", csv_bytes, "text/csv")}); assert up.status_code == 200, up.text
    uid = up.json()["upload_id"]; print("messages:", up.json().get("messages"))
    engine = {"key": "ollama", "model": "qwen2.5:14b", "mode": "screening"} if ai else {"key": "rules"}
    body = {"upload_id": uid, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": engine, "context": {"key": "workplace", "areas": []}, "tracks": ["conflict", "escalation", "empathy", "moral", "passive"]}
    r = client.post("/api/analyse", json=body); assert r.status_code == 200, r.text
    job = r.json()["job_id"]; t0 = time.time()
    while True:
        j = client.get(f"/api/jobs/{job}").json()
        if j["state"] != "running": break
        time.sleep(2)
    print("run:", j["state"], round(time.time() - t0), "s"); assert j["state"] == "done", j.get("error")
    R = j["result"]
    got = client.post(f"/api/jobs/{job}/tracks", json={"tracks": ["escalation", "empathy"]}).json()
    for k, v in got.items():
        if k == "tracks":
            have = {t["key"] for t in R.get("tracks", [])}; R["tracks"] = sorted(R.get("tracks", []) + [t for t in v if t["key"] not in have], key=lambda t: ["conflict", "escalation", "empathy", "moral", "passive"].index(t["key"]))
        elif v is not None and R.get(k) is None: R[k] = v
    if ai:
        s = client.post(f"/api/jobs/{job}/safety/read", json={"model": "qwen2.5:14b", "passes": ["coercion", "hate"]}); print("safety read:", s.status_code)
        while True:
            st = client.get(f"/api/jobs/{job}/safety/read").json()
            if st["state"] != "running": break
            time.sleep(3)
        print("safety:", st["state"], st.get("error"))
        res = st.get("result")
        if res:
            SF = R["safety"]
            SF["matches"] = [m for m in SF["matches"] if m.get("source") != "ai"] + (res.get("matches") or [])
            SF["held"] = [x for x in SF["held"] if x.get("detector") != "AI"] + (res.get("held") or [])
            SF["messages"] = {**SF.get("messages", {}), **(res.get("messages") or {})}
            SF["ai"] = {"model": res.get("model"), "seconds": res.get("seconds"), "windows": res.get("windows"), "failed": res.get("failed")}
            risk = [m for m in SF["matches"] if m.get("valence") == "risk"]
            SF["summary"].update({"matches": len(SF["matches"]), "held": len(risk), "clarifications": len([m for m in risk if m.get("status") == "needs_clarification"])})
    R["demo"] = True
    R["note"] = "A made-up chat of a cybersecurity firm, with an after-hours incident and a closed channel. Every number here is made up. It stands in until you run your own analysis."
    OUT.write_text(json.dumps(R, separators=(",", ":")))
    print("saved", OUT, OUT.stat().st_size // 1024, "KB")
    sm = R.get("summary", {}); print("flags", len(R.get("flags", [])), "patterns", len(R.get("patterns", [])), "tracks", [t["key"] for t in R.get("tracks", [])], "escalation episodes", len((R.get("escalation") or {}).get("episodes", [])), "safety held", (R.get("safety") or {}).get("summary", {}).get("held"))
    return 0


if __name__ == "__main__": sys.exit(main())
