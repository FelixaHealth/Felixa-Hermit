"""Policy matching and confirmation (plan step 5 of the privacy and offence plan, 2026-11-17). Matching is used now: policy_match.py puts a `policy` block in every analysis result and the app's Policies page sets the list (2026-11-26). Confirmation (to_records) is not called by the app yet: nothing is stored.
An offence is stored only if (1) it breaks a policy of the community and (2) a person confirmed it during the run. This module does both checks and builds the records (offence_record.Offence); offence_store.py keeps them.
 - A POLICY LIST is what the admin sets in onboarding: a version and policies, each a code, a set of categories and an on/off. The words an admin writes for a policy ("No threats") stay in the onboarding settings: only the code and the version go into a record.
 - A CATEGORY is a kind of behaviour (CATEGORIES). Every mark the app can raise belongs to one category (MARK_CATEGORY) or to none (NO_CATEGORY: describing marks such as ghosting or warmth drop are not breaches by themselves). A test keeps both tables in step with the marks in felixa_fem.
 - The BUILT-IN POLICY "HR-SAFETY" is always on and cannot be edited, switched off or taken out: a High Risk safety issue is matched even when the community has no rule that mentions it. The meter, the level and the context never touch it.
 - CONFIRMATION: a candidate becomes a record only when a person confirmed it. No candidate is stored unconfirmed. If the run ends with no person, nothing is stored (the held flag is still on the page for a person during the run).
Pure: no model, same input same output."""
from __future__ import annotations
import re
from dataclasses import dataclass
from typing import Iterable, Mapping, Optional, Sequence

from . import offence_record as OR

CATEGORIES = ("threats", "harassment", "pressure", "provocation", "retaliation", "spam", "toxic_wording", "hr_safety")
BUILTIN_ID = "HR-SAFETY"
_CODE = re.compile(r"^[A-Za-z0-9_.:-]{1,40}$")
_TEM_ID = re.compile(r"^[TSAH]\d{3}$")

# mark -> category. ESC codes are felixa_fem.signs.CODES; the others are the keys of felixa_fem.timing.PATTERNS; GM- ids are TEM's gaming list (by prefix, see category_of).
MARK_CATEGORY = {
    "ESC-06": "threats", "ESC-02": "harassment", "ESC-05": "harassment", "ESC-04": "pressure", "ESC-01": "provocation", "ESC-03": "provocation", "ESC-07": "retaliation", "ESC-10": "provocation",
    "pestering": "harassment", "over_time": "harassment", "flooding": "spam", "hr_repeat": "hr_safety",
    "pressure": "pressure",                                                                            # timing2: a demand again soon after a "no" (owner decision 2026-11-18: a breach, not only a description)
}
# marks that describe how people talk and are not breaches on their own: never matched to a policy (a decision to confirm with the owner)
NO_CATEGORY = frozenset({
    "ESC-14", "ghosting", "selective", "cycle",                                                        # repair, ghosting, selective answers, repair then repetition
    "breadcrumbing", "benching", "initiator", "hoovering", "lovebomb", "swing", "mixed", "warmth_drop", "checking", "withdrawal", "agitation",          # the timing patterns of felixa_fem.timing2
})


def category_of(mark: str, hr: bool) -> Optional[str]:
    """The category of a mark, or None. A High Risk match is always hr_safety, whatever its mark."""
    if hr: return "hr_safety"
    if mark in MARK_CATEGORY: return MARK_CATEGORY[mark]
    if mark in NO_CATEGORY: return None
    if isinstance(mark, str) and (mark.startswith("GM-") or _TEM_ID.match(mark)): return "toxic_wording"          # TEM's wording matches that are not High Risk (gaming list GM-nn, toxic list Tnnn, and the safety words S/A/H nnn that TEM counts as toxic)
    return None                                                                                   # a mark nobody mapped: not stored (and the test below fails when a FEM mark is new)


@dataclass(frozen=True)
class Policy:
    id: str
    categories: frozenset
    enabled: bool = True
    builtin: bool = False


@dataclass(frozen=True)
class PolicyList:
    version: str
    policies: tuple

    @staticmethod
    def make(version: str, items: Iterable[Mapping]) -> "PolicyList":
        """From the admin's settings: [{"id", "categories": [...], "enabled": bool}]. Refuses a bad code, an unknown category, a duplicate, and any attempt to use the built-in id or the hr_safety category. The built-in policy is added here."""
        if not isinstance(version, str) or not _CODE.match(version): raise ValueError("A policy list version is a short code with no spaces.")
        out: list[Policy] = []; seen: set[str] = set()
        for it in items:
            pid = it.get("id"); cats = it.get("categories")
            if not isinstance(pid, str) or not _CODE.match(pid): raise ValueError("A policy id is a short code with no spaces.")
            if pid.upper() == BUILTIN_ID or pid in seen: raise ValueError("That policy id is taken.")
            if not isinstance(cats, (list, tuple, set, frozenset)) or not cats: raise ValueError("A policy needs at least one category.")
            bad = [c for c in cats if c not in CATEGORIES or c == "hr_safety"]
            if bad: raise ValueError("Not a category an admin can use: " + ", ".join(str(b) for b in bad))
            en = it.get("enabled", True)
            if not isinstance(en, bool): raise ValueError("enabled is yes or no.")
            seen.add(pid); out.append(Policy(pid, frozenset(cats), en))
        out.append(Policy(BUILTIN_ID, frozenset({"hr_safety"}), True, True))
        return PolicyList(version, tuple(out))

    def broken(self, mark: str, hr: bool) -> list[str]:
        """The ids of the policies this mark breaks, in list order. A High Risk match always includes the built-in one."""
        return self.broken_by_category(category_of(mark, hr))

    def broken_by_category(self, cat: Optional[str]) -> list[str]:
        """The ids of the enabled policies that cover one category, in list order (none for a category of None)."""
        if cat is None: return []
        return [p.id for p in self.policies if p.enabled and cat in p.categories]


@dataclass(frozen=True)
class Candidate:
    """What the run found, before a person has looked: codes and numbers only (no text, no name)."""
    pid: str                    # Parent ID
    day: str                    # YYYY-MM-DD
    mark: str
    stage: Optional[int]
    hr: bool
    chat_id: str


def to_records(candidates: Sequence[Candidate], confirmed: Iterable[int], policies: PolicyList) -> list[OR.Offence]:
    """The records for the candidates a person confirmed (their positions in `candidates`). One record for each policy broken. A candidate that is not confirmed, or breaks no policy, gives nothing.
    A position that does not exist is an error, so a mistaken confirmation never passes silently."""
    ok = set(confirmed); n = len(candidates)
    if any(isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < n for i in ok): raise ValueError("A confirmed position is not in the list of candidates.")
    out: list[OR.Offence] = []
    for i, c in enumerate(candidates):
        if i not in ok: continue
        for pol in policies.broken(c.mark, c.hr):
            out.append(OR.make(c.pid, c.day, pol, policies.version, c.mark, c.stage, c.hr, c.chat_id, True))
    return out
