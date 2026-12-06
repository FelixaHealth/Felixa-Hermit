"""Felixa Phantom as a switch on the Master (docs/PHANTOM_LICENSING.md): off by default for everyone, on only when the owner says so; the mail names it. Made-up organisations, no network."""
import json, os, re, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_license import Base, ORIGIN, DAY, ON
import config, store, licensing as L

OTHERS = [k for k in config.FEATURE_KEYS if k != "phantom"]


class Ph(Base):
    def ask(self, **kw):
        body = {"name": "Pia Test", "email": f"pia{time.time_ns()}@example.com", "org_name": f"Ghost Ltd {time.time_ns()}", **kw}
        L._HITS.clear()
        s, d, _ = self.call("POST", "/api/license/request", body, headers={"Origin": ORIGIN}); self.assertEqual(s, 201, d); return body, d

    def decide(self, rid, **kw): return self.call("POST", "/api/license/admin/requests/decide", {"request_id": rid, "decision": "approve", **kw}, headers=self.owner())
    def overview(self): return self.call("GET", "/api/license/admin/overview", headers=self.owner())[1]
    def row(self, org): return next(o for o in self.overview()["orgs"] if o["org_id"] == org)
    def mail(self, to): return [m for m in self.outbox() if m["to"] == to]

    def with_links(self, app="", phantom=""):
        self._old = (config.APP_LINK, config.PHANTOM_LINK); config.APP_LINK, config.PHANTOM_LINK = app, phantom
        self.addCleanup(lambda: setattr(config, "APP_LINK", self._old[0])); self.addCleanup(lambda: setattr(config, "PHANTOM_LINK", self._old[1]))

    def approved(self, features=None):
        body, d = self.ask(); setup = {"features": features} if features else {}
        s, a, _ = self.decide(d["request_id"], setup=setup); self.assertEqual(s, 200, a)
        m = self.mail(body["email"]); self.assertEqual(len(m), 1); return m[0]["body"], a


class Defaults(Ph):
    def test_phantom_is_a_switch_and_off_in_a_fresh_default_and_a_new_organisation(self):
        self.assertIn("phantom", config.FEATURE_KEYS); self.assertEqual(self.overview()["feature_keys"], list(config.FEATURE_KEYS))
        self.assertFalse(self.overview()["default_features"]["phantom"]); self.assertTrue(all(self.overview()["default_features"][k] for k in OTHERS))
        d = self.signup(); st = self.status(d["token"])["features"]
        self.assertIs(st["phantom"], False); self.assertTrue(all(st[k] for k in OTHERS)); self.assertEqual(list(st), list(config.FEATURE_KEYS))
        self.assertIs(self.row(d["org_id"])["features"]["phantom"], False)

    def test_the_environment_default_keeps_phantom_off_unless_it_is_listed(self):
        self.assertEqual(config._features(""), {k: k != "phantom" for k in config.FEATURE_KEYS}); self.assertEqual(config._features(" , "), {k: k != "phantom" for k in config.FEATURE_KEYS})
        self.assertTrue(config._features("analysis,phantom")["phantom"]); self.assertFalse(config._features("analysis,upload")["phantom"]); self.assertFalse(config._features("analysis,upload")["live"])

    def test_a_missing_key_or_an_empty_row_counts_as_off_for_phantom_and_on_for_the_rest(self):
        for raw in (None, "", "not json", json.dumps({"upload": False}), json.dumps({})):
            f = L.features_of({"features": raw}); self.assertIs(f["phantom"], False, raw); self.assertEqual(f["upload"], raw is None or raw in ("", "not json") or raw == "{}", raw)
            self.assertTrue(f["live"], raw)
        self.assertIs(L.features_of({"features": json.dumps({"phantom": True})})["phantom"], True)

    def test_a_saved_master_default_without_the_key_keeps_phantom_off(self):
        self.settings = lambda **kw: self.call("POST", "/api/license/admin/settings", kw, headers=self.owner())
        s, d, _ = self.settings(default_features={"upload": False}); self.assertEqual(s, 200, d)
        self.assertFalse(d["default_features"]["phantom"]); self.assertFalse(d["default_features"]["upload"]); self.assertTrue(d["default_features"]["live"])
        s, d, _ = self.settings(default_features={"phantom": True}); self.assertTrue(d["default_features"]["phantom"])
        self.assertTrue(self.status(self.signup()["token"])["features"]["phantom"])      # a new organisation takes the master default

    def test_an_old_database_gets_everything_except_phantom(self):
        old_path = config.DB_PATH; path = os.path.join(tempfile.mkdtemp(), "old.db")
        try:
            config.DB_PATH = path
            with store.db() as c:
                c.execute("CREATE TABLE licenses(org_id TEXT PRIMARY KEY REFERENCES orgs(id) ON DELETE CASCADE, created INTEGER NOT NULL, trial_ends INTEGER, paid_until INTEGER,"
                          " suspended INTEGER NOT NULL DEFAULT 0, limit_week INTEGER, limit_month INTEGER, limit_year INTEGER, price_cents INTEGER NOT NULL DEFAULT 0, price_period TEXT,"
                          " currency TEXT NOT NULL DEFAULT 'USD', next_charge INTEGER, pay_note TEXT NOT NULL DEFAULT '', contact_email TEXT NOT NULL DEFAULT '', contact_name TEXT NOT NULL DEFAULT '', last_state TEXT)")
                c.execute("INSERT INTO orgs VALUES('old-co','Old Co','EU','Team','Active',?)", (self.t,))
                c.execute("INSERT INTO licenses(org_id, created, trial_ends) VALUES('old-co',?,?)", (self.t, self.t + DAY))
            L._READY.discard(path)
            with L._db() as c:
                f = L.status_of(c, "old-co")["features"]; self.assertIs(f["phantom"], False); self.assertTrue(all(f[k] for k in OTHERS))
            L._READY.discard(path)
            with L._db() as c: self.assertIs(L.status_of(c, "old-co")["features"]["phantom"], False)
        finally:
            config.DB_PATH = old_path; L._READY.discard(path)


class Switching(Ph):
    def test_the_owner_turns_phantom_on_and_off_and_nothing_else_changes(self):
        d = self.signup(); org = d["org_id"]
        r = self.admin_set(org, features={"phantom": True}); self.assertIs(r["features"]["phantom"], True); self.assertTrue(all(r["features"][k] for k in OTHERS))
        self.assertIs(self.status(d["token"])["features"]["phantom"], True)
        self.assertTrue(any("features (phantom on)" in e["text"] for e in self.events() if e["org_id"] == org))
        r = self.admin_set(org, features={"phantom": False, "upload": False}); self.assertEqual({k for k, v in r["features"].items() if not v}, {"phantom", "upload"})
        self.assertEqual(self.status(d["token"])["features"], r["features"])

    def test_only_the_owner_may_switch_it(self):
        d = self.signup(); v = self.viewer()
        self.assertEqual(self.call("POST", "/api/license/admin/set", {"org_id": d["org_id"], "features": {"phantom": True}}, headers=v)[0], 403)
        self.assertEqual(self.call("POST", "/api/license/admin/set", {"org_id": d["org_id"], "features": {"phantom": "yes"}}, headers=self.owner())[0], 400)
        self.assertIs(self.status(d["token"])["features"]["phantom"], False)

    def test_the_setup_confirm_applies_phantom_and_the_other_switches_stay_as_given(self):
        body, d = self.ask(); s, a, _ = self.decide(d["request_id"], hold=True); self.assertEqual(s, 200, a); org = a["org_id"]
        self.assertIs(self.row(org)["features"]["phantom"], False)
        s, c, _ = self.call("POST", "/api/license/admin/setup/confirm", {"org_id": org, "setup": {"features": {"phantom": True, "live": False}}}, headers=self.owner()); self.assertEqual(s, 200, c)
        f = self.row(org)["features"]; self.assertTrue(f["phantom"]); self.assertFalse(f["live"]); self.assertTrue(f["upload"])
        code = self.poll_code(d); s, act, _ = self.call("POST", "/api/license/activate", {"code": code}); self.assertEqual(s, 200); self.assertTrue(act["features"]["phantom"])

    def poll_code(self, d):
        s, r, _ = self.call("GET", f"/api/license/request/{d['request_id']}?secret={d['poll_secret']}"); self.assertEqual(r["status"], "approved"); return r["code"]

    def test_a_request_that_ticks_phantom_carries_it_for_the_dialog_and_the_catalogue_still_lists_it(self):
        body, d = self.ask(options=["phantom", "live"])
        row = [r for r in self.call("GET", "/api/license/admin/requests", headers=self.owner())[1]["requests"] if r["id"] == d["request_id"]][0]
        self.assertEqual(sorted(row["options"]), ["live", "phantom"])
        s, pub, _ = self.call("GET", "/api/license/options", headers={"Origin": ORIGIN}); keys = [i["key"] for i in pub["items"]]
        self.assertEqual(keys[-1], "phantom"); self.assertEqual([i["kind"] for i in pub["items"]].count("product"), 1)
        for k in ("phantom", "live"): self.assertIn(k, [i["key"] for i in pub["items"]])
        self.assertNotIn("teach", keys)

    def test_a_signup_trial_has_phantom_off_and_an_approval_with_the_switch_on_has_it_on(self):
        self.assertIs(self.signup()["features"]["phantom"], False)
        text, a = self.approved(features={"phantom": True}); self.assertTrue(self.row(a["org_id"])["features"]["phantom"])


class Mail(Ph):
    def test_phantom_off_adds_no_line_and_is_never_counted_as_a_function_that_is_off(self):
        self.with_links(app="https://www.example.com/hermit/", phantom="https://www.example.com/phantom/")
        text, _ = self.approved(); self.assertNotIn("Phantom", text); self.assertIn("Functions: all.", text)
        text, _ = self.approved(features={"live": False}); self.assertIn("Functions: all except Live (Radar, live sources).", text); self.assertNotIn("Phantom", text)

    def test_phantom_on_with_a_link_names_the_link_on_its_own_line(self):
        self.with_links(app="https://www.example.com/hermit/", phantom="https://www.example.com/phantom/")
        text, _ = self.approved(features={"phantom": True})
        self.assertIn("Functions: all.\nFelixa Phantom: https://www.example.com/phantom/\nAnalyses per 7 / 30 / 365 days:", text)
        self.assertEqual(text.count("Phantom"), 1)

    def test_phantom_on_without_a_link_only_says_it_is_part_of_the_plan(self):
        self.with_links(app="", phantom="")
        text, _ = self.approved(features={"phantom": True, "predictive": False})
        self.assertIn("Functions: all except Predictive forecast.\nFelixa Phantom is part of your plan.\nAnalyses per", text)
        self.assertNotIn("http", text); self.assertNotIn("127.0.0.1", text)

    def test_the_mail_of_a_confirmed_held_request_has_the_same_phantom_line(self):
        self.with_links(phantom="https://www.example.com/phantom/")
        body, d = self.ask(); s, a, _ = self.decide(d["request_id"], hold=True); self.assertEqual(s, 200)
        s, c, _ = self.call("POST", "/api/license/admin/setup/confirm", {"org_id": a["org_id"], "setup": {"features": {"phantom": True}}}, headers=self.owner()); self.assertEqual(s, 200, c)
        t = self.mail(body["email"])[0]["body"]; self.assertIn("Felixa Phantom: https://www.example.com/phantom/", t)

    def test_no_reader_or_internal_word_comes_with_the_phantom_line(self):
        self.with_links(phantom="https://www.example.com/phantom/")
        text, _ = self.approved(features={"phantom": True}); low = text.lower()
        for w in ("claude", "engine", "ollama", "reader", "invoiced", "what was set up"): self.assertNotIn(w, low)

    def test_the_link_setting_accepts_only_one_http_or_https_address(self):
        for bad in ("javascript:alert(1)", "www.example.com", "https://a b", "https://a\nBcc: x@y"): self.assertEqual(config._link(bad), "")
        self.assertEqual(config._link(" https://www.example.com/phantom/ "), "https://www.example.com/phantom/")


class Others(Ph):
    def test_every_other_switch_keeps_its_default_and_the_status_has_all_keys_in_order(self):
        d = self.signup(); st = self.status(d["token"])["features"]
        self.assertEqual(list(st), ["analysis", "upload", "live", "stage", "escalation", "toxic", "deescalation", "patternmap", "results", "predictive", "tension", "decipher", "chat", "phantom", "teach"])
        self.assertEqual(sum(1 for v in st.values() if v), 14); self.assertTrue(ON(st))

    def test_the_licence_layer_off_still_answers_404(self):
        config.LICENSE = False
        self.assertEqual(self.call("GET", "/api/license/config")[0], 404)
        self.assertEqual(self.call("GET", "/api/license/options", headers={"Origin": ORIGIN})[0], 404)


if __name__ == "__main__":
    unittest.main()
