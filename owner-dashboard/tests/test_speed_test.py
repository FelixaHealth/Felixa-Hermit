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

    def test_the_claude_model_is_haiku_until_the_owner_picks_and_only_known_models_are_kept(self):
        saved = {}
        with mock.patch.object(ec.store, "get_setting", lambda k: saved.get(k)), mock.patch.object(ec.store, "set_setting", lambda k, v: saved.__setitem__(k, v)):
            self.assertEqual(ec.claude_model(), "haiku"); ec.set_claude_model("sonnet"); self.assertEqual(ec.claude_model(), "sonnet")
            with self.assertRaises(ValueError): ec.set_claude_model("opus")
            saved["claude_model"] = "junk"; self.assertEqual(ec.claude_model(), "haiku")


if __name__ == "__main__": unittest.main()


class PickTest(unittest.TestCase):
    def test_another_reader_takes_a_model_from_its_own_list(self):
        eng = {"engines": [{"key": "codex_cli", "available": True, "models": [{"id": "default"}, {"id": "gpt-4o-mini"}]}, {"key": "ollama", "available": True, "models": [{"id": "qwen2.5:7b"}]}]}
        with mock.patch.object(ec, "_get", lambda p, t=3: eng), mock.patch.object(ec, "_codex_login_on", lambda: True), mock.patch.object(ec, "login_status", lambda k: {"logged_in": True}):
            self.assertEqual(ec.tester_reader("codex_cli", "gpt-4o-mini")[1].get("model"), "gpt-4o-mini")
            self.assertNotEqual(ec.tester_reader("codex_cli", "gpt-9")[1].get("model"), "gpt-9")          # not on its list
            self.assertEqual(ec.tester_reader("ollama", "qwen2.5:7b")[1].get("model"), "qwen2.5:7b")

    def test_the_claude_login_reads_with_the_testers_model_else_the_owners(self):
        eng = {"claude_cli": {"available": True}}
        with mock.patch.object(ec, "_get", lambda p, t=3: {"engines": [{"key": "claude_cli", "available": True}]}), mock.patch.object(ec, "_claude_login_on", lambda: True), mock.patch.object(ec, "login_status", lambda k: {"logged_in": True}), mock.patch.object(ec, "claude_model", lambda: "sonnet"):
            self.assertEqual(ec.tester_reader("claude_cli", "haiku")[1]["model"], "haiku")          # picked in the app
            label, engine = ec.tester_reader("claude_cli", "qwen")                                   # not a Claude model: the owner's pick
        self.assertEqual((label, engine["model"]), ("claude_login", "sonnet"))
        with mock.patch.object(ec, "claude_model", lambda: "haiku"): self.assertEqual(ec._engine("claude_cli")["model"], "haiku")
