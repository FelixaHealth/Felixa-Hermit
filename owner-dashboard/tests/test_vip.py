"""Felixa VIP (vip.py): the card payment Stripe reports, who may record, the trial that becomes VIP, and adding a person by hand. Made-up people, no network."""
import hashlib, hmac, json, os, sys, unittest, uuid
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_license import Base, DAY
import licensing as L, mailer as customer, store, vip

SECRET = "whsec_test_only"
PAY = "https://buy.stripe.com/test_vip"


class Vip(Base):
    def setUp(self):
        super().setUp()
        self.sent = []
        for p in (mock.patch.object(customer, "enabled", return_value=True), mock.patch.object(customer, "_send", side_effect=self.sent.append),
                  mock.patch.dict(os.environ, {"HERMIT_MAIL_FROM": "hermit@felixa.example", "HERMIT_VIP_PAY_URL": PAY, "HERMIT_STRIPE_WEBHOOK_SECRET": SECRET})):
            p.start(); self.addCleanup(p.stop)

    # ---- helpers
    def email(self):
        return f"{uuid.uuid4().hex[:10]}@example.org"

    def stripe(self, kind, obj, eid=None, secret=SECRET, t=None):
        body = json.dumps({"id": eid or "evt_" + uuid.uuid4().hex, "type": kind, "data": {"object": obj}}).encode()
        t = self.t if t is None else t
        sig = hmac.new(secret.encode(), str(t).encode() + b"." + body, hashlib.sha256).hexdigest()
        return self.call("POST", "/api/stripe/webhook", raw=body, headers={"Stripe-Signature": f"t={t},v1={sig}"})[:2]

    def checkout(self, email, sub=None, ref=None, **kw):
        obj = {"mode": "subscription", "payment_status": "paid", "subscription": sub or "sub_" + uuid.uuid4().hex, "client_reference_id": ref, "customer_details": {"email": email, "name": "Vera Example"}, **kw}
        status, out = self.stripe("checkout.session.completed", obj)
        self.assertEqual(status, 200, out)
        return obj["subscription"]

    def of(self, email):
        with L._db() as c:
            return [dict(r) for r in c.execute("SELECT l.*, o.plan AS org_plan, o.status AS org_status FROM licenses l JOIN orgs o ON o.id=l.org_id WHERE l.contact_email=?", (email,)).fetchall()]

    def mail_to(self, email):
        """Oldest first."""
        return [m for m in self.outbox() if m["to"] == email][::-1]

    def code_in(self, mail):
        import re
        return re.search(r"Your code: ([\w-]{12,14})", mail["body"]).group(1)

    def trial(self):
        email = self.email()
        d = self.signup(email=email)
        return d["org_id"], email

    # ---- Stripe
    def test_only_stripes_signature_opens_the_webhook(self):
        email = self.email()
        obj = {"mode": "subscription", "payment_status": "paid", "subscription": "sub_x", "customer_details": {"email": email}}
        self.assertEqual(self.stripe("checkout.session.completed", obj, secret="whsec_wrong")[0], 400)
        self.assertEqual(self.stripe("checkout.session.completed", obj, t=self.t - 3600)[0], 400)
        self.assertEqual(self.call("POST", "/api/stripe/webhook", {"type": "checkout.session.completed"})[0], 400)
        self.assertEqual(self.of(email), [])

    def test_a_payment_makes_the_account_once_and_mails_the_code(self):
        email = self.email()
        obj = {"mode": "subscription", "payment_status": "paid", "subscription": "sub_" + uuid.uuid4().hex, "customer_details": {"email": email.upper(), "name": "Vera Example"}}
        for _ in range(2):
            self.assertEqual(self.stripe("checkout.session.completed", obj, eid="evt_same_" + email)[0], 200)
        (lic,) = self.of(email)
        self.assertEqual((lic["org_plan"], lic["org_status"], lic["limit_month"], lic["price_cents"], lic["currency"]), ("VIP", "Active", 20, 499, "CAD"))
        self.assertGreater(lic["vip_until"], self.t + 30 * DAY)
        (mail,) = self.mail_to(email)
        self.assertIn("Welcome to Felixa VIP", mail["subject"])
        self.assertIn("/vip/?join=1", mail["body"])          # new members go to VIP's own address
        status, out, _ = self.call("POST", "/api/license/activate", {"code": self.code_in(mail)}, headers={"Origin": "http://127.0.0.1:8797"})
        self.assertEqual((status, out["state"], out["first_login"]), (200, "active", email), out)
        plan = L.plan_of(lic["org_id"])
        self.assertEqual((plan["features"]["record"], plan["features"]["analysis"], plan["features"]["live"], plan["brand"], plan["limits"]["month"]), (True, True, False, "vip", 20), plan)

    def test_an_unpaid_checkout_and_another_product_grant_nothing(self):
        email = self.email()
        self.checkout(email, payment_status="unpaid")
        self.checkout(email, mode="payment")
        self.checkout(email, metadata={"felixa": "something-else"})
        self.assertEqual(self.of(email), [])

    def test_the_renewal_adds_a_month_and_a_cancel_lets_it_run_out(self):
        email = self.email()
        sub = self.checkout(email)
        org = self.of(email)[0]["org_id"]
        end = self.t + 70 * DAY
        invoice = {"billing_reason": "subscription_cycle", "customer_email": email, "parent": {"subscription_details": {"subscription": sub}}, "lines": {"data": [{"period": {"end": end}}]}}
        self.assertEqual(self.stripe("invoice.paid", invoice)[0], 200)
        self.assertEqual(self.of(email)[0]["paid_until"], end + vip.GRACE_DAYS * DAY)
        self.assertEqual(self.stripe("customer.subscription.deleted", {"id": sub})[0], 200)
        self.assertEqual(self.of(email)[0]["paid_until"], end + vip.GRACE_DAYS * DAY)
        with L._db() as c:
            lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (org,)).fetchone()
        self.assertEqual(L.compute(lic, end + 10 * DAY), ("locked", "payment_overdue"))
        self.assertEqual(len(self.mail_to(email)), 1)                          # the welcome only

    def test_a_renewal_nobody_bought_here_grants_nothing(self):
        email = self.email()
        invoice = {"billing_reason": "subscription_cycle", "customer_email": email, "parent": {"subscription_details": {"subscription": "sub_unknown"}}, "lines": {"data": []}}
        self.assertEqual(self.stripe("invoice.paid", invoice)[0], 200)
        self.assertEqual(self.of(email), [])

    # ---- who may record
    def test_before_vip_is_on_sale_everyone_keeps_the_microphone(self):
        org, _ = self.trial()
        with mock.patch.dict(os.environ, {"HERMIT_STRIPE_WEBHOOK_SECRET": ""}):
            plan = L.plan_of(org)
            self.assertEqual((plan["features"]["record"], "vip" in plan), (True, False))
            self.assertEqual(self.call("GET", "/api/license/vip")[1]["on_sale"], False)

    def test_a_trial_is_offered_vip_and_a_paid_licence_has_the_microphone(self):
        org, email = self.trial()
        plan = L.plan_of(org)
        self.assertEqual((plan["features"]["record"], plan["brand"], plan["vip"]["price"]), (False, "", "CA$4.99"), plan)
        self.assertIn("client_reference_id=" + org, plan["vip"]["url"])
        with L._db(immediate=True) as c:
            c.execute("UPDATE licenses SET paid_until=? WHERE org_id=?", (self.t + 30 * DAY, org))
        self.assertEqual(L.plan_of(org)["features"]["record"], True)

    def test_vip_bought_on_a_trial_is_an_add_on_and_stays_when_the_trial_ends(self):
        org, email = self.trial()
        self.checkout(email, ref=org)
        (lic,) = self.of(email)
        self.assertEqual((lic["org_plan"], lic["paid_until"]), (lic["org_plan"], None))
        self.assertNotEqual(lic["org_plan"], "VIP")
        plan = L.plan_of(org)
        self.assertEqual((plan["state"], plan["features"]["record"], plan["features"]["live"], plan["brand"]), ("trial", True, True, ""), plan)
        self.assertIn("The microphone is now part", self.mail_to(email)[-1]["body"])
        with L._db(immediate=True) as c:
            c.execute("UPDATE licenses SET trial_ends=? WHERE org_id=?", (self.t - DAY, org))
        self.assertIsNone(store.access(org))                                    # the door does not close in between
        plan = L.plan_of(org)
        self.assertEqual((plan["state"], plan["features"]["record"], plan["features"]["live"], plan["brand"], plan["limits"]["month"]), ("active", True, False, "vip", 20), plan)

    def test_vip_bought_after_the_trial_opens_the_organisation_again(self):
        org, email = self.trial()
        with L._db(immediate=True) as c:
            c.execute("UPDATE licenses SET trial_ends=? WHERE org_id=?", (self.t - DAY, org))
        L.watch_states()
        self.assertIsNotNone(store.access(org))
        self.checkout(email)
        (lic,) = self.of(email)
        self.assertEqual((lic["org_id"], lic["org_plan"], lic["org_status"]), (org, "VIP", "Active"))
        self.assertIsNone(store.access(org))

    def test_vip_does_not_open_decipher_and_gets_no_renewal_reminder(self):
        email = self.email()
        self.checkout(email)
        org = self.of(email)[0]["org_id"]
        with L._db(immediate=True) as c:
            c.execute("UPDATE licenses SET paid_until=?, vip_until=? WHERE org_id=?", (self.t + 2 * DAY, self.t + 2 * DAY, org))
        n = len(self.mail_to(email))
        L.send_trial_reminders()
        self.assertEqual(len(self.mail_to(email)), n)

    # ---- Master
    def test_a_full_plan_from_the_owner_ends_the_vip_app(self):
        email = self.email()
        self.checkout(email)
        (lic,) = self.of(email)
        self.assertEqual(L.plan_of(lic["org_id"])["brand"], "vip")
        status, out, _ = self.call("POST", "/api/license/admin/set", {"org_id": lic["org_id"], "plan": "days30"}, headers=self.owner())
        self.assertEqual(status, 200, out)
        plan = L.plan_of(lic["org_id"])
        self.assertEqual((plan["brand"], plan["state"], plan["features"]["record"]), ("", "active", True))
        self.assertTrue(plan["features"]["live"] and plan["features"]["chat"])
        self.assertNotEqual(plan["limits"]["month"], 20)

    def test_the_owner_adds_and_extends_a_person_by_hand(self):
        email = self.email()
        head = self.owner()
        add = lambda **kw: self.call("POST", "/api/license/admin/vip", {"email": email, **kw}, headers=head)[:2]
        status, out = add(name="Hand Added")
        self.assertEqual(status, 200, out)
        first = out["until"]
        status, out = add(days=31)
        self.assertEqual((status, out["new"]), (200, False), out)
        self.assertGreaterEqual(out["until"], first + 31 * DAY)
        self.assertEqual(add(days=0)[0], 400)
        self.assertEqual(self.call("POST", "/api/license/admin/vip", {"email": "not an address"}, headers=head)[0], 400)
        listed = self.call("GET", "/api/license/admin/vip", headers=head)[1]
        self.assertEqual((listed["on_sale"], [p["on"] for p in listed["people"] if p["email"] == email]), (True, [True]))
        self.assertEqual(self.call("GET", "/api/license/admin/vip", headers=self.viewer())[0], 403)
        self.assertEqual(self.call("GET", "/api/license/admin/vip")[0], 401)

    def test_the_website_button_goes_to_stripe_only_when_on_sale(self):
        status, _, r = self.call("GET", "/api/stripe/vip")
        self.assertEqual((status, r.getheader("Location")), (302, PAY))
        with mock.patch.dict(os.environ, {"HERMIT_VIP_PAY_URL": ""}):
            status, _, r = self.call("GET", "/api/stripe/vip")
            self.assertEqual(status, 302)
            self.assertNotIn("stripe", r.getheader("Location"))


if __name__ == "__main__":
    unittest.main()
