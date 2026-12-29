"""Felixa VIP's own address (/vip/) on the website: the same app and server as Hermit's, with its own name, icon and sign-in. A made-up app stands in; nothing leaves the machine."""
import http.client, importlib.util, json, pathlib, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

REPO = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("site_serve", REPO / "site" / "web" / "serve.py")
serve = importlib.util.module_from_spec(spec)
spec.loader.exec_module(serve)

PAGE = ('<!doctype html><html><head><meta name="theme-color" content="#000"><link rel="icon" type="image/png" href="/icons/i.png">'
        '<link rel="apple-touch-icon" href="/icons/i.png"><meta name="apple-mobile-web-app-title" content="Felixa Hermit"><title>Felixa Hermit</title>'
        '<link rel="manifest" href="/manifest.webmanifest"></head><body><title>kept</title><script src="/gate-login.js?v=10"></script></body></html>')


class App(BaseHTTPRequestHandler):
    def do_GET(self):
        path, _, query = self.path.partition("?")
        if path == "/":
            self.send_response(302); self.send_header("Location", "/login.html" + ("?" + query if query else "")); self.send_header("Content-Length", "0"); self.end_headers(); return
        body, kind = (b"location.replace('/');", "text/javascript") if path == "/gate-login.js" else (PAGE.encode(), "text/html; charset=utf-8")
        self.send_response(200); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def log_message(self, *a):
        pass


class Door(unittest.TestCase):
    def setUp(self):
        app, site = ThreadingHTTPServer(("127.0.0.1", 0), App), ThreadingHTTPServer(("127.0.0.1", 0), serve.H)
        for s in (app, site):
            threading.Thread(target=s.serve_forever, daemon=True).start()
            self.addCleanup(s.server_close); self.addCleanup(s.shutdown)
        for p in (mock.patch.object(serve, "HA_UP", f"http://127.0.0.1:{app.server_address[1]}"), mock.patch.object(serve, "SECRET", "test-only-secret-1234"),
                  mock.patch.object(serve, "ROOT", str(REPO / "site")), mock.patch.object(serve.H, "log_message", lambda *a: None)):
            p.start(); self.addCleanup(p.stop)
        self.port = site.server_address[1]

    def get(self, path):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("GET", path)
        r = c.getresponse()
        out = r.status, r.getheader("Location"), r.read().decode("utf-8", "replace")
        c.close()
        return out

    def test_the_address_keeps_its_visitor(self):
        self.assertEqual(self.get("/vip")[:2], (301, "/vip/"))
        self.assertEqual(self.get("/vip/?join=1")[:2], (302, "/vip/login.html?join=1"))
        self.assertIn("location.replace('/vip/')", self.get("/vip/gate-login.js")[2])

    def test_its_own_name_and_icon(self):
        page = self.get("/vip/login.html")[2]
        for part in ('<title>Felixa VIP</title>', 'content="Felixa VIP"', 'href="/assets/vip-180.png"', 'href="/assets/vip-favicon.png"', 'content="#170C04"',
                     'href="/vip/manifest.webmanifest"', 'src="/vip/gate-login.js?v=10"', "<title>kept</title>"):
            self.assertIn(part, page)
        manifest = json.loads(self.get("/vip/manifest.webmanifest")[2])
        self.assertEqual((manifest["name"], manifest["start_url"], manifest["scope"]), ("Felixa VIP", "/vip/", "/vip/"))
        for icon in manifest["icons"] + [{"src": "/assets/vip-180.png"}, {"src": "/assets/vip-favicon.png"}]:
            self.assertTrue((REPO / "site" / icon["src"].lstrip("/")).is_file(), icon["src"])

    def test_wizard_has_its_own_address_name_and_icon(self):
        self.assertEqual(self.get("/wizard")[:2], (301, "/wizard/"))
        self.assertEqual(self.get("/wizard/app")[:2], (302, "/wizard/"))
        self.assertEqual(self.get("/wizard/app/")[:2], (302, "/wizard/"))
        self.assertEqual(self.get("/wizard/?join=1")[:2], (302, "/wizard/login.html?join=1"))
        self.assertIn("location.replace('/wizard/')", self.get("/wizard/gate-login.js")[2])
        page = self.get("/wizard/login.html")[2]
        for part in ('<title>Wizard</title>', 'content="Wizard"', 'href="/assets/wizard-180.png"', 'href="/assets/wizard-favicon.png"', 'content="#0B0709"',
                     'href="/wizard/manifest.webmanifest"', 'src="/wizard/gate-login.js?v=10"'):
            self.assertIn(part, page)
        manifest = json.loads(self.get("/wizard/manifest.webmanifest")[2])
        self.assertEqual((manifest["name"], manifest["start_url"], manifest["scope"]), ("Wizard", "/wizard/", "/wizard/"))
        for icon in manifest["icons"] + [{"src": "/assets/wizard-180.png"}, {"src": "/assets/wizard-favicon.png"}]:
            self.assertTrue((REPO / "site" / icon["src"].lstrip("/")).is_file(), icon["src"])

    def test_hermits_own_address_is_as_before(self):
        page = self.get("/hermit/app/login.html")[2]
        self.assertIn("<title>Felixa Hermit</title>", page)
        self.assertIn('src="/gate-login.js?v=10"', page)
        self.assertIn("location.replace('/hermit/app/')", self.get("/hermit/app/gate-login.js")[2])
        self.assertEqual(self.get("/hermit/app/")[:2], (302, "/login.html"))


if __name__ == "__main__":
    unittest.main()
