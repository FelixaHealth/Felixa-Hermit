"""The indicators ESC-01 to ESC-14, the stages S0 to S4 and the intensity scale, as in the specification (sections 2 to 4). One place, one version: applications select and word them, they never redefine them."""
from __future__ import annotations

ESC = {
    "ESC-01": {"name": "Targeted dismissiveness", "evidence": "Dismisses or belittles an expressed concern or contribution.", "kind": "harm", "floor": 1},
    "ESC-02": {"name": "Personal attack", "evidence": "Direct negative characterization of a person rather than their idea or action.", "kind": "harm", "floor": 2},
    "ESC-03": {"name": "Provocation", "evidence": "Targeted taunt, goading or antagonistic challenge.", "kind": "harm", "floor": 1},
    "ESC-04": {"name": "Repeated pressure", "evidence": "Demand is repeated or strengthened following refusal.", "kind": "harm", "floor": 2},
    "ESC-05": {"name": "Humiliation", "evidence": "Ridicule or degradation of an identifiable target.", "kind": "harm", "floor": 2},
    "ESC-06": {"name": "Intimidation", "evidence": "Explicit threatening or coercive communication.", "kind": "harm", "floor": 3},
    "ESC-07": {"name": "Retaliation", "evidence": "Explicit punitive communication linked to dissent, refusal or criticism.", "kind": "harm", "floor": 2},
    "ESC-08": {"name": "Reciprocal hostility", "evidence": "Two or more participants direct hostile conduct at one another.", "kind": "derived", "floor": 0},
    "ESC-09": {"name": "Collective targeting", "evidence": "Additional participants direct harmful messages at the same target.", "kind": "derived", "floor": 0},
    "ESC-10": {"name": "Coalition recruitment", "evidence": "Speaker asks others to exclude, oppose or target a person.", "kind": "harm", "floor": 1},
    "ESC-11": {"name": "Intensity increase", "evidence": "Later incident has stronger evidenced harm intensity than a prior linked incident.", "kind": "derived", "floor": 0},
    "ESC-12": {"name": "Frequency increase", "evidence": "Harmful events become more frequent across comparable adjacent windows.", "kind": "derived", "floor": 0},
    "ESC-13": {"name": "Boundary disregard", "evidence": "Identified harmful behaviour continues after an explicit stop request or boundary.", "kind": "derived", "floor": 0},
    "ESC-14": {"name": "De-escalation / repair", "evidence": "Acknowledgment, pressure cessation, accepted boundary, clarification or substantive repair.", "kind": "repair", "floor": 0},
}
BOUNDARY = "BND"          # not an indicator: a refusal or a stop request ("Please stop insulting me"). It is context, never harm.
HARM_CODES = tuple(k for k, v in ESC.items() if v["kind"] == "harm")
STAGES = {
    "S0": "Constructive / neutral", "S1": "Emerging tension", "S2": "Hostile incident", "S3": "Escalating conflict", "S4": "Polarization / breakdown",
}
INTENSITY = {0: "No endorsed targeted harmful conduct", 1: "Clear targeted dismissiveness, disrespect, provocation or belittling", 2: "Explicit personal attack, targeted humiliation, ridicule or coercive pressure", 3: "Explicit intimidation, serious nonviolent coercion or severe targeted hostility"}
STANCES = ("endorsed", "quoted", "reported", "rejected", "negated", "fiction", "humour", "unknown")
SOURCES = ("rules", "flag", "ai")
WINDOW = 6                  # messages in a frequency window (provisional)
WINDOW_MIN_INCIDENTS = 3    # incidents in the later window (provisional)
WINDOW_MIN_RISE = 2         # more than in the earlier window (provisional)
RECIPROCAL_MIN_INTENSITY = 2   # at least one side of a hostile exchange that goes both ways must be this strong (provisional): two taunts or two dismissals going both ways are friction (S1), not an escalating conflict
EPISODE_GAP_S = 4 * 3600    # silence that ends an episode when nothing else links the messages


def safe_codes(codes) -> list[str]:
    """The codes of a candidate that exist (ESC-xx or BND), in a fixed order, without repeats. Anything else is dropped: a model cannot add an indicator."""
    seen = set(c for c in (codes or ()) if c in ESC or c == BOUNDARY)
    return [c for c in list(ESC) + [BOUNDARY] if c in seen]

# What a harmful message is, in plain terms, for the "toxic escalation" view: an insult, humiliation, a threat, aggression (shouting, swearing at someone, an ultimatum) or hostility about who someone is (identity). A tag never changes a stage or an intensity.
TOXIC_TAGS = ("insult", "humiliation", "threat", "aggression", "identity")
REPAIR_TAGS = ("apology", "owning", "stopping", "listening", "restart")          # what a repair message does (the green flags): said sorry, took it back, will stop, listened, started again
IDENTITY_KINDS = ("homophobic", "racist", "sexist", "religious", "ableist")
TAG_OF_CODE = {"ESC-02": "insult", "ESC-05": "humiliation", "ESC-06": "threat"}


def safe_tags(tags) -> list[str]:
    """The tags that exist (insult, humiliation, threat, aggression, identity and identity:<kind>, and the repair tags), in a fixed order, without repeats. Anything else is dropped."""
    ok = set()
    for t in tags or ():
        t = str(t)
        if t in TOXIC_TAGS or t in REPAIR_TAGS or (t.startswith("identity:") and t[9:] in IDENTITY_KINDS): ok.add(t)
    return [t for t in list(TOXIC_TAGS) + ["identity:" + k for k in IDENTITY_KINDS] + list(REPAIR_TAGS) if t in ok]
