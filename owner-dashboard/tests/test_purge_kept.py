"""The switch that removes saved recordings and added files: off by default, and it takes only those."""
import os, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import purge_kept

ALL = ["recordings/recordings.db", "recordings/1.sound", "added.db", "engine/added/up_0123456789ab.json", "felixa.db", "engine/sources.json", "engine/reviews.db"]


def server(**more):
    root = Path(tempfile.mkdtemp(prefix="purge-"))
    for name in ALL:
        p = root / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text("x")
    return root, {"HERMIT_DATA": str(root), "PTB_DATA_DIR": str(root / "engine"), **more}


def left(root): return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())


class Purge(unittest.TestCase):
    def test_nothing_happens_unless_the_switch_is_on(self):
        for env in ({}, {"HERMIT_PURGE_KEPT": "0"}, {"HERMIT_PURGE_KEPT": "1", "HERMIT_KEEP_RECORDINGS": "1"}, {"HERMIT_PURGE_KEPT": "1", "PTB_KEEP_UPLOADS": "1"}):
            root, full = server(**env)
            self.assertIsNone(purge_kept.purge(full))
            self.assertEqual(left(root), sorted(ALL))

    def test_only_recordings_and_added_files_go(self):
        root, env = server(HERMIT_PURGE_KEPT="1")
        self.assertEqual(purge_kept.purge(env), (2, 1))
        self.assertEqual(left(root), ["engine/reviews.db", "engine/sources.json", "felixa.db"])
        self.assertEqual(purge_kept.purge(env), (0, 0))


if __name__ == "__main__":
    unittest.main()
