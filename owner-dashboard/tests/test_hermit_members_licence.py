"""The Members page of the Hermit app in a copy that has no gateway of its own (the door at www.felixahealth.com/hermit/app/, an installed copy): it reaches the people of the organisation
through the licence routes of Master with the token of the device (docs/LICENSE_API.md, routes 19 to 23). The people are the ones the gateway shows: the same accounts, memberships, invitations and app_members rows.
An invited person accepts on Master's own page (api/invite and api/accept), signs in at the door with e-mail, password and passcode, and gets a token bound to them. Made-up organisations and addresses, no network.
The name sorts after test_hermit.py on purpose: pytest runs every module in one process on one database, and test_hermit.py seeds its demo organizations only into an empty one."""
import http.client, json, os, sys, tempfile, threading, time, unittest, unittest.mock, uuid
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import auth, config, store, server, licensing as L, lic_members as M, mailout as mailer
from http.server import ThreadingHTTPServer

PW = "correct horse battery"
ORIGIN = "http://127.0.0.1:8797"


def passcode(secret):
    return auth._code(secret, int(time.time()) // 30)


class HermitMembersLicence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown(); auth._fails.clear(); M._FAILS.clear(); L._HITS.clear()

    def setUp(self):
        self.keep = {k: getattr(config, k) for k in ("LICENSE", "CONTRIB_ORIGINS", "NO_2FA", "MIN_PASSWORD", "MASTER_EMAIL", "MAIL_FROM", "SMTP_HOST")}
        self.mail_old = (L.SYNC_MAIL, mailer.OUTBOX)
        config.LICENSE = True; config.CONTRIB_ORIGINS = {ORIGIN}; config.NO_2FA = False
        config.MASTER_EMAIL = config.MAIL_FROM = "master@example.com"; config.SMTP_HOST = ""
        L.SYNC_MAIL = True; mailer.OUTBOX = os.path.join(tempfile.mkdtemp(), "outbox")
        auth._fails.clear(); M._FAILS.clear(); L._HITS.clear()

    def tearDown(self):
        for k, v in self.keep.items(): setattr(config, k, v)
        L.SYNC_MAIL, mailer.OUTBOX = self.mail_old

    # ---- helpers
    def call(self, method, path, body=None, token=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        h = {"Content-Type": "application/json"}
        if token: h["Authorization"] = "Bearer " + token
        c.request(method, path, json.dumps(body) if body is not None else None, h)
        r = c.getresponse(); data = r.read(); c.close()
        try: data = json.loads(data)
        except Exception: pass
        return r.status, data

    def org(self, product="hermit"):
        with L._db(immediate=True) as c:
            return L._new_org(c, f"Hermit Licence Test {uuid.uuid4().hex[:8]}", "US", "Main", "owner@example.com", "Ada Test", product=product)

    def code_token(self, org, product="hermit"):
        """A device opened with the organisation's licence code: nobody in particular."""
        with L._db(immediate=True) as c: code, _ = L._make_code(c, org, max_uses=50)
        s, d = self.call("POST", "/api/license/activate", {"code": code, "product": product}); self.assertEqual(s, 200, d); return d["token"]

    def mail(self, name="ana"): return f"{name}-{uuid.uuid4().hex[:8]}@example.com"

    def members(self, tok): return self.call("GET", "/api/license/members", token=tok)
    def post(self, tok, path, body): return self.call("POST", "/api/license/members" + path, body, token=tok)

    def add(self, tok, role="Collaborator", envs=("e1",), name="Ana Lee", email=None):
        email = email or self.mail(); body = {"name": name, "email": email, "role": role}
        if envs is not None: body["envs"] = list(envs) if isinstance(envs, tuple) else envs
        s, d = self.post(tok, "", body); return s, d, email

    def accept(self, tok, pw=PW):
        """What the person does on Master's own page: read the invitation, then choose a password."""
        s, d = self.call("GET", "/api/invite/" + tok); self.assertEqual(s, 200, d)
        s, d = self.call("POST", "/api/accept", {"token": tok, "password": pw}); self.assertEqual(s, 200, d); return d

    def signin(self, email, secret, pw=PW):
        s, d = self.call("POST", "/api/license/member/signin", {"product": "hermit", "email": email, "password": pw})
        self.assertEqual((s, d.get("step")), (200, "code"), d)
        store.set_totp_last(email, 0)
        return self.call("POST", "/api/license/member/signin/code", {"product": "hermit", "ticket": d["ticket"], "code": passcode(secret)})

    def first_admin(self, org):
        """The first admin comes from Master's own invitation: accepted on Master's page, signed in at the door. (email, secret, token)."""
        email, tok = self.mail("first"), auth.new_token()
        self.assertEqual(store.create_invite(email, org, "admin", auth.token_hash(tok)), "invited")
        secret = self.accept(tok)["secret"]; s, d = self.signin(email, secret); self.assertEqual(s, 200, d); return email, secret, d["token"]

    # ---- a device opened with a code
    def test_the_list_add_update_invite_and_remove_work_for_a_hermit_organisation(self):
        org = self.org(); tok = self.code_token(org)
        s, d = self.members(tok); self.assertEqual(s, 200, d)
        self.assertEqual((d["members"], d["can_manage"], d["can_admin"], d["you"]), ([], True, False, None))
        s, d, email = self.add(tok, envs=["e1", "e2"]); self.assertEqual(s, 200, d)
        self.assertEqual((d["member"]["email"], d["member"]["role"], d["member"]["status"], d["member"]["envs"]), (email, "Collaborator", "invited", ["e1", "e2"]))
        self.assertEqual((d["existing"], d["hours"], d["passcode"]), (False, 72, True)); self.assertTrue(d["token"])
        inv = store.read_invite(auth.token_hash(d["token"])); self.assertEqual((inv["org_id"], inv["email"], inv["role"]), (org, email, "viewer"))      # the invitation is in Master, for this organisation
        self.assertEqual([m["email"] for m in self.members(tok)[1]["members"]], [email])
        s, again, _ = self.add(tok, envs=["e1"], email=email); self.assertEqual(s, 200, again); self.assertNotEqual(again["token"], d["token"])      # not accepted yet: a new link, and the old one stops
        self.assertEqual(self.call("GET", "/api/invite/" + d["token"])[0], 404); d = again; self.assertEqual([m["email"] for m in self.members(tok)[1]["members"]], [email])
        self.assertEqual(self.post(tok, "/update", {"email": email, "envs": ["e1", "e2"]})[0], 200)
        s, d2 = self.post(tok, "/update", {"email": email, "envs": ["e3"]}); self.assertEqual(s, 200, d2); self.assertEqual(d2["member"]["envs"], ["e3"])
        s, d2 = self.post(tok, "/update", {"email": email, "role": "Guest", "envs": "all"}); self.assertEqual((s, d2["member"]["role"], d2["member"]["envs"]), (200, "Guest", "all"))
        s, d3 = self.post(tok, "/invite", {"email": email}); self.assertEqual(s, 200, d3); self.assertNotEqual(d3["token"], d["token"])
        self.assertEqual(self.call("GET", "/api/invite/" + d["token"])[0], 404)                                       # the old link stopped
        self.assertEqual(self.call("GET", "/api/invite/" + d3["token"])[0], 200)
        s, d4 = self.post(tok, "/remove", {"email": email}); self.assertEqual((s, d4), (200, {"ok": True}))
        self.assertEqual(self.members(tok)[1]["members"], []); self.assertIsNone(store.read_invite(auth.token_hash(d3["token"])))

    def test_a_hermit_person_needs_an_environment_and_the_ids_are_checked(self):
        org = self.org(); tok = self.code_token(org)
        for envs in (None, [], "", "everything", ["bad id"], [1], ["x" * 65], ["e%d" % i for i in range(51)]):
            s, d, _ = self.add(tok, envs=envs); self.assertEqual((s, d.get("code")), (400, "bad_envs"), envs)
        self.assertEqual(self.members(tok)[1]["members"], [])
        s, d, email = self.add(tok, "Guest", "all"); self.assertEqual((s, d["member"]["envs"]), (200, "all"))
        s, d, email2 = self.add(tok, "Guest", ["e1", "e1", "e2"]); self.assertEqual((s, d["member"]["envs"]), (200, ["e1", "e2"]))      # a repeated id is one
        for body in ({"email": email2}, {"email": email2, "envs": []}, {"email": email2, "envs": ["bad id"]}):
            s, d = self.post(tok, "/update", body); self.assertEqual((s, d["code"]), (400, "nothing" if "envs" not in body else "bad_envs"), body)

    def test_a_device_opened_with_a_code_never_makes_or_touches_an_admin(self):
        org = self.org(); tok = self.code_token(org)
        s, d, _ = self.add(tok, "Admin", "all"); self.assertEqual((s, d["code"]), (403, "admins_only"))
        admin, _, atok = self.first_admin(org)
        s, d = self.members(tok); self.assertEqual([m["role"] for m in d["members"]], ["Admin"])
        for path, body in (("/update", {"email": admin, "role": "Guest"}), ("/remove", {"email": admin}), ("/invite", {"email": admin})):
            s, d = self.post(tok, path, body); self.assertEqual((s, d["code"]), (403, "admins_only"), path)
        s, d, email = self.add(tok, "Guest"); self.assertEqual(s, 200)
        s, d = self.post(tok, "/update", {"email": email, "role": "Admin"}); self.assertEqual((s, d["code"]), (403, "admins_only"))
        stranger = self.mail("stranger"); store.put_owner(stranger, auth.hash_password(PW), None, is_owner=False)           # an address with an account elsewhere
        s, d, _ = self.add(tok, email=stranger); self.assertEqual(s, 200, d); self.assertTrue(d["existing"])           # an existing account is added at once

    def test_a_phantom_organisation_has_no_environments_and_ignores_them(self):
        org = self.org("phantom"); tok = self.code_token(org, "phantom")
        s, d, email = self.add(tok, envs=None); self.assertEqual((s, d["member"]["envs"]), (200, "all"))               # no envs sent: as before
        s, d, email2 = self.add(tok, envs=["bad id"]); self.assertEqual((s, d["member"]["envs"]), (200, "all"))       # sent anyway: left out
        s, d = self.post(tok, "/update", {"email": email, "envs": ["e1"]}); self.assertEqual((s, d["code"]), (400, "nothing"))

    # ---- an invited person
    def test_the_invited_person_accepts_signs_in_at_the_door_and_stays_a_member(self):
        org = self.org(); tok = self.code_token(org)
        s, d, email = self.add(tok, "Collaborator", ["e2"], "Dana Reyes"); self.assertEqual(s, 200, d)
        got = self.accept(d["token"]); self.assertTrue(got["secret"]); self.assertEqual(got["email"], email)             # Master's own page: password, and the key for the authenticator
        self.assertEqual(self.call("GET", "/api/invite/" + d["token"])[0], 404)                                       # the link works once
        self.assertEqual(self.add(tok, email=email)[0], 409)                                                          # and they are a member now
        s, d = self.call("POST", "/api/license/member/signin", {"product": "hermit", "email": email, "password": "not the password"}); self.assertEqual((s, d["code"]), (401, "bad_login"))
        s, d = self.signin(email, got["secret"]); self.assertEqual(s, 200, d); mtok = d["token"]
        self.assertEqual((d["org_id"], d["product"], d["you"]["role"]), (org, "hermit", "Collaborator"))
        s, d = self.members(mtok); self.assertEqual(s, 200, d)
        self.assertEqual((d["can_manage"], d["can_admin"], d["you"]), (False, False, email))
        me = next(m for m in d["members"] if m["email"] == email)
        self.assertEqual((me["name"], me["role"], me["status"], me["envs"]), ("Dana Reyes", "Collaborator", "active", ["e2"]))
        self.assertTrue(me["last_active"])                                                                            # the Members page shows that they signed in
        s, d = self.post(mtok, "", {"name": "Eve Hacker", "email": self.mail("eve"), "role": "Guest", "envs": "all"}); self.assertEqual((s, d["code"]), (403, "admins_only"))
        s, d = self.post(tok, "/remove", {"email": email}); self.assertEqual(s, 200, d)
        self.assertEqual((self.members(mtok)[0], self.call("GET", "/api/license/status", token=mtok)[0]), (401, 401))   # their device stopped at once
        self.assertEqual(self.call("POST", "/api/license/member/signin", {"product": "hermit", "email": email, "password": PW})[0], 401)      # and the account went with them

    # ---- the access code of an invitation: the same invitation as the link, short enough to type at the door
    def test_a_new_hermit_invitation_has_a_short_access_code_and_the_link_carries_it(self):
        org = self.org(); tok = self.code_token(org)
        with unittest.mock.patch.dict(os.environ, {"HERMIT_APP_HOST": "app.example.com"}):
            s, d, email = self.add(tok, "Collaborator", ["e2"], "Dana Reyes")
        self.assertEqual(s, 200, d); code = d["token"]
        self.assertRegex(code, "^[%s]{12}$" % L.CODE_ALPHABET)                                                       # 12 letters and numbers, the alphabet of the licence codes
        self.assertEqual(d["code"], code[:4] + "-" + code[4:8] + "-" + code[8:])                                        # shown in three groups of four
        self.assertEqual(d["link"], "https://app.example.com/join.html?token=" + code)                                  # the link carries the same code
        inv = store.read_invite(auth.token_hash(code)); self.assertEqual((inv["org_id"], inv["email"], inv["role"]), (org, email, "viewer"))
        s, again = self.post(tok, "/invite", {"email": email}); self.assertEqual(s, 200, again)                       # a new invitation: a new code, and the old one stops
        self.assertRegex(again["token"], "^[%s]{12}$" % L.CODE_ALPHABET); self.assertNotEqual(again["token"], code)
        self.assertEqual(again["code"], again["token"][:4] + "-" + again["token"][4:8] + "-" + again["token"][8:])
        self.assertEqual(self.call("GET", "/api/invite/" + code)[0], 404); self.assertEqual(self.call("GET", "/api/invite/" + again["token"])[0], 200)       # Master's own page reads the code like a link token

    def test_the_invited_person_types_the_code_at_the_door_in_any_spelling_and_chooses_a_password(self):
        org = self.org(); tok = self.code_token(org)
        s, d, email = self.add(tok, "Collaborator", ["e2"], "Dana Reyes"); self.assertEqual(s, 200, d)
        for typed in (d["code"], d["code"].lower(), d["code"].replace("-", " ").lower(), "  " + d["token"].lower() + " "):                     # as people type it: dashes, spaces, small letters
            s, inv = self.call("POST", "/api/license/member/invitation", {"product": "hermit", "token": typed})
            self.assertEqual((s, inv["email"], bool(inv["organization"]), inv["passcode"]), (200, email, True, True), typed)
        s, short = self.call("POST", "/api/license/member/accept", {"product": "hermit", "token": d["code"].lower(), "password": "short"}); self.assertEqual((s, short["code"]), (400, "short_password"))
        s, got = self.call("POST", "/api/license/member/accept", {"product": "hermit", "token": d["code"].lower(), "password": PW}); self.assertEqual((s, got["email"]), (200, email), got)
        self.assertTrue(got["secret"])                                                                                 # the authenticator key, as after the link
        self.assertEqual(self.call("POST", "/api/license/member/invitation", {"product": "hermit", "token": d["code"]})[0], 404)           # the code works once
        s, again = self.call("POST", "/api/license/member/accept", {"product": "hermit", "token": d["code"], "password": PW}); self.assertEqual((s, again["code"]), (404, "gone"))
        s, d2 = self.signin(email, got["secret"]); self.assertEqual((s, d2["org_id"], d2["you"]["role"]), (200, org, "Collaborator"), d2)
        me = next(m for m in self.members(d2["token"])[1]["members"] if m["email"] == email)
        self.assertEqual((me["name"], me["role"], me["status"], me["envs"]), ("Dana Reyes", "Collaborator", "active", ["e2"]))

    def test_without_a_passcode_the_person_who_typed_the_code_signs_in_at_once(self):
        config.NO_2FA = True                                                                                           # the hosted setting: password only
        org = self.org(); tok = self.code_token(org)
        s, d, email = self.add(tok, "Guest", "all", "Eli Park"); self.assertEqual((s, d["passcode"]), (200, False), d)
        s, inv = self.call("POST", "/api/license/member/invitation", {"product": "hermit", "token": d["code"]}); self.assertEqual((s, inv["passcode"]), (200, False))
        s, got = self.call("POST", "/api/license/member/accept", {"product": "hermit", "token": d["code"], "password": PW}); self.assertEqual(s, 200, got); self.assertNotIn("secret", got)
        s, d2 = self.call("POST", "/api/license/member/signin", {"product": "hermit", "email": email, "password": PW}); self.assertEqual((s, d2["you"]["role"]), (200, "Guest"), d2); self.assertTrue(d2["token"])

    def test_an_old_long_link_token_is_read_as_before_and_a_wrong_or_foreign_code_opens_nothing(self):
        org = self.org(); email, old = self.mail("old"), auth.new_token(); self.assertGreater(len(old), 40)
        self.assertEqual(store.create_invite(email, org, "viewer", auth.token_hash(old)), "invited")                    # an invitation made before the codes
        s, inv = self.call("POST", "/api/license/member/invitation", {"product": "hermit", "token": old}); self.assertEqual((s, inv["email"]), (200, email))
        self.assertEqual(self.call("POST", "/api/license/member/invitation", {"product": "hermit", "token": old.upper()})[0], 404)       # a long token is read exactly as it is, never in capitals
        for wrong in ("", "ABCD-EFGH-JKLM", "short", "0123-4567-89AB", "A" * 12, None):
            s, d = self.call("POST", "/api/license/member/invitation", {"product": "hermit", "token": wrong}); self.assertEqual((s, d["code"]), (404, "gone"), wrong)
        s, new, _ = self.add(self.code_token(org), email=self.mail("new")); self.assertEqual(s, 200, new)
        self.assertEqual(self.call("POST", "/api/license/member/invitation", {"product": "phantom", "token": new["code"]})[0], 404)       # a code of a Hermit workplace is not an invitation to Phantom
        self.assertEqual(self.call("POST", "/api/license/member/accept", {"product": "phantom", "token": new["code"], "password": PW})[0], 404)
        self.assertEqual(self.call("POST", "/api/license/member/invitation", {"product": "hermit", "token": new["code"]})[0], 200)       # and it still opens the Hermit one
        s, got = self.call("POST", "/api/license/member/accept", {"product": "hermit", "token": old, "password": PW}); self.assertEqual((s, got["email"]), (200, email), got)

    def test_a_phantom_invitation_keeps_its_long_link_token_and_has_no_code(self):
        org = self.org("phantom"); tok = self.code_token(org, "phantom")
        s, d, email = self.add(tok, envs=None); self.assertEqual(s, 200, d)
        self.assertGreater(len(d["token"]), 40); self.assertNotIn("code", d)
        s, inv = self.call("POST", "/api/license/member/invitation", {"product": "phantom", "token": d["token"]}); self.assertEqual((s, inv["email"]), (200, email))

    def test_an_admin_person_manages_everybody_and_the_last_admin_stays(self):
        org = self.org(); admin, secret, atok = self.first_admin(org)
        s, d = self.members(atok); self.assertEqual((s, d["can_manage"], d["can_admin"], d["you"]), (200, True, True, admin))
        s, d, lee = self.add(atok, "Admin", None, "Lee Nakamura"); self.assertEqual((s, d["member"]["role"], d["member"]["envs"]), (200, "Admin", "all"))     # an Admin opens every environment: no list needed
        ltok = d["token"]
        s, d = self.post(atok, "/update", {"email": lee, "role": "Collaborator", "envs": ["e1"]}); self.assertEqual((s, d["member"]["role"], d["member"]["envs"]), (200, "Collaborator", ["e1"]))
        s, d = self.post(atok, "/update", {"email": admin, "role": "Guest", "envs": ["e1"]}); self.assertEqual(s, 400, d)                                       # the only admin cannot leave
        s, d = self.post(atok, "/remove", {"email": admin}); self.assertEqual(s, 400, d)
        s, d = self.post(atok, "/update", {"email": lee, "role": "Admin"}); self.assertEqual((s, d["member"]["envs"]), (200, "all"))
        s, d = self.post(atok, "/remove", {"email": admin}); self.assertEqual((s, d["code"]), (400, "bad"))                                                     # Lee has not accepted yet: the admin is still the only one
        self.accept(ltok)
        s, d = self.post(atok, "/remove", {"email": admin}); self.assertEqual(s, 200, d)                                                                         # Lee has joined as the second admin: the first can leave
        self.assertEqual(self.members(atok)[0], 401)

    # ---- the owner of this Master, signed in at the door with e-mail and password
    def owner(self, product="hermit"):
        """The owner of this Master: an account with the owner right, no authenticator (the password is the only step) and no organisation as a member. At the door they enter the owner's own organisation
        with a device named for them. (email, organisation, token)."""
        email = self.mail("boss"); store.put_owner(email, auth.hash_password(PW), None, is_owner=True)
        s, d = self.call("POST", "/api/license/member/signin", {"product": product, "email": email, "password": PW})
        self.assertEqual(s, 200, d); self.assertEqual((d["product"], d["you"]["email"], d["you"]["role"]), (product, email, "Admin")); self.assertFalse(store.is_member(d["org_id"], email))
        return email, d["org_id"], d["token"]

    def tidy(self, org, *emails):
        """Takes the people a test added out of the owner's own organisation again: every test of the process shares it."""
        for e in emails:
            try: store.app_member_remove(org, e)
            except (LookupError, ValueError): pass

    def test_the_owner_signed_in_with_e_mail_manages_the_people_of_the_owners_own_organisation(self):
        owner, org, tok = self.owner(); added = []; self.addCleanup(lambda: self.tidy(org, *added))
        s, d = self.members(tok); self.assertEqual((s, d["can_manage"], d["can_admin"], d["you"]), (200, True, True, owner))
        self.assertNotIn(owner, [m["email"] for m in d["members"]])                                                   # they manage the list without being on it
        s, d, collab = self.add(tok, "Collaborator", ["e1", "e2"]); added.append(collab); self.assertEqual(s, 200, d)
        self.assertEqual((d["member"]["role"], d["member"]["status"], d["member"]["envs"]), ("Collaborator", "invited", ["e1", "e2"]))
        s, d, boss = self.add(tok, "Admin", None, "Lee Nakamura"); added.append(boss); self.assertEqual((s, d["member"]["role"], d["member"]["envs"]), (200, "Admin", "all"))      # the owner gives the Admin role, which a code never does
        stranger = self.mail("stranger"); store.put_owner(stranger, auth.hash_password(PW), None, is_owner=False); added.append(stranger)       # an address with an account elsewhere
        s, d, _ = self.add(tok, "Guest", "all", email=stranger); self.assertEqual((s, d["existing"], d["token"], d["member"]["status"]), (200, True, None, "active"))
        s, d = self.post(tok, "/update", {"email": collab, "role": "Guest", "envs": "all"}); self.assertEqual((s, d["member"]["role"], d["member"]["envs"]), (200, "Guest", "all"))
        s, d = self.post(tok, "/update", {"email": boss, "role": "Collaborator", "envs": ["e1"]}); self.assertEqual((s, d["member"]["role"], d["member"]["envs"]), (200, "Collaborator", ["e1"]))      # and changes an Admin
        s, d = self.post(tok, "/invite", {"email": boss}); self.assertEqual(s, 200, d); self.assertTrue(d["token"])
        for e in (collab, boss, stranger): self.assertEqual(self.post(tok, "/remove", {"email": e}), (200, {"ok": True}), e)
        self.assertEqual({m["email"] for m in self.members(tok)[1]["members"]} & {collab, boss, stranger}, set())
        with store.db() as c: self.assertEqual({r["actor"] for r in c.execute("SELECT actor FROM audit WHERE action='member.add' AND org_id=? AND target IN (?,?,?)", (org, collab, boss, stranger))}, {owner})       # written under their own address

    def test_the_owner_signed_in_to_phantom_manages_its_people_too(self):
        owner, org, tok = self.owner("phantom"); added = []; self.addCleanup(lambda: self.tidy(org, *added))
        s, d = self.members(tok); self.assertEqual((s, d["can_manage"], d["can_admin"], d["you"]), (200, True, True, owner))
        s, d, email = self.add(tok, "Admin", None); added.append(email); self.assertEqual((s, d["member"]["role"], d["member"]["envs"]), (200, "Admin", "all"))      # a Phantom organisation has no environments
        s, d = self.post(tok, "/update", {"email": email, "role": "Guest"}); self.assertEqual((s, d["member"]["role"]), (200, "Guest"))
        self.assertEqual(self.post(tok, "/remove", {"email": email}), (200, {"ok": True}))

    def test_the_owner_right_is_for_the_owners_own_organisation_and_for_an_owner_account(self):
        org = self.org(); owner = self.mail("boss"); store.put_owner(owner, auth.hash_password(PW), None, is_owner=True)
        self.assertEqual(store.create_invite(owner, org, "viewer", auth.token_hash(auth.new_token())), "existing")                       # the owner is also a Guest of a customer's organisation
        s, d = self.call("POST", "/api/license/member/signin", {"product": "hermit", "email": owner, "password": PW}); self.assertEqual((s, d["org_id"], d["you"]["role"]), (200, org, "Guest"))
        s, ls = self.members(d["token"]); self.assertEqual((s, ls["can_manage"], ls["can_admin"], ls["you"]), (200, False, False, owner))   # there they are what Master says they are
        s, e, _ = self.add(d["token"]); self.assertEqual((s, e["code"]), (403, "admins_only"))
        admin, _, atok = self.first_admin(org); s, d, guest = self.add(atok, "Guest", "all"); got = self.accept(d["token"]); s, t = self.signin(guest, got["secret"]); self.assertEqual(s, 200, t)
        with L._db(immediate=True) as c: c.execute("UPDATE lic_installs SET label=? WHERE token_hash=?", ("owner " + guest, L._thash(t["token"])))
        s, ls = self.members(t["token"]); self.assertEqual((s, ls["can_manage"], ls["can_admin"]), (200, False, False))                  # a device named like the owner's gives a Guest nothing
        owner2, org2, tok = self.owner(); self.assertEqual(self.members(tok)[0], 200)
        store.put_owner(owner2, auth.hash_password(PW), None, is_owner=False)                                                           # the owner right is taken from the account
        self.assertEqual(self.members(tok)[0], 401)

    def test_the_owner_cannot_add_their_own_address_and_nothing_is_made(self):
        """The owner has no row in their own organisation and needs none. A row in their name used to turn their next sign-in into a Collaborator's, and the invitation had no link to send."""
        for product in ("hermit", "phantom"):
            owner, org, tok = self.owner(product); before = self.members(tok)[1]["members"]
            s, d, _ = self.add(tok, "Collaborator", ["e1"], "Mikolaj", owner)
            self.assertEqual((s, d["code"]), (409, "yourself"), d); self.assertIn("your own address", d["error"])
            self.assertEqual(self.members(tok)[1]["members"], before)                                                   # no row, no invitation
            self.assertFalse(store.is_member(org, owner))
            with store.db() as c: self.assertIsNone(c.execute("SELECT 1 FROM invites WHERE org_id=? AND email=?", (org, owner)).fetchone())
            s, d, _ = self.add(tok, "Collaborator", ["e1"], "Mikolaj", owner.upper()); self.assertEqual((s, d["code"]), (409, "yourself"), d)       # the address is read in lower case, as everywhere
            s, d = self.post(tok, "/update", {"email": owner, "role": "Guest", "envs": "all"}); self.assertEqual((s, d["code"]), (404, "not_found"))     # and there is nothing of theirs to change

    def test_an_address_with_a_login_is_added_at_once_without_a_token(self):
        owner, org, tok = self.owner(); stranger = self.mail("stranger"); store.put_owner(stranger, auth.hash_password(PW), None, is_owner=False); self.addCleanup(lambda: self.tidy(org, stranger))
        s, d, _ = self.add(tok, "Collaborator", ["e1"], "Eve Stone", stranger)
        self.assertEqual((s, d["existing"], d["token"], d.get("link"), d.get("code"), d["member"]["status"]), (200, True, None, None, None, "active"), d)       # no link and no code: the page says why, the address has a login

    def test_a_row_in_the_owners_own_name_does_not_turn_the_owner_into_a_member(self):
        """Such a row can still be in a Master where the own address was added before it was refused: the owner stays the owner at the door, and taking the row away keeps their device."""
        for product in ("hermit", "phantom"):
            owner, org, tok = self.owner(product); self.addCleanup(lambda o=org, e=owner: self.tidy(o, e))
            self.assertEqual(store.create_invite(owner, org, "viewer", auth.token_hash(auth.new_token())), "existing")
            store.app_member_put(org, owner, "Mikolaj", "Collaborator", "all"); self.assertTrue(store.is_member(org, owner))
            s, d = self.call("POST", "/api/license/member/signin", {"product": product, "email": owner, "password": PW}); self.assertEqual(s, 200, d)
            self.assertEqual((d["org_id"], d["you"]["role"]), (org, "Admin"))                                           # not Collaborator
            with L._db() as c: self.assertEqual(c.execute("SELECT label FROM lic_installs WHERE token_hash=?", (L._thash(d["token"]),)).fetchone()["label"], "owner " + owner)
            mine = d["token"]; s, ls = self.members(mine); self.assertEqual((s, ls["can_manage"], ls["can_admin"], ls["you"]), (200, True, True, owner))
            with L._db(immediate=True) as c:                                                                           # a device of theirs that signed in as a member (before this was fixed)
                old = L._new_token(c, org, "member " + owner); c.execute("UPDATE lic_installs SET member=? WHERE token_hash=?", (owner, L._thash(old)))
            self.assertEqual(self.members(old)[0], 200)
            self.assertEqual(self.post(mine, "/remove", {"email": owner}), (200, {"ok": True}))
            self.assertEqual(self.members(old)[0], 401)                                                                 # the member device stops at once
            s, ls = self.members(mine); self.assertEqual((s, ls["can_manage"], ls["can_admin"]), (200, True, True))      # the owner's own device stays
            self.assertNotIn(owner, [m["email"] for m in ls["members"]])
            s, d = self.call("POST", "/api/license/member/signin", {"product": product, "email": owner, "password": PW}); self.assertEqual((s, d["you"]["role"]), (200, "Admin"))

    def test_an_owner_who_belongs_only_to_a_customers_organisation_still_enters_it_and_nothing_is_made(self):
        org = self.org(); owner = self.mail("boss"); store.put_owner(owner, auth.hash_password(PW), None, is_owner=True)
        self.assertEqual(store.create_invite(owner, org, "viewer", auth.token_hash(auth.new_token())), "existing")
        with L._db() as c: before = c.execute("SELECT COUNT(*) n FROM orgs").fetchone()["n"]
        s, d = self.call("POST", "/api/license/member/signin", {"product": "hermit", "email": owner, "password": PW}); self.assertEqual((s, d["org_id"], d["you"]["role"]), (200, org, "Guest"), d)
        with L._db() as c: self.assertEqual(c.execute("SELECT COUNT(*) n FROM orgs").fetchone()["n"], before)         # looking for the owner's own organisation made none
        with unittest.mock.patch.object(L, "OWNER_ORG", "No such owner organisation"):
            self.assertIsNone(L._find_owner_org("hermit"))
        with L._db() as c: self.assertEqual(c.execute("SELECT COUNT(*) n FROM orgs").fetchone()["n"], before)

    def test_a_locked_licence_changes_nothing_and_a_foreign_route_is_not_found(self):
        org = self.org(); tok = self.code_token(org)
        with L._db(immediate=True) as c: c.execute("UPDATE licenses SET suspended=1 WHERE org_id=?", (org,))
        self.assertEqual(self.members(tok)[0], 403); self.assertEqual(self.add(tok)[0], 403)
        self.assertEqual(self.members("not-a-token-not-a-token-1234")[0], 401)
        self.assertEqual(self.call("POST", "/api/license/members/other", {}, token=self.code_token(self.org()))[0], 404)


if __name__ == "__main__":
    unittest.main()
