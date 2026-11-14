"""The data model of FEM (docs/ESCALATION_MODEL_SPEC.md, section 3; FEM_EXPLAINED, 15.1). A value that is not in the data stays None. None is "unknown", never "calm"."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Any, Mapping, Optional

PRESENCE = ("joined", "left")


def _num(v: Any) -> Optional[float]:
    """A time as a number (seconds), else None. A bool or a string is not a time here."""
    if isinstance(v, bool) or not isinstance(v, (int, float)): return None
    return float(v) if v == v else None


@dataclass(frozen=True)
class Message:
    message_id: Optional[str]
    n: int
    speaker: str
    text: str
    t: Optional[float] = None
    reply_to: Optional[str] = None
    thread_id: Optional[str] = None
    presence: Optional[str] = None          # joined | left | None (a presence message is an event, not speech)

    @staticmethod
    def from_mapping(m: Mapping, position: int) -> "Message":
        """Accepts the keys of the PTB app too (`thread` for thread_id). A missing n is the position (1, 2, ...)."""
        n = m.get("n"); n = position if isinstance(n, bool) or not isinstance(n, int) else n
        mid = m.get("message_id"); rt = m.get("reply_to"); th = m.get("thread_id", m.get("thread"))
        pres = m.get("presence")
        return Message(str(mid) if mid not in (None, "") else None, n, str(m.get("speaker") or ""), str(m.get("text") or ""), _num(m.get("t")),
                       str(rt) if rt not in (None, "") else None, str(th) if th not in (None, "") else None, pres if pres in PRESENCE else None)


@dataclass(frozen=True)
class Candidate:
    """What a reader proposes. The checker decides what is kept."""
    n: int
    codes: tuple = ()
    strength: int = 0
    target: Optional[str] = None
    stance: str = "unknown"
    span: Optional[tuple] = None
    source: str = "rules"                   # rules | flag | ai | human
    signs: tuple = ()                       # direct signs the reader names (2, 3, 5, 6, "repair"); the others are worked out by the server
    tags: tuple = ()
    source_ref: Optional[str] = None
    safety: bool = False

    @staticmethod
    def from_mapping(c: Mapping) -> "Candidate":
        sp = c.get("span")
        try: span = (int(sp[0]), int(sp[1])) if sp else None
        except (TypeError, ValueError, IndexError): span = None
        s = c.get("strength", c.get("intensity"))
        try: s = int(s or 0)
        except (TypeError, ValueError): s = 0
        n = c.get("n")
        return Candidate(n if isinstance(n, int) and not isinstance(n, bool) else -1, tuple(c.get("codes") or ()), max(0, min(3, s)), c.get("target") or None,
                         str(c.get("stance") or "unknown"), span, str(c.get("source") or "rules"), tuple(c.get("signs") or ()), tuple(c.get("tags") or ()),
                         c.get("source_ref"), bool(c.get("safety")))


@dataclass
class Event:
    """A checked finding about one message. `strength` is None when the message is not read as meant or has no target: there is nothing to count."""
    n: int
    message_id: Optional[str]
    exchange_id: Optional[int]
    speaker: str
    target: Optional[str]
    target_basis: Optional[str]             # named | reply | previous_speaker (weaker) | None
    codes: list
    signs: list
    kind: str                               # harm | boundary | repair
    strength: Optional[int]
    stance: str
    evidence: str                           # supported | uncertain | insufficient
    why: str                                # plain words: why the evidence is what it is
    quote: str
    tags: list
    sources: list
    t: Optional[float]
    repeat_of: Optional[int]
    safety: bool
    counts: bool                            # True only when a later rule may use this event

    def to_dict(self) -> dict: return asdict(self)


@dataclass
class Exchange:
    exchange_id: int
    ns: list
    link_basis: str                         # reply | thread | time | order | single

    def to_dict(self) -> dict: return asdict(self)
