import json, math, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import active_select as AS, common as C, fixtures_marks as F
from test_corpora import teach_store

CALM = {"tox": [], "hr": [], "de": []}


def pool(n, prefix="p"):
    return {f"{prefix}{k}": {"messages": [{"who": f"P{1 + j % 2}", "text": f"unique {prefix}{k} words {j} zeta{k}x{j}"} for j in range(6)]} for k in range(n)}


class Pieces(unittest.TestCase):
    def test_entropy(self):
        self.assertEqual(AS.norm_entropy([1, 1, 1, 1]), 0.0)
        self.assertAlmostEqual(AS.norm_entropy([1, 2, 3, 4]), 1.0)
        self.assertEqual(AS.norm_entropy([1]), 0.0)

    def test_disagreement_counts_unreadable_answers(self):
        same = [{"T": 1, "I": 2, "E": 3, "tox": [2]}] * 4
        self.assertEqual(AS.disagreement(same)[0], 0.0)
        mixed = [{"T": 1, "I": 2, "tox": [2]}, {"T": 2, "I": 3, "tox": [3]}, None, {"T": 1, "I": 4, "tox": []}]
        s, det = AS.disagreement(mixed)
        self.assertGreater(s, 0.5); self.assertGreater(det["I"], 0.9)

    def test_minhash_similarity(self):
        a = [{"text": "the quick brown fox jumps over the lazy dog today"}]
        b = [{"text": "the quick brown fox jumps over the lazy dog yesterday"}]
        c = [{"text": "completely different words about something else entirely"}]
        self.assertGreater(AS.similarity(AS.minhash(a), AS.minhash(b)), 0.5)
        self.assertLess(AS.similarity(AS.minhash(a), AS.minhash(c)), 0.2)
        self.assertEqual(AS.minhash(a), AS.minhash(a))


class Ranking(unittest.TestCase):
    def test_disagreeing_and_rare_chats_come_first(self):
        p = pool(12)
        agree = [{"T": 1, "I": 2, "E": None, "tox": [2]}] * 4
        samples = {k: list(agree) for k in p}
        samples["p3"] = [{"T": 1, "I": 2, "tox": [2]}, {"T": 2, "I": 4, "tox": [4]}, {"T": 3, "I": 5, "tox": []}, None]          # the samples disagree
        samples["p7"] = [{"T": 1, "I": 2, "E": 4, "B": 5, "tox": [2], "hr": [4]}] * 4                                           # rare: S4 and High Risk
        picks = AS.rank(p, samples, k=4)
        ids = [x["id"] for x in picks]
        self.assertIn("p3", ids[:2]); self.assertIn("p7", ids[:3])
        reasons = {x["id"]: x["reason"] for x in picks}
        self.assertIn("samples disagree", reasons["p3"]); self.assertIn("High Risk", reasons["p7"])
        self.assertEqual(AS.rank(p, samples, k=4), picks)                                                                          # deterministic

    def test_other_reader_disagreement_raises_the_score(self):
        p = pool(6)
        samples = {k: [{"T": 1, "I": 2, "tox": [2]}] * 3 for k in p}
        other = {k: {"T": 1, "I": 2, "tox": [2], "hr": []} for k in p}
        other["p4"] = {"T": 3, "I": 4, "tox": [], "hr": [1]}
        self.assertEqual(AS.rank(p, samples, other, k=1)[0]["id"], "p4")
        self.assertIn("other reader differs", AS.rank(p, samples, other, k=1)[0]["reason"])

    def test_near_duplicates_exact_copies_and_excluded_are_dropped(self):
        p = pool(5)
        p["copy"] = {"messages": p["p0"]["messages"]}                                                                              # exact copy
        near = [dict(m) for m in p["p1"]["messages"]]; near[5] = {"who": "P2", "text": near[5]["text"] + " plus"}
        p["near"] = {"messages": near}
        samples = {k: [{"T": 1, "tox": []}, {"T": 2, "tox": [1]}] for k in p}
        ids = [x["id"] for x in AS.rank(p, samples, k=10, dup=0.5)]
        self.assertFalse({"p0", "copy"} <= set(ids)); self.assertFalse({"p1", "near"} <= set(ids))
        ex = AS.rank(p, samples, k=10, exclude_ids={"p2"}, exclude_hashes={C.text_hash(p["p3"]["messages"])})
        self.assertFalse({"p2", "p3"} & {x["id"] for x in ex})

    def test_chats_outside_teach_limits_are_skipped(self):
        p = {"short": {"messages": [{"who": "A", "text": "one"}]}, "long": {"messages": [{"who": "A", "text": f"w{j}"} for j in range(61)]}}
        self.assertEqual(AS.rank(p, {k: [{}] for k in p}, k=5), [])


class Output(unittest.TestCase):
    def test_queue_items_match_the_teach_format_and_the_dashboard_takes_them(self):
        p = pool(6)
        answers = iter(range(10 ** 6))
        def client(messages, temp):
            n = next(answers)
            return json.dumps({"T": 1 + n % 2, "I": 3, "E": None, "B": None, "toxic": [3], "high_risk": [], "de_escalation": []})
        q = AS.run(p, client, n_samples=4, k=4, source="sample")
        self.assertEqual(len(q), 4)
        for it in q:
            self.assertEqual({"id", "source", "consent", "reader_a", "reader_b", "a", "b", "stages", "messages", "reason", "score"}, set(it))
            self.assertEqual(len(it["stages"]), len(it["messages"])); self.assertEqual(set(it["messages"][0]), {"who", "text", "t"})
            self.assertTrue(it["reason"])
        with tempfile.TemporaryDirectory() as d:
            T = teach_store(d)
            for it in q:
                self.assertTrue(T.add_item(it["id"], it["source"], it["messages"], it["a"], it["b"], it["reader_a"], it["reader_b"], it["consent"], None, stages=it["stages"]))

    def test_other_reader_goes_in_as_reader_b_and_excluded_rows_are_skipped(self):
        p = pool(4)
        client = lambda m, t: json.dumps({"T": 1, "I": 2, "E": None, "B": None, "toxic": [2], "high_risk": [], "de_escalation": []})
        other = {k: {"T": 0, "I": 1, "tox": [1], "hr": []} for k in p}
        ex = [{"id": "p0", "messages": p["p0"]["messages"]}]
        q = AS.run(p, client, 2, 10, other, exclude_rows=ex, prefix="r_")
        self.assertEqual(len(q), 3); self.assertTrue(all(i["id"].startswith("r_") and i["reader_b"] == "other" and i["b"]["I"] == 1 for i in q))
        self.assertNotIn("r_p0", [i["id"] for i in q])

    def test_stages_from_marks(self):
        self.assertEqual(AS.stages_from_marks({"T": 1, "I": 2, "E": 4}, 6), [0, 1, 2, 2, 3, 3])


if __name__ == "__main__":
    unittest.main()
