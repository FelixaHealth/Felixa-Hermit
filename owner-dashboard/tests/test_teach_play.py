"""Teach Play mode (#play): the files are served, the rules match the server, a Play answer is stored exactly like a desktop answer, the numbers are real, pools still hold."""
import http.client, itertools, json, os, re, shutil, subprocess, sys, tempfile, threading, time, unittest
os.environ["HERMIT_DATA"] = tempfile.mkdtemp(); os.environ["HERMIT_PORT"] = "0"
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import auth, store, server, teach_store as TS, teach_play as PL
from http.server import ThreadingHTTPServer

WEB = os.path.join(HERE, "web"); TESTS = os.path.join(HERE, "tests")
PW = "correct horse battery"
NODE = shutil.which("node")
M = lambda n: [{"who": "AB"[i % 2], "text": f"made-up line {i}"} for i in range(n)]


def read(n):
    with open(os.path.join(WEB, n), encoding="utf-8") as f: return f.read()


def node_json(code, env=None):
    return json.loads(subprocess.run([NODE, "-e", code], capture_output=True, text=True, check=True, timeout=60, env={**os.environ, **(env or {})}).stdout)


class Served(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        TS.PATH = os.path.join(os.environ["HERMIT_DATA"], "play.db")
        cls.so, cls.sr = auth.new_totp_secret(), auth.new_totp_secret()
        store.put_owner("play-owner@example.com", auth.hash_password(PW), cls.so)
        store.put_owner("play-rater@example.com", auth.hash_password(PW), cls.sr, is_owner=False)
        TS.add_item("pl_s1", "sample", M(6), {"T": 1, "I": 2, "E": 4, "tox": [2], "hr": []}, {"T": 1, "I": 3, "E": 4, "tox": [], "hr": []}, rank=1)
        TS.add_item("pl_s2", "sample", M(5), {"T": 1, "I": 2, "tox": [], "hr": []}, {"T": 1, "I": 2, "tox": [], "hr": []}, rank=2, gold={"tie": {"T": 1, "I": 2}, "th": {"tox": [], "hr": []}})
        TS.add_item("weak_pl1", "sample", M(4), {"T": 0, "I": 1, "tox": [], "hr": []}, {"T": 0, "I": 1, "tox": [], "hr": []}, rank=3)
        TS.add_item("pl_real_001", "real", M(5), {"T": 1, "I": 2, "tox": [], "hr": []}, {"T": 1, "I": 2, "tox": [], "hr": []}, consent=True, rank=4)
        TS.add_teacher("play-rater@example.com", "play-owner@example.com", ["sample"])
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls): cls.httpd.shutdown()

    def req(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        h = dict(headers or {}); 
        if body is not None: h["Content-Type"] = "application/json"
        c.request(method, path, json.dumps(body) if body is not None else None, h)
        r = c.getresponse(); data = r.read(); c.close(); return r, data

    def login(self, email, sec):
        auth._fails.clear(); store.set_totp_last(email, 0)
        r, d = self.req("POST", "/api/login", {"email": email, "password": PW})
        r, d = self.req("POST", "/api/login/code", {"ticket": json.loads(d)["ticket"], "code": auth._code(sec, int(time.time()) // 30)})
        return {"Cookie": r.getheader("Set-Cookie").split(";")[0]}

    def test_files_are_served_and_versioned(self):
        r, body = self.req("GET", "/teach.html", headers=self.login("play-owner@example.com", self.so)); html = body.decode()
        for n in ("teach_play.js", "teach_play.css", "teach.js", "teach_lab.js", "teach_lab.css"):
            self.assertRegex(html, r'(src|href)="/%s\?v=\d+"' % re.escape(n))
            self.assertEqual(self.req("GET", "/" + n)[0].status, 200, n)
        self.assertIn("viewport-fit=cover", html)

    def test_csp_safe_no_inline_styles_no_external_fonts(self):
        js, css = read("teach_play.js"), read("teach_play.css")
        self.assertNotRegex(js, r'style="'); self.assertNotIn("@import", css); self.assertNotRegex(css + js, r"https?://|fonts\.googleapis")
        self.assertRegex(css, r"\.pl-m\{[^}]*min-height:48px"); self.assertRegex(css, r"\.pl-btn\{min-height:52px"); self.assertIn("prefers-reduced-motion:no-preference", css)
        self.assertIn("env(safe-area-inset-bottom)", css)

    def test_no_speed_reward_no_leaderboard_no_gold_in_the_play_files(self):
        js = re.sub(r"/\*.*?\*/", "", read("teach_play.js"), count=1, flags=re.S)       # the header comment names what is refused
        for bad in ("leaderboard", "is_gold", "gold", "Date.now() - P.t0 <", "speed bonus"):
            self.assertNotIn(bad, js, bad)

    def test_play_route_numbers_are_real_and_nothing_secret_leaves(self):
        ck = self.login("play-rater@example.com", self.sr)
        r, d = self.req("GET", "/api/teach/play", headers=ck); st = json.loads(d)
        self.assertEqual((st["chats_done"], st["teaching"]["mine"], st["finished"]), (0, 0, []))
        self.assertIsNone(st["teaching"]["ollama_match"]["pct"]); self.assertNotIn("owner", st)
        TS.save_answer("pl_s1", "tie", "play-rater@example.com", "a"); TS.save_answer("pl_s1", "th", "play-rater@example.com", "a")
        st = json.loads(self.req("GET", "/api/teach/play", headers=ck)[1])
        self.assertEqual((st["chats_done"], len(st["finished"]), st["teaching"]["ollama_match"]), (1, 1, {"blocks": 2, "same": 2, "pct": 100}))
        self.assertNotRegex(json.dumps(st), r"gold|play-rater@|play-owner@")
        ow = json.loads(self.req("GET", "/api/teach/play", headers=self.login("play-owner@example.com", self.so))[1])
        self.assertIn("train_url", ow["owner"]); self.assertIsNone(ow["owner"]["last_model"])

    def test_agreeing_chats_need_two_people_and_skip_gold(self):
        before = PL.state(("play-owner@example.com", True), None)["teaching"]["agreeing_chats"]
        for e in ("x1@example.com", "x2@example.com"):
            TS.save_answer("pl_s2", "tie", e, "a")       # gold chat: never counted
            TS.save_answer("pl_real_001", "tie", e, "a")
        self.assertEqual(PL.state(("play-owner@example.com", True), None)["teaching"]["agreeing_chats"], before + 1)

    def test_rater_with_pool_sample_only_gets_sample_chats_through_next(self):
        ck = self.login("play-rater@example.com", self.sr); seen = set()
        for _ in range(10):
            it = json.loads(self.req("GET", "/api/teach/next", headers=ck)[1])["item"]
            if not it: break
            seen.add(it["id"])
            for b in ("tie", "th"): self.req("POST", "/api/teach/answer", {"item": it["id"], "block": b, "choice": "a"}, ck)
        self.assertTrue(seen) and self.assertFalse(seen & {"weak_pl1", "pl_real_001"})
        r, _ = self.req("POST", "/api/teach/answer", {"item": "pl_real_001", "block": "tie", "choice": "a"}, ck); self.assertEqual(r.status, 404)


@unittest.skipUnless(NODE, "node is not installed")
class Rules(unittest.TestCase):
    def test_play_order_rules_equal_the_server_rules(self):
        """For every way to put T, I, E, B on a 5-message chat, asking in Play order accepts exactly what the server accepts."""
        n = 5; opts = [None, *range(n)]; combos = list(itertools.product(opts, repeat=4))
        code = f'const m=require({json.dumps(os.path.join(WEB, "teach_play.js"))});const n={n},o=[null,0,1,2,3,4];const out=[];' + '''
        for(const T of o)for(const I of o)for(const E of o)for(const B of o){const want={T,I,E,B};const ans={};let ok=true;
          for(const k of ["T","I","E","B"]){const v=want[k];if(v===null){ans[k]=null;continue}if(m.playBlocked(k,v,ans)){ok=false;break}ans[k]=v}
          out.push(ok?1:0)}console.log(JSON.stringify(out))'''
        js = node_json(code)
        self.assertEqual(len(js), len(combos))
        for (T, I, E, B), ok in zip(combos, js):
            own = {k: v for k, v in zip("TIEB", (T, I, E, B)) if v is not None}
            try: TS.clean_own(own, n, "tie"); srv = 1
            except ValueError: srv = 0
            self.assertEqual(ok, srv, (T, I, E, B))

    def test_streak_xp_and_level_come_from_finish_times(self):
        code = f'const m=require({json.dumps(os.path.join(WEB, "teach_play.js"))});const D=86400,now=Date.UTC(2026,11,1,12)/1000;' + '''
        const f=[now-3*D,now-2*D,now-D,now-100,now-50];console.log(JSON.stringify([m.playStats(f,now),m.playStats([now-2*D],now),m.playStats([],now)]))'''
        a, b, c = node_json(code, {"TZ": "UTC"})
        self.assertEqual((a["streak"], a["xp"], a["today"], a["level"], a["goal"]), (4, 50, 2, 2, 10))
        self.assertEqual((b["streak"], b["today"]), (0, 0)); self.assertEqual((c["xp"], c["levelName"]), (0, "Newcomer"))


@unittest.skipUnless(NODE, "node is not installed")
class SameRow(unittest.TestCase):
    """A Play answer and a desktop answer for the same chat and the same marks give the same stored row. The sandbox runs the real teach.js (desktop screen) and the real teach_play.js."""
    def test_same_request_and_same_stored_row(self):
        TS.PATH = os.path.join(tempfile.mkdtemp(), "parity.db")
        a = {"T": 1, "I": 2, "E": 4, "tox": [2], "hr": []}; b = {"T": 1, "I": 3, "E": 4, "tox": [], "hr": []}
        msgs = M(6); item = {"id": "par1", "messages": msgs, "a": a, "b": b, "reader_a": "ollama", "reader_b": "claude"}
        marks = lambda **k: {"T": None, "I": None, "E": None, "B": None, "tox": [], "hr": [], "de": [], **k}
        scen = [("equals reader a", marks(T=1, I=2, E=4, tox=[2])), ("equals reader b", marks(T=1, I=3, E=4)), ("own marks", marks(T=0, I=2, E=3, B=5, tox=[1, 4], hr=[4], de=[5])),
                ("only D", marks(de=[3])), ("no marks at all", marks()), ("own T only", marks(T=2)), ("I and E on one message", marks(T=0, I=3, E=3))]
        TS.add_item("par1", "sample", msgs, a, b, rank=1)
        sc = os.path.join(tempfile.mkdtemp(), "s.json")
        with open(sc, "w") as f: json.dump([{"name": n, "item": item, "marks": m} for n, m in scen], f)
        res = json.loads(subprocess.run([NODE, os.path.join(TESTS, "play_parity.js"), os.path.join(WEB, "teach.js"), os.path.join(WEB, "teach_play.js"), sc], capture_output=True, text=True, check=True, timeout=60).stdout)
        self.assertEqual(len(res), len(scen))
        for r in res:
            self.assertEqual(r["desktop"], r["play"], r["name"])          # same request bodies
            TS.add_teacher("desk@example.com", "o"); TS.add_teacher("play@example.com", "o")
            for who, bodies in (("desk@example.com", r["desktop"]), ("play@example.com", r["play"])):
                for body in bodies: TS.save_answer(body["item"], body["block"], who, body["choice"], body["own"], 1234)
            with TS.db() as c:
                rows = lambda who: [tuple(x) for x in c.execute("SELECT item_id, block, choice, own FROM answers WHERE teacher=? ORDER BY block", (who,))]
                self.assertEqual(rows("desk@example.com"), rows("play@example.com"), r["name"])
                self.assertEqual(len(rows("play@example.com")), 2)
                c.execute("DELETE FROM answers")
        # choice semantics: reader a, reader b, own
        self.assertEqual([x["choice"] for x in res[0]["play"]], ["a", "a"]); self.assertEqual(res[1]["play"][0]["choice"], "b"); self.assertEqual(res[2]["play"][0]["choice"], "n")


if __name__ == "__main__":
    unittest.main()
