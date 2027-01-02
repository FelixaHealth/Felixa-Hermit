"""Asclepios practice: raters practise the study's rating on invented chats.

The data lives in its own SQLite file (asclepios.db). The training lab never reads this file, and this module never reads the lab's (the one shared thing
is the rater ID, so a person keeps one ID). Answers reach training only through asclepios_train.py, for projects switched on. No AI reading is stored here.
Invented chats only: mission messages are coded offline on the study laptop.

A message is {who, text, at (minutes or None), conv, reply (message number or None)}; numbers start at 1.
Each rater's original codes are never changed after they are locked; the values agreed after discussion are kept in a table of their own."""
from __future__ import annotations
import contextlib, hashlib, json, os, re, sqlite3, time
import asclepios_questions as Q
import asclepios_signals as S
import config

PATH = os.environ.get("HERMIT_ASCLEPIOS_DB") or os.path.join(config.DATA, "asclepios.db")

QUESTIONS = ("tension", "incident", "escalation", "breakdown", "deesc", "kind", "helpful",
             "incivility", "withdrawal", "scapegoat")   # the same ten for every message, later ones hidden
ATTACK = ("incident", "escalation", "breakdown")
ANSWERS = ("y", "n", "c")                                   # yes, no, cannot classify
FOLLOW = ("repair", "resp", "later", "restored")        # what followed, worked out from the answers
UNRESOLVED = "unresolved"
# Starting values, adjustable until rater practice is done: (value, lowest, highest)
LIMITS = {"reply": (3, 1, 20), "outsider": (2, 1, 20), "silence": (4, 1, 72), "followed": (12, 1, 50), "context": (12, 0, 50)}
MAX_MSGS, MAX_TEXT, MAX_NOTE = 300, 600, 400
KINDS = ("text", "voice")                                   # written messages, or voice written out as text
TOPICS = ("escalation", "empathy", "signals", "patterns", "other")   # only escalation has questions; the others hold a place
MAX_SECS, BREAK = 600, 900                                  # the most one message counts for, and the pause that ends a sitting
LINE = re.compile(r"^(?:d(?P<day>\d{1,3})\s+)?(?:(?P<h>[01]?\d|2[0-3]):(?P<m>[0-5]\d)\s+)?(?P<who>[A-Z]{1,6}\d{0,2})(?P<tags>(?:\s+[>#]\d{1,3})*)\s*:\s*(?P<text>\S.*)$")


def conn():
    c = sqlite3.connect(PATH, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS chats(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, messages TEXT NOT NULL, created INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS step1(email TEXT NOT NULL, chat INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE, n INTEGER NOT NULL,
        codes TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', unsure INTEGER NOT NULL DEFAULT 0, locked INTEGER NOT NULL DEFAULT 0, seq INTEGER NOT NULL, ts INTEGER NOT NULL,
        PRIMARY KEY(email, chat, n));
    CREATE TABLE IF NOT EXISTS agreed(a TEXT NOT NULL, b TEXT NOT NULL, chat INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE, n INTEGER NOT NULL, code TEXT NOT NULL,
        value TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', ts INTEGER NOT NULL, PRIMARY KEY(a, b, chat, n, code));
    CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, created INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS sets(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, topic TEXT NOT NULL, questions TEXT NOT NULL, created INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS clusters(chat INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE, first INTEGER NOT NULL, last INTEGER NOT NULL, PRIMARY KEY(chat, first, last));
    CREATE TABLE IF NOT EXISTS step2(email TEXT NOT NULL, chat INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE, first INTEGER NOT NULL, last INTEGER NOT NULL,
        pattern TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', asked TEXT NOT NULL, ts INTEGER NOT NULL, PRIMARY KEY(email, chat, first, last));
    CREATE TABLE IF NOT EXISTS demo_log(email TEXT NOT NULL, project INTEGER NOT NULL, card TEXT NOT NULL, value TEXT NOT NULL, ok INTEGER NOT NULL, ts INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS collab(project INTEGER NOT NULL, email TEXT NOT NULL, role TEXT NOT NULL, name TEXT NOT NULL DEFAULT '', PRIMARY KEY(project, email));
    CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, project INTEGER NOT NULL, author TEXT NOT NULL, text TEXT NOT NULL, shared INTEGER NOT NULL DEFAULT 0, ts INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS work(email TEXT NOT NULL, chat INTEGER NOT NULL, n INTEGER NOT NULL, at INTEGER NOT NULL, secs INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS members(project INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE, email TEXT NOT NULL, PRIMARY KEY(project, email));
    CREATE TABLE IF NOT EXISTS simple(email TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS people(email TEXT PRIMARY KEY, name TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS pending(email TEXT NOT NULL, project INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE, by TEXT NOT NULL, PRIMARY KEY(email, project));
    CREATE TABLE IF NOT EXISTS links(token_hash TEXT PRIMARY KEY, email TEXT NOT NULL, expires INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS codes(email TEXT PRIMARY KEY, hash TEXT NOT NULL, expires INTEGER NOT NULL, tries INTEGER NOT NULL, sent INTEGER NOT NULL);
    """)
    if "topic" not in {r["name"] for r in c.execute("PRAGMA table_info(projects)")}:
        c.execute("ALTER TABLE projects ADD COLUMN topic TEXT NOT NULL DEFAULT 'escalation'")
    if "train" not in {r["name"] for r in c.execute("PRAGMA table_info(projects)")}:
        c.execute("ALTER TABLE projects ADD COLUMN train INTEGER NOT NULL DEFAULT 0")
    if "play" not in {r["name"] for r in c.execute("PRAGMA table_info(projects)")}:
        c.execute("ALTER TABLE projects ADD COLUMN play INTEGER NOT NULL DEFAULT 0")
    have = {r["name"] for r in c.execute("PRAGMA table_info(projects)")}
    for name, kind in (("qset", "INTEGER NOT NULL DEFAULT -1"), ("frozen", "TEXT NOT NULL DEFAULT ''"), ("signals", "TEXT NOT NULL DEFAULT ''"), ("scenario", "TEXT NOT NULL DEFAULT ''"),
                       ("skip", "TEXT NOT NULL DEFAULT '[]'"), ("kind", "TEXT NOT NULL DEFAULT 'research'"), ("source", "TEXT NOT NULL DEFAULT ''"), ("licence", "TEXT NOT NULL DEFAULT ''"), ("cluster", "TEXT NOT NULL DEFAULT ''"), ("demo", "TEXT NOT NULL DEFAULT ''")):       # -1: the topic decides; frozen: the questions once rating starts
        if name not in have:
            c.execute(f"ALTER TABLE projects ADD COLUMN {name} {kind}")
    have = {r["name"] for r in c.execute("PRAGMA table_info(chats)")}
    for name, kind in (("project", "INTEGER NOT NULL DEFAULT 0"), ("day", "TEXT NOT NULL DEFAULT ''"), ("kind", "TEXT NOT NULL DEFAULT 'text'"), ("env", "TEXT NOT NULL DEFAULT ''"), ("app", "TEXT NOT NULL DEFAULT ''")):
        if name not in have:
            c.execute(f"ALTER TABLE chats ADD COLUMN {name} {kind}")
    return c


@contextlib.contextmanager
def db():
    c = conn()
    try:
        with c:
            yield c
    finally:
        c.close()


# ---- limits
def limits() -> dict:
    with db() as c:
        saved = {r["k"]: int(r["v"]) for r in c.execute("SELECT k, v FROM settings") if r["k"] in LIMITS}      # lists and orders share the table
    return {k: saved.get(k, v[0]) for k, v in LIMITS.items()}


def set_limit(key: str, value) -> None:
    if key not in LIMITS or not isinstance(value, int) or isinstance(value, bool) or not LIMITS[key][1] <= value <= LIMITS[key][2]:
        raise ValueError("That value is out of range")
    with db() as c:
        c.execute("INSERT INTO settings VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (key, str(value)))


# ---- raters
def rated() -> list:
    """Everyone who has given at least one answer."""
    with db() as c:
        return [r[0] for r in c.execute("SELECT DISTINCT email FROM step1")]


# ---- chats
NAMED = re.compile(r"^(?P<head>(?:d\d{1,3}\s+)?(?:(?:[01]?\d|2[0-3]):[0-5]\d\s+)?)(?P<who>[^\W\d_][\w'.-]{0,30}(?: [^\W\d_][\w'.-]{0,30}){0,2})(?P<tail>(?:\s+[>#]\d{1,3})*\s*:.*)$")
CODE = re.compile(r"[A-Z]{1,6}\d{0,2}")


def prepared(text: str) -> str:
    """Names used as speakers become codes (P1, P2 ...), and the same names inside the messages are replaced too. Codes stay as they are."""
    lines = [x.strip() for x in str(text).splitlines()]
    found = [NAMED.match(x) for x in lines]
    names = list(dict.fromkeys(m["who"] for m in found if m and not CODE.fullmatch(m["who"])))
    if not names:
        return str(text)
    taken = {m["who"] for m in found if m}
    free = (f"P{i}" for i in range(1, 1000) if f"P{i}" not in taken)
    codes = {n: next(free) for n in names}
    words = {part.lower(): codes[n] for n in names for part in [n, *n.split()] if len(part) > 2}
    swap = re.compile(r"\b(" + "|".join(map(re.escape, sorted(words, key=len, reverse=True))) + r")\b", re.I) if words else None
    out = []
    for line, m in zip(lines, found):
        if m:
            tail = swap.sub(lambda h: words[h[0].lower()], m["tail"]) if swap else m["tail"]
            line = m["head"] + codes.get(m["who"], m["who"]) + tail
        out.append(line)
    return "\n".join(out)


def parse(text: str) -> list:
    """One message a line: `[d2] [14:05] P1 [>3] [#2]: words`. d is the day, >3 marks a direct reply to message 3, #2 the conversation (1 when not given)."""
    out, day, last = [], 1, None
    for i, raw in enumerate((x.strip() for x in str(text).splitlines()), 1):
        if not raw:
            continue
        m = LINE.match(raw)
        if not m:
            raise ValueError(f"Line {i}: write it as P1: words (people as codes such as P1, P2 or MCC)")
        n = len(out) + 1
        tags = m["tags"].split()
        reply = next((int(t[1:]) for t in tags if t[0] == ">"), None)
        if reply is not None and not 1 <= reply < n:
            raise ValueError(f"Line {i}: >{reply} must point to an earlier message")
        at = None
        if m["h"] is not None:
            minutes = int(m["h"]) * 60 + int(m["m"])
            if m["day"]:
                day = int(m["day"])
            elif last is not None and (day - 1) * 1440 + minutes < last:
                day += 1
            at = last = (day - 1) * 1440 + minutes
        out.append({"who": m["who"], "text": m["text"].strip()[:MAX_TEXT], "at": at, "conv": next((int(t[1:]) for t in tags if t[0] == "#"), 1), "reply": reply})
    if len(out) < 2:
        raise ValueError("A chat needs at least two messages")
    if len(out) > MAX_MSGS:
        raise ValueError(f"A chat can hold {MAX_MSGS} messages")
    return out


def _labels(project, day, kind, env) -> tuple:
    day, env = str(day or "").strip(), " ".join(str(env or "").split())[:40]
    if day:
        try:
            time.strptime(day, "%Y-%m-%d")
        except ValueError:
            raise ValueError("Give the date as year-month-day") from None
    kind = kind or "text"
    if kind not in KINDS:
        raise ValueError("Text or voice")
    project = int(project or 0)
    if project and project not in {p["id"] for p in projects()}:
        raise LookupError("no such project")
    return project, day, kind, env


def add_chat(title: str, text: str, project=0, day="", kind="text", env="") -> int:
    msgs, labels = parse(prepared(text)), _labels(project, day, kind, env)
    with db() as c:
        title = " ".join(str(title).split())[:60] or f"Chat {c.execute('SELECT COUNT(*) FROM chats').fetchone()[0] + 1}"
        return c.execute("INSERT INTO chats(title, messages, created, project, day, kind, env) VALUES(?,?,?,?,?,?,?)", (title, json.dumps(msgs), int(time.time()), *labels)).lastrowid


def label_chat(cid: int, project=0, day="", kind="text", env="") -> None:
    labels = _labels(project, day, kind, env)
    with db() as c:
        was = c.execute("SELECT p.source FROM chats c JOIN projects p ON p.id=c.project WHERE c.id=? AND p.kind='finetune'", (cid,)).fetchone()
        shared = c.execute("SELECT app FROM chats WHERE id=?", (cid,)).fetchone()
        source = APPS if shared and shared["app"] else was["source"] if was and was["source"] in SOLO else None
        if source and not c.execute("SELECT 1 FROM projects WHERE id=? AND source=?", (labels[0], source)).fetchone():
            raise ValueError("A real chat stays in training")
        if not c.execute("UPDATE chats SET project=?, day=?, kind=?, env=? WHERE id=?", (*labels, cid)).rowcount:
            raise LookupError("no such chat")


def labelled() -> list:
    """Every chat with its labels and what the messages themselves say: how many, how many speakers, when it starts and how many minutes it lasts."""
    with db() as c:
        rows = c.execute("SELECT * FROM chats ORDER BY id").fetchall()
    out = []
    for r in rows:
        msgs = json.loads(r["messages"])
        at = [m["at"] for m in msgs if m["at"] is not None]
        out.append({"id": r["id"], "title": r["title"], "project": r["project"], "day": r["day"], "kind": r["kind"], "env": r["env"], "n": len(msgs),
                    "speakers": len({m["who"] for m in msgs}), "start": f"{at[0] % 1440 // 60:02d}:{at[0] % 60:02d}" if at else "",
                    "minutes": max(at) - min(at) if at else None, "app": bool(r["app"]), "peek": " ".join(m["text"] for m in msgs)[:600]})
    return out


# ---- spaces: a place with a topic, its chats and the raters invited to it
def projects() -> list:
    with db() as c:
        people = {}
        for r in c.execute("SELECT project, email FROM members ORDER BY email"):
            people.setdefault(r["project"], []).append(r["email"])
        begun = {r[0] for r in c.execute("SELECT DISTINCT chats.project FROM step1 JOIN chats ON chats.id = step1.chat")}
        library = {r["id"]: json.loads(r["questions"]) for r in c.execute("SELECT id, questions FROM sets")}
        rows = c.execute("SELECT * FROM projects ORDER BY id").fetchall()
    out, ten = [], builtin()
    for r in rows:
        qset = r["qset"] if r["qset"] >= 0 else 0 if r["topic"] == "escalation" else -1
        used = json.loads(r["signals"]) if r["signals"] else [qset] if qset >= 0 else []       # the signal families ticked; before any tick, the one set
        chosen = {x[0]: x for i in used for x in (ten if i == 0 else library.get(i, []))}
        questions = json.loads(r["frozen"]) if r["frozen"] else list(chosen.values())
        out.append({"kind": r["kind"], "source": r["source"], "licence": r["licence"], "id": r["id"], "name": r["name"], "topic": r["topic"], "raters": people.get(r["id"], []), "train": bool(r["train"]), "play": bool(r["play"]),
                    "started": r["id"] in begun, "locked": bool(r["frozen"]), "qset": qset, "signals": used, "skip": json.loads(r["skip"]), "scenario": r["scenario"], "questions": questions})
    return out


def add_dataset(dataset: str, licence: str, chats_: list) -> int:
    """A connected public dataset: a fine-tuning project holding its prepared chats."""
    name, now = dataset.split("/")[-1][:60], int(time.time())
    with db() as c:
        pid = c.execute("INSERT INTO projects(name, created, topic, kind, source, licence) VALUES(?,?,?,?,?,?)", (name, now, "escalation", "finetune", dataset, licence)).lastrowid
        for i, msgs in enumerate(chats_, 1):
            c.execute("INSERT INTO chats(title, messages, created, project, day, kind, env) VALUES(?,?,?,?,?,?,?)", (f"{name[:50]} {i}", json.dumps(msgs), now, pid, "", "text", "Public dataset"))
    return pid


def delete_dataset(pid: int) -> None:
    """Disconnects a dataset with its chats, ratings and invitations."""
    if space(pid)["kind"] != "finetune":
        raise ValueError("That is a research project")
    with db() as c:
        c.execute("DELETE FROM chats WHERE project=?", (pid,))
        for table in ("projects WHERE id", "collab WHERE project", "notes WHERE project"):
            c.execute(f"DELETE FROM {table}=?", (pid,))


# ---- chats shared through the apps: their sharers agreed to training and to invited raters who signed, not to research
APPS = "apps"
REAL = "real"
SOLO = (APPS, REAL)               # training sets of real people's chats: only the owner rates them, one rating is enough


def solo_projects() -> set:
    return {p["id"] for p in projects() if p["kind"] == "finetune" and p["source"] in SOLO}


def _owner(email: str) -> bool:
    try:
        import store
        return bool((store.get_owner(email) or {"is_owner": 0})["is_owner"])
    except Exception:
        return False


def real_set() -> int:
    """The one training set of the owner's real chats."""
    with db() as c:
        row = c.execute("SELECT id FROM projects WHERE source=? AND kind='finetune'", (REAL,)).fetchone()
        return row[0] if row else c.execute("INSERT INTO projects(name, created, topic, kind, source, licence, train) VALUES(?,?,?,?,?,?,1)",
                                            ("Real chats", int(time.time()), "escalation", "finetune", REAL, "Owner's own chats")).lastrowid


def _shared() -> dict:
    """The masked chats people shared through the apps and have not taken back."""
    import teach_store as T
    with T.db() as c:
        return {r["id"]: json.loads(r["messages"]) for r in c.execute("SELECT id, messages FROM items WHERE id LIKE 'app-%' ORDER BY created, id")}


def apps_waiting() -> int:
    with db() as c:
        have = {r[0] for r in c.execute("SELECT app FROM chats WHERE app!=''")}
    return len(set(_shared()) - have)


def add_apps() -> int:
    """Brings the shared chats that are new into one training set of their own, which only the owner rates."""
    shared, now, added = _shared(), int(time.time()), 0
    with db() as c:
        have = {r[0] for r in c.execute("SELECT app FROM chats WHERE app!=''")}
        row = c.execute("SELECT id FROM projects WHERE source=? AND kind='finetune'", (APPS,)).fetchone()
        for item, msgs in shared.items():
            if item in have:
                continue
            try:
                out = parse("\n".join(f"{m['who']}: {' '.join(str(m['text']).split())}" for m in msgs))
            except (ValueError, KeyError, TypeError):
                continue
            if not row:
                row = (c.execute("INSERT INTO projects(name, created, topic, kind, source, licence, train) VALUES(?,?,?,?,?,?,1)", ("Shared from apps", now, "escalation", "finetune", APPS, "Shared for training")).lastrowid,)
            added += 1
            c.execute("INSERT INTO chats(title, messages, created, project, day, kind, env, app) VALUES(?,?,?,?,?,?,?,?)", (f"Shared {item[4:10]}", json.dumps(out), now, row[0], "", "text", "Apps", item))
    return added


def prune_app() -> int:
    """A chat its sharer took back leaves the lab, with its ratings."""
    with db() as c:
        mine = {r[0]: r[1] for r in c.execute("SELECT id, app FROM chats WHERE app!=''")}
    if not mine:
        return 0
    kept = _shared()
    gone = [(cid,) for cid, item in mine.items() if item not in kept]
    with db() as c:
        c.executemany("DELETE FROM chats WHERE id=?", gone)
    return len(gone)


# ---- the question library
def builtin() -> list:
    """The ten escalation signals, as the owner has them now."""
    return _setting("builtin", Q.BUILTIN)


def sets() -> list:
    """The escalation set first, then the owner's own."""
    with db() as c:
        own = [{"id": r["id"], "name": r["name"], "topic": r["topic"], "questions": json.loads(r["questions"])} for r in c.execute("SELECT * FROM sets ORDER BY topic, id")]
    return [{"id": 0, "name": "Ten questions", "topic": "escalation", "questions": builtin()}, *own]


def set_of(sid: int) -> dict:
    hit = next((x for x in sets() if x["id"] == sid), None)
    if not hit:
        raise LookupError("no such question set")
    return hit


def add_set(name: str, topic: str, copy: int | None = None) -> int:
    name, topic = " ".join(str(name or "").split())[:60], _topic(topic)
    questions = []
    if copy is not None:
        source = set_of(copy)
        name, topic, questions = name or f"{source['name'][:55]} copy", source["topic"], source["questions"]
    if not name:
        raise ValueError("Give the set a name")
    with db() as c:
        return c.execute("INSERT INTO sets(name, topic, questions, created) VALUES(?,?,?,?)", (name, topic, json.dumps(questions), int(time.time()))).lastrowid


def _write(sid: int, questions: list) -> None:
    if sid == 0:
        _put("builtin", questions); return
    with db() as c:
        c.execute("UPDATE sets SET questions=? WHERE id=?", (json.dumps(questions), sid))


def _own(sid: int) -> list:
    return set_of(sid)["questions"]


# ---- locks: only the owner sets one, and only the owner opens it
def locks() -> list:
    return _setting("locks", [])


def set_lock(key: str, on: bool) -> None:
    if not any(x[0] == key for s in sets() for x in s["questions"]):
        raise LookupError("no such signal")
    have = [k for k in locks() if k != key]
    _put("locks", have + [key] if on else have)


def _open(key: str) -> None:
    if key in locks():
        raise ValueError("Unlock it first")


def delete_set(sid: int) -> None:
    if sid == 0:
        raise ValueError("The escalation set stays")
    for x in _own(sid):
        _open(x[0])
    if any(sid in p["signals"] for p in projects()):
        raise ValueError("A project uses this set")
    with db() as c:
        c.execute("DELETE FROM sets WHERE id=?", (sid,))


def save_question(sid: int, key: str, q: str, definition: str, name: str = "") -> None:
    """Adds a question (no key) or rewrites one. A changed question gets a new key, so earlier answers stay with the words they answered; a changed name
    or definition keeps it, and so do the ten escalation signals, which are found by their keys."""
    questions = _own(sid)
    if not key:
        if len(questions) >= Q.MAX_QUESTIONS:
            raise ValueError(f"A set can hold {Q.MAX_QUESTIONS} questions")
        _write(sid, [*questions, Q.question(q, definition, name)]); return
    _open(key)
    i = _at(questions, key)
    old = questions[i]
    new = Q.question(q, definition, name or (old[1] if old[1] != old[2][:Q.MAX_NAME] else ""))
    if new[2] == old[2] or key in Q.KEYS:
        new[0] = key
    if new != old:
        questions[i] = new
        _write(sid, questions)


def _at(questions: list, key: str) -> int:
    i = next((i for i, x in enumerate(questions) if x[0] == key), None)
    if i is None:
        raise LookupError("no such question")
    return i


def move_question(sid: int, key: str, step: int) -> None:
    questions = _own(sid)
    i = _at(questions, key)
    j = i + (1 if step > 0 else -1)
    if 0 <= j < len(questions):
        questions[i], questions[j] = questions[j], questions[i]
        _write(sid, questions)


def delete_question(sid: int, key: str) -> None:
    _open(key)
    questions = _own(sid)
    del questions[_at(questions, key)]
    _write(sid, questions)


def choose_set(pid: int, sid: int) -> None:
    x, p = set_of(sid), space(pid)
    if p["locked"]:
        raise ValueError("Unlock the questions first")
    with db() as c:
        c.execute("UPDATE projects SET qset=?, topic=?, signals='' WHERE id=?", (sid, x["topic"], pid))


def questions_by_chat() -> dict:
    """{chat: its questions}: those of its project, the built-in ten for a chat in no project."""
    mine = {p["id"]: p["questions"] for p in projects()}
    with db() as c:
        return {r["id"]: mine.get(r["project"], builtin()) for r in c.execute("SELECT id, project FROM chats")}


def project_of(cid: int) -> int:
    with db() as c:
        r = c.execute("SELECT project FROM chats WHERE id=?", (cid,)).fetchone()
    return r["project"] if r else 0


def keys_of(cid: int) -> set:
    return {x[0] for x in questions_by_chat().get(cid, builtin())}


def space(pid: int) -> dict:
    hit = next((p for p in projects() if p["id"] == pid), None)
    if not hit:
        raise LookupError("no such space")
    return hit


def _topic(topic) -> str:
    topic = topic or "escalation"
    if topic not in TOPICS:
        raise ValueError("Choose a topic")
    return topic


def add_project(name: str, topic: str = "escalation") -> int:
    name, topic = " ".join(str(name or "").split())[:60], _topic(topic)
    if not name:
        raise ValueError("Give the project a name")
    with db() as c:
        return c.execute("INSERT INTO projects(name, created, topic) VALUES(?,?,?)", (name, int(time.time()), topic)).lastrowid


def set_topic(pid: int, topic: str) -> None:
    topic = _topic(topic)
    if space(pid)["locked"]:
        raise ValueError("Unlock the questions first")
    with db() as c:
        if not c.execute("UPDATE projects SET topic=?, qset=-1, signals='' WHERE id=?", (topic, pid)).rowcount:
            raise LookupError("no such space")


def set_train(pid: int, on: bool, consent: bool = False) -> None:
    """Training is off for a new project. Switching it on takes the owner's word that everyone concerned consented."""
    if on and consent is not True:
        raise ValueError("Confirm consent first")
    with db() as c:
        if not c.execute("UPDATE projects SET train=? WHERE id=?", (int(bool(on)), pid)).rowcount:
            raise LookupError("no such project")


def set_part(pid: int, sid: int, on: bool) -> None:
    """Whether a group of signals goes into training from this project."""
    p = space(pid)
    skip = [x for x in p["skip"] if x != sid] + ([] if on else [sid])
    with db() as c:
        c.execute("UPDATE projects SET skip=? WHERE id=?", (json.dumps(skip), pid))


def set_play(pid: int, on: bool) -> None:
    """Play shows a rater their own steady progress. It is chosen before rating starts, so everyone in a project rates under the same conditions."""
    if space(pid)["started"]:
        raise ValueError("Play is fixed once rating starts")
    with db() as c:
        c.execute("UPDATE projects SET play=? WHERE id=?", (int(bool(on)), pid))


def play_of(email: str, cid: int):
    """None for a project without Play. Otherwise when this rater first coded each message in their Play projects: nothing about what they or anyone answered."""
    with db() as c:
        if not c.execute("SELECT 1 FROM chats JOIN projects ON projects.id = chats.project WHERE chats.id=? AND projects.play=1", (cid,)).fetchone():
            return None
        return {"done": [r[0] for r in c.execute("SELECT MIN(work.at) FROM work JOIN chats ON chats.id = work.chat JOIN projects ON projects.id = chats.project "
                                                 "WHERE work.email=? AND projects.play=1 GROUP BY work.chat, work.n", (email.lower(),))]}


def settled(a: str, b: str, cid: int) -> dict:
    """{(message, question): the value two raters agreed on} for one chat, whichever of the two was named first."""
    with db() as c:
        return {(r["n"], r["code"]): r["value"] for r in c.execute("SELECT n, code, value FROM agreed WHERE chat=? AND ((a=? AND b=?) OR (a=? AND b=?)) ORDER BY ts", (cid, a, b, b, a))}


def delete_project(pid: int) -> None:
    with db() as c:
        p = c.execute("SELECT kind, source FROM projects WHERE id=?", (pid,)).fetchone()
        if p and p["kind"] != "finetune" and p["source"] not in SOLO:
            c.execute("UPDATE chats SET project=0 WHERE project=?", (pid,))      # a study's chats outlive it, in the database
        if c.execute("SELECT 1 FROM chats WHERE project=?", (pid,)).fetchone():
            raise ValueError("Delete or move its chats first")
        if c.execute("SELECT 1 FROM members WHERE project=?", (pid,)).fetchone():
            raise ValueError("Remove its raters first")
        for table in ("projects WHERE id", "collab WHERE project", "notes WHERE project"):
            c.execute(f"DELETE FROM {table}=?", (pid,))


def add_member(pid: int, email: str) -> None:
    with db() as c:
        if c.execute("SELECT 1 FROM collab WHERE project=? AND email=?", (pid, email.lower())).fetchone():
            raise ValueError("A collaborator of this project sees its results, so cannot rate it")
        c.execute("INSERT OR IGNORE INTO members VALUES(?,?)", (pid, email.lower()))


def remove_member(pid: int, email: str) -> None:
    with db() as c:
        c.execute("DELETE FROM members WHERE project=? AND email=?", (pid, email.lower()))


def spaces_of(email: str) -> set:
    with db() as c:
        return {r["project"] for r in c.execute("SELECT project FROM members WHERE email=?", (email.lower(),))}


def rating_chats(email: str) -> list:
    """The chats this person rates: those of their spaces (every chat for a person with no space of their own), and only where there are questions."""
    mine, questions = spaces_of(email), questions_by_chat()
    if not mine:
        with db() as c:
            if c.execute("SELECT 1 FROM collab WHERE email=?", (email.lower(),)).fetchone():
                return []                                                    # a collaborator reads results, so rates nothing
    apart = {p["id"] for p in projects() if p["kind"] == "finetune"}              # dataset chats reach only the people invited to them
    with db() as c:
        where = {r["id"]: r["project"] for r in c.execute("SELECT id, project FROM chats")}
    if not mine and _owner(email):
        apart -= solo_projects()                                                 # real chats have no other rater
    return [x for x in chats() if (where[x["id"]] in mine if mine else where[x["id"]] not in apart) and questions[x["id"]]]


def waiting_topics(email: str) -> list:
    """The topics of this person's spaces that have no questions yet."""
    mine = spaces_of(email)
    return sorted({p["topic"] for p in projects() if p["id"] in mine and not p["questions"]})


# ---- when raters rate
def sittings() -> list:
    """Each rater's sittings, newest first. A pause longer than the break starts a new one; the time is what was spent on the messages."""
    with db() as c:
        rows = c.execute("SELECT * FROM work ORDER BY email, at, rowid").fetchall()
    out, last = [], None
    for r in rows:
        start = r["at"] - r["secs"]
        if not last or last["email"] != r["email"] or start - last["end"] > BREAK:
            last = {"email": r["email"], "start": start, "end": r["at"], "secs": 0, "seen": set()}
            out.append(last)
        last["end"] = r["at"]
        last["secs"] += r["secs"]
        last["seen"].add((r["chat"], r["n"]))
    for x in out:
        x["messages"] = len(x.pop("seen"))
    return sorted(out, key=lambda x: -x["start"])


def delete_chat(cid: int) -> None:
    with db() as c:
        c.execute("DELETE FROM chats WHERE id=?", (cid,))


def chats() -> list:
    with db() as c:
        return [{"id": r["id"], "title": r["title"], "messages": json.loads(r["messages"])} for r in c.execute("SELECT * FROM chats ORDER BY id")]


def chat(cid: int) -> dict:
    with db() as c:
        r = c.execute("SELECT * FROM chats WHERE id=?", (cid,)).fetchone()
    if not r:
        raise LookupError("no such chat")
    return {"id": r["id"], "title": r["title"], "messages": json.loads(r["messages"])}


# ---- signals, scenarios and the order of lists
SCENARIOS = ["Lunar mission", "Gaming lobby", "Office team", "Hospital handover", "School group"]


def _setting(key: str, default):
    with db() as c:
        r = c.execute("SELECT v FROM settings WHERE k=?", (key,)).fetchone()
    return json.loads(r["v"]) if r else default


def _put(key: str, value) -> None:
    with db() as c:
        c.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (key, json.dumps(value)))


def seed() -> None:
    """Puts the starting signal families in the library, once: a family the owner deletes stays deleted."""
    if _setting("seeded", False):
        return
    _put("seeded", True)
    with db() as c:
        for i, (name, questions) in enumerate(S.FAMILIES):
            rows = [[f"s{i}-{j}", short, q, ""] for j, (short, q) in enumerate(questions)]
            c.execute("INSERT INTO sets(name, topic, questions, created) VALUES(?,?,?,?)", (name, "signals", json.dumps(rows), int(time.time())))


def ordered(name: str, items: list) -> list:
    """The items in the order the owner dragged them into; new ones follow."""
    at = {x: i for i, x in enumerate(_setting("order:" + name, []))}
    return sorted(items, key=lambda x: at.get(x["id"], len(at)))


def set_order(name: str, ids) -> None:
    if name not in ("projects", "sets") or not isinstance(ids, list) or not all(isinstance(x, int) for x in ids):
        raise ValueError("That list cannot be ordered")
    _put("order:" + name, ids[:500])


def order_questions(sid: int, keys) -> None:
    have = {x[0]: x for x in _own(sid)}
    if not isinstance(keys, list) or sorted(map(str, keys)) != sorted(have):
        raise ValueError("That order does not match the questions")
    _write(sid, [have[k] for k in keys])


def choose_signals(pid: int, ids) -> None:
    if space(pid)["locked"]:
        raise ValueError("Unlock the questions first")
    if not isinstance(ids, list):
        raise ValueError("Choose the signals")
    ids = list(dict.fromkeys(set_of(int(i))["id"] for i in ids))
    with db() as c:
        c.execute("UPDATE projects SET signals=? WHERE id=?", (json.dumps(ids), pid))


def scenarios() -> list:
    return _setting("scenarios", SCENARIOS)


def set_scenarios(names) -> None:
    if not isinstance(names, list):
        raise ValueError("Give the scenarios")
    kept = list(dict.fromkeys(n for n in (" ".join(str(x).split())[:60] for x in names) if n))[:100]
    _put("scenarios", kept)
    _put("scenario_notes", {n: t for n, t in scenario_notes().items() if n in kept})


def scenario_notes() -> dict:
    """The owner's own description of each scenario."""
    return _setting("scenario_notes", {})


def describe_scenario(name: str, text: str) -> None:
    if name not in scenarios():
        raise ValueError("No such scenario")
    text = str(text or "").strip()
    if len(text) > 1500:
        raise ValueError("That is too long")
    notes = {n: t for n, t in scenario_notes().items() if n != name}
    _put("scenario_notes", {**notes, name: text} if text else notes)


def set_scenario(pid: int, name: str) -> None:
    if name and name not in scenarios():
        raise ValueError("No such scenario")
    space(pid)
    with db() as c:
        c.execute("UPDATE projects SET scenario=? WHERE id=?", (name, pid))


def counts() -> dict:
    """Per project: answers given, and the yes answers to the escalation questions once they are locked."""
    keys, out = ("tension", "incident", "escalation", "breakdown", "deesc"), {}
    with db() as c:
        rows = c.execute("SELECT chats.project AS p, step1.codes, step1.locked FROM step1 JOIN chats ON chats.id = step1.chat").fetchall()
    for r in rows:
        x = out.setdefault(r["p"], {"rated": 0, **{k: 0 for k in keys}})
        x["rated"] += 1
        if r["locked"]:
            codes = json.loads(r["codes"])
            for k in keys:
                x[k] += codes.get(k) == "y"
    return out


def set_name(email: str, name: str) -> None:
    name = " ".join(str(name or "").split())[:60]
    if name:
        with db() as c:
            c.execute("INSERT OR REPLACE INTO people VALUES(?,?)", (email.lower(), name))


def raters(project: int | None = None) -> list:
    """Everyone invited or rating, over all projects or one: their sittings (first and last answer of each), how many messages, whether Play is on for them,
    and the notes and discussion comments of answers that are locked."""
    spaces = {p["id"]: p for p in projects()}
    with db() as c:
        names = {r["email"]: r["name"] for r in c.execute("SELECT * FROM people")}
        where = {r["id"]: (r["project"], r["title"]) for r in c.execute("SELECT id, project, title FROM chats")}
        work = c.execute("SELECT * FROM work ORDER BY email, at, rowid").fetchall()
        answers = c.execute("SELECT * FROM step1 ORDER BY ts").fetchall()
        talk = c.execute("SELECT * FROM agreed WHERE note<>'' ORDER BY ts").fetchall()
    inside = lambda cid: cid in where and (project is None or where[cid][0] == project)
    out = {}
    def person(email):
        return out.setdefault(email, {"email": email, "name": names.get(email, ""), "projects": [], "play": [], "rated": set(), "secs": 0, "sittings": [], "notes": []})
    for p in spaces.values():
        if project is None or p["id"] == project:
            for email in p["raters"]:
                person(email)["projects"].append(p["id"])
    last = {}
    for r in work:
        if not inside(r["chat"]):
            continue
        x, start = person(r["email"]), r["at"] - r["secs"]
        s = last.get(r["email"])
        if not s or start - s["end"] > BREAK:
            s = last[r["email"]] = {"start": start, "end": r["at"], "secs": 0, "seen": set()}
            x["sittings"].append(s)
        s["end"] = r["at"]; s["secs"] += r["secs"]; s["seen"].add((r["chat"], r["n"]))
        x["secs"] += r["secs"]
    for r in answers:
        if inside(r["chat"]):
            x, pid = person(r["email"]), where[r["chat"]][0]
            x["rated"].add((r["chat"], r["n"]))
            if pid in spaces and pid not in x["projects"]:
                x["projects"].append(pid)
            if r["locked"] and r["note"]:
                x["notes"].append({"title": where[r["chat"]][1], "n": r["n"], "text": r["note"], "kind": "Note", "at": r["ts"]})
    for r in talk:
        if inside(r["chat"]):
            for email in (r["a"], r["b"]):
                if email in out:
                    out[email]["notes"].append({"title": where[r["chat"]][1], "n": r["n"], "text": r["note"], "kind": "Comment", "at": r["ts"]})
    for x in out.values():
        x["play"] = [i for i in x["projects"] if spaces[i]["play"]]
        x["rated"] = len(x["rated"])
        x["sittings"] = [{"start": s["start"], "end": s["end"], "secs": s["secs"], "messages": len(s["seen"])} for s in reversed(x["sittings"])]
    return sorted(out.values(), key=lambda x: (x["name"] or x["email"]).lower())


# ---- rating: one message at a time, later messages hidden
def _order(email: str, cid: int, n: int) -> tuple:
    """Chats come in an order shuffled once for each rater; the messages of a chat come one after another, so later ones are never met first."""
    return hashlib.sha256(f"{email.lower()}|{cid}".encode()).hexdigest(), n


def _mine(c, email: str) -> dict:
    keys = {cid: {x[0] for x in q} for cid, q in questions_by_chat().items()}
    return {(r["chat"], r["n"]): r for r in c.execute("SELECT * FROM step1 WHERE email=?", (email.lower(),)) if _whole(r["codes"], keys.get(r["chat"]))}


def _whole(codes: str, keys) -> bool:
    return bool(keys) and keys <= set(json.loads(codes))


def progress(email: str) -> dict:
    """The counts and the chats whose messages are all locked."""
    allc = rating_chats(email)
    with db() as c:
        mine = _mine(c, email)
    keys = {(x["id"], n) for x in allc for n in range(1, len(x["messages"]) + 1)}
    mine = {k: v for k, v in mine.items() if k in keys}
    total = sum(len(x["messages"]) for x in allc)
    opened = [{"id": x["id"], "title": x["title"]} for x in allc
              if all((x["id"], n) in mine and mine[(x["id"], n)]["locked"] for n in range(1, len(x["messages"]) + 1))]
    return {"total": total, "done": len(mine), "unlocked": sum(1 for r in mine.values() if not r["locked"]), "chats": opened}


def extract(email: str, cid: int, n: int) -> dict:
    """The message to code and the messages before it. Nothing after it leaves the server here."""
    x = next((x for x in rating_chats(email) if x["id"] == cid), None)
    if not x:
        raise LookupError("no such chat")
    msgs = x["messages"]
    if not 1 <= n <= len(msgs):
        raise LookupError("no such message")
    first = max(1, n - limits()["context"])
    with db() as c:
        r = _mine(c, email).get((cid, n))
    answer = {"codes": json.loads(r["codes"]), "note": r["note"], "unsure": bool(r["unsure"]), "locked": bool(r["locked"])} if r else None
    asked = questions_by_chat()[cid]
    return {"chat": cid, "n": n, "play": play_of(email, cid), "questions": asked, "plain": {q[0]: Q.plain(q[0], q[3]) for q in asked}, "messages": [dict(msgs[i - 1], n=i) for i in range(first, n + 1)], "answer": answer}


def next_item(email: str, project: int | None = None):
    """The next message not yet coded: one chat at a time, its messages in order. With a project given, the next one of that project."""
    inside = None
    if project is not None:
        with db() as c:
            inside = {r[0] for r in c.execute("SELECT id FROM chats WHERE project=?", (project,))}
    todo = [(x["id"], n) for x in rating_chats(email) if inside is None or x["id"] in inside for n in range(1, len(x["messages"]) + 1)]
    with db() as c:
        mine = _mine(c, email)
    todo = [k for k in todo if k not in mine]
    return extract(email, *min(todo, key=lambda k: _order(email, *k))) if todo else None


def previous_item(email: str, cid: int = 0, n: int = 0):
    """The unlocked message coded just before (cid, n); with no message given, the last one coded."""
    with db() as c:
        rows = c.execute("SELECT chat, n, codes FROM step1 WHERE email=? AND locked=0 ORDER BY seq", (email.lower(),)).fetchall()
    seen = {x["id"]: keys_of(x["id"]) for x in rating_chats(email)}
    keys = [(r["chat"], r["n"]) for r in rows if r["chat"] in seen and _whole(r["codes"], seen[r["chat"]])]
    i = keys.index((cid, n)) if (cid, n) in keys else len(keys)
    return extract(email, *keys[i - 1]) if i > 0 else None


def save_step1(email: str, cid: int, n: int, codes, note: str, unsure: bool, secs: int = 0) -> None:
    extract(email, cid, n)                                      # a chat that is not theirs does not exist for them
    keys = keys_of(cid)
    if not isinstance(codes, dict) or set(codes) != keys or any(v not in ANSWERS for v in codes.values()):
        raise ValueError("Answer every question")
    note = str(note or "").strip()[:MAX_NOTE]
    if (unsure or "c" in codes.values()) and not note:
        raise ValueError("Give the reason")
    with db() as c:
        old = c.execute("SELECT locked, seq, codes FROM step1 WHERE email=? AND chat=? AND n=?", (email.lower(), cid, n)).fetchone()
        if old and not _whole(old["codes"], keys):                    # answers to other questions: the message is rated afresh
            old = None
        if old and old["locked"]:
            raise ValueError("This answer is locked")
        seq = old["seq"] if old else c.execute("SELECT COALESCE(MAX(seq), 0) + 1 FROM step1 WHERE email=?", (email.lower(),)).fetchone()[0]
        c.execute("INSERT OR REPLACE INTO step1 VALUES(?,?,?,?,?,?,0,?,?)", (email.lower(), cid, n, json.dumps(codes), note, int(bool(unsure)), seq, int(time.time())))
        c.execute("INSERT INTO work VALUES(?,?,?,?,?)", (email.lower(), cid, n, int(time.time()), max(0, min(int(secs), MAX_SECS))))


def lock_project(pid: int, on: bool) -> None:
    """The owner's lock on a project's questions: locked, they stay as they are now; unlocked, they follow the signals."""
    p = space(pid)
    with db() as c:
        c.execute("UPDATE projects SET frozen=? WHERE id=?", (json.dumps(p["questions"]) if on else "", pid))


def lock(email: str) -> None:
    p = progress(email)
    if p["done"] < p["total"]:
        raise ValueError("Code every message first")
    with db() as c:
        c.execute("UPDATE step1 SET locked=1 WHERE email=?", (email.lower(),))


# ---- the locked chat
def _codes(email: str, cid: int) -> dict:
    keys = keys_of(cid)
    with db() as c:
        return {r["n"]: json.loads(r["codes"]) for r in c.execute("SELECT n, codes FROM step1 WHERE email=? AND chat=? AND locked=1", (email.lower(), cid)) if _whole(r["codes"], keys)}


def locked_chat(email: str, cid: int) -> dict:
    if cid not in {x["id"] for x in rating_chats(email)}:
        raise LookupError("no such chat")
    x = chat(cid)
    codes = _codes(email, cid)
    if len(codes) < len(x["messages"]):
        raise LookupError("not locked")
    lim = limits()
    auto = marks_of(x["messages"], codes, lim["silence"], lim["reply"]) if Q.marked(questions_by_chat()[cid]) else {k: [] for k in ("T", "T'", "I", "E", "B", "D")}
    return {"id": cid, "title": x["title"], "messages": [dict(m, n=i) for i, m in enumerate(x["messages"], 1)], "auto": auto}


# ---- what the lab works out
def exchanges(msgs: list, silence_hours: int) -> list:
    """The exchange of every message. More than the limit of silence in a conversation starts a new one; a direct reply stays in the exchange it answers."""
    out, latest, count = [], {}, 0
    for i, m in enumerate(msgs):
        conv, at = m.get("conv", 1), m.get("at")
        prev = latest.get(conv)
        if m.get("reply"):
            ex = out[m["reply"] - 1]
        elif prev is None or (at is not None and prev[1] is not None and at - prev[1] > silence_hours * 60):
            count += 1
            ex = count
        else:
            ex = prev[0]
        out.append(ex)
        latest[conv] = (ex, at if at is not None else (prev[1] if prev else None))
    return out


def marks_of(msgs: list, codes: dict, silence_hours: int, reply: int) -> dict:
    """The marks, worked out from the five answers. In each exchange: T (and T') from tension with no attack before the incident; I the first incident;
    E the first escalation after I; B the first breakdown. D is every calming message."""
    yes = lambda k: sorted(n for n, v in codes.items() if v[k] == "y")
    ex = exchanges(msgs, silence_hours)
    attacks = {n for k in ATTACK for n in yes(k)}
    out = {"I": [], "E": [], "B": [], "D": yes("deesc")}
    onset = {}
    for n in yes("incident"):
        onset.setdefault(ex[n - 1], n)
    out["I"] = sorted(onset.values())
    for mark, key in (("E", "escalation"), ("B", "breakdown")):
        first = {}
        for n in yes(key):
            if mark == "B" or (ex[n - 1] in onset and n > onset[ex[n - 1]]):
                first.setdefault(ex[n - 1], n)
        out[mark] = sorted(first.values())
    early = {n for n in yes("tension") if n not in attacks}
    t = tension_marks(msgs, set(yes("tension")), silence_hours, reply, early, onset)
    return {**t, **out}


def tension_marks(msgs: list, tension: set, silence_hours: int, reply: int, may_mark: set | None = None, onset: dict | None = None) -> dict:
    """T: the first tense message of an exchange that another person answers with tension, within `reply` messages of the same conversation (a direct reply always counts).
    T': every later tense message of that exchange. A tense message that gets no tense answer, with no T before it, carries neither mark."""
    ex, seen, t, later = exchanges(msgs, silence_hours), set(), [], []

    def answered(n: int) -> bool:
        me, passed = msgs[n - 1], 0
        for k in range(n + 1, len(msgs) + 1):
            m = msgs[k - 1]
            if ex[k - 1] != ex[n - 1] or m.get("conv", 1) != me.get("conv", 1):
                continue
            passed += 1
            if k in tension and m["who"] != me["who"] and (passed <= reply or m.get("reply") == n):
                return True
        return False

    for n in sorted(tension if may_mark is None else may_mark):
        if ex[n - 1] in seen:
            later.append(n)
        elif answered(n) and n < (onset or {}).get(ex[n - 1], n + 1):
            t.append(n)
            seen.add(ex[n - 1])
    return {"T": t, "T'": later}


def followed_of(msgs: list, codes: dict, lim: dict) -> dict:
    """What followed each tense or calming message, worked out from everyone's answers: {n: {repair, resp, later, restored}}."""
    ex, out = exchanges(msgs, lim["silence"]), {}
    attack = lambda n: any(codes[n][k] == "y" for k in ATTACK)
    hostile = lambda n: attack(n) or codes[n]["incivility"] == "y"                   # an attack or rudeness
    tense = lambda n: hostile(n) or codes[n]["tension"] == "y"
    who = lambda n: msgs[n - 1]["who"]

    def after(n: int) -> list:                                  # the later messages of the same exchange and conversation
        conv = msgs[n - 1].get("conv", 1)
        return [k for k in range(n + 1, len(msgs) + 1) if ex[k - 1] == ex[n - 1] and msgs[k - 1].get("conv", 1) == conv]

    def answer(n: int, by: str | None = None):                  # the first answer by another person (by `by` when named) within reach; a direct reply always counts
        for i, k in enumerate(after(n)):
            if who(k) != who(n) and (by is None or who(k) == by) and (i < lim["reply"] or msgs[k - 1].get("reply") == n):
                return k
        return None

    for n in range(1, len(msgs) + 1):
        row, earlier = {}, [k for k in range(1, n) if ex[k - 1] == ex[n - 1]]
        if codes[n]["deesc"] == "y" and not attack(n) and any(tense(k) for k in earlier):
            inside = {who(k) for k in earlier if tense(k)}
            if who(n) in inside:
                to = who(msgs[n - 1]["reply"]) if msgs[n - 1].get("reply") else next((who(k) for k in reversed(earlier) if who(k) != who(n)), None)
                k = answer(n, to)
                row["repair"] = "unanswered" if k is None else "rejected" if hostile(k) else "accepted"
            else:                                               # from outside the conflict: the next messages decide
                near = after(n)[:lim["outsider"]]
                row["repair"] = "unanswered" if not near else "rejected" if any(map(hostile, near)) else "accepted"
        if tense(n):
            k = answer(n)
            row["resp"] = "none" if k is None else "hostile" if hostile(k) else "supportive" if codes[k]["kind"] == "y" else "constructive" if codes[k]["helpful"] == "y" else "neutral"
            if k is not None:
                near = after(k)[:lim["followed"]]
                row["later"] = "y" if any(codes[j]["deesc"] == "y" and who(j) != who(k) for j in near) else "n"
                calm = {who(j) for j in near if not tense(j)}
                row["restored"] = "y" if {who(n), who(k)} <= calm and not any(hostile(j) and who(j) in (who(n), who(k)) for j in near) else "n"
        if row:
            out[n] = row
    return out


# ---- results: agreement between two raters, from their original answers
def kappa(pairs: list):
    """Percent agreement and Cohen's kappa for a list of (a, b). Kappa is None when it is not defined."""
    n = len(pairs)
    if not n:
        return {"n": 0, "pct": None, "kappa": None}
    po = sum(a == b for a, b in pairs) / n
    cats = {x for p in pairs for x in p}
    pe = sum((sum(a == k for a, _ in pairs) / n) * (sum(b == k for _, b in pairs) / n) for k in cats)
    return {"n": n, "pct": round(100 * po), "kappa": None if pe >= 1 else round((po - pe) / (1 - pe), 2)}


def results(a: str, b: str, space: int | None = None) -> dict:
    a, b = a.lower(), b.lower()
    lim = limits()
    codes, labels = {k: [] for k in QUESTIONS}, {x[0]: x[1] for x in builtin()}
    asked = questions_by_chat()
    marks = {k: [] for k in ("T", "I", "E", "B")}
    fields = {k: [] for k in FOLLOW}
    diffs = []
    with db() as c:
        agreed = {(r["chat"], r["n"], r["code"]): r["value"] for r in c.execute("SELECT chat, n, code, value FROM agreed WHERE a=? AND b=?", (a, b))}

    with db() as c:
        where = {r["id"]: r["project"] for r in c.execute("SELECT id, project FROM chats")}
    for x in (x for x in chats() if space is None or where[x["id"]] == space):
        ca, cb = _codes(a, x["id"]), _codes(b, x["id"])
        for n in sorted(set(ca) & set(cb)):
            for k, label, *_ in asked[x["id"]]:
                labels[k] = label
                codes.setdefault(k, []).append((ca[n][k], cb[n][k]))
                if ca[n][k] != cb[n][k]:
                    diffs.append({"chat": x["id"], "title": x["title"], "n": n, "code": k, "a": ca[n][k], "b": cb[n][k], "agreed": agreed.get((x["id"], n, k)),
                                  "text": x["messages"][n - 1]["text"]})
        if min(len(ca), len(cb)) < len(x["messages"]) or not Q.marked(asked[x["id"]]):
            continue
        # marks and what followed come from the answers, which are settled message by message
        la, lb = (marks_of(x["messages"], v, lim["silence"], lim["reply"]) for v in (ca, cb))
        for k in marks:
            for i in range(max(len(la[k]), len(lb[k]))):
                marks[k].append((la[k][i] if i < len(la[k]) else None, lb[k][i] if i < len(lb[k]) else None))
        fa, fb = (followed_of(x["messages"], v, lim) for v in (ca, cb))
        for n in sorted(set(fa) | set(fb)):
            for f in FOLLOW:
                p, q = fa.get(n, {}).get(f), fb.get(n, {}).get(f)
                if p or q:
                    fields[f].append((p or "-", q or "-"))
    out_marks = {}
    for k, pairs in marks.items():
        both = [(p, q) for p, q in pairs if p is not None and q is not None]
        out_marks[k] = {"n": len(pairs), "same": sum(p == q for p, q in both), "one": len(pairs) - len(both),
                        "offsets": [q - p for p, q in both if p != q]}           # messages: positive means the second rater marked later
    return {"labels": labels, "codes": {k: kappa(v) for k, v in {**codes, **fields}.items()}, "marks": out_marks, "diffs": diffs,
            "unresolved": sum(1 for d in diffs if d["agreed"] == UNRESOLVED), "open": sum(1 for d in diffs if not d["agreed"])}


def agree(a: str, b: str, cid: int, n: int, code: str, value: str, note: str = "") -> None:
    """The value the two raters settled on after discussion (or unresolved). The original answers stay as they are."""
    hit = next((d for d in results(a, b)["diffs"] if d["chat"] == cid and d["n"] == n and d["code"] == code), None)
    if not hit:
        raise LookupError("no such difference")
    key = (a.lower(), b.lower(), cid, n, code)
    with db() as c:
        if not value:
            c.execute("DELETE FROM agreed WHERE a=? AND b=? AND chat=? AND n=? AND code=?", key)
        elif value in (UNRESOLVED, str(hit["a"]), str(hit["b"])):
            c.execute("INSERT OR REPLACE INTO agreed VALUES(?,?,?,?,?,?,?,?)", (*key, value, str(note)[:MAX_NOTE], int(time.time())))
        else:
            raise ValueError("Choose one of the two answers or unresolved")


# ---- invented practice chats
PRACTICE = (
    ("Water filter", """09:02 P1: P3, the water filter log is empty for yesterday.
09:03 P3: I did it. Check again.
09:05 P1: Checked twice. Nothing there.
09:05 P3: Sure. I must have imagined it then.
09:07 P2: Base, P2, starting the suit check, over.
09:08 P1: Some of us fill in the log before we go to bed.
09:10 P3: And some of us count other people's mistakes all day.
09:11 P1: Because you are careless and you never admit it.
09:12 P3: Say that again and I stop helping you with anything.
09:15 P2: Both of you, ten minutes break. Then we read the log together.
09:16 P1: Fine. P3, that was too harsh. Sorry.
09:18 P3: OK. I open the log at ten thirty."""),
    ("Late dinner", """19:40 P4: Dinner is ready. It is cold now, we waited.
19:42 P2: The sample run took longer. Go ahead without me next time.
19:44 P4: You could say that before we wait forty minutes.
19:45 P2: You are right. I am sorry, I forgot the radio.
19:46 P4: No problem. I warm your plate.
19:50 P1: Say again, which shelf for the sample box? Over.
19:51 P4: Lower shelf, left side. Over."""),
    ("Night shift", """22:00 P1: Who takes the night check?
22:01 P2: P3 can do it. P3 never does anything anyway.
22:02 P3: I did the last two nights.
22:02 P4: Ha, asleep on both.
22:03 P2: Useless on day shift, useless on night shift.
22:04 P3: Please stop.
22:05 P4: Oh, now the baby cries.
22:06 P2: Since P3 came, nothing here works. Let us plan without P3.
22:09 P3: Do the schedule without me. I am done talking tonight.
22:30 P1: Base, night check starts at 23:00, I take it."""),
    ("Plan from base", """08:00 MCC: New plan for today is attached. Sorry for the delay.
08:04 P2: Two hours late again. We lose the morning.
08:05 P1: We can still do the drill after lunch.
08:06 P2: If they sent it on time we would not be shouting at each other.
08:07 P1: We were shouting about the tools, not about the plan.
08:08 P2: Fine. Whatever you say.
14:00 P1: Drill done. It went well, thank you both.
14:02 P2: Thanks. Good work on the hatch."""),
)


def add_practice() -> int:
    have = {x["title"] for x in chats()}
    new = [(t, body) for t, body in PRACTICE if t not in have]
    for t, body in new:
        add_chat(t, body)
    return len(new)
