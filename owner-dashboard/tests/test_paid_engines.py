"""A licensed customer chooses a paid engine the owner ticked for them, and pays for what it used. A pretend engine stands in; no key, no real model, no money."""
import json, os, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_hermit_gateway import T as Gate, SEEN, FakeEngine, RESULT
import engine_connector, gateway, licensing as L, store

USED = {"model": "claude-haiku-5-5", "calls": 9, "tokens_in": 2_000_000, "tokens_out": 1_000_000}
OPTIONS = {"engines": [{"key": "rules", "available": True}, {"key": "anthropic", "available": True}, {"key": "openai", "available": False}], "families": ["hermit"]}
PICK = {"key": "anthropic", "model": "claude-haiku-5-5", "consent_cloud": True}
TYPES = []


class PaidEngine(FakeEngine):
    def _go(self, method):
        p = self.path.split("?")[0]
        if p == "/api/sources/up_src00001/analyse": TYPES.append(self.headers.get("Content-Type"))
        if p in ("/api/options", "/api/jobs/job_user0001", "/api/jobs/job_src00001"):
            SEEN.append((method, self.path, b""))
            return self._out(OPTIONS if p == "/api/options" else {"state": "done", "result": RESULT, "usage": USED})
        return super()._go(method)


class Paid(Gate):
    @classmethod
    def setUpClass(cls):
        super().setUpClass(); cls.eng.RequestHandlerClass = PaidEngine
        cls.old_every = gateway.WATCH_EVERY

    def setUp(self):
        super().setUp(); gateway.JOB_BILL.clear(); gateway.WATCH_EVERY = 30.0      # the server's own follower stays out of the way unless a test wants it

    def tearDown(self): gateway.WATCH_EVERY = self.old_every

    def customer(self, name, models=("claude-haiku-5-5", "gpt-5"), status="Active"):
        oid, code = self.org(name, status); store.add_workplace(oid, "Main")
        with L._db() as c:
            L.ensure_license(oid, c); c.execute("UPDATE licenses SET engine_models=? WHERE org_id=?", (json.dumps(list(models)), oid))
        store.set_org_limits(oid, status=status)
        return oid, self.signin(code)

    def upload(self, ck):
        s, d, _ = self.call("POST", "/api/upload", headers=ck, raw=b"--b\r\nfile\r\n--b--"); self.assertEqual(s, 200, d)

    def run_with(self, ck, engine):
        return self.call("POST", "/api/analyse", {"upload_id": "up_user0001", "timeframe": {"mode": "all"}, "engine": engine}, ck)

    def usage(self, oid):
        with store.db() as c:
            return [dict(r) for r in c.execute("SELECT u.service, u.model, u.calls, u.tokens_in, u.tokens_out FROM usage u JOIN workplaces w ON w.id=u.workplace_id WHERE w.org_id=?", (oid,)).fetchall()]

    def sent(self, path):
        return json.loads([b for m, p, b in SEEN if p == path and m == "POST"][-1])

    def test_only_ticked_engines_with_a_key_of_a_billed_organization_are_offered(self):
        oid, ck = self.customer("Paid Co")
        s, d, _ = self.call("GET", "/api/options", headers=ck)
        self.assertEqual([c["model"] for c in d["choices"]], ["claude-haiku-5-5"]); self.assertTrue(d["hosted"]); self.assertFalse(d["may_pick"])      # gpt-5 is ticked, but there is no OpenAI key
        self.assertEqual((d["choices"][0]["price_in"], d["choices"][0]["price_out"]), (0.1, 0.5))
        _, trial = self.customer("Trial Co", status="Trial")
        self.assertEqual(self.call("GET", "/api/options", headers=trial)[1]["choices"], [])                                       # a trial is not billed, so it is offered no paid engine
        _, none = self.customer("Unticked Co", models=())
        self.assertEqual(self.call("GET", "/api/options", headers=none)[1]["choices"], [])

    def test_a_pick_is_refused_when_it_is_not_theirs_and_nothing_is_read(self):
        _, ck = self.customer("Refuse Co"); self.upload(ck)
        self.assertEqual(self.run_with(ck, {**PICK, "consent_cloud": False})[0], 400)
        self.assertEqual(self.run_with(ck, {**PICK, "model": "claude-sonnet-5-5"})[0], 403)
        self.assertEqual(self.run_with(ck, {**PICK, "key": "openai", "model": "gpt-5"})[0], 403)
        _, trial = self.customer("Refuse Trial Co", status="Trial"); self.upload(trial)
        self.assertEqual(self.run_with(trial, PICK)[0], 403)
        self.assertFalse([x for x in SEEN if x[1] == "/api/analyse"])

    def test_a_paid_read_is_billed_once_with_its_tokens(self):
        oid, ck = self.customer("Bill Co"); self.upload(ck)
        self.assertEqual(self.run_with(ck, PICK)[0], 200)
        self.assertEqual(self.sent("/api/analyse")["engine"], {"key": "anthropic", "model": "claude-haiku-5-5", "reader": "hermit", "consent_cloud": True})
        for _ in range(3): self.assertEqual(self.call("GET", "/api/jobs/job_user0001", headers=ck)[0], 200)
        self.assertEqual(self.usage(oid), [{"service": "anthropic_api", "model": "claude-haiku-5-5", "calls": 9, "tokens_in": 2_000_000, "tokens_out": 1_000_000}])
        line = next(x for x in store.billing()["organizations"] if x["name"] == "Bill Co")
        self.assertEqual((line["report"]["ai_cost_cents"], line["report"]["messages"]), (70, 12))                                      # 2M in at $0.10 + 1M out at $0.50

    def test_the_server_bills_a_paid_read_even_when_the_page_never_asks_again(self):
        oid, ck = self.customer("Closed Co"); self.upload(ck); gateway.WATCH_EVERY = 0.05
        self.assertEqual(self.run_with(ck, PICK)[0], 200)
        for _ in range(100):
            if self.usage(oid): break
            time.sleep(0.05)
        self.assertEqual([u["tokens_in"] for u in self.usage(oid)], [2_000_000])

    def test_a_source_of_the_analytics_window_is_read_and_billed_the_same_way(self):
        oid, ck = self.customer("Source Co")
        self.call("POST", "/api/sources/upload", headers=ck, raw=b"x")
        self.assertEqual(self.call("POST", "/api/sources/up_src00001/analyse", {"engine": PICK}, ck)[0], 200)
        self.assertEqual(self.sent("/api/sources/up_src00001/analyse")["engine"]["model"], "claude-haiku-5-5")
        self.call("GET", "/api/jobs/job_src00001", headers=ck)
        self.assertEqual([u["service"] for u in self.usage(oid)], ["anthropic_api"])

    def test_a_source_run_pressed_with_no_engine_picked_reaches_the_engine_as_json(self):
        _, ck = self.customer("Plain Co"); self.call("POST", "/api/sources/upload", headers=ck, raw=b"x"); TYPES.clear()
        self.assertEqual(self.call("POST", "/api/sources/up_src00001/analyse", headers=ck)[0], 200)
        self.assertEqual(TYPES, ["application/json"])


for _n in [n for n in dir(Gate) if n.startswith("test_")]: setattr(Paid, _n, None)      # the gateway's own tests run in their own module
del Gate

if __name__ == "__main__":
    unittest.main()
