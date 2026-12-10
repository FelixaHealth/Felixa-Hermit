import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C, dev_set as D, dev_eval as DE
from marks_task import to_answer
from test_dev_set import Split


def setup(d, target=12):
    it = Split().items()
    D.write_split(it, d, {"n_input": 24, "agreement_rate": 1.0}, None, today="2026-11-29", dev_target=target)
    rows = C.read_jsonl(os.path.join(d, "dev_silver.jsonl"))
    gold = {i["id"]: i["marks"] for i in it}
    return rows, gold


def perfect(gold):
    def ask(messages, temperature):
        return to_answer(gold[messages[0]["text"].split()[1]])
    return ask


class DevEval(unittest.TestCase):
    def test_report_with_four_readers_side_by_side(self):
        with tempfile.TemporaryDirectory() as d:
            rows, gold = setup(d)
            ids = {r["id"] for r in rows}
            calm_client = lambda m, t: to_answer({"tox": [], "hr": [], "de": []})
            rules = lambda m: {"fem": [0, 0, 1, 2, 2, 3, 3, 3], "tox": [3], "hr": []}
            readers = [("perfect", "client", perfect(gold)), ("silent", "client", calm_client), ("junk", "client", lambda m, t: "no idea"), ("rules", "rules", rules)]
            rep = DE.run(rows, readers, os.path.join(d, "out"), n_boot=50, seed=1, dev_sha="ab" * 32, date="2026-11-29")
            self.assertEqual(rep["label"], "SILVER: development signal only")
            r = rep["readers"]
            self.assertEqual(r["perfect"]["metrics"]["T_exact"]["value"], 1.0); self.assertEqual(r["perfect"]["metrics"]["hr_recall"]["value"], 1.0)
            self.assertEqual(r["perfect"]["metrics"]["false_alarms_per_100_calm"]["value"], 0.0)
            self.assertEqual(r["silent"]["metrics"]["hr_recall"]["value"], 0.0); self.assertEqual(r["junk"]["metrics"]["invalid_json_rate"]["value"], 1.0)
            self.assertGreater(r["rules"]["metrics"]["false_alarms_per_100_calm"]["value"], 0)       # rules say S1..S3 on calm chats
            self.assertEqual(set(r["perfect"]["dev_strata"]), {"calm", "tie", "toxic", "high_risk", "group3+"})
            self.assertIsNotNone(r["perfect"]["mean_seconds_per_chat"])
            md = open(os.path.join(d, "out", "report.md")).read()
            self.assertTrue(md.startswith("# SILVER: development signal only"))
            for name in ("perfect", "silent", "junk", "rules", "Mean seconds per chat", "False alarms /100 calm msgs"):
                self.assertIn(name, md)
            self.assertEqual(json.load(open(os.path.join(d, "out", "report.json")))["label"], "SILVER: development signal only")
            self.assertNotIn("chat Z", md)                                                            # no chat text in the report
            self.assertEqual(len(ids), 12)

    def test_failed_calls_and_engine_count_as_unreadable(self):
        with tempfile.TemporaryDirectory() as d:
            rows, _ = setup(d)
            def boom(m, t):
                raise RuntimeError("down")
            def dead(m):
                raise RuntimeError("down")
            rep = DE.run(rows, [("boom", "client", boom), ("rules", "rules", dead)], os.path.join(d, "o"), n_boot=20)
            self.assertEqual(rep["readers"]["boom"]["metrics"]["invalid_json_rate"]["value"], 1.0)
            self.assertEqual(rep["readers"]["rules"]["metrics"]["invalid_json_rate"]["value"], 1.0)

    def test_claude_client_caches_and_keeps_seconds(self):
        with tempfile.TemporaryDirectory() as d:
            calls = []
            def cli(system, user, idx):
                calls.append(1)
                return '{"T": null, "I": null, "E": null, "B": null, "toxic": [], "high_risk": [], "de_escalation": []}'
            c = DE.claude_client("haiku", os.path.join(d, "new_dir", "c.jsonl"), cli)
            msgs = [{"who": "A", "text": "hello"}, {"who": "B", "text": "hi"}]
            t = DE.Timed(c)
            t(msgs, 0); t(msgs, 0)
            self.assertEqual(len(calls), 1); self.assertEqual(len(t.seconds), 2); self.assertEqual(t.seconds[0], t.seconds[1])

    def test_frozen_dev_file_is_checked_by_the_command(self):
        with tempfile.TemporaryDirectory() as d:
            setup(d)
            args = ["--dev", os.path.join(d, "dev_silver.jsonl"), "--manifest", os.path.join(d, "dev_manifest.json"), "--rules", "--out", os.path.join(d, "o")]
            open(os.path.join(d, "dev_silver.jsonl"), "a").write("\n")
            with self.assertRaises(SystemExit):
                DE.main(args)
            with self.assertRaises(SystemExit):
                DE.main([])                                                                           # no reader chosen


if __name__ == "__main__":
    unittest.main()
