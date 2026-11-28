"""Tests of ai_raters.py with injected clients. No Ollama, no network. Chat text here is made up ('line 0' ...); one marker word checks that no text is stored."""
import json, os, tempfile, unittest
import common as C
from study import ai_raters as AR
from study import ratings as R
from study.library import Library, load_engine_library

LIB = Library(["p1", "p2", "p3"], {"p1": "Pattern one", "p2": "Pattern two", "p3": "Pattern three"}, {"p1": "def one", "p2": "def two", "p3": "def three"},
              {"p1": ["Asks", "Says no"], "p2": [], "p3": []}, {"p1": "gX", "p2": "gX", "p3": "gY"})
MARK = "ZXQMARKER"


def items(n=3, source="sample", consent=False):
    return [{"id": f"s{i}", "messages": [{"who": "P1" if j % 2 == 0 else "P2", "text": f"line {i} {j} {MARK}"} for j in range(6)], "source": source, "consent": consent} for i in range(n)]


class Fake:
    """A client that answers by question. Counts calls. mode: 'ok', 'garbage', 'badkey', 'raise'."""

    def __init__(self, mode="ok"):
        self.calls, self.mode = 0, mode

    def __call__(self, system, user):
        self.calls += 1
        if self.mode == "raise":
            raise RuntimeError("boom " + user)                         # an error that echoes chat text
        is_pat = system.startswith("You read a chat between people and decide which")
        if self.mode == "garbage":
            return "I think this is fine"
        if is_pat:
            return '{"patterns": ["zzz"]}' if self.mode == "badkey" else 'Sure. {"patterns": ["p2", "p1"]}'
        return '{"T": 2, "I": 4, "E": 5, "B": null, "toxic": [5], "high_risk": [], "de_escalation": []}'


CFG = {"id": "ai1", "backend": "ollama", "model": "m:1", "temperature": 0}


class Prompts(unittest.TestCase):
    def test_pattern_prompt_lists_all_39(self):
        lib = load_engine_library()
        s = AR.pattern_system(lib)
        for k in lib.keys:
            self.assertIn(f"- {k}:", s)
        self.assertIn("needs a T, an I and an E", s)
        self.assertEqual(s.count("\n- "), 39)

    def test_marks_prompt_is_the_marks_task(self):
        import marks_task as M
        self.assertEqual(AR.marks_system(), M.SYSTEM)

    def test_hash_changes_with_prompt(self):
        a = AR.prompt_hashes(LIB)
        lib2 = Library(LIB.keys, LIB.name_of, {**LIB.definition_of, "p1": "changed"}, LIB.steps_of, LIB.group_of)
        b = AR.prompt_hashes(lib2)
        self.assertEqual(a["marks"], b["marks"])
        self.assertNotEqual(a["patterns"], b["patterns"])
        self.assertEqual(len(a["marks"]), 64)

    def test_parse_patterns(self):
        self.assertEqual(AR.parse_patterns('x {"patterns": ["p2", "p1", "p1"]} y', LIB), ["p1", "p2"])
        self.assertEqual(AR.parse_patterns('{"patterns": []}', LIB), [])
        self.assertEqual(AR.parse_patterns('{"patterns": "none"}', LIB), [])
        for bad in ('{"patterns": ["zzz"]}', 'no json', '{"patterns": "p1"}', '{"x": []}', '{"patterns": [1]}'):
            self.assertIsNone(AR.parse_patterns(bad, LIB), bad)
        lib6 = Library([f"k{i}" for i in range(6)])
        self.assertIsNone(AR.parse_patterns(json.dumps({"patterns": lib6.keys}), lib6))          # more than 5

    def test_config_rules(self):
        self.assertEqual(AR.check_config(CFG)["samples"], 1)
        with self.assertRaises(ValueError):
            AR.check_config({**CFG, "temperature": 0.7})
        with self.assertRaises(ValueError):
            AR.check_config({**CFG, "samples": 3})
        self.assertEqual(AR.check_config({**CFG, "samples": 3, "temperature": 0.7})["samples"], 3)
        with self.assertRaises(ValueError):
            AR.check_config({**CFG, "backend": "magic"})
        self.assertEqual(AR.config_hash(CFG), AR.config_hash({**CFG, "url": "http://other"}))        # same model on another machine
        self.assertNotEqual(AR.config_hash(CFG), AR.config_hash({**CFG, "model": "m:2"}))


class Run(unittest.TestCase):
    def test_rows(self):
        f = Fake()
        rows, stats = AR.run_all(items(), [CFG], LIB, clients={"ai1": f}, date="2026-12-01")
        self.assertEqual(len(rows), 3)
        r = rows[0]
        self.assertEqual((r["kind"], r["rater_id"], r["n_messages"]), ("ai", "ai1", 6))
        self.assertEqual((r["marks"]["T"], r["marks"]["I"], r["marks"]["E"], r["marks"]["tox"]), (1, 3, 4, [4]))              # 1-based answer -> 0-based
        self.assertEqual(r["patterns"], ["p1", "p2"])
        m = r["meta"]
        self.assertEqual((m["model"], m["temperature"], m["date"]), ("m:1", 0, "2026-12-01"))
        self.assertEqual(len(m["prompt_sha256"]["marks"]), 64)
        self.assertEqual(f.calls, 6)
        self.assertEqual(stats[0]["invalid"], {"marks": 0, "patterns": 0})
        ok, rep = R.validate_rows(rows, LIB)
        self.assertEqual(rep["n_ok"], 3)

    def test_invalid_is_counted_and_missing(self):
        rows, stats = AR.run_all(items(), [CFG], LIB, clients={"ai1": Fake("garbage")})
        self.assertEqual(stats[0]["invalid"], {"marks": 3, "patterns": 3})
        self.assertIsNone(rows[0]["marks"])
        self.assertIsNone(rows[0]["patterns"])                       # missing, not 'none'
        self.assertEqual(rows[0]["meta"]["valid_samples"], {"marks": 0, "patterns": 0})
        rows, stats = AR.run_all(items(), [CFG], LIB, clients={"ai1": Fake("badkey")})
        self.assertEqual(stats[0]["invalid"], {"marks": 0, "patterns": 3})
        self.assertIsNone(rows[0]["patterns"])
        self.assertIsNotNone(rows[0]["marks"])

    def test_errors_counted_and_error_text_not_logged(self):
        logs = []
        rows, stats = AR.run_all(items(1), [CFG], LIB, clients={"ai1": Fake("raise")}, log=logs.append)
        self.assertEqual(stats[0]["errors"], 2)
        self.assertEqual(stats[0]["invalid"], {"marks": 1, "patterns": 1})
        self.assertTrue(logs)
        self.assertFalse(any(MARK in x or "line" in x for x in logs))

    def test_cache_resumes(self):
        with tempfile.TemporaryDirectory() as d:
            cp = os.path.join(d, "cache.jsonl")
            f1 = Fake()
            rows1, _ = AR.run_all(items(), [CFG], LIB, cache_path=cp, clients={"ai1": f1})
            f2 = Fake()
            rows2, stats = AR.run_all(items(), [CFG], LIB, cache_path=cp, clients={"ai1": f2})
            self.assertEqual((f1.calls, f2.calls), (6, 0))
            self.assertEqual(stats[0]["cache_hits"], 6)
            self.assertEqual(rows1, rows2)
            # a changed model is a new rater config: nothing is reused
            f3 = Fake()
            AR.run_all(items(), [{**CFG, "model": "m:2"}], LIB, cache_path=cp, clients={"ai1": f3})
            self.assertEqual(f3.calls, 6)
            # one more chat: only its two questions are asked
            f4 = Fake()
            AR.run_all(items(4), [CFG], LIB, cache_path=cp, clients={"ai1": f4})
            self.assertEqual(f4.calls, 2)

    def test_retry_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            cp = os.path.join(d, "c.jsonl")
            AR.run_all(items(1), [CFG], LIB, cache_path=cp, clients={"ai1": Fake("garbage")})
            f = Fake()
            AR.run_all(items(1), [CFG], LIB, cache_path=cp, clients={"ai1": f})
            self.assertEqual(f.calls, 0)                             # invalid answers stay cached (same input, same config, same answer at temperature 0)
            AR.run_all(items(1), [CFG], LIB, cache_path=cp, clients={"ai1": f}, retry_invalid=True)
            self.assertEqual(f.calls, 2)

    def test_no_text_in_cache_or_rows(self):
        with tempfile.TemporaryDirectory() as d:
            cp = os.path.join(d, "c.jsonl")
            rows, stats = AR.run_all(items(), [CFG], LIB, cache_path=cp, clients={"ai1": Fake()})
            blob = open(cp).read() + json.dumps(rows) + json.dumps(stats) + AR.render_stats(stats)
            self.assertNotIn(MARK, blob)
            self.assertNotIn("Sure.", blob)                          # the model's own words are not kept either

    def test_blind_to_extra_fields(self):
        path = None
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "s.jsonl")
            C.write_jsonl(path, [{**it, "stratum": "pat:p1", "hits": ["p1"], "a": {"T": 1}, "weight": 3} for it in items(2)])
            loaded = AR.load_items(path)
        self.assertEqual(set(loaded[0]), {"id", "messages", "source", "consent"})

    def test_samples_majority(self):
        answers = iter(['{"patterns": ["p1"]}', '{"patterns": ["p1", "p2"]}', '{"patterns": ["p3"]}'] * 1)
        marks_answers = iter(['{"T": 2, "I": 4, "E": 5}'] * 3)

        def client(system, user):
            return next(answers) if system.startswith("You read a chat between people and decide") else next(marks_answers)
        rows, stats = AR.run_all(items(1), [{**CFG, "samples": 3, "temperature": 0.7}], LIB, clients={"ai1": client})
        self.assertEqual(rows[0]["patterns"], ["p1"])                # p1 in 2 of 3 samples; p2, p3 in 1 of 3
        self.assertEqual(rows[0]["marks"]["T"], 1)
        self.assertEqual(rows[0]["meta"]["valid_samples"], {"marks": 3, "patterns": 3})
        self.assertEqual(AR.vote_patterns([None, None]), None)
        self.assertEqual(AR.vote_patterns([["a"], []]), [])          # a is in 1 of 2: not more than half

    def test_duplicate_rater_ids_refused(self):
        with self.assertRaises(ValueError):
            AR.run_all(items(1), [CFG, CFG], LIB, clients={"ai1": Fake()})

    def test_rate_limiter(self):
        t = {"now": 0.0}
        slept = []

        def sleep(x):
            slept.append(x)
            t["now"] += x
        lim = AR.RateLimiter(60, clock=lambda: t["now"], sleep=sleep)       # one call a second
        lim.wait()
        lim.wait()
        t["now"] += 0.25
        lim.wait()
        self.assertEqual(len(slept), 2)
        self.assertAlmostEqual(slept[0], 1.0)
        self.assertAlmostEqual(slept[1], 0.75)
        self.assertEqual(AR.RateLimiter(0).gap, 0.0)

    def test_run_all_rate_limits_calls(self):
        t = {"now": 0.0}
        slept = []
        AR.run_all(items(2), [CFG], LIB, clients={"ai1": Fake()}, rate_per_min=120, sleep=lambda x: (slept.append(x), t.update(now=t["now"] + x)), clock=lambda: t["now"])
        self.assertEqual(len(slept), 3)                               # 4 calls, the first needs no wait


class Cloud(unittest.TestCase):
    def test_cloud_refused_without_consent_before_any_call(self):
        f = Fake()
        for backend in ("claude_cli", "openai_compatible"):
            cfg = {"id": "cl", "backend": backend, "model": "x", "url": "http://x"}
            with self.assertRaises(AR.ConsentError):
                AR.make_client(AR.check_config(cfg))
            with self.assertRaises(AR.ConsentError):
                AR.run_all(items(), [CFG, cfg], LIB, clients={"ai1": f, "cl": f})
            self.assertEqual(f.calls, 0)

    def test_cloud_allowed_with_consent_but_real_chats_need_consent(self):
        cfg = {"id": "cl", "backend": "claude_cli", "model": "x"}
        f = Fake()
        its = items(2, "real", False) + items(1, "real", True)
        its[2] = {**its[2], "id": "consented"}
        rows, stats = AR.run_all(its, [cfg], LIB, consent_cloud=True, clients={"cl": f})
        self.assertEqual(stats[0]["skipped_no_consent"], 2)
        self.assertEqual([r["chat_id"] for r in rows], ["consented"])
        self.assertIn("temperature_note", rows[0]["meta"])
        rows, stats = AR.run_all(items(2, "real", False), [CFG], LIB, clients={"ai1": Fake()})       # local backend: no consent needed
        self.assertEqual(len(rows), 2)

    def test_backends_with_injected_transport(self):
        seen = {}

        def post(url, body, headers):
            seen.update(url=url, body=body, headers=headers)
            return {"message": {"content": "ok"}, "choices": [{"message": {"content": "oai"}}]}
        ask = AR.make_client(AR.check_config(CFG), post=post)
        self.assertEqual(ask("SYS", "USER"), "ok")
        self.assertTrue(seen["url"].endswith("/api/chat"))
        self.assertEqual(seen["body"]["options"]["temperature"], 0)
        self.assertEqual(seen["body"]["messages"][0], {"role": "system", "content": "SYS"})
        ask = AR.make_client({"id": "o", "backend": "openai_compatible", "model": "g", "url": "http://h/v1", "temperature": 0, "api_key_env": "NO_SUCH_VAR_X"}, True, post=post)
        self.assertEqual(ask("S", "U"), "oai")
        self.assertEqual(seen["url"], "http://h/v1/chat/completions")
        ran = {}
        ask = AR.make_client({"id": "c", "backend": "claude_cli", "model": "cm"}, True, run=lambda argv, text: ran.update(argv=argv, text=text) or "cli")
        self.assertEqual(ask("S", "U"), "cli")
        self.assertEqual(ran["argv"][:4], ["claude", "-p", "--model", "cm"])
        self.assertEqual(ran["text"], "U")


class Leakage(unittest.TestCase):
    def test_training_overlap_refused(self):
        its = items(3)
        bad = {C.text_hash(its[1]["messages"])}
        f = Fake()
        with self.assertRaises(ValueError):
            AR.run_all(its, [CFG], LIB, clients={"ai1": f}, training_hashes=bad)
        self.assertEqual(f.calls, 0)
        rows, _ = AR.run_all(its, [CFG], LIB, clients={"ai1": f}, training_hashes={"0" * 64})
        self.assertEqual(len(rows), 3)


if __name__ == "__main__":
    unittest.main()
