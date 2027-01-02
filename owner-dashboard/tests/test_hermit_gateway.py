"""The Hermit app gateway: access code per organization, Pause/cap/trial, the owner's reader, only the pilot's routes, counting per organization, nothing shared between organizations."""
import http.client, itertools, json, os, sys, tempfile, threading, time, unittest, uuid
from unittest import mock
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import auth, config, store, server, gateway, engine_connector, onboarding, licensing as L
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PW = "correct horse battery"; HOST = "app.test"
SEEN = []                          # what the fake engine was asked: (method, path, body)
ORGS = []                          # the organization the gateway named to it, per request
FAMILIES = ["hermit", "phantom"]   # the engines the fake engine says it can run (/api/options)
RESULT = {"summary": {"messages_in_scope": 12, "messages_handoff": 1, "participants": ["A", "B", "C"]}, "levels": [{"level": 1, "count": 2}, {"level": 3, "count": 1}, {"level": 4, "count": 1}],
          "talk_flow": {"exchanges": []}, "escalation": {"summary": {"highest_stage": "S2", "resolved": 1}}, "fem": {"exchange_results": []}}


class FakeEngine(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _out(self, obj, code=200, ctype="application/json"):
        b = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def _go(self, method):
        n = int(self.headers.get("Content-Length") or 0); body = self.rfile.read(n) if n else b""; SEEN.append((method, self.path, body)); p = self.path.split("?")[0]; ORGS.append(self.headers.get("X-Hermit-Org"))
        if p in ("/api/parents/record", "/api/parents/read"): return self._out({"records": []})
        if p == "/api/options": return self._out({"engines": [{"key": "rules", "available": True}, {"key": "ollama", "available": False}, {"key": "claude_cli", "available": True}], "patterns": [1], "families": FAMILIES})
        if p == "/api/upload": return self._out({"upload_id": "up_user0001", "messages": 12})
        if p == "/api/analyse": return self._out({"job_id": "job_user0001"})
        if p == "/api/jobs/job_user0001": return self._out({"state": "done", "result": RESULT})
        if p.startswith("/api/jobs/job_user0001/phantom/"): return self._out(b"<html>a Phantom page</html>", ctype="text/html")
        if p.startswith("/phantom-static/"): return self._out(b"body{}", ctype="text/css")
        if p == "/api/jobs/job_src00001": return self._out({"state": "done", "result": RESULT})
        if p == "/api/uploads/up_user0001/messages": return self._out({"messages": [{"n": 1}]})
        if p == "/api/uploads/up_user0001": return self._out({"ok": True})
        if p == "/api/sources/upload": return self._out({"id": "up_src00001", "messages": 6})
        if p == "/api/sources/link": return self._out({"id": "up_link0001", "messages": 8})
        if p == "/api/sources/restore": return self._out({"id": json.loads(body)["id"], "kind": "upload"})
        if p.endswith("/copy"): return self._out({"id": p.split("/")[3], "messages": [{"who": "Person A", "text": "hello", "t": None}]})
        if p == "/api/sources": return self._out({"sources": [{"id": "up_src00001"}, {"id": "src_other0001"}]})
        if p == "/api/sources/up_src00001/analyse": return self._out({"job_id": "job_src00001", "upload_id": "up_src00001", "messages": 6})
        if p == "/": return self._out(b"<html>the app</html>", ctype="text/html")
        if p == "/manifest.webmanifest": return self._out(b"{}", ctype="application/manifest+json")
        if p == "/sw.js": return self._out(b"//sw", ctype="text/javascript")
        if p.startswith("/icons/"):
            r = self.headers.get("Range")
            if r == "bytes=0-3":
                self.send_response(206); self.send_header("Content-Type", "video/mp4"); self.send_header("Content-Range", "bytes 0-3/10"); self.send_header("Content-Length", "4"); self.end_headers(); self.wfile.write(b"FILM"); return
            return self._out(b"PNG", ctype="image/png")
        return self._out({"leak": True})
    do_GET = lambda self: self._go("GET"); do_POST = lambda self: self._go("POST"); do_DELETE = lambda self: self._go("DELETE"); do_PUT = lambda self: self._go("PUT")


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.eng = ThreadingHTTPServer(("127.0.0.1", 0), FakeEngine); threading.Thread(target=cls.eng.serve_forever, daemon=True).start()
        cls.old_base = engine_connector.BASE; engine_connector.BASE = f"http://127.0.0.1:{cls.eng.server_address[1]}"
        cls.old_env = {k: os.environ.get(k) for k in ("HERMIT_APP_HOST", "HERMIT_READER", "HERMIT_APP_URL")}
        os.environ["HERMIT_APP_HOST"] = HOST; os.environ["HERMIT_READER"] = "auto"; os.environ["HERMIT_APP_URL"] = "https://app.test"
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]; threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        store.put_owner("gate-owner@example.com", auth.hash_password(PW), auth.new_totp_secret())
        t = auth.new_token(); store.add_session(auth.token_hash(t), "gate-owner@example.com", 1); cls.owner = {"Cookie": "hermit_session=" + t}
    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown(); cls.eng.shutdown(); engine_connector.BASE = cls.old_base; L._HITS.clear(); L._ORG_HITS.clear()      # the tries counted here do not reach the next module
        for k, v in cls.old_env.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v

    def setUp(self): SEEN.clear(); gateway.OWN.clear(); gateway.RECORDED.clear(); gateway.JOB_LABEL.clear(); auth._fails.clear(); gateway._FAILS.clear(); L._HITS.clear(); L._ORG_HITS.clear()

    def call(self, method, path, body=None, headers=None, host=HOST, raw=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        h = {"Host": host, **(headers or {})}
        if raw is None and body is not None: h["Content-Type"] = "application/json"
        c.request(method, path, raw if raw is not None else (json.dumps(body) if body is not None else None), h)
        r = c.getresponse(); data = r.read(); hdrs = dict((k.lower(), v) for k, v in r.getheaders()); c.close()
        try: data = json.loads(data)
        except Exception: pass
        return r.status, data, hdrs

    def org(self, name="Gate Co", status="Active"):
        oid = store.create_org(name, "US", "Team", status); return oid, store.app_code(oid)

    def signin(self, code):
        s, d, h = self.call("POST", "/api/gate/login", {"code": code}); self.assertEqual(s, 200, d)
        return {"Cookie": h["set-cookie"].split(";")[0]}

    def test_parent_id_records_go_to_the_engine_with_the_organization_the_session_names(self):
        oid, code = self.org(); me = self.signin(code)
        for path in ("/api/parents/record", "/api/parents/read"):
            ORGS.clear(); s, d, _ = self.call("POST", path, {"sealed": []}, {**me, "X-Hermit-Org": "somebody-else"}); self.assertEqual(s, 200, d)
            self.assertEqual(ORGS, [oid])                                # what the browser sends under that name is not passed on
        ORGS.clear(); s, _, _ = self.call("POST", "/api/parents/read", {"sealed": []}); self.assertEqual((s, ORGS), (401, []))
        with mock.patch.object(store, "member_role", return_value="viewer"), mock.patch.object(gateway, "who", return_value=(oid, "v@example.com")), mock.patch.object(gateway.terms, "active", return_value=False):
            SEEN.clear(); s, d, _ = self.call("POST", "/api/parents/record", {}, me); self.assertEqual((s, d["code"], SEEN), (403, "admins_only", []))

    # ---- the door
    def test_login_wrong_code_right_code_and_lockout(self):
        oid, code = self.org()
        self.assertRegex(code, r"^[a-z]+-[a-z]+-[a-z]+-\d{4}$")
        s, d, _ = self.call("POST", "/api/gate/login", {"code": "nope-nope-nope-0000"}); self.assertEqual((s, d["code"]), (401, "bad_code"))
        s, d, h = self.call("POST", "/api/gate/login", {"code": "  " + code.upper().replace("-", " ") + " "}); self.assertEqual((s, d["ok"]), (200, True))     # case and spaces do not matter
        self.assertIn("HttpOnly", h["set-cookie"]); self.assertIn("SameSite=Lax", h["set-cookie"])
        self.assertTrue(any(a["action"] == "app.login" for a in store.audit_log(50)))
        for i in range(5): self.call("POST", "/api/gate/login", {"code": "wrong-wrong-wrong-0001"}, {"X-Forwarded-For": "203.0.113.7"}, )
        s, d, _ = self.call("POST", "/api/gate/login", {"code": code}, {"X-Forwarded-For": "203.0.113.7"}); self.assertEqual((s, d["code"]), (429, "slow_down"))      # that address is locked
        s, d, _ = self.call("POST", "/api/gate/login", {"code": code}, {"X-Forwarded-For": "198.51.100.2"}); self.assertEqual(s, 200)                           # another visitor is not

    def test_signed_out_visitors_see_the_login_page_and_the_install_files_only(self):
        s, _, h = self.call("GET", "/"); self.assertEqual((s, h["location"]), (302, "/login.html"))
        for asked, to in (("/?start=1", "/login.html?trial=1"), ("/?trial=1", "/login.html?trial=1"), ("/?start=0", "/login.html"), ("/settings?start=1", "/login.html")):
            s, _, h = self.call("GET", asked); self.assertEqual((s, h["location"]), (302, to), asked)
        s, d, _ = self.call("GET", "/api/options"); self.assertEqual((s, d["code"]), (401, "locked"))
        s, b, _ = self.call("GET", "/login.html"); self.assertEqual(s, 200); self.assertIn("access code", str(b).lower())
        for p in ("/manifest.webmanifest", "/sw.js", "/icons/icon-192.png"): self.assertEqual(self.call("GET", p)[0], 200, p)      # a browser asks for these without the cookie when it installs the app
        s, _, _ = self.call("POST", "/api/upload", raw=b"x"); self.assertEqual(s, 401)
        self.assertNotIn(("GET", "/"), [(m, p) for m, p, _ in SEEN])                                                               # the app page itself never left the engine

    def test_a_film_can_be_asked_for_in_parts(self):
        s, d, h = self.call("GET", "/icons/welcome-full.mp4", headers={"Range": "bytes=0-3"})
        self.assertEqual((s, d, h["content-range"], h["content-length"]), (206, b"FILM", "bytes 0-3/10", "4"))
        self.assertEqual(self.call("GET", "/icons/welcome-full.mp4")[0], 200)

    def test_a_visitor_never_reaches_the_dashboard_from_the_app_address(self):
        oid, code = self.org(); ck = self.signin(code)
        for p in ("/api/overview", "/api/price", "/api/models", "/api/keys", f"/api/orgs/{oid}/appaccess"):
            s, d, _ = self.call("GET", p, headers=ck); self.assertEqual((s, d["code"]), (403, "not_in_pilot"), p)
        s, d, _ = self.call("POST", "/api/gate/login", {"code": code}, host="dashboard.test"); self.assertEqual(s, 404)           # on the dashboard's own address the gateway does not exist

    # ---- what a customer may do
    def test_only_the_pilot_routes_pass(self):
        oid, code = self.org(); ck = self.signin(code)
        s, b, _ = self.call("GET", "/", headers=ck); self.assertEqual((s, b), (200, "<html>the app</html>") if isinstance(b, str) else (200, b))
        self.assertEqual(self.call("GET", "/api/options", headers=ck)[0], 200)
        for m, p in (("GET", "/api/secret"), ("POST", "/api/sources/scrape"), ("GET", "/api/sources/keys"), ("POST", "/api/sources/keys"), ("POST", "/api/sources"), ("POST", "/api/ingest"), ("GET", "/api/chat/x")):
            s, d, _ = self.call(m, p, headers=ck, body={} if m == "POST" else None); self.assertEqual((s, d["code"]), (403, "not_in_pilot"), (m, p))
        self.assertFalse([x for x in SEEN if x[1] in ("/api/secret", "/api/sources/scrape", "/api/sources/keys", "/api/ingest")])            # the engine never saw them

    # ---- the Hermit app draws its Hermit and Phantom tabs from Master; a client without Phantom can ask for it once
    def test_the_client_sees_its_products_and_asks_for_phantom_once(self):
        import mailout, product_requests
        sent = []; real = mailout.send; mailout.send = lambda *a, **k: sent.append(a)
        try:
            oid, code = self.org("Ask Co", status="Active"); ck = self.signin(code)
            s, d, _ = self.call("GET", "/api/gate/products", headers=ck)
            self.assertEqual((s, d["hermit"], d["phantom"], d["requested"]["phantom"]), (200, True, False, False))
            s, d, _ = self.call("POST", "/api/gate/products/request", {"product": "phantom"}, ck); self.assertEqual((s, d["state"]), (201, "requested"))
            s, d, _ = self.call("POST", "/api/gate/products/request", {"product": "phantom"}, ck); self.assertEqual(d["state"], "requested")
            time.sleep(0.3); self.assertEqual(len(sent), 1)                                                   # one mail to the owner, however often the button is pressed
            self.assertTrue(self.call("GET", "/api/gate/products", headers=ck)[1]["requested"]["phantom"])
            self.assertEqual(self.call("POST", "/api/gate/products/request", {"product": "nonsense"}, ck)[0], 400)
            store.set_addon(oid, "phantom", True)                                                             # the owner switches it on: nothing left to ask
            d = self.call("GET", "/api/gate/products", headers=ck)[1]; self.assertEqual((d["phantom"], d["requested"]["phantom"]), (True, False))
            self.assertEqual(self.call("POST", "/api/gate/products/request", {"product": "phantom"}, ck)[1]["state"], "ready")
            self.assertEqual(self.call("GET", "/api/gate/products")[0], 401)                                  # signed out: locked
        finally: mailout.send = real

    # ---- Master counts the Phantom engine's runs under Phantom, and a Phantom-only client has no Hermit run
    def counted(self, oid):
        with store.db() as c:
            return {r["app"]: (r["n"], r["m"]) for r in c.execute("SELECT s.app, COUNT(*) n, SUM(s.chats) m FROM stats s JOIN workplaces w ON w.id=s.workplace_id WHERE w.org_id=? GROUP BY s.app", (oid,))}

    def test_phantom_runs_are_counted_under_phantom(self):
        oid, code = self.org("Count Co", status="Trial"); ck = self.signin(code)
        import copy
        for family, ph, jid, want in (("both", {"status": "complete", "read": 9, "set_aside": 1}, "j1", {"hermit": (1, 12), "phantom": (1, 9)}),
                                      ("both", {"status": "failed", "message": "x"}, "j2", {"hermit": (2, 24), "phantom": (1, 9)}),               # Phantom failed: only Hermit counts
                                      ("phantom", {"status": "complete", "read": 7, "set_aside": 0}, "j3", {"hermit": (2, 24), "phantom": (2, 16)})):   # Phantom only: no Hermit run
            res = copy.deepcopy(RESULT); res["family"] = family; res["phantom"] = ph
            gateway._count(oid, jid, 200, {"state": "done", "result": res})
            self.assertEqual(self.counted(oid), want, (family, jid))

    # ---- the code box of the Phantom page: the 12 characters of an approved Phantom request (or the owner's own code) switch Phantom on for the signed-in organization at once
    NET = itertools.count(1)

    def phantom_code(self, product="phantom", max_uses=5):
        """A licence organisation of that product with one code, made the way the master's approval makes it: (organisation id, code)."""
        with L._db(immediate=True) as c:
            lic = L._new_org(c, f"Lic {uuid.uuid4().hex[:8]}", "US", "Main", "lic-owner@example.com", "Ada Test", product=product)
            code, _ = L._make_code(c, lic, max_uses=max_uses)
        return lic, code

    def code_row(self, code):
        with L._db() as c: return dict(c.execute("SELECT * FROM lic_codes WHERE code_hash=?", (L._thash(code),)).fetchone())

    def redeem(self, ck, code, headers=None, **extra):
        """The code box. Every call comes from an address of its own unless the test names one, so the limit per address stays out of the way."""
        n = next(self.NET); h = {"CF-Connecting-IP": f"10.{n // 250}.{n % 250}.7", **ck, **(headers or {})}
        return self.call("POST", "/api/gate/products/code", {"product": "phantom", "code": code, **extra}, h)

    def test_a_code_switches_phantom_on_for_the_organization_that_typed_it(self):
        oid, code = self.org("Code Co"); other, _ = self.org("Other Co"); ck = self.signin(code); lic, pcode = self.phantom_code()
        self.assertFalse(self.call("GET", "/api/gate/products", headers=ck)[1]["phantom"]); self.assertEqual(store.family_for(oid), "hermit")
        s, d, _ = self.redeem(ck, pcode, org_id=other, org=other); self.assertEqual((s, d), (200, {"state": "ready"}))              # the organization comes from the sign-in, never from what the page sends
        d = self.call("GET", "/api/gate/products", headers=ck)[1]; self.assertEqual((d["hermit"], d["phantom"], d["requested"]["phantom"]), (True, True, False))
        self.assertEqual((store.family_for(oid), store.product_on(other, "phantom")), ("both", False))                              # Master now runs both engines for it, and for nobody else
        self.assertEqual(self.code_row(pcode)["uses"], 1)
        self.assertTrue(any(a["action"] == "lic.product_code" and a["organization"] == "Code Co" and a["target"] == "phantom" for a in store.audit_log(50)))
        with L._db() as c: events = [dict(r) for r in c.execute("SELECT kind, text FROM lic_events WHERE org_id=?", (oid,))]
        self.assertTrue(any("Phantom was switched on for Code Co with a code" in e["text"] for e in events))
        self.assertNotIn(pcode, json.dumps([store.audit_log(200), events]))                                                         # the code itself is written down nowhere
        oid2, code2 = self.org("Format Co"); ck2 = self.signin(code2); lic2, p2 = self.phantom_code()
        spaced = " ".join([p2[:4], p2[4:8], p2[8:]]).lower(); self.assertEqual(self.redeem(ck2, spaced)[0], 200)                    # capitals, spaces and dashes do not matter
        oid3, code3 = self.org("Dash Co"); ck3 = self.signin(code3); lic3, p3 = self.phantom_code(); self.assertEqual(self.redeem(ck3, f"{p3[:4]}-{p3[4:8]}-{p3[8:]}")[0], 200)

    def test_a_code_with_one_use_opens_phantom_for_one_organization(self):
        lic, once = self.phantom_code(max_uses=1); a, ac = self.org("First Co"); b, bc = self.org("Second Co"); ka, kb = self.signin(ac), self.signin(bc)
        self.assertEqual(self.redeem(ka, once)[0], 200)
        s, d, _ = self.redeem(kb, once); self.assertEqual((s, d["code"]), (404, "bad_code"))
        self.assertEqual((store.product_on(a, "phantom"), store.product_on(b, "phantom"), self.code_row(once)["uses"]), (True, False, 1))
        lic, race = self.phantom_code(max_uses=1); orgs = [self.org(f"Race Co {i}") for i in range(4)]; cks = [self.signin(c) for _, c in orgs]; out = []
        ts = [threading.Thread(target=lambda k=k: out.append(self.redeem(k, race)[0])) for k in cks]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(sorted(out), [200, 404, 404, 404])                                                                         # four organizations type it at the same moment: one gets it
        self.assertEqual((self.code_row(race)["uses"], sum(store.product_on(o, "phantom") for o, _ in orgs)), (1, 1))

    def test_a_code_that_does_not_open_phantom_changes_nothing(self):
        oid, code = self.org("Wrong Co"); ck = self.signin(code); lic, pcode = self.phantom_code(); hlic, hcode = self.phantom_code("hermit")
        ulic, used = self.phantom_code(max_uses=1); xlic, old = self.phantom_code(); slic, susp = self.phantom_code(); tlic, over = self.phantom_code(); rlic, gone = self.phantom_code()
        with L._db(immediate=True) as c:
            c.execute("UPDATE lic_codes SET uses=max_uses WHERE code_hash=?", (L._thash(used),))                                    # used up
            c.execute("UPDATE lic_codes SET expires=? WHERE code_hash=?", (int(time.time()) - 10, L._thash(old)))                  # run out
            c.execute("UPDATE licenses SET suspended=1 WHERE org_id=?", (slic,))                                                    # the owner suspended the licence behind it
            c.execute("UPDATE licenses SET trial_ends=?, paid_until=NULL WHERE org_id=?", (int(time.time()) - 10, tlic))             # its trial is over
            c.execute("UPDATE licenses SET removed=1 WHERE org_id=?", (rlic,))                                                      # the owner removed it
        for bad in ("", "   ", "ABCDEFGHJKLM", pcode[:-1], pcode + "A", hcode, used, old, susp, over, gone, None, 123, ["x"], {"a": 1}):      # a Hermit code does not open Phantom; a used, old, suspended, ended or removed one does not open anything
            s, d, _ = self.redeem(ck, bad); self.assertEqual((s, d["code"], d["message"]), (404, "bad_code", "This code is not valid"), repr(bad))
        self.assertFalse(store.product_on(oid, "phantom"))
        self.assertEqual([self.code_row(x)["uses"] for x in (pcode, hcode)], [0, 0])                                                # a wrong try uses nothing up
        self.assertFalse([a for a in store.audit_log(50) if a["organization"] == "Wrong Co" and a["action"].startswith("lic.product_code")])

    def test_a_code_of_a_paid_licence_works_after_its_trial(self):
        oid, code = self.org("Paid Co"); ck = self.signin(code); lic, pcode = self.phantom_code()
        with L._db(immediate=True) as c: c.execute("UPDATE licenses SET trial_ends=?, paid_until=? WHERE org_id=?", (int(time.time()) - 10, int(time.time()) + 86400, lic))
        self.assertEqual(self.redeem(ck, pcode)[0], 200); self.assertTrue(store.product_on(oid, "phantom"))

    def test_the_owners_own_code_switches_phantom_on_and_is_never_used_up(self):
        old = os.environ.get("HERMIT_OWNER_CODE"); os.environ["HERMIT_OWNER_CODE"] = "owner-test-code-77"
        try:
            for name in ("Owner Co One", "Owner Co Two"):
                oid, code = self.org(name); ck = self.signin(code)
                s, d, _ = self.redeem(ck, "OWNER test code 77"); self.assertEqual((s, d["state"]), (200, "ready"))                  # typed with other capitals and spaces
                self.assertTrue(store.product_on(oid, "phantom"))
            self.assertTrue(any(a["action"] == "lic.product_code_owner" and a["organization"] == "Owner Co Two" for a in store.audit_log(50)))
            oid3, code3 = self.org("Owner Co Three"); s, d, _ = self.redeem(self.signin(code3), "owner-test-code-78"); self.assertEqual((s, d["code"]), (404, "bad_code"))      # one character off
            self.assertFalse(store.product_on(oid3, "phantom"))
        finally:
            if old is None: os.environ.pop("HERMIT_OWNER_CODE", None)
            else: os.environ["HERMIT_OWNER_CODE"] = old
        oid4, code4 = self.org("Owner Co Four"); self.assertEqual(self.redeem(self.signin(code4), "owner-test-code-77")[0], 404)         # with no owner code set the same words open nothing

    def test_an_organization_that_has_phantom_keeps_its_code(self):
        oid, code = self.org("Has Co"); ck = self.signin(code); lic, pcode = self.phantom_code(); store.set_addon(oid, "phantom", True)
        s, d, _ = self.redeem(ck, pcode); self.assertEqual((s, d), (200, {"state": "ready"}))
        tid, tcode = self.org("Trial Co", status="Trial"); s, d, _ = self.redeem(self.signin(tcode), pcode); self.assertEqual((s, d), (200, {"state": "ready"}))      # a trial that has not ended has every product
        self.assertEqual(self.code_row(pcode)["uses"], 0)                                                                           # the code stays for the next organization

    def test_the_code_box_needs_a_signed_in_organization_and_a_known_product(self):
        oid, code = self.org("Door Co"); ck = self.signin(code); lic, pcode = self.phantom_code()
        s, d, _ = self.call("POST", "/api/gate/products/code", {"product": "phantom", "code": pcode}); self.assertEqual((s, d["code"]), (401, "locked"))
        for product in ("nonsense", "hermit", "", None): self.assertEqual(self.redeem(ck, pcode, product=product)[0], 400, product)
        for raw in (b"not json", b"[1]", b'"text"'): self.assertEqual(self.call("POST", "/api/gate/products/code", raw=raw, headers=ck)[0], 400, raw)       # a body that is not an object is a plain 400
        self.assertEqual(self.call("GET", "/api/gate/products/code", headers=ck)[0], 404)                                           # only a POST is a code
        self.assertEqual((store.product_on(oid, "phantom"), self.code_row(pcode)["uses"]), (False, 0))

    def test_the_code_box_counts_its_tries_per_address_and_per_organization(self):
        oid, code = self.org("Count Co"); ck = self.signin(code); lic, pcode = self.phantom_code(); here = {"CF-Connecting-IP": "203.0.113.40"}
        for i in range(L.ACTIVATE_PER_HOUR): self.assertEqual(self.redeem(ck, "WRONGWRONG12", here)[0], 404)
        s, d, _ = self.redeem(ck, pcode, here); self.assertEqual((s, d["code"]), (429, "too_many"))                                 # an address that guessed ten times is not let in with the right code
        self.assertFalse(store.product_on(oid, "phantom"))
        self.assertEqual(self.redeem(ck, pcode)[0], 200)                                                                            # another address is not locked
        oid2, code2 = self.org("Day Co"); ck2 = self.signin(code2); lic2, p2 = self.phantom_code(); keep = L.PRODUCT_CODE_PER_DAY; L.PRODUCT_CODE_PER_DAY = 3
        try:
            for i in range(3): self.assertEqual(self.redeem(ck2, "WRONGWRONG12")[0], 404)                                          # three addresses, one organization
            s, d, _ = self.redeem(ck2, p2); self.assertEqual((s, d["code"]), (429, "too_many"))
            self.assertFalse(store.product_on(oid2, "phantom"))
        finally: L.PRODUCT_CODE_PER_DAY = keep

    # ---- Logout ends the session on the server: a copy of the cookie stops working too, and nobody else is signed out
    def test_logout_ends_the_session_for_a_copy_of_the_cookie_and_leaves_other_devices_alone(self):
        oid, code = self.org("Logout Co"); a, b = self.signin(code), self.signin(code)                       # two devices of one organization
        self.assertNotEqual(a["Cookie"], b["Cookie"])
        self.assertEqual(self.call("GET", "/api/gate/members", headers=a)[0], 200)
        self.assertEqual(self.call("POST", "/api/gate/logout", {}, a)[0], 200)
        self.assertEqual(self.call("GET", "/api/gate/members", headers=a)[0], 401)                           # the same cookie, replayed after Logout
        self.assertEqual(self.call("GET", "/api/gate/members", headers=b)[0], 200)                           # the other device keeps its session

    def test_a_cookie_made_before_session_ids_works_until_it_is_logged_out(self):
        oid, code = self.org("Old Cookie Co"); gen = store.app_code_generation(oid)
        exp = int(time.time()) + 3600; old = f"{oid}.{gen}.{exp}.{gateway._sig(oid, gen, exp)}"                # the four-part form
        ck = {"Cookie": f"{gateway.COOKIE}={old}"}
        self.assertEqual(self.call("GET", "/api/gate/members", headers=ck)[0], 200)
        self.call("POST", "/api/gate/logout", {}, ck)
        self.assertEqual(self.call("GET", "/api/gate/members", headers=ck)[0], 401)

    def test_logout_ends_a_members_session_too(self):
        oid, code = self.org("Member Out Co"); store.add_member_account("out@example.com", oid, "admin", auth.hash_password("correct horse battery")); store.app_member_put(oid, "out@example.com", "Out", "Admin", "all")
        gen = store.app_code_generation(oid); ck = {"Cookie": f"{gateway.MCOOKIE}={gateway.make_member_cookie('out@example.com', oid, gen)}"}
        s, d, _ = self.call("GET", "/api/gate/members", headers=ck); self.assertEqual((s, d["you"]), (200, "out@example.com"))
        self.call("POST", "/api/gate/logout", {}, ck)
        self.assertEqual(self.call("GET", "/api/gate/members", headers=ck)[0], 401)

    def test_a_renewed_cookie_is_the_same_session(self):
        oid, code = self.org("Renew Co"); gen = store.app_code_generation(oid)
        first = gateway.make_cookie(oid, gen); sid = gateway._parse_org(first)[3]
        again = gateway.make_cookie(oid, gen, None, sid)
        self.assertEqual(gateway._parse_org(again)[3], sid)
        gateway_ck = {"Cookie": f"{gateway.COOKIE}={first}"}
        self.call("POST", "/api/gate/logout", {}, gateway_ck)
        self.assertEqual(self.call("GET", "/api/gate/members", headers={"Cookie": f"{gateway.COOKIE}={again}"})[0], 401)    # the renewed cookie of that session ends with it

    def test_a_forged_or_expired_cookie_never_ends_anyones_session(self):
        oid, code = self.org("Forge Co"); a = self.signin(code); gen = store.app_code_generation(oid)
        forged = f"{oid}.{gen}.{int(time.time()) + 3600}.deadbeef00000000.{'0' * 64}"
        self.call("POST", "/api/gate/logout", {}, {"Cookie": f"{gateway.COOKIE}={forged}"})
        self.assertEqual(self.call("GET", "/api/gate/members", headers=a)[0], 200)

    # ---- the Login/Logout row asks whether the browser is signed in, also for a paused organization
    def test_the_session_answer_says_signed_in_even_when_the_organization_is_blocked(self):
        oid, code = self.org("Session Co"); ck = self.signin(code)
        s, d, _ = self.call("GET", "/api/gate/session", headers=ck); self.assertEqual((s, d["in"], d["you"], d["blocked"]), (200, True, None, None))
        self.assertEqual(self.call("GET", "/api/gate/session")[0], 401)                                      # nobody signed in
        with store.db() as c: c.execute("UPDATE orgs SET status='Paused' WHERE id=?", (oid,))
        try:
            s, d, _ = self.call("GET", "/api/gate/session", headers=ck); self.assertEqual((s, d["in"]), (200, True)); self.assertIn("paused", d["blocked"])
            self.assertEqual(self.call("GET", "/api/gate/members", headers=ck)[0], 403)                      # reading is blocked, the session is not
            self.assertEqual(self.call("POST", "/api/gate/logout", {}, ck)[0], 200)                          # and Logout still works
            self.assertEqual(self.call("GET", "/api/gate/session", headers=ck)[0], 401)
        finally:
            with store.db() as c: c.execute("UPDATE orgs SET status='Active' WHERE id=?", (oid,))

    def test_the_live_radar_reading_is_open_to_a_signed_in_organization_and_takes_no_analysis(self):
        oid, code = self.org("Live Co"); body = {"engine": "hermit", "messages": [{"who": "A", "text": "hello", "t": 1}]}
        self.assertEqual(self.call("POST", "/api/live/read", body)[0], 401)
        ck = self.signin(code); owned = store.family_for(oid)
        status = self.call("POST", "/api/live/read", body, ck)[0]
        self.assertEqual(status, 200 if owned in ("hermit", "both") else 403)
        self.assertEqual(len([1 for m, p, b in SEEN if p == "/api/live/read"]), 1 if status == 200 else 0)
        self.assertEqual(self.call("POST", "/api/live/read", {"engine": "other"}, ck)[0], 403)

    def test_the_environment_check_reaches_the_ai_the_server_chose(self):
        oid, code = self.org("Check Co"); ck = self.signin(code); store.set_addon(oid, "hermit", True)
        with mock.patch.object(gateway.engine_connector, "reader_for_app", lambda: ("hermit_engine", {"key": "ollama", "reader": "hermit"})):
            st = self.call("POST", "/api/ai/read", {"prompt": "About the place", "engine": {"key": "claude_cli", "consent_cloud": True}}, ck)[0]
        self.assertEqual(st, 200); self.assertEqual(json.loads(SEEN[-1][2]), {"prompt": "About the place", "engine": {"key": "ollama"}})
        SEEN.clear()
        with mock.patch.object(gateway.engine_connector, "reader_for_app", lambda: ("word_rules", {"key": "rules"})):
            st = self.call("POST", "/api/ai/read", {"prompt": "About the place"}, ck)[0]
        self.assertEqual(st, 409); self.assertFalse([x for x in SEEN if x[1] == "/api/ai/read"])

    def test_the_live_ai_reading_is_chosen_by_the_server_never_by_the_page(self):
        oid, code = self.org("Live Ai Co"); ck = self.signin(code); store.set_addon(oid, "hermit", True)
        line = [{"who": "A", "text": "hello", "t": 1}]
        def sent(ai):
            SEEN.clear(); s, d, _ = self.call("POST", "/api/live/read", {"engine": "hermit", "messages": line, "ai": ai}, ck)
            return s, d, [json.loads(b) for m, p, b in SEEN if p == "/api/live/read"]
        forged = {"key": "openai", "reader": "hermit", "consent_cloud": True}
        with mock.patch.object(gateway, "_live_reader", return_value=None):
            s, d, got = sent(forged); self.assertEqual((s, d, got), (200, {"ai": None}, []))      # no AI for them: the engine is not asked
        with mock.patch.object(gateway, "_live_reader", return_value={"key": "claude_cli", "reader": "hermit", "consent_cloud": True}):
            gateway._LIVE_AI.clear()
            s, d, got = sent(forged); self.assertEqual((s, got[0]["ai"]["key"]), (200, "claude_cli"))
            self.assertEqual(sent(True)[0], 429)                                                  # one reading at a time, then a pause
        with mock.patch.object(engine_connector, "tester_reader") as pick:
            gateway._live_reader(oid); pick.assert_not_called()                                   # not a testing organization: never a login

    def test_the_usage_page_shows_this_organizations_own_runs_and_live_readings(self):
        oid, code = self.org("Usage Co"); ck = self.signin(code); other, _ = self.org("Other Usage Co")
        store.record_usage(oid, gateway._workplace(oid), "word_rules", 12, 0, 0); store.record_live_read(oid, "claude_login", 7)
        store.record_usage(other, gateway._workplace(other), "word_rules", 99, 0, 0)
        s, d, _ = self.call("GET", "/api/gate/usage", None, ck)
        self.assertEqual((s, d["analyses"], d["runs"][0]["messages"], d["live"][0]["readings"], d["live"][0]["messages"]), (200, 1, 12, 1, 7))
        self.assertNotIn("cost", d)                                      # not the testing organization: no tokens or prices
        store.set_test_readers(oid, True)
        self.assertIn("cost", self.call("GET", "/api/gate/usage", None, ck)[1])
        self.assertEqual(self.call("GET", "/api/gate/usage")[0], 401)

    # ---- Master assigns the engines (the client never chooses): everything the organization owns, where the engine computer can run it
    def start(self, code, ask=None):
        ck = self.signin(code); self.call("POST", "/api/upload", headers=ck, raw=b"--b\r\nfile\r\n--b--")
        engine = {"key": "rules", **({"family": ask} if ask else {})}
        SEEN.clear(); s, d, _ = self.call("POST", "/api/analyse", {"upload_id": "up_user0001", "timeframe": {"mode": "all"}, "engine": engine}, ck)
        sent = [json.loads(b) for m, p, b in SEEN if p == "/api/analyse"]
        return s, d, (sent[-1]["engine"].get("family", "hermit") if sent else None)

    def test_master_assigns_the_engines_and_the_page_cannot_change_it(self):
        global FAMILIES; FAMILIES = ["hermit", "phantom"]
        oid, code = self.org("Assign Co", status="Trial")                                                    # a trial: every engine is open, so both run
        for ask in (None, "hermit", "phantom", "both", "nonsense"): self.assertEqual(self.start(code, ask)[2], "both", ask)
        oid, code = self.org("Paid Hermit Co", status="Active")                                              # Hermit only (Phantom is off until switched on)
        for ask in (None, "phantom", "both"): s, d, fam = self.start(code, ask); self.assertEqual((s, fam), (200, "hermit"), ask)
        store.set_addon(oid, "phantom", True); self.assertEqual(self.start(code, "hermit")[2], "both")      # switched on: both run, whatever the page asks
        store.set_addon(oid, "hermit", False); self.assertEqual(self.start(code)[2], "phantom")             # Phantom only
        store.set_addon(oid, "phantom", False); s, d, fam = self.start(code); self.assertEqual((s, d["code"], fam), (403, "not_entitled", None))   # neither: refused, the engine never saw it

    def test_the_owners_own_account_is_a_master_account_and_picks_the_reader(self):
        import licensing
        with mock.patch.object(gateway.config, "LICENSE", True), mock.patch.object(gateway, "_plan", return_value={"brand": "hermit", "features": {}}), mock.patch.object(gateway.store, "test_readers", return_value=False):
            with mock.patch.object(licensing, "owner_org", return_value=True): self.assertTrue(gateway._testing("o1"))
            with mock.patch.object(licensing, "owner_org", return_value=False): self.assertFalse(gateway._testing("o1"))

    def test_an_older_account_is_asked_once_and_its_answers_are_kept_with_the_date(self):
        oid, code = self.org("Consent Co"); ck = self.signin(code)
        with mock.patch.object(gateway.config, "LICENSE", True): self._consent_checks(ck)

    def _consent_checks(self, ck):
        s, d, _ = self.call("GET", "/api/gate/consent", None, ck); self.assertEqual((s, d["done"]), (200, False))
        self.assertEqual(self.call("POST", "/api/gate/consent", {"terms": True}, ck)[0], 400)                    # both required answers are needed
        s, d, _ = self.call("POST", "/api/gate/consent", {"terms": True, "ai": True, "training": True}, ck); self.assertEqual((s, d["done"], d["training"]), (200, True, "yes"))
        self.assertTrue(self.call("GET", "/api/gate/consent", None, ck)[1]["done"])
        s, d, _ = self.call("POST", "/api/gate/consent", {"terms": True, "ai": True, "training": False}, ck); self.assertEqual(d["training"], "no")   # the training answer can be changed
        self.assertEqual(self.call("GET", "/api/gate/consent")[0], 401)

    def test_wizard_reads_with_the_claude_login_and_never_with_the_word_rules(self):
        global FAMILIES; FAMILIES = ["hermit"]
        oid, code = self.org("Wizard Co", status="Active"); store.set_test_readers(oid, True); ck = self.signin(code); self.call("POST", "/api/upload", headers=ck, raw=b"--b\r\nfile\r\n--b--")
        plan = {"brand": "wizard", "features": {}}; rules = ("word_rules", {"key": "rules"}); login = ("claude_login", {"key": "claude_cli", "model": "m", "consent_cloud": True})
        ask = {"upload_id": "up_user0001", "timeframe": {"mode": "all"}, "engine": {"key": "ollama", "model": "qwen"}}
        with mock.patch.object(gateway, "_plan", return_value=plan), mock.patch.object(engine_connector, "reader_for_app", return_value=rules), mock.patch.object(engine_connector, "tester_reader", return_value=login) as pick:
            SEEN.clear(); s, d, _ = self.call("POST", "/api/analyse", ask, ck); self.assertEqual(s, 200, d)
            pick.assert_called_with("ollama", "qwen")          # the page's model is handed over, and tester_reader replaces it with the owner's pick                                       # whatever the page asked for
            self.assertEqual(json.loads([b for m, p, b in SEEN if p == "/api/analyse"][-1])["engine"]["key"], "claude_cli")
            self.assertEqual(json.loads([b for m, p, b in SEEN if p == "/api/analyse"][-1])["engine"]["tracks_model"], "m")          # Wizard reads the Tracks with the model it chose
        with mock.patch.object(gateway, "_plan", return_value={"brand": "hermit", "features": {}}), mock.patch.object(engine_connector, "reader_for_app", return_value=rules), mock.patch.object(engine_connector, "tester_reader", return_value=login) as pick:
            SEEN.clear(); s, d, _ = self.call("POST", "/api/analyse", {**ask, "wizard": True}, ck); self.assertEqual(s, 200, d)          # the Wizard door of a testing organization
            pick.assert_called_with("ollama", "qwen"); self.assertNotIn("wizard", json.loads([b for m, p, b in SEEN if p == "/api/analyse"][-1]))
        with mock.patch.object(gateway, "_plan", return_value=plan), mock.patch.object(engine_connector, "reader_for_app", return_value=rules), mock.patch.object(engine_connector, "tester_reader", return_value=login) as pick:
            self.call("POST", "/api/analyse", {**ask, "engine": {"key": "ollama"}}, ck); pick.assert_called_with("ollama", None)          # the tester's own pick in the app
            self.call("POST", "/api/analyse", {**ask, "engine": {"key": "rules"}}, ck); pick.assert_called_with("claude_cli", None)         # never the word rules
        with mock.patch.object(gateway, "_plan", return_value=plan), mock.patch.object(engine_connector, "reader_for_app", return_value=rules), mock.patch.object(engine_connector, "tester_reader", return_value=None):
            SEEN.clear(); s, d, _ = self.call("POST", "/api/analyse", ask, ck); self.assertEqual((s, d["code"]), (503, "engine_down"))     # the login is off: no silent word rules
            self.assertEqual([p for m, p, b in SEEN if p == "/api/analyse"], [])

    def test_phantom_runs_only_where_the_engine_computer_can_run_it(self):
        global FAMILIES
        try:
            FAMILIES = ["hermit"]
            oid, code = self.org("No Phantom Here Co", status="Active"); store.set_addon(oid, "phantom", True)
            self.assertEqual(self.start(code)[2], "hermit")                                                  # owns both, the engine runs Hermit only: Hermit runs
            store.set_addon(oid, "hermit", False); s, d, fam = self.start(code); self.assertEqual((s, d["code"], fam), (503, "engine_down", None))   # Phantom only and not available: nothing is sent
            FAMILIES = []; self.assertEqual(engine_connector.families(), ["hermit"])                          # an engine that says nothing runs Hermit only
        finally: FAMILIES = ["hermit", "phantom"]

    def test_the_products_listing_and_defaults(self):
        oid, _ = self.org("List Family Co", status="Active")
        self.assertEqual((store.product_on(oid, "hermit"), store.product_on(oid, "phantom"), store.family_for(oid)), (True, False, "hermit"))
        row = [r for r in store.list_addons() if r["org_id"] == oid][0]; self.assertEqual((row["hermit"], row["phantom"]), (True, False))
        store.set_addon(oid, "phantom", True); self.assertTrue(store.product_on(oid, "phantom")); self.assertEqual(store.family_for(oid), "both")
        with self.assertRaises(ValueError): store.product_on(oid, "decipher")

    def test_phantoms_pages_of_a_job_reach_only_the_organization_that_made_it(self):
        oid, code = self.org("Pages Co", status="Active"); ck = self.signin(code); oid2, code2 = self.org("Other Pages Co", status="Active"); ck2 = self.signin(code2)
        self.call("POST", "/api/upload", headers=ck, raw=b"--b\r\nfile\r\n--b--")
        s, d, _ = self.call("POST", "/api/analyse", {"upload_id": "up_user0001", "timeframe": {"mode": "all"}, "engine": {"key": "rules"}}, ck); self.assertEqual(s, 200, d)   # the job is now this organization's
        s, d, _ = self.call("GET", "/api/jobs/job_user0001/phantom/results", headers=ck); self.assertEqual((s, d), (200, "<html>a Phantom page</html>") if isinstance(d, str) else (200, d))
        self.assertEqual(self.call("GET", "/api/jobs/job_user0001/phantom/results/health", headers=ck)[0], 200)
        self.assertEqual(self.call("GET", "/api/jobs/job_user0001/phantom/results", headers=ck2)[0], 404)                 # another organization cannot read it
        self.assertEqual(self.call("GET", "/api/jobs/job_user0001/phantom/results", headers={})[0], 401)                    # nor can anyone without the access code
        for bad in ("/api/jobs/job_user0001/phantom/../secret", "/api/jobs/job_user0001/phantom/a%2e%2e/b"):
            self.assertNotEqual(self.call("GET", bad, headers=ck)[0], 200, bad)
        self.assertEqual(self.call("POST", "/api/jobs/job_user0001/phantom/results", {}, ck)[0], 403)                      # reading only
        self.assertEqual(self.call("GET", "/phantom-static/style.css", headers=ck)[0], 200)                               # Phantom's own styles come with the app's files

    def test_a_read_is_counted_for_its_organization_once_and_uses_the_owners_reader(self):
        oid, code = self.org("Count Co"); ck = self.signin(code)
        s, d, _ = self.call("POST", "/api/upload", headers=ck, raw=b"--b\r\nfile\r\n--b--", ); self.assertEqual((s, d["upload_id"]), (200, "up_user0001"))
        ask = {"upload_id": "up_user0001", "timeframe": {"mode": "all"}, "engine": {"key": "claude_cli", "consent_cloud": True}, "tracks": ["escalation"]}
        s, d, _ = self.call("POST", "/api/analyse", ask, ck); self.assertEqual((s, d["job_id"]), (200, "job_user0001"))
        sent = json.loads([b for m, p, b in SEEN if p == "/api/analyse"][0]); self.assertEqual(sent["engine"]["key"], "rules"); self.assertNotIn("consent_cloud", sent["engine"])   # not the visitor's pick
        before = onboarding.keys if False else None
        for _ in range(3):
            s, d, _ = self.call("GET", "/api/jobs/job_user0001", headers=ck); self.assertEqual((s, d["state"]), (200, "done"))
        with store.db() as c:
            st = c.execute("SELECT COUNT(*) n, SUM(s.chats) m FROM stats s JOIN workplaces w ON w.id=s.workplace_id WHERE w.org_id=?", (oid,)).fetchone()
            use = c.execute("SELECT u.service FROM usage u JOIN workplaces w ON w.id=u.workplace_id WHERE w.org_id=?", (oid,)).fetchall()
        self.assertEqual((st["n"], st["m"]), (1, 12)); self.assertEqual([u["service"] for u in use], ["word_rules"])                          # counted once, for this organization
        self.assertEqual(self.call("GET", "/api/uploads/up_user0001/messages", headers=ck)[0], 200); self.assertEqual(self.call("DELETE", "/api/uploads/up_user0001", headers=ck)[0], 200)
        self.assertTrue(next(x for x in onboarding.steps(oid) if x["key"] == "first_read")["done"])
        self.assertTrue(next(x for x in onboarding.steps(oid) if x["key"] == "app")["done"])                                                   # the first open counts as the app connected

    def test_organizations_share_nothing(self):
        a, ca = self.org("Org A"); b, cb = self.org("Org B"); ka, kb = self.signin(ca), self.signin(cb)
        self.call("POST", "/api/upload", headers=ka, raw=b"x"); self.call("POST", "/api/analyse", {"upload_id": "up_user0001", "engine": {"key": "rules"}}, ka)
        self.assertEqual(self.call("GET", "/api/jobs/job_user0001", headers=kb)[0], 404)                                                       # B cannot read A's job
        self.assertEqual(self.call("GET", "/api/uploads/up_user0001/messages", headers=kb)[0], 404)
        self.assertEqual(self.call("DELETE", "/api/uploads/up_user0001", headers=kb)[0], 404)
        self.assertEqual(self.call("POST", "/api/analyse", {"upload_id": "up_user0001"}, kb)[0], 404)                                        # nor start one on A's upload
        self.call("POST", "/api/sources/upload", headers=ka, raw=b"x")
        s, d, _ = self.call("GET", "/api/sources", headers=ka); self.assertEqual([x["id"] for x in d["sources"]], ["up_src00001"])           # A sees only its own source, not "src_other0001"
        s, d, _ = self.call("GET", "/api/sources", headers=kb); self.assertEqual(d["sources"], [])
        self.assertEqual(self.call("POST", "/api/sources/up_src00001/analyse", {}, kb)[0], 404)
        s, d, _ = self.call("POST", "/api/sources/up_src00001/analyse", {}, ka, ); self.assertEqual((s, d["job_id"]), (200, "job_src00001"))
        self.assertEqual(self.call("GET", "/api/jobs/job_src00001", headers=ka)[0], 200)

    def test_an_added_file_is_still_its_organizations_after_a_restart(self):
        os.environ["PTB_KEEP_UPLOADS"] = "1"; self.addCleanup(os.environ.pop, "PTB_KEEP_UPLOADS", None)
        a, ca = self.org("Keep A"); b, cb = self.org("Keep B"); ka, kb = self.signin(ca), self.signin(cb)
        with gateway._added_db() as c: c.execute("DELETE FROM added")
        self.call("POST", "/api/sources/upload", headers=ka, raw=b"x")
        gateway.OWN.clear()                                                                                    # what a restart forgets
        s, d, _ = self.call("GET", "/api/sources", headers=ka); self.assertEqual([x["id"] for x in d["sources"]], ["up_src00001"])
        s, d, _ = self.call("GET", "/api/sources", headers=kb); self.assertEqual(d["sources"], [])
        self.assertEqual(self.call("DELETE", "/api/sources/up_src00001", headers=kb)[0], 404)
        self.assertEqual(self.call("POST", "/api/sources/up_src00001/analyse", {}, ka)[0], 200)
        self.assertEqual(self.call("DELETE", "/api/sources/up_src00001", headers=ka)[0], 200)
        gateway.OWN.clear()
        s, d, _ = self.call("GET", "/api/sources", headers=ka); self.assertEqual(d["sources"], [])             # removed is removed

    def test_a_file_the_server_dropped_is_sent_again_by_its_own_organization_only(self):
        a, ca = self.org("Device A"); b, cb = self.org("Device B"); ka, kb = self.signin(ca), self.signin(cb)
        with gateway._added_db() as c: c.execute("DELETE FROM added")
        gateway.OWN.clear()
        mine = {"id": "up_0123456789ab", "messages": []}
        self.assertEqual(self.call("GET", f"/api/sources/{mine['id']}/copy", headers=ka)[0], 404)          # not (or no longer) known
        s, d, _ = self.call("POST", "/api/sources/restore", mine, ka); self.assertEqual((s, d["id"]), (200, mine["id"]), d)
        self.assertEqual(self.call("GET", f"/api/sources/{mine['id']}/copy", headers=ka)[0], 200)
        with gateway._added_db() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM added").fetchone()[0], 0)     # nothing is written down about it
        SEEN.clear()
        s, d, _ = self.call("POST", "/api/sources/restore", mine, kb); self.assertEqual((s, d["code"]), (409, "not_yours"))
        self.assertEqual(self.call("GET", f"/api/sources/{mine['id']}/copy", headers=kb)[0], 404)
        self.assertEqual(self.call("POST", "/api/sources/restore", {"id": "src_0123456789ab"}, ka)[0], 409)          # only an added file has a copy
        self.assertEqual(self.call("POST", "/api/sources/restore", mine)[0], 401)                                    # and nobody without signing in
        self.assertFalse([x for x in SEEN if x[1].startswith("/api/sources")])                                       # none of that reached the engine

    def test_an_organization_keeps_only_so_many_files(self):
        os.environ["PTB_KEEP_UPLOADS"] = "1"; self.addCleanup(os.environ.pop, "PTB_KEEP_UPLOADS", None)
        a, ca = self.org("Full A"); b, cb = self.org("Full B"); ka, kb = self.signin(ca), self.signin(cb)
        with gateway._added_db() as c:
            c.execute("DELETE FROM added"); c.executemany("INSERT INTO added(id, org) VALUES(?, ?)", [(f"up_old{i:05d}", str(a)) for i in range(gateway.KEPT_PER_ORG)])
        s, d, _ = self.call("POST", "/api/sources/upload", headers=ka, raw=b"x"); self.assertEqual((s, d["code"]), (409, "too_many"))
        self.assertFalse([x for x in SEEN if x[1] == "/api/sources/upload"])                                   # it never reached the engine
        self.assertEqual(self.call("POST", "/api/sources/upload", headers=kb, raw=b"x")[0], 200)               # another organization has its own room

    def test_a_linked_page_belongs_to_the_organization_that_asked(self):
        a, ca = self.org("Link A"); b, cb = self.org("Link B"); ka, kb = self.signin(ca), self.signin(cb)
        gateway.LINK_TIMES.clear()
        s, d, _ = self.call("POST", "/api/sources/link", {"url": "https://forum.example/t/x/7"}, ka); self.assertEqual((s, d["id"]), (200, "up_link0001"))
        self.assertEqual(self.call("DELETE", "/api/sources/up_link0001", headers=kb)[0], 404)                                                   # B cannot touch A's page
        for _ in range(gateway.LINKS_A_MINUTE - 1): self.call("POST", "/api/sources/link", {"url": "https://forum.example/t/x/7"}, ka)
        self.assertEqual(self.call("POST", "/api/sources/link", {"url": "https://forum.example/t/x/7"}, ka)[0], 429)                            # ten a minute
        self.assertEqual(self.call("POST", "/api/sources/link", {"url": "https://forum.example/t/x/7"})[0], 401)                                # and nobody without signing in

    # ---- the owner stays in charge
    def test_pause_trial_end_cap_and_a_new_code_stop_the_app(self):
        oid, code = self.org("Control Co"); ck = self.signin(code)
        self.assertEqual(self.call("GET", "/api/options", headers=ck)[0], 200)
        store.set_org_limits(oid, status="Paused")
        s, d, _ = self.call("GET", "/api/options", headers=ck); self.assertEqual((s, d["code"]), (403, "not_allowed"))
        s, _, h = self.call("GET", "/", headers=ck); self.assertEqual((s, h["location"]), (302, "/login.html"))
        s, d, _ = self.call("POST", "/api/gate/login", {"code": code}); self.assertEqual((s, d["code"]), (403, "not_allowed"))              # and nobody new gets in
        store.set_org_limits(oid, status="Active"); self.assertEqual(self.call("GET", "/api/options", headers=ck)[0], 200)                    # back at once
        store.set_org_limits(oid, status="Trial", trial_end=int(time.time()) - 5)
        self.assertEqual(self.call("GET", "/api/options", headers=ck)[0], 403); store.set_org_limits(oid, status="Active", trial_end=None)
        store.add_workplace(oid, "Main"); store.record_usage(oid, "Main", "anthropic_api", 4, 20_000_000, 10_000_000, "claude-haiku-5-5", mode="report")      # 7 dollars of AI cost
        store.set_settings(**store.PRICE_DEFAULTS); store.set_org_limits(oid, cap_cents=500)
        s, d, _ = self.call("POST", "/api/upload", headers=ck, raw=b"x"); self.assertEqual((s, d["message"]), (403, "The monthly cost cap is reached. Please contact Felixa."))
        self.assertEqual(self.call("GET", "/api/options", headers=ck)[0], 200)                                                                  # looking is still allowed, only new reads stop
        store.set_org_limits(oid, cap_cents=0)
        store.regenerate_app_code(oid)
        s, d, _ = self.call("GET", "/api/options", headers=ck); self.assertEqual((s, d["code"]), (401, "locked"))                             # a new code signs the old session out
        s, d, _ = self.call("POST", "/api/gate/login", {"code": code}); self.assertEqual(s, 401)                                              # and the old code no longer works

    def test_no_reader_means_a_plain_message(self):
        oid, code = self.org("No Reader Co"); ck = self.signin(code); self.call("POST", "/api/upload", headers=ck, raw=b"x")
        old = engine_connector.BASE; engine_connector.BASE = "http://127.0.0.1:9"
        try: s, d, _ = self.call("POST", "/api/analyse", {"upload_id": "up_user0001"}, ck); self.assertEqual((s, d["code"]), (503, "engine_down"))
        finally: engine_connector.BASE = old

    # ---- the owner's side
    def test_owner_and_admin_see_the_code_a_viewer_does_not_and_a_new_one_replaces_it(self):
        oid = store.create_org("Access Co", "US", "Team", "Active")
        s, d, _ = self.call("GET", f"/api/orgs/{oid}/appaccess", headers=self.owner, host="dash.test"); self.assertEqual(s, 200)
        self.assertEqual((d["enabled"], d["url"]), (True, "https://app.test")); code = d["code"]; self.assertEqual(code, store.app_code(oid))
        self.assertTrue(any(a["action"] == "appaccess.create" for a in store.audit_log(50)))
        for role, email in (("admin", "gate-admin@example.com"), ("viewer", "gate-viewer@example.com")):
            store.put_owner(email, auth.hash_password(PW), None, is_owner=False)
            with store.db() as c: c.execute("INSERT OR REPLACE INTO memberships VALUES(?,?,?)", (email, oid, role))
            t = auth.new_token(); store.add_session(auth.token_hash(t), email, 1); ck = {"Cookie": "hermit_session=" + t}
            s, d, _ = self.call("GET", f"/api/orgs/{oid}/appaccess", headers=ck, host="dash.test"); self.assertEqual(s, 200 if role == "admin" else 404, role)
            if role == "admin":
                s, d, _ = self.call("POST", f"/api/orgs/{oid}/appaccess", {"action": "new"}, ck, host="dash.test"); self.assertEqual(s, 200); self.assertNotEqual(d["code"], code); code = d["code"]
            else:
                self.assertEqual(self.call("POST", f"/api/orgs/{oid}/appaccess", {"action": "new"}, ck, host="dash.test")[0], 403)
        self.assertEqual(store.app_code(oid), code); self.assertTrue(any(a["action"] == "appaccess.new" for a in store.audit_log(50)))
        self.assertEqual(self.call("GET", f"/api/orgs/{oid}/appaccess", host="dash.test")[0], 401)

    def test_the_visitors_address_comes_from_caddy_only_on_this_machine(self):
        class Fake:
            def __init__(s, peer, xff): s.client_address = (peer, 1); s.headers = {"X-Forwarded-For": xff} if xff else {}
        self.assertEqual(server.H.client_ip(Fake("127.0.0.1", "203.0.113.9, 10.0.0.1")), "203.0.113.9")
        self.assertEqual(server.H.client_ip(Fake("198.51.100.4", "203.0.113.9")), "198.51.100.4")          # a stranger cannot pick the address it is counted under
        self.assertEqual(server.H.client_ip(Fake("127.0.0.1", "not an address")), "127.0.0.1")


if __name__ == "__main__": unittest.main()
