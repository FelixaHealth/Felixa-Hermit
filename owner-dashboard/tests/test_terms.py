"""The Felixa agreement: the text is shown word for word, nothing is asked until all three documents exist, and nobody gets further than the accept screen before accepting."""
import html, json, os, re, shutil, sys, tempfile, threading, unittest, http.client
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
TMP = tempfile.mkdtemp(prefix="terms-")
os.environ.setdefault("HERMIT_DATA", os.path.join(TMP, "data"))
import terms

SOURCE = os.path.join(ROOT, "legal", "terms-1.0.md")


SHIPPED = os.path.join(ROOT, "legal")


def agreement_only():
    """A folder that holds the agreement and neither policy: the state in which nothing is asked."""
    d = tempfile.mkdtemp(prefix="legal-")
    shutil.copy(SOURCE, d)
    return d


def with_policies():
    d = tempfile.mkdtemp(prefix="legal-")
    shutil.copy(SOURCE, d)
    for name in ("privacy-policy-1.0.md", "acceptable-use-1.0.md"):
        with open(os.path.join(d, name), "w", encoding="utf-8") as f: f.write("A policy for tests\n")
    return d


class TheText(unittest.TestCase):
    def setUp(self): self.old = os.environ.pop("HERMIT_LEGAL_DIR", None)          # the folder that ships with the app

    def tearDown(self):
        os.environ.pop("HERMIT_LEGAL_DIR", None)
        if self.old: os.environ["HERMIT_LEGAL_DIR"] = self.old

    def test_every_word_of_the_agreement_is_on_the_page(self):
        with open(SOURCE, encoding="utf-8") as f: text = f.read()
        page = terms.to_html(text)
        shown = html.unescape(re.sub(r"<[^>]+>", " ", page)).split()
        written = re.sub(r"\[([^\]]+)\]\(https://[^)]+\)", r"\1", text)
        written = " ".join(re.sub(r"^\* ", "", l.strip()) for l in written.splitlines()).split()
        self.assertEqual(shown, written)

    def test_the_three_boxes_are_the_documents_own_words(self):
        intro, ticks, notes = terms.boxes()
        with open(SOURCE, encoding="utf-8") as f: text = f.read()
        self.assertEqual(len(ticks), 3)
        for t in ticks: self.assertIn("☐ " + t, text)
        self.assertIn(intro, text); self.assertEqual(len(notes), 3)

    def test_the_current_documents_show_no_version_number(self):
        for page in terms.PAGES:
            self.assertNotRegex(terms.read(page)[1], r"(?i)version:? ?\d")

    def test_nothing_is_asked_until_all_three_documents_exist(self):
        os.environ["HERMIT_LEGAL_DIR"] = agreement_only()
        self.assertFalse(terms.active())
        os.environ["HERMIT_LEGAL_DIR"] = with_policies()
        self.assertTrue(terms.active())

    def test_the_app_ships_all_three_documents_with_no_blank_left_in_them(self):
        self.assertEqual(os.path.dirname(terms.versions("privacy-policy")["1.0"]), SHIPPED)
        self.assertTrue(terms.active())
        for page in terms.PAGES:
            self.assertEqual(terms.page("/legal/" + page)[0], 200)
        for name in ("privacy-policy-1.0.md", "acceptable-use-1.0.md"):
            with open(os.path.join(SHIPPED, name), encoding="utf-8") as f: self.assertNotIn("[", f.read(), name)


class TheCopy(unittest.TestCase):
    def test_the_mail_is_short_and_links_to_the_exact_words_without_a_number_for_them(self):
        import licensing
        got = {}
        with mock.patch.object(licensing, "_mail", lambda to, subject, body, kind, html=None, sender=None: got.update(to=to, subject=subject, body=body, html=html)), \
             mock.patch.dict(os.environ, {"HERMIT_LEGAL_DIR": with_policies()}):
            terms.send_copy("a@example.test")
        self.assertEqual((got["to"], got["subject"]), ("a@example.test", "Your Felixa terms"))
        self.assertNotRegex(got["body"] + got["html"].split("<body", 1)[-1], r"(?i)version|/legal/[a-z-]+/\d")
        with mock.patch.dict(os.environ, {"HERMIT_LEGAL_DIR": with_policies()}):
            for page in terms.PAGES:
                path = f"/legal/{page}/{terms.read(page)[2][:12]}"
                self.assertIn(path, got["body"]); self.assertIn(path, got["html"])
                self.assertEqual((terms.page(path), terms.page(f"/legal/{page}/{'0' * 12}")[0]), (terms.page("/legal/" + page), 404))
        self.assertIn(">Read your terms</a>", got["html"])
        self.assertLess(len(got["body"].split()), 50)


class H:                                                              # as much of a request as the records need
    def __init__(self, cookie=""): self.headers = {"Cookie": cookie}


ALL = {"terms": True, "privacy": True, "acceptable_use": True}


class TheRecord(unittest.TestCase):
    def setUp(self):
        import config
        self.config, self.db = config, config.DB_PATH
        config.DB_PATH = os.path.join(tempfile.mkdtemp(prefix="termsdb-"), "t.db")
        self.old = os.environ.get("HERMIT_LEGAL_DIR")
        self.legal = os.environ["HERMIT_LEGAL_DIR"] = with_policies()
        self.sent = []; self.send = terms.send_copy; terms.send_copy = lambda to, app="hermit": self.sent.append(to)

    def tearDown(self):
        terms.send_copy = self.send; self.config.DB_PATH = self.db
        os.environ.pop("HERMIT_LEGAL_DIR", None)
        if self.old: os.environ["HERMIT_LEGAL_DIR"] = self.old

    def test_all_three_boxes_are_needed(self):
        for miss in ALL:
            status, out, _ = terms.accept(H(), {"boxes": {**ALL, miss: False}}, "a@example.test")
            self.assertEqual(status, 400, miss)
        self.assertEqual(terms.history("user:a@example.test"), [])

    def test_the_six_things_section_27_names_are_kept(self):
        status, _, heads = terms.accept(H(), {"boxes": ALL}, "a@example.test", "org1")
        self.assertEqual((status, heads, self.sent), (200, [], ["a@example.test"]))
        rows = terms.history("user:a@example.test")
        self.assertEqual([(r["doc"], r["version"], r["action"]) for r in rows], [("felixa-terms", "1.0", "agreed"), ("felixa-privacy-policy", "1.0", "acknowledged"), ("felixa-acceptable-use", "1.0", "agreed")])
        for r in rows: self.assertTrue(r["account"] and len(r["sha256"]) == 64 and r["at"] > 0)
        self.assertFalse(terms.needed(H(), "a@example.test"))

    def test_records_cannot_be_changed_or_removed(self):
        import sqlite3, store
        terms.accept(H(), {"boxes": ALL}, "a@example.test")
        for sql in ("UPDATE terms_acceptances SET action='x'", "DELETE FROM terms_acceptances"):
            with self.assertRaises(sqlite3.DatabaseError):
                with store.db() as c: c.execute(sql)

    def test_the_screen_is_for_the_first_run_only_and_the_old_version_stays_readable(self):
        terms.accept(H(), {"boxes": ALL}, "a@example.test")
        with open(os.path.join(self.legal, "terms-1.1.md"), "w", encoding="utf-8") as f:
            with open(SOURCE, encoding="utf-8") as g: f.write(g.read() + "\nMore.\n")
        self.assertFalse(terms.needed(H(), "a@example.test"))
        self.assertEqual(terms.page("/legal/terms/1.0")[0], 200)
        self.assertIn(b"More.", terms.page("/legal/terms")[1])

    def test_a_browser_without_an_account_gives_an_address_and_is_remembered(self):
        self.assertEqual(terms.accept(H(), {"boxes": ALL}, None)[0], 400)
        status, _, heads = terms.accept(H(), {"boxes": ALL, "email": "b@example.test"}, None)
        self.assertEqual((status, self.sent), (200, ["b@example.test"]))
        cookie = heads[0][1].split(";")[0]
        self.assertFalse(terms.needed(H(cookie), None))
        self.assertTrue(terms.needed(H(cookie[:-1] + ("0" if cookie[-1] != "0" else "1")), None))      # a changed cookie counts for nothing
        self.assertTrue(terms.needed(H(), None))





class TheOptionalBox(unittest.TestCase):
    """Sharing chats for training: asked once, on the terms screen, never required and never ticked for anybody."""
    def setUp(self):
        import config, contribute, teach_store
        self.config, self.C, self.T = config, contribute, teach_store
        self.keep = (config.DB_PATH, teach_store.PATH, config.CONTRIBUTE, os.environ.get("HERMIT_LEGAL_DIR"))
        d = tempfile.mkdtemp(prefix="termsbox-")
        config.DB_PATH, teach_store.PATH, config.CONTRIBUTE = os.path.join(d, "t.db"), os.path.join(d, "teach.db"), True
        os.environ["HERMIT_LEGAL_DIR"] = with_policies()
        self.send, terms.send_copy = terms.send_copy, lambda to, app="hermit": None
        self.tell, contribute._notify = contribute._notify, lambda *a, **k: None

    def tearDown(self):
        terms.send_copy, self.C._notify = self.send, self.tell
        self.config.DB_PATH, self.T.PATH, self.config.CONTRIBUTE = self.keep[:3]
        os.environ.pop("HERMIT_LEGAL_DIR", None)
        if self.keep[3]: os.environ["HERMIT_LEGAL_DIR"] = self.keep[3]

    def installs(self):
        with self.C._db() as c: return [dict(r) for r in c.execute("SELECT product FROM contrib_installs")]

    def shown(self, app="hermit", **kw):
        return terms.state(H(), "a@example.test", app, training=True, **kw)

    def test_it_is_offered_apart_from_the_three_and_only_where_it_can_be_used(self):
        out = self.shown()
        self.assertEqual((len(out["boxes"]), out["training"]["text"], out["training"]["url"]),
                         (3, "I agree to share chats I choose, to help improve Felixa.", "legal/training"))
        self.assertEqual(self.shown("phantom")["training"]["url"], "legal/training-phantom")
        self.assertNotIn("training", terms.state(H(), "a@example.test", "hermit"))                  # Master, or a plan without sharing
        self.config.CONTRIBUTE = False
        self.assertNotIn("training", self.shown())

    def answers(self):
        return [r["action"] for r in terms.history("user:a@example.test") if r["doc"] == "felixa-training"]

    def test_left_unticked_the_no_is_recorded_and_the_app_opens(self):
        status, out, _ = terms.accept(H(), {"boxes": ALL, "training": ""}, "a@example.test", training=True)
        self.assertEqual((status, out, self.installs()), (200, {"ok": True}, []))
        self.assertEqual(self.answers(), ["declined"])
        self.assertFalse(terms.needed(H(), "a@example.test"))

    def test_an_empty_box_on_an_install_that_already_shares_records_no_refusal(self):
        terms.accept(H(), {"boxes": ALL, "training": "", "sharing": True}, "a@example.test", training=True)
        self.assertEqual(self.answers(), [])

    def test_a_tick_makes_the_install_that_may_share(self):
        hash_ = self.shown("phantom")["training"]["hash"]
        status, out, _ = terms.accept(H(), {"boxes": ALL, "training": hash_}, "a@example.test", app="phantom", training=True)
        self.assertEqual(status, 200)
        self.assertEqual(self.installs(), [{"product": "phantom"}])
        self.assertEqual(self.answers(), ["agreed"])
        self.assertTrue(out["training"]["token"] and out["training"]["install_id"].startswith("INS-"))

    def test_the_tick_does_not_replace_any_of_the_three(self):
        hash_ = self.shown()["training"]["hash"]
        status, _, _ = terms.accept(H(), {"boxes": {**ALL, "terms": False}, "training": hash_}, "a@example.test", training=True)
        self.assertEqual((status, self.installs()), (400, []))

    def test_other_sharing_terms_than_the_ones_shown_record_nothing(self):
        status, _, _ = terms.accept(H(), {"boxes": ALL, "training": "0" * 64}, "a@example.test", training=True)
        self.assertEqual((status, self.installs(), terms.history("user:a@example.test")), (409, [], []))

    def test_the_box_has_a_page_to_read(self):
        for product, name in (("hermit", b"Help improve Hermit"), ("phantom", b"Help improve Felixa Phantom")):
            body = terms.training_page(product)
            self.assertIn(b"<h1>" + name, body); self.assertIn(b"<li>", body)


class TheDoor(unittest.TestCase):
    """The running server: Hermit's own address and Master."""
    HOST = "app.test"

    @classmethod
    def setUpClass(cls):
        import auth, config, gateway, server, store
        from http.server import ThreadingHTTPServer
        cls.config, cls.db, cls.store, cls.auth, cls.gateway = config, config.DB_PATH, store, auth, gateway
        config.DB_PATH = os.path.join(tempfile.mkdtemp(prefix="termsdoor-"), "t.db")
        cls.env = {k: os.environ.get(k) for k in ("HERMIT_APP_HOST", "HERMIT_LEGAL_DIR")}
        os.environ["HERMIT_APP_HOST"] = cls.HOST
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), server.H); threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close(); cls.config.DB_PATH = cls.db
        for k, v in cls.env.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v

    def setUp(self):
        import licensing
        os.environ["HERMIT_LEGAL_DIR"] = with_policies()
        self.sent = []; self.send = terms.send_copy; terms.send_copy = lambda to, app="hermit": self.sent.append(to)
        self.auth._fails.clear(); self.gateway._FAILS.clear(); licensing._HITS.clear()
        self.org = self.store.create_org("Terms Co " + os.urandom(3).hex(), "US", "Team", "Active")
        self.code = self.store.app_code(self.org)

    def tearDown(self): terms.send_copy = self.send

    def call(self, method, path, body=None, cookie="", host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=10)
        h = {"Host": host or self.HOST}
        if cookie: h["Cookie"] = cookie
        if body is not None: h["Content-Type"] = "application/json"
        c.request(method, path, json.dumps(body) if body is not None else None, h)
        r = c.getresponse(); data = r.read()
        heads = r.getheaders(); c.close()
        try: data = json.loads(data)
        except ValueError: pass
        return r.status, data, {k.lower(): v for k, v in heads}, "; ".join(v.split(";")[0] for k, v in heads if k.lower() == "set-cookie" and v.split("=")[1][:1] not in ("", ";"))

    def signin(self):
        status, _, _, cookie = self.call("POST", "/api/gate/login", {"code": self.code})
        self.assertEqual(status, 200)
        return cookie

    def test_hermit_holds_a_person_at_the_accept_screen_until_they_accept(self):
        cookie = self.signin()
        for path in ("/", "/index.html"):
            status, _, head, _ = self.call("GET", path, cookie=cookie)
            self.assertEqual((status, head["location"]), (302, "terms-accept.html"), path)
        for method, path in (("GET", "/api/gate/plan"), ("GET", "/api/gate/recordings"), ("POST", "/api/upload")):
            status, data, _, _ = self.call(method, path, {} if method == "POST" else None, cookie=cookie)
            self.assertEqual((status, data["code"]), (403, "terms_required"), path)
        for path in ("/terms-accept.html", "/terms-accept.js", "/legal.css", "/legal/terms"):
            self.assertEqual(self.call("GET", path, cookie=cookie)[0], 200, path)
        status, data, _, _ = self.call("GET", "/api/terms", cookie=cookie)
        self.assertEqual((status, data["needed"], data["email"], len(data["boxes"]), data["logout"]), (200, True, "", 3, "api/gate/logout"))
        status, _, _, more = self.call("POST", "/api/terms", {"boxes": ALL, "email": "c@example.test"}, cookie=cookie)
        self.assertEqual((status, self.sent), (200, ["c@example.test"]))
        cookie = cookie + "; " + more
        self.assertEqual(self.call("GET", "/api/gate/plan", cookie=cookie)[0], 200)
        self.assertEqual(self.call("GET", "/api/terms", cookie=cookie)[1], {"needed": False})

    def test_hermit_is_as_before_while_a_policy_is_missing(self):
        os.environ["HERMIT_LEGAL_DIR"] = agreement_only()
        cookie = self.signin()
        self.assertEqual(self.call("GET", "/api/gate/plan", cookie=cookie)[0], 200)
        self.assertEqual(self.call("GET", "/api/terms", cookie=cookie)[1], {"needed": False})
        self.assertEqual(self.call("GET", "/legal/terms")[0], 200)                    # the agreement itself is readable
        self.assertEqual(self.call("GET", "/legal/privacy-policy")[0], 404)

    def test_the_app_learns_where_to_share_only_when_the_plan_allows(self):
        cookie = self.signin()
        status, _, _, more = self.call("POST", "/api/terms", {"boxes": ALL, "email": "s@example.test"}, cookie=cookie)
        cookie = cookie + "; " + more
        with mock.patch.object(self.config, "CONTRIBUTE", True), mock.patch.object(self.config, "PUBLIC_URL", "https://example.test/master"):
            self.assertEqual(self.call("GET", "/api/gate/sharing", cookie=cookie)[1], {"master_url": "https://example.test/master"})
            with mock.patch.object(self.gateway, "_plan", lambda org: {"features": {"teach": False}}):
                self.assertEqual(self.call("GET", "/api/gate/sharing", cookie=cookie)[1], {"master_url": None})
            with mock.patch.object(self.gateway, "_plan", lambda org: {"brand": "vip", "features": {}}):
                self.assertEqual(self.call("GET", "/api/gate/sharing", cookie=cookie)[1], {"master_url": "https://example.test/master"})
        with mock.patch.object(self.config, "CONTRIBUTE", False):
            self.assertEqual(self.call("GET", "/api/gate/sharing", cookie=cookie)[1], {"master_url": None})

    def test_each_member_is_asked_once_and_not_again_on_another_device(self):
        for who in ("new1@example.test", "new2@example.test"):                                # two people an admin added, one after the other
            self.assertTrue(terms.needed(H(), who), who)
            status, _, _ = terms.accept(H(), {"boxes": ALL}, who, self.org)
            self.assertEqual(status, 200)
            self.assertFalse(terms.needed(H(), who), who)                                     # a second device: no cookie, same person

    def test_master_holds_an_account_until_it_accepts(self):
        email = "m" + os.urandom(3).hex() + "@example.test"
        self.store.put_owner(email, self.auth.hash_password("correct horse battery"), self.auth.new_totp_secret())
        t = self.auth.new_token(); self.store.add_session(self.auth.token_hash(t), email, 1); cookie = "hermit_session=" + t
        host = "master.test"
        status, _, head, _ = self.call("GET", "/", cookie=cookie, host=host)
        self.assertEqual((status, head["location"]), (302, "terms-accept.html"))
        self.assertEqual(self.call("GET", "/teach.html", cookie=cookie, host=host)[2]["location"], "terms-accept.html?next=teach.html")
        self.assertEqual(self.call("GET", "/api/me", cookie=cookie, host=host)[0], 403)
        self.assertEqual(self.call("POST", "/api/orgs", {"name": "x"}, cookie=cookie, host=host)[0], 403)
        self.assertEqual(self.call("GET", "/api/terms", cookie=cookie, host=host)[1]["email"], email)
        self.assertEqual(self.call("POST", "/api/terms", {"boxes": ALL}, cookie=cookie, host=host)[0], 200)
        self.assertEqual(self.sent, [email])
        self.assertEqual(self.call("GET", "/api/me", cookie=cookie, host=host)[0], 200)
        self.assertEqual(self.call("GET", "/", cookie=cookie, host=host)[0], 200)

    def test_a_licensed_device_is_asked_through_its_own_licence(self):
        import licensing
        token = "t" * 40
        with licensing._db(immediate=True) as c:
            org = licensing._new_org(c, "Device Co " + os.urandom(3).hex(), "US", "Main", "d@example.test", "Dee", product="phantom")
            c.execute("INSERT INTO lic_installs(token_hash, org_id, label, created, last_seen) VALUES(?,?,?,?,?)", (licensing._thash(token), org, "phone", licensing._now(), licensing._now()))
        head = {"Host": "master.test", "Authorization": "Bearer " + token}

        def ask(method, path, body=None):
            c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=10)
            c.request(method, path, json.dumps(body) if body is not None else None, {**head, **({"Content-Type": "application/json"} if body is not None else {})})
            r = c.getresponse(); data = json.loads(r.read()); c.close()
            return r.status, data
        with mock.patch.object(self.config, "LICENSE", True):
            self.assertIs(ask("GET", "/api/license/status")[1]["terms"], True)
            status, data = ask("GET", "/api/license/terms")
            self.assertEqual((status, data["needed"], data["email"]), (200, True, ""))
            self.assertTrue(all(b["url"].startswith(self.config.PUBLIC_URL + "/legal/") for b in data["boxes"]))
            self.assertEqual(ask("POST", "/api/license/terms", {"boxes": ALL})[0], 400)          # no address yet
            self.assertEqual(ask("POST", "/api/license/terms", {"boxes": ALL, "email": "dee@example.test"})[0], 200)
            self.assertIs(ask("GET", "/api/license/status")[1]["terms"], False)
            self.assertEqual(self.sent, ["dee@example.test"])

    def test_nobody_signed_in_is_asked_to_accept(self):
        for host in (self.HOST, "master.test"):
            self.assertEqual(self.call("GET", "/api/terms", host=host)[0], 401, host)
            self.assertEqual(self.call("GET", "/legal/terms", host=host)[0], 200, host)

    def test_the_website_has_short_addresses_for_the_documents(self):
        import importlib.util, pathlib
        from http.server import ThreadingHTTPServer
        spec = importlib.util.spec_from_file_location("site_serve_terms", pathlib.Path(ROOT).parent / "site" / "web" / "serve.py")
        serve = importlib.util.module_from_spec(spec); spec.loader.exec_module(serve)
        site = ThreadingHTTPServer(("127.0.0.1", 0), serve.H); threading.Thread(target=site.serve_forever, daemon=True).start()
        self.addCleanup(site.server_close); self.addCleanup(site.shutdown)
        for p in (mock.patch.object(serve, "UPSTREAM", f"http://127.0.0.1:{self.srv.server_address[1]}"), mock.patch.object(serve, "SECRET", "test-only-secret-1234"),
                  mock.patch.object(serve.H, "log_message", lambda *a: None)):
            p.start(); self.addCleanup(p.stop)
        for path, status in (("/terms", 200), ("/terms/1.0", 200), ("/terms/9.9", 404), ("/privacy-policy", 200), ("/acceptable-use", 200), ("/legal/terms", 200), ("/legal.css", 200)):
            c = http.client.HTTPConnection("127.0.0.1", site.server_address[1], timeout=10); c.request("GET", path); r = c.getresponse(); body = r.read(); c.close()
            self.assertEqual(r.status, status, path)
            if path == "/terms": self.assertIn(b"Felixa Software Licence and Terms of Service", body)


if __name__ == "__main__": unittest.main()
