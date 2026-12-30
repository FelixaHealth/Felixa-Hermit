import os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import engine_connector as ec


class T(unittest.TestCase):
    def test_it_reports_seconds_for_each_round_and_sends_no_chat(self):
        sent = []
        def post(path, body, timeout=30): sent.append((path, body)); return {"text": "ok"}
        with mock.patch.object(ec, "tester_reader", lambda k, model=None: ("claude_login", {"key": "claude_cli", "model": "m", "consent_cloud": True, "x": 1})), mock.patch.object(ec, "_post_json", post):
            r = ec.speed_test()
        self.assertTrue(r["ok"]); self.assertEqual(len(r["seconds"]), 2)
        self.assertEqual({p for p, _ in sent}, {"/api/ai/read"}); self.assertNotIn("x", sent[0][1]["engine"])

    def test_it_says_so_when_the_login_is_off(self):
        with mock.patch.object(ec, "tester_reader", lambda k, model=None: None):
            self.assertFalse(ec.speed_test()["ok"])

    def test_it_says_so_when_the_engine_is_silent(self):
        def post(*a, **k): raise OSError("down")
        with mock.patch.object(ec, "tester_reader", lambda k, model=None: ("claude_login", {"key": "claude_cli"})), mock.patch.object(ec, "_post_json", post):
            self.assertFalse(ec.speed_test()["ok"])

    def test_the_runs_come_from_the_engine_and_a_silent_engine_gives_an_empty_list(self):
        with mock.patch.object(ec, "_get", lambda path, timeout=5: {"runs": [{"took": 20}], "count": 1}):
            r = ec.speed_runs(); self.assertTrue(r["ok"]); self.assertEqual(r["runs"][0]["took"], 20)
        def down(*a, **k): raise OSError("down")
        with mock.patch.object(ec, "_get", down):
            r = ec.speed_runs(); self.assertFalse(r["ok"]); self.assertEqual(r["runs"], [])


if __name__ == "__main__": unittest.main()
