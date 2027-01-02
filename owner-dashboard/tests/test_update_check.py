"""The Master tells every screen which build it serves, and the side menu has a row that compares it with the one the screen was opened with."""
import json, os, sys, time, unittest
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


class Labels(unittest.TestCase):
    def test_the_money_tab_reads_billing_and_the_phantom_row_reads_phantom(self):
        idx, menu, js = read("index.html"), read("sidemenu.js"), read("master.js")
        self.assertIn('<a href="#money" data-v="money">Billing</a>', idx); self.assertNotIn(">Money<", idx)
        self.assertIn('["money", "Billing"]', menu); self.assertNotIn('"Money"', menu)
        self.assertIn('label: "Phantom"', menu); self.assertNotIn('label: "Felixa Phantom"', menu)
        self.assertNotIn("'Felixa Phantom'", js); self.assertIn("billing: 'money'", js)


class RowRemoval(unittest.TestCase):
    def test_organizations_and_people_get_a_small_x_and_a_swipe_that_asks_once_in_the_row(self):
        menu, hub, css = read("sidemenu.js"), read("licences.js"), read("sidemenu.css")
        self.assertIn("window.FelixaRowX = rowX", menu); self.assertIn('"pointermove"', menu); self.assertIn("dx < -56", menu)
        self.assertIn('api/license/admin/remove-org', menu); self.assertIn("rowX(r, o.name", menu)
        self.assertIn("rowx(a, o.org_name", hub); self.assertIn("if (!p.addon && !(ORGS.find(x => x.org_id === p.org_id) || {}).owner_org) rowx(row, p.name", hub)      # a VIP add-on belongs to an organization that stays
        for c in (".rdx", ".rd-strip", ".rd-yes"): self.assertIn(c, css)
        self.assertNotIn("#4aa3ff", css)      # no blue dot


class PersonalTab(Base):
    def overview(self):
        s, d, _ = self.call("GET", "/api/overview", headers=self.owner()); self.assertEqual(s, 200); return {o["id"]: o for o in d["organizations"]}

    def test_a_person_is_marked_personal_and_an_organization_is_not(self):
        org = self.signup()["org_id"]
        s, d, _ = self.call("POST", "/api/license/request", {"name": "Maya Torres", "email": f"maya{time.time_ns()}@example.com", "org_name": f"Maya {time.time_ns()}", "plan": "personal", "dob": "1991-05-14", "disclaimer": True, "consents": {"terms": True, "ai": True, "training": False}, "profile": {}}); self.assertEqual(s, 201, d)
        s, a, _ = self.call("POST", "/api/license/admin/requests/decide", {"request_id": d["request_id"], "decision": "approve", "setup": {}}, headers=self.owner()); self.assertEqual(s, 200, a)
        ov = self.overview(); self.assertIs(ov[a["org_id"]]["personal"], True); self.assertIs(ov[org]["personal"], False)
        self.assertIn(a["org_id"], __import__("licensing").personal_ids()); self.assertNotIn(org, __import__("licensing").personal_ids())

    def test_a_user_added_by_hand_is_personal_and_can_be_removed_by_name(self):
        s, a, _ = self.call("POST", "/api/license/admin/vip", {"email": f"lena{time.time_ns()}@example.com", "name": "Lena Roth", "days": 31}, headers=self.owner()); self.assertEqual(s, 200, a)
        self.assertIn(a["org_id"], __import__("licensing").personal_ids()); self.assertIs(self.overview()[a["org_id"]]["personal"], True)
        s, d, _ = self.call("POST", "/api/license/admin/remove-org", {"org_id": a["org_id"], "confirm_name": "Lena Roth"}, headers=self.owner()); self.assertEqual(s, 200, d)
        s, d, _ = self.call("POST", "/api/license/admin/remove-org", {"org_id": a["org_id"], "confirm_name": "Lena Roth"}, headers=self.owner()); self.assertEqual(s, 409)      # once only

    def test_the_menu_adds_users_the_page_speaks_of_users_and_the_top_list_keeps_organizations(self):
        menu, org, top, js = read("sidemenu.js"), read("organization.js"), read("orgmenu.js"), read("master.js")
        self.assertIn('"data-act": "newuser"', menu); self.assertIn('api/license/admin/vip', menu); self.assertIn("function userDialog", menu)
        self.assertIn("PERSON", org)
        self.assertIn('o.plan !== "VIP"', top); self.assertIn("'All users'", js)

    def test_every_account_says_which_apps_it_uses(self):
        L = __import__("licensing")
        org = self.signup()["org_id"]
        s, a, _ = self.call("POST", "/api/license/admin/vip", {"email": f"v{time.time_ns()}@example.com", "name": "Vera Vip", "days": 31}, headers=self.owner()); self.assertEqual(s, 200, a)
        s, d, _ = self.call("POST", "/api/license/request", {"name": "Maya Torres", "email": f"maya{time.time_ns()}@example.com", "org_name": f"Maya {time.time_ns()}", "plan": "personal", "dob": "1991-05-14", "disclaimer": True, "consents": {"terms": True, "ai": True, "training": False}, "profile": {}}); rid = d["request_id"]
        s, w, _ = self.call("POST", "/api/license/admin/requests/decide", {"request_id": rid, "decision": "approve", "setup": {}}, headers=self.owner()); self.assertEqual(s, 200, w)
        ov = self.overview()
        self.assertEqual(ov[org]["apps"], ["Hermit"]); self.assertEqual(ov[a["org_id"]]["apps"], ["Felixa VIP"]); self.assertEqual(ov[w["org_id"]]["apps"], ["Wizard"])
        import store; store.record_purchase(w["org_id"], "deciphier", 1, 1999, ""); self.assertEqual(self.overview()[w["org_id"]]["apps"], ["Wizard", "Decipher"])
        self.assertIn("'apps'", read("master.js")); self.assertIn("<th>Apps</th>", read("index.html"))

    def test_decipher_is_a_product_of_its_own_bought_once_whatever_other_apps_the_account_has(self):
        L = __import__("licensing")
        s, d, _ = self.call("POST", "/api/license/request", {"name": "Maya Torres", "email": f"maya{time.time_ns()}@example.com", "org_name": f"Maya {time.time_ns()}", "plan": "personal", "dob": "1991-05-14", "disclaimer": True, "consents": {"terms": True, "ai": True, "training": False}, "profile": {}}); self.assertEqual(s, 201, d)
        s, a, _ = self.call("POST", "/api/license/admin/requests/decide", {"request_id": d["request_id"], "decision": "approve", "setup": {}}, headers=self.owner()); self.assertEqual(s, 200, a); org = a["org_id"]
        s, ov, _ = self.call("GET", "/api/license/admin/overview", headers=self.owner()); row = next(o for o in ov["orgs"] if o["org_id"] == org)
        self.assertEqual(row["decipher_qty"], 0); self.assertNotIn("decipher", [f["key"] for f in row["wizard_functions"]])      # not a function of Wizard
        self.assertEqual(self.overview()[org]["apps"], ["Wizard"])
        s, r, _ = self.call("POST", "/api/purchases", {"org_id": org, "qty": 1}, headers=self.owner()); self.assertEqual(s, 200, r)
        s, ov, _ = self.call("GET", "/api/license/admin/overview", headers=self.owner()); row = next(o for o in ov["orgs"] if o["org_id"] == org)
        self.assertEqual(row["decipher_qty"], 1); self.assertEqual(self.overview()[org]["apps"], ["Wizard", "Decipher"])
        self.assertIn("mxProducts.render", read("maccess.js")); self.assertIn("api/purchases", read("prodlist.js"))

    def test_phantom_is_never_switched_on_for_a_personal_account(self):
        s, d, _ = self.call("POST", "/api/license/request", {"name": "Maya Torres", "email": f"maya{time.time_ns()}@example.com", "org_name": f"Maya {time.time_ns()}", "plan": "personal", "dob": "1991-05-14", "disclaimer": True, "consents": {"terms": True, "ai": True, "training": False}, "profile": {}}); self.assertEqual(s, 201, d)
        s, a, _ = self.call("POST", "/api/license/admin/requests/decide", {"request_id": d["request_id"], "decision": "approve", "setup": {}}, headers=self.owner()); self.assertEqual(s, 200, a)
        s, r, _ = self.call("POST", "/api/addons", {"org_id": a["org_id"], "addon": "phantom", "enabled": True}, headers=self.owner()); self.assertEqual(s, 409, r); self.assertIn("not offered for personal", r["error"])
        org = self.signup()["org_id"]; s, r, _ = self.call("POST", "/api/addons", {"org_id": org, "addon": "phantom", "enabled": True}, headers=self.owner()); self.assertEqual(s, 200, r)      # an organization may have it

    def test_the_folder_of_a_user_leaves_out_keys_engines_and_workplaces(self):
        org = read("organization.js")
        self.assertIn('if (PERSON) { box.textContent = ""; box.append(el("p", "muted", "A user has no engine models."));', org); self.assertIn('PERSON ? [o.plan === "VIP" ? "Felixa VIP" : "Wizard", o.contact_email]', org)

    def test_the_tab_sits_between_organizations_and_engine_and_the_menu_has_its_own_group(self):
        idx, menu, css = read("index.html"), read("sidemenu.js"), read("master.css")
        self.assertIn('data-v="access" title="Manage Access">Access</a><a href="#engine"', idx); self.assertNotIn('data-v="personal"', idx)      # organizations and people are the two tabs of Manage Access
        self.assertIn('mkOrgs("people", "Personal", ICON.person)', menu); self.assertNotIn('["personal", "Personal"]', menu)
        self.assertIn('data-tab="personal"] #orgs tr[data-kind="org"]', css)


class Restore(Base):
    def test_a_removed_organization_comes_back_and_the_owner_code_opens_it_again(self):
        os.environ["HERMIT_OWNER_CODE"] = "1111"; self.addCleanup(os.environ.pop, "HERMIT_OWNER_CODE", None)
        s, d, _ = self.call("POST", "/api/license/activate", {"code": "1111"}); self.assertEqual(s, 200, d); org, tok = d["org_id"], d["token"]
        self.assertEqual(self.status(tok)["state"], "trial" if self.status(tok)["state"] == "trial" else "active")
        s, r, _ = self.call("POST", "/api/license/admin/remove-org", {"org_id": org, "confirm_name": d["org_name"]}, headers=self.owner()); self.assertEqual(s, 409, r)      # the owner's own organisation is never removed now
        with __import__("licensing")._db(immediate=True) as c: c.execute("UPDATE licenses SET removed=? WHERE org_id=?", (int(time.time()), org))      # one removed before that rule
        st = self.status(tok); self.assertEqual((st["state"], st["reason"]), ("locked", "removed"))
        s, r, _ = self.call("POST", "/api/license/admin/restore-org", {"org_id": org}, headers=self.viewer()); self.assertIn(s, (403, 404))      # only the owner
        s, r, _ = self.call("POST", "/api/license/admin/restore-org", {"org_id": org}, headers=self.owner()); self.assertEqual(s, 200, r)
        self.assertNotEqual(r["state"], "setup"); self.assertNotEqual(self.status(tok).get("reason"), "removed")
        s, r, _ = self.call("POST", "/api/license/admin/restore-org", {"org_id": org}, headers=self.owner()); self.assertEqual(s, 409)      # not removed any more
        s, d2, _ = self.call("POST", "/api/license/activate", {"code": "1111"}); self.assertEqual(s, 200); self.assertEqual(self.status(d2["token"])["state"] in ("trial", "active"), True)
        s, ov, _ = self.call("GET", "/api/license/admin/overview", headers=self.owner()); row = next(o for o in ov["orgs"] if o["org_id"] == org); self.assertFalse(row["removed"])

    def test_a_removed_organization_comes_back_at_start_from_the_variable_and_nothing_else_changes(self):
        import server, config
        d = self.signup(); org = d["org_id"]; other = self.signup()["org_id"]; name = self.overview_name(org)
        self.call("POST", "/api/license/admin/remove-org", {"org_id": org, "confirm_name": name}, headers=self.owner()); self.call("POST", "/api/license/admin/remove-org", {"org_id": other, "confirm_name": self.overview_name(other)}, headers=self.owner())
        os.environ["HERMIT_RESTORE_ORG"] = name; self.addCleanup(os.environ.pop, "HERMIT_RESTORE_ORG", None)
        self.assertTrue(server.bootstrap_restore()); self.assertNotEqual(self.status(d["token"]).get("reason"), "removed")
        s, ov, _ = self.call("GET", "/api/license/admin/overview", headers=self.owner()); rows = {o["org_id"]: o for o in ov["orgs"]}
        self.assertFalse(rows[org]["removed"]); self.assertTrue(rows[other]["removed"])      # only the named one
        self.assertFalse(server.bootstrap_restore())      # a second start has nothing to do

    def overview_name(self, org):
        s, ov, _ = self.call("GET", "/api/license/admin/overview", headers=self.owner()); return next(o["org_name"] for o in ov["orgs"] if o["org_id"] == org)

    def test_the_owner_code_at_the_wizard_door_opens_master_wizard_a_personal_account_of_its_own(self):
        os.environ["HERMIT_OWNER_CODE"] = "1111"; self.addCleanup(os.environ.pop, "HERMIT_OWNER_CODE", None)
        s, h, _ = self.call("POST", "/api/license/activate", {"code": "1111"}); self.assertEqual(s, 200, h)
        s, w, _ = self.call("POST", "/api/license/activate", {"code": "1111", "door": "wizard"}); self.assertEqual(s, 200, w)
        self.assertEqual(w["org_name"], "Master Wizard"); self.assertNotEqual(w["org_id"], h["org_id"]); self.assertEqual(h["org_name"], "Master")
        L = __import__("licensing"); pl = L.plan_of(w["org_id"]); self.assertEqual(pl.get("brand"), "wizard"); self.assertIn(pl["state"], ("trial", "active"))      # what the full web app is held to
        self.assertTrue(set(k for k, v in pl["features"].items() if v) <= set(L.WIZARD_FEATURES) | {"record"})
        self.assertIn(w["org_id"], __import__("licensing").personal_ids()); self.assertNotIn(h["org_id"], __import__("licensing").personal_ids())
        s, w2, _ = self.call("POST", "/api/license/activate", {"code": "1111", "door": "wizard"}); self.assertEqual(w2["org_id"], w["org_id"])      # the same place every time
        self.assertNotEqual(L.plan_of(h["org_id"]).get("brand"), "wizard")
        self.assertIn("door: 'wizard'", read("gate-login.js"))

    def test_the_restore_buttons_exist(self):
        self.assertIn("restore-org", read("licences.js")); self.assertIn("'Restore'", read("licences.js")); self.assertIn("restore-org", read("organization.js"))


class ArchiveEdit(Base):
    def post(self, path, body): return self.call("POST", "/api/license/admin/" + path, body, headers=self.owner())

    def overview(self):
        s, d, _ = self.call("GET", "/api/overview", headers=self.owner()); self.assertEqual(s, 200); return {o["id"]: o for o in d["organizations"]}

    def test_archive_pauses_and_hides_and_taking_out_puts_everything_back(self):
        d = self.signup(); org, tok = d["org_id"], d["token"]
        self.assertEqual(self.status(tok)["state"], "trial")
        s, r, _ = self.post("archive-org", {"org_id": org, "archive": True}); self.assertEqual(s, 200, r)
        st = self.status(tok); self.assertEqual((st["state"], st["reason"]), ("locked", "suspended")); self.assertTrue(self.overview()[org]["archived"])
        s, r, _ = self.post("archive-org", {"org_id": org, "archive": False}); self.assertEqual(s, 200, r)
        self.assertEqual(self.status(tok)["state"], "trial"); self.assertFalse(self.overview()[org]["archived"])

    def test_an_organization_paused_before_stays_paused_after_the_archive(self):
        d = self.signup(); org, tok = d["org_id"], d["token"]
        self.admin_set(org, suspended=True)
        self.post("archive-org", {"org_id": org, "archive": True}); self.post("archive-org", {"org_id": org, "archive": False})
        self.assertEqual(self.status(tok)["reason"], "suspended")

    def test_resuming_by_hand_ends_the_archive(self):
        d = self.signup(); org = d["org_id"]
        self.post("archive-org", {"org_id": org, "archive": True}); self.admin_set(org, suspended=False)
        self.assertFalse(self.overview()[org]["archived"])

    def test_a_removed_organization_cannot_be_archived_and_the_overview_flags_it(self):
        d = self.signup(); org = d["org_id"]; name = self.overview()[org]["name"]
        self.post("remove-org", {"org_id": org, "confirm_name": name})
        self.assertEqual(self.post("archive-org", {"org_id": org, "archive": True})[0], 409); self.assertTrue(self.overview()[org]["removed"])

    def test_edit_changes_name_region_and_e_mail_and_checks_them(self):
        d = self.signup(); org = d["org_id"]
        s, r, _ = self.post("edit-org", {"org_id": org, "name": "  New   Name ", "region": "US", "contact_email": "Ada@Example.com"}); self.assertEqual(s, 200, r); self.assertEqual(sorted(r["changed"]), ["e-mail", "name", "region"])
        row = self.overview()[org]; self.assertEqual((row["name"], row["region"], row["contact_email"]), ("New Name", "US", "ada@example.com"))
        self.assertEqual(self.post("edit-org", {"org_id": org, "name": ""})[0], 400); self.assertEqual(self.post("edit-org", {"org_id": org, "region": "MARS"})[0], 400)
        self.assertEqual(self.post("edit-org", {"org_id": org, "contact_email": "nope"})[0], 400)
        self.assertEqual(self.post("edit-org", {"org_id": org, "name": "New Name"})[1]["changed"], []); self.assertEqual(self.post("edit-org", {"org_id": "nobody", "name": "x"})[0], 404)
        s, _, _ = self.call("POST", "/api/license/admin/edit-org", {"org_id": org, "name": "x"}, headers=self.viewer()); self.assertIn(s, (403, 404))

    def test_the_table_has_the_three_icons_and_the_archive_chip(self):
        js, css = read("app.js"), read("master.css")
        for t in ("api/license/admin/archive-org", "api/license/admin/edit-org", "api/license/admin/remove-org", "function rowActions", "function archChip", "All users" if False else "function editDialog"): self.assertIn(t, js)
        self.assertIn(".rbtn", css); self.assertNotIn("#6fb3ff", css)      # no blue pill


class EngineLists(unittest.TestCase):
    def test_the_engine_lists_are_folded_and_leave_out_removed_and_archived_organizations(self):
        idx, js = read("index.html"), read("master.js")
        self.assertIn('<details class="card fold" id="prodcard">', idx); self.assertIn('<details class="card fold" id="allengines">', idx)
        self.assertNotIn('<details class="card fold" id="prodcard" open', idx)
        self.assertIn('<details class="card fold" id="pricecard">', idx)      # the price table is folded; the calculator sits in Default engines
        self.assertLess(idx.index('id="readers"'), idx.index('id="c-model"')); self.assertLess(idx.index('id="c-model"'), idx.index('id="prodcard"'))
        self.assertIn("const crab = pic(", js); self.assertIn("const frog = pic(", js); self.assertNotIn("src: 'hermit-emblem.png'", js); self.assertNotIn("src: 'phantom-frog.png'", js)      # a crab for Hermit, a frog for Phantom, drawn to fit the ring
        self.assertIn("closePanel();      // the details of one account stay with the tab", js)
        self.assertIn("owner && window.maccess ? window.maccess.open(o.name) : owner ? (location.href = 'organization.html?org='", read("app.js"))      # the owner's row opens that account in Manage Access (its folder as a fallback), never the workplace panel
        self.assertIn("class: 'prodrow'", js); self.assertIn("class: 'pchip'", js); self.assertIn('<details class="info"><summary aria-label="About these switches"', idx)      # one slim row per account, the long text behind an i
        self.assertNotIn('<p class="note">One switch per organization and product.', idx)
        self.assertIn("sets.personal.has(o.org_id) ? h('span', {}) : btn(o, 'phantom', 'Phantom')", js)      # no Phantom switch for a person
        self.assertIn('#v-master[data-tab="over"] #orgs tr[data-kind="personal"]{display:none}', read("master.css")); self.assertIn("const orgsOnly = shown.filter(o => !o.personal)", read("app.js"))      # Overview lists organizations only
        self.assertIn("goneIds", js); self.assertIn("filter(o => !gone.has(o.org_id))", js); self.assertIn("b.organizations.filter(o => !gone.has(o.id))", js)


class PhoneSteadiness(unittest.TestCase):
    def test_fields_never_trigger_the_browser_zoom_and_the_page_never_slides_sideways(self):
        side, mast, top = read("sidemenu.css"), read("master.css"), read("orgmenu.js")
        self.assertIn("@media (pointer:coarse){input:not([type=checkbox])", side); self.assertIn("font-size:16px!important", side)
        self.assertIn("html,body{max-width:100%;overflow-x:clip}", side)
        self.assertIn("body.master header{z-index:50}", mast)      # the Organizations list opens above the tabs (z-index 30)
        self.assertIn(".orgs-pop{position:fixed;left:8px;right:8px;width:auto", mast); self.assertIn("pop.style.top = Math.round(btn.getBoundingClientRect().bottom + 8)", top)


class OwnOrgs(Base):
    def post(self, path, body): return self.call("POST", "/api/license/admin/" + path, body, headers=self.owner())

    def test_master_master_phantom_and_master_wizard_cannot_be_removed_and_others_can(self):
        os.environ["HERMIT_OWNER_CODE"] = "1111"; self.addCleanup(os.environ.pop, "HERMIT_OWNER_CODE", None)
        ids = {}
        for door, prod in (("", "hermit"), ("", "phantom"), ("wizard", "hermit")):
            s, d, _ = self.call("POST", "/api/license/activate", {"code": "1111", "product": prod, **({"door": door} if door else {})}); self.assertEqual(s, 200, d); ids[d["org_name"]] = d["org_id"]
        self.assertEqual(sorted(ids), ["Master", "Master Phantom", "Master Wizard"])
        for name, org in ids.items():
            s, r, _ = self.post("remove-org", {"org_id": org, "confirm_name": name}); self.assertEqual(s, 409, (name, r)); self.assertIn("own organisation", r["error"])
        s, ov, _ = self.call("GET", "/api/license/admin/overview", headers=self.owner()); rows = {o["org_id"]: o for o in ov["orgs"]}
        for org in ids.values(): self.assertTrue(rows[org]["owner_org"]); self.assertFalse(rows[org]["removed"])
        other = self.signup(); s, ov, _ = self.call("GET", "/api/license/admin/overview", headers=self.owner()); self.assertFalse(next(o for o in ov["orgs"] if o["org_id"] == other["org_id"])["owner_org"])
        name = next(o["org_name"] for o in ov["orgs"] if o["org_id"] == other["org_id"]); s, r, _ = self.post("remove-org", {"org_id": other["org_id"], "confirm_name": name}); self.assertEqual(s, 200, r)

    def test_the_screens_leave_out_the_remove_controls_of_the_owner_organisations(self):
        self.assertIn("...(o.owner_org ? [] : [b('del'", read("app.js")); self.assertIn("rm: !o.owner_org", read("sidemenu.js"))
        self.assertIn("if (!o.owner_org) rowx(a,", read("licences.js")); self.assertIn("if (!r.ownerOrg) acts.append(ibtn(IC.trash", read("maccess.js"))


class FaceIdMessages(unittest.TestCase):
    def test_face_id_says_why_it_did_not_work_and_stops_asking_on_a_device_that_has_a_key(self):
        menu = read("sidemenu.js")
        for t in ('e.name === "InvalidStateError"', "This device is already added. Next time press Sign in with Face ID.", 'e.name === "NotAllowedError"', 'e.name === "SecurityError"', "api/passkey/list"): self.assertIn(t, menu)
        self.assertNotIn('catch (e) { throw new Error("Face ID was cancelled or is not set up on this device."); }', menu)


class KeysPage(unittest.TestCase):
    def test_the_remembered_keys_live_in_keys_and_access_not_on_overview(self):
        idx, keys, page, app = read("index.html"), read("keys.js"), read("keys.html"), read("app.js")
        self.assertNotIn('id="keys"', idx); self.assertNotIn('id="keylist"', idx); self.assertNotIn("async function keys()", app); self.assertNotIn("keys();", app)
        self.assertIn('id="mkeys"', page); self.assertIn('id="kadd"', page); self.assertIn("Remembered keys", page)
        for t in ("api/keys/add", "api/keys/grant", "api/keys/reveal", "api/keys/revoke", "drawMasterKeys"): self.assertIn(t, keys)
        for t in ("o.removed || o.archived || o.personal", "DATA.orgs.filter(x => !HIDE.has(x.org_id))", "DATA.requests.filter(q => !HIDE.has(q.org_id))", "iconBtn(PENCIL", "rowx(row, label + ' key of '"): self.assertIn(t, keys)      # removed accounts leave the lists; a key row has a pencil and an x


class EngineRow(unittest.TestCase):
    def test_the_four_switches_are_one_row_of_tiles_with_the_overview_icons_and_the_speed_button_ends_the_row(self):
        idx, js, css = read("index.html"), read("master.js"), read("master.css")
        for i in ("swHermit", "swPhantom", "swClaude", "swCodex"): self.assertIn('id="%s"' % i, idx)
        self.assertEqual(idx.count('class="tog tile"'), 4); self.assertIn('data-ic="hermit"', idx); self.assertIn('data-ic="openai_login"', idx)
        self.assertLess(idx.index('id="swCodex"'), idx.index('id="swSpeed"')); self.assertIn('class="speedbtn"', idx)
        self.assertIn("readerIcons", js); self.assertIn(".speedbtn", css); self.assertIn(":has(input:checked)", css)
        for t in ("Needs HERMIT_PHANTOM=1 on the engine computer", "signed in with your ChatGPT account"): self.assertIn(t, idx)      # the explanations moved behind the i, none was dropped


if __name__ == "__main__":
    unittest.main()
