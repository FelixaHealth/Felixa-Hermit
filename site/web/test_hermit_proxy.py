import http.client, json, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import serve as s

SEEN = []
class App(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _go(self):
        SEEN.append((self.command, self.path, dict(self.headers), self.rfile.read(int(self.headers.get("Content-Length") or 0))))
        if self.path == "/__open": self.send_response(302); self.send_header("Location", "/"); self.send_header("Content-Length", "0"); self.end_headers(); return
        body = b"""<link href="/manifest.webmanifest"><img src="/icons/a.png">""" if self.path == "/login.html" else b"""location.replace('/'); register('/sw.js'); fetch('/api/x')""" if self.path.startswith("/gate-login.js") else b"app"
        self.send_response(200); self.send_header("Content-Type", "text/html"); self.send_header("Set-Cookie", "hg_session=1; Path=/; HttpOnly"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    do_GET = do_POST = _go

class HermitProxy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ThreadingHTTPServer(("127.0.0.1", 0), App); cls.web = ThreadingHTTPServer(("127.0.0.1", 0), s.H)
        for x in (cls.app, cls.web): threading.Thread(target=x.serve_forever, daemon=True).start()
        cls.old = (s.HA_UP, s.HA_PREFIX, s.SECRET)
    @classmethod
    def tearDownClass(cls):
        cls.app.shutdown(); cls.web.shutdown(); s.HA_UP, s.HA_PREFIX, s.SECRET = cls.old
    def setUp(self):
        self.tried = True; SEEN.clear(); s.HA_UP, s.HA_PREFIX, s.SECRET = f"http://127.0.0.1:{self.app.server_address[1]}", "/hermit/try", "s" * 20
    def ask(self, method, path, body=None, headers=None):
        headers = dict(headers or {})
        if self.tried: headers.setdefault("Cookie", "hg_try=1")
        c = http.client.HTTPConnection("127.0.0.1", self.web.server_address[1]); c.request(method, path, body, headers); r = c.getresponse(); return r.status, r.read(), r

    def test_it_is_off_until_set(self):
        s.HA_UP = ""
        self.assertEqual(self.ask("POST", "/api/options")[0], 405); self.ask("GET", "/hermit/try/"); self.ask("GET", "/login.html"); self.assertEqual(SEEN, [])
    def test_it_stays_off_without_the_shared_secret(self):
        s.SECRET = ""; self.assertEqual(self.ask("POST", "/api/options")[0], 405); self.assertEqual(SEEN, [])
    def test_the_app_and_its_root_addresses_pass_with_who_asked(self):
        self.assertEqual(self.ask("GET", "/hermit/try/index.html?a=1")[1], b"app")
        self.assertEqual(self.ask("POST", "/api/analyse", b"{}", {"Host": "www.example", "X-Real-Ip": "9.9.9.9", "X-Hermit-Proxy": "forged", "X-Hermit-Client-Ip": "1.1.1.1"})[0], 200)
        self.assertEqual([x[1] for x in SEEN], ["/index.html?a=1", "/api/analyse"])
        h = {k.lower(): v for k, v in SEEN[1][2].items()}
        self.assertEqual((h["x-hermit-proxy"], h["x-hermit-host"], h["x-hermit-client-ip"], SEEN[1][3]), ("s" * 20, "www.example", "9.9.9.9", b"{}"))
    def test_the_sign_in_pages_stay_under_the_app_path(self):
        page = self.ask("GET", "/login.html")[1].decode(); self.assertIn('"/hermit/try/manifest.webmanifest', page); self.assertIn('"/hermit/try/icons/a.png', page)
        js = self.ask("GET", "/gate-login.js?v=6")[1].decode()
        self.assertEqual(js, "location.replace('/hermit/try/'); register('/hermit/try/sw.js'); fetch('/api/x')")
        st, _, r = self.ask("GET", "/__open"); self.assertEqual((st, r.getheader("Location")), (302, "/hermit/try/"))
    def test_after_a_sign_in_the_page_leads_to_the_app_and_not_to_the_website(self):
        import os
        web = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "owner-dashboard", "web")
        for name, prefix in (("gate-login.js", "/hermit/app"), ("gate-login.js", "/vip"), ("gate-join.js", "/hermit/app")):
            src = open(os.path.join(web, name), encoding="utf8").read()
            out = s.hermit_rewrite(src.encode(), "/" + name, prefix).decode()
            self.assertNotIn(": '/';", out, name); self.assertNotIn("location.href = '/login.html", out, name)
            if name == "gate-login.js": self.assertIn("? '/wizard/' : '" + prefix + "/';", out)
            else: self.assertIn("'" + prefix + "/login.html#account'", out)
    def test_the_bare_path_gets_its_slash_and_the_site_keeps_its_own_pages(self):
        st, _, r = self.ask("GET", "/hermit/try"); self.assertEqual((st, r.getheader("Location")), (301, "/hermit/try/"))
        self.ask("GET", "/healthz"); self.ask("GET", "/hermit/"); self.assertEqual(SEEN, [])
    def test_a_test_address_changes_nothing_for_anyone_who_has_not_opened_it(self):
        self.tried = False
        self.assertEqual(self.ask("POST", "/api/analyse")[0], 405); self.ask("GET", "/login.html"); self.assertEqual(SEEN, [])
        self.assertIn("hg_try=1", self.ask("GET", "/hermit/try/")[2].headers.get_all("Set-Cookie")[-1])
    def test_at_the_real_address_the_root_addresses_pass_for_everyone(self):
        self.tried = False; s.HA_PREFIX = "/hermit/app"
        self.assertEqual(self.ask("POST", "/api/analyse")[0], 200)
    def test_at_the_real_address_links_to_the_older_app_still_work(self):
        s.HA_PREFIX = "/hermit/app"
        for old in ("/hermit/app/app.html", "/hermit/app/app.html?go=1", "/hermit/try", "/hermit/try/index.html"):
            st, _, r = self.ask("GET", old); self.assertEqual((st, r.getheader("Location")), (302, "/hermit/app/"), old)
        self.assertEqual(SEEN, [])
    def test_phantom_never_sees_hermits_sign_in(self):
        self.assertEqual(s._no_hermit_cookies("a=1; hg_session=x; hg_member=y; hg_out=1; b=2"), "a=1; b=2")

if __name__ == "__main__": unittest.main()
