#!/usr/bin/env python3
"""Sends each model record the Mac pipeline makes to the master dashboard, so the dashboard (on another machine) can draw the learning curve and switch the active model.

The Mac and the app server are different machines, so the dashboard cannot read models.json. Instead run_pipeline.py calls this module after every run and after a rollback:
  POST {url}/api/models         {"entry": <entry>}          one finished run (passed, failed or inconclusive)
  POST {url}/api/models/active  {"version": "v3", "ollama_model": "hermit-marks"}   the live model changed (a pass, or a rollback)
Header: X-Hermit-Key: <key>. The key comes from the environment variable named in config publish.key_env (default HERMIT_KEY). It is never written to a file or a log.

The entry holds numbers and names only. No chat text, no e-mail, no rater name. Shares are 0 to 1. A value the held-out file could not compute is null.
If the dashboard cannot be reached, the payload waits in <workdir>/publish_outbox/ and goes out with the next run (`python3 publish_model.py flush`).
Same version and same content hash: the dashboard should treat a repeat as the same entry (idempotent)."""
import datetime, hashlib, json, os, sys, urllib.request, urllib.error

import common as C

# report metric name -> name sent to the dashboard
RENAME = {"T_exact": "T_exact", "T_within1": "T_within1", "I_exact": "I_exact", "I_within1": "I_within1", "E_exact": "E_exact", "E_within1": "E_within1",
          "tox_precision": "toxic_precision", "tox_recall": "toxic_recall", "tox_f1": "toxic_f1", "hr_precision": "high_risk_precision", "hr_recall": "high_risk_recall",
          "hr_f1": "high_risk_f1", "de_precision": "deescalation_precision", "de_recall": "deescalation_recall", "de_f1": "deescalation_f1",
          "false_alarms_per_100_calm": "false_alarms_per_100", "lead_mean": "lead_messages_mean", "early_rate": "early_warning_rate",
          "invalid_json_rate": "invalid_json_rate", "order_violation_rate": "order_violation_rate"}


def _val(m):
    return None if not m or m.get("value") is None else float(m["value"])


def build_entry(rec: dict, report: dict | None, gate: dict | None, train_counts: dict | None = None) -> dict:
    """One flat entry from the pipeline's record, its report.json and its gate verdict."""
    metrics = ((report or {}).get("columns") or {}).get("model", {}).get("metrics", {})
    rep = {}
    for src, dst in RENAME.items():
        m = metrics.get(src)
        rep[dst] = _val(m)
        if m and m.get("lo") is not None:
            rep[dst + "_ci"] = [float(m["lo"]), float(m["hi"])]
    meta = (report or {}).get("meta", {})
    rows = [{"rule": r.get("rule"), "status": r.get("status"), "base": r.get("base"), "tuned": r.get("tuned"), "diff": r.get("diff"), "ci": r.get("ci")}
            for r in (gate or {}).get("rows", [])]
    tc = train_counts or {}
    entry = {"version": rec["version"], "date": rec["date"], "status": rec.get("status"), "previous_version": rec.get("previous_version"),
             "base": rec.get("base"), "ollama_model": rec.get("ollama_model"),
             "n_train_chats": tc.get("gold_train_items"), "n_weak_examples": tc.get("weak_used"), "n_heldout_chats": meta.get("n_items"),
             "gate": rec.get("gate"), "gate_reason": (gate or {}).get("reason"), "gate_rows": rows, "gate_n_shared": (gate or {}).get("n_shared"),
             "report": rep, "ceiling_normalised": (report or {}).get("ceiling_normalised"),
             "heldout_sha256": meta.get("heldout_sha256"), "data_manifest_sha256": rec.get("data_manifest_sha256"), "prompt_sha256": meta.get("prompt_sha256")}
    for k in ("task", "data_rights", "compat", "taxonomy_version", "artifact_sha256", "train_config", "parts"):      # phase 0 (2026-12-08): what the registry needs to judge eligibility
        if rec.get(k) is not None:
            entry[k] = rec[k]
    entry.setdefault("task", "marks"); entry.setdefault("data_rights", "unverified"); entry.setdefault("compat", "untested")
    entry["content_sha256"] = C.canon_hash({k: v for k, v in entry.items() if k != "content_sha256"})
    return entry


class Publisher:
    """http(method, url, headers, body_bytes) -> (status, text) is injectable so tests need no network."""

    def __init__(self, cfg: dict, outbox: str, http=None, env=None):
        self.cfg, self.outbox = cfg or {}, outbox
        self.http = http or self._http
        self.env = os.environ if env is None else env

    @property
    def enabled(self) -> bool:
        return bool(self.cfg.get("enabled") and self.cfg.get("url"))

    @staticmethod
    def _http(method, url, headers, body):
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")

    def _send(self, path: str, payload: dict) -> tuple:
        key = self.env.get(self.cfg.get("key_env", "HERMIT_KEY"), "")
        if not key:
            return 0, f"no key: set the environment variable {self.cfg.get('key_env', 'HERMIT_KEY')}"
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        try:
            return self.http("POST", self.cfg["url"].rstrip("/") + path, {"Content-Type": "application/json", "X-Hermit-Key": key}, body)
        except Exception as e:                                   # unreachable server, timeout, DNS: the payload waits
            return 0, type(e).__name__

    def _queue(self, path: str, payload: dict):
        os.makedirs(self.outbox, exist_ok=True)
        name = hashlib.sha256((path + json.dumps(payload, sort_keys=True)).encode()).hexdigest()[:16] + ".json"
        with open(os.path.join(self.outbox, name), "w", encoding="utf-8") as f:
            json.dump({"path": path, "payload": payload}, f)

    def post(self, path: str, payload: dict) -> dict:
        """Sends now; a failure is queued, never raised (a training run must not fail because the dashboard is away)."""
        if not self.enabled:
            return {"sent": False, "reason": "publishing is off (config publish.enabled and publish.url)"}
        status, text = self._send(path, payload)
        if 200 <= status < 300:
            return {"sent": True, "status": status}
        if status in (400, 401, 403, 404, 422):               # the server said no: retrying the same payload will not help; keep it for the owner to see
            self._queue(path, payload)
            return {"sent": False, "status": status, "reason": f"the dashboard refused it ({status}); kept in the outbox", "detail": text[:200]}
        self._queue(path, payload)
        return {"sent": False, "status": status, "reason": "the dashboard could not be reached; kept in the outbox"}

    def publish_entry(self, entry: dict) -> dict:
        return self.post("/api/models", {"entry": entry})

    def publish_active(self, version: str, ollama_model: str | None = None) -> dict:
        return self.post("/api/models/active", {"version": version, "ollama_model": ollama_model, "date": datetime.date.today().isoformat()})

    def flush(self) -> dict:
        sent = left = 0
        if not os.path.isdir(self.outbox):
            return {"sent": 0, "left": 0}
        for name in sorted(os.listdir(self.outbox)):
            p = os.path.join(self.outbox, name)
            item = json.load(open(p))
            status, _ = self._send(item["path"], item["payload"]) if self.enabled else (0, "")
            if 200 <= status < 300:
                os.remove(p); sent += 1
            else:
                left += 1
        return {"sent": sent, "left": left}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["flush"]); ap.add_argument("--url", required=True); ap.add_argument("--outbox", default="runs/publish_outbox"); ap.add_argument("--key-env", default="HERMIT_KEY")
    o = ap.parse_args()
    print(Publisher({"enabled": True, "url": o.url, "key_env": o.key_env}, o.outbox).flush())
