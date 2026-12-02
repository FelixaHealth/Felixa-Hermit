"""The Hermit engine runs behind Felixa Hermit. A chat file goes to the engine; only the NUMBERS are kept, the text is dropped.
Readers, in order: Ollama (the Hermit engine's AI reader), then the Claude login ONLY when the owner switches it on (HERMIT_CLAUDE_LOGIN=1, for testing, made-up chats), then the word rules (backup).
HERMIT_READER=auto (default) | ollama | claude_login | rules forces one reader. The Claude login sends the chat text to Anthropic: the owner's switch is the consent, and it is never on by default."""
import json, os, re, shutil, subprocess, threading, time, urllib.parse, urllib.request, uuid
import store, models_registry

BASE = os.environ.get("HERMIT_ENGINE_URL", "http://127.0.0.1:8795").rstrip("/")
KEYS = {"hermit_engine": "ollama", "claude_login": "claude_cli", "word_rules": "rules"}      # Hermit's name of a reader -> the engine's key

def _claude_login_on(): return os.environ.get("HERMIT_CLAUDE_LOGIN", "0") == "1"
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

def status():
    """{connected, engine}: engine is 'hermit_engine' (Ollama), 'claude_login' (testing, switched on by the owner), 'word_rules' or None."""
    try:
        engines = {e["key"]: e for e in _get("/api/options", 3)["engines"]}
    except Exception:
        return {"connected": False, "engine": None}
    have = {"hermit_engine": bool(engines.get("ollama", {}).get("available")),
            "claude_login": _claude_login_on() and bool(engines.get("claude_cli", {}).get("available")),
            "word_rules": bool(engines.get("rules", {}).get("available"))}
    want = {"ollama": "hermit_engine", "claude_login": "claude_login", "rules": "word_rules"}.get(_forced())
    if want:                                                   # forced reader: it is used or nothing is (no silent fallback)
        return {"connected": True, "engine": want if have[want] else None}
    for k in ("hermit_engine", "claude_login", "word_rules"):
        if have[k]: return {"connected": True, "engine": k}
    return {"connected": True, "engine": None}

def _engine(key):
    """The engine object for /api/analyse. The AI readers (Ollama, Claude login) read with the Hermit AI reader (engine.reader = hermit: every message, three layers).
    The Claude login needs the engine's consent tick: it is sent only because the owner switched the login on. HERMIT_OLLAMA_MODEL picks the Ollama model (else the engine's default)."""
    if key == "rules": return {"key": "rules"}
    e = {"key": key, "reader": "hermit"}
    if key == "claude_cli": e["consent_cloud"] = True
    else:
        m = ollama_model(registry_first=True)             # the live fine-tuned model when the Mac reported one, else the owner's setting, else the engine's default
        if m and (models_registry.active_model() or os.environ.get("HERMIT_OLLAMA_MODEL")): e["model"] = m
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

def record_numbers(org_id, workplace, engine_label, nums, extra):
    store.record_stats(org_id, workplace, nums["chats"], nums["low"], nums["medium"], nums["high"], nums["held"], nums["people"], **extra)
    store.record_usage(org_id, workplace, engine_label, nums["chats"], 0, 0)
    try: store.touch_fleet(org_id, workplace, os.environ.get("HERMIT_VERSION", ""), os.environ.get("HERMIT_ENGINE_VERSION", ""), engine_label)
    except Exception: pass                                           # a missing version note never fails a chat that was already read

def reader_for_app():
    """(label, engine object) the gateway puts into every analysis a customer starts: the reader the owner chose (Ollama, else word rules), never the customer's own pick. (None, None) when no reader is available."""
    st = status()
    if st["engine"] == "claude_login": st = {"engine": "word_rules"}        # the Claude login is for the owner's tests only: customers' chats never go to Anthropic
    if not st["engine"]: return None, None
    return st["engine"], _engine(KEYS[st["engine"]])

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
        if j["state"] in ("failed", "error", "cancelled"): raise RuntimeError("The engine could not read this chat")
        if time.time() > end: raise RuntimeError("The engine took too long")
        time.sleep(2)
    nums, extra = numbers_from_result(jid, j["result"])
    record_numbers(org_id, workplace, st["engine"], nums, extra)
    return {**nums, **extra, "engine": st["engine"]}


# ---- Ollama must work: it is the reader that learns from the Teach answers. These check it, and on the machine the dashboard runs on, start it and pull its model.
def ollama_url(): return (os.environ.get("HERMIT_OLLAMA_URL") or os.environ.get("OLLAMA_URL") or "http://127.0.0.1:11434").rstrip("/")
def ollama_model(registry_first=True):
    """The model Hermit asks Ollama for, read on every call: the live model the Mac reported (it passed its gate), else HERMIT_OLLAMA_MODEL, else the default."""
    return (models_registry.active_model() if registry_first else None) or os.environ.get("HERMIT_OLLAMA_MODEL") or "qwen2.5:14b"

def ollama_status(timeout=3):
    """{reachable, model, model_ready, models, url, advice}: plain words for the owner on what to do when Ollama is not ready."""
    url, model = ollama_url(), ollama_model()
    try:
        with urllib.request.urlopen(url + "/api/tags", timeout=timeout) as r: names = [str(m.get("name", "")) for m in json.loads(r.read()).get("models", [])]
    except Exception:
        host = urllib.parse.urlsplit(url).hostname or ""
        if host not in ("127.0.0.1", "localhost", "::1"):         # Ollama runs on another machine (the owner's Mac): starting it here would not help
            return {"reachable": False, "model": model, "model_ready": False, "models": [], "url": url,
                    "advice": f"Ollama at {host} does not answer. Check that the machine is awake, online and on the same private network (Tailscale), and that Ollama is running there."}
        how = " Fix Ollama can start it on this machine." if shutil.which("ollama") else " It is not installed on this machine: install it from ollama.com."
        return {"reachable": False, "model": model, "model_ready": False, "models": [], "url": url, "advice": "Ollama does not answer. Start it with: ollama serve." + how}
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

# ---- The two AI readers at a glance for Hermit Master: Hermit engine (Ollama) and the Claude login (testing). Green means it works now.

def claude_login_status(timeout=6):
    """{state, installed, logged_in, switched_on, advice}. state: 'on' (green: the command is here, signed in, and the owner switched the login on), 'off' (orange: reconnect or switch on)."""
    exe = shutil.which("claude")
    if not exe:
        return {"state": "off", "installed": False, "logged_in": False, "switched_on": _claude_login_on(),
                "advice": "The Claude command is not on this machine. The Claude login runs on the owner's Mac, where Claude is installed. Use Hermit Master there."}
    logged = False
    try:
        r = subprocess.run([exe, "auth", "status"], capture_output=True, text=True, timeout=timeout)
        logged = bool(json.loads(r.stdout or "{}").get("loggedIn"))
    except Exception: logged = False
    on = _claude_login_on()
    ok = logged and on
    advice = "Claude login works." if ok else ("Claude is signed out. Press Reconnect Claude and sign in." if not logged else "Signed in, but the Claude login is switched off. Set HERMIT_CLAUDE_LOGIN=1 and restart.")
    return {"state": "on" if ok else "off", "installed": True, "logged_in": logged, "switched_on": on, "advice": advice}

_login = {"proc": None}

def claude_reconnect():
    """Starts `claude auth login` on this machine. It prints a sign-in link; after the owner signs in, Claude shows a code that goes to claude_submit_code. Returns {started, url, note}."""
    exe = shutil.which("claude")
    if not exe: return {"started": False, "url": None, "note": claude_login_status()["advice"]}
    old = _login["proc"]
    if old and old.poll() is None: old.kill()
    try:
        p = subprocess.Popen([exe, "auth", "login", "--claudeai"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    except Exception:
        return {"started": False, "url": None, "note": "Could not start the Claude sign-in."}
    _login["proc"] = p
    out = []
    def read():
        try:
            for line in p.stdout: out.append(line)
        except Exception: pass
    threading.Thread(target=read, daemon=True).start()
    url = None
    for _ in range(80):                                        # up to 8 seconds for the sign-in link
        time.sleep(0.1)
        m = re.search(r"https://\S+", "".join(out))
        if m: url = m.group(0); break
    tm = threading.Timer(600, lambda: p.poll() is None and p.kill()); tm.daemon = True; tm.start()      # a sign-in nobody finishes is stopped after 10 minutes
    return {"started": True, "url": url, "note": "Sign in to Claude, then paste the code it shows."}

def claude_submit_code(code):
    """Gives Claude the code from the browser. Returns the login status after up to 25 seconds."""
    code = (code or "").strip()
    p = _login["proc"]
    if not re.fullmatch(r"[\w\-#.~%]{6,400}", code): return {"ok": False, "note": "That does not look like the code. Copy all of it."}
    if not p or p.poll() is not None: return {"ok": False, "note": "The sign-in ended. Press Reconnect Claude to start again."}
    try: p.stdin.write(code + "\n"); p.stdin.flush()
    except Exception: return {"ok": False, "note": "The sign-in ended. Press Reconnect Claude to start again."}
    for _ in range(50):
        time.sleep(0.5)
        if p.poll() is not None: break
    st = claude_login_status()
    return {"ok": st["logged_in"], "state": st["state"], "note": "Claude is connected." if st["logged_in"] else "Claude did not accept the code. Press Reconnect Claude and try again."}

def engines_status():
    o = ollama_status(2); ok = o["reachable"] and o["model_ready"]
    return {"hermit_engine": {"state": "on" if ok else "off", "label": "Hermit engine", "model": o["model"], "advice": o["advice"], "can_fix": o["reachable"] or bool(shutil.which("ollama"))},
            "claude_login": {**claude_login_status(), "label": "Claude login"}}
