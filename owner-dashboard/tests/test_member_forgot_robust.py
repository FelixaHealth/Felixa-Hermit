"""(The file name sorts after test_hermit.py on purpose: it creates an organization in the shared test database.) Forgot password never fails differently for an account that exists: whatever goes wrong while the link is made or sent, the answer is the one a stranger gets (a 500 only for a real account would tell who has one)."""
import http.client, json, os, sys, tempfile, threading, unittest
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import auth, config, store, server, mailer, lic_members as M, licensing as L
from http.server import ThreadingHTTPServer

ORIGIN = "http://127.0.0.1:8797"
PW = "correct horse battery"


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.oid = store.create_org("Forgot Co", "US", "Team", "Active"); store.add_member_account("forgot-real@example.com", cls.oid, "admin", auth.hash_password(PW))

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown(); auth._fails.clear(); M._FAILS.clear(); L._HITS.clear()

    def setUp(self):
        self.keep = {k: getattr(config, k) for k in ("LICENSE", "CONTRIB_ORIGINS", "SMTP_HOST", "MAIL_FROM", "PUBLIC_URL")}
        self.mail_old = (mailer.enabled, mailer.reset_password)
        config.LICENSE = True; config.CONTRIB_ORIGINS = {ORIGIN}; mailer.enabled = lambda: True
        auth._fails.clear(); M._FAILS.clear(); L._HITS.clear()

    def tearDown(self):
        for k, v in self.keep.items(): setattr(config, k, v)
        mailer.enabled, mailer.reset_password = self.mail_old

    def forgot(self, email):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("POST", "/api/license/member/forgot", json.dumps({"product": "hermit", "email": email}), {"Content-Type": "application/json", "Origin": ORIGIN})
        r = c.getresponse(); return r.status, json.loads(r.read().decode() or "{}")

    def test_the_mail_breaking_gives_the_answer_of_a_stranger(self):
        def boom(*a, **k): raise RuntimeError("the mail code broke")
        mailer.reset_password = boom
        real, stranger = self.forgot("forgot-real@example.com"), self.forgot("forgot-nobody@example.com")
        self.assertEqual(real[0], 200); self.assertEqual(real, stranger)                      # the same status and body: nothing says who has an account

    def test_a_working_mail_still_reports_sent(self):
        mailer.reset_password = lambda to, path, app=None: True
        s, d = self.forgot("forgot-real@example.com"); self.assertEqual((s, d["ok"], d["sent"]), (200, True, True))

    def test_the_link_opens_the_reset_page_of_hermit_and_the_mail_speaks_of_hermit(self):
        seen = []
        mailer.reset_password = lambda to, path, app=None: seen.append((to, path, app)) or True
        s, d = self.forgot("forgot-real@example.com"); self.assertEqual((s, d["sent"]), (200, True))
        (to, path, app), = seen
        self.assertTrue(path.startswith("/reset.html?token=") and path.endswith("&app=hermit"), path); self.assertEqual(app, "hermit")
        page = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "reset.js"), encoding="utf-8").read()
        self.assertIn("https://www.felixahealth.com/hermit/app/", page)                        # the page ends at the sign-in of the app, not at Master's login
        mailer.reset_password = self.mail_old[1]; sent = []
        old = mailer._mail; mailer._mail = lambda to, subject, text, html, **k: sent.append((subject, text)) or True
        try: mailer.reset_password("a@example.com", "/reset.html?token=t&app=hermit", app="hermit")
        finally: mailer._mail = old
        self.assertEqual(sent[0][0], "Reset your Felixa Hermit password"); self.assertIn("on Felixa Hermit", sent[0][1])


if __name__ == "__main__":
    unittest.main()
