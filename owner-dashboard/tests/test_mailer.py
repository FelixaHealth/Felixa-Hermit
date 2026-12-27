"""E-mail: off until SMTP is set; invitation and reminder; a reminder at most once a day; no chat text."""
import http.client, json, os, sys, tempfile, threading, time, unittest
from unittest import mock
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import auth, config, store, server, mailer, onboarding
from http.server import ThreadingHTTPServer

PW = "correct horse battery"
ENV = {"HERMIT_SMTP_HOST": "smtp.example.com", "HERMIT_MAIL_FROM": "hermit@example.com", "HERMIT_PUBLIC_URL": "https://hermit.example.com"}


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        store.put_owner("mail-owner@example.com", auth.hash_password(PW), auth.new_totp_secret())
        t = auth.new_token(); store.add_session(auth.token_hash(t), "mail-owner@example.com", 1); cls.owner = {"Cookie": "hermit_session=" + t}
    @classmethod
    def tearDownClass(cls): cls.httpd.shutdown()

    def setUp(self):
        self.sent = []; self._old = mailer._send; mailer._send = lambda m: self.sent.append(m)
        self._env = {k: os.environ.get(k) for k in ENV}
    def tearDown(self):
        mailer._send = self._old
        for k, v in self._env.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v

    def on(self): os.environ.update(ENV)
    def call(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port); c.request(method, path, json.dumps(body) if body is not None else None, {"Content-Type": "application/json", **(headers or {})})
        r = c.getresponse(); data = r.read(); c.close()
        try: data = json.loads(data)
        except Exception: pass
        return r.status, data

    def test_off_until_smtp_is_set_and_needs_https(self):
        for k in ENV: os.environ.pop(k, None)
        self.assertFalse(mailer.enabled()); self.assertFalse(mailer.invite("a@b.co", "X", "/accept.html?token=t")); self.assertEqual(self.sent, [])
        os.environ.update({**ENV, "HERMIT_PUBLIC_URL": "http://hermit.example.com"}); self.assertFalse(mailer.enabled())          # links must be https
        self.on(); self.assertTrue(mailer.enabled())

    def test_invitation_is_emailed_and_the_link_still_comes_back(self):
        self.on(); oid = store.create_org("Mail Invite Co", "US")
        s, d = self.call("POST", f"/api/orgs/{oid}/invites", {"email": "new-admin@example.com", "role": "admin"}, self.owner)
        self.assertEqual((s, d["emailed"]), (200, True)); self.assertTrue(d["link"].startswith("/accept.html?token="))
        m = self.sent[0]; self.assertEqual(m["To"], "new-admin@example.com"); self.assertIn("Mail Invite Co", m["Subject"])
        self.assertIn("https://hermit.example.com" + d["link"], m.get_body(("plain",)).get_content()); self.assertTrue(any(a["action"] == "mail.invite" for a in store.audit_log(50)))
        for k in ENV: os.environ.pop(k, None); self.sent.clear()
        s, d = self.call("POST", f"/api/orgs/{oid}/invites", {"email": "other@example.com", "role": "viewer"}, self.owner); self.assertEqual((s, d["emailed"]), (200, False)); self.assertEqual(self.sent, [])

    def test_a_test_mail_comes_from_felixa_health_with_a_clean_message_id(self):
        self.on(); os.environ["HERMIT_MAIL_FROM"] = "Felixa Health <hermit@felixa.example>"
        self.assertTrue(mailer.test("owner@example.com")); m = self.sent[0]
        self.assertEqual((m["To"], m["From"]), ("owner@example.com", "Felixa Health <hermit@felixa.example>")); self.assertRegex(m["Message-ID"], r"^<[^<>@]+@felixa\.example>$"); self.assertTrue(m["Date"])

    def test_resend_host_goes_through_the_https_api_with_the_password_as_key(self):
        import resend_api, mailout, urllib.request
        calls = []
        class R:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *a): return False
        def fake(req, timeout=None): calls.append((req.full_url, dict(req.header_items()), json.loads(req.data), timeout)); return R()
        old = urllib.request.urlopen; urllib.request.urlopen = fake; mailer._send = self._old
        keep = {k: getattr(config, k) for k in ("SMTP_HOST", "SMTP_PASS", "MASTER_MAIL_FROM")}
        try:
            self.on(); os.environ.update({"HERMIT_SMTP_HOST": "smtp.resend.com", "HERMIT_SMTP_PASSWORD": "re_test_key", "HERMIT_MAIL_FROM": "Felixa Health <hermit@felixa.example>"})
            self.assertTrue(mailer.test("owner@example.com"))
            url, h, body, t = calls[0]
            self.assertEqual(url, "https://api.resend.com/emails"); self.assertEqual(h["Authorization"], "Bearer re_test_key"); self.assertEqual(t, 15)
            self.assertEqual((body["from"], body["to"], body["subject"]), ("Felixa Health <hermit@felixa.example>", ["owner@example.com"], "Test e-mail from Felixa Health")); self.assertIn("test e-mail", body["text"])
            config.SMTP_HOST, config.SMTP_PASS, config.MASTER_MAIL_FROM = "smtp.resend.com", "re_test_key", "Felixa Health <master@felixa.example>"
            self.assertEqual(mailout.send("rater@example.com", "Hello", "Body.", "test"), "sent")
            self.assertEqual((calls[1][2]["from"], calls[1][2]["to"], calls[1][2]["text"]), ("Felixa Health <master@felixa.example>", ["rater@example.com"], "Body."))
            self.assertIn("mail-globe.gif", calls[1][2]["html"])                   # a plain mail goes out with the Felixa look too
            self.assertEqual(mailout.send("rater@example.com", "Hello", "Body.", "test", html="<p>Hi</p>"), "sent")
            self.assertEqual((calls[2][2]["text"], calls[2][2]["html"]), ("Body.", "<p>Hi</p>"))
            self.assertEqual(mailout.send("rater@example.com", "Hello", "Body.", "test", html="<p>Hi</p>", sender="Felixa Health <phantom@felixa.example>"), "sent")
            self.assertEqual(calls[3][2]["from"], "Felixa Health <phantom@felixa.example>")
            def boom(req, timeout=None): raise OSError("down")
            urllib.request.urlopen = boom
            self.assertFalse(mailer.test("owner@example.com")); self.assertEqual(mailout.send("rater@example.com", "Hello", "Body.", "test"), "failed")
        finally:
            urllib.request.urlopen = old; os.environ.pop("HERMIT_SMTP_PASSWORD", None)
            for k, v in keep.items(): setattr(config, k, v)
            mailout.clear_outbox()

    def test_customer_mails_carry_the_branded_html_with_their_button(self):
        self.on()
        mailer.invite("a@example.com", "Html <Co>", "/accept.html?token=t", "viewer"); mailer.reset_password("a@example.com", "/reset.html?token=r")
        mailer.reminder("a@example.com", "Html Co", "Invite a moderator", 2, 7)
        for m, want in zip(self.sent, ("/accept.html?token=t", "/reset.html?token=r", "Invite a moderator")):
            h = m.get_body(("html",)).get_content()
            self.assertIn(want, h); self.assertIn("Felixa Health Inc.", h); self.assertIn("www.felixahealth.com", h); self.assertIn("mail-globe.gif", h); self.assertIn(want, m.get_body(("plain",)).get_content())
        self.assertIn("Html &lt;Co&gt;", self.sent[0].get_body(("html",)).get_content()); self.assertIn("Viewer", self.sent[0].get_body(("html",)).get_content())

    def test_header_injection_is_not_possible(self):
        self.on(); oid = store.create_org("Evil\r\nBcc: x@y.z Co", "US")
        mailer.invite("a@example.com", "Evil\r\nBcc: x@y.z Co", "/accept.html?token=t"); m = self.sent[0]
        self.assertNotIn("\n", m["Subject"]); self.assertIsNone(m["Bcc"])

    def test_reminder_goes_to_admins_once_a_day_and_only_with_a_next_step(self):
        self.on(); oid = store.create_org("Mail Remind Co", "US")
        s, d = self.call("POST", f"/api/orgs/{oid}/remind", {}, self.owner); self.assertEqual(s, 409)                      # no admin yet
        store.put_owner("remind-admin@example.com", auth.hash_password(PW), None, is_owner=False)
        with store.db() as c: c.execute("INSERT OR REPLACE INTO memberships VALUES(?,?,?)", ("remind-admin@example.com", oid, "admin"))
        s, d = self.call("POST", f"/api/orgs/{oid}/remind", {}, self.owner); self.assertEqual((s, d["sent"], d["of"]), (200, 1, 1)); self.assertEqual(d["next"], "Admin signed in")
        m = self.sent[0]; self.assertEqual(m["To"], "remind-admin@example.com"); self.assertIn("Admin signed in", m.get_body(("plain",)).get_content()); self.assertIn("2 of 7", m.get_body(("plain",)).get_content())
        s, d = self.call("POST", f"/api/orgs/{oid}/remind", {}, self.owner); self.assertEqual(s, 429)                      # once a day
        s, _ = self.call("POST", f"/api/orgs/{oid}/remind", {}); self.assertIn(s, (401, 403, 404))                          # owner only
        for k in ENV: os.environ.pop(k, None)
        oid2 = store.create_org("Mail Off Co", "US"); s, d = self.call("POST", f"/api/orgs/{oid2}/remind", {}, self.owner); self.assertEqual(s, 409)

    def test_stuck_list_skips_new_paused_and_recently_reminded(self):
        self.on(); old = store.create_org("Stuck Old Co", "US"); new = store.create_org("Stuck New Co", "US"); paused = store.create_org("Stuck Paused Co", "US", "Team", "Paused")
        with store.db() as c:
            for o in (old, paused): c.execute("UPDATE orgs SET created=? WHERE id=?", (int(time.time()) - 5 * 86400, o))
        ids = onboarding.stuck(); self.assertIn(old, ids); self.assertNotIn(new, ids); self.assertNotIn(paused, ids)
        store.audit("manage.py", "mail.remind", old, "x"); self.assertNotIn(old, onboarding.stuck())


if __name__ == "__main__": unittest.main()


def test_every_mail_is_sent_from_felixa_health():
    import config
    assert config.branded("Hermit <hermit@felixahealth.com>") == "Felixa Health <connect@felixahealth.com>"
    assert config.branded("Felixa Phantom <phantom@felixahealth.com>") == "Felixa Health <connect@felixahealth.com>"
    assert config.branded("Felixa Master <m@felixahealth.com>") == "Felixa Health <connect@felixahealth.com>"
    assert config.branded("play@felixagaming.com") == "Felixa Health <connect@felixahealth.com>"
    assert config.branded("hermit@example.com") == "Felixa Health <hermit@example.com>"      # a self-run copy keeps its own address


def test_both_ways_of_sending_leave_as_connect_whatever_the_settings_name():
    import config, mailer, mailout
    env = {"HERMIT_SMTP_HOST": "smtp.resend.com", "HERMIT_SMTP_PASSWORD": "re_test_key", "HERMIT_MAIL_FROM": "Felixa <hermit@felixahealth.com>", "HERMIT_PUBLIC_URL": "https://master.example.com"}
    sent = []
    with mock.patch.dict(os.environ, env), mock.patch.object(config, "SMTP_HOST", "smtp.resend.com"), mock.patch.object(config, "MASTER_MAIL_FROM", "master@felixahealth.com"), \
         mock.patch.object(config, "PHANTOM_MAIL_FROM", "phantom@felixahealth.com"), mock.patch("resend_api.send", lambda key, sender, *a: sent.append(sender)):
        assert mailer._mail("a@example.com", "Hello", "text")
        assert mailer._mail("a@example.com", "Hello", "text", app="phantom")
        assert mailout.send("a@example.com", "Hello", "text") == "sent"
        assert mailout.send("a@example.com", "Hello", "text", sender="phantom@felixahealth.com") == "sent"
    assert sent == ["Felixa Health <connect@felixahealth.com>"] * 4
