"""Names inside message text on the Teach side: ingest, the app route, the stored item, the export. Made-up names only."""
import http.client, json, os, re, sys, tempfile, threading, unittest
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ["HERMIT_PORT"] = "0"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
import config, server, namepseudo as NP, teach_store as TS, teach_ingest as I, teach_routes as TR
import test_teach_upload as U
from http.server import ThreadingHTTPServer

REAL = ["Anna", "Berg", "Zoe", "Zoë", "Tomas", "Oyelaran", "Houston", "Annie", "Skipper"]      # Kepler is in the chat but in nobody's list: it stays and is counted as a residual
CHAT = [("Anna Berg", "Tomas, you went the wrong way again"), ("Tomas Oyelaran", "Anna's map was wrong, ask @Zoe"), ("Anna Berg", "ZOË said Annie knows"),
        ("Tomas Oyelaran", "> Anna Berg wrote: stop\nI did not see it"), ("Anna Berg", "stupid play, you idiot, Skipper agrees"),
        ("Tomas Oyelaran", "Hannah was there, Houston copies, Kepler too"), ("Anna Berg", "you idiot"), ("Tomas Oyelaran", "bye")]
MSGS = [{"who": w, "text": t} for w, t in CHAT]
A = {"T": 2, "I": 4, "E": 6, "tox": [6], "hr": []}
B = {"T": 2, "I": 4, "E": 5, "tox": [5, 6], "hr": []}
ROSTER = {"P7": ["Zoë Quill", "Skipper"], "MCC-1": ["Houston"], "P8": ["Annie"]}


def blob(x): return json.dumps(x, ensure_ascii=False)


def found(name, text):
    """The name as a whole word, any case (Anna inside Hannah does not count)."""
    return re.search(r"(?<![^\W_])" + re.escape(name) + r"(?![^\W_])", text, re.I) is not None


class Base(unittest.TestCase):
    def assertNoNames(self, text):
        for n in REAL: self.assertFalse(found(n, text), n)


class WithRoster(Base):
    def setUp(self):
        TS.PATH = os.path.join(tempfile.mkdtemp(), "t.db")
        self.file = os.path.join(tempfile.mkdtemp(), "roster.json")
        with open(self.file, "w", encoding="utf-8") as f: json.dump(ROSTER, f, ensure_ascii=False)
        os.environ[NP.ROSTER_ENV] = self.file

    def tearDown(self): os.environ.pop(NP.ROSTER_ENV, None)


class Store(WithRoster):
    def test_the_dashboard_copy_is_the_engine_file(self):
        engine = os.path.join(os.path.dirname(os.path.dirname(HERE)), "engine", "server", "ptb_app", "namepseudo.py")
        with open(engine, "rb") as a, open(os.path.join(os.path.dirname(HERE), "namepseudo.py"), "rb") as b:
            self.assertEqual(a.read(), b.read(), "copy engine/server/ptb_app/namepseudo.py to owner-dashboard/namepseudo.py")

    def test_stored_item_and_export_hold_none_of_the_real_names(self):
        self.assertTrue(TS.add_item("r1", "real", MSGS, A, B, consent=True))
        with TS.db() as c: raw = c.execute("SELECT messages FROM items WHERE id='r1'").fetchone()[0]
        self.assertNoNames(raw)
        TS.save_answer("r1", "tie", "t@x.org", "a")
        rows = TS.export_rows(False) + TS.export_rows(True)
        self.assertTrue(rows)
        self.assertNoNames(blob(rows))
        with open(TS.PATH, "rb") as f: dbfile = f.read().decode("latin-1")
        self.assertNoNames(dbfile)                                                       # not in the database file at all
        it = TS.get_item("r1")
        self.assertEqual([m["who"] for m in it["messages"]], ["P1", "P2", "P1", "P2", "P1", "P2", "P1", "P2"])
        self.assertEqual(it["messages"][0]["text"], "P2, you went the wrong way again")
        self.assertIn("Hannah", it["messages"][5]["text"])                               # a name part inside another word stays
        self.assertEqual(it["messages"][5]["text"], "Hannah was there, MCC-1 copies, Kepler too")

    def test_roster_gives_the_same_label_in_every_chat(self):
        msgs = [{"who": "Houston", "text": "Skipper, go"}, {"who": "Skipper", "text": "Houston, copy"}, {"who": "Kim Roe", "text": "ok"}, {"who": "Houston", "text": "x"}]
        out, rep = TS.mask_who_report(msgs)
        self.assertEqual([m["who"] for m in out], ["MCC-1", "P7", "P1", "MCC-1"])
        self.assertEqual((out[0]["text"], out[1]["text"]), ("P7, go", "MCC-1, copy"))
        out2, _ = TS.mask_who_report([{"who": "Skipper", "text": "hi Kim"}, {"who": "Lee Park", "text": "hi"}])
        self.assertEqual([m["who"] for m in out2], ["P7", "P1"])
        self.assertEqual(rep["names_replaced"], 2)
        self.assertEqual(set(rep), {"names_replaced", "names_candidates", "names_candidate_mentions", "names_bands"})   # counts only

    def test_a_name_added_to_the_roster_later_is_gone_from_older_items(self):
        os.environ.pop(NP.ROSTER_ENV)
        TS.add_item("r1", "real", [{"who": "Ann", "text": "Wrenly said so"}] + [{"who": "Bob" if i % 2 else "Ann", "text": "ok"} for i in range(7)], A, B, consent=True)
        self.assertIn("Wrenly", blob(TS.get_item("r1")["messages"]))
        with open(self.file, "w") as f: json.dump({"P5": ["Wrenly"]}, f)
        os.environ[NP.ROSTER_ENV] = self.file
        self.assertNotIn("Wrenly", blob(TS.get_item("r1")["messages"]))
        TS.save_answer("r1", "tie", "t@x.org", "a")
        self.assertNotIn("Wrenly", blob(TS.export_rows(False) + TS.export_rows(True)))

    def test_no_roster_still_replaces_the_sender_names(self):
        os.environ.pop(NP.ROSTER_ENV)
        out, rep = TS.mask_who_report(MSGS)
        self.assertNotIn("anna", blob(out).lower().replace("hannah", "")); self.assertIn("Houston", blob(out))          # the roster-only names stay without a roster
        self.assertEqual(rep["names_replaced"], 3)

    def test_a_named_roster_that_cannot_be_read_stops_the_import(self):
        os.environ[NP.ROSTER_ENV] = self.file + ".missing"
        with self.assertRaises(ValueError): TS.add_item("r1", "real", MSGS, A, B, consent=True)
        self.assertIsNone(TS.get_item("r1"))

    def test_samples_are_not_touched(self):
        TS.add_item("s1", "sample", [{"who": "Ann", "text": "Annie hi"}] + [{"who": "Bob", "text": "ok"}] * 7, A, B)
        self.assertEqual(TS.get_item("s1")["messages"][0]["text"], "Annie hi")


class Upload(WithRoster):
    @classmethod
    def setUpClass(cls):
        cls.fake = ThreadingHTTPServer(("127.0.0.1", 0), U.FakeEngine); threading.Thread(target=cls.fake.serve_forever, daemon=True).start()
        cls.saved = U.EC.BASE; U.EC.BASE = f"http://127.0.0.1:{cls.fake.server_address[1]}"
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls): cls.httpd.shutdown(); cls.fake.shutdown(); U.EC.BASE = cls.saved

    def setUp(self):
        super().setUp()
        s = U.FakeEngine.state; s.update(uploads={}, jobs={}, deleted=[], ollama=True, claude=True, keys=[], n=0); s["slow"].clear()
        TR._JOBS.clear()

    def test_file_upload_stores_and_sends_no_real_name(self):
        seen = []; real = I.window_text
        I.window_text = lambda win: (seen.append(real(win).decode()), real(win))[1]
        try:
            job = {"id": "jobx", "state": "queued", "step": "file"}
            I.run(job, "chat.txt", U.chat_file([(1, CHAT)]), True)
        finally: I.window_text = real
        self.assertEqual(job["state"], "done")
        self.assertTrue(seen)
        self.assertNoNames(blob(seen))                # what went to the two readers
        self.assertGreater(job["names_replaced"], 5)
        self.assertEqual(set(job) & {"names_candidates", "names_candidate_mentions", "names_bands"}, {"names_candidates", "names_candidate_mentions", "names_bands"})
        self.assertNoNames(blob(job))                 # the job (shown to the owner) holds counts only
        with TS.db() as c: rows = [r[0] for r in c.execute("SELECT messages FROM items")]
        self.assertTrue(rows)
        self.assertNoNames(blob(rows))
        self.assertEqual(U.FakeEngine.state["uploads"], {})                              # the engine forgot the original

    def test_the_ingest_key_route_replaces_names_and_answers_with_counts(self):
        body = json.dumps({"items": [{"id": "app1", "source": "real", "consent": True, "messages": MSGS, "a": A, "b": B}]}).encode()
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        c.request("POST", "/api/teach/items", body, {"Content-Type": "application/json", "X-Hermit-Key": config.INGEST_KEY}); r = c.getresponse(); d = json.loads(r.read()); c.close()
        self.assertEqual((r.status, d["added"]), (200, 1))
        self.assertGreater(d["names_replaced"], 5); self.assertIn("names_candidates", d)
        with TS.db() as cc: raw = cc.execute("SELECT messages FROM items WHERE id='app1'").fetchone()[0]
        self.assertNoNames(raw)


class Command(WithRoster):
    def test_the_check_command_prints_counts_and_only_words_on_request(self):
        import io, contextlib, names_check
        f = os.path.join(tempfile.mkdtemp(), "c.json")
        with open(f, "w") as fh: json.dump([{"who": "Anna Berg", "text": "We saw Vesta near Orbit and Vesta again, said Anna. Houston copies"}], fh)
        out = io.StringIO()
        with contextlib.redirect_stdout(out): names_check.main([f])
        self.assertIn('"names_replaced": 2', out.getvalue()); self.assertNotIn("Vesta", out.getvalue()); self.assertNotIn("saw", out.getvalue())
        out = io.StringIO()
        with contextlib.redirect_stdout(out): names_check.main([f, "--words"])
        self.assertIn("2\tvesta", out.getvalue()); self.assertNotIn("said", out.getvalue())


if __name__ == "__main__":
    unittest.main()
