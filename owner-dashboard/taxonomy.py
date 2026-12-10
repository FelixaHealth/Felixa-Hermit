"""Felixa's behavioural taxonomy: one versioned, machine-readable source for the training prompt, the Teach Play questions and the Training Lab.

The built-in version (taxonomy/felixa_taxonomy.json) is an exact copy of the wording in use today: the live marks prompt (accuracy/train_on_mac/marks_task.py SYSTEM)
and the Play questions (web/teach_play.js PLAY_Q). Tests pin both, so the file and the code cannot drift apart.

Editing: the owner saves a new version as a DRAFT (propose). A draft changes nothing. Only an approved version becomes current (approve). Every answer and every
training run records the current version. The owner decides definitions; this module only stores, validates and versions them."""
from __future__ import annotations
import copy, hashlib, json, os, re, time
import config

HERE = os.path.dirname(os.path.abspath(__file__))
BUILTIN = os.path.join(HERE, "taxonomy", "felixa_taxonomy.json")
VER = re.compile(r"[A-Za-z0-9._-]{1,40}")
KEY = re.compile(r"[A-Za-z_]{1,24}")
KINDS = ("escalation_mark", "message_flag", "track")
MAX_TEXT = 4000


def builtin() -> dict:
    with open(BUILTIN, encoding="utf-8") as f:
        return json.load(f)


def sha(doc: dict) -> str:
    return hashlib.sha256(json.dumps(doc, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def marks_system_prompt(doc: dict | None = None) -> str:
    """The marks-task system prompt, assembled from the taxonomy's prompt lines. For the built-in version it equals marks_task.SYSTEM byte for byte."""
    doc = doc or current()
    return "\n".join(line["text"] for line in doc["marks_prompt"]["lines"])


def validate(doc) -> dict:
    """Structural checks for a proposed version. Raises ValueError with a plain reason. It does not judge the definitions themselves."""
    if not isinstance(doc, dict):
        raise ValueError("the taxonomy must be an object")
    if not isinstance(doc.get("version"), str) or not VER.fullmatch(doc["version"]):
        raise ValueError("version is 1 to 40 letters, digits, dot, dash or underscore")
    bs = doc.get("behaviours")
    if not isinstance(bs, list) or not bs:
        raise ValueError("behaviours must be a non-empty list")
    seen = set()
    for b in bs:
        if not isinstance(b, dict) or not isinstance(b.get("key"), str) or not KEY.fullmatch(b["key"]):
            raise ValueError("every behaviour needs a key of letters and underscores")
        if b["key"] in seen:
            raise ValueError(f"behaviour {b['key']} appears twice")
        seen.add(b["key"])
        if b.get("kind") not in KINDS:
            raise ValueError(f"behaviour {b['key']}: kind must be one of {', '.join(KINDS)}")
        for k, v in b.items():
            if isinstance(v, str) and len(v) > MAX_TEXT:
                raise ValueError(f"behaviour {b['key']}: {k} is too long")
    lines = (doc.get("marks_prompt") or {}).get("lines")
    if not isinstance(lines, list) or not all(isinstance(l, dict) and isinstance(l.get("text"), str) and "\n" not in l["text"] for l in lines):
        raise ValueError("marks_prompt.lines must be a list of {text} objects, one line each")
    return doc


# ---- stored versions (teach.db): drafts and approvals. The built-in file is version 0 and is always available.
def _db():
    import teach_store as T
    return T.db()


def _ensure(c):
    c.execute("CREATE TABLE IF NOT EXISTS taxonomy_versions(version TEXT PRIMARY KEY, doc TEXT NOT NULL, sha256 TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('draft','approved','retired')),"
              " created INTEGER NOT NULL, created_by TEXT NOT NULL, approved INTEGER, approved_by TEXT, note TEXT)")


def current() -> dict:
    """The newest approved version, else the built-in one."""
    try:
        with _db() as c:
            _ensure(c)
            r = c.execute("SELECT doc FROM taxonomy_versions WHERE status='approved' ORDER BY approved DESC, rowid DESC LIMIT 1").fetchone()
        if r:
            return json.loads(r["doc"])
    except Exception:
        pass
    return builtin()


def current_version() -> str:
    return current()["version"]


def versions() -> list[dict]:
    b = builtin()
    out = [{"version": b["version"], "status": "built-in", "sha256": sha(b), "created": None, "created_by": "repository", "approved_by": None}]
    with _db() as c:
        _ensure(c)
        for r in c.execute("SELECT version, sha256, status, created, created_by, approved, approved_by, note FROM taxonomy_versions ORDER BY created"):
            out.append(dict(r))
    cur = current_version()
    for v in out:
        v["current"] = v["version"] == cur
    return out


def propose(doc, who: str, note: str = "") -> dict:
    """Stores a new version as a draft. A draft is never used for prompts, questions or training until the owner approves it."""
    d = validate(copy.deepcopy(doc))
    if d["version"] == builtin()["version"]:
        raise ValueError("choose a new version name")
    d["status"] = "draft"
    with _db() as c:
        _ensure(c)
        if c.execute("SELECT 1 FROM taxonomy_versions WHERE version=?", (d["version"],)).fetchone():
            raise ValueError("that version already exists")
        c.execute("INSERT INTO taxonomy_versions(version, doc, sha256, status, created, created_by, note) VALUES(?,?,?,?,?,?,?)",
                  (d["version"], json.dumps(d, ensure_ascii=False), sha(d), "draft", int(time.time()), who.lower(), str(note)[:300]))
    return {"version": d["version"], "status": "draft", "sha256": sha(d)}


def approve(version: str, who: str) -> dict:
    """The owner approves a draft: it becomes the current version. Earlier approved versions stay stored (models trained on them keep their reference)."""
    with _db() as c:
        _ensure(c)
        r = c.execute("SELECT doc, status FROM taxonomy_versions WHERE version=?", (str(version),)).fetchone()
        if not r:
            raise LookupError("no such version")
        if r["status"] != "draft":
            raise ValueError("only a draft can be approved")
        d = json.loads(r["doc"]); d["status"] = "approved"
        c.execute("UPDATE taxonomy_versions SET status='approved', approved=?, approved_by=?, doc=? WHERE version=?",
                  (int(time.time()), who.lower(), json.dumps(d, ensure_ascii=False), str(version)))
    return {"version": version, "status": "approved"}


def get(version: str) -> dict | None:
    b = builtin()
    if version == b["version"]:
        return b
    with _db() as c:
        _ensure(c)
        r = c.execute("SELECT doc FROM taxonomy_versions WHERE version=?", (str(version),)).fetchone()
    return json.loads(r["doc"]) if r else None
