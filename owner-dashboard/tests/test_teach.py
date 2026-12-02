import os, sys, tempfile, unittest
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import teach_reading as R
import teach_store as S

MSGS = [{"who": "Ann", "text": "ok round two"}, {"who": "Bob", "text": "sure"}, {"who": "Ann", "text": "you went the wrong way again"},
        {"who": "Bob", "text": "it was lag"}, {"who": "Ann", "text": "nice play, genius"}, {"who": "Bob", "text": "at least I try"},
        {"who": "Ann", "text": "you cost us the game"}, {"who": "Bob", "text": "whatever"}]
A = {"T": 2, "I": 4, "E": 6, "tox": [6], "hr": []}
B = {"T": 2, "I": 4, "E": 5, "tox": [5, 6], "hr": []}


class Reading(unittest.TestCase):
    def test_marks_from_stages(self):
        m = R.marks_from_stages([0, 0, 1, 1, 2, 2, 3, 3], [6], [])
        self.assertEqual(m, {"T": 2, "I": 4, "E": 6, "tox": [6], "hr": []})
        self.assertEqual(R.marks_from_stages([0, 0, 0], [], []), {"tox": [], "hr": []})      # a calm chat has no T, I or E

    def test_marks_from_engine_result(self):
        res = {"fem": {"exchange_results": [{"loud": {"by_message": [{"n": 1, "stage": 0}, {"n": 2, "stage": 1}, {"n": 3, "stage": 2}, {"n": 4, "stage": 3}]}}]},
               "safety": {"tem": {"matches": [{"n": 3, "stage": 3, "hr": False, "counted": True}, {"n": 2, "stage": 3, "hr": False, "game_banter": True},
                                              {"n": 4, "stage": 5, "hr": True}, {"n": 1, "stage": 1, "hr": False}]}}}
        m = R.marks_from_result(res, 4)
        self.assertEqual((m["T"], m["I"], m["E"]), (1, 2, 3))
        self.assertEqual(m["tox"], [2])          # game banter and stage 1 do not count
        self.assertEqual(m["hr"], [3])

    def test_a_t_placed_by_the_tension_layer_is_the_t_mark_and_off_is_unchanged(self):
        by = [{"n": 1, "stage": 0}, {"n": 2, "stage": 0}, {"n": 3, "stage": 2}, {"n": 4, "stage": 3}]
        res = {"fem": {"exchange_results": [{"loud": {"by_message": by}}], "marks": [{"n": 3, "mark": "T"}]}}
        self.assertEqual(R.marks_from_result(res, 4)["T"], 2)                                              # the old rule: the first message at stage 1 or higher (here it is also I)
        res["fem"]["marks"] = [{"n": 1, "mark": "T", "source": "tension"}, {"n": 3, "mark": "I"}]; res["fem"]["tension"] = {"on": True, "applied": True}
        m = R.marks_from_result(res, 4); self.assertEqual((m["T"], m["I"], m["E"]), (0, 2, 3)); self.assertTrue(R.in_order(m))
        res["fem"]["tension"] = {"on": True, "applied": False}; self.assertEqual(R.marks_from_result(res, 4)["T"], 2)          # on but nothing moved: as before

    def test_order_rule(self):
        self.assertTrue(R.in_order({"T": 1, "I": 3, "E": 5}))
        self.assertTrue(R.in_order({"I": 3}))
        self.assertFalse(R.in_order({"T": 4, "I": 3}))
        self.assertTrue(R.in_order({"I": 3, "E": 3}))        # I and E may share a message
        self.assertFalse(R.in_order({"T": 3, "I": 3}))       # T never shares with I
        self.assertFalse(R.in_order({"T": 3, "E": 3}))       # nor with E
        self.assertFalse(R.in_order({"E": 3, "B": 3}))
        self.assertFalse(R.in_order({"T": 1, "E": 0}))

    def test_diffs_and_blocks(self):
        self.assertEqual(R.diffs(A, B), ["E", "tox"])
        self.assertEqual(R.differing_blocks(A, B), {"tie", "th"})
        self.assertEqual(R.diffs(A, dict(A)), [])
        self.assertEqual(R.differing_blocks(A, {**A, "hr": [3]}), {"th"})

    def test_queue_is_every_disagreement_plus_ten_percent_of_agreed(self):
        items = [{"id": f"d{i}", "a": A, "b": B} for i in range(7)] + [{"id": f"s{i}", "a": A, "b": dict(A)} for i in range(40)]
        q = R.pick_queue(items)
        self.assertEqual(len([i for i in q if i["id"].startswith("d")]), 7)           # 100% of the disagreements
        self.assertEqual(len([i for i in q if i["id"].startswith("s")]), 4)           # 10% of the 40 agreed
        self.assertEqual([i["id"] for i in R.pick_queue(items)], [i["id"] for i in q])   # the sample does not move
        self.assertTrue(all(i["id"].startswith("d") for i in q[:7]))                     # disagreements first

    def test_out_of_order_reading_is_always_asked(self):
        bad = {"T": 5, "I": 3, "tox": [], "hr": []}
        q = R.pick_queue([{"id": "x", "a": bad, "b": dict(bad)}] + [{"id": f"s{i}", "a": A, "b": dict(A)} for i in range(30)])
        self.assertEqual(q[0]["id"], "x")

    def test_held_out_is_stable_and_about_a_fifth(self):
        ids = [f"c{i}" for i in range(2000)]
        share = sum(R.held_out(i) for i in ids) / len(ids)
        self.assertTrue(0.17 < share < 0.23, share)
        self.assertEqual([R.held_out(i) for i in ids[:50]], [R.held_out(i) for i in ids[:50]])


class Store(unittest.TestCase):
    def setUp(self):
        self.old = S.PATH
        S.PATH = os.path.join(tempfile.mkdtemp(), "teach.db")

    def tearDown(self):
        S.PATH = self.old

    def test_real_chats_need_consent_and_are_masked(self):
        with self.assertRaises(ValueError): S.add_item("r1", "real", MSGS, A, B)
        self.assertTrue(S.add_item("r1", "real", MSGS, A, B, consent=True))
        it = S.get_item("r1")
        self.assertEqual({m["who"] for m in it["messages"]}, {"P1", "P2"})
        self.assertNotIn("Ann", str(it)); self.assertNotIn("Bob", str(it))
        self.assertFalse(S.add_item("r1", "real", MSGS, A, B, consent=True))          # no duplicates

    def test_marks_must_sit_inside_the_chat(self):
        with self.assertRaises(ValueError): S.add_item("x", "sample", MSGS, {"T": 99}, B)
        with self.assertRaises(ValueError): S.add_item("x", "sample", MSGS, A, {"tox": [-1]})
        with self.assertRaises(ValueError): S.add_item("x", "sample", MSGS[:1], A, B)

    def test_stages_are_checked(self):
        with self.assertRaises(ValueError): S.add_item("x", "sample", MSGS, A, B, stages=[0, 1])                  # one number per message
        with self.assertRaises(ValueError): S.add_item("x", "sample", MSGS, A, B, stages=[0, 1, 2, 3, 4, 5, 9, 1])  # 0 to 4
        self.assertTrue(S.add_item("x", "sample", MSGS, A, B, stages=[0, 0, 1, 1, 2, 2, 3, 3]))
        self.assertEqual(S.get_item("x")["stages"], [0, 0, 1, 1, 2, 2, 3, 3])

    def test_blocks_that_differ_are_recorded(self):
        S.add_item("a", "sample", MSGS, A, B)
        S.add_item("b", "sample", MSGS, A, {**A, "hr": [3]})
        S.add_item("c", "sample", MSGS, A, dict(A))
        self.assertEqual(S.get_item("a")["blocks"], ["th", "tie"])
        self.assertEqual(S.get_item("b")["blocks"], ["th"])
        self.assertEqual(S.get_item("c")["blocks"], [])

    def test_answer_flow_undo_and_progress(self):
        S.add_item("a", "sample", MSGS, A, B); S.add_item("b", "sample", MSGS, A, dict(A))
        self.assertEqual(S.queue_for("t@x.org")[0]["id"], "a")
        S.save_answer("a", "tie", "t@x.org", "a"); S.save_answer("a", "th", "t@x.org", "n", {"tox": [6]}, ms=1500)
        self.assertEqual(S.queue_for("t@x.org")[0]["id"], "b")
        self.assertEqual(S.progress("t@x.org")["done"], 1)
        self.assertTrue(S.undo_answer("a", "th", "t@x.org"))
        self.assertEqual(S.queue_for("t@x.org")[0]["id"], "a")                          # undo brings the item back
        self.assertEqual(S.queue_for("other@x.org")[0]["id"], "a")                      # another teacher still sees it

    def test_not_sure_leaves_the_chat_for_someone_else(self):
        S.add_item("a", "sample", MSGS, A, B); S.add_item("b", "sample", MSGS, A, {**A, "hr": [3]})
        S.save_answer("a", "tie", "t@x.org", "a")
        S.skip_item("a", "t@x.org")
        first = S.queue_for("t@x.org")[0]
        self.assertEqual(first["id"], "b")                                               # my queue moves on
        self.assertEqual(S.queue_for("t@x.org", 2)[1]["id"], "a")                         # and keeps the skipped chat at the end
        other = S.queue_for("other@x.org")[0]
        self.assertEqual((other["id"], other["left_by_other"]), ("a", True))              # a teammate sees it in its place, tagged
        self.assertEqual(S.export_rows(False) + S.export_rows(True), [])                   # my answer stays out of the export
        S.save_answer("a", "tie", "other@x.org", "b")
        rows = [r for r in S.export_rows(False) + S.export_rows(True) if r["id"] == "a"]
        self.assertEqual([r["target"] for r in rows], [{"T": 2, "I": 4, "E": 5, "B": None}])           # the teammate's answer counts
        self.assertTrue(S.unskip_item("a", "t@x.org"))
        with self.assertRaises(LookupError): S.skip_item("zzz", "t@x.org")

    def test_answering_for_real_ends_the_not_sure(self):
        S.add_item("a", "sample", MSGS, A, B)
        S.skip_item("a", "t@x.org")
        S.save_answer("a", "tie", "t@x.org", "a")
        with S.db() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM skips").fetchone()[0], 0)

    def test_i_and_e_repeat_t_and_b_once_and_de_escalation_is_a_mark(self):
        S.add_item("a", "sample", MSGS, A, B)
        S.save_answer("a", "tie", "t@x.org", "n", {"T": 0, "I": 1, "I_more": [4], "E": 1, "E_more": [5], "B": 6})
        S.save_answer("a", "th", "t@x.org", "n", {"tox": [4], "de": [5, 7]})
        rows = {r["block"]: r for r in S.export_rows(False) + S.export_rows(True) if r["id"] == "a"}
        self.assertEqual(rows["tie"]["target"], {"T": 0, "I": 1, "E": 1, "B": 6, "I_more": [4], "E_more": [5]})      # I and E share message 2
        self.assertEqual(rows["th"]["target"], {"tox": [4], "hr": [], "de": [5, 7]})
        bad = [{"T": 3, "I": 4, "I_more": [3]},                  # a later I before the first I
               {"T": 1, "I": 1},                                 # T with I on one message
               {"T": 1, "E": 1},                                 # T with E on one message
               {"T": 1, "T_more": [3]},                          # T once
               {"T": 1, "I": 2, "E": 3, "B": 3},                 # B with E
               {"T": 1, "I": 2, "E": 3, "B": 5, "B_more": [6]},  # B once
               {"T": 1, "I": 2, "I_more": [1]},                  # a later I on the message of T
               {"T": 1, "I_more": [4]}]                          # more I without a first I
        for own in bad:
            with self.assertRaises(ValueError): S.save_answer("a", "tie", "t@x.org", "n", own)
        with self.assertRaises(ValueError): S.save_answer("a", "th", "t@x.org", "n", {"de": [50]})

    def test_new_readings_keep_what_the_teacher_decided(self):
        S.add_item("a", "sample", MSGS, A, B)
        S.save_answer("a", "tie", "t@x.org", "b"); S.save_answer("a", "th", "t@x.org", "a")
        before = {r["block"]: r["target"] for r in S.export_rows(False) + S.export_rows(True) if r["id"] == "a"}
        self.assertEqual(S.freeze_answers("a"), (2, 0))
        S.set_readings("a", {"T": 0, "tox": [], "hr": []}, {"T": 0, "I": 1, "tox": [1], "hr": []}, [0] * 8)
        after = {r["block"]: r["target"] for r in S.export_rows(False) + S.export_rows(True) if r["id"] == "a"}
        self.assertEqual(before["tie"], after["tie"])                                    # reader b's old marks are now the teacher's own
        self.assertEqual(before["th"]["tox"], after["th"]["tox"])
        self.assertEqual(S.get_item("a")["a"]["T"], 0)                                   # and the item carries the new readings
        self.assertIn("tie", S.get_item("a")["blocks"])

    def test_a_reading_that_breaks_the_order_cannot_be_chosen(self):
        S.add_item("a", "sample", MSGS, {"T": 4, "I": 2, "tox": [], "hr": []}, B)
        with self.assertRaises(ValueError): S.save_answer("a", "tie", "t@x.org", "a")
        S.save_answer("a", "tie", "t@x.org", "b")                                        # the other reading is fine

    def test_the_first_round_is_in_english_only(self):
        pl = [{"who": "A", "text": "Znowu zapomnialas o zakupach."}, {"who": "B", "text": "Przepraszam, mialam dzien."}, {"who": "A", "text": "Zawsze masz dzien."}]
        es = [{"who": "A", "text": "Otra vez llegas tarde."}, {"who": "B", "text": "Había mucho tráfico."}, {"who": "A", "text": "Siempre tienes una excusa."}]
        de = [{"who": "A", "text": "Du hast schon wieder nicht geantwortet."}, {"who": "B", "text": "Ich war beschäftigt."}]
        gamer = [{"who": "A", "text": "gg ez noob"}, {"who": "B", "text": "uninstall the game, trash"}, {"who": "A", "text": "nerd nerd nerd"}]
        self.assertEqual([S.detect_lang(m) for m in (pl, es, de, gamer, MSGS)], ["other", "other", "other", "en", "en"])
        S.add_item("p", "sample", pl, {"tox": [], "hr": []}, {"tox": [], "hr": []}); S.add_item("e", "sample", MSGS, A, B)
        self.assertEqual(S.queue_for("t@x.org", 5)[0]["id"], "e")                           # English first, the others wait
        self.assertEqual([i["id"] for i in S.queue_for("t@x.org", 5)], ["e"])
        self.assertEqual(S.progress("t@x.org")["total"], 1); self.assertEqual(S.progress("t@x.org")["other_languages_hidden"], 1)
        S.set_setting("english_only", "0")
        self.assertEqual([i["id"] for i in S.queue_for("t@x.org", 5)], ["e", "p"])          # the owner switched it off: English still comes first
        self.assertEqual(S.progress("t@x.org")["total"], 2)

    def test_moving_between_chats_keeps_every_answer(self):
        for i in "abc": S.add_item(i, "sample", MSGS, A, B)
        S.save_answer("a", "tie", "t@x.org", "a"); S.save_answer("a", "th", "t@x.org", "a"); S.save_answer("b", "tie", "t@x.org", "b")
        self.assertEqual([(r["id"], r["state"]) for r in S.list_for("t@x.org")], [("a", "done"), ("b", "partial"), ("c", "new")])
        it = S.item_for("t@x.org", "a")
        self.assertEqual({k: v["choice"] for k, v in it["answered"].items()}, {"tie": "a", "th": "a"})        # any chat can be opened with the teacher's own answers on it
        self.assertEqual(S.item_for("other@x.org", "a")["answered"], {})
        self.assertIsNone(S.item_for("t@x.org", "zzz"))
        S.save_answer("a", "th", "t@x.org", "b")                                                              # changing an answer on an old chat replaces it
        self.assertEqual(S.item_for("t@x.org", "a")["answered"]["th"]["choice"], "b")

    def test_own_marks_are_checked(self):
        S.add_item("a", "sample", MSGS, A, B)
        with self.assertRaises(ValueError): S.save_answer("a", "tie", "t@x.org", "n", {"T": 4, "I": 3})      # I before T
        with self.assertRaises(ValueError): S.save_answer("a", "tie", "t@x.org", "n", {"T": 2, "E": 2})      # two marks on one message
        with self.assertRaises(ValueError): S.save_answer("a", "th", "t@x.org", "n", {"tox": [50]})
        with self.assertRaises(ValueError): S.save_answer("a", "th", "t@x.org", "maybe")
        with self.assertRaises(LookupError): S.save_answer("zzz", "tie", "t@x.org", "a")
        S.save_answer("a", "tie", "t@x.org", "n", {"T": 1, "I": 3, "E": 5})
        S.save_answer("a", "th", "t@x.org", "z")

    def test_export_keeps_held_out_apart_and_never_sends_real_chats_without_consent(self):
        import teach_reading as RR
        ids = [f"i{n}" for n in range(60)]
        for i in ids: S.add_item(i, "sample", MSGS, A, B)
        for i in ids:
            S.save_answer(i, "tie", "t@x.org", "b"); S.save_answer(i, "th", "t@x.org", "n", {"tox": [6]})
        train, held = S.export_rows(False), S.export_rows(True)
        self.assertTrue(train and held)
        self.assertEqual({r["id"] for r in train} & {r["id"] for r in held}, set())
        self.assertTrue(all(RR.held_out(r["id"]) for r in held)); self.assertFalse(any(RR.held_out(r["id"]) for r in train))
        row = next(r for r in train if r["block"] == "tie")
        self.assertEqual(row["target"], {"T": 2, "I": 4, "E": 5, "B": None})                       # choice b: reader b's marks
        row = next(r for r in train if r["block"] == "th")
        self.assertEqual(row["target"], {"tox": [6], "hr": [], "de": []})                          # own marks

    def test_latest_answer_wins_in_the_export(self):
        S.add_item("a", "sample", MSGS, A, B)
        S.save_answer("a", "tie", "t@x.org", "a")
        with S.db() as c: c.execute("UPDATE answers SET ts=ts-100")
        S.save_answer("a", "tie", "u@x.org", "z")
        S.add_item("h", "sample", MSGS, A, B)
        rows = S.export_rows(True) + S.export_rows(False)
        mine = next(r for r in rows if r["id"] == "a" and r["block"] == "tie")
        self.assertEqual(mine["choice"], "z"); self.assertEqual(mine["answers"], 2)

    def test_teachers(self):
        S.add_teacher("T@X.org", "owner@x.org")
        self.assertTrue(S.is_teacher("t@x.org")); self.assertEqual(S.teachers(), ["t@x.org"])
        S.remove_teacher("t@x.org"); self.assertFalse(S.is_teacher("t@x.org"))


if __name__ == "__main__":
    unittest.main()


class RealFirst(unittest.TestCase):
    def test_real_chats_come_first_only_when_asked(self):
        S.add_item("rf_sample", "sample", MSGS, A, B)
        S.add_item("rf_real", "real", MSGS, A, B, consent=True)
        try:
            S.set_setting("real_first", "0")
            self.assertFalse(S.real_first())
            ids = [x["id"] for x in S.queue_for("someone@example.com", 500)]
            self.assertLess(ids.index("rf_sample"), ids.index("rf_real"))              # the sample chat is ahead by default
            S.set_setting("real_first", "1")
            self.assertTrue(S.real_first())
            ids = [x["id"] for x in S.queue_for("someone@example.com", 500)]
            self.assertLess(ids.index("rf_real"), ids.index("rf_sample"))              # the owner's own chat jumps ahead
        finally:
            S.set_setting("real_first", "0")
