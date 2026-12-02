"""The pull worker key: made by the server itself when nothing is set, shown only to the owner."""
import os, subprocess, sys, tempfile, stat, unittest, json

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(env_extra):
    d = tempfile.mkdtemp()
    env = {k: v for k, v in os.environ.items() if not k.startswith("HERMIT_")}
    env.update({"HERMIT_DATA": d, **env_extra})
    code = "import config, os, json; print(json.dumps({'key': config.WORKER_KEY, 'ingest': config.INGEST_KEY, 'exists': os.path.exists(os.path.join(config.DATA, 'worker.key'))}))"
    r = subprocess.run([sys.executable, "-c", code], cwd=HERE, env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-400:]
    return json.loads(r.stdout.strip().splitlines()[-1]), d


class AutoKey(unittest.TestCase):
    def test_pull_mode_makes_its_own_key(self):
        o, d = run({"HERMIT_CONTRIBUTE": "1", "HERMIT_CONTRIB_WORKER": "pull"})
        self.assertGreaterEqual(len(o["key"]), 24); self.assertNotEqual(o["key"], o["ingest"]); self.assertTrue(o["exists"])
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(d, "worker.key")).st_mode), 0o600)

    def test_the_same_key_after_a_restart(self):
        o, d = run({"HERMIT_CONTRIBUTE": "1", "HERMIT_CONTRIB_WORKER": "pull"})
        env = {k: v for k, v in os.environ.items() if not k.startswith("HERMIT_")}; env.update({"HERMIT_DATA": d, "HERMIT_CONTRIBUTE": "1", "HERMIT_CONTRIB_WORKER": "pull"})
        r = subprocess.run([sys.executable, "-c", "import config; print(config.WORKER_KEY)"], cwd=HERE, env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.strip(), o["key"])

    def test_the_environment_wins(self):
        o, d = run({"HERMIT_CONTRIBUTE": "1", "HERMIT_CONTRIB_WORKER": "pull", "HERMIT_WORKER_KEY": "k" * 30})
        self.assertEqual(o["key"], "k" * 30); self.assertFalse(o["exists"])

    def test_no_key_when_the_feature_is_off_or_local(self):
        for extra in ({}, {"HERMIT_CONTRIBUTE": "1"}, {"HERMIT_CONTRIBUTE": "1", "HERMIT_CONTRIB_WORKER": "local"}):
            o, d = run(extra); self.assertEqual(o["key"], ""); self.assertFalse(o["exists"])


if __name__ == "__main__":
    unittest.main()


class SessionLength(unittest.TestCase):
    def _hours(self, extra):
        env = {k: v for k, v in os.environ.items() if not k.startswith("HERMIT_")}
        env.update({"HERMIT_DATA": tempfile.mkdtemp(), **extra})
        r = subprocess.run([sys.executable, "-c", "import config; print(config.SESSION_HOURS)"], cwd=HERE, env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-300:]); return int(r.stdout.strip())

    def test_default_is_half_a_day(self):
        self.assertEqual(self._hours({}), 12)

    def test_the_setting_makes_it_ninety_days(self):
        self.assertEqual(self._hours({"HERMIT_SESSION_HOURS": "2160"}), 2160)

    def test_the_dockerfile_sets_ninety_days(self):
        root = os.path.dirname(HERE)
        self.assertIn("HERMIT_SESSION_HOURS=2160", open(os.path.join(root, "Dockerfile")).read())
