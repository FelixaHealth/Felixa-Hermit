import os, sys, tempfile, time, unittest
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import gateway, store

class Stub:
    command = "GET"
    def __init__(self, cookie=""): self.headers = {"Cookie": cookie}; self.sent = None
    def _send(self, code, body, ctype, headers=None): self.sent = (code, dict(headers or []).get("Location"), dict(headers or []).get("Set-Cookie", ""))

class Open(unittest.TestCase):
    def setUp(self):
        store.init() if hasattr(store, "init") else None
        self.org = store.create_org("Preview Co"); store.app_code(self.org, create=True)

    def test_a_good_link_signs_in_as_the_organization(self):
        t = gateway.open_token(self.org); h = Stub(); gateway._open(h, "t=" + t)
        self.assertEqual(h.sent[0], 302); self.assertEqual(h.sent[1], "/"); self.assertIn("hg_session=", h.sent[2])
        cookie = h.sent[2].split(";")[0]; self.assertEqual(gateway.session(Stub(cookie)), self.org)

    def test_a_bad_or_old_link_gives_no_cookie(self):
        for q in ("t=", "t=x.1.9999999999.00", "t=" + gateway.open_token(self.org)[:-2] + "00"):
            h = Stub(); gateway._open(h, q); self.assertEqual(h.sent[1], "/login.html"); self.assertNotIn("hg_session=", h.sent[2])
        old = gateway.open_token(self.org); real = time.time
        try:
            time.time = lambda: real() + 300; h = Stub(); gateway._open(h, "t=" + old); self.assertEqual(h.sent[1], "/login.html")
        finally: time.time = real

    def test_a_new_code_ends_old_links(self):
        t = gateway.open_token(self.org); store.regenerate_app_code(self.org)
        h = Stub(); gateway._open(h, "t=" + t); self.assertEqual(h.sent[1], "/login.html")

if __name__ == "__main__": unittest.main()
