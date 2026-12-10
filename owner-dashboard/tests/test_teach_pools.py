"""Which chats a rater may see (pools), and that only the owner invites, removes, makes links and changes pools. Fake chats only, no network."""
import http.client, json, os, sqlite3, sys, tempfile, threading, time, unittest
os.environ["HERMIT_DATA"] = tempfile.mkdtemp(); os.environ["HERMIT_PORT"] = "0"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import auth, config, store, server, teach_store as TS
from http.server import ThreadingHTTPServer

PW = "correct horse battery"
MSGS = [{"who": "Ann", "text": "ok round two"}, {"who": "Bob", "text": "sure"}, {"who": "Ann", "text": "you went the wrong way again"},
        {"who": "Bob", "text": "it was lag"}, {"who": "Ann", "text": "nice play, genius"}, {"who": "Bob", "text": "at least I try"},
        {"who": "Ann", "text": "you cost us the game"}, {"who": "Bob", "text": "whatever"}]
A = {"T": 2, "I": 4, "E": 6, "tox": [6], "hr": []}
B = {"T": 2, "I": 4, "E": 5, "tox": [5, 6], "hr": []}
REAL, PUB, SAM = "felixa_b_11301457_002", "weak_0001", "demo000"


class Pools(unittest.TestCase):
    def setUp(self):
        self.old = TS.PATH; TS.PATH = os.path.join(tempfile.mkdtemp(), "teach.db")
        TS.add_item(SAM, "sample", MSGS, A, B, rank=1)
        TS.add_item(PUB, "sample", MSGS, A, B, rank=2)
        TS.add_item(REAL, "real", MSGS, A, B, consent=True, rank=3)
        TS.add_item("felixa_b_11301457_003", "real", MSGS, A, B, consent=True, rank=4)
        TS.add_item("felixa_b_99999999_000", "real", MSGS, A, B, consent=True, rank=5)

    def tearDown(self): TS.PATH = self.old

    def ids(self, pools): return {x["id"] for x in TS.list_for("r@x.org", pools)}

    def test_pool_names(self):
        self.assertEqual(TS.pool_of(SAM, "sample"), "sample")
        self.assertEqual(TS.pool_of(PUB, "sample"), "public")
        self.assertEqual(TS.pool_of(REAL, "real"), "real:felixa_b_11301457")
        self.assertEqual(TS.pool_of("weak_1", "real"), "real:weak")              # the owner's own chats are never public by their name
        cat = {x["pool"]: x for x in TS.pool_catalog()}
        self.assertEqual(set(cat), {"sample", "public", "real:felixa_b_11301457", "real:felixa_b_99999999"})
        self.assertEqual(cat["real:felixa_b_11301457"]["chats"], 2); self.assertEqual(cat["sample"]["name"], "Practice chats")
        self.assertTrue(cat["real:felixa_b_11301457"]["name"].startswith("My chat: "))

    def test_new_rater_gets_sample_only(self):
        TS.add_teacher("r@x.org", "o@x.org")
        self.assertEqual(TS.rater_pools("r@x.org"), {"sample"})
        self.assertEqual(self.ids(TS.rater_pools("r@x.org")), {SAM})
        TS.add_teacher("q@x.org", "o@x.org", ["sample", "real:felixa_b_99999999"])
        self.assertEqual(TS.rater_pools("q@x.org"), {"sample", "real:felixa_b_99999999"})
        with self.assertRaises(ValueError): TS.set_pools("q@x.org", ["real:nope"])
        TS.remove_teacher("q@x.org"); self.assertEqual(TS.rater_pools("q@x.org"), set())
        TS.add_teacher("q@x.org", "o@x.org"); self.assertEqual(TS.rater_pools("q@x.org"), {"sample"})

    def test_a_sample_only_rater_cannot_reach_a_real_chat(self):
        p = {"sample"}
        TS.add_teacher("r@x.org", "o@x.org")
        self.assertEqual(self.ids(p), {SAM})
        self.assertEqual([x["id"] for x in TS.queue_for("r@x.org", 10, p)], [SAM])
        self.assertIsNone(TS.item_for("r@x.org", REAL, p)); self.assertIsNone(TS.item_for("r@x.org", PUB, p)); self.assertIsNotNone(TS.item_for("r@x.org", SAM, p))
        self.assertEqual(TS.progress("r@x.org", p)["total"], 1)
        for call in (lambda: TS.save_answer(REAL, "tie", "r@x.org", "a", pools=p), lambda: TS.undo_answer(REAL, "tie", "r@x.org", pools=p),
                     lambda: TS.skip_item(REAL, "r@x.org", p), lambda: TS.unskip_item(REAL, "r@x.org", p),
                     lambda: TS.save_pattern(REAL, "r@x.org", "none", 0, p), lambda: TS.undo_pattern(REAL, "r@x.org", p),
                     lambda: TS.save_answer("no_such", "tie", "r@x.org", "a", pools=p)):
            with self.assertRaises(LookupError): call()
        with TS.db() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM answers").fetchone()[0], 0)

    def test_grant_shows_chats_and_revoke_hides_them_but_keeps_answers(self):
        TS.add_teacher("r@x.org", "o@x.org")
        TS.set_pools("r@x.org", ["sample", "real:felixa_b_11301457"]); p = TS.rater_pools("r@x.org")
        self.assertEqual(self.ids(p), {SAM, REAL, "felixa_b_11301457_003"}); self.assertEqual(TS.progress("r@x.org", p)["total"], 3)
        TS.save_answer(REAL, "tie", "r@x.org", "a", pools=p)
        TS.set_pools("r@x.org", ["sample"]); p = TS.rater_pools("r@x.org")
        self.assertEqual(self.ids(p), {SAM}); self.assertIsNone(TS.item_for("r@x.org", REAL, p))
        with self.assertRaises(LookupError): TS.save_answer(REAL, "th", "r@x.org", "a", pools=p)
        with TS.db() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM answers WHERE teacher='r@x.org'").fetchone()[0], 1)     # earlier answer kept
        self.assertEqual(TS.rater_table()[0]["answered"], 1)

    def test_owner_sees_everything(self):
        self.assertIsNone(TS.pools_for(("o@x.org", True)))
        self.assertEqual(self.ids(None), {SAM, PUB, REAL, "felixa_b_11301457_003", "felixa_b_99999999_000"})
        self.assertEqual(TS.progress("o@x.org", None)["total"], 5)

    def test_migration_is_idempotent_and_gives_old_raters_sample_and_public(self):
        path = os.path.join(tempfile.mkdtemp(), "old.db"); TS.PATH = path
        c = sqlite3.connect(path)
        c.executescript("CREATE TABLE teachers(email TEXT PRIMARY KEY, added INTEGER NOT NULL, added_by TEXT NOT NULL);"); c.execute("INSERT INTO teachers VALUES('old@x.org',1,'o')"); c.commit(); c.close()
        self.assertEqual(TS.rater_pools("old@x.org"), {"sample", "public"})
        TS.set_pools("old@x.org", ["sample"])                                       # the owner narrows it; opening the file again must not undo that
        for _ in range(3): TS.conn().close()
        self.assertEqual(TS.rater_pools("old@x.org"), {"sample"})
        with TS.db() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='rater_pools'").fetchone()[0], 1)


class Routes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        TS.PATH = os.path.join(os.environ["HERMIT_DATA"], "teach_pools_routes.db")
        cls.secret = auth.new_totp_secret(); store.put_owner("owner@example.com", auth.hash_password(PW), cls.secret)
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        TS.add_item(SAM, "sample", MSGS, A, B, rank=1); TS.add_item(REAL, "real", MSGS, A, B, consent=True, rank=2)
        cls.acc = {}

    @classmethod
    def tearDownClass(cls): cls.httpd.shutdown()

    def call(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        c.request(method, path, json.dumps(body) if body is not None else None, {"Content-Type": "application/json", **(headers or {})})
        r = c.getresponse(); data = r.read(); c.close()
        try: data = json.loads(data)
        except Exception: pass
        return r.status, data, r

    def sign_in(self, email, secret, pw):
        auth._fails.clear(); store.set_totp_last(email, 0)
        s, d, _ = self.call("POST", "/api/login", {"email": email, "password": pw})
        s, d, r = self.call("POST", "/api/login/code", {"ticket": d["ticket"], "code": auth._code(secret, int(time.time()) // 30)}); self.assertEqual(s, 200)
        return {"Cookie": r.getheader("Set-Cookie").split(";")[0]}

    def owner(self): return self.sign_in("owner@example.com", self.secret, PW)

    def audit(self, sql):
        with store.db() as c: return [r[0] for r in c.execute(sql)]

    def rater(self, email, pools=None):
        """The owner invites with the given pools; the rater uses the link to set a password and signs in."""
        o = self.owner(); body = {"email": email} if pools is None else {"email": email, "pools": pools}
        s, d, _ = self.call("POST", "/api/teach/raters", body, headers=o); self.assertEqual(s, 200)
        if "link" in d:
            pw = "a long rater password"
            s, r, _ = self.call("POST", "/api/reset", {"token": d["link"].split("token=")[1], "password": pw}); self.assertEqual(s, 200)
            self.acc[email] = (r["secret"], pw)
        return self.sign_in(email, *self.acc[email])

    def test_default_rater_cannot_reach_the_real_chat_by_any_route(self):
        r = self.rater("sampleonly@example.com"); o = self.owner()
        self.assertEqual(self.call("GET", "/api/teach/next", headers=r)[1]["item"]["id"], SAM)
        self.assertEqual([x["id"] for x in self.call("GET", "/api/teach/list", headers=r)[1]["items"]], [SAM])
        self.assertEqual(self.call("GET", "/api/teach/me", headers=r)[1]["progress"]["total"], 1)
        self.assertEqual(self.call("GET", f"/api/teach/item/{REAL}", headers=r)[0], 404)
        self.assertEqual(self.call("GET", "/api/teach/item/nope_000", headers=r)[0], 404)
        for path, body in (("answer", {"item": REAL, "block": "tie", "choice": "a"}), ("undo", {"item": REAL, "block": "tie"}), ("skip", {"item": REAL}),
                           ("unskip", {"item": REAL}), ("pattern", {"item": REAL, "patterns": "none"}), ("pattern/undo", {"item": REAL})):
            self.assertEqual(self.call("POST", "/api/teach/" + path, body, headers=r)[0], 404, path)
        self.assertEqual(self.call("POST", "/api/teach/gold", {"item": REAL, "mine": True}, headers=r)[0], 404)            # gold is owner-only
        self.assertEqual(self.call("POST", "/api/teach/answer", {"item": SAM, "block": "tie", "choice": "a"}, headers=r)[0], 200)
        # the owner sees both chats and the rater screen shows pools, status and counts
        self.assertEqual(self.call("GET", f"/api/teach/item/{REAL}", headers=o)[0], 200)
        self.assertEqual(self.call("GET", "/api/teach/me", headers=o)[1]["progress"]["total"], 2)
        d = self.call("GET", "/api/teach/raters", headers=o)[1]
        row = next(x for x in d["raters"] if x["email"] == "sampleonly@example.com")
        self.assertEqual((row["pools"], row["status"], row["answered"]), (["sample"], "active", 1))
        self.assertIn("real:felixa_b_11301457", [p["pool"] for p in d["pools"]])
        # grant, then revoke
        self.assertEqual(self.call("POST", "/api/teach/raters/pools", {"email": "sampleonly@example.com", "pools": ["sample", "real:felixa_b_11301457"]}, headers=o)[0], 200)
        self.assertEqual(self.call("GET", f"/api/teach/item/{REAL}", headers=r)[0], 200)
        self.assertEqual(self.call("POST", "/api/teach/answer", {"item": REAL, "block": "tie", "choice": "a"}, headers=r)[0], 200)
        self.assertEqual(self.call("POST", "/api/teach/raters/pools", {"email": "sampleonly@example.com", "pools": ["sample"]}, headers=o)[0], 200)
        self.assertEqual(self.call("GET", f"/api/teach/item/{REAL}", headers=r)[0], 404)
        self.assertEqual(self.call("POST", "/api/teach/answer", {"item": REAL, "block": "th", "choice": "a"}, headers=r)[0], 404)
        self.assertEqual(next(x for x in self.call("GET", "/api/teach/raters", headers=o)[1]["raters"] if x["email"] == "sampleonly@example.com")["answered"], 2)                  # both earlier answers kept
        self.assertEqual(self.call("POST", "/api/teach/raters/pools", {"email": "sampleonly@example.com", "pools": ["real:nope"]}, headers=o)[0], 400)
        acts = self.audit("SELECT action FROM audit WHERE actor='owner@example.com' AND action LIKE 'teach.%'")
        self.assertIn("teach.add", acts); self.assertIn("teach.pools", acts)

    def test_invite_with_pools_new_link_and_remove_are_audited(self):
        o = self.owner()
        s, d, _ = self.call("POST", "/api/teach/raters", {"email": "inv@example.com", "pools": ["sample", "public"]}, headers=o)
        self.assertTrue(d["link"].startswith("/reset.html?token=")); self.assertNotIn("assword", d["link"])
        self.assertEqual(TS.rater_pools("inv@example.com"), {"sample", "public"})
        row = next(x for x in self.call("GET", "/api/teach/raters", headers=o)[1]["raters"] if x["email"] == "inv@example.com"); self.assertEqual(row["status"], "invited")
        s, d2, _ = self.call("POST", "/api/teach/raters/link", {"email": "inv@example.com"}, headers=o); self.assertEqual(s, 200); self.assertNotEqual(d["link"], d2["link"])
        self.assertEqual(self.call("POST", "/api/teach/raters/link", {"email": "owner@example.com"}, headers=o)[0], 404)       # never a reset link for an owner account
        self.assertEqual(self.call("POST", "/api/teach/raters/link", {"email": "stranger@example.com"}, headers=o)[0], 404)
        self.assertEqual(self.call("POST", "/api/teach/raters/remove", {"email": "inv@example.com"}, headers=o)[0], 200)
        self.assertEqual(TS.rater_pools("inv@example.com"), set())
        rows = self.audit("SELECT action FROM audit WHERE target LIKE 'inv@example.com%'")
        self.assertEqual(set(rows), {"teach.add", "teach.pools", "teach.link", "teach.remove"})

    def test_only_the_owner_can_invite_remove_link_or_change_pools(self):
        r = self.rater("plain@example.com"); anon = {}
        for path, body in (("raters", {"email": "z@example.com"}), ("teachers", {"email": "z@example.com"}), ("raters/remove", {"email": "plain@example.com"}),
                           ("teachers/remove", {"email": "plain@example.com"}), ("raters/link", {"email": "plain@example.com"}),
                           ("raters/pools", {"email": "plain@example.com", "pools": ["sample", "public"]})):
            self.assertEqual(self.call("POST", "/api/teach/" + path, body, headers=r)[0], 403, path)
            self.assertIn(self.call("POST", "/api/teach/" + path, body, headers=anon)[0], (401, 403), path)
        self.assertEqual(TS.rater_pools("plain@example.com"), {"sample"}); self.assertFalse(TS.is_teacher("z@example.com"))
        self.assertEqual(self.call("GET", "/api/teach/raters", headers=r)[0], 404)


if __name__ == "__main__":
    unittest.main()


class PhantomEngine(unittest.TestCase):
    """Chats for the Phantom engine have their own pool and their own queue; the shared judgements (Empathy, Conflict, Passive-aggressive) are saved for any chat."""
    PH = "phn-" + "a" * 24
    PU = "phu-" + "b" * 24

    def setUp(self):
        self.old = TS.PATH; TS.PATH = os.path.join(tempfile.mkdtemp(), "teach.db")
        TS.add_item(SAM, "sample", MSGS, A, B, rank=1)
        TS.add_item(self.PH, "real", MSGS, A, B, consent=True, rank=2)
        TS.add_item(self.PU, "real", MSGS, A, B, consent=True, rank=3)

    def tearDown(self): TS.PATH = self.old

    def test_the_product_and_the_pool_come_from_the_id(self):
        self.assertEqual(TS.product_of(self.PH), "phantom"); self.assertEqual(TS.product_of(self.PU), "phantom")
        self.assertEqual(TS.product_of(SAM), "hermit"); self.assertEqual(TS.product_of("app-" + "c" * 24), "hermit")
        self.assertEqual(TS.pool_of(self.PH, "real"), "real:phantom"); self.assertEqual(TS.pool_of(self.PU, "real"), "real:phantom")

    def test_each_engine_has_its_own_queue_and_numbers(self):
        ph = {x["id"] for x in TS.list_for("r@x.org", None, "phantom")}
        he = {x["id"] for x in TS.list_for("r@x.org", None, "hermit")}
        self.assertEqual(ph, {self.PH, self.PU}); self.assertEqual(he, {SAM})
        self.assertEqual(TS.progress("r@x.org", None, "phantom")["total"], 2); self.assertEqual(TS.progress("r@x.org", None, "hermit")["total"], 1)
        self.assertEqual(TS.queue_for("r@x.org", 5, None, "phantom")[0]["id"], self.PH)
        self.assertEqual(len(TS.list_for("r@x.org", None)), 3)                              # no engine named: everything, as before
        self.assertEqual(TS.list_for("r@x.org", {"sample"}, "phantom"), [])                    # a rater without the Phantom pool sees none

    def test_tracks_are_saved_checked_and_leave_with_the_export(self):
        TS.save_tracks(self.PH, "r@x.org", {"empathy": [1], "conflict": [2, 3], "passive": []}, 900)
        self.assertEqual(TS.item_for("r@x.org", self.PH)["my_tracks"], {"empathy": [1], "conflict": [2, 3], "passive": []})
        for bad in ({"empathy": [99], "conflict": [], "passive": []}, {"empathy": [], "conflict": []}, "x", {"empathy": [True], "conflict": [], "passive": []}):
            with self.assertRaises(ValueError): TS.save_tracks(self.PH, "r@x.org", bad)
        TS.save_answer(self.PH, "tie", "r@x.org", "a"); TS.save_answer(self.PH, "th", "r@x.org", "a")
        rows = [r for r in TS.export_rows(False) + TS.export_rows(True) if r["id"] == self.PH]
        self.assertTrue(rows and all(r["product"] == "phantom" and r["trains"] == ["hermit", "phantom"] for r in rows))
        self.assertEqual(rows[0]["tracks"][0]["tracks"]["conflict"], [2, 3])
        self.assertTrue(TS.undo_tracks(self.PH, "r@x.org")); self.assertIsNone(TS.item_for("r@x.org", self.PH)["my_tracks"])
        with self.assertRaises(LookupError): TS.save_tracks(self.PH, "r@x.org", {"empathy": [], "conflict": [], "passive": []}, 0, {"sample"})
