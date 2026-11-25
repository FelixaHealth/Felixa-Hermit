"""Teaching data. A separate SQLite file (teach.db), because this holds chat text and the main database does not.
Logins stay in the main database; this file only knows e-mail addresses of teachers.

An item is one chat with two readings (reader a and reader b) of the five marks: T, I, E (block "tie") and Toxic, High Risk (block "th").
A teacher answers each block that has a difference: a (reader a is right), b (reader b is right), n (my own marks) or z (none).
Real chats are stored with people masked as P1, P2 and only with the consent flag."""
from __future__ import annotations
import contextlib, json, os, sqlite3, time
import config
import teach_reading as R

PATH = os.environ.get("HERMIT_TEACH_DB") or os.path.join(config.DATA, "teach.db")
BLOCKS = ("tie", "th")
KINDS = {"tie": R.MARKS, "th": R.EXTRA}
CHOICES = ("a", "b", "n", "z")
SOURCES = ("sample", "real")
MAX_MSG = 60
MAX_TEXT = 600


def conn():
    c = sqlite3.connect(PATH, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS teachers(email TEXT PRIMARY KEY, added INTEGER NOT NULL, added_by TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, source TEXT NOT NULL CHECK(source IN ('sample','real')), consent INTEGER NOT NULL DEFAULT 0,
        messages TEXT NOT NULL, reader_a TEXT NOT NULL, reader_b TEXT NOT NULL, a TEXT NOT NULL, b TEXT NOT NULL, pattern TEXT,
        blocks TEXT NOT NULL, held_out INTEGER NOT NULL DEFAULT 0, rank INTEGER NOT NULL, created INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS answers(item_id TEXT NOT NULL REFERENCES items(id) ON DELETE CASCADE, block TEXT NOT NULL CHECK(block IN ('tie','th')),
        teacher TEXT NOT NULL, choice TEXT NOT NULL CHECK(choice IN ('a','b','n','z')), own TEXT, ms INTEGER NOT NULL DEFAULT 0, ts INTEGER NOT NULL,
        PRIMARY KEY(item_id, block, teacher));
    CREATE TABLE IF NOT EXISTS skips(item_id TEXT NOT NULL REFERENCES items(id) ON DELETE CASCADE, teacher TEXT NOT NULL, ts INTEGER NOT NULL, PRIMARY KEY(item_id, teacher));
    CREATE INDEX IF NOT EXISTS ix_items_rank ON items(rank);
    """)
    if "stages" not in {r[1] for r in c.execute("PRAGMA table_info(items)")}:
        c.execute("ALTER TABLE items ADD COLUMN stages TEXT NOT NULL DEFAULT '[]'")
    return c


@contextlib.contextmanager
def db():
    c = conn()
    try:
        with c:
            yield c
    finally:
        c.close()


# ---- teachers
def add_teacher(email: str, by: str):
    with db() as c:
        c.execute("INSERT OR IGNORE INTO teachers VALUES(?,?,?)", (email.lower(), int(time.time()), by))

def remove_teacher(email: str):
    with db() as c:
        c.execute("DELETE FROM teachers WHERE email=?", (email.lower(),))

def is_teacher(email: str) -> bool:
    with db() as c:
        return bool(c.execute("SELECT 1 FROM teachers WHERE email=?", (email.lower(),)).fetchone())

def teachers() -> list[str]:
    with db() as c:
        return [r["email"] for r in c.execute("SELECT email FROM teachers ORDER BY email")]


# ---- items
def mask_who(messages: list[dict]) -> list[dict]:
    """People become P1, P2 ... in order of first appearance."""
    names: dict[str, str] = {}
    out = []
    for m in messages:
        w = str(m.get("who", ""))
        names.setdefault(w, f"P{len(names) + 1}")
        out.append({"who": names[w], "text": str(m.get("text", ""))[:MAX_TEXT], "t": str(m.get("t", ""))[:8]})
    return out


def _clean_marks(m: dict, n: int) -> dict:
    out: dict = {}
    for k in R.MARKS:
        v = m.get(k)
        if v is None:
            continue
        if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v < n:
            raise ValueError(f"mark {k} is outside the chat")
        out[k] = v
    for k in R.EXTRA:
        v = m.get(k) or []
        if not isinstance(v, list) or any((not isinstance(x, int)) or isinstance(x, bool) or not 0 <= x < n for x in v):
            raise ValueError(f"marks {k} are outside the chat")
        out[k] = sorted(set(v))
    return out


def add_item(item_id: str, source: str, messages: list[dict], a: dict, b: dict, reader_a: str = "ollama", reader_b: str = "claude",
             consent: bool = False, pattern: str | None = None, rank: int | None = None, stages: list | None = None) -> bool:
    """Returns False when the item is already there. Real chats need consent and are masked here, whatever the caller did."""
    if source not in SOURCES:
        raise ValueError("source must be sample or real")
    if source == "real" and not consent:
        raise ValueError("real chats need the consent flag")
    if not isinstance(item_id, str) or not 1 <= len(item_id) <= 64 or not all(ch.isalnum() or ch in "-_." for ch in item_id):
        raise ValueError("bad item id")
    if not 2 <= len(messages) <= MAX_MSG:
        raise ValueError(f"a chat has 2 to {MAX_MSG} messages")
    msgs = mask_who(messages) if source == "real" else [{"who": str(m.get("who", ""))[:12], "text": str(m.get("text", ""))[:MAX_TEXT], "t": str(m.get("t", ""))[:8]} for m in messages]
    n = len(msgs)
    a, b = _clean_marks(a, n), _clean_marks(b, n)
    stages = stages or []
    if stages and (len(stages) != n or any((not isinstance(s, int)) or isinstance(s, bool) or not 0 <= s <= 4 for s in stages)):
        raise ValueError("stages are one number from 0 to 4 per message")
    blocks = sorted(R.differing_blocks(a, b))
    for who_, m in (("reader_a", a), ("reader_b", b)):
        if not R.in_order(m):
            blocks = sorted(set(blocks) | {"tie"})        # a reading that breaks the T, I, E order always goes to a person
    with db() as c:
        if c.execute("SELECT 1 FROM items WHERE id=?", (item_id,)).fetchone():
            return False
        if rank is None:
            rank = (c.execute("SELECT COALESCE(MAX(rank),0) FROM items").fetchone()[0]) + 1
        c.execute("INSERT INTO items(id,source,consent,messages,reader_a,reader_b,a,b,pattern,blocks,held_out,rank,created,stages) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (item_id, source, int(bool(consent)), json.dumps(msgs), reader_a, reader_b, json.dumps(a), json.dumps(b), pattern,
                   json.dumps(blocks), int(R.held_out(item_id)), rank, int(time.time()), json.dumps(stages)))
    return True


def freeze_answers(item_id: str) -> int:
    """Turns every "reader a is right" or "reader b is right" answer into the teacher's own marks (the same marks), so the readings can be replaced
    without changing what the teacher decided. Returns how many answers were turned."""
    it = get_item(item_id)
    if not it:
        raise LookupError("no such item")
    n, done, dropped = len(it["messages"]), 0, 0
    with db() as c:
        for r in c.execute("SELECT block, teacher, choice FROM answers WHERE item_id=? AND choice IN ('a','b')", (item_id,)).fetchall():
            try:
                own = clean_own(truth(it, r["block"], r["choice"], None), n, r["block"])
            except ValueError:      # the chosen reading broke the T, I, E order: it was never a usable answer, so it goes back to the teacher
                c.execute("DELETE FROM answers WHERE item_id=? AND block=? AND teacher=?", (item_id, r["block"], r["teacher"]))
                dropped += 1
                continue
            c.execute("UPDATE answers SET choice='n', own=? WHERE item_id=? AND block=? AND teacher=?", (json.dumps(own), item_id, r["block"], r["teacher"]))
            done += 1
    return done, dropped


def set_readings(item_id: str, a: dict, b: dict, stages: list | None = None, reader_a: str | None = None, reader_b: str | None = None):
    """Replaces the two readings of an item (a new engine read the chat again). Answers are kept: freeze_answers first when any answer says "reader a/b is right"."""
    it = get_item(item_id)
    if not it:
        raise LookupError("no such item")
    n = len(it["messages"])
    a, b = _clean_marks(a, n), _clean_marks(b, n)
    blocks = sorted(R.differing_blocks(a, b))
    for m in (a, b):
        if not R.in_order(m):
            blocks = sorted(set(blocks) | {"tie"})
    with db() as c:
        c.execute("UPDATE items SET a=?, b=?, blocks=?, stages=?, reader_a=COALESCE(?, reader_a), reader_b=COALESCE(?, reader_b) WHERE id=?",
                  (json.dumps(a), json.dumps(b), json.dumps(blocks), json.dumps(stages or []), reader_a, reader_b, item_id))


def _row(r) -> dict:
    d = dict(r)
    for k in ("messages", "a", "b", "blocks", "stages"):
        d[k] = json.loads(d[k])
    d["held_out"] = bool(d["held_out"])
    return d


def get_item(item_id: str) -> dict | None:
    with db() as c:
        r = c.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
        return _row(r) if r else None


def _answered(c, item_id, teacher):
    return {r["block"]: {"choice": r["choice"], "own": json.loads(r["own"]) if r["own"] else None}
            for r in c.execute("SELECT block, choice, own FROM answers WHERE item_id=? AND teacher=?", (item_id, teacher))}


def queue_for(teacher: str, limit: int = 1) -> list[dict]:
    """Items in rank order that the teacher has not finished. Differing blocks must be answered; agreed blocks are folded but still asked.
    A chat the teacher left for someone else waits at the end of their own queue; the other teachers see it in its normal place."""
    teacher = teacher.lower()
    out, later = [], []
    with db() as c:
        mine = {r[0] for r in c.execute("SELECT item_id FROM skips WHERE teacher=?", (teacher,))}
        theirs = {r[0] for r in c.execute("SELECT item_id FROM skips WHERE teacher!=?", (teacher,))}
        for r in c.execute("SELECT * FROM items ORDER BY rank"):
            ans = _answered(c, r["id"], teacher)
            if len(ans) < 2:
                d = _row(r)
                d["answered"] = ans
                d["left_by_other"] = r["id"] in theirs
                d["skipped_by_me"] = r["id"] in mine
                (later if r["id"] in mine else out).append(d)
                if len(out) >= limit:
                    break
    return (out + later)[:limit]


def skip_item(item_id: str, teacher: str):
    """The teacher is not sure and leaves the chat for someone else. Their answers on it stay out of the export until they answer it for real."""
    if not get_item(item_id):
        raise LookupError("no such item")
    with db() as c:
        c.execute("INSERT OR REPLACE INTO skips VALUES(?,?,?)", (item_id, teacher.lower(), int(time.time())))


def unskip_item(item_id: str, teacher: str) -> bool:
    with db() as c:
        return c.execute("DELETE FROM skips WHERE item_id=? AND teacher=?", (item_id, teacher.lower())).rowcount > 0


def progress(teacher: str) -> dict:
    with db() as c:
        total = c.execute("SELECT COUNT(*) FROM items").fetchone()[0]
        done = c.execute("SELECT COUNT(*) FROM (SELECT item_id FROM answers WHERE teacher=? GROUP BY item_id HAVING COUNT(*)=2)", (teacher,)).fetchone()[0]
        dis = c.execute("SELECT COUNT(*) FROM items WHERE blocks!='[]'").fetchone()[0]
    return {"total": total, "done": done, "left": total - done, "disagreements": dis}


# ---- answers
def clean_own(own, n: int, block: str) -> dict:
    """The marks a teacher picked. T, I, E in that order on later messages each; Toxic and High Risk on any messages."""
    own = own or {}
    out: dict = {}
    for k in KINDS[block]:
        v = own.get(k)
        if block == "tie":
            if v is None:
                continue
            if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v < n:
                raise ValueError(f"{k} is outside the chat")
            out[k] = v
        else:
            v = v or []
            if not isinstance(v, list) or any((not isinstance(x, int)) or isinstance(x, bool) or not 0 <= x < n for x in v):
                raise ValueError(f"{k} is outside the chat")
            out[k] = sorted(set(v))
    if block == "tie" and not R.in_order(out):
        raise ValueError("the order is always T, I, E")
    if block == "tie":
        used = {out[k] for k in R.MARKS if k in out}
        for k in R.MARKS:      # each of T, I, E and B can repeat while the chat goes back and forth; the first one is the mark, the later ones are k_more
            more = own.get(k + "_more") or []
            if not more:
                continue
            if k not in out:
                raise ValueError(f"more {k} marks need a first {k}")
            if not isinstance(more, list) or any((not isinstance(x, int)) or isinstance(x, bool) or not 0 <= x < n for x in more):
                raise ValueError(f"{k} is outside the chat")
            more = sorted(set(more))
            if used & set(more) or any(x <= out[k] for x in more):
                raise ValueError(f"another {k} must sit on its own message, after the first {k}")
            used |= set(more)
            out[k + "_more"] = more
    return out


def save_answer(item_id: str, block: str, teacher: str, choice: str, own=None, ms: int = 0):
    if block not in BLOCKS:
        raise ValueError("unknown block")
    if choice not in CHOICES:
        raise ValueError("unknown choice")
    it = get_item(item_id)
    if not it:
        raise LookupError("no such item")
    n = len(it["messages"])
    if choice in ("a", "b") and block == "tie" and not R.in_order(it[choice]):
        raise ValueError("that reading breaks the T, I, E order: mark it yourself")
    stored = None
    if choice == "n":
        stored = json.dumps(clean_own(own, n, block))
    with db() as c:
        c.execute("INSERT OR REPLACE INTO answers VALUES(?,?,?,?,?,?,?)", (item_id, block, teacher.lower(), choice, stored, max(0, min(int(ms or 0), 3_600_000)), int(time.time())))
        c.execute("DELETE FROM skips WHERE item_id=? AND teacher=?", (item_id, teacher.lower()))      # answering it for real ends the "not sure"


def undo_answer(item_id: str, block: str, teacher: str) -> bool:
    with db() as c:
        return c.execute("DELETE FROM answers WHERE item_id=? AND block=? AND teacher=?", (item_id, block, teacher.lower())).rowcount > 0


# ---- export (training happens on the owner's Mac)
def truth(item: dict, block: str, choice: str, own: dict | None) -> dict:
    kinds = KINDS[block]
    if choice == "a":
        src = item["a"]
    elif choice == "b":
        src = item["b"]
    elif choice == "n":
        src = own or {}
    else:
        src = {}
    out = {k: src.get(k, [] if k in R.EXTRA else None) for k in kinds}
    if block == "tie":
        for k in R.MARKS:
            if src.get(k + "_more"):
                out[k + "_more"] = sorted(src[k + "_more"])
    return out


def export_rows(held_out: bool) -> list[dict]:
    """One row per item and block, the latest answer winning. Training takes held_out=False, the check takes held_out=True. Only real chats with consent leave."""
    rows = []
    with db() as c:
        for r in c.execute("SELECT * FROM items WHERE held_out=? AND (source='sample' OR consent=1) ORDER BY rank", (int(held_out),)):
            it = _row(r)
            for block in BLOCKS:
                a = c.execute("SELECT choice, own, teacher, ts, ms FROM answers WHERE item_id=? AND block=? AND teacher NOT IN (SELECT teacher FROM skips WHERE item_id=?) ORDER BY ts DESC", (it["id"], block, it["id"])).fetchall()
                if not a:
                    continue
                last = a[0]
                own = json.loads(last["own"]) if last["own"] else None
                rows.append({"id": it["id"], "block": block, "source": it["source"], "held_out": it["held_out"], "messages": it["messages"],
                             "target": truth(it, block, last["choice"], own), "choice": last["choice"], "readers": [it["reader_a"], it["reader_b"]],
                             "reader_marks": [{k: it["a"].get(k) for k in KINDS[block]}, {k: it["b"].get(k) for k in KINDS[block]}],
                             "answers": len(a), "decision_ms": last["ms"]})
    return rows
