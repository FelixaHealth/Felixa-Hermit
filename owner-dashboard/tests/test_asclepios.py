"""Asclepios practice: later messages stay hidden, locked answers stay as given, the marks are worked out, and nothing reaches training."""
import http.client, json, os, sys, tempfile, threading, time, unittest
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from unittest import mock
import subprocess
import asclepios_datasets as D
import asclepios_store as A, teach_store as TS

CHAT = "09:00 P1: log is empty\n09:01 P2: fine, if you say so\n09:02 P1: you are useless\n09:03 P2 >3: that hurt\n15:00 P1: ten o'clock then"
NO = dict.fromkeys(A.QUESTIONS, "n")


class Base(unittest.TestCase):
    def setUp(self):
        self.old = A.PATH, TS.PATH
        d = tempfile.mkdtemp(); A.PATH, TS.PATH = os.path.join(d, "asclepios.db"), os.path.join(d, "teach.db")

    def tearDown(self):
        A.PATH, TS.PATH = self.old

    def code_all(self, who, cid, tense=()):
        for n in range(1, len(A.chat(cid)["messages"]) + 1):
            A.save_step1(who, cid, n, {**NO, "tension": "y" if n in tense else "n"}, "", False)


class Rating(Base):
    def test_later_messages_are_never_sent(self):
        cid = A.add_chat("x", CHAT)
        self.assertEqual([m["n"] for m in A.extract("a@x.org", cid, 3)["messages"]], [1, 2, 3])
        A.set_limit("context", 1)
        self.assertEqual([m["n"] for m in A.extract("a@x.org", cid, 3)["messages"]], [2, 3])

    def test_messages_come_in_chat_order_and_marks_wait_for_the_lock(self):
        cid = A.add_chat("x", CHAT)
        other = A.add_chat("y", CHAT)
        size, seen = len(A.chat(cid)["messages"]), []
        while item := A.next_item("b@x.org"):
            seen.append((item["chat"], item["n"]))
            A.save_step1("b@x.org", item["chat"], item["n"], dict.fromkeys(A.QUESTIONS, "n"), "", False)
        first = seen[0][0]
        self.assertEqual(seen, [(c, n) for c in (first, cid + other - first) for n in range(1, size + 1)])
        A.delete_chat(other)
        self.assertEqual(A.next_item("a@x.org")["n"], A.next_item("a@x.org")["n"])
        with self.assertRaises(ValueError):
            A.lock("a@x.org")
        self.code_all("a@x.org", cid)
        with self.assertRaises(LookupError):
            A.locked_chat("a@x.org", cid)
        A.lock("a@x.org")
        self.assertEqual(A.locked_chat("a@x.org", cid)["id"], cid)
        self.assertEqual(set(A.locked_chat("a@x.org", cid)["auto"]), {"T", "T'", "I", "E", "B", "D"})
        with self.assertRaises(ValueError):
            A.save_step1("a@x.org", cid, 1, NO, "", False)
        self.assertIsNone(A.previous_item("a@x.org"))

    def test_back_goes_to_the_answer_before(self):
        cid = A.add_chat("x", CHAT)
        first = A.next_item("a@x.org"); A.save_step1("a@x.org", cid, first["n"], NO, "", False)
        second = A.next_item("a@x.org"); A.save_step1("a@x.org", cid, second["n"], NO, "", False)
        self.assertEqual(A.previous_item("a@x.org")["n"], second["n"])
        self.assertEqual(A.previous_item("a@x.org", cid, second["n"])["n"], first["n"])

    def test_cannot_classify_needs_a_reason(self):
        cid = A.add_chat("x", CHAT)
        with self.assertRaises(ValueError):
            A.save_step1("a@x.org", cid, 1, {**NO, "tension": "c"}, "", False)
        with self.assertRaises(ValueError):
            A.save_step1("a@x.org", cid, 1, {"tension": "y"}, "", False)

class Derived(Base):
    def test_exchanges_and_t_marks(self):
        msgs = A.parse(CHAT)
        self.assertEqual(A.exchanges(msgs, 4), [1, 1, 1, 1, 2])
        self.assertEqual(A.tension_marks(msgs, {1, 2, 4, 5}, 4, 3), {"T": [1], "T'": [2, 4]})
        self.assertEqual(A.tension_marks(msgs, {2, 4, 5}, 4, 3), {"T": [], "T'": []})           # no other person answers with tension
        msgs[4]["reply"] = 4
        self.assertEqual(A.exchanges(msgs, 4), [1, 1, 1, 1, 1])

    def test_t_needs_an_answer_in_reach(self):
        msgs = A.parse("P1: a\nP2: b\nP2: c\nP2: d\nP2: e\nP3 #2: f")
        self.assertEqual(A.tension_marks(msgs, {1, 5}, 4, 3)["T"], [])                          # four messages later
        self.assertEqual(A.tension_marks(msgs, {1, 4}, 4, 3)["T"], [1])
        self.assertEqual(A.tension_marks(msgs, {1, 6}, 4, 3)["T"], [])                          # another conversation
        msgs[4]["reply"] = 1
        self.assertEqual(A.tension_marks(msgs, {1, 5}, 4, 3)["T"], [1])                         # a direct reply always counts

    def test_days_and_bad_lines(self):
        self.assertEqual([m["at"] for m in A.parse("23:59 P1: a\n00:01 P2: b")], [1439, 1441])
        for bad in ("Ann: hello\nP1: x", "P1 >2: a\nP2: b", "P1: only one"):
            with self.assertRaises(ValueError):
                A.parse(bad)

    def test_marks_come_from_the_five_answers(self):
        msgs = A.parse(CHAT)
        codes = {n: dict(NO) for n in range(1, 6)}
        for n, key in ((1, "tension"), (2, "tension"), (3, "incident"), (3, "escalation"), (4, "escalation"), (4, "breakdown"), (5, "deesc")):
            codes[n][key] = "y"
        self.assertEqual(A.marks_of(msgs, codes, 4, 3), {"T": [1], "T'": [2], "I": [3], "E": [4], "B": [4], "D": [5]})
        codes[1]["incident"] = "y"                                                              # an attacked message is never T, and T comes before I
        self.assertEqual((A.marks_of(msgs, codes, 4, 3)["T"], A.marks_of(msgs, codes, 4, 3)["I"]), ([], [1]))

    def test_answers_to_other_questions_are_asked_again(self):
        cid = A.add_chat("x", CHAT); self.code_all("a@x.org", cid); A.lock("a@x.org")
        with A.db() as c:
            c.execute("UPDATE step1 SET codes=?", (json.dumps({"tension": "y", "deesc": "n"}),))
        self.assertEqual((A.progress("a@x.org")["done"], A.next_item("a@x.org")["n"], A.previous_item("a@x.org")), (0, 1, None))
        A.save_step1("a@x.org", cid, 1, NO, "", False)
        self.assertEqual(A.progress("a@x.org")["done"], 1)

    def test_what_followed_comes_from_the_answers(self):
        lim = {k: v[0] for k, v in A.LIMITS.items()}
        msgs = A.parse("P1: you are useless\nP2: that hurt\nP1: sorry, we do it together?\nP2: ok, page one\nP3: take your time\nP1: thanks")
        codes = {n: dict(NO) for n in range(1, 7)}
        codes[1]["incident"] = codes[2]["tension"] = codes[3]["deesc"] = codes[3]["kind"] = "y"
        out = A.followed_of(msgs, codes, lim)
        self.assertEqual(out[2], {"resp": "supportive", "later": "n", "restored": "y"})
        self.assertEqual(out[3], {"repair": "accepted"})
        for key in ("incident", "incivility"):                                                  # an attack or rudeness rejects the repair and reads as a hostile reply
            self.assertEqual(A.followed_of(msgs, {**codes, 4: {**NO, key: "y"}}, lim)[3], {"repair": "rejected"})
            self.assertEqual(A.followed_of(msgs, {**codes, 2: {**NO, key: "y"}}, lim)[1]["resp"], "hostile")
        codes[4]["incident"] = "y"
        self.assertEqual(A.followed_of(msgs[:3], {n: codes[n] for n in (1, 2, 3)}, lim)[3], {"repair": "unanswered"})

    def test_agreement_and_consensus_keep_the_originals(self):
        cid = A.add_chat("x", CHAT)
        for who, tense, onset in (("a@x.org", {1, 2}, 3), ("b@x.org", {1, 2, 4}, 4)):
            for n in range(1, 6):
                A.save_step1(who, cid, n, {**NO, "tension": "y" if n in tense else "n", "incident": "y" if n == onset else "n"}, "", False)
            A.lock(who)
        r = A.results("a@x.org", "b@x.org")
        self.assertEqual(r["marks"]["I"], {"n": 1, "same": 0, "one": 0, "offsets": [1]})
        self.assertEqual(r["marks"]["T"]["same"], 1)
        self.assertEqual(r["codes"]["tension"]["pct"], 80)
        self.assertGreater(r["codes"]["resp"]["n"], 0)
        A.agree("a@x.org", "b@x.org", cid, 4, "tension", "unresolved")
        r2 = A.results("a@x.org", "b@x.org")
        self.assertEqual((r2["unresolved"], r2["codes"]["tension"]), (1, r["codes"]["tension"]))

    def test_kappa(self):
        self.assertEqual(A.kappa([("y", "y"), ("n", "n")])["kappa"], 1.0)
        self.assertIsNone(A.kappa([("n", "n")])["kappa"])

    def test_nothing_reaches_training(self):
        A.add_practice(); cid = A.chats()[0]["id"]; self.code_all("a@x.org", cid)
        self.assertEqual(TS.export_rows(False) + TS.export_rows(True), [])
        with TS.db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM items").fetchone()[0], 0)


class Projects(Base):
    def test_labels_come_from_the_upload_and_the_messages(self):
        pid = A.add_project("Base camp")
        cid = A.add_chat("x", CHAT, pid, "2026-03-01", "voice", "  lunar   analogue ")
        x = A.labelled()[0]
        self.assertEqual({k: x[k] for k in ("project", "day", "kind", "env", "n", "speakers", "start", "minutes")},
                         {"project": pid, "day": "2026-03-01", "kind": "voice", "env": "lunar analogue", "n": 5, "speakers": 2, "start": "09:00", "minutes": 360})
        A.label_chat(cid, pid, "", "text", "office")
        A.delete_project(pid)                                    # the study goes, its chat stays in the database
        self.assertEqual((A.projects(), A.labelled()[0]["project"], A.labelled()[0]["env"]), ([], 0, "office"))
        for bad in ((0, "1 March", "text", ""), (0, "", "video", "")):
            with self.assertRaises(ValueError):
                A.label_chat(cid, *bad)
        with self.assertRaises(LookupError):
            A.add_chat("y", CHAT, 99)

    def test_sittings_split_at_a_long_pause(self):
        cid = A.add_chat("x", CHAT)
        real = time.time
        try:
            for at, n, secs in ((1000, 1, 40), (1100, 2, 60), (1200, 2, 5000), (9000, 3, 30)):
                time.time = lambda: at
                A.save_step1("a@x.org", cid, n, NO, "", False, secs)
        finally:
            time.time = real
        self.assertEqual([(s["messages"], s["secs"], s["start"], s["end"]) for s in A.sittings()], [(1, 30, 8970, 9000), (2, 700, 960, 1200)])


class Training(Base):
    def test_only_switched_on_finished_chats_reach_training(self):
        import asclepios_train as R, teach_store as T
        sent = lambda: [r for h in (False, True) for r in T.export_rows(h) if r["id"].startswith("res-")]
        p = A.add_project("P"); cid = A.add_chat("x", CHAT, p)
        for who, tense in (("a@x.org", {1}), ("b@x.org", set())):
            self.code_all(who, cid, tense); A.lock(who)
        R.sync(); self.assertEqual(sent(), [])                                    # off by default
        with self.assertRaises(ValueError):
            A.set_train(p, True)                                                  # no consent, no switch
        A.set_train(p, True, True); R.sync(); self.assertEqual(sent(), [])         # a difference is still open
        for d in A.results("a@x.org", "b@x.org")["diffs"]:
            A.agree("a@x.org", "b@x.org", d["chat"], d["n"], d["code"], "n")
        R.sync(); rows = sent()
        self.assertTrue(rows)
        self.assertEqual({r["held_out"] for r in rows}, {rows[0]["held_out"]})    # one chat is never split between training and the check
        self.assertEqual(len(rows[0]["research"]["answers"]), len(rows[0]["messages"]))
        A.set_train(p, False); R.sync(); self.assertEqual(sent(), [])             # switching off takes it back out

class Play(Base):
    def test_play_is_chosen_before_rating_and_changes_no_answer(self):
        p = A.add_project("P"); cid = A.add_chat("x", CHAT, p)
        self.assertIsNone(A.extract("a@x.org", cid, 1)["play"])                   # off by default
        A.set_play(p, True)
        self.assertEqual(A.extract("a@x.org", cid, 1)["play"], {"done": []})
        self.code_all("a@x.org", cid); self.code_all("a@x.org", cid)              # answering again counts a message once
        self.assertEqual(len(A.extract("a@x.org", cid, 1)["play"]["done"]), len(A.chat(cid)["messages"]))
        self.assertEqual(A.play_of("b@x.org", cid), {"done": []})                 # nothing of another rater
        with self.assertRaises(ValueError):
            A.set_play(p, False)


class Library(Base):
    def test_a_project_answers_its_own_set_and_keeps_it_while_locked(self):
        sid = A.add_set("Care", "empathy"); A.save_question(sid, "", "Does it show care?", "Kind words.")
        p = A.add_project("P"); A.choose_set(p, sid); cid = A.add_chat("x", CHAT, p)
        item = A.extract("a@x.org", cid, 1); key = item["questions"][0][0]
        A.save_step1("a@x.org", cid, 1, {key: "y"}, "", False)
        A.lock_project(p, True)
        A.save_question(sid, key, "Another wording?", "")                           # the library moves on
        self.assertEqual(A.extract("a@x.org", cid, 2)["questions"][0][2], "Does it show care?")   # the project does not
        with self.assertRaises(ValueError):
            A.choose_set(p, 0)
        for who in ("a@x.org", "b@x.org"):
            for n in range(1, len(A.chat(cid)["messages"]) + 1):
                A.save_step1(who, cid, n, {key: "y"}, "", False)
            A.lock(who)
        r = A.results("a@x.org", "b@x.org", p)
        self.assertEqual((r["labels"][key], r["codes"][key]["pct"]), ("Does it show care?", 100))
        self.assertEqual(r["marks"]["T"]["n"], 0)                                   # no turning points without the ten
        self.assertEqual(A.locked_chat("a@x.org", cid)["auto"]["I"], [])

    def test_nothing_is_locked_until_the_owner_locks_it(self):
        import asclepios_questions as Q
        old = Q.BUILTIN[0]
        A.save_question(0, "tension", old[2], "My own definition.", "Strain")            # the ten are open, and keep their keys
        first = A.set_of(0)["questions"][0]
        self.assertEqual(first, ["tension", "Strain", old[2], "My own definition."])
        self.assertTrue(Q.marked(A.set_of(0)["questions"]))
        A.set_lock("tension", True)
        for act in (lambda: A.save_question(0, "tension", "New?", ""), lambda: A.delete_question(0, "tension")):
            with self.assertRaises(ValueError):
                act()
        A.set_lock("tension", False)
        A.delete_question(0, "tension")
        self.assertFalse(Q.marked(A.set_of(0)["questions"]))

    def test_a_definition_keeps_the_key_and_a_new_question_takes_a_new_one(self):
        sid = A.add_set("Care", "other")
        A.save_question(sid, "", "Does it show care?", "", "Care")
        key = A.set_of(sid)["questions"][0][0]
        A.save_question(sid, key, "Does it show care?", "Warmth towards a person.", "Care")
        self.assertEqual(A.set_of(sid)["questions"][0], [key, "Care", "Does it show care?", "Warmth towards a person."])
        A.save_question(sid, key, "Is it kind?", "Warmth towards a person.", "Care")
        self.assertNotEqual(A.set_of(sid)["questions"][0][0], key)


class Parts(Base):
    """Research trains different parts: each ticked group on its own, and only with what raters were asked."""
    def rate(self, pid, cid, key):
        keys = A.keys_of(cid)
        for who in ("a@x.org", "b@x.org"):
            for n in range(1, len(A.chat(cid)["messages"]) + 1):
                A.save_step1(who, cid, n, {k: "y" if k == key and n == 2 else "n" for k in keys}, "", False)
            A.lock(who)

    def lab(self):
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "accuracy", "train_on_mac"))
        import asclepios_train, research_tasks
        return asclepios_train, research_tasks

    def test_each_group_is_a_part_and_one_can_be_left_out(self):
        import json
        AT, R = self.lab()
        sid = A.add_set("Care", "empathy"); A.save_question(sid, "", "Does it show care?", "Warmth towards a person.", "Care")
        pid = A.add_project("P"); A.choose_signals(pid, [sid]); cid = A.add_chat("x", CHAT, pid)     # no escalation signals at all
        A.set_train(pid, True, True); self.rate(pid, cid, A.set_of(sid)["questions"][0][0])
        rows = AT.rows_of(pid, A.chat(cid))
        self.assertEqual([(p["part"], p["marks"]) for p in rows[0]["research"]["parts"]], [("Care", False)])
        made = [e["messages"] for _, e in R.examples(rows)]
        self.assertNotIn("toxic", made[0][0]["content"])
        self.assertIn("Care: Warmth towards a person.", made[0][0]["content"])
        self.assertIn(2, [n for m in made for n in json.loads(m[2]["content"])["Care"]])
        self.assertEqual(R.score(rows[:1], lambda system, user: made[0][2]["content"])["Care"]["unreadable"], 0)
        A.set_part(pid, sid, False)
        self.assertEqual(AT.rows_of(pid, A.chat(cid)), [])

    def test_the_escalation_part_says_nothing_about_toxic_or_high_risk(self):
        import json
        AT, R = self.lab()
        pid = A.add_project("P"); cid = A.add_chat("x", CHAT, pid); self.rate(pid, cid, "tension")
        made = [e["messages"] for _, e in R.examples(AT.rows_of(pid, A.chat(cid)))]
        marks = next(m for m in made if m[0]["content"].startswith("You read a chat between people and mark"))
        for word in ("toxic", "high_risk"):
            self.assertNotIn(word, marks[0]["content"] + marks[2]["content"])
        self.assertIn("T", json.loads(marks[2]["content"]))


class SharedFromApps(unittest.TestCase):
    def test_shared_chats_come_in_once_and_leave_when_taken_back(self):
        d = tempfile.mkdtemp()
        a, t, A.PATH, TS.PATH = A.PATH, TS.PATH, os.path.join(d, "a.db"), os.path.join(d, "t.db")
        try:
            msgs = json.dumps([{"who": "P1", "text": "You said\nyou would."}, {"who": "P2", "text": "I will."}])
            with TS.db() as c:
                c.execute("INSERT INTO items(id, source, messages, reader_a, reader_b, a, b, blocks, rank, created) VALUES(?, 'real', ?, '', '', '{}', '{}', '[]', 1, 1)", ("app-" + "a" * 24, msgs))
            self.assertEqual((A.apps_waiting(), A.add_apps(), A.add_apps(), A.apps_waiting()), (1, 1, 0, 0))
            self.assertEqual(A.labelled()[-1]["n"], 2)
            self.assertEqual(A.prune_app(), 0)
            TS.delete_item("app-" + "a" * 24)
            self.assertEqual((A.prune_app(), A.labelled()), (1, []))
        finally:
            A.PATH, TS.PATH = a, t


class Clusters(unittest.TestCase):
    def test_a_rater_locks_the_messages_then_names_the_pattern_of_each_cluster(self):
        import asclepios_clusters as C
        d = tempfile.mkdtemp()
        old, A.PATH = A.PATH, os.path.join(d, "a.db")
        try:
            pid, who = A.add_project("Study"), "r@example.com"
            A.add_member(pid, who)
            cid = A.add_chat("c", "P1: a\nP2: b\nP1: c\nP2: d\nP1: e", pid)
            C.configure(pid, {**C.DEFAULT, "size": 2})
            self.assertEqual(C.make(pid), 2)
            self.assertEqual(C.ranges()[cid], "1-2, 3-5")
            self.assertIsNone(C.next_item(who))                       # the messages come first
            for n in range(1, 6):
                A.save_step1(who, cid, n, {k: "n" for k in A.keys_of(cid)}, "", False)
            self.assertTrue(C.next_item(who)["seal"])
            self.assertRaises(LookupError, C.save, who, cid, 1, 2, "Repair", "")
            C.open_chat(who, cid)
            item = C.next_item(who)
            self.assertEqual((item["first"], item["last"], len(item["messages"])), (1, 2, 2))
            self.assertRaises(ValueError, C.save, who, cid, 1, 2, C.OTHER, "")
            C.save(who, cid, 1, 2, "Repair", "")
            self.assertRaises(ValueError, C.configure, pid, None)     # started: the setup stays
            self.assertRaises(ValueError, C.set_ranges, cid, "1-5")
            C.save(who, cid, 3, 5, C.NONE, "")
            self.assertIsNone(C.next_item(who))
            self.assertEqual(C.agreement(who, who)["pct"], 100)
        finally:
            A.PATH = old

    def test_flags_make_clusters_only_after_every_rater_finished(self):
        import asclepios_clusters as C
        self.assertEqual(C._around([2, 3, 12], 14, 4), [(1, 4), (10, 13)])
        self.assertEqual(C._every(5, 2), [(1, 2), (3, 5)])


class PracticeCheck(unittest.TestCase):
    def test_a_rater_answers_the_examples_right_before_each_sitting(self):
        import asclepios_demo as M
        d = tempfile.mkdtemp()
        old, A.PATH = A.PATH, os.path.join(d, "a.db")
        try:
            pid, who = A.add_project("Study"), "r@example.com"
            A.add_member(pid, who)
            first = M.next_card(who, pid)
            self.assertEqual((first["n"], first["of"]), (1, len(M.STANDARD)))
            self.assertFalse(M.answer(who, pid, first["card"], "n")["ok"])
            self.assertEqual(M.next_card(who, pid)["card"], first["card"])
            for x in M.STANDARD:
                self.assertTrue(M.answer(who, pid, M.next_card(who, pid)["card"], x["answer"])["ok"])
            self.assertIsNone(M.next_card(who, pid))
            with mock.patch("time.time", return_value=time.time() + A.BREAK + 60):
                self.assertEqual(M.next_card(who, pid)["n"], 1)               # a new sitting starts with the check
            M.configure(pid, [])
            self.assertEqual(M.cards(pid), [])
            self.assertRaises(LookupError, M.answer, "x@example.com", pid, first["card"], "y")
        finally:
            A.PATH = old

    def test_a_shared_chat_cannot_move_into_a_study(self):
        d = tempfile.mkdtemp()
        old, A.PATH = A.PATH, os.path.join(d, "a.db")
        try:
            pid = A.add_project("Study")
            cid = A.add_chat("c", "P1: a\nP2: b")
            with A.db() as c:
                c.execute("UPDATE chats SET app='app-x' WHERE id=?", (cid,))
            self.assertRaises(ValueError, A.label_chat, cid, pid)
        finally:
            A.PATH = old


class PlainWords(unittest.TestCase):
    def test_everyday_words_follow_the_standard_definition_only(self):
        import asclepios_questions as Q
        self.assertEqual(set(Q.PLAIN), Q.KEYS)
        self.assertTrue(Q.plain("tension", Q.BUILTIN[0][3]))
        self.assertIsNone(Q.plain("tension", "The owner's own wording."))


class ChatImport(unittest.TestCase):
    def test_a_real_export_is_coded_and_trains_after_the_owner_rates_it(self):
        import asclepios_import as F, asclepios_train as R, teach_ingest as I
        d = tempfile.mkdtemp()
        a, t, A.PATH, TS.PATH = A.PATH, TS.PATH, os.path.join(d, "a.db"), os.path.join(d, "t.db")
        try:
            msgs = [{"who": w, "text": x, "at": f"2026-05-01T10:0{i}:00"} for i, (w, x) in enumerate([("Anna Nowak", "Bob you broke it"), ("Bob", "no I did not"), ("Anna Nowak", "you did"), ("Bob", "ok sorry")])]
            with mock.patch.object(I, "read_file", return_value={"messages": msgs}):
                self.assertEqual(F.bring("WhatsApp Chat with Anna.txt", b"x", True), 1)
                self.assertEqual(F.bring("made up.json", b"x", False), 1)
            real, loose = A.labelled()[0], A.labelled()[1]
            self.assertEqual((real["title"], loose["project"], loose["title"]), ("Real chat 1", 0, "made up"))
            self.assertNotIn("Anna", real["peek"]); self.assertNotIn("Bob", real["peek"])
            self.assertIn(real["project"], A.solo_projects())
            self.assertRaises(ValueError, A.label_chat, real["id"], 0)
            owner = "own@example.com"
            with mock.patch.object(A, "_owner", return_value=True):
                for n in range(1, 5):
                    item = A.next_item(owner, real["project"])
                    A.save_step1(owner, real["id"], item["n"], {q[0]: "n" for q in item["questions"]}, "", False)
            self.assertTrue(R.rows_of(real["project"], [c for c in A.chats() if c["id"] == real["id"]][0]))
        finally:
            A.PATH, TS.PATH = a, t


class Notes(Base):
    def test_a_scenario_keeps_its_description_until_it_is_deleted(self):
        A.describe_scenario("Gaming lobby", "Strangers playing together.")
        self.assertEqual(A.scenario_notes(), {"Gaming lobby": "Strangers playing together."})
        with self.assertRaises(ValueError):
            A.describe_scenario("Nowhere", "x")
        A.set_scenarios([n for n in A.scenarios() if n != "Gaming lobby"])
        self.assertEqual(A.scenario_notes(), {})


class Datasets(Base):
    def fake(self, licence="cc-by-4.0"):
        rows = [{"row": {"dialogue_id": i // 3, "context": f"You again, Anna {i}", "response": "Please stop."}} for i in range(6)]
        def fetch(url):
            if "/splits" in url:
                return {"splits": [{"config": "default", "split": "train"}]}
            if "/rows" in url:
                return {"rows": rows}
            if "search=" in url:
                return [{"id": "org/closed", "tags": ["license:cc-by-nc-4.0"], "downloads": 9}, {"id": "org/chats", "tags": [f"license:{licence}"], "downloads": 5}]
            return {"tags": [f"license:{licence}"]}
        return mock.patch.object(D, "fetch", fetch)

    def test_only_an_open_licence_connects_and_the_chats_are_prepared_and_kept_apart(self):
        with self.fake("cc-by-nc-4.0"), self.assertRaises(ValueError):
            D.connect("org/chats")
        with self.fake():
            self.assertEqual([(x["id"], x["open"]) for x in D.search("chat")], [("org/chats", True), ("org/closed", False)])
            pid = D.connect("org/chats")
            with self.assertRaises(ValueError):
                D.connect("org/chats")
        p = A.space(pid); self.assertEqual((p["kind"], p["licence"], p["train"]), ("finetune", "cc-by-4.0", False))
        self.assertEqual({m["who"] for c in A.chats() for m in c["messages"]}, {"P1", "P2"})
        self.assertEqual(A.rating_chats("owner@x.org"), [])                          # not mixed into research rating
        A.add_member(pid, "r@x.org"); self.assertEqual(len(A.rating_chats("r@x.org")), 2)
        A.delete_dataset(pid); self.assertEqual(A.chats(), [])

    def test_shapes_and_addresses(self):
        self.assertEqual(len(D.chats_of([{"messages": [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "yo"}]}])), 1)
        self.assertEqual(len(D.chats_of([{"matchId": 1, "playerSlot": 2, "utterance": "gg"}, {"matchId": 1, "playerSlot": 3, "utterance": "noob"}])), 1)
        self.assertEqual(D.chats_of([{"text": "a single comment"}]), [])
        with self.assertRaises(ValueError):
            D.read("../../etc")

    def test_names_in_an_upload_become_codes(self):
        cid = A.add_chat("x", "14:00 Anna: hi Marek\n14:01 Marek >1: go away, Anna\n14:02 P1: stop")
        msgs = A.chat(cid)["messages"]
        self.assertEqual([m["who"] for m in msgs], ["P2", "P3", "P1"])
        self.assertEqual((msgs[0]["text"], msgs[1]["text"]), ("hi P3", "go away, P2"))


class Planning(Base):
    def test_signals_make_the_questions_and_stay_only_when_the_owner_locks_them(self):
        A.seed(); A.seed()
        names = [x["name"] for x in A.sets()]
        self.assertEqual(names.count("TEM · Gaming"), 1)
        pid, extra = A.add_project("P"), next(x["id"] for x in A.sets() if x["name"] == "Passive-aggressive")
        A.choose_signals(pid, [0, extra])
        self.assertEqual(A.space(pid)["questions"][:10], [list(q) for q in A.Q.BUILTIN])
        self.assertEqual(len(A.space(pid)["questions"]), 12)
        with self.assertRaises(ValueError):
            A.delete_set(extra)                                             # a project asks it
        cid = A.add_chat("x", CHAT, pid)
        A.save_step1("a@x.org", cid, 1, dict.fromkeys(A.keys_of(cid), "n"), "", False)
        A.choose_signals(pid, [0])                                      # rating does not lock anything
        self.assertEqual(len(A.space(pid)["questions"]), 10)
        A.lock_project(pid, True)
        with self.assertRaises(ValueError):
            A.choose_signals(pid, [0, extra])
        A.save_question(0, "kind", "Is it warm?", "")
        self.assertNotEqual(A.space(pid)["questions"][5][2], "Is it warm?")
        A.lock_project(pid, False)
        self.assertEqual(A.space(pid)["questions"][5][2], "Is it warm?")

    def test_lists_and_settings_share_the_table(self):
        A.set_scenarios(["Lunar", "Own", "Own", " "]); pid = A.add_project("P"); A.set_scenario(pid, "Own")
        self.assertEqual((A.scenarios(), A.space(pid)["scenario"]), (["Lunar", "Own"], "Own"))
        other = A.add_project("Q"); A.set_order("projects", [other, pid])
        self.assertEqual([p["id"] for p in A.ordered("projects", A.projects())], [other, pid])
        self.assertEqual(A.limits()["context"], A.LIMITS["context"][0])
        with self.assertRaises(ValueError):
            A.set_order("anything", [1])

    def test_rater_numbers_by_project(self):
        a, b = A.add_project("A"), A.add_project("B")
        first = A.add_chat("x", CHAT, a); A.add_chat("y", CHAT, b)
        A.add_member(a, "r@x.org"); A.add_member(b, "r@x.org"); A.set_name("R@x.org", " Rae ")
        A.save_step1("r@x.org", first, 1, NO, "seen", True, 30)
        x, = A.raters(a)
        self.assertEqual((x["name"], x["rated"], x["secs"], x["sittings"][0]["messages"], x["notes"]), ("Rae", 1, 30, 1, []))      # a note shows once it is locked
        self.assertEqual((A.raters(b)[0]["rated"], A.raters(None)[0]["projects"]), (0, [a, b]))
        self.assertEqual(A.counts()[a]["rated"], 1)


class Screen(unittest.TestCase):
    def test_a_button_keeps_the_value_zero(self):
        """The built-in question set is number 0: its open and copy buttons must carry that number."""
        src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "asclepios.js"), encoding="utf-8").read()
        line = next(x for x in src.splitlines() if x.startswith("const btn = "))
        out = subprocess.run(["node", "-e", "const esc = (x) => x;" + line + ';console.log(btn("openset", "x", { d: 0 }))'], capture_output=True, text=True, check=True).stdout
        self.assertIn('data-d="0"', out)


class Spaces(Base):
    def test_results_keep_projects_apart(self):
        a, b = A.add_project("One"), A.add_project("Two")
        first, second = A.add_chat("x", CHAT, a), A.add_chat("y", CHAT, b)
        for who, tense in (("a@x.org", {1}), ("b@x.org", set())):
            self.code_all(who, first, tense); self.code_all(who, second); A.lock(who)
        self.assertEqual([A.results("a@x.org", "b@x.org", s)["codes"]["tension"]["pct"] for s in (a, b, None)], [80, 100, 90])

    def test_a_rater_sees_only_their_spaces_and_only_topics_with_questions(self):
        a, b, e = A.add_project("Asclepios"), A.add_project("Gaming"), A.add_project("Care", "empathy")
        ids = [A.add_chat("x", CHAT, p) for p in (a, b, e)]
        A.add_member(a, "r@x.org"); A.add_member(e, "r@x.org")
        self.assertEqual([x["id"] for x in A.rating_chats("r@x.org")], [ids[0]])
        self.assertEqual(A.waiting_topics("r@x.org"), ["empathy"])
        for other in ids[1:]:
            with self.assertRaises(LookupError):
                A.extract("r@x.org", other, 1)
            with self.assertRaises(LookupError):
                A.save_step1("r@x.org", other, 1, NO, "", False)
            with self.assertRaises(LookupError):
                A.locked_chat("r@x.org", other)
        self.code_all("r@x.org", ids[0]); A.lock("r@x.org")
        self.assertEqual((A.progress("r@x.org")["total"], A.progress("r@x.org")["done"]), (5, 5))
        with self.assertRaises(ValueError):
            A.add_project("z", "weather")


class Routes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import auth, store, server
        from http.server import ThreadingHTTPServer
        cls.auth, cls.store = auth, store
        d = tempfile.mkdtemp(); cls.old = A.PATH, TS.PATH
        A.PATH, TS.PATH = os.path.join(d, "asclepios.db"), os.path.join(d, "teach.db")
        cls.people = {}
        for email, owner in (("asc-owner@example.com", True), ("asc-rater@example.com", False)):
            secret = auth.new_totp_secret(); store.put_owner(email, auth.hash_password("correct horse battery"), secret, is_owner=owner); cls.people[email] = secret
        TS.add_teacher("asc-rater@example.com", "asc-owner@example.com")
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown(); A.PATH, TS.PATH = cls.old

    def call(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.httpd.server_address[1])
        c.request(method, path, json.dumps(body) if body is not None else None, {"Content-Type": "application/json", **(headers or {})})
        r = c.getresponse(); data = r.read(); c.close()
        try: data = json.loads(data)
        except ValueError: pass
        return r.status, data, r

    def sign_in(self, email):
        self.auth._fails.clear(); self.store.set_totp_last(email, 0)
        _, d, _ = self.call("POST", "/api/login", {"email": email, "password": "correct horse battery"})
        _, _, r = self.call("POST", "/api/login/code", {"ticket": d["ticket"], "code": self.auth._code(self.people[email], int(time.time()) // 30)})
        return {"Cookie": r.getheader("Set-Cookie").split(";")[0]}

    def test_who_sees_what(self):
        self.assertEqual(self.call("GET", "/api/asclepios/state")[0], 401)
        owner, rater = self.sign_in("asc-owner@example.com"), self.sign_in("asc-rater@example.com")
        self.assertEqual(self.call("GET", "/api/asclepios/state", headers=rater)[0], 404)           # in no project yet: a Training Lab rater sees nothing here
        self.assertEqual(self.call("GET", "/research.html", headers=rater)[0], 404)
        mine = A.add_project("Mine"); A.add_member(mine, "asc-rater@example.com")
        self.assertEqual(self.call("GET", "/asclepios.html", headers=rater)[2].getheader("Location"), "research.html")
        self.assertEqual(self.call("GET", "/research.html", headers=rater)[0], 200)
        self.assertEqual(self.call("POST", "/api/asclepios/chats", {"title": "t", "text": CHAT}, owner)[0], 400)      # not ticked as invented
        self.assertEqual(self.call("POST", "/api/asclepios/chats", {"title": "t", "text": CHAT, "invented": True, "project": mine}, owner)[0], 200)
        self.assertEqual(self.call("GET", "/api/asclepios/admin", headers=rater)[0], 404)
        self.assertEqual(self.call("GET", "/api/asclepios/calendar", headers=rater)[0], 404)
        self.assertEqual(self.call("GET", "/api/asclepios/calendar", headers=owner)[0], 200)
        self.assertEqual(self.call("POST", "/api/asclepios/projects", {"name": "p"}, rater)[0], 403)
        self.assertEqual(self.call("POST", "/api/asclepios/projects", {"name": "p"}, owner)[0], 200)
        self.assertEqual(self.call("GET", "/api/asclepios/results?a=RTR-001&b=RTR-002", headers=rater)[0], 404)
        self.assertEqual(self.call("POST", "/api/asclepios/limits", {"key": "reply", "value": 5}, rater)[0], 403)
        s, d, _ = self.call("GET", "/api/asclepios/next", headers=rater)                          # the practice check comes first
        self.assertTrue(d["item"]["demo"]); self.assertNotIn("answer", d["item"])
        self.assertFalse(self.call("POST", "/api/asclepios/demo", {"project": mine, "card": d["item"]["card"], "value": "n"}, rater)[1]["ok"])
        self.assertEqual(self.call("POST", "/api/asclepios/projects/demo", {"id": mine, "cards": []}, rater)[0], 403)
        self.assertEqual(self.call("POST", "/api/asclepios/projects/demo", {"id": mine, "cards": []}, owner)[0], 200)
        s, d, _ = self.call("GET", "/api/asclepios/next", headers=rater)
        self.assertEqual(s, 200); self.assertEqual(d["item"]["messages"][-1]["n"], d["item"]["n"])
        self.assertEqual(self.call("GET", "/api/asclepios/chat?id=%d" % d["item"]["chat"], headers=rater)[0], 404)
        self.assertEqual(self.call("POST", "/api/asclepios/raters/link", {"email": "asc-rater@example.com"}, rater)[0], 403)
        self.assertEqual(self.call("POST", "/api/asclepios/raters/link", {"email": "asc-owner@example.com"}, owner)[0], 404)
        self.assertEqual(self.call("POST", "/api/asclepios/raters/link", {"email": "asc-rater@example.com"}, owner)[0], 200)
        people = self.call("GET", "/api/asclepios/raters", headers=owner)[1]["people"]
        self.assertIn("unsent", people[0])
        self.assertEqual(self.call("POST", "/api/asclepios/file", {}, owner)[0], 400)          # only a file body is taken
        self.assertEqual(self.call("POST", "/api/asclepios/file", {}, rater)[0], 403)

    def test_a_collaborator_reaches_their_project_only(self):
        owner = self.sign_in("asc-owner@example.com")
        mine, other = A.add_project("Team study"), A.add_project("Other study")
        A.add_chat("theirs", "P1: a\nP2: b", mine); A.add_chat("secret", "P1: c\nP2: d", other)
        import asclepios_team as W, mailout
        real = mailout.send
        mailout.send = lambda *a, **k: "outbox"
        try:
            s, d, _ = self.call("POST", "/api/asclepios/team/add", {"id": mine, "email": "co@example.com", "role": "full"}, owner)
            self.assertEqual(s, 200)
            _, _, r = self.call("POST", "/api/asclepios/join/use", {"token": d["link"].split("?t=")[1]})
        finally:
            mailout.send = real
        co = {"Cookie": r.getheader("Set-Cookie").split(";")[0]}
        self.assertRaises(ValueError, A.add_member, mine, "co@example.com")
        self.assertEqual(self.call("GET", "/research.html", headers=co)[0], 200)
        data = self.call("GET", "/api/asclepios/admin", headers=co)[1]
        self.assertEqual(([p["name"] for p in data["projects"]], [c["title"] for c in data["chats"]]), (["Team study"], ["theirs"]))
        self.assertIsNone(self.call("GET", "/api/asclepios/next", headers=co)[1]["item"])          # they read results, so rate nothing
        self.assertEqual(self.call("GET", "/api/asclepios/raters?space=%d" % other, headers=co)[0], 404)
        for path, body in (("chats", {"project": other, "invented": True, "text": "P1: a\nP2: b"}), ("invite", {"id": other, "email": "x@example.com"}), ("projects", {"name": "n"}),
                           ("sets/question", {"id": 0}), ("projects/train", {"id": mine}), ("raters/link", {"email": "x@example.com"}), ("team/add", {"id": mine, "email": "z@example.com", "role": "full"})):
            self.assertEqual(self.call("POST", "/api/asclepios/" + path, body, co)[0], 403, path)
        self.assertEqual(self.call("POST", "/api/asclepios/projects/play", {"id": mine, "on": True}, co)[0], 200)
        self.assertNotIn("link", self.call("POST", "/api/asclepios/invite", {"id": mine, "email": "new-rater@example.com"}, co)[1])
        self.assertEqual(self.call("POST", "/api/asclepios/note", {"project": other, "text": "x"}, co)[0], 404)
        self.assertEqual(self.call("POST", "/api/asclepios/note", {"project": mine, "text": "from co"}, co)[0], 200)
        self.call("POST", "/api/asclepios/note", {"project": mine, "text": "private"}, owner)
        self.assertEqual([n["text"] for n in W.notes(mine, "co@example.com", False)], ["from co"])
        private = next(n for n in W.notes(mine, "", True) if n["text"] == "private")
        self.call("POST", "/api/asclepios/note/share", {"project": mine, "id": private["id"], "on": True}, owner)
        self.assertEqual(len(W.notes(mine, "co@example.com", False)), 2)
        self.call("POST", "/api/asclepios/team/role", {"id": mine, "email": "co@example.com", "role": "view"}, owner)
        self.assertEqual(self.call("POST", "/api/asclepios/projects/play", {"id": mine, "on": False}, co)[0], 403)
        self.call("POST", "/api/asclepios/team/remove", {"id": mine, "email": "co@example.com"}, owner)
        self.assertNotEqual(self.call("GET", "/api/asclepios/admin", headers=co)[0], 200)

    def test_invitation_link_and_emailed_code(self):
        import asclepios_join as J, mailout, store
        owner = self.sign_in("asc-owner@example.com")
        self.assertEqual(self.call("POST", "/api/asclepios/projects", {"name": "Space", "topic": "escalation"}, owner)[0], 200)
        pid = A.projects()[-1]["id"]
        mails, real = [], mailout.send
        mailout.send = lambda to, subject, body, *a, **k: mails.append((to, body, k.get("sender"))) or "outbox"
        try:
            s, d, _ = self.call("POST", "/api/asclepios/invite", {"id": pid, "email": "new@example.com"}, owner)
            self.assertEqual(s, 200); token = d["link"].split("?t=")[1]
            self.assertEqual(mails[-1][2], "connect@felixahealth.com")
            self.assertEqual(self.call("GET", "/join.html")[0], 200)
            s, d, _ = self.call("GET", "/research.webmanifest")
            self.assertEqual((s, d["start_url"], d["display"]), (200, "research.html", "standalone"))
            self.assertEqual(self.call("POST", "/api/asclepios/join/look", {"token": token})[1], {"email": "new@example.com"})
            s, _, r = self.call("POST", "/api/asclepios/join/use", {"token": token})
            me = {"Cookie": r.getheader("Set-Cookie").split(";")[0]}
            self.assertEqual((s, self.call("GET", "/research.html", headers=me)[0]), (200, 200))
            self.assertEqual((mails[-1][0], mails[-1][2]), ("asc-owner@example.com", "connect@felixahealth.com"))
            self.assertIn("new@example.com", mails[-1][1])
            told = len(mails); self.call("GET", "/api/asclepios/state", headers=me)
            self.assertEqual(len(mails), told)                                                        # told once
            self.assertEqual(self.call("GET", "/", headers=me)[2].getheader("Location"), "research.html")
            self.assertEqual(self.call("GET", "/api/asclepios/admin", headers=me)[0], 404)
            self.assertEqual(self.call("GET", "/teach.html", headers=me)[0], 404)
            self.assertEqual(self.call("POST", "/api/asclepios/join/use", {"token": token})[0], 404)      # once only
            self.auth._fails.clear()
            self.call("POST", "/api/asclepios/join/code", {"email": "new@example.com"})
            code = mails[-1][1].split("code is ")[1][:6]
            wrong = "000000" if code != "000000" else "000001"
            self.assertEqual(self.call("POST", "/api/asclepios/join/verify", {"email": "new@example.com", "code": wrong})[0], 401)
            self.assertEqual(self.call("POST", "/api/asclepios/join/verify", {"email": "new@example.com", "code": code})[0], 200)
            self.assertEqual(self.call("POST", "/api/asclepios/join/verify", {"email": "new@example.com", "code": code})[0], 401)
            # an existing account keeps its own way in: no link, no code
            n = len(mails)
            d = self.call("POST", "/api/asclepios/invite", {"id": pid, "email": "asc-rater@example.com"}, owner)[1]
            self.assertNotIn("?t=", d["link"])
            self.call("POST", "/api/asclepios/join/code", {"email": "asc-rater@example.com"})
            self.call("POST", "/api/asclepios/join/code", {"email": "asc-owner@example.com"})
            self.assertEqual(len(mails), n + 1)
            self.assertEqual(self.call("POST", "/api/asclepios/invite", {"id": pid, "email": "asc-owner@example.com"}, owner)[0], 400)
            self.assertEqual(self.call("POST", "/api/asclepios/invite", {"id": pid, "email": "x@example.com"}, me)[0], 403)
            self.call("POST", "/api/asclepios/uninvite", {"id": pid, "email": "asc-rater@example.com"}, owner)
            self.call("POST", "/api/asclepios/uninvite", {"id": pid, "email": "new@example.com"}, owner)
            self.assertEqual(self.call("GET", "/api/asclepios/state", headers=me)[0], 401)
        finally:
            mailout.send = real
            self.auth._fails.clear()


if __name__ == "__main__":
    unittest.main()
