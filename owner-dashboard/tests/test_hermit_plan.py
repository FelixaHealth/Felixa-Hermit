"""The full web app keeps to the organization's plan: usage limits and switched-off functions are enforced by the server. A pretend engine; organizations made by hand keep working as before."""
import json, os, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_hermit_gateway import T as Gate, SEEN
import licensing as L, store

ASK = {"upload_id": "up_user0001", "timeframe": {"mode": "all"}}
FILE = b"--b\r\nfile\r\n--b--"


class Plan(Gate):
    def setUp(self):
        super().setUp()
        self.was = L.config.LICENSE; L.config.LICENSE = True

    def tearDown(self):
        L.config.LICENSE = self.was
        super().tearDown()

    def app(self, name, signed_up=True, week=None, **off):
        """A signed-in organization and its cookie. signed_up: it has a plan (a contact address on its licence)."""
        oid, code = self.org(name, "Trial" if signed_up else "Active")
        with L._db() as c:
            L.ensure_license(oid, c, contact_email=f"{oid}@example.test" if signed_up else "")
            c.execute("UPDATE licenses SET limit_week=?, limit_month=NULL, limit_year=NULL, features=? WHERE org_id=?",
                      (week, json.dumps({**{k: True for k in L.fkeys("hermit")}, **{k: False for k in off}}), oid))
        return oid, self.signin(code)

    def used(self, oid):
        with L._db() as c: return L._used(c, oid, L._now())["week"]

    def read(self, ck):
        self.call("POST", "/api/upload", headers=ck, raw=FILE)
        return self.call("POST", "/api/analyse", ASK, ck)

    def test_the_page_is_told_the_plan(self):
        _, ck = self.app("Told Co", week=5, predictive=False)
        s, d, _ = self.call("GET", "/api/gate/plan", headers=ck); self.assertEqual(s, 200, d)
        self.assertEqual((d["plan"]["state"], d["plan"]["limits"]["week"], d["plan"]["features"]["predictive"], d["plan"]["features"]["upload"]), ("trial", 5, False, True))
        self.assertRegex(d["plan"]["message"], r"^Trial: \d+ days? left\.$")
        self.assertEqual(self.call("GET", "/api/gate/plan")[0], 401)

    def test_the_usage_limit_is_enforced_and_each_reading_counts_once(self):
        oid, ck = self.app("Small Plan Co", week=2)
        for _ in range(2): self.assertEqual(self.read(ck)[0], 200)
        SEEN.clear(); s, d, _ = self.read(ck)
        self.assertEqual((s, d["code"]), (403, "plan_limit"), d); self.assertIn("weekly limit of 2", d["message"])
        self.assertFalse([1 for m, p, b in SEEN if p == "/api/analyse"])                  # the engine was not asked
        self.assertEqual(self.used(oid), 2)

    def test_functions_left_out_of_the_plan_are_refused(self):
        _, ck = self.app("No Upload Co", upload=False)
        self.assertEqual(self.call("POST", "/api/upload", headers=ck, raw=FILE)[0], 403)
        oid, ck = self.app("No Analysis Co", analysis=False)
        s, d, _ = self.read(ck); self.assertEqual((s, d["code"]), (403, "not_in_plan"), d)
        self.assertEqual(self.used(oid), 0)

    def test_a_reading_the_engine_does_not_start_is_not_counted(self):
        oid, ck = self.app("Engine Down Co", week=2)
        self.call("POST", "/api/upload", headers=ck, raw=FILE)
        import engine_connector
        was = engine_connector.BASE; reader = engine_connector.reader_for_app; families = engine_connector.families
        picked, can = reader(), families()
        engine_connector.reader_for_app = lambda: picked; engine_connector.families = lambda: can
        engine_connector.BASE = "http://127.0.0.1:9"                                      # nothing listens there
        try: self.assertEqual(self.call("POST", "/api/analyse", ASK, ck)[0], 502)
        finally: engine_connector.BASE = was; engine_connector.reader_for_app = reader; engine_connector.families = families
        for _ in range(250):                                                              # the answer goes out a moment before the use is handed back
            if not self.used(oid): break
            time.sleep(0.02)
        self.assertEqual(self.used(oid), 0)

    def test_an_organization_made_by_hand_keeps_working_as_before(self):
        _, ck = self.app("Hand Made Co", signed_up=False, week=1, upload=False)
        for _ in range(3): self.assertEqual(self.read(ck)[0], 200)
        self.assertIsNone(self.call("GET", "/api/gate/plan", headers=ck)[1]["plan"])

    def test_tension_signals_reach_the_ai_reader_when_the_plan_has_them(self):
        import engine_connector
        def sent(ck, asked):
            self.call("POST", "/api/upload", headers=ck, raw=FILE); SEEN.clear()
            s, d, _ = self.call("POST", "/api/analyse", {**ASK, **({"engine": asked} if asked else {})}, ck); self.assertEqual(s, 200, d)
            return json.loads([b for m, p, b in SEEN if p == "/api/analyse"][0])["engine"]
        _, on = self.app("Tense Co"); _, off = self.app("Calm Co", tension=False)
        was = engine_connector.reader_for_app
        engine_connector.reader_for_app = lambda: ("hermit_engine", {"key": "ollama", "reader": "hermit"})
        try:
            self.assertIs(sent(on, {"tension_layer": True}).get("tension_layer"), True)
            self.assertNotIn("tension_layer", sent(on, None))                              # off unless the switch is on
            self.assertNotIn("tension_layer", sent(off, {"tension_layer": True}))          # not in that plan
            engine_connector.reader_for_app = lambda: ("word_rules", {"key": "rules"})
            self.assertNotIn("tension_layer", sent(on, {"tension_layer": True}))           # the word rules cannot do it
        finally: engine_connector.reader_for_app = was

    def test_nothing_changes_with_licences_off(self):
        oid, ck = self.app("Off Co", week=1)
        L.config.LICENSE = False
        for _ in range(2): self.assertEqual(self.read(ck)[0], 200)
        self.assertEqual(self.used(oid), 0)


for _n in [n for n in dir(Gate) if n.startswith("test_")]: setattr(Plan, _n, None)      # the gateway's own tests run in their own module
del Gate

if __name__ == "__main__":
    unittest.main()
