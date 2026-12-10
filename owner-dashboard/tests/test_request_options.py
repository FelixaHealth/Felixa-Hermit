"""The request form options, the price list and what a customer never reads (docs/REQUEST_OPTIONS_API.md). Made-up organisations, no network."""
import json, os, re, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_license import Base, ORIGIN
import config, licensing as L, mailer

FUNCS = [k for k, _, _, kind in L.CATALOG if kind == "function"]
PARTS = ["communityhealth", "vibecheck", "badges", "alerts"]                          # the dropdown under Felixa Phantom
PRICED = {"currency": "eur", "items": {"escalation": {"price_cents": 1500, "period": "month"}, "phantom": {"price_cents": 4900, "period": "year"}}}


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
        keys = [i["key"] for i in d["items"]]; self.assertEqual(keys, FUNCS + ["phantom"]); self.assertNotIn("teach", keys); self.assertEqual(len(keys), 8)
        for i in d["items"]:
            self.assertEqual(set(i), {"key", "label", "description", "kind", "included", "price_cents", "period"} | ({"parts"} if i["key"] == "phantom" else set()), i)
            self.assertTrue(i["included"]); self.assertIsNone(i["price_cents"]); self.assertIsNone(i["period"]); self.assertTrue(i["label"] and i["description"])
        self.assertEqual([i["kind"] for i in d["items"]].count("product"), 1); self.assertEqual(d["items"][-1]["label"], "Felixa Phantom")
        self.assertEqual([i["label"] for i in d["items"]], ["FEM", "TEM", "DEM", "Tension", "Predictive", "Insights and Recommendations", "Deciphier", "Felixa Phantom"])
        by = {i["key"]: i for i in d["items"]}
        self.assertEqual(by["decipher"]["description"], "Mac app for downloading Messages.")
        self.assertEqual(by["phantom"]["description"], "Felixa Phantom monitors your community to keep people safe online.")
        self.assertEqual(r.getheader("Access-Control-Allow-Origin"), ORIGIN)

    def test_the_old_rows_are_off_the_form(self):
        keys = [i["key"] for i in self.catalog()[1]["items"]]
        for gone in ("analysis", "upload", "live", "stage", "patternmap", "chat"): self.assertNotIn(gone, keys, gone)
        labels = " ".join(i["label"] for i in self.catalog()[1]["items"])
        for gone in ("New analysis", "Upload chats", "Live (Radar", "Stage chart", "Pattern Map", "Felixa Chat"): self.assertNotIn(gone, labels, gone)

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
        s, d, _ = self.save(PRICED); self.assertEqual(s, 200, d); self.assertEqual(d["currency"], "EUR")
        pub = {i["key"]: i for i in self.catalog()[1]["items"]}
        self.assertEqual((pub["escalation"]["included"], pub["escalation"]["price_cents"], pub["escalation"]["period"]), (False, 1500, "month"))
        self.assertEqual((pub["phantom"]["price_cents"], pub["phantom"]["period"]), (4900, "year"))
        self.assertEqual((pub["tension"]["included"], pub["tension"]["price_cents"]), (True, None))
        self.assertEqual(self.catalog()[1]["currency"], "EUR")

    def test_a_price_of_zero_or_null_reads_included_and_clears_the_period(self):
        self.save(PRICED); self.assertEqual(self.save({"items": {"escalation": {"price_cents": 0}}})[0], 200)
        fem = {i["key"]: i for i in self.catalog()[1]["items"]}["escalation"]; self.assertEqual((fem["included"], fem["price_cents"], fem["period"]), (True, None, None))
        self.save({"items": {"phantom": {"price_cents": None}}}); ph = {i["key"]: i for i in self.catalog()[1]["items"]}["phantom"]; self.assertEqual((ph["included"], ph["period"]), (True, None))

    def test_items_left_out_keep_their_value_and_a_price_alone_keeps_the_period(self):
        self.save(PRICED); self.save({"items": {"escalation": {"price_cents": 2000}}})
        a = {i["key"]: i for i in self.catalog(public=False)[1]["items"]}; self.assertEqual((a["escalation"]["price_cents"], a["escalation"]["period"]), (2000, "month")); self.assertEqual(a["phantom"]["price_cents"], 4900)

    def test_offered_false_hides_an_option_from_the_public_list_only(self):
        self.save({"items": {"toxic": {"offered": False}}})
        self.assertNotIn("toxic", [i["key"] for i in self.catalog()[1]["items"]])
        a = {i["key"]: i for i in self.catalog(public=False)[1]["items"]}; self.assertIn("toxic", a); self.assertFalse(a["toxic"]["offered"]); self.assertEqual(len(a), 12)      # 7 functions, Felixa Phantom and its 4 parts
        self.assertEqual(self.ask(options=["toxic"])[0], 400)

    def test_bad_input_is_400_and_nothing_is_saved(self):
        self.save(PRICED)
        for bad in [{"items": {"nope": {"price_cents": 1, "period": "month"}}}, {"items": {"escalation": {"price_cents": -1, "period": "month"}}}, {"items": {"escalation": {"price_cents": True, "period": "month"}}},
                    {"items": {"escalation": {"price_cents": 1.5, "period": "month"}}}, {"items": {"escalation": {"price_cents": "9", "period": "month"}}}, {"items": {"escalation": {"price_cents": 10**9, "period": "month"}}},
                    {"items": {"escalation": {"price_cents": 100, "period": "week"}}}, {"items": {"tension": {"price_cents": 100}}}, {"items": {"escalation": {"offered": "yes"}}},
                    {"items": {"escalation": {"colour": "red"}}}, {"items": {"escalation": 5}}, {"items": []}, {"currency": "EURO"}, {"currency": 5}, {"extra": 1}, [],
                    {"items": {"analysis": {"price_cents": 100, "period": "month"}}}, {"items": {"analysis": {"offered": False}}},
                    {"items": {"live": {"price_cents": 100, "period": "month"}}}, {"items": {"upload": {"offered": False}}},          # left the form: nothing to price
                    {"items": {"vibecheck": {"price_cents": 100}}}, {"items": {"vibecheck": {"offered": "no"}}},
                    {"currency": "USD", "items": {"escalation": {"price_cents": 9, "period": "month"}, "nope": {}}}]:
            self.assertEqual(self.save(bad)[0], 400, bad)
        a = self.catalog(public=False)[1]; self.assertEqual(a["currency"], "EUR"); self.assertEqual({i["key"]: i["price_cents"] for i in a["items"]}["escalation"], 1500)

    def test_new_analysis_is_off_the_hermit_form_and_stays_on_the_phantom_form(self):
        self.assertNotIn("analysis", [i["key"] for i in self.catalog()[1]["items"]])
        ph = self.call("GET", "/api/license/options?product=phantom", headers={"Origin": ORIGIN})[1]
        a = {i["key"]: i for i in ph["items"]}["analysis"]; self.assertTrue(a["included"]); self.assertEqual(a["label"], "New analysis")

    def test_owner_only_and_csrf_and_audit(self):
        for m, p in (("GET", "/api/license/admin/options"), ("POST", "/api/license/admin/options")):
            body = {"items": {}} if m == "POST" else None
            self.assertEqual(self.call(m, p, body)[0], 401)
            self.assertEqual(self.call(m, p, body, headers=self.viewer())[0], 403)
        self.assertEqual(self.call("POST", "/api/license/admin/options", PRICED, headers={**self.owner(), "Origin": "https://evil.example.org"})[0], 403)
        self.assertEqual({i["key"]: i["price_cents"] for i in self.catalog(public=False)[1]["items"]}["escalation"], None)
        self.assertEqual(self.save(PRICED)[0], 200)
        import store
        with store.db() as c: rows = [dict(r) for r in c.execute("SELECT * FROM audit WHERE action='lic.options'").fetchall()]
        self.assertTrue(rows and "escalation" in rows[-1]["target"] and "phantom" in rows[-1]["target"], rows)


class RequestOptions(Opt):
    def test_a_request_with_options_is_stored_and_listed(self):
        s, d, body = self.ask(options=["escalation", "predictive", "phantom"]); self.assertEqual(s, 201, d)
        self.assertEqual(self.rows()[d["request_id"]]["options"], ["escalation", "predictive", "phantom"])

    def test_without_options_nothing_changes(self):
        s, d, _ = self.ask(); self.assertEqual(s, 201); self.assertEqual(self.rows()[d["request_id"]]["options"], [])
        s, d, _ = self.ask(options=[]); self.assertEqual(s, 201); self.assertEqual(self.rows()[d["request_id"]]["options"], [])
        s, d, _ = self.ask(options=None); self.assertEqual(s, 201)

    def test_analysis_and_the_rows_that_left_the_form_are_ignored(self):
        s, d, _ = self.ask(options=["analysis", "escalation"]); self.assertEqual(s, 201); self.assertEqual(self.rows()[d["request_id"]]["options"], ["escalation"])
        # a form that was open before the short list may still send the old rows: they are dropped, the rest of the request goes through
        s, d, _ = self.ask(options=["upload", "live", "stage", "escalation", "patternmap", "chat", "analysis", "toxic"]); self.assertEqual(s, 201, d)
        self.assertEqual(self.rows()[d["request_id"]]["options"], ["escalation", "toxic"])
        s, d, _ = self.ask(options=["live"]); self.assertEqual(s, 201); self.assertEqual(self.rows()[d["request_id"]]["options"], [])

    def test_bad_options_are_400_and_store_nothing(self):
        before = len(self.rows())
        for bad in ["escalation", {"escalation": True}, ["nope"], ["escalation", "escalation"], ["live", "live"], ["vibecheck", "vibecheck"], [1], [["escalation"]], ["teach"], [f"x{i}" for i in range(21)], FUNCS + ["phantom", "escalation"], 7]:
            self.assertEqual(self.ask(options=bad)[0], 400, bad)
        self.assertEqual(len(self.rows()), before)

    def test_every_offered_option_at_once_is_fine(self):
        s, d, _ = self.ask(options=FUNCS + ["phantom"]); self.assertEqual(s, 201); self.assertEqual(self.rows()[d["request_id"]]["options"], FUNCS + ["phantom"])
        s, d, _ = self.ask(options=FUNCS + ["phantom"] + PARTS); self.assertEqual(s, 201); self.assertEqual(self.rows()[d["request_id"]]["options"], FUNCS + ["phantom"] + PARTS)

    def test_price_hint_sums_only_the_priced_choices(self):
        s, d, _ = self.ask(options=["escalation", "toxic"]); r = self.rows()[d["request_id"]]
        self.assertIsNone(r["price_hint_cents"]); self.assertNotIn("price_hint_note", r)
        self.save({"currency": "EUR", "items": {"escalation": {"price_cents": 1500, "period": "month"}, "toxic": {"price_cents": 500, "period": "month"}, "phantom": {"price_cents": 4900, "period": "year"}}})
        r = self.rows()[d["request_id"]]; self.assertEqual((r["price_hint_cents"], r["price_hint_currency"], r["price_hint_period"]), (2000, "EUR", "month")); self.assertNotIn("price_hint_note", r)
        s, d2, _ = self.ask(options=["escalation", "phantom"]); r = self.rows()[d2["request_id"]]
        self.assertEqual((r["price_hint_cents"], r["price_hint_period"], r["price_hint_note"]), (6400, None, "mixed periods"))
        s, d3, _ = self.ask(options=["tension"]); self.assertIsNone(self.rows()[d3["request_id"]]["price_hint_cents"])

    def test_the_owner_notice_lists_what_was_asked_for_and_the_total(self):
        self.save(PRICED)
        s, d, body = self.ask(options=["escalation", "phantom"], note="We are a Discord")
        m = [x for x in self.outbox() if x["to"] == "master@example.com" and "access request" in x["subject"] and body["org_name"] in x["subject"]]
        self.assertEqual(len(m), 1); t = m[0]["body"]
        self.assertIn("Asked for: FEM, Felixa Phantom", t); self.assertIn("mixed periods", t); self.assertIn("Note: We are a Discord", t)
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
            self.assertEqual(self.ask(options=["escalation"])[0], 201)
        finally:
            with L._db() as c:
                c.execute("DROP TABLE lic_requests"); c.execute("ALTER TABLE lic_requests_new RENAME TO lic_requests")
            L._READY.discard(config.DB_PATH)

    def test_deciding_still_works_and_the_owner_stays_the_authority(self):
        s, d, body = self.ask(options=["escalation"])
        s, a, _ = self.decide(d["request_id"], setup={"features": {"escalation": False, "predictive": False}}); self.assertEqual(s, 200, a)
        self.assertTrue(a["released"])
        s, d2, _ = self.ask(options=["phantom"]); s, a2, _ = self.decide(d2["request_id"], hold=True); self.assertEqual(s, 200); self.assertFalse(a2["released"])


class PhantomParts(Opt):
    """The dropdown under Felixa Phantom on the Hermit form: Community health, Vibe check, Badges and Alerts. A part is a note for the owner (what the customer wants from Phantom), not a switch."""
    def public(self): return {i["key"]: i for i in self.catalog()[1]["items"]}

    def test_the_parts_sit_inside_the_phantom_row_and_nowhere_else(self):
        d = self.catalog()[1]; top = [i["key"] for i in d["items"]]
        for k in PARTS: self.assertNotIn(k, top, k)
        self.assertEqual([k for k, i in self.public().items() if "parts" in i], ["phantom"])
        parts = self.public()["phantom"]["parts"]
        self.assertEqual([p["key"] for p in parts], PARTS); self.assertEqual([p["label"] for p in parts], ["Community health", "Vibe check", "Badges", "Alerts"])
        for p in parts:
            self.assertEqual(set(p), {"key", "label", "description", "kind", "included", "price_cents", "period"}, p)
            self.assertEqual((p["kind"], p["description"], p["included"], p["price_cents"], p["period"]), ("part", "", True, None, None))
            self.assertTrue(re.fullmatch(r"[a-z]{2,20}", p["key"]))        # what the forms accept as a key
        ph = self.call("GET", "/api/license/options?product=phantom", headers={"Origin": ORIGIN})[1]["items"]; self.assertFalse(any("parts" in i for i in ph))      # Phantom's own request page has no dropdown

    def test_asking_for_a_part_asks_for_felixa_phantom_too(self):
        for asked, stored in ((["vibecheck"], ["vibecheck", "phantom"]), (["alerts", "badges", "phantom"], ["alerts", "badges", "phantom"]),
                              (["escalation", "communityhealth"], ["escalation", "communityhealth", "phantom"]), (["phantom"], ["phantom"]),
                              (["phantom", "vibecheck", "alerts"], ["phantom", "vibecheck", "alerts"]), (PARTS, PARTS + ["phantom"])):
            s, d, _ = self.ask(options=asked); self.assertEqual(s, 201, (asked, d)); self.assertEqual(self.rows()[d["request_id"]]["options"], stored, asked)

    def test_the_parts_leave_the_form_with_felixa_phantom(self):
        self.assertEqual(self.save({"items": {"phantom": {"offered": False}}})[0], 200)
        pub = self.public(); self.assertNotIn("phantom", pub); self.assertTrue(all(k not in pub for k in PARTS)); self.assertFalse(any("parts" in i for i in pub.values()))
        for asked in (["vibecheck"], ["phantom"], ["phantom", "alerts"]): self.assertEqual(self.ask(options=asked)[0], 400, asked)
        a = {i["key"]: i for i in self.catalog(public=False)[1]["items"]}
        self.assertEqual([(k, a[k]["offered"], a[k]["parent"]) for k in PARTS], [(k, True, "phantom") for k in PARTS])      # the owner still sees each part with its own setting
        self.assertIsNone(a["phantom"]["parent"]); self.assertIsNone(a["escalation"]["parent"])
        self.assertEqual(self.save({"items": {"phantom": {"offered": True}}})[0], 200)
        self.assertEqual([p["key"] for p in self.public()["phantom"]["parts"]], PARTS)

    def test_one_part_can_be_hidden_and_a_part_can_be_priced(self):
        self.assertEqual(self.save({"items": {"badges": {"offered": False}, "vibecheck": {"price_cents": 300, "period": "month"}}})[0], 200)
        parts = {p["key"]: p for p in self.public()["phantom"]["parts"]}; self.assertEqual(list(parts), ["communityhealth", "vibecheck", "alerts"])
        self.assertEqual((parts["vibecheck"]["included"], parts["vibecheck"]["price_cents"], parts["vibecheck"]["period"]), (False, 300, "month"))
        self.assertEqual(self.ask(options=["badges"])[0], 400); self.assertEqual(self.ask(options=["vibecheck", "alerts"])[0], 201)
        self.assertEqual(self.save({"items": {"vibecheck": {"price_cents": None}}})[0], 200)
        self.assertEqual({p["key"]: p["included"] for p in self.public()["phantom"]["parts"]}["vibecheck"], True)

    def test_the_owner_reads_the_parts_with_their_product_and_the_price_list_adds_them_up(self):
        self.save({"currency": "EUR", "items": {"escalation": {"price_cents": 1500, "period": "month"}, "phantom": {"price_cents": 4900, "period": "month"}, "vibecheck": {"price_cents": 300, "period": "month"}}})
        s, d, body = self.ask(options=["escalation", "alerts", "vibecheck"])
        r = self.rows()[d["request_id"]]; self.assertEqual(r["options"], ["escalation", "alerts", "vibecheck", "phantom"])
        self.assertEqual((r["price_hint_cents"], r["price_hint_currency"], r["price_hint_period"]), (6700, "EUR", "month"))      # 15.00 + 49.00 + 3.00
        m = [x for x in self.outbox() if x["to"] == "master@example.com" and "access request" in x["subject"] and body["org_name"] in x["subject"]]; self.assertEqual(len(m), 1)
        self.assertIn("Asked for: FEM, Felixa Phantom (Vibe check, Alerts) (price list total 67.00 EUR per month)", m[0]["body"])      # the parts read in the order of the form, whatever order they were ticked in
        s, d, body = self.ask(options=["phantom"])
        m = [x for x in self.outbox() if x["to"] == "master@example.com" and body["org_name"] in x["subject"]]; self.assertIn("Asked for: Felixa Phantom (price list total 49.00 EUR per month)", m[0]["body"])
        self.assertNotIn("Vibe check", m[0]["body"])

    def test_a_part_is_not_a_switch_of_the_organisation(self):
        for k in PARTS: self.assertNotIn(k, config.FEATURE_KEYS)
        s, d, _ = self.ask(options=["vibecheck"]); self.assertEqual(s, 201)
        s, a, _ = self.decide(d["request_id"], setup={"features": {"vibecheck": True}}); self.assertEqual(s, 400, a)
        s, a, _ = self.decide(d["request_id"]); self.assertEqual(s, 200, a)

    def test_requests_from_before_the_short_list_keep_the_names_they_asked_for(self):
        s, d, _ = self.ask(options=["toxic"]); rid = d["request_id"]
        with L._db() as c: c.execute("UPDATE lic_requests SET options=? WHERE id=?", (json.dumps(["live", "upload", "analysis", "toxic", "nope", "chat"]), rid))
        self.assertEqual(self.rows()[rid]["options"], ["live", "upload", "analysis", "toxic", "chat"])      # shown as they were asked for; a key nobody knows is left out
        self.assertIsNone(self.rows()[rid]["price_hint_cents"])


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

Functions: all except Live (Radar, live sources), Predictive.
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


if __name__ == "__main__":
    unittest.main()
