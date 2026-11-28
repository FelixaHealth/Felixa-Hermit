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
    def tearDownClass(cls): cls.httpd.shutdown()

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

    def test_only_a_passing_version_can_be_live_and_the_engine_follows_without_restart(self):
        models_registry.record(entry("v3", gate="pass", sha="d" * 64)); models_registry.record(entry("v4", gate="fail", sha="e" * 64)); models_registry.record(entry("v5", gate="inconclusive", sha="f" * 64))
        for v in ("v4", "v5", "v9"):
            with self.assertRaises(ValueError): models_registry.set_active(v, "hermit-marks", "2026-11-27")
        os.environ["HERMIT_OLLAMA_MODEL"] = "qwen2.5:14b"
        self.assertEqual(engine_connector.ollama_model(), "qwen2.5:14b" if not models_registry.active_model() else models_registry.active_model())
        models_registry.set_active("v3", "hermit-marks", "2026-11-27")
        self.assertEqual(engine_connector.ollama_model(), "hermit-marks"); self.assertEqual(engine_connector._engine("ollama")["model"], "hermit-marks")     # no restart
        self.assertEqual(engine_connector.ollama_status.__name__, "ollama_status")
        models_registry.record(entry("v6", gate="pass", sha="1" * 64)); models_registry.set_active("v6", "hermit-marks", "2026-11-28")      # a rollback is the same call with another version
        self.assertEqual(models_registry.active()["version"], "v6"); os.environ.pop("HERMIT_OLLAMA_MODEL", None)

    def test_remote_ollama_advice_names_the_machine_and_not_a_local_install(self):
        old = os.environ.get("OLLAMA_URL"), os.environ.get("HERMIT_OLLAMA_URL")
        try:
            os.environ.pop("HERMIT_OLLAMA_URL", None); os.environ["OLLAMA_URL"] = "http://felixas-mac:1"
            a = engine_connector.ollama_status(1)["advice"]; self.assertIn("felixas-mac", a); self.assertIn("Tailscale", a); self.assertNotIn("ollama.com", a)
            os.environ["OLLAMA_URL"] = "http://127.0.0.1:1"; self.assertIn("ollama serve", engine_connector.ollama_status(1)["advice"])
        finally:
            for k, v in zip(("OLLAMA_URL", "HERMIT_OLLAMA_URL"), old):
                if v is None: os.environ.pop(k, None)
                else: os.environ[k] = v

    def test_the_live_version_cannot_be_overwritten_by_a_failed_gate(self):
        models_registry.record(entry("v20", gate="pass", sha="7" * 64)); models_registry.set_active("v20", "hermit-marks", "2026-11-27")
        with self.assertRaises(ValueError): models_registry.record(entry("v20", gate="fail", status="rejected", sha="8" * 64))
        self.assertEqual(models_registry.record(entry("v20", gate="pass", status="rolled_back", sha="9" * 64)), "updated")          # leaving the live slot after a rollback is fine
        self.assertEqual([m["gate"] for m in models_registry.list_models()["models"] if m["version"] == "v20"], ["pass"])

    def test_routes_need_the_key_and_the_owner(self):
        s, _ = self.call("POST", "/api/models", {"entry": entry("v7", sha="2" * 64)}); self.assertEqual(s, 401)
        s, _ = self.call("POST", "/api/models", {"entry": entry("v7", sha="2" * 64)}, {"X-Hermit-Key": "wrong"}); self.assertEqual(s, 401)
        s, d = self.call("POST", "/api/models", {"entry": entry("v7", sha="2" * 64)}, H()); self.assertEqual((s, d["result"]), (200, "stored"))
        s, d = self.call("POST", "/api/models", {"entry": entry("v7", sha="2" * 64)}, H()); self.assertEqual(d["result"], "same")
        s, _ = self.call("POST", "/api/models", {"entry": {**entry("v8"), "email": "a@b.c"}}, H()); self.assertEqual(s, 400)               # stays in the Mac's outbox
        s, _ = self.call("POST", "/api/models/active", {"version": "v7", "ollama_model": "hermit-marks", "date": "2026-11-27"}, H()); self.assertEqual(s, 200)
        s, _ = self.call("POST", "/api/models/active", {"version": "nope", "ollama_model": "hermit-marks", "date": "2026-11-27"}, H()); self.assertEqual(s, 400)
        s, _ = self.call("GET", "/api/models"); self.assertIn(s, (401, 403, 404))
        s, d = self.call("GET", "/api/models", None, self.owner); self.assertEqual(s, 200)
        self.assertTrue(any(m["version"] == "v7" and m["live"] for m in d["models"])); self.assertEqual(d["active"]["version"], "v7")
        self.assertTrue(any(a["action"] == "model.live" for a in store.audit_log(50)))


if __name__ == "__main__": unittest.main()
