"""The Master tells every screen which build it serves, and the side menu has a row that compares it with the one the screen was opened with."""
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_license import Base

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web")


def read(name):
    with open(os.path.join(WEB, name), encoding="utf8") as f:
        return f.read()


class UpdateCheck(Base):
    def health(self):
        c = __import__("http.client").client.HTTPConnection("127.0.0.1", self.port)
        c.request("GET", "/healthz"); r = c.getresponse(); body = json.loads(r.read()); c.close(); return r.status, body

    def test_health_carries_a_short_build_mark_that_is_open_to_everyone(self):
        s, body = self.health(); self.assertEqual(s, 200)
        self.assertRegex(body["build"], r"^[0-9a-f]{12}$"); self.assertTrue(body["ok"])
        self.assertEqual(self.health()[1]["build"], body["build"])

    def test_the_mark_changes_when_a_page_changes(self):
        import server
        before = server._build()
        self.assertEqual(before, server.BUILD)
        probe = os.path.join(WEB, "zz_probe.js")
        try:
            with open(probe, "w") as f: f.write("1")
            self.assertNotEqual(server._build(), before)
        finally:
            os.remove(probe)
        self.assertEqual(server._build(), before)

    def test_the_menu_row_sits_under_account_and_settings_before_sign_out(self):
        js = read("sidemenu.js")
        self.assertIn('{ act: "upd", icon: ICON.refresh, label: "Check for updates" }, { act: "out"', js)
        self.assertIn('b.dataset.act === "upd"', js)
        self.assertIn('"Up to date"', js)


if __name__ == "__main__":
    unittest.main()
