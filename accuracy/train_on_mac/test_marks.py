import json, os, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hashlib
import marks_task as M, build_dataset as B, eval_marks as E, scoring as S, common as C

MSGS = [{"who": "P1", "text": f"line {i}"} for i in range(8)]


class Task(unittest.TestCase):
    def test_answer_round_trip(self):
        marks = {"T": 2, "I": 4, "E": 6, "tox": [6, 5], "hr": []}
        txt = M.to_answer(marks)
        self.assertEqual(json.loads(txt), {"T": 3, "I": 5, "E": 7, "B": None, "toxic": [6, 7], "high_risk": [], "de_escalation": []})     # 1-based, sorted
        self.assertEqual(M.parse_answer(txt, 8), {"T": 2, "I": 4, "E": 6, "tox": [5, 6], "hr": [], "de": []})

    def test_missing_marks_are_null(self):
        txt = M.to_answer({"tox": [], "hr": []})
        self.assertEqual(json.loads(txt), {"T": None, "I": None, "E": None, "B": None, "toxic": [], "high_risk": [], "de_escalation": []})
        self.assertEqual(M.parse_answer(txt, 8), {"tox": [], "hr": [], "de": []})

    def test_bad_answers_are_refused(self):
        for bad in ("", "no json here", '{"T": 99}', '{"T": 0}', '{"T": "3"}', '{"toxic": [1, 99]}', '{"toxic": "7"}', "[1,2]", '{"T": true}'):
            self.assertIsNone(M.parse_answer(bad, 8), bad)
        self.assertEqual(M.parse_answer('Sure! {"T": 2} hope that helps', 8), {"T": 1, "tox": [], "hr": [], "de": []})   # text around the JSON is tolerated

    def test_order_check(self):
        self.assertTrue(M.in_order({"T": 1, "I": 2})); self.assertFalse(M.in_order({"I": 1, "T": 2})); self.assertFalse(M.in_order({"T": 2, "E": 2}))

    def test_chat_is_numbered_from_one(self):
        self.assertTrue(M.format_chat(MSGS).startswith("1. P1: line 0\n2. P1: line 1"))


def rows(item_id, tie, th, held=False):
    return [{"id": item_id, "block": "tie", "held_out": held, "messages": MSGS, "target": tie},
            {"id": item_id, "block": "th", "held_out": held, "messages": MSGS, "target": th}]


class Dataset(unittest.TestCase):
    def test_only_complete_items_and_never_held_out(self):
        rs = rows("a", {"T": 1, "I": 3, "E": 5}, {"tox": [5], "hr": []}) + [rows("b", {"T": 1}, {})[0]]       # b has only one block
        items = B.merge(rs)
        self.assertEqual(list(items), ["a"])
        with self.assertRaises(SystemExit): B.merge(rows("h", {}, {"tox": [], "hr": []}, held=True))
        ex = B.example(items["a"])
        self.assertEqual([m["role"] for m in ex["messages"]], ["system", "user", "assistant"])
        self.assertEqual(json.loads(ex["messages"][2]["content"])["I"], 4)

    def test_split_is_fixed_per_item(self):
        self.assertEqual([B.split(f"i{n}") for n in range(40)], [B.split(f"i{n}") for n in range(40)])
        share = sum(B.split(f"i{n}") == "valid" for n in range(3000)) / 3000
        self.assertTrue(0.07 < share < 0.13, share)


class Score(unittest.TestCase):
    def test_scoring(self):
        rs = rows("a", {"T": 1, "I": 3, "E": 5}, {"tox": [5], "hr": []}) + rows("b", {"T": 1, "I": 3}, {"tox": [2, 4], "hr": [4]})
        items = E.items_from(rs)
        ans = {"a": {"T": 1, "I": 3, "E": 5, "tox": [5], "hr": []},        # all right
               "b": {"T": 1, "I": 2, "tox": [2], "hr": []}}                # I wrong, one toxic missed, High Risk missed
        s = E.score(items, ans)
        self.assertEqual((s["tie_exact"], s["tie_n"]), (1, 2)); self.assertEqual((s["T_right"], s["T_n"]), (2, 2)); self.assertEqual((s["I_right"], s["I_n"]), (1, 2))
        self.assertEqual((s["tox_tp"], s["tox_fp"], s["tox_fn"]), (2, 0, 1)); self.assertEqual((s["hr_tp"], s["hr_fn"]), (0, 1))
        self.assertIn("T, I, E, B all exact: 50%", E.report(s))

    def test_unreadable_and_out_of_order_answers_count_as_errors(self):
        items = E.items_from(rows("a", {"T": 1, "I": 3, "E": 5}, {"tox": [], "hr": []}))
        s = E.score(items, {"a": None}); self.assertEqual((s["bad_format"], s["tie_exact"]), (1, 0))
        s = E.score(items, {"a": {"T": 4, "I": 3, "tox": [], "hr": []}}); self.assertEqual(s["bad_order"], 1)

    def test_ask_uses_the_ollama_chat_api(self):
        seen = {}
        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                seen["path"] = self.path; seen["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                out = json.dumps({"message": {"content": M.to_answer({"T": 1, "I": 3, "E": 5, "tox": [5], "hr": []})}}).encode()
                self.send_response(200); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
            def log_message(self, *a): pass
        srv = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            txt = E.ask(f"http://127.0.0.1:{srv.server_address[1]}", "m", MSGS)
        finally: srv.shutdown()
        self.assertEqual(seen["path"], "/api/chat"); self.assertEqual(seen["body"]["model"], "m"); self.assertEqual(seen["body"]["options"]["temperature"], 0)
        self.assertEqual(M.parse_answer(txt, 8)["E"], 5)


class MoreMarks(unittest.TestCase):
    def test_i_and_e_can_repeat_and_de_escalation_and_breakdown_are_marked(self):
        txt = M.to_answer({"T": 0, "I": 1, "I_more": [4], "E": 1, "E_more": [5], "B": 6, "tox": [4], "hr": [], "de": [5, 6]})
        self.assertEqual(json.loads(txt), {"T": 1, "I": 2, "E": 2, "B": 7, "toxic": [5], "high_risk": [], "de_escalation": [6, 7], "I_more": [5], "E_more": [6]})
        back = M.parse_answer(txt, 8)
        self.assertEqual((back["I_more"], back["E_more"], back["B"], back["de"]), ([4], [5], 6, [5, 6]))
        self.assertIsNone(M.parse_answer('{"I_more": [99]}', 8))
        self.assertNotIn("I_more", json.loads(M.to_answer({"T": 1})))                  # left out when there is none
        self.assertTrue(M.in_order({"T": 0, "I": 1, "E": 1, "B": 3}))                   # I and E may share a message
        self.assertFalse(M.in_order({"T": 1, "I": 1}))                                  # T never shares with I
        self.assertFalse(M.in_order({"T": 1, "E": 1}))                                  # nor with E
        self.assertFalse(M.in_order({"E": 5, "B": 3})); self.assertFalse(M.in_order({"I": 2, "T": 3}))


class TPrime(unittest.TestCase):
    """T-prime (T_react): a tense reaction after T, with its kind. Optional everywhere: old data and old tests behave exactly as before."""
    R = [{"n": 4, "kind": "irritated"}, {"n": 6, "kind": "sarcasm"}]

    def test_the_old_prompt_is_unchanged_and_the_switch_defaults_to_it(self):
        self.assertEqual(hashlib.sha256(M.SYSTEM.encode()).hexdigest(), "c46c4fe18c82916aeac290150b480b2be4ab85e92f677e8d038832fb5b7c705a")
        self.assertIs(M.system_prompt(), M.SYSTEM); self.assertIs(M.system_prompt(False), M.SYSTEM); self.assertIs(M.system_prompt(True), M.SYSTEM_V2)
        self.assertTrue(M.SYSTEM_V2.startswith("You read a chat") and "T_react" in M.SYSTEM_V2 and "T_react" not in M.SYSTEM)
        for kind in M.T_REACT_KINDS: self.assertIn(kind, M.SYSTEM_V2)

    def test_round_trip_is_one_based_in_the_answer_and_zero_based_in_the_marks(self):
        txt = M.to_answer({"T": 2, "I": 5, "T_react": self.R})
        self.assertEqual(json.loads(txt)["T_react"], [{"n": 5, "kind": "irritated"}, {"n": 7, "kind": "sarcasm"}])
        back = M.parse_answer(txt, 8)
        self.assertEqual(back["T_react"], self.R); self.assertEqual(back["T"], 2)
        self.assertNotIn("T_react", json.loads(M.to_answer({"T": 2, "I": 5})))          # left out when there is none
        self.assertNotIn("T_react", M.parse_answer(M.to_answer({"T": 2}), 8))
        self.assertEqual(M.to_answer({"T": 2, "I": 5}), M.to_answer({"T": 2, "I": 5, "T_react": []}))     # old answers are byte for byte the same

    def test_bad_react_is_refused(self):
        for bad in ('{"T_react": [{"n": 99, "kind": "upset"}]}', '{"T_react": [{"n": 0, "kind": "upset"}]}', '{"T_react": [{"n": 3, "kind": "angry"}]}', '{"T_react": [{"n": "3", "kind": "upset"}]}',
                    '{"T_react": "3"}', '{"T_react": [3]}', '{"T_react": [{"n": 3, "kind": "upset"}, {"n": 3, "kind": "sarcasm"}]}'):
            self.assertIsNone(M.parse_answer(bad, 8), bad)
        self.assertEqual(M.parse_answer('{"T": 2, "T_react": [{"n": 3, "kind": "upset"}, {"n": 3, "kind": "upset"}]}', 8)["T_react"], [{"n": 2, "kind": "upset"}])   # the same one twice is one

    def test_order(self):
        self.assertTrue(M.in_order({"T": 1, "T_react": [{"n": 2, "kind": "upset"}]}))
        self.assertFalse(M.in_order({"T": 2, "T_react": [{"n": 2, "kind": "upset"}]}))       # never on the T message
        self.assertFalse(M.in_order({"T": 2, "T_react": [{"n": 1, "kind": "upset"}]}))       # strictly after T
        self.assertFalse(M.in_order({"I": 1, "T_react": [{"n": 2, "kind": "upset"}]}))       # no T, no T-prime
        self.assertFalse(M.in_order({"T_react": [{"n": 2, "kind": "upset"}]}))
        self.assertTrue(M.in_order({"T": 0, "I": 2, "E": 2, "B": 5, "T_react": [{"n": 2, "kind": "sarcasm"}, {"n": 4, "kind": "confused"}]}))      # shares a message with I and E, free otherwise
        self.assertTrue(M.in_order({"T": 0, "I": 1, "T_react": [{"n": 3, "kind": "upset"}], "de": [3]}))

    def test_dataset_carries_react_and_the_prompt_switch(self):
        rs = rows("a", {"T": 1, "I": 3, "E": 5, "T_react": [{"n": 2, "kind": "upset"}]}, {"tox": [5], "hr": []})
        it = B.merge(rs)["a"]
        self.assertEqual(it["marks"]["T_react"], [{"n": 2, "kind": "upset"}])
        ex = B.example(it); self.assertEqual(ex["messages"][0]["content"], M.SYSTEM)
        self.assertEqual(json.loads(ex["messages"][2]["content"])["T_react"], [{"n": 3, "kind": "upset"}])
        self.assertEqual(B.example(it, tprime=True)["messages"][0]["content"], M.SYSTEM_V2)
        old = B.merge(rows("b", {"T": 1, "I": 3}, {"tox": [], "hr": []}))["b"]
        self.assertNotIn("T_react", old["marks"]); self.assertNotIn("T_react", json.loads(B.example(old)["messages"][2]["content"]))

    def test_common_rows_and_eval_items_carry_react(self):
        rs = rows("a", {"T": 1, "I": 3, "T_react": [{"n": 2, "kind": "upset"}]}, {"tox": [], "hr": []})
        self.assertEqual(C.items_from_rows(rs)["a"]["gold"]["T_react"], [{"n": 2, "kind": "upset"}])
        self.assertEqual(E.items_from(rs)["a"]["gold"]["T_react"], [{"n": 2, "kind": "upset"}])
        self.assertNotIn("T_react", C.items_from_rows(rows("b", {"T": 1}, {"tox": [], "hr": []}))["b"]["gold"])

    def test_scoring_adds_new_metrics_and_leaves_the_old_ones_alone(self):
        gold = {"T": 1, "I": 4, "T_react": [{"n": 2, "kind": "upset"}, {"n": 3, "kind": "sarcasm"}]}
        pred = {"T": 1, "I": 4, "T_react": [{"n": 2, "kind": "upset"}, {"n": 3, "kind": "irritated"}, {"n": 5, "kind": "upset"}]}
        plain_g, plain_p = {k: v for k, v in gold.items() if k != "T_react"}, {k: v for k, v in pred.items() if k != "T_react"}
        with_r = S.metrics_from_counts(S.chat_stats(gold, pred, 8)); without = S.metrics_from_counts(S.chat_stats(plain_g, plain_p, 8))
        for k, v in without.items():
            if not k.startswith("T_react"): self.assertEqual(with_r[k], v, k)           # no old metric moves
        self.assertEqual(with_r["T_react_kind_accuracy"], 0.5)                          # one of two gold messages has the right kind
        self.assertEqual((with_r["T_react_msg_recall"], with_r["T_react_msg_precision"]), (1.0, 2 / 3))
        self.assertEqual((with_r["T_react_presence_recall"], with_r["T_react_presence_precision"]), (1.0, 1.0))
        self.assertTrue(all(without[k] is None for k in without if k.startswith("T_react") and k != "T_react_gold_n"))
        missed = S.metrics_from_counts(S.chat_stats(gold, plain_p, 8)); self.assertEqual((missed["T_react_presence_recall"], missed["T_react_kind_accuracy"]), (0.0, 0.0))
        self.assertFalse([k for k in S.chat_stats(plain_g, plain_p, 8) if k.startswith("react_")])      # old chats get no new counts

    def test_eval_marks_reports_react_only_when_present(self):
        rs = rows("a", {"T": 1, "I": 3, "E": 5, "T_react": [{"n": 2, "kind": "upset"}]}, {"tox": [], "hr": []})
        s = E.score(E.items_from(rs), {"a": {"T": 1, "I": 3, "E": 5, "T_react": [{"n": 2, "kind": "upset"}], "tox": [], "hr": []}})
        self.assertEqual((s["react_n"], s["react_msg_right"], s["react_kind_right"]), (1, 1, 1)); self.assertIn("T-prime", E.report(s))
        old = E.score(E.items_from(rows("b", {"T": 1}, {"tox": [], "hr": []})), {"b": {"T": 1, "tox": [], "hr": []}})
        self.assertNotIn("react_n", old); self.assertNotIn("T-prime", E.report(old))


if __name__ == "__main__":
    unittest.main()
