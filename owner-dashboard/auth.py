"""Owner sign-in: scrypt password, 6-digit authenticator code, sessions, rate limit. Standard library only."""
import base64, hashlib, hmac, os, secrets, struct, threading, time
import config

# ---- passwords
def hash_password(pw: str) -> str:
    salt = os.urandom(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=64 * 1024 * 1024, dklen=32)
    return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(h).decode()

def check_password(pw: str, stored: str) -> bool:
    try:
        _, s, h = stored.split("$")
        got = hashlib.scrypt(pw.encode(), salt=base64.b64decode(s), n=2**15, r=8, p=1, maxmem=64 * 1024 * 1024, dklen=32)
        return hmac.compare_digest(got, base64.b64decode(h))
    except Exception:
        return False

# ---- authenticator code (RFC 6238, 30 s, 6 digits)
def new_totp_secret() -> str:
    return base64.b32encode(os.urandom(20)).decode().rstrip("=")

def _code(secret: str, counter: int) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    d = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    o = d[-1] & 15
    return f"{(struct.unpack('>I', d[o:o + 4])[0] & 0x7FFFFFFF) % 10**6:06d}"

def check_totp(secret: str, code: str, last_counter: int):
    """Returns the matching counter (one-time use) or None."""
    code = (code or "").strip()
    if not (code.isdigit() and len(code) == 6):
        return None
    now = int(time.time()) // 30
    for c in (now - 1, now, now + 1):
        if c > last_counter and hmac.compare_digest(_code(secret, c), code):
            return c
    return None

def needs_code(u) -> bool:
    """True when signing in to Master with this account's password also asks for the authenticator code."""
    return bool(u["totp_secret"]) and not config.NO_2FA and not u["totp_off"]

# ---- short-lived ticket between the password step and the code step
def make_ticket(email: str) -> str:
    exp = int(time.time()) + 300
    msg = f"{email}|{exp}"
    sig = hmac.new(config.SECRET.encode(), msg.encode(), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{msg}|{sig}".encode()).decode()

def read_ticket(t: str):
    try:
        email, exp, sig = base64.urlsafe_b64decode(t.encode()).decode().rsplit("|", 2)
        good = hmac.new(config.SECRET.encode(), f"{email}|{exp}".encode(), hashlib.sha256).hexdigest()
        return email if hmac.compare_digest(sig, good) and int(exp) > time.time() else None
    except Exception:
        return None

# ---- sessions
def new_token() -> str:
    return secrets.token_urlsafe(32)

def token_hash(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()

# ---- rate limit: 5 failures in 15 minutes per key
_fails: dict = {}
_lock = threading.Lock()

def blocked(key: str) -> bool:
    with _lock:
        v = [t for t in _fails.get(key, []) if t > time.time() - 900]
        _fails[key] = v
        return len(v) >= 5

def fail(key: str):
    with _lock:
        _fails.setdefault(key, []).append(time.time())

def clear(key: str):
    with _lock:
        _fails.pop(key, None)
