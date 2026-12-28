"""Felixa's agreement: the documents, who accepted which, and the copy sent by e-mail (sections 27 and 28 of the agreement).

The documents are the files in legal/ (or HERMIT_LEGAL_DIR), named <page>-<version>.md. The newest version is the current one and older files stay, so every accepted version can still be read.
The wording shown, the three boxes included, comes from those files and nowhere else.
Nothing asks anybody to accept until all three documents are there: a box must never point at a document that does not exist.
An acceptance is one row for each document: account, document, version, SHA-256 of the file, the action and the time. Rows are only added, never changed or removed."""
import hashlib, hmac, html, json, logging, os, re, secrets, time

import config, store

log = logging.getLogger("hermit")

# (page, document id, name, recorded action), in the order of the three boxes in the agreement
DOCS = (("terms", "felixa-terms", "Felixa Software Licence and Terms of Service", "agreed"),
        ("privacy-policy", "felixa-privacy-policy", "Felixa Privacy Policy", "acknowledged"),
        ("acceptable-use", "felixa-acceptable-use", "Felixa Responsible AI and Acceptable Use Policy", "agreed"))
BOX_KEYS = ("terms", "privacy", "acceptable_use")
PAGES = tuple(d[0] for d in DOCS)
# The optional box under the three: sharing chats for training. Never required, never ticked for anybody, and asked here only (the apps do not ask it again).
TRAINING_TEXT = "I agree to share chats I choose, to help improve Felixa."
TRAINING_PAGES = {"/legal/training": "hermit", "/legal/training-phantom": "phantom"}
EMAIL = re.compile(r"[^@\s]{1,64}@[^@\s]{1,200}\.[^@\s.]{2,}")
COOKIE = "hg_terms"                      # a browser without an account of its own (signed in by access code or licence)
COOKIE_LIFE = 400 * 86400

SCHEMA = """
CREATE TABLE IF NOT EXISTS terms_acceptances(id INTEGER PRIMARY KEY AUTOINCREMENT, account TEXT NOT NULL, email TEXT NOT NULL, org_id TEXT NOT NULL DEFAULT '',
    doc TEXT NOT NULL, version TEXT NOT NULL, sha256 TEXT NOT NULL, action TEXT NOT NULL, at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS terms_by_account ON terms_acceptances(account, doc, sha256);
CREATE TRIGGER IF NOT EXISTS terms_no_change BEFORE UPDATE ON terms_acceptances BEGIN SELECT RAISE(ABORT, 'acceptance records are only added'); END;
CREATE TRIGGER IF NOT EXISTS terms_no_delete BEFORE DELETE ON terms_acceptances BEGIN SELECT RAISE(ABORT, 'acceptance records are only added'); END;
"""


# ---- the documents
def _dir():
    return os.environ.get("HERMIT_LEGAL_DIR") or os.path.join(config.ROOT, "legal")


def versions(page):
    """{version: file path} of one document."""
    out = {}
    try: names = os.listdir(_dir())
    except OSError: return out
    for n in names:
        m = re.fullmatch(re.escape(page) + r"-(\d+\.\d+)\.md", n)
        if m: out[m.group(1)] = os.path.join(_dir(), n)
    return out


def read(page, version=None):
    """(version, text, sha256) of the current (or the named) version, else None."""
    have = versions(page)
    if not have: return None
    version = version or max(have, key=lambda v: tuple(int(x) for x in v.split(".")))
    if version not in have: return None
    with open(have[version], "rb") as f: raw = f.read()
    return version, raw.decode("utf-8"), hashlib.sha256(raw).hexdigest()


def boxes():
    """The "Electronic Acceptance" part of the current agreement: (the sentence above the boxes, the three box texts, the paragraphs under them), word for word. None when it is not there."""
    got = read("terms")
    if not got: return None
    lines = [l.strip() for l in got[1].splitlines()]
    try: start = lines.index("Electronic Acceptance")
    except ValueError: return None
    intro, ticks, notes = "", [], []
    for l in lines[start + 1:]:
        if l == "Our Commitment": break
        if not l: continue
        if l.startswith("☐"): ticks.append(l[1:].strip())
        elif not ticks: intro = l
        else: notes.append(l)
    return (intro, ticks, notes) if intro and len(ticks) == len(DOCS) else None


def active():
    """Is acceptance asked for? Only when all three documents are there."""
    return all(versions(p) for p in PAGES) and boxes() is not None


# ---- the records
def accepted(account):
    """Has this account accepted the current version of all three documents?"""
    if not account: return False
    with store.db() as c:
        c.executescript(SCHEMA)
        for page, doc, _, _ in DOCS:
            got = read(page)
            if not got or not c.execute("SELECT 1 FROM terms_acceptances WHERE account=? AND doc=? AND version=? AND sha256=? LIMIT 1", (account, doc, got[0], got[2])).fetchone():
                return False
    return True


def seen(account):
    """Has this account ever accepted the agreement, in any version? The screen belongs to the first run only."""
    if not account: return False
    with store.db() as c:
        c.executescript(SCHEMA)
        return all(c.execute("SELECT 1 FROM terms_acceptances WHERE account=? AND doc=? LIMIT 1", (account, doc)).fetchone() for _, doc, _, _ in DOCS)


def record_training(account, email, org, offer, yes):
    """The answer to the optional box, a no as much as a yes, kept beside the three acceptances."""
    with store.db() as c:
        c.executescript(SCHEMA)
        c.execute("INSERT INTO terms_acceptances(account,email,org_id,doc,version,sha256,action,at) VALUES(?,?,?,?,?,?,?,?)",
                  (account, email, org or "", "felixa-training", str(offer["version"]), offer["hash"], "agreed" if yes else "declined", int(time.time())))


def record(account, email, org=""):
    now = int(time.time())
    with store.db() as c:
        c.executescript(SCHEMA)
        for page, doc, _, action in DOCS:
            version, _, sha = read(page)
            c.execute("INSERT INTO terms_acceptances(account,email,org_id,doc,version,sha256,action,at) VALUES(?,?,?,?,?,?,?,?)", (account, email, org or "", doc, version, sha, action, now))


def history(account):
    """The rows of one account, oldest first."""
    with store.db() as c:
        c.executescript(SCHEMA)
        rows = c.execute("SELECT account,email,org_id,doc,version,sha256,action,at FROM terms_acceptances WHERE account=? ORDER BY id", (account,)).fetchall()
    return [dict(zip(("account", "email", "org_id", "doc", "version", "sha256", "action", "at"), tuple(r))) for r in rows]


def send_copy(email, app="hermit"):
    """A short mail with a button to the agreement that was accepted, and links to the two policies, each naming its exact words, so the same
    words can be read, printed and saved later. Never raises; a send that fails stays in the outbox."""
    try:
        import licensing, mail_html
        base = config.PUBLIC_URL
        (first, *others) = [(name, f"{base}/legal/{page}/{read(page)[2][:12]}") for page, _, name, _ in DOCS]
        heading = "You accepted the Felixa terms"
        intro = f"{time.strftime('%B %d, %Y', time.gmtime()).replace(' 0', ' ')} (UTC)\nRead, print or save them any time."
        button = "Read your terms"
        links = [(label, url) for label, (_, url) in zip(("Privacy Policy", "Acceptable Use Policy"), others)]
        body = mail_html.text(heading, intro, [], button, first[1]) + "".join(f"{label}: {url}\n" for label, url in links)
        html = mail_html.render(app, heading, intro, [], button, first[1], links=links)
        licensing._mail(email, "Your Felixa terms", body, "terms_copy", html)
    except Exception as e:
        log.warning("copy of the terms not sent: %s", type(e).__name__)


# ---- the browser that has no account of its own
def _sig(rid):
    return hmac.new(config.SECRET.encode(), ("terms|" + rid).encode(), hashlib.sha256).hexdigest()


def browser_of(h):
    """The id this browser got when it accepted, or None."""
    for part in (h.headers.get("Cookie") or "").split(";"):
        k, _, v = part.strip().partition("=")
        rid, _, sig = v.partition(".")
        if k == COOKIE and re.fullmatch(r"[0-9a-f]{32}", rid) and hmac.compare_digest(sig, _sig(rid)): return rid
    return None


def account_of(h, email):
    """The account identifier: the person's own when they signed in with one, else this browser's."""
    if email: return "user:" + email.strip().lower()
    rid = browser_of(h)
    return "browser:" + rid if rid else None


def needed(h, email, account=None):
    """Asked once per person, before first use. `account` names who is asked when it is not the signed-in person or this browser: a device that holds a licence (Phantom signs in that way)."""
    return active() and not seen(account or account_of(h, email))


def training_offer(app):
    """What the optional box shows, or None while contributions are off."""
    if not config.CONTRIBUTE: return None
    import contribute
    cur = contribute.terms(app)
    return {"text": TRAINING_TEXT, "url": "legal/training" + ("-phantom" if app == "phantom" else ""), "version": cur["version"], "hash": cur["hash"]}


def wording(app="hermit"):
    """The words of the agreement for a screen that is shown before anybody is signed in (Create your login): the same text as the accept screen."""
    if not active(): return {"active": False}
    intro, ticks, notes = boxes()
    offer = training_offer(app)
    return {"active": True, "intro": intro, "notes": notes,
            "boxes": [{"key": k, "text": x, "url": "legal/" + d[0]} for k, x, d in zip(BOX_KEYS, ticks, DOCS)],
            "training": offer}


# ---- the accept screen's two calls
def state(h, email, app, logout="api/logout", account=None, training=False):
    """`training`: this person's plan lets them share chats, so the optional box is offered."""
    if not needed(h, email, account): return {"needed": False}
    intro, ticks, notes = boxes()
    out = {"needed": True, "email": email or "", "intro": intro, "notes": notes, "app": app, "logout": logout,
           "boxes": [{"key": k, "text": t, "url": "legal/" + d[0]} for k, t, d in zip(BOX_KEYS, ticks, DOCS)]}
    offer = training_offer(app) if training else None
    if offer: out["training"] = offer
    return out


def accept(h, body, email, org="", app="hermit", account=None, training=False, install=False):
    """(status, answer, headers) for "Accept and Continue". A ticked optional box comes as `training`: the hash of the sharing terms that were shown."""
    if not active(): return 404, {"error": "Not found"}, []
    ticks = body.get("boxes") if isinstance(body.get("boxes"), dict) else {}
    if not all(ticks.get(k) is True for k in BOX_KEYS): return 400, {"error": "Tick all three boxes to continue."}, []
    offer = training_offer(app) if training else None
    yes = bool(offer and body.get("training"))
    if yes and body["training"] != offer["hash"]: return 409, {"error": "The sharing terms changed. Load this page again."}, []
    heads = []
    if email:
        account, to = "user:" + email.strip().lower(), email.strip().lower()
    else:
        to = str(body.get("email") or "").strip().lower()[:200]
        if not EMAIL.fullmatch(to): return 400, {"error": "Type your e-mail address. Your copy of the terms goes there."}, []
    if not account or (install and not browser_of(h)):
        rid = browser_of(h) or secrets.token_hex(16)
        account = account or "browser:" + rid
        heads = [("Set-Cookie", f"{COOKIE}={rid}.{_sig(rid)}; Path=/; HttpOnly; SameSite=Lax; Max-Age={COOKIE_LIFE}" + ("; Secure" if config.SECURE_COOKIE else ""))]
    if not accepted(account):
        record(account, to, org)
        send_copy(to, app)
    if offer and (yes or not body.get("sharing")):                       # `sharing`: this install said yes before; leaving the box empty does not undo that
        record_training(account, to, org, offer, yes)
    out = {"ok": True}
    if yes:                                                              # a "yes" to sharing, kept apart from the agreement: its own record and its own switch in Settings
        import contribute
        iid, token = contribute.give(app, contribute.terms(app))
        out["training"] = {"install_id": iid, "token": token, "version": offer["version"]}
    return 200, out, heads


# ---- the public pages
def _inline(t):
    out, last = [], 0
    for m in re.finditer(r"\[([^\]]+)\]\((https://[^)\s]+)\)", t):
        out.append(html.escape(t[last:m.start()])); out.append(f'<a href="{html.escape(m.group(2))}">{html.escape(m.group(1))}</a>'); last = m.end()
    out.append(html.escape(t[last:]))
    return "".join(out)


def to_html(text):
    """The document's own words, laid out: the first line is the title, numbered lines are headings, "* " lines are a list. Nothing is added, left out or reworded."""
    out, items, first = [], [], True

    def flush():
        if items: out.append("<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>"); items.clear()
    for raw in text.splitlines():
        line = raw.strip()
        if not line: continue
        if line.startswith("* "): items.append(_inline(line[2:])); continue
        flush()
        if first: out.append(f"<h1>{_inline(line.lstrip('# '))}</h1>"); first = False
        elif line.startswith("## "): out.append(f"<h2>{_inline(line[3:])}</h2>")
        elif re.match(r"\d+\.\d+ \S", line) and len(line) < 100: out.append(f"<h3>{_inline(line)}</h3>")
        elif (re.match(r"\d+\. [A-Z]", line) and len(line) < 100) or line in ("Electronic Acceptance", "Our Commitment"): out.append(f"<h2>{_inline(line)}</h2>")
        else: out.append(f"<p>{_inline(line)}</p>")
    flush()
    return "\n".join(out)


def page(path):
    """(status, bytes) for /legal/<page>, and for one exact text of it: /legal/<page>/<start of its SHA-256> (or /<version>, as earlier mails have it)."""
    m = re.fullmatch(r"/legal/(" + "|".join(PAGES) + r")(?:/(\d+\.\d+|[0-9a-f]{12}))?/?", path)
    want = m.group(2) if m else None
    if want and "." not in want:
        want = next((v for v in versions(m.group(1)) if read(m.group(1), v)[2].startswith(want)), "none")
    got = read(m.group(1), want) if m else None
    if not got: return 404, b"Not found"
    name = next(d[2] for d in DOCS if d[0] == m.group(1))
    links = " · ".join(f'<a href="/legal/{p}">{html.escape(n)}</a>' for p, _, n, _ in DOCS if versions(p) and p != m.group(1))
    return 200, (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                 f'<title>{html.escape(name)}</title><link rel="stylesheet" href="/legal.css?v=1"></head>'
                 f'<body><main class="doc">\n{to_html(got[1])}\n<p class="more">{links}</p></main></body></html>').encode("utf-8")


def training_page(product):
    """The sharing terms as a page, so the optional box has something to read."""
    import contribute
    text = "\n".join("* " + line[2:] if line.startswith("- ") else line for line in contribute.terms(product)["text"].splitlines())
    name = "Sharing chats for training"
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{name}</title><link rel="stylesheet" href="/legal.css?v=1"></head><body><main class="doc">\n{to_html(text)}\n</main></body></html>').encode("utf-8")


def public(h, path):
    """Answers the open pages (nobody has to be signed in to read them). True when the request was one of them."""
    if path == "/legal.css":
        with open(os.path.join(config.ROOT, "web", "legal.css"), "rb") as f: h._send(200, f.read(), "text/css")
        return True
    if path in TRAINING_PAGES and config.CONTRIBUTE:
        h._send(200, training_page(TRAINING_PAGES[path]), "text/html")
        return True
    if path.startswith("/legal/"):
        status, body = page(path)
        h._send(status, body, "text/html" if status == 200 else "text/plain")
        return True
    return False
