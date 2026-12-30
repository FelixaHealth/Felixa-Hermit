"""Voice recordings saved in the Hermit app: the sound, its name, its folder and its text, on the server's volume, so they are there on every device (as in Felixa Phantom).
Each belongs to one organization and, inside it, to the person who signed in with their own account; people who came in with the access code share one list, as they share the code.
They are kept in a database of their own: the words and the sound never go into Master's records, its logs or its reports. Standard library only."""
import contextlib, hashlib, json, math, os, re, shutil, sqlite3, threading

import atrest
import config

MOST = 45_000_000            # one sound; a larger one (a long video) keeps its text only, as in Felixa Phantom
MOST_TEXT = 2_000_000        # the name, folder and text of one recording
ROOM_ORG = 500_000_000       # all recordings of one organization
ROOM_ALL = 2_000_000_000     # all recordings together: the same volume holds Master's own records
KEEP_FREE = 1_000_000_000    # never fill the volume: this much stays free
LOCK = threading.Lock()      # one save at a time, so the room that is left is counted right

FULL = "There is no room for more recordings. Delete old ones and try again."


class Refused(Exception):
    def __init__(self, status, code, message):
        super().__init__(message); self.status, self.code, self.message = status, code, message


def keeps():
    """Off: recordings are kept on the person's own device and the server takes no new one. What was saved before can still be read and deleted. HERMIT_KEEP_RECORDINGS=1 keeps them on the server again."""
    return os.environ.get("HERMIT_KEEP_RECORDINGS", "").strip() == "1"


def folder():
    return os.path.join(config.DATA, "recordings")


@contextlib.contextmanager
def _db():
    os.makedirs(folder(), mode=0o700, exist_ok=True)
    c = sqlite3.connect(os.path.join(folder(), "recordings.db"), timeout=10); c.row_factory = sqlite3.Row
    try:
        with c:
            c.execute("CREATE TABLE IF NOT EXISTS rec(id INTEGER PRIMARY KEY AUTOINCREMENT, org TEXT NOT NULL, who TEXT NOT NULL, digest TEXT NOT NULL, mime TEXT NOT NULL, size INTEGER NOT NULL, "
                      "body TEXT NOT NULL, UNIQUE(org, who, digest))")
            yield c
    finally:
        c.close()


def _file(rid):
    return os.path.join(folder(), f"{int(rid)}.sound")


def _text(v, most, what):
    if not isinstance(v, str) or not v.strip() or len(v) > most: raise Refused(400, "bad_recording", f"The recording has no {what}.")
    return v.strip()


def _number(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else 0


def _words(meta):
    """What the app may keep about a recording. Anything else it sends is dropped."""
    out = {"name": _text(meta.get("name"), 200, "name"), "folder": _text(meta.get("folder"), 200, "folder"), "recorded": _number(meta.get("recorded")), "began": _number(meta.get("began")) or None,
           "seconds": _number(meta.get("seconds")), "ext": re.sub(r"[^A-Za-z0-9]", "", str(meta.get("ext") or ""))[:8]}
    if meta.get("env"):                          # the environment it was made in
        out["env"], out["envName"] = str(meta["env"])[:40], str(meta.get("envName") or "")[:200]
    lines = meta.get("lines")
    if isinstance(lines, list):
        out["lines"] = [{"text": str(x.get("text") or ""), "start": _number(x.get("start")), "end": _number(x.get("end")), "who": int(_number(x.get("who")))} for x in lines if isinstance(x, dict)]
    else:
        out["text"] = str(meta.get("text") or "")
    return out


def _mime(v):
    v = str(v or "")
    return v if re.fullmatch(r"(audio|video)/[A-Za-z0-9.+-]{1,40}(; ?codecs=[A-Za-z0-9.,\"' -]{1,60})?", v) else "application/octet-stream"


def _public(row):
    return {**json.loads(atrest.dec_text(row["body"])), "id": row["id"], "digest": row["digest"], "mime": row["mime"], "size": row["size"]}


def _row(c, org, who, rid):
    r = c.execute("SELECT * FROM rec WHERE id=? AND org=? AND who=?", (rid, org, who)).fetchone()
    if not r: raise Refused(404, "no_recording", "That recording is gone.")
    return r


def listing(org, who):
    with _db() as c:
        return [_public(r) for r in c.execute("SELECT * FROM rec WHERE org=? AND who=? ORDER BY id DESC", (org, who))]


def add(org, who, raw):
    """`raw` is one line of JSON, a new line, then the sound. Sound and text are kept together or not at all; the same sound is never kept twice. Answers (recording, was it there already)."""
    head, _, sound = raw.partition(b"\n")
    if len(head) > MOST_TEXT: raise Refused(413, "too_large", "The text of that recording is too large to keep.")
    try: meta = json.loads(head)
    except Exception: meta = None
    if not isinstance(meta, dict): raise Refused(400, "bad_recording", "That recording could not be read.")
    words = _words(meta)
    if len(sound) > MOST: sound = b""
    digest = hashlib.sha256(sound).hexdigest() if sound else str(meta.get("digest") or "")
    if not re.fullmatch(r"[0-9a-f]{64}", digest): raise Refused(400, "bad_recording", "That recording could not be read.")
    body = atrest.enc_text(json.dumps(words, ensure_ascii=False))
    need = len(sound) + len(body)
    with LOCK, _db() as c:
        same = c.execute("SELECT * FROM rec WHERE org=? AND who=? AND digest=?", (org, who, digest)).fetchone()
        if same: return _public(same), True
        used = lambda where="", args=(): c.execute("SELECT COALESCE(SUM(size+LENGTH(CAST(body AS BLOB))),0) FROM rec " + where, args).fetchone()[0]
        if used("WHERE org=?", (org,)) + need > ROOM_ORG or used() + need > ROOM_ALL or shutil.disk_usage(folder()).free - need < KEEP_FREE:
            raise Refused(507, "no_room", FULL)
        rid = c.execute("INSERT INTO rec(org,who,digest,mime,size,body) VALUES(?,?,?,?,?,?)", (org, who, digest, _mime(meta.get("mime")), len(sound), body)).lastrowid
        if sound:
            part = _file(rid) + ".part"
            try:
                with os.fdopen(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f: f.write(atrest.enc_bytes(sound))
                os.replace(part, _file(rid))
            except OSError:
                with contextlib.suppress(OSError): os.remove(part)
                raise Refused(507, "no_room", FULL)          # the row is taken back with the transaction
        return _public(_row(c, org, who, rid)), False


def change(org, who, rid, new):
    """A new name or folder."""
    with _db() as c:
        words = json.loads(atrest.dec_text(_row(c, org, who, rid)["body"]))
        for key in ("name", "folder"):
            if key in new: words[key] = _text(new[key], 200, key)
        c.execute("UPDATE rec SET body=? WHERE id=?", (atrest.enc_text(json.dumps(words, ensure_ascii=False)), rid))
        return _public(_row(c, org, who, rid))


def remove(org, who, rid):
    with _db() as c:
        _row(c, org, who, rid)
        c.execute("DELETE FROM rec WHERE id=?", (rid,))
        with contextlib.suppress(FileNotFoundError): os.remove(_file(rid))


def sound(org, who, rid):
    with _db() as c:
        r = _row(c, org, who, rid)
    if not r["size"]: raise Refused(404, "no_sound", "The sound of this recording was not kept.")
    with open(_file(rid), "rb") as f: return r["mime"], atrest.dec_bytes(f.read())


def handle(h, method, path, org, actor):
    """The routes under /api/gate/recordings, for somebody the gateway has already found to be signed in. A change must say it sends JSON or raw bytes, which another website's form cannot do."""
    who = actor or ""
    try:
        n = int(h.headers.get("Content-Length") or 0)
        ctype = (h.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if path == "/api/gate/recordings":
            if method == "GET": return h._json(200, {"recordings": listing(org, who)})
            if method == "POST" and ctype == "application/octet-stream":
                if not keeps(): raise Refused(410, "device_only", "Hermit was updated: recordings are now kept on your device. Reload the app.")
                if n > MOST + MOST_TEXT: raise Refused(413, "too_large", "That recording is too large to keep.")
                rec, again = add(org, who, h.rfile.read(n))
                return h._json(200, {"recording": rec, "again": again})
        m = re.fullmatch(r"/api/gate/recordings/(\d{1,12})(/sound|/delete)?", path)
        if m:
            rid, what = int(m.group(1)), m.group(2)
            if method == "GET" and what == "/sound":
                mime, data = sound(org, who, rid)
                return h._send(200, data, mime, headers=[("Content-Disposition", "attachment")])
            if method == "POST" and what != "/sound" and ctype == "application/json" and n <= 20000:
                if what == "/delete":
                    remove(org, who, rid); return h._json(200, {"ok": True})
                try: new = json.loads(h.rfile.read(n) or b"{}")
                except Exception: new = None
                if not isinstance(new, dict): raise Refused(400, "bad_request", "That request could not be read.")
                return h._json(200, {"recording": change(org, who, rid, new)})
        raise Refused(404, "not_found", "Not found.")
    except Refused as e:
        h.close_connection = True                                  # a body that was not read must not be taken for the next request
        return h._json(e.status, {"code": e.code, "message": e.message})
    except atrest.Locked:
        h.close_connection = True
        return h._json(503, {"code": "locked", "message": "Recordings are locked for the moment. Please contact Felixa."})


def seal_jobs():
    """What was saved before storage was encrypted: the text of each recording and its sound."""
    jobs = [lambda: atrest.seal_rows(os.path.join(folder(), "recordings.db"), "rec", "id", ("body",))]
    if os.path.isdir(folder()):
        jobs += [lambda p=os.path.join(folder(), name): atrest.seal_file(p) for name in sorted(os.listdir(folder())) if name.endswith(".sound")]
    return jobs
