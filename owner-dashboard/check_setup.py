#!/usr/bin/env python3
"""One command that checks every link of a Hermit install. Standard library only; it changes nothing.
  python3 check_setup.py --dashboard https://hermit.example.com --engine http://127.0.0.1:8795 --ingest-key KEY [--ollama http://127.0.0.1:11434]
Exit code 0 when everything required works; 1 otherwise. Ollama is optional (word rules are the backup)."""
import argparse, json, sys, urllib.request, urllib.error

def get(url, headers=None, body=None, timeout=5):
    req = urllib.request.Request(url, json.dumps(body).encode() if body is not None else None, {"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e: return e.code, {}
    except Exception as e: return None, {"error": str(e)[:80]}

def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--dashboard", required=True); a.add_argument("--engine", default="http://127.0.0.1:8795")
    a.add_argument("--ingest-key", default=""); a.add_argument("--ollama", default="")
    o = a.parse_args(argv); rows = []
    def add(name, ok, detail, required=True): rows.append((name, ok, detail, required))
    s, d = get(o.dashboard.rstrip("/") + "/healthz"); add("Dashboard answers /healthz", s == 200 and d.get("ok") is True, f"status {s}")
    if o.ingest_key:
        s, d = get(o.dashboard.rstrip("/") + "/api/keycheck", {"X-Hermit-Key": o.ingest_key}, {"fingerprint": "check", "org_id": "check"})
        add("Ingest key accepted by the dashboard", s == 200, f"status {s}")
        s, d = get(o.dashboard.rstrip("/") + "/api/keycheck", {"X-Hermit-Key": "wrong-" + o.ingest_key}, {"fingerprint": "check", "org_id": "check"})
        add("A wrong key is refused", s == 401, f"status {s}")
    s, d = get(o.engine.rstrip("/") + "/api/options"); engines = {e.get("key"): e.get("available") for e in d.get("engines", [])} if s == 200 else {}
    add("Engine answers /api/options", s == 200, f"status {s}" if s else d.get("error", ""))
    add("Engine has an available reader (ollama or rules)", bool(engines.get("ollama") or engines.get("rules")), f"engines {engines}")
    add("AI reader (Ollama) available to the engine", bool(engines.get("ollama")), "word rules are the backup" if not engines.get("ollama") else "", required=False)
    if o.ollama:
        s, d = get(o.ollama.rstrip("/") + "/api/tags"); names = [m.get("name") for m in d.get("models", [])] if s == 200 else []
        add("Ollama answers and has a model", bool(names), ", ".join(names[:4]) or (d.get("error", "") or f"status {s}"), required=False)
    bad = 0
    for n, ok, det, req in rows:
        print(("PASS " if ok else ("FAIL " if req else "WARN ")) + n + (f"  ({det})" if det else "")); bad += (not ok and req)
    print("RESULT:", "FAIL" if bad else "OK"); return 1 if bad else 0

if __name__ == "__main__": sys.exit(main())
