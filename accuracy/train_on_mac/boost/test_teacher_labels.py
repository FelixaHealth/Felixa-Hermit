import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from boost import teacher_labels as TL
from boost._common import HeldOutError, text_hash, read_jsonl
from boost._testutil import item, answer, chat

M = {"T": 2, "I": 4, "E": 6, "tox": [6], "hr": [], "de": []}


class Agree(unittest.TestCase):
    def test_k_of_n_with_tolerance(self):
        s = [M, M, M, {**M, "I": 5}, {**M, "I": 5, "E": 7}]
        marks, score, parts = TL.agree(s, 5, 4, 1, 10)
        self.assertEqual((marks["T"], marks["E"], marks["tox"]), (2, 6, [6]))
        self.assertIn(marks["I"], (4, 5)); self.assertTrue(0.8 <= score <= 1.0)
        self.assertEqual(parts["T"], 1.0)

    def test_too_far_apart_is_rejected(self):
        s = [M, M, {**M, "I": 6}, {**M, "I": 6}, {**M, "I": 5, "E": 7}]
        self.assertIsNone(TL.agree(s, 5, 4, 0, 10)[0])

    def test_high_risk_split_rejects_the_chat(self):
        s = [{**M, "hr": [5]}] * 2 + [M] * 3
        self.assertIsNone(TL.agree(s, 5, 4, 1, 10)[0])           # 3 say calm, 2 say danger: never written as calm
        self.assertEqual(TL.agree([{**M, "hr": [5]}] * 4 + [M], 5, 4, 1, 10)[0]["hr"], [5])

    def test_null_marks_need_k_votes_too(self):
        calm = {"tox": [], "hr": [], "de": []}
        marks, _, _ = TL.agree([calm] * 4 + [M], 5, 4, 1, 10)
        self.assertNotIn("T", marks)
        self.assertIsNone(TL.agree([calm] * 2 + [M] * 3, 5, 4, 1, 10)[0])

    def test_unreadable_samples_count_against(self):
        self.assertIsNone(TL.agree([M, M, M, None, None], 5, 4, 1, 10)[0])
        self.assertIsNotNone(TL.agree([M, M, M, M, None], 5, 4, 1, 10)[0])

    def test_out_of_order_sample_is_unreadable(self):
        self.assertIsNone(TL.agree([M] * 3 + [{"T": 5, "I": 2, "tox": [], "hr": []}] * 2, 5, 4, 1, 10)[0])


class Run(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.out = os.path.join(self.d, "s.jsonl"); self.cache = os.path.join(self.d, "c.jsonl")
        self.calls = 0

    def client(self, system, user, i):
        self.calls += 1
        return answer(M)

    def test_silver_items_are_tagged_and_resumable(self):
        rows = [item("x1", marks={}), item("x2", marks={})]; rows[1]["messages"][0]["text"] = "other"
        st = TL.run(rows, self.client, self.out, self.cache, n=3, k=2, per_minute=0)
        self.assertEqual(st["kept"], 2); self.assertEqual(self.calls, 6)
        got = read_jsonl(self.out)
        for g in got:
            self.assertEqual((g["source"], g["held_out"], g["gold"]), ("silver:teacher", False, False)); self.assertEqual(g["agreement"], 1.0)
        st2 = TL.run(rows, self.client, self.out, self.cache, n=3, k=2, per_minute=0)             # restart: nothing new
        self.assertEqual((st2.get("skipped_done"), self.calls, len(read_jsonl(self.out))), (2, 6, 2))

    def test_cache_survives_a_new_output_file(self):
        rows = [item("x1")]
        TL.run(rows, self.client, self.out, self.cache, n=3, k=2, per_minute=0)
        TL.run(rows, self.client, os.path.join(self.d, "o2.jsonl"), self.cache, n=3, k=2, per_minute=0)
        self.assertEqual(self.calls, 3)

    def test_held_out_never_labelled(self):
        ho = item("h1"); other = item("o1"); other["messages"][0]["text"] = "different"
        dup = {**item("renamed"), "messages": ho["messages"]}
        st = TL.run([ho, other, dup, {**item("flag"), "held_out": True}], self.client, self.out, None, heldout_ids={"h1"}, heldout_hashes={text_hash(ho["messages"])}, n=3, k=2, per_minute=0)
        self.assertEqual(st["skipped_held_out"], 3)       # by id, by flag, and by text under another id
        with self.assertRaises(HeldOutError): TL.label_item({**item("z"), "held_out": True}, self.client, TL.Cache(None), TL.RateLimiter(0), 3, 2, 1)

    def test_duplicate_text_is_labelled_once(self):
        a = item("a"); b = {**item("b"), "messages": a["messages"]}
        st = TL.run([a, b], self.client, self.out, None, n=3, k=2, per_minute=0)
        self.assertEqual((st["kept"], st["skipped_duplicate"]), (1, 1))

    def test_client_errors_and_disagreement_are_counted_not_raised(self):
        def boom(*a): raise RuntimeError("x")
        st = TL.run([item("e")], boom, self.out, None, n=3, k=2, per_minute=0); self.assertEqual(st, {"error": 1})
        flip = iter([answer({"T": 1}), answer({"T": 3}), answer({"T": 5})])
        st = TL.run([item("f")], lambda *a: next(flip), self.out, None, n=3, k=2, tol=0, per_minute=0); self.assertEqual(st, {"rejected": 1})

    def test_bad_k_refused(self):
        with self.assertRaises(ValueError): TL.run([], self.client, self.out, None, n=3, k=4)

    def test_weak_match_is_recorded(self):
        r = item("w"); r["weak_marks"] = {"T": 2, "I": 4, "E": 6, "hr": []}
        TL.run([r], self.client, self.out, None, n=3, k=2, per_minute=0)
        self.assertTrue(read_jsonl(self.out)[0]["weak_match"])


class Limits(unittest.TestCase):
    def test_rate_limiter_spaces_calls(self):
        t = [0.0]; slept = []
        def sleep(s): slept.append(s); t[0] += s
        rl = TL.RateLimiter(30, clock=lambda: t[0], sleep=sleep)       # one call every 2 seconds
        for _ in range(4): rl.wait()
        self.assertAlmostEqual(sum(slept), 6.0)

    def test_cli_client_uses_login_and_stdin(self):
        seen = {}
        class R: returncode = 0; stdout = json.dumps({"result": "ANS"})
        def runner(args, **kw): seen["args"], seen["kw"] = args, kw; return R()
        os.environ["ANTHROPIC_API_KEY"] = "k"
        try:
            out = TL.claude_cli_client("sonnet", exe="claude", runner=runner)("SYS", "1. P1: hi", 0)
        finally: del os.environ["ANTHROPIC_API_KEY"]
        self.assertEqual(out, "ANS")
        self.assertIn("-p", seen["args"]); self.assertEqual(seen["args"][seen["args"].index("--tools") + 1], "")
        self.assertIn("SYS", seen["kw"]["input"]); self.assertNotIn("ANTHROPIC_API_KEY", seen["kw"]["env"]); self.assertEqual(seen["kw"]["env"]["MAX_THINKING_TOKENS"], "0")

    def test_cli_needs_consent(self):
        with self.assertRaises(SystemExit): TL.main(["x.jsonl", "--out", "y.jsonl"])


if __name__ == "__main__":
    unittest.main()
