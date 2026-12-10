"""The Master's top bar has an Organizations button, the old top tabs and the Distribution view are gone, and each organization has its own folder page (owner only)."""
import os, re, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_license import Base

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web")


def read(name):
    with open(os.path.join(WEB, name), encoding="utf8") as f:
        return f.read()


class OrgFolder(Base):
    def get(self, path, headers=None):
        c = __import__("http.client").client.HTTPConnection("127.0.0.1", self.port)
        c.request("GET", path, headers=headers or {}); r = c.getresponse(); body = r.read(); c.close(); return r.status, body, r

    def test_the_page_is_for_the_owner_only(self):
        s, _, r = self.get("/organization.html?org=x"); self.assertEqual((s, r.getheader("Location")), (302, "login.html"))
        s, body, _ = self.get("/organization.html?org=x", self.viewer()); self.assertEqual(s, 404)
        s, body, _ = self.get("/organization.html?org=x", self.owner()); self.assertEqual(s, 200); self.assertIn(b"otabs", body)

    def test_the_scripts_are_served(self):
        for f in ("organization.js", "orgmenu.js"):
            s, body, r = self.get("/" + f); self.assertEqual(s, 200, f); self.assertTrue(r.getheader("Content-Type").startswith("text/javascript"))

    def test_the_page_has_the_five_folders_in_order(self):
        html = read("organization.html")
        self.assertEqual(re.findall(r'<button role="tab" id="t-(\w+)"', html), ["products", "time", "engines", "keys", "payments"])
        for k in ("products", "time", "engines", "keys", "payments"):
            self.assertIn(f'id="f-{k}"', html)

    def test_the_top_tabs_and_the_distribution_view_are_gone(self):
        idx, js = read("index.html"), read("master.js")
        for gone in ('id="mtabs"', 'class="mtab"', 'id="v-dist"', "Distribution", 'aria-controls="v-dist"'):
            self.assertNotIn(gone, idx, gone)
        self.assertNotIn("distribution", js.lower()); self.assertNotIn("mtab", js)
        self.assertNotIn('"distribution"', read("sidemenu.js"))

    def test_the_organizations_button_is_loaded_on_the_home_and_the_folder_page(self):
        self.assertIn('src="orgmenu.js"', read("index.html")); self.assertIn('src="orgmenu.js"', read("organization.html"))
        js = read("orgmenu.js")
        self.assertIn('id: "orgs-btn"', js); self.assertIn("organization.html?org=", js); self.assertIn("api/license/admin/overview", js)

    def test_the_folders_use_only_routes_that_exist_and_show_no_secret(self):
        js = read("organization.js")
        for route in ("api/license/admin/overview", "api/license/admin/set", "api/license/admin/ledger", "api/license/admin/options", "api/keys/admin", "api/keys/admin/set"):
            self.assertIn(route, js, route)
        self.assertNotRegex(js, r"innerHTML|document\.write|eval\(")


if __name__ == "__main__":
    unittest.main()
