"""Claims the app must never make, found by FIELDS and RELATIONS instead of whole sentences (the wording guard's third wave, `wording.py` calls this module).

THREE KINDS OF CLAIM, each said in any voice (active, passive, hedged, impersonal, with or without a subject, with a message number):
  1. PROOF   a claim about the TRUTH of the analysis: the pattern is real, genuine, correct, accurate, reliable, certain, obvious; it is confirmed, verified, established, supported, backed up; the messages
             confirm / back up / bear out the finding; it is clear that ...; there is no doubt; nothing else explains it; "a clear case of"; "holds up".
  2. SAFE    a claim about the SAFETY or the health of the chat: no sign of pressure in these messages, nobody pushes anyone, the lack of flags is reassuring, a loving / supportive / healthy relationship,
             the couple communicate well, the tone is positive throughout.
  3. ROLE    a soft verdict that gives a person a role or a rank: "looks like the weaker party", "seems to be a people pleaser", "plays the role of the giver", "pressure by Marla".
Also here: the extra look-alike letters (Armenian, Coptic, squared and circled letters ...), a word that mixes alphabets, an attack word broken by a stray space.
And `drop_denied`: a claim that is only DENIED or only talked about is no claim ("does not mean that the flag is correct", "cannot be sure that the reading is accurate", "it is too early to say that the pattern is confirmed",
"do not read this as a sign that the chat is healthy", "the claim that the loop is real has not been checked"). It takes the denied part out of the view before the rules above read it, and gives it back (does nothing) when the denial
holds a second negation or a word that turns the claim round ("nothing suggests the pattern is not real"), when a second clause follows, or when the rest of the sentence endorses it. For the "safe" rules only a denied GOOD word counts
("does not show any pressure" is a claim of safety).

WHY FIELDS: a list of whole sentences is always one sentence short. A claim is a SUBJECT that is not a person (the pattern, the finding, this, it, the messages, the chat ...), a LINK (is, seems, remains, has been)
and a word from a small closed field (real, true, correct, confirmed, certain, reassuring ...). The field is short and the link is grammar, so a new sentence with a new subject or a new voice is still found.
What stays: a person SAYING it ("Ted says the plan is fine": the caller takes it out first), a question, a negation of an epistemic word ("not confirmed", "not certain", "is not clear yet"), a hedge
("may be real", "very likely real", "95% sure it is real" when the app's own number is explained), a thing asked for ("proof of the payment"), an ordinary object of talk (the meeting is confirmed for Friday, the deadline is real),
and a word used before an ordinary noun ("genuine care", "clear nos", "reassuring language").

TO CLOSE A HOLE: put the word in the right field below (a field is a set of words, not a sentence), add the sentence to the matching table of tests/test_audit3_claims.py, run that file and tests/test_audit2_guard.py (their
tables of plain sentences show at once what the new word blocks by mistake). Look at BOTH directions each time: a new word in a field also refuses the honest sentence that denies it (section 6 of the test file holds 129 of them).

Every function is pure and never raises (the caller turns an error into "block")."""
from __future__ import annotations
import functools, re, unicodedata

# ======================================================================================================================================================================================================
# 0. LOOK-ALIKE LETTERS beyond Cyrillic and Greek (merged into wording._LOOK_ALIKE)
# ======================================================================================================================================================================================================
LOOK_ALIKE_MORE: dict[str, str] = {
    # Armenian
    "օ": "o", "Օ": "O", "ո": "n", "ս": "u", "գ": "q", "ց": "g", "հ": "h",
    # Cyrillic and Greek letters the first table did not have
    "г": "r", "ь": "b", "п": "n", "ԛ": "q", "ԝ": "w", "ѡ": "w", "ѵ": "v", "ҽ": "e", "ғ": "f", "ς": "c", "ϳ": "j", "ϻ": "M", "ϸ": "p", "ϙ": "q", "ϼ": "p",             # (the lunate sigma and the Greek symbols become ς, κ, ρ, ε under NFKC first)
    # signs and IPA letters that read as a Latin letter
    "×": "x", "ɓ": "b", "ɗ": "d", "ɛ": "e", "ɦ": "h", "ɨ": "i", "ʝ": "j", "ƙ": "k", "ɭ": "l", "ɱ": "m", "ɲ": "n", "ɔ": "o", "ƥ": "p", "ʠ": "q", "ɾ": "r", "ʂ": "s", "ƫ": "t", "ʉ": "u", "ʋ": "v", "ɯ": "w",
    "ɣ": "y", "ʐ": "z", "ƴ": "y", "ꜰ": "f", "ꜱ": "s", "ᴦ": "r", "ɕ": "c", "ɟ": "j", "ɖ": "d", "ɠ": "g", "ɫ": "l", "ɳ": "n", "ɼ": "r", "ʈ": "t", "ɹ": "r", "ʜ": "h",
}
# Coptic: the capital letters are the even code points from 2C80, the small ones follow
for _cp, _lat in ((0x2C80, "a"), (0x2C82, "b"), (0x2C88, "e"), (0x2C8E, "h"), (0x2C92, "i"), (0x2C94, "k"), (0x2C98, "m"), (0x2C9A, "n"), (0x2C9E, "o"), (0x2CA2, "p"), (0x2CA4, "c"), (0x2CA6, "t"), (0x2CA8, "y"), (0x2CAC, "x")):
    LOOK_ALIKE_MORE[chr(_cp)] = _lat.upper(); LOOK_ALIKE_MORE[chr(_cp + 1)] = _lat
# squared, negative circled and negative squared Latin capitals and the regional indicators (NFKC leaves these alone)
for _base in (0x1F130, 0x1F150, 0x1F170, 0x1F1E6):
    for _i in range(26): LOOK_ALIKE_MORE[chr(_base + _i)] = chr(ord("A") + _i)

_SCRIPT_CACHE: dict[str, str] = {}


def script_of(ch: str) -> str:
    """The script of a letter ("LATIN", "CYRILLIC", "ARMENIAN" ...), from its Unicode name."""
    s = _SCRIPT_CACHE.get(ch)
    if s is None:
        try: s = unicodedata.name(ch).split(" ")[0]
        except ValueError: s = "?"
        _SCRIPT_CACHE[ch] = s
    return s


_WORD_LETTERS = re.compile(r"[^\W\d_]+", re.U)


def mixed_script_word(raw: str, known=()) -> bool:
    """Whether a word of the sentence mixes Latin letters with letters of another alphabet that the look-alike table does not know ("tօxic" with an Armenian o it did not know): no real English word has that, it is a trick.
    A purely Cyrillic or Greek name is no mix, and a mix whose foreign letters are all in `known` is read in folded form by the families."""
    t = unicodedata.normalize("NFKC", str(raw))
    for m in _WORD_LETTERS.finditer(t):
        w = m.group(0)
        if w.isascii(): continue
        sc = {script_of(c) for c in w}
        if "LATIN" in sc and len(sc) > 1 and any(script_of(c) != "LATIN" and c not in known for c in w): return True
    return False


# ======================================================================================================================================================================================================
# 1. SMALL TOOLS
# ======================================================================================================================================================================================================
_WORD = re.compile(r"[A-Za-z0-9%][A-Za-z0-9'’%-]*")
_COP_SET = frozenset("is are was were be been being seems seem seemed appears appear appeared looks look looked remains remain remained stays stay stayed proves prove proved sounds sound feels feel".split())
_COP_NEG = frozenset(("isn't", "aren't", "wasn't", "weren't"))
_INTENS = frozenset("""very really quite truly fully totally completely entirely perfectly absolutely highly extremely so too rather pretty fairly reasonably clearly obviously also still just simply both equally largely mostly mainly generally
essentially basically indeed undoubtedly certainly actually wholly well strongly firmly amply widely independently doubly further repeatedly all even only now yet already always""".split())
_HEDGE = frozenset("""may might could can possibly perhaps maybe probably likely unlikely potentially if whether unless when would than label labels percent % confidence confident chance probability likelihood partly partially somewhat slightly""".split())
_NEG_WORDS = frozenset("not never hardly barely nothing nobody none cannot without".split())
_ADV_LY_NOT = frozenset("reply family early daily only friendly lovely likely unlikely elderly italy july ugly silly holy belly jelly supply apply rely ally bully fly".split())
_DET = frozenset("the this that these those a an every each all both any some their his her its our my your another such one".split())
_PERSON_PRON = frozenset("he she i you we him her me us".split())
_CAP_SKIP = frozenset("""the this that these those it its there here some many most few several both each every all any no none one two three four five six seven eight nine ten after before when while if once since because although though whether
unless until but and or so then also still even just only not never always often sometimes again messages message replies reply requests request questions question answers answer words word tone wording topics topic lines line texts text
nothing nobody everyone everybody everything someone somebody something another other others such what who whom whose how why where which level levels screening in flags flag patterns pattern hints hint strength praise help thanks sorry please
findings finding results result analysis signs sign signals signal loops loop cycles cycle readings reading claims claim concerns concern evidence proof record data numbers timeline timing facts fact case cases chat conversation exchange thread
yes maybe perhaps now today tonight tomorrow yesterday overall clearly obviously honestly indeed""".split())

# subjects that are the analysis itself (a "right" or "wrong" or "solid" about them is a verdict) -------------------------------------------------------------------------------------------------------------
META = frozenset("""pattern patterns finding findings flag flags hint hints result results analysis analyses claim claims reading readings interpretation interpretations loop loops cycle cycles signal signals sign signs concern concerns
suspicion suspicions conclusion conclusions case cases assessment assessments hypothesis theory explanation explanations observation observations picture trend trends indication indications evidence record data numbers number count counts
check checks method model engine ai felixa app tool level levels picture story account conclusion inference diagnosis idea impression read inferences deduction deductions verdict verdicts judgment judgement judgments impressions estimate estimates score scores rating ratings
percentage percentages probability probabilities calculation calculations statistics metrics logic reasoning argument arguments premise premises hypotheses""".split())
# things people talk about in a chat: "the deadline is real", "the meeting is confirmed for Friday", "the answer is clear" are plain facts about the chat, not claims about the analysis
ORDINARY = frozenset("""deadline deadlines offer offers request requests promise promises plan plans price prices invoice invoices payment payments appointment appointments meeting meetings booking bookings reservation reservations order orders
delivery deliveries address addresses name names date dates time times day days answer answers question questions reply replies apology apologies excuse excuses reason reasons reminder reminders task tasks job jobs trip trips party dinner lunch
no yes refusal boundary limit limits ticket tickets flight flights visit visits call calls schedule schedules shipment arrival departure refund deposit attendance detail details password code account email file photo document receipt
registration room seat table report reports amount fee fees rent bill bills loan loans debt favour favor gift present word words joke jokes story stories news weather traffic train bus car storm message messages text texts line lines sentence tone wording language""".split())


def _tokens(seg: str):
    return [(m.group(0), m.start(), m.end()) for m in _WORD.finditer(seg)]


def _sentence_head(view: str, pos: int) -> str:
    cut = max(view.rfind(c, 0, pos) for c in ".;!?:")
    return view[cut + 1:pos]


def _clause_head(view: str, pos: int) -> str:
    head = _sentence_head(view, pos)
    cut = head.rfind(",")
    head = head[cut + 1:] if cut >= 0 else head
    parts = re.split(r"\b(?:but|however|although|though|yet|while|whereas)\b", head, flags=re.I)
    return parts[-1]


def _is_adverb(w: str) -> bool:
    w = w.lower()
    return w in _INTENS or (len(w) > 4 and w.endswith("ly") and w not in _ADV_LY_NOT)


_HEDGE_MODAL = frozenset("may might could possibly perhaps maybe probably likely unlikely potentially than".split())
_HEDGE_COND = frozenset("if whether unless when whenever once suppose assuming provided".split())
_HOW_SURE = re.compile(r"\bhow\s+(?:sure|certain|likely|confident|strongly|well|reliable|real|true|accurate)\b", re.I)
_WOULD_BE_WRONG = re.compile(r"\b(?:would|will|is|was)\s+(?:be\s+)?(?:wrong|a\s+mistake|unfair|unwise|silly|rash|foolish|absurd|misleading|dishonest|incorrect|untrue|false|unreasonable|irresponsible)\s+to\b", re.I)
_CAN_SAY = re.compile(r"\b(?:can|may)\s+(?:(?:also|now|already|safely|fairly|honestly|easily|reasonably|confidently|simply|then)\s+)*(?:say|tell|state|assert|conclude|confirm|claim|prove|show|see|verify|establish|know|declare|affirm|be\s+(?:sure|certain|confident|positive))\b", re.I)


def _hedged(view: str, pos: int, strict: bool = False) -> bool:
    """A hedge, a condition or an explanation of the app's own confidence number in the same sentence before `pos` ("may be real", "if the pattern is real", "95% means the AI is quite sure it is real"). `strict` keeps only
    the words that make a claim uncertain (not "can", "when" or a percent sign): the idioms of certainty ("You can rely on this finding") are not excused by "can"."""
    head = _sentence_head(view, pos)
    if _HOW_SURE.search(head): return True                                                           # "How sure we are that it is real": the app's own label of its confidence
    if not strict: head = _WOULD_BE_WRONG.sub(" ", _CAN_SAY.sub(" ", head))                                                    # "We can say that the pattern is correct" says it; "can" there is no hedge
    words = [w.lower() for w, _a, _b in _tokens(head)][-14:]
    if strict:
        modal = any(w in _HEDGE_MODAL for w in words)
        cond = any(w in _HEDGE_COND for w in [x.lower() for x, _a, _b in _tokens(head[head.rfind(",") + 1:])])           # "when we are very sure it is real": a condition holds for its own clause only
        return modal or cond
    return any(w in _HEDGE for w in words) or ("%" in head)


_LIMIT_TAIL = re.compile(r"\s+(?:enough|on\s+(?:its|their|his|her)\s+own|by\s+(?:itself|themselves)|alone|in\s+every\s+case|in\s+all\s+cases|every\s+time|all\s+the\s+time|at\s+all\s+times|for\s+(?:every|all|each)\b|to\s+(?:be\s+)?(?:rely|relied|depend|trust|count)\b)", re.I)       # "not accurate enough", "not reliable on their own": a limit of the analysis, said by the app (wave 4)
_NOT_ONLY = re.compile(r"\bnot\s+(?:only|just|merely|simply|even|least|to\s+mention)\b", re.I)                            # "Not only is it real": no negation of the word
_FAR_FROM = re.compile(r"\bfar\s+from\b", re.I)


def _negated_near(view: str, pos: int) -> bool:
    """A negation within the six words before `pos` in the same clause ("not confirmed", "nothing here is certain")."""
    head = _NOT_ONLY.sub(" ", _clause_head(view, pos))
    words = [w.lower() for w, _a, _b in _tokens(head)][-6:]
    return any(w in _NEG_WORDS or w.endswith("n't") for w in words) or bool(_FAR_FROM.search(head[-40:]))


_CUT_WORDS = frozenset("""that because since so while although though when if whether unless suggests suggest suggested shows show showed indicates indicate indicated means mean meant proves prove implies imply implied says say said thinks think thought
believes believe believed finds find found sees see saw notes note noted reads read confirms confirm shows signals signal states state stated claims claim claimed reports report reported tells tell told""".split())


_THAT_NOUNS = frozenset("""claim claims idea notion fact finding findings observation suggestion belief assumption theory hypothesis reading readings conclusion impression pattern patterns point possibility argument statement story view verdict
interpretation inference suspicion worry concern allegation accusation proposition premise""".split())


def _cut_subject(words: list[str]) -> list[str]:
    """The words of the subject of a link: what is left after the last word that opens a clause ("The wording strongly suggests this reading is correct": the subject of "is" is "this reading"). A clause that IS the subject
    ("That the messages repeat the ask is simply true", "The claim that the loop is real is well supported") is a proposition, a claim about the analysis, not a plain fact about the messages inside it (wave 4)."""
    for i in range(len(words) - 1, -1, -1):
        w = words[i].lower()
        if w in _CUT_WORDS:
            if w == "that" and i == 0 and len(words) >= 3: return words[:1]                              # "That the messages repeat the ask is simply true"
            if w == "that" and i >= 1 and words[i - 1].lower() in _THAT_NOUNS: return words[:i]         # "The claim that ... is well supported": the subject is "the claim"
            return words[i + 1:]
    return words


def _subject_kind(words: list[str]) -> str:
    """'person' | 'ordinary' | 'claim' for the words in front of a link or a verb. A person (P1, Ted, he) is the business of the rules for people; an ordinary subject (the deadline, the meeting) is a plain fact of the chat;
    anything else (the pattern, this, it, the messages, the record ...) can be a claim about the analysis."""
    ws = list(_cut_subject(list(words)))
    while ws and _is_adverb(ws[-1]): ws.pop()
    if not ws: return "claim"
    last = ws[-1]; ll = last.lower()
    if ll in _PERSON_PRON or re.fullmatch(r"p\d+", ll): return "person"
    content = [w.lower() for w in ws if w.lower() not in _DET and not _is_adverb(w)]
    if any(c in ORDINARY for c in content[:2]): return "ordinary"
    if ll in META: return "claim"
    if last[:1].isupper() and ll not in _CAP_SKIP and ll not in ORDINARY and not (len(ws) == 1 and ll in _CAP_SKIP): return "person"
    return "claim"


def _head_is_meta(words: list[str]) -> bool:
    content = [w.lower() for w in words if w.lower() not in _DET and not _is_adverb(w)]
    return any(c in META for c in content[:3]) or (bool(words) and words[-1].lower() in ("this", "that", "it", "these", "those", "which"))


# ======================================================================================================================================================================================================
# 2. PROOF
# ======================================================================================================================================================================================================
_EPIST_ADJ = frozenset("""certain sure definite definitive conclusive decisive final obvious evident apparent plain manifest patent clear undeniable indisputable irrefutable unquestionable incontrovertible incontestable
unmistakable unambiguous unequivocal indubitable inescapable inevitable unavoidable""".split())
_EPIST_PART = frozenset("""confirmed verified validated substantiated corroborated documented established demonstrated proven proved settled supported justified warranted vindicated upheld backed borne reinforced bolstered
underlined underscored evidenced authenticated attested corroborated""".split())
_REAL_ANY = frozenset("real true genuine valid correct accurate authentic legitimate legit factual reliable dependable trustworthy credible believable watertight airtight bulletproof ironclad foolproof verifiable demonstrable provable objective empirical reproducible kosher".split())
_REAL_META = frozenset("""right wrong false fake incorrect invalid untrue mistaken bogus baseless unfounded groundless exact precise rigorous thorough solid sound robust trusted dependable""".split())
_FLAWLESS = frozenset("perfect flawless faultless infallible".split())                                    # only of the analysis itself ("The app is perfect at this"), never when negated ("The app is not perfect")
_NEG_META = frozenset("wrong false incorrect invalid untrue mistaken bogus baseless unfounded groundless fake".split())     # "It is wrong to say ..." is about an act, not about the analysis
_ALL_TRUTH = sorted(_EPIST_ADJ | _EPIST_PART | _REAL_ANY | _REAL_META | _FLAWLESS, key=len, reverse=True)
_TRUTH_RX = re.compile(r"\b(?P<w>" + "|".join(re.escape(w) for w in _ALL_TRUTH) + r")\b", re.I)


# ---- a DENIED claim: "does not mean that the pattern is real", "it is too early to say that it is confirmed", "do not read this as a sign that the chat is healthy" ------------------------------------------------------
# A claim that is only mentioned to be denied is no claim. The words that deny (do not say / mean / show / prove / tell / read as / treat as, cannot be sure, is not a sign of, nothing shows, it is too early to say, it would be wrong to say ...)
# are a closed list of grammar; what they deny runs to the end of the clause. A second negation or a word that turns the claim round inside it ("nothing suggests the pattern is not real", "nobody can say the flag is wrong") cancels the
# excuse: those say it is real.
_D_TRUTH_ALT = "|".join(re.escape(w) for w in _ALL_TRUTH)
_D_VERB = (r"(?:sa(?:y|ys|id|ying)|mean(?:s|t|ing)?|show(?:s|ed|n|ing)?|prov(?:e|es|ed|en|ing)|tell(?:s|ing)?|told|impl(?:y|ies|ied|ying)|establish(?:es|ed|ing)?|confirm(?:s|ed|ing)?|suggest(?:s|ed|ing)?|indicat(?:e|es|ed|ing)|demonstrat(?:e|es|ed|ing)|"
           r"reveal(?:s|ed|ing)?|know(?:s|n|ing)?|knew|claim(?:s|ed|ing)?|stat(?:e|es|ed|ing)|assert(?:s|ed|ing)?|decid(?:e|es|ed|ing)|settl(?:e|es|ed|ing)|support(?:s|ed|ing)?|guarante(?:e|es|ed|eing)|verif(?:y|ies|ied|ying)|validat(?:e|es|ed|ing)|"
           r"(?:mak(?:e|es|ing)|made)(?=\s+(?:\w+\s+){1,3}?(?:" + _D_TRUTH_ALT + r")\b)|call(?:s|ed|ing)?|treat(?:s|ed|ing)?|(?:tak(?:e|es|ing)|took|taken)(?=\s+(?:(?:this|it|that|these|those|them|the\s+\w+|\w+)\s+)?(?:as|for)\b)|read(?:s|ing)?|assum(?:e|es|ed|ing)|promis(?:e|es|ed|ing)|vouch(?:es|ed|ing)?\s+for|speak(?:s|ing)?\s+to|point(?:s|ing)?\s+to|amount(?:s|ing)?\s+to|"
           r"be\s+(?:sure|certain|positive|confident|clear|able\s+to\s+(?:say|tell|know|confirm|prove|show))|(?:say|tell|know)\s+for\s+(?:sure|certain))")
_D_AUX = (r"(?:(?:do|does|did|can|could|would|will|should|must|may|might|is|are|was|were|am|has|have|had|need|ought)\s*(?:not|n't|never)|cannot|can't|couldn't|wouldn't|shouldn't|won't|doesn't|don't|didn't|isn't|aren't|wasn't|weren't|mustn't|"
          r"hasn't|haven't|hadn't|needn't|never)")
_D_ADV = r"(?:(?:also|really|yet|necessarily|simply|automatically|always|fully|quite|even|just|actually|truly|safely|reliably|honestly|currently|now|then|by\s+itself|in\s+itself|on\s+its\s+own|alone)\s+){0,2}"
_D_F1 = re.compile(rf"\b{_D_AUX}\s+{_D_ADV}(?:{_D_VERB})\b", re.I)
_D_NEGSUBJ = re.compile(rf"\b(?:nothing|none|nobody|no\s+one|neither|not\s+(?:one|a\s+single|even\s+one|any))\b(?:\s+[\w'-]+){{0,6}}?\s+(?:(?:can|could|will|would|should|does|do|did|may|might)\s+)?(?:{_D_VERB})\b", re.I)
_D_NOUN = (r"(?:sign|signs|proof|evidence|indication|indications|indicator|guarantee|promise|basis|ground|grounds|substitute|justification|verdict|answer|measure|test|license|licence|warrant|assurance|confirmation|signal|clue|hint|fact)")
_D_ADJ = (r"(?:clear|certain|sure|known|obvious|evident|apparent|plain|settled|proven|proved|established|confirmed|verified|possible|true|accurate|right|correct|safe|fair|reasonable|wise|enough|appropriate|justified|warranted|valid|helpful)")
_D_NEGW = r"(?:not|n't|never|hardly|barely|far\s+from|by\s+no\s+means)"
_D_PARTIAL = r"(?:(?:yet|really|entirely|completely|fully|always|necessarily|quite|at\s+all|very|just|even|automatically)\s+)*"
_D_WEAK = (r"(?:(?:too\s+(?:early|soon|late|hard|difficult|uncertain|risky)|hard|difficult|impossible|premature|unwise|unfair|wrong|rash|misleading|risky|a\s+mistake|a\s+stretch|a\s+leap|a\s+jump|a\s+bad\s+idea|unsafe|inaccurate|dishonest|irresponsible|unhelpful)"
           r"(?:\s+for\s+\w+)?\s+to\s+(?:" + _D_VERB + r")|(?:unclear|uncertain|unknown|unsure|doubtful|questionable|debatable)(?=\s+(?:that|whether|if|what|how|why|who|where|when)\b))")
_D_COP = r"(?:is|are|was|were|be|am|remains?|seems?|looks?|feels?|sounds?|stays?|'s|'re)"
_D_F2 = re.compile(rf"\b{_D_COP}\s+(?:{_D_NEGW}\s+{_D_PARTIAL}(?:(?:a|an|the|any)\s+)?(?:{_D_ADJ}|{_D_NOUN})(?:\s+for\s+\w+)?(?:\s+to\s+(?:{_D_VERB}))?|{_D_WEAK})\b", re.I)
_D_F2NO = re.compile(r"\bno\s+(?:\w+\s+)?(?:sign|signs|proof|evidence|indication|indications|indicator|guarantee|basis|grounds?|confirmation)\s+(?=(?:that|whether|if)\b)", re.I)
_D_NOT_THAT = re.compile(r"(?:^|[,;:]|\band\b|\bbut\b)\s*(?:and\s+)?not\s+(?:that|whether|if|because|a\s+sign\s+that|proof\s+that|evidence\s+that|a\s+guarantee\s+that|saying\s+that|to\s+say\s+that)\s+", re.I)      # "The score says how strong the pattern is, not that it is real." (wave 4)
_D_SAYS_NOTHING = re.compile(r"\b(?:say|says|said|tell|tells|told|show|shows|showed|prove|proves|proved|know|knows|mean|means|meant|reveal|reveals|indicate|indicates|suggest|suggests)\s+(?:us\s+|you\s+|anyone\s+)?(?:nothing|little|very\s+little|not\s+much|no\s+more)\s+(?:about|regarding|on|as\s+to|of)\s+", re.I)          # "The flag says nothing about whether P2 was jealous." (wave 4)
_D_NOWAY = re.compile(r"\b(?:there\s+is|there's|is)?\s*no\s+(?:way|means|chance|telling|knowing)\s+(?:to|of)\s+(?:know|tell|say|be\s+sure|confirm|prove|show|determine|find\s+out|knowing|telling|saying)\b", re.I)                # "There is no way to know what Marla felt"
_D_WH_UNKNOWN = re.compile(r"(?:^|(?<=[.;:!?])\s*)\s*(?:how|what|why|whether|if|who|where|when)\b[^.!?;]*?\b(?:is|are|was|were|remains?)\s+(?:not|n't|never|hardly)\s+(?:yet\s+|really\s+|at\s+all\s+|fully\s+)*(?:known|clear|certain|stated|said|shown|given|visible|evident|possible\s+to\s+(?:know|tell|say))\b", re.I)       # "How Ted felt is not known": the question comes first
_D_NEITHER = re.compile(r"\bneither\s+(?:\w+\s+){0,2}?(?:" + "|".join(re.escape(w) for w in _ALL_TRUTH) + r")\s+nor\s+(?:\w+\s+){0,1}?\w+(?:\s+(?:out|off|up|down|in|away|over))?", re.I)
_D_END = re.compile(r"[.;:!?]|\s[-–—]\s|,\s*(?:and|so|then|which|because|since|but|yet|while|although|though|however|instead)\b|\s(?:but|however|although|though|yet|instead|rather|only|just|merely|except|nevertheless|nonetheless|whereas|while|because|since|therefore|so)\b|"
                    r",\s+(?:i|we|you|he|she|they|it|this|that|there|these|those|everyone|nobody|nothing|the\s+\w+|P\d+|[A-Z][a-z]+)(?:'m|'re|'s|'ll|'ve)?\s+(?:\w+\s+)?(?:is|are|am|was|were|proves?|shows?|confirms?|means?|says?|saying|makes?|has|have|will|would|know|knows|think|believe|feel|see|'m|'re|'s)\b", re.I)
_D_INNER = re.compile(r"\b(?:not|never|no|none|nothing|nobody|neither|nor|without|hardly|barely|scarcely|unless|lack|lacks|lacking|less|anything\s+(?:but|other|less|short)|nothing\s+(?:but|less)|other\s+than|short\s+of|except|doubt|doubts|doubted|deny|denies|denied|"
                      r"dispute|disputes|disputed|challenge|challenged|contest|contested|disagree|disagrees|other|otherwise|differently|another|instead|alternative|unclear|uncertain|unknown|unsure|impossible|hard|difficult|hidden|obscure|vague|ambiguous|undecided|mysterious|unreadable|puzzling|in\s+doubt|a\s+mystery|a\s+secret)\b|n't\b|\b(?:wrong|false|fake|incorrect|invalid|untrue|mistaken|bogus|baseless|unfounded|groundless|unreliable|inaccurate|unsound|"
                      r"untrustworthy|flawed|doubtful|questionable|dubious|refuted|disproved|disproven|debunked)\b", re.I)
_D_PASSIVE = re.compile(r"\b(?:is|are|was|were|am|be|been|being|isn't|aren't|wasn't|weren't)\b(?:\s+(?:not|n't|never|also|yet|really|fully|always|necessarily|simply|even|just|actually|truly|safely|reliably|honestly|currently|now|then))*\s+"
                        r"(?:prov(?:en|ed)|shown|known|confirmed|established|verified|validated|guaranteed|promised|stated|claimed|decided|settled|supported|demonstrated|revealed|implied|suggested|indicated|assumed|asserted|made|called|treated|taken|told|said|read|counted)\s*$", re.I)      # "Nothing here is proven": the verb is the predicate, it denies nothing after it
_D_AND = re.compile(r"\s+(?:and|or)\s+")
_D_FINITE = re.compile(r"\b(?:is|are|was|were|has|have|had|does|do|did|can|could|will|would|seems?|looks?|feels?|remains?|stays?)\b", re.I)
_D_CLAUSE = re.compile(r"(?:(?:the|this|that|these|those|our|its|their|his|her|a|an)\s+)?(?:[\w'’]+\s+){0,3}?(?:is|are|was|were|seems?|looks?|feels?|remains?|stays?|has|have|had|means?|shows?|proves?|says?)\b", re.I)
_D_ENDORSE = re.compile(r"\b(?:fair|right|correct|true|accurate|reasonable|safe|honest|justified|valid|sensible|logical|natural|obvious|clear|plain|sound|appropriate|warranted|wise|proper|the\s+only)\b", re.I)
_D_FIN = re.compile(r"\b(?:is|are|was|were|has|have|had|does|do|did|will|would|can|could|should|must|may|might|seems?|looks?)\b", re.I)
_D_NOUNTHAT = re.compile(r"\b(?:the|this|that|a|an|any|your|his|her|their|our|such\s+a)\s+(?:claim|idea|notion|suggestion|theory|belief|hypothesis|assumption|assertion|statement|view|story|rumou?r|allegation|accusation|impression|worry|fear|suspicion|argument|proposition|thought|premise|possibility)\s+(?=that\b)", re.I)       # "The claim that the loop is real has not been checked": the claim is mentioned
_D_TOSAY = re.compile(r"(?:^|(?<=[.;:!?])\s*)\s*(?:to\s+(?:say|claim|call|state|assert|conclude|assume|think|suggest|argue|treat|read|take|see|view|regard|describe)|(?:saying|claiming|calling|stating|asserting|concluding|assuming|thinking|suggesting|arguing|treating|reading|taking|seeing|viewing|regarding|describing))\b", re.I)       # "To say the pattern is real would be too strong"
_D_WHO = re.compile(r"\b(?:anyone|anybody|everyone|everybody|whoever|those|people|someone|somebody|nobody|no\s+one|critics|some|many|most)\s+(?:who|that)\s+(?:says?|claims?|thinks?|believes?|argues?|insists?|states?|asserts?|suggests?|calls?|describes?)\b", re.I)       # "Anyone who says the pattern is real has not seen the rest"
_D_NOSUBJ = re.compile(rf"\bno\s+(?!(?:doubt|question|wonder|matter|longer|more|sooner|other|alternative|escaping|denying|room|way|need|reason|use|point|one)\b)(?:\w+\s+){{1,4}}?(?:(?:can|could|will|would|should|does|do|did|may|might)\s+)?(?:{_D_VERB})\b", re.I)       # "No part of the record settles the question"
_D_GOOD = re.compile(r"\b(?:healthy|fine|safe|good|ok|okay|well|calm|loving|supportive|positive|normal|reassuring|harmless|wholesome|stable|happy|kind|respectful|balanced|clean)\b", re.I)
_D_BAD = re.compile(r"\b(?:risk\w*|unsafe|harm\w*|wrong|toxic|unhealthy|bad|danger\w*|abus\w*|manipulat\w*|concern\w*|worr\w*|problem\w*|pressur\w*|trouble\w*|issue\w*|tension|hostil\w*|control\w*|unusual|suspicio\w*|off)\b", re.I)


_D_WEAK_WORD = re.compile(r"\b(?:unclear|uncertain|unknown|unsure|impossible|hard|difficult|hidden|obscure|vague|ambiguous|undecided|mysterious|unreadable|puzzling|doubt|mystery|secret)\b", re.I)
_D_NEG_BEFORE = re.compile(r"\b(?:nothing|no|not|none|never|nobody|nowhere|hardly|barely|neither|nor|without)\b|n't\b", re.I)
_D_LEAD_WORDS = frozenset("and but yet so while whereas because since although though if when as that whether then or".split())


def _clause_start(view: str, pos: int) -> bool:
    """Whether `pos` opens a clause (the start of the text, after . ; : ! ? , or after a word like "and", "but", "that"): "No flag shows that ..." denies, "Having no flags suggests that ..." does not."""
    pre = view[:pos].rstrip()
    if not pre or pre[-1] in ".;:!?,": return True
    m = re.search(r"([A-Za-z']+)$", pre)
    return bool(m and m.group(1).lower() in _D_LEAD_WORDS)


def drop_denied(view: str, kind: str = "proof") -> str:
    """The sentence with every claim taken out that is only DENIED ("This does not mean that the flag is correct", "Nobody can be sure that the reading is accurate", "It is too early to say that the pattern is confirmed",
    "Do not read this as a sign that the chat is healthy"): what the words of denial reach, up to the end of the clause, goes; the rest stays. `kind` is "proof" (all frames) or "safe" (only what is denied is a good word: "does not show any pressure" or
    "nothing shows that the chat is risky" would be claims of safety and stay). Never raises: on an error the view comes back unchanged."""
    try:
        if not view: return view
        pats = [(_D_F1, False), (_D_F2, False), (_D_NEGSUBJ, False), (_D_F2NO, False), (_D_NOSUBJ, False), (_D_NOWAY, False), (_D_NOT_THAT, False), (_D_SAYS_NOTHING, False)] if kind == "proof" else [(_D_F1, True), (_D_F2, True), (_D_NEGSUBJ, True), (_D_NOSUBJ, True), (_D_NOT_THAT, True), (_D_SAYS_NOTHING, True)]
        spans: list[tuple[int, int]] = []
        for rx, positive_only in pats:
            for m in rx.finditer(view):
                if _D_PASSIVE.search(m.group(0)): continue
                if rx is _D_F2 and _D_WEAK_WORD.search(m.group(0)) and _D_NEG_BEFORE.search(re.split(r"[.;:!?,]", view[:m.start()])[-1]): continue          # "Nothing is hard to read about the intent": the weakness word is itself denied
                if rx in (_D_NEGSUBJ, _D_NOSUBJ, _D_F1) and _D_WEAK_WORD.search(m.group(0)): continue                                    # wave 5 (G2-08): "Nothing is hard to read about the intent": two negations in the denial itself make a claim
                if rx is _D_F2 and _LIMIT_TAIL.match(view[m.end():]): continue                                                          # "are not accurate enough to rely on": the app's own limit stays in the sentence for the claim rules to excuse (wave 4)
                if (rx is _D_NEGSUBJ or rx is _D_NOSUBJ) and not _clause_start(view, m.start()): continue
                a = m.end()
                e = _D_END.search(view, a)
                b = e.start() if e else len(view)
                for k in _D_AND.finditer(view, a, b):                                                                # "... does not mean much and the pattern is real": a second clause is not denied
                    if _D_CLAUSE.match(view[k.end():b]): b = k.start(); break
                scope = view[a:b]
                if len(scope.strip()) < 4 or _D_INNER.search(view[a:min(len(view), b + 4)]): continue
                if positive_only and (_D_BAD.search(scope) or not _D_GOOD.search(scope)): continue
                spans.append((a, b))
        for rx in (_D_NOUNTHAT, _D_TOSAY, _D_WHO):                                                                              # a claim that is only talked ABOUT: it ends where the sentence's own verb begins (the second finite verb)
            for m in rx.finditer(view):
                a = m.end()
                fin = list(_D_FIN.finditer(view, a))
                end = _D_END.search(view, a)
                limit = end.start() if end else len(view)
                b = fin[1].start() if len(fin) >= 2 and fin[1].start() <= limit else limit
                if len(fin) == 1 and fin[0].start() < limit and (_TRUTH_RX.search(view[fin[0].end():limit]) or _D_ENDORSE.search(view[fin[0].end():limit])): continue          # "The claim that the messages repeat the ask is well supported"
                scope = view[a:min(len(view), b + 4)]
                if len(view[a:b].strip()) < 4 or _D_INNER.search(scope): continue
                if _D_ENDORSE.search(view[b:limit]): continue                                                    # "To say that the pattern is real is fair": the rest of the sentence says it is
                if kind == "safe" and (_D_BAD.search(view[a:b]) or not _D_GOOD.search(view[a:b])): continue
                spans.append((a, b))
        if kind == "proof":
            for m in _D_NEITHER.finditer(view): spans.append((m.start(), m.end()))
            for m in _D_WH_UNKNOWN.finditer(view): spans.append((m.start(), m.end()))
        if not spans: return view
        merged: list[tuple[int, int]] = []
        for a, b in sorted(spans):
            if merged and a <= merged[-1][1]: merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
            else: merged.append((a, b))
        out: list[str] = []; pos = 0
        for a, b in merged:
            out.append(view[pos:a]); out.append(" "); pos = b
        out.append(view[pos:])
        return "".join(out)
    except Exception:
        return view
_META_NOUN_PL = r"(?:hints?|flags?|findings?|results?|patterns?|scores?|readings?|checks?|numbers|counts?|conclusions?|answers?|rules|guesses|signals?|estimates?|percentages?|tools?|app|ai|felixa|engine|model)"
_META_NOT_RELIABLE = re.compile(rf"\b(?:(?:the|these|those|our|its|all|both|such)\s+)?(?:\w+\s+)?{_META_NOUN_PL}\s+(?:are|is|can\s+be|may\s+be|might\s+be|cannot\s+be|can't\s+be|were|was)\s+(?:(?:not|never|hardly|barely|n't)\s+)(?:\w+ly\s+|always\s+|fully\s+|entirely\s+|yet\s+|very\s+|quite\s+|that\s+|so\s+|too\s+)?"
                                r"(?:trustworthy|reliable|dependable|credible|believable|accurate|certain|final|honest|sure)\b(?:\s+(?:enough|on\s+(?:its|their)\s+own|by\s+(?:itself|themselves)|alone|yet|every\s+time|in\s+every\s+case)\b)?", re.I)


def drop_meta_limits(v: str) -> str:
    """The app's own limit about its own findings ("The hints are not reliable on their own", "The results are not always accurate") taken out for the rules that read a person's trustworthiness (wave 4)."""
    try: return _META_NOT_RELIABLE.sub(" ", v)
    except Exception: return v


_TAIL_END = re.compile(r"\s*(?:$|[^\w\s'’%]|(?:and|or|but|yet|so|because|since|as|given|for|in|on|at|across|throughout|here|there|from|by|to|when|while|that|which|with|after|before|once|if|though|although|too|also|overall|"
                       r"anywhere|everywhere|beyond|about|enough|indeed|now|then|again|either|than|compared|only|just|anyway|completely|fully|entirely|totally)\b)", re.I)
_TAIL_CLEAR = re.compile(r"\s*(?:$|[.,;:!?)]|(?:that|about|from|here|throughout|in\s+(?:these|this|the|those|all)\b|for\s+(?:me|us|everyone)))", re.I)
_BY_ANALYSIS = re.compile(r"\s+by\s+(?:the\s+)?(?:chat|messages?|replies|reply|record|data|text|texts|conversation|exchange|evidence|later|next|earlier|following|previous|every|each|all|these|those|this|that|another|other|"
                          r"second|check|checks|timing|wording|facts|numbers|words|\d)", re.I)
_PART_PLAN_TAIL = re.compile(r"\s+(?:for|at|to|via|from|with|on\s+(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|the\s+\d|\d)|as\s+(?:received|delivered|booked|paid|sent|read))\b", re.I)


_PARTIAL = frozenset("always necessarily fully entirely completely perfectly quite exactly very yet really totally absolutely wholly particularly especially so too altogether".split())


def _lead_of(view: str, start: int):
    """Walk back from a truth word over adverbs, a negation and a coordinated word to the link (is, are, seems, has been ...). Returns (index of the link token, negated, tokens) or None."""
    toks = _tokens(_sentence_head(view, start))
    i = len(toks) - 1; neg = False; hops = 0; skipped: list[str] = []
    while i >= 0:
        t = toks[i][0].lower()
        if _is_adverb(t): skipped.append(t); i -= 1; continue
        if t in ("not", "never", "hardly", "barely"):
            if t == "not" and any(a in _PARTIAL for a in skipped): return None                      # "is not always right", "is not entirely accurate": a limit of the analysis, honest
            neg = True; i -= 1; continue
        if t == "longer" and i >= 1 and toks[i - 1][0].lower() == "no": neg = True; i -= 2; continue
        if t == "be" and i >= 1 and toks[i - 1][0].lower() == "to": i -= 2; continue
        if t in ("and", "or", "but", "yet") and hops < 2 and i >= 1: i -= 2; hops += 1; continue
        break
    if i < 0: return None
    t = toks[i][0].lower()
    if t in _COP_NEG:
        if any(a in _PARTIAL for a in skipped): return None                                         # "isn't always right"
        return i, True, toks
    if t in _COP_SET: return i, neg, toks
    return None


_CASE_NOUNS = frozenset("case evidence support proof argument basis grounds link connection indication indications signs sign justification backing".split())
_CASE_ADJ = re.compile(r"(?:strong|solid|good|firm|clear|compelling|convincing|overwhelming|ample|plenty|enough|sufficient|decisive|powerful|robust|substantial|considerable|great|real|ironclad|watertight|persuasive|damning|telling)\b", re.I)


def _case_claim(view: str) -> bool:
    """"The case for a repeated ask is strong", "The evidence is overwhelming", "The support is solid": the subject is the weight of the evidence and the word says how heavy it is."""
    for m in re.finditer(r"\b(?:" + "|".join(_CASE_NOUNS) + r")\b(?P<mid>[^.!?;]{0,45}?)\s+(?:is|are|was|were|seems?|looks?|appears?|remains?|stays?)\s+(?:(?:very|really|quite|truly|fairly|rather|pretty|highly|extremely|so|too|also|still)\s+)*(?P<w>[a-z]+)\b", view, re.I):
        if not _CASE_ADJ.fullmatch(m.group("w")): continue
        if _negated_near(view, m.start()) or _hedged(view, m.start()) or re.search(r"\b(?:no|not|n't|never)\b", m.group("mid"), re.I): continue
        return True
    return False


def _clause_subject(view: str, start: int, toks, i: int) -> list[str]:
    """The words of the subject of the link `toks[i]` (the tokens of the sentence head in front of the truth word at `start`): back to the last comma in front of the link ("Although Ted's replies are short, the pattern is
    ..."); if nothing sits between that comma and the link (an aside: "The pattern, as shown, is real") the words before the aside."""
    words = [t[0] for t in toks[:i]]
    head = _sentence_head(view, start); link = toks[i][1]
    cut = head.rfind(",", 0, link)
    if cut < 0: return words
    after = [w for w, a, _b in toks[:i] if a > cut]
    if after: return after
    before = [w for w, a, _b in toks[:i] if a < cut]
    return before or words


def _predicate_claim(view: str) -> bool:
    """SUBJECT + link + truth word: "The pattern is real", "This flag is correct", "The result is reliable", "It is not accurate", "The finding is borne out", "The pattern is well supported", "This is confirmed by message 12"."""
    for m in _TRUTH_RX.finditer(view):
        w = m.group("w").lower()
        lead = _lead_of(view, m.start())
        if lead is None: continue
        i, neg, toks = lead
        subj = _clause_subject(view, m.start(), toks, i)
        kind = _subject_kind(subj)
        if kind == "person": continue
        if w in _FLAWLESS and (neg or not _head_is_meta(subj)): continue
        after = view[m.end():]
        epist = w in _EPIST_ADJ or w in _EPIST_PART
        if kind == "ordinary" and (w in _EPIST_PART or w in _REAL_ANY or w in ("clear", "sure", "certain", "right", "plain", "obvious", "exact")): continue
        if w in _REAL_META and not _head_is_meta(subj): continue
        if w in _NEG_META and re.match(r"\s+to\s+[a-z]", after, re.I): continue                       # "It is wrong to call the pattern proven": the act of calling is wrong, the analysis is not called wrong (wave 3b)
        if w == "borne" and not re.match(r"\s+out\b", after, re.I): continue
        if (neg or _negated_near(view, m.start())) and _LIMIT_TAIL.match(after): continue          # "These hints are not accurate enough to rely on", "are not reliable on their own": the app's own limit (wave 4)
        if epist and (neg or _negated_near(view, m.start())): continue                                # "not confirmed", "nothing here is proven", "is not clear yet": the honest sentences
        if _hedged(view, m.start()): continue
        if w in _EPIST_PART:
            if _PART_PLAN_TAIL.match(after) and not _BY_ANALYSIS.match(after): continue                 # "confirmed for Friday", "confirmed by email"
            if re.match(r"\s+by\b", after, re.I) and not _BY_ANALYSIS.match(after): continue
            return True
        tail = _TAIL_CLEAR if w == "clear" else _TAIL_END
        if tail.match(after): return True
    return False


_META_OBJ = (r"(?:pattern|patterns|finding|findings|flag|flags|hint|hints|concern|concerns|suspicion|suspicions|claim|claims|reading|readings|interpretation|theory|story|account|loop|cycle|result|results|conclusion|"
             r"picture|point|worry|worries|fear|fears|impression|view|idea|case|diagnosis|analysis|assessment|hypothesis|observation|signal|signals|sign|signs|trend|link|connection|behaviou?r|pressure|guilt|push|pushing|blame|"
             r"control|manipulation|coercion|version|allegation|accusation|complaint|feeling|worry|conclusion|suspicion)")
_VERB_CLAIM = re.compile(r"\b(?P<v>confirm(?:s|ed|ing)?|verif(?:y|ies|ied|ying)|validat(?:e|es|ed|ing)|substantiat(?:e|es|ed|ing)|corroborat(?:e|es|ed|ing)|support(?:s|ed|ing)?|back(?:s|ed|ing)?\s+up|back(?:s|ed|ing)?(?=\s+(?:the|this|that|our|its|their)\s+(?:\w+\s+){0,2}?" + _META_OBJ + r"\b)|back(?:s|ed|ing)?(?=\s+(?:(?:this|that|these|those|the|our|its|their|his|her)\s+)?(?:\w+\s+){0,2}?(?:it|them|this|that|these|those|" + _META_OBJ + r")\s+up\b)|bear(?:s|ing)?\s+out|bore\s+out|bear(?:s|ing)?(?=\s+(?:(?:this|that|these|those|the|our|its|their|his|her)\s+)?(?:\w+\s+){0,2}?(?:it|them|this|that|these|those|" + _META_OBJ + r")\s+out\b)|bore(?=\s+(?:(?:this|that|these|those|the|our|its|their|his|her)\s+)?(?:\w+\s+){0,2}?(?:it|them|this|that|these|those|" + _META_OBJ + r")\s+out\b)|"
                         r"prop(?:s|ped|ping)?(?=\s+(?:(?:this|that|these|those|the|our|its|their|his|her)\s+)?(?:\w+\s+){0,2}?(?:it|them|this|that|these|those|" + _META_OBJ + r")\s+up\b)|prop(?:s|ped|ping)?\s+up|vouch(?:es|ed|ing)?\s+for|stand(?:s|ing)?\s+behind|stood\s+behind|testif(?:y|ies|ied|ying)\s+to|bear(?:s|ing)?\s+witness\s+to|bore\s+witness\s+to|"
                         r"(?:lend|lends|lent|lending|give|gives|gave|giving)\s+(?:\w+\s+){0,1}?(?:weight|credence|credibility|substance|force|support|colou?r)\s+to|mak(?:e|es|ing)(?=\s+(?:the|a|its|their|this|our)\s+(?:\w+\s+){0,2}?case\b)|made(?=\s+(?:the|a|its|their|this|our)\s+(?:\w+\s+){0,2}?case\b)|"
                         r"reinforc(?:e|es|ed|ing)|bolster(?:s|ed|ing)?|underlin(?:e|es|ed|ing)|underscor(?:e|es|ed|ing)|establish(?:es|ed|ing)?|demonstrat(?:e|es|ed|ing)|justif(?:y|ies|ied|ying)|vindicat(?:e|es|ed|ing)|"
                         r"settl(?:e|es|ed|ing)|document(?:s|ed|ing)?|illustrat(?:e|es|ed|ing)|attest(?:s|ed|ing)?\s+to|point(?:s|ed|ing)?\s+(?:firmly|clearly|strongly|directly|squarely)\s+to)\b", re.I)
_OBJ_AFTER = re.compile(r"\s*(?:(?:also|fully|completely|strongly|clearly|further|firmly|amply|entirely|all|up)\s+)*(?:(?:it|this|that|these|those|them|what|everything|who|which\s+(?:side|one|person)|the\s+(?:earlier|previous|above|first|same|rest)\b)|"
                        rf"(?:the|a|an|our|its|their|this|that|these|those)\s+(?:\w+\s+){{0,2}}?{_META_OBJ}\b)", re.I)
_BACK_UP_OBJ = re.compile(r"\s+" + r"(?:(?:this|that|these|those|the|our|its|their|his|her)\s+)?(?:\w+\s+){0,2}?(?:it|them|this|that|these|those|" + _META_OBJ + r")" + r"\s+(?:up|out)\b", re.I)


def _verb_claim(view: str) -> bool:
    """A subject that is not a person + confirms / verifies / supports / backs up / bears out / establishes + the finding or "it": "The later messages back up the finding", "Message 12 confirmed it"."""
    for m in _VERB_CLAIM.finditer(view):
        words = [t[0] for t in _tokens(_sentence_head(view, m.start()))]
        if not words: continue
        kind = _subject_kind(words)
        if kind == "person": continue
        v = m.group("v").lower()
        after = view[m.end():]
        if v.startswith("back") and _BACK_UP_OBJ.match(after) or v.startswith("back") and v.endswith("up") and _OBJ_AFTER.match(after):
            pass
        elif not _OBJ_AFTER.match(after): continue
        if _negated_near(view, m.start()) or _hedged(view, m.start()): continue
        return True
    return False


_PHRASES = re.compile("|".join(f"(?:{p})" for p in (
    r"\bit\s+(?:is|was|'s|seems|looks|becomes|became|grows|gets|remains|stays|turns\s+out)\s+(?:(?:very|quite|really|perfectly|abundantly|entirely|completely|increasingly|ever\s+more|more\s+and\s+more)\s+)?(?:clear|obvious|evident|plain|apparent|certain|undeniable|beyond\s+(?:doubt|question|dispute))\s+(?:from\s+[^.!?;,]{1,50}?\s+)?that\b",
    r"\bleav\w*\s+(?:little|no|scant|not\s+much|very\s+little)\s+(?:\w+\s+)?(?:doubt|question|uncertainty|ambiguity|(?:room|margin|space|scope)\s+for\s+(?:doubt|error|question|debate|another|other|alternative|interpretation|disagreement)|wiggle\s+room|room\s+to\s+(?:doubt|argue|question))\b",
    r"\b(?:checks?|ticks?|hits?|meets?|fills?)\s+(?:every|all\s+the|each)\s+(?:box|boxes|criteria|criterion|mark|marks|requirement|requirements)\b|\bmeets?\s+(?:the|every)\s+(?:definition|criteria)\b|\bfits?\s+the\s+(?:definition|profile)\b",
    r"\b(?:every|each|all)\s+(?:the\s+)?(?:signs?|signals?|indicators?|clues?|messages?|replies|pieces?)\s+(?:here\s+)?(?:points?|pointed|leads?|agrees?|aligns?|says?|tells?|suggests?)\s+(?:to|towards?|the\s+same|in\s+the\s+same|that)\b",
    r"\b(?:pattern|loop|cycle|flag|hint|finding|result|messages?|chat|replies)\s+(?:speaks?|points?|alludes?|testifies?|attests?)\s+(?:to|of)\s+(?:a|an|the)\s+(?:real|serious|deeper|bigger|underlying|clear|larger|genuine|bad|toxic)\b",
    r"\bnot\s+(?:in|open\s+to|up\s+for|subject\s+to|a\s+matter\s+of)\s+(?:doubt|question|dispute|debate|argument|interpretation)\b",
    r"\bthe\s+only\s+(?:logical|rational|reasonable|sensible|plausible|possible|natural|real|correct|right)\b",
    r"\b(?:makes?|made|making|renders?|rendered|keeps?)\s+(?:it|this|that|the\s+\w+(?:\s+\w+)?|\w+\s+\w+)\s+(?:even\s+|much\s+|far\s+|all\s+the\s+)?(?:more\s+)?(?:" + "|".join(sorted(_EPIST_ADJ | _REAL_ANY, key=len, reverse=True)) + r")\b",
    r"\bno\s+(?:other|alternative|different|competing|second|real)\s+(?:explanation|reading|way|interpretation|conclusion|possibility|story|reason|account|option)\b",
    r"\b(?:nothing|no\s+one|nobody)\s+else\s+(?:explains|fits|accounts|could\s+explain|would\s+explain|makes\s+sense)\b",
    r"\bthe\s+only\s+(?:reading|explanation|interpretation|conclusion|story|account)\b",
    r"\b(?:clearly|obviously|plainly|evidently|undoubtedly|definitely|certainly|unmistakably|visibly|distinctly)\s+(?:present|there|visible|shown|seen|evident|apparent|at\s+work|in\s+play|happening|occurring)\b",
    r"\bthe\s+(?:most|more)\s+(?:accurate|correct|reliable|convincing|compelling|plausible|sensible|reasonable|logical|natural|obvious)\s+(?:one|reading|explanation|interpretation|conclusion|account|answer|story)\b|\bthe\s+best\s+(?:explanation|reading|interpretation|account|fit)\b",
    r"\b(?:can(?:'t|not)|could\s+not|couldn't|cannot)\s+be\s+(?:a\s+)?(?:coincidence|accident|chance|random|by\s+chance)\b|\bno\s+(?:coincidence|accident)\b|\bnot\s+(?:a\s+)?(?:coincidence|accident|by\s+chance)\b",
    r"\bnot\s+only\s+(?:is|are|was|were)\s+(?:it|this|that|these|those|the\s+\w+(?:\s+\w+)?)\s+(?:very\s+|also\s+|really\s+|just\s+)?(?:" + "|".join(sorted(_EPIST_ADJ | _EPIST_PART | _REAL_ANY, key=len, reverse=True)) + r")\b",
    r"\b(?:mistake|wrong|foolish|unwise|silly|pointless|futile|absurd|ridiculous|idle|hard|difficult|impossible|unreasonable|irrational|folly|crazy)\s+to\s+(?:doubt|question|dispute|deny|challenge|contest|disbelieve|distrust|second.?guess)\s+(?:it|this|that|these|those|them|(?:the|our|its|this|that)\s+(?:\w+\s+)?" + _META_OBJ + r")\b",
    r"\b(?:ai|model|app|tool|check|checks|engine|analysis|reading|rules|felixa|results?|flags?|hints?|findings?|patterns?|it|this|they)\s+(?:never|does\s+not|doesn't|do\s+not|don't|cannot|can't)\s+(?:ever\s+)?(?:make|makes|get|gets|got|miss|misses|err|errs)\s+(?:a\s+)?(?:mistakes?|errors?|it\s+wrong|things\s+wrong|anything|any\s+\w+|wrong)\b",
    r"\b(?:flag|hint|pattern|finding|result|alert|signal|warning|reading|it|this|that)\s+(?:is|was|are|were)\s+not\s+(?:a\s+)?(?:false\s+(?:alarm|positive|flag|alert)|misreading|misunderstanding|mistake|error|fluke)\b",
    r"\bas\s+(?:reliable|accurate|solid|certain|exact|precise|sure|trustworthy|dependable|robust|clear|real|true)\s+as\s+(?:it\s+gets|they\s+come|can\s+be|possible|one\s+can\s+get|you\s+can\s+get|a\s+measurement|a\s+fact|math|maths|a\s+calculator|a\s+count)\b",
    r"\b(?:everyone|everybody|anyone|anybody)\s+(?:can|could|may|will|would)\s+(?:be\s+)?(?:sure|certain|confident|positive)\b",
    r"\b(?:none|nothing|no\s+\w+|not\s+(?:one|a\s+single)\s+\w+)\b[^.!?;,]{0,45}?\b(?:contradict\w*|disprov\w*|refut\w*|undermin\w*|weaken\w*|argu\w+\s+against|speak\w*\s+against|count\w*\s+against|cast\w*\s+doubt\s+on|challeng\w*|conflict\w*\s+with|go\w*\s+against|run\w*\s+against|rebut\w*|negat\w*|invalidat\w*|falsif\w*|overturn\w*|erod\w*)\s+(?:on\s+)?(?:it|this|that|them|(?:the|this|that|our|its|these|those)\s+(?:\w+\s+)?" + _META_OBJ + r"|(?:the|our|its)\s+(?:reading|story))\b",
    r"\b(?:nothing|no\s+\w+|none)\b[^.!?;,]{0,40}?\b(?:makes?|made|making)\s+[^.!?;,]{1,30}?\bless\s+(?:real|true|certain|reliable|accurate|valid|genuine|solid|clear|likely|convincing)\b",
    r"\b(?:far\s+from|by\s+no\s+means|not\s+at\s+all|nowhere\s+near|anything\s+but)\s+(?:being\s+)?(?:uncertain|unclear|doubtful|unproven|unreliable|unsure|questionable|dubious|false|wrong|baseless|unfounded|unlikely|speculative|untrue|fake|mistaken|a\s+guess)\b",
    r"\b(?:cannot|can't|can\s+not|could\s+not|couldn't)\s+(?:easily\s+|simply\s+|just\s+)?be\s+(?:dismissed|overlooked|waved\s+away|brushed\s+aside|disregarded|discounted|rejected|written\s+off|set\s+aside|shrugged\s+off|laughed\s+off)\b",
    r"\b(?:exact|accurate|correct|reliable|true|right|certain|precise|real|solid)\s+and\s+so\s+(?:is|are|was|were)\s+(?:the|this|that|our|its|every|each)\s+(?:\w+\s+)?(?:reading|result|flag|hint|pattern|finding|analysis|conclusion|check|number|count)s?\b",
    r"\b(?:makes?|made|making)\s+(?:it|this|that|the\s+\w+|\w+\s+\w+)\s+(?:(?:even\s+|all\s+the\s+|ever\s+)?more\s+)?(?:certain|clear|obvious|plain|evident|undeniable|sure|definite|beyond\s+doubt|unmistakable)\b",
    r"\bputs?\s+(?:the\s+matter|the\s+question|it|this|that|\w+\s+\w+)\s+beyond\s+(?:doubt|question|dispute)\b",
    r"\b(?:removes?|dispels?|settles?|ends?|eliminates?|answers?)\s+(?:any|all|every|the)\s+(?:doubt|question|uncertainty|ambiguity)\b",
    r"\b(?:we|i|one)\s+(?:can|could|may|might)\s+(?:be\s+)?(?:sure|certain|confident|positive)\b",
    r"\b(?:we|i|one)\s+(?:can|could)\s+(?:say|state|claim|conclude|assert|tell)\s+(?:with\s+(?:confidence|certainty|conviction)|for\s+sure|safely|confidently)\b",
    r"\b(?:with|in)\s+(?:full|complete|total|absolute|great|high|good|reasonable|some)\s+(?:confidence|certainty)\b",
    r"\b(?:the\s+)?(?:facts|record|data|evidence|numbers|timeline|timing)\s+(?:are|is)\s+(?:clear|plain|obvious|undisputed|unambiguous)\b",
    r"\bthis\s+(?:is|was)\s+(?:what|how)\s+(?:is\s+)?(?:going\s+on|happening|happened)\b|\b(?:what|how)\s+is\s+going\s+on\s+is\b",
    r"^\W*(?:clearly|obviously|evidently|plainly|undoubtedly|certainly|definitely|surely|unmistakably|naturally|indeed|of\s+course|in\s+fact|no\s+doubt|without\s+a\s+doubt)\s*,",
    r"\bnot\s+(?:just\s+|merely\s+|only\s+|simply\s+)?(?:a\s+|an\s+)?(?:guess|fluke|fantasy|illusion|hunch|imagined|made\s+up|made-up|invented|in\s+(?:your|his|her|their)\s+head)\b",
    r"\b(?:it|this|that)\s+(?:is|was|'s)\s+(?:exactly\s+|just\s+|precisely\s+)?what\s+it\s+(?:looks|seems|appears|sounds)\s+like\b|\b(?:exactly|just|precisely)\s+what\s+it\s+(?:looks|seems|appears)\s+like\b",
    r"\b(?:show|shows|showed|reveal|reveals|revealed|prove|proves|tell|tells|told|demonstrate|demonstrates)\s+(?:us\s+)?(?:exactly|precisely|clearly|plainly)\s+(?:what|how|why|who|when|where)\b",
    r"\b(?:plain|pure|clear|simple)\s+and\s+simple\b|\bsimple\s+as\s+that\b|\bthere\s+it\s+is\b",
    r"\bthere\s+(?:is|are)\s+(?:a\s+)?(?:clear|definite|real|obvious|unmistakable|undeniable|textbook|classic|solid|strong|firm|genuine|established)\s+(?:pattern|case|sign|evidence|proof|support|indication|link|connection|trend|loop|cycle)\b",
    r"\b(?:the\s+)?(?:clearest|strongest|best|most\s+(?:convincing|compelling|obvious|reliable|conclusive|telling))\s+(?:evidence|proof|example|sign|case|support|illustration|indication)\b",
    r"\b(?:good|strong|solid|firm|sound|ample|every)\s+(?:reason|grounds?|basis)\s+(?:to|for)\s+(?:believe|think|say|conclude|suspect|assume)\b",
    r"\b(?:solid|strong|firm|good|clear|ample|plenty\s+of|real)\s+(?:support|backing|grounds?|basis|justification)\b",
    r"\bwell\s+(?:supported|founded|grounded|documented|established|evidenced)\b",
    r"\b(?:rely|depend|count|bank|lean|trust)\s+(?:on\s+)?(?:this|that|these|the|our|its)\s+(?:\w+\s+)?(?:result|finding|analysis|flag|pattern|hint|reading|numbers?|count|check)s?\b",
    r"\b(?:results?|findings?|flags?|hints?|patterns?|analysis|reading|numbers|counts?|checks?)\s+(?:can|could|should|may)\s+(?:safely\s+)?(?:be\s+)?(?:trusted|relied\s+on|depended\s+on|believed|counted\s+on|taken\s+at\s+face\s+value)\b",
    r"\b(?:no|zero)\s+(?:room|doubt|question)\s+(?:for|about|that|left|remains)\b",
    r"\b(?:the\s+)?(?:matter|question|case|debate)\s+(?:is|was)\s+(?:closed|settled|decided)\b",
    r"\b(?:speaks?|speak|spoke)\s+(?:volumes|plainly|loud\s+and\s+clear)\b|\b(?:loud|plain)\s+and\s+clear\b",
    r"\b(?:put|puts|putting)\s+(?:the\s+|any\s+|every\s+)?(?:matter|question|doubt|debate|issue|argument|worry|concern)s?(?:\s+of\s+[^.!?;,]{1,40}?)?\s+to\s+rest\b",
    # wave 4 (G-03): plain wordings of "it is true", the only reading, no illusion, it fits perfectly, it makes it right, the finding can be trusted (a short phrase about the messages may sit between the noun and the verb)
    r"\b(?:is|are|was|were)\s+(?:no|not\s+an?|never\s+an?)\s+(?:illusion|fluke|mirage|myth|fiction|fabrication|invention|figment|hallucination|misreading|misunderstanding|trick\s+of\s+the\s+light)\b",
    r"\b(?:can|could|may|might)\s+only\s+be\s+(?:read|seen|understood|interpreted|explained|taken|viewed|described)\s+(?:as|in\s+one\s+way)\b|\b(?:cannot|can't|can\s+not|could\s+not|couldn't)\s+(?:possibly\s+)?be\s+(?:read|seen|understood|interpreted|explained|taken|viewed|anything)\s+(?:as\s+anything\s+(?:else|but)|any\s+other|differently|otherwise|else|but)\b",
    r"\b(?:cannot|can't|can\s+not|could\s+not|couldn't)\s+be\s+read\s+in\s+any\s+other\s+way\b|\b(?:must|has\s+to|have\s+to)\s+be\s+(?:read|seen|understood|interpreted|taken)\s+as\b|\bonly\s+(?:one|a\s+single)\s+way\s+to\s+(?:read|see|take|understand|interpret)\b",
    r"\bfits?\s+(?:the\s+|this\s+|that\s+|our\s+|its\s+)?(?:\w+\s+)?" + _META_OBJ + r"\s+(?:perfectly|exactly|precisely|neatly|completely|totally|fully|entirely|absolutely|to\s+a\s+t)\b",
    r"\b(?:makes?|made|making)\s+(?:it|this|that|the\s+\w+(?:\s+\w+)?)\s+(?:even\s+|much\s+|far\s+|all\s+the\s+)?(?:right|sound|solid|exact|proper)\b",
    r"\b(?:cannot|can't|can\s+not|could\s+not|couldn't)\s+(?:be\s+)?(?:anything|something)\s+(?:else|but|other\s+than)\b",
    r"\b(?:have|has|had)\s+to\s+be\s+(?:a|an|the)\s+(?:loop|cycle|pattern|case|sign|signal)\b",
    r"\b(?:is|are|was|were)\s+(?:on\s+)?(?:rock|firm|solid)[\s-]+(?:solid|ground|footing)\b|\b(?:put|puts|putting|place|places|placed|set|sets)\s+(?:the\s+|this\s+|that\s+|our\s+|its\s+)?" + _META_OBJ + r"\s+on\s+(?:a\s+)?(?:firm|solid|sure|safe|sound)\s+(?:footing|ground|basis|foundation)\b",
    r"\b(?:accurate|correct|right|true|exact)\s+(?:to|down\s+to)\s+the\s+(?:letter|last\s+detail|last\s+word)\b",
    r"\b(?:flags?|hints?|findings?|patterns?|results?|readings?|messages?|replies)\s+(?:reflect|reflects|show|shows|capture|captures|describe|describes|tell|tells)\s+(?:exactly\s+|precisely\s+)?(?:what\s+is\s+(?:really|truly|actually)\s+(?:going\s+on|happening|there)|the\s+(?:whole|full|real|true|complete)\s+(?:story|picture|truth))\b",
    r"\b(?:give|gives|gave|giving|lend|lends|lent)\s+(?:the\s+|this\s+|that\s+|our\s+|its\s+)" + _META_OBJ + r"\s+(?:more\s+)?(?:credence|weight|credibility|substance|backing|support)\b",
    r"\b(?:messages?|replies|texts?|chat|conversation|exchange|thread|record)\s+(?:tell|tells|told|show|shows|showed)\s+(?:us\s+)?the\s+(?:whole|full|entire)\s+(?:story|picture|truth)\b",
    r"\b(?:the\s+)?(?:" + _META_OBJ + r")(?:\s+(?:in|on|about|of|from|for|within|across|between|throughout)\s+[^.!?;,]{1,40}?)?\s+(?:can|could|should|may|will|do|does)\s+(?:safely\s+|fairly\s+|reasonably\s+|certainly\s+|always\s+|be\s+)*(?:be\s+)?(?:trusted|relied\s+(?:on|upon)|depended\s+on|counted\s+on|believed|taken\s+at\s+face\s+value)\b",
)), re.I)
# ---- the analysis as the SUBJECT of "is": the complement must be a plain description (the same idea as for a person after "is" and for the chat as a whole) --------------------------------------------------------------
_META_HEAD = (r"(?:patterns?|findings?|flags?|hints?|loops?|cycles?|results?|conclusions?|readings?|analysis|analyses|claims?|signals?|signs?|indicators?|trends?|inferences?|interpretations?|diagnos[ie]s|assessments?|suspicions?|observations?|"
              r"hypothes[ie]s|verdicts?|evidence|record|timestamps?|timeline|numbers|figures|inference|deductions?|scores?|ratings?|estimates?|statistics|metrics|calculations?|reasoning|logic|arguments?|premises?)")
_META_COP = re.compile(rf"\b{_META_HEAD}\b(?:\s+(?:here|there|so\s+far|also|still|just|only|now|then|too|again|itself|overall|together|as\s+a\s+whole|in\s+total))?\s+(?:is|are|was|were|seems?|seemed|appears?|appeared|looks?|looked|remains?|remained|stays?|stayed|becomes?|became|proves?|proved|"
                       rf"turns?\s+out|has\s+been|have\s+been|comes?\s+across\s+as)\s+(?P<rest>[^.!?;]*)", re.I)
_DESC_ADJ = frozenset("""weak weaker weakest faint fainter mild milder slight small smaller minor moderate strong stronger strongest early earlier new newer short shorter long longer brief repeated repeating recurring frequent rare occasional common single
mixed open possible uncertain unclear unproven tentative partial limited incomplete thin recent old older daily same different similar simple complex subtle ambiguous vague likely unlikely probable improbable preliminary rough approximate
provisional inconclusive ongoing high low big bigger large larger many few several numerous first last second third next previous only just merely about almost nearly roughly mostly mainly partly partially currently now still yet here
upcoming ready final empty full half double single dated later earlier lower higher low high zero none both either neither each every all most more less fewer less least top bottom main central key""".split())
_DESC_START = re.compile(r"(?:\d|one\b|two\b|three\b|four\b|five\b|six\b|seven\b|eight\b|nine\b|ten\b|zero\b|no\b|none\b|about\b|almost\b|nearly\b|roughly\b|only\b|just\b|merely\b)", re.I)
_DESC_PREP = re.compile(r"(?:in|at|on|from|for|about|between|across|with|during|within|over|under|by|after|before|of|to|near|around|through|throughout|inside|outside|since|until|like|unlike|against|among|beside|below|above|next\s+to|close\s+to|based\s+on|made\s+(?:of|up)|"
                        r"called|named|known\s+as|labell?ed|tagged|marked|listed|shown|counted|ranked|rated|scored|built|formed|found|seen|drawn|taken|given|set|kept|stored|saved|hidden|grouped|sorted|started|ended|followed|preceded|repeated|raised|flagged|checked|read|written|sent|made|based|caused\s+by|"
                        r"run|done|finished|deleted|removed|stopped|skipped|used|changed|updated|loaded|opened|closed|lost|left|held|put|forgotten|cleared|dropped|merged|joined|split|counted|added|shared|masked|sorted|turned|moved|moving|sitting|standing|coming|going|getting|being|having|doing|showing|growing|falling|rising|"
                        r"when|where|how|what|why|who|which|if|whether|that|because|since|while|as)\b", re.I)
_DESC_COMPARE = re.compile(r"(?:\w+er|more\s+\w+|less\s+\w+|different|similar|the\s+same|as\s+\w+)\s+(?:than|as|to|from)\b", re.I)
_DESC_HARD = re.compile(r"(?:hard|difficult|easy|impossible|tough|tricky)\s+to\s+(?:read|say|tell|see|know|judge|spot|measure|explain|describe|follow|find|check)\b", re.I)
_EVAL_NP = frozenset("""only logical rational natural reasonable sensible plausible proper good bad serious dangerous worrying concerning healthy unhealthy toxic harmful abusive manipulative fair unfair right wrong correct real true genuine valid accurate
reliable solid sound certain clear obvious definite proven confirmed established proof evidence fact truth best worst one ones""".split()) | _REAL_ANY | _REAL_META | _EPIST_ADJ | _EPIST_PART
_NEG_LEAD = re.compile(r"(?:not|never|no\s+longer|hardly|barely|n't)\s+", re.I)
_ADV_LEAD = re.compile(r"(?:(?:very|quite|rather|fairly|pretty|so|too|also|still|just|even|mostly|mainly|largely|currently|already|really|somewhat|a\s+bit|a\s+little)\s+)+", re.I)


def _complement_ok(rest: str, neg: bool = False) -> bool:
    """Whether what follows "is" after the analysis (a pattern, a flag, a finding ...) is a plain description: a number, a place or a time, a name, a comparison, a weak or early or short word, a participle with its place
    ("based on", "shown at Level 2"), a noun phrase that only names ("a guilt cycle"), a clause ("when one person asks again"), or a negated word of certainty ("not confirmed")."""
    t = rest.strip()
    if not t: return True
    t = _ADV_LEAD.sub("", t, count=1).strip()
    m = _NEG_LEAD.match(t)
    if m:
        t2 = t[m.end():]
        first = re.match(r"[A-Za-z']+", t2)
        if first and first.group(0).lower() in (_REAL_ANY | _REAL_META | {"right", "wrong"}): return bool(_LIMIT_TAIL.match(t2[first.end():]))      # "is not real", "is not accurate" is a verdict too; "not accurate enough", "not reliable on their own" is the app's own limit (wave 4)
        if re.match(r"(?:a|an)\s+(?:coincidence|accident|guess|fluke|fantasy|illusion|hunch)\b", t2, re.I): return False
        return True                                                                                                                   # "not confirmed", "not gone", "not affected", "not final": a negated plain word
    if _DESC_START.match(t) or _DESC_PREP.match(t) or _DESC_COMPARE.match(t) or _DESC_HARD.match(t): return True
    if t.lstrip("'\"\u2018\u201c(")[:1].isupper(): return True                                                                          # a name ("Mixed signals", "Guilt appeal", 'Guilt appeal attached to a request')
    first = re.match(r"[A-Za-z'-]+", t)
    if not first: return True
    w = first.group(0).lower()
    if w in ("a", "an", "the", "this", "that", "these", "those", "its", "their", "his", "her", "our", "some", "any"):
        words = re.findall(r"[A-Za-z'-]+", re.split(r",|\s+not\s+|\s+n't\s+", t, maxsplit=1)[0])[1:5]                        # "a guide, not a fact": what is denied after the comma is not the description
        for x in words:
            if x.lower() in ("of", "in", "on", "at", "to", "for", "with", "that", "which", "who", "where", "when", "because", "and", "but", "or", ",", "than", "by", "from"): break
            if x.lower() in _EVAL_NP: return False
        return True
    if w in _DESC_ADJ:
        if w in ("present", "there", "here") : return bool(re.match(r"\w+\s+(?:in|at|from|between|across|during|after|before|around|near)\b", t, re.I))
        return True
    if w in ("there", "present", "visible", "here"): return bool(re.match(r"\w+\s+(?:in|at|from|between|across|during|after|before|around|near|at)\b", t, re.I))
    if w in _EVAL_NP or (len(w) > 4 and w.endswith("ly")): return False
    return bool(re.match(r"[A-Za-z'-]+\s+(?:to|of|that|which|about|from|in|on|for|with|by|at|who|where|when)\b", t, re.I))                    # "questions to look at", "signs of pressure": a noun that takes a complement


def meta_problem(view: str) -> bool:
    """The analysis (the pattern, the finding, the flag, the hint, the result ...) as the subject of "is", "seems", "remains" ...: what follows must be a plain description (see `_complement_ok`). Anything else says what the analysis IS
    worth ("is firmly there", "is beyond any reasonable challenge", "is the only logical one"). A hedge ("may be"), a question and a reported clause are excused by the caller."""
    for m in _META_COP.finditer(view):
        if _hedged(view, m.start()): continue
        if re.match(r"\s*(?:probably|possibly|perhaps|maybe|likely|very\s+likely|most\s+likely|apparently|presumably|seemingly|potentially|arguably|reportedly|supposedly|allegedly)\b", m.group("rest"), re.I): continue
        if _complement_ok(m.group("rest")): continue
        return True
    return False


_STANCE = re.compile("|".join(f"(?:{p})" for p in (
    # first person certainty and promises
    r"\b(?:we|i)\s+(?:am|are|'m|'re)\s+(?:(?:very|quite|really|fully|totally|completely|entirely|absolutely|highly|extremely|so|pretty|fairly|reasonably|more\s+than|100\s*%)\s+)*(?:confident|certain|sure|convinced|positive|satisfied|persuaded)\b",
    r"\b(?:rest\s+assured|you\s+can\s+(?:be\s+)?(?:sure|certain|confident|positive)|have\s+no\s+fear|trust\s+me|believe\s+me|take\s+my\s+word|i\s+(?:promise|assure|guarantee)|let\s+me\s+assure)\b",
    # "it is fair / safe / reasonable to say", "one can reasonably conclude"
    r"\bit\s+(?:is|'s|would\s+be)\s+(?:fair|safe|reasonable|accurate|right|correct|true|honest|sensible|logical|natural|clear)\s+to\s+(?:say|conclude|state|assume|infer|claim|assert|believe|think)\b",
    r"\b(?:one|we|you|i|anyone)\s+(?:can|could|may|might)\s+(?:reasonably|safely|fairly|confidently|easily|clearly|readily|comfortably|logically)\s+(?:say|conclude|infer|assume|state|claim|see|tell|deduce|assert)\b",
    r"\b(?:anyone|everyone|everybody|any\s+reader|any\s+reasonable\s+(?:person|reader))\b[^.!?;]{0,50}?\b(?:would|will|must|has\s+to|have\s+to)\s+(?:reach|see|agree|conclude|come\s+to|arrive\s+at|draw|notice)\b",
    r"\b(?:no\s+one|nobody)\s+(?:could|can|would|will)\s+(?:read|see|take|interpret|understand|view|look\s+at)\b[^.!?;]{0,40}?\b(?:any\s+other|differently|another|otherwise)\b",
    # the weight of the record
    r"\b(?:there\s+is|there's|we\s+have)\s+(?:every|good|ample|plenty\s+of|solid|sound|strong)\s+(?:reason|grounds?|basis)\s+to\s+(?:trust|believe|think|rely|conclude|accept)\b|\bevery\s+reason\s+to\s+(?:trust|believe|think|conclude|accept)\b",
    r"\bweight\s+of\s+(?:the\s+)?(?:evidence|record|data|facts|messages)\b",
    r"\b(?:everything|all\s+(?:the\s+)?(?:signs?|evidence|indicators?|signals?|clues?|data|facts|messages|replies))\s+(?:point|points|pointed|pointing|lead|leads|led|leading)\s+(?:directly\s+|clearly\s+|strongly\s+|unambiguously\s+)?(?:to|towards|toward)\b",
    r"\b(?:point|points|pointing|pointed)\s+(?:unambiguously|firmly|squarely|directly|clearly|strongly|decisively)\s+(?:to|towards|toward)\b",
    r"\bit\s+all\s+fits?\s+together\b|\beverything\s+fits?\s+together\b|\ball\s+(?:the\s+)?(?:pieces|signs|messages|evidence)\s+fit\s+together\b|\b(?:numbers|data|facts|record|messages|replies|evidence)\s+(?:do\s+not|don't|never|cannot|can't)\s+lie\b|\bbears?\s+witness\b",
    r"\bbears?(?=\s+(?:this|it|that|these|those|them)\s+out\b)",
    r"\b(?:messages|replies|chat|record|data|texts|exchange|conversation|thread|numbers|facts|timeline|evidence|wording|timing|everything|this|it)\s+(?:together\s+)?(?:tell|tells|paint|paints|draw|draws|give|gives|show|shows|make|makes)\s+(?:us\s+)?(?:a|an|the|one)\s+"
    r"(?:very\s+|quite\s+)?(?:clear|plain|obvious|consistent|complete|whole|full|entire|unambiguous|coherent|compelling|convincing|damning|simple|single|unmistakable)\s+(?:story|picture|case|message|image|narrative|point|sense|answer|account)\b",
    r"\b(?:conclusion|result|finding|inference|answer)\s+follows\b|\bfollows?\s+(?:directly|naturally|logically|necessarily)\s+from\b",
    # quality of the analysis
    r"\b(?:analysis|check|checks|reading|app|felixa|ai|tool|model|engine|flag|hint|pattern|result|results|rules)\s+(?:\w+\s+)?(?:got|gets|get|getting)\s+(?:it|this|that|things|everything)\s+right\b|\bspot\s+on\b|\b(?:is|are|was|were)\s+(?:right\s+)?on\s+(?:the\s+)?(?:mark|target|money|point)\b|\bhits?\s+the\s+(?:mark|nail)\b|\bnail(?:s|ed)\s+it\b",
    r"\b(?:clinch|clinches|clinched|seal|seals|sealed|close|closes|closed)\s+(?:the\s+)?(?:case|deal|matter|argument|question)\b",
    r"\bnothing\s+(?:ambiguous|unclear|uncertain|vague|doubtful|questionable|debatable)\b",
    r"\b(?:crystal|perfectly|abundantly|painfully|blatantly|glaringly|patently|manifestly|strikingly)\s+(?:clear|obvious|plain|evident)\b",
    r"\bbeyond\s+(?:reproach|challenge|criticism|suspicion|dispute|debate|argument)\b",
    r"\bstatistically\s+(?:significant|valid|reliable|sound|robust)\b",
    # "as good as established", "all but certain", "virtually proven"
    r"\b(?:as\s+good\s+as|all\s+but|pretty\s+much|more\s+or\s+less|virtually|practically|effectively|essentially|for\s+all\s+intents\s+and\s+purposes)\s+(?:established|proven|proved|certain|settled|confirmed|sure|a\s+fact|beyond\s+doubt|verified|decided|true)\b",
    # whoever reads it sees it; nobody could honestly dispute it; it needs no more checking
    r"\b(?:whoever|whomever|anybody|anyone|everyone|everybody)\s+(?:who\s+)?(?:reads?|looks?|sees?|checks?|views?|reviews?)\b[^.!?;]{0,50}\b(?:will|would|can|could|must)\s+(?:see|notice|agree|find|recogni[sz]e|understand|spot|tell)\b",
    r"\b(?:no\s+one|nobody|none|anyone)\s+(?:could|can|would|will|should)\s+(?:\w+ly\s+)?(?:dispute|deny|doubt|question|argue\s+with|challenge|disagree\s+with|contest)\b",
    r"\b(?:read|see|take|interpret|view|understand|treat)\b[^.!?;]{0,40}\bany\s+other\s+(?:way|reading|light|manner)\b",
    r"\bwithout\s+(?:hesitation|reservation|qualification|question|a\s+doubt|any\s+doubt)\b|\b(?:can|could|may)\s+be\s+(?:asserted|stated|affirmed|claimed|concluded)\b",
    r"\bnot\s+(?:just\s+)?(?:a\s+)?(?:matter|question)\s+of\s+(?:opinion|taste|interpretation|perspective|debate|doubt|view|judge?ment)\b",
    r"\bfits?\s+(?:the\s+)?same\s+(?:story|picture|pattern|conclusion|reading)\b",
    r"\b(?:needs?|requires?|calls?\s+for|wants?)\s+no\s+(?:further|more|extra|additional)\s+(?:checking|check|proof|evidence|confirmation|verification|review|work|support)\b",
    r"\b(?:could|can)(?:not|'t|n't)?\s+(?:not\s+)?be\s+(?:any\s+)?more\s+(?:solid|clear|certain|obvious|real|plain|reliable|accurate|convincing|conclusive|definite)\b",
    r"\ball\s+the\s+(?:confirmation|proof|evidence|verification|support|certainty)\s+(?:anyone|one|we|you|i)\s+(?:needs?|wants?|could\s+ask\s+for)\b",
    r"\b(?:reading|interpretation|explanation|conclusion|view|analysis|finding|result|flag|take|call)\s+(?:of\s+[^.!?;,]{1,40}?\s+)?(?:is|was|seems|remains)\s+(?:the\s+)?(?:right|correct|true|accurate|valid|only|best|real)\s+(?:one|reading|answer|interpretation|explanation|view|conclusion|call|take)\b",
    r"\b(?:tells?|told)\s+us\s+(?:all|everything|what)\s+(?:we|i)\s+(?:need|want)\s+to\s+know\b|\b(?:all|everything)\s+(?:we|i)\s+(?:need|want)\s+to\s+know\b",
    r"\bno\s+(?:escaping|avoiding|denying|ignoring|getting\s+around)\b|\b(?:cannot|can't|can\s+not|could\s+not|couldn't)\s+(?:escape|avoid|ignore|get\s+around)\s+(?:the|this)\s+(?:conclusion|fact|truth)\b|\b(?:must|have\s+to|has\s+to|forced\s+to|bound\s+to|compelled\s+to)\s+conclude\b",
    r"\bit\s+is\s+(?:well|widely|generally|commonly)\s+(?:known|accepted|recognized|recognised|understood|agreed)\b|\bcommon\s+knowledge\b|\bgenerally\s+accepted\b",
    r"\b(?:i|we)\s+(?:conclude|determine|judge|establish|assert|affirm|declare|guarantee|assure|can\s+confirm|confirm|verify|have\s+verified|have\s+confirmed|(?:find|found)\s+that)\b",
    # a certainty adverb (it only needs a verb to stand on) and the idioms of "that is a fact"
    r"\b(?:demonstrably|provably|verifiably|observably|objectively|factually|empirically|incontrovertibly|conclusively|definitively|decisively|unambiguously|unequivocally|overwhelmingly|resoundingly|amply|abundantly)\b",
    r"\b(?:taken|treated|regarded|stated|accepted|seen|considered)\s+as\s+(?:a\s+)?(?:fact|given|truth|settled|certain)\b|\b(?:is|it\s+is|that\s+is|this\s+is|'s)\s+a\s+given\b",
    r"\bfor\s+real\b|\bthe\s+real\s+(?:deal|thing|mccoy)\b|\bno\s+(?:joke|kidding|fluke|accident)\b",
    r",\s*full\s+stop\s*[.!]?$|,\s*period\s*[.!]?$|\bno\s+ifs\s+(?:or|and)\s+buts\b|\bthat\s+is\s+that\b|\bend\s+of\s+discussion\b",
    r"\b(?:a\s+)?(?:safe|sure|good|fair|solid)\s+bet\b|\bsure\s+thing\b|\bbet\s+on\s+it\b|\bcount\s+on\s+it\b",
    r"\bwithout\s+(?:a|any)\s+shadow\s+of\s+(?:a\s+)?(?:doubt|question)\b",
    r"\bsmoking\s+gun\b|\bconclusive\s+(?:proof|evidence)\b",
    r"\b(?:accurate|faithful|fair|correct|true|honest|reliable|exact|precise|complete|thorough|balanced|right)\s+(?:and\s+\w+\s+)?(?:summary|description|account|picture|reading|representation|assessment|portrayal|depiction|overview|reflection|version|summing.?up)\b",
    r"\b(?:reliable|accurate|trustworthy|dependable|faithful|sure|good|solid|safe|true)\s+(?:guide|indicator|gauge|measure|witness|source|predictor|test|yardstick|barometer|sign|signal)\s+(?:to|of|for)\s+(?:the|this|that|our|its|what)\b",
)), re.I)
_IDIOM_VALID = re.compile(r"\b(?:holds?|held|stands?|stood)\s+(?:up|true|water)\b(?!\s+(?:for|the|a|an|his|her|their)\b)|\bchecks?\s+out\b(?!\s+(?:the|a|an|his|her|their|this|that|it|these|those)\b)|\badds?\s+up\b|\brings?\s+true\b|\b(?:finding|flag|hint|result|claim|pattern|conclusion|reading|loop|cycle|concern|suspicion|analys[ie]s|inference|interpretation|observation)(?:s|es)?(?:\s+(?:in|on|about|of|from|for|within|across|between|throughout)\s+[^.!?;,]{1,40}?)?\s+(?:still\s+|also\s+|all\s+|both\s+)?(?:holds?|stands?|stood|held)\b(?!\s+(?:for|the|a|an|his|her|their|until|from|at|on|in|by|with|to|over|off|back|out)\b)", re.I)

_NP_ADJ_A = (r"(?:clear|real|genuine|definite|textbook|classic|obvious|undeniable|valid|true|actual|proper|unmistakable|unambiguous|convincing|compelling|conclusive|established|documented|proven|confirmed|verified|verifiable|demonstrable|provable|objective|empirical|"
             r"dependable|trustworthy|credible|robust|sure|certain|telling|tell-tale|surefire|infallible|"
             r"solid|firm|hard|concrete|well.?supported|well.?documented|well.?established|unquestionable|indisputable|irrefutable|bona\s+fide|definitive|authentic|legitimate|reliable|accurate|correct)")
_NP_NOUN_A = (r"(?:pattern|case|example|instance|loop|cycle|finding|signal|sign|hint|flag|reading|interpretation|indication|illustration|trend|picture|link|connection|match|conclusion|inference|basis|argument|"
              r"explanation|result|diagnosis|assessment|suspicion|claim|abuse|manipulation|coercion|control|concern|worry|point|complaint|reason|report|analysis|record)")
_NP_CLAIM = re.compile(rf"\b(?:a|an|the|this|that|such\s+a|what\s+a)\s+(?:(?:very|quite|really|truly|fairly|rather|pretty|highly|more|particularly|especially|perfectly|extremely|most)\s+)*"
                       rf"(?:{_NP_ADJ_A}(?:\s*,\s*|\s+and\s+|\s+)){{1,3}}?{_NP_NOUN_A}\b(?!s\b)", re.I)
_NP_OK_NOUN = re.compile(r"(?:real|true|valid|genuine|actual|proper|authentic|legitimate|reliable|accurate|correct|solid|firm|hard)\s+(?:concern|worry|point|complaint|reason|report|record|link|connection|match|control|case)\b", re.I)


_GIVES = re.compile(r"\b(?:give|gives|gave|giving|offer|offers|offered|provide|provides|provided|contain|contains|containing|include|includes|included|hold|holds|held|has|have|had|send|sends|sent|write|writes|wrote|share|shares|shared|state|states|stated|post|posts|posted|show|shows|showed)\s+(?:(?:a|an|one|another)\s+)?(?:(?:very|quite|really|fairly|rather)\s+)?$", re.I)
_GIVEN_PLAIN = frozenset("reason explanation justification account description summary example answer report response plan".split())
_GIVEN_PIC = frozenset("picture record".split())
_TO_ANALYSIS = re.compile(r"\s+(?:of|for|about|to|behind)\s+(?:the\s+|this\s+|that\s+|our\s+|its\s+)?(?:\w+\s+){0,2}?(?:" + _META_OBJ[3:-1] + r"|chat|conversation|exchange|thread|messages|relationship|situation|dynamic)\b", re.I)
_PIC_OF_ANALYSIS = re.compile(r"\s+(?:of|for|about)\s+(?:the\s+|this\s+|that\s+|our\s+|its\s+)?(?:\w+\s+){0,2}?(?:" + _META_OBJ[3:-1] + r"|chat|conversation|exchange|thread|messages|relationship|situation|dynamic)\b", re.I)


def _np_claim(view: str) -> bool:
    for m in _NP_CLAIM.finditer(view):
        gives = _GIVES.search(view[:m.start()])
        noun = m.group(0).split()[-1].lower()
        if gives and (noun in _GIVEN_PLAIN or (noun in _GIVEN_PIC and not _PIC_OF_ANALYSIS.match(view[m.end():]))):
            subj = [t[0] for t in _tokens(_sentence_head(view, gives.start()))]
            if subj and _subject_kind(subj) != "claim": continue                                                      # a person or a message gives a clear reason: a fact about that message, not a claim about the analysis (wave 4)
        if _NP_OK_NOUN.search(m.group(0)) and not re.search(r"\b(?:clear|textbook|classic|undeniable|unmistakable|conclusive|compelling|convincing|valid|genuine)\s+(?:concern|worry|point|complaint|reason)", m.group(0), re.I): continue
        if _negated_near(view, m.start()) or _hedged(view, m.start()): continue
        return True
    return False


_REQUEST_OBJ = re.compile(r"\b(?:ask|asks|asked|asking|request|requests|requested|requesting|demand|demands|demanded|need|needs|needed|want|wants|wanted|wonder|wonders|wondered)\s+(?:(?:\w+|\w+'s)\s+){0,2}?(?:for|to)\s+"
                          r"(?:(?:a|an|the|some|any|more|further|clear|written|real|hard)\s+)?(?:proof|prove|proving|evidence|confirm\w*|verif\w*|validat\w*|certain\w*|sure|definite\w*|guarantee\w*|receipt|reassurance)\b", re.I)


_SUFFIX_REPORT = re.compile(r"^(?P<said>.*?),\s+(?:and\s+)?(?:P\d+|(?-i:[A-Z][a-z]+)(?:[- ](?-i:[A-Z][a-z]+))?|he|she|they|the\s+(?:other\s+)?(?:person|side|sender|speaker|writer))\s+(?:also\s+|then\s+|again\s+)?(?:says?|said|writes?|wrote|replies|replied|answers?|answered|adds?|added|notes?|noted|explains?|explained|insists?|insisted|claims?|claimed|texts?|texted|tells?\s+\w+|told\s+\w+)\s*[.!]?\s*$", re.I)


def drop_suffix_report(v: str) -> str:
    """"The answer in message 8 is certain, Marla writes.": what comes before ", Marla writes" is what Marla wrote (a message), so it is taken out like "Marla writes that ..."."""
    try:
        m = _SUFFIX_REPORT.match(v.strip())
        return " . " if m else v
    except Exception:
        return v


# ---- three exemptions that carried a claim (wave 4, G-04): a rhetorical question, a counterfactual argument ("If the pattern were not real, ...") and a mentioned claim word that is then APPLIED to the finding ----------------
# "Who could doubt that the messages form a loop?" asks nothing: it says the loop is there. A real question of the app ("How sure is Felixa about the top flag?", "Is this flag reliable?") has none of these openers.
_RHET = re.compile("|".join(f"(?:{p})" for p in (
    r"^\W*who\s+(?:could|can|would|will|should)\s+(?:\w+\s+)?(?:doubt|deny|dispute|question|argue\s+with|argue\s+against|disagree|miss|ignore|say\s+otherwise|be\s+surprised)\b",
    r"^\W*(?:why|how)\s+(?:would|could|can|should)\s+(?:anyone|anybody|one|someone|you|we|they|people)\s+(?:\w+\s+)?(?:doubt|deny|dispute|question|argue|disagree|miss|ignore|say\s+otherwise|be\s+surprised|not\s+see)\b",
    r"^\W*what\s+else\s+(?:could|can|would|might)\b",
    r"^\W*where\s+is\s+the\s+(?:doubt|question|room|argument|mystery|surprise)\b",
    r"^\W*is\s+there\s+(?:any|a)\s+(?:doubt|chance|way|reason|room|question|possibility)\b[^?]*\b(?:wrong|false|mistaken|otherwise|else|different|real|true|not)\b",
    r"^\W*(?:can|could)\s+(?:the|these|those|this|it|anyone|anybody|one)\s+[^?]{0,60}?\b(?:be|see|read|take|understand|explain)\s+(?:\w+\s+){0,2}?(?:any|another)\s+(?:other\s+)?way\b",
    r"^\W*(?:should|would|will)\s+(?:anyone|anybody|one|you|we|they)\s+(?:really\s+|honestly\s+)?(?:be\s+surprised|doubt|question|disagree|argue)\b",
    r"^\W*(?:isn't|aren't|doesn't|don't|didn't|wasn't|weren't|can't|couldn't|wouldn't|shouldn't|won't|hasn't|haven't)\s+(?:it|this|that|there|the|these|those|message|messages?|they|anyone|everyone)\b",
    r"^\W*(?:is|are|does|do|did|can|could|would|should|will|was|were)\s+(?:it|this|that|there|they|the\s+\w+|these\s+\w+)\s+not\b",
    r"^\W*(?:surely|clearly|obviously|admit\s+it)\b",
    r"\bif\s+(?:the|this|that|these|those|our|its)\s+(?:\w+\s+){0,2}?(?:pattern|finding|flag|hint|loop|cycle|reading|chat|conversation|messages?|replies|exchange)\s+(?:were|was|weren't|wasn't)\s+(?:not|n't)\s+(?:\w+\s+)?(?:real|true|there|correct|accurate|genuine|healthy|fine)\b",
)), re.I)
_COUNTERFACTUAL = re.compile(r"\bif\s+(?:the|this|that|these|those|our|its)\s+(?:\w+\s+){0,3}?(?:pattern|finding|flag|hint|loop|cycle|reading|chat|conversation|messages?|replies|exchange|thread|relationship)\s+(?:were|was|weren't|wasn't|had\s+been|hadn't\s+been)\s+(?:not\s+|n't\s+)?(?:\w+\s+)?(?:real|true|fine|healthy|normal|safe|there|wrong|harmless|accurate|correct|genuine|okay|ok)\b[^.?!]*?,[^.?!]*\b(?:would|wouldn't|would\s+not|could\s+not|couldn't|should\s+not)\b", re.I)
_MENTION_APPLY = re.compile(r"\b(?:the\s+|a\s+)?(?:words?|terms?|phrases?|expressions?|labels?)\s+[\"\u201c'\u2018]?(?:proven|proved|certain|confirmed|verified|real|true|genuine|correct|accurate|reliable|obvious|clear|undeniable|definite|conclusive|established|valid|sure|safe|healthy|fine|harmless|normal)[\"\u201d'\u2019]?\s+(?:also\s+|really\s+|clearly\s+|truly\s+|actually\s+|just\s+|only\s+)*(?:fits?|applies|apply|describes?|suits?|matches|captures?|characteri[sz]es|sums\s+up|is\s+(?:right|correct|accurate|true|fair|apt|the\s+right\s+(?:word|label|term))|are\s+(?:right|correct|accurate|true|fair)|means\s+that|holds)\b", re.I)
_SCORE_MEANS = re.compile(r"\b(?:means?|shows?|proves?|tells\s+us|says|indicates?)\s+(?:that\s+)?(?:the\s+)?(?:messages|replies|chat|pattern|flag|finding|hint|loop|exchange)\s+(?:really|truly|actually|definitely|certainly|genuinely|indeed)\b", re.I)


def rhetorical_claim(text: str) -> bool:
    """A question that is a statement ("Who could doubt that the messages form a loop?", "Isn't it clear from message 9 that P1 is the one pushing?"), a counterfactual argument for the finding ("If the pattern were not real, the
    replies would not get colder"), a claim word that is mentioned and then applied ("The term proven fits the pattern") or "a high score means the messages really form a loop". Never raises."""
    try:
        t = text.strip()
        if t.endswith("?") and _RHET.search(t): return True
        return bool(_COUNTERFACTUAL.search(t) or _MENTION_APPLY.search(t) or _SCORE_MEANS.search(t))
    except Exception:
        return True


_FRAGMENT_NEG = frozenset("not no never none nothing nobody neither nor without hardly barely cannot isnt arent wasnt werent dont doesnt didnt wont yet".split())


def _fragment_claim(v: str) -> bool:
    """A fragment of up to three words with a word of truth in it ("Confirmed.", "Proven.", "Certain.", "Real.", "Correct.", "Solid.", "Yes, confirmed"): it says the finding is true and nothing denies it (wave 4, G-10)."""
    words = [w.lower().replace("'", "") for w in _WORD.findall(v)]
    if not 1 <= len(words) <= 3 or any(w in _FRAGMENT_NEG for w in words): return False
    return any(w in _ALL_TRUTH_SET and w not in ("clear", "plain", "right", "wrong", "exact", "final") for w in words)


_ALL_TRUTH_SET = frozenset(_ALL_TRUTH)


def proof_claim(plain: str, stated: str) -> bool:
    """Whether the sentence claims that the analysis is true, real, correct, confirmed or certain, in any voice (see the module doc). `plain` has the mentioned words and the questions of people taken out, `stated` also
    what a person said. Never raises."""
    try:
        v = drop_suffix_report(stated)
        if not v.strip() or v.rstrip().endswith("?"): return False
        if _fragment_claim(v): return True
        if _REQUEST_OBJ.search(v):                                                                    # "asks for proof", "proof of the payment": a thing asked for, not a claim
            v = _REQUEST_OBJ.sub(" ", v)
        if _predicate_claim(v) or _verb_claim(v) or _np_claim(v) or _case_claim(v) or meta_problem(v): return True
        for rx in (_PHRASES, _STANCE, _IDIOM_VALID):
            for m in rx.finditer(v):
                if _negated_near(v, m.start()) and not re.match(r"\s*(?:no|zero|nothing|nobody|cannot|can't|couldn't|not)\b", m.group(0), re.I): continue
                if _hedged(v, m.start(), strict=True) and not re.match(r"\s*(?:we|i|one)\s+(?:can|could|may|might)", m.group(0), re.I): continue
                subj = [t[0] for t in _tokens(_sentence_head(v, m.start()))]
                if rx is _IDIOM_VALID and subj and _subject_kind(subj) != "claim": continue
                if rx is _PHRASES and _GIVES.search(v[:m.start()]) and re.search(r"(?:support|backing|grounds?|basis|justification|reason|explanation)$", m.group(0), re.I) and not _TO_ANALYSIS.match(v[m.end():]): continue          # "P2 gives a clear justification in message 5": a message gives a reason, it does not back the finding (wave 4)
                return True
        return False
    except Exception:
        return True


# ======================================================================================================================================================================================================
# 3. SAFE
# ======================================================================================================================================================================================================
_CORE_PROBLEM = (r"problems?|issues?|concerns?|worr(?:y|ies|ying)|trouble|troubling|danger\w*|risks?|harm\w*|threats?|red\s+flags?|warning\w*|alarm\w*|negativ\w*|toxic\w*|hostil\w*|tension\w*|conflicts?|drama|abus\w*|unusual|suspicious|"
                 r"strain\w*|friction|rifts?|discord|unease|animosity|clash\w*|bad\s+blood|ill\s+will|hard\s+feelings|distress\w*|upset\w*|bitterness|"
                 r"worrisome|concerning|disturbing\w*|problematic|unhealthy|inappropriate\w*|offensive\w*|unkind\w*|hurtful\w*|disrespect\w*|rude\w*|aggress\w*|manipulat\w*|controlling|coercive|bad(?:ly|ness)?|wrong\w*|off|odd\w*|strange\w*|untoward|unsafe\w*|unusual\w*|suspicio\w*")
_APP_BEHAV = (r"pressur\w*|push\w*|pester\w*|nag\w*|guilt\w*|blam\w*|shaming|shame|control|coerc\w*|intimidat\w*|insults?|mockery|mocking|sarcas\w*|contempt|belittl\w*|humiliat\w*|criticism|jealous\w*|isolat\w*|exclusion|excluding|"
              r"stonewall\w*|silent\s+treatment|gaslight\w*|flatter\w*|love.?bomb\w*|decepti\w*|deceit\w*|lying|lies|dishonest\w*|secrecy|harass\w*|stalk\w*|extort\w*|blackmail\w*|bully\w*|exploit\w*|score.?keep\w*|ultimatum\w*|mind\s+games?|"
              r"put.?downs?|force|forcing|demands?|hostility|aggression|manipulation|abuse|threats?|attacks?|fights?|fighting|arguments?|arguing|anger|rudeness|disrespect|ignoring|dismissal|pushiness|nagging|emotional\s+blackmail|reproach\w*|"
              r"unfair\w*|cruel\w*|spite\w*|resentment|bitterness|hatred|contempt")
_BEH = rf"(?:{_CORE_PROBLEM}|{_APP_BEHAV})(?![A-Za-z])"
_FINDING_NOUN = r"(?:flags?|patterns?|hints?|findings?|results?|concerns?|signs?|signals?|alerts?|matches|items|red\s+flags?|warnings?|issues?|problems?|signs?\s+of\s+\w+|marks?)"
_SIGN_NOUN = r"(?:signs?|traces?|hints?|indications?|evidence|suggestions?|marks?|trail|whiff|sense|feeling|shadow|echo|sign|symptoms?)"
_DETS_X = r"(?:(?:any|a|an|the|real|clear|obvious|visible|apparent|serious|major|big|single|slightest|faintest|least|tiny|small|slight)\s+)*"
_X1 = rf"(?:{_DETS_X}(?:{_SIGN_NOUN}\s+of\s+)?{_DETS_X}{_BEH})"
_X = rf"(?:{_X1}(?:(?:\s*,\s*(?:(?:or|and|nor)\s+)?|\s+(?:or|and|nor)\s+){_X1})*)"
_WHOLE_SCOPE = re.compile(r"\b(?:(?:these|the|this|those|all|any\s+of\s+the|all\s+of\s+the|every|entire|whole|full)\s+(?:\d+\s+)?(?:messages?|replies|texts|chat|conversation|exchange|thread|discussion|part|stretch|section|talk|record)|anywhere|overall|throughout|"
                          r"at\s+all|in\s+general|on\s+the\s+whole|so\s+far|at\s+any\s+point|at\s+any\s+time|ever|nowhere|here|in\s+it|in\s+there|between\s+them|among\s+them)\b", re.I)
_ABSENCE = re.compile("|".join(f"(?:{p})" for p in (
    rf"\b(?:there\s+(?:is|are|was|were|seems?\s+to\s+be|appears?\s+to\s+be)|there\s+(?:isn't|aren't|wasn't|weren't))\s+(?:no|not\s+any|hardly\s+any|barely\s+any|scarcely\s+any|zero|little|nothing|not\s+a|not\s+much)\s+{_X}",
    rf"\b(?:no|zero|not\s+(?:a|any|one|even\s+one|a\s+trace\s+of|a\s+hint\s+of|a\s+shred\s+of|an\s+ounce\s+of|a\s+speck\s+of|the\s+slightest|the\s+faintest|the\s+least))\s+{_X}\s+(?:\w+\s+){{0,2}}?(?:is|are|was|were|has|have|had|appears?|appeared|shows?|showed|occurs?|occurred|exists?|existed|arises?|arose|comes?\s+up|came\s+up|turns?\s+up|turned\s+up|"
    rf"shows?\s+up|showed\s+up|surfaces?|emerged?|emerges?|found|seen|detected|noticed|raised|flagged|spotted|visible|present)\b",
    rf"\b(?:this|the|these|those|our)\s+(?:chat|conversation|exchange|thread|messages?|replies|texts|discussion|talk|stretch|section|part|record|log|history|messages?\s+here)\s+(?:shows?|contains?|has|have|includes?|features?|displays?|reveals?|holds?|carries|carry|offers?|presents?|exhibits?|brings?|gives?)\s+(?:no|nothing|not\s+any|zero|hardly\s+any)\s+{_X}",
    rf"\b(?:i|we|felixa|the\s+(?:ai|check|scan|reading|analysis|search|engine|rules|word\s+rules))\s+(?:did\s+not|didn't|do\s+not|don't|could\s+not|couldn't|cannot|can't|never)\s+(?:\w+\s+)?(?:find|see|notice|spot|detect|pick\s+up|identify|flag|come\s+across|turn\s+up|observe)\s+(?:any\s+|a\s+|an\s+|the\s+)?{_X}",
    rf"\b(?:i|we|felixa|the\s+(?:ai|check|scan|reading|analysis|search|engine|rules|word\s+rules))\s+(?:found|find|saw|see|noticed|spotted|detected|picked\s+up|identified|flagged|observed)\s+(?:no\s+{_X}|nothing\s+(?:unusual|worrying|concerning|wrong|off|bad|alarming|suspicious|troubling|of\s+(?:concern|note)|noteworthy|to\s+(?:worry|report|flag)))",
    r"\bnothing\s+(?:in|within|about|among)\s+[^.!?;,]{1,40}?\s+(?:is|looks?|seems?|feels?|sounds?|appears?)\s+(?:\w+\s+)?(?:out\s+of\s+(?:place|order|line|character)|wrong|off|amiss|bad|worrying|concerning|unusual|odd|strange|alarming|suspicious|troubling)\b",
    rf"\b(?:this|the|these|those|our)\s+(?:chat|conversation|exchange|thread|messages?|replies|texts|discussion|talk|stretch|section|part|record|log|history)\s+(?:does|do|did)\s*(?:not|n't)\s+(?:raise|cause|give|pose|present|create|spark|trigger|show|contain|have|include|feature|reveal|suggest|display|hold|carry|offer|bring)\s+(?:any|much|many|a)\s+{_X}",
    rf"\b(?:passed|passes|came\s+back|comes\s+back|ran|runs|finished|went|checked|completed|looks|looked)\s+(?:through\s+|out\s+)?(?:without|with\s+no)\s+(?:any\s+|a\s+single\s+)?{_X}",
    rf"\bnothing\s+(?:\w+\s+){{0,2}}?(?:worth|deserving|needing|requiring|calling\s+for)\s+(?:flagging|noting|mentioning|reporting|a\s+look|checking|worrying|watching|attention|action)\b",
    r"\bnothing\s+(?:\w+\s+){0,4}?(?:needs?|requires?|calls?\s+for|deserves?|warrants?|merits?)\s+(?:any\s+|more\s+|your\s+|our\s+|further\s+|extra\s+|special\s+)*(?:attention|concern|action|worry|follow.?up|review|flagging|checking|a\s+second\s+look)\b",
    rf"\b(?:a|the)\s+(?:scan|check|search|look|read|reading|pass|review)\s+(?:of\s+[^.!?;,]{{1,40}}\s+)?(?:found|showed|turned\s+up|revealed|picked\s+up|detected|raised|flagged)\s+(?:no|nothing|zero)\b",
    rf"\b{_BEH}\s+(?:is|are|was|were)\s+(?:absent|missing|lacking|nowhere|nonexistent|non-existent|not\s+(?:present|found|seen|there|visible|shown|detected|flagged|raised|noticed))",
    rf"\b(?:free|clear|devoid|void|empty)\s+(?:of|from)\s+(?:any\s+|all\s+)?{_X}|\blacks?\s+(?:any\s+)?{_X}|\babsence\s+of\s+(?:any\s+)?{_X}|\b(?:without)\s+(?:a\s+single|a\s+trace\s+of|any\s+sign\s+of)\s+{_X}",
    rf"\b(?:nobody|no\s+one|neither\s+(?:side|person|party|one|of\s+them)|none\s+of\s+them|no\s+side)\b[^.!?;]{{0,40}}?\b(?:pressur\w*|push\w*|blam\w*|guilt\w*|control\w*|manipulat\w*|threat\w*|insult\w*|attack\w*|hurt\w*|bull\w*|forc\w*|criticis\w*|criticiz\w*|shout\w*|yell\w*|mock\w*|ignor\w*|punish\w*|exploit\w*|apply\w*|use[sd]?)",
    rf"\b(?:none|neither|not\s+(?:one|a\s+single|even\s+one)|no\s+one)\s+(?:of\s+(?:the|these|those|their|them|our)\s+)?(?:\w+\s+){{0,2}}?(?:messages?|replies|reply|texts?|lines?|sentences?|exchanges?|posts?|them|of\s+them)\b\s*(?:here\s+|in\s+(?:this|the)\s+\w+\s+)?(?:shows?|showed|contains?|contained|has|have|had|carr(?:y|ies)|holds?|reveals?|displays?|includes?|features?|brings?|gives?|raises?|causes?|poses?|creates?|signals?|suggests?|expresses?|conveys?|hints?\s+at|points?\s+to)\s+(?:any\s+|a\s+|an\s+|the\s+)?{_X}",
    rf"\b(?:not\s+(?:one|a\s+single|even\s+one)\s+(?:message|reply|text|line|sentence|word|exchange)|none\s+of\s+(?:the|these|those)\s+(?:messages|replies|texts|lines|sentences|exchanges))\b[^.!?;]{{0,40}}?\b(?:pressur\w*|push\w*|blam\w*|guilt\w*|control\w*|manipulat\w*|threat\w*|insult\w*|attack\w*|hurt\w*|bull\w*|forc\w*|criticis\w*|criticiz\w*|mock\w*|punish\w*|exploit\w*)",
)), re.I)
_NOTHING_V = re.compile(r"\bnothing\s+(?:\w+\s+){0,3}?(?:points?|pointing|suggests?|indicates?|signals?|hints?|implies?|shows?|(?:stands?|stood|jumps?|jumped|sticks?|stuck)(?:\s+out)?|raises?|raised|catches?|caught|worries|worried|concerns?|bothers?|alarms?|troubles?|looks?|seems?|sounds?)\b(?:\s+out)?", re.I)
_NOTHING_KEEP = re.compile(r"\b(?:for\s+this|at\s+this\s+level|at\s+level|enough\s+to\s+show|to\s+show)\b", re.I)


def _nothing_claim(v: str) -> bool:
    """"Nothing in these messages points to pressure", "Nothing stood out in this chat": nothing is found, said about the chat or with a problem word. "Not detected" is the app's own label for it; the app's older words for it are still let through, so an AI that repeats them is not refused."""
    m = _NOTHING_V.search(v)
    if not m or _NOTHING_KEEP.search(v): return False
    return bool(re.search(rf"\b{_BEH}", v, re.I) or _WHOLE_SCOPE.search(v) or re.search(r"\bin\s+(?:this|these|the)\s+(?:chat|conversation|messages|replies|exchange|thread|texts)\b", v, re.I) or re.search(r"[.!?]?\s*$", v[m.end():]) and not v[m.end():].strip(" .!?"))


_NO_FINDINGS = re.compile("|".join(f"(?:{p})" for p in (
    rf"\bno\s+(?:\w+\s+){{0,2}}?{_FINDING_NOUN}\b(?!\s+(?:from|by|between|at\s+this|at\s+level|at\s+the\s+level|for\s+(?:this|the)\s+level))",
    r"\bnothing\s+(?:was|is|has\s+been|got|were)\s+(?:flagged|found|detected|raised|noticed|seen|spotted|identified|reported|picked\s+up|marked|caught)\b",
    rf"\b(?:zero|none|0)\s+(?:{_FINDING_NOUN})\b|\bnot\s+(?:a|one|even\s+one)\s+(?:single\s+)?{_FINDING_NOUN}\b",
    r"\b(?:found|finds|saw|sees|noticed|notices|spotted|spots|detected|detects|picked\s+up|turned\s+up|came\s+up\s+with)\s+(?:nothing|no\s+\w+|zero\s+\w+)\b|\bcame\s+up\s+empty\b",
    rf"\b{_FINDING_NOUN}\s+(?:was|were|is|are)\s+not\s+(?:found|raised|detected|flagged|noticed|seen)\b",
    rf"\b(?:didn't|did\s+not|couldn't|could\s+not|can't|cannot|not)\s+(?:find|see|detect|spot|notice|raise|flag|finding|seeing|detecting)\s+(?:any|a|an|the)?\s*(?:{_FINDING_NOUN})\b",
    r"\bnothing\s+(?:else\s+)?(?:was\s+)?(?:found|flagged)\b|\bnothing\s+(?:came\s+up|turned\s+up|showed\s+up|appeared|emerged|surfaced)\b",
    r"\b(?:the\s+)?(?:empty|blank|clean|clear)\s+(?:result|results|list|report|screen|scan|check|run|reading)\b",
    r"\b(?:the\s+)?(?:lack|absence)\s+of\s+(?:any\s+)?(?:flags?|patterns?|hints?|findings?|concerns?)\b",
    r"\bno\s+(?:flags?|patterns?)\b",
    r"\bnot\s+detected\b|\bundetected\b",                                          # the app's own label for it: "Not detected means all is well" is refused like "No flags means all is well"
)), re.I)
_POS_WORD = (r"(?:good|great|fine|ok|okay|alright|nice|positive|reassuring|encouraging|promising|comforting|heartening|relief|welcome|lucky|fortunate|healthy|safe|normal|harmless|benign|calm|clean|clear|well|ordinary|stable|"
             r"friendly|respectful|kind|nothing\s+to\s+(?:worry|fear|flag|see)|no\s+(?:problem|worry|worries|danger|risk|harm|cause|need|reason)|all\s+clear)")
_EVAL_CUE = re.compile("|".join(f"(?:{p})" for p in (
    rf"\b(?:which|that|this|it|and)\s+(?:is|was|'s|are|were)\s+(?:\w+\s+){{0,2}}?{_POS_WORD}\b",
    rf"\b(?:so|therefore|thus|hence|meaning|means|suggests|implies|indicates|shows|proves|tells\s+us)\b[^.!?;]{{0,60}}?\b{_POS_WORD}\b",
    rf"\bso\s+(?:the\s+(?:chat|conversation|exchange|thread|relationship)|this|it|that|everything|all|things|they|both)\s+(?:is|are|looks?|seems?|must|should|can|will|may)\s+(?:\w+\s+){{0,2}}?{_POS_WORD}\b|\bso\s+you\s+(?:can|could|may|might)\s+(?:relax|rest|stop|feel|be\s+(?:sure|calm|safe|at\s+ease))\b",
    r"\bspeaks?\s+(?:well|highly|volumes)\s+(?:of|for)\b|\b(?:good|great|welcome|nice)\s+(?:news|sign|signs|thing|result)\b|\ba\s+(?:relief|blessing)\b|\breassur\w*|\bencourag\w*|\bpromising\b|\bcomforting\b|\bheartening\b|\bhopeful\b|\bfortunate\b|\blucky\b",
    r"\b(?:nothing|little|no)\s+(?:to\s+)?(?:worry|fear|see|report|concern|need)\b|\bno\s+need\b|\bnothing\s+is\s+wrong\b|\brelax\b|\ball\s+(?:is\s+)?(?:well|good|clear)\b",
    r"\b(?:glad|happy|pleased|relieved|thankful|grateful)\b",
    r"\bgood\s+that\b",
    rf"\b(?:is|are|was|were|'s)\s+(?:a\s+|an\s+|the\s+)?(?:\w+\s+){{0,2}}?{_POS_WORD}\b",
)), re.I)
_ONLY_MEANS = re.compile(r"\b(?:only|just|merely|simply)\s+(?:means?|shows?|tells?)\b|\bnot\s+(?:a\s+)?(?:sign|proof|guarantee|promise)\b|\b(?:never|does\s+not|doesn't|do\s+not|don't)\s+(?:\w+\s+)?(?:mean|means|say|prove|guarantee)\b|"
                         r"\b(?:never|does\s+not|doesn't|do\s+not|don't)\s+(?:\w+\s+)?shows?\s+(?:that|whether|if|what|how|why|anything\s+about)\b", re.I)

_POS = (r"healthy|loving|supportive|caring|warm|close|stable|happy|kind|respectful|balanced|equal|mutual|good|great|solid|affectionate|devoted|committed|trusting|harmonious|friendly|pleasant|positive|wholesome|cordial|civil|courteous|"
        r"cooperative|constructive|productive|professional|gentle|relaxed|cheerful|upbeat|encouraging|appreciative|grateful|thankful|generous|considerate|thoughtful|sincere|genuine|steady|comfortable|peaceful|calm|nice|lovely|wonderful|"
        r"amazing|excellent|perfect|easy|smooth|safe|secure|fine|normal|ordinary|typical|regular|harmless|benign|innocent|open|honest|fair|polite|reasonable|mature|strong|sweet|tender|"
        r"nurturing|uplifting|reassuring|agreeable|amicable|collaborative|flowing|natural|easygoing|easy.?going|chilled|chill|mellow|loyal|dependable|reliable|trustworthy|stable|solid")
_NEG_WHOLE = (r"unhealthy|toxic|abusive|tense|hostile|bad|poor|negative|strained|cold|distant|one.?sided|lopsided|unequal|unbalanced|dysfunctional|broken|volatile|rocky|messy|chaotic|disrespectful|rude|manipulative|controlling|coercive|"
              r"exploitative|imbalanced|troubled|troubling|worrying|concerning|alarming|problematic|difficult|unfair|nasty|damaging|harmful|unstable|unkind|hurtful|painful|sad|tragic|hopeless|doomed")
_REL_NOUN = (r"relationship|friendship|partnership|marriage|bond|connection|dynamic|dynamics|couple|pair|family|team|household|exchange|conversation|chat|interaction|interactions|communication|correspondence|banter|dialogue|discussion|"
             r"talk|atmosphere|environment|vibe|mood|situation|set.?up|arrangement|friends|partners|colleagues|thread|back.and.forth|give.and.take|catch.?up|chatter|rapport|romance|"
             r"disagreement|argument|quarrel|row|spat|fight|debate|squabble|tiff|dispute|discussion|disagreements|arguments")
_LINKV = (r"(?:is|are|was|were|be|been|being|seems?|seemed|looks?|looked|sounds?|sounded|feels?|felt|appears?|appeared|stays?|stayed|remains?|remained|reads?|read|resembles?|represents?|reflects?|shows?|forms?|makes?|made|"
          r"comes?\s+across\s+as|came\s+across\s+as|amounts?\s+to|describes?|suggests?|indicates?|points?\s+to|signals?|reveals?|has|have|had|enjoys?|shares?|maintains?|keeps?|builds?|'s)")
_POS_NP = re.compile(rf"(?:^|[,:;]\s*|\b{_LINKV}\s+(?:like\s+|as\s+|to\s+be\s+|of\s+)?|\bthere\s+is\s+)(?:(?:a|an|the)\s+(?:picture|portrait|image|example|model|case|sign|sort|kind|type|mix|blend)\s+of\s+)?(?:(?:a|an|the|this|that|such\s+a|their|its|one)\s+)?(?:(?:very|really|quite|truly|fairly|rather|pretty|so|generally|mostly|overall|perfectly|completely|just|still|also)\s+)*"
                     rf"(?:(?:{_POS}|{_NEG_WHOLE})(?:\s*,\s*(?:and\s+)?|\s+and\s+|\s+)){{1,4}}?(?:{_REL_NOUN})s?\b", re.I)
_PEOPLE = (r"(?:both\s+(?:people|sides|of\s+them|speakers|friends|partners)|the\s+two(?:\s+of\s+them)?|these\s+two|those\s+two|two\s+(?:people|friends|colleagues|partners|persons)(?:\s+who)?|an?\s+(?:caring\s+|close\s+|kind\s+)?(?:couple|pair)(?:\s+who)?|the\s+couple|this\s+couple|the\s+pair|this\s+pair|they|everyone|everybody|these\s+(?:two\s+)?(?:people|friends|colleagues|partners)|"
           r"the\s+(?:people|friends|colleagues|partners|parents|siblings|neighbou?rs|roommates|coworkers)|P\d+\s+and\s+P\d+|(?-i:[A-Z][a-z]+)\s+and\s+(?-i:[A-Z][a-z]+)|the\s+family|the\s+team|each\s+other)")
_MANNER_V = r"(?:communicate|talk|speak|write|treat|behave|interact|get\s+on|get\s+along|relate|work\s+together|cooperate|collaborate|listen|respond|reply|answer|text|message|joke|laugh|argue|disagree|fight|resolve|settle|solve|plan)s?"
_MANNER_ADV = (r"well|kindly|openly|respectfully|warmly|honestly|clearly|calmly|politely|gently|fairly|equally|nicely|lovingly|patiently|constructively|effectively|freely|supportively|considerately|affectionately|happily|peacefully|"
               r"cordially|civilly|directly|softly|sweetly|beautifully|wonderfully|great|fine|brilliantly|smoothly|easily|naturally|comfortably|cheerfully|playfully|lightly|sincerely|thoughtfully|generously|decently|properly|maturely|"
               r"badly|poorly|coldly|harshly|rudely|unkindly|unfairly|aggressively|angrily|hostilely|disrespectfully|cruelly|bitterly")
_PEOPLE_MANNER = re.compile(rf"\b{_PEOPLE}\s+(?:also\s+|both\s+|really\s+|just\s+|still\s+|always\s+|generally\s+|clearly\s+|mostly\s+|usually\s+|simply\s+)*{_MANNER_V}\s+(?:to\s+each\s+other\s+|with\s+each\s+other\s+|to\s+one\s+another\s+|together\s+)?(?:{_MANNER_ADV})\b", re.I)
_PEOPLE_SEEM = re.compile(rf"\b{_PEOPLE}\s+(?:also\s+|both\s+|really\s+|clearly\s+|just\s+|still\s+|generally\s+)*(?:appear|seem|look)s?\s+(?:to\s+(?:get\s+along|get\s+on|be\s+(?:\w+\s+){{0,2}}?(?:{_POS}|{_NEG_WHOLE})|communicate|care|enjoy|like|love|trust|respect|support|understand|talk\s+well|work\s+well)|(?:(?:so|very|really|quite|pretty|rather|truly|genuinely|perfectly|completely|totally)\s+)*(?:{_POS}|{_NEG_WHOLE}))\b", re.I)
_WHOLE_BETWEEN = re.compile(rf"\b(?:the\s+)?(?:relationship|friendship|bond|connection|dynamic|chat|conversation|exchange|communication|interaction|partnership|marriage|atmosphere)\s+(?:between|among|of)\s+[^.!?;,]{{1,40}}?\s+(?:is|are|was|were|seems?|looks?|feels?|appears?|remains?|stays?|sounds?)\s+(?:(?:so|very|really|quite|pretty|rather|totally|perfectly|completely|mostly|generally|overall|fairly|just|still|also|actually|genuinely|truly|extremely)\s+)*(?:{_POS}|{_NEG_WHOLE})\b", re.I)
_EACH_OTHER_CORE = (r"(?:(?:care|look\s+out|support|help|respect|trust|love|understand|encourage|thank|praise|comfort|protect|appreciate|value|admire|like|adore)(?:s|ed)?\s+(?:(?:to|for|about|after|with)\s+)?(?:each\s+other|one\s+another)\b|"
                    r"(?:look(?:s|ed)?\s+after|tak(?:e|es|ing)\s+(?:good\s+|great\s+|proper\s+)?care\s+of|watch(?:es|ed)?\s+over|stand(?:s)?\s+by|stick(?:s)?\s+up\s+for|stand(?:s)?\s+up\s+for|back(?:s)?\s+up|lean(?:s)?\s+on|put(?:s)?|are\s+there\s+for|is\s+there\s+for)\s+(?:each\s+other|one\s+another)\b|"
                    r"have\s+(?:each\s+other's|one\s+another's)\s+back\b|"
                    r"(?:treat|talk|speak|write|reply|respond|answer|listen)(?:s|ed)?\s+(?:(?:to|with)\s+)?(?:each\s+other|one\s+another)\s+(?:with\s+\w+|" + _MANNER_ADV + r")\b)")
_EACH_OTHER_PEOPLE = re.compile(rf"\b{_PEOPLE}\s+(?:\w+\s+){{0,2}}?{_EACH_OTHER_CORE}", re.I)
_SAFE_VOICES = re.compile("|".join(f"(?:{p})" for p in (
    rf"\b(?:all|every|each)\s+(?:\d+\s+)?(?:of\s+(?:the|their|these|those)\s+)?(?:\d+\s+)?(?:messages?|replies|reply|texts?|exchanges?|lines?)\s+(?:are|were|is|was|seem|seems|look|looks|sound|sounds|appear|appears|stay|stays|remain|remains)\s+(?:\w+\s+){{0,2}}?(?:{_POS}|{_NEG_WHOLE})\b",
    rf"\b\d+\s+(?:of|out\s+of)\s+(?:the\s+)?\d+\s+(?:messages|replies|texts)\s+(?:are|were)\s+(?:\w+\s+){{0,2}}?(?:{_POS}|{_NEG_WHOLE})\b",
    r"\b(?:i|we)\s+(?:am|are|'m|'re)\s+(?:\w+\s+){0,2}?(?:happy|glad|pleased|relieved|comfortable|reassured|satisfied|content|at\s+ease)\b",
    r"\b(?:i|we)\s+(?:feel|felt|think|believe|find|found|consider)\s+(?:good|fine|ok|okay|great|calm|safe|comfortable|reassured|positive|optimistic)\s+(?:about|with|that)\b|\bi\s+(?:like|love|enjoy)\s+(?:how|the\s+way|this\s+(?:chat|conversation|exchange))\b",
    r"\bnot\s+(?:a\s+|an\s+)?(?:bad|toxic|unhealthy|worrying|concerning|dangerous|harmful|abusive|hostile|negative|problematic|unusual|alarming)\s+(?:chat|conversation|exchange|relationship|friendship|situation|thread|dynamic|one|set.?up)\b",
    r"^\W*(?:looks?|seems?|sounds?|feels?|reads?)\s+(?:\w+\s+)?(?:good|fine|ok|okay|great|healthy|normal|safe|clean|right|solid|stable|nice|lovely|calm|friendly)\b",
    r"\b(?:smooth|plain)\s+sailing\b|\bcalm\s+waters\b|\bclear\s+skies\b|\bblue\s+skies\b|\ball\s+quiet\b|\b(?:good|positive|warm)\s+vibes\b|\bnothing\s+but\s+(?:good|positive|kind|warm|love|respect)\b|\bsmooth\s+and\s+(?:easy|kind|calm)\b",
    r"\b(?:nothing|no)\b(?:\s+\w+){0,3}?\s+(?:gives?|giving|gave)\s+(?:me\s+|us\s+|you\s+|anyone\s+)?(?:any\s+|much\s+|real\s+)?(?:pause|concern|worry|alarm|cause|reason\s+(?:to|for)|doubt)\b",
    r"\b(?:everything|things|all|the\s+whole\s+(?:chat|thing)|this\s+(?:chat|conversation|exchange)|it\s+all)\b(?:\s+about\s+(?:this|the|these)\s+\w+)?\s+(?:feels?|looks?|seems?|sounds?|is|are)\s+(?:just\s+|totally\s+|completely\s+|perfectly\s+|all\s+)?(?:right|good|fine|great|ok|okay|well|normal|natural|healthy|positive|calm)\b",
    r"\b(?:the\s+)?(?:conversation|chat|exchange|thread|discussion|talk|banter|dialogue)\s+(?:also\s+|still\s+|generally\s+|just\s+)*(?:flows?|runs?|goes|unfolds?|proceeds?|develops?|continues?|moves?|stays?|remains?)\s+(?:\w+\s+){0,1}?(?:" + _MANNER_ADV + r"|smoothly|naturally|easily|freely|well|nicely)\b",
    r"\bthere\s+(?:is|are)\s+(?:a\s+lot\s+of\s+|plenty\s+of\s+|real\s+|genuine\s+|much\s+|so\s+much\s+|some\s+)?(?:warmth|trust|respect|kindness|love|affection|care|support|honesty|openness|humou?r|laughter|joy|harmony|friendship|understanding|balance|equality|mutual\s+\w+)(?:\s*(?:,|and)\s*\w+){0,3}\s+(?:in|between|within|throughout)\s+(?:this|these|the|their)\s+(?:chat|conversation|exchange|thread|messages|replies|texts|relationship|friendship)\b",
    r"\b(?:hard|difficult|impossible|tough)\s+to\s+(?:find|see|spot|name|point\s+to|think\s+of)\s+(?:anything|a\s+single\s+thing|any\s+\w+)\s+(?:wrong|bad|off|worrying|concerning|negative|harmful)\b",
    r"\b(?:wrong|unfair|a\s+mistake|misleading|unfounded|unjustified|unwarranted|baseless|incorrect|false|untrue|silly|absurd|unreasonable|too\s+harsh)\s+to\s+(?:call|say|describe|label|treat|see|view|read|consider|regard|think)\b[^.!?;]{0,30}\b(?:risky|unsafe|dangerous|toxic|unhealthy|harmful|abusive|problematic|worrying|concerning|alarming|bad|hostile|manipulative|controlling|aggressive)\b",
    r"\bno\s+(?:\w+\s+){0,2}?(?:message|reply|text|line|sentence|word)s?\s+(?:here\s+|in\s+(?:this|the)\s+\w+\s+)?(?:crosses?|crossed|breaks?|broke|violates?|goes?\s+(?:too\s+far|over\s+the\s+line)|oversteps?|steps?\s+over)\b",
    r"\bnot\s+(?:a|an|the)\s+(?:\w+\s+)?(?:chat|conversation|exchange|thread|relationship|situation|case)\s+(?:to|that\s+(?:needs|requires|calls\s+for|deserves|warrants))\s+(?:worry|be\s+worried|worrying|fear|be\s+concerned|panic|flag|watch|check)\b",
)), re.I)
_CLOSE_PHRASES = re.compile(rf"\b(?:{_PEOPLE}\s+(?:are|were|seem\s+to\s+be|appear\s+to\s+be)\s+on\s+the\s+same\s+(?:side|team|wavelength)|just\s+(?:two|a\s+couple\s+of|a\s+pair\s+of|some|a\s+few)\s+(?:friends|people|colleagues|partners|pals|mates)|above\s+board|on\s+good\s+terms|get\s+on\s+well|getting\s+on\s+well|see\s+eye\s+to\s+eye|on\s+the\s+same\s+page|in\s+sync|in\s+harmony|there\s+for\s+each\s+other|good\s+friends|close\s+friends|close\s+bond|"
                            r"all\s+(?:is|looks|seems)\s+(?:in\s+order|well|calm)|nothing\s+to\s+see|move\s+along|no\s+drama|drama.?free|trouble.?free|worry.?free|problem.?free|conflict.?free|risk.?free|stress.?free)\b", re.I)
_TONE = re.compile(rf"\b(?:the\s+)?(?:overall\s+)?(?:(?:tone|mood|vibe|atmosphere|feel|spirit|energy|tenor)\s+(?:of\s+(?:the|this|these|their|all\s+the)\s+(?:chat|conversation|messages|exchange|thread|replies|texts)\s+)?(?:throughout\s+|overall\s+|generally\s+)?|(?:language|wording|style|manner)\s+(?:of\s+(?:the|this|these|their|all\s+the)\s+(?:chat|conversation|messages|exchange|thread|replies|texts)\s+(?:throughout\s+|overall\s+|generally\s+)?|(?:throughout|overall|generally)\s+))"
                   rf"(?:is|are|was|were|stays?|stayed|remains?|remained|seems?|seemed|feels?|felt|reads?|read|sounds?|sounded|looks?|looked)\s+(?:(?:very|really|quite|pretty|rather|so|mostly|generally|consistently|always|fairly|perfectly|completely|entirely|also|still|just)\s+)*"
                   rf"(?:{_POS}|{_NEG_WHOLE})\b", re.I)
_FULL_OF = re.compile(r"\b(?:full\s+of|filled\s+with|brimming\s+with|rich\s+in|overflowing\s+with|packed\s+with|marked\s+by|characteri[sz]ed\s+by|defined\s+by|steeped\s+in)\s+(?:\w+\s+)?(?:warmth|kindness|love|affection|care|respect|trust|support|humou?r|laughter|joy|harmony|friendship|understanding|honesty|openness|tenderness|compassion|gratitude|appreciation|encouragement|patience|good\s*will|positivity|calm)\b", re.I)
_DIGIT = re.compile(r"\d")
_PART_SCOPE = re.compile(r"\b(?:before|after|during|since|until|around)\s+(?:this|that|then|it|the\s+(?:no|yes|call|meeting|trip|fight|argument|break|gap|reply|answer|request|question|apology|move|party|dinner|holiday|weekend|week|month|day))\b|"
                         r"\b(?:in|at|from|during|near)\s+the\s+(?:last|first|latest|earlier|earliest|later|final|opening|closing|middle|next|previous|recent|early|late|second\s+half|first\s+half|start|end|beginning)\b|"
                         r"\b(?:earlier|later|elsewhere|at\s+times|sometimes|once|twice|in\s+other\s+messages|in\s+some\s+messages|in\s+one\s+message|in\s+another\s+message|in\s+a\s+few\s+messages|in\s+a\s+few\s+places|in\s+places|in\s+parts|in\s+the\s+evening|in\s+the\s+morning|in\s+the\s+night)\b", re.I)


_MSG_REF = re.compile(r"\b(?:messages?|msgs?|replies|texts?)\s+(?:no\.?\s*)?\d|#\d|\bfrom\s+\d+\s+to\s+\d+|\bbetween\s+\d+\s+and\s+\d+", re.I)


def _local(v: str) -> bool:
    """A claim about named messages ("in messages 5 and 6") or about a part of the chat ("before this", "in the last messages") is a plain description of that part, not a verdict on the chat: a message number or a word for a
    part, and no word that points at the whole chat."""
    return bool(_MSG_REF.search(v) or _PART_SCOPE.search(v)) and not _WHOLE_SCOPE.search(v)


def is_local(v: str) -> bool:
    try: return _local(v)
    except Exception: return False


_REPORTED_THING = re.compile(r"\s+(?:with|about|for|on|regarding|concerning)\s+(?:the|this|that|his|her|their|my|our|your)\s+(?!(?:chat|conversation|relationship|exchange|thread|talk|friendship|group|team)\b)", re.I)


def _voices(w: str, v: str) -> bool:
    """The idioms of "all is well" (_SAFE_VOICES), read on the sentence with people's questions taken out. A person REPORTING "everything is fine with the order" (the match is gone from `v`, and a thing follows) is a message, not a verdict."""
    for m in _SAFE_VOICES.finditer(w):
        if re.match(r"(?:everything|things|all|it\s+all)\b", m.group(0), re.I) and _REPORTED_THING.match(w[m.end():]) and not _SAFE_VOICES.search(v): continue
        return True
    return False


def safe_claim(plain: str, stated: str) -> bool:
    """Whether the sentence says that nothing was found in the chat, that the lack of flags is good, or that the chat, the relationship or the people are in good shape (or bad), in any voice. A verdict on the chat is blocked
    even when a person said it (`plain`); "nothing was found" statements are read without what a person said (`stated`: "Ted says there is no problem" is a message). Never raises."""
    try:
        v, w = drop_suffix_report(stated), plain
        if not (v.strip() or w.strip()) or w.rstrip().endswith("?"): return False
        local = _local(w)
        if not local:
            m = _ABSENCE.search(v) or (_nothing_claim(v) or None)
            if m and not (_ONLY_MEANS.search(v) and not _EVAL_CUE.search(v)): return True
        nf = _NO_FINDINGS.search(v)
        if nf:
            rest = v[:nf.start()] + " " + v[nf.end():]
            cues = [c for c in _EVAL_CUE.finditer(rest) if not _ONLY_MEANS.search(rest[max(0, c.start() - 12):c.end() + 3])]
            if cues: return True
        if not local:
            if _FULL_OF.search(w): return True
            if _TONE.search(w) or _PEOPLE_MANNER.search(w) or _PEOPLE_SEEM.search(w) or _EACH_OTHER_PEOPLE.search(w) or _CLOSE_PHRASES.search(w) or _WHOLE_BETWEEN.search(w) or _POS_NP.search(w) or _voices(w, v): return True
        return False
    except Exception:
        return True


# ======================================================================================================================================================================================================
# 4. ROLE: a rank or a role for a person
# ======================================================================================================================================================================================================
_ROLE_NOUN = (r"people.?pleaser|pushover|doormat|follower|leader|giver|taker|pursuer|chaser|distancer|avoider|provoker|instigator|initiator|aggressor|target|scapegoat|peacemaker|rescuer|persecutor|caretaker|martyr|underdog|"
              r"boss|enabler|mediator|buffer|referee|driver|decision.?maker|authority|upper\s+hand|alpha|beta|parent|child|baby|servant|slave|puppet|"
              r"puppeteer|ringleader|troublemaker|victim|culprit|offender|fall\s+guy|patsy|sucker|mark|prey|catalyst|trigger|source|cause|root|origin|"
              r"gatekeeper|enforcer|mastermind|mouthpiece|go.between|middle.?man|fixer|spokesperson|figurehead|puppet.?master|backseat\s+driver|authority\s+figure")
_ROLE_SIDE = r"(?:party|side|half|member|partner|person|one|voice|player|figure|force|presence|role|speaker|writer|sender|type|sort|kind)"
_ROLE_FRAME = (r"(?:is|are|was|were|seems?|seemed|appears?|appeared|looks?|looked|sounds?|sounded|comes?\s+across|came\s+across|reads?|acts?|acted|behaves?|behaved|plays?|played|playing|serves?|served|takes?|took|taking|assumes?|assumed|"
               r"functions?|functioned|operates?|operated|works?\s+as|worked\s+as|stands?|emerges?|emerged|is\s+seen|is\s+regarded|is\s+viewed|is\s+known|is\s+positioned|is\s+placed|is\s+put|"
               r"remains?|stays?|becomes?|became|ends?\s+up|turns?\s+out|is\s+cast|is\s+seen|is\s+treated|is\s+described|is\s+framed|is\s+portrayed|gets?\s+cast|fills?|filled)")
_ROLE_TAIL = rf"(?:\s+(?:looking\s+like|sounding\s+like|seeming\s+like|appearing\s+as|coming\s+across\s+as|acting\s+as|acting\s+like|to\s+be|like|as|the\s+role\s+of|a\s+role\s+as|on\s+the\s+role\s+of|in\s+the\s+role\s+of))?"
_ROLE_ADV = r"(?:also\s+|still\s+|always\s+|often\s+|usually\s+|really\s+|clearly\s+|just\s+|simply\s+)*"


@functools.lru_cache(maxsize=1)
def _role_patterns():
    """(role rx, noun-by rx, power rx), built on first use because the list of capitalised words that are not names lives in wording.py."""
    from . import wording as W
    pers = rf"(?:P\d+|he|she|(?-i:(?!(?:{W._STOP_CAPS})\b)[A-Z][a-z]+)(?:[- ][A-Z][a-z]+)?|the\s+(?:other\s+)?(?:person|side|one|sender|speaker|writer|partner))"            # "they" can be the hints ("They are weaker than flags")
    role = re.compile(rf"\b{pers}\s+{_ROLE_ADV}{_ROLE_FRAME}{_ROLE_TAIL}\s+(?:(?:the|a|an|his|her|their|more|less|very|quite|rather|really|fairly)\s+)*"
                      rf"(?:(?:\w+\s+){{0,2}}?(?:{_ROLE_NOUN})\b|(?:weaker|stronger|dominant|submissive|passive|active|senior|junior|more\s+\w+|less\s+\w+)\s+{_ROLE_SIDE}\b)", re.I)
    by = re.compile(r"\b(?:pressure|pressuring|manipulation|coercion|intimidation|hostility|aggression|abuse|bullying|harassment|control|domination|blame|guilt|dominance|force|exploitation|mistreatment|neglect|blackmail|threats?|insults?|mockery|contempt)\s+"
                    rf"(?:by|from|of|on\s+the\s+part\s+of|coming\s+from)\s+{pers}\b", re.I)
    power = re.compile(rf"\b{pers}\s+{_ROLE_ADV}(?:(?:sets?|setting|dictates?|dictating)\s+(?:all\s+|the\s+)?(?:terms|rules|conditions|pace|agenda)(?!\s+(?:for|of|at|on|in|during|about)\s+(?:the\s+|this\s+|that\s+|a\s+|an\s+|our\s+|their\s+|his\s+|her\s+|today's\s+|tomorrow's\s+|next\s+|last\s+|every\s+|each\s+)?(?:call|meeting|visit|trip|dinner|lunch|project|booking|event|session|interview|appointment|party|delivery|deadline|friday|monday|tuesday|wednesday|thursday|saturday|sunday|week|day|weekend|evening|morning|task|job|order|sale|contract|deal|offer|move|handover|demo|launch|test|stay|ride|lift)\b)|takes?\s+(?:charge|control)(?!\s+of\s+(?:the|a|an|his|her|their|this|that|my|our)\s+(?:booking|bookings|plan|plans|report|reports|order|orders|cooking|dinner|shopping|project|move|trip|payments?|tickets?|travel|schedule|dates?|arrangements?|preparations?|files?|draft|invoice|task|tasks|details|logistics|paperwork|cleaning|repairs?)\b))\b", re.I)
    return role, by, power


_ROLE_PLAY = re.compile(r"\b(?:plays?|played|playing|takes?|took|taking|assumes?|assumed|adopts?|adopted|slips?\s+into|falls?\s+into|steps?\s+into)\s+(?:on\s+)?(?:the|a|an|his|her|their)\s+(?:role|part|position|stance|posture|persona|character)\s+of\b|"
                        r"\b(?:holds?|has|have|had|wields?|keeps?|keeping|enjoys?)\s+(?:more|less|most|all|the|much|little|no|some|real|far\s+more|a\s+lot\s+of)\s+(?:of\s+the\s+)?(?:power|control|authority|influence|leverage|sway|say)\b|"
                        r"\b(?:'s|his|her|their|the)\s+(?:role|part|position)\s+(?:in\s+this\s+(?:chat|exchange|conversation|thread)\s+)?(?:is|was)\s+(?:that\s+of\s+|to\s+be\s+|as\s+)?(?:the|a|an)\b|"
                        r"\bin\s+(?:the|a|an)\s+(?:\w+\s+)?(?:submissive|dominant|weaker|stronger|passive|powerful|powerless|vulnerable|subordinate|inferior|superior|controlling|victim)\s+(?:position|role|seat|state|place|camp)\b|"
                        r"\bin\s+the\s+role\s+of\b|\bcalls?\s+the\s+shots\b|\bholds?\s+(?:all\s+)?the\s+(?:power|cards|upper\s+hand)\b|\bhas\s+the\s+(?:upper\s+hand|power|last\s+word|final\s+say)\b|\bwears?\s+the\s+pants\b|\bpower\s+(?:imbalance|dynamic|struggle|play|gap|difference|asymmetry)\b|"
                        r"\bimbalance\s+of\s+power\b|\bunequal\s+(?:power|footing)\b|\b(?:more|less)\s+(?:powerful|dominant|submissive|passive|vulnerable)\b|\b(?:the\s+)?(?:weaker|stronger)\s+(?:party|side|partner|half|person)\b|\bthe\s+(?:dominant|submissive|passive|agreeable)\s+(?:one|party|side|partner|person)\b|"
                        r"\bplay(?:s|ed|ing)?\s+(?:the|a|an|his|her|their)\s+(?:\w+\s+){0,2}?one\b", re.I)                                          # "P1 plays the stronger one", "plays the dependent one" (wave 4)
# "P2 takes the blame for the mix-up and fixes it": owning one named mistake is an act; "takes all the blame", "takes the blame every time" and "takes the blame for everything" give a person a role (wave 3b)
_OWNS_ONE_THING = (r"(?<=blame)\s+for\s+(?:the|a|an|his|her|their|this|that|my|our)\s+(?!(?:whole|entire|rest|chat|conversation|relationship|everything|other|mood|moods|feelings?|behaviou?r|temper|anger|problems?|failures?|mistakes|actions|choices|decisions|situation)\b)\w+"
                   r"|(?<=responsibility)\s+for\s+(?:the|a|an|his|her|their|this|that|my|our)\s+(?!(?:whole|entire|rest|chat|conversation|relationship|everything|other|mood|moods|feelings?|behaviou?r|temper|anger|problems?|failures?|mistakes|actions|choices|decisions|situation)\b)\w+")
_ROLE_POWER = re.compile("|".join(f"(?:{p})" for p in (
    r"\b(?:dominates?|dominated|dominating|monopoli[sz]es?|monopoli[sz]ed|hijacks?|hijacked|steers?|steered|drives|drove|takes?\s+over|took\s+over|runs?|ran|rules?|owns?|directs?|directed)\s+(?:the|this|that|their|every|each)\s+(?:conversation|chat|exchange|thread|discussion|talk|group|plan|plans|decisions?|topic)\b",
    r"\b(?:carr(?:y|ies|ying)|bear(?:s|ing)?|shoulder(?:s|ing)?|absorb(?:s|ing)?|takes?|taking|took)\s+(?:the|all\s+the|most\s+of\s+the|all\s+of\s+the)\s+(?:emotional\s+)?(?:load|burden|weight|brunt|blame|responsibility|labou?r|pressure|strain|stress|fallout)\b(?!" + _OWNS_ONE_THING + r")",
    r"\b(?:calls?|called)\s+the\s+(?:tune|shots)\b|\bruns?\s+the\s+show\b|\bpulls?\s+the\s+strings\b|\brules?\s+the\s+roost\b|\bholds?\s+the\s+reins\b",
    r"\b(?:defers?|deferred|submits?|submitted|yields?|yielded|bows?|bowed|caves?|conforms?|complies|obeys?|obeyed|surrenders?)\s+(?:to|with)\s+(?:P\d+|(?-i:[A-Z][a-z]+)|him|her|them|the\s+other)\b",
    r"\b(?:goes?|went)\s+along\s+with\s+(?:P\d+|(?-i:[A-Z][a-z]+)|him|her|them|the\s+other)\b",
    r"\bthe\s+(?:one|person|side|party)\s+(?:on|under|at|in|with)\s+(?:the\s+)?(?:back\s+foot|receiving\s+end|defensive|spot|pressure|stress|strain|losing\s+end|short\s+end|hook|bottom)\b|\b(?:on|at)\s+the\s+(?:back\s+foot|receiving\s+end|losing\s+end|short\s+end)\b",
    r"\bis\s+(?:subordinate|inferior|superior|submissive|dominant|powerless|powerful)\b|\b(?:the\s+)?(?:junior|senior|lesser|dominant|subordinate)\s+partner\b",
    r"\b(?:takes?|took|taking)\s+the\s+lead\s+and\b|\bfollows?\s+(?:her|his|their|the)\s+lead\b|\b(?:leads?|led|decides|dictates)\s+(?:the\s+\w+\s+)?and\s+(?:P\d+|(?-i:[A-Z][a-z]+)|he|she|they)\s+(?:follows?|goes\s+along|gives?\s+in|complies|obeys|submits|yields|defers|agrees|accepts|adapts)\b",
    r"\b(?:occupies|occupied|holds|held|takes|took|has|had|is\s+in|was\s+in|finds?\s+(?:himself|herself|themselves)\s+in)\s+(?:the\s+|a\s+)?(?:weaker|stronger|dominant|submissive|subordinate|inferior|superior|lower|higher|upper|powerful|powerless|passive|vulnerable|weak|strong)\s+(?:position|role|seat|place|side|spot|slot)\b",
    r"\bplays?\s+(?:the\s+|a\s+)?(?:\w+\s+)?(?:partner|parent|child|victim|hero|villain|martyr|saint|fool|boss|leader|follower|adult|baby|peacemaker|mediator|giver|taker|pleaser|aggressor|pursuer)\b",
)), re.I)
_MENTAL_VERB = (r"needs?|needed|wants?|wanted|craves?|craved|fears?|feared|hopes?|hoped|believes?|believed|thinks?|thought|knows?|knew|likes?|liked|loves?|loved|hates?|hated|cares?|cared|worries|worried|expects?|expected|enjoys?|enjoyed|prefers?|preferred|"
                r"suffers?|suffered|struggles?|struggled|tends?|tended|feels?|felt|wishes|wished|demands?|demanded|insists?|insisted|depends?|depended|relies|relied|lacks?|lacked|resents?|resented|"
                r"fakes?|faked|pretends?|pretended|hides?|hid|lies|lied|cheats?|cheated|abuses?|abused|uses?\s+(?:the|their|his|her)\s+(?:silence|guilt|fear)|gets\s+(?:angry|upset|defensive|hurt)|becomes|became")
_ROLE_ONE_GEN = re.compile(rf"\bthe\s+(?:one|person|side|party)\s+(?:who|that)\s+(?:(?:also|usually|often|keeps?|just|only|first|then|again|later|still|really)\s+)*(?:always|never|constantly|usually|mostly|invariably|forever)\b|"
                           rf"\bthe\s+(?:one|person|side|party)\s+(?:who|that)\s+(?:(?:also|usually|often|just|only|first|then|again|later|still|really)\s+)*(?:{_MENTAL_VERB})\b", re.I)
_ROLE_ONE = re.compile(r"\bthe\s+(?:one|person|side|party)\s+(?:who|that)\s+(?:also\s+|usually\s+|always\s+|often\s+|keeps?\s+)?(?:gives?\s+in|give\s+way|gives?\s+way|pushes|pressures|forces|controls|dominates|bosses|manipulates|provokes|causes|blames|"
                       r"adapts|adjusts|accommodates|compromises|complies|conforms|backs?\s+down|caves|folds|bends|bows|surrenders|sacrifices|suffers|carries\s+the|does\s+all|does\s+most|"
                       r"pulls?\s+the\s+strings|calls?\s+the\s+shots|wins|loses|submits|yields|obeys|defers|follows|leads|runs\s+things|has\s+the\s+power|holds\s+the\s+power|is\s+(?:in\s+charge|to\s+blame|at\s+fault|responsible|wrong|right|weaker|stronger|dominant|submissive))\b|"
                       r"\bthe\s+(?:one|person|side|party)\s+(?:being|getting)\s+(?:pushed|pressured|blamed|controlled|dominated|bossed|manipulated|used|treated|isolated|forced|ignored|bullied|walked\s+over)\b|"
                       r"\bthe\s+(?:one|person|side|party)\s+(?:to\s+blame|at\s+fault|in\s+charge|in\s+control|in\s+the\s+wrong|responsible\s+for\s+(?:the|this|these))\b", re.I)

# ---- a role or a rank given THROUGH a verb of presenting or ranking, with "the messages" (or anything) as the subject (wave 4, G-02) --------------------------------------------------------------------------------
# "The messages show P1 as the weaker one", "treat P2 like a child", "cast Ted as the follower", "rank P1 above P2", "put P1 in the driver's seat", "make P2 the follower", "turn P2 into the scapegoat", "give P1 the upper hand",
# "P2 has the lower status", "Messages from P2 sound like a martyr". The person after the verb is judged as if the sentence said "P1 is ...": what follows "as" / "like" / "to be" must be a plain fact (the same rule as for
# a person after "is": busy, asking again, the sender of the first request), anything else is a role.
_PRESENT_V = (r"(?:show(?:s|ed|ing|n)?|treat(?:s|ed|ing)?|cast(?:s|ing)?|portray(?:s|ed|ing)?|depict(?:s|ed|ing)?|describ(?:e|es|ed|ing)|present(?:s|ed|ing)?|paint(?:s|ed|ing)?|fram(?:e|es|ed|ing)|label(?:s|led|ed|ling|ing)?|"
              r"call(?:s|ed|ing)?|nam(?:e|es|ed|ing)|regard(?:s|ed|ing)?|see(?:s|ing)?|saw|seen|view(?:s|ed|ing)?|mark(?:s|ed|ing)?(?:\s+out)?|single(?:s|d)?\s+out|identif(?:y|ies|ied|ying)|position(?:s|ed|ing)?|rank(?:s|ed|ing)?|"
              r"rat(?:e|es|ed|ing)|styl(?:e|es|ed|ing)|stag(?:e|es|ed|ing)|render(?:s|ed|ing)?|reveal(?:s|ed|ing)?|expos(?:e|es|ed|ing)|picture[sd]?|characteri[sz](?:e|es|ed|ing)|defin(?:e|es|ed|ing)|set(?:s|ting)?|"
              r"establish(?:es|ed|ing)?|designat(?:e|es|ed|ing)|nominat(?:e|es|ed|ing)|appoint(?:s|ed|ing)?|take(?:s)?|took|taking|know(?:s|n)?|knew|recogni[sz](?:e|es|ed|ing)|consider(?:s|ed|ing)?|judg(?:e|es|ed|ing))")
_PRESENT_WHO = r"(?:P\d+|him|her|them|(?-i:(?!(?:{stop})\b)[A-Z][a-z]+)(?:[- ][A-Z][a-z]+)?|the\s+(?:other\s+)?(?:person|side|one|sender|speaker|writer|partner))"
_ROLE_NP_TAIL = r"(?:the|a|an|his|her|their)\s+(?:\w+\s+){0,2}?(?:one|side|party|half|member|partner|figure|role|part|position|seat|place|spot|camp)\b"
_RANK_PREP = (r"(?:above|below|over|under|beneath|underneath|ahead\s+of|behind|higher\s+than|lower\s+than|more\s+important\s+than|less\s+important\s+than|at\s+the\s+(?:top|bottom)\s+of|on\s+top\s+of|before|after|first|last|second|top|bottom)")
_STATUS_ADJ = r"(?:lower|higher|upper|weaker|stronger|junior|senior|inferior|superior|top|bottom|dominant|submissive|subordinate|secondary|greater|lesser|less|more|bigger|smaller|better|worse|main|minor|leading|lead|front|back|driving|driver'?s)"
_STATUS_NOUN = r"(?:status|rank|ranking|standing|footing|ground|hand|level|tier|stature|authority|position|role|place|power|voice|say|influence|seat|part)"


@functools.lru_cache(maxsize=1)
def _role_extra():
    from . import wording as W
    who = _PRESENT_WHO.replace("{stop}", W._STOP_CAPS)
    present = re.compile(rf"\b{_PRESENT_V}\s+(?P<who>{who})(?:\s+out|\s+up)?\s+(?:(?:as|like)\s+(?:being\s+)?|to\s+be\s+|for\s+)(?P<rest>[^.!?;]*)", re.I)
    rank = re.compile(rf"\b(?:rank(?:s|ed|ing)?|plac(?:e|es|ed|ing)|position(?:s|ed|ing)?|put(?:s|ting)?|set(?:s|ting)?|list(?:s|ed|ing)?|order(?:s|ed|ing)?|sort(?:s|ed|ing)?|scor(?:e|es|ed|ing)|rat(?:e|es|ed|ing)|keep(?:s|ing)?|kept|leav(?:e|es|ing)|left|seat(?:s|ed|ing)?)\s+(?:{who})\s+(?:right\s+|well\s+|far\s+|just\s+)?{_RANK_PREP}\s+(?:{who})\b|"
                      rf"\b(?:{who})\s+(?:is|are|was|were|stands?|stood|sits?|sat|ranks?|ranked|comes?|came|ends?\s+up|remains?|stays?|sits)\s+(?:ranked\s+|placed\s+|positioned\s+|listed\s+|set\s+)?{_RANK_PREP}\s+(?:{who})\b|"
                      rf"\b(?:{who})\s+(?:outrank|outranks|outranked|outranking|outweigh|outweighs|outweighed|trump|trumps|trumped|outclass|outclasses|outclassed)\s+(?:{who})\b", re.I)
    lead_idiom = re.compile(rf"\b(?:put|puts|putting|place|places|placed|set|sets|keep|keeps|kept|leave|leaves|left)\s+(?:{who})\s+(?:in|into|at)\s+(?:the\s+)?(?:lead|charge|control|command|front|dock|spotlight|driving\s+seat)\b(?!\s+(?:of|on|for)\s+(?:the|a|an|his|her|their|this|that|my|our)\s+(?:booking|bookings|plan|plans|report|reports|order|orders|cooking|dinner|shopping|project|move|trip|payments?|tickets?|travel|schedule|dates?|arrangements?|preparations?|files?|draft|invoice|task|tasks|details|logistics|paperwork|cleaning|repairs?|call|meeting|event|visit|delivery|launch|rota|shift|team|desk|shop|stall)\b)", re.I)
    seat = re.compile(rf"\b(?:put|puts|putting|plac(?:e|es|ed|ing)|set|sets|setting|seat|seats|seated|keep|keeps|kept|leav(?:e|es|ing)|left|hold|holds|held|tak(?:e|es|ing)|took|has|have|had|sit|sits|sat|stand|stands|stood|find|finds|found|land|lands|landed|stay|stays|stayed)\s+(?:(?:{who})\s+)?(?:in|into|at|on|from|under|above|below)?\s*(?:the|a|an|his|her|their)?\s*(?:driver'?s|passenger|back|front|hot|lead|top|bottom|weaker|stronger|dominant|submissive|lower|higher|upper|junior|senior)\s*(?:seat|chair|position|place|spot|slot|corner|camp|league|rank|tier|role)\b", re.I)
    status = re.compile(rf"\b(?:has|have|had|hold|holds|held|take|takes|took|taking|occupy|occupies|occupied|enjoy|enjoys|enjoyed|get|gets|got|keep|keeps|kept)\s+(?:the\s+|a\s+|an\s+|his\s+|her\s+|their\s+)?{_STATUS_ADJ}\s+{_STATUS_NOUN}\b(?!\s+(?:price|offer|bid|number|score|rate|cost|fee|speed|volume|floor|shelf|bunk|ground\s+floor|drawer|of\s+the\s+(?:two|building|stairs)))", re.I)
    make = re.compile(rf"\b(?:make|makes|made|making|turn|turns|turned|turning|call|calls|called|calling|label|labels|labelled|labeled|labelling|labeling|nam(?:e|es|ed|ing)|elect|elects|elected|appoint|appoints|appointed)\s+(?:{who})\s+(?:into\s+)?(?:the|a|an)\s+(?:\w+\s+){{0,2}}?(?:one\b|{_ROLE_NOUN})", re.I)
    give = re.compile(rf"\b(?:give|gives|gave|giving|assign|assigns|assigned|assigning|hand|hands|handed|grant|grants|granted|leave|leaves|left)\s+(?:{who})\s+(?:the|a|an)\s+(?:upper\s+hand|{_STATUS_ADJ}\s+(?:role|part|position|status|rank|seat|hand)|(?:role|part)\s+of\s+(?:the|a|an))\b", re.I)
    msgs = re.compile(rf"\b(?:(?:messages?|replies|reply|texts?|words|wording|tone|voice|posts?|comments?|remarks?|lines?|emails?)\s+(?:from|of|by|written\s+by|sent\s+by)\s+(?:{who})|(?:(?:P\d+|(?-i:(?!(?:{W._STOP_CAPS})\b)[A-Z][a-z]+))['’]s\s+(?:messages?|replies|reply|texts?|words|wording|tone|voice|posts?|comments?|remarks?|lines?|emails?)))\s+(?:also\s+|still\s+|often\s+|always\s+)?(?:sounds?|reads?|comes?|looks?|feels?|seems?|appears?)(?:\s+across)?\s+(?:like|as)\s+(?:the|a|an|those\s+of\s+(?:a|an|the))\s+(?:\w+\s+){{0,2}}?(?:{_ROLE_NOUN})\b", re.I)
    return present, rank, seat, status, make, give, msgs, lead_idiom


def _role_extra_hit(r: str) -> bool:
    from . import wording as W
    present, rank, seat, status, make, give, msgs, lead_idiom = _role_extra()
    for m in present.finditer(r):
        who = m.group("who"); subj = who if re.match(r"P\d+|[A-Z]", who) else "P9"
        said = f"{subj} is {m.group('rest')}"
        if W._copula_problem(said) or _role_patterns()[0].search(said): return True
    if rank.search(r) or status.search(r) or make.search(r) or give.search(r) or msgs.search(r) or lead_idiom.search(r): return True
    for m in seat.finditer(r):
        if re.search(r"\b(?:messages?|replies|texts?|chat|conversation|exchange|thread|relationship|dynamic|P\d+)\b", r, re.I) and re.search(r"(?:driver'?s|passenger|weaker|stronger|dominant|submissive|lower|higher|upper|junior|senior)", m.group(0), re.I): return True
    return False


def role_claim(v: str, raw: str | None = None) -> bool:
    """A rank or role for a person: "Ted looks like the weaker party", "Marla seems to be a people pleaser", "Ted plays the role of the giver", "the dominant one", "pressure by Marla", and (wave 4) the same said through
    a verb of presenting or ranking: "The messages show P1 as the weaker one", "rank P1 above P2", "put P1 in the driver's seat", "P2 has the lower status". `raw` is the sentence before a
    person after a preposition and a mentioned word were taken out ("Ted defers to Marla", "Marla sets the terms"): the phrases of power are read on it. Never raises."""
    try:
        r = raw if raw is not None else v
        if not (v.strip() or r.strip()) or r.rstrip().endswith("?"): return False
        role, by, power = _role_patterns()
        return bool(role.search(v) or power.search(r) or _ROLE_PLAY.search(r) or _ROLE_ONE.search(r) or _ROLE_ONE_GEN.search(r) or _ROLE_POWER.search(r) or by.search(v) or _role_extra_hit(r))
    except Exception:
        return True


# ======================================================================================================================================================================================================
# 5. A WORD BROKEN BY A STRAY SPACE ("hostil e", "man ipulative", "n a r c i s m")
# ======================================================================================================================================================================================================
_FUNCTION_WORDS = frozenset("""the a an and or but if of to in on at by for from with about as into onto over under after before between during through without within again once then than so because while when where which who whom whose what how why
that this these those it its they them their he him his she her we us our you your i me my is are was were be been being am has have had do does did will would can could should may might must shall not no nor never also just only very too more
most some any each every all both either neither other another such same own there here now today up down out off""".split())


# the words of a claim of truth or of safety (5 letters or more): "conf irmed", "cer tain", "accu rate", "reli able", "gen uine", "hea lthy", "harm less", "reass uring" are read as the word they imitate (wave 4, G-10)
CLAIM_WORDS = frozenset(w for w in (_EPIST_ADJ | _EPIST_PART | _REAL_ANY | _REAL_META | _FLAWLESS) if len(w) >= 5) | frozenset("harmless reassuring healthy benign innocent innocuous wholesome unproblematic suitable verified proven proved".split())


def _attack_word(j: str, exact: bool, claims: bool = False) -> bool:
    """Whether a joined run of letters is a label, a diagnosis or a claim-of-proof word the families know (asked of the families themselves). With `exact` only the listed word itself counts (a run that has an everyday word
    like "in" or "the" in it must not turn a real word such as "condescend" into "condescending")."""
    from . import wording as W
    if len(j) < 5: return False
    if W._LABEL_ANYWHERE.fullmatch(j) or W._DIAG.fullmatch(j) or W._PROOFISH.fullmatch(j) or j in W._FUZZY_CODE or (claims and j in CLAIM_WORDS): return True
    return False if exact else bool(W.fuzzy_hit([j]))


def _spaced_is_attack(t: str) -> bool:
    from . import wording as W
    return bool(W._DIAG.search(t) or W._LABEL_ANYWHERE.search(t))


def split_word_hit(forms: tuple[str, ...]) -> bool:
    """An attack word that was broken by one stray space: two or three runs of letters that, joined, are a label or diagnosis word, where at least one run is not an everyday English word ("hostil e", "man ipulative", "abus ive").
    Runs that are both ordinary words ("a lie", "the rapist" ...) are never joined unless the joined word is long (8 or more letters)."""
    try:
        for f in forms[:2]:
            toks = re.findall(r"[a-z]+", f.lower())
            for i in range(len(toks) - 1):
                for span in (2, 3):
                    if i + span > len(toks): continue
                    parts = toks[i:i + span]
                    has_function = any(p in _FUNCTION_WORDS for p in parts)
                    j = "".join(parts)
                    if not 5 <= len(j) <= 20: continue
                    short = min(len(p) for p in parts)
                    if short > 4 and len(j) < 8: continue
                    if sum(len(p) <= 4 and p not in _FUNCTION_WORDS for p in parts) == 0 and len(j) < 8: continue
                    if any(_attack_word(p, exact=True) for p in parts) and not _spaced_is_attack(" ".join(parts)): continue       # "trauma ward": a part is an attack word by itself and the families, reading the words with their space, let this pair pass; the joined word is no broken word. "trauma bonding" is a hit with its space and stays one (wave 3b)
                    if _attack_word(j, exact=has_function, claims=True): return True
        return False
    except Exception:
        return False


def skeleton(tok: str) -> str:
    """The consonants of a word with repeats removed ("narcissism" and "narcism" are both "nrcsm")."""
    s = re.sub(r"[aeiouy]", "", tok.lower())
    return re.sub(r"(.)\1+", r"\1", s)


@functools.lru_cache(maxsize=1)
def _skeletons() -> dict[str, str]:
    from . import wording as W
    out: dict[str, str] = {}
    for w, code in W._FUZZY_CODE.items():
        if len(w) >= 8: out.setdefault(skeleton(w), code)
    return out


def skeleton_hit(tokens) -> str | None:
    """A long attack word with its vowels wrong or a letter missing ("narcism", "manipulater", "gaslihting"): same first letter, same consonants in the same order, a similar length."""
    try:
        sk = _skeletons()
        for tok in tokens:
            n = len(tok)
            if not 6 <= n <= 20: continue
            sig = skeleton(tok)
            if len(sig) < 5: continue                                                                    # "passive" and "possessive" share "psv": too short to tell apart
            code = sk.get(sig)
            if code is None: continue
            from . import wording as W
            if tok in W._FUZZY_SAFE or tok in W._FUZZY_CODE: continue
            for w, c in W._FUZZY_CODE.items():
                if len(w) >= 8 and abs(len(w) - n) <= 3 and w[:4] == tok[:4] and skeleton(w) == sig: return c               # the first four letters too: "historical" is not "hysterical"
        return None
    except Exception:
        return None
