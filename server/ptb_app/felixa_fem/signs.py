"""The fixed vocabulary: the eight text signs and repair, as data (spec 3.1). A reader may only choose from these. Risk points are used for the outlook only (phase 2+); stages never use points."""
from __future__ import annotations

GROUPS = ("act", "growth", "two-way")
SIGNS = {
    1: {"name": "Getting harder", "group": "growth", "points": 2, "derived": True},
    2: {"name": "Issue spreads", "group": "growth", "points": 1, "derived": False},
    3: {"name": "Aims at the person", "group": "act", "points": 2, "derived": False},
    4: {"name": "More join in", "group": "growth", "points": 3, "derived": True},
    5: {"name": "Contempt", "group": "act", "points": 1, "derived": False},
    6: {"name": "Pressure", "group": "act", "points": 2, "points_after_refusal": 3, "derived": False},
    7: {"name": "Hit back", "group": "two-way", "points": 3, "derived": True},
    8: {"name": "Stop ignored", "group": "two-way", "points": 3, "derived": True},
    "repair": {"name": "Repair", "group": None, "points": -2, "derived": False},
}
STRONG_BONUS = 1                  # a strength-3 message adds this many points
DIRECT_SIGNS = tuple(k for k, v in SIGNS.items() if not v["derived"])          # a reader may name these; 1, 4, 7, 8 are worked out across messages by the server (phase 2)

# The indicator codes (same list as the Core, re-written here: FEM imports nothing from it). floor = the lowest strength of a meant message with this code.
CODES = {
    "ESC-01": {"name": "Targeted dismissiveness", "kind": "harm", "floor": 1}, "ESC-02": {"name": "Personal attack", "kind": "harm", "floor": 2},
    "ESC-03": {"name": "Provocation", "kind": "harm", "floor": 1}, "ESC-04": {"name": "Repeated pressure", "kind": "harm", "floor": 2},
    "ESC-05": {"name": "Humiliation", "kind": "harm", "floor": 2}, "ESC-06": {"name": "Intimidation", "kind": "harm", "floor": 3},
    "ESC-07": {"name": "Retaliation", "kind": "harm", "floor": 2}, "ESC-10": {"name": "Coalition recruitment", "kind": "harm", "floor": 1},
    "ESC-14": {"name": "De-escalation / repair", "kind": "repair", "floor": 0},
}
DERIVED_CODES = ("ESC-08", "ESC-09", "ESC-11", "ESC-12", "ESC-13")          # worked out by the server from several messages, never proposed
BOUNDARY = "BND"                  # a refusal or stop request: context, never harm
# Which sign a code is read as. A DECISION of phase 1 (the spec gives no table): see docs/FEM_BUILD_LOG.md.
CODE_TO_SIGN = {"ESC-01": 5, "ESC-02": 3, "ESC-03": 5, "ESC-04": 6, "ESC-05": 5, "ESC-06": 6, "ESC-07": 6, "ESC-14": "repair"}          # ESC-10 (a call to exclude someone) has no sign of its own; phase 2 uses it for S4
SIGN_FLOOR = {2: 1, 3: 2, 5: 1, 6: 2}
STANCES = ("endorsed", "quoted", "reported", "rejected", "negated", "fiction", "humour", "unknown")
TAGS = ("insult", "humiliation", "threat", "aggression", "identity", "apology", "owning", "stopping", "listening", "restart")


def known_code(c) -> bool: return c in CODES or c == BOUNDARY


def clean_codes(codes) -> list:
    s = {c for c in (codes or ()) if known_code(c)}
    return [c for c in list(CODES) + [BOUNDARY] if c in s]


def clean_signs(signs) -> list:
    s = {x for x in (signs or ()) if x in DIRECT_SIGNS}
    return [x for x in [2, 3, 5, 6, "repair"] if x in s]


def clean_tags(tags) -> list:
    s = {str(t) for t in (tags or ()) if str(t) in TAGS or str(t).startswith("identity:")}
    return sorted(s, key=lambda t: (TAGS.index(t) if t in TAGS else len(TAGS), t))

STAGES = {0: "S0 Constructive / neutral", 1: "S1 Emerging tension", 2: "S2 Hostile incident", 3: "S3 Escalating conflict", 4: "S4 Polarization / breakdown"}
QUIET_STAGES = {0: "Q0 Nothing", 1: "Q1 Possibly ignored", 2: "Q2 Frozen out", 3: "Q3 Shut out"}
