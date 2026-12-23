"""A device that already holds a licence signs in to the web app with it. A pretend engine; a locked, revoked or paused licence gets nothing."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_hermit_gateway import T as Gate, HOST
import licensing as L, store


class Licence(Gate):
    def setUp(self):
        super().setUp()
        self.was = L.config.LICENSE; L.config.LICENSE = True

    def tearDown(self):
        L.config.LICENSE = self.was
        super().tearDown()

    def test_off_when_licences_are_off(self):
        L.config.LICENSE = False
        self.assertEqual(self.call("POST", "/api/gate/licence")[0], 404)

    def device(self, name, label="signup", status="Active"):
        oid, _ = self.org(name, status); store.add_workplace(oid, "Main")
        with L._db() as c:
            L.ensure_license(oid, c); c.execute("UPDATE licenses SET paid_until=9999999999 WHERE org_id=?", (oid,))
            token = L._new_token(c, oid, label)
        return oid, {"Authorization": "Bearer " + token}

    def test_a_working_licence_signs_in_for_a_short_time(self):
        oid, a = self.device("Licensed Co")
        s, d, h = self.call("POST", "/api/gate/licence", headers=a); self.assertEqual((s, d["organization"]), (200, "Licensed Co"), d)
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", self.port); c.request("POST", "/api/gate/licence", headers={"Host": HOST, **a}); r = c.getresponse(); r.read()
        cookie = next(v for k, v in r.getheaders() if k.lower() == "set-cookie" and v.startswith("hg_session=") and "Max-Age=0" not in v)
        self.assertIn("Max-Age=43200", cookie)
        self.assertEqual(self.call("GET", "/api/options", headers={"Cookie": cookie.split(";")[0]})[0], 200)

    def test_nothing_for_a_wrong_revoked_locked_or_paused_licence(self):
        self.assertEqual(self.call("POST", "/api/gate/licence", headers={"Authorization": "Bearer " + "x" * 40})[0], 401)
        self.assertEqual(self.call("POST", "/api/gate/licence")[0], 401)
        oid, a = self.device("Revoked Co")
        with L._db() as c: c.execute("UPDATE lic_installs SET revoked_at=1 WHERE org_id=?", (oid,))
        self.assertEqual(self.call("POST", "/api/gate/licence", headers=a)[0], 401)
        oid, a = self.device("Locked Co")
        with L._db() as c: c.execute("UPDATE licenses SET suspended=1 WHERE org_id=?", (oid,))
        self.assertEqual(self.call("POST", "/api/gate/licence", headers=a)[0], 403)
        oid, a = self.device("Paused Co"); store.set_org_limits(oid, status="Paused")
        with L._db() as c: c.execute("UPDATE licenses SET paid_until=NULL, trial_ends=1 WHERE org_id=?", (oid,))
        self.assertEqual(self.call("POST", "/api/gate/licence", headers=a)[0], 403)

    def test_logout_marks_the_device_so_it_does_not_sign_itself_in_again(self):
        _, a = self.device("Out Co")
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", self.port); c.request("POST", "/api/gate/logout", headers={"Host": HOST}); r = c.getresponse(); r.read()
        self.assertTrue([v for k, v in r.getheaders() if k.lower() == "set-cookie" and v.startswith("hg_out=1") and "HttpOnly" not in v])


for _n in [n for n in dir(Gate) if n.startswith("test_")]: setattr(Licence, _n, None)      # the gateway's own tests run in their own module
del Gate

if __name__ == "__main__":
    unittest.main()
