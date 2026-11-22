"""The routes of the review feature, mounted by one include in main.py. See README, "Review and teaching".

  GET    /api/review/status            {enabled, consent_given, count, ...}  where the reviews are kept, in plain words (never makes the file)
  GET    /api/review/vocab             the four verdicts and the reason chips of each
  POST   /api/review                   one review of one item of a finished (or first-look) result; the server finds the item and builds the masked quotes itself
  GET    /api/review/items?job_id=     everything that can be reviewed in this run, with the reference of each item
  GET    /api/review/session?job_id=   the reviews already given for this run
  GET    /api/review/context?job_id=&item_type=&item_key=&item_ref=   the item's messages with the two before, from the local result (never stored); a message the analysis holds back, also every piece of
                                       a threat typed in pieces, is shown as withheld
  GET    /api/review/stats             agreement, per behaviour and pattern, reasons, weakest items, filters
  GET    /api/review/list              the kept reviews with their masked quotes (to look at, and to delete one); the quotes are screened again, a line the current screen holds back is shown as withheld
  GET    /api/review/guide             the plain steps of "How to teach your local AI"
  GET|POST /api/review/export          the teaching files (refused below 30 usable reviews), written into the exports folder
  POST   /api/review/evaluate          the word rules (and, with the tick, an AI) on the held-back examples;  GET /api/review/evaluate/{id}  asks again
  DELETE /api/review                   delete everything this feature keeps
  DELETE /api/review/{id}              delete one review

Every body is strict (an unknown field is a 422), every list is closed, no error repeats what was sent, and nothing a person typed is kept except the short reviewer name. PTB_REVIEW=0 switches the whole feature off
(every route but `status` answers 404)."""
from __future__ import annotations
from urllib.parse import urlsplit
import logging
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from . import APP_VERSION, review_eval as RE, review_export as RX, review_item as RI, review_stats as RST, review_store as RS, review_vocab as V
from .engine import ptb_config
from .store import store as jobs

log = logging.getLogger("ptb")
router = APIRouter(prefix="/api/review")
BAD = ("invalid_request", "That did not work. Check your choices and try again.")
ENGINES = Literal["rules", "ollama", "anthropic", "claude_cli"]
MODEL = Field(None, max_length=120, pattern=r"^[A-Za-z0-9._:/\-]+$")


def err(status: int, code: str, message: str, **extra) -> JSONResponse:
    return JSONResponse({"code": code, "message": message, **extra}, status_code=status)


def off() -> JSONResponse | None:
    """The answer when the feature is switched off (PTB_REVIEW=0), else None."""
    return None if RS.enabled() else err(404, "not_found", "Not found.")


def damaged() -> JSONResponse:
    return err(500, "review_file_unreadable", RS.DAMAGED_TEXT)


def store_problem(e: RS.StoreError) -> JSONResponse:
    """The answer for a review file problem, with words that are true for it: a file that cannot be read ("Delete all my reviews" removes it), a folder that cannot be written to or a full disk (nothing was kept, and
    there is no file to remove), or a file that something else holds for a moment."""
    if e.kind == "unwritable" and e.writing: return err(500, "review_folder_not_writable", RS.UNWRITABLE_TEXT)
    if e.kind == "busy": return err(503, "review_file_busy", RS.BUSY_TEXT)
    return damaged()


def versions() -> dict:
    return {"app": APP_VERSION, "engine": ptb_config.ENGINE_VERSION, "cues": ptb_config.CUE_VERSION, "risk": ptb_config.RISK_VERSION}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


# ---- request bodies ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

class ReviewIn(Strict):
    """`job_id` (or its other name, `run_ref`) is the run; `item_type` and `item_key` say which item; `item_ref` pins the exact one when a run holds several of the same kind."""
    job_id: Optional[str] = Field(None, min_length=1, max_length=64)
    run_ref: Optional[str] = Field(None, min_length=1, max_length=64)
    item_type: Literal["flag", "hint", "pattern"]
    item_key: str = Field(min_length=1, max_length=120)
    item_ref: Optional[str] = Field(None, min_length=1, max_length=120)
    verdict: Literal["right", "partly", "wrong", "not_sure"]
    reasons: list[Annotated[str, Field(max_length=60)]] = Field(default_factory=list, max_length=3)
    reviewer: Optional[str] = Field(None, max_length=24)
    consent: Optional[bool] = None                       # the tick: "Keep my reviews on this computer ..."
    consent_keep: Optional[bool] = None                  # the same tick under its other name

    @model_validator(mode="after")
    def _closed(self):
        if (self.job_id is None) == (self.run_ref is None) and not (self.job_id is not None and self.job_id == self.run_ref): raise ValueError("run")
        if V.clean_reasons(self.verdict, self.reasons) is None: raise ValueError("reasons")
        if self.reviewer is not None and self.reviewer.strip() and RS.clean_reviewer(self.reviewer) is None: raise ValueError("reviewer")        # a blank name is "not given"
        return self

    @property
    def run(self) -> str:
        return self.job_id or self.run_ref or ""


class EvalEngine(Strict):
    key: ENGINES
    model: Optional[str] = MODEL


class EvalIn(Strict):
    engine: Optional[EvalEngine] = None                  # none or "rules": the word rules only
    consent: Optional[bool] = None                       # the tick that lets the chosen AI read the masked quotes (with Claude they go to Anthropic)


# ---- helpers ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _result_of(job_id: str):
    """(result, None) for a finished job or the first look of a running one, else (None, the error response)."""
    j = jobs.job(job_id)
    if j is None: return None, err(404, "job_not_found", "That result is gone. Please run the analysis again.")
    res = j["result"] if j["state"] == "done" else j["partial"]
    if res is None: return None, err(409, "result_not_ready", "There is no result to review yet. Try again in a moment.")
    return res, None


def _chat_of(job_id: str):
    up = jobs.job_upload(job_id)
    return up["messages"] if up else None


def _agreement(level, confidence, band, verdict: str, reasons) -> dict:
    a = V.agrees(verdict, reasons)
    return {"engine_level": level, "engine_confidence": confidence, "engine_band": band, "agrees": a, "text": V.AGREE_WORDS.get(a, "")}


def _item_view(it: dict) -> dict:
    return {"type": it["type"], "key": it["key"], "ref": it["ref"], "name": it["name"]}


def _row_view(r: dict) -> dict:
    """A kept review as the list shows it. The quotes go through the same screen as the teaching files (review_export.shown_lines): a line the current screen holds back, also one that a screen of an older version
    let through, or one that is part of a threat typed in pieces, is shown as "[message withheld]"."""
    out = RS.public(r); out.update(RX.shown_lines(r)); out["name"] = RST.name_of(r["item_type"], r["item_key"]); out["agreement"] = _agreement(r["engine_level"], r["engine_confidence"], r["engine_band"], r["verdict"], r["reasons"])
    return out


def _cross_site(request: Request) -> bool:
    """A browser says where a request comes from. A request that another site caused is never allowed to write files. A browser that does not send Sec-Fetch-Site still sends the Origin of a page that posts: an
    Origin that is not this server's own host is another site. A request with neither (curl, the tests) counts as the page's own."""
    site = request.headers.get("sec-fetch-site")
    if site: return site not in ("same-origin", "none")
    origin = request.headers.get("origin")
    return bool(origin) and urlsplit(origin).netloc.lower() != (request.headers.get("host") or "").lower()


# ---- the routes -------------------------------------------------------------------------------------------------------------------------------------------------------------------------

@router.get("/status")
def status():
    """Always answers (the page asks it first). `enabled: false` means the feature is off and every other route answers 404."""
    if not RS.enabled(): return {"enabled": False, "consent_given": False, "count": 0}
    problem = None
    try: given, n, name = RS.store.consent_given(), RS.store.count(), RS.store.reviewer()
    except RS.StoreError as e: given, n, name, problem = False, 0, RS.DEFAULT_REVIEWER, e.text
    info = RS.storage_info()                                                          # after the file was opened: a file screened again just now may have taken old teaching files away, and the text says so
    return {"enabled": True, "consent_given": given, "count": n, "reviewer": name, "consent_text": RS.CONSENT_TEXT, "folder": info["folder"], "file": info["file"], "path": info["path"], "exists": info["exists"],
            "exports_folder": info["exports_folder"], "storage_text": info["text"], "min_to_teach": RX.MIN_REVIEWS, "problem": problem, "exports": len(RX.list_exports(100))}          # exports: how many folders of teaching files are on this computer


@router.get("/vocab")
def vocab():
    return off() or V.vocabulary()


@router.post("")
def review(body: ReviewIn):
    if (bad := off()) is not None: return bad
    result, bad = _result_of(body.run)
    if bad is not None: return bad
    item = RI.find(result, body.item_type, body.item_key, body.item_ref)
    if item is None: return err(404, "item_not_found", "Felixa could not find that item in the results.")
    reasons = V.clean_reasons(body.verdict, body.reasons) or []
    agreement = _agreement(item["level"], item["confidence"], item["band"], body.verdict, reasons); engine = RI.engine_of(result)
    answer = {"ok": True, "saved": False, "id": None, "created": False, "verdict": body.verdict, "reasons": reasons, "item": _item_view(item), "engine": engine, "agreement": agreement}
    try:
        consent = bool(body.consent or body.consent_keep)
        if not consent and not RS.store.consent_given():                                     # no tick: the answer stays on the page, nothing is written
            return {**answer, "consent_given": False, "count": RS.store.count()}
        chat = _chat_of(body.run); snap = RI.snapshot(item, RI.people_of(result, item, chat), chat)
        rec = {"reviewer": RS.clean_reviewer(body.reviewer) or RS.store.reviewer(), "item_type": item["type"], "item_key": item["key"], "item_ref": item["ref"], "engine": engine, "versions": versions(),
               "engine_level": item["level"], "engine_confidence": item["confidence"], "engine_band": item["band"], "verdict": body.verdict, "reasons": reasons,
               "excerpts": snap["excerpts"], "context_before": snap["context_before"], "roles": snap["roles"]}
        saved, created = RS.store.save(rec, RI.chat_material(chat, result), consent=True)
        log.info("review saved type=%s verdict=%s created=%s", item["type"], body.verdict, created)
        return {**answer, "saved": True, "id": saved["id"], "created": created, "reviewer": saved["reviewer"], "consent_given": True, "count": RS.store.count(),
                "kept": {"quotes": len(saved["excerpts"]), "context": len(saved["context_before"]), "withheld": snap["withheld"]}}
    except RS.StoreError as e: return store_problem(e)
    except (RS.BadReview, RS.NoConsent): return err(422, *BAD)


@router.get("/items")
def reviewable(job_id: str = Query(min_length=1, max_length=64), level: Optional[int] = Query(None, ge=1, le=4)):
    """Everything that can be reviewed in a run, flags then patterns then hints, each in the order of the result, with the reference to send back (`item_key` and `item_ref`), its name, the level and confidence the engine
    gave, its `min_level` on the sensitivity meter (null when the result has none) and the number of its first message (to follow the order of the chat). Without `level` these are the items of the plain lists of the
    result (the i-th hint here is the i-th hint of `result.hints`); with `level` 1 to 4 the items that the meter shows at that level, from all the findings of the run."""
    if (bad := off()) is not None: return bad
    result, bad = _result_of(job_id)
    if bad is not None: return bad
    out = []
    for t in RI.ITEM_ORDER:
        for i, it in enumerate(RI.items(result, t, level=level)):
            ns = [e["n"] for e in it["evidence"] if isinstance(e.get("n"), int) and not isinstance(e.get("n"), bool)]
            out.append({"item_type": t, "item_key": it["key"], "item_ref": it["ref"], "name": it["name"], "index": i, "engine_level": it["level"], "engine_confidence": it["confidence"], "engine_band": it["band"],
                        "min_level": it["min_level"], "first_n": min(ns) if ns else None})
    return {"job_id": job_id, "engine": RI.engine_of(result), "level": level, "count": len(out), "items": out}


@router.get("/session")
def session(job_id: str = Query(min_length=1, max_length=64)):
    if (bad := off()) is not None: return bad
    result, bad = _result_of(job_id)
    if bad is not None:
        if bad.status_code == 409: return {"job_id": job_id, "count": 0, "items": []}      # a run that has nothing yet has no reviews yet
        return bad
    try: rows = RS.store.session(RI.chat_material(_chat_of(job_id), result), RS.engine_sig(RI.engine_of(result), versions()))
    except RS.StoreError as e: return store_problem(e)
    items = [{"id": r["id"], "item_type": r["item_type"], "item_key": r["item_key"], "item_ref": r["item_ref"], "verdict": r["verdict"], "reasons": r["reasons"], "reviewer": RS.clean_reviewer(r["reviewer"]) or RS.DEFAULT_REVIEWER,
              "updated_at": r["updated_at"], "agreement": _agreement(r["engine_level"], r["engine_confidence"], r["engine_band"], r["verdict"], r["reasons"])} for r in rows]
    return {"job_id": job_id, "count": len(items), "items": items}


@router.get("/context")
def context(job_id: str = Query(min_length=1, max_length=64), item_type: Literal["flag", "hint", "pattern"] = Query(), item_key: str = Query(min_length=1, max_length=120),
            item_ref: Optional[str] = Query(None, min_length=1, max_length=120)):
    """The messages of one item with up to two messages before the first one, as they are in this computer's memory (nothing is kept). A message with words about danger is shown as withheld, and a pasted block as
    pasted text, as in what an AI is shown. Each message is {n, who, at, text, role: "context" | "evidence", kind: "text" | "withheld" | "pasted"}. This is for the person's own page and is never written to the review file."""
    if (bad := off()) is not None: return bad
    result, bad = _result_of(job_id)
    if bad is not None: return bad
    item = RI.find(result, item_type, item_key, item_ref)
    if item is None: return err(404, "item_not_found", "Felixa could not find that item in the results.")
    msgs = RI.display_context(item, _chat_of(job_id))
    return {"item": _item_view(item), "messages": msgs, "has_context": any(m["role"] == "context" for m in msgs)}


@router.get("/stats")
def stats(engine: Optional[ENGINES] = Query(None), model: Optional[str] = Query(None, max_length=120, pattern=r"^[A-Za-z0-9._:/\-]+$"), version: Optional[str] = Query(None, max_length=60),
          item_type: Optional[Literal["flag", "hint", "pattern"]] = Query(None)):
    """Everything the Review and teaching page shows. The filters narrow the numbers; `available` always lists every engine and version that has reviews."""
    if (bad := off()) is not None: return bad
    try: rows = RS.store.rows(); given = RS.store.consent_given(); name = RS.store.reviewer()
    except RS.StoreError as e: return store_problem(e)
    out = RST.compute(rows, engine, model, version, item_type)
    out.update(consent_given=given, count=len(rows), reviewer=name, storage=RS.storage_info(), teach=RX.teach_status(rows), exports=RX.list_exports(5))
    return out


@router.get("/list")
def listing(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0, le=1_000_000)):
    """The kept reviews, the most recently changed first, with the masked quotes that are kept, so that a person can see exactly what the file holds."""
    if (bad := off()) is not None: return bad
    try: rows, total = RS.store.page(limit, offset)
    except RS.StoreError as e: return store_problem(e)
    return {"total": total, "limit": limit, "offset": offset, "reviews": [_row_view(r) for r in rows]}


@router.get("/guide")
def guide():
    return off() or RX.guide()


def _export(request: Request, engine: Optional[str], version: Optional[str]):
    if (bad := off()) is not None: return bad
    if _cross_site(request): return err(403, "forbidden", "That is not allowed from another site.")
    try:
        rows = RS.store.rows()
        return RX.export(rows, versions(), engine, version)
    except RX.TooFew as e: return err(422, "too_few_reviews", RX.too_few_text(e.have, e.need), have=e.have, need=e.need)
    except RX.NothingToTrain as e: return err(422, "nothing_to_train", RX.nothing_text(e.cause), cause=e.cause, have=RX.MIN_REVIEWS, need=RX.MIN_REVIEWS)           # the words name the cause that was found: held back, or the same text as a held-back chat
    except (RS.StoreError, OSError) as e:
        log.error("review export failed: %s", type(e).__name__)
        return err(500, "export_failed", "The teaching files could not be written. Nothing was changed.")


@router.get("/export")
def export_get(request: Request, engine: Optional[ENGINES] = Query(None), version: Optional[str] = Query(None, max_length=60)):
    """Writes the teaching files into a new folder of the exports folder and says where. Refused below 30 usable reviews."""
    return _export(request, engine, version)


@router.post("/export")
def export_post(request: Request, engine: Optional[ENGINES] = Query(None), version: Optional[str] = Query(None, max_length=60)):
    return _export(request, engine, version)


@router.post("/evaluate")
def evaluate(request: Request, body: Optional[EvalIn] = None):
    """The word rules (always) and, when an AI engine is chosen and `consent` is true, that AI, tested on the held-back examples. The AI part runs in the background: ask again with GET /evaluate/{id}."""
    if (bad := off()) is not None: return bad
    if _cross_site(request): return err(403, "forbidden", "That is not allowed from another site.")                  # a page of another site must never make an AI read the quotes
    eng = None
    if body is not None and body.engine is not None and body.engine.key != "rules":
        if body.consent is not True:
            return err(400, "consent_required", "To test with an AI, tick the box that says it may read the short quotes. Names and contact details are hidden where Felixa can see them. It can miss one. With Claude the quotes are sent to Anthropic." if body.engine.key != "ollama"
                       else "To test with an AI, tick the box that says it may read the short quotes. Names and contact details are hidden where Felixa can see them. It can miss one. With the local AI they stay on this computer.")
        eng, problem = RE.resolve(body.engine.key, body.engine.model)
        if problem is not None: return err(400, problem[0], problem[1])
    try: return RE.start(RS.store.rows(), eng)
    except RE.NoHeldOut: return err(422, "no_heldout", "No chats are held back yet, so there is nothing to test on. Review more chats first.")
    except RS.StoreError as e: return store_problem(e)


@router.get("/evaluate/{eval_id}")
def evaluation(eval_id: str):
    if (bad := off()) is not None: return bad
    v = RE.get(eval_id) if len(eval_id) <= 40 else None
    return v if v is not None else err(404, "not_found", "Not found.")


@router.delete("")
def delete_all():
    """Everything this feature keeps: the review file and the teaching files made from it. It works when there is nothing, and when the file is damaged."""
    if (bad := off()) is not None: return bad
    gone = RS.store.delete_all(); RE.clear()
    log.info("review file deleted reviews=%d exports=%d", gone["reviews"], gone["exports"])
    return {"ok": True, "deleted": gone["reviews"], "exports_deleted": gone["exports"]}


@router.delete("/{rid}")
def delete_one(rid: int):
    if (bad := off()) is not None: return bad
    try: gone = RS.store.delete(rid)
    except RS.StoreError as e: return store_problem(e)
    return {"ok": True} if gone else err(404, "not_found", "Not found.")
