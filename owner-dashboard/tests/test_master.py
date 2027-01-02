"""Felixa Master: install pings, last active, versions and readers, activity feed, audit log, price and billing."""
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
        self.assertTrue(any(f["kind"] == "run" and f["text"] == "Report finished, 3 flags, 1 High Risk" for f in a["feed"]))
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

    # ---- price: Live and Reports apart, no margin, many engines
    def test_settings_are_checked_and_audited(self):
        s, d, _ = self.call("POST", "/api/price", {"report_markup_pct": 10, "live_markup_pct": 20, "report_per_1k_cents": 5, "live_per_1k_cents": 9, "min_monthly_cents": 0, "deciphier_cents": 1599}, self.owner)
        self.assertEqual(s, 200); self.assertEqual((d["settings"]["report_markup_pct"], d["settings"]["live_markup_pct"]), (10, 20))
        for bad in ({"report_markup_pct": -1}, {"live_markup_pct": 5000}, {"deciphier_cents": "15.99"}, {"min_monthly_cents": True}, {"markup_pct": 5}, {"nope": 1}, {}):
            self.assertEqual(self.call("POST", "/api/price", bad, self.owner)[0], 400, bad)
        self.assertTrue(any(x["action"] == "price.set" for x in store.audit_log(20)))
        store.set_settings(**store.PRICE_DEFAULTS)

    def test_wizard_and_vip_prices_are_set_with_the_other_prices(self):
        s, d, _ = self.call("POST", "/api/price", {"wizard_cents": 899, "vip_cents": 599}, self.owner)
        self.assertEqual(s, 200)
        p = self.call("GET", "/api/price?days=30", None, self.owner)[1]["products"]
        self.assertEqual((p["wizard"]["price_cents"], p["vip"]["price_cents"]), (899, 599))
        for bad in ({"wizard_cents": -1}, {"vip_cents": 10**7}, {"vip_cents": "4.99"}):
            self.assertEqual(self.call("POST", "/api/price", bad, self.owner)[0], 400, bad)
        store.set_settings(**store.PRICE_DEFAULTS)
        p = self.call("GET", "/api/price?days=30", None, self.owner)[1]["products"]
        self.assertEqual((p["wizard"]["price_cents"], p["vip"]["price_cents"]), (699, 499))

    def test_one_currency_applies_to_every_price(self):
        self.assertEqual(self.call("GET", "/api/price?days=30", None, self.owner)[1]["currency"], "CAD")
        self.assertEqual(self.call("POST", "/api/price", {"currency": "USD"}, self.owner)[0], 200)
        self.assertEqual(self.call("POST", "/api/price", {"currency": "CAD"}, self.owner)[0], 200)
        d = self.call("GET", "/api/price?days=30", None, self.owner)[1]
        self.assertEqual((d["currency"], d["products"]["wizard"]["currency"], d["products"]["vip"]["currency"]), ("CAD", "CAD", "CAD"))
        self.assertEqual(self.call("POST", "/api/price", {"currency": "EUR"}, self.owner)[0], 200)
        d = self.call("GET", "/api/price?days=30", None, self.owner)[1]; self.assertEqual((d["currency"], d["products"]["wizard"]["currency"], d["products"]["vip"]["currency"]), ("EUR", "EUR", "CAD"))
        for cur in ("GBP", "cad ", "", 5): self.assertEqual(self.call("POST", "/api/price", {"currency": cur}, self.owner)[0], 400, cur)
        import licensing
        with licensing._db() as c:
            self.assertEqual((licensing.catalog(c, "hermit")["currency"], licensing.catalog(c, "phantom")["currency"]), ("EUR", "EUR"))
        store.set_price_currency("CAD")

    def test_the_vip_currency_is_its_own_setting(self):
        self.assertEqual(self.call("GET", "/api/price?days=30", None, self.owner)[1]["products"]["vip"]["currency"], "CAD")
        self.assertEqual(self.call("POST", "/api/price", {"vip_currency": "EUR"}, self.owner)[0], 200)
        self.assertEqual(self.call("GET", "/api/price?days=30", None, self.owner)[1]["products"]["vip"]["currency"], "EUR")
        self.assertEqual(self.call("POST", "/api/price", {"vip_currency": "GBP"}, self.owner)[0], 400)
        import licensing, vip
        self.assertEqual(vip.price_text(), "€4.99")
        store.set_vip_currency("USD"); self.assertTrue(vip.price_text().startswith("US$")); store.set_vip_currency("CAD")

    def test_defaults_charge_no_margin_and_deciphier_is_15_99(self):
        self.assertEqual(store.PRICE_DEFAULTS["deciphier_cents"], 1999)
        self.assertEqual((store.PRICE_DEFAULTS["report_markup_pct"], store.PRICE_DEFAULTS["live_markup_pct"]), (0, 0))
        self.assertEqual((store.PRICE_DEFAULTS["report_per_1k_cents"], store.PRICE_DEFAULTS["live_per_1k_cents"]), (0, 0))
        self.assertNotIn("margin_cents", store.billing(30)["totals"])

    def test_more_engines_are_known(self):
        pl = {m["model"]: m for m in store.price_list()["models"]}
        self.assertGreaterEqual(len(pl), 15)
        for k in ("claude-opus-5-5", "gpt-6-2-astra", "gemini-4-carbon", "mistral-large-4", "deepseek-v4-pro", "grok-4-7"): self.assertIn(k, pl)
        self.assertEqual((pl["claude-opus-5-5"]["cost_in"], pl["claude-opus-5-5"]["cost_out"], pl["claude-opus-5-5"]["provider"]), (4, 20, "Anthropic"))
        for svc in ("google_api", "mistral_api", "deepseek_api", "xai_api"): self.assertTrue(store.SERVICES[svc]["ai"])
        store.add_workplace(ORG, "Engines") if store.find_workplace(ORG, "Engines") is None else None
        store.record_usage(ORG, "Engines", "google_api", 1, 1000, 1000, "gemini-4-carbon")            # accepted: a known engine
        with self.assertRaises(ValueError): store.record_usage(ORG, "Engines", "google_api", 1, 1, 1, "gemini-99")

    def test_price_list_follows_each_markup(self):
        store.set_settings(report_markup_pct=100, live_markup_pct=50)
        m = {x["model"]: x for x in store.price_list()["models"]}["claude-haiku-5-5"]
        self.assertEqual((m["cost_in"], m["report_in"], m["live_in"], m["cost_out"], m["report_out"], m["live_out"]), (0.1, 0.2, 0.15, 0.5, 1.0, 0.75))
        store.set_settings(**store.PRICE_DEFAULTS)

    def test_mode_is_live_or_report(self):
        with self.assertRaises(ValueError): store.record_stats(ORG, "Main", 1, 0, 0, 0, 0, mode="batch")
        with self.assertRaises(ValueError): store.record_usage(ORG, "Main", "word_rules", 1, 0, 0, mode="x")
        key = {"X-Hermit-Key": config.INGEST_KEY}
        self.assertEqual(self.call("POST", "/api/stats", {"org_id": ORG, "workplace": "Main", "chats": 4, "mode": "live"}, key)[0], 200)
        self.assertEqual(self.call("POST", "/api/stats", {"org_id": ORG, "workplace": "Main", "chats": 4, "mode": "nope"}, key)[0], 400)
        a = store.activity(30)
        self.assertEqual(a["runs"], a["runs_live"] + a["runs_report"]); self.assertGreaterEqual(a["runs_live"], 1)
        self.assertTrue(any(f["kind"] == "run" and f["text"].startswith("Live read") for f in a["feed"]))

    def _org(self, oid, status):
        if store.find_workplace(oid, "Main") is None:
            try: store.add_org(oid, "Bill " + oid, "US", "Team", status)
            except Exception: pass
            store.add_workplace(oid, "Main", 1)

    def test_environment_addon_is_off_until_turned_on_and_billed_at_cost(self):
        self._org("me-a", "Active"); store.set_settings(**store.PRICE_DEFAULTS)
        store.record_usage("me-a", "Main", "environment_search", 200, 0, 0, "")
        row = lambda: {o["id"]: o for o in store.billing(30)["organizations"]}["me-a"]
        self.assertFalse(store.addon_on("me-a", "environment")); self.assertEqual(row()["environment"], {"enabled": False, "searches": 200, "cents": 0})   # off: nothing billed
        store.set_addon("me-a", "environment", True)
        self.assertEqual(row()["environment"]["cents"], 100000)                                                           # 200 setups at $5 each
        self.assertEqual(row()["usage_cents"], 100000)
        store.set_settings(environment_per_use_cents=0); self.assertEqual(row()["environment"]["cents"], 0)               # the owner can make it free
        store.set_settings(**store.PRICE_DEFAULTS)
        for bad in (("x", "environment", True), ("me-a", "other", True), ("me-a", "environment", 1)):
            with self.assertRaises(ValueError): store.set_addon(*bad)

    def test_environment_addon_routes(self):
        self._org("me-b", "Active")
        s, _, _ = self.call("POST", "/api/addons", {"org_id": "me-b", "addon": "environment", "enabled": True}, self.cust); self.assertIn(s, (401, 403, 404))
        s, _, _ = self.call("POST", "/api/addons", {"org_id": "me-b", "addon": "environment", "enabled": True}, self.owner); self.assertEqual(s, 200)
        s, d, _ = self.call("POST", "/api/addoncheck", {"org_id": "me-b", "addon": "environment"}, {"X-Hermit-Key": config.INGEST_KEY}); self.assertEqual((s, d["allowed"]), (200, True))
        s, d, _ = self.call("POST", "/api/addoncheck", {"org_id": "nobody", "addon": "environment"}, {"X-Hermit-Key": config.INGEST_KEY}); self.assertEqual(d["allowed"], False)
        s, _, _ = self.call("POST", "/api/addoncheck", {"org_id": "me-b", "addon": "environment"}, {"X-Hermit-Key": "wrong"}); self.assertEqual(s, 401)
        s, d, _ = self.call("GET", "/api/price", None, self.owner); self.assertTrue(any(a["org_id"] == "me-b" and a["environment"] for a in d["addons"]))
        self.assertTrue(any(a["action"] == "addon.on" for a in store.audit_log(50)))

    def test_environment_lookup_free_first_person_refused_and_billed_per_use(self):
        import environment
        calls = []
        def fake(url, headers=None):
            calls.append(url)
            if "wbsearchentities" in url:
                if "Some+Person" in url: return {"search": [{"id": "Q1"}]}
                if "Raid+Game" in url: return {"search": [{"id": "Q2"}]}
                return {"search": []}
            if "wbgetentities" in url:
                if "ids=Q1" in url: return {"entities": {"Q1": {"claims": {"P31": [{"mainsnak": {"datavalue": {"value": {"id": "Q5"}}}}]}}}}
                return {"entities": {"Q2": {"claims": {"P31": [{"mainsnak": {"datavalue": {"value": {"id": "Q7889"}}}}]}, "sitelinks": {"enwiki": {"title": "Raid Game"}}}}}
            if "rest_v1/page/summary" in url: return {"title": "Raid Game", "extract": "A team game.", "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Raid_Game"}}}
            if "brave.com" in url: return {"web": {"results": [{"title": "T", "url": "https://x.example", "description": "d"}]}}
            raise AssertionError(url)
        old = (environment.fetch, environment.BRAVE_KEY); environment.fetch = fake; environment.BRAVE_KEY = ""
        try:
            self._org("me-c", "Active"); key = {"X-Hermit-Key": config.INGEST_KEY}; store.set_settings(**store.PRICE_DEFAULTS)
            s, d, _ = self.call("POST", "/api/environment/lookup", {"org_id": "me-c", "name": "Raid Game"}, key); self.assertEqual(s, 403)       # add-on off
            store.set_addon("me-c", "environment", True)
            s, d, _ = self.call("POST", "/api/environment/lookup", {"org_id": "me-c", "name": "Raid Game"}, key)
            self.assertEqual((s, d["status"], d["paid"], d["source"]), (200, "found", False, "Wikipedia and Wikidata"))
            s, d, _ = self.call("POST", "/api/environment/lookup", {"org_id": "me-c", "name": "Some Person"}, key); self.assertEqual(d["status"], "person")
            s, d, _ = self.call("POST", "/api/environment/lookup", {"org_id": "me-c", "name": "Nothing Here"}, key); self.assertEqual(d["status"], "not_found")   # no key: no paid search
            self.assertFalse(any("brave.com" in u for u in calls))
            environment.BRAVE_KEY = "k"
            s, d, _ = self.call("POST", "/api/environment/lookup", {"org_id": "me-c", "name": "Nothing Here"}, key); self.assertEqual((d["status"], d["paid"]), ("found", True))
            s, d, _ = self.call("POST", "/api/environment/lookup", {"org_id": "me-c", "name": "<script>"}, key); self.assertEqual(d["status"], "bad_name")
            s, _, _ = self.call("POST", "/api/environment/lookup", {"org_id": "me-c", "name": "Raid Game"}, {"X-Hermit-Key": "wrong"}); self.assertEqual(s, 401)
            b = {o["id"]: o for o in store.billing(30)["organizations"]}["me-c"]["environment"]
            self.assertEqual((b["searches"], b["cents"]), (4, 2000))                     # four real setups at $5; the bad name is not billed
        finally: environment.fetch, environment.BRAVE_KEY = old

    def test_org_sources_are_connected_by_the_org_admin_and_feed_the_lookup(self):
        import environment
        self._org("me-d", "Active")
        with store.db() as c: c.execute("INSERT OR REPLACE INTO memberships VALUES(?,?,?)", ("master-cust@example.com", "me-d", "admin"))
        s, d, _ = self.call("POST", "/api/orgs/me-d/sources", {"source": "youtube", "secret": "AIzaFAKEKEY12345"}, self.cust); self.assertEqual(s, 200)
        s, d, _ = self.call("GET", "/api/orgs/me-d/sources", None, self.cust)
        self.assertEqual({x["source"]: x["connected"] for x in d["sources"]}, {"youtube": True, "twitch": False, "reddit": False}); self.assertNotIn("FAKEKEY", json.dumps(d))   # the key is never shown
        s, _, _ = self.call("POST", "/api/orgs/me-d/sources", {"source": "twitch", "secret": "nocolonhere"}, self.cust); self.assertEqual(s, 400)
        s, _, _ = self.call("POST", "/api/orgs/me-d/sources", {"source": "nope", "secret": "abcdefghij"}, self.cust); self.assertEqual(s, 400)
        s, _, _ = self.call("GET", "/api/orgs/mm1/sources", None, {}); self.assertIn(s, (401, 403, 404))
        calls = []
        def fake(url, headers=None):
            calls.append(url)
            if "wbsearchentities" in url: return {"search": []}
            if "youtube/v3/search" in url: return {"items": [{"snippet": {"description": "Official channel"}, "id": {"videoId": "v1"}}]}
            if "commentThreads" in url: return {"items": [{"snippet": {"topLevelComment": {"snippet": {"textDisplay": "toxic raids", "authorDisplayName": "SomeoneReal"}}}}] * 3}
            raise AssertionError(url)
        old = environment.fetch; environment.fetch = fake
        try:
            r = environment.lookup("Raid Game", store.org_source_secrets("me-d"))
            self.assertEqual((r["status"], r["source"]), ("found", "Connected sources")); self.assertEqual(len(r["deep"]["youtube"]["comments"]), 3)
            self.assertNotIn("SomeoneReal", json.dumps(r))                                  # no author names
            def boom(url, headers=None):
                if "wbsearchentities" in url: return {"search": []}
                raise OSError("key=AIzaFAKEKEY12345")
            environment.fetch = boom; r = environment.lookup("Raid Game", store.org_source_secrets("me-d"))
            self.assertEqual(r["status"], "not_found"); self.assertNotIn("FAKEKEY", json.dumps(r))                      # a failing source never shows its key
        finally: environment.fetch = old
        s, _, _ = self.call("POST", "/api/orgs/me-d/sources", {"source": "youtube", "remove": True}, self.cust); self.assertEqual(s, 200)
        self.assertEqual(store.org_source_secrets("me-d"), {})
        self.assertTrue(any(a["action"] == "source.connect" for a in store.audit_log(80)))

    def test_stored_keys_are_encrypted_and_old_plain_ones_are_migrated(self):
        import vault
        sealed = vault.seal("sk-test-1234567890"); self.assertTrue(sealed.startswith("enc1:")); self.assertNotIn("1234567890", sealed)
        self.assertEqual(vault.unseal(sealed), "sk-test-1234567890"); self.assertNotEqual(vault.seal("sk-test-1234567890"), sealed)       # a fresh nonce each time
        self.assertEqual(vault.unseal("plain-old-key"), "plain-old-key")
        bad = sealed[:-4] + ("AAAA" if not sealed.endswith("AAAA") else "BBBB")
        with self.assertRaises(ValueError): vault.unseal(bad)                                                                             # a changed value is refused
        self._org("me-e", "Active"); store.set_org_source("me-e", "youtube", "AIzaPLAINKEY12345")
        kid, _ = store.register_key("other", "t", "provider-secret-9999")
        with store.db() as c:
            self.assertTrue(c.execute("SELECT secret FROM org_sources WHERE org_id='me-e'").fetchone()["secret"].startswith("enc1:"))
            self.assertNotIn("9999", c.execute("SELECT secret FROM keys WHERE id=?", (kid,)).fetchone()["secret"])
            c.execute("UPDATE keys SET secret='legacy-plain-key-1' WHERE id=?", (kid,)); c.commit()
        with store.db() as c: self.assertTrue(c.execute("SELECT secret FROM keys WHERE id=?", (kid,)).fetchone()["secret"].startswith("enc1:"))   # opening the database migrates it
        self.assertEqual(store.reveal_key(kid), "legacy-plain-key-1"); self.assertEqual(store.org_source_secrets("me-e")["youtube"], "AIzaPLAINKEY12345")

    def test_billing_is_pass_through_and_live_and_reports_apart(self):
        self._org("mb-a", "Active"); self._org("mb-t", "Trial")
        for oid in ("mb-a", "mb-t"):
            store.record_usage(oid, "Main", "anthropic_api", 4, 20_000_000, 10_000_000, "claude-haiku-5-5", mode="report")      # cost 2.00 + 5.00 = 7.00
            store.record_stats(oid, "Main", 2000, 1, 0, 0, 0, mode="report")
        store.record_usage("mb-a", "Main", "anthropic_api", 2, 10_000_000, 0, "claude-haiku-5-5", mode="live")               # cost 1.00
        store.record_stats("mb-a", "Main", 3000, 0, 0, 0, 0, mode="live")
        store.set_settings(**store.PRICE_DEFAULTS)
        b = {o["id"]: o for o in store.billing(30)["organizations"]}["mb-a"]
        self.assertEqual((b["report"]["ai_cost_cents"], b["report"]["usage_cents"]), (700, 700))                               # no markup: the AI cost passes through
        self.assertEqual((b["live"]["ai_cost_cents"], b["live"]["usage_cents"]), (100, 100))
        self.assertEqual(b["usage_cents"], 800)
        store.set_settings(report_markup_pct=100, live_markup_pct=0)                                                          # each line has its own markup
        b = {o["id"]: o for o in store.billing(30)["organizations"]}["mb-a"]; self.assertEqual((b["report"]["usage_cents"], b["live"]["usage_cents"], b["usage_cents"]), (1400, 100, 1500))
        store.set_settings(report_markup_pct=0, report_per_1k_cents=50, live_per_1k_cents=200)                                # a fee per 1,000 messages read, per line
        b = {o["id"]: o for o in store.billing(30)["organizations"]}["mb-a"]
        self.assertEqual(b["report"]["usage_cents"], 700 + round(b["report"]["messages"] / 1000 * 50)); self.assertEqual(b["live"]["usage_cents"], 100 + round(b["live"]["messages"] / 1000 * 200))
        self.assertGreaterEqual(b["live"]["messages"], 3000)
        store.set_settings(**store.PRICE_DEFAULTS)
        self.assertEqual({o["id"]: o for o in store.billing(30)["organizations"]}["mb-t"]["note"], "Trial, not billed")
        store.set_settings(min_monthly_cents=5000)
        self.assertEqual({o["id"]: o for o in store.billing(30)["organizations"]}["mb-a"]["usage_cents"], 5000)                # the monthly minimum lifts a small bill
        store.set_settings(**store.PRICE_DEFAULTS)

    def test_deciphier_purchases(self):
        self._org("mb-a", "Active"); store.set_settings(**store.PRICE_DEFAULTS)
        before = {o["id"]: o for o in store.billing(30)["organizations"]}["mb-a"]
        s, d, _ = self.call("POST", "/api/purchases", {"org_id": "mb-a", "qty": 2}, self.owner); self.assertEqual(s, 200)
        row = {o["id"]: o for o in store.billing(30)["organizations"]}["mb-a"]
        self.assertEqual((row["deciphier_qty"] - before["deciphier_qty"], row["deciphier_cents"] - before["deciphier_cents"]), (2, 3998))      # 2 x 19.99
        self.assertEqual(row["total_cents"], row["usage_cents"] + row["deciphier_cents"])
        for bad in ({"org_id": "mb-a", "qty": 0}, {"org_id": "mb-a", "qty": 2000}, {"org_id": "nope", "qty": 1}, {"org_id": "mb-a", "qty": 1, "amount_cents": -5}):
            self.assertEqual(self.call("POST", "/api/purchases", bad, self.owner)[0], 400, bad)

    # ---- Ollama must work
    def _fake_ollama(self, models):
        from http.server import BaseHTTPRequestHandler
        class F(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(h):
                b = json.dumps({"models": [{"name": n} for n in models]}).encode(); h.send_response(200); h.send_header("Content-Length", str(len(b))); h.end_headers(); h.wfile.write(b)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), F); threading.Thread(target=srv.serve_forever, daemon=True).start(); self.addCleanup(srv.shutdown)
        return f"http://127.0.0.1:{srv.server_address[1]}"

    def test_ollama_status_in_plain_words(self):
        import engine_connector as ec
        old = {k: os.environ.get(k) for k in ("HERMIT_OLLAMA_URL", "HERMIT_OLLAMA_MODEL")}
        try:
            os.environ["HERMIT_OLLAMA_MODEL"] = "qwen2.5:14b"
            os.environ["HERMIT_OLLAMA_URL"] = "http://127.0.0.1:9"                                    # nothing there
            from unittest import mock
            with mock.patch.object(ec.shutil, "which", return_value="/usr/bin/ollama"), mock.patch.dict(os.environ, {"CF_OLLAMA_HOST": ""}):          # Ollama is installed on this machine (the test must not depend on the machine it runs on)
                st = ec.ollama_status(1)
            self.assertFalse(st["reachable"]); self.assertIn("Reconnect", st["advice"])
            os.environ["HERMIT_OLLAMA_URL"] = self._fake_ollama(["llama3:8b"])
            st = ec.ollama_status(2); self.assertTrue(st["reachable"]); self.assertFalse(st["model_ready"]); self.assertIn("ollama pull qwen2.5:14b", st["advice"])
            os.environ["HERMIT_OLLAMA_URL"] = self._fake_ollama(["llama3:8b", "qwen2.5:14b"])
            st = ec.ollama_status(2); self.assertTrue(st["reachable"] and st["model_ready"]); self.assertTrue(st["advice"].startswith("Ready"))
        finally:
            for k, v in old.items():
                if v is None: os.environ.pop(k, None)
                else: os.environ[k] = v

    def test_ollama_fix_starts_it_and_pulls_the_model_once(self):
        import engine_connector as ec
        from unittest import mock
        calls = []
        old = {k: os.environ.get(k) for k in ("HERMIT_OLLAMA_URL", "HERMIT_OLLAMA_MODEL")}
        os.environ["HERMIT_OLLAMA_URL"] = self._fake_ollama(["llama3:8b"]); os.environ["HERMIT_OLLAMA_MODEL"] = "qwen2.5:14b"      # up, but the model is missing
        ec._fix_at["serve"] = ec._fix_at["pull"] = 0.0
        try:
            with mock.patch.object(ec.shutil, "which", return_value="/usr/bin/ollama"), mock.patch.object(ec.subprocess, "Popen", side_effect=lambda *a, **k: calls.append(("serve", a[0]))), \
                 mock.patch.object(ec.subprocess, "run", side_effect=lambda *a, **k: calls.append(("pull", a[0]))):
                r = ec.ollama_fix(); import time as _t; _t.sleep(0.3)
                self.assertEqual(r["did"], ["pulling"]); self.assertIn(("pull", ["/usr/bin/ollama", "pull", "qwen2.5:14b"]), calls); self.assertNotIn("serve", [c[0] for c in calls])
                r2 = ec.ollama_fix(); _t.sleep(0.2); self.assertEqual(r2["did"], [])                                                # a second call inside the cooldown does nothing
            os.environ["HERMIT_OLLAMA_URL"] = "http://127.0.0.1:9"; ec._fix_at["serve"] = 0.0; calls.clear()                         # silent: it is started
            with mock.patch.object(ec.shutil, "which", return_value="/usr/bin/ollama"), mock.patch.object(ec.subprocess, "Popen", side_effect=lambda *a, **k: calls.append(("serve", a[0]))), \
                 mock.patch.object(ec.time, "sleep"):
                r3 = ec.ollama_fix(); self.assertEqual(r3["did"], ["started"]); self.assertIn(("serve", ["/usr/bin/ollama", "serve"]), calls)
            with mock.patch.object(ec.shutil, "which", return_value=None): self.assertEqual(ec.ollama_fix()["did"], [])             # not installed: nothing to start
        finally:
            for k, v in old.items():
                if v is None: os.environ.pop(k, None)
                else: os.environ[k] = v

    def test_ollama_routes_are_owner_only_and_audited(self):
        import engine_connector as ec
        from unittest import mock
        self.assertEqual(self.call("GET", "/api/ollama")[0], 401); self.assertEqual(self.call("GET", "/api/ollama", headers=self.cust)[0], 404)
        self.assertEqual(self.call("POST", "/api/ollama/fix", {}, self.cust)[0], 404)
        s, d, _ = self.call("GET", "/api/ollama", headers=self.owner); self.assertEqual(s, 200); self.assertIn("advice", d)
        with mock.patch.object(ec, "ollama_fix", return_value={"reachable": True, "model": "m", "model_ready": True, "models": [], "url": "u", "advice": "Ready: m.", "did": ["started"]}):
            s, d, _ = self.call("POST", "/api/ollama/fix", {}, self.owner)
        self.assertEqual((s, d["did"]), (200, ["started"]))
        self.assertTrue(any(x["action"] == "ollama.fix" and x["target"] == "started" for x in store.audit_log(20)))

    def test_watchdog_can_be_switched_off(self):
        import engine_connector as ec
        os.environ["HERMIT_OLLAMA_WATCHDOG"] = "0"
        try: self.assertIsNone(ec.start_watchdog())
        finally: os.environ.pop("HERMIT_OLLAMA_WATCHDOG", None)

    def test_the_master_files_are_served(self):
        for f, ctype in (("master.css", "text/css"), ("master.js", "text/javascript"), ("hermit-emblem.png", "image/png")):
            s, _, r = self.call("GET", "/" + f); self.assertEqual(s, 200, f); self.assertTrue(r.getheader("Content-Type").startswith(ctype), f)
        s, _, r = self.call("GET", "/", headers=self.owner); self.assertEqual(s, 200)
        self.assertIn("style-src 'self'", r.getheader("Content-Security-Policy"))


if __name__ == "__main__": unittest.main()
