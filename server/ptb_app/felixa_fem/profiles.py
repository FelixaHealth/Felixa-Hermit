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
    show_from: int = 1          # the stage the colour-coded filter of the chart starts at for this audience (the owner's design: the sensitivity belongs to the audience)
    label: str = ""
    game_talk: bool = False     # in-game talk ("I'll kill you", "get rekt") with game words is banter in this setting unless it reaches outside the game or the other objects (gaming.py)

    def to_dict(self) -> dict: return asdict(self)


PROFILES = {
    "kids": Profile("kids", "counts", "count as S1", 1, "two groups of signs", 8, 2, 5, 0, "Kids"),
    "general": Profile("general", "counts when aimed at a person", "count as S1 unless clearly a joke", 2, "two groups of signs", 6, 3, 6, 1, "General"),
    "gaming_adults": Profile("gaming_adults", "alone does not count", "count only if the other objects or it repeats", 3, "two groups plus an objection or a repeat", 6, 4, 8, 2, "Gaming and adults", True),
    # Game categories (2026-11-17, owner): starting guesses, no gaming labels yet. Fast chats need a longer window in messages (many messages in a few seconds).
    "gaming_shooter": Profile("gaming_shooter", "alone does not count", "count only if the other objects or it repeats", 4, "two groups plus an objection or a repeat", 10, 5, 10, 3, "Shooters and battle royale (Fortnite, Call of Duty)", True),
    "gaming_team": Profile("gaming_team", "alone does not count", "count only if the other objects or it repeats", 3, "two groups plus an objection or a repeat", 8, 4, 8, 2, "Team strategy games (League, Dota, Overwatch)", True),
    "gaming_casual": Profile("gaming_casual", "counts when aimed at a person", "count as S1 unless clearly a joke", 2, "two groups of signs", 6, 3, 6, 1, "Casual, co-op and family games (Minecraft, Roblox)", False),
}
DEFAULT = "general"
NEVER_MOVES = ("the High Risk lane (B)", "hostility about who someone is", "harm after a stop request", "the definition of every sign")


def get(name) -> tuple[Profile, bool]:
    """(profile, known). An unknown or missing name gives General and known=False; the result says so."""
    key = str(name or "").strip().lower().replace(" ", "_").replace("-", "_")
    if key in ("gaming_and_adults", "gaming", "adults"): key = "gaming_adults"
    if key in ("shooter", "shooters", "fps", "battle_royale"): key = "gaming_shooter"
    if key in ("moba", "team", "team_strategy"): key = "gaming_team"
    if key in ("casual", "family", "coop", "co_op", "sandbox"): key = "gaming_casual"
    return (PROFILES[key], True) if key in PROFILES else (PROFILES[DEFAULT], False)
