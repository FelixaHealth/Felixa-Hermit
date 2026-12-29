"""The pull worker (pull_worker.py) against a local fake master, with a stub reader and with the fake engine. Made-up chats only."""
import io, json, os, subprocess, sys, tempfile, threading, unittest, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pull_worker as PW, teach_ingest as I, teach_store as TS, engine_connector as EC
import test_teach_upload as U

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = "k" * 40
SECRET_LINE = "morning Barnaby, I am at the secret address 12 Quill Road"
CHAT = {"chat_id": "abcdef0123456789", "messages": [{"who": "P1" if i % 2 == 0 else "P2", "text": SECRET_LINE if i == 0 else f"line {i}", "at": f"2026-11-01T10:{i:02d}:00+00:00"} for i in range(8)]}
ITEM = {"id": "app-" + "a" * 24, "source": "real", "messages": [{"who": "P1", "text": "x", "t": ""}] * 4, "a": {}, "b": {}, "reader_a": "ollama", "reader_b": "rules", "pattern": None, "stages": [], "suggestions": None}


class FakeMaster(BaseHTTPRequestHandler):
    state: dict = {}

    def log_message(self, *a): pass
    def send_json(self, code, o):
        b = json.dumps(o).encode(); self.send_response(code); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def handle_any(self):
        s = self.state; n = int(self.headers.get("Content-Length") or 0); body = json.loads(self.rfile.read(n) or b"{}") if n else None
        s["paths"].append(self.path); s["calls"].append((self.command, self.path.split("?")[0], self.headers.get("X-Hermit-Worker-Key"), body))
        if self.headers.get("X-Hermit-Worker-Key") != KEY: return self.send_json(401, {"error": "Not allowed"})
        if s["down"] > 0: s["down"] -= 1; return self.send_json(503, {"error": "down"})
        path = self.path.split("?")[0]
        if path.endswith("/pending"): return self.send_json(200, {"chats": [s["queue"].pop(0)] if s["queue"] else []})
        if path.endswith("/complete"):
            if s["complete_status"] != 200: return self.send_json(s["complete_status"], {"error": "x"})
            return self.send_json(200, {"ok": True, "added": len(body["items"]), "skipped": 0})
        if path.endswith("/fail"): return self.send_json(200, {"ok": True, "released": True})
        self.send_json(404, {})

    do_GET = do_POST = handle_any


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeMaster); threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.srv.server_address[1]}"

    @classmethod
    def tearDownClass(cls): cls.srv.shutdown()

    def setUp(self):
        FakeMaster.state.clear(); FakeMaster.state.update(calls=[], paths=[], queue=[dict(CHAT)], down=0, complete_status=200)
        self.out, self.waits = [], []
        self.stop = threading.Event()

    def stub(self, items=None, exc=None):
        def reader(msgs, cancel):
            self.read_with = (msgs, cancel)
            if exc: raise exc
            return (items if items is not None else [ITEM]), {"messages": len(msgs), "windows": 1, "added": 1, "differ": 1}
        return reader

    def worker(self, reader=None, key=KEY, ready=lambda: None, **kw):
        return PW.Worker(PW.Master(self.url, key), reader=reader or self.stub(), ready=ready, every=60, wait=self.waits.append, out=self.out.append, stop=self.stop, jitter=False, **kw)

    def calls(self, name=None): return [c for c in FakeMaster.state["calls"] if name is None or c[1].endswith(name)]
    def text(self): return "\n".join(self.out)


class Paths(Base):
    def test_success_pulls_one_chat_reads_it_and_sends_the_items(self):
        w = self.worker(); self.assertEqual(w.step(), "worked")
        pend = self.calls("/pending"); self.assertEqual((pend[0][0], pend[0][2]), ("GET", KEY))
        (comp,) = self.calls("/complete"); self.assertEqual(comp[0], "POST")
        self.assertEqual(comp[3], {"chat_id": CHAT["chat_id"], "items": [ITEM], "stats": {"messages": 8, "windows": 1, "added": 1, "differ": 1}})
        self.assertEqual(self.calls("/fail"), []); self.assertEqual(self.read_with[0], CHAT["messages"])
        self.assertEqual(len(self.out), 1); self.assertIn("abcdef", self.out[0]); self.assertIn("8 messages", self.out[0]); self.assertIn("1 windows", self.out[0])
        self.assertIn("1 sent", self.out[0])

    def test_it_asks_for_one_chat_at_a_time(self):
        self.worker().step(); self.assertEqual(FakeMaster.state["paths"][0], "/api/contribute/inbox/pending?limit=1")

    def test_nothing_waiting_is_idle_and_prints_nothing(self):
        FakeMaster.state["queue"].clear(); w = self.worker(); self.assertEqual(w.step(), "idle"); self.assertEqual(self.out, [])

    def test_a_chat_revoked_while_reading_is_410_and_nothing_more_is_sent(self):
        FakeMaster.state["complete_status"] = 410
        w = self.worker(); self.assertEqual(w.step(), "gone")
        self.assertEqual(len(self.calls("/complete")), 1); self.assertEqual(self.calls("/fail"), [])
        self.assertIn("stopped sharing", self.text()); self.assertEqual(self.waits, [])

    def test_an_engine_error_posts_a_fail_with_a_reason_code(self):
        for exc, reason in ((RuntimeError("No reader is available right now. Try again later."), "no_reader"), (RuntimeError("Hermit took too long"), "engine_timeout"),
                            (RuntimeError("Hermit could not read a window"), "engine_failed"), (urllib.error.URLError("refused"), "engine_unreachable"), (ConnectionRefusedError(), "engine_unreachable"),
                            (urllib.error.HTTPError("u", 500, "m", {}, io.BytesIO(b"")), "engine_error"), (RuntimeError("No chat in the file has 4 messages or more."), "no_windows"),
                            (ValueError(SECRET_LINE), "error"), (KeyError("x"), "error")):
            FakeMaster.state.update(calls=[], queue=[dict(CHAT)]); self.out.clear()
            w = self.worker(self.stub(exc=exc)); self.assertEqual(w.step(), "failed", exc)
            (f,) = self.calls("/fail"); self.assertEqual(f[3], {"chat_id": CHAT["chat_id"], "reason": reason}); self.assertEqual(self.calls("/complete"), [])

    def test_after_a_failure_the_loop_waits_and_goes_on(self):
        FakeMaster.state["queue"] = [dict(CHAT), {**CHAT, "chat_id": "1111111111111111"}]
        w = self.worker(self.stub(exc=RuntimeError("Hermit took too long")))
        calls = []
        def stepper():
            r = PW.Worker.step(w); calls.append(r)
            if len(calls) == 2: self.stop.set()
            return r
        w.step = stepper; w.run()
        self.assertEqual(calls, ["failed", "failed"]); self.assertEqual(len(self.calls("/fail")), 2); self.assertEqual(len(self.waits), 1); self.assertGreaterEqual(self.waits[0], 60)

    def test_the_engine_being_down_is_checked_before_a_chat_is_taken(self):
        def down(): raise urllib.error.URLError("nope")
        w = self.worker(ready=down); self.assertEqual(w.step(), "notready"); self.assertEqual(self.calls(), []); self.assertIn("engine_unreachable", self.text())
        def noai(): raise RuntimeError("No reader is available right now.")
        w = self.worker(ready=noai); self.assertEqual(w.step(), "notready"); self.assertIn("no_reader", self.text())

    def test_a_rejected_result_is_given_back_as_rejected(self):
        FakeMaster.state["complete_status"] = 400
        w = self.worker(); self.assertEqual(w.step(), "failed"); self.assertEqual(self.calls("/fail")[0][3]["reason"], "rejected")

    def test_a_wrong_key_is_reported_and_retried_later(self):
        w = self.worker(key="wrong"); self.assertEqual(w.step(), "net"); self.assertIn("refused 401", self.text()); self.assertNotIn(KEY, self.text()); self.assertNotIn("wrong", self.text())

    def test_stopping_during_a_reading_gives_the_chat_back(self):
        def reader(msgs, cancel):
            self.stop.set()
            if cancel(): raise I.Cancelled()
            return [], {}
        w = self.worker(reader); w.run()
        self.assertEqual(self.calls("/fail")[0][3]["reason"], "stopped"); self.assertEqual(self.calls("/complete"), [])


class Backoff(Base):
    def test_a_master_that_is_down_is_retried_with_a_growing_wait_up_to_the_cap(self):
        FakeMaster.state["down"] = 10 ** 6
        w = self.worker(); n = []
        real = w.step
        def step():
            n.append(1)
            if len(n) == 12: self.stop.set()
            return real()
        w.step = step; w.run()
        self.assertEqual(self.waits[:6], [5, 10, 20, 40, 80, 160]); self.assertEqual(max(self.waits), 300); self.assertEqual(self.waits[6:], [300] * 5)
        self.assertIn("http 503", self.text()); self.assertEqual(self.calls("/complete"), [])

    def test_the_wait_starts_again_after_a_good_round(self):
        FakeMaster.state["down"] = 3; w = self.worker(); got = []
        for _ in range(3): got.append(w.step()); got.append(w.backoff())
        self.assertEqual(got[1::2], [5, 10, 20]); self.assertEqual(w.step(), "worked"); self.assertEqual(w.bad, 0); self.assertEqual(w.backoff(), 5)

    def test_a_master_that_is_not_there_at_all(self):
        w = PW.Worker(PW.Master("http://127.0.0.1:9", KEY, timeout=2), reader=self.stub(), ready=lambda: None, wait=self.waits.append, out=self.out.append, stop=self.stop, jitter=False)
        self.assertEqual(w.step(), "net"); self.assertIn("master not reachable", self.text())

    def test_a_finished_reading_is_not_lost_to_a_short_network_problem(self):
        w = self.worker(); real = w.master.complete; tries = []
        def flaky(*a):
            tries.append(1)
            if len(tries) < 3: raise PW.Net("URLError")
            return real(*a)
        w.master.complete = flaky
        self.assertEqual(w.step(), "worked"); self.assertEqual(len(tries), 3); self.assertEqual(self.waits, [5, 10])
        self.assertEqual(len(self.calls("/complete")), 1)

    def test_a_reading_that_cannot_be_sent_gives_up_after_a_few_tries(self):
        w = self.worker()
        def never(*a): raise PW.Net("URLError")
        w.master.complete = never
        self.assertEqual(w.step(), "net"); self.assertEqual(len(self.waits), PW.COMPLETE_TRIES - 1)

    def test_jitter_stays_within_a_fifth(self):
        w = PW.Worker(PW.Master(self.url, KEY), jitter=True); w.bad = 3
        for _ in range(50): self.assertTrue(20 <= w.backoff() <= 24)


class Run(Base):
    def test_once_works_until_nothing_waits_and_exits_zero(self):
        FakeMaster.state["queue"] = [dict(CHAT), {**CHAT, "chat_id": "2222222222222222"}]
        w = self.worker(); self.assertEqual(w.run(once=True), 0); self.assertEqual(len(self.calls("/complete")), 2); self.assertEqual(self.waits, [])

    def test_once_exits_one_after_a_failure_and_stops_at_it(self):
        FakeMaster.state["queue"] = [dict(CHAT), {**CHAT, "chat_id": "2222222222222222"}]
        w = self.worker(self.stub(exc=RuntimeError("Hermit took too long"))); self.assertEqual(w.run(once=True), 1); self.assertEqual(len(self.calls("/fail")), 1)

    def test_once_exits_one_when_the_master_is_down(self):
        FakeMaster.state["down"] = 10; self.assertEqual(self.worker().run(once=True), 1)

    def test_a_stop_ends_the_loop_with_zero(self):
        FakeMaster.state["queue"].clear(); w = self.worker()
        w.wait = lambda s: self.stop.set()
        self.assertEqual(w.run(), 0)


class NoText(Base):
    def test_no_message_text_reaches_the_output_whatever_goes_wrong(self):
        secret_exc = [RuntimeError(SECRET_LINE), ValueError(SECRET_LINE), urllib.error.URLError(SECRET_LINE), Exception(SECRET_LINE)]
        for exc in [None] + secret_exc:
            FakeMaster.state.update(calls=[], queue=[dict(CHAT)]); self.out.clear()
            self.worker(self.stub(exc=exc)).step()
            blob = self.text() + json.dumps([c[3] for c in self.calls("/fail")])
            for gone in ("Barnaby", "secret address", "Quill Road", "line 1"): self.assertNotIn(gone, blob)

    def test_a_master_answer_with_text_in_it_is_not_printed(self):
        class Bad(FakeMaster):
            def handle_any(self): self.send_json(500, {"error": SECRET_LINE})
            do_GET = do_POST = handle_any
        srv = ThreadingHTTPServer(("127.0.0.1", 0), Bad); threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            w = PW.Worker(PW.Master(f"http://127.0.0.1:{srv.server_address[1]}", KEY), reader=self.stub(), ready=lambda: None, wait=self.waits.append, out=self.out.append, stop=self.stop, jitter=False)
            self.assertEqual(w.step(), "net"); self.assertNotIn("secret address", self.text()); self.assertIn("http 500", self.text())
        finally: srv.shutdown()


class Reading(unittest.TestCase):
    """The real reader (teach_ingest.process with a sink) against the fake engine: no local database is read or written."""
    @classmethod
    def setUpClass(cls):
        cls.fake = ThreadingHTTPServer(("127.0.0.1", 0), U.FakeEngine); threading.Thread(target=cls.fake.serve_forever, daemon=True).start()
        cls.keep = EC.BASE; EC.BASE = f"http://127.0.0.1:{cls.fake.server_address[1]}"

    @classmethod
    def tearDownClass(cls): cls.fake.shutdown(); EC.BASE = cls.keep

    def setUp(self):
        s = U.FakeEngine.state; s.update(uploads={}, jobs={}, deleted=[], ollama=True, claude=True, keys=[], n=0); s["slow"].clear()

    def msgs(self):
        return [{"who": w, "text": t, "at": f"2026-11-01T10:{i:02d}:00+00:00"} for i, (w, t) in enumerate(U.HOT)]

    def test_the_reader_makes_items_without_touching_the_local_database(self):
        keep = (TS.add_item, TS.get_item, TS.db)
        def boom(*a, **k): raise AssertionError("the local queue was used")
        TS.add_item = TS.get_item = TS.db = boom
        try: items, stats = PW.read_chat(self.msgs(), lambda: False)
        finally: TS.add_item, TS.get_item, TS.db = keep
        self.assertGreaterEqual(len(items), 1)
        for it in items:
            self.assertEqual(set(it), {"id", "source", "messages", "a", "b", "reader_a", "reader_b", "pattern", "stages", "suggestions"})
            self.assertRegex(it["id"], r"^app-[0-9a-f]{24}$"); self.assertEqual((it["source"], it["reader_a"], it["reader_b"]), ("real", "ollama", "rules"))
        self.assertEqual(stats["messages"], 8); self.assertEqual(stats["windows"], 1); self.assertTrue(all(isinstance(v, int) for v in stats.values()))
        self.assertTrue(all(k["key"] in ("ollama", "rules") and "consent_cloud" not in k for k in U.FakeEngine.state["keys"]))        # the Claude reader is off
        self.assertEqual(U.FakeEngine.state["uploads"], {})

    def test_a_claude_chat_is_read_by_both_and_every_window_is_sent(self):
        TS.PATH = os.path.join(tempfile.mkdtemp(), "c.db")
        items, stats = PW.read_chat(self.msgs(), lambda: False, True)
        self.assertEqual(len(items), stats["windows"])
        self.assertEqual({(i["reader_a"], i["reader_b"]) for i in items}, {("ollama", "claude")})

    def test_the_default_without_a_sink_still_stores(self):
        TS.PATH = os.path.join(tempfile.mkdtemp(), "t.db"); job = {"cancel": False}
        I.process(job, self.msgs(), False, id_prefix="app-")
        self.assertEqual(job["state"], "done"); self.assertGreaterEqual(job["added"], 1)
        with TS.db() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM items").fetchone()[0], job["added"])

    def test_the_sink_gets_what_the_queue_would_store(self):
        TS.PATH = os.path.join(tempfile.mkdtemp(), "a.db"); I.process({"cancel": False}, self.msgs(), False, id_prefix="app-")
        with TS.db() as c: stored = {r["id"]: (r["messages"], r["a"], r["b"], r["stages"]) for r in c.execute("SELECT * FROM items")}
        items, _ = PW.read_chat(self.msgs(), lambda: False)
        TS.PATH = os.path.join(tempfile.mkdtemp(), "b.db")
        for it in items: TS.add_item(it["id"], it["source"], it["messages"], it["a"], it["b"], it["reader_a"], it["reader_b"], consent=True, stages=it["stages"])
        with TS.db() as c: again = {r["id"]: (r["messages"], r["a"], r["b"], r["stages"]) for r in c.execute("SELECT * FROM items")}
        self.assertEqual(again, stored)

    def test_stopping_cancels_a_reading(self):
        with self.assertRaises(I.Cancelled): PW.read_chat(self.msgs(), lambda: True)


class Start(unittest.TestCase):
    def run_main(self, **env):
        e = {k: v for k, v in os.environ.items() if not k.startswith("HERMIT_")}; e.update(HERMIT_DATA=tempfile.mkdtemp(), **env)
        return subprocess.run([sys.executable, os.path.join(HERE, "pull_worker.py"), "--once"], env=e, capture_output=True, text=True, timeout=60)

    def test_missing_settings(self):
        r = self.run_main(); self.assertEqual(r.returncode, 2); self.assertIn("HERMIT_MASTER_URL", r.stderr)
        r = self.run_main(HERMIT_MASTER_URL="https://m.example.org"); self.assertEqual(r.returncode, 2)

    def test_plain_http_is_only_for_this_computer(self):
        r = self.run_main(HERMIT_MASTER_URL="http://m.example.org", HERMIT_WORKER_KEY=KEY); self.assertEqual(r.returncode, 2); self.assertIn("https://", r.stderr)
        self.assertIsNone(PW.check_master_url("https://m.example.org")); self.assertIsNone(PW.check_master_url("http://127.0.0.1:8821")); self.assertIsNone(PW.check_master_url("http://localhost:8821"))
        self.assertIsNotNone(PW.check_master_url("m.example.org")); self.assertIsNotNone(PW.check_master_url("ftp://x"))

    def test_a_bad_interval(self):
        r = self.run_main(HERMIT_MASTER_URL="https://m.example.org", HERMIT_WORKER_KEY=KEY, HERMIT_PULL_EVERY="soon"); self.assertEqual(r.returncode, 2)

    def test_one_instance_at_a_time(self):
        p = os.path.join(tempfile.mkdtemp(), "x", "pull_worker.lock")
        a = PW.acquire_lock(p); self.assertIsNotNone(a)
        try:
            self.assertIsNone(PW.acquire_lock(p))                                # flock is per open file, so a second open in this process is refused too
            r = subprocess.run([sys.executable, "-c", f"import sys;sys.path.insert(0,{HERE!r});import pull_worker as P;print(P.acquire_lock({p!r}) is None)"], capture_output=True, text=True, timeout=60,
                               env={k: v for k, v in os.environ.items() if k != "HERMIT_DATA"} | {"HERMIT_DATA": tempfile.mkdtemp()})
            self.assertEqual(r.stdout.strip(), "True", r.stderr)
        finally: a.close()
        b = PW.acquire_lock(p); self.assertIsNotNone(b); b.close()

    def test_main_runs_once_against_a_fake_master_and_prints_counts_only(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeMaster); threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            FakeMaster.state.clear(); FakeMaster.state.update(calls=[], paths=[], queue=[], down=0, complete_status=200)
            fake = ThreadingHTTPServer(("127.0.0.1", 0), U.FakeEngine); threading.Thread(target=fake.serve_forever, daemon=True).start()
            r = self.run_main(HERMIT_MASTER_URL=f"http://127.0.0.1:{srv.server_address[1]}", HERMIT_WORKER_KEY=KEY, HERMIT_ENGINE_URL=f"http://127.0.0.1:{fake.server_address[1]}")
            self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("pull worker started", r.stdout); self.assertIn("pull worker stopped", r.stdout); self.assertNotIn(KEY, r.stdout + r.stderr)
            fake.shutdown()
        finally: srv.shutdown()


if __name__ == "__main__":
    unittest.main()
