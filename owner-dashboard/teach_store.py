"""Teaching data. A separate SQLite file (teach.db), because this holds chat text and the main database does not.
Logins stay in the main database; this file only knows e-mail addresses of teachers.

An item is one chat with two readings (reader a and reader b) of the five marks: T, I, E (block "tie") and Toxic, High Risk (block "th").
A teacher answers each block that has a difference: a (reader a is right), b (reader b is right), n (my own marks) or z (none).
Real chats are stored with people masked as P1, P2 and only with the consent flag."""
from __future__ import annotations
import contextlib, json, os, re, sqlite3, time
import atrest
import config
import namepseudo as NP
import teach_patterns as P
import teach_reading as R

PATH = os.environ.get("HERMIT_TEACH_DB") or os.path.join(config.DATA, "teach.db")
BLOCKS = ("tie", "th")
KINDS = {"tie": R.MARKS, "th": R.EXTRA}
CHOICES = ("a", "b", "n", "z")
SOURCES = ("sample", "real")
# How an answer was given (recorded in answer_history and exported). play_blind: Teach Play, the readers' marks hidden until the reveal.
# play_after_reveal: a Play rater switched to a reader's answer after the reveal (seen the AI, so not blind).
# desk_ai_shown: the desktop rating screen, which shows both readings before the rater answers. unknown: an older client that sent no mode.
MODES = ("play_blind", "play_after_reveal", "desk_ai_shown", "unknown")
HISTORY_ACTIONS = ("answer", "undo", "freeze", "drop")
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
    CREATE TABLE IF NOT EXISTS track_answers(item_id TEXT NOT NULL REFERENCES items(id) ON DELETE CASCADE, teacher TEXT NOT NULL, tracks TEXT NOT NULL,
        ms INTEGER NOT NULL DEFAULT 0, ts INTEGER NOT NULL, PRIMARY KEY(item_id, teacher));
    CREATE TABLE IF NOT EXISTS rater_agreements(email TEXT NOT NULL, ts INTEGER NOT NULL, version TEXT NOT NULL, PRIMARY KEY(email, version));
    CREATE TABLE IF NOT EXISTS answer_history(id INTEGER PRIMARY KEY AUTOINCREMENT, item_id TEXT NOT NULL, block TEXT NOT NULL, teacher TEXT NOT NULL,
        action TEXT NOT NULL CHECK(action IN ('answer','undo','freeze','drop')), choice TEXT, own TEXT, target TEXT, ms INTEGER NOT NULL DEFAULT 0, ts INTEGER NOT NULL,
        mode TEXT NOT NULL DEFAULT 'unknown', taxonomy_version TEXT);
    CREATE INDEX IF NOT EXISTS ix_history_item ON answer_history(item_id, block, teacher);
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
    c.execute("CREATE TABLE IF NOT EXISTS research(id TEXT PRIMARY KEY, project INTEGER NOT NULL, held_out INTEGER NOT NULL, body TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS rater_pools(email TEXT NOT NULL, pool TEXT NOT NULL, PRIMARY KEY(email, pool))")
    _migrate_raters(c)
    _migrate_pools(c)
    for r in c.execute("SELECT id, messages FROM items WHERE lang=''").fetchall():          # older items get their language once
        try: c.execute("UPDATE items SET lang=? WHERE id=?", (detect_lang(json.loads(atrest.dec_text(r["messages"]))), r["id"]))
        except atrest.Locked: continue
    c.commit()
    return c


def _migrate_raters(c):
    """Every person who ever taught gets a rater ID (RTR-001, RTR-002 ...), in the order they first appeared. Answers keep their e-mail key, so nothing is lost."""
    rows = c.execute("""SELECT email, MIN(ts) ts FROM (SELECT email, added ts FROM teachers UNION ALL SELECT teacher, ts FROM answers UNION ALL SELECT teacher, ts FROM skips
                        UNION ALL SELECT teacher, ts FROM pattern_answers UNION ALL SELECT teacher, ts FROM track_answers) WHERE email NOT IN (SELECT email FROM raters) GROUP BY email ORDER BY ts, email""").fetchall()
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
def add_teacher(email: str, by: str, pools=None):
    """pools: the pools to grant (set exactly). None: a new person gets the practice chats only; a person who already has pools keeps them."""
    with db() as c:
        c.execute("INSERT OR IGNORE INTO teachers VALUES(?,?,?)", (email.lower(), int(time.time()), by))
        _rid(c, email)
        if pools is not None:
            _set_pools(c, email, pools)
        elif not c.execute("SELECT 1 FROM rater_pools WHERE email=?", (email.lower(),)).fetchone():
            c.execute("INSERT OR IGNORE INTO rater_pools VALUES(?,?)", (email.lower(), "sample"))

def remove_teacher(email: str):
    with db() as c:
        c.execute("DELETE FROM teachers WHERE email=?", (email.lower(),))
        c.execute("DELETE FROM rater_pools WHERE email=?", (email.lower(),))        # a person who is removed and invited again starts with the practice chats only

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
        pl = {}
        for r in c.execute("SELECT email, pool FROM rater_pools ORDER BY pool"):
            pl.setdefault(r["email"], []).append(r["pool"])
        ans = {r[0]: r[1] for r in c.execute("SELECT teacher, COUNT(DISTINCT item_id) FROM answers GROUP BY teacher")}
        return [{"rater_id": r["rid"], "email": r["email"], "invited": r["email"] in inv, "pools": pl.get(r["email"], []), "answered": ans.get(r["email"], 0)}
                for r in c.execute("SELECT rid, email FROM raters ORDER BY rid")]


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
    react = R.clean_react(m.get("T_react"), n, out.get("T"))          # a reader may carry T-prime too (none does yet); stored beside the five marks, never part of diffs()
    if react:
        out["T_react"] = react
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
                  (item_id, source, int(bool(consent)), atrest.enc_text(json.dumps(msgs)), reader_a, reader_b, json.dumps(a), json.dumps(b), pattern,
                   json.dumps(blocks), int(R.held_out(item_id)), rank, int(time.time()), json.dumps(stages), detect_lang(msgs),
                   atrest.enc_text(json.dumps(P.clean_suggestions(suggestions))), json.dumps(clean_gold(gold, n)) if gold else None))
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
                _history(c, item_id, r["block"], r["teacher"], "drop", r["choice"], None, None)
                dropped += 1
                continue
            c.execute("UPDATE answers SET choice='n', own=? WHERE item_id=? AND block=? AND teacher=?", (json.dumps(own), item_id, r["block"], r["teacher"]))
            _history(c, item_id, r["block"], r["teacher"], "freeze", "n", own, own)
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
    d["messages"] = atrest.dec_text(d["messages"])
    for k in ("messages", "a", "b", "blocks", "stages"):
        d[k] = json.loads(d[k])
    if d.get("source") == "real":
        d["messages"] = scrub(d["messages"])
    d["suggestions"] = json.loads(atrest.dec_text(d.get("suggestions") or "[]"))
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


def real_first() -> bool:
    """True when the owner wants real chats (the ones added from files) before the sample chats. Default off."""
    return get_setting("real_first", "0") == "1"


def _order(c) -> str:
    """The ORDER BY of the queue: English chats first always; with real_first the real chats come before the sample chats inside each language group."""
    on = c.execute("SELECT v FROM settings WHERE k='real_first'").fetchone()
    return "(lang='en') DESC, (source='real') DESC, rank" if on and on["v"] == "1" else "(lang='en') DESC, rank"


def english_only() -> bool:
    """The first teaching round is in English only. The owner can switch it off in the owner tools."""
    return get_setting("english_only", "1") == "1"


def queue_for(teacher: str, limit: int = 1, pools=None, product: str | None = None) -> list[dict]:
    """Items in rank order that the teacher has not finished. Differing blocks must be answered; agreed blocks are folded but still asked.
    A chat the teacher left for someone else waits at the end of their own queue; the other teachers see it in its normal place."""
    teacher = teacher.lower()
    out, later = [], []
    with db() as c:
        mine = {r[0] for r in c.execute("SELECT item_id FROM skips WHERE teacher=?", (teacher,))}
        theirs = {r[0] for r in c.execute("SELECT item_id FROM skips WHERE teacher!=?", (teacher,))}
        en_only = c.execute("SELECT v FROM settings WHERE k='english_only'").fetchone()
        en_only = (en_only["v"] if en_only else "1") == "1"
        for r in c.execute("SELECT * FROM items ORDER BY " + _order(c)):          # English chats first, always
            if en_only and r["lang"] != "en":
                continue
            if pools is not None and pool_of(r["id"], r["source"]) not in pools:
                continue
            if product and product_of(r["id"]) != product:
                continue
            ans = _answered(c, r["id"], teacher)
            if len(ans) < 2:
                d = _row(r)
                d["answered"] = ans
                d["my_pattern"] = _my_pattern(c, r["id"], teacher)
                d["my_tracks"] = _my_tracks(c, r["id"], teacher)
                d["left_by_other"] = r["id"] in theirs
                d["skipped_by_me"] = r["id"] in mine
                (later if r["id"] in mine else out).append(d)
                if len(out) >= limit:
                    break
    return (out + later)[:limit]


def list_for(teacher: str, pools=None, product: str | None = None) -> list[dict]:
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
        for r in c.execute("SELECT id, blocks, lang, source FROM items ORDER BY " + _order(c)):
            if en_only and r["lang"] != "en":
                continue
            if pools is not None and pool_of(r["id"], r["source"]) not in pools:
                continue
            if product and product_of(r["id"]) != product:
                continue
            n = got.get(r["id"], 0)
            row = {"id": r["id"], "state": "done" if n >= 2 else "partial" if n == 1 else "new", "skipped": r["id"] in mine, "differ": r["blocks"] != "[]"}
            (tail if r["id"] in mine and n < 2 else out).append(row)
    return out + tail


def item_for(teacher: str, item_id: str, pools=None) -> dict | None:
    """One chat with this teacher's own answers on it (any chat, answered or not)."""
    with db() as c:
        r = c.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
        if not r or (pools is not None and pool_of(r["id"], r["source"]) not in pools):
            return None
        d = _row(r)
        d["answered"] = _answered(c, item_id, teacher.lower())
        d["my_pattern"] = _my_pattern(c, item_id, teacher.lower())
        d["my_tracks"] = _my_tracks(c, item_id, teacher.lower())
        d["left_by_other"] = bool(c.execute("SELECT 1 FROM skips WHERE item_id=? AND teacher!=?", (item_id, teacher.lower())).fetchone())
        d["skipped_by_me"] = bool(c.execute("SELECT 1 FROM skips WHERE item_id=? AND teacher=?", (item_id, teacher.lower())).fetchone())
    return d


def skip_item(item_id: str, teacher: str, pools=None):
    """The teacher is not sure and leaves the chat for someone else. Their answers on it stay out of the export until they answer it for real."""
    _gate(item_id, pools)
    if not get_item(item_id):
        raise LookupError("no such item")
    with db() as c:
        c.execute("INSERT OR REPLACE INTO skips VALUES(?,?,?)", (item_id, teacher.lower(), int(time.time())))


def unskip_item(item_id: str, teacher: str, pools=None) -> bool:
    _gate(item_id, pools)
    with db() as c:
        return c.execute("DELETE FROM skips WHERE item_id=? AND teacher=?", (item_id, teacher.lower())).rowcount > 0


def progress(teacher: str, pools=None, product: str | None = None) -> dict:
    if pools is not None or product:
        return _progress_pools(teacher, pools, product)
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
        react = R.clean_react(own.get("T_react"), n, out.get("T"))          # T-prime: optional, stored in the same own-marks JSON (no schema change)
        if react:
            out["T_react"] = react
    elif own.get("T_react"):
        raise ValueError("T-prime belongs with T, I, E and B")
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


def save_pattern(item_id: str, teacher: str, patterns, ms: int = 0, pools=None):
    """The rater names the patterns the chat shows ('none' or a list of library keys). Only when their own marks have a T, an I and an E."""
    _gate(item_id, pools)
    stored = P.clean(patterns)
    it = get_item(item_id)
    if not it:
        raise LookupError("no such item")
    with db() as c:
        if not _pattern_ok(c, it, teacher):
            raise ValueError("A pattern needs a T, an I and an E. Mark them first.")
        c.execute("INSERT OR REPLACE INTO pattern_answers VALUES(?,?,?,?,?)", (item_id, teacher.lower(), json.dumps(stored), max(0, min(int(ms or 0), 3_600_000)), int(time.time())))
        c.execute("DELETE FROM skips WHERE item_id=? AND teacher=?", (item_id, teacher.lower()))


def undo_pattern(item_id: str, teacher: str, pools=None) -> bool:
    _gate(item_id, pools)
    with db() as c:
        return c.execute("DELETE FROM pattern_answers WHERE item_id=? AND teacher=?", (item_id, teacher.lower())).rowcount > 0


def _last_mode(c, item_id: str, block: str, teacher: str):
    """(mode, taxonomy_version) of the newest answer row in the history for this rater and block; ('unknown', None) when there is none."""
    r = c.execute("SELECT mode, taxonomy_version FROM answer_history WHERE item_id=? AND block=? AND teacher=? AND action='answer' ORDER BY id DESC LIMIT 1",
                  (item_id, block, teacher.lower())).fetchone()
    return (r["mode"], r["taxonomy_version"]) if r else ("unknown", None)


def _history(c, item_id: str, block: str, teacher: str, action: str, choice, own, target, ms: int = 0, mode: str | None = None, taxonomy_version: str | None = None):
    """Appends one row to answer_history. Rows are never changed or deleted: a changed answer is a new row, an undo is an 'undo' row.
    target is the marks the answer stands for at that moment (for choice a or b: the reader's marks then), so the history reads the same after the readings change."""
    if action not in HISTORY_ACTIONS:
        raise ValueError("unknown history action")
    if mode is None:
        mode, tv = _last_mode(c, item_id, block, teacher)
        taxonomy_version = taxonomy_version or tv
    c.execute("INSERT INTO answer_history(item_id,block,teacher,action,choice,own,target,ms,ts,mode,taxonomy_version) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
              (item_id, block, teacher.lower(), action, choice, json.dumps(own) if own is not None else None, json.dumps(target) if target is not None else None,
               max(0, min(int(ms or 0), 3_600_000)), int(time.time()), mode, taxonomy_version))


def answer_history(item_id: str | None = None) -> list[dict]:
    """Every history row (oldest first), optionally for one item. For the owner and for tests; raters never see other raters' rows."""
    with db() as c:
        q = "SELECT * FROM answer_history" + (" WHERE item_id=?" if item_id else "") + " ORDER BY id"
        rows = c.execute(q, (item_id,) if item_id else ()).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        for k in ("own", "target"):
            d[k] = json.loads(d[k]) if d[k] else None
        out.append(d)
    return out




# ---- the shared judgements: Empathy, Conflict and Passive-aggressive. The same marking trains Hermit's and Phantom's readers (both read these three). Escalation (T, I, E) and High Risk
# are the existing blocks. A rater taps the messages that show each one; an empty list means "none in this chat".
TRACK_KEYS = ("empathy", "conflict", "passive")


def clean_tracks(tracks, n: int) -> dict:
    if not isinstance(tracks, dict):
        raise ValueError("tracks must be an object")
    out = {}
    for k in TRACK_KEYS:
        v = tracks.get(k)
        if v is None:
            raise ValueError(f"answer {k}: tap the messages, or none")
        if not isinstance(v, list) or any((not isinstance(x, int)) or isinstance(x, bool) or not 0 <= x < n for x in v):
            raise ValueError(f"{k} marks are outside the chat")
        out[k] = sorted(set(v))
    return out


def _my_tracks(c, item_id: str, teacher: str):
    r = c.execute("SELECT tracks FROM track_answers WHERE item_id=? AND teacher=?", (item_id, teacher.lower())).fetchone()
    return json.loads(r["tracks"]) if r else None


def save_tracks(item_id: str, teacher: str, tracks, ms: int = 0, pools=None):
    _gate(item_id, pools)
    it = get_item(item_id)
    if not it:
        raise LookupError("no such item")
    stored = clean_tracks(tracks, len(it["messages"]))
    with db() as c:
        c.execute("INSERT OR REPLACE INTO track_answers VALUES(?,?,?,?,?)", (item_id, teacher.lower(), json.dumps(stored), max(0, min(int(ms or 0), 3_600_000)), int(time.time())))


def undo_tracks(item_id: str, teacher: str, pools=None) -> bool:
    _gate(item_id, pools)
    with db() as c:
        return c.execute("DELETE FROM track_answers WHERE item_id=? AND teacher=?", (item_id, teacher.lower())).rowcount > 0




def save_answer(item_id: str, block: str, teacher: str, choice: str, own=None, ms: int = 0, pools=None, mode: str = "unknown", taxonomy_version: str | None = None):
    _gate(item_id, pools)
    if block not in BLOCKS:
        raise ValueError("unknown block")
    if choice not in CHOICES:
        raise ValueError("unknown choice")
    if mode not in MODES:
        raise ValueError("unknown mode")
    if taxonomy_version is not None and not re.fullmatch(r"[A-Za-z0-9._-]{1,40}", str(taxonomy_version)):
        raise ValueError("taxonomy_version is not valid")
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
        _history(c, item_id, block, teacher, "answer", choice, json.loads(stored) if stored else None,
                 truth(it, block, choice, json.loads(stored) if stored else None), ms, mode, taxonomy_version)
        c.execute("DELETE FROM skips WHERE item_id=? AND teacher=?", (item_id, teacher.lower()))      # answering it for real ends the "not sure"
        if block == "tie" and not _pattern_ok(c, it, teacher):                                      # the marks changed: a pattern needs a T, an I and an E
            c.execute("DELETE FROM pattern_answers WHERE item_id=? AND teacher=?", (item_id, teacher.lower()))


def undo_answer(item_id: str, block: str, teacher: str, pools=None) -> bool:
    _gate(item_id, pools)
    with db() as c:
        gone = c.execute("DELETE FROM answers WHERE item_id=? AND block=? AND teacher=?", (item_id, block, teacher.lower())).rowcount > 0
        if gone:
            _history(c, item_id, block, teacher, "undo", None, None, None)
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
        if src.get("T_react"):
            out["T_react"] = [{"n": r["n"], "kind": r["kind"]} for r in sorted(src["T_react"], key=lambda r: r["n"])]       # T-prime, only when there is one: old rows stay identical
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
            trk = [{"rater_id": rid.get(t["teacher"], ""), "tracks": json.loads(t["tracks"])} for t in
                   c.execute(f"SELECT teacher, tracks FROM track_answers WHERE item_id=? AND teacher NOT IN ({skipped}) ORDER BY ts DESC", (it["id"], it["id"]))]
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
                             "teacher_answers": [{"rater": rid.get(x["teacher"], ""), "target": truth(it, block, x["choice"], json.loads(x["own"]) if x["own"] else None),
                                                  **dict(zip(("mode", "taxonomy_version"), _last_mode(c, it["id"], block, x["teacher"])))} for x in a],
                             "consent": bool(it.get("consent")), "label_source": "human", "product": product_of(it["id"]), "trains": ["hermit", "phantom"], "tracks": trk})
        rows += _research_rows(c, held_out)
    return rows


# ---- finished research ratings: they join the export, never the rating queue
def set_research(rows: list):
    """Replaces every research row with these [(project, row)]. All exchanges of one chat are held out together."""
    with db() as c:
        c.execute("DELETE FROM research")
        for project, r in rows:
            c.execute("INSERT INTO research VALUES(?,?,?,?)", (r["id"], project, int(R.held_out(r["chat"])), atrest.enc_text(json.dumps(r))))


def research_counts() -> dict:
    with db() as c:
        return {r[0]: r[1] for r in c.execute("SELECT project, COUNT(*) FROM research GROUP BY project")}


def _research_rows(c, held_out: bool) -> list:
    out = []
    for r in c.execute("SELECT body FROM research WHERE held_out=? ORDER BY id", (int(held_out),)):
        x = json.loads(atrest.dec_text(r["body"]))
        out.append({"id": x["id"], "block": "tie", "source": "sample", "held_out": bool(held_out), "messages": scrub(x["messages"]), "target": x["target"], "choice": "n",
                    "readers": [], "reader_marks": [], "answers": len(x["rater_ids"]), "decision_ms": 0, "rater_ids": x["rater_ids"], "patterns": [],
                    "teacher_answers": [{"rater": i, "target": x["target"], "mode": "unknown", "taxonomy_version": None} for i in x["rater_ids"]],
                    "consent": True, "label_source": "human", "product": "hermit", "trains": ["hermit", "phantom"], "tracks": [], "research": x["research"], "definitions": x.get("definitions", {})})
    return out


# ---- pools: which chats a rater may see. Worked out when read; items have no pool column.
# 'sample' made-up practice chats, 'public' public-corpus chats (ids start with weak_), 'real:<batch>' the owner's own chats of one import (id without the last _NNN).
# The owner and owner-role accounts see everything (the routes pass pools=None for them). A rater sees only the pools granted in rater_pools.
DEFAULT_POOLS = ("sample",)
LEGACY_POOLS = ("sample", "public")           # raters who existed before pools were added keep what they could effectively use


PHANTOM_ID = re.compile(r"ph[nu]-[0-9a-f]{24}")            # phn-: a chat a Phantom client agreed to share; phu-: a training set the owner uploaded for the Phantom engine


def product_of(item_id: str) -> str:
    """Which engine a chat is for: 'phantom' or 'hermit'. Worked out from the id, like the pool."""
    return "phantom" if PHANTOM_ID.fullmatch(item_id or "") else "hermit"


def pool_of(item_id: str, source: str) -> str:
    if source == "real":
        if PHANTOM_ID.fullmatch(item_id):                    # Phantom chats have their own pool
            return "real:phantom"                       # the owner's chats win even if the id looks public
        if re.fullmatch(r"w[0-9a-f]{24}", item_id):          # a content-hash id (teach_ingest.window_id): one pool for every chat added this way
            return "real:imports"
        if re.fullmatch(r"app-[0-9a-f]{24}", item_id):       # a chat shared from the Hermit app by a contributor (contribute.py)
            return "real:app"
        return "real:" + (item_id.rsplit("_", 1)[0] if re.search(r"_\d+$", item_id) else item_id)
    return "public" if item_id.startswith("weak_") else "sample"


def delete_item(item_id: str, c=None) -> bool:
    """Removes one item and every answer, skip and pattern answer given to it, in one transaction. Pass the caller's connection `c` to join its transaction. Returns False when there was no such item."""
    def go(c):
        for t in ("answers", "skips", "pattern_answers", "track_answers"):
            c.execute(f"DELETE FROM {t} WHERE item_id=?", (item_id,))
        return c.execute("DELETE FROM items WHERE id=?", (item_id,)).rowcount > 0
    if c is not None:
        return go(c)
    with db() as c2:
        return go(c2)


def _migrate_pools(c):
    """Once: people who were invited before pools existed get sample and public. A flag in settings keeps this from running again after the owner changed their pools."""
    if c.execute("SELECT 1 FROM settings WHERE k='pools_migrated'").fetchone():
        return
    try:
        for r in c.execute("SELECT email FROM teachers").fetchall():
            for pool in LEGACY_POOLS:
                c.execute("INSERT OR IGNORE INTO rater_pools VALUES(?,?)", (r["email"], pool))
        c.execute("INSERT OR IGNORE INTO settings VALUES('pools_migrated','1')")
    except sqlite3.OperationalError as e:
        if "locked" not in str(e):
            raise


def rater_pools(email: str) -> set:
    with db() as c:
        return {r[0] for r in c.execute("SELECT pool FROM rater_pools WHERE email=?", (email.lower(),))}


def pools_for(who) -> set | None:
    """None means every pool (owner accounts). who is (email, is_owner)."""
    return None if who[1] else rater_pools(who[0])


def _gate(item_id: str, pools):
    """Raises LookupError, the same as a missing item, when the item is outside pools. pools None allows everything."""
    if pools is None:
        return
    with db() as c:
        r = c.execute("SELECT id, source FROM items WHERE id=?", (item_id,)).fetchone()
    if not r or pool_of(r["id"], r["source"]) not in pools:
        raise LookupError("no such item")


def pool_catalog() -> list[dict]:
    """Every pool that has chats, with a plain name and the number of chats. sample and public are always listed. No chat text."""
    with db() as c:
        rows = c.execute("SELECT id, source, created FROM items").fetchall()
    seen: dict = {"sample": {"n": 0, "ts": 0}, "public": {"n": 0, "ts": 0}}
    if config.CONTRIBUTE:
        seen["real:phantom"] = {"n": 0, "ts": 0}
        seen["real:app"] = {"n": 0, "ts": 0}                  # always listed while contributions are on, so the owner can grant it before the first chat arrives
    for r in rows:
        k = pool_of(r["id"], r["source"])
        d = seen.setdefault(k, {"n": 0, "ts": r["created"]})
        d["n"] += 1; d["ts"] = min(d["ts"] or r["created"], r["created"])
    out = []
    for k, d in seen.items():
        if k == "sample": name = "Practice chats"
        elif k == "public": name = "Public chats"
        elif k == "real:imports": name = "My chats added from files or the app"
        elif k == "real:app": name = "Chats shared from the Hermit app by contributors"
        elif k == "real:phantom": name = "Chats for the Phantom engine (shared by clients, or uploaded)"
        else: name = f"My chat: {time.strftime('%Y-%m-%d', time.gmtime(d['ts']))} {k[5:]}"
        out.append({"pool": k, "name": name, "chats": d["n"]})
    out.sort(key=lambda x: (x["pool"] not in ("sample", "public"), x["pool"] != "sample", x["pool"]))
    return out


def valid_pool(pool: str) -> bool:
    return pool in ("sample", "public") or any(p["pool"] == pool for p in pool_catalog())


def _set_pools(c, email: str, pools):
    email = email.lower()
    c.execute("DELETE FROM rater_pools WHERE email=?", (email,))
    for p in sorted(set(pools)):
        c.execute("INSERT OR IGNORE INTO rater_pools VALUES(?,?)", (email, p))


def set_pools(email: str, pools):
    """Replaces the rater's pools. Earlier answers stay in the database whatever the pools are."""
    pools = [str(p) for p in (pools or [])]
    bad = [p for p in pools if not valid_pool(p)]
    if bad:
        raise ValueError("unknown pool")
    with db() as c:
        _set_pools(c, email, pools)


def _progress_pools(teacher: str, pools, product: str | None = None) -> dict:
    teacher = teacher.lower()
    with db() as c:
        en_only = (c.execute("SELECT v FROM settings WHERE k='english_only'").fetchone() or {"v": "1"})["v"] == "1"
        got = {r[0]: r[1] for r in c.execute("SELECT item_id, COUNT(*) FROM answers WHERE teacher=? GROUP BY item_id", (teacher,))}
        total = done = dis = hidden = 0
        for r in c.execute("SELECT id, source, lang, blocks FROM items"):
            if pools is not None and pool_of(r["id"], r["source"]) not in pools:
                continue
            if product and product_of(r["id"]) != product:
                continue
            if en_only and r["lang"] != "en":
                hidden += 1; continue
            total += 1; done += got.get(r["id"], 0) >= 2; dis += r["blocks"] != "[]"
    return {"total": total, "done": done, "left": total - done, "disagreements": dis, "english_only": en_only, "other_languages_hidden": hidden}
