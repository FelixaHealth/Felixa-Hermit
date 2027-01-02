"""Settings from the environment. Nothing secret is stored in the code."""
import os, secrets

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("HERMIT_DATA", os.path.join(ROOT, "data"))
os.makedirs(DATA, mode=0o700, exist_ok=True)

HOST = os.environ.get("HERMIT_HOST", "127.0.0.1")
PORT = int(os.environ.get("HERMIT_PORT", "8810"))
SECURE_COOKIE = os.environ.get("HERMIT_SECURE", "0") == "1"      # set to 1 when served over HTTPS
DEMO = os.environ.get("HERMIT_DEMO", "0") == "1"                  # fills an empty database with demo data
MIN_PASSWORD = max(1, int(os.environ.get("HERMIT_MIN_PASSWORD", "12")))   # 12 by default; lower it only on a private test machine
NO_2FA = os.environ.get("HERMIT_NO_2FA", "0") == "1"   # 1 skips the authenticator code at sign-in; only for a private test machine
PHANTOM_SIGNIN_CODE = os.environ.get("HERMIT_PHANTOM_SIGNIN_CODE", "0") == "1"   # 1 asks Phantom people for the authenticator code at every sign-in; by default they sign in with e-mail and password only (the code is given once, when the account is made)
SESSION_HOURS = int(os.environ.get("HERMIT_SESSION_HOURS", "12"))
DB_PATH = os.path.join(DATA, "hermit.db")
PRICING_PATH = os.environ.get("HERMIT_PRICING", os.path.join(ROOT, "pricing.json"))


def _secret(env: str, filename: str) -> str:
    v = os.environ.get(env)
    if v:
        return v
    path = os.path.join(DATA, filename)
    if not os.path.exists(path):
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_urlsafe(32))
    return open(path).read().strip()


SECRET = _secret("HERMIT_SECRET", "secret.key")             # signs the sign-in ticket
VAULT = _secret("HERMIT_VAULT_KEY", "vault.key")           # encrypts the keys stored in the database
INGEST_KEY = _secret("HERMIT_INGEST_KEY", "ingest.key")     # the key Felixa apps send with usage numbers

VERSION = os.environ.get("HERMIT_VERSION", "0.1.0")                 # this dashboard
LATEST_VERSION = os.environ.get("HERMIT_LATEST_VERSION", "0.1.0")   # the newest app release; workplaces on another version show as "behind"
EVENT_LIMIT = int(os.environ.get("HERMIT_EVENT_LIMIT", "60"))       # anonymous pings accepted per minute per address
# Pages (the Hermit app, served by the engine) whose 'Add to Teach queue' chat the Teach page accepts (postMessage, checked by origin). Comma separated origins.
APP_ORIGINS = {o.strip().rstrip("/") for o in os.environ.get("HERMIT_APP_ORIGINS", "http://127.0.0.1:8795,http://localhost:8795,http://127.0.0.1:8796,http://localhost:8796").split(",") if o.strip()}

# ---- contributions from the Hermit app (docs/CONTRIBUTE_API.md). Everything here is off until HERMIT_CONTRIBUTE=1.
CONTRIBUTE = os.environ.get("HERMIT_CONTRIBUTE", "0") == "1"
PUBLIC_URL = os.environ.get("HERMIT_PUBLIC_URL", "http://127.0.0.1:8821").strip().rstrip("/")       # where people reach this dashboard (the tunnel); used in e-mail links
CONTRIB_ORIGINS = {o.strip().rstrip("/") for o in os.environ.get("HERMIT_CONTRIB_ORIGINS", ",".join(sorted(APP_ORIGINS | {"http://127.0.0.1:8797", "http://localhost:8797"}))).split(",") if o.strip()}
def _link(v: str) -> str:
    v = (v or "").strip()
    return v if v.startswith(("https://", "http://")) and " " not in v and "\n" not in v else ""
PHANTOM_APP_LINK = _link(os.environ.get("HERMIT_PHANTOM_APP_LINK", ""))   # where a customer opens Felixa Phantom; goes into the approval mail of a Phantom organisation. Empty: the mail has no link line
APP_LINK = _link(os.environ.get("HERMIT_APP_LINK", ""))      # the address a customer opens the app at; goes into the approval mail. Empty: the mail has no link line
MASTER_EMAIL = os.environ.get("HERMIT_MASTER_EMAIL", "play@felixagaming.com").strip()
MAIL_NAME = "Felixa Health"      # every mail comes from this name, whatever app or settings sit behind it
SEND_FROM = "connect@felixahealth.com"      # Felixa writes from one address, so that every reply reaches the same inbox
def branded(sender):
    """The From line of a mail. Any Felixa address, whatever the settings name, sends as connect@; another address (a self-run copy) stays. The name is always Felixa Health."""
    import email.utils
    addr = email.utils.parseaddr(str(sender or ""))[1]
    if addr.rsplit("@", 1)[-1].lower() in ("felixahealth.com", "felixagaming.com"): addr = SEND_FROM
    return f"{MAIL_NAME} <{addr}>" if addr else str(sender or "")
MAIL_FROM = os.environ.get("HERMIT_MAIL_FROM", "").strip() or MASTER_EMAIL
PHANTOM_MAIL_FROM = os.environ.get("HERMIT_PHANTOM_MAIL_FROM", "").strip()        # sender of Phantom's mails to its customers ("Felixa Phantom <phantom@...>"); empty: Master's sender
PHANTOM_URL = os.environ.get("HERMIT_PHANTOM_URL", "https://www.felixahealth.com/phantom/app/").strip().rstrip("/")      # where a Phantom customer opens Phantom; the button in their mails
MASTER_MAIL_FROM = os.environ.get("HERMIT_MASTER_MAIL_FROM", "").strip() or MAIL_FROM     # sender of Felixa Master's own mails (rater invites, owner notices); Hermit's customer mails use HERMIT_MAIL_FROM
SMTP_HOST = os.environ.get("HERMIT_SMTP_HOST", "").strip()                    # empty: outbox mode (nothing is sent; mails are kept in data/outbox for the owner)
SMTP_PORT = int(os.environ.get("HERMIT_SMTP_PORT", "587") or 587)
SMTP_USER = os.environ.get("HERMIT_SMTP_USER", "")
SMTP_PASS = os.environ.get("HERMIT_SMTP_PASS") or os.environ.get("HERMIT_SMTP_PASSWORD", "")                            # never logged, never written to a file by this program
SMTP_TLS = (os.environ.get("HERMIT_SMTP_TLS", "").strip().lower() or ("ssl" if SMTP_PORT == 465 else "starttls"))      # starttls, ssl or none; port 465 means ssl unless set

# Where the contributed chats are read. "local" (default): a thread inside this program calls the engine at HERMIT_ENGINE_URL. "pull": no thread starts, chats wait in the inbox until
# the pull worker (pull_worker.py, run on the computer that has Ollama and the engine) leases them over the worker routes and sends the results back.
CONTRIB_WORKER = os.environ.get("HERMIT_CONTRIB_WORKER", "local").strip().lower() or "local"
if CONTRIB_WORKER not in ("local", "pull"):
    raise RuntimeError("HERMIT_CONTRIB_WORKER must be local or pull")
# The narrow key of the pull worker (X-Hermit-Worker-Key). It opens the three /api/contribute/inbox/ routes and nothing else. Unset: those routes answer 404.
WORKER_KEY = os.environ.get("HERMIT_WORKER_KEY", "").strip()
if not WORKER_KEY and CONTRIBUTE and CONTRIB_WORKER == "pull":                 # nothing to set by hand: the server makes its own key once, in the data folder (mode 0600, like ingest.key); the owner reads it in Teach
    WORKER_KEY = _secret("HERMIT_WORKER_KEY", "worker.key")
WORKER_KEY_MIN = 24
# Behind a proxy every connection comes from the proxy. Name the header that carries the visitor's address (for example X-Real-IP) and the counters of the worker routes and of register use it. Empty: the connecting address.
CLIENT_IP_HEADER = os.environ.get("HERMIT_CLIENT_IP_HEADER", "").strip()

# ---- licences (docs/LICENSE_API.md). Everything here is off until HERMIT_LICENSE=1.
LICENSE = os.environ.get("HERMIT_LICENSE", "0") == "1"
TRIAL_DAYS = 14                      # every new organization gets a 14-day trial (the owner's rule, 2026-12-08). It is not an environment setting; the owner can still move one organization's end date by hand
AUTO_TRIALS = os.environ.get("HERMIT_AUTO_TRIALS", "1") != "0"                  # an access request is approved at once as a trial and its code is sent; "0": the owner decides each one
SELF_SIGNUP = os.environ.get("HERMIT_SELF_SIGNUP", "1") != "0"                 # the default; the owner can switch it in the dashboard (saved in the database)


def _limits(raw: str) -> tuple:
    """'10,30,200' -> (10, 30, 200). An empty part is unlimited (None); an empty or bad setting means no caps at all."""
    parts = [p.strip() for p in (raw or "").split(",")]
    if len(parts) != 3:
        return (None, None, None)
    try:
        return tuple(int(p) if p else None for p in parts)
    except ValueError:
        return (None, None, None)


DEFAULT_LIMITS = _limits(os.environ.get("HERMIT_DEFAULT_LIMITS", "10,30,200"))
FEATURE_KEYS = ("analysis", "upload", "live", "stage", "escalation", "toxic", "deescalation", "patternmap", "results", "predictive", "tension", "decipher", "chat", "health", "teach")


def _features(raw: str) -> dict:
    """'analysis,upload' -> those keys on, the others off. Empty or unset: every key on. Unknown words are ignored."""
    want = {p.strip().lower() for p in (raw or "").split(",") if p.strip()}
    if not want:
        return {k: True for k in FEATURE_KEYS}
    return {k: k in want for k in FEATURE_KEYS}


DEFAULT_FEATURES = _features(os.environ.get("HERMIT_DEFAULT_FEATURES", ""))        # options a new organisation starts with (the owner can save another default in the dashboard)
APP_FILE = os.environ.get("HERMIT_APP_FILE", os.path.join(ROOT, "web", "hermit-app.html"))   # the built app file served to approved people (route 8)
ENGINE_KEYS = ("claude_login", "engine", "engine_claude")                              # the readers the master can assign (docs/SETUP_GATE_API.md)
DEFAULT_ENGINE = os.environ.get("HERMIT_DEFAULT_ENGINE", "engine_claude").strip().lower()
if DEFAULT_ENGINE not in ENGINE_KEYS:
    DEFAULT_ENGINE = "engine_claude"                                                   # an unknown word falls back to the default: Hermit engine and Claude login together
# The products the master serves. Hermit is the original; Phantom has its own readers and options but the same request, setup, code, cap and payment flow.
PRODUCTS = {
    "hermit": {"name": "Felixa Hermit", "features": FEATURE_KEYS, "engines": ENGINE_KEYS, "engine": DEFAULT_ENGINE},
    "phantom": {"name": "Felixa Phantom", "features": ("analysis", "upload", "vibe", "sentiment", "heated", "empathy", "badges", "highrisk", "pdf", "teach"), "engines": ("claude_login", "openai_login", "ollama", "claude", "local"), "engine": "claude"},
}
STATUS_TTL = max(60, int(os.environ.get("HERMIT_STATUS_TTL", "3600") or 3600))
