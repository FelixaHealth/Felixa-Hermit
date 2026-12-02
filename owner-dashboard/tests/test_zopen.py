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


class Testers(unittest.TestCase):
    def setUp(self):
        self.org = store.create_org("Tester Co")

    def test_the_switch_is_off_by_default_and_remembered(self):
        self.assertFalse(store.test_readers(self.org))
        store.set_test_readers(self.org, True); self.assertTrue(store.test_readers(self.org))
        store.set_test_readers(self.org, False); self.assertFalse(store.test_readers(self.org))

    def test_testers_get_only_the_three_readers(self):
        import engine_connector as ec
        from unittest import mock
        eng = {"engines": [{"key": "claude_cli", "available": True}, {"key": "ollama", "available": True}, {"key": "rules", "available": True}, {"key": "openai", "available": True}]}
        with mock.patch.object(ec, "_get", return_value=eng), mock.patch.object(ec, "_engine", side_effect=lambda k: {"key": k}), \
             mock.patch.object(ec, "login_status", return_value={"logged_in": True}), mock.patch.dict(os.environ, {"HERMIT_CLAUDE_LOGIN": "1"}):
            self.assertEqual(ec.tester_reader("claude_cli"), ("claude_login", {"key": "claude_cli"}))
            self.assertEqual(ec.tester_reader("ollama")[0], "hermit_engine"); self.assertEqual(ec.tester_reader("rules")[0], "word_rules")
            self.assertIsNone(ec.tester_reader("openai")); self.assertIsNone(ec.tester_reader("anthropic")); self.assertIsNone(ec.tester_reader(None))
        with mock.patch.object(ec, "_get", return_value=eng), mock.patch.object(ec, "login_status", return_value={"logged_in": False}), mock.patch.dict(os.environ, {"HERMIT_CLAUDE_LOGIN": "1"}):
            self.assertIsNone(ec.tester_reader("claude_cli"))                    # signed out: no pick, the owner's reader stays
        with mock.patch.object(ec, "_get", return_value=eng), mock.patch.object(ec, "login_status", return_value={"logged_in": True}), mock.patch.dict(os.environ, {"HERMIT_CLAUDE_LOGIN": "0"}):
            self.assertIsNone(ec.tester_reader("claude_cli"))                    # switched off by the owner
