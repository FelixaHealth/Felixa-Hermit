"""Talk flow: how a talk between people moved, message by message (the Disagreement tab of the Escalation page). It describes messages, never people. Nothing is stored. No model is called: word rules only, and they are
provisional and unvalidated (the result says so). It builds on what FELIXA Core already found for the run (`escalation_adapter.run`): the exchanges (episodes), the marked messages (harm, boundary, repair) and their stages.

What it adds for every readable message of an exchange:
  - the stance toward the message it answers: agrees, neutral or disagrees (word rules; a hostile reply counts as a disagreement; a message that answers nothing has none)
  - how it was said, in four bands: helpful (a question, a clarification, giving way, a compromise, a summing up, an apology), argument, off topic or policing, attack
  - the stage after the message: `stage` never goes down (the Core's stage so far), `stage_now` goes down by one for each repair after a hostile message (the Core's rule for cooling down: `analyze._deescalation`)
  - a forecast (low, rising, high) for the next few messages, from the last five, with the reasons in plain words. Disagreement alone never raises it: only how the messages were said and answered does
  - the turning points of the exchange: where the level first falls, the first answer in kind, the first repair
The banter level of the run (strict, standard or relaxed; contexts.py, escalation_adapter.py) sets how much friendly teasing counts: the Core's marks are made at that level (`escalation_adapter.run(banter=)`), and the digs this tab marks on its own follow it (`read_words`). Standard is the reading from before the setting existed.
A disagreement that stays at argument level and has nothing hostile marked in it (`calm_disagreement` in the result) is shown as "disagreement, nothing marked": stage S0, forecast low, nothing to offer. The page says what was found, never that all is well.

Privacy: speakers are the pseudonyms of the run (P1 ...). The words of a message appear only where the word rules found words in it (the Core's `quote`, put right and cut to whole words by `_quote_of`; the page shows it behind a reviewer-only click and closes it again
every time the tab opens); no words for a message that only an engine flag lists, none for a message set aside for the safety process, none where their place cannot be told. A message set aside by the hand-off screen, a pasted block and a contact line are not read and are not in
the result (only counted). Confidence is never a number.

What this is not: a diagnosis, a verdict on anyone, or a prediction about people. The forecast says how the last messages compare with the patterns that came before escalations in the made-up chats of the tests, nothing more."""
from __future__ import annotations

import hashlib
import logging
import re
import sys
from typing import Any, Mapping, Sequence

from . import escalation_adapter, tracks
from .felixa_core import CORE_VERSION, POLICY_VERSION
from .felixa_core.definitions import ESC, STAGES
from .felixa_core.verify import QUOTE_CHARS

log = logging.getLogger("ptb.talk_flow")
VERSION = "0.3.0-unvalidated"
STAGE_ORDER = ["S0", "S1", "S2", "S3", "S4"]
BANDS = ("Helpful", "Argument", "Off topic", "Attack")
MAX_SHOWN = 36                      # messages drawn for one exchange (a longer exchange shows the stretch around its peak)
MAX_EXCHANGES = 12
MIN_MESSAGES = 3                    # a talk needs three readable messages and two voices
LOOK_BACK = 5                       # messages the forecast looks at
FRAME_WORDS = {"endorsed": "Said directly", "quoted": "Quoted", "reported": "Reported", "rejected": "Said against", "negated": "Denied", "fiction": "Fiction", "humour": "Joke", "unknown": "Unclear"}
REPAIR_WORDS_BY_TAG = {"apology": "Apology", "owning": "Owning it", "stopping": "Promise to stop", "listening": "Listening", "restart": "Fresh start", "other": "Repair"}

# What could be offered, by the stage of the exchange now. Suggestions only: PTB sends nothing and writes no message. The page shows them; a person decides.
OFFERS = {
    "S0": [],
    "S1": [{"id": "writer_question", "for": "the writer, before sending", "title": "Ask a question first", "text": "Ask what the other person means, or say their point back in your words, before you answer it."}],
    "S2": [{"id": "group_summary", "for": "the group, after a first attack", "title": "A neutral summary", "text": "Say what is agreed and what is not, in a sentence each, and ask for the evidence behind the open point."},
           {"id": "writer_prompt", "for": "the writer, before sending", "title": "Aim at the point", "text": "A reply can name the point it disagrees with and give the reason, about the point and not the person."}],
    "S3": [{"id": "reviewer_queue", "for": "a reviewer", "title": "Look at this exchange", "text": "The messages behind the stage are listed. A reviewer reads them in Review."},
           {"id": "group_pause", "for": "the group", "title": "A pause", "text": "Suggest a pause, a short summary of what each person needs, or moving this to a call."}],
}
OFFERS["S4"] = OFFERS["S3"]


def _rx(*p: str) -> re.Pattern[str]:
    return re.compile(r"(?<![a-z0-9])(?:" + "|".join(p) + r")(?![a-z0-9])")


# ---- the word rules (on lower-cased text with the quotation marks made plain: tracks._plain). Every list is short on purpose; what they do not know is left as "neutral" or "argument", never guessed up.
DISAGREE = _rx(r"i (?:strongly |really )?disagree", r"i (?:don'?t|do not) (?:agree|think so|buy (?:it|that))", r"(?:that|this|it)(?:'s| is) (?:not true|not right|not correct|wrong|false|incorrect|nonsense|rubbish|a myth)", r"you(?:'re| are) (?:wrong|mistaken|missing the point)",
               r"no,? (?:that|this|it)", r"that(?:'s| is) not (?:what|how|true|right|ok|okay|fair|acceptable)", r"i (?:don'?t|do not) think (?:that|this|it)(?:'s| is) (?:right|true|correct|a good idea|fair)", r"i doubt (?:that|it)", r"(?:won|doesn|can)'?t work", r"not possible", r"not a good idea", r"i'?d rather",
               r"too (?:late|early|expensive|risky|slow|soon)",
               r"i (?:would not|wouldn'?t|don'?t|do not) (?:describe|say|put|word|phrase|call|characteri[sz]e) (?:it|that|this)(?=(?: (?:that|this) way\b| like (?:that|this)\b| as\b|\s*[.!?]|\s*$))", r"i (?:don'?t|do not) see (?:it|this|that|things) (?:that|this|your) way", r"i see (?:it|this|that|things) (?:differently|another way|otherwise)",
               r"i(?:'m| am) not (?:overreacting|over-reacting|lying(?! down| in| awake| on| around| there| here| low| back)|exaggerating|being (?:dramatic|sensitive|rude|difficult|unreasonable|aggressive)|too sensitive|the problem|your (?:punching bag|enemy|servant|assistant))",
               r"please (?:do not|don'?t) (?:decide (?:for|how|what|whether|if)|tell me (?:what|how|to|that i|i am|i'?m)|talk (?:to|down to|over|at) me|speak (?:to|down to|for) me|put words|blame me|assume (?:that )?i|twist my|lecture me|patroni[sz]e me|interrupt me|dismiss (?:me|my|what i)|ignore me|judge me|accuse me|push me|pressure me|treat me|compare me|mock me|laugh at me|threaten me|use that tone|call me (?:names|an? |that))",
               r"(?:do not|don'?t) (?:put|pin|lay) (?:this|that|it|the blame) on (?:me|us|him|her|them)", r"(?:do not|don'?t) blame (?:me|us|him|her|them)", r"(?:do not|don'?t) (?:talk|speak) to me like that",
               r"you (?:can ?not|can'?t|may not|must not|should not|shouldn'?t) (?:(?:just|simply) (?:leave|quit|walk away|walk out|ignore)(?=\s+(?:in the middle|halfway|on |us\b|me\b|them\b|him\b|her\b|the (?:team|group)|my |this\b|now\b|like that|from (?:this|it|us|me|them|him|her))|\s*[.!?,;]|\s*$)|(?:leave|quit|walk away|walk out) (?:in the middle|halfway|on (?:us|me|them|him|her|the team))|(?:talk(?: to)?|speak(?: to)?|treat|shout at|yell at) (?:me|us|them|him|her|people|others|customers|clients|staff|everyone|anyone|someone|a (?:person|customer|colleague)|[a-z]{2,12}) (?:like (?:that|this)|(?:that|this) way))",
               r"no offen[cs]e,? but", r"not to be rude,? but", r"i (?:have to |must |beg to |respectfully |politely )disagree")
DISAGREE_EVAL = _rx(r"that(?:'s| is| was) (?:not (?:funny|helpful|appropriate|professional|the case|accurate)|uncalled for|out of line|untrue|a lie)")          # a judgement: it counts as an objection to the message answered only where the writer is not siding with the person ("I'm so sorry", "I agree")
DISAGREE_WEAK = _rx(r"but", r"however", r"although", r"not really", r"i'?m not (?:sure|convinced)", r"actually")
AGREE = _rx(r"i agree", r"(?<!we )(?<!as )(?<!you )(?<!they )(?<!what )agreed", r"exactly", r"good point", r"fair (?:point|enough)", r"that makes sense", r"you(?:'re| are| were) (?:(?:absolutely|totally|completely|so|quite|entirely|exactly|100%|probably|very) )?right", r"you (?:may|might|could) be right", r"that(?:'s| is) (?:right|correct)(?! (?:next|around|behind|opposite|across|over|up|down|at|in|on|by|near|inside|outside|where|here|there|now|beside|under|above|below|after|before|between))", r"i (?:felt|feel|noticed|saw|thought|think|do|did|am|was|have|had)(?: it| so| that| the same)? too(?=\s*[.!,;]|\s*$)", r"i(?:'m| am) (?:really |so |very )?glad you (?:told|shared|said|came|asked)", r"i can live with (?:that|it)", r"sounds (?:good|fine|great)", r"that works", r"me too", r"same here", r"i (?:think|feel) the same", r"well said", r"true")
_OPENER = r"(?:(?:oh|ah|aha|hm+|mm+|mhm|uh|um|er|eh|aw+|well|so|and|but|then|also|haha+|lol|hey|hi|hello|alright|all right|cool|great|nice|perfect|totally|absolutely|obviously|honestly|definitely|of course|like i said|as i said)[ ,!.:;-]*|@\w+\s+|[a-z][a-z'-]*,\s*|[^\w\s]\s*)"          # what may stand before the yes: an interjection, a name and a comma, an emoji
AGREE_WEAK = re.compile(r"(?<![a-z0-9])(?:thanks?|thank you)(?![a-z0-9])|(?:^|[.!?]) ?" + _OPENER + r"{0,2}(?:yes|yeah|yep|sure|ok(?:ay)?|right)(?![a-z0-9'])|(?<![a-z0-9])for sure(?![a-z0-9])|,\s*(?:ok|okay|yes|yeah|sure|fine)\s*[.!]?\s*$")          # "Yes, ..." that answers; not "I just need one yes", not "all right then"
HOSTILE_QUESTION = _rx(r"what(?:'s| is) wrong with you", r"are you (?:stupid|dumb|crazy|serious|kidding|blind|deaf)", r"how (?:dare|stupid|dumb)", r"who (?:do you think|the hell|asked)", r"why (?:are you|do you) (?:always|never|so)")
POLICING = _rx(r"stop (?:changing|dodging|avoiding|deflecting) (?:the )?(?:subject|topic|question)", r"answer (?:the|my) question", r"that(?:'s| is) not (?:the|my) point", r"stay on (?:topic|point)", r"you always(?! know)", r"you never(?! (?:disappoint|fail|take a compliment|let me down))", r"you (?:just )?keep (?:doing|saying)",
               r"(?:here we go again|as usual|not this again|(?<!let's )(?<!lets )drop it|whatever|typical)(?=\s*[.!]|\s*$)")          # ("Let's drop it." is a proposal, often a peace offer)
SUMMING = _rx(r"(?:so|then|ok|okay) we (?:all |both )?agree", r"so we (?:are agreed|(?:'re|are) agreed)", r"to (?:sum up|recap|summari[sz]e)", r"in (?:short|summary)", r"let me (?:sum|recap)")
DIG = escalation_adapter.DIG                          # stock digs, guilt-trips and sarcasm: one list for the Core (a provocation of strength 1) and for this tab, so that they cannot disagree
PUT_DOWN = escalation_adapter.PUT_DOWN
SARCASTIC_THANKS = escalation_adapter.SARCASTIC_THANKS
SULK = _rx(r"fine[.,!]? do (?:what|whatever) you (?:want|like)(?!.{0,40}(?:i'?m easy|i don'?t mind|i trust you|happy either way|won'?t affect me|your call|not picky))")          # a sulk is this tab's own dig, not evidence for the Core (too often a plain yes); a friendly message (laughter, praise) is never one
SOME_OF_US = _rx(r"some of us (?:have (?:a lot|so much|too much|actual|real|jobs?|work to|things to|better|more important|deadlines?)|just|actually|really|work (?:for a living|hard|all day|late|weekends)|care|try|do|did|can'?t|didn'?t|don'?t)")          # "Some of us have a lot on our plate." ("Some of us are meeting at six" is an invitation; "Some of us have to leave at five, can we start at 9?" is a request, see NOT_A_DIG)
NOT_A_DIG = re.compile(r"\?|(?<![a-z])(?:let'?s|please|could we|can we|how about|what about|shall we|happy to|glad to|feel free|join us|come join|no pressure|welcome)(?![a-z])")          # a proposal, a question or an offer next to "some of us ..." is a subgroup speaking up, not a sneer
PER_MY_LAST = _rx(r"per my (?:last|previous|earlier) (?:message|email|e-mail|note|post|reply)")
PML_EDGE = re.compile(r"(?<![a-z])(?:need|needs|must|should|again|already|supposed|asked|requested|as (?:requested|stated|discussed|noted)|not|never|read)(?![a-z])")          # "Per my last message, the notes need the corrected format, not the screenshots." is a sneer; "Per my last email, I've attached the invoice." is office talk
ATTACHING = re.compile(r"attach|enclos|thank|cheers|regards|let me know|happy to help")
PML_BARE = re.compile(r"per my (?:last|previous|earlier) (?:message|email|e-mail|note|post|reply)\W*$")          # the sneer that stops right there: "Hi Sam, per my last email."
YOU_PEOPLE = re.compile(r"(?<![a-z0-9])you people (?:never(?! (?:fail|disappoint|let))|always(?! (?:bring|make|help|show|deliver|surprise|come|save|know|find|manage|amaze|cheer|brighten))|don'?t|do not|can'?t|cannot|won'?t|just|only|keep|think|all|have no|make (?:me|it)|ruin|expect|assume|act|talk|treat|are (?:all (?:the same|alike)|impossible|unbelievable|ridiculous|pathetic|hopeless|the worst|incompetent|useless|lazy|clueless)|need to (?:grow|learn|stop|get))(?![a-z0-9])")          # "You people never think of anyone else." ("Hey you people, dinner is ready!" and "You people are too kind" are not)
OF_COURSE_YOU = _rx(r"of course you did(?=\s*[.!]|\s*$)")
WHATEVER_OPEN = re.compile(r"(?:^\s*|[.!?]\s+)whatever(?=\s*,)(?!\s*,\s*(?:i'?m (?:easy|fine|happy|good|cool|flexible|open|up for)|i don'?t mind|works? for me|you (?:choose|pick|decide)|(?:it'?s|its) (?:all )?(?:good|fine|up to you)|your call|either|both|any\b|anything|no worries|(?:it )?doesn'?t matter|let'?s (?:just )?have fun|just kidding|i (?:love|trust)|no (?:problem|biggie)|(?:it|that)'?s (?:ok|okay)|we'?ll (?:figure|manage|make)|i'?ll (?:bring|take|do|have) (?:both|either)))")          # "Whatever, I'll do it myself." ("Whatever works for you", "Whatever, I'm easy" and "Whatever, it's all good" are not; a "Whatever." that ends a sentence is read as policing, as before)
JUST_SAYING = re.compile(r"[.!?]\s*just saying\W*$")
POSITIVE = re.compile(r"(?<![a-z])(?<!not )(?<!n't )(?<!never )(?:nice|nicest|lovely|pretty|cute|sweet|sweetest|kind|kindest|good|best|great|amazing|wonderful|awesome|adorable|handsome|clear|beautiful|gorgeous|smart|talented|deserve|welcome|spare|borrow|call me|well|stunning|funny|sharp|brave|strong|thoughtful|helpful|generous|you can (?:always )?(?:have|borrow|use|take|call|come|stay|join|text))(?![a-z])")          # "Your hair looks nice today. Just saying." is a compliment ("not nice" is not)
YEAH_RIGHT = re.compile(r"(?:^\s*|[.!?]\s+)yeah,? right\.?\s*$")          # "Yeah, right." alone: disbelief (it can also be a plain yes, so the Core does not read it; "Yeah, right!" is more often a yes)
NICE_TRY = re.compile(r"(?<![a-z0-9])nice try\W*$")
ALMOST = re.compile(r"(?<![a-z])(?:almost|nearly|close|next time|good effort|great effort|first (?:attempt|try)|keep (?:it )?up|keep trying|try again|you'?ll get it)(?![a-z])")          # "You almost had it. Nice try!" is encouragement
YOU_WORD = re.compile(r"(?<![a-z])(?:you|your|you're)(?![a-z])")


def _more_dig(plain: str) -> bool:
    """The plainer digs the tab reads on its own (a message with a friendly word is never one): "some of us ...", "per my last message", "you people ...", "of course you did", a "whatever," that dismisses, and a closing "just saying" or "nice try" said to someone. A phrase that is only quoted is not said."""
    if _outside_quotes(SOME_OF_US, plain) and not NOT_A_DIG.search(plain): return True
    if _outside_quotes(PER_MY_LAST, plain) and not ATTACHING.search(plain) and (PML_EDGE.search(plain) or PML_BARE.search(plain)): return True
    if _outside_quotes(YOU_PEOPLE, plain) or (_outside_quotes(OF_COURSE_YOU, plain) and "?" not in plain and not THANKS.search(plain)) or _outside_quotes(WHATEVER_OPEN, plain) or _outside_quotes(YEAH_RIGHT, plain): return True
    if not YOU_WORD.search(plain): return False
    return (_outside_quotes(JUST_SAYING, plain) and not POSITIVE.search(plain)) or (_outside_quotes(NICE_TRY, plain) and not ALMOST.search(plain))


_START = r"(?:^\s*|[.!?,;:]\s*)(?:(?:just|please|now|oh|ok|okay|so|and|then|well|hey|you|you should|will you|would you|can you|could you)\s+)*"
ORDER_DIG = re.compile(_START + r"(?:shut (?:up(?! and (?:take|dance|eat|ship|let me|just))|it(?! (?:down|off|behind|before|after|when|tight|properly|first|later|again))|your (?:mouth|face|trap))|(?:stay|keep) out of (?:it|this)(?!\s+(?:room|area|zone|section|part|folder|file|thread|channel|page|site|floor|building|lab|space|corner|month|week|one|kind|sort|type|discussion|debate|conversation|topic|code|budget)))(?![a-z0-9'])")          # "Shut up Viktor." / "Stay out of it." as a dig; a message with joy, surprise or a question is not read this way
SURPRISE = re.compile(r"(?<![a-z])(?:omg|oh my god|oh my gosh|no way|can'?t believe|congrat\w*|amazing|awesome|incredible|you won(?![a-z'])|wow|for real|kidding|joking|hilarious|love|cute|cutest|blush|insane|wild|can'?t even|making me|obsessed|dying|crying|screaming|literally|stop it|yay|jealous|the best|brilliant|fantastic|wonderful|sweet|angel|so (?:good|happy|exciting|proud)|you didn'?t|can'?t be|you got)(?![a-z])")
COMPROMISE = _rx(r"what if we", r"how about", r"we could", r"let'?s (?:try|do|go|meet|split|agree|pick|decide|pause|take a break)", r"middle ground", r"meet (?:you )?halfway", r"i can live with", r"i'?m (?:open|fine) (?:to|with)", r"one (?:option|way) is")
GIVE_WAY = _rx(r"fair point", r"good point", r"you(?:'re| are) right", r"i was wrong", r"i didn'?t (?:think of|realise|realize|know)", r"that(?:'s| is) fair", r"my mistake", r"i see your point", r"i hadn'?t thought", r"i stand corrected", r"you have a point")
CLARIFY = _rx(r"to clarify", r"what i (?:mean|meant)", r"i meant", r"let me (?:explain|clarify|rephrase)", r"in other words", r"i mean")
EVIDENCE = _rx(r"because", r"since", r"according to", r"data", r"numbers?", r"report", r"evidence", r"source", r"study", r"for (?:example|instance)")
FRIENDLY = re.compile(r"(?<![a-z])(?:congrat\w*|amazing|brilliant|awesome|great|wonderful|fantastic|love|proud|deserve\w*|well done|best|ha|haha+|lol|lmao)(?![a-z])|[\U0001F602\U0001F923\U0001F60A\U0001F60D\U0001F389\u2764]")
NEG_BEFORE = re.compile(r"(?:\b(?:not|never|cannot)\b|n't)\W+(?:[a-z']+\W+){0,3}$")
BUT = _rx(r"but(?! (?:yes|yeah|sure|ok|okay|fine|good|great|thanks?)\b)", r"however", r"although", r"though", r"still,")
OBJECT = _rx(r"but", r"however", r"whatever", r"though")
WORD = re.compile(r"[a-z0-9']+")


def _outside_quotes(rx: re.Pattern[str], plain: str) -> bool:
    """True when `rx` has a hit that is not inside quotation marks (the plain copy has straight ones): a put-down that a message only quotes ("Mum always says 'after all I've done for you'") is not said in it."""
    return any(plain.count('"', 0, m.start()) % 2 == 0 for m in rx.finditer(plain))


def _count(rx: re.Pattern[str], text: str, cap: int = 2, guard: bool = True) -> int:
    n = 0
    for m in rx.finditer(text):
        if guard and NEG_BEFORE.search(text[max(0, m.start() - 40):m.start()]): continue          # "I don't think you're wrong", "that's not true", "I'm not sure that works": a negation just before turns the words round
        n += 1
    return min(cap, n)


SIDING = re.compile(r"sorry|apolog|here for you|\bhug\b|deserve (?:so much )?better|i'?d be (?:upset|furious|angry|mad) too|hope you|are you (?:ok|okay|alright)|do you want to talk|holding up")          # a judgement next to sympathy or an apology takes the side of the person answered


DISAGREE_SOFT = _rx(r"i (?:can'?t|cannot|won'?t|will not),\s*[a-z]{2,12}[.,!]", r"i (?:can'?t|cannot|won'?t|will not) (?:do|make (?:it|that|this)|take|come|join|attend|finish|agree|accept|support|approve|manage|spare|afford|stay|give|send|be (?:there|able|available|coming)|go (?:to|there|on)|today|tonight|tomorrow|now|then)(?! (?:more|up|mad|long|much|again|how)\b)(?![^.!?]{0,15}\b(?:enough|without|again)\b)(?! it[,!]? (?:look|they|he|she|this|so)\b)(?! the cute)",
                    r"i'?m not (?:working(?!\s+(?:on|from|at|for)\b(?![^.!?]{0,40}\bwith (?:you|him|her|them)\b))(?![^.!?]{0,40}(?:\bso (?:i|we)\b|count me in|let'?s|i'?m free))|available|free|able to (?:come|make|join|attend|help|do|take|approve|commit|be|go|stay|meet|give|spare|manage|afford|send|speak|talk|call|promise)|up for|coming)", r"(?:the )?answer is (?:still |just )?(?:no|nope)(?! (?:problem|doubt|worries|idea)\b)", r"that'?s a (?:hard )?no(?![ -]?brainer)", r"i(?:'d| would) prefer [^.!?]{0,60}?(?:instead|rather)",
                    r"i (?:don'?t|do not) (?:love|like) (?:that|this|it|the idea|splitting|how|when|the way)(?![^.!?]{0,80}(?:are you (?:ok|okay|alright)|do you want|can i (?:help|call|bring)|hope you|get some rest|come over|want me to|everything (?:ok|okay|alright|fine)))",
                    r"(?:that|this|it)'?s not on (?:me|my side|us|him|her|them)(?=\s*[.!,;:)]|\s*$|\s+(?:and|but|so|because|since)\b)", r"not my (?:fault|job|problem|responsibility|side|call)", r"i never (?:said|agreed|promised|(?:told|asked) (?:you |him |her |them )?(?:to|for|that|it)\b|wanted (?:this|that|it|any of)|meant (?:that|it|this|any of))", r"i (?:didn'?t|did not) (?:say|touch|change|break|write|send|delete|take|start|ask for) (?:that|it|anything|this)(?! (?:personally|seriously|as an? |yet|lightly|badly|wrong|to heart)\b)(?!\s*,?\s*yet\b)",
                    r"(?<!i )(?<!we )(?:do not|don'?t) say that(?! to\b)", r"relax,? it'?s (?:just |only )?a joke", r"i (?:don'?t|do not) remember (?:saying|agreeing)", r"i (?:don'?t|do not) remember (?:that|it)(?=\s*[.!,;]|\s*$|\s+(?:and|but|so)\b)", r"(?:piling|ganging|jumping) on (?:me|him|her|them|us)",
                    r"as i (?:said|mentioned|told you) (?:on|last|before|earlier|already|yesterday|monday|tuesday|wednesday|thursday|friday)", r"i (?:said|told you) (?:that |so |it )?(?:on|last|before|earlier|already|yesterday)")          # a refusal, a preference put against another, a pushback on blame: said plainly, each is an objection to what was answered; a warm message ("I can't, 😂", "Don't say that, you're making me blush") is not read this way, nor are the idioms ("I can't agree more", "I can't stay mad at you", "I won't give up", "That's a no-brainer") or a problem report ("I'm not able to log in")
THANKS = re.compile(r"(?<![a-z])thank(?:s| you)(?![a-z])")
ENCOURAGE = re.compile(r"you(?:'ve| have) got this|you(?:'re| are) (?:a star|a legend|the best|amazing|awesome|great)|believe in you")          # "I told you earlier, you've got this!"
NO_WAY = _rx(r"no way(?![!?])")                                   # "There is no way that works." objects; "No way, congratulations!" does not
AGREE_OPEN = re.compile(r"^\s*(?:me too|same here|same|deal|sure|ok(?:ay)?|yes|yeah|yep|sounds (?:good|great|fine)|count me in|i'?m in|works for me|fine by me)(?![a-z0-9'])")
BUT_SELF = re.compile(r"(?<![a-z0-9])but (?:i|we|you owe|let'?s|can we|could we|maybe|only|just)(?![a-z0-9'])(?!\s+(?:think|feel|believe|refuse|won'?t|will not|can'?t|cannot|don'?t|do not|disagree|doubt|say|said|still|am not|would not|wouldn'?t)\b)")          # "Me too, but I have football until one": a condition on one's own yes is no objection; "but I think you are lying" and "but I refuse" are objections
AGREE_START = re.compile(r"^\W*deal(?![a-z0-9'?])(?!\s+(?:with|breaker)\b)")          # ("Deal with it." is a dismissal, not a yes)


def _disagree_count(plain: str) -> int:
    n = _count(DISAGREE, plain)
    warm = escalation_adapter.JOY.search(plain) or THANKS.search(plain) or ENCOURAGE.search(plain)          # (the plainer signs: "perfect" and "wow" can start an objection)
    if not warm: n = min(2, n + _count(DISAGREE_SOFT, plain))
    if not warm and not FRIENDLY.search(plain) and not SURPRISE.search(NO_WAY.sub(" ", plain)): n = min(2, n + _count(NO_WAY, plain))          # (SURPRISE has "no way" in it: look for the other signs of surprise, or this rule could never fire)
    if not _count(AGREE, plain) and not SIDING.search(plain) and not FRIENDLY.search(plain) and not (tracks._hit(tracks._EMPATHY, plain, guard=True) and not tracks._NOT_EMPATHY.search(plain)): n = min(2, n + _count(DISAGREE_EVAL, plain))
    return n


def _stance_score(plain: str) -> float:
    return _count(AGREE, plain) + (1 if AGREE_START.match(plain) else 0) + 0.5 * _count(AGREE_WEAK, plain) - _disagree_count(plain) - 0.5 * _count(DISAGREE_WEAK, plain, guard=False)


HARM_REFS = ("insult at you", "swearing at you", "ultimatum", "dismissal", "taunt", "call to ignore or exclude")          # what the adapter's word rules call a hostile hit (escalation_adapter.rule_candidates)


def _backed(ev: Mapping) -> bool:
    """True when words, not only an engine flag, mark harm in this message. A refusal or an apology found by the word rules is not hostility."""
    for s in ev.get("sources") or []:
        src, ref = s.get("source"), str(s.get("ref") or "")
        if src == "flag": continue
        if src == "rules" and not (ref in HARM_REFS or ref.startswith("identity")): continue
        return True
    return False


def read_words(text: str, ev: Mapping | None, has_target: bool, banter: str = "standard", objected: bool = False) -> dict:
    """What the words of one message do: {band 0 to 3, what, moves, stance}. `ev` is the Core's event for the message (or None). A marked message keeps the Core's reading (harm: attack or off topic by its strength; repair: helpful;
    boundary: a limit, an argument); the others are read by the word rules above. A hit inside a quote or a report (an uncertain event) is never an attack of this message.
    The banter level (escalation_adapter.BANTER_LEVELS) sets what the tab marks as a dig on its own: strict marks a dig even with a friendly word, a joy word or a surprise in the message; relaxed marks one only when `objected` (the other person objected
    in the next two messages); standard is the reading from before the setting existed. What the Core marked stays as the Core read it."""
    level = escalation_adapter.level_of(banter); plain = tracks._plain(text or ""); n_words = len(WORD.findall(plain)); moves: list[str] = []
    ev_ok = ev if ev and ev.get("evidence_status") in ("supported", "insufficient") else None           # "insufficient" is the same words said again by the same person: still said in this message (the Core counts it once for the stage)
    if ev_ok and ev_ok["kind"] == "harm" and not _backed(ev_ok):                                        # only an engine flag marks it: a flag points at a pattern across the messages it lists, not at the words of each one
        ev_ok = {**ev_ok, "kind": "boundary", "intensity": 0} if any(s.get("source") == "rules" and s.get("ref") == "refusal or stop request" for s in ev_ok.get("sources") or []) else None
    score = _stance_score(plain)
    if BUT.search(plain) and score > -0.5 and (_count(AGREE, plain) or _count(AGREE_WEAK, plain) or _count(GIVE_WAY, plain, 1)) and not (AGREE_OPEN.match(plain) and BUT_SELF.search(plain) and not _disagree_count(plain)): score = -0.5          # "True, but ...", "Good point, but ...": a concession followed by an objection ("Me too, but I have football until one" is not)
    if ev_ok and ev_ok["kind"] == "harm" and (ev_ok.get("intensity") or 0) >= 1:
        codes = ev_ok["codes"]; inten = int(ev_ok["intensity"])
        band = 3 if inten >= 2 else 2
        tags = ev_ok.get("tags") or []
        what = ("Hostility about who someone is" if any(t.startswith("identity") for t in tags) else "Humiliation" if "ESC-05" in codes else "Retaliation" if "ESC-07" in codes else "Pressure" if "ESC-04" in codes and "ESC-02" not in codes
                else "Attack on the person" if band == 3 else "Provoking" if "ESC-03" in codes else "Calling to exclude" if "ESC-10" in codes else "Dismissing")
        return {"band": band, "what": what, "moves": moves, "stance": "disagree" if has_target else "none"}
    if ev_ok and ev_ok["kind"] == "repair" and not OBJECT.search(plain):
        kinds = [t for t in (ev_ok.get("tags") or []) if t in REPAIR_WORDS_BY_TAG]
        return {"band": 0, "what": REPAIR_WORDS_BY_TAG[kinds[0] if kinds else "other"], "moves": ["repair"], "stance": "agree" if has_target else "none"}
    if ev_ok and ev_ok["kind"] == "boundary":
        return {"band": 1, "what": "Setting a limit", "moves": moves, "stance": "disagree" if has_target and score <= 0 else "neutral" if has_target else "none"}
    stance = "none" if not has_target else "agree" if score >= 0.5 else "disagree" if score <= -0.5 else "neutral"
    friendly = bool(FRIENDLY.search(plain))
    warm = friendly or bool(re.search(r"thank|agree|glad|no rush|no worries|enjoy|appreciate|i trust you|i'?m easy|happy either way|don'?t mind|stunning|gorgeous|beautiful|unreal|impressive|speechless|thoughtful|out of ten|what a (?:goal|view|performance|day|game)", plain))
    strict = level == "strict"; guard_f, guard_w = friendly and not strict, warm and not strict          # strict: a friendly word excuses no dig
    dig = DIG.search(plain) or SARCASTIC_THANKS.search(plain) or (not guard_f and _more_dig(plain)) or (not guard_w and (_outside_quotes(PUT_DOWN, plain) or _outside_quotes(SULK, plain) or (_outside_quotes(ORDER_DIG, plain) and "?" not in plain and (strict or not SURPRISE.search(plain)))))
    if dig and (level != "relaxed" or objected): return {"band": 2, "what": "A dig", "moves": moves, "stance": "disagree" if has_target else "none"}
    if HOSTILE_QUESTION.search(plain) and not friendly: return {"band": 2, "what": "Loaded question", "moves": moves, "stance": "disagree" if has_target else "none"}
    if POLICING.search(plain) and not friendly: return {"band": 2, "what": "Policing the talk", "moves": moves, "stance": "disagree" if has_target else "none"}
    question = "?" in plain
    for rx, move, what in ((SUMMING, "summing_up", "Summing up"), (COMPROMISE, "compromise", "Suggesting a compromise"), (GIVE_WAY, "giving_way", "Giving way"), (CLARIFY, "clarifying", "Clarification")):
        if (_count(rx, plain, 1) if rx is GIVE_WAY else rx.search(plain)): moves.append(move)          # "I don't think that's fair" does not give way
    if question: moves.append("question")
    if moves:
        order = ("summing_up", "compromise", "giving_way", "clarifying", "question"); first = next(m for m in order if m in moves)
        what = {"summing_up": "Summing up", "compromise": "Suggesting a compromise", "giving_way": "Giving way", "clarifying": "Clarification", "question": "Question"}[first]
        if first == "giving_way" and has_target and stance != "disagree": stance = "agree"
        return {"band": 0, "what": what, "moves": moves, "stance": stance}
    if has_target and stance == "agree" and n_words <= 8: return {"band": 0, "what": "Agreeing", "moves": ["agreeing"], "stance": stance}
    if n_words < 3: return {"band": 1, "what": "Short reply", "moves": moves, "stance": stance}
    if EVIDENCE.search(plain) or re.search(r"\d", plain): what = "Giving evidence"
    elif stance == "disagree": what = "Counterargument"
    else: what = "Stating a view"
    return {"band": 1, "what": what, "moves": moves, "stance": stance}


def _quote_of(ev: Mapping | None, text: str, queued: bool = False) -> str | None:
    """The words of a marked message to show behind the reviewer-only click: the words the word rules found (the Core's quote), widened to whole words. Never for a message set aside for the safety process (`queued`), never where only an engine flag marks the message (a flag points at
    a pattern across messages, not at words), and never where the Core had no place for the words and quoted the start of a long message instead. Only inside the same message."""
    if queued or not ev or ev.get("kind") not in ("harm", "boundary", "repair"): return None
    if not any(s.get("source") != "flag" for s in ev.get("sources") or []): return None
    q = str(ev.get("quote") or "")
    if not q.strip() or (q == text[:QUOTE_CHARS] and len(text) > QUOTE_CHARS): return None
    i = text.find(q)
    if i < 0: return None
    j = i + len(q)
    while i > 0 and text[i - 1].isalnum(): i -= 1
    while j < len(text) and text[j].isalnum(): j += 1
    return text[i:j].strip() or None


def _patterns(v: Any) -> list[re.Pattern]:
    if isinstance(v, re.Pattern): return [v]
    if isinstance(v, (list, tuple)): return [p for x in v for p in _patterns(x)]
    if isinstance(v, dict): return [p for k in sorted(v, key=str) for p in _patterns(v[k])]
    return []


def rules_id(banter: str = "standard") -> str:
    """A short id of the rules that make the reading: the word lists of this module and of the adapter, the four lists of `tracks` the adapter uses, the table that turns a flag into a kind of conduct, the versions of this reader and of the Core, and the Core's policy.
    A label file records it, so that labels made under other rules can be told from labels made under these. Change VERSION when the logic changes and no word list does (a threshold, a rule in code).
    The strict and relaxed levels add their own lists and version (and the level) to it: the standard level has the id it had before the setting existed, so labels made then still count as made under these rules."""
    level = escalation_adapter.level_of(banter)
    h = hashlib.sha256(f"{VERSION}|{CORE_VERSION}|{POLICY_VERSION}".encode()); skip = escalation_adapter.BANTER_ONLY if level == "standard" else frozenset()
    for mod in (sys.modules[__name__], escalation_adapter, tracks):
        names = sorted(vars(mod)) if mod is not tracks else ("_INSULT", "_PROFANITY", "_YOU", "_ABSOLUTE")
        for name in names:
            if mod is escalation_adapter and name in skip: continue
            for p in _patterns(vars(mod).get(name)): h.update(f"{mod.__name__}.{name}={p.pattern}/{p.flags}\n".encode())
    for k, v in sorted(escalation_adapter.FLAG_TO_ESC.items()): h.update(f"flag:{k}={v}\n".encode())
    for k in sorted(escalation_adapter.NO_EXCUSE): h.update(f"no-excuse:{k}\n".encode())                       # the flags a friendly word never excuses
    if level != "standard": h.update(f"banter:{level}:{escalation_adapter.BANTER_VERSION}:{escalation_adapter.SUSTAINED_COUNT}:{escalation_adapter.SUSTAINED_SPAN}:{','.join(escalation_adapter.PATTERN_KEEP)}:{','.join(sorted(escalation_adapter.SHUT_UP_FLAGS))}\n".encode())          # (the two lists of words that are not patterns are in the id too)
    return h.hexdigest()[:8]


def _safe_rules_id(banter: str = "standard") -> str:
    """The id of the rules, or "" if it cannot be made: the reading must never be lost because of it."""
    try: return rules_id(banter)
    except Exception as e:
        log.warning("talk flow: the id of the rules could not be made (%s)", type(e).__name__)
        return ""


def _idx(stage: str) -> int:
    return STAGE_ORDER.index(stage) if stage in STAGE_ORDER else 0


def _forecast(i: int, recs: Sequence[dict]) -> tuple[str, list[str]]:
    """Low, rising or high for the next few messages, from the last five (the current one included). Provisional. Disagreement is not in the sum: a long, polite disagreement stays low. The reasons come back in plain words."""
    last3, last5 = recs[max(0, i - 2): i + 1], recs[max(0, i - LOOK_BACK + 1): i + 1]
    why: list[str] = []; score = 0
    attacks = sum(1 for r in last3 if r["band"] == 3)
    if attacks: score += 2 * min(attacks, 2); why.append("an attack in the last three messages")
    offs = sum(1 for r in last3 if r["band"] == 2)
    if offs: score += min(offs, 2); why.append("off-topic or policing messages in the last three")
    cur = recs[i]; prev3 = recs[max(0, i - 3): i]
    if cur["band"] >= 2 and prev3 and all(r["band"] <= 1 for r in prev3):
        score += 1; why.append("the level just fell")
    kind = any(r["band"] >= 2 and r["answers_i"] is not None and recs[r["answers_i"]]["band"] >= 2 and recs[r["answers_i"]]["speaker"] != r["speaker"] for r in last5)
    if kind: score += 2; why.append("an attacking message was answered in kind")
    aim: dict = {}
    for r in last5:
        if r["band"] >= 2 and r["answers_i"] is not None: aim.setdefault(recs[r["answers_i"]]["speaker"], set()).add(r["speaker"])
    if any(len(v - {t}) >= 2 for t, v in aim.items()): score += 2; why.append("several messages from different senders were aimed at the same person")
    if i >= 5:
        now, before = sum(r["band"] for r in recs[i - 2: i + 1]) / 3, sum(r["band"] for r in recs[i - 5: i - 2]) / 3
        if now - before >= 0.7 and any(r["band"] >= 2 for r in last3): score += 1; why.append("the level is falling")
    if any(r["repair"] for r in recs[max(0, i - 1): i + 1]): score -= 3; why.append("a repair in the last two messages")
    elif any(r["band"] == 0 for r in last3) and score: score -= 1; why.append("a helpful move in the last three")
    score = max(0, score)
    return ("high" if score >= 6 else "rising" if score >= 3 else "low"), (why if score else [])


def _turning_points(recs: Sequence[dict]) -> list[dict]:
    out: list[dict] = []; seen_fall = seen_kind = seen_repair = False; hostile_seen = False
    for i, r in enumerate(recs):
        if r["band"] >= 2: hostile_seen = True
        if not seen_fall and r["band"] >= 2 and i > 0 and recs[i - 1]["band"] <= 1:
            seen_fall = True; out.append({"kind": "falls", "n": r["n"]})
        if not seen_kind and r["band"] >= 2 and r["answers_i"] is not None and recs[r["answers_i"]]["band"] >= 2 and recs[r["answers_i"]]["speaker"] != r["speaker"]:
            seen_kind = True; out.append({"kind": "kind", "n": r["n"]})
        if not seen_repair and r["repair"] and hostile_seen:
            seen_repair = True; out.append({"kind": "repair", "n": r["n"]})
    return out


def _exchange(ep: Mapping, by_n: Mapping[int, Mapping], ev_by_n: Mapping[int, Mapping], id_to_n: Mapping[str, int], queued: frozenset | set = frozenset(), banter: str = "standard") -> dict | None:
    seq = [by_n[n] for n in ep["ns"] if n in by_n]
    readable = [m for m in seq if not (m.get("hand") or m.get("contact") or m.get("pasted") or m.get("block"))]
    if len(readable) < MIN_MESSAGES or len({m["label"] for m in readable}) < 2: return None
    level = escalation_adapter.level_of(banter); objected: dict[int, bool] = {}
    if level == "relaxed":                                                                                  # a dig is marked here only when it was not banter: the other person objected (or hit back with a real attack) in the next two messages of the exchange, or the writer has made a real attack within ten, or keeps it up (the same questions the Core asks)
        who = {k: m["label"] for k, m in enumerate(readable)}; nxt = escalation_adapter.answers_fn([(k, m["label"], None) for k, m in enumerate(readable)]); fn = escalation_adapter.objected_fn(who, {k: m["text"] for k, m in enumerate(readable)}, nxt)
        real = {k for k, m in enumerate(readable) if (ev_by_n.get(m["i"]) or {}).get("kind") == "harm" and (ev_by_n.get(m["i"]) or {}).get("evidence_status") == "supported" and ((ev_by_n.get(m["i"]) or {}).get("intensity") or 0) >= 2}
        real_of: dict = {}                                                                                  # writer -> the places of their real attacks, in order
        for k in sorted(real): real_of.setdefault(who[k], []).append(k)
        digs: dict = {}                                                                                     # writer -> the places of the digs the tab reads on its own (no Core event: "some of us ...", "per my last email"); three within ten are not banter
        for k, m in enumerate(readable):
            if ev_by_n.get(m["i"]) is None and read_words(m["text"], None, True, "standard")["what"] == "A dig": digs.setdefault(who[k], []).append(k)
        keeps_up: set[int] = set(); count, span = escalation_adapter.SUSTAINED_COUNT, escalation_adapter.SUSTAINED_SPAN
        for ks in digs.values():
            for j in range(len(ks) - count + 1):
                if ks[j + count - 1] - ks[j] <= span: keeps_up.update(ks[j:j + count])
        objected = {k: fn(k) or k in keeps_up or any(j in real for j in nxt(k)) or escalation_adapter.near(real_of.get(who[k], ()), k, span) for k in range(len(readable))}
    set_aside = sum(1 for m in seq if m.get("hand")); pos = {m["i"]: k for k, m in enumerate(readable)}
    peak_at = {x["n"]: x["stage"] for x in ep.get("stage_timeline") or []}
    recs: list[dict] = []; stage = "S0"; seen_harm = False; last_int = since = 0; base = 0; now_idx = 0; run_start = 0      # run_start: where the run of messages by the current writer began (the message before it is the last one by someone else)
    for k, m in enumerate(readable):
        n = m["i"]; ev = ev_by_n.get(n)
        answers_i = basis = None
        rp = m.get("reply_to")
        if rp and rp in id_to_n and id_to_n[rp] in pos and pos[id_to_n[rp]] < k and readable[pos[id_to_n[rp]]]["label"] != m["label"]: answers_i, basis = pos[id_to_n[rp]], "reply"
        if k and readable[k - 1]["label"] != m["label"]: run_start = k
        if answers_i is None and run_start > 0: answers_i, basis = run_start - 1, "previous_speaker"
        rd = read_words(m["text"], ev, answers_i is not None, level, objected.get(k, False))
        if ev and ev["n"] in peak_at: stage = peak_at[ev["n"]]
        ev_ok = ev if ev and ev.get("evidence_status") == "supported" else None
        if ev_ok and ev_ok["kind"] == "harm" and (ev_ok.get("intensity") or 0) >= 1:
            seen_harm = True; last_int = int(ev_ok["intensity"]); since = 0; base = _idx(stage); now_idx = base
        elif ev_ok and ev_ok["kind"] == "repair" and "repair" in rd["moves"] and seen_harm:
            since += 1; cooled = max(0, last_int - since); now_idx = 0 if cooled == 0 else max(1, base - since)          # (not `level`: that is the banter level, read_words gets it for every message)
        codes = [f"{c} {ESC[c]['name']}" for c in (ev["codes"] if ev else []) if c in ESC]
        quote = _quote_of(ev, str(m.get("text") or ""), queued=n in queued)
        recs.append({"n": n, "speaker": m["label"], "t": m.get("t"), "answers_i": answers_i, "answers": readable[answers_i]["i"] if answers_i is not None else None, "answers_speaker": readable[answers_i]["label"] if answers_i is not None else None,
                     "answers_basis": basis, "stance": rd["stance"], "band": rd["band"], "what": rd["what"], "moves": rd["moves"], "codes": codes, "frame": FRAME_WORDS.get((ev or {}).get("stance") or "endorsed", "Said directly"),
                     "stage": stage, "stage_now": STAGE_ORDER[now_idx], "repair": bool(ev_ok and ev_ok["kind"] == "repair" and "repair" in rd["moves"] and seen_harm), "quote": quote,
                     "flagged": any(s.get("source") == "flag" for s in (ev or {}).get("sources") or []), "firm": bool(_disagree_count(tracks._plain(str(m.get("text") or ""))))})
    for i, r in enumerate(recs): r["forecast"], r["forecast_why"] = _forecast(i, recs)
    turning = _turning_points(recs)
    for t in turning:
        for r in recs:
            if r["n"] == t["n"]: r.setdefault("turning", []).append(t["kind"])
    peak_i = max(range(len(recs)), key=lambda i: (_idx(recs[i]["stage"]), recs[i]["band"], -i)); total = len(recs)
    lo = 0 if total <= MAX_SHOWN else min(max(0, peak_i - 12), total - MAX_SHOWN); shown = recs[lo: lo + MAX_SHOWN]
    base_i = lo; before = recs[:lo]
    out_msgs = []
    for r in shown:
        o = {k: v for k, v in r.items() if k not in ("answers_i", "repair", "firm")}
        o["answers_in_view"] = r["answers_i"] is not None and r["answers_i"] >= base_i
        o.setdefault("turning", [])
        out_msgs.append(o)
    harm_ns = [m["i"] for m in readable if (ev_by_n.get(m["i"]) or {}).get("kind") == "harm" and (ev_by_n.get(m["i"]) or {}).get("evidence_status") == "supported" and ((ev_by_n.get(m["i"]) or {}).get("intensity") or 0) >= 1]
    replies = [r for r in recs if r["answers_i"] is not None]
    summary = {"messages": total, "replies": len(replies), "disagreeing": sum(1 for r in replies if r["stance"] == "disagree"), "agreeing": sum(1 for r in replies if r["stance"] == "agree"), "helpful": sum(1 for r in recs if r["band"] == 0),
               "highest_stage": max((r["stage"] for r in recs), key=_idx), "highest_now": max((r["stage_now"] for r in recs), key=_idx), "resolved": bool((ep.get("deescalation") or {}).get("resolved")),
               "turning_points": len(turning), "set_aside": set_aside}
    summary["calm_disagreement"] = (any(r["firm"] and r["stance"] == "disagree" for r in replies) or summary["disagreeing"] >= 2) and summary["highest_stage"] == "S0" and all(r["band"] <= 1 for r in recs)
    limits = list(dict.fromkeys(ep.get("limitations") or []))
    if any(r["answers_basis"] == "previous_speaker" for r in recs): limits.append("Where a message has no reply link, it is read as an answer to the message before it from another person. That is a guess.")
    fp = hashlib.sha256("\n".join(f"{m['i']}|{m['label']}|{m['text']}" for m in readable).encode("utf-8", "replace")).hexdigest()[:12]            # a fingerprint of the messages, not their words: it tells two chats that read alike apart (the labelling step in Review keys its questions on it)
    return {"episode_id": ep["episode_id"], "fp": fp, "link_basis": ep.get("link_basis"), "ns": [r["n"] for r in recs], "window": {"from_n": shown[0]["n"], "to_n": shown[-1]["n"], "total": total, "shown": len(shown), "before": {"replies": sum(1 for r in before if r["answers_i"] is not None), "disagreeing": sum(1 for r in before if r["answers_i"] is not None and r["stance"] == "disagree"), "helpful": sum(1 for r in before if r["band"] == 0)}}, "messages": out_msgs, "turning_points": turning,
            "harm_ns": harm_ns, "summary": summary, "limitations": limits, "confidence_status": "unassessed", "review_status": "not_reviewed"}


def run(prepared: Sequence[Mapping], esc: Mapping | None, banter: str = "standard") -> dict | None:
    """The talk flow of a run. `prepared` are pipeline.prepare's messages; `esc` is the Core's answer for the same run (escalation_adapter.run, made with the same `banter` level). None when there is no Core answer."""
    if not esc or not isinstance(esc.get("episodes"), list): return None
    level = escalation_adapter.level_of(banter)
    by_n = {m["i"]: m for m in prepared}; id_to_n = {m["src_id"]: m["i"] for m in prepared if m.get("src_id")}
    ev_by_n = {e["n"]: e for e in esc.get("events") or []}
    queued = {int(s["n"]) for s in esc.get("safety_queue") or [] if isinstance(s, Mapping) and s.get("n") is not None}              # set aside for the safety process: their words are not shown here (as on the Escalation tab)
    found = [x for x in (_exchange(ep, by_n, ev_by_n, id_to_n, queued, level) for ep in esc["episodes"]) if x]
    found.sort(key=lambda x: (-_idx(x["summary"]["highest_stage"]), x["ns"][0], x["episode_id"]))                                      # the order of the Escalation tab and of Review (stage, then where the exchange starts), so the twelve shown are the twelve Review lists
    exs = found[:MAX_EXCHANGES]
    sm = {"found": len(found), "left_out": len(found) - len(exs), "exchanges": len(exs), "heated": sum(1 for x in exs if _idx(x["summary"]["highest_stage"]) >= 2), "calm_disagreements": sum(1 for x in exs if x["summary"]["calm_disagreement"]), "set_aside": sum(x["summary"]["set_aside"] for x in exs)}
    return {"version": VERSION, "banter": level, "rules": _safe_rules_id(level), "bands": list(BANDS), "stages": dict(STAGES), "offers": OFFERS, "exchanges": exs, "summary": sm,
            "notes": ["Stance, how a message was said and the forecast are read by word rules. They are provisional and not validated.", "Only a message marked by the word rules has its words in this result, and none that was set aside for the safety process. Messages set aside, pasted blocks and contact lines are not read."]}


def run_safe(prepared: Sequence[Mapping], esc: Mapping | None, banter: str = "standard") -> dict | None:
    """`run`, but it never stops a run: if it fails the page says it was not read, and the log holds the error type, never text."""
    try: return run(prepared, esc, banter)
    except Exception as e:                                                                                      # noqa: BLE001
        log.error("talk flow failed: %s", type(e).__name__); return None
