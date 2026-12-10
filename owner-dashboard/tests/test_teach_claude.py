"""Claude login as the second reader (docs/TEACH_CLAUDE_API.md): /api/teach/from-app/begin and /api/teach/from-app/claude. Fake engine (Ollama only for reader A), fake chats, no network.
The app's readings are made here with the fake engine's Claude reading, in the engine-shaped form the app sends."""
import copy, datetime as dt, json, os, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_teach_upload as U
from test_teach_upload import FakeEngine, chat_file, HOT, CALM, THREAT, reading, Upload as _Upload
import config, teach_store as TS, teach_ingest as I, teach_reading as R, teach_routes as TR

APP = "http://127.0.0.1:8795"


def msgs_of(blocks):
    return [{"who": m["who"], "text": m["text"], "at": m["at"]} for m in U.parse(chat_file(blocks))]


def many_windows(n):
    """n windows of 4 messages each, four hours apart."""
    base, out = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc), []
    for k in range(n):
        for i in range(4):
            out.append({"who": "Ann" if i % 2 == 0 else "Bob", "text": f"w{k} m{i}", "at": (base + dt.timedelta(hours=4 * k, minutes=i)).isoformat()})
    return out


class TeachClaude(_Upload):
    def setUp(self):
        super().setUp(); I.APP_STATE.clear(); self._wait = I.CLAUDE_WAIT

    def tearDown(self):
        I.CLAUDE_WAIT = self._wait

    def begin(self, h, blocks=((1, HOT),), body=None, origin=None):
        b = body if body is not None else {"rights": True, "messages": msgs_of(blocks)}
        return self.call("POST", "/api/teach/from-app/begin", b, headers={**h, **({"Origin": origin} if origin else {})})

    def claude(self, h, job, results, origin=None):
        return self.call("POST", "/api/teach/from-app/claude", {"job_id": job, "results": results}, headers={**h, **({"Origin": origin} if origin else {})})

    def read_all(self, windows, key="claude_cli"):
        """What the app sends: the engine-shaped reading of every window, numbered 1..n."""
        return [{"id": w["id"], "result": reading([{"text": m["text"]} for m in w["messages"]], key)} for w in windows]

    def a_done(self, jid, h, n):
        for _ in range(200):
            d = self.call("GET", f"/api/teach/upload/{jid}", headers=h)[1]
            if d.get("a_done", 0) >= n or d["state"] in ("failed", "cancelled"): return d
            time.sleep(0.05)
        self.fail("reader A did not finish")

    def items(self):
        with TS.db() as c: return [TS._row(r) for r in c.execute("SELECT * FROM items")]

    # ---- begin
    def test_only_the_signed_in_owner_may_begin_and_the_rules_of_from_app_hold(self):
        owner, teacher = self.sign_in("owner@example.com", self.secret), self.sign_in("teacher@example.com", self.tsec)
        body = {"rights": True, "messages": msgs_of([(1, HOT)])}
        self.assertEqual(self.begin({}, body=body)[0], 401)
        self.assertEqual(self.begin(teacher, body=body)[0], 404)
        self.assertEqual(self.begin(owner, body={"messages": body["messages"]})[0], 400)         # no rights tick
        self.assertEqual(self.begin(owner, body={"rights": True, "messages": []})[0], 400)
        self.assertEqual(self.begin(owner, body={"rights": True, "messages": [{"who": 1}]})[0], 400)
        self.assertEqual(self.begin(owner, body=body, origin=APP)[0], 403)                        # a cross-origin page cannot call it
        self.assertEqual(self.begin(owner, body={"rights": True, "messages": [{"who": "A", "text": "hi", "at": None}] * 2})[0], 400)   # no window of 4 messages
        self.assertEqual(self.call("GET", "/api/teach/list", headers=owner)[1]["items"], []); self.assertEqual(FakeEngine.state["keys"], [])

    def test_begin_hands_back_masked_windows_and_reader_a_runs_alone(self):
        owner = self.sign_in("owner@example.com", self.secret)
        s, d, r = self.begin(owner, ((1, HOT), (2, CALM))); self.assertEqual(s, 202, d)
        self.assertEqual(d["reader_a"], "ollama"); self.assertEqual(len(d["windows"]), 2)
        self.assertEqual({k for w in d["windows"] for m in w["messages"] for k in m}, {"who", "text", "t"})
        self.assertNotIn("Ann", json.dumps(d)); self.assertNotIn("Bob", json.dumps(d))             # masked before it leaves
        self.assertIsNone(r.getheader("Access-Control-Allow-Origin")); self.assertNotIn(config.INGEST_KEY, json.dumps(d))
        j = self.a_done(d["job_id"], owner, 2)
        self.assertEqual((j["state"], j["step"], j["reader_a"], j["reader_b"], j["windows"]), ("reading", "waiting_claude", "ollama", "claude", 2))
        self.assertEqual({k["key"] for k in FakeEngine.state["keys"]}, {"ollama"})                  # the Master never calls Claude itself
        self.assertNotIn("Ann", json.dumps(j)); self.assertNotIn("windows_text", j); self.assertEqual(self.items(), [])   # nothing stored before the readings come
        self.assertEqual(FakeEngine.state["uploads"], {})

    def test_a_chat_that_is_in_the_queue_already_needs_nothing(self):
        owner = self.sign_in("owner@example.com", self.secret)
        s, d, _ = self.call("POST", "/api/teach/from-app", {"rights": True, "messages": msgs_of([(1, HOT), (2, CALM)])}, headers=owner); self.assertEqual(s, 200)
        self.wait(d["job"], owner); n = len(self.items())
        s, d, _ = self.begin(owner, ((1, HOT), (2, CALM)))
        self.assertEqual((s, d["already_in_queue"], d["duplicates"]), (200, True, 2)); self.assertNotIn("job_id", d)
        self.assertEqual(len(self.items()), n)

    def test_no_ollama_is_a_clear_409_before_anything_is_sent(self):
        owner = self.sign_in("owner@example.com", self.secret); FakeEngine.state.update(ollama=False)
        s, d, _ = self.begin(owner); self.assertEqual(s, 409); self.assertIn("No reader is available", d["error"]); self.assertEqual(TR._JOBS, {})

    def test_too_many_windows_is_refused_with_a_plain_message(self):
        owner = self.sign_in("owner@example.com", self.secret)
        s, d, _ = self.begin(owner, body={"rights": True, "messages": many_windows(I.MAX_APP_WINDOWS + 1)}); self.assertEqual(s, 400); self.assertIn("200", d["error"])
        s, d, _ = self.begin(owner, body={"rights": True, "messages": many_windows(I.MAX_APP_WINDOWS)}); self.assertEqual(s, 202); self.assertEqual(len(d["windows"]), 200)
        self.call("POST", f"/api/teach/upload/{d['job_id']}/cancel", {}, headers=owner)

    def test_one_import_at_a_time(self):
        owner = self.sign_in("owner@example.com", self.secret)
        s, d, _ = self.begin(owner); self.assertEqual(s, 202)
        self.assertEqual(self.begin(owner)[0], 409)                                                  # the first is still waiting for Claude
        self.assertEqual(self.call("POST", "/api/teach/from-app", {"rights": True, "messages": msgs_of([(1, HOT)])}, headers=owner)[0], 409)
        self.call("POST", f"/api/teach/upload/{d['job_id']}/cancel", {}, headers=owner)

    # ---- claude
    def test_the_apps_readings_become_reader_b_and_the_chat_is_queued(self):
        owner = self.sign_in("owner@example.com", self.secret)
        s, d, _ = self.begin(owner, ((1, HOT), (2, CALM), (3, THREAT))); self.assertEqual(s, 202)
        res = self.read_all(d["windows"]); self.a_done(d["job_id"], owner, 3)
        s, a, _ = self.claude(owner, d["job_id"], res); self.assertEqual((s, a["job_id"]), (202, d["job_id"]))
        j = self.wait(d["job_id"], owner); self.assertEqual(j["state"], "done", j)
        self.assertEqual((j["reader_a"], j["reader_b"], j["b_done"], j["skipped_unread"]), ("ollama", "claude", 3, 0))
        self.assertEqual(j["added"], j["differ"] + j["agreed_in_sample"]); self.assertGreaterEqual(j["differ"], 1)
        its = self.items(); self.assertEqual(len(its), j["added"]); self.assertEqual({(i["reader_a"], i["reader_b"], i["source"], i["consent"]) for i in its}, {("ollama", "claude", "real", 1)})
        by_id = {w["id"]: w for w in d["windows"]}
        for it in its:                                                                               # B is exactly what marks_from_result gives for the app's reading; A is the engine's
            w = by_id[it["id"]]; n = len(w["messages"]); texts = [{"text": m["text"]} for m in w["messages"]]
            nod = lambda m: {k: v for k, v in m.items() if k != "de"}                                  # the store adds an empty de-escalation list
            self.assertEqual(nod(it["b"]), R.marks_from_result(reading(texts, "claude_cli"), n))
            self.assertEqual(nod(it["a"]), R.marks_from_result(reading(texts, "ollama"), n))
            self.assertEqual(it["stages"], [bm["stage"] for bm in reading(texts, "claude_cli")["fem"]["exchange_results"][0]["loud"]["by_message"]])
        self.assertTrue(any(i["b"].get("hr") for i in its))                                          # the High Risk act only Claude saw (THREAT) is in B
        self.assertNotIn("Ann", json.dumps(its)); self.assertNotIn("Bob", json.dumps(its)); self.assertNotIn("Ann", json.dumps(j))
        self.assertTrue(all(k["key"] == "ollama" for k in FakeEngine.state["keys"]))
        st = I.APP_STATE[d["job_id"]]; self.assertEqual((st["wins"], st["a"], st["results"]), ([], {}, None))   # nothing of the chat stays in memory

    def test_a_window_the_app_could_not_read_is_left_out_and_counted(self):
        owner = self.sign_in("owner@example.com", self.secret)
        s, d, _ = self.begin(owner, ((1, HOT), (2, CALM), (3, THREAT))); res = self.read_all(d["windows"])[:1]
        self.assertEqual(self.claude(owner, d["job_id"], res)[0], 202)
        j = self.wait(d["job_id"], owner); self.assertEqual((j["state"], j["skipped_unread"], j["b_done"]), ("done", 2, 1))
        self.assertTrue({i["id"] for i in self.items()} <= {res[0]["id"]})
        j2 = self.call("POST", "/api/teach/from-app/begin", {"rights": True, "messages": msgs_of([(1, HOT)])}, headers=owner)   # an empty answer is allowed too
        self.assertIn(j2[0], (200, 202))

    def test_a_bad_reading_stores_nothing_and_the_job_keeps_waiting(self):
        owner = self.sign_in("owner@example.com", self.secret)
        s, d, _ = self.begin(owner, ((1, HOT), (2, CALM))); good = self.read_all(d["windows"]); jid = d["job_id"]
        bad = [lambda r: r[0].update(id="w" + "0" * 24), lambda r: r.__setitem__(1, copy.deepcopy(r[0])),                                  # an id that is not in the job; the same id twice
               lambda r: r[0].update(result="x"), lambda r: r[0].update(result={"fem": {"exchange_results": [{"loud": {"by_message": [{"n": 999, "stage": 1}]}}]}}),   # not a dict; n out of range
               lambda r: r[0].update(result={"fem": {"exchange_results": [{"loud": {"by_message": [{"n": 1, "stage": 9}]}}]}}),                # stage out of range
               lambda r: r[0].update(result={"safety": {"tem": {"matches": [{"n": 1, "stage": 2, "hr": "yes"}]}}}),                            # hr not a boolean
               lambda r: r[0].update(result={"pad": "x" * (I.MAX_RESULT_BYTES + 10)})]                                                         # too large
        for f in bad:
            r = copy.deepcopy(good); f(r)
            self.assertEqual(self.claude(owner, jid, r)[0], 400, r)
        self.assertEqual(self.claude(owner, jid, "nope")[0], 400)
        self.assertEqual(self.items(), []); self.assertEqual(TR._JOBS[jid]["step"], "waiting_claude")
        self.assertEqual(self.claude(owner, jid, good)[0], 202)                                      # the job was not spoiled by the bad tries
        self.assertEqual(self.wait(jid, owner)["state"], "done")

    def test_extra_fields_in_a_reading_are_ignored(self):
        owner = self.sign_in("owner@example.com", self.secret)
        s, d, _ = self.begin(owner, ((1, THREAT),)); res = self.read_all(d["windows"]); res[0]["result"]["secret_text"] = "Ann said x"; res[0]["result"]["fem"]["extra"] = {"a": 1}
        self.assertEqual(self.claude(owner, d["job_id"], res)[0], 202); self.assertEqual(self.wait(d["job_id"], owner)["state"], "done")
        self.assertNotIn("secret_text", json.dumps(self.items()))

    def test_unknown_job_is_404_a_second_send_is_409_and_only_the_owner_may_send(self):
        owner, teacher = self.sign_in("owner@example.com", self.secret), self.sign_in("teacher@example.com", self.tsec)
        s, d, _ = self.begin(owner); res = self.read_all(d["windows"]); jid = d["job_id"]
        self.assertEqual(self.claude(owner, "nope", res)[0], 404); self.assertEqual(self.claude(owner, None, res)[0], 404)
        self.assertEqual(self.claude({}, jid, res)[0], 401); self.assertEqual(self.claude(teacher, jid, res)[0], 404)
        self.assertEqual(self.claude(owner, jid, res, origin=APP)[0], 403)
        self.assertEqual(self.claude(owner, jid, res)[0], 202)
        self.assertEqual(self.claude(owner, jid, res)[0], 409)
        self.wait(jid, owner); self.assertEqual(self.claude(owner, jid, res)[0], 409)                # a finished job takes nothing

    def test_a_job_that_waits_too_long_is_cancelled_with_a_reason(self):
        owner = self.sign_in("owner@example.com", self.secret); I.CLAUDE_WAIT = 0.4
        s, d, _ = self.begin(owner); j = self.wait(d["job_id"], owner)
        self.assertEqual((j["state"], j["error"]), ("cancelled", "The reading did not finish in time.")); self.assertEqual(self.items(), [])
        self.assertEqual(self.claude(owner, d["job_id"], self.read_all(d["windows"]))[0], 409)

    def test_cancel_works_while_the_app_is_reading(self):
        owner = self.sign_in("owner@example.com", self.secret)
        s, d, _ = self.begin(owner); self.assertEqual(self.call("POST", f"/api/teach/upload/{d['job_id']}/cancel", {}, headers=owner)[0], 200)
        self.assertEqual(self.wait(d["job_id"], owner)["state"], "cancelled"); self.assertEqual(self.items(), [])

    def test_the_same_chat_twice_adds_nothing_the_second_time_and_held_out_stays(self):
        owner = self.sign_in("owner@example.com", self.secret)
        for _ in range(2):
            s, d, _ = self.begin(owner, ((1, HOT), (2, CALM), (3, THREAT)))
            if s == 202:
                self.assertEqual(self.claude(owner, d["job_id"], self.read_all(d["windows"]))[0], 202); self.wait(d["job_id"], owner)
            else:
                self.assertEqual((s, d["already_in_queue"]), (200, True))
        ids = [i["id"] for i in self.items()]; self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(i["held_out"] == bool(R.held_out(i["id"])) for i in self.items()))

    def test_the_existing_routes_and_the_engine_claude_flag_are_unchanged(self):
        owner = self.sign_in("owner@example.com", self.secret)
        s, d, _ = self.call("POST", "/api/teach/from-app", {"rights": True, "claude": True, "messages": msgs_of([(1, HOT)])}, headers=owner)
        self.assertEqual(s, 200); j = self.wait(d["job"], owner); self.assertEqual((j["state"], j["reader_b"]), ("done", "claude"))
        self.assertTrue(any(k["key"] == "claude_cli" for k in FakeEngine.state["keys"]))              # the engine's Claude still works as before


for _n in dir(_Upload):                                  # the fixtures are inherited; the upload tests themselves are not run again here
    if _n.startswith("test_"): setattr(TeachClaude, _n, None)
del _Upload
if __name__ == "__main__": unittest.main()
