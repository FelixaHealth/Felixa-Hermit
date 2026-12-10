"""Raters (stable IDs), the pattern step, the export fields, rater agreement, known-answer chats and the model records."""
import json, os, sqlite3, sys, tempfile, unittest
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import teach_dash as D
import teach_patterns as P
import teach_store as S

MSGS = [{"who": "Ann", "text": "ok round two"}, {"who": "Bob", "text": "sure"}, {"who": "Ann", "text": "you went the wrong way again"},
        {"who": "Bob", "text": "it was lag"}, {"who": "Ann", "text": "nice play, genius"}, {"who": "Bob", "text": "at least I try"},
        {"who": "Ann", "text": "you cost us the game"}, {"who": "Bob", "text": "whatever"}]
A = {"T": 2, "I": 4, "E": 6, "tox": [6], "hr": []}
B = {"T": 2, "I": 4, "E": 5, "tox": [5, 6], "hr": []}
LEGACY_KEYS = ["id", "block", "source", "held_out", "messages", "target", "choice", "readers", "reader_marks", "answers", "decision_ms"]

LEGACY_DDL = """
CREATE TABLE teachers(email TEXT PRIMARY KEY, added INTEGER NOT NULL, added_by TEXT NOT NULL);
CREATE TABLE items(id TEXT PRIMARY KEY, source TEXT NOT NULL, consent INTEGER NOT NULL DEFAULT 0, messages TEXT NOT NULL, reader_a TEXT NOT NULL, reader_b TEXT NOT NULL,
    a TEXT NOT NULL, b TEXT NOT NULL, pattern TEXT, blocks TEXT NOT NULL, held_out INTEGER NOT NULL DEFAULT 0, rank INTEGER NOT NULL, created INTEGER NOT NULL);
CREATE TABLE answers(item_id TEXT NOT NULL, block TEXT NOT NULL, teacher TEXT NOT NULL, choice TEXT NOT NULL, own TEXT, ms INTEGER NOT NULL DEFAULT 0, ts INTEGER NOT NULL,
    PRIMARY KEY(item_id, block, teacher));
CREATE TABLE skips(item_id TEXT NOT NULL, teacher TEXT NOT NULL, ts INTEGER NOT NULL, PRIMARY KEY(item_id, teacher));
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.old = S.PATH
        S.PATH = os.path.join(tempfile.mkdtemp(), "teach.db")

    def tearDown(self):
        S.PATH = self.old

    def many(self, n, teachers, pick=None, prefix="c", **kw):
        """n chats, each answered by every teacher. pick(teacher) gives the choice on the marks block."""
        for i in range(n):
            S.add_item(f"{prefix}{i}", "sample", MSGS, A, B, **kw)
            for t in teachers:
                S.save_answer(f"{prefix}{i}", "tie", t, (pick or (lambda x: "a"))(t), ms=2000)
                S.save_answer(f"{prefix}{i}", "th", t, "a", ms=1000)


class Raters(Base):
    def test_ids_are_stable_and_never_reused(self):
        self.assertEqual(S.rater_id("a@x.org"), "RTR-001")
        self.assertEqual(S.rater_id("b@x.org"), "RTR-002")
        self.assertEqual(S.rater_id("A@X.org"), "RTR-001")                      # the same person, whatever the case
        S.add_teacher("c@x.org", "o@x.org"); self.assertEqual(S.rater_id("c@x.org"), "RTR-003")
        S.remove_teacher("c@x.org")
        self.assertEqual(S.rater_id("c@x.org"), "RTR-003")                      # removing keeps the ID
        self.assertEqual(S.rater_id("d@x.org"), "RTR-004")

    def test_answering_gives_an_id(self):
        S.add_item("a", "sample", MSGS, A, B)
        S.save_answer("a", "tie", "who@x.org", "a")
        self.assertEqual(S.rid_map(), {"who@x.org": "RTR-001"})

    def test_old_teachers_are_migrated_without_losing_answers(self):
        c = sqlite3.connect(S.PATH); c.executescript(LEGACY_DDL)
        c.execute("INSERT INTO teachers VALUES('late@x.org', 300, 'o')"); c.execute("INSERT INTO teachers VALUES('early@x.org', 100, 'o')")
        c.execute("INSERT INTO items VALUES('a','sample',0,?,'ollama','claude',?,?,NULL,'[\"tie\"]',0,1,1)", (json.dumps(MSGS), json.dumps(A), json.dumps(B)))
        c.execute("INSERT INTO answers VALUES('a','tie','early@x.org','b',NULL,1500,150)")
        c.execute("INSERT INTO answers VALUES('a','tie','owner@x.org','a',NULL,900,50)")          # the owner taught first, and is not in teachers
        c.commit(); c.close()
        self.assertEqual(S.rid_map(), {"owner@x.org": "RTR-001", "early@x.org": "RTR-002", "late@x.org": "RTR-003"})   # in the order they first appeared
        with S.db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM answers").fetchone()[0], 2)
        rows = S.export_rows(False) + S.export_rows(True)
        self.assertEqual(len(rows), 1); self.assertEqual(rows[0]["answers"], 2)
        self.assertEqual(rows[0]["rater_ids"], ["RTR-002", "RTR-001"])                           # newest first, like the answers
        self.assertEqual(rows[0]["choice"], "b"); self.assertEqual(S.rid_map()["early@x.org"], "RTR-002")      # a second start changes nothing

    def test_no_email_in_the_export(self):
        self.many(3, ["secret.person@example.com", "other.person@example.com"])
        dump = json.dumps(S.export_rows(False) + S.export_rows(True))
        self.assertNotIn("@", dump); self.assertNotIn("example.com", dump)
        self.assertIn("RTR-001", dump)


class Export(Base):
    def test_old_fields_stay_exactly_as_they_were_and_new_ones_come_after(self):
        self.many(2, ["t@x.org", "u@x.org"])
        rows = S.export_rows(False) + S.export_rows(True)
        self.assertEqual(len(rows), 4)
        for r in rows:
            self.assertEqual(list(r)[:11], LEGACY_KEYS)
            self.assertEqual(list(r)[11:], ["rater_ids", "patterns", "teacher_answers", "consent", "label_source", "product", "trains", "tracks"])
            self.assertEqual(len(r["rater_ids"]), r["answers"])                                   # aligned with answers
            self.assertIsInstance(r["answers"], int)
        r = rows[0]
        self.assertEqual(r["target"].keys() >= {"T", "I", "E", "B"}, r["block"] == "tie")
        self.assertEqual(r["readers"], ["ollama", "claude"]); self.assertEqual(r["choice"], "a")

    def test_every_raters_own_answer_is_exported_without_email(self):
        S.add_item("a", "sample", MSGS, A, B)
        S.save_answer("a", "tie", "one@example.com", "a"); S.save_answer("a", "tie", "two@example.com", "n", {"T": 2, "I": 4, "E": 7})
        S.save_answer("a", "th", "one@example.com", "b"); S.save_answer("a", "th", "two@example.com", "z")
        rows = {r["block"]: r for r in S.export_rows(False) + S.export_rows(True)}
        for block, r in rows.items():
            ta = {x["rater"]: x["target"] for x in r["teacher_answers"]}
            self.assertEqual(set(ta), {"RTR-001", "RTR-002"}); self.assertEqual(len(r["teacher_answers"]), r["answers"])
            self.assertEqual(ta[r["rater_ids"][0]], r["target"])                                   # the newest answer is the row's target, same shape
            self.assertEqual(set(ta["RTR-001"]), set(r["target"]))
        self.assertEqual({x["rater"]: x["target"]["E"] for x in rows["tie"]["teacher_answers"]}, {"RTR-001": 6, "RTR-002": 7})
        self.assertEqual({x["rater"]: x["target"]["tox"] for x in rows["th"]["teacher_answers"]}, {"RTR-001": [5, 6], "RTR-002": []})
        self.assertNotIn("@", json.dumps(rows)); self.assertNotIn("example.com", json.dumps(rows))

    def test_pattern_answers_are_exported_with_rater_ids(self):
        S.add_item("a", "sample", MSGS, A, dict(A))
        for t, pat in (("t@x.org", ["pressure_loop"]), ("u@x.org", "none")):
            S.save_answer("a", "tie", t, "a"); S.save_answer("a", "th", t, "a"); S.save_pattern("a", t, pat)
        (row,) = [r for r in S.export_rows(False) + S.export_rows(True) if r["block"] == "tie"]
        self.assertEqual(sorted((p["rater_id"], str(p["patterns"])) for p in row["patterns"]), [("RTR-001", "['pressure_loop']"), ("RTR-002", "none")])

    def test_chat_left_for_someone_else_stays_out_of_rater_ids_and_patterns(self):
        S.add_item("a", "sample", MSGS, A, dict(A))
        S.save_answer("a", "tie", "t@x.org", "a"); S.save_pattern("a", "t@x.org", "none")
        S.skip_item("a", "t@x.org")
        self.assertEqual(S.export_rows(False) + S.export_rows(True), [])

    def test_known_answer_chats_stay_out_of_the_files(self):
        S.add_item("g", "sample", MSGS, A, B, gold={"tie": {"T": 2, "I": 4, "E": 6}, "th": {"tox": [6], "hr": []}})
        S.add_item("n", "sample", MSGS, A, B)
        for i in ("g", "n"):
            S.save_answer(i, "tie", "t@x.org", "a")
        self.assertEqual({r["id"] for r in S.export_rows(False) + S.export_rows(True)}, {"n"})
        S.set_gold("g", None)
        self.assertEqual({r["id"] for r in S.export_rows(False) + S.export_rows(True)}, {"n", "g"})


class Patterns(Base):
    def test_library_is_the_engine_library(self):
        eng = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "engine", "server")
        if not os.path.isdir(eng):
            self.skipTest("the engine is not in this checkout")
        import sync_patterns
        self.assertEqual(P.LIBRARY, sync_patterns.from_engine(), "run python3 sync_patterns.py")
        self.assertEqual(len(P.LIBRARY), 39)
        self.assertTrue(all(p["name"] and p["definition"] for p in P.LIBRARY))

    def test_a_pattern_needs_t_i_and_e(self):
        S.add_item("full", "sample", MSGS, A, dict(A))
        S.add_item("noE", "sample", MSGS, {"T": 2, "I": 4, "tox": [], "hr": []}, {"T": 2, "I": 4, "tox": [], "hr": []})
        S.add_item("one", "sample", MSGS, {"I": 3, "tox": [], "hr": []}, {"I": 3, "tox": [], "hr": []})
        for i in ("full", "noE", "one"):
            S.save_answer(i, "tie", "t@x.org", "a")
        self.assertTrue(S.pattern_ok("full", "t@x.org"))
        self.assertFalse(S.pattern_ok("noE", "t@x.org")); self.assertFalse(S.pattern_ok("one", "t@x.org"))
        for i in ("noE", "one"):
            with self.assertRaisesRegex(ValueError, "T, an I and an E"): S.save_pattern(i, "t@x.org", "none")
        S.save_pattern("full", "t@x.org", ["pressure_loop", "guilt_cycle"])
        self.assertEqual(S.item_for("t@x.org", "full")["my_pattern"], ["guilt_cycle", "pressure_loop"])
        self.assertIsNone(S.item_for("u@x.org", "full")["my_pattern"])                           # another rater does not see it

    def test_no_marks_answer_gives_no_pattern_step(self):
        S.add_item("a", "sample", MSGS, A, dict(A))
        S.save_answer("a", "tie", "t@x.org", "z")
        with self.assertRaises(ValueError): S.save_pattern("a", "t@x.org", "none")
        with self.assertRaises(ValueError): S.save_pattern("a", "nobody@x.org", "none")

    def test_the_answer_is_checked(self):
        S.add_item("a", "sample", MSGS, A, dict(A)); S.save_answer("a", "tie", "t@x.org", "a")
        for bad in (["not_a_pattern"], [], "all", None, 5, ["pressure_loop"] * 2 + ["x"], [p["key"] for p in P.LIBRARY[:6]]):
            with self.assertRaises(ValueError, msg=str(bad)): S.save_pattern("a", "t@x.org", bad)
        S.save_pattern("a", "t@x.org", ["pressure_loop", "pressure_loop"])
        self.assertEqual(S.item_for("t@x.org", "a")["my_pattern"], ["pressure_loop"])
        with self.assertRaises(LookupError): S.save_pattern("zzz", "t@x.org", "none")

    def test_changing_the_marks_drops_a_pattern_that_no_longer_fits(self):
        S.add_item("a", "sample", MSGS, A, dict(A)); S.save_answer("a", "tie", "t@x.org", "a"); S.save_pattern("a", "t@x.org", "none")
        S.save_answer("a", "tie", "t@x.org", "n", {"T": 2, "I": 4})                                # my own marks now have no E
        self.assertIsNone(S.item_for("t@x.org", "a")["my_pattern"])
        S.save_answer("a", "tie", "t@x.org", "a"); S.save_pattern("a", "t@x.org", "none")
        self.assertTrue(S.undo_answer("a", "tie", "t@x.org"))
        self.assertIsNone(S.item_for("t@x.org", "a")["my_pattern"])
        S.save_answer("a", "tie", "t@x.org", "a"); S.save_pattern("a", "t@x.org", "none")
        self.assertTrue(S.undo_pattern("a", "t@x.org")); self.assertIsNone(S.item_for("t@x.org", "a")["my_pattern"])

    def test_suggestions_come_from_the_readers_and_are_cleaned(self):
        S.add_item("a", "sample", MSGS, A, dict(A), suggestions=[{"reader": "ollama", "pattern": "blame_shifting", "why": "  Message 4 turns\nthe blame onto lag. " + "x" * 400},
                                                                  {"reader": "claude", "pattern": "made_up", "why": "no"}])
        s = S.get_item("a")["suggestions"]
        self.assertEqual([x["pattern"] for x in s], ["blame_shifting"]); self.assertLessEqual(len(s[0]["why"]), 160)
        S.add_item("b", "sample", MSGS, A, dict(A)); self.assertEqual(S.get_item("b")["suggestions"], [])       # no reader answer: no suggestion


class Gold(Base):
    def test_gold_is_checked_against_the_chat(self):
        with self.assertRaises(ValueError): S.add_item("g", "sample", MSGS, A, B, gold={"tie": {"T": 99}, "th": {}})
        with self.assertRaises(ValueError): S.add_item("g", "sample", MSGS, A, B, gold={"tie": {"T": 5, "I": 2}, "th": {}})       # out of order
        with self.assertRaises(ValueError): S.add_item("g", "sample", MSGS, A, B, gold={"tie": {}, "th": {}, "pattern": "nope"})
        self.assertTrue(S.add_item("g", "sample", MSGS, A, B, gold={"tie": {"T": 2, "I": 4, "E": 6}, "th": {"tox": [6]}, "pattern": ["pressure_loop"]}))
        self.assertEqual(S.get_item("g")["gold"]["th"], {"tox": [6], "hr": [], "de": []})


class Dashboard(Base):
    def test_agreement_low_n_and_flag(self):
        # 35 chats: r1 and r2 always agree (reader a), r3 always picks reader b (E on message 5): the marks differ, the danger answers agree
        self.many(35, ["r1@x.org", "r2@x.org", "r3@x.org"], pick=lambda t: "b" if t.startswith("r3") else "a")
        d = D.dashboard()
        pairs = {(p["a"], p["b"]): p for p in d["pairs"]}
        self.assertEqual(set(pairs), {("RTR-001", "RTR-002"), ("RTR-001", "RTR-003"), ("RTR-002", "RTR-003")})
        p12, p13 = pairs[("RTR-001", "RTR-002")], pairs[("RTR-001", "RTR-003")]
        self.assertEqual((p12["tie"]["shared"], p12["tie"]["agree"], p12["tie"]["pct"], p12["tie"]["low_n"]), (35, 35, 100, False))
        self.assertEqual((p13["tie"]["agree"], p13["tie"]["pct"]), (0, 0))
        self.assertEqual((p13["danger"]["shared"], p13["danger"]["pct"]), (35, 100))               # Toxic and High Risk are present in both
        by = {r["rater_id"]: r for r in d["raters"]}
        self.assertEqual(by["RTR-001"]["answers"], 70); self.assertEqual(by["RTR-001"]["share"]["a"], 1.0)
        self.assertEqual(by["RTR-003"]["share"]["a"], 0.5); self.assertEqual(by["RTR-003"]["share"]["b"], 0.5)
        self.assertEqual(by["RTR-001"]["avg_seconds"], 1.5)
        self.assertIsNone(by["RTR-001"]["flag"]); self.assertTrue(by["RTR-003"]["flag"])           # a rater far from the others is flagged
        self.assertEqual(d["disagreement_count"], 35)                                              # the marks of every chat split the three raters; the danger answers agree
        self.assertEqual(d["disagreements"][0]["block"], "tie")
        self.assertEqual({x["rater_id"]: x["says"] for x in d["disagreements"][0]["picks"]}, {"RTR-001": "T 3 · I 5 · E 7", "RTR-002": "T 3 · I 5 · E 7", "RTR-003": "T 3 · I 5 · E 6"})
        self.assertNotIn("@", json.dumps(d))

    def test_few_shared_chats_are_marked_low_n(self):
        self.many(5, ["r1@x.org", "r2@x.org"], pick=lambda t: "a" if t.startswith("r1") else "b")
        (p,) = D.dashboard()["pairs"]
        self.assertEqual((p["tie"]["shared"], p["tie"]["pct"], p["tie"]["low_n"]), (5, 0, True))
        self.assertFalse(any(r["flag"] for r in D.dashboard()["raters"]))                          # five chats say too little to flag anyone

    def test_only_shared_chats_count_and_toxic_and_high_risk_are_compared_by_presence(self):
        S.add_item("a", "sample", MSGS, A, B); S.add_item("b", "sample", MSGS, A, B)
        S.save_answer("a", "th", "r1@x.org", "n", {"tox": [4], "hr": []}); S.save_answer("a", "th", "r2@x.org", "n", {"tox": [6], "hr": []})   # different message, both say Toxic
        S.save_answer("b", "th", "r1@x.org", "n", {"tox": [4], "hr": []}); S.save_answer("b", "th", "r2@x.org", "n", {"tox": [], "hr": [4]})   # Toxic against High Risk
        S.save_answer("b", "tie", "r1@x.org", "a")                                                                                        # only one rater on this block
        (p,) = D.dashboard()["pairs"]
        self.assertEqual((p["danger"]["shared"], p["danger"]["agree"]), (2, 1)); self.assertEqual(p["tie"]["shared"], 0)
        self.assertIsNone(p["tie"]["pct"])

    def test_a_rater_who_left_a_chat_is_not_counted_on_it(self):
        self.many(3, ["r1@x.org", "r2@x.org"], pick=lambda t: "a" if t.startswith("r1") else "b")
        S.skip_item("c0", "r2@x.org")
        (p,) = D.dashboard()["pairs"]
        self.assertEqual(p["tie"]["shared"], 2)

    def test_known_answer_scores_are_per_rater(self):
        gold = {"tie": {"T": 2, "I": 4, "E": 6}, "th": {"tox": [6], "hr": []}, "pattern": ["pressure_loop"]}
        for i in range(4):
            S.add_item(f"g{i}", "sample", MSGS, A, B, gold=gold)
            S.save_answer(f"g{i}", "tie", "good@x.org", "a"); S.save_answer(f"g{i}", "th", "good@x.org", "a")
            S.save_pattern(f"g{i}", "good@x.org", ["pressure_loop"])
            S.save_answer(f"g{i}", "tie", "bad@x.org", "b"); S.save_answer(f"g{i}", "th", "bad@x.org", "b")
            S.save_pattern(f"g{i}", "bad@x.org", "none")
        d = D.dashboard(); by = {r["rater_id"]: r for r in d["raters"]}
        self.assertEqual({k: by["RTR-001"]["gold"][k] for k in ("items", "tie_n", "tie_ok", "danger_ok", "pattern_ok")}, {"items": 4, "tie_n": 4, "tie_ok": 4, "danger_ok": 4, "pattern_ok": 4})
        self.assertEqual({k: by["RTR-002"]["gold"][k] for k in ("tie_ok", "danger_ok", "pattern_ok")}, {"tie_ok": 0, "danger_ok": 0, "pattern_ok": 0})
        self.assertEqual(d["gold_items"], 4)
        self.assertTrue(by["RTR-002"]["flag"])                                                      # under half of the known answers right

    def test_ordinary_chats_have_no_known_answer_scores(self):
        self.many(2, ["r1@x.org"])
        self.assertIsNone(D.dashboard()["raters"][0]["gold"])


class Models(unittest.TestCase):
    def write(self, data):
        p = os.path.join(tempfile.mkdtemp(), "models.json")
        with open(p, "w") as f:
            f.write(data if isinstance(data, str) else json.dumps(data))
        return p

    def test_missing_or_broken_file_means_no_results_yet(self):
        self.assertEqual(D.models("/nonexistent/models.json"), {"found": False, "models": []})
        self.assertEqual(D.models(self.write("not json")), {"found": False, "models": []})
        self.assertEqual(D.models(self.write([])), {"found": False, "models": []})
        self.assertEqual(D.models(self.write([{"version": "x"}, 5, {"report": 3}])), {"found": False, "models": []})

    def test_records_are_sorted_and_shares_become_percent(self):
        p = self.write([{"version": "v2", "date": "2026-12-01", "n_train_chats": 400, "gate": True,
                         "report": {"T_exact": 0.61, "I_exact": 55.5, "toxic_precision": 0.9, "false_alarms_per_100": 1.5, "n_eval": 1, "bad": "x", "nan": float("nan")}},
                        {"version": "v1", "date": "2026-11-20", "n_train_chats": 100, "report": {"T_exact": 0.4}}])
        r = D.models(p)
        self.assertTrue(r["found"]); self.assertEqual([m["version"] for m in r["models"]], ["v1", "v2"])
        rep = r["models"][1]["report"]
        self.assertEqual((rep["T_exact"], rep["I_exact"], rep["toxic_precision"], rep["false_alarms_per_100"], rep["n_eval"]), (61.0, 55.5, 90.0, 1.5, 1.0))
        self.assertNotIn("bad", rep); self.assertNotIn("nan", rep)
        self.assertIs(r["models"][1]["gate"], True); self.assertIsNone(r["models"][0]["gate"])

    def test_a_dict_with_a_models_list_is_read_too(self):
        r = D.models(self.write({"models": [{"version": "a", "n_train_chats": 5, "report": {"E_exact": 0.5}}]}))
        self.assertEqual(r["models"][0]["report"]["E_exact"], 50.0)


if __name__ == "__main__":
    unittest.main()
