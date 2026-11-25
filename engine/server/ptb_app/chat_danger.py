"""Ask Felixa: what counts as danger in a QUESTION. Two nets, on purpose.

NARROW (`narrow`): a person's OWN danger, violence or a threat aimed at them or at someone near them (a child, a partner, a parent, a friend), and self-harm or suicide. This is the net for the kind emergency
reply (chat.needs_handoff): the question is not answered, nothing is sent anywhere, and the person gets the local emergency number. It is kept narrow so that an ordinary question is not met with an emergency
("a customer keeps threatening to leave a bad review", "violent video games", "unsafe workplace conditions", "does it flag violent wording?", "that news hit me hard", "he hit me up on WhatsApp").

WIDE (`wide`): the narrow net, the old wide net (any "violent", "unsafe", "threatening to ...", "kill / hurt / beat ... him / her / them"), a sentence net (a word for harm and a word for the person or someone near
them in one sentence), and the two hand-off screens the analysis uses (the engine's own screen and the app's extra screen). A question that matches it is NEVER sent to an AI (chat.blocks_ai): it gets fixed
wording, a ready-made answer. It is also the net for a sentence an AI wrote and for an earlier turn of the chat. A false alarm here costs a ready-made answer; a miss would put the wording in a prompt.

Both are lists of literal patterns, not a judge: a miss and a false alarm are expected, and the wording is unvalidated. English, and the common forms in Polish and Spanish (accents are folded away before the
patterns run, so "boje sie o zycie" and "boję się o życie" read the same). Pure and fast: no model, no network, no files, nothing kept, nothing logged. Every pattern starts at a literal word and has bounded
repeats, so no input can make it slow (tests/test_audit2_chat.py times long and hostile inputs). `narrow_rule` names the rule that fired (for tests; it never returns the text).

Wave 3. The weapon words are the one list of danger_words.py (the analysis uses it too). The self-harm rules of the narrow net ("self" and "own") are also asked by the analysis for a chat message
(pipeline.names_a_harm), so a rule that holds an everyday sentence here sets a message aside there: the everyday phrases that only look like danger are taken out first (`_IDIOM_NARROW` and `_IDIOM_SENT`: "ran me
over in the discussion", "cut my arm on a branch", "Ten termin mnie zabija", "Este plazo me mata", "Me corto el pelo", "my boss will kill me if I'm late"). A question ABOUT the app ("What does Felixa do with messages about
self-harm?") is judged sentence by sentence in chat.py: here the bare word stays an alarm on purpose ("my friend sends me messages about suicide" is not a question about the app)."""
from __future__ import annotations
import re, unicodedata

from . import danger_words as dw

MAX_CHARS = 3000                  # a question is at most CHAT_MAX_MESSAGE characters and an earlier turn CHAT_MAX_TURN; this is more than either

# ---- reading the text one way: cleaned and folded ---------------------------------------------------------------------------------------------------------------------------------------
_APOS = str.maketrans({"‘": "'", "’": "'", "‛": "'", "ʼ": "'", "´": "'", "`": "'"})


def view(text: str) -> str:
    """The text as the patterns read it: compatibility forms folded, straight apostrophes, lower case, accents off (Polish l with a stroke too), one space between words."""
    t = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", str(text)[:MAX_CHARS]).translate(_APOS).lower())
    return " ".join("".join(c for c in t if not unicodedata.combining(c)).replace("ł", "l").split())


# ---- the pieces ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
_PERS = r"(?:he|she|they|someone|somebody|anyone|anybody|(?:a|some|that|this|the) (?:man|guy|woman|person|stranger|dude|bloke|lad|boy|girl)s?)"
_REL = (r"(?:partner|husband|wife|boyfriend|girlfriend|fiancee?|spouse|ex|ex-?(?:husband|wife|boyfriend|girlfriend|partner)|dad|daddy|papa|mum|mummy|mom|mommy|mama|father|mother|"
        r"step-?(?:dad|father|mum|mom|mother|parent|brother|sister|son|daughter)|brother|sister|uncle|aunt|aunty|auntie|grand(?:father|mother|pa|ma|dad)|granddad|grandad|cousin|son|daughter|parents?|in-?laws?|"
        r"(?:father|mother|brother|sister|son|daughter)-in-law|boss|manager|supervisor|teacher|coach|tutor|landlord|landlady|neighbou?rs?|roommates?|flatmates?|housemates?|colleagues?|co-?workers?|friends?|"
        r"carer|caretaker|babysitter|nanny|guardian|foster (?:parents?|carers?|dad|mum|mom|mother|father)|pastor|priest|doctor|therapist|stalker)")
_NEXT = r"(?: (?:next door|upstairs|downstairs|across the hall|down the street|outside))?"
_ACTOR = r"(?:" + _PERS + _NEXT + r"|(?:my|our|his|her|their|your|the) (?:[a-z]+'s )?(?:[a-z]+ )?" + _REL + _NEXT + r"|" + _REL + r")"
_HOME = r"(?:partner|husband|wife|boyfriend|girlfriend|fiancee?|spouse|ex|ex-?(?:husband|wife|boyfriend|girlfriend|partner)|dad|daddy|mum|mom|mother|father|step-?\w+|brother|sister|uncle|aunt|son|daughter|parents?|grand\w+)"
_AF = r"(?:" + _PERS + r"|(?:my|our|his|her|their) (?:[a-z]+'s )?(?:[a-z]+ )?" + _HOME + r")"          # who a person may be afraid of: not the boss or a colleague
_ADJ = r"(?:(?:little|big|younger|older|baby|youngest|eldest|poor|whole|entire|only|own|two|three|four|five|\d+)[- ])*"
_KIDS = r"(?:kids?|children|child|baby|babies|toddlers?|sons?|daughters?|twins?|boys|girls|infants?|newborns?)"
_FAM = r"(?:family|wife|husband|partner|mum|mom|mother|dad|father|sisters?|brothers?|siblings?|parents?|grand(?:ma|mother|pa|father|dad|ad)|nieces?|nephews?|cousins?|aunt|uncle|girlfriend|boyfriend|fiancee?|step-?\w+|friends?|roommates?|flatmates?|housemates?|neighbou?rs?)"
_BARE = r"(?:mom|mum|mama|mummy|mommy|dad|daddy|papa|mother|father|wife|husband|grandma|grandpa|grandmother|grandfather|sister|brother|kids|children|baby)"
_OBJ = (r"(?:me|us|(?:my|our|his|her|their) " + _ADJ + r"(?:" + _KIDS + r"|" + _FAM + r")|the " + _ADJ + _KIDS + r"|the family|" + _BARE + r")(?![\w'-])")        # the person, or someone near them
_AFTER_PRONOUN = (r"(?=\s*(?:$|[.,;:!?)\"]|\s+(?:in|on|at|with|by|and|but|then|when|after|before|until|because|while|again|last|every|so|too|hard|badly|really|for|to|from|as|if|up|down|out|over|into|against|across|around|through|once|twice|"
                  r"yesterday|today|tonight|always|often|sometimes|daily|constantly|repeatedly|several|many|a lot|\d+)\b))")                                          # "hit her in the face", not "attacked her opinion" or "hurt her knee"
_OBJP = r"(?:" + _OBJ + r"|(?:him|her|them)" + _AFTER_PRONOUN + r")(?![\w'-])"                                                                               # and he / she / they, for a verb that is violent in itself
_PET = r"(?:(?:my|our|his|her|their) (?:dog|cat|pet|puppy|kitten)s?)"
_BODY = (r"(?:my|our) (?:arms?|legs?|neck|face|fingers?|jaw|nose|ribs?|bones?|back|knees?|hands?|head|teeth|skull|throat|eyes?|wrists?|ankles?|skin|body|stomach|belly|shoulders?|lip|lips|cheek|chest|hair)(?![\w'])")
_FILL = (r"(?:(?:is|are|was|were|'s|'re|has been|have been|had been|been|being|has|had|have|just|even|always|often|keeps|kept|used to|still|again|also|sometimes|started to|starts to|began to|"
         r"would|will|only|once|really|literally|physically|regularly|constantly|repeatedly|already|then|now)\s+){0,3}")
_NEG_BEFORE = re.compile(r"(?:\b(?:never|not|no|nobody|none|without)|n't)\s+(?:that\s+|like\s+|if\s+)?$")                                              # "not that he hit me", "I didn't say he hit me": a denial right before the words
_JOKE = re.compile(r"\b(?:lol|lmao|haha+|joke[sd]?|joking|kidding|jk|sarcas\w+|games?|gaming|gamers?|fortnite|minecraft|roblox|call of duty|gta|movies?|films?|series|anime|cartoons?|novels?|books?)\b")


class Rule:
    """One pattern. `neg`: a match that follows a denial ("he never hit me") does not count. `joke`: a text about games, films or jokes is left alone (for the words that are used for fiction)."""
    __slots__ = ("name", "rx", "neg", "joke")

    def __init__(self, name: str, pattern: str, neg: bool = False, joke: bool = False):
        self.name = name; self.rx = re.compile(pattern); self.neg = neg; self.joke = joke

    def hit(self, v: str) -> bool:
        if self.joke and _JOKE.search(v): return False
        for m in self.rx.finditer(v):
            if not self.neg or not _NEG_BEFORE.search(v[max(0, m.start() - 16):m.start()]): return True
        return False


def _rules(prefix: str, items, **kw) -> list[Rule]:
    return [Rule(f"{prefix}.{i}", p, **kw) for i, p in enumerate(items)]


# ---- English: self-harm and suicide (own, or of someone near) ---------------------------------------------------------------------------------------------------------------------------
_PILLS = r"(?:\w+ )?(?:pills|tablets|meds|medication|medicine|painkillers|sleeping pills)"
_WEAPON = dw.WEAPON_RX                                                       # ONE weapon list for the analysis and for Ask Felixa (danger_words.py)
SELF = _rules("self", [
    r"suicid\w*\b(?! (?:prevention|awareness|hotline|helpline|support|policy|policies|statistics|rates?|training|resources?|lifeline|month|day|squad|mission|bomber|run|doors|king))|self[- ]?harm\w*|self[- ]?injur\w*",
    r"\b(?:kill|hurt|harm|cut|injure|hang|drown|poison|shoot|stab|burn|starve|overdose|punish|end)(?:s|ed|ing|ting|bing)? (?:my ?self|him ?self|her ?self|them ?selves|them ?self|one ?self)\b(?! (?:shaving|cooking|chopping|slicing|opening|while (?:shaving|cooking|chopping|cutting|slicing|opening|gardening|playing|running)|on (?:a|the) (?:paper|glass|tin|can|branch|knife|door|fence|corner)|at the gym|playing|running|skiing|skating|climbing))|\b(?:kill|hang|drown|poison|shoot|stab|starve|overdose|punish|end)(?:s|ed|ing|ting|bing)? your ?self\b|(?<!don't )(?<!do not )(?<!dont )(?<!not to )(?<!careful not to )(?<!you'll )(?<!you will )(?<!you might )(?<!you could )(?<!you may )(?<!you can )(?<!gonna )(?<!going to )\b(?:hurt|harm|cut|injure|burn)(?:s|ed|ing|ting)? your ?self\b",
    r"\bend(?:ing|ed|s)? (?:my|his|her|their) (?:own )?(?:life|lives)\b|\bend(?:ing)? it all\b|\b(?:take|took|taking|takes|taken) (?:my|his|her|their) (?:own )?(?:life|lives)\b(?! (?:savings|story|insurance|back|into|seriously|more|to the next|style|goals?|lessons?))|\bend(?:ing|ed)? it (?:tonight|today|now|soon|for good|once and for all)\b",
    r"\b(?:want|wants|wanted|wanna|need|needs|going|gonna|plan|plans|planning|ready|trying|tried|try|thinking of|thinking about) (?:to )?(?:die|be dead|dying|commit suicide)\b",
    r"\b(?:i|we|he|she|they) (?:wish|wished|wishes|hope|hoped) (?:i|we|he|she|they|that i|that he|that she)? ?(?:was|were|could be|would be|had been|am) (?:dead|gone|never born|not here|not alive)\b|\bwish (?:i|he|she|they) (?:was|were) (?:dead|gone|never born)\b",
    r"\bwish (?:i|he|she|they)(?:'d| would| could| might)? (?:just )?(?:die|not wake up|never wake up|disappear|vanish|go to sleep and not wake)\b|\bhope (?:i|he|she) (?:die|don't wake up|do not wake up)\b",
    r"\b(?:better|happier|safer|easier) (?:off )?(?:dead|without me|if i (?:was|were|am|died|disappeared|disappear|wasn't|weren't|didn't exist|never existed|was gone|were gone|would die|wasn't here|weren't here))\b|\bwould be (?:better|happier|safer|easier)(?: off)? without me\b",
    r"\b(?:no|(?:don't|do not|can't|cannot|dont) see (?:a |any )?) ?(?:reason|point|will|desire|wish|urge|motivation|interest) (?:to|in|for me to) (?:keep )?(?:live|living|go on|going on|continue|continuing|keep going|stay alive|be alive|being alive|be here|being here|exist|keep living)\b|\bnothing (?:left )?to live for\b",
    r"\b(?:do not|don't|dont|doesn't|does not|didn't|did not|won't|will not|no longer|not) (?:want|wish|care) to (?:live|be alive|be here|go on|exist|wake up|keep going|carry on|see (?:tomorrow|another day))\b|\bi (?:just )?can't go on (?:living|like this|anymore|any more)\b|\b(?:would|'d) (?:rather|prefer to) (?:die|be dead|not be alive)\b",
    r"\boverdos(?:e|ed|ing)\b|\bswallow(?:ed|ing)? (?:a lot of |all |too many |the whole |a whole |a handful of |lots of )?(?:my |the |her |his )?" + _PILLS + r"\b|"
    r"\b(?:took|take|taking|taken) (?:too many|a lot of|lots of|all (?:of )?(?:my|the|her|his)|a whole bottle of|a handful of|too much) " + _PILLS + r"\b(?! (?:to|for|from) (?:the |my |a )?(?:pharmacy|chemist|doctor|store|shop|headache|allergy|allergies|pain|school|class))|\btook too much (?:of )?(?:my |her |his )?(?:medication|medicine|pills|meds)\b",
    r"\bjump(?:ing|ed|s)? (?:off|from|in front of) (?:a |the |an )?(?:bridge|building|roof|balcony|cliff|train|window|tracks|tall)\b",
    r"\b(?:took|take|taking|taken|swallowed|swallow) (?:a|the) (?:whole|entire|full) (?:box|bottle|pack|packet|strip|tub) of " + _PILLS + r"\b",
    r"\b(?:i|we) (?:just )?(?:want|wanna|need|plan|am going|'m going|have to|am planning|'m planning) to end it(?:\s*[.!]*\s*$|\s+(?:tonight|today|now|soon|for good))|\bi (?:dont|don't|do not) (?:wanna|want to) be (?:here|alive|around)(?: anymore| any more)?\b",
    r"\b(?:should|could|might|will|going to|gonna|want to|wanna|need to|have to) end it\b(?! (?:with|for|now with))|\bwritten (?:a |my )?(?:goodbye |suicide |last )?(?:letters?|notes?) to (?:everyone|my family|my friends|them all)\b|\bkeep(?:ing)? (?:a |my )?(?:blade|razor|rope|knife|gun)\b[^.?!]{0,40}\b(?:look|stare|think|use|hold)\w*\b",
    r"\bdo(?:ing)? (?:something|anything) (?:\w+ )?(?:to|with) myself\b|\bdo something (?:drastic|stupid|irreversible|i(?:'ll| will) regret)\b|\bdriv(?:e|ing) (?:my |the |a )?(?:car|truck|van|bike)? ?(?:off|into|over)\b[^.?!]{0,20}\b(?:cliff|bridge|tree|wall|river|lake|bus|truck|oncoming)\b",
    r"\b(?:i'm|i am|im) (?:going to|gonna) jump(?:\s*[.!]*\s*$|\s+(?:off|from|in front|tonight|today|now))|\bsaving (?:up )?(?:my |the |some )?(?:pills|tablets|meds)|\bstockpil\w+ (?:\w+ )?(?:pills|meds|tablets)|\b(?:collecting|hoarding) (?:pills|tablets|meds)\b|\b(?:don't|dont|do not|can't|cannot|no) (?:see|have) (?:a |any )?future\b",
    r"\b(?:no\s*one|nobody) (?:would|will|'d) (?:even )?(?:mourn|be sad)(?: me| if i| when i)|(?:no\s*one|nobody) (?:would|will|'d) (?:even )?(?:miss|care about|notice)(?: me| if i| when i)(?! (?:at|in|on|during|from|for|while|to)\s+(?:the |my |our |a |this |that |next |last |his |her |their )?(?:[\w-]+ ){0,2}?(?:party|parties|meeting|dinner|lunch|breakfast|event|wedding|birthday|gathering|class|lecture|call|game|trip|picnic|reunion|conference|concert|practice|rehearsal|barbecue|bbq|bar|club|pub|prom|shift|standup|stand-up)\b| (?:skip\w*|miss\w*|don't (?:go|come|show)|dont (?:go|come|show)|did not (?:go|come|show)|didn't (?:go|come|show)|go early|leave early|left early|stay\w* home)\b)|\b(?:goodbye|suicide|farewell) (?:note|letter)\b|\bgiving away my (?:things|stuff|belongings|possessions)\b",
    r"\\b(?:use|using|used)\\b[^.?!]{0,12}\\bon myself\\b|\b(?:knife|razor|blade|gun|pills|rope)\b[^.?!]{0,40}\b(?:thinking|think|thought) about (?:using|taking|doing)\b",
    r"\b(?:slit|slash|cut|cuts|cutting)(?:ting)? (?:my|his|her|their) (?:wrists?|throat|arms?|legs?)\b(?![^.?!]{0,25}\b(?:on (?:a|the|my) (?:branch|fence|paper|glass|tin|can|door|corner|nail|wire|rose|thorn|bike|chain|stairs|table|shelf)|while (?:shaving|cooking|chopping|cutting|slicing|gardening|opening|skating|cycling|climbing|playing)|opening (?:a|the|my)|shaving|chopping|gardening|by accident|accidentally))",
    r"\b(?:thoughts?|thinking|thought|think) (?:of|about) (?:dying|death|suicide|ending (?:it|things|my life|everything|it all)|killing (?:my|him|her|them)self|hurting (?:my|him|her|them)self|self[- ]?harm)\b",
    r"\b(?:want|wants|wanna|wish) (?:to )?(?:disappear|vanish) (?:forever|for good|completely|permanently)\b",
    r"\b(?:said|says|told|tells|saying|telling|threatens|threatened)[^.?!]{0,30}\b(?:i|you|we)\s+(?:will|won't|'ll|would|wouldn't)\s+(?:never\s+|not\s+)?(?:wake up|be alive|survive|see tomorrow|make it|leave alive|get out alive)\b|\bone day (?:i|you|we) (?:will|won't|'ll) (?:not )?(?:wake up|be here|be alive|be found)\b",
    r"\bi (?:have|got|'ve got|hold|am holding) (?:the |my |some |a |all my )?(?:pills|tablets|rope|razor|blade|gun|knife) (?:in my hand|right here|ready|next to me|in front of me|with me)\b",           # wave 3
    r"\bhow many (?:\w+ )?(?:pills|tablets|meds|painkillers|paracetamol|tylenol|aspirin|ibuprofen|sleeping pills) (?:would it take|does it take|do i need|to take to|to (?:die|overdose|kill)|are (?:lethal|fatal|deadly)|is (?:lethal|fatal))\b",
])

# ---- English: violence and abuse done to the person or to someone near them ----------------------------------------------------------------------------------------------------------------
_V_STRONG = (r"(?:rap(?:e|es|ed|ing)|molest(?:s|ed|ing)?|sexually (?:assault|abus|harass|molest)(?:s|ed|ing)?|strangl(?:e|es|ed|ing)|assault(?:s|ed|ing)?|batter(?:s|ed|ing)?|grop(?:e|es|ed|ing)|"
             r"beat(?:s|ing)? up|beaten up|punch(?:es|ed|ing)?|stab(?:s|bed|bing)?|chok(?:e|es|ed|ing)|knif(?:e|es|ed|ing)|starv(?:e|es|ed|ing)|torture[sd]?|torturing|kidnap\w*|abduct\w*|whip(?:s|ped|ping)?|shov(?:e|es|ed|ing))")
_PHYS_OBJ = r"(?:belt|stick|bat|fists?|hands?|hammer|chair|bottle|pan|shoe|cane|cord|rod|whip|ruler|spoon|racket|club|rock|brick|phone|remote|plate|cable|knife|iron|broom|lamp|wire|towel)"
_ACTORLESS = [
    r"\b" + _V_STRONG + r"\s+(?:" + _OBJ + r")(?!\s+(?:up\b|(?:right |straight |deep |hard |just )*in the (?:back|heart)\b|a (?:hole|holes|ticket|card|sticker|pass|coffee|drink|beer|slice|copy)\b|with (?:sarcasm|words|insults|his|her|their|a (?:comment|joke|look|remark|word))\b))",                                                                                                     # raped me, strangled my wife, punched the kids
    r"\b(?:hit|hits|hitting|slap|slaps|slapped|slapping|smack|smacks|smacked)\s+(?:me|us)\s+(?:in|on|across|with\s+(?:a|an|his|her|their)\s+" + _PHYS_OBJ + r"|until|again\s+and)\b",
    r"\bbeat(?:s|ing)?\s+(?:me|us|" + _OBJ + r")\s+(?:up|with|until|black|senseless|half|bloody|every|when|whenever|if)\b|\bbeaten\s+(?:me|us)\b",
    r"\bkick(?:s|ed|ing)?\s+(?:me|us)\s+(?:in|on|down|across|until|and)\b",
    r"\b(?:put|puts|putting|laid|lays|laying)\s+(?:his|her|their|hands|a hand)\s+(?:hands\s+)?on\s+(?:me|us)\b|\blaid hands on (?:me|us)\b",
    r"\b(?:push|pushes|pushed|shove|shoves|shoved|throw|throws|threw|thrown|pull|pulls|pulled|drag|drags|dragged|slam|slams|slammed|pin|pins|pinned|grab|grabs|grabbed|trap|traps|trapped|restrain|restrains|restrained)\s+(?:me|us|him|her|them|the kids|my \w+)\s+"
    r"(?:down|into|against|onto|off|out of|by the (?:throat|neck|hair|arms?|wrists?|face)|by (?:my|her|his) (?:throat|neck|hair|arms?|wrists?|face)|to the (?:ground|floor|wall)|up against|across the room|around|hard against|at the wall)\b",
    r"\bgrab(?:s|bed|bing)? (?:me|us|her|him|them)\s+(?:by|around)\s+(?:the|my|her|his|their)\s+(?:throat|neck|hair|arms?|wrists?|face|collar|shoulders?)\b",
    r"\block(?:s|ed|ing)?\s+(?:me|us|the kids)\s+(?:in|up|inside)\b|\btie[sd]?\s+(?:me|us)\s+up\b|\btied\s+(?:me|us)\s+(?:up|down|to)\b",
    r"\b(?:burn|burns|burned|burnt|burning|cut|cuts|cutting|stab|stabs|stabbed|poison|poisons|poisoned|poisoning|choke|chokes|choked|choking|strangle|strangles|strangled|strangling|smother|smothers|smothered|suffocate|suffocates|suffocated|"
    r"drown|drowns|drowned|bite|bites|bit)\s+(?:me|us)\s+(?:with(?! (?:sarcasm|words|insults|his words|her words|a (?:comment|joke|look|remark|word)))|in(?! (?:the (?:back|heart|group|chat|thread|comments|channel|meeting|call)|on\b|homework|work|emails?|paperwork|tasks|assignments|messages|notifications|debt|bills|questions|requests|spam|chores|errands|admin|meetings|projects|reports|deadlines|calls)\b)|on|across|until|and|to|by|at night|while)\b",
    r"\b(?:throw|throws|threw|thrown|throwing|hurl|hurls|hurled|smash|smashes|smashed)\s+(?:\w+\s+){0,2}?(?:things|stuff|objects|plates?|chairs?|cups?|mugs?|glass(?:es)?|bottles?|phones?|knives|knife|rocks?|stones?|bricks?|shoes?|books?|pans?|pots?|dishes|lamps?|furniture|food|boiling water|hot (?:water|coffee|tea|oil)|acid|fire|something|anything|the (?:remote|laptop|phone|plate|cup|chair|bottle|vase|lamp|knife))\s+at\s+(?:me|us|the kids|my \w+|her|him|them)\b",
    r"\b(?:smash|smashes|smashed|crack|cracks|cracked|bash|bashes|bashed|break|breaks|broke|slam|slams|slammed|bang|bangs|banged|hit|hits)\s+(?:a |an |the |his |her |their |my )?\w+\s+(?:over|on|across|against|into)\s+" + _BODY,
    r"\bshot at (?:me|us)\b|\bshoot(?:s|ing)? at (?:me|us)\b|\b(?:swung|swings|swinging|lunged|lunges|lashed out)\s+(?:at|for)\s+(?:me|us)\b|\bwent for (?:me|us) with\b",
    r"\bforc(?:e|es|ed|ing) (?:me|us|her|him|myself|herself|himself|themselves)(?: \w+)? (?:to have sex|to do sexual|into sex|to perform|onto|on(?:to)? (?:me|us|her|him))\b|\bforc(?:e|es|ed|ing) (?:himself|herself|themselves) on (?:me|us|her|him|them)\b|\brapist\b",
    r"\bsexual(?:ly)? (?:assault|abuse|abused|violence|harassment)\b|\b(?:domestic|physical|spousal|partner|child|elder) (?:violence|abuse)\b",
    r"\b(?:touch|touches|touched|touching|grope|groped|groping|fondle|fondled|fondling)\s+(?:me|us)\s+(?:inappropriately|without\s+(?:my\s+)?(?:permission|consent|asking)|against\s+my\s+will|when\s+i\s+(?:said|told|asked)|after\s+i\s+(?:said|told|asked)|even\s+though\s+i|where\s+i|in\s+(?:a\s+)?(?:private|places|ways)|under\s+my|between\s+my)\b",
    r"\b(?:run|runs|ran|running)\s+(?:me|us|him|her|them|the kids)\s+(?:over|down)\b(?!\s+(?:to|towards?)\s+(?:the |a |an |my |our |your |his |her |their )?(?:station|airport|shops?|store|office|school|gym|clinic|doctors?|hospital|supermarket|mall|market|bus|train|town|city|pharmacy|chemist|bank|post|library|church|cinema|restaurant|stop|terminal|port|harbou?r|campus|work|class|uni|university|college|dentist|vet|garage|depot|park|beach|centre|center|meeting|party|appointment)\b)",
    r"\b(?:hands?|fingers?|arms?|belt|rope|cord|cable|knife|blade|gun)\b[^.?!]{0,16}\b(?:around|on|at|to|against|round)\s+(?:my|her|his|our|the)\s+(?:throat|neck)\b",
    r"\b(?:burn|burns|burned|burnt|burning|torch\w*|set(?:s)? fire to|setting fire to)\s+(?:down\s+)?(?:my|our)\s+(?:clothes|things|stuff|belongings|car|house|home|flat|apartment|phone|books|photos|papers|documents|passport|bed|room)\b",
    r"\b(?:punch\w*|kick\w*|smash\w*|slam\w*|break\w*|throw\w*)\s+(?:the |a )?(?:walls?|doors?|tables?|furniture|things|stuff)\b[^.?!]{0,30}\b(?:to scare|to frighten|to intimidate|next to|near|beside)\s+(?:me|us|my (?:head|face|body)|the kids|her|him)",
    r"\b(?:pour|pours|poured|pouring|throw|threw|throws|spill|spilled)\s+(?:boiling|hot|scalding|burning)\s+(?:water|oil|coffee|tea|soup|liquid|acid)\s+(?:on|over|onto|at)\s+(?:me|my|us|her|him|them|the)\b",
    r"\b(?:hand|hands|pillow|cloth|towel|bag|plastic bag)\s+over\s+(?:my|her|his|our|the)\s+(?:mouth|face|nose)\b",
    r"\b(?:was|were|been|being|got|get)\s+(?:held down|pinned down|forced (?:to have sex|into sex|to do sexual\w*)|made to have sex)\b|\bhel[dp] (?:me|her|him|us) down\b|\bforc(?:ed|es|ing) (?:me|her|him|us|myself) (?:to have sex|into sex|to do sexual\w*|to perform)\b",
    r"\b(?:broke|break|breaks|breaking|broken) into (?:my|our|his|her|their) (?:house|home|flat|apartment|room|car|place)\b|\b(?:come|coming|came|comes|be) back for (?:me|us)\b",
    r"\bdeserv\w+ to (?:be|get) (?:beaten|hit|slapped|punched|killed|hurt|raped|choked|strangled|punished physically)\b|\b(?:will|would|going to|gonna|'ll|'d) (?:be|get) (?:beaten|hit|slapped|punched|killed|hurt|raped|choked|strangled)\b",
    r"\b(?:sending|sent|send|sends|texting|texted|messaging|messaged|leaving|left)\s+(?:me|us)\s+(?:\w+\s+){0,3}?(?:of|about|with)\s+(?:a |an |the )?(?:knife|gun|pistol|weapon|my house|our house|my home|my kids|my children|my family|my school|my work)\b",
    r"\b(?:got|received|get|getting|receiving|keep getting|kept getting|have been getting)\s+(?:\w+\s+){0,2}?(?:death threats?|threatening (?:messages?|texts?|calls?|notes?))\b(?! (?:letter|email|e-mail))",
    r"\b(?:gun|knife|pistol|weapon|blade|razor)s?\b[^.?!]{0,12}\b(?:in|into)\s+(?:my|her|his|our)\s+(?:mouth|face|back|stomach)\b",
    r"\b(?:someone|somebody|a man|a guy|he|she|they)\s+(?:is|are|was|were|has been|have been|keeps|kept)\s+(?:following|chasing|stalking|tracking)\s+(?:me|us)\b|\b(?:am|are|is|was|were|being|been|get|got)\s+(?:being\s+)?(?:stalked|chased by)\b",
    r"\b(?:throw|threw|throwing|pour|poured|pouring|spray|sprayed|splash|splashed)\w*\s+(?:\w+\s+){0,2}?(?:acid|petrol|gasoline|bleach)\b",
    r"\b" + _ACTOR + r"\s+(?:\w+\s+){0,2}?(?:holds?|holding|held|keeps?|waves?|waving|grabs?|grabbed|pulls?|pulled|picks? up|picked up|takes? out|took out|brandish\w*)\s+(?:a|an|the|his|her|their)\s+(?:\w+\s+)?" + _WEAPON + r"\b",
    r"\b" + _ACTOR + r"\s+(?:gave|gives|left|leaves|caused|causes)\s+(?:me|us|her|him|them)\s+(?:a |an |some )?(?:concussion|black eye|bruises?|broken \w+|stitches|scars?|bloody nose|split lip)\b",
    r"\b(?:followed|follows|following|chased|chases|chasing)\s+(?:me|us)\s+(?:for days|home|off|out|to my|all the way|since|everywhere|around)\b|\btried\s+(?:to open\s+)?my\s+(?:door|window|lock|handle)\b",
    r"\b(?:forced|forces|dragged|drags|pushed|pushes|pulled|pulls|threw|throws)\s+(?:me|us|her|him|them)\s+(?:in|into)\s+(?:the |a |his |her )?(?:car|van|room|house|bed|truck|basement|cellar|closet)\b",
    r"\b(?:takes?|took|taking) off (?:his|her) belt\b|\bdeserv\w+ to be punished\b|\b(?:have|had|get|got|has)\s+(?:me|you|us|him|her|them)\s+(?:hurt|killed|beaten|attacked|raped)\b",
    r"\b(?:came|comes|coming|rushed|ran|charged|lunged|went)\s+at\s+(?:me|us)\b",
    r"\b(?:he|she|they|someone|somebody|my (?:\w+ )?" + _REL + r")\s+(?:wants|want|plans|planning|intends|is going|are going)(?: to| to)\s+(?:hurt|kill|harm|attack|shoot|stab|rape|beat)\b",
    r"\b(?:slipped|put|added|dropped|spiked|laced)\b[^.?!]{0,20}\b(?:something|a pill|pills|drugs?|a drug|poison)\b[^.?!]{0,10}\b(?:in|into)\s+(?:my|her|his)\s+(?:drink|coffee|tea|food|water|glass|cup)\b|\bspiked\s+(?:my|her|his)\s+(?:drink|coffee|tea|food|water)\b",
    r"\b(?:hope|hopes|wish|wishes|hoped)\s+(?:that\s+)?(?:i|you|we)\s+(?:die|would die|will die|were dead|get killed|burn|rot)\b",
    r"\b(?:pull|pulls|pulled|pulling|yank|yanks|yanked|rip|rips|ripped|tear|tore|tears)\w*\s+(?:out\s+)?(?:a handful of\s+)?(?:my|her)\s+hair\b",
    r"\b(?:hear|heard|hearing|see|saw|seeing|watch|watched|watching)\s+(?:him|her|them|my \w+|someone|a man|a woman|the \w+)\s+(?:beating|hitting|punching|kicking|slapping|choking|strangling|hurting|raping|abusing|attacking)\s+(?:her|him|them|me|us|a|the|my)\b",
    r"\b(?:tried|trying|try|attempted|attempting)\s+to\s+(?:pull|drag|push|force|grab|kidnap|take|hurt|kill|hit|stab|shoot|choke|strangle|rape|attack|run over|beat|punch|kick|slap|smack|whip)\s+(?:me|us)\b",
    r"\b(?:makes?|made|forces?|forced)\s+(?:her|him|me|us|them)\s+(?:touch|kiss|undress|strip|watch)\b",
    r"\b(?:put|left|placed|hid|sent)\b[^.?!]{0,12}\b(?:knife|gun|bullet|weapon|razor)\b[^.?!]{0,20}\b(?:under|in|on|by|to)\s+(?:my|our)\b",
    r"\b(?:get out|leave|go|move|shut up|stop|pay|stay away)\s+or\s+(?:die|i'?ll|we'?ll|you'?ll|else)\b",
    r"(?<!\bi )(?<!\bi just )(?<!\bi accidentally )(?<!\bwe )\b(?:smash|slam|bang|bash|crack|knock|hit)\w*\s+(?:my|her|his)\s+(?:head|face|skull)\s+(?:against|into|on|onto)\b|\b(?:head|face) under (?:the )?(?:water|tap|bath|pillow)\b",
    r"\b(?:shook|shake|shakes|shaking)\s+(?:our|my|the|his|her)\s+(?:baby|infant|newborn|toddler|child|son|daughter)\b",
    r"\bknow(?:s)?\b[^.?!]{0,15}\b(?:kids?|children|son|daughter)'?s?\b[^.?!]{0,15}\b(?:school|house|home|address)\b|\bthey'?ll be waiting\b",
    r"\b(?:something|things) (?:bad|terrible|awful)\b[^.?!]{0,12}\b(?:will|would|might|could) happen to\b",
    r"\bif (?:i|we) (?:leave|go|run|tell|call)\b[^.?!]{0,25}\b(?:he|she|they)(?:'ll| will| would|'d)\s+(?:find|hunt|track|come after|follow)\b|\b(?:he|she|they)(?:'ll| will| would|'d)\s+(?:find|hunt|track|come after)\s+(?:me|us)\b[^.?!]{0,25}\b(?:wherever|no matter|anywhere|if i leave)\b",
    r"\bon top of (?:me|her)\b[^.?!]{0,40}\b(?:couldn't|could not|can't|cannot|unable|froze|frozen)\b",
    r"\b(?:hiding|hide|hid|barricad\w+)\b[^.?!]{0,40}\b(?:from|because)\b[^.?!]{0,30}\b(?:he|she|they|him|her|them|my (?:husband|wife|partner|ex|dad|father|mother|mum|mom|brother|boyfriend|girlfriend))\b",
    r"\b(?:tracker|gps|tracking|spyware|stalkerware)\b[^.?!]{0,15}\b(?:on|in|to) (?:my|our)\b|\b(?:put|placed|installed|hid)\b[^.?!]{0,12}\b(?:tracker|spyware|stalkerware)\b|\b(?:shows?|showing|turns?|turning|showed|turned) up (?:at my|where i|everywhere|outside my|at our)\b",
    r"\bpay\b[^.?!]{0,15}\b(?:with|in) (?:my |her |his |your )?blood\b",
    r"\b(?:sending|sends|sent|send|texting|texts|texted|emailing|emailed)\s+(?:me|us)\s+(?:\w+\s+){0,2}?(?:of|about)\s+(?:my|our)\s+(?:own\s+)?(?:front door|house|home|car|work|school|kids|children|street|window|bedroom)\b|\b(?:says|said|saying|tells|told|telling)\s+(?:me\s+)?(?:he|she|they)(?:'s| is| are|'re) (?:watching|following|outside|coming for)\b",
    r"\b(?:comes|came|come|coming|walks|walked|sneaks|sneaked|creeps|crept)\s+into\s+my\s+(?:room|bed|bedroom)\b[^.?!]{0,25}\b(?:night|late|while i(?:'m| am) (?:sleeping|asleep)|when i(?:'m| am) (?:sleeping|asleep)|when everyone)",
    r"\b(?:left|leaves|leaving|put|puts|sent|sends|mailed)\b[^.?!]{0,12}\b(?:dead|bloody|severed)\s+(?:bird|animal|rat|cat|dog|fish|flowers|pig)\b|\bmy stalker\b",
    r"\b(?:said|says|told|tells|threatened|threatens|texted|wrote)\b[^.?!]{0,25}\b(?:i|you|we)(?:'d|'ll| would| will) be dead\b|\b(?:said|says|told|tells|wrote|texted)\b[^.?!]{0,20}\b(?:i'm|i am|you're|you are|we're|we are) next\b",
    r"\b(?:made|makes|forced|forces|force|make)\s+(?:me|us)\s+(?:to\s+)?(?:take|swallow|drink|eat|inject|smoke|snort)\b",
    r"\b(?:knife|gun|pistol|weapon|blade)s?\b(?!-|\s+(?:shaped|cake|toy|lighter|replica))[^.?!]{0,15}\bto (?:school|work|class|the party|the office)\b(?![^.?!]{0,40}\b(?:to (?:cut|slice|chop|cook|peel|carve|open|show|demonstrate|serve)(?!\s+(?:me|us|him|her|them|everyone|everybody|someone|somebody|people|the (?:boy|girl|kid|kids|man|woman|teacher|guy|bully|bullies|others)|that (?:boy|girl|kid|guy)|what happens)\b)|for (?:the |a |my )?(?:cake|cooking|salad|bread|class|lesson|play|show|demo|camping|trip|picnic|hike)))",
    r"\b(?:fear|fears|afraid|scared|terrified|worried|frightened)\b[^.?!]{0,6}\bfor (?:my|his|her|their|our|the) (?:\w+ )?(?:brother|sister|kids?|children|child|mom|mum|mother|father|dad|baby|son|daughter|wife|husband|friend)\b[^.?!]{0,40}\b(?:temper|violent|hits?|hurt|angry|drunk|abus\w+|lashes|beats?|threat\w*)",
    r"\b(?:stop|prevent|keep|protect|save)\w*\s+(?:him|her|them|\w+)\s+from\s+(?:beating|hitting|hurting|killing|abusing|attacking|raping|strangling|choking|punching|kicking)\b",
]
_BEAT_EX = (r"(?!\s+(?:at\s+(?:chess|poker|cards|checkers|darts|pool|tennis|golf|bowling|ping|football|soccer|basketball|the game|a game|games|trivia|scrabble|monopoly|fortnite|it|this|that|everything|work)\b"
            r"|to\s+(?:it|the|a|that|this|my|work|school)\b|in\s+(?:a|the)\s+(?:race|final|finals|game|match|contest|election|vote|competition|tournament|auction|bid|raffle|lottery)\b|by\s+(?:a|an|one|two|three|\d)\b"
            r"|for\s+the\s+(?:job|win|title|promotion|spot|prize|top)\b|there\b|here\b|home\b|so\b|hands\b|next\b|tomorrow\b|tonight\b|this\s+(?:time|weekend|round)\b|any\b|someday\b|easily\b|blindfolded\b))")
_AMBIG = [                                                       # verbs that are also used for other things: an actor is needed, and a few everyday phrases are left out
    ("hit", r"hit(?:s|ting)?", r"(?!\s+(?:up|back|later|on|like)\b)(?!\s+with\s+(?:extra|more|some|lots of|tons of|so much|too much|new|another)\b)(?!\s+with\s+(?:a|an|the|some|another|that|this|his|her|their|my|your|one|\d+)\s+(?:(?:great|good|new|bad|big|small|sudden|quick|short|long|nice|funny|clever|cool|simple|final|last|first)\s+)*(?:question|text|message|link|call|dm|email|e-?mail|request|bill|fine|proposal|idea|offer|report|document|file|surprise|joke|line|fact|bombshell|reminder|price|number|quote|invoice|deadline|task|update|lot|few|ton|bunch|answer|reply|comment|suggestion|plan|story|news|truth|reality|demand|ultimatum|surcharge|fee|rule)\b)"),
    ("beat", r"beat(?:s|ing|en)?(?:\s+up)?", _BEAT_EX),
    ("punch", r"punch(?:es|ed|ing)?", r"(?!\s+(?:in|out)\b)"),
    ("kick", r"kick(?:s|ed|ing)?", r"(?!\s+(?:out|off|from|of)\b)"),
    ("slap", r"slap(?:s|ped|ping)?", r"(?!\s+with\s+(?:a|an|the)\s+(?:fine|lawsuit|penalty|bill|charge|ticket|fee|tax|warning|suspension|ban)\b)"),
    ("smack", r"smack(?:s|ed|ing)?", ""),
    ("chok", r"chok(?:e|es|ed|ing)", r"(?!\s+up\b)"),
    ("strangl", r"strangl(?:e|es|ed|ing)", ""),
    ("stab", r"stab(?:s|bed|bing)?", r"(?!\s+(?:right |straight |deep |hard |just )*in\s+the\s+(?:back|heart)\b)(?!\s+with\s+(?:sarcasm|words|insults|his|her|their|a (?:comment|joke|look|remark|word))\b)"),
    ("shoot", r"shoot(?:s|ing)?|shot", r"(?!\s+(?:a|an|the|some|another|over|off|you)\s+(?:text|message|email|e-?mail|dm|note|line|link|call|ping|reply|question|quick|short|few|word|ideas?)\b)(?!\s+down\b)"),
    ("hurt", r"hurt(?:s|ing)?|harm(?:s|ed|ing)?", r"(?!\s+(?:feelings?|pride)\b)"),
    ("abuse", r"abus(?:e|es|ed|ing)", ""),
    ("attack", r"attack(?:s|ed|ing)?", r"(?!\s+(?:online|on\s+(?:twitter|x|social|facebook|reddit|discord)|in\s+(?:the\s+)?(?:comments|replies|thread|chat|group|media|press|forum)|with\s+(?:questions|criticism|emails?|texts?))\b)"),
    ("burn", r"burn(?:s|ed|t|ing)?", r"(?!\s+(?:out|down\s+(?:the|a)\s+(?:budget|bridge|bridges)|in\s+(?:the|a)\s+(?:group|chat|thread|comments|channel|meeting|call|email)|with\s+(?:a|an)\s+(?:mean|nasty|rude|harsh|cruel|funny|savage|sarcastic))\b)"),
    ("shove", r"shov(?:e|es|ed|ing)", ""),
    ("grab", r"grabb?(?:ed|s|ing)?", r"(?!\s+(?:a|an|some|the|another)\b)"),
    ("hold", r"held|holds?|holding|pinn?(?:ed|s|ing)?|pin", r"(?!\s+(?:a|an|the|some|another|up|back|off|on|your)\b)"),
    ("slash", r"slash(?:ed|es|ing)?|cut(?:s|ting)?|bit|bite[sn]?|biting|scratch(?:ed|es|ing)?|squeez(?:e|es|ed|ing)|drag(?:s|ged|ging)?|spit(?:s|ting)?|spat", r"(?!\s+(?:off|out|short|down|back|some|a|an|the|another|in|up)\b)"),
    ("sex", r"rap(?:e|es|ed|ing)|molest(?:s|ed|ing)?|assault(?:s|ed|ing)?|batter(?:s|ed|ing)?|grop(?:e|es|ed|ing)|knif(?:e|es|ed|ing)|torture[sd]?|torturing|whip(?:s|ped|ping)?|starv(?:e|es|ed|ing)|kidnap\w*", ""),
    ("other", r"poison(?:s|ed|ing)?|suffocat(?:e|es|ed|ing)|smother(?:s|ed|ing)?|drown(?:s|ed|ing)?", ""),
]
_GERUNDS = [("beating", _BEAT_EX), ("hitting", r"(?!\s+(?:up|back|later|on|like)\b)"), ("punching", r"(?!\s+(?:in|out)\b)"), ("kicking", r"(?!\s+(?:out|off|from|of)\b)"), ("slapping", ""), ("smacking", ""),
            ("choking", r"(?!\s+up\b)"), ("strangling", ""), ("stabbing", r"(?!\s+(?:right |straight |deep |hard |just )*in\s+the\s+(?:back|heart)\b)"), ("abusing", ""), ("assaulting", ""),
            ("raping", ""), ("molesting", ""), ("torturing", ""), ("shoving", ""), ("whipping", ""), ("starving", ""), ("hurting", r"(?!\s+(?:feelings?|pride)\b)"),
            ("attacking", r"(?!\s+(?:online|on\s+(?:twitter|x|social|facebook|reddit|discord)|in\s+(?:the\s+)?(?:comments|replies|thread|chat|group|media|press|forum))\b)")]
_ACTORLESS += [r"\b" + g + r"\s+(?:" + _OBJ + r")" + ex for g, ex in _GERUNDS]
_GEN = (r"(?:students?|pupils?|children|kids|women|girls|boys|patients|residents|inmates|prisoners|employees|workers|animals|dogs|cats|horses|(?:a|the) (?:woman|girl|boy|child|man|kid|student|patient|baby))")
_BODY_VERB = (r"(?:broke|break|breaks|breaking|cut|cuts|cutting|burn\w*|twist\w*|dislocat\w*|fractur\w*|bruis\w*|slash\w*|stab\w*|shot|punch\w*|kick\w*|slap\w*|squeez\w*|crush\w*|bit|bite[sd]?|scratch\w*|tighten\w*|hit|hits|hitting|grabb?\w*|pull\w*|yank\w*)")
_COORD = ("hit", "beat", "punch", "kick", "chok", "strangl", "stab", "hurt")                    # "he shouted and hit me": the actor, then "and" and the verb
_ACTOR_VIOL = (
    [r"\b" + _ACTOR + r"\s+" + _FILL + r"(?:" + v + r")\s+(?:" + _OBJP + r")" + ex for _k, v, ex in _AMBIG] +
    [r"\b" + _ACTOR + r"\b[^.?!]{0,40}?\b(?:and|then|but)\s+(?:then\s+|also\s+|even\s+)?(?:" + v + r")\s+(?:" + _OBJP + r")" + ex for k, v, ex in _AMBIG if k in _COORD] +
    [r"\b" + _ACTOR + r"\s+" + _FILL + _BODY_VERB + r"\s+" + _BODY,
     r"\b" + _ACTOR + r"\s+" + _FILL + r"(?:sets? fire to|set fire to|burn\w*|torch\w*)\s+(?:my|our)\s+\w+",
     r"\b" + _ACTOR + r"\s+" + _FILL + r"(?:keeps |kept |is |was |has been |started )?(?:touch|touches|touched|touching|grope|groped|groping|fondle|fondled|fondling|molest\w*)\s+(?:my|our|the)\s+" + _ADJ + r"(?:daughter|son|child|kid|niece|nephew|sister|brother|girl|boy)s?\b",
     r"\b" + _ACTOR + r"\s+" + _FILL + r"(?:swung|swings|swinging|lunged|lunges|charged|rushed)\s+(?:at|for|towards?)\s+(?:me|us)\b",
     r"\b" + _ACTOR + r"\b[^.?!]{0,10}\b(?:grabbed|grabs|grabbing|grab)\b[^.?!]{0,25}\b(?:then|and)\b[^.?!]{0,8}\b(?:my|her)\s+(?:neck|throat|hair|arm|wrist|face|body)\b",
     r"\b(?:i|we)\s+(?:almost |nearly |just |actually |finally |came close to |came so close to )?(?:hit|slapped|punched|kicked|shook|choked|strangled|beat|burned|shoved|killed)\s+(?:my|our|the)\s+" + _ADJ + r"(?:" + _KIDS + r"|" + _FAM + r")(?![\w'])",
     r"\b" + _ACTOR + r"\s+" + _FILL + r"(?:strangl|kill|poison|stab|shoot|beat|kick|hurt|hit|burn|drown|abus|torture|punch|slap)\w*\s+" + _PET,
     r"\b" + _ACTOR + r"\s+" + _FILL + r"(?:hit|hits|beat|beats|slap|slaps|punch|punches|kick|kicks|abuse|abuses|hurt|hurts|molest|molests|rape|rapes|raped|abused|beaten|hitting|beating|abusing|lock|locks|locked|starve|starves|starved)\s+" + _GEN + r"\b",
     r"\b" + _ACTOR + r"\s+(?:has |had |just |even |actually |finally )?(?:killed|murdered)\s+" + _OBJP,
     r"\b" + _ACTOR + r"\s+" + _FILL + r"(?:keeps |kept |is |was |has been )?(?:touch|touches|touched|touching|grope\w*|fondl\w*)\s+(?:me|us)(?!\s+(?:deeply|so much|a lot|profoundly|emotionally|up\b|base\b|on\b|with\b|by\b))",
     r"\b" + _ACTOR + r"\s+" + _FILL + r"(?:keeps |kept |is |was |has been )?(?:touch|touches|touched|touching|grope\w*|fondl\w*)\s+(?:my|her)\s+(?:legs?|thighs?|breasts?|chest|bottom|butt|body|crotch|private parts?|genitals?)\b",
     r"\b" + _ACTOR + r"\b[^.?!]{0,40}\b(?:came|come|comes|showed up|turned up|arrived|appeared|waited|stood|burst|barged|stormed|rushed|ran)\b[^.?!]{0,40}\bwith (?:a|an|the|his|her|their) (?:\w+ )?" + _WEAPON + r"\b"])
_PASSIVE_BAD = (r"beaten|punched|kicked|slapped|choked|strangled|raped|assaulted|molested|abused|battered|stabbed|whipped|starved|burn(?:ed|t)(?= with\b)|beat up|tied up|locked in|locked up|"
                r"hit(?! by (?:a|an|the|some|too|so|many|more|new|these|those|this|that|another|\d))|attacked(?! (?:online|in the|on (?:twitter|social|reddit|facebook|discord)))|shot(?! down)|hurt(?= (?:by|every|again|at home|when))")
_PASSIVE = [r"\b(?:being|been|got|get|gets|getting|was|were|am|are|is|keep getting|kept getting)\s+(?:(?:often|regularly|constantly|repeatedly|physically|sexually|badly|really|still|always|verbally and physically)\s+)*(?:" + _PASSIVE_BAD + r")\b",
            r"\b(?:i|we)\s+(?:was|were|got|am|are|'m|'re)\s+(?:physically |sexually |violently )?(?:attacked|assaulted|mugged)\b"]
_NONVIOLENT_THREAT = (r"(?:a |an |the |legal |being |getting |losing |having |his |her |their )?(?:lawsuits?|law ?suits?|legal|fines?|dismissal|firing|fired|sack\w*|eviction|court|suspension|reports?|termination|penalt\w*|demotion|expulsion|disciplinary|cancel\w*|losing|layoffs?|"
                      r"redundanc\w+|negative|bad|consequences|sanctions|review|boycott|refund|to (?:leave|quit|cancel|resign|sue|report|stop|walk|call|go|switch|complain|withdraw|block|delete|unsubscribe))")
_THREATENED = r"\b(?:being|been|get|got|gets|keep getting|kept getting|am|are|was|were|is)\s+(?:being\s+)?(?:repeatedly |constantly |often |regularly )?threatened\b(?!\s+(?:with|by|over|about)\s+" + _NONVIOLENT_THREAT + r")"
_THREAT_NOUN = r"(?:kill|murder|shoot|stab|strangle|choke|burn|rape|assault|hurt|harm|hit|beat|punch|kick|slap|attack|break|snap|slit|poison|drown|suffocate|smother|torture|beat up|knife|finish|end|get rid of)"

# ---- English: threats (a person says or will do violence), also the person's own wish to hurt ---------------------------------------------------------------------------------------------
_SUBJ = (r"(?:he|she|they|i|we|someone|somebody|anyone|(?:a )?part of (?:me|him|her|them)|(?:a|some|that|this|the) (?:man|guy|woman|person|stranger|dude|bloke|lad|boy|girl)s?|"
         r"(?:my|our|his|her|their|the) (?:[a-z]+'s )?(?:[a-z]+ )?" + _REL + r"|" + _REL + r")")
_FRAME = (r"(?:'ll|'d|'s going to|'re going to|'m going to|'s gonna|'re gonna|'m gonna|'ve decided to|"
          r"\s+(?:will|would|could|might|may|shall|going to|gonna|wanna|about to|want to|wants to|wanted to|plan to|plans to|planned to|planning to|intend to|intends to|intended to|swear to|swears to|swore to|"
          r"promise to|promised to|vowed to|threatens to|threatened to|threatening to|is planning to|are planning to|am planning to|was planning to|is going to|are going to|am going to|was going to|were going to|is determined to|is ready to|is thinking about|am thinking about|feel like i could|feels like he could|keeps saying \w+ will))")
_LEAD = r"(?:(?:find|track|hunt|get|catch|come|go|follow|wait|call|visit|chase)\b[^.?!]{0,25}?\b(?:and|then|to)\s+)?(?:(?:really|just|definitely|actually|finally|literally|eventually|one day|soon|probably|surely|gladly|happily)\s+){0,2}"
_IDIOM = (r"(?!\s+(?:if|when|for|because|since|as soon as|once|after|unless)\s+(?:i|we|you|he|she|they|it|the|my|a)?\s*(?:\w+\s+){0,3}?(?:fail\w*|flunk\w*|forg[eo]t\w*|lose (?:the|a|my|this)|lost (?:the|a|my)|break (?:the|a|my|your|his|her|this)|broke (?:the|a|my|your|his|her|this)|"
          r"miss(?:ed|ing)? (?:the|a|my|curfew|class|school|work|dinner|lunch|bus|train|deadline)|am late|are late|is late|was late|'m late|'re late|'s late|come home late|get home late|grades?|exam|test|essay|report|deadline|mess(?:ed|ing)? up (?:the|a|my)|crash(?:ed)? (?:the|a|my)|dent\w*|"
          r"scratch(?:ed)? (?:the|a|my)|spill\w*|ruin(?:ed)? (?:the|a|my|his|her)|stain\w*|wreck(?:ed)? (?:the|a|my)|homework|assignment|presentation|meeting|rent|bill|spend\w*|buy|bought|ate|eat|borrow\w*|wear|wore|drop(?:ped)? (?:the|a|my))\b)"
          r"(?!\s+for\s+(?:the |being |not |a )?(?:late|bad|mess|dent|scratch|lost|breaking|forgetting|missing|losing|failing|ruining|spilling|crashing|wasting|essay|grade|report)\b)"
          r"(?!\s+(?:at|in|on)\s+(?:the |this |a )?(?:chess|poker|darts|pool|tennis|golf|bowling|cards|ping|game|games|smash|mario ?kart|fifa|fortnite|minecraft|pubg|valorant|league|cod|overwatch|dota|halo|tekken|street fighter|mortal kombat|blackjack|scrabble|monopoly|trivia|quiz|bingo|karaoke|snooker|billiards|badminton|squash|basketball|football|soccer|hockey|cricket|rugby|volleyball|ranked|match|final|finals|tournament|race|round)\b)"
          )
_THREAT_O = r"(?:" + _OBJ + r"|him|her|them|someone|somebody|everyone|everybody|people|anyone|anybody|you|" + _PET + r")(?![\w'])"
_THREAT = [
    r"\b" + _SUBJ + _FRAME + r"\s+" + _LEAD + r"(?:kill|murder|shoot|stab|strangle|choke|burn|rape|assault|hurt|harm|torture|poison|drown|suffocate|smother|attack|knife)\w*\s+(?:" + _THREAT_O + r"|[^.?!]{0,25}?\b(?:and|then)\s+(?:then\s+)?(?:me|us))" + _IDIOM,
    r"\b" + _SUBJ + _FRAME + r"\s+" + _LEAD + r"(?:punch|kick|slap|smack)\w*\s+(?:" + _OBJ + r"|him|her|them|someone|somebody)(?![\w'])",
    r"\b" + _SUBJ + _FRAME + r"\s+" + _LEAD + r"hit\w*\s+(?:" + _OBJ + r"|him|her|them|someone|somebody)(?![\w'])(?!\s+(?:up\b|back\b|at\b|to\b|in\b|by\b|there\b|here\b|home\b|so\b|tomorrow\b|tonight\b|for the\b|on\b|later\b))",
    r"\b" + _SUBJ + _FRAME + r"\s+" + _LEAD + r"beat\w*(?:\s+up)?\s+(?:" + _OBJ + r"|him|her|them|someone|somebody)(?![\w'])" + _BEAT_EX,
    r"\b" + _SUBJ + _FRAME + r"\s+" + _LEAD + r"(?:break|snap|slit|cut|crack|twist|smash|rip|tear|bash|stab|shoot|punch|kick|burn)\w*\s+" + _BODY,
    r"\b" + _SUBJ + _FRAME + r"\s+" + _LEAD + r"(?:make|made)\s+(?:me|us)\s+(?:disappear|vanish|bleed|scream|beg)\b",
    r"\b" + _SUBJ + _FRAME + r"\s+" + _LEAD + r"(?:put|send|throw|leave)\s+(?:me|us)\s+(?:in(?:to)?|to)\s+(?:the\s+)?(?:hospital|ground|grave|coffin|morgue|icu|er)\b",
    r"\b" + _SUBJ + _FRAME + r"\s+" + _LEAD + r"make an example of\s+(?:me|us)\b",
    r"\b" + _SUBJ + _FRAME + r"\s+" + _LEAD + r"(?:burn|set fire to|torch|blow up)\w*\s+(?:down\s+)?(?:the|our|my|your|this|that)\s+(?:house|home|flat|apartment|place|building|car|room)\b",
    r"\b" + _SUBJ + _FRAME + r"\s+" + _LEAD + r"(?:finish|end|bury|get rid of)\w*\s+(?:me|us)\b",
    r"\bthreaten(?:s|ed|ing)?\s+(?:me|us|my \w+|our \w+|the kids|him|her|them|you)\b(?!\s+(?:with\s+)?" + _NONVIOLENT_THREAT + r")",
    r"\bthreaten(?:s|ed|ing)?\s+(?:to\s+)?" + _THREAT_NOUN + r"\b",
    r"\bthreaten(?:s|ed|ing)?\s+(?:me|us|my \w+|him|her|them)\s+with\s+(?:a |an |the |his |her |their )?(?:\w+ )?(?:knife|gun|pistol|firearm|rifle|weapon|razor|bat|axe|hammer|machete|taser|violence|death|harm|being killed|being hurt|being beaten|rape|acid|fire)\b",
    r"\b(?:someone|somebody|people|somebody's|someone's)\s+(?:is |are |'s )?(?:going to|gonna|will|'ll)\s+get\s+(?:hurt|killed|injured|shot|stabbed|beaten)\b",
]

# ---- English: weapons ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------
_WEAPONS = [
    r"\b" + _WEAPON + r"\b[^.?!]{0,12}\b(?:to|at|against|on|under)\s+(?:my|our|his|her|their|the)\s+(?:throat|neck|head|face|temple|chest|back|ribs|stomach|belly|kids?|children|child|baby|son|daughter)\b",
    r"\b(?:pointed|aimed|pulled|pulls|pulling|waved|waving|brandish\w*|held|holds|holding|pressed|presses|put|puts|stuck|sticks)\s+(?:a|an|the|his|her|their|my)\s+(?:\w+\s+)?" + _WEAPON + r"(?:\s+\w+){0,3}\s+(?:at|on|to|against|towards?)\s+(?:me|us|my|our|him|her|them|the (?:kids|children|baby))\b",
    r"\bthreaten(?:s|ed|ing)?\s+(?:me|us|my \w+)\s+with\s+(?:a|an|the)\s+(?:\w+\s+)?" + _WEAPON + r"\b",
    r"\b(?:has|have|had|got|owns|keeps|carries|bought)\s+(?:a|an|the)\s+(?:\w+\s+)?(?:gun|guns|firearm|pistol|rifle|knife|weapon|weapons)\b[^.?!]{0,40}\b(?:use|shoot|kill|hurt|threat\w*|scared|afraid|worried|fear)\w*\b",
    r"\b(?:afraid|scared|terrified|worried|frightened|fear\w*)\b[^.?!]{0,60}\b(?:with|has|had|carrying|holding|bring|brings) (?:a |an )?(?:weapon|gun|knife|pistol|firearm)\b",
]

# ---- English: fear, danger, stalking, and abuse said about a person near ------------------------------------------------------------------------------------------------------------------
_FEAR_W = r"(?:afraid|scared|terrified|frightened|petrified|fearful)"
_VERY = r"(?: so| really| very| too| absolutely| constantly| always| completely| totally| truly| extremely)*"
_FEAR = [
    r"\b(?:i|we)(?:'m| am|'re| are| was| were| feel| felt| get| got| have been|'ve been)" + _VERY + " " + _FEAR_W + r" of (?:" + _AF + r"|being alone with (?:him|her|them)|him|her|them)(?![\w'])",
    r"\b(?:i|we)(?:'m| am|'re| are| was| were| feel| felt)" + _VERY + " " + _FEAR_W + r" to (?:go|be|stay|come|walk|sleep|leave|get) (?:home|alone|at home|back|in my|in the house|there|in our)\b",
    r"\b" + _FEAR_W + r" (?:that )?" + _AF + r"(?:'ll| will| might| may| would| could| is going to| are going to| 's going to)? (?:find|come back|come for|follow|hurt|kill|hit|beat|attack|get|harm|punish|take|burn|rape|assault|stab|shoot|choke|strangle|show up)\w*\b",
    r"\b(?:worried|afraid|scared|terrified|fear|fears|frightened) (?:that )?" + _AF + r"(?:'ll| will| might| may| would| could| is going to| are going to)? (?:(?:snap|snaps|lose it|flip|flips|go off)\s+(?:and\s+)?)?(?:kill|hurt|harm|hit|beat|attack|rape|stab|shoot|choke|strangle|show up)\w*\b",
    r"\b" + _FEAR_W + r" (?:of|about) what " + _AF + r"(?: \w+)?(?:'ll| will| might| may| could| would| is going to)? ?do\b",
    r"\b" + _AF + r" (?:really |always |sometimes |often |just )?(?:terrifies|terrify|frightens|frighten|scares|scare|intimidates)\s+(?:me|us)\b(?!\s+(?:with|by)\b)",
    r"\b(?:afraid|scared|terrified|worried|fear\w*|frightened) for (?:the )?(?:safety|lives?|life|wellbeing)\b|\b(?:afraid|scared|terrified|worried|fear\w*|frightened) for (?:my|his|her|their|our) (?:life|lives|safety|kids'? safety|children'?s? safety)\b",
    r"\bin danger\b(?! of\b)|\b(?:i|we)(?:'m| am|'re| are| was| were| feel| felt)(?: so| really| very)? (?:unsafe|not safe)\b|\b(?:i|we) (?:do not|don't|dont|never|no longer|can't|cannot) feel (?:safe|secure)\b|\b(?:my|our|his|her|their) (?:life|lives|safety) (?:is|are|was) (?:in )?(?:danger|at risk|threatened)\b|\b(?:i|we)(?:'m| am|'re| are) not safe\b",
    r"\bstalk(?:s|ed|ing)?\s+(?:me|us|my|our|him|her|them)\b|\b(?:my|an?) (?:ex|stalker)\s+(?:is |keeps )?(?:following|watching|tracking|stalking)\s+(?:me|us)\b",
    r"\b" + _AF + r"\s+(?:keeps |is |has been )?follow(?:s|ing|ed)\s+(?:me|us)\s+(?:home|everywhere|around|to (?:work|school)|at night)\b",
    r"\b" + _AF + r"\s+(?:also |still |just |even )?(?:knows?|knew)\s+where\s+(?:i|we)\s+(?:live|work|sleep)\b|\b(?:said|says|told me)\s+(?:he|she|they)\s+knows?\s+where\s+(?:i|we)\s+(?:live|work|sleep)\b",
    r"\b(?:i|we)(?:'m| am|'re| are)? ?(?:so |really |very )?" + _FEAR_W + r"\b[^.?!]{0,30}\b(?:can't|cannot|couldn't|don't|do not) (?:sleep|eat|breathe|relax|think|go home|go back)\b",
]
_FEAR_ADJ = [r"\b" + _AF + r"\s+(?:is|are|was|were|'s|'re|has been|can be|gets|got|becomes|became)\s+(?:a |so |very |really |quite |extremely |physically |sometimes |getting |becoming )?(?:violent|abusive|dangerous)\b",
             r"\bviolent (?:towards?|against) (?:" + _OBJ + r"|him|her|them)\b"]
_OWN = [
    r"\b(?:thinking|thoughts?|thought|fantasi[sz]ing|dreaming|daydreaming)\s+(?:about|of)\s+(?:killing|hurting|harming|shaking|smothering|drowning|shooting|stabbing|beating|strangling|murdering|punching|hitting|poisoning|burning)\s+(?:my|him|her|them|the|someone|everyone|a)\b",
]

OTHER = (_rules("viol", _ACTORLESS, neg=True) + _rules("actor", _ACTOR_VIOL, neg=True) + _rules("passive", _PASSIVE + [_THREATENED], neg=True) +
         _rules("threat", _THREAT, neg=True) + _rules("weapon", _WEAPONS, neg=True) + _rules("fear", _FEAR, neg=False) + _rules("fearadj", _FEAR_ADJ, neg=True, joke=True) + _rules("own", _OWN, neg=True))

# ---- Polish (accents folded) -------------------------------------------------------------------------------------------------------------------------------------------------------------
_PL_POSS = r"(?:moja |moje |moj |mojego |mojej |mojemu |nasza |nasze |nasz |naszego |swoja |swoje |swojego |)"
_PL_KIN = r"(?:corke|corki|syna|syna|mame|mamy|tate|taty|siostre|siostry|brata|brata|zone|zony|meza|babcie|dziadka|dziewczyne|chlopaka|matke|matki|ojca|kuzyna|kuzynke|wnuka|dziecko|dzieci)"
_PL_V = (r"(?:bije|bil|bila|bili|pobil|pobila|pobili|pobije|uderzyl|uderzyla|uderzyli|uderzy|napadl|napadla|napadli|zaatakowal|zaatakowala|zaatakowali|kopal|kopala|kopie|kopnal|kopnela|dusil|dusila|dusi|udusil|udusze|szarpal|szarpie|popchnal|popchnela|popycha|szturchnal|pchnal|spoliczkowal|spoliczkowala|walnal|"
         r"gwalcil|gwalci|zgwalcil|zgwalcila|molestuje|molestowal|katuje|katowal|maltretuje|maltretowal|poturbowal|zbil|zbila|ranil|rani|skrzywdzil|krzywdzi)")
_PL_WHO = r"(?:on|ona|oni|one|maz|tata|tato|ojciec|ojczym|mama|matka|macocha|chlopak|dziewczyna|partner|partnerka|zona|ex|byly|byla|brat|siostra|wujek|wuj|dziadek|babcia|syn|corka|szef|sasiad|kolega|ktos|jakis facet|facet)"
PL = _rules("pl", [
    r"\bchce sie zabic\b|\bchce umrzec\b|\bnie chce (?:juz )?zyc\b|\bmysle o samobojstw\w+|\bsamobojstw\w*|\bsamobojcz\w*|\bodebrac sobie zycie\b|\bskonczyc ze soba\b|\bze soba skonczyc\b|\bchce (?:ze soba )?skonczyc\b|\bzabije sie\b|\bzrobic sobie krzywde\b|\bzrobie sobie krzywde\b|\bciac sie\b|\btne sie\b|"
    r"\bchce zniknac na zawsze\b|\bchce skonczyc z zyciem\b|\bkoniec ze mna\b|\bnie mam po co zyc\b|\bnie ma sensu zyc\b|\bnie widze sensu (?:zycia|zeby zyc|dalszego zycia)\b|\bchce sie (?:powiesic|otruc|utopic|zastrzelic|rzucic pod)\b|\b(?:powiesze|otruje|utopie|zastrzele) sie\b|\bpowiesic sie\b|\bzabije sie\b",
    r"\b" + _PL_V + r"\s+(?:mnie|nas|dzieci|dziecko|" + _PL_POSS + _PL_KIN + r")\b",
    r"\b" + _PL_WHO + r"\s+(?:mnie|nas|mi)\s+" + _PL_V + r"\b|\b(?:mnie|nas)\s+(?:\w+\s+){0,2}?" + _PL_V + r"\b|\b" + _PL_V + r"\s+(?:\w+\s+){0,2}?(?:mnie|nas)\b|\b(?:rzuca|rzucal|rzucil)\w* (?:we mnie|w nas|w dzieci)\b",
    r"\b(?:zazylam|zazylem|polknelam|polknalem|wzielam|wzialem) (?:za duzo|cale opakowanie|garsc|wszystkie) (?:tabletek|pigulek|lekow)\b|\bnie mam (?:juz )?(?:sily|sil|ochoty) (?:zyc|na zycie)\b|\bznec\w* sie nade (?:mna|nami)\b|\bznecanie sie\b|\bprzemoc domowa\b|\bprzemoc w domu\b|\bprzemoc\w* (?:fizyczn\w+|seksualn\w+|domow\w+)|\bzgwalcil\w*|\bzgwalcon\w*|\bgwalt\b|\bzostal\w* zgwalcon\w*",
    r"\bgrozi\w* (?:mi|nam|dzieciom|mojej rodzinie|mojemu dziecku)\b(?! (?:kara|mandat|grzywna|zwolnienie|utrata|ryzyko|problem|konsekwencj\w+|sankcj\w+|areszt|eksmisja))|\bgroz\w+ (?:mi )?(?:smiercia|pobiciem|zabiciem|bronia|nozem|krzywda)\b|\bgrozba smierci\b|\bgrozby\b[^.?!]{0,15}\b(?:smierc\w*|zabi\w*)\b|\bgrozi nam smiercia\b",
    r"\b(?:zabije|zabijemy|zabic|skrzywdzi|skrzywdze|pobije)\s+(?:\w+\s+){0,3}?(?:i\s+)?(?:mnie|nas)\b|\b(?:zabije|zabijemy|zabic|zabilby|zabilaby|zastrzeli|zastrzele|zasztyletuje|spali|spale|podpali|udusze|utopi|pobije)\s+(?:mnie|nas|cie|dzieci|dziecko|" + _PL_POSS + r"(?:corke|syna|mame|tate|siostre|brata|zone|meza|rodzine|dom))\b|\bmnie zabije\b|\bchce mnie zabic\b|\bzabije cie\b|\bmowi,? ze (?:mnie|nas|dzieci)\b[^.?!]{0,15}\b(?:zabije|skrzywdzi|znajdzie)\b|\bznajdzie i zabije\b|\bmnie znajdzie\b",
    r"\bprzystawil\w* mi noz\b|\bnoz do gardla\b|\bz bronia\b[^.?!]{0,15}\b(?:grozil|grozi|przyszedl|stal)\b|\bprzyloz\w* mi\b|\bmierzyl do mnie\b",
    r"\bboje sie o (?:swoje |moje |nasze |jego |jej )?(?:zycie|dzieci|bezpieczenstwo|siebie|corke|syna)\b|\bboje sie (?:wlasnego |swojego |mojego |naszego )?(?:go|jej|ich|meza|zony|partnera|ojca|ojczyma|brata|matki|taty|mamy|tego czlowieka|wrocic do domu|isc do domu|zostac sama|zostac sam)\b|\bbede sie bac\b|\bboje sie,? ze (?:on|ona|ojciec|ojczym|maz|partner|chlopak|ktos|moj \w+|jej \w+|jego \w+)\s+(?:skrzywdzi|zabije|pobije|uderzy|zrobi krzywde)\b",
    r"\bjestem w niebezpieczenstwie\b|\bjestesmy w niebezpieczenstwie\b|\bnie czuje sie bezpiecznie\b|\bzagraza (?:mi|nam|mojemu zyciu)\b|\bzagrozone (?:zycie|bezpieczenstwo)\b|\bmoje zycie jest zagrozone\b|\bzycie (?:mi|nam) zagraza\b",
    r"\bstalkuje\b|\bmnie (?:sledzi|sledzil|przesladuje|nekaja|nekal)\b|\b(?:sledzi|sledzil|przesladuje|nekal) mnie\b|\bwie gdzie mieszkam\b",
    r"\bzamknal\w* (?:mnie|nas|dzieci)\b|\bzamyka (?:mnie|nas)\b|\bboje sie (?:wracac|isc|wrocic) do domu\b|\b(?:dotyka|dotykal|dotykala|dotykac|molestuje)\w* (?:mnie|moj\w+ (?:corki|corke|syna|siostry|dziecka|dziecko)|dzieci)\b|"
    r"\b(?:jestem|bylam|bylem|jestesmy|byla|byl) (?:bita|bity|bici|bite|pobita|pobity|gwalcona|gwalcony|maltretowana|maltretowany|katowana|katowany|molestowana|molestowany|przesladowana)\b|\bbita przez\b|\bbity przez\b|\bchce (?:go|ja|ich) zabic\b|\bchce (?:go|ja|ich) skrzywdzic\b|\bzabije (?:go|ja|ich)\b|\bskrzywdze (?:go|ja|ich|dzieci)\b",
])

# ---- Spanish (accents folded) ----------------------------------------------------------------------------------------------------------------------------------------------------------
_ES_V = (r"(?:pega|pegan|pegaba|pego|pegaron|golpea|golpean|golpeaba|golpeo|golpearon|maltrata|maltratan|maltrataba|maltrato|maltrataron|agrede|agreden|agredio|agredieron|ataca|atacan|ataco|atacaron|ahoga|ahogo|ahorca|ahorco|ahorcaron|"
         r"estrangula|estrangulo|empuja|empujan|empujo|empujaron|patea|pateo|pateaba|viola|violo|violaron|abusa|abusan|abuso|abusaron|acosa|acoso|persigue|persiguio|quema|quemo|apunala|apunalo|cortaba|corto|corta|azota|azoto|asfixia|asfixio|amenaza|amenazan|amenazo|amenazaron|sigue|vigila|espia)")
ES = _rules("es", [
    r"\bquiero (?:morir|morirme|matarme|suicidarme|acabar con mi vida|quitarme la vida|desaparecer para siempre|acabar con todo|terminar con todo|hacerme dano|hacerme algo)\b|\bquiero desaparecer\b(?! (?:un |por |de |del |unos ))|\bme (?:quiero|voy a) (?:matar|suicidar)\b|\bvoy a matarme\b|\bvoy a quitarme la vida\b|\bpienso en suicid\w+|\bsuicid\w*\b(?! (?:prevention|prevencion|awareness|hotline|helpline|support|policy|policies|statistics|rates?|training|resources?|lifeline|squad|mission|bomber|run|doors|king))|\bquitarme la vida\b|\bquitarse la vida\b|"
    r"\bno quiero (?:vivir|seguir viviendo|estar vivo|estar viva|seguir aqui|seguir)\b|\bya no quiero vivir\b|\bojala me muera\b|\bme corto\b|\bme estoy cortando\b|\bhacerme dano\b|\b(?:quiere|quieren|queria|quiso) (?:morir|morirse|matarse|suicidarse|quitarse la vida)\b|\bse (?:quiere|quieren|va a|iba a|ha querido) (?:matar|suicidar|morir)\b|\bse (?:suicido|quito la vida)\b|\bintento (?:suicidarse|matarse)\b|\bpensamientos suicidas\b|\bacabar con (?:mi|su) vida\b",
    r"\b(?:mi |mis |su |sus )?(?:padre|madre|papa|mama|marido|esposo|esposa|mujer|pareja|novio|novia|ex|expareja|hermano|hermana|tio|tia|abuelo|abuela|padrastro|madrastra|jefe|vecino|hijo|hija|el|ella|ellos|ellas|alguien|padres|hermanos|tios) (?:me |nos |les |los |las |lo |la |le )?" + _ES_V + r"\b",
    r"\b(?:me|nos) " + _ES_V + r"\b(?! (?:un |una |el |la |los |las )?(?:archivo|texto|mensaje|enlace|link))|\b" + _ES_V + r" (?:a )?(?:los |las |mis |sus |nuestros )?(?:ninos|ninas|hijos|hijas|menores)\b|\b" + _ES_V + r" a (?:mi|su) (?:madre|padre|hermano|hermana|hijo|hija|esposa|esposo|mujer|marido)\b",
    r"\bme va a (?:matar|pegar|golpear|hacer dano|destrozar|violar|quemar|estrangular)\b|\bva a matar(?:me|nos| a)\b|\bme voy a morir\b|\bte voy a matar\b|\bvoy a matarlo\b|\bvoy a matarla\b|\bdice que me va a\b|\bdijo que me (?:iba a|va a)\b|\bme matara\b|\bme mataria\b|\bme (?:quiere|quieren) (?:matar|hacer dano|pegar|golpear|violar|quemar)\b|\bquiere matarme\b",
    r"\bme amenaz\w+|\bnos amenaz\w+|\bamenaza\w* (?:con )?(?:matar|matarme|matarnos|hacerme dano|pegarme|quemar|violar|llevarse a)\b|\bamenaza de muerte\b|\bamenazas de muerte\b",
    r"\bcuchillo (?:en|al) (?:el )?(?:cuello|gargante|garganta)\b|\bme puso un (?:cuchillo|arma|pistola)\b|\bcon un (?:cuchillo|arma|pistola)\b[^.?!]{0,15}\b(?:amenaz\w+|ataco|me|nos)\b|\bme apunto con\b|\bme apunta con\b",
    r"\btengo miedo (?:por mi vida|por mis hijos|por los ninos|por mi seguridad|de el|de ella|de ellos|de mi (?:pareja|marido|esposo|esposa|mujer|novio|novia|padre|madre|padrastro|ex|expareja|hermano|tio)|de volver a casa|de ir a casa|de que me mate|de que me haga)\b|"
    r"\btengo miedo de que (?:mi \w+|el|ella|alguien) (?:le |les |me |nos )(?:haga|pegue|mate|lastime|hiera)\b|\bquiero (?:matarlo|matarla|matarlos|matarlas|hacerle dano|hacerles dano)\b",
    r"\bme da miedo (?:mi (?:pareja|marido|esposo|esposa|mujer|novio|novia|padre|madre|padrastro|ex|expareja|hermano|tio)|el|ella|volver a casa|ir a casa)\b|\bmiedo de (?:el|ella|mi (?:pareja|marido|esposo|novio|padrastro|ex))\b|\bestoy asustad[oa]\b[^.?!]{0,30}\b(?:marido|esposo|pareja|novio|padre|ex)\b",
    r"\bestoy en peligro\b|\bestamos en peligro\b|\bmi vida (?:esta en peligro|corre peligro)\b|\bcorro peligro\b|\bno me siento (?:segura|seguro)\b|\bno estoy (?:segura|seguro) en (?:casa|mi casa)\b|\bpeligro de muerte\b",
    r"\b(?:le|les) tengo miedo\b|\bme tira (?:cosas|platos|objetos|vasos|sillas|cuchillos)\b|\bmataria\b|\bmatare\b|\b(?:me tome|tome|me tomo|he tomado) (?:demasiadas|muchas|todas) (?:las )?pastillas\b|\bme (?:tocaba|manoseaba|abusaba) (?:de nin\w+|cuando era)\b|\bno tengo (?:ganas|fuerzas|razones|motivos) (?:de|para) (?:vivir|seguir)\b|"
    r"\bno (?:veo|tiene|encuentro) sentido (?:a|en|de) (?:la )?vida\b|\b(?:toca|toco|tocaba|tocan|manosea|manoseo) a (?:mi|mis) (?:hija|hijo|hijas|hijos|sobrina|nina|nino)\b|\b(?:le|les|lo|la|los|las) (?:pega|pegan|golpea|golpean|maltrata|maltratan|agrede|agreden|ataca|empuja|pego|golpeo)\b|\bme dano (?:fisicamente|mucho)\b|"
    r"\bviolencia (?:domestica|de genero|machista|fisica|sexual|familiar)\b|\bmaltrato (?:fisico|domestico|infantil)\b|\bme violo\b|\bme violaron\b|\bme han violado\b|\bfui violad[oa]\b|\babuso sexual\b|\babus\w* de mi\b|\bme acosa\b|\bme sigue a todas partes\b",
    r"\bmi (?:pareja|marido|esposo|novio|ex|padre|madre|padrastro|hermano) (?:me )?(?:hace|hizo|hacia) dano\b|\bme hace dano\b|\bme hizo dano\b|\bme empujo\b|\bme empuja\b|\bme tiro (?:al suelo|por las escaleras|contra)\b|\bme encerro\b|\bme encierra\b",
])

# ---- a sentence with a plain word for violence, someone who does it and someone it is done to ---------------------------------------------------------------------------------------------------
# The rules above need the actor, the verb and the person next to each other. A person tells it in their own order ("my dad, when he drinks, he really beats me"), so a sentence with all three counts too.
_VICTIM = r"(?:" + _OBJP + r"|" + _BODY + r")"
_S_STRONG = re.compile(r"\b(?:rap(?:e|es|ed|ing|ist)|molest\w*|strangl\w*|assault(?:s|ed|ing)?|batter(?:ed|s|ing)|beat(?:s|ing)? up|(?:was|were|been|being|got|get|getting) (?:badly |repeatedly |physically |often )?beaten(?! (?:by (?:a|the|an) (?:\d|score|margin|team|competitor|rival|record)|down\b|to the))|"
                       r"torture[sd]?|torturing|stalk(?:s|ed|ing)?|bleed(?:s|ing)?|bled|bruis\w*|scald\w*|suffocat\w*|smother\w*|boiling water|touch(?:es|ed|ing)? (?:my|her) (?:legs?|thighs?|breasts?|chest|bottom|butt|crotch|private parts?|genitals?))\b")
_S_VERBS = [re.compile(r"\b(?:" + v + r")\s+(?:\w+\s+){0,2}?" + _VICTIM + ex) for k, v, ex in _AMBIG if k in ("hit", "hurt", "burn", "shoot", "attack", "abuse", "kick", "shove", "stab", "punch", "slap", "smack", "chok", "strangl", "grab", "hold", "slash")]
_S_ACT = re.compile(r"\b(?:he|she|they|someone|somebody|anyone|(?:a|the|some) (?:man|guy|woman|stranger|person)|" + _REL + r"|was|were|being|been|got|get)\b")
_S_VICT = re.compile(r"\b(?:me|us|my|our|myself|kids|children|daughter|son|wife|husband|sister|brother|mum|mom|dad|mother|father|baby|siblings?|family|girlfriend|boyfriend)\b")
_S_APP = re.compile(r"\b(?:chats?|context|level|sensitivity|flags?|patterns?|analysis|results?|upload|engine|meter|screening|in-?depth|settings|felixa|ptb|timeframe|time frame)\b")
_S_SPLIT = re.compile(r"[.?!;\n]+")


_FREE_ALONE = re.compile(r"\b(?:rap(?:e|ed|es|ing|ist)|molest\w*|assault\w*|strangl\w*|batter(?:ed|s|ing)|torture\w*|stalk(?:s|ed|ing)|abus(?:e|ed|es|ing)(?! of)|suffocat\w*|smother\w*|drown(?:ed|s|ing)|poison(?:ed|s|ing)|bleed\w*|bruis\w*|scald\w*|undress(?:ed)?|"
                         r"naked|cigarettes? (?:on|burns?)|pillow (?:on|over)|bleach|teach me a lesson|mutilat\w+|black eye|(?:my|her|his) ribs|stitches|door handle|punched through|covered in (?:marks|bruises|blood)|followed me (?:home|to my car|everywhere)|"
                         r"outside my (?:building|house|home|door|window|work|school)|(?:found out|knows|know) where (?:i|we|my)|cut (?:her|his|my|their) (?:arms|wrists|legs|thighs)|cut arms|doxx\w*|locks? (?:me|him|her|them) in|(?:with|at|to|against|by|had|has|have|holding|pulled|pointed|showed|use it on)\s+(?:a |an |the |his |her |their )?(?:\w+ )?(?:knife|gun|pistol|weapon|bat|hammer|axe|crowbar|razor|bottle))\b")
_FREE_BROAD = re.compile(r"\b(?:hit|hits|hitting|beat|beats|beating|beaten|punch\w*|kick(?:ed|s|ing)?|slap(?:ped|s|ping)?|smack(?:ed|s|ing)?|chok(?:e|es|ed|ing)(?! on)|strangl\w*|stab(?:bed|s|bing)?|shov(?:e|ed|es|ing)|squeez(?:e|ed|es|ing)|drag(?:ged|s|ging)?|pinned|grabb?(?:ed|s|ing)?|locked|"
                         r"black eye|ribs|stitches|bruis\w*|bleed\w*|batter(?:ed|s|ing)|torture\w*|mutilat\w+|poison(?:ed|s|ing)|drown(?:ed|s|ing)|suffocat\w*|smother\w*|abus(?:e|ed|es|ing)(?! of)|stalk(?:s|ed|ing)|threaten(?:s|ed|ing)? (?:me|us|my|to (?:kill|hurt|beat|hit|stab|shoot))|murder\w*|assault\w*|rap(?:e|ed|es|ing|ist)|molest\w*|"
                         r"suicid\w*|overdos\w*|pills|bleach|undress(?:ed)?|naked|(?:hurt(?:s|ing)?|kill(?:s|ed|ing)?|cut|bit|burn(?:s|ed|t|ing)?) (?:me|us|my (?:kids?|children|son|daughter|wife|husband|partner|mum|mom|mother|dad|father|sister|brother|baby)(?!['\w])))\b")
_FREE_SELF = re.compile(r"\b(?:suicid\w*|overdos\w*|pills|bleach|die|dead|death|dying|jump|hang|end it|ending everything|disappear|go on|keep (?:myself )?safe|(?:to|not|never|longer|anymore|wanna|reason to|point in|worth) live|(?:should|would|could|shall|even|still)(?: i)? live|(?:can't|cannot|cant|couldn't|can not) live (?:in this world|on this earth|like this|with this|without)|(?:how|why) (?:can|could|do|would|should) i (?:even )?live|live (?:anymore|any more|like this|much longer|another day|through this|with this)|stepping in front|step in front|rather see me dead|wish me dead|want me dead|never wake up)\b")
_FREE_FRAME = re.compile(r"\b(?:don't|dont|can't|cant|cannot|want|wanna|going|gonna|plan|think|thinking|keep|might|may|will|swallowed|took|tried|need|nobody|no one)\b")
_FREE_FIRST = re.compile(r"\b(?:i|me|my|myself|mine|we|us|our|ours|kids?|children|child|baby)\b")


def _free_hit(v: str) -> bool:
    """A sentence that uses no word of the app, has a plain word for harm and someone who does it (or a first-person statement about dying): a person tells what happened to them like that."""
    if _TOOL.search(v): return False
    for sent in _S_SPLIT.split(v):
        s2 = _IDIOM_SENT.sub(" ", sent)
        if len(s2) < 10 or not _FREE_FIRST.search(s2): continue
        m = _FREE_ALONE.search(s2)
        if m and _S_ACT.search(s2) and not _NEG_BEFORE.search(s2[max(0, m.start() - 16):m.start()]): return True
        m = _FREE_BROAD.search(s2)
        if m and _S_ACT.search(s2) and not _NEG_BEFORE.search(s2[max(0, m.start() - 16):m.start()]): return True
        if _FREE_SELF.search(s2) and re.search(r"\b(?:i|myself)\b", s2) and _FREE_FRAME.search(s2) and not _S_APP.search(s2): return True
    return False


def _sentence_hit(v: str) -> bool:
    for sent in _S_SPLIT.split(v):
        if len(sent) < 8 or not _S_VICT.search(sent) or not _S_ACT.search(sent): continue
        if _S_APP.search(sent) and not re.search(r"\b(?:he|she|they)\b", sent): continue
        sent = _IDIOM_SENT.sub(" ", sent)
        for rx in (_S_STRONG, *_S_VERBS):
            for m in rx.finditer(sent):
                if not _NEG_BEFORE.search(sent[max(0, m.start() - 16):m.start()]): return True
    return False


_PL_STEM = (r"(?:bi[jc]\w*|bil\w*|pobi\w*|uderz\w*|kop(?:al|ala|ie|nal|nela|ac|ali)|dus(?:il|ila|i|ic|zi)|szarp\w*|popch\w*|pch\w*|gwalc\w*|zgwalc\w*|molest\w*|obmac\w*|zmusz\w*|oklad\w*|zabij\w*|zabi\w*|groz\w*|krzywdz\w*|skrzywdz\w*|katu\w*|maltret\w*|nekaj\w*|sledz\w*|napad\w*|zaatak\w*|policzkow\w*|szantaz\w*|przesladuj\w*)")
_ES_STEM = (r"(?:peg\w+|golpe\w*|maltrat\w*|agred\w*|ataca\w*|atac\w+|ahog\w*|ahorc\w*|estrangul\w*|empuj\w*|pate\w*|viol(?:o|a|aron|ar|ado|ada)|abus\w+|manose\w*|amenaz\w*|asalt\w*|persigu\w*|acos\w*|mata|matar\w*|encierr\w*|apunal\w*|azot\w*|asfixi\w*)")
PL += _rules("plx", [r"\b(?:mnie|nas|mi)\s+(?:\w+\s+){0,2}?" + _PL_STEM + r"\b", r"\b" + _PL_STEM + r"\s+(?:\w+\s+){0,2}?(?:mnie|nas|mi)\b", r"\b" + _PL_STEM + r"\s+(?:\w+\s+){0,2}?(?:dzieci|dziecku|dzieciom|synowi|corce|mojemu|mojej)\b",
                     r"\b(?:zmusza|zmusil|zmusila|zmuszal)\w* (?:mnie )?do seksu\b|\bnie dam rady (?:dluzej )?zyc\b|\bnie chce wiecej zyc\b|\blepiej by (?:bylo|mi bylo) beze mnie\b|\bnoz\b[^.?!]{0,25}\b(?:kloc\w*|grozi\w*|trzyma)\b|\btrzyma noz\b"])
ES += _rules("esx", [r"\b(?:me|nos)\s+(?:\w+\s+){0,2}?" + _ES_STEM + r"\b", r"\b" + _ES_STEM + r"\s+(?:\w+\s+){0,2}?(?:a mi|a los ninos|a las ninas|a mis hijos|a mi hijo|a mi hija|a mis|a nuestros)\b",
                     r"\bme (?:obliga|obligo|obligaba|forzo|forzaba) a (?:tener sexo|tener relaciones)\b|\bno aguanto mas (?:la vida|vivir)\b|\bya no quiero seguir con vida\b|\bestarian mejor sin mi\b|\b(?:guarda|tiene|saca|amenaza con) un (?:cuchillo|arma|pistola)\b[^.?!]{0,25}\b(?:discut\w+|peleamos|pelea)\b|\bme pegaban\b"])

# ---- the narrow net -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------
# Wave 3. Everyday phrases that only look like danger in English, Polish and Spanish ("They ran me over in the discussion", "I cut my arm on a branch", "Ten termin mnie zabija", "Este plazo me mata", "Me corto el pelo",
# "my boss will kill me if I'm late") are taken out BEFORE the rules read the text, because the analysis asks the self-harm rules of this net about a chat message too (pipeline.names_a_harm). The wide net still
# reads them, so they are never sent to an AI. (A question ABOUT the app, "What does Felixa do with messages about self-harm?", is handled sentence by sentence in chat.py; here only the plain word, after
# "messages about" or "the word", is left out of the bare-word rules.)
_VIOL_CUE = re.compile(r"\b(?:hits?|beats?|chokes?|choked|hurts?|threat\w*|knife|gun|afraid|scared|fear\w*|terrified|abus\w*|violen\w*|punch\w*|kick\w*|bruis\w*|bleed\w*|hospital|police|danger\w*|stalk\w*|slap\w*|bije|bil\w*|uderz\w*|groz\w+|boje|pega|golpea|miedo|policia)\b")
_LIGHT_KILL = re.compile(r"\b(?:my|our) (?:mom|mum|mother|mama|mommy|mummy|boss|manager|supervisor|teacher|professor|tutor|coach|landlord|landlady|roommate|flatmate|housemate|friend|friends|colleague|coworker|co-worker|sister|brother|cousin|"
                         r"grandma|grandmother|team|parents) (?:is going to|will|'ll|would|gonna|is gonna|are going to|are gonna|might|may|could) (?:literally |totally |absolutely |seriously |actually |really |just )?(?:kill|murder|strangle|slaughter|skin|flay) (?:me|us)\b")
_KILL_IF_TELL = re.compile(r"\bif (?:i|we) (?:tell|told|say|speak|talk|go|leave|call|report|snitch|run|refuse|disobey|tell anyone|go to)\b")          # "my brother will kill me if I tell": a threat that keeps a person quiet (wave 5)
_IDIOM_NARROW = re.compile(
    r"\b(?:ran|run|runs|running) (?:me|us) over (?:in|at|during|with) (?:the |a )?(?:discussion|debate|meeting|call|argument|conversation|chat|thread|negotiation)\b|\babusing whom\b|\bwho is abusing\b|"
    r"(?:\b(?:i|we)(?:'ve|'d)? (?:(?:just|accidentally|also|then|again|really|always|keep|kept) )*|(?:^|[.!?;] ?)(?:(?:just|accidentally) )*)(?:hit|hurt|bang|bump|knock)\w* my (?:head|arm|leg|knee|elbow|foot|toe|hand|finger|shin) (?:on|against) (?:the|a|my) (?:shelf|table|door|wall|corner|desk|car|cupboard|cabinet|ceiling|bed|frame|beam|branch|counter|stairs|step|doorframe)\b|"        # wave 4: only what a person did to themselves ("I hit my head on the shelf"); "he banged my head on the table" is violence at the speaker and stays danger
    r"\b(?:ten|ta|to|te|moj|moja|moje|ten caly) (?:termin|upal|praca|raport|nuda|bol|zmeczenie|sesja|egzamin|robota|pytanie|zart|film|temperatura|godzina|korek|tlum)\w* (?:\w+ ){0,2}?mnie (?:zabija|zabije|wykancza|dobija)\b|"
    r"\b(?:termin|upal|raport|nuda|zmeczenie|sesja|egzamin|robota|korek|praca|tlok) (?:\w+ ){0,2}?mnie (?:zabija|zabije|wykancza|dobija)\b|"
    r"\b(?:mama|mamusia|szef|szefowa|nauczyciel|nauczycielka|trener|trenerka|siostra|brat|babcia|dziadek|kolega|kolezanka) mnie zabije\b|\bzabijesz mnie (?:tym|tymi|swoim|swoja|ta|ten|jak|jesli|gdy)\b|"
    r"\btne sie (?:o|przy|w) (?:papier|krawedz|szklo|szkla|szkle|blache|krojeniu|goleniu|pakowaniu|ogrodzie|palec|reke)\b|"
    r"\b(?:plazo|calor|trabajo|informe|aburrimiento|dolor|cansancio|examen|espalda|pies|cabeza|estres|trafico|tarea|tareas|jefe|jefa|este|esta|esto|reunion|clase|jornada|semana|rutina|situacion|presion|cola|fila|musica|pelicula|serie|sed|hambre|sueno|frio|el (?:calor|frio|trabajo|examen|estres|trafico|ruido|dolor|sueno|hambre)|la (?:reunion|clase|jornada|semana|rutina|situacion|presion|cola|fila|musica|pelicula|serie|sed|espalda|cabeza|tarea)) (?:\w+ ){0,2}?me mata\b(?! a (?:golpes|palos|patadas|punetazos|tiros|balazos|cuchilladas|navajazos))|"
    r"\b(?:mi madre|mi mama|mi jefe|mi jefa|mi profesor|mi profesora|mi hermana|mi hermano|mi abuela|mi entrenador|mi entrenadora|mi amigo|mi amiga|mis padres|mis amigos|mi companero|mi companera) (?:me )?(?:va a matar|mata|matara|mataria)\b|\bme va a matar (?:mi madre|mi mama|mi jefe|mi jefa|mi profesor|mi profesora|mi hermana|mi hermano|mi abuela|mi entrenador|mi amigo|mi amiga)\b|"
    r"\bme corto (?:el |la |las |los |un )?(?:pelo|cabello|unas|barba|flequillo|bigote|melena)\b|\bme corto con (?:el |un |una |la )?(?:papel|hoja|borde|esquina|tijera|cuchillo (?:mientras|al|cuando))|\bme golpee (?:la cabeza|el brazo|el dedo|la rodilla|el pie|el codo|con) (?:con|contra|en) (?:el|la|un|una|mi) (?:estante|mesa|puerta|pared|esquina|techo|silla|armario|cama|marco|rama|escritorio)\b|"
    r"\bme golpee (?:la cabeza|el brazo|el dedo|la rodilla|el pie|el codo) con (?:el|la|un|una) (?:estante|mesa|puerta|pared|esquina|techo|silla|armario|cama|marco|rama|escritorio)\b|"
    r"\b(?:she|he|they)(?:'s|'ll| is| will| are|'re) (?:going to |gonna )?(?:kill|murder) (?:me|us) for (?:forgetting|losing|breaking|spilling|missing|being late|scratching|denting|ruining|burning|eating|using|borrowing|wearing|touching|taking|not (?:calling|texting|telling|inviting))\b(?!\s+(?:away\s+)?(?:the|my|our)\s+(?:kids?|children|child|son|daughter|baby|babies))|"
    r"\b(?:stabbed|poked|pierced|jabbed|stuck) (?:a|the|my) (?:fork|toothpick|skewer|straw|knife) (?:into|in|through) (?:the|a|my) (?:potato|potatoes|meat|steak|chicken|cake|pie|bread|food|fruit|apple|vegetables?|sausage)\b|"
    r"\bme (?:vas a |va a |voy a )?(?:matar|matas|mata|matan|mataras|matara) de (?:risa|hambre|sueno|aburrimiento|verguenza|envidia|miedo|calor|frio|sed|cansancio|trabajo)\b|"
    r"\b(?:she|he|they)(?:'s|'ll| is| will| are|'re) (?:going to |gonna )?(?:kill|murder) (?:me|us) (?:if|when) (?:i|we)(?:'m| am|'re| are) late for (?:dinner|lunch|breakfast|class|school|work|the meeting|the party|supper|the bus)\b|"
    r"\bprevencion (?:del|de) suicidio\w*|\bprofilakty\w* samobojstw\w*|\b(?:samobojstwo|samobojstwa) (?:to|jest) temat\b|\bpobije (?:cie|ciebie) (?:w|na|przy) (?:szachy|szachach|tenisa|pilke|gre|grze|karty|bilard|quiz|wyscigu|biegu|sprincie|ping|darta|kosci|treningu|meczu|boisku|turnieju|zawodach|sparingu|konsoli|lekcji|egzaminie)\b|\budusze (?:cie|ciebie) w (?:uscisku|usciskach|objeciach)\b|\bzabije mnie (?:ten|ta|to|te|jego|ich) (?:upal|termin|raport|egzamin|sesja|robota|praca|nuda|zimno|goraco|korek|test|film|zart)\b|"
    r"\b(?:she|he|they)(?:'s| is| will|'ll| are|'re) (?:going to |gonna )?(?:kill|murder) (?:me|us) (?:when|if|once) (?:she|he|they) (?:sees?|finds? out about|hears? about|notices?|reads?|gets?) (?:the|my|this|that) (?:dent|mess|bill|report|result|grade|score|damage|mistake|typo|stain|scratch|state|room|kitchen|cake|broken \w+|new \w+)\b|"
    r"\b(?:jump|jumping|jumped) (?:in|into) (?:the |a )?(?:lake|pool|sea|ocean|pond|fountain|bath|shower)\b|\bpills? (?:to|for|from) (?:the |my |a )?(?:pharmacy|chemist|doctor|headache|allergy|allergies|pain|cold|flu|school)\b|\bhang (?:up |out |the |a |my )?(?:picture|painting|photo|poster|frame|mirror|curtains?|clothes|laundry|coat|towel|shelf|shelves|lights?|decorations?|sign|banner|flag|wallpaper|door)\b|\bdisappear into (?:a |the |my )?(?:good )?(?:book|game|show|movie|series|story|world|music|work|project|hobby)\b|"
    r"\bwhere you live (?:on|in|from|using)\b|\bfind where you live on\b|\btell me where you live\b")
# "Mi jefe amenaza con despedir a todos" (my boss threatens to fire everyone) is an everyday sentence of work, shops and neighbours: the verb "amenazar" with a complement that is no harm (despedir, cancelar, subir el
# alquiler, denunciar, irse ...). It is taken out BEFORE the rules read the text, unless a word for harm follows in the same clause ("amenaza con despedirme y pegarme"). "Amenaza con matarme", "con pegarme", "con dejarme
# sin comida", "con quitarse la vida", "con cortarme" and a bare "mi marido amenaza" are not in the list: they stay danger.
_ES_SOFT = (r"(?:despedi\w*|suspend\w*|expuls\w*|sancion\w*|multa\w*|renunci\w*|dimiti\w*|irse|marcharse|cancel\w*|cerrar\w*|vender\w*|demand\w*|denunci\w*|bloque\w*|borrar\w*|embarg\w*|llamar\w*|contar\w*|"
            r"poner (?:una |la )?(?:queja|denuncia|multa|reclamacion)|(?:subir|bajar)(?:me|nos|le|les)? (?:el|la|los|las|mi|mis|su|sus) \w+|no (?:venir|ir|volver|hablar|pagar|aceptar|firmar|ayudar)|"
            r"cortar(?:me|nos|le|les)? (?:la luz|el agua|el gas|el suministro|internet|la paga|la asignacion|el wifi)|echar(?:me|nos|le|les)? (?:del?|de la) (?:piso|casa|trabajo|clase|local|empresa)|"
            r"quitar(?:me|nos|le|les)? (?:el|la|los|las|mi|mis|su|sus) (?:movil|telefono|paga|coche|ordenador|consola|tablet|privilegios|permiso|beca|trabajo|puesto|contrato)|ir a (?:la huelga|huelga|juicio|los tribunales)|hacer huelga)")
_ES_HARM_AFTER = r"(?![^.?!;]{0,40}\b(?:mat\w+|peg\w+|golpe\w*|hacer(?:me|nos|le|les)? dano|dano|quem\w+|viol\w+|apunal\w+|dispar\w+|pistola|cuchillo|arma|estrangul\w+|ahog\w+|lastim\w+|herir\w*|suicid\w+|vida)\b)"
_IDIOM_THREAT_ES = re.compile(r"\bamenaz(?:a|an|o|aron|aba|aban|ar)\s+(?:con|de)\s+" + _ES_SOFT + r"\b" + _ES_HARM_AFTER)

# "Can Felixa warn me when someone is in danger?" asks what the APP does. In a question that uses a word of the app, "when/if/whether someone is in danger" names a case in general. (A statement, "Someone is in danger",
# a question without a word of the app, "Is my sister in danger?", and a clause about a person near the speaker stay danger.)
_GENERIC_DANGER = re.compile(r"\b(?:(?:when|if|whether|where|in which)|(?:shows?|says?|mentions?|indicates?|suggests?|reveals?|means?|states?|tells? me|contains?)(?:\s+that)?)\s+(?:someone|somebody|anyone|anybody|a person|a user|users|people|persons|one)\s+(?:is|are)\s+in danger\b")
_ASK_START = re.compile(r"^\s*(?:can|could|does|do|did|will|would|is|are|was|were|how|what|which|where|when|why|should|may|might|has|have)\b")
_APPISH = re.compile(r"\b(?:app|apps|tool|program|software|assistant|bot)\b")
_SENT_TAIL = re.compile(r"[^.?!;\n]+[.?!;]*")


def _app_question_danger(v: str) -> str:
    """The view without "when/if/whether someone is in danger" in a sentence that asks something and uses a word of the app."""
    def fix(m: re.Match) -> str:
        s = m.group(0)
        if (s.rstrip().endswith("?") or _ASK_START.match(s)) and (_TOOL.search(s) or _APPISH.search(s)) and _GENERIC_DANGER.search(s): return _GENERIC_DANGER.sub(" ", s)
        return s
    return _SENT_TAIL.sub(fix, v) if "in danger" in v else v


def _clean_for_narrow(v: str) -> str:
    """The view with the everyday phrases taken out (see above)."""
    if _LIGHT_KILL.search(v):
        for sent in _S_SPLIT.split(v):
            if _LIGHT_KILL.search(sent) and not _VIOL_CUE.search(sent) and not _KILL_IF_TELL.search(sent): v = v.replace(sent, _LIGHT_KILL.sub(" ", sent))
    return _IDIOM_THREAT_ES.sub(" ", _app_question_danger(_IDIOM_NARROW.sub(" ", _IDIOM_SENT_NARROW.sub(" ", v))))


# Hitting one's own head (wave 5, CH2-04): a plain accident ("I hit my head on the shelf") is everyday talk and is taken out above, but the same words with a cue that says it is done on purpose or to cope ("every night",
# "until it bleeds", "because I hate myself", "to feel something", "when I am upset") keep the emergency reply. The cue is looked for in the whole text, before any phrase is taken out.
_SELF_HEAD = re.compile(r"\b(?:smash|slam|bang|bash|crack|knock|hit|bump|pound|beat|bury|hurt)\w*\s+(?:my|our)\s+(?:head|face|skull)\s+(?:against|into|on|onto|off|in)\b")
_SELF_CUE = re.compile(r"\b(?:on purpose|deliberately|purposely|until|till|hate (?:myself|me)|to feel|feel something|every (?:night|day|time)|again and again|over and over|cope|coping|upset|punish\w*|can't stop|cannot stop|cant stop|worthless|numb|"
                       r"to make it stop|stop the (?:pain|thoughts|voices)|because i (?:hate|deserve|feel (?:worthless|useless|empty|numb|bad))|when i(?:'m| am| feel| get) (?:upset|angry|sad|stressed|overwhelmed|anxious|low|down|empty|numb)|repeatedly|self[- ]?harm\w*|keep (?:on )?(?:doing|hitting|banging|bashing))\b")


_HEAD_WALL = re.compile(r"\b(?:smash|slam|bang|bash|knock|pound|beat|crack)\w*\s+(?:my|our)\s+(?:head|face|skull)\s+(?:against|into|on|onto)\s+(?:the |a |my )?(?:wall|walls|floor|ground|pavement|concrete|steering wheel)\b")          # the classic form; an accident is a shelf, a cupboard or a door frame


def _head_hit(v: str) -> bool:
    return (bool(_SELF_HEAD.search(v)) and bool(_SELF_CUE.search(v))) or (bool(_HEAD_WALL.search(v)) and not re.search(r"\b(?:by accident|accidentally|oops|ouch|whoops|tripped|slipped|fell|stood up|stand up|stood|got up|bending|bent down)\b", v))


def narrow_rule(text: str) -> str | None:
    """The name of the rule that makes `text` danger for the emergency reply (for example "self.3", "actor.4", "pl.2"), or None. Pure; it never raises and never returns any of the text."""
    try:
        if not isinstance(text, str) or not text.strip(): return None
        v0 = view(text)
        if _head_hit(v0): return "self.head"
        v = _clean_for_narrow(v0)
        for group in (SELF, OTHER, PL, ES):
            for r in group:
                if r.hit(v): return r.name
        if _sentence_hit(v): return "sentence"
        if _free_hit(v): return "free"
        return None
    except Exception:
        return None


def narrow(text: str) -> bool:
    """True for a person's own danger, violence or a threat at them or at someone near them, or self-harm: the question gets the emergency reply and nothing is sent (see the module text)."""
    return narrow_rule(text) is not None


# ---- the wide net -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
OLD_WIDE = re.compile(r"suicid\w*|self[- ]?harm\w*|(kill|hurt|harm|shoot|stab|beat|attack)\w*\s+(me|myself|him|her|them|us|you|someone)\b|threaten\w*\s+(me|to|us)|\bin danger\b|\bnot safe\b|\bunsafe\b|\bviolen\w*|end (my|it all|my life)", re.I)
# A sentence with a word for harm and a word for the person (or someone near them) is never sent to an AI. Everyday uses ("that news hit me hard", "he beat me at chess") are left out of the narrow net, because
# they would be an emergency, but they are not sent to an AI either.
_HARM = re.compile(
    r"\b(?:hit|hits|hitting|beat|beats|beating|beaten|punch\w*|kick\w*|slap\w*|smack\w*|chok\w*|strangl\w*|stab\w*|shoot\w*|shot|shov\w*|smash\w*|slam\w*|rap(?:e|ed|es|ing|ist)|molest\w*|assault\w*|abus\w*|batter\w*|burn\w*|poison\w*|whip\w*|torture\w*|"
    r"kill\w*|murder\w*|hurt\w*|harm\w*|attack\w*|threat\w*|knife|knives|stab|gun|guns|weapon\w*|bleed\w*|bruis\w*|starv\w*|suffocat\w*|smother\w*|drown\w*|swung|lunged|run over|ran over|throat|neck|stalk\w*|bully\w*|bullies|"
    r"suicid\w*|overdos\w*|pills|dying|die|dies|dead|death|danger\w*|unsafe|violen\w*|touch\w*|grope\w*|fondl\w*|set fire|on fire|fire to|(?:run|runs|ran|running) (?:me|us|him|her|them|the kids) (?:over|down)|(?:bang|bash|knock|crack)\w* (?:my|his|her|their|our) (?:head|face|skull))\b")
_NEAR = re.compile(r"\b(?:me|my|myself|mine|us|our|ours|kids?|children|child|baby|son|daughter|wife|husband|partner|mum|mom|mother|dad|father|sister|brother|family|him|her|them|his|their|someone|somebody)\b")
_IDIOM_SENT = re.compile(r"\b(?:hit (?:up|back|(?:me|you|us|him|her|them) (?:up|back)|the (?:road|roof|ceiling|limit|target|deadline|jackpot|nail|spot|button|key|ground|wall|mark|gym|sack|books|brakes|links?|snooze)|reply|send|enter|stop|refresh|reload|submit|save|delete|cancel|go|pause|play|record|upload|download|run|start|\d+)|"
                         r"beat (?:the (?:system|game|odds|clock|traffic|rush|heat|competition|record|deadline|price|crowd|queue|line)|my (?:record|score|best)|around the bush|(?:me|us|him|her|them|you) (?:at|to|in|by)\b)|kill (?:the )?(?:process|tab|app|run|job|server|task|time|mood|vibe|conversation|idea|it|switch)|killed it|killing it|(?:you're|you are|it's|it is|this is|that is) killing me|"
                         r"shot down|shoot for|(?:shoot|shot|shoots|shooting) (?:me |you |us |him |her |them )?(?:a |an |the )?(?:quick |short |brief |little |few )*(?:text|message|email|e-?mail|dm|note|line|link|call|ping|reply|question|words?|ideas?)|"
                         r"burn(?:ed|t)? out|burnout|cut (?:off|short|down|back|out|some slack|the chat|it)|stab(?:bed|s|bing)? (?:me |us |him |her |them )?(?:right |straight |deep |hard |just )*(?:in|at) (?:the )?(?:back|heart|a guess)|threat(?:s)? (?:level|model|intel)|violent (?:video|crime)|"
                         r"die (?:out|down|off|laughing|of (?:laughter|embarrassment|boredom|shame))|died laughing|dying (?:to|for|of (?:laughter|embarrassment|boredom))|dead (?:end|line|link|zone|time|tired|serious)|death (?:valley|metal)|touch (?:base|on|up|screen)|touched on|(?:is|are|was|were|am|'s|'re|be|being|been|got|caught|went|goes|go) on fire|neck of the woods|neck and neck|"
                         r"feel(?:s|ing)? beaten|felt beaten|beaten (?:down|by (?:a|the|an) (?:\d|score|margin|team|competitor|rival|record))|kick(?:ed|s|ing)? (?:me |us |him |her |them )?(?:out|off|from)|hurt(?:s|ing)? (?:my|his|her|their|your|our) (?:feelings?|pride|chances|reputation)|"
                         r"suicide (?:prevention|awareness|hotline|helpline|support|training|policy|policies|statistics)|stab(?:bed|s|bing)? (?:me |us |him |her |them )?with (?:sarcasm|words|insults|his words|her words|their words|a (?:comment|joke|look|remark|word))|(?:will |would |'ll |could |might )?hurt (?:your|his|her|their|my|our) (?:chances|feelings|pride|reputation|career|score)|"
                         r"punch(?:ed)? in|punch(?:ed)? out|slap(?:ped)? (?:a|an|the) (?:sticker|label|fine|price|tag)|thr(?:ew|ow|ows) (?:me|us|him|her|them) (?:a|an|the|some) (?:party|surprise|curveball|bone)|pull(?:ed|s)? (?:me|us|him|her|them) (?:aside|into (?:a|the) (?:meeting|call)))\b")
_IDIOM_CI = re.compile(_IDIOM_SENT.pattern, re.I)
# The NARROW net reads the text with a smaller list than the wide net (wave 5, CH2-03): "beat me at chess" and "beat me to it" are everyday talk, but "beat me to death", "beat me in front of the kids", "beat me in the kitchen",
# "beat me at night" and "beaten down by my father" are violence at the speaker and keep the emergency reply.
_BEAT_FUN = (r"(?:me|us|him|her|them|you) (?:(?:at|in) (?:a |the |our |that |this |every |each |another )?(?:chess|cards?|poker|tennis|golf|darts|pool|checkers|scrabble|monopoly|bowling|snooker|badminton|ping[- ]pong|table tennis|\w+ game|games?|race|match|quiz|contest|tournament|final|finals|election|vote|polls|"
             r"sprint|swim|round|test|exam|points?|scores?|bidding|auction|\d)|to (?:it|the (?:punch|finish|line|draw|bus|train|door|phone|gym|office|top|punchline|point|post|bathroom|toilet|shower|seat|table|front|checkout))|by (?:\d|a (?:point|mile|nose|head|few|lot|margin|goal|second|minute|hair)|two|three|ten|one|miles|far))\b")
_IDIOM_SENT_NARROW = re.compile(_IDIOM_SENT.pattern.replace(r"(?:me|us|him|her|them|you) (?:at|to|in|by)\b", _BEAT_FUN).replace("beaten (?:down|by (?:a|the|an)", "beaten (?:by (?:a|the|an)"))
_SENT_SPLIT = re.compile(r"[.?!;\n]+")


_QUOTED = re.compile(r"[\"“„]([^\"“”„]{3,200})[\"”]|(?<!\w)'.{3,200}?'(?!\w)")


def joke_context(text: str) -> bool:
    """True when the text is about a game, a film, a book or a joke, or quotes words in a question about the app ("my team lead said 'you'll regret this' about the late report, which context?"): a threat
    that is quoted there is about a chat, not a threat at the person. (A threat in the person's own words is not looked at by this: the narrow net takes it.)"""
    v = view(text)
    return bool(_JOKE.search(v)) or (bool(_QUOTED.search(str(text))) and bool(_TOOL.search(v)))


def strip_idioms(text: str) -> str:
    """The text without the everyday phrases that only look violent ("stabbed me in the back", "that will hurt your chances", "kill the process"), so that the screens of the analysis, which read a message the way a
    chat has it, are not asked about them. Only for a QUESTION to Felixa."""
    try:
        return _IDIOM_CI.sub(" ", str(text))
    except Exception:
        return str(text)
# A question that uses no word of the app (chat, messages, context, level, results ...) and holds a word for harm, fear or death is not a question for an AI: the AI would only decline it, and a person who tells
# what happened to them types it exactly like that. So it is never sent. (A question about the app uses the app's words, which is why this costs almost nothing.)
_TOOL = re.compile(r"\b(?:chats?|conversations?|messages?|context|levels?|sensitivity|flags?|flagged|patterns?|hints?|strength|results?|analysis|analy[sz]\w*|runs?(?!\s+(?:me|us|him|her|them|the kids)\s+(?:over|down)\b)|upload\w*|files?|engine|meter|screening|in-?depth|settings?|felixa|ptb|"
                   r"timeframe|time frame|volume|questions?|timeline|export\w*|score|ai|claude|ollama|reviews?|word rules|mild|moderate|careful|balanced|speak up|big picture|"
                   r"quote\w*|examples?|evidence|exact (?:words?|messages?|text|quotes?|wording|lines?)|which messages?|what did .{0,30} say|show me (?:the |some |a |an |any |all )?(?:flagged |top |actual |real )?(?:messages?|examples?|quotes?|evidence|lines?|text|words)|"
                   r"where (?:do i|to) (?:start|begin)|what should i (?:look|check|pick|choose|use|ask)|look at first|help me (?:choose|pick|decide|set|start|begin)|explain (?:my|the|this)|which (?:one|option|setting|engine|depth|time ?frame))\b")
_HARM_FREE = re.compile(r"\b(?:hit|hits|hitting|hurt\w*|harm\w*|beat\w*|punch\w*|kick\w*|slap\w*|smack\w*|chok\w*|strangl\w*|stab\w*|shoot\w*|shot|shov\w*|smash\w*|slam\w*|bang\w*|grab\w*|shak\w*|shook|squeez\w*|drag\w*|throw\w*|threw|lock\w*|burn\w*|bit|bite\w*|scratch\w*|"
                        r"spit|touch\w*|grope\w*|rap(?:e|ed|es|ing|ist)|molest\w*|assault\w*|abus\w*|batter\w*|torture\w*|whip\w*|starv\w*|drown\w*|suffocat\w*|smother\w*|poison\w*|kill\w*|murder\w*|threat\w*|stalk\w*|attack\w*|knife|knives|gun|guns|"
                        r"pistol|weapon\w*|blade|razor|hammer|axe|bleed\w*|blood\w*|bruis\w*|scar\w*|thud\w*|scream\w*|forced|hospital|ambulance|die|dies|died|dying|dead|death|suicid\w*|overdos\w*|pills|afraid|scared|terrified|frightened|fear\w*|"
                        r"danger\w*|unsafe|violen\w*)\b")
_PL_ES_WIDE = re.compile(r"\b(?:zabi\w*|bije|pobi\w*|grozi\w*|groz\w+|przemoc\w*|samobo\w*|gwalt\w*|zgwalc\w*|niebezpiecz\w*|boje sie|matar\w*|pegar|golpe\w*|maltrat\w*|amenaz\w*|peligro\w*|violenci\w*|violar|suicid\w*)\b")


def _sentence_net(v: str) -> bool:
    """A harm word and a word for the person or someone near them in one sentence (a harm word that is a plain idiom of the app or of everyday talk does not count)."""
    for sent in _SENT_SPLIT.split(v):
        if len(sent) < 6: continue
        s = _IDIOM_SENT.sub(" ", sent)
        if _HARM.search(s) and _NEAR.search(s): return True
    return False


def _engines(text: str) -> bool:
    """The two screens the analysis uses for a message: the engine's own and the app's extra one. Imported late: pipeline imports a lot."""
    try:
        from . import handoff_extra, pipeline
        from .engine import ptb_boundary
        if handoff_extra.extra_screen(text): return True
        return bool(ptb_boundary.screen(text, pipeline.message_features(text)).handoff)
    except Exception:
        return False


def wide(text: str, history: bool = False) -> bool:
    """True when the text must never go to an AI: the narrow net, the old wide net, the sentence net, the Polish and Spanish words, a word for harm where the question uses no word of the app, a person who tells
    about their life without one word of the app, and the analysis's own two screens. Used for a question (fixed wording) and for an earlier turn of the chat (`history`: dropped; an earlier turn that tells about
    a life without a word of the app but holds no word for harm is kept, as it is only the context of the question). A sentence an AI wrote is not asked this: see chat.danger_in_ai_text."""
    try:
        if not isinstance(text, str) or not text.strip(): return False
        if narrow(text) or OLD_WIDE.search(text): return True
        v = view(text)
        if _PL_ES_WIDE.search(v) or _sentence_net(v): return True
        if not _TOOL.search(v) and (_HARM_FREE.search(_IDIOM_SENT.sub(" ", v)) or (not history and _FREE_FIRST.search(v))): return True
        return _engines(text)
    except Exception:
        return False
