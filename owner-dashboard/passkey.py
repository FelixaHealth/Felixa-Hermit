"""Sign in with a passkey: Face ID, Touch ID, Windows Hello or a security key (WebAuthn). The browser asks the device to check the person's face or finger; the device
signs a one-time challenge. Hermit stores only the public key. No picture of a face ever leaves the device.
Needs the `cryptography` package (it is in the Railway image); without it the feature switches itself off."""
import base64, hashlib, json, os, secrets, struct, threading, time

try:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
    OK = True
except Exception:                                        # no library: no passkeys, the password and code sign-in is unchanged
    OK = False

class Bad(Exception): pass

def rp_for(host, domain=""):
    """The passkey's address. With a shared parent domain (felixahealth.com) one passkey works on Master and on the Hermit page; without it, the page's own host."""
    host = (host or "").split(":")[0].lower(); domain = (domain or "").strip().lower().lstrip(".")
    return domain if domain and (host == domain or host.endswith("." + domain)) else host

def b64u(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()
def unb64u(s):
    try: return base64.urlsafe_b64decode(str(s) + "=" * (-len(str(s)) % 4))
    except Exception: raise Bad("bad encoding")

# ---- a small CBOR reader: enough for the attestation object and the public key
def cbor(data, i=0, depth=0):
    if depth > 8 or i >= len(data): raise Bad("bad cbor")
    ib = data[i]; mt, ai = ib >> 5, ib & 31; i += 1
    if ai < 24: n = ai
    elif ai in (24, 25, 26, 27):
        w = {24: 1, 25: 2, 26: 4, 27: 8}[ai]
        if i + w > len(data): raise Bad("bad cbor")
        n = int.from_bytes(data[i:i + w], "big"); i += w
    else: raise Bad("unsupported cbor")
    if mt == 0: return n, i
    if mt == 1: return -1 - n, i
    if mt in (2, 3):
        if n > 1 << 20 or i + n > len(data): raise Bad("bad cbor")
        v = bytes(data[i:i + n]); return (v if mt == 2 else v.decode("utf-8", "replace")), i + n
    if mt == 4:
        if n > 64: raise Bad("bad cbor")
        out = []
        for _ in range(n): v, i = cbor(data, i, depth + 1); out.append(v)
        return out, i
    if mt == 5:
        if n > 64: raise Bad("bad cbor")
        out = {}
        for _ in range(n):
            k, i = cbor(data, i, depth + 1); v, i = cbor(data, i, depth + 1); out[k] = v
        return out, i
    if mt == 7 and ai in (20, 21, 22): return {20: False, 21: True, 22: None}[ai], i
    raise Bad("unsupported cbor")

# ---- one-time challenges, kept in memory for 5 minutes
_LOCK = threading.Lock(); _CH = {}
def new_challenge(purpose, email=None):
    t = secrets.token_urlsafe(18); ch = secrets.token_bytes(32); now = time.time()
    with _LOCK:
        for k in [k for k, v in _CH.items() if v[3] < now]: _CH.pop(k, None)
        if len(_CH) > 2000: _CH.clear()
        _CH[t] = (ch, purpose, email, now + 300)
    return t, ch

def take_challenge(ticket, purpose, keep=False):
    """Uses a ticket up. With keep=True it is only looked at, so a person who cancels the Face ID box can press the button again until the 5 minutes are over."""
    with _LOCK: v = (_CH.get if keep else _CH.pop)(str(ticket or ""), None)
    if not v or v[3] < time.time() or v[1] != purpose: raise Bad("The sign-in took too long. Try again.")
    return v[0], v[2]

def _client(client_json, kind, challenge, origin):
    try: c = json.loads(client_json)
    except Exception: raise Bad("bad client data")
    if c.get("type") != kind or c.get("challenge") != b64u(challenge) or c.get("origin") != origin or c.get("crossOrigin") is True: raise Bad("The sign-in did not match this page.")

def _authdata(ad, rp_id, need_at):
    if len(ad) < 37 or ad[:32] != hashlib.sha256(rp_id.encode()).digest(): raise Bad("The sign-in is for another address.")
    flags = ad[32]
    if not flags & 0x01 or not flags & 0x04: raise Bad("Your face or finger was not checked.")          # user present and user verified
    if need_at and not flags & 0x40: raise Bad("No key was made.")
    return flags, struct.unpack(">I", ad[33:37])[0]

def verify_registration(rp_id, origin, challenge, client_json, attestation_object):
    """Returns (credential id, stored public key as a dict, sign count)."""
    if not OK: raise Bad("Passkeys are not available on this server.")
    _client(client_json, "webauthn.create", challenge, origin)
    att, _ = cbor(attestation_object)
    ad = att.get("authData") if isinstance(att, dict) else None
    if not isinstance(ad, (bytes, bytearray)): raise Bad("bad attestation")
    ad = bytes(ad); _, count = _authdata(ad, rp_id, True)
    cl = int.from_bytes(ad[53:55], "big"); cid = ad[55:55 + cl]
    cose, _ = cbor(ad, 55 + cl)
    if not isinstance(cose, dict): raise Bad("bad key")
    alg = cose.get(3)
    if alg == -7 and cose.get(1) == 2 and cose.get(-1) == 1:
        pub = {"alg": -7, "x": b64u(cose[-2]), "y": b64u(cose[-3])}
    elif alg == -257 and cose.get(1) == 3:
        pub = {"alg": -257, "n": b64u(cose[-1]), "e": b64u(cose[-2])}
    else: raise Bad("This kind of key is not supported.")
    _public(pub)                                         # fails now if the numbers are not a real key
    return cid, pub, count

def _public(pub):
    if pub["alg"] == -7: return ec.EllipticCurvePublicNumbers(int.from_bytes(unb64u(pub["x"]), "big"), int.from_bytes(unb64u(pub["y"]), "big"), ec.SECP256R1()).public_key()
    return rsa.RSAPublicNumbers(int.from_bytes(unb64u(pub["e"]), "big"), int.from_bytes(unb64u(pub["n"]), "big")).public_key()

def verify_assertion(rp_id, origin, challenge, pub, stored_count, client_json, authenticator_data, signature):
    """Returns the new sign count. Raises Bad when anything is off."""
    if not OK: raise Bad("Passkeys are not available on this server.")
    _client(client_json, "webauthn.get", challenge, origin)
    _, count = _authdata(authenticator_data, rp_id, False)
    if (stored_count or count) and count <= stored_count: raise Bad("This key looks copied. Sign in with your password.")
    signed = authenticator_data + hashlib.sha256(client_json).digest()
    try:
        k = _public(pub)
        if pub["alg"] == -7: k.verify(signature, signed, ec.ECDSA(hashes.SHA256()))
        else: k.verify(signature, signed, padding.PKCS1v15(), hashes.SHA256())
    except Exception: raise Bad("The sign-in did not check out.")
    return count
