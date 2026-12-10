"""Request options and the price list per product (docs/REQUEST_OPTIONS_API.md, docs/PHANTOM_LICENSING.md): each product has its own catalogue and its own prices, a request is checked against its own
product's catalogue, and the approval mail speaks for the right product. Made-up organisations, no network."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_request_options import Opt
from test_license import ORIGIN
import config, licensing as L

PH_KEYS = ["analysis", "upload", "tracks", "highrisk", "pdf"]
PH_SETUP = {"engine": "claude", "features": {"pdf": False}, "limits": {"week": 7, "month": 25, "year": 150}, "trial_days": 14, "price_cents": 2900, "price_period": "month", "currency": "usd", "pay_note": ""}
H_SETUP = {"engine": "engine", "features": {"live": False}, "limits": {"week": 3, "month": 12, "year": 120}, "trial_days": 14, "price_cents": 4900, "price_period": "month", "currency": "usd", "pay_note": ""}


class Product(Opt):
    def pub(self, product=None):
        q = "" if product is None else "?product=" + product
        return self.call("GET", "/api/license/options" + q, headers={"Origin": ORIGIN})

    def adm(self, product=None):
        q = "" if product is None else "?product=" + product
        return self.call("GET", "/api/license/admin/options" + q, headers=self.owner())

    def ask_p(self, product, **kw): return self.ask(product=product, **kw)

    def mail_of(self, body):
        m = [x for x in self.outbox() if x["to"] == body["email"]]; self.assertEqual(len(m), 1, m); return m[0]


class Catalogues(Product):
    def test_each_product_has_its_own_catalogue_and_hermit_is_the_default(self):
        s, d, _ = self.pub("phantom"); self.assertEqual(s, 200); self.assertEqual([i["key"] for i in d["items"]], PH_KEYS)
        self.assertEqual(d["currency"], "USD")
        for it in d["items"]:
            self.assertEqual(set(it), {"key", "label", "description", "kind", "included", "price_cents", "period"}); self.assertTrue(it["included"] and it["kind"] == "function")
        self.assertEqual({i["key"]: i["label"] for i in d["items"]}["pdf"], "PDF reports")
        s, d0, _ = self.pub(); s1, d1, _ = self.pub("hermit"); self.assertEqual(d0, d1)
        self.assertEqual([i["key"] for i in d0["items"]][-1], "phantom"); self.assertEqual([i["kind"] for i in d0["items"]].count("product"), 1)
        self.assertNotIn("teach", [i["key"] for i in d["items"]] + [i["key"] for i in d0["items"]])

    def test_an_unknown_product_is_refused_everywhere(self):
        self.assertEqual(self.pub("nope")[0], 400); self.assertEqual(self.adm("nope")[0], 400)
        s, r, _ = self.save({"product": "nope", "items": {}}); self.assertEqual(s, 400)
        s, r, _ = self.ask_p("nope"); self.assertEqual(s, 400)

    def test_no_word_a_customer_reads_names_a_reader_in_either_catalogue(self):
        for prod in ("hermit", "phantom"):
            txt = " ".join(i["label"] + " " + i["description"] for i in self.pub(prod)[1]["items"]).lower()
            for w in ("claude", "anthropic", "ollama", "engine", "reader", "model"): self.assertNotIn(w, txt, (prod, w))

    def test_phantom_is_not_a_switch_of_a_hermit_organisation(self):
        self.assertNotIn("phantom", config.FEATURE_KEYS); self.assertFalse(hasattr(config, "OFF_BY_DEFAULT"))
        s, d, body = self.ask(options=["escalation", "phantom"]); self.assertEqual(s, 201)
        s, a, _ = self.decide(d["request_id"], setup={"features": {"phantom": True}}); self.assertEqual(s, 400, a)
        s, a, _ = self.decide(d["request_id"], setup={"features": {"live": True}}); self.assertEqual(s, 200, a)
        st = self.call("GET", "/api/license/admin/overview", headers=self.owner())[1]["orgs"]; o = [x for x in st if x["org_id"] == a["org_id"]][0]
        self.assertNotIn("phantom", o["features"]); self.assertEqual(o["product"], "hermit")


class PriceLists(Product):
    def test_prices_are_kept_per_product(self):
        s, d, _ = self.save({"product": "phantom", "currency": "usd", "items": {"pdf": {"price_cents": 900, "period": "month"}}}); self.assertEqual(s, 200, d)
        self.assertEqual(d["product"], "phantom"); self.assertEqual({i["key"]: i["price_cents"] for i in d["items"]}["pdf"], 900)
        pub = {i["key"]: i for i in self.pub("phantom")[1]["items"]}; self.assertEqual((pub["pdf"]["price_cents"], pub["pdf"]["period"], pub["pdf"]["included"]), (900, "month", False))
        h = {i["key"]: i for i in self.pub("hermit")[1]["items"]}; self.assertEqual(sum(1 for i in h.values() if i["price_cents"]), 0)
        self.save({"product": "hermit", "currency": "eur", "items": {"escalation": {"price_cents": 1500, "period": "year"}}})
        self.assertEqual(self.pub("hermit")[1]["currency"], "EUR"); self.assertEqual(self.pub("phantom")[1]["currency"], "USD")
        self.assertEqual({i["key"]: i["price_cents"] for i in self.pub("phantom")[1]["items"]}["pdf"], 900)
        self.save({"product": "hermit", "currency": "usd", "items": {"escalation": {"price_cents": None}}}); self.save({"product": "phantom", "items": {"pdf": {"price_cents": None}}})

    def test_a_key_of_the_other_product_is_refused_and_nothing_is_saved(self):
        s, r, _ = self.save({"product": "phantom", "items": {"escalation": {"price_cents": 100, "period": "month"}}}); self.assertEqual(s, 400); self.assertIn("escalation", r["error"])
        s, r, _ = self.save({"product": "phantom", "items": {"vibecheck": {"price_cents": 100, "period": "month"}}}); self.assertEqual(s, 400)        # the dropdown under Felixa Phantom belongs to the Hermit form
        s, r, _ = self.save({"product": "hermit", "items": {"pdf": {"price_cents": 100, "period": "month"}}}); self.assertEqual(s, 400)
        self.assertTrue(all(i["price_cents"] is None for i in self.adm("phantom")[1]["items"]))
        s, r, _ = self.save({"product": "phantom", "items": {"analysis": {"price_cents": 100, "period": "month"}}}); self.assertEqual(s, 400)

    def test_the_admin_list_names_the_product_and_shows_hidden_items(self):
        self.save({"product": "phantom", "items": {"tracks": {"offered": False}}})
        a = self.adm("phantom")[1]; self.assertEqual(a["product"], "phantom"); self.assertFalse({i["key"]: i for i in a["items"]}["tracks"]["offered"])
        self.assertNotIn("tracks", [i["key"] for i in self.pub("phantom")[1]["items"]])
        self.save({"product": "phantom", "items": {"tracks": {"offered": True}}})
        self.assertEqual(self.adm()[1]["product"], "hermit")

    def test_only_the_owner_may_save_a_price_list(self):
        self.assertEqual(self.call("POST", "/api/license/admin/options", {"product": "phantom", "items": {}})[0], 401)
        self.assertEqual(self.call("GET", "/api/license/admin/options?product=phantom")[0], 401)


class Requests(Product):
    def test_options_are_checked_against_the_catalogue_of_the_requests_product(self):
        for prod, good, bad in (("phantom", ["pdf", "tracks"], ["escalation"]), ("hermit", ["escalation", "phantom"], ["pdf"])):
            s, d, body = self.ask_p(prod, options=good); self.assertEqual(s, 201, d); self.assertEqual(self.rows()[d["request_id"]]["options"], good)
            s, d, _ = self.ask_p(prod, options=bad); self.assertEqual(s, 400, (prod, bad)); self.assertIn("options", d["error"])
        self.assertEqual(self.ask_p("phantom", options=["phantom"])[0], 400)       # the Hermit product row is not a Phantom option
        self.assertEqual(self.ask_p("phantom", options=["analysis"])[0], 201)
        self.assertEqual(self.ask_p("phantom", options=["vibecheck"])[0], 400)       # a part of the Hermit form is not a Phantom option either
        s, d, _ = self.ask_p("phantom", options=["pdf", "pdf"]); self.assertEqual(s, 400)
        s, d, _ = self.ask_p("phantom", options=["teach"]); self.assertEqual(s, 400)

    def test_a_hidden_option_cannot_be_asked_for_in_its_own_product_only(self):
        self.save({"product": "phantom", "items": {"pdf": {"offered": False}}})
        try:
            self.assertEqual(self.ask_p("phantom", options=["pdf"])[0], 400); self.assertEqual(self.ask_p("hermit", options=["escalation"])[0], 201)
        finally: self.save({"product": "phantom", "items": {"pdf": {"offered": True}}})

    def test_the_owner_list_shows_product_options_and_the_hint_from_that_products_list(self):
        self.save({"product": "phantom", "currency": "usd", "items": {"pdf": {"price_cents": 900, "period": "month"}, "tracks": {"price_cents": 400, "period": "month"}}})
        self.save({"product": "hermit", "currency": "usd", "items": {"escalation": {"price_cents": 1500, "period": "month"}}})
        try:
            s, d, body = self.ask_p("phantom", options=["pdf", "tracks"]); r = self.rows()[d["request_id"]]
            self.assertEqual((r["product"], r["options"], r["price_hint_cents"], r["price_hint_currency"], r["price_hint_period"]), ("phantom", ["pdf", "tracks"], 1300, "USD", "month"))
            s, d, body = self.ask_p("hermit", options=["escalation", "phantom"]); r = self.rows()[d["request_id"]]
            self.assertEqual((r["product"], r["options"], r["price_hint_cents"]), ("hermit", ["escalation", "phantom"], 1500))
            ev = [m for m in self.outbox() if m["to"] == "master@example.com" and body["org_name"] in m["subject"]]
            self.assertTrue(ev and ev[-1]["subject"].startswith("Hermit access request"), ev); self.assertIn("Asked for: FEM, Felixa Phantom", ev[-1]["body"])
        finally:
            self.save({"product": "phantom", "items": {"pdf": {"price_cents": None}, "tracks": {"price_cents": None}}}); self.save({"product": "hermit", "items": {"escalation": {"price_cents": None}}})

    def test_the_notice_to_the_owner_names_the_phantom_choice_and_product(self):
        s, d, body = self.ask_p("phantom", options=["pdf"])
        m = [x for x in self.outbox() if x["to"] == "master@example.com" and body["org_name"] in x["subject"]]
        self.assertTrue(m and m[-1]["subject"].startswith("Phantom access request")); self.assertIn("Asked for: PDF reports", m[-1]["body"])


class Mail(Product):
    def setUp(self):
        super().setUp(); self._old = (config.APP_LINK, config.PHANTOM_APP_LINK)
        self.addCleanup(lambda: setattr(config, "APP_LINK", self._old[0])); self.addCleanup(lambda: setattr(config, "PHANTOM_APP_LINK", self._old[1]))

    def approved(self, product, setup):
        s, d, body = self.ask_p(product); s, a, _ = self.decide(d["request_id"], setup=setup); self.assertEqual(s, 200, a); return self.mail_of(body), a["code"], body

    def test_each_product_mail_speaks_for_its_product_with_its_own_link(self):
        config.APP_LINK, config.PHANTOM_APP_LINK = "https://hermit.example.com/", "https://phantom.example.com/"
        m, code, _ = self.approved("phantom", PH_SETUP)
        self.assertEqual(m["subject"], "Your Felixa Phantom access is approved")
        self.assertIn("Your access to Felixa Phantom for", m["body"]); self.assertIn("Open the app: https://phantom.example.com/\nThen choose \"I have a code\"", m["body"])
        self.assertNotIn("hermit.example.com", m["body"]); self.assertIn("Functions: all except PDF reports.", m["body"])
        m, _, _ = self.approved("phantom", {**PH_SETUP, "features": {"upload": False, "tracks": False}}); self.assertIn("Functions: all except Upload chats, Track graphs.", m["body"])      # the names of the Phantom request form
        m, code, _ = self.approved("hermit", H_SETUP)
        self.assertEqual(m["subject"], "Your Felixa Hermit access is approved"); self.assertIn("Open the app: https://hermit.example.com/", m["body"]); self.assertNotIn("phantom.example.com", m["body"])

    def test_no_link_line_when_the_products_link_is_not_set(self):
        config.APP_LINK, config.PHANTOM_APP_LINK = "https://hermit.example.com/", ""
        m, _, _ = self.approved("phantom", PH_SETUP)
        self.assertIn("Open the app, choose \"I have a code\" and enter it.", m["body"]); self.assertNotIn("http", m["body"])

    def test_a_customer_mail_never_names_a_reader_or_an_internal_note(self):
        for prod, setup in (("phantom", PH_SETUP), ("hermit", H_SETUP)):
            m, code, _ = self.approved(prod, {**setup, "pay_note": "internal: slow payer"})
            t = m["body"].lower()
            for w in ("reader", "claude", "anthropic", "ollama", "engine", "invoiced", "what was set up", "slow payer", "internal"): self.assertNotIn(w, t, (prod, w))
            self.assertTrue(m["body"].endswith("If anything does not work, reply to this e-mail.\n\nBest regards,\nThe Felixa Health team\n"))
            self.assertIn("Price: $29.00 per month.", m["body"]) if prod == "phantom" else self.assertIn("Price: $49.00 per month.", m["body"])

    def test_the_link_settings_only_accept_a_single_http_or_https_address(self):
        for bad in ("javascript:alert(1)", "www.example.com", "https://a b", "https://a\nBcc: x@y"): self.assertEqual(config._link(bad), "")
        self.assertEqual(config._link(" https://www.example.com/phantom/ "), "https://www.example.com/phantom/")

    def test_a_code_of_one_product_does_not_open_the_other(self):
        s, d, body = self.ask_p("phantom"); s, a, _ = self.decide(d["request_id"], setup=PH_SETUP)
        self.assertEqual(self.call("POST", "/api/license/activate", {"code": a["code"], "product": "hermit"})[0], 404)
        s, act, _ = self.call("POST", "/api/license/activate", {"code": a["code"], "product": "phantom"}); self.assertEqual(s, 200); self.assertEqual(act.get("product"), "phantom")
        st = self.status(act["token"]); self.assertEqual(st["product"], "phantom"); self.assertEqual(sorted(st["features"]), sorted(config.PRODUCTS["phantom"]["features"]))


if __name__ == "__main__":
    unittest.main()
