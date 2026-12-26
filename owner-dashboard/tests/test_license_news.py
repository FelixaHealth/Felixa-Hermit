"""What the master hears about and sees in the Activity list: a trial that ran out, a request, a "no thanks", a request for something new. Made-up organisations, mail kept in lists."""
import os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_license import Base, DAY, ORIGIN
import test_license_mails as M
import config, keys, licensing as L, mailout, product_requests


class News(Base):
    org, lic, mails, remind, token, tap, decide, waiting = M.Mails.org, M.Mails.lic, M.Mails.mails, M.Mails.remind, M.Mails.token, M.Mails.tap, M.Mails.decide, M.Mails.waiting

    def setUp(self):
        super().setUp()
        self.sent = []
        for p in (mock.patch.object(M.customer, "enabled", return_value=True), mock.patch.object(M.customer, "_send", side_effect=self.sent.append),
                  mock.patch.dict(os.environ, {"HERMIT_MAIL_FROM": "hermit@felixa.example"}), mock.patch.object(config, "PHANTOM_MAIL_FROM", "phantom@felixa.example")):
            p.start(); self.addCleanup(p.stop)

    def rows(self, org_id, app=None):
        with L._db() as c:
            name = c.execute("SELECT name FROM orgs WHERE id=?", (org_id,)).fetchone()["name"]
        return [r for r in L.activity_rows(app, limit=200) if r["organization"] == name]

    def owner_mails(self, word):
        return [m for m in self.outbox() if m["to"] == "master@example.com" and word in m["subject"]]

    def test_a_trial_that_ran_out_unseen_is_mailed_and_listed_once(self):
        org, _ = self.org(trial=-1)
        L.watch_states(); L.watch_states()
        self.assertEqual(len(self.owner_mails("licence locked")), 1)
        row = self.rows(org)
        self.assertEqual([(r["text"], r["icon"], r["url"]) for r in row], [("Trial ended \u00b7 Phantom", "ended", f"licences.html?org={org}")])
        self.assertEqual(self.rows(org, "hermit"), [])
        self.assertEqual(len(self.rows(org, "phantom")), 1)

    def test_a_trial_that_ended_long_ago_and_was_never_seen_stays_quiet(self):
        org, _ = self.org(trial=-60)
        L.watch_states()
        self.assertEqual(self.rows(org), [])

    def test_a_request_from_the_mail_links_to_the_place_to_decide(self):
        org, email = self.org(trial=-1)
        self.remind()
        self.assertEqual(self.tap(self.token(self.mails(email)[-1]))[0], 201)
        rid = self.waiting(org)[0]["id"]
        self.assertEqual([(r["text"], r["url"]) for r in self.rows(org)], [("Asks for full access \u00b7 Phantom", f"licences.html?req={rid}")])
        self.assertEqual(self.decide(rid, decision="deny")[0], 200)
        self.assertEqual([r["text"] for r in self.rows(org)][0], "You denied the request \u00b7 Phantom")

    def test_no_thanks_is_told_once_and_ends_the_reminders(self):
        org, email = self.org(paid=5, period="month")
        self.remind()
        mail = self.mails(email)[-1]
        self.assertIn("&no=1", mail.get_body(("plain",)).get_content())
        self.assertIn("No thanks", mail.get_body(("html",)).get_content())
        t = self.token(mail)
        for _ in range(2):
            status, out = self.call("POST", "/api/license/renew", {"t": t, "no": True}, headers={"Origin": ORIGIN})[:2]
            self.assertEqual((status, out.get("declined")), (200, True), out)
        self.assertEqual(len(self.owner_mails("renewal declined")), 1)
        self.assertEqual([r["text"] for r in self.rows(org)], ["Said no to renewal \u00b7 Phantom"])
        n = len(self.mails(email))
        self.remind(L._now() + 6 * DAY)                                          # other tests leave organisations behind: only this one counts
        self.assertEqual(len(self.mails(email)), n)
        self.assertEqual(self.tap(t)[0], 201)                                   # they changed their mind
        self.assertEqual(len(self.waiting(org)), 1)

    def test_something_new_asked_for_in_an_app(self):
        d = self.signup()
        body = {"text": "  Signal\nexport ", "product": "hermit"}
        for _ in range(2):
            status, out = self.call("POST", "/api/license/wish", body, headers={**self.bearer(d["token"]), "Origin": ORIGIN})[:2]
            self.assertEqual(status, 201, out)
        self.assertEqual(len(self.owner_mails("Hermit request: Signal export")), 1)
        self.assertEqual(self.rows(d["org_id"])[0]["text"], "Asks for: Signal export \u00b7 Hermit")
        self.assertEqual(self.call("POST", "/api/license/wish", {"text": "x" * 200}, headers={**self.bearer(d["token"]), "Origin": ORIGIN})[0], 400)
        self.assertEqual(self.call("POST", "/api/license/wish", {"text": "Signal"}, headers={"Origin": ORIGIN})[0], 401)

    def test_keys_and_products_asked_for_are_listed_too(self):
        org, _ = self.org(trial=5, product="hermit")
        with L._db() as c:
            c.execute("UPDATE orgs SET status='Active' WHERE id=?", (org,))          # past the trial, where every product is open
        keys.request(org, "Ana", "youtube")
        product_requests.request(org, "Ana", "phantom")
        got = {r["text"]: r["url"] for r in self.rows(org)}
        self.assertEqual(got, {"Asks for a YouTube key \u00b7 Hermit": "keys.html", "Asks for access to Phantom \u00b7 Phantom": f"licences.html?org={org}"})

    def test_the_first_page_of_master_gets_these_rows(self):
        org, _ = self.org(trial=-1)
        L.watch_states()
        status, out = self.call("GET", "/api/activity?days=30", headers=self.owner())[:2]
        self.assertEqual(status, 200, out)
        self.assertTrue(any(r["kind"] == "ask" and r["url"] == f"licences.html?org={org}" for r in out["feed"]))
        self.assertEqual([r["ts"] for r in out["feed"]], sorted((r["ts"] for r in out["feed"]), reverse=True))

    def test_a_mail_to_the_master_that_did_not_go_through_is_sent_again(self):
        config.SMTP_HOST = "mail.example"
        with mock.patch.object(mailout, "_smtp_send", side_effect=OSError("down")):
            self.assertEqual(mailout.send("master@example.com", "Trial ended", "x", "license_locked"), "failed")
            self.assertEqual(mailout.retry_failed("master@example.com"), 0)
        sent = []
        with mock.patch.object(mailout, "_smtp_send", side_effect=lambda *a: sent.append(a)):
            self.assertEqual((mailout.retry_failed("master@example.com"), mailout.retry_failed("master@example.com")), (1, 0))
        self.assertEqual([a[1] for a in sent], ["Trial ended"])


if __name__ == "__main__":
    unittest.main()
