"""Context profiles (spec section 2). A profile moves thresholds and baselines, never what a sign means. Values are starting guesses.
In phase 1 only `ignored_after_k` and `window` are used (behaviour signals). The rest is data for phase 2."""
from __future__ import annotations
from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class Profile:
    name: str
    swearing: str
    mild_digs: str
    ignored_after_k: int
    s3_needs: str
    window: int
    outlook_medium: int
    outlook_high: int

    def to_dict(self) -> dict: return asdict(self)


PROFILES = {
    "kids": Profile("kids", "counts", "count as S1", 1, "two groups of signs", 8, 2, 5),
    "general": Profile("general", "counts when aimed at a person", "count as S1 unless clearly a joke", 2, "two groups of signs", 6, 3, 6),
    "gaming_adults": Profile("gaming_adults", "alone does not count", "count only if the other objects or it repeats", 3, "two groups plus an objection or a repeat", 6, 4, 8),
}
DEFAULT = "general"
NEVER_MOVES = ("the High Risk lane (B)", "hostility about who someone is", "harm after a stop request", "the definition of every sign")


def get(name) -> tuple[Profile, bool]:
    """(profile, known). An unknown or missing name gives General and known=False; the result says so."""
    key = str(name or "").strip().lower().replace(" ", "_").replace("-", "_")
    if key in ("gaming_and_adults", "gaming", "adults"): key = "gaming_adults"
    return (PROFILES[key], True) if key in PROFILES else (PROFILES[DEFAULT], False)
