"""The one ratings format of the study. JSONL, one row per chat x rater.

  {"chat_id": "s_ab12", "rater_id": "H1", "kind": "human" | "ai", "n_messages": 12,
   "marks": {"T": 2, "I": 4, "E": 6, "B": null, "I_more": [], "E_more": [], "tox": [4], "hr": [], "de": []} | null,
   "patterns": ["pressure_loop"] | [] | null,
   "meta": {"model": "qwen2.5:14b", "backend": "ollama", "prompt_sha256": {"marks": "...", "patterns": "..."}, "temperature": 0, "date": "2026-11-28", ...},
   "flags": ["order", "pattern_without_tie"]}

Positions are 0-based message numbers (the Teach export and marks_task use the same). marks = null or patterns = null means "this rater did not answer that question":
it is missing data, never "none". patterns = [] means the rater answered "none". Rows never hold chat text.
Hard problems (unknown pattern key, a position outside the chat, a wrong type) reject the row. Soft problems become flags and the row is kept:
  order                 the first T, I, E, B break the order rule (T before I, I before or with E, E before B, T never with I or E)
  more_before_first     an I_more / E_more position is not after the first I / E
  pattern_without_tie   a pattern is named but the same rater's marks lack a T, an I or an E (a pattern needs all three)
  th_block_missing      (Teach loader) the rater answered the T,I,E,B block but not the Toxic / High Risk block"""
import os
from marks_task import in_order
import common as C
from .library import Library

SINGLE = ("T", "I", "E", "B")
LISTS = ("I_more", "E_more", "tox", "hr", "de")
KINDS = ("human", "ai")


class RatingError(ValueError):
    pass


def norm_marks(m: dict | None) -> dict | None:
    """Full marks dict: singles int or None, lists sorted without repeats. None stays None."""
    if m is None:
        return None
    if not isinstance(m, dict):
        raise RatingError("marks must be an object or null")
    out: dict = {}
    for k in SINGLE:
        v = m.get(k)
        if v is not None and (not isinstance(v, int) or isinstance(v, bool)):
            raise RatingError(f"mark {k} must be an integer or null")
        out[k] = v
    for k in LISTS:
        v = m.get(k) or []
        if not isinstance(v, (list, tuple)) or any(not isinstance(x, int) or isinstance(x, bool) for x in v):
            raise RatingError(f"mark {k} must be a list of integers")
        out[k] = sorted(set(v))
    return out


def _positions(m: dict) -> list:
    return [m[k] for k in SINGLE if m[k] is not None] + [x for k in LISTS for x in m[k]]


def check_row(row: dict, library: Library | None = None) -> tuple:
    """Returns (clean_row, flags). Raises RatingError for a hard problem. The input is not changed."""
    if not isinstance(row, dict):
        raise RatingError("row must be an object")
    cid, rid, kind = row.get("chat_id"), row.get("rater_id"), row.get("kind")
    if not cid or not isinstance(cid, str):
        raise RatingError("chat_id missing")
    if not rid or not isinstance(rid, str):
        raise RatingError("rater_id missing")
    if kind not in KINDS:
        raise RatingError("kind must be human or ai")
    n = row.get("n_messages")
    if n is not None and (not isinstance(n, int) or isinstance(n, bool) or n < 1):
        raise RatingError("n_messages must be a positive integer")
    marks = norm_marks(row.get("marks"))
    pats = row.get("patterns")
    if pats is not None:
        if not isinstance(pats, (list, tuple)) or any(not isinstance(x, str) for x in pats):
            raise RatingError("patterns must be a list of keys or null")
        if library is not None:
            bad = [x for x in pats if x not in library.keys]
            if bad:
                raise RatingError(f"unknown pattern key(s): {sorted(set(bad))}")
        pats = sorted(set(pats))
    flags = list(row.get("flags") or [])
    if marks is not None:
        pos = _positions(marks)
        if any(x < 0 for x in pos) or (n is not None and any(x >= n for x in pos)):
            raise RatingError("a position lies outside the chat")
        if not in_order({k: marks[k] for k in SINGLE if marks[k] is not None}):
            flags.append("order")
        if any(marks[k] is not None and any(x <= marks[k] for x in marks[k + "_more"]) for k in ("I", "E")) or \
                any(marks[k] is None and marks[k + "_more"] for k in ("I", "E")):
            flags.append("more_before_first")
        if pats and any(marks[k] is None for k in ("T", "I", "E")):
            flags.append("pattern_without_tie")
    out = {"chat_id": cid, "rater_id": rid, "kind": kind, "n_messages": n, "marks": marks, "patterns": pats, "meta": dict(row.get("meta") or {}),
           "flags": sorted(set(flags))}
    return out, out["flags"]


def validate_rows(rows, library: Library | None = None) -> tuple:
    """-> (clean rows, report). report: {n_in, n_ok, rejected: {reason: count}, flags: {flag: count}, duplicates}. A second row for the same chat and rater is dropped and counted."""
    ok, rej, fl, seen, dup = [], {}, {}, set(), 0
    n_in = 0
    for r in rows:
        n_in += 1
        try:
            c, flags = check_row(r, library)
        except RatingError as e:
            key = str(e).split(":")[0]
            rej[key] = rej.get(key, 0) + 1
            continue
        k = (c["chat_id"], c["rater_id"])
        if k in seen:
            dup += 1
            continue
        seen.add(k)
        ok.append(c)
        for f in flags:
            fl[f] = fl.get(f, 0) + 1
    return ok, {"n_in": n_in, "n_ok": len(ok), "rejected": rej, "flags": fl, "duplicates": dup}


def read_ratings(path: str, library: Library | None = None) -> tuple:
    return validate_rows(C.read_jsonl(path), library)


def write_ratings(path: str, rows) -> None:
    C.write_jsonl(path, rows)


def make_row(chat_id, rater_id, kind, n_messages, marks=None, patterns=None, meta=None) -> dict:
    return {"chat_id": chat_id, "rater_id": rater_id, "kind": kind, "n_messages": n_messages, "marks": marks, "patterns": patterns, "meta": meta or {}}


# ---- loaders
def _answer_patterns(p):
    """Teach stores 'none' or a list of keys."""
    if p == "none" or p == ["none"]:
        return []
    return list(p) if isinstance(p, (list, tuple)) else None


def from_teach_export(export_rows, library: Library | None = None, rater_alias: dict | None = None, date: str = "") -> tuple:
    """Rows of owner-dashboard/teach_store.export_rows (one per item and block, with teacher_answers and patterns) -> ratings rows for HUMAN raters.
    rater_alias maps the export's rater_id to the study's own id (e.g. H1). Raters without an id are skipped and counted. Returns (rows, report).
    When an export row has no teacher_answers (an older export), its single answer is used only if rater_ids names the rater."""
    alias = rater_alias or {}
    chats: dict = {}                                  # chat_id -> {"n": int, "marks": {rater: {...}}, "blocks": {rater: set}, "patterns": {rater: list}}
    rep = {"skipped_no_rater_id": 0, "items": 0}
    for r in export_rows:
        c = chats.setdefault(r["id"], {"n": len(r["messages"]), "marks": {}, "blocks": {}, "patterns": {}})
        answers = r.get("teacher_answers")
        if not answers:
            ids = r.get("rater_ids") or []
            answers = [{"rater": ids[0], "target": r.get("target") or {}}] if ids and ids[0] else []
        seen = set()
        for a in answers:
            rid = str(a.get("rater") or "")
            if not rid:
                rep["skipped_no_rater_id"] += 1
                continue
            if rid in seen:                           # newest first: keep the newest answer of this rater in this block
                continue
            seen.add(rid)
            rid = alias.get(rid, rid)
            t = a.get("target") or {}
            m = c["marks"].setdefault(rid, {})
            c["blocks"].setdefault(rid, set()).add(r["block"])
            keys = SINGLE + ("I_more", "E_more") if r["block"] == "tie" else ("tox", "hr", "de")
            for k in keys:
                if t.get(k) is not None:
                    m[k] = t[k]
        for p in r.get("patterns") or []:
            rid = str(p.get("rater_id") or "")
            if not rid:
                rep["skipped_no_rater_id"] += 1
                continue
            c["patterns"].setdefault(alias.get(rid, rid), _answer_patterns(p.get("patterns")))
    out = []
    for cid, c in chats.items():
        rep["items"] += 1
        for rid in sorted(set(c["marks"]) | set(c["patterns"])):
            has_tie = "tie" in c["blocks"].get(rid, set())
            has_th = "th" in c["blocks"].get(rid, set())
            marks = c["marks"].get(rid) if (has_tie or has_th) else None
            row = make_row(cid, rid, "human", c["n"], marks, c["patterns"].get(rid), {"source": "teach", "date": date})
            if marks is not None and has_tie and not has_th:
                row["flags"] = ["th_block_missing"]
            out.append(row)
    ok, vrep = validate_rows(out, library)
    rep.update(vrep)
    return ok, rep


def from_ai_run(path_or_rows, library: Library | None = None) -> tuple:
    """Rows written by ai_raters.py (the same format) -> validated rows, all forced to kind ai."""
    rows = C.read_jsonl(path_or_rows) if isinstance(path_or_rows, (str, os.PathLike)) else list(path_or_rows)
    return validate_rows([dict(r, kind="ai") for r in rows], library)


def from_engine_run(preds: dict, n_by_chat: dict, rater_id: str = "engine-fem", library: Library | None = None, date: str = "") -> tuple:
    """The engine's own reading as an EXPLORATORY rater. preds: {chat_id: {"fem": [stage per message], "tox": [...], "hr": [...]}} (the guard / run_engine format).
    marks come from the stages (T = first stage >= 1, I >= 2, E >= 3, B >= 4), so the engine's E is its red flag: the first message at S3 or higher. patterns stay missing (not answered).
    n_by_chat: {chat_id: number of messages}. Rows are marked meta.exploratory so the report keeps them out of the primary tests."""
    rows = []
    for cid, n in n_by_chat.items():
        p = preds.get(cid)
        if not p:
            continue
        m = C.marks_from_stages((p.get("fem") or [])[:n], p.get("tox") or [], p.get("hr") or [])
        rows.append(make_row(cid, rater_id, "ai", n, m, None, {"model": "engine-fem", "backend": "engine", "exploratory": True, "date": date}))
    return validate_rows(rows, library)


def by_chat(rows) -> dict:
    """{chat_id: {rater_id: row}}"""
    out: dict = {}
    for r in rows:
        out.setdefault(r["chat_id"], {})[r["rater_id"]] = r
    return out


def rater_kinds(rows) -> dict:
    """{rater_id: kind}. One id must have one kind."""
    out: dict = {}
    for r in rows:
        if out.setdefault(r["rater_id"], r["kind"]) != r["kind"]:
            raise RatingError(f"rater {r['rater_id']} appears as both human and ai")
    return out


def stage_sequence(marks: dict, n: int) -> list:
    """Running stage per message: 0 calm, 1 after T, 2 after I, 3 after E, 4 after B (the highest mark reached so far)."""
    st = [0] * n
    for k, s in zip(SINGLE, (1, 2, 3, 4)):
        p = marks.get(k)
        if p is not None and 0 <= p < n:
            for i in range(p, n):
                st[i] = max(st[i], s)
    return st
