"""'Add to Teach queue' in the Hermit app: /api/teach/from-app. Fake engine, fake chats, no network."""
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_teach_upload as U
from test_teach_upload import FakeEngine, chat_file, HOT, CALM, THREAT
import config, teach_store as TS, teach_reading as R, teach_routes as TR

APP = "http://127.0.0.1:8795"


def msgs_of(blocks):
    return [{"who": m["who"], "text": m["text"], "at": m["at"]} for m in U.parse(chat_file(blocks))]


class FromApp(U.Upload):
    def post_app(self, h, body, origin=None):
        return self.call("POST", "/api/teach/from-app", body, headers={**h, **({"Origin": origin} if origin else {})})

    def go(self, h, blocks=((1, HOT),), **kw):
        s, d, r = self.post_app(h, {"rights": True, "messages": msgs_of(blocks), **kw}); self.assertEqual(s, 200, d)
        return self.wait(d["job"], h)

    def test_only_the_signed_in_owner_may_send(self):
        owner, teacher = self.sign_in("owner@example.com", self.secret), self.sign_in("teacher@example.com", self.tsec)
        body = {"rights": True, "messages": msgs_of([(1, HOT)])}
        self.assertEqual(self.post_app({}, body)[0], 401)
        self.assertEqual(self.post_app(teacher, body)[0], 404)
        self.assertEqual(self.post_app(owner, {"messages": body["messages"]})[0], 400)           # no rights tick
        self.assertEqual(self.post_app(owner, {"rights": True, "messages": []})[0], 400)
        self.assertEqual(self.post_app(owner, {"rights": True, "messages": [{"who": 1}]})[0], 400)
        self.assertEqual(self.post_app(owner, body, origin=APP)[0], 403)                          # a cross-origin page cannot call it, even the app
        self.assertEqual(self.call("GET", "/api/teach/list", headers=owner)[1]["items"], [])

    def test_a_chat_from_the_app_is_masked_read_by_two_readers_and_queued_as_real_with_consent(self):
        owner = self.sign_in("owner@example.com", self.secret)
        j = self.go(owner, ((1, HOT), (2, CALM)))
        self.assertEqual(j["state"], "done", j); self.assertEqual((j["reader_a"], j["reader_b"]), ("ollama", "rules"))      # Claude is off by default
        self.assertEqual(j["added"], j["differ"] + j["agreed_in_sample"]); self.assertGreaterEqual(j["differ"], 1)
        self.assertTrue(all("consent_cloud" not in k for k in FakeEngine.state["keys"]))
        with TS.db() as c: rows = [dict(r) for r in c.execute("SELECT id, source, consent, messages, held_out FROM items")]
        self.assertEqual({r["source"] for r in rows}, {"real"}); self.assertEqual({r["consent"] for r in rows}, {1})
        self.assertNotIn("Ann", json.dumps(rows)); self.assertNotIn("Bob", json.dumps(rows))
        self.assertIsInstance(j["messages"], int); self.assertNotIn("Ann", json.dumps(j))                 # the job answer has numbers only
        self.assertEqual(FakeEngine.state["uploads"], {})

    def test_claude_only_when_ticked(self):
        owner = self.sign_in("owner@example.com", self.secret)
        self.assertEqual(self.go(owner, claude=True)["reader_b"], "claude")
        self.assertTrue(any(k["key"] == "claude_cli" and k.get("consent_cloud") is True for k in FakeEngine.state["keys"]))

    def test_sending_the_same_chat_twice_adds_nothing_and_keeps_held_out(self):
        owner = self.sign_in("owner@example.com", self.secret)
        first = self.go(owner, ((1, HOT), (2, CALM), (3, THREAT)))
        with TS.db() as c: before = {r["id"]: r["held_out"] for r in c.execute("SELECT id, held_out FROM items")}
        self.assertEqual(len(before), first["added"])
        second = self.go(owner, ((1, HOT), (2, CALM), (3, THREAT)))
        with TS.db() as c: after = {r["id"]: r["held_out"] for r in c.execute("SELECT id, held_out FROM items")}
        self.assertEqual(before, after); self.assertEqual(second["added"], 0)
        self.assertTrue(all(h == int(R.held_out(i)) for i, h in after.items()))                 # held out is decided by the id and never flips

    def test_the_same_chat_from_a_file_and_from_the_app_is_one_set_of_windows(self):
        owner = self.sign_in("owner@example.com", self.secret)
        f = self.wait(self.up(chat_file([(1, HOT), (2, CALM)]), owner)[1]["job"], owner); self.assertEqual(f["state"], "done")
        with TS.db() as c: n = c.execute("SELECT COUNT(*) FROM items").fetchone()[0]
        self.go(owner, ((1, HOT), (2, CALM)), claude=True)
        with TS.db() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM items").fetchone()[0], n)

    def test_a_window_with_new_messages_is_a_new_item(self):
        owner = self.sign_in("owner@example.com", self.secret)
        self.go(owner, ((1, HOT),))
        with TS.db() as c: n = c.execute("SELECT COUNT(*) FROM items").fetchone()[0]
        j = self.go(owner, ((1, HOT[:-1] + [("Bob", "bye now")]),))
        with TS.db() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM items").fetchone()[0], n + j["added"]); self.assertGreaterEqual(j["added"], 1)

    def test_errors_say_what_is_wrong(self):
        owner = self.sign_in("owner@example.com", self.secret)
        FakeEngine.state.update(ollama=False)
        j = self.go(owner, claude=False); self.assertEqual(j["state"], "failed"); self.assertIn("No reader is available", j["error"])
        s, d, _ = self.post_app(owner, {"rights": True, "messages": [{"who": "A", "text": "hi", "at": None}] * 2})
        self.assertEqual(self.wait(d["job"], owner)["error"], "No chat in the file has 4 messages or more.")

    def test_no_cross_origin_access_and_the_page_learns_which_app_origins_to_trust(self):
        owner, teacher = self.sign_in("owner@example.com", self.secret), self.sign_in("teacher@example.com", self.tsec)
        s, _, r = self.call("OPTIONS", "/api/teach/from-app", headers={"Origin": APP}); self.assertNotEqual(s, 204)
        s, d, r = self.post_app(owner, {"rights": True, "messages": msgs_of([(1, HOT)])}, origin=None); self.assertEqual(s, 200)
        self.assertIsNone(r.getheader("Access-Control-Allow-Origin")); self.assertNotIn(config.INGEST_KEY, json.dumps(d))
        self.wait(d["job"], owner)
        me = self.call("GET", "/api/teach/me", headers=owner)[1]; self.assertIn(APP, me["app_origins"])
        self.assertEqual(self.call("GET", "/api/teach/me", headers=teacher)[1]["app_origins"], [])
        for f in ("teach_from_app.js", "teach.html"):
            body = self.call("GET", "/" + f)[1]
            self.assertNotIn(config.INGEST_KEY.encode(), body if isinstance(body, bytes) else json.dumps(body).encode())


del U.Upload                                                                                  # run only the subclass's own tests plus the inherited ones once
if __name__ == "__main__": unittest.main()
