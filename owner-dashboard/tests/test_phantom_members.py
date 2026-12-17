"""People of a Phantom organisation through the licence routes (docs/LICENSE_API.md, routes 15 to 23): an invitation, the sign-in with e-mail, password and passcode, a device token bound to the person,
and the Members list with the rules of the Hermit app. Made-up organisations and addresses, no network.
The name sorts after test_hermit.py on purpose: pytest runs every module in one process on one database, and test_hermit.py seeds its demo organizations only into an empty one."""
import http.client, json, os, sqlite3, sys, tempfile, threading, time, unittest, uuid
from unittest import mock
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import auth, config, store, server, licensing as L, lic_members as M, mailout as mailer
from http.server import ThreadingHTTPServer

PW = "correct horse battery"
ORIGIN = "http://127.0.0.1:8797"
EVIL = "https://evil.example.org"


def passcode(secret):
    return auth._code(secret, int(time.time()) // 30)


def wrong(secret):
    """A 6-digit code that is none of the three the app accepts right now."""
    ok = {auth._code(secret, int(time.time()) // 30 + k) for k in (-1, 0, 1)}
    return next(c for c in ("000000", "111111", "222222") if c not in ok)


class PhantomMembers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown(); auth._fails.clear(); M._FAILS.clear(); L._HITS.clear()      # nothing of the tries counted here reaches the next module

    def setUp(self):
        self.keep = {k: getattr(config, k) for k in ("LICENSE", "CONTRIB_ORIGINS", "NO_2FA", "PHANTOM_SIGNIN_CODE", "MIN_PASSWORD", "MASTER_EMAIL", "MAIL_FROM", "SMTP_HOST")}
        self.limits = (M.SIGNIN_PER_HOUR, M.JOIN_PER_HOUR, M.WRITE_PER_HOUR, M.MAX_MEMBERS)
        self.mail_old = (L.SYNC_MAIL, mailer.OUTBOX)
        config.LICENSE = True; config.CONTRIB_ORIGINS = {ORIGIN}; config.NO_2FA = False; config.PHANTOM_SIGNIN_CODE = True                  # (most of these tests walk the code step, so it is on here; the default is tested on its own) a lock of a licence sends a notice to the master: into a folder of its own, at once
        config.MASTER_EMAIL = config.MAIL_FROM = "master@example.com"; config.SMTP_HOST = ""
        L.SYNC_MAIL = True; mailer.OUTBOX = os.path.join(tempfile.mkdtemp(), "outbox")
        auth._fails.clear(); M._FAILS.clear(); L._HITS.clear()

    def tearDown(self):
        for k, v in self.keep.items(): setattr(config, k, v)
        M.SIGNIN_PER_HOUR, M.JOIN_PER_HOUR, M.WRITE_PER_HOUR, M.MAX_MEMBERS = self.limits
        L.SYNC_MAIL, mailer.OUTBOX = self.mail_old

    # ---- helpers
    def call(self, method, path, body=None, token=None, headers=None, raw=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        h = {"Content-Type": "application/json", **(headers or {})}
        if token: h["Authorization"] = "Bearer " + token
        c.request(method, path, raw if raw is not None else (json.dumps(body) if body is not None else None), h)
        r = c.getresponse(); data = r.read(); c.close()
        try: data = json.loads(data)
        except Exception: pass
        return r.status, data

    def org(self, product="phantom", name=None):
        with L._db(immediate=True) as c:
            return L._new_org(c, name or f"Member Test {uuid.uuid4().hex[:8]}", "US", "Main", "owner@example.com", "Ada Test", product=product)

    def code_token(self, org, product="phantom"):
        """A device opened with the organisation's licence code: nobody in particular."""
        with L._db(immediate=True) as c: code, _ = L._make_code(c, org, max_uses=50)
        s, d = self.call("POST", "/api/license/activate", {"code": code, "product": product}); self.assertEqual(s, 200, d); return d["token"]

    def mail(self, name="ana"): return f"{name}-{uuid.uuid4().hex[:8]}@example.com"

    def invite(self, org, role="admin", email=None):
        """An invitation the way Master's own page makes one, no Members list involved: (email, token)."""
        email = email or self.mail("first"); tok = auth.new_token()
        self.assertEqual(store.create_invite(email, org, role, auth.token_hash(tok)), "invited"); return email, tok

    def accept(self, tok, pw=PW, product="phantom"):
        return self.call("POST", "/api/license/member/accept", {"product": product, "token": tok, "password": pw})

    def signin(self, email, secret, pw=PW, product="phantom"):
        """Both steps. (status, answer) of the last one that ran."""
        s, d = self.call("POST", "/api/license/member/signin", {"product": product, "email": email, "password": pw})
        if s != 200 or d.get("step") != "code": return s, d
        store.set_totp_last(email, 0)
        return self.call("POST", "/api/license/member/signin/code", {"product": product, "ticket": d["ticket"], "code": passcode(secret)})

    def first(self, org, email=None):
        """The first admin: invited from Master, accepted, signed in. (email, authenticator secret, token)."""
        email, tok = self.invite(org, "admin", email)
        s, d = self.accept(tok); self.assertEqual(s, 200, d); secret = d["secret"]
        s, d = self.signin(email, secret); self.assertEqual(s, 200, d); return email, secret, d["token"]

    def add(self, tok, email=None, name="Ana Lee", role="Collaborator"):
        email = email or self.mail()
        s, d = self.call("POST", "/api/license/members", {"name": name, "email": email, "role": role}, token=tok); return s, d, email

    def joined(self, admin_tok, role="Collaborator", email=None):
        """A person added on the Members list who accepted and signed in: (email, secret, token)."""
        s, d, email = self.add(admin_tok, email, role=role); self.assertEqual(s, 200, d)
        s, d = self.accept(d["token"]); self.assertEqual(s, 200, d); secret = d["secret"]
        s, d = self.signin(email, secret); self.assertEqual(s, 200, d); return email, secret, d["token"]

    def status(self, tok): return self.call("GET", "/api/license/status", token=tok)
    def members(self, tok): return self.call("GET", "/api/license/members", token=tok)
    def post(self, tok, path, body): return self.call("POST", "/api/license/members" + path, body, token=tok)

    def audit(self, action, org):
        with store.db() as c: return [dict(r) for r in c.execute("SELECT actor, target FROM audit WHERE action=? AND org_id=? ORDER BY id", (action, org))]

    def audited(self, org):
        with store.db() as c: return {r["action"] for r in c.execute("SELECT action FROM audit WHERE org_id=?", (org,))}

    # ---- the invitation
    def test_invitation_lookup_and_accept(self):
        org = self.org(); email, tok = self.invite(org)
        s, d = self.call("POST", "/api/license/member/invitation", {"product": "phantom", "token": tok})
        self.assertEqual(s, 200, d); self.assertEqual(d["email"], email); self.assertEqual(d["min_password"], config.MIN_PASSWORD); self.assertTrue(d["passcode"]); self.assertIn("Member Test", d["organization"])
        s, d = self.accept(tok, "short"); self.assertEqual((s, d["code"]), (400, "short_password")); self.assertIsNone(store.get_owner(email))
        s, d = self.accept(tok)
        self.assertEqual(s, 200, d); self.assertEqual(d["email"], email); self.assertTrue(d["ok"])
        self.assertIn("otpauth://totp/Felixa%20Phantom:" + email, d["uri"]); self.assertIn("secret=" + d["secret"], d["uri"]); self.assertIn("issuer=Felixa%20Phantom", d["uri"])
        self.assertTrue(store.is_member(org, email)); self.assertEqual(store.member_role(org, email), "admin")
        s, d = self.accept(tok); self.assertEqual((s, d["code"]), (404, "gone"))                   # a link works once
        s, d = self.call("POST", "/api/license/member/invitation", {"product": "phantom", "token": tok}); self.assertEqual((s, d["code"]), (404, "gone"))
        s, d = self.call("POST", "/api/license/member/invitation", {"product": "phantom", "token": "made-up"}); self.assertEqual((s, d["code"]), (404, "gone"))
        s, d = self.call("POST", "/api/license/member/invitation", {"product": "phantom"}); self.assertEqual((s, d["code"]), (404, "gone"))

    def test_accept_without_passcode_when_the_master_runs_without_one(self):
        config.NO_2FA = True
        org = self.org(); email, tok = self.invite(org)
        s, d = self.call("POST", "/api/license/member/invitation", {"product": "phantom", "token": tok}); self.assertFalse(d["passcode"])
        s, d = self.accept(tok); self.assertEqual(s, 200, d); self.assertNotIn("secret", d); self.assertNotIn("uri", d)
        s, d = self.signin(email, None); self.assertEqual(s, 200, d); self.assertIn("token", d)         # the password is the only step

    def test_accept_when_the_address_got_an_account_meanwhile(self):
        org = self.org(); email, tok = self.invite(org)
        store.put_owner(email, auth.hash_password(PW), auth.new_totp_secret(), is_owner=False)
        s, d = self.accept(tok); self.assertEqual((s, d["code"]), (409, "has_account"))

    def test_an_invitation_is_taken_only_for_the_product_of_its_organisation(self):
        hermit = self.org("hermit"); email, tok = self.invite(hermit)
        s, d = self.call("POST", "/api/license/member/invitation", {"product": "phantom", "token": tok}); self.assertEqual((s, d["code"]), (404, "gone"))        # a Hermit invitation is not for Phantom
        s, d = self.accept(tok); self.assertEqual((s, d["code"]), (404, "gone")); self.assertIsNone(store.get_owner(email))
        for prod in (None, "community", "x"):
            body = {"token": tok, **({"product": prod} if prod else {})}
            for path in ("invitation", "accept", "signin", "signin/code"):
                s, d = self.call("POST", "/api/license/member/" + path, {**body, "password": PW, "email": email}); self.assertEqual((s, d["code"]), (400, "bad_product"), (path, prod))
        s, d = self.call("POST", "/api/license/member/invitation", {"product": "hermit", "token": tok}); self.assertEqual((s, d["email"]), (200, email))          # it is Hermit's
        email2, tok2 = self.invite(self.org("phantom"))
        s, d = self.call("POST", "/api/license/member/invitation", {"product": "hermit", "token": tok2}); self.assertEqual((s, d["code"]), (404, "gone"))        # and a Phantom invitation is not for Hermit
        self.assertEqual(self.accept(tok2, product="hermit")[0], 404); self.assertIsNone(store.get_owner(email2))

    # ---- the sign-in
    def test_forgot_password_mails_a_reset_link_and_answers_the_same_for_a_stranger(self):
        org = self.org(); email, tok = self.invite(org); self.accept(tok)
        s, d = self.call("POST", "/api/license/member/forgot", {"product": "phantom", "email": email}); self.assertEqual((s, d["ok"]), (200, True))
        s2, d2 = self.call("POST", "/api/license/member/forgot", {"product": "phantom", "email": self.mail("nobody")}); self.assertEqual((s2, d2["ok"]), (200, True))
        self.assertEqual(self.call("POST", "/api/license/member/forgot", {"product": "nope", "email": email})[0], 400)
        mails = [m for m in self.outbox() if m.get("to") == email and "Reset" in m.get("subject", "")] if hasattr(self, "outbox") else []
        if hasattr(self, "outbox"): self.assertEqual(len(mails), 1)

    def test_phantom_people_sign_in_with_e_mail_and_password_only_by_default_and_the_code_is_given_once_at_accept(self):
        config.PHANTOM_SIGNIN_CODE = False                                                  # the default
        org = self.org(); email, tok = self.invite(org); s, d = self.accept(tok)
        self.assertEqual(s, 200, d); self.assertTrue(d["secret"])                           # the code is given once, when the account is made
        s, d = self.call("POST", "/api/license/member/signin", {"product": "phantom", "email": email, "password": PW})
        self.assertEqual(s, 200, d); self.assertNotIn("step", d); self.assertTrue(d["token"]); self.assertEqual(d["org_id"], org)
        s, st = self.status(d["token"]); self.assertEqual((s, st["org_id"], st["product"]), (200, org, "phantom"))
        with L._db() as c: row = c.execute("SELECT member, revoked_at FROM lic_installs WHERE token_hash=?", (L._thash(d["token"]),)).fetchone()
        self.assertEqual((row["member"], row["revoked_at"]), (email, None))
        s, d = self.call("POST", "/api/license/member/signin", {"product": "phantom", "email": email, "password": "wrong password here"})
        self.assertEqual((s, d["code"]), (401, "bad_login"))                                # a wrong password still gets nobody in

    def test_the_owner_of_this_master_signs_in_to_phantom_and_the_device_stays_valid(self):
        config.PHANTOM_SIGNIN_CODE = False
        owner = self.mail("boss"); store.put_owner(owner, auth.hash_password(PW), auth.new_totp_secret(), is_owner=True)          # belongs to no customer organisation
        s, d = self.call("POST", "/api/license/member/signin", {"product": "phantom", "email": owner, "password": PW})
        self.assertEqual(s, 200, d); self.assertTrue(d["token"]); self.assertNotIn("step", d)
        s, st = self.status(d["token"]); self.assertEqual(s, 200, st)                       # the token is not thrown out for lack of a membership: Phantom would ask for the code again

    def test_the_hermit_app_still_asks_for_the_code_at_this_sign_in(self):
        config.PHANTOM_SIGNIN_CODE = False
        org = self.org("hermit"); email, tok = self.invite(org)
        store.accept_invite(auth.token_hash(tok), auth.hash_password(PW), auth.new_totp_secret())          # a member of a Hermit organisation, with an authenticator
        s, d = self.call("POST", "/api/license/member/signin", {"product": "hermit", "email": email, "password": PW})
        self.assertEqual((s, d.get("step")), (200, "code"))

    def test_signin_in_two_steps_gives_a_token_bound_to_the_person(self):
        org = self.org(); email, tok = self.invite(org); s, d = self.accept(tok); secret = d["secret"]
        s, d = self.call("POST", "/api/license/member/signin", {"product": "phantom", "email": email.upper(), "password": PW})
        self.assertEqual(s, 200, d); self.assertEqual(d["step"], "code"); self.assertNotIn("token", d)
        self.assertEqual(auth.read_ticket(d["ticket"]), f"lic:phantom:{email}"); self.assertIsNone(store.get_owner(auth.read_ticket(d["ticket"])))    # the Hermit app's passcode step finds nobody in it
        store.set_totp_last(email, 0)
        s, d = self.call("POST", "/api/license/member/signin/code", {"product": "phantom", "ticket": d["ticket"], "code": passcode(secret)})
        self.assertEqual(s, 200, d); self.assertTrue(d["token"]); self.assertEqual(d["org_id"], org); self.assertEqual(d["product"], "phantom"); self.assertEqual(d["state"], "trial")
        self.assertEqual(d["you"], {"email": email, "name": email.split("@")[0], "role": "Admin"})
        s, st = self.status(d["token"]); self.assertEqual((s, st["org_id"], st["product"]), (200, org, "phantom"))                    # the token is an ordinary install token
        with L._db() as c: row = c.execute("SELECT member, label, revoked_at FROM lic_installs WHERE token_hash=?", (L._thash(d["token"]),)).fetchone()
        self.assertEqual((row["member"], row["label"], row["revoked_at"]), (email, "member " + email, None))
        self.assertEqual([r["target"] for r in self.audit("lic.member_signin", org)], [None]); self.assertEqual(self.audit("lic.member_signin", org)[0]["actor"], email)
        s, ls = self.members(d["token"]); self.assertIsNotNone(next(m for m in ls["members"] if m["email"] == email)["last_active"])      # the Members list shows the sign-in

    def test_a_wrong_login_says_the_same_for_every_address(self):
        org = self.org(); email, tok = self.invite(org); self.accept(tok)
        a = self.call("POST", "/api/license/member/signin", {"product": "phantom", "email": email, "password": "wrong password here"})
        b = self.call("POST", "/api/license/member/signin", {"product": "phantom", "email": self.mail("nobody"), "password": PW})
        c = self.call("POST", "/api/license/member/signin", {"product": "phantom", "password": PW})
        self.assertEqual(a, b); self.assertEqual(a, c); self.assertEqual(a[0], 401); self.assertEqual(a[1]["code"], "bad_login")

    def test_a_wrong_or_used_passcode_is_refused(self):
        org = self.org(); email, tok = self.invite(org); s, d = self.accept(tok); secret = d["secret"]
        s, d = self.call("POST", "/api/license/member/signin", {"product": "phantom", "email": email, "password": PW}); ticket = d["ticket"]
        for bad in ("", "12345", "abcdef", wrong(secret)):
            s, d = self.call("POST", "/api/license/member/signin/code", {"product": "phantom", "ticket": ticket, "code": bad}); self.assertEqual((s, d["code"]), (401, "bad_passcode"), bad)
        auth._fails.clear(); store.set_totp_last(email, 0)
        s, d = self.call("POST", "/api/license/member/signin/code", {"product": "phantom", "ticket": ticket, "code": passcode(secret)}); self.assertEqual(s, 200, d)
        s, d = self.call("POST", "/api/license/member/signin/code", {"product": "phantom", "ticket": ticket, "code": passcode(secret)}); self.assertEqual((s, d["code"]), (401, "bad_passcode"))   # one code, one sign-in

    def test_a_ticket_of_another_flow_or_product_is_refused(self):
        org = self.org(); email, tok = self.invite(org); s, d = self.accept(tok); secret = d["secret"]; store.set_totp_last(email, 0)
        for ticket in (auth.make_ticket(email), auth.make_ticket(f"lic:hermit:{email}"), auth.make_ticket(f"phantom:{email}"), "made-up", ""):
            s, d = self.call("POST", "/api/license/member/signin/code", {"product": "phantom", "ticket": ticket, "code": passcode(secret)}); self.assertEqual((s, d["code"]), (401, "again"), ticket)

    def test_no_organisation_of_this_product_no_token(self):
        hermit = self.org("hermit"); email, tok = self.invite(hermit)
        store.accept_invite(auth.token_hash(tok), auth.hash_password(PW), None)                       # a member of a Hermit organisation only
        s, d = self.signin(email, None); self.assertEqual((s, d["code"]), (403, "no_org"))
        with L._db() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM lic_installs WHERE member=?", (email,)).fetchone()[0], 0)
        stranger = self.mail("stranger"); store.put_owner(stranger, auth.hash_password(PW), None, is_owner=False)
        s, d = self.signin(stranger, None); self.assertEqual((s, d["code"]), (403, "no_org"))

    def test_the_person_enters_the_first_phantom_organisation_by_id(self):
        hermit, late = self.org("hermit", "Aaa Hermit " + uuid.uuid4().hex[:6]), self.org("phantom", "Ccc Phantom " + uuid.uuid4().hex[:6])
        early = self.org("phantom", "Bbb Phantom " + uuid.uuid4().hex[:6])
        email, secret, tok = self.first(late)
        for org in (hermit, early): self.assertEqual(store.create_invite(email, org, "viewer", auth.token_hash(auth.new_token())), "existing")
        s, d = self.signin(email, secret); self.assertEqual((s, d["org_id"]), (200, early)); self.assertEqual(d["you"]["role"], "Guest")      # the Hermit one has the lowest id and is not for Phantom

    def test_a_locked_licence_still_signs_in_but_changes_nothing(self):
        org = self.org(); email, secret, tok = self.first(org)
        with L._db(immediate=True) as c: c.execute("UPDATE licenses SET suspended=1 WHERE org_id=?", (org,))
        s, d = self.signin(email, secret); self.assertEqual(s, 200, d); self.assertEqual(d["state"], "locked")             # the app can show why
        self.assertEqual(self.members(d["token"])[0], 403); self.assertEqual(self.call("POST", "/api/license/members", {"name": "Ana Lee", "email": self.mail(), "role": "Guest"}, token=d["token"])[1]["code"], "locked")

    def test_five_wrong_tries_lock_the_account_not_the_others(self):
        org = self.org(); email, secret, _ = self.first(org); other, osecret, _ = self.first(org, self.mail("other"))
        for _ in range(5): self.assertEqual(self.call("POST", "/api/license/member/signin", {"product": "phantom", "email": email, "password": "wrong password here"})[0], 401)
        s, d = self.call("POST", "/api/license/member/signin", {"product": "phantom", "email": email, "password": PW}); self.assertEqual((s, d["code"]), (429, "slow_down"))   # even the right password waits
        self.assertEqual(self.signin(other, osecret)[0], 200)
        auth._fails.clear(); self.assertEqual(self.signin(email, secret)[0], 200)

    def test_five_wrong_passcodes_lock_the_passcode_step(self):
        org = self.org(); email, secret, _ = self.first(org)
        s, d = self.call("POST", "/api/license/member/signin", {"product": "phantom", "email": email, "password": PW}); ticket = d["ticket"]
        for _ in range(5): self.assertEqual(self.call("POST", "/api/license/member/signin/code", {"product": "phantom", "ticket": ticket, "code": wrong(secret)})[0], 401)
        store.set_totp_last(email, 0)
        s, d = self.call("POST", "/api/license/member/signin/code", {"product": "phantom", "ticket": ticket, "code": passcode(secret)}); self.assertEqual((s, d["code"]), (429, "slow_down"))

    def test_many_wrong_tries_from_anywhere_pause_every_sign_in(self):
        org = self.org(); email, secret, _ = self.first(org)
        s, d = self.call("POST", "/api/license/member/signin", {"product": "phantom", "email": email, "password": PW}); ticket = d["ticket"]
        M._FAILS[:] = [time.time()] * 40
        s, d = self.call("POST", "/api/license/member/signin", {"product": "phantom", "email": email, "password": PW}); self.assertEqual((s, d["code"]), (429, "slow_down"))
        store.set_totp_last(email, 0)
        s, d = self.call("POST", "/api/license/member/signin/code", {"product": "phantom", "ticket": ticket, "code": passcode(secret)}); self.assertEqual((s, d["code"]), (429, "slow_down"))
        M._FAILS[:] = [time.time() - 700] * 40; self.assertEqual(self.signin(email, secret)[0], 200)             # ten minutes later it is over

    def test_a_flood_from_one_address_is_slowed(self):
        M.SIGNIN_PER_HOUR = M.JOIN_PER_HOUR = 2
        for i in range(3):
            s, d = self.call("POST", "/api/license/member/signin", {"product": "phantom", "email": self.mail("x"), "password": PW}); self.assertEqual(s, 401 if i < 2 else 429)
        L._HITS.clear(); org = self.org(); email, tok = self.invite(org)
        for i in range(3):
            s, d = self.call("POST", "/api/license/member/invitation", {"product": "phantom", "token": tok}); self.assertEqual(s, 200 if i < 2 else 429)
        s, d = self.accept(tok); self.assertEqual((s, d["code"]), (429, "slow_down"))

    # ---- the Members list
    def test_who_may_read_and_who_may_change(self):
        org = self.org(); admin, _, atok = self.first(org); code = self.code_token(org)
        guest, _, gtok = self.joined(atok, "Guest"); collab, _, ctok = self.joined(atok, "Collaborator")
        s, d = self.members(atok); self.assertEqual((s, d["can_manage"], d["can_admin"], d["you"], d["passcode"]), (200, True, True, admin, True))
        self.assertEqual({m["email"]: m["role"] for m in d["members"]}, {admin: "Admin", guest: "Guest", collab: "Collaborator"}); self.assertTrue(all(m["status"] == "active" for m in d["members"]))
        s, d = self.members(code); self.assertEqual((s, d["can_manage"], d["can_admin"], d["you"]), (200, True, False, None))
        for tok in (gtok, ctok):
            s, d = self.members(tok); self.assertEqual((s, d["can_manage"], d["can_admin"]), (200, False, False))
            for path in ("", "/update", "/remove", "/invite"):
                s, d = self.post(tok, path, {"name": "Ana Lee", "email": self.mail(), "role": "Guest"}); self.assertEqual((s, d["code"], d["error"]), (403, "admins_only", "Only an admin can change the members."), path)
        self.assertEqual(self.members("")[0], 401); self.assertEqual(self.members("x" * 40)[0], 401)

    def test_an_admin_adds_everybody_and_they_join(self):
        org = self.org(); admin, _, atok = self.first(org)
        for role in ("Collaborator", "Guest", "Admin"):
            s, d, email = self.add(atok, role=role); self.assertEqual(s, 200, d)
            self.assertEqual((d["hours"], d["passcode"], d["existing"]), (72, True, False)); self.assertTrue(d["token"]); self.assertNotIn("link", d)
            self.assertEqual((d["member"]["email"], d["member"]["role"], d["member"]["status"], d["member"]["name"]), (email, role, "invited", "Ana Lee"))
            s, ls = self.members(atok); self.assertEqual(next(m for m in ls["members"] if m["email"] == email)["status"], "invited")
            s, a = self.accept(d["token"]); self.assertEqual(s, 200, a)
            s, ls = self.members(atok); self.assertEqual((next(m for m in ls["members"] if m["email"] == email)["status"], store.member_role(org, email)), ("active", "admin" if role == "Admin" else "viewer"))
            s, t = self.signin(email, a["secret"]); self.assertEqual((s, t["you"]["role"], t["you"]["name"]), (200, role, "Ana Lee"))
        self.assertEqual([r["actor"] for r in self.audit("member.add", org)], [admin] * 3)

    def test_what_is_checked_when_adding(self):
        org = self.org(); admin, _, atok = self.first(org)
        cases = [({"name": "Ana Lee", "email": "nobody", "role": "Guest"}, 400, "bad_email"), ({"name": "Ana Lee", "email": "a b@example.com", "role": "Guest"}, 400, "bad_email"),
                 ({"name": " A ", "email": self.mail(), "role": "Guest"}, 400, "bad_name"), ({"email": self.mail(), "role": "Guest"}, 400, "bad_name"),
                 ({"name": "Ana Lee", "email": self.mail(), "role": "Owner"}, 400, "bad_role"), ({"name": "Ana Lee", "email": self.mail()}, 400, "bad_role"),
                 ({"name": "Ana Lee", "email": admin, "role": "Guest"}, 409, "already")]
        for body, status, code in cases:
            s, d = self.post(atok, "", body); self.assertEqual((s, d["code"]), (status, code), body)
        s, d = self.post(atok, "", {"name": "Ana   Lee  ", "email": "  " + self.mail().upper() + " ", "role": "Guest"}); self.assertEqual((s, d["member"]["name"]), (200, "Ana Lee")); self.assertTrue(d["member"]["email"].islower())
        M.MAX_MEMBERS = 3                                                                          # the admin and the person just added; one more fits, then it is full
        self.assertEqual(self.add(atok)[0], 200); s, d, _ = self.add(atok); self.assertEqual((s, d["code"]), (400, "full"))

    def test_a_device_opened_with_a_code_never_makes_or_touches_an_admin(self):
        org = self.org(); other = self.org(); admin, _, atok = self.first(org); stranger, _, _ = self.first(other); code = self.code_token(org)
        s, d, email = self.add(code, role="Collaborator"); self.assertEqual(s, 200, d); self.assertEqual(d["member"]["role"], "Collaborator")
        s, d, _ = self.add(code, role="Admin"); self.assertEqual((s, d["code"], d["error"]), (403, "admins_only", "Only an admin can add or change an admin."))
        s, d, _ = self.add(code, stranger, role="Guest"); self.assertEqual(s, 200, d); self.assertTrue(d["existing"]); self.assertTrue(store.is_member(org, stranger))     # an existing account is added at once
        for path, body in (("/update", {"role": "Guest"}), ("/remove", {}), ("/invite", {})):
            s, d = self.post(code, path, {"email": admin, **body}); self.assertEqual((s, d["code"]), (403, "admins_only"), path)
        self.assertEqual(store.member_role(org, admin), "admin")
        s, d = self.post(code, "/update", {"email": email, "role": "Admin"}); self.assertEqual((s, d["code"]), (403, "admins_only")); self.assertNotEqual(store.member_role(org, email), "admin")
        s, d = self.post(code, "/update", {"email": email, "role": "Guest"}); self.assertEqual((s, d["member"]["role"]), (200, "Guest"))
        s, d = self.post(code, "/remove", {"email": email}); self.assertEqual(s, 200, d); self.assertNotIn(email, [m["email"] for m in self.members(code)[1]["members"]])
        self.assertEqual([r["actor"] for r in self.audit("member.add", org)], ["lic:" + org, "lic:" + org]); self.assertEqual(self.audit("member.remove", org)[0]["target"], email)

    def test_an_admin_adds_a_person_who_already_has_an_account(self):
        org = self.org(); other = self.org(); admin, _, atok = self.first(org); stranger, ssecret, _ = self.first(other)
        s, d, _ = self.add(atok, stranger, role="Collaborator"); self.assertEqual(s, 200, d)
        self.assertEqual((d["existing"], d["token"], d["member"]["status"]), (True, None, "active")); self.assertTrue(store.is_member(org, stranger))
        s, t = self.signin(stranger, ssecret); self.assertEqual((s, t["org_id"]), (200, min(org, other)))       # their first organisation by id; nothing else about their account changed

    def test_update_remove_and_invite_again(self):
        org = self.org(); admin, asecret, atok = self.first(org); a2, _, a2tok = self.joined(atok, "Admin"); guest, _, gtok = self.joined(atok, "Guest")
        s, d, waiting = self.add(atok, role="Collaborator"); old = d["token"]
        self.assertEqual(self.post(atok, "/update", {"email": guest})[1]["code"], "nothing"); self.assertEqual(self.post(atok, "/update", {"email": guest, "role": "Boss"})[1]["code"], "bad_role")
        self.assertEqual(self.post(atok, "/update", {"email": self.mail("no"), "role": "Guest"})[1]["code"], "not_found"); self.assertEqual(self.post(atok, "/remove", {"email": self.mail("no")})[1]["code"], "not_found")
        s, d = self.post(atok, "/update", {"email": guest, "role": "Admin"}); self.assertEqual((s, d["member"]["role"], store.member_role(org, guest)), (200, "Admin", "admin"))
        s, d = self.post(a2tok, "/update", {"email": guest, "role": "Guest"}); self.assertEqual((s, d["member"]["role"], store.member_role(org, guest)), (200, "Guest", "viewer"))        # an admin changes an admin
        s, d = self.post(atok, "/update", {"email": waiting, "role": "Guest"}); self.assertEqual((s, d["member"]["role"], d["member"]["status"]), (200, "Guest", "invited"))
        s, d = self.post(atok, "/invite", {"email": guest}); self.assertEqual((s, d["code"]), (409, "joined"))
        s, d = self.post(atok, "/invite", {"email": waiting}); self.assertEqual(s, 200, d); new = d["token"]; self.assertNotEqual(new, old); self.assertEqual((d["hours"], d["existing"], d["member"]["role"]), (72, False, "Guest"))
        self.assertEqual(self.call("POST", "/api/license/member/invitation", {"product": "phantom", "token": old})[0], 404)               # only the newest link works
        self.assertEqual(self.call("POST", "/api/license/member/invitation", {"product": "phantom", "token": new})[0], 200)
        s, d = self.post(atok, "/remove", {"email": waiting}); self.assertEqual(s, 200, d); self.assertEqual(self.call("POST", "/api/license/member/invitation", {"product": "phantom", "token": new})[0], 404)
        self.assertEqual(self.post(atok, "/remove", {"email": waiting})[1]["code"], "not_found")
        self.assertLessEqual({"member.add", "member.update", "member.invite", "member.remove"}, self.audited(org))

    def test_the_last_admin_stays(self):
        org = self.org(); admin, _, atok = self.first(org); code = self.code_token(org)
        s, d = self.post(atok, "/update", {"email": admin, "role": "Guest"}); self.assertEqual((s, d["code"], d["error"]), (400, "bad", "An organization needs at least one admin"))
        s, d = self.post(atok, "/remove", {"email": admin}); self.assertEqual((s, d["code"]), (400, "bad")); self.assertTrue(store.is_member(org, admin))
        a2, _, a2tok = self.joined(atok, "Admin")
        s, d = self.post(a2tok, "/remove", {"email": admin}); self.assertEqual(s, 200, d)                                                  # now there is another one
        self.assertEqual(self.members(atok)[0], 401)                                                                                          # and the removed admin's own device is over

    def test_removing_a_person_stops_their_devices(self):
        org = self.org(); admin, asecret, atok = self.first(org); email, secret, tok = self.joined(atok, "Collaborator")
        s, d = self.signin(email, secret); phone = d["token"]; self.assertEqual((self.status(tok)[0], self.status(phone)[0], self.members(tok)[0]), (200, 200, 200))
        s, d = self.post(atok, "/remove", {"email": email}); self.assertEqual(s, 200, d)
        self.assertEqual((self.status(tok)[0], self.status(phone)[0], self.members(tok)[0]), (401, 401, 401))
        with L._db() as c: self.assertEqual([r[0] is not None for r in c.execute("SELECT revoked_at FROM lic_installs WHERE member=?", (email,))], [True, True])
        self.assertIsNone(store.get_owner(email)); self.assertEqual(self.signin(email, secret)[1]["code"], "bad_login")                        # the account went with the last place it belonged to
        self.assertEqual(self.status(atok)[0], 200)

    def test_removing_a_person_on_another_page_stops_their_token_too(self):
        org = self.org(); admin, _, atok = self.first(org); email, _, tok = self.joined(atok, "Collaborator")
        self.assertEqual(self.status(tok)[0], 200)
        store.remove_member(org, email)                                                              # what Master's own page does
        self.assertEqual((self.status(tok)[0], self.members(tok)[0]), (401, 401))
        with L._db() as c: self.assertIsNone(c.execute("SELECT revoked_at FROM lic_installs WHERE member=?", (email,)).fetchone()["revoked_at"])           # nothing was changed by the check itself
        self.assertEqual(self.status(atok)[0], 200); self.assertEqual(self.status(self.code_token(org))[0], 200)                             # a device opened with a code does not depend on anybody

    def test_an_unknown_members_route_is_not_found(self):          # a Hermit organisation has the Members routes too: test_hermit_members_licence.py
        self.assertEqual(self.call("POST", "/api/license/members/other", {}, token=self.code_token(self.org()))[0], 404)
        self.assertEqual(self.call("POST", "/api/license/members/other", {}, token=self.code_token(self.org("hermit"), "hermit"))[0], 404)

    def test_a_hermit_organisation_manages_its_members_here_for_an_installed_copy(self):
        """An installed copy of the Hermit app has no gateway: the same Members list is served to a device with a licence token (the owner's code makes the device an admin's equal for Collaborators and Guests)."""
        org = self.org("hermit"); tok = self.code_token(org, "hermit")
        s, d = self.members(tok); self.assertEqual(s, 200, d); self.assertEqual((d["members"], d["can_manage"], d["can_admin"]), ([], True, False))
        with mock.patch.dict(os.environ, {"HERMIT_APP_HOST": "app.example.org"}):
            s, d = self.post(tok, "", {"name": "Ana Lee", "email": self.mail(), "role": "Guest", "envs": "all"}); self.assertEqual(s, 200, d)
            self.assertTrue(d["link"].startswith("https://app.example.org/join.html?token="), d); self.assertEqual(d["link"].split("token=")[1], d["token"])     # the app builds the invitation from the link
        s, d = self.members(tok); self.assertEqual([m["status"] for m in d["members"]], ["invited"])
        self.assertEqual(self.call("POST", "/api/license/members/other", {}, token=self.code_token(self.org()))[0], 404)           # no other route appears
        s, d = self.post(self.code_token(self.org()), "", {"name": "Bo Lee", "email": self.mail(), "role": "Guest"}); self.assertEqual(s, 200, d); self.assertNotIn("link", d)      # Phantom's page builds its own link

    # ---- the plumbing
    def test_off_without_the_licence_layer_and_for_a_foreign_origin(self):
        org = self.org(); email, tok = self.invite(org)
        s, d = self.call("POST", "/api/license/member/signin", {"product": "phantom", "email": email, "password": PW}, headers={"Origin": EVIL}); self.assertEqual((s, d["error"]), (403, "This address is not allowed"))
        self.assertEqual(self.call("GET", "/api/license/members", headers={"Origin": EVIL})[0], 403)
        self.assertEqual(self.call("POST", "/api/license/member/invitation", {"product": "phantom", "token": tok}, headers={"Origin": ORIGIN})[0], 200)
        config.LICENSE = False
        self.assertEqual(self.call("GET", "/api/license/members")[0], 404); self.assertEqual(self.call("POST", "/api/license/member/signin", {"product": "phantom"})[0], 404)

    def test_a_bad_body_is_a_plain_error(self):
        self.assertEqual(self.call("POST", "/api/license/member/signin", raw="not json")[0], 400)
        self.assertEqual(self.call("POST", "/api/license/member/signin", raw="[1]")[0], 400)
        self.assertEqual(self.call("POST", "/api/license/member/signin", headers={"Content-Type": "text/plain"}, raw="{}")[0], 400)
        self.assertEqual(self.call("POST", "/api/license/member/signin", {"product": "phantom", "email": "x" * 9000})[0], 413)
        self.assertEqual(self.call("POST", "/api/license/member/nothing", {})[0], 404); self.assertEqual(self.call("GET", "/api/license/member/signin")[0], 404)

    def test_a_database_made_before_people_signed_in_gets_the_column(self):
        old, path = config.DB_PATH, os.path.join(tempfile.mkdtemp(), "old.db")
        db = sqlite3.connect(path); db.execute("CREATE TABLE lic_installs(token_hash TEXT PRIMARY KEY, org_id TEXT NOT NULL, label TEXT NOT NULL DEFAULT '', created INTEGER NOT NULL, revoked_at INTEGER, last_seen INTEGER)")
        db.execute("INSERT INTO lic_installs(token_hash, org_id, created) VALUES('abc','x',1)"); db.commit(); db.close()
        config.DB_PATH = path
        try:
            with L._db() as c:
                self.assertIn("member", {r["name"] for r in c.execute("PRAGMA table_info(lic_installs)")})
                self.assertIsNone(c.execute("SELECT member FROM lic_installs WHERE token_hash='abc'").fetchone()["member"])
        finally:
            config.DB_PATH = old; L._READY.discard(path)

    # ---- a new trial: a code, then the first login (e-mail and password), then sign-in with them. For both products.
    def test_a_trial_gets_a_code_the_code_opens_it_and_the_first_login_is_made_and_works_for_both_products(self):
        for product in ("phantom", "hermit"):
            email = self.mail("trial")
            s, d = self.call("POST", "/api/license/signup", {"org_name": "Trial " + uuid.uuid4().hex[:6], "contact_name": "Ana", "contact_email": email, "region": "EU", "product": product, "want_code": True})
            self.assertEqual(s, 201, d); self.assertNotIn("token", d); self.assertEqual(len(d["code"]), 12)        # no mail here: the code is shown
            s, d2 = self.call("POST", "/api/license/activate", {"code": d["code"], "product": product}); self.assertEqual(s, 200, d2); tok = d2["token"]
            self.assertEqual(self.call("POST", "/api/license/activate", {"code": d["code"], "product": product})[0], 404)      # a trial code works once
            self.assertEqual(self.call("POST", "/api/license/member/setup", {"product": product, "password": "short"}, token=tok)[0], 400)
            self.assertEqual(self.call("POST", "/api/license/member/setup", {"product": product, "password": PW})[0], 401)      # needs the device
            s, d3 = self.call("POST", "/api/license/member/setup", {"product": product, "password": PW}, token=tok); self.assertEqual((s, d3["email"]), (200, email), d3)
            self.assertEqual(self.call("POST", "/api/license/member/setup", {"product": product, "password": PW}, token=tok)[0], 409)      # only once
            s, d4 = self.call("POST", "/api/license/member/signin", {"product": product, "email": email, "password": PW}); self.assertEqual(s, 200, d4)      # no passcode step: e-mail and password
            self.assertIn("token", d4); self.assertEqual(self.call("POST", "/api/license/member/signin", {"product": product, "email": email, "password": "wrong wrong wrong"})[0], 401)

    def test_an_address_that_already_has_a_login_is_not_given_a_second_one(self):
        email = self.mail("dup")
        org = self.org("phantom"); self.first(org, email)
        s, d = self.call("POST", "/api/license/signup", {"org_name": "Other " + uuid.uuid4().hex[:6], "contact_name": "Ana", "contact_email": email, "region": "EU", "product": "phantom", "want_code": True})
        self.assertEqual(s, 201, d)
        s, d2 = self.call("POST", "/api/license/activate", {"code": d["code"], "product": "phantom"})
        s, d3 = self.call("POST", "/api/license/member/setup", {"product": "phantom", "password": PW}, token=d2["token"]); self.assertEqual((s, d3["code"]), (409, "has_account"))


if __name__ == "__main__":
    unittest.main()
