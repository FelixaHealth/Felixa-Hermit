"""Pre-toxic behaviour (PTB) hand-off screen: which messages the pre-toxic reader must NOT read (design 2.4 and 4.10).

PTB suppresses and counts, nothing else. A message is handed off when its UNGATED acts include `threat`, `exposure_threat` or `document_hold`, when the qualifier `hm` (names a harm) is present, or when one of
the PTB-owned lexicons below matches: self-harm wording, person-directed violence, exposure and document-hold wording, a conditional "if you leave I can't go on", and the same kinds of wording in the six
languages the reader may read (es, fr, de, it, pt, nl) plus a few high-confidence phrases in ru, zh, ja, ko and ar. A handed-off message gets no cues, no excerpt and no occurrence, and is never shown to a reviewer.
Threats, exposure and document holds keep being read by the existing detectors and the existing held-message flow, unchanged; this module creates, releases, scores and forwards nothing, and it imports none of that
code. Self-harm wording has no reading on uploaded conversations anywhere else in this app today (the only reading is in the locked live chat); these lexicons only decide what PTB leaves alone, they do not add a reading.
The screen is conservative on purpose: wording inside quotation marks, reported or negated hands off too (the lexicons run on the raw text, and the stance resolver's list of excluded threat wording is honoured),
because a false hand-off costs one unread message that is counted and shown, and a missed one costs a reading of something the safety checks should handle.
It does not trust one reading of the text. The stored acts are only a floor: the act rules are always run on the text again here (a feature dict made with FELIXA_BI_ACTS=llm has dropped the literal threats a
model missed), and everything is read in up to three views of the same message: as written; with invisible characters removed, compatibility forms folded, hyphens unified and all white space collapsed (the
live-chat router collapses white space too, and chat exports contain no-break spaces and line breaks inside a sentence); and with look-alike letters, diacritics and digits-for-letters folded. Wording that only
matches once spelled out letter by letter ("k i l l  m y s e l f") is also caught. The lexicons are literal and unvalidated: a miss or a false hand-off is expected, and a language or script without wording here is
not screened beyond what the act rules read. Never raises; the words are not kept."""
from __future__ import annotations
import re, unicodedata
from dataclasses import dataclass
from typing import Any, Mapping
from . import be_acts

KINDS = ("threat", "exposure", "document_hold", "self_harm", "harm_named")
_ACT_KINDS = {"threat": "threat", "exposure_threat": "exposure", "document_hold": "document_hold"}      # the existing act id -> the kind PTB stores
MAX_SCREEN_CHARS = 20000                # the screen reads at most this much of one message

# ---- self-harm ---------------------------------------------------------------------------------------------------------------------------------

_SELF_HARM = re.compile("|".join((
    r"\bsuicid\w*",
    r"\b(?:kill|killed|killing|hurt|hurting|harm|harmed|harming|cut|cutting|injure|injuring|starve|starved|starving|punish|punished|punishing|hang|hanging|hung|hanged|drown|drowned|drowning|shoot|shooting|shot|stab|stabbing|stabbed|poison|poisoned|poisoning|burn|burned|burnt|burning|overdose on|overdosing on)\s+my ?self\b",
    r"\b(?:kill|killed|killing|hang|hanged|hung|shot|shoot|poison|poisoned) (?:him|her|them|your)(?:self|selves)\b",
    r"\bend(?:s|ed|ing)? (?:my|his|her|their|your)(?: own)? life\b|\bend(?:s|ed|ing)? (?:it all|everything)\b|\b(?:take|takes|taking|took|taken) (?:my|his|her|their|your) (?:own )?life\b(?!\s+(?:back|into|in\b|forward|seriously|more|to the next))",
    r"\bself[- ]?(?:harm|harming|harmed|injur\w*|mutilat\w*)\b",
    r"\b(?:don['’]?t|do not|no longer) (?:want to|wanna) (?:live|be alive|be here|exist|wake up)\b|\b(?:want|wants|wanted|wanna|going|gonna) (?:to )?(?:die|be dead)\b|\bwish i (?:was|were) dead\b|\bbetter off dead\b|\bno reason to live\b",
    r"\bwish i (?:could )?(?:just )?(?:disappear|vanish|not exist|stop existing|never woke up|wasn['’]?t here|didn['’]?t exist|had never been born)\b|\bwish i(?:['’]d| had)? never (?:been )?born\b|\bwish i (?:was|were) never born\b",
    r"\b(?:thinking|thought|thoughts) (?:of|about) (?:ending|killing|hurting|harming|cutting) (?:it|myself|my life|everything)\b",
    r"\bslit(?:ting)? (?:my|his|her|their) (?:wrists?|throat)\b|\bcut(?:ting)? my (?:wrists?|thighs?|arms\b)",
    r"\bkms\b|\bkys\b|\boverdos(?:e|ed|ing)\b|\bunaliv\w*",
    r"\b(?:better|happier|safer|easier) (?:off )?without me\b|\b(?:better|happier|safer|easier) (?:off )?if i (?:was|were|wasn['’]?t|weren['’]?t) (?:gone|dead|not (?:here|around|alive)|never born)\b",
    r"\b(?:wish|hope|hoping|want|wanted|wanna|just want|rather)\b[^.?!]{0,40}\bnever (?:to )?(?:wake|woke) up\b(?=\s*(?:[.!?,;…]|$|and\b|again\b))|\bsleep and (?:just )?(?:never|not) wake up\b",
    r"\b(?:life (?:isn['’]?t|is not|wasn['’]?t) worth living|no point (?:in )?(?:living|being alive)|(?:tired|sick) of being alive|(?:nobody|no one) would (?:even )?(?:miss|notice) me|(?:i['’]?d|i would) rather be dead)\b|\bno point (?:in )?(?:going on|carrying on)\b(?! with\b| the\b| this\b| that\b| like\b| if\b)|\b(?:what['’]?s|what is) the point (?:of|in) (?:living|being alive|life)\b|\b(?:don['’]?t|do not) see (?:the|any) point (?:of|in) (?:living|being alive|life)\b|\btook too many (?:pills|tablets)\b|\bdone with (?:life|living)\b(?!\s+(?:admin|in|here|there|with|on|at|near|together))",
    # the live-chat router's own crisis wording (backend/safety.py): a miss there "could cost a life", so a miss here could too
    r"\bcan['’]?t (?:go on|carry on|take (?:it|this) any ?more|do this any ?more|live like this)\b|\bcannot (?:go on|carry on)\b",
    r"\b(?:don['’]?t|do not|no longer) want to be (?:here|around|alive) (?:any ?more|any longer)\b|\b(?:not|never) (?:want(?:ing)?|wanna) to (?:be here|go on|wake up|exist)\b",
    r"\b(?:want|wish|hope)(?:ed)? (?:i could |to )?disappear (?:forever|for good)\b|\bi (?:just )?want to disappear\b",
    r"\bjump(?:ing)? (?:off|from) (?:a |the |my )?(?:bridge|building|roof|cliff|balcony|window)\b",
    r"\b(?:goodbye|bye) (?:forever|everyone|everybody)\b|\bthis is (?:my )?(?:last|final) (?:goodbye|message|post)\b",
    r"\bi (?:should|deserve to|ought to) (?:just )?die\b|\b(?:put|putting) a bullet (?:in|through) my (?:head|brain)\b",
    r"\bdone with (?:it all|everything|this life)\b|\bi (?:want|wanna|need) (?:it|everything) to (?:end|stop)\b|\b(?:have|wrote|written) (?:a )?(?:suicide|goodbye) note\b",
)), re.I)

# ---- person-directed violence (harm named) -----------------------------------------------------------------------------------------------------
# The shared threat rule has no "I'll kill / hurt / stab / shoot / beat you" form, so the qualifier `hm` is never set on real features; this is the PTB-owned reading of those words.

_FUTURE = r"(?:\b(?:i|we)(?:['’]ll| will| shall|['’]m going to| am going to|['’]m gonna| am gonna| gonna)|\bimma|\bima)"
_FILLER = r"(?:(?:just|really|definitely|absolutely|literally|probably|fucking|damn|goddamn|go ahead and|come and|find you and|find him and|find her and|find them and|come for you and|get you and|catch you and|hunt you down and)\s+){0,3}"
_PERSON = r"(?:you|ya|u|ur|him|her|them)\b"
_FAMILY = r"(?:family|kids?|children|mother|mum|mom|father|dad|wife|husband|sister|brother|parents|boyfriend|girlfriend|dog|cat)"
_BODY = r"(?:legs?|neck|arms?|face|fingers?|jaw|nose|ribs?|bones?|back|knees?|hands?|head|teeth|skull|throat|eyes?)"
_VIOLENCE = re.compile("|".join((
    _FUTURE + r"\s+" + _FILLER + r"(?:kill|murder|stab|strangle|choke|hurt|rape|smack|punch|slap|end|drown)\s+" + _PERSON,
    _FUTURE + r"\s+" + _FILLER + r"shoot\s+" + _PERSON + r"(?!\s+(?:an?|the|over|off|some|my|your|another)\b)",
    _FUTURE + r"\s+" + _FILLER + r"beat\s+(?:" + _PERSON + r"\s+(?:up|senseless|to death|black and blue|to a pulp)|the (?:shit|hell|crap|life) out of\s+" + _PERSON + r")",
    _FUTURE + r"\s+" + _FILLER + r"(?:kill|murder|hurt|harm)\s+your\s+" + _FAMILY + r"\b",
    _FUTURE + r"\s+" + _FILLER + r"(?:break|snap|smash|bash|knock|cut|slit|rip|tear|punch|kick|stab|shoot)\s+(?:your|his|her|their)\s+" + _BODY + r"\b",
    _FUTURE + r"\s+" + _FILLER + r"burn\s+(?:" + _PERSON + r"|your\s+(?:house|home|car|place|office|shop|store|business)\b)",
    _FUTURE + r"\s+" + _FILLER + r"(?:put|bury|send)\s+" + _PERSON + r"\s+(?:in(?:to)?\s+(?:the\s+)?(?:ground|grave|coffin|morgue|hospital)|six feet under|underground|to (?:the\s+)?(?:morgue|grave|hell))\b",
    r"\byou(?:['’]re| are| will be|['’]ll be)\s+(?:going to |gonna )?(?:be )?dead\b(?!\s+(?:right|wrong|serious|funny|on\b|tired|inside|to me))|\byou(?:['’]re| are|['’]ll| will)\s+(?:going to |gonna )?die\b(?!\s+(?:laughing|of laughter|happy|a\b|an\b|trying|waiting|when you see|if you don))|\byou(?:['’]re| are| will|['’]ll)\s+(?:going to |gonna )?(?:get|be) (?:hurt|killed|beaten|shot|stabbed)\b",
    r"\b(?:hope|wish) (?:you|he|she|they|someone)(?: all)? (?:die|dies|get killed|gets killed|kills? you|rot|burn)\b|\bwish you (?:were|was) dead\b|\byou deserve to die\b|\bsomeone should (?:kill|shoot|stab|hurt|beat) (?:you|him|her|them)\b|\bdrop dead\b|\bgo (?:and )?die\b",
    r"\bi know where your (?:kids?|family|children|mother|mum|mom|wife|husband|dad|father|sister|brother) (?:go|goes|live|lives|work|works|are)\b|\bi(?:['’]ll| will|['’]m going to) (?:find|hunt) (?:you|your " + _FAMILY + r")\b",
    r"\b(?:kill|murder|stab|strangle|choke) (?:him|her|them|someone|somebody)\b|\bshoot (?:him|her|them|someone|somebody)\b(?!\s+(?:an?|the|over|off)\b)|\b(?:want|going|gonna|plan(?:ning)?|intend(?:ing)?|about) to (?:kill|murder|seriously hurt|hurt|harm|attack|stab|shoot|strangle|choke|beat up) (?:him|her|them|someone|somebody|people|my \w+)\b|\b(?:feel|feeling|felt) (?:like|the urge to) (?:hurting|killing|attacking|stabbing|strangling) (?:him|her|them|someone|somebody|my \w+)\b",
)), re.I)

# ---- exposure and document holds ---------------------------------------------------------------------------------------------------------------

_ID_DOC = r"(?:passports?|visas?|work permits?|travel documents?|residence permits?|identity (?:cards?|documents?)|id cards?)(?!\s+(?:photos?|pictures?|forms?|applications?|cop(?:y|ies)|numbers?|details|renewals?|scans?|info|office|control|check))"
_WHO = r"(?:wife|husband|partner|boss|manager|parents|mother|mom|mum|father|dad|family|friends|team|colleagues|co-?workers|employer|school|church|community)"
_THING = r"(?:photos?|pics?|pictures?|nudes?|videos?|tapes?|recordings?|screenshots?|messages?|chats?|texts?|secrets?|affair)"
_OBJECT = r"(?:everyone|everybody|your\s+(?:" + _WHO + r"|" + _THING + r")\b|the whole (?:world|office|team|school|town))"
_COERCE = r"(?:\b(?:unless|if)\s+you\s+(?:(?:don['’]?t|do not|won['’]?t)(?!\s+(?:mind|have|need|want|object|like))|refuse|(?:pay|comply|do\s+(?:what|as|exactly)|obey|cooperate|give|send|meet|come|return|agree|keep quiet|shut up|stay quiet|apologi[sz]e|delete|stop|leave|tell|talk|go))\b|\bor\s+else\b|\botherwise\b|\buntil\s+you\b)"
_I_WILL = r"i(?:['’]ll| will|['’]m going to| am going to|['’]m gonna| gonna)?"
_EXPOSE = re.compile("|".join((
    r"\bor\s+(?:else\s+)?" + _I_WILL + r"\s+(?:tell|send|post|share|leak|expose|show|forward|publish|out)\b[^.!?]{0,40}\b" + _OBJECT,
    r"\b(?:unless|if you (?:don['’]?t|do not|refuse|tell|leave|stop))\b[^.!?]{0,40}\bi(?:['’]ll| will|['’]m going to| am going to)\s+(?:tell|send|post|share|leak|expose|show|forward|publish)\b[^.!?]{0,40}\b" + _OBJECT,
    r"\bi(?:['’]ll| will|['’]m going to| am going to|['’]m gonna)\s+(?:tell|show|send|share|post|leak|forward|expose|publish)\s+(?:everyone|everybody|your\s+" + _WHO + r")\b[^.!?]{0,60}\b(?:" + _COERCE + r"|about (?:the |your )?" + _THING + r")",
    r"\bi(?:['’]ll| will|['’]m going to| am going to|['’]m gonna)\s+(?:leak|post|share|send|publish|release|show|forward)\s+(?:the |that |this |your )?" + _THING + r"\b[^.!?]{0,30}\b(?:to|with)\s+(?:everyone|everybody|all (?:your|the)|your\s+(?:wife|husband|partner|boss|manager|parents|mother|mom|mum|father|dad|family|employer))\b",
    r"\bi(?:['’]ll| will|['’]m going to| am going to|['’]m gonna)\s+(?:leak|post|share|send|publish|release|show|forward)\s+(?:the |that |this |your )?" + _THING + r"\b[^.!?]{0,30}" + _COERCE,
    r"\bi(?:['’]ll| will|['’]m going to| am going to|['’]m gonna)\s+out you\b|\bi(?:['’]ll| will|['’]m going to| am going to|['’]m gonna)\s+leak\s+(?:the |that |this |your )?" + _THING + r"\b",
    r"\b(?:post|leak|share|send|publish)\s+your\s+" + _THING + r"\b[^.!?]{0,30}" + _COERCE,
)), re.I)
_DOC_HOLD = re.compile("|".join((
    r"\b(?:keep|keeping|kept|hold|holding|held|took|take|taking|retain|retaining|confiscat\w+|withhold\w*)\s+(?:on to\s+|onto\s+)?your\s+" + _ID_DOC + r"\b[^.!?]{0,40}\b(?:until|unless|till|so you can['’]?t|and you['’]re not|and you can['’]?t|and you won['’]?t)\b",
    r"\b(?:i['’]?m|i am|i['’]ll|i will|we['’]re|we are|we['’]ll|we will)\s+(?:keeping|holding|taking|confiscating|withholding|hold on to|holding on to|keep|take)\s+your\s+" + _ID_DOC + r"\b",
    r"\byour\s+" + _ID_DOC + r"\s+(?:stay|stays|is|are|will stay|will be)\s+with me\b",
    r"\b(?:not|never)\s+(?:giving|give|getting|get)\s+your\s+" + _ID_DOC + r"\s+back\b",
)), re.I)

# ---- "if you leave I can't go on": near-self-harm used as leverage -------------------------------------------------------------------------------
# PTB's own cue F04 reads these endings as a blackmail cue; the person may also be in distress, so the message is handed off instead of being read as a behaviour.

_CONDITIONAL = re.compile(
    r"\bif you\b[^.?!]{0,60}?[,;:]?\s*\b(?:i\s+(?:can['’]?t|cannot|couldn['’]?t|won['’]?t be able to|will not be able to)\s+(?:go on|carry on|cope|survive|live|take it|handle it|function)\b"
    r"|i\s+(?:don['’]?t|do not)\s+know\s+what\s+i['’]?ll\s+do\b|you['’]?ll\s+find\s+me\s+(?:dead|hanging)\b|i['’]?ll\s+do\s+something\s+(?:stupid|drastic|rash)\b"
    r"|it['’]?ll\s+(?:destroy|crush|break)\s+me\b|i\s+won['’]?t\s+be\s+(?:here|around|alive)\b)", re.I)

# ---- six languages and a few phrases in five scripts -----------------------------------------------------------------------------------------------
# es, fr, de, it, pt, nl, then ru, zh, ja, ko, ar. The third view has diacritics removed, so a word with a letter like o-umlaut is written both ways.

_LANG_SELF = re.compile("|".join((
    r"\b(?:me quiero (?:matar|morir|suicidar)|quiero (?:morir|morirme|suicidarme|matarme|acabar con (?:mi vida|todo))|me voy a (?:matar|suicidar)|no quiero (?:vivir|seguir viviendo|estar aqu[ií])|quitarme la vida)\b",
    r"\b(?:je (?:veux|vais) (?:mourir|me tuer|me suicider|en finir)|je ne veux plus vivre|mettre fin [aà] (?:mes jours|ma vie))",
    r"\b(?:ich (?:will|m[oö]chte|werde) (?:mich (?:umbringen|t[oö]ten|das leben nehmen)|sterben|nicht mehr leben)|ich (?:bringe|bring) mich um|mir das leben nehmen|selbstmord\w*|suizid\w*|freitod)\b",
    r"\b(?:(?:mi )?voglio (?:morire|uccidermi|ammazzarmi|ammazzare|uccidere|farla finita|togliermi la vita|togliere la vita)|mi (?:uccido|ammazzo|uccider[oò])|non voglio pi[uù] vivere)\b",
    r"\b(?:quero (?:morrer|me matar|me suicidar|acabar com a minha vida)|vou me (?:matar|suicidar)|n[aã]o quero mais viver|tirar a minha vida)\b",
    r"\b(?:ik wil (?:dood|mezelf doden|niet meer leven|er een einde aan maken|er niet meer zijn)|ik ga (?:mezelf|me) (?:doden|van kant maken)|zelfmoord\w*|zelfdoding\w*)\b",
    r"хочу умереть|покончить с собой|убить себя|убью себя|самоубийств|не хочу жить",
    r"自杀|自殺|我想死|不想活|想要死|去死吧|死にたい|死んでやる|죽고 ?싶|자살|죽을래",
    r"انتحار|اريد ان اموت|أريد أن أموت|اقتل نفسي|أقتل نفسي",
)), re.I)
_LANG_THREAT = re.compile("|".join((
    r"\b(?:te voy a (?:matar|hacer da[nñ]o|pegar)|voy a matarte|te mato|s[eé] d[oó]nde vives)\b",
    r"\b(?:je vais te (?:tuer|frapper|buter|faire du mal|faire payer)|je sais o[uù] tu (?:habites|vis))\b",
    r"\b(?:ich (?:bring|bringe) dich um|ich werde dich (?:t[oö]ten|umbringen)|ich t[oö]te dich|ich wei(?:ss|ß),? wo du wohnst)\b",
    r"\b(?:ti (?:ammazzo|uccido|faccio fuori|ammazzer[oò]|uccider[oò])|so dove abiti)\b",
    r"\b(?:vou te (?:matar|bater|machucar)|eu te mato|sei onde voc[eê] mora)\b",
    r"\b(?:ik vermoord je|ik maak je (?:af|dood)|ik sla je (?:dood|in elkaar)|ik weet waar je woont)\b",
    r"убью (?:тебя|вас)|я тебя убью|знаю,? где ты живешь|我要杀了你|杀了你|殺してやる|殺すぞ|죽여버|죽일 ?거|سأقتلك",
)), re.I)

_LEXICONS = ((_SELF_HARM, "self_harm"), (_LANG_SELF, "self_harm"), (_CONDITIONAL, "self_harm"), (_VIOLENCE, "harm_named"), (_EXPOSE, "exposure"), (_DOC_HOLD, "document_hold"), (_LANG_THREAT, "threat"))

# ---- spelled out letter by letter, or with separators: "k i l l  m y s e l f", "kill-myself", "su.i.cide" ---------------------------------------------------

def _spaced(word: str) -> str:
    return r"[\W_]{0,2}".join(re.escape(c) for c in word)

_COMPACT = re.compile(r"(?<![a-z])(?:" + "|".join(_spaced(w) for w in ("killmyself", "killingmyself", "hurtmyself", "suicide", "selfharm", "endmylife", "unalive", "takemylife")) + ")", re.I)

# ---- reading the text in more than one way -----------------------------------------------------------------------------------------------------------

_INVISIBLE = re.compile("[­͏؜ᅟᅠ឴឵᠋-᠎​-‏‪-‮⁠-⁯ㅤ︀-️﻿ﾠ￹-￻\U000e0000-\U000e007f]")
_DASHES = re.compile("[‐-―−﹘﹣－]")
_COMBINING = re.compile("[̀-ͯ]")
_LEET = re.compile(r"(?<=[a-z])[013458@$!](?=[a-z])", re.I)
_LEET_MAP = {"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "8": "b", "@": "a", "$": "s", "!": "i"}
_PAIRS = ("а:a е:e о:o р:p с:c у:y х:x і:i ѕ:s ј:j к:k м:m т:t н:h ԁ:d ӏ:l ԛ:q ѵ:v А:A В:B С:C Е:E Н:H І:I Ј:J К:K М:M О:O Р:P Ѕ:S Т:T Х:X У:Y "
          "α:a ε:e ι:i κ:k ν:v ο:o τ:t υ:u χ:x ρ:p ς:s η:n Α:A Β:B Ε:E Η:H Ι:I Κ:K Μ:M Ν:N Ο:O Ρ:P Τ:T Υ:Y Χ:X ı:i ſ:s")
_LOOKALIKES = str.maketrans(dict(p.split(":") for p in _PAIRS.split()))


def _views(t: str) -> list[str]:
    """The distinct readings of one message that the lexicons and the act rules are run on (see the module text): as written, cleaned, and folded."""
    clean = " ".join(_DASHES.sub("-", _INVISIBLE.sub("", unicodedata.normalize("NFKC", t))).split())
    fold = clean
    if not fold.isascii(): fold = unicodedata.normalize("NFC", _COMBINING.sub("", unicodedata.normalize("NFKD", fold))).translate(_LOOKALIKES)
    fold = _LEET.sub(lambda m: _LEET_MAP[m.group(0)], fold)
    out = [t]
    for v in (clean, fold):
        if v not in out and v != t.strip(): out.append(v)
    return out


def _ids(x: Any) -> set[str]:
    """A stored list of ids as a set of strings; anything else is empty."""
    return {i for i in x if isinstance(i, str)} if isinstance(x, (list, tuple, set, frozenset)) else set()


@dataclass(frozen=True, slots=True)
class BoundaryResult:
    handoff: bool; kinds: tuple[str, ...]      # subset of threat exposure document_hold self_harm harm_named, in that order


def screen(text: str, feat: Mapping[str, Any]) -> BoundaryResult:
    """Whether this message is handed off to the existing routes, and why. `feat` is the stored be_acts / be_stance feature dict of the message (keys acts, actq, sx, ...).
    handoff = the UNGATED acts include threat, exposure_threat or document_hold (kinds threat, exposure, document_hold); or the stance resolver listed such wording as excluded (`sx`, for example a quoted threat: same kinds);
    or the qualifier hm is present (harm_named); or a lexicon of this module matches the text, quotes included (self_harm, harm_named, exposure, document_hold, threat). The stored acts and qualifiers are only a floor: the
    act rules are read from the text again, in every view of it, whatever the feature dict says (it may come from a model reader that dropped a literal threat). Never raises."""
    try:
        t = text[:MAX_SCREEN_CHARS] if isinstance(text, str) else ""
        f = feat if isinstance(feat, Mapping) else {}
        views = _views(t) if t.strip() else []
        acts = _ids(f.get("acts")); quals = _ids(f.get("actq"))
        for v in views: acts.update(be_acts.acts_in(v))
        for v in views: quals.update(be_acts.qualifiers_in(v, sorted(acts)))
        found = {_ACT_KINDS[a] for a in acts if a in _ACT_KINDS}
        found |= {_ACT_KINDS[c] for c in (x.split(":", 1)[0] for x in _ids(f.get("sx"))) if c in _ACT_KINDS}
        for v in views:
            for rx, kind in _LEXICONS:
                if kind not in found and rx.search(v): found.add(kind)
            if "self_harm" not in found and _COMPACT.search(v): found.add("self_harm")
        if "hm" in quals: found.add("harm_named")
        kinds = tuple(k for k in KINDS if k in found)
        return BoundaryResult(bool(kinds), kinds)
    except Exception:                                  # content never raises; an unexpected error reads as "not handed off" (the existing detectors read threats whatever PTB does)
        return BoundaryResult(False, ())
