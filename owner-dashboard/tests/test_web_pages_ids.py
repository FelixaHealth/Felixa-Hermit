"""The sign-in pages of Master (reset, accept) are plain files whose script looks elements up by id. A page that loses an id stops its script at that line and the form never appears
(the reset page did once, when its logo image became the Felixa Infinity video). This reads each script and checks that every id it looks up is in its page."""
import re, unittest
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "web"


class WebPageIds(unittest.TestCase):
    def check(self, name):
        html, js = (WEB / (name + ".html")).read_text(encoding="utf-8"), (WEB / (name + ".js")).read_text(encoding="utf-8")
        have = set(re.findall(r'\bid="([^"]+)"', html))
        used = set(re.findall(r"\$\('([A-Za-z0-9_-]+)'\)", js)) | set(re.findall(r"getElementById\('([A-Za-z0-9_-]+)'\)", js))
        self.assertEqual(sorted(used - have), [], name + ".js looks up ids that " + name + ".html does not have")

    def test_the_reset_page_has_every_id_its_script_uses(self): self.check("reset")
    def test_the_accept_page_has_every_id_its_script_uses(self): self.check("accept")


if __name__ == "__main__":
    unittest.main()
