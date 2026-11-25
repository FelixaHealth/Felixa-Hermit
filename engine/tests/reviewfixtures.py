"""Helpers for the review tests. Synthetic text only: nothing here is a real chat.

`secret_chat()` is the sample chat of the app with things in it that must NEVER reach the review file: an email address, a phone number, a link, a handle, the name of a third person, a message with words about
danger and a pasted block, put where the review of a flag will quote them or show them as context. `finished_job()` registers it as an upload and runs the word rules on it, as a finished job of the server.
`seed()` saves made-up reviews straight into the review file (consent given), to test counts, the held-back split and the export."""
from __future__ import annotations
import json
from pathlib import Path

from ptb_app import parsing, pipeline, review_store as RS
from ptb_app.store import store as jobs

SAMPLE = Path(__file__).resolve().parent.parent / "server" / "ptb_app" / "sample_chat.txt"
NAMES = ("Marcus", "Priya", "Dana")
SECRETS = {
    "email": "marcus.webb@example.com", "phone": "555-123-4567", "link": "private.example.org", "handle": "marcuswebb", "third": "Kenji",
    "danger": "watch your back", "pasted": "THE PASTED ARTICLE SAYS SOMETHING LONG",
}
DANGER_LINE = "so you had better watch your back."
PASTED_LINE = SECRETS["pasted"]


def request(**over) -> dict:
    r = {"timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": {"key": "rules", "model": None, "mode": None}, "context": {"key": "general", "areas": []},
         "focus": None, "ignored_lines": 0, "repeated_messages": 0}
    r.update(over); return r


def secret_chat() -> list[dict]:
    """The sample chat as messages, with secrets in it. Message 4 is a danger line and message 5 a pasted block: they come right before message 6, the first quote of the first flag."""
    msgs = [dict(m, n=i) for i, m in enumerate(parsing.parse(SAMPLE.read_bytes(), "s.txt").messages, 1)]
    by = {m["n"]: m for m in msgs}
    by[4]["text"] = "Come on Priya. After all I've done for you, you owe me this, " + DANGER_LINE
    by[5]["text"] = PASTED_LINE + " " + by[5]["text"]; by[5]["pasted"] = True
    by[6]["text"] += f" Email {SECRETS['email']} or call {SECRETS['phone']}."
    by[14]["text"] += f" See https://{SECRETS['link']}/doc/77 and ping @{SECRETS['handle']}. {SECRETS['third']} agrees with me."
    return msgs


def finished_job(messages: list[dict] | None = None, **req) -> tuple[str, str, dict]:
    """(upload id, job id, result) of a finished run of the word rules over the messages, registered in the server's in-memory store like a real one."""
    msgs = messages if messages is not None else secret_chat()
    uid = jobs.add_upload("synthetic.txt", "whatsapp", msgs)
    jid = jobs.new_job(uid)
    result = pipeline.run(msgs, request(**req))
    jobs.finish(jid, result)
    return uid, jid, result


def first_flag(result: dict) -> dict:
    return next(f for f in result["flags"] if f["behaviour"]["id"] == "F01")


def first_pattern(result: dict, key: str = "guilt_cycle") -> dict:
    return next(p for p in result["patterns"] if p["key"] == key)


def body(job_id: str, item_type: str, item: dict | None = None, verdict: str = "right", reasons=("quote_shows_it",), **over) -> dict:
    """A POST /api/review body for an item of a result."""
    b = {"job_id": job_id, "item_type": item_type, "verdict": verdict, "reasons": list(reasons)}
    if item_type == "flag": b.update(item_key=item["behaviour"]["id"], item_ref=item["key"])
    elif item_type == "pattern": b.update(item_key=item["key"], item_ref=item["uid"])
    else: b.update(item_key=item["category_key"])
    b.update(over); return b


def record(i: int = 0, verdict: str = "right", reasons=("quote_shows_it",), item_type: str = "flag", item_key: str = "F01", engine=None, level: int = 3, quotes=None, context=None, ref=None, versions=None) -> dict:
    """A review record as the store takes it: made-up masked quotes, no names."""
    quotes = quotes if quotes is not None else [{"who": "P1", "text": f"Quote {i} a. If you cared you would do it now."}, {"who": "P1", "text": f"Quote {i} b. After all I did for you, you owe me."}]
    ctx = context if context is not None else [{"who": "P2", "text": f"Context {i}. I said I could not this week."}]
    return {"reviewer": "Me", "item_type": item_type, "item_key": item_key, "item_ref": ref or f"ref{i}", "engine": engine or {"key": "rules", "model": None, "mode": None},
            "versions": versions or {"app": "t", "engine": "e1", "cues": "c1", "risk": "r1"}, "engine_level": level, "engine_confidence": 0.8, "engine_band": "likely", "verdict": verdict,
            "reasons": list(reasons), "excerpts": quotes, "context_before": ctx, "roles": {"actor": "P1", "target": "P2"} if item_type == "flag" else None}


def seed(runs: int = 40, per_run: int = 1, verdicts=("right", "partly", "wrong"), prefix: str = "run", engine=None, item_key: str = "F01", item_type: str = "flag") -> list[dict]:
    """Saves runs x per_run made-up reviews (consent given). Each run is a made-up chat that is only a name for the hash. Returns the saved rows. Verdicts go round in turn."""
    from ptb_app import review_vocab as V
    rows = []
    for r in range(runs):
        for k in range(per_run):
            i = r * per_run + k; v = verdicts[i % len(verdicts)]
            why = [V.REASONS[v][i % len(V.REASONS[v])][0]]
            saved, _ = RS.store.save(record(i, v, why, item_type=item_type, item_key=item_key, engine=engine, ref=f"{prefix}{r}-{k}"), f"{prefix}-{r}".encode(), consent=True)
            rows.append(saved)
    return rows


def db_text() -> str:
    """Everything the review file holds, as one text (every column of every row, and the raw bytes), to look for what must not be there."""
    import sqlite3
    p = RS.db_path()
    if not p.exists(): return ""
    raw = p.read_bytes().decode("latin-1")
    con = sqlite3.connect(str(p)); out = []
    try:
        for t in ("reviews", "meta"): out += [json.dumps(list(r), default=str) for r in con.execute(f"SELECT * FROM {t}")]
    finally: con.close()
    return raw + "\n" + "\n".join(out)
