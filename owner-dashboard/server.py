#!/usr/bin/env python3
"""Felixa Hermit owner dashboard server (standard library only). Run behind HTTPS in production (set HERMIT_SECURE=1)."""
import json, logging, os, re, threading, time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit, parse_qs
import hashlib, hmac
import asclepios_join, asclepios_routes, atrest, auth, config, gateway, passkey, recordings, store, teach_routes, teach_store, terms
import contribute, keys, licensing, owner_unlock, vip

WEB = os.path.join(config.ROOT, "web")


def _build() -> str:
    """One short mark of every page, script and style this Master serves. A screen compares it with the one it loaded to learn whether it is current."""
    h = hashlib.sha256()
    try:
        for f in sorted(os.listdir(WEB)):
            if f.rsplit(".", 1)[-1] in ("html", "js", "css", "webmanifest"):
                h.update(f.encode()); h.update(b"\0")
                with open(os.path.join(WEB, f), "rb") as fh: h.update(fh.read())
    except OSError: pass
    return h.hexdigest()[:12]


BUILD = _build()
PUBLIC = {"billing.js", "billing.css", "prodlist.js", "prodlist.css", "terms-globe.webp", "terms-name.png", "terms-name-vip.png", "orgmenu.js", "organization.js", "keys.js", "licences.js", "subscriptions.js", "access.css", "accesshelp.js", "licences.css", "licences.html", "hermit-logo.png", "mail-globe.gif", "phantom-logo.png", "phantom-icon.png", "key.svg", "hkey.css", "hkey.js", "master-logo.png", "master-dial.png", "galaxy-globe.png", "felixa-globe.gif", "master-globe-map.webp", "felixa-infinity.js", "felixa-infinity.gif", "felixa-infinity-poster.webp", "felixa-master-logo.webp", "theme.js", "felixa-logo.webp", "master-globe.js", "teach.webmanifest", "icons/teach-192.png", "icons/training-lab-logo.webp", "icons/teach-512.png", "icons/teach-512-maskable.png", "icons/teach-apple-180.png", "icons/teach-favicon-64.png", "master.webmanifest", "master-sw.js", "master-pwa.js", "icons/master-v2-192.png", "icons/master-v2-512.png", "icons/master-v2-maskable-512.png", "icons/master-v2-apple-180.png", "icons/master-v2-tab-64.png", "accept.html", "accept.js", "account.html", "account.js", "app.js", "favicon.svg", "hermit-emblem.png", "login.css", "login.html", "login.js", "master.css", "master.js", "maccess.js", "maccess.css", "sidemenu.js", "sidemenu.css", "reset.html", "reset.js", "style.css", "teach.css", "teach.js", "asclepios.css", "asclepios.js", "join.html", "join.js", "research.webmanifest", "teach_dash.js", "teach_data.js", "teach_from_app.js", "teach_lab.css", "teach_lab.js", "teach_play.css", "teach_play.js", "teach_rate.css", "teach_results.js", "teach_ui.js", "renew.html", "renew.js", "renew.css", "appdocs.css", "hermit-crab.png", "phantom-frog.png", "unlock.js", "terms-accept.html", "terms-accept.js"}
TYPES = {"webmanifest": "application/manifest+json", "html": "text/html", "css": "text/css", "js": "text/javascript", "svg": "image/svg+xml", "png": "image/png", "webp": "image/webp", "gif": "image/gif"}
CSP = "default-src 'self'; img-src 'self' data:; media-src 'self' data:; style-src 'self'; script-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"          # media-src: the Felixa Infinity logo is a video inside felixa-infinity.js (a data: address)
log = logging.getLogger("hermit")
BEFORE_TERMS_PAGES = ("login.html", "accept.html", "reset.html", "renew.html", "terms-accept.html", "join.html")      # what opens before the agreement is accepted
BEFORE_TERMS_POSTS = ("/api/login", "/api/login/owner-code", "/api/login/code", "/api/logout", "/api/accept", "/api/forgot", "/api/reset", "/api/reset/done", "/api/password",
                      "/api/asclepios/join/look", "/api/asclepios/join/use", "/api/asclepios/join/code", "/api/asclepios/join/verify")
MAX_UPLOAD = 25 * 1024 * 1024
_jobs: dict = {}                      # chat jobs: numbers only, never the text
_jobs_lock = threading.Lock()
_pings: dict = {}                     # anonymous pings per address in the last minute (in memory only)
_pings_lock = threading.Lock()

def _ping_ok(ip):
    now = time.time()
    with _pings_lock:
        v = [t for t in _pings.get(ip, []) if t > now - 60]
        if len(v) >= config.EVENT_LIMIT: _pings[ip] = v; return False
        v.append(now); _pings[ip] = v
        if len(_pings) > 5000: _pings.clear()
    return True

class H(BaseHTTPRequestHandler):
    server_version = "Felixa Hermit"
    sys_version = ""

    # ---- helpers
    def _send(self, code, body=b"", ctype="application/json", headers=()):
        self.send_response(code)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text") else ""))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        if config.SECURE_COOKIE: self.send_header("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        for k, v in headers: self.send_header(k, v)
        if getattr(self, "_gate_renew", None) and not any(k == "Set-Cookie" for k, _ in headers): self.send_header(*self._gate_renew)
        if getattr(self, "_renew", None) and not any(k == "Set-Cookie" for k, _ in headers): self.send_header(*self._cookie(self._renew, min(config.SESSION_HOURS * 3600, 34560000)))      # the session was extended: the browser's cookie is renewed too (browsers keep a cookie 400 days at most)
        self.end_headers(); self.wfile.write(body)

    def _json(self, code, obj, headers=()):
        self._send(code, json.dumps(obj).encode(), headers=headers)

    def _err(self, code, msg): self._json(code, {"error": msg})

    def _token(self):
        c = SimpleCookie(self.headers.get("Cookie", ""))
        return c["hermit_session"].value if "hermit_session" in c else None

    def _owner(self):
        t = self._token()
        if not t: return None
        em = store.session_email(auth.token_hash(t))
        if em and store.refresh_session(auth.token_hash(t), config.SESSION_HOURS): self._renew = t
        return em

    def _who(self):
        """(email, is_owner, {org_id: role}) of the signed-in person, or None."""
        email = self._owner()
        if not email: return None
        u = store.get_owner(email)
        if not u: return None
        return email, bool(u["is_owner"]), ({} if u["is_owner"] else store.memberships_of(email))

    def _role(self, who, org_id):
        """'owner', 'admin', 'viewer' or None. A customer gets None for any organization that is not theirs."""
        if who[1]: return "owner"
        return who[2].get(org_id)

    def _via_proxy(self):
        """True when the website's pass-through sent this request (www.felixahealth.com/master): it proves itself with the shared HERMIT_PROXY_SECRET."""
        sec = os.environ.get("HERMIT_PROXY_SECRET", "")
        return len(sec) >= 16 and hmac.compare_digest((self.headers.get("X-Hermit-Proxy") or "").encode(), sec.encode())

    def _host(self):
        """The address the visitor typed: the website's, when the request came through its pass-through."""
        if self._via_proxy():
            h = (self.headers.get("X-Hermit-Host") or "").strip()
            if re.fullmatch(r"[A-Za-z0-9.-]{1,200}(:\d{1,5})?", h): return h
        return self.headers.get("Host")

    def _prefix(self):
        """The path Master lives under on the visitor's address ("/master" through the website, "" on its own address)."""
        if not self._via_proxy(): return ""
        v = (self.headers.get("X-Hermit-Prefix") or "").strip()
        return v if re.fullmatch(r"(/[A-Za-z0-9_-]{1,40}){1,3}", v) else ""

    def _canonical(self):
        """A page visit to Master's old address goes to HERMIT_CANONICAL_URL (308). The API stays where it is, so installed apps and the publishing pipeline keep working."""
        url = os.environ.get("HERMIT_CANONICAL_URL", "").strip().rstrip("/")
        if not url or len(os.environ.get("HERMIT_PROXY_SECRET", "")) < 16 or self._via_proxy(): return False
        p = self.path.split("?")[0]
        if p.startswith("/api/") or p == "/healthz": return False
        self._send(308, b"", "text/plain", headers=[("Location", url + (self.path if self.path.startswith("/") else "/"))]); return True

    def _cookie(self, value, max_age):
        return ("Set-Cookie", f"hermit_session={value}; Path={self._prefix() or '/'}; HttpOnly; SameSite=Strict" + (f"; Max-Age={max_age}" if max_age is not None else "") + ("; Secure" if config.SECURE_COOKIE else ""))

    def _body(self, limit=4096):
        n = int(self.headers.get("Content-Length") or 0)
        if n > limit or "application/json" not in (self.headers.get("Content-Type") or ""): raise ValueError("bad request")
        b = json.loads(self.rfile.read(n) or b"{}")
        if not isinstance(b, dict): raise ValueError("bad request")
        return b

    def _same_origin(self):
        o = self.headers.get("Origin")
        return o is None or o.split("://", 1)[-1] == self._host()

    def client_ip(self):
        """The visitor's address. Behind Caddy on the same machine every request comes from 127.0.0.1, so the address Caddy puts in X-Forwarded-For is used then (and only then)."""
        peer = self.client_address[0]
        ok = lambda v: bool(re.fullmatch(r"[0-9a-fA-F:.]{3,45}", v or ""))
        if H._via_proxy(self):                                            # the website's pass-through names the visitor it saw
            v = (self.headers.get("X-Hermit-Client-Ip") or "").strip()
            if ok(v): return v
        if os.environ.get("HERMIT_TRUST_PROXY") == "1":                    # a hosting platform's proxy (Railway) sits in front: its own header names the visitor
            real = (self.headers.get("X-Real-Ip") or "").strip()
            if ok(real): return real
            last = (self.headers.get("X-Forwarded-For") or "").split(",")[-1].strip()        # the right-most entry is the one the trusted proxy added
            if ok(last): return last
        elif peer in ("127.0.0.1", "::1"):
            first = (self.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
            if ok(first): return first
        return peer

    def _ip(self): return self.client_ip()

    # ---- GET
    def _gate(self):
        """True when the request is for the Hermit app's address: the gateway answers it, not the dashboard."""
        if gateway.is_app_host(self):
            try: gateway.handle(self)
            except (BrokenPipeError, ConnectionResetError): pass
            except Exception:
                log.exception("gateway error on %s", self.path)
                try: self._json(500, {"code": "error", "message": "Something went wrong."})
                except Exception: pass
            return True
        return False

    def do_GET(self):
        if self._gate() or self._canonical(): return
        p = self.path.split("?")[0]; q = parse_qs(urlsplit(self.path).query)
        if p == "/healthz": return self._json(200, {"ok": True, "build": BUILD, **atrest.report()})
        if terms.public(self, p): return                                # the agreement and the policies are open to everyone
        if p == "/api/passkey/available": return self._json(200, {"enabled": passkey.OK})
        if p.startswith("/api/invite/"):                                # public: the invitation page (the person is not signed in yet)
            inv = store.read_invite(auth.token_hash(p.rsplit("/", 1)[-1]))
            return self._json(200, {"email": inv["email"], "organization": inv["org_name"]}) if inv else self._err(404, "This invitation is not valid any more")
        if p.startswith("/api/reset/"):
            em = store.read_reset(auth.token_hash(p.rsplit("/", 1)[-1]))
            return self._json(200, {"email": em}) if em and self._may_use_master(em) else self._err(404, "This link is not valid any more")
        if p in contribute.TRAINER_PATHS:                               # the Mac training agent's routes (worker key): they do not depend on contributions being on
            return contribute.worker_get(self, p)
        if p.startswith("/api/contribute/"):                            # the Hermit app's contribution routes (token in the header, no cookie); 404 unless HERMIT_CONTRIBUTE=1
            return contribute.get(self, p) if config.CONTRIBUTE else self._err(404, "Not found")
        if p == "/api/owner/verify":                                    # the Hermit app asks whether an owner token is good (token in the header, no cookie; CORS for the app addresses)
            return owner_unlock.verify(self)
        if p == "/api/stripe/vip":                                      # the website's "Get Felixa VIP" button: on to Stripe's page
            return vip.buy(self) if config.LICENSE else self._err(404, "Not found")
        if p == "/api/owner/unlock":                                    # the owner's unlock page asks which app addresses it may answer (owner session)
            return owner_unlock.unlock_info(self)
        if p.startswith("/api/license/") and not p.startswith("/api/license/admin/"):   # the Hermit app's licence routes (token in the header, no cookie); 404 unless HERMIT_LICENSE=1
            return licensing.get(self, p) if config.LICENSE else self._err(404, "Not found")
        if p.startswith("/api/"):
            who = self._who()
            if not who: return self._err(401, "Not signed in")
            email, is_owner, orgs = who
            if p == "/api/terms": return self._json(200, terms.state(self, email, "hermit"))
            if terms.needed(self, email): return self._err(403, "Accept the terms to continue.")
            if p.startswith("/api/license/admin/"):                      # owner only; 404 unless HERMIT_LICENSE=1
                return licensing.admin_get(self, p) if config.LICENSE else self._err(404, "Not found")
            if p == "/api/keys/admin":                                  # the keys kept in Master: requests and what is stored (owner only; no secret)
                if not is_owner: return self._err(403, "Only the owner can do this")
                return self._json(200, keys.admin_view())
            if p.startswith("/api/asclepios/"):
                return None if asclepios_routes.get(self, p, who) else self._err(404, "Not found")
            if p.startswith("/api/teach/"):
                return None if teach_routes.get(self, p, who) else self._err(404, "Not found")
            m = re.fullmatch(r"/api/orgs/([a-z0-9_-]+)/workplaces(?:/(\d+)/results)?", p)
            if p == "/api/passkey/list":
                if not email: return self._err(401, "Not signed in")
                return self._json(200, {"keys": store.list_passkeys(email)})
            if p == "/api/me":
                names = store.org_names(set(orgs))
                return self._json(200, {"email": email, "is_owner": is_owner, "teacher": teach_routes.can_teach(who), "asclepios": asclepios_routes.can_rate(who), "demo": config.DEMO, "license": bool(config.LICENSE and is_owner), "code_at_sign_in": not (store.get_owner(email) or {"totp_off": 0})["totp_off"],
                                        "orgs": [{"id": i, "name": names.get(i, i), "role": r} for i, r in orgs.items()]})
            if p == "/api/engine":
                if not is_owner: return self._err(404, "Not found")
                import engine_connector; return self._json(200, {**engine_connector.status(), "switches": engine_connector.switches(), "families": engine_connector.families(), "engines": engine_connector.family_switches(), "claude_model": engine_connector.claude_model()})
            if p == "/api/overview":
                ov = store.overview(None if is_owner else set(orgs), is_owner)
                if is_owner:
                    import onboarding
                    for o in ov.get("organizations", []): o["setup"] = onboarding.progress(o["id"])
                    people = licensing.personal_ids() if config.LICENSE else set()
                    gone, kept = (licensing.removed_ids(), licensing.archived_ids()) if config.LICENSE else (set(), set())
                    for o in ov.get("organizations", []): o["personal"] = o["id"] in people; o["removed"] = o["id"] in gone; o["archived"] = o["id"] in kept
                    mails = licensing.contact_emails() if config.LICENSE else {}
                    apps = licensing.apps_of() if config.LICENSE else {}
                    for o in ov.get("organizations", []): o["apps"] = apps.get(o["id"], [])
                    mine = licensing.owner_org_ids() if config.LICENSE else set()
                    for o in ov.get("organizations", []): o["owner_org"] = o["id"] in mine
                    for o in ov.get("organizations", []): o["contact_email"] = mails.get(o["id"], "")
                return self._json(200, ov)
            mo = re.fullmatch(r"/api/orgs/([a-z0-9_-]+)/appaccess", p)
            if mo:
                if self._role(who, mo.group(1)) not in ("owner", "admin"): return self._err(404, "Not found")
                return self._json(200, self._appaccess(who[0], mo.group(1)))
            mo = re.fullmatch(r"/api/orgs/([a-z0-9_-]+)/onboarding", p)
            if mo:
                if self._role(who, mo.group(1)) not in ("owner", "admin"): return self._err(404, "Not found")
                import onboarding, mailer; return self._json(200, {"steps": onboarding.steps(mo.group(1)), "mail": mailer.enabled(), **onboarding.progress(mo.group(1))})
            if p == "/api/keys":
                if not is_owner: return self._err(404, "Not found")
                return self._json(200, {"keys": store.list_keys()})
            if p == "/api/master-code":
                if not is_owner: return self._err(404, "Not found")
                return self._json(200, {"source": licensing.master_code_source()})
            if p in ("/api/activity", "/api/fleet", "/api/audit", "/api/price", "/api/ollama", "/api/engines", "/api/addons", "/api/models"):          # Felixa Master: the owner only
                if not is_owner: return self._err(404, "Not found")
                try: days = int((q.get("days") or ["30"])[0])
                except ValueError: days = 30
                if p == "/api/activity":
                    ap = (q.get("app") or [""])[0]
                    if ap == "community": ap = "phantom"
                    if ap and ap not in store.APPS: return self._err(400, "Unknown app")
                    a = store.activity(days, ap or None, hide=licensing.ASKED_ACTIONS if config.LICENSE else ())
                    if config.LICENSE:                                        # what customers did: trials that ended, requests, a "no"
                        a["feed"] = sorted(a["feed"] + licensing.activity_rows(ap or None), key=lambda x: -x["ts"])
                    return self._json(200, a)
                if p == "/api/fleet": return self._json(200, store.fleet_summary())
                if p == "/api/ollama":
                    import engine_connector; return self._json(200, engine_connector.ollama_status())
                if p == "/api/engines":
                    import engine_connector; return self._json(200, engine_connector.engines_status())
                if p == "/api/models":
                    import models_registry; return self._json(200, models_registry.list_models())
                if p == "/api/addons": return self._json(200, {"addons": store.list_addons()})
                if p == "/api/audit": return self._json(200, {"log": store.audit_log(100, (q.get("org") or [None])[0])})
                return self._json(200, {"settings": store.get_settings(), "price_list": store.price_list(), "billing": store.billing(days), "addons": store.list_addons(), "purchases": store.list_purchases(), "currency": store.price_currency(), "products": {"wizard": {**licensing.PERSONAL_PRICE, "price_cents": store.get_settings()["wizard_cents"], "currency": store.price_currency()}, "vip": {"price_cents": vip.price_cents(), "price_period": "month", "currency": store.vip_currency(), "month_limit": vip.MONTH_LIMIT}}})
            if m and self._role(who, m.group(1)):
                if m.group(2): r = store.results(m.group(1), int(m.group(2)), is_owner)
                else: r = store.workplaces(m.group(1), is_owner)
                return self._json(200, r) if r else self._err(404, "Not found")
            m = re.fullmatch(r"/api/orgs/([a-z0-9_-]+)/members", p)
            if m:
                if self._role(who, m.group(1)) not in ("owner", "admin"): return self._err(404, "Not found")
                return self._json(200, store.members(m.group(1)))
            m = re.fullmatch(r"/api/orgs/([a-z0-9_-]+)/sources", p)
            if m:
                if self._role(who, m.group(1)) not in ("owner", "admin"): return self._err(404, "Not found")
                return self._json(200, {"sources": store.org_sources(m.group(1)), "enabled": store.addon_on(m.group(1), "environment")})
            m = re.fullmatch(r"/api/chats/([A-Za-z0-9_-]+)", p)
            if m:
                j = _jobs.get(m.group(1))
                if not j or not self._role(who, j["org"]): return self._err(404, "Not found")
                return self._json(200, {k: j[k] for k in ("state", "error", "numbers")})
            return self._err(404, "Not found")
        f = "index.html" if p == "/" else unquote(p).lstrip("/")
        if f == "asclepios.html":                                          # links already sent out keep working
            return self._send(302, headers=[("Location", "research.html")])
        if f == "index.html" and not self._owner():
            return self._send(302, headers=[("Location", "login.html")])
        if f == "index.html" and not self._may_use_master(self._owner()):        # a customer who still holds a Master session from before is sent to the sign-in page
            return self._send(302, headers=[("Location", "login.html"), self._cookie("", 0)])
        if f == "index.html":                                             # a person who only rates goes to the rating page
            who = self._who()
            if who and not who[1] and not who[2] and asclepios_routes.can_rate(who) and not teach_routes.can_teach(who):
                return self._send(302, headers=[("Location", "research.html")])
        if f.endswith(".html") and f not in BEFORE_TERMS_PAGES and terms.active():
            em = self._owner()
            if em and terms.needed(self, em): return self._send(302, headers=[("Location", "terms-accept.html" + ("" if f == "index.html" else "?next=" + f))])
        if f == "teach.html":
            who = self._who()
            if not who: return self._send(302, headers=[("Location", "login.html")])
            if not teach_routes.can_teach(who): return self._send(404, b"Not found", "text/plain")
        elif f == "research.html":                                       # the practice area: the owner and the raters the owner chose
            who = self._who()
            if not who: return self._send(302, headers=[("Location", "join.html")])
            if not asclepios_routes.can_rate(who): return self._send(404, b"Not found", "text/plain")
        elif f == "keys.html":                                            # the owner's keys page; 404 for everyone else
            who = self._who()
            if not who: return self._send(302, headers=[("Location", "login.html")])
        elif f == "organization.html":                                    # one folder per organization: owner only
            who = self._who()
            if not who: return self._send(302, headers=[("Location", "login.html")])
            if not who[1]: return self._send(404, b"Not found", "text/plain")
        elif f == "appdocs.html":                                         # the app's own manual pages that licensed customers do not see: owner only, works with or without the licence layer
            who = self._who()
            if not who: return self._send(302, headers=[("Location", "/login.html")])
            if not who[1]: return self._send(404, b"Not found", "text/plain")
        elif f == "unlock.html":                                          # the page the Hermit app opens so the owner can allow the Engine settings: owner only, works with or without the licence layer
            who = self._who()
            if not who: return self._send(302, headers=[("Location", "/login.html")])
            if not who[1]: return self._send(404, b"Not found", "text/plain")
        elif f == "subscriptions.html":                                   # the newsletter list: owner only, and 404 while the licence layer is off
            who = self._who()
            if not config.LICENSE: return self._send(404, b"Not found", "text/plain")
            if not who: return self._send(302, headers=[("Location", "login.html")])
            if not who[1]: return self._send(404, b"Not found", "text/plain")
        elif f == "licences.html":                                        # the owner's licence page; 404 for everyone else and while the licence layer is off
            who = self._who()
            if not config.LICENSE: return self._send(404, b"Not found", "text/plain")
            if not who: return self._send(302, headers=[("Location", "login.html")])
            if not who[1]: return self._send(404, b"Not found", "text/plain")
        elif f not in PUBLIC and f != "index.html": return self._send(404, b"Not found", "text/plain")
        full = os.path.join(WEB, f)
        if not os.path.isfile(full): return self._send(404, b"Not found", "text/plain")
        with open(full, "rb") as fh: body = fh.read()
        self._send(200, body, TYPES[f.rsplit(".", 1)[-1]])

    # ---- POST
    def do_POST(self):
        if self._gate(): return
        p = self.path.split("?")[0]
        try:
            if p in ("/api/usage", "/api/stats"): return self._ingest(p)
            if p == "/api/events": return self._event()
            if p in ("/api/keycheck", "/api/keyreg"): return self._key_machine(p)
            if p == "/api/teach/items": return teach_routes.load_items(self, self._who())
            if p in contribute.TRAINER_PATHS: return contribute.worker_post(self, p)      # the Mac training agent reports its steps (worker key), whether or not contributions are on
            if p.startswith("/api/contribute/"):                        # from the Hermit app, another origin on purpose: CORS and the token decide, not the same-origin rule
                return contribute.post(self, p) if config.CONTRIBUTE else self._err(404, "Not found")
            if p.startswith("/api/license/") and not p.startswith("/api/license/admin/"):   # from the Hermit app, another origin on purpose: CORS and the token decide
                return licensing.post(self, p) if config.LICENSE else self._err(404, "Not found")
            if p == "/api/stripe/webhook":                              # Stripe's own server: its signature decides (vip.py)
                return vip.webhook(self) if config.LICENSE else self._err(404, "Not found")
            if not self._same_origin(): return self._err(403, "Not allowed")
            if p == "/api/terms": return self._accept_terms()
            if p not in BEFORE_TERMS_POSTS and not p.startswith("/api/passkey/") and terms.active():
                em = self._owner()
                if em and terms.needed(self, em): self.close_connection = True; return self._err(403, "Accept the terms to continue.")
            if p == "/api/owner/unlock": return owner_unlock.unlock(self)
            if p.startswith("/api/license/admin/"):
                return licensing.admin_post(self, p) if config.LICENSE else self._err(404, "Not found")
            if p in ("/api/keys/admin/decide", "/api/keys/admin/set"):
                who = self._who()
                if not who: return self._err(401, "Not signed in")
                if not who[1]: return self._err(403, "Only the owner can do this")
                b = self._body()
                try:
                    if p.endswith("decide"): keys.decide(who[0], str(b.get("id") or ""), str(b.get("action") or ""))
                    else: keys.set_key(who[0], str(b.get("org_id") or ""), str(b.get("source") or ""), b.get("secret"), bool(b.get("remove")))
                except ValueError as e: return self._err(400, str(e))
                return self._json(200, {"ok": True})
            if p.startswith("/api/asclepios/join/"):                      # before sign-in: the invitation link and the e-mailed code
                return None if asclepios_join.post(self, p) else self._err(404, "Not found")
            if p.startswith("/api/asclepios/"):
                who = self._who()
                if not who: return self._err(401, "Not signed in")
                return None if asclepios_routes.post(self, p, who) else self._err(404, "Not found")
            if p.startswith("/api/teach/"):
                who = self._who()
                if not who: return self._err(401, "Not signed in")
                return None if teach_routes.post(self, p, who) else self._err(404, "Not found")
            if p.startswith("/api/keys/"): return self._keys_owner(p)
            if p == "/api/engine/runs":
                who = self._who()
                if not who or not who[1]: return self._err(404, "Not found")
                import engine_connector; return self._json(200, engine_connector.speed_runs())
            if p == "/api/engine/speed":
                who = self._who()
                if not who or not who[1]: return self._err(404, "Not found")
                import engine_connector; return self._json(200, engine_connector.speed_test())
            if p == "/api/engine/switches":
                who = self._who()
                if not who or not who[1]: return self._err(404, "Not found")
                b = self._body()
                if not all(isinstance(b.get(k), bool) for k in ("claude_login", "codex_login")): raise ValueError("bad request")
                import engine_connector; engine_connector.set_switches(b["claude_login"], b["codex_login"])
                if "hermit" in b or "phantom" in b:
                    cur = engine_connector.family_switches(); h, ph = b.get("hermit", cur["hermit"]), b.get("phantom", cur["phantom"])
                    if not (isinstance(h, bool) and isinstance(ph, bool)): raise ValueError("bad request")
                    engine_connector.set_family_switches(h, ph); store.audit(who[0], "engine.families", None, f"hermit={'on' if h else 'off'},phantom={'on' if ph else 'off'}")
                if "claude_model" in b:
                    engine_connector.set_claude_model(b["claude_model"]); store.audit(who[0], "engine.claude_model", None, str(b["claude_model"]))
                store.audit(who[0], "engine.switches", None, f"claude={'on' if b['claude_login'] else 'off'},openai={'on' if b['codex_login'] else 'off'}")
                return self._json(200, {"switches": engine_connector.switches(), **engine_connector.status()})
            if p in ("/api/price", "/api/purchases", "/api/addons"): return self._price_owner(p)
            if p == "/api/master-code": return self._master_code()
            if p in ("/api/models", "/api/models/active"): return self._models_machine(p)
            if p in ("/api/models/approve", "/api/models/rollback"): return self._models_owner(p)
            if p == "/api/orgs": return self._org_new()
            m = re.fullmatch(r"/api/orgs/([a-z0-9_-]+)/open", p)
            if m: return self._org_open(m.group(1))
            m = re.fullmatch(r"/api/orgs/([a-z0-9_-]+)/limits", p)
            if m: return self._org_limits(m.group(1))
            m = re.fullmatch(r"/api/orgs/([a-z0-9_-]+)/appaccess", p)
            if m:
                who = self._who(); role = self._role(who, m.group(1)) if who else None
                if role not in ("owner", "admin"): return self._err(404 if not role else 403, "Not found" if not role else "Only an admin can do this")
                b = self._body()
                if b.get("action") == "testing":                                  # the platform owner marks a testing organization
                    if not who[1]: return self._err(403, "Only the platform owner can do this")
                    store.set_test_readers(m.group(1), bool(b.get("on"))); store.audit(who[0], "testing.on" if b.get("on") else "testing.off", m.group(1), None)
                    return self._json(200, {"testing": store.test_readers(m.group(1))})
                if b.get("action") != "new": return self._err(400, "Nothing to change")
                new = store.regenerate_app_code(m.group(1)); store.audit(who[0], "appaccess.new", m.group(1), None)
                return self._json(200, {**self._appaccess(who[0], m.group(1), quiet=True), "code": new["code"]})
            m = re.fullmatch(r"/api/orgs/([a-z0-9_-]+)/remind", p)
            if m: return self._org_remind(m.group(1))
            if p == "/api/addoncheck": return self._addoncheck()
            if p == "/api/environment/lookup": return self._env_lookup()
            if p == "/api/ollama/fix": return self._ollama_fix()
            m = re.fullmatch(r"/api/reader/([a-z0-9_]+_login)/(reconnect|code)", p)
            if m: return self._reader_login(m.group(1), m.group(2))
            if p == "/api/forgot": return self._forgot()
            if p.startswith("/api/passkey/"): return self._passkey(p)
            if p == "/api/account/code": return self._code_setting()
            if p == "/api/login": return self._login()
            if p == "/api/login/owner-code": return self._login_owner_code()
            if p == "/api/login/code": return self._login_code()
            if p == "/api/accept": return self._accept()
            if p == "/api/reset": return self._reset_done()
            if p == "/api/password": return self._password()
            m = re.fullmatch(r"/api/orgs/([a-z0-9_-]+)/(?:members/(role|remove|reset)|invites/(revoke))", p)
            if m: return self._people(m.group(1), m.group(2) or "revoke")
            m = re.fullmatch(r"/api/orgs/([a-z0-9_-]+)/sources", p)
            if m: return self._sources(m.group(1))
            m = re.fullmatch(r"/api/orgs/([a-z0-9_-]+)/(invites|workplaces)", p)
            if m: return self._org_action(m.group(1), m.group(2))
            m = re.fullmatch(r"/api/orgs/([a-z0-9_-]+)/workplaces/(\d+)/chats", p)
            if m: return self._chat(m.group(1), int(m.group(2)))
            if p == "/api/logout":
                t = self._token()
                if t: store.drop_session(auth.token_hash(t))
                return self._json(200, {"ok": True}, headers=[self._cookie("", 0)])
            return self._err(404, "Not found")
        except ValueError:
            return self._err(400, "Bad request")
        except Exception:
            log.exception("error on %s", p); return self._err(500, "Something went wrong")

    def _ingest(self, p):
        import hmac
        if not hmac.compare_digest(self.headers.get("X-Hermit-Key", ""), config.INGEST_KEY): return self._err(401, "Not allowed")
        b = self._body()
        why = store.access(b.get("org_id"))
        if why: return self._err(403, why)
        try:
            if p == "/api/usage":
                store.record_usage(b.get("org_id"), b.get("workplace"), b.get("service"), b.get("calls", 1), b.get("tokens_in", 0), b.get("tokens_out", 0), b.get("model", ""), app=b.get("app"), mode=b.get("mode", "report"))
            else:
                store.record_stats(b.get("org_id"), b.get("workplace"), b.get("chats"), b.get("low", 0), b.get("medium", 0), b.get("high", 0), b.get("held", 0), b.get("people"), conflict=b.get("conflict", 0), disagreement=b.get("disagreement", 0), peak_stage=b.get("peak_stage", 0), resolved=b.get("resolved", 0), app=b.get("app"), mode=b.get("mode", "report"))
            if any(b.get(k) for k in ("app_version", "engine_version", "reader")):
                store.touch_fleet(b.get("org_id"), b.get("workplace"), b.get("app_version", ""), b.get("engine_version", ""), b.get("reader", ""))
        except ValueError as e:
            return self._err(400, str(e))
        self._json(200, {"ok": True})


    def _event(self):
        """Anonymous ping from an app: installed, first open, Deciphier downloaded, opened. Counts only: no cookie, no name, no text. Cross-origin on purpose (the app is served from elsewhere)."""
        cors = [("Access-Control-Allow-Origin", "*")]
        if not _ping_ok(self._ip()): return self._json(429, {"error": "Too many"}, headers=cors)
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if not 0 < n <= 1024: raise ValueError("size")
            b = json.loads(self.rfile.read(n))
            if not isinstance(b, dict): raise ValueError("shape")
            stored = store.record_event(str(b.get("kind", "")), b.get("install", ""), str(b.get("channel", "unknown")), b.get("app_version", ""), None, None, app=b.get("app"))
        except (ValueError, TypeError): return self._json(400, {"error": "Bad request"}, headers=cors)
        self._json(200, {"ok": True, "stored": stored}, headers=cors)


    def do_DELETE(self):
        if self._gate(): return
        self._err(405, "Not allowed")


    def do_PUT(self):
        if self._gate(): return
        self._err(405, "Not allowed")


    def do_HEAD(self):
        if self._gate(): return
        self._err(405, "Not allowed")


    def do_OPTIONS(self):
        p = self.path.split("?")[0]
        if p.startswith("/api/contribute/"):                            # the Hermit app's contribution routes: CORS by the allowed origins; 404 unless HERMIT_CONTRIBUTE=1
            return contribute.options(self, p) if config.CONTRIBUTE else self._err(404, "Not found")
        if p.startswith("/api/license/") and not p.startswith("/api/license/admin/"):
            return licensing.options(self, p) if config.LICENSE else self._err(404, "Not found")
        if p.startswith("/api/license/admin/"): return self.send_error(501, "Unsupported method ('OPTIONS')")      # owner routes: no CORS preflight
        if p == "/api/owner/verify":
            return owner_unlock.options(self)
        if p != "/api/events": return self._send(404, b"Not found", "text/plain")
        self.send_response(204)
        for k, v in (("Access-Control-Allow-Origin", "*"), ("Access-Control-Allow-Methods", "POST, OPTIONS"), ("Access-Control-Allow-Headers", "Content-Type"), ("Access-Control-Max-Age", "86400"), ("Content-Length", "0")): self.send_header(k, v)
        self.end_headers()

    def _reader_login(self, key, what):
        who = self._who()
        if not who or not who[1]: return self._err(404, "Not found")
        import engine_connector
        if key not in engine_connector.LOGINS: return self._err(404, "Not found")
        if what == "reconnect": res = engine_connector.login_reconnect(key, fresh=bool(self._body().get("fresh"))); store.audit(who[0], key + ".reconnect", None, "started" if res["started"] else "not started")
        else: res = engine_connector.login_submit_code(key, str(self._body().get("code") or "")); store.audit(who[0], key + ".code", None, "connected" if res.get("ok") else "failed")
        self._json(200, res)

    def _ollama_fix(self):
        who = self._who()
        if not who or not who[1]: return self._err(404, "Not found")
        import engine_connector
        res = engine_connector.ollama_fix(); store.audit(who[0], "ollama.fix", None, ",".join(res["did"]) or "nothing to do")
        self._json(200, res)

    def _price_owner(self, p):
        who = self._who()
        if not who or not who[1]: return self._err(404, "Not found")
        b = self._body()
        try:
            if p == "/api/purchases":
                pid = store.record_purchase(str(b.get("org_id") or ""), "deciphier", b.get("qty", 1), b.get("amount_cents"), b.get("note", ""))
                store.audit(who[0], "purchase.deciphier", str(b.get("org_id")), str(pid)); return self._json(200, {"id": pid})
            if p == "/api/addons":
                if str(b.get("addon") or "") == "phantom" and config.LICENSE and str(b.get("org_id") or "") in licensing.personal_ids(): return self._err(409, "Phantom is not offered for personal accounts.")
                store.set_addon(str(b.get("org_id") or ""), str(b.get("addon") or ""), b.get("enabled"))
                store.audit(who[0], "addon.on" if b.get("enabled") else "addon.off", str(b.get("org_id")), str(b.get("addon"))); return self._json(200, {"ok": True})
            vals = {k: b[k] for k in store.PRICE_DEFAULTS if k in b}
            if "currency" in b or "vip_currency" in b:
                if "currency" in b: cur = store.set_price_currency(b["currency"]); store.audit(who[0], "price.currency", None, cur)
                if "vip_currency" in b: vc = store.set_vip_currency(b["vip_currency"]); store.audit(who[0], "price.vip_currency", None, vc)
                if not vals: return self._json(200, {"currency": store.price_currency(), "vip_currency": store.vip_currency(), "settings": store.get_settings()})
            if not vals: return self._err(400, "Nothing to change")
            res = store.set_settings(**vals); store.audit(who[0], "price.set", None, ",".join(f"{k}={v}" for k, v in vals.items())); return self._json(200, {"settings": res})
        except ValueError as e: return self._err(400, str(e))

    def _master_code(self):
        """Settings: the owner chooses the Master code. Signed-in owner only; the code is stored as a hash and never shown."""
        who = self._who()
        if not who or not who[1]: return self._err(404, "Not found")
        try: src = licensing.set_master_code(self._body().get("code"))
        except ValueError as e: return self._err(400, str(e))
        store.audit(who[0], "master_code.set", None, None); log.warning("The Master code was changed by %s", who[0])
        return self._json(200, {"ok": True, "source": src})

    def _models_machine(self, p):
        """The owner's Mac reports a training run (/api/models) and which model is live (/api/models/active). Same X-Hermit-Key as the usage numbers. A 4xx stays in the Mac's outbox."""
        import hmac, models_registry
        if not hmac.compare_digest(self.headers.get("X-Hermit-Key", ""), config.INGEST_KEY): return self._err(401, "Not allowed")
        try:
            b = self._body(limit=65536)
            if p == "/api/models":
                res = models_registry.record(b.get("entry"))
                if res != "same": store.audit("mac", "model." + res, None, str(b["entry"].get("version")))
                return self._json(200, {"result": res})
            models_registry.propose(b.get("version"), b.get("ollama_model"), b.get("date"), str(b.get("product") or "hermit"))      # a proposal only: the owner approves in the Training Lab
            store.audit("mac", "model.proposed", None, str(b.get("version"))); return self._json(200, {"result": "proposed"})
        except ValueError as e: return self._err(400, str(e))

    def _models_owner(self, p):
        """The owner approves a model for one product and task, or rolls that slot back. Signed-in owner only; the Mac's key never opens these."""
        import models_registry
        who = self._who()
        if not who or not who[1]: return self._err(404, "Not found")
        b = self._body()
        product, task = str(b.get("product") or ""), str(b.get("task") or "")
        try:
            res = models_registry.rollback(product, task, who[0]) if p.endswith("rollback") else models_registry.approve(str(b.get("version") or ""), product, task, who[0])
        except ValueError as e: return self._err(400, str(e))
        store.audit(who[0], "model." + ("rollback" if p.endswith("rollback") else "approve"), None, f"{product}/{task} {res.get('version')}")
        return self._json(200, res)

    def _org_new(self):
        who = self._who()
        if not who or not who[1]: return self._err(404, "Not found")
        b = self._body()
        try: oid = store.create_org(b.get("name"), str(b.get("region") or "US"), str(b.get("plan") or "Team"), str(b.get("status") or "Trial"))
        except ValueError as e: return self._err(400, str(e))
        store.audit(who[0], "org.create", oid, str(b.get("name"))[:80]); return self._json(200, {"id": oid})

    def _appaccess(self, actor, org, quiet=False):
        """What an owner or admin needs to give the app to their people: the address and the organization's access code (made on first ask)."""
        made = store.app_code(org, create=False) is None
        code = store.app_code(org, create=True)
        if made and not quiet: store.audit(actor, "appaccess.create", org, None)
        return {"enabled": gateway.enabled(), "url": os.environ.get("HERMIT_APP_URL", ""), "code": code, "testing": store.test_readers(org)}

    def _org_open(self, org):
        """Owner only: a 2-minute link that opens the Hermit app signed in as this organization (an owner preview; the organization's counts include it)."""
        who = self._who()
        if not who or not who[1]: return self._err(404, "Not found")
        if not gateway.enabled() or not os.environ.get("HERMIT_APP_URL"): return self._err(400, "The Hermit app address is not set up")
        if store.app_code_generation(org) is None: return self._err(404, "Not found")
        store.app_code(org, create=True)                                   # an organization that never had a code gets one, so it has a generation
        store.audit(who[0], "app.preview", org, None)
        self._json(200, {"url": os.environ["HERMIT_APP_URL"].rstrip("/") + "/__open?t=" + gateway.open_token(org)})

    def _org_remind(self, org):
        """Owner only: e-mail the organization's admins what the next onboarding step is. At most one reminder a day for an organization."""
        who = self._who()
        if not who or not who[1]: return self._err(404, "Not found")
        import mailer, onboarding
        res = onboarding.remind(org, who[0])
        if res.get("error"): return self._err(res.get("code", 400), res["error"])
        return self._json(200, res)

    def _org_limits(self, org):
        """Owner only: status (Active, Trial, Paused), trial end, monthly cost cap, teaching consent. Pause takes effect on the next request."""
        who = self._who()
        if not who or not who[1]: return self._err(404, "Not found")
        b = self._body(); kw = {}
        if "status" in b: kw["status"] = b["status"]
        if "trial_end" in b: kw["trial_end"] = b["trial_end"]
        if "cap_cents" in b: kw["cap_cents"] = b["cap_cents"]
        if "share_teaching" in b: kw["share_teaching"] = b["share_teaching"]
        if not kw: return self._err(400, "Nothing to change")
        try: res = store.set_org_limits(org, **kw)
        except ValueError as e: return self._err(400, str(e))
        store.audit(who[0], "org.limits", org, ",".join(f"{k}={kw[k]}" for k in kw)); return self._json(200, res)

    def _addoncheck(self):
        """The Hermit app asks whether this organization has an optional add-on (Environment research). Same X-Hermit-Key as the usage numbers. Off unless the owner turned it on."""
        import hmac
        if not hmac.compare_digest(self.headers.get("X-Hermit-Key", ""), config.INGEST_KEY): return self._err(401, "Not allowed")
        b = self._body(); org = str(b.get("org_id") or "")
        return self._json(200, {"allowed": store.addon_on(org, str(b.get("addon") or "")) and store.access(org) is None and not store.cap_reached(org)})

    def _env_lookup(self):
        """One Environment research for a place name. Needs the add-on on for the organization. Every lookup is recorded as one use and billed per use."""
        import hmac, environment
        if not hmac.compare_digest(self.headers.get("X-Hermit-Key", ""), config.INGEST_KEY): return self._err(401, "Not allowed")
        b = self._body(); org = str(b.get("org_id") or "")
        if not store.addon_on(org, "environment"): return self._err(403, "Environment research is not turned on for this organization")
        why = store.access(org) or ("The monthly cost cap is reached" if store.cap_reached(org) else None)
        if why: return self._err(403, why)
        wp = store.find_workplace(org, str(b.get("workplace") or "")) if b.get("workplace") else None
        r = environment.lookup(b.get("name"), store.org_source_secrets(org))
        if r["status"] != "bad_name":
            if wp is None:
                with store.db() as c: row = c.execute("SELECT name FROM workplaces WHERE org_id=? ORDER BY name LIMIT 1", (org,)).fetchone()
                wpn = row["name"] if row else None
            else: wpn = str(b.get("workplace"))
            if wpn: store.record_usage(org, wpn, "environment_search", 1, 0, 0, "brave" if r["paid"] else "wikipedia")
        return self._json(200, r)

    def _key_machine(self, p):
        """The Felixa apps (Radar) ask whether a key may be used, and tell Hermit about a new key. Sent with the same X-Hermit-Key as the usage numbers."""
        import hmac
        if not hmac.compare_digest(self.headers.get("X-Hermit-Key", ""), config.INGEST_KEY): return self._err(401, "Not allowed")
        b = self._body()
        if p == "/api/keycheck":
            return self._json(200, {"allowed": store.key_allowed(b.get("fingerprint"), str(b.get("org_id") or ""), b.get("workplace") or None)})
        try: kid, fp = store.register_key(b.get("kind"), b.get("label"), b.get("secret"))
        except ValueError as e: return self._err(400, str(e))
        return self._json(200, {"fingerprint": fp})

    def _keys_owner(self, p):
        who = self._who()
        if not who or not who[1]: return self._err(404, "Not found")
        b = self._body(); what = p.rsplit("/", 1)[-1]
        try:
            if what == "add":
                kid, fp = store.register_key(b.get("kind"), b.get("label"), b.get("secret")); store.audit(who[0], "key.add", None, fp); return self._json(200, {"id": kid, "fingerprint": fp})
            kid = int(b.get("id"))
            if what == "grant":
                store.set_grant(kid, str(b.get("org_id") or ""), int(b.get("workplace_id") or 0), bool(b.get("allowed"))); store.audit(who[0], "key.grant" if b.get("allowed") else "key.ungrant", str(b.get("org_id")), str(kid)); return self._json(200, {"ok": True})
            if what == "revoke":
                store.set_revoked(kid, bool(b.get("revoked"))); store.audit(who[0], "key.revoke" if b.get("revoked") else "key.restore", None, str(kid)); return self._json(200, {"ok": True})
            if what == "reveal":
                sec = store.reveal_key(kid)
                if sec is None: return self._err(404, "Not found")
                store.audit(who[0], "key.reveal", None, str(kid)); return self._json(200, {"secret": sec})
        except (TypeError, ValueError) as e: return self._err(400, str(e) if isinstance(e, ValueError) else "Bad request")
        return self._err(404, "Not found")

    def _sources(self, org):
        """An admin of the organization (or the owner) connects or removes a source for Environment Setup. The key is never shown again."""
        who = self._who(); role = self._role(who, org) if who else None
        if role not in ("owner", "admin"): return self._err(404 if not role else 403, "Not found" if not role else "Only an admin can do this")
        b = self._body(); src = str(b.get("source") or "")
        try:
            if b.get("remove"): store.remove_org_source(org, src); store.audit(who[0], "source.remove", org, src)
            else: store.set_org_source(org, src, b.get("secret")); store.audit(who[0], "source.connect", org, src)
        except ValueError as e: return self._err(400, str(e))
        return self._json(200, {"sources": store.org_sources(org)})

    def _org_action(self, org, what):
        who = self._who(); role = self._role(who, org) if who else None
        if role not in ("owner", "admin"): return self._err(404 if not role else 403, "Not found" if not role else "Only an admin can do this")
        b = self._body()
        if what == "workplaces":
            name = str(b.get("name", "")).strip()
            if not 1 <= len(name) <= 80: return self._err(400, "Give the workplace a name (1 to 80 characters)")
            try: wid = store.add_workplace(org, name)
            except Exception: return self._err(400, "That name is already used")
            return self._json(200, {"id": wid})
        email = str(b.get("email", "")).strip().lower()
        if not re.fullmatch(r"[^@\s]{1,64}@[^@\s]{1,200}", email): return self._err(400, "That e-mail address is not valid")
        r = str(b.get("role", "viewer"))
        tok = auth.new_token()
        try: res = store.create_invite(email, org, r, auth.token_hash(tok))
        except ValueError as e: return self._err(400, str(e))
        if res == "existing": return self._json(200, {"added": True})
        import mailer
        link = f"/accept.html?token={tok}"; sent = mailer.invite(email, (store.org_names([org]) or {}).get(org, org), link, r)
        if sent: store.audit(who[0], "mail.invite", org, email)
        return self._json(200, {"link": link, "emailed": sent})

    def _people(self, org, what):
        who = self._who(); role = self._role(who, org) if who else None
        if role not in ("owner", "admin"): return self._err(404 if not role else 403, "Not found" if not role else "Only an admin can do this")
        b = self._body(); email = str(b.get("email", "")).strip().lower(); me = who[0]
        try:
            if what == "role": store.set_role(org, email, str(b.get("role", ""))); store.audit(me, "role:" + str(b.get("role")), org, email)
            elif what == "remove": store.remove_member(org, email); store.audit(me, "remove", org, email)
            elif what == "revoke": store.revoke_invite(org, email); store.audit(me, "revoke_invite", org, email)
            else:
                if not store.is_member(org, email): return self._err(404, "Not found")
                tok = auth.new_token(); store.create_reset(email, auth.token_hash(tok)); store.audit(me, "reset_link", org, email)
                return self._json(200, {"link": f"/reset.html?token={tok}"})
        except LookupError: return self._err(404, "Not found")
        except ValueError as e: return self._err(400, str(e))
        self._json(200, {"ok": True})

    def _reset_done(self):
        b = self._body(); tok = str(b.get("token", "")); pw = str(b.get("password", ""))
        if len(pw) < config.MIN_PASSWORD or len(pw) > 200: return self._err(400, f"Use a password of at least {config.MIN_PASSWORD} characters")
        em0 = store.read_reset(auth.token_hash(tok))
        if em0 and not self._may_use_master(em0): return self._err(404, "This link is not valid any more")          # a customer has no password to reset on Master
        secret = None if config.NO_2FA else auth.new_totp_secret(); email = store.complete_reset(auth.token_hash(tok), auth.hash_password(pw), secret)
        if not email: return self._err(404, "This link is not valid any more")
        store.audit(email, "reset_done")
        if not secret: return self._json(200, {"email": email})                            # no authenticator app: the password is all that is set
        return self._json(200, {"email": email, "secret": secret, "uri": f"otpauth://totp/Felixa%20Hermit:{email}?secret={secret}&issuer=Felixa%20Hermit"})

    def _password(self):
        who = self._who()
        if not who: return self._err(401, "Not signed in")
        b = self._body(); u = store.get_owner(who[0]); new = str(b.get("new", ""))
        key = f"pw|{who[0]}"
        if auth.blocked(key): return self._err(429, "Too many attempts. Try again in 15 minutes.")
        if not auth.check_password(str(b.get("current", ""))[:200], u["pw_hash"]): auth.fail(key); return self._err(400, "Your current password is not right")
        if len(new) < config.MIN_PASSWORD or len(new) > 200: return self._err(400, f"Use a password of at least {config.MIN_PASSWORD} characters")
        store.change_password(who[0], auth.hash_password(new), auth.token_hash(self._token())); store.audit(who[0], "password_change")
        auth.clear(key); self._json(200, {"ok": True})

    def _accept(self):
        b = self._body(); tok = str(b.get("token", "")); pw = str(b.get("password", ""))
        if len(pw) < config.MIN_PASSWORD or len(pw) > 200: return self._err(400, f"Use a password of at least {config.MIN_PASSWORD} characters")
        if not store.read_invite(auth.token_hash(tok)): return self._err(404, "This invitation is not valid any more")
        secret = None if config.NO_2FA else auth.new_totp_secret()
        email = store.accept_invite(auth.token_hash(tok), auth.hash_password(pw), secret)
        if not email: return self._err(404, "This invitation is not valid any more")
        if not secret: return self._json(200, {"email": email})
        return self._json(200, {"email": email, "secret": secret, "uri": f"otpauth://totp/Felixa%20Hermit:{email}?secret={secret}&issuer=Felixa%20Hermit"})

    def _chat(self, org, wid):
        who = self._who(); role = self._role(who, org) if who else None
        if role not in ("owner", "admin"): return self._err(404 if not role else 403, "Not found" if not role else "Only an admin can add chats")
        why = store.access(org) or ("The monthly cost cap is reached" if store.cap_reached(org) else None)
        if why: return self._err(403, why)
        res = store.workplaces(org, True); wp = next((w for w in (res or {}).get("workplaces", []) if w["id"] == wid), None)
        if not wp: return self._err(404, "Not found")
        n = int(self.headers.get("Content-Length") or 0)
        if not 0 < n <= MAX_UPLOAD: return self._err(413, "The file is empty or larger than 25 MB")
        with _jobs_lock:
            if any(j["org"] == org and j["wid"] == wid and j["state"] == "running" for j in _jobs.values()): return self._err(409, "A chat is already being read for this workplace")
            data = self.rfile.read(n); jid = auth.new_token()[:24]
            _jobs[jid] = {"org": org, "wid": wid, "state": "running", "error": None, "numbers": None}
        name = (self.headers.get("X-Filename") or "chat.txt")[:120]
        def work():
            import engine_connector
            try: _jobs[jid]["numbers"] = engine_connector.analyse(org, wp["name"], name, data); _jobs[jid]["state"] = "done"
            except Exception as e:
                log.warning("chat job failed: %s", type(e).__name__); _jobs[jid].update(state="failed", error="The chat could not be read. Try again later.")
        threading.Thread(target=work, daemon=True).start()
        self._json(200, {"job": jid})

    def _accept_terms(self):
        email = self._owner()
        if not email: self.close_connection = True; return self._err(401, "Not signed in")
        status, out, heads = terms.accept(self, self._body(), email)
        if status != 200: return self._err(status, out["error"])
        store.audit(email, "terms.accept")
        self._json(200, out, headers=heads)

    def _may_use_master(self, email):
        """Master is for the owner and for the people the owner chose for the Training Lab and the Research Lab. A customer, whatever organization they belong to, never signs in here: they use the Hermit app."""
        u = store.get_owner(email)
        if not u: return False
        if u["is_owner"]: return True
        who = (email, False, {})
        return bool(teach_routes.can_teach(who) or asclepios_routes.can_rate(who))

    def _finish(self, email, remember=True):
        u = store.get_owner(email)
        if not self._may_use_master(email):
            store.audit(email, "login.refused_master"); return self._err(401, "Email or password is not right")          # the same words as a wrong password: nothing tells a customer that the account exists
        if u and not u["is_owner"] and store.all_memberships(email) and not store.memberships_of(email):
            store.audit(email, "login.blocked"); return self._err(403, "Your organization is paused or its trial has ended. Contact Felixa.")
        store.audit(email, "login")
        t = auth.new_token()
        hours = config.SESSION_HOURS if remember else 12                               # "Keep me signed in" off: 12 hours, and a cookie that goes when the browser closes
        store.add_session(auth.token_hash(t), email, hours)
        self._json(200, {"ok": True}, headers=[self._cookie(t, min(hours * 3600, 34560000) if remember else None)])

    def _login(self):
        b = self._body(); email = str(b.get("email", "")).lower()[:200]; pw = str(b.get("password", ""))[:200]
        key = f"{self._ip()}|{email}"
        if auth.blocked(key) or auth.blocked(self._ip()): return self._err(429, "Too many attempts. Try again in 15 minutes.")
        o = store.get_owner(email)
        if not (o and auth.check_password(pw, o["pw_hash"])):
            if not o: auth.check_password(pw, "scrypt$AAAAAAAAAAAAAAAAAAAAAA==$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=")   # same work either way
            auth.fail(key); auth.fail(self._ip()); return self._err(401, "Email or password is not right")
        if not self._may_use_master(email):
            auth.fail(key); auth.fail(self._ip()); store.audit(email, "login.refused_master"); return self._err(401, "Email or password is not right")      # a customer learns nothing, not even that the password was right
        if auth.needs_code(o): return self._json(200, {"step": "code", "ticket": auth.make_ticket(email)})
        auth.clear(key); self._finish(email, b.get("remember") is not False)

    def _rp(self, gate=False):
        """(rp id, origin) of this page. A passkey made on Master also works on the Hermit page when HERMIT_PASSKEY_DOMAIN names their shared parent domain."""
        host = (self._host() or "").strip().lower()
        if not re.fullmatch(r"[a-z0-9.-]{1,200}(:\d{1,5})?", host) or (gateway.is_app_host(self) and not gate): raise passkey.Bad("Open Master at its own address.")
        return passkey.rp_for(host, os.environ.get("HERMIT_PASSKEY_DOMAIN", "")), ("https://" if config.SECURE_COOKIE else "http://") + host

    def _passkey(self, p, gate=False):
        """Face ID / Touch ID / Windows Hello: register a key (signed in) and sign in with it (not signed in). On the Hermit page (gate) a person signs in with a key, or adds one right after typing their password."""
        if not passkey.OK: return self._err(501, "Passkeys are not available on this server.")
        b = self._body(16384)
        try:
            rp_id, origin = self._rp(gate)
            if p == "/api/passkey/login/options":
                t, ch = passkey.new_challenge("login")
                return self._json(200, {"ticket": t, "challenge": passkey.b64u(ch), "rpId": rp_id, "userVerification": "required", "timeout": 60000})
            if p == "/api/passkey/login":
                key = "pk|" + self._ip()
                if auth.blocked(key): return self._err(429, "Too many attempts. Try again in 15 minutes.")
                try:
                    ch, _ = passkey.take_challenge(b.get("ticket"), "login")
                    k = store.get_passkey(str(b.get("id", "")))
                    if not k: raise passkey.Bad("This device is not registered. Sign in with your password.")
                    n = passkey.verify_assertion(rp_id, origin, ch, k["pub"], k["sign_count"], passkey.unb64u(b.get("clientDataJSON")), passkey.unb64u(b.get("authenticatorData")), passkey.unb64u(b.get("signature")))
                except passkey.Bad as e:
                    auth.fail(key); return self._err(401, str(e))
                store.touch_passkey(k["id"], n); auth.clear(key); store.audit(k["email"], "login.passkey")
                if gate: return gateway.finish_member(self, k["email"], b.get("remember") is not False)
                return self._finish(k["email"], b.get("remember") is not False)
            if gate:
                # The Hermit page has no Master session. A person who has just typed their password holds a one-time "enrol" ticket (gateway.finish_member) that names them.
                if p == "/api/passkey/register/options":
                    try: _, email = passkey.take_challenge(b.get("enrol"), "enrol", keep=True)
                    except passkey.Bad as e: return self._err(401, str(e))
                elif p == "/api/passkey/register": email = None            # the register ticket names the person, below
                else: return self._err(404, "Not found")
            else:
                who = self._who()
                if not who: return self._err(401, "Not signed in")
                email = who[0]
            if p == "/api/passkey/register/options":
                t, ch = passkey.new_challenge("register", email)
                return self._json(200, {"ticket": t, "challenge": passkey.b64u(ch), "rp": {"id": rp_id, "name": "Felixa Hermit" if gate else "Felixa Master"}, "user": {"id": passkey.b64u(hashlib.sha256(email.encode()).digest()), "name": email, "displayName": email},
                                        "pubKeyCredParams": [{"type": "public-key", "alg": -7}, {"type": "public-key", "alg": -257}], "timeout": 60000, "attestation": "none",
                                        "authenticatorSelection": {"residentKey": "required", "requireResidentKey": True, "userVerification": "required"},
                                        "excludeCredentials": [{"type": "public-key", "id": k["id"]} for k in store.list_passkeys(email)]})
            if p == "/api/passkey/register":
                try:
                    ch, who_email = passkey.take_challenge(b.get("ticket"), "register")
                    if email is None: email = who_email
                    elif who_email != email: raise passkey.Bad("The sign-in took too long. Try again.")
                    cid, pub, n = passkey.verify_registration(rp_id, origin, ch, passkey.unb64u(b.get("clientDataJSON")), passkey.unb64u(b.get("attestationObject")))
                    if passkey.b64u(cid) != str(b.get("id", "")): raise passkey.Bad("bad key id")
                except passkey.Bad as e: return self._err(400, str(e))
                store.add_passkey(email, passkey.b64u(cid), pub, n, str(b.get("label") or "This device")); store.audit(email, "passkey.add")
                return self._json(200, {"ok": True, "keys": store.list_passkeys(email)})
            if p == "/api/passkey/remove":
                store.remove_passkey(email, str(b.get("id", ""))); store.audit(email, "passkey.remove")
                return self._json(200, {"keys": store.list_passkeys(email)})
        except passkey.Bad as e: return self._err(400, str(e))
        return self._err(404, "Not found")

    def _code_setting(self):
        """The authenticator code at sign-in is optional: a signed-in person switches it off or on for their own account, after typing their password."""
        who = self._who()
        if not who: return self._err(401, "Not signed in")
        b = self._body(); email = who[0]; key = f"{self._ip()}|{email}"
        if auth.blocked(key): return self._err(429, "Too many attempts. Try again in 15 minutes.")
        u = store.get_owner(email)
        if not auth.check_password(str(b.get("password", ""))[:200], u["pw_hash"]): auth.fail(key); return self._err(401, "Your password is not right")
        auth.clear(key); on = bool(b.get("on")); store.set_totp_off(email, not on); store.audit(email, "code.on" if on else "code.off")
        return self._json(200, {"code_at_sign_in": on})

    def _forgot(self):
        """Forgot password: a one-time link goes to the account's e-mail. The answer is the same whether the account exists or not, so nobody can look up who has one."""
        import mailer
        b = self._body(); email = str(b.get("email", "")).strip().lower()[:200]; key = "forgot|" + self._ip()
        if auth.blocked(key): return self._err(429, "Too many tries. Wait 15 minutes.")
        auth.fail(key)                                                                      # counts every ask: five an address per 15 minutes
        sent = False
        try:
            if mailer.enabled() and re.fullmatch(r"[^@\s]{1,64}@[^@\s]{1,200}", email) and store.get_owner(email) and self._may_use_master(email):          # no mail set up: no link is made (a link nobody receives would only cancel the one an admin sent)
                tok = auth.new_token(); store.create_reset(email, auth.token_hash(tok), hours=2); store.audit(email, "forgot_password")
                sent = mailer.reset_password(email, f"/reset.html?token={tok}")
        except Exception:
            log.exception("forgot password: the reset link could not be made or sent"); sent = False          # the answer stays the same as for a stranger
        return self._json(200, {"ok": True, "mail": mailer.enabled(), "sent": bool(sent) if mailer.enabled() else False})

    def _login_owner_code(self):
        """The owner's own code (HERMIT_OWNER_CODE) signs the owner in to Master. Guesses are counted per address and across all addresses; the audit log records every sign-in made this way."""
        b = self._body(); key = "oc|" + self._ip()
        with auth._lock:
            recent = [t for t in auth._fails.get("oc|all", []) if t > time.time() - 900]; auth._fails["oc|all"] = recent
        if auth.blocked(key) or len(recent) >= 30: return self._err(429, "Too many tries. Try again in 15 minutes.")
        got = licensing._norm_code(str(b.get("code", ""))[:64])
        if not got or not licensing._is_owner_code(got):
            auth.fail(key); auth.fail("oc|all"); return self._err(401, "The code is not right")
        owners = store.owner_emails()
        if not owners: return self._err(401, "The code is not right")
        em = (os.environ.get("HERMIT_OWNER_EMAIL", "").strip().lower() or owners[0]); em = em if em in owners else owners[0]
        auth.clear(key); store.audit(em, "login.owner_code"); log.warning("Master sign-in with the Master code from %s", self._ip())
        self._finish(em, b.get("remember") is not False)

    def _login_code(self):
        b = self._body(); email = auth.read_ticket(str(b.get("ticket", "")))
        if not email: return self._err(401, "Sign in again")
        key = f"{self._ip()}|{email}"
        if auth.blocked(key): return self._err(429, "Too many attempts. Try again in 15 minutes.")
        o = store.get_owner(email)
        c = auth.check_totp(o["totp_secret"], str(b.get("code", "")), o["totp_last"]) if o else None
        if c is None: auth.fail(key); return self._err(401, "That code is not right")
        store.set_totp_last(email, c); auth.clear(key); self._finish(email, b.get("remember") is not False)

    def log_message(self, fmt, *a):
        log.info("%s %s", self.address_string(), fmt % a)

def bootstrap_app_code():
    """HERMIT_APP_CODE="Master=1111": the organization with that name (made if it does not exist) gets that access code at every start. Delete the variable to stop; press New code in Master to change it."""
    spec = os.environ.get("HERMIT_APP_CODE", "").strip()
    if "=" not in spec: return False
    name, code = [x.strip() for x in spec.split("=", 1)]
    try:
        oid = store.find_org(name) or store.create_org(name, "US", "Team", "Active")
        if store.app_code(oid, create=False) != store.normalize_app_code(code):         # only when it differs: setting it again would sign everybody out at every restart
            store.set_app_code(oid, code); store.audit("startup", "appcode.set", oid, None)
        log.warning("The access code of %s is set from HERMIT_APP_CODE. It is easy to guess: delete the variable when the testing is done.", name)
        return True
    except ValueError as e:
        log.error("HERMIT_APP_CODE: %s", e); return False

def bootstrap_reset():
    """No e-mail yet? Put an address in the variable HERMIT_RESET_USER and restart: a one-time reset link (2 hours) is written to the log. Delete the variable afterwards."""
    email = os.environ.get("HERMIT_RESET_USER", "").strip().lower()
    if not email or not store.get_owner(email): return False
    tok = auth.new_token(); store.create_reset(email, auth.token_hash(tok), hours=2); store.audit("startup", "reset_link", None, email)
    log.warning("Reset link for %s (works once, 2 hours): %s/reset.html?token=%s . Now delete HERMIT_RESET_USER from the variables.", email, (os.environ.get("HERMIT_PUBLIC_URL") or "").rstrip("/"), tok)
    return True

def bootstrap_restore():
    """HERMIT_RESTORE_ORG="Master": a removed organization of that name (or id) is brought back at the start; several names are separated by commas. Nothing happens for an organization that is not removed, so the variable may stay or be deleted."""
    names = [x.strip() for x in os.environ.get("HERMIT_RESTORE_ORG", "").split(",") if x.strip()]
    if not names or not config.LICENSE: return False
    did = False
    for name in names:
        oid = store.find_org(name)
        if not oid: log.error("HERMIT_RESTORE_ORG: no organization named %s", name); continue
        with licensing._db(immediate=True) as c: state = licensing.restore_core(c, oid, "startup")
        if state is not None: log.warning("Organization %s was brought back from HERMIT_RESTORE_ORG (now %s).", name, state); did = True
    return did

def bootstrap_owner():
    """First start on a host with no terminal (Railway): HERMIT_OWNER_EMAIL and HERMIT_OWNER_PASSWORD create the owner once. The authenticator link is written to the log once; delete the password variable afterwards."""
    email = os.environ.get("HERMIT_OWNER_EMAIL", "").strip().lower(); pw = os.environ.get("HERMIT_OWNER_PASSWORD", "")
    if not email or not pw or store.get_owner(email): return False
    if not re.fullmatch(r"[^@\s]{1,64}@[^@\s]{1,200}", email): log.error("HERMIT_OWNER_EMAIL is not an e-mail address"); return False
    if len(pw) < config.MIN_PASSWORD: log.error("HERMIT_OWNER_PASSWORD needs %s or more characters", config.MIN_PASSWORD); return False
    secret = None if config.NO_2FA else auth.new_totp_secret()
    store.put_owner(email, auth.hash_password(pw), secret); store.audit("startup", "owner.create", None, email)
    if secret: log.warning("Owner %s created. Add this link to your authenticator app (shown once): otpauth://totp/Felixa%%20Hermit:%s?secret=%s&issuer=Felixa%%20Hermit . Now delete HERMIT_OWNER_PASSWORD from the variables.", email, email, secret)
    else: log.warning("Owner %s created. Now delete HERMIT_OWNER_PASSWORD from the variables.", email)
    return True


def seal_storage():
    """Chats and recordings on disk: see atrest.py."""
    atrest.seal_all("master", recordings.seal_jobs() + [
        lambda: atrest.seal_rows(teach_store.PATH, "contrib_inbox", "chat_id", ("messages",)),
        lambda: atrest.seal_rows(teach_store.PATH, "items", "id", ("messages", "suggestions"))])
    atrest.drop_backup()


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if config.DEMO:
        import demo; demo.seed(); demo.seed_teach()
    store.conn().close()
    seal_storage()                                              # encrypts what was saved before the storage key was set; does nothing without one
    bootstrap_owner(); bootstrap_reset(); bootstrap_app_code(); bootstrap_restore()
    licensing.start_trial_reminders()                                                                                  # one mail before and one after a trial ends (needs the mail settings)
    import engine_connector; engine_connector.start_login_watch(); engine_connector.start_watchdog()              # keeps Ollama running so the reader that learns from the Teach answers always works
    # --- pull worker (HERMIT_CONTRIB_WORKER): checks the worker settings, then resume() as before. One line here; the rest is in contribute.py
    if config.CONTRIBUTE: contribute.startup()
    # --- end pull worker
    log.info("Felixa Hermit on http://%s:%s%s", config.HOST, config.PORT, " (demo data)" if config.DEMO else "")
    ThreadingHTTPServer((config.HOST, config.PORT), H).serve_forever()

if __name__ == "__main__":
    main()
