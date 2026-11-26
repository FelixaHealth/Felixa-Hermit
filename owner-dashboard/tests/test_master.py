"""Hermit Master: install pings, last active, versions and readers, activity feed, audit log, price and billing."""
import http.client, json, os, sys, tempfile, threading, time, unittest
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import auth, config, store, server
from http.server import ThreadingHTTPServer

PW = "correct horse battery"
ORG = "mm1"


def _setup():
    if not store.has_orgs() or store.find_workplace(ORG, "Main") is None:
        try: store.add_org(ORG, "Master Test", "EU", "Team", "Active")
        except Exception: pass
        if store.find_workplace(ORG, "Main") is None: store.add_workplace(ORG, "Main", 5)


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _setup()
        cls.secret = auth.new_totp_secret()
        store.put_owner("master-owner@example.com", auth.hash_password(PW), cls.secret)
        store.put_owner("master-cust@example.com", auth.hash_password(PW), None, is_owner=False)
        with store.db() as c: c.execute("INSERT OR REPLACE INTO memberships VALUES(?,?,?)", ("master-cust@example.com", ORG, "admin"))
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        t = auth.new_token(); store.add_session(auth.token_hash(t), "master-owner@example.com", 1); cls.owner = {"Cookie": "hermit_session=" + t}
        t = auth.new_token(); store.add_session(auth.token_hash(t), "master-cust@example.com", 1); cls.cust = {"Cookie": "hermit_session=" + t}

    @classmethod
    def tearDownClass(cls): cls.httpd.shutdown()

    def call(self, method, path, body=None, headers=None, raw=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        h = {"Content-Type": "application/json", **(headers or {})}
        c.request(method, path, raw if raw is not None else (json.dumps(body) if body is not None else None), h)
        r = c.getresponse(); data = r.read(); c.close()
        try: data = json.loads(data)
        except Exception: pass
        return r.status, data, r

    # ---- events
    def test_event_rules(self):
        with self.assertRaises(ValueError): store.record_event("nope")
        with self.assertRaises(ValueError): store.record_event("install", "x y z")          # not an id
        with self.assertRaises(ValueError): store.record_event("install", "abcdef1", app_version="1.0; drop")
        self.assertTrue(store.record_event("install", "inst-aaaa-0001", "phone", "0.1.0"))
        self.assertFalse(store.record_event("install", "inst-aaaa-0001", "phone", "0.1.0"))     # an install counts once
        self.assertTrue(store.record_event("first_open", "inst-aaaa-0001", "phone", "0.1.0"))
        self.assertFalse(store.record_event("first_open", "inst-aaaa-0001"))
        self.assertTrue(store.record_event("open", "inst-aaaa-0001")); self.assertFalse(store.record_event("open", "inst-aaaa-0001"))   # an open counts once an hour
        with store.db() as c:
            row = c.execute("SELECT install FROM events WHERE kind='install' AND channel='phone' ORDER BY id DESC LIMIT 1").fetchone()
        self.assertNotIn("inst-aaaa-0001", row["install"])                                     # only a hash is kept

    def test_event_endpoint_is_anonymous_and_cross_origin(self):
        s, d, r = self.call("POST", "/api/events", {"kind": "install", "install": "inst-http-0001", "channel": "web", "app_version": "0.1.0"}, {"Origin": "https://app.example"})
        self.assertEqual(s, 200); self.assertTrue(d["stored"]); self.assertEqual(r.getheader("Access-Control-Allow-Origin"), "*")
        self.assertFalse(self.call("POST", "/api/events", {"kind": "install", "install": "inst-http-0001"})[1]["stored"])
        self.assertEqual(self.call("POST", "/api/events", {"kind": "bogus"})[0], 400)
        self.assertEqual(self.call("POST", "/api/events", raw="not json")[0], 400)
        self.assertEqual(self.call("POST", "/api/events", raw=json.dumps({"kind": "open", "pad": "x" * 2000}))[0], 400)       # too large
        s, _, r = self.call("OPTIONS", "/api/events", headers={"Origin": "https://app.example"}); self.assertEqual(s, 204); self.assertIn("POST", r.getheader("Access-Control-Allow-Methods"))
        self.assertEqual(self.call("OPTIONS", "/api/overview")[0], 404)

    def test_event_rate_limit(self):
        old = config.EVENT_LIMIT; server._pings.clear(); config.EVENT_LIMIT = 3
        try:
            codes = [self.call("POST", "/api/events", {"kind": "open", "install": f"inst-rate-{i:04d}"})[0] for i in range(5)]
        finally: config.EVENT_LIMIT = old; server._pings.clear()
        self.assertEqual(codes, [200, 200, 200, 429, 429])

    # ---- who may see Master
    def test_master_routes_are_owner_only(self):
        for p in ("/api/activity", "/api/fleet", "/api/audit", "/api/price"):
            self.assertEqual(self.call("GET", p)[0], 401, p)
            self.assertEqual(self.call("GET", p, headers=self.cust)[0], 404, p)
            self.assertEqual(self.call("GET", p, headers=self.owner)[0], 200, p)
        self.assertEqual(self.call("POST", "/api/price", {"markup_pct": 50}, self.cust)[0], 404)
        self.assertEqual(self.call("POST", "/api/purchases", {"org_id": ORG}, self.cust)[0], 404)

    # ---- activity, last active, versions and readers
    def test_activity_counts_and_feed(self):
        before = store.activity(30)
        store.record_event("deciphier_download", "", "mac", "0.1.0", ORG, "Main"); store.record_event("install", "inst-act-00001", "desktop", "0.1.0", ORG, "Main")
        store.record_stats(ORG, "Main", 10, 1, 1, 1, 0)
        a = store.activity(30)
        self.assertEqual(a["downloads"], before["downloads"] + 1); self.assertEqual(a["installs"], before["installs"] + 1); self.assertEqual(a["runs"], before["runs"] + 1)
        self.assertEqual(len(a["series"]["runs"]), 12); self.assertGreaterEqual(sum(a["series"]["installs"]), 1)
        self.assertTrue(any(f["kind"] == "download" and f["organization"] == "Master Test" for f in a["feed"]))
        self.assertTrue(any(f["kind"] == "run" and f["text"] == "Run finished, 3 flags, 1 High Risk" for f in a["feed"]))
        self.assertGreaterEqual(a["active_workplaces"], 1)
        self.assertEqual(a["workplaces"], a["active_workplaces"] + a["quiet_workplaces"])

    def test_last_active_follows_a_ping(self):
        store.add_workplace(ORG, "Quiet") if store.find_workplace(ORG, "Quiet") is None else None
        ws = {w["name"]: w for w in store.workplaces(ORG)["workplaces"]}; self.assertEqual(ws["Quiet"]["last_active"], "Never")
        store.record_event("open", "inst-last-00001", "web", "0.1.0", ORG, "Quiet")
        ws = {w["name"]: w for w in store.workplaces(ORG)["workplaces"]}; self.assertEqual(ws["Quiet"]["last_active"], "Today")
        org = [o for o in store.overview()["organizations"] if o["id"] == ORG][0]; self.assertEqual(org["last_active"], "Today"); self.assertGreater(org["last_ts"], 0)

    def test_versions_and_readers_come_in_with_the_numbers(self):
        key = {"X-Hermit-Key": config.INGEST_KEY}
        s, d, _ = self.call("POST", "/api/stats", {"org_id": ORG, "workplace": "Main", "chats": 3, "app_version": "0.0.9", "engine_version": "0.1.0", "reader": "claude_login"}, key)
        self.assertEqual(s, 200)
        f = store.fleet_summary()
        self.assertEqual(f["latest"], config.LATEST_VERSION)
        self.assertTrue(any(b["workplace"] == "Main" and b["version"] == "0.0.9" for b in f["behind"]))
        self.assertIn("claude_login", {r["name"] for r in f["readers"]})
        w = {x["name"]: x for x in store.workplaces(ORG)["workplaces"]}["Main"]
        self.assertEqual((w["app_version"], w["engine_version"], w["reader"]), ("0.0.9", "0.1.0", "claude_login"))
        # a part left out keeps its last known value
        store.touch_fleet(ORG, "Main", app_version="0.1.0")
        w = {x["name"]: x for x in store.workplaces(ORG)["workplaces"]}["Main"]; self.assertEqual((w["app_version"], w["reader"]), ("0.1.0", "claude_login"))
        self.assertEqual(self.call("POST", "/api/stats", {"org_id": ORG, "workplace": "Main", "chats": 1, "reader": "Bad Reader!"}, key)[0], 400)
        self.assertEqual(self.call("POST", "/api/stats", {"org_id": ORG, "workplace": "Main", "chats": 1, "app_version": "1.0;x"}, key)[0], 400)

    # ---- audit
    def test_sign_in_is_in_the_audit_log(self):
        auth._fails.clear(); store.set_totp_last("master-owner@example.com", 0)
        s, d, _ = self.call("POST", "/api/login", {"email": "master-owner@example.com", "password": PW}); self.assertEqual(d["step"], "code")
        s, d, _ = self.call("POST", "/api/login/code", {"ticket": d["ticket"], "code": auth._code(self.secret, int(time.time()) // 30)}); self.assertEqual(s, 200)
        log = self.call("GET", "/api/audit", headers=self.owner)[1]["log"]
        self.assertTrue(any(x["actor"] == "master-owner@example.com" and x["action"] == "login" for x in log))
        store.audit("master-owner@example.com", "role:admin", ORG, "master-cust@example.com")
        log = self.call("GET", f"/api/audit?org={ORG}", headers=self.owner)[1]["log"]
        self.assertTrue(log and all(x["organization"] == "Master Test" for x in log))

    # ---- price
    def test_settings_are_checked_and_audited(self):
        s, d, _ = self.call("POST", "/api/price", {"markup_pct": 150, "deciphier_cents": 1599, "min_monthly_cents": 0}, self.owner); self.assertEqual(s, 200); self.assertEqual(d["settings"]["markup_pct"], 150)
        for bad in ({"markup_pct": -1}, {"markup_pct": 5000}, {"deciphier_cents": "15.99"}, {"min_monthly_cents": True}, {"nope": 1}, {}):
            self.assertEqual(self.call("POST", "/api/price", bad, self.owner)[0], 400, bad)
        self.assertTrue(any(x["action"] == "price.set" for x in store.audit_log(20)))
        store.set_settings(markup_pct=100, deciphier_cents=1599, min_monthly_cents=0)

    def test_billing_math(self):
        for oid, st in (("mb-active", "Active"), ("mb-trial", "Trial")):
            if store.find_workplace(oid, "Main") is None:
                try: store.add_org(oid, "Bill " + st, "US", "Team", st)
                except Exception: pass
                store.add_workplace(oid, "Main", 1)
            store.record_usage(oid, "Main", "anthropic_api", 4, 2_000_000, 1_000_000, "claude-haiku-5-5")      # provider cost 2.00 + 5.00 = 7.00
            store.record_stats(oid, "Main", 20, 1, 0, 0, 0)
        store.set_settings(markup_pct=100, deciphier_cents=1599, min_monthly_cents=0)
        b = {o["id"]: o for o in store.billing(30)["organizations"]}
        self.assertEqual((b["mb-active"]["ai_cost_cents"], b["mb-active"]["usage_cents"]), (700, 1400))      # cost plus 100 percent
        self.assertEqual((b["mb-trial"]["usage_cents"], b["mb-trial"]["note"]), (0, "Trial, not billed"))
        store.set_settings(min_monthly_cents=2000)
        self.assertEqual({o["id"]: o for o in store.billing(30)["organizations"]}["mb-active"]["usage_cents"], 2000)      # the monthly minimum lifts a small bill
        store.set_settings(min_monthly_cents=0)
        s, d, _ = self.call("POST", "/api/purchases", {"org_id": "mb-active", "qty": 2}, self.owner); self.assertEqual(s, 200)
        row = {o["id"]: o for o in store.billing(30)["organizations"]}["mb-active"]
        self.assertEqual((row["deciphier_qty"], row["deciphier_cents"], row["total_cents"]), (2, 3198, 1400 + 3198))      # 2 x 15.99
        for bad in ({"org_id": "mb-active", "qty": 0}, {"org_id": "mb-active", "qty": 2000}, {"org_id": "nope", "qty": 1}, {"org_id": "mb-active", "qty": 1, "amount_cents": -5}):
            self.assertEqual(self.call("POST", "/api/purchases", bad, self.owner)[0], 400, bad)
        t = store.billing(30)["totals"]; self.assertEqual(t["margin_cents"], t["usage_cents"] - t["ai_cost_cents"])

    def test_price_list_has_the_markup(self):
        store.set_settings(markup_pct=100)
        pl = {m["model"]: m for m in store.price_list()["models"]}["claude-haiku-5-5"]
        self.assertEqual((pl["cost_in"], pl["price_in"], pl["cost_out"], pl["price_out"]), (1.0, 2.0, 5.0, 10.0))

    def test_the_master_files_are_served(self):
        for f, ctype in (("master.css", "text/css"), ("master.js", "text/javascript"), ("hermit-emblem.png", "image/png")):
            s, _, r = self.call("GET", "/" + f); self.assertEqual(s, 200, f); self.assertTrue(r.getheader("Content-Type").startswith(ctype), f)
        s, _, r = self.call("GET", "/", headers=self.owner); self.assertEqual(s, 200)
        self.assertIn("style-src 'self'", r.getheader("Content-Security-Policy"))

    def test_default_deciphier_fee_is_15_99(self):
        self.assertEqual(store.PRICE_DEFAULTS["deciphier_cents"], 1599)


if __name__ == "__main__": unittest.main()
