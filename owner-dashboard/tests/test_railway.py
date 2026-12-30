"""Running on a host with a proxy and no terminal (Railway): the visitor's address and the first owner."""
import os, sys, tempfile, unittest
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp()); os.environ.setdefault("HERMIT_PORT", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import auth, config, store, server


class Fake:
    def __init__(s, peer, **h): s.client_address = (peer, 1); s.headers = h


class T(unittest.TestCase):
    def setUp(self): self._old = {k: os.environ.get(k) for k in ("HERMIT_TRUST_PROXY", "HERMIT_OWNER_EMAIL", "HERMIT_OWNER_PASSWORD")}
    def tearDown(self):
        for k, v in self._old.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v

    def test_the_visitor_address_behind_a_hosting_proxy(self):
        os.environ["HERMIT_TRUST_PROXY"] = "1"
        ip = lambda **h: server.H.client_ip(Fake("10.1.2.3", **h))
        self.assertEqual(ip(**{"X-Real-Ip": "203.0.113.9", "X-Forwarded-For": "198.51.100.1, 203.0.113.9"}), "203.0.113.9")
        self.assertEqual(ip(**{"X-Forwarded-For": "6.6.6.6, 203.0.113.9"}), "203.0.113.9")         # a visitor cannot put its own address in front: the right-most entry is the proxy's
        self.assertEqual(ip(**{"X-Real-Ip": "not an address", "X-Forwarded-For": "also bad"}), "10.1.2.3")
        os.environ.pop("HERMIT_TRUST_PROXY")
        self.assertEqual(server.H.client_ip(Fake("10.1.2.3", **{"X-Real-Ip": "203.0.113.9"})), "10.1.2.3")   # without the switch a stranger's header is ignored

    def test_the_first_owner_is_made_once_from_two_variables(self):
        self.assertFalse(server.bootstrap_owner())                                                # nothing set: nothing happens
        os.environ["HERMIT_OWNER_EMAIL"] = "boot-owner@example.com"; os.environ["HERMIT_OWNER_PASSWORD"] = "short"
        self.assertFalse(server.bootstrap_owner()); self.assertIsNone(store.get_owner("boot-owner@example.com"))      # a short password is refused
        os.environ["HERMIT_OWNER_PASSWORD"] = "correct horse battery 1"
        self.assertTrue(server.bootstrap_owner())
        u = store.get_owner("boot-owner@example.com"); self.assertTrue(u["is_owner"]); self.assertTrue(u["totp_secret"])   # an owner with an authenticator key
        self.assertTrue(auth.check_password("correct horse battery 1", u["pw_hash"]))
        self.assertFalse(server.bootstrap_owner())                                                # a second start changes nothing
        os.environ["HERMIT_OWNER_EMAIL"] = "not-an-email"; self.assertFalse(server.bootstrap_owner())
        self.assertTrue(any(a["action"] == "owner.create" for a in store.audit_log(50)))


if __name__ == "__main__": unittest.main()
