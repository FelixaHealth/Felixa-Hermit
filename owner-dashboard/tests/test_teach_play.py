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
                ("only D", marks(de=[3])), ("no marks at all", marks()), ("own T only", marks(T=2)), ("I and E on one message", marks(T=0, I=3, E=3)),
                ("repeated I and E", marks(T=0, I=[2, 4], E=[3, 5], B=None)), ("repeats equal reader a only on firsts", marks(T=1, I=[2, 3], E=4)), ("repeated I, own B", marks(T=0, I=[1, 2, 3], E=[3, 4], B=5))]
        TS.add_item("par1", "sample", msgs, a, b, rank=1)
        sc = os.path.join(tempfile.mkdtemp(), "s.json")
        pats = {"equals reader a": [], "own marks": ["tit_for_tat", "blame_shifting"], "no marks at all": ["pile_on"]}
        with open(sc, "w") as f: json.dump([{"name": n, "item": item, "marks": m, **({"pat": pats[n]} if n in pats else {})} for n, m in scen], f)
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
        # repeats: stored as the first I and E plus I_more and E_more, exactly what the desktop screen sends
        rep = next(r for r in res if r["name"] == "repeated I and E")
        self.assertEqual((rep["play"][0]["own"]["I_more"], rep["play"][0]["own"]["E_more"]), ([4], [5]))
        self.assertNotIn("B_more", rep["play"][0]["own"]); self.assertNotIn("T_more", rep["play"][0]["own"])
        # pattern answers: same body, same stored row ("none" for an empty answer, a sorted list otherwise)
        TS.add_teacher("pd@example.com", "o"); TS.add_teacher("pp@example.com", "o")
        for r in res:
            if not r["pats"]: continue
            self.assertEqual(len(r["pats"]["desktop"]), 1, r["name"])
            d, p = r["pats"]["desktop"][0], r["pats"]["play"][0]
            self.assertEqual((d["item"], d["ms"], sorted(d["patterns"]) if isinstance(d["patterns"], list) else d["patterns"]), (p["item"], p["ms"], sorted(p["patterns"]) if isinstance(p["patterns"], list) else p["patterns"]))
            for who in ("pd@example.com", "pp@example.com"):
                TS.save_answer("par1", "tie", who, "n", {"T": 0, "I": 1, "E": 2}, 1)
            TS.save_pattern("par1", "pd@example.com", d["patterns"], 5); TS.save_pattern("par1", "pp@example.com", p["patterns"], 5)
            with TS.db() as c:
                row = lambda who: c.execute("SELECT patterns FROM pattern_answers WHERE item_id='par1' AND teacher=?", (who,)).fetchone()[0]
                self.assertEqual(row("pd@example.com"), row("pp@example.com"), r["name"])
            with TS.db() as c: c.execute("DELETE FROM pattern_answers"); c.execute("DELETE FROM answers WHERE teacher IN ('pd@example.com','pp@example.com')")
        empty = next(r for r in res if r["name"] == "equals reader a")["pats"]["play"][0]
        self.assertEqual(empty["patterns"], "none")
        # choice semantics: reader a, reader b, own
        self.assertEqual([x["choice"] for x in res[0]["play"]], ["a", "a"]); self.assertEqual(res[1]["play"][0]["choice"], "b"); self.assertEqual(res[2]["play"][0]["choice"], "n")


def js(expr):
    code = f'const m=require({json.dumps(os.path.join(WEB, "teach_play.js"))});console.log(JSON.stringify({expr}))'
    return node_json(code)


@unittest.skipUnless(NODE, "node is not installed")
class MultiMarks(unittest.TestCase):
    def test_play_multi_pick_rules_equal_the_server_rules(self):
        """Every T, I list, E list and B on a 5-message chat: asking in Play order (each tapped message checked against the answers so far) accepts exactly what clean_own accepts."""
        n = 5; subs = [()] + [c for r in (1, 2) for c in itertools.combinations(range(n), r)]
        cases = [(T, I, E, B) for T in [None, *range(n)] for I in subs for E in subs for B in [None, *range(n)]]
        code = f'const m=require({json.dumps(os.path.join(WEB, "teach_play.js"))});const n=5;' + '''
        const subs=[[]];for(let a=0;a<n;a++)subs.push([a]);for(let a=0;a<n;a++)for(let b=a+1;b<n;b++)subs.push([a,b]);
        const o=[null,0,1,2,3,4],out=[];
        for(const T of o)for(const I of subs)for(const E of subs)for(const B of o){const ans={};let ok=1;
          if(T!==null){if(m.playBlocked("T",T,ans))ok=0;ans.T=T}
          for(const [k,l] of [["I",I],["E",E]]){for(const x of l)if(ok&&m.playBlocked(k,x,ans))ok=0;ans[k]=[...l]}
          if(B!==null&&ok&&m.playBlocked("B",B,ans))ok=0;out.push(ok)}
        console.log(JSON.stringify(out))'''
        res = node_json(code); self.assertEqual(len(res), len(cases))
        for (T, I, E, B), ok in zip(cases, res):
            own = {}
            if T is not None: own["T"] = T
            if B is not None: own["B"] = B
            if I: own["I"] = I[0]; own.update({"I_more": list(I[1:])} if len(I) > 1 else {})
            if E: own["E"] = E[0]; own.update({"E_more": list(E[1:])} if len(E) > 1 else {})
            try: TS.clean_own(own, n, "tie"); srv = 1
            except ValueError: srv = 0
            self.assertEqual(ok, srv, (T, I, E, B))

    def test_b_is_never_repeatable(self):
        with self.assertRaises(ValueError): TS.clean_own({"T": 0, "I": 1, "E": 2, "B": 3, "B_more": [4]}, 5, "tie")
        q = {x["k"]: x for x in js("m.PLAY_Q")}
        self.assertFalse(q["B"]["multi"]); self.assertFalse(q["T"]["multi"]); self.assertTrue(q["I"]["multi"] and q["E"]["multi"])
        self.assertIn("marked once", q["B"]["once"])

    def test_own_marks_are_lists_first_is_the_first_mark(self):
        o = js('m.playOwn({T:2,I:[5,3],E:[3,3],B:null,tox:[4,1],hr:[],de:[]})')
        self.assertEqual((o["T"], o["I"], o["E"], o["B"], o["tox"]), ([2], [3, 5], [3], [], [1, 4]))


@unittest.skipUnless(NODE, "node is not installed")
class TimeFrame(unittest.TestCase):
    def test_times_chips_and_wrap(self):
        msgs = [{"t": "23:50"}, {"t": "23:58"}, {"t": "00:20"}, {"t": ""}, {"t": "00:25"}, {"t": "00:10"}, {"t": "25:99"}, {"t": "00:30"}]
        t = js(f"m.playTimes({json.dumps(msgs)})")
        self.assertEqual([x and (x["m"], x["day"]) for x in t], [(1430, 0), (1438, 0), (1460, 1), None, (1465, 1), None, None, (1470, 1)])    # the step back to 00:10 is out of order, 25:99 is unreadable
        gap = lambda a, b: js(f"m.playGap({json.dumps(a)},{json.dumps(b)})")
        self.assertIsNone(gap({"m": 0, "day": 0}, {"m": 4.9, "day": 0})); self.assertEqual(gap({"m": 0, "day": 0}, {"m": 5, "day": 0}), "5 min later")
        self.assertEqual(gap({"m": 0, "day": 0}, {"m": 120, "day": 0}), "2 h later"); self.assertEqual(gap({"m": 0, "day": 0}, {"m": 140, "day": 0}), "2 h 20 min later")
        self.assertEqual(gap({"m": 1430, "day": 0}, {"m": 1460, "day": 1}), "30 min later, next day")
        self.assertIsNone(gap(None, {"m": 5, "day": 0})); self.assertIsNone(gap({"m": 5, "day": 0}, None))

    def test_frame_sentences_and_missing_times(self):
        msgs = [{"t": "12:00"}, {"t": "12:04"}, {"t": "12:13"}, {"t": ""}, {"t": "12:21"}]
        f = js(f"m.playFrame({json.dumps(msgs)},{{T:0,I:1,E:2,B:4}})")
        self.assertEqual([(r["label"], r["text"]) for r in f["rows"]], [("Tension to incident", "4 min"), ("Incident to escalation", "9 min"), ("Escalation to breakdown", "8 min")])
        self.assertEqual(f["whole"]["text"], "21 min")
        g = js(f"m.playFrame({json.dumps(msgs)},{{T:0,I:1,E:3,B:4}})")
        self.assertEqual([r["text"] for r in g["rows"]], ["4 min", "time not available", "time not available"]); self.assertEqual(g["whole"]["text"], "21 min")   # never computed from a message without a time
        h = js(f"m.playFrame({json.dumps(msgs)},{{I:2,E:2}})"); self.assertEqual(h["rows"][0]["text"], "same message")
        self.assertIn("at least two", js(f"m.playFrame({json.dumps(msgs)},{{T:1}})")["text"])
        wrap = js('m.playFrame([{t:"23:50"},{t:"23:58"},{t:"00:20"}],{T:0,I:1,E:2})'); self.assertEqual(wrap["whole"]["text"], "30 min")
        nodate = js('m.playFrame([{},{},{}],{T:0,I:1,E:2})'); self.assertEqual(nodate["whole"]["text"], "time not available")
        self.assertEqual(js('m.playDur(0.3)'), "under 1 min")

    def test_no_timer_no_countdown_in_play(self):
        src = re.sub(r"/\*.*?\*/", "", read("teach_play.js"), count=1, flags=re.S)
        for bad in ("setInterval", "countdown", "setTimeout"): self.assertNotIn(bad, src)


@unittest.skipUnless(NODE, "node is not installed")
class FocusedView(unittest.TestCase):
    def plan(self, n, a=None, b=None, sug=None, pm=None):
        item = {"messages": [{"who": "A", "text": "x", "t": ""}] * n, "a": a or {}, "b": b or {}, "suggestions": sug or []}
        return js(f"m.playFocusPlan({json.dumps(item)},{json.dumps(pm or {})})")

    def shown(self, v): return [i for i, x in enumerate(v) if x]

    def test_context_merge_and_real_numbers(self):
        p = self.plan(40, a={"T": 10, "I": 11, "E": 13, "tox": [30], "hr": []}, b={})
        self.assertEqual(self.shown(p["visible"]), list(range(9, 15)) + list(range(28, 33)))     # T,I,E with 1 around (9..14), toxic with 2 around (28..32)
        lay = js(f"m.playLayout({json.dumps(p['visible'])})")
        self.assertEqual([(x["type"], x["from"], x["to"]) for x in lay], [("gap", 0, 8), ("run", 9, 14), ("gap", 15, 27), ("run", 28, 32), ("gap", 33, 39)])    # message numbers are positions in the real chat
        q = self.plan(30, a={"tox": [5]}, b={"hr": [9]})                                     # 3..7 and 7..11 touch: one run
        self.assertEqual(self.shown(q["visible"]), list(range(3, 12)))
    def test_two_apart_is_merged_three_is_not(self):
        two = self.plan(30, a={"T": 5, "I": 9})       # 4..6 and 8..10 with one message between: merged
        self.assertTrue(all(two["visible"][4:11]))
        three = self.plan(30, a={"T": 5, "I": 11})    # 4..6 and 10..12: 3 hidden between, kept apart
        self.assertEqual(self.shown(three["visible"]), [4, 5, 6, 10, 11, 12])
        mid = self.plan(30, a={"T": 5, "I": 10})      # 4..6 and 9..11: 2 hidden between, merged
        self.assertEqual(self.shown(mid["visible"]), list(range(4, 12)))

    def test_pattern_span_is_whole_and_unbroken(self):
        sug = [{"reader": "x", "pattern": "tit_for_tat", "why": "Messages 3 and 20 hit back."}]
        p = self.plan(40, sug=sug, pm={"tit_for_tat": {"I": True}})
        self.assertEqual(self.shown(p["visible"]), list(range(0, 20)))                       # first to last evidence message (3 to 20), everything between included; the 2 hidden before it are closed up
        marks = self.plan(40, a={"I": 5, "E": 25}, sug=[{"reader": "x", "pattern": "tit_for_tat", "why": ""}], pm={"tit_for_tat": {"I": True, "E": True}})
        self.assertEqual(self.shown(marks["visible"]), list(range(4, 27)))
        bad = self.plan(10, sug=[{"reader": "x", "pattern": "tit_for_tat", "why": "Message 99 and message 0."}])
        self.assertFalse(bad["flagged"])

    def test_calm_chat_shows_the_ends_not_nothing(self):
        p = self.plan(20)
        self.assertFalse(p["flagged"]); self.assertEqual(self.shown(p["visible"]), [0, 1, 2, 17, 18, 19])
        short = self.plan(6); self.assertEqual(self.shown(short["visible"]), list(range(6)))
        self.assertTrue(any(self.plan(20)["visible"]))

    def test_layout_keeps_what_the_rater_marked_or_opened(self):
        p = self.plan(30, a={"T": 10})
        lay = js(f"m.playLayout({json.dumps(p['visible'])},new Set([20,21]))")
        self.assertIn(("run", 20, 21), [(x["type"], x["from"], x["to"]) for x in lay])

    def test_one_in_five_is_stable_and_about_a_fifth(self):
        n = js("m.PLAY_FULL_ONE_IN"); self.assertEqual(n, 5)
        ids = [f"chat{i}" for i in range(2000)]
        res = js(f"{json.dumps(ids)}.map(i=>m.playFullView(i,'r1')?1:0)"); res2 = js(f"{json.dumps(ids)}.map(i=>m.playFullView(i,'r1')?1:0)")
        self.assertEqual(res, res2); self.assertTrue(300 < sum(res) < 500, sum(res))
        other = js(f"{json.dumps(ids)}.map(i=>m.playFullView(i,'r2')?1:0)"); self.assertNotEqual(res, other)
        self.assertIn("PLAY_FULL_ONE_IN = 5", read("teach_play.js"))

    def test_whole_chat_button_always_there_and_gap_lines_say_nothing_flagged(self):
        src = read("teach_play.js")
        self.assertIn('data-pl="whole"', src); self.assertIn("hidden, nothing flagged.", src); self.assertIn("Tap to open", src)
        self.assertNotIn("focused_view", src)          # nothing is stored about the focused view: the schema has no column for it


@unittest.skipUnless(NODE, "node is not installed")
class PatternStep(unittest.TestCase):
    ITEM = {"messages": [{"who": "A", "text": "x", "t": ""}] * 12, "a": {"T": 1, "I": 3, "E": 5}, "b": {"T": 1, "I": 3, "E": 6},
            "suggestions": [{"reader": "ollama", "pattern": "boundary_testing", "why": "Message 4 is a smaller ask."}, {"reader": "claude", "pattern": "tit_for_tat", "why": ""},
                            {"reader": "claude", "pattern": "boundary_testing", "why": ""}, {"reader": "claude", "pattern": "pile_on", "why": "messages 2 and 3"}]}
    PM = {"boundary_testing": {"T": True, "I": True, "E": True, "B": False}, "tit_for_tat": {"T": False, "I": True, "E": True, "B": False}, "pile_on": {"T": False, "I": True, "E": True, "B": False}}

    def cands(self, own=None, item=None):
        own = own or {"T": [1], "I": [3], "E": [5], "B": []}
        return js(f"m.playCandidates({json.dumps(item or self.ITEM)},{json.dumps(self.PM)},{json.dumps(own)},new Set(['boundary_testing','tit_for_tat','pile_on']))")

    def test_only_the_suggested_patterns_each_once_strongest_first(self):
        c = self.cands()
        self.assertEqual([x["key"] for x in c], ["boundary_testing", "tit_for_tat", "pile_on"])     # two readers named boundary_testing; then the order given
        self.assertEqual(c[0]["strength"], 2)
        self.assertEqual(c[0]["hl"], [1, 3, 5]); self.assertEqual([(r["k"], r["ns"]) for r in c[0]["rests"]], [("T", [1]), ("I", [3]), ("E", [5])])
        self.assertEqual(c[0]["noted"], [3])
        self.assertEqual(c[2]["noted"], [1, 2])
        self.assertNotIn("ollama", json.dumps(c)); self.assertNotIn("claude", json.dumps(c))       # blind: no reader's name on a card

    def test_nothing_suggested_means_no_candidates_and_no_library_dump(self):
        item = {**self.ITEM, "suggestions": []}
        self.assertEqual(self.cands(item=item), [])
        self.assertEqual(js(f"m.playCandidates({json.dumps(self.ITEM)},{{}},{{}},new Set(['x']))"), [])         # a suggestion outside the library is dropped
        src = read("teach_play.js")
        self.assertEqual(len(re.findall(r"pickListHTML\(\)", src)), 4)       # defined once; used only by the opened picker, its search box and its toggle: the 39 are never listed by default
        self.assertRegex(src, r"C\.adding\s*\?\s*`<div class=\"pl-pick\"")

    def test_stored_value(self):
        self.assertEqual(js("m.playPatternValue([])"), "none")
        self.assertEqual(js("m.playPatternValue(['tit_for_tat','pile_on','tit_for_tat'])"), ["pile_on", "tit_for_tat"])

    def test_pattern_needs_t_i_e_like_the_desktop_screen(self):
        src = read("teach_play.js")
        self.assertIn('["T", "I", "E"].every((k) => own[k].length)', src)
        TS.PATH = os.path.join(tempfile.mkdtemp(), "pat.db")
        TS.add_item("pp1", "sample", M(6), {"T": 0, "I": 1, "tox": [], "hr": []}, {"T": 0, "I": 1, "tox": [], "hr": []}, rank=1)
        TS.add_teacher("pt@example.com", "o"); TS.save_answer("pp1", "tie", "pt@example.com", "a", None, 1)
        with self.assertRaises(ValueError): TS.save_pattern("pp1", "pt@example.com", ["tit_for_tat"], 1)

    def test_route_gives_marks_and_copy_equals_docs(self):
        import teach_patterns as P
        self.assertEqual(set(P.MARKS), P.KEYS)
        self.assertEqual(set(P.MARKS["boundary_testing"].keys()), {"T", "I", "E", "B"}); self.assertTrue(P.MARKS["boundary_testing"]["E"]); self.assertFalse(P.MARKS["love_bombing"]["T"])
        docs = os.path.join(os.path.dirname(HERE), "docs", "pattern_tieb.json")
        if os.path.exists(docs):
            with open(docs, encoding="utf-8") as f, open(os.path.join(HERE, "pattern_tieb.json"), encoding="utf-8") as g: self.assertEqual(json.load(f), json.load(g))

    def test_t_question_uses_the_new_definition(self):
        q = {x["k"]: x for x in js("m.PLAY_Q")}["T"]
        self.assertEqual(q["q"], "Where does the tension start?")
        self.assertIn("set the other person off", q["help"]); self.assertIn("T is message 4", q["more"]); self.assertIn("No visible reaction, no T", q["more"])


if __name__ == "__main__":
    unittest.main()
