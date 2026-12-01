"""T-prime (T_react): the rules on the server, the same stored row from Play and from the desktop screen, the Play helpers, the export and the dashboard comparison. Made-up chats only."""
import json, os, shutil, subprocess, sys, tempfile, unittest
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp())
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import teach_reading as R, teach_store as S, teach_dash as D

WEB, TESTS = os.path.join(HERE, "web"), os.path.join(HERE, "tests")
NODE = shutil.which("node")
M = lambda n: [{"who": "AB"[i % 2], "text": f"made-up line {i}"} for i in range(n)]
rx = lambda *p: [{"n": n, "kind": k} for n, k in p]


def refuses(own, n=8):
    try: S.clean_own(own, n, "tie")
    except ValueError: return True
    return False


class Rules(unittest.TestCase):
    def test_kinds_are_the_six_in_the_docs(self):
        self.assertEqual(R.REACT_KINDS, ("upset", "irritated", "sarcasm", "dismissive", "self_centred", "confused"))

    def test_valid_and_stored_sorted(self):
        out = S.clean_own({"T": 1, "T_react": rx((5, "sarcasm"), (3, "irritated"))}, 8, "tie")
        self.assertEqual(out["T_react"], rx((3, "irritated"), (5, "sarcasm")))
        self.assertEqual(S.clean_own({"T": 1, "T_react": rx((3, "upset"), (3, "upset"))}, 8, "tie")["T_react"], rx((3, "upset")))      # de-duplicated

    def test_old_answers_are_unchanged(self):
        self.assertEqual(S.clean_own({"T": 1, "I": 3}, 8, "tie"), {"T": 1, "I": 3})
        self.assertEqual(S.clean_own({"T": 1, "T_react": []}, 8, "tie"), {"T": 1})
        self.assertNotIn("T_react", S.truth({"a": {"T": 1}, "b": {}}, "tie", "n", {"T": 1}))

    def test_strictly_after_t_never_on_t_and_none_without_t(self):
        self.assertTrue(refuses({"T": 3, "T_react": rx((3, "upset"))}))             # never on the T message
        self.assertTrue(refuses({"T": 3, "T_react": rx((2, "upset"))}))             # strictly after T
        self.assertTrue(refuses({"T_react": rx((2, "upset"))}))                     # no T, no T-prime
        self.assertTrue(refuses({"I": 1, "T_react": rx((2, "upset"))}))
        self.assertFalse(refuses({"T": 3, "T_react": rx((4, "upset"))}))

    def test_shares_a_message_with_i_e_and_d_free_otherwise(self):
        self.assertFalse(refuses({"T": 0, "I": 2, "E": 2, "I_more": [4], "T_react": rx((2, "sarcasm"), (4, "irritated"))}))       # same message as I and E
        self.assertFalse(refuses({"T": 0, "I": 1, "E": 2, "B": 6, "T_react": rx((6, "upset"))}))
        S.clean_own({"de": [3]}, 8, "th")                                                         # D lives in the other block and may sit anywhere: nothing to clash with
        self.assertTrue(refuses({"T": 0, "I": 1, "T_react": rx((1, "upset"))}) is False)          # T-prime may share the I message (I is after T)

    def test_closed_kinds_and_one_kind_per_message_and_shape(self):
        for bad in (rx((3, "angry")), rx((3, "upset"), (3, "sarcasm")), rx((99, "upset")), rx((-1, "upset")), [{"n": "3", "kind": "upset"}], [{"n": True, "kind": "upset"}], [3], "upset", [{"kind": "upset"}]):
            self.assertTrue(refuses({"T": 0, "T_react": bad}), bad)

    def test_not_allowed_in_the_other_block(self):
        with self.assertRaises(ValueError): S.clean_own({"tox": [1], "T_react": rx((2, "upset"))}, 8, "th")

    def test_diffs_ignore_t_react_and_a_separate_list_sees_it(self):
        a, b = {"T": 1, "tox": [], "hr": []}, {"T": 1, "tox": [], "hr": [], "T_react": rx((3, "upset"))}
        self.assertEqual(R.diffs(a, b), []); self.assertEqual(R.differing_blocks(a, b), set())
        self.assertEqual(R.react_diffs(a, b), ["T_react"]); self.assertEqual(R.react_diffs(a, a), [])
        self.assertEqual(R.react_diffs(b, {**b, "T_react": rx((3, "sarcasm"))}), ["T_react"])
        self.assertTrue(R.in_order(b))                                                             # the five-mark order check is unchanged

    def test_a_reading_may_carry_t_react_and_is_checked(self):
        S.PATH = os.path.join(tempfile.mkdtemp(), "r.db")
        self.assertTrue(S.add_item("rd1", "sample", M(6), {"T": 1, "tox": [], "hr": [], "T_react": rx((3, "confused"))}, {"T": 1, "tox": [], "hr": []}, rank=1))
        self.assertEqual(S.get_item("rd1")["a"]["T_react"], rx((3, "confused")))
        self.assertEqual(S.get_item("rd1")["blocks"], [])                                          # does not make the readers "differ"
        with self.assertRaises(ValueError): S.add_item("rd2", "sample", M(6), {"T": 3, "tox": [], "hr": [], "T_react": rx((2, "upset"))}, {"T": 3, "tox": [], "hr": []})


class Stored(unittest.TestCase):
    def test_answer_route_store_and_export_carry_it(self):
        S.PATH = os.path.join(tempfile.mkdtemp(), "e.db")
        S.add_item("ex1", "sample", M(7), {"T": 1, "I": 3, "tox": [], "hr": []}, {"T": 1, "I": 4, "tox": [], "hr": []}, rank=1)
        S.add_teacher("r1@example.com", "o")
        own = {"T": 1, "I": 4, "T_react": rx((2, "irritated"), (3, "sarcasm"))}
        S.save_answer("ex1", "tie", "r1@example.com", "n", own, 5); S.save_answer("ex1", "th", "r1@example.com", "z", None, 5)
        with S.db() as c: stored = json.loads(c.execute("SELECT own FROM answers WHERE block='tie'").fetchone()[0])
        self.assertEqual(stored, {"T": 1, "I": 4, "T_react": rx((2, "irritated"), (3, "sarcasm"))})
        rows = {r["block"]: r for r in S.export_rows(False) + S.export_rows(True) if r["id"] == "ex1"}
        self.assertEqual(rows["tie"]["target"]["T_react"], rx((2, "irritated"), (3, "sarcasm")))
        self.assertEqual(rows["tie"]["teacher_answers"][0]["target"]["T_react"], rx((2, "irritated"), (3, "sarcasm")))
        self.assertNotIn("T_react", rows["th"]["target"])
        with self.assertRaises(ValueError): S.save_answer("ex1", "tie", "r1@example.com", "n", {"T": 1, "T_react": rx((1, "upset"))}, 1)
        with self.assertRaises(ValueError): S.save_answer("ex1", "th", "r1@example.com", "n", {"tox": [], "T_react": rx((2, "upset"))}, 1)

    def test_old_export_rows_have_no_new_keys(self):
        S.PATH = os.path.join(tempfile.mkdtemp(), "o.db")
        S.add_item("ol1", "sample", M(6), {"T": 1, "I": 3, "tox": [], "hr": []}, {"T": 1, "I": 3, "tox": [], "hr": []}, rank=1)
        S.add_teacher("r2@example.com", "o"); S.save_answer("ol1", "tie", "r2@example.com", "a", None, 1)
        r = [x for x in S.export_rows(False) + S.export_rows(True) if x["id"] == "ol1"][0]
        self.assertEqual(r["target"], {"T": 1, "I": 3, "E": None, "B": None})

    def test_dashboard_compares_t_react_apart_from_the_old_numbers(self):
        S.PATH = os.path.join(tempfile.mkdtemp(), "d.db")
        S.add_item("dh1", "sample", M(7), {"T": 1, "I": 3, "tox": [], "hr": []}, {"T": 1, "I": 3, "tox": [], "hr": []}, rank=1)
        for e in ("x1@example.com", "x2@example.com"): S.add_teacher(e, "o")
        S.save_answer("dh1", "tie", "x1@example.com", "n", {"T": 1, "I": 3, "T_react": rx((2, "upset"))}, 1)
        S.save_answer("dh1", "tie", "x2@example.com", "n", {"T": 1, "I": 3, "T_react": rx((2, "sarcasm"))}, 1)
        d = D.dashboard()
        self.assertEqual(d["disagreement_count"], 0)                                               # the five-mark comparison does not move
        self.assertEqual(d["pairs"][0]["tie"]["agree"], 1)
        self.assertEqual((d["react_pairs"][0]["react"]["shared"], d["react_pairs"][0]["react"]["agree"]), (1, 0))
        self.assertEqual(d["react_disagreement_count"], 1)


@unittest.skipUnless(NODE, "node is not installed")
class SameRowReact(unittest.TestCase):
    def test_play_and_desktop_store_the_same_row_with_t_react(self):
        S.PATH = os.path.join(tempfile.mkdtemp(), "p.db")
        a = {"T": 1, "I": 3, "tox": [], "hr": []}; b = {"T": 1, "I": 4, "tox": [], "hr": []}
        msgs = M(8); item = {"id": "tp1", "messages": msgs, "a": a, "b": b, "reader_a": "ollama", "reader_b": "claude"}
        marks = lambda **k: {"T": None, "I": None, "E": None, "B": None, "tox": [], "hr": [], "de": [], "T_react": [], **k}
        scen = [("t-prime only", marks(T=1, I=3, T_react=rx((2, "irritated")))), ("several kinds", marks(T=1, I=[3, 5], E=5, T_react=rx((5, "sarcasm"), (2, "confused"), (6, "upset")))),
                ("shares a message with I and D", marks(T=0, I=2, de=[2], T_react=rx((2, "dismissive")))), ("with toxic and high risk", marks(T=0, I=1, tox=[3], hr=[3], T_react=rx((3, "self_centred")))),
                ("no t-prime equals reader a", marks(T=1, I=3)), ("t-prime only on top of the readers' T", marks(T=1, T_react=rx((4, "upset"))))]
        S.add_item("tp1", "sample", msgs, a, b, rank=1)
        sc = os.path.join(tempfile.mkdtemp(), "s.json")
        with open(sc, "w") as f: json.dump([{"name": n, "item": item, "marks": m} for n, m in scen], f)
        res = json.loads(subprocess.run([NODE, os.path.join(TESTS, "play_parity.js"), os.path.join(WEB, "teach.js"), os.path.join(WEB, "teach_play.js"), sc], capture_output=True, text=True, check=True, timeout=60).stdout)
        S.add_teacher("desk@example.com", "o"); S.add_teacher("play@example.com", "o")
        for r in res:
            self.assertEqual(r["desktop"], r["play"], r["name"])                                   # the same request bodies
            for who, bodies in (("desk@example.com", r["desktop"]), ("play@example.com", r["play"])):
                for body in bodies: S.save_answer(body["item"], body["block"], who, body["choice"], body["own"], 1)
            with S.db() as c:
                rows = lambda who: [tuple(x) for x in c.execute("SELECT item_id, block, choice, own FROM answers WHERE teacher=? ORDER BY block", (who,))]
                self.assertEqual(rows("desk@example.com"), rows("play@example.com"), r["name"]); self.assertEqual(len(rows("play@example.com")), 2)
                c.execute("DELETE FROM answers")
        by = {r["name"]: r for r in res}
        self.assertEqual(by["t-prime only"]["play"][0]["choice"], "n")                             # a T-prime makes it the rater's own marks, even when T and I equal reader a
        self.assertEqual(by["t-prime only"]["play"][0]["own"]["T_react"], rx((2, "irritated")))
        self.assertEqual(by["several kinds"]["play"][0]["own"]["T_react"], rx((2, "confused"), (5, "sarcasm"), (6, "upset")))
        self.assertNotIn("T_react", by["t-prime only"]["play"][1].get("own") or {})               # never in the Toxic and High Risk block
        self.assertEqual(by["no t-prime equals reader a"]["play"][0]["choice"], "a"); self.assertNotIn("T_react", json.dumps(by["no t-prime equals reader a"]["play"]))


def js(expr):
    code = f'const m=require({json.dumps(os.path.join(WEB, "teach_play.js"))});console.log(JSON.stringify({expr}))'
    return json.loads(subprocess.run([NODE, "-e", code], capture_output=True, text=True, check=True, timeout=60).stdout)


@unittest.skipUnless(NODE, "node is not installed")
class PlayReact(unittest.TestCase):
    def test_the_question_sits_after_t_and_says_what_it_should(self):
        qs = js("m.PLAY_Q"); ks = [q["k"] for q in qs]
        self.assertEqual(ks[:3], ["T", "T_react", "I"]); q = qs[1]
        self.assertEqual(q["q"], "Where does the tension show in the replies?"); self.assertTrue(q["multi"])
        self.assertIn("Tap each message that shows a tense signal, then pick what it shows.", q["help"]); self.assertIn("either side", q["help"])
        self.assertIn("visible reaction", q["once"]); self.assertIn("reconsider T", q["once"])
        self.assertEqual([k["id"] for k in js("m.PLAY_KINDS")], list(R.REACT_KINDS))
        t = qs[0]; self.assertIn("less effort", t["more"]); self.assertIn("late reply", t["more"]); self.assertIn("within 3 messages", t["more"])

    def test_greyed_out_rule_equals_the_server_rule(self):
        n = 6
        for T in [None, *range(n)]:
            for i in range(n):
                why = js(f'm.playBlocked("T_react",{i},{{T:{json.dumps(T)}}})')
                own = {"T_react": rx((i, "upset"))}
                if T is not None: own["T"] = T
                self.assertEqual(why is None, not refuses(own, n), (T, i)); 
                if T is not None and i == T: self.assertIn("never sits on the T message", why)

    def test_own_marks_carry_clean_t_react_and_old_calls_still_work(self):
        o = js('m.playOwn({T:1,T_react:[{n:4,kind:"sarcasm"},{n:2,kind:"upset"},{n:2,kind:"x"},{n:4,kind:"upset"}]})')
        self.assertEqual(o["T_react"], rx((2, "upset"), (4, "sarcasm"))); self.assertEqual(js("m.playOwn({T:2}).T_react"), [])

    def test_reaction_time_only_with_times(self):
        msgs = '[{t:"10:00"},{t:"10:02"},{t:"10:05"}]'
        self.assertEqual(js(f'm.playReactAfter({msgs},{{T:[0],T_react:[{{n:1,kind:"upset"}}]}})'), "Reaction after 2 min")
        self.assertIsNone(js('m.playReactAfter([{},{}],{T:[0],T_react:[{n:1,kind:"upset"}]})')); self.assertIsNone(js(f'm.playReactAfter({msgs},{{T:[0]}})'))

    def test_t_frame_text_is_unchanged_by_t_react(self):
        a = js('m.playFrame([{t:"10:00"},{t:"10:02"},{t:"10:09"}],{T:[0],I:[2]})'); b = js('m.playFrame([{t:"10:00"},{t:"10:02"},{t:"10:09"}],{T:[0],I:[2],T_react:[{n:1,kind:"upset"}]})')
        self.assertEqual(a, b)

    def test_files_have_the_new_wording_and_no_speed_reward(self):
        play = open(os.path.join(WEB, "teach_play.js"), encoding="utf-8").read(); desk = open(os.path.join(WEB, "teach.js"), encoding="utf-8").read()
        self.assertIn("None here", play); self.assertIn("pl-kind", open(os.path.join(WEB, "teach_play.css"), encoding="utf-8").read())
        self.assertIn("min-height:56px", open(os.path.join(WEB, "teach_play.css"), encoding="utf-8").read())
        self.assertIn("data-rk", desk); self.assertIn("T_react", desk)
        self.assertNotIn("not measured", play.split("function revealRows")[1].split("function revealHTML")[0] if "function revealRows" in play else "")


if __name__ == "__main__":
    unittest.main()
