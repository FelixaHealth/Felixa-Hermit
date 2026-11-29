"""Tests of sample.py with an injected detector and tiny made-up chats. One test runs the real engine detectors on a made-up exchange (skipped if the engine cannot be imported)."""
import json, os, tempfile, unittest
import common as C
from study import sample as S
from study.library import Library

LIB = Library.make({"k1": "gX", "k2": "gX", "k3": "gY", "k4": "gY"})


def chat(i, hits=""):
    """Made-up chat of 5 messages. The first message names the hits the fake detector will report."""
    return {"id": f"orig{i}", "messages": [{"who": "P1" if j % 2 == 0 else "P2", "text": f"n{i} m{j} {('hit ' + hits) if j == 0 and hits else ''}".strip()} for j in range(5)], "source": "sample", "consent": False}


def fake_detect(messages):
    t = messages[0]["text"]
    return set(t.split("hit ")[1].split()) if "hit " in t else set()


def pool():
    """100 chats: k1 in 3, k2 in 10 (2 of them also k3), k3 in 30 (incl. the 2), none in k4, 57 with no hit."""
    rows, n = [], 0
    for h in ["k1"] * 3 + ["k2"] * 8 + ["k2 k3"] * 2 + ["k3"] * 28:
        rows.append(chat(n, h))
        n += 1
    while n < 100:
        rows.append(chat(n))
        n += 1
    return rows


def run(rows=None, **kw):
    args = dict(n_per_pattern=5, n_calm=6, n_random=4, seed=11)
    args.update(kw)
    return S.run(rows or pool(), LIB, detect=fake_detect, **args)


class Sampling(unittest.TestCase):
    def test_targets_and_shortfalls(self):
        res = run()
        rep = res["report"]
        p = rep["patterns"]
        self.assertEqual((p["k1"]["candidates"], p["k1"]["sampled_hits"], p["k1"]["shortfall"]), (3, 3, 2))        # only 3 exist: all taken, shortfall reported
        self.assertIn("fewer candidates", p["k1"]["short_because"])
        self.assertGreaterEqual(p["k2"]["sampled_hits"], 5)
        self.assertEqual(p["k2"]["shortfall"], 0)
        self.assertGreaterEqual(p["k3"]["sampled_hits"], 5)
        self.assertEqual((p["k4"]["candidates"], p["k4"]["sampled_hits"], p["k4"]["shortfall"]), (0, 0, 5))
        self.assertEqual(rep["drawn_as"]["random"], 4)
        calm = [d for d in res["design"] if d["stratum"] == "calm"]
        self.assertGreaterEqual(len(calm), 6)
        self.assertEqual(rep["sample"], len(res["design"]))
        self.assertEqual(len(res["queue"]), len(res["design"]))

    def test_probabilities_and_weights(self):
        res = run()
        for d in res["design"]:
            self.assertTrue(0 < d["probability"] <= 1)
            self.assertAlmostEqual(d["weight"], 1 / d["probability"], places=4)
        # the rare stratum is taken in full: probability 1
        k1 = [d for d in res["design"] if d["stratum"] == "pat:k1"]
        self.assertTrue(k1 and all(d["probability"] > 0.99 for d in k1))
        calm = [d for d in res["design"] if d["stratum"] == "calm"]
        self.assertTrue(all(d["weight"] > 3 for d in calm))                  # 57 calm chats, about 10 drawn: each stands for several

    def test_deterministic_and_seed_dependent(self):
        a, b = run(), run()
        self.assertEqual(a["design"], b["design"])
        self.assertEqual([q["id"] for q in a["queue"]], [q["id"] for q in b["queue"]])
        c = run(seed=12)
        self.assertNotEqual({d["chat_id"] for d in a["design"]}, {d["chat_id"] for d in c["design"]})
        shuffled = list(reversed(pool()))                                      # input order does not matter
        self.assertEqual({d["orig_id"] for d in run(shuffled)["design"]}, {d["orig_id"] for d in a["design"]})

    def test_rater_file_hides_design(self):
        res = run()
        for q in res["queue"]:
            self.assertTrue(q["id"].startswith("s_"))
            for k in ("stratum", "hits", "weight", "probability", "drawn_as", "orig_id", "text_hash"):
                self.assertNotIn(k, q)
            self.assertEqual((q["reader_a"], q["reader_b"], q["a"], q["b"]) [0:2], ("blank", "blank"))
            self.assertNotIn("hit", q["reason"])
            self.assertEqual(len(q["messages"]), 5)
        blob = json.dumps(res["queue"])
        self.assertNotIn("pat:", blob)
        self.assertNotIn("orig", blob)                                          # original ids do not leak into the rater file
        self.assertEqual(len({q["id"] for q in res["queue"]}), len(res["queue"]))
        ids = [q["id"] for q in res["queue"]]
        self.assertNotEqual(ids, sorted(ids, key=lambda i: next(d["stratum"] for d in res["design"] if d["chat_id"] == i)))   # not grouped by stratum

    def test_exclusion_duplicates_limits(self):
        rows = pool()
        excluded = rows[5]
        rows.append(dict(rows[7], id="copy"))                                   # same text as chat 7
        rows.append({"id": "short", "messages": rows[0]["messages"][:2]})
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "train.jsonl")
            C.write_jsonl(p, [excluded])
            h = os.path.join(d, "h.txt")
            open(h, "w").write(C.text_hash(rows[6]["messages"]) + "\n")
            ex = S.load_exclude_hashes([p, h])
        self.assertEqual(len(ex), 2)
        res = S.run(rows, LIB, ex, n_per_pattern=5, n_calm=6, n_random=4, seed=11, detect=fake_detect)
        self.assertEqual(res["report"]["dropped"], {"excluded_hash": 2, "duplicate": 1, "outside_message_limits": 1})
        origs = {d["orig_id"] for d in res["design"]}
        self.assertNotIn("orig5", origs)
        self.assertNotIn("orig6", origs)
        hashes = {d["text_hash"] for d in res["design"]}
        self.assertFalse(hashes & ex)
        self.assertEqual(res["report"]["candidates"], 100 - 2)

    def test_exclusion_ignores_speaker_names_and_case(self):
        rows = pool()
        twin = {"id": "t", "messages": [{"who": "Z", "text": m["text"].upper()} for m in rows[0]["messages"]]}
        self.assertEqual(C.text_hash(twin["messages"]), C.text_hash(rows[0]["messages"]))
        res = S.run(rows, LIB, {C.text_hash(twin["messages"])}, n_per_pattern=5, n_calm=6, n_random=4, seed=1, detect=fake_detect)
        self.assertNotIn("orig0", {d["orig_id"] for d in res["design"]})

    def test_small_pool_does_not_crash(self):
        res = run(pool()[:6], n_random=10, n_calm=10)
        self.assertLessEqual(len(res["design"]), 6)
        res = S.run([], LIB, detect=fake_detect)
        self.assertEqual(res["design"], [])

    def test_report_has_no_chat_text(self):
        res = run()
        md = S.render_report(res["report"], LIB)
        self.assertIn("Shortfalls", md)
        self.assertIn("k4: 0 candidate(s)", md)
        self.assertNotIn(" m0", md)
        self.assertNotIn("orig", md)

    def test_cli_writes_files(self):
        with tempfile.TemporaryDirectory() as d:
            cand = os.path.join(d, "c.jsonl")
            C.write_jsonl(cand, pool())
            import study.sample as mod
            orig = mod.engine_detector
            mod.engine_detector = lambda mc="possible": fake_detect
            try:
                mod.main([cand, "--out-dir", os.path.join(d, "o"), "--n-per-pattern", "3", "--n-calm", "3", "--n-random", "3"])
            finally:
                mod.engine_detector = orig
            for f in ("study_sample.jsonl", "study_design.jsonl", "sample_report.md"):
                self.assertTrue(os.path.getsize(os.path.join(d, "o", f)) > 0)


class RealEngine(unittest.TestCase):
    def test_engine_detector_on_made_up_exchange(self):
        try:
            det = S.engine_detector("possible")
        except Exception as e:                                        # engine not importable here
            self.skipTest(type(e).__name__)
        msgs = [{"who": "P1", "text": "Can we meet tonight?"}, {"who": "P2", "text": "No, not tonight."}, {"who": "P1", "text": "Please, one more time, can we meet?"},
                {"who": "P2", "text": "I said no."}, {"who": "P1", "text": "Please please, come on, tonight?"}, {"who": "P2", "text": "Stop asking."}, {"who": "P1", "text": "Can we meet then tomorrow?"}]
        self.assertIn("pressure_loop", det(msgs))
        calm = [{"who": "P1", "text": "Lunch at noon?"}, {"who": "P2", "text": "Sure, see you there."}, {"who": "P1", "text": "Great."}, {"who": "P2", "text": "Bring the notes."}]
        self.assertEqual(det(calm), set())


if __name__ == "__main__":
    unittest.main()
