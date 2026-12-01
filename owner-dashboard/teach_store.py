"""Teaching data. A separate SQLite file (teach.db), because this holds chat text and the main database does not.
Logins stay in the main database; this file only knows e-mail addresses of teachers.

An item is one chat with two readings (reader a and reader b) of the five marks: T, I, E (block "tie") and Toxic, High Risk (block "th").
A teacher answers each block that has a difference: a (reader a is right), b (reader b is right), n (my own marks) or z (none).
Real chats are stored with people masked as P1, P2 and only with the consent flag."""
from __future__ import annotations
import contextlib, json, os, re, sqlite3, time
import config
import namepseudo as NP
import teach_patterns as P
import teach_reading as R

PATH = os.environ.get("HERMIT_TEACH_DB") or os.path.join(config.DATA, "teach.db")
BLOCKS = ("tie", "th")
KINDS = {"tie": R.MARKS, "th": R.EXTRA}
CHOICES = ("a", "b", "n", "z")
SOURCES = ("sample", "real")
MAX_MSG = 60
MAX_TEXT = 600


# ---- language: the first teaching round is in English only (owner request, 2026-11-25)
_EN = frozenset("the a an and is are was were you your i me my it that this to of in on for with not no yes do does did have has be but so if what why how who can will just like get got dont don't im i'm its it's we they he she them then than there here out up now ok okay lol gg ez noob stop bye hi hey thanks sorry please fine whatever".split())
_OTHER = frozenset(("znowu zawsze nie jest sie ze przepraszam mam masz ty ja tak dzien bardzo juz dlaczego czemu dziekuje zapomnialas mialam o jak to na do co "
                    "otra vez llegas tarde habia mucho siempre tienes una excusa puedes enviarme el archivo claro un momento gracias recibi que es muy los las por para pero "
                    "du hast schon wieder nicht ich war immer bin ist und der die das ein eine mit bitte danke aber warum wie "
                    "tu es vous nous pas est je suis une des les sur pour avec mais dans toujours encore merci "
                    "voce nao uma muito sempre obrigado porque ainda esta sao "
                    "non sei sono grazie perche sempre sei molto ancora "
                    "niet een het ik jij je dat maar altijd weer ook bent").split())
_DIAC = re.compile("[\u00c0-\u024f\u00bf\u00a1]")


def detect_lang(messages: list[dict]) -> str:
    """'en' or 'other'. A small word-share check: enough to keep the first teaching round in English, not a language classifier."""
    words = [w for m in messages for w in re.findall(r"[a-zA-Z\u00c0-\u024f']+", str(m.get("text", "")).lower())]
    text = " ".join(str(m.get("text", "")) for m in messages)
    if not words:
        return "en"
    nonlatin = sum(1 for ch in text if ord(ch) > 0x24F)
    if nonlatin > 0.2 * max(1, len(text)):
        return "other"
    en = sum(w in _EN for w in words) / len(words)
    oth = sum(w in _OTHER for w in words) / len(words)
    dia = len(_DIAC.findall(text))
    if en >= 0.15 and oth < 0.25:
        return "en"
    return "other" if (oth >= 0.12 or dia >= 2) else "en"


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
    CREATE TABLE IF NOT EXISTS raters(email TEXT PRIMARY KEY, rid TEXT NOT NULL UNIQUE, created INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS pattern_answers(item_id TEXT NOT NULL REFERENCES items(id) ON DELETE CASCADE, teacher TEXT NOT NULL, patterns TEXT NOT NULL,
        ms INTEGER NOT NULL DEFAULT 0, ts INTEGER NOT NULL, PRIMARY KEY(item_id, teacher));
    """)
    for col, ddl in (("stages", "TEXT NOT NULL DEFAULT '[]'"), ("lang", "TEXT NOT NULL DEFAULT ''"),
                     ("gold", "TEXT"),                                          # the owner's known answer (calibration items); never sent to raters
                     ("suggestions", "TEXT NOT NULL DEFAULT '[]'")):
        if col not in {r[1] for r in c.execute("PRAGMA table_info(items)")}:
            try:
                c.execute(f"ALTER TABLE items ADD COLUMN {col} {ddl}")
            except sqlite3.OperationalError as e:                               # two threads or processes set up the same file at once: the other one added the column first
                if "duplicate column name" not in str(e):
                    raise
    c.execute("CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT NOT NULL)")
    _migrate_raters(c)
    for r in c.execute("SELECT id, messages FROM items WHERE lang=''").fetchall():          # older items get their language once
        c.execute("UPDATE items SET lang=? WHERE id=?", (detect_lang(json.loads(r["messages"])), r["id"]))
    c.commit()
    return c


def _migrate_raters(c):
    """Every person who ever taught gets a rater ID (RTR-001, RTR-002 ...), in the order they first appeared. Answers keep their e-mail key, so nothing is lost."""
    rows = c.execute("""SELECT email, MIN(ts) ts FROM (SELECT email, added ts FROM teachers UNION ALL SELECT teacher, ts FROM answers UNION ALL SELECT teacher, ts FROM skips
                        UNION ALL SELECT teacher, ts FROM pattern_answers) WHERE email NOT IN (SELECT email FROM raters) GROUP BY email ORDER BY ts, email""").fetchall()
    for r in rows:
        _rid(c, r["email"], r["ts"])


def _rid(c, email: str, ts: int | None = None) -> str:
    email = email.lower()
    for _ in range(5):
        r = c.execute("SELECT rid FROM raters WHERE email=?", (email,)).fetchone()
        if r:
            return r["rid"]
        n = c.execute("SELECT COALESCE(MAX(CAST(SUBSTR(rid, 5) AS INTEGER)), 0) FROM raters").fetchone()[0] + 1
        try:
            c.execute("INSERT INTO raters VALUES(?,?,?)", (email, f"RTR-{n:03d}", ts or int(time.time())))
        except sqlite3.IntegrityError:
            continue
    raise RuntimeError("could not give a rater ID")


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
        _rid(c, email)

def remove_teacher(email: str):
    with db() as c:
        c.execute("DELETE FROM teachers WHERE email=?", (email.lower(),))

def is_teacher(email: str) -> bool:
    with db() as c:
        return bool(c.execute("SELECT 1 FROM teachers WHERE email=?", (email.lower(),)).fetchone())

def teachers() -> list[str]:
    with db() as c:
        return [r["email"] for r in c.execute("SELECT email FROM teachers ORDER BY email")]


# ---- raters: a stable ID per person. The e-mail stays in this file and is never exported or shown to other raters.
def rater_id(email: str) -> str:
    with db() as c:
        return _rid(c, email)


def rater_table() -> list[dict]:
    """Every rater ever, oldest ID first: {rater_id, email, invited}. Owner use only. invited means the person is on the invited list now (the owner rates without being invited)."""
    with db() as c:
        inv = {r[0] for r in c.execute("SELECT email FROM teachers")}
        return [{"rater_id": r["rid"], "email": r["email"], "invited": r["email"] in inv} for r in c.execute("SELECT rid, email FROM raters ORDER BY rid")]


def rid_map() -> dict:
    with db() as c:
        return {r["email"]: r["rid"] for r in c.execute("SELECT email, rid FROM raters")}


# ---- items
def roster() -> dict:
    """The owner's name roster (names, nicknames, call signs, roles -> labels), kept in a local file that is never committed: HERMIT_NAME_ROSTER, else data/name_roster.json. Empty when there is none.
    A file that is named but unreadable is an error: the names must not slip through because of a typo."""
    named = os.environ.get(NP.ROSTER_ENV)
    path = named or os.path.join(config.DATA, "name_roster.json")
    if not named and not os.path.exists(path):
        return {}
    return NP.load_roster(path)


def mask_who_report(messages: list[dict]) -> tuple[list[dict], dict]:
    """People become P1, P2 ... in order of first appearance (or the label the roster gives them), and the names inside the text are replaced (namepseudo.py): the sender names, and the roster.
    Returns (messages, {"replacements": n, "candidates": ..., counts only}). The replacement is made on the whole text, then the text is cut to MAX_TEXT."""
    out, rep = NP.mask_messages([{"who": str(m.get("who", "")), "text": str(m.get("text", "")), "t": m.get("t", "")} for m in messages], roster())
    for m in out:
        m["text"] = m["text"][:MAX_TEXT]; m["t"] = str(m.get("t", ""))[:8]
    return out, NP.summary(rep["replacements"], NP.residual_counts(m["text"] for m in out))


def mask_who(messages: list[dict]) -> list[dict]:
    return mask_who_report(messages)[0]


_SCRUBBERS: dict = {}


def scrub(messages: list[dict]) -> list[dict]:
    """What is shown or exported: the roster applied once more to a stored chat, so a name added to the roster later is also gone from chats stored earlier. Nothing is written back."""
    r = roster()
    if not r:
        return messages
    key = json.dumps(r, sort_keys=True)
    if key not in _SCRUBBERS:
        _SCRUBBERS.clear(); _SCRUBBERS[key] = NP.build([], r)
    rep = _SCRUBBERS[key]
    return [{**m, "text": rep.replace(m["text"])} if isinstance(m.get("text"), str) else m for m in messages]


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
             consent: bool = False, pattern: str | None = None, rank: int | None = None, stages: list | None = None,
             suggestions: list | None = None, gold: dict | None = None, report: dict | None = None) -> bool:
    """Returns False when the item is already there. Real chats need consent and are masked here, whatever the caller did.
    report: when a dict, it gets the counts of names replaced and names left (namepseudo.summary). suggestions: what a reader said about the pattern, [{reader, pattern, why}]. gold: the owner's known answer for a calibration item (see clean_gold)."""
    if source not in SOURCES:
        raise ValueError("source must be sample or real")
    if source == "real" and not consent:
        raise ValueError("real chats need the consent flag")
    if not isinstance(item_id, str) or not 1 <= len(item_id) <= 64 or not all(ch.isalnum() or ch in "-_." for ch in item_id):
        raise ValueError("bad item id")
    if not 2 <= len(messages) <= MAX_MSG:
        raise ValueError(f"a chat has 2 to {MAX_MSG} messages")
    if source == "real":
        msgs, counts = mask_who_report(messages)
        if report is not None:
            report.update(counts)
    else:
        msgs = [{"who": str(m.get("who", ""))[:12], "text": str(m.get("text", ""))[:MAX_TEXT], "t": str(m.get("t", ""))[:8]} for m in messages]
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
        c.execute("INSERT INTO items(id,source,consent,messages,reader_a,reader_b,a,b,pattern,blocks,held_out,rank,created,stages,lang,suggestions,gold) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (item_id, source, int(bool(consent)), json.dumps(msgs), reader_a, reader_b, json.dumps(a), json.dumps(b), pattern,
                   json.dumps(blocks), int(R.held_out(item_id)), rank, int(time.time()), json.dumps(stages), detect_lang(msgs),
                   json.dumps(P.clean_suggestions(suggestions)), json.dumps(clean_gold(gold, n)) if gold else None))
    return True


def clean_gold(gold, n: int) -> dict:
    """The owner's known answer for a chat of n messages: {tie: {T, I, E, B}, th: {tox, hr}, pattern: 'none' | [keys]}. Marks are message positions from 0."""
    if not isinstance(gold, dict):
        raise ValueError("gold must be an object")
    out = {"tie": clean_own(gold.get("tie"), n, "tie"), "th": clean_own(gold.get("th"), n, "th")}
    if gold.get("pattern") is not None:
        out["pattern"] = P.clean(gold["pattern"])
    return out


def gold_from_answers(item_id: str, teacher: str) -> dict:
    """The known answer taken from one person's own answers on the chat (the owner's): both blocks must be answered; the pattern comes along when they gave one."""
    it = get_item(item_id)
    if not it:
        raise LookupError("no such item")
    with db() as c:
        ans = {r["block"]: truth(it, r["block"], r["choice"], json.loads(r["own"]) if r["own"] else None)
               for r in c.execute("SELECT block, choice, own FROM answers WHERE item_id=? AND teacher=?", (item_id, teacher.lower()))}
        pat = _my_pattern(c, item_id, teacher)
    if set(ans) != set(BLOCKS):
        raise ValueError("Answer both blocks on this chat first, then use your answers as the known answer.")
    gold = {"tie": {k: v for k, v in ans["tie"].items() if v is not None and v != []}, "th": ans["th"]}
    if pat is not None:
        gold["pattern"] = pat
    return gold


def set_gold(item_id: str, gold: dict | None):
    """Makes an item a known-answer item (or an ordinary one again with None). Gold items leave the training and held-out files."""
    it = get_item(item_id)
    if not it:
        raise LookupError("no such item")
    with db() as c:
        c.execute("UPDATE items SET gold=? WHERE id=?", (json.dumps(clean_gold(gold, len(it["messages"]))) if gold else None, item_id))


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
    if d.get("source") == "real":
        d["messages"] = scrub(d["messages"])
    d["suggestions"] = json.loads(d.get("suggestions") or "[]")
    d["gold"] = json.loads(d["gold"]) if d.get("gold") else None
    d["held_out"] = bool(d["held_out"])
    return d


def get_item(item_id: str) -> dict | None:
    with db() as c:
        r = c.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
        return _row(r) if r else None


def _answered(c, item_id, teacher):
    return {r["block"]: {"choice": r["choice"], "own": json.loads(r["own"]) if r["own"] else None}
            for r in c.execute("SELECT block, choice, own FROM answers WHERE item_id=? AND teacher=?", (item_id, teacher))}


def get_setting(key: str, default: str = "") -> str:
    with db() as c:
        r = c.execute("SELECT v FROM settings WHERE k=?", (key,)).fetchone()
    return r["v"] if r else default


def set_setting(key: str, value: str):
    with db() as c:
        c.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (key, str(value)))


def english_only() -> bool:
    """The first teaching round is in English only. The owner can switch it off in the owner tools."""
    return get_setting("english_only", "1") == "1"


def queue_for(teacher: str, limit: int = 1) -> list[dict]:
    """Items in rank order that the teacher has not finished. Differing blocks must be answered; agreed blocks are folded but still asked.
    A chat the teacher left for someone else waits at the end of their own queue; the other teachers see it in its normal place."""
    teacher = teacher.lower()
    out, later = [], []
    with db() as c:
        mine = {r[0] for r in c.execute("SELECT item_id FROM skips WHERE teacher=?", (teacher,))}
        theirs = {r[0] for r in c.execute("SELECT item_id FROM skips WHERE teacher!=?", (teacher,))}
        en_only = c.execute("SELECT v FROM settings WHERE k='english_only'").fetchone()
        en_only = (en_only["v"] if en_only else "1") == "1"
        for r in c.execute("SELECT * FROM items ORDER BY (lang='en') DESC, rank"):          # English chats first, always
            if en_only and r["lang"] != "en":
                continue
            ans = _answered(c, r["id"], teacher)
            if len(ans) < 2:
                d = _row(r)
                d["answered"] = ans
                d["my_pattern"] = _my_pattern(c, r["id"], teacher)
                d["left_by_other"] = r["id"] in theirs
                d["skipped_by_me"] = r["id"] in mine
                (later if r["id"] in mine else out).append(d)
                if len(out) >= limit:
                    break
    return (out + later)[:limit]


def list_for(teacher: str) -> list[dict]:
    """Every chat the teacher can reach, in the order the queue serves them, with how far the teacher got: done (both blocks answered), partial or new. For moving back and forth without deleting anything."""
    teacher = teacher.lower()
    out, tail = [], []
    with db() as c:
        en_only = c.execute("SELECT v FROM settings WHERE k='english_only'").fetchone()
        en_only = (en_only["v"] if en_only else "1") == "1"
        mine = {r[0] for r in c.execute("SELECT item_id FROM skips WHERE teacher=?", (teacher,))}
        got = {}
        for r in c.execute("SELECT item_id, COUNT(*) n FROM answers WHERE teacher=? GROUP BY item_id", (teacher,)):
            got[r["item_id"]] = r["n"]
        for r in c.execute("SELECT id, blocks, lang FROM items ORDER BY (lang='en') DESC, rank"):
            if en_only and r["lang"] != "en":
                continue
            n = got.get(r["id"], 0)
            row = {"id": r["id"], "state": "done" if n >= 2 else "partial" if n == 1 else "new", "skipped": r["id"] in mine, "differ": r["blocks"] != "[]"}
            (tail if r["id"] in mine and n < 2 else out).append(row)
    return out + tail


def item_for(teacher: str, item_id: str) -> dict | None:
    """One chat with this teacher's own answers on it (any chat, answered or not)."""
    with db() as c:
        r = c.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
        if not r:
            return None
        d = _row(r)
        d["answered"] = _answered(c, item_id, teacher.lower())
        d["my_pattern"] = _my_pattern(c, item_id, teacher.lower())
        d["left_by_other"] = bool(c.execute("SELECT 1 FROM skips WHERE item_id=? AND teacher!=?", (item_id, teacher.lower())).fetchone())
        d["skipped_by_me"] = bool(c.execute("SELECT 1 FROM skips WHERE item_id=? AND teacher=?", (item_id, teacher.lower())).fetchone())
    return d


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
        en_only = c.execute("SELECT v FROM settings WHERE k='english_only'").fetchone()
        en_only = (en_only["v"] if en_only else "1") == "1"
        where = " WHERE lang='en'" if en_only else ""
        total = c.execute("SELECT COUNT(*) FROM items" + where).fetchone()[0]
        hidden = c.execute("SELECT COUNT(*) FROM items WHERE lang!='en'").fetchone()[0] if en_only else 0
        done = c.execute("SELECT COUNT(*) FROM (SELECT item_id FROM answers WHERE teacher=? AND item_id IN (SELECT id FROM items" + where + ") GROUP BY item_id HAVING COUNT(*)=2)", (teacher,)).fetchone()[0]
        dis = c.execute("SELECT COUNT(*) FROM items" + (where + " AND" if where else " WHERE") + " blocks!='[]'").fetchone()[0]
    return {"total": total, "done": done, "left": total - done, "disagreements": dis, "english_only": en_only, "other_languages_hidden": hidden}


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
        for k in ("T", "B"):
            if own.get(k + "_more"):
                raise ValueError(f"{k} can be marked once")
        taken = {out[k] for k in ("T", "B") if k in out}          # T and B sit alone; I and E can share a message, and both can be marked again
        for k in ("I", "E"):
            more = own.get(k + "_more") or []
            if not more:
                continue
            if k not in out:
                raise ValueError(f"more {k} marks need a first {k}")
            if not isinstance(more, list) or any((not isinstance(x, int)) or isinstance(x, bool) or not 0 <= x < n for x in more):
                raise ValueError(f"{k} is outside the chat")
            more = sorted(set(more))
            if taken & set(more) or any(x <= out[k] for x in more):
                raise ValueError(f"another {k} must come after the first {k} and not on the message of T or B")
            out[k + "_more"] = more
    return out


def _my_pattern(c, item_id: str, teacher: str):
    """This rater's pattern answer on the item: None (not answered), 'none' or a list of keys."""
    r = c.execute("SELECT patterns FROM pattern_answers WHERE item_id=? AND teacher=?", (item_id, teacher.lower())).fetchone()
    return json.loads(r["patterns"]) if r else None


def has_tie(marks: dict) -> bool:
    """A pattern needs a T, an I and an E. A single message is a mark, not a pattern."""
    return all(marks.get(k) is not None for k in ("T", "I", "E"))


def _pattern_ok(c, it: dict, teacher: str) -> bool:
    """True when this rater's own answer on the marks block has all of T, I and E."""
    r = c.execute("SELECT choice, own FROM answers WHERE item_id=? AND block='tie' AND teacher=?", (it["id"], teacher.lower())).fetchone()
    if not r:
        return False
    return has_tie(truth(it, "tie", r["choice"], json.loads(r["own"]) if r["own"] else None))


def pattern_ok(item_id: str, teacher: str) -> bool:
    it = get_item(item_id)
    if not it:
        return False
    with db() as c:
        return _pattern_ok(c, it, teacher)


def save_pattern(item_id: str, teacher: str, patterns, ms: int = 0):
    """The rater names the patterns the chat shows ('none' or a list of library keys). Only when their own marks have a T, an I and an E."""
    stored = P.clean(patterns)
    it = get_item(item_id)
    if not it:
        raise LookupError("no such item")
    with db() as c:
        if not _pattern_ok(c, it, teacher):
            raise ValueError("A pattern needs a T, an I and an E. Mark them first.")
        c.execute("INSERT OR REPLACE INTO pattern_answers VALUES(?,?,?,?,?)", (item_id, teacher.lower(), json.dumps(stored), max(0, min(int(ms or 0), 3_600_000)), int(time.time())))
        c.execute("DELETE FROM skips WHERE item_id=? AND teacher=?", (item_id, teacher.lower()))


def undo_pattern(item_id: str, teacher: str) -> bool:
    with db() as c:
        return c.execute("DELETE FROM pattern_answers WHERE item_id=? AND teacher=?", (item_id, teacher.lower())).rowcount > 0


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
        _rid(c, teacher)
        c.execute("INSERT OR REPLACE INTO answers VALUES(?,?,?,?,?,?,?)", (item_id, block, teacher.lower(), choice, stored, max(0, min(int(ms or 0), 3_600_000)), int(time.time())))
        c.execute("DELETE FROM skips WHERE item_id=? AND teacher=?", (item_id, teacher.lower()))      # answering it for real ends the "not sure"
        if block == "tie" and not _pattern_ok(c, it, teacher):                                      # the marks changed: a pattern needs a T, an I and an E
            c.execute("DELETE FROM pattern_answers WHERE item_id=? AND teacher=?", (item_id, teacher.lower()))


def undo_answer(item_id: str, block: str, teacher: str) -> bool:
    with db() as c:
        gone = c.execute("DELETE FROM answers WHERE item_id=? AND block=? AND teacher=?", (item_id, block, teacher.lower())).rowcount > 0
        if block == "tie":
            c.execute("DELETE FROM pattern_answers WHERE item_id=? AND teacher=?", (item_id, teacher.lower()))
        return gone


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
    """One row per item and block, the latest answer winning. Training takes held_out=False, the check takes held_out=True. Only real chats with consent leave.
    Known-answer (gold) items stay out. The first eleven fields never change; rater_ids (the rater of each answer, newest first, as many as `answers`) and
    patterns (every rater's pattern answer: {rater_id, patterns: 'none' or a list of keys}) are added. E-mail addresses never leave."""
    rows = []
    with db() as c:
        rid = {r["email"]: r["rid"] for r in c.execute("SELECT email, rid FROM raters")}
        skipped = "SELECT teacher FROM skips WHERE item_id=?"
        for r in c.execute("SELECT * FROM items WHERE held_out=? AND gold IS NULL AND (source='sample' OR consent=1) ORDER BY rank", (int(held_out),)):
            it = _row(r)
            pats = [{"rater_id": rid.get(p["teacher"], ""), "patterns": json.loads(p["patterns"])} for p in
                    c.execute(f"SELECT teacher, patterns FROM pattern_answers WHERE item_id=? AND teacher NOT IN ({skipped}) ORDER BY ts DESC", (it["id"], it["id"]))]
            for block in BLOCKS:
                a = c.execute(f"SELECT choice, own, teacher, ts, ms FROM answers WHERE item_id=? AND block=? AND teacher NOT IN ({skipped}) ORDER BY ts DESC", (it["id"], block, it["id"])).fetchall()
                if not a:
                    continue
                last = a[0]
                own = json.loads(last["own"]) if last["own"] else None
                rows.append({"id": it["id"], "block": block, "source": it["source"], "held_out": it["held_out"], "messages": it["messages"],
                             "target": truth(it, block, last["choice"], own), "choice": last["choice"], "readers": [it["reader_a"], it["reader_b"]],
                             "reader_marks": [{k: it["a"].get(k) for k in KINDS[block]}, {k: it["b"].get(k) for k in KINDS[block]}],
                             "answers": len(a), "decision_ms": last["ms"],
                             "rater_ids": [rid.get(x["teacher"], "") for x in a], "patterns": pats,
                             "teacher_answers": [{"rater": rid.get(x["teacher"], ""), "target": truth(it, block, x["choice"], json.loads(x["own"]) if x["own"] else None)} for x in a]})
    return rows
