"""An access code for the app when it is reached from outside this computer (a tunnel, another device on the network).

Off unless PTB_ACCESS_CODE is set (at least 10 characters; a shorter one stops the server at start, in plain words). When it is set:
  - a request that comes straight from this computer (127.0.0.1 or ::1, and with none of the headers that a tunnel or a proxy adds) is the owner's own, and needs nothing;
  - every other request needs the code once: POST /api/login with {"code": "..."} gives a cookie (HttpOnly, SameSite=Strict, Secure behind https) that lasts a year (kept over restarts; a new code signs every device out). Without it a page request goes to /login.html
    and an /api request is answered 401. Only the login page, the style sheets and the pictures are open;
  - 5 wrong codes from one address in 10 minutes lock that address for 10 minutes (429). The code is compared in constant time; the cookie is signed with a key made when the server starts, so every sign-in
    ends when it restarts. Nothing is written to disk and the code is never logged or sent anywhere.
It is a lock for one owner's own devices, not a system of accounts: anyone who knows the code reads everything that the app can read.
"""
from __future__ import annotations

import hashlib, hmac, json, os, secrets, threading, time

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

COOKIE = "ptb_session"
LIFETIME = 365 * 24 * 3600  # one sign-in per device lasts a year, and survives restarts
MIN_LEN = 10
TRIES, WINDOW, LOCK = 5, 600.0, 600.0
OPEN_EXACT = frozenset({"/login.html", "/js/login.js", "/api/login", "/api/access", "/api/logout", "/favicon.ico", "/api/ingest"})          # "/api/ingest": a chat program that pushes messages has no cookie; its own key is its lock (ingest.py)
OPEN_PREFIX = ("/css/", "/assets/")
PROXY_HEADERS = (b"x-forwarded-for", b"forwarded", b"cf-connecting-ip", b"x-forwarded-host", b"x-real-ip", b"cf-ray", b"x-forwarded-proto")
LOOPBACK = ("127.0.0.1", "::1", "localhost")

def _key() -> bytes:
    # made from the access code, so a restart keeps devices signed in and a new code signs them all out
    return hashlib.sha256(b"ptb-session|" + (code() or "").encode()).digest()
_fails: dict[str, list[float]] = {}
_locked: dict[str, float] = {}
_lock = threading.Lock()


def code() -> str | None:
    """The access code that is set, or None (the lock is off). A code that is too short is an error, never a weaker lock."""
    c = os.getenv("PTB_ACCESS_CODE")
    if not c: return None
    if len(c) < MIN_LEN: raise RuntimeError(f"PTB_ACCESS_CODE must be at least {MIN_LEN} characters. Make a longer one, or remove it to keep the app open to this computer only.")
    return c


def _headers(scope) -> dict[bytes, str]:
    return {k.lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}


def is_remote(scope) -> bool:
    """True for anything that did not come straight from this computer."""
    client = scope.get("client"); host = client[0] if client else ""
    if host not in LOOPBACK: return True
    h = _headers(scope)
    return any(k in h for k in PROXY_HEADERS)


def who(scope) -> str:
    h = _headers(scope)
    first = (h.get(b"cf-connecting-ip") or h.get(b"x-forwarded-for") or "").split(",")[0].strip()
    client = scope.get("client")
    return first or (client[0] if client else "?")


def make_token(now: float | None = None) -> str:
    exp = int((now if now is not None else time.time()) + LIFETIME)
    return f"{exp}.{hmac.new(_key(), str(exp).encode(), hashlib.sha256).hexdigest()}"


def valid_token(token: str | None, now: float | None = None) -> bool:
    try:
        exp, sig = (token or "").split(".", 1)
        ok = hmac.compare_digest(sig, hmac.new(_key(), exp.encode(), hashlib.sha256).hexdigest())
        return ok and int(exp) > (now if now is not None else time.time())
    except (ValueError, TypeError): return False


def _cookie_of(scope) -> str | None:
    for part in _headers(scope).get(b"cookie", "").split(";"):
        k, _, v = part.strip().partition("=")
        if k == COOKIE: return v
    return None


def authed(scope) -> bool:
    return (not is_remote(scope)) or valid_token(_cookie_of(scope))


def _blocked(ip: str, now: float) -> bool:
    with _lock:
        if _locked.get(ip, 0) > now: return True
        _locked.pop(ip, None); return False


def _fail(ip: str, now: float) -> None:
    with _lock:
        recent = [t for t in _fails.get(ip, []) if now - t < WINDOW] + [now]
        _fails[ip] = recent
        if len(recent) >= TRIES: _locked[ip] = now + LOCK; _fails.pop(ip, None)
        if len(_fails) > 5000: _fails.clear()


class Gate:
    """Pure ASGI: with the lock on, a request from outside that has no good cookie is sent to the login page (a page) or answered 401 (/api)."""
    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or code() is None or authed(scope): return await self.app(scope, receive, send)
        path = scope["path"]
        if path in OPEN_EXACT or path.startswith(OPEN_PREFIX): return await self.app(scope, receive, send)
        if path.startswith("/api"):
            r = JSONResponse({"code": "locked", "message": "Enter the access code first."}, status_code=401, headers={"Cache-Control": "no-store"})
        else:
            r = JSONResponse({"code": "locked", "message": "Enter the access code first."}, status_code=302, headers={"Location": "/login.html", "Cache-Control": "no-store"})
        await r(scope, receive, send)


router = APIRouter()


@router.get("/api/access")
async def status(request: Request):
    on = code() is not None; remote = is_remote(request.scope)
    return {"gate": on, "remote": remote, "signed_in": (not on) or authed(request.scope)}


@router.post("/api/login")
async def login(request: Request):
    c = code()
    if c is None: return JSONResponse({"code": "no_lock", "message": "No access code is set."}, status_code=400)
    ip, now = who(request.scope), time.time()
    if _blocked(ip, now): return JSONResponse({"code": "too_many", "message": "Too many tries. Wait a few minutes and try again."}, status_code=429, headers={"Retry-After": "600"})
    try: given = str((json.loads((await request.body())[:2000]) or {}).get("code", ""))
    except (ValueError, AttributeError): given = ""
    if not hmac.compare_digest(hashlib.sha256(given.encode()).digest(), hashlib.sha256(c.encode()).digest()):
        _fail(ip, now)
        return JSONResponse({"code": "wrong_code", "message": "That code is not right."}, status_code=401)
    secure = _headers(request.scope).get(b"x-forwarded-proto", "").lower() == "https" or request.url.scheme == "https"
    r = JSONResponse({"ok": True})
    r.set_cookie(COOKIE, make_token(now), max_age=LIFETIME, httponly=True, samesite="strict", secure=secure, path="/")
    return r


@router.post("/api/logout")
async def logout():
    r = JSONResponse({"ok": True}); r.delete_cookie(COOKIE, path="/"); return r
