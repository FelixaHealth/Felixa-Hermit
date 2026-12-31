"""Asclepios practice: raters practise the study's rating on invented chats.

The data lives in its own SQLite file (asclepios.db). The training lab, its marks, its exports and the held-out file never read this file,
and this module never reads theirs (the one shared thing is the rater ID, so a person keeps one ID). No AI reading is stored here.
Invented chats only: mission messages are coded offline on the study laptop.

A message is {who, text, at (minutes or None), conv, reply (message number or None)}; numbers start at 1.
Each rater's original codes are never changed after they are locked; the values agreed after discussion are kept in a table of their own."""
from __future__ import annotations
import contextlib, hashlib, json, os, re, sqlite3, time
import config

PATH = os.environ.get("HERMIT_ASCLEPIOS_DB") or os.path.join(config.DATA, "asclepios.db")

STEP1 = ("tension", "incident", "escalation", "breakdown", "deesc")   # the same five questions for every message
ATTACK = ("incident", "escalation")
ANSWERS = ("y", "n", "c")                                   # yes, no, cannot classify
PER_MSG = {"repair": ("none", "accepted", "rejected", "unanswered", "c"),
           "resp": ("supportive", "constructive", "neutral", "hostile", "none", "c"), "later": ("y", "n", "c"), "restored": ("y", "n", "c")}
UNRESOLVED = "unresolved"
# Starting values, adjustable until rater practice is done: (value, lowest, highest)
LIMITS = {"reply": (3, 1, 20), "outsider": (2, 1, 20), "calm": (3, 1, 20), "silence": (4, 1, 72), "followed": (12, 1, 50), "context": (12, 0, 50)}
MAX_MSGS, MAX_TEXT, MAX_NOTE = 300, 600, 400
LINE = re.compile(r"^(?:d(?P<day>\d{1,3})\s+)?(?:(?P<h>[01]?\d|2[0-3]):(?P<m>[0-5]\d)\s+)?(?P<who>[A-Z]{1,6}\d{0,2})(?P<tags>(?:\s+[>#]\d{1,3})*)\s*:\s*(?P<text>\S.*)$")


def conn():
    c = sqlite3.connect(PATH, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS chats(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, messages TEXT NOT NULL, created INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS raters(email TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS step1(email TEXT NOT NULL, chat INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE, n INTEGER NOT NULL,
        codes TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', unsure INTEGER NOT NULL DEFAULT 0, locked INTEGER NOT NULL DEFAULT 0, seq INTEGER NOT NULL, ts INTEGER NOT NULL,
        PRIMARY KEY(email, chat, n));
    CREATE TABLE IF NOT EXISTS step2(email TEXT NOT NULL, chat INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE, marks TEXT NOT NULL,
        done INTEGER NOT NULL DEFAULT 0, ts INTEGER NOT NULL, PRIMARY KEY(email, chat));
    CREATE TABLE IF NOT EXISTS agreed(a TEXT NOT NULL, b TEXT NOT NULL, chat INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE, n INTEGER NOT NULL, code TEXT NOT NULL,
        value TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', ts INTEGER NOT NULL, PRIMARY KEY(a, b, chat, n, code));
    CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT NOT NULL);
    """)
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
        saved = {r["k"]: int(r["v"]) for r in c.execute("SELECT k, v FROM settings")}
    return {k: saved.get(k, v[0]) for k, v in LIMITS.items()}


def set_limit(key: str, value) -> None:
    if key not in LIMITS or not isinstance(value, int) or isinstance(value, bool) or not LIMITS[key][1] <= value <= LIMITS[key][2]:
        raise ValueError("That value is out of range")
    with db() as c:
        c.execute("INSERT INTO settings VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (key, str(value)))


# ---- raters
def set_rater(email: str, on: bool) -> None:
    with db() as c:
        if on:
            c.execute("INSERT OR IGNORE INTO raters VALUES(?)", (email.lower(),))
        else:
            c.execute("DELETE FROM raters WHERE email=?", (email.lower(),))


def raters() -> set:
    with db() as c:
        return {r["email"] for r in c.execute("SELECT email FROM raters")}


def rated() -> list:
    """Everyone who has given at least one answer."""
    with db() as c:
        return [r[0] for r in c.execute("SELECT email FROM step1 UNION SELECT email FROM step2")]


# ---- chats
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


def add_chat(title: str, text: str) -> int:
    msgs = parse(text)
    with db() as c:
        title = " ".join(str(title).split())[:60] or f"Chat {c.execute('SELECT COUNT(*) FROM chats').fetchone()[0] + 1}"
        return c.execute("INSERT INTO chats(title, messages, created) VALUES(?,?,?)", (title, json.dumps(msgs), int(time.time()))).lastrowid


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


# ---- step 1: one message at a time, later messages hidden
def _order(email: str, cid: int, n: int) -> tuple:
    """Chats come in an order shuffled once for each rater; the messages of a chat come one after another, so later ones are never met first."""
    return hashlib.sha256(f"{email.lower()}|{cid}".encode()).hexdigest(), n


def _mine(c, email: str) -> dict:
    return {(r["chat"], r["n"]): r for r in c.execute("SELECT * FROM step1 WHERE email=?", (email.lower(),)) if _whole(r["codes"])}


def _whole(codes: str) -> bool:
    return set(STEP1) <= set(json.loads(codes))


def progress(email: str) -> dict:
    """Step 1 counts and, per chat whose messages are all locked, its step 2 state."""
    allc = chats()
    with db() as c:
        mine = _mine(c, email)
        done2 = {r["chat"]: r["done"] for r in c.execute("SELECT chat, done FROM step2 WHERE email=?", (email.lower(),))}
    total = sum(len(x["messages"]) for x in allc)
    done = len(mine)
    opened = [{"id": x["id"], "title": x["title"], "done": bool(done2.get(x["id"]))} for x in allc
              if all((x["id"], n) in mine and mine[(x["id"], n)]["locked"] for n in range(1, len(x["messages"]) + 1))]
    return {"total": total, "done": done, "unlocked": sum(1 for r in mine.values() if not r["locked"]), "step2": opened}


def extract(email: str, cid: int, n: int) -> dict:
    """The message to code and the messages before it. Nothing after it leaves the server here."""
    x = chat(cid)
    msgs = x["messages"]
    if not 1 <= n <= len(msgs):
        raise LookupError("no such message")
    first = max(1, n - limits()["context"])
    with db() as c:
        r = _mine(c, email).get((cid, n))
    answer = {"codes": json.loads(r["codes"]), "note": r["note"], "unsure": bool(r["unsure"]), "locked": bool(r["locked"])} if r else None
    return {"chat": cid, "n": n, "messages": [dict(msgs[i - 1], n=i) for i in range(first, n + 1)], "answer": answer}


def next_item(email: str):
    """The next message not yet coded: one chat at a time, its messages in order."""
    todo = [(x["id"], n) for x in chats() for n in range(1, len(x["messages"]) + 1)]
    with db() as c:
        mine = _mine(c, email)
    todo = [k for k in todo if k not in mine]
    return extract(email, *min(todo, key=lambda k: _order(email, *k))) if todo else None


def previous_item(email: str, cid: int = 0, n: int = 0):
    """The unlocked message coded just before (cid, n); with no message given, the last one coded."""
    with db() as c:
        rows = c.execute("SELECT chat, n, codes FROM step1 WHERE email=? AND locked=0 ORDER BY seq", (email.lower(),)).fetchall()
    keys = [(r["chat"], r["n"]) for r in rows if _whole(r["codes"])]
    i = keys.index((cid, n)) if (cid, n) in keys else len(keys)
    return extract(email, *keys[i - 1]) if i > 0 else None


def save_step1(email: str, cid: int, n: int, codes, note: str, unsure: bool) -> None:
    if not isinstance(codes, dict) or set(codes) != set(STEP1) or any(v not in ANSWERS for v in codes.values()):
        raise ValueError("Answer all five")
    note = str(note or "").strip()[:MAX_NOTE]
    if (unsure or "c" in codes.values()) and not note:
        raise ValueError("Give the reason")
    extract(email, cid, n)
    with db() as c:
        old = c.execute("SELECT locked, seq, codes FROM step1 WHERE email=? AND chat=? AND n=?", (email.lower(), cid, n)).fetchone()
        if old and not _whole(old["codes"]):                    # answers to other questions: the message is rated afresh, and so is its chat's step 2
            c.execute("DELETE FROM step2 WHERE email=? AND chat=?", (email.lower(), cid))
            old = None
        if old and old["locked"]:
            raise ValueError("This answer is locked")
        seq = old["seq"] if old else c.execute("SELECT COALESCE(MAX(seq), 0) + 1 FROM step1 WHERE email=?", (email.lower(),)).fetchone()[0]
        c.execute("INSERT OR REPLACE INTO step1 VALUES(?,?,?,?,?,?,0,?,?)", (email.lower(), cid, n, json.dumps(codes), note, int(bool(unsure)), seq, int(time.time())))


def lock(email: str) -> None:
    p = progress(email)
    if p["done"] < p["total"]:
        raise ValueError("Code every message first")
    with db() as c:
        c.execute("UPDATE step1 SET locked=1 WHERE email=?", (email.lower(),))


# ---- step 2: the whole conversation
def _codes(email: str, cid: int) -> dict:
    with db() as c:
        return {r["n"]: json.loads(r["codes"]) for r in c.execute("SELECT n, codes FROM step1 WHERE email=? AND chat=? AND locked=1", (email.lower(), cid)) if _whole(r["codes"])}


def _opened(email: str, cid: int) -> dict:
    x = chat(cid)
    if len(_codes(email, cid)) < len(x["messages"]):
        raise LookupError("step 1 is not locked for this chat")
    return x


def step2(email: str, cid: int) -> dict:
    x = _opened(email, cid)
    with db() as c:
        r = c.execute("SELECT marks, done FROM step2 WHERE email=? AND chat=?", (email.lower(), cid)).fetchone()
    codes = _codes(email, cid)
    lim = limits()
    return {"id": cid, "title": x["title"], "messages": [dict(m, n=i) for i, m in enumerate(x["messages"], 1)],
            "codes": {str(n): v for n, v in codes.items()},
            "auto": marks_of(x["messages"], codes, lim["silence"], lim["reply"]), "marks": {"msg": json.loads(r["marks"]).get("msg", {}) if r else {}}, "done": bool(r and r["done"])}


def _clean_marks(marks, size: int) -> dict:
    if not isinstance(marks, dict):
        raise ValueError("Bad request")
    out = {}
    out["msg"] = {}
    for key, v in (marks.get("msg") or {}).items():
        if not (str(key).isdigit() and 1 <= int(key) <= size and isinstance(v, dict)):
            raise ValueError("Bad request")
        row = {}
        for f, val in v.items():
            if f in PER_MSG and val in PER_MSG[f]:
                row[f] = val
            elif f == "note":
                row[f] = str(val)[:MAX_NOTE]
            elif f == "unsure":
                row[f] = bool(val)
            elif val not in (None, ""):
                raise ValueError("Bad request")
        if row:
            out["msg"][str(int(key))] = row
    return out


def missing(codes: dict, marks: dict) -> list:
    """Messages that still need an answer before the chat can be finished: a calming message needs its repair result; a tense or hostile one its response type,
    and, when someone answered, the two questions about what followed. An unsure or cannot classify answer needs its reason."""
    out = []
    for n, c in sorted(codes.items()):
        m = marks["msg"].get(str(n), {})
        tense = "y" in [c["tension"], *(c[k] for k in ATTACK)]
        short = (c["deesc"] == "y" and "repair" not in m) or (tense and "resp" not in m) \
            or (tense and m.get("resp") not in (None, "none", "c") and ("later" not in m or "restored" not in m))
        unclear = (m.get("unsure") or "c" in [m.get(f) for f in PER_MSG]) and not m.get("note", "").strip()
        if short or unclear:
            out.append(n)
    return out


def save_step2(email: str, cid: int, marks, done: bool) -> None:
    x = _opened(email, cid)
    marks = _clean_marks(marks, len(x["messages"]))
    if done and (short := missing(_codes(email, cid), marks)):
        raise ValueError("Still open: message " + ", ".join(map(str, short)))
    with db() as c:
        old = c.execute("SELECT done FROM step2 WHERE email=? AND chat=?", (email.lower(), cid)).fetchone()
        if old and old["done"]:
            raise ValueError("This chat is locked")
        c.execute("INSERT OR REPLACE INTO step2 VALUES(?,?,?,?,?)", (email.lower(), cid, json.dumps(marks), int(bool(done)), int(time.time())))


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


def results(a: str, b: str) -> dict:
    a, b = a.lower(), b.lower()
    silence, reply = limits()["silence"], limits()["reply"]
    codes = {k: [] for k in STEP1}
    marks = {k: [] for k in ("T", "I", "E", "B")}
    fields = {k: [] for k in PER_MSG}
    diffs = []
    with db() as c:
        done = {(r["email"], r["chat"]): json.loads(r["marks"]) for r in c.execute("SELECT email, chat, marks FROM step2 WHERE done=1 AND email IN (?,?)", (a, b))}
        agreed = {(r["chat"], r["n"], r["code"]): r["value"] for r in c.execute("SELECT chat, n, code, value FROM agreed WHERE a=? AND b=?", (a, b))}

    def differ(x, n, code, va, vb):
        diffs.append({"chat": x["id"], "title": x["title"], "n": n, "code": code, "a": va, "b": vb, "agreed": agreed.get((x["id"], n, code)),
                      "text": x["messages"][n - 1]["text"] if 1 <= n <= len(x["messages"]) else ""})

    for x in chats():
        ca, cb = _codes(a, x["id"]), _codes(b, x["id"])
        for n in sorted(set(ca) & set(cb)):
            for k in STEP1:
                codes[k].append((ca[n][k], cb[n][k]))
                if ca[n][k] != cb[n][k]:
                    differ(x, n, k, ca[n][k], cb[n][k])
        if min(len(ca), len(cb)) == len(x["messages"]):
            la, lb = marks_of(x["messages"], ca, silence, reply), marks_of(x["messages"], cb, silence, reply)
            for k in marks:                                     # the marks follow from the answers, which are settled message by message
                for i in range(max(len(la[k]), len(lb[k]))):
                    marks[k].append((la[k][i] if i < len(la[k]) else None, lb[k][i] if i < len(lb[k]) else None))
        ma, mb = done.get((a, x["id"])), done.get((b, x["id"]))
        if ma is None or mb is None:
            continue
        for i in range(1, len(x["messages"]) + 1):
            va, vb = ma["msg"].get(str(i), {}), mb["msg"].get(str(i), {})
            for f in PER_MSG:
                p, q = va.get(f), vb.get(f)
                if p is None and q is None:
                    continue
                fields[f].append((p or "-", q or "-"))
                if p != q:
                    differ(x, i, f, p or "-", q or "-")
    out_marks = {}
    for k, pairs in marks.items():
        both = [(p, q) for p, q in pairs if p is not None and q is not None]
        out_marks[k] = {"n": len(pairs), "same": sum(p == q for p, q in both), "one": len(pairs) - len(both),
                        "offsets": [q - p for p, q in both if p != q]}           # messages: positive means the second rater marked later
    return {"codes": {k: kappa(v) for k, v in {**codes, **fields}.items()}, "marks": out_marks, "diffs": diffs,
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
