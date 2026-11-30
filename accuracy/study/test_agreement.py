"""Tests of agreement.py against hand-computed values (see the comments) and published examples. Made-up data only: positions and keys, no chat text."""
import random, unittest
from study import agreement as A
from study.library import Library

F = frozenset
LIB = Library.make({"p1": "gX", "p2": "gX", "p3": "gY", "p4": "gY"}, {"p1": "f1", "p2": "f1", "p3": "f2", "p4": "f2"})


def row(cid, rid, kind, marks, pats, n=6):
    full = None
    if marks is not None:
        full = {"T": None, "I": None, "E": None, "B": None, "I_more": [], "E_more": [], "tox": [], "hr": [], "de": []}
        full.update(marks)
    return {"chat_id": cid, "rater_id": rid, "kind": kind, "n_messages": n, "marks": full, "patterns": pats, "meta": {}, "flags": []}


class Plain(unittest.TestCase):
    def test_cohen_hand(self):
        # n11=20 n10=5 n01=10 n00=15: po=.7, pa=.5, pb=.6, pe=.5, kappa=.4
        a = [1] * 25 + [0] * 25
        b = [1] * 20 + [0] * 5 + [1] * 10 + [0] * 15
        self.assertAlmostEqual(A.cohen_kappa(a, b), 0.4)
        self.assertIsNone(A.cohen_kappa([1, 1], [1, 1]))            # no variation: undefined
        self.assertIsNone(A.cohen_kappa([], []))

    def test_pabak_hand(self):
        # n11=1 n10=1 n01=1 n00=17: po=.9, pabak=.8, kappa=(.9-.82)/.18
        a = [1, 1, 0] + [0] * 17
        b = [1, 0, 1] + [0] * 17
        self.assertAlmostEqual(A.pabak(a, b), 0.8)
        self.assertAlmostEqual(A.cohen_kappa(a, b), 0.08 / 0.18)
        self.assertAlmostEqual(A.pabak_from_po(0.75, 3), 0.625)

    def test_weighted_hand(self):
        a, b = [0, 0, 1, 1, 2, 2], [0, 1, 1, 2, 2, 2]
        self.assertAlmostEqual(A.weighted_kappa(a, b, weights="linear"), 0.625)       # 1 - (1/6)/(4/9)
        self.assertAlmostEqual(A.weighted_kappa(a, b), 0.75)                         # 1 - (1/12)/(1/3)
        self.assertAlmostEqual(A.weighted_kappa([1, 2, 3], [1, 2, 3]), 1.0)

    def test_fleiss_wikipedia(self):
        t = [[0, 0, 0, 0, 14], [0, 2, 6, 4, 2], [0, 0, 3, 5, 6], [0, 3, 9, 2, 0], [2, 2, 8, 1, 1], [7, 7, 0, 0, 0], [3, 2, 6, 3, 0], [2, 5, 3, 2, 2], [6, 5, 2, 1, 0], [0, 2, 2, 3, 7]]
        self.assertAlmostEqual(A.fleiss_kappa(t), 0.210, places=3)
        with self.assertRaises(ValueError):
            A.fleiss_kappa([[1, 1], [2, 1]])
        k, used, dropped = A.fleiss_from_units([["a", "b"], ["a", "a"], ["b", "b"], ["a", "b", "a"]])
        self.assertEqual((used, dropped), (3, 1))
        self.assertAlmostEqual(k, 1 / 3)       # po: (0 + 1 + 1)/3 ... pbar=2/3, pj a=.5 b=.5, pe=.5

    def test_krippendorff_published_example(self):
        n = None
        cols = [[1, 2, 3, 3, 2, 1, 4, 1, 2, n, n, n], [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, n, 3], [n, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, n], [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, n]]
        units = [[c[i] for c in cols if c[i] is not None] for i in range(12)]
        self.assertAlmostEqual(A.krippendorff_alpha(units, "nominal"), 0.743, places=3)      # Krippendorff 2011
        self.assertAlmostEqual(A.krippendorff_alpha(units, "interval"), 0.849, places=3)
        self.assertIsNone(A.krippendorff_alpha([[1, 1], [1, 1]]))                           # no variation
        self.assertIsNone(A.krippendorff_alpha([[1], [2]]))                                 # no pairs

    def test_masi(self):
        self.assertAlmostEqual(A.masi_distance(F("a"), F("ab")), 2 / 3)       # 1 - 1/2 * 2/3
        self.assertAlmostEqual(A.masi_distance(F("ab"), F("bc")), 8 / 9)      # 1 - 1/3 * 1/3
        self.assertEqual(A.masi_distance(F("a"), F("b")), 1.0)
        self.assertEqual(A.masi_distance(F(), F()), 0.0)
        self.assertEqual(A.masi_distance(F(), F("a")), 1.0)

    def test_masi_alpha_hand(self):
        u = [[F("a"), F("a")], [F("ab"), F("a")], [F("b"), F("b")], [F("ab"), F("ab")]]
        self.assertAlmostEqual(A.krippendorff_alpha(u, "masi"), 17 / 24)
        u2 = [[F("a"), F("a")], [F("a"), F("b")], [F("b"), F("b")]]                    # same as nominal: 4/9
        self.assertAlmostEqual(A.krippendorff_alpha(u2, "masi"), 4 / 9)
        self.assertAlmostEqual(A.krippendorff_alpha(u2, "nominal"), 4 / 9)

    def test_within_k(self):
        r = A.within_k([1, 2, None, 5, None], [1, 4, None, 6, 3], 1)
        self.assertEqual((r["n_either"], r["n_both"], r["hits"]), (4, 3, 2))
        self.assertAlmostEqual(r["rate_strict"], 0.5)
        self.assertAlmostEqual(r["rate_both"], 2 / 3)
        self.assertIsNone(A.within_k([None], [None])["rate_strict"])

    def test_cell_stats_and_holm(self):
        c = A.cell_stats(1, 1, 1, 17)
        self.assertAlmostEqual(c["pabak"], 0.8)
        self.assertAlmostEqual(c["prevalence"], 0.1)
        self.assertEqual(c["n_pos"], 3)
        h = A.holm({"a": 0.01, "b": 0.04, "c": 0.03, "d": None})
        self.assertAlmostEqual(h["a"], 0.03)
        self.assertAlmostEqual(h["c"], 0.06)
        self.assertAlmostEqual(h["b"], 0.06)
        self.assertIsNone(h["d"])

    def test_percentile(self):
        self.assertAlmostEqual(A.percentile([1, 2, 3, 4, 5], 0.5), 3)
        self.assertAlmostEqual(A.percentile([0, 10], 0.25), 2.5)


class PairValues(unittest.TestCase):
    def setUp(self):
        # Two human raters, four chats of six messages. Hand-computed numbers are in the tests.
        a = [row("c1", "H1", "human", {"T": 1, "I": 3, "E": 4}, ["p1"]), row("c2", "H1", "human", {}, []),
             row("c3", "H1", "human", {"T": 2, "I": 3, "E": 5}, ["p1", "p2"]), row("c4", "H1", "human", {"T": 0, "I": 2, "E": 3, "B": 5}, ["p3"])]
        b = [row("c1", "H2", "human", {"T": 1, "I": 3, "E": 5}, ["p1"]), row("c2", "H2", "human", {}, []),
             row("c3", "H2", "human", {"T": 1, "I": 4, "E": 5}, ["p1"]), row("c4", "H2", "human", {"T": 0, "I": 2, "E": 3}, ["p4"])]
        self.an = A.Analysis(a + b, LIB)
        self.v = self.an.pair_value("H1", "H2")

    def test_positions(self):
        v = self.v
        self.assertAlmostEqual(v["pos.T.exact"], 2 / 3)       # chats where either marked T: c1 (1,1) c3 (2,1) c4 (0,0)
        self.assertAlmostEqual(v["pos.T.within1"], 1.0)
        self.assertAlmostEqual(v["pos.I.exact"], 2 / 3)
        self.assertAlmostEqual(v["pos.E.exact"], 2 / 3)
        self.assertAlmostEqual(v["pos.TIE.within1"], 1.0)
        self.assertAlmostEqual(v["pos.TIE.exact"], 6 / 9)
        self.assertAlmostEqual(v["pos.B.within1"], 0.0)      # only H1 marked B (c4)

    def test_presence(self):
        self.assertAlmostEqual(self.v["mark.T.kappa"], 1.0)   # n11=3, n00=1
        self.assertAlmostEqual(self.v["mark.B.kappa"], 0.0)   # n10=1, n00=3: po .75, pe .75
        self.assertAlmostEqual(self.v["mark.B.pabak"], 0.5)
        self.assertIsNone(self.v["mark.tox.kappa"])           # nobody marks Toxic: undefined
        self.assertEqual(self.v["n.marks"], 4)

    def test_stage_kappa(self):
        # 24 messages, 4 of them differ by one stage; weights (d/4)^2: 1 - (4/384) / (1680/9216) = 33/35
        self.assertAlmostEqual(self.v["stage.wkappa"], 33 / 35)

    def test_patterns(self):
        v = self.v
        self.assertAlmostEqual(v["pattern.p1.kappa"], 1.0)
        self.assertAlmostEqual(v["pattern.p2.kappa"], 0.0)    # n10=1 n00=3
        self.assertAlmostEqual(v["pattern.p2.pabak"], 0.5)
        self.assertAlmostEqual(v["pattern.p2.prev"], 0.125)
        self.assertEqual(v["pattern.p2.n_pos"], 1)
        self.assertAlmostEqual(v["pattern.set_exact"], 0.5)
        self.assertAlmostEqual(v["pattern.mean_jaccard"], 0.625)
        self.assertAlmostEqual(v["pattern.alpha_masi"], 34 / 69)     # Do = 5/12, De = 23/28
        # micro: cells over 4 chats x 4 patterns: n11=2, n10=2, n01=1, n00=11
        po, pa, pb = 13 / 16, 4 / 16, 3 / 16
        pe = pa * pb + (1 - pa) * (1 - pb)
        self.assertAlmostEqual(v["pattern.micro_kappa"], (po - pe) / (1 - pe))
        self.assertAlmostEqual(v["pattern.micro_pabak"], 2 * po - 1)

    def test_group_and_family_collapse(self):
        v = self.v
        self.assertAlmostEqual(v["group.alpha_masi"], 1.0)            # p1 vs p1,p2 -> gX both; p3 vs p4 -> gY both
        self.assertAlmostEqual(v["group.set_exact"], 1.0)
        self.assertAlmostEqual(v["group.gX.kappa"], 1.0)
        self.assertAlmostEqual(v["family.f2.kappa"], 1.0)
        self.assertEqual(set(self.an.levels), {"pattern", "group", "family"})

    def test_missing_answers_are_not_none(self):
        rows = [row("c1", "H1", "human", {"T": 1, "I": 2, "E": 3}, None), row("c1", "H2", "human", {"T": 1, "I": 2, "E": 3}, ["p1"]),
                row("c2", "H1", "human", {}, ["p1"]), row("c2", "H2", "human", {}, ["p1"])]
        v = A.Analysis(rows, LIB).pair_value("H1", "H2")
        self.assertEqual(v["n.patterns"], 1)       # c1 has no pattern answer from H1: left out, not counted as "none"
        self.assertEqual(v["n.marks"], 2)

    def test_pattern_confusion(self):
        an = self.an
        conf = an.pattern_confusion("HH")
        # c3: A has p2 that B lacks, B has nothing extra -> (p2, none). c4: (p3, p4).
        self.assertEqual(conf, {("p2", "none"): 1, ("p3", "p4"): 1})

    def test_pairwise_matrix_symmetric(self):
        m = self.an.pairwise_matrix("pos.TIE.within1")
        self.assertEqual(m["H1"]["H2"], m["H2"]["H1"])


def synthetic(n=40):
    """Three humans and two AI raters on n made-up chats of 8 messages. Deterministic. AI 'good' errs by one message sometimes; AI 'bad' is almost unrelated."""
    rows = []
    rnd = random.Random(5)
    for i in range(n):
        cid = f"c{i:02d}"
        t = i % 3
        base = {"T": t, "I": t + 2, "E": t + 3}
        pats = [[], ["p1"], ["p1", "p3"]][i % 3]
        def shift(m, d):
            return {k: v + d for k, v in m.items()}
        h = [base, shift(base, 1) if i % 4 == 0 else base, shift(base, -1) if i % 5 == 0 and t > 0 else base]
        for j, m in enumerate(h):
            rows.append(row(cid, f"H{j + 1}", "human", m, list(pats) if i % 7 else ["p2"] if j == 2 else list(pats), 8))
        rows.append(row(cid, "AI-good", "ai", shift(base, 1) if i % 4 == 1 else base, list(pats), 8))
        rb = rnd.randrange(0, 3)
        rows.append(row(cid, "AI-bad", "ai", {"T": rb, "I": rb + rnd.randrange(1, 5), "E": 7}, [rnd.choice(["p1", "p2", "p3", "p4"])], 8))
    return rows


class Analysis(unittest.TestCase):
    def setUp(self):
        self.an = A.Analysis(synthetic(), LIB)

    def test_classes(self):
        self.assertEqual(len(self.an.pairs["HH"]), 3)
        self.assertEqual(len(self.an.pairs["AH"]), 6)
        self.assertEqual(len(self.an.pairs["AA"]), 1)
        self.assertEqual(len(self.an.pairs["AH:AI-good"]), 3)
        self.assertEqual(self.an.humans, ["H1", "H2", "H3"])

    def test_class_value_is_mean_of_pairs(self):
        vals = [self.an.pair_value(a, b)["pos.TIE.within1"] for a, b in self.an.pairs["HH"]]
        self.assertAlmostEqual(self.an.class_values()["HH"]["pos.TIE.within1"], sum(vals) / 3)

    def test_noninferiority_good_and_bad(self):
        ni = self.an.noninferiority({"pos.TIE.within1": 0.10, "stage.wkappa": 0.10}, n_boot=150, seed=3)
        g, b = ni["AH:AI-good"]["pos.TIE.within1"], ni["AH:AI-bad"]["pos.TIE.within1"]
        self.assertTrue(g["ni"], g)
        self.assertFalse(b["ni"], b)
        self.assertLess(b["diff"], -0.3)
        self.assertLess(g["lo"], g["diff"] + 1e-12)
        self.assertLess(g["p"], 0.05)
        self.assertGreater(b["p"], 0.5)
        again = self.an.noninferiority({"pos.TIE.within1": 0.10}, n_boot=150, seed=3)
        self.assertEqual(again["AH:AI-good"]["pos.TIE.within1"]["lo"], g["lo"])        # same seed, same result

    def test_leave_one_rater_out(self):
        ni = self.an.noninferiority({"pos.TIE.within1": 0.10}, n_boot=0, exclude_raters=("H3",))
        r = ni["AH:AI-good"]["pos.TIE.within1"]
        self.assertIsNotNone(r["diff"])
        self.assertIsNone(r["lo"])                    # no bootstrap asked

    def test_bootstrap_ci_contains_point(self):
        bs = self.an.bootstrap(n_boot=100, seed=2)
        p, ci = bs["point"]["HH"]["pos.TIE.within1"], bs["ci"]["HH"]["pos.TIE.within1"]
        self.assertTrue(ci[0] <= p + 0.1 and ci[1] >= p - 0.1)
        self.assertLessEqual(ci[0], ci[1])

    def test_stratified_draw_keeps_stratum_sizes(self):
        strata = {c: ("a" if i < 10 else "b") for i, c in enumerate(self.an.chats)}
        an = A.Analysis(synthetic(), LIB, strata=strata)
        mult = an._draw(random.Random(1))
        self.assertEqual(sum(m for c, m in mult.items() if strata[c] == "a"), 10)
        self.assertEqual(sum(m for c, m in mult.items() if strata[c] == "b"), len(an.chats) - 10)

    def test_weights_scale_counts(self):
        rows = [row("c1", "H1", "human", {"T": 1, "I": 2, "E": 3}, ["p1"]), row("c1", "H2", "human", {"T": 1, "I": 2, "E": 3}, ["p1"]),
                row("c2", "H1", "human", {}, []), row("c2", "H2", "human", {"T": 1, "I": 2, "E": 3}, [])]
        eq = A.Analysis(rows, LIB).pair_value("H1", "H2")["pos.TIE.exact"]
        heavy = A.Analysis(rows, LIB, weights={"c1": 3.0, "c2": 1.0}).pair_value("H1", "H2")["pos.TIE.exact"]
        self.assertAlmostEqual(eq, 3 / 6)            # c1: 3 hits of 3; c2: 0 of 3
        self.assertAlmostEqual(heavy, 9 / 12)

    def test_multi_rater(self):
        m = self.an.multi_rater(self.an.humans)
        self.assertGreater(m["alpha_interval.T"], 0.8)
        self.assertIn("alpha_masi.group", m)
        self.assertIsNone(m["fleiss.T"])            # every rater marks T in every chat: no variation, undefined
        self.assertIsNone(m["fleiss.B"])

    def test_rater_with_two_kinds_rejected(self):
        rows = [row("c1", "X", "human", {}, []), row("c2", "X", "ai", {}, [])]
        with self.assertRaises(Exception):
            A.Analysis(rows, LIB)


if __name__ == "__main__":
    unittest.main()
