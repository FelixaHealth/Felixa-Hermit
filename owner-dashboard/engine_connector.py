"""The Hermit engine runs behind Felixa Hermit. A chat file goes to the engine; only the NUMBERS are kept, the text is dropped.
Readers, in order: Ollama (the Hermit engine's AI reader), then the Claude login ONLY when the owner switches it on (HERMIT_CLAUDE_LOGIN=1, for testing, made-up chats), then the OpenAI login (Codex, signed in with ChatGPT) ONLY when the owner switches it on (HERMIT_CODEX_LOGIN=1, same rules), then the word rules (backup).
HERMIT_READER=auto (default) | ollama | claude_login | codex_login | rules forces one reader. The Claude login sends the chat text to Anthropic and the OpenAI login to OpenAI: the owner's switch is the consent, and neither is on by default."""
import json, os, re, shutil, subprocess, threading, time, urllib.parse, urllib.request, uuid
import store, models_registry

BASE = os.environ.get("HERMIT_ENGINE_URL", "http://127.0.0.1:8795").rstrip("/")
KEYS = {"hermit_engine": "ollama", "claude_login": "claude_cli", "codex_login": "codex_cli", "word_rules": "rules"}      # Hermit's name of a reader -> the engine's key

def _switch(name, env):
    """The owner's switch on the dashboard ('on' / 'off') when it was ever touched, else the environment variable (off unless it is 1). Either one is the owner's consent."""
    try: v = store.get_setting("switch_" + name)
    except Exception: v = ""
    return v == "on" if v in ("on", "off") else os.environ.get(env, "0") == "1"
def _claude_login_on(): return _switch("claude_login", "HERMIT_CLAUDE_LOGIN")
def _codex_login_on(): return _switch("codex_login", "HERMIT_CODEX_LOGIN")
def switches(): return {"claude_login": _claude_login_on(), "codex_login": _codex_login_on()}
def set_switches(claude_login, codex_login):
    store.set_setting("switch_claude_login", "on" if claude_login else "off"); store.set_setting("switch_codex_login", "on" if codex_login else "off")
CLAUDE_MODELS = ("haiku", "sonnet")
def claude_model():
    """Which Claude model the Claude login reads with, in every app: the owner's pick, Haiku (fast) until one is made."""
    try: v = store.get_setting("claude_model")
    except Exception: v = None
    return v if v in CLAUDE_MODELS else "haiku"
def set_claude_model(v):
    if v not in CLAUDE_MODELS: raise ValueError("bad request")
    store.set_setting("claude_model", v)
def _family_on(f):
    """The owner's switch of an engine family on the dashboard: on until the owner turns it off. Hermit and Phantom are separate engines with separate algorithms."""
    try: return store.get_setting("switch_family_" + f) != "off"
    except Exception: return True
def family_switches(): return {"hermit": _family_on("hermit"), "phantom": _family_on("phantom")}
def set_family_switches(hermit, phantom):
    store.set_setting("switch_family_hermit", "on" if hermit else "off"); store.set_setting("switch_family_phantom", "on" if phantom else "off")
def _forced(): return (os.environ.get("HERMIT_READER") or "auto").strip().lower()

def _get(path, timeout=5):
    with urllib.request.urlopen(BASE + path, timeout=timeout) as r:
        return json.loads(r.read())

def _post_json(path, body, timeout=30):
    req = urllib.request.Request(BASE + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())

def _upload(filename, data):
    b = uuid.uuid4().hex
    body = (f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="{os.path.basename(filename)}"\r\nContent-Type: application/octet-stream\r\n\r\n').encode() + data + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(BASE + "/api/upload", body, {"Content-Type": f"multipart/form-data; boundary={b}"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())

def families():
    """The engines the engine computer can run, from its /api/options: always Hermit; Phantom only when it is switched on and installed there. An engine that does not say (an older one) runs Hermit only."""
    try: got = _get("/api/options", 3).get("families")
    except Exception: got = None
    got = [f for f in ("hermit", "phantom") if isinstance(got, list) and f in got] or ["hermit"]      # an engine that says nothing runs Hermit only
    return [f for f in got if _family_on(f)]

def status():
    """{connected, engine}: engine is 'hermit_engine' (Ollama), 'claude_login' or 'codex_login' (testing, switched on by the owner), 'word_rules' or None."""
    try:
        engines = {e["key"]: e for e in _get("/api/options", 3)["engines"]}
    except Exception:
        return {"connected": False, "engine": None}
    have = {"hermit_engine": bool(engines.get("ollama", {}).get("available")),
            "claude_login": _claude_login_on() and bool(engines.get("claude_cli", {}).get("available")),
            "codex_login": _codex_login_on() and bool(engines.get("codex_cli", {}).get("available")),
            "word_rules": bool(engines.get("rules", {}).get("available"))}
    want = {"ollama": "hermit_engine", "claude_login": "claude_login", "codex_login": "codex_login", "rules": "word_rules"}.get(_forced())
    if want:                                                   # forced reader: it is used or nothing is (no silent fallback)
        return {"connected": True, "engine": want if have[want] else None}
    for k in ("hermit_engine", "claude_login", "codex_login", "word_rules"):
        if have[k]: return {"connected": True, "engine": k}
    return {"connected": True, "engine": None}

def _engine(key):
    """The engine object for /api/analyse. The AI readers (Ollama, Claude login) read with the Hermit AI reader (engine.reader = hermit: every message, three layers).
    The Claude login needs the engine's consent tick: it is sent only because the owner switched the login on. HERMIT_OLLAMA_MODEL picks the Ollama model (else the engine's default)."""
    if key == "rules": return {"key": "rules"}
    e = {"key": key, "reader": "hermit"}
    if key in ("claude_cli", "codex_cli"): e["consent_cloud"] = True
    if key == "claude_cli": e["model"] = claude_model()
    if key not in ("claude_cli", "codex_cli"):
        m = ollama_model(registry_first=True)             # the model the owner approved for Master's per-message reader (task hermit_reader), else the owner's setting, else the engine's default
        if m and (models_registry.active_model("master", "hermit_reader") or os.environ.get("HERMIT_OLLAMA_MODEL")): e["model"] = m
    return e

def _extra(jid, result):
    """Numbers for conflict, disagreement, the highest escalation stage and resolved episodes. Counts only; no text.
    The analysis asks for the escalation track, so FEM (fed by the AI reader's candidates when the Hermit reader ran), the disagreement tab (talk_flow) and DEM are already in the result.
    Only if they are missing is the track read afterwards, with word rules. If that fails too the chat still counts, with zeros."""
    out = {"conflict": 0, "disagreement": 0, "peak_stage": 0, "resolved": 0}
    try: out["conflict"] = int(((result.get("conflict") or {}).get("summary") or {}).get("incidents") or 0)
    except Exception: pass
    try:
        t = result if (result.get("talk_flow") and result.get("escalation")) else _post_json(f"/api/jobs/{jid}/tracks", {"tracks": ["escalation"]}, timeout=300)
        tf = t.get("talk_flow") or {}
        out["disagreement"] = sum(1 for ex in tf.get("exchanges") or [] for m in ex.get("messages") or [] if m.get("stance") == "disagree")
        stages = [int(b.get("stage") or 0) for ex in ((t.get("fem") or {}).get("exchange_results") or []) for b in ((ex.get("loud") or {}).get("by_message") or [])]
        es = (t.get("escalation") or {}).get("summary") or {}
        hs = str(es.get("highest_stage") or "S0"); from_summary = int(hs[1:]) if hs[:1] == "S" and hs[1:].isdigit() else 0
        out["peak_stage"] = min(4, max(stages) if stages else from_summary)
        out["resolved"] = int(es.get("resolved") or 0)
    except Exception: pass
    return out

def numbers_from_result(jid, result):
    """The numbers of one finished job (counts only, no text): (nums, extra). Used for a chat added in the dashboard and for a chat read through the app gateway."""
    s = result["summary"]; lv = {x["level"]: x["count"] for x in result["levels"]}
    nums = {"chats": s["messages_in_scope"], "low": lv.get(1, 0) + lv.get(2, 0), "medium": lv.get(3, 0), "high": lv.get(4, 0) + lv.get(5, 0),
            "held": s["messages_handoff"], "people": len(s["participants"])}
    return nums, _extra(jid, result)

def record_numbers(org_id, workplace, engine_label, nums, extra, app="hermit"):
    more = {} if app == "hermit" else {"app": app}                      # Hermit's own call stays exactly as it was
    store.record_stats(org_id, workplace, nums["chats"], nums["low"], nums["medium"], nums["high"], nums["held"], nums["people"], **more, **extra)
    if engine_label not in {v[1] for v in PAID.values()}:             # a paid engine's line is written with its tokens (gateway._count), not as a count of messages
        store.record_usage(org_id, workplace, engine_label, nums["chats"], 0, 0, **more)
    try: store.touch_fleet(org_id, workplace, os.environ.get("HERMIT_VERSION", ""), os.environ.get("HERMIT_ENGINE_VERSION", ""), engine_label)
    except Exception: pass                                           # a missing version note never fails a chat that was already read

def reader_for_app():
    """(label, engine object) the gateway puts into every analysis a customer starts: the reader the owner chose (Ollama, else word rules), never the customer's own pick. (None, None) when no reader is available."""
    st = status()
    if st["engine"] in ("claude_login", "codex_login"): st = {"engine": "word_rules"}        # the sign-in logins are for the owner's tests only: customers' chats never go to Anthropic or OpenAI through them
    if not st["engine"]: return None, None
    return st["engine"], _engine(KEYS[st["engine"]])

def speed_test(rounds=2):
    """Seconds one tiny question takes through the Claude login, asked `rounds` times in a row (the first includes the start-up of the Claude command). Nothing from any chat is sent."""
    pick = tester_reader("claude_cli")
    if not pick: return {"ok": False, "message": "Claude login is off or not signed in."}
    eng = {k: v for k, v in pick[1].items() if k in ("key", "model", "consent_cloud")}
    secs = []
    for _ in range(max(1, int(rounds))):
        t0 = time.monotonic()
        try: r = _post_json("/api/ai/read", {"prompt": "Reply with the single word: ok", "engine": eng}, 125)
        except Exception: return {"ok": False, "seconds": secs, "message": "The engine did not answer in time."}
        if not isinstance(r, dict) or not r.get("text"): return {"ok": False, "seconds": secs, "message": "The Claude login gave no answer."}
        secs.append(round(time.monotonic() - t0, 1))
    return {"ok": True, "seconds": secs}

def speed_runs():
    """The last timed readings of the engine and their middle speed: seconds and counts only, no chat and no file name."""
    try: r = _get("/api/speed", 5)
    except Exception: return {"ok": False, "runs": [], "message": "The engine did not answer."}
    return {"ok": True, **r} if isinstance(r, dict) else {"ok": False, "runs": []}


def tester_reader(key, model=None):
    """(label, engine object) for a testing organization's pick, or None. Only the Claude login and the OpenAI login (each when the owner switched it on and it is signed in), the Hermit engine and the word rules; never a key-based API."""
    want = {"claude_cli": "claude_login", "codex_cli": "codex_login", "ollama": "hermit_engine", "rules": "word_rules"}.get(key)
    if not want: return None
    try: engines = {e["key"]: e for e in _get("/api/options", 3)["engines"]}
    except Exception: return None
    ok = {"claude_login": want == "claude_login" and _claude_login_on() and bool(engines.get("claude_cli", {}).get("available")) and login_status("claude_login")["logged_in"],
          "codex_login": want == "codex_login" and _codex_login_on() and bool(engines.get("codex_cli", {}).get("available")) and login_status("openai_login")["logged_in"],
          "hermit_engine": bool(engines.get("ollama", {}).get("available")), "word_rules": True}[want]
    if not ok: return None
    engine = _engine(KEYS[want])
    ids = [m.get("id") for m in (engines.get(KEYS[want]) or {}).get("models") or [] if isinstance(m, dict)]
    if want == "claude_login": engine["model"] = model if model in CLAUDE_MODELS else claude_model()          # which Claude model: the tester's pick in the app, else the owner's pick in Master
    elif want in ("codex_login", "hermit_engine") and model in ids: engine["model"] = model          # any other model the reader offers
    return want, engine

# the paid engines a licensed customer may pick: the price list's id -> (the engine's key, the service its tokens are billed as, the name people see)
PAID = {"claude-haiku-5-5": ("anthropic", "anthropic_api", "Claude Haiku 5.5"), "claude-sonnet-5-5": ("anthropic", "anthropic_api", "Claude Sonnet 5.5"),
        "gpt-5-mini": ("openai", "openai_api", "GPT-5 mini"), "gpt-5": ("openai", "openai_api", "GPT-5")}

def paid_choices(org_id, engines=None):
    """The paid engines this organization's people may pick. All three must hold: the owner ticked the engine for it in Master, it is billed (status Active, so never a trial or a pause), and this
    server holds the provider's API key. The price is what the organization is charged for a million tokens (the price list with the owner's markup)."""
    import licensing
    lim = store.org_limits(org_id)
    if not lim or lim["status"] != "Active": return []
    allowed = set(licensing.assigned_models(org_id))
    if not allowed & set(PAID): return []
    if engines is None:
        try: engines = _get("/api/options", 3)["engines"]
        except Exception: return []
    have = {e.get("key") for e in engines if isinstance(e, dict) and e.get("available")}
    prices, up = store.pricing()["models"], 1 + store.get_settings()["report_markup_pct"] / 100
    return [{"key": key, "model": m, "label": label, "price_in": round(prices[m]["in"] * up, 4), "price_out": round(prices[m]["out"] * up, 4)}
            for m, (key, _, label) in PAID.items() if m in allowed and key in have and m in prices]

def paid_pick(org_id, key, model):
    """(billing label, engine object, service) for a customer's pick of a paid engine, or None when it is not one of theirs."""
    if not any(c["key"] == key and c["model"] == model for c in paid_choices(org_id)): return None
    service = PAID[model][1]
    return service, {"key": key, "model": model, "reader": "hermit", "consent_cloud": True}, service

def analyse(org_id, workplace, filename, data, days=None, timeout=1800):
    """Runs one chat through the engine and records numbers for the workplace. Returns the numbers. The chat text is never stored."""
    st = status()
    if not st["engine"]: raise RuntimeError("The engine is not reachable")
    if store.find_workplace(org_id, workplace) is None: raise ValueError("unknown workplace")
    key = KEYS[st["engine"]]
    up = _upload(filename, data)
    uid = up.get("upload_id") or up.get("id")
    tf = {"mode": "last_days", "days": days} if days else {"mode": "all"}
    jid = _post_json("/api/analyse", {"upload_id": uid, "timeframe": tf, "volume": {"mode": "all"}, "sensitivity": "balanced",
                                      "engine": _engine(key), "context": {"key": "general"}, "tracks": ["escalation"]})["job_id"]
    end = time.time() + timeout
    while True:
        j = _get(f"/api/jobs/{jid}", 10)
        if j["state"] == "done": break
        if j["state"] in ("failed", "error", "cancelled"): raise RuntimeError("Hermit could not read this chat")
        if time.time() > end: raise RuntimeError("Hermit took too long")
        time.sleep(2)
    nums, extra = numbers_from_result(jid, j["result"])
    record_numbers(org_id, workplace, st["engine"], nums, extra)
    return {**nums, **extra, "engine": st["engine"]}


# ---- Ollama must work: it is the reader that learns from the Teach answers. These check it, and on the machine the dashboard runs on, start it and pull its model.
def ollama_url(): return (os.environ.get("HERMIT_OLLAMA_URL") or os.environ.get("OLLAMA_URL") or "http://127.0.0.1:11434").rstrip("/")
def ollama_model(registry_first=True):
    """The model Hermit asks Ollama for, read on every call: the model the owner approved for product master and task hermit_reader (never a marks-task model),
    else HERMIT_OLLAMA_MODEL, else the default."""
    return (models_registry.active_model("master", "hermit_reader") if registry_first else None) or os.environ.get("HERMIT_OLLAMA_MODEL") or "qwen2.5:14b"

_logged = {}
def _log_once(msg, every=60):
    now = time.time()
    if now - _logged.get(msg[:40], 0) > every: _logged[msg[:40]] = now; print(msg, flush=True)

def ollama_status(timeout=3):
    """{reachable, model, model_ready, models, url, advice}: plain words for the owner on what to do when Ollama is not ready."""
    url, model = ollama_url(), ollama_model()
    try:
        with urllib.request.urlopen(url + "/api/tags", timeout=timeout) as r: names = [str(m.get("name", "")) for m in json.loads(r.read()).get("models", [])]
    except Exception as e:
        why = f"{type(e).__name__}: {e}"[:140]; _log_once("ollama check failed at " + url + ": " + why)
        host = urllib.parse.urlsplit(url).hostname or ""
        if host not in ("127.0.0.1", "localhost", "::1"):         # Ollama runs on another machine (the owner's Mac): starting it here would not help
            return {"reachable": False, "model": model, "model_ready": False, "models": [], "url": url,
                    "advice": f"Ollama at {host} does not answer. Check that the machine is awake, online and on the network, and that Ollama is running there."}
        if os.environ.get("CF_OLLAMA_HOST"):                        # linked to the Mac through the Cloudflare Tunnel (railway/start.sh)
            return {"reachable": False, "model": model, "model_ready": False, "models": [], "url": url, "advice": f"Linked to the Mac ({os.environ['CF_OLLAMA_HOST']}) but Ollama does not answer. Check that the Mac is awake and online, the Cloudflare tunnel is running there, and Ollama is open. (" + why + ")", "detail": why}
        if not shutil.which("ollama"):
            return {"reachable": False, "model": model, "model_ready": False, "models": [], "url": url, "advice": "Not connected. The Hermit engine runs on the owner's Mac (ollama serve) and is not linked to this server yet."}
        return {"reachable": False, "model": model, "model_ready": False, "models": [], "url": url, "advice": "Ollama does not answer. Press Reconnect to start it."}
    ready = any(n == model or n == model + ":latest" for n in names)
    return {"reachable": True, "model": model, "model_ready": ready, "models": names[:20], "url": url,
            "advice": f"Ready: {model}." if ready else f"Ollama runs but does not have {model}. Get it with: ollama pull {model}"}

_fix_lock = threading.Lock(); _fix_at = {"serve": 0.0, "pull": 0.0}

def ollama_fix(cooldown=120):
    """Best effort on this machine: start `ollama serve` when it is installed and silent, and pull the model when it is missing. Each step at most once per `cooldown` seconds.
    Returns the new status and `did`: what was started."""
    did = []; st = ollama_status(2); exe = shutil.which("ollama")
    if not exe: return {**st, "did": did}
    with _fix_lock:
        now = time.time()
        if not st["reachable"] and now - _fix_at["serve"] > cooldown:
            _fix_at["serve"] = now
            try: subprocess.Popen([exe, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True); did.append("started")
            except OSError: pass
            for _ in range(20):
                time.sleep(0.5)
                if ollama_status(1)["reachable"]: break
        st = ollama_status(2)
        if st["reachable"] and not st["model_ready"] and now - _fix_at["pull"] > cooldown:
            _fix_at["pull"] = now
            if models_registry.active_model(): return {**ollama_status(2), "did": did, "note": "The live model was made on the owner's Mac and cannot be pulled here."}
            did.append("pulling")
            threading.Thread(target=lambda: subprocess.run([exe, "pull", st["model"]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL), daemon=True).start()
    return {**ollama_status(2), "did": did}

def start_watchdog(interval=60):
    """Every minute: when Ollama is not ready, try to fix it. Off with HERMIT_OLLAMA_WATCHDOG=0 (for example when Ollama runs on another machine)."""
    if os.environ.get("HERMIT_OLLAMA_WATCHDOG", "1") == "0": return None
    def loop():
        while True:
            try:
                st = ollama_status(3)
                if not (st["reachable"] and st["model_ready"]): ollama_fix()
            except Exception: pass
            time.sleep(interval)
    t = threading.Thread(target=loop, daemon=True, name="ollama-watchdog"); t.start(); return t

# ---- The two AI readers at a glance for Felixa Master: Hermit engine (Ollama) and the Claude login (testing). Green means it works now.

# Testing logins on the machine Felixa Master runs on. Claude: paste a code. OpenAI (the Codex command): open a link and type the code shown here.
LOGINS = {
    "claude_login": {"label": "Claude login", "exe": "claude", "status": ["auth", "status"], "login": ["auth", "login", "--claudeai"], "paste": True, "switch": "HERMIT_CLAUDE_LOGIN", "home": "The Claude login runs on the owner's Mac, where Claude is installed."},
    "openai_login": {"label": "OpenAI login", "exe": "codex", "status": ["login", "status"], "login": ["login", "--device-auth"], "paste": False, "switch": None, "home": "The OpenAI login runs on a machine where the Codex command is installed."},
}
_procs = {}

def login_status(key, timeout=8):
    """{state, installed, logged_in, switched_on, advice}. 'on' (green) = the command is here, signed in, and switched on. Otherwise 'off' (orange) with the way back."""
    L = LOGINS[key]; exe = shutil.which(L["exe"]); label = L["label"]
    on = True if not L["switch"] else os.environ.get(L["switch"], "0") == "1"
    if not exe:
        return {"state": "off", "installed": False, "logged_in": False, "switched_on": on, "advice": f"The {L['exe'].capitalize()} command is not on this machine. {L['home']}"}
    logged = False
    try:
        r = subprocess.run([exe] + L["status"], capture_output=True, text=True, timeout=timeout)
        logged = bool(json.loads(r.stdout or "{}").get("loggedIn")) if key == "claude_login" else r.returncode == 0
    except Exception: logged = False
    ok = logged and on
    advice = f"{label} works." if ok else (f"{label} is signed out. Press Reconnect and sign in." if not logged else f"Signed in, but the {label} is switched off. Set {L['switch']}=1 and restart.")
    return {"state": "on" if ok else "off", "installed": True, "logged_in": logged, "switched_on": on, "advice": advice}

def login_reconnect(key, fresh=False):
    """Starts the sign-in command. Returns {started, url, code, paste, note}: the link to open, and (OpenAI) the code to type there.
    A sign-in that is still waiting is kept (the same link comes back), because a code only fits the link of its own attempt; `fresh` starts a new one."""
    L = LOGINS[key]; exe = shutil.which(L["exe"])
    if not exe: return {"started": False, "url": None, "code": None, "paste": L["paste"], "note": login_status(key)["advice"]}
    cur = _procs.get(key)
    if cur and cur["p"].poll() is None:
        if not fresh and time.time() - cur["t0"] < 480:
            return {"started": True, "url": cur["url"], "code": cur["code"], "paste": L["paste"], "kept": True, "note": "This sign-in is still waiting. Use the link above, or press New link."}
        cur["p"].kill()
    try:
        p = subprocess.Popen([exe] + L["login"], stdin=subprocess.PIPE if L["paste"] else subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    except Exception:
        return {"started": False, "url": None, "code": None, "paste": L["paste"], "note": f"Could not start the {L['label']} sign-in."}
    out = []; cur = _procs[key] = {"p": p, "out": out, "t0": time.time(), "url": None, "code": None}
    def read():
        try:
            for line in p.stdout: out.append(line)
        except Exception: pass
    threading.Thread(target=read, daemon=True).start()
    for _ in range(100):                                       # up to 10 seconds for the link (and the code)
        time.sleep(0.1)
        txt = re.sub(r"\x1b\[[0-9;]*m", "", "".join(out))
        m = re.search(r"https://\S+", txt); cur["url"] = m.group(0) if m else None
        c = re.search(r"\b[A-Z0-9]{4}-[A-Z0-9]{4,6}\b", txt); cur["code"] = c.group(0) if c else None
        if cur["url"] and (L["paste"] or cur["code"]): break
    tm = threading.Timer(900, lambda: p.poll() is None and p.kill()); tm.daemon = True; tm.start()
    return {"started": True, "url": cur["url"], "code": cur["code"], "paste": L["paste"],
            "note": "Sign in to Claude, then paste the code it shows." if L["paste"] else "Open the link and type the code. This page turns green when it is done."}

def _why(out):
    """The command's own reason for a refusal, from its last words (no link and no code in it)."""
    t = re.sub(r"\x1b\[[0-9;]*m", "", "".join(out)); t = re.sub(r"https://\S+", "", t)
    m = re.findall(r"(?:Couldn't|Could not|Failed|Error)[^\n]{0,200}", t)
    return m[-1].strip() if m else ""

def login_submit_code(key, code):
    """Claude only: gives the code from the browser to the waiting command. Returns the status after up to 25 seconds."""
    code = (code or "").strip(); cur = _procs.get(key); p = cur and cur["p"]
    if not LOGINS[key]["paste"]: return {"ok": False, "note": "This login needs no code here."}
    if not re.fullmatch(r"[\w\-#.~%]{6,400}", code): return {"ok": False, "note": "That does not look like the code. Copy all of it, including the part after #."}
    gone = {"ok": False, "note": "That sign-in ended. Press New link and use the new link and code."}
    if not p or p.poll() is not None: return gone
    try: p.stdin.write(code + "\n"); p.stdin.flush()
    except Exception: return gone
    for _ in range(50):
        time.sleep(0.5)
        if p.poll() is not None: break
    st = login_status(key)
    if st["logged_in"]: return {"ok": True, "state": st["state"], "note": "Connected."}
    why = _why(cur["out"])
    return {"ok": False, "note": (why + " " if why else "The code was not accepted. ") + "Press New link, open the new link, and paste the new code."}

def claude_login_status(timeout=6): return login_status("claude_login", timeout)
def claude_reconnect(): return login_reconnect("claude_login")
def claude_submit_code(code): return login_submit_code("claude_login", code)

_last = {}

def start_login_watch(interval=600):
    """Every 10 minutes: checks each testing login (which also uses it, so it stays fresh) and writes a line to the audit log when one drops out or comes back, so the owner can see it in Felixa Master. Off with HERMIT_LOGIN_WATCH=0."""
    if os.environ.get("HERMIT_LOGIN_WATCH", "1") == "0": return None
    def loop():
        while True:
            for k in LOGINS:
                try:
                    st = login_status(k)["state"]
                    if k in _last and _last[k] != st: store.audit("system", f"{k}.{'connected' if st == 'on' else 'signed_out'}")
                    _last[k] = st
                except Exception: pass
            time.sleep(interval)
    t = threading.Thread(target=loop, daemon=True, name="login-watch"); t.start(); return t

def engines_status():
    """Every AI Felixa Master can connect, in one list. To add another AI that has a sign-in command, add one line to LOGINS: the screen, the routes and the status checks pick it up by themselves."""
    o = ollama_status(2); ok = o["reachable"] and o["model_ready"]
    he = {"key": "hermit_engine", "kind": "engine", "state": "on" if ok else "off", "label": "Hermit engine", "model": o["model"], "advice": o["advice"], "installed": True}
    logins = [{"key": k, "kind": "login", "label": L["label"], "paste": L["paste"], **login_status(k)} for k, L in LOGINS.items()]
    out = {"list": [he] + logins, "hermit_engine": he}
    out.update({x["key"]: x for x in logins})
    return out
