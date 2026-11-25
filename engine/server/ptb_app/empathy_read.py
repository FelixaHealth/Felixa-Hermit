"""Empathy, as a reading: the numbers the Empathy window shows, worked out from the tags the AI gave to messages (empathy_ai.py). Pure functions: no file, no network, no model, nothing kept.

The definition (the owner, 2026-11-03): online empathy is the ability to recognize, understand and respond appropriately to another person's emotions, experiences and perspectives in digital interactions. Cognitive and affective
empathy are inner states: Felixa cannot see them, it can only count the wording that shows them. So every number here is a number of MESSAGES that carry a tag, never a statement about a person.

Tags (the codebook of `tests/empathy_ai_sets/codebook.md`, version 1.1):
  five CARE tags   recognition, perspective, validation, concern, support
  distress         the writer shows hurt or strain (not an empathy tag: it marks the moments whose replies are looked at)
  four FAILURES    failure:dismiss, failure:mock, failure:minimize, failure:exploit

`build(prepared, found, read)` gives the `reading` that is attached to the Empathy row of `result.tracks` (see the contract in HANDOFF, "Empathy: the reading"). `pair_distress` is the derived "sensitivity to distress"; it is never tagged by the AI:
for each message tagged `distress` by W, the next messages written by someone else are looked at, in order, up to DISTRESS_WINDOW. The first of them that carries a care tag or a failure tag decides (a message with both counts
as a failure). If none decides and every one of them was read, the moment was not answered with care; if none decides and one of them was not read (its window failed, or it was set aside), it could not be told ("unclear");
and when nobody else wrote after the moment at all (the end of the chat, or a chat with one writer) there was nothing to answer it, which is "unclear" too (added 2026-11-03 after the review: it was counted as "not answered").
"""
from __future__ import annotations
import math
from typing import Any, Collection, Mapping, Sequence

from . import config, parsing

VERSION = "ptb-empathy-1"
CARE = ("recognition", "perspective", "validation", "concern", "support")
DISTRESS = "distress"
KINDS = ("dismiss", "mock", "minimize", "exploit")
FAILURES = tuple(f"failure:{k}" for k in KINDS)
TAGS = CARE + (DISTRESS,) + FAILURES
MAX_TAGS = 4                                  # tags one message can carry
DISTRESS_WINDOW = 4                           # later messages by someone else that are looked at for a reply to a moment of distress
EXAMPLES = 4                                  # examples per family and kind (an even spread)
MOMENTS = 8                                   # moments of distress listed with their reply (an even spread)
BUCKETS = 12                                  # the same number of stretches as tracks.BUCKETS (the series of the row)
MIN_PER_TAG = 20                              # the agreement table lists a tag on its own only where the three AI helpers marked at least this many messages
COMPONENTS = {"cognitive": ("recognition", "perspective"), "affective": ("concern",), "behavioural": ("validation", "support")}


def readable(m: Mapping) -> bool:
    """A message that may be read and tagged: not set aside, not a contact-only line, not a pasted block, not a sung or list block (the same ones the Tracks pass leaves out)."""
    return not (m.get("hand") or m.get("contact") or m.get("pasted") or m.get("block"))


def _who(m: Mapping) -> str:
    return str(m.get("label") or m.get("speaker") or "")


def _label_key(label: str) -> tuple:
    digits = "".join(c for c in label if c.isdigit())
    return (0, int(digits), label) if digits else (1, 0, label)


def _cut(text: str) -> str:
    """The words of an example, no longer than config.EVIDENCE_CHARS; a text that is cut ends in an ellipsis, so it does not look finished."""
    n = config.EVIDENCE_CHARS
    return text if len(text) <= n else text[:max(0, n - 1)].rstrip() + "\u2026"


def _spread(items: Sequence[Any], k: int) -> list:
    """k of the items, evenly along the list (the first and the last included when k is 2 or more)."""
    if k <= 0 or not items: return []
    if len(items) <= k: return list(items)
    if k == 1: return [items[len(items) // 2]]
    return [items[round(i * (len(items) - 1) / (k - 1))] for i in range(k)]


def is_care(tags: Collection[str]) -> bool:
    return any(t in tags for t in CARE)


def is_failure(tags: Collection[str]) -> bool:
    return any(t in tags for t in FAILURES)


def clean_tags(tags: Any) -> tuple[str, ...]:
    """The known tags of one message, in the fixed order of TAGS, at most MAX_TAGS. Anything that is not a known tag is dropped."""
    try: have = {str(t) for t in tags}
    except TypeError: return ()
    return tuple([t for t in TAGS if t in have][:MAX_TAGS])


def tags_by_message(prepared: Sequence[Mapping], found: Mapping[int, Any], read: Collection[int]) -> dict[int, tuple[str, ...]]:
    """{message number: its tags} for the messages that carry at least one tag. Only a message that was read, and may be read, can carry one: a number of a message that was set aside, pasted, contact-only or not read is dropped."""
    ok = {m["i"] for m in prepared if readable(m) and m["i"] in read}
    out: dict[int, tuple[str, ...]] = {}
    for n, t in (found or {}).items():
        try: n = int(n)
        except (TypeError, ValueError): continue
        tags = clean_tags(t) if n in ok else ()
        if tags: out[n] = tags
    return out


def pair_distress(prepared: Sequence[Mapping], tags: Mapping[int, Sequence[str]], read: Collection[int], window: int = DISTRESS_WINDOW) -> list[dict]:
    """The moments of distress, in the order of the chat, each with how it was answered: [{"n", "who", "outcome": care | failure | none | unclear, "reply": the message that decided it or None, "looked_at": how many messages by others were looked at}].
    `tags` is {message number: tags} (tags_by_message); `read` the numbers that were read. The rule is in the text of the module."""
    moments = []
    for k, m in enumerate(prepared):
        if DISTRESS not in (tags.get(m["i"]) or ()): continue
        w = _who(m); outcome = None; reply = None; seen = 0; unread = False
        for later in prepared[k + 1:]:
            if _who(later) == w: continue
            seen += 1
            if not (readable(later) and later["i"] in read): unread = True
            else:
                t = tags.get(later["i"]) or ()
                if is_failure(t): outcome, reply = "failure", later
                elif is_care(t): outcome, reply = "care", later
            if outcome or seen >= window: break
        if not outcome: outcome = "unclear" if (unread or seen == 0) else "none"                       # nobody wrote after it (the end of the chat, or one writer): it could not be answered, so it is not "not answered"
        moments.append({"n": m["i"], "who": w, "outcome": outcome, "reply": reply, "looked_at": seen})
    return moments


def _row_series(msgs: Sequence[Mapping], series: Sequence[Mapping] | None, buckets: int = BUCKETS) -> list[tuple[int, int, int]]:
    """The stretches as (bucket, from_n, to_n): the ones of the row when they are given, else cut the way tracks.build cuts them (the messages read, in even parts)."""
    if series: return [(int(s["bucket"]), int(s["from_n"]), int(s["to_n"])) for s in series]
    n = len(msgs)
    if not n: return []
    size = max(1, math.ceil(n / buckets)); count = math.ceil(n / size)
    return [(b, msgs[b * size]["i"], msgs[min(n, (b + 1) * size) - 1]["i"]) for b in range(count)]


def build(prepared: Sequence[Mapping], found: Mapping[int, Any], read: Collection[int], *, model: str = "", model_label: str = "", windows: int = 0, windows_failed: int = 0, left_out: int = 0,
          row_series: Sequence[Mapping] | None = None, agreement: Mapping | None = None, window: int = DISTRESS_WINDOW) -> dict:
    """The reading. `prepared`: the messages of the run (pipeline.prepare). `found`: {message number: tags} for the messages the AI tagged. `read`: the numbers of the messages the AI read (a message it was not asked about, or
    that its window failed on, is not read: it is left out, never counted as calm). `row_series`: the `series` of the Empathy row, so that the stretches are the same ones. `agreement`: empathy_models.agreement(...) or None.
    Counts are messages that carry the tag: a message with two tags counts once under each and once in a total. `per100` is the count for every 100 messages read. Examples are the person's own words, an even spread, cut at
    config.EVIDENCE_CHARS; a message that was set aside or pasted, or has no text, is never quoted. Keys of `by` are the labels of the run (P1, P2 ...), never a name."""
    msgs = [m for m in prepared if readable(m) and m["i"] in read]; by_n = {m["i"]: m for m in msgs}
    tags = tags_by_message(prepared, found, read); n_read = len(msgs)
    per100 = lambda c: round(100.0 * c / n_read, 1) if n_read else 0.0

    def spoken(n: int) -> dict | None:
        m = by_n.get(n); text = _cut(str(m.get("text") or "")) if m else ""
        return {"n": n, "who": _who(m), "at": parsing.iso(m.get("t")), "text": text} if (m and text.strip()) else None

    def examples(ns: Sequence[int]) -> list[dict]:
        shown = [x for x in (spoken(n) for n in ns) if x]
        return _spread(shown, EXAMPLES)

    def counts_by(ns: Sequence[int]) -> dict[str, int]:
        c: dict[str, int] = {}
        for n in ns: c[_who(by_n[n])] = c.get(_who(by_n[n]), 0) + 1
        return {k: c[k] for k in sorted(c, key=_label_key)}
    with_tag = lambda tag: [m["i"] for m in msgs if tag in tags.get(m["i"], ())]
    indicators = {}
    for t in CARE:
        ns = with_tag(t); indicators[t] = {"count": len(ns), "per100": per100(len(ns)), "by": counts_by(ns), "examples": examples(ns)}
    fail_ns = [m["i"] for m in msgs if is_failure(tags.get(m["i"], ()))]
    kinds = {}
    for k in KINDS:
        ns = with_tag(f"failure:{k}"); kinds[k] = {"count": len(ns), "by": counts_by(ns), "examples": examples(ns)}
    failures = {"count": len(fail_ns), "per100": per100(len(fail_ns)), "by": counts_by(fail_ns), "kinds": kinds}
    care_ns = [m["i"] for m in msgs if is_care(tags.get(m["i"], ()))]
    # sensitivity to distress, derived
    moments = pair_distress(prepared, tags, read, window)
    tally = {o: sum(1 for x in moments if x["outcome"] == o) for o in ("care", "failure", "none", "unclear")}
    d_by: dict[str, dict[str, int]] = {}; answered: dict[str, dict[str, int]] = {}
    for x in moments:
        e = d_by.setdefault(x["who"], {"moments": 0, "care": 0, "failure": 0, "none": 0, "unclear": 0}); e["moments"] += 1; e[x["outcome"]] += 1
        if x["reply"] is not None:
            a = answered.setdefault(_who(x["reply"]), {"care": 0, "failure": 0}); a[x["outcome"]] += 1
    items = []
    for x in _spread([x for x in moments if spoken(x["n"])], MOMENTS):
        s = spoken(x["n"]); r = x["reply"]; reply = None
        if r is not None and str(r.get("text") or "").strip():
            reply = {"n": r["i"], "who": _who(r), "text": _cut(str(r.get("text") or "")), "tags": list(tags.get(r["i"], ()))}
        items.append({**s, "outcome": x["outcome"], "reply": reply, "looked": x["looked_at"]})          # how many later messages by someone else there were to look at (at most the window)
    distress = {"moments": len(moments), **tally, "window": window, "by": {k: d_by[k] for k in sorted(d_by, key=_label_key)}, "answered_by": {k: answered[k] for k in sorted(answered, key=_label_key)}, "items": items}
    components = {c: {"count": sum(1 for m in msgs if any(t in tags.get(m["i"], ()) for t in fr)), "from": list(fr)} for c, fr in COMPONENTS.items()}
    series = []
    for b, lo, hi in _row_series(msgs, row_series):
        chunk = [m for m in msgs if lo <= m["i"] <= hi]
        series.append({"bucket": b, "from_n": lo, "to_n": hi, "read": len(chunk), "care": sum(1 for m in chunk if is_care(tags.get(m["i"], ()))),
                       "failures": sum(1 for m in chunk if is_failure(tags.get(m["i"], ()))), "distress": sum(1 for m in chunk if DISTRESS in tags.get(m["i"], ()))})
    of = sum(1 for m in prepared if readable(m))
    return {"version": VERSION, "model": model, "model_label": model_label, "read": n_read, "of": of, "windows": int(windows), "windows_failed": int(windows_failed), "left_out": int(left_out),
            "indicators": indicators, "failures": failures, "distress": distress, "components": components, "series": series, "care_messages": len(care_ns),
            "agreement": dict(agreement) if agreement is not None else None}
