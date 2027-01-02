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
            self.assertEqual(ec.tester_reader("claude_cli"), ("claude_login", {"key": "claude_cli", "model": "haiku"}))
            self.assertEqual(ec.tester_reader("ollama")[0], "hermit_engine"); self.assertEqual(ec.tester_reader("rules")[0], "word_rules")
            self.assertIsNone(ec.tester_reader("openai")); self.assertIsNone(ec.tester_reader("anthropic")); self.assertIsNone(ec.tester_reader(None))
        with mock.patch.object(ec, "_get", return_value=eng), mock.patch.object(ec, "login_status", return_value={"logged_in": False}), mock.patch.dict(os.environ, {"HERMIT_CLAUDE_LOGIN": "1"}):
            self.assertIsNone(ec.tester_reader("claude_cli"))                    # signed out: no pick, the owner's reader stays
        with mock.patch.object(ec, "_get", return_value=eng), mock.patch.object(ec, "login_status", return_value={"logged_in": True}), mock.patch.dict(os.environ, {"HERMIT_CLAUDE_LOGIN": "0"}):
            self.assertIsNone(ec.tester_reader("claude_cli"))                    # switched off by the owner

    def test_the_openai_login_is_a_testers_pick_only_when_switched_on_and_signed_in(self):
        import engine_connector as ec
        from unittest import mock
        eng = {"engines": [{"key": "codex_cli", "available": True}, {"key": "rules", "available": True}]}
        with mock.patch.object(ec, "_get", return_value=eng), mock.patch.object(ec, "_engine", side_effect=lambda k: {"key": k}), \
             mock.patch.object(ec, "login_status", return_value={"logged_in": True}), mock.patch.object(ec, "_codex_login_on", return_value=True):
            self.assertEqual(ec.tester_reader("codex_cli"), ("codex_login", {"key": "codex_cli"}))
        with mock.patch.object(ec, "_get", return_value=eng), mock.patch.object(ec, "login_status", return_value={"logged_in": False}), mock.patch.object(ec, "_codex_login_on", return_value=True):
            self.assertIsNone(ec.tester_reader("codex_cli"))                     # signed out
        with mock.patch.object(ec, "_get", return_value=eng), mock.patch.object(ec, "_codex_login_on", return_value=False):
            self.assertIsNone(ec.tester_reader("codex_cli"))                     # switched off by the owner

    def test_a_customer_is_never_read_through_a_sign_in_login(self):
        import engine_connector as ec
        from unittest import mock
        for login in ("claude_login", "codex_login"):
            with mock.patch.object(ec, "status", return_value={"connected": True, "engine": login}):
                self.assertEqual(ec.reader_for_app(), ("word_rules", {"key": "rules"}))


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


class ForgotPassword(unittest.TestCase):
    def test_the_reset_mail_holds_the_link_and_needs_mail_to_be_on(self):
        import mailer
        from unittest import mock
        sent = []
        env = {"HERMIT_SMTP_HOST": "smtp.example.com", "HERMIT_MAIL_FROM": "Felixa <no-reply@example.com>", "HERMIT_PUBLIC_URL": "https://master.example.com"}
        with mock.patch.dict(os.environ, env), mock.patch.object(mailer, "_send", side_effect=sent.append):
            self.assertTrue(mailer.reset_password("a@b.co", "/reset.html?token=abc123"))
        self.assertIn("https://master.example.com/reset.html?token=abc123", sent[0].get_body(("plain",)).get_content()); self.assertEqual(sent[0]["To"], "a@b.co")
        with mock.patch.dict(os.environ, {"HERMIT_SMTP_HOST": "", "HERMIT_MAIL_FROM": "", "HERMIT_PUBLIC_URL": ""}):
            self.assertFalse(mailer.reset_password("a@b.co", "/reset.html?token=abc123"))      # no mail set up: nothing is sent

    def test_a_reset_link_works_once(self):
        import auth
        store.put_owner("lost@x.dev", auth.hash_password("Old-password-1"), None, is_owner=False)
        tok = auth.new_token(); store.create_reset("lost@x.dev", auth.token_hash(tok), hours=2)
        self.assertEqual(store.read_reset(auth.token_hash(tok)), "lost@x.dev")
        self.assertEqual(store.complete_reset(auth.token_hash(tok), auth.hash_password("New-password-2"), None), "lost@x.dev")
        self.assertIsNone(store.read_reset(auth.token_hash(tok)))
        self.assertTrue(auth.check_password("New-password-2", store.get_owner("lost@x.dev")["pw_hash"]))


class ChosenCode(unittest.TestCase):
    def test_a_chosen_short_code_opens_its_organization_only(self):
        a = store.create_org("Code Co A"); b = store.create_org("Code Co B")
        store.set_app_code(a, " 1111 "); g0 = store.app_code_generation(a)
        self.assertEqual(store.org_for_app_code("1111"), (a, g0)); self.assertEqual(store.app_code(a), "1111")
        self.assertIsNone(store.org_for_app_code("2222")); self.assertIsNone(store.org_for_app_code("111"))     # under 4 characters never matches
        store.set_app_code(b, "1111-b"); self.assertEqual(store.org_for_app_code("1111")[0], a)
        store.regenerate_app_code(a); self.assertIsNone(store.org_for_app_code("1111"))                          # a new code ends the old one
        with self.assertRaises(ValueError): store.set_app_code(a, "123")

    def test_one_passkey_for_master_and_the_hermit_page(self):
        import passkey
        self.assertEqual(passkey.rp_for("hermit.felixahealth.com:443", "felixahealth.com"), "felixahealth.com")
        self.assertEqual(passkey.rp_for("app.felixahealth.com", "felixahealth.com"), "felixahealth.com")
        self.assertEqual(passkey.rp_for("evil-felixahealth.com", "felixahealth.com"), "evil-felixahealth.com")   # another domain keeps its own
        self.assertEqual(passkey.rp_for("localhost:8831", ""), "localhost")


class StaySignedIn(unittest.TestCase):
    def test_the_test_code_does_not_sign_people_out_at_every_restart(self):
        import server
        from unittest import mock
        with mock.patch.dict(os.environ, {"HERMIT_APP_CODE": "Restart Co=4321"}):
            self.assertTrue(server.bootstrap_app_code())
            oid = store.find_org("Restart Co"); g1 = store.app_code_generation(oid)
            server.bootstrap_app_code(); server.bootstrap_app_code()                    # two more restarts
            self.assertEqual(store.app_code_generation(oid), g1)                       # the generation, and so everyone's session, is unchanged
        with mock.patch.dict(os.environ, {"HERMIT_APP_CODE": "Restart Co=8765"}):
            server.bootstrap_app_code(); self.assertEqual(store.app_code_generation(oid), g1 + 1)       # a different code does end the old sessions

    def test_the_hermit_page_cookie_lasts_like_masters_and_renews_in_use(self):
        org = store.create_org("Renew Co"); store.app_code(org); gen = store.app_code_generation(org)
        self.assertGreaterEqual(gateway.LIFE, 30 * 86400)
        old = Stub("hg_session=" + gateway.make_cookie(org, gen, gateway.LIFE - 3 * 86400))     # three days used
        self.assertEqual(gateway.session(old), org); self.assertIn("hg_session=", getattr(old, "_gate_renew", ("", ""))[1])
        fresh = Stub("hg_session=" + gateway.make_cookie(org, gen)); gateway.session(fresh); self.assertFalse(getattr(fresh, "_gate_renew", None))
        short = Stub("hg_session=" + gateway.make_cookie(org, gen, 12 * 3600)); gateway.session(short); self.assertFalse(getattr(short, "_gate_renew", None))


class Choice(unittest.TestCase):
    """A sign-in login is chosen by a testing organization only; a customer's pick of one is dropped and the owner's reader reads, for an upload and a source alike. (Paid engines: test_paid_engines.py.)"""
    def setUp(self):
        self.org = store.create_org("Choice Co")

    def send(self, path, asked):
        import io, json
        from unittest import mock
        import engine_connector as ec
        sent = {}
        def proxy(h, method, target, body=None, inspect=None): sent["body"] = json.loads(body)
        raw = json.dumps(asked).encode()
        h = Stub(); h.command = "POST"; h.path = path
        pick = lambda key, model=None: ("claude_login", {"key": "claude_cli", "reader": "hermit", "model": model or "sonnet"}) if key == "claude_cli" else None
        with mock.patch.object(gateway, "who", return_value=(self.org, "x")), mock.patch.object(gateway, "_body", return_value=raw), mock.patch.object(gateway, "_proxy", side_effect=proxy), \
             mock.patch.object(gateway, "_owns", return_value=True), mock.patch.object(gateway, "_reads_blocked", return_value=None), mock.patch.object(store, "access", return_value=None), \
             mock.patch.object(store, "family_for", return_value="hermit"), mock.patch.object(ec, "families", return_value=["hermit"]), \
             mock.patch.object(ec, "reader_for_app", return_value=("hermit_engine", {"key": "ollama"})), mock.patch.object(ec, "tester_reader", side_effect=pick):
            gateway.handle(h)
        return sent["body"]

    ASK = {"upload_id": "up_1", "engine": {"key": "claude_cli", "model": "sonnet"}, "alongside": "ollama"}

    def test_a_customer_never_chooses(self):
        got = self.send("/api/analyse", self.ASK)
        self.assertEqual(got["engine"], {"key": "ollama"}); self.assertNotIn("alongside", got)
        got = self.send("/api/sources/up_1/analyse", self.ASK)
        self.assertEqual(got["engine"], {"key": "ollama"}); self.assertNotIn("alongside", got)              # a source is read by the same reader as an uploaded file

    def test_a_testing_organization_chooses_claude_with_ollama_beside_it(self):
        store.set_test_readers(self.org, True)
        for path in ("/api/analyse", "/api/sources/up_1/analyse"):
            got = self.send(path, self.ASK)
            self.assertEqual((got["engine"]["key"], got["engine"]["model"], got["alongside"]), ("claude_cli", "sonnet", "ollama"))

if __name__ == "__main__": unittest.main()
