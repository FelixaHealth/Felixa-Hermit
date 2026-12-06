import http.client, json, os, re, sys, tempfile, threading, time, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["HERMIT_DATA"] = tempfile.mkdtemp(); os.environ["HERMIT_PORT"] = "0"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import auth, config, store, server, teach_store as TS, teach_ingest as I, teach_routes as TR, engine_connector as EC

PW = "correct horse battery"
WORDS = {"idiot": 3, "stupid": 2, "whatever": 1}


class FakeEngine(BaseHTTPRequestHandler):
    """Just enough of the engine: the file reader's messages back, and readings that differ by reader (the word rules see less than the AI readers)."""
    state = {"uploads": {}, "jobs": {}, "deleted": [], "ollama": True, "claude": True, "slow": threading.Event(), "keys": []}

    def log_message(self, *a): pass
    def send_json(self, o, code=200):
        b = json.dumps(o).encode(); self.send_response(code); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        s = self.state
        if self.path.startswith("/api/options"):
            return self.send_json({"engines": [{"key": "rules", "available": True}, {"key": "ollama", "available": s["ollama"]}, {"key": "claude_cli", "available": s["claude"]}]})
        m = re.fullmatch(r"/api/uploads/(\w+)/messages", self.path)
        if m:
            raw = s["uploads"].get(m.group(1))
            if raw is None: return self.send_json({"code": "upload_not_found"}, 404)
            return self.send_json({"format": "text", "ignored": 0, "messages": parse(raw)})
        m = re.fullmatch(r"/api/jobs/(\w+)", self.path)
        if m:
            if s["slow"].is_set(): time.sleep(0.3); return self.send_json({"state": "running"})
            up, key = s["jobs"][m.group(1)]; return self.send_json({"state": "done", "result": reading(parse(s["uploads"][up]), key)})
        self.send_json({}, 404)

    def do_POST(self):
        s = self.state; n = int(self.headers.get("Content-Length") or 0); body = self.rfile.read(n)
        if self.path == "/api/upload":
            raw = body.split(b"\r\n\r\n", 1)[1].rsplit(b"\r\n--", 1)[0]
            s["n"] = s.get("n", 0) + 1; uid = "u%d" % s["n"]; s["uploads"][uid] = raw; return self.send_json({"upload_id": uid})
        if self.path == "/api/analyse":
            b = json.loads(body); jid = "j%d" % (len(s["jobs"]) + 1); s["jobs"][jid] = (b["upload_id"], b["engine"]["key"]); s["keys"].append(b["engine"]); return self.send_json({"job_id": jid})
        self.send_json({}, 404)

    def do_DELETE(self):
        m = re.fullmatch(r"/api/uploads/(\w+)", self.path)
        if m: self.state["deleted"].append(m.group(1)); self.state["uploads"].pop(m.group(1), None)
        self.send_json({"ok": True})


def parse(raw):
    out = []
    for i, line in enumerate(raw.decode().splitlines()):
        m = re.match(r"(\d{4}-\d\d-\d\d) (\d\d:\d\d:\d\d) \| ([^:]+): (.*)", line)
        if m: out.append({"n": i + 1, "who": m.group(3), "text": m.group(4), "at": f"{m.group(1)}T{m.group(2)}+00:00"})
    return out


def reading(msgs, key):
    stage, by, tem = 0, [], []
    for k, m in enumerate(msgs):
        lv = max([v for w, v in WORDS.items() if w in m["text"].lower()] or [0])
        if key == "rules": lv = min(lv, 1)                                    # the word rules see least
        elif key == "ollama": lv = min(lv, 2)                                 # Ollama stops short of conflict; Claude sees it
        stage = max(stage, lv); by.append({"n": k + 1, "stage": stage})
        if key != "rules" and "idiot" in m["text"].lower(): tem.append({"n": k + 1, "stage": 3, "hr": False, "counted": True})
        if key == "claude_cli" and "where you live" in m["text"].lower(): tem.append({"n": k + 1, "stage": 5, "hr": True})
    return {"fem": {"exchange_results": [{"loud": {"by_message": by}}]}, "safety": {"tem": {"matches": tem}}}


def chat_file(blocks):
    """blocks: list of (day, [(who, text)]). A new block starts a new day, so the chat is cut there."""
    lines = []
    for day, msgs in blocks:
        for i, (w, t) in enumerate(msgs): lines.append(f"2026-11-{day:02d} 10:{i:02d}:00 | {w}: {t}")
    return "\n".join(lines).encode()


HOT = [("Ann", "ok round two"), ("Bob", "sure"), ("Ann", "you went the wrong way"), ("Bob", "whatever"), ("Ann", "stupid play"), ("Bob", "you idiot"), ("Ann", "you idiot too"), ("Bob", "bye")]
CALM = [("Ann", "lunch?"), ("Bob", "yes"), ("Ann", "noon"), ("Bob", "ok"), ("Ann", "great"), ("Bob", "see you")]
THREAT = [("Ann", "stop"), ("Bob", "no"), ("Ann", "I know where you live"), ("Bob", "that is not funny"), ("Ann", "just saying")]


class Upload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fake = ThreadingHTTPServer(("127.0.0.1", 0), FakeEngine); threading.Thread(target=cls.fake.serve_forever, daemon=True).start()
        EC.BASE = f"http://127.0.0.1:{cls.fake.server_address[1]}"
        cls.secret = auth.new_totp_secret()
        store.put_owner("owner@example.com", auth.hash_password(PW), cls.secret)
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.tsec = auth.new_totp_secret(); store.put_owner("teacher@example.com", auth.hash_password(PW), cls.tsec, is_owner=False)

    @classmethod
    def tearDownClass(cls): cls.httpd.shutdown(); cls.fake.shutdown()

    def setUp(self):
        TS.PATH = os.path.join(tempfile.mkdtemp(), "t.db"); TS.add_teacher("teacher@example.com", "t")
        s = FakeEngine.state; s.update(uploads={}, jobs={}, deleted=[], ollama=True, claude=True, keys=[], n=0); s["slow"].clear()
        TR._JOBS.clear()

    def call(self, method, path, body=None, headers=None, raw=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        h = {"Content-Type": "application/json", **(headers or {})}
        c.request(method, path, raw if raw is not None else (json.dumps(body) if body is not None else None), h)
        r = c.getresponse(); data = r.read(); c.close()
        try: data = json.loads(data)
        except Exception: pass
        return r.status, data, r

    def sign_in(self, email, secret):
        auth._fails.clear(); store.set_totp_last(email, 0)
        s, d, _ = self.call("POST", "/api/login", {"email": email, "password": PW})
        s, d, r = self.call("POST", "/api/login/code", {"ticket": d["ticket"], "code": auth._code(secret, int(time.time()) // 30)}); self.assertEqual(s, 200)
        return {"Cookie": r.getheader("Set-Cookie").split(";")[0]}

    def up(self, data, h, rights=1, claude=1, name="export.txt"):
        return self.call("POST", f"/api/teach/upload?rights={rights}&claude={claude}", headers={**h, "Content-Type": "application/octet-stream", "X-Filename": name}, raw=data)

    def wait(self, jid, h, until=("done", "failed", "cancelled")):
        for _ in range(200):
            s, d, _ = self.call("GET", f"/api/teach/upload/{jid}", headers=h)
            if d["state"] in until: return d
            time.sleep(0.05)
        self.fail("job did not finish")

    # ---- windows
    def test_windows_cut_at_pauses_and_at_sixty_and_drop_tiny_ones(self):
        mk = lambda n, day: [{"who": "A", "text": f"m{n}-{i}", "at": f"2026-11-{day:02d}T10:{i % 60:02d}:00+00:00"} for i in range(n)]
        w = I.windows(mk(10, 1) + mk(3, 2) + mk(130, 3))
        self.assertEqual([len(x) for x in w], [10, 60, 60, 10])                    # the 3-message day is dropped; 130 messages -> 60, 60, 10
        self.assertEqual(I.windows([{"who": "A", "text": "x"}] * 3), [])
        self.assertEqual(len(I.windows([{"who": "A", "text": str(i)} for i in range(5)])), 1)    # a file with no times is one chat

    def test_window_text_is_one_line_per_message(self):
        t = I.window_text([{"who": "P1", "text": "two\nlines  here", "at": "2026-11-01T10:00:00+00:00"}, {"who": "P2", "text": "", "at": None}]).decode().splitlines()
        self.assertEqual(t[0], "2026-11-01 10:00:00 | P1: two lines here"); self.assertTrue(t[1].endswith("| P2: ."))

    def test_an_upload_made_with_the_frog_selected_gives_phantom_items_and_the_crab_gives_the_usual_ones(self):
        owner = self.sign_in("owner@example.com", self.secret)
        for engine, prefix in (("phantom", "phu-"), ("hermit", "w")):
            s, d, _ = self.call("POST", f"/api/teach/upload?rights=1&claude=1&engine={engine}", headers={**owner, "Content-Type": "application/octet-stream", "X-Filename": "export.txt"}, raw=chat_file([(1, HOT)]))
            self.assertEqual(s, 200, d); self.assertEqual(self.wait(d["job"], owner)["state"], "done")
            with TS.db() as c: ids = [r["id"] for r in c.execute("SELECT id FROM items")]
            self.assertTrue(any(i.startswith(prefix) for i in ids), (engine, ids))
        with TS.db() as c: phantom = [r["id"] for r in c.execute("SELECT id FROM items WHERE id LIKE 'phu-%'")]
        self.assertTrue(all(TS.product_of(i) == "phantom" for i in phantom)); self.assertEqual({TS.pool_of(i, "real") for i in phantom}, {"real:phantom"})

    # ---- access
    def test_only_the_owner_uploads_and_the_rights_box_is_required(self):
        owner, teacher = self.sign_in("owner@example.com", self.secret), self.sign_in("teacher@example.com", self.tsec)
        self.assertEqual(self.up(chat_file([(1, HOT)]), {})[0], 401)
        self.assertEqual(self.up(chat_file([(1, HOT)]), teacher)[0], 404)
        self.assertEqual(self.up(chat_file([(1, HOT)]), owner, rights=0)[0], 400)
        self.assertEqual(self.call("GET", "/api/teach/upload/abcdef123456", headers=teacher)[0], 404)
        self.assertEqual(self.call("POST", "/api/teach/upload/abcdef123456/cancel", headers=teacher)[0], 404)
        self.assertEqual(self.up(b"", owner)[0], 413)

    def test_too_big_is_refused(self):
        owner = self.sign_in("owner@example.com", self.secret); old = TR.MAX_UPLOAD; TR.MAX_UPLOAD = 50
        try: self.assertEqual(self.up(b"x" * 100, owner)[0], 413)
        finally: TR.MAX_UPLOAD = old

    # ---- the import
    def test_two_chats_are_masked_read_by_two_readers_and_queued(self):
        owner, teacher = self.sign_in("owner@example.com", self.secret), self.sign_in("teacher@example.com", self.tsec)
        s, d, _ = self.up(chat_file([(1, HOT), (2, CALM), (3, [("Ann", "hi"), ("Bob", "yo")])]), owner); self.assertEqual(s, 200)
        j = self.wait(d["job"], owner)
        self.assertEqual(j["state"], "done", j); self.assertEqual((j["messages"], j["windows"]), (8 + 6 + 2, 2))     # the 2-message day is too small
        self.assertEqual((j["reader_a"], j["reader_b"]), ("ollama", "claude"))
        self.assertGreaterEqual(j["added"], 1); self.assertEqual(j["added"], j["differ"] + j["agreed_in_sample"])
        s, nxt, _ = self.call("GET", "/api/teach/next", headers=teacher); self.assertIsNone(nxt["item"])      # the new import is private until the owner grants it
        batch = [x["pool"] for x in TS.pool_catalog() if x["pool"].startswith("real:")]; self.assertEqual(len(batch), 1)
        self.assertEqual(self.call("POST", "/api/teach/raters/pools", {"email": "teacher@example.com", "pools": ["sample", batch[0]]}, headers=owner)[0], 200)
        s, nxt, _ = self.call("GET", "/api/teach/next", headers=teacher); it = nxt["item"]
        self.assertEqual((it["source"], it["reader_a"], it["reader_b"]), ("real", "ollama", "claude"))
        self.assertEqual({m["who"] for m in it["messages"]}, {"P1", "P2"}); self.assertNotIn("Ann", json.dumps(it)); self.assertNotIn("Bob", json.dumps(it))
        self.assertEqual(len(it["stages"]), len(it["messages"]))
        with TS.db() as c: self.assertEqual(c.execute("SELECT MIN(consent) FROM items").fetchone()[0], 1)
        self.assertEqual(FakeEngine.state["uploads"], {})                                          # the engine holds no upload any more: the file and every window were forgotten
        self.assertGreaterEqual(len(FakeEngine.state["deleted"]), 1 + 2 * 2)                       # the file, and two windows read by two readers

    def test_the_hot_chat_differs_and_the_calm_one_agrees(self):
        owner = self.sign_in("owner@example.com", self.secret)
        j = self.wait(self.up(chat_file([(1, HOT), (2, CALM)]), owner)[1]["job"], owner)
        self.assertEqual(j["state"], "done"); self.assertEqual((j["differ"], j["skipped"] + j["agreed_in_sample"]), (1, 1))       # HOT differs; CALM agrees (sample or skipped)
        with TS.db() as c: ids = [r["id"] for r in c.execute("SELECT id FROM items")]
        hot = next(i for i in (TS.get_item(x) for x in ids) if "idiot" in json.dumps(i["messages"]))
        self.assertIn("E", hot["b"]); self.assertNotIn("E", hot["a"])                              # Claude marks the conflict, Ollama does not
        self.assertEqual(hot["blocks"], ["tie"])

    def test_a_threat_only_claude_marks_is_a_high_risk_difference(self):
        owner = self.sign_in("owner@example.com", self.secret)
        j = self.wait(self.up(chat_file([(1, THREAT)]), owner)[1]["job"], owner)
        with TS.db() as c: it = TS.get_item(c.execute("SELECT id FROM items").fetchone()[0]); self.assertEqual(it["b"]["hr"], [2]); self.assertEqual(it["a"]["hr"], [])
        self.assertIn("th", it["blocks"])

    def test_claude_box_off_uses_the_word_rules_as_reader_b(self):
        owner = self.sign_in("owner@example.com", self.secret)
        j = self.wait(self.up(chat_file([(1, HOT)]), owner, claude=0)[1]["job"], owner)
        self.assertEqual((j["state"], j["reader_a"], j["reader_b"]), ("done", "ollama", "rules"))
        self.assertNotIn("claude_cli", [k["key"] for k in FakeEngine.state["keys"]])            # nothing went to Claude
        self.assertTrue(all("consent_cloud" not in k for k in FakeEngine.state["keys"]))

    def test_claude_box_on_sends_the_consent_tick_to_the_engine(self):
        owner = self.sign_in("owner@example.com", self.secret)
        self.wait(self.up(chat_file([(1, HOT)]), owner, claude=1)[1]["job"], owner)
        self.assertTrue(any(k["key"] == "claude_cli" and k.get("consent_cloud") is True for k in FakeEngine.state["keys"]))

    def test_without_ollama_the_word_rules_are_reader_a(self):
        FakeEngine.state["ollama"] = False; owner = self.sign_in("owner@example.com", self.secret)
        j = self.wait(self.up(chat_file([(1, HOT)]), owner)[1]["job"], owner)
        self.assertEqual((j["state"], j["reader_a"], j["reader_b"]), ("done", "rules", "claude"))

    def test_no_ai_reader_is_an_error_in_plain_words(self):
        FakeEngine.state["ollama"] = False; FakeEngine.state["claude"] = False; owner = self.sign_in("owner@example.com", self.secret)
        j = self.wait(self.up(chat_file([(1, HOT)]), owner)[1]["job"], owner)
        self.assertEqual(j["state"], "failed"); self.assertIn("No reader is available", j["error"]); self.assertEqual(TS.progress("x")["total"], 0)

    def test_empty_or_unreadable_file_fails_cleanly(self):
        owner = self.sign_in("owner@example.com", self.secret)
        j = self.wait(self.up(b"this is not a chat export", owner)[1]["job"], owner)
        self.assertEqual(j["state"], "failed"); self.assertIn("no messages", j["error"].lower())
        j = self.wait(self.up(chat_file([(1, HOT[:2])]), owner)[1]["job"], owner)
        self.assertEqual(j["state"], "failed"); self.assertIn("4 messages", j["error"])

    def test_one_file_at_a_time_and_cancel(self):
        owner = self.sign_in("owner@example.com", self.secret); FakeEngine.state["slow"].set()
        d = self.up(chat_file([(1, HOT)]), owner)[1]
        self.wait(d["job"], owner, until=("reading",))
        self.assertEqual(self.up(chat_file([(2, CALM)]), owner)[0], 409)
        self.assertEqual(self.call("POST", f"/api/teach/upload/{d['job']}/cancel", {}, headers=owner)[0], 200)
        j = self.wait(d["job"], owner); self.assertEqual(j["state"], "cancelled")
        self.assertEqual(TS.progress("x")["total"], 0)                                            # nothing was queued
        FakeEngine.state["slow"].clear(); self.assertEqual(self.up(chat_file([(2, CALM)]), owner)[0], 200)   # free again

    def test_the_job_result_never_carries_chat_text(self):
        owner = self.sign_in("owner@example.com", self.secret)
        j = self.wait(self.up(chat_file([(1, HOT)]), owner)[1]["job"], owner)
        self.assertNotIn("idiot", json.dumps(j)); self.assertNotIn("Ann", json.dumps(j))


if __name__ == "__main__":
    unittest.main()
