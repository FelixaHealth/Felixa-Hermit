#!/usr/bin/env python3
"""Runs the Hermit engine (HTTP) on the exchanges of a sample file and writes predictions in the harness format.
  python3 run_engine.py data/sample_unlabelled.json pred_rules.json [--engine rules|claude_cli|ollama] [--url http://127.0.0.1:8795] [--model M]
fem   = FEM's stage after each message (exchange_results[].loud.by_message), tem = TEM's running stage (5 = High Risk, sticky),
red   = first message at FEM S3 or higher, black = first message TEM holds High Risk. Messages are given one minute apart.
The claude_cli engine sends text to Anthropic: use it on made-up chats only."""
import json, sys, time, uuid, urllib.request, argparse
def call(base, path, body=None, raw=None, ct="application/json", timeout=120):
    req = urllib.request.Request(base + path, raw if raw is not None else (json.dumps(body).encode() if body is not None else None), {"Content-Type": ct})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
def chat_text(msgs):
    t0 = 1794000000
    return "\n".join(f'{time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(t0 + 60 * m["n"]))} | {m["who"]}: {m["text"]}' for m in msgs).encode()
def one(base, ex, engine, model):
    data = chat_text(ex["messages"]); b = uuid.uuid4().hex
    raw = (f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="x.txt"\r\nContent-Type: application/octet-stream\r\n\r\n').encode() + data + f"\r\n--{b}--\r\n".encode()
    up = call(base, "/api/upload", raw=raw, ct=f"multipart/form-data; boundary={b}")
    eng = {"key": engine} if engine == "rules" else {"key": engine, "reader": "hermit", **({"consent_cloud": True} if engine == "claude_cli" else {}), **({"model": model} if model else {})}
    jid = call(base, "/api/analyse", {"upload_id": up.get("upload_id") or up.get("id"), "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced", "engine": eng, "context": {"key": "general"}, "tracks": ["escalation"]})["job_id"]
    t = time.time()
    while time.time() - t < 900:
        j = call(base, f"/api/jobs/{jid}")
        if j["state"] not in ("running", "queued"): break
        time.sleep(1 if engine == "rules" else 4)
    if j["state"] != "done": return None
    res = j["result"]; n = len(ex["messages"])
    # The analysis asked for the escalation track, so FEM (fed by the AI reader's candidates when the Hermit reader ran) and DEM are in the result itself.
    tr = res if res.get("fem") else call(base, f"/api/jobs/{jid}/tracks", {"tracks": ["escalation"]}, timeout=600)
    fem = [0] * n
    for exr in ((tr.get("fem") or {}).get("exchange_results") or []):
        for bm in (exr.get("loud") or {}).get("by_message") or []:
            if 1 <= int(bm["n"]) <= n: fem[int(bm["n"]) - 1] = int(bm["stage"])
    tem, hr = [0] * n, []
    tl = (((res.get("safety") or {}).get("tem") or {}).get("timeline")) or []
    for r in tl:
        i = int(r["n"]) - 1
        if 0 <= i < n: tem[i] = 5 if r.get("hr") else int(r["stage"])
    first_hr = next((i for i, v in enumerate(tem) if v == 5), None)
    tox = []
    for r in (((res.get("safety") or {}).get("tem") or {}).get("matches") or []):
        if r.get("hr"): hr.append(int(r["n"]) - 1)
        elif int(r.get("stage", 0)) >= 2 and r.get("counted", True) and not r.get("game_banter"): tox.append(int(r["n"]) - 1)
    dem = 0
    d = tr.get("dem") or res.get("dem")
    if isinstance(d, dict) and d.get("exchanges"): dem = max(int(e.get("level", 0)) for e in d["exchanges"])
    red = next((i for i, v in enumerate(fem) if v >= 3), None)
    return {"fem": fem, "tem": tem, "dem": dem, "red": [] if red is None else [red], "black": [] if first_hr is None else [first_hr], "hr": sorted(set(hr)), "tox": sorted(set(tox))}
if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("sample"); a.add_argument("out"); a.add_argument("--engine", default="rules"); a.add_argument("--url", default="http://127.0.0.1:8795"); a.add_argument("--model"); a.add_argument("--only", default="")
    o = a.parse_args(); S = json.load(open(o.sample)); P = {}
    for k, ex in S.items():
        if o.only and k not in o.only.split(","): continue
        try: p = one(o.url, ex, o.engine, o.model)
        except Exception as e: p = None; print(k, "ERR", type(e).__name__, str(e)[:80])
        if p: P[k] = p
    json.dump(P, open(o.out, "w"), indent=1); print("wrote", o.out, len(P), "of", len(S))
