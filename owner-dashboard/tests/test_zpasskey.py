import hashlib, json, os, struct, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import passkey as P
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes

RP, ORIGIN = "master.example.com", "https://master.example.com"

def cb(v):                                              # the smallest CBOR writer the test needs
    if isinstance(v, bool): return b"\xf5" if v else b"\xf4"
    if isinstance(v, int):
        if v >= 0: return _h(0, v)
        return _h(1, -1 - v)
    if isinstance(v, bytes): return _h(2, len(v)) + v
    if isinstance(v, str): return _h(3, len(v.encode())) + v.encode()
    if isinstance(v, dict): return _h(5, len(v)) + b"".join(cb(k) + cb(x) for k, x in v.items())
    raise TypeError
def _h(mt, n):
    if n < 24: return bytes([mt << 5 | n])
    if n < 256: return bytes([mt << 5 | 24, n])
    return bytes([mt << 5 | 25]) + struct.pack(">H", n)

class Device:
    def __init__(self): self.key = ec.generate_private_key(ec.SECP256R1()); self.cid = os.urandom(16); self.count = 0
    def cose(self):
        n = self.key.public_key().public_numbers(); return cb({1: 2, 3: -7, -1: 1, -2: n.x.to_bytes(32, "big"), -3: n.y.to_bytes(32, "big")})
    def make(self, challenge, flags=0x45, origin=ORIGIN, rp=RP):
        cj = json.dumps({"type": "webauthn.create", "challenge": P.b64u(challenge), "origin": origin}).encode()
        ad = hashlib.sha256(rp.encode()).digest() + bytes([flags]) + struct.pack(">I", 0) + bytes(16) + struct.pack(">H", len(self.cid)) + self.cid + self.cose()
        return cj, cb({"fmt": "none", "attStmt": {}, "authData": ad})
    def sign(self, challenge, flags=0x05, origin=ORIGIN, rp=RP, count=None, kind="webauthn.get"):
        self.count = self.count + 1 if count is None else count
        cj = json.dumps({"type": kind, "challenge": P.b64u(challenge), "origin": origin}).encode()
        ad = hashlib.sha256(rp.encode()).digest() + bytes([flags]) + struct.pack(">I", self.count)
        return cj, ad, self.key.sign(ad + hashlib.sha256(cj).digest(), ec.ECDSA(hashes.SHA256()))

class Passkeys(unittest.TestCase):
    def setUp(self):
        self.d = Device(); self.ch = os.urandom(32)
        cj, att = self.d.make(self.ch)
        self.cid, self.pub, self.n = P.verify_registration(RP, ORIGIN, self.ch, cj, att)

    def test_a_good_registration_and_sign_in(self):
        self.assertEqual(self.cid, self.d.cid)
        ch = os.urandom(32); cj, ad, sig = self.d.sign(ch)
        self.assertEqual(P.verify_assertion(RP, ORIGIN, ch, self.pub, 0, cj, ad, sig), 1)

    def test_refused_cases(self):
        ch = os.urandom(32)
        cj, ad, sig = self.d.sign(ch)
        def bad(**k): self.assertRaises(P.Bad, P.verify_assertion, RP, k.get("origin", ORIGIN), k.get("ch", ch), k.get("pub", self.pub), k.get("count", 0), k.get("cj", cj), k.get("ad", ad), k.get("sig", sig))
        bad(ch=os.urandom(32))                                                            # another challenge
        bad(origin="https://evil.example.com")                                            # another page
        bad(sig=sig[:-2] + b"\x00\x00")                                                   # a bad signature
        cj2, ad2, sig2 = self.d.sign(ch, flags=0x01)                                      # face or finger not checked
        with self.assertRaises(P.Bad): P.verify_assertion(RP, ORIGIN, ch, self.pub, 0, cj2, ad2, sig2)
        cj3, ad3, sig3 = self.d.sign(ch, rp="other.example.com")                          # made for another address
        with self.assertRaises(P.Bad): P.verify_assertion(RP, ORIGIN, ch, self.pub, 0, cj3, ad3, sig3)
        cj4, ad4, sig4 = self.d.sign(ch, kind="webauthn.create")                          # the wrong kind of ceremony
        with self.assertRaises(P.Bad): P.verify_assertion(RP, ORIGIN, ch, self.pub, 0, cj4, ad4, sig4)
        other = Device(); cj5, ad5, sig5 = other.sign(ch)                                 # another device's key
        with self.assertRaises(P.Bad): P.verify_assertion(RP, ORIGIN, ch, self.pub, 0, cj5, ad5, sig5)

    def test_a_copied_key_is_noticed(self):
        ch = os.urandom(32); cj, ad, sig = self.d.sign(ch, count=5)
        self.assertEqual(P.verify_assertion(RP, ORIGIN, ch, self.pub, 4, cj, ad, sig), 5)
        cj, ad, sig = self.d.sign(ch, count=5)                                            # the same count again
        with self.assertRaises(P.Bad): P.verify_assertion(RP, ORIGIN, ch, self.pub, 5, cj, ad, sig)

    def test_registration_needs_a_checked_user_and_the_right_page(self):
        ch = os.urandom(32)
        with self.assertRaises(P.Bad): P.verify_registration(RP, ORIGIN, ch, *self.d.make(ch, flags=0x41))      # no user verification
        with self.assertRaises(P.Bad): P.verify_registration(RP, ORIGIN, ch, *self.d.make(ch, origin="https://x.example.com"))
        with self.assertRaises(P.Bad): P.verify_registration(RP, ORIGIN, ch, *self.d.make(ch, rp="x.example.com"))

    def test_challenges_are_single_use(self):
        t, ch = P.new_challenge("login"); self.assertEqual(P.take_challenge(t, "login")[0], ch)
        with self.assertRaises(P.Bad): P.take_challenge(t, "login")
        t2, _ = P.new_challenge("register", "a@b.c")
        with self.assertRaises(P.Bad): P.take_challenge(t2, "login")                      # a registration challenge cannot sign anyone in

    def test_bad_cbor_is_refused_not_crashed(self):
        for junk in (b"", b"\xff", b"\xa1", b"\xbf\x00", b"\x5f"): 
            with self.assertRaises(P.Bad): P.cbor(junk)

if __name__ == "__main__": unittest.main()
