import json, os, sys, tempfile, unittest
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import auth, gateway, store

class Stub:
    command = "POST"
    def __init__(self): self.headers = {}; self.out = None
    def _json(self, code, obj, headers=()): self.out = (code, obj, dict(headers or []))
    def _send(self, code, body, ctype, headers=None): self.out = (code, json.loads(body or b"{}"), dict(headers or []))

class OwnerAtTheHermitPage(unittest.TestCase):
    def test_an_owner_signs_in_with_their_account_into_the_master_organization(self):
        store.put_owner("boss@example.com", auth.hash_password("pw-long-enough-1"), "x", is_owner=True)
        other = store.create_org("Zeta Co", status="Active"); master = store.create_org("Master", status="Active")
        h = Stub(); gateway.finish_member(h, "boss@example.com")
        self.assertEqual(h.out[0], 200); self.assertEqual(h.out[1]["organization"], "Master")
        self.assertIn("hg_session=", str(h.out[2]))

    def test_a_plain_account_without_an_organization_is_still_refused(self):
        store.put_owner("nobody@example.com", auth.hash_password("pw-long-enough-1"), "x", is_owner=False)
        h = Stub(); gateway.finish_member(h, "nobody@example.com"); self.assertEqual(h.out[0], 403)

if __name__ == "__main__": unittest.main()
