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


class PerApp(unittest.TestCase):
    def test_counts_are_kept_per_app(self):
        h0, c0, a0 = store.activity(30, "hermit"), store.activity(30, "phantom"), store.activity(30)      # other tests may have left numbers: compare changes
        oid = store.create_org("Apps Co"); store.add_workplace(oid, "Main", 5)
        store.record_stats(oid, "Main", 10, 1, 1, 0, 0)                          # an older caller: no app means the Hermit app
        store.record_stats(oid, "Main", 20, 2, 2, 1, 0, app="phantom")
        store.record_event("install", "aaaa1111bbbb2222", "web", "", None, None, app="phantom")
        h, c, a = store.activity(30, "hermit"), store.activity(30, "phantom"), store.activity(30)
        self.assertEqual(c["runs"] - c0["runs"], 1); self.assertEqual(c["flags"] - c0["flags"], 5); self.assertEqual(c["installs"] - c0["installs"], 1)
        self.assertEqual(h["runs"] - h0["runs"], 1); self.assertEqual(h["installs"] - h0["installs"], 0)
        self.assertEqual(a["runs"] - a0["runs"], 2)

    def test_an_unknown_app_is_refused(self):
        oid = store.create_org("Apps Two"); store.add_workplace(oid, "Main", 1)
        with self.assertRaises(ValueError): store.record_stats(oid, "Main", 1, 0, 0, 0, 0, app="other")
        with self.assertRaises(ValueError): store.activity(30, "other")

    def test_the_old_name_still_counts_as_phantom(self):
        oid = store.create_org("Alias Co"); store.add_workplace(oid, "Main", 1)
        c0 = store.activity(30, "phantom"); store.record_stats(oid, "Main", 3, 0, 0, 0, 0, app="community")
        self.assertEqual(store.activity(30, "phantom")["runs"] - c0["runs"], 1)


class Renew(unittest.TestCase):
    def test_a_session_in_use_renews_itself(self):
        import time as _t
        store.add_session("tok_renew", "renew@x.dev", 24 * 30)                           # 30 days
        with store.db() as c: c.execute("UPDATE sessions SET expires=? WHERE token_hash='tok_renew'", (int(_t.time()) + 3 * 24 * 3600,))   # three days left
        self.assertTrue(store.refresh_session("tok_renew", 24 * 30))
        with store.db() as c: left = c.execute("SELECT expires FROM sessions WHERE token_hash='tok_renew'").fetchone()[0] - int(_t.time())
        self.assertGreater(left, 29 * 24 * 3600)
        self.assertFalse(store.refresh_session("tok_renew", 24 * 30))                    # used again at once: nothing to renew
        self.assertFalse(store.refresh_session("no_such_token", 24))                     # an unknown token stays unknown


class CodeOptional(unittest.TestCase):
    def test_the_code_switch_is_kept_per_account(self):
        import auth
        store.put_owner("opt@x.dev", auth.hash_password("A-long-password-1"), auth.new_totp_secret(), is_owner=False)
        self.assertEqual(store.get_owner("opt@x.dev")["totp_off"], 0)                    # asked by default
        store.set_totp_off("opt@x.dev", True); self.assertEqual(store.get_owner("opt@x.dev")["totp_off"], 1)
        store.set_totp_off("opt@x.dev", False); self.assertEqual(store.get_owner("opt@x.dev")["totp_off"], 0)
