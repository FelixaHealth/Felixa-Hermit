"""Tests of report.py on made-up ratings (positions and keys only)."""
import json, os, tempfile, unittest
import common as C
from study import report as RP
from study import ratings as R
from study.test_agreement import LIB, synthetic


def design_for(rows):
    chats = sorted({r["chat_id"] for r in rows})
    return [{"chat_id": c, "stratum": "a" if i % 2 else "b", "weight": 1.0 + (i % 3)} for i, c in enumerate(chats)]


class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, _ = R.validate_rows(synthetic(), LIB)
        cls.rep = RP.build(cls.rows, LIB, n_boot=60, seed=4)
        cls.md = RP.render_md(cls.rep, LIB)

    def test_verdicts(self):
        ni = self.rep["noninferiority"]
        self.assertEqual(ni["AH:AI-bad"]["pos.TIE.within1"]["verdict"], "inferior")
        self.assertIn(ni["AH:AI-good"]["pos.TIE.within1"]["verdict"], ("non-inferior", "inconclusive"))
        self.assertFalse(self.rep["overall"]["agreement_shown"])           # the bad AI rater fails
        self.assertIn("Agreement is NOT shown", self.md)
        self.assertEqual(self.rep["overall"]["tests"], 8)

    def test_good_rater_alone(self):
        rep = RP.build(self.rows, LIB, primary_ai=["AI-good"], n_boot=500, seed=4)       # p cannot go below 1/(n_boot+1); Holm over 4 tests
        self.assertEqual(rep["overall"]["tests"], 4)
        v = rep["noninferiority"]["AH:AI-good"]["pos.TIE.within1"]
        self.assertEqual(v["verdict"], "non-inferior")
        self.assertIsNotNone(v["p_holm"])
        self.assertGreaterEqual(v["p_holm"], v["p"])

    def test_margin_override(self):
        rep = RP.build(self.rows, LIB, delta=0.0001, primary_ai=["AI-good"], n_boot=40, seed=4)
        self.assertEqual(rep["settings"]["delta"]["stage.wkappa"], 0.0001)

    def test_markdown_tables_and_no_ids(self):
        for s in ("## Primary tests", "## Escalation points (H1)", "Pattern naming, 39 patterns", "Pattern naming, 6 effect groups", "## Pairwise matrices", "leave one human rater out",
                  "| p1 ", "Weighted kappa, running stage"):
            self.assertIn(s, self.md)
        self.assertNotIn("c00", self.md)                                   # chat ids stay out of the markdown
        self.assertNotIn("c01", self.md)

    def test_low_n_marks(self):
        self.assertNotIn("**low n**", self.md)                             # 40 chats overlap
        rep = RP.build(self.rows, LIB, n_boot=30, seed=1, min_chats=100)
        self.assertIn("**low n**", RP.render_md(rep, LIB))
        # per-pattern: p4 is named in only a few chats by the bad AI and in none by humans
        self.assertTrue(self.rep["low_n"]["patterns"]["p4"]["HH"])
        self.assertIn("p4 (low n)", self.md)
        self.assertFalse(self.rep["low_n"]["patterns"]["p1"]["HH"])

    def test_data_table_and_confusion(self):
        d = self.rep["data"]
        self.assertEqual((d["n_chats"], d["humans"], d["ais"]), (40, ["H1", "H2", "H3"], ["AI-bad", "AI-good"]))
        self.assertEqual(d["min_overlap_by_class"]["HH"], 40)
        self.assertTrue(self.rep["confusion"]["AH"])
        json.dumps(RP._jsonable(self.rep))                                 # serialisable

    def test_sensitivity_and_weights(self):
        self.assertEqual(set(self.rep["sensitivity"]["leave_one_human_out"]), {"H1", "H2", "H3"})
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "design.jsonl")
            C.write_jsonl(p, design_for(self.rows))
            rep = RP.build(self.rows, LIB, p, primary_ai=["AI-good"], n_boot=40, seed=2)
            self.assertIsNotNone(rep["sensitivity"]["weighted"])
            self.assertIn("re-weighted", RP.render_md(rep, LIB))
            w, s = RP.load_design(p)
            self.assertEqual(len(w), 40)
            self.assertEqual(set(s.values()), {"a", "b"})

    def test_missing_ai_answers_are_reported_not_hidden(self):
        rows = [dict(r) for r in self.rows]
        for r in rows:
            if r["rater_id"] == "AI-bad" and r["chat_id"] < "c10":
                r["marks"] = None
        rep = RP.build(rows, LIB, n_boot=30, seed=1)
        self.assertEqual(rep["data"]["raters"]["AI-bad"]["marks_missing"], 10)
        self.assertEqual(rep["data"]["min_overlap_by_class"]["AH"], 40)    # patterns still answered; marks pairs use fewer chats
        self.assertLess(rep["point"]["AH"]["n.marks"], 40)

    def test_engine_is_exploratory_not_primary(self):
        eng = []
        for r in self.rows:
            if r["rater_id"] == "H1":
                eng.append({**r, "rater_id": "engine-fem", "kind": "ai", "patterns": None, "meta": {"exploratory": True}})
        rep = RP.build(self.rows + eng, LIB, primary_ai=["AI-good"], n_boot=40, seed=1)
        self.assertEqual(rep["data"]["ais"], ["AI-bad", "AI-good"])        # the engine is not in the main analysis
        self.assertEqual(set(rep["noninferiority"]), {"AH:AI-good"})
        self.assertEqual(rep["exploratory"]["raters"], ["engine-fem"])
        self.assertIsNotNone(rep["exploratory"]["point"]["AH:engine-fem"]["pos.E.within1"])
        self.assertIn("Exploratory: the engine's red flag", RP.render_md(rep, LIB))
        self.assertIsNone(RP.build(self.rows, LIB, n_boot=20, seed=1)["exploratory"])

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            h, a = os.path.join(d, "h.jsonl"), os.path.join(d, "a.jsonl")
            C.write_jsonl(h, [r for r in self.rows if r["kind"] == "human"])
            C.write_jsonl(a, [r for r in self.rows if r["kind"] == "ai"])
            import study.report as mod
            orig = mod.load_engine_library
            mod.load_engine_library = lambda: LIB
            try:
                mod.main(["--ratings", h, a, "--out", os.path.join(d, "o"), "--n-boot", "20"])
            finally:
                mod.load_engine_library = orig
            rep = json.load(open(os.path.join(d, "o", "report.json")))
            self.assertIn("noninferiority", rep)
            self.assertTrue(open(os.path.join(d, "o", "report.md")).read().startswith("# Study report"))


if __name__ == "__main__":
    unittest.main()
