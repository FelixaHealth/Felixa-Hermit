"""The people of a licensed organisation, for Felixa Phantom and for a copy of the Hermit app that has no gateway of its own (docs/LICENSE_API.md, routes 15 to 23). Reached from licensing.get and licensing.post, so it is off until HERMIT_LICENSE=1.

The Master is the one place people are kept: the same accounts, memberships and invitations the Hermit app uses (store.py). Phantom keeps nothing about them.
A person signs in with e-mail, password and the 6-digit passcode of their authenticator app. The answer is an install token bound to that person, in the shape `activate` gives, so everything else
(the status every few minutes, the caps, the lock) works as it does for a device opened with a code. Taking the person out of the organisation, on any page, stops their token (licensing._install).
The rules of the Members list are the ones of the Hermit app (gateway.py): an admin manages everybody (so does the owner of this Master, who signs in to the owner's own organisation with e-mail and password); a device opened with a licence code or the owner's code adds Collaborators and Guests,
never an Admin, never an address that already has an account, and leaves an Admin as it is. The Hermit app's Members page reaches the same people two ways: through the gateway of its own address (gateway.py, a cookie)
or, in a copy opened with a code or a sign-in (the door at www.felixahealth.com/hermit/app/, an installed copy, which has no gateway), through these routes with the token of the device (MANAGE_PRODUCTS).
Hermit also keeps the environments each person may open (`envs`); Phantom has none. Sign-in stays with LOGIN_PRODUCTS."""
from __future__ import annotations
import logging, re, secrets, sqlite3, threading, time
from urllib.parse import quote

import auth, config, store
import licensing as L

MEMBER_PRODUCTS = ("phantom", "hermit")                      # the products whose people these routes keep (the invitation page, accept, serves both)
MANAGE_PRODUCTS = MEMBER_PRODUCTS                            # whose Members list a device with a licence token may read and, as an admin or with a code, change (an installed copy of the Hermit app has no gateway)
LOGIN_PRODUCTS = ("phantom", "hermit")                       # the sign-in, forgot-password and first-login routes
MAX_MEMBERS = 200
HOURS = 72                                                   # how long an invitation stays valid
CODE_LEN = 12                                                # a new member of the Hermit app gets an access code of 12 letters and numbers (the alphabet of the licence codes): the same invitation as the link, short enough to type at the door
ADMINS_ONLY = "Only an admin can add or change an admin."
ENV_ID = re.compile(r"[A-Za-z0-9_.:-]{1,64}")                # the same rule as the gateway
SLOW = "Too many tries. Wait a few minutes and try again."
NOBODY = "scrypt$AAAAAAAAAAAAAAAAAAAAAA==$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="      # a password hash nobody has: an unknown address takes as long as a known one
SIGNIN_PER_HOUR, JOIN_PER_HOUR, WRITE_PER_HOUR = 300, 200, 600            # per calling address. The caller is the app's server, so these only stop a flood; the locks below stop guessing
WRITES = ("/api/license/members", "/api/license/members/update", "/api/license/members/remove", "/api/license/members/invite")

# 5 wrong tries for one account lock that account for 15 minutes (auth.blocked); 40 wrong tries from anywhere in 10 minutes pause every sign-in for a few minutes, as at the Hermit app
_FAILS: list = []
_LOCK = threading.Lock()


def _all_fail() -> None:
    with _LOCK:
        _FAILS.append(time.time())


def _all_blocked() -> bool:
    with _LOCK:
        _FAILS[:] = [t for t in _FAILS if t > time.time() - 600]
        return len(_FAILS) >= 40


def _err(h, status: int, key: str, msg: str) -> None:
    L._reply(h, status, {"error": msg, "code": key})


def _begin(h, products=None):
    """(body, product) of a public route, or None after the answer 'Unknown product' was sent."""
    b = L._body(h)
    prod = b.get("product")
    if not (isinstance(prod, str) and prod in (products or MEMBER_PRODUCTS)):
        _err(h, 400, "bad_product", "Unknown product")
        return None
    return b, prod


def _is_product(org_id: str, prod: str) -> bool:
    with L._db() as c:
        r = c.execute("SELECT product FROM licenses WHERE org_id=?", (org_id,)).fetchone()
    return bool(r) and L.product_of(r) == prod


def _person(org: str, email: str):
    return next((m for m in store.app_members(org) if m["email"] == email), None)


def _envs(v, role: str):
    """The environments a person of the Hermit app may open: 'all' (always for an Admin, and when asked for) or a list of environment ids. None when there is nothing usable."""
    if role == "Admin" or v == "all":
        return "all"
    if isinstance(v, list) and 1 <= len(v) <= 50 and all(isinstance(x, str) and ENV_ID.fullmatch(x) for x in v):
        return list(dict.fromkeys(v))
    return None


def _new_code() -> str:
    return "".join(secrets.choice(L.CODE_ALPHABET) for _ in range(CODE_LEN))


def _show_code(code: str) -> str:
    """An access code in groups of four, the way a message writes it: K7M2-9QXB-4TNA."""
    return "-".join(code[i:i + 4] for i in range(0, CODE_LEN, 4))


def _invite_key(raw) -> str:
    """What an invitation is looked up by. An access code (12 letters and numbers, typed in any case, with spaces or dashes) is read as the capitals the link carries. The long token of an older link stays exactly as it is."""
    t = str(raw or "")
    n = L._norm_code(t)
    return n if len(n) == CODE_LEN and all(ch in L.CODE_ALPHABET for ch in n) else t


# ---- sign-in: e-mail and password, then the passcode of the authenticator app
def signin(h) -> None:
    got = _begin(h, LOGIN_PRODUCTS)
    if not got:
        return
    b, prod = got
    if L._too_many(h, "msignin", SIGNIN_PER_HOUR):
        return _err(h, 429, "slow_down", SLOW)
    email = str(b.get("email", "")).strip().lower()[:200]
    key = f"licpw|{email}"
    if auth.blocked(key) or _all_blocked():
        return _err(h, 429, "slow_down", SLOW)
    u = store.get_owner(email) if email else None
    ok = auth.check_password(str(b.get("password", ""))[:200], u["pw_hash"] if u else NOBODY) and bool(u)
    if not ok:
        auth.fail(key); _all_fail()
        return _err(h, 401, "bad_login", "Email or password is not right.")
    code_here = prod != "phantom" or config.PHANTOM_SIGNIN_CODE                 # Phantom people sign in with e-mail and password: the code was given once, when the account was made
    if u["totp_secret"] and not config.NO_2FA and not u["totp_off"] and code_here:       # the same rule as at Master's own sign-in: the passcode comes next
        return L._reply(h, 200, {"step": "code", "ticket": auth.make_ticket(f"lic:{prod}:{email}")})        # the ticket names this product: the Hermit app's passcode step does not take it
    auth.clear(key)
    _finish(h, email, prod)


def signin_code(h) -> None:
    got = _begin(h, LOGIN_PRODUCTS)
    if not got:
        return
    b, prod = got
    bits = (auth.read_ticket(str(b.get("ticket", ""))) or "").split(":", 2)
    if len(bits) != 3 or bits[0] != "lic" or bits[1] != prod:
        return _err(h, 401, "again", "Sign in again.")
    email = bits[2]
    key = f"liccode|{email}"
    if auth.blocked(key) or _all_blocked():
        return _err(h, 429, "slow_down", SLOW)
    u = store.get_owner(email)
    n = auth.check_totp(u["totp_secret"], str(b.get("code", "")), u["totp_last"]) if u and u["totp_secret"] else None
    if n is None:
        auth.fail(key); _all_fail()
        return _err(h, 401, "bad_passcode", "That passcode is not right.")
    store.set_totp_last(email, n); auth.clear(key); auth.clear(f"licpw|{email}")
    _finish(h, email, prod)


def forgot(h) -> None:
    """Forgot password: a one-time link goes to the account's e-mail (the same mail and page as at Master's own sign-in). The answer is the same whether the account exists or not."""
    got = _begin(h, LOGIN_PRODUCTS)
    if not got:
        return
    b, prod = got
    if L._too_many(h, "mforgot", 30):
        return _err(h, 429, "slow_down", SLOW)
    import mailer
    email = str(b.get("email", "")).strip().lower()[:200]
    key = "mforgot|" + email
    if auth.blocked(key):
        return _err(h, 429, "slow_down", SLOW)
    auth.fail(key)                                                              # counts every ask: five an address per 15 minutes
    sent = False
    try:
        acct = store.get_owner(email) if email else None
        if mailer.enabled() and re.fullmatch(r"[^@\s]{1,64}@[^@\s]{1,200}", email) and acct and (store.all_memberships(email) or acct["is_owner"]):          # a member, or the owner of this Master (who signs in here too)
            tok = auth.new_token(); store.create_reset(email, auth.token_hash(tok), hours=2); store.audit(email, "forgot_password")
            sent = bool(mailer.reset_password(email, f"/reset.html?token={tok}&app={prod}", app=prod))          # the link opens the reset page of this app (Hermit or Phantom), and it ends at that app's sign-in
            logging.getLogger("hermit").info("forgot password: the reset link was %s", "sent" if sent else "NOT sent (see the mail line above)")
    except Exception:
        # whatever goes wrong while making or sending the link, the answer stays the same as for a stranger (a 500 only for an account that exists would tell who has one); the cause goes to the log
        logging.getLogger("hermit").exception("forgot password: the reset link could not be made or sent")
        sent = False
    L._reply(h, 200, {"ok": True, "mail": mailer.enabled(), "sent": sent if mailer.enabled() else False})


def setup(h) -> None:
    """The first login of a new trial: the device that was activated chooses a password. The account is for the organisation's contact e-mail and makes them its admin.
    Only for a device with no person yet, in an organisation with nobody yet, and only when that address has no account."""
    got = _begin(h, LOGIN_PRODUCTS)
    if not got:
        return
    b, prod = got
    if L._too_many(h, "msetup", JOIN_PER_HOUR):
        return _err(h, 429, "slow_down", SLOW)
    pw = str(b.get("password", ""))
    if not config.MIN_PASSWORD <= len(pw) <= 200:
        return _err(h, 400, "short_password", f"Use a password of at least {config.MIN_PASSWORD} characters.")
    with L._db() as c:
        r = L._install(h, c)
        lic = c.execute("SELECT contact_email, contact_name, product FROM licenses WHERE org_id=?", (r["org_id"],)).fetchone() if r else None
    if not r or not lic or L.product_of(lic) != prod:
        return _err(h, 401, "again", "Not allowed")
    email = (lic["contact_email"] or "").strip().lower()
    if r["member"] or store.list_users(r["org_id"]) or not L.EMAIL.fullmatch(email):
        return _err(h, 409, "not_first", "This organisation already has a login. Sign in with it.")
    if not store.add_member_account(email, r["org_id"], "admin", auth.hash_password(pw)):
        return _err(h, 409, "has_account", "That e-mail address already has a login. Sign in with it.")
    store.app_member_put(r["org_id"], email, lic["contact_name"] or email.split("@")[0], "Admin", "all")
    with L._db(immediate=True) as c:
        c.execute("UPDATE lic_installs SET member=? WHERE token_hash=?", (email, r["token_hash"]))
        L.store_audit(c, email, "lic.member_setup", r["org_id"], None)
    L._reply(h, 200, {"ok": True, "email": email})


def _finish(h, email: str, prod: str) -> None:
    """The person is who they say they are. They enter the first organisation of this product they belong to (lowest id), with a device token bound to them and the answer `activate` gives.
    The owner of this Master enters the owner's own organisation of the product (the one the owner code opens), with full access: when they belong to no customer organisation, and also when a row of the Members list names them in the owner's own organisation (they stay the owner there, never a Collaborator).
    A locked organisation still answers, with its state, so the app can show the reason."""
    mine = store.all_memberships(email)
    with L._db() as c:
        ids = sorted(r["org_id"] for r in c.execute("SELECT org_id FROM licenses WHERE product=?", (prod,)) if r["org_id"] in mine)
    acct = store.get_owner(email)
    owner_org = None
    if acct and acct["is_owner"] and (not ids or L._find_owner_org(prod) in ids):
        owner_org = L._owner_org(prod)                                              # before the transaction: it may make the organisation (store.create_org opens its own connection)
    elif not ids:
        return _err(h, 403, "no_org", "This account has no organisation here. Ask your admin.")
    org = owner_org or ids[0]
    with L._db(immediate=True) as c:
        if owner_org:
            L.ensure_license(org, c, product=prod); L._keep_open(c, org, prod)
        token = L._new_token(c, org, ("owner " if owner_org else "member ") + email)
        c.execute("UPDATE lic_installs SET member=? WHERE token_hash=?", (email, L._thash(token)))
        st = L.status_of(c, org)
        L.store_audit(c, email, "lic.owner_signin" if owner_org else "lic.member_signin", org, None)
    store.app_member_seen(org, email)                                           # outside the transaction: store opens its own connection
    me = _person(org, email) or {}
    role = "Admin" if owner_org else (me.get("role") or "Guest")
    L._reply(h, 200, {"token": token, **st, "you": {"email": email, "name": me.get("name") or email.split("@")[0], "role": role}})


# ---- an invitation: the person opens the link, chooses a password and adds the app to their authenticator
def invitation(h) -> None:
    got = _begin(h)
    if not got:
        return
    b, prod = got
    if L._too_many(h, "mjoin", JOIN_PER_HOUR):
        return _err(h, 429, "slow_down", SLOW)
    inv = store.read_invite(auth.token_hash(_invite_key(b.get("token"))))
    if not inv or not _is_product(inv["org_id"], prod):                         # an invitation to a Hermit organisation is not one for Phantom
        return _err(h, 404, "gone", "This invitation is not valid any more.")
    L._reply(h, 200, {"email": inv["email"], "organization": inv["org_name"], "min_password": config.MIN_PASSWORD, "passcode": not config.NO_2FA})


def accept(h) -> None:
    got = _begin(h)
    if not got:
        return
    b, prod = got
    if L._too_many(h, "mjoin", JOIN_PER_HOUR):
        return _err(h, 429, "slow_down", SLOW)
    pw = str(b.get("password", ""))
    if not config.MIN_PASSWORD <= len(pw) <= 200:
        return _err(h, 400, "short_password", f"Use a password of at least {config.MIN_PASSWORD} characters.")
    th = auth.token_hash(_invite_key(b.get("token")))
    inv = store.read_invite(th)
    if not inv or not _is_product(inv["org_id"], prod):
        return _err(h, 404, "gone", "This invitation is not valid any more.")
    secret = None if config.NO_2FA else auth.new_totp_secret()
    try:
        email = store.accept_invite(th, auth.hash_password(pw), secret)
    except sqlite3.IntegrityError:
        return _err(h, 409, "has_account", "That e-mail address already has an account. Sign in with it.")
    if not email:
        return _err(h, 404, "gone", "This invitation is not valid any more.")
    store.audit(email, "member.accept", inv["org_id"], None)
    out = {"ok": True, "email": email, "organization": inv["org_name"]}
    if secret:
        issuer = L.pname(prod)
        out.update(secret=secret, uri=f"otpauth://totp/{quote(issuer)}:{quote(email, safe='@+')}?secret={secret}&issuer={quote(issuer)}")
    L._reply(h, 200, out)


# ---- the Members list, for a device with a token
def _caller(h):
    """(organisation, the member this device belongs to or None, the product, whether that member is the owner of this Master) for a valid token of an organisation of a MEMBER_PRODUCTS product that is not locked. Otherwise the answer was sent and this is None.
    The owner signs in to the owner's own organisation without being a member of it (_finish): the device is named "owner <e-mail>", the same three facts licensing._install lets through."""
    with L._db() as c:
        r = L._install(h, c)
        st = L.status_of(c, r["org_id"]) if r else None
        owner = bool(r and r["member"] and (r["label"] or "").startswith("owner ") and c.execute("SELECT 1 FROM users WHERE email=? AND is_owner=1", (r["member"],)).fetchone())          # the same connection: another one would find the database locked
    if not r:
        _err(h, 401, "again", "Not allowed")
        return None
    if st["product"] not in MANAGE_PRODUCTS:
        L._fail(h, 404, "Not found")
        return None
    if st["state"] == "locked":
        _err(h, 403, "locked", "This licence is locked")
        return None
    return r["org_id"], r["member"], st["product"], owner


def _join_link(prod: str, tok):
    """The link of an invitation for a Hermit organisation: its join page at the gateway address. Phantom's page builds its own from the token."""
    if prod != "hermit" or not tok:
        return None
    import gateway
    host = gateway.app_host()
    return ("https://" + host + "/join.html?token=" + tok) if host else None


def _invite(org: str, email: str, role: str, prod: str):
    """A new invitation (an older one to the same address stops working): ('invited', token), or ('existing', None) when the address has an account and was added at once. ValueError: not possible.
    For the Hermit app the token is an access code the person can type at the door, and its link carries the same code. Phantom's link carries a long token."""
    try:
        store.revoke_invite(org, email)
    except LookupError:
        pass
    tok = _new_code() if prod == "hermit" else auth.new_token()
    res = store.create_invite(email, org, "admin" if role == "Admin" else "viewer", auth.token_hash(tok))
    return res, (None if res == "existing" else tok)


def _sent(prod: str, tok) -> dict:
    """What the answer adds to the token. The Hermit app gets the join link and the access code in groups of four (both None when the address has an account and there is nothing to send); Phantom builds its own link from the token."""
    return {"link": _join_link(prod, tok), "code": _show_code(tok) if tok else None} if prod == "hermit" else {}


def members(h, method: str, p: str) -> None:
    """Everybody with a token may read the list. Changing it is for an admin (the Master role decides, never the page; the owner of this Master, signed in with e-mail and password, is one in the owner's own organisation) and for a device opened with a code.
    A code is a shared key, so it never makes an admin: only an admin gives, changes, removes or re-invites an Admin, and only an admin adds a person who already has an account."""
    got = _caller(h)
    if not got:
        return
    org, actor, prod, owner = got
    boss = actor is not None and (owner or store.member_role(org, actor) == "admin")
    admin = actor is None or boss
    if method == "GET":
        return L._reply(h, 200, {"members": store.app_members(org), "can_manage": admin, "can_admin": boss, "you": actor, "passcode": not config.NO_2FA})
    if p not in WRITES:
        return L._fail(h, 404, "Not found")
    if not admin:
        return _err(h, 403, "admins_only", "Only an admin can change the members.")
    if L._too_many(h, "mwrite", WRITE_PER_HOUR):
        return _err(h, 429, "slow_down", SLOW)
    b = L._body(h)
    by = actor or "lic:" + org
    email = str(b.get("email", "")).strip().lower()
    if not L.EMAIL.fullmatch(email):
        return _err(h, 400, "bad_email", "Enter their email, so the invitation can be sent.")
    mine = {"hours": HOURS, "passcode": not config.NO_2FA}
    if p == "/api/license/members":
        name = " ".join(str(b.get("name", "")).split())[:80]
        if len(name) < 2:
            return _err(h, 400, "bad_name", "Enter a name.")
        role = str(b.get("role", ""))
        if role not in store.APP_ROLES:
            return _err(h, 400, "bad_role", "Pick a role.")
        if role == "Admin" and not boss:
            return _err(h, 403, "admins_only", ADMINS_ONLY)
        envs = _envs(b.get("envs"), role) if prod == "hermit" else "all"        # only the Hermit app has environments
        if envs is None:
            return _err(h, 400, "bad_envs", "Pick at least one environment.")
        if store.is_member(org, email):
            return _err(h, 409, "already", "That person is already a member.")
        if email == actor:                                                      # only the owner gets here (they are no member of their own organisation): a row in their own name would be of no use to them, and the invitation has nothing to send
            return _err(h, 409, "yourself", "That is your own address, and as the owner you already have full access. Add the address of the person who should join.")
        if not boss and store.get_owner(email):
            return _err(h, 409, "has_account", "That e-mail address already has an account. An admin has to add them.")
        if len(store.app_members(org)) >= MAX_MEMBERS:
            return _err(h, 400, "full", "That is as many people as one workplace can hold for now.")
        try:
            res, tok = _invite(org, email, role, prod)
        except ValueError as e:
            return _err(h, 400, "bad", str(e))
        store.app_member_put(org, email, name, role, envs); store.audit(by, "member.add", org, email)
        return L._reply(h, 200, {**mine, "member": _person(org, email), "existing": res == "existing", "token": tok, **_sent(prod, tok)})
    cur = _person(org, email)
    if not cur:
        return _err(h, 404, "not_found", "There is no such member.")
    if cur["role"] == "Admin" and not boss:
        return _err(h, 403, "admins_only", ADMINS_ONLY)
    if p == "/api/license/members/remove":
        try:
            store.app_member_remove(org, email)
        except LookupError:
            return _err(h, 404, "not_found", "There is no such member.")
        except ValueError as e:
            return _err(h, 400, "bad", str(e))
        with L._db(immediate=True) as c:                                        # their devices stop at once (licensing._install would stop them at the next call anyway); the devices of the owner of this Master, who is no member there, stay
            c.execute("UPDATE lic_installs SET revoked_at=? WHERE org_id=? AND member=? AND revoked_at IS NULL AND COALESCE(label, '') NOT LIKE 'owner %'", (L._now(), org, email))
        store.audit(by, "member.remove", org, email)
        return L._reply(h, 200, {"ok": True})
    if p == "/api/license/members/invite":                                      # a new link for somebody who has not accepted: the old one stops working
        if cur["status"] != "invited":
            return _err(h, 409, "joined", "They have already joined.")
        try:
            res, tok = _invite(org, email, cur["role"], prod)
        except ValueError as e:
            return _err(h, 400, "bad", str(e))
        store.audit(by, "member.invite", org, email)
        return L._reply(h, 200, {**mine, "member": _person(org, email), "existing": res == "existing", "token": tok, **_sent(prod, tok)})
    role = b.get("role")                                                        # update: a new role and, for the Hermit app, new environments
    role = None if role is None else str(role)
    if role is not None and role not in store.APP_ROLES:
        return _err(h, 400, "bad_role", "Pick a role.")
    if role == "Admin" and not boss:
        return _err(h, 403, "admins_only", ADMINS_ONLY)
    envs = None
    if prod == "hermit" and "envs" in b:
        envs = _envs(b.get("envs"), role or cur["role"])
        if envs is None:
            return _err(h, 400, "bad_envs", "Pick at least one environment.")
    if role is None and envs is None:
        return _err(h, 400, "nothing", "Nothing to change.")
    try:
        store.app_member_update(org, email, role, envs)
    except LookupError:
        return _err(h, 404, "not_found", "There is no such member.")
    except ValueError as e:
        return _err(h, 400, "bad", str(e))
    store.audit(by, "member.update", org, email)
    L._reply(h, 200, {"member": _person(org, email)})


# ---- dispatch (from licensing.get and licensing.post)
def get(h, p: str) -> None:
    if p == "/api/license/members":
        return members(h, "GET", p)
    L._fail(h, 404, "Not found")


def post(h, p: str) -> None:
    if p == "/api/license/member/signin":
        return signin(h)
    if p == "/api/license/member/signin/code":
        return signin_code(h)
    if p == "/api/license/member/forgot":
        return forgot(h)
    if p == "/api/license/member/setup":
        return setup(h)
    if p == "/api/license/member/invitation":
        return invitation(h)
    if p == "/api/license/member/accept":
        return accept(h)
    if p in WRITES:
        return members(h, "POST", p)
    L._fail(h, 404, "Not found")
