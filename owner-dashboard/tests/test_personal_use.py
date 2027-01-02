"""Personal use: the date of birth decides, in the server, whether a request may go on."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import licensing as L


class Personal(unittest.TestCase):
    def test_organisations_are_untouched(self):
        self.assertEqual(L._personal({"org_name": "Acme"}), (None, None))

    def test_adult_minor_and_nonsense(self):
        self.assertEqual(L._personal({"plan": "personal", "dob": "1990-05-17"}), (True, "1990-05-17"))
        self.assertEqual(L._personal({"plan": "personal", "dob": "2999-01-01"})[0], False)
        self.assertEqual(L._personal({"plan": "personal", "dob": "2015-01-01"})[0], False)
        for bad in (None, "", "17/05/1990", "1990-02-31", "1990-13-01", 5):
            self.assertEqual(L._personal({"plan": "personal", "dob": bad}), (False, None), bad)

    def test_profile_keeps_the_plan_and_the_birth_date(self):
        p = L._profile({"plan": "personal", "dob": "1990-05-17", "profile": {"features": ["Wizard"]}})
        self.assertEqual((p["plan"], p["dob"], p["features"]), ("personal", "1990-05-17", ["Wizard"]))
        rows = dict(L._profile_rows(p)); self.assertIn("Date of birth", rows)
        self.assertNotIn("plan", L._profile({"plan": "personal", "dob": "2015-01-01", "profile": {"features": ["Wizard"]}}))

    def test_the_consents_are_dated_and_both_required_ones_are_needed(self):
        b = {"plan": "personal", "dob": "1990-05-17", "disclaimer": True, "profile": {"features": ["Wizard"]}}
        self.assertEqual(L._consents({**b, "consents": {"terms": True, "ai": True}})[0], True)
        for c in ({}, {"terms": True}, {"ai": True}, {"terms": "yes", "ai": True}): self.assertFalse(L._consents({**b, "consents": c})[0])
        p = L._profile({**b, "consents": {"terms": True, "ai": True, "training": True}})
        self.assertRegex(p["terms_at"], r"^\d{4}-\d{2}-\d{2}$"); self.assertTrue(p["training"].startswith("yes "))
        self.assertTrue(L._profile({**b, "consents": {"terms": True, "ai": True}})["training"].startswith("no "))
        self.assertNotIn("terms_at", L._profile(b))
        rows = dict(L._profile_rows(p)); self.assertIn("Agreed: terms and privacy policy", rows); self.assertIn("Agreed: chats are read by an AI", rows); self.assertTrue(rows["Sharing chats for training"].startswith("yes "))

    def test_the_disclaimer_is_dated_when_agreed(self):
        p = L._profile({"plan": "personal", "dob": "1990-05-17", "disclaimer": True, "profile": {"features": ["Wizard"]}})
        self.assertRegex(p["disclaimer_at"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertIn("Agreed: Wizard cannot recognise an emergency", dict(L._profile_rows(p)))
        self.assertNotIn("disclaimer_at", L._profile({"plan": "personal", "dob": "1990-05-17", "profile": {"features": ["Wizard"]}}))

    def test_a_personal_account_can_listen_upload_and_paste(self):
        self.assertTrue({"live", "upload", "analysis"} <= set(L.WIZARD_FEATURES))

    def test_every_wizard_function_is_on_until_master_switches_it_off(self):
        import sqlite3
        c = sqlite3.connect(":memory:"); c.row_factory = sqlite3.Row; c.execute("CREATE TABLE lic_settings(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        self.assertEqual(L.wizard_switches(c, "o1"), {k: True for k in ("analysis", "upload", "live", "heated", "sentiment")})
        c.execute("INSERT INTO lic_settings VALUES('wizard:o1', '{\"sentiment\": false}')")
        self.assertEqual(L.wizard_switches(c, "o1")["sentiment"], False); self.assertTrue(L.wizard_switches(c, "o1")["heated"]); self.assertTrue(L.wizard_switches(c, "o2")["sentiment"])


if __name__ == "__main__":
    unittest.main()
