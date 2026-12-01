"""Routes of the Teach page. Teachers and the owner may teach; only the owner invites teachers, loads items and exports.
Signed-in checks and the same-origin check for browsers happen in server.py before these run."""
from __future__ import annotations
import hmac, json, re, threading, logging
from urllib.parse import parse_qs, urlsplit
import auth, config, store
import teach_dash as D
import teach_patterns as P
import teach_reading as R
import teach_store as T
import teach_ingest as I

log = logging.getLogger("hermit")
MAX_UPLOAD = 25 * 1024 * 1024
_JOBS: dict = {}
_JOBS_LOCK = threading.Lock()

MAX_ITEMS_BODY = 6 * 1024 * 1024
EMAIL = re.compile(r"[^@\s]{1,64}@[^@\s]{1,200}")


def can_teach(who) -> bool:
    return bool(who) and (who[1] or T.is_teacher(who[0]))


def _public(item: dict, owner: bool) -> dict:
    out = {k: item[k] for k in ("id", "source", "messages", "a", "b", "reader_a", "reader_b", "pattern", "blocks", "stages", "answered", "lang")}
    out["left_by_other"] = bool(item.get("left_by_other")); out["skipped_by_me"] = bool(item.get("skipped_by_me"))
    out["suggestions"] = item.get("suggestions") or []          # what a reader said about the pattern (never the owner's known answer: gold stays on the server)
    out["my_pattern"] = item.get("my_pattern")
    if owner:
        out["held_out"] = item["held_out"]
        out["is_gold"] = bool(item.get("gold"))                  # the owner sees that a chat is a known-answer chat; raters never do
    return out


def me(who) -> dict:
    return {"email": who[0], "rater_id": T.rater_id(who[0]) if can_teach(who) else None, "owner": who[1], "teacher": can_teach(who),
            "progress": T.progress(who[0]) if can_teach(who) else None}


def get(h, p: str, who):
    """Returns True when the path was handled."""
    owner = who[1]
    if p == "/api/teach/me":
        h._json(200, me(who)); return True
    if not can_teach(who):
        h._err(404, "Not found"); return True
    if p == "/api/teach/next":
        q = T.queue_for(who[0], 1)
        h._json(200, {"item": _public(q[0], owner) if q else None, "progress": T.progress(who[0])}); return True
    if p == "/api/teach/list":
        h._json(200, {"items": T.list_for(who[0]), "progress": T.progress(who[0])}); return True
    if p == "/api/teach/patterns":
        h._json(200, {"patterns": P.LIBRARY}); return True
    m = re.fullmatch(r"/api/teach/item/([A-Za-z0-9_.-]{1,64})", p)
    if m:
        it = T.item_for(who[0], m.group(1))
        if not it:
            h._err(404, "Not found"); return True
        h._json(200, {"item": _public(it, owner), "progress": T.progress(who[0])}); return True
    if not owner:
        h._err(404, "Not found"); return True
    if p in ("/api/teach/teachers", "/api/teach/raters"):
        h._json(200, {"teachers": T.teachers(), "raters": T.rater_table(), "owner_rater_id": T.rater_id(who[0])}); return True
    if p == "/api/teach/stats":
        h._json(200, stats()); return True
    if p == "/api/teach/dashboard":
        h._json(200, {**D.dashboard(), "models": D.models()}); return True
    if p == "/api/teach/models":
        h._json(200, D.models()); return True
    m = re.fullmatch(r"/api/teach/upload/([A-Za-z0-9_-]{6,40})", p)
    if m:
        j = _JOBS.get(m.group(1))
        if not j:
            h._err(404, "Not found"); return True
        h._json(200, {k: v for k, v in j.items() if k not in ("cancel",)}); return True
    m = re.fullmatch(r"/api/teach/export/(train|heldout)", p)
    if m:
        rows = T.export_rows(m.group(1) == "heldout")
        store.audit(who[0], "teach.export." + m.group(1), None, str(len(rows)))
        body = ("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + ("\n" if rows else "")).encode()
        h._send(200, body, "application/x-ndjson", headers=[("Content-Disposition", f'attachment; filename="teach_{m.group(1)}.jsonl"')]); return True
    return False


def stats() -> dict:
    with T.db() as c:
        items = c.execute("SELECT COUNT(*), SUM(source='sample'), SUM(source='real'), SUM(held_out), SUM(blocks!='[]') FROM items").fetchone()
        by = [dict(r) for r in c.execute("SELECT teacher, COUNT(*) answers, COUNT(DISTINCT item_id) items FROM answers GROUP BY teacher ORDER BY teacher")]
        ch = {r["choice"]: r["n"] for r in c.execute("SELECT choice, COUNT(*) n FROM answers GROUP BY choice")}
        left = c.execute("SELECT COUNT(DISTINCT item_id) FROM skips").fetchone()[0]
        langs = {row[0]: row[1] for row in c.execute("SELECT lang, COUNT(*) FROM items GROUP BY lang")}
    rid = T.rid_map()
    for row in by:
        row["rater_id"] = rid.get(row["teacher"])
    total = sum(ch.values()) or 1
    return {"items": items[0] or 0, "sample": items[1] or 0, "real": items[2] or 0, "held_out": items[3] or 0, "disagreements": items[4] or 0,
            "left_for_others": left, "english_only": T.english_only(), "english": langs.get("en", 0), "other_languages": sum(v for k, v in langs.items() if k != "en"), "teachers": by, "choices": ch, "share": {k: round(v / total, 3) for k, v in ch.items()}}


def post(h, p: str, who):
    owner = who[1]
    if p in ("/api/teach/answer", "/api/teach/undo", "/api/teach/skip", "/api/teach/unskip"):
        if not can_teach(who):
            h._err(404, "Not found"); return True
        b = h._body()
        item, block = str(b.get("item", "")), str(b.get("block", ""))
        try:
            if p.endswith("unskip"):
                T.unskip_item(item, who[0])
            elif p.endswith("skip"):
                T.skip_item(item, who[0])
            elif p.endswith("undo"):
                T.undo_answer(item, block, who[0])
            else:
                T.save_answer(item, block, who[0], str(b.get("choice", "")), b.get("own"), int(b.get("ms") or 0))
        except LookupError:
            h._err(404, "Not found"); return True
        except (ValueError, TypeError) as e:
            h._err(400, str(e) if isinstance(e, ValueError) else "Bad request"); return True
        h._json(200, {"ok": True, "progress": T.progress(who[0])}); return True
    if p in ("/api/teach/pattern", "/api/teach/pattern/undo"):
        if not can_teach(who):
            h._err(404, "Not found"); return True
        b = h._body(); item = str(b.get("item", ""))
        try:
            if p.endswith("undo"):
                T.undo_pattern(item, who[0])
            else:
                T.save_pattern(item, who[0], b.get("patterns"), int(b.get("ms") or 0))
        except LookupError:
            h._err(404, "Not found"); return True
        except (ValueError, TypeError) as e:
            h._err(400, str(e) if isinstance(e, ValueError) else "Bad request"); return True
        h._json(200, {"ok": True, "progress": T.progress(who[0])}); return True
    if not owner:
        h._err(404, "Not found"); return True
    if p == "/api/teach/gold":                  # the owner marks a chat as a known-answer chat (gold) or clears it: {item, gold} with gold null to clear, or {item, mine: true} to use their own answers
        b = h._body()
        try:
            T.set_gold(str(b.get("item", "")), T.gold_from_answers(str(b.get("item", "")), who[0]) if b.get("mine") else b.get("gold"))
        except LookupError:
            h._err(404, "Not found"); return True
        except (ValueError, TypeError) as e:
            h._err(400, str(e) if isinstance(e, ValueError) else "Bad request"); return True
        store.audit(who[0], "teach.gold", None, "set" if (b.get("gold") or b.get("mine")) else "cleared")
        h._json(200, {"ok": True, "gold_items": D.gold_count()}); return True
    if p == "/api/teach/settings":
        b = h._body()
        T.set_setting("english_only", "1" if b.get("english_only", True) else "0")
        h._json(200, {"ok": True, "english_only": T.english_only(), "progress": T.progress(who[0])}); return True
    if p == "/api/teach/upload":
        upload(h, who); return True
    m = re.fullmatch(r"/api/teach/upload/([A-Za-z0-9_-]{6,40})/cancel", p)
    if m:
        j = _JOBS.get(m.group(1))
        if not j:
            h._err(404, "Not found"); return True
        j["cancel"] = True; h._json(200, {"ok": True}); return True
    if p in ("/api/teach/teachers", "/api/teach/teachers/remove", "/api/teach/raters", "/api/teach/raters/remove"):
        b = h._body(); email = str(b.get("email", "")).strip().lower()
        if not EMAIL.fullmatch(email):
            h._err(400, "That e-mail address is not valid"); return True
        if p.endswith("remove"):
            T.remove_teacher(email); store.audit(who[0], "teach.remove", None, email); h._json(200, {"ok": True}); return True
        existed = bool(store.get_owner(email))
        if not existed:                                                     # a person without an account gets one with no usable password; the link sets it
            store.put_owner(email, auth.hash_password(auth.new_token()), None, is_owner=False)
        T.add_teacher(email, who[0]); store.audit(who[0], "teach.add", None, email)
        if existed:
            h._json(200, {"added": True}); return True
        tok = auth.new_token(); store.create_reset(email, auth.token_hash(tok), hours=72)
        h._json(200, {"link": f"/reset.html?token={tok}"}); return True
    return False


def load_items(h, who):
    """Loads items. The owner (signed in) or a script holding the ingest key may do this (this is also the route the apps use to send a chat to Teach). Real chats are masked here whatever the sender did:
    the people as P1, P2 and the names inside the text replaced (teach_store.mask_who_report). The answer carries counts only: names_replaced, names_candidates."""
    machine = hmac.compare_digest(h.headers.get("X-Hermit-Key", ""), config.INGEST_KEY) if h.headers.get("X-Hermit-Key") else False
    if not machine and not (who and who[1]):
        h._err(401, "Not allowed"); return
    if not machine and not h._same_origin():
        h._err(403, "Not allowed"); return
    b = h._body(limit=MAX_ITEMS_BODY)
    added = skipped = 0
    errors = []
    names = {"names_replaced": 0, "names_candidates": 0}                  # counts only, added up over the items
    for it in (b.get("items") or [])[:2000]:
        rep: dict = {}
        try:
            ok = T.add_item(str(it.get("id", "")), str(it.get("source", "")), it.get("messages") or [], it.get("a") or {}, it.get("b") or {},
                            str(it.get("reader_a") or "ollama"), str(it.get("reader_b") or "claude"), bool(it.get("consent")), it.get("pattern"), stages=it.get("stages"),
                            suggestions=it.get("suggestions"), gold=it.get("gold"), report=rep)
            added += ok; skipped += (not ok)
            names["names_replaced"] += rep.get("names_replaced", 0) * ok; names["names_candidates"] += rep.get("names_candidates", 0) * ok
        except (ValueError, TypeError, AttributeError) as e:
            errors.append({"id": str(it.get("id", ""))[:40] if isinstance(it, dict) else "", "error": str(e)[:80]})
    if who:
        store.audit(who[0], "teach.load", None, f"{added} added")
    h._json(200, {"added": added, "skipped": skipped, "errors": errors[:20], **names})


def upload(h, who):
    """The owner adds a chat file. The rights box is required. The Claude box says whether Claude may read the masked text as the second reader (the engine sends it to Anthropic through the login).
    The body is the file itself; X-Filename carries its name. The reading runs in the background; ask GET /api/teach/upload/<job>."""
    q = parse_qs(urlsplit(h.path).query)
    if q.get("rights", ["0"])[0] != "1":
        h._err(400, "Confirm that you have the right to use these chats for teaching"); return
    use_claude = q.get("claude", ["0"])[0] == "1"
    n = int(h.headers.get("Content-Length") or 0)
    if not 0 < n <= MAX_UPLOAD:
        h._err(413, "The file is empty or larger than 25 MB"); return
    with _JOBS_LOCK:
        if any(j["state"] in ("queued", "reading") for j in _JOBS.values()):
            h._err(409, "A file is already being read. Wait for it to finish, or cancel it."); return
        data = h.rfile.read(n)
        jid = auth.new_token()[:12].replace("-", "x").replace("_", "y")
        job = {"id": jid, "state": "queued", "step": "file", "error": None, "cancel": False, "claude": use_claude}
        _JOBS[jid] = job
    name = (h.headers.get("X-Filename") or "chat.txt")[:120]
    store.audit(who[0], "teach.upload", None, f"{len(data)} bytes, claude={int(use_claude)}")

    def work():
        try:
            I.run(job, name, data, use_claude)
        except I.Cancelled:
            job.update(state="cancelled", error=None)
        except Exception as e:
            log.warning("teach upload failed: %s", type(e).__name__)
            job.update(state="failed", error=str(e) if isinstance(e, RuntimeError) else "The file could not be read. Check that it is a chat export and try again.")
    threading.Thread(target=work, daemon=True).start()
    h._json(200, {"job": jid})
