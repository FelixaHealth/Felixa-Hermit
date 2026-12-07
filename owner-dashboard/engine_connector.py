"""The Hermit engine runs behind Felixa Hermit. A chat file goes to the engine; only the NUMBERS are kept, the text is dropped.
Readers, in order: Ollama (the Hermit engine's AI reader), then the Claude login ONLY when the owner switches it on (HERMIT_CLAUDE_LOGIN=1, for testing, made-up chats), then the OpenAI login (Codex, signed in with ChatGPT) ONLY when the owner switches it on (HERMIT_CODEX_LOGIN=1, same rules), then the word rules (backup).
HERMIT_READER=auto (default) | ollama | claude_login | codex_login | rules forces one reader. The Claude login sends the chat text to Anthropic and the OpenAI login to OpenAI: the owner's switch is the consent, and neither is on by default."""
import json, os, time, urllib.request, uuid
import store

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
    elif os.environ.get("HERMIT_OLLAMA_MODEL"): e["model"] = os.environ["HERMIT_OLLAMA_MODEL"]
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
    r = j["result"]; s = r["summary"]
    lv = {x["level"]: x["count"] for x in r["levels"]}
    extra = _extra(jid, r)
    nums = {"chats": s["messages_in_scope"], "low": lv.get(1, 0) + lv.get(2, 0), "medium": lv.get(3, 0), "high": lv.get(4, 0) + lv.get(5, 0),
            "held": s["messages_handoff"], "people": len(s["participants"])}
    store.record_stats(org_id, workplace, nums["chats"], nums["low"], nums["medium"], nums["high"], nums["held"], nums["people"], **extra)
    store.record_usage(org_id, workplace, st["engine"], nums["chats"], 0, 0)
    return {**nums, **extra, "engine": st["engine"]}
