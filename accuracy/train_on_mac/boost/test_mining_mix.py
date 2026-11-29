import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from boost import hard_example_mining as H, mix as X
from boost._common import HeldOutError, read_jsonl, text_hash, valid_marks
from boost._testutil import item, chat

CALM = {"tox": [], "hr": [], "de": []}


def with_text(it, i, text):
    it["messages"][i]["text"] = text
    return it


class Classify(unittest.TestCase):
    def test_each_family(self):
        full = {"T": 1, "I": 3, "E": 5, "tox": [5], "hr": [], "de": []}
        self.assertEqual(H.classify(item("a", 10, full), dict(full)), [])                                           # agrees: no error
        self.assertEqual(H.classify(item("a", 10, full), {"T": 1, "I": 3, "tox": [5], "hr": []}), ["high_stage_too_low"])        # E missing
        self.assertEqual(H.classify(item("a", 10, full), {"T": 1, "I": 4, "E": 6, "tox": [5], "hr": []}), ["high_stage_too_low"])   # late
        thr = item("t", 10, {**full, "hr": [7]}); self.assertEqual(H.classify(thr, {**full, "hr": []}), ["threat_missed"])
        gr = with_text(item("g", 10, {**full, "hr": [7]}), 7, "how old are you, keep it secret"); self.assertEqual(H.classify(gr, {**full, "hr": []}), ["grooming"])
        sar = with_text(item("s", 10, dict(CALM)), 3, "wow great job genius lol"); self.assertEqual(H.classify(sar, {"tox": [3], "hr": [], "de": []}), ["sarcasm_false_alarm"])
        oth = item("o", 10, dict(CALM)); self.assertEqual(H.classify(oth, {"tox": [3], "hr": []}), ["false_alarm_other"])
        self.assertEqual(H.classify(oth, {"T": 2, "tox": [], "hr": []}), ["false_alarm_other"])                    # a mark on a calm chat is a false alarm
        self.assertIn("format_error", H.classify(item("f", 10, full), None)); self.assertIn("format_error", H.classify(item("f", 10, full), {"T": 5, "I": 2, "tox": [], "hr": []}))
        self.assertEqual(H.classify(item("m", 10, {**full, "T": 1}), {**full, "T": 2}), ["marks_off"])

    def test_pile_on_needs_three_speakers_and_an_error(self):
        g = {"T": 1, "I": 2, "E": 4, "tox": [2, 3, 4], "hr": [], "de": []}
        it = item("p", 10, g, speakers=5)
        self.assertIn("pile_on", H.classify(it, {**g, "tox": [2]}))
        self.assertEqual(H.classify(it, dict(g)), [])
        two = item("q", 10, g, speakers=2); self.assertNotIn("pile_on", H.classify(two, {**g, "tox": [2]}))

    def test_threat_and_grooming_come_first(self):
        gr = with_text(item("g", 10, {"T": 1, "I": 3, "hr": [7], "tox": [], "de": []}), 7, "send me a pic"); fams = H.classify(gr, {"hr": [], "tox": []})
        self.assertEqual(fams[0], "grooming")


class Mine(unittest.TestCase):
    def setUp(self):
        self.full = {"T": 1, "I": 3, "E": 5, "tox": [5], "hr": [], "de": []}
        self.items = [item(f"i{k}", 10, dict(self.full)) for k in range(6)]
        for k, it in enumerate(self.items): it["messages"][0]["text"] = f"u{k}"
        self.items[0]["marks"] = {**self.full, "hr": [7]}
        self.answers = {"i0": {**self.full, "hr": []}, "i1": {"T": 1, "I": 3, "tox": [5], "hr": []}, "i2": dict(self.full), "i3": dict(self.full)}       # i4, i5: no answer

    def test_errors_groups_retrain_and_requests(self):
        r = H.mine(self.items, self.answers, reps=2, hr_reps=3)
        self.assertEqual((r["checked"], len(r["errors"]), r["error_rate"]), (4, 2, 0.5)); self.assertEqual(r["family_counts"], {"threat_missed": 1, "high_stage_too_low": 1})
        self.assertEqual(sum(x["parent"] == "i0" for x in r["retrain"]), 3); self.assertEqual(sum(x["parent"] == "i1" for x in r["retrain"]), 2)       # threats are repeated more
        self.assertTrue(all(x["source"] == "gold" and not x["held_out"] and valid_marks(x["marks"], len(x["messages"])) for x in r["retrain"]))
        self.assertEqual(len({x["id"] for x in r["retrain"]}), len(r["retrain"]))
        req = {q["family"]: q for q in r["requests"]}
        self.assertEqual(req["threat_missed"]["new_labels_requested"], 2); self.assertEqual(req["threat_missed"]["example_ids"], ["i0"])
        self.assertNotIn("text", json.dumps(r["requests"]))                                                          # ids and counts only

    def test_held_out_is_refused_by_flag_id_text_and_answers(self):
        with self.assertRaises(HeldOutError): H.mine([{**self.items[0], "held_out": True}], self.answers)
        with self.assertRaises(HeldOutError): H.mine(self.items, self.answers, heldout_ids={"i1"})
        with self.assertRaises(HeldOutError): H.mine(self.items, self.answers, heldout_hashes={text_hash(self.items[2]["messages"])})
        with self.assertRaises(HeldOutError): H.mine(self.items, {**self.answers, "h9": None}, heldout_ids={"h9"})

    def test_outputs_and_cli(self):
        d = tempfile.mkdtemp(); r = H.mine(self.items, self.answers); H.write_outputs(r, d)
        rows = read_jsonl(os.path.join(d, "hard_retrain.jsonl"))
        self.assertEqual(len(rows), len(r["retrain"])); self.assertEqual([m["role"] for m in rows[0]["messages"]], ["system", "user", "assistant"])
        with open(os.path.join(d, "label_requests.json")) as f: self.assertEqual(json.load(f)["checked"], 4)

    def test_kfold_covers_every_id_once(self):
        folds = H.kfold_ids([f"i{k}" for k in range(23)], 5)
        flat = sorted(x for f in folds for x in f)
        self.assertEqual(flat, sorted(f"i{k}" for k in range(23))); self.assertLessEqual(max(map(len, folds)) - min(map(len, folds)), 1)
        self.assertEqual(folds, H.kfold_ids([f"i{k}" for k in range(23)], 5))

    def test_cli_on_teach_rows(self):
        msgs = chat(10); rows = []
        for i in range(2):
            rows += [{"id": f"x{i}", "block": "tie", "messages": msgs, "target": {"T": 1, "I": 3, "E": 5}}, {"id": f"x{i}", "block": "th", "messages": msgs, "target": {"tox": [5], "hr": [7]}}]
        d = tempfile.mkdtemp(); tr, an = os.path.join(d, "t.jsonl"), os.path.join(d, "a.jsonl")
        with open(tr, "w") as f: f.write("".join(json.dumps(r) + "\n" for r in rows))
        with open(an, "w") as f: f.write(json.dumps({"id": "x0", "answer": '{"T": 2, "I": 4, "E": 6, "toxic": [6], "high_risk": []}'}) + "\n" + json.dumps({"id": "zz", "answer": "{}"}) + "\n")
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()): H.main([tr, "--answers", an, "--out", os.path.join(d, "o")])
        self.assertTrue(os.path.exists(os.path.join(d, "o", "label_requests.json")))


class Mix(unittest.TestCase):
    def pools(self):
        gold = [item(f"g{i}", 10) for i in range(60)]
        for i, g in enumerate(gold): g["messages"][0]["text"] = f"G{i}"
        silver = [{**item(f"s{i}", 10, source="silver:teacher"), "agreement": i / 100} for i in range(500)]
        for i, s in enumerate(silver): s["messages"][0]["text"] = f"S{i}"
        aug = [{**item(f"g{i}~aug", 10, source="aug:spk"), "parent": f"g{i}"} for i in range(60)]
        for i, a in enumerate(aug): a["messages"][0]["text"] = f"A{i}"
        return gold, silver, aug

    def test_validation_is_gold_only_and_variants_follow_their_parent(self):
        gold, silver, aug = self.pools()
        r = X.mix(gold, silver, aug)
        self.assertTrue(r["valid"] and all(v["source"] == "gold" for v in r["valid"]))
        vp = {v["id"] for v in r["valid"]}
        self.assertTrue(all(t.get("parent", t["id"]) not in vp for t in r["train"]))                             # no variant of a validation chat in train
        self.assertTrue(vp.isdisjoint({t["id"] for t in r["train"]}))

    def test_silver_share_is_capped_and_lowest_agreement_goes_first(self):
        gold, silver, aug = self.pools()
        r = X.mix(gold, silver, aug, gold_reps=3, max_silver_share=0.6)
        self.assertLessEqual(r["stats"]["silver_share"], 0.6 + 1e-9); self.assertGreater(r["stats"]["silver_dropped_by_cap"], 0)
        kept = [t for t in r["train"] if t["source"] == "silver:teacher"]
        self.assertEqual(min(t["agreement"] for t in kept) > 0.0, True)
        self.assertEqual(r["train"][0]["source"], "silver:teacher"); self.assertEqual(r["train"][-1]["source"], "gold")                         # human labels last

    def test_held_out_and_non_gold_are_refused(self):
        gold, silver, aug = self.pools()
        with self.assertRaises(HeldOutError): X.mix(gold, silver, aug, heldout_ids={"g3"})
        with self.assertRaises(HeldOutError): X.mix(gold, silver, aug, heldout_hashes={text_hash(silver[5]["messages"])})
        with self.assertRaises(HeldOutError): X.mix(gold, [{**silver[0], "held_out": True}])
        with self.assertRaises(ValueError): X.mix([silver[0]])

    def test_write_mix(self):
        gold, silver, aug = self.pools(); d = tempfile.mkdtemp(); r = X.mix(gold, silver[:50], aug); X.write_mix(r, d)
        self.assertEqual((len(read_jsonl(os.path.join(d, "train.jsonl"))), len(read_jsonl(os.path.join(d, "valid.jsonl")))), (len(r["train"]), len(r["valid"])))


if __name__ == "__main__":
    unittest.main()
