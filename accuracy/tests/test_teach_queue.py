import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import teach_queue as Q

def chat(n=6): return {"messages": [{"n": i, "who": "A" if i % 2 else "B", "text": f"line {i}"} for i in range(n)]}
def pred(fem, tox=(), hr=()): return {"fem": fem, "tem": [0] * len(fem), "tox": list(tox), "hr": list(hr)}

class Build(unittest.TestCase):
    def test_disagreements_all_in_agreed_sampled_and_stages_kept(self):
        chats = {f"c{i}": chat() for i in range(60)}
        pa = {k: pred([0, 1, 2, 3, 3, 3], [3]) for k in chats}
        pb = {k: pred([0, 1, 2, 3, 3, 3], [3]) for k in chats}
        for k in list(chats)[:5]: pb[k] = pred([0, 1, 1, 2, 3, 3], [3], [4])           # five chats where the readers differ
        items = Q.build(chats, pa, pb, "ollama", "claude", "sample", "", False, 0.10)
        dis = [i for i in items if i["id"] in list(chats)[:5]]
        self.assertEqual(len(dis), 5); self.assertEqual(len(items), 5 + 6)              # 100% of the differences, 10% of the 55 agreed (5.5 rounds to 6)
        self.assertTrue(all(i["id"] in list(chats)[:5] for i in items[:5]))             # differences come first
        d = dis[0]
        self.assertEqual(d["a"], {"T": 1, "I": 2, "E": 3, "tox": [3], "hr": []})
        self.assertEqual(d["b"], {"T": 1, "I": 3, "E": 4, "tox": [3], "hr": [4]})                # reader b reaches S2 and S3 one message later
        self.assertEqual(len(d["stages"]), 6); self.assertEqual(d["messages"][2]["text"], "line 2")

    def test_prefix_source_and_missing_readings(self):
        chats = {"x": chat(), "y": chat()}
        items = Q.build(chats, {"x": pred([0] * 6)}, {"x": pred([0] * 6), "y": pred([0] * 6)}, "rules", "claude", "real", "r_", True, 0.10)
        self.assertEqual([i["id"] for i in items], ["r_x"])                              # y has no reading from reader a
        self.assertEqual((items[0]["source"], items[0]["consent"], items[0]["reader_a"]), ("real", True, "rules"))

if __name__ == "__main__": unittest.main()
