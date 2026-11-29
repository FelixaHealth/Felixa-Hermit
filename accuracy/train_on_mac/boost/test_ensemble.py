import math, os, random, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from boost import ensemble as E
from boost._testutil import answer

M = {"T": 2, "I": 4, "E": 6, "tox": [6], "hr": [], "de": []}
V = lambda m, w=1.0, name="m", keys=None: E.make_vote(name, m, w, keys)


class Vote(unittest.TestCase):
    def test_unanimous_answer_has_full_confidence(self):
        r = E.vote([V(M)] * 5)
        self.assertEqual((r["marks"]["T"], r["marks"]["I"], r["marks"]["E"], r["marks"]["tox"]), (2, 4, 6, [6]))
        self.assertEqual((r["confidence"]["overall"], r["abstain"]), (1.0, False))

    def test_majority_and_median_position(self):
        r = E.vote([V(M), V(M), V({**M, "I": 5}), V({**M, "I": 3, "E": 7}), V({**M, "I": 4})])
        self.assertEqual(r["marks"]["I"], 4); self.assertEqual(r["confidence"]["I"], 3 / 5)
        self.assertEqual(E.vote([V(M), V(M), V({**M, "I": 5})], tol=1)["confidence"]["I"], 1.0)     # tolerance counts a near miss as agreement

    def test_majority_decides_whether_a_mark_exists(self):
        calm = {"tox": [], "hr": [], "de": []}
        self.assertNotIn("T", E.vote([V(calm), V(calm), V(M)])["marks"])
        self.assertEqual(E.vote([V(calm), V(M), V(M)])["marks"]["T"], 2)

    def test_toxic_is_a_per_message_majority(self):
        r = E.vote([V({**M, "tox": [6, 7]}), V({**M, "tox": [6]}), V({**M, "tox": [6, 7]})])
        self.assertEqual(r["marks"]["tox"], [6, 7])
        self.assertEqual(E.vote([V({**M, "tox": [6, 7]}), V(M), V(M)])["marks"]["tox"], [6])

    def test_high_risk_is_a_union_and_never_lowered(self):
        calm = {**M, "hr": []}
        r = E.vote([V({**M, "hr": [5]}), V(calm), V(calm), V(calm), V(calm)])        # 1 of 5 sees danger
        self.assertEqual(r["marks"]["hr"], [5]); self.assertTrue(r["hr_disputed"]); self.assertTrue(r["abstain"]); self.assertIn("high_risk_disputed", r["reasons"])
        r = E.vote([V(calm)] * 3, hr_floor=[3])                                      # the word rules flagged message 3
        self.assertEqual(r["marks"]["hr"], [3]); self.assertTrue(r["abstain"])
        for _ in range(50):                                                          # property: the union holds for any mix of members
            rng = random.Random(_); vs = [V({**M, "hr": sorted(rng.sample(range(10), rng.randint(0, 2)))}) for _ in range(rng.randint(1, 5))]
            self.assertTrue(set().union(*[set(v["marks"]["hr"]) for v in vs]) <= set(E.vote(vs)["marks"]["hr"]))

    def test_unreadable_votes_lower_confidence_and_all_unreadable_abstains(self):
        r = E.vote([V(M), V(M), V(None), V(None)])
        self.assertEqual(r["confidence"]["T"], 0.5)
        r = E.vote([V(None), V(None)]); self.assertTrue(r["abstain"]); self.assertEqual(r["confidence"]["overall"], 0.0); self.assertIn("too_few_readable_answers", r["reasons"])
        self.assertIsNone(E.make_vote("x", {"T": 5, "I": 1, "tox": [], "hr": []})["marks"])        # out-of-order answer counts as unreadable

    def test_order_is_repaired(self):
        a, b, c = {"T": 2, "I": 3, "tox": [], "hr": []}, {"T": 4, "I": 5, "tox": [], "hr": []}, {"T": 6, "I": 4, "tox": [], "hr": []}
        r = E.vote([V(a), V(b), V({"T": 6, "I": 7, "tox": [], "hr": []})])
        self.assertTrue(E.in_order(r["marks"]))                                       # median I 5 after median T 4 here; the order check always holds
        r = E.vote([V({"T": 1, "I": 8, "tox": [], "hr": []}), V({"T": 6, "I": 9, "tox": [], "hr": []}), V({"T": 5, "I": 9, "tox": [], "hr": []})])
        self.assertTrue(E.in_order(r["marks"]))

    def test_member_keys_and_weights(self):
        rules = V({"tox": [6], "hr": [4], "de": []}, 1.0, "rules", keys={"tox", "hr"})        # rules vote on toxic and High Risk only
        r = E.vote([V(M, 1.0, "tuned"), V(M, 1.0, "base"), rules])
        self.assertEqual((r["marks"]["T"], r["confidence"]["T"]), (2, 1.0)); self.assertEqual(r["marks"]["hr"], [4])
        heavy = E.vote([V(M, 3.0), V({**M, "T": 5, "I": 6, "E": 7}, 1.0)])
        self.assertEqual(heavy["marks"]["T"], 2)

    def test_repeated_marks_need_a_majority_and_follow_the_first(self):
        r = E.vote([V({**M, "I_more": [5]}), V({**M, "I_more": [5]}), V(M)])
        self.assertEqual(r["marks"]["I_more"], [5])
        self.assertNotIn("I_more", E.vote([V({**M, "I_more": [5]}), V(M), V(M)])["marks"])

    def test_collect_votes_from_members_and_failures(self):
        calls = []
        def good(msgs, i): calls.append(i); return answer({"T": 2, "I": 4, "E": 6, "tox": [6], "hr": []})
        def broken(msgs, i): raise RuntimeError("down")
        rules = lambda msgs, i: {"tox": [6], "hr": [], "de": []}
        msgs = [{"who": "P1", "text": "x"}] * 10
        votes = E.collect_votes([{"name": "tuned", "ask": good, "n": 3}, {"name": "base", "ask": broken, "n": 1}, {"name": "rules", "ask": rules, "keys": {"tox", "hr"}}], msgs)
        self.assertEqual((len(votes), calls), (5, [0, 1, 2])); self.assertAlmostEqual(sum(v["weight"] for v in votes if v["name"] == "tuned"), 1.0)
        res = E.ensemble_answer([{"name": "tuned", "ask": good, "n": 3}], msgs)
        self.assertEqual(res["marks"]["I"], 4)


class Calibration(unittest.TestCase):
    def data(self, seed=0, n=600, true_t=2.5):
        """Overconfident scorer: stated p is sharper than the real hit rate (real = sigmoid(logit(p)/true_t))."""
        rng = random.Random(seed); conf, y = [], []
        for _ in range(n):
            p = rng.choice([0.55, 0.7, 0.85, 0.95, 0.99, 1.0 - 1e-4]); conf.append(p); y.append(int(rng.random() < E.apply_temperature(p, true_t)))
        return conf, y

    def test_temperature_scaling_reduces_log_loss_and_ece(self):
        conf, y = self.data()
        t = E.fit_temperature(conf, y)
        self.assertTrue(1.5 < t < 4, t)
        self.assertLess(E.nll(conf, y, t), E.nll(conf, y, 1.0))
        self.assertLess(E.ece([E.apply_temperature(p, t) for p in conf], y), E.ece(conf, y))
        self.assertEqual(E.fit_temperature([], []), 1.0)

    def test_isotonic_is_monotone_and_fits_a_step(self):
        conf, y = self.data(seed=1)
        iso = E.Isotonic().fit(conf, y)
        xs = [i / 20 for i in range(21)]
        ys = [iso.predict(x) for x in xs]
        self.assertTrue(all(b >= a - 1e-12 for a, b in zip(ys, ys[1:])))
        self.assertTrue(all(0 <= v <= 1 for v in ys))
        self.assertLess(E.ece([iso.predict(p) for p in conf], y), E.ece(conf, y))
        self.assertEqual(E.Isotonic().fit([0.2, 0.4, 0.6, 0.8], [0, 1, 0, 1]).predict(0.5), 0.5)       # pooled violators
        self.assertEqual(E.Isotonic().predict(0.3), 0.3)

    def test_threshold_picks_the_lowest_cutoff_that_meets_the_target(self):
        conf = [0.5, 0.6, 0.7, 0.8, 0.9, 1.0]; ok = [0, 0, 1, 1, 1, 1]
        r = E.choose_threshold(conf, ok, 0.95)
        self.assertEqual((r["threshold"], r["coverage"], r["accuracy_answered"]), (0.7, 4 / 6, 1.0))
        self.assertIsNone(E.choose_threshold([0.5, 0.9], [0, 0], 0.9)["threshold"])

    def test_chat_correct(self):
        g = {"T": 2, "I": 4, "tox": [3], "hr": []}
        self.assertEqual(E.chat_correct({"T": 2, "I": 4, "tox": [3], "hr": []}, g), 1)
        self.assertEqual(E.chat_correct({"T": 2, "I": 5, "tox": [3], "hr": []}, g), 0)
        self.assertEqual(E.chat_correct(None, g), 0)


class Route(unittest.TestCase):
    def test_confidence_becomes_send_to_person(self):
        sure = E.vote([V(M)] * 5); unsure = E.vote([V(M), V({**M, "I": 7, "E": 8}), V({**M, "T": 1, "I": 3, "E": 5}), V(M), V({**M, "I": 9, "E": 9})])
        self.assertEqual(E.route(sure, 0.8)["decision"], "answer")
        r = E.route(unsure, 0.8); self.assertEqual(r["decision"], "send_to_person"); self.assertTrue(r["reasons"])
        self.assertEqual(E.route(sure, 1.1)["decision"], "send_to_person")                       # above any confidence: everything to a person
        self.assertEqual(E.route(sure, 0.8, calibrator=lambda p: p * 0.5)["decision"], "send_to_person")      # calibrated down
        hr = E.vote([V({**M, "hr": [5]})] * 3)
        self.assertEqual(E.route(hr, 0.5)["decision"], "answer"); self.assertEqual(E.route(hr, 0.5, review_any_high_risk=True)["reasons"], ["high_risk_review_policy"])


if __name__ == "__main__":
    unittest.main()
