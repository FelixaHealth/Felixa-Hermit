"""The routes of the teaching files from the Tracks, mounted by one include in main.py. See README, "Teaching files from the Tracks".

  GET    /api/teach/tracks/status?job_id=            whether the run kept what the AI read, the marks by track, what was checked, whether files can be made, in plain words
  GET    /api/teach/tracks/check?job_id=&track=&offset=&limit=    the rows to check: masked lines from the memory slot (the same text that would be written)
  PUT    /api/teach/tracks/check                      one answer for one message of one track (Right, Wrong, Not sure, Add; null takes it back)
  GET    /api/teach/tracks/sample?job_id=             up to 3 windows as they would be written
  POST   /api/teach/tracks/export                     the teaching files (needs consent: true), written into the exports folder of this computer
  DELETE /api/teach/tracks?job_id=                    forget what was kept for this run, now
  GET    /api/teach/tracks/guide                      the plain steps of "How to teach the local AI from the Tracks and Empathy"
  GET    /api/teach/empathy/check?job_id=&offset=&limit=   the Empathy rows to check (one message each: the masked lines, the tags the AI gave, the answer)
  PUT    /api/teach/empathy/check                     one answer for one message (Right, Wrong, Not sure, Add with the tag the AI missed; null takes it back)
The status, the sample, the export, the guide and the forgetting are shared by both kinds (Tracks and Empathy) and live under /api/teach/tracks; only the Empathy check has two routes of its own.

The masked messages live in memory beside the job (store.set_teach) for as long as the job lives, and nothing is written until the export. Every body is strict, every list is closed, no error repeats what was sent, and the logs
hold counts only. PTB_REVIEW=0 switches the feature off with the review feature (every route but `status` answers 404)."""
from __future__ import annotations
import logging
from typing import Literal, Optional

from fastapi import APIRouter, Query, Request
from pydantic import Field

from . import empathy_teach as ET, review_export as RX, review_item as RI, review_store as RS, tracks, tracks_teach as TT
from .review_routes import Strict, _cross_site, err, off, store_problem
from .store import store as jobs

log = logging.getLogger("ptb")
router = APIRouter(prefix="/api/teach/tracks")
empathy_router = APIRouter(prefix="/api/teach/empathy")                      # the Empathy check: included by main.py beside `router`
TRACK = Literal["conflict", "escalation", "empathy", "moral", "passive"]
TAG = Literal["recognition", "perspective", "validation", "concern", "support", "distress", "failure:dismiss", "failure:mock", "failure:minimize", "failure:exploit"]
EXPORT_CONSENT_TEXT = ("Write teaching files on this computer. They hold whole windows of masked messages, up to 30 messages each. Names are hidden where Felixa can see them. It misses some, most often a name at the start of a message or a name in lower case. "
                       "Nothing is sent anywhere. The files are for this computer only. " + TT.LEGAL + " " + TT.OTHERS)
KEEP_TEXT = "Keep what the AI read, so I can check it and make teaching files. The masked messages stay in memory on this computer for up to an hour. Nothing is written until I press the export button."


class CheckIn(Strict):
    job_id: str = Field(min_length=1, max_length=64)
    track: TRACK
    n: int = Field(ge=1, le=10_000_000)
    answer: Optional[Literal["right", "wrong", "not_sure", "add"]] = None           # null takes the answer back


class EmpathyCheckIn(Strict):
    job_id: str = Field(min_length=1, max_length=64)
    n: int = Field(ge=1, le=10_000_000)
    answer: Optional[Literal["right", "wrong", "not_sure", "add"]] = None           # null takes the answer back
    tag: Optional[TAG] = None                                                       # only with "add": the tag the AI missed


class ExportIn(Strict):
    job_id: str = Field(min_length=1, max_length=64)
    consent: Optional[bool] = None


def _slot(job_id: str):
    """(slot, None) or (None, the error answer)."""
    j = jobs.job(job_id)
    if j is None: return None, err(404, "job_not_found", "That result is gone. Please run the analysis again.")
    slot = jobs.teach(job_id)
    if slot is None:
        if j["state"] == "running": return None, err(409, "result_not_ready", "The AI is still reading. Try again when the results are final.")
        return None, err(404, "not_kept", "Nothing was kept for this run. Tick the box on the Review step before you run, and use an AI engine and a track.")
    return slot, None


def _teacher_words(slot: dict) -> str:
    t = slot.get("teacher") or {}; who = t.get("label") or t.get("model") or "the AI"
    return f"Read by {who}." if t.get("engine") != "ollama" else f"Read by the local model ({who})."


@router.get("/status")
def status(job_id: str = Query(min_length=1, max_length=64)):
    if not RS.enabled(): return {"enabled": False, "kept": False}
    j = jobs.job(job_id)
    if j is None: return err(404, "job_not_found", "That result is gone. Please run the analysis again.")
    slot = jobs.teach(job_id)
    base = {"enabled": True, "consent_text": EXPORT_CONSENT_TEXT, "keep_text": KEEP_TEXT, "folder": str(RS.exports_dir())}
    if slot is None:
        return {**base, "kept": False, "reason": "running" if j["state"] == "running" else "not_kept",
                "text": "The AI is still reading." if j["state"] == "running" else "Nothing was kept for this run. Tick the box on the Review step before you run, and use an AI engine and a track."}
    why = TT.refusal(slot); counts = TT.window_counts(slot); n_windows = sum(counts.values()); st = TT.status_of(slot); emp = ET.status_of(slot)
    few_by = {k: TT.few_text(n, TT.KINDS[k]["label"]) for k, n in counts.items() if n < TT.FEW_WINDOWS} if len(counts) > 1 else {}
    return {**base, "kept": True, "teacher": slot.get("teacher"), "teacher_text": _teacher_words(slot), "can_teach": why is None, "refusal": None if why is None else {"code": why.code, "text": why.text},
            "messages": len(TT.read_numbers(slot)), "windows": n_windows, "windows_by_task": counts, "few": TT.few_text(n_windows) if n_windows < TT.FEW_WINDOWS else None, "few_by_task": few_by, "minutes": TT.SLOT_MINUTES,
            "min_to_show": TT.MIN_TO_SHOW, "checked": TT.checked_count(slot), **st, "empathy": emp, "legal": TT.LEGAL, "others": TT.OTHERS}


@router.get("/check")
def check(job_id: str = Query(min_length=1, max_length=64), track: TRACK = Query(), offset: int = Query(0, ge=0, le=100_000), limit: int = Query(10, ge=1, le=20)):
    if (bad := off()) is not None: return bad
    slot, bad = _slot(job_id)
    if bad is not None: return bad
    if track not in slot["keys"]: return err(422, "invalid_request", "That track was not read in this run.")
    with TT._LOCK:
        cache = slot.setdefault("_cache", {}); picked = TT.rows_for(slot, track); rows = []
        for n, kind in picked[offset:offset + limit]:
            r = TT.row_view(slot, track, n, kind, cache)
            if r is not None: rows.append(r)
    return {"track": track, "total": len(picked), "offset": offset, "limit": limit, "rows": rows}


@router.put("/check")
def answer(body: CheckIn):
    if (bad := off()) is not None: return bad
    slot, bad = _slot(body.job_id)
    if bad is not None: return bad
    if body.answer is not None and not TT.allowed(slot, body.track, body.n, body.answer): return err(422, "invalid_request", "That answer does not fit this message.")
    if body.answer is None and body.n not in {m["i"] for m in slot["msgs"]}: return err(422, "invalid_request", "That answer does not fit this message.")
    TT.set_answer(slot, body.track, body.n, body.answer)
    c = slot["conf"].get(body.track, {}).get(body.n, 0)
    return {"ok": True, "tracks": TT.status_of(slot)["tracks"], "checked": TT.checked_count(slot), "strength": (None if body.answer is None else "clear" if c >= 3 else "likely" if c == 2 else None)}


@router.get("/sample")
def sample(job_id: str = Query(min_length=1, max_length=64)):
    if (bad := off()) is not None: return bad
    slot, bad = _slot(job_id)
    if bad is not None: return bad
    with TT._LOCK: return {"windows": TT.sample_text(slot), "empathy": ET.sample_text(slot) if ET.present(slot) else []}


@empathy_router.get("/check")
def empathy_check(job_id: str = Query(min_length=1, max_length=64), offset: int = Query(0, ge=0, le=100_000), limit: int = Query(10, ge=1, le=20)):
    if (bad := off()) is not None: return bad
    slot, bad = _slot(job_id)
    if bad is not None: return bad
    if not ET.present(slot): return err(422, "invalid_request", "Empathy was not read in this run.")
    with TT._LOCK:
        cache = slot["emp"].setdefault("_cache", {}); picked = ET.rows_for(slot); rows = []
        for n, _why in picked[offset:offset + limit]:
            r = ET.row_view(slot, n, cache)
            if r is not None: rows.append(r)
    return {"total": len(picked), "offset": offset, "limit": limit, "rows": rows}


@empathy_router.put("/check")
def empathy_answer(body: EmpathyCheckIn):
    if (bad := off()) is not None: return bad
    slot, bad = _slot(body.job_id)
    if bad is not None: return bad
    if not ET.present(slot): return err(422, "invalid_request", "Empathy was not read in this run.")
    if body.answer is not None and not ET.allowed(slot, body.n, body.answer, body.tag): return err(422, "invalid_request", "That answer does not fit this message.")
    if body.answer is None and (body.tag is not None or body.n not in {m["i"] for m in slot["emp"]["msgs"]}): return err(422, "invalid_request", "That answer does not fit this message.")
    ET.set_answer(slot, body.n, body.answer, body.tag)
    return {"ok": True, "empathy": ET.status_of(slot), "checked": TT.checked_count(slot)}


@router.get("/guide")
def guide():
    return off() or TT.guide()


@router.post("/export")
def export(request: Request, body: ExportIn):
    if (bad := off()) is not None: return bad
    if _cross_site(request): return err(403, "forbidden", "That is not allowed from another site.")
    if body.consent is not True: return err(400, "consent_required", "To make the files, tick the box that says what is written and where. Nothing was written.")
    slot, bad = _slot(body.job_id)
    if bad is not None: return bad
    j = jobs.job(body.job_id)
    try:
        why = TT.refusal(slot)
        if why is not None: return err(422, why.code, why.text)
        material = slot.get("material")                                      # made at run time from the start of the whole chat: the same chat gets the same code when the upload is gone or the chat has grown
        if material: code = RS.store.chat_code(str(material).encode("utf-8"), create=True)
        else:
            up = jobs.job_upload(body.job_id)
            code = RS.store.chat_code(RI.chat_material(up["messages"] if up else None, j["result"] or {}), create=True)
        if code is None: return err(500, "export_failed", "The teaching files could not be written. Nothing was changed.")
        with TT._LOCK: built = TT.build([{**slot, "code": code}])
        written = TT.write(built)
        RS.store.forget_exports_removed()
    except TT.Refused as e: return err(422, e.code, e.text)
    except RS.StoreError as e: return store_problem(e)
    except OSError as e:
        log.error("teaching export failed: %s", type(e).__name__)
        return err(500, "export_failed", "The teaching files could not be written. Nothing was changed.")
    c = built["manifest"]["counts"]; side = TT.side_of(code); by = c["by_task"]
    log.info("teaching files written train=%d valid=%d eval=%d", c["train"], c["valid"], c["eval"])
    n = c["train"] + c["valid"] + c["eval"]
    where = {"eval": "This chat was held back for testing, so all its windows are in eval.jsonl and none are in the training file.",
             "valid": "This chat went to valid.jsonl, which only shows how the training goes. Combine it with files from other runs.", "train": "This chat went to the training file."}[side]
    parts = " " + " ".join(f"{TT.KINDS[k]['label']}: {sum(v[s] for s in ('train', 'valid', 'eval'))}." for k, v in by.items()) if len(by) > 1 else ""
    few_by = {k: v["few"] for k, v in by.items() if v.get("few")} if len(by) > 1 else {}
    return {"ok": True, **written, "counts": {k: v for k, v in c.items() if k in ("train", "valid", "eval")}, "by_task": {k: {s: v[s] for s in ("train", "valid", "eval")} for k, v in by.items()}, "manifest": built["manifest"], "side": side,
            "few": TT.few_text(n) if n < TT.FEW_WINDOWS else None, "few_by_task": few_by,
            "text": f"Made {c['train']} training windows, {c['valid']} to watch the training and {c['eval']} held back for testing.{parts} They are in a folder on this computer. {where}", "statement": TT.STATEMENT}


@router.delete("")
def forget(job_id: str = Query(min_length=1, max_length=64)):
    if (bad := off()) is not None: return bad
    return {"ok": True, "forgot": jobs.forget_teach(job_id)}
