"""The Members page of the Hermit app: an admin adds a person, the person accepts the invitation (password, authenticator), signs in with e-mail, password and passcode, and the gateway knows who is asking.
Made-up organisations and addresses; the fake engine is not needed, no route here reaches the engine.
The name sorts after test_hermit.py on purpose: pytest runs every module in one process on one database, and test_hermit.py seeds its demo organizations only into an empty one."""
import http.client, json, os, sys, tempfile, threading, time, unittest, uuid
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import auth, config, store, server, gateway
from http.server import ThreadingHTTPServer

HOST = "app.members.test"
PW = "correct horse battery"


def passcode(secret, back=0):
    return auth._code(secret, int(time.time()) // 30 - back)


class Members(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old_env = os.environ.get("HERMIT_APP_HOST"); os.environ["HERMIT_APP_HOST"] = HOST
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H); cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown(); auth._fails.clear(); gateway._FAILS.clear()      # nothing of the tries counted here reaches the next module
        if cls.old_env is None: os.environ.pop("HERMIT_APP_HOST", None)
        else: os.environ["HERMIT_APP_HOST"] = cls.old_env

    def setUp(self):
        auth._fails.clear(); gateway._FAILS.clear(); self.no2fa = config.NO_2FA

    def tearDown(self): config.NO_2FA = self.no2fa

    # ---- helpers
    def call(self, method, path, body=None, cookie=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        h = {"Host": HOST, **(headers or {})}
        if cookie: h["Cookie"] = cookie
        if body is not None: h["Content-Type"] = "application/json"
        c.request(method, path, json.dumps(body) if body is not None else None, h)
        r = c.getresponse(); data = r.read(); jar = r.msg.get_all("Set-Cookie") or []; c.close()
        try: data = json.loads(data)
        except Exception: pass
        return r.status, data, jar

    @staticmethod
    def cookie(jar, name):
        """name=value of the cookie a response set (not one it cleared), or None."""
        for c in jar:
            if c.startswith(name + "=") and "Max-Age=0" not in c: return c.split(";")[0]
        return None

    def org(self, name=None):
        oid = store.create_org(name or "Members Co " + uuid.uuid4().hex[:6], "US", "Team", "Active"); return oid, store.app_code(oid)

    def admin_cookie(self, oid, code):
        s, d, jar = self.call("POST", "/api/gate/login", {"code": code}); self.assertEqual(s, 200, d)
        return self.cookie(jar, "hg_session")

    def mail(self, name="ana"): return f"{name}-{uuid.uuid4().hex[:8]}@example.com"

    def add(self, ck, email=None, name="Ana Lee", role="Collaborator", envs=("e1",)):
        email = email or self.mail()
        s, d, _ = self.call("POST", "/api/gate/members", {"name": name, "email": email, "role": role, "envs": list(envs) if envs != "all" else "all"}, ck)
        return s, d, email

    def accept(self, link, pw=PW):
        tok = link.split("token=")[1]
        s, d, _ = self.call("POST", "/api/gate/accept", {"token": tok, "password": pw}); self.assertEqual(s, 200, d); return d

    def sign_in(self, email, secret, pw=PW, remember=True):
        s, d, jar = self.call("POST", "/api/gate/signin", {"email": email, "password": pw, "remember": remember})
        if s != 200 or d.get("step") != "code": return s, d, jar
        return self.call("POST", "/api/gate/signin/code", {"ticket": d["ticket"], "code": passcode(secret), "remember": remember})

    def joined(self, ck, role="Collaborator", envs=("e1",)):
        """A member who accepted and signed in: (email, secret, member cookie)."""
        s, d, email = self.add(ck, role=role, envs=envs); self.assertEqual(s, 200, d)
        got = self.accept(d["link"]); s, d, jar = self.sign_in(email, got["secret"]); self.assertEqual(s, 200, d)
        return email, got["secret"], self.cookie(jar, "hg_member")

    def admin_member(self, oid):
        """An admin the way Master makes one (an invitation from the dashboard), who accepted and signed in: (email, secret, member cookie). The access code cannot make one."""
        email = self.mail("boss"); tok = auth.new_token(); store.create_invite(email, oid, "admin", auth.token_hash(tok))
        got = self.accept("/join.html?token=" + tok); s, d, jar = self.sign_in(email, got["secret"]); self.assertEqual(s, 200, d)
        return email, got["secret"], self.cookie(jar, "hg_member")

    # ---- the list and adding a person
    def test_the_list_belongs_to_a_signed_in_visitor_and_starts_empty(self):
        oid, code = self.org()
        s, d, _ = self.call("GET", "/api/gate/members"); self.assertEqual((s, d["code"]), (401, "locked"))
        ck = self.admin_cookie(oid, code)
        s, d, _ = self.call("GET", "/api/gate/members", cookie=ck)
        self.assertEqual((s, d["members"], d["can_manage"], d["can_admin"], d["you"]), (200, [], True, False, None))

    def test_adding_a_member_saves_them_with_an_invitation_that_is_still_there_later(self):
        oid, code = self.org(); ck = self.admin_cookie(oid, code)
        s, d, email = self.add(ck, name="  Ana   Lee ", role="Collaborator", envs=("e1", "e2")); self.assertEqual(s, 200, d)
        self.assertTrue(d["link"].startswith("/join.html?token="), d); self.assertFalse(d["existing"]); self.assertEqual(d["hours"], 72)
        m = d["member"]; self.assertEqual((m["email"], m["name"], m["role"], m["envs"], m["status"]), (email, "Ana Lee", "Collaborator", ["e1", "e2"], "invited"))
        s, d, _ = self.call("GET", "/api/gate/members", cookie=ck); self.assertEqual([x["email"] for x in d["members"]], [email])        # a new page load: still there
        self.assertTrue(any(a["action"] == "member.add" for a in store.audit_log(50)))
        _, _, bck = self.admin_member(oid); s, d, email2 = self.add(bck, role="Admin", envs=()); self.assertEqual(s, 200, d); self.assertEqual((d["member"]["role"], d["member"]["envs"]), ("Admin", "all"))      # an admin opens everything

    def test_a_visitor_gets_clear_answers_to_bad_input(self):
        oid, code = self.org(); ck = self.admin_cookie(oid, code); ok = {"name": "Ana Lee", "email": self.mail(), "role": "Guest", "envs": ["e1"]}
        for bad, key in (({"email": "nope"}, "bad_email"), ({"name": "A"}, "bad_name"), ({"role": "Owner"}, "bad_role"), ({"envs": []}, "bad_envs"), ({"envs": ["a b"]}, "bad_envs"), ({"envs": "nothing"}, "bad_envs")):
            s, d, _ = self.call("POST", "/api/gate/members", {**ok, **bad}, ck); self.assertEqual((s, d["code"]), (400, key), bad)
        self.assertEqual(self.call("GET", "/api/gate/members", cookie=ck)[1]["members"], [])                                          # nothing was saved

    def test_a_second_invitation_to_the_same_address_replaces_the_first(self):
        oid, code = self.org(); ck = self.admin_cookie(oid, code)
        s, a, email = self.add(ck); s, b, _ = self.add(ck, email=email)
        self.assertEqual(self.call("GET", "/api/gate/invite/" + a["link"].split("token=")[1])[0], 404)
        self.assertEqual(self.call("GET", "/api/gate/invite/" + b["link"].split("token=")[1])[0], 200)
        self.assertEqual(len(self.call("GET", "/api/gate/members", cookie=ck)[1]["members"]), 1)

    def test_an_address_that_already_has_an_account_is_added_at_once(self):
        oid, code = self.org(); _, _, bck = self.admin_member(oid); email = self.mail("old")
        store.put_owner(email, auth.hash_password(PW), auth.new_totp_secret())
        s, d, _ = self.add(bck, email=email); self.assertEqual(s, 200, d)
        self.assertEqual((d["existing"], d["link"], d["member"]["status"]), (True, None, "active"))
        s, d, _ = self.add(bck, email=email); self.assertEqual((s, d["code"]), (409, "already"))

    # ---- accepting
    def test_the_invitation_page_names_the_person_and_the_organization_and_the_link_works_once(self):
        oid, code = self.org("Night Owls"); ck = self.admin_cookie(oid, code); s, d, email = self.add(ck); tok = d["link"].split("token=")[1]
        s, i, _ = self.call("GET", "/api/gate/invite/" + tok); self.assertEqual((s, i["email"], i["organization"], i["min_password"]), (200, email, "Night Owls", config.MIN_PASSWORD))
        s, d, _ = self.call("POST", "/api/gate/accept", {"token": tok, "password": "short"}); self.assertEqual((s, d["code"]), (400, "short_password"))
        got = self.accept("?token=" + tok); self.assertEqual(got["email"], email); self.assertTrue(got["uri"].startswith("otpauth://totp/")); self.assertIn(got["secret"], got["uri"])
        self.assertEqual(self.call("POST", "/api/gate/accept", {"token": tok, "password": PW})[0], 404)                           # used up
        self.assertEqual(self.call("GET", "/api/gate/invite/" + tok)[0], 404)
        m = self.call("GET", "/api/gate/members", cookie=ck)[1]["members"]; self.assertEqual((m[0]["status"], m[0]["role"], m[0]["name"]), ("active", "Collaborator", "Ana Lee"))     # added, with what the admin typed
        self.assertTrue(store.is_member(oid, email))

    def test_guessing_invitation_links_is_limited(self):
        for i in range(5): self.assertEqual(self.call("GET", "/api/gate/invite/" + "x" * 20 + str(i))[0], 404)
        self.assertEqual(self.call("GET", "/api/gate/invite/" + "y" * 24)[0], 429)

    def test_the_join_page_is_open_to_a_visitor_who_is_not_signed_in(self):
        for p in ("/join.html", "/gate-join.js", "/login.html", "/gate-login.js"): self.assertEqual(self.call("GET", p)[0], 200, p)

    # ---- signing in: e-mail and password, then the passcode
    def test_sign_in_asks_for_the_passcode_after_the_password(self):
        oid, code = self.org(); ck = self.admin_cookie(oid, code); s, d, email = self.add(ck); got = self.accept(d["link"])
        s, d, jar = self.call("POST", "/api/gate/signin", {"email": email, "password": "wrong password here"}); self.assertEqual((s, d["code"]), (401, "bad_login"))
        s, d, jar = self.call("POST", "/api/gate/signin", {"email": email, "password": PW}); self.assertEqual((s, d["step"]), (200, "code")); self.assertEqual(jar, [])          # no session yet
        s, d2, jar = self.call("POST", "/api/gate/signin/code", {"ticket": d["ticket"], "code": "000000"}); self.assertEqual((s, d2["code"]), (401, "bad_passcode")); self.assertEqual(jar, [])
        s, d2, jar = self.call("POST", "/api/gate/signin/code", {"ticket": d["ticket"], "code": passcode(got["secret"])}); self.assertEqual((s, d2["ok"]), (200, True), d2)
        member = self.cookie(jar, "hg_member"); self.assertTrue(member); self.assertIsNone(self.cookie(jar, "hg_session")); self.assertTrue(any("hg_session=;" in c for c in jar))     # the member cookie replaces any access-code cookie
        self.assertTrue(all("HttpOnly" in c and "SameSite=Lax" in c for c in jar))
        s, d3, _ = self.call("GET", "/api/gate/members", cookie=member); self.assertEqual((s, d3["you"]), (200, email))
        self.assertTrue(self.call("GET", "/api/gate/members", cookie=member)[1]["members"][0]["last_active"])                     # last active is the sign-in
        s, d4, _ = self.call("POST", "/api/gate/signin/code", {"ticket": d["ticket"], "code": passcode(got["secret"])}); self.assertEqual((s, d4["code"]), (401, "bad_passcode"))     # a passcode works once

    def test_a_ticket_that_is_not_ours_or_a_wrong_passcode_gets_nowhere_and_tries_are_limited(self):
        s, d, _ = self.call("POST", "/api/gate/signin/code", {"ticket": "garbage", "code": "123456"}); self.assertEqual((s, d["code"]), (401, "again"))
        oid, code = self.org(); ck = self.admin_cookie(oid, code); s, d, email = self.add(ck); self.accept(d["link"])
        t = self.call("POST", "/api/gate/signin", {"email": email, "password": PW})[1]["ticket"]
        for i in range(5): self.assertEqual(self.call("POST", "/api/gate/signin/code", {"ticket": t, "code": "000000"})[0], 401)
        self.assertEqual(self.call("POST", "/api/gate/signin/code", {"ticket": t, "code": "000000"})[0], 429)

    def test_a_member_who_has_no_authenticator_signs_in_with_the_password_alone(self):
        oid, code = self.org(); ck = self.admin_cookie(oid, code); config.NO_2FA = True
        s, d, email = self.add(ck); got = self.accept(d["link"]); self.assertNotIn("secret", got)
        s, d, jar = self.call("POST", "/api/gate/signin", {"email": email, "password": PW}); self.assertEqual((s, d["ok"]), (200, True)); self.assertTrue(self.cookie(jar, "hg_member"))
        config.NO_2FA = False; store.set_totp_off(email, True)                                                                     # or the person switched the code off for their own account
        s, d, jar = self.call("POST", "/api/gate/signin", {"email": email, "password": PW}); self.assertEqual(s, 200); self.assertTrue(self.cookie(jar, "hg_member"))

    def test_an_owner_account_with_an_authenticator_gets_the_passcode_step_too(self):
        email = self.mail("boss"); secret = auth.new_totp_secret(); store.put_owner(email, auth.hash_password(PW), secret, is_owner=True); store.create_org("Master", status="Active")
        s, d, jar = self.sign_in(email, secret); self.assertEqual((s, d["ok"]), (200, True), d)
        self.assertTrue(self.cookie(jar, "hg_session")); self.assertIsNone(self.cookie(jar, "hg_member"))                         # an owner is the organization itself, as before

    def test_the_access_code_still_works_and_it_replaces_a_member_sign_in(self):
        oid, code = self.org(); ck = self.admin_cookie(oid, code); email, secret, member = self.joined(ck)
        s, d, jar = self.call("POST", "/api/gate/login", {"code": code}); self.assertEqual(s, 200)
        self.assertTrue(self.cookie(jar, "hg_session")); self.assertTrue(any(c.startswith("hg_member=;") for c in jar))
        s, d, jar = self.call("POST", "/api/gate/logout"); self.assertEqual(s, 200); self.assertTrue(any(c.startswith("hg_member=;") for c in jar) and any(c.startswith("hg_session=;") for c in jar))

    # ---- who may change the list, and what a change does at once
    def test_only_an_admin_changes_the_members_and_everybody_signed_in_reads_them(self):
        oid, code = self.org(); ck = self.admin_cookie(oid, code); guest, _, gck = self.joined(ck, role="Guest")
        s, d, _ = self.call("GET", "/api/gate/members", cookie=gck); self.assertEqual((s, d["can_manage"], d["can_admin"], d["you"]), (200, False, False, guest))
        for path, body in (("/api/gate/members", {"name": "Bob Ray", "email": self.mail(), "role": "Admin", "envs": "all"}), ("/api/gate/members/update", {"email": guest, "role": "Admin"}), ("/api/gate/members/remove", {"email": guest}), ("/api/gate/members/invite", {"email": guest})):
            s, d, _ = self.call("POST", path, body, gck); self.assertEqual((s, d["code"]), (403, "admins_only"), path)
        self.assertEqual(self.call("GET", "/api/gate/members", cookie=gck)[1]["members"][0]["role"], "Guest")                      # the Guest did not make themselves an admin
        boss, _, bck = self.admin_member(oid)
        s, d, _ = self.call("GET", "/api/gate/members", cookie=bck); self.assertEqual((d["can_manage"], d["can_admin"], d["you"]), (True, True, boss))
        s, d, _ = self.add(bck); self.assertEqual(s, 200, d)                                                                       # an admin member may

    def test_a_role_change_counts_on_the_next_request(self):
        oid, code = self.org(); ck = self.admin_cookie(oid, code); a, _, ack = self.admin_member(oid); b, _, bck = self.joined(ck, role="Guest")
        self.assertEqual(self.call("POST", "/api/gate/members", {"name": "X Y", "email": self.mail(), "role": "Guest", "envs": ["e1"]}, bck)[0], 403)
        s, d, _ = self.call("POST", "/api/gate/members/update", {"email": b, "role": "Admin"}, ack); self.assertEqual((s, d["member"]["role"], d["member"]["envs"]), (200, "Admin", "all"))
        self.assertEqual(self.call("POST", "/api/gate/members", {"name": "X Y", "email": self.mail(), "role": "Guest", "envs": ["e1"]}, bck)[0], 200)
        s, d, _ = self.call("POST", "/api/gate/members/update", {"email": b, "role": "Collaborator", "envs": ["e2"]}, ack); self.assertEqual((s, d["member"]["role"], d["member"]["envs"]), (200, "Collaborator", ["e2"]))
        self.assertEqual(self.call("POST", "/api/gate/members", {"name": "X Y", "email": self.mail(), "role": "Guest", "envs": ["e1"]}, bck)[0], 403)

    def test_environments_can_change_alone_and_an_empty_pick_is_refused(self):
        oid, code = self.org(); ck = self.admin_cookie(oid, code); s, d, email = self.add(ck, envs=("e1",))
        s, d, _ = self.call("POST", "/api/gate/members/update", {"email": email, "envs": ["e2", "e3"]}, ck); self.assertEqual((s, d["member"]["envs"], d["member"]["role"]), (200, ["e2", "e3"], "Collaborator"))
        self.assertEqual(self.call("POST", "/api/gate/members/update", {"email": email, "envs": []}, ck)[1]["code"], "bad_envs")
        self.assertEqual(self.call("POST", "/api/gate/members/update", {"email": email}, ck)[1]["code"], "nothing")
        self.assertEqual(self.call("POST", "/api/gate/members/update", {"email": self.mail("nobody"), "role": "Guest"}, ck)[0], 404)

    def test_removing_a_member_ends_their_access_at_once_and_forgets_the_account(self):
        oid, code = self.org(); ck = self.admin_cookie(oid, code); email, _, mck = self.joined(ck)
        self.assertEqual(self.call("GET", "/api/gate/members", cookie=mck)[0], 200)
        s, d, _ = self.call("POST", "/api/gate/members/remove", {"email": email}, ck); self.assertEqual((s, d["ok"]), (200, True))
        s, d, _ = self.call("GET", "/api/gate/members", cookie=mck); self.assertEqual((s, d["code"]), (401, "locked"))             # the cookie is still signed, the organization no longer has the person
        self.assertIsNone(store.get_owner(email)); self.assertEqual(self.call("GET", "/api/gate/members", cookie=ck)[1]["members"], [])

    def test_somebody_who_has_not_accepted_can_be_cancelled_and_gets_a_new_link_on_ask(self):
        oid, code = self.org(); ck = self.admin_cookie(oid, code); s, d, email = self.add(ck); old = d["link"].split("token=")[1]
        s, d, _ = self.call("POST", "/api/gate/members/invite", {"email": email}, ck); self.assertEqual(s, 200, d); new = d["link"].split("token=")[1]
        self.assertNotEqual(old, new); self.assertEqual(self.call("GET", "/api/gate/invite/" + old)[0], 404); self.assertEqual(self.call("GET", "/api/gate/invite/" + new)[0], 200)
        self.assertEqual(len(self.call("GET", "/api/gate/members", cookie=ck)[1]["members"]), 1)
        s, d, _ = self.call("POST", "/api/gate/members/remove", {"email": email}, ck); self.assertEqual(s, 200)
        self.assertEqual(self.call("GET", "/api/gate/invite/" + new)[0], 404); self.assertEqual(self.call("GET", "/api/gate/members", cookie=ck)[1]["members"], [])
        s, d, email2 = self.add(ck); got = self.accept(d["link"])
        s, d, _ = self.call("POST", "/api/gate/members/invite", {"email": email2}, ck); self.assertEqual((s, d["code"]), (409, "joined"))

    def test_an_organization_keeps_at_least_one_admin(self):
        oid, code = self.org(); ck = self.admin_cookie(oid, code); one, _, ock = self.admin_member(oid); two, _, _ = self.joined(ck, role="Guest")
        s, d, _ = self.call("POST", "/api/gate/members/update", {"email": one, "role": "Guest", "envs": ["e1"]}, ock); self.assertEqual(s, 400); self.assertIn("admin", d["message"])
        s, d, _ = self.call("POST", "/api/gate/members/remove", {"email": one}, ock); self.assertEqual(s, 400)
        self.assertEqual(self.call("POST", "/api/gate/members/update", {"email": two, "role": "Admin"}, ock)[0], 200)                  # with a second admin the first may step down
        self.assertEqual(self.call("POST", "/api/gate/members/update", {"email": one, "role": "Guest", "envs": ["e1"]}, ock)[0], 200)

    def test_the_access_code_never_makes_an_admin_and_never_reaches_an_account_that_exists_already(self):
        """The code is a shared pilot lock. Whoever types it may look after the Collaborators and Guests; the Admin role and accounts of other organizations stay with an admin."""
        oid, code = self.org(); ck = self.admin_cookie(oid, code); boss, _, bck = self.admin_member(oid)
        s, d, _ = self.add(ck, role="Admin", envs=()); self.assertEqual((s, d["code"]), (403, "admins_only"), d)                    # no new admin
        self.assertEqual([m["email"] for m in self.call("GET", "/api/gate/members", cookie=ck)[1]["members"]], [boss])           # and nothing was saved
        s, d, guest = self.add(ck, role="Guest"); self.assertEqual(s, 200, d)
        s, d, _ = self.call("POST", "/api/gate/members/update", {"email": guest, "role": "Admin"}, ck); self.assertEqual((s, d["code"]), (403, "admins_only"))   # no promotion
        self.assertEqual(self.call("POST", "/api/gate/members/update", {"email": guest, "role": "Collaborator", "envs": ["e2"]}, ck)[0], 200)                     # the rest stays open
        s, d, pending = self.add(bck, role="Admin", envs=()); self.assertEqual(s, 200, d)                                         # an admin invites an admin
        for path, body in (("/api/gate/members/update", {"email": pending, "role": "Guest", "envs": ["e1"]}), ("/api/gate/members/update", {"email": boss, "envs": ["e1"]}), ("/api/gate/members/remove", {"email": boss}),
                           ("/api/gate/members/remove", {"email": pending}), ("/api/gate/members/invite", {"email": pending})):
            s, d, _ = self.call("POST", path, body, ck); self.assertEqual((s, d["code"]), (403, "admins_only"), path)              # no demotion, no removal, no new link for an admin
        self.assertEqual({m["email"]: m["role"] for m in self.call("GET", "/api/gate/members", cookie=ck)[1]["members"]}, {boss: "Admin", pending: "Admin", guest: "Collaborator"})
        # an e-mail address that has an account (here: of somebody in another organization) cannot be pulled into this organization with the code
        other = self.mail("elsewhere"); store.put_owner(other, auth.hash_password(PW), auth.new_totp_secret())
        s, d, _ = self.add(ck, email=other, role="Guest"); self.assertEqual((s, d["code"]), (409, "has_account"), d); self.assertFalse(store.is_member(oid, other))
        s, d, _ = self.add(bck, email=other, role="Guest"); self.assertEqual((s, d["existing"]), (200, True)); self.assertTrue(store.is_member(oid, other))             # an admin may

    def test_one_organization_never_touches_the_people_of_another(self):
        a, acode = self.org(); b, bcode = self.org(); ack = self.admin_cookie(a, acode); bck = self.admin_cookie(b, bcode); s, d, email = self.add(bck)
        for path, body in (("/api/gate/members/update", {"email": email, "role": "Admin"}), ("/api/gate/members/remove", {"email": email}), ("/api/gate/members/invite", {"email": email})):
            self.assertEqual(self.call("POST", path, body, ack)[0], 404, path)
        self.assertEqual(self.call("GET", "/api/gate/members", cookie=ack)[1]["members"], []); self.assertEqual(len(self.call("GET", "/api/gate/members", cookie=bck)[1]["members"]), 1)

    def test_a_new_access_code_signs_everybody_out_members_too(self):
        oid, code = self.org(); ck = self.admin_cookie(oid, code); email, _, mck = self.joined(ck)
        self.assertEqual(self.call("GET", "/api/gate/members", cookie=mck)[0], 200)
        store.set_app_code(oid, "brand-new-code-1234")
        self.assertEqual(self.call("GET", "/api/gate/members", cookie=mck)[0], 401)

    def test_a_member_cookie_cannot_be_forged_or_moved_to_another_person(self):
        oid, code = self.org(); ck = self.admin_cookie(oid, code); email, _, mck = self.joined(ck); other = self.mail("other"); store.put_owner(other, auth.hash_password(PW), None); store.create_invite(other, oid, "admin", auth.token_hash("t" * 30))
        value = mck.split("=", 1)[1]; e64, rest = value.split(".", 1)
        moved = "hg_member=" + gateway._b64(other) + "." + rest                                                                    # somebody else's address with this person's signature
        self.assertEqual(self.call("GET", "/api/gate/members", cookie=moved)[0], 401)
        self.assertEqual(self.call("GET", "/api/gate/members", cookie="hg_member=" + value[:-3] + "abc")[0], 401)
        self.assertEqual(self.call("GET", "/api/gate/members", cookie="hg_member=nonsense")[0], 401)

    def test_nothing_of_this_exists_on_the_dashboards_own_address(self):
        s, d, _ = self.call("POST", "/api/gate/accept", {"token": "x", "password": PW}, headers={"Host": "dashboard.test"}); self.assertEqual(s, 404)
        s, d, _ = self.call("GET", "/api/gate/members", headers={"Host": "dashboard.test"}); self.assertIn(s, (401, 404))


if __name__ == "__main__":
    unittest.main()
