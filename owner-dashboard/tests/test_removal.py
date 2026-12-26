"""A device asks to remove its organisation; only the owner removes it, softly (docs/OWNER_ENGINE_AND_DANGER_API.md). Made-up organisations, no network."""
import os, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_license import Base, ORIGIN, DAY
import config, store, licensing as L, mailer


class Removal(Base):
    def setUp(self):
        super().setUp(); L._ORG_HITS.clear()

    def ask(self, tok, **body): return self.call("POST", "/api/license/removal-request", body, headers=self.bearer(tok))
    def remove(self, org, name, headers=None): return self.call("POST", "/api/license/admin/remove-org", {"org_id": org, "confirm_name": name}, headers=headers or self.owner())
    def org(self, org): return next(o for o in self.call("GET", "/api/license/admin/overview", headers=self.owner())[1]["orgs"] if o["org_id"] == org)
    def made(self):
        d = self.signup(); return d, d["org_id"], self.status(d["token"])["org_name"]

    # ---- the request
    def test_the_status_says_whether_the_organisation_is_the_research_one(self):
        d, org, name = self.made(); self.assertIs(self.status(d["token"])["testing"], False)      # no app of a customer lists the engines
        store.set_test_readers(org, True); self.assertIs(self.status(d["token"])["testing"], True)

    def test_status_says_nothing_asked_until_it_is_asked(self):
        d, org, name = self.made(); self.assertIsNone(self.status(d["token"])["removal_requested"])

    def test_request_needs_a_good_token_and_is_a_plain_post(self):
        d, org, name = self.made()
        self.assertEqual(self.call("POST", "/api/license/removal-request", {}, headers={"Origin": ORIGIN})[0], 401)
        self.assertEqual(self.call("POST", "/api/license/removal-request", {}, headers=self.bearer("x" * 40))[0], 401)
        self.assertEqual(self.call("POST", "/api/license/removal-request", {}, headers={**self.bearer(d["token"]), "Origin": "https://evil.example.org"})[0], 403)
        s, r, _ = self.call("POST", "/api/license/admin/revoke-install", {"org_id": org, "token_prefix": L._thash(d["token"])[:12]}, headers=self.owner()); self.assertEqual(s, 200)
        self.assertEqual(self.ask(d["token"])[0], 401)                      # a revoked device cannot ask

    def test_first_request_is_kept_and_second_changes_nothing(self):
        d, org, name = self.made(); self.clock(self.t)
        s, a, _ = self.ask(d["token"], note="  We  stop  using   it. "); self.assertEqual((s, a), (200, {"requested": self.t}))
        self.clock(self.t + 99)
        s, b, _ = self.ask(d["token"], note="another note"); self.assertEqual((s, b), (200, {"requested": self.t}))
        self.assertEqual(self.status(d["token"])["removal_requested"], self.t)
        o = self.org(org); self.assertEqual((o["removal_requested"], o["removal_note"]), (self.t, "We stop using it."))

    def test_note_is_text_of_at_most_300_characters(self):
        d, org, name = self.made()
        self.assertEqual(self.ask(d["token"], note="x" * 301)[0], 400); self.assertEqual(self.ask(d["token"], note=5)[0], 400); self.assertEqual(self.ask(d["token"], note=["a"])[0], 400)
        self.assertIsNone(self.status(d["token"])["removal_requested"])
        self.assertEqual(self.ask(d["token"], note="y" * 300)[0], 200)
        d2, org2, _ = self.made(); self.assertEqual(self.ask(d2["token"])[0], 200); self.assertEqual(self.org(org2)["removal_note"], "")     # no note is fine

    def test_at_most_three_a_day_per_organisation(self):
        d, org, name = self.made(); d2, org2, _ = self.made()
        codes = [self.ask(d["token"])[0] for _ in range(5)]; self.assertEqual(codes, [200, 200, 200, 429, 429])
        self.assertEqual(self.ask(d2["token"])[0], 200)                       # another organisation is not held back

    def test_event_and_mail_to_the_owner_only(self):
        d, org, name = self.made(); self.ask(d["token"], note="Please remove us")
        ev = [e for e in self.events() if e["kind"] == "removal"]; self.assertEqual(len(ev), 1); self.assertEqual(ev[0]["org_id"], org); self.assertIn("asks to be removed", ev[0]["text"]); self.assertIn("Please remove us", ev[0]["text"])
        mails = [m for m in self.outbox() if m["subject"] == f"Removal requested: {name}"]
        self.assertEqual(len(mails), 1); self.assertEqual(mails[0]["to"], "master@example.com"); self.assertIn("Please remove us", mails[0]["body"])
        self.ask(d["token"]); self.assertEqual(len([e for e in self.events() if e["kind"] == "removal"]), 1)         # asking again adds no event and no mail
        self.assertEqual(len([m for m in self.outbox() if m["subject"] == f"Removal requested: {name}"]), 1)

    def test_a_locked_organisation_can_ask_too(self):
        d, org, name = self.made(); self.admin_set(org, suspended=True)
        self.assertEqual(self.ask(d["token"])[0], 200)

    def test_layer_off_answers_404(self):
        d, org, name = self.made(); config.LICENSE = False
        self.assertEqual(self.ask(d["token"])[0], 404)
        self.assertEqual(self.call("POST", "/api/license/admin/remove-org", {"org_id": org, "confirm_name": name}, headers=self.owner())[0], 404)

    # ---- the removal by the owner
    def test_only_the_owner_removes_and_the_name_must_match(self):
        d, org, name = self.made()
        self.assertEqual(self.call("POST", "/api/license/admin/remove-org", {"org_id": org, "confirm_name": name})[0], 401)
        self.assertEqual(self.remove(org, name, headers=self.viewer())[0], 403)
        for wrong in ("", name.lower(), name + "x", "Other", None, 5):
            s, a, _ = self.remove(org, wrong); self.assertEqual(s, 400, wrong)
        self.assertEqual(self.remove("no-such-org", name)[0], 404)
        self.assertNotEqual(self.status(d["token"])["reason"], "removed"); self.assertFalse(self.org(org)["removed"])

    def test_soft_removal_effects(self):
        d, org, name = self.made()
        code = self.call("POST", "/api/license/admin/code", {"org_id": org}, headers=self.owner())[1]["code"]
        self.use(d["token"], 1, ref="r1")
        self.call("POST", "/api/license/admin/ledger", {"org_id": org, "kind": "charge", "amount_cents": 4900, "label": "Plan"}, headers=self.owner())
        self.clock(self.t); s, a, _ = self.remove(org, name); self.assertEqual(s, 200, a); self.assertEqual((a["org_id"], a["removed"], a["codes_deleted"]), (org, self.t, 1))
        st = self.status(d["token"])
        self.assertEqual((st["state"], st["reason"], st["message"]), ("locked", "removed", "This organisation was removed."))
        s, u, _ = self.use(d["token"], 1, ref="r2"); self.assertEqual((s, u["allowed"], u["reason"]), (402, False, "removed"))
        s, u, _ = self.call("GET", "/api/license/app", headers=self.bearer(d["token"])); self.assertEqual((s, u["reason"]), (402, "removed"))
        s, u, _ = self.call("POST", "/api/license/activate", {"code": code}); self.assertEqual(s, 404)                       # the code is gone
        # nothing is deleted
        with L._db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM orgs WHERE id=?", (org,)).fetchone()[0], 1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM licenses WHERE org_id=?", (org,)).fetchone()[0], 1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM lic_use WHERE org_id=?", (org,)).fetchone()[0], 1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM lic_ledger WHERE org_id=?", (org,)).fetchone()[0], 1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM lic_codes WHERE org_id=?", (org,)).fetchone()[0], 0)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM audit WHERE action='lic.remove' AND org_id=?", (org,)).fetchone()[0], 1)
            self.assertEqual(c.execute("SELECT status FROM orgs WHERE id=?", (org,)).fetchone()[0], "Paused")
        o = self.org(org); self.assertEqual((o["removed"], o["state"], o["reason"], o["balance_cents"]), (self.t, "locked", "removed", 4900))
        s, l, _ = self.call("GET", f"/api/license/admin/ledger?org_id={org}", headers=self.owner()); self.assertEqual(len(l["entries"]), 1)

    def test_no_licence_locked_notice_for_a_removal(self):
        d, org, name = self.made(); self.status(d["token"]); n = len(self.outbox())
        self.remove(org, name); self.status(d["token"]); self.org(org)
        self.assertEqual([m for m in self.outbox()[:] if "licence locked" in m["subject"].lower()], [])
        self.assertEqual(len(self.outbox()), n)                                  # no mail at all
        ev = [e for e in self.events() if e["kind"] == "removal"]; self.assertEqual(len(ev), 1); self.assertIn("was removed by the owner", ev[0]["text"])
        self.assertEqual([e for e in self.events() if e["kind"] == "locked" and e["org_id"] == org], [])

    def test_removing_twice_is_refused_and_nothing_can_reopen_it(self):
        d, org, name = self.made(); self.remove(org, name)
        self.assertEqual(self.remove(org, name)[0], 409)
        for body in ({"suspended": False}, {"extend_trial_days": 30}, {"paid_until": int(time.time()) + 9 * DAY}, {"trial_ends": int(time.time()) + 9 * DAY}):
            s, a, _ = self.call("POST", "/api/license/admin/set", {"org_id": org, **body}, headers=self.owner()); self.assertEqual(s, 409, body)
        self.assertEqual(self.call("POST", "/api/license/admin/code", {"org_id": org}, headers=self.owner())[0], 409)
        self.assertEqual(self.call("POST", "/api/license/admin/setup/confirm", {"org_id": org, "setup": {}}, headers=self.owner())[0], 409)
        st = self.status(d["token"]); self.assertEqual(st["reason"], "removed")
        s, rq, _ = self.call("POST", "/api/license/request", {"name": "Bo", "email": "bo@example.com", "org_name": "Again"}); self.assertEqual(s, 201)
        self.assertEqual(self.call("POST", "/api/license/admin/requests/decide", {"request_id": rq["request_id"], "decision": "approve", "org_id": org}, headers=self.owner())[0], 409)

    def test_a_ledger_entry_after_removal_still_works_for_the_books(self):
        d, org, name = self.made(); self.remove(org, name)
        s, a, _ = self.call("POST", "/api/license/admin/ledger", {"org_id": org, "kind": "payment", "amount_cents": 100, "label": "Late payment"}, headers=self.owner()); self.assertEqual(s, 200)
        self.assertEqual(self.status(d["token"])["reason"], "removed")                 # money never reopens it

    def test_the_same_address_can_set_up_a_new_organisation_after_removal(self):
        email = f"again{time.time_ns()}@example.com"; d = self.signup(email=email)
        s, a, _ = self.call("POST", "/api/license/signup", {"org_name": "Dup", "contact_name": "A", "contact_email": email, "region": "EU"}); self.assertEqual(s, 409)
        self.remove(d["org_id"], self.status(d["token"])["org_name"])
        s, a, _ = self.call("POST", "/api/license/signup", {"org_name": f"Fresh {time.time_ns()}", "contact_name": "A", "contact_email": email, "region": "EU"}); self.assertEqual(s, 201, a)
        self.assertEqual(self.status(a["token"])["state"], "trial")

    def test_overview_rows_carry_the_new_fields(self):
        d, org, name = self.made(); o = self.org(org); self.assertEqual((o["removal_requested"], o["removed"], o["removal_note"]), (None, None, ""))
        self.ask(d["token"], note="n"); o = self.org(org); self.assertTrue(o["removal_requested"]); self.assertEqual(o["removal_note"], "n"); self.assertIsNone(o["removed"])

    def test_old_database_is_migrated_lazily(self):
        with L._db() as c: c.execute("DROP TABLE IF EXISTS _probe")
        try:
            with L._db() as c:
                for col in ("removal_requested", "removal_note", "removed"): c.execute(f"ALTER TABLE licenses DROP COLUMN {col}")
        except Exception as e: self.skipTest("this SQLite cannot drop a column: " + str(e))
        L._READY.discard(config.DB_PATH)
        with L._db() as c: cols = {r["name"] for r in c.execute("PRAGMA table_info(licenses)").fetchall()}
        self.assertTrue({"removal_requested", "removal_note", "removed"} <= cols)
        d, org, name = self.made(); self.assertIsNone(self.status(d["token"])["removal_requested"])


if __name__ == "__main__": unittest.main()
