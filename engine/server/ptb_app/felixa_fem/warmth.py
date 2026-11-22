"""Word rules for the warmth signal of a message (affection, curtness, distance, a plan, a check-in, agitation), used by the T track version 2 (timing2.py).
They read one message each, name no motive and make no stage. Word lists are small, plain English and untested guesses; a negation just before the words turns them round ("I don't love you" is not warm).
Pure: no model, same input same output."""
from __future__ import annotations
import re

_NEG = re.compile(r"(?:\b(?:don't|dont|do not|didn't|did not|not|never|no longer|can't|cant|cannot|won't)\b|n't)\W+(?:\w+\W+){0,3}$")
_WARM = re.compile("|".join([
    r"\b(?:i\s+)?(?:love|adore)\s+(?:you|u|being\s+with\s+you|us)\b", r"\bmiss(?:ing)?\s+(?:you|u)\b", r"\bthinking\s+(?:of|about)\s+(?:you|u)\b", r"\bcan'?t\s+stop\s+thinking\s+about\s+(?:you|u)\b",
    r"\byou(?:'re|\s+are)\s+(?:so\s+|really\s+|absolutely\s+)?(?:amazing|perfect|wonderful|incredible|beautiful|gorgeous|the\s+best|my\s+everything)\b", r"\bso\s+happy\s+(?:with|to\s+be\s+with)\s+you\b",
    r"\bmy\s+(?:love|darling|angel|baby|everything)\b", "[❤\U0001F495\U0001F60D\U0001F970\U0001F618\U0001F496\U0001F49E]"]), re.I)
_COLD = re.compile(r"^\W*(?:ok|okay|k|kk|fine|sure|whatever|yep|nope|no|yes|hm+|mhm|idc|if you say so)\W*$|\bidc\b|\bleave me alone\b|\bnot interested\b", re.I)
_DISTANCE = re.compile("|".join([r"\bnot\s+sure\s+(?:about|how\s+i\s+feel|what\s+i\s+want)\b", r"\bneed\s+(?:some\s+)?(?:space|time)\b", r"\bjust\s+friends\b", r"\bslow\s+down\b",
    r"\bi\s+don'?t\s+know\s+(?:if|what)\b.{0,20}\b(?:us|this|feel|want)\b"]), re.I)
_NONCOMMIT = re.compile(r"\b(?:maybe|we'?ll\s+see|let'?s\s+see|not\s+sure\s+yet|possibly|someday|soon|some\s+time)\b", re.I)
_PLAN = re.compile(r"\b(?:let'?s|we\s+should|shall\s+we|how\s+about|are\s+you\s+free|do\s+you\s+want\s+to|want\s+to)\b.{0,40}\b(?:meet|go|dinner|lunch|coffee|drinks?|movie|weekend|tonight|tomorrow|friday|saturday|sunday|monday|tuesday|wednesday|thursday|next\s+week)\b|\bat\s+\d{1,2}(?::\d\d)?\s*(?:am|pm)?\b|\bon\s+(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", re.I)
_CHECKIN = re.compile(r"\b(?:update\s*\?|any\s+(?:news|update)|where\s+are\s+you|did\s+you\s+see\s+my\s+(?:message|text)|are\s+you\s+(?:there|ignoring\s+me)|you\s+there\s*\?|answer\s+me|why\s+(?:aren'?t|are\s+you\s+not)\s+(?:you\s+)?(?:answering|replying))", re.I)
_CAPS = re.compile(r"\b[A-Z]{3,}\b")
_MARKS = re.compile(r"!{3,}|\?{3,}|[?!]{3,}")


def _hit(rx: re.Pattern, text: str, guard: bool = False) -> bool:
    for m in rx.finditer(text or ""):
        if guard and _NEG.search((text or "")[:m.start()][-30:]): continue
        return True
    return False


def words(text: str) -> int: return len(re.findall(r"[\w']+", text or ""))
def warm(text: str) -> bool: return _hit(_WARM, text, guard=True)
def cold(text: str) -> bool: return words(text) <= 2 and bool(_COLD.search(text or "")) or bool(re.search(r"\bidc\b|\bleave me alone\b|\bnot interested\b", text or "", re.I))
def distance(text: str) -> bool: return _hit(_DISTANCE, text)
def noncommittal(text: str) -> bool: return _hit(_NONCOMMIT, text)
def plan(text: str) -> bool: return _hit(_PLAN, text)
def checkin(text: str) -> bool: return _hit(_CHECKIN, text)
def agitated(text: str) -> bool: return len(_CAPS.findall(text or "")) >= 2 or bool(_MARKS.search(text or ""))
