"""Felixa Phantom through the same master: request, setup, mail, code and status carry the product and use Phantom's own readers and options."""
import os, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_setup_gate import Gate, SETUP as _H
import config, licensing as L

SETUP = {"engine": "claude", "features": {"pdf": False}, "limits": {"week": 7, "month": 25, "year": 150}, "trial_days": 14, "price_cents": 2900, "price_period": "month", "currency": "usd", "pay_note": "Invoice"}


class Phantom(Gate):
    def ask_p(self, **kw): return self.ask(product="phantom", **kw)

    def test_a_phantom_request_is_noted_and_approved_with_phantom_wording(self):
        body, d = self.ask_p(); r = self.reqrow(d["request_id"]); self.assertEqual(r["product"], "phantom")
        self.assertTrue([m for m in self.outbox() if m["to"] == "master@example.com" and m["subject"] == f"Phantom access request: {body['org_name']}"])
        a = self.decide(d["request_id"], setup=SETUP)[1]; self.assertTrue(a["released"])
        o = self.overview()[a["org_id"]]; self.assertEqual((o["product"], o["engine"], o["state"]), ("phantom", "claude", "trial")); self.assertFalse(o["features"]["pdf"]); self.assertTrue(o["features"]["tracks"])
        self.assertNotIn("live", o["features"])
        m = self.mails(body["email"])[0]
        self.assertEqual(m["subject"], "Your Felixa Phantom access is approved"); self.assertIn("access to Felixa Phantom for", m["body"]); self.assertIn("all except PDF reports", m["body"]); self.assertIn(a["code"], m["body"])

    def test_phantom_options_and_readers_are_its_own(self):
        _, d = self.ask_p(); a = self.decide(d["request_id"], setup={})[1]; o = self.overview()[a["org_id"]]
        self.assertEqual(sorted(o["features"]), sorted(config.PRODUCTS["phantom"]["features"])); self.assertEqual(o["engine"], "claude")
        s, _, _ = self.call("POST", "/api/license/admin/set", {"org_id": a["org_id"], "engine": "engine"}, headers=self.owner()); self.assertEqual(s, 400)
        s, _, _ = self.call("POST", "/api/license/admin/set", {"org_id": a["org_id"], "features": {"live": False}}, headers=self.owner()); self.assertEqual(s, 400)
        s, _, _ = self.call("POST", "/api/license/admin/set", {"org_id": a["org_id"], "engine": "local", "features": {"teach": False}}, headers=self.owner()); self.assertEqual(s, 200)
        self.assertEqual(self.decide(self.ask()[1]["request_id"], setup={"engine": "claude"})[0], 400)          # a Hermit request cannot take a Phantom reader

    def test_a_code_opens_only_its_own_product(self):
        _, d = self.ask_p(); a = self.decide(d["request_id"], setup={})[1]
        self.assertEqual(self.call("POST", "/api/license/activate", {"code": a["code"], "product": "hermit"})[0], 404)
        act = self.call("POST", "/api/license/activate", {"code": a["code"], "product": "phantom"})[1]; self.assertEqual(act["product"], "phantom")
        st = self.status(act["token"]); self.assertEqual(st["product"], "phantom")
        s, u, _ = self.call("POST", "/api/license/use", {"n": 1, "ref": "a1"}, headers={"Authorization": "Bearer " + act["token"]}); self.assertEqual(s, 200); self.assertEqual(u["used"]["week"], 1)

    def test_the_app_on_www_reads_its_products_and_asks_for_one_with_its_licence_token(self):
        _, d = self.ask(); a = self.decide(d["request_id"], setup={})[1]
        act = self.call("POST", "/api/license/activate", {"code": a["code"]})[1]; auth = {"Authorization": "Bearer " + act["token"]}
        self.assertEqual(self.call("GET", "/api/license/products")[0], 401)
        s, j, _ = self.call("GET", "/api/license/products", headers=auth); self.assertEqual(s, 200); self.assertIsInstance(j["phantom"], bool); self.assertIsInstance(j["hermit"], bool); self.assertIn("phantom", j["requested"])
        s, j, _ = self.call("POST", "/api/license/products/request", {"product": "phantom"}, headers=auth); self.assertEqual(s, 201); self.assertIn(j["state"], ("ready", "requested"))

    def test_defaults_are_kept_per_product_and_hermit_is_untouched(self):
        hs = self.call("GET", "/api/license/admin/overview", headers=self.owner())[1]["products"]
        s, r, _ = self.call("POST", "/api/license/admin/settings", {"product": "phantom", "default_engine": "local", "default_features": {"pdf": False}}, headers=self.owner()); self.assertEqual(s, 200, r)
        self.assertEqual(r["default_engine"], "local"); self.assertFalse(r["default_features"]["pdf"])
        ov = self.call("GET", "/api/license/admin/overview", headers=self.owner())[1]
        self.assertEqual(ov["default_engine"], hs["hermit"]["default_engine"]); self.assertEqual(ov["products"]["phantom"]["default_engine"], "local")
        self.assertEqual(self.call("POST", "/api/license/admin/settings", {"product": "phantom", "default_engine": "engine"}, headers=self.owner())[0], 400)
        _, d = self.ask_p(); a = self.decide(d["request_id"], hold=True)[1]; o = self.overview()[a["org_id"]]; self.assertEqual((o["engine"], o["product"]), ("local", "phantom")); self.assertFalse(o["features"]["pdf"])

    def test_an_unknown_product_is_refused_and_none_means_hermit(self):
        s, _, _ = self.call("POST", "/api/license/request", {"name": "A B", "email": "ab@example.com", "org_name": "Zed", "product": "nope"}); self.assertEqual(s, 400)
        _, d = self.ask(); self.assertEqual(self.reqrow(d["request_id"])["product"], "hermit")


if __name__ == "__main__":
    unittest.main()
