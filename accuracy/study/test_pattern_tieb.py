import json, os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "engine", "server"))
from ptb_app import patterns as P

MAP = json.load(open(os.path.join(ROOT, "docs", "pattern_tieb.json")))


class PatternTieb(unittest.TestCase):
    def test_every_pattern_is_listed_once_and_every_step_exists(self):
        keys = {p["key"] for p in P.LIBRARY}
        self.assertEqual({k for k in MAP if k != "about"}, keys)
        for p in P.LIBRARY:
            steps = [s["key"] for s in p["step_defs"]]
            for mark, step in MAP[p["key"]].items():
                if step is not None:
                    self.assertIn(step, steps, f"{p['key']} {mark}")

    def test_marks_follow_the_order_rule_inside_each_pattern(self):
        """T once, first T < first I <= first E < B, T never on the same step as I or E, by step position."""
        for p in P.LIBRARY:
            steps = [s["key"] for s in p["step_defs"]]
            pos = {m: (steps.index(v) if v else None) for m, v in ((m, MAP[p["key"]][m]) for m in "TIEB")}
            present = [(m, pos[m]) for m in "TIEB" if pos[m] is not None]
            for (m1, a), (m2, b) in zip(present, present[1:]):
                self.assertTrue(a < b or (a == b and (m1, m2) == ("I", "E")), f"{p['key']}: {m1} at {a} then {m2} at {b}")


if __name__ == "__main__":
    unittest.main()
