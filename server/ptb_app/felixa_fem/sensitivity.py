"""The sensitivity rules (backend slice of the Sensitivity meter design, approved 2026-11-17 and 2026-11-18). Pure rules; nothing in the app calls this yet.
Design note: the hub's notes folder, `sensitivity-meter-design.md`. Owner rules kept here: High Risk is outside the meter and is never lowered or overridden; precedence is High Risk, then the policy,
then frame and culture, then the level; the admin sets the level and nothing here can change it; an open attention notice stops all lowering; doubt counts as real.
What it does: for one held match of the escalation lane (S0 to S4) it says what stage to show, whether the stage was lowered, and the note that must stay on the chart. It never raises a stage and never touches a High Risk match.
Levels: Strict lowers nothing; Normal lowers one stage and adds a note; Relaxed lowers to S0 and adds a note. A lowered match stays on the chart with its note.
Lowering needs ALL of these (any one missing, the match counts in full): level not Strict; every age group picked is adults (unknown or skipped means not); the AI read no minors; the frame is known and is a lowerable frame
(play and rivalry, fiction and quoting, figurative and technical); everyone is playing along; no doubt, no sarcasm, no disagreement between the AI and the cue check; a trained language; no open attention notice; the culture card rates the
behaviour "allowed"; and none of the default cues (a real-world cue, an objection, a repeat after "stop", a pile-on) is present, unless a confirmed policy checklist item NAMES that cue (decision A). An override that was used is listed in the result, so the chart can list it.
Note-only frames (friendly teasing, venting and debate, sensitive support, affection between consenting adults) add a note and never lower.
No stage number is fixed here (open decision H): the stage comes in from FEM or TEM and goes out lowered or not.
Pure: no model, same input same output."""
from __future__ import annotations
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Iterable, Mapping, Optional

LEVELS = ("strict", "normal", "relaxed")
SAFEST = "strict"
LOWERABLE_FRAMES = frozenset({"play_rivalry", "fiction_quoting", "figurative_technical"})
NOTE_ONLY_FRAMES = frozenset({"friendly_teasing", "venting_debate", "sensitive_support", "affection_adults"})
FRAME_LABELS = {"play_rivalry": "play and rivalry", "fiction_quoting": "fiction or a quote", "figurative_technical": "figurative or technical talk",
                "friendly_teasing": "friendly teasing", "venting_debate": "venting or debate", "sensitive_support": "sensitive support", "affection_adults": "affection between adults"}
CUES = ("real_world_cue", "objection", "repeat_after_stop", "pile_on")          # the default cues: each one stops lowering
OVERRIDABLE = frozenset(CUES)                                                   # only these, and only when the confirmed policy checklist names them
STATUSES = ("allowed", "note_only", "not_allowed")
AGE_GROUPS = ("under_13", "13_to_17", "adults", "unknown")


def normalise_level(value) -> str:
    """A level the person chose, or the strictest when it is missing, skipped or an unmapped "Other"."""
    return value if value in LEVELS else SAFEST


@dataclass(frozen=True)
class Setup:
    """What the admin set. The AI cannot change it: it is frozen, and no function here returns a changed Setup."""
    level: str = SAFEST
    adults_only: bool = False                      # True only when every age group picked is "adults"
    languages_trained: frozenset = frozenset({"en"})
    overrides: frozenset = frozenset()             # cues a confirmed policy checklist item names
    culture: Mapping = field(default_factory=dict)   # behaviour key -> "allowed" | "note_only" | "not_allowed"

    def __post_init__(self):
        if self.level not in LEVELS: raise ValueError("A level is strict, normal or relaxed.")
        bad = [c for c in self.overrides if c not in OVERRIDABLE]
        if bad: raise ValueError("Not a cue a policy can override: " + ", ".join(sorted(map(str, bad))))
        for k, v in dict(self.culture).items():
            if v not in STATUSES: raise ValueError(f"Culture status of {k} must be one of {STATUSES}.")
        object.__setattr__(self, "culture", MappingProxyType(dict(self.culture))); object.__setattr__(self, "languages_trained", frozenset(self.languages_trained)); object.__setattr__(self, "overrides", frozenset(self.overrides))

    @staticmethod
    def safe() -> "Setup":
        """What a skipped setup falls back to: Strict, age unknown, English only, no overrides, nothing marked allowed."""
        return Setup()


def recommend_level(age_groups: Iterable[str], culture: Mapping) -> str:
    """The level the app recommends: Normal for adults only with at least one behaviour marked allowed; Strict for minors, an unknown or skipped age, or no behaviour marked allowed. The admin may choose any level."""
    groups = set(age_groups)
    if groups == {"adults"} and any(v == "allowed" for v in dict(culture).values()): return "normal"
    return SAFEST


@dataclass(frozen=True)
class Match:
    """One held match, as the AI and the cue check read it. Unknown is None, and unknown never lowers."""
    stage: Optional[int]                           # 0 to 4 from FEM or TEM; None for a High Risk match that has no stage
    hr: bool = False
    frame: Optional[str] = None                    # a frame code, or None when unknown or "Other"
    behaviour: Optional[str] = None                # the key the culture card rates, for example "kill_talk_as_play"
    all_playing_along: Optional[bool] = None
    cues: frozenset = frozenset()                  # the default cues seen on this match
    minors: Optional[bool] = None                  # the AI read: True, False, or None for unknown
    doubt: bool = False
    sarcasm: bool = False
    ai_cue_disagree: bool = False                  # the AI and the cue check disagree
    language: str = "en"
    notice_open: bool = False                      # an attention notice is open for this workspace

    def __post_init__(self):
        if self.stage is not None and (isinstance(self.stage, bool) or not isinstance(self.stage, int) or not 0 <= self.stage <= 4): raise ValueError("A stage is 0 to 4 or None.")
        object.__setattr__(self, "cues", frozenset(self.cues))
        bad = [c for c in self.cues if c not in CUES]
        if bad: raise ValueError("Not a default cue: " + ", ".join(sorted(map(str, bad))))


@dataclass(frozen=True)
class Decision:
    stage: Optional[int]                           # the stage to show
    lowered: bool
    note: Optional[str]                            # must be shown with the match whenever lowered, and for a note-only frame or a note-only culture rating
    blockers: tuple                                # why nothing was lowered (empty only when it was)
    overrides_applied: tuple                       # the cues a policy overrode so that lowering could happen: list them on the chart


def _note(frame: Optional[str]) -> str:
    return f"May be {FRAME_LABELS[frame]}, a person decides" if frame in FRAME_LABELS else "May be context, a person decides"


def decide(m: Match, s: Setup) -> Decision:
    """The stage to show for one match. High Risk first: it is returned as it is, whatever the setup says."""
    if m.hr: return Decision(m.stage, False, _note(m.frame) if m.frame in FRAME_LABELS else None, ("high_risk",), ())          # a note at most; never a lower stage, never an override
    blockers: list[str] = []
    if s.level == "strict": blockers.append("level_strict")
    if not s.adults_only or m.minors is not False: blockers.append("minors_or_unknown_age")
    note_only = False
    if m.frame is None or m.frame not in LOWERABLE_FRAMES | NOTE_ONLY_FRAMES: blockers.append("frame_unknown_or_not_lowerable")
    elif m.frame in NOTE_ONLY_FRAMES: blockers.append("note_only_frame"); note_only = True
    if m.doubt: blockers.append("doubt")
    if m.sarcasm: blockers.append("sarcasm")
    if m.ai_cue_disagree: blockers.append("ai_and_cue_check_disagree")
    if m.all_playing_along is not True: blockers.append("not_everyone_playing_along")
    if m.language not in s.languages_trained: blockers.append("language_untrained")
    if m.notice_open: blockers.append("attention_notice_open")
    status = s.culture.get(m.behaviour) if m.behaviour is not None else None
    if status != "allowed": blockers.append("culture_not_allowed" if status else "culture_unset")
    if status == "note_only": note_only = True
    present = [c for c in CUES if c in m.cues]
    named = [c for c in present if c in s.overrides]
    blockers += [f"cue_{c}" for c in present if c not in s.overrides]
    if blockers or m.stage is None or m.stage == 0:
        return Decision(m.stage, False, _note(m.frame) if note_only and m.frame in FRAME_LABELS else ("May be context, a person decides" if note_only else None), tuple(blockers), ())
    new = max(m.stage - 1, 0) if s.level == "normal" else 0
    return Decision(new, new < m.stage, _note(m.frame), (), tuple(named))


# ---- the attention notice (the AI may only ask; it never changes the setup)
def attention_notices(s: Setup, workspace_frame: Optional[str], seen_frame: Optional[str], minors_seen: Optional[bool], languages_seen: Iterable[str]) -> tuple:
    """Why the AI should ask the admin whether to change the level: the chat is not the workspace's frame (or a different kind of it), minors were seen where the setup says adults only,
    or a language that is not trained was seen. Returns the reasons (empty = nothing to ask). While a notice is open the caller sets `notice_open` on every match: nothing is lowered."""
    out = []
    if workspace_frame is not None and seen_frame is not None and seen_frame != workspace_frame: out.append("different_frame_or_kind")
    if minors_seen is True and (s.adults_only or s.level != "strict"): out.append("minors_seen")
    for lang in sorted(set(languages_seen)):
        if lang not in s.languages_trained: out.append(f"language_untrained:{lang}")
    return tuple(out)
