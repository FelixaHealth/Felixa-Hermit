"""The request form options, the price list and what a customer never reads (docs/REQUEST_OPTIONS_API.md). Made-up organisations, no network."""
import http.client, json, os, re, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_license import Base, ORIGIN
import config, licensing as L, mailer

FUNCS = [k for k, _, _, kind in L.CATALOG if kind == "function"]
LIVE_PRICED = {"currency": "eur", "items": {"live": {"price_cents": 1500, "period": "month"}, "phantom": {"price_cents": 4900, "period": "year"}}}


class Opt(Base):
    def ask(self, **kw):
        body = {"name": "Eva Test", "email": f"eva{time.time_ns()}@example.com", "org_name": f"Opt Ltd {time.time_ns()}", **kw}
        L._HITS.clear()      # the per-address limit of 5 requests an hour is tested in test_license
        s, d, _ = self.call("POST", "/api/license/request", body, headers={"Origin": ORIGIN}); return s, d, body

    def catalog(self, public=True):
        if public: return self.call("GET", "/api/license/options", headers={"Origin": ORIGIN})
        return self.call("GET", "/api/license/admin/options", headers=self.owner())

    def save(self, body, **kw): return self.call("POST", "/api/license/admin/options", body, headers=self.owner(), **kw)
    def rows(self): return {r["id"]: r for r in self.call("GET", "/api/license/admin/requests", headers=self.owner())[1]["requests"]}
    def decide(self, rid, **kw): return self.call("POST", "/api/license/admin/requests/decide", {"request_id": rid, "decision": "approve", **kw}, headers=self.owner())


class Catalogue(Opt):
    def test_a_fresh_master_has_no_prices_and_everything_reads_included(self):
        s, d, r = self.catalog(); self.assertEqual(s, 200); self.assertEqual(d["currency"], "USD")
        keys = [i["key"] for i in d["items"]]; self.assertEqual(keys, FUNCS + ["phantom"]); self.assertNotIn("teach", keys); self.assertEqual(len(keys), 15)
        for i in d["items"]:
            self.assertEqual(set(i), {"key", "label", "description", "kind", "included", "price_cents", "period"}, i)
            self.assertTrue(i["included"]); self.assertIsNone(i["price_cents"]); self.assertIsNone(i["period"]); self.assertTrue(i["label"] and i["description"])
        self.assertEqual([i["kind"] for i in d["items"]].count("product"), 1); self.assertEqual(d["items"][-1]["label"], "Felixa Phantom")
        self.assertEqual({i["key"]: i["label"] for i in d["items"]}["decipher"], "Deciphier")
        self.assertEqual(r.getheader("Access-Control-Allow-Origin"), ORIGIN)

    def test_no_sign_in_and_no_reader_word_anywhere_in_the_public_list(self):
        s, d, _ = self.call("GET", "/api/license/options", headers={"Origin": ORIGIN}); self.assertEqual(s, 200)
        text = json.dumps(d).lower()
        for w in ("claude", "engine", "ollama", "reader", "invoice", "master"): self.assertNotIn(w, text)

    def test_404_while_the_layer_is_off_and_403_from_a_stranger(self):
        self.assertEqual(self.call("GET", "/api/license/options", headers={"Origin": "https://evil.example.org"})[0], 403)
        config.LICENSE = False
        self.assertEqual(self.call("GET", "/api/license/options", headers={"Origin": ORIGIN})[0], 404)
        self.assertEqual(self.call("GET", "/api/license/admin/options", headers=self.owner())[0], 404)
        self.assertEqual(self.call("POST", "/api/license/admin/options", {}, headers=self.owner())[0], 404)

    def test_the_public_list_is_rate_limited(self):
        for _ in range(L.OPTIONS_PER_HOUR): self.assertEqual(self.call("GET", "/api/license/options", headers={"Origin": ORIGIN})[0], 200)
        self.assertEqual(self.call("GET", "/api/license/options", headers={"Origin": ORIGIN})[0], 429)

    def test_owner_saves_prices_and_the_public_list_shows_them(self):
        s, d, _ = self.save(LIVE_PRICED); self.assertEqual(s, 200, d); self.assertEqual(d["currency"], "EUR")
        pub = {i["key"]: i for i in self.catalog()[1]["items"]}
        self.assertEqual((pub["live"]["included"], pub["live"]["price_cents"], pub["live"]["period"]), (False, 1500, "month"))
        self.assertEqual((pub["phantom"]["price_cents"], pub["phantom"]["period"]), (4900, "year"))
        self.assertEqual((pub["upload"]["included"], pub["upload"]["price_cents"]), (True, None))
        self.assertEqual(self.catalog()[1]["currency"], "EUR")

    def test_a_price_of_zero_or_null_reads_included_and_clears_the_period(self):
        self.save(LIVE_PRICED); self.assertEqual(self.save({"items": {"live": {"price_cents": 0}}})[0], 200)
        live = {i["key"]: i for i in self.catalog()[1]["items"]}["live"]; self.assertEqual((live["included"], live["price_cents"], live["period"]), (True, None, None))
        self.save({"items": {"phantom": {"price_cents": None}}}); ph = {i["key"]: i for i in self.catalog()[1]["items"]}["phantom"]; self.assertEqual((ph["included"], ph["period"]), (True, None))

    def test_items_left_out_keep_their_value_and_a_price_alone_keeps_the_period(self):
        self.save(LIVE_PRICED); self.save({"items": {"live": {"price_cents": 2000}}})
        a = {i["key"]: i for i in self.catalog(public=False)[1]["items"]}; self.assertEqual((a["live"]["price_cents"], a["live"]["period"]), (2000, "month")); self.assertEqual(a["phantom"]["price_cents"], 4900)

    def test_offered_false_hides_an_option_from_the_public_list_only(self):
        self.save({"items": {"toxic": {"offered": False}}})
        self.assertNotIn("toxic", [i["key"] for i in self.catalog()[1]["items"]])
        a = {i["key"]: i for i in self.catalog(public=False)[1]["items"]}; self.assertIn("toxic", a); self.assertFalse(a["toxic"]["offered"]); self.assertEqual(len(a), 15)
        self.assertEqual(self.ask(options=["toxic"])[0], 400)

    def test_bad_input_is_400_and_nothing_is_saved(self):
        self.save(LIVE_PRICED)
        for bad in [{"items": {"nope": {"price_cents": 1, "period": "month"}}}, {"items": {"live": {"price_cents": -1, "period": "month"}}}, {"items": {"live": {"price_cents": True, "period": "month"}}},
                    {"items": {"live": {"price_cents": 1.5, "period": "month"}}}, {"items": {"live": {"price_cents": "9", "period": "month"}}}, {"items": {"live": {"price_cents": 10**9, "period": "month"}}},
                    {"items": {"live": {"price_cents": 100, "period": "week"}}}, {"items": {"upload": {"price_cents": 100}}}, {"items": {"live": {"offered": "yes"}}},
                    {"items": {"live": {"colour": "red"}}}, {"items": {"live": 5}}, {"items": []}, {"currency": "EURO"}, {"currency": 5}, {"extra": 1}, [],
                    {"items": {"analysis": {"price_cents": 100, "period": "month"}}}, {"items": {"analysis": {"offered": False}}},
                    {"currency": "USD", "items": {"live": {"price_cents": 9, "period": "month"}, "nope": {}}}]:
            self.assertEqual(self.save(bad)[0], 400, bad)
        a = self.catalog(public=False)[1]; self.assertEqual(a["currency"], "EUR"); self.assertEqual({i["key"]: i["price_cents"] for i in a["items"]}["live"], 1500)

    def test_analysis_is_always_offered_and_included(self):
        a = {i["key"]: i for i in self.catalog()[1]["items"]}["analysis"]; self.assertTrue(a["included"])

    def test_owner_only_and_csrf_and_audit(self):
        for m, p in (("GET", "/api/license/admin/options"), ("POST", "/api/license/admin/options")):
            body = {"items": {}} if m == "POST" else None
            self.assertEqual(self.call(m, p, body)[0], 401)
            self.assertEqual(self.call(m, p, body, headers=self.viewer())[0], 403)
        self.assertEqual(self.call("POST", "/api/license/admin/options", LIVE_PRICED, headers={**self.owner(), "Origin": "https://evil.example.org"})[0], 403)
        self.assertEqual({i["key"]: i["price_cents"] for i in self.catalog(public=False)[1]["items"]}["live"], None)
        self.assertEqual(self.save(LIVE_PRICED)[0], 200)
        import store
        with store.db() as c: rows = [dict(r) for r in c.execute("SELECT * FROM audit WHERE action='lic.options'").fetchall()]
        self.assertTrue(rows and "live" in rows[-1]["target"] and "phantom" in rows[-1]["target"], rows)


class RequestOptions(Opt):
    def test_a_request_with_options_is_stored_and_listed(self):
        s, d, body = self.ask(options=["live", "predictive", "phantom"]); self.assertEqual(s, 201, d)
        self.assertEqual(self.rows()[d["request_id"]]["options"], ["live", "predictive", "phantom"])

    def test_without_options_nothing_changes(self):
        s, d, _ = self.ask(); self.assertEqual(s, 201); self.assertEqual(self.rows()[d["request_id"]]["options"], [])
        s, d, _ = self.ask(options=[]); self.assertEqual(s, 201); self.assertEqual(self.rows()[d["request_id"]]["options"], [])
        s, d, _ = self.ask(options=None); self.assertEqual(s, 201)

    def test_analysis_is_ignored(self):
        s, d, _ = self.ask(options=["analysis", "live"]); self.assertEqual(s, 201); self.assertEqual(self.rows()[d["request_id"]]["options"], ["live"])

    def test_bad_options_are_400_and_store_nothing(self):
        before = len(self.rows())
        for bad in ["live", {"live": True}, ["nope"], ["live", "live"], [1], [["live"]], ["teach"], [f"x{i}" for i in range(21)], FUNCS + ["phantom", "live"], 7]:
            self.assertEqual(self.ask(options=bad)[0], 400, bad)
        self.assertEqual(len(self.rows()), before)

    def test_every_offered_option_at_once_is_fine(self):
        s, d, _ = self.ask(options=FUNCS + ["phantom"]); self.assertEqual(s, 201); self.assertEqual(len(self.rows()[d["request_id"]]["options"]), 14)      # analysis is dropped

    def test_price_hint_sums_only_the_priced_choices(self):
        s, d, _ = self.ask(options=["live", "toxic"]); r = self.rows()[d["request_id"]]
        self.assertIsNone(r["price_hint_cents"]); self.assertNotIn("price_hint_note", r)
        self.save({"currency": "EUR", "items": {"live": {"price_cents": 1500, "period": "month"}, "toxic": {"price_cents": 500, "period": "month"}, "phantom": {"price_cents": 4900, "period": "year"}}})
        r = self.rows()[d["request_id"]]; self.assertEqual((r["price_hint_cents"], r["price_hint_currency"], r["price_hint_period"]), (2000, "EUR", "month")); self.assertNotIn("price_hint_note", r)
        s, d2, _ = self.ask(options=["live", "phantom"]); r = self.rows()[d2["request_id"]]
        self.assertEqual((r["price_hint_cents"], r["price_hint_period"], r["price_hint_note"]), (6400, None, "mixed periods"))
        s, d3, _ = self.ask(options=["upload"]); self.assertIsNone(self.rows()[d3["request_id"]]["price_hint_cents"])

    def test_the_owner_notice_lists_what_was_asked_for_and_the_total(self):
        self.save(LIVE_PRICED)
        s, d, body = self.ask(options=["live", "phantom"], note="We are a Discord")
        m = [x for x in self.outbox() if x["to"] == "master@example.com" and "access request" in x["subject"] and body["org_name"] in x["subject"]]
        self.assertEqual(len(m), 1); t = m[0]["body"]
        self.assertIn("Asked for: Live (Radar, live sources), Felixa Phantom", t); self.assertIn("mixed periods", t); self.assertIn("Note: We are a Discord", t)
        s, d, body = self.ask()
        m = [x for x in self.outbox() if x["to"] == "master@example.com" and body["org_name"] in x["subject"]]; self.assertNotIn("Asked for", m[0]["body"])

    def test_a_database_from_before_the_options_is_migrated_and_old_rows_read_empty(self):
        import store
        with L._db() as c:
            c.execute("ALTER TABLE lic_requests RENAME TO lic_requests_new")
            c.execute("CREATE TABLE lic_requests(id TEXT PRIMARY KEY, ts INTEGER NOT NULL, name TEXT NOT NULL, email TEXT NOT NULL, org_name TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', secret_hash TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','denied')), decided_ts INTEGER, org_id TEXT, code TEXT)")
            c.execute("INSERT INTO lic_requests(id, ts, name, email, org_name, secret_hash) VALUES('REQ-OLDOLD', ?, 'Old', 'old@example.com', 'Old Org', 'x')", (self.t,))
        try:
            L._READY.discard(config.DB_PATH)
            r = self.rows(); self.assertEqual(r["REQ-OLDOLD"]["options"], []); self.assertIsNone(r["REQ-OLDOLD"]["price_hint_cents"])
            self.assertEqual(self.ask(options=["live"])[0], 201)
        finally:
            with L._db() as c:
                c.execute("DROP TABLE lic_requests"); c.execute("ALTER TABLE lic_requests_new RENAME TO lic_requests")
            L._READY.discard(config.DB_PATH)

    def test_deciding_still_works_and_the_owner_stays_the_authority(self):
        s, d, body = self.ask(options=["live"])
        s, a, _ = self.decide(d["request_id"], setup={"features": {"live": False, "predictive": False}}); self.assertEqual(s, 200, a)
        self.assertTrue(a["released"])
        s, d2, _ = self.ask(options=["phantom"]); s, a2, _ = self.decide(d2["request_id"], hold=True); self.assertEqual(s, 200); self.assertFalse(a2["released"])


class CustomerMail(Opt):
    def approved_mail(self, **setup):
        s, d, body = self.ask(); s, a, _ = self.decide(d["request_id"], setup={"engine": "engine", "features": {"live": False, "predictive": False, "teach": False}, "limits": {"week": 3, "month": 12, "year": 120},
                                                                              "trial_days": 14, "price_cents": 4900, "price_period": "month", "currency": "eur", "pay_note": "Pay by transfer, ref 123", **setup})
        self.assertEqual(s, 200, a); m = [x for x in self.outbox() if x["to"] == body["email"]]; self.assertEqual(len(m), 1); return m[0]["body"], a["code"]

    def test_a_short_list_of_functions_is_named_and_a_long_one_is_summed_up(self):
        few = {"features": {k: False for k in config.FEATURE_KEYS if k not in ("analysis", "stage", "teach", "phantom")}}
        text, _ = self.approved_mail(**few)
        self.assertIn("Functions: New analysis, Stage chart and Profiles.", text); self.assertNotIn("all except", text)
        text, _ = self.approved_mail(features={"live": False})
        self.assertIn("Functions: all except Live (Radar, live sources).", text)

    def test_the_mail_reads_exactly_like_the_contract_with_a_link(self):
        old = config.APP_LINK; config.APP_LINK = "https://www.example.com/hermit/"
        try: text, code = self.approved_mail()
        finally: config.APP_LINK = old
        text = re.sub(r"Hello Eva Test,\n\nYour access to Felixa Hermit for Opt Ltd \d+ is approved", "Hello Eva Test,\n\nYour access to Felixa Hermit for ORG is approved", text)
        trial = re.search(r"Trial until \d{4}-\d\d-\d\d\.", text).group(0)
        self.assertEqual(text, f"""Hello Eva Test,

Your access to Felixa Hermit for ORG is approved.
Your code: {code}
It is valid for 14 days.
Open the app: https://www.example.com/hermit/
Then choose "I have a code" and enter it.

Functions: all except Live (Radar, live sources), Predictive forecast.
Analyses per 7 / 30 / 365 days: 3 / 12 / 120.
{trial}
Price: 49.00 EUR per month.

If anything does not work, reply to this e-mail.

Best regards,
The Felixa Health team
""")

    def test_no_heading_no_reader_no_internal_note_in_any_customer_mail(self):
        for eng in config.ENGINE_KEYS:
            text, _ = self.approved_mail(engine=eng)
            low = text.lower()
            for w in ("what was set up", "reader", "invoiced", "claude", "engine", "ollama", "pay by transfer", "sharing chats"): self.assertNotIn(w, low, (eng, w))

    def test_the_mail_has_no_price_line_when_there_is_no_price(self):
        text, _ = self.approved_mail(price_cents=0, price_period=None); self.assertNotIn("Price:", text); self.assertNotIn("invoiced", text.lower())

    def test_one_time_price_reads_one_time(self):
        text, _ = self.approved_mail(price_period="once"); self.assertIn("Price: 49.00 EUR one time.", text)

    def test_the_public_config_note_holds_no_internal_sentence(self):
        s, d, _ = self.call("GET", "/api/license/config", headers={"Origin": ORIGIN}); self.assertEqual(s, 200)
        self.assertNotIn("invoiced", d["terms_note"].lower()); self.assertTrue(d["terms_note"])

    def test_a_confirmed_held_request_gets_the_same_mail(self):
        s, d, body = self.ask(); s, a, _ = self.decide(d["request_id"], hold=True); self.assertEqual(s, 200)
        s, c, _ = self.call("POST", "/api/license/admin/setup/confirm", {"org_id": a["org_id"], "setup": {"features": {"live": False}}}, headers=self.owner()); self.assertEqual(s, 200, c)
        t = [x for x in self.outbox() if x["to"] == body["email"]][0]["body"]
        self.assertIn("Functions: all except Live (Radar, live sources).", t); self.assertNotIn("What was set up", t); self.assertNotIn("Reader", t)


class Notify(Opt):
    """Notify me is the newsletter sign-up, with a confirm link: not an access request, so no request row, no code and no price list."""
    def join(self, **b): return self.call("POST", "/api/license/notify", b, headers={"Origin": ORIGIN})
    def mails(self, to, kind):
        import mailout
        return [m["body"] for m in mailout.list_outbox() if m["to"] == to and m["kind"] == kind]
    def link(self, to, kind, route): return re.search(route + r"\?t=([A-Za-z0-9_-]+)", self.mails(to, kind)[0]).group(1)
    def page(self, route, tok):
        c = http.client.HTTPConnection("127.0.0.1", self.port); c.request("GET", f"/api/license/newsletter/{route}?t={tok}"); r = c.getresponse()
        self.assertEqual(r.status, 200); self.assertTrue(r.getheader("Content-Type").startswith("text/html")); return r.read().decode()
    def list_(self): return self.call("GET", "/api/license/admin/newsletter", headers=self.owner())[1]
    def emails(self): return [x["email"] for x in self.list_()["subscribers"]]

    def test_an_address_is_on_the_list_only_after_its_confirm_link_is_opened(self):
        before = len(self.rows()); to = f"reader{time.time_ns()}@example.com"
        s, d, _ = self.join(email=to.upper(), topic="Tell me when a paper is out."); self.assertEqual((s, d), (200, {"ok": True}))
        self.assertEqual(self.join(email=to)[0], 200)
        self.assertEqual(len(self.mails(to, "newsletter_confirm")), 1, "a second try the same day must not send another mail")
        self.assertEqual(self.mails(to, "newsletter_welcome"), []); self.assertNotIn(to, self.emails())
        self.assertEqual([m for m in self.mails("master@example.com", "license_notify")], [], "the master hears of it when the address confirms")
        self.assertIn("confirmed", self.page("confirm", self.link(to, "newsletter_confirm", "newsletter/confirm")).lower().replace("subscribed", "confirmed"))
        self.assertIn(to, self.emails()); self.assertEqual(len(self.mails(to, "newsletter_welcome")), 1)
        self.assertTrue([b for b in self.mails("master@example.com", "license_notify") if to in b], "the master is told once the address confirms")
        self.page("confirm", self.link(to, "newsletter_confirm", "newsletter/confirm")); self.assertEqual(len(self.mails(to, "newsletter_welcome")), 1, "opening the link twice sends one welcome")
        self.assertEqual(self.join(email=to)[0], 200); self.assertEqual(len(self.mails(to, "newsletter_confirm")), 1)
        self.assertEqual(len(self.rows()), before)

    def test_a_pending_address_gets_the_confirm_mail_again_after_a_day(self):
        to = f"late{time.time_ns()}@example.com"; self.join(email=to)
        with L._db() as c: c.execute("UPDATE lic_newsletter SET ts=ts-90000 WHERE email=?", (to,))
        self.join(email=to); self.assertEqual(len(self.mails(to, "newsletter_confirm")), 2)

    def test_the_unsubscribe_link_leaves_the_list_and_joining_again_asks_for_a_new_confirmation(self):
        to = f"leave{time.time_ns()}@example.com"; self.join(email=to); self.page("confirm", self.link(to, "newsletter_confirm", "newsletter/confirm"))
        tok = self.link(to, "newsletter_welcome", "newsletter/unsubscribe")
        self.assertIn("unsubscribed", self.page("unsubscribe", tok)); self.assertNotIn(to, self.emails())
        self.assertIn("not valid", self.page("unsubscribe", "nonsense-token-123")); self.assertIn("not valid", self.page("confirm", "nonsense-token-123"))
        self.assertIn("not valid", self.page("confirm", tok), "a confirm link does not bring back someone who left")
        self.join(email=to); self.assertEqual(len(self.mails(to, "newsletter_confirm")), 2); self.assertNotIn(to, self.emails())
        self.page("confirm", self.link(to, "newsletter_confirm", "newsletter/confirm")); self.assertIn(to, self.emails())

    def test_master_lists_every_status_and_can_remove_an_address(self):
        a, b = f"sub{time.time_ns()}@example.com", f"wait{time.time_ns()}@example.com"
        self.join(email=a); self.page("confirm", self.link(a, "newsletter_confirm", "newsletter/confirm")); self.join(email=b)
        d = self.list_(); st = {r["email"]: r["status"] for r in d["rows"]}
        self.assertEqual((st[a], st[b]), ("confirmed", "pending")); self.assertIn(a, [x["email"] for x in d["subscribers"]]); self.assertNotIn(b, [x["email"] for x in d["subscribers"]])
        s, d, _ = self.call("POST", "/api/license/admin/newsletter/remove", {"email": a.upper()}, headers=self.owner()); self.assertEqual(s, 200, d)
        self.assertNotIn(a, [r["email"] for r in self.list_()["rows"]])
        self.assertEqual(self.call("POST", "/api/license/admin/newsletter/remove", {"email": a}, headers=self.owner())[0], 404)
        self.assertNotEqual(self.call("POST", "/api/license/admin/newsletter/remove", {"email": b})[0], 200)

    def test_the_subscriptions_page_is_the_owners(self):
        self.assertEqual(self.call("GET", "/subscriptions.html")[0], 302); self.assertEqual(self.call("GET", "/subscriptions.html", headers=self.viewer())[0], 404)
        s, body, r = self.call("GET", "/subscriptions.html", headers=self.owner()); self.assertEqual(s, 200); self.assertIn("Subscriptions", str(body)); self.assertIn("text/html", r.getheader("Content-Type"))
        self.assertEqual(self.call("GET", "/subscriptions.js")[0], 200)

    def test_the_list_is_for_the_owner_only(self):
        self.assertIn(self.call("GET", "/api/license/admin/newsletter")[0], (401, 403))

    def test_a_bad_address_is_refused_and_a_stranger_is_403(self):
        self.assertEqual(self.join(email="nope")[0], 400); self.assertEqual(self.join()[0], 400)
        self.assertEqual(self.call("POST", "/api/license/notify", {"email": "a@example.com"}, headers={"Origin": "https://evil.example.org"})[0], 403)

    def test_it_is_rate_limited(self):
        for i in range(L.NOTIFY_PER_HOUR): self.assertEqual(self.join(email=f"n{i}@example.com")[0], 200)
        self.assertEqual(self.join(email="late@example.com")[0], 429)


if __name__ == "__main__":
    unittest.main()
