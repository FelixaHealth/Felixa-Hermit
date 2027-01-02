"""Licences: the routes of docs/LICENSE_API.md on the master (trial, caps, ledger, codes, access requests, owner routes, CORS, notices). Made-up organisations, no network."""
import http.client, json, os, sqlite3, sys, tempfile, threading, time, unittest
from http.server import ThreadingHTTPServer
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import auth, config, store, server, licensing as L, mailout as mailer

PW = "correct horse battery"
ORIGIN = "http://127.0.0.1:8797"
EVIL = "https://evil.example.org"
DAY = 86400


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.secret, cls.rsec = auth.new_totp_secret(), auth.new_totp_secret()
        store.put_owner("owner-lic@example.com", auth.hash_password(PW), cls.secret)
        store.put_owner("viewer-lic@example.com", auth.hash_password(PW), cls.rsec, is_owner=False)
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls): cls.httpd.shutdown()

    def setUp(self):
        self.keep = {k: getattr(config, k) for k in ("LICENSE", "SELF_SIGNUP", "AUTO_TRIALS", "CONTRIB_ORIGINS", "MASTER_EMAIL", "MAIL_FROM", "SMTP_HOST", "APP_FILE", "DEFAULT_LIMITS", "TRIAL_DAYS", "STATUS_TTL", "DEFAULT_FEATURES")}
        config.LICENSE = True; config.SELF_SIGNUP = True; config.AUTO_TRIALS = False; config.CONTRIB_ORIGINS = {ORIGIN}; config.MASTER_EMAIL = "master@example.com"; config.MAIL_FROM = "master@example.com"
        config.SMTP_HOST = ""; config.DEFAULT_LIMITS = (10, 30, 200); config.TRIAL_DAYS = 14; config.STATUS_TTL = 3600
        config.APP_FILE = os.path.join(tempfile.mkdtemp(), "none.html")
        self.old_sync, self.old_now, self.old_outbox = L.SYNC_MAIL, L._now, mailer.OUTBOX
        L.SYNC_MAIL = True; mailer.OUTBOX = os.path.join(tempfile.mkdtemp(), "outbox"); L._HITS.clear()
        with L._db() as c:
            c.execute("DELETE FROM lic_settings"); c.execute("DELETE FROM lic_events")
        self.t = int(time.time())
        self.n = 0

    def tearDown(self):
        for k, v in self.keep.items(): setattr(config, k, v)
        L.SYNC_MAIL = self.old_sync; L._now = self.old_now; mailer.OUTBOX = self.old_outbox

    # ---- helpers
    def clock(self, t):
        L._now = lambda: t

    def call(self, method, path, body=None, headers=None, raw=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        h = {"Content-Type": "application/json", **(headers or {})}
        c.request(method, path, raw if raw is not None else (json.dumps(body) if body is not None else None), h)
        r = c.getresponse(); data = r.read(); c.close()
        try: data = json.loads(data)
        except Exception: pass
        return r.status, data, r

    def sign_in(self, email, secret):
        auth._fails.clear(); store.set_totp_last(email, 0)
        s, d, _ = self.call("POST", "/api/login", {"email": email, "password": PW})
        s, d, r = self.call("POST", "/api/login/code", {"ticket": d["ticket"], "code": auth._code(secret, int(time.time()) // 30)}); self.assertEqual(s, 200)
        return {"Cookie": r.getheader("Set-Cookie").split(";")[0]}

    def owner(self): return self.sign_in("owner-lic@example.com", self.secret)
    def session(self, email):                         # a signed-in person made directly: a person who is neither the owner nor chosen for a lab cannot sign in to Master, so the owner-only routes are tried with a session of theirs
        t = auth.new_token(); store.add_session(auth.token_hash(t), email, 12); return {"Cookie": "hermit_session=" + t}
    def viewer(self): return self.session("viewer-lic@example.com")
    def bearer(self, tok): return {"Authorization": "Bearer " + tok}

    def signup(self, name=None, email=None, **kw):
        self.n += 1
        name = name or f"Acme {os.getpid()}-{time.time_ns()}-{self.n}"
        body = {"org_name": name, "contact_name": "Ada Test", "contact_email": email or f"ada{time.time_ns()}@example.com", "region": "EU", **kw}
        s, d, _ = self.call("POST", "/api/license/signup", body); self.assertEqual(s, 201, d); return d

    def admin_set(self, org, **kw):
        s, d, _ = self.call("POST", "/api/license/admin/set", {"org_id": org, **kw}, headers=self.owner()); self.assertEqual(s, 200, d); return d

    def status(self, tok):
        s, d, _ = self.call("GET", "/api/license/status", headers=self.bearer(tok)); self.assertEqual(s, 200, d); return d

    def use(self, tok, n=1, **kw): return self.call("POST", "/api/license/use", {"n": n, **kw}, headers=self.bearer(tok))
    def outbox(self): return mailer.list_outbox()
    def events(self): return self.call("GET", "/api/license/admin/events", headers=self.owner())[1]["events"]


class Off(Base):
    def test_every_route_answers_404_while_the_layer_is_off(self):
        config.LICENSE = False; own = self.owner()
        for m, p in [("GET", "/api/license/config"), ("GET", "/api/license/status"), ("GET", "/api/license/app"), ("GET", "/api/license/request/REQ-ABCDEF?secret=x"),
                     ("POST", "/api/license/signup"), ("POST", "/api/license/activate"), ("POST", "/api/license/use"), ("POST", "/api/license/request"), ("OPTIONS", "/api/license/status")]:
            s, d, _ = self.call(m, p, {} if m == "POST" else None, headers={"Origin": ORIGIN}); self.assertEqual(s, 404, (m, p))
        for m, p in [("GET", "/api/license/admin/overview"), ("POST", "/api/license/admin/set"), ("GET", "/api/license/admin/events")]:
            s, d, _ = self.call(m, p, {} if m == "POST" else None, headers=own); self.assertEqual(s, 404, (m, p))
        s, _, _ = self.call("GET", "/licences.html", headers=own); self.assertEqual(s, 404)
        s, d, _ = self.call("GET", "/api/me", headers=own); self.assertFalse(d["license"])

    def test_nothing_is_written_while_off(self):
        config.LICENSE = False
        with L._db() as c: before = c.execute("SELECT COUNT(*) FROM licenses").fetchone()[0]
        self.call("POST", "/api/license/signup", {"org_name": "X", "contact_name": "Y", "contact_email": "x@example.com", "region": "EU"})
        store.add_org(f"off-{time.time_ns()}", "Off org", "EU")
        with L._db() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM licenses").fetchone()[0], before)


class Config(Base):
    def test_config(self):
        s, d, _ = self.call("GET", "/api/license/config", headers={"Origin": ORIGIN}); self.assertEqual(s, 200)
        self.assertTrue(d["enabled"]); self.assertTrue(d["self_signup"]); self.assertEqual(d["trial_days"], 14); self.assertIn("terms_note", d)

    def test_config_follows_the_switch(self):
        self.call("POST", "/api/license/admin/settings", {"self_signup": False}, headers=self.owner())
        self.assertFalse(self.call("GET", "/api/license/config")[1]["self_signup"])
        self.call("POST", "/api/license/admin/settings", {"self_signup": True}, headers=self.owner())
        self.assertTrue(self.call("GET", "/api/license/config")[1]["self_signup"])

    def test_the_environment_default_is_used_until_the_switch_is_saved(self):
        config.SELF_SIGNUP = False
        self.assertFalse(self.call("GET", "/api/license/config")[1]["self_signup"])


class Signup(Base):
    def test_signup_makes_the_organisation_the_licence_and_a_working_token(self):
        d = self.signup(workplace="Main office"); self.assertEqual(d["state"], "trial"); self.assertGreater(d["trial_ends"], time.time() + 13 * DAY)
        self.assertGreaterEqual(len(d["token"]), 40); self.assertIn("-", d["org_id"] + "-")
        st = self.status(d["token"]); self.assertEqual(st["org_id"], d["org_id"]); self.assertEqual(st["state"], "trial"); self.assertIsNone(st["reason"])
        self.assertEqual(st["limits"], {"week": 10, "month": 30, "year": 200}); self.assertEqual(st["used"], {"week": 0, "month": 0, "year": 0}); self.assertEqual(st["remaining"], {"week": 10, "month": 30, "year": 200})
        self.assertEqual(st["check_again_s"], 3600); self.assertIn("server_time", st); self.assertIn("Trial", st["message"]); self.assertNotIn("app_version", st)
        with store.db() as c:
            self.assertEqual(c.execute("SELECT name FROM workplaces WHERE org_id=?", (d["org_id"],)).fetchone()["name"], "Main office")
            o = c.execute("SELECT * FROM orgs WHERE id=?", (d["org_id"],)).fetchone(); self.assertEqual((o["region"], o["status"]), ("EU", "Trial"))
            self.assertTrue(c.execute("SELECT 1 FROM audit WHERE action='lic.signup' AND org_id=?", (d["org_id"],)).fetchone())

    def test_the_token_is_stored_only_as_a_hash(self):
        d = self.signup()
        with L._db() as c:
            hs = [r[0] for r in c.execute("SELECT token_hash FROM lic_installs")]
        self.assertNotIn(d["token"], hs); self.assertIn(L._thash(d["token"]), hs)

    def test_the_master_is_noticed_by_mail_and_in_the_events(self):
        d = self.signup(name="Notice Ltd", email="n.ada@example.com")
        m = [x for x in self.outbox() if "Notice Ltd" in x["subject"]]; self.assertEqual(len(m), 1); self.assertEqual(m[0]["to"], "master@example.com")
        self.assertIn("n.ada@example.com", m[0]["body"])
        ev = [e for e in self.events() if e["kind"] == "signup" and e["org_id"] == d["org_id"]]; self.assertEqual(len(ev), 1)

    def test_bad_input(self):
        good = {"org_name": "Bad Ltd", "contact_name": "Ada", "contact_email": "bad@example.com", "region": "EU"}
        for k, v in [("org_name", ""), ("org_name", "x" * 81), ("contact_name", ""), ("contact_email", "nope"), ("region", "ASIA"), ("region", None), ("org_name", 5)]:
            L._HITS.clear(); s, d, _ = self.call("POST", "/api/license/signup", {**good, k: v}); self.assertEqual(s, 400, (k, v))
        L._HITS.clear(); self.assertEqual(self.call("POST", "/api/license/signup", raw="nope")[0], 400)
        L._HITS.clear(); self.assertEqual(self.call("POST", "/api/license/signup", raw="[]")[0], 400)

    def test_same_email_twice_is_409(self):
        self.signup(email="dup@example.com")
        s, d, _ = self.call("POST", "/api/license/signup", {"org_name": "Other", "contact_name": "A", "contact_email": "DUP@example.com", "region": "US"}); self.assertEqual(s, 409)

    def test_two_organisations_with_the_same_name_get_different_ids(self):
        a = self.signup(name="Same Name"); b = self.signup(name="Same Name"); self.assertNotEqual(a["org_id"], b["org_id"])

    def test_signup_is_refused_when_the_switch_is_off(self):
        self.call("POST", "/api/license/admin/settings", {"self_signup": False}, headers=self.owner())
        s, d, _ = self.call("POST", "/api/license/signup", {"org_name": "No", "contact_name": "A", "contact_email": "no@example.com", "region": "EU"}); self.assertEqual((s, d["error"]), (403, "self_signup_off"))

    def test_five_per_hour_then_429(self):
        for i in range(5): self.signup()
        s, _, _ = self.call("POST", "/api/license/signup", {"org_name": "Six", "contact_name": "A", "contact_email": "six@example.com", "region": "EU"}); self.assertEqual(s, 429)

    def test_the_trial_length_follows_the_setting(self):
        config.TRIAL_DAYS = 3; d = self.signup(); self.assertLess(d["trial_ends"], time.time() + 3 * DAY + 5)

    def test_default_limits_follow_the_setting_and_can_be_unlimited(self):
        config.DEFAULT_LIMITS = (None, 5, None); d = self.signup(); st = self.status(d["token"])
        self.assertEqual(st["limits"], {"week": None, "month": 5, "year": None}); self.assertEqual(st["remaining"], {"week": None, "month": 5, "year": None})


class Status(Base):
    def test_unknown_missing_and_revoked_tokens_are_401(self):
        d = self.signup()
        for h in ({}, {"Authorization": "Bearer nope"}, {"Authorization": "Bearer " + "x" * 43}, {"Authorization": d["token"]}):
            self.assertEqual(self.call("GET", "/api/license/status", headers=h)[0], 401)
        s, ins, _ = self.call("GET", f"/api/license/admin/installs?org_id={d['org_id']}", headers=self.owner()); self.assertEqual(len(ins["installs"]), 1)
        s, _, _ = self.call("POST", "/api/license/admin/revoke-install", {"org_id": d["org_id"], "token_prefix": ins["installs"][0]["token_prefix"]}, headers=self.owner()); self.assertEqual(s, 200)
        self.assertEqual(self.call("GET", "/api/license/status", headers=self.bearer(d["token"]))[0], 401)
        self.assertEqual(self.use(d["token"])[0], 401)
        self.assertEqual(self.call("GET", f"/api/license/admin/installs?org_id={d['org_id']}", headers=self.owner())[1]["installs"][0]["revoked"], True)

    def test_app_version_appears_when_the_app_file_exists(self):
        d = self.signup(); p = os.path.join(tempfile.mkdtemp(), "app.html"); open(p, "w").write("<title>x</title>"); config.APP_FILE = p
        import hashlib; self.assertEqual(self.status(d["token"])["app_version"], hashlib.sha256(b"<title>x</title>").hexdigest())
        open(p, "w").write("<title>y</title>"); self.assertEqual(self.status(d["token"])["app_version"], hashlib.sha256(b"<title>y</title>").hexdigest())

    def test_the_pay_note_is_passed_on(self):
        d = self.signup(); self.admin_set(d["org_id"], pay_note="Pay by bank transfer to ..."); self.assertEqual(self.status(d["token"])["pay_note"], "Pay by bank transfer to ...")

    def test_check_again_follows_the_setting(self):
        d = self.signup(); config.STATUS_TTL = 600; self.assertEqual(self.status(d["token"])["check_again_s"], 600)


class States(Base):
    def test_trial_last_second_and_the_next_one(self):
        d = self.signup(); org, tok = d["org_id"], d["token"]; T = self.t + 1000
        self.admin_set(org, trial_ends=T)
        self.clock(T); st = self.status(tok); self.assertEqual((st["state"], st["reason"]), ("trial", None))
        self.clock(T + 1); st = self.status(tok); self.assertEqual((st["state"], st["reason"]), ("locked", "trial_ended")); self.assertIn("trial has ended", st["message"])

    def test_paid_last_second_and_the_next_one(self):
        d = self.signup(); org, tok = d["org_id"], d["token"]; P = self.t + 5000
        self.admin_set(org, trial_ends=self.t - 10, paid_until=P)
        self.clock(P); self.assertEqual(self.status(tok)["state"], "active")
        self.clock(P + 1); st = self.status(tok); self.assertEqual((st["state"], st["reason"]), ("locked", "payment_overdue"))

    def test_paid_time_wins_over_the_trial_and_suspending_wins_over_both(self):
        d = self.signup(); org, tok = d["org_id"], d["token"]
        self.admin_set(org, paid_until=self.t + 5 * DAY); self.assertEqual(self.status(tok)["state"], "active")
        self.admin_set(org, suspended=True); st = self.status(tok); self.assertEqual((st["state"], st["reason"]), ("locked", "suspended"))
        self.admin_set(org, suspended=False); self.assertEqual(self.status(tok)["state"], "active")

    def test_a_trial_without_an_end_date_and_without_paid_time_is_locked(self):
        d = self.signup(); self.admin_set(d["org_id"], trial_ends=None); st = self.status(d["token"]); self.assertEqual((st["state"], st["reason"]), ("locked", "trial_ended"))

    def test_locked_is_noticed_once_and_unlocking_is_an_event(self):
        d = self.signup(name="Lock Ltd"); org, tok = d["org_id"], d["token"]
        before = len([m for m in self.outbox() if "locked" in m["subject"].lower()])
        self.admin_set(org, trial_ends=self.t - 5); self.status(tok); self.status(tok)
        self.assertEqual(len([m for m in self.outbox() if "locked" in m["subject"].lower() and "Lock Ltd" in m["subject"]]), 1 + 0 * before)
        self.assertEqual(len([e for e in self.events() if e["kind"] == "locked" and e["org_id"] == org]), 1)
        self.admin_set(org, extend_trial_days=3); self.status(tok)
        self.assertEqual(len([e for e in self.events() if e["kind"] == "unlocked" and e["org_id"] == org]), 1)

    def test_the_organisation_status_follows_the_state(self):
        d = self.signup(); org = d["org_id"]
        def org_status():
            with store.db() as c: return c.execute("SELECT status FROM orgs WHERE id=?", (org,)).fetchone()[0]
        self.assertEqual(org_status(), "Trial"); self.admin_set(org, paid_until=self.t + DAY); self.assertEqual(org_status(), "Active"); self.admin_set(org, suspended=True); self.assertEqual(org_status(), "Paused")


class Use(Base):
    def test_use_counts_and_reports(self):
        d = self.signup(); tok = d["token"]
        s, r, _ = self.use(tok, 3); self.assertEqual(s, 200); self.assertTrue(r["allowed"]); self.assertEqual(r["used"], {"week": 3, "month": 3, "year": 3}); self.assertEqual(r["remaining"]["week"], 7)
        self.assertEqual(self.status(tok)["used"]["week"], 3)

    def test_each_cap_refuses_without_writing(self):
        for k, lim in (("week", 2), ("month", 3), ("year", 4)):
            d = self.signup(); self.admin_set(d["org_id"], limits={"week": None, "month": None, "year": None, k: lim}); tok = d["token"]
            self.assertEqual(self.use(tok, lim)[0], 200)
            s, r, _ = self.use(tok, 1); self.assertEqual(s, 402, k); self.assertFalse(r["allowed"]); self.assertEqual(r["reason"], "limit_" + k); self.assertEqual(r["state"], "trial")
            self.assertEqual(self.status(tok)["used"][k], lim)                                          # nothing was written by the refused call

    def test_a_call_that_would_pass_the_cap_is_refused_whole(self):
        d = self.signup(); self.admin_set(d["org_id"], limits={"week": 5, "month": None, "year": None}); tok = d["token"]
        self.assertEqual(self.use(tok, 4)[0], 200); self.assertEqual(self.use(tok, 2)[0], 402); self.assertEqual(self.use(tok, 1)[0], 200)

    def test_the_windows_roll(self):
        d = self.signup(); self.admin_set(d["org_id"], limits={"week": 2, "month": 3, "year": 4}, trial_ends=self.t + 400 * DAY); tok = d["token"]
        self.clock(self.t); self.assertEqual(self.use(tok, 2)[0], 200); self.assertEqual(self.use(tok, 1)[1]["reason"], "limit_week")
        self.clock(self.t + 7 * DAY + 5); st = self.status(tok); self.assertEqual(st["used"], {"week": 0, "month": 2, "year": 2})
        self.assertEqual(self.use(tok, 1)[0], 200); self.assertEqual(self.use(tok, 1)[1]["reason"], "limit_month")
        self.clock(self.t + 38 * DAY); self.assertEqual(self.status(tok)["used"], {"week": 0, "month": 0, "year": 3})
        self.clock(self.t + 373 * DAY); self.assertEqual(self.status(tok)["used"], {"week": 0, "month": 0, "year": 0})

    def test_the_same_ref_counts_once(self):
        d = self.signup(); tok = d["token"]
        for _ in range(3): self.assertEqual(self.use(tok, 2, ref="run-1")[0], 200)
        self.assertEqual(self.status(tok)["used"]["week"], 2); self.use(tok, 2, ref="run-2"); self.assertEqual(self.status(tok)["used"]["week"], 4)

    def test_the_same_ref_in_another_organisation_is_a_different_use(self):
        a, b = self.signup(), self.signup(); self.use(a["token"], 1, ref="r"); self.use(b["token"], 1, ref="r")
        self.assertEqual(self.status(a["token"])["used"]["week"], 1); self.assertEqual(self.status(b["token"])["used"]["week"], 1)

    def test_bad_n_and_ref(self):
        tok = self.signup()["token"]
        for n in (0, 51, -1, 1.5, "2", True, None): self.assertEqual(self.use(tok, n)[0], 400, n)
        self.assertEqual(self.use(tok, 1, ref="x" * 41)[0], 400); self.assertEqual(self.use(tok, 1, ref=5)[0], 400)
        self.assertEqual(self.status(tok)["used"]["week"], 0)

    def test_locked_refuses_with_the_reason_and_writes_nothing(self):
        for kw, reason in (({"trial_ends": self.t - 5}, "trial_ended"), ({"paid_until": self.t - 5, "trial_ends": self.t - 9}, "payment_overdue"), ({"suspended": True}, "suspended")):
            d = self.signup(); self.admin_set(d["org_id"], **kw); s, r, _ = self.use(d["token"], 1)
            self.assertEqual(s, 402); self.assertFalse(r["allowed"]); self.assertEqual((r["state"], r["reason"]), ("locked", reason)); self.assertEqual(r["used"]["week"], 0)

    def test_a_cap_of_none_is_unlimited(self):
        d = self.signup(); self.admin_set(d["org_id"], limits={"week": None, "month": None, "year": None})
        for _ in range(4): self.assertEqual(self.use(d["token"], 50)[0], 200)

    def test_one_organisation_shares_its_caps_between_devices(self):
        d = self.signup(); org = d["org_id"]; code = self.call("POST", "/api/license/admin/code", {"org_id": org}, headers=self.owner())[1]["code"]
        t2 = self.call("POST", "/api/license/activate", {"code": code})[1]["token"]; self.admin_set(org, limits={"week": 3, "month": None, "year": None})
        self.use(d["token"], 2); self.assertEqual(self.use(t2, 2)[0], 402); self.assertEqual(self.use(t2, 1)[0], 200)


class Ledger(Base):
    def post(self, org, **kw): return self.call("POST", "/api/license/admin/ledger", {"org_id": org, **kw}, headers=self.owner())

    def test_balance_is_charges_plus_fees_minus_payments(self):
        org = self.signup()["org_id"]
        s, d, _ = self.post(org, kind="charge", amount_cents=10000, label="Month 1"); self.assertEqual((s, d["balance_cents"]), (200, 10000))
        s, d, _ = self.post(org, kind="fee", amount_cents=2500, label="Setup fee"); self.assertEqual(d["balance_cents"], 12500)
        s, d, _ = self.post(org, kind="payment", amount_cents=10000, label="Bank transfer"); self.assertEqual(d["balance_cents"], 2500)
        s, l, _ = self.call("GET", f"/api/license/admin/ledger?org_id={org}", headers=self.owner()); self.assertEqual(l["balance_cents"], 2500); self.assertEqual([e["kind"] for e in l["entries"]], ["payment", "fee", "charge"])
        self.assertEqual(l["entries"][0]["actor"], "owner-lic@example.com")
        row = [o for o in self.call("GET", "/api/license/admin/overview", headers=self.owner())[1]["orgs"] if o["org_id"] == org][0]; self.assertEqual(row["balance_cents"], 2500)

    def test_a_payment_moves_paid_until_from_now_or_from_the_old_date(self):
        d = self.signup(); org = d["org_id"]; self.clock(self.t)
        self.admin_set(org, trial_ends=self.t - 10)
        s, r, _ = self.post(org, kind="payment", amount_cents=100, label="p", extend_paid_days=30); self.assertEqual(r["paid_until"], self.t + 30 * DAY); self.assertEqual(self.status(d["token"])["state"], "active")
        s, r, _ = self.post(org, kind="payment", amount_cents=100, label="p2", extend_paid_days=10); self.assertEqual(r["paid_until"], self.t + 40 * DAY)       # from the old date, not from now
        self.admin_set(org, paid_until=self.t - 5 * DAY)
        s, r, _ = self.post(org, kind="payment", amount_cents=100, label="p3", extend_paid_days=1); self.assertEqual(r["paid_until"], self.t + DAY)             # an old date: from now

    def test_a_payment_unlocks(self):
        d = self.signup(); self.admin_set(d["org_id"], trial_ends=self.t - 10); self.assertEqual(self.status(d["token"])["state"], "locked")
        self.post(d["org_id"], kind="payment", amount_cents=500, label="Paid", extend_paid_days=30); self.assertEqual(self.status(d["token"])["state"], "active"); self.assertEqual(self.use(d["token"])[0], 200)

    def test_next_charge_can_be_set_with_an_entry(self):
        org = self.signup()["org_id"]; self.post(org, kind="charge", amount_cents=1, label="x", set_next_charge=self.t + 99)
        row = [o for o in self.call("GET", "/api/license/admin/overview", headers=self.owner())[1]["orgs"] if o["org_id"] == org][0]; self.assertEqual(row["next_charge"], self.t + 99)

    def test_the_ledger_is_append_only(self):
        org = self.signup()["org_id"]; eid = self.post(org, kind="charge", amount_cents=5, label="x")[1]["entry_id"]
        with L._db() as c:
            with self.assertRaises(sqlite3.DatabaseError): c.execute("UPDATE lic_ledger SET amount_cents=1 WHERE id=?", (eid,))
        with L._db() as c:
            with self.assertRaises(sqlite3.DatabaseError): c.execute("DELETE FROM lic_ledger WHERE id=?", (eid,))
        with L._db() as c: self.assertEqual(c.execute("SELECT amount_cents FROM lic_ledger WHERE id=?", (eid,)).fetchone()[0], 5)

    def test_bad_input(self):
        org = self.signup()["org_id"]
        for kw in ({"kind": "gift", "amount_cents": 5, "label": "x"}, {"kind": "charge", "amount_cents": 0, "label": "x"}, {"kind": "charge", "amount_cents": -5, "label": "x"}, {"kind": "charge", "amount_cents": 1.5, "label": "x"},
                   {"kind": "charge", "amount_cents": True, "label": "x"}, {"kind": "charge", "amount_cents": 5, "label": ""}, {"kind": "charge", "amount_cents": 5, "label": "x" * 121},
                   {"kind": "charge", "amount_cents": 5, "label": "x", "extend_paid_days": 5}, {"kind": "payment", "amount_cents": 5, "label": "x", "extend_paid_days": 0},
                   {"kind": "payment", "amount_cents": 5, "label": "x", "extend_paid_days": 4000}, {"kind": "charge", "amount_cents": 5, "label": "x", "set_next_charge": "tomorrow"}):
            self.assertEqual(self.post(org, **kw)[0], 400, kw)
        self.assertEqual(self.post("no-such-org", kind="charge", amount_cents=5, label="x")[0], 404)
        self.assertEqual(self.call("GET", f"/api/license/admin/ledger?org_id={org}", headers=self.owner())[1]["entries"], [])

    def test_the_ledger_of_an_unknown_organisation_is_404(self):
        self.assertEqual(self.call("GET", "/api/license/admin/ledger?org_id=nope", headers=self.owner())[0], 404)

    def test_a_payment_is_an_event_and_audited(self):
        org = self.signup()["org_id"]; self.post(org, kind="payment", amount_cents=1234, label="x")
        self.assertTrue([e for e in self.events() if e["kind"] == "payment" and e["org_id"] == org and "12.34" in e["text"]])
        with store.db() as c: self.assertTrue(c.execute("SELECT 1 FROM audit WHERE action='lic.ledger' AND org_id=?", (org,)).fetchone())


class AdminSet(Base):
    def test_every_field(self):
        d = self.signup(); org = d["org_id"]
        r = self.admin_set(org, trial_ends=self.t + 99, paid_until=self.t + 199, limits={"week": 1, "month": 2, "year": 3}, price_cents=4900, price_period="month", currency="eur", next_charge=self.t + 300, pay_note=" Pay by transfer ", suspended=False)
        self.assertEqual((r["trial_ends"], r["paid_until"], r["limits"], r["price_cents"], r["price_period"], r["currency"], r["next_charge"], r["pay_note"], r["suspended"]),
                         (self.t + 99, self.t + 199, {"week": 1, "month": 2, "year": 3}, 4900, "month", "EUR", self.t + 300, "Pay by transfer", False))
        r = self.admin_set(org, limits={"month": None}); self.assertEqual(r["limits"], {"week": 1, "month": None, "year": 3})                    # only the named cap changes
        r = self.admin_set(org, paid_until=None, price_period=None); self.assertIsNone(r["paid_until"]); self.assertIsNone(r["price_period"])

    def test_extend_trial_days_counts_from_the_later_of_now_and_the_end(self):
        d = self.signup(); org = d["org_id"]; self.clock(self.t)
        self.admin_set(org, trial_ends=self.t + 5 * DAY); self.assertEqual(self.admin_set(org, extend_trial_days=7)["trial_ends"], self.t + 12 * DAY)
        self.admin_set(org, trial_ends=self.t - 5 * DAY); self.assertEqual(self.admin_set(org, extend_trial_days=7)["trial_ends"], self.t + 7 * DAY)

    def test_bad_input_and_unknown_organisation(self):
        org = self.signup()["org_id"]
        for kw in ({"limits": {"week": -1}}, {"limits": {"week": "5"}}, {"limits": 5}, {"suspended": "yes"}, {"price_period": "week"}, {"currency": "EURO"}, {"price_cents": -1}, {"price_cents": 1.5},
                   {"trial_ends": "soon"}, {"extend_trial_days": 0}, {"extend_trial_days": None}, {"pay_note": "x" * 501}, {"pay_note": 5}, {}):
            s, d, _ = self.call("POST", "/api/license/admin/set", {"org_id": org, **kw}, headers=self.owner()); self.assertEqual(s, 400, kw)
        self.assertEqual(self.call("POST", "/api/license/admin/set", {"org_id": "nope", "suspended": True}, headers=self.owner())[0], 404)

    def test_audit_and_event(self):
        org = self.signup()["org_id"]; self.admin_set(org, suspended=True)
        with store.db() as c: self.assertEqual(c.execute("SELECT target FROM audit WHERE action='lic.set' AND org_id=?", (org,)).fetchone()[0], "suspended")
        self.assertTrue([e for e in self.events() if e["kind"] == "set" and e["org_id"] == org])

    def test_the_overview_shows_use_state_and_devices(self):
        d = self.signup(); self.use(d["token"], 2); self.admin_set(d["org_id"], price_cents=100)
        s, ov, _ = self.call("GET", "/api/license/admin/overview", headers=self.owner()); row = [o for o in ov["orgs"] if o["org_id"] == d["org_id"]][0]
        self.assertEqual((row["state"], row["used"]["week"], row["installs"], row["price_cents"], row["region"]), ("trial", 2, 1, 100, "EU")); self.assertIn("self_signup", ov); self.assertIn("events_unread", ov); self.assertIsNotNone(row["last_seen"])

    def test_an_organisation_made_by_the_master_gets_a_default_trial_licence(self):
        oid = f"made-{time.time_ns()}"; store.add_org(oid, "Made by master", "US")
        with L._db() as c:
            lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (oid,)).fetchone()
        self.assertIsNotNone(lic); self.assertEqual((lic["limit_week"], lic["limit_month"], lic["limit_year"]), (10, 30, 200)); self.assertGreater(lic["trial_ends"], time.time() + 13 * DAY)

    def test_an_older_organisation_gets_a_licence_when_first_listed(self):
        config.LICENSE = False; oid = f"old-{time.time_ns()}"; store.add_org(oid, "Old customer", "EU"); config.LICENSE = True
        row = [o for o in self.call("GET", "/api/license/admin/overview", headers=self.owner())[1]["orgs"] if o["org_id"] == oid]; self.assertEqual(row[0]["state"], "trial")


class Codes(Base):
    def make(self, org, **kw):
        s, d, _ = self.call("POST", "/api/license/admin/code", {"org_id": org, **kw}, headers=self.owner()); self.assertEqual(s, 200, d); return d

    def test_a_code_is_twelve_unambiguous_characters_valid_14_days(self):
        org = self.signup()["org_id"]; d = self.make(org); self.assertRegex(d["code"], r"^[A-HJ-NP-Z2-9]{12}$"); self.assertAlmostEqual(d["expires"], time.time() + 14 * DAY, delta=10)
        with L._db() as c: self.assertEqual(c.execute("SELECT max_uses FROM lic_codes WHERE org_id=?", (org,)).fetchone()[0], 5)

    def test_activate_gives_a_token_for_that_organisation(self):
        d = self.signup(); code = self.make(d["org_id"])["code"]
        s, r, _ = self.call("POST", "/api/license/activate", {"code": code}); self.assertEqual(s, 200); self.assertEqual(r["org_id"], d["org_id"]); self.assertEqual(r["state"], "trial"); self.assertIn("limits", r)
        self.assertNotEqual(r["token"], d["token"]); self.assertEqual(self.status(r["token"])["org_id"], d["org_id"])
        self.assertTrue([e for e in self.events() if e["kind"] == "activate" and e["org_id"] == d["org_id"]])

    def test_lowercase_and_dashes_are_accepted(self):
        d = self.signup(); c = self.make(d["org_id"])["code"]; fancy = (c[:4] + "-" + c[4:8] + " " + c[8:]).lower()
        self.assertEqual(self.call("POST", "/api/license/activate", {"code": fancy})[0], 200)

    def test_unknown_used_up_and_expired_codes_all_answer_404(self):
        d = self.signup(); org = d["org_id"]
        self.assertEqual(self.call("POST", "/api/license/activate", {"code": "ABCDEFGHJKLM"})[0], 404)
        one = self.make(org, max_uses=1)["code"]; self.assertEqual(self.call("POST", "/api/license/activate", {"code": one})[0], 200); s, e1, _ = self.call("POST", "/api/license/activate", {"code": one}); self.assertEqual(s, 404)
        old = self.make(org)["code"]
        with L._db() as c: c.execute("UPDATE lic_codes SET expires=? WHERE code_hash=?", (int(time.time()) - 1, L._thash(old)))
        s, e2, _ = self.call("POST", "/api/license/activate", {"code": old}); self.assertEqual(s, 404); self.assertEqual(e1, self.call("POST", "/api/license/activate", {"code": "ZZZZZZZZZZZZ"})[1]); self.assertEqual(e1, e2)

    def dstatus(self, token):
        return self.call("GET", "/api/license/deciphier/status", headers={"Authorization": "Bearer " + token})

    def test_deciphier_access_takes_a_licence_code_or_the_owner_code(self):
        d = self.signup(); code = self.make(d["org_id"], max_uses=1)["code"]
        for _ in range(2): self.assertEqual(self.call("POST", "/api/license/deciphier", {"code": code})[0], 200)      # asking does not use the code up
        self.assertEqual(self.call("POST", "/api/license/deciphier", {"code": "1111"})[0], 404)                     # off until HERMIT_OWNER_CODE is set
        os.environ["HERMIT_OWNER_CODE"] = "1111"
        try:
            s, r, _ = self.call("POST", "/api/license/deciphier", {"code": "1111"}); self.assertEqual(s, 200); self.assertTrue(r["owner"])
            self.assertEqual(self.dstatus(r["token"])[1]["state"], "owner")
            self.assertEqual(self.call("POST", "/api/license/deciphier", {"code": "2222"})[0], 404)
        finally: os.environ.pop("HERMIT_OWNER_CODE", None)

    # ---- the owner's own code (HERMIT_OWNER_CODE) on the activation route. The test database may already hold a Master: the tests put its licence into the state they need.
    def owner_code(self, code="1111"):
        os.environ["HERMIT_OWNER_CODE"] = code; self.addCleanup(os.environ.pop, "HERMIT_OWNER_CODE", None)

    def master_state(self, org, **cols):
        with L._db() as c: c.execute("UPDATE licenses SET " + ", ".join(k + "=?" for k in cols) + " WHERE org_id=?", (*cols.values(), org))

    def activate_owner(self, **body):
        return self.call("POST", "/api/license/activate", {"code": "1111", **body})

    def test_the_owner_code_is_off_until_it_is_set_and_ignores_short_values(self):
        self.assertEqual(self.activate_owner()[0], 404)
        self.owner_code("123")                                                                                       # shorter than 4 characters: off
        self.assertEqual(self.call("POST", "/api/license/activate", {"code": "123"})[0], 404)

    def test_the_owner_code_adds_a_device_to_master(self):
        self.owner_code()
        s, a, _ = self.call("POST", "/api/license/activate", {"code": " 1-1-1-1 "}); self.assertEqual(s, 200, a)
        self.assertEqual(a["org_name"].lower(), "master"); self.assertEqual(self.status(a["token"])["org_id"], a["org_id"])
        s, b, _ = self.activate_owner(); self.assertEqual((s, b["org_id"]), (200, a["org_id"])); self.assertNotEqual(a["token"], b["token"])           # never used up, always the same organisation
        self.assertEqual(self.call("POST", "/api/license/activate", {"code": "2222"})[0], 404)
        with L._db() as c:
            self.assertEqual(c.execute("SELECT label FROM lic_installs WHERE token_hash=?", (L._thash(a["token"]),)).fetchone()[0], "Master code")
            self.assertTrue(c.execute("SELECT 1 FROM audit WHERE action='lic.activate_owner' AND org_id=?", (a["org_id"],)).fetchone())
        self.assertTrue([e for e in self.events() if e["kind"] == "activate" and e["org_id"] == a["org_id"] and "Master code" in e["text"]])

    def test_the_owner_code_gives_full_access_no_limits_and_every_function(self):
        self.owner_code()
        oid = self.activate_owner()[1]["org_id"]
        self.addCleanup(self.master_state, oid, limit_week=10, limit_month=30, limit_year=200)
        self.master_state(oid, limit_week=1, limit_month=1, limit_year=1, features=json.dumps({k: False for k in config.FEATURE_KEYS}))      # an organisation that was held back
        s, a, _ = self.activate_owner(); self.assertEqual(s, 200)
        self.assertEqual(a["limits"], {"week": None, "month": None, "year": None}); self.assertEqual(a["remaining"], {"week": None, "month": None, "year": None})      # no limit at all
        self.assertTrue(all(a["features"].get(k) for k in config.FEATURE_KEYS), a["features"])                                  # every function is on
        for addon in ("hermit", "phantom", "environment"): self.assertTrue(store.product_on(oid, addon) if addon != "environment" else True)      # Hermit and Community are on for the owner's organisation
        with store.db() as c2: self.assertEqual({r["addon"]: bool(r["enabled"]) for r in c2.execute("SELECT addon, enabled FROM addons WHERE org_id=?", (oid,))}, {"hermit": True, "phantom": True, "environment": True})
        self.master_state(oid, suspended=1)                                                                                   # a pause is still the owner's own decision
        try: self.assertEqual(self.activate_owner()[1]["state"], "locked")
        finally: self.master_state(oid, suspended=0)

    def test_the_owner_code_keeps_master_from_locking_on_a_date_but_not_when_paused_or_removed(self):
        self.owner_code()
        oid = self.activate_owner()[1]["org_id"]
        self.addCleanup(self.master_state, oid, suspended=0, removed=None, setup="ready", trial_ends=self.t + 30 * DAY)
        self.master_state(oid, suspended=0, removed=None, setup="ready", trial_ends=self.t - DAY, paid_until=None)          # a trial that has ended
        s, a, _ = self.activate_owner(); self.assertEqual((s, a["state"]), (200, "trial")); self.assertAlmostEqual(a["trial_ends"], self.t + 365 * DAY, delta=60)
        self.assertEqual(self.status(a["token"])["state"], "trial")
        self.master_state(oid, suspended=1)                                                                                 # a pause is the owner's own decision: the code does not undo it
        s, a, _ = self.activate_owner(); self.assertEqual((s, a["state"], a["reason"]), (200, "locked", "suspended"))
        self.master_state(oid, suspended=0, removed=1)
        s, a, _ = self.activate_owner(); self.assertEqual((s, a["state"], a["reason"]), (200, "locked", "removed"))

    def test_the_owner_code_counts_toward_the_hourly_limit(self):
        self.owner_code()
        for _ in range(10): self.assertEqual(self.call("POST", "/api/license/activate", {"code": "9999"})[0], 404)
        self.assertEqual(self.activate_owner()[0], 429)                                                                     # the right code is refused too once the address has used its tries

    def test_the_owner_code_opens_every_product_each_in_the_owners_own_organisation(self):
        """The owner's one code opens Hermit in Master and Felixa Phantom in Master Phantom: a place per product, never a Hermit organisation answering as Phantom."""
        self.owner_code()
        hermit = self.activate_owner(product="hermit")[1]; self.assertEqual(hermit["product"], "hermit")
        for other in [p for p in config.PRODUCTS if p != "hermit"]:
            s, r, _ = self.activate_owner(product=other); self.assertEqual(s, 200, r)
            self.assertEqual(r["product"], other); self.assertNotEqual(r["org_id"], hermit["org_id"]); self.assertEqual(r["org_name"].lower(), "master " + config.PRODUCTS[other]["name"].split()[-1].lower())
            self.assertEqual(self.activate_owner(product=other)[1]["org_id"], r["org_id"])               # the same place every time
            self.assertEqual(self.status(r["token"])["product"], other)
        self.assertEqual(self.activate_owner(product="nonsense")[0], 404)                              # an unknown product is refused, as before
        self.assertEqual(self.call("POST", "/api/license/activate", {"code": "2222", "product": "phantom"})[0], 404)

    def test_a_code_with_characters_outside_ascii_is_refused_not_a_crash(self):
        self.owner_code()
        for route in ("activate", "deciphier"):
            self.assertEqual(self.call("POST", "/api/license/" + route, {"code": "11É1"})[0], 404, route)           # hmac.compare_digest raises on such text

    def test_deciphier_costs_one_time_or_comes_free_with_a_paid_hermit(self):
        d = self.signup(); code = self.make(d["org_id"])["code"]
        s, r, _ = self.call("POST", "/api/license/deciphier", {"code": code}); self.assertEqual(s, 200); self.assertNotIn("trial_ends", r)
        s, st, _ = self.dstatus(r["token"]); self.assertEqual((s, st["allowed"], st["state"]), (200, False, "unpaid"))     # no trial, a Hermit trial does not include it
        self.admin_set(d["org_id"], paid_until=int(time.time()) + 5 * DAY)                                                # a paid Hermit includes Decipher
        st = self.dstatus(r["token"])[1]; self.assertEqual((st["allowed"], st["state"]), (True, "included"))
        self.admin_set(d["org_id"], paid_until=int(time.time()) - 5 * DAY)                                                # Hermit lapses: Decipher stops
        self.assertFalse(self.dstatus(r["token"])[1]["allowed"])
        import store as ST; ST.record_purchase(d["org_id"], "deciphier", 1, 1999, "test")                                 # one purchase: it never expires
        real = L._now; L._now = lambda: real() + 800 * DAY
        try: st = self.dstatus(r["token"])[1]; self.assertEqual((st["allowed"], st["state"]), (True, "purchased"))
        finally: L._now = real

    def test_deciphier_refuses_a_bad_token_and_no_longer_takes_a_hermit_token(self):
        d = self.signup()
        self.assertEqual(self.dstatus("x" * 30)[0], 401); self.assertEqual(self.call("POST", "/api/license/deciphier", {"hermit_token": d["token"]})[0], 404)

    def test_max_uses_is_counted(self):
        org = self.signup()["org_id"]; code = self.make(org, max_uses=2)["code"]
        self.assertEqual([self.call("POST", "/api/license/activate", {"code": code})[0] for _ in range(3)], [200, 200, 404])

    def test_ten_tries_an_hour_then_429(self):
        for _ in range(10): self.assertEqual(self.call("POST", "/api/license/activate", {"code": "ABCDEFGHJKLM"})[0], 404)
        self.assertEqual(self.call("POST", "/api/license/activate", {"code": "ABCDEFGHJKLM"})[0], 429)

    def test_bad_input(self):
        org = self.signup()["org_id"]
        for mu in (0, 21, "5", True, 2.5): self.assertEqual(self.call("POST", "/api/license/admin/code", {"org_id": org, "max_uses": mu}, headers=self.owner())[0], 400, mu)
        self.assertEqual(self.call("POST", "/api/license/admin/code", {"org_id": "nope"}, headers=self.owner())[0], 404)
        self.assertEqual(self.call("POST", "/api/license/activate", {"code": 5})[0], 404); self.assertEqual(self.call("POST", "/api/license/activate", {})[0], 404)

    def test_a_code_is_stored_only_as_a_hash(self):
        org = self.signup()["org_id"]; code = self.make(org)["code"]
        with L._db() as c: self.assertNotIn(code, [r[0] for r in c.execute("SELECT code_hash FROM lic_codes")])


class Requests(Base):
    def ask(self, **kw):
        self.n += 1
        body = {"name": "Bo Test", "email": f"bo{time.time_ns()}@example.com", "org_name": f"Bo Ltd {time.time_ns()}", **kw}
        s, d, _ = self.call("POST", "/api/license/request", body); self.assertEqual(s, 201, d); return body, d

    def poll(self, d, secret=None): return self.call("GET", f"/api/license/request/{d['request_id']}?secret={secret or d['poll_secret']}")

    def decide(self, rid, decision, **kw): return self.call("POST", "/api/license/admin/requests/decide", {"request_id": rid, "decision": decision, **({"setup": {}} if decision == "approve" and "setup" not in kw and "org_id" not in kw else {}), **kw}, headers=self.owner())

    def test_request_poll_approve_code_activate(self):
        body, d = self.ask(note="please"); self.assertRegex(d["request_id"], r"^REQ-[A-Z0-9]{6}$")
        s, p, _ = self.poll(d); self.assertEqual((s, p), (200, {"status": "pending"}))
        self.assertTrue([m for m in self.outbox() if "access request" in m["subject"].lower() and m["to"] == "master@example.com"])
        s, a, _ = self.decide(d["request_id"], "approve"); self.assertEqual(s, 200); self.assertEqual(a["status"], "approved"); self.assertRegex(a["code"], r"^[A-HJ-NP-Z2-9]{12}$")
        mails = [m for m in self.outbox() if m["to"] == body["email"]]; self.assertEqual(len(mails), 1); self.assertIn(a["code"], mails[0]["body"])
        s, p, _ = self.poll(d); self.assertEqual((p["status"], p["code"]), ("approved", a["code"]))
        s, act, _ = self.call("POST", "/api/license/activate", {"code": p["code"]}); self.assertEqual(s, 200); self.assertEqual(act["org_id"], a["org_id"]); self.assertEqual(act["state"], "trial")
        with store.db() as c: self.assertEqual(c.execute("SELECT name FROM orgs WHERE id=?", (a["org_id"],)).fetchone()[0], body["org_name"])

    def test_a_request_is_approved_at_once_as_a_trial_and_the_code_is_sent(self):
        config.AUTO_TRIALS = True
        body, d = self.ask(note="please")
        s, p, _ = self.poll(d); self.assertEqual((s, p["status"]), (200, "approved")); self.assertRegex(p["code"], r"^[A-HJ-NP-Z2-9]{12}$")
        mails = [m for m in self.outbox() if m["to"] == body["email"]]; self.assertEqual(len(mails), 1); self.assertIn(p["code"], mails[0]["body"])
        s, act, _ = self.call("POST", "/api/license/activate", {"code": p["code"]}); self.assertEqual((s, act["state"]), (200, "trial"))
        self.assertEqual(self.decide(d["request_id"], "approve")[0], 409)                 # nothing is left to decide
        with L._db() as c:
            c.execute("INSERT OR REPLACE INTO lic_settings(key, value) VALUES('auto_trials','0')")
        _, d2 = self.ask(); self.assertEqual(self.poll(d2)[1]["status"], "pending")        # switched off: the owner decides

    def test_approve_into_an_existing_organisation(self):
        org = self.signup()["org_id"]; _, d = self.ask(); s, a, _ = self.decide(d["request_id"], "approve", org_id=org); self.assertEqual((s, a["org_id"]), (200, org))

    def test_approve_with_a_new_name(self):
        _, d = self.ask(); s, a, _ = self.decide(d["request_id"], "approve", org_name="Renamed Co")
        with store.db() as c: self.assertEqual(c.execute("SELECT name FROM orgs WHERE id=?", (a["org_id"],)).fetchone()[0], "Renamed Co")

    def test_deny_gives_no_code(self):
        body, d = self.ask(); s, r, _ = self.decide(d["request_id"], "deny"); self.assertEqual((s, r["status"]), (200, "denied"))
        s, p, _ = self.poll(d); self.assertEqual(p, {"status": "denied"}); self.assertFalse([m for m in self.outbox() if m["to"] == body["email"]])

    def test_deciding_twice_is_409_and_bad_decisions_are_400_or_404(self):
        _, d = self.ask(); self.assertEqual(self.decide(d["request_id"], "maybe")[0], 400); self.assertEqual(self.decide(d["request_id"], "deny")[0], 200); self.assertEqual(self.decide(d["request_id"], "approve")[0], 409)
        self.assertEqual(self.decide("REQ-NOPE00", "approve")[0], 404); _, e = self.ask(); self.assertEqual(self.decide(e["request_id"], "approve", org_id="nope")[0], 404)

    def test_a_wrong_secret_or_id_is_404(self):
        _, d = self.ask(); self.assertEqual(self.poll(d, "wrong")[0], 404); self.assertEqual(self.call("GET", f"/api/license/request/{d['request_id']}")[0], 404); self.assertEqual(self.call("GET", "/api/license/request/REQ-ZZZZZZ?secret=x")[0], 404)

    def test_the_code_is_not_given_once_it_is_used_up(self):
        _, d = self.ask(); a = self.decide(d["request_id"], "approve")[1]
        for _ in range(5): self.assertEqual(self.call("POST", "/api/license/activate", {"code": a["code"]})[0], 200)
        self.assertNotIn("code", self.poll(d)[1])
        row = [r for r in self.call("GET", "/api/license/admin/requests", headers=self.owner())[1]["requests"] if r["id"] == d["request_id"]][0]; self.assertIsNone(row["code"])

    def test_the_list_for_the_owner(self):
        body, d = self.ask(); rows = self.call("GET", "/api/license/admin/requests", headers=self.owner())[1]["requests"]; r = [x for x in rows if x["id"] == d["request_id"]][0]
        self.assertEqual((r["name"], r["email"], r["org_name"], r["status"]), ("Bo Test", body["email"], body["org_name"], "pending")); self.assertNotIn("secret_hash", r)

    def test_bad_input(self):
        good = {"name": "Bo", "email": "bo@example.com", "org_name": "Bo Ltd"}
        for k, v in [("name", ""), ("email", "nope"), ("org_name", ""), ("note", "x" * 301), ("name", 5)]:
            self.assertEqual(self.call("POST", "/api/license/request", {**good, k: v})[0], 400, (k, v))

    def test_five_per_hour_then_429(self):
        for _ in range(5): self.ask()
        self.assertEqual(self.call("POST", "/api/license/request", {"name": "Bo", "email": "bo@example.com", "org_name": "Bo Ltd"})[0], 429)

    def test_audit(self):
        _, d = self.ask(); self.decide(d["request_id"], "deny")
        with store.db() as c: self.assertTrue(c.execute("SELECT 1 FROM audit WHERE action='lic.request_deny' AND target=?", (d["request_id"],)).fetchone())


class AppFile(Base):
    def put(self, text="<!doctype html><title>Felixa Hermit</title>"):
        p = os.path.join(tempfile.mkdtemp(), "app.html"); open(p, "w").write(text); config.APP_FILE = p; return text

    def test_a_trial_or_active_licence_gets_the_file(self):
        text = self.put(); d = self.signup(); s, body, r = self.call("GET", "/api/license/app", headers=self.bearer(d["token"]))
        self.assertEqual(s, 200)
        self.assertIn("text/html", r.getheader("Content-Type")); self.assertEqual(r.getheader("Cache-Control"), "no-store")
        self.admin_set(d["org_id"], trial_ends=self.t - 5, paid_until=self.t + DAY); self.assertEqual(self.call("GET", "/api/license/app", headers=self.bearer(d["token"]))[0], 200)

    def test_the_bytes_are_the_file(self):
        text = self.put("<p>hello</p>"); d = self.signup(); c = http.client.HTTPConnection("127.0.0.1", self.port); c.request("GET", "/api/license/app", headers=self.bearer(d["token"])); r = c.getresponse()
        self.assertEqual(r.read().decode(), text); c.close()

    def test_locked_is_402_with_the_status_and_no_file(self):
        self.put(); d = self.signup(); self.admin_set(d["org_id"], suspended=True); s, r, _ = self.call("GET", "/api/license/app", headers=self.bearer(d["token"]))
        self.assertEqual(s, 402); self.assertEqual((r["state"], r["reason"], r["allowed"]), ("locked", "suspended", False))

    def test_no_token_is_401_and_a_missing_file_is_404(self):
        self.put(); self.assertEqual(self.call("GET", "/api/license/app")[0], 401)
        d = self.signup(); config.APP_FILE = os.path.join(tempfile.mkdtemp(), "missing.html"); self.assertEqual(self.call("GET", "/api/license/app", headers=self.bearer(d["token"]))[0], 404)

    def test_the_file_is_never_served_without_a_licence_on_any_other_path(self):
        self.put("<p>secret app</p>")
        for p in ("/hermit-app.html", "/web/hermit-app.html", "/licences.js/../hermit-app.html"): s, b, _ = self.call("GET", p); self.assertNotIn("secret app", str(b))


class Owner(Base):
    ADMIN = [("GET", "/api/license/admin/overview"), ("GET", "/api/license/admin/ledger?org_id=x"), ("GET", "/api/license/admin/requests"), ("GET", "/api/license/admin/events"), ("GET", "/api/license/admin/installs?org_id=x"),
             ("POST", "/api/license/admin/set"), ("POST", "/api/license/admin/ledger"), ("POST", "/api/license/admin/code"), ("POST", "/api/license/admin/requests/decide"), ("POST", "/api/license/admin/events/read"),
             ("POST", "/api/license/admin/settings"), ("POST", "/api/license/admin/revoke-install")]

    def test_not_signed_in_is_401(self):
        for m, p in self.ADMIN: self.assertEqual(self.call(m, p, {} if m == "POST" else None)[0], 401, (m, p))

    def test_a_customer_account_is_403(self):
        v = self.viewer()
        for m, p in self.ADMIN: self.assertEqual(self.call(m, p, {} if m == "POST" else None, headers=v)[0], 403, (m, p))

    def test_a_post_from_another_origin_is_403(self):
        s, _, _ = self.call("POST", "/api/license/admin/settings", {"self_signup": False}, headers={**self.owner(), "Origin": EVIL}); self.assertEqual(s, 403)
        self.assertTrue(self.call("GET", "/api/license/config")[1]["self_signup"])

    def test_a_bearer_token_does_not_open_the_owner_routes(self):
        d = self.signup(); self.assertEqual(self.call("GET", "/api/license/admin/overview", headers=self.bearer(d["token"]))[0], 401)

    def test_the_page_is_for_the_owner_only(self):
        self.assertEqual(self.call("GET", "/licences.html")[0], 302); self.assertEqual(self.call("GET", "/licences.html", headers=self.viewer())[0], 404)
        s, b, r = self.call("GET", "/licences.html", headers=self.owner()); self.assertEqual(s, 200); self.assertIn("Plans and prices", str(b)); self.assertIn("text/html", r.getheader("Content-Type"))
        for f in ("/licences.js", "/licences.css"): self.assertEqual(self.call("GET", f)[0], 200)

    def test_the_dashboard_knows_the_owner_may_see_the_link(self):
        self.assertTrue(self.call("GET", "/api/me", headers=self.owner())[1]["license"]); self.assertFalse(self.call("GET", "/api/me", headers=self.viewer())[1]["license"])

    def test_events_and_read(self):
        self.signup(); ev = self.call("GET", "/api/license/admin/events", headers=self.owner())[1]; self.assertGreaterEqual(ev["unread"], 1)
        self.assertEqual(self.call("POST", "/api/license/admin/events/read", {}, headers=self.owner())[0], 200)
        self.assertEqual(self.call("GET", "/api/license/admin/events", headers=self.owner())[1]["unread"], 0)

    def test_settings_must_be_a_boolean(self):
        for v in ("yes", 1, None): self.assertEqual(self.call("POST", "/api/license/admin/settings", {"self_signup": v}, headers=self.owner())[0], 400)

    def test_revoke_install_bad_input(self):
        d = self.signup(); own = self.owner()
        for kw in ({"org_id": d["org_id"], "token_prefix": "ZZ"}, {"org_id": d["org_id"], "token_prefix": "abc"}): self.assertEqual(self.call("POST", "/api/license/admin/revoke-install", kw, headers=own)[0], 400)
        self.assertEqual(self.call("POST", "/api/license/admin/revoke-install", {"org_id": d["org_id"], "token_prefix": "0" * 10}, headers=own)[0], 404)
        self.assertEqual(self.call("GET", "/api/license/admin/installs?org_id=nope", headers=own)[0], 404)

    def test_an_unknown_admin_path_is_404(self):
        own = self.owner(); self.assertEqual(self.call("GET", "/api/license/admin/nothing", headers=own)[0], 404); self.assertEqual(self.call("POST", "/api/license/admin/nothing", {}, headers=own)[0], 404)


class Cors(Base):
    def test_an_allowed_origin_is_echoed_and_vary_is_set(self):
        s, d, r = self.call("GET", "/api/license/config", headers={"Origin": ORIGIN}); self.assertEqual(s, 200)
        self.assertEqual(r.getheader("Access-Control-Allow-Origin"), ORIGIN); self.assertEqual(r.getheader("Vary"), "Origin")
        s, d, r = self.call("GET", "/api/license/config"); self.assertIsNone(r.getheader("Access-Control-Allow-Origin"))

    def test_another_origin_is_403_on_every_public_route(self):
        h = {"Origin": EVIL}
        for m, p in [("GET", "/api/license/config"), ("GET", "/api/license/status"), ("GET", "/api/license/app"), ("POST", "/api/license/signup"), ("POST", "/api/license/activate"), ("POST", "/api/license/use"), ("POST", "/api/license/request")]:
            s, d, r = self.call(m, p, {} if m == "POST" else None, headers=h); self.assertEqual(s, 403, (m, p)); self.assertIsNone(r.getheader("Access-Control-Allow-Origin"))

    def test_the_preflight(self):
        s, _, r = self.call("OPTIONS", "/api/license/use", headers={"Origin": ORIGIN}); self.assertEqual(s, 204)
        self.assertEqual(r.getheader("Access-Control-Allow-Origin"), ORIGIN); self.assertIn("Authorization", r.getheader("Access-Control-Allow-Headers"))
        self.assertEqual(self.call("OPTIONS", "/api/license/use", headers={"Origin": EVIL})[0], 403)

    def test_the_owner_routes_have_no_cors_preflight(self):
        self.assertEqual(self.call("OPTIONS", "/api/license/admin/set", headers={"Origin": ORIGIN})[0], 501)

    def test_errors_carry_the_cors_headers_too(self):
        s, d, r = self.call("GET", "/api/license/status", headers={"Origin": ORIGIN}); self.assertEqual(s, 401); self.assertEqual(r.getheader("Access-Control-Allow-Origin"), ORIGIN)


class Notices(Base):
    def test_a_lock_a_signup_and_a_request_each_mail_the_master_once(self):
        d = self.signup(name="Mail Co"); self.call("POST", "/api/license/request", {"name": "Zed", "email": "zed@example.com", "org_name": "Zed Co"})
        self.admin_set(d["org_id"], suspended=True); self.status(d["token"])
        subjects = [m["subject"] for m in self.outbox() if m["to"] == "master@example.com"]
        for s in ("New Hermit workspace: Mail Co", "Hermit access request: Zed Co", "Hermit licence locked: Mail Co"): self.assertEqual(subjects.count(s), 1, subjects)

    def test_the_master_notice_of_a_form_is_branded_html_with_every_field_and_a_button_into_master(self):
        sent, real = [], mailer.send
        mailer.send = lambda to, subject, body, kind="notice", html=None: sent.append((to, subject, body, html)) or "ok"
        try:
            d = self.signup(name="Html <Co>", workplace="North Ward")
            self.call("POST", "/api/license/request", {"name": "Zed & Co", "email": "zed@example.com", "org_name": "Zed Co", "note": "50 staff", "app": "phantom"})
        finally:
            mailer.send = real
        (to, subj, body, html), (_, subj2, body2, html2) = [m for m in sent if m[0] == "master@example.com"]
        self.assertEqual(subj, "New Hermit workspace: Html <Co>")
        for v in ("Html &lt;Co&gt;", "Ada Test", "EU", "North Ward", d["org_id"], "mail-globe.gif", f"/licences.html?org={d['org_id']}", "Open in Master"): self.assertIn(v, html)
        self.assertNotIn("Html <Co>", html)
        for v in ("Html <Co>", "North Ward", f"/licences.html?org={d['org_id']}"): self.assertIn(v, body)
        self.assertEqual(subj2, "Phantom access request: Zed Co")
        rid = next(e["text"] for e in self.events() if e["kind"] == "request").split("Request ")[1][:10]
        for v in ("Zed &amp; Co", "zed@example.com", "50 staff", rid, "mail-globe.gif", f"/licences.html?req={rid}", "Review in Master"): self.assertIn(v, html2)

    def test_the_code_mail_and_the_lock_notice_are_branded_too(self):
        sent, real = [], mailer.send
        mailer.send = lambda to, subject, body, kind="notice", html=None: sent.append((to, subject, html)) or "ok"
        try:
            s, r, _ = self.call("POST", "/api/license/request", {"name": "Bo", "email": "bo@example.com", "org_name": "Bo Co"})
            s, d, _ = self.call("POST", "/api/license/admin/requests/decide", {"request_id": r["request_id"], "decision": "approve", "setup": {}}, headers=self.owner()); self.assertEqual(s, 200, d)
            o = self.signup(name="Lock Co"); self.status(o["token"]); self.admin_set(o["org_id"], suspended=True); self.status(o["token"])
        finally:
            mailer.send = real
        code = next(m for m in sent if m[0] == "bo@example.com")
        self.assertIn(d["code"], code[2]); self.assertIn("Felixa Health Inc.", code[2])
        lock = next(m for m in sent if m[1] == "Hermit licence locked: Lock Co")
        self.assertIn(f"/licences.html?org={o['org_id']}", lock[2]); self.assertIn("Locked at", lock[2])

    def test_phantom_forms_get_phantom_mails_in_green_from_the_phantom_sender(self):
        sent, real, keep = [], mailer.send, (config.PHANTOM_MAIL_FROM, config.PHANTOM_URL)
        mailer.send = lambda to, subject, body, kind="notice", html=None, sender=None: sent.append((to, subject, html, sender)) or "ok"
        config.PHANTOM_MAIL_FROM, config.PHANTOM_URL = "Felixa Phantom <phantom@felixa.example>", "https://phantom.example"
        try:
            s, r, _ = self.call("POST", "/api/license/request", {"name": "Pip", "email": "pip@example.com", "org_name": "Pip Guild", "app": "phantom"})
            reqs = self.call("GET", "/api/license/admin/requests", headers=self.owner())[1]["requests"]
            self.assertEqual(next(x for x in reqs if x["id"] == r["request_id"])["app"], "phantom")
            s, d, _ = self.call("POST", "/api/license/admin/requests/decide", {"request_id": r["request_id"], "decision": "approve", "setup": {}}, headers=self.owner()); self.assertEqual(s, 200, d)
            o = self.signup(name="Frog Co", app="phantom"); self.status(o["token"]); self.admin_set(o["org_id"], suspended=True); self.status(o["token"])
            h = self.signup(name="Shell Co"); self.status(h["token"]); self.admin_set(h["org_id"], suspended=True); self.status(h["token"])
        finally:
            mailer.send = real; config.PHANTOM_MAIL_FROM, config.PHANTOM_URL = keep
        code = next(m for m in sent if m[0] == "pip@example.com")
        self.assertEqual((code[1], code[3]), ("Your Felixa Phantom access is approved", "Felixa Phantom <phantom@felixa.example>"))
        for v in ("mail-globe.gif", "#15803D", "https://phantom.example", "Open Felixa Phantom", d["code"]): self.assertIn(v, code[2])
        self.assertNotIn("#B7791F", code[2])
        lock = next(m for m in sent if m[1] == "Phantom licence locked: Frog Co"); self.assertIn("mail-globe.gif", lock[2]); self.assertIsNone(lock[3])
        lock = next(m for m in sent if m[1] == "Hermit licence locked: Shell Co"); self.assertIn("#B7791F", lock[2]); self.assertNotIn("#15803D", lock[2])

    def test_no_text_of_a_chat_can_be_sent(self):
        d = self.signup(); s, r, _ = self.use(d["token"], 1, ref="r", messages=[{"who": "A", "text": "secret words"}])
        with L._db() as c: dump = json.dumps([[tuple(x) for x in c.execute("SELECT * FROM " + t)] for t in ("lic_use", "lic_events", "lic_requests", "lic_installs", "licenses")])
        self.assertNotIn("secret words", dump)


class Features(Base):
    KEYS = ["analysis", "upload", "live", "stage", "escalation", "toxic", "deescalation", "patternmap", "results", "predictive", "tension", "decipher", "chat", "health", "teach"]

    def overview(self): return self.call("GET", "/api/license/admin/overview", headers=self.owner())[1]
    def row(self, org): return next(o for o in self.overview()["orgs"] if o["org_id"] == org)
    def settings(self, **kw): return self.call("POST", "/api/license/admin/settings", kw, headers=self.owner())

    def test_the_keys_are_the_fourteen_of_the_contract_and_community_health(self):
        self.assertEqual(list(config.FEATURE_KEYS), self.KEYS); self.assertEqual(self.overview()["feature_keys"], self.KEYS)

    def test_a_new_organisation_has_every_option_on_by_default(self):
        d = self.signup(); st = self.status(d["token"])
        self.assertEqual(list(st["features"]), self.KEYS); self.assertTrue(all(st["features"].values()))
        self.assertEqual(self.row(d["org_id"])["features"], st["features"]); self.assertTrue(all(self.overview()["default_features"].values()))

    def test_the_environment_default_applies_to_a_new_organisation_only(self):
        old = self.signup()
        config.DEFAULT_FEATURES = config._features("analysis, upload ,live,bogus")
        d = self.signup(); on = {k for k, v in self.status(d["token"])["features"].items() if v}
        self.assertEqual(on, {"analysis", "upload", "live"}); self.assertTrue(all(self.status(old["token"])["features"].values()))
        self.assertEqual({k for k, v in self.overview()["default_features"].items() if v}, {"analysis", "upload", "live"})
        self.assertEqual(config._features(""), {k: True for k in self.KEYS}); self.assertEqual(config._features(" , "), {k: True for k in self.KEYS})

    def test_the_saved_master_default_wins_over_the_environment_and_reaches_new_organisations(self):
        config.DEFAULT_FEATURES = config._features("analysis")
        s, d, _ = self.settings(default_features={"predictive": False, "upload": False}); self.assertEqual(s, 200, d)
        self.assertFalse(d["default_features"]["predictive"]); self.assertFalse(d["default_features"]["upload"]); self.assertTrue(d["default_features"]["analysis"])
        self.assertFalse(d["default_features"]["chat"])          # a saved change starts from the default that applied before (here the environment's: only analysis on)
        self.settings(default_features={k: True for k in self.KEYS if k not in ("predictive", "upload")})
        n = self.signup(); f = self.status(n["token"])["features"]
        self.assertFalse(f["predictive"] or f["upload"]); self.assertTrue(f["live"] and f["decipher"] and f["chat"])
        self.settings(default_features={"upload": True}); self.assertFalse(self.overview()["default_features"]["predictive"]); self.assertTrue(self.overview()["default_features"]["upload"])
        self.assertFalse(self.status(n["token"])["features"]["upload"])       # an organisation that exists keeps its own switches

    def test_settings_checks_its_input_and_the_self_signup_switch_still_works_alone(self):
        for bad in ({}, {"default_features": {}}, {"default_features": {"nope": True}}, {"default_features": {"chat": "yes"}}, {"default_features": ["chat"]}, {"self_signup": "yes"}):
            self.assertEqual(self.settings(**bad)[0], 400, bad)
        s, d, _ = self.settings(self_signup=False); self.assertEqual(s, 200); self.assertFalse(d["self_signup"]); self.assertTrue(all(d["default_features"].values()))
        self.settings(self_signup=True)
        s, d, _ = self.settings(self_signup=False, default_features={"chat": False}); self.assertEqual(s, 200); self.assertFalse(d["self_signup"] or d["default_features"]["chat"])
        self.settings(self_signup=True)

    def test_set_changes_only_the_keys_given_and_returns_the_row(self):
        d = self.signup(); org = d["org_id"]
        r = self.admin_set(org, features={"predictive": False, "upload": False})
        self.assertEqual({k for k, v in r["features"].items() if not v}, {"predictive", "upload"}); self.assertEqual(list(r["features"]), self.KEYS)
        r2 = self.admin_set(org, features={"upload": True})
        self.assertEqual({k for k, v in r2["features"].items() if not v}, {"predictive"})
        self.assertEqual(self.status(d["token"])["features"], r2["features"])

    def test_set_refuses_unknown_keys_and_non_booleans_and_changes_nothing(self):
        d = self.signup(); org = d["org_id"]; h = self.owner()
        for bad in ({"nope": False}, {"chat": 1}, {"chat": None}, {}, [], "all", {"chat": False, "nope": True}):
            s, r, _ = self.call("POST", "/api/license/admin/set", {"org_id": org, "features": bad}, headers=h); self.assertEqual(s, 400, bad)
        self.assertTrue(all(self.status(d["token"])["features"].values()))
        s, r, _ = self.call("POST", "/api/license/admin/set", {"org_id": org, "features": {"nope": False}}, headers=h); self.assertIn("nope", r["error"])

    def test_the_audit_text_and_the_event_name_the_keys_that_changed(self):
        d = self.signup(); org = d["org_id"]
        self.admin_set(org, features={"predictive": False, "upload": False, "chat": True})          # chat is on already: not a change
        with store.db() as c: t = c.execute("SELECT target FROM audit WHERE action='lic.set' AND org_id=? ORDER BY id DESC", (org,)).fetchone()[0]
        self.assertEqual(t, "features (predictive off, upload off)")
        self.assertTrue(any("features (predictive off, upload off)" in e["text"] for e in self.events() if e["org_id"] == org))
        self.admin_set(org, features={"predictive": True}, pay_note="Pay soon")
        with store.db() as c: t = c.execute("SELECT target FROM audit WHERE action='lic.set' AND org_id=? ORDER BY id DESC", (org,)).fetchone()[0]
        self.assertEqual(t, "pay_note,features (predictive on)")
        s, _, _ = self.settings(default_features={"teach": False})
        with store.db() as c: self.assertEqual(c.execute("SELECT target FROM audit WHERE action='lic.default_features' ORDER BY id DESC").fetchone()[0], "teach off")

    def test_switches_off_are_still_returned_while_the_licence_is_locked(self):
        d = self.signup(); org = d["org_id"]; self.admin_set(org, features={"decipher": False}); self.admin_set(org, suspended=True)
        st = self.status(d["token"]); self.assertEqual(st["state"], "locked"); self.assertFalse(st["features"]["decipher"]); self.assertTrue(st["features"]["chat"])
        self.assertFalse(self.row(org)["features"]["decipher"])
        s, r, _ = self.use(d["token"], 1); self.assertEqual(s, 402); self.assertFalse(r["features"]["decipher"])        # use answers carry them too
        self.admin_set(org, suspended=False); self.assertFalse(self.status(d["token"])["features"]["decipher"])        # and they survive an unlock

    def test_every_status_returning_route_carries_features(self):
        d = self.signup(); self.admin_set(d["org_id"], features={"live": False})
        s, r, _ = self.use(d["token"], 1, ref="f1"); self.assertEqual(s, 200); self.assertFalse(r["features"]["live"])
        code = self.call("POST", "/api/license/admin/code", {"org_id": d["org_id"]}, headers=self.owner())[1]["code"]
        s, a, _ = self.call("POST", "/api/license/activate", {"code": code}); self.assertEqual(s, 200); self.assertFalse(a["features"]["live"])
        d2 = self.signup(); self.assertEqual(list(d2["features"]), self.KEYS)      # a signup answer carries them as well

    def test_a_row_made_before_the_options_existed_has_every_option_on(self):
        d = self.signup(); org = d["org_id"]
        with L._db() as c: c.execute("UPDATE licenses SET features=NULL WHERE org_id=?", (org,))
        self.assertTrue(all(self.status(d["token"])["features"].values())); self.assertTrue(all(self.row(org)["features"].values()))
        self.admin_set(org, features={"chat": False}); st = self.status(d["token"])["features"]; self.assertFalse(st["chat"]); self.assertTrue(st["live"])

    def test_a_missing_or_damaged_stored_value_counts_as_on(self):
        d = self.signup(); org = d["org_id"]
        with L._db() as c: c.execute("UPDATE licenses SET features=? WHERE org_id=?", ('{"chat": false}', org))
        st = self.status(d["token"])["features"]; self.assertFalse(st["chat"]); self.assertTrue(all(v for k, v in st.items() if k != "chat"))
        with L._db() as c: c.execute("UPDATE licenses SET features=? WHERE org_id=?", ("not json", org))
        self.assertTrue(all(self.status(d["token"])["features"].values()))

    def test_a_database_without_the_column_is_migrated_and_its_organisations_get_everything(self):
        old_path = config.DB_PATH; path = os.path.join(tempfile.mkdtemp(), "old.db")
        try:
            config.DB_PATH = path
            with store.db() as c:
                c.execute("CREATE TABLE licenses(org_id TEXT PRIMARY KEY REFERENCES orgs(id) ON DELETE CASCADE, created INTEGER NOT NULL, trial_ends INTEGER, paid_until INTEGER,"
                          " suspended INTEGER NOT NULL DEFAULT 0, limit_week INTEGER, limit_month INTEGER, limit_year INTEGER, price_cents INTEGER NOT NULL DEFAULT 0, price_period TEXT,"
                          " currency TEXT NOT NULL DEFAULT 'USD', next_charge INTEGER, pay_note TEXT NOT NULL DEFAULT '', contact_email TEXT NOT NULL DEFAULT '', contact_name TEXT NOT NULL DEFAULT '', last_state TEXT)")
                c.execute("INSERT INTO orgs(id,name,region,plan,status,created) VALUES('old-co','Old Co','EU','Team','Active',?)", (self.t,))
                c.execute("INSERT INTO licenses(org_id, created, trial_ends) VALUES('old-co',?,?)", (self.t, self.t + DAY))
            L._READY.discard(path)
            with L._db() as c:
                self.assertIn("features", {r["name"] for r in c.execute("PRAGMA table_info(licenses)")})
                self.assertIsNone(c.execute("SELECT features FROM licenses WHERE org_id='old-co'").fetchone()[0])
                st = L.status_of(c, "old-co"); self.assertEqual(list(st["features"]), self.KEYS); self.assertTrue(all(st["features"].values()))
            L._READY.discard(path)
            with L._db() as c: self.assertTrue(all(L.status_of(c, "old-co")["features"].values()))        # a second start finds the column and leaves the data alone
        finally:
            config.DB_PATH = old_path; L._READY.discard(path)

    def test_the_options_follow_the_organisation_not_the_device(self):
        d = self.signup(); org = d["org_id"]; self.admin_set(org, features={"upload": False})
        code = self.call("POST", "/api/license/admin/code", {"org_id": org}, headers=self.owner())[1]["code"]
        s, a, _ = self.call("POST", "/api/license/activate", {"code": code}); self.assertEqual(s, 200)
        self.assertEqual(self.status(a["token"])["features"], self.status(d["token"])["features"]); self.assertFalse(self.status(a["token"])["features"]["upload"])

    def test_only_the_owner_may_change_options(self):
        d = self.signup(); v = self.viewer()
        self.assertEqual(self.call("POST", "/api/license/admin/set", {"org_id": d["org_id"], "features": {"chat": False}}, headers=v)[0], 403)
        self.assertEqual(self.call("POST", "/api/license/admin/settings", {"default_features": {"chat": False}}, headers=v)[0], 403)
        self.assertEqual(self.call("POST", "/api/license/admin/settings", {"default_features": {"chat": False}})[0], 401)
        self.assertTrue(all(self.status(d["token"])["features"].values()))

    def test_while_the_layer_is_off_the_new_settings_answer_404(self):
        config.LICENSE = False; h = self.owner()
        self.assertEqual(self.call("POST", "/api/license/admin/settings", {"default_features": {"chat": False}}, headers=h)[0], 404)
        self.assertEqual(self.call("POST", "/api/license/admin/set", {"org_id": "x", "features": {"chat": False}}, headers=h)[0], 404)


if __name__ == "__main__":
    unittest.main()
