import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C, build_curriculum as BC, external_corpora as X, fixtures_marks as F
from marks_task import SYSTEM

MAP, MH = X.load_mapping()


def weak_rows(n_derailed=30, n_calm=30, corpus="cga_wiki", n_hr=0):
    items = []
    for k in range(n_derailed):
        items.append(X.make_item(corpus, f"d{k}", [("A", f"{corpus} d{k} a"), ("B", f"sure {k}"), ("A", f"{corpus} d{k} attack"), ("B", f"{corpus} d{k} fire")], {2, 3}, MAP["rules"]))
    for k in range(n_calm):
        items.append(X.make_item(corpus, f"c{k}", [("A", f"{corpus} c{k} a"), ("B", f"{corpus} c{k} b"), ("A", f"{corpus} c{k} c")], set(), MAP["rules"]))
    for k in range(n_hr):
        items.append(X.make_item(corpus, f"h{k}", [("A", f"{corpus} h{k} a"), ("B", f"{corpus} h{k} b")], set(), MAP["rules"], toxic={1}, hr={1}, derive=False, tie_i=1))
    return [r for it in items for r in X.to_rows(it, MH)]


def read(d, rel):
    return [json.loads(x) for x in open(os.path.join(d, rel))]


class Build(unittest.TestCase):
    def setUp(self):
        self.gold = F.mixed_rows(14, 6, 4, False)
        self.held = F.mixed_rows(6, 3, 1, True, "h")

    def build(self, d, weak=None, **kw):
        return BC.build(self.gold, weak if weak is not None else weak_rows(60, 60, n_hr=20), self.held, d, **kw)

    def test_stages_shares_and_order(self):
        with tempfile.TemporaryDirectory() as d:
            man = self.build(d)
            s0, s1 = read(d, "stage0/train.jsonl"), read(d, "stage1/train.jsonl")
            v0, v1 = read(d, "stage0/valid.jsonl"), read(d, "stage1/valid.jsonl")
            n_gold = man["counts"]["gold_train_items"]
            self.assertEqual(len(s1), 3 * n_gold)                                                      # gold repeated x3
            self.assertLessEqual(man["shares"]["weak_of_all_training_examples"], 0.6 + 1e-9)
            self.assertEqual(len(s0), int(0.6 / 0.4 * len(s1)))                                        # filled to the cap: enough weak data was offered
            self.assertEqual(v0, v1); self.assertEqual(len(v0), man["counts"]["valid"])
            self.assertTrue(all(e["messages"][0]["content"] == SYSTEM for e in s0 + s1 + v0))
            gold_text = {e["messages"][1]["content"] for e in s1 + v0}
            self.assertFalse(any("weak" in t or "cga_wiki" in t for t in gold_text))                   # validation and stage 1 hold gold only
            self.assertTrue(any("cga_wiki" in e["messages"][1]["content"] for e in s0))
            self.assertEqual(man["mapping_hashes"], [MH]); self.assertEqual(man["licences"]["cga_wiki"], "UNVERIFIED")
            for rel, h in man["files"].items():
                self.assertEqual(h, C.sha256_file(os.path.join(d, rel)))
            self.assertEqual(sorted(man["files"]), ["stage0/train.jsonl", "stage0/valid.jsonl", "stage1/train.jsonl", "stage1/valid.jsonl"])

    def test_weak_is_balanced_calm_and_escalated_by_kind(self):
        with tempfile.TemporaryDirectory() as d:
            man = self.build(d, weak=weak_rows(40, 40, n_hr=40), weak_max_share=0.5)
            k = man["weak_by_kind"]
            self.assertTrue({"calm", "derailed", "high_risk"} <= set(k))
            self.assertAlmostEqual(k["calm"] / sum(k.values()), 0.4, delta=0.05)
            self.assertAlmostEqual(k["derailed"], k["high_risk"], delta=2)

    def test_deterministic(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            self.build(a, seed=3); self.build(b, seed=3)
            self.assertEqual(open(os.path.join(a, "stage0/train.jsonl")).read(), open(os.path.join(b, "stage0/train.jsonl")).read())
            self.assertEqual(json.load(open(os.path.join(a, "manifest.json"))), json.load(open(os.path.join(b, "manifest.json"))))

    def test_zero_weak_cap(self):
        with tempfile.TemporaryDirectory() as d:
            man = self.build(d, weak_max_share=0.0)
            self.assertEqual(man["counts"]["stage0_train"], 0)

    def test_water_fill(self):
        self.assertEqual(BC.water_fill({"a": 100, "b": 100}, {"a": 0.4, "b": 0.6}, 50), {"a": 20, "b": 30})
        self.assertEqual(BC.water_fill({"a": 5, "b": 100}, {"a": 0.5, "b": 0.5}, 50), {"a": 5, "b": 45})      # a short kind hands its share on

    def test_dedupe_against_gold_and_between_weak(self):
        g = F.rows_for(F.make_ids(1, False, "z")[0], F.ESC)
        copy_of_gold = [dict(r, id="weak:x:1", source="weak:x", weak=True, mapping_hash=MH, tie_known=True, unsure=[]) for r in g]
        w = weak_rows(5, 5)
        dup = [dict(r, id=r["id"] + "-again") for r in w]
        with tempfile.TemporaryDirectory() as d:
            man = BC.build(self.gold + g, w + dup + copy_of_gold, self.held, d)
            self.assertEqual(man["dropped"]["weak_copy_of_gold"], 1); self.assertEqual(man["dropped"]["weak_duplicate"], 10)

    def test_tie_unknown_weak_items_are_dropped_by_default(self):
        it = X.make_item("civil_comments", "1", [("A", "u p"), ("B", "u c")], set(), MAP["rules"], toxic={1}, derive=False)
        self.assertFalse(it["tie_known"])
        with tempfile.TemporaryDirectory() as d:
            man = BC.build(self.gold, X.to_rows(it, MH) + weak_rows(5, 5), self.held, d)
            self.assertEqual(man["dropped"]["weak_tie_unknown"], 1)


class Refusals(unittest.TestCase):
    def setUp(self):
        self.gold = F.mixed_rows(10, 4, 2, False)
        self.held = F.mixed_rows(4, 2, 0, True, "h")
        self.weak = weak_rows(6, 6)

    def fails(self, gold=None, weak=None, held=None, **kw):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(SystemExit) as e:
                BC.build(gold if gold is not None else self.gold, weak if weak is not None else self.weak, held if held is not None else self.held, d, **kw)
            self.assertFalse(os.path.exists(os.path.join(d, "manifest.json")), "nothing may be written")
            return str(e.exception)

    def test_held_out_row_in_training_file(self):
        self.assertIn("held-out", self.fails(gold=self.gold + self.held[:2]))

    def test_gold_id_that_hashes_into_held_out(self):
        bad = F.rows_for(F.make_ids(1, True, "q")[0], F.ESC, held=False)
        self.assertIn("hashes into the held-out set", self.fails(gold=self.gold + bad))

    def test_held_out_id_inside_the_training_data(self):
        again = [dict(r, held_out=False, id=self.held[0]["id"], messages=F.chat("other")) for r in self.held[:2]]
        w = [dict(r, id=self.held[0]["id"]) for r in self.weak[:2]]
        self.assertIn("held-out id", self.fails(weak=self.weak + w))

    def test_weak_text_equal_to_heldout_text(self):
        leak = [dict(r, id="weak:y:1", source="weak:y", weak=True, mapping_hash=MH, tie_known=True, unsure=[], held_out=False) for r in self.held[:2]]
        self.assertIn("same text as a held-out item", self.fails(weak=self.weak + leak))

    def test_weak_text_equal_after_normalising(self):
        r = dict(self.held[0]); r2 = dict(self.held[1])
        msgs = [{"who": "P1", "text": m["text"].upper() + "!!"} for m in r["messages"]]
        leak = [dict(x, messages=msgs, id="weak:y:1", source="weak:y", weak=True, mapping_hash=MH, tie_known=True, unsure=[], held_out=False) for x in (r, r2)]
        self.assertIn("same text as a held-out item", self.fails(weak=self.weak + leak))

    def test_weak_row_must_be_flagged_weak(self):
        self.assertIn("not a weak row", self.fails(weak=[dict(self.weak[0], weak=False)] + self.weak[1:]))
        self.assertIn("not a weak row", self.fails(weak=[dict(self.weak[0], held_out=True)] + self.weak[1:]))

    def test_cli_needs_heldout_unless_told(self):
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "g.jsonl"); C.write_jsonl(p, self.gold)
            r = subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_curriculum.py"), p, "--out", d], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0); self.assertIn("--heldout", r.stderr)


class TeachWeakItems(unittest.TestCase):
    """Public-corpus items rated in the Teach page are gold only through consensus; benchmark items never train."""
    def test_consensus_gates_teach_weak_and_benchmark(self):
        wid = X.teach_id("weak_", "cga_wiki", "a", False)
        wid2 = X.teach_id("weak_", "cga_wiki", "b", False)
        bid = X.teach_id("bench_", "cga_wiki", "c", True)
        plain = F.mixed_rows(10, 4, 2, False)
        gold = plain + F.rows_for(wid, F.ESC) + F.rows_for(wid2, F.ESC) + F.rows_for(bid, F.ESC)
        cons = [dict(r, consensus={"method": "majority", "raters": 2, "agreement": 1.0}) for r in F.rows_for(wid, F.ESC)]
        gold_rows, rep = BC.prepare_gold([r for r in gold if r["id"] != bid], cons, C.HELD_OUT_SHARE)
        ids = {r["id"] for r in gold_rows}
        self.assertIn(wid, ids); self.assertNotIn(wid2, ids)                                       # one rater only: not gold
        self.assertEqual(rep["teach_weak_without_consensus"], 2); self.assertEqual(rep["consensus_rows_used"], 2)
        # a bench_ id never trains (it normally sits in the held-out export, so this only guards a wrong export)
        self.assertEqual(sum(r["id"].startswith("bench_") for r in BC.prepare_gold([dict(r, held_out=False) for r in F.rows_for(bid, F.ESC)], None, 0.0)[0]), 0)


class ResearchOnly(unittest.TestCase):
    """The lab's rows alone are enough to build a run."""
    def test_research_rows_train_without_training_lab_items(self):
        rows = [{"id": f"res-1-{i}-1", "block": "tie", "source": "sample", "held_out": False, "messages": [{"who": "P1", "text": f"fine {i}."}, {"who": "P2", "text": "no."}],
                 "target": {"T": 0, "I": None, "E": None, "B": None}, "research": {"answers": [{}, {}], "de": []}} for i in range(12)]
        with tempfile.TemporaryDirectory() as d:
            man = BC.build([], [], [], d, research_rows=rows)
            self.assertEqual(man["counts"]["research_train"] + man["counts"]["research_valid"], 12)
            with open(os.path.join(d, "stage1", "train.jsonl")) as f:
                self.assertNotIn("toxic", f.read())


if __name__ == "__main__":
    unittest.main()
