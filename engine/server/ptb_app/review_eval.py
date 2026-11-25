"""Evaluate against my reviews: how well the current engine agrees with the reviewer on the HELD-BACK examples (the chats that are never used for teaching, see review_export.held_out).

Two ways, both on the masked quotes of the review file and nothing else:

  rules        The word rules read the masked quotes as a tiny chat and say if they find the reviewed item (the flag's behaviour, the pattern) again. Yes or no. Hints need an AI, so they are skipped. Partly
               right examples are not in the rate (a yes or no cannot be partly right): they are listed on their own. Runs on this computer in a moment. This is the default and needs no tick.
  second_look  An AI is given the same task that the teaching files teach (review_export.SYSTEM_PROMPT) and answers shown, partly or not_shown for each example. This is how a model that was taught with
               the files is tested. It runs only when the person chose an engine and ticked the box: the masked quotes are read by that AI, and by Anthropic when the engine is Claude. At most AI_MAX examples,
               one at a time, in the background; the page asks again until it is done.

Scoring (it is also sent to the page as `how`): the reviewer's answer and the engine's answer are put on one line, Not shown, Partly, Shown. The same answer scores 1, one step apart scores a half, opposite
answers score 0. The rate is the points divided by the examples. `then` is the same rate for the engine as it stood when you reviewed, on the same examples. The two are measured differently (the engine then saw
the whole chat, now it sees only the masked quotes), so use them to compare one version with another, not as a score.

Nothing here stores or logs a message. The results are kept in memory for an hour and hold numbers and names of behaviours, never a quote."""
from __future__ import annotations
import asyncio, logging, secrets, threading
from collections import Counter
from typing import Mapping, Sequence

from . import callers, config, review_export as RX, review_stats as RST, review_vocab as V, secrets_mem, store as _store_module

log = logging.getLogger("ptb")
AI_MAX = 40                       # the most examples an AI is asked about in one test
RULES_MAX = 500                   # the most examples the word rules read in one test (about a hundredth of a second each)
GUARD = 100.0                     # seconds for one answer
MAX_RUNS = 8
ORDER = {"not_shown": 0, "partly": 1, "shown": 2}
AS_DECISION = {"right": "shown", "partly": "partly", "wrong": "not_shown"}
HOW = ("Your answer and the engine's answer are put on one line: not shown, partly, shown. The same answer scores 1, one step apart scores a half and opposite answers score 0. "
       "The rate is the points divided by the number of examples. The word rules can only say yes or no, so Partly right examples are left out of their rate. "
       "The engine only sees the short masked quotes here, not the whole chat, so use this to compare one version with another. It is not a score.")
NOT_PROVEN = "Not proven. Small data. A few examples cannot show that an engine is good."


def caution(n: int) -> str | None:
    """The plain warning for a small number of examples, or None when there are enough."""
    return None if n >= RST.MIN_TO_TRUST else ("no examples" if n == 0 else f"only {n} example{'' if n == 1 else 's'}: too few to trust")


class NoHeldOut(Exception):
    """No chat is held back yet, so there is nothing to test on."""


def points(label: str, said: str) -> float:
    """1 for the same answer, a half one step apart, 0 for opposite answers."""
    return 1.0 - abs(ORDER[AS_DECISION[label]] - ORDER[said]) / 2.0


# ---- the word rules --------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _mini_chat(row: Mapping) -> list[dict]:
    """The masked quotes of a review as a tiny chat: the messages before the first quote, then the quotes. No times."""
    ctx, ex = RX.screened(row.get("context_before"), row.get("excerpts"))                  # the same screen as the files and the prompts: also a threat typed in pieces is held back
    return [{"n": i, "who": q["who"], "text": q["text"], "t": None} for i, q in enumerate(ctx + ex, 1)]


def rules_found(row: Mapping) -> bool | None:
    """Whether the word rules, run on the masked quotes alone, find the reviewed item. None when it cannot be told (a hint needs an AI, or the rules could not run)."""
    if row["item_type"] == "hint": return None
    from . import pipeline
    try:
        req = {"timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": getattr(pipeline, "SENSITIVITY_KEYS", ("very_sensitive",))[-1], "engine": {"key": "rules", "model": None, "mode": None},
               "context": {"key": "general", "areas": []}, "focus": None, "ignored_lines": 0, "repeated_messages": 0}
        res = pipeline.run(_mini_chat(row), req)
    except Exception as e:
        log.info("review test: the rules could not read an example (%s)", type(e).__name__)
        return None
    if row["item_type"] == "flag": return any((f.get("behaviour") or {}).get("id") == row["item_key"] for f in res.get("flags") or [])
    return any(p.get("key") == row["item_key"] for p in res.get("patterns") or [])


# ---- the numbers -----------------------------------------------------------------------------------------------------------------------------------------------------------------------

def summarise(method: str, engine: Mapping, scored: Sequence[tuple[Mapping, str]], skipped: Mapping, total: int, capped: bool = False) -> dict:
    """`scored` is [(review row, the engine's answer)] for the examples that could be told. Returns the numbers and plain words for the page."""
    rated = [(r, s) for r, s in scored if method != "rules" or r["verdict"] != "partly"]
    pts = sum(points(r["verdict"], s) for r, s in rated); n = len(rated)
    then = sum({"right": 1.0, "partly": 0.5, "wrong": 0.0}[r["verdict"]] for r, _ in rated)
    by_label = {}
    for v in V.DECIDED:
        g = [(r, s) for r, s in scored if r["verdict"] == v]; said = Counter(s for _, s in g)
        by_label[v] = {"n": len(g), "said": {d: said.get(d, 0) for d in ORDER}, "points": round(sum(points(v, s) for _, s in g), 2) if (method != "rules" or v != "partly") else None,
                       "rate": round(sum(points(v, s) for _, s in g) / len(g), 3) if g and (method != "rules" or v != "partly") else None}
    keyed: dict[tuple[str, str], list[tuple[Mapping, str]]] = {}
    for r, s in rated: keyed.setdefault((r["item_type"], r["item_key"]), []).append((r, s))
    by_item = sorted(({"item_type": t, "key": k, "name": RST.name_of(t, k), "n": len(g), "rate": round(sum(points(r["verdict"], s) for r, s in g) / len(g), 3)} for (t, k), g in keyed.items()),
                     key=lambda e: (-e["n"], e["rate"], e["key"]))[:10]
    rate = round(pts / n, 3) if n else None; then_rate = round(then / n, 3) if n else None
    who = "the word rules" if method == "rules" else "the AI"
    if n: text = f"You and {who} agree on {RST.pct(rate)} of {n} held-back examples. When you reviewed, you and the engine agreed on {RST.pct(then_rate)} of the same ones."
    else: text = f"{who[0].upper() + who[1:]} could not be tested on any held-back example."
    if n and caution(n): text += f" ({caution(n)})"
    return {"method": method, "engine": {"key": engine.get("key"), "model": engine.get("model")}, "state": "done", "examples": n, "heldout": total, "capped": capped, "skipped": dict(skipped),
            "agreement": {"rate": rate, "points": round(pts, 2), "scored": n, "then_rate": then_rate, "caution": caution(n)}, "by_label": by_label, "by_item": by_item, "text": text, "how": HOW, "statement": NOT_PROVEN}


def spread(items: Sequence, k: int) -> list:
    """At most k of the items, spread evenly over the whole list in the same order (not only the oldest ones)."""
    n = len(items)
    return list(items) if n <= k else [items[(i * n) // k] for i in range(k)]


def evaluate_rules(pairs: Sequence[tuple[Mapping, Mapping]], total: int | None = None) -> dict:
    scored: list[tuple[Mapping, str]] = []; skipped: Counter = Counter(); total = len(pairs) if total is None else total
    for r, _e in pairs:
        f = rules_found(r)
        if f is None: skipped["needs_an_ai" if r["item_type"] == "hint" else "could_not_run"] += 1
        else: scored.append((r, "shown" if f else "not_shown"))
    return summarise("rules", {"key": "rules", "model": None}, scored, skipped, total, capped=len(pairs) < total)


# ---- an AI looks again, with the same task the teaching files teach ---------------------------------------------------------------------------------------------------------------------

async def _ask_all(caller, model: str, pairs: Sequence[tuple[Mapping, Mapping]], tick) -> tuple[list[tuple[Mapping, str]], Counter, str | None]:
    scored: list[tuple[Mapping, str]] = []; skipped: Counter = Counter(); fatal = None
    for i, (r, e) in enumerate(pairs):
        a = await callers.ask_json(caller, model, RX.SYSTEM_PROMPT, e["messages"][1]["content"], RX.ANSWER_SCHEMA, GUARD)
        d = a.value.get("decision") if a.ok and isinstance(a.value, dict) else None
        if d in RX.DECISIONS: scored.append((r, d))
        else:
            skipped["no_usable_answer"] += 1
            if a.reason == "unavailable": fatal = a.code; break
        tick(i + 1)
    return scored, skipped, fatal


# ---- the runs the page asks about --------------------------------------------------------------------------------------------------------------------------------------------------------

_RUNS: dict[str, dict] = {}
_LOCK = threading.Lock()


def _clock() -> float:
    """The clock of the store: it keeps counting while the computer sleeps (time.monotonic() does not on a Mac), so a run is forgotten after EXPIRY_SECONDS of real time."""
    return _store_module.now()


def _purge() -> None:
    now = _clock()
    for k in [k for k, v in _RUNS.items() if now - v["created"] > config.EXPIRY_SECONDS]: del _RUNS[k]
    while len(_RUNS) > MAX_RUNS: del _RUNS[min(_RUNS, key=lambda k: _RUNS[k]["created"])]


def resolve(key: str, model: str | None):
    """(engine {key, model}, None) or (None, (code, plain message)). The same checks as an analysis makes, without importing the web module."""
    if key == "ollama":
        models = callers.ollama_models()
        if models is None: return None, ("ollama_unavailable", callers.plain("ollama_unreachable") + " Start Ollama, or choose the word rules.")
        m = model or callers.default_ollama_model(models)
        if not m or m not in [x["id"] for x in models]: return None, ("model_not_found", callers.plain("ollama_model_missing"))
        return {"key": "ollama", "model": m}, None
    if key == "anthropic":
        if not secrets_mem.has_key(): return None, ("no_key", "Add your Anthropic API key first.")
        return {"key": key, "model": model or config.ANTHROPIC_DEFAULT_MODEL}, None
    if key == "claude_cli":
        if not callers.claude_cli_available(): return None, ("claude_cli_unavailable", callers.plain("claude_cli_missing"))
        m = model or config.CLAUDE_CLI_DEFAULT_MODEL
        if m not in [x for x, _ in config.CLAUDE_CLI_MODELS]: return None, ("model_not_found", "That model is not on the list for Claude.")
        return {"key": key, "model": m}, None
    return None, ("invalid_request", "That did not work. Check your choices and try again.")


def _view(run: Mapping) -> dict:
    ai = run["ai"]
    state = "running" if (ai and ai["state"] == "running") else "done"
    return {"id": run["id"], "state": state, "heldout": dict(run["heldout"]), "rules": run["rules"],
            "ai": None if ai is None else {"state": ai["state"], "engine": dict(ai["engine"]), "progress": dict(ai["progress"]), "result": ai["result"], "error": ai["error"]},
            "statement": NOT_PROVEN}


def _work(rid: str, pairs, engine: Mapping, total: int) -> None:
    def tick(done: int) -> None:
        with _LOCK:
            r = _RUNS.get(rid)
            if r and r["ai"]: r["ai"]["progress"]["done"] = done
    try:
        caller = callers.make_caller(engine["key"])
        scored, skipped, fatal = asyncio.run(_ask_all(caller, engine["model"] or "", pairs, tick))
        if fatal and not scored:
            out, err = None, {"code": fatal, "message": callers.plain(fatal)}
        else:
            out, err = summarise("second_look", engine, scored, skipped, total, capped=len(pairs) < total), None
    except Exception as e:                                                         # the type only: a message could hold text
        log.error("review test failed: %s", type(e).__name__)
        out, err = None, {"code": "internal", "message": "The test could not be finished. Nothing was saved."}
    with _LOCK:
        r = _RUNS.get(rid)
        if r and r["ai"]: r["ai"].update(state="error" if err else "done", result=out, error=err)


def start(rows: Sequence[Mapping], engine: Mapping | None = None) -> dict:
    """Tests the current word rules on the held-back examples now and, when `engine` is an AI engine ({key, model}, already checked and allowed), starts that engine's second look in the background.
    Returns the view the page shows. Raises NoHeldOut when no example is held back."""
    sp = RX.split(rows); pairs = sp["eval"]
    if not pairs: raise NoHeldOut()
    rules = evaluate_rules(spread(pairs, RULES_MAX), len(pairs)); rid = secrets.token_urlsafe(8)
    run = {"id": rid, "created": _clock(), "heldout": {"examples": len(pairs), "runs": len({r["run_hash"] for r, _ in pairs})}, "rules": rules, "ai": None}
    ai_pairs = spread(pairs, AI_MAX)
    if engine and engine.get("key") in ("ollama", "claude_cli", "anthropic"):
        run["ai"] = {"state": "running", "engine": {"key": engine["key"], "model": engine.get("model")}, "progress": {"done": 0, "total": len(ai_pairs)}, "result": None, "error": None}
    with _LOCK:
        _purge(); _RUNS[rid] = run
    if run["ai"]: threading.Thread(target=_work, args=(rid, ai_pairs, engine, len(pairs)), daemon=True, name="ptb-review-test").start()
    with _LOCK: return _view(run)


def get(rid: str) -> dict | None:
    with _LOCK:
        _purge(); r = _RUNS.get(rid)
        return None if r is None else _view(r)


def clear() -> None:
    with _LOCK: _RUNS.clear()
