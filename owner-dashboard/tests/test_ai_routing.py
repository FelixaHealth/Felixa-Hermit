"""Does Hermit use the AI reader? Tests engine_connector against a fake engine on localhost.
Covers: Ollama available -> 'hermit_engine' and the request asks for engine 'ollama'; Ollama missing -> word rules;
Claude-login-only engine -> not used; engine down -> error; usage is recorded as the service that ran, never as Claude login."""
import json, os, sys, tempfile, threading, unittest
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock
import engine_connector as ec, store, services

STATE = {"engines": {}, "seen": [], "consent": [], "full": None}
RESULT = {"conflict": {"summary": {"incidents": 3}}, "summary": {"messages_in_scope": 10, "messages_handoff": 1, "participants": ["A", "B"]}, "levels": [{"level": 1, "count": 6}, {"level": 3, "count": 3}, {"level": 5, "count": 1}]}

class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, o): b = json.dumps(o).encode(); self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/api/options": return self._send({"engines": [{"key": k, "available": v} for k, v in STATE["engines"].items()]})
        if self.path.startswith("/api/jobs/"): return self._send({"state": "done", "result": ({**RESULT, **STATE["full"]} if STATE.get("full") else RESULT)})
        self.send_response(404); self.end_headers()
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0)); body = self.rfile.read(n)
        if self.path == "/api/upload": return self._send({"upload_id": "u1"})
        if self.path.endswith("/tracks"): STATE["tracks_called"] = STATE.get("tracks_called", 0) + 1; return self._send({"talk_flow": {"exchanges": [{"messages": [{"stance": "disagree"}, {"stance": "agree"}, {"stance": "disagree"}]}]}, "escalation": {"summary": {"highest_stage": "S3", "resolved": 2}}})
        if self.path == "/api/analyse": e = json.loads(body)["engine"]; STATE["seen"].append(e["key"]); STATE["consent"].append(e.get("consent_cloud")); STATE.setdefault("eng", []).append(e); return self._send({"job_id": "j1"})
        self.send_response(404); self.end_headers()

class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake); threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        ec.BASE = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        cls.rec = []  # the store is replaced by stubs: this test never writes to the shared database
        cls.patches = [mock.patch.object(store, "find_workplace", lambda o, w: {"name": w}),
                       mock.patch.object(store, "record_stats", lambda *a, **k: cls.rec.append(("stats",) + a + (k,))),
                       mock.patch.object(store, "record_usage", lambda *a: cls.rec.append(("usage",) + a))]
        for x in cls.patches: x.start()
    @classmethod
    def tearDownClass(cls):
        for x in cls.patches: x.stop()
        cls.srv.shutdown()
    def setUp(self):
        STATE["seen"].clear(); STATE["consent"].clear()
        for k in ("HERMIT_CLAUDE_LOGIN", "HERMIT_CODEX_LOGIN", "HERMIT_READER"): os.environ.pop(k, None)
        with store.db() as c: c.execute("DELETE FROM kv_settings WHERE key LIKE 'switch_%'")             # no dashboard switch: the environment variables decide

    def test_ollama_used_when_available(self):
        STATE["engines"] = {"ollama": True, "rules": True}
        self.assertEqual(ec.status(), {"connected": True, "engine": "hermit_engine"})
        r = ec.analyse("t", "Main", "c.txt", b"x"); self.assertEqual(r["engine"], "hermit_engine"); self.assertEqual(STATE["seen"], ["ollama"]); self.assertEqual(self.rec[-1][3], "hermit_engine")
    def test_conflict_disagreement_and_stage_are_read_and_stored(self):
        STATE["engines"] = {"ollama": False, "rules": True}
        r = ec.analyse("t", "Main", "c.txt", b"x")
        self.assertEqual((r["conflict"], r["disagreement"], r["peak_stage"], r["resolved"]), (3, 2, 3, 2))
        self.assertEqual(self.rec[-2][-1], {"conflict": 3, "disagreement": 2, "peak_stage": 3, "resolved": 2})
    def test_second_reading_failure_still_counts_the_chat(self):
        STATE["engines"] = {"ollama": False, "rules": True}
        old = ec._post_json
        def boom(path, body, timeout=30):
            if path.endswith("/tracks"): raise RuntimeError("down")
            return old(path, body, timeout)
        ec._post_json = boom
        try: r = ec.analyse("t", "Main", "c.txt", b"x")
        finally: ec._post_json = old
        self.assertEqual((r["chats"], r["conflict"], r["disagreement"], r["peak_stage"]), (10, 3, 0, 0))
    def test_escalation_numbers_come_from_the_analysis_itself_when_it_has_them(self):
        STATE["engines"] = {"ollama": True, "rules": True}; STATE["tracks_called"] = 0
        STATE["full"] = {"talk_flow": {"exchanges": [{"messages": [{"stance": "disagree"}] * 4}]}, "escalation": {"summary": {"highest_stage": "S2", "resolved": 1}},
                         "fem": {"exchange_results": [{"loud": {"by_message": [{"stage": 0}, {"stage": 3}, {"stage": 2}]}}]}}
        try: r = ec.analyse("t", "Main", "c.txt", b"x")
        finally: STATE["full"] = None
        self.assertEqual((r["disagreement"], r["peak_stage"], r["resolved"], STATE["tracks_called"]), (4, 3, 1, 0))   # AI-fed FEM stage 3 wins over the summary; no second reading
    def test_falls_back_to_word_rules(self):
        STATE["engines"] = {"ollama": False, "rules": True}
        r = ec.analyse("t", "Main", "c.txt", b"x"); self.assertEqual(r["engine"], "word_rules"); self.assertEqual(STATE["seen"], ["rules"])
    def test_claude_login_is_not_used(self):
        STATE["engines"] = {"ollama": False, "rules": False, "claude": True}
        self.assertEqual(ec.status(), {"connected": True, "engine": None})
        with self.assertRaises(RuntimeError): ec.analyse("t", "Main", "c.txt", b"x")
        self.assertEqual(STATE["seen"], [])
    def test_engine_down(self):
        old = ec.BASE; ec.BASE = "http://127.0.0.1:9"
        try: self.assertEqual(ec.status(), {"connected": False, "engine": None})
        finally: ec.BASE = old
    def test_claude_login_used_only_when_switched_on(self):
        STATE["engines"] = {"ollama": False, "rules": True, "claude_cli": True}
        self.assertEqual(ec.status()["engine"], "word_rules")                  # switch off: backup, not Claude
        os.environ["HERMIT_CLAUDE_LOGIN"] = "1"
        self.assertEqual(ec.status()["engine"], "claude_login")
        r = ec.analyse("t", "Main", "c.txt", b"x")
        self.assertEqual((r["engine"], STATE["seen"], STATE["consent"]), ("claude_login", ["claude_cli"], [True]))
        self.assertEqual(self.rec[-1][3], "claude_login")                       # recorded as its own service
    def test_codex_login_used_only_when_switched_on_and_after_the_claude_login(self):
        STATE["engines"] = {"ollama": False, "rules": True, "codex_cli": True}
        self.assertEqual(ec.status()["engine"], "word_rules")                  # switch off: backup, not OpenAI
        os.environ["HERMIT_CODEX_LOGIN"] = "1"
        self.assertEqual(ec.status()["engine"], "codex_login")
        r = ec.analyse("t", "Main", "c.txt", b"x")
        self.assertEqual((r["engine"], STATE["seen"], STATE["consent"]), ("codex_login", ["codex_cli"], [True]))
        self.assertEqual(self.rec[-1][3], "codex_login")                        # recorded as its own service
        STATE["engines"] = {"ollama": False, "rules": True, "codex_cli": True, "claude_cli": True}; os.environ["HERMIT_CLAUDE_LOGIN"] = "1"
        self.assertEqual(ec.status()["engine"], "claude_login")                 # Claude first when both are on
        os.environ["HERMIT_READER"] = "codex_login"; self.assertEqual(ec.status()["engine"], "codex_login")
        os.environ.pop("HERMIT_CODEX_LOGIN"); self.assertEqual(ec.status()["engine"], None)       # forced, but the owner switch is off: no silent fallback
        self.assertIn("codex_login", services.SERVICES); self.assertFalse(services.SERVICES["codex_login"]["ai"])
    def test_ai_readers_use_the_hermit_reader_and_rules_do_not(self):
        STATE["eng"] = []
        STATE["engines"] = {"ollama": True, "rules": True}; os.environ["HERMIT_OLLAMA_MODEL"] = "qwen2.5:14b"
        try: ec.analyse("t", "Main", "c.txt", b"x")
        finally: os.environ.pop("HERMIT_OLLAMA_MODEL")
        STATE["engines"] = {"ollama": False, "rules": True}; ec.analyse("t", "Main", "c.txt", b"x")
        self.assertEqual(STATE["eng"], [{"key": "ollama", "reader": "hermit", "model": "qwen2.5:14b"}, {"key": "rules"}])
    def test_ollama_comes_before_claude_login(self):
        STATE["engines"] = {"ollama": True, "rules": True, "claude_cli": True}; os.environ["HERMIT_CLAUDE_LOGIN"] = "1"
        self.assertEqual(ec.status()["engine"], "hermit_engine")
        ec.analyse("t", "Main", "c.txt", b"x"); self.assertEqual((STATE["seen"], STATE["consent"]), (["ollama"], [None]))
    def test_forced_reader_never_falls_back_silently(self):
        STATE["engines"] = {"ollama": False, "rules": True, "claude_cli": True}
        os.environ["HERMIT_READER"] = "ollama"; self.assertEqual(ec.status()["engine"], None)
        with self.assertRaises(RuntimeError): ec.analyse("t", "Main", "c.txt", b"x")
        os.environ["HERMIT_READER"] = "claude_login"; self.assertEqual(ec.status()["engine"], None)     # forced, but the owner switch is off
        os.environ["HERMIT_CLAUDE_LOGIN"] = "1"; self.assertEqual(ec.status()["engine"], "claude_login")
    def test_services_known(self):
        self.assertIn("claude_login", services.SERVICES); self.assertFalse(services.SERVICES["claude_login"]["ai"])  # "ai" = billed per token with a priced model; neither Ollama nor the login has a token price

class SetupCheck(unittest.TestCase):
    def test_check_setup_against_local_dashboard(self):
        import check_setup, config, server
        d = ThreadingHTTPServer(("127.0.0.1", 0), server.H); threading.Thread(target=d.serve_forever, daemon=True).start()
        e = ThreadingHTTPServer(("127.0.0.1", 0), Fake); threading.Thread(target=e.serve_forever, daemon=True).start()
        STATE["engines"] = {"ollama": False, "rules": True}
        try:
            args = ["--dashboard", f"http://127.0.0.1:{d.server_address[1]}", "--engine", f"http://127.0.0.1:{e.server_address[1]}", f"--ingest-key={config.INGEST_KEY}"]
            self.assertEqual(check_setup.main(args), 0)                       # word rules only: required checks pass, Ollama is a warning
            self.assertEqual(check_setup.main(args[:-1] + ["--ingest-key=wrong"]), 1)       # a wrong key fails
            self.assertEqual(check_setup.main(["--dashboard", f"http://127.0.0.1:{d.server_address[1]}", "--engine", "http://127.0.0.1:9"]), 1)  # engine down fails
        finally: d.shutdown(); e.shutdown()
