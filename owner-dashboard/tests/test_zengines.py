import json, os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import engine_connector as ec

class Run:
    def __init__(self, out): self.stdout = out

class Engines(unittest.TestCase):
    def test_no_claude_command_is_off_with_advice(self):
        with mock.patch.object(ec.shutil, "which", return_value=None):
            s = ec.claude_login_status()
            self.assertFalse(ec.claude_reconnect()["started"])
        self.assertEqual(s["state"], "off"); self.assertFalse(s["installed"])

    def test_signed_in_and_switched_on_is_green(self):
        with mock.patch.object(ec.shutil, "which", return_value="/x/claude"), mock.patch.object(ec.subprocess, "run", return_value=Run(json.dumps({"loggedIn": True}))), mock.patch.dict(os.environ, {"HERMIT_CLAUDE_LOGIN": "1"}):
            self.assertEqual(ec.claude_login_status()["state"], "on")

    def test_signed_out_is_orange(self):
        with mock.patch.object(ec.shutil, "which", return_value="/x/claude"), mock.patch.object(ec.subprocess, "run", return_value=Run(json.dumps({"loggedIn": False}))), mock.patch.dict(os.environ, {"HERMIT_CLAUDE_LOGIN": "1"}):
            s = ec.claude_login_status()
        self.assertEqual(s["state"], "off"); self.assertIn("Reconnect", s["advice"])

    def test_signed_in_but_switched_off_is_orange(self):
        with mock.patch.object(ec.shutil, "which", return_value="/x/claude"), mock.patch.object(ec.subprocess, "run", return_value=Run(json.dumps({"loggedIn": True}))), mock.patch.dict(os.environ, {"HERMIT_CLAUDE_LOGIN": "0"}):
            self.assertEqual(ec.claude_login_status()["state"], "off")

    def test_customers_never_get_the_claude_login(self):
        with mock.patch.object(ec, "status", return_value={"connected": True, "engine": "claude_login"}), mock.patch.object(ec, "_engine", side_effect=lambda k: {"key": k}):
            label, eng = ec.reader_for_app()
        self.assertEqual(label, "word_rules"); self.assertEqual(eng, {"key": "rules"})

    def test_code_is_checked_before_it_is_used(self):
        self.assertFalse(ec.claude_submit_code("x y")["ok"])
        self.assertFalse(ec.claude_submit_code("abcdefgh123")["ok"])      # no sign-in running

    def test_engines_status_shape(self):
        with mock.patch.object(ec, "ollama_status", return_value={"reachable": True, "model_ready": True, "model": "m", "advice": "Ready"}), mock.patch.object(ec, "claude_login_status", return_value={"state": "off"}):
            e = ec.engines_status()
        self.assertEqual(e["hermit_engine"]["state"], "on"); self.assertEqual(e["claude_login"]["label"], "Claude login")

if __name__ == "__main__": unittest.main()
