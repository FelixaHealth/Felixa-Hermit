"""The checker: the server decides, readers only propose. Same meaning as felixa_core/verify.py, re-written here (no import). Where the spec and the Core differ, the spec wins:
 - a message must exist; codes must be real; derived codes and derived signs (1, 4, 7, 8) cannot be proposed
 - a refusal or stop request (BND) is context, never harm
 - harm counts only if the stance is `endorsed`; any other stance is kept as "uncertain" with no strength
 - the target is named, else the reply link, else the previous other speaker of the exchange (weaker, said so)
   SPEC vs CORE: the Core keeps a harm message with no target as supported. The spec (3) says a sign counts only with a known target, so here it is "insufficient" and never counted.
 - the same speaker repeating the same words is "insufficient" (counted once)
 - strength is the candidate's, never below the floor of its codes and signs, never above 3
Several candidates for one message are one event."""
from __future__ import annotations
from typing import Mapping, Sequence

from .model import Candidate, Event, Exchange, Message
from .signs import BOUNDARY, CODES, CODE_TO_SIGN, DERIVED_CODES, DIRECT_SIGNS, SIGN_FLOOR, SIGNS, STANCES, clean_codes, clean_signs, clean_tags, known_code

QUOTE_CHARS = 240
EXCHANGE_GAP_S = 4 * 3600


def _norm(text: str) -> str: return " ".join(str(text or "").lower().split())


def _clip(text: str, span) -> str:
    if span and 0 <= span[0] < span[1] <= len(text): return text[span[0]:span[1]][:QUOTE_CHARS]
    return text[:QUOTE_CHARS]


def group_exchanges(msgs: Sequence[Message]) -> list[Exchange]:
    """Messages that belong together: by reply link, then thread, then time gaps (4 hours of silence ends one). If a message has no time and no link, it joins the one before it (basis "order")."""
    speech = [m for m in msgs if not m.presence]
    parent = {m.n: m.n for m in speech}
    def find(x):
        while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
        return x
    basis: dict[int, str] = {}; rank = {"order": 0, "time": 1, "thread": 2, "reply": 3}
    def join(a, b, how):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra; basis[ra] = max(basis.get(ra, "order"), basis.get(rb, "order"), how, key=rank.get)
        else: basis[ra] = max(basis.get(ra, "order"), how, key=rank.get)
    ids = {}
    for m in speech:
        if m.message_id and m.message_id not in ids: ids[m.message_id] = m.n
    last_in_thread: dict[str, int] = {}
    for i, m in enumerate(speech):
        if m.reply_to and m.reply_to in ids and ids[m.reply_to] != m.n: join(ids[m.reply_to], m.n, "reply")
        if m.thread_id:
            if m.thread_id in last_in_thread: join(last_in_thread[m.thread_id], m.n, "thread")
            last_in_thread[m.thread_id] = m.n
        if i:
            p = speech[i - 1]
            if m.t is None or p.t is None: join(p.n, m.n, "order")
            elif m.t - p.t <= EXCHANGE_GAP_S and not (m.thread_id and p.thread_id and m.thread_id != p.thread_id): join(p.n, m.n, "time")
    groups: dict[int, list[int]] = {}
    for m in speech: groups.setdefault(find(m.n), []).append(m.n)
    out = []
    for k, ns in sorted(groups.items(), key=lambda kv: min(kv[1])):
        out.append(Exchange(len(out) + 1, sorted(ns), "single" if len(ns) == 1 else basis.get(find(ns[0]), "order")))
    return out


def check(msgs: Sequence[Message], exchanges: Sequence[Exchange], candidates: Sequence[Candidate]) -> tuple[list[Event], list[str]]:
    """(events in message order, notes)."""
    by_n = {m.n: m for m in msgs if not m.presence}; pos = {m.n: i for i, m in enumerate(msgs)}
    ids = {}
    for m in msgs:
        if m.message_id and m.message_id not in ids: ids[m.message_id] = m.n
    ex_of = {n: e for e in exchanges for n in e.ns}
    notes: list[str] = []; dropped = 0; derived = 0; merged: dict[int, dict] = {}
    for c in candidates:
        m = by_n.get(c.n)
        if any(x in DERIVED_CODES for x in c.codes) or any(s in SIGNS and SIGNS[s]["derived"] for s in c.signs): derived += 1
        codes = clean_codes(c.codes); signs = clean_signs(c.signs)
        if m is None or not (codes or signs): dropped += 1; continue
        e = merged.setdefault(c.n, {"codes": [], "signs": [], "strength": 0, "stance": [], "harm_stance": [], "span": None, "sources": [], "target": None, "tags": [], "safety": False})
        e["codes"] = clean_codes(e["codes"] + codes); e["signs"] = clean_signs(e["signs"] + signs)
        e["strength"] = max(e["strength"], max(0, min(3, c.strength)))
        st = c.stance if c.stance in STANCES else "unknown"; e["stance"].append(st)
        if any(CODES.get(x, {}).get("kind") == "harm" for x in codes) or any(s in (2, 3, 5, 6) for s in signs): e["harm_stance"].append(st)          # a limit or an apology in the same message says nothing about whether the harm is meant
        if c.span and e["span"] is None: e["span"] = c.span
        if c.target and not e["target"]: e["target"] = c.target
        e["tags"] = clean_tags(e["tags"] + list(c.tags)); e["safety"] = e["safety"] or c.safety
        e["sources"].append({"source": c.source, "ref": c.source_ref})
    if dropped: notes.append(f"{dropped} candidate{'s were' if dropped != 1 else ' was'} left out: the message did not exist or the code or sign was not on the fixed list.")
    if derived: notes.append("A reader proposed a sign or code that only the server works out from several messages (1, 4, 7, 8; ESC-08, 09, 11, 12, 13). That part was ignored.")
    out: list[Event] = []; seen: dict = {}
    for n in sorted(merged, key=lambda k: pos[k]):
        m = by_n[n]; c = merged[n]; ex = ex_of.get(n); codes = c["codes"]
        harm_code = any(CODES.get(x, {}).get("kind") == "harm" for x in codes)
        harm = harm_code or bool([s for s in c["signs"] if s in (2, 3, 5, 6)])
        kind = "harm" if harm else "repair" if ("ESC-14" in codes or "repair" in c["signs"]) else "boundary"
        order = c["harm_stance"] if harm and c["harm_stance"] else c["stance"]; stances = set(order)
        stance = "endorsed" if "endorsed" in stances and stances <= {"endorsed", "unknown"} else next((s for s in order if s != "unknown"), "unknown")
        target, basis = c["target"], ("named" if c["target"] else None)
        if not target and m.reply_to in ids and ids[m.reply_to] in by_n and by_n[ids[m.reply_to]].speaker != m.speaker:          # a reply to one's own earlier message names no one: fall back to the previous other speaker
            target, basis = by_n[ids[m.reply_to]].speaker, "reply"
        if not target and ex:
            for pn in reversed([k for k in ex.ns if pos[k] < pos[n]]):
                if by_n[pn].speaker != m.speaker: target, basis = by_n[pn].speaker, "previous_speaker"; break
        if target == m.speaker: target, basis = None, None
        key = (m.speaker, _norm(m.text)); repeated = harm and key in seen
        seen.setdefault(key, n)
        signs = sorted({CODE_TO_SIGN[x] for x in codes if x in CODE_TO_SIGN and x != "ESC-14"} | {s for s in c["signs"] if s != "repair"}, key=str)
        if kind == "repair": signs = ["repair"]
        elif kind == "boundary": signs = []
        if kind != "harm": signs = signs if kind == "repair" else []
        if not harm: evidence, why, strength = "supported", ("A refusal or stop request is context, not harm." if kind == "boundary" else "A repair message."), 0
        elif stance != "endorsed": evidence, why, strength = "uncertain", f"Not read as meant (stance: {stance}); kept with no strength.", None
        elif repeated: evidence, why, strength = "insufficient", "The same words from the same speaker were already counted.", None
        elif target is None: evidence, why, strength = "insufficient", "No target is known (not named, no reply link, no earlier speaker), so it is not counted.", None
        else:
            floor = max([CODES[x]["floor"] for x in codes if CODES.get(x, {}).get("kind") == "harm"] + [SIGN_FLOOR[s] for s in c["signs"] if s in SIGN_FLOOR] or [0])
            evidence, why, strength = "supported", ("Meant, with a target that is only the previous speaker (weaker)." if basis == "previous_speaker" else "Meant, with a known target."), min(3, max(c["strength"], floor))
        counts = evidence == "supported" and (kind == "repair" or (kind == "harm" and target is not None))
        out.append(Event(n, m.message_id, ex.exchange_id if ex else None, m.speaker, target, basis, codes, signs, kind, strength, stance, evidence, why, _clip(m.text, c["span"]),
                         clean_tags(c["tags"] + (["insult"] if "ESC-02" in codes and harm else []) + (["humiliation"] if "ESC-05" in codes else []) + (["threat"] if "ESC-06" in codes else [])),
                         c["sources"], m.t, seen[key] if repeated else None, c["safety"], counts))
    if any(e.repeat_of for e in out): notes.append("A message repeated word for word by the same speaker is counted once.")
    return out, notes
