"""Contexts: which behaviours are 'in context' for a setting, and the descriptive life/work areas.

The engine has no per-context profile (its prompt profile follows the model tag, not the setting, and its specs are one set), so a context does NOT change what the engine detects. It decides which of the
behaviours that were found are shown as 'in context' and which under 'Other behaviours found' (in_context=false). 'general' puts everything in context. The areas inside a context are descriptive
labels: they go into the summary and into the wording of the question, and nothing is detected per area.
One thing a context does set: the BANTER level, how much friendly teasing the reading of exchanges lets pass (the Escalation page and its Disagreement tab: escalation_adapter, talk_flow). Each context starts at the
level that usually fits it (`banter_default`) and the person may pick another one. It does not reach the engine, the flags, the patterns or the other Tracks.

Behaviour families are the letters A..N of the catalogue. CONTEXT_FAMILIES lists, per context, the families that are in context. CONTEXT_REASONS gives, per context and per family, a short plain reason why that
family is in context there or is less usual there (every context has a reason for every family; `reason()` reads them). FAMILY_REASONS is the older one-line reason per family for the whole mapping.

Names: "Government" became "Public institutions" (key `public_institutions`). The old key `government` and the old area keys are still accepted from old clients (`canonical`, `canonical_area`), but they are
never shown in the options. "Customer service" is new."""
from __future__ import annotations

FAMILY_REASONS = {
    "A": "Dismissing what someone says can happen in any exchange.",
    "B": "Sarcasm and belittling can happen in any exchange.",
    "C": "Blame and criticism of the person rather than the matter can happen in any exchange.",
    "D": "Quiet resistance and veiled payback are common where people cannot say no openly.",
    "E": "Going silent until a condition is met can happen in any exchange.",
    "F": "Guilt and pressure appeal to closeness or obligation, which is strongest in personal and small-group settings.",
    "G": "Blowing hot and cold is a pattern of personal closeness; it is rarely meaningful in workplace or public-body writing.",
    "H": "Making someone doubt what they saw or said can happen in any exchange.",
    "I": "Pressure through third parties and turning people against each other happens wherever groups form.",
    "J": "Exclusion and gatekeeping happen wherever there is a group to belong to.",
    "K": "Pushing past limits, checking up and isolating tend to show in close or ongoing relationships and in communities.",
    "L": "Pulling rank and using procedure as a weapon need a hierarchy or rules, which private life mostly lacks.",
    "M": "Baiting and escalating are common in public and group writing.",
    "N": "Apologies that carry a demand matter wherever there is a relationship or a dispute to repair.",
}

ALL_FAMILIES = tuple("ABCDEFGHIJKLMN")
FAMILY_NAMES = {"A": "Dismissing", "B": "Sarcasm and belittling", "C": "Blame and criticism", "D": "Quiet resistance", "E": "Going silent", "F": "Guilt and pressure", "G": "Hot and cold",
                "H": "Doubting what was said", "I": "Pressure through others", "J": "Exclusion and gatekeeping", "K": "Pushing past limits", "L": "Pulling rank", "M": "Baiting and escalating", "N": "Apologies with a demand"}

CONTEXT_FAMILIES = {
    "general": ALL_FAMILIES,
    "workplace": tuple("ABCDEFHIJKLMN"),
    "customer_service": tuple("ABCDEFHIKLMN"),
    "online_community": tuple("ABCDEHIJKLM"),
    "private": tuple("ABCDEFGHIJKMN"),
    "public_institutions": tuple("ABCDEHIJKLMN"),
}

# Why each family is in context for the two new settings, or less usual there. One short plain sentence each.
_CUSTOMER_SERVICE = {
    "A": "Brushing off a complaint is the most common way a customer is let down.",
    "B": "Sarcasm or a put-down in a reply to a customer breaks the service.",
    "C": "Blaming the customer, or blaming the agent, turns a problem into a fight.",
    "D": "Polite words with a cold tone, or help given the least possible way, show up in tickets.",
    "E": "A ticket that goes quiet until the customer gives in is a known problem.",
    "F": "Urgency and guilt can push a sale, a renewal or a payment.",
    "G": "Blowing hot and cold is about personal closeness, which a service chat rarely has.",
    "H": "Denying what was promised, or changing the story, matters in refunds and complaints.",
    "I": "Threats to go to a manager, a review or social media can add pressure from outside.",
    "J": "Keeping someone out of a group is not what service chats are about.",
    "K": "Pushing past a no matters in sales, renewals and collections.",
    "L": "Pulling rank or quoting policy as a stick shows up when a case is escalated.",
    "M": "Baiting and heated replies are common in live chat and social care.",
    "N": "A sorry that comes with a demand, or no real sorry, is common in complaints.",
}
_PUBLIC_INSTITUTIONS = {
    "A": "Dismissing a person's concern matters when a public body must listen.",
    "B": "Belittling a citizen or a colleague does not fit public service.",
    "C": "Blame aimed at a person rather than the matter hurts fair process.",
    "D": "Stalling and quiet resistance are common where people cannot say no openly.",
    "E": "Letters and requests that go unanswered until someone gives up matter here.",
    "F": "Guilt and emotional pressure are not usual in official writing.",
    "G": "Blowing hot and cold is about personal closeness, which official writing rarely has.",
    "H": "Denying what the record shows, or changing the story, matters for accountability.",
    "I": "Pressure through third parties, such as an official or a lobby, happens in public life.",
    "J": "Gatekeeping and holding back information matter for access to public services.",
    "K": "Secrecy requests, erasing records and pushing past limits matter where records and fair process count.",
    "L": "Pulling rank and using procedure as a stick need rules and a hierarchy, which public bodies have.",
    "M": "Baiting and escalating are common in public meetings and consultations.",
    "N": "Apologies that carry a demand matter wherever there is a dispute to repair.",
}
_GENERAL = {f: "No special setting. Every pattern counts." for f in ALL_FAMILIES}
_LESS_USUAL = "This is less usual for the context you chose, so it is listed under Other patterns found."

CONTEXT_REASONS: dict[str, dict[str, str]] = {"general": _GENERAL, "customer_service": _CUSTOMER_SERVICE, "public_institutions": _PUBLIC_INSTITUTIONS}

CONTEXTS = [
    {"key": "general", "label": "General", "description": "No special setting. Every pattern counts.", "areas": []},
    {"key": "workplace", "label": "Workplace", "description": "Colleagues, teams, bosses and customers at work.", "areas": [
        ("project", "Project work"), ("conflict", "Conflict between colleagues"), ("performance", "Performance and feedback"), ("meetings", "Meetings"),
        ("hiring", "Hiring and starting a job"), ("customer", "Customer-facing work"), ("leadership", "Leadership and management"), ("remote", "Remote work and email")]},
    {"key": "customer_service", "label": "Customer service", "description": "Customers, agents and support teams: tickets, calls and chats.", "areas": [
        ("complaints", "Complaints"), ("refunds_returns", "Refunds and returns"), ("sales_renewals", "Sales and renewals"), ("tech_support", "Technical support"),
        ("billing_collections", "Billing and collections"), ("onboarding", "Onboarding"), ("escalations", "Escalations"), ("live_chat_social", "Live chat and social care"),
        ("vip_enterprise", "VIP and enterprise accounts")]},
    {"key": "online_community", "label": "Online community", "description": "Social media, games, forums and other places online.", "areas": [
        ("social_media", "Social media"), ("gaming", "Gaming"), ("forums", "Forums and groups"), ("comments", "Comment sections"),
        ("live_chat", "Live chat and streams"), ("creator_fan", "Creators and fans")]},
    {"key": "private", "label": "Private conversation", "description": "Personal chats about everyday life.", "areas": [
        ("relationship", "Relationship"), ("family", "Family"), ("friendship", "Friendship"), ("work_life", "Work and life balance"), ("school", "School and study"),
        ("health_care", "Health and care"), ("money", "Money"), ("living_together", "Living together")]},
    {"key": "public_institutions", "label": "Public institutions", "description": "Offices, councils, courts, agencies and other public bodies.", "areas": [
        ("service_desk", "Public service desk"), ("permits_licences", "Permits and licences"), ("procurement_contracts", "Procurement and contracts"), ("council_meetings", "Council and committee meetings"),
        ("courts_legal", "Courts and legal process"), ("enforcement_inspections", "Enforcement and inspections"), ("consultations", "Public consultations"), ("international_relations", "International relations")]},
]
BY_KEY = {c["key"]: c for c in CONTEXTS}
KEYS = tuple(c["key"] for c in CONTEXTS)

# Old names, still accepted from old clients and never shown. "Government" is now "Public institutions"; its six old areas map to the nearest new one.
ALIASES = {"government": "public_institutions"}
AREA_ALIASES = {"public_institutions": {"public_service": "service_desk", "citizen_contact": "service_desk", "procurement": "procurement_contracts", "council": "council_meetings",
                                         "policing_justice": "enforcement_inspections", "diplomacy": "international_relations"}}
ACCEPTED_KEYS = KEYS + tuple(ALIASES)

# Banter: how much friendly teasing the reading of exchanges lets pass. The words are the page's own (GET /api/options `banter_levels`); the logic is escalation_adapter.run(banter=...) and talk_flow.run(banter=...).
# Standard is how PTB read before the setting existed. Strict and Relaxed are provisional: they are not validated on chats that people labelled.
BANTER_LEVELS = [
    {"key": "strict", "label": "Strict", "text": "A laugh or a friendly word makes a dig milder. It does not make it disappear."},
    {"key": "standard", "label": "Standard", "text": "A laugh or a friendly word can excuse a dig or an insult. A dig or an insult with no laugh is still marked."},
    {"key": "relaxed", "label": "Relaxed", "text": "Mild digs and a plain \"shut up\" pass as banter. They stop passing when the other person objects or hits back. They also stop when the digs keep coming, pile up on one person, or follow an attack. Insults with no laugh, ultimatums and pressure are still marked."},
]
BANTER_KEYS = tuple(b["key"] for b in BANTER_LEVELS)
BANTER_DEFAULT = "standard"
BANTER_BY_CONTEXT = {"online_community": "relaxed", "customer_service": "strict", "public_institutions": "strict"}          # every other context starts at Standard


def canonical(key: str) -> str:
    """The key the app uses: an old key (government) becomes its new one (public_institutions); anything else is returned as it is."""
    return ALIASES.get(key, key)


def canonical_area(context: str, area: str) -> str:
    """The area key the app uses for a context (an old area key becomes the new one)."""
    return AREA_ALIASES.get(canonical(context), {}).get(area, area)


def banter_default(context: str) -> str:
    """The banter level a context starts at (an old key such as `government` is read as its new one)."""
    return BANTER_BY_CONTEXT.get(canonical(context), BANTER_DEFAULT)


def banter_of(context: str, chosen: str | None) -> str:
    """The level a run uses: the one the person picked, else the one their context starts at."""
    return chosen if chosen in BANTER_KEYS else banter_default(context)


def banter_label(level: str) -> str:
    return next((b["label"] for b in BANTER_LEVELS if b["key"] == level), "Standard")


def banter_options() -> list[dict]:
    """GET /api/options `banter_levels`: key, label and what the level does, in plain words."""
    return [dict(b) for b in BANTER_LEVELS]


def options() -> list[dict]:
    """GET /api/options `contexts`: only the current names (the old key `government` is never listed)."""
    return [{"key": c["key"], "label": c["label"], "description": c["description"], "banter": banter_default(c["key"]), "areas": [{"key": k, "label": l} for k, l in c["areas"]]} for c in CONTEXTS]


def area_labels(context: str, keys: list[str]) -> list[str] | None:
    """Labels of the chosen areas, or None when a key does not belong to the context. Old area keys of the old names are accepted."""
    ctx = canonical(context); names = dict(BY_KEY[ctx]["areas"]); out = []
    for k in keys:
        k = canonical_area(ctx, k)
        if k not in names: return None
        if names[k] not in out: out.append(names[k])
    return out


def valid_area_keys(context: str) -> list[str]:
    return [k for k, _ in BY_KEY[canonical(context)]["areas"]]


def in_context(context: str, family: str) -> bool:
    return family in CONTEXT_FAMILIES.get(canonical(context), ALL_FAMILIES)


def reason(context: str, family: str) -> str:
    """A short plain reason why `family` is in context for `context`, or is less usual there. Every context has one for every family."""
    ctx = canonical(context)
    got = CONTEXT_REASONS.get(ctx, {}).get(family)
    if got: return got
    return FAMILY_REASONS[family] if in_context(ctx, family) else _LESS_USUAL + " " + FAMILY_REASONS[family]


def mapping(context: str) -> list[dict]:
    """The whole mapping of one context: per family its name, whether it is in context and the reason."""
    ctx = canonical(context)
    return [{"family": f, "name": FAMILY_NAMES[f], "in_context": in_context(ctx, f), "reason": reason(ctx, f)} for f in ALL_FAMILIES]
