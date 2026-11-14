"""Teaching files from Empathy: the second kind of the teaching export (tracks_teach.KINDS["empathy"]). The Empathy reading is a pass of its own (empathy_ai.py): Claude, the stronger model, tags MESSAGES by their wording
(ten tags: five care tags, distress, four failures). This module keeps what that pass read, lets a person check some of it, and turns it into the same chat-format examples as the Tracks kind, to fine-tune the local model.
Nothing here trains a model, downloads anything or sends anything anywhere, and nothing is written to disk before the export (tracks_teach.write).

The slot (tracks_teach.capture) holds this part as slot["emp"], in memory beside the job, for as long as the job lives (one hour at most):
  msgs      the messages the Empathy pass read and the 3 lines before each, MASKED exactly as for the Tracks (the review masker built from the messages of this run; a message set aside is only "[message withheld]", a pasted
            block only "[pasted text]"); never the raw text
  tags      {message number: the tags the AI gave it}
  answers   {message number: right | wrong | not_sure | add} (what a person checked), and added {message number: the tag the person added}
  moments   the moments of distress and the reply that decided each (empathy_read.pair_distress), numbers only, for the sample a person is asked to check

The examples are EXACTLY what the app sends to a model: system = empathy_ai.system_prompt(), user = empathy_ai.user_prompt(lines, lo, hi), and the assistant part is the compact JSON {"seen": hi, "r": [{"n": n, "t": [tags]}]} in
the order of empathy_ai.TAGS, one entry for every numbered line shown from the first to the last message to read ("t" is [] for none). Every answer is read back through empathy_ai.validate and must give exactly the tags
that were meant, else the window is left out. empathy_ai.py is never edited here.

What a person's answer does to the label of ONE message: Right keeps all its tags; Wrong removes all its tags; Add keeps the AI's tags and puts one more tag, the one they picked, on the message (the AI missed it; on a message the AI gave no tag it is the only tag); Not sure drops the whole window from the files
(train, valid and eval). Right and Wrong count in "you agreed with X of Y readings you checked", for each group the message's tags belong to (care, failure, distress), from MIN_TO_SHOW checked readings.

The tags describe the WORDING of messages. They are not about a person, and nothing here is proven."""
from __future__ import annotations
import hashlib, json, random
from collections import Counter
from typing import Any, Mapping, Sequence

from . import empathy_ai as E, empathy_read as R, tracks_teach as TT

TASK = "empathy"
LABEL = "Empathy"
LINES_BEFORE = 2                          # the lines shown above a message in the check
CHECK_FAILURE, CHECK_CARE, CHECK_DISTRESS, CHECK_UNTAGGED = 20, 12, 5, 10         # the sample a person is asked to check: every failure first (up to 20), some care, some moments of distress with the reply that decided them, some with no tag
MIN_TO_SHOW = TT.MIN_TO_SHOW
GROUPS = ("care", "failure", "distress")
GROUP_NAMES = {"care": "Care", "failure": "Failures", "distress": "Distress"}
TAG_NAMES = {"recognition": "Emotional recognition", "perspective": "Perspective-taking", "validation": "Emotional validation", "concern": "Concern", "support": "Support", "distress": "Shows distress",
             "failure:dismiss": "Dismissing", "failure:mock": "Mocking", "failure:minimize": "Minimizing", "failure:exploit": "Exploiting"}
ANSWERS = TT.ANSWERS


def sub(chat: Mapping) -> dict | None:
    """The Empathy part of a slot, or None."""
    e = chat.get("emp")
    return e if isinstance(e, dict) else None


def present(chat: Mapping) -> bool:
    return sub(chat) is not None


def group_of(tags: Sequence[str]) -> list[str]:
    """The groups a message belongs to, for the agreement: care (any care tag), failure (any failure), distress."""
    return [g for g, yes in (("care", R.is_care(tags)), ("failure", R.is_failure(tags)), ("distress", R.DISTRESS in tags)) if yes]


def tag_info(tag: str) -> dict:
    return {"key": tag, "name": TAG_NAMES.get(tag, tag)}


def tag_list() -> list[dict]:
    """The ten tags with the owner's plain names and their group, in the fixed order."""
    return [{**tag_info(t), "group": ("distress" if t == R.DISTRESS else "failure" if t in R.FAILURES else "care")} for t in E.TAGS]


# ---- the slot ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def capture(prepared: Sequence[Mapping], ai, mask) -> dict | None:
    """The Empathy part of the slot of a finished run (None when the pass read nothing). `ai` is the Outcome of ai_run; `mask` the review masker of the run (tracks_teach.make_masker)."""
    got = E.put_together(ai.empathy_found) if ai.empathy_found else None
    if not got or not got["read"]: return None
    read = set(got["read"]); msgs = TT.kept_messages(prepared, read, mask, E.readable)
    tags = {n: tuple(t) for n, t in R.tags_by_message(prepared, got["tags"], read).items()}
    moments = [{"n": x["n"], "reply": (x["reply"]["i"] if x["reply"] is not None else None), "outcome": x["outcome"]} for x in R.pair_distress(prepared, tags, read)]
    seed = hashlib.sha256(repr((len(msgs), sorted(read)[:50], sorted(tags)[:50], id(msgs))).encode()).hexdigest()[:16]
    return {"msgs": msgs, "tags": tags, "answers": {}, "added": {}, "moments": moments, "seed": seed, "windows_read": int((getattr(ai, "empathy_info", None) or {}).get("windows", 0))}


def read_numbers(chat: Mapping) -> set[int]:
    e = sub(chat)
    return {m["i"] for m in e["msgs"] if m["read"]} if e else set()


# ---- labels -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def tags_of(chat: Mapping, n: int) -> tuple[str, ...]:
    """The tags of message n after the person's check, in the fixed order, at most four: Right keeps the AI's tags, Wrong removes them all, Add keeps them and puts the tag the person picked with them."""
    e = sub(chat); a = (e.get("answers") or {}).get(n)
    if a == "wrong": return ()
    base = tuple((e.get("tags") or {}).get(n, ()))
    if a == "add" and (e.get("added") or {}).get(n) in E.TAGS: base = base + (e["added"][n],)
    return R.clean_tags(base)


def not_sure_numbers(chat: Mapping) -> set[int]:
    e = sub(chat)
    return {n for n, a in (e.get("answers") or {}).items() if a == "not_sure"} if e else set()


def checked_numbers(chat: Mapping) -> set[int]:
    e = sub(chat)
    return {n for n, a in (e.get("answers") or {}).items() if a in ("right", "wrong", "add")} if e else set()


def checked_count(chat: Mapping) -> int:
    return len(checked_numbers(chat))


def answer_values(chat: Mapping) -> list[str]:
    e = sub(chat)
    return list((e.get("answers") or {}).values()) if e else []


# ---- windows and examples -------------------------------------------------------------------------------------------------------------------------------------------------------------------

def windows(chat: Mapping, budget: int = E.CHARS["ollama"]) -> list[dict]:
    """The windows for the local model's budget: [{"msgs": the lines shown, "read": numbers to read}]. Every read message is in exactly one window. They may differ from the windows Claude read: tags are per message."""
    e = sub(chat); out = []
    if e is None: return out
    for seg in TT._segments(e["msgs"]):
        for w in E.make_windows([TT._pseudo(m) for m in seg], budget=budget):
            out.append({"msgs": [seg[x] for x in w["shown"]], "read": [seg[x]["i"] for x in w["read"]]})
    return out


def answer_json(chat: Mapping, sw: Mapping) -> str:
    """The assistant part: compact JSON in the app's own order, one entry for every numbered line shown from the first to the last message to read, no tag for a line that is not read."""
    lo, hi = min(sw["read"]), max(sw["read"]); r = []
    for x in sw["lines"]:
        if x["n"] < lo or x["n"] > hi: continue
        r.append({"n": x["n"], "t": list(tags_of(chat, x["n"])) if x["read"] else []})
    return json.dumps({"seen": hi, "r": r}, separators=(",", ":"))


def example(chat: Mapping, sw: Mapping, idx: int, drops: Counter) -> dict | None:
    """One chat-format example from a screened window, or None (counted in `drops`): the answer must read back to exactly the tags that were meant through empathy_ai.validate, and the example must fit the sequence length."""
    lo, hi = min(sw["read"]), max(sw["read"])
    lines = [(x["n"], x["who"], x["text"]) for x in sw["lines"]]
    system = E.system_prompt(); user = E.user_prompt(lines, lo, hi); ans = answer_json(chat, sw)
    want = {n: tags_of(chat, n) for n in sw["read"]}
    try:
        read, got = E.validate(json.loads(ans), sw["read"])
        if read != set(sw["read"]) or any(tuple(got.get(n, ())) != want[n] for n in sw["read"]):
            drops["round_trip"] += 1; return None
    except Exception:
        drops["round_trip"] += 1; return None
    if (len(system) + len(user) + len(ans)) / TT.CHARS_PER_TOKEN > TT.MAX_TOKENS: drops["too_long"] += 1; return None
    e = sub(chat); persons = sum(1 for n in sw["read"] if (e.get("answers") or {}).get(n) in ("right", "wrong", "add"))
    marks = {t: sum(1 for n in sw["read"] if t in want[n]) for t in E.TAGS}; code8 = str(chat["code"])[:8]
    return {"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}, {"role": "assistant", "content": ans}],
            "meta": {"id": f"{code8}-e{idx}", "chat": code8, "kind": TASK, "task": TASK, "keys": list(E.TAGS), "label": "model+person" if persons else chat.get("source", "model"), "marks": marks,
                     "teacher": chat.get("teacher"), "prompt": E.PROMPT_SHA, "system": hashlib.sha256(system.encode()).hexdigest()[:16], "format": TT.FORMAT},
            "_quotes": [x["text"] for x in sw["lines"]], "_marks": marks, "_persons": persons}


def prompt_info(chats: Sequence[Mapping]) -> dict:
    return {"hash": {"empathy_ai": E.PROMPT_SHA}, "system": {"empathy": hashlib.sha256(E.system_prompt().encode()).hexdigest()[:16]}}


# ---- the check --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def rows_for(chat: Mapping) -> list[tuple[int, str]]:
    """Which messages a person is asked about: every message with a failure tag first (up to CHECK_FAILURE), then a few moments of distress with the reply that decided each, then a sample of messages with a care tag,
    then a sample of messages with no tag at all to find misses. [(message number, why)]. The sample is the same every time for one run (its seed). The page is not told why."""
    e = sub(chat)
    if e is None: return []
    tags = e["tags"]; read = sorted(m["i"] for m in e["msgs"] if m["read"]); have = set(read); rng = random.Random(f"{e['seed']}:rows"); seen: set[int] = set(); out: list[tuple[int, str]] = []
    pick = lambda xs, k: sorted(rng.sample(xs, min(k, len(xs))))

    def add(ns: Sequence[int], why: str) -> None:
        for n in ns:
            if n not in seen: seen.add(n); out.append((n, why))
    add(pick([n for n in read if R.is_failure(tags.get(n, ()))], CHECK_FAILURE), "failure")
    decided = [x for x in e["moments"] if x["outcome"] in ("care", "failure") and x["reply"] is not None and x["n"] in have and x["reply"] in have]
    for x in sorted(rng.sample(decided, min(CHECK_DISTRESS, len(decided))), key=lambda x: x["n"]): add([x["n"], x["reply"]], "distress")
    add(pick([n for n in read if R.is_care(tags.get(n, ()))], CHECK_CARE), "care")
    add(pick([n for n in read if not tags.get(n)], CHECK_UNTAGGED), "untagged")
    return out


def allowed(chat: Mapping, n: int, answer: str, tag: str | None = None) -> bool:
    """A message with tags can be Right, Wrong, Not sure, or Add with a tag the AI missed (one that is not on it yet, and only while it has fewer than four); a message with no tag can be Not sure, or Add. Only a message the AI read.
    A tag goes with Add and only with Add."""
    e = sub(chat)
    if e is None or n not in {m["i"] for m in e["msgs"] if m["read"]}: return False
    have = tuple(e["tags"].get(n, ()))
    if answer == "add": return tag in E.TAGS and tag not in have and len(have) < E.MAX_TAGS
    if tag is not None: return False
    return answer == "not_sure" or (answer in ("right", "wrong") and bool(have))


def window_of(chat: Mapping, n: int, cache: dict) -> dict | None:
    """The screened window that has message n to read (cached in `cache`)."""
    if "wins" not in cache:
        cache["wins"] = windows(chat); cache["at"] = {i: w for w, win in enumerate(cache["wins"]) for i in win["read"]}; cache["done"] = {}; cache["share"] = TT.new_share()
    w = cache["at"].get(n)
    if w is None: return None
    if w not in cache["done"]: cache["done"][w] = TT.screen(cache["wins"][w], cache["share"])
    return cache["done"][w]


def row_view(chat: Mapping, n: int, cache: dict) -> dict | None:
    """One row for the page: the masked lines as they would be written (LINES_BEFORE before, then the message), its tags with the plain names, and what the person answered (with the tag they added). For a moment of distress that a reply decided, the
    reply too (its masked line and its tags). None when the screen holds the message back (it would not be written, so it is not asked about)."""
    e = sub(chat); sw = window_of(chat, n, cache)
    if e is None or sw is None: return None
    lines = sw["lines"]; at = next((i for i, x in enumerate(lines) if x["n"] == n), None)
    if at is None or lines[at]["held"] or not lines[at]["read"]: return None
    tags = list(e["tags"].get(n, ())); a = (e.get("answers") or {}).get(n)
    out = {"n": n, "tagged": bool(tags), "tags": [tag_info(t) for t in tags], "before": [{"n": x["n"], "who": x["who"], "text": x["text"]} for x in lines[max(0, at - LINES_BEFORE):at]],
           "who": lines[at]["who"], "text": lines[at]["text"], "answer": a, "added": (e.get("added") or {}).get(n) if a == "add" else None}
    moment = next((x for x in e["moments"] if x["n"] == n and x["reply"] is not None and x["outcome"] in ("care", "failure")), None)
    if moment is not None:
        rsw = window_of(chat, moment["reply"], cache); rl = next((x for x in rsw["lines"] if x["n"] == moment["reply"]), None) if rsw else None
        if rl is not None and not rl["held"] and rl["read"]:
            out["reply"] = {"who": rl["who"], "text": rl["text"], "tags": [tag_info(t) for t in e["tags"].get(moment["reply"], ())]}
    return out


def agreement(chat: Mapping) -> dict:
    """For each group, "You agreed with X of Y readings you checked" from MIN_TO_SHOW checked readings, else None. A reading is one checked message in one group its tags belong to; Right counts as agreed, Wrong as not, Not sure
    and Add are left out. It never says accuracy."""
    e = sub(chat); agreed: Counter = Counter(); of: Counter = Counter()
    for n, a in (e.get("answers") or {}).items():
        if a not in ("right", "wrong"): continue
        for g in group_of(e["tags"].get(n, ())):
            of[g] += 1; agreed[g] += 1 if a == "right" else 0
    return {g: ({"agreed": agreed[g], "of": of[g], "text": f"You agreed with {agreed[g]} of {of[g]} readings you checked."} if of[g] >= MIN_TO_SHOW else None) for g in GROUPS}


def status_of(chat: Mapping) -> dict | None:
    """What the page shows before anything is checked: the messages and the tags in numbers, what was checked, the agreement per group, and the ten tags with their names (for the Add choice)."""
    e = sub(chat)
    if e is None: return None
    c = Counter((e.get("answers") or {}).values())
    return {"name": LABEL, "messages": sum(1 for m in e["msgs"] if m["read"]), "marks": len(e["tags"]), "checked": {a: c.get(a, 0) for a in ANSWERS}, "asked": len(rows_for(chat)),
            "agreement": agreement(chat), "group_names": dict(GROUP_NAMES), "tags": tag_list()}


def set_answer(chat: dict, n: int, answer: str | None, tag: str | None = None) -> None:
    with TT._LOCK:
        e = chat["emp"]
        if answer is None: e["answers"].pop(n, None); e["added"].pop(n, None)
        else:
            e["answers"][n] = answer
            if answer == "add" and tag in E.TAGS: e["added"][n] = tag
            else: e["added"].pop(n, None)


def sample_text(chat: Mapping, count: int = 3) -> list[dict]:
    """Up to `count` windows, as they would be written (the lines and the answer), for the person to look at before the export. Chosen with the seed of the run."""
    wins = windows(chat); rng = random.Random(f"{sub(chat)['seed']}:sample"); share = TT.new_share(); out = []
    for i in rng.sample(range(len(wins)), min(len(wins), count * 3)):
        sw = TT.screen(wins[i], share)
        if sw is None: continue
        out.append({"lines": [{"n": x["n"], "who": x["who"], "text": x["text"]} for x in sw["lines"]], "answer": answer_json(chat, sw)})
        if len(out) >= count: break
    return out


TT.register(TASK, {"label": LABEL, "present": present, "windows": windows, "screen": TT.screen, "example": example, "answer": answer_json, "guide": TT.guide, "unsure": not_sure_numbers, "checked": checked_numbers,
                   "checked_count": checked_count, "prompt": prompt_info, "answer_values": answer_values, "capture": capture, "read_numbers": read_numbers, "tags": E.TAGS})
