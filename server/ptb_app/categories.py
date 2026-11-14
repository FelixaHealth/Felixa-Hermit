"""The 12 categories of the Focus step, the many-to-many mapping from the 131 catalogue behaviours to them, local routing of a free-text question, and the plain answers.

Categories are a way to ask a question about MESSAGES ("Is anyone trying to ..." is the owner's wording of the question; an answer never names a person as anything, it says what the messages show).
A category does not detect anything by itself. It is a view over the behaviours the engine already reads: a behaviour can belong to several categories, and every behaviour belongs to at least one.

MAPPING (see MAPPING_RULES, each with a short reason): first the family rule (every behaviour of a family gets that family's home category or categories), then behaviour rules that add categories where the
specific behaviour fits a question the family does not cover. Nothing is removed by a later rule. `categories_of(bid)` is the result; `reasons_of(bid)` lists the reasons that placed it.

Honesty about what can be answered: the engine runs a behaviour as `active` (flags are listed), `shadow` (computed, never listed) or `deferred` (not run). `assessable` counts them per category. A category with no
active behaviour (or, in one run, none whose needs were met) answers `cannot_assess_yet`, which is NOT the same as `nothing_reached_threshold` ("looked, nothing reached the level to list it")."""
from __future__ import annotations
import re
from functools import lru_cache
from typing import Iterable, Mapping, Sequence

from .engine import ptb_catalogue, ptb_specs

# id, key, name, short name, behavioural context, what Felixa looks for, plain question
_CATS = [
    ("trust", "Trust Erosion", "Making others doubt someone", "doubts about someone, hints that they cannot be believed, sly remarks", "Is anyone trying to make others lose trust in someone?"),
    ("manipulation", "Covert Manipulation", "Steering what others decide or do, in a hidden way", "guilt, quiet pressure, leaving things out, help that comes with strings", "Is anyone secretly trying to control or influence others?"),
    ("influence", "Social Influence and Persuasion", "Shaping what others think or do", "asking again and again, emotional appeals, \"everyone does it\", pressure to go along", "Who is influencing others, and how?"),
    ("taking_sides", "Division and Polarization", "Setting people or groups apart", "\"us against them\", spreading distrust, backing one side against another", "Is anyone trying to turn people against each other?"),
    ("exclusion", "Exclusion and Isolation", "Leaving someone out or cutting them off", "keeping people out, putting people off, inviting only some, keeping distance", "Is anyone being left out or pushed away from the group?"),
    ("reputation", "Reputation and Credibility", "Changing how others see someone", "rumours, hints, picking on someone, doubting their skills or honesty", "Is anyone trying to make someone else look bad?"),
    ("pressure", "Boundaries and Autonomy", "Making it hard for someone to say no", "asking again after a no, guilt, pressure to give in", "Is anyone pushing others to do things they don't want to do?"),
    ("dependency", "Dependency and Attachment", "Making someone lean too much on one person", "special treatment, being the only one, help that depends on a favour, putting off own choices", "Is anyone trying to make someone overly dependent on them?"),
    ("power", "Authority and Power", "Using rank or status to get a way", "pulling rank, hinting at authority, unfair rules, holding back information", "Is anyone using their position or influence to control others?"),
    ("provocation", "Emotional Provocation", "Stirring up strong feelings", "baiting, hidden hostility, nonstop criticism, trying to make someone defensive", "Is anyone trying to upset, anger or provoke others?"),
    ("conflict", "Conflict Seeding", "Starting arguments between other people", "twisting what was said, passing on only part of the story, stirring up distrust or anger", "Is anyone quietly causing problems or disagreements between people?"),
    ("hiding", "Concealment and Accountability Avoidance", "Hiding or dodging responsibility", "denying, changing the story, vague answers, passing the blame", "Is anyone trying to hide what they are doing or avoid taking responsibility?"),
]
SHORT = {"trust": "Trust", "manipulation": "Manipulation", "influence": "Influence", "taking_sides": "Taking Sides", "exclusion": "Exclusion", "reputation": "Reputation", "pressure": "Pressure",
         "dependency": "Dependency", "power": "Power and Control", "provocation": "Provocation", "conflict": "Creating Conflict", "hiding": "Hiding Responsibility"}
KEYS = tuple(c[0] for c in _CATS)
ID_OF = {k: f"cat{i}" for i, k in enumerate(KEYS, 1)}
KEY_OF = {v: k for k, v in ID_OF.items()}
IDS = tuple(ID_OF[k] for k in KEYS)

# ---- the mapping -----------------------------------------------------------------------------------------------------------------------------------------------------------------

def _fam(letter, cats, reason): return {"scope": "family", "match": letter, "categories": tuple(cats), "reason": reason}
def _beh(ids, cats, reason): return {"scope": "behaviour", "match": tuple(ids.split()), "categories": tuple(cats), "reason": reason}


MAPPING_RULES: list[dict] = [
    # -- by family: the home of every behaviour in it
    _fam("A", ["provocation"], "Brushing off or invalidating what someone says tends to draw a defensive reply."),
    _fam("B", ["provocation"], "Sarcasm, contempt and put-downs are wording that invites an angry or hurt reaction."),
    _fam("C", ["provocation"], "Persistent blame and criticism aimed at the person are wording that provokes a defensive reply."),
    _fam("D", ["hiding"], "Quiet resistance and veiled hints keep the message deniable and hard to challenge."),
    _fam("E", ["exclusion"], "Going silent or pulling away reduces someone's participation in the exchange."),
    _fam("F", ["manipulation"], "Guilt, urgency and emotional leverage are indirect ways to steer a decision."),
    _fam("G", ["dependency"], "Blowing hot and cold keeps someone waiting on the next sign of warmth."),
    _fam("H", ["hiding"], "Denial, shifting stories and evasion make it hard to hold anyone to what was said."),
    _fam("I", ["taking_sides", "conflict"], "Turning people against each other and carrying stories between them set up division and disagreement."),
    _fam("J", ["exclusion"], "Gatekeeping and leaving people out reduce who takes part."),
    _fam("K", ["pressure"], "Pushing past limits, checking up and secrecy requests weaken someone's ability to say no."),
    _fam("L", ["power"], "Pulling rank and using procedure as a stick rely on status rather than on the point itself."),
    _fam("M", ["provocation"], "Baiting and escalating wording is aimed at a reaction."),
    _fam("N", ["hiding"], "A non-apology or an apology with a demand avoids owning what happened."),
    # -- by behaviour: where a behaviour also answers another question
    _beh("A01", ["hiding"], "Rejecting a concern without addressing it deflects responsibility for it."),
    _beh("A03 B03 B06 B11", ["trust"], "Dismissing credibility, backhanded praise, insinuation and faux concern all cast doubt on someone."),
    _beh("A03 B01 B03 B05 B06 B07 B08 B12 B13 C01 C10", ["reputation"], "Wording that belittles someone's competence, reliability or standing in front of others shapes how they are seen."),
    _beh("A04", ["power"], "Listening only if a condition is met is a way to set terms for the other person."),
    _beh("A05 A08", ["exclusion", "power"], "Silencing or talking over someone narrows who gets heard."),
    _beh("A06 M02", ["conflict", "hiding"], "Re-stating what someone said in a changed form can start a disagreement about something that was not said."),
    _beh("A07 D08", ["pressure"], "Joking past an objection brushes a boundary aside."),
    _beh("A09", ["reputation", "exclusion"], "Leaving a contribution unacknowledged shapes how someone is seen and whether they feel part of the group."),
    _beh("B04", ["trust"], "A loaded question can plant a doubt without saying it."),
    _beh("B09", ["exclusion"], "Questioning whether someone belongs reduces their place in the group."),
    _beh("B10", ["power"], "Talking down sets one speaker above another."),
    _beh("M10", ["reputation"], "Ridicule by quoting or calling someone out changes how they are seen."),
    _beh("B12 M09", ["influence", "reputation"], "Doing it for an audience shapes what the group thinks and how someone is seen."),
    _beh("M09", ["taking_sides"], "A pile-on lines a group up against one person."),
    _beh("B11", ["manipulation"], "Concern used as cover steers the other person."),
    _beh("C04 C05 C06 C09", ["hiding"], "Turning blame back or onto someone else deflects responsibility."),
    _beh("C07", ["manipulation", "pressure"], "A ledger of past favours is used to create an obligation."),
    _beh("D01 D04 D06", ["provocation"], "Veiled hostility is wording that can provoke."),
    _beh("D03", ["manipulation"], "A reminder of sacrifice is a guilt appeal."),
    _beh("D07 E04 E06", ["manipulation", "dependency"], "Warmth, support or presence that depends on doing what is asked is conditional approval."),
    _beh("E01", ["manipulation", "pressure"], "Silence announced until a condition is met presses for compliance."),
    _beh("E02", ["provocation"], "Stonewalling tends to escalate the other person's reaction."),
    _beh("F01 F02 F03 F04 F06 F07 F11", ["pressure"], "Guilt, repetition, urgency and obligation press for a yes."),
    _beh("F03 F06 F07 F08 F11 F12", ["influence"], "Urgency, favours, flattery, small steps and what others do are ordinary levers to shape an action."),
    _beh("F05", ["hiding"], "Casting oneself as the victim can move attention away from one's own part."),
    _beh("F09 F10", ["dependency"], "Intense affection or a crisis used as leverage ties someone closer."),
    _beh("G01 G02 G03 G04 G05 G06", ["manipulation"], "Intermittent warmth and promises steer someone's behaviour through uncertainty."),
    _beh("G06", ["hiding"], "Mixed signals leave the message ambiguous and deniable."),
    _beh("H02 H08 H10 H03", ["trust"], "Contradicting what someone saw, or what the record shows, shakes trust in what they say or remember."),
    _beh("H02 H09 H05", ["manipulation"], "Changing the account or the terms steers the other person."),
    _beh("H04", ["provocation"], "Counter-accusation after being challenged tends to escalate."),
    _beh("H09", ["manipulation", "conflict"], "Telling only part of what was said is selective information and can set others against each other."),
    _beh("I01", ["pressure", "influence"], "Bringing in other people to press a point shapes what someone does."),
    _beh("I02 I05 I06 I07", ["reputation", "trust"], "Gossip, back-channel criticism and smears change how someone is seen and whether they are trusted."),
    _beh("I03", ["influence"], "An invitation to side with someone shapes opinions."),
    _beh("I04", ["exclusion"], "Dividing people separates them from each other."),
    _beh("I08", ["provocation"], "Stirring is aimed at a reaction."),
    _beh("I09 I10", ["hiding"], "Speaking through others or switching roles makes it hard to say who said what to whom."),
    _beh("J02 J04 J05 J07", ["power"], "Controlling who gets information, a seat or a turn is control of access."),
    _beh("J04", ["manipulation"], "Holding back information is selective information."),
    _beh("J01 J08", ["taking_sides"], "Using the group to punish, or to answer a complaint, sets people against each other."),
    _beh("K02 K06", ["dependency", "power"], "Checking up and controlling decisions discourage independent choices."),
    _beh("K03", ["exclusion", "dependency"], "Language that cuts someone off from other people narrows their contacts and increases reliance."),
    _beh("K04 K07", ["hiding"], "Asking for secrecy or erasing the record makes behaviour hard to challenge."),
    _beh("K05", ["trust", "dependency", "conflict"], "Accusing someone of jealousy plants suspicion and discourages other connections."),
    _beh("L02 L04", ["pressure"], "Pointing to the record or threatening to document presses for compliance."),
    _beh("L03", ["pressure"], "Copying a manager adds status pressure."),
    _beh("L05 L06", ["reputation"], "Correcting someone in public, or setting them up to fail, shapes how their competence is seen."),
    _beh("L07", ["hiding", "reputation"], "Taking credit or dumping blame moves responsibility and changes how people are seen."),
    _beh("L08", ["pressure"], "Excess checking by message leaves little room to act alone."),
    _beh("M02 M03 M11", ["hiding"], "Changing the subject or the argument avoids the point and the responsibility."),
    _beh("M02", ["conflict"], "Answering an argument nobody made creates a disagreement."),
    _beh("M04", ["trust"], "Concern used to cast doubt on someone."),
    _beh("N04 N06", ["pressure", "manipulation"], "Repair that comes with a demand presses for a return to how things were."),
]

_RULE_TEXT = {"family": "family", "behaviour": "behaviour"}


@lru_cache(maxsize=1)
def _mapping() -> tuple[Mapping[str, tuple[str, ...]], Mapping[str, tuple[str, ...]]]:
    cat = ptb_catalogue.load()
    cats: dict[str, list[str]] = {b: [] for b in cat.behaviours}; why: dict[str, list[str]] = {b: [] for b in cat.behaviours}
    for r in MAPPING_RULES:
        targets = [b.id for b in cat.behaviours.values() if b.family == r["match"]] if r["scope"] == "family" else [b for b in r["match"] if b in cat.behaviours]
        for b in targets:
            for k in r["categories"]:
                c = ID_OF[k]
                if c not in cats[b]: cats[b].append(c)
            if r["reason"] not in why[b]: why[b].append(r["reason"])
    order = {c: i for i, c in enumerate(IDS)}
    return ({b: tuple(sorted(v, key=order.get)) for b, v in cats.items()}, {b: tuple(v) for b, v in why.items()})


def categories_of(behaviour_id: str) -> tuple[str, ...]:
    return _mapping()[0].get(behaviour_id, ())


def reasons_of(behaviour_id: str) -> tuple[str, ...]:
    return _mapping()[1].get(behaviour_id, ())


def behaviours_of(category_id: str) -> tuple[str, ...]:
    return tuple(b for b, cs in _mapping()[0].items() if category_id in cs)


def status_of(behaviour_id: str) -> str:
    """active, shadow or deferred in this build's specification set."""
    try: return ptb_specs.load().get(behaviour_id).status
    except KeyError: return "deferred"


def assessable(category_id: str) -> dict:
    out = {"active": 0, "shadow": 0, "deferred": 0}
    for b in behaviours_of(category_id): out[status_of(b)] += 1
    return out


# ---- guiding sub-questions (plain, kind, about messages); each narrows the answer to the listed behaviours of its category ----------------------------------------------------------

def _sq(key, items):
    return [(f"{key}.{i}", text, tuple(ids.split())) for i, (text, ids) in enumerate(items, 1)]


_SUB = {}
for _k, _items in {
    "trust": [("Do some messages cast doubt on whether someone can be believed or relied on?", "A03 H03 H08 H10 B06"),
              ("Are there hints or loaded questions that suggest something is wrong with someone, without saying it outright?", "B04 B06 B11 M04"),
              ("Do messages say one thing to someone and another thing about them?", "I02 I05 I06 I07"),
              ("Do messages make someone doubt their own memory of what happened?", "H02 H03 K05")],
    "manipulation": [("Are guilt or past favours used to get a yes?", "F01 F04 F05 F06 D03 C07"),
                     ("Does warmth, help or attention seem to depend on doing what is asked?", "D07 E01 E04 E06 G02 G03"),
                     ("Is part of the story left out or retold to steer a decision?", "H09 J04 H05"),
                     ("Does a kind word come right before a request?", "F08 F09 G01 G05")],
    "influence": [("Are people nudged by what everyone else does or thinks?", "F12 M09 B12"),
                  ("Are urgency, favours or flattery used to shape what someone does?", "F03 F06 F08"),
                  ("Are other people brought in to back up a request?", "I01 I03"),
                  ("Does a small ask grow into bigger ones?", "F07 F11")],
    "taking_sides": [("Do messages push people to pick a side?", "I03 I04 J08 M09"),
                     ("Is someone talked about to others instead of to their face?", "I02 I05 I06 I09"),
                     ("Are other people used to carry messages or pressure?", "I01 I09 I10"),
                     ("Is a disagreement between others being stirred up?", "I08 I04 I07")],
    "exclusion": [("Is someone kept out of information, decisions or meetings?", "J02 J04 J05"),
                  ("Are invitations or attention given to some people and not others?", "J03 J06 J07 J08"),
                  ("Do messages go quiet or pull away from someone?", "E02 E03 E05 E07"),
                  ("Do messages tell someone they do not belong, or discourage contact with others?", "B09 K03 J01")],
    "reputation": [("Are someone's skills or reliability being questioned?", "B01 A03 L06 C10"),
                   ("Are labels or put-downs used about someone?", "B13 B08 B07 C01"),
                   ("Is someone being talked down to other people?", "I02 I05 I06 I07"),
                   ("Is someone corrected or called out in front of others?", "L05 B12 M10 M09")],
    "pressure": [("Does the asking carry on after someone has said no?", "F02 K01 K08"),
                 ("Are guilt or obligation used so that someone says yes?", "F01 F04 F06"),
                 ("Is there a rush or a deadline pressing for a quick yes?", "F03 F11 L02"),
                 ("Is a boundary brushed aside, joked off or checked up on?", "D08 A07 K02 L08")],
    "dependency": [("Does closeness or support seem to depend on doing what is asked?", "D07 E04 E06 G07"),
                   ("Is someone discouraged from deciding or acting on their own?", "K06 K02"),
                   ("Is someone being pulled away from other people?", "K03 K05"),
                   ("Do warm and cold messages swing back and forth?", "G01 G02 G04 G05 F09")],
    "power": [("Is rank, a title or someone higher up used to press a point?", "L01 L03"),
              ("Are rules, records or procedure used as a stick?", "L02 L04"),
              ("Is information held back, or are decisions made without others?", "J04 J05 K06 J02"),
              ("Is someone set up to fail, or is their work taken over?", "L06 L07 L05")],
    "provocation": [("Are there messages that seem meant to get a reaction?", "M01 M07 M08"),
                    ("Is there sarcasm or mockery?", "B01 B02 B07 B08 B04"),
                    ("Is criticism repeated, or aimed at the person rather than the matter?", "C01 C03 C10 C02"),
                    ("Are there personal attacks or exchanges of rudeness?", "M05 M06 C04")],
    "conflict": [("Are things passed on to others in a way that could start a disagreement?", "I02 I09 H09"),
                 ("Is what someone said retold in a way that changes it?", "M02 A06 H09"),
                 ("Do messages encourage suspicion or resentment?", "I08 K05 I03"),
                 ("Are people being set against each other?", "I04 I10")],
    "hiding": [("Do messages dodge a direct question or concern?", "A01 H07 D05 M03 M11"),
               ("Is responsibility pushed onto someone else?", "C04 C05 C06 L07 F05"),
               ("Are apologies vague or tied to a condition?", "N01 N02 N03 N05 N06"),
               ("Does the story change, get denied, or the record disappear?", "H01 H03 H05 K07 K04")],
}.items():
    _SUB[_k] = _sq(_k, _items)
SUB_BY_ID = {sid: (ID_OF[k], text, ids) for k, subs in _SUB.items() for sid, text, ids in subs}


def sub_questions_of(category_id: str) -> list[tuple[str, str, tuple[str, ...]]]:
    return _SUB[KEY_OF[category_id]]


def options() -> list[dict]:
    out = []
    for i, (key, name, ctx, looks, q) in enumerate(_CATS, 1):
        cid = ID_OF[key]
        out.append({"id": cid, "key": key, "name": name, "context": ctx, "looks_for": looks, "question": q, "short_name": SHORT[key],
                    "sub_questions": [{"id": sid, "text": text} for sid, text, _ in _SUB[key]], "assessable": assessable(cid)})
    return out


def category_name(category_id: str) -> str:
    return next(n for k, n, *_ in _CATS if ID_OF[k] == category_id)


def category_question(category_id: str) -> str:
    return next(c[4] for c in _CATS if ID_OF[c[0]] == category_id)


def category_short(category_id: str) -> str:
    return SHORT[KEY_OF[category_id]]


# ---- routing a free-text question --------------------------------------------------------------------------------------------------------------------------------------------------

_KW = {
    "trust": ["trust", "distrust", "mistrust", "doubt", "believ", "credib", "reliab", "unreliab", "suspici", "insinuat", "accus", "honest", "dishonest", "memory", "lose faith"],
    "manipulation": ["manipul", "guilt", "secret", "control", "steer", "influenc", "conditional", "behind my back", "mind game", "gaslight", "sweet talk"],
    "influence": ["influenc", "persuad", "convinc", "everyone", "peer", "opinion", "nudg", "social proof", "follow", "conform", "suggest", "push an idea"],
    "taking_sides": ["side", "against each other", "divid", "polari", "us and them", "us versus", "triang", "gossip", "camp", "turn people", "faction", "ally", "alliance"],
    "exclusion": ["exclu", "left out", "leave out", "ignor", "isolat", "not invited", "invite", "outsider", "belong", "gatekeep", "pushed away", "cold shoulder", "ghost"],
    "reputation": ["reputation", "look bad", "smear", "rumo", "gossip", "credit", "discredit", "competen", "incompeten", "embarrass", "humiliat", "put down", "belittl", "call out", "public"],
    "pressure": ["pressure", "push", "no means", "said no", "refus", "boundar", "demand", "insist", "nag", "keep asking", "pester", "guilt", "obligat", "comply", "hurry", "deadline"],
    "dependency": ["depend", "rely", "clingy", "needy", "attach", "exclusive", "only me", "without me", "alone", "controlling", "possessive", "jealous", "hot and cold", "love bomb"],
    "power": ["power", "boss", "manager", "rank", "authority", "status", "position", "superior", "hierarch", "policy", "procedure", "escalat", "hr", "above me"],
    "provocation": ["provok", "anger", "angry", "upset", "bait", "sarcas", "mock", "insult", "rude", "wind up", "trigger", "annoy", "hostil", "react", "attack", "disrespect", "overreact"],
    "conflict": ["conflict", "disagree", "argument", "fight", "stir", "drama", "trouble", "tension", "misrepresent", "twist", "distort", "resent", "feud"],
    "hiding": ["hide", "hiding", "hidden", "responsib", "accountab", "blam", "excuse", "deny", "denial", "evad", "dodge", "deflect", "apolog", "vague", "ambigu", "cover", "deniab", "admit"],
}
_WORD = re.compile(r"[a-z']+")


def route_keywords(text: str) -> list[str]:
    """Category ids for a free-text question, closest first (at most three), by local keyword matching. Empty when nothing matches. No model, no network.
    A keyword has to START a word (so "manipul" finds "manipulation", but "side" is not found in "aside", "anger" not in "danger", "resent" not in "present", "rely" not in "surely")."""
    low = " " + " ".join(_WORD.findall((text or "").lower())) + " "
    scores = []
    for i, key in enumerate(KEYS):
        s = 0
        for kw in _KW[key]:
            if (" " + kw) in low: s += 2 if " " in kw else 1
        if s: scores.append((-s, i, ID_OF[key]))
    scores.sort()
    return [c for _, _, c in scores[:3]]


ROUTE_SCHEMA = {"type": "object", "properties": {"categories": {"type": "array", "items": {"type": "string", "enum": list(KEYS)}, "maxItems": 3}}, "required": ["categories"]}


def route_prompt(text: str) -> tuple[str, str]:
    """System and user text for a model that may refine the routing. It sees only the person's question and the category list, never the conversation."""
    system = ("You sort a question about a written conversation into the closest of twelve categories of message behaviour. You never judge people. "
              "Reply with one JSON object: {\"categories\": [up to three keys, closest first]}. Use only the keys listed.")
    user = "Categories:\n" + "\n".join(f"- {k}: {category_question(ID_OF[k])}" for k in KEYS) + "\n\nQuestion: " + (text or "")[:400]
    return system, user


def parse_route(answer: str) -> list[str]:
    import json
    try: d = json.loads(answer)
    except (ValueError, TypeError): return []
    arr = d.get("categories") if isinstance(d, dict) else None
    if not isinstance(arr, list): return []
    out = []
    for k in arr:
        if isinstance(k, str) and k in ID_OF and ID_OF[k] not in out: out.append(ID_OF[k])
    return out[:3]


# ---- the focus plan and the answers -------------------------------------------------------------------------------------------------------------------------------------------------

def plan_focus(focus: Mapping | None, routed: Sequence[str] | None = None) -> dict:
    """Turns the request's focus (already validated: category ids, question ids, free_text) into what to answer.
    {all: bool, categories: [ids], questions: [ids], free_text: str|None, routed: [ids], unmatched: bool, asks: [{category_id, question_id, question, behaviours|None}]}.
    Omitted or empty focus = all categories. A ticked sub-question adds its category. Free text adds the categories it was routed to (`routed` from the caller; keyword routing when None)."""
    focus = focus or {}; cats = [c for c in focus.get("categories") or [] if c in KEY_OF]; qs = [q for q in focus.get("questions") or [] if q in SUB_BY_ID]
    free = (focus.get("free_text") or "").strip() or None
    if focus.get("none") and not cats and not qs and not free:           # no category is taken under consideration: nothing is asked (an empty list, without this, is "all")
        return {"all": False, "none": True, "categories": [], "questions": [], "free_text": None, "routed": [], "unmatched": False, "asks": []}
    for q in qs:
        c = SUB_BY_ID[q][0]
        if c not in cats: cats.append(c)
    explicit = [c for c in cats]; r: list[str] = []; unmatched = False
    if free:
        r = list(routed) if routed is not None else route_keywords(free)
        unmatched = not r
    fallback_all = unmatched and not explicit            # nothing to go on: ask everything, and say so
    for c in r:
        if c not in cats: cats.append(c)
    all_cats = not cats or fallback_all
    if all_cats: cats = list(IDS)
    cats = [c for c in IDS if c in cats]
    asks = []
    for c in cats:
        picked = [q for q in qs if SUB_BY_ID[q][0] == c]
        if picked:
            for q in picked: asks.append({"category_id": c, "question_id": q, "question": SUB_BY_ID[q][1], "behaviours": SUB_BY_ID[q][2]})
        elif c in explicit or all_cats:
            asks.append({"category_id": c, "question_id": None, "question": category_question(c), "behaviours": None})
    if free and not unmatched:
        for c in r: asks.append({"category_id": c, "question_id": "free_text", "question": free[:200], "behaviours": None})
    return {"all": all_cats, "none": False, "categories": cats, "questions": qs, "free_text": free, "routed": r, "unmatched": unmatched, "asks": asks}


def _plural(n: int, one: str, many: str) -> str:
    return one if n == 1 else many


def answer_for(ask: Mapping, flags: Sequence[Mapping], run_assessable: Mapping[str, bool]) -> dict:
    """One answer card. `flags` are the described flags of the run (each with `categories`, `in_context`); `run_assessable` says, per behaviour id, whether this run could assess it (active and its needs met)."""
    cid = ask["category_id"]; subset = set(ask["behaviours"]) if ask.get("behaviours") else None
    pool = [b for b in behaviours_of(cid) if subset is None or b in subset]
    mine = [f for f in flags if cid in f["categories"] and (subset is None or f["behaviour"]["id"] in subset)]
    here = sorted((f for f in mine if f["in_context"]), key=lambda f: (-f["risk"]["value"], f["behaviour"]["id"], f["key"]))
    other = len(mine) - len(here)
    base = {"category_id": cid, "question": ask["question"], "flag_keys": [f["key"] for f in here]}
    if ask.get("question_id"): base["question_id"] = ask["question_id"]
    if here:
        top = here[0]; n = len(here); who = top["actor"] + (f" to {top['target']}" if top["target"] else "")
        occ = top["occurrences"]
        s = (f"We found {n} {_plural(n, 'flag', 'flags')} that {_plural(n, 'fits', 'fit')} this question. The strongest is “{top['behaviour']['name']}”, strength {top['risk']['level']} ({top['risk']['level_name']}), "
             f"in {occ} {_plural(occ, 'message', 'messages')} from {who}.")
        return {**base, "state": "found", "summary": s, "strongest": {"level": top["risk"]["level"], "level_name": top["risk"]["level_name"]}}
    extra = f" {other} {_plural(other, 'more flag is', 'more flags are')} less usual for your context. {_plural(other, 'It is', 'They are')} listed apart on the results page." if other else ""
    if not any(run_assessable.get(b) for b in pool):
        why = "Felixa cannot answer this yet. It does not read what this question needs, or not with the Engine you chose."
        if any(status_of(b) == "active" for b in pool): why = "Felixa could not answer this time. It needed something that was missing, like an AI or times on the messages."
        return {**base, "state": "cannot_assess_yet", "summary": why + " That is not the same as finding nothing. It does not mean all is well." + extra, "strongest": None}
    said = "Not detected for this question in your context at your Sensitivity." if other else "Not detected for this question at your Sensitivity."          # (a flag that is less usual for the context is listed apart: it is not "not detected" for the question)
    return {**base, "state": "nothing_reached_threshold", "summary": said + " Felixa can miss hints, so this does not mean all is well." + extra, "strongest": None}


def run_assessable_map(missing_needs: Mapping[str, Sequence[str]]) -> dict[str, bool]:
    """Per behaviour: active in this build and none of its needs unmet in this run. Shadow and deferred behaviours are never listed, so they never count."""
    return {b: status_of(b) == "active" and not missing_needs.get(b) for b in _mapping()[0]}


def build_focus(plan: Mapping, flags: Sequence[Mapping], run_assessable: Mapping[str, bool]) -> dict:
    return {"all": plan["all"], "categories": list(plan["categories"]), "questions": list(plan["questions"]), "free_text": plan["free_text"], "routed": list(plan["routed"]),
            "answers": [answer_for(a, flags, run_assessable) for a in plan["asks"]], **({"none": True} if plan.get("none") else {})}          # `none` is only there when no category was taken under consideration
