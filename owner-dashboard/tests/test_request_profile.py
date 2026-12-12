"""The trial and access forms send a profile: goals, group size, admins, devices, features. Master keeps what is valid and shows it to the owner."""
import os, sys, tempfile, unittest
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import licensing as L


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


if __name__ == "__main__":
    unittest.main()
