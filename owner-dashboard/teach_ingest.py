"""Adds real chats to the Teach queue: any file the engine's file reader takes, masked, cut into windows, read by two readers, compared.

  1. The file goes to the engine (/api/upload). It reads every kind of file it supports (WhatsApp, Slack, Teams, Discord, Telegram, Instagram and Messenger JSON, CSV, SMS backups, PDF, Word, Excel,
     web pages, mail, archives, message databases ...). The messages come back from /api/uploads/{id}/messages and the upload is forgotten at once.
  2. People are masked as P1, P2 ... and the names written inside a message are replaced too: the names of the senders and the owner's roster (namepseudo.py, teach_store.mask_who).
     It is rule-based and can miss a name. The job reports counts only: names replaced, and capitalised words that look like names and are still there.
  3. A long chat is cut into windows of at most 60 messages, and at every pause of 3 hours or more. A window needs at least 4 messages.
  4. Each window is read by reader A (Ollama when the engine has it, else the word rules) and reader B (Claude through the login when the owner allows it, else the word rules).
  5. The queue keeps every window where the two readers differ (or one breaks the T, I, E order) plus a fixed 10% of the rest. Only those are stored.
The original file is never stored. Only masked windows that enter the queue are."""
from __future__ import annotations
import hashlib, json, re, threading, time, urllib.request
import engine_connector as EC
import teach_reading as R
import teach_store as T

MAX_WINDOW = 60
MIN_WINDOW = 4
GAP_SECONDS = 3 * 3600
LINE_CAP = 600


class Cancelled(Exception):
    pass


def _forget(uid: str) -> None:
    try:
        urllib.request.urlopen(urllib.request.Request(EC.BASE + f"/api/uploads/{uid}", method="DELETE"), timeout=10).read()
    except Exception:
        pass


def read_file(name: str, data: bytes) -> dict:
    """The engine's file reader. Returns {"format", "messages": [{n, who, text, at}]}. The upload is forgotten before this returns."""
    up = EC._upload(name, data)
    uid = up.get("upload_id") or up.get("id")
    try:
        d = EC._get(f"/api/uploads/{uid}/messages", 60)
    finally:
        _forget(uid)
    return {"format": d.get("format", ""), "messages": d.get("messages") or []}


def _secs(at):
    if not at:
        return None
    try:
        import datetime as dt
        return dt.datetime.fromisoformat(str(at).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def windows(messages: list[dict]) -> list[list[dict]]:
    """Cut at pauses of 3 hours or more, then into pieces of at most 60 messages. Pieces under 4 messages are dropped."""
    parts: list[list[dict]] = []
    cur: list[dict] = []
    prev = None
    for m in messages:
        t = _secs(m.get("at"))
        if cur and ((prev is not None and t is not None and t - prev >= GAP_SECONDS) or len(cur) >= MAX_WINDOW):
            parts.append(cur); cur = []
        cur.append(m)
        if t is not None:
            prev = t
    if cur:
        parts.append(cur)
    return [p for p in parts if len(p) >= MIN_WINDOW]


def window_text(win: list[dict]) -> bytes:
    """One line per message, `date time | who: text`, the shape the engine reads. Real times when the file had them, else a minute apart."""
    import datetime as dt
    t0 = 1794000000
    out = []
    for i, m in enumerate(win):
        s = _secs(m.get("at"))
        ts = dt.datetime.fromtimestamp(s if s is not None else t0 + 60 * i, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        text = re.sub(r"\s+", " ", str(m.get("text", ""))).strip()[:LINE_CAP] or "."
        out.append(f"{ts} | {m['who']}: {text}")
    return "\n".join(out).encode()


def read_window(win: list[dict], engine_key: str, timeout: int = 900, should_stop=None) -> dict:
    """Marks of one window from one reader (the engine's key: rules, ollama or claude_cli)."""
    up = EC._upload("window.txt", window_text(win))
    uid = up.get("upload_id") or up.get("id")
    try:
        jid = EC._post_json("/api/analyse", {"upload_id": uid, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced",
                                              "engine": EC._engine(engine_key), "context": {"key": "general"}, "tracks": ["escalation"]})["job_id"]
        end = time.time() + timeout
        while True:
            if should_stop and should_stop():
                raise Cancelled()
            j = EC._get(f"/api/jobs/{jid}", 10)
            if j["state"] == "done":
                break
            if j["state"] in ("failed", "error", "cancelled"):
                raise RuntimeError("Hermit could not read a window")
            if time.time() > end:
                raise RuntimeError("Hermit took too long")
            time.sleep(1)
        res = j["result"]
        if not res.get("fem"):
            res = {**res, **EC._post_json(f"/api/jobs/{jid}/tracks", {"tracks": ["escalation"]}, timeout=600)}
        stages = [0] * len(win)
        for exr in ((res.get("fem") or {}).get("exchange_results") or []):
            for bm in (exr.get("loud") or {}).get("by_message") or []:
                i = int(bm["n"]) - 1
                if 0 <= i < len(win):
                    stages[i] = int(bm["stage"])
        return {"marks": R.marks_from_result(res, len(win)), "stages": [min(4, max(0, s)) for s in stages]}
    finally:
        _forget(uid)


NO_READER = "No reader is available right now. Try again later."      # what a person sees; nothing here names a reader (docs/REQUEST_OPTIONS_API.md rule 1)


def choose_readers(use_claude: bool) -> tuple[str, str]:
    """(engine key of reader A, of reader B). Ollama and Claude only when the engine has them; the word rules stand in otherwise. Two word-rule readers teach nothing, so that is an error."""
    engines = {e["key"]: e for e in EC._get("/api/options", 5)["engines"]}
    ok = lambda k: bool(engines.get(k, {}).get("available"))
    a = "ollama" if ok("ollama") else "rules"
    b = "claude_cli" if (use_claude and ok("claude_cli")) else "rules"
    if a == "rules" and b == "rules":
        raise RuntimeError(NO_READER)
    return a, b


NAME = {"ollama": "ollama", "claude_cli": "claude", "rules": "rules"}


def window_id(win: list[dict], prefix: str = "w") -> str:
    """A stable id from the masked content of one window: the same chat sent twice (from a file or from the app) gives the same ids, so the store refuses the second copy,
    and held_out (decided by the id) never changes for a window."""
    raw = json.dumps([[m["who"], m["text"]] for m in win], ensure_ascii=False, separators=(",", ":"))
    return prefix + hashlib.sha256(raw.encode()).hexdigest()[:24]


def run(job: dict, name: str, data: bytes, use_claude: bool, agree_share: float = 0.10, id_prefix: str = "w") -> None:
    """The import of a file: the engine's file reader, then process(). Raises Cancelled when job["cancel"] is set."""
    job.update(state="reading", step="file")
    f = read_file(name, data)
    job["format"] = f["format"]
    process(job, f["messages"], use_claude, agree_share, id_prefix=id_prefix)


def process(job: dict, msgs: list[dict], use_claude: bool, agree_share: float = 0.10, id_prefix: str = "w", on_item=None, sink=None) -> None:
    """Masks the messages ([{who, text, at}]), cuts windows, reads each with two readers, queues, and fills `job` (state, counts) as it goes.
    Used by the file import, by 'Add to Teach queue' in the Hermit app and by contributed chats (contribute.py, id_prefix "app-", which puts the windows in pool real:app).
    on_item(item_id), when given, is called for every window that is in the queue after this chat (new or already there), right after it is stored.
    sink(item), when given, is called for every window the queue would keep, with the item as a dict (id, source, messages, a, b, reader_a, reader_b, pattern, stages, suggestions), INSTEAD of storing it:
    nothing is read from or written to the local queue (the pull worker uses this on a computer that has the readers but not the queue; the master stores the items). on_item is not used with a sink."""
    job.update(state="reading", step="file")
    if not msgs:
        raise RuntimeError("The file has no messages in it.")
    msgs = [dict(m) for m in msgs]
    job["messages"] = len(msgs)
    masked, names = T.mask_who_report([{"who": m["who"], "text": m["text"], "t": (m.get("at") or "")[11:16]} for m in msgs])
    job.update(names)
    for m, k in zip(msgs, masked):
        m["who"], m["text"], m["t"] = k["who"], k["text"], k["t"]
    wins = windows(msgs)
    if not wins:
        raise RuntimeError(f"No chat in the file has {MIN_WINDOW} messages or more.")
    ids = [window_id(w, id_prefix) for w in wins]
    if sink is None and all(T.get_item(i) for i in ids):             # nothing new: say so before any reader runs
        for i in ids:
            if on_item:
                on_item(i)
        job.update(windows=len(wins), added=0, differ=0, agreed_in_sample=0, skipped=0, held_out=0, duplicates=len(wins), already_in_queue=True, state="done", step="done")
        return
    ka, kb = choose_readers(use_claude)
    job.update(windows=len(wins), reader_a=NAME[ka], reader_b=NAME[kb], a_done=0, b_done=0, step="reading")
    items = []
    for i, win in enumerate(wins):
        if job.get("cancel"):
            raise Cancelled()
        stop = lambda: job.get("cancel")
        ra = read_window(win, ka, should_stop=stop); job["a_done"] = i + 1
        if job.get("cancel"):
            raise Cancelled()
        rb = read_window(win, kb, should_stop=stop); job["b_done"] = i + 1
        items.append({"id": ids[i], "a": ra["marks"], "b": rb["marks"], "stages": rb["stages"] if kb != "rules" else ra["stages"], "win": win})
    job["step"] = "queue"
    picked = R.pick_queue(items, agree_share)
    differ = sum(1 for i in picked if R.diffs(i["a"], i["b"]) or not R.in_order(i["a"]) or not R.in_order(i["b"]))
    added = held = 0
    for it in picked:
        if sink is not None:
            sink({"id": it["id"], "source": "real", "messages": [{"who": m["who"], "text": m["text"], "t": m.get("t", "")} for m in it["win"]], "a": it["a"], "b": it["b"],
                  "reader_a": NAME[ka], "reader_b": NAME[kb], "pattern": None, "stages": it["stages"], "suggestions": None})
            added += 1
            held += R.held_out(it["id"])
            continue
        ok = T.add_item(it["id"], "real", [{"who": m["who"], "text": m["text"], "t": m.get("t", "")} for m in it["win"]], it["a"], it["b"],
                        NAME[ka], NAME[kb], consent=True, stages=it["stages"])
        added += ok
        held += ok and R.held_out(it["id"])
        if on_item:
            on_item(it["id"])
    job.update(state="done", step="done", added=added, differ=differ, agreed_in_sample=len(picked) - differ, skipped=len(items) - len(picked), held_out=held, duplicates=len(picked) - added, already_in_queue=False)


# ---- Claude login as reader B (docs/TEACH_CLAUDE_API.md): the app reads each masked window with the owner's own Claude login and sends the reading back.
# Reader A (Ollama) still runs here. Nothing in `process` is used or changed: this is a second way in that ends in the same items.
MAX_APP_WINDOWS = 200            # windows of one chat for this route
MAX_RESULT_BYTES = 200 * 1024    # one window's reading from the app
CLAUDE_WAIT = 30 * 60            # seconds the Master waits for the app's readings, from the moment the windows were handed over
APP_STATE: dict = {}             # job id -> private state (windows, reader A's marks, the app's readings). Never part of the job answer.


class NoReader(RuntimeError):
    """Reader A (Ollama) is not available."""


def prepare_app_read(msgs: list[dict]) -> dict:
    """Masks and cuts a chat the way `process` does and says which windows are new. Raises ValueError (no window, too long) or NoReader. Reads nothing yet."""
    msgs = [dict(m) for m in msgs]
    masked, names = T.mask_who_report([{"who": m["who"], "text": m["text"], "t": (m.get("at") or "")[11:16]} for m in msgs])
    for m, k in zip(msgs, masked):
        m["who"], m["text"], m["t"] = k["who"], k["text"], k["t"]
    wins = windows(msgs)
    if not wins:
        raise ValueError(f"No chat in the file has {MIN_WINDOW} messages or more.")
    if len(wins) > MAX_APP_WINDOWS:
        raise ValueError(f"This chat has {len(wins)} windows. Send {MAX_APP_WINDOWS} or fewer: cut the chat in the app and send a part.")
    ids = [window_id(w) for w in wins]
    new = [i for i, x in enumerate(ids) if not T.get_item(x)]
    st = {"n_msgs": len(msgs), "names": names, "wins": wins, "ids": ids, "new": new, "dups": len(wins) - len(new), "a": {}, "results": None,
          "evt": threading.Event(), "go": threading.Event(), "lock": threading.Lock(), "t0": time.time()}
    if new:                                                            # only a chat with something new needs a reader
        try:
            ka, _ = choose_readers(False)
        except RuntimeError:
            raise NoReader(NO_READER)
        if ka != "ollama":
            raise NoReader(NO_READER)
    return st


def _int(v, lo: int, hi: int) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
        raise ValueError("a reading from the app is not in the expected shape")
    return v


def _flag(m: dict, k: str, default: bool) -> bool:
    v = m.get(k)
    if v is None:
        return default
    if not isinstance(v, bool):
        raise ValueError("a reading from the app is not in the expected shape")
    return v


def reading_from_app(res, n: int) -> dict:
    """Marks and stages (as `read_window` returns them) from the engine-shaped reading the app made of a window of n messages.
    Only fem.exchange_results[].loud.by_message[{n, stage}] and safety.tem.matches[{n, stage, hr, counted, game_banter}] are read; the rest is ignored. Raises ValueError."""
    if not isinstance(res, dict) or len(json.dumps(res, default=str)) > MAX_RESULT_BYTES:
        raise ValueError("a reading from the app is missing or too large")
    exrs = ((res.get("fem") or {}).get("exchange_results") if isinstance(res.get("fem") or {}, dict) else None) or []
    tem = (((res.get("safety") or {}).get("tem") or {}) if isinstance(res.get("safety") or {}, dict) else {})
    matches = (tem.get("matches") if isinstance(tem, dict) else None) or []
    if not isinstance(exrs, list) or not isinstance(matches, list) or len(exrs) > 200 or len(matches) > 4 * n + 20:
        raise ValueError("a reading from the app is not in the expected shape")
    clean_ex = []
    for exr in exrs:
        loud = exr.get("loud") if isinstance(exr, dict) else None
        bms = (loud.get("by_message") if isinstance(loud, dict) else None) or []
        if not isinstance(bms, list) or len(bms) > n:
            raise ValueError("a reading from the app is not in the expected shape")
        clean_ex.append({"loud": {"by_message": [{"n": _int(bm.get("n") if isinstance(bm, dict) else None, 1, n), "stage": _int(bm.get("stage"), 0, 4)} for bm in bms]}})
    clean_m = []
    for m in matches:
        if not isinstance(m, dict):
            raise ValueError("a reading from the app is not in the expected shape")
        clean_m.append({"n": _int(m.get("n"), 1, n), "stage": _int(m.get("stage", 0), 0, 5), "hr": _flag(m, "hr", False), "counted": _flag(m, "counted", True),
                        "game_banter": _flag(m, "game_banter", False)})
    clean = {"fem": {"exchange_results": clean_ex}, "safety": {"tem": {"matches": clean_m}}}
    stages = [0] * n
    for exr in clean_ex:
        for bm in exr["loud"]["by_message"]:
            stages[bm["n"] - 1] = bm["stage"]
    return {"marks": R.marks_from_result(clean, n), "stages": [min(4, max(0, s)) for s in stages]}


def app_job_fields(st: dict) -> dict:
    """The job's fields as soon as the windows have been handed to the app."""
    return {"state": "reading", "step": "waiting_claude", "messages": st["n_msgs"], "windows": len(st["wins"]), "reader_a": "ollama", "reader_b": "claude", "a_done": 0, "b_done": 0,
            "duplicates": st["dups"], "skipped_unread": 0, "already_in_queue": False, **st["names"]}


def app_read_worker(job: dict, st: dict, agree_share: float = 0.10) -> None:
    """Runs in the background: reader A reads every new window; then the readings of the app (reader B, Claude) are used, the queue is picked and stored.
    Waits for the app at most CLAUDE_WAIT seconds from the moment the windows were handed over."""
    wins, ids = st["wins"], st["ids"]
    st["go"].wait(10)                                                  # the route fills in the job's first fields (app_job_fields) and then lets the worker start
    stop = lambda: job.get("cancel")
    deadline = st["t0"] + CLAUDE_WAIT

    def timed_out() -> bool:
        if not st["evt"].is_set() and time.time() > deadline:
            job.update(state="cancelled", error="The reading did not finish in time.")
            return True
        return False
    try:
        for k, i in enumerate(st["new"]):
            if job.get("cancel"):
                raise Cancelled()
            if timed_out():
                return
            st["a"][i] = read_window(wins[i], "ollama", should_stop=stop)
            job["a_done"] = k + 1
        while not st["evt"].wait(0.2):
            if job.get("cancel"):
                raise Cancelled()
            if timed_out():
                return
        job["step"] = "queue"
        res = st["results"] or {}
        items = [{"id": ids[i], "a": st["a"][i]["marks"], "b": res[ids[i]]["marks"], "stages": res[ids[i]]["stages"], "win": wins[i]} for i in st["new"] if ids[i] in res]
        unread = len(st["new"]) - len(items)
        picked = R.pick_queue(items, agree_share)
        differ = sum(1 for x in picked if R.diffs(x["a"], x["b"]) or not R.in_order(x["a"]) or not R.in_order(x["b"]))
        added = held = 0
        for it in picked:
            ok = T.add_item(it["id"], "real", [{"who": m["who"], "text": m["text"], "t": m.get("t", "")} for m in it["win"]], it["a"], it["b"], "ollama", "claude", consent=True, stages=it["stages"])
            added += ok
            held += ok and R.held_out(it["id"])
        job.update(state="done", step="done", added=added, differ=differ, agreed_in_sample=len(picked) - differ, skipped=len(items) - len(picked), held_out=held,
                   duplicates=st["dups"] + len(picked) - added, skipped_unread=unread)
    finally:
        st["wins"], st["a"], st["results"] = [], {}, None                  # nothing of the chat stays in memory
