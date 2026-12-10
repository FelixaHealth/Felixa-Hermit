"""Training Lab phase 0: answer history and answer mode, the taxonomy as one checked source, taxonomy drafts that need the owner's approval."""
import copy, hashlib, http.client, json, os, re, sys, tempfile, threading, unittest
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "accuracy", "train_on_mac"))
import auth, store, server, taxonomy as TX, teach_store as TS
import marks_task
from http.server import ThreadingHTTPServer

MSGS = [{"who": "P1", "text": "ok round two"}, {"who": "P2", "text": "sure"}, {"who": "P1", "text": "you went the wrong way again"},
        {"who": "P2", "text": "it was lag"}, {"who": "P1", "text": "nice play, genius"}, {"who": "P2", "text": "at least I try"}]
A = {"T": 1, "I": 2, "E": 4, "tox": [4], "hr": []}
B = {"T": 1, "I": 2, "E": 3, "tox": [3, 4], "hr": []}


class History(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        TS.PATH = os.path.join(tempfile.mkdtemp(), "teach_phase0.db")
        TS.add_item("h1", "sample", MSGS, A, B)

    def test_every_answer_change_and_undo_is_kept_with_its_mode(self):
        TS.save_answer("h1", "tie", "r@x.y", "a", None, 900, mode="play_blind", taxonomy_version="2026.12.08-import")
        TS.save_answer("h1", "tie", "r@x.y", "n", {"T": 1, "I": 2, "E": 3}, 500, mode="play_after_reveal")
        TS.undo_answer("h1", "tie", "r@x.y")
        rows = [r for r in TS.answer_history("h1") if r["teacher"] == "r@x.y"]
        self.assertEqual([r["action"] for r in rows], ["answer", "answer", "undo"])
        self.assertEqual(rows[0]["mode"], "play_blind"); self.assertEqual(rows[0]["taxonomy_version"], "2026.12.08-import")
        self.assertEqual(rows[0]["target"]["E"], 4)                                    # reader a's marks at that moment, kept even if readings change later
        self.assertEqual(rows[1]["mode"], "play_after_reveal"); self.assertEqual(rows[1]["target"]["E"], 3)
        self.assertEqual(rows[2]["mode"], "play_after_reveal")                         # an undo carries the mode of the answer it removed

    def test_unknown_modes_and_bad_versions_are_refused(self):
        with self.assertRaises(ValueError): TS.save_answer("h1", "th", "r@x.y", "z", None, 0, mode="looked_at_ai_and_guessed")
        with self.assertRaises(ValueError): TS.save_answer("h1", "th", "r@x.y", "z", None, 0, mode="play_blind", taxonomy_version="bad version!")

    def test_export_tells_blind_answers_from_answers_given_after_seeing_ai(self):
        TS.save_answer("h1", "tie", "blind@x.y", "n", {"T": 1, "I": 2, "E": 4}, 300, mode="play_blind")
        TS.save_answer("h1", "tie", "desk@x.y", "a", None, 300, mode="desk_ai_shown")
        rows = [r for r in TS.export_rows(TS.R.held_out("h1")) if r["id"] == "h1" and r["block"] == "tie"]
        modes = sorted(x["mode"] for x in rows[0]["teacher_answers"])
        self.assertIn("play_blind", modes); self.assertIn("desk_ai_shown", modes)
        self.assertEqual(rows[0]["label_source"], "human"); self.assertIs(rows[0]["consent"], False)

    def test_freezing_before_a_reread_is_recorded(self):
        TS.add_item("h2", "sample", MSGS, A, B)
        TS.save_answer("h2", "tie", "f@x.y", "a", None, 0, mode="play_blind")
        TS.freeze_answers("h2")
        rows = [r for r in TS.answer_history("h2") if r["teacher"] == "f@x.y"]
        self.assertEqual([r["action"] for r in rows], ["answer", "freeze"]); self.assertEqual(rows[1]["mode"], "play_blind")


class Taxonomy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        TS.PATH = os.path.join(tempfile.mkdtemp(), "teach_taxonomy.db")

    def test_the_built_in_taxonomy_rebuilds_the_live_training_prompt_byte_for_byte(self):
        b = TX.builtin()
        self.assertEqual(TX.marks_system_prompt(b), marks_task.SYSTEM)
        self.assertEqual(b["marks_prompt"]["sha256"], hashlib.sha256(marks_task.SYSTEM.encode()).hexdigest())

    def test_the_taxonomy_holds_the_live_play_questions_word_for_word(self):
        js = open(os.path.join(os.path.dirname(HERE), "web", "teach_play.js"), encoding="utf-8").read()
        block = js[js.index("const PLAY_Q = ["):js.index("];", js.index("const PLAY_Q = ["))]
        live = {m.group(1): json.loads('"%s"' % re.search(r' q: "((?:[^"\\]|\\.)*)"', m.group(2)).group(1)) for m in re.finditer(r'\{ k: "([^"]+)",(.*?)\n', block)}
        tax = {b["key"]: b["game"]["question"] for b in TX.builtin()["behaviours"] if b.get("game")}
        self.assertEqual(tax, live)

    def test_open_questions_stay_open_and_nothing_is_redefined(self):
        b = TX.builtin()
        self.assertEqual(b["status"], "imported_unapproved"); self.assertEqual(len(b["open_questions"]), 4)
        for beh in b["behaviours"]:
            if beh["prompt_line_live"]:
                self.assertIn(beh["prompt_line_live"], marks_task.SYSTEM)

    def test_a_draft_changes_nothing_until_the_owner_approves_it(self):
        d = copy.deepcopy(TX.builtin()); d["version"] = "2026.12.09-test"
        d["behaviours"][0]["note"] = "owner edit"
        self.assertEqual(TX.propose(d, "owner@x.y")["status"], "draft")
        self.assertEqual(TX.current_version(), TX.builtin()["version"])                  # a draft is not used
        with self.assertRaises(ValueError): TX.propose(d, "owner@x.y")                     # the same name twice
        TX.approve("2026.12.09-test", "owner@x.y")
        self.assertEqual(TX.current_version(), "2026.12.09-test")
        with self.assertRaises(ValueError): TX.approve("2026.12.09-test", "owner@x.y")    # only a draft can be approved
        bad = copy.deepcopy(d); bad["version"] = "x2"; bad["behaviours"].append(copy.deepcopy(bad["behaviours"][0]))
        with self.assertRaises(ValueError): TX.propose(bad, "owner@x.y")                   # a behaviour twice


class TaxonomyRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        TS.PATH = os.path.join(tempfile.mkdtemp(), "teach_taxroutes.db")
        store.put_owner("tax-owner@example.com", auth.hash_password("correct horse battery"), auth.new_totp_secret())
        t = auth.new_token(); store.add_session(auth.token_hash(t), "tax-owner@example.com", 1); cls.owner = {"Cookie": "hermit_session=" + t}
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls): cls.httpd.shutdown()

    def call(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        c.request(method, path, json.dumps(body) if body is not None else None, {"Content-Type": "application/json", **(headers or {})})
        r = c.getresponse(); data = r.read(); c.close()
        try: data = json.loads(data)
        except Exception: pass
        return r.status, data

    def test_owner_reads_drafts_and_approves_and_a_stranger_cannot(self):
        s, d = self.call("GET", "/api/teach/taxonomy"); self.assertEqual(s, 401)
        s, d = self.call("GET", "/api/teach/taxonomy", headers=self.owner); self.assertEqual(s, 200)
        self.assertEqual(d["version"], d["taxonomy"]["version"]); self.assertTrue(any(v["status"] == "built-in" for v in d["versions"]))
        doc = copy.deepcopy(d["taxonomy"]); doc["version"] = "2026.12.10-route"
        s, r = self.call("POST", "/api/teach/taxonomy", {"taxonomy": doc, "note": "test"}, self.owner); self.assertEqual((s, r["status"]), (200, "draft"))
        s, r = self.call("POST", "/api/teach/taxonomy/approve", {"version": "2026.12.10-route"}, self.owner); self.assertEqual((s, r["status"]), (200, "approved"))
        s, r = self.call("POST", "/api/teach/taxonomy/approve", {"version": "nope"}, self.owner); self.assertEqual(s, 404)


if __name__ == "__main__":
    unittest.main()


class MacToMasterContract(unittest.TestCase):
    """The entry the Mac pipeline builds (publish_model.build_entry) is accepted by Master's registry and keeps its eligibility facts."""

    def test_a_pipeline_entry_is_stored_and_judged_by_its_rights(self):
        import publish_model as PM, models_registry as MR
        rec = {"version": "c1", "date": "2026-12-08", "status": "rejected", "base": "Qwen/Qwen2.5-0.5B-Instruct", "ollama_model": "hermit-marks-c1", "gate": "pass",
               "data_rights": "research_only", "compat": "pass", "taxonomy_version": "2026.12.08-import", "artifact_sha256": "b" * 64,
               "train_config": {"rank": 8, "alpha": 16, "lr": 1e-5, "batch_size": 1, "max_seq_length": 2048, "num_layers": 8}}
        report = {"columns": {"model": {"metrics": {"T_exact": {"value": 0.5, "lo": 0.2, "hi": 0.8}, "invalid_json_rate": {"value": 0.0}}}}, "meta": {"n_items": 3}}
        e = PM.build_entry(rec, report, {"verdict": "pass", "rows": []}, {"gold_train_items": 12})
        try:
            self.assertIn(MR.record(e), ("stored", "same", "updated"))
            stored = next(m for m in MR.list_models()["models"] if m["version"] == "c1")
            self.assertEqual((stored["task"], stored["data_rights"], stored["compat"]), ("marks", "research_only", "pass"))
            self.assertTrue(stored["eligible"]["lab/marks"]); self.assertFalse(stored["eligible"]["hermit/marks"]); self.assertFalse(stored["eligible"]["master/hermit_reader"])
        finally:
            with store.db() as c:
                for t in ("models", "model_live", "model_live_history", "model_proposals"): c.execute(f"DELETE FROM {t}")
