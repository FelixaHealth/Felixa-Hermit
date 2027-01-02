"""Invitations and simple sign-in for space raters. An invitation link works once; after it a rater signs in with Face ID or a fingerprint, or with a code sent by e-mail.
This way of signing in is open only to accounts that can do nothing but rate: never to an owner, an organization member, a Training Lab rater or an account with an authenticator."""
from __future__ import annotations
import hashlib, hmac, secrets, time
import auth, config, mail_html, mailout, store, teach_store as T
import asclepios_store as A, asclepios_team as W

LINK_HOURS, CODE_MINUTES, CODE_TRIES, RESEND_SECONDS = 72, 10, 5, 60


def _mac(code: str, email: str) -> str:
    return hmac.new(config.SECRET.encode(), f"{email}|{code}".encode(), hashlib.sha256).hexdigest()


def simple(email: str) -> bool:
    """True when this account may sign in by link or e-mailed code."""
    email = email.lower()
    u = store.get_owner(email)
    with A.db() as c:
        marked = c.execute("SELECT 1 FROM simple WHERE email=?", (email,)).fetchone()
    return bool(marked and u and not u["is_owner"] and not u["totp_secret"] and not store.all_memberships(email) and not T.is_teacher(email))


def invite(pid: int, email: str, by: str, role: str = "", name: str = "") -> dict:
    """With a role ("full" or "view") the person joins as a collaborator, otherwise as a rater. Gives the person the space and writes to them. Returns {"mail": sent | outbox | failed, "link": the address to pass on by hand when the mail did not go}."""
    space = A.space(pid)
    u = store.get_owner(email)
    if u and u["is_owner"]:
        raise ValueError("An owner rates every project already")
    if not role and pid in W.roles(email):
        raise ValueError("A collaborator of this project sees its results, so cannot rate it")
    if role:
        W.add(pid, email, role, name)
    if not u:
        store.put_owner(email, auth.hash_password(auth.new_token()), None, is_owner=False)
        with A.db() as c:
            c.execute("INSERT OR IGNORE INTO simple VALUES(?)", (email,))
    if not role:
        A.add_member(pid, email)
    with A.db() as c:
        c.execute("INSERT OR REPLACE INTO pending VALUES(?,?,?)", (email, pid, by))
    T.rater_id(email)
    if simple(email):
        token = auth.new_token()
        with A.db() as c:
            c.execute("DELETE FROM links WHERE email=? OR expires<?", (email, int(time.time())))
            c.execute("INSERT INTO links VALUES(?,?,?)", (auth.token_hash(token), email, int(time.time()) + LINK_HOURS * 3600))
        link, step = f"{config.PUBLIC_URL}/join.html?t={token}", f"Open the link, tap Join, then set up Face ID or your fingerprint. The link works once, for {LINK_HOURS} hours."
        later = f"Next time open {config.PUBLIC_URL}/research.html. Use Face ID or your fingerprint, or ask for a code by e-mail."
    else:
        link, step = f"{config.PUBLIC_URL}/research.html", "Open the link and sign in as you usually do."
        later = ""
    rid = T.rater_id(email)
    if space["train"]:
        later += " Finished ratings in this project help train Felixa models."
    if role:
        access = "full access" if role == "full" else "view access"
        subject = f"Your invitation to collaborate: {space['name']}"
        body = (f"Hello,\n\nYou are invited to work on the research project {space['name']} with {access}.\n\n{step}\n{link}\n\n{later}\n\n"
                f"Keep every chat and result confidential.\n\nQuestions: write to {config.MASTER_EMAIL}.\n")
        status = mailout.send(email, subject, body, "invite", sender=config.SEND_FROM)
        return {"mail": status, **({} if status == "sent" else {"link": link})}
    subject = f"Your invitation to rate: {space['name']}"
    body = (f"Hello,\n\nYou are invited to rate chats in {space['name']} ({space['topic']}). Your rater ID is {rid}.\n\n{step}\n{link}\n\n{later}\n\n"
            f"Keep every chat confidential. Do not copy, share or discuss them.\n\nQuestions: write to {config.MASTER_EMAIL}.\n")
    html = mail_html.to_customer(subject, f"{step} {later} Keep every chat confidential. Questions: write to {config.MASTER_EMAIL}.",
                                 [("Project", space["name"]), ("Topic", space["topic"].capitalize()), ("Your rater ID", rid)], "Join", link)
    status = mailout.send(email, subject, body, "invite", html=html, sender=config.SEND_FROM)
    return {"mail": status, **({} if status == "sent" else {"link": link})}


def accepted(email: str) -> None:
    """The first time an invited person gets in, the one who invited them is told. Once for each space."""
    email = email.lower()
    with A.db() as c:
        rows = c.execute("SELECT project, by FROM pending WHERE email=?", (email,)).fetchall()
        rows = [r for r in rows if c.execute("DELETE FROM pending WHERE email=? AND project=?", (email, r["project"])).rowcount]
    for r in rows:
        name = A.space(r["project"])["name"]
        as_rater = r["project"] not in W.roles(email)
        text = f"{email} (rater {T.rater_id(email)}) accepted your invitation to {name} and can rate now." if as_rater else f"{email} accepted your invitation to collaborate on {name}."
        mailout.send(r["by"], f"Invitation accepted: {name}", text + "\n", "accepted", sender=config.SEND_FROM)


def uninvite(pid: int, email: str) -> None:
    A.remove_member(pid, email)
    with A.db() as c:
        c.execute("DELETE FROM pending WHERE email=? AND project=?", (email, pid))
    _leave(email)


def remove_collaborator(pid: int, email: str) -> None:
    W.remove(pid, email)
    _leave(email)


def _leave(email: str) -> None:
    """Someone with no project left loses their open links, codes and sessions."""
    if not A.spaces_of(email) and not W.roles(email):
        with A.db() as c:
            c.execute("DELETE FROM links WHERE email=?", (email,))
            c.execute("DELETE FROM codes WHERE email=?", (email,))
        if simple(email):
            store.drop_all_sessions(email)


def _link(c, token: str):
    return c.execute("SELECT email FROM links WHERE token_hash=? AND expires>?", (auth.token_hash(token), int(time.time()))).fetchone()


def look(token: str) -> str:
    with A.db() as c:
        r = _link(c, token)
    if not r or not simple(r["email"]):
        raise LookupError("This link is not valid any more")
    return r["email"]


def use(token: str) -> str:
    email = look(token)
    with A.db() as c:
        if not c.execute("DELETE FROM links WHERE token_hash=?", (auth.token_hash(token),)).rowcount:      # two taps: only one signs in
            raise LookupError("This link is not valid any more")
    return email


def send_code(email: str) -> None:
    """Says nothing about whether the address is known."""
    if not simple(email) or not (A.spaces_of(email) or W.roles(email)):
        return
    now = int(time.time())
    with A.db() as c:
        old = c.execute("SELECT sent FROM codes WHERE email=?", (email,)).fetchone()
        if old and now - old["sent"] < RESEND_SECONDS:
            return
        code = f"{secrets.randbelow(10**6):06d}"
        c.execute("INSERT OR REPLACE INTO codes VALUES(?,?,?,0,?)", (email, _mac(code, email), now + CODE_MINUTES * 60, now))
    text = f"Your sign-in code is {code}. It works once, for {CODE_MINUTES} minutes. If you did not ask for it, do nothing."
    mailout.send(email, "Your sign-in code", text + "\n", "code", sender=config.SEND_FROM)


def check_code(email: str, code: str) -> bool:
    with A.db() as c:
        r = c.execute("SELECT * FROM codes WHERE email=? AND expires>? AND tries<?", (email, int(time.time()), CODE_TRIES)).fetchone()
        if not r:
            return False
        if not hmac.compare_digest(r["hash"], _mac(code, email)):
            c.execute("UPDATE codes SET tries=tries+1 WHERE email=?", (email,))
            return False
        c.execute("DELETE FROM codes WHERE email=?", (email,))
    return simple(email) and bool(A.spaces_of(email) or W.roles(email))


def post(h, p: str) -> bool:
    """The routes a person uses before they are signed in."""
    key = f"asc|{h._ip()}|{p}"
    if auth.blocked(key):
        h._err(429, "Too many attempts. Try again in 15 minutes."); return True
    b = h._body()
    email = str(b.get("email") or "").strip().lower()[:200]
    try:
        if p.endswith("/look"):
            h._json(200, {"email": look(str(b.get("token") or ""))})
        elif p.endswith("/use"):
            who = use(str(b.get("token") or "")); store.audit(who, "asclepios.join"); accepted(who); h._finish(who)
        elif p.endswith("/code"):
            auth.fail(key); send_code(email); h._json(200, {"ok": True})      # every request counts: at most five in fifteen minutes from one address
        elif p.endswith("/verify"):
            if not check_code(email, str(b.get("code") or "").strip()):
                auth.fail(key); h._err(401, "That code is not right")
            else:
                h._finish(email)
        else:
            h._err(404, "Not found")
    except LookupError:
        auth.fail(key); h._err(404, "This link is not valid any more")
    return True
