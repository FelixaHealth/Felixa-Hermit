"""Optional link to the Felixa Hermit owner dashboard (the owner allows each key per organization and workplace).

Off unless HERMIT_URL, HERMIT_INGEST_KEY and RADAR_ORG_ID are set (RADAR_WORKPLACE is optional). When on:
  - a new source key is told to Hermit (POST /api/keyreg) so the owner can remember and allow it; until the owner allows it, the key is refused;
  - every use of a key at /api/ingest is checked with Hermit (POST /api/keycheck): the answer is kept for 30 seconds; if Hermit cannot be reached the last answer holds for 10 minutes, then the key is refused.
Only the key, a label and the organization and workplace names go to Hermit. No message, no person."""
from __future__ import annotations
import hashlib, logging, os, threading, time
import httpx

log = logging.getLogger("radar.hermit")
FRESH, STALE = 30, 600
_cache: dict[str, tuple[bool, float]] = {}
_lock = threading.Lock()
transport = None                                                         # tests put a stand-in web here


def _cfg():
    return (os.getenv("HERMIT_URL") or "").rstrip("/"), os.getenv("HERMIT_INGEST_KEY") or "", os.getenv("RADAR_ORG_ID") or "", os.getenv("RADAR_WORKPLACE") or None


def enabled() -> bool:
    u, k, o, _ = _cfg(); return bool(u and k and o)


def fingerprint(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]


def _post(path: str, body: dict) -> dict | None:
    u, k, _, _ = _cfg()
    try:
        with httpx.Client(timeout=3.0, transport=transport) as c:
            r = c.post(u + path, json=body, headers={"X-Hermit-Key": k})
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None


def register(kind: str, label: str, key: str) -> None:
    """Tell Hermit about a new key (best effort, in the background; a failure only means the owner adds it by hand)."""
    if not enabled(): return
    threading.Thread(target=lambda: _post("/api/keyreg", {"kind": kind, "label": label, "secret": key}), daemon=True, name="radar-hermit").start()


def allowed(key: str) -> bool:
    if not enabled(): return True
    fp = fingerprint(key); now = time.time()
    with _lock: hit = _cache.get(fp)
    if hit and now - hit[1] < FRESH: return hit[0]
    _, _, org, wp = _cfg()
    d = _post("/api/keycheck", {"fingerprint": fp, "org_id": org, "workplace": wp})
    if d is not None and isinstance(d.get("allowed"), bool):
        with _lock: _cache[fp] = (d["allowed"], now)
        return d["allowed"]
    if hit and now - hit[1] < STALE: return hit[0]
    return False


def forget() -> None:
    with _lock: _cache.clear()
