"""The fine-tuned reader models the owner's Mac reports. The Mac sends one record per training run and tells the dashboard which model is live.
Numbers and names only: no chat text, e-mail or rater ID is accepted. Only a model whose gate is "pass" can become the live one, and the engine connector asks Ollama for that name on every call."""
import json, re, time
import store

STATUS = ("active", "superseded", "rejected", "rolled_back")
GATE = ("pass", "fail", "inconclusive")
ALLOWED = ("version", "date", "status", "previous_version", "base", "ollama_model", "n_train_chats", "n_weak_examples", "n_heldout_chats", "gate", "gate_reason", "gate_n_shared",
           "gate_rows", "report", "ceiling_normalised", "heldout_sha256", "data_manifest_sha256", "prompt_sha256", "content_sha256")
VER = re.compile(r"[A-Za-z0-9._-]{1,40}")
MODEL = re.compile(r"[A-Za-z0-9._:/-]{1,100}")
HASH = re.compile(r"[0-9a-f]{64}")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")

def _ensure(c):
    c.execute("CREATE TABLE IF NOT EXISTS models(version TEXT PRIMARY KEY, date TEXT NOT NULL, gate TEXT NOT NULL, status TEXT NOT NULL, content_sha256 TEXT NOT NULL, entry TEXT NOT NULL, received INTEGER NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS model_active(id INTEGER PRIMARY KEY CHECK(id=1), version TEXT NOT NULL, ollama_model TEXT NOT NULL, date TEXT NOT NULL, ts INTEGER NOT NULL)")

def _num(v):
    return v is None or (isinstance(v, (int, float)) and not isinstance(v, bool) and -1e9 < v < 1e9)

def _plain(v, depth=0):
    """Only numbers, short names, lists and small objects: nothing that could hold a chat."""
    if depth > 4: return False
    if _num(v) or isinstance(v, bool): return True
    if isinstance(v, str): return len(v) <= 300 and "\n" not in v
    if isinstance(v, list): return len(v) <= 100 and all(_plain(x, depth + 1) for x in v)
    if isinstance(v, dict): return len(v) <= 60 and all(isinstance(k, str) and len(k) <= 60 and _plain(x, depth + 1) for k, x in v.items())
    return False

def clean(entry):
    if not isinstance(entry, dict): raise ValueError("entry must be an object")
    bad = [k for k in entry if k not in ALLOWED]
    if bad: raise ValueError("unknown field: " + bad[0])
    e = dict(entry)
    if not isinstance(e.get("version"), str) or not VER.fullmatch(e["version"]): raise ValueError("version is 1 to 40 letters, digits, dot, dash or underscore")
    if not isinstance(e.get("date"), str) or not DATE.fullmatch(e["date"]): raise ValueError("date must be YYYY-MM-DD")
    if e.get("status") not in STATUS: raise ValueError("status must be one of " + ", ".join(STATUS))
    if e.get("gate") not in GATE: raise ValueError("gate must be pass, fail or inconclusive")
    if not isinstance(e.get("ollama_model"), str) or not MODEL.fullmatch(e["ollama_model"]): raise ValueError("ollama_model is not a valid name")
    if not isinstance(e.get("content_sha256"), str) or not HASH.fullmatch(e["content_sha256"]): raise ValueError("content_sha256 must be 64 hex characters")
    for k in ("heldout_sha256", "data_manifest_sha256", "prompt_sha256"):
        if e.get(k) is not None and (not isinstance(e[k], str) or not HASH.fullmatch(e[k])): raise ValueError(k + " must be 64 hex characters")
    for k in ("n_train_chats", "n_weak_examples", "n_heldout_chats", "gate_n_shared"):
        if e.get(k) is not None and (isinstance(e[k], bool) or not isinstance(e[k], int) or not 0 <= e[k] <= 10**9): raise ValueError(k + " must be a whole number")
    if not all(_plain(v) for v in e.values()): raise ValueError("only numbers and short names are accepted")
    return e

def record(entry):
    """Stores one run. Returns "stored", "same" (the same version and content again: nothing changes) or "updated" (a version re-sent with new content, for example after a rollback)."""
    e = clean(entry)
    with store.db() as c:
        _ensure(c)
        old = c.execute("SELECT content_sha256 FROM models WHERE version=?", (e["version"],)).fetchone()
        if old and old["content_sha256"] == e["content_sha256"]: return "same"
        live = c.execute("SELECT version FROM model_active WHERE id=1").fetchone()
        if live and live["version"] == e["version"] and e["gate"] != "pass": raise ValueError("the live version cannot be re-sent with a gate that is not pass: roll back to another version first")
        c.execute("INSERT OR REPLACE INTO models(version,date,gate,status,content_sha256,entry,received) VALUES(?,?,?,?,?,?,?)",
                  (e["version"], e["date"], e["gate"], e["status"], e["content_sha256"], json.dumps(e, separators=(",", ":")), int(time.time())))
    return "updated" if old else "stored"

def set_active(version, ollama_model, date):
    """The live model changed. A version the dashboard has not seen, or one whose gate is not "pass", is refused."""
    if not isinstance(version, str) or not VER.fullmatch(version): raise ValueError("version is not valid")
    if not isinstance(ollama_model, str) or not MODEL.fullmatch(ollama_model): raise ValueError("ollama_model is not a valid name")
    if not isinstance(date, str) or not DATE.fullmatch(date): raise ValueError("date must be YYYY-MM-DD")
    with store.db() as c:
        _ensure(c)
        row = c.execute("SELECT gate FROM models WHERE version=?", (version,)).fetchone()
        if not row: raise ValueError("unknown version: send the run first")
        if row["gate"] != "pass": raise ValueError("only a version whose gate is pass can be live")
        c.execute("INSERT OR REPLACE INTO model_active(id,version,ollama_model,date,ts) VALUES(1,?,?,?,?)", (version, ollama_model, date, int(time.time())))

def active():
    try:
        with store.db() as c:
            _ensure(c); r = c.execute("SELECT version, ollama_model, date, ts FROM model_active WHERE id=1").fetchone()
        return dict(r) if r else None
    except Exception: return None

def active_model():
    a = active(); return a["ollama_model"] if a else None

def list_models():
    """Every stored run, newest first, with the live version marked. Same field names as the Mac sends."""
    with store.db() as c:
        _ensure(c)
        rows = [json.loads(r["entry"]) for r in c.execute("SELECT entry FROM models ORDER BY date DESC, received DESC")]
    a = active(); live = a["version"] if a else None
    for e in rows: e["live"] = e["version"] == live
    return {"active": a, "models": rows}
