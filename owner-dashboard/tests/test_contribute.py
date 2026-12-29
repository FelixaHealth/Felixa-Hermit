"""Chats contributed from the app, the mailout, rater invites and the rater agreement (docs/CONTRIBUTE_API.md). Fake engine, made-up chats, no network."""
import base64, hashlib, http.client, json, logging, os, re, socket, socketserver, sys, tempfile, threading, time, unittest
from http.server import ThreadingHTTPServer
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_teach_upload as U
from test_teach_upload import FakeEngine
import auth, config, store, server, contribute as C, mailout, teach_store as TS, teach_routes as TR, engine_connector as EC

PW = "correct horse battery"
ORIGIN = "http://127.0.0.1:8797"
EVIL = "https://evil.example.org"
TEXTS = [("Zelda Quill", "morning Barnaby, lunch today?"), ("Barnaby Finch", "yes Zelda, noon. mail me at barn.finch@example.com"), ("Zelda Quill", "you went the wrong way again Barnaby"),
         ("Barnaby Finch", "whatever, call me on +1 415 555 0134"), ("Zelda Quill", "stupid play, see https://example.com/x and @zq_quill"), ("Barnaby Finch", "you idiot Zelda"),
         ("Zelda Quill", "you idiot too"), ("Barnaby Finch", "bye")]


def chat(n=0, day=1):
    """A made-up chat. n changes one line so that two chats are not the same chat."""
    return [{"who": w, "text": t + (f" {n}" if i == 7 and n else ""), "at": f"2026-11-{day:02d}T10:{i:02d}:00+00:00"} for i, (w, t) in enumerate(TEXTS)]


class Logs(logging.Handler):
    def __init__(self): super().__init__(logging.DEBUG); self.lines = []
    def emit(self, r): self.lines.append(r.getMessage())


class Fake(socketserver.ThreadingTCPServer):
    """A tiny SMTP server: just enough protocol for smtplib (EHLO, AUTH PLAIN, MAIL, RCPT, DATA, QUIT). Keeps what it was sent."""
    allow_reuse_address = True; daemon_threads = True

    def __init__(self, auth_ok=("user", "s3cret-pass")):
        self.mails, self.logins, self.auth_ok = [], [], auth_ok
        super().__init__(("127.0.0.1", 0), FakeHandler)
        threading.Thread(target=self.serve_forever, daemon=True).start()


class FakeHandler(socketserver.StreamRequestHandler):
    def reply(self, s): self.wfile.write((s + "\r\n").encode()); self.wfile.flush()

    def handle(self):
        self.reply("220 fake ready"); data = None
        while True:
            line = self.rfile.readline()
            if not line: return
            cmd = line.decode(errors="replace").strip(); up = cmd.upper()
            if up.startswith("EHLO"): self.wfile.write(b"250-fake\r\n250 AUTH PLAIN\r\n"); self.wfile.flush()
            elif up.startswith("AUTH PLAIN"):
                _, user, pw = base64.b64decode(cmd.split()[2]).decode().split("\0"); self.server.logins.append((user, pw))
                self.reply("235 ok" if (user, pw) == self.server.auth_ok else "535 no")
            elif up.startswith(("MAIL", "RCPT")): self.reply("250 ok")
            elif up == "DATA":
                self.reply("354 go"); lines = []
                while True:
                    l = self.rfile.readline().decode(errors="replace")
                    if l.strip() == ".": break
                    lines.append(l.rstrip("\r\n"))
                self.server.mails.append("\n".join(lines)); self.reply("250 queued")
            elif up == "QUIT": self.reply("221 bye"); return
            else: self.reply("250 ok")


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fake = ThreadingHTTPServer(("127.0.0.1", 0), FakeEngine); threading.Thread(target=cls.fake.serve_forever, daemon=True).start()
        EC.BASE = f"http://127.0.0.1:{cls.fake.server_address[1]}"
        cls.secret, cls.tsec = auth.new_totp_secret(), auth.new_totp_secret()
        store.put_owner("owner@example.com", auth.hash_password(PW), cls.secret)
        store.put_owner("rater@example.com", auth.hash_password(PW), cls.tsec, is_owner=False)
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls): cls.httpd.shutdown(); cls.fake.shutdown()

    def setUp(self):
        self.keep = {k: getattr(config, k) for k in ("CONTRIBUTE", "SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASS", "SMTP_TLS", "CONTRIB_ORIGINS", "PUBLIC_URL", "MASTER_EMAIL", "MAIL_FROM", "MASTER_MAIL_FROM")}
        self.keep_c = {k: getattr(C, k) for k in ("SYNC_MAIL", "RETRY_DELAY", "BUSY_WAIT", "DAILY_CAP", "AGREEMENT_PATH")}
        config.CONTRIBUTE = True; config.SMTP_HOST = ""; config.CONTRIB_ORIGINS = {ORIGIN, "http://localhost:8797"}; config.PUBLIC_URL = "https://hermit.example.org"
        config.MASTER_EMAIL = "master@example.com"; config.MAIL_FROM = "master@example.com"; config.MASTER_MAIL_FROM = "master@example.com"
        C.SYNC_MAIL = True; C.RETRY_DELAY = 0; C.BUSY_WAIT = 0.05
        self.old_outbox = mailout.OUTBOX; mailout.OUTBOX = os.path.join(tempfile.mkdtemp(), "outbox")
        TS.PATH = os.path.join(tempfile.mkdtemp(), "t.db"); TS.add_teacher("rater@example.com", "t")
        s = FakeEngine.state; s.update(uploads={}, jobs={}, deleted=[], ollama=True, claude=True, keys=[], n=0); s["slow"].clear()
        TR._JOBS.clear(); C._HITS.clear(); C._CANCELLED.clear()
        self.logs = Logs(); logging.getLogger().addHandler(self.logs); self.old_level = logging.getLogger().level; logging.getLogger().setLevel(logging.DEBUG)

    def tearDown(self):
        self.wait_idle()
        logging.getLogger().removeHandler(self.logs); logging.getLogger().setLevel(self.old_level)
        for k, v in self.keep.items(): setattr(config, k, v)
        for k, v in self.keep_c.items(): setattr(C, k, v)
        mailout.OUTBOX = self.old_outbox; TR._JOBS.clear()

    def wait_idle(self, seconds=15):
        """The worker has nothing left to do."""
        end = time.time() + seconds
        while time.time() < end:
            w = C._WORKER
            if w is None or not w.is_alive(): return
            time.sleep(0.05)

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

    def owner(self): return self.sign_in("owner@example.com", self.secret)
    def rater(self): return self.sign_in("rater@example.com", self.tsec)

    def register(self, headers=None):
        t = C.terms()
        s, d, _ = self.call("POST", "/api/contribute/register", {"consent": True, "terms_version": t["version"], "terms_hash": t["hash"]}, headers=headers)
        self.assertEqual(s, 200, d); return d

    def bearer(self, reg): return {"Authorization": "Bearer " + reg["token"]}

    def share(self, reg, msgs=None, **kw):
        return self.call("POST", "/api/contribute/chat", {"messages": msgs if msgs is not None else chat(), "rights": True, **kw}, headers=self.bearer(reg))

    def inbox(self):
        with C._db() as c: return [dict(r) for r in c.execute("SELECT * FROM contrib_inbox ORDER BY created")]

    def wait_state(self, state="done", n=1):
        end = time.time() + 20
        while time.time() < end:
            rows = self.inbox()
            if len(rows) >= n and all(r["state"] == state for r in rows): return rows
            time.sleep(0.05)
        self.fail(f"inbox did not reach {state}: {[r['state'] for r in self.inbox()]}")

    def items(self):
        with TS.db() as c: return [dict(r) for r in c.execute("SELECT * FROM items WHERE id LIKE 'app-%'")]


class Terms(Base):
    def test_terms_have_a_version_and_a_hash_and_no_draft_comment(self):
        s, d, r = self.call("GET", "/api/contribute/terms"); self.assertEqual(s, 200)
        self.assertEqual(d["version"], "2026-12-29-1")
        self.assertEqual(d["hash"], hashlib.sha256((d["version"] + "\n" + d["text"]).encode()).hexdigest())
        self.assertNotIn("DRAFT", d["text"]); self.assertNotIn("<!--", d["text"]); self.assertNotIn("version:", d["text"])
        raw = open(C.TERMS_PATH, encoding="utf-8").read()
        self.assertTrue(raw.startswith("<!-- DRAFT: have a lawyer check this text before launch (North America) -->"))      # the comment is in the file, never served or hashed
        for must in ("P1, P2", "pseudonymisation, not anonymisation", "cannot be un-trained", "children", "right to share", "master's own computer", "Stop sharing and delete what I shared"):
            self.assertIn(must, d["text"])

    def test_a_changed_text_gives_a_new_hash(self):
        a = C.terms(); old = C.TERMS_PATH
        p = os.path.join(tempfile.mkdtemp(), "t.md"); open(p, "w").write(open(old).read().replace("Help improve Hermit", "Help make Hermit better"))
        C.TERMS_PATH = p
        try: self.assertNotEqual(C.terms()["hash"], a["hash"])
        finally: C.TERMS_PATH = old

    def test_a_terms_file_without_a_version_line_is_refused(self):
        p = os.path.join(tempfile.mkdtemp(), "t.md"); open(p, "w").write("<!-- c -->\nno version here\n"); old = C.TERMS_PATH; C.TERMS_PATH = p
        try:
            with self.assertRaises(RuntimeError): C.terms()
        finally: C.TERMS_PATH = old


class Register(Base):
    def test_the_sharing_notices_to_master_are_branded(self):
        sent, real = [], mailout.send
        mailout.send = lambda to, subject, body, kind="notice", html=None: sent.append((subject, html)) or "ok"
        try:
            reg = self.register(); self.call("POST", "/api/contribute/revoke", {}, headers=self.bearer(reg))
        finally:
            mailout.send = real
        (s1, h1), (s2, h2) = sent[-2:]
        self.assertIn("agreed to share", s1); self.assertIn("stopped sharing", s2)
        for h in (h1, h2): self.assertIn(reg["install_id"], h); self.assertIn("/teach.html", h); self.assertIn("no personal data", h)

    def test_register_gives_an_id_and_a_token_and_keeps_only_the_hash(self):
        d = self.register()
        self.assertRegex(d["install_id"], r"^INS-[A-Z0-9]{6}$"); self.assertEqual(len(d["token"]), 43)
        with C._db() as c:
            row = dict(c.execute("SELECT * FROM contrib_installs").fetchone()); log = [dict(r) for r in c.execute("SELECT * FROM contrib_consents")]
        self.assertEqual(row["token_hash"], hashlib.sha256(d["token"].encode()).hexdigest()); self.assertNotIn(d["token"], json.dumps(row))
        self.assertEqual([(x["install_id"], x["action"], x["version"]) for x in log], [(d["install_id"], "give", "2026-12-29-1")])
        self.assertEqual(log[0]["hash"], C.terms()["hash"])

    def test_the_master_is_told_by_mail_with_no_personal_data(self):
        d = self.register(); box = mailout.list_outbox()
        self.assertEqual(len(box), 1); m = box[0]
        self.assertEqual((m["to"], m["kind"], m["status"]), ("master@example.com", "contribute.register", "outbox"))
        self.assertIn(d["install_id"], m["body"]); self.assertIn("2026-12-29-1", m["body"]); self.assertNotIn(d["token"], m["body"]); self.assertNotIn("127.0.0.1", m["body"])

    def test_consent_must_be_exactly_true(self):
        t = C.terms()
        for bad in (False, "true", 1, None):
            s, d, _ = self.call("POST", "/api/contribute/register", {"consent": bad, "terms_version": t["version"], "terms_hash": t["hash"]}); self.assertEqual(s, 400, bad)
        s, d, _ = self.call("POST", "/api/contribute/register", {"terms_version": t["version"], "terms_hash": t["hash"]}); self.assertEqual(s, 400)
        self.assertEqual(self.call("POST", "/api/contribute/register", raw="{not json")[0], 400)
        self.assertEqual(self.call("POST", "/api/contribute/register", raw=b"{}", headers={"Content-Type": "text/plain"})[0], 400)
        with C._db() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM contrib_installs").fetchone()[0], 0)

    def test_stale_terms_are_a_409(self):
        t = C.terms()
        self.assertEqual(self.call("POST", "/api/contribute/register", {"consent": True, "terms_version": "2020-01-01-1", "terms_hash": t["hash"]})[0], 409)
        self.assertEqual(self.call("POST", "/api/contribute/register", {"consent": True, "terms_version": t["version"], "terms_hash": "0" * 64})[0], 409)
        self.assertEqual(self.call("POST", "/api/contribute/register", {"consent": True})[0], 409)
        with C._db() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM contrib_installs").fetchone()[0], 0)

    def test_ten_an_hour_per_address_and_the_address_is_not_kept(self):
        a = {"CF-Connecting-IP": "203.0.113.7"}
        for _ in range(10): self.register(headers=a)
        t = C.terms()
        s, d, _ = self.call("POST", "/api/contribute/register", {"consent": True, "terms_version": t["version"], "terms_hash": t["hash"]}, headers=a); self.assertEqual(s, 429)
        self.register(headers={"CF-Connecting-IP": "203.0.113.8"})                                          # another address is not limited
        with C._db() as c: dump = json.dumps([dict(r) for tb in ("contrib_installs", "contrib_consents", "contrib_inbox") for r in c.execute(f"SELECT * FROM {tb}")])
        self.assertNotIn("203.0.113", dump); self.assertTrue(all(len(k) == 64 for k in C._HITS)); self.assertFalse(any("203.0.113" in k for k in C._HITS))
        self.assertFalse(any("203.0.113" in l for l in self.logs.lines if "contribute" in l))

    def test_the_consent_log_is_append_only(self):
        self.register()
        with C._db() as c:
            with self.assertRaises(Exception): c.execute("UPDATE contrib_consents SET action='revoke'")
        with C._db() as c:
            with self.assertRaises(Exception): c.execute("DELETE FROM contrib_consents")


class Status(Base):
    def test_status_numbers_and_401s(self):
        reg = self.register(); self.assertEqual(self.call("GET", "/api/contribute/status")[0], 401)
        self.assertEqual(self.call("GET", "/api/contribute/status", headers={"Authorization": "Bearer " + "x" * 43})[0], 401)
        self.assertEqual(self.call("GET", "/api/contribute/status", headers={"Authorization": reg["token"]})[0], 401)           # not a Bearer header
        s, d, _ = self.call("GET", "/api/contribute/status", headers=self.bearer(reg)); self.assertEqual(s, 200)
        self.assertEqual(d, {"install_id": reg["install_id"], "consented": True, "revoked": False, "shared_chats": 0, "shared_windows": 0, "terms_version": "2026-12-29-1", "needs_reconsent": False})
        s, c, _ = self.share(reg); self.assertEqual(s, 202); self.wait_state()
        d = self.call("GET", "/api/contribute/status", headers=self.bearer(reg))[1]
        self.assertEqual(d["shared_chats"], 1); self.assertGreaterEqual(d["shared_windows"], 1)

    def test_a_new_terms_version_asks_again(self):
        reg = self.register(); old = C.TERMS_PATH
        p = os.path.join(tempfile.mkdtemp(), "t.md"); open(p, "w").write(open(old).read().replace("2026-12-29-1", "2027-01-05-1")); C.TERMS_PATH = p
        try: self.assertTrue(self.call("GET", "/api/contribute/status", headers=self.bearer(reg))[1]["needs_reconsent"])
        finally: C.TERMS_PATH = old


class Chat(Base):
    def setUp(self):
        super().setUp(); self.keep_worker = C.start_worker

    def tearDown(self):
        C.start_worker = self.keep_worker; super().tearDown()

    def test_a_chat_is_not_taken_under_sharing_terms_the_person_never_saw(self):
        reg = self.register(); old = C.TERMS_PATH
        p = os.path.join(tempfile.mkdtemp(), "t.md"); open(p, "w").write(open(old).read().replace("2026-12-29-1", "2027-01-05-1")); C.TERMS_PATH = p
        try: status, data, _ = self.share(reg)
        finally: C.TERMS_PATH = old
        self.assertEqual(status, 409); self.assertIn("Sharing for training", data["error"])

    def test_a_chat_is_accepted_and_stored_with_names_and_contacts_replaced(self):
        C.start_worker = lambda: None                                     # look at the inbox before the worker takes it
        reg = self.register(); s, d, _ = self.share(reg)
        self.assertEqual(s, 202); self.assertTrue(d["accepted"]); self.assertEqual(d["position"], 1); self.assertRegex(d["chat_id"], r"^[0-9a-f]{16}$")
        row = self.inbox()[0]; text = row["messages"]
        for gone in ("Zelda", "Barnaby", "Quill", "Finch", "barn.finch", "example.com", "555 0134", "zq_quill"): self.assertNotIn(gone, text)
        msgs = json.loads(text); self.assertEqual({m["who"] for m in msgs}, {"P1", "P2"}); self.assertEqual(len(msgs), 8)
        self.assertIn("[email]", text); self.assertIn("[phone]", text); self.assertIn("[link]", text); self.assertIn("[handle]", text)
        self.assertEqual(msgs[0]["at"], "2026-11-01T10:00:00+00:00")        # times are kept for cutting windows
        self.assertEqual((row["state"], row["install_id"]), ("pending", reg["install_id"]))

    def test_names_never_reach_the_logs_or_the_outbox_notice(self):
        reg = self.register(); self.share(reg); self.wait_state()
        blob = "\n".join(self.logs.lines) + json.dumps(mailout.list_outbox())
        for gone in ("Zelda", "Barnaby", "Quill", "Finch", "barn.finch", "morning", "lunch", "idiot", "555 0134"): self.assertNotIn(gone, blob)
        self.assertTrue(any("contribute chat accepted" in l for l in self.logs.lines))

    def test_the_same_chat_twice_is_a_duplicate(self):
        C.start_worker = lambda: None
        reg = self.register(); self.assertEqual(self.share(reg)[0], 202)
        s, d, _ = self.share(reg); self.assertEqual((s, d), (200, {"accepted": True, "duplicate": True}))
        self.assertEqual(self.share(reg, chat(1))[0], 202)                                                    # a changed chat is a new chat

    def test_limits(self):
        C.start_worker = lambda: None
        reg = self.register(); ok = lambda m, **kw: self.share(reg, m, **kw)[0]
        self.assertEqual(ok(chat(), rights=False), 400); self.assertEqual(ok(chat(), rights="yes"), 400)
        s, _, _ = self.call("POST", "/api/contribute/chat", {"messages": chat()}, headers=self.bearer(reg)); self.assertEqual(s, 400)         # no rights box
        self.assertEqual(ok(chat()[:3]), 400)                                                                    # 4 messages at least
        self.assertEqual(ok(chat()[:4]), 202)
        self.assertEqual(ok([{"who": "A", "text": "x" * 4001, "at": None}] * 4), 400)
        self.assertEqual(ok([{"who": "A", "text": "x" * 4000, "at": None}] * 4), 202)
        self.assertEqual(ok([{"who": "A", "text": 5}] * 4), 400); self.assertEqual(ok([{"who": "A"}] * 4), 400); self.assertEqual(ok("no"), 400)
        self.assertEqual(ok([{"who": "A", "text": f"m{i}", "at": None} for i in range(20001)]), 400)             # 20000 at most
        self.assertEqual(ok([{"who": "A", "text": f"m{i}", "at": None} for i in range(20000)]), 202)
        self.assertEqual(self.call("POST", "/api/contribute/chat", raw=b"{}", headers={**self.bearer(reg), "Content-Type": "text/plain"})[0], 400)
        big = json.dumps({"rights": True, "messages": [{"who": "A", "text": "y" * 4000, "at": None}] * 1400})      # more than 5 MB
        self.assertGreater(len(big), 5 * 1024 * 1024)
        self.assertEqual(self.call("POST", "/api/contribute/chat", raw=big, headers=self.bearer(reg))[0], 413)

    def test_twenty_chats_a_day_then_429_and_a_new_day_starts_again(self):
        C.start_worker = lambda: None
        reg = self.register()
        for i in range(20): self.assertEqual(self.share(reg, chat(i + 1))[0], 202, i)
        s, d, _ = self.share(reg, chat(99)); self.assertEqual(s, 429); self.assertIn("20", d["error"])
        self.assertEqual(self.share(reg, chat(1))[1], {"accepted": True, "duplicate": True})                      # a duplicate costs nothing
        with C._db() as c: c.execute("UPDATE contrib_installs SET day='2020-01-01'")
        self.assertEqual(self.share(reg, chat(99))[0], 202)

    def test_401_without_a_token_and_after_revoke(self):
        C.start_worker = lambda: None
        reg = self.register()
        self.assertEqual(self.call("POST", "/api/contribute/chat", {"messages": chat(), "rights": True})[0], 401)
        self.assertEqual(self.share({"token": "z" * 43})[0], 401)
        self.assertEqual(self.share(reg)[0], 202)
        self.assertEqual(self.call("POST", "/api/contribute/revoke", {}, headers=self.bearer(reg))[0], 200)
        self.assertEqual(self.share(reg, chat(2))[0], 401); self.assertEqual(self.call("GET", "/api/contribute/status", headers=self.bearer(reg))[0], 401)
        self.assertEqual(self.call("POST", "/api/contribute/revoke", {}, headers=self.bearer(reg))[0], 401)

    def test_a_chat_is_a_post_and_unknown_routes_are_404(self):
        reg = self.register()
        self.assertEqual(self.call("GET", "/api/contribute/chat", headers=self.bearer(reg))[0], 404)
        self.assertEqual(self.call("POST", "/api/contribute/nothing", {})[0], 404)


class Worker(Base):
    def setUp(self):
        super().setUp(); C.RETRY_MAX = 3

    def test_an_inbox_chat_becomes_windows_in_pool_real_app_with_the_claude_box_off(self):
        reg = self.register(); self.assertEqual(self.share(reg)[0], 202)
        row = self.wait_state()[0]; self.assertEqual(row["messages"], "[]")                          # the chat text is not kept once it has been read
        its = self.items(); self.assertGreaterEqual(len(its), 1)
        self.assertEqual({(i["source"], i["consent"], i["reader_a"], i["reader_b"]) for i in its}, {("real", 1, "ollama", "rules")})
        self.assertTrue(all(re.fullmatch(r"app-[0-9a-f]{24}", i["id"]) for i in its)); self.assertEqual({TS.pool_of(i["id"], i["source"]) for i in its}, {"real:app"})
        pools = {p["pool"]: p for p in TS.pool_catalog()}; self.assertEqual(pools["real:app"]["chats"], len(its)); self.assertTrue(TS.valid_pool("real:app"))
        self.assertTrue(all(k["key"] in ("ollama", "rules") and "consent_cloud" not in k for k in FakeEngine.state["keys"]))        # nothing went to Claude
        with C._db() as c: self.assertEqual({r[0] for r in c.execute("SELECT item_id FROM contrib_items WHERE install_id=?", (reg["install_id"],))}, {i["id"] for i in its})
        blob = json.dumps(its)
        for gone in ("Zelda", "Barnaby", "barn.finch", "555 0134"): self.assertNotIn(gone, blob)
        self.assertEqual(FakeEngine.state["uploads"], {})

    def test_with_the_claude_switch_on_an_agreed_chat_is_read_by_hermit_and_claude(self):
        keep = EC._claude_login_on; EC._claude_login_on = lambda: True
        try:
            self.assertEqual(self.share(self.register())[0], 202)
            self.assertEqual(self.inbox()[0]["claude"], 1)
            self.wait_state()
            self.assertEqual({(i["reader_a"], i["reader_b"]) for i in self.items()}, {("ollama", "claude")})
        finally: EC._claude_login_on = keep

    def test_a_claude_chat_waits_for_a_worker_that_can_read_with_both(self):
        keep = (EC._claude_login_on, C.start_worker); EC._claude_login_on = lambda: True; C.start_worker = lambda: None
        try:
            self.share(self.register())
            self.assertEqual(C.lease(1), [])                                   # not lost and not read by one reader only
            self.assertEqual([r["state"] for r in self.inbox()], ["pending"])
            (got,) = C.lease(1, both=True); self.assertIs(got["claude"], True)
        finally: EC._claude_login_on, C.start_worker = keep

    def test_a_chat_shared_before_claude_was_named_is_never_sent_to_claude(self):
        keep = (EC._claude_login_on, C.start_worker); EC._claude_login_on = lambda: True; C.start_worker = lambda: None
        try:
            self.share(self.register())
            with C._db() as c: c.execute("UPDATE contrib_inbox SET claude=0")          # the row of a chat accepted under the earlier agreement
            (got,) = C.lease(1, both=True); self.assertIs(got["claude"], False)
        finally: EC._claude_login_on, C.start_worker = keep

    def test_real_app_is_listed_while_contributions_are_on_and_not_before(self):
        self.assertIn("real:app", [p["pool"] for p in TS.pool_catalog()])
        config.CONTRIBUTE = False
        self.assertNotIn("real:app", [p["pool"] for p in TS.pool_catalog()]); self.assertFalse(TS.valid_pool("real:app"))

    def test_the_owner_can_grant_the_pool_and_a_rater_then_sees_the_chat(self):
        reg = self.register(); self.share(reg); self.wait_state()
        o, r = self.owner(), self.rater(); self.call("POST", "/api/teach/agree", {"accept": True}, headers=r)
        self.assertIsNone(self.call("GET", "/api/teach/next", headers=r)[1]["item"])
        s, d, _ = self.call("POST", "/api/teach/raters/pools", {"email": "rater@example.com", "pools": ["sample", "real:app"]}, headers=o); self.assertEqual(s, 200, d)
        it = self.call("GET", "/api/teach/next", headers=r)[1]["item"]; self.assertTrue(it["id"].startswith("app-")); self.assertEqual({m["who"] for m in it["messages"]}, {"P1", "P2"})

    def test_it_waits_while_an_import_is_running(self):
        TR._JOBS["busy"] = {"state": "reading"}
        reg = self.register(); self.share(reg); time.sleep(0.6)
        self.assertNotEqual(self.inbox()[0]["state"], "done"); self.assertEqual(self.items(), [])
        TR._JOBS.pop("busy"); self.wait_state()
        self.assertGreaterEqual(len(self.items()), 1)

    def test_an_owner_upload_is_refused_while_the_worker_reads(self):
        FakeEngine.state["slow"].set()
        reg = self.register(); self.share(reg)
        end = time.time() + 5
        while time.time() < end and not any(j.get("source") == "contribute" for j in TR._JOBS.values()): time.sleep(0.02)
        o = self.owner(); s, d, _ = self.call("POST", "/api/teach/upload?rights=1&claude=0", headers={**o, "Content-Type": "application/octet-stream"}, raw=U.chat_file([(1, U.HOT)]))
        self.assertEqual(s, 409); FakeEngine.state["slow"].clear(); self.wait_state()

    def test_a_chat_the_engine_cannot_read_is_tried_again_and_the_worker_survives(self):
        FakeEngine.state["ollama"] = False; C.RETRY_DELAY = 1                 # no AI reader: the word rules alone teach nothing
        reg = self.register(); self.share(reg)
        end = time.time() + 10
        while time.time() < end and self.inbox()[0]["attempts"] < 1: time.sleep(0.05)
        self.assertGreaterEqual(self.inbox()[0]["attempts"], 1); self.assertEqual(self.inbox()[0]["state"], "pending"); self.assertNotEqual(self.inbox()[0]["messages"], "[]")
        FakeEngine.state["ollama"] = True
        self.wait_state(); self.assertGreaterEqual(len(self.items()), 1)

    def test_a_chat_that_keeps_failing_ends_as_failed_and_drops_its_text(self):
        FakeEngine.state["ollama"] = False; C.RETRY_MAX = 2
        reg = self.register(); self.share(reg); row = self.wait_state("failed")[0]
        self.assertEqual((row["attempts"], row["messages"]), (2, "[]")); self.assertEqual(self.items(), [])
        self.assertFalse(any("Zelda" in l for l in self.logs.lines))

    def test_a_chat_with_no_window_fails_at_once(self):
        spread = [{"who": "A" if i % 2 else "B", "text": f"line {i}", "at": f"2026-11-{i + 1:02d}T10:00:00+00:00"} for i in range(4)]      # a day apart: no window of 4
        reg = self.register(); self.share(reg, spread); row = self.wait_state("failed")[0]; self.assertEqual(row["attempts"], 1)

    def test_chats_are_taken_one_at_a_time_in_order(self):
        reg = self.register()
        for i in range(3): self.share(reg, chat(i + 1, day=i + 1))
        self.wait_state(n=3); self.assertEqual([r["state"] for r in self.inbox()], ["done"] * 3)

    def test_boot_puts_a_half_read_chat_back_and_starts_the_worker(self):
        reg = self.register(); C.start_worker, keep = (lambda: None), C.start_worker
        try: self.share(reg)
        finally: C.start_worker = keep
        with C._db() as c: c.execute("UPDATE contrib_inbox SET state='working'")
        C.resume(); self.wait_state(); self.assertGreaterEqual(len(self.items()), 1)

    def test_a_chat_sent_by_two_installs_is_one_set_of_windows_and_stays_until_both_revoke(self):
        a, b = self.register(), self.register(); self.share(a); self.wait_state(n=1); n = len(self.items())
        self.share(b); self.wait_state(n=2); self.assertEqual(len(self.items()), n)
        with C._db() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM contrib_items WHERE install_id=?", (b["install_id"],)).fetchone()[0], n)
        self.assertEqual(self.call("POST", "/api/contribute/revoke", {}, headers=self.bearer(a))[1], {"revoked": True, "inbox_deleted": 0, "items_deleted": 0})
        self.assertEqual(len(self.items()), n)
        self.assertEqual(self.call("POST", "/api/contribute/revoke", {}, headers=self.bearer(b))[1]["items_deleted"], n); self.assertEqual(self.items(), [])


class PhantomShare(Base):
    """The Training Lab is shared by both apps: a chat shared from Phantom lands in the Phantom queue (ids phn-), one from Hermit in the Hermit queue (ids app-), and the
    judgements a rater adds in Play for a Phantom chat are kept for both engines."""
    def setUp(self):
        super().setUp(); C.RETRY_MAX = 3

    def register_as(self, product):
        t = C.terms(product)
        s, d, _ = self.call("POST", "/api/contribute/register", {"consent": True, "terms_version": t["version"], "terms_hash": t["hash"], "product": product})
        self.assertEqual(s, 200, d); return d

    def ids(self, prefix):
        with TS.db() as c: return [r["id"] for r in c.execute("SELECT id FROM items WHERE id LIKE ?", (prefix + "%",))]

    def rater_with_pools(self, pools):
        o, r = self.owner(), self.rater(); self.call("POST", "/api/teach/agree", {"accept": True}, headers=r)
        s, d, _ = self.call("POST", "/api/teach/raters/pools", {"email": "rater@example.com", "pools": pools}, headers=o); self.assertEqual(s, 200, d)
        return o, r

    def test_the_phantom_pool_is_listed_with_contributions_on_and_not_before(self):
        self.assertIn("real:phantom", [p["pool"] for p in TS.pool_catalog()])
        config.CONTRIBUTE = False
        self.assertNotIn("real:phantom", [p["pool"] for p in TS.pool_catalog()]); self.assertFalse(TS.valid_pool("real:phantom"))

    def test_a_chat_shared_from_phantom_is_a_phantom_item_in_the_phantom_pool(self):
        reg = self.register_as("phantom"); self.assertEqual(self.share(reg)[0], 202); self.wait_state()
        ph = self.ids("phn-"); self.assertGreaterEqual(len(ph), 1); self.assertEqual(self.ids("app-"), [])
        self.assertTrue(all(re.fullmatch(r"phn-[0-9a-f]{24}", i) for i in ph))
        self.assertEqual({TS.pool_of(i, "real") for i in ph}, {"real:phantom"}); self.assertEqual({TS.product_of(i) for i in ph}, {"phantom"})
        with C._db() as c: self.assertEqual({r[0] for r in c.execute("SELECT item_id FROM contrib_items WHERE install_id=?", (reg["install_id"],))}, set(ph))

    def test_a_chat_shared_from_hermit_stays_in_the_hermit_pool(self):
        reg = self.register(); self.share(reg); self.wait_state()
        self.assertEqual(self.ids("phn-"), []); self.assertGreaterEqual(len(self.ids("app-")), 1)

    def test_each_engine_queue_shows_only_its_own_chats(self):
        self.share(self.register_as("phantom")); self.wait_state()
        o, r = self.rater_with_pools(["sample", "real:app", "real:phantom"])
        ph = self.call("GET", "/api/teach/next?engine=phantom", headers=r)[1]["item"]
        self.assertTrue(ph["id"].startswith("phn-")); self.assertEqual(ph["product"], "phantom")
        self.assertIsNone(self.call("GET", "/api/teach/next?engine=hermit", headers=r)[1]["item"])
        self.assertGreater(len(self.call("GET", "/api/teach/list?engine=phantom", headers=r)[1]["items"]), 0)
        self.assertEqual(self.call("GET", "/api/teach/list?engine=hermit", headers=r)[1]["items"], [])

    def test_a_rater_without_the_phantom_pool_does_not_see_the_phantom_chat(self):
        self.share(self.register_as("phantom")); self.wait_state()
        o, r = self.rater_with_pools(["sample", "real:app"])
        self.assertIsNone(self.call("GET", "/api/teach/next?engine=phantom", headers=r)[1]["item"])

    def test_the_three_shared_judgements_are_saved_and_can_be_undone(self):
        self.share(self.register_as("phantom")); self.wait_state()
        o, r = self.rater_with_pools(["sample", "real:phantom"])
        it = self.call("GET", "/api/teach/next?engine=phantom", headers=r)[1]["item"]
        tracks = {"empathy": [1], "conflict": [], "passive": [2]}
        s, d, _ = self.call("POST", "/api/teach/tracks?engine=phantom", {"item": it["id"], "tracks": tracks, "ms": 5}, headers=r); self.assertEqual(s, 200, d)
        with TS.db() as c: rows = c.execute("SELECT * FROM track_answers WHERE item_id=?", (it["id"],)).fetchall()
        self.assertEqual(len(rows), 1)                                                                                                       # one row for the rater: the three judgements together
        self.assertEqual(set(json.loads(rows[0][2])), {"empathy", "conflict", "passive"})
        s, d, _ = self.call("POST", "/api/teach/tracks/undo?engine=phantom", {"item": it["id"]}, headers=r); self.assertEqual(s, 200, d)
        with TS.db() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM track_answers WHERE item_id=?", (it["id"],)).fetchone()[0], 0)

    def test_revoking_deletes_a_phantom_chat_and_its_judgements_as_for_hermit(self):
        reg = self.register_as("phantom"); self.share(reg); self.wait_state()
        o, r = self.rater_with_pools(["sample", "real:phantom"])
        it = self.call("GET", "/api/teach/next?engine=phantom", headers=r)[1]["item"]
        self.call("POST", "/api/teach/tracks?engine=phantom", {"item": it["id"], "tracks": {"empathy": [1], "conflict": [], "passive": []}, "ms": 5}, headers=r)
        self.assertEqual(self.call("POST", "/api/contribute/revoke", {}, headers=self.bearer(reg))[0], 200)
        self.assertEqual(self.ids("phn-"), [])
        with TS.db() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM track_answers WHERE item_id=?", (it["id"],)).fetchone()[0], 0)


class Revoke(Base):
    def test_revoke_deletes_waiting_chats_windows_and_the_answers_given_to_them(self):
        reg = self.register(); self.share(reg); self.wait_state(); its = self.items(); self.assertGreaterEqual(len(its), 1)
        TS.add_item("practice1", "sample", [{"who": "A", "text": "hi"}, {"who": "B", "text": "yo"}], {}, {})
        a = {"T": 0, "I": 1, "E": 2, "tox": [], "hr": []}
        for it in its:
            for blk in ("tie", "th"): TS.save_answer(it["id"], blk, "rater@example.com", "a", ms=500)
            with TS.db() as c:
                c.execute("INSERT OR IGNORE INTO skips VALUES(?,?,?)", (it["id"], "rater@example.com", 1)); c.execute("INSERT OR IGNORE INTO pattern_answers VALUES(?,?,?,?,?)", (it["id"], "rater@example.com", "[]", 1, 1))
        TS.save_answer("practice1", "tie", "rater@example.com", "a", ms=500)
        s, d, _ = self.call("POST", "/api/contribute/revoke", {}, headers=self.bearer(reg))
        self.assertEqual((s, d), (200, {"revoked": True, "inbox_deleted": 0, "items_deleted": len(its)}))
        with TS.db() as c:
            ids = tuple(i["id"] for i in its); q = ",".join("?" * len(ids))
            for tb, col in (("items", "id"), ("answers", "item_id"), ("skips", "item_id"), ("pattern_answers", "item_id")): self.assertEqual(c.execute(f"SELECT COUNT(*) FROM {tb} WHERE {col} IN ({q})", ids).fetchone()[0], 0, tb)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM answers WHERE item_id='practice1'").fetchone()[0], 1)         # nothing else was touched
            self.assertEqual(c.execute("SELECT COUNT(*) FROM items WHERE id='practice1'").fetchone()[0], 1)
        with C._db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM contrib_items").fetchone()[0], 0); self.assertEqual(c.execute("SELECT COUNT(*) FROM contrib_inbox").fetchone()[0], 0)
            self.assertEqual([(r["action"]) for r in c.execute("SELECT action FROM contrib_consents ORDER BY id")], ["give", "revoke"])
            self.assertIsNotNone(c.execute("SELECT revoked_at FROM contrib_installs").fetchone()[0])
        notes = [m for m in mailout.list_outbox() if m["kind"] == "contribute.revoke"]
        self.assertEqual(len(notes), 1); self.assertIn(reg["install_id"], notes[0]["body"]); self.assertIn(str(len(its)), notes[0]["body"]); self.assertNotIn(reg["token"], notes[0]["body"])
        self.assertTrue(any(r["action"] == "contribute.revoke" for r in self._audit()))

    def _audit(self):
        with store.db() as c: return [dict(r) for r in c.execute("SELECT * FROM audit")]

    def test_revoke_counts_the_chats_still_waiting(self):
        keep, C.start_worker = C.start_worker, (lambda: None)
        try:
            reg = self.register(); self.share(reg); self.share(reg, chat(2))
            s, d, _ = self.call("POST", "/api/contribute/revoke", {}, headers=self.bearer(reg)); self.assertEqual(d, {"revoked": True, "inbox_deleted": 2, "items_deleted": 0})
            self.assertEqual(self.inbox(), [])
        finally: C.start_worker = keep

    def test_a_window_stored_after_the_revoke_is_removed_again(self):
        reg = self.register()
        TS.add_item("app-" + "a" * 24, "real", [{"who": "P1", "text": "hello there"}, {"who": "P2", "text": "hi"}], {}, {}, consent=True)
        self.call("POST", "/api/contribute/revoke", {}, headers=self.bearer(reg))
        C._link(reg["install_id"], "app-" + "a" * 24); self.assertEqual(self.items(), [])
        with C._db() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM contrib_items").fetchone()[0], 0)

    def test_revoking_while_a_chat_is_being_read_stops_it_and_leaves_nothing(self):
        FakeEngine.state["slow"].set()
        reg = self.register(); self.share(reg)
        end = time.time() + 5
        while time.time() < end and not any(j.get("source") == "contribute" for j in TR._JOBS.values()): time.sleep(0.02)
        self.assertEqual(self.call("POST", "/api/contribute/revoke", {}, headers=self.bearer(reg))[0], 200)
        FakeEngine.state["slow"].clear(); self.wait_idle()
        self.assertEqual(self.items(), []); self.assertEqual(self.inbox(), [])


class Cors(Base):
    def test_an_allowed_origin_is_echoed_and_the_answer_varies_by_origin(self):
        s, d, r = self.call("GET", "/api/contribute/terms", headers={"Origin": ORIGIN}); self.assertEqual(s, 200)
        self.assertEqual(r.getheader("Access-Control-Allow-Origin"), ORIGIN); self.assertIn("Origin", r.getheader("Vary"))
        self.assertNotEqual(r.getheader("Access-Control-Allow-Origin"), "*"); self.assertIsNone(r.getheader("Access-Control-Allow-Credentials"))
        s, d, r = self.call("GET", "/api/contribute/terms"); self.assertEqual(s, 200); self.assertIsNone(r.getheader("Access-Control-Allow-Origin")); self.assertIn("Origin", r.getheader("Vary"))

    def test_a_page_on_an_allowed_origin_can_register_and_share(self):
        reg = self.register(headers={"Origin": ORIGIN})                                       # no same-origin rule for these routes
        s, d, r = self.call("POST", "/api/contribute/chat", {"messages": chat(), "rights": True}, headers={**self.bearer(reg), "Origin": ORIGIN})
        self.assertEqual(s, 202); self.assertEqual(r.getheader("Access-Control-Allow-Origin"), ORIGIN)
        s, d, r = self.call("GET", "/api/contribute/status", headers={**self.bearer(reg), "Origin": ORIGIN}); self.assertEqual(r.getheader("Access-Control-Allow-Origin"), ORIGIN)
        s, d, r = self.call("GET", "/api/contribute/status", headers={"Authorization": "Bearer nope" * 5, "Origin": ORIGIN}); self.assertEqual((s, r.getheader("Access-Control-Allow-Origin")), (401, ORIGIN))   # errors carry it too

    def test_another_origin_gets_no_cors_headers_and_is_refused(self):
        t = C.terms()
        for method, path, body in (("GET", "/api/contribute/terms", None), ("POST", "/api/contribute/register", {"consent": True, "terms_version": t["version"], "terms_hash": t["hash"]})):
            s, d, r = self.call(method, path, body, headers={"Origin": EVIL}); self.assertEqual(s, 403); self.assertIsNone(r.getheader("Access-Control-Allow-Origin")); self.assertIn("Origin", r.getheader("Vary"))
        with C._db() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM contrib_installs").fetchone()[0], 0)

    def test_the_preflight(self):
        s, d, r = self.call("OPTIONS", "/api/contribute/chat", headers={"Origin": ORIGIN, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization,content-type"})
        self.assertEqual(s, 204); self.assertEqual(r.getheader("Access-Control-Allow-Origin"), ORIGIN)
        self.assertIn("POST", r.getheader("Access-Control-Allow-Methods")); self.assertIn("Authorization", r.getheader("Access-Control-Allow-Headers")); self.assertIn("Content-Type", r.getheader("Access-Control-Allow-Headers"))
        s, d, r = self.call("OPTIONS", "/api/contribute/chat", headers={"Origin": EVIL, "Access-Control-Request-Method": "POST"}); self.assertEqual(s, 403); self.assertIsNone(r.getheader("Access-Control-Allow-Origin"))
        self.assertEqual(self.call("OPTIONS", "/api/contribute/register")[0], 204)                  # no Origin: not a browser; nothing to allow
        self.assertEqual(self.call("OPTIONS", "/api/teach/me")[0], 404)                             # every other route gets 404 on OPTIONS (the hermit-master handler: only /api/events and the contribution routes answer)

    def test_origins_come_from_the_setting(self):
        config.CONTRIB_ORIGINS = {EVIL}
        self.assertEqual(self.call("GET", "/api/contribute/terms", headers={"Origin": EVIL})[2].getheader("Access-Control-Allow-Origin"), EVIL)
        self.assertEqual(self.call("GET", "/api/contribute/terms", headers={"Origin": ORIGIN})[0], 403)


class Off(Base):
    def test_every_new_route_is_404_when_the_switch_is_off(self):
        config.CONTRIBUTE = False; o = self.owner(); r = self.rater()
        for method, path in (("GET", "/api/contribute/terms"), ("GET", "/api/contribute/status"), ("POST", "/api/contribute/register"), ("POST", "/api/contribute/chat"),
                             ("POST", "/api/contribute/revoke"), ("OPTIONS", "/api/contribute/chat")):
            for h in ({}, {"Origin": ORIGIN}, o):
                s, d, _ = self.call(method, path, {} if method == "POST" else None, headers=h); self.assertEqual(s, 404, (method, path))
        for path in ("/api/teach/contributors", "/api/teach/outbox"): self.assertEqual(self.call("GET", path, headers=o)[0], 404)
        self.assertEqual(self.call("POST", "/api/teach/outbox/clear", {}, headers=o)[0], 404); self.assertEqual(self.call("POST", "/api/teach/agree", {"accept": True}, headers=r)[0], 404)
        with C._db() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM contrib_installs").fetchone()[0], 0)
        self.assertFalse(os.path.exists(mailout.OUTBOX))

    def test_the_rest_of_teach_behaves_as_before_when_the_switch_is_off(self):
        config.CONTRIBUTE = False; o, r = self.owner(), self.rater()
        me = self.call("GET", "/api/teach/me", headers=r)[1]; self.assertNotIn("needs_agreement", me); self.assertNotIn("contribute", me)
        TS.add_item("p1", "sample", [{"who": "A", "text": "hi"}, {"who": "B", "text": "yo"}] * 2, {"T": 1}, {"T": 2}, "ollama", "claude")
        self.assertEqual(self.call("GET", "/api/teach/next", headers=r)[0], 200)                       # no agreement needed
        self.assertEqual(self.call("POST", "/api/teach/answer", {"item": "p1", "block": "tie", "choice": "a"}, headers=r)[0], 200)
        s, d, _ = self.call("POST", "/api/teach/raters", {"email": "new1@example.com"}, headers=o); self.assertEqual(s, 200); self.assertEqual(list(d), ["link"])    # no mail, no new key
        self.assertFalse(os.path.exists(mailout.OUTBOX)); self.assertNotIn("invite_mail", self.call("GET", "/api/teach/raters", headers=o)[1]["raters"][0])


class Mail(Base):
    def test_outbox_mode_writes_one_private_file_per_message(self):
        self.assertEqual(mailout.send("a@example.com", "Hello", "Body line\nsecond", "test"), "outbox")
        self.assertEqual(mailout.send("b@example.com", "Again", "x", "test"), "outbox")
        self.assertEqual(oct(os.stat(mailout.OUTBOX).st_mode & 0o777), "0o700")
        files = [f for f in os.listdir(mailout.OUTBOX)]; self.assertEqual(len(files), 2)
        self.assertEqual(oct(os.stat(os.path.join(mailout.OUTBOX, files[0])).st_mode & 0o777), "0o600")
        d = json.load(open(os.path.join(mailout.OUTBOX, sorted(files)[0])))
        self.assertEqual({k: d[k] for k in ("to", "subject", "body", "kind", "status")}, {"to": "a@example.com", "subject": "Hello", "body": "Body line\nsecond", "kind": "test", "status": "outbox"}); self.assertIsInstance(d["created"], int)
        box = mailout.list_outbox(); self.assertEqual([m["to"] for m in box], ["b@example.com", "a@example.com"]); self.assertEqual(mailout.clear_outbox(), 2); self.assertEqual(mailout.list_outbox(), [])
        self.assertEqual(mailout.clear_outbox(), 0)

    def test_an_address_or_subject_cannot_add_headers(self):
        mailout.send("a@example.com\r\nBcc: x@example.com", "Hi\r\nBcc: y@example.com", "b", "t"); m = mailout.list_outbox()[0]
        self.assertNotIn("\n", m["to"]); self.assertNotIn("\n", m["subject"])

    def smtp(self, **kw):
        f = Fake(**kw); self.addCleanup(f.server_close); self.addCleanup(f.shutdown)
        config.SMTP_HOST, config.SMTP_PORT, config.SMTP_TLS, config.SMTP_USER, config.SMTP_PASS = "127.0.0.1", f.server_address[1], "none", "user", "s3cret-pass"
        return f

    def test_smtp_mode_sends_and_keeps_nothing_in_the_outbox(self):
        f = self.smtp()
        self.assertEqual(mailout.send("to@example.com", "Subject here", "The body.", "test"), "sent")
        self.assertEqual(f.logins, [("user", "s3cret-pass")]); self.assertEqual(len(f.mails), 1)
        m = f.mails[0]; self.assertIn("To: to@example.com", m); self.assertIn("From: Felixa Health <master@example.com>", m); self.assertIn("Subject: Subject here", m); self.assertIn("The body.", m); self.assertIn("Message-ID:", m)
        self.assertEqual(mailout.list_outbox(), [])
        self.assertNotIn("s3cret-pass", "\n".join(self.logs.lines)); self.assertNotIn("The body.", "\n".join(self.logs.lines))

    def test_a_sender_with_a_name_gives_a_clean_message_id(self):
        f = self.smtp(); config.MASTER_MAIL_FROM = "Felixa Master <master@felixa.example>"
        self.assertEqual(mailout.send("to@example.com", "S", "B", "test"), "sent")
        m = f.mails[0]; self.assertIn("From: Felixa Health <master@felixa.example>", m)
        mid = [l for l in m.splitlines() if l.startswith("Message-ID:")][0]; self.assertRegex(mid, r"^Message-ID: <[^<>@]+@felixa\.example>$")

    def test_the_owner_sends_a_test_mail_from_each_sender(self):
        import mailer
        f = self.smtp(); config.MASTER_MAIL_FROM = "Felixa Master <master@felixa.example>"; o = self.owner()
        old = mailer.enabled; mailer.enabled = lambda: False
        try: s, d, _ = self.call("POST", "/api/teach/mail/test", {}, headers=o)
        finally: mailer.enabled = old
        self.assertEqual((s, d["hermit"], d["master"]), (200, "off", "sent")); self.assertEqual(d["to"], "owner@example.com")
        self.assertIn("To: owner@example.com", f.mails[0]); self.assertIn("Test e-mail from Felixa Health", f.mails[0])

    def test_a_failed_login_is_failed_and_lands_in_the_outbox_without_the_password(self):
        self.smtp(); config.SMTP_PASS = "wrong-pass-123"
        self.assertEqual(mailout.send("to@example.com", "S", "Body text here", "invite"), "failed")
        box = mailout.list_outbox(); self.assertEqual((len(box), box[0]["status"], box[0]["kind"]), (1, "failed", "invite"))
        raw = open(os.path.join(mailout.OUTBOX, os.listdir(mailout.OUTBOX)[0])).read(); self.assertNotIn("wrong-pass-123", raw)
        logs = "\n".join(self.logs.lines); self.assertNotIn("wrong-pass-123", logs); self.assertNotIn("Body text here", logs); self.assertIn("SMTPAuthenticationError", logs)

    def test_a_server_that_is_not_there_or_has_no_starttls_is_failed(self):
        f = self.smtp(); config.SMTP_TLS = "starttls"
        self.assertEqual(mailout.send("to@example.com", "S", "B", "t"), "failed")
        config.SMTP_TLS = "none"; f.shutdown(); f.server_close()
        self.assertEqual(mailout.send("to@example.com", "S", "B", "t"), "failed")
        self.assertEqual([m["status"] for m in mailout.list_outbox()], ["failed", "failed"])

    def test_the_timeout_is_fifteen_seconds(self): self.assertEqual(mailout.TIMEOUT, 15)

    def test_the_settings_come_from_the_environment_names_in_the_contract(self):
        src = open(os.path.join(os.path.dirname(config.__file__), "config.py")).read()
        for name in ("HERMIT_CONTRIBUTE", "HERMIT_PUBLIC_URL", "HERMIT_CONTRIB_ORIGINS", "HERMIT_MASTER_EMAIL", "HERMIT_MAIL_FROM", "HERMIT_MASTER_MAIL_FROM", "HERMIT_SMTP_HOST", "HERMIT_SMTP_PORT", "HERMIT_SMTP_USER", "HERMIT_SMTP_PASS", "HERMIT_SMTP_TLS"):
            self.assertIn(name, src)


class Invites(Base):
    def test_a_new_rater_gets_a_mail_with_the_id_and_the_link_and_no_password(self):
        o = self.owner(); s, d, _ = self.call("POST", "/api/teach/raters", {"email": "New.Rater@example.com"}, headers=o)
        self.assertEqual(s, 200); self.assertEqual(d["emailed"], "outbox"); self.assertTrue(d["link"].startswith("/reset.html?token="))
        m = [x for x in mailout.list_outbox() if x["kind"] == "invite"][0]; rid = TS.rater_id("new.rater@example.com")
        self.assertEqual(m["to"], "new.rater@example.com"); self.assertRegex(rid, r"^RTR-\d{3}$")
        self.assertIn(rid, m["body"]); self.assertIn("https://hermit.example.org" + d["link"], m["body"]); self.assertIn("72 hours", m["body"]); self.assertIn("confidential", m["body"]); self.assertIn("master@example.com", m["body"])
        u = store.get_owner("new.rater@example.com"); self.assertNotIn(u["pw_hash"], m["body"]); self.assertNotIn(u["pw_hash"].split("$")[-1], m["body"]); self.assertNotIn("scrypt", m["body"])
        self.assertEqual(T_mail(self, "new.rater@example.com"), "outbox")
        self.assertEqual([r["invite_mail"] for r in self.call("GET", "/api/teach/raters", headers=o)[1]["raters"] if r["email"] == "new.rater@example.com"], ["outbox"])

    def test_a_new_link_for_a_rater_is_mailed_too(self):
        o = self.owner(); s, d, _ = self.call("POST", "/api/teach/raters/link", {"email": "rater@example.com"}, headers=o)
        self.assertEqual((s, d["emailed"]), (200, "outbox")); self.assertIn("link", d)
        m = mailout.list_outbox()[0]; self.assertEqual((m["to"], m["kind"]), ("rater@example.com", "invite")); self.assertIn(d["link"], m["body"])

    def test_an_existing_account_gets_no_mail_because_no_link_is_made(self):
        o = self.owner(); s, d, _ = self.call("POST", "/api/teach/raters", {"email": "owner@example.com"}, headers=o); self.assertEqual(d, {"added": True}); self.assertEqual(mailout.list_outbox(), [])

    def test_with_smtp_the_mail_is_sent(self):
        f = Fake(); self.addCleanup(f.server_close); self.addCleanup(f.shutdown)
        config.SMTP_HOST, config.SMTP_PORT, config.SMTP_TLS, config.SMTP_USER, config.SMTP_PASS = "127.0.0.1", f.server_address[1], "none", "user", "s3cret-pass"
        o = self.owner(); s, d, _ = self.call("POST", "/api/teach/raters", {"email": "sent1@example.com"}, headers=o)
        self.assertEqual(d["emailed"], "sent"); self.assertEqual(len(f.mails), 1); self.assertIn("RTR-", f.mails[0]); self.assertIn(d["link"].split("?")[0], f.mails[0]); self.assertEqual(mailout.list_outbox(), [])
        config.SMTP_PORT = 1; s, d, _ = self.call("POST", "/api/teach/raters/link", {"email": "sent1@example.com"}, headers=o); self.assertEqual((s, d["emailed"]), (200, "failed")); self.assertIn("link", d)

    def test_only_the_owner_invites(self):
        r = self.rater(); self.assertEqual(self.call("POST", "/api/teach/raters", {"email": "x1@example.com"}, headers=r)[0], 403); self.assertEqual(mailout.list_outbox(), [])


def T_mail(tc, email): return TS.get_setting("invite_mail:" + email)


class Agreement(Base):
    def test_a_rater_must_accept_before_any_chat_or_answer(self):
        TS.add_item("p1", "sample", [{"who": "A", "text": "hi"}, {"who": "B", "text": "yo"}] * 2, {"T": 1}, {"T": 2}, "ollama", "claude")
        r = self.rater(); me = self.call("GET", "/api/teach/me", headers=r)[1]
        self.assertTrue(me["needs_agreement"]); self.assertEqual(me["agreement"]["version"], "2026-12-02-1"); self.assertIn("masked chats", me["agreement"]["text"])
        for path in ("/api/teach/next", "/api/teach/list", "/api/teach/play", "/api/teach/item/p1"):
            s, d, _ = self.call("GET", path, headers=r); self.assertEqual(s, 403, path); self.assertIn("agreement", d["error"]); self.assertNotIn("item", d)
        for path, body in (("/api/teach/answer", {"item": "p1", "block": "tie", "choice": "a"}), ("/api/teach/skip", {"item": "p1"}), ("/api/teach/undo", {"item": "p1", "block": "tie"}), ("/api/teach/pattern", {"item": "p1", "patterns": []})):
            self.assertEqual(self.call("POST", path, body, headers=r)[0], 403, path)
        self.assertEqual(self.call("GET", "/api/teach/patterns", headers=r)[0], 200)                  # the pattern library holds no chat
        with TS.db() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM answers").fetchone()[0], 0)

    def test_accepting_opens_the_page_and_is_stored_once(self):
        TS.add_item("p1", "sample", [{"who": "A", "text": "hi"}, {"who": "B", "text": "yo"}] * 2, {"T": 1}, {"T": 2}, "ollama", "claude")
        r = self.rater()
        self.assertEqual(self.call("POST", "/api/teach/agree", {}, headers=r)[0], 400); self.assertEqual(self.call("POST", "/api/teach/agree", {"accept": "yes"}, headers=r)[0], 400)
        self.assertEqual(self.call("POST", "/api/teach/agree", {"accept": True, "version": "1999"}, headers=r)[0], 400)
        self.assertEqual(self.call("POST", "/api/teach/agree", {"accept": True, "version": "2026-12-02-1"}, headers=r)[0], 200); self.call("POST", "/api/teach/agree", {"accept": True}, headers=r)
        me = self.call("GET", "/api/teach/me", headers=r)[1]; self.assertFalse(me["needs_agreement"]); self.assertNotIn("agreement", me)
        self.assertEqual(self.call("GET", "/api/teach/next", headers=r)[1]["item"]["id"], "p1")
        self.assertEqual(self.call("POST", "/api/teach/answer", {"item": "p1", "block": "tie", "choice": "a"}, headers=r)[0], 200)
        with TS.db() as c: rows = [tuple(x) for x in c.execute("SELECT email, version FROM rater_agreements")]; self.assertEqual(rows, [("rater@example.com", "2026-12-02-1")])

    def test_a_new_version_asks_again_and_the_owner_is_exempt(self):
        r, o = self.rater(), self.owner(); self.call("POST", "/api/teach/agree", {"accept": True}, headers=r)
        old = C.AGREEMENT_PATH; p = os.path.join(tempfile.mkdtemp(), "a.md"); open(p, "w").write(open(old).read().replace("2026-12-02-1", "2027-02-01-1")); C.AGREEMENT_PATH = p
        try: self.assertTrue(self.call("GET", "/api/teach/me", headers=r)[1]["needs_agreement"])
        finally: C.AGREEMENT_PATH = old
        me = self.call("GET", "/api/teach/me", headers=o)[1]; self.assertFalse(me["needs_agreement"]); self.assertTrue(me["contribute"])
        TS.add_item("p1", "sample", [{"who": "A", "text": "hi"}, {"who": "B", "text": "yo"}] * 2, {"T": 1}, {"T": 2}, "ollama", "claude")
        self.assertEqual(self.call("POST", "/api/teach/answer", {"item": "p1", "block": "tie", "choice": "a"}, headers=o)[0], 200)
        self.assertEqual(self.call("POST", "/api/teach/agree", {"accept": True}, headers=o)[0], 200)
        with TS.db() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM rater_agreements WHERE email='owner@example.com'").fetchone()[0], 0)

    def test_the_agreement_text_is_short_and_plain_and_has_no_draft_comment(self):
        t = C.agreement()["text"]; self.assertNotIn("DRAFT", t); self.assertNotIn("<!--", t); self.assertLess(len(t.split()), 400)
        for must in ("masked", "copy", "find out who", "remove your access"): self.assertIn(must, t)

    def test_someone_who_is_not_a_rater_cannot_agree(self):
        store.put_owner("stranger@example.com", auth.hash_password(PW), None, is_owner=False); s2 = auth.new_totp_secret(); store.put_owner("stranger@example.com", auth.hash_password(PW), s2, is_owner=False)
        h = self.sign_in("stranger@example.com", s2); self.assertEqual(self.call("POST", "/api/teach/agree", {"accept": True}, headers=h)[0], 404)


class OwnerRoutes(Base):
    def test_contributors_and_outbox_are_for_the_owner_only(self):
        reg = self.register(); o, r = self.owner(), self.rater()
        for method, path in (("GET", "/api/teach/contributors"), ("GET", "/api/teach/outbox"), ("POST", "/api/teach/outbox/clear")):
            self.assertEqual(self.call(method, path, {} if method == "POST" else None)[0], 401, path)
            self.assertEqual(self.call(method, path, {} if method == "POST" else None, headers=r)[0], 404, path)
            self.assertEqual(self.call(method, path, {} if method == "POST" else None, headers=self.bearer(reg))[0], 401, path)       # a contributor token is not a sign-in
        self.assertEqual(self.call("POST", "/api/teach/outbox/clear", {}, headers={**o, "Origin": EVIL})[0], 403)                      # same-origin rule, as for other owner POSTs
        self.assertEqual(len(mailout.list_outbox()), 1)

    def test_the_owner_sees_the_installs_and_the_outbox_and_can_clear_it(self):
        reg = self.register(); self.share(reg); self.wait_state(); o = self.owner()
        d = self.call("GET", "/api/teach/contributors", headers=o)[1]; self.assertEqual(d["outbox"], 1); (i,) = d["installs"]
        self.assertEqual({k: i[k] for k in ("install_id", "terms_version", "chats", "revoked_at")}, {"install_id": reg["install_id"], "terms_version": "2026-12-29-1", "chats": 1, "revoked_at": None})
        self.assertGreaterEqual(i["windows"], 1); self.assertIsInstance(i["consented_at"], int); self.assertNotIn("token", json.dumps(d)); self.assertNotIn("Zelda", json.dumps(d))
        box = self.call("GET", "/api/teach/outbox", headers=o)[1]["messages"]; self.assertEqual((len(box), box[0]["kind"]), (1, "contribute.register")); self.assertIn("body", box[0])
        self.assertEqual(self.call("POST", "/api/teach/outbox/clear", {}, headers=o)[1], {"cleared": 1}); self.assertEqual(self.call("GET", "/api/teach/outbox", headers=o)[1]["messages"], [])
        self.call("POST", "/api/contribute/revoke", {}, headers=self.bearer(reg)); i = self.call("GET", "/api/teach/contributors", headers=o)[1]["installs"][0]
        self.assertEqual((i["windows"], i["chats"]), (0, 0)); self.assertIsInstance(i["revoked_at"], int)


class Contacts(unittest.TestCase):
    def test_contact_details_are_masked_and_dates_and_times_are_not(self):
        m = C.mask_contacts
        self.assertEqual(m("write to a.b+c@mail.example.org now"), "write to [email] now")
        self.assertEqual(m("see https://x.example.com/a?b=1 and www.example.com"), "see [link] and [link]")
        self.assertEqual(m("ping @some_one_99 ok"), "ping [handle] ok")
        for p in ("+1 (415) 555-0134", "415-555-0134", "0049 170 1234567", "+44 20 7946 0958"): self.assertEqual(m("call " + p + " later"), "call [phone] later", p)
        for keep in ("at 10:30 on 2026-11-30", "it is 30.11.2026", "I am 25 and she is 3", "room 1204", "score 12-9"): self.assertEqual(m(keep), keep)


if __name__ == "__main__":
    unittest.main()
