"""The Training Lab pages: the Hermit or Phantom chooser, and the three shared tap marks (Empathy, Conflict, Passive-aggressive). The server side is tested in test_teach_*.py; this checks the screens use it."""
import os, re, unittest

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web")


def read(name):
    with open(os.path.join(WEB, name), encoding="utf8") as f:
        return f.read()


class TeachScreens(unittest.TestCase):
    def test_every_teach_call_carries_the_engine_and_uploads_follow_it(self):
        js = read("teach.js")
        self.assertIn("ENGINE_PATHS", js)
        for path in ("next", "list", "answer", "undo", "skip", "unskip", "pattern", "tracks"):
            self.assertIn(path, re.search(r"ENGINE_PATHS = (.*);", js).group(1), path)
        self.assertIn('"engine=" + S.engine', js)
        self.assertIn("&engine=${S.engine}", read("teach_data.js"))
        self.assertIn('localStorage.getItem("teach_engine")', js)

    def test_the_chooser_is_on_the_desktop_pages_and_on_the_play_home(self):
        js, play = read("teach.js"), read("teach_play.js")
        self.assertIn("function engineStripHTML", js); self.assertIn("addEngineStrip(); wireTop(); wireEngine();", js)
        self.assertIn("UI.engineIcon(k, 46)", js)      # the crab and the frog are drawn as on the Master connection tiles
        self.assertIn("function engineHomeHTML", play); self.assertIn("${engineHomeHTML()}", play); self.assertIn('wireEngine()', play)
        for css in ("teach.css", "teach_play.css"):
            self.assertRegex(read(css), r"\.pl-engb|\.engrow")

    def test_the_round_asks_the_three_shared_questions_and_saves_and_undoes_them(self):
        play = read("teach_play.js")
        for k in ("empathy", "conflict", "passive"):
            self.assertRegex(play, r'\{ k: "%s",[^}]*step: 2, multi: true' % k)
            for table in ("PLAY_NAME", "PLAY_SHORT", "PLAY_WHAT"):
                self.assertIn(k, re.search(table + r" = \{(.*?)\};", play).group(1), table + k)
        self.assertIn('api("api/teach/tracks", { item: it.id, tracks: { empathy: pAll(P.ans.empathy), conflict: pAll(P.ans.conflict), passive: pAll(P.ans.passive) }', play)
        self.assertIn('api("api/teach/tracks/undo", { item: P.it.id })', play)

    def test_the_images_are_served(self):
        self.assertTrue(os.path.exists(os.path.join(WEB, "hermit-crab.png")) and os.path.exists(os.path.join(WEB, "phantom-frog.png")))


if __name__ == "__main__":
    unittest.main()
