import os, sys, tempfile, unittest
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import keys, store, mailout

class KeysInMaster(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.htmls = []
        keys._mail = lambda to, sub, body, kind, html=None: (self.sent.append((to, sub, kind)), self.htmls.append(html))
        self.org = store.create_org("Key Co " + os.urandom(3).hex(), status="Active")

    def test_ask_approve_add_then_everyone_gets_the_key(self):
        self.assertEqual(keys.status(self.org)["services"]["youtube"], "none")
        r = keys.request(self.org, "ana@example.com", "youtube", "scrape comments")
        self.assertEqual(r["state"], "requested")
        self.assertEqual(self.sent[0][2], "key_request")                    # Master is told by e-mail
        self.assertEqual(keys.request(self.org, "bo@example.com", "youtube")["state"], "requested")
        self.assertEqual(len(self.sent), 1)                                 # a second ask sends no second mail
        self.assertIsNone(keys.reveal(self.org, "youtube"))
        rid = keys.admin_view()["requests"][0]["id"]
        keys.decide("boss@example.com", rid, "approve")
        self.assertEqual(keys.status(self.org)["services"]["youtube"], "approved")
        keys.set_key("boss@example.com", self.org, "youtube", "AIzaSyExampleKey1234567890")
        self.assertEqual(keys.status(self.org)["services"]["youtube"], "ready")
        self.assertEqual(keys.reveal(self.org, "youtube"), "AIzaSyExampleKey1234567890")
        self.assertIn("key_ready", [s[2] for s in self.sent])               # the person who asked is told
        self.assertTrue(all(h and "Felixa Hermit" in h for h in self.htmls)); self.assertIn("/keys.html", self.htmls[0]); self.assertIn("ana@example.com", self.htmls[0])
        self.assertEqual(keys.request(self.org, "cy@example.com", "youtube")["state"], "ready")

    def test_unknown_source_and_paused_organization(self):
        with self.assertRaises(ValueError): keys.request(self.org, "x@example.com", "tiktok")
        keys.set_key("boss@example.com", self.org, "youtube", "AIzaSyExampleKey1234567890")
        store.set_org_status(self.org, "Paused") if hasattr(store, "set_org_status") else None
        if hasattr(store, "set_org_status"): self.assertIsNone(keys.reveal(self.org, "youtube"))

    def test_deny(self):
        keys.request(self.org, "ana@example.com", "reddit")
        rid = keys.admin_view()["requests"][0]["id"]; keys.decide("boss@example.com", rid, "deny")
        self.assertEqual(keys.status(self.org)["services"]["reddit"], "denied")

if __name__ == "__main__": unittest.main()
