"""Safety, read by a local model on demand: coercion (the twelve alerts FBI-001 to FBI-012) and violence and hate (V01 to V07, H01 to H08). The model only extracts acts from a closed list (felixa_safety/coercion.py); code proves each fact and decides which alert it can be.
The machine's own Ollama is the default. The person may instead choose their Claude login (claude_cli) after ticking that the text may go to Anthropic; no other cloud engine is used. Every prompt goes through callers._outgoing like every other pass (contact details hidden). The person starts it,
sees how long it will take, and can stop it. Nothing is stored or logged; the answer is held for a person like every Safety match."""
from __future__ import annotations
import re
import time
from collections import Counter
from typing import Callable, Mapping, Sequence

from . import callers, hints, tracks_ai
from .felixa_safety import coercion as C, hate as H

WINDOW, LEAD, CHARS = 14, 3, 6000          # measured on made-up chats: a smaller window reads more carefully than the 30 of the Tracks
CALL_GUARD = hints.CALL_GUARD
QUOTE_CHARS = 240
WITHHELD = "Set aside: words about danger. They are not shown here. Read them in your own chat."
# seconds for each message on this kind of Mac, measured with made-up chats of 47 and 50 messages (7b 0.4, 14b 0.7, 32b 2.3); a larger model than 32b is guessed at 3.5
SECONDS = ((7.5, 0.4), (15, 0.7), (35, 2.3), (1e9, 3.5))


def size_of(model: str) -> float:
    m = re.search(r"(\d+(?:\.\d+)?)\s*b\b", str(model).lower())
    return float(m.group(1)) if m else 14.0


def seconds_per_message(model: str) -> float:
    s = size_of(model)
    return next(v for lim, v in SECONDS if s <= lim)


def advice(model: str) -> str:
    s = size_of(model)
    return "Fast, but noisier" if s < 10 else "Recommended" if s < 20 else "More careful, slower"


def _text(m: Mapping) -> str:
    if m.get("contact") or m.get("block"): return ""
    if m.get("pasted"): return "[pasted text]"
    return str(m.get("text") or "")


def _lines(prepared: Sequence[Mapping], win: Mapping) -> list[tuple[int, str, str]]:
    num = {m.get("src_id"): m["i"] for m in prepared if m.get("src_id")}; shown = {prepared[k]["i"] for k in win["shown"]}; out = []
    for k in win["shown"]:
        m = prepared[k]; rp = num.get(m.get("reply_to")); t = _text(m) or "[message withheld]"
        out.append((m["i"], m["label"], f"{t} (answers [{rp}])" if rp in shown else t))
    return out


def windows(prepared: Sequence[Mapping]) -> list[dict]:
    # a message set aside for words about danger is read here too (Safety is the process that reads them): the windows are made as if none was set aside
    return tracks_ai.make_windows([{**m, "hand": False} for m in prepared], size=WINDOW, lead=LEAD, budget=CHARS)


PASSES = ("coercion", "hate")
PASS_WORDS = {"coercion": "Coercion", "hate": "Violence and hate"}


def _context(prepared: Sequence[Mapping], n: int, before: int = 4, after: int = 1) -> list[tuple[int, str, str]]:
    idx = next((k for k, m in enumerate(prepared) if m["i"] == n), None)
    if idx is None: return []
    return [(prepared[k]["i"], prepared[k]["label"], _text(prepared[k]) or "[message withheld]") for k in range(max(0, idx - before), min(len(prepared), idx + after + 1))]


async def read(prepared: Sequence[Mapping], caller, model: str, progress: Callable[[int, int], None] | None = None, passes: Sequence[str] = PASSES) -> dict:
    """{"matches", "held", "messages", "windows", "failed", "seconds", "model", "passes", "stats"}. A window that fails never stops the others (its messages are simply not read). Violence and hate get a second reading
    for every candidate: a black flag needs the proof AND the model's "yes" on the second look."""
    t0 = time.monotonic(); passes = [p for p in PASSES if p in set(passes)] or ["coercion"]; wins = windows(prepared); text_of = {m["i"]: _text(m) for m in prepared}; speaker_of = {m["i"]: m["label"] for m in prepared}
    mods = {"coercion": C, "hate": H}; facts: dict[str, list] = {p: [] for p in passes}; seen: set = set(); failed = 0; stats: dict = {}
    total = len(wins) * len(passes); done = 0
    for k, win in enumerate(wins):
        nums = [prepared[i]["i"] for i in win["read"]]
        if not nums: done += len(passes); continue
        for p in passes:
            if progress: progress(done, total)
            mod = mods[p]
            a = await callers.ask_json(caller, model, mod.system_prompt(), tracks_ai.user_prompt(_lines(prepared, win), min(nums), max(nums)), mod.SCHEMA, CALL_GUARD); done += 1
            if not a.ok: failed += 1; stats[a.reason or "failed"] = stats.get(a.reason or "failed", 0) + 1; continue
            for f in mod.verify(a.value, nums, text_of, speaker_of, stats):
                key = (p, f["n"], f["act"])
                if key not in seen: seen.add(key); facts[p].append(f)
    confirmed: set = set()
    if "hate" in passes:
        total += len(facts["hate"])
        for f in facts["hate"]:
            if progress: progress(done, total)
            a = await callers.ask_json(caller, model, H.confirm_prompt(), H.confirm_user(_context(prepared, f["n"]), f), None, CALL_GUARD); done += 1
            if a.ok and H.confirmed(a.value): confirmed.add((f["n"], f["act"]))
            else: stats["not_confirmed"] = stats.get("not_confirmed", 0) + 1
    if progress: progress(total, total)
    matches = C.findings(facts["coercion"], text_of, speaker_of, model) if "coercion" in passes else []
    if "hate" in passes: matches += H.findings(facts["hate"], confirmed, text_of, speaker_of, model)
    meta = {m["i"]: {"speaker": m["label"], "t": m.get("t")} for m in prepared}; hand = {m["i"] for m in prepared if m.get("hand")}
    used = sorted({n for x in matches for n in x["messages"]})
    messages = {str(n): {"speaker": meta[n]["speaker"], "t": meta[n]["t"], "quote": WITHHELD if n in hand else text_of.get(n, "")[:QUOTE_CHARS]} for n in used if n in meta}
    held = [{"n": x["messages"][-1], "match": x["id"], "detector": "AI", "status": x["status"], "t": meta[x["messages"][-1]]["t"], "kind": x.get("kind", "coercion")} for x in matches
            if (x.get("alert_id") in ("FBI-001",) and x["status"] in ("urgent_human_review", "concerning_pattern")) or x.get("black")]
    return {"matches": matches, "held": held, "messages": messages, "windows": len(wins), "failed": failed, "seconds": round(time.monotonic() - t0, 1), "model": model, "passes": passes, "stats": stats}
