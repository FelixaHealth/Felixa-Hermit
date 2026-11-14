"""Verification: a candidate becomes an event only when it can be checked against the message. The candidate comes from anywhere (word rules, the engine's flags, an AI); this module decides what is kept.
 - the message must exist; the codes must be real (ESC-xx or BND); a boundary is context, never harm
 - the author's stance must be `endorsed` for harm to be attributed; a quoted, reported, rejected, negated, fiction or humorous use, or an unknown stance, is kept as an uncertain candidate with no intensity
 - the span (if given) must lie inside the text; the quote shown is that span, else the message cut to QUOTE_CHARS
 - the speaker is the message's own author; the target is named by the candidate, else taken from the reply link, else (said so, and weaker) the previous other speaker of the episode
 - the intensity is the candidate's, never below the floor of its codes and never above 3
 - several candidates for one message are one canonical incident: codes together, the highest intensity, every source kept
"""
from __future__ import annotations
from typing import Mapping, Sequence

from .definitions import BOUNDARY, ESC, STANCES, TAG_OF_CODE, safe_codes, safe_tags

QUOTE_CHARS = 240


def _clip(text: str, span) -> str:
    try:
        if span and 0 <= int(span[0]) < int(span[1]) <= len(text): return text[int(span[0]):int(span[1])][:QUOTE_CHARS]
    except (TypeError, ValueError, IndexError): pass
    return text[:QUOTE_CHARS]


def _norm(text: str) -> str:
    return " ".join(str(text or "").lower().split())


def events_of(messages: Sequence[Mapping], episodes: Sequence[Mapping], candidates: Sequence[Mapping]) -> tuple[list[dict], list[str]]:
    """(events in the order of the messages, notes). An event: {message_id, n, episode_id, speaker, target, target_basis, codes, kind ('harm' | 'boundary' | 'repair'), intensity (0 to 3 or None), stance, quote, evidence_status, sources, safety}."""
    by_n = {m["n"]: m for m in messages}; ep_of = {}
    for e in episodes:
        for n in e["ns"]: ep_of[n] = e
    pos = {m["n"]: i for i, m in enumerate(messages)}; id_to_n = {m["message_id"]: m["n"] for m in messages if m.get("message_id")}
    notes: list[str] = []; merged: dict[int, dict] = {}; dropped = 0
    for c in candidates:
        n = c.get("n"); m = by_n.get(n)
        codes = safe_codes(c.get("codes"))
        if m is None or not codes: dropped += 1; continue
        e = merged.setdefault(n, {"codes": [], "intensity": 0, "stance": [], "harm_stance": [], "span": None, "sources": [], "target": None, "tags": [], "safety": False})
        e["codes"] = safe_codes(e["codes"] + codes)
        e["intensity"] = max(e["intensity"], max(0, min(3, int(c.get("intensity") or 0))))
        e["stance"].append(c.get("stance") if c.get("stance") in STANCES else "unknown")
        if any(x in ESC and ESC[x]["kind"] == "harm" for x in codes): e["harm_stance"].append(e["stance"][-1])          # a limit or an apology in the same message says nothing about whether the harm is meant
        if c.get("span") and e["span"] is None: e["span"] = c["span"]
        if c.get("target") and not e["target"]: e["target"] = c["target"]
        e["tags"] = safe_tags(e["tags"] + safe_tags(c.get("tags")))
        e["safety"] = e["safety"] or bool(c.get("safety"))
        e["sources"].append({"source": c.get("source") or "rules", "ref": c.get("source_ref")})
    if dropped: notes.append(f"{dropped} candidate{'s were' if dropped != 1 else ' was'} left out: the message or the code did not exist.")
    out: list[dict] = []; seen_text: dict = {}
    for n in sorted(merged, key=lambda k: pos[k]):
        m = by_n[n]; c = merged[n]; ep = ep_of.get(n) or {"episode_id": None, "ns": [n]}
        codes = c["codes"]
        kind = "boundary" if codes == [BOUNDARY] else "repair" if "ESC-14" in codes and not any(ESC[x]["kind"] == "harm" for x in codes if x in ESC) else "harm"
        order = c["harm_stance"] if kind == "harm" and c["harm_stance"] else c["stance"]          # (the stance of a harm is read from the candidates that name harm: "Stop it 🥰" is a boundary that is endorsed, and the engine's flag on it is banter)
        stances = set(order)
        stance = "endorsed" if "endorsed" in stances and stances <= {"endorsed", "unknown"} else (next((s for s in order if s != "unknown"), "unknown"))
        floor = max([ESC[x]["floor"] for x in codes if x in ESC and ESC[x]["kind"] == "harm"] or [0])
        # the target: named, else the author of the message this one answers, else the previous other speaker of the episode (weaker)
        target, basis = c["target"], "named" if c["target"] else None
        if not target and m.get("reply_to") in id_to_n:
            target, basis = by_n[id_to_n[m["reply_to"]]]["speaker"], "reply"
        if not target:
            for pn in reversed([k for k in ep["ns"] if pos[k] < pos[n]]):
                if by_n[pn]["speaker"] != m["speaker"]: target, basis = by_n[pn]["speaker"], "previous_speaker"; break
        if target == m["speaker"]: target, basis = None, None
        harm_ok = kind != "harm" or stance == "endorsed"
        key = (m["speaker"], _norm(m["text"]))
        repeated = key in seen_text and kind == "harm"
        seen_text.setdefault(key, n)
        status = "supported" if harm_ok and not repeated else "uncertain" if not harm_ok else "insufficient"
        intensity = None if (kind == "harm" and not harm_ok) else (0 if kind != "harm" else min(3, max(c["intensity"], floor)))
        out.append({"message_id": m.get("message_id"), "n": n, "episode_id": ep["episode_id"], "speaker": m["speaker"], "target": target, "target_basis": basis, "codes": codes, "kind": kind,
                    "intensity": intensity, "stance": stance, "quote": _clip(str(m.get("text") or ""), c["span"]), "tags": safe_tags(c["tags"] + [TAG_OF_CODE[x] for x in codes if x in TAG_OF_CODE and kind == "harm"]), "evidence_status": status, "sources": c["sources"], "safety": c["safety"], "t": m.get("t"),
                    "repeat_of": seen_text[key] if repeated else None})
    if any(e["repeat_of"] for e in out): notes.append("A message repeated word for word by the same speaker is counted once.")
    return out, notes
