"""Pilot controls: Pause really stops access, a trial ends, a monthly cap stops new reads, new organizations, teaching consent."""
import http.client, json, os, sys, tempfile, threading, time, unittest
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import auth, config, store, server
from http.server import ThreadingHTTPServer

PW = "correct horse battery"; KEY = lambda: {"X-Hermit-Key": config.INGEST_KEY}


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        store.put_owner("pilot-owner@example.com", auth.hash_password(PW), auth.new_totp_secret())
        t = auth.new_token(); store.add_session(auth.token_hash(t), "pilot-owner@example.com", 1); cls.owner = {"Cookie": "hermit_session=" + t}
    @classmethod
    def tearDownClass(cls): cls.httpd.shutdown()

    def call(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        c.request(method, path, json.dumps(body) if body is not None else None, {"Content-Type": "application/json", **(headers or {})})
        r = c.getresponse(); data = r.read(); c.close()
        try: data = json.loads(data)
        except Exception: pass
        return r.status, data

    def cust(self, email, oid, role="admin"):
        store.put_owner(email, auth.hash_password(PW), None, is_owner=False)
        with store.db() as c: c.execute("INSERT OR REPLACE INTO memberships VALUES(?,?,?)", (email, oid, role))
        t = auth.new_token(); store.add_session(auth.token_hash(t), email, 1); return {"Cookie": "hermit_session=" + t}

    def test_new_organization_defaults_to_a_14_day_trial(self):
        s, d = self.call("POST", "/api/orgs", {"name": "First Check Pilot", "region": "US"}, self.owner); self.assertEqual(s, 200)
        lim = store.org_limits(d["id"]); self.assertEqual((lim["status"], lim["state"]), ("Trial", "Trial")); self.assertAlmostEqual(lim["trial_end"], time.time() + 14 * 86400, delta=120)
        s, d2 = self.call("POST", "/api/orgs", {"name": "First Check Pilot", "region": "US"}, self.owner); self.assertNotEqual(d["id"], d2["id"])          # a second one gets its own id
        for bad in ({"name": "x"}, {"name": "Ok Name", "region": "MARS"}, {"name": "Ok Name", "status": "Gone"}):
            s, _ = self.call("POST", "/api/orgs", bad, self.owner); self.assertEqual(s, 400)
        s, _ = self.call("POST", "/api/orgs", {"name": "Nope Org"}); self.assertIn(s, (401, 403, 404))

    def test_pause_stops_sign_in_numbers_and_reads_at_once(self):
        oid = store.create_org("Pause Test Co", "US", "Team", "Active"); store.add_workplace(oid, "Main")
        h = self.cust("pause-admin@example.com", oid)
        s, _ = self.call("GET", "/api/overview", None, h); self.assertEqual(s, 200)
        s, _ = self.call("POST", "/api/usage", {"org_id": oid, "workplace": "Main", "service": "anthropic_api", "model": "claude-haiku-5-5", "calls": 1, "tokens_in": 10, "tokens_out": 5}, KEY()); self.assertEqual(s, 200)
        s, d = self.call("POST", f"/api/orgs/{oid}/limits", {"status": "Paused"}, self.owner); self.assertEqual((s, d["state"]), (200, "Paused"))
        s, d = self.call("POST", "/api/usage", {"org_id": oid, "workplace": "Main", "service": "anthropic_api", "model": "claude-haiku-5-5", "calls": 1, "tokens_in": 10, "tokens_out": 5}, KEY()); self.assertEqual((s, d["error"]), (403, "This organization is paused"))
        s, _ = self.call("GET", f"/api/orgs/{oid}/workplaces", None, h); self.assertEqual(s, 404)                                              # an open session loses access
        self.assertEqual(store.memberships_of("pause-admin@example.com"), {})
        s, d = self.call("POST", "/api/addoncheck", {"org_id": oid, "addon": "environment"}, KEY()); self.assertFalse(d["allowed"])
        s, _ = self.call("POST", f"/api/orgs/{oid}/limits", {"status": "Active"}, self.owner)
        s, _ = self.call("GET", f"/api/orgs/{oid}/workplaces", None, h); self.assertEqual(s, 200)                                              # back at once

    def test_trial_end_closes_access_and_the_owner_can_extend(self):
        oid = store.create_org("Trial End Co", "US"); store.add_workplace(oid, "Main")
        store.set_org_limits(oid, trial_end=int(time.time()) - 5)
        self.assertEqual(store.org_limits(oid)["state"], "Expired"); self.assertEqual(store.access(oid), "The trial has ended")
        s, d = self.call("POST", "/api/stats", {"org_id": oid, "workplace": "Main", "chats": 1}, KEY()); self.assertEqual(s, 403)
        store.set_org_limits(oid, trial_end=int(time.time()) + 86400); self.assertIsNone(store.access(oid))
        store.set_org_limits(oid, trial_end=None); self.assertIsNone(store.org_limits(oid)["trial_end"])                                            # no end date

    def test_cap_stops_new_reads_but_keeps_the_numbers_flowing(self):
        oid = store.create_org("Cap Test Co", "US", "Team", "Active"); store.add_workplace(oid, "Main"); store.set_settings(**store.PRICE_DEFAULTS)
        store.record_usage(oid, "Main", "anthropic_api", 4, 20_000_000, 10_000_000, "claude-haiku-5-5", mode="report")          # 7.00 dollars
        self.assertFalse(store.cap_reached(oid))                                                                              # no cap set
        store.set_org_limits(oid, cap_cents=500); self.assertTrue(store.cap_reached(oid))
        store.set_org_limits(oid, cap_cents=5000); self.assertFalse(store.cap_reached(oid))
        store.set_org_limits(oid, cap_cents=500); store.set_addon(oid, "environment", True)
        s, d = self.call("POST", "/api/addoncheck", {"org_id": oid, "addon": "environment"}, KEY()); self.assertFalse(d["allowed"])
        s, d = self.call("POST", "/api/environment/lookup", {"org_id": oid, "name": "Raid Game"}, KEY()); self.assertEqual((s, d["error"]), (403, "The monthly cost cap is reached"))
        s, _ = self.call("POST", "/api/usage", {"org_id": oid, "workplace": "Main", "service": "anthropic_api", "model": "claude-haiku-5-5", "calls": 1, "tokens_in": 10, "tokens_out": 5}, KEY()); self.assertEqual(s, 200)       # facts are still recorded

    def test_limits_rules_and_teaching_consent(self):
        oid = store.create_org("Teach Consent Co", "US", "Team", "Active")
        self.assertFalse(store.teaching_consent(oid))                                                                         # off by default
        s, d = self.call("POST", f"/api/orgs/{oid}/limits", {"share_teaching": True}, self.owner); self.assertEqual((s, d["share_teaching"]), (200, True))
        self.assertTrue(store.teaching_consent(oid))
        store.set_org_limits(oid, status="Paused"); self.assertFalse(store.teaching_consent(oid))                             # a paused organization shares nothing
        h = self.cust("limits-admin@example.com", oid)
        s, _ = self.call("POST", f"/api/orgs/{oid}/limits", {"status": "Active"}, h); self.assertIn(s, (403, 404))             # only the owner
        for bad in ({"status": "Gone"}, {"cap_cents": -1}, {"cap_cents": True}, {"trial_end": "tomorrow"}, {"share_teaching": "yes"}, {}):
            s, _ = self.call("POST", f"/api/orgs/{oid}/limits", bad, self.owner); self.assertEqual(s, 400)
        self.assertTrue(any(a["action"] == "org.limits" for a in store.audit_log(50)))

    def test_login_is_refused_for_a_closed_organization(self):
        oid = store.create_org("Closed Login Co", "US", "Team", "Paused"); self.cust("closed-admin@example.com", oid)
        class Fake(server.H):
            def __init__(s): s.sent = None
            def _err(s, code, msg): s.sent = (code, msg)
            def _json(s, *a, **k): s.sent = (200, a)
            def _cookie(s, *a): return ("Set-Cookie", "x")
        f = Fake(); f._finish("closed-admin@example.com"); self.assertEqual(f.sent[0], 401)      # a customer never signs in to Master, paused or not
        store.set_org_limits(oid, status="Active"); f = Fake(); f._finish("closed-admin@example.com"); self.assertEqual(f.sent[0], 401)


if __name__ == "__main__": unittest.main()
