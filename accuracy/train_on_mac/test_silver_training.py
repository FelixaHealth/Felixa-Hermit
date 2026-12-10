import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C, build_silver_training as S


def row(i, text):
    return {"id": f"weak:x:{i}", "messages": [{"who": "P1", "text": f"{text} {i} a"}, {"who": "P2", "text": f"{text} {i} b"}, {"who": "P1", "text": f"{text} {i} c"}], "marks": {"tox": [], "hr": [], "de": []}}


class SilverTraining(unittest.TestCase):
    def test_dev_copies_duplicates_and_long_chats_are_left_out(self):
        teacher = [row(i, "alpha") for i in range(30)]
        dup = dict(teacher[0], id="weak:x:dup")
        long = row(99, "w" * 40000)
        dev_row = {"id": "d1", "block": "tie", "held_out": True, "source": "silver:claude", "messages": teacher[1]["messages"], "target": {}}
        dev_th = dict(dev_row, block="th", target={"tox": [], "hr": [], "de": []})
        res = S.build(teacher + [dup, long], [], [dev_row, dev_th])
        self.assertEqual(len(res["train"]) + len(res["valid"]), 29)            # 32 in, minus a copy of DEV, a duplicate and a too-long chat
        self.assertEqual(res["left_out"], 3)
        texts = json.dumps(res["train"] + res["valid"])
        self.assertNotIn(teacher[1]["messages"][0]["text"], texts)             # the DEV chat is not in any training file

    def test_deterministic_and_the_split_is_disjoint(self):
        teacher = [row(i, "beta") for i in range(60)]
        a, b = S.build(teacher, [], []), S.build(teacher, [], [])
        self.assertEqual(a["train"], b["train"]); self.assertEqual(a["valid"], b["valid"])
        self.assertFalse({json.dumps(x) for x in a["train"]} & {json.dumps(x) for x in a["valid"]})


if __name__ == "__main__":
    unittest.main()
