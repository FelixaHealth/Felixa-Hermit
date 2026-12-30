"""Onboarding checklist: derived from what Hermit already knows."""
import http.client, json, os, sys, tempfile, threading, unittest
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import auth, config, store, server, onboarding
from http.server import ThreadingHTTPServer

PW = "correct horse battery"
def keys(oid): return {x["key"]: x["done"] for x in onboarding.steps(oid)}


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        store.put_owner("onb-owner@example.com", auth.hash_password(PW), auth.new_totp_secret())
        t = auth.new_token(); store.add_session(auth.token_hash(t), "onb-owner@example.com", 1); cls.owner = {"Cookie": "hermit_session=" + t}
    @classmethod
    def tearDownClass(cls): cls.httpd.shutdown()

    def call(self, method, path, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port); c.request(method, path, None, {"Content-Type": "application/json", **(headers or {})})
        r = c.getresponse(); data = r.read(); c.close()
        try: data = json.loads(data)
        except Exception: pass
        return r.status, data

    def test_steps_fill_in_as_the_customer_moves_forward(self):
        oid = store.create_org("Onboard Walk Co", "US")
        self.assertEqual(keys(oid), {"created": True, "invited": False, "signed_in": False, "workplace": False, "app": False, "first_read": False, "active": False})
        self.assertEqual(onboarding.progress(oid), {"done": 1, "total": 7, "next": "Admin invited"})
        tok = auth.new_token(); store.create_invite("onb-admin@example.com", oid, "admin", auth.token_hash(tok))
        self.assertTrue(keys(oid)["invited"]); self.assertFalse(keys(oid)["signed_in"])                                 # invited, not yet signed in
        store.put_owner("onb-admin@example.com", auth.hash_password(PW), None, is_owner=False)
        with store.db() as c: c.execute("INSERT OR REPLACE INTO memberships VALUES(?,?,?)", ("onb-admin@example.com", oid, "admin"))
        self.assertTrue(keys(oid)["invited"]); self.assertFalse(keys(oid)["signed_in"])
        store.audit("onb-admin@example.com", "login"); self.assertTrue(keys(oid)["signed_in"])
        store.add_workplace(oid, "Main"); self.assertTrue(keys(oid)["workplace"])
        store.touch_fleet(oid, "Main", "0.1.0", "0.1.0", "ollama"); self.assertTrue(keys(oid)["app"])
        store.record_stats(oid, "Main", 10, 1, 0, 0, 0); self.assertTrue(keys(oid)["first_read"])
        self.assertEqual(onboarding.progress(oid)["next"], "Switched to Active")
        store.set_org_limits(oid, status="Active"); p = onboarding.progress(oid); self.assertEqual((p["done"], p["next"]), (7, None))

    def test_environment_searches_alone_are_not_a_first_read(self):
        oid = store.create_org("Env Only Co", "US"); store.add_workplace(oid, "Main")
        store.record_usage(oid, "Main", "environment_search", 3, 0, 0, "wikipedia"); self.assertFalse(keys(oid)["first_read"])
        self.assertIsNone(onboarding.steps("nope")); self.assertIsNone(onboarding.progress("nope"))

    def test_routes(self):
        oid = store.create_org("Onboard Route Co", "US")
        s, d = self.call("GET", f"/api/orgs/{oid}/onboarding", self.owner); self.assertEqual((s, d["total"], d["done"]), (200, 7, 1)); self.assertEqual(len(d["steps"]), 7)
        s, _ = self.call("GET", f"/api/orgs/{oid}/onboarding"); self.assertIn(s, (401, 403, 404))
        store.put_owner("onb-viewer@example.com", auth.hash_password(PW), None, is_owner=False)
        with store.db() as c: c.execute("INSERT OR REPLACE INTO memberships VALUES(?,?,?)", ("onb-viewer@example.com", oid, "viewer"))
        t = auth.new_token(); store.add_session(auth.token_hash(t), "onb-viewer@example.com", 1)
        s, _ = self.call("GET", f"/api/orgs/{oid}/onboarding", {"Cookie": "hermit_session=" + t}); self.assertIn(s, (403, 404))      # a viewer does not see it
        s, d = self.call("GET", "/api/overview", self.owner); row = next(o for o in d["organizations"] if o["id"] == oid); self.assertEqual(row["setup"]["total"], 7)


if __name__ == "__main__": unittest.main()
