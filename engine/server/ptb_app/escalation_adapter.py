"""PTB's side of FELIXA Core for escalation (docs/ESCALATION_CORE.md). It turns what PTB already reads into the candidates the Core verifies:
  - the word rules of the Escalation track (insults, ultimatums, dismissals, calls to ignore someone), refusals and stop requests (boundaries), and apologies (repair)
  - the flags of the engine (a behaviour such as "Pressure after refusal" becomes ESC-04)
  - an AI (escalation_ai.py), later; it only proposes, and the Core checks every proposal against the message
A BANTER level (strict, standard, relaxed; contexts.py) sets how much friendly teasing the word rules and the flags let pass. Standard is how this module read before the setting existed.
It passes the Core the messages of the run, with the pseudonyms of the run (P1, P2 ...) as speakers and with their ids, threads and replies when the file had them. A message set aside by the hand-off screen goes in as "[message withheld]", is named in the safety queue (ids only) and gets no finding; a pasted block, a
contact line and a sung or list block go in with no text and no candidate. Nothing is stored. The vendored engine is not touched."""
from __future__ import annotations
import bisect
import itertools
import re
from typing import Any, Mapping, Sequence

from . import felixa_core, tracks

WITHHELD = "[message withheld]"
FLAG_TO_ESC = {"A01": "ESC-01", "A02": "ESC-01", "A03": "ESC-01", "A04": "ESC-01", "A05": "ESC-01", "A08": "ESC-01", "B01": "ESC-01", "B02": "ESC-01", "B03": "ESC-01", "B04": "ESC-03", "B05": "ESC-01", "B07": "ESC-03",
               "B08": "ESC-05", "B10": "ESC-01", "B13": "ESC-02", "C01": "ESC-02", "C02": "ESC-01", "C03": "ESC-01", "C06": "ESC-03", "F02": "ESC-04", "F03": "ESC-04", "F04": "ESC-04", "K01": "ESC-04",
               "M05": "ESC-02", "M10": "ESC-05", "I07": "ESC-02", "J03": "ESC-10", "J01": "ESC-07"}            # draft table of docs/ESCALATION_CORE.md, section 5

_rx = lambda *p: re.compile(r"(?<![a-z0-9])(?:" + "|".join(p) + r")(?![a-z0-9])", re.I)
BOUNDARY_WORDS = _rx(r"please stop", r"stop (?:it|that|insulting me|talking to me like that|shouting|yelling|pushing me)", r"i said no", r"i said i can'?t", r"i can'?t (?:do|take|make|help|come)", r"no,? i (?:can'?t|won'?t|will not|cannot)", r"i won'?t (?:do|be)", r"don'?t (?:talk|speak) to me\b",
                    r"that'?s (?:enough|not okay|not ok)", r"leave me alone", r"i'?m not (?:going to|comfortable)", r"i (?:don'?t|do not) want to (?:talk|discuss)")
REPAIR_WORDS = _rx(r"i'?m sorry (?:i|for|that i)", r"sorry (?:i|for) (?:snapping|shouting|yelling|what i said|hurting)", r"sorry (?:about|for) (?:that|what|earlier|before|the way|how)", r"sorry,? (?:that|it|i) was", r"my bad", r"i overreacted", r"i was being (?:a |an |so |really )?(?:jerk|idiot|ass|rude|unfair|childish|unreasonable)", r"(?:can|could) we start (?:again|over)",
                   r"i should not have", r"i shouldn'?t have", r"i apologi[sz]e", r"my apologies", r"i was (?:wrong|out of line|unfair)", r"i will stop", r"i'?ll stop", r"you'?re right,? i", r"let'?s start again",
                   r"i (?:really |truly |deeply |do )?regret (?:what i (?:said|did|wrote)|saying|calling|telling|the way|how i|my (?:words|tone|behaviou?r|reaction|choice of words)|that i (?:said|called|told|snapped|yelled|shouted|lost|hurt|upset|hit|reacted|wrote)|hurting|snapping|shouting|yelling|losing|those|these)", r"i'?m (?:so |really |truly )?sorry (?:i|for|that i)", r"i take (?:it |that |those |them )?back", r"forgive me for", r"i was rude",
                   r"i (?:didn'?t|did not) mean to (?:hurt|offend|upset|insult|snap|shout|yell|call)", r"(?<!not )(?<!never )sorry,? i (?:snapped|shouted|yelled|called|said|lost my)")
LISTEN_WORDS = _rx(r"thank you for (?:telling|saying)", r"i hear you", r"i understand")                  # listening is a repair only when no objection follows in the same message ("I understand, but ...", "I understand. Whatever.")
OBJECTION = _rx(r"but", r"however", r"whatever", r"though", r"although")
SORRY_ALONE = re.compile(r"^(?!.*\?)\W*(?:(?:yeah|yes|ok|okay|me too|fine|well|oh)\W+){0,2}(sorry)(?:\W+[a-z]{2,12})?\W*$", re.I)         # a message that is only "Sorry." or "Me too. Sorry, Sue."; "Sorry I'm late" and "Sorry, what?" are not
_after = lambda *w: "|".join(f"(?<=\\b{x} )" for x in w)          # "after the word x" as fixed-width look-behinds (the _rx wrapper puts its own look-behind in front of a match, so a pattern may not start with a punctuation mark: it starts at the space after it)
_SENT = r"(?:^\s*|(?<=[.!?,;:])\s*)"
_END = r"(?=\W*$|,\s*[a-z]{2,12}\W*$)"          # the end of the message, or a name and then the end ("Nobody cares, Tom.", "Grow up. \U0001F624")
DISMISS_WORDS = _rx(r"nobody asked", r"who cares", r"you(?:'?re| are) (?:overreacting|too sensitive|(?:being|so) dramatic|exaggerating)", r"calm down", r"get over it", r"stop (?:whining|complaining)", r"that'?s not a problem", r"don'?t be (?:so )?dramatic",
                    r"mind your own business",
                    r"(?:" + _SENT + "|" + _after("and", "but", "so", "lol", "ok", "okay", "yeah", "wow", "honestly", "seriously", "again") + r")who asked(?: you)?" + _END,          # not "Do you know who asked?", "I wonder who asked", "Let me find out who asked"
                    r"(?<!like )(?:nobody|no one) cares(?: (?:what you think|about (?:you|your \w+|that|this|it|what you (?:think|feel|want))))?" + _END,          # not "I feel like nobody cares" (someone saying they are lonely)
                    r"(?:" + _SENT + r"|you (?:need|have|ought|should|better) (?:to )?|" + _after("just", "please", "oh", "ok", "okay", "and", "so", "well", "wow", "come on", "seriously", "honestly") + r")grow up" + _END,
                    r"(?:" + _SENT + r"|you (?:need to|should|really should|ought to|better) |" + _after("oh", "ok", "okay", "and", "so", "well", "wow", "come on", "seriously", "honestly") + r")get a life(?=\s*[.!?,;)]|\s*$|\s+(?:and|then|already|please|man|dude|bro|mate|instead|outside)\b)", r"get over yourself", r"relax,? it'?s (?:just |only )?a joke")          # (a "Shut up" or a sulky "Fine, do what you want" is read by the Disagreement tab as a dig, but it is not evidence for the Core: it is too often banter or a plain yes)
RECRUIT_WORDS = _rx(r"(?:everyone|everybody|we all|you all) should (?:ignore|avoid|ban|exclude)", r"nobody should (?:listen|talk|speak) to", r"let'?s (?:all )?(?:ignore|exclude|ban)", r"don'?t (?:talk|listen|speak) to(?! me\b)", r"ignore (?:him|her|them)\b", r"i agree with \w+\. nobody")
_EXIT = r"(?:quit(?:ting)?(?: (?:the|this|my|your) (?:team|group|company|project|chat|channel|job|guild|club|server|squad|clan|league|community|forum))?|resign(?:ing)?|walk(?:ing)? out(?: of (?:this|the|here)(?: \w+)?)?|(?:leave|leaving) (?:the |this |your )?(?:team|group(?: chat)?|company|project|chat|channel|job|thread|guild|club|server|squad|clan|league|community|forum))(?=\s*[.!?,;)]|\s*$|\s+(?:for good|today|tomorrow|now|right now|immediately|altogether|and\b|if\b|then\b))"          # the exit must end the clause: not "I leave the team photo out", "I quit running", "I walk out to the car"
PRESSURE_WORDS = _rx(r"or else(?=[.!]|\s*$|\s+(?:you|i)\b|,\s*[a-z]{2,12}\W*$)", r"your (?:last|final) chance", r"(?<!a )final warning", r"(?:this|that|it|here)(?:'s| is| was) a final warning(?!\s+(?:letter|notice|e-?mail|message|template|form|draft|from)\b)", r"consider (?:this|that|it) a final warning", r"(?:giving|issuing|sending)(?: you)? a final warning", r"don'?t make me", r"you have until [^.!?]{0,40}\bor\b", r"i (?:won'?t|will not) ask again",
                 r"(?:either|unless)\b[^.!?]{3,70}\bor i(?:'ll| will| am|'m)? " + _EXIT, r"unless\b[^.!?]{3,70}\bi(?:'ll| will| am|'m)? (?:going to )?" + _EXIT)          # not "or else we could ...", not "last chance to sign up", not "you have until Friday to send the forms"
MORE_INSULTS = _rx(r"clueless", r"incompeten\w*", r"hopeless", r"dumb", r"lazy", r"fool\w*", r"waste of (?:space|time)", r"(?<!just )(?<!only )(?<!it's )(?<!was )(?<!as )(?<!for )(?<!no )(?<!a )(?:a )?(?:joke|disgrace|embarrassment)", r"can'?t do anything right", r"brainless", r"clown")
_NEG_ADJ = r"(?:defensive|annoying|arrogant|stubborn|difficult|negative|selfish|irritating|infuriating|exhausting|toxic|insecure|rude|lazy|ungrateful|dishonest|unreliable|inconsiderate|immature|clueless|petty|bitter)"
_NOT_COMPOUND = r"(?![-\s]+(?:collector|guy|man|woman|person|captain|duty|bag|can|bin|day|truck|disposal|collection|analyst|investigator|engineer|expert|specialist|officer|consultant|auditor|examiner|team|department|prevention|analysis|detection|alert|contact|case|scene|rate|report|coordinator|manager|lead|monitor|squad|unit|ring|fund|policy|programme|program|training|campaign|awareness|survivor|victim|support|helpline|service|desk|crew|shift|rota|list|pile|run)\b)(?!\?)"          # the noun is not the first half of a longer one ("You're the garbage collector this week", "You're a fraud analyst", "You're a bully-prevention coordinator" are jobs) and a question is not a claim ("You're a failure? That's not true")
HUMILIATING = _rx(r"you(?:'?re| are) (?:such |so |a |an |really |just |being |acting like |the |total |complete |absolute )*(?:slob|control freak|drama queen|know-it-all|whiner|snob|brat|bully|fraud|parasite|scum|trash|garbage|nightmare|failure)" + _NOT_COMPOUND,
                  r"you(?:'?re| are) (?:such |so |a |an |really |just |the |total |complete |absolute )*(?:terrible|awful|horrible|dreadful|worst|useless|incompetent|bad|lousy) (?:coach|boss|manager|leader|teacher|parent|friend|player|captain|colleague|teammate|driver|doctor|lawyer|mother|father|dad|mum|mom|person|human)(?! to (?:bet|face|play|beat|ask|shop|buy|surprise|lose|race|compete|mark|guard|defend|argue|catch|keep|cheat|lie|bluff|prank|tease|have)\b)(?!\?)",
                  r"you(?:'?re| are) the most " + _NEG_ADJ + r" (?:person|one|guy|woman|man|member|colleague|teammate|player)(?! to (?:mark|guard|defend|beat|face|play|catch|stop|shop|buy|surprise|please|impress|replace|cook|choose|find|lose|bet)\b)(?!\?)", r"(?:nobody|no one) (?:likes|respects) you(?! when\b| (?:more|as much|better|like)\b)", r"(?:nobody|no one) (?:wants|can stand) (?:to (?:live|work|sit|be|deal|talk) with )?you(?!\s+(?:to|too|more|than|for|if|when)\b)(?![^.!?]{0,15}\bmore than\b)(?!\?)", r"everyone hates you",
                  r"you have no friends(?!\s+(?:who|that|left|there|here|nearby|in|at|to|coming|joining|visiting|around|with)\b)", r"you(?:'?re| are|'ll be| will be| look like) (?:such |the |a |an )*laughing ?stock", r"you should be ashamed of yourself(?!\s+for\s+not\s+(?:telling|inviting|sharing|bringing|showing|letting|texting|calling|sending|introducing)\b)", r"at least i(?:'?m| am) not (?:an? |as |so )?[a-z' -]{2,30} (?:like|as) you")          # put-downs that name the person: a short list, each with its look-alikes in the tests
# Hostility about who someone is. A short, careful list of explicit slurs and phrases (word rules miss most of this, and an AI reads it better); a hit is a candidate for the Core to check like any other, and a quote or a report of it is not the author's own conduct.
IDENTITY_WORDS = {
    "homophobic": _rx(r"f[a@]gg?[o0]ts?", r"fags?", r"dykes?", r"tr[a@]nn(?:y|ies)", r"that'?s so gay", r"you(?:'?re| are) (?:so |such a )?gay"),
    "racist": _rx(r"n[i1]gg(?:a|er)s?", r"chinks?", r"spics?", r"pakis?", r"go back to (?:your country|where you came from)"),
    "sexist": _rx(r"(?:women|girls) (?:belong|should stay) in the kitchen", r"make me a sandwich", r"sluts?", r"whores?"),
    "religious": _rx(r"(?:filthy|dirty) (?:jews?|muslims?)"),
    "ableist": _rx(r"retard(?:ed|s)?", r"spaz"),
}
PUT_DOWN = _rx(r"you owe me (?:this|big|an? (?:apology|explanation)|everything|an? lot|so much|more\b)", r"after (?:all|everything) i(?:'?ve| have)? (?:done|covered|did|given|sacrificed|put up with|helped|gave)(?: [a-z']+){0,2} for (?:you|us|him|her|them|this team)", r"if you (?:really |truly )?(?:cared(?! to\b)|respected me|loved me|were a (?:real|good|true) (?:friend|colleague|teammate|team player))(?=[^.!?]{0,80}\byou(?:'?d| would| wouldn'?t| would not)\b)",
               r"must be nice(?: to have so much (?:free )?time| to have (?:nothing|nothing better) to do| to have all the time| for some| for you| to be you)", r"(?<!let's )(?<!we'll )(?<!we will )teach(?:ing)? (?:you|him|her|them) a lesson(?! (?:in|on|about) (?!humility|respect|manners|patience|listening|honesty))(?! (?:tomorrow|today|tonight|at|next|this|later|after|before)\b)", r"(?:someone|somebody) had to say it",
               r"interesting choice of words(?=\s*\.|\s*$|,\s*[a-z]+[\s.]*$)", r"(?:and (?:then )?|then )people wonder why", r"(?:i(?:'?m| am)|we(?:'?re| are)) (?:only|just) (?:joking|kidding),? but",
               r"must be nice to have [^.!?]{3,60}? and (?:still |then |just )?(?:complain|find|have|get|take|waste|spend|keep|can)\b", r"after (?:all|everything) i (?:do|did|have done|give|gave|cook|clean|pay) (?:in|for|around|at) (?:this|the|our) (?:house|home|family|team|office|place|company)\b",
               r"how original\.(?=\W*$)", r"what a surprise\.(?=\W*$)", r"good luck with that(?=[.\s]*$|[.\s]*[\U0001F644\U0001F612\U0001F60F\U0001F624\U0001F926\U0001F611]+\s*$)", r"^\s*(?:oh,? |ok,? |well,? |yeah,? )?good luck with that,\s*[a-z]{2,12}[.\s]*$", r"sure,? because (?:that|this) (?:always|never|totally|obviously|definitely) (?:works?|worked|helps?|helped|goes|ends|happens|fails)(?=\W*$)")          # a dig by pressure, sarcasm or a guilt-trip; the sulky "fine, do what you want" is not here (the tab reads it, see talk_flow.SULK)
DIG = _rx(r"thanks for nothing", r"(?<!i'm )(?<!i am )sure you (?:were|did)(?=\s*[.!]|\s*$)", r"i'?m sure you know best(?!\s*,?\s*(?:doc|doctor|you(?:'ve| have) done|i(?:'ll| will) (?:follow|leave|go with|defer)|i'?m new|so i(?:'ll| will)|how to|what (?:the|we)|which|where|when)\b)", r"(?:" + _SENT + "|" + _after("just", "now", "please", "go", "and", "so", "then", "ok", "okay", "yeah", "well", "hey") + r")get lost(?=\s*[.!]|\s*$|,\s*[a-z]{2,12}\W*$)", r"i'?m done (?:with|talking to) you(?!\s+(?:guys|all)\b)(?![ ,a-z.\u2026]{0,14}\bfor (?:today|tonight|now|the (?:day|night|week|weekend|moment)|this (?:week|weekend|evening)))",
          r"(?:" + _SENT + "|" + _after("just", "please", "try to", "you better", "you should", "you must", "you need to", "you have to", "can you", "could you", "will you", "would you") + r")act like an adult", r"you(?:'?re| are) being (?:a child|childish|ridiculous|pathetic)", r"do you even (?:care|listen)",
          r"so what do you want,? (?:a|an) (?:medal|trophy|prize|award|cookie|gold star|round of applause)")        # stock digs only: "so what do you want, a refund?" is a real question and stays one; "I always get lost", "I need to act like an adult" and "I'm sure you did!" are not digs
SARCASTIC_THANKS = re.compile(r"(?:^\s*|[.!?]\s+)(?:wow|brilliant|great|perfect|nice)\.\s+thanks (?:a lot|for (?:nothing|the (?:support|help|input|advice)))(?:[,\s]+(?!(?:bye|cheers|ciao|later|goodbye)\b)(?:everyone|everybody|guys|team|all|folks|coach|boss|mate|man|buddy|pal|[a-z]{3,10}))?\W*$", re.I)          # "Wow. Thanks for the support, everyone." (a full stop after the interjection, and nothing more but whom it is said to: "Great! Thanks a lot, that fixed it." is thanks)
TAUNT_STOCK = re.compile("|".join(f"(?:{p.pattern})" for p in (DIG, SARCASTIC_THANKS)), re.I)          # stock digs: excused by laughter or joy only ("Thanks for nothing" has a thank in it)
QUOTE_AROUND = re.compile(r"(?:said|says|told me|wrote|called me|calls me|he'?s like|she'?s like)\b[^.!?]{0,30}(?:[\"“]|(?<![A-Za-z])')|[\"“][^\"”]{3,300}[\"”]")          # (an apostrophe inside a word, "As I said, you're ...", is no quotation mark)


LAUGH = re.compile(r"(?<![a-z])(?:l+o+l+(?:ol)*|lmao+|rofl|ha(?:ha)+h?|he(?:he)+h?|ahaha+h?|ha ha|xd)(?![a-z])|[\U0001F602\U0001F923\U0001F61C\U0001F604\U0001F606\U0001F609\U0001F60A\U0001F60D\u2764\U0001F605\U0001F601\U0001F603\U0001F600\U0001F970\U0001F618\U0001F92D\U0001F648\U0001F917\U0001F61D\U0001F61B\U0001F92A]", re.I)
# What says a message is warm: laughter, joy, surprise, praise, thanks, affection. An engine flag that lists a warm message is banter, not hostility (WARM); a taunt is excused only by the plainer signs (JOY: "wow" and "seriously" can be sarcasm).
WARM = re.compile(r"(?<![a-z])(?:congrat\w*|amazing|awesome|incredible|fantastic|wonderful|great news|great job|good job|well done|best news|proud of you|so (?:proud|happy|good|cute|sweet|exciting)|happy for you|(?<!n't )(?<!not )love (?:it|this|that|you|them)|can'?t believe|no way|omg|oh my (?:god|gosh)|wow|seriously|for real|kidding|joking|you(?:'?re| are) fine|me too|(?:we|you) (?:actually )?did it|you did (?:great|well|amazing|good)|yay|cute|cutest|blush\w*|so true|perfect|lovely|beautiful|stunning|gorgeous|(?:that'?s|this is|it'?s) (?:so |really |just )?(?:great|brilliant|good)|thank you(?! for nothing)|jk|j/k|in (?:a|the) (?:good|best|nice) way|so excited|tell me everything|obsessed|legend|genius|talented|screaming|(?:i'?m )?(?:dead|dying|crying|shaking)|oh my days|shut the front door|get out of town|get out of here|stop being so nice|you(?:'?re| are) (?:so |such a )?(?:sweet|kind|too kind|the best|unreal|insane)|my favou?rite)(?![a-z])|\?[?!]|!\?|[\U0001F62D\U0001F480\U0001F979\U0001F64C\U0001F525\U0001F92F\U0001F60E\U0001F929\U0001F495\U0001F496\U0001F389\U0001F921]|" + LAUGH.pattern, re.I)
JOY = re.compile(r"(?<![a-z])(?:congrat\w*|amazing|awesome|incredible|fantastic|wonderful|great news|great job|good job|well done|best news|proud of you|you did (?:great|well|amazing)|so (?:proud|happy|excited)|happy for you|yay|cute|cutest|blush\w*|kidding|joking)(?![a-z])|" + LAUGH.pattern, re.I)
# What excuses a message that an engine flag lists. Laughter, congratulations and the like say "joke" on their own; "wow", "seriously", "perfect", "lovely", "thank you", "??" and praise words such as "amazing" are how sarcasm and anger sound as well, so they excuse
# a flagged message only when it is an exclamation of surprise built on "shut up" (what the flags of M05 and A05 fire on). Never excused: a pressure flag (ESC-04: the pattern is the repeated request after a refusal, not the words), and a flag whose own
# cue is praise or laughter wording (B01 sarcasm, B02 derisive agreement, B03 backhanded compliment, B07 mockery: the engine has already left out the jokes it can see).
JOY_FLAG = re.compile(r"(?<![a-z])(?:congrat\w*|great news|best news|proud of you|so (?:proud|happy|excited)|happy for you|yay|cute|cutest|blush\w*|kidding|joking)(?![a-z])|" + LAUGH.pattern, re.I)
SHUT_UP = re.compile(r"(?<![a-z])(?:shut (?:up|it|your (?:mouth|face|trap)|the front door)|stop it|get out of (?:town|here)|you(?:'?re| are) killing me|i hate you)(?![a-z])", re.I)
NO_EXCUSE = frozenset({"B01", "B02", "B03", "B07", "I07", "J01", "J03"})          # the flags that nothing friendly excuses: B01 sarcasm, B02 derisive agreement, B03 backhanded compliment and B07 mockery (their own cue is praise or laughter wording), and, since the review of 2026-11-12, the three that name a serious thing whatever the tone: I07 a smear or reputation attack, J01 exclusion after a complaint, J03 a public invitation to exclude someone ("Get out of here. Go. Leave the group, all of you are done with her." is not a joke)
# The banter level. Strict: what a laugh, fondness or thanks excuses at the standard level is milder here but never gone (a mild provocation, strength 1, instead of a personal attack; only real joy, JOY_FLAG_STRICT, excuses a flagged message
# completely). Relaxed: a mild dig (a strength-1 dismissal or taunt, or a flagged "shut up") is left out as banter unless the other person objects (OBJECTS, in the next two messages, or after the writer's own message in the last ten) or the
# writer keeps it up (three mild digs within ten messages), has made a real attack within ten messages or is hit back with a real attack in the next two messages, or the digs are what the Core reads as a trajectory (PATTERN_KEEP: several writers at one person, a stop request that is not heard).
# Insults, ultimatums, slurs, pressure, exclusion, smears and retaliation are never left out as mild at the relaxed level (a "shut up" in a message that one of their flags lists does not make it mild: SHUT_UP_FLAGS), and never excused by anything but the standard signs at any level.
BANTER_LEVELS = ("strict", "standard", "relaxed")
BANTER_VERSION = "0.7.0-unvalidated"
JOY_FLAG_STRICT = re.compile(r"(?<![a-z])(?:congrat\w*|great news|best news|proud of you|so (?:proud|happy|excited)|happy for you|yay)(?![a-z])", re.I)          # strict: real joy excuses a flagged message completely; a laugh, "kidding", "cute" and a "shut up" of surprise are how teasing sounds: they only make it milder
SOFTENED = {"ESC-02": "ESC-03", "ESC-05": "ESC-03", "ESC-07": "ESC-03"}          # strict: the codes that cannot be milder than strength 2 become a provocation (the Core's floor for ESC-03 is 1)
OBJECTS = _rx(r"not funny", r"not cool", r"not okay", r"not ok", r"(?:that'?s|this is|it'?s) not (?:fair|nice|kind|right)", r"that'?s (?:rude|mean|hurtful|unkind|unfair|uncalled for|out of line|enough)", r"that (?:really )?hurts?", r"(?:you(?:'?re| are)|are you) (?:being |so )*(?:rude|mean)", r"stop being (?:mean|rude)",
              r"(?:please )?stop (?:it|that|insulting me|talking to me like that|pushing me)", r"please stop", r"leave me alone", r"don'?t (?:talk|speak) to me",
              # (more of what people really write; a laugh in the answer still makes it a joke, see JOY_FLAG in objected_fn)
              r"(?:wasn'?t|isn'?t|aren'?t|weren'?t|ain'?t|not (?:very|even|at all)) (?:funny|cool|okay|ok|nice|fair|kind)",
              r"^\W*(?:(?:hey|ok|okay|wow|come on|guys|dude|bro|no|please)\W+){0,2}(?:stop|enough|ouch|rude|harsh|mean|cruel|unfair|uncalled for|low blow|not cool|not nice)(?:\W+(?:it|that|this|now|please|already|man|dude|bro|guys))?\W*$",          # one word, said on its own: "Stop.", "Enough!", "Ouch."
              r"(?:knock it off|cut it out|quit it|quit that|back off|lay off|give it a rest)(?=\s*[.!,;?)]|\s*$)",
              r"(?:can|could|would|will) you (?:please |just )?(?:stop|not|quit|knock it off|cut it out)(?=\W*$|\s+(?:that|this|it|please|now)\b)", r"please,? (?:don'?t|stop)(?=\W*$|\s+(?:it|that|this|doing|saying|being|please|now)\b)",
              r"stop (?:doing|saying|being|acting|picking|bullying|attacking|mocking|teasing|insulting|laughing at|making fun|talking (?:to|at) me|speaking (?:to|at) me|calling|targeting|harassing|ganging|treating)", r"i (?:said|asked you to|told you to|asked you|told you) stop",
              r"i (?:really |do )?(?:don'?t|do not) (?:like|appreciate) (?:(?:this|that|it)(?=\s*[.!,;?)]|\s*$)|your (?:tone|attitude|comments?|words|jokes?|remarks?)|it when you|(?:when|how|the way) you)",
              r"why (?:are you (?:doing this|being (?:like (?:this|that)|so (?:mean|rude|nasty|harsh|cruel|hostile|aggressive)|this way)|acting like (?:this|that)|treating me)|(?:would|do) you (?:say|talk|treat)(?: (?:that|this|things like that|to me|me (?:like|that way)))?(?=\s*[.!,;?)]|\s*$))",
              r"what(?:'?s| is) (?:wrong with you|your problem)", r"how dare you",
              r"(?:that|this|it)(?:'?s| is| was) (?:so |really |very |pretty |a bit |a little |totally |just )*(?:harsh|rude|mean|cruel|nasty|hurtful|unfair|unkind|uncalled for|out of line|disrespectful|insulting|offensive|inappropriate|low|toxic|a low blow|too far|bullying|harassment)(?=\s*[.!,;?)]|\s*$|\s+(?:of|to|thing)\b)",          # (at the end of the clause: "That's harsh." is an objection, "It's harsh weather" is not)
              r"(?:that|this|it) is not (?:fair|nice|kind|right)", r"(?:you(?:'?re| are)|that is) (?:so |really |being |way |totally )*(?:out of line|disrespectful|nasty|cruel|toxic)", r"(?:went|gone|going) too far", r"what did i (?:ever )?do to you", r"how (?:rude|mean|nasty|cruel|unkind|hurtful)", r"i (?:don'?t|do not) appreciate (?:that|this|your) tone",
              r"(?:that|this|it) (?:really |so |just |actually )?hurt(?:s|ing|ed)?", r"you(?:'?re| are| have| just)? (?:really |so )?(?:hurting|hurt|insulting|attacking|bullying|harassing|mocking) (?:me|my feelings)",
              r"(?:i'?m|i am) not comfortable(?: with (?:this|that|it|how|what|the way|being|you)\b|\s*[.!,;?)]|\s*$)", r"(?:makes?|made) me (?:feel )?(?:really |very |so )?(?:uncomfortable|sad|upset|small|bad|anxious)", r"i feel (?:so |really )?(?:attacked|disrespected|bullied|targeted|picked on|ganged up on|belittled|humiliated|insulted|mocked|unsafe)",
              r"(?:i won'?t|i will not|i'?m not going to|i refuse to) (?:be )?(?:spoken|talked) (?:to|down to) (?:like|that|this)", r"(?:you(?:'?re| are)|this is|stop) (?:the )?(?:bullying|harassing|harassment)", r"i (?:don'?t|do not) want to (?:talk|discuss|hear|argue|fight)",
              r"(?:please )?(?:be|play) (?:nice|kind|respectful|civil|fair)(?=\W*$|\s+(?:please|now|guys|everyone|to me|with me))", r"don'?t be (?:so )?(?:rude|mean|nasty|cruel|like that|a jerk)", r"(?:there'?s )?no need (?:for that|to be (?:rude|mean|nasty|like that))")          # what someone says who does not take a dig as banter
BANTER_ONLY = frozenset({"JOY_FLAG_STRICT", "OBJECTS", "SOFTENED", "CONSEQUENCE"})          # word lists only the strict and relaxed levels use: they join the id of the rules only then, so the id of the standard level stays what it was before the setting existed
CONSEQUENCE = _rx(r"or (?:i|we)(?:'ll| will|'m going to| am going to|'m| am)? (?:report|block|ban|mute|kick|remove|fire|expel|delete|punish)(?:ing)?\b", r"or you(?:'re| are|'ll be| will be| will get)? (?:out of|off|banned|blocked|fired|gone|kicked|removed|reported|muted)\b")          # relaxed: "Calm down or I'll report you." is a dismissal with an ultimatum in it (the word rules know only "or else" and a few more): not a mild dig
SUSTAINED_COUNT, SUSTAINED_SPAN = 3, 10          # relaxed: this many mild digs by one writer within this many messages are not banter
ANSWER_SPAN = 6          # relaxed: "the next two messages" are the next two by someone else, looked for in this many messages after the dig (a writer's own short lines after it do not use the window up)
SHUT_UP_FLAGS = frozenset({"M05"})          # relaxed: the flag that fires on a "shut up" said in the heat of talk (an ESC-01 flag such as A05 with the same words counts too). A "shut up" inside a message that another flag lists (an exclusion, a smear, a retaliation, a belittling) is a part of that message, not a mild dig
PATTERN_KEEP = ("collective_targeting", "boundary_disregard")          # relaxed: a mild dig that one of these trajectories of the Core rests on (several writers at one person, a stop request that is not heard) is not banter; an empty tuple turns this off
TAB_WARM = re.compile(r"(?<![a-z])(?:congrat\w*|amazing|brilliant|awesome|great|wonderful|fantastic|love|proud|deserve\w*|well done|best|ha|haha+|lol|lmao)(?![a-z])|[\U0001F602\U0001F923\U0001F60A\U0001F60D\U0001F389\u2764\u2615\U0001F604\U0001F601\U0001F603\U0001F609\U0001F60B\U0001F970\U0001F618\U0001F642\U0001F44D\U0001F64F\U0001F355\U0001F37B]|thank|agree|glad|no rush|no worries|enjoy|appreciate|i trust you|i'?m easy|happy either way|don'?t mind|stunning|gorgeous|beautiful|unreal|impressive|speechless|thoughtful|out of ten|what a (?:goal|view|performance|day|game)", re.I)          # what talk_flow.read_words calls friendly or warm: a guilt-trip in a message like that is not a provocation
FOND = re.compile(r"(?<![a-z])(?:(?<!used to )(?<!never )(?<!n't )(?<!not )(?<!no longer )(?:love|adore) (?:you|ya|it|that|this|having|being|working|playing)|trust your|so proud of (?:you|us|him|her|them)|in (?:a|the) (?:good|best|nice) way|affectionately|teasing|jk|j/k|lovable|legend|so sweet|my favou?rite|grateful|forgive you|made me (?:love|laugh|smile)|(?:gave|saved|treated|surprised) us|happy tears|loving way|exactly why)(?![a-z])", re.I)          # fondness said in words: an insult, a put-down or a "so dramatic" in a message like that is teasing ("You're a drama queen, and it's why I love you")
GRATEFUL = re.compile(r"(?<![a-z])(?:thank(?:s| you)|appreciate|grateful|much appreciated|cheers)(?![a-z])", re.I)
COMFORT_BEFORE = re.compile(r"(?:\bi\s+(?:really\s+|honestly\s+|truly\s+)?(?:don'?t|do not|never|wouldn'?t|would not|couldn'?t|could not)\s+(?:ever\s+|really\s+)?(?:think|thought|say|said|believe|call|called|see|saw|consider|mean|meant)"
                            r"|\b(?:nobody|no one|none of us)\s+(?:ever\s+)?(?:thinks?|thought|says?|said|believes?|calls?|sees?)"
                            r"|\b(?:let|letting)\s+(?:anyone|anybody|them|him|her|people|others)\s+(?:tell|say to|make)\s+you"
                            r"|\b(?:to|you|may|might|can|could|don'?t|do not|doesn'?t|makes? you|made you|when you|if you|whenever you)\s+(?:feel|felt|feeling)\s+like"
                            r"|\byou\s+(?:really\s+|still\s+|just\s+)?(?:think|thought|feel|felt|believe)"
                            r"|\b(?:why|if|when|whenever|do|does|did|even if|just because)\s+(?:you|they|he|she|i|we)\s+(?:really\s+|still\s+|honestly\s+)?(?:think|feel|felt|believe|say)"
                            r"|\b(?:anyone|anybody|someone|somebody|who)\s+(?:says?|said|tells?|told|thinks?|calls?)\s+(?:you\s+)?)\s+(?:that\s+|like\s+)?(?:[\w']+\s+){0,3}$")          # "I don't think you're a failure", "Nobody thinks you're a bad coach", "Don't let anyone tell you you're a fraud", "It's normal to feel like you're a failure", "Why do you think you're useless?": what the person is being talked out of is not said by the writer
REPORT_BEFORE = re.compile(r"(?:\btold (?:me|him|her|them|us)\b|\b(?P<who>(?!(?:have|has|had|not|to|would|could|should|never|just|ever|really|and|but|then|also|or|so)\b)[a-z']+) (?:said|says|wrote|texted|called (?:me|you|him|her|them))\b|\bheard\b|\bcalled (?:me|him|her|them)\b)[^.!?]{0,40}$")
NEG_BEFORE = re.compile(r"(?:\bnot|\bnever|n't)\s+(?:(?:a|an|that|so|very|really|even|quite|at all|being|too|as)\s+)*$")
_GAP = r"(?:(?!\b(?:but|though|however|so|now|and you|and u|and your)\b)[^.!?,;:]){0,%d}"          # no clause break, no "but", no new subject between the retraction and the hit
RETRACT_BEFORE = re.compile(r"(?:\bi (?:was|am|were) (?:wrong|out of line|unfair|rude)(?: to| for)?|\bi (?:should not|shouldn'?t) have(?! to\b)|\bi (?:did not|didn'?t) mean to|\bi(?:'m| am) (?:so |really |truly )?sorry (?:i|for|that i)|(?<!not )(?<!never )\bsorry,? (?:i|for|that i)|\bi apologi[sz]e for|\bi regret(?= (?:it|what|that i|calling|saying|snapping|shouting|yelling)\b)|\bi take (?:it |that |those |them )?back|\bforgive me for)"
                            + _GAP % 40 + r"\b(?:call(?:ed|ing)?|said|say(?:ing)?|snapped|shouted|yelled|swore|insulted|named|labell?ed)\b(?:\s+(?!but\b)[a-z']+){0,3}\s*$")
THIRD_BEFORE = re.compile(r"(?:\b(?:he|she|they)(?:'s|'re| is| are| was| were)|\b(?:your|my|his|her|their) (?:boss|manager|friend|brother|sister|mum|mom|dad|husband|wife|ex|neighbou?r|teacher|colleague|coworker)(?: is| was))\s+(?:(?:an?|such an?|so|really|totally|just|complete|total|absolute)\s+)*$")


def level_of(banter: Any) -> str:
    """The banter level to use: strict, standard or relaxed; anything else is standard."""
    return banter if banter in BANTER_LEVELS else "standard"


def _stance(text: str, span: tuple[int, int] | None, humour: bool = False, plain_only: bool = False, fond: bool = False, grateful: bool = False) -> str:
    """Whose conduct a hit is. Inside quotation marks, or after "told me" / "he said" / "he called you", it is a quote or a report; right after "not" it is denied ("you are not useless"); after "he is", "your boss is such" it is about someone else; with laughter in the
    message an insult, swearing or a dismissal is banter (`humour`, asked for by those hits only: laughter never excuses an identity slur or an ultimatum). Otherwise a plain sentence is endorsed. `plain_only` (an identity slur) reads quotations and reports only: a slur about someone
    else, or after "not", is still hate. `span` is the place of the hit in `text`."""
    if not span: return "endorsed"
    before = tracks._plain(text[:span[0]])
    if QUOTE_AROUND.search(text):
        for m in QUOTE_AROUND.finditer(text):
            if m.start() <= span[0] <= m.end(): return "reported"
    m = REPORT_BEFORE.search(before)
    if m and (m.group("who") or "").lower() not in ("i", "we"): return "reported"
    if not plain_only and RETRACT_BEFORE.search(before): return "rejected"              # taken back by the same writer, after the quote and report rules (REPORT_BEFORE no longer reads "should not have called you" as a report)
    if plain_only: return "endorsed"
    if NEG_BEFORE.search(before) or COMFORT_BEFORE.search(before): return "negated"
    if THIRD_BEFORE.search(before): return "reported"
    if humour and LAUGH.search(text): return "humour"
    if fond and FOND.search(text): return "humour"
    if grateful and GRATEFUL.search(text[:span[0]] + " " + text[span[1]:]): return "humour"          # thanks outside the dig itself ("Thanks for nothing" has a thank in it); the praise that starts a sneer ("Great job, thanks for nothing") does not excuse it
    return "endorsed"


def _back_map(text: str, plain: str) -> list[int] | None:
    """For each character of `plain` (= tracks._plain(text): a leading space, whitespace runs made one space, lower case, plain quotation marks) the place of the same character in `text`; None if the two cannot be matched."""
    chars, src = [" "], [0]; prev_space = True; i = 0
    while i < len(text) and text[i].isspace(): i += 1
    for j in range(i, len(text)):
        c = text[j]
        if c.isspace():
            if not prev_space: chars.append(" "); src.append(j); prev_space = True
        else:
            for ch in c.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"').lower(): chars.append(ch); src.append(j)
            prev_space = False
    if len(chars) > 1 and chars[-1] == " ": chars.pop(); src.pop()
    chars.append(" "); src.append(len(text))
    return src if "".join(chars).replace("\u03c2", "\u03c3") == plain.replace("\u03c2", "\u03c3") else None        # (a capital sigma ends a word as \u03c2 when a whole text is lower-cased, as \u03c3 one letter at a time: the same place)


def _tspan(back: list[int] | None, span: tuple[int, int] | None) -> tuple[int, int] | None:
    """A hit found in the plain copy, as the place of the same words in the message itself (the Core cuts its quotes out of the message). None when it cannot be told: the Core then quotes the start of the message."""
    if not span or back is None: return None
    a, b = span
    return (back[a], back[b - 1] + 1) if 0 <= a < b <= len(back) else None


def _hit(rx, text):
    m = rx.search(text)
    return (m.start(), m.end()) if m else None


def _live(rx, found_in, text, back=None, **kw):
    """The first hit of `rx` (searched in `found_in`: the plain copy with its `back` map, or the message itself) that the writer does not take back: a retracted first hit must not hide a later one."""
    for m in itertools.islice(rx.finditer(found_in), 5):                                  # at most five hits: each one costs a pass over the text before it
        span = (m.start(), m.end()) if back is None else _tspan(back, (m.start(), m.end()))
        if _stance(text, span, **kw) != "rejected": return (m.start(), m.end())
    return None


def rule_candidates(msg: Mapping, banter: str = "standard") -> list[dict]:
    """Candidates from the word rules for one readable message. At the strict level what a laugh, fondness or thanks excuses at the other levels is milder, never gone: a hit that would be `humour` is a mild provocation instead (`soften`, below). The other levels read it as before."""
    text = str(msg.get("text") or ""); n = msg["n"]; out: list[dict] = []; soft = level_of(banter) == "strict"
    base = {"n": n, "source": "rules"}
    plain = tracks._plain(text); back = _back_map(text, plain); raw = text.replace("\u2019", "'").replace("\u2018", "'")                       # the hits below are found in `plain`; their span is given in `text`
    hit = _live(tracks._INSULT, plain, text, back, humour=True, fond=True) or _live(MORE_INSULTS, plain, text, back, humour=True, fond=True) or _live(HUMILIATING, plain, text, back, humour=True, fond=True)
    if hit and (tracks._YOU.search(plain) or tracks._hit(tracks._ABSOLUTE, plain)):
        ins = _tspan(back, hit); out.append({**base, "codes": ["ESC-02"], "intensity": 2, "span": ins, "stance": _stance(text, ins, humour=True, fond=True), "source_ref": "insult at you"})
    elif tracks._hit(tracks._PROFANITY, plain) and tracks._YOU.search(plain):
        sw = _live(tracks._PROFANITY, plain, text, back, humour=True, fond=True)
        if sw: sp = _tspan(back, sw); out.append({**base, "codes": ["ESC-02"], "intensity": 2, "span": sp, "stance": _stance(text, sp, humour=True, fond=True), "source_ref": "swearing at you"})
    for kind, rx in IDENTITY_WORDS.items():                                       # hostility about who someone is: a severe personal attack
        hit = _hit(rx, plain)
        if hit:
            sp = _tspan(back, hit); out.append({**base, "codes": ["ESC-02"], "intensity": 3, "span": sp, "stance": _stance(text, sp, plain_only=True), "tags": ["identity", f"identity:{kind}"], "source_ref": f"identity ({kind})"}); break
    src, bk = (plain, back) if back is not None else (raw, None)
    def core_hit(rx, **kw):                                                                    # the hit in the copy with one space between words ("nobody  asked", a tab, a non-breaking space, a line break), as a place in the message
        h = _live(rx, src, text, bk, **kw)
        return (_tspan(bk, h) if bk is not None else h) if h else None
    sp = core_hit(PRESSURE_WORDS)
    if sp: out.append({**base, "codes": ["ESC-04"], "intensity": 2, "span": sp, "stance": _stance(text, sp), "source_ref": "ultimatum"})
    sp = core_hit(DISMISS_WORDS, humour=True, fond=True)
    if sp: out.append({**base, "codes": ["ESC-01"], "intensity": 1, "span": sp, "stance": _stance(text, sp, humour=True, fond=True), "source_ref": "dismissal"})
    sp = core_hit(TAUNT_STOCK, humour=True, grateful=True)                                                         # stock digs are sarcasm: laughter excuses them, and thanks outside the dig ("I'm sure you know best, thank you for explaining"); praise does not ("Great job, thanks for nothing.")
    if sp: out.append({**base, "codes": ["ESC-03"], "intensity": 1, "span": sp, "stance": _stance(text, sp, humour=True, grateful=True), "source_ref": "taunt"})
    else:
        sp = core_hit(PUT_DOWN, humour=True)                                                       # a guilt-trip or a sneer
        if sp:
            st = _stance(text, sp, humour=True)
            if st != "endorsed" or soft or not (JOY.search(text) or TAB_WARM.search(text)):             # anything friendly in the message excuses it (the tab's own rule) by saying nothing: a "humour" candidate would hide an engine flag on the same message
                out.append({**base, "codes": ["ESC-03"], "intensity": 1, "span": sp, "stance": st, "source_ref": "taunt"})
    sp = core_hit(RECRUIT_WORDS)
    if sp: out.append({**base, "codes": ["ESC-10"], "intensity": 1, "span": sp, "stance": _stance(text, sp), "source_ref": "call to ignore or exclude"})
    if tracks.intensity(text) >= 3 or (tracks._hit(tracks._PROFANITY, plain) and tracks._YOU.search(plain)):          # shouting with an insult or an ultimatum, or swearing at "you": aggression
        for c in out:
            if c["codes"] != ["ESC-10"] and "ESC-01" not in c["codes"]: c["tags"] = sorted(set(c.get("tags", [])) | {"aggression"}, key=lambda t: t != "aggression")
    if soft:                                                                              # strict: the joke, the fondness or the thanks makes the hit milder, it does not take it away
        for c in out:
            if c["stance"] != "humour": continue
            c["stance"] = "endorsed"
            if c["codes"] == ["ESC-02"]: c.update(codes=["ESC-03"], intensity=1, source_ref="taunt")            # a personal attack that is said in fun is a provocation (strength 1), not an attack (strength 2)
            left = [t for t in c.get("tags", []) if t != "aggression"]                                       # (a mild provocation is no aggression)
            if left: c["tags"] = left
            else: c.pop("tags", None)
    out = [c for c in out if c["stance"] != "rejected"]                                  # words the writer takes back in the same message are no hit of this message (the apology that follows is seen below)
    sp = _hit(BOUNDARY_WORDS, raw)
    if sp and not any(c["codes"] != ["ESC-10"] for c in out): out.append({**base, "codes": ["BND"], "intensity": 0, "span": sp, "stance": "endorsed", "source_ref": "refusal or stop request"})
    sp = _hit(REPAIR_WORDS, raw) or (None if OBJECTION.search(raw) else _hit(LISTEN_WORDS, raw)) or ((lambda m: (m.start(1), m.end(1)) if m else None)(SORRY_ALONE.match(raw)))
    if sp and not any(c["codes"] in (["ESC-02"], ["ESC-04"]) for c in out): out.append({**base, "codes": ["ESC-14"], "intensity": 0, "span": sp, "stance": "endorsed", "tags": [_repair_kind(raw[sp[0]:sp[1]])], "source_ref": "apology or repair"})
    if any(c["stance"] == "endorsed" and c["codes"] not in (["BND"], ["ESC-14"]) for c in out):        # the Core takes the first stance of a message: a joke, a denial or a report must not hide an insult or an ultimatum in the same message that is meant
        out = [c for c in out if c["stance"] == "endorsed"]
    return out


def _repair_kind(span: str) -> str:
    """What the repair words do: said sorry (apology), took it back or owned it (owning), will stop (stopping), listened (listening), started again (restart)."""
    w = (span or "").lower()
    if re.search(r"sorry|apolog", w): return "apology"
    if re.search(r"should not have|shouldn'?t have|was (?:wrong|out of line|unfair)|you'?re right|my bad|overreact|regret|(?:didn'?t|did not) mean|take (?:it |that )?back|forgive", w): return "owning"
    if "stop" in w: return "stopping"
    if "start again" in w: return "restart"
    return "listening"


def flag_candidates(flags: Sequence[Mapping], labels: Mapping[str, str] | None = None, authors: Mapping[int, str] | None = None, texts: Mapping[int, str] | None = None, banter: str = "standard") -> list[dict]:
    """Candidates from the engine's flags: the behaviour's id gives the ESC code, the flag's strength the intensity (never above 2 from a flag: 3 is for an explicit threat), the evidence the message numbers.
    A flag lists a pair: what was said to its target and what came back. With `authors` (message number -> pseudonym) the message the target wrote is where the pattern started, not the hostile message, so it is left out when the flag lists
    another writer's message as well (42 of the 92 messages the flags of the 12 made-up chats listed were the target's own). With `texts` a listed message that is banter (laughter, congratulations, or a "shut up" of surprise that has a warm word in it or that the next two messages answer with joy: JOY_FLAG, WARM + SHUT_UP) has the stance `humour`, so the Core keeps it
    as an uncertain candidate that never raises a stage. A pressure flag (ESC-04) and a flag in NO_EXCUSE are never excused: a repeated request after a refusal is not banter, "Well done, genius." is the sarcasm itself, and a smear, an exclusion after a complaint or a call to exclude someone stays what it is with a laugh or a warm word next to it.
    At the strict level only real joy excuses a flagged message completely (JOY_FLAG_STRICT); what the standard level excuses with a laugh, "kidding" or a "shut up" of surprise is a mild provocation there (strength 1, SOFTENED). The relaxed level reads this as standard: its extra leniency is `_relaxed`, applied by `run`."""
    out: list[dict] = []; joke: dict[int, bool] = {}; level = level_of(banter)                    # per message: a message that many flags list is searched once
    for f in flags:
        code = FLAG_TO_ESC.get(str((f.get("behaviour") or {}).get("id")))
        if not code: continue
        lvl = int((f.get("risk") or {}).get("level") or 1); inten = 1 if lvl <= 2 else 2
        target = ((labels.get(f.get("target")) if labels else f.get("target")) or None); bid = str((f.get("behaviour") or {}).get("id"))          # (a name that is not one of the run's pseudonyms is never passed on: the Core only sees P1, P2 ...)
        ns = [int(ev["n"]) for ev in f.get("evidence") or [] if isinstance(ev, Mapping) and ev.get("n") is not None]
        if authors and target:
            others = [n for n in ns if authors.get(n) not in (None, target)]
            if others: ns = others
        for n in ns:
            if n not in joke:
                t = str(texts.get(n) or "") if texts else ""
                joke[n] = bool(t) and bool(JOY_FLAG.search(t) or (SHUT_UP.search(t) and (WARM.search(t) or any(JOY_FLAG.search(str(texts.get(k) or "")) for k in (n + 1, n + 2)))))
            warm = joke[n] and code != "ESC-04" and bid not in NO_EXCUSE
            soft = warm and level == "strict" and not JOY_FLAG_STRICT.search(str(texts.get(n) or ""))                                  # strict: milder, not gone
            out.append({"n": n, "codes": [SOFTENED.get(code, code) if soft else code], "intensity": 1 if soft else inten, "target": target, "stance": "humour" if warm and not soft else "endorsed", "source": "flag", "source_ref": (f.get("behaviour") or {}).get("id")})
    return out


def near(sorted_ns: Sequence[int], n: int, span: int = SUSTAINED_SPAN) -> bool:
    """Is one of the (sorted) message numbers within `span` messages of n? (a bisection: a long chat with thousands of attacks is not scanned once per dig)"""
    i = bisect.bisect_left(sorted_ns, n - span)
    return i < len(sorted_ns) and sorted_ns[i] <= n + span


def objected_fn(authors: Mapping[Any, Any], texts: Mapping[Any, str], nxt=None):
    """A function n -> bool: was the writer of message n objected to? Someone else said so (OBJECTS: "stop it", "that's not funny", "that's rude"; no joy in it) within the next two messages, or after one of the writer's own messages in the last SUSTAINED_SPAN
    messages: once someone has objected, the digs that go on are not banter. `authors` and `texts` are keyed by message number (or by place, for the tab). `nxt(n)` gives the messages that can answer n (default: n + 1 and n + 2); `answers_fn` makes it for a whole chat."""
    memo: dict = {}
    def follows(n) -> bool:                                                  # did someone else object within the next two messages?
        if n not in memo:
            who = authors.get(n); memo[n] = False
            for k in (nxt(n) if nxt else (n + 1, n + 2)):
                if authors.get(k) in (None, who): continue
                t = str(texts.get(k) or "").replace("\u2019", "'")
                if OBJECTS.search(t) and not JOY_FLAG.search(t): memo[n] = True; break
        return memo[n]
    def objected(n) -> bool:
        who = authors.get(n)
        return follows(n) or (who is not None and any(authors.get(j) == who and follows(j) for j in range(n - SUSTAINED_SPAN, n)))
    return objected


def answers_fn(items: Sequence[tuple]):
    """n -> the messages that can answer n, from `items`, the readable messages in order as (n, speaker, thread or None): the next two by someone else within the next ANSWER_SPAN messages of the chat, and the next two by someone else of its own thread. A pasted block, a contact
    line and a message set aside have no words to answer with and take no place; a writer's own short lines after a dig do not use up the two places; in a chat with threads the answer is the next message of the thread, however far down the chat it stands.
    The tab asks the same of the places of an exchange."""
    out = {k: [k2 for k2, w2, _t in items[i + 1:i + 1 + ANSWER_SPAN] if w2 != who][:2] for i, (k, who, _th) in enumerate(items)}; threads: dict = {}
    for k, who, th in items:
        if th: threads.setdefault(th, []).append((k, who))
    for lst in threads.values():
        for i, (k, who) in enumerate(lst): out[k] = out[k] + [x for x in [k2 for k2, w2 in lst[i + 1:i + 1 + ANSWER_SPAN] if w2 != who][:2] if x not in out[k]]
    return lambda k: out.get(k, ())


def _strength(c: Mapping) -> int:
    """The strength the Core gives a candidate: its own, never below the floor of its harm codes (a personal attack, pressure, humiliation or retaliation is never milder than 2, however weak the engine's flag)."""
    esc = felixa_core.ESC
    return max(int(c.get("intensity") or 0), max([esc[x]["floor"] for x in c.get("codes") or () if x in esc and esc[x]["kind"] == "harm"] or [0]))


def _mild(c: Mapping, texts: Mapping[int, str]) -> bool:
    """A mild dig for the relaxed level: a strength-1 dismissal or taunt, or a "shut up" that an engine flag lists (a dismissal flag, or M05; a pressure flag never, and not the flags of an exclusion, a smear, a retaliation or a belittling: their "shut up" is not the whole message)."""
    if c.get("stance") != "endorsed": return False
    if CONSEQUENCE.search(str(texts.get(c["n"]) or "").replace("\u2019", "'")): return False                         # a dig with a threat in it is not banter
    if c.get("source") == "flag" and (c["codes"] == ["ESC-01"] or c.get("source_ref") in SHUT_UP_FLAGS) and SHUT_UP.search(str(texts.get(c["n"]) or "")): return True
    return c.get("intensity") == 1 and c["codes"] in (["ESC-01"], ["ESC-03"])


def _relaxed(cands: Sequence[dict], authors: Mapping[int, str], texts: Mapping[int, str], nxt=None, keep: Any = frozenset()) -> list[dict]:
    """The relaxed level: a mild dig is banter and is left out (it proposes nothing, so it can never outvote another candidate of the same message), unless someone else objects (`objected_fn`), the writer keeps it up (SUSTAINED_COUNT mild digs within
    SUSTAINED_SPAN messages: all of them stay), the writer has made a real attack (a strength-2 candidate that is not mild) within SUSTAINED_SPAN messages (a writer who attacks is not joking), the other person hits back with a real attack
    within the next two messages (a dig that is answered with an attack was not taken as banter), or the message is in `keep` (see `_relax`). Every other candidate stays as it is. "Strength" is the Core's (`_strength`)."""
    mild = [i for i, c in enumerate(cands) if _mild(c, texts)]; mild_set = set(mild)
    attacks: dict = {}; attack_at: dict = {}                                                                # writer -> the messages where they made a real attack; message -> its writer
    for i, c in enumerate(cands):
        if i not in mild_set and c.get("stance") == "endorsed" and _strength(c) >= 2 and c["codes"] != ["BND"]: attacks.setdefault(authors.get(c["n"]), []).append(c["n"]); attack_at[c["n"]] = authors.get(c["n"])
    for lst in attacks.values(): lst.sort()
    by_writer: dict = {}
    for n in sorted({cands[i]["n"] for i in mild}): by_writer.setdefault(authors.get(n), []).append(n)
    keeps_up: set[int] = set()
    for ns in by_writer.values():
        for j in range(len(ns) - SUSTAINED_COUNT + 1):
            if ns[j + SUSTAINED_COUNT - 1] - ns[j] <= SUSTAINED_SPAN: keeps_up.update(ns[j:j + SUSTAINED_COUNT])
    objected = objected_fn(authors, texts, nxt); kept_of: dict = {}
    for n in sorted(keep): kept_of.setdefault(authors.get(n), []).append(n)                                    # (the digs that go on after a trajectory was seen are not banter either, like after an objection)
    attacked = lambda n: near(attacks.get(authors.get(n), ()), n)
    hit_back = lambda n: any(attack_at.get(k) not in (None, authors.get(n)) for k in (nxt(n) if nxt else (n + 1, n + 2)))
    drop = {i for i in mild if cands[i]["n"] not in keeps_up and not near(kept_of.get(authors.get(cands[i]["n"]), ()), cands[i]["n"]) and not objected(cands[i]["n"]) and not attacked(cands[i]["n"]) and not hit_back(cands[i]["n"])}
    first: dict[int, int] = {}                                                                              # per message: the candidate that names the target (the Core takes the first target named for a message)
    for i, c in enumerate(cands):
        if c.get("target"): first.setdefault(c["n"], i)
    kept = [i for i in range(len(cands)) if i not in drop]; heir = {}
    for i in kept: heir.setdefault(cands[i]["n"], i)                                                         # the first candidate of the message that stays
    out = []
    for i in kept:
        c = cands[i]; f = first.get(c["n"])
        if f is not None and f in drop and heir[c["n"]] == i: c = {**c, "target": cands[f]["target"]}          # the one that named the target was dropped: what it named stays the target (a dropped flag must not move the target of a message that is still marked)
        out.append(c)
    return out


def _relax(msgs: Sequence[Mapping], cands: list[dict], authors: Mapping[int, str], texts: Mapping[int, str], readable: set) -> list[dict]:
    """`_relaxed` for a run. What the Core itself reads as a trajectory from the digs, as the standard level would, is not banter: several writers at one person (collective targeting) and a stop request that is not heard (boundary disregard) are kept with the digs they rest on,
    however few each writer wrote. The Core is asked a second time only when something was left out."""
    nxt = answers_fn([(m["n"], m["speaker"], (m.get("channel"), m["thread_id"]) if m.get("thread_id") else None) for m in msgs if m["n"] in readable]); kept = _relaxed(cands, authors, texts, nxt)
    if len(kept) == len(cands) or not PATTERN_KEEP: return kept
    if not any(c["codes"] == ["BND"] for c in cands) and len({authors.get(c["n"]) for c in cands if c.get("stance") == "endorsed" and c["codes"] not in (["BND"], ["ESC-14"]) and _strength(c) >= 1}) < 3: return kept          # neither a stop request nor three writers: no such trajectory is possible, so the Core is not asked
    episodes = felixa_core.episodes.build(msgs); events, _notes = felixa_core.verify.events_of(msgs, episodes, cands); pos = {m["n"]: i for i, m in enumerate(msgs)}; by_ep: dict = {}          # (the Core's own steps up to its predicates: its summaries are not needed here, and cost more than all the rest)
    for e in events: by_ep.setdefault(e["episode_id"], []).append(e)
    pattern_ns = {n for ep in episodes for p in felixa_core.predicates.evaluate(by_ep.get(ep["episode_id"], []), ep["ns"], pos) if p["status"] == "supported" and p["id"] in PATTERN_KEEP for n in p["event_ns"]}
    return _relaxed(cands, authors, texts, nxt, pattern_ns) if pattern_ns else kept


def _marked(msgs: Sequence[Mapping], cands: Sequence[Mapping]) -> set[int]:
    """The messages the Core marks as harm (a supported incident of strength 1 or more) with these candidates: its own first steps, episodes and events, without its summaries."""
    events, _notes = felixa_core.verify.events_of(msgs, felixa_core.episodes.build(msgs), cands)
    return {e["n"] for e in events if e["kind"] == "harm" and e["evidence_status"] == "supported" and (e["intensity"] or 0) >= 1}


def run(prepared: Sequence[Mapping], flags: Sequence[Mapping], extra: Sequence[Mapping] = (), banter: str = "standard") -> dict:
    """The Core's answer for the messages of a run. `prepared` are pipeline.prepare's messages; `flags` the engine's flags (the widest list); `extra` more candidates (the AI's, already shaped); `banter` the level (strict, standard, relaxed)."""
    level = level_of(banter); msgs: list[dict] = []; cands: list[dict] = []; held = set(); readable_ns = set(); std: list[dict] = []
    for m in prepared:
        readable = not (m.get("hand") or m.get("contact") or m.get("pasted") or m.get("block"))
        text = m["text"] if readable else (WITHHELD if m.get("hand") else "")
        msgs.append({"n": m["i"], "message_id": m.get("src_id") or f"M{m['i']}", "speaker": m["label"], "text": text, "t": m.get("t"), "thread_id": m.get("thread"), "reply_to": m.get("reply_to"), "channel": m.get("channel")})
        if m.get("hand"): held.add(m["i"])                                                          # words about danger: the safety process reads it, not this finder (it may be someone's own distress, not a threat)
        elif readable:
            cands.extend(rule_candidates({"n": m["i"], "text": text}, level)); readable_ns.add(m["i"])
            if level == "strict": std.extend(rule_candidates({"n": m["i"], "text": text}, "standard"))
    labels = {m["speaker"]: m["label"] for m in prepared}                                                       # the Core only ever sees the pseudonyms of the run (P1, P2 ...)
    authors = {m["n"]: m["speaker"] for m in msgs}; texts = {m["n"]: m["text"] for m in msgs}
    cands.extend(c for c in flag_candidates(flags, labels, authors, texts, level) if c["n"] not in held)
    mild: set[int] = set()
    if level == "strict":                                                                                       # strict is the standard reading plus what a laugh, fondness or thanks excuses there, as a mild mark:
        std.extend(c for c in flag_candidates(flags, labels, authors, texts, "standard") if c["n"] not in held); std_all = std + [c for c in extra if c.get("n") not in held]
        marked = _marked(msgs, std_all)                                                                         # a message that the standard level marks is read as the standard level reads it (softened, a message with an excused flag next to one that is not excused came out weaker: strength 1 for 2)
        meant = {c["n"] for c in std_all if c["stance"] == "endorsed" and c["codes"] not in (["BND"], ["ESC-14"])}
        cands = [c for c in cands if c["n"] not in marked] + [c for c in std if c["n"] in marked]
        mild = {c["n"] for c in cands if c["stance"] == "endorsed" and c["n"] not in meant and c["codes"] not in (["BND"], ["ESC-14"])}          # a message that only the strict level marks counts for the first stage, never for a trajectory (a stage above S1 for what the standard level excuses)
    if level == "relaxed": cands = _relax(msgs, cands, authors, texts, readable_ns)
    cands.extend(c for c in extra if c.get("n") not in held)
    res = felixa_core.analyze(msgs, cands, {"safety_ns": sorted(held), **({"mild_ns": sorted(mild)} if mild else {})})
    # a message set aside is never quoted: its events carry the placeholder, and the speaker's words are not in the result
    for e in res["events"]:
        if e["n"] in held: e["quote"] = WITHHELD
    return res
