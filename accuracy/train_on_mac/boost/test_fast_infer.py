import json, os, sys, threading, time, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from boost import fast_infer as F, quant_compare as Q
from boost._common import SYSTEM
from boost._testutil import chat, answer
from marks_task import to_answer

GOLD = {"T": 2, "I": 4, "E": 6, "tox": [6], "hr": []}


def conforms(value, schema) -> bool:
    """Tiny JSON-schema check, enough for the marks schema (object, array, integer, null, min, max, required, additionalProperties)."""
    t = schema.get("type")
    types = t if isinstance(t, list) else [t]
    if value is None: return "null" in types
    if isinstance(value, bool): return False
    if isinstance(value, int): return "integer" in types and schema.get("minimum", value) <= value <= schema.get("maximum", value)
    if isinstance(value, list):
        return "array" in types and len(value) <= schema.get("maxItems", 10 ** 9) and all(conforms(v, schema["items"]) for v in value)
    if isinstance(value, dict):
        if schema.get("additionalProperties") is False and set(value) - set(schema["properties"]): return False
        return all(k in value for k in schema["required"]) and all(conforms(v, schema["properties"][k]) for k, v in value.items())
    return False


def fake_client(answers=None, delay=0.0, fail_every=0):
    state = {"n": 0}; lock = threading.Lock(); seen = []
    def call(req):
        with lock: state["n"] += 1; k = state["n"]; seen.append(req)
        if delay: time.sleep(delay)
        if fail_every and k % fail_every == 0: raise ConnectionError("down")
        txt = answers(req) if answers else answer(GOLD)
        return {"message": {"content": txt}, "eval_count": 40, "eval_duration": 500_000_000, "prompt_eval_count": 700}
    call.seen = seen
    return call


class Request(unittest.TestCase):
    def test_request_has_every_speed_option(self):
        r = F.build_request("hermit-marks", chat(10))
        self.assertEqual((r["model"], r["stream"], r["keep_alive"]), ("hermit-marks", False, "30m"))
        o = r["options"]
        self.assertEqual((o["temperature"], o["seed"], o["top_k"]), (0.0, 7, 1)); self.assertEqual(o["num_predict"], F.num_predict_for(10))
        self.assertIn(o["num_ctx"], F.CTX_BUCKETS)
        self.assertEqual([m["role"] for m in r["messages"]], ["system", "user"]); self.assertEqual(r["messages"][0]["content"], SYSTEM)
        self.assertNotIn("format", F.build_request("m", chat(10), use_schema=False))

    def test_schema_accepts_good_answers_and_rejects_shape_errors(self):
        s = F.marks_schema(10)
        for marks in (GOLD, {}, {"T": 1, "I": 1, "E": 1, "B": 9, "tox": [1, 2], "hr": [3], "de": [], "I_more": [2]}):
            self.assertTrue(conforms(json.loads(to_answer(marks)), s), marks)
        for bad in ({"T": 11, "I": None, "E": None, "B": None, "toxic": [], "high_risk": [], "de_escalation": []},
                    {"T": 1, "I": None, "E": None, "B": None, "toxic": [0], "high_risk": [], "de_escalation": []},
                    {"T": 1, "I": None, "E": None, "B": None, "toxic": [], "high_risk": []},
                    {"T": "1", "I": None, "E": None, "B": None, "toxic": [], "high_risk": [], "de_escalation": []},
                    {**json.loads(to_answer({})), "extra": 1}):
            self.assertFalse(conforms(bad, s), bad)

    def test_context_is_bucketed_and_grows_with_the_chat(self):
        small = F.build_request("m", chat(5))["options"]["num_ctx"]; big = F.build_request("m", [{"who": "P1", "text": "x" * 400}] * 60)["options"]["num_ctx"]
        self.assertTrue(small <= big); self.assertIn(big, F.CTX_BUCKETS + (20480, 24576))
        self.assertGreaterEqual(big, F.est_tokens("x" * 400 * 60))
        self.assertGreater(F.build_request("m", chat(100))["options"]["num_predict"], F.build_request("m", chat(5))["options"]["num_predict"])
        self.assertLessEqual(F.num_predict_for(10 ** 6), 1024)

    def test_system_prompt_is_the_shared_prefix(self):
        reqs = [F.build_request("m", chat(n)) for n in (4, 9, 15)]
        self.assertTrue(F.shared_prefix_ok(reqs))
        self.assertFalse(F.shared_prefix_ok(reqs + [F.build_request("m", chat(4), system="other")]))

    def test_recommendations_are_marked_unverified(self):
        self.assertEqual(F.speculative_recommendation()["status"], "unverified"); self.assertIn("OLLAMA_NUM_PARALLEL", F.server_env_recommendation(4))
        self.assertEqual(F.server_env_recommendation(6)["OLLAMA_NUM_PARALLEL"], "6")


class Batch(unittest.TestCase):
    def test_results_keep_input_order_and_failures_are_rows(self):
        chats = [chat(n) for n in (4, 12, 6, 9, 5, 7)]
        def by_len(req):
            n = len(req["messages"][1]["content"].splitlines())
            return answer({"T": 1, "tox": [n - 1], "hr": []})
        rows = F.run_batch(fake_client(by_len), chats, "m", workers=3)
        self.assertEqual([r["marks"]["tox"] for r in rows], [[len(c) - 1] for c in chats])
        rows = F.run_batch(fake_client(fail_every=2), chats, "m", workers=1)
        self.assertEqual(sum(r["error"] == "ConnectionError" for r in rows), 3); self.assertTrue(all(r["marks"] is None for r in rows if r["error"]))

    def test_chats_are_sent_grouped_by_context_size(self):
        big = [{"who": "P1", "text": "y" * 300}] * 40
        c = fake_client(); F.run_batch(c, [chat(4), big, chat(5), big, chat(6)], "m", workers=1)
        ctx = [r["options"]["num_ctx"] for r in c.seen]
        self.assertEqual(ctx, sorted(ctx))                                       # one reload at most between sizes

    def test_benchmark_reports_speed_and_validity(self):
        chats = [chat(8)] * 8
        b1 = F.benchmark(fake_client(delay=0.02), chats, "m", workers=1); b4 = F.benchmark(fake_client(delay=0.02), chats, "m", workers=4)
        self.assertEqual((b1["chats"], b1["invalid_json_rate"], b1["errors"]), (8, 0.0, 0)); self.assertEqual(b1["tokens_per_s"], 80.0)       # 40 tokens in 0.5 s
        self.assertGreater(b4["chats_per_min"], 1.8 * b1["chats_per_min"]); self.assertEqual(b1["mean_answer_tokens"], 40.0)
        bad = F.benchmark(fake_client(answers=lambda r: "not json"), chats, "m")
        self.assertEqual(bad["invalid_json_rate"], 1.0)
        order = F.benchmark(fake_client(answers=lambda r: '{"T": 5, "I": 2}'), chats, "m")
        self.assertEqual((order["invalid_json_rate"], order["bad_order_rate"]), (0.0, 1.0))

    def test_benchmark_with_injected_clock(self):
        t = [0.0]
        def clock(): t[0] += 0.5; return t[0]
        b = F.benchmark(fake_client(), [chat(8)] * 2, "m", workers=1, clock=clock)
        self.assertGreater(b["wall_s"], 0); self.assertEqual(b["latency_p50_s"], 0.5)


class QuantCompare(unittest.TestCase):
    def rows(self):
        msgs = chat(10)
        mk = lambda i, tie, th: [{"id": i, "block": "tie", "messages": msgs, "target": tie}, {"id": i, "block": "th", "messages": msgs, "target": th}]
        return mk("a", {"T": 1, "I": 3, "E": 5}, {"tox": [5], "hr": []}) + mk("b", {"T": 1, "I": 3, "E": 5}, {"tox": [5], "hr": [4]}) + mk("c", {"T": 2, "I": 4}, {"tox": [], "hr": []})

    def client(self, quality):
        """Per tag: how many chats it answers right, plus a speed. quality tag -> (hit list, tokens/s via eval fields)."""
        def call(tag, req):
            hits, dur = quality[tag]
            time.sleep(dur / 1e10)                                                  # a slower tag takes longer in wall-clock time too
            ans = {"T": 0, "I": 2, "E": 4, "tox": [4], "hr": [4]} if hits else {"T": 0, "I": 9, "tox": [], "hr": []}
            return {"message": {"content": to_answer(ans)}, "eval_count": 40, "eval_duration": dur}
        return call

    def test_table_and_pick(self):
        rows = Q.compare(self.rows(), ["q8", "q4", "q2"], self.client({"q8": (True, 800_000_000), "q4": (True, 400_000_000), "q2": (False, 200_000_000)}), workers=1)
        self.assertEqual([r["tag"] for r in rows], ["q8", "q4", "q2"]); self.assertEqual(rows[0]["chats"], 3)
        self.assertEqual(rows[0]["hr_recall_pct"], 100.0); self.assertEqual(rows[2]["hr_recall_pct"], 0.0)
        self.assertEqual(rows[1]["tokens_per_s"], 100.0)
        self.assertIn("q4", Q.table(rows))
        self.assertEqual(Q.pick(rows, 1.0)["tag"], "q4")                         # q4 matches q8 and is faster; q2 is faster but loses High Risk
        self.assertIsNone(Q.pick([], 1.0))


if __name__ == "__main__":
    unittest.main()
