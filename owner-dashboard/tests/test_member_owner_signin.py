"""(The file name sorts after test_hermit.py on purpose: it creates organisations in the shared test database.)
The owner of this Master signs in at the Hermit page with e-mail and password, and can use Forgot password, without belonging to a customer organisation: the owner enters the owner's own organisation with full access.
Anybody else with no organisation is still refused."""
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
        store.put_owner("owner-signin@example.com", auth.hash_password(PW), None, is_owner=True)                  # the owner of this Master: no customer organisation
        store.put_owner("stranger-signin@example.com", auth.hash_password(PW), None, is_owner=False)              # an account with no organisation and no owner right

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown(); auth._fails.clear(); M._FAILS.clear(); L._HITS.clear()

    def setUp(self):
        self.keep = {k: getattr(config, k) for k in ("LICENSE", "CONTRIB_ORIGINS", "NO_2FA")}
        self.mail_old = (mailer.enabled, mailer.reset_password); self.sent = []
        config.LICENSE = True; config.CONTRIB_ORIGINS = {ORIGIN}; config.NO_2FA = True
        mailer.enabled = lambda: True; mailer.reset_password = lambda to, path, app=None: self.sent.append(to) or True
        auth._fails.clear(); M._FAILS.clear(); L._HITS.clear()

    def tearDown(self):
        for k, v in self.keep.items(): setattr(config, k, v)
        mailer.enabled, mailer.reset_password = self.mail_old

    def post(self, path, body):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("POST", "/api/license/member/" + path, json.dumps({"product": "hermit", **body}), {"Content-Type": "application/json", "Origin": ORIGIN})
        r = c.getresponse(); return r.status, json.loads(r.read().decode() or "{}")

    def test_the_owner_signs_in_to_the_owners_own_organisation_with_full_access(self):
        s, d = self.post("signin", {"email": "owner-signin@example.com", "password": PW})
        self.assertEqual(s, 200, d); self.assertEqual(d["org_name"].lower(), "master"); self.assertEqual(d["you"]["role"], "Admin"); self.assertTrue(d["token"])
        self.assertEqual(d["limits"], {"week": None, "month": None, "year": None}); self.assertTrue(all(d["features"].values()))
        self.assertEqual(self.post("signin", {"email": "owner-signin@example.com", "password": "wrong password here"})[0], 401)

    def test_an_account_with_no_organisation_and_no_owner_right_is_still_refused(self):
        s, d = self.post("signin", {"email": "stranger-signin@example.com", "password": PW}); self.assertEqual((s, d["code"]), (403, "no_org"))

    def test_forgot_password_mails_the_owner_and_not_a_stranger(self):
        self.assertEqual(self.post("forgot", {"email": "owner-signin@example.com"})[0], 200); self.assertEqual(self.sent, ["owner-signin@example.com"])
        self.sent.clear(); auth._fails.clear()
        self.assertEqual(self.post("forgot", {"email": "stranger-signin@example.com"})[0], 200); self.assertEqual(self.sent, [])          # no organisation, no owner right: no link


if __name__ == "__main__":
    unittest.main()
