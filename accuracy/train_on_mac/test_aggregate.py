import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aggregate as A, common as C, fixtures_marks as F


def three_rater_rows(n=12):
    """a and b always agree; c disagrees on every item (T one message late, no Toxic)."""
    ids = F.make_ids(n, False)
    rows = []
    for k, iid in enumerate(ids):
        base = F.ESC if k % 3 else F.CALM
        wrong = {"tie": {**base["tie"], "T": 2 if base["tie"]["T"] is not None else 4, "I": None}, "th": {"tox": [], "hr": [], "de": []}}
        rows += F.rows_for(iid, base, teacher_answers={"a": base, "b": base, "c": wrong})
    return rows


class Stats(unittest.TestCase):
    def test_alpha(self):
        self.assertAlmostEqual(A.krippendorff_alpha_interval([[1, 1], [2, 2], [3, 3]]), 1.0)
        self.assertAlmostEqual(A.krippendorff_alpha_interval([[1, 2], [2, 1]]), -0.5)      # worked by hand: Do=4, De=8, alpha = 1 - 3*4/8
        self.assertIsNone(A.krippendorff_alpha_interval([[1], [2]]))                         # nothing pairable

    def test_kappa(self):
        self.assertAlmostEqual(A.cohen_kappa([1, 0, 1, 0], [1, 0, 1, 0]), 1.0)
        self.assertAlmostEqual(A.cohen_kappa([1, 1, 0, 0], [1, 0, 0, 1]), 0.0)
        self.assertIsNone(A.cohen_kappa([0, 0], [0, 0]))

    def test_field_match(self):
        self.assertEqual(A.field_match({"T": 1}, {"T": 1}, "T"), 1.0)
        self.assertEqual(A.field_match({}, {}, "T"), 1.0)
        self.assertEqual(A.field_match({"tox": [1, 2]}, {"tox": [2, 3]}, "tox"), 1 / 3)
        self.assertEqual(A.field_match({"tox": []}, {"tox": []}, "tox"), 1.0)


class Consensus(unittest.TestCase):
    def test_majority_and_repair(self):
        raters = [{"T": 1, "I": 3, "E": 5, "tox": [3]}, {"T": 1, "I": 3, "E": 6, "tox": [3, 5]}, {"T": 2, "I": 3, "E": 5, "tox": [3]}]
        m, rep = A.majority_consensus(raters, 8, "tie")
        self.assertEqual((m["T"], m["I"], m["E"]), (1, 3, 5)); self.assertFalse(rep)
        th, _ = A.majority_consensus(raters, 8, "th")
        self.assertEqual(th["tox"], [3])
        m2, rep2 = A.majority_consensus([{"T": 1}, {"T": 2}], 8, "tie")                    # no majority: no mark
        self.assertNotIn("T", m2)
        bad, repaired = A._resolve({"T": {4: 1.0}, "I": {2: 1.0}}, "tie")                   # T after I breaks the order: the later mark is dropped
        self.assertTrue(repaired); self.assertEqual(bad, {"T": 4})

    def test_dawid_skene_trusts_the_reliable_raters(self):
        ans, ns = {}, {}
        for k in range(30):
            truth = {"tox": [2] if k % 2 else []}
            ns[f"i{k}"] = 6
            ans[(f"i{k}", "th")] = {"good1": dict(truth), "good2": dict(truth), "noisy": {"tox": [2] if k % 3 else []}}
        sc, par = A.dawid_skene(ans, ns)
        self.assertGreater(par["good1"][0], par["noisy"][0] - 0.01)
        hit = sum((A._resolve(sc[(f"i{k}", "th")], "th")[0]["tox"] == [2]) == bool(k % 2) for k in range(30))
        self.assertGreaterEqual(hit, 29)


class Run(unittest.TestCase):
    def test_full_run(self):
        rows = three_rater_rows()
        with tempfile.TemporaryDirectory() as d:
            s = A.run(rows, d, gate=0.7, n_boot=50)
            self.assertEqual(s["blocks"], 24); self.assertEqual(s["blocks_with_2plus_raters"], 24)
            kept = [json.loads(x) for x in open(os.path.join(d, "consensus_gold.jsonl"))]
            pend = json.load(open(os.path.join(d, "needs_adjudication.json")))
            self.assertEqual(len(kept) + len(pend), 24)
            self.assertTrue(all(r["consensus"]["raters"] == 3 for r in kept))
            self.assertTrue(all("teacher_answers" not in r for r in kept))
            esc = next(r for r in kept if r["block"] == "tie" and r["target"]["I"] is not None)
            self.assertEqual(esc["target"]["T"], 1)                                          # a and b outvote c
            raters = json.load(open(os.path.join(d, "raters.json")))
            self.assertTrue(raters["c"]["flag_below_others"]); self.assertFalse(raters["a"]["flag_below_others"])
            ag = json.load(open(os.path.join(d, "agreement.json")))
            self.assertIn("alpha_interval", ag["T"]); self.assertIsNotNone(ag["tox"]["kappa"])
            ce = json.load(open(os.path.join(d, "ceiling.json")))
            self.assertEqual(ce["n_items"], 36); self.assertIn("T_exact", ce["metrics"])
            self.assertTrue(0 <= ce["metrics"]["T_exact"]["value"] <= 1)
            self.assertNotIn("text", json.dumps(ag) + json.dumps(raters) + json.dumps(pend))

    def test_current_export_has_one_rater_so_nothing_is_gold(self):
        rows = F.rows_for(F.make_ids(1, False)[0], F.ESC)
        rows[0]["answers"] = 3                                                                # the count says 3 answers, the export holds only the latest
        with tempfile.TemporaryDirectory() as d:
            s = A.run(rows, d, n_boot=20)
            self.assertEqual(s["accepted_rows"], 0); self.assertEqual(s["needs_adjudication"], 2)
            self.assertTrue(s["warnings"])
            self.assertEqual(s["ceiling"]["n_items"], 0)

    def test_gate_sends_disagreement_to_adjudication(self):
        iid = F.make_ids(1, False)[0]
        other = {"tie": {"T": None, "I": 6, "E": None, "B": None}, "th": {"tox": [], "hr": [], "de": []}}
        rows = F.rows_for(iid, F.ESC, teacher_answers={"a": F.ESC, "b": other})
        with tempfile.TemporaryDirectory() as d:
            s = A.run(rows, d, gate=0.75, n_boot=20)
            self.assertEqual(s["accepted_rows"], 0)
            self.assertIn("below the gate", json.load(open(os.path.join(d, "needs_adjudication.json")))[0]["reason"])

    def test_ds_method_runs(self):
        with tempfile.TemporaryDirectory() as d:
            s = A.run(three_rater_rows(), d, method="ds", gate=0.7, n_boot=20)
            self.assertGreater(s["accepted_rows"], 0)


if __name__ == "__main__":
    unittest.main()
