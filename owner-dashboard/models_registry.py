"""The fine-tuned models the owner's Mac reports, and which approved model each product uses for each task.

Rules (Training Lab phase 0, 2026-12-08):
- The Mac records runs (record) and may PROPOSE a passing run (propose). A proposal changes nothing live.
- Only the owner APPROVES a model for one product and one task (approve). Nothing becomes live automatically.
- A model serves only the task it was trained for. A marks-task model is never handed to the engine's per-message reader (task hermit_reader).
- A production product (hermit, phantom, master) accepts only a model whose gate passed, whose structured-output check passed (compat) and whose
  training data has commercial rights (data_rights == commercial). The staging product "lab" accepts research_only models for testing.
- Rollback re-approves the previous approved model of that product and task. Every approval and rollback is kept in model_live_history.
Numbers and names only: no chat text, e-mail or rater ID is accepted."""
import json, re, time
import store

STATUS = ("active", "superseded", "rejected", "rolled_back", "candidate")
GATE = ("pass", "fail", "inconclusive")
TASKS = ("marks", "hermit_reader")                     # marks: one JSON answer per chat (accuracy/train_on_mac/marks_task.py); hermit_reader: the engine's per-message reader
PRODUCTS = ("hermit", "phantom", "master", "lab")      # lab is staging: never serves customers
PRODUCTION = ("hermit", "phantom", "master")
DATA_RIGHTS = ("commercial", "research_only", "unverified")
COMPAT = ("pass", "fail", "untested")
ALLOWED = ("version", "date", "status", "previous_version", "base", "ollama_model", "n_train_chats", "n_weak_examples", "n_heldout_chats", "gate", "gate_reason", "gate_n_shared",
           "gate_rows", "report", "ceiling_normalised", "heldout_sha256", "data_manifest_sha256", "prompt_sha256", "content_sha256",
           "task", "data_rights", "compat", "teachers", "taxonomy_version", "train_config", "artifact_sha256", "label_sources", "parts")
VER = re.compile(r"[A-Za-z0-9._-]{1,40}")
MODEL = re.compile(r"[A-Za-z0-9._:/-]{1,100}")
HASH = re.compile(r"[0-9a-f]{64}")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")

def _ensure(c):
    c.execute("CREATE TABLE IF NOT EXISTS models(version TEXT PRIMARY KEY, date TEXT NOT NULL, gate TEXT NOT NULL, status TEXT NOT NULL, content_sha256 TEXT NOT NULL, entry TEXT NOT NULL, received INTEGER NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS model_active(id INTEGER PRIMARY KEY CHECK(id=1), version TEXT NOT NULL, ollama_model TEXT NOT NULL, date TEXT NOT NULL, ts INTEGER NOT NULL)")   # legacy (before 2026-12-08): kept, no longer read by any engine
    c.execute("CREATE TABLE IF NOT EXISTS model_live(product TEXT NOT NULL, task TEXT NOT NULL, version TEXT NOT NULL, ollama_model TEXT NOT NULL, ts INTEGER NOT NULL, approved_by TEXT NOT NULL, PRIMARY KEY(product, task))")
    c.execute("CREATE TABLE IF NOT EXISTS model_live_history(id INTEGER PRIMARY KEY AUTOINCREMENT, product TEXT NOT NULL, task TEXT NOT NULL, version TEXT, ollama_model TEXT, action TEXT NOT NULL, ts INTEGER NOT NULL, who TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS model_proposals(version TEXT NOT NULL, product TEXT NOT NULL, ollama_model TEXT NOT NULL, ts INTEGER NOT NULL, PRIMARY KEY(version, product))")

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
    e.setdefault("task", "marks"); e.setdefault("data_rights", "unverified"); e.setdefault("compat", "untested")
    if e["task"] not in TASKS: raise ValueError("task must be one of " + ", ".join(TASKS))
    if e["data_rights"] not in DATA_RIGHTS: raise ValueError("data_rights must be one of " + ", ".join(DATA_RIGHTS))
    if e["compat"] not in COMPAT: raise ValueError("compat must be one of " + ", ".join(COMPAT))
    if e.get("artifact_sha256") is not None and (not isinstance(e["artifact_sha256"], str) or not HASH.fullmatch(e["artifact_sha256"])): raise ValueError("artifact_sha256 must be 64 hex characters")
    if not all(_plain(v) for v in e.values()): raise ValueError("only numbers and short names are accepted")
    return e

def record(entry):
    """Stores one run. Returns "stored", "same" (the same version and content again: nothing changes) or "updated" (a version re-sent with new content, for example after a rollback)."""
    e = clean(entry)
    with store.db() as c:
        _ensure(c)
        old = c.execute("SELECT content_sha256 FROM models WHERE version=?", (e["version"],)).fetchone()
        if old and old["content_sha256"] == e["content_sha256"]: return "same"
        if c.execute("SELECT 1 FROM model_live WHERE version=?", (e["version"],)).fetchone() and e["gate"] != "pass":
            raise ValueError("the live version cannot be re-sent with a gate that is not pass: roll back to another version first")
        c.execute("INSERT OR REPLACE INTO models(version,date,gate,status,content_sha256,entry,received) VALUES(?,?,?,?,?,?,?)",
                  (e["version"], e["date"], e["gate"], e["status"], e["content_sha256"], json.dumps(e, separators=(",", ":")), int(time.time())))
    return "updated" if old else "stored"

def _entry(c, version):
    r = c.execute("SELECT entry FROM models WHERE version=?", (version,)).fetchone()
    return json.loads(r["entry"]) if r else None


def propose(version, ollama_model, date, product="hermit"):
    """The Mac says a passing run could go live. It is stored as a proposal for the owner; nothing live changes."""
    if not isinstance(version, str) or not VER.fullmatch(version): raise ValueError("version is not valid")
    if not isinstance(ollama_model, str) or not MODEL.fullmatch(ollama_model): raise ValueError("ollama_model is not a valid name")
    if not isinstance(date, str) or not DATE.fullmatch(date): raise ValueError("date must be YYYY-MM-DD")
    if product not in PRODUCTS: raise ValueError("unknown product")
    with store.db() as c:
        _ensure(c)
        e = _entry(c, version)
        if not e: raise ValueError("unknown version: send the run first")
        if e["gate"] != "pass": raise ValueError("only a version whose gate is pass can be proposed")
        c.execute("INSERT OR REPLACE INTO model_proposals(version, product, ollama_model, ts) VALUES(?,?,?,?)", (version, product, ollama_model, int(time.time())))
    return "proposed"


def set_active(version, ollama_model, date):
    """Kept for old Mac clients: now only a proposal for the Hermit product. The owner approves in the Training Lab."""
    return propose(version, ollama_model, date, "hermit")


def eligibility(e: dict, product: str, task: str) -> list[str]:
    """Reasons why entry e may NOT serve this product and task (empty list: it may)."""
    why = []
    if product not in PRODUCTS: why.append("unknown product")
    if task not in TASKS: why.append("unknown task")
    if e.get("task", "marks") != task: why.append(f"trained for task {e.get('task', 'marks')}, not {task}")
    if e.get("gate") != "pass": why.append("its gate did not pass")
    if product in PRODUCTION:
        if e.get("data_rights") != "commercial": why.append(f"training data rights are {e.get('data_rights', 'unverified')}, production needs commercial")
        if e.get("compat") != "pass": why.append("the structured-output check has not passed")
    return why


def approve(version, product, task, who):
    """The owner puts one model live for one product and task. Refused with the reasons when it is not eligible."""
    with store.db() as c:
        _ensure(c)
        e = _entry(c, str(version))
        if not e: raise ValueError("unknown version")
        why = eligibility(e, product, task)
        if why: raise ValueError("not eligible: " + "; ".join(why))
        c.execute("INSERT OR REPLACE INTO model_live(product, task, version, ollama_model, ts, approved_by) VALUES(?,?,?,?,?,?)",
                  (product, task, e["version"], e["ollama_model"], int(time.time()), str(who).lower()))
        c.execute("INSERT INTO model_live_history(product, task, version, ollama_model, action, ts, who) VALUES(?,?,?,?,?,?,?)",
                  (product, task, e["version"], e["ollama_model"], "approve", int(time.time()), str(who).lower()))
    return {"product": product, "task": task, "version": e["version"], "ollama_model": e["ollama_model"]}


def rollback(product, task, who):
    """Back to the model approved before the current one for this product and task (re-checked for eligibility). With none, the slot is cleared:
    the product then uses its own default model, as before any training."""
    with store.db() as c:
        _ensure(c)
        cur = c.execute("SELECT version FROM model_live WHERE product=? AND task=?", (product, task)).fetchone()
        if not cur: raise ValueError("nothing is live for this product and task")
        prev = None
        for r in c.execute("SELECT version FROM model_live_history WHERE product=? AND task=? AND action='approve' ORDER BY id DESC", (product, task)):
            if r["version"] != cur["version"]:
                e = _entry(c, r["version"])
                if e and not eligibility(e, product, task):
                    prev = e; break
        if prev:
            c.execute("UPDATE model_live SET version=?, ollama_model=?, ts=?, approved_by=? WHERE product=? AND task=?", (prev["version"], prev["ollama_model"], int(time.time()), str(who).lower(), product, task))
        else:
            c.execute("DELETE FROM model_live WHERE product=? AND task=?", (product, task))
        c.execute("INSERT INTO model_live_history(product, task, version, ollama_model, action, ts, who) VALUES(?,?,?,?,?,?,?)",
                  (product, task, prev["version"] if prev else None, prev["ollama_model"] if prev else None, "rollback", int(time.time()), str(who).lower()))
    return {"product": product, "task": task, "version": prev["version"] if prev else None}


def live(product, task):
    try:
        with store.db() as c:
            _ensure(c); r = c.execute("SELECT product, task, version, ollama_model, ts, approved_by FROM model_live WHERE product=? AND task=?", (product, task)).fetchone()
        return dict(r) if r else None
    except Exception: return None


def active(product="master", task="hermit_reader"):
    return live(product, task)


def active_model(product="master", task="hermit_reader"):
    """The approved model name for this product and task, or None. Engines call this; a marks model is never returned for hermit_reader."""
    a = live(product, task); return a["ollama_model"] if a else None


def list_models():
    """Every stored run, newest first, with live slots, proposals and approval history. Same field names as the Mac sends."""
    with store.db() as c:
        _ensure(c)
        rows = [json.loads(r["entry"]) for r in c.execute("SELECT entry FROM models ORDER BY date DESC, received DESC")]
        slots = [dict(r) for r in c.execute("SELECT product, task, version, ollama_model, ts, approved_by FROM model_live ORDER BY product, task")]
        props = [dict(r) for r in c.execute("SELECT version, product, ollama_model, ts FROM model_proposals ORDER BY ts DESC")]
        hist = [dict(r) for r in c.execute("SELECT product, task, version, action, ts, who FROM model_live_history ORDER BY id DESC LIMIT 100")]
        legacy = c.execute("SELECT version, ollama_model, date FROM model_active WHERE id=1").fetchone()
    live_versions = {s["version"] for s in slots}
    for e in rows:
        e["live"] = e["version"] in live_versions
        e["eligible"] = {f"{p}/{t}": not eligibility(e, p, t) for p in PRODUCTS for t in TASKS}
    return {"active": next((s for s in slots if s["product"] == "master" and s["task"] == "hermit_reader"), None), "live": slots, "proposals": props, "history": hist,
            "legacy_active": dict(legacy) if legacy else None, "models": rows}
