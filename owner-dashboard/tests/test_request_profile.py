"""The trial and access forms send a profile: goals, group size, admins, devices, features. Master keeps what is valid and shows it to the owner."""
import os, sys, tempfile, time, unittest
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import licensing as L
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_license import Base


class Profile(unittest.TestCase):
    def test_a_good_profile_is_kept_and_listed(self):
        p = L._profile({"profile": {"goals": ["Gaming", "Research"], "size": "101+", "estimate": 1000, "admins": 2, "devices": 3, "features": ["Escalation", "Toxicity"], "detail": " my  goal "}})
        self.assertEqual(p["goals"], ["Gaming", "Research"]); self.assertEqual(p["detail"], "my goal"); self.assertEqual((p["estimate"], p["admins"], p["devices"]), (1000, 2, 3))
        rows = dict(L._profile_rows(p))
        self.assertEqual(rows["Group size"], "101+ (about 1000)"); self.assertEqual(rows["Admins and devices"], "2 admins, 3 devices"); self.assertIn("Toxicity", rows["Features asked for"])

    def test_wrong_or_missing_parts_are_dropped(self):
        self.assertEqual(L._profile({}), {}); self.assertEqual(L._profile({"profile": "x"}), {})
        p = L._profile({"profile": {"goals": "Gaming", "size": "many", "admins": -1, "devices": True, "features": [1, "", "Decipher"]}})
        self.assertEqual(p, {"features": ["Decipher"]})

    def test_long_text_is_cut(self):
        p = L._profile({"profile": {"goals": ["x" * 200], "detail": "y" * 900}})
        self.assertEqual(len(p["goals"][0]), 40); self.assertEqual(len(p["detail"]), 300)


ALL = {"goals": ["Trust & Safety", "Gaming", "Online community", "Research", "Relationships", "Other"], "detail": "Moderate a large server", "size": "101+", "estimate": 1000, "admins": 2, "devices": 3,
       "features": ["Escalation", "De-escalation", "Toxicity", "Behavioral Patterns Map", "Individual Profiles", "Predictive forecast", "Decipher", "Felixa Chat", "Community Health"]}


class Recorded(Base):
    """Every box of the form, ticked: Master stores each answer and shows it to the owner (overview for a trial, request list and organisation for an access request)."""
    def test_a_trial_with_every_box_ticked_is_recorded(self):
        d = self.signup(profile=ALL, want_code=True)
        org = [o for o in self.call("GET", "/api/license/admin/overview", headers=self.owner())[1]["orgs"] if o["org_id"] == d["org_id"]][0]
        self.assertEqual(org["profile"], ALL)
        self.assertEqual(len(org["profile"]["features"]), 9); self.assertEqual(len(org["profile"]["goals"]), 6)

    def test_an_access_request_with_every_box_ticked_is_recorded_and_follows_the_organisation(self):
        self.n += 1
        body = {"name": "Bo Test", "email": f"bo{time.time_ns()}@example.com", "org_name": f"Bo Ltd {time.time_ns()}", "profile": ALL}
        s, d, _ = self.call("POST", "/api/license/request", body); self.assertEqual(s, 201, d)
        row = [r for r in self.call("GET", "/api/license/admin/requests", headers=self.owner())[1]["requests"] if r["id"] == d["request_id"]][0]
        self.assertEqual(row["profile"], ALL)
        s, a, _ = self.call("POST", "/api/license/admin/requests/decide", {"request_id": d["request_id"], "decision": "approve", "setup": {}}, headers=self.owner()); self.assertEqual(s, 200, a)
        row = [r for r in self.call("GET", "/api/license/admin/requests", headers=self.owner())[1]["requests"] if r["id"] == d["request_id"]][0]
        org = [o for o in self.call("GET", "/api/license/admin/overview", headers=self.owner())[1]["orgs"] if o["org_id"] == row["org_id"]][0]
        self.assertEqual(org["profile"], ALL)

    def test_a_form_without_a_profile_still_works(self):
        d = self.signup(want_code=True); self.assertIn("org_id", d)


if __name__ == "__main__":
    unittest.main()
