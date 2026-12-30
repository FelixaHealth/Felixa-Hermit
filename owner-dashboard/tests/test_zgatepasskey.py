"""Passkeys on the Hermit page: the button is on the access code screen too, and a person who has just typed their password can add a passkey and then sign in with it."""
import http.client, json, os, sys, tempfile, threading, unittest
from html.parser import HTMLParser
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import auth, config, gateway, server, store
import passkey as P
from test_zpasskey import Device                    # a fake phone: it makes a key and signs like one
from http.server import ThreadingHTTPServer

PW = "correct horse battery"; HOST = "app.test"; ORIGIN = "http://" + HOST; EMAIL = "pk-member@example.com"


class Buttons(HTMLParser):
    """Which form each passkey button sits in."""
    def __init__(self): super().__init__(); self.form = None; self.found = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form": self.form = a.get("id")
        if tag == "button" and "face" in (a.get("class") or "").split(): self.found.append(self.form)
    def handle_endtag(self, tag):
        if tag == "form": self.form = None


class GatePasskeys(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = {k: os.environ.get(k) for k in ("HERMIT_APP_HOST", "HERMIT_PASSKEY_DOMAIN")}
        os.environ["HERMIT_APP_HOST"] = HOST; os.environ.pop("HERMIT_PASSKEY_DOMAIN", None)
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]; threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.oid = store.create_org("Passkey Co", "US", "Team", "Active")
    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        for k, v in cls.old.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v

    def setUp(self):
        auth._fails.clear(); gateway._FAILS.clear(); P._CH.clear(); self.no2fa = config.NO_2FA; config.NO_2FA = False
        self.member()
    def tearDown(self): config.NO_2FA = self.no2fa

    def member(self, totp=None):
        """The same person again, as new: no passkeys, in the organization, with or without an authenticator app."""
        store.put_owner(EMAIL, auth.hash_password(PW), totp, is_owner=False)             # replacing the account also removes its memberships
        with store.db() as c:
            c.execute("DELETE FROM passkeys WHERE email=?", (EMAIL,))
            c.execute("INSERT OR REPLACE INTO memberships VALUES(?,?,?)", (EMAIL, self.oid, "admin"))

    def call(self, method, path, body=None, host=HOST, cookie=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        c.request(method, path, json.dumps(body) if body is not None else None, {"Host": host, **({"Content-Type": "application/json"} if body is not None else {}), **({"Cookie": cookie} if cookie else {})})
        r = c.getresponse(); data = r.read(); hdrs = dict((k.lower(), v) for k, v in r.getheaders()); hdrs["jar"] = r.msg.get_all("Set-Cookie") or []; c.close()
        try: data = json.loads(data)
        except Exception: pass
        return r.status, data, hdrs

    def typed_password(self):
        s, d, _ = self.call("POST", "/api/gate/signin", {"email": EMAIL, "password": PW}); self.assertEqual(s, 200, d); return d

    def add_passkey(self, device):
        """The whole add-a-passkey step as the page does it; returns the answer of the last call."""
        ticket = self.typed_password()["enrol"]
        s, o, _ = self.call("POST", "/api/gate/passkey/register/options", {"enrol": ticket}); self.assertEqual(s, 200, o)
        cj, att = device.make(P.unb64u(o["challenge"]), origin=ORIGIN, rp=HOST)
        return self.call("POST", "/api/gate/passkey/register", {"ticket": o["ticket"], "id": P.b64u(device.cid), "clientDataJSON": P.b64u(cj), "attestationObject": P.b64u(att), "label": "Test phone"}), o

    def sign_in(self, device, count=None):
        s, o, _ = self.call("POST", "/api/gate/passkey/options", {}); self.assertEqual(s, 200, o)
        cj, ad, sig = device.sign(P.unb64u(o["challenge"]), origin=ORIGIN, rp=HOST, count=count)
        return self.call("POST", "/api/gate/passkey", {"ticket": o["ticket"], "id": P.b64u(device.cid), "clientDataJSON": P.b64u(cj), "authenticatorData": P.b64u(ad), "signature": P.b64u(sig), "remember": True})

    # ---- the page
    def test_the_access_code_screen_has_the_passkey_button_like_the_account_screen(self):
        s, html, _ = self.call("GET", "/login.html"); self.assertEqual(s, 200)
        p = Buttons(); p.feed(html if isinstance(html, str) else html.decode() if isinstance(html, bytes) else str(html))
        self.assertEqual(p.found, ["f", "fa"])                      # the access code form and the account form

    # ---- the ticket
    def test_only_a_typed_password_hands_out_the_ticket(self):
        self.assertTrue(self.typed_password().get("enrol"))
        code = store.app_code(self.oid)
        s, d, _ = self.call("POST", "/api/gate/login", {"code": code}); self.assertEqual(s, 200)
        self.assertNotIn("enrol", d)                                # a code names nobody: there is no person to give a passkey to

    def test_an_account_with_an_authenticator_code_gets_no_ticket(self):
        self.member(totp=auth.new_totp_secret())
        self.assertNotIn("enrol", self.typed_password())            # a password alone must not become a passkey that skips the code
        config.NO_2FA = True                                        # where the code is switched off for everyone (the hosted setup), the password is all Master asks for too
        self.assertIn("enrol", self.typed_password())

    def test_the_ticket_can_be_used_again_until_it_expires_but_only_for_options(self):
        ticket = self.typed_password()["enrol"]
        for _ in range(2): self.assertEqual(self.call("POST", "/api/gate/passkey/register/options", {"enrol": ticket})[0], 200)     # the Face ID box was cancelled: try again
        P._CH[ticket] = (*P._CH[ticket][:3], 0)                     # five minutes later
        s, d, _ = self.call("POST", "/api/gate/passkey/register/options", {"enrol": ticket}); self.assertEqual(s, 401, d)

    def test_a_stranger_gets_nothing(self):
        for body in ({}, {"enrol": "nope"}, {"enrol": P.new_challenge("login")[0]}):                    # no ticket, a made-up one, a ticket of another kind
            s, d, _ = self.call("POST", "/api/gate/passkey/register/options", body); self.assertEqual(s, 401, (body, d))
        s, d, _ = self.call("POST", "/api/gate/passkey/register", {"ticket": P.new_challenge("login")[0]}); self.assertEqual(s, 400, d)
        s, d, _ = self.call("POST", "/api/passkey/register/options", {"enrol": self.typed_password()["enrol"]}, host="dashboard.test")
        self.assertEqual(s, 401)                                    # the ticket is not a Master sign-in

    # ---- adding a passkey, then signing in with it
    def test_add_a_passkey_and_sign_in_with_it(self):
        d = Device()
        (s, out, _), o = self.add_passkey(d)
        self.assertEqual(s, 200, out); self.assertEqual([k["label"] for k in out["keys"]], ["Test phone"])
        self.assertEqual((o["rp"]["id"], o["rp"]["name"], o["user"]["name"]), (HOST, "Felixa Hermit", EMAIL))
        self.assertEqual(store.get_passkey(P.b64u(d.cid))["email"], EMAIL)
        self.assertTrue(any(a["action"] == "passkey.add" and a["actor"] == EMAIL for a in store.audit_log(50)))
        s, out, h = self.sign_in(d); self.assertEqual((s, out["organization"]), (200, "Passkey Co"), out)
        mine = [c.split(";")[0] for c in h["jar"] if c.startswith("hg_member=") and not c.startswith("hg_member=;")]
        self.assertEqual(len(mine), 1, h["jar"])                    # the cookie that names the person, exactly as the e-mail and password sign-in gives it
        s, who, _ = self.call("GET", "/api/gate/members", cookie=mine[0]); self.assertEqual((s, who["you"]), (200, EMAIL), who)
        self.assertTrue(any(a["action"] == "login.passkey" for a in store.audit_log(50)))

    def test_a_second_try_on_the_same_phone_is_told_the_key_exists(self):
        d = Device(); self.add_passkey(d)
        ticket = self.typed_password()["enrol"]
        s, o, _ = self.call("POST", "/api/gate/passkey/register/options", {"enrol": ticket})
        self.assertEqual([c["id"] for c in o["excludeCredentials"]], [P.b64u(d.cid)])               # the browser refuses to make a second key on that phone

    def test_a_copied_key_and_a_used_challenge_are_refused(self):
        d = Device(); self.add_passkey(d)
        self.assertEqual(self.sign_in(d, count=3)[0], 200)
        s, out, _ = self.sign_in(d, count=3); self.assertEqual(s, 401, out)                         # the same count again: copied
        s, o, _ = self.call("POST", "/api/gate/passkey/options", {}); cj, ad, sig = d.sign(P.unb64u(o["challenge"]), origin=ORIGIN, rp=HOST)
        body = {"ticket": o["ticket"], "id": P.b64u(d.cid), "clientDataJSON": P.b64u(cj), "authenticatorData": P.b64u(ad), "signature": P.b64u(sig)}
        self.assertEqual(self.call("POST", "/api/gate/passkey", body)[0], 200)
        self.assertEqual(self.call("POST", "/api/gate/passkey", body)[0], 401)                      # a challenge works once

    def test_a_key_made_for_another_page_is_refused(self):
        d = Device()
        ticket = self.typed_password()["enrol"]; s, o, _ = self.call("POST", "/api/gate/passkey/register/options", {"enrol": ticket})
        cj, att = d.make(P.unb64u(o["challenge"]), origin="https://evil.example.com", rp="evil.example.com")
        s, out, _ = self.call("POST", "/api/gate/passkey/register", {"ticket": o["ticket"], "id": P.b64u(d.cid), "clientDataJSON": P.b64u(cj), "attestationObject": P.b64u(att)})
        self.assertEqual(s, 400, out); self.assertEqual(store.list_passkeys(EMAIL), [])

    def test_a_passkey_of_a_person_with_no_open_organisation_gets_no_further(self):
        d = Device(); self.add_passkey(d)
        with store.db() as c: c.execute("DELETE FROM memberships WHERE email=?", (EMAIL,))
        s, out, h = self.sign_in(d); self.assertEqual((s, out["code"]), (403, "no_org")); self.assertNotIn("set-cookie", h)


if __name__ == "__main__": unittest.main()
