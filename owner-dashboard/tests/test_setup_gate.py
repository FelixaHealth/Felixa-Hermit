"""The setup gate and the engine the master assigns (docs/SETUP_GATE_API.md): a website request creates the organisation held; nothing is released until the owner confirms the setup."""
import os, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_license import Base, ORIGIN, DAY
import config, store, licensing as L, mailer

SETUP = {"engine": "engine", "features": {"live": False, "predictive": False}, "limits": {"week": 5, "month": 20, "year": 100}, "trial_days": 21,
         "price_cents": 4900, "price_period": "month", "currency": "eur", "pay_note": "Invoice by e-mail"}


class Gate(Base):
    def ask(self, **kw):
        body = {"name": "Bo Test", "email": f"bo{time.time_ns()}@example.com", "org_name": f"Gate Ltd {time.time_ns()}", **kw}
        s, d, _ = self.call("POST", "/api/license/request", body); self.assertEqual(s, 201, d); return body, d

    def decide(self, rid, decision="approve", **kw): return self.call("POST", "/api/license/admin/requests/decide", {"request_id": rid, "decision": decision, **kw}, headers=self.owner())
    def confirm(self, org, setup, **kw): return self.call("POST", "/api/license/admin/setup/confirm", {"org_id": org, "setup": setup, **kw}, headers=self.owner())
    def poll(self, d): return self.call("GET", f"/api/license/request/{d['request_id']}?secret={d['poll_secret']}")[1]
    def overview(self): return {o["org_id"]: o for o in self.call("GET", "/api/license/admin/overview", headers=self.owner())[1]["orgs"]}
    def reqrow(self, rid): return [r for r in self.call("GET", "/api/license/admin/requests", headers=self.owner())[1]["requests"] if r["id"] == rid][0]
    def mails(self, to): return [m for m in self.outbox() if m["to"] == to]
    def held(self):
        body, d = self.ask(); s, a, _ = self.decide(d["request_id"]); self.assertEqual(s, 200, a); return body, d, a


class Approve(Gate):
    def test_approve_with_a_setup_releases_the_code_and_applies_everything(self):
        self.clock(self.t); body, d = self.ask()
        s, a, _ = self.decide(d["request_id"], setup=SETUP); self.assertEqual(s, 200, a)
        self.assertTrue(a["released"]); self.assertEqual(a["status"], "approved"); self.assertRegex(a["code"], r"^[A-HJ-NP-Z2-9]{12}$")
        o = self.overview()[a["org_id"]]
        self.assertEqual((o["engine"], o["setup"], o["state"]), ("engine", "ready", "trial"))
        self.assertEqual(o["trial_ends"], self.t + 21 * DAY); self.assertEqual(o["limits"], {"week": 5, "month": 20, "year": 100})
        self.assertEqual((o["price_cents"], o["price_period"], o["currency"], o["pay_note"]), (4900, "month", "EUR", "Invoice by e-mail"))
        self.assertFalse(o["features"]["live"]); self.assertFalse(o["features"]["predictive"]); self.assertTrue(o["features"]["analysis"])
        m = self.mails(body["email"]); self.assertEqual(len(m), 1); self.assertIn(a["code"], m[0]["body"])
        self.assertNotIn("Hermit engine", m[0]["body"]); self.assertIn("all except Live", m[0]["body"]); self.assertIn("Predictive forecast", m[0]["body"]); self.assertIn("Trial until", m[0]["body"]); self.assertIn("49.00 EUR per month", m[0]["body"])
        p = self.poll(d); self.assertEqual((p["status"], p["code"]), ("approved", a["code"]))
        act = self.call("POST", "/api/license/activate", {"code": a["code"]})[1]
        self.assertEqual((act["engine"], act["state"]), ("engine", "trial")); self.assertFalse(act["features"]["live"]); self.assertEqual(act["limits"]["week"], 5)
        self.assertEqual(self.status(act["token"])["engine"], "engine")

    def test_an_empty_setup_releases_with_the_master_defaults(self):
        _, d = self.ask(); a = self.decide(d["request_id"], setup={})[1]; self.assertTrue(a["released"])
        o = self.overview()[a["org_id"]]; self.assertEqual((o["engine"], o["setup"]), ("engine_claude", "ready")); self.assertEqual(o["limits"], {"week": 10, "month": 30, "year": 200})

    def test_approve_without_a_setup_holds_everything_back(self):
        body, d, a = self.held()
        self.assertEqual((a["status"], a["released"]), ("reviewing", False)); self.assertNotIn("code", a)
        self.assertEqual(self.mails(body["email"]), [])
        self.assertEqual(self.poll(d), {"status": "pending"})
        r = self.reqrow(d["request_id"]); self.assertEqual((r["status"], r["org_id"]), ("reviewing", a["org_id"])); self.assertIsNone(r["code"])
        o = self.overview()[a["org_id"]]
        self.assertEqual((o["state"], o["reason"], o["setup"]), ("setup", "awaiting_setup", "pending")); self.assertIsNone(o["trial_ends"]); self.assertEqual(o["engine"], "engine_claude")
        with L._db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM lic_codes WHERE org_id=?", (a["org_id"],)).fetchone()[0], 0)
            self.assertEqual(c.execute("SELECT status FROM orgs WHERE id=?", (a["org_id"],)).fetchone()[0], "Trial")

    def test_hold_true_with_a_setup_is_refused_and_so_is_a_second_decision(self):
        _, d = self.ask(); self.assertEqual(self.decide(d["request_id"], hold=True, setup={})[0], 400)
        self.assertEqual(self.decide(d["request_id"], hold="yes")[0], 400)
        s, a, _ = self.decide(d["request_id"], hold=True); self.assertEqual((s, a["released"]), (200, False))
        self.assertEqual(self.decide(d["request_id"])[0], 409); self.assertEqual(self.decide(d["request_id"], setup={})[0], 409)

    def test_a_held_organisation_cannot_be_activated_or_given_a_code(self):
        _, d, a = self.held()
        self.assertEqual(self.call("POST", "/api/license/admin/code", {"org_id": a["org_id"]}, headers=self.owner())[0], 409)
        self.assertEqual(self.call("POST", "/api/license/activate", {"code": "ABCDEFGHJKLM"})[0], 404)
        s, _, _ = self.call("POST", "/api/license/admin/set", {"org_id": a["org_id"], "trial_ends": self.t + 99 * DAY}, headers=self.owner()); self.assertEqual(s, 200)
        o = self.overview()[a["org_id"]]; self.assertEqual((o["state"], o["setup"]), ("setup", "pending"))          # dates alone do not release it

    def test_a_held_organisation_makes_no_lock_event_and_is_not_paused(self):
        _, d, a = self.held(); self.overview()
        kinds = [e["kind"] for e in self.events() if e["org_id"] == a["org_id"]]; self.assertEqual(kinds, ["setup"]); self.assertNotIn("locked", kinds)
        self.assertEqual([m for m in self.outbox() if "locked" in m["subject"].lower() and a["org_id"] in m["body"]], [])

    def test_a_bad_setup_is_400_and_creates_nothing(self):
        _, d = self.ask(); before = len(self.overview())
        for bad in ["x", [], {"engine": "magic"}, {"features": {"nope": True}}, {"features": {"live": "no"}}, {"limits": {"day": 1}}, {"limits": {"week": -1}}, {"limits": []}, {"trial_days": 0}, {"trial_days": 4000},
                    {"trial_days": True}, {"price_cents": -5}, {"price_period": "week"}, {"currency": "EURO"}, {"pay_note": "x" * 501}, {"surprise": 1}]:
            self.assertEqual(self.decide(d["request_id"], setup=bad)[0], 400, bad)
        self.assertEqual(len(self.overview()), before); self.assertEqual(self.poll(d), {"status": "pending"})

    def test_an_existing_ready_organisation_still_gets_a_code_as_before(self):
        org = self.signup()["org_id"]; body, d = self.ask(); s, a, _ = self.decide(d["request_id"], org_id=org); self.assertEqual((s, a["org_id"], a["released"]), (200, org, True))
        self.assertEqual(len(self.mails(body["email"])), 1)
        _, e = self.ask(); self.assertEqual(self.decide(e["request_id"], org_id=org, hold=True)[0], 400)
        _, f = self.ask(); a = self.decide(f["request_id"], org_id=org, setup={"engine": "engine_claude"})[1]; self.assertEqual(self.overview()[org]["engine"], "engine_claude")

    def test_deny_of_a_held_request_removes_the_waiting_organisation(self):
        body, d, a = self.held(); s, r, _ = self.decide(d["request_id"], "deny"); self.assertEqual((s, r["status"]), (200, "denied"))
        self.assertNotIn(a["org_id"], self.overview()); self.assertEqual(self.poll(d), {"status": "denied"}); self.assertEqual(self.mails(body["email"]), [])
        self.assertEqual(self.confirm(a["org_id"], {})[0], 404)


class Confirm(Gate):
    def test_confirm_releases_trial_from_now_code_and_mail(self):
        body, d, a = self.held(); t2 = self.t + 3 * DAY; self.clock(t2)
        s, r, _ = self.confirm(a["org_id"], SETUP); self.assertEqual(s, 200, r); self.assertEqual((r["released"], r["code_sent"]), (True, True)); self.assertNotIn("code", r)
        o = self.overview()[a["org_id"]]
        self.assertEqual((o["state"], o["setup"], o["engine"]), ("trial", "ready", "engine")); self.assertEqual(o["trial_ends"], t2 + 21 * DAY); self.assertEqual(o["limits"]["month"], 20)
        self.assertFalse(o["features"]["live"])
        m = self.mails(body["email"]); self.assertEqual(len(m), 1); self.assertNotIn("Hermit engine", m[0]["body"]); self.assertIn("Your code: ", m[0]["body"]); self.assertEqual(m[0]["subject"], "Your Felixa Hermit access is approved")
        p = self.poll(d); self.assertEqual(p["status"], "approved"); code = p["code"]; self.assertIn(code, m[0]["body"])
        self.assertEqual(self.reqrow(d["request_id"])["status"], "approved")
        act = self.call("POST", "/api/license/activate", {"code": code}); self.assertEqual(act[0], 200); self.assertEqual(act[1]["engine"], "engine")
        ev = [e for e in self.events() if e["org_id"] == a["org_id"] and e["kind"] == "setup"]; self.assertEqual(len(ev), 2); self.assertIn("is set up", ev[0]["text"])
        with store.db() as c:
            self.assertTrue(c.execute("SELECT 1 FROM audit WHERE action='lic.setup_confirm' AND org_id=?", (a["org_id"],)).fetchone())
            self.assertEqual(c.execute("SELECT status FROM orgs WHERE id=?", (a["org_id"],)).fetchone()[0], "Trial")
        self.assertEqual([e["kind"] for e in self.events() if e["org_id"] == a["org_id"] and e["kind"] in ("locked", "unlocked")], [])

    def test_confirm_keeps_what_the_owner_set_while_waiting_for_fields_that_are_left_out(self):
        _, d, a = self.held(); self.admin_set(a["org_id"], engine="engine_claude", limits={"week": 3}, price_cents=100, price_period="year")
        self.assertEqual(self.confirm(a["org_id"], {"trial_days": 7})[0], 200)
        o = self.overview()[a["org_id"]]; self.assertEqual((o["engine"], o["limits"]["week"], o["price_cents"], o["price_period"]), ("engine_claude", 3, 100, "year"))

    def test_confirm_on_a_ready_organisation_is_409_and_an_unknown_one_404(self):
        org = self.signup()["org_id"]; self.assertEqual(self.confirm(org, {})[0], 409); self.assertEqual(self.confirm("nope", {})[0], 404)
        _, d, a = self.held(); self.assertEqual(self.confirm(a["org_id"], {})[0], 200); self.assertEqual(self.confirm(a["org_id"], {})[0], 409)
        self.assertEqual(self.call("POST", "/api/license/admin/setup/confirm", {"org_id": org}, headers=self.owner())[0], 409)

    def test_confirm_needs_a_valid_setup_object(self):
        _, d, a = self.held()
        self.assertEqual(self.call("POST", "/api/license/admin/setup/confirm", {"org_id": a["org_id"]}, headers=self.owner())[0], 400)
        for bad in ["x", {"engine": "nope"}, {"trial_days": 0}]: self.assertEqual(self.confirm(a["org_id"], bad)[0], 400, bad)
        self.assertEqual(self.overview()[a["org_id"]]["setup"], "pending"); self.assertEqual(self.mails(_["email"]), [])

    def test_confirm_without_an_address_returns_the_code_to_the_owner(self):
        org = f"nomail-{time.time_ns()}"
        with L._db() as c:
            c.execute("INSERT INTO orgs(id,name,region,plan,status,created) VALUES(?,?,?,?,?,?)", (org, "No Mail Co", "EU", "Trial", "Trial", self.t)); L.ensure_license(org, c, hold=True)
        s, r, _ = self.confirm(org, {}); self.assertEqual(s, 200); self.assertFalse(r["code_sent"]); self.assertRegex(r["code"], r"^[A-HJ-NP-Z2-9]{12}$")
        self.assertEqual(self.call("POST", "/api/license/activate", {"code": r["code"]})[0], 200)


class Engine(Gate):
    def test_status_and_overview_carry_the_engine(self):
        d = self.signup(); self.assertEqual(d["engine"], "engine_claude"); st = self.status(d["token"]); self.assertEqual(st["engine"], "engine_claude")
        self.assertEqual(self.overview()[d["org_id"]]["engine"], "engine_claude")
        self.assertEqual(self.admin_set(d["org_id"], engine="claude_login")["engine"], "claude_login"); self.assertEqual(self.status(d["token"])["engine"], "claude_login")
        self.assertEqual(self.admin_set(d["org_id"], engine="engine")["engine"], "engine")
        with store.db() as c: self.assertTrue(c.execute("SELECT 1 FROM audit WHERE action='lic.set' AND org_id=? AND target LIKE '%engine%'", (d["org_id"],)).fetchone())

    def test_an_unknown_reader_is_400(self):
        d = self.signup()
        for bad in ["magic", "", None, 5, ["engine"]]:
            s, e, _ = self.call("POST", "/api/license/admin/set", {"org_id": d["org_id"], "engine": bad}, headers=self.owner()); self.assertEqual(s, 400, bad)
        self.assertEqual(self.status(d["token"])["engine"], "engine_claude")

    def test_the_master_default_decides_for_new_organisations_only(self):
        old = self.signup()
        s, r, _ = self.call("POST", "/api/license/admin/settings", {"default_engine": "claude_login"}, headers=self.owner()); self.assertEqual((s, r["default_engine"]), (200, "claude_login"))
        self.assertEqual(self.call("POST", "/api/license/admin/settings", {"default_engine": "magic"}, headers=self.owner())[0], 400)
        self.assertEqual(self.call("GET", "/api/license/admin/overview", headers=self.owner())[1]["default_engine"], "claude_login")
        new = self.signup(); self.assertEqual(new["engine"], "claude_login"); self.assertEqual(self.status(old["token"])["engine"], "engine_claude")
        _, d, a = self.held(); self.assertEqual(self.overview()[a["org_id"]]["engine"], "claude_login")
        self.call("POST", "/api/license/admin/settings", {"default_engine": "engine"}, headers=self.owner()); self.assertEqual(self.signup()["engine"], "engine")

    def test_the_environment_default_is_used_until_the_owner_saves_one(self):
        old = config.DEFAULT_ENGINE
        try:
            config.DEFAULT_ENGINE = "engine"; self.assertEqual(self.signup()["engine"], "engine")
        finally: config.DEFAULT_ENGINE = old
        self.assertEqual(self.call("GET", "/api/license/admin/overview", headers=self.owner())[1]["engine_keys"], ["claude_login", "engine", "engine_claude"])

    def test_an_unknown_word_in_the_environment_falls_back_to_engine_claude(self):
        import subprocess
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for word, want in [("Magic", "engine_claude"), (" ENGINE ", "engine"), ("engine_claude", "engine_claude"), ("", "engine_claude")]:
            out = subprocess.run([sys.executable, "-c", "import config; print(config.DEFAULT_ENGINE)"], cwd=here, capture_output=True, text=True, env={**os.environ, "HERMIT_DEFAULT_ENGINE": word}).stdout.strip()
            self.assertEqual(out, want, word)

    def test_old_rows_become_ready_and_claude_login(self):
        import sqlite3
        path = os.path.join(os.environ["HERMIT_DATA"], "old-" + str(time.time_ns()) + ".db")
        k = config.DB_PATH
        try:
            db = sqlite3.connect(path); db.executescript("""CREATE TABLE orgs(id TEXT PRIMARY KEY, name TEXT, region TEXT, plan TEXT, status TEXT, created INTEGER);
              CREATE TABLE licenses(org_id TEXT PRIMARY KEY REFERENCES orgs(id) ON DELETE CASCADE, created INTEGER NOT NULL, trial_ends INTEGER, paid_until INTEGER, suspended INTEGER NOT NULL DEFAULT 0,
              limit_week INTEGER, limit_month INTEGER, limit_year INTEGER, price_cents INTEGER NOT NULL DEFAULT 0, price_period TEXT, currency TEXT NOT NULL DEFAULT 'USD', next_charge INTEGER,
              pay_note TEXT NOT NULL DEFAULT '', contact_email TEXT NOT NULL DEFAULT '', contact_name TEXT NOT NULL DEFAULT '', last_state TEXT, features TEXT);
              INSERT INTO orgs VALUES('old','Old Co','EU','Trial','Trial',1); INSERT INTO licenses(org_id, created, trial_ends) VALUES('old', 1, 2000000000);""")
            db.commit(); db.close()
            L._READY.discard(path); config.DB_PATH = path
            with L._db() as c:
                r = c.execute("SELECT engine, setup FROM licenses WHERE org_id='old'").fetchone(); self.assertEqual((r["engine"], r["setup"]), ("claude_login", "ready"))
                self.assertEqual(L.compute(c.execute("SELECT * FROM licenses").fetchone(), 5)[0], "trial")
        finally:
            config.DB_PATH = k; L._READY.discard(path)


class Signup(Gate):
    def test_the_in_app_signup_is_unchanged(self):
        d = self.signup(); self.assertEqual(d["state"], "trial"); self.assertIsNotNone(d["trial_ends"]); self.assertEqual(d["engine"], "engine_claude")
        self.assertTrue([m for m in self.outbox() if m["to"] == "master@example.com" and "New Hermit workspace" in m["subject"]])
        o = self.overview()[d["org_id"]]; self.assertEqual((o["setup"], o["state"]), ("ready", "trial"))


class Auth(Gate):
    def test_owner_only_and_csrf(self):
        _, d, a = self.held()
        for body in [{"org_id": a["org_id"], "setup": {}}]:
            self.assertEqual(self.call("POST", "/api/license/admin/setup/confirm", body)[0], 401)
            self.assertEqual(self.call("POST", "/api/license/admin/setup/confirm", body, headers=self.viewer())[0], 403)
            self.assertEqual(self.call("POST", "/api/license/admin/setup/confirm", body, headers={**self.owner(), "Origin": "https://evil.example.org"})[0], 403)
        self.assertEqual(self.call("POST", "/api/license/admin/settings", {"default_engine": "engine"}, headers=self.viewer())[0], 403)
        self.assertEqual(self.overview()[a["org_id"]]["setup"], "pending")

    def test_the_route_is_404_while_the_layer_is_off(self):
        config.LICENSE = False; self.assertEqual(self.call("POST", "/api/license/admin/setup/confirm", {"org_id": "x", "setup": {}}, headers=self.owner())[0], 404)


class CustomerMail(Gate):
    def approved_mail(self):
        body, d = self.ask(); s, a, _ = self.decide(d["request_id"], setup=SETUP); self.assertEqual(s, 200, a)
        m = self.mails(body["email"]); self.assertEqual(len(m), 1); return m[0]["body"], a["code"]

    def test_mail_has_the_app_link_when_one_is_set(self):
        old = config.APP_LINK; config.APP_LINK = "https://www.example.com/hermit/?master=https://master.example.com"
        try: text, code = self.approved_mail()
        finally: config.APP_LINK = old
        self.assertIn("Open the app: https://www.example.com/hermit/?master=https://master.example.com\nThen choose \"I have a code\"", text)
        self.assertLess(text.index(code), text.index("Open the app:"))

    def test_mail_has_no_link_line_when_none_is_set_and_never_a_local_address(self):
        old = config.APP_LINK; config.APP_LINK = ""
        try: text, _ = self.approved_mail()
        finally: config.APP_LINK = old
        self.assertIn("Open the app, choose \"I have a code\" and enter it.", text); self.assertNotIn("http", text); self.assertNotIn("127.0.0.1", text)

    def test_mail_ends_with_a_reply_line_and_a_sign_off(self):
        text, _ = self.approved_mail()
        self.assertTrue(text.endswith("If anything does not work, reply to this e-mail.\n\nBest regards,\nThe Felixa Health team\n"), text[-160:])
        self.assertLess(text.index("Functions:"), text.index("Best regards")); self.assertNotIn("What was set up for you", text)

    def test_the_link_setting_only_accepts_an_http_or_https_address_in_one_piece(self):
        for bad in ("javascript:alert(1)", "www.example.com", "https://a b", "https://a\nBcc: x@y"): self.assertEqual(config._link(bad), "")
        self.assertEqual(config._link(" https://www.example.com/hermit/ "), "https://www.example.com/hermit/")


if __name__ == "__main__":
    unittest.main()
