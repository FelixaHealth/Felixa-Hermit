"""What asks for the owner is listed, marked done by hand and mailed again until it is done; the owner keeps a note and writes mails to one account."""
import os, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_license import Base
import licensing as L


class OwnerNeeds(Base):
    def owner(self):                                  # one sign-in for a whole test
        if getattr(self, "_oh", None) is None: self._oh = super().owner()
        return self._oh

    def tearDown(self):
        self._oh = None; super().tearDown()

    def get(self, path):
        return self.call("GET", path, headers=self.owner())

    def post(self, path, body):
        return self.call("POST", path, body, headers=self.owner())

    def request(self):
        s, d, _ = self.call("POST", "/api/license/request", {"name": "Bo Test", "email": f"bo{time.time_ns()}@example.com", "org_name": f"Needs {time.time_ns()}"}); self.assertEqual(s, 201, d)
        return d["request_id"]

    def mails(self, subject_part):
        return [m for m in self.outbox() if subject_part in m["subject"]]

    def test_a_request_is_listed_until_it_is_marked_done_and_the_owner_is_mailed_again_until_then(self):
        rid = self.request()
        needs = self.get("/api/license/admin/needs")[1]["needs"]; mine = [n for n in needs if n["kind"] == "request" and n["token"] == rid]; self.assertEqual(len(mine), 1)
        before = len(self.mails("Needs you"))
        self.assertGreaterEqual(L.send_owner_reminders(), 1); self.assertEqual(len(self.mails("Needs you")), before + 1)
        self.assertEqual(L.send_owner_reminders(), 0)                                               # not again at once
        later = int(time.time()) + 13 * 3600
        self.assertGreaterEqual(L.send_owner_reminders(later), 1); self.assertEqual(len(self.mails("Needs you")), before + 2)      # again after the interval
        n = mine[0]
        self.assertEqual(self.post("/api/license/admin/need-done", {"org_id": n["org_id"], "kind": n["kind"], "token": n["token"]})[0], 200)
        self.assertFalse([x for x in self.get("/api/license/admin/needs")[1]["needs"] if x["token"] == rid])
        self.assertEqual(len([x for x in self.get("/api/license/admin/needs")[1]["needs"] if x["token"] == rid]), 0)      # done: it is not listed and not mailed again

    def test_the_owners_own_accounts_are_marked_and_a_request_can_be_opened_as_a_full_account(self):
        tag = str(time.time_ns()); names = (f"Master Hermit {tag}", f"Mater Wizard {tag}", f"Masterclass Clinic {tag}")
        for name in names:
            s, d, _ = self.call("POST", "/api/license/signup", {"org_name": name, "contact_name": "Ada", "contact_email": f"a{time.time_ns()}@example.com", "region": "EU"}); self.assertIn(s, (200, 201), d)
        orgs = {o["org_name"]: o for o in self.get("/api/license/admin/overview")[1]["orgs"]}
        self.assertTrue(orgs[names[0]]["mine"]); self.assertTrue(orgs[names[1]]["mine"]); self.assertFalse(orgs[names[2]]["mine"])
        rid = self.request()
        s, d, _ = self.post("/api/license/admin/requests/decide", {"request_id": rid, "decision": "approve"}); self.assertEqual(s, 200, d); self.assertFalse(d["released"])
        row = [o for o in self.get("/api/license/admin/overview")[1]["orgs"] if o["org_id"] == d["org_id"]][0]; self.assertEqual(row["state"], "setup")      # it is an account now, with every card, waiting for set-up
        js, css = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "maccess.js")).read(), open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "maccess.css")).read()
        self.assertIn('(r.o && r.o.mine ? " mine" : "")', js); self.assertIn("Open every option of this account", js); self.assertIn(".mx-r.mine{", css)

    def test_a_request_can_be_removed_for_good_unless_it_is_approved_or_has_an_account_waiting(self):
        rid = self.request()
        self.assertEqual(self.post("/api/license/admin/requests/remove", {"request_id": rid})[0], 200)
        self.assertFalse([r for r in self.get("/api/license/admin/requests")[1]["requests"] if r["id"] == rid])
        self.assertEqual(self.post("/api/license/admin/requests/remove", {"request_id": rid})[0], 404)
        held = self.request(); s, d, _ = self.post("/api/license/admin/requests/decide", {"request_id": held, "decision": "approve"}); self.assertEqual(s, 200, d)
        s, d, _ = self.post("/api/license/admin/requests/remove", {"request_id": held}); self.assertEqual(s, 409, d)
        self.assertEqual(self.post("/api/license/admin/requests/decide", {"request_id": held, "decision": "deny"})[0], 200)
        self.assertEqual(self.post("/api/license/admin/requests/remove", {"request_id": held})[0], 200)      # denied: it can go
        done = self.request(); self.assertEqual(self.post("/api/license/admin/requests/decide", {"request_id": done, "decision": "approve", "setup": {"plan": "trial"}})[0], 200)
        self.assertEqual(self.post("/api/license/admin/requests/remove", {"request_id": done})[0], 409)
        js = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "maccess.js")).read()
        self.assertIn('api/license/admin/requests/remove', js); self.assertIn('"Remove the request"', js)

    def test_the_functions_of_phantom_can_be_switched_per_account_and_the_app_is_told(self):
        org = self.signup()["org_id"]
        s, d, _ = self.post("/api/license/admin/phantom", {"org_id": org, "switches": {"vibe": False}}); self.assertEqual(s, 200, d); self.assertFalse(d["phantom_features"]["vibe"]); self.assertTrue(d["phantom_features"]["sentiment"])
        row = [o for o in self.get("/api/license/admin/overview")[1]["orgs"] if o["org_id"] == org][0]; self.assertFalse(row["phantom_features"]["vibe"]); self.assertTrue(row["phantom_features"]["pdf"])
        self.assertEqual(self.post("/api/license/admin/phantom", {"org_id": org, "switches": {"nope": True}})[0], 400)
        self.assertEqual(self.post("/api/license/admin/phantom", {"org_id": org, "switches": {"vibe": "yes"}})[0], 400)
        self.assertEqual(self.post("/api/license/admin/phantom", {"org_id": "missing", "switches": {"vibe": True}})[0], 404)
        self.assertEqual(self.post("/api/addons", {"org_id": org, "addon": "phantom", "enabled": True})[0], 200)
        with L._db() as c: st = L.status_of(c, org)
        self.assertFalse(st["phantom_features"]["vibe"])

    def test_the_dashboard_has_no_pricing_text_or_purchase_form_and_the_top_menu_has_keys(self):
        web = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web"); rd = lambda f: open(os.path.join(web, f)).read()
        idx = rd("index.html")
        for gone in ("How pricing works", "Record a Deciphier purchase", "Deciphier purchases", 'id="d-add"'): self.assertNotIn(gone, idx, gone)
        self.assertIn('<a href="keys.html" data-v="keys">Keys</a></nav>', idx); self.assertIn("function ownerTabs", rd("sidemenu.js")); self.assertIn("if (bar) bar.hidden = !(ME && ME.is_owner)", rd("master.js"))

    def test_a_customer_never_signs_in_to_master_but_the_owner_and_a_chosen_rater_do(self):
        import auth, store, teach_store
        pw = "a long customer pass"; org = f"cust-master-{time.time_ns()}"; store.add_org(org, "Cust Master", "EU")
        store.add_member_account("cust-master@example.com", org, "admin", auth.hash_password(pw))
        store.put_owner("rater-master@example.com", auth.hash_password(pw), auth.new_totp_secret(), is_owner=False); teach_store.add_teacher("rater-master@example.com", "owner-lic@example.com")
        auth._fails.clear()
        s, d, r = self.call("POST", "/api/login", {"email": "cust-master@example.com", "password": pw}); self.assertEqual(s, 401, d); self.assertEqual(d["error"], "Email or password is not right"); self.assertIsNone(r.getheader("Set-Cookie"))
        self.assertEqual(self.call("POST", "/api/login", {"email": "cust-master@example.com", "password": "some wrong password"})[1]["error"], "Email or password is not right")      # the same words as a wrong password
        auth._fails.clear(); s, d, _ = self.call("POST", "/api/login", {"email": "rater-master@example.com", "password": pw}); self.assertEqual((s, d.get("step")), (200, "code"))      # a rater the owner chose signs in
        auth._fails.clear(); s, d, _ = self.call("POST", "/api/login", {"email": "owner-lic@example.com", "password": "correct horse battery"}); self.assertEqual((s, d.get("step")), (200, "code"))
        t = auth.new_token(); store.add_session(auth.token_hash(t), "cust-master@example.com", 12)
        s, _, r = self.call("GET", "/", headers={"Cookie": "hermit_session=" + t}); self.assertEqual(s, 302); self.assertIn("login.html", r.getheader("Location"))      # a Master session from before does not open Master

    def test_a_customer_gets_no_reset_link_from_master_and_an_old_one_is_dead_but_the_owner_can_reset(self):
        import auth, store, mailer
        pw = "a long customer pass"; org = f"cust-reset-{time.time_ns()}"; store.add_org(org, "Cust Reset", "EU"); store.add_member_account("cust-reset@example.com", org, "admin", auth.hash_password(pw))
        sent = []; old = (mailer.enabled, mailer.reset_password); mailer.enabled = lambda: True; mailer.reset_password = lambda to, path, app=None: sent.append((to, path)) or True; self.addCleanup(lambda: (setattr(mailer, "enabled", old[0]), setattr(mailer, "reset_password", old[1])))
        auth._fails.clear(); s, d, _ = self.call("POST", "/api/forgot", {"email": "cust-reset@example.com"}); self.assertEqual(s, 200); self.assertEqual(sent, [])      # the answer is the same, and no mail leaves
        tok = auth.new_token(); store.create_reset("cust-reset@example.com", auth.token_hash(tok), hours=2)
        self.assertEqual(self.call("GET", "/api/reset/" + tok)[0], 404); self.assertEqual(self.call("POST", "/api/reset", {"token": tok, "password": "another long pass 1"})[0], 404)
        auth._fails.clear(); s, d, _ = self.call("POST", "/api/forgot", {"email": "owner-lic@example.com"}); self.assertEqual(s, 200); self.assertEqual([to for to, _ in sent], ["owner-lic@example.com"])

    def test_the_owner_code_signs_the_owner_in_to_master_and_wrong_guesses_are_counted(self):
        import auth
        os.environ["HERMIT_OWNER_CODE"] = "1111"; self.addCleanup(os.environ.pop, "HERMIT_OWNER_CODE", None)
        auth._fails.clear()
        s, d, r = self.call("POST", "/api/login/owner-code", {"code": "2222"}); self.assertEqual((s, d["error"]), (401, "The code is not right")); self.assertIsNone(r.getheader("Set-Cookie"))
        s, d, r = self.call("POST", "/api/login/owner-code", {"code": " 1-1 1 1 "}); self.assertEqual(s, 200, d); ck = r.getheader("Set-Cookie").split(";")[0]      # pasted with spaces or dashes: the same code
        s, me, _ = self.call("GET", "/api/me", headers={"Cookie": ck}); self.assertTrue(me["is_owner"])
        auth._fails.clear()
        for _ in range(5): self.assertEqual(self.call("POST", "/api/login/owner-code", {"code": "0000"})[0], 401)
        self.assertEqual(self.call("POST", "/api/login/owner-code", {"code": "1111"})[0], 429)      # five wrong guesses from one address lock that address for 15 minutes
        auth._fails.clear(); os.environ.pop("HERMIT_OWNER_CODE", None)
        self.assertEqual(self.call("POST", "/api/login/owner-code", {"code": "1111"})[0], 401)      # no owner code set: the door is shut
        auth._fails.clear()

    def test_the_master_code_is_changed_in_settings_kept_as_a_hash_and_replaces_the_old_one(self):
        import auth, store, licensing as L
        def undo():
            with store.db() as c: c.execute("DELETE FROM settings WHERE k='master_code'")
            L._MC.clear()
        self.addCleanup(undo)
        os.environ["HERMIT_OWNER_CODE"] = "1111"; self.addCleanup(os.environ.pop, "HERMIT_OWNER_CODE", None)
        auth._fails.clear()
        s, d, r = self.call("POST", "/api/login/owner-code", {"code": "1111"}); self.assertEqual(s, 200, d); ck = r.getheader("Set-Cookie").split(";")[0]
        self.assertEqual(self.call("GET", "/api/master-code", headers={"Cookie": ck})[1]["source"], "environment")
        self.assertEqual(self.call("POST", "/api/master-code", {"code": "ab"}, headers={"Cookie": ck})[0], 400)
        self.assertEqual(self.call("POST", "/api/master-code", {"code": "9999"})[0], 404)                  # not signed in: nothing changes
        s, d, _ = self.call("POST", "/api/master-code", {"code": "Blue-Door 42"}, headers={"Cookie": ck}); self.assertEqual((s, d["source"]), (200, "settings"))
        with store.db() as c: stored = c.execute("SELECT v FROM settings WHERE k='master_code'").fetchone()[0]
        self.assertTrue(stored.startswith("pbkdf2$")); self.assertNotIn("BLUEDOOR42", stored.upper())     # a hash, never the code
        auth._fails.clear()
        self.assertEqual(self.call("POST", "/api/login/owner-code", {"code": "1111"})[0], 401)             # the old code stops working
        self.assertEqual(self.call("POST", "/api/login/owner-code", {"code": "blue door-42"})[0], 200)     # spaces, dashes and case do not matter
        self.assertTrue(L._is_owner_code("BLUEDOOR42") and not L._is_owner_code("1111"))

    def test_an_unpaid_balance_and_an_ending_trial_are_items_and_a_new_balance_is_a_new_item(self):
        org = self.signup()["org_id"]
        self.post("/api/license/admin/ledger", {"org_id": org, "kind": "charge", "amount_cents": 2500, "label": "Setup"})
        items = [n for n in self.get("/api/license/admin/needs")[1]["needs"] if n["org_id"] == org]
        self.assertEqual([n["kind"] for n in items if n["kind"] == "unpaid"], ["unpaid"])
        u = next(n for n in items if n["kind"] == "unpaid")
        self.post("/api/license/admin/need-done", {"org_id": org, "kind": "unpaid", "token": u["token"]})
        self.assertFalse([n for n in self.get("/api/license/admin/needs")[1]["needs"] if n["org_id"] == org and n["kind"] == "unpaid"])
        self.post("/api/license/admin/ledger", {"org_id": org, "kind": "charge", "amount_cents": 1000, "label": "More"})
        self.assertTrue([n for n in self.get("/api/license/admin/needs")[1]["needs"] if n["org_id"] == org and n["kind"] == "unpaid"])      # a new balance asks again
        self.admin_set(org, trial_ends=int(time.time()) + 86400)
        self.assertTrue([n for n in self.get("/api/license/admin/needs")[1]["needs"] if n["org_id"] == org and n["kind"] == "ending"])

    def test_a_key_request_is_an_item_too(self):
        import keys
        org = self.signup()["org_id"]; keys.request(org, "ana@example.com", "youtube")
        items = [n for n in self.get("/api/license/admin/needs")[1]["needs"] if n["org_id"] == org and n["kind"] == "keyreq"]
        self.assertEqual(len(items), 1); self.assertIn("YouTube", items[0]["text"])

    def test_the_owner_routes_are_closed_to_everybody_else(self):
        for m, p, b in (("GET", "/api/license/admin/needs", None), ("POST", "/api/license/admin/need-done", {"kind": "x", "token": "y"}), ("GET", "/api/license/admin/note?org_id=x", None), ("POST", "/api/license/admin/mail", {})):
            self.assertEqual(self.call(m, p, b)[0], 401, p); self.assertEqual(self.call(m, p, b, headers=self.viewer())[0], 403, p)

    def test_a_note_is_kept_per_account_and_cleared_with_an_empty_text(self):
        org = self.signup()["org_id"]
        self.assertEqual(self.get(f"/api/license/admin/note?org_id={org}")[1]["note"], "")
        self.assertEqual(self.post("/api/license/admin/note", {"org_id": org, "note": "Call on Monday"})[0], 200)
        self.assertEqual(self.get(f"/api/license/admin/note?org_id={org}")[1]["note"], "Call on Monday")
        self.assertEqual(self.post("/api/license/admin/note", {"org_id": org, "note": "x" * 2001})[0], 400)
        self.post("/api/license/admin/note", {"org_id": org, "note": "  "}); self.assertEqual(self.get(f"/api/license/admin/note?org_id={org}")[1]["note"], "")
        self.assertEqual(self.get("/api/license/admin/note?org_id=nobody")[0], 404)

    def test_the_owner_writes_to_an_address_of_the_account_only(self):
        d = self.signup(email="contact@example.com"); org = d["org_id"]
        s, t, _ = self.get(f"/api/license/admin/mail?org_id={org}"); self.assertEqual(s, 200); self.assertIn("contact@example.com", [x["email"] for x in t["to"]])
        before = len(self.mails("Hello from us"))
        s, r, _ = self.post("/api/license/admin/mail", {"org_id": org, "to": "contact@example.com", "subject": "Hello from us", "body": "A short note.\nSecond line."}); self.assertEqual(s, 200, r)
        sent = self.mails("Hello from us"); self.assertEqual(len(sent), before + 1)
        self.assertIn("A short note.", sent[0]["body"]); self.assertIn("The Felixa Health team", sent[0]["body"])
        for bad in ({"to": "stranger@example.com"}, {"subject": ""}, {"body": " "}):
            body = {"org_id": org, "to": "contact@example.com", "subject": "Hi", "body": "Text", **bad}; self.assertEqual(self.post("/api/license/admin/mail", body)[0], 400, bad)
        sent_list = self.get(f"/api/license/admin/mail?org_id={org}")[1]["sent"]; self.assertEqual((sent_list[0]["to"], sent_list[0]["subject"]), ("contact@example.com", "Hello from us"))


if __name__ == "__main__":
    unittest.main()
