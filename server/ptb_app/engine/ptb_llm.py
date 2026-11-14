"""Pre-toxic behaviour (PTB) Ollama client: the few endpoints the reader and the model registry need, over httpx (design 2.11, 4.4, 9.6). It does NOT import backend.ollama: that module is the live chat
and the Safety path, and the PTB reader must stay apart from it.

  chat_json    POST /api/chat, schema-constrained (`format` is a JSON schema), temperature 0, fixed seed, num_predict and num_ctx set, keep_alive 30m, one reply, no streaming
  list_models  GET /api/tags            show        POST /api/show
  upload_blob  HEAD then POST /api/blobs/sha256:<hex>      create_model  POST /api/create (files, template, system, license, parameters: never an adapter, Ollama 0.35 and later refuse them)
  copy_model   POST /api/copy           delete_model  DELETE /api/delete

OLLAMA_URL (default http://127.0.0.1:11434) is read on every call, never cached, so an operator or a test can change it without a restart. Proxy settings of the environment are ignored on purpose:
the text of a conversation goes to the machine's own Ollama and nowhere else. To make that true and not only intended, a host other than 127.0.0.1, ::1 or localhost is refused (llm_remote) unless the operator
sets FELIXA_PTB_ALLOW_REMOTE_OLLAMA=1 on purpose. Timeouts: connect 3 s and read 120 s for a reading (ReaderOpts), longer for the administration calls that move a model.
Every failure raises PtbError with a short code and never any text: llm_remote (OLLAMA_URL names another machine and the operator did not allow that), llm_unreachable (the server cannot be reached), llm_timeout, llm_http_<status> (an error status; 404 is a model that is not installed),
llm_answer (a reply that is not the expected shape), llm_file (a file that cannot be read). The reader treats any exception as one failed window. Nothing here is validated against any model's accuracy."""
from __future__ import annotations
import hashlib, os
from pathlib import Path
from urllib.parse import urlsplit
from typing import TYPE_CHECKING, Any, AsyncIterator, Mapping
import httpx
from .ptb_types import PtbError

if TYPE_CHECKING:
    from .ptb_reader import ReaderOpts

DEFAULT_URL = "http://127.0.0.1:11434"
ALLOW_REMOTE_ENV = "FELIXA_PTB_ALLOW_REMOTE_OLLAMA"            # "1" lets OLLAMA_URL name another machine (a LAN GPU box, a tunnel); unset, the conversation text only ever goes to this computer
_LOCAL_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})
KEEP_ALIVE = "30m"
ADMIN_READ_TIMEOUT = 30.0               # tags, show, copy, delete
CREATE_READ_TIMEOUT = 1800.0            # creating a model from a blob can take minutes
BLOB_TIMEOUT = 3600.0                   # a quantised 7B model is about 4.5 GB
_CHUNK = 1 << 20
_TRANSPORT: httpx.AsyncBaseTransport | None = None      # tests put an httpx.MockTransport here; None is the real network


def base_url() -> str:
    """OLLAMA_URL (default the machine's own Ollama), checked on every call. A host that is not 127.0.0.1, ::1 or localhost is refused with PtbError("llm_remote") unless FELIXA_PTB_ALLOW_REMOTE_OLLAMA=1: the reader,
    the evaluator (which decrypts frozen training items for the model) and the memorisation probes all send conversation text here, and a typo, a tunnel or a LAN box would move it off this computer without any sign.
    The reader counts the refusal as one failed window. Only the host is read, never printed or kept."""
    url = (os.getenv("OLLAMA_URL") or DEFAULT_URL).strip().rstrip("/")
    if os.getenv(ALLOW_REMOTE_ENV, "").strip() == "1": return url
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower()
        ok = parts.scheme in ("http", "https") and host in _LOCAL_HOSTS
    except ValueError:
        ok = False
    if not ok: raise PtbError("llm_remote")
    return url


def _client(timeout: httpx.Timeout) -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=timeout, transport=_TRANSPORT, trust_env=False)


def _timeout(read: float, connect: float = 3.0, write: float = 30.0) -> httpx.Timeout:
    return httpx.Timeout(connect=connect, read=read, write=write, pool=5.0)


async def _send(method: str, path: str, *, timeout: httpx.Timeout, **kw: Any) -> httpx.Response:
    """One request. A transport failure becomes PtbError; an error STATUS is returned as it is, for the caller to read."""
    try:
        async with _client(timeout) as c:
            return await c.request(method, base_url() + path, **kw)
    except httpx.TimeoutException: raise PtbError("llm_timeout") from None
    except (httpx.TransportError, httpx.InvalidURL, OSError): raise PtbError("llm_unreachable") from None
    except httpx.HTTPError: raise PtbError("llm_answer") from None


def _ok(r: httpx.Response) -> httpx.Response:
    if r.status_code >= 400: raise PtbError(f"llm_http_{r.status_code}")
    return r


def _json(r: httpx.Response) -> dict:
    try: d = r.json()
    except ValueError: raise PtbError("llm_answer") from None
    if not isinstance(d, dict): raise PtbError("llm_answer")
    return d


def _format_rejected(r: httpx.Response) -> bool:
    """Did the server refuse the schema (as opposed to the model, the request or itself)? A bad schema is a 400 or 422; a grammar that cannot be built can come back as a 500 that names it."""
    if r.status_code in (400, 422): return True
    if r.status_code >= 500: return any(w in r.text[:400].lower() for w in ("schema", "grammar", "format"))
    return False


async def chat_json(system: str, user: str, model: str, schema: dict | None, opts: "ReaderOpts") -> tuple[str, dict]:
    """One reading: (answer text, {"done_reason", "prompt_tokens", "eval_tokens"}). `format` is the schema; if the server refuses it the call is made once more with format "json" (the answer shape is also
    in the system text). done_reason "length" means the answer was cut at num_predict, which the reader treats as an unusable window. Raises PtbError (see the module text)."""
    payload: dict[str, Any] = {"model": model, "stream": False, "format": schema if schema is not None else "json", "keep_alive": KEEP_ALIVE,
                               "options": {"temperature": 0, "seed": opts.seed, "num_ctx": opts.num_ctx, "num_predict": opts.num_predict},
                               "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    t = _timeout(opts.read_timeout, connect=opts.connect_timeout)
    r = await _send("POST", "/api/chat", timeout=t, json=payload)
    if schema is not None and _format_rejected(r):
        payload["format"] = "json"
        r = await _send("POST", "/api/chat", timeout=t, json=payload)
    d = _json(_ok(r)); msg = d.get("message")
    text = msg.get("content") if isinstance(msg, dict) else None
    if not isinstance(text, str): raise PtbError("llm_answer")
    num = lambda v: v if isinstance(v, int) and not isinstance(v, bool) else 0
    return text, {"done_reason": str(d.get("done_reason") or ""), "prompt_tokens": num(d.get("prompt_eval_count")), "eval_tokens": num(d.get("eval_count"))}


async def list_models() -> list[dict]:
    """The models installed in Ollama, as Ollama lists them (name, digest, size, details ...). Raises PtbError."""
    d = _json(_ok(await _send("GET", "/api/tags", timeout=_timeout(ADMIN_READ_TIMEOUT))))
    models = d.get("models")
    if not isinstance(models, list): raise PtbError("llm_answer")
    return [m for m in models if isinstance(m, dict)]


async def show(model: str) -> dict:
    """What Ollama says about one model tag (template, system, license, parameters, details ...). Raises PtbError (llm_http_404 when the tag is not installed)."""
    return _json(_ok(await _send("POST", "/api/show", timeout=_timeout(ADMIN_READ_TIMEOUT), json={"model": model})))


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(_CHUNK), b""): h.update(chunk)
    return h.hexdigest()


async def _file_chunks(path: Path) -> AsyncIterator[bytes]:
    with path.open("rb") as f:
        while chunk := f.read(_CHUNK): yield chunk


async def upload_blob(path: Path) -> str:
    """Puts a file (the GGUF of a tuned model) into Ollama's blob store and returns its digest, "sha256:<hex>". The file is hashed and sent in chunks, never read whole into memory, and not sent again
    when Ollama already has that digest. Raises PtbError (llm_file when the file cannot be read)."""
    p = Path(path)
    try: digest = "sha256:" + _sha256_file(p)
    except OSError: raise PtbError("llm_file") from None
    t = _timeout(ADMIN_READ_TIMEOUT, write=BLOB_TIMEOUT)
    if (await _send("HEAD", f"/api/blobs/{digest}", timeout=t)).status_code == 200: return digest
    _ok(await _send("POST", f"/api/blobs/{digest}", timeout=_timeout(BLOB_TIMEOUT, write=BLOB_TIMEOUT), content=_file_chunks(p)))
    return digest


async def create_model(tag: str, files: Mapping[str, str], template: str, system: str, license_text: str, parameters: Mapping[str, Any]) -> str:
    """Creates the model `tag` from uploaded blobs: files maps a file name to its digest ({"model.gguf": "sha256:..."}), plus the chat template, the system text, the licence text and the parameters.
    There is no way to pass an adapter: Ollama 0.35 and later refuse them, and a tuned model is always a merged, quantised GGUF. Returns Ollama's final status ("success"). Raises PtbError."""
    payload: dict[str, Any] = {"model": tag, "files": dict(files), "template": template, "system": system, "parameters": dict(parameters), "stream": False}
    if license_text: payload["license"] = license_text
    d = _json(_ok(await _send("POST", "/api/create", timeout=_timeout(CREATE_READ_TIMEOUT), json=payload)))
    return str(d.get("status") or "")


async def copy_model(src: str, dst: str) -> None:
    """Makes the tag `dst` point at the same model as `src` (how the moving alias felixa-ptb-reader:live is made). Raises PtbError."""
    _ok(await _send("POST", "/api/copy", timeout=_timeout(ADMIN_READ_TIMEOUT), json={"source": src, "destination": dst}))


async def delete_model(tag: str) -> None:
    """Removes a model tag from Ollama. Raises PtbError."""
    _ok(await _send("DELETE", "/api/delete", timeout=_timeout(ADMIN_READ_TIMEOUT), json={"model": tag}))
