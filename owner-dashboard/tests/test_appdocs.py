"""The app documentation page: the manual pages that licensed customers do not see, for the owner only (hermit-app/tools/export_manual_pages.js writes it)."""
import os, re, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_license import Base
import config

TITLES = ["Running an analysis", "Manual: Escalation (FEM)", "Manual: Toxic (TEM)", "Manual: Pattern Map and Flags"]
IDS = ["man-run", "man-fem", "man-tem", "man-map"]


class AppDocs(Base):
    def get(self, path, headers=None):
        c = __import__("http.client").client.HTTPConnection("127.0.0.1", self.port)
        c.request("GET", path, headers=headers or {}); r = c.getresponse(); body = r.read(); c.close(); return r.status, body, r

    def page(self):
        s, body, r = self.get("/appdocs.html", self.owner()); self.assertEqual(s, 200); return body.decode("utf8"), r

    def test_a_person_who_is_not_signed_in_is_sent_to_the_login_page(self):
        s, _, r = self.get("/appdocs.html"); self.assertEqual((s, r.getheader("Location")), (302, "/login.html"))

    def test_a_signed_in_person_who_is_not_the_owner_gets_not_found(self):
        s, body, _ = self.get("/appdocs.html", self.viewer()); self.assertEqual(s, 404); self.assertNotIn(b"Running an analysis", body)

    def test_the_owner_gets_the_page_with_the_right_type_and_security_headers(self):
        text, r = self.page()
        self.assertTrue(r.getheader("Content-Type").startswith("text/html"))
        self.assertEqual(r.getheader("X-Content-Type-Options"), "nosniff"); self.assertEqual(r.getheader("X-Frame-Options"), "DENY")
        self.assertIn("default-src 'self'", r.getheader("Content-Security-Policy"))

    def test_it_works_with_the_licence_layer_on_and_off(self):
        for on in (True, False):
            config.LICENSE = on
            s, body, _ = self.get("/appdocs.html", self.owner()); self.assertEqual(s, 200, on)

    def test_it_has_the_four_pages_with_titles_and_anchors_and_a_contents_list(self):
        text, _ = self.page()
        for i, t in zip(IDS, TITLES):
            self.assertIn(f'id="{i}"', text); self.assertIn(f'href="#{i}"', text); self.assertIn(t, text)
        self.assertGreaterEqual(text.count("<svg"), 4)                       # the four figures of "Running an analysis"
        self.assertIn("For the owner only", text); self.assertIn("Licensed customers do not see them", text)

    def test_the_page_has_no_script_no_inline_style_and_no_outside_address(self):
        text, _ = self.page()
        self.assertNotRegex(text, r"(?i)<script"); self.assertNotRegex(text, r"(?i)<style"); self.assertNotRegex(text, r'(?i)\sstyle="')
        self.assertNotRegex(text, r"(?i)https?://"); self.assertNotRegex(text, r"(?i)\son[a-z]+=")
        self.assertEqual(sorted(set(re.findall(r'<link rel="stylesheet" href="([^"]+)"', text))), ["appdocs.css", "style.css"])

    def test_links_in_the_pages_stay_on_the_page_and_the_header_has_the_owner_links(self):
        text, _ = self.page()
        main = text[text.index("<main"):]
        self.assertEqual([h for h in re.findall(r'<a [^>]*href="([^"]*)"', main) if not h.startswith("#")], [])
        head = text[:text.index("<main")]
        self.assertEqual(re.findall(r'<a [^>]*href="([^"]*)"', head), [])                 # the header has no text links: the back arrow comes with the menu script and goes to a relative address
        js = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "sidemenu.js"), encoding="utf8").read(); self.assertIn('a.href = "./#access"', js); self.assertIn("appdocs.html", js)

    def test_the_stylesheet_is_served_with_the_right_type_and_defines_the_variables_the_figures_use(self):
        s, body, r = self.get("/appdocs.css"); self.assertEqual(s, 200); self.assertTrue(r.getheader("Content-Type").startswith("text/css"))
        css = body.decode("utf8"); self.assertIn("--ink2", css); self.assertIn("--s1", css)

    def test_the_page_carries_the_original_wording_of_the_pages(self):
        text, _ = self.page()
        self.assertRegex(text, r"(?i)engine")                                  # owner only on purpose: these pages say what a customer must not read

    def test_the_owner_menu_links_to_it_for_owners_only(self):
        # the Master's side menu (sidemenu.js) builds its items from /api/me; the documentation entry is added only for the owner
        with open(os.path.join(os.path.dirname(__file__), "..", "web", "sidemenu.js"), encoding="utf8") as f: js = f.read()
        self.assertIn('if (owner) groups.push({ k: "about", label: "About"', js); self.assertIn('["appdocs", "App documentation", "appdocs.html"', js)      # the owner's About group holds it
        self.assertIn('"appdocs.html"', js)


if __name__ == "__main__":
    unittest.main()
