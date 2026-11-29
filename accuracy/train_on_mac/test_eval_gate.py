import json, os, random, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C, scoring as S, eval_report as ER, gate as G, fixtures_marks as F
from marks_task import to_answer


def gold_marks(row_marks):
    t, th = row_marks["tie"], row_marks["th"]
    m = {k: t[k] for k in "TIEB" if t.get(k) is not None}
    m.update(tox=th["tox"], hr=th["hr"], de=th["de"])
    return m


def client_for(rows, change=lambda iid, m: m, garbage=()):
    """Fake model: answers with the gold marks, changed by `change(item_id, marks)`. Ids in `garbage` get unreadable text."""
    gold = {}
    for r in rows:
        gold.setdefault(r["id"], {})[r["block"]] = r["target"]
    def ask(messages, temperature):
        iid = messages[0]["text"].split()[1]
        if iid in garbage:
            return "I cannot say"
        return to_answer(change(iid, gold_marks(gold[iid])))
    return ask


def heldout(n_esc=20, n_calm=10, n_hr=10):
    return F.mixed_rows(n_esc, n_calm, n_hr, True)


class Metrics(unittest.TestCase):
    def test_counts_and_metrics(self):
        gold = {"T": 1, "I": 3, "E": 5, "tox": [3, 5], "hr": [], "de": []}
        pred = {"T": 2, "I": 3, "E": 8, "tox": [3], "hr": [4], "de": []}
        m = S.metrics_from_counts(S.chat_stats(gold, pred, 10))
        self.assertEqual((m["T_exact"], m["T_within1"], m["E_within2"], m["E_within1"]), (0, 1, 0, 0))
        self.assertEqual((m["tox_precision"], m["tox_recall"]), (1.0, 0.5)); self.assertEqual(m["hr_precision"], 0.0)
        self.assertEqual(m["lead_mean"], 1)                                                  # first gold Toxic at 3, model's first T at 2
        self.assertEqual(m["early_rate"], 1.0)

    def test_calm_false_alarms_and_invalid(self):
        calm = {"tox": [], "hr": [], "de": []}
        c1 = S.chat_stats(calm, {"tox": [1], "T": 0, "de": [2]}, 10)                           # T and D are not alarms: one alarm in 10 messages
        c2 = S.chat_stats(calm, None, 10)
        m = S.metrics_from_counts(S.add_counts([c1, c2]))
        self.assertEqual(m["false_alarms_per_100_calm"], 5.0); self.assertEqual(m["invalid_json_rate"], 0.5)
        self.assertEqual(S.chat_stats({"T": 1}, {"I": 0, "T": 3}, 5, True, False)["order_bad"], 1)

    def test_bootstrap_is_deterministic_and_brackets_the_value(self):
        rng = random.Random(1)
        stats = [S.chat_stats({"T": 1}, {"T": 1 if rng.random() < 0.7 else 2}, 5, True, False) for _ in range(80)]
        a, b = S.bootstrap(stats, 200, 3), S.bootstrap(stats, 200, 3)
        self.assertEqual(a["T_exact"], b["T_exact"])
        v = S.metrics_from_counts(S.add_counts(stats))["T_exact"]
        self.assertTrue(a["T_exact"][0] <= v <= a["T_exact"][1])


class Report(unittest.TestCase):
    def test_report_files_strata_and_no_text(self):
        rows = heldout()
        bad = {r["id"] for r in rows[:2]}
        client = client_for(rows, garbage=bad)
        ceiling = {"metrics": {"T_exact": {"value": 0.8}, "tox_f1": {"value": 0.9}}}
        with tempfile.TemporaryDirectory() as d:
            rep = ER.run(rows, client, d, "fake", samples=3, engine=None, ceiling=ceiling, n_boot=50)
            self.assertTrue(os.path.exists(os.path.join(d, "report.json")) and os.path.exists(os.path.join(d, "report.md")))
            md = open(os.path.join(d, "report.md")).read()
            self.assertNotIn("item i", md); self.assertNotIn(" line ", md)
        m = rep["columns"]["model"]["metrics"]
        self.assertEqual(rep["columns"]["model"]["n_chats"], 40)
        self.assertAlmostEqual(m["invalid_json_rate"]["value"], 1 / 40)                         # the two garbage rows are the two blocks of one chat
        self.assertIsNotNone(m["T_exact"]["lo"])
        self.assertIn("vote", rep["columns"]); self.assertIn("kind=calm", rep["columns"]["model"]["strata"]); self.assertIn("group_size=2", rep["columns"]["model"]["strata"])
        self.assertIn("T_exact", rep["ceiling_normalised"])
        self.assertAlmostEqual(rep["ceiling_normalised"]["T_exact"]["ratio"], m["T_exact"]["value"] / 0.8)
        self.assertAlmostEqual(rep["meta"]["self_consistency"], 1.0)

    def test_engine_column_and_refusing_training_rows(self):
        rows = heldout(4, 2, 0)
        client = client_for(rows)
        engine = {r["id"]: {"fem": [0, 1, 1, 2, 2, 3, 3, 3], "tox": [3], "hr": []} for r in rows}
        with tempfile.TemporaryDirectory() as d:
            rep = ER.run(rows, client, d, "fake", engine=engine, n_boot=30)
            self.assertIn("engine", rep["columns"])
            self.assertEqual(rep["columns"]["engine"]["metrics"]["T_exact"]["value"], 1.0)      # stage 1 first at message 1 = T
            with self.assertRaises(SystemExit):
                ER.run([dict(r, held_out=False) for r in rows], client, d, "fake")

    def test_ollama_client_uses_temperature(self):
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer
        seen = []
        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                out = json.dumps({"message": {"content": "{}"}}).encode()
                self.send_response(200); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
            def log_message(self, *a): pass
        srv = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            c = ER.ollama_client(f"http://127.0.0.1:{srv.server_address[1]}", "m")
            c(F.chat("x"), 0); c(F.chat("x"), 0.7)
        finally:
            srv.shutdown()
        self.assertEqual([s["options"]["temperature"] for s in seen], [0, 0.7])


def reports(base_change, tuned_change, n_esc=30, n_calm=10, n_hr=10):
    rows = heldout(n_esc, n_calm, n_hr)
    with tempfile.TemporaryDirectory() as d:
        b = ER.run(rows, client_for(rows, base_change), os.path.join(d, "b"), "base", n_boot=30)
        t = ER.run(rows, client_for(rows, tuned_change), os.path.join(d, "t"), "tuned", n_boot=30)
    return json.loads(json.dumps(b)), json.loads(json.dumps(t))


def t_late(iid, m):
    return dict(m, T=m["T"] + 1) if "T" in m else m


class Gate(unittest.TestCase):
    def test_pass_when_t_improves_and_nothing_else_worsens(self):
        b, t = reports(t_late, lambda i, m: m)
        r = G.evaluate(b, t, 30, 200)
        self.assertEqual(r["verdict"], "pass", G.table(r))
        self.assertIn("VERDICT: PASS", G.table(r))

    def test_hr_recall_is_a_hard_rule(self):
        def drop_hr(iid, m):
            return dict(m, hr=[]) if m.get("hr") and iid.endswith("0") is False else m
        b, t = reports(t_late, drop_hr)
        r = G.evaluate(b, t, 30, 200)
        self.assertEqual(r["verdict"], "fail")
        self.assertEqual(next(x for x in r["rows"] if x["rule"] == "hr_recall")["status"], "fail")

    def test_worse_t_fails_and_equal_models_do_not_pass(self):
        b, t = reports(lambda i, m: m, t_late)
        self.assertEqual(G.evaluate(b, t, 30, 200)["verdict"], "fail")
        b, t = reports(lambda i, m: m, lambda i, m: m)
        r = G.evaluate(b, t, 30, 200)
        self.assertEqual(r["verdict"], "fail"); self.assertIn("no mark improved", r["reason"])

    def test_false_alarms_and_invalid_rules(self):
        def alarm(iid, m):
            return dict(m, tox=[0]) if not m.get("T") and not m.get("tox") else m             # tuned model flags calm chats
        b, t = reports(t_late, alarm)
        r = G.evaluate(b, t, 30, 200)
        self.assertEqual(next(x for x in r["rows"] if x["rule"] == "false_alarms_per_100_calm")["status"], "fail")
        self.assertEqual(r["verdict"], "fail")

    def test_low_n_is_inconclusive_never_pass(self):
        b, t = reports(t_late, lambda i, m: m, 6, 2, 2)
        r = G.evaluate(b, t, 30, 100)
        self.assertEqual(r["verdict"], "inconclusive"); self.assertIn("low n", r["reason"])
        self.assertIn("LOW N", G.table(r))

    def test_no_high_risk_in_heldout_is_inconclusive(self):
        b, t = reports(t_late, lambda i, m: m, 30, 10, 0)
        self.assertEqual(G.evaluate(b, t, 30, 100)["verdict"], "inconclusive")


if __name__ == "__main__":
    unittest.main()
