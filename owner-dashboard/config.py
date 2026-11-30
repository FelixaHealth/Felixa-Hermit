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
INGEST_KEY = _secret("HERMIT_INGEST_KEY", "ingest.key")     # the key Felixa apps send with usage numbers
# Pages (the Hermit app, served by the engine) whose 'Add to Teach queue' chat the Teach page accepts (postMessage, checked by origin). Comma separated origins.
APP_ORIGINS = {o.strip().rstrip("/") for o in os.environ.get("HERMIT_APP_ORIGINS", "http://127.0.0.1:8795,http://localhost:8795,http://127.0.0.1:8796,http://localhost:8796").split(",") if o.strip()}
