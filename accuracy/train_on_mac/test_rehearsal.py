import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rehearsal_stage0 as R
from test_curriculum import weak_rows


class Rehearsal(unittest.TestCase):
    def test_builds_balanced_train_and_a_separate_valid(self):
        rows = weak_rows(30, 30, n_hr=0)
        res = R.build(rows, max_items=40, calm_share=0.4, valid_share=0.2)
        c = res["counts"]
        self.assertEqual(c["train"], sum(c["by_kind"].values())); self.assertLessEqual(c["train"], 40)
        self.assertLessEqual(c["by_kind"].get("calm", 0), int(40 * 0.4)); self.assertGreater(c["valid"], 0)
        tr = {json.dumps(e["messages"][1]) for e in res["train"]}
        va = {json.dumps(e["messages"][1]) for e in res["valid"]}
        self.assertFalse(tr & va)                       # no chat in both

    def test_refuses_held_out_rows(self):
        rows = weak_rows(5, 5, n_hr=0)
        rows[0]["held_out"] = True
        with self.assertRaises(SystemExit):
            R.build(rows)

    def test_over_long_chats_are_left_out_and_counted(self):
        rows = weak_rows(20, 20, n_hr=0)
        long_id = rows[0]["id"]
        for r in rows:
            if r["id"] == long_id:
                r["messages"] = [{"who": "P1", "text": "word " * 4000}] + r["messages"][1:]
        res = R.build(rows, max_items=40, max_seq_tokens=3700)
        self.assertGreaterEqual(res["counts"]["too_long_dropped"], 1)
        self.assertTrue(all(len(json.dumps(e)) < 3700 * 4 for e in res["train"]))

    def test_deterministic(self):
        rows = weak_rows(20, 20, n_hr=0)
        self.assertEqual(R.build(rows, 30)["counts"], R.build(rows, 30)["counts"])
        self.assertEqual(R.build(rows, 30)["train"], R.build(rows, 30)["train"])


if __name__ == "__main__":
    unittest.main()
