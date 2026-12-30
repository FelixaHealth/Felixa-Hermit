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
import teach_play as PL
import contribute as C
import mailout

log = logging.getLogger("hermit")
MAX_UPLOAD = 25 * 1024 * 1024
_JOBS: dict = {}
_JOBS_LOCK = threading.Lock()

MAX_ITEMS_BODY = 6 * 1024 * 1024
MAX_CLAUDE_BODY = 16 * 1024 * 1024        # the app's readings of the windows of one chat (each reading is capped at 200 KB in teach_ingest)
EMAIL = re.compile(r"[^@\s]{1,64}@[^@\s]{1,200}")


def can_teach(who) -> bool:
    return bool(who) and (who[1] or T.is_teacher(who[0]))


def _public(item: dict, owner: bool) -> dict:
    out = {k: item[k] for k in ("id", "source", "messages", "a", "b", "reader_a", "reader_b", "pattern", "blocks", "stages", "answered", "lang")}
    out["product"] = T.product_of(item["id"]); out["my_tracks"] = item.get("my_tracks")
    out["left_by_other"] = bool(item.get("left_by_other")); out["skipped_by_me"] = bool(item.get("skipped_by_me"))
    out["suggestions"] = item.get("suggestions") or []          # what a reader said about the pattern (never the owner's known answer: gold stays on the server)
    out["my_pattern"] = item.get("my_pattern")
    if owner:
        out["held_out"] = item["held_out"]
        out["is_gold"] = bool(item.get("gold"))                  # the owner sees that a chat is a known-answer chat; raters never do
    return out


def gated(who) -> bool:
    """A rater who has not yet accepted the confidentiality agreement (only while contributions are on; the owner is exempt)."""
    return bool(config.CONTRIBUTE) and can_teach(who) and not who[1] and C.needs_agreement(who[0])


AGREE_MSG = "Please read and accept the confidentiality agreement first."


def me(who) -> dict:
    d = {"email": who[0], "rater_id": T.rater_id(who[0]) if can_teach(who) else None, "owner": who[1], "teacher": can_teach(who), "app_origins": sorted(config.APP_ORIGINS) if who[1] else [],
         "progress": T.progress(who[0], T.pools_for(who)) if can_teach(who) else None}
    if config.CONTRIBUTE:                                   # nothing new in the answer while contributions are off
        d["contribute"] = bool(who[1])
        d["needs_agreement"] = gated(who)
        if d["needs_agreement"]:
            d["agreement"] = C.agreement()
    return d


def _engine(h):
    """The engine the page is teaching: 'hermit', 'phantom' or None (everything). From ?engine= on the request."""
    e = parse_qs(urlsplit(h.path).query).get("engine", [""])[0]
    return e if e in ("hermit", "phantom") else None


def get(h, p: str, who):
    """Returns True when the path was handled."""
    owner = who[1]
    engine = _engine(h)
    pools = T.pools_for(who) if can_teach(who) else None                 # None: every pool (owner accounts). A rater sees only the pools the owner granted.
    if p == "/api/teach/me":
        h._json(200, me(who)); return True
    if not can_teach(who):
        h._err(404, "Not found"); return True
    if gated(who) and (p in ("/api/teach/next", "/api/teach/list", "/api/teach/play") or p.startswith("/api/teach/item/")):
        h._err(403, AGREE_MSG); return True                                  # no chat text before the agreement
    if p == "/api/teach/next":
        q = T.queue_for(who[0], 1, pools, engine)
        h._json(200, {"item": _public(q[0], owner) if q else None, "progress": T.progress(who[0], pools, engine)}); return True
    if p == "/api/teach/list":
        h._json(200, {"items": T.list_for(who[0], pools, engine), "progress": T.progress(who[0], pools, engine)}); return True
    if p == "/api/teach/play":                                             # numbers for the phone Play mode (read only)
        h._json(200, PL.state(who, pools)); return True
    if p == "/api/teach/patterns":
        h._json(200, {"patterns": P.LIBRARY, "marks": P.MARKS}); return True
    if p == "/api/teach/taxonomy":                                         # the current behavioural taxonomy (raters read definitions too); the owner also gets every version
        import taxonomy as TX
        cur = TX.current()
        h._json(200, {"taxonomy": cur, "version": cur["version"], **({"versions": TX.versions()} if owner else {})}); return True
    m = re.fullmatch(r"/api/teach/item/([A-Za-z0-9_.-]{1,64})", p)
    if m:
        it = T.item_for(who[0], m.group(1), pools)
        if not it:
            h._err(404, "Not found"); return True
        h._json(200, {"item": _public(it, owner), "progress": T.progress(who[0], pools)}); return True
    if not owner:
        h._err(404, "Not found"); return True
    if p in ("/api/teach/teachers", "/api/teach/raters"):
        h._json(200, {"teachers": T.teachers(), "raters": rater_screen(), "pools": T.pool_catalog(), "owner_rater_id": T.rater_id(who[0])}); return True
    if p == "/api/teach/contributors" and config.CONTRIBUTE:
        h._json(200, C.contributors()); return True
    if p == "/api/teach/worker-key" and config.CONTRIBUTE and config.CONTRIB_WORKER == "pull" and config.WORKER_KEY:        # owner only (checked above): the key to give the pull worker on the Mac
        store.audit(who[0], "teach.workerkey", None, "shown"); h._json(200, {"key": config.WORKER_KEY}); return True
    if p == "/api/teach/trainer":                                       # owner only: what the Mac training agent last reported (numbers and steps, no chat text)
        h._json(200, {"status": C.trainer_status(), "now": int(__import__("time").time())}); return True
    if p == "/api/teach/outbox" and config.CONTRIBUTE:
        h._json(200, {"messages": mailout.list_outbox()}); return True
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
            "left_for_others": left, "english_only": T.english_only(), "real_first": T.real_first(), "english": langs.get("en", 0), "other_languages": sum(v for k, v in langs.items() if k != "en"), "teachers": by, "choices": ch, "share": {k: round(v / total, 3) for k, v in ch.items()}}


def _taxonomy_version():
    """The taxonomy version in force when an answer is saved (the server decides it, not the browser)."""
    try:
        import taxonomy as TX
        return TX.current_version()
    except Exception:
        return None


OWNER_ONLY_POST = ("/api/teach/teachers", "/api/teach/teachers/remove", "/api/teach/raters", "/api/teach/raters/remove", "/api/teach/raters/link", "/api/teach/raters/pools",
                   "/api/teach/taxonomy", "/api/teach/taxonomy/approve")


def rater_screen() -> list[dict]:
    """The owner's rater list: id, e-mail, status, pools, number of chats answered. Status active means the person has used their link to set a password."""
    out = []
    for r in T.rater_table():
        u = store.get_owner(r["email"])
        r["status"] = "removed" if not r["invited"] else ("active" if u and u["totp_secret"] else "invited")
        if config.CONTRIBUTE:
            r["invite_mail"] = T.get_setting("invite_mail:" + r["email"]) or None          # sent, outbox or failed: what happened to the last invite mail
        out.append(r)
    return out


def new_link(email: str) -> str:
    tok = auth.new_token(); store.create_reset(email, auth.token_hash(tok), hours=72)
    return f"/reset.html?token={tok}"


def post(h, p: str, who):
    owner = who[1]
    engine = _engine(h)
    pools = T.pools_for(who) if can_teach(who) else None
    if p in OWNER_ONLY_POST and not owner:                                # only an owner account invites, removes, makes links or changes pools
        h._err(403, "Only the owner can do this"); return True
    if p == "/api/teach/agree" and config.CONTRIBUTE:                      # a rater accepts the confidentiality agreement once (the owner needs no agreement)
        if not can_teach(who):
            h._err(404, "Not found"); return True
        b = h._body()
        if b.get("accept") is not True or (b.get("version") is not None and b.get("version") != C.agreement()["version"]):
            h._err(400, "Tick the box to accept the agreement"); return True
        if not owner:
            C.agree(who[0]); store.audit(who[0], "teach.agree", None, C.agreement()["version"])
        h._json(200, {"ok": True}); return True
    if p in ("/api/teach/taxonomy", "/api/teach/taxonomy/approve"):          # owner only (checked above): save a draft version, or approve one
        import taxonomy as TX
        b = h._body(limit=262144)
        try:
            res = TX.approve(str(b.get("version", "")), who[0]) if p.endswith("approve") else TX.propose(b.get("taxonomy"), who[0], str(b.get("note") or ""))
        except LookupError:
            h._err(404, "Not found"); return True
        except ValueError as e:
            h._err(400, str(e)); return True
        store.audit(who[0], "teach.taxonomy." + ("approve" if p.endswith("approve") else "draft"), None, res["version"])
        h._json(200, res); return True
    if p in ("/api/teach/answer", "/api/teach/undo", "/api/teach/skip", "/api/teach/unskip", "/api/teach/pattern", "/api/teach/pattern/undo", "/api/teach/tracks", "/api/teach/tracks/undo") and gated(who):
        h._err(403, AGREE_MSG); return True
    if p in ("/api/teach/answer", "/api/teach/undo", "/api/teach/skip", "/api/teach/unskip"):
        if not can_teach(who):
            h._err(404, "Not found"); return True
        b = h._body()
        item, block = str(b.get("item", "")), str(b.get("block", ""))
        try:
            if p.endswith("unskip"):
                T.unskip_item(item, who[0], pools)
            elif p.endswith("skip"):
                T.skip_item(item, who[0], pools)
            elif p.endswith("undo"):
                T.undo_answer(item, block, who[0], pools)
            else:
                T.save_answer(item, block, who[0], str(b.get("choice", "")), b.get("own"), int(b.get("ms") or 0), pools,
                              mode=str(b.get("mode") or "unknown"), taxonomy_version=_taxonomy_version())
        except LookupError:
            h._err(404, "Not found"); return True
        except (ValueError, TypeError) as e:
            h._err(400, str(e) if isinstance(e, ValueError) else "Bad request"); return True
        h._json(200, {"ok": True, "progress": T.progress(who[0], pools)}); return True
    if p in ("/api/teach/tracks", "/api/teach/tracks/undo"):
        if not can_teach(who):
            h._err(404, "Not found"); return True
        b = h._body(); item = str(b.get("item", ""))
        try:
            if p.endswith("undo"):
                T.undo_tracks(item, who[0], pools)
            else:
                T.save_tracks(item, who[0], b.get("tracks"), int(b.get("ms") or 0), pools)
        except LookupError:
            h._err(404, "Not found"); return True
        except (ValueError, TypeError) as e:
            h._err(400, str(e) if isinstance(e, ValueError) else "Bad request"); return True
        h._json(200, {"ok": True, "progress": T.progress(who[0], pools, engine)}); return True
    if p in ("/api/teach/pattern", "/api/teach/pattern/undo"):
        if not can_teach(who):
            h._err(404, "Not found"); return True
        b = h._body(); item = str(b.get("item", ""))
        try:
            if p.endswith("undo"):
                T.undo_pattern(item, who[0], pools)
            else:
                T.save_pattern(item, who[0], b.get("patterns"), int(b.get("ms") or 0), pools)
        except LookupError:
            h._err(404, "Not found"); return True
        except (ValueError, TypeError) as e:
            h._err(400, str(e) if isinstance(e, ValueError) else "Bad request"); return True
        h._json(200, {"ok": True, "progress": T.progress(who[0], pools)}); return True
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
    if p == "/api/teach/mail/test":        # owner only (checked above): one test mail from each sender, to the owner
        import mailer
        hermit = ("sent" if mailer.test(who[0]) else "failed") if mailer.enabled() else "off"
        master = mailout.send(who[0], "Test e-mail from Felixa Health", f"This is a test e-mail from Felixa Health, sent from {config.branded(config.MASTER_MAIL_FROM)}.\n\nIf it reached you, rater invites and notices can be sent.\n", "test")
        store.audit(who[0], "teach.mail.test", None, f"hermit={hermit} master={master}"); h._json(200, {"to": who[0], "hermit": hermit, "master": master}); return True
    if p == "/api/teach/outbox/clear" and config.CONTRIBUTE:
        n = mailout.clear_outbox(); store.audit(who[0], "teach.outbox.clear", None, str(n)); h._json(200, {"cleared": n}); return True
    if p == "/api/teach/settings":
        b = h._body()
        if "real_first" in b: T.set_setting("real_first", "1" if b.get("real_first") else "0")
        if "english_only" in b or "real_first" not in b: T.set_setting("english_only", "1" if b.get("english_only", True) else "0")
        h._json(200, {"ok": True, "english_only": T.english_only(), "real_first": T.real_first(), "progress": T.progress(who[0])}); return True
    if p == "/api/teach/upload":
        upload(h, who); return True
    if p == "/api/teach/from-app":
        from_app(h, who); return True
    if p == "/api/teach/from-app/begin":
        from_app_begin(h, who); return True
    if p == "/api/teach/from-app/claude":
        from_app_claude(h, who); return True
    m = re.fullmatch(r"/api/teach/upload/([A-Za-z0-9_-]{6,40})/cancel", p)
    if m:
        j = _JOBS.get(m.group(1))
        if not j:
            h._err(404, "Not found"); return True
        j["cancel"] = True; h._json(200, {"ok": True}); return True
    if p in OWNER_ONLY_POST:
        b = h._body(); email = str(b.get("email", "")).strip().lower()
        if not EMAIL.fullmatch(email):
            h._err(400, "That e-mail address is not valid"); return True
        want = None
        if "pools" in b:                                                    # the owner chooses the pools; a pool that does not exist is refused
            if not isinstance(b["pools"], list) or not all(isinstance(x, str) and T.valid_pool(x) for x in b["pools"]):
                h._err(400, "Unknown pool"); return True
            want = list(b["pools"])
        if p.endswith("remove"):
            T.remove_teacher(email); store.audit(who[0], "teach.remove", None, email); h._json(200, {"ok": True}); return True
        if p.endswith("/pools"):
            if not T.is_teacher(email) or want is None:
                h._err(404, "Not found"); return True
            T.set_pools(email, want); store.audit(who[0], "teach.pools", None, f"{email}: {', '.join(sorted(want)) or 'none'}")
            h._json(200, {"ok": True, "pools": sorted(want)}); return True
        if p.endswith("/link"):                                             # a new link for a rater who lost the first one (it also resets their password and authenticator key)
            u = store.get_owner(email)
            if not T.is_teacher(email) or not u or u["is_owner"]:
                h._err(404, "Not found"); return True
            store.audit(who[0], "teach.link", None, email)
            link = new_link(email)
            h._json(200, {"link": link, **_invite_mail(email, link)}); return True
        existed = bool(store.get_owner(email))
        if not existed:                                                     # a person without an account gets one with no usable password; the link sets it
            store.put_owner(email, auth.hash_password(auth.new_token()), None, is_owner=False)
        T.add_teacher(email, who[0], want); store.audit(who[0], "teach.add", None, email)
        if want is not None:
            store.audit(who[0], "teach.pools", None, f"{email}: {', '.join(sorted(want)) or 'none'}")
        if existed:
            h._json(200, {"added": True}); return True
        link = new_link(email)
        h._json(200, {"link": link, **_invite_mail(email, link)}); return True
    return False


def _invite_mail(email: str, link: str) -> dict:
    """E-mails the invite when contributions are on: {"emailed": "sent" | "outbox" | "failed"}; {} while they are off, so the answer stays as it was."""
    if not config.CONTRIBUTE:
        return {}
    status = C.send_invite(email, T.rater_id(email), link)
    T.set_setting("invite_mail:" + email, status)
    return {"emailed": status}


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


def _start(who, use_claude: bool, nbytes: int, how: str, target, *args):
    """One import at a time. Starts `target(job, *args)` in the background and returns the job id (or None and an error message)."""
    with _JOBS_LOCK:
        if any(j["state"] in ("queued", "reading") for j in _JOBS.values()):
            return None, "A chat is already being read. Wait for it to finish, or cancel it in Teach, Data."
        jid = auth.new_token()[:12].replace("-", "x").replace("_", "y")
        job = {"id": jid, "state": "queued", "step": "file", "error": None, "cancel": False, "claude": use_claude}
        _JOBS[jid] = job
    store.audit(who[0], "teach." + how, None, f"{nbytes} bytes, claude={int(use_claude)}")

    def work():
        try:
            target(job, *args)
        except I.Cancelled:
            job.update(state="cancelled", error=None)
        except Exception as e:
            log.warning("teach %s failed: %s", how, type(e).__name__)
            job.update(state="failed", error=str(e) if isinstance(e, RuntimeError) else "The chat could not be read. Check that it is a chat and try again.")
    threading.Thread(target=work, daemon=True).start()
    return jid, None


def from_app(h, who):
    """'Add to Teach queue' in the Hermit app: the owner's own chat (messages the app already holds after its analysis) goes through the same import as a file (teach_ingest.process).
    Owner only, by the signed-in session of the dashboard page that the app opened (the app hands the chat to that page with postMessage); the browser never holds the ingest key. The rights box and the Claude box work as in Data; Claude is off unless the body says true."""
    b = h._body(limit=MAX_ITEMS_BODY)
    if b.get("rights") is not True:
        h._err(400, "Tick the box to confirm this is your own chat and you want it in the Teach queue"); return
    raw = b.get("messages")
    if not isinstance(raw, list) or not raw or len(raw) > 100000:
        h._err(400, "There is no analysed chat to send. Analyse a chat in the app first."); return
    msgs = []
    for m in raw:
        if not isinstance(m, dict) or not isinstance(m.get("who"), str) or not isinstance(m.get("text"), str):
            h._err(400, "The chat is not in the shape the app sends (who, text, at)"); return
        msgs.append({"who": m["who"], "text": m["text"], "at": m["at"] if isinstance(m.get("at"), str) else None})
    use_claude = b.get("claude") is True
    jid, err = _start(who, use_claude, len(json.dumps(raw)), "from_app", I.process, msgs, use_claude)
    if err:
        h._err(409, err); return
    h._json(200, {"job": jid})


def _app_chat(h):
    """The chat the app sends, checked the way `from_app` checks it. Returns the messages, or None after answering 400."""
    b = h._body(limit=MAX_ITEMS_BODY)
    if b.get("rights") is not True:
        h._err(400, "Tick the box to confirm this is your own chat and you want it in the Teach queue"); return None, None
    raw = b.get("messages")
    if not isinstance(raw, list) or not raw or len(raw) > 100000:
        h._err(400, "There is no analysed chat to send. Analyse a chat in the app first."); return None, None
    msgs = []
    for m in raw:
        if not isinstance(m, dict) or not isinstance(m.get("who"), str) or not isinstance(m.get("text"), str):
            h._err(400, "The chat is not in the shape the app sends (who, text, at)"); return None, None
        msgs.append({"who": m["who"], "text": m["text"], "at": m["at"] if isinstance(m.get("at"), str) else None})
    return msgs, len(json.dumps(raw))


def from_app_begin(h, who):
    """Step 1 of 'read with my Claude login' (docs/TEACH_CLAUDE_API.md): the chat is masked and cut here, the masked windows go back to the app, and reader A (Ollama) starts reading them.
    Owner only, same session and origin rules as from_app. No reader has run when this answers, and nothing is sent to Claude by the Master."""
    msgs, nbytes = _app_chat(h)
    if msgs is None:
        return
    try:
        st = I.prepare_app_read(msgs)
    except I.NoReader as e:
        h._err(409, str(e)); return
    except ValueError as e:
        h._err(400, str(e)); return
    if not st["new"]:                                                    # every window is in the queue already: nothing to read
        h._json(200, {"already_in_queue": True, "duplicates": len(st["wins"])}); return
    jid, err = _start(who, True, nbytes, "from_app_claude", I.app_read_worker, st)
    if err:
        h._err(409, err); return
    I.APP_STATE[jid] = st
    _JOBS[jid].update(I.app_job_fields(st)); st["go"].set()           # the job says it is waiting before the app can answer, then the worker starts
    h._json(202, {"job_id": jid, "reader_a": "ollama", "windows": [{"id": st["ids"][i], "messages": [{"who": m["who"], "text": m["text"], "t": m.get("t", "")} for m in st["wins"][i]]} for i in st["new"]]})


def from_app_claude(h, who):
    """Step 2: the app's readings of the windows (Claude, through the owner's login) become reader B. Checked as a whole first: one bad reading and nothing is stored."""
    b = h._body(limit=MAX_CLAUDE_BODY)
    jid, results = b.get("job_id"), b.get("results")
    j = _JOBS.get(jid) if isinstance(jid, str) else None
    st = I.APP_STATE.get(jid) if j else None
    if not j or not st:
        h._err(404, "Not found"); return
    if not isinstance(results, list) or len(results) > len(st["ids"]):
        h._err(400, "The readings are not in the shape the app sends"); return
    with st["lock"]:
        if st["results"] is not None or j.get("state") != "reading" or j.get("step") != "waiting_claude":
            h._err(409, "This job is not waiting for readings"); return
        sizes = {st["ids"][i]: len(st["wins"][i]) for i in st["new"]}
        parsed = {}
        for r in results:
            wid = r.get("id") if isinstance(r, dict) else None
            if not isinstance(wid, str) or wid not in sizes or wid in parsed:
                h._err(400, "A reading is for a window that is not in this job"); return
            try:
                parsed[wid] = I.reading_from_app(r.get("result"), sizes[wid])
            except (ValueError, TypeError, AttributeError, KeyError):
                h._err(400, "A reading is not in the shape the app sends"); return
        st["results"] = parsed
        j.update(b_done=len(parsed), step="reading")
        st["evt"].set()
    store.audit(who[0], "teach.from_app_claude.readings", None, f"{len(parsed)} of {len(sizes)} windows")
    h._json(202, {"job_id": jid})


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
    prefix = "phu-" if q.get("engine", [""])[0] == "phantom" else "w"          # a training set for the Phantom engine goes to its own pool
    store.audit(who[0], "teach.upload", None, f"{len(data)} bytes, claude={int(use_claude)}, engine={'phantom' if prefix == 'phu-' else 'hermit'}")

    def work():
        try:
            I.run(job, name, data, use_claude, id_prefix=prefix)
        except I.Cancelled:
            job.update(state="cancelled", error=None)
        except Exception as e:
            log.warning("teach upload failed: %s", type(e).__name__)
            job.update(state="failed", error=str(e) if isinstance(e, RuntimeError) else "The file could not be read. Check that it is a chat export and try again.")
    threading.Thread(target=work, daemon=True).start()
    h._json(200, {"job": jid})
