import csv, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C, dev_set as D, build_dataset as B
from marks_task import to_answer

KINDS = {"calm": {}, "tie": {"T": 1, "I": 3, "E": 5, "tox": [], "hr": [], "de": []}, "toxic": {"T": 1, "I": 3, "E": 5, "tox": [3, 5], "hr": [], "de": []},
         "high_risk": {"T": 1, "I": 3, "E": 5, "tox": [3], "hr": [5], "de": []}}


def made_up(n_each=6, group_every=3):
    """{id: (kind, chat dict)}: tiny made-up chats ('chat <id> line <j>'), every third one with three speakers."""
    out, k = {}, 0
    for kind in KINDS:
        for _ in range(n_each):
            cid = f"Z{k:03d}"
            who = ["A", "B", "C"] if k % group_every == 0 else ["A", "B"]
            out[cid] = (kind, {"stratum": kind, "messages": [{"n": j, "who": who[j % len(who)], "text": f"chat {cid} line {j}"} for j in range(8)]})
            k += 1
    return out


def write_samples(d, chats, name="s1.json"):
    json.dump({k: v[1] for k, v in chats.items()}, open(os.path.join(d, name), "w"))


def fake_claude(chats, wobble=(), calls=None):
    """Teacher client: answers the gold marks of the kind. Ids in `wobble` get a different T every sample (no agreement)."""
    by_text = {}
    for cid, (kind, ch) in chats.items():
        by_text["chat %s line 0" % cid] = (cid, kind)

    def client(system, user, idx):
        if calls is not None:
            calls.append(1)
        cid, kind = by_text[user.split("\n")[0].split(": ", 1)[1]]
        m = dict(KINDS[kind])
        if kind == "calm":
            m = {"tox": [], "hr": [], "de": []}
        if cid in wobble:
            m = {**m, "T": [0, 2, 4, 6, 7][idx % 5], "I": None, "E": None}
        return to_answer({k: v for k, v in m.items() if v is not None})
    return client


class Labelling(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.d = self.tmp.name
        self.chats = made_up()
        write_samples(self.d, self.chats)

    def tearDown(self):
        self.tmp.cleanup()

    def label(self, client):
        return D.run_label(client, self.d, None, 5, 4, 1, 0, 1, files=["s1.json"])

    def test_agreed_labels_and_disagreement_report(self):
        r = self.label(fake_claude(self.chats, wobble=("Z001",)))
        self.assertEqual(r["label_info"]["n_input"], 24); self.assertEqual(r["label_info"]["n_agreed"], 23)
        dis = json.load(open(os.path.join(self.d, "silver_disagreement.json")))
        self.assertEqual(list(dis["chats"]), ["Z001"]); self.assertIn("T", dis["chats"]["Z001"]["failed"])
        kept = {i["id"]: i for i in C.read_jsonl(os.path.join(self.d, "silver_agreed.jsonl"))}
        self.assertNotIn("Z001", kept)
        self.assertEqual(kept["Z019"]["marks"]["hr"], [5]); self.assertEqual(kept["Z019"]["source"], "silver:claude")

    def test_cache_makes_a_rerun_free(self):
        calls = []
        self.label(fake_claude(self.chats, calls=calls)); first = len(calls)
        self.assertEqual(first, 24 * 5)
        self.label(fake_claude(self.chats, calls=calls)); self.assertEqual(len(calls), first)

    def test_error_chats_are_not_labelled(self):
        def boom(system, user, idx):
            raise RuntimeError("down")
        r = self.label(boom)
        self.assertEqual(r["label_info"]["n_agreed"], 0); self.assertEqual(r["label_info"]["status"], {"error": 24})

    def test_compare_with_old_labels(self):
        calm = {"fem": [0] * 8}
        ids = list(self.chats)[:2]
        csvp = os.path.join(self.d, "old.csv")
        with open(csvp, "w", newline="") as f:
            w = csv.writer(f); w.writerow(["exchange", "n", "who", "text", "fem_stage", "tem_level", "red", "black", "patterns", "unsure", "dem_level", "resolved", "first_toxic_n"])
            for j in range(8):
                w.writerow([ids[0], j, "A", "x", 0, 0, 0, 0, "", 0, "", "", ""])
                w.writerow([ids[1], j, "A", "x", [0, 1, 1, 2, 2, 3, 3, 3][j], 0, 0, 0, "", 0, "", "", 3 if j == 0 else ""])
        old = D.old_marks(csvp)
        self.assertEqual((old[ids[1]]["T"], old[ids[1]]["I"], old[ids[1]]["E"], old[ids[1]]["tox_first"]), (1, 3, 5, 3))
        new = {ids[0]: {"tox": [], "hr": []}, ids[1]: {"T": 2, "I": 3, "E": 5, "tox": [3], "hr": []}}
        c = D.compare_old(new, old)
        self.assertEqual(c["n_compared"], 2); self.assertEqual(c["all_fields_agree"], 1.0)
        new[ids[1]]["I"] = 7
        self.assertEqual(D.compare_old(new, old)["fields"]["I_within1"], 0.5)


class Split(unittest.TestCase):
    def items(self):
        chats = made_up()
        out = []
        for cid, (kind, ch) in chats.items():
            m = {k: v for k, v in KINDS[kind].items()}
            m.setdefault("tox", []); m.setdefault("hr", []); m.setdefault("de", [])
            out.append({"id": cid, "messages": [{"who": x["who"], "text": x["text"]} for x in ch["messages"]], "marks": m, "agreement": 1.0})
        return out

    def test_split_is_deterministic_stratified_and_sized(self):
        it = self.items()
        a, b = D.split_ids(it, 12), D.split_ids(list(reversed(it)), 12)
        self.assertEqual(a, b); self.assertEqual(len(a), 12)
        kinds = {D.stratum_of(i["marks"], i["messages"])["kind"] for i in it if i["id"] in a}
        self.assertEqual(kinds, {"calm", "tie", "toxic", "high_risk"})
        self.assertTrue(any(D.stratum_of(i["marks"], i["messages"])["group"] for i in it if i["id"] in a))

    def test_write_split_freezes_dev_and_hashes_it(self):
        with tempfile.TemporaryDirectory() as d:
            man = D.write_split(self.items(), d, {"n_input": 24, "agreement_rate": 1.0}, None, today="2026-11-29", dev_target=12)
            dev = C.read_jsonl(os.path.join(d, "dev_silver.jsonl")); train = C.read_jsonl(os.path.join(d, "silver_train.jsonl"))
            self.assertEqual((man["dev"]["n_chats"], man["silver_train"]["n_chats"], len(dev), len(train)), (12, 12, 24, 24))
            self.assertEqual(man["dev_sha256"], C.sha256_file(os.path.join(d, "dev_silver.jsonl")))
            self.assertTrue(all(r["held_out"] and r["source"] == "silver:claude" and r["gold"] is False for r in dev))
            self.assertFalse(any(r["held_out"] for r in train)); self.assertEqual(D.verify(d), [])
            before = open(os.path.join(d, "dev_silver.jsonl")).read()
            D.write_split(self.items(), d, None, None, dev_target=5)         # frozen: asking for another size changes nothing
            self.assertEqual(open(os.path.join(d, "dev_silver.jsonl")).read(), before)
            open(os.path.join(d, "dev_silver.jsonl"), "a").write("\n")
            with self.assertRaises(SystemExit):
                D.write_split(self.items(), d)
            self.assertTrue(D.verify(d))

    def test_new_chats_after_freeze_go_to_train_and_dev_text_never_does(self):
        with tempfile.TemporaryDirectory() as d:
            it = self.items()
            D.write_split(it, d, dev_target=12)
            dev_id = next(r["id"] for r in C.read_jsonl(os.path.join(d, "dev_silver.jsonl")))
            clone = {**next(i for i in it if i["id"] == dev_id), "id": "NEW1"}          # same text under another id
            extra = {"id": "NEW2", "messages": [{"who": "A", "text": "brand new"}] * 3, "marks": {"tox": [], "hr": [], "de": []}}
            D.write_split(it + [clone, extra], d)
            ids = {r["id"] for r in C.read_jsonl(os.path.join(d, "silver_train.jsonl"))}
            self.assertNotIn("NEW1", ids); self.assertIn("NEW2", ids); self.assertNotIn(dev_id, ids)

    def test_refuse_dev_text_in_train_rows(self):
        it = self.items()
        rows = D.to_rows(it[0], False)
        with self.assertRaises(SystemExit):
            D.refuse_dev_text(rows, {C.text_hash(it[0]["messages"])})

    def test_rows_work_with_existing_tools(self):
        it = self.items()
        hr = next(i for i in it if i["marks"]["hr"])
        items = C.items_from_rows(D.to_rows(hr, True))
        g = items[hr["id"]]["gold"]
        self.assertEqual((g["T"], g["I"], g["E"], g["hr"]), (1, 3, 5, [5]))
        self.assertEqual(len(B.merge(D.to_rows(hr, False))), 1)               # silver_train rows can feed build_dataset
        with self.assertRaises(SystemExit):
            B.merge(D.to_rows(hr, True))                                       # DEV rows cannot


if __name__ == "__main__":
    unittest.main()
