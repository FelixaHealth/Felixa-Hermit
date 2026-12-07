"""Master at www.felixahealth.com/master: the website's pass-through proves itself with HERMIT_PROXY_SECRET; the old address sends page visits on and keeps its API."""
import os, sys, tempfile, unittest
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server

SECRET = "a-long-shared-secret-0123456789"


class Fake:
    def __init__(s, path="/", peer="10.1.2.3", **h): s.path = path; s.client_address = (peer, 1); s.headers = h; s.sent = None
    def _send(s, code, body=b"", ctype="", headers=()): s.sent = (code, dict(headers))
    for n in ("_via_proxy", "_host", "_prefix", "_canonical", "_cookie", "_same_origin", "client_ip"): locals()[n] = getattr(server.H, n)


PROXY = {"X-Hermit-Proxy": SECRET, "X-Forwarded-Host": "www.felixahealth.com", "X-Forwarded-Prefix": "/master", "Host": "master.felixahealth.com"}


class T(unittest.TestCase):
    def setUp(self):
        self._old = {k: os.environ.get(k) for k in ("HERMIT_PROXY_SECRET", "HERMIT_CANONICAL_URL", "HERMIT_TRUST_PROXY")}
        os.environ["HERMIT_PROXY_SECRET"] = SECRET; os.environ["HERMIT_CANONICAL_URL"] = "https://www.felixahealth.com/master"
    def tearDown(self):
        for k, v in self._old.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v

    def test_the_pass_through_names_the_visitors_address_and_path(self):
        f = Fake(**PROXY, Origin="https://www.felixahealth.com")
        self.assertTrue(f._via_proxy()); self.assertEqual(f._host(), "www.felixahealth.com"); self.assertEqual(f._prefix(), "/master")
        self.assertTrue(f._same_origin())                                         # a sign-in from www is the same site
        self.assertIn("Path=/master;", f._cookie("v", 60)[1])

    def test_a_wrong_or_missing_secret_changes_nothing(self):
        for h in ({**PROXY, "X-Hermit-Proxy": "guess"}, {k: v for k, v in PROXY.items() if k != "X-Hermit-Proxy"}):
            f = Fake(**h, Origin="https://www.felixahealth.com")
            self.assertFalse(f._via_proxy()); self.assertEqual(f._host(), "master.felixahealth.com"); self.assertEqual(f._prefix(), "")
            self.assertFalse(f._same_origin()); self.assertIn("Path=/;", f._cookie("v", 60)[1])
        os.environ["HERMIT_PROXY_SECRET"] = "short"                               # a weak secret is never trusted
        self.assertFalse(Fake(**{**PROXY, "X-Hermit-Proxy": "short"})._via_proxy())

    def test_the_visitor_address_comes_from_the_pass_through(self):
        os.environ["HERMIT_TRUST_PROXY"] = "1"
        self.assertEqual(Fake(**PROXY, **{"X-Hermit-Client-Ip": "203.0.113.9", "X-Real-Ip": "198.51.100.7"}).client_ip(), "203.0.113.9")
        self.assertEqual(Fake(**{"X-Hermit-Client-Ip": "203.0.113.9", "X-Real-Ip": "198.51.100.7"}).client_ip(), "198.51.100.7")   # without the secret the header is ignored

    def test_the_old_address_sends_pages_on_and_keeps_the_api(self):
        f = Fake("/teach.html?x=1"); self.assertTrue(f._canonical()); self.assertEqual(f.sent, (308, {"Location": "https://www.felixahealth.com/master/teach.html?x=1"}))
        for p in ("/api/license/status", "/api/contribute/config", "/healthz"): self.assertFalse(Fake(p)._canonical())
        self.assertFalse(Fake("/", **PROXY)._canonical())                         # the pass-through itself is served
        os.environ.pop("HERMIT_PROXY_SECRET"); self.assertFalse(Fake("/")._canonical())    # no secret yet: no redirect, so the move cannot loop


if __name__ == "__main__": unittest.main()
