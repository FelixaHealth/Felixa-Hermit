"""The mails about access: the one-tap button of a reminder, what the owner does with the request, and the word the customer gets each time. Made-up organisations, mail kept in a list."""
import os, re, sys, unittest, uuid
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_license import Base, DAY, ORIGIN
import config, licensing as L, mailer as customer


class Mails(Base):
    def setUp(self):
        super().setUp()
        self.sent = []
        for p in (mock.patch.object(customer, "enabled", return_value=True), mock.patch.object(customer, "_send", side_effect=self.sent.append),
                  mock.patch.dict(os.environ, {"HERMIT_MAIL_FROM": "hermit@felixa.example"}), mock.patch.object(config, "PHANTOM_MAIL_FROM", "phantom@felixa.example")):
            p.start(); self.addCleanup(p.stop)

    def org(self, trial=None, paid=None, product="phantom", period=None):
        email = f"{uuid.uuid4().hex[:8]}@example.org"
        with L._db(immediate=True) as c:
            org_id = L._new_org(c, "Clinic " + uuid.uuid4().hex[:6], "EU", "Main", email, "Ana", product=product)
            at = lambda d: None if d is None else L._now() + int(d * DAY)
            c.execute("UPDATE licenses SET trial_ends=?, paid_until=?, price_period=? WHERE org_id=?", (at(trial), at(paid), period, org_id))
        return org_id, email

    def lic(self, org_id):
        with L._db() as c:
            return dict(c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone())

    def mails(self, email):
        return [m for m in self.sent if m["To"] == email]

    def remind(self, now=None):
        return L.send_trial_reminders(now)

    def token(self, mail):
        return re.search(r"/renew\.html\?a=\w+&t=([\w-]+)", mail.get_body(("plain",)).get_content()).group(1)

    def tap(self, token):
        return self.call("POST", "/api/license/renew", {"t": token}, headers={"Origin": ORIGIN})[:2]

    def decide(self, rid, **kw):
        return self.call("POST", "/api/license/admin/requests/decide", {"request_id": rid, **kw}, headers=self.owner())[:2]

    def waiting(self, org_id):
        rows = self.call("GET", "/api/license/admin/requests", headers=self.owner())[1]["requests"]
        return [r for r in rows if r["renew_org"] == org_id]

    def test_one_tap_sends_the_request_once_and_the_owner_answer_is_mailed(self):
        org, email = self.org(trial=-1)
        self.remind()
        first = self.mails(email)[-1]
        self.assertIn("Your trial has ended", first["Subject"])
        self.assertIn("phantom@felixa.example", first["From"])
        html = first.get_body(("html",)).get_content()
        self.assertIn("Request full access", html)
        self.assertEqual(re.findall(r'<img src="[^"]*/([^"/]+)"', html), ["mail-globe.gif"])      # one picture: the globe on top, none at the bottom, no app logo
        self.assertEqual(self.call("GET", "/mail-globe.gif")[0], 200)
        for page in ("/renew.html", "/renew.js", "/renew.css"):
            self.assertEqual(self.call("GET", page)[0], 200, page)
        status, out = self.tap(self.token(first))
        self.assertEqual((status, out["app"]), (201, "phantom"), out)
        self.assertIn("We got your", self.mails(email)[-1]["Subject"])
        self.assertTrue(any("full access request" in m["subject"] for m in self.outbox()), [m["subject"] for m in self.outbox()])
        n = len(self.mails(email))
        status, out = self.tap(self.token(first))
        self.assertEqual((status, out.get("already")), (200, True))
        self.assertEqual((len(self.mails(email)), len(self.waiting(org))), (n, 1))
        rid = self.waiting(org)[0]["id"]
        self.assertEqual(self.decide(rid, decision="approve")[0], 400)                       # how long must be said
        status, out = self.decide(rid, decision="approve", plan="days30")
        self.assertEqual(status, 200, out)
        lic = self.lic(org)
        self.assertEqual((lic["paid_until"], lic["trial_ends"], lic["price_period"]), (out["until"], None, "month"))
        self.assertGreater(out["until"], self.t + 29 * DAY)
        self.assertIn("Access granted", self.mails(email)[-1]["Subject"])
        self.assertEqual(self.decide(rid, decision="approve", plan="days30")[0], 409)

    def test_a_paid_period_is_reminded_before_at_the_end_and_once_more(self):
        _, email = self.org(paid=5, period="month")
        for _ in range(2): self.remind()
        self.assertEqual([str(m["Subject"]).split(":")[0] for m in self.mails(email)], ["Your access ends in 5 days"])
        self.assertIn("Request renewal", self.mails(email)[0].get_body(("html",)).get_content())
        for days in (6, 6.3, 13, 13.3, 30):
            self.remind(L._now() + int(days * DAY))
        self.assertEqual([str(m["Subject"]).split(":")[0] for m in self.mails(email)], ["Your access ends in 5 days", "Your access has ended", "Your access has ended"])

    def test_renewing_early_keeps_the_days_left_and_a_one_time_use_gets_its_caps_back(self):
        org, email = self.org(paid=3, period="once")
        with L._db(immediate=True) as c:
            c.execute("UPDATE licenses SET limit_week=1, limit_month=1, limit_year=1 WHERE org_id=?", (org,))
        self.remind()
        self.assertEqual(self.tap(self.token(self.mails(email)[0]))[0], 201)
        out = self.decide(self.waiting(org)[0]["id"], decision="approve", plan="days60")[1]
        self.assertGreater(out["until"], self.t + 62 * DAY)
        lic = self.lic(org)
        self.assertEqual((lic["limit_week"], lic["limit_month"], lic["limit_year"]), tuple(config.DEFAULT_LIMITS))
        self.assertIn("Access renewed", self.mails(email)[-1]["Subject"])

    def test_no_request_for_a_bad_or_old_link_or_while_plenty_of_time_is_left(self):
        org, email = self.org(paid=2, product="hermit")
        self.remind()
        t = self.token(self.mails(email)[0])
        self.assertIn("hermit@felixa.example", self.mails(email)[0]["From"])
        self.assertEqual(self.tap("x" * 32)[0], 404)
        self.assertEqual(self.tap("")[0], 404)
        self.clock(self.t + (L.LINK_DAYS + 1) * DAY)
        self.assertEqual(self.tap(t)[0], 404)
        self.clock(self.t)
        self.admin_set(org, paid_until=self.t + 40 * DAY)
        status, out = self.tap(t)
        self.assertEqual((status, out.get("current")), (200, True), out)
        self.assertEqual(self.waiting(org), [])

    def test_owner_changes_tell_the_customer_only_when_access_changes(self):
        org, email = self.org(trial=5)
        self.admin_set(org, limits={"week": 3})
        self.assertEqual(self.mails(email), [])
        self.admin_set(org, suspended=True)
        self.assertIn("Access paused", self.mails(email)[-1]["Subject"])
        self.admin_set(org, suspended=False)
        self.assertIn("Access granted", self.mails(email)[-1]["Subject"])
        self.admin_set(org, extend_trial_days=10)
        self.assertIn("Access renewed", self.mails(email)[-1]["Subject"])

    def test_a_recorded_payment_with_days_answers_the_waiting_request(self):
        org, email = self.org(trial=-1)
        self.remind()
        self.assertEqual(self.tap(self.token(self.mails(email)[0]))[0], 201)
        status, out = self.call("POST", "/api/license/admin/ledger", {"org_id": org, "kind": "payment", "amount_cents": 500, "label": "Month", "extend_paid_days": 30}, headers=self.owner())[:2]
        self.assertEqual(status, 200, out)
        self.assertIn("Access granted", self.mails(email)[-1]["Subject"])
        self.assertEqual(self.waiting(org)[0]["status"], "approved")

    def test_a_denied_request_is_mailed_too(self):
        email = f"{uuid.uuid4().hex[:8]}@example.org"
        status, out = self.call("POST", "/api/license/request", {"name": "Bo", "org_name": "Harbour", "email": email, "product": "hermit"}, headers={"Origin": ORIGIN})[:2]
        self.assertEqual(status, 201, out)
        self.assertEqual(self.decide(out["request_id"], decision="deny")[0], 200)
        self.assertIn("Your Felixa Hermit request", self.mails(email)[-1]["Subject"])


if __name__ == "__main__":
    unittest.main()


class EveryMail(Base):
    """No mail leaves without the Felixa look: the globe on top, also one written as plain text and one sent a second time."""

    def setUp(self):
        super().setUp()
        import mailout, resend_api
        self.mailout, self.sent, self.down = mailout, [], False

        def send(key, sender, to, subject, text, html=None):
            if self.down:
                raise OSError("down")
            self.sent.append({"to": to, "subject": subject, "text": text, "html": html, "from": sender})

        for p in (mock.patch.object(config, "SMTP_HOST", "smtp.resend.com"), mock.patch.object(config, "SMTP_PASS", "test-key"), mock.patch.object(resend_api, "send", side_effect=send)):
            p.start(); self.addCleanup(p.stop)

    def pictures(self, html):
        return re.findall(r'<img src="[^"]*/([^"/]+)"', html)

    def test_a_plain_mail_gets_the_globe_in_the_colour_of_its_app(self):
        to = f"{uuid.uuid4().hex[:8]}@example.org"
        self.assertEqual(self.mailout.send(to, "Phantom note", "Hello <Sam>,\n\nOpen https://example.org/a?b=1.", "note"), "sent")
        html = self.sent[-1]["html"]
        self.assertEqual(self.pictures(html), ["mail-globe.gif"])
        for want in ("Felixa Phantom", "#15803D", "Hello &lt;Sam&gt;,<br><br>Open ", '<a href="https://example.org/a?b=1"', "Felixa Health Inc."):
            self.assertIn(want, html)
        self.assertNotIn("Or open", html)                                   # no empty button under a mail that has none
        self.assertEqual(self.sent[-1]["text"], "Hello <Sam>,\n\nOpen https://example.org/a?b=1.")

    def test_a_mail_sent_again_looks_the_same(self):
        to = f"{uuid.uuid4().hex[:8]}@example.org"
        self.down = True
        self.assertEqual(self.mailout.send(to, "A note", "Words.", "note", html="<p>as designed</p>"), "failed")
        self.down = False
        self.assertEqual(self.mailout.retry_failed(to), 1)
        self.assertEqual(self.sent[-1]["html"], "<p>as designed</p>")

    def test_the_new_code_and_the_rater_invite_have_a_button(self):
        import contribute as C
        email = f"{uuid.uuid4().hex[:8]}@example.org"
        with L._db(immediate=True) as c:
            L._new_org(c, "Clinic " + uuid.uuid4().hex[:6], "EU", "Main", email, "Ana", product="phantom")
            c.execute("UPDATE licenses SET setup='ready' WHERE lower(contact_email)=?", (email,))
        with mock.patch.object(L, "SYNC_MAIL", True):
            self.call("POST", "/api/license/reissue", {"email": email, "product": "phantom"}, headers={"Origin": ORIGIN})
        C.send_invite(email, "R-7", "/invite.html?t=x")
        code, invite = [m for m in self.sent if m["to"] == email]
        for mail, words in ((code, ("Your new code", "Your code", "Open Felixa Phantom")), (invite, ("Your rater ID", "R-7", "Choose your password", "/invite.html?t=x"))):
            self.assertEqual(self.pictures(mail["html"]), ["mail-globe.gif"])
            for want in words:
                self.assertIn(want, mail["html"])
