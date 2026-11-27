import csv, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C, external_corpora as X, fixtures_marks as F

MAP, MH = X.load_mapping()
DASH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "owner-dashboard")


def teach_store(tmp):
    """The dashboard's own loader (read only), to prove the queue items are accepted as they are. Skipped when it cannot be imported."""
    sys.path.insert(0, DASH)
    try:
        import teach_store as T
    except Exception as e:                                   # pragma: no cover
        raise unittest.SkipTest(f"dashboard not importable: {e}")
    T.PATH = os.path.join(tmp, "teach.db")
    return T


def cga_folder(d, bad_key=False):
    """Two pairs: c1 derailed (flat reply at 1, attack at 2, return fire at 3) with calm mate c2; c3 derailed with attack first, mate c4."""
    key = "comment_has_personal_attack"
    utt = []
    def add(cid, n, who, text, attack):
        utt.append({"id": f"{cid}u{n}", "speaker": who, "conversation_id": cid, "reply-to": None, "timestamp": n, "text": text,
                    "meta": {("x" if bad_key else key): attack}})
    for n, (who, text, a) in enumerate([("A", "plan a ok", False), ("B", "sure", False), ("A", "text two attack", True), ("B", "text three return", True)]):
        add("c1", n, who, text, a)
    for n, (who, text) in enumerate([("A", "calm one a"), ("B", "calm one b"), ("A", "calm one c"), ("B", "calm one d"), ("A", "calm one e")]):
        add("c2", n, who, text, False)
    for n, (who, text, a) in enumerate([("A", "first words are an attack", True), ("B", "an answer that is fairly long indeed", False)]):
        add("c3", n, who, text, a)
    for n, (who, text) in enumerate([("A", "calm two a"), ("B", "calm two b"), ("A", "calm two c")]):
        add("c4", n, who, text, False)
    with open(os.path.join(d, "utterances.jsonl"), "w") as f:
        f.write("".join(json.dumps(u) + "\n" for u in utt))
    convs = {"c1": {"meta": {"conversation_has_personal_attack": True, "pair_id": "p1"}}, "c2": {"meta": {"conversation_has_personal_attack": False, "pair_id": "p1"}},
             "c3": {"meta": {"conversation_has_personal_attack": True, "pair_id": "p2"}}, "c4": {"meta": {"conversation_has_personal_attack": False, "pair_id": "p2"}}}
    json.dump(convs, open(os.path.join(d, "conversations.json"), "w"))


class Rules(unittest.TestCase):
    def test_derive_marks(self):
        texts = ["plan a ok", "sure", "attack words here", "return fire here", "x"]
        m, unsure = X.derive_marks(texts, ["A", "B", "A", "B", "A"], {2, 3}, MAP["rules"])
        self.assertEqual((m["T"], m["I"], m["E"], m["tox"]), (1, 2, 3, [2, 3])); self.assertEqual(unsure, [])
        m2, u2 = X.derive_marks(texts, ["A", "A", "A", "A", "A"], {2, 3}, MAP["rules"])         # same speaker never "returns fire"
        self.assertNotIn("E", m2); self.assertEqual(u2, ["E"])
        none, _ = X.derive_marks(texts, None, set(), MAP["rules"])
        self.assertEqual(none, {"tox": [], "hr": [], "de": []})
        skip = dict(MAP["rules"], when_unsure="skip")
        self.assertIsNone(X.make_item("t", "1", [("A", "attack words here"), ("B", "a long enough answer to not be flat here")], {0}, skip))

    def test_rules_follow_the_mapping_file(self):
        r = dict(MAP["rules"], E_rule="none", T_rule="none")
        m, _ = X.derive_marks(["a", "b", "c", "d"], ["A", "B", "A", "B"], {2, 3}, r)
        self.assertEqual(set(m) - {"tox", "hr", "de"}, {"I"})

    def test_mapping_hash_changes_with_the_mapping(self):
        other = json.loads(json.dumps(MAP)); other["rules"]["flat_max_words"] = 3
        self.assertNotEqual(C.canon_hash(other), MH)
        self.assertEqual(len(MH), 64)


class Cga(unittest.TestCase):
    def test_wiki_layout(self):
        with tempfile.TemporaryDirectory() as d:
            cga_folder(d)
            items, st = X.load_cga(d, "cga_wiki", MAP)
            self.assertEqual((st["derailed"], st["calm"]), (2, 2))
            by = {i["id"].split(":")[-1]: i for i in items}
            m = by["c1"]["marks"]
            self.assertEqual((m["T"], m["I"], m["E"], m["tox"]), (1, 2, 3, [2, 3]))
            self.assertEqual(by["c2"]["marks"], {"tox": [], "hr": [], "de": []})
            self.assertEqual(len(by["c2"]["messages"]), len(by["c1"]["messages"]))            # the calm mate is cut to the same length
            self.assertEqual(by["c3"]["marks"]["I"], 0); self.assertNotIn("T", by["c3"]["marks"])
            self.assertEqual({w["who"] for w in by["c1"]["messages"]}, {"P1", "P2"})
            rows = X.to_rows(by["c1"], MH)
            self.assertEqual([r["block"] for r in rows], ["tie", "th"])
            self.assertTrue(all(r["source"] == "weak:cga_wiki" and r["held_out"] is False and r["weak"] and r["mapping_hash"] == MH for r in rows))
            self.assertEqual(rows[0]["target"], {"T": 1, "I": 2, "E": 3, "B": None})

    def test_missing_key_stops_loudly(self):
        with tempfile.TemporaryDirectory() as d:
            cga_folder(d, bad_key=True)
            with self.assertRaises(SystemExit) as e:
                X.load_cga(d, "cga_wiki", MAP)
            self.assertIn("mapping_weak.json", str(e.exception))
            with self.assertRaises(SystemExit):
                X.load_cga(os.path.join(d, "nope"), "cga_wiki", MAP)


class CsvCorpora(unittest.TestCase):
    def test_conda(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "c.csv")
            with open(p, "w", newline="") as f:
                w = csv.writer(f); w.writerow(["matchId", "utterance", "playerSlot", "chatTime", "intentClass"])
                rows = [["m1", f"word {n}", f"s{n % 2}", n * 10, "E" if n == 5 else "O"] for n in range(8)]
                rows += [["m2", f"calm {n}", f"s{n % 2}", n * 10, "O"] for n in range(5)]
                for r in reversed(rows):                 # the real file is not in chat order
                    w.writerow(r)
            m = json.loads(json.dumps(MAP)); m["conda"]["window"] = 8
            items, st = X.load_conda(p, m)
            self.assertEqual(st["windows"], 2); self.assertEqual(st["toxic_windows"], 1)
            tox = next(i for i in items if i["marks"]["tox"])
            self.assertEqual((tox["marks"]["tox"], tox["marks"]["I"]), ([5], 5))
            self.assertEqual([m["text"] for m in tox["messages"]][:3], ["word 0", "word 1", "word 2"])      # ordered by chat time
            self.assertEqual(len({m["who"] for m in tox["messages"]}), 2)                                   # two different speakers
            bad = os.path.join(d, "bad.csv"); open(bad, "w").write("a,b\n1,2\n")
            with self.assertRaises(SystemExit): X.load_conda(bad, MAP)

    def test_civil_comments(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "cc.csv")
            with open(p, "w", newline="") as f:
                w = csv.writer(f); w.writerow(["id", "text", "parent_text", "toxicity", "threat"])
                w.writerow(["1", "calm reply", "calm parent", "0.01", "0.0"])
                w.writerow(["2", "toxic reply", "parent", "0.9", "0.1"])
                w.writerow(["3", "threat reply", "parent", "0.8", "0.7"])
                w.writerow(["4", "in between", "parent", "0.3", "0.0"])
                w.writerow(["5", "no parent", "", "0.9", "0.0"])
            items, st = X.load_civil(p, MAP)
            self.assertEqual((st["toxic"], st["calm"], st["high_risk"], st["in_between"], st["no_parent"]), (2, 1, 1, 1, 1))
            by = {i["id"].split(":")[-1]: i["marks"] for i in items}
            self.assertEqual(by["1"], {"tox": [], "hr": [], "de": []})
            self.assertEqual((by["2"]["tox"], by["2"]["I"], by["2"]["hr"]), ([1], 1, []))
            self.assertEqual(by["3"]["hr"], [1])                                                    # a threat is a High Risk candidate


class TeachQueue(unittest.TestCase):
    def items(self, d):
        cga_folder(d)
        return X.load_cga(d, "cga_wiki", MAP)[0]

    def test_ids_land_on_the_right_side_of_held_out(self):
        for k in range(30):
            self.assertFalse(C.held_out_id(X.teach_id("weak_", "cga_wiki", f"x{k}", False)))
            self.assertTrue(C.held_out_id(X.teach_id("bench_", "cga_wiki", f"x{k}", True)))

    def test_queue_format_and_source_tag(self):
        with tempfile.TemporaryDirectory() as d:
            q = X.to_teach_queue(self.items(d), 10, MAP)
            self.assertEqual(len(q), 4)
            for it in q:
                self.assertTrue(it["id"].startswith("weak_cga_wiki_")); self.assertEqual(it["origin"], "weak:cga_wiki"); self.assertEqual(it["pattern"], "weak:cga_wiki")
                self.assertEqual(it["reader_a"], "weak:cga_wiki"); self.assertFalse(C.held_out_id(it["id"]))
                self.assertEqual({m["who"] for m in it["messages"]} <= {"P1", "P2"}, True)
                self.assertEqual(len(it["stages"]), len(it["messages"]))
            derailed = next(i for i in q if i["a"].get("I") == 2)
            self.assertEqual(derailed["a"]["tox"], [2, 3]); self.assertEqual(derailed["messages"][0]["text"], "plan a ok")      # nothing is cut

    def test_benchmark_ids_are_held_out(self):
        with tempfile.TemporaryDirectory() as d:
            q = X.to_teach_queue(self.items(d), 10, MAP, benchmark=True)
            self.assertTrue(all(i["id"].startswith("bench_") and C.held_out_id(i["id"]) and i["pattern"].endswith(":benchmark") for i in q))

    def test_dashboard_accepts_the_items_and_sets_held_out_as_planned(self):
        with tempfile.TemporaryDirectory() as d:
            T = teach_store(d)
            for bench in (False, True):
                for it in X.to_teach_queue(self.items(d), 10, MAP, benchmark=bench):
                    ok = T.add_item(it["id"], it["source"], it["messages"], it["a"], it["b"], it["reader_a"], it["reader_b"], it["consent"], it.get("pattern"), stages=it["stages"])
                    self.assertTrue(ok)
                    self.assertEqual(T.get_item(it["id"])["held_out"], bench)

    def test_stratified_quota_and_model_ranking(self):
        items = [X.make_item("conda", f"a{k}", [("A", f"w{k} a"), ("B", f"w{k} b"), ("A", f"w{k} c"), ("B", f"w{k} d")], {2}, MAP["rules"]) for k in range(10)]
        items += [X.make_item("conda", f"c{k}", [("A", f"x{k} a"), ("B", f"x{k} b")], set(), MAP["rules"]) for k in range(10)]
        pick = X.stratified_pick(items, 8, {"derailed": 0.5, "calm": 0.5})
        self.assertEqual(sorted(X.kind_of(i) for i in pick), ["calm"] * 4 + ["derailed"] * 4)
        calls = []
        def client(msgs, temp):
            calls.append(temp)
            return json.dumps({"T": None, "I": 3, "E": None, "B": None, "toxic": [3], "high_risk": [], "de_escalation": []})
        q = X.to_teach_queue(items, 5, MAP, client=client, samples=2)
        self.assertEqual(len(q), 5); self.assertTrue(calls and all(t == 0.7 for t in calls))
        self.assertTrue(all(i["reader_b"] in ("ollama-vote", "ollama-alt", "blank") for i in q))

    def test_cli_benchmark_refuses_training_output(self):
        with tempfile.TemporaryDirectory() as d:
            cga_folder(d)
            with self.assertRaises(SystemExit):
                X.main(["cga_wiki", d, "--benchmark", "--out", os.path.join(d, "w.jsonl")])
            X.main(["cga_wiki", d, "--to-teach-queue", os.path.join(d, "q.jsonl"), "--k", "3"])
            self.assertEqual(len(C.read_jsonl(os.path.join(d, "q.jsonl"))), 3)
            X.main(["cga_wiki", d, "--out", os.path.join(d, "w.jsonl")])
            rows = C.read_jsonl(os.path.join(d, "w.jsonl"))
            self.assertEqual(len(rows), 8); self.assertEqual({r["mapping_hash"] for r in rows}, {MH})


if __name__ == "__main__":
    unittest.main()
