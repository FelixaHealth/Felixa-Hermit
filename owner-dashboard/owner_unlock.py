"""Owner proof for the Hermit app (docs/OWNER_ENGINE_AND_DANGER_API.md).

The Engine section of the app's Settings is for the Felixa owner only. The app cannot see the owner's dashboard session (another origin), so the owner hands it a short-lived token:
the app opens <master>/unlock.html#from-app, the owner presses Allow on that page, the page asks POST /api/owner/unlock (owner session, same origin) and posts the token back to the app's origin.
The app keeps the token in memory only and asks GET /api/owner/verify before it shows the chooser and before it saves a change.

The token is HMAC-signed with the Master secret (nothing is stored on the Master, nothing is written to a log) and lives 30 minutes. It carries the scope `engine`, the origin it was made for and the owner's e-mail;
verify also checks that this person is still an owner. Every refusal gives the same answer, so nothing can be learned from it.
"""
import base64, hashlib, hmac, json, secrets, time

import config, store

SCOPE = "engine"
LIFETIME = 30 * 60                 # seconds
VERIFY_PER_HOUR = 240              # per address
_DOMAIN = b"hermit-owner-unlock|"


def origins() -> set:
    """The app addresses allowed to ask and to verify: the same ones the other app routes allow (HERMIT_APP_ORIGINS and HERMIT_CONTRIB_ORIGINS)."""
    return set(config.APP_ORIGINS) | set(config.CONTRIB_ORIGINS)


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _sig(body: str) -> str:
    return hmac.new(config.SECRET.encode(), _DOMAIN + body.encode(), hashlib.sha256).hexdigest()


def make_token(email: str, origin: str, now: int | None = None) -> tuple[str, int]:
    now = int(time.time()) if now is None else now
    exp = now + LIFETIME
    body = _b64(json.dumps({"v": 1, "s": SCOPE, "e": exp, "o": origin, "u": email, "n": secrets.token_hex(6)}, separators=(",", ":")).encode())
    return body + "." + _sig(body), exp


def read_token(token: str, origin: str | None = None, now: int | None = None):
    """The expiry time of a good token, else None. Constant-time compare of the signature; a request that sends an Origin must be the one the token was made for."""
    now = int(time.time()) if now is None else now
    try:
        body, sig = token.split(".", 1)
        if not 20 <= len(token) <= 600 or not hmac.compare_digest(sig, _sig(body)):
            return None
        d = json.loads(_unb64(body))
        if d.get("v") != 1 or d.get("s") != SCOPE or not isinstance(d.get("e"), int) or d["e"] <= now:
            return None
        if origin and origin.rstrip("/") != d.get("o"):
            return None
        u = store.get_owner(str(d.get("u") or ""))
        if not u or not u["is_owner"]:
            return None                                  # the person is not an owner any more
        return d["e"]
    except (ValueError, TypeError, KeyError, UnicodeError, json.JSONDecodeError):
        return None


# ---- http
def _cors(h) -> list:
    hdr = [("Vary", "Origin")]
    o = (h.headers.get("Origin") or "").rstrip("/")
    if o and o in origins():
        hdr += [("Access-Control-Allow-Origin", o), ("Access-Control-Allow-Methods", "GET, OPTIONS"), ("Access-Control-Allow-Headers", "Authorization"), ("Access-Control-Max-Age", "600")]
    return hdr


def options(h) -> None:
    o = h.headers.get("Origin")
    if o is not None and o.rstrip("/") not in origins():
        return h._json(403, {"error": "This address is not allowed"}, headers=_cors(h))
    h._send(204, b"", headers=_cors(h))


def verify(h) -> None:
    """GET /api/owner/verify with Authorization: Bearer <token>. 200 {owner, expires} or 401 {error: Not allowed}, the same for every kind of refusal."""
    import licensing as L
    o = h.headers.get("Origin")
    if o is not None and o.rstrip("/") not in origins():
        return h._json(403, {"error": "This address is not allowed"}, headers=_cors(h))
    if L._too_many(h, "owner-verify", VERIFY_PER_HOUR):
        return h._json(429, {"error": "Too many tries. Try again later."}, headers=_cors(h))
    a = h.headers.get("Authorization") or ""
    exp = read_token(a[7:].strip(), o) if a.startswith("Bearer ") else None
    if exp is None:
        return h._json(401, {"error": "Not allowed"}, headers=_cors(h))
    h._json(200, {"owner": True, "expires": exp}, headers=_cors(h))


def unlock_info(h) -> None:
    """GET /api/owner/unlock: the app addresses the unlock page may answer (owner session only). The page checks the asking window against this list."""
    who = h._who()
    if not who:
        return h._err(401, "Not signed in")
    if not who[1]:
        return h._err(404, "Not found")
    h._json(200, {"app_origins": sorted(origins()), "lifetime_s": LIFETIME})


def unlock(h) -> None:
    """POST /api/owner/unlock {origin}: the signed-in owner (same origin, the server already applied the same-origin rule) allows one app address for 30 minutes."""
    who = h._who()
    if not who:
        return h._err(401, "Not signed in")
    if not who[1]:
        return h._err(404, "Not found")
    b = h._body(limit=1024)
    o = b.get("origin")
    if not isinstance(o, str) or o.rstrip("/") not in origins():
        return h._err(403, "This address is not allowed")
    o = o.rstrip("/")
    token, exp = make_token(who[0], o)
    store.audit(who[0], "owner.unlock", None, o)               # the address only, never the token
    h._json(200, {"token": token, "expires": exp})
