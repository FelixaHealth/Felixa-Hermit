"""Teach front end: the Training Lab files are served, the hash routes are plain ASCII, and the pure number helpers give the right numbers."""
import http.client, json, os, re, shutil, subprocess, sys, tempfile, threading, time, unittest
os.environ["HERMIT_DATA"] = tempfile.mkdtemp(); os.environ["HERMIT_PORT"] = "0"
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import auth, store, server, teach_store as TS
from http.server import ThreadingHTTPServer

WEB = os.path.join(HERE, "web")
PW = "correct horse battery"
ROUTES = ["overview", "play", "rate", "data", "dashboard", "accuracy", "marks", "models", "study"]      # Home, Play, Rate chats, Chats and raters, and Results with its five tabs


def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read()


class Served(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        TS.PATH = os.path.join(os.environ["HERMIT_DATA"], "teach_ui.db")
        cls.secret = auth.new_totp_secret()
        store.put_owner("ui-owner@example.com", auth.hash_password(PW), cls.secret)
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls): cls.httpd.shutdown()

    def get(self, path, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port); c.request("GET", path, headers=headers or {})
        r = c.getresponse(); body = r.read(); c.close(); return r.status, r.getheader("Content-Type") or "", body

    def cookie(self):
        auth._fails.clear(); store.set_totp_last("ui-owner@example.com", 0)
        def post(path, body):
            c = http.client.HTTPConnection("127.0.0.1", self.port); c.request("POST", path, json.dumps(body), {"Content-Type": "application/json"})
            r = c.getresponse(); d = json.loads(r.read()); c.close(); return d, r
        d, _ = post("/api/login", {"email": "ui-owner@example.com", "password": PW})
        d, r = post("/api/login/code", {"ticket": d["ticket"], "code": auth._code(self.secret, int(time.time()) // 30)})
        return {"Cookie": r.getheader("Set-Cookie").split(";")[0]}

    def test_lab_files_are_served_with_the_right_type(self):
        for name, kind in (("teach_lab.js", "javascript"), ("teach_lab.css", "css"), ("teach_ui.js", "javascript"), ("teach_results.js", "javascript"), ("teach_data.js", "javascript"), ("teach_rate.css", "css")):
            s, t, body = self.get("/" + name)
            self.assertEqual(s, 200, name); self.assertIn(kind, t); self.assertGreater(len(body), 500)

    def test_page_loads_every_script_and_style_with_a_version(self):
        s, t, body = self.get("/teach.html", self.cookie()); self.assertEqual(s, 200)
        html = body.decode()
        for name in ("teach.css", "teach_rate.css", "teach_lab.css", "teach_ui.js", "teach_dash.js", "teach_lab.js", "teach_results.js", "teach_data.js", "teach.js"):
            self.assertRegex(html, r'(src|href)="%s\?v=\d+"' % re.escape(name))
        for name in re.findall(r'(?:src|href)="([a-z_]+\.(?:js|css))\?v=', html):
            self.assertEqual(self.get("/" + name)[0], 200, name)

    def test_hash_routes_are_plain_ascii_and_all_present(self):
        js = read("teach.js") + read("teach_lab.js")
        for r in ROUTES:
            self.assertTrue(r.isascii() and r.isalpha())
            self.assertIn('"' + r + '"', js, r)
        self.assertIn('RESULT_TABS = ["dashboard", "accuracy", "marks", "models", "study"]', read("teach.js"))       # the old #accuracy #marks #models #study links open the tabs of Results

    def test_one_navigation_the_side_menu(self):
        """The page has no pill bar, no brand line and no inner tab strip of its own: the side menu is the navigation, and the menu names the Training Lab pages."""
        js = read("teach.js") + read("teach_ui.js") + read("teach_lab.js")
        for gone in ('class="tabs"', 'class="brand"', "Felixa Hermit</div>", 'aria-label="Training Lab pages"', "Teaching dashboard</a>"):
            self.assertNotIn(gone, js, gone)
        menu = read("sidemenu.js")
        for label in ('"Play"', '"Rate chats"', '"Chats and raters"', '"Research Lab"'):
            self.assertIn(label, menu, label)
        self.assertNotIn('"Home", "teach.html#overview"', menu); self.assertIn('home: "research.html"', menu)         # the owner's Training Lab row opens the Research Lab; no extra Home item
        self.assertNotIn('["overview", "Overview"', menu); self.assertNotIn('"Teaching dashboard"', menu)      # no menu row called Overview (the Jump window knows the tabs of the Master page, which is not a row)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Helpers(unittest.TestCase):
    def run_js(self, expr):
        code = 'const m=require(%s);console.log(JSON.stringify(%s))' % (json.dumps(os.path.join(WEB, "teach_lab.js")), expr)
        return json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True, timeout=20).stdout)

    def test_numbers_from_empty_data_are_zero_not_invented(self):
        n = self.run_js("m.labNumbers(null,null,null,null)")
        self.assertEqual((n["queue"], n["answers"], n["raters"], n["models"], n["gold"]), (0, 0, 0, 0, 0))
        self.assertIsNone(n["agreePct"]); self.assertIsNone(n["lastModel"])

    def test_numbers_use_the_live_values(self):
        n = self.run_js('m.labNumbers({items:42,sample:40,real:2,held_out:9,disagreements:5,left_for_others:3},{raters:[{answers:10},{answers:6}],gold_items:2,low_n:30,pairs:[{tie:{shared:10,agree:7},danger:{shared:10,agree:9}}]},{total:42,done:12},[{skipped:true},{skipped:false}])')
        self.assertEqual((n["queue"], n["heldOut"], n["left"], n["answers"], n["raters"], n["gold"], n["skippedByMe"]), (42, 9, 30, 16, 2, 2, 1))
        self.assertEqual(n["agreePct"], 80); self.assertTrue(n["lowN"])

    def test_milestone_path_and_greeting(self):
        m = self.run_js("[m.labMilestone(0),m.labMilestone(23),m.labMilestone(5000),m.labGreeting(4),m.labGreeting(9),m.labGreeting(13),m.labGreeting(20)]")
        self.assertEqual((m[0]["next"], m[0]["left"], m[0]["pct"]), (10, 10, 0))
        self.assertEqual((m[1]["next"], m[1]["prev"], m[1]["left"], m[1]["shown"][:2]), (25, 10, 2, [10, 25]))
        self.assertEqual((m[2]["next"], m[2]["pct"]), (None, 100))
        self.assertEqual(m[3:], ["Hello", "Good morning", "Good afternoon", "Good evening"])

    def test_loop_says_not_measured_when_there_is_no_model(self):
        loop = self.run_js("m.loopStatus(m.labNumbers({items:3,held_out:1},{raters:[]},{total:3,done:0},[]))")
        self.assertEqual([s["name"] for s in loop], ["Collect", "Label", "Train", "Test", "Promote"])
        self.assertEqual(loop[2]["pill"], "Not measured yet"); self.assertEqual(loop[4]["pill"], "Not measured yet")
        self.assertEqual(loop[0]["pill"], "Working"); self.assertEqual(loop[1]["pill"], "Waiting for raters")

    def test_gate_result_shows_passed_or_blocked(self):
        for gate, pill in (("true", "Passed"), ("false", "Blocked"), ("{passed:true}", "Passed")):
            loop = self.run_js("m.loopStatus(m.labNumbers({},{models:{models:[{gate:%s}]}},{},[]))" % gate)
            self.assertEqual(loop[4]["pill"], pill, gate)


if __name__ == "__main__":
    unittest.main()
