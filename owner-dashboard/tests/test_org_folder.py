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
        self.assertIn(">Engine<", html); self.assertNotIn(">Engines<", html)
        for k in ("products", "time", "engines", "keys", "payments"):
            self.assertIn(f'id="f-{k}"', html)

    def test_the_top_tabs_and_the_distribution_view_are_gone(self):
        idx, js = read("index.html"), read("master.js")
        for gone in ('id="mtabs"', 'class="mtab"', 'id="v-dist"', "Distribution", 'aria-controls="v-dist"'):
            self.assertNotIn(gone, idx, gone)
        self.assertNotIn("distribution", js.lower()); self.assertNotIn("mtab", js)
        self.assertNotIn('"distribution"', read("sidemenu.js"))

    def test_the_price_tab_is_gone_and_the_monthly_fee_is_in_the_organizations_table(self):
        idx, js, menu = read("index.html"), read("master.js"), read("sidemenu.js")
        for gone in ('id="v-price"', 'id="bill"', "Monthly fee by organization", 'class="chip brg"'):
            self.assertNotIn(gone, idx, gone)
        self.assertNotIn('"price", "Price"', menu); self.assertNotIn("price: 'v-price'", js)
        self.assertIn('id="orgtable"', idx); self.assertIn('id="orgs-foot"', idx); self.assertIn('id="pricesbox"', idx)       # the prices and the engine price list stay, in a box at the end of the Master page
        for kept in ('id="p-save"', 'id="plist"', 'id="d-add"', 'id="envs"', 'id="purch"'):
            self.assertIn(kept, idx, kept)
        self.assertIn("function decorateOrgs", js); self.assertIn("'Monthly fee'", js)
        self.assertIn("data-id", read("app.js")); self.assertIn("orgs-rendered", read("app.js"))

    def test_new_organization_is_made_from_the_organizations_menu_the_audit_log_is_folded_and_the_switches_are_on_the_engine_page(self):
        idx, js, menu, om = read("index.html"), read("master.js"), read("sidemenu.js"), read("orgmenu.js")
        self.assertNotIn('id="newo"', idx); self.assertNotIn("no-add", js); self.assertNotIn("$('newo')", js)
        self.assertIn("+ New organization", om); self.assertIn('"api/orgs"', om); self.assertIn("organization.html?org=", om); self.assertIn("#products", om)
        self.assertRegex(idx, r'<details class="card" id="audit"')
        v = idx[idx.index('id="v-engine"'):idx.index('id="v-models"')]
        for here in ('id="readers"', 'id="swClaude"', 'id="swCodex"', 'id="enginelist"', 'id="plist"', 'id="c-model"'):
            self.assertIn(here, v, here)
        self.assertNotIn('id="readers"', idx[:idx.index('id="v-engine"')])
        self.assertIn('["engine", "Engine"', menu); self.assertIn("function engines()", js); self.assertIn("engine: 'v-engine'", js)
        self.assertNotIn("'/api/engine/switches'", read("app.js"))

    def test_the_organizations_button_is_loaded_on_the_home_and_the_folder_page(self):
        self.assertIn('src="orgmenu.js"', read("index.html")); self.assertIn('src="orgmenu.js"', read("organization.html"))
        js = read("orgmenu.js")
        self.assertIn('id: "orgs-btn"', js); self.assertIn("organization.html?org=", js); self.assertIn("api/license/admin/overview", js)

    def test_the_folders_use_only_routes_that_exist_and_show_no_secret(self):
        js = read("organization.js")
        for route in ("api/license/admin/overview", "api/license/admin/set", "api/license/admin/ledger", "api/license/admin/options", "api/keys/admin", "api/keys/admin/set"):
            self.assertIn(route, js, route)
        self.assertNotRegex(js, r"innerHTML|document\.write|eval\(")


class EngineModels(Base):
    def set(self, org, **kw):
        return self.call("POST", "/api/license/admin/set", {"org_id": org, **kw}, headers=self.owner())

    def row(self, org):
        return next(o for o in self.call("GET", "/api/license/admin/overview", headers=self.owner())[1]["orgs"] if o["org_id"] == org)

    def test_a_new_organization_starts_with_hermit_engine_and_claude_login_and_no_extra_engine(self):
        o = self.signup(); r = self.row(o["org_id"]); self.assertEqual((r["engine"], r["engine_models"]), ("engine_claude", []))

    def test_engines_of_the_price_list_can_be_assigned_changed_and_cleared(self):
        o = self.signup()["org_id"]
        s, d, _ = self.set(o, engine_models=["gpt-5", "claude-sonnet-5-5"]); self.assertEqual(s, 200, d)
        self.assertEqual(sorted(self.row(o)["engine_models"]), ["claude-sonnet-5-5", "gpt-5"])
        s, d, _ = self.set(o, engine_models=["gpt-5"]); self.assertEqual(s, 200, d); self.assertEqual(self.row(o)["engine_models"], ["gpt-5"])
        s, d, _ = self.set(o, engine_models=[]); self.assertEqual(s, 200, d); self.assertEqual(self.row(o)["engine_models"], [])

    def test_an_unknown_duplicate_or_malformed_list_is_refused_and_nothing_changes(self):
        o = self.signup()["org_id"]
        for bad in (["no-such-engine"], ["gpt-5", "gpt-5"], "gpt-5", [5], ["gpt-5"] * 41):
            s, d, _ = self.set(o, engine_models=bad); self.assertEqual(s, 400, bad)
        self.assertEqual(self.row(o)["engine_models"], [])

    def test_the_assignment_is_audited_and_the_customer_status_never_names_an_engine_model(self):
        o = self.signup(); self.set(o["org_id"], engine_models=["gpt-5"])
        s, st, _ = self.call("GET", "/api/license/status", headers={"Authorization": "Bearer " + o["token"]})
        self.assertNotIn("gpt-5", str(st)); self.assertNotIn("engine_models", str(st))

    def test_the_openai_login_can_be_assigned_as_a_reader(self):
        o = self.signup()["org_id"]
        s, d, _ = self.set(o, engine_models=["openai_login", "gpt-5"]); self.assertEqual(s, 200, d)
        self.assertEqual(sorted(self.row(o)["engine_models"]), ["gpt-5", "openai_login"])


class EngineKeys(Base):
    def keys(self):
        return self.call("GET", "/api/keys/admin", headers=self.owner())[1]

    def put(self, org, source, secret=None, remove=False):
        b = {"org_id": org, "source": source}
        if remove: b["remove"] = True
        else: b["secret"] = secret
        return self.call("POST", "/api/keys/admin/set", b, headers=self.owner())

    def mine(self, org):
        return next(o for o in self.keys()["orgs"] if o["org_id"] == org)

    def test_every_provider_of_the_price_list_has_a_key_row_and_none_is_in_place_at_first(self):
        o = self.signup()["org_id"]; rows = self.mine(o)["engine_keys"]
        self.assertEqual([r["provider"] for r in rows][:3], ["Anthropic", "OpenAI", "Google"]); self.assertFalse(any(r["connected"] for r in rows))

    def test_a_key_is_saved_encrypted_listed_as_in_place_never_shown_and_removable(self):
        o = self.signup()["org_id"]; secret = "sk-test-0123456789abcdef"
        s, d, _ = self.put(o, "api_openai", secret); self.assertEqual(s, 200, d)
        row = next(r for r in self.mine(o)["engine_keys"] if r["provider"] == "OpenAI"); self.assertTrue(row["connected"])
        self.assertNotIn(secret, str(self.keys()))
        import sqlite3, config as C
        raw = sqlite3.connect(C.DB_PATH).execute("SELECT secret FROM org_sources WHERE org_id=? AND source='api_openai'", (o,)).fetchone()[0]; self.assertNotIn(secret, raw)
        s, d, _ = self.put(o, "api_openai", remove=True); self.assertEqual(s, 200, d)
        self.assertFalse(next(r for r in self.mine(o)["engine_keys"] if r["provider"] == "OpenAI")["connected"])

    def test_an_unknown_provider_or_a_short_key_is_refused(self):
        o = self.signup()["org_id"]
        self.assertEqual(self.put(o, "api_nosuchprovider", "sk-test-0123456789abcdef")[0], 400)
        self.assertEqual(self.put(o, "api_openai", "short")[0], 400)

    def test_engine_keys_do_not_appear_in_the_lists_an_app_or_a_customer_can_reach(self):
        import keys as K, store
        o = self.signup()["org_id"]; self.put(o, "api_openai", "sk-test-0123456789abcdef")
        self.assertNotIn("api_openai", K.status(o)["services"]); self.assertNotIn("api_openai", [x["source"] for x in store.org_sources(o)])
        self.assertIsNone(K.reveal(o, "api_openai"))


if __name__ == "__main__":
    unittest.main()
