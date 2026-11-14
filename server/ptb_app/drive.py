"""Google Drive for the Workplace: the person signs in to their own Google account once (OAuth for a desktop app, on this computer), and PTB saves a chat and its full result into a
"Felixa PTB" folder, one subfolder for each organization. Only the scope drive.file is asked for: PTB can see only the files it made itself. The client keys sit in a private file on this
computer (google_client.json), the sign-in (a refresh token) in another (google_token.json), both readable by this user only. Nothing here is reachable from outside this computer (access.is_remote).
The chat text and quotes DO go to Google Drive when the person presses Save: that is what Save is for. Nothing is saved without that press. Errors never carry a word of a chat."""
from __future__ import annotations
import base64, hashlib, json, logging, os, secrets, threading, time
from pathlib import Path
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from . import access

log = logging.getLogger("ptb")
BASE = Path(os.environ.get("PTB_HOME") or (Path.home() / "Library" / "Application Support" / "PTB"))
SCOPE = "https://www.googleapis.com/auth/drive.file"
AUTH_URL, TOKEN_URL, REVOKE_URL = "https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token", "https://oauth2.googleapis.com/revoke"
API, UPLOAD = "https://www.googleapis.com/drive/v3", "https://www.googleapis.com/upload/drive/v3"
ROOT_NAME = "Felixa PTB"
FOLDER = "application/vnd.google-apps.folder"
_lock = threading.Lock()
_pending: dict[str, dict] = {}                                  # state -> {verifier, made}: the sign-ins that were started (in memory, ten minutes)
_cache: dict = {"access": "", "exp": 0.0}
_folders: dict[tuple, str] = {}


def client_path() -> Path: return BASE / "google_client.json"
def token_path() -> Path: return BASE / "google_token.json"


def client() -> dict | None:
    try:
        d = json.loads(client_path().read_text()); d = d.get("installed") or d
        return d if d.get("client_id") and d.get("client_secret") else None
    except Exception: return None


def _read_token() -> dict | None:
    try: return json.loads(token_path().read_text())
    except Exception: return None


def _write_token(t: dict) -> None:
    p = token_path(); p.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f: json.dump(t, f)
    os.chmod(p, 0o600)


def _http(method: str, url: str, **kw) -> httpx.Response:
    """The one place that talks to Google. Tests replace it."""
    with httpx.Client(timeout=30.0) as c: return c.request(method, url, **kw)


class DriveError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(code); self.code, self.message, self.status = code, message, status


def _access() -> str:
    with _lock:
        if _cache["access"] and _cache["exp"] > time.time() + 60: return _cache["access"]
        t, c = _read_token(), client()
        if not c: raise DriveError("not_configured", "Google Drive is not set up on this computer.", 503)
        if not t or not t.get("refresh_token"): raise DriveError("not_connected", "Google Drive is not connected. Connect it first.", 401)
        r = _http("POST", TOKEN_URL, data={"client_id": c["client_id"], "client_secret": c["client_secret"], "refresh_token": t["refresh_token"], "grant_type": "refresh_token"})
        if r.status_code != 200:
            if r.status_code in (400, 401): token_path().unlink(missing_ok=True)                 # the sign-in ended (revoked, or the testing week is over): connect again
            raise DriveError("not_connected", "The Google sign-in ended. Connect Google Drive again.", 401)
        j = r.json(); _cache["access"], _cache["exp"] = j["access_token"], time.time() + int(j.get("expires_in", 3000))
        return _cache["access"]


def _api(method: str, url: str, **kw) -> dict:
    extra = kw.pop("headers", None) or {}
    r = _http(method, url, headers={"Authorization": f"Bearer {_access()}", **extra}, **kw)
    if r.status_code == 401: _cache["access"] = ""; raise DriveError("not_connected", "The Google sign-in ended. Connect Google Drive again.", 401)
    if r.status_code >= 400: log.warning("drive call failed: %s", r.status_code); raise DriveError("drive_error", "Google Drive did not accept that. Try again in a moment.", 502)
    return r.json() if r.content else {}


def _q(s: str) -> str: return s.replace("\\", "\\\\").replace("'", "\\'")


def folder(name: str, parent: str | None = None) -> str:
    key = (name, parent or "")
    if key in _folders: return _folders[key]
    q = f"mimeType='{FOLDER}' and trashed=false and name='{_q(name)}'" + (f" and '{parent}' in parents" if parent else " and 'root' in parents")
    got = _api("GET", f"{API}/files", params={"q": q, "fields": "files(id)", "spaces": "drive", "pageSize": 1}).get("files") or []
    fid = got[0]["id"] if got else _api("POST", f"{API}/files", json={"name": name, "mimeType": FOLDER, **({"parents": [parent]} if parent else {})}, params={"fields": "id"})["id"]
    _folders[key] = fid; return fid


def _upload(name: str, parent: str, mime: str, data: bytes) -> dict:
    b = "ptb" + secrets.token_hex(8); meta = json.dumps({"name": name, "parents": [parent]})
    body = (f"--{b}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{meta}\r\n--{b}\r\nContent-Type: {mime}\r\n\r\n").encode() + data + f"\r\n--{b}--".encode()
    return _api("POST", f"{UPLOAD}/files", params={"uploadType": "multipart", "fields": "id,name"}, content=body, headers={"Content-Type": f"multipart/related; boundary={b}"})


def transcript(messages: list[dict]) -> str:
    out = []
    for m in messages or []:
        who = next((str(m[k]) for k in ("speaker", "sender", "author", "name") if m.get(k)), "?")
        when = next((str(m[k]) for k in ("ts", "time", "date", "when") if m.get(k)), "")
        out.append(f"{when} | {who}: {m.get('text') or m.get('body') or ''}".strip(" |"))
    return "\n".join(out)


def _safe(s: str, n: int = 80) -> str: return " ".join(str(s or "").replace("/", "-").split())[:n] or "chat"


class SaveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    org: str = Field("Organization", max_length=80)
    name: str = Field(..., min_length=1, max_length=80)
    result: dict
    job_id: str | None = Field(None, max_length=40)


def _guard(request: Request):
    if access.is_remote(request.scope): return JSONResponse({"code": "local_only", "message": "Google Drive can only be used on this computer."}, status_code=403)
    return None


def _fail(e: DriveError): return JSONResponse({"code": e.code, "message": e.message}, status_code=e.status)


def make_router(store) -> APIRouter:
    r = APIRouter(prefix="/api/drive")

    @r.get("/status")
    def status(request: Request):
        if (g := _guard(request)): return g
        t = _read_token()
        return {"configured": client() is not None, "connected": bool(t and t.get("refresh_token")), "scope": SCOPE}

    @r.post("/connect")
    def connect(request: Request):
        if (g := _guard(request)): return g
        c = client()
        if not c: return JSONResponse({"code": "not_configured", "message": "Google Drive is not set up on this computer."}, status_code=503)
        state, verifier = secrets.token_urlsafe(16), secrets.token_urlsafe(48)
        now = time.time()
        for k in [k for k, v in _pending.items() if now - v["made"] > 600]: del _pending[k]
        _pending[state] = {"verifier": verifier, "made": now}
        redirect = f"{request.url.scheme}://{request.headers.get('host', '127.0.0.1:8795')}/api/drive/callback"
        _pending[state]["redirect"] = redirect
        chall = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        q = urlencode({"client_id": c["client_id"], "redirect_uri": redirect, "response_type": "code", "scope": SCOPE, "access_type": "offline", "prompt": "consent", "state": state, "code_challenge": chall, "code_challenge_method": "S256"})
        return {"url": f"{AUTH_URL}?{q}"}

    @r.get("/callback")
    def callback(request: Request, code: str = "", state: str = "", error: str = ""):
        if (g := _guard(request)): return g
        p = _pending.pop(state, None); c = client()
        page = lambda t: HTMLResponse(f"<!doctype html><meta charset=utf-8><title>Google Drive</title><body style='font-family:system-ui;max-width:32rem;margin:4rem auto'><h1>{t}</h1><p>You can close this tab and go back to PTB.</p>")
        if error or not p or not c or not code: return page("Google Drive was not connected")
        resp = _http("POST", TOKEN_URL, data={"client_id": c["client_id"], "client_secret": c["client_secret"], "code": code, "code_verifier": p["verifier"], "grant_type": "authorization_code", "redirect_uri": p["redirect"]})
        j = resp.json() if resp.status_code == 200 else {}
        if not j.get("refresh_token"): return page("Google Drive was not connected")
        _write_token({"refresh_token": j["refresh_token"]}); _cache["access"], _cache["exp"] = j.get("access_token", ""), time.time() + int(j.get("expires_in", 3000)); _folders.clear()
        return page("Google Drive is connected")

    @r.delete("/connect")
    def disconnect(request: Request):
        if (g := _guard(request)): return g
        t = _read_token()
        if t and t.get("refresh_token"):
            try: _http("POST", REVOKE_URL, data={"token": t["refresh_token"]})
            except Exception: pass
        token_path().unlink(missing_ok=True); _cache["access"], _cache["exp"] = "", 0.0; _folders.clear()
        return {"ok": True}

    @r.post("/save")
    def save(request: Request, body: SaveIn):
        if (g := _guard(request)): return g
        try:
            root = folder(ROOT_NAME); org = folder(_safe(body.org), root); name = _safe(body.name)
            msgs = []
            if body.job_id:
                up = store.job_upload(body.job_id); msgs = (up or {}).get("messages") or []
            saved = []
            if msgs: saved.append(_upload(f"{name}.txt", org, "text/plain; charset=UTF-8", transcript(msgs).encode()))
            saved.append(_upload(f"{name}.ptb.json", org, "application/json", json.dumps(body.result).encode()))
            return {"ok": True, "files": [f["name"] for f in saved]}
        except DriveError as e: return _fail(e)

    @r.get("/list")
    def listing(request: Request, org: str = "Organization"):
        if (g := _guard(request)): return g
        try:
            root = folder(ROOT_NAME); fid = folder(_safe(org), root)
            q = f"'{fid}' in parents and trashed=false and name contains '.ptb.json'"
            got = _api("GET", f"{API}/files", params={"q": q, "fields": "files(id,name,modifiedTime)", "orderBy": "modifiedTime desc", "pageSize": 50}).get("files") or []
            return {"files": [{"id": f["id"], "name": f["name"][:-9], "at": f.get("modifiedTime")} for f in got]}
        except DriveError as e: return _fail(e)

    @r.get("/file/{file_id}")
    def read(request: Request, file_id: str):
        if (g := _guard(request)): return g
        if not file_id.replace("-", "").replace("_", "").isalnum(): return JSONResponse({"code": "bad_id", "message": "That file is not valid."}, status_code=422)
        try:
            resp = _http("GET", f"{API}/files/{file_id}", params={"alt": "media"}, headers={"Authorization": f"Bearer {_access()}"})
            if resp.status_code >= 400: return JSONResponse({"code": "drive_error", "message": "Google Drive did not give that file."}, status_code=502)
            return {"result": resp.json()}
        except DriveError as e: return _fail(e)
    return r
