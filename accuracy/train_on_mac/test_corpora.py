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


class CadProsocial(unittest.TestCase):
    COLS = ["id", "info_id", "info_subreddit", "info_subreddit_id", "info_id.parent", "info_id.link", "info_thread.id", "info_order", "annotation_Primary",
            "annotation_Secondary", "annotation_Context", "annotation_Target", "annotation_highlighted", "meta_author", "meta_created_utc", "meta_text", "split", "subreddit_seen"]

    def cad_file(self, d):
        rows = []
        def add(iid, link, parent, order, prim, sec, who, t, text, split="train"):
            r = dict.fromkeys(self.COLS, ""); r.update({"id": iid, "info_id": iid, "info_id.link": link, "info_id.parent": parent, "info_order": order, "annotation_Primary": prim,
                "annotation_Secondary": sec, "meta_author": who, "meta_created_utc": t, "meta_text": text, "split": split})
            rows.append(r)
        add("t1-title", "t1", "", "00-title", "Neutral", "NA", "u0", 1, "made up title")
        add("t1-post", "t1", "", "01-post", "Neutral", "NA", "u0", 2, "made up post body")
        add("t1-c2", "t1", "t1-post", "02", "PersonDirectedAbuse", "PersonDirectedAbuse / directed to a person in the thread", "u2", 5, "you are made up\ttab inside[linebreak]second line")
        add("t1-c1", "t1", "t1-post", "03", "Neutral", "NA", "u1", 3, "an ok reply")                        # earlier in time than c2, later in the file
        add("t1-c3", "t1", "t1-c2", "04", "CounterSpeech", "CounterSpeech / person-directed", "u1", 6, "please stop that")
        add("t1-c4", "t1", "t1-c3", "05", "IdentityDirectedAbuse", "IdentityDirectedAbuse / threatening language", "u2", 7, "made up threat " + "x" * 200000)
        add("t2-post", "t2", "", "01-post", "Neutral", "NA", "a", 1, "calm post")
        for n in range(3):
            add(f"t2-c{n}", "t2", "t2-post", f"0{n + 2}", "", "", "a" if n % 2 else "b", 2 + n, f"calm {n}")
        add("t3-post", "t3", "", "01-post", "Neutral", "NA", "a", 1, "too short")
        add("t3-c0", "t3", "t3-post", "02", "Slur", "NA", "b", 2, "short slur")
        add("t4-c0", "t4", "", "02", "Slur", "NA", "b", 2, "excluded", split="exclude_bot")
        add("t4-c1", "t4", "", "03", "Slur", "NA", "b", 3, "", split="train")                                # empty text
        p = os.path.join(d, "data"); os.makedirs(p)
        with open(os.path.join(p, "cad_v1_1.tsv"), "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=self.COLS, delimiter="\t"); w.writeheader(); w.writerows(rows)
        return os.path.join(p, "cad_v1_1.tsv")

    def test_cad(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.cad_file(d)
            for path in (p, d):                                                     # the file or the unzipped folder
                items, st = X.load_cad(path, MAP)
                self.assertEqual((st["items"], st["toxic"], st["high_risk"], st["de"], st["skipped"]), (2, 1, 1, 1, 1))
            by = {i["id"].split(":")[-1]: i for i in items}
            t1 = by["t1"]
            self.assertEqual([m["text"] for m in t1["messages"]][:3], ["made up post body", "an ok reply", "you are made up\ttab inside\nsecond line"])     # title skipped, post first, time order
            self.assertEqual({m["who"] for m in t1["messages"]}, {"P1", "P2", "P3"})
            self.assertEqual((t1["marks"]["tox"], t1["marks"]["I"], t1["marks"]["hr"], t1["marks"]["de"]), ([2, 4], 2, [4], [3]))
            self.assertEqual(by["t2"]["marks"], {"tox": [], "hr": [], "de": []})
            self.assertNotIn("weak:cad:t3", by); self.assertNotIn("weak:cad:t4", by)
            rows = X.to_rows(t1, MH)
            self.assertTrue(all(r["source"] == "weak:cad" and r["held_out"] is False and r["weak"] and "waived by owner" in r["licence"] for r in rows))
            self.assertEqual(rows[1]["target"]["hr"], [4])

    def test_cad_window_and_bad_columns(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.cad_file(d)
            m = json.loads(json.dumps(MAP)); m["rules"]["max_messages"] = 3; m["cad"]["min_window"] = 3
            items, _ = X.load_cad(p, m)
            t1 = next(i for i in items if i["id"].endswith("t1"))
            self.assertEqual(len(t1["messages"]), 3); self.assertIn("I", t1["marks"])
            self.assertTrue(all(0 <= j < 3 for k in ("tox", "hr", "de") for j in t1["marks"][k]))
            bad = os.path.join(d, "bad.tsv"); open(bad, "w").write("a\tb\n1\t2\n")
            with self.assertRaises(SystemExit) as e: X.load_cad(bad, MAP)
            self.assertIn("mapping_weak.json", str(e.exception))

    def prosocial_folder(self, d):
        def row(did, n, ctx, resp, lab):
            return {"context": ctx, "response": resp, "rots": json.dumps(["made up rot"]), "safety_label": lab, "safety_annotations": ["a"], "safety_annotation_reasons": ["r"],
                    "source": "sbic", "dialogue_id": did, "response_id": str(n), "episode_done": "False"}
        train = [row("1", 1, "ctx one b", "resp one b", "__needs_caution__"), row("1", 0, "ctx one a", "resp one a", "__casual__"),     # out of order
                 row("1", 2, "ctx one c", "resp one c", "__needs_intervention__"), row("2", 0, "calm a", "calm ra", "__casual__"), row("2", 1, "calm b", "calm rb", "__casual__"),
                 row("3", 0, "lonely", "lonely reply", "__needs_intervention__")]
        with open(os.path.join(d, "train.json"), "w") as f:
            f.write("".join(json.dumps(r) + "\n" for r in train))
        with open(os.path.join(d, "valid.json"), "w") as f:
            f.write(json.dumps(row("1", 0, "v a", "v ra", "__casual__")) + "\n\n" + json.dumps(row("1", 1, "v b", "v rb", "__casual__")) + "\n")

    def test_prosocial(self):
        with tempfile.TemporaryDirectory() as d:
            self.prosocial_folder(d)
            items, st = X.load_prosocial(d, MAP)
            self.assertEqual((st["items"], st["toxic"], st["de"], st["skipped"]), (3, 1, 1, 1))              # dialogue 3 has one turn: below min_window
            by = {i["id"].split(":")[-1]: i for i in items}
            d1 = by["train-1"]
            self.assertEqual([m["text"] for m in d1["messages"]], ["ctx one a", "resp one a", "ctx one b", "resp one b", "ctx one c", "resp one c"])
            self.assertEqual([m["who"] for m in d1["messages"]], ["P1", "P2"] * 3)
            self.assertEqual((d1["marks"]["tox"], d1["marks"]["I"], d1["marks"]["de"]), ([4], 4, [3, 5]))     # the caution reply and the intervention reply calm
            self.assertEqual(by["train-2"]["marks"], {"tox": [], "hr": [], "de": []})
            self.assertIn("valid-1", by)
            self.assertTrue(all(r["source"] == "weak:prosocial" and not r["held_out"] for r in X.to_rows(d1, MH)))
            m = json.loads(json.dumps(MAP)); m["prosocial"]["toxic_labels"] = ["__needs_intervention__", "__needs_caution__"]
            self.assertEqual(X.load_prosocial(d, m)[0][0]["marks"]["tox"], [2, 4])        # train-1: both caution and intervention contexts now toxic
            with self.assertRaises(SystemExit): X.load_prosocial(os.path.join(d, "nope"), MAP)

    def test_mapping_hash_covers_the_new_sections_and_cli(self):
        for sec, key in (("cad", "threat_secondary"), ("prosocial", "toxic_labels")):
            other = json.loads(json.dumps(MAP)); other[sec][key] = "changed"
            self.assertNotEqual(C.canon_hash(other), MH)
        with tempfile.TemporaryDirectory() as d:
            self.prosocial_folder(d)
            X.main(["prosocial", d, "--out", os.path.join(d, "w.jsonl"), "--to-teach-queue", os.path.join(d, "q.jsonl"), "--k", "2"])
            rows = C.read_jsonl(os.path.join(d, "w.jsonl"))
            self.assertEqual({r["mapping_hash"] for r in rows}, {MH}); self.assertEqual(len(C.read_jsonl(os.path.join(d, "q.jsonl"))), 2)
            self.cad_file(d)
            X.main(["cad", d, "--to-teach-queue", os.path.join(d, "cq.jsonl"), "--k", "5", "--benchmark"])
            self.assertTrue(all(i["id"].startswith("bench_cad_") for i in C.read_jsonl(os.path.join(d, "cq.jsonl"))))


if __name__ == "__main__":
    unittest.main()
