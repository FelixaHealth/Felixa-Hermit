import http.client, json, os, sys, tempfile, threading, time, unittest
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


class Routes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        TS.PATH = os.path.join(os.environ["HERMIT_DATA"], "teach_test.db")
        cls.secret = auth.new_totp_secret()
        store.put_owner("owner@example.com", auth.hash_password(PW), cls.secret)
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls): cls.httpd.shutdown()

    def call(self, method, path, body=None, headers=None, raw=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        h = {"Content-Type": "application/json", **(headers or {})}
        c.request(method, path, raw if raw is not None else (json.dumps(body) if body is not None else None), h)
        r = c.getresponse(); data = r.read(); c.close()
        try: data = json.loads(data)
        except Exception: pass
        return r.status, data, r

    def sign_in(self, email, secret, pw):
        auth._fails.clear(); store.set_totp_last(email, 0)
        s, d, _ = self.call("POST", "/api/login", {"email": email, "password": pw}); self.assertEqual(d["step"], "code")
        s, d, r = self.call("POST", "/api/login/code", {"ticket": d["ticket"], "code": auth._code(secret, int(time.time()) // 30)}); self.assertEqual(s, 200)
        return {"Cookie": r.getheader("Set-Cookie").split(";")[0]}

    def owner(self): return self.sign_in("owner@example.com", self.secret, PW)

    def load(self, h, items):
        return self.call("POST", "/api/teach/items", {"items": items}, headers=h)

    _accounts = {}

    def teacher(self, email="teach@example.com"):
        """The owner invites; the teacher opens the link, sets a password and signs in. A second call signs in with the same account."""
        h = self.owner()
        s, d, _ = self.call("POST", "/api/teach/teachers", {"email": email}, headers=h); self.assertEqual(s, 200)
        if "link" in d:
            tok = d["link"].split("token=")[1]
            pw = "a long teacher password"
            s, r, _ = self.call("POST", "/api/reset", {"token": tok, "password": pw}); self.assertEqual(s, 200)
            self._accounts[email] = (r["secret"], pw)
        else:
            self.assertTrue(d.get("added"))                              # an account that exists is made a teacher without a new link
        secret, pw = self._accounts[email]
        return self.sign_in(email, secret, pw)

    def setUp(self):
        TS.PATH = os.path.join(tempfile.mkdtemp(), "t.db")

    # ---- access
    def test_pages_and_api_need_sign_in(self):
        self.assertEqual(self.call("GET", "/api/teach/next")[0], 401)
        s, _, r = self.call("GET", "/teach.html"); self.assertEqual((s, r.getheader("Location")), (302, "/login.html"))
        self.assertEqual(self.call("POST", "/api/teach/answer", {"item": "x", "block": "tie", "choice": "a"})[0], 401)

    def test_a_customer_who_is_not_a_teacher_sees_nothing(self):
        h = self.owner()
        store.add_org("acme", "Acme", "EU")
        s, d, _ = self.call("POST", "/api/orgs/acme/invites", {"email": "cust@example.com", "role": "viewer"}, headers=h)
        tok = d["link"].split("token=")[1]
        s, r, _ = self.call("POST", "/api/accept", {"token": tok, "password": "a long customer pass"}); self.assertEqual(s, 200)
        ch = self.sign_in("cust@example.com", r["secret"], "a long customer pass")
        self.assertEqual(self.call("GET", "/api/teach/next", headers=ch)[0], 404)
        self.assertEqual(self.call("GET", "/teach.html", headers=ch)[0], 404)
        self.assertEqual(self.call("POST", "/api/teach/answer", {"item": "x", "block": "tie", "choice": "a"}, headers=ch)[0], 404)
        self.assertEqual(self.call("GET", "/api/me", headers=ch)[1]["teacher"], False)

    def test_teacher_invite_flow_and_removal(self):
        th = self.teacher()
        s, me, _ = self.call("GET", "/api/me", headers=th); self.assertTrue(me["teacher"]); self.assertFalse(me["is_owner"])
        self.assertEqual(self.call("GET", "/teach.html", headers=th)[0], 200)
        self.assertEqual(self.call("GET", "/api/teach/next", headers=th)[0], 200)
        for p in ("/api/teach/teachers", "/api/teach/stats", "/api/teach/export/train"):          # owner-only
            self.assertEqual(self.call("GET", p, headers=th)[0], 404, p)
        self.assertEqual(self.call("POST", "/api/teach/teachers", {"email": "x@y.org"}, headers=th)[0], 404)
        self.assertEqual(self.load(th, [])[0], 401)
        h = self.owner()
        self.assertEqual(self.call("POST", "/api/teach/teachers/remove", {"email": "teach@example.com"}, headers=h)[0], 200)
        self.assertEqual(self.call("GET", "/api/teach/next", headers=th)[0], 404)

    # ---- loading
    def test_items_load_with_owner_or_key_and_real_chats_are_masked(self):
        h = self.owner()
        items = [{"id": "s1", "source": "sample", "messages": MSGS, "a": A, "b": B},
                 {"id": "r1", "source": "real", "consent": True, "messages": MSGS, "a": A, "b": B},
                 {"id": "r2", "source": "real", "messages": MSGS, "a": A, "b": B},                      # no consent
                 {"id": "bad", "source": "sample", "messages": MSGS, "a": {"T": 99}, "b": B}]
        s, d, _ = self.load(h, items); self.assertEqual(s, 200)
        self.assertEqual((d["added"], len(d["errors"])), (2, 2))
        it = TS.get_item("r1"); self.assertEqual({m["who"] for m in it["messages"]}, {"P1", "P2"})
        self.assertIsNone(TS.get_item("r2"))
        s, d, _ = self.load({"X-Hermit-Key": config.INGEST_KEY}, [{"id": "s2", "source": "sample", "messages": MSGS, "a": A, "b": B}]); self.assertEqual(d["added"], 1)
        self.assertEqual(self.load({"X-Hermit-Key": "wrong"}, [])[0], 401)
        self.assertEqual(self.load({}, [])[0], 401)
        s, d, _ = self.load({"X-Hermit-Key": config.INGEST_KEY}, [{"id": "s2", "source": "sample", "messages": MSGS, "a": A, "b": B}]); self.assertEqual((d["added"], d["skipped"]), (0, 1))

    def test_a_browser_from_another_site_cannot_load_items(self):
        h = self.owner()
        self.assertEqual(self.load({**h, "Origin": "https://evil.example"}, [])[0], 403)

    # ---- teaching
    def test_teaching_round_trip_with_undo_and_export(self):
        h = self.owner(); th = self.teacher()
        ids = [f"c{n}" for n in range(30)]
        self.load(h, [{"id": i, "source": "sample", "messages": MSGS, "a": A, "b": B} for i in ids])
        s, d, _ = self.call("GET", "/api/teach/next", headers=th); self.assertEqual(s, 200)
        item = d["item"]; self.assertEqual(item["blocks"], ["th", "tie"]); self.assertNotIn("held_out", item)     # a teacher does not see which items are held out
        self.assertEqual(d["progress"]["total"], 30)
        # answers are checked
        bad = [{"item": item["id"], "block": "tie", "choice": "n", "own": {"T": 5, "I": 2}},          # I before T
               {"item": item["id"], "block": "tie", "choice": "q"},
               {"item": item["id"], "block": "zzz", "choice": "a"},
               {"item": item["id"], "block": "th", "choice": "n", "own": {"tox": [99]}}]
        for b in bad: self.assertEqual(self.call("POST", "/api/teach/answer", b, headers=th)[0], 400, b)
        self.assertEqual(self.call("POST", "/api/teach/answer", {"item": "nope", "block": "tie", "choice": "a"}, headers=th)[0], 404)
        self.assertEqual(self.call("POST", "/api/teach/answer", {"item": item["id"], "block": "tie", "choice": "a", "ms": 900}, headers=th)[0], 200)
        s, r, _ = self.call("POST", "/api/teach/answer", {"item": item["id"], "block": "th", "choice": "n", "own": {"tox": [6]}}, headers=th)
        self.assertEqual(r["progress"]["done"], 1)
        self.assertNotEqual(self.call("GET", "/api/teach/next", headers=th)[1]["item"]["id"], item["id"])
        self.assertEqual(self.call("POST", "/api/teach/undo", {"item": item["id"], "block": "th"}, headers=th)[0], 200)
        back = self.call("GET", "/api/teach/next", headers=th)[1]["item"]
        self.assertEqual(back["id"], item["id"]); self.assertEqual(list(back["answered"]), ["tie"])        # the undone item returns with its other answer
        # finish everything so the held-out split has answers
        while True:
            it = self.call("GET", "/api/teach/next", headers=th)[1]["item"]
            if not it: break
            for blk in ("tie", "th"):
                if blk not in it["answered"]: self.call("POST", "/api/teach/answer", {"item": it["id"], "block": blk, "choice": "b"}, headers=th)
        self.assertEqual(self.call("GET", "/api/teach/next", headers=th)[1]["progress"]["left"], 0)
        # export: the owner gets training and held-out rows apart
        s, body, r = self.call("GET", "/api/teach/export/train", headers=h); self.assertEqual(s, 200)
        self.assertIn("ndjson", r.getheader("Content-Type"))
        train = [json.loads(x) for x in (body.decode() if isinstance(body, bytes) else json.dumps(body)).splitlines() if x]
        c = http.client.HTTPConnection("127.0.0.1", self.port); c.request("GET", "/api/teach/export/heldout", headers=h); hr = c.getresponse(); held = [json.loads(x) for x in hr.read().decode().splitlines() if x]; c.close()
        self.assertTrue(held); self.assertFalse({r["id"] for r in train} & {r["id"] for r in held})
        self.assertTrue(all(r["held_out"] for r in held)); self.assertFalse(any(r["held_out"] for r in train))
        s, st, _ = self.call("GET", "/api/teach/stats", headers=h)
        self.assertEqual(st["items"], 30); self.assertEqual(st["teachers"][0]["teacher"], "teach@example.com"); self.assertGreater(st["share"]["b"], 0.8)

    # ---- raters, patterns, known answers, dashboard
    def get_text(self, path, headers):
        c = http.client.HTTPConnection("127.0.0.1", self.port); c.request("GET", path, headers=headers); r = c.getresponse(); body = r.read().decode(); c.close()
        return r.status, body

    def test_raters_have_ids_and_other_raters_never_see_an_email(self):
        h, th = self.owner(), self.teacher()
        self.load(h, [{"id": "s1", "source": "sample", "messages": MSGS, "a": A, "b": B}])
        s, me, _ = self.call("GET", "/api/teach/me", headers=th); self.assertRegex(me["rater_id"], r"^RTR-\d{3}$")
        s, mo, _ = self.call("GET", "/api/teach/me", headers=h); self.assertRegex(mo["rater_id"], r"^RTR-\d{3}$"); self.assertNotEqual(mo["rater_id"], me["rater_id"])
        for p in ("/api/teach/next", "/api/teach/list", "/api/teach/item/s1", "/api/teach/patterns"):
            s, d, _ = self.call("GET", p, headers=th); self.assertEqual(s, 200, p)
            self.assertNotIn("@", json.dumps(d), p)                                                  # nothing in a rater's pages names another person
        for p in ("/api/teach/raters", "/api/teach/dashboard", "/api/teach/models"):
            self.assertEqual(self.call("GET", p, headers=th)[0], 404, p)                            # owner only
        s, d, _ = self.call("GET", "/api/teach/raters", headers=h)
        self.assertIn("teach@example.com", [r["email"] for r in d["raters"]]); self.assertEqual(d["teachers"], ["teach@example.com"])
        self.assertEqual(self.call("POST", "/api/teach/raters/remove", {"email": "teach@example.com"}, headers=h)[0], 200)
        s, d, _ = self.call("GET", "/api/teach/raters", headers=h)
        self.assertEqual(d["teachers"], []); self.assertIn(me["rater_id"], [r["rater_id"] for r in d["raters"]])   # the ID stays

    def test_pattern_step_over_the_api(self):
        th = self.teacher(); h = self.owner()
        self.load(h, [{"id": "p1", "source": "sample", "messages": MSGS, "a": A, "b": dict(A),
                       "suggestions": [{"reader": "ollama", "pattern": "blame_shifting", "why": "Message 4 turns it back."}]},
                      {"id": "p2", "source": "sample", "messages": MSGS, "a": {"I": 3, "tox": [], "hr": []}, "b": {"I": 3, "tox": [], "hr": []}}])
        s, lib, _ = self.call("GET", "/api/teach/patterns", headers=th); self.assertEqual(len(lib["patterns"]), 39)
        self.assertEqual({"key", "name", "definition", "short", "steps"} <= set(lib["patterns"][0]), True)
        self.assertEqual(self.call("POST", "/api/teach/pattern", {"item": "p1", "patterns": "none"}, headers=th)[0], 400)            # marks not answered yet
        self.assertEqual(self.call("POST", "/api/teach/pattern", {"item": "p1", "patterns": ["pressure_loop"]}, headers={})[0], 401)
        for i in ("p1", "p2"):
            self.assertEqual(self.call("POST", "/api/teach/answer", {"item": i, "block": "tie", "choice": "a"}, headers=th)[0], 200)
        s, d, _ = self.call("POST", "/api/teach/pattern", {"item": "p2", "patterns": "none"}, headers=th)
        self.assertEqual(s, 400); self.assertIn("T, an I and an E", d["error"])                      # a single mark is not a pattern
        self.assertEqual(self.call("POST", "/api/teach/pattern", {"item": "p1", "patterns": ["no_such"]}, headers=th)[0], 400)
        self.assertEqual(self.call("POST", "/api/teach/pattern", {"item": "nope", "patterns": "none"}, headers=th)[0], 404)
        self.assertEqual(self.call("POST", "/api/teach/pattern", {"item": "p1", "patterns": ["pressure_loop"]}, headers=th)[0], 200)
        s, d, _ = self.call("GET", "/api/teach/item/p1", headers=th)
        self.assertEqual(d["item"]["my_pattern"], ["pressure_loop"]); self.assertEqual(d["item"]["suggestions"][0]["pattern"], "blame_shifting")
        self.assertEqual(self.call("POST", "/api/teach/pattern/undo", {"item": "p1"}, headers=th)[0], 200)
        self.assertIsNone(self.call("GET", "/api/teach/item/p1", headers=th)[1]["item"]["my_pattern"])

    def test_known_answers_stay_on_the_server_and_show_only_to_the_owner(self):
        th = self.teacher(); h = self.owner()
        gold = {"tie": {"T": 2, "I": 4, "E": 6}, "th": {"tox": [6], "hr": []}}
        self.load(h, [{"id": "g1", "source": "sample", "messages": MSGS, "a": A, "b": B, "gold": gold}, {"id": "o1", "source": "sample", "messages": MSGS, "a": A, "b": B}])
        for p in ("/api/teach/next", "/api/teach/list", "/api/teach/item/g1"):
            s, body = self.get_text(p, th); self.assertNotIn("gold", body, p)                        # a rater cannot tell a known-answer chat
        s, body = self.get_text("/api/teach/item/g1", h); self.assertNotIn('"gold"', body); self.assertIn('"is_gold": true', body)    # the owner sees the flag, never a copy of the answer
        self.assertEqual(self.call("POST", "/api/teach/gold", {"item": "o1", "gold": gold}, headers=th)[0], 404)
        self.assertEqual(self.call("POST", "/api/teach/gold", {"item": "o1", "gold": {"tie": {"T": 99}}}, headers=h)[0], 400)
        s, d, _ = self.call("POST", "/api/teach/gold", {"item": "o1", "gold": gold}, headers=h); self.assertEqual((s, d["gold_items"]), (200, 2))
        s, d, _ = self.call("POST", "/api/teach/gold", {"item": "o1", "gold": None}, headers=h); self.assertEqual(d["gold_items"], 1)
        self.assertEqual(self.call("POST", "/api/teach/gold", {"item": "zzz", "gold": gold}, headers=h)[0], 404)
        self.assertEqual(self.call("POST", "/api/teach/gold", {"item": "o1", "mine": True}, headers=h)[0], 400)          # the owner has not answered it yet
        self.call("POST", "/api/teach/answer", {"item": "o1", "block": "tie", "choice": "a"}, headers=h)
        self.call("POST", "/api/teach/answer", {"item": "o1", "block": "th", "choice": "a"}, headers=h)
        self.call("POST", "/api/teach/pattern", {"item": "o1", "patterns": ["tit_for_tat"]}, headers=h)
        s, d, _ = self.call("POST", "/api/teach/gold", {"item": "o1", "mine": True}, headers=h); self.assertEqual((s, d["gold_items"]), (200, 2))
        self.assertEqual(TS.get_item("o1")["gold"], {"tie": {"T": 2, "I": 4, "E": 6}, "th": {"tox": [6], "hr": [], "de": []}, "pattern": ["tit_for_tat"]})
        self.assertTrue(self.call("GET", "/api/teach/item/o1", headers=h)[1]["item"]["is_gold"])                       # the owner sees it
        self.assertNotIn("is_gold", self.call("GET", "/api/teach/item/o1", headers=th)[1]["item"])                     # a rater does not
        self.call("POST", "/api/teach/answer", {"item": "g1", "block": "tie", "choice": "a"}, headers=th)
        self.call("POST", "/api/teach/answer", {"item": "g1", "block": "th", "choice": "a"}, headers=th)
        s, d, _ = self.call("GET", "/api/teach/dashboard", headers=h)
        scored = [x["gold"] for x in d["raters"] if x["gold"]]                                                         # the rater on g1 and the owner on o1
        self.assertEqual([(g["tie_n"], g["tie_ok"]) for g in scored], [(1, 1), (1, 1)])

    def test_dashboard_models_and_export_fields(self):
        import teach_dash as D
        th = self.teacher(); h = self.owner()
        self.load(h, [{"id": f"d{i}", "source": "sample", "messages": MSGS, "a": A, "b": B} for i in range(4)])
        for i in range(4):
            self.call("POST", "/api/teach/answer", {"item": f"d{i}", "block": "tie", "choice": "a"}, headers=th)
            self.call("POST", "/api/teach/answer", {"item": f"d{i}", "block": "tie", "choice": "b"}, headers=h)
        D.MODELS_PATH = os.path.join(os.environ["HERMIT_DATA"], "no_such_models.json")
        s, d, _ = self.call("GET", "/api/teach/dashboard", headers=h); self.assertEqual(s, 200)
        self.assertEqual(d["models"], {"found": False, "models": []})                                 # no invented numbers
        self.assertEqual(len(d["raters"]), 2); self.assertEqual(d["pairs"][0]["tie"]["shared"], 4); self.assertTrue(d["pairs"][0]["tie"]["low_n"])
        self.assertEqual(d["disagreement_count"], 4); self.assertNotIn("@", json.dumps(d))
        D.MODELS_PATH = os.path.join(os.environ["HERMIT_DATA"], "models.json")
        with open(D.MODELS_PATH, "w") as f: json.dump([{"version": "v1", "n_train_chats": 50, "report": {"T_exact": 0.5}}], f)
        self.assertEqual(self.call("GET", "/api/teach/models", headers=h)[1]["models"][0]["report"]["T_exact"], 50.0)
        os.remove(D.MODELS_PATH)
        status, body = self.get_text("/api/teach/export/train", h)
        status2, body2 = self.get_text("/api/teach/export/heldout", h)
        rows = [json.loads(x) for x in (body + body2).splitlines() if x]
        self.assertTrue(rows and all(len(r["rater_ids"]) == r["answers"] and "patterns" in r for r in rows))
        self.assertNotIn("@", body + body2)

    def test_page_assets_follow_the_security_policy(self):
        import re
        web = os.path.join(config.ROOT, "web")
        html = open(os.path.join(web, "teach.html")).read()
        self.assertNotRegex(html, r"<script(?![^>]*\bsrc=)"); self.assertNotIn("style=", html); self.assertNotRegex(html, r"<style")
        js = open(os.path.join(web, "teach.js")).read()
        self.assertNotIn("style=", js, "inline styles are blocked by the page security policy")
        self.assertEqual(self.call("GET", "/teach.js")[0], 200); self.assertEqual(self.call("GET", "/teach.css")[0], 200)
        # every piece of chat text is escaped before it reaches the page
        self.assertIn("esc(m.text)", js); self.assertIn("esc(m.who)", js)


if __name__ == "__main__":
    unittest.main()
