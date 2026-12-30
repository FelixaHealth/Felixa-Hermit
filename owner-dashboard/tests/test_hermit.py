import http.client, json, os, sys, tempfile, threading, time, unittest
os.environ["HERMIT_DATA"] = tempfile.mkdtemp(); os.environ["HERMIT_PORT"] = "0"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import auth, config, store, server, demo
from http.server import ThreadingHTTPServer

PW = "correct horse battery"

class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.secret = auth.new_totp_secret()
        store.put_owner("owner@example.com", auth.hash_password(PW), cls.secret)
        demo.seed()
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls): cls.httpd.shutdown()

    def call(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        h = {"Content-Type": "application/json", **(headers or {})}
        c.request(method, path, json.dumps(body) if body is not None else None, h)
        r = c.getresponse(); data = r.read(); c.close()
        try: data = json.loads(data)
        except Exception: pass
        return r.status, data, r

    def test_behaviour_numbers_round_trip(self):
        with store.db() as c: o, w = c.execute("SELECT o.id, w.name FROM workplaces w JOIN orgs o ON o.id=w.org_id LIMIT 1").fetchone()
        store.record_stats(o, w, 5, 1, 1, 0, 0, conflict=4, disagreement=7, peak_stage=3, resolved=2)
        wid = store.find_workplace(o, w)
        b = {x["label"]: x["count"] for x in store.results(o, wid)["behaviour"]}
        self.assertGreaterEqual(b["Conflict incidents"], 4); self.assertGreaterEqual(b["Disagreements"], 7); self.assertGreaterEqual(b["Highest stage (S0 to S4)"], 3)
        with self.assertRaises(ValueError): store.record_stats(o, w, 1, 0, 0, 0, 0, peak_stage=9)

    def login(self):
        auth._fails.clear(); store.set_totp_last("owner@example.com", 0)
        s, d, _ = self.call("POST", "/api/login", {"email": "owner@example.com", "password": PW}); self.assertEqual(d["step"], "code")
        code = auth._code(self.secret, int(time.time()) // 30)
        s, d, r = self.call("POST", "/api/login/code", {"ticket": d["ticket"], "code": code}); self.assertEqual(s, 200)
        return {"Cookie": r.getheader("Set-Cookie").split(";")[0]}

    def test_requires_sign_in(self):
        for p in ("/api/overview", "/api/me", "/api/orgs/northwind/workplaces"): self.assertEqual(self.call("GET", p)[0], 401)
        s, _, r = self.call("GET", "/"); self.assertEqual((s, r.getheader("Location")), (302, "login.html"))

    def test_wrong_password_and_rate_limit(self):
        auth._fails.clear()
        for _ in range(5): self.assertEqual(self.call("POST", "/api/login", {"email": "owner@example.com", "password": "nope"})[0], 401)
        self.assertEqual(self.call("POST", "/api/login", {"email": "owner@example.com", "password": PW})[0], 429)
        auth._fails.clear()

    def test_code_works_once(self):
        self.login()
        _, d, _ = self.call("POST", "/api/login", {"email": "owner@example.com", "password": PW})
        code = auth._code(self.secret, int(time.time()) // 30)
        self.assertEqual(self.call("POST", "/api/login/code", {"ticket": d["ticket"], "code": code})[0], 401)   # same code a second time
        auth._fails.clear()

    def test_code_cannot_be_reused_and_bad_code_refused(self):
        auth._fails.clear()
        _, d, _ = self.call("POST", "/api/login", {"email": "owner@example.com", "password": PW})
        self.assertEqual(self.call("POST", "/api/login/code", {"ticket": d["ticket"], "code": "000000"})[0], 401)
        self.assertEqual(self.call("POST", "/api/login/code", {"ticket": "junk", "code": "123456"})[0], 401)
        auth._fails.clear()

    def test_dashboard_numbers_and_services(self):
        h = self.login()
        s, d, _ = self.call("GET", "/api/overview", headers=h); self.assertEqual(s, 200)
        self.assertGreaterEqual(d["totals"]["organizations"], 4); self.assertGreater(d["totals"]["tokens"], 0); self.assertGreater(d["totals"]["cost"], 0)
        s, w, _ = self.call("GET", "/api/orgs/harbor/workplaces", headers=h)
        wid = w["workplaces"][0]["id"]
        s, r, _ = self.call("GET", f"/api/orgs/harbor/workplaces/{wid}/results", headers=h)
        labels = [x["label"] for x in r["usage"]["services"]]
        self.assertEqual(labels[0], "Hermit engine"); self.assertIn("Word rules", labels)
        self.assertEqual(next(x for x in r["usage"]["services"] if x["service"] == "word_rules")["role"], "Backup")
        self.assertFalse(any("claude login" in l.lower() or "cli" in l.lower() for l in labels))
        self.assertEqual(self.call("GET", f"/api/orgs/northwind/workplaces/{wid}/results", headers=h)[0], 404)   # workplace of another org

    def test_no_chat_text_anywhere(self):
        h = self.login(); blob = json.dumps(self.call("GET", "/api/overview", headers=h)[1])
        for key in ("message", "text", "content", "chat_text"): self.assertNotIn(f'"{key}"', blob)

    def test_ingest(self):
        k = {"X-Hermit-Key": config.INGEST_KEY}
        ok = {"org_id": "harbor", "workplace": "Support Desk", "service": "anthropic_api", "model": "claude-haiku-5-5", "calls": 1, "tokens_in": 1000, "tokens_out": 200}
        self.assertEqual(self.call("POST", "/api/usage", ok)[0], 401)
        self.assertEqual(self.call("POST", "/api/usage", ok, k)[0], 200)
        for bad in ({**ok, "service": "claude_cli"}, {**ok, "model": "nope"}, {**ok, "tokens_in": -1}, {**ok, "tokens_in": 1.5}, {**ok, "tokens_in": True}, {**ok, "workplace": "x"}, {**ok, "org_id": "zz"}):
            self.assertEqual(self.call("POST", "/api/usage", bad, k)[0], 400, bad)
        self.assertEqual(self.call("POST", "/api/stats", {"org_id": "harbor", "workplace": "Support Desk", "chats": 10, "low": 1}, k)[0], 200)

    def test_security_headers_and_static(self):
        s, _, r = self.call("GET", "/login.html"); self.assertEqual(s, 200)
        self.assertIn("default-src 'self'", r.getheader("Content-Security-Policy")); self.assertEqual(r.getheader("X-Frame-Options"), "DENY")
        for p in ("/server.py", "/../config.py", "/data/hermit.db", "/web/index.html"): self.assertEqual(self.call("GET", p)[0], 404)

    def test_cost_math(self):
        self.assertEqual(store._cost("claude-haiku-5-5", 1_000_000, 1_000_000, store.pricing()), 0.6)



def start_fake_engine():
    from http.server import BaseHTTPRequestHandler
    import engine_connector
    result = {"state": "done", "result": {"summary": {"messages_in_scope": 40, "messages_handoff": 2, "participants": ["A", "B", "C"], "secret": "x"},
              "levels": [{"level": i, "count": c} for i, c in zip(range(1, 6), (5, 3, 2, 1, 1))], "flags": [{"text": "PRIVATE CHAT TEXT"}]}}
    class P(BaseHTTPRequestHandler):
        def _j(s, o): b = json.dumps(o).encode(); s.send_response(200); s.send_header("Content-Length", str(len(b))); s.end_headers(); s.wfile.write(b)
        def do_GET(s): s._j({"engines": [{"key": "ollama", "available": True}, {"key": "rules", "available": True}]} if "options" in s.path else result)
        def do_POST(s):
            s.rfile.read(int(s.headers["Content-Length"])); s._j({"upload_id": "u1"} if "upload" in s.path else {"job_id": "j1"})
        def log_message(s, *a): pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), P); threading.Thread(target=srv.serve_forever, daemon=True).start()
    engine_connector.BASE = f"http://127.0.0.1:{srv.server_address[1]}"
    return srv


class FakeEngine(unittest.TestCase):
    """Felixa Hermit keeps numbers only from an engine result and drops the text."""
    def test_connector_records_numbers_only(self):
        import engine_connector; demo.seed()
        srv = start_fake_engine()
        n = engine_connector.analyse("harbor", "Support Desk", "c.txt", b"PRIVATE CHAT TEXT")
        srv.shutdown()
        self.assertEqual((n["chats"], n["low"], n["medium"], n["high"], n["held"], n["people"], n["engine"]), (40, 8, 2, 2, 2, 3, "hermit_engine"))
        with store.db() as c:
            dump = " ".join(str(tuple(r)) for t in ("stats", "usage", "workplaces", "orgs") for r in c.execute(f"SELECT * FROM {t}"))
        self.assertNotIn("PRIVATE", dump)


class Customers(T):
    """Each customer has their own login and sees only their own organization."""
    def invite(self, owner_h, org, email, role):
        s, d, _ = self.call("POST", f"/api/orgs/{org}/invites", {"email": email, "role": role}, owner_h); self.assertEqual(s, 200, d); return d

    def make_customer(self, org, email, role, pw="customer password 1"):
        d = self.invite(self.login(), org, email, role)
        tok = d["link"].split("token=")[1]
        s, i, _ = self.call("GET", f"/api/invite/{tok}"); self.assertEqual((s, i["email"]), (200, email))
        s, a, _ = self.call("POST", "/api/accept", {"token": tok, "password": pw}); self.assertEqual(s, 200)
        self.assertEqual(self.call("POST", "/api/accept", {"token": tok, "password": pw})[0], 404)       # a link works once
        return tok, a["secret"], pw

    def sign_in(self, email, secret, pw):
        auth._fails.clear(); store.set_totp_last(email, 0)
        _, d, _ = self.call("POST", "/api/login", {"email": email, "password": pw})
        s, _, r = self.call("POST", "/api/login/code", {"ticket": d["ticket"], "code": auth._code(secret, int(time.time()) // 30)}); self.assertEqual(s, 200)
        return {"Cookie": r.getheader("Set-Cookie").split(";")[0]}

    def test_customer_sees_only_own_org_and_no_money(self):
        _, sec, pw = self.make_customer("northwind", "admin@nw.test", "admin"); h = self.sign_in("admin@nw.test", sec, pw)
        s, me, _ = self.call("GET", "/api/me", headers=h); self.assertEqual((me["is_owner"], [o["id"] for o in me["orgs"]]), (False, ["northwind"]))
        s, o, _ = self.call("GET", "/api/overview", headers=h)
        self.assertEqual([x["id"] for x in o["organizations"]], ["northwind"]); self.assertEqual(o["totals"]["organizations"], 1)
        self.assertNotIn("tokens", json.dumps(o)); self.assertNotIn("cost", json.dumps(o))
        s, w, _ = self.call("GET", "/api/orgs/northwind/workplaces", headers=h); self.assertEqual(s, 200); self.assertNotIn("cost", json.dumps(w))
        s, r, _ = self.call("GET", f"/api/orgs/northwind/workplaces/{w['workplaces'][0]['id']}/results", headers=h)
        self.assertEqual(s, 200); blob = json.dumps(r)
        for word in ("tokens", "cost", "price", "claude", "gpt", "model"): self.assertNotIn(word, blob)
        # another organization is invisible
        hw = self.call("GET", "/api/orgs/harbor/workplaces", headers=h); self.assertEqual(hw[0], 404)
        hid = self.call("GET", "/api/orgs/northwind/workplaces", headers=self.login())[1]["workplaces"][0]["id"]
        self.assertEqual(self.call("GET", f"/api/orgs/harbor/workplaces/{hid}/results", headers=h)[0], 404)
        self.assertEqual(self.call("GET", "/api/engine", headers=h)[0], 404)

    def test_reader_switches_belong_to_the_owner_and_beat_the_environment(self):
        import engine_connector as ec
        for k in ("HERMIT_CLAUDE_LOGIN", "HERMIT_CODEX_LOGIN"): os.environ.pop(k, None)
        owner = self.login()
        self.assertEqual(self.call("GET", "/api/engine", headers=owner)[1]["switches"], {"claude_login": False, "codex_login": False})   # off until the owner says so
        self.assertEqual(self.call("POST", "/api/engine/switches", {"claude_login": True, "codex_login": True})[0], 404)               # not signed in
        _, sec, pw = self.make_customer("lakeview", "sw@lv.test", "admin"); cust = self.sign_in("sw@lv.test", sec, pw)
        self.assertEqual(self.call("POST", "/api/engine/switches", {"claude_login": True, "codex_login": True}, cust)[0], 404)         # a customer cannot
        self.assertEqual(self.call("POST", "/api/engine/switches", {"claude_login": "yes", "codex_login": True}, owner)[0], 400)      # real booleans only
        st, d, _ = self.call("POST", "/api/engine/switches", {"claude_login": False, "codex_login": True}, owner)
        self.assertEqual((st, d["switches"]), (200, {"claude_login": False, "codex_login": True}))
        self.assertEqual(self.call("GET", "/api/engine", headers=owner)[1]["engines"], {"hermit": True, "phantom": True})     # Default engines: both on until the owner says otherwise
        self.assertEqual(self.call("POST", "/api/engine/switches", {"claude_login": False, "codex_login": True, "phantom": "no"}, owner)[0], 400)
        st, d, _ = self.call("POST", "/api/engine/switches", {"claude_login": False, "codex_login": True, "phantom": False}, owner)
        self.assertEqual(self.call("GET", "/api/engine", headers=owner)[1]["engines"], {"hermit": True, "phantom": False})
        self.assertEqual((ec._claude_login_on(), ec._codex_login_on()), (False, True))
        os.environ["HERMIT_CLAUDE_LOGIN"] = "1"; os.environ["HERMIT_CODEX_LOGIN"] = "0"
        try: self.assertEqual((ec._claude_login_on(), ec._codex_login_on()), (False, True))                                           # the switch beats the variable
        finally: os.environ.pop("HERMIT_CLAUDE_LOGIN"); os.environ.pop("HERMIT_CODEX_LOGIN")
        with store.db() as c: self.assertTrue(c.execute("SELECT 1 FROM audit WHERE action='engine.switches'").fetchone())
        with store.db() as c: c.execute("DELETE FROM kv_settings WHERE key LIKE 'switch_%'")                                            # leave the shared test database as it was

    def test_viewer_cannot_change_things(self):
        _, sec, pw = self.make_customer("lakeview", "view@lv.test", "viewer"); h = self.sign_in("view@lv.test", sec, pw)
        self.assertEqual(self.call("POST", "/api/orgs/lakeview/workplaces", {"name": "X"}, h)[0], 403)
        self.assertEqual(self.call("POST", "/api/orgs/lakeview/invites", {"email": "a@b.test", "role": "viewer"}, h)[0], 403)
        self.assertEqual(self.call("POST", "/api/orgs/lakeview/workplaces/1/chats", None, {**h, "Content-Type": "application/octet-stream"})[0], 403)
        self.assertEqual(self.call("POST", "/api/orgs/harbor/workplaces", {"name": "X"}, h)[0], 404)

    def test_admin_adds_workplace_and_uploads_chat_numbers_only(self):
        store.set_org_limits("brightkids", status="Active")                      # the demo organization is Paused, and a paused organization cannot sign in
        _, sec, pw = self.make_customer("brightkids", "adm@bk.test", "admin"); h = self.sign_in("adm@bk.test", sec, pw)
        s, d, _ = self.call("POST", "/api/orgs/brightkids/workplaces", {"name": "New group"}, h); self.assertEqual(s, 200)
        self.assertEqual(self.call("POST", "/api/orgs/brightkids/workplaces", {"name": "New group"}, h)[0], 400)
        srv = start_fake_engine()
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        c.request("POST", f"/api/orgs/brightkids/workplaces/{d['id']}/chats", b"PRIVATE CHAT TEXT", {**h, "Content-Type": "application/octet-stream", "X-Filename": "c.txt"})
        r = c.getresponse(); job = json.loads(r.read())["job"]; self.assertEqual(r.status, 200); c.close()
        for _ in range(50):
            j = self.call("GET", f"/api/chats/{job}", headers=h)[1]
            if j["state"] != "running": break
            time.sleep(0.1)
        srv.shutdown(); self.assertEqual((j["state"], j["numbers"]["chats"]), ("done", 40))
        _, sec2, pw2 = self.make_customer("harbor", "other@hg.test", "admin")
        self.assertEqual(self.call("GET", f"/api/chats/{job}", headers=self.sign_in("other@hg.test", sec2, pw2))[0], 404)   # another organization cannot read the job
        s, r, _ = self.call("GET", f"/api/orgs/brightkids/workplaces/{d['id']}/results", headers=h); self.assertEqual(r["chats_week"], 40)

    def test_invite_existing_person_and_bad_input(self):
        oh = self.login()
        self.assertEqual(self.call("POST", "/api/orgs/harbor/invites", {"email": "not-an-email", "role": "viewer"}, oh)[0], 400)
        self.assertEqual(self.call("POST", "/api/orgs/harbor/invites", {"email": "a@b.test", "role": "boss"}, oh)[0], 400)
        self.assertEqual(self.call("POST", "/api/orgs/nope/invites", {"email": "a@b.test", "role": "viewer"}, oh)[0], 400)
        self.assertEqual(self.call("POST", "/api/accept", {"token": "x" * 20, "password": "customer password 1"})[0], 404)
        self.assertEqual(self.call("GET", "/api/invite/zzzz")[0], 404)
        tok = self.invite(oh, "harbor", "short@pw.test", "viewer")["link"].split("token=")[1]
        self.assertEqual(self.call("POST", "/api/accept", {"token": tok, "password": "short"})[0], 400)
        store.add_org("zzz", "Zed", "EU"); self.make_customer("harbor", "two@orgs.test", "viewer")
        self.assertTrue(self.invite(oh, "zzz", "two@orgs.test", "admin")["added"])
        self.assertEqual(store.memberships_of("two@orgs.test"), {"harbor": "viewer", "zzz": "admin"})

    def test_members_roles_remove(self):
        store.add_org("pm", "People Org", "EU"); store.add_workplace("pm", "W")
        _, sa, pa = self.make_customer("pm", "a1@pm.test", "admin"); ha = self.sign_in("a1@pm.test", sa, pa)
        _, sv, pv = self.make_customer("pm", "v1@pm.test", "viewer"); hv = self.sign_in("v1@pm.test", sv, pv)
        s, m, _ = self.call("GET", "/api/orgs/pm/members", headers=ha); self.assertEqual(sorted(x["email"] for x in m["members"]), ["a1@pm.test", "v1@pm.test"])
        self.assertEqual(self.call("GET", "/api/orgs/pm/members", headers=hv)[0], 404)         # a viewer gets no people list
        self.assertEqual(self.call("GET", "/api/orgs/harbor/members", headers=ha)[0], 404)
        self.assertEqual(self.call("POST", "/api/orgs/pm/members/role", {"email": "a1@pm.test", "role": "viewer"}, ha)[0], 400)    # last admin
        self.assertEqual(self.call("POST", "/api/orgs/pm/members/remove", {"email": "a1@pm.test"}, ha)[0], 400)
        self.assertEqual(self.call("POST", "/api/orgs/pm/members/role", {"email": "v1@pm.test", "role": "admin"}, ha)[0], 200)
        self.assertEqual(self.call("POST", "/api/orgs/pm/members/role", {"email": "a1@pm.test", "role": "viewer"}, ha)[0], 200)   # now allowed: v1 is admin
        self.assertEqual(self.call("POST", "/api/orgs/pm/members/remove", {"email": "a1@pm.test"}, ha)[0], 403)        # a1 is a viewer now
        self.assertEqual(self.call("POST", "/api/orgs/pm/members/remove", {"email": "a1@pm.test"}, hv)[0], 200)        # the new admin removes a1
        self.assertEqual(self.call("GET", "/api/overview", headers=ha)[0], 401)          # removed person: account gone, session useless
        self.assertEqual(self.call("POST", "/api/orgs/pm/members/remove", {"email": "ghost@pm.test"}, hv)[0], 404)
        with store.db() as c: self.assertGreaterEqual(c.execute("SELECT COUNT(*) FROM audit WHERE org_id='pm'").fetchone()[0], 3)

    def test_reset_sign_in(self):
        store.add_org("rs", "Reset Org", "US"); store.add_workplace("rs", "W")
        _, sec, pw = self.make_customer("rs", "adm@rs.test", "admin"); ha = self.sign_in("adm@rs.test", sec, pw)
        _, sec2, pw2 = self.make_customer("rs", "p@rs.test", "viewer"); hp = self.sign_in("p@rs.test", sec2, pw2)
        self.assertEqual(self.call("GET", "/api/me", headers=hp)[0], 200)
        self.assertEqual(self.call("POST", "/api/orgs/rs/members/reset", {"email": "p@rs.test"}, hp)[0], 403)        # viewer cannot
        self.assertEqual(self.call("POST", "/api/orgs/rs/members/reset", {"email": "x@else.test"}, ha)[0], 404)     # not a member
        self.assertEqual(self.call("POST", "/api/orgs/harbor/members/reset", {"email": "p@rs.test"}, ha)[0], 404)   # not their organization
        s, d, _ = self.call("POST", "/api/orgs/rs/members/reset", {"email": "p@rs.test"}, ha); self.assertEqual(s, 200)
        tok = d["link"].split("token=")[1]
        self.assertEqual(self.call("GET", f"/api/reset/{tok}")[1]["email"], "p@rs.test")
        self.assertEqual(self.call("POST", "/api/reset", {"token": tok, "password": "short"})[0], 400)
        s, r, _ = self.call("POST", "/api/reset", {"token": tok, "password": "brand new password 9"}); self.assertEqual(s, 200)
        self.assertEqual(self.call("POST", "/api/reset", {"token": tok, "password": "brand new password 9"})[0], 404)   # once only
        self.assertEqual(self.call("GET", "/api/me", headers=hp)[0], 401)                      # the old session ended
        auth._fails.clear(); self.assertEqual(self.call("POST", "/api/login", {"email": "p@rs.test", "password": pw2})[0], 401)   # old password no longer works
        self.assertEqual(self.call("GET", "/api/me", headers=self.sign_in("p@rs.test", r["secret"], "brand new password 9"))[0], 200)

    def test_change_own_password(self):
        _, sec, pw = self.make_customer("harbor", "chg@hg.test", "viewer"); h1 = self.sign_in("chg@hg.test", sec, pw); h2 = self.sign_in("chg@hg.test", sec, pw)
        self.assertEqual(self.call("POST", "/api/password", {"current": "wrong", "new": "another long password"}, h1)[0], 400)
        self.assertEqual(self.call("POST", "/api/password", {"current": pw, "new": "short"}, h1)[0], 400)
        self.assertEqual(self.call("POST", "/api/password", {"current": pw, "new": "another long password"})[0], 401)
        self.assertEqual(self.call("POST", "/api/password", {"current": pw, "new": "another long password"}, h1)[0], 200)
        self.assertEqual(self.call("GET", "/api/me", headers=h1)[0], 200); self.assertEqual(self.call("GET", "/api/me", headers=h2)[0], 401)
        self.assertEqual(self.call("POST", "/api/login", {"email": "chg@hg.test", "password": pw})[0], 401)

    def test_keys_are_remembered_and_allowed_per_organization_and_workplace(self):
        h = self.login(); org = store.overview()["organizations"][0]["id"]; wps = store.workplaces(org)["workplaces"]; wp = wps[0]
        secret = "rk_live_" + "Z" * 30
        self.assertEqual(self.call("GET", "/api/keys")[0], 401)
        # a Felixa app tells Hermit about a new key: remembered, but allowed nowhere
        s, d, _ = self.call("POST", "/api/keyreg", {"kind": "radar_source", "label": "Radar bot", "secret": secret}, {"X-Hermit-Key": config.INGEST_KEY}); self.assertEqual(s, 200); fp = d["fingerprint"]
        self.assertEqual(self.call("POST", "/api/keyreg", {"kind": "radar_source", "label": "x", "secret": secret})[0], 401)
        chk = lambda w=None: self.call("POST", "/api/keycheck", {"fingerprint": fp, "org_id": org, "workplace": w}, {"X-Hermit-Key": config.INGEST_KEY})[1]["allowed"]
        self.assertFalse(chk()); self.assertFalse(chk(wp["name"]))
        # the list shows the fingerprint and never the key
        s, d, _ = self.call("GET", "/api/keys", headers=h); k = [x for x in d["keys"] if x["fingerprint"] == fp][0]
        self.assertNotIn(secret, json.dumps(d)); self.assertEqual(k["grants"], [])
        # one workplace allowed
        self.assertEqual(self.call("POST", "/api/keys/grant", {"id": k["id"], "org_id": org, "workplace_id": wp["id"], "allowed": True}, h)[0], 200)
        self.assertTrue(chk(wp["name"])); self.assertFalse(chk()); 
        if len(wps) > 1: self.assertFalse(chk(wps[1]["name"]))
        # the whole organization allowed covers every workplace
        self.call("POST", "/api/keys/grant", {"id": k["id"], "org_id": org, "workplace_id": 0, "allowed": True}, h); self.assertTrue(chk()); self.assertTrue(chk(wp["name"]))
        # revoked: nothing is allowed; restored: it is again
        self.call("POST", "/api/keys/revoke", {"id": k["id"], "revoked": True}, h); self.assertFalse(chk())
        self.call("POST", "/api/keys/revoke", {"id": k["id"], "revoked": False}, h); self.assertTrue(chk())
        # the owner can show the key; a wrong id, an unknown organization and a customer are refused
        self.assertEqual(self.call("POST", "/api/keys/reveal", {"id": k["id"]}, h)[1]["secret"], secret)
        self.assertEqual(self.call("POST", "/api/keys/grant", {"id": k["id"], "org_id": "nope", "workplace_id": 0, "allowed": True}, h)[0], 400)
        self.assertEqual(self.call("POST", "/api/keys/reveal", {"id": 99999}, h)[0], 404)
        self.assertEqual(self.call("POST", "/api/keys/add", {"kind": "youtube", "label": "YT", "secret": "short"}, h)[0], 400)
        self.assertEqual(self.call("POST", "/api/keys/add", {"kind": "youtube", "label": "YT", "secret": "AIza" + "x" * 30}, h)[0], 200)
        store.set_org_limits(org, status="Active")
        _, sec, pw = self.make_customer(org, "keys@cust.test", "admin"); hc = self.sign_in("keys@cust.test", sec, pw)
        for path, body in (("/api/keys/reveal", {"id": k["id"]}), ("/api/keys/add", {"kind": "other", "label": "x", "secret": "12345678"})): self.assertEqual(self.call("POST", path, body, hc)[0], 404)
        self.assertEqual(self.call("GET", "/api/keys", headers=hc)[0], 404)

if __name__ == "__main__": unittest.main()
