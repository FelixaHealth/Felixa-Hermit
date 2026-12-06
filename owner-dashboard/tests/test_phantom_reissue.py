"""A lost code is mailed again, and each product has its own sharing agreement."""
import os, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_setup_gate import Gate
import licensing as L


class Reissue(Gate):
    def approved(self, **kw):
        body, d = self.ask(**kw); a = self.decide(d["request_id"], setup={})[1]; self.assertTrue(a["released"]); return body, a

    def test_a_new_code_goes_to_the_contact_and_opens_the_same_product(self):
        body, a = self.approved(product="phantom")
        before = len(self.mails(body["email"]))
        s, r, _ = self.call("POST", "/api/license/reissue", {"email": body["email"].upper(), "product": "phantom"}); self.assertEqual((s, r), (200, {"ok": True}))
        m = self.mails(body["email"]); self.assertEqual(len(m), before + 1)
        new = [x for x in m if x["subject"] == "Your new Felixa Phantom code"]; self.assertEqual(len(new), 1); self.assertIn("ignore this e-mail", new[0]["body"])
        code = [l for l in new[0]["body"].splitlines() if l.startswith("Your code: ")][0][11:].strip(); self.assertNotEqual(code, a["code"])
        act = self.call("POST", "/api/license/activate", {"code": code, "product": "phantom"})[1]; self.assertEqual(act["product"], "phantom")

    def test_the_answer_is_the_same_for_a_stranger_and_nothing_is_sent(self):
        n = len(self.outbox())
        s, r, _ = self.call("POST", "/api/license/reissue", {"email": "nobody@example.com", "product": "phantom"}); self.assertEqual((s, r), (200, {"ok": True}))
        self.assertEqual(len(self.outbox()), n)

    def test_the_other_product_a_held_organisation_and_bad_input_get_nothing(self):
        body, a = self.approved(product="phantom"); n = len(self.mails(body["email"]))
        self.call("POST", "/api/license/reissue", {"email": body["email"], "product": "hermit"}); self.assertEqual(len(self.mails(body["email"])), n)
        hb, hd = self.ask(product="phantom"); self.decide(hd["request_id"], hold=True)
        self.call("POST", "/api/license/reissue", {"email": hb["email"], "product": "phantom"}); self.assertEqual(self.mails(hb["email"]), [])
        self.assertEqual(self.call("POST", "/api/license/reissue", {"email": "bad", "product": "phantom"})[0], 400)
        self.assertEqual(self.call("POST", "/api/license/reissue", {"email": body["email"], "product": "nope"})[0], 400)

    def test_a_flood_is_cut_off_per_organisation(self):
        body, a = self.approved(product="phantom"); n = len(self.mails(body["email"]))
        for _ in range(4):
            self.call("POST", "/api/license/reissue", {"email": body["email"], "product": "phantom"})
        self.assertLessEqual(len(self.mails(body["email"])) - n, L.REISSUE_PER_ORG_HOUR)


if __name__ == "__main__":
    unittest.main()
