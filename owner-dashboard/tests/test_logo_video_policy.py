"""The Felixa Infinity logo on Master's sign-in pages is a video inside felixa-infinity.js, set as a data: address. Master sends every answer with a Content-Security-Policy, and a policy with no media-src falls back
to default-src 'self', which blocks that video: the browser shows the still poster image and writes an error to the console. This checks that the pages which load the script come with a policy that lets the video in,
and that the rest of the policy stays as strict as it was."""
import http.client, os, sys, tempfile, threading, unittest
from pathlib import Path
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server
from http.server import ThreadingHTTPServer

WEB = Path(__file__).resolve().parent.parent / "web"
SIGNIN_PAGES = ("login.html", "reset.html", "accept.html")           # public: they answer without a session


def directives(csp):
    """{'default-src': ["'self'"], ...} from the value of a Content-Security-Policy header."""
    return {p.split()[0]: p.split()[1:] for p in (x.strip() for x in csp.split(";")) if p}


class LogoVideoPolicy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()

    def get(self, name):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("GET", "/" + name); r = c.getresponse(); r.read(); out = (r.status, r.getheader("Content-Security-Policy") or ""); c.close(); return out

    def test_the_sign_in_pages_load_the_logo_script(self):
        for name in SIGNIN_PAGES + ("account.html",):                 # the welcome screen is the still logo and the name, on every Master page
            h = (WEB / name).read_text(encoding="utf-8"); self.assertIn("felixa-master-logo.webp", h, name); self.assertIn("Felixa Master</h1>", h, name); self.assertNotIn("<video", h, name); self.assertNotIn("felixa-infinity.js", h, name)

    def test_the_policy_that_comes_with_them_lets_the_logo_video_in(self):
        for name in SIGNIN_PAGES:
            s, csp = self.get(name); self.assertEqual(s, 200, name)
            self.assertEqual(directives(csp).get("media-src"), ["'self'", "data:"], name + ": " + csp)

    def test_the_rest_of_the_policy_stays_strict(self):
        s, csp = self.get("reset.html"); d = directives(csp); self.assertEqual(s, 200)
        self.assertEqual([d[k] for k in ("default-src", "script-src", "style-src", "frame-ancestors", "base-uri", "form-action")], [["'self'"], ["'self'"], ["'self'"], ["'none'"], ["'none'"], ["'self'"]])
        self.assertEqual(d["img-src"], ["'self'", "data:"])
        self.assertNotIn("'unsafe-inline'", csp); self.assertNotIn("'unsafe-eval'", csp)


if __name__ == "__main__":
    unittest.main()
