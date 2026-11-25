"""The closed lists of the review feature: the four verdicts and the reason chips for each. One place, so the server, the tests and the page use the same words.

There is NO free text anywhere in a review. A review is: which item, one verdict, and 0 to 3 reasons that come from the list of that verdict. Nothing else a person types ever reaches the review file
(the one exception is the short name of the reviewer, see review_store.clean_reviewer)."""
from __future__ import annotations
import re

ITEM_TYPES = ("flag", "hint", "pattern")
ITEM_LABEL = {"flag": "flag", "hint": "hint", "pattern": "pattern"}

VERDICTS = ("right", "partly", "wrong", "not_sure")
VERDICT_LABEL = {"right": "Right", "partly": "Partly right", "wrong": "Wrong", "not_sure": "Not sure"}
VERDICT_KEY = {"right": "1", "partly": "2", "wrong": "3", "not_sure": "4"}           # the keys 1 to 4 on a focused card
DECIDED = ("right", "partly", "wrong")                                              # "not sure" says nothing about the engine, so it is never counted as agreement or as a lesson

REASONS: dict[str, tuple[tuple[str, str], ...]] = {
    "right": (("quote_shows_it", "The quote shows it"), ("pattern_repeats", "The pattern repeats"), ("mechanism_fits", "The mechanism fits")),
    "partly": (("too_strong", "Real but too strong"), ("too_weak", "Real but too weak"), ("right_idea_wrong_person", "Right idea, wrong person"), ("needs_more_context", "Needs more context")),
    "wrong": (("friendly_or_joking", "Friendly or joking"), ("normal_request", "Normal request"), ("not_what_words_mean", "Not what the words mean"), ("wrong_person", "Wrong person"),
              ("quote_out_of_context", "Quote taken out of context"), ("media_or_system_line", "Just a media or system line")),
    "not_sure": (("need_earlier_messages", "Need earlier messages"), ("need_to_know_people", "Need to know the people"), ("cannot_tell", "Cannot tell")),
}
MAX_REASONS = 3
REASON_LABEL = {code: label for rs in REASONS.values() for code, label in rs}
REASON_VERDICT = {code: v for v, rs in REASONS.items() for code, _ in rs}
REASON_ORDER = {code: i for i, code in enumerate(c for v in VERDICTS for c, _ in REASONS[v])}

_NORM = re.compile(r"[^a-z0-9]+")
_BY_LABEL = {_NORM.sub("_", label.lower()).strip("_"): code for code, label in REASON_LABEL.items()}
_VERDICT_ALIAS = {"right": "right", "partly": "partly", "partly_right": "partly", "wrong": "wrong", "not_sure": "not_sure", "notsure": "not_sure"}


def norm_verdict(v) -> str | None:
    """The verdict code for what a client sent ("right", "partly", "partly_right", "Not sure" ...), or None when it is not one of the four."""
    if not isinstance(v, str): return None
    return _VERDICT_ALIAS.get(_NORM.sub("_", v.lower()).strip("_"))


def norm_reason(r) -> str | None:
    """The reason code for a code or for the exact words of a chip ("The quote shows it"), or None. Nothing outside the closed list gets through."""
    if not isinstance(r, str) or len(r) > 60: return None
    k = _NORM.sub("_", r.lower()).strip("_")
    return k if k in REASON_LABEL else _BY_LABEL.get(k)


def clean_reasons(verdict: str, reasons) -> list[str] | None:
    """The reasons as codes, without repeats, in the order given; None if there are more than MAX_REASONS, one is unknown or one belongs to another verdict."""
    if not isinstance(reasons, (list, tuple)): return None
    out: list[str] = []
    for r in reasons:
        c = norm_reason(r)
        if c is None or REASON_VERDICT[c] != verdict: return None
        if c not in out: out.append(c)
    return out if len(out) <= MAX_REASONS else None


LEVEL_MAX = {"flag": 5, "pattern": 5, "hint": 3}          # the top of the engine's own scale: flags and patterns go from 1 to 5, hints from 1 to 3
AGREE_WORDS = {True: "You and the engine agree.", False: "You see it differently."}


def agrees(verdict: str, reasons=()) -> bool | None:
    """Whether the reviewer and the engine agree, for the page's reveal: Right agrees, Wrong and Partly right do not, and Not sure (or Partly right because more context is needed) says nothing either way."""
    if verdict == "right": return True
    if verdict == "wrong": return False
    if verdict == "partly": return None if "needs_more_context" in (reasons or ()) else False
    return None


def vocabulary() -> dict:
    """What the page needs to draw the four buttons and the chips. Each verdict has its `key` (the word the server uses, also in `code`), its `shortcut` (the key 1 to 4 on a focused card) and its own reasons."""
    return {"verdicts": [{"key": v, "code": v, "label": VERDICT_LABEL[v], "shortcut": VERDICT_KEY[v], "reasons": [{"code": c, "label": l} for c, l in REASONS[v]]} for v in VERDICTS],
            "reasons": {v: [{"code": c, "label": l} for c, l in REASONS[v]] for v in VERDICTS}, "min_reasons": 0, "max_reasons": MAX_REASONS, "item_types": list(ITEM_TYPES)}
