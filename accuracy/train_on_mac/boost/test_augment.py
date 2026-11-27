import os, random, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from boost import augment as A
from boost._common import HeldOutError, valid_marks, text_hash
from boost._testutil import item, chat


def random_marks(rng, n):
    """Random valid marks for an n-message chat (T < I <= E < B)."""
    pos = sorted(rng.sample(range(n), 4))
    m = {}
    if rng.random() < 0.9: m["T"] = pos[0]
    if rng.random() < 0.9: m["I"] = pos[1]
    if rng.random() < 0.8: m["E"] = pos[2] if rng.random() < 0.8 else pos[1]
    if rng.random() < 0.5: m["B"] = pos[3]
    m["tox"] = sorted(rng.sample(range(n), rng.randint(0, 3)))
    m["hr"] = sorted(rng.sample(range(n), rng.randint(0, 1)))
    m["de"] = sorted(rng.sample(range(n), rng.randint(0, 2)))
    if "I" in m and rng.random() < 0.4:
        m["I_more"] = [p for p in range(m["I"] + 1, n) if rng.random() < 0.2][:2]
    return {k: v for k, v in m.items() if v != []} | {k: m.get(k, []) for k in ("tox", "hr", "de")}


class Properties(unittest.TestCase):
    def test_every_augmenter_keeps_marks_valid(self):
        rng = random.Random(1)
        made = 0
        for t in range(300):
            n = rng.randint(6, 16)
            it = item(f"i{t}", n, random_marks(rng, n))
            self.assertTrue(valid_marks(it["marks"], n))
            for v in (A.rename_speakers(it, rng), A.surface_noise(it, rng, 0.9), A.random_crop(it, rng), A.calm_negative(it)):
                if v is None: continue
                made += 1
                self.assertTrue(valid_marks(v["marks"], len(v["messages"])), (v["id"], v["marks"]))
                self.assertEqual((v["held_out"], v["parent"]), (False, it["id"])); self.assertTrue(v["source"].startswith("aug:"))
        self.assertGreater(made, 800)

    def test_crop_remaps_positions_to_the_same_messages(self):
        rng = random.Random(2)
        for t in range(200):
            n = rng.randint(8, 16); it = item(f"c{t}", n, random_marks(rng, n))
            for m in it["messages"]: m["text"] = f"unique-{t}-{m['text']}"
            v = A.random_crop(it, rng)
            if v is None: continue
            start = next(i for i, m in enumerate(it["messages"]) if m == v["messages"][0])
            for k in "TIEB":
                if it["marks"].get(k) is not None:
                    self.assertEqual(v["marks"][k], it["marks"][k] - start)
                    self.assertEqual(v["messages"][v["marks"][k]], it["messages"][it["marks"][k]])        # the mark sits on the same message
            for k in ("tox", "hr", "de"):
                for p in v["marks"][k]: self.assertEqual(v["messages"][p], it["messages"][p + start])
                self.assertEqual(sorted(v["marks"][k]), sorted(p - start for p in it["marks"][k] if start <= p < start + len(v["messages"])))

    def test_crop_refuses_to_cut_a_mark(self):
        it = item("c", 10, {"T": 2, "I": 4, "E": 6, "B": 8, "tox": [], "hr": [], "de": []})
        self.assertIsNone(A.crop_window(it, 3, 9)); self.assertIsNone(A.crop_window(it, 0, 7)); self.assertIsNone(A.crop_window(it, 5, 4))
        v = A.crop_window(it, 1, 9)
        self.assertEqual((v["marks"]["T"], v["marks"]["B"], len(v["messages"])), (1, 7, 9))

    def test_noise_never_changes_marks_or_message_count(self):
        rng = random.Random(3)
        it = item("n", 10)
        for _ in range(100):
            v = A.surface_noise(it, rng, 1.0)
            self.assertEqual((v["marks"], len(v["messages"])), (it["marks"], 10)); self.assertEqual([m["who"] for m in v["messages"]], [m["who"] for m in it["messages"]])
            self.assertTrue(all("\n" not in m["text"] for m in v["messages"]))
        self.assertEqual(A.noisy_text("   ", rng), "   ")

    def test_rename_is_a_permutation_and_remaps_mentions(self):
        rng = random.Random(4)
        it = item("r", 6, speakers=3); it["messages"][2]["text"] = "hey P1 and P3"
        v = A.rename_speakers(it, rng)
        self.assertEqual(sorted(set(m["who"] for m in v["messages"])), ["P1", "P2", "P3"])
        mp = {a["who"]: b["who"] for a, b in zip(it["messages"], v["messages"])}
        self.assertEqual(len(set(mp.values())), 3)                                                         # one new name per old name
        self.assertEqual(v["messages"][2]["text"], f"hey {mp['P1']} and {mp['P3']}")
        self.assertEqual(v["marks"], it["marks"])

    def test_calm_negative_cuts_before_first_mark(self):
        it = item("k", 10, {"T": 4, "I": 6, "tox": [6], "hr": [], "de": []})
        v = A.calm_negative(it)
        self.assertEqual((len(v["messages"]), v["marks"]), (4, {"tox": [], "hr": [], "de": []})); self.assertTrue(A.is_calm(v["marks"]))
        self.assertIsNone(A.calm_negative(item("s", 10, {"T": 1, "tox": [], "hr": [], "de": []})))          # too short
        self.assertIsNone(A.calm_negative(item("t", 10, {"T": 5, "tox": [2], "hr": [], "de": []})))         # a flag before the cut
        self.assertIsNone(A.calm_negative(item("u", 10, {"tox": [], "hr": [], "de": []})))                  # not escalated


class Guards(unittest.TestCase):
    def test_held_out_raises_everywhere(self):
        h = {**item("h"), "held_out": True}; rng = random.Random(0)
        for f in (lambda: A.rename_speakers(h, rng), lambda: A.surface_noise(h, rng), lambda: A.crop_window(h, 0, 9), lambda: A.calm_negative(h),
                  lambda: A.translate_item(h, lambda t, l: t, "es"), lambda: A.augment_dataset([h]), lambda: A.select_hard_negatives([h])):
            with self.assertRaises(HeldOutError): f()

    def test_hard_negatives_come_from_gold_only(self):
        calm = {"tox": [], "hr": [], "de": []}
        banter = item("b", 6, dict(calm)); banter["messages"][1]["text"] = "you idiot lol"
        plain = item("p", 6, dict(calm))
        hostile_marked = item("m", 6); hostile_marked["messages"][1]["text"] = "you idiot"
        got = A.select_hard_negatives([banter, plain, hostile_marked])
        self.assertEqual([g["id"] for g in got], ["b"])
        with self.assertRaises(ValueError): A.select_hard_negatives([{**banter, "source": "silver:teacher"}])
        copies = A.hard_negative_copies([banter], random.Random(0), 3)
        self.assertEqual(len(copies), 3); self.assertTrue(all(A.is_calm(c["marks"]) and looks for c in copies for looks in [A.looks_hostile(c["messages"])]))

    def test_translation_hook(self):
        it = item("t", 6)
        v = A.translate_item(it, lambda t, l: f"[{l}] {t}", "es")
        self.assertEqual((v["source"], v["marks"], v["messages"][0]["who"]), ("aug:translate:es", it["marks"], it["messages"][0]["who"])); self.assertTrue(v["messages"][0]["text"].startswith("[es]"))
        self.assertIsNone(A.translate_item(it, lambda t, l: "", "pl"))
        self.assertIsNone(A.translate_item(it, lambda t, l: None, "pl"))

    def test_augment_dataset_drops_duplicates_and_never_returns_originals(self):
        its = [item(f"g{i}", 10) for i in range(5)]
        for i, it in enumerate(its):
            for m in it["messages"]: m["text"] += f" {i}"
        out = A.augment_dataset(its, seed=1, speakers=2, noise=2, crops=1, translator=lambda t, l: t + l, langs=("es", "pl"))
        hashes = [text_hash(v["messages"]) for v in out]
        self.assertTrue(set(hashes).isdisjoint({text_hash(i["messages"]) for i in its}))
        self.assertEqual(len(hashes), len(set(hashes)))
        self.assertTrue(all(v["parent"] in {i["id"] for i in its} and not v["held_out"] for v in out))
        self.assertEqual(out, A.augment_dataset(its, seed=1, speakers=2, noise=2, crops=1, translator=lambda t, l: t + l, langs=("es", "pl")))     # seeded: same result


if __name__ == "__main__":
    unittest.main()
