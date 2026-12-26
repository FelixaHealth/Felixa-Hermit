"""The trial needs no approval. Master follows its end and mails the contact once before and once after it. Made-up organisations, mail replaced by a list."""
import os, sys, tempfile, unittest, uuid
from unittest import mock
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config, store, licensing as L, mailer

DAY = 86400


class TrialReminders(unittest.TestCase):
    def org(self, ends_in_days, product="phantom", paid=False):
        with L._db(immediate=True) as c:
            email = f"{uuid.uuid4().hex[:8]}@example.org"
            org_id = L._new_org(c, "Clinic " + uuid.uuid4().hex[:4], "EU", "Main", email, "Ana", product=product)
            c.execute("UPDATE licenses SET trial_ends=?, paid_until=? WHERE org_id=?", (L._now() + int(ends_in_days * DAY), L._now() + 30 * DAY if paid else None, org_id))
        return org_id, email

    def run_with_mail(self, now=None):
        sent = []
        with mock.patch.object(mailer, "enabled", return_value=True), mock.patch.object(mailer, "_send", side_effect=lambda m: sent.append(m)):
            n = L.send_trial_reminders(now)
        return n, sent

    def test_one_mail_before_and_one_after_and_never_twice(self):
        _, email = self.org(2)
        n, sent = self.run_with_mail()
        mine = [m for m in sent if m["To"] == email]
        self.assertEqual(len(mine), 1)
        self.assertIn("Your trial ends in 2 days", mine[0]["Subject"])
        self.assertIn("/renew.html?a=phantom&t=", mine[0].get_body(("plain",)).get_content())
        self.assertEqual([m for m in self.run_with_mail()[1] if m["To"] == email], [])            # a second sweep mails nobody again
        later = L._now() + 4 * DAY
        mine = [m for m in self.run_with_mail(later)[1] if m["To"] == email]
        self.assertEqual(len(mine), 1)
        self.assertIn("Your trial has ended", mine[0]["Subject"])

    def test_a_trial_with_many_days_left_a_paid_organisation_and_an_old_trial_get_nothing(self):
        _, far = self.org(10)
        _, paid = self.org(1, paid=True)
        _, old = self.org(-30)
        sent = self.run_with_mail()[1]
        self.assertEqual([m for m in sent if m["To"] in (far, paid, old)], [])

    def test_nothing_is_sent_while_mail_is_off(self):
        self.org(1)
        with mock.patch.object(mailer, "enabled", return_value=False):
            self.assertEqual(L.send_trial_reminders(), 0)


if __name__ == "__main__":
    unittest.main()
