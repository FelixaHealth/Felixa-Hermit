"""Tests of ratings.py and library.py. Made-up positions and keys only."""
import json, os, tempfile, unittest
from study import ratings as R
from study.library import Library, load_engine_library

LIB = Library.make({"p1": "gX", "p2": "gX", "p3": "gY"})


def raw(**kw):
    base = {"chat_id": "c1", "rater_id": "H1", "kind": "human", "n_messages": 8, "marks": {"T": 1, "I": 3, "E": 5}, "patterns": ["p1"]}
    base.update(kw)
    return base


class Validate(unittest.TestCase):
    def test_clean_row(self):
        row, flags = R.check_row(raw(), LIB)
        self.assertEqual(flags, [])
        self.assertEqual(row["marks"], {"T": 1, "I": 3, "E": 5, "B": None, "I_more": [], "E_more": [], "tox": [], "hr": [], "de": []})
        self.assertEqual(row["patterns"], ["p1"])

    def test_unknown_pattern_key_rejected(self):
        with self.assertRaises(R.RatingError):
            R.check_row(raw(patterns=["p1", "nope"]), LIB)

    def test_hard_errors(self):
        for bad in (raw(chat_id=""), raw(rater_id=None), raw(kind="robot"), raw(marks={"T": 9}), raw(marks={"T": -1}), raw(marks={"T": "a"}), raw(marks={"tox": [20]}), raw(patterns="p1"),
                    raw(n_messages=0), raw(marks={"tox": "x"})):
            with self.assertRaises(R.RatingError, msg=str(bad)):
                R.check_row(bad, LIB)

    def test_order_flag(self):
        self.assertIn("order", R.check_row(raw(marks={"T": 4, "I": 2, "E": 5}), LIB)[1])          # I before T
        self.assertIn("order", R.check_row(raw(marks={"T": 2, "I": 2, "E": 5}), LIB)[1])          # T shares a message with I
        self.assertIn("order", R.check_row(raw(marks={"T": 1, "I": 5, "E": 3}), LIB)[1])          # E before I
        self.assertIn("order", R.check_row(raw(marks={"T": 1, "I": 3, "E": 5, "B": 4}), LIB)[1])  # B before E
        self.assertNotIn("order", R.check_row(raw(marks={"T": 1, "I": 3, "E": 3}), LIB)[1])       # I and E may share a message
        self.assertNotIn("order", R.check_row(raw(marks={}, patterns=[]), LIB)[1])

    def test_more_marks_flag(self):
        self.assertIn("more_before_first", R.check_row(raw(marks={"T": 1, "I": 3, "E": 5, "I_more": [2]}), LIB)[1])
        self.assertNotIn("more_before_first", R.check_row(raw(marks={"T": 1, "I": 3, "E": 5, "I_more": [4, 6]}), LIB)[1])
        self.assertIn("more_before_first", R.check_row(raw(marks={"E_more": [4]}, patterns=[]), LIB)[1])

    def test_pattern_needs_t_i_e(self):
        self.assertIn("pattern_without_tie", R.check_row(raw(marks={"T": 1, "I": 3}), LIB)[1])
        self.assertIn("pattern_without_tie", R.check_row(raw(marks={}), LIB)[1])
        self.assertNotIn("pattern_without_tie", R.check_row(raw(marks={}, patterns=[]), LIB)[1])      # 'none' is always allowed
        self.assertNotIn("pattern_without_tie", R.check_row(raw(marks=None), LIB)[1])                 # marks not answered: cannot check

    def test_missing_is_not_none(self):
        row, _ = R.check_row(raw(marks=None, patterns=None), LIB)
        self.assertIsNone(row["marks"])
        self.assertIsNone(row["patterns"])
        row, _ = R.check_row(raw(patterns=[]), LIB)
        self.assertEqual(row["patterns"], [])

    def test_validate_rows_counts(self):
        rows = [raw(), raw(), raw(chat_id="c2", patterns=["zzz"]), raw(chat_id="c3", marks={"T": 4, "I": 2, "E": 5})]
        ok, rep = R.validate_rows(rows, LIB)
        self.assertEqual((rep["n_in"], rep["n_ok"], rep["duplicates"]), (4, 2, 1))
        self.assertEqual(rep["rejected"], {"unknown pattern key(s)": 1})
        self.assertEqual(rep["flags"], {"order": 1})

    def test_file_round_trip_and_rater_kind(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "r.jsonl")
            R.write_ratings(p, [R.check_row(raw(), LIB)[0]])
            rows, rep = R.read_ratings(p, LIB)
            self.assertEqual(rep["n_ok"], 1)
            self.assertEqual(rows[0]["chat_id"], "c1")
        with self.assertRaises(R.RatingError):
            R.rater_kinds([raw(), raw(chat_id="c2", kind="ai")])

    def test_stage_sequence(self):
        self.assertEqual(R.stage_sequence({"T": 1, "I": 3, "E": 4}, 6), [0, 1, 1, 2, 3, 3])
        self.assertEqual(R.stage_sequence({"I": 2, "E": 2}, 4), [0, 0, 3, 3])
        self.assertEqual(R.stage_sequence({}, 3), [0, 0, 0])


def export_rows():
    msgs = [{"who": "P1" if i % 2 == 0 else "P2", "text": f"m{i}"} for i in range(8)]
    base = {"id": "i1", "source": "sample", "held_out": False, "messages": msgs}
    return [
        {**base, "block": "tie", "target": {"T": 1, "I": 3, "E": 5}, "answers": 2, "rater_ids": ["e1", "e2"],
         "teacher_answers": [{"rater": "e1", "target": {"T": 1, "I": 3, "E": 5, "B": None}}, {"rater": "e2", "target": {"T": 1, "I": 4, "E": 5}},
                             {"rater": "e1", "target": {"T": 0, "I": 1, "E": 2}}],            # an older answer of e1: ignored
         "patterns": [{"rater_id": "e1", "patterns": ["pressure_loop"]}, {"rater_id": "e2", "patterns": "none"}, {"rater_id": "", "patterns": ["pile_on"]}]},
        {**base, "block": "th", "target": {"tox": [3], "hr": [], "de": []}, "answers": 1, "rater_ids": ["e1"],
         "teacher_answers": [{"rater": "e1", "target": {"tox": [3], "hr": [], "de": [6]}}], "patterns": []},
    ]


class TeachLoader(unittest.TestCase):
    def test_load(self):
        lib = Library.make({"pressure_loop": "gX", "pile_on": "gY"})
        rows, rep = R.from_teach_export(export_rows(), lib, {"e1": "H1", "e2": "H2"}, date="2026-12-01")
        by = {(r["chat_id"], r["rater_id"]): r for r in rows}
        self.assertEqual(set(by), {("i1", "H1"), ("i1", "H2")})
        h1, h2 = by[("i1", "H1")], by[("i1", "H2")]
        self.assertEqual((h1["marks"]["T"], h1["marks"]["I"], h1["marks"]["E"]), (1, 3, 5))      # the newest answer, not the older one
        self.assertEqual(h1["marks"]["tox"], [3])
        self.assertEqual(h1["marks"]["de"], [6])
        self.assertEqual(h1["patterns"], ["pressure_loop"])
        self.assertEqual(h2["patterns"], [])                                                       # 'none'
        self.assertIn("th_block_missing", h2["flags"])                                             # e2 did not answer the Toxic block
        self.assertEqual(h1["kind"], "human")
        self.assertEqual(h1["n_messages"], 8)
        self.assertEqual(rep["skipped_no_rater_id"], 1)

    def test_unknown_pattern_in_export_is_rejected_not_hidden(self):
        rows, rep = R.from_teach_export(export_rows(), Library.make({"pile_on": "g"}))
        self.assertGreaterEqual(rep["rejected"].get("unknown pattern key(s)", 0), 1)

    def test_old_export_without_teacher_answers(self):
        r = export_rows()[0]
        r = {k: v for k, v in r.items() if k != "teacher_answers"}
        rows, _ = R.from_teach_export([r], None)
        self.assertEqual({x["rater_id"] for x in rows}, {"e1", "e2"})
        e1 = next(x for x in rows if x["rater_id"] == "e1")
        self.assertEqual(e1["marks"]["T"], 1)

    def test_ai_loader_forces_kind(self):
        rows, rep = R.from_ai_run([raw(kind="human", rater_id="A")], LIB)
        self.assertEqual(rows[0]["kind"], "ai")


class EngineRater(unittest.TestCase):
    def test_engine_marks_from_stages(self):
        preds = {"c1": {"fem": [0, 1, 1, 2, 3, 3, 4, 4], "tox": [4], "hr": []}, "c2": {"fem": [0, 0, 0, 0], "tox": [], "hr": []}}
        rows, rep = R.from_engine_run(preds, {"c1": 8, "c2": 4, "c3": 5}, library=LIB)
        by = {r["chat_id"]: r for r in rows}
        self.assertEqual(set(by), {"c1", "c2"})                                # c3 has no engine reading
        m = by["c1"]["marks"]
        self.assertEqual((m["T"], m["I"], m["E"], m["B"], m["tox"]), (1, 3, 4, 6, [4]))      # E = first message at S3 or higher = the red flag
        self.assertIsNone(by["c1"]["patterns"])
        self.assertTrue(by["c1"]["meta"]["exploratory"])
        self.assertIsNone(by["c2"]["marks"]["E"])


class EngineLibrary(unittest.TestCase):
    def test_39_patterns_6_groups(self):
        lib = load_engine_library()
        self.assertEqual(len(lib.keys), 39)
        self.assertEqual(len(lib.groups), 6)
        self.assertEqual(set(lib.group_of), set(lib.keys))
        self.assertIn("group", lib.levels())
        self.assertTrue(all(lib.definition_of[k] for k in lib.keys))
        self.assertEqual(lib.collapse(["pressure_loop", "bargaining"], "group"), frozenset({lib.group_of["pressure_loop"]}))


if __name__ == "__main__":
    unittest.main()
