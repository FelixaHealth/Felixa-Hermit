import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from boost import distill_small as D, train_speed as T
from boost._common import HeldOutError, read_jsonl, text_hash, cohen_kappa
from boost._testutil import item, chat, answer
from eval_marks import items_from

M = {"T": 2, "I": 4, "E": 6, "tox": [6], "hr": [], "de": []}


class SoftTargets(unittest.TestCase):
    def test_consensus_and_replicate(self):
        samples = [M] * 3 + [{**M, "I": 5}] * 2
        self.assertEqual(len(D.soft_targets(samples, 10, "consensus")), 1)
        out = D.soft_targets(samples, 10, "replicate", max_copies=5)
        self.assertEqual(len(out), 5); self.assertEqual(sum(m["I"] == 4 for m, _ in out), 3)        # shares 60% / 40% of the copies
        self.assertEqual(len(D.soft_targets(samples, 10, "replicate", max_copies=1)), 1)
        with self.assertRaises(ValueError): D.soft_targets(samples, 10, "nope")

    def test_low_confidence_chats_are_dropped_and_text_answers_parse(self):
        wild = [{"T": i, "I": i + 1, "tox": [i], "hr": []} for i in range(5)]
        self.assertEqual(D.soft_targets(wild, 10, "consensus", min_conf=0.6), [])
        self.assertEqual(D.soft_targets([answer(M)] * 3, 10, "consensus", min_conf=0.6)[0][0]["I"], 4)
        self.assertEqual(D.soft_targets([None, None], 10), [])

    def test_high_risk_is_the_union_in_every_copy(self):
        samples = [{**M, "hr": [5]}] + [M] * 4
        out = D.soft_targets(samples, 10, "replicate", max_copies=4)
        self.assertTrue(out and all(m["hr"] == [5] for m, _ in out))
        self.assertEqual(D.soft_targets(samples, 10, "consensus")[0][0]["hr"], [5])


class BuildSet(unittest.TestCase):
    def rows(self):
        return [{"id": f"u{i}", "messages": [{"who": "P1", "text": f"t{i} {j}"} for j in range(10)], "samples": [M] * 4} for i in range(80)]

    def test_gold_wins_and_held_out_is_refused(self):
        g = item("u1", marks={"T": 1, "tox": [], "hr": []})
        rows = self.rows()
        items, st = D.build_student_set(rows, {"u1": g}, heldout_ids={"u2"}, heldout_hashes={text_hash(rows[3]["messages"])})
        self.assertEqual((st["gold"], st["skipped_held_out"]), (1, 2))
        by = {i["id"]: i for i in items}
        self.assertEqual(by["u1"]["source"], "gold"); self.assertNotIn("u2#0", by); self.assertNotIn("u3#0", by)
        self.assertTrue(all(i["source"] in ("gold", "silver:distill") and not i["held_out"] for i in items))
        with self.assertRaises(HeldOutError): D.build_student_set([{**rows[0], "held_out": True}])

    def test_files_keep_silver_out_of_validation_and_gold_last(self):
        gold = {f"u{i}": item(f"u{i}") for i in range(40)}
        for g in gold.values(): g["messages"][0]["text"] = "GOLD" + g["id"]
        items, _ = D.build_student_set(self.rows(), gold)
        d = tempfile.mkdtemp(); st = D.write_student_files(items, d)
        tr, va = read_jsonl(os.path.join(d, "train.jsonl")), read_jsonl(os.path.join(d, "valid.jsonl"))
        self.assertEqual((len(tr), len(va)), (st["train"], st["valid"])); self.assertTrue(len(va) >= 1)
        silver_users = {r["messages"][1]["content"] for r in tr[:st["silver"]]}
        self.assertEqual(len(tr), st["silver"] + st["gold"])
        gold_texts = {"GOLD" + k for k in gold}
        self.assertTrue(all(any(g in r["messages"][1]["content"] for g in gold_texts) for r in va))        # validation rows are gold chats
        self.assertTrue(all(not any(g in r["messages"][1]["content"] for g in gold_texts) for r in tr[:st["silver"]]))
        self.assertTrue(all(any(g in r["messages"][1]["content"] for g in gold_texts) for r in tr[st["silver"]:]))  # gold comes after silver


def held(n_calm=20, n_hot=20):
    msgs = chat(10); rows = []
    for i in range(n_hot):
        rows += [{"id": f"h{i}", "block": "tie", "messages": msgs, "target": {"T": 1, "I": 3, "E": 5}}, {"id": f"h{i}", "block": "th", "messages": msgs, "target": {"tox": [5], "hr": [7] if i < 5 else []}}]
    for i in range(n_calm):
        rows += [{"id": f"c{i}", "block": "tie", "messages": msgs, "target": {}}, {"id": f"c{i}", "block": "th", "messages": msgs, "target": {"tox": [], "hr": []}}]
    return items_from(rows)


def answers_for(items, hr=True, i_ok=True, fa=0):
    out = {}
    for k, it in items.items():
        g = it["gold"]
        if k.startswith("h"):
            out[k] = {"T": 1, "I": 3 if i_ok else 2, "E": 5, "tox": [5], "hr": g["hr"] if hr else [], "de": []}
        else:
            out[k] = {"tox": [2] if int(k[1:]) < fa else [], "hr": [], "de": []}
    return out


class Gate(unittest.TestCase):
    def test_equal_models_pass_and_inconclusive_below_30(self):
        items = held(); a = answers_for(items)
        rep = D.compare_report(items, a, a, 6.0, 2.0, ceiling_kappa=0.9)
        self.assertEqual(rep["gate_student_vs_teacher"]["verdict"], "pass"); self.assertEqual(rep["speedup"], 3.0)
        self.assertAlmostEqual(rep["kappa"]["teacher"], 1.0); self.assertAlmostEqual(rep["kappa"]["student_share_of_ceiling"], round(1 / 0.9, 3))
        small = held(3, 3); self.assertEqual(D.compare_report(small, answers_for(small), answers_for(small))["gate_student_vs_teacher"]["verdict"], "inconclusive")

    def test_high_risk_recall_has_no_slack(self):
        items = held(); t, s = answers_for(items), answers_for(items, hr=False)
        g = D.compare_report(items, t, s, slack={"hr_recall": 100, "tie_exact": 100, "I": 100, "E": 100, "T": 100, "tox_precision": 100, "false_alarms_per_100": 100})["gate_student_vs_teacher"]
        self.assertEqual(g["verdict"], "fail"); self.assertEqual([c["name"] for c in g["checks"] if not c["ok"]], ["hr_recall"])        # slack never loosens High Risk
        g = D.compare_report(items, t, s)["gate_student_vs_teacher"]
        self.assertEqual(g["verdict"], "fail")

    def test_slack_loosens_other_checks_only(self):
        items = held(); t, s = answers_for(items), answers_for(items, i_ok=False)
        self.assertEqual(D.compare_report(items, t, s)["gate_student_vs_teacher"]["verdict"], "fail")
        loose = D.compare_report(items, t, s, slack={"tie_exact": 100, "I": 100})["gate_student_vs_teacher"]
        self.assertEqual(loose["verdict"], "pass")

    def test_false_alarms_are_measured_on_calm_chats(self):
        items = held(); m = D.metrics(items, answers_for(items, fa=10))
        self.assertAlmostEqual(m["false_alarms_per_100"], 100 * 10 / (20 * 10))
        self.assertEqual(D.compare_report(items, answers_for(items), answers_for(items, fa=10))["gate_student_vs_teacher"]["verdict"], "fail")

    def test_no_high_risk_in_held_out_is_inconclusive(self):
        items = held()
        for it in items.values(): it["gold"]["hr"] = []
        a = answers_for(items, hr=False)
        self.assertEqual(D.compare_report(items, a, a)["gate_student_vs_teacher"]["verdict"], "inconclusive")

    def test_report_text_and_kappa(self):
        items = held(); txt = D.format_report(D.compare_report(items, answers_for(items), answers_for(items, i_ok=False), 5.0, 2.5, 0.8))
        self.assertIn("gate: fail", txt); self.assertIn("speedup", txt)
        self.assertEqual(cohen_kappa(["a", "b", "a", "b"], ["a", "b", "a", "b"]), 1.0); self.assertIsNone(cohen_kappa(["a", "a"], ["a", "a"])); self.assertIsNone(cohen_kappa([], []))
        self.assertIn("train_speed.py", D.PLAN)


class TrainSpeed(unittest.TestCase):
    def test_memory_choice_follows_memory_and_model(self):
        big = T.make_config(600, "14b", 48, 900, 1800)
        self.assertEqual(big["plan"]["quant"], "4bit"); self.assertIn("4bit", big["config"]["model"]); self.assertTrue(big["plan"]["memory"]["fits"])
        small_mem = T.choose_batch("7b", "bf16", 16, 2048)
        self.assertFalse(small_mem["fits"]); self.assertEqual(small_mem["micro_batch"], 1)
        a, b = T.choose_batch("7b", "bf16", 48, 1024), T.choose_batch("7b", "bf16", 96, 1024)
        self.assertLessEqual(a["micro_batch"], b["micro_batch"]); self.assertEqual(a["micro_batch"] * a["grad_accum"] >= 8, True)
        self.assertGreater(T.estimate_memory_gb("7b", "bf16", 2, 1024, False)["activations"], T.estimate_memory_gb("7b", "bf16", 2, 1024, True)["activations"])
        self.assertLess(T.estimate_memory_gb("14b", "4bit", 1, 512, True)["total"], T.estimate_memory_gb("14b", "bf16", 1, 512, True)["total"])

    def test_config_flags(self):
        c = T.make_config(600, "7b", 48)["config"]
        self.assertTrue(c["mask_prompt"] and c["grad_checkpoint"]); self.assertEqual((c["lora_parameters"]["rank"], c["learning_rate"], c["seed"]), (16, 1e-5, 7))
        self.assertEqual(c["lr_schedule"]["name"], "cosine_decay"); self.assertEqual(c["save_every"], c["steps_per_eval"])
        self.assertEqual(c["max_seq_length"] % 64, 0)
        y = T.to_yaml(c)
        self.assertIn("mask_prompt: true", y); self.assertIn("learning_rate: 1.00e-05", y); self.assertIn("  rank: 16", y); self.assertIn("arguments: [1.00e-05,", y)

    def test_iters_and_time(self):
        self.assertEqual(T.iters_from_epochs(600, 3, 2), 900); self.assertEqual(T.iters_from_epochs(1, 0.1, 8), 1)
        t = T.estimate_time(600, 3, 900, 150); self.assertEqual((t["tokens"], t["seconds"]), (1_620_000, 10800)); self.assertIn("ESTIMATE", t["note"])
        p = T.make_config(600, "14b", measured_tok_s=300)["plan"]["time"]; self.assertEqual(p["assumed_tok_s"], 300); self.assertIn("smoke", p["note"])

    def test_length_bucketing_reduces_padding(self):
        lens = [200, 1800, 220, 1700, 210, 1750, 190, 1900]
        lp = T.length_plan(lens, 2)
        self.assertLess(lp["pad_waste_bucketed"], lp["pad_waste_unsorted"]); self.assertGreaterEqual(lp["max_seq_length"], 1900 * 0.99)
        self.assertEqual(T.pad_waste([5, 5, 5, 5], 2, False), 0.0)

    def test_system_prompt_swap(self):
        rows = [{"messages": [{"role": "system", "content": "long"}, {"role": "user", "content": "u"}, {"role": "assistant", "content": "a"}]}]
        self.assertEqual(T.rewrite_system(rows, "short")[0]["messages"][0]["content"], "short"); self.assertEqual(rows[0]["messages"][0]["content"], "long")

    def test_early_stopping_on_validation_loss(self):
        log = "\n".join(f"Iter {i}: Val loss {v:.3f}, Val took 3.1s" for i, v in [(50, 1.2), (100, 0.9), (150, 0.8), (200, 0.85), (250, 0.9), (300, 0.95), (350, 0.7)])
        b = T.best_iteration(T.parse_val_losses(log), patience=3)
        self.assertEqual((b["best_iter"], b["stop_iter"], b["stopped_early"]), (150, 300, True)); self.assertEqual(b["checkpoint"], "adapters/0000150_adapters.safetensors")
        self.assertEqual(T.best_iteration([(10, 1.0), (20, 0.5)])["stopped_early"], False); self.assertIsNone(T.best_iteration([])["best_iter"])

    def test_smoke_plan_and_log_check(self):
        sc = T.smoke_config("7b", "smoke")
        self.assertEqual((sc["config"]["iters"], sc["config"]["adapter_path"]), (30, "smoke_adapters")); self.assertTrue(any("20" in s for s in T.smoke_plan("7b")))
        good = "Iter 10: Train loss 2.1, Learning Rate 1e-5, It/sec 0.5, Tokens/sec 310.0, Trained Tokens 3000, Peak mem 21.3 GB\nIter 20: Train loss 1.4, Learning Rate 1e-5, It/sec 0.5, Tokens/sec 330.0, Trained Tokens 6000, Peak mem 21.9 GB"
        r = T.check_smoke(good, budget_gb=36, adapter_exists=True)
        self.assertTrue(r["pass"]); self.assertAlmostEqual(r["tok_s"], 320.0); self.assertEqual(r["peak_mem_gb"], 21.9)
        self.assertFalse(T.check_smoke(good.replace("1.4", "2.5"))["pass"]); self.assertFalse(T.check_smoke(good, budget_gb=10)["pass"]); self.assertFalse(T.check_smoke("nothing")["pass"])

    def test_cli_plan_writes_yaml(self):
        d = tempfile.mkdtemp(); out = os.path.join(d, "c.yaml")
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()): T.main(["plan", "--items", "100", "--model", "7b", "--out", out, "--smoke"])
        with open(out) as f: self.assertIn("iters: 30", f.read())


if __name__ == "__main__":
    unittest.main()
