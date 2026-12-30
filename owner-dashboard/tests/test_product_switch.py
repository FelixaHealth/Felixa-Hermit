"""The owner's per-organization switches for Hermit and Phantom (Master, Engine page): what the list says and what the switch does."""
import os, sys, tempfile, time, unittest
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import store


class T(unittest.TestCase):
    def row(self, oid):
        return next(a for a in store.list_addons() if a["org_id"] == oid)

    def test_the_list_shows_the_saved_switch_and_whether_a_trial_is_open(self):
        paid = store.create_org("Switch Paid", "US", "Team", "Active")
        r = self.row(paid)
        self.assertEqual((r["hermit_switch"], r["phantom_switch"], r["trial"]), (True, False, False))       # Hermit on by default, Phantom needs a switch
        self.assertEqual((r["hermit"], r["phantom"]), (True, False))
        store.set_addon(paid, "phantom", True); store.set_addon(paid, "hermit", False)
        r = self.row(paid); self.assertEqual((r["hermit_switch"], r["phantom_switch"], r["hermit"], r["phantom"]), (False, True, False, True))
        self.assertEqual(store.family_for(paid), "phantom")                                                    # the switch is what Master runs for the organization

    def test_a_trial_is_open_whatever_the_switch_says(self):
        trial = store.create_org("Switch Trial", "US", "Team", "Trial")
        r = self.row(trial); self.assertTrue(r["trial"]); self.assertEqual((r["phantom_switch"], r["phantom"], r["hermit"]), (False, True, True))   # off, yet open while the trial runs
        self.assertEqual(store.family_for(trial), "both")


if __name__ == "__main__":
    unittest.main()
