"""The Mac reports training runs; the dashboard stores numbers only and swaps the live model without a restart."""
import http.client, json, os, sys, tempfile, threading, unittest
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import auth, config, store, server, models_registry, engine_connector
from http.server import ThreadingHTTPServer

H = lambda: {"X-Hermit-Key": config.INGEST_KEY}
def entry(version="v1", gate="pass", status="active", sha=None, **kw):
    e = {"version": version, "date": "2026-11-27", "status": status, "previous_version": None, "base": "Qwen/Qwen2.5-7B-Instruct", "ollama_model": "hermit-marks-" + version,
         "n_train_chats": 120, "n_weak_examples": 900, "n_heldout_chats": 40, "gate": gate, "gate_reason": None, "gate_n_shared": 40,
         "gate_rows": [{"rule": "T_exact", "status": "pass", "base": 0.6, "tuned": 0.7, "diff": 0.1, "ci": [0.02, 0.18]}],
         "report": {"T_exact": 0.7, "I_exact": 0.65, "E_exact": 0.5, "high_risk_recall": 0.9, "false_alarms_per_100": 3.2, "T_exact_ci": [0.6, 0.8], "lead_messages_mean": None},
         "heldout_sha256": "a" * 64, "content_sha256": sha or (version[-1] * 64 if version[-1] in "0123456789abcdef" else "b" * 64)}
    e.update(kw); return e


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        store.put_owner("models-owner@example.com", auth.hash_password("correct horse battery"), auth.new_totp_secret())
        t = auth.new_token(); store.add_session(auth.token_hash(t), "models-owner@example.com", 1); cls.owner = {"Cookie": "hermit_session=" + t}
    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        with store.db() as c:                     # other test modules share this data folder: leave the registry as it was found
            for t in ("models", "model_live", "model_live_history", "model_proposals"): c.execute(f"DELETE FROM {t}")

    def call(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        c.request(method, path, json.dumps(body) if body is not None else None, {"Content-Type": "application/json", **(headers or {})})
        r = c.getresponse(); data = r.read(); c.close()
        try: data = json.loads(data)
        except Exception: pass
        return r.status, data

    def test_store_same_update_and_refusals(self):
        self.assertEqual(models_registry.record(entry("v1")), "stored")
        self.assertEqual(models_registry.record(entry("v1")), "same")                                   # the Mac retries: nothing changes
        self.assertEqual(models_registry.record(entry("v1", status="rolled_back", sha="c" * 64)), "updated")
        for bad in (entry("v2", gate="maybe"), entry("v2", status="live"), entry("v2", date="27/11/2026"), entry("v2", ollama_model="bad name!"), entry("v2", sha="xyz"),
                    {**entry("v2"), "chat_text": "hello"}, entry("v2", gate_reason="line one\nline two"), entry("v2", gate_reason="x" * 400), entry("v2", n_heldout_chats=-1)):
            with self.assertRaises(ValueError): models_registry.record(bad)

    def test_a_proposal_changes_nothing_and_a_marks_model_never_reaches_the_engine_reader(self):
        models_registry.record(entry("v3", gate="pass", sha="d" * 64)); models_registry.record(entry("v4", gate="fail", sha="e" * 64)); models_registry.record(entry("v5", gate="inconclusive", sha="f" * 64))
        for v in ("v4", "v5", "v9"):
            with self.assertRaises(ValueError): models_registry.propose(v, "hermit-marks", "2026-11-27")
        os.environ["HERMIT_OLLAMA_MODEL"] = "qwen2.5:14b"
        try:
            self.assertEqual(models_registry.set_active("v3", "hermit-marks", "2026-11-27"), "proposed")          # old Mac clients: now only a proposal
            self.assertEqual(engine_connector.ollama_model(), "qwen2.5:14b")                                       # nothing live changed
            with self.assertRaises(ValueError) as cm: models_registry.approve("v3", "master", "hermit_reader", "owner@example.com")
            self.assertIn("task marks", str(cm.exception))                                                         # a marks model never serves the per-message reader
            with self.assertRaises(ValueError) as cm: models_registry.approve("v3", "hermit", "marks", "owner@example.com")
            self.assertIn("commercial", str(cm.exception))                                                         # unverified data rights: not for production
            self.assertEqual(models_registry.approve("v3", "lab", "marks", "owner@example.com")["version"], "v3")     # staging accepts it
            self.assertEqual(engine_connector.ollama_model(), "qwen2.5:14b")                                       # staging never changes Master's reader
        finally:
            os.environ.pop("HERMIT_OLLAMA_MODEL", None)

    def test_an_approved_reader_model_is_used_without_restart_and_rollback_restores(self):
        ok = dict(task="hermit_reader", data_rights="commercial", compat="pass")
        models_registry.record(entry("r1", gate="pass", sha="3" * 64, ollama_model="felixa-reader-r1", **ok))
        models_registry.record(entry("r2", gate="pass", sha="4" * 64, ollama_model="felixa-reader-r2", **ok))
        models_registry.record(entry("r3", gate="pass", sha="5" * 64, ollama_model="felixa-reader-r3", task="hermit_reader", data_rights="commercial", compat="fail"))
        with self.assertRaises(ValueError): models_registry.approve("r3", "master", "hermit_reader", "o@x.y")              # structured-output check failed
        models_registry.approve("r1", "master", "hermit_reader", "o@x.y")
        self.assertEqual(engine_connector.ollama_model(), "felixa-reader-r1"); self.assertEqual(engine_connector._engine("ollama")["model"], "felixa-reader-r1")
        models_registry.approve("r2", "master", "hermit_reader", "o@x.y"); self.assertEqual(engine_connector.ollama_model(), "felixa-reader-r2")
        self.assertEqual(models_registry.rollback("master", "hermit_reader", "o@x.y")["version"], "r1"); self.assertEqual(engine_connector.ollama_model(), "felixa-reader-r1")
        self.assertEqual(models_registry.rollback("master", "hermit_reader", "o@x.y")["version"], "r2")                     # history holds both; back again
        actions = [h["action"] for h in models_registry.list_models()["history"]]
        self.assertEqual(actions[:4], ["rollback", "rollback", "approve", "approve"])
        with store.db() as c: c.execute("DELETE FROM model_live")                                                          # leave no live slot for the other tests

    def test_remote_ollama_advice_names_the_machine_and_not_a_local_install(self):
        old = os.environ.get("OLLAMA_URL"), os.environ.get("HERMIT_OLLAMA_URL")
        try:
            os.environ.pop("HERMIT_OLLAMA_URL", None); os.environ["OLLAMA_URL"] = "http://felixas-mac:1"
            a = engine_connector.ollama_status(1)["advice"]; self.assertIn("felixas-mac", a); self.assertNotIn("ollama.com", a)
            os.environ["OLLAMA_URL"] = "http://127.0.0.1:1"
            from unittest import mock
            with mock.patch.object(engine_connector.shutil, "which", return_value="/usr/bin/ollama"), mock.patch.dict(os.environ, {"CF_OLLAMA_HOST": ""}):          # Ollama is installed on this machine (the test must not depend on the machine it runs on)
                self.assertIn("Reconnect", engine_connector.ollama_status(1)["advice"])
        finally:
            for k, v in zip(("OLLAMA_URL", "HERMIT_OLLAMA_URL"), old):
                if v is None: os.environ.pop(k, None)
                else: os.environ[k] = v

    def test_the_live_version_cannot_be_overwritten_by_a_failed_gate(self):
        models_registry.record(entry("v20", gate="pass", sha="7" * 64)); models_registry.approve("v20", "lab", "marks", "o@x.y")
        with self.assertRaises(ValueError): models_registry.record(entry("v20", gate="fail", status="rejected", sha="8" * 64))
        self.assertEqual(models_registry.record(entry("v20", gate="pass", status="rolled_back", sha="9" * 64)), "updated")          # leaving the live slot after a rollback is fine
        self.assertEqual([m["gate"] for m in models_registry.list_models()["models"] if m["version"] == "v20"], ["pass"])
        with store.db() as c: c.execute("DELETE FROM model_live")

    def test_routes_need_the_key_and_the_owner(self):
        s, _ = self.call("POST", "/api/models", {"entry": entry("v7", sha="2" * 64)}); self.assertEqual(s, 401)
        s, _ = self.call("POST", "/api/models", {"entry": entry("v7", sha="2" * 64)}, {"X-Hermit-Key": "wrong"}); self.assertEqual(s, 401)
        s, d = self.call("POST", "/api/models", {"entry": entry("v7", sha="2" * 64)}, H()); self.assertEqual((s, d["result"]), (200, "stored"))
        s, d = self.call("POST", "/api/models", {"entry": entry("v7", sha="2" * 64)}, H()); self.assertEqual(d["result"], "same")
        s, _ = self.call("POST", "/api/models", {"entry": {**entry("v8"), "email": "a@b.c"}}, H()); self.assertEqual(s, 400)               # stays in the Mac's outbox
        s, d = self.call("POST", "/api/models/active", {"version": "v7", "ollama_model": "hermit-marks", "date": "2026-11-27"}, H()); self.assertEqual((s, d["result"]), (200, "proposed"))
        s, _ = self.call("POST", "/api/models/active", {"version": "nope", "ollama_model": "hermit-marks", "date": "2026-11-27"}, H()); self.assertEqual(s, 400)
        s, _ = self.call("GET", "/api/models"); self.assertIn(s, (401, 403, 404))
        s, d = self.call("GET", "/api/models", None, self.owner); self.assertEqual(s, 200)
        self.assertTrue(any(m["version"] == "v7" and not m["live"] for m in d["models"])); self.assertIsNone(d["active"])      # proposed, not live
        self.assertTrue(any(p["version"] == "v7" for p in d["proposals"])); self.assertTrue(any(a["action"] == "model.proposed" for a in store.audit_log(50)))
        s, _ = self.call("POST", "/api/models/approve", {"version": "v7", "product": "lab", "task": "marks"}, H()); self.assertIn(s, (401, 403, 404))   # the Mac key cannot approve
        s, d = self.call("POST", "/api/models/approve", {"version": "v7", "product": "master", "task": "hermit_reader"}, self.owner); self.assertEqual(s, 400)
        self.assertIn("not eligible", d["error"] if isinstance(d, dict) else str(d))
        s, d = self.call("POST", "/api/models/approve", {"version": "v7", "product": "lab", "task": "marks"}, self.owner); self.assertEqual((s, d["version"]), (200, "v7"))
        s, d = self.call("POST", "/api/models/rollback", {"product": "lab", "task": "marks"}, self.owner); self.assertEqual(s, 200)
        self.assertTrue(any(a["action"] == "model.approve" for a in store.audit_log(50)))


if __name__ == "__main__": unittest.main()
