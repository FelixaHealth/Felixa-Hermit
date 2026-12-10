"""Phantom shows its own sharing agreement; an install keeps the product it agreed for."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contribute as C


class Terms(unittest.TestCase):
    def test_each_product_has_its_own_text_version_and_hash(self):
        h, p = C.terms(), C.terms("phantom")
        self.assertIn("Hermit", h["text"]); self.assertNotIn("Hermit", p["text"]); self.assertIn("Felixa Phantom", p["text"])
        self.assertNotEqual(h["version"], p["version"]); self.assertNotEqual(h["hash"], p["hash"])
        self.assertEqual(C.terms("nope"), h)                      # an unknown word is Hermit

    def test_the_phantom_text_keeps_every_promise_of_the_hermit_text(self):
        for key in ("pseudonymisation", "not anonymous", "Stop sharing and delete", "cannot be un-trained", "children", "never deleted"):
            self.assertIn(key.lower(), C.terms("phantom")["text"].lower(), key)


from test_contribute import Base as ContribBase


class Phantom(ContribBase):
    def test_a_phantom_install_agrees_to_phantom_terms_only(self):
        s, t, _ = self.call("GET", "/api/contribute/terms?product=phantom"); self.assertEqual(s, 200); self.assertIn("Felixa Phantom", t["text"])
        body = {"consent": True, "terms_version": t["version"], "terms_hash": t["hash"]}
        self.assertEqual(self.call("POST", "/api/contribute/register", body)[0], 409)                               # Phantom's text does not register as Hermit's
        s, d, _ = self.call("POST", "/api/contribute/register", {**body, "product": "phantom"}); self.assertEqual(s, 200, d)
        s, st, _ = self.call("GET", "/api/contribute/status", headers={"Authorization": "Bearer " + d["token"]}); self.assertEqual(s, 200)
        self.assertFalse(st["needs_reconsent"]); self.assertEqual(st["terms_version"], t["version"])
        self.assertEqual(self.call("POST", "/api/contribute/register", {**body, "product": "x"})[0], 400)


if __name__ == "__main__":
    unittest.main()
