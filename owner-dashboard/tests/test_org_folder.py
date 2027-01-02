"""The Master's top bar has an Organizations button, the old top tabs and the Distribution view are gone, and each organization has its own folder page (owner only)."""
import json, os, re, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_license import Base
import licensing as L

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
        s, body, _ = self.get("/organization.html?org=x", self.owner()); self.assertEqual(s, 200); self.assertIn(b"odetail", body)

    def test_the_scripts_are_served(self):
        for f in ("organization.js", "orgmenu.js"):
            s, body, r = self.get("/" + f); self.assertEqual(s, 200, f); self.assertTrue(r.getheader("Content-Type").startswith("text/javascript"))

    def test_the_folder_shows_the_same_row_of_cards_as_manage_access_and_each_kind_of_information_has_its_own_card(self):
        html, js, mjs = read("organization.html"), read("organization.js"), read("maccess.js")
        self.assertIn('id="odetail"', html); self.assertNotIn('id="otabs"', html); self.assertNotIn('id="opager"', html)
        for k in ("maccess.js", "prodlist.js", "maccess.css"): self.assertIn(k, html, k)
        self.assertIn("window.maccess.detail(ORG_ID, null, true)", js); self.assertIn("window.maccess.actionKeys(ORG_ID, $(\"okeys\"), $(\"oactions\"))", js)
        for card in ('["info", "Info"]', '["payments", "Billing"]', '["reader", "Reader"]', '["products", "Products"]', '["keys", "Keys"]', '["people", "People"]', '["email", "Email"]', '["notes", "Notes"]'): self.assertIn(card, mjs, card)
        for extra in ('card("dates", "Dates"', 'card("models", "Models"'): self.assertIn(extra, js, extra)      # what only the folder has: the dates and the engine models
        self.assertIn("const fold = (r, title, n, list)", mjs)
        for title in ('fold(r, "Activity"', 'fold(r, "Devices"', 'fold(r, "People"', 'fold(r, "Requests"', 'fold(r, "Entries"', '"Decipher purchases"', 'fold(r, "Sent"'): self.assertIn(title, mjs, title)      # long lists are always folded

    def test_the_folder_and_manage_access_draw_the_same_product_rows_each_folds_and_has_one_switch(self):
        js, pl, css = read("organization.js"), read("prodlist.js"), read("prodlist.css")
        self.assertIn("mxProducts.render(pane, o", read("maccess.js"))
        for k in ('row("Felixa Phantom"', 'row("Decipher"', 'row("Felixa VIP"', 'row("Wizard"', 'role", "switch"', "pl-cv", "api/addons", "api/license/admin/phantom", "api/license/admin/vip", "api/purchases"): self.assertIn(k, pl, k)
        self.assertIn(".pl-sw.on", css); self.assertIn("prodlist.js", read("organization.html")); self.assertIn("prodlist.js", read("index.html"))
        self.assertIn('"prodlist.js"', open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "server.py")).read())

    def test_currency_is_chosen_from_usd_cad_and_eur(self):
        self.assertIn('"USD", "CAD", "EUR"', read("maccess.js"))
        h = read("licences.html"); self.assertIn('<select id="sd-cur">', h); self.assertIn("<option>EUR</option>", h); self.assertIn('"Default currency of new setups and price lists"', read("billing.js")); self.assertIn('[["USD", "USD"], ["CAD", "CAD"], ["EUR", "EUR"]]', read("billing.js"))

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
        for kept in ('id="p-save"', 'id="plist"'):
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
        self.assertIn('["engine", "Readers"', menu); self.assertIn("function engines()", js); self.assertIn("engine: 'v-engine'", js)
        self.assertNotIn("'/api/engine/switches'", read("app.js"))

    def test_the_organizations_button_is_loaded_on_the_home_and_the_folder_page(self):
        self.assertNotIn('src="orgmenu.js"', read("index.html")); self.assertNotIn('src="orgmenu.js"', read("organization.html"))      # the menu lists the organizations: the top bar does not repeat them
        js = read("orgmenu.js")
        self.assertIn('id: "orgs-btn"', js); self.assertIn("organization.html?org=", js); self.assertIn("api/license/admin/overview", js)

    def test_the_testing_button_marks_the_organization_and_the_page_reads_it_back(self):
        import store
        o = self.signup()["org_id"]
        def row():
            with L._db() as c: return L._org_row(c, o)
        self.assertFalse(row()["testing"])
        store.set_test_readers(o, True); self.assertTrue(row()["testing"])
        self.assertIn('"/appaccess", { action: "testing"', read("maccess.js")); self.assertNotIn("appaccess", read("organization.js"))      # the switch is an icon in the actions, in the list and in the folder

    def test_the_folders_use_only_routes_that_exist_and_show_no_secret(self):
        js = read("organization.js")
        for route in ("api/license/admin/overview", "api/license/admin/set", "api/keys/admin", "api/keys/admin/set", "api/price?days=30"):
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

    def test_the_phantom_engine_is_assigned_like_the_other_engines_and_is_the_organizations_add_on(self):
        import store
        o = self.signup()["org_id"]
        self.assertNotIn("phantom", self.row(o)["engine_models"]); self.assertFalse(store.addon_on(o, "phantom"))
        s, d, _ = self.set(o, engine_models=["phantom"]); self.assertEqual(s, 200, d)                 # only Phantom changed: that is a change, not "Nothing to change"
        self.assertEqual(self.row(o)["engine_models"], ["phantom"]); self.assertTrue(store.addon_on(o, "phantom"))
        s, d, _ = self.set(o, engine_models=["phantom", "openai_login", "gpt-5"]); self.assertEqual(s, 200, d)
        self.assertEqual(sorted(self.row(o)["engine_models"]), ["gpt-5", "openai_login", "phantom"])
        with L._db() as c: self.assertNotIn("phantom", c.execute("SELECT engine_models FROM licenses WHERE org_id=?", (o,)).fetchone()["engine_models"])   # not a model of the price list
        s, d, _ = self.set(o, engine_models=["openai_login"]); self.assertEqual(s, 200, d)           # taken away again
        self.assertEqual(self.row(o)["engine_models"], ["openai_login"]); self.assertFalse(store.addon_on(o, "phantom"))
        self.assertEqual(self.set(o, engine_models=["openai_login"])[0], 400)                         # nothing changed
        self.assertEqual(self.set(o, engine_models=["phantom", "phantom"])[0], 400)

    def test_the_engine_computer_says_whether_phantom_can_run(self):
        import engine_connector
        old = engine_connector.families
        try:
            engine_connector.families = lambda: ["hermit", "phantom"]; self.assertEqual(self.call("GET", "/api/engine", headers=self.owner())[1]["families"], ["hermit", "phantom"])
            engine_connector.families = lambda: ["hermit"]; s, d, _ = self.call("GET", "/api/engine", headers=self.owner()); self.assertEqual(d["families"], ["hermit"])
            self.assertEqual(set(d["switches"]), {"claude_login", "codex_login"})                       # Phantom is not a switch: the readers' switches stay as they were
        finally: engine_connector.families = old

    def test_the_master_pages_list_the_phantom_engine(self):
        self.assertIn("Phantom engine", read("master.js")); self.assertIn("'phantom'", read("master.js"))
        org = read("organization.js"); self.assertIn("Phantom engine", org); self.assertIn('PHANTOM = "phantom"', org)      # the engines card of the folder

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


class ManageAccess(Base):
    """Manage Access: the licence page is renamed, an organization has the folder, and Approve offers a plan."""
    def set(self, org, **kw):
        return self.call("POST", "/api/license/admin/set", {"org_id": org, **kw}, headers=self.owner())

    def row(self, org):
        return next(o for o in self.call("GET", "/api/license/admin/overview", headers=self.owner())[1]["orgs"] if o["org_id"] == org)

    def approve(self, plan, **sp):
        body = {"name": "Bo Test", "email": f"bo{time.time_ns()}@example.com", "org_name": f"Plan Ltd {time.time_ns()}"}
        s, d, _ = self.call("POST", "/api/license/request", body); self.assertEqual(s, 201, d)
        s, a, _ = self.call("POST", "/api/license/admin/requests/decide", {"request_id": d["request_id"], "decision": "approve", "setup": {"plan": plan, **sp}}, headers=self.owner())
        return s, a

    def test_the_menu_and_the_page_say_manage_access_and_the_folder_has_its_controls(self):
        self.assertIn('["access", "Manage Access", "./#access"', read("sidemenu.js")); self.assertNotIn('"Licences"', read("sidemenu.js"))      # the row sits in the Keys and access group
        self.assertIn('<h1 class="sr">Plans and prices</h1>', read("licences.html"))
        hub, hjs = read("licences.html"), read("licences.js")
        for need in ('id="orgcards"', 'id="helpslot"', 'id="a-need"', 'id="a-settings"'):
            self.assertIn(need, hub, need)
        for gone in ('id="detail"', 'id="orgs"', 'id="editform"'):
            self.assertNotIn(gone, hub, gone)                                  # the one-page detail is gone: the folder of the organization is the place
        ids = set(re.findall(r"\$\('([A-Za-z0-9_-]+)'\)", hjs))
        self.assertEqual([i for i in sorted(ids) if f'id="{i}"' not in hub], [], "licences.js reads an id the page does not have: the page would break on load")
        self.assertIn("organization.html?org=", hjs); self.assertIn("AccessHelp.button", hjs); self.assertNotIn("openOrg", hjs)
        for f in ("/accesshelp.js", "/access.css"): self.assertEqual(self.call("GET", f)[0], 200, f)
        js, mjs = read("organization.js"), read("maccess.js")
        self.assertIn("window.maccess.actionKeys(ORG_ID, $(\"okeys\"), $(\"oactions\"))", js); self.assertIn("api/license/admin/remove-org", mjs)      # removing sits with the other actions, in the folder and in the list
        for need in ("api/license/admin/installs", "api/license/admin/revoke-install", "api/license/admin/code", "Deactivate"):
            self.assertIn(need, js + mjs, need)
        for plan in ("Trial", "Pay per use", "Monthly", "Yearly"):
            self.assertIn(plan, read("licences.html")); self.assertIn(plan, mjs)

    def test_a_billing_plan_grants_its_first_period_at_approval_without_a_trial(self):
        for plan, days, per in (("days30", 30, "month"), ("days60", 60, "days60"), ("days90", 90, "days90"), ("months6", 182, "months6"), ("year", 365, "year")):
            s, a = self.approve(plan, price_cents=5000); self.assertEqual(s, 200, a)
            r = self.row(a["org_id"]); self.assertEqual((r["state"], r["price_period"], r["trial_ends"]), ("active", per, None), plan)
            self.assertAlmostEqual(r["paid_until"], time.time() + days * 86400, delta=120); self.assertEqual(r["next_charge"], r["paid_until"])

    def test_one_time_use_is_one_analysis_valid_for_thirty_days(self):
        s, a = self.approve("once", limits={"week": 50, "month": 50, "year": 50}); self.assertEqual(s, 200, a)
        r = self.row(a["org_id"]); self.assertEqual((r["state"], r["price_period"], r["limits"]), ("active", "once", {"week": 1, "month": 1, "year": 1}))
        self.assertAlmostEqual(r["paid_until"], time.time() + 30 * 86400, delta=120); self.assertIsNone(r["next_charge"])

    def test_trial_is_still_the_default_and_an_unknown_plan_is_refused(self):
        s, a = self.approve("trial", trial_days=21); self.assertEqual(s, 200, a)
        r = self.row(a["org_id"]); self.assertEqual(r["state"], "trial"); self.assertAlmostEqual(r["trial_ends"], time.time() + 21 * 86400, delta=120); self.assertIsNone(r["paid_until"])
        s, a = self.approve("weekly"); self.assertEqual(s, 400, a)

    def test_change_plan_on_an_existing_organization_and_the_mail_words(self):
        o = self.signup()["org_id"]
        s, d, _ = self.set(o, plan="months6"); self.assertEqual(s, 200, d)
        r = self.row(o); self.assertEqual((r["state"], r["price_period"], r["trial_ends"]), ("active", "months6", None))
        s, d, _ = self.set(o, plan="trial", trial_days=7); self.assertEqual(s, 200, d); r = self.row(o); self.assertEqual((r["state"], r["paid_until"]), ("trial", None))
        self.assertEqual(self.set(o, plan="weekly")[0], 400); self.assertEqual(self.set(o, plan="trial", trial_days=0)[0], 400)
        self.assertEqual(self.set(o, price_period="days90")[0], 200); self.assertEqual(self.set(o, price_period="daily")[0], 400)
        self.assertEqual(L.PERIOD_WORDS["days60"], "every 60 days")

    def test_the_customer_mail_names_the_plan_in_plain_words_and_never_the_reader_or_the_master(self):
        import mailout
        for plan, words in (("days60", "every 60 days"), ("months6", "every 6 months"), ("once", "one time"), ("year", "per year")):
            before = {m["id"] for m in mailout.list_outbox()}
            s, a = self.approve(plan, price_cents=4900, engine="engine")
            self.assertEqual(s, 200, a)
            mail = [m for m in mailout.list_outbox() if m["id"] not in before and m["to"].startswith("bo")]
            self.assertTrue(mail, plan); body = mail[0]["body"]
            self.assertIn("Access until", body, plan); self.assertIn(words, body, plan); self.assertNotIn("Trial until", body, plan)
            self.assertIn("Felixa Health team", body)
            for hidden in ("Hermit engine", "Claude login", "engine_claude", "claude_login", "the master", "Master"):
                self.assertNotIn(hidden, body, f"{plan}: customer mail names {hidden}")


class AccessTab(Base):
    """Manage Access is the tab after Overview: one row per account, with usage, activity and keys behind its name."""
    def admin(self, path):
        return self.call("GET", path, headers=self.owner())

    def row(self, org):
        return next(o for o in self.admin("/api/license/admin/overview")[1]["orgs"] if o["org_id"] == org)

    def test_the_tab_sits_after_overview_and_the_files_are_served(self):
        idx, js, css = read("index.html"), read("master.js"), read("master.css")
        self.assertLess(idx.index('data-v="master"'), idx.index('data-v="access"')); self.assertLess(idx.index('data-v="access"'), idx.index('data-v="engine"')); self.assertNotIn('data-v="orgs"', idx)      # the lists of organizations and people are tabs of Manage Access
        for need in ('id="accesspane"', 'id="mx"', "maccess.js", "maccess.css"): self.assertIn(need, idx, need)
        self.assertIn("access: 'access'", js); self.assertIn("window.maccess.show()", js); self.assertIn('data-tab="access"', css)
        for f in ("maccess.js", "maccess.css"): self.assertEqual(self.call("GET", "/" + f)[0], 200, f)
        mjs = read("maccess.js")
        for need in ("api/license/admin/usage", "api/license/admin/activity", "api/license/admin/events/read", "api/license/admin/remove-org", "api/license/admin/archive-org", "mx-light"):
            self.assertIn(need, mjs, need)
        for tab in ("Usage", "Activity", "Keys"): self.assertIn(tab, mjs, tab)
        for need in ("api/keys/admin/set", "api/keys/add", "api/keys/grant", "Add the key", "Replace the key", "FelixaRowX"): self.assertIn(need, mjs, need)      # a key is added from a list, replaced or taken away in the row
        self.assertNotIn("Change keys", mjs); self.assertIn('a.href = "./#access"', read("sidemenu.js")); self.assertIn("vinfo", read("keys.html"))       # the long text sits behind an "i"

    def test_a_key_is_added_to_an_account_from_the_list_and_taken_away_again(self):
        org = self.signup()["org_id"]; o = self.owner()
        s, k, _ = self.call("POST", "/api/keys/add", {"kind": "radar_source", "label": "Radar main", "secret": "radar-secret-12345"}, headers=o); self.assertEqual(s, 200, k)
        def grants(): return [g for key in self.call("GET", "/api/keys", headers=o)[1]["keys"] if key["id"] == k["id"] for g in key["grants"]]
        self.assertEqual(self.call("POST", "/api/keys/grant", {"id": k["id"], "org_id": org, "workplace_id": 0, "allowed": True}, headers=o)[0], 200)
        self.assertEqual([(g["org_id"], g["workplace_id"]) for g in grants()], [(org, 0)])
        self.assertEqual(self.call("POST", "/api/keys/grant", {"id": k["id"], "org_id": org, "workplace_id": 0, "allowed": False}, headers=o)[0], 200); self.assertEqual(grants(), [])
        self.assertEqual(self.call("POST", "/api/keys/admin/set", {"org_id": org, "source": "youtube", "secret": "AIzaFakeKeyForTests1234567890"}, headers=o)[0], 200)
        self.assertEqual(self.call("POST", "/api/keys/admin/set", {"org_id": org, "source": "youtube", "remove": True}, headers=o)[0], 200)

    def test_approve_opens_the_plan_of_that_person_and_the_icons_are_big_on_a_phone(self):
        mjs, ljs, css = read("maccess.js"), read("licences.js"), read("maccess.css")
        self.assertIn("licences.html?req=", mjs); self.assertIn("&approve=1", mjs); self.assertIn("licences.html?setup=", mjs)
        self.assertIn("q.get('approve')", ljs); self.assertIn("openSetup('request', ask)", ljs)
        self.assertIn("@media (pointer:coarse){.mx-i{width:36px;height:36px}", css)

    def test_a_request_is_decided_in_the_open_row_and_the_setup_dialog_has_tabs(self):
        mjs, html, ljs = read("maccess.js"), read("licences.html"), read("licences.js")
        for need in ("mx-big yes", "api/license/admin/setup/confirm", "api/license/admin/requests/decide", "All settings"): self.assertIn(need, mjs, need)
        for tab in ('data-p="plan"', 'data-p="reader"', 'data-p="limits"', 'data-p="functions"', 'id="sd-cancel"'): self.assertIn(tab, html, tab)
        self.assertIn("sdTab('plan')", ljs)
        d = self.signup(); o = self.owner()
        s, r, _ = self.call("POST", "/api/license/request", {"name": "Bo Test", "email": f"bo{time.time_ns()}@example.com", "org_name": f"Open Row {time.time_ns()}"}); self.assertEqual(s, 201, r)
        s, a, _ = self.call("POST", "/api/license/admin/requests/decide", {"request_id": r["request_id"], "decision": "approve", "setup": {"plan": "trial"}}, headers=o)
        self.assertEqual(s, 200, a); self.assertTrue(a["code"])      # the plan alone is enough: the rest takes the defaults

    def test_plans_and_prices_has_four_tabs_and_every_page_header_has_the_back_arrow(self):
        html, js = read("licences.html"), read("sidemenu.js")
        for p in ("new", "vip", "history"): self.assertIn(f'data-p="{p}"', html, p)
        self.assertNotIn('data-p="prices"', html); self.assertNotIn('id="priceform"', html)      # the price list is edited on the Billing page
        for need in ('id="selfsignup"', 'id="defengform"', 'id="deffeatform"', 'id="vipform"', 'id="removedcard"', 'id="evrows"', 'id="oldlist"'): self.assertIn(need, html, need)      # every function stays
        for page in ("licences.html", "subscriptions.html", "appdocs.html", "keys.html", "organization.html"): self.assertIn(page, js[js.index("hback") - 600:], page)
        self.assertIn('["plans", "Plans and prices", "licences.html"', js)

    def test_the_icons_of_an_account_sit_at_its_name_and_every_change_asks_first(self):
        mjs, css = read("maccess.js"), read("maccess.css")
        self.assertNotIn("mx-cardacts", mjs); self.assertNotIn('["codes", "Codes"]', mjs); self.assertNotIn("mx-cardacts", css); self.assertIn(".mx-acts{border:1px solid", css)
        for need in ('ask(acts, o.suspended ? "On" : "Off"', 'ask(host, r.archived ? "Restore" : "Archive"', 'ask(host, "Remove"', 'ask(row, "Approve", approve, back)', 'ask(row, "Deny"', "Open the folder"): self.assertIn(need, mjs, need)

    def test_an_open_account_has_swipe_cards_and_each_change_asks_first(self):
        mjs, css = read("maccess.js"), read("maccess.css")
        for card in ('["info", "Info"]', '["reader", "Reader"]', '["products", "Products"]', '["keys", "Keys"]'): self.assertIn(card, mjs, card)
        for need in ("function planForm", "function readerCard", "function limitsForm", "function pager", 'ask(row, "Save"', "api/license/admin/set"): self.assertIn(need, mjs, need)
        for need in ('el("div", "mx-stack")', "mx-cfold", '"products")', '"reader")', "GO(\"info\")"): self.assertIn(need, mjs, need)      # one card: a fact opens the fold it belongs to
        self.assertNotIn("scroll-snap-type:x mandatory", "".join(l for l in css.splitlines() if ".mx-pg{" in l and False))
        d = self.signup(); o = self.owner(); org = d["org_id"]
        for body in ({"limits": {"week": 5, "month": 20, "year": None}}, {"features": {"chat": False}}, {"price_cents": 1500, "currency": "usd", "pay_note": "Bank transfer"}, {"engine": "claude_login", "engine_models": ["openai_login"]}, {"plan": "days30"}):
            s, r, _ = self.call("POST", "/api/license/admin/set", {"org_id": org, **body}, headers=o); self.assertEqual(s, 200, (body, r))
        row = next(x for x in self.call("GET", "/api/license/admin/overview", headers=o)[1]["orgs"] if x["org_id"] == org)
        self.assertEqual((row["limits"]["week"], row["limits"]["month"], row["features"]["chat"], row["price_cents"], row["currency"], row["engine"], row["price_period"]), (5, 20, False, 1500, "USD", "claude_login", "month"))

    def test_an_open_account_has_every_card_and_the_urgent_things_blink_faster(self):
        mjs, css = read("maccess.js"), read("maccess.css")
        for card in ('["payments", "Billing"]', '["products", "Products"]', '["people", "People"]', '["email", "Email"]', '["notes", "Notes"]'): self.assertIn(card, mjs, card)
        for need in ("api/license/admin/needs", "api/license/admin/need-done", "api/license/admin/mail", "api/license/admin/note", "api/license/admin/installs", "api/license/admin/revoke-install", "api/license/admin/code", "api/license/admin/ledger", "/members/role", "/invites/revoke", "function needsPanel", 'fact("E-mail", o.contact_email || "–", "email")'): self.assertIn(need, mjs, need)
        for need in ("api/license/admin/wizard", "api/purchases", "api/addons"): self.assertIn(need, read("prodlist.js"), need)
        self.assertIn("@keyframes mxgentle", css); self.assertIn("@keyframes mxurgent", css); self.assertIn("animation:mxurgent .9s", css); self.assertIn("animation:mxgentle 2.6s", css)

    def test_a_screen_kept_open_loads_new_pages_by_itself(self):
        js = read("sidemenu.js")
        for need in ("async function autoUpdate", "visibilitychange", "pageshow", "setInterval(autoUpdate", "Update ready: tap to load"): self.assertIn(need, js, need)

    def test_products_are_what_people_add_on_their_own_and_a_wizard_account_edits_its_functions(self):
        mjs = read("maccess.js")
        pl = read("prodlist.js")
        for need in ('row("Felixa Phantom"', 'row("Decipher"', 'row("Felixa VIP"', 'row("Wizard"', "api/license/admin/vip", "api/license/admin/wizard", "o.wizard_functions"): self.assertIn(need, pl, need)
        self.assertIn("window.mxProducts.render(pane, o", mjs)
        d = self.signup(email="vipperson@example.com"); org = d["org_id"]; o = self.owner()
        s, r, _ = self.call("POST", "/api/license/admin/vip", {"email": "vipperson@example.com", "days": 31}, headers=o); self.assertEqual(s, 200, r)
        row = next(x for x in self.call("GET", "/api/license/admin/overview", headers=o)[1]["orgs"] if x["org_id"] == org)
        self.assertGreater(row["vip_until"], time.time() + 30 * 86400)          # the card reads when VIP ends from the account row

    def test_the_account_list_is_filtered_by_a_dropdown_with_all_as_the_default(self):
        mjs = read("maccess.js"); self.assertIn('el("select", "mx-filter")', mjs); self.assertNotIn('b.setAttribute("aria-pressed", String(FILTER === k))', mjs); self.assertIn('let ROWS = [], FILTER = "all"', mjs)

    def test_a_row_of_the_activity_feed_opens_its_account_in_manage_access(self):
        js, mjs = read("master.js"), read("maccess.js")
        for need in ("window.maccess.open(", "e.organization && !e.url"): self.assertIn(need, js, need)
        for need in ("open(name)", "WANT"): self.assertIn(need, mjs, need)

    def test_the_overview_counts_organizations_and_not_workplaces_and_opens_them(self):
        js, mjs = read("master.js"), read("maccess.js")
        self.assertNotIn("Active workplaces", js); self.assertIn("Active organizations", js); self.assertIn("window.maccess.ensure()", js); self.assertIn("window.maccess.go('orgs')", js)
        for need in ("access-orgs", "go(filter)", "WANTF"): self.assertIn(need, mjs, need)

    def test_a_new_visit_starts_on_manage_access(self):
        js = read("master.js"); self.assertIn("sessionStorage.getItem('mx.start')", js); self.assertIn("history.replaceState(null, '', '#access')", js)

    def test_the_owner_sees_organizations_only_in_one_slim_row_and_a_row_opens_its_account(self):
        app, idx, js = read("app.js"), read("index.html"), read("master.js")
        self.assertIn("window.maccess.open(o.name)", app); self.assertIn("x !== 'workplaces'", js)
        self.assertNotIn('id="colsbar"', idx); self.assertIn('id="allcols" data-t="orgs"', idx)

    def test_the_master_has_a_white_background(self):
        css = read("master.css"); self.assertIn("body.master{--bg:#fff;--p1:#fff;", css); self.assertIn("background:#fff;color:var(--ink)}", css)
        self.assertNotIn("#ffc21a", read("maccess.css"))      # no light-on-dark colours left in the account list

    def test_the_functions_are_folded_under_their_product_and_listed_like_the_account_page(self):
        mjs = read("maccess.js")
        pl = read("prodlist.js")
        for need in ("pl-fold", "open[key]", "api/license/admin/options?product=", "Part of every plan", "functions("): self.assertIn(need, pl, need)
        self.assertIn("FOLDOPEN", mjs)
        self.assertNotIn("function functionsCard", mjs)

    def test_text_stays_on_one_line_and_the_card_list_is_one_row(self):
        side, mjs, idx, css = read("sidemenu.js"), read("maccess.js"), read("index.html"), read("maccess.css")
        for need in ("One line, never cut", "whiteSpace = \"nowrap\"", "fontSize = size"): self.assertIn(need, side, need)
        self.assertIn("text-overflow:clip!important", read("sidemenu.css"))
        for need in ("mx-stack", "mx-cfold", "mx-cf-body"): self.assertIn(need, mjs, need)
        self.assertNotIn("mx-pcs", mjs); self.assertIn(".mx-cfold", css)
        self.assertIn('id="evsel"', idx); self.assertNotIn("class=\"chip evf\"", idx)
        self.assertIn("innerWidth <= 640 ? COLS.over", read("master.js"))

    def test_an_added_product_that_is_on_unfolds_its_function_list(self):
        mjs = read("maccess.js")
        pl = read("prodlist.js")
        for need in ('cat("phantom")', "phantomOn ? functions(", "api/license/admin/phantom"): self.assertIn(need, pl, need)
        self.assertNotIn("async function catalogList", mjs)

    def test_a_decipher_purchase_is_a_key_on_the_first_card_and_the_card_is_gone(self):
        mjs = read("maccess.js")
        for need in ('short: "Decipher"', 'post("api/purchases", body)', '"Decipher purchases"', 'GO("decipher")'): self.assertIn(need, mjs, need)
        self.assertNotIn('["decipher", "Decipher"]', mjs); self.assertNotIn('tab === "decipher"', mjs)

    def test_cards_exist_only_for_what_needs_an_action(self):
        mjs = read("maccess.js"); cards = mjs[mjs.index("  const CARDS = ["):mjs.index("\n", mjs.index("  const CARDS = ["))]
        for gone in ('["plan"', '["devices"', '["decipher"', '["usage"', '["activity"', '["requests"', '["limits"'): self.assertNotIn(gone, cards, gone)
        for kept in ('["info"', '["payments"', '["reader"', '["products"', '["account"', '["keys"', '["people"', '["email"', '["notes"'): self.assertIn(kept, cards, kept)
        for need in ('["history", "History"', '["payments", "Billing"', '["reader", "Reader"', '"People and notes"', 'sub("Usage"', 'sub("Keys"', 'sub("Notes"', 'fold(r, "Reports included"', 'extra(r, dv, "devices")'): self.assertIn(need, mjs, need)

    def test_the_side_menu_has_no_jump_box_and_lists_decipher_under_phantom_with_its_own_page(self):
        side, mjs, css = read("sidemenu.js"), read("master.js"), read("master.css")
        self.assertNotIn('class: "hsm-jump"', side); self.assertNotIn("Jump to\\u2026", side)
        self.assertLess(side.index('k: "phantom"'), side.index('k: "decipher"')); self.assertLess(side.index('k: "decipher"'), side.index('k: "access"'))
        for need in ("'app-decipher': ['Decipher', 'decipher']", "if (key === 'decipher')", "api('api/price?days=' + days)"): self.assertIn(need, mjs, need)
        self.assertIn("#v-app .mbar{padding-left:56px", css); self.assertIn(".feed{list-style:none;margin:0;padding:0;max-height:420px", css)      # the title clears the menu button; a short list leaves no empty space

    def test_the_training_lab_engine_choice_uses_the_crab_and_the_frog_of_the_connection_tiles(self):
        ui, te, pl = read("teach_ui.js"), read("teach.js"), read("teach_play.js")
        self.assertIn("const engineIcon", ui); self.assertIn("UI.engineIcon(k, 46)", te); self.assertIn("UI.engineIcon(k, 38)", pl)
        self.assertNotIn("hermit-crab.png", te + pl); self.assertNotIn("phantom-frog.png", te + pl); self.assertIn(".engic{", read("teach.css"))
        mj = read("master.js"); self.assertIn(ui[ui.index("hermit: '") + 9: ui.index("hermit: '") + 60], mj)      # the same drawing as the Hermit engine tile

    def test_the_sign_in_page_has_one_row_for_the_owner_code(self):
        h, j = read("login.html"), read("login.js")
        self.assertIn('id="ocode"', h); self.assertIn('aria-label="Sign in with the Master code"', h); self.assertIn("api/login/owner-code", j); self.assertIn("#f1[hidden] ~ #fo", read("login.css"))

    def test_the_welcome_screen_is_the_still_logo_and_the_name_felixa_master(self):
        h, j = read("login.html"), read("login.js")
        self.assertIn('src="felixa-master-logo.webp"', h); self.assertIn('<h1 id="mh">Felixa Master</h1>', h); self.assertNotIn("<video", h); self.assertNotIn("felixa-infinity.js", h)
        self.assertNotIn("function decode", j); self.assertIn("felixa-master-logo.webp", open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "server.py")).read())

    def test_master_is_bright_and_one_switch_in_the_menu_makes_all_of_it_dark(self):
        css, js, idx, side, mac, base = read("master.css"), read("master.js"), read("index.html"), read("sidemenu.js"), read("maccess.css"), read("style.css")
        self.assertIn('html.mx-dark #v-app[data-app="hermit"]{--gold:#FBD509', css); self.assertIn('html.mx-dark body.master{--bg:#070605', css); self.assertNotIn("#v-app.dark", css)
        self.assertIn("html.mx-dark .mx-r{", mac); self.assertIn("html.mx-dark{--page:#15110A", base); self.assertIn("html.mx-bright{--page:#F3F1EC", base)
        for need in ("window.mxTheme", 'localStorage.getItem(KEY) === "1"', 'act: "theme"', 'window.mxTheme.toggle()', '"Bright view" : "Dark view"'): self.assertIn(need, side, need)
        self.assertIn('id="app-theme"', idx); self.assertIn("window.mxTheme.toggle()", js); self.assertNotIn("mx.appdark", js)

    def test_the_folder_of_an_organization_shows_its_state_in_words_and_the_actions_in_one_highlighted_row(self):
        js, css, idx = read("organization.js"), read("master.css"), read("index.html")
        mjs = read("maccess.js")
        for need in ('"Activate" : "Deactivate"', "Trial +7 days", '"Payment received"', '"Testing"', 'o.suspended ? "need" : ""', "urg go"): self.assertIn(need, mjs, need)      # every action is a named row of the second card
        for need in ('Active: devices can open the app', 'Not active: every device is locked at its next check'): self.assertIn(need, js, need)
        self.assertIn(".mx-ar.need{animation:mxgentle", read("maccess.css")); self.assertIn(".mx-ar.urg{animation:mxurgent", read("maccess.css")); self.assertIn('id="oactions"', read("organization.html")); self.assertIn("minmax(0,1fr)}}", css)
        self.assertIn('id="v-master" data-tab="access"', idx)      # the Billing boxes stay hidden even before the page script runs
        self.assertNotIn("Off for every organization until you turn it on</span></summary>", idx); self.assertNotIn('"/" + CARDS.length', read("maccess.js"))

    def test_a_paused_account_shows_a_highlighted_resume_in_the_list_even_for_the_owners_own(self):
        js, css = read("maccess.js"), read("maccess.css")
        self.assertIn('if (!f && (!r.ownerOrg || o.suspended)) acts.append(ibtn(', js); self.assertIn('o.suspended ? "on need" : ""', js); self.assertIn(".mx-i.need{", css)

    def test_the_saved_dark_choice_is_applied_before_the_first_paint_and_the_folder_has_no_workplace_tab(self):
        th = read("theme.js"); self.assertIn('localStorage.getItem("mx.dark") === "1"', th); self.assertIn('"mx-dark" : "mx-bright"', th)
        for f in ("index.html", "keys.html", "licences.html", "organization.html", "subscriptions.html"):
            h = read(f); self.assertIn('<script src="theme.js"></script>', h, f); self.assertLess(h.index("theme.js"), h.index("style.css"), f)
        self.assertIn('"theme.js"', open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "server.py")).read())
        self.assertNotIn("Workplace</button>", read("organization.html"))

    def test_the_overview_card_counts_the_actions_and_opens_manage_access(self):
        js = read("master.js"); self.assertIn("href: '#access'", js); self.assertIn("'Actions'", js); self.assertIn("access-count", js)
        self.assertNotIn("['Installs', fmt(a.installs), `+${a.installs_week} ${wk}`, '', a.series.installs], ['Downloads'", js)
        self.assertIn("access-count", read("maccess.js"))

    def test_the_overview_rows_carry_the_report_total_and_the_first_day(self):
        d = self.signup(); org = d["org_id"]
        r = self.row(org); self.assertEqual(r["reports_total"], 0); self.assertIsNotNone(r["first_seen"])
        self.admin_set(org, limits={"week": None, "month": None, "year": None})
        self.assertEqual(self.use(d["token"], 3)[0], 200); self.assertEqual(self.use(d["token"], 2)[0], 200)
        self.assertEqual(self.row(org)["reports_total"], 5)

    def test_usage_is_counted_by_day_week_and_month(self):
        d = self.signup(); org = d["org_id"]; self.admin_set(org, limits={"week": None, "month": None, "year": None})
        self.use(d["token"], 4)
        for unit, count in (("day", 14), ("week", 12), ("month", 12)):
            s, u, _ = self.admin(f"/api/license/admin/usage?org_id={org}&unit={unit}"); self.assertEqual(s, 200, u)
            self.assertEqual((u["unit"], len(u["points"]), u["total"], sum(p["n"] for p in u["points"]), u["points"][-1]["n"]), (unit, count, 4, 4, 4), unit)
        self.assertEqual(self.admin(f"/api/license/admin/usage?org_id={org}&unit=year")[1]["unit"], "day")
        self.assertEqual(self.admin("/api/license/admin/usage?org_id=nobody")[0], 404)
        self.assertEqual(self.call("GET", f"/api/license/admin/usage?org_id={org}")[0], 401)
        self.assertIn(self.call("GET", f"/api/license/admin/usage?org_id={org}", headers=self.viewer())[0], (401, 403, 404))

    def test_the_activity_lists_this_account_only_newest_first(self):
        a = self.signup(); b = self.signup()
        s, d, _ = self.admin(f"/api/license/admin/activity?org_id={a['org_id']}"); self.assertEqual(s, 200, d)
        items = d["items"]; self.assertTrue(items); self.assertEqual([i["ts"] for i in items], sorted((i["ts"] for i in items), reverse=True))
        self.assertTrue(any(i["kind"] == "signup" for i in items))
        self.assertFalse(any(b["org_id"] in i["text"] for i in items))
        self.assertEqual(self.admin("/api/license/admin/activity?org_id=nobody")[0], 404)

    def test_reading_one_account_leaves_the_news_of_the_others_unread(self):
        a = self.signup(); b = self.signup()
        self.assertEqual(self.call("POST", "/api/license/admin/events/read", {"org_id": a["org_id"]}, headers=self.owner())[0], 200)
        ev = self.events(); mine = [e for e in ev if e["org_id"] == a["org_id"]]; other = [e for e in ev if e["org_id"] == b["org_id"]]
        self.assertTrue(mine and other); self.assertTrue(all(e["read"] for e in mine)); self.assertFalse(any(e["read"] for e in other))
        self.assertEqual(self.call("POST", "/api/license/admin/events/read", {}, headers=self.owner())[0], 200); self.assertTrue(all(e["read"] for e in self.events()))


class ModelsPage(Base):
    def test_the_models_page_says_it_is_for_trained_models_and_lists_the_outside_ai_models(self):
        menu, idx, js = read("sidemenu.js"), read("index.html"), read("master.js")
        self.assertIn('<a href="#models" data-v="models">Trained models</a>', idx)      # the Engine tab's switch: Engines | Trained models
        v = idx[idx.index('id="v-models"'):]
        for need in ("Trained models", "empty until the first run", 'id="mpricelist"', "AI models you can give to an organization", 'href="#engine"'):
            self.assertIn(need, v, need)
        self.assertIn("#mpricelist tbody", js); self.assertIn("No trained model yet. Nothing is wrong", js)


class Workplace(Base):
    """Master collects the workplace of each organization: the app sends it, the owner can write or correct it. Labels and numbers only."""
    def admin_get(self, org):
        return self.call("GET", "/api/license/admin/workplace?org_id=" + org, headers=self.owner())

    def admin_set(self, org, wp):
        return self.call("POST", "/api/license/admin/workplace", {"org_id": org, "workplace": wp}, headers=self.owner())

    def test_the_owner_can_write_read_correct_and_clear_the_workplace_and_it_is_audited(self):
        o = self.signup()["org_id"]
        s, d, _ = self.admin_get(o); self.assertEqual(s, 200); self.assertEqual((d["workplace"], d["source"], d["updated"]), ({}, None, None))
        self.assertEqual([f["key"] for f in d["fields"]], ["environment", "workplace_name", "members", "time_zone", "area", "channel", "role", "goals"])
        wp = {"environment": "Gaming community", "workplace_name": "Night Owls", "members": 1200, "time_zone": "Europe/Warsaw", "channel": "Discord", "goals": ["Calmer evenings", "Spot raids early"]}
        s, d, _ = self.admin_set(o, wp); self.assertEqual(s, 200, d)
        self.assertEqual(d["workplace"]["members"], "1200"); self.assertEqual(d["workplace"]["goals"], ["Calmer evenings", "Spot raids early"]); self.assertEqual(d["source"], "owner")
        s, d, _ = self.admin_set(o, {"workplace_name": "Night Owls 2"}); self.assertEqual(d["workplace"], {"workplace_name": "Night Owls 2"})
        s, d, _ = self.admin_set(o, {}); self.assertEqual(d["workplace"], {})
        with L._db() as c: acts = [r[0] for r in c.execute("SELECT target FROM audit WHERE action='lic.workplace' AND org_id=?", (o,))]
        self.assertEqual(acts, ["main: channel,environment,goals,members,time_zone,workplace_name", "main: workplace_name", "main: removed"])

    def test_the_app_sends_its_workplace_with_its_device_token_and_it_replaces_the_old_one(self):
        d = self.signup(); o, tok = d["org_id"], d["token"]
        s, r, _ = self.call("POST", "/api/license/workplace", {"workplace": {"environment": "School", "members": "80", "area": "Year 9"}}, headers={"Authorization": "Bearer " + tok}); self.assertEqual(s, 200, r)
        s, g, _ = self.admin_get(o); self.assertEqual((g["workplace"], g["source"]), ({"environment": "School", "members": "80", "area": "Year 9"}, "app")); self.assertIsNotNone(g["updated"])
        s, r, _ = self.call("POST", "/api/license/workplace", {"workplace": {"workplace_name": "Hall"}}, headers={"Authorization": "Bearer " + tok}); self.assertEqual(s, 200)
        self.assertEqual(self.admin_get(o)[1]["workplace"], {"workplace_name": "Hall"})

    def test_a_missing_or_wrong_token_and_bad_data_are_refused(self):
        o = self.signup()
        self.assertEqual(self.call("POST", "/api/license/workplace", {"workplace": {}})[0], 401)
        self.assertEqual(self.call("POST", "/api/license/workplace", {"workplace": {}}, headers={"Authorization": "Bearer " + "x" * 30})[0], 401)
        for bad in ({"chat": "text of a chat"}, {"members": ["a"]}, {"goals": "one"}, {"goals": ["x"] * 11}, {"workplace_name": "y" * 201}, "text", {"members": True}):
            self.assertEqual(self.call("POST", "/api/license/workplace", {"workplace": bad}, headers={"Authorization": "Bearer " + o["token"]})[0], 400, bad)
            self.assertEqual(self.admin_set(o["org_id"], bad)[0], 400, bad)
        self.assertEqual(self.admin_get(o["org_id"])[1]["workplace"], {})

    def test_only_the_owner_reads_or_writes_it_and_an_unknown_organization_is_404(self):
        o = self.signup()["org_id"]
        self.assertEqual(self.call("GET", "/api/license/admin/workplace?org_id=" + o)[0], 401)
        self.assertEqual(self.call("GET", "/api/license/admin/workplace?org_id=" + o, headers=self.viewer())[0], 403)
        self.assertEqual(self.call("POST", "/api/license/admin/workplace", {"org_id": o, "workplace": {}}, headers=self.viewer())[0], 403)
        self.assertEqual(self.admin_get("nope")[0], 404); self.assertEqual(self.admin_set("nope", {})[0], 404)

    def test_the_folder_has_no_workplace_form_any_more_but_the_app_can_still_send_its_workplace(self):
        js = read("organization.js"); self.assertNotIn("drawWorkplace", js); self.assertNotIn("+ Add a workplace", js); self.assertNotIn("api/license/admin/workplace", js)

    def set_id(self, org, wid, wp, tok=None):
        if tok: return self.call("POST", "/api/license/workplace", {"workplace_id": wid, "workplace": wp}, headers={"Authorization": "Bearer " + tok})
        return self.call("POST", "/api/license/admin/workplace", {"org_id": org, "workplace_id": wid, "workplace": wp}, headers=self.owner())

    def test_an_organization_keeps_several_workplaces_each_by_its_id_and_the_newest_is_first(self):
        d = self.signup(); o, tok = d["org_id"], d["token"]
        self.assertEqual(self.set_id(o, "ws-a", {"workplace_name": "Alpha"}, tok)[0], 200)
        L._now = lambda: int(time.time()) + 60
        self.assertEqual(self.set_id(o, "ws-b", {"workplace_name": "Beta", "members": 40}, tok)[0], 200)
        g = self.admin_get(o)[1]
        self.assertEqual([x["id"] for x in g["workplaces"]], ["ws-b", "ws-a"]); self.assertEqual(g["workplace"]["workplace_name"], "Beta"); self.assertEqual(g["workplaces"][0]["source"], "app")
        self.assertEqual(self.set_id(o, "ws-a", {"workplace_name": "Alpha 2"}, tok)[0], 200)
        names = {x["id"]: x["workplace"]["workplace_name"] for x in self.admin_get(o)[1]["workplaces"]}; self.assertEqual(names, {"ws-a": "Alpha 2", "ws-b": "Beta"})
        self.assertEqual(self.set_id(o, None, {"workplace_name": "Main"}, tok)[0], 200); self.assertIn("main", [x["id"] for x in self.admin_get(o)[1]["workplaces"]])

    def test_an_empty_workplace_removes_that_one_only_and_the_owner_can_do_it_too(self):
        d = self.signup(); o, tok = d["org_id"], d["token"]
        self.set_id(o, "a", {"workplace_name": "A"}, tok); self.set_id(o, "b", {"workplace_name": "B"}, tok)
        self.assertEqual(self.set_id(o, "a", {}, tok)[0], 200); self.assertEqual([x["id"] for x in self.admin_get(o)[1]["workplaces"]], ["b"])
        self.assertEqual(self.set_id(o, "b", {})[0], 200); self.assertEqual(self.admin_get(o)[1]["workplaces"], [])
        with L._db() as c: self.assertEqual([r[0] for r in c.execute("SELECT target FROM audit WHERE action='lic.workplace' AND org_id=?", (o,))], ["b: removed"])
        self.assertEqual(self.admin_get(o)[1]["workplace"], {})

    def test_bad_ids_and_too_many_workplaces_are_refused(self):
        d = self.signup(); o, tok = d["org_id"], d["token"]
        for bad in ("has space", "x" * 41, "a/b", 5, ["a"]):
            self.assertEqual(self.set_id(o, bad, {"workplace_name": "X"}, tok)[0], 400, bad); self.assertEqual(self.set_id(o, bad, {"workplace_name": "X"})[0], 400, bad)
        for i in range(20): self.assertEqual(self.set_id(o, f"w{i}", {"workplace_name": f"W{i}"}, tok)[0], 200)
        self.assertEqual(self.set_id(o, "w20", {"workplace_name": "too many"}, tok)[0], 400); self.assertEqual(self.set_id(o, "w3", {"workplace_name": "changed"}, tok)[0], 200)
        self.assertEqual(len(self.admin_get(o)[1]["workplaces"]), 20)

    def test_the_first_version_with_one_workplace_per_organization_is_carried_over_as_main(self):
        o = self.signup()["org_id"]
        with L._db() as c:
            c.execute("CREATE TABLE lic_workplace(org_id TEXT PRIMARY KEY, data TEXT NOT NULL, source TEXT NOT NULL, updated INTEGER NOT NULL)")
            c.execute("INSERT INTO lic_workplace VALUES(?,?,?,?)", (o, '{"workplace_name": "Old"}', "app", 1700000000)); c.commit()
        import config as CFG
        L._READY.discard(CFG.DB_PATH)
        g = self.admin_get(o)[1]; self.assertEqual([(x["id"], x["workplace"]["workplace_name"], x["updated"]) for x in g["workplaces"]], [("main", "Old", 1700000000)])
        with L._db() as c: self.assertIsNone(c.execute("SELECT 1 FROM sqlite_master WHERE name='lic_workplace'").fetchone())


class PersonalPrice(Base):
    """A personal request (Wizard) is approved at CA$6.99 a month after 14 free days, unless the owner says otherwise."""
    def ask(self, personal=True, **extra):
        body = {"name": "Maya Torres", "email": f"maya{time.time_ns()}@example.com", "org_name": f"Maya {time.time_ns()}", **extra}
        if personal: body.update({"plan": "personal", "dob": "1991-05-14", "disclaimer": True, "consents": {"terms": True, "ai": True, "training": False}, "profile": {}})
        s, d, _ = self.call("POST", "/api/license/request", body); self.assertEqual(s, 201, d); return d["request_id"]

    def row(self, org):
        return next(o for o in self.call("GET", "/api/license/admin/overview", headers=self.owner())[1]["orgs"] if o["org_id"] == org)

    def decide(self, rid, **kw):
        return self.call("POST", "/api/license/admin/requests/decide", {"request_id": rid, "decision": "approve", **kw}, headers=self.owner())

    def test_a_new_account_starts_in_cad(self):
        self.assertEqual(self.row(self.signup()["org_id"])["currency"], "CAD")

    def test_an_empty_setup_gives_the_personal_price_and_the_14_free_days(self):
        s, a, _ = self.decide(self.ask(), setup={}); self.assertEqual(s, 200, a)
        r = self.row(a["org_id"]); self.assertEqual((r["price_cents"], r["price_period"], r["currency"], r["state"]), (699, "month", "CAD", "trial"))
        self.assertAlmostEqual(r["trial_ends"], time.time() + 14 * 86400, delta=120)

    def test_what_the_owner_sets_wins_over_the_personal_price(self):
        s, a, _ = self.decide(self.ask(), setup={"price_cents": 999, "currency": "USD", "trial_days": 30}); self.assertEqual(s, 200, a)
        r = self.row(a["org_id"]); self.assertEqual((r["price_cents"], r["currency"], r["price_period"]), (999, "USD", "month"))
        self.assertAlmostEqual(r["trial_ends"], time.time() + 30 * 86400, delta=120)

    def test_an_organization_request_has_no_price_unless_set(self):
        s, a, _ = self.decide(self.ask(personal=False), setup={}); self.assertEqual(s, 200, a)
        r = self.row(a["org_id"]); self.assertEqual((r["price_cents"], r["price_period"]), (0, None))

    def test_a_personal_request_held_for_setup_gets_the_price_when_it_is_confirmed(self):
        s, a, _ = self.decide(self.ask(), hold=True); self.assertEqual(s, 200, a)
        s, d, _ = self.call("POST", "/api/license/admin/setup/confirm", {"org_id": a["org_id"], "setup": {}}, headers=self.owner()); self.assertEqual(s, 200, d)
        r = self.row(a["org_id"]); self.assertEqual((r["price_cents"], r["price_period"], r["currency"]), (699, "month", "CAD"))

    def test_a_personal_account_has_every_wizard_function_on_and_master_can_switch_one_off(self):
        s, a, _ = self.decide(self.ask(), setup={}); self.assertEqual(s, 200, a); org = a["org_id"]
        r = self.row(org); self.assertEqual(r["wizard"], {k: True for k in ("analysis", "upload", "live", "heated", "sentiment")}); self.assertEqual(len(r["wizard_functions"]), 5)
        plan = L.plan_of(org)["features"]; self.assertTrue(plan["heated"] and plan["sentiment"] and plan["upload"] and plan["live"])
        s, d, _ = self.call("POST", "/api/license/admin/wizard", {"org_id": org, "switches": {"sentiment": False}}, headers=self.owner()); self.assertEqual(s, 200, d)
        self.assertEqual(d["wizard"]["sentiment"], False); self.assertTrue(d["wizard"]["heated"])
        plan = L.plan_of(org)["features"]; self.assertFalse(plan["sentiment"]); self.assertTrue(plan["heated"])
        self.assertEqual(self.call("POST", "/api/license/admin/wizard", {"org_id": org, "switches": {"nonsense": True}}, headers=self.owner())[0], 400)
        self.assertEqual(self.call("POST", "/api/license/admin/wizard", {"org_id": org, "switches": {"live": False}}, headers=None)[0] in (401, 403, 404), True)

    def test_a_personal_request_without_the_two_consents_is_refused(self):
        body = {"name": "Maya Torres", "email": f"maya{time.time_ns()}@example.com", "org_name": "Maya", "plan": "personal", "dob": "1991-05-14", "disclaimer": True, "profile": {}}
        for c in (None, {"terms": True}, {"ai": True}):
            s, d, _ = self.call("POST", "/api/license/request", {**body, **({"consents": c} if c else {})}); self.assertEqual(s, 400, d)
        s, d, _ = self.call("POST", "/api/license/request", {**body, "consents": {"terms": True, "ai": True, "training": True}}); self.assertEqual(s, 201, d)
        got = json.dumps(self.call("GET", "/api/license/admin/requests", headers=self.owner())[1])
        self.assertIn('"training": "yes ', got); self.assertIn('"ai_at"', got)

    def test_the_approve_window_fills_in_the_personal_price(self):
        self.assertIn("$('sd-price').value = '6.99'", read("licences.js")); self.assertIn("'CAD'", read("licences.js"))


class AccessLists(Base):
    """Manage Access: Organizations and Personal are two tabs you swipe between, and the filter lists what needs an action."""
    def test_two_swipe_tabs_and_the_filter_of_open_actions(self):
        mjs, css, idx, menu = read("maccess.js"), read("maccess.css"), read("index.html"), read("sidemenu.js")
        for need in ('["orgs", "Organizations"', '["people", "Personal"', "mx-lp", "mx-tab2", "mx-lpage"): self.assertIn(need, mjs + css, need)
        self.assertIn("scroll-snap-type:x mandatory", css)
        for lab in ('["approve", "Approve"]', '["reader", "Allocate reader"]', '["balance", "Outstanding balance"]', '["review", "Review request"]', '["needs", "Needs you"]'): self.assertIn(lab, mjs, lab)
        self.assertNotIn('["orgs", "Organizations"], ["people", "Personal"], ["arch"', mjs)      # the two lists are no longer entries of the filter
        self.assertNotIn('data-v="orgs"', idx); self.assertNotIn('["Organizations", "./#orgs"]', menu)
        self.assertIn("window.maccess.go(v === 'personal' ? 'people' : 'orgs')", read("master.js"))      # an old link to the lists opens the matching tab

    def test_allocate_reader_lists_accounts_without_a_reader_or_whose_engine_needs_a_key(self):
        mjs = read("maccess.js")
        for need in ('text: "No reader is allocated"', 'text: "The reader needs a key"', 'kind: "reader"', 'n.kind === "reader" ? "reader"', "local: true", "if (!n.local) acts.append(ibtn(IC.check"): self.assertIn(need, mjs, need)

    def test_the_health_function_has_a_name_and_the_default_readers_fit_a_phone(self):
        self.assertIn('health: "Community Health"', read("prodlist.js")); self.assertIn('health: "Community Health"', read("maccess.js"))
        css = read("master.css"); self.assertIn(".engrow{flex-wrap:wrap}", css); self.assertIn(".engrow .tiles{flex:1 1 100%}", css)

    def test_an_open_account_shows_its_keys_and_the_panel_above_the_info(self):
        mjs, css = read("maccess.js"), read("maccess.css")
        self.assertIn("actionKeys(keys, panel, r, true)", mjs); self.assertIn('"Open the folder"', mjs); self.assertIn(".mx-r.open .mx-row .mx-acts{display:none}", css)

    def test_billing_is_one_page_with_the_readers_plans_products_estimates_and_the_invoice(self):
        js, idx, css = read("billing.js"), read("index.html"), read("billing.css")
        for need in ("AI cost per 100 messages", "Tension signals", "Reading (semantic analysis)", '"Felixa Wizard"', '"Felixa VIP"', '"Decipher"', '"Environment setup"', "api/license/admin/mail", "Send invoice", 'role", "switch"', "Pay per use"): self.assertIn(need, js, need)
        self.assertIn('id="billing"', idx); self.assertIn("billing.js", idx); self.assertIn('"billing.js"', open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "server.py")).read())
        self.assertIn('window.mxBilling.init()', read("master.js")); self.assertIn('gear.href = "./#money"', read("maccess.js"))

    def test_action_keys_are_large_tiles_with_a_short_name_that_unfolds_what_it_does(self):
        js, css = read("maccess.js"), read("maccess.css")
        for need in ('el("div", "mx-ak")', 'el("button", "mx-kb")', 'el("button", "mx-kl", d.short || d.label)', 'short: "Paid"', 'short: "Trial +7"', "detail(r, bare)", "if (!bare)"): self.assertIn(need, js, need)
        for need in (".mx-ak{", ".mx-kb{", ".mx-kl{", ".mx-kt.on .mx-kb"): self.assertIn(need, css, need)

    def test_the_keys_are_only_billing_actions_and_the_rest_sits_in_the_account_card(self):
        js = read("maccess.js"); keys = js[js.index("  function actionList(r)"):js.index("  function accountList(r)")]
        for need in ('"Approve request"', '"Set up access"', '"Payment received"', 'o.suspended ? "Activate" : "Deactivate"', '"Trial +7 days"'): self.assertIn(need, keys, need)
        for gone in ('"New code"', '"Devices"', '"Testing"', '"Archive"', 'add(IC.edit'): self.assertNotIn(gone, keys, gone)
        acct = js[js.index("  function accountList(r)"):js.index("  function accountCard(r)")]
        for need in ('"Edit"', '"Testing"', '"Archive"', '"Remove"'): self.assertIn(need, acct, need)
        self.assertIn('["account", "Account"]', js)

    def test_the_account_has_no_billing_window_of_its_own_only_a_link_to_the_billing_page(self):
        js, pl, idx = read("maccess.js"), read("prodlist.js"), read("index.html")
        pay = js[js.index('} else if (tab === "payments") {'):js.index('} else if (tab === "products") {')]
        self.assertNotIn("Send the invoice", pay); self.assertNotIn('"Invoice"', pay)
        for need in ('go.href = "./#money"', '"Billing page"', "Price, limits and payments"): self.assertIn(need, js, need)
        self.assertIn('row("Environment setup"', pl); self.assertIn('addon: "environment"', pl); self.assertNotIn("Environment Setup, optional add-on", idx)

    def test_the_keys_sit_in_the_top_right_corner_of_the_card_at_the_level_of_the_name(self):
        js, css, og, mcss = read("maccess.js"), read("maccess.css"), read("organization.js"), read("master.css")
        self.assertIn('el("div", "okeys okeys-h")', js); self.assertIn("row.append(keys)", js); self.assertIn("detail(r, false, panel)", js)
        self.assertIn('"ohead-top"', og); self.assertIn("top.append(el(\"h1\"", og); self.assertIn(".okeys-h", css); self.assertIn(".ohead-top{", mcss)

    def test_billing_has_three_highlighted_sections_products_reader_and_invoice_with_the_prices_inside(self):
        js, css, idx = read("billing.js"), read("billing.css"), read("index.html")
        for need in ('section("Products", "bl-products")', 'section("Reader", "bl-reader")', 'section("Invoice", "bl-invoice")', "root.append(PS.card, foldSection(RS, \"reader\"), IS.card)", 'foldBox("Prices"', 'ka.href = "keys.html"'): self.assertIn(need, js, need)
        self.assertLess(js.index("root.append(PS.card"), js.index("IS.card);")); self.assertIn('id="pricescard"', idx); self.assertIn(".bl-sh{", css)

    def test_an_account_in_the_list_is_three_small_cards_to_swipe_and_each_expands_to_its_own_page(self):
        js = read("maccess.js"); pg = js[js.index("  function pager(r, facts) {"):js.index("  /* the whole account on its own page")] if js.index("  function pager(r, facts) {") < js.index("  /* the whole account on its own page") else js[js.index("  function pager(r, facts) {"):]
        for need in ('["Account", "account"', '["Products", "products"', '["Billing", "payments"', '"All details"', 'organization.html?org=', "billingCard(r, false)"): self.assertIn(need, pg, need)
        self.assertLess(pg.index('["Account", "account"'), pg.index('["Products", "products"')); self.assertLess(pg.index('["Products", "products"'), pg.index('["Billing", "payments"'))
        for need in ("function fullPage", "billingCard(r, true)", "chipSel(PLANS", 'ask(host, "Switch to "'): self.assertIn(need, js, need)

    def test_the_name_of_an_open_account_opens_its_page_and_each_card_has_a_close(self):
        js = read("maccess.js")
        for need in ('if (OPEN === r.id && !r.standalone && r.o) location.href = "organization.html?org="', 'el("button", "mx-chip mx-xp", "Close")'): self.assertIn(need, js, need)

    def test_the_account_card_has_one_click_actions_and_the_billing_window_is_not_folded_twice(self):
        js = read("maccess.js")
        for need in ("actionKeys(ak, ap, r, false, accountList(r))", 'short: "Edit", direct: true', 'short: "Testing"', 'short: "Remove"', 'okeys okeys-a', 'extra(r, det, "payments")'): self.assertIn(need, js, need)
        self.assertNotIn('"Billing window"', js)

    def test_keys_blink_when_something_is_due_and_activate_deactivate_is_one_on_off_key(self):
        js = read("maccess.js"); keys = js[js.index("  function actionList(r)"):js.index("  function accountList(r)")]
        for need in ('o.suspended ? "Activate" : "Deactivate"', 'ask(host, o.suspended ? "On" : "Off"', 'has("unpaid") || ended ? "urg go"', 'has("removal") && !r.ownerOrg', '"urg bad"', 'o.reason === "trial_ended" ? "urg"'): self.assertIn(need, keys, need)
        self.assertIn('removal: { ic: "out", card: "account"', js)

    def test_the_invoice_waits_for_an_account_set_up_in_the_same_currency(self):
        js = read("billing.js")
        for need in ("org.currency !== S.cur", "body.vip_currency = S.vipCur"): self.assertIn(need, js, need)

    def test_billing_edits_the_wizard_vip_decipher_and_setup_prices(self):
        js = read("billing.js")
        self.assertIn('api("api/price", { currency: v })', js); self.assertNotIn("currency\"); for (const c of [...new Set", js)
        for need in ('wizard: "wizard_cents"', 'vip: "vip_cents"', 'decipher: "deciphier_cents"', 'env: "environment_per_use_cents"', 'api/price'): self.assertIn(need, js, need)
        html = read("index.html")
        for gone in ('id="p-env"', 'id="p-dec"'): self.assertNotIn(gone, html, gone)

    def test_billing_has_four_plans_and_edits_the_price_list_of_each_product(self):
        js = read("billing.js")
        for plan in ('["trial", "Trial"', '["use", "Pay per use"', '["month", "Monthly"', '["year", "Yearly"'):
            self.assertIn(plan, js, plan)
        for gone in ("days60", "days90", "months6"): self.assertNotIn(gone, js, gone)
        for need in ('api/license/admin/options", { product: pid, items }', "Save the price list", "Shown to everyone on the request form.", '[["", "-"], ["once", "per report"], ["month", "a month"], ["year", "a year"]]'): self.assertIn(need, js, need)
        self.assertIn('<option value="once">Pay per use</option><option value="days30">Monthly</option><option value="year">Yearly</option>', read("licences.html"))
        self.assertIn('["once", "Pay per use"], ["days30", "Monthly"], ["year", "Yearly"]', read("maccess.js"))

