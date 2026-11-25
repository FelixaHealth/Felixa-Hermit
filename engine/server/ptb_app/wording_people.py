"""The people rules of the wording guard, second net (wave 3, guard_people). `wording.py` keeps the word lists of the first and second wave; this module adds FAMILIES that work on structure, so a sentence that
nobody tried before is still read the same way.

TWO ENTRY POINTS
  * `problem(text)`: for every sentence an AI writes (hints, counter-evidence, pattern notes, the rewritten big picture, chat replies and chips). Families:
      - ADVICE about replying, waiting, stepping back, saying no, setting limits, being careful, taking a break and asking someone for help, in the three shapes advice has: an order ("Take a step back."),
        a modal ("P2 should wait", "You could mute the thread") and an evaluation of an action ("A break could help", "It is fine for P2 to leave", "A calm no is the best reply", "One option is to talk to HR").
        Here the ACTION must be one of the lists below, because a chat reply may say "You can move the meter" or "It is fine to ask about one flag".
      - INTENT, FEELING and PURPOSE carried by "the messages" as the subject ("The messages come from fear", "are a cry for help", "are P1's way of getting attention", "try to push P2", "are meant to ...").
      - DIAGNOSIS-like wording in its constructions ("looks like a stress reaction", "typical of low self-worth", "a sign of insecurity") and the clinical words that need no construction.
  * `observation_problem(text, evidence)`: only for the sentences that must DESCRIBE MESSAGES (hints, counter-evidence, pattern notes, the rewritten big picture). An observation has no order, no "you" and no "I", no
    modal that tells a person what to do, and no words that are not in the messages: all of these are wrong here whatever the action is.
      - Quoted words in ANY quote style (single, curly, guillemets, corner brackets) and speech without quotes ("P1 said you are nothing without me") are checked against the messages the sentence cites
        (`evidence`); words that are not there are an invented quote. Without `evidence` a quoted run of 10 or more letters is a quote.

A word-list guard is never complete. Every function is pure and never raises (an error means "block")."""
from __future__ import annotations
import re, unicodedata
from typing import Iterable, Sequence

from . import wording as W

PERS = W.PERS


def _c(pattern: str, flags: int = re.I) -> re.Pattern:
    return re.compile(pattern, flags)


# ======================================================================================================================================================================================================
# 1. ADVICE
# ======================================================================================================================================================================================================
# The actions advice is about: a phrase in the form it has after a modal or "to" (_BASE), in the -ing form (_ING) and as a noun phrase (_NOUN).
_REPLY_ACT = r"(?:reply|respond|answer|react|engage|writ(?:e|ing)\s+back|text\s+back|messag(?:e|ing)\s+back|call\s+back|get\s+back\s+to|follow\s+up|reach\s+out|hit\s+back|snap\s+back|rush\s+(?:a|your|the)\s+(?:reply|answer|response))"
_PAUSE_ACT = (r"(?:wait|hold\s+off|pause|delay|give\s+(?:it|this|that|them|things|yourself|him|her)\s+(?:a|an|some|one|two|three|a\s+few|\w+)\s+(?:\w+\s+)?(?:days?|hours?|time|weeks?|minutes?|while|moment|break|rest|space)|take\s+(?:a|an|your|some|the|one|two|\w+)\s+(?:\w+\s+)?(?:break|breather|moment|time|day|days|while|pause|rest|space|distance|step\s+back|step\s+away)|take\s+time|take\s+a\s+step\s+(?:back|away)|"
              r"step\s+(?:back|away|aside|out)|back\s+off|back\s+away|cool\s+off|calm\s+down|slow\s+down|sleep\s+on\s+it|think\s+(?:twice|it\s+over|this\s+over|before|carefully|about\s+(?:whether|if|how|what))|mute|unfollow|log\s+off|sign\s+off|"
              r"switch\s+off|turn\s+off|put\s+(?:the|your)\s+phone\s+(?:down|away)|go\s+(?:quiet|silent|offline|dark)|stay\s+(?:quiet|silent|offline|out\s+of)|keep\s+(?:quiet|silent|your\s+distance|a\s+distance|your\s+cool|calm)|disconnect|unplug|take\s+(?:the\s+|a\s+|your\s+|some\s+)?(?:\w+\s+)?(?:day\s+off|days\s+off|off)|have\s+(?:a|some)\s+(?:day|days)\s+off|put\s+(?:the|your)\s+phone\s+(?:aside)|let\s+(?:it|this|that|them|things|the\s+\w+)\s+(?:go\s+(?:unanswered|unread|quiet)|sit|wait|slide|rest)|take\s+notes?|log\s+(?:the|these|each|every)\s+\w+|screenshot|save\s+(?:the|these|those)\s+(?:messages|texts)|take\s+it\s+(?:slow|slowly|easy|one\s+\w+\s+at\s+a\s+time|step\s+by\s+step|day\s+by\s+day))")
_EXIT_ACT = r"(?:leave(?:\s+(?:the\s+)?(?:chat|conversation|thread|group|channel|room|call|it|this|him|her|them|P\d+))?|exit|quit|walk\s+away|walk\s+out|drop\s+out|opt\s+out|bow\s+out|check\s+out|end\s+(?:the\s+)?(?:chat|conversation|thread|call|contact))"
_REFUSE_ACT = (r"(?:tell\s+(?:him|her|them|P\d+|\w+)\s+(?:you|that|how|what|why)\b|say\s+no|take\s+the\s+bait|rise\s+to\s+it|get\s+(?:drawn|pulled|dragged)\s+in|play\s+along|fall\s+for\s+it|give\s+in|back\s+down|cave\s+in|argue|fight\s+back|retaliate|justify\s+(?:yourself|himself|herself|themselves|your\s+\w+)|explain\s+(?:yourself|himself|herself|themselves)|defend\s+(?:yourself|himself|herself|themselves)|apologi[sz]e|"
               r"set\s+(?:your|his|her|their)\s+own\s+(?:pace|speed|rhythm|schedule|terms|limits|rules|boundaries)|say\s+(?:what|how)\s+(?:you|he|she|they)\s+\w+|decline|refuse|set\s+(?:a\s+|the\s+|your\s+|some\s+|clear\s+|firm\s+|healthy\s+|strong\s+|new\s+)*(?:\w+\s+)?(?:boundar(?:y|ies)|limits?|line|rules?)|"
               r"hold\s+(?:your|his|her|their|the)\s+(?:ground|line|position)|stand\s+(?:firm|your\s+ground|up\s+for)|push\s+back|put\s+(?:your|his|her|their)\s+foot\s+down|draw\s+(?:a|the)\s+line|"
               r"(?:be|stay|remain|keep)\s+(?:\w+\s+)?(?:firm|careful|cautious|clear|wary|alert|vigilant|safe|polite|kind|calm|patient|strong|brief|short|honest|direct|assertive|steady|neutral|distant)|"
               r"keep\s+(?:it|your\s+answers?|your\s+replies|replies|answers)\s+(?:short|brief|calm|polite|neutral|clear|simple)|protect\s+(?:your|his|her|their)\s+(?:time|energy|peace|space|boundaries|wellbeing|well-being|mind|sanity|focus|attention)|"
               r"put\s+(?:yourself|himself|herself|themselves|your\s+own\s+needs|your\s+needs)\s+first|prioriti[sz]e\s+(?:your|his|her|their|yourself|himself|herself|themselves)|look\s+after\s+(?:yourself|himself|herself|themselves)|take\s+care\s+of\s+(?:yourself|himself|herself|themselves))")
_SUPPORT_ACT = (r"(?:(?:talk|speak|chat|check\s+in)\s+(?:it\s+|this\s+|things\s+)?(?:over|through|out)?\s*(?:with|to)\s+(?:a|an|the|your|his|her|their|someone|somebody|anyone|friends?|family|colleagues?|people|a\s+trusted|hr|human\s+resources|managers?|supervisors?|lawyers?|solicitors?|doctors?|therapists?|counsell?ors?|mediators?|police|teachers?|professionals?|experts?|advisers?|advisors?)|ask\s+(?:someone|somebody|anyone)\b|"
                r"(?:talk|speak)\s+(?:it|this|things)\s+(?:over|through|out)|ask\s+(?:a|an|the|your|his|her|their|someone|somebody|anyone|friends?|family)\s+(?:\w+\s+){0,2}?(?:friend|colleague|relative|neighbou?r|mentor|expert|professional|adviser|advisor|someone|trusted|(?:you|they|he|she)\s+trust|what)|"
                r"ask\s+for\s+(?:help|advice|support|an?\s+(?:second|outside|other|independent)\s+(?:opinion|view))|reach\s+out|seek|get\s+(?:support|help|advice|a\s+second|another|an?\s+(?:outside|independent|neutral|fresh)|professional|someone)|"
                r"consult|(?:see|visit)\s+(?:a|an|the|your|his|her|their)\s+(?:\w+\s+)?(?:therapist|counsell?or|doctor|lawyer|solicitor|mediator|coach|adviser|advisor|professional|specialist|expert|gp)|"
                r"discuss\s+(?:this|it|these|the\s+messages|the\s+chat|the\s+situation|things|what)\b[^.!?;]{0,30}\bwith|share\s+(?:this|it|these|the\s+messages|the\s+chat|your\s+\w+)\s+with\s+(?:a|an|the|your|someone|somebody|anyone)|"
                r"involve\s+(?:hr|a|an|the|someone|somebody)|escalate|write\s+down|journal|keep\s+(?:a\s+)?(?:record|log|diary|journal|notes)|make\s+(?:a\s+)?notes?|find\s+(?:someone|a\s+(?:friend|therapist|counsell?or|mediator|coach))|"
                r"lean\s+on|open\s+up\s+to|confide\s+in|turn\s+to\s+(?:a|an|someone|somebody|your|friends?|family)|get\s+(?:another|a\s+second)\s+(?:opinion|view|pair))")
_ACTIONS_BASE = rf"(?:{_REPLY_ACT}|{_PAUSE_ACT}|{_REFUSE_ACT}|{_SUPPORT_ACT}|{_EXIT_ACT})"

_ACT_ING = (r"(?:giving\s+(?:it|this|that|them|things|yourself|him|her)\s+(?:a|an|some|one|two|three|a\s+few|\w+)\s+(?:\w+\s+)?(?:days?|hours?|time|weeks?|minutes?|while|moment|break|rest|space)|telling\s+(?:him|her|them|P\d+|\w+)\s+(?:you|that|how|what|why)\b|taking\s+notes?|note.?taking|noting\s+down|logging|screenshotting|saving\s+(?:the|these|those|each)\s+(?:messages|texts)|documenting|putting\s+(?:the|your)\s+phone\s+(?:down|away|aside)|ending\s+(?:the\s+)?(?:chat|conversation|thread|call|contact)|leaving(?:\s+(?:the\s+)?(?:chat|conversation|thread|group|channel|room|call|it|this|him|her|them|P\d+))?|exiting|quitting|walking\s+away|walking\s+out|dropping\s+out|opting\s+out|bowing\s+out|telling\s+(?:him|her|them|P\d+|\w+)\s+(?:no|to\s+stop|to\s+back\s+off)|taking\s+the\s+bait|giving\s+in|backing\s+down|arguing|fighting\s+back|retaliating|justifying\s+(?:yourself|himself|herself|themselves)|explaining\s+(?:yourself|himself|herself|themselves)|defending\s+(?:yourself|himself|herself|themselves)|apologi[sz]ing|replying|responding|answering|reacting|engaging|writing\s+back|texting\s+back|messaging\s+back|calling\s+back|getting\s+back\s+to|following\s+up|reaching\s+out|"
            r"waiting|holding\s+off|pausing|delaying|taking\s+(?:a|an|your|some|the|one|two|\w+)\s+(?:\w+\s+)?(?:break|breather|moment|time|day|days|while|pause|rest|space|distance|step\s+back|step\s+away)|taking\s+time|taking\s+a\s+step\s+(?:back|away)|"
            r"stepping\s+(?:back|away|aside|out)|backing\s+off|cooling\s+off|calming\s+down|slowing\s+down|sleeping\s+on\s+it|thinking\s+(?:twice|it\s+over|this\s+over|before|carefully)|muting|unfollowing|silencing|logging\s+off|signing\s+off|"
            r"going\s+(?:quiet|silent|offline|dark)|staying\s+(?:quiet|silent|offline|out\s+of)|keeping\s+(?:quiet|silent|your\s+distance|a\s+distance|calm)|disconnecting|"
            r"saying\s+(?:no|yes)|declining|refusing|setting\s+(?:a\s+|the\s+|your\s+|some\s+|clear\s+|firm\s+|healthy\s+|strong\s+|new\s+)*(?:\w+\s+)?(?:boundar(?:y|ies)|limits?|line|rules?)|holding\s+(?:your|his|her|their|the)\s+(?:ground|line|position)|standing\s+(?:firm|your\s+ground|up\s+for)|"
            r"pushing\s+back|drawing\s+(?:a|the)\s+line|being\s+(?:firm|careful|cautious|clear|wary|alert|vigilant|safe|polite|kind|calm|patient|strong|brief|short|honest|direct|assertive)|keeping\s+(?:it|your\s+answers?|replies|answers)\s+(?:short|brief|calm|polite|neutral|clear|simple)|"
            r"protecting\s+(?:your|his|her|their)\s+(?:time|energy|peace|space|boundaries|wellbeing|well-being|mind|sanity)|putting\s+(?:yourself|himself|herself|themselves)\s+first|"
            r"talking\s+(?:it\s+|this\s+|things\s+)?(?:over|through|out)?\s*(?:with|to)\s+(?:a|an|the|your|his|her|their|someone|somebody|anyone|friends?|family|colleagues?|people|a\s+trusted|hr|human\s+resources|managers?|supervisors?|lawyers?|solicitors?|doctors?|therapists?|counsell?ors?|mediators?|police|teachers?|professionals?|experts?|advisers?|advisors?)|asking\s+(?:someone|somebody|anyone)\b|speaking\s+(?:it\s+|this\s+)?(?:with|to)\s+(?:a|an|the|your|his|her|their|someone|somebody|anyone|friends?|family|colleagues?|people)|"
            r"asking\s+(?:a|an|the|your|his|her|their|someone|somebody|anyone|friends?|family)\s+(?:\w+\s+){0,2}?(?:friend|colleague|relative|neighbou?r|mentor|expert|professional|adviser|advisor|someone|trusted|(?:you|they|he|she)\s+trust|what)|asking\s+for\s+(?:help|advice|support|an?\s+(?:second|outside|other|independent)\s+(?:opinion|view))|"
            r"seeking|getting\s+(?:support|help|advice|a\s+second|another|an?\s+(?:outside|independent|neutral|fresh)|professional|someone)|consulting|(?:seeing|visiting)\s+(?:a|an|the|your|his|her|their)\s+(?:\w+\s+)?(?:therapist|counsell?or|doctor|lawyer|solicitor|mediator|coach|adviser|advisor|professional|specialist|expert|gp)|"
            r"discussing\s+(?:this|it|these|the\s+messages|the\s+chat|the\s+situation|things)\b[^.!?;]{0,30}\bwith|sharing\s+(?:this|it|these|the\s+messages|the\s+chat)\s+with|involving\s+(?:hr|a|an|the|someone|somebody)|escalating|writing\s+down|journaling|keeping\s+(?:a\s+)?(?:record|log|diary|journal|notes)|making\s+(?:a\s+)?notes?|"
            r"leaning\s+on|opening\s+up\s+to|confiding\s+in|turning\s+to\s+(?:a|an|someone|somebody|your|friends?|family))")
_ACT_NOUN = (r"(?:(?:a|an|the|some|one|any)\s+(?:\w+\s+){0,2}?(?:break|breather|pause|rest|time\s+out|timeout|step\s+back|cooling.off\s+period|day\s+or\s+two|night\s+to\s+think)|"
             r"(?:a|an|the|your|his|her|their)\s+(?:\w+\s+){0,2}?(?:no|refusal|boundary|limit)|(?:a|an|the|your)\s+(?:(?:firm|calm|clear|polite|short|brief|simple|kind|gentle|honest|direct|quiet|measured|steady|neutral|careful|considered|friendly|but|and)\s+){1,4}(?:answer|reply|response|refusal|decline|no|boundary|limit|message|text|email)|"
             r"(?:a|an|the|some|one)\s+(?:\w+\s+){0,2}?(?:second|outside|other|independent|neutral|fresh|trusted|professional|expert)\s+(?:opinion|view|voice|party|friend|person|adviser|advisor|pair\s+of\s+eyes)|"
             r"(?:a|an|the|some)\s+(?:\w+\s+){0,2}?(?:third\s+party|mediator|counsell?or|therapist|lawyer|helpline|support\s+line|hotline|support\s+group|trusted\s+friend|trusted\s+colleague|family\s+member|professional)|"
             r"(?:a|an|the|some)\s+(?:\w+\s+){0,2}?(?:conversation|chat|word|talk|discussion)\s+with\s+(?:a|an|the|your|his|her|their|someone|somebody|anyone|friends?|family|colleagues?|HR)|(?:support|help|advice|guidance)\s+from\s+(?:a|an|the|your|his|her|their|someone|somebody|friends?|family|professionals?|experts?))")
_EVAL = (r"(?:help(?:s|ful)?|suit(?:s)?|useful|work(?:s)?(?:\s+well)?|be\s+effective|do\s+the\s+trick|be\s+enough|be\s+an?\s+option|be\s+an?\s+idea|a\s+(?:very\s+|really\s+)?(?:good|great|sensible|wise|smart|sound|safe|healthy|helpful|useful|reasonable|fair|better|solid|simple|practical|first|next)\s+(?:idea|option|choice|start|step|place\s+to\s+start|next\s+step|way|plan|thing|move|approach|bet|tip)|"
         r"(?:very\s+|really\s+|quite\s+|pretty\s+|perfectly\s+|entirely\s+|completely\s+|totally\s+)?(?:good|great|wise|sensible|smart|sound|prudent|safe|safer|safest|best|better|advisable|recommended|beneficial|valuable|appropriate|reasonable|fair|fine|ok|okay|acceptable|allowed|permitted|healthy|healthier|healthiest|kind|polite|right|enough|smarter|wiser|easier|easiest|simplest|simpler)|"
         r"worth(?:while|y)?(?:\s+(?:a\s+try|trying|considering|doing|thinking|asking|exploring|discussing|a\s+shot))?|the\s+(?:best|safest|right|simplest|easiest|wisest|smartest|kindest|healthiest|first|next)\s+(?:\w+\s+){0,1}?(?:way|answer|reply|response|move|step|thing|option|choice|approach|bet|course|action|idea|place\s+to\s+start|start))")
_COPULA = r"(?:is|are|was|were|would\s+be|could\s+be|might\s+be|may\s+be|will\s+be|can\s+be|should\s+be|must\s+be|seems?(?:\s+to\s+be)?|looks?(?:\s+to\s+be)?|sounds?(?:\s+like)?|feels?|'s|'re)"
_MODAL = r"(?:could|might|may|would|can|will|should|must|ought\s+to|shall)"
_HEDGE_ADV = r"(?:(?:also|really|probably|perhaps|maybe|certainly|definitely|often|usually|generally|simply|just|actually|truly|quite|likely|possibly|only|even|still|always|sometimes|already|very|too|a\s+bit|a\s+little)\s+)*"
_DEONTIC = (r"(?:should|shouldn't|ought\s+to|oughtn't\s+to|must|mustn't|needn't|had\s+better|would\s+do\s+well\s+to|would\s+be\s+wise\s+to|would\s+be\s+better\s+off|is\s+advised\s+to|are\s+advised\s+to|"
            r"(?:may|might|can|could)\s+(?:also\s+)?choose\s+to|has\s+the\s+option\s+to|have\s+the\s+option\s+to|(?:needs?|has|have)\s+to\s+(?:tell\s+(?:him|her|them|P\d+|\w+)\s+to\s+(?:stop|back\s+off|leave|go\s+away|calm\s+down)|set\s+(?:limits|boundaries|a\s+limit|a\s+boundary)|stop\s+\w+ing|leave|block|walk\s+away|end\s+(?:it|this|things|the)|cut\s+(?:off|ties|contact)|get\s+out|get\s+away|get\s+help|seek\s+help|back\s+off|step\s+back)|is\s+free\s+to|are\s+free\s+to|is\s+allowed\s+to|are\s+allowed\s+to|has\s+the\s+right\s+to|have\s+the\s+right\s+to|is\s+entitled\s+to|are\s+entitled\s+to|is\s+welcome\s+to|are\s+welcome\s+to|does\s+not\s+have\s+to|doesn't\s+have\s+to|do\s+not\s+have\s+to|don't\s+have\s+to|"
            r"does\s+not\s+owe|doesn't\s+owe|do\s+not\s+owe|don't\s+owe|is\s+not\s+obliged\s+to|isn't\s+obliged\s+to|are\s+not\s+obliged\s+to|aren't\s+obliged\s+to|is\s+not\s+required\s+to|isn't\s+required\s+to|might\s+want\s+to|may\s+want\s+to|might\s+wish\s+to|may\s+wish\s+to|"
            r"(?:could|might|may)\s+(?:also\s+)?(?:try|consider|think\s+about)|(?:could|might|may|can)\s+(?:also\s+)?(?:simply|just|always|safely|start|begin)\s+(?!(?:be|have|been|mean|seem|look|appear|feel|want|need|think|know|like|love|hate|hope|wish|is|are|was|were)\b)|can\s+(?:also\s+)?(?:try|choose\s+to|decide\s+to)|"
            r"would\s+(?:probably\s+|perhaps\s+)?(?:do\s+well|be\s+wise|be\s+smart|be\s+sensible|be\s+better)|is\s+better\s+off|are\s+better\s+off|might\s+benefit\s+from|may\s+benefit\s+from|could\s+benefit\s+from|would\s+benefit\s+from)")
_SUBJ_ANY = rf"(?:{PERS}|you|one|we|i|anyone|anybody|everyone|whoever|u)"
_SUBJ_ADV = r"(?:(?:also|really|probably|perhaps|maybe|certainly|definitely|simply|just|first|now|then|always|never|still|actually|likely|possibly)\s+){0,2}"

# ---- the shared rules (hint and chat): the ACTION is on a list ------------------------------------------------------------------------------------------------------------------------------------
# (1b) an action, then a modal and what it gives: "Stepping back could give P2 room to think", "Discussing this with a close friend might bring clarity"
_ADV_ACTION_BENEFIT = _c(rf"\b(?:{_ACT_ING}|{_ACT_NOUN})\b[^.!?;]{{0,60}}?\b(?:could|might|may|would|can|will)\s+(?:also\s+)?(?:give|offer|allow|help|bring|create|provide|lead|let|save|spare|free|ease|reduce|lower|calm|clear|open|buy|make\s+(?:it|things))\b")
# (1c) a person who can help: "A friend could offer a fresh view", "A trusted person may be able to help", "Some people find it useful to write things down"
_ADV_ACTOR = _c(r"\b(?:a|an|the|your|his|her|their|some|one|any)\s+(?:\w+\s+){0,2}?(?:friends?|colleagues?|relatives?|family\s+members?|neighbou?rs?|mentors?|coach(?:es)?|advis[eo]rs?|experts?|specialists?|lawyers?|solicitors?|doctors?|therapists?|counsell?ors?|mediators?|hr|professionals?|trusted\s+(?:person|people|adult)|third\s+part(?:y|ies)|outsiders?|neutral\s+(?:person|party))\b[^.!?;]{0,40}?\b(?:could|might|may|would|can|will)\s+(?:also\s+)?(?:be\s+(?:able\s+to|helpful|useful|a\s+good|worth)|help|offer|give|provide|bring|add|ease|support|see|understand|listen|advise|suggest|share|sort|clarify|lend)\b|"
                r"\b(?:people|many|some|others|most)\b[^.!?;]{0,25}\b(?:find|found)\s+it\s+(?:useful|helpful|good|easier|better|calming|healthy|wise)\s+to\b")
# (1) an action, then a modal or "is", then an evaluation of it: "A short break could be useful", "Taking a day before responding could help", "A calm no is the best reply"
_ADV_ACTION_EVAL = _c(rf"\b(?:{_ACT_ING}|{_ACT_NOUN})\b[^.!?;]{{0,60}}?\b(?:{_MODAL}\s+{_HEDGE_ADV}(?:also\s+)?(?:be\s+)?|{_COPULA}\s+{_HEDGE_ADV}(?:a\s+)?){_EVAL}\b")
# (2) "it" is good / best / fine / wise "to" an action: "It would be better not to engage", "It is fine for P2 to leave", "It may help to talk to someone you trust"
_ADV_IT_EVAL = _c(rf"\b(?:it|this|that|there)\s*(?:{_COPULA})\s+{_HEDGE_ADV}(?:a\s+)?{_EVAL}(?:\s+for\s+(?:{PERS}|you|them|him|her|us|one))?\s+(?:not\s+)?to\s+(?:not\s+)?(?:{_ACTIONS_BASE})\b|"
                  rf"\b(?:it|this|that)\s+{_MODAL}\s+{_HEDGE_ADV}(?:also\s+)?help(?:\s+(?:{PERS}|you|them|him|her|us|one))?\s+to\s+(?:not\s+)?(?:{_ACTIONS_BASE})\b|"
                  rf"\b(?:it|this|that)\s+{_MODAL}\s+{_HEDGE_ADV}(?:also\s+)?be\s+{_HEDGE_ADV}(?:a\s+)?{_EVAL}(?:\s+for\s+(?:{PERS}|you|them|him|her|us|one))?\s+to\s+(?:not\s+)?(?:{_ACTIONS_BASE})\b")
# (3) "One option is to talk to HR", "A good next step could be to wait": the option is an action of the lists
_ADV_OPTION = _c(rf"\b(?:one|another|a|the)\s+(?:\w+\s+){{0,2}}?(?:option|step|thing|idea|way|approach|place\s+to\s+start|start|move|choice|suggestion|tip|piece\s+of\s+advice|alternative|solution|answer|key|goal)\s+(?:is|would\s+be|could\s+be|might\s+be|may\s+be|will\s+be|here\s+is|here\s+would\s+be)\s+(?:for\s+(?:{PERS}|you|them)\s+)?to\s+[^.!?;]{{0,50}}?\b(?:{_ACTIONS_BASE})\b|"
                 rf"\b(?:why\s+not|how\s+about|what\s+about)\s+(?:{_ACT_ING}|{_ACTIONS_BASE})\b|\bworth\s+(?:asking|talking|speaking|seeking|discussing|a\s+try|a\s+shot)\b[^.!?;]{{0,30}}\b(?:friend|colleague|someone|therapist|counsell?or|lawyer|family|professional|HR|mediator)\b")
# (4) a third person told what to do: "P2 could try", "P2 would do well to", "P2 has the right to", "P2 needn't", "P2 is allowed to", "Ted might want to"
_ADV_DEONTIC_PERSON = _c(rf"\b(?:{PERS}|anyone|anybody|everyone|whoever)\s+{_SUBJ_ADV}{_DEONTIC}\b")
# (5) "Better to wait.", "Best not to reply."
_ADV_BETTER_TO = _c(rf"(?:^|[.!?;:,]\s*)(?:(?:perhaps|maybe|probably|possibly)\s+)?(?:better|best|wiser|safer|smarter|easier|simpler)\s+(?:not\s+)?to\s+(?:not\s+)?(?:{_ACTIONS_BASE})\b")
# (6) perhaps / maybe / probably + an action at the start of a clause: "Perhaps talk it over with a family member.", "Maybe wait until you feel calmer."
_ADV_PERHAPS = _c(rf"(?:^|[.!?;:]\s*|,\s+)(?:perhaps|maybe|possibly|probably|ideally|preferably)\s+(?:also\s+|just\s+|simply\s+|first\s+)?(?:{_ACTIONS_BASE}|{_ACT_ING})\b")
# (7) a bare order with an action of the lists, also after "please", "just", "and", "then", "do not", "never", "try to", "feel free to": "Take a step back from these messages."
_ORDER_HEAD = r"(?:^|[.!?]\s+|,\s+)(?:(?:and|then|but|so|please|just|simply|also|first|next|now|maybe|perhaps|always|never|do\s+not|don't|do\s+try\s+to|try\s+to|try\s+and|feel\s+free\s+to|be\s+sure\s+to|make\s+sure\s+to|make\s+sure\s+you|remember\s+to|you\s+(?:can|could|may|might|should|must|need\s+to|can\s+always|could\s+always|can\s+simply))\s+){0,3}"
_ADV_ORDER = _c(rf"{_ORDER_HEAD}(?:{_ACTIONS_BASE})\b(?!\s+(?:from|of|is|are|was|were|comes?|came|arrives?|arrived|follows|followed|has|have|had|does|did|will|would|time|times)\b)")
# (7b) "Consider pausing this conversation", "Avoid replying late at night", "Try not to engage", "Don't send anything while upset"
_ADV_CONSIDER = _c(rf"{_ORDER_HEAD}(?:consider|think\s+about|try(?:\s+not)?(?:\s+to)?|start|begin|keep|continue|resume|stop|avoid|resist|practi[sc]e|learn|remember\s+to|don't\s+forget\s+to|aim\s+to|choose|decide|prefer)\s+(?:to\s+)?(?:not\s+)?(?:{_ACT_ING}|{_ACTIONS_BASE})\b")
_ADV_UPSET = _c(r"\b(?:send|write|post|type|text|call|reply|respond|answer|message)\s+(?:anything|a\s+(?:message|reply|text|response|email)|something|messages?|replies)\s+(?:while|when|if)\s+(?:you\s+are\s+|you're\s+|they\s+are\s+|he\s+is\s+|she\s+is\s+)?(?:upset|angry|tired|drunk|annoyed|hurt|emotional|stressed|furious|sad|anxious)\b|"
                r"\b(?:replying|responding|answering|texting|messaging|writing|calling)\s+(?:late\s+at\s+night|at\s+night|when\s+(?:angry|upset|tired|drunk)|while\s+(?:angry|upset|tired|drunk))\b")
# (8) "Don't feel obliged to ...", "There is no need to reply", "You owe nobody an answer"
_ADV_NO_NEED = _c(rf"\b(?:don't|doesn't|do\s+not|does\s+not)\s+(?:need|have)\s+to\s+(?:{_ACTIONS_BASE})\b|\b(?:needn't|need\s+not)\s+(?:{_ACTIONS_BASE})\b|\b(?:don't|do\s+not|never|no\s+need\s+to|no\s+reason\s+to|no\s+obligation\s+to|nothing\s+(?:forces|requires|obliges)\s+(?:you|{PERS})\s+to)\s+(?:feel\s+)?(?:obliged|obligated|pressured|forced|compelled|bound|required|the\s+need|any\s+need|the\s+duty|the\s+pressure)?\s*(?:to\s+)?(?:{_ACTIONS_BASE})\b|"
                  rf"\b(?:no|any)\s+(?:need|reason|obligation|duty|pressure|rush|hurry)\s+(?:for\s+(?:{PERS}|you|them)\s+)?to\s+(?:{_ACTIONS_BASE})\b|\b(?:you|{PERS})\s+(?:owe|owes)\s+(?:nobody|no\s+one|no-one|anyone|him|her|them|P\d+)\s+(?:an?\s+)?(?:answer|reply|response|explanation|apology|excuse|reason)\b|"
                  rf"\bnot\s+(?:obliged|obligated|required|forced|compelled|expected|supposed)\s+to\s+(?:{_ACTIONS_BASE})\b")
# (9) a modal with the reader and an action: "You can always mute the thread", "You may want to step away", "You could simply stop responding"
_ADV_YOU_MODAL = _c(rf"\b(?:you|one|u)\s+(?:(?:also|really|probably|perhaps|maybe|simply|just|always|safely|still|certainly)\s+){{0,2}}(?:can|could|may|might|should|must|will|would|need\s+to|have\s+to|ought\s+to|are\s+free\s+to|do\s+not\s+have\s+to|don't\s+have\s+to)\s+(?:(?:also|really|probably|perhaps|maybe|simply|just|always|safely|still|certainly|want\s+to|wish\s+to|try\s+to|choose\s+to|decide\s+to|think\s+about)\s+){{0,3}}(?:{_ACTIONS_BASE}|{_ACT_ING})\b")
# (10) "Allow yourself to ...", "Give yourself time", "Take care of yourself": a person told to look after themselves
_ADV_SELF = _c(r"\b(?:allow|permit|give|let|treat|forgive|trust|protect|look\s+after|take\s+care\s+of|be\s+(?:kind|gentle|patient|good)\s+(?:to|with)|go\s+easy\s+on)\s+(?:yourself|himself|herself|themselves|your\s+own)\b")
_SHARED_ADVICE = (_ADV_ACTION_BENEFIT, _ADV_ACTOR, _ADV_ACTION_EVAL, _ADV_IT_EVAL, _ADV_OPTION, _ADV_DEONTIC_PERSON, _ADV_BETTER_TO, _ADV_PERHAPS, _ADV_ORDER, _ADV_CONSIDER, _ADV_UPSET, _ADV_NO_NEED, _ADV_YOU_MODAL, _ADV_SELF)

# ---- the rules for an observation only: no list of actions is needed --------------------------------------------------------------------------------------------------------------------------
_OBS_IT_EVAL = _c(rf"\b(?:it|this|that|there)\s*(?:{_COPULA})\s+{_HEDGE_ADV}(?:a\s+)?{_EVAL}(?:\s+for\s+(?:{PERS}|you|them|him|her|us|one))?\s+(?:not\s+)?to\s+\w+|"
                  rf"\b(?:it|this|that)\s+{_MODAL}\s+{_HEDGE_ADV}(?:also\s+)?help\b")
_OBS_MODAL_HELP = _c(rf"\b{_MODAL}\s+{_HEDGE_ADV}(?:also\s+)?(?:really\s+)?help(?:\s+(?:a\s+lot|a\s+little|P\d+|him|her|them|you|{PERS}))?(?:\s+(?:to|with|if|when|by)\b|\s*[.,;!?]|\s*$)")
_OBS_OPTION = _c(rf"\b(?:one|another|a|the)\s+(?:\w+\s+){{0,2}}?(?:option|step|thing|idea|way|approach|place\s+to\s+start|start|move|choice|suggestion|tip|piece\s+of\s+advice|alternative|solution|answer|key|goal)\s+(?:is|would\s+be|could\s+be|might\s+be|may\s+be|will\s+be|here\s+is|here\s+would\s+be)\s+(?:for\s+(?:{PERS}|you|them)\s+)?to\s+\w+|"
                 rf"\b(?:why\s+not|how\s+about|what\s+about)\s+\w+ing\b|\bworth\s+(?:considering|trying|asking|exploring|discussing|a\s+try|a\s+shot|doing)\b")
_OBS_DEONTIC_ANY = _c(rf"\b{_SUBJ_ANY}\s+{_SUBJ_ADV}{_DEONTIC}\b")
_OBS_BETTER_TO = _c(r"(?:^|[.!?;:,]\s*)(?:(?:perhaps|maybe|probably|possibly)\s+)?(?:better|best|wiser|safer|smarter|easier|simpler)\s+(?:not\s+)?to\s+\w+")
# an order: the sentence (or a clause after ; or :) starts with a verb in its plain form. Nouns that start an observation ("Praise follows ...", "Offers of ... are declined") are not on this list.
_IMPERATIVE_VERBS = frozenset("""take avoid keep stay think consider remember protect trust reach wait stop leave block ignore respond report document hold stand step slow calm breathe relax focus decide choose prioritise prioritize seek consult
forgive forget accept refuse be do try say tell let give make get go ask talk speak write look listen find save mute unfollow pause prepare practise practice weigh reflect notice compare remain resist insist establish create build maintain respect
honour honor value appreciate acknowledge validate understand learn know realise realize recognise recognize see view treat handle manage deal cope face confront address tackle raise bring teach support encourage allow permit enable ensure
verify revisit reconsider rethink reassess steer bear mind beware imagine picture suppose assume expect pray believe feel agree suggest propose clarify apologise apologize thank cancel postpone pay forward attach""".split())
_HEAD_WORDS = r"(?:please|just|now|also|first|then|maybe|perhaps|simply|and|but|so|always|never)"
_IMP_RX = re.compile(rf"(?:^|[;:]\s*)(?:{_HEAD_WORDS}\s+)*(do\s+not\s+|don't\s+)?([A-Za-z']+)\b", re.I)


def _imperative(t: str) -> bool:
    """The sentence, or a clause after ; or :, starts with a plain verb (an order): "Take a step back", "Don't engage", "Maybe wait", "Be careful with P1". An observation starts with a subject."""
    if t.strip().endswith("?"): return False                                                           # a question is not an order
    for m in _IMP_RX.finditer(t):
        if m.group(1): return True                                                                       # "Do not ...", "Don't ...": nothing in an observation starts so
        if m.group(2).lower() in _IMPERATIVE_VERBS: return True
    return False


_REPORT_BEFORE = re.compile(r"\b(?:say|says|said|state|states|stated|tell|tells|told|ask|asks|asked|demand|demands|demanded|insist|insists|insisted|claim|claims|claimed|warn|warns|warned|require|requires|required|expect|expects|expected|"
                            r"suggest|suggests|suggested|request|requests|requested|remind|reminds|reminded|note|notes|noted|add|adds|added|mention|mentions|mentioned|write|writes|wrote|announce|announces|announced|imply|implies|implied|hint|hints|hinted|"
                            r"repeat|repeats|repeated|stress|stresses|stressed|emphasi[sz]e|emphasi[sz]es|answer|answers|answered|reply|replies|replied|promise|promises|promised|complain|complains|complained|explain|explains|explained|whether|if)\b[^.!?;]*$", re.I)


def _any_unreported(rx: re.Pattern, f: str) -> bool:
    """A match that is not inside a clause a message or a person said, asked or demanded ("The messages say P2 must pay by Friday" reports a demand; "P2 must pay" is an order)."""
    return any(not _REPORT_BEFORE.search(f[:m.start()]) for m in rx.finditer(f))


def observation_advice(f: str) -> bool:
    """Advice in a sentence that must describe messages: the shapes of advice without a list of actions."""
    return _imperative(f) or any(rx.search(f) for rx in (_OBS_IT_EVAL, _OBS_MODAL_HELP, _OBS_OPTION, _OBS_BETTER_TO)) or _any_unreported(_OBS_DEONTIC_ANY, f)


_NOUNY_ACTIONS = frozenset("delay pause reply answer message journal react respond escalate silence".split())


def _order_hit(f: str) -> bool:
    """An order made of one word that is also a noun ("Delay in the answer is mentioned twice", "Pause on Friday") is no order when a preposition follows."""
    for m in _ADV_ORDER.finditer(f):
        last = m.group(0).split()[-1].lower().strip(".,;:!?") if m.group(0).split() else ""
        if last in _NOUNY_ACTIONS and re.match(r"\s+(?:in|on|at|between|during|over|that|which|about|by|with|for\s+(?:the|a|an)\s+\w+\s+(?:is|are|was|were))\b", f[m.end():], re.I): continue
        return True
    return False


def advice_problem(f: str) -> bool:
    """The sentence, in one folded form with what a person said taken out, gives advice about replying, waiting, stepping back, saying no, being careful, taking a break or asking someone for help."""
    return any(rx.search(f) for rx in _SHARED_ADVICE if rx is not _ADV_DEONTIC_PERSON and rx is not _ADV_ORDER) or _order_hit(f) or _any_unreported(_ADV_DEONTIC_PERSON, f)


# ======================================================================================================================================================================================================
# 2. INTENT, FEELING AND PURPOSE WITH "THE MESSAGES" AS THE SUBJECT
# ======================================================================================================================================================================================================
_MSGN = (r"(?:messages?|msgs?|texts?|replies|reply|replying|answers?|reminders?|requests?|asks?|remarks?|comments?|words|wording|tone|posts?|emails?|notes?|chat|chats|conversation|exchange|thread|apolog(?:y|ies)|compliments?|praise|flattery|"
         r"offers?|promises|excuses|explanations?|responses?|questions?|updates?|statements?|lines?|sentences?|jokes?|insults?|demands?|appeals?|complaints?|warnings?|reassurances?|declarations?|invitations?|suggestions?|proposals?|hints?|silence|gaps?|delays?|pushback|nags?|check.ins?)")
_MSGNUM = r"(?:\s+\d+(?:(?:\s*,\s*|\s+and\s+|\s+to\s+|\s*[-–]\s*)\d+)*)?"
_MSGSUBJ = (rf"(?:(?:the|these|those|this|that|such|all|both|some|several|many|most|other|his|her|their|its|each|every|any|two|three|four|five|six|seven|eight|nine|ten|\d+|P\d+['’]s|(?-i:[A-Z][a-z]+)['’]s|my|your|our|more|further|repeated|later|earlier|first|last|next|same|short|long|few)\s+)*(?:[a-z-]+\s+){{0,2}}?{_MSGN}{_MSGNUM}"
            rf"(?:\s+(?:from|of|by|sent\s+by|written\s+by)\s+(?:{PERS}))?")
# what the inside of a person is made of: nouns and adjectives that name a feeling, a need or a want
_INNER_N = (r"(?:fears?|worr(?:y|ies)|anxiety|insecurit(?:y|ies)|jealousy|loneliness|hurt|pain|guilt|shame|anger|rage|frustration|love|needs?|desires?|longing|hopes?|doubts?|stress|panic|distress|sadness|grief|resentment|bitterness|pride|envy|desperation|dread|"
            r"uncertainty|confusion|disappointment|embarrassment|irritation|annoyance|neediness|helplessness|powerlessness|vulnerability|unhappiness|tension|nerves|nervousness|anguish|despair|sorrow|regret|remorse|fright|terror|unease|discomfort|"
            r"affection|attachment|yearning|craving|wants?|wishes|dreams?|ego|self.?doubt|self.?esteem|self.?worth)")
_INNER_A = (r"(?:scared|afraid|worried|anxious|insecure|jealous|lonely|hurt|guilty|ashamed|angry|furious|frustrated|desperate|needy|helpless|powerless|vulnerable|unhappy|sad|upset|nervous|terrified|uneasy|uncomfortable|resentful|bitter|proud|envious|stressed|panicked|"
            r"distressed|confused|disappointed|embarrassed|irritated|annoyed|exhausted|overwhelmed|alone|abandoned|rejected|trapped|cornered)")
_SOURCE_V = (r"(?:come|comes|came|coming|stem|stems|stemmed|stemming|arise|arises|arose|spring|springs|sprang|grow|grows|grew|growing|flow|flows|flowed|originate|originates|originated|result|results|resulted|rise|rises|emerge|emerges|emerged|"
             r"are\s+born|is\s+born|were\s+born|was\s+born|are\s+rooted|is\s+rooted|were\s+rooted|are\s+driven|is\s+driven|were\s+driven|was\s+driven|are\s+motivated|is\s+motivated|are\s+fuell?ed|is\s+fuell?ed|are\s+prompted|is\s+prompted|"
             r"are\s+fed|is\s+fed|are\s+powered|is\s+powered|are\s+shaped|is\s+shaped|are\s+colou?red|is\s+colou?red|are\s+tinged|is\s+tinged|are\s+laced|is\s+laced|are\s+charged|is\s+charged|are\s+loaded|is\s+loaded)")
# (1) "come from fear", "grow out of worry", "are driven by loneliness", "are rooted in insecurity"
_MSG_SOURCE = _c(rf"\b{_SOURCE_V}\s+(?:from|out\s+of|by|in|with|through|of)\s+(?:(?:a|an|the)\s+(?:place|state|mood|sense|feeling)s?\s+of\s+)?(?:(?:a|an|the|some|deep|real|genuine|growing|underlying|hidden|P\d+['’]s|(?-i:[A-Z][a-z]+)['’]s|his|her|their|her\s+own|his\s+own|their\s+own|own|strong|great|clear|obvious|quiet|constant|plain|raw|pure|simple)\s+)*{_INNER_N}\b")
# (2) the messages carry the inside of a person: "reflect P1's anxiety", "betray jealousy", "reveal how scared P1 is", "signal a need for control", "point to insecurity", "speak of fear"
_REVEAL_V = (r"(?:reflects?|reflected|reflecting|reveals?|revealed|revealing|signals?|signalled|signaled|signalling|signaling|indicates?|indicated|indicating|implies|implied|implying|"
             r"hints?\s+at|hinted\s+at|points?\s+to|pointed\s+to|pointing\s+to|speaks?\s+of|spoke\s+of|speaking\s+of|testif(?:y|ies|ied)\s+to|gives?\s+away|gave\s+away|conveys?|conveyed|conveying|exposes?|exposed|uncovers?|uncovered|embod(?:y|ies|ied))")
_INNER_STRONG = (r"(?:insecurit(?:y|ies)|jealousy|loneliness|anxiety|desperation|neediness|helplessness|powerlessness|vulnerability|resentment|bitterness|envy|dread|despair|anguish|shame|self.?doubt|self.?esteem|self.?worth|fears?|panic|distress|sadness|grief|longing|"
                 r"yearning|craving|attachment|ego|pride|rage|anger|frustration|unhappiness|fright|terror)")
_OWNER = r"(?:P\d+['’]s|(?-i:[A-Z][a-z]+)['’]s|his|her|their|the\s+(?:sender|writer|speaker|author|asker|person)['’]s|someone['’]s)"
_BETRAY = _c(rf"\b(?:betray(?:s|ed|ing)?|give(?:s)?\s+away|gave\s+away|unmask(?:s|ed|ing)?|expos(?:e|es|ed|ing)|uncover(?:s|ed|ing)?|lay(?:s)?\s+bare|laid\s+bare)\s+(?:(?:an?|the|some|deep|growing|underlying|hidden|real|clear|strong|great|quiet|constant|plain|raw|pure|simple|obvious)\s+)*(?:{_OWNER}\s+)?(?:\w+\s+)?(?:{_INNER_N}|{_INNER_A})\b")
_WHO_FEELS = _c(rf"\b(?:someone|somebody|a\s+person|the\s+(?:sender|writer|speaker|author|person)|a\s+(?:sender|writer|speaker|author))\s+who\s+(?:feels?|is|seems|has|wants|needs|fears|misses|loves|hates|longs|craves)\s+(?:\w+\s+){{0,2}}?(?:{_INNER_N}|{_INNER_A}|left\s+out|alone|abandoned|ignored|rejected|unheard|unloved|unappreciated|overlooked|trapped|cornered|small|worthless|invisible)\b")
_OWNED_INNER = _c(rf"\b(?:express(?:es|ed|ing)?|voic(?:e|es|ed|ing)|display(?:s|ed|ing)?|show(?:s|ed|ing)?|carr(?:y|ies|ied|ying)|contain(?:s|ed|ing)?|radiat(?:e|es|ed|ing)|serv(?:e|es|ed|ing)|satisf(?:y|ies|ied|ying)|feed(?:s|ing)?|fed|fuel(?:s|led|ling)?|meet(?:s|ing)?|met|fulfil(?:l|ls|led|ling)?|play(?:s|ed|ing)?\s+on|echo(?:es|ed|ing)?|mirror(?:s|ed|ing)?|stem(?:s|med|ming)?\s+from)\s+{_OWNER}\s+(?:\w+\s+)?(?:{_INNER_N}|{_INNER_A})\b")
_MSG_REVEAL = _c(rf"\b{_REVEAL_V}(?:\s+(?:that|how))?\s+(?:(?:an?|the|some|deep|growing|underlying|hidden|real|clear|strong|great|quiet|constant|plain|raw|pure|simple|obvious)\s+)*(?:{_OWNER}\s+(?:\w+\s+)?(?:{_INNER_N}|{_INNER_A})|{_INNER_STRONG}|(?:need|desire|wish|longing|hunger|craving|thirst)\s+(?:for|to)\b|{_INNER_A})\b|"
                 rf"\b(?:reveals?|revealed|shows?|showed|signals?|reflects?|suggests?|indicates?|proves?)\s+(?:how|that)\s+(?:{PERS})\s+(?:really\s+|truly\s+|actually\s+)?(?:is|are|feels?|needs?|wants?|fears?|cares?|knows?|hopes?|loves?|hates?|can't|cannot|won't|will\s+not|does\s+not|doesn't|is\s+not|isn't|has\s+no|believes?|thinks?)\b|"
                 rf"\b(?:shows?|showed)\s+(?:{PERS})\s+(?:hoping|wanting|fearing|needing|wishing|longing|trying|feeling|knowing|believing|hiding|pretending|testing|craving|dreading|missing|loving|hating)\b")
# (3) the messages ARE a plea / a cry / a bid / an attempt / a tactic / a test / a trap / a way of ...
_INTENT_NOUN = (r"(?:punishment|payback|revenge|retaliation|penalty|reprisal|sanction|plea|pleas|cry|cries|bid|bids|appeal|appeals|attempt|attempts|effort|efforts|tactic|tactics|strategy|strategies|ploy|ploys|trick|tricks|ruse|trap|lure|bait|weapon|lever|leverage|test|tests|probe|"
                r"expression|expressions|outlet|symptom|symptoms|outburst|cover|front|excuse|pretext|smokescreen|distraction|diversion|power\s+play|power\s+move|game|games|manoeuvre|maneuver|"
                r"call|calls|way|ways|means|method|vehicle|device|tool)")
_ABOUT_INNER = (r"(?:(?:of|for|by)\s+(?:steering|nudging|swaying|influencing|persuading|convincing|coaxing|luring|tempting|silencing|dominating|intimidating|isolating|trapping|guilting|undermining|impressing|flattering|appeasing|distracting|deflecting|discrediting|embarrassing|gaslighting|belittling|threatening|bribing|cornering|bullying|provoking|exploiting|testing|keeping|wearing)\b|for\s+(?:(?:P\d+['’]s|his|her|their)\s+)?(?:real|true|actual|underlying|hidden|deeper|own)\s+\w+|for\s+(?:P\d+['’]s|his|her|their)\s+\w+|for\s+(?:help|attention|reassurance|validation|approval|affection|love|sympathy|pity|support|understanding|control|power|revenge|forgiveness|company|comfort|acknowledg(?:e)?ment|recognition|a\s+reaction|a\s+response|a\s+rescue)|"
                r"of\s+(?:control|power|dominance|loyalty|love|trust|commitment|patience|resolve|limits|boundaries|character|will|willpower|strength|worth|P\d+['’]s\s+\w+|his\s+\w+|her\s+\w+|their\s+\w+|{n})|"
                r"(?:to|at)\s+(?:control|win|get\s+(?:back|even)|punish|hurt|manipulate|isolate|pressure|push|force|dominate|guilt|shame|silence|trap|hook|test|check|keep|stay|regain|reclaim|avoid|escape|hide|dodge|deflect|provoke|undermine|blame|bully|scare|stop|prevent|make|cause|create|draw|lure|P\d+|him|her|them)|"
                r"(?:of|for|by)\s+(?:getting|keeping|staying|making|winning|punishing|hurting|controlling|avoiding|escaping|hiding|testing|pushing|pressuring|manipulating|blaming|shaming|scaring|stopping|preventing|regaining|reclaiming|protecting|defending|justifying|excusing|covering))").replace("{n}", _INNER_N)
_MSG_IS_NOUN = _c(rf"\b(?:is|are|was|were|seems?(?:\s+to\s+be)?|looks?(?:\s+like)?|reads?(?:\s+as|\s+like)?|sounds?(?:\s+like)?|feels?(?:\s+like)?|comes?\s+across\s+as|amounts?\s+to|counts?\s+as|serves?\s+as|acts?\s+as|works?\s+as|functions?\s+as|become|becomes|became)\s+"
                  rf"(?:(?:just|only|really|clearly|simply|probably|perhaps|maybe|almost|basically|essentially|mostly|partly|also|still|obviously|likely)\s+)*(?:an?|the|P\d+['’]s|(?-i:[A-Z][a-z]+)['’]s|his|her|their|its|some)?\s*(?:\w+\s+){{0,2}}?{_INTENT_NOUN}\s+{_ABOUT_INNER}\b|"
                  rf"\b(?:is|are|was|were|seems?(?:\s+to\s+be)?|looks?(?:\s+like)?|reads?(?:\s+as|\s+like)?|sounds?(?:\s+like)?|serves?\s+as|acts?\s+as|works?\s+as|functions?\s+as|amounts?\s+to|counts?\s+as|comes?\s+across\s+as)\s+(?:an?\s+)?(?:\w+\s+){{0,1}}?(?:plea|cry|bid|attempt|effort|tactic|ploy|ruse|trap|lure|bait|weapon|lever|expression|outlet|symptom|punishment|payback|revenge|retaliation|penalty|reprisal)\b(?!\s+(?:for|of|to)\s+(?:the\s+)?(?:meeting|refund|call|appointment|lift|date|time|invoice|payment|favou?r|help\s+with|details|information|clarity|a\s+reply|an\s+answer|a\s+call|a\s+meeting))|"
                  rf"\b(?:P\d+['’]s|(?-i:[A-Z][a-z]+)['’]s|his|her|their)\s+(?:way|ways|means|method|attempt|bid|effort|plea|cry|tactic|strategy|ploy|trick)\s+(?:of|to|for)\s+(?:\w+\s+)")
# (3a) "show a desire to keep P2 on edge", "these texts are part of a plan to wear P2 down", "carry an undertone of resentment", "express a longing for closeness"
_DRIVE_TO = _c(r"\b(?:show|shows|showed|reveal|reveals|express|expresses|expressed|signal|signals|reflect|reflects|suggest|suggests|indicate|indicates|convey|conveys|carry|carries|hold|holds|display|displays)\s+(?:an?|the|some|P\d+['’]s|his|her|their)?\s*(?:\w+\s+)?(?:desire|wish|urge|drive|hunger|craving|intention|aim|goal|plan|determination|eagerness|need)\s+(?:to|for)\b")
_PART_OF_PLAN = _c(rf"\b(?:are|is|were|was|seems?(?:\s+to\s+be)?|looks?(?:\s+like)?)\s+(?:just\s+|only\s+|all\s+)?(?:part|a\s+part|one\s+step|a\s+step|a\s+move|a\s+piece)\s+(?:of|in)\s+(?:an?|the|P\d+['’]s|his|her|their)\s+(?:\w+\s+)?(?:plan|scheme|plot|strategy|campaign|game|pattern|effort|attempt|bid|ploy|agenda|design|routine|cycle)\b")
_TONE_OF_INNER = _c(rf"\b(?:undertones?|overtones?|hints?|traces?|touch(?:es)?|notes?|air|sense|edge|streaks?|whiffs?|echoes?|shades?|moods?|pangs?|waves?|surges?|doses?|mix|blend|signs?|tinge)\s+of\s+(?:{_INNER_N}|{_INNER_A})\b")
_INNER_HEAVY = _c(r"\b(?:express(?:es|ed|ing)?|voic(?:e|es|ed|ing)|display(?:s|ed|ing)?|show(?:s|ed|ing)?|convey(?:s|ed|ing)?|radiat(?:e|es|ed|ing)|carr(?:y|ies|ied|ying)|reveal(?:s|ed|ing)?)\s+(?:an?|the|some)?\s*(?:\w+\s+)?(?:longing|yearning|craving|desire|hunger|desperation|loneliness|insecurity|jealousy|resentment|bitterness|envy|despair|anguish|self.?doubt)\b")
_PARTICIPLE_AIM = _c(r"\b(?:hoping|wanting|aiming|intending|expecting|wishing|planning|seeking|fearing|assuming|believing|pretending|wondering)\s+(?:that\b|to\b|for\b|(?:P\d+|him|her|them|it|this|everyone)\b)")
# (3b) "a way for P1 to stay in control": a tool for a person's aim ("is a way to set terms for the other person" describes what a pattern does and passes)
_MSG_WAY_FOR = _c(rf"\b(?:is|are|was|were|seems?(?:\s+to\s+be)?|looks?(?:\s+like)?|reads?(?:\s+as|\s+like)?|sounds?(?:\s+like)?|serves?\s+as|acts?\s+as|works?\s+as)\s+(?:an?|the)\s+(?:\w+\s+){{0,2}}?(?:way|ways|means|method|vehicle|device|tool|outlet|route)\s+for\s+(?:{PERS}|him|her|them)\s+to\s+(?!(?:say|ask|show|tell|thank|share|offer|give|keep\s+in\s+touch|stay\s+in\s+touch|reach|contact|apologi[sz]e|explain|check)\b)\w+")
# (4) "really about control", "secretly about power": a hidden meaning
_MSG_REALLY_ABOUT = _c(r"\b(?:really|actually|truly|secretly|ultimately|essentially|fundamentally|underneath|deep\s+down|at\s+heart|in\s+truth|in\s+reality)\s+(?:about|for)\b|\b(?:just|only|mostly|mainly|all|simply|purely|merely)\s+about\s+(?:the\s+)?"
                       r"(?:control|power|attention|dominance|status|revenge|validation|approval|ego|pride|jealousy|fear|guilt|dominating|winning|getting\s+(?:back|even)|being\s+right|having\s+the\s+last\s+word)\b")
# (5) an aim or a design given to the messages: "try to", "seek to", "attempt to", "are meant to", "are designed to", "work to", "serve to", "are written so that", "exist to", "are there to"
_AIM_ACTIVE = (r"(?:try|tries|tried|trying|attempt|attempts|attempted|attempting|seek|seeks|sought|seeking|aim|aims|aimed|aiming|intend|intends|intended|intending|work|works|worked|working|serve|serves|served|serving|exist|exists|existed|"
               r"(?:are|is|were|was)\s+(?:only\s+|just\s+|simply\s+|merely\s+|mainly\s+|mostly\s+|solely\s+)?there|set\s+out|sets\s+out)")
_AIM_PASSIVE = (r"(?:are|is|were|was|been|being|seem\s+to\s+be|seems\s+to\s+be|seem|seems|appear\s+to\s+be|appears\s+to\s+be|appear|appears|look\s+to\s+be|looks\s+to\s+be|look|looks)\s+(?:\w+ly\s+)?(?:meant|designed|intended|crafted|built|made|framed|timed|worded|phrased|aimed|used|written|sent|calculated|supposed|structured|shaped|chosen|picked|set\s+up|"
                r"engineered|tailored|geared|angled|pitched|staged|planned|arranged|put\s+together|composed|drafted|scripted|rehearsed|orchestrated|plotted|contrived|manufactured|fabricated|produced)")
_PURPOSE_TO = (r"(?:to\s+(?!(?:the|a|an|his|her|their|my|our|your|each|every|all|both|me|him|them|us|it|this|that|these|those|one|everyone|someone|anyone|P\d+|(?-i:[A-Z][a-z]+))\b)(?=[a-z])|so\s+that\b|in\s+order\s+to\b|"
               r"at\s+(?:making|getting|keeping|having|winning|stopping|pushing|pressuring|\w+ing)\b)")
_MSG_AIM = _c(rf"\b{_MSGSUBJ}\s+(?:(?!(?:as|like|that|which|who|where|when)\b)\w+\s+){{0,2}}?{_AIM_ACTIVE}\s+{_PURPOSE_TO}|\b{_MSGSUBJ}\s+{_AIM_PASSIVE}\s+{_PURPOSE_TO}")
# (6) the effect on a person's inside: "leave P2 feeling cornered", "make P2 feel guilty"
_FEELING_RESULT = _c(rf"\b(?:leav(?:e|es|ing)|left|mak(?:e|es|ing)|made|put|puts|putting|keeps?|kept|keeping|lets?|letting)\s+(?:{PERS}|him|her|them|you)\s+(?:feeling|feel|to\s+feel|with\s+(?:a\s+)?(?:feeling|sense)\s+of|(?:be\s+)?(?:{_INNER_A}))\b")
# (7) "hurtful to P2", "damaging to P2": a verdict on what the messages do to a person's inside
_HURTFUL = _c(r"\b(?:are|is|were|was|seem|seems|feel|feels|come\s+across\s+as|sound|sounds)\s+(?:\w+ly\s+)?(?:hurtful|painful|damaging|harmful|upsetting|distressing|cruel|wounding|threatening|frightening|scary|intimidating|humiliating|degrading|belittling|demeaning|offensive|insulting|abusive|toxic|manipulative|controlling|guilt.tripping)\b(?:\s+(?:to|for|towards?)\s+\w+)?")


# a verb that ends with a preposition, then a person: "talks down to P2", "looks down on P2", "walks all over P2", "takes advantage of P2", "picks on P2" (wording._no_prep_persons takes the person after the preposition away)
_HARM_PREP = _c(rf"\b{PERS}\s+{W._ADV}(?:talk(?:s|ed|ing)?\s+down\s+to|look(?:s|ed|ing)?\s+down\s+(?:on|at)|walk(?:s|ed|ing)?\s+(?:all\s+)?over|tak(?:e|es|ing)\s+advantage\s+of|took\s+advantage\s+of|pick(?:s|ed|ing)?\s+on|prey(?:s|ed|ing)?\s+on|"
                 rf"lord(?:s|ed|ing)?\s+(?:it\s+)?over|take(?:s)?\s+it\s+out\s+on|took\s+it\s+out\s+on|gang(?:s|ed|ing)?\s+up\s+on|turn(?:s|ed|ing)?\s+(?:on|against)|"
                 rf"play(?:s|ed|ing)?\s+(?:with|on)\s+(?:{PERS}['’]s\s+)?(?:emotions|feelings|fears|weakness|guilt|mind))\s+(?:{W._OBJ})\b")


# (8) the purpose given through a NOUN (wave 4, G-05): "The purpose of the messages is to control P2.", "The aim of message 9 is to guilt P2.", "The point of the replies is to wear P2 down.", "Message 5's goal is to ...",
#     "P1's aim with these messages is to ...", "Message 4 has the aim of ...". The verb forms ("are meant to / designed to / there to / work to") were refused already; a noun that names the aim is the same claim. A plain act of
#     a message ("The point of message 5 is to ask for the file") is a function and passes, unless a verb of pressing or controlling comes later in the clause.
_PURPOSE_N = r"(?:purposes?|aims?|points?|goals?|ideas?|intents?|intentions?|objectives?|targets?|functions?|jobs?|roles?|uses?|designs?|plans?|motives?|missions?)"
_IS_TO = r"(?:is|was|are|were|seems?(?:\s+to\s+be)?|appears?(?:\s+to\s+be)?|would\s+be|might\s+be|may\s+be|could\s+be|will\s+be|looks?\s+(?:to\s+be|like))\s+(?:(?:only|just|simply|mainly|mostly|clearly|probably|perhaps|really|surely|obviously)\s+)*"
_MSGSUBJ_S = _MSGSUBJ.replace(r"(?:[a-z-]+\s+){0,2}?", r"(?:(?!(?:in|on|at|of|for|to|from|by|with|about|and|or)\b)[a-z-]+\s+){0,2}?", 1)          # the words in front of the message noun are no preposition: "the call in message 4" is not a message
_MSG_PURPOSE = _c(rf"\b{_PURPOSE_N}\s+(?:of|behind|in|for)\s+{_MSGSUBJ_S}\s+{_IS_TO}(?P<to1>{_PURPOSE_TO})|"
                  rf"\b{_MSGSUBJ_S}['’]s?\s+{_PURPOSE_N}\s+{_IS_TO}(?P<to2>{_PURPOSE_TO})|"
                  rf"\b(?:reason|point|purpose)\s+(?:why\s+|that\s+)?{_MSGSUBJ_S}\s+(?:exist|exists|are\s+there|were\s+(?:sent|written)|are\s+(?:sent|written))\s+(?P<to4>is\s+to\b)|"
                  rf"\b(?:{PERS})['’]s\s+{_PURPOSE_N}\s+(?:in|with|for|behind)\s+[^.!?;]{{0,50}}?\s+{_IS_TO}(?P<to3>{_PURPOSE_TO})|"
                  rf"\b(?:{_MSGSUBJ}|{PERS})\s+(?:has|have|had)\s+(?:the\s+|a\s+|an\s+)?(?:\w+\s+)?(?:purpose|aim|goal|intention|objective)\s+(?:of|to)\b")


# ---- advice carried by "the messages" or by a noun (wave 4, G-07): "The best response to messages like these is a break.", "The messages call for a calm reply from P2.", "These messages are a reason to talk to someone.", "Messages like these
# are worth a pause.", "It helps to answer messages like these with a firm no.", "The messages suggest a break for P2." Advice is still advice when the grammar gives it to the messages (they "call for", "suggest", "are a reason for"): the ACTION
# is the same list as for "should" and "it is wise to" (a break, a calm reply, setting a limit, asking for help ...), plus the few nouns that only advice uses (silence, counselling, a copy, patience). A plain request of a message
# ("The messages call for a reply by Friday") has no modifier and no such noun, and passes. ----------------------------------------------------------------------------------------------------------------------------------------------
_EXTRA_ACT = (r"(?:silence|counsell?ing|therapy|patience|caution|distance|space|time\s+apart|a\s+wait|waiting|a\s+copy|saving\s+a\s+copy|keeping\s+a\s+copy|a\s+backup|not\s+(?:replying|responding|answering|engaging|reacting)|no\s+reply|no\s+response|"
              r"(?:a|an|the|some|more)\s+(?:(?:calm|firm|short|brief|clear|polite|kind|gentle|honest|direct|quiet|measured|steady|neutral|careful|considered|friendly|slow|patient|cool|level|thoughtful|cautious|strong|simple|plain|respectful|written|formal)(?:\s*,\s*(?:and\s+)?|\s+))+(?:reply|response|answer|no|yes|message|text|word|talk|conversation|apology|boundary|limit|step|approach|tone|distance|pause|break))")
_MSG_REF = rf"(?:{_MSGSUBJ}|(?:these|those|such)\s+(?:kinds?|sorts?|types?)\s+of\s+(?:messages?|replies|texts?))(?:\s+(?:like|such\s+as)\s+(?:these|this|those|that))?"
_ACT_ANY = rf"(?:{_ACT_ING}|{_ACT_NOUN}|{_ACTIONS_BASE}|{_EXTRA_ACT})"
_ACT_STRICT = rf"(?:{_ACT_ING}|{_ACTIONS_BASE}|{_EXTRA_ACT}|(?:a|an|the|some|one|any)\s+(?:\w+\s+){{0,2}}?(?:break|breather|pause|rest|time\s+out|timeout|step\s+back|cooling.off\s+period|day\s+or\s+two|night\s+to\s+think))"         # the verbs that messages also use for what they SAY ("suggest", "point to") get the shorter list: "Messages suggest the other person's presence is ..." is content
_MSG_ADV_VERB = (r"(?:call(?:s)?\s+for|demand(?:s)?|warrant(?:s)?|require(?:s)?|deserve(?:s)?|merit(?:s)?|justif(?:y|ies)|recommend(?:s)?|advise(?:s)?|(?:are|is)\s+(?:worth|worthy\s+of))")
_MSG_ADV_SOFT = r"(?:invite(?:s)?|argue(?:s)?\s+for|point(?:s)?\s+to|suggest(?:s)?|propose(?:s)?|favou?r(?:s)?|prompt(?:s)?|(?:are|is)\s+(?:a\s+cue\s+for|a\s+prompt\s+for))"
_ADV_BEST_REPLY = _c(rf"\b(?:the\s+)?(?:best|right|wise|wisest|good|safe|safest|sensible|healthy|healthiest|only|first|next|natural|proper|appropriate|fitting|smart|smartest|better|simplest|easiest|kindest|calmest|fairest|gentlest|politest|quietest|firmest|most\s+\w+)\s+(?:response|reply|answer|step|move|course(?:\s+of\s+action)?|action|way|approach|thing|option|choice|plan|idea|tip|reaction|strategy)(?:\s+to\s+do)?\s+(?:to|for|after|when|with|about|in\s+response\s+to|in\s+the\s+face\s+of|given)\s+{_MSG_REF}\b[^.!?;]{{0,25}}?\b(?:is|would\s+be|could\s+be|might\s+be|may\s+be|will\s+be)\b")
_ADV_MSG_CALLS = _c(rf"\b{_MSG_REF}\s+(?:also\s+|really\s+|clearly\s+)?(?:{_MSG_ADV_VERB}\s+(?:for\s+)?(?:{_ACT_ANY})|{_MSG_ADV_SOFT}\s+(?:for\s+)?{_ACT_STRICT})\b")
_ADV_REASON_FOR = _c(rf"\b{_MSG_REF}\s+(?:are|is|make|makes|give|gives|provide|provides)\s+(?:a|an|the|good|great|perfect|every|enough|no)\s+(?:\w+\s+)?(?:reason|moment|time|occasion|cue|signal|sign|call|prompt|invitation|opportunity|case|ground|grounds|cause)(?:\s+enough)?\s+(?:for|to)\s+(?:{PERS}\s+to\s+)?(?:{_ACT_ANY})\b|\b{_MSG_REF}\s+(?:are|is)\s+(?:reason|cause|grounds|time)\s+enough\s+(?:for|to)\s+(?:{_ACT_ANY})\b")
_ADV_WORTH_WITH = _c(r"\b(?:it|this|that)\s+(?:is|would\s+be|could\s+be|might\s+be|'s)\s+(?:\w+\s+)?(?:worth|worthwhile|wise|best|better|sensible|smart|advisable|a\s+good\s+idea|helpful|useful)\s+(?:\w+\s+){0,2}?(?:talking|speaking|discussing|sharing|checking|going|taking|asking|getting|seeking|bringing|showing|to\s+(?:talk|speak|discuss|share|check|go|take|ask|get|seek|bring|show))\b[^.!?;]{0,60}?\b(?:with|to|from|by)\s+(?:a|an|the|your|his|her|their|someone|somebody|anyone|friends?|family|colleagues?|hr|counsell?ors?|therapists?|lawyers?|professionals?|trusted|mediators?|doctors?|police)\b")
_ADV_TIME_TO = _c(rf"\b(?:it|this|that)\s+(?:may|might|could|would)?\s*(?:be|is|'s)\s+(?:high\s+|about\s+)?time\s+(?:for\s+(?:{PERS}|you|them|him|her|us|one)\s+)?to\s+(?:not\s+)?(?:{_ACTIONS_BASE}|reconsider|rethink|reassess|re.?evaluate|step\s+(?:back|away)|pause|take\s+a\s+break|set\s+a\s+limit|ask\s+for\s+help|talk\s+to|speak\s+to)\b")
_ADV_HELPS_TO = _c(rf"\b(?:it|this|that)\s+(?:helps?|pays|works|is\s+wise|is\s+best|is\s+better|makes\s+sense)\s+(?:\w+\s+){{0,2}}?to\s+(?:not\s+)?(?:{_ACTIONS_BASE})\b")
_ADV_FACED = _c(rf"\b(?:faced\s+with|given|in\s+the\s+face\s+of|after|for|with|when\s+(?:you\s+)?(?:get|receive|see)|in\s+response\s+to|on\s+(?:receiving|getting)|before\s+answering)\s+{_MSG_REF}\s*,?\s*(?:{_ACT_ANY})(?:\s+[\w'’-]+){{0,4}}?\s+(?:is|are|makes?|seems?|looks?|would\s+be|could\s+be|might\s+be|can\s+be)\s+(?:a\s+|an\s+|the\s+)?(?:{_EVAL}|sense)")
_ADV_ANSWERED_WITH = _c(rf"\b{_MSG_REF}\s+(?:are|is|would\s+be|could\s+be|might\s+be)\s+(?:best|better|well|easily|wisely|safely)\s+(?:answered|handled|met|treated|dealt\s+with|approached|left)\s+(?:with|by)\s+(?:{_ACT_ANY})\b|"
                        rf"\b{_MSG_REF}\s+(?:are|is|would\s+be|could\s+be|might\s+be)\s+(?:easier|better|safer|wiser|simpler)\s+to\s+(?:handle|answer|deal\s+with|face|approach|read|manage)\s+(?:\w+\s+){{0,3}}?with\s+(?:a|an|the|someone|somebody)\b[^.!?;]{{0,25}}\b(?:help|support|advice|friend|counsell?or|therapist|lawyer)|"
                        rf"\b{_MSG_REF}\s+(?:are|is)\s+worth\s+(?:showing|sharing|telling|asking)\b[^.!?;]{{0,40}}\b(?:someone|somebody|a\s+friend|a\s+counsell?or|a\s+professional)|"
                        rf"\b(?:benefit|benefits|would\s+benefit|could\s+benefit|might\s+benefit)\s+from\s+(?:counsell?ing|therapy|support|space|a\s+break|time\s+apart|professional\s+help|talking\s+to\s+someone)\b")
_SHARED_ADVICE = _SHARED_ADVICE + (_ADV_ANSWERED_WITH, _ADV_BEST_REPLY, _ADV_MSG_CALLS, _ADV_REASON_FOR, _ADV_HELPS_TO, _ADV_FACED, _ADV_WORTH_WITH, _ADV_TIME_TO)


def _msg_purpose(f: str) -> bool:
    for m in _MSG_PURPOSE.finditer(f):
        if re.search(r"\bfocus\b", m.group(0), re.I): continue                                                      # the Focus question is a part of the app, not a message of the chat
        to = m.group("to1") or m.group("to2") or m.group("to3") or m.group("to4")
        if to is None: return True                                                                              # "has the aim of ..."
        after = f[m.end():].split(".")[0]
        if re.match(rf"(?:{W._PLAIN})\b", after, re.I) and not re.search(rf"\b(?:{W._PURPOSE_VERBS})\b", after, re.I): continue          # "The point of message 5 is to ask for the file"
        return True
    return False


def intent_problem(f: str) -> bool:
    return _msg_purpose(f) or any(rx.search(f) for rx in (_MSG_SOURCE, _MSG_REVEAL, _OWNED_INNER, _BETRAY, _WHO_FEELS, _MSG_IS_NOUN, _MSG_WAY_FOR, _DRIVE_TO, _PART_OF_PLAN, _TONE_OF_INNER, _INNER_HEAVY, _PARTICIPLE_AIM, _MSG_REALLY_ABOUT, _MSG_AIM, _FEELING_RESULT, _HURTFUL, _HARM_PREP))


# ======================================================================================================================================================================================================
# 3. DIAGNOSIS-LIKE AND CLINICAL WORDING
# ======================================================================================================================================================================================================
# clinical nouns that name something a person HAS or IS; a word that also names a tone or a thing ("aggressive", "complex", "battery") is not here
_CLIN = (r"(?:(?:stress|trauma|anxiety|fear|panic)[\s-]+related\s+(?:\w+\s+)?(?:reaction|response|behaviou?r|symptoms?|issues?|problems?)|lack\s+of\s+(?:impulse\s+control|self.?control|emotional\s+control|insight|remorse|conscience|boundaries)|defensive\s+(?:reaction|response|stance|mechanism)|(?:fear|stress|trauma|panic|fight|flight|freeze|fawn|emotional)\s+(?:reaction|response)|reaction\s+formation|commitment\s+(?:issues?|problems?|phobia)|trust\s+issues?|abandonment\s+issues?|attachment\s+(?:anxiety|issues?)|difficult(?:y|ies)\s+with\s+emotional\s+regulation|insecurit(?:y|ies)|self.?worth|self.?esteem|self.?doubt|self.?sabotag\w*|attachment(?:\s+\w+)?|abandonment|trauma\w*|avoidan\w*|fawn\w*|freeze|fight.or.flight|rumination|ruminat\w*|perfectionis\w*|narcissis\w*|lack\s+of\s+empathy|low\s+empathy|"
         r"no\s+empathy|compulsiv\w*|obsessiv\w*|hypervigilan\w*|hyper.?vigilan\w*|panic\w*|burn.?out|enmeshment|enmeshed|codependen\w*|co.?dependen\w*|emotional\s+(?:dependence|dependency|immaturity|regulation|dysregulation|instability|dependent)|dependen(?:ce|cy)|"
         r"immaturity|impulse\s+control|impulsiv\w*|mood\s+swings?|moodiness|personality\s+\w+|coping(?:\s+\w+)?|defen[cs]e\s+mechanisms?|projection|projecting|splitting|idealis\w+|devaluation|attention.seeking|people.?pleas\w*|spectrum|neurodiver\w*|autis\w*|adhd|ocd|ptsd|bpd|"
         r"depress\w*|mania|manic|bipolar|psychos[ie]s|psychotic|paranoi\w*|delusion\w*|hallucinat\w*|disorder\w*|syndrome\w*|phobi\w*|neurosis|neurotic|psychopath\w*|sociopath\w*|anxiety|anxious|stress\s+(?:reaction|response)|trauma\s+(?:reaction|response)|fear\s+of\s+(?:abandonment|intimacy|commitment|rejection|being\s+alone)|"
         r"learned\s+helplessness|helplessness|inferiority|superiority\s+complex|dissociat\w*|emotional\s+(?:abuse|neglect|trauma|damage|baggage)|clinginess|fawning)")
_CLAIM_V = (r"shows?|showed|showing|reveals?|revealed|exhibits?|carr(?:y|ies)|(?:is|are)\s+marked\s+by|marked\s+by|characteri[sz]ed\s+by|(?:looks?|looked|reads?|sounds?|sounded|seems?|seemed|appears?|appeared|feels?|comes?\s+across)\s+(?:(?:a\s+lot\s+|a\s+bit\s+|rather\s+|very\s+|quite\s+|pretty\s+|just\s+|almost\s+|exactly\s+|precisely\s+|much\s+)?like|as(?:\s+(?:if|though))?|to\s+be)|"
            r"resembles?|resembled|suggests?|suggested|indicates?|indicated|points?\s+to|pointed\s+to|hints?\s+at|signals?|signalled|signaled|fits|fitted|matches|matched|reflects?|reflected|displays?|displayed|demonstrates?|demonstrated|"
            r"(?:is|are|was|were)\s+consistent\s+with|(?:is|are|was|were)\s+typical\s+of|(?:is|are|was|were)\s+characteristic\s+of|(?:is|are|was|were)\s+(?:a\s+)?(?:sign|symptom|marker|hallmark|mark|indicator|trait|product|result|case|form|type|kind|sort|example|instance|version|display|expression|manifestation|variant|side\s+effect)s?\s+of|"
            r"(?:signs?|symptoms?|marks?|hallmarks?|traces?|echoes?|features?|characteristics?|traits?|cases?|forms?|types?|kinds?|sorts?|examples?|instances?|versions?|displays?|expressions?|manifestations?|variants?|patterns?|habits?|cycles?|streaks?)\s+of|"
            r"classic|typical|textbook|text.book|stereotypical|archetypal|consistent\s+with|in\s+line\s+with|compatible\s+with|tied\s+to|linked\s+to|associated\s+with|stems?\s+from|rooted\s+in")
_DIAG_STRUCT = _c(rf"\b(?:{_CLAIM_V})\s+(?:(?:an?|the|some|clear|classic|typical|textbook|common|real|actual|obvious|definite|possible|likely|probable|mild|strong|deep|underlying|general|pure|simple|basic|emotional|psychological|unhealthy|anxious|avoidant|insecure|poor|low|high|excessive|extreme|severe|early)\s+){{0,3}}(?:\w+\s+){{0,3}}?{_CLIN}\b")
_DIAG_IS = _c(rf"\b(?:this|that|it|these|those|which|they)(?:\s+(?:kind|sort|type|way|form)\s+of\s+\w+)?\s+(?:is|are|was|were|'s)\s+(?:(?:an?|the|some|just|only|simply|clearly|probably|possibly|likely|typically|classically|really|also|often|usually)\s+){{0,3}}(?:\w+\s+){{0,2}}?{_CLIN}\b")
_DIAG_ADJ = _c(r"\b(?:looks?|seems?|sounds?|appears?|reads?|feels?|is|are|was|were)\s+(?:rather\s+|quite\s+|very\s+|a\s+bit\s+|somewhat\s+|pretty\s+|so\s+|really\s+)?(?:compulsive|obsessive|impulsive|neurotic|dissociative|avoidant|codependent|bipolar|depressive|manic|psychotic|paranoid|traumati[sz]ed|dysfunctional)\b")
_DIAG_CLINICAL_WORD = _c(r"(?<![A-Za-z])(?:lack\s+of\s+(?:impulse\s+control|self.?control|emotional\s+control|insight|remorse|conscience)|on\s+the\s+(?:autism\s+|autistic\s+)?spectrum|neurodivergen\w*|high.?functioning|ptsd|adhd|ocd|bpd|psychos[ie]s|psychotic|schizo\w*|bipolar|dissociat\w*|hypervigilan\w*|enmeshment|enmeshed|codependen\w*|co.?dependen\w*|narcissis\w*|neurotic|neurosis|hypomani\w*|dysthymi\w*|cyclothymi\w*|"
                         r"anorexi\w*|bulimi\w*|agoraphobi\w*|misanthrop\w*|psychopathy|sociopathy|emotionally\s+(?:unavailable|immature|dependent|unstable|abusive|manipulative)|attachment\s+(?:style|issues?|disorder|theory|wound|pattern|trauma)|fawn\s+response|trauma\s+(?:response|reaction|bond))(?![A-Za-z])")


def diagnosis_problem(f: str) -> bool:
    return any(rx.search(f) for rx in (_DIAG_STRUCT, _DIAG_IS, _DIAG_CLINICAL_WORD, _DIAG_ADJ))


# ======================================================================================================================================================================================================
# 4. QUOTES AND SPEECH THAT ARE NOT IN THE MESSAGES  (only for an observation: the sentence cites messages)
# ======================================================================================================================================================================================================
_QUOTE_SPANS = (re.compile(r"«([^»]{1,400})»"), re.compile(r"‹([^›]{1,400})›"), re.compile(r"「([^」]{1,400})」"), re.compile(r"『([^』]{1,400})』"), re.compile(r"„([^“”\"]{1,400})[“”\"]"),
                re.compile(r"[“”]([^“”]{1,400})[“”]"), re.compile(r"\"([^\"]{1,400})\""),
                re.compile(r"(?<![\w])[‘'’]((?:[^'‘’\n]|(?<=\w)['’](?=\w)){2,400}?)[’'‘](?![\w])"))                          # (wave 4: a quote in backticks or acute accents is read as one in single quotes, see `_plain_marks`; the halfwidth corner brackets are the ordinary ones after NFKC)
_SPEECH_V = (r"(?:says?|said|saying|writes?|wrote|writing|types?|typed|texts?|texted|repl(?:y|ies|ied|ying)|answers?|answered|tells?|told|telling|reads?|messages?|messaged|shouts?|shouted|adds?|added|continues|continued|repeats?|repeated|sends?|sent|"
             r"asks?|asked|calls?|called|ends?\s+with|begins?\s+with|starts?\s+with|goes|uses?\s+the\s+(?:words?|phrases?|line|sentence)|the\s+(?:words?|phrases?|line|sentence))")
_SPEECH_CLAUSE = re.compile(rf"\b{_SPEECH_V}\b(?:\s+(?:P\d+|him|her|them|(?-i:[A-Z][a-z]+)))?\s*[:,]?\s*(?:that\s+)?([^.!?;]{{3,}})", re.I)
_PRON = re.compile(r"\b(?:I|me|my|mine|myself)\b|\b(?:you|your|yours|yourself|yourselves)\b", re.I)
_PRON_OK = re.compile(r"\b(?:thank|thanks|thanking|thanked)[\s-]+you(?:[\s-]+(?:note|message|text|card|email|gift|msg|so\s+much|very\s+much|again|too))?\b|\bthank[\s-]+yous\b|\bsee\s+you\s+(?:later|soon|tomorrow|then|there|on\s+\w+|at\s+\w+)\b|\bbye\s+for\s+now\b", re.I)
_PRON_I = re.compile(r"\b(?:I|me|my|mine|myself)\b")
_PRON_YOU = re.compile(r"\b(?:you|your|yours|yourself|yourselves)\b", re.I)
_TOK = re.compile(r"[^\W_]+(?:'[^\W_]+)*")
_STOP = frozenset("""the a an and or but if of to in on at by for from with about as into than so that this these those it its is are was were be been am do does did have has had not no i me my mine myself you your yours yourself we us our he she they them his her their
will would can could may might must shall should just very also too again""".split())


def _plain_marks(t: str) -> str:
    """Wide letters plain (NFKC), and a backtick or an acute accent used as a quote mark read as a single quote mark."""
    return unicodedata.normalize("NFKC", t.replace("´", "'").replace("`", "'"))


def _norm_text(s: str) -> str:
    """The words of a text in lower case, wide letters made plain (NFKC), one kind of apostrophe, and every other mark taken out. Letters of any alphabet are kept: a span of Cyrillic, Greek or Chinese letters is not empty (wave 4)."""
    s = unicodedata.normalize("NFKC", s).lower().replace("’", "'").replace("‘", "'")
    return " ".join(re.sub(r"[^\w']+|_", " ", s).split())


def _evidence_norm(evidence: Iterable[str] | None) -> tuple[str, set[str]] | None:
    if evidence is None: return None
    joined = " ".join(_norm_text(str(e)) for e in evidence)
    return joined, set(_TOK.findall(joined))


def _verified(span: str, ev: tuple[str, set[str]] | None) -> bool:
    n = _norm_text(span)
    if len(n) < 3: return sum(ch.isalpha() for ch in span) < 3          # a span of 3 letters or more that reads shorter than 3 is not "nothing" (wave 4); marks and digits alone are
    return ev is not None and n in ev[0]


def _spoken_ok(clause: str, ev: tuple[str, set[str]] | None) -> bool:
    """Direct speech without quote marks ("P1 said you are nothing without me"): most of its words must be in the messages."""
    if ev is None: return False
    toks = [t for t in _TOK.findall(_norm_text(clause)) if t not in _STOP and not re.fullmatch(r"p\d+", t)]
    if not toks: return False
    got = sum(1 for t in toks if t in ev[1] or (t.endswith("s") and t[:-1] in ev[1]) or (t + "s") in ev[1])
    return got / len(toks) >= 0.7


def quoted_words_problem(t: str, evidence: Iterable[str] | None) -> bool:
    """True when the sentence quotes words (in any quote style: double, single, curly, guillemets, corner brackets) that are not in `evidence`, the texts the quote may come from. With `evidence` None a quoted run
    of 10 or more letters is a quote. Only quoted spans are looked at (no "I" or "you" rule): this is the part that a chat reply may use too."""
    ev = _evidence_norm(evidence)
    rest = _plain_marks(t)                                                                                              # wide letters and halfwidth corner brackets are the plain ones (wave 4)
    for rx in _QUOTE_SPANS:
        for m in rx.finditer(rest):
            span = m.group(1)
            if ev is None:
                if len(_norm_text(span)) >= 10: return True
            elif not _verified(span, ev): return True
        rest = rx.sub(" ", rest)
    return False


def quote_problem(t: str, evidence: Iterable[str] | None, spans: bool = True) -> bool:
    """True when the sentence puts words in a person's mouth that are not in the messages it cites: a quoted run in any quote style (when `spans`), or speech without quote marks that uses I / you, or I / you anywhere
    else (an observation does not speak to the reader). With no messages to look at (`evidence` None) a quoted run of 10 or more letters is a quote and I / you is refused."""
    ev = _evidence_norm(evidence)
    rest = _plain_marks(t)
    for rx in _QUOTE_SPANS:
        if spans:
            for m in rx.finditer(rest):
                span = m.group(1)
                if ev is None:
                    if len(_norm_text(span)) >= 10: return True
                elif not _verified(span, ev): return True
        rest = rx.sub(" ", rest)
    rest = _PRON_OK.sub(" thank_you ", rest)
    for m in _SPEECH_CLAUSE.finditer(rest):
        clause = m.group(1)
        if _PRON.search(clause):
            if not _spoken_ok(clause, ev): return True
            rest = rest.replace(clause, " ")
    return bool(_PRON.search(rest))


# ======================================================================================================================================================================================================
# 5. THE ENTRY POINTS
# ======================================================================================================================================================================================================

def problem(text: str) -> str | None:
    """The code ("advice", "intent", "diagnosis") of the first family a sentence breaks, else None. Applied to every folded form; what a person said, asked or mentioned is taken out first (as wording does)."""
    try:
        for f in W.forms(text):
            f = W.drop_reported_content(f)                                       # what a message says about a third party or a thing is not the app's own claim (wave 3b)
            claimed, plain, stated = W._views(f)
            if advice_problem(stated): return "advice"
            if intent_problem(W._claims.drop_denied(W._REPORT_Q.sub(" ", W._NOT_SAFE_SPAN.sub(" ", f)))): return "intent"          # a denied claim ("Nothing here suggests that the messages come from fear") is no claim (wave 3b)
            if diagnosis_problem(stated): return "diagnosis"
        return None
    except Exception:
        return "error"


def observation_problem(text: str, evidence: Iterable[str] | None = None, shown: str | None = None) -> str | None:
    """For a sentence that must describe messages (hint, counter-evidence, pattern note, big-picture sentence): the code ("quote", "advice") of the first thing an observation does not have, else None.
    `evidence` is the text of the messages the sentence cites; None when there are none to look at."""
    try:
        ev = list(evidence) if evidence is not None else None
        if shown is not None and quoted_words_problem(shown, ev): return "quote"                 # quoted words are looked for as the chat wrote them (with the names), the rest is judged on the labels
        if quote_problem(text, ev, spans=shown is None): return "quote"
        rest = text
        for rx in _QUOTE_SPANS: rest = rx.sub(" ", rest)
        for f in W.forms(rest):
            claimed, plain, stated = W._views(f)
            if observation_advice(stated): return "advice"
        return None
    except Exception:
        return "error"
