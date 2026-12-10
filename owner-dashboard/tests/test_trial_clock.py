"""The licence's trial clock (14 days by default) also stops the app door and the numbers route for an organization that is still on a trial."""
import os, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_license import Base
import config, store, licensing as L

DAY = 86400


class TrialClock(Base):
    def org(self, status="Trial"):
        o = self.signup()                                             # a self sign-up: a Trial organization with a 14-day licence trial
        if status != "Trial":
            with store.db() as c: c.execute("UPDATE orgs SET status=? WHERE id=?", (status, o["org_id"]))
        return o["org_id"]

    def set_licence(self, org, **kw):
        with L._db() as c: c.execute("UPDATE licenses SET " + ", ".join(f"{k}=?" for k in kw) + " WHERE org_id=?", (*kw.values(), org))

    def test_a_trial_within_its_days_may_enter(self):
        self.assertIsNone(store.access(self.org()))

    def test_after_the_licence_trial_the_door_closes_even_when_the_old_clock_has_no_end(self):
        o = self.org(); self.set_licence(o, trial_ends=int(time.time()) - 10)
        self.assertEqual(store.access(o), "The trial has ended")

    def test_a_payment_keeps_it_open_and_the_end_of_the_paid_time_closes_it(self):
        o = self.org(); now = int(time.time())
        self.set_licence(o, trial_ends=now - 10, paid_until=now + DAY); self.assertIsNone(store.access(o))
        self.set_licence(o, paid_until=now - 5); self.assertEqual(store.access(o), "The trial has ended")

    def test_an_organization_the_owner_set_to_active_is_not_touched(self):
        o = self.org("Active"); self.set_licence(o, trial_ends=int(time.time()) - 10)
        self.assertIsNone(store.access(o))

    def test_a_paused_organization_stays_paused(self):
        o = self.org("Paused"); self.assertEqual(store.access(o), "This organization is paused")

    def test_with_the_licence_layer_off_nothing_changes(self):
        o = self.org(); self.set_licence(o, trial_ends=int(time.time()) - 10)
        config.LICENSE = False
        try: self.assertIsNone(store.access(o))
        finally: config.LICENSE = True

    def test_a_held_organization_with_no_trial_dates_is_not_blocked_by_this(self):
        o = self.org(); self.set_licence(o, trial_ends=None)
        self.assertIsNone(store.access(o))


if __name__ == "__main__":
    unittest.main()
