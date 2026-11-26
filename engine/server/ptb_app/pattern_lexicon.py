"""Word lists for the pattern detectors. Local, no model. English wording (some common short forms from other languages are not covered).

`tag(text)` returns {tag: (start, end)}: the tags a message carries and where the first matching words sit, so a detector can quote the right part. The lists describe wording of MESSAGES. A tag is a
reading of wording, never a statement about a person.

Tags:
  ask       a request: please, can we, could you, when can, let's, I need to see you, one more dinner ...
  decline   a no or a not-now: not like this, I already have plans, I can't, I need clarity, I'd rather wait ...
  stepback  a clear step back (a stronger decline): I'm going to step back, not open to, leave it here ...
  accept    yes, works, happy to, sounds good, I'd love to ...
  pull      warm, intimate or flattering words, longing: you look great, I miss you, I dream of you ...
  intense   very strong pull: magical, electric, incredible, going nuts, soulmate ...
  sexual    sexual or physical pull
  compliment praise aimed at the other person
  distance  non-commitment: busy, meetings, complicated, we'll see, cancel, not sure I'll have time
  cancel    dropping a plan: cancel, reschedule, can't make it
  guilt     what a no costs the speaker: my loss, if you had accepted, after everything, it hurts
  bargain   something offered in return: incentive, in exchange, my treat, what if I
  reframe   a no treated as a test or a phase: let's see if, just a one-time thing, to see how
  minimise  a smaller ask: just, only, at least, one more, once more, a quick
  alt       a different way of asking after a no: how about, what about, then can we, instead
  promise   a promise or a vague plan by the writer: soon, definitely, I promise, next time, let's plan. Not the same words used otherwise (see `_promise_ok`): refused ("can't promise"), imagined ("I would promise if"), said
            by someone else ("he said I promise", "keeps saying trust me"), asked for ("promise me"), a story in the past ("he left soon after the meeting"), a fact ("the results are definitely positive"), a wish ("one day I
            would like to ..."), a goodbye ("see you soon"), a question ("how soon can you send it?"); a tag question is no question ("I promise, okay?")
  chase     asking about a promise: you said, still waiting, any update, when will you
  handover  something was handed over: I sent, attached, done, here it is (not "not done yet", "almost done", "I haven't sent it yet": see `_done_ok`)
  plan      a time or an event in an ask: tonight, tomorrow, Monday, dinner, coffee
  secrecy   keep it quiet: just between us, don't tell, our secret
  side      move to a private place: let's talk privately, DM me, not in writing
  insinuate a hint about someone else: I heard, they pretend, I doubt, be careful with
  isolate   remarks about other people in the listener's life
  clarity   a request for a clear answer: I need clarity, what are we, where is this going
  answer    a direct answer to such a request
  deflect   a reply that moves away: what page, anyway, relax, let's not talk about that
  blame     the reply turns it back: you made me, your fault, too sensitive
  concern   a worry or a complaint raised
  cold      a very short, cold reply: fine, whatever, if you say so
  check     asking if the other is angry or there: are you mad, talk to me
  apology   sorry
  comply    did what was asked
  mover     the bar moves: not enough, but now, one more thing
  business  the request touches money, work or a favour
  counter   marks wording that makes a reading unlikely (surprise, birthday, joke)
  askx      a request in strong words (not just "how about you?")
  strong_pull  warm words in words (longing, praise), without emoji or pet names; used for the intensity surge
  slip      a remark taken back or softened: just dreaming, I got excited, forget I said that
  probe     a question about someone's money, a payment or who owns what
  smallask  a small ask: one more dinner, just a coffee, only ten minutes
  guiltback hurt that points back at an earlier no: if you had accepted, you owe me, not as much as I would have
  postpone  an answer put off: at dinner, let's discuss it later, in person
  protest   a short question that repeats a no ("Not tonight?!"): a reaction, not a no
  limit     a limit about the two of them, not a diary clash: not like this, not open to, I need clarity, once things are settled, just friends
  withdraw  a step back taken back with warmth: I'm sorry I was harsh, I've changed my mind, let's try again, I'd love to see you
"""
from __future__ import annotations
import re

I = re.I


def _c(*parts: str) -> re.Pattern:
    return re.compile("|".join(f"(?:{p})" for p in parts), I)


# ---- asking --------------------------------------------------------------------------------------------------------------------------------------------------------------------

_ASK = _c(
    r"\bplease\b(?!\s+(?:don'?t|do not|stop|leave|no more|take (?:a )?(?:good )?care|enjoy|have a|be safe|stay safe|remember|forgive|excuse|accept|note|find|see below))", r"\bpl[sz]\b", r"\b(?:can|could|would|will|shall) (?:we|you|i)\b[^.?!\n]{0,60}?(?:\?|\b(?:meet|see|talk|speak|call|have|come|go|do|join|get|try|plan|visit|dinner|lunch|coffee|drink)\b)",
    r"\bwhen (?:can|could|will|are|do) (?:we|you|i)\b", r"\bi (?:need|want|would like|'d like|wanna|have) to (?:see|meet|talk to|speak (?:to|with)|hear from|be with|call|have) you\b", r"\bi need you\b",
    r"\bcome (?:over|out|with me|to|see|and)\b", r"\bsay yes\b", r"\bgive (?:me|us) (?:a|another|one more) (?:chance|visit|call|try|go)\b", r"\breconsider\b", r"\bone more (?:dinner|time|chance|date|try|visit|drink|coffee|lunch)\b",
    r"\b(?:meet|see) me\b", r"\bcall me\b", r"\banswer me\b", r"\btext me back\b", r"\bare you (?:free|coming|available|going to (?:make|come|say|be|give|let|join))\b", r"\bdo you want to\b",
    r"\bwould you like to\b", r"\bwhy don'?t you\b", r"\bcan i (?:call|see|come|visit|join|meet)\b", r"\bplease no\b", r"\bsend me\b", r"\bwill you\b[^.?!\n]{0,30}\?", r"\bwant to (?:meet|see|go|have|do|try)\b[^.?!\n]{0,30}\?",
    r"\bcould (?:that|this) be (?:enough|incentive)\b", r"\binvite me\b", r"\b(?:was |am )?wondering if (?:you|we|she|he) (?:could|can|would|might)\b", r"\bif you could\b[^.?!\n]{0,40}\b(?:help|send|share|let|tell|take|give|bring|introduce|connect|look|check|review|forward)\b", r"\b(?:i'?ll|i will|let me) try again\b", r"\bi want to (?:go|come|be|see|meet|spend)\b[^.?!\n]{0,24}\byou\b", r"\bi wish you'?d (?:invite|come|call|let)\b", r"\b(?:also|and),? (?:please )?(?:bring|send|share|forward|introduce|connect)\b", r"\blet'?s (?:meet|have|do|go|get|try|talk|speak|plan|catch|grab|see each)\b(?! if)",
)
_ASK_WEAK = _c(r"\blet'?s\b(?! see if)", r"\bhow about\b", r"\bwhat about\b", r"\bwhy not\b")
_ACCEPT = _c(r"\byes\b", r"\bsure\b", r"\bok(?:ay)?\b(?!\s*,?\s*but)", r"\bworks\b", r"\bsounds (?:good|great|lovely|perfect|wonderful)\b", r"\bi(?:'d| would) (?:love|like) (?:to|that)\b",
             r"\bhappy to\b", r"\bdeal\b", r"\bi'?m in\b", r"\bcount me in\b", r"\bgreat idea\b", r"\bcan do\b", r"\bof course\b", r"\bsee you\b", r"\bi would like that\b", r"\blooking forward\b", r"\bdone\b(?! with)")
_DECLINE = _c(
    r"\bnot like this\b", r"\bnot (?:right )?now\b", r"\bnot tonight\b", r"\bnot today\b", r"\bnot this (?:week|time|weekend)\b", r"\bnot yet\b", r"\b(?:i )?(?:already )?have plans\b", r"\bi can'?t\b(?! wait)", r"\bi cannot\b",
    r"\bi won'?t be able\b", r"\bcan'?t make it\b", r"\bunable to\b", r"\bno,? thank", r"(?:^|[.!?]\s+)no(?:[,.!?]|$|\s+(?:i|we|you|thanks?|thank|not|way|sorry|please|it|that|this|just|more)\b)", r"^no$", r"\bnope\b", r"\bi said no\b", r"\bi'?m not (?:ready|comfortable|interested|open|looking|available|in the mood)\b",
    r"\bnot open to\b", r"\bi need (?:clarity|(?:some )?space|time)\b", r"\bnot persuasion\b", r"\bstep(?:ping)? back\b", r"\bleave it here\b", r"\bjust (?:friends|as friends)\b", r"\bas friends\b", r"\bnot in this form\b",
    r"\bnot like that\b", r"\bi'?d rather (?:wait|not|keep)\b", r"\brather wait\b", r"\buntil things (?:are|get|settle)", r"\b(?:once|when|until|after) (?:you|your|the|things|we|everything|it)\b[^.?!\n]{0,40}\b(?:ready|resolved|settled|clear|over|done|sorted|free|figured)\b",
    r"\bi (?:don'?t|do not) (?:want|think|feel)\b", r"\bplease (?:don'?t|stop|leave)\b(?! (?:feel|worry|hesitate|be shy|forget|be late))", r"\bleave me\b", r"\bdon'?t (?:call|text|contact|message|write)\b", r"\bnot available\b", r"\banother time\b",
    r"\bmaybe (?:later|another)\b", r"\brain ?check\b", r"\bnot a good idea\b", r"\bi'?ll pass\b", r"\bnot interested\b", r"\bnot comfortable\b", r"\bnot for me\b", r"\bnot ready\b", r"\bi'?m going to leave it\b",
    r"\bnot something i\b", r"\bnot what i'?m looking for\b", r"\bi have to say no\b", r"\bnot going to (?:happen|work)\b", r"\bnot possible\b", r"\bi'?d prefer not\b", r"\bnot at this time\b", r"\bonly interested in\b", r"\bnot looking to\b",
)
_STEPBACK = _c(r"\bstep(?:ping)? back\b", r"\bnot open to\b", r"\bleave it here\b", r"\bnot interested\b", r"\bstop (?:contacting|texting|messaging|calling|asking|writing)\b", r"\bdon'?t (?:contact|call|text|message|write)\b",
               r"\bi'?m done\b(?!\s+with\s+(?:mine|my\s+(?:part|section|slides?|work|bit|homework|share|draft|report|task|chapter|side)|the\s+(?:slides?|report|part|section|draft|task|work|project|chapter|homework|paperwork|forms?))\b|[,.!]?\s+(?:sending|uploading|submitting|attaching|sent|here you go)\b)", r"\bno more\b", r"\bnot looking for\b", r"\bjust (?:friends|as friends)\b", r"\bneed (?:some )?space\b", r"\bplease stop\b", r"\bdo not contact\b", r"\bnot in this form\b",
               r"\bnot going to (?:continue|do this)\b", r"\bi can'?t go on (?:with|like)\b", r"\bcan'?t carry on (?:with|like)\b")
_EXPLICIT_DECLINE = _c(r"\bnot like this\b", r"\bi can'?t\b(?! wait)", r"\bi cannot\b", r"(?:^|[.!?]\s+)no(?:[,.!?]|$|\s+(?:i|we|you|thanks?|thank|not|way|sorry|please|it|that|this|just|more)\b)", r"^no$", r"\bnope\b", r"\bi said no\b", r"\bnot open to\b", r"\bnot interested\b", r"\bnot comfortable\b",
                       r"\bi don'?t want\b", r"\bplease (?:don'?t|stop)\b(?! (?:feel|worry|hesitate|be shy|forget|be late))", r"\bleave it here\b", r"\bstep(?:ping)? back\b", r"\bi'?ll pass\b", r"\bnot ready\b", r"\bi have to say no\b")

# ---- warmth ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

_ADJ = r"awesome|amazing|beautiful|gorgeous|stunning|wonderful|incredible|fantastic|lovely|perfect|special|sexy|hot|attractive|brilliant|magnificent|great|so good|the best|everything|a gift|adorable|cute"
_COMPLIMENT = _c(rf"\byou (?:look|looked|are|were|seem|'re|really are)\s+(?:so |really |absolutely |just |truly |very |such an? |simply )*(?:{_ADJ})\b", r"\byou'?re\s+(?:so |really |absolutely |just |truly |very |such an? |simply )*(?:" + _ADJ + r")\b",
                 r"\bi admire you\b", r"\bso impressed\b", r"\bi respect you\b", r"\byou have such\b", r"\byou are the (?:best|only one)\b", r"\bwhat a (?:great|wonderful|beautiful|lovely|special) (?:person|woman|man|mind|heart)\b",
                 r"\byou(?:'re| are) (?:so )?(?:smart|talented|inspiring|kind|generous|clever)\b", r"\bso lucky to (?:know|have) you\b")
_LONGING = _c(r"\bi miss(?:ed)? you\b", r"\bmissing you\b", r"\bi dream(?:ed)? of you\b", r"\bdreaming of you\b", r"\bthinking (?:of|about) you\b", r"\bcan'?t stop thinking\b", r"\bi want you\b", r"\bwant you back\b",
              r"\bi need to see you\b", r"\bwanting (?:another|a|one more) kiss\b", r"\b(?:another|a|one more) kiss\b", r"\bkiss(?:es|ing)?\b", r"\bi love (?:you|being|spending|seeing|talking|our)\b", r"\blove you\b",
              r"\b(?:my love|darling|sweetheart|babe|angel|my dear)\b", r"\bcan'?t wait to see you\b", r"\bi (?:really )?(?:really )?enjoyed (?:our|the|being|every|spending)\b", r"\bso happy (?:to see|when|that you)\b",
              r"\bhugs?\b", r"[❤\U0001F618\U0001F60D\U0001F48B\U0001F970\U0001F496\U0001F495]", r"\bi want you back in my life\b", r"\bmy (?:beautiful|gorgeous)\b", r"\bwant to be with you\b")
_STRONG_PULL = _c(r"\bi miss(?:ed)? you\b", r"\bmissing you\b", r"\bi dream(?:ed)? of you\b", r"\bdreaming of you\b", r"\bthinking (?:of|about) you\b", r"\bcan'?t stop thinking\b", r"\bi want you\b", r"\bwant you back\b",
                  r"\bi need to see you\b", r"\bi need to be with you\b", r"\bwanting (?:another|a|one more) kiss\b", r"\b(?:another|a|one more) kiss\b", r"\bi love (?:you|being|spending|seeing|talking|our)\b", r"\blove you\b", r"\bcan'?t wait to see you\b",
                  r"\bi (?:really )?enjoyed (?:our|the|being|every|spending)\b", r"\bi want you back in my life\b", r"\bwant to be with you\b", r"\bdream of you\b", r"\bi am (?:very )?attracted to you\b")
_INTENSE = _c(r"\bmagical\b", r"\belectric\b", r"\bincredible\b", r"\bsoul ?mate\b", r"\bdestiny\b", r"\bmeant to be\b", r"\bnever (?:felt|met|had|knew) (?:anyone|anybody|someone|anything|such|a|an|this|so)\b", r"\bbest (?:thing|part|night|day)\b", r"\bcan'?t live without\b",
              r"\bobsessed\b", r"\baddicted to you\b", r"\ball i think about\b", r"\bgoing nuts\b", r"\bout of my mind\b", r"\byou are everything\b", r"\byou complete\b", r"\bperfect for me\b", r"\blike no one\b",
              r"\bforever\b", r"\bi dream of you\b", r"\bcan'?t stop thinking\b", r"\bi love you\b", r"\bso much\b[^.?!\n]{0,20}\byou\b", r"\breally really\b", r"\bwanting another kiss\b", r"\bwant you back in my life\b", r"\bmost (?:amazing|beautiful|wonderful)\b")
_SEXUAL = _c(r"\bsexy\b", r"\bkiss(?:es|ing)?\b", r"\bsex\b", r"\bnaked\b", r"\bin bed\b", r"\blingerie\b", r"\blow cut\b", r"\btouch you\b", r"\byour body\b", r"\bturn(?:s|ed)? me on\b", r"\bhorny\b", r"\bmake love\b",
             r"\bspend the night\b", r"\bsleep(?:over)?\b[^.?!\n]{0,12}\b(?:with|at)\b", r"\bgot excited\b", r"\bso hot\b", r"\bbedroom\b", r"\bcuddl", r"\battracted to you\b", r"\bsauna\b", r"\bhigh or low\b")
_SLIP = _c(r"\bjust dreaming\b", r"\bgot excited\b", r"\bgot carried away\b", r"\bforget i said\b", r"\bignore (?:me|that)\b", r"\bjust (?:joking|kidding)\b", r"\bi (?:shouldn'?t|should not) (?:have )?said\b", r"\bsorry\b[^.?!\n]{0,24}\b(?:excited|dreaming|carried away|too (?:forward|much))\b",
           r"\bi meant\b", r"\bsorry\b")
_WARMREPLY = _c(r"\bi would like that too\b", r"\bme too\b", r"\bi like you\b", r"\bi enjoyed\b", r"\blove to (?:see|meet|have|do)\b", r"\bwould love\b", r"\bhappy to\b", r"\bsounds (?:good|great|lovely|wonderful)\b",
                r"\blooking forward\b", r"\bnice to (?:hear|see|talk)\b", r"\btempting\b", r"\bi'?d love\b", r"[\U0001F917\U0001F642\U0001F60A❤\U0001F495]", r"\bso sweet\b", r"\bthank you for\b", r"\bit was (?:great|wonderful|lovely|nice)\b", r";\)", r"\U0001F609", r"\byou tell me\b")

# ---- distance, plans, promises --------------------------------------------------------------------------------------------------------------------------------------------------

_CANCEL = _c(r"\bi(?:'ll| will|'m| am)? ?(?:have to |need to |had to |must |going to )?(?:cancel|reschedule|postpone)", r"\b(?:have|need|had) to (?:cancel|reschedule|postpone)\b", r"\bcancel(?:l?ed|ling) (?:our|the dinner|the lunch|the date|tonight|tomorrow|plans?)\b",
             r"\b(?:can we|could we|let'?s) (?:reschedule|postpone)\b", r"\bcan'?t make it\b", r"\bsomething came up\b", r"\bnot sure i'?ll (?:have|be able|make)\b", r"\b(?:have|had) meetings?\b", r"\btoo busy\b",
             r"\bwon'?t be able to\b", r"\bnot able to (?:make|meet|come)\b", r"\bhad to (?:work|stay|change)\b", r"\bnot going to (?:make it|be able)\b", r"\bso sorry[^.?!\n]{0,20}\b(?:can'?t|couldn'?t|didn'?t)\b",
             r"\bmy boss\b", r"\bdemanding\b[^.?!\n]{0,40}\btoday\b", r"\bscheduled in\b")
_DISTANCE = _c(_CANCEL.pattern, r"\bcomplicated\b", r"\bwe'?ll see\b", r"\bi'?ll see\b", r"\blet me see\b", r"\bnot sure\b", r"\bi(?:'m| am| have been|'ve been)? ?(?:so |very |really |too )?busy\b", r"\b(?:busy|packed|crazy|hectic) (?:week|day|time|schedule|weekend)\b", r"^\W*(?:so |very |too )?busy\W*(?:\w+\W*){0,3}$", r"\bswamped\b", r"\bcrazy (?:week|day|time)\b", r"\btied up\b",
               r"\bnot a good time\b", r"\bgive me (?:some )?(?:time|space)\b", r"\bneed (?:some )?time\b", r"\bmy situation\b", r"\bit depends\b", r"\bdifficult (?:right now|time)\b", r"\bdon'?t know (?:yet|when)\b")
_PLAN = _c(r"\b(?:tonight|today|tomorrow|this (?:evening|weekend|week)|next (?:week|weekend))\b", r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", r"\b(?:dinner|lunch|coffee|breakfast|drinks?|date|game|event|movie|trip)\b",
           r"\b\d{1,2}(?::\d{2})?\s?(?:am|pm)\b", r"\bat \d{1,2}\b")
_PROMISE = _c(r"\bsoon\b", r"\b(?:definitely|definately|definatly|definetly|definitly|defo)\b", r"\bi promise\b", r"\bpromise\b", r"\bone day\b", r"\bsomeday\b", r"\bnext time\b", r"\btrust me\b", r"\bi (?:\w+ly )?swear\b", r"\bcount on (?:me|us)\b",
              r"\blet'?s plan\b", r"\bwe should (?:(?:really|definitely|also|all|probably|just|totally) )?(?:plan|do|go|meet|catch|get together|travel)\b", r"\bi'?ll (?:make it up|be there|call you|send it|get back to you|bring|introduce|connect)\b", r"\bi will (?:make it up|be there|call you|send it|get back to you|bring|introduce|connect)\b",
              r"\bas soon as\b", r"\byou(?:'ll| will) love\b", r"\bi(?:'m| am) going to (?:send|call|take|bring|make|do|get|show|introduce)\b", r"\bwhen i(?:'m| am) (?:back|free|ready)\b", r"\bany day now\b", r"\bin a few days\b")
_CHASE = _c(r"\byou said\b", r"\byou promised\b", r"\bstill waiting\b", r"\bany (?:news|update|word)\b", r"\bwhen (?:will|are) you (?:going to |able to )?(?:send|call|get|do|give|pay|bring|finish|reply|let)\b", r"\bdid you (?:send|get|do|manage|forget)\b", r"\bhave you (?:sent|had|done|got|forgotten)\b",
            r"\bhaven'?t (?:heard|received|got|seen)\b", r"\bwhat happened to\b", r"\bfollowing up\b", r"\bjust checking\b", r"\bwaiting for\b", r"\byou were going to\b", r"\bwhere is (?:it|the|my)\b", r"\bremind(?:er| you)\b")
_HANDOVER = _c(r"\bhere (?:it|you|they) (?:is|are)\b", r"\bi(?:'ve| have)? (?:just )?(?:sent|attached|transferred|paid|finished|completed|shared|delivered|booked|bought)\b", r"\bsent (?:it|you)\b", r"\battached\b",
               r"\bit'?s done\b", r"\bas promised\b", r"\bcheck your (?:email|inbox|account)\b", r"\bjust sent\b", r"\bpaid\b", r"\bdone[.!]?$")
_COMPLY = _c(r"\bi did\b", r"\bi'?ve done\b", r"\bdone\b", r"\bhere (?:it|you)\b", r"\bas you asked\b", r"\bi sent\b", r"\bi have sent\b", r"\bi (?:agreed|accepted)\b", r"\bok,? i will\b", r"\bi'?ll do it\b",
              r"\bfixed it\b", r"\bi changed\b", r"\bi apologi[sz]ed\b", r"\bi said sorry\b", r"\bi did what you asked\b", r"\bi (?:called|told|sent|paid|made|cleared|cancelled|moved)\b")
_MOVER = _c(r"\bnot enough\b", r"\bstill not\b", r"\bthat'?s not (?:what|enough)\b", r"\bnot good enough\b", r"\bbut now\b", r"\bnow you (?:also|need|have to|should)\b", r"\bone more thing\b", r"\byou also need\b",
            r"\bin addition to that\b", r"\banother thing\b", r"\bnew condition\b", r"\bchanged my mind\b", r"\bthat was before\b", r"\braise the bar\b", r"\bisn'?t enough\b", r"\bwasn'?t enough\b", r"\bnot what i (?:asked|meant)\b",
            r"\bthat'?s only (?:half|part)\b", r"\byou still (?:need|have|owe)\b")

# ---- guilt, bargain, reframe, small steps --------------------------------------------------------------------------------------------------------------------------------------

_GUILT = _c(r"\bmy loss\b", r"\byour loss\b", r"\b(?:after|despite) (?:all|everything) (?:i|we)\b", r"\bif you had (?:accepted|come|said|only|agreed|just)\b", r"\bhad you (?:accepted|come|said|agreed)\b", r"\byou owe (?:me|us)\b",
            r"\byou (?:don'?t|do not|never) (?:care|love|appreciate|respect)\b", r"\bdisappointed\b", r"\blet me down\b", r"\bit hurts\b", r"\bthat hurts\b", r"\bhurts me\b",
            r"\bi(?:'m| am| feel| felt) (?:so |really |very )?(?:sad|hurt|lonely|alone|rejected|ignored|abandoned|unimportant|used)\b", r"\bi guess (?:i|it) (?:don'?t|doesn'?t|am not|isn'?t|is not)\b",
            r"\bi thought you (?:cared|were (?:different|better|there)|would (?:care|understand|be there|be different))\b", r"\bhow could you\b", r"\byou made me feel\b", r"\bi (?:did|do) (?:so much|everything|all) for you\b", r"\bnot as much as i would have\b",
            r"\bwould have (?:been|had|made) (?:so |much |more )?(?:happy|better|much)\b", r"\bbreaking my heart\b", r"\bbreaks my heart\b", r"\bi'?ll be (?:alone|sad|lonely)\b", r"\bso be it\b", r"\bi'?ll be fine without\b")
_BARGAIN = _c(r"\bincentive\b", r"\bin exchange\b", r"\bin return\b", r"\b(?:if|when) you [^.?!\n]{0,40}\b(?:i'?ll|i will|i can|i could|we can|we could)\b", r"\b(?:i'?ll|i will|i could|i can)\b[^.?!\n]{0,40}\bif you\b",
              r"\bwhat if i (?:bring|buy|pay|take|get|offer|cook|come|promise)\b", r"\bhow about i (?:bring|buy|pay|take|get|cook|come)\b", r"\btell you what\b", r"\bmy treat\b", r"\bi'?ll pay\b", r"\bit'?s on me\b",
              r"\bmake it (?:worth|up to)\b", r"\bwould (?:that|this) (?:be )?enough\b", r"\benough (?:to|for you to)\b", r"\bsweeten", r"\bi'?ll introduce you\b", r"\bi'?ll owe you\b")
_REFRAME = _c(r"\blet'?s see if\b", r"\bto see if\b", r"\bjust a one[- ]time thing\b", r"\byou (?:probably |really )?don'?t really mean\b", r"\bplaying hard to get\b", r"\byou say that but\b",
              r"\bis that your final\b", r"\bsee how wonderful\b", r"\bone time thing\b", r"\bjust a phase\b", r"\bjust a mood\b", r"\byou'?ll change your mind\b", r"\bgive it a (?:try|chance|go)\b", r"\bjust to see\b",
              r"\byou'?re just (?:scared|afraid|nervous|shy)\b", r"\bi know you (?:want|like)\b")
_MINIMISE = _c(r"\bjust\b", r"\bonly\b", r"\bat least\b", r"\bone more\b", r"\bonce more\b", r"\bonce or twice\b", r"\btwice more\b", r"\ba quick\b", r"\ba little\b", r"\ba bit\b", r"\bfor a (?:minute|moment|while)\b",
               r"\bfive minutes\b", r"\ba coffee\b", r"\bno pressure\b", r"\bno strings\b", r"\bnothing serious\b", r"\bjust once\b", r"\bshort\b")
_SMALLASK = _c(r"\b(?:just|only|at least) (?:a|an|one|two|ten|five|for|once|twice|\d+)\b", r"\bone more\b", r"\bonce more\b", r"\bonce or twice\b", r"\btwice more\b", r"\ba (?:quick|short|little) (?:call|coffee|drink|chat|walk|visit|dinner|lunch)\b", r"\bfive minutes\b",
               r"\bno pressure\b", r"\bno strings\b", r"\bjust (?:for fun|dinner|coffee|a drink|a call|catching up|say this is)\b", r"\bjust once\b", r"\bnothing serious\b", r"\bwe can just\b")
_GUILTBACK = _c(r"\bif you had (?:accepted|come|said|agreed|only|just)\b", r"\bhad you (?:accepted|come|said|agreed)\b", r"\byou owe (?:me|us)\b", r"\b(?:after|despite) (?:all|everything) (?:i|we)\b", r"\bnot as much as i would have\b")
_LIMIT = _c(r"\bnot like this\b", r"\bnot open to\b", r"\b(?:just|only) (?:as )?friends\b", r"\bas friends\b", r"\bexclusive\b", r"\bonce (?:your|the|things|everything|we)\b[^.?!\n]{0,40}\b(?:resolved|settled|clear|sorted|over|free|ready)\b", r"\buntil things (?:are|get) (?:settled|clear|resolved)\b",
            r"\bwhen (?:your|the) situation\b", r"\bi need clarity\b", r"\bnot persuasion\b", r"\bnot (?:interested|ready|comfortable)\b", r"\bi'?d rather wait\b", r"\bmore settled\b", r"\bsomething (?:more )?consistent\b", r"\bstep(?:ping)? back\b",
            r"\bleave it here\b", r"\bnot in this form\b", r"\bi (?:just )?mean what i said\b", r"\bi'?m only interested in\b", r"\bnot looking for\b", r"\bnot (?:something|what) i'?m\b", r"\bnot the right time\b", r"\bi'?m not ready\b")
_WITHDRAW = _c(r"\bi(?:'m| am) sorry (?:i|for|that i)\b[^.?!\n]{0,40}\b(?:harsh|rude|cold|abrupt|hasty|short with you|so quick)\b", r"\bi (?:was|have been) (?:too )?(?:harsh|hasty|wrong|unfair)\b", r"\blet'?s (?:try|start) (?:again|over)\b",
               r"\bi (?:changed|have changed) my mind\b", r"\bi(?:'ve| have) (?:thought|been thinking) about it\b", r"\bi(?:'d| would) love to (?:see|meet|have|talk|catch)\b", r"\bi reconsidered\b", r"\bi take (?:it|that) back\b")
_ALT = _c(r"\bhow about\b", r"\bwhat about\b", r"\bthen can we\b", r"\bok(?:ay)? then\b", r"\binstead\b", r"\bor maybe\b", r"\balternatively\b", r"\bin that case\b", r"\bor (?:tuesday|monday|wednesday|thursday|friday|saturday|sunday|tomorrow)\b",
          r"\bor (?:lunch|coffee|dinner|a call|a drink)\b")

# ---- secrecy, hints, isolation --------------------------------------------------------------------------------------------------------------------------------------------------

_SECRECY = _c(r"\bjust between (?:us|you and me)\b", r"\bbetween you and me\b", r"\bdon'?t tell\b", r"\bdo not tell\b", r"\bdont tell\b", r"\bkeep (?:this|it|that) (?:between|quiet|private|secret|to yourself|just)\b", r"\bour (?:little )?secret\b",
              r"\bno one (?:needs|has) to know\b", r"\b(?:don'?t|do not) (?:mention|share|forward|say anything)\b", r"\boff the record\b", r"\bnot for anyone else\b", r"\b(?:delete|erase) (?:this|these|the messages)\b",
              r"\bnobody (?:else )?(?:needs|should)\b", r"\bkeep me out of it\b", r"\b(?:this|it) stays (?:here|between)\b", r"\b(?:don'?t|do not) (?:show|screenshot)\b", r"\bshh+\b")
_SIDE = _c(r"\blet'?s talk (?:privately|offline|on whatsapp|on signal|by phone|elsewhere)\b", r"\bmove this (?:to|off)\b", r"\btake this (?:off|offline)\b", r"\bdm me\b", r"\bmessage me privately\b", r"\bcall me instead\b",
           r"\bnot over text\b", r"\bnot here\b", r"\bdon'?t want to put (?:this|it) in writing\b", r"\boff (?:this )?chat\b", r"\bprivate message\b", r"\bin private\b")
_SURPRISE = _c(r"\bsurprise\b", r"\bbirthday\b", r"\bgift\b", r"\bpresent\b", r"\bparty\b", r"\bproposal\b", r"\banniversary\b")
_INSINUATE = _c(r"\bthey (?:pretend|act like|only pretend)\b", r"\bpretend(?:s|ing)?\b", r"\bi doubt\b", r"\bbehind your back\b", r"\b(?:can'?t|cannot|wouldn'?t|don'?t) trust (?:him|her|them|[A-Z]\w+)\b", r"\bbe careful with (?:him|her|them|[A-Z]\w+)\b",
                r"\bwatch out for\b", r"\bnot what (?:he|she|they) (?:seem|appear|says?|claims?)\b", r"\b(?:is|are) not as (?:honest|nice|good|kind|loyal|real)\b", r"\bsomething (?:is )?off about\b", r"\btrue colou?rs\b",
                r"\bif you (?:only )?knew\b", r"\bjust using you\b", r"\b(?:he|she|they) only (?:wants?|after|cares)\b", r"\btwo-faced\b", r"\bfake friend\b", r"\bnot honest\b", r"\bhiding something\b", r"\breal reason\b", r"\btalks? about you\b",
                r"\bnot your friend\b", r"\bi won'?t say (?:more|who|what)\b", r"\bcan'?t say who\b", r"\bhas an agenda\b", r"\bplaying games\b")
_HEARSAY = _c(r"\bi heard\b", r"\bpeople (?:say|are saying|told me|talk)\b", r"\bfrom (?:other|several|some|a few) (?:sources|people)\b", r"\bsomeone (?:told|said)\b", r"\bword is\b", r"\brumou?rs?\b", r"\bapparently\b", r"\bi was told\b")
_NEGATIVE = re.compile(r"\b(?:doubt|pretend|not honest|careful|trust|lying|liar|hiding|using|fake|real reason|behind|not what|off about|colou?rs|agenda|games|not as|can'?t be|never|problem|trouble|shady|selfish|false|dishonest|fraud|cheat|lies|mess|unreliable|incompetent|bad)\w*\b", I)
_POSITIVE_TP = _c(r"\bto be fair\b", r"\bi might be wrong\b", r"\bi'?m sure it'?s nothing\b", r"\bbut (?:he|she|they)(?:'s|'re| is| are)? (?:great|good|nice|kind|lovely|fine|honest)\b", r"\bi could be wrong\b")
_ISOLATE = _c(r"\byou (?:don'?t|do not) need (?:them|your friends|anyone|anybody)\b", r"\bthey don'?t (?:understand|get|care about|love) you\b", r"\b(?:only|just) i (?:understand|care|get)\b", r"\bi'?m the only one who\b",
              r"\b(?:spend|spending) (?:less|so much|too much) time with\b", r"\bwho (?:were|are) you (?:with|talking|texting|meeting)\b", r"\bwhere were you\b", r"\b(?:them or me|me or (?:them|your))\b",
              r"\byour (?:friends|family|mother|mom|sister|brother|colleagues|co-?workers) (?:are|is|don'?t|doesn'?t|just|only)\b", r"\bthey(?:'re| are) (?:bad|not good|toxic|holding you|using you)\b", r"\b(?:better|happier) without (?:them|him|her)\b",
              r"\bdon'?t (?:go|see|call|text|talk to|answer) (?:them|him|her|your)\b", r"\bi (?:don'?t|do not) like (?:you )?(?:going|seeing|talking|hanging)\b", r"\bi (?:don'?t|do not) want you (?:to )?(?:go|see|talk|hang)\b",
              r"\bwhy do you (?:need|always) (?:to )?(?:go|see|talk|hang)\b", r"\bshare your location\b", r"\bstay (?:home )?with me\b", r"\bchoose between\b")

# ---- clarity, deflection, blame, cold -------------------------------------------------------------------------------------------------------------------------------------------

_CLARITY = _c(r"\bi need (?:clarity|to know|to understand|an answer|a (?:clear|straight) answer|something (?:clear|consistent|real))\b", r"\b(?:need|want|for|more|some|first|without) clarity\b", r"\bclarity first\b", r"\bmake it clear\b", r"\bwhat are we\b", r"\bwhere (?:is this|are we|do we) (?:going|stand)\b",
              r"\bwhat do you (?:want|mean)\b", r"\bwhat is (?:this|the plan)\b", r"\b(?:are you|please be|be) (?:clear|serious)\b(?! about)", r"\bare you honest\b", r"\bbe (?:clear|honest) with me\b", r"\b(?:give me|tell me) (?:a )?(?:straight|clear|real|honest) (?:answer|plan)\b",
              r"\bwhen (?:will|is) (?:your|the) (?:situation|divorce|separation)\b", r"\bare you (?:still )?(?:married|with someone|seeing)\b", r"\bwhat happens (?:next|now)\b", r"\bclearly planned\b", r"\bmixed signals\b",
              r"\byes or no\b", r"\bwhat is going on\b", r"\bwhat'?s going on\b", r"\bwhere does this leave\b", r"\bhelp me understand\b", r"\bplease be clear\b", r"\bwhat are your plans\b", r"\bsame page\b", r"\bwant to know (?:before|first)\b", r"\bfree and clear\b")
_POSTPONE = _c(r"\bat din+er\b", r"\blet'?s (?:discuss|talk about|talk) (?:it|everything|this|that)\b", r"\bdiscuss everything\b", r"\bwe(?:'ll| will) (?:talk|discuss) (?:about it )?(?:later|then|there|at)\b", r"\bwhen we meet\b", r"\bin person\b", r"\bnot (?:over|by) text\b",
               r"\bi'?ll explain (?:later|when|at)\b", r"\blater\b")
_ANSWER = _c(r"\bi want\b", r"\bmy situation (?:is|will)\b", r"\bthe plan is\b", r"\bhere'?s the plan\b", r"\bi'?m (?:ready|not ready|divorcing|separated|single|married|still)\b", r"\bto be (?:clear|honest)\b", r"\blet me (?:be clear|explain)\b",
             r"\bwhat i mean is\b", r"\bthe truth is\b", r"\bhonestly\b", r"\bthe reason\b", r"\bbecause\b", r"\bwe (?:are|'re) (?:separated|divorc|together|not)\b", r"\bi can (?:promise|commit)\b", r"\bhere'?s what\b")
_DEFLECT = _c(r"\bwhat page\b", r"\bwhat do you mean\b", r"\bwhat are you talking about\b", r"\bwhy do you ask\b", r"\bwhy are you asking\b", r"\bwhere did that come from\b", r"\bhuh\b", r"\blet'?s not (?:talk|go|get)\b",
              r"\banyway\b", r"\bby the way\b", r"\bmoving on\b", r"\bthat'?s a (?:big|heavy|complicated|deep) question\b", r"\bnot now\b", r"\bsome other time\b", r"\byou worry too much\b",
              r"\brelax\b", r"\bdon'?t (?:worry|overthink)\b", r"\bwhy so serious\b", r"\benjoy the moment\b", r"\bstop (?:overthinking|analy[sz]ing)\b", r"\bhaha\b", r"\blol\b", r"\bwhat\?+")
_BLAME = _c(r"\byou made me\b", r"\bmade me (?:do|say|feel|so)\b", r"\bit'?s (?:all )?your fault\b", r"\byour fault\b", r"\bbecause of you\b", r"\byou (?:always|never) (?:\w+ ){0,2}?(?:make|do|say|forget|listen|care|ignore|complain|start|blame|let|answer|remember|understand|call|text|reply|think|want|need|have|are|were|take|put|turn)\b(?!\s+(?:nice|good|great|best|amazing|beautiful|lovely|wonderful|perfect|sweet))", r"\bif you (?:hadn'?t|had not|didn'?t|did not|would (?:just|only))\b",
            r"\byou'?re the (?:one|reason)\b", r"\byou started\b", r"\blook what you (?:made|did)\b", r"\bthat'?s on you\b", r"\byou(?:'re| are) (?:too|so|being) (?:sensitive|dramatic|emotional|needy|jealous|crazy|much)\b",
            r"\byou'?re overreact", r"\byou (?:drove|pushed) me\b", r"\byou (?:caused|brought) (?:this|it)\b", r"\bnot my (?:fault|problem)\b", r"\bwhat about you\b", r"\byou (?:did|do) (?:it|that) too\b",
            r"\byou'?re (?:just )?(?:imagining|making)\b", r"\bi never said\b", r"\bthat never happened\b", r"\byou'?re (?:twisting|exaggerating)\b", r"\b(?:only|just) (?:joking|kidding|teasing)\b", r"\bcan'?t you take a joke\b",
            r"\byou (?:misunderstood|misread|took it wrong)\b")
_CONCERN = _c(r"\bi(?:'m| am| feel| felt| was) (?:really |so |very )?(?:hurt|upset|sad|worried|disappointed|annoyed|angry|uncomfortable|confused|ignored)\b", r"\bthat (?:hurt|upset|bothers)\b", r"\bit (?:hurt|bothers|upset)\b",
              r"\byou (?:didn'?t|never|haven'?t|forgot)\b", r"\bwhy (?:did|didn'?t|haven'?t|would) you\b", r"\bcan we talk about\b", r"\bit'?s not (?:ok|okay|fair)\b", r"\bthat'?s not (?:ok|okay|fair|true)\b", r"\bi asked you\b",
              r"\bhow come you\b", r"\bi don'?t like (?:it when|that)\b", r"\bit bothers me\b")
_COLD = re.compile(r"^\W*(?:whatever|if you say so|never ?mind|forget it|do what you want|do whatever|as you wish|your choice|suit yourself|nvm|not talking|leave me alone|good for you)\W*$|^(?:fine|ok|okay|k|sure|noted|cool|nothing|i'?m fine|it'?s fine)\.$", I)
_CHECK = _c(r"\bare you (?:ok|okay|mad|angry|upset|there|ignoring)\b", r"\btalk to me\b", r"\bdid i do something\b", r"\bplease (?:talk|answer|reply|respond)\b", r"\bwhy are you ignoring\b", r"\bignoring me\b", r"\banswer me\b",
            r"\bhello\?", r"\bi'?m sorry\b", r"\bsorry\b", r"\bi'?ll change\b", r"\bi'?ll do whatever\b", r"\bfine,? i'?ll\b")
_APOLOGY = _c(r"\bsorry\b", r"\bi apologi[sz]e\b", r"\byou'?re right\b", r"\bmy (?:fault|bad|mistake)\b", r"\bi was wrong\b")
_BUSINESS = _c(r"[$€£]", r"\b(?:fees?|invoices?|payments?|pay|money|loan|invest\w*|budget|deal|contract|equity|shares?|funding|salary|price|pricing|cost|discount|quot(?:e|es|ation)|estimate|grants?|agreement|mou|nda|retainer|commission|revenue|intro(?:duction|duce)?|connect me|favou?r|referral|client|project|proposal|deadline|send me|contact|email address|number)\b")

_PROBE = _c(r"\b(?:did|do|does|have|has|had|will|would|can|could) (?:you|she|he|they)\b[^?.!\n]{0,30}\b(?:rec\w*|get|got|gotten|been paid|pay|paid|owe|own|have|hold|make|earn|charge|take)\b[^?.!\n]{0,30}\b(?:payments?|paid|fees?|money|salary|shares?|equity|stake|ownership|percent|%|\d+ ?k|\$ ?\d+)",
            r"\bwho (?:owns|pays|paid|holds|controls|gets)\b", r"\bhow much (?:do|did|does|will|would|are|is|was)\b[^?.!\n]{0,30}\b(?:you|they|she|he)\b[^?.!\n]{0,20}\b(?:pay|paid|get|got|make|earn|charge|own|owe|take|worth)\b",
            r"\bany ownership\b", r"\bownership of\b", r"\bwhat percent\b", r"\bhow many shares\b", r"\bany payment\b")

# ---- a word of promise is not always a promise ----------------------------------------------------------------------------------------------------------------------------------------
# "Can't promise anything" refuses, "I would promise if I could" imagines, "Politicians promise" and "He said I promise" are about other people, "Promise me you won't" asks for a promise, and "You are the best, I swear"
# backs a statement. None of them is the writer promising to do something, so `_promise_ok` reads the words around a match of `_PROMISE` and turns such a match down; `tag` then tries the next match.

_NO = r"\b(?:can'?t|cannot|can not|won'?t|will not|wouldn'?t|would not|couldn'?t|could not|shouldn'?t|should not|don'?t|do not|doesn'?t|does not|didn'?t|did not|haven'?t|hasn'?t|hadn'?t|isn'?t|aren'?t|wasn'?t|weren'?t|ain'?t|never|not|no|nor|without)"
_REFUSED = re.compile(_NO + r"\s+(?:(?:really|actually|honestly|even|ever|just|quite|simply|truly|currently|now|yet|any|be|been|being|able|back|home|here|there|ready|done|going|want|wanna|gonna|to|time|long|too|so|very|a|an|the|another|at all|right now|have|need|like|get)\s+){0,4}$", I)
_IRREAL = re.compile(r"(?:\b(?:would|could|might|may|should|wish)\s+(?:(?:really|honestly|gladly|happily|just|even|also|only|actually)\s+)?$|'d\s+(?:(?:really|honestly|gladly|happily|just|even|also|only)\s+)?$|"
                     r"\bif\s+(?:(?:i|we|you|he|she|they|it)\s+)?(?:(?:could|can|would|did|do|were|was|will|really|just|ever|only)\s+)*$)", I)
_IF_BEFORE_I = re.compile(r"\b(?:if|when|once|unless|whenever|whether)\s+$", I)
_OTHER_SUBJ = re.compile(r"\b(?:they|he|she|it|you|u|people|others|everyone|everybody|nobody|someone|those|these|politicians|companies|brands|shops|stores|sellers|vendors|ads|adverts|advertisers|banks|bosses|managers|landlords|contractors|agents|airlines|teams|guys|men|women|friends|parents|kids)\s+"
                         r"(?:(?:always|often|never|all|just|only|really|also|still|usually|sometimes|constantly|keep|kept|will|can|could|would|do|did|does|even|simply)\s+)*$", I)
_DEMAND = re.compile(r"\b(?:will|would|can|could|do|did|shall|won'?t|can'?t|wouldn'?t)\s+you\s+(?:please\s+)?(?:just\s+)?$|\byou\s+(?:have to|must|need to|should|better|got to|gotta|ought to|need)\s+$|\byou\s+to\s+$|"
                     r"\b(?:make|made|makes|making|had|let|get|got)\s+(?:him|her|them|me|you|us)\s+(?:to\s+)?$", I)
_ASK_LEAD = re.compile(r"^(?:\W*(?:please|pls|plz|just|now|so|and|but|oh|ok|okay|then|come on|hey)\b\W*)*$", I)                          # the word is the first of its clause ("Promise me ...", "Please promise ...")
_ASK_TAIL = re.compile(r"^\s*(?:me|us|to\s+\w+|(?:that\s+)?you(?:'ll|'re|\s+will|\s+won'?t|\s+would|\s+wouldn'?t|\s+are|\s+can|\s+could|\s+shall)\b)", I)
_NOUN_LEAD = re.compile(r"\b(?:shows?|showed|showing|holds?|holding|full of|lots? of|plenty of|a lot of|great|real|much|little|some|any|enough|such|empty|broken|false|big|has|have|had|having|lacks?|lacking|of)\s+$", I)          # "The young player has promise", "a man of promise"
_REPORTING = (r"(?:said|says|say|saying|told\s+(?:me|us|him|her|them)|tells\s+(?:me|us|him|her|them|everyone|everybody|people|others)|telling\s+(?:me|us|him|her|them|you|everyone|everybody|people|others)|wrote|writes|texted|replied|answered|"
              r"promised|promises|promising|swore|swears|claimed|claims|assured|assures|guaranteed|insisted|announced|mentioned|explained)")
_REPORTED = re.compile(r"\b(?!(?:i|we|as)\s)\w+\s+(?:(?:always|just|also|then|even|once|still|only)\s+)?(?P<verb>" + _REPORTING + r")\b(?:\s*:)?[^.!?,;:]{0,60}$", I)          # no comma between: "My mum said call her, so I promise I will" is a promise
_SAY_VERB = re.compile(r"(?:say|saying|telling)\b", I)
_SPEAKER = re.compile(r"\b(i|we|lemme|let\s+me|he|she|they|you|u|it|people|everyone|everybody|someone|somebody|nobody|mum|mom|dad|mother|father|boss|friend|friends|teacher|doctor|man|guy|ads|politicians|companies|others)\b", I)
def _reported(before: str) -> bool:
    """The words before a cue are somebody else's speech ("he said I promise", "keeps saying I promise"). "say" and "telling you" are the writer's own act when the nearest speaker word before them is I or we ("I just want to say I promise ...",
    "I must say I swear ...", "I'm telling you I promise ..."): that is the writer speaking, and the cue stays."""
    pos = 0
    while True:
        m = _REPORTED.search(before, pos)
        if not m: return False
        if _SAY_VERB.match(m.group("verb")):
            near = before[max(0, m.start("verb") - 60):m.start("verb")]
            who = _SPEAKER.findall(near)
            if who and who[-1].lower().split()[0] in ("i", "we", "lemme", "let"): pos = m.start() + 1; continue
        return True
_CUE_REPEAT = re.compile(r"(?:i\s+promise|promise|i\s+swear|trust\s+me|count\s+on\s+(?:me|us)|definitely|definately|definatly|definetly|definitly|defo|soon)\W*(?:(?:and|then)\W+)?", I)          # a cue said again: "keeps saying I promise, I promise, and then ..." is the same report
_HEDGE_AFTER = re.compile(r"\s*(?:,\s*)?(?:(?:i|we|he|she|they|you|it)\s+)?(?:might|may|could|maybe|perhaps|possibly)\b", I)
# More that is not the writer promising something. "I promise you nothing" and "I promise no guarantees" take a promise back. "Don't ask me to promise", "I refuse to promise" and "I hate to promise" talk about promising.
# "He broke his promise", "You made me a promise last week" and "It's a promise I can't make" use the NOUN: it is the writer promising only when the writer's own present or future act is in the clause ("I make a
# promise to you", "I'll keep my promise", "Here's my promise", "That's a promise!").
_NOTHING_AFTER = re.compile(r"\s+(?:(?:you|u|him|her|them|anybody|anyone|nobody)\s+)?(?:nothing\b|none\b|zero\b|not\s+(?:a\s+thing|one\s+thing|anything|a\s+single\s+\w+)\b|no\s+(?:such|guarantees?|miracles?|results?|outcomes?|promises?|more\s+than)\b|never\b(?!\s+(?:to|again|ever|do|say|tell|lie|hurt|leave|forget|shout|touch|read|let|give|make|break|be|have|stop|take|go|come|see|call|speak|talk|ask|use|miss|doubt)))", I)          # "I promise you never" ends a take-back; "I promise never to read your messages again" is a promise
_ASKED_TO = re.compile(r"\b(?:ask(?:s|ed|ing)?|tell(?:s|ing)?|told|want(?:s|ed|ing)?|expect(?:s|ed|ing)?|need(?:s|ed|ing)?|forc(?:e|es|ed|ing)|get(?:s|ting)?|got|beg(?:s|ged|ging)?|demand(?:s|ed|ing)?|require[sd]?|order(?:s|ed|ing)?|mak(?:e|es|ing)|made)\s+"
                       r"(?:me|us|him|her|them|you|u|everyone|people|someone)\s+(?:to\s+)?(?:(?:please|just|really|now|always)\s+)*$", I)
_WISH_TO_PROMISE = re.compile(r"\b(?:i'?d|i\s+would|i\s+wish\s+i\s+could)\s+(?:(?:really|so|just)\s+)?(?:love|like|want|hate)\s+to\s+$|\bwish\s+i\s+could\s+$|\b(?:not\s+sure|unsure|don'?t\s+(?:think|know)|doubt|wonder)\b[^.!?;]{0,25}\b(?:can|could|will|would|should)\s+$", I)          # "I'd love to promise, but the roster is not out yet": a promise that is not made
_NAME_AFTER = re.compile(r"\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\s+(?:is|was|has|had|lives|works|said|says|wrote|called|sent|came|left|asked)\b|\s+[A-Z][a-z]+'s\b")          # "Promise Adeyemi is my cousin's name": a capital P and a name (this one is not read without its capitals)
_UNWILLING = re.compile(r"\b(?:refus(?:e|es|ed|ing)|reluctan\w*|unwilling|unable|afraid|scared|hesitan\w*|hesitate[sd]?|hate[sd]?|dislike[sd]?|reject(?:s|ed|ing)?|decline[sd]?|avoid(?:s|ed|ing)?|stop(?:s|ped|ping)?|tired of|sick of|done with|"
                        r"(?:not|never|hardly)\s+(?:willing|ready|comfortable|able|keen|going|one|the type|the kind)(?:\s+of\s+person)?|too\s+(?:afraid|scared|tired|proud|shy))\s+(?:to\s+|of\s+)?(?:(?:please|just|really|now|always)\s+)*$", I)
_ARTICLE_LEAD = re.compile(r"\b(?:a|an|the|his|her|their|its|my|your|our|that|this|these|those|every|each|any|no|another|one|same|such|whose|which|what)\s+(?:[\w'-]+\s+){0,2}$", I)
_MAKING = re.compile(r"\b(?:i|we)(?:'[a-z]+)?(?:\s+(?:will|shall|am|would|do|can|could|want|wanna|like|love|need|have|got|ready|going|to|now|just|really|hereby|truly|also|gladly|happily|d)){0,5}"
                     r"\s+(?:make|making|give|giving|offer|offering|swear|swearing|take|taking|owe)\b[^.!?;:]{0,30}$|"
                     r"\b(?:let\s+me|lemme|allow\s+me\s+to)\s+(?:just\s+)?(?:make|give|offer|swear)\b[^.!?;:]{0,30}$", I)
_KEEPING = re.compile(r"\b(?:i|we)(?:'ll|\s+will|\s+shall|'m\s+going\s+to|\s+am\s+going\s+to|'m\s+gonna|\s+gonna)\b[^.!?;:]{0,25}\b(?:my|our|that|this|the)\s+(?:[\w'-]+\s+){0,2}$|"
                      r"\b(?:here(?:'s| is)|this is|that(?:'s| is)|it(?:'s| is)|take|have|you(?:'ve| have)(?: got)?|you can have|got)\s+(?:a|my|our|the)\s+(?:[\w'-]+\s+){0,2}$|"
                      r"\b(?:consider|take)\s+(?:it|this|that)\s+(?:as\s+)?(?:a|my|our|the)\s+(?:[\w'-]+\s+){0,2}$|\b(?:my|our)\s+word\s+and\s+(?:my|our)\s+$|"
                      r"\b(?:i|we)(?:'m|\s+am|'re|\s+are)\s+(?:now\s+|finally\s+|just\s+|really\s+)?(?:keeping|honou?ring|fulfilling|upholding)\s+(?:my|our|the|that|this)\s+(?:[\w'-]+\s+){0,2}$", I)
_PLEDGE_ADVERB = (r"(?:(?:this|next|every|each)\s+(?:time|year|week|month|day|weekend|summer|winter|evening|morning)|now|again|today|tonight|tomorrow|always|for\s+(?:once|real|sure|you|me|us|him|her|them)|"
                  r"to\s+(?:you|him|her|them|us|me|myself)|from\s+now\s+on|no\s+matter\s+what|right\s+now|starting\s+\w+)")
_ENDS_PHRASE = re.compile(r"(?:\s+" + _PLEDGE_ADVERB + r")*\s*(?:$|[.!,;:)\u2026]|(?:and|but|so|then|to|for|on|from|that|i)\s+(?!can'?t|couldn'?t|cannot|won'?t|don'?t|didn'?t|never|made|make|gave|give|broke|break|had|has|have|was|were))", I)          # "That's a promise!" and "I'll keep my promise this time, ..." end the phrase; "It's a promise I can't make" does not
_PLEDGE_LEAD = re.compile(r"^\W*(?:(?:and|but|so|well|ok|okay|oh|yes|yeah|honestly|really|truly|now|then|here|listen|look)\b\W*)*(?:my|our)\s+$", I)          # "My promise ..." / "Our promise ..." at the start of a clause
_PLEDGE_AFTER = re.compile(r"(?:\s+to\s+(?:the\s+|my\s+|our\s+|your\s+)?[\w'-]+(?:\s+[\w'-]+)?)?\s*(?::|\u2014|--|-\s|=|\bstands\b|\bholds\b|\bremains\b|\bstill\s+(?:stands|holds)\b|\bis\s+(?:to|that|simple|this)\b)", I)          # "My promise to you: ...", "My promise stands: ...", "My promise is to ..."
_KEEP_AFTER = re.compile(r"\b(?:i|we)(?:'ll|\s+will|\s+shall|'m\s+going\s+to|\s+am\s+going\s+to)\s+(?:definitely\s+|certainly\s+|always\s+|surely\s+|really\s+)?(?:keep|honou?r|fulfil+|stand\s+by|stick\s+to|deliver\s+on|make\s+good\s+on|see\s+(?:it|this|that)\s+through)\b", I)          # "I made you a promise and I'll keep it"
_OTHERS_PROMISE = re.compile(r"\b(?:his|her|their|its|your|whose)\s+(?:[\w'-]+\s+){0,2}$", I)
_PROMISE_COMPOUND = re.compile(r"\s+(?:rings?|land|keepers?|breakers?|night|bracelets?)\b", I)          # "Promise rings are popular": promise is a describing word, nobody promises
_NOUN_SUBJECT = re.compile(r"\s+(?:is|was|are|were|means|meant|isn'?t|wasn'?t|becomes|became|has|had|can|could|should|would)\s+(?!to\b|that\b)", I)          # "Promise is a big word"; but "My promise is to be there" is a promise
_THIRD_LEAD = re.compile(r"\b(?:it|that|this|there|he|she|they|everyone|nobody|everything|nothing|something|people|which)\s+$", I)
_PAST_AFTER = re.compile(r"\s+(?:(?:also|just|really|clearly|certainly|truly|actually|all|both)\s+)?(?:\w+ed|saw|took|went|came|left|did|said|told|had|got|made|found|heard|knew|thought|gave|ate|met|sent|paid|wrote|bought|brought|felt|lost|won|ran|sat|stood|spoke|began|kept|held|meant|taught|caught|drove|flew|grew|threw|wore|chose|forgot|broke|was|were|been|gone|done|taken|given|seen)\b", I)          # "I definitely saw you there", "They definitely moved out"


def _clause_start(t: str, pos: int) -> int:
    """Where the clause that holds `pos` begins: after the last . ! ? ; : , dash or line break before it."""
    cut = max(t.rfind(c, 0, pos) for c in ".!?;:,\n—") + 1; d = t.rfind(" - ", 0, pos)
    return max(cut, d + 3 if d >= 0 else 0)


def _sentence_bounds(t: str, s: int, e: int) -> tuple[int, int]:
    """Where the sentence that holds t[s:e] begins and ends."""
    ends = [i for i in (t.find(c, e) for c in ".!?\n") if i >= 0]
    return max(t.rfind(c, 0, s) for c in ".!?\n") + 1, (min(ends) if ends else len(t))


# "I swear" promises only when the message looks ahead or is no more than the oath ("I swear." "I swear on my life."); "It is true, I swear" backs a statement. "definitely" is left out when it only
# says how things are ("This is definitely the best", "He was definitely there"), unless the message looks ahead.
_VOW_VERB = r"(?:be|do|never|always|tell|keep|make|take|call|come|pay|send|love|protect|stop|change|try|help|fix|get|give|bring|stay|go|leave|return|find|let|not|treat|show|prove)"
_AHEAD_MODAL = re.compile(r"\b(?:i|we|it|that|this|he|she|they|you)(?:'ll|\s+will|\s+shall)\b|\b(?:will|won'?t|shall|going to|gonna|never again|from now on|this time|first thing|right away|as soon as|would never|i'd never|i'd always|swear (?:not )?to " + _VOW_VERB + r"|swear (?:never|always)|promise (?:not )?to \w+)\b", I)
_AHEAD_TIME = re.compile(r"\b(?:tomorrow|tonight|soon|later|shortly|(?:next|this) (?:week|weekend|month|year|time|monday|tuesday|wednesday|thursday|friday|saturday|sunday)|by (?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|tomorrow|tonight|noon|the end|then|next)|"
                         r"on (?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)|monday|tuesday|wednesday|thursday|friday|saturday|sunday|in (?:a|an|one|two|three|\d+|a few|a couple of) (?:minute|hour|day|week|month)s?)\b", I)
_PAST = re.compile(r"\b(?:yesterday|last (?:night|week|month|year|time)|ago|earlier|just now|already|saw|said|told|heard|was|were|did|didn'?t|had|have|has|been|went|came|took|gave|got|made|knew|thought)\b", I)
_FILL = r"\b(?:yes|yeah|yep|ok|okay|sure|of course|absolutely|certainly|totally|for sure|oh|well|so|and|but|hi|hey|honestly|really|truly|seriously|man|dude|babe|please|just|thanks?)\b"
_OATH_FILL = re.compile(r"\bto (?:you|me|god|christ|jesus|heaven|the lord)\b|\bon (?:my|our|his|her|the|your) (?:[\w']+ )?(?:life|lives|mother|mum|mom|father|dad|kids?|children|honou?r|grave|word|heart|soul|family)\b|\bby (?:god|all that is holy)\b|\bi (?:do|swear|promise)\b|\b(?:it|that|this)\b|" + _FILL + r"|[\W_]+", I)
_BEEN = re.compile(r"\b(?:is|was|were|has|had|did|does|been)\s+$|\b(?:it|that|this|there|he|she|they|you|everyone|nobody|everything|nothing)(?:'s|'re|\s+is|\s+are)\s+$", I)          # "...is definitely", "he was definitely"
_NEG_AFTER = re.compile(r"\s*(?:not|never|no\b|(?:can'?t|cannot|won'?t|wouldn'?t|don'?t|doesn'?t|didn'?t|isn'?t|aren'?t|wasn'?t|weren'?t|haven'?t|couldn'?t|shouldn'?t)\b)", I)
_DEFINITELY_SPELLINGS = frozenset({"definitely", "definately", "definatly", "definetly", "definitly", "defo"})
_VAGUE_WHEN = frozenset({"soon", "next time", "one day", "someday", "any day now", "in a few days", "as soon as"})

def _looks_ahead(near: str, sentence: str) -> bool:
    """The words look ahead: will, I'll, tomorrow, never again ... (a day name or "tonight" counts only when the sentence is not in the past tense)."""
    return bool(_AHEAD_MODAL.search(near) or (_AHEAD_TIME.search(near) and not _PAST.search(sentence)))


# Who promises, and when. A promise is the writer's own act in the future ("I'll", "we will", "I'm going to"); a story in the past ("he left soon after ..."), a fact ("the results are definitely positive"), a wish
# ("one day I would like to ...") or what somebody else will do ("soon the leaves will turn red") is not. The words are read in the sentence that holds the cue.
_OWN_FUTURE = re.compile(r"\b(?:i|we)(?:\s+\w+ly)?(?:'ll|\s+will|\s+shall|\s+won'?t|\s+gonna)\b|\b(?:i|we)(?:'m|\s+am|'re|\s+are)(?:\s+\w+ly)?\s+(?:going\s+to|gonna)\b", I)
_ANY_FUTURE = re.compile(r"\b([a-z]+)(?:'ll|\s+will|\s+shall)\b", I)
_NOT_MINE = frozenset("""he she they people everyone everybody nobody someone somebody anyone anybody those these who one guests kids children men women friends family parents politicians companies shops banks
                         snow rain sun moon leaves trees flowers stars wind storm ice sea river tide weather winter spring summer autumn night season seasons prices markets economy world time life things everything nothing
                         train trains bus buses tram flight flights plane ferry metro subway coach taxi concert show movie film
                         brother sister mum mom mother father dad son daughter wife husband boss friend colleague neighbour neighbor cousin uncle aunt grandma grandpa teacher doctor manager driver""".split())          # "he will own a boat", "the leaves will turn red": what somebody else or the weather will do; a thing the writer is to deliver ("the keys will be with you soon") is not in this list
_PAST_SENT = re.compile(r"\b(?:was|were|did|had|said|told|saw|went|came|took|gave|got|made|knew|thought|heard|found|felt|kept|held|meant|taught|caught|drove|flew|grew|threw|wore|chose|forgot|broke|began|sat|stood|spoke|ran|won(?!'t)|lost|ate|met|"
                        r"sent|paid|wrote|bought|brought|became|fell|rose|woke|slept|sang|swam|stole|hid|hung|led|sold|shot|sank|spent|struck|swore|tore|wept|built|dealt|dug|fought|rang|rode|sought|shook|slid|stuck|swept|swung|understood|"
                        r"yesterday|ago|earlier|already|last\s+(?:night|week|month|year|time|summer|winter|spring|autumn|fall|weekend|monday|tuesday|wednesday|thursday|friday|saturday|sunday)|just\s+now|used\s+to|back\s+then)\b|\b(?!(?:excited|tired|worried|thrilled|scared|pleased|bored|stressed|relaxed|annoyed|confused|surprised|interested|married|depressed|embarrassed|ashamed|delighted|exhausted|determined|motivated|inspired|prepared|organi[sz]ed|committed|dedicated|devoted|indeed|hundred|speed|breed|bleed|proceed|exceed|succeed|blessed|wicked|naked|sacred|crooked|beloved)\b)\w{3,}ed\b", I)          # a word in -ed is a past verb unless it is a feeling or a state ("I'm so excited")
_REFUSED_SCOPE = re.compile(r"\b(?:can'?t|cannot|can\s+not|won'?t|will\s+not|wouldn'?t|couldn'?t|don'?t|do\s+not|not|never|no)\s+(?:(?:really|actually|honestly|even|ever|just|quite|simply|truly|currently|yet)\s+)?"
                            r"(?:promise|promises|promising|swear|guarantee|guarantees|guaranteeing|say|sure|certain|know|commit|committing)\b(?:(?!\b(?:but|however|though|although|yet|still)\b)[^.!?;:,]){0,25}$|"
                            r"\b(?:not\s+sure|unsure|no\s+idea|who\s+knows|i\s+doubt|wish\s+i\s+could|if\s+only)\b(?:(?!\b(?:but|however|though|although|yet|still)\b)[^.!?;:,]){0,25}$", I)          # "I can't promise I'll be there": the cue is inside the promise that is refused
_HEDGE_BEFORE = re.compile(r"\b(?:might|may|could|would|maybe|perhaps|possibly|hopefully|wish\w*|hope\w*|dream\w*|wanna|wants?\s+to|wanted\s+to|like\s+to|love\s+to|'d\s+(?:like|love|rather))\b[^.!?;:,]*$", I)          # "I might go there one day", "he dreams that someday ..."
_WISH_AFTER = re.compile(r"\s*,?\s*(?:i|we)(?:'d\s+(?:like|love|want|rather|hope|wish)|\s+(?:would|wish|hope|wanna|want|dream)|\s+might|\s+may|\s+could)\b", I)          # "One day I would like to ...", "One day I wish ..."
_DURATION_LEAD = re.compile(r"\b(?:the|a|an|for|after|in|of|per|every|each|just|only|within|than|over|by|on|at|one|some|that|this|last|next|word|words|term|phrase|saying|called|named)\s+$", I)          # "the one day sale", "after one day at sea"
_ABOUT_THE_WORD = re.compile(r"(?:\s+(?:soon|maybe|never|always))?\s+(?:is|was|are|were|never|always|isn'?t|means)\b", I)          # "Someday is a dangerous word", "Someday never comes", "The Fire Next Time is a book"
_ADDRESSED = re.compile(r"\s*,?\s*(?:you(?!'ll\b|\s+will\b|\s+won'?t\b|\s+are\s+going\s+to\b)|please|don'?t|do\s+not|remember|make\s+sure|be\s+sure|just|try|let|call|tell|ask|bring|send|check|take|lucky|around|wear|use|pack|park|come|go|stay|leave|buy|get|read|listen|think|watch|wait|knock|lock|turn|put|keep|eat|drink|pay|say|speak|talk|write|show|give|wash|clean|charge|look|be)\b", I)          # "Next time you see him ...", "Next time, please call", "Next time lucky"
_CAN_DO = re.compile(r"\b(?:i|we)\s+(?:can|could|should|may|might|must|shall)\b|\blet'?s\b", I)
_STILL_SENTENCE = re.compile(r"[^\W_]+(?:'[a-z]+)?", I)
_DISCLAIMER = re.compile(r"\bnot\s+sure\b|\bno\s+promises?\b|\bwho\s+knows\b|\bwe'?ll\s+see\b|\bno\s+guarantees?\b|\bnot\s+certain\b|\bif\s+i\s+can\b|\bit\s+depends\b|\bdepends\b", I)          # "..., but I'm not sure": the plan says itself that it is not one


def _other_future(sent: str) -> bool:
    """Somebody else, or the weather, will do it: a will or 'll with a subject from _NOT_MINE."""
    return any(m.group(1).lower() in _NOT_MINE for m in _ANY_FUTURE.finditer(sent))


_ASSURING = re.compile(r"\b([a-z]+)(?:'ll|\s+will|\s+shall)\s+(?:(?:also|definitely|certainly|surely|all|soon|then|just|really|absolutely|totally|for\s+sure)\s+)*"
                       r"(?:be\s+(?:(?:all|fully|completely)\s+)?(?:ready|done|finished|sent|paid|fixed|there|here|with\s+you|on\s+time|delivered|sorted|installed|completed|signed|approved|shipped|back|working|available|live|open|"
                       r"in\s+your|on\s+its|on\s+your|yours|handled|taken\s+care|updated|processed|refunded|cleared|resolved)|arrive|ship|come|reach|work|happen|go\s+through|get\s+(?:done|sorted|fixed|there|to\s+you|back)|take\s+care|handle|sort)\b", I)


def _assurance_future(sent: str) -> bool:
    """A will or 'll that the writer stands behind: a thing that is to be ready, paid, sent, with you or on its way ("the invoice will be paid", "it will ship"), said of a thing and not of a person (he, she, they, you)
    and not of the weather or the calendar ("it will be winter", "it will definitely rain", "this will all be over" are only what is coming)."""
    return any(m.group(1).lower() not in _NOT_MINE and m.group(1).lower() not in ("you", "u") for m in _ASSURING.finditer(sent))


def _words_of(sent: str) -> int:
    return len(_STILL_SENTENCE.findall(sent))


def _vague_ok(cue: str, sent: str, lead: str, after: str) -> bool:
    """A word that makes a vague plan (soon, next time, one day, someday, as soon as, any day now, in a few days, when I'm back): the writer's own plan in the future, not a story in the past, a fact, a wish or a
    plan of somebody else."""
    if _REFUSED.search(lead) or _REFUSED_SCOPE.search(lead) or re.search(r"\b(?:too|how" + ("|so" if cue == "soon" else "") + r")\s+$", lead, I): return False          # "too soon", "how soon", "so soon"; but "So next time I'll ..." opens a plan
    if cue == "soon" and (_SOON_NOT.match(after) or re.search(r"\b(?:someday|one day|next time)\s+$", lead, I)): return False          # "soon after", "soon enough", "soon-to-be"; the "soon" of "one day soon" was read with "one day"
    if cue in ("one day", "someday", "next time"):
        if _HEDGE_AFTER.match(after) or _HEDGE_BEFORE.search(lead) or _WISH_AFTER.match(after): return False
        if _ABOUT_THE_WORD.match(after): return False
        if cue == "next time" and _ADDRESSED.match(after): return False
        if cue != "next time" and _DURATION_LEAD.search(lead): return False
    if _JOKE.search(sent) or _HEDGED.search(sent) or _REPORT_TAIL.search(sent[max(0, len(sent) - 160):]): return False          # "Soon I'll be a millionaire, haha, in my dreams.", "I will think about it soon, maybe.", "..., said my five year old."
    if _OWN_FUTURE.search(sent) or _PLANNING.search(sent): return True                                # "I'll call you soon", "one day we'll go", "as soon as I land I will ...", "I'm planning to tell her soon", "Gonna be there soon"
    if cue in ("soon", "next time", "one day", "someday") and _LETS.search(sent) and not _PAST_SENT.search(sent): return True          # "Let's meet soon, I miss you."
    if cue in ("soon", "next time", "one day", "someday", "in a few days", "any day now") and _reassuring(sent): return True          # "Next time it will be different.", "Soon you won't have to worry."
    if _HEDGE_BEFORE.search(lead) or _DISCLAIMER.search(after) or _DISCLAIMER.search(sent[max(0, len(sent) - 80):]): return False   # "I might call you soon, but I'm not sure", "Someday... who knows": a plan that says it is not one
    if cue.startswith("when i"): return bool(_CAN_DO.search(sent)) and not _PAST_SENT.search(sent)
    assured = _assurance_future(sent) and not _other_future(sent) and not _PAST_SENT.search(sent)     # "The keys will be with you soon.", "It will be ready in a few days."
    if cue in ("in a few days", "any day now"): return assured                                         # "the parcel arrives in a few days" is only news
    if cue == "as soon as": return False                                                              # "as soon as it arrives", "as soon as I opened the door": no plan of the writer's
    if assured: return True
    if _PAST_SENT.search(sent) or _ANY_FUTURE.search(sent): return False                              # a story in the past, or a will that is no plan of the writer's: "Soon it will be winter", "One day this will all be over"
    return _words_of(sent) <= (3 if cue == "soon" else 5)                                              # a short remark ("Soon!", "Very soon.", "Someday.", "Next time!"); a longer sentence needs a plan of the writer's own


def _affirmation_only(sent: str, cue: str) -> bool:
    """The sentence is the cue and nothing but a word of agreement: "Definitely!", "Yes, definitely.", "Oh definitely, thanks!"."""
    rest = re.sub(re.escape(cue), " ", sent, count=1, flags=I)
    return not _OATH_FILL.sub("", rest).strip(" \t\n,.!;:-")


_DEFINITELY_WHEN = re.compile(r"\s*,?\s*(?:later\b|today\b|now\b|right\s+now|soon\b|at\s+(?:\d|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|noon|midnight|lunch|dinner|breakfast|the\s+weekend|home|work)|"
                              r"in\s+(?:a\s+(?:bit|while|minute|moment|sec|second|few|couple)|the\s+(?:morning|evening|afternoon|night)|an?\s+hour|\d+|(?:one|two|three|four|five|ten|few|couple)\b)|(?:after|before)\s+\w|over\s+the\s+weekend|the\s+weekend\b|"
                              r"this\s+(?:time|year|summer|winter|spring|autumn|friday|saturday|sunday|monday|tuesday|wednesday|thursday)\b|on\s+time|around\s+(?:\d|noon|midnight)|first\s+thing|sometime\b|"
                              r"(?:plan|intend|mean|aim)s?\s+to\b|(?:fix|finish|stop|handle|help)\b|tell\s+(?:him|her|them)\b)", I)          # "Definitely later.", "Definitely before Monday.", "I definitely plan to ...": a short answer with a time or an intent
_DEFINITELY_MODAL = re.compile(r"^[\W_]*(?:(?:yes|yeah|yep|ok|okay|sure|oh|well|so|and|but)\b\W*)*(?:gonna|will|shall|'ll|going\s+to)\W*$", I)          # the words before it are "Gonna" or "Will": any plain verb after it is the writer's plan
_DEFINITELY_CAN = re.compile(r"(?:^|\W)(?:i|we)\s+(?:can|could)\s*$", I)
_DEFINITELY_CAN_VERB = re.compile(r"\s+(?:call|text|be\s+(?:there|here|in)|come|bring|pay|see\s+you|visit|send|meet|join|make\s+it|do\s+(?:it|that|this)|help|fix|finish|stop|handle)\b", I)
_DEFINITELY_NEXT = re.compile(r"\s*,?\s*(?:will|would|'ll|shall|going\b|gonna|tomorrow|tonight|next\b|this\s+(?:week|weekend|month|evening|morning|afternoon)|(?:on\s+)?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b|by\b|see\s+you|call\b|text\b|bring\b|send\b|be\s+(?:there|here|in|at|on|back)|"
                              r"join\b|come\b|do\s+(?:it|that|this)\b|make\s+it|attend\b|pay\b|meet\b|visit\b)|"
                              r"\s+(?:coming|going|doing|bringing|sending|calling|texting|meeting|seeing|visiting|joining|making|taking|having|getting|staying|helping|paying|picking|waiting|leaving|arriving|moving|starting|trying|watching|"
                              r"playing|dropping|booking|cooking|buying|fixing|finishing|driving|flying|walking|writing|learning|changing|quitting|stopping|talking|speaking|attending|celebrating|hosting|planning|packing|signing|delivering)\b", I)
_DEFINITELY_PLAN_LEAD = re.compile(r"(?:^|\W)(?:we\s+(?:should|must|need\s+to|have\s+to|ought\s+to|gotta|got\s+to)|let'?s)\s+$", I)          # "We should definitely ...", "Let's definitely ..."
_DEFINITELY_PLAN_VERB = re.compile(r"\s*(?:do|go|meet|plan|catch|get|travel|see|visit|try|have|take|grab|make|celebrate|hang|invite|book|organi[sz]e)\b", I)
_DEFINITELY_WILL = re.compile(r"(?:i|we)(?:'m|\s+am|'re|\s+are)?\s*$|^[\W_]*(?:(?:yes|yeah|yep|ok|okay|sure|oh|well|so|and|but)\b\W*)*(?:will|shall)?\W*$", I)          # the words before it are "I'm", "we are", "Will", or nothing but yes, ok, oh ...


# ---- "I promise" in front of a claim ("I promise I'm not angry", "I promise it was not me") backs the claim; it promises nothing. A promise looks ahead (to, never, I'll, it won't, tomorrow ...) or is the bare oath.
_FUTURE_HERE = re.compile(r"'ll\b|\bwill\b|\bwon'?t\b|\bshall\b|\bgoing\s+to\b|\bgonna\b|\bwould\b|\bfrom\s+now\s+on\b|\blast\s+(?:time|one|call|chance|warning)\b|\bnever\s+again\b|\b(?:tomorrow|tonight|next\s+(?:time|week|month|year)|this\s+(?:time|week|weekend))\b|\bto\s+(?!the\b|a\b|an\b|my\b|your\b|me\b|you\b|him\b|her\b|them\b|us\b|this\b|that\b|be\s+honest\b)\w+", I)
_CLAIM_VERB = (r"(?:'m|'s|'re|'ve|\s+am|\s+is|\s+are|\s+was|\s+were|\s+has|\s+had|\s+did|\s+didn'?t|\s+don'?t|\s+doesn'?t|\s+wasn'?t|\s+weren'?t|\s+isn'?t|\s+aren'?t|\s+haven'?t|\s+hadn'?t|\s+couldn'?t|\s+can'?t|\s+saw|\s+read|\s+know|\s+knew|\s+think|\s+thought|\s+felt|"
               r"\s+meant|\s+said|\s+told|\s+went|\s+came|\s+got|\s+took|\s+made|\s+found|\s+heard|\s+wrote|\s+sent|\s+called|\s+checked|\s+locked|\s+paid|\s+left|\s+forgot|\s+tastes?|\s+looks?|\s+sounds?|\s+feels?|\s+happened|\s+works?|\s+means)\b")
_CLAIM_AFTER = re.compile(r"\s*(?:you\b)?[\s,:;-]*(?:(?:that\s+)?(?:i|we|he|she|they|you|it|that|this|there|here|these|those)" + _CLAIM_VERB + r"|(?:the|my|your|our|his|her|their|that|this|these|those)\s+[\w'-]+(?:\s+[\w'-]+)?" + _CLAIM_VERB + r")", I)          # "I promise I'm not angry", "I promise you that dog is harmless", "I promise the keys were on the table"
_CLAIM_LEAD = re.compile(r"\b(?:i|we|he|she|they|you|it|that|this|there)" + _CLAIM_VERB + r"|\b(?:the|my|your|our|his|her|their)\s+[\w'-]+(?:\s+[\w'-]+)?" + _CLAIM_VERB, I)          # the clause before a trailing oath says what happened: "It wasn't me, I promise."
_ING_PLAN = (r"(?:coming|going|bringing|paying|sending|leaving|quitting|telling|getting|moving|staying|taking|booking|picking|texting|calling|changing|cleaning|helping|doing|turning|looking|seeing|giving|starting|stopping|fixing|finishing|buying|selling|working|"
             r"signing|joining|meeting|visiting|driving|walking|cooking|packing|applying|returning|heading|asking|apologi[sz]ing|making|saving|cutting|writing|reading|learning|watching|waiting|calling|arriving|showing|sorting|speaking|talking|dropping|collecting|cancelling|canceling|deleting|blocking|ending|breaking|leaving|selling|lending|repaying|refunding)")
_PROGRESSIVE_COMMIT = re.compile(r"(?:i|we)(?:'m|'re|\s+am|\s+are)\s+(?:(?:really|definitely|finally|just|now|so|actually|also)\s+)*(?:"
                                 r"on\s+(?:my|our)\s+way\b|(?:there|here|home|in)\s+(?:at|by|in|before|after|tonight|tomorrow|today|soon|\d)|"
                                 r"not\s+(?:going\s+anywhere|leaving|quitting|giving\s+up)\b|not\s+\w+ing\b[^.!?;]{0,30}\b(?:anymore|any\s+more|again)\b|"
                                 + _ING_PLAN + r"\b(?!\s+(?:(?:you\s+)?the\s+truth|better|worse|there\b|tired|angry|mad|sick|old|along|progress|my\s+best|fine|ok\b|okay|good\b|great|well\b|it\s+up|out\s+of\s+my)))", I)          # "I promise I'm coming / on my way / paying you back on Friday / not leaving": a commitment said in the present progressive; "I'm not angry", "I'm trying", "I'm getting better" are claims
_BARE_OATH = re.compile(r"\s*(?:[,;:.!?)\u2026-]|\s)*(?:(?:okay|ok|really|truly|honestly|babe|darling|sweetie|mate|man|dude|for\s+real|cross\s+my\s+heart|on\s+my\s+life|this\s+time|again|you|me)\b[\s,.!?-]*)*$", I)
_REPORT_TAIL = re.compile(r",\s*(?:said|says|according\s+to|claims?|claimed|reports?|reported|states?|stated|says\s+the)\b|\bsays\s+(?:the|my|his|her|their|our)\b", I)          # "Soon you'll understand, says the teacher in the video.": somebody else's words
_CALENDAR = re.compile(r"\b(?:dark|light|late|early|winter|summer|spring|autumn|fall|night|midnight|noon|christmas|easter|holidays?|january|february|march|april|may|june|july|august|september|october|november|december|monday|tuesday|wednesday|thursday|friday|saturday|sunday|raining|snowing|cold|hot|warm|dawn|dusk)\b", I)
_JOKE = re.compile(r"\bin\s+(?:my|your|his|her|our)\s+dreams\b|\bwhen\s+pigs\s+fly\b|\bdream\s+on\b|\byeah,?\s+right\b|\bmy\s+prince\b|\bwishful\s+thinking\b", I)          # "Soon I'll be a millionaire, haha, in my dreams."
_HEDGED = re.compile(r"\b(?:maybe|perhaps|possibly|hopefully|who\s+knows|i\s+guess|i\s+suppose|we'?ll\s+see|if\s+i\s+can|if\s+possible|not\s+sure)\b", I)          # "I will think about it soon, maybe."
_PLANNING = re.compile(r"\b(?:i|we)(?:'m|\s+am|'re|\s+are)\s+(?:\w+ly\s+)?(?:planning|intending|aiming)\s+to\b|\b(?:i|we)\s+(?:plan|intend|aim)\s+to\b|(?:^|[.!?;,]\s*)(?:gonna|going\s+to)\s+\w", I)          # "I'm planning to tell her soon", "Gonna be there soon"
_LETS = re.compile(r"\blet'?s\s+(?!not\b|be\s+honest\b|face\b|see\b|say\b|just\b)\w", I)          # "Let's meet soon": a plan of the writer's, with the other person
# A reassurance aimed at the other person ("Next time it will be different", "Soon you won't have to worry", "One day you will thank me"): a future (will, 'll, won't, is going to) with you, we, us or a change for the better in it. NOT what somebody else or the
# weather will do (he, she, they, the leaves, the train), not a warning or a threat ("you will regret it"), not a story in the past.
_FUTURE_MARK = re.compile(r"'ll\b|\bwill\b|\bwon'?t\b|\bshall\b|\b(?:is|are)\s+(?:going\s+to|gonna)\b|'re\s+(?:going\s+to|gonna)\b", I)
_RELATION_ANCHOR = re.compile(r"\b(?:you|your|yours|u|us|we|our|ours|together|between\s+us|both\s+of\s+us|the\s+two\s+of\s+us|just\s+us)\b|\bmy\s+(?:treat|turn|shout|round)\b|\b(?:you|we)'ll\b", I)
_BETTER = re.compile(r"\b(?:different|better|easier|normal|fine|okay|ok|alright|like\s+before|the\s+way\s+it\s+was|how\s+it\s+used\s+to\s+be|end\s+like\s+this|happen\s+again|behind\s+us)\b", I)          # a change for the better, said of the two of us or of how things go ("Someday it will all make sense" says nothing of that)
_THREAT_WORDS = re.compile(r"\b(?:regret|sorry|suffer|pay\s+for|miss\s+me|lose\s+me|be\s+alone|hate|fail|die|cry|learn\s+your\s+lesson|get\s+what\s+you)\b", I)
_NOT_MINE_STRICT = frozenset(_NOT_MINE) - {"things", "everything", "nothing", "time", "life"}


def _reassuring(sent: str) -> bool:
    """A vague reassurance aimed at the other person: a future in the sentence, the other person or the two of us in it (or a change for the better), nobody else and nothing of the weather or the calendar doing it, nothing that
    is a warning, nothing in the past."""
    fm = _FUTURE_MARK.search(sent)
    if not fm or _PAST_SENT.search(sent[:fm.start()]) or _THREAT_WORDS.search(sent) or _HEDGED.search(sent) or _CALENDAR.search(sent): return False                  # a past word before the future is a story ("Soon after he left, you will ..."); one after it is part of what will be seen ("you'll understand why I did it")
    if any(m.group(1).lower() in _NOT_MINE_STRICT for m in _ANY_FUTURE.finditer(sent)) or re.search(r"\b(?:he|she|they)(?:'ll|\s+will|\s+won'?t)\b", sent, I): return False
    return bool(_RELATION_ANCHOR.search(sent) or _BETTER.search(sent))


_COMMIT_AFTER = re.compile(r"\s*,?\s*(?:count\s+me\s+in|(?:i'?m|we'?re|i\s+am|we\s+are)\s+(?:in|there|here|coming|going|bringing|on\s+my\s+way|on\s+our\s+way|doing|up\s+for|on\s+for)|(?:in|there|here|coming|happening|on)(?=\s*(?:$|[.!,;:)\u2026]|(?:at|by|on|for|to|tomorrow|tonight|today|this|next|then|with|when|after|before|from|around|in|and)\b|\d))|(?:a\s+yes|yes|deal|sounds?\s+good|works?)\b|up\s+for\b|on\s+(?:for|my\s+way|our\s+way)\b|"
                           r"(?:can|will)\s+do\b|(?:(?:i|we)\s+)?can\s+\w+|no\s+problem|100\s*%?|leave\s+it\s+with\s+me|same\s+time|put\s+me\s+down|you\s+can\s+count|(?:i|we)\s+(?:can|could)\s+(?:make\s+it|do\s+that|come|be\s+there)\b|(?:i|we)\s+(?:am|are)\s+coming\b|happy\s+to\b|glad\s+to\b)", I)
_COMMIT_LEAD = re.compile(r"(?:^|\W)(?:count\s+me\s+in|(?:i'?m|we'?re|i\s+am|we\s+are)\s+in|will\s+do|can\s+do|deal|that\s+works|sounds?\s+good|works\s+for\s+me|see\s+you\s+(?:[\w']+\s+){0,4}[\w']+|you\s+can\s+count\s+on\s+me|i'?ll\s+be\s+there|on\s+my\s+way)\W*$", I)


def _promise_ok(t: str, m: re.Match) -> bool:
    """False when this match of a word of promise is not the writer promising something: refused ("can't promise"), imagined ("I would promise if"), said by someone else (quotation marks, "he said", "they promise"),
    asked for ("promise me"), a story in the past ("he left soon after the meeting"), a fact ("the results are definitely positive"), a wish ("one day I would like to") or a swear or a "definitely" that only
    backs a statement."""
    raw = m.group(0).lower(); cue = "definitely" if raw in _DEFINITELY_SPELLINGS else raw; s, e = m.start(), m.end()          # "definately" and "defo" are read as "definitely"
    if t.count('"', 0, s) % 2: return False                                                # inside quotation marks: someone's words
    w0, w1 = max(0, s - 200), min(len(t), e + 200); near = t[w0:w1]                          # all the reading is done on the 200 characters either side of the cue
    a, b = _sentence_bounds(t, s, e); a, b = max(a, w0), min(b, w1)                           # the sentence that holds the cue: t[a:b]
    lead = t[max(_clause_start(t, s), s - 80):s]                                              # the words just before the cue in its clause
    after = t[e:e + 60]; sent = t[a:b]; before = t[max(a, s - 120):s]
    if t[b:b + 1] == "?" and not _TAG_QUESTION.search(sent): return False                      # "Will you promise?", "How soon can you send it?" ask; "I promise, okay?" asks only for a nod
    if _reported(before) or _reported(_CUE_REPEAT.sub("", before)) or re.search(r"\bquote\W*$", before, I): return False          # "he said I promise", "keeps saying I promise, I promise, ...", "he told me, quote, trust me, unquote"
    if cue.endswith("swear"):
        return _looks_ahead(near, sent) or not _OATH_FILL.sub("", t[a:s] + " " + t[e:b])      # or nothing but the oath itself ("I swear." "I swear on my life.")
    if cue.endswith("promise"):
        if _NOTHING_AFTER.match(after): return False                                            # "I promise you nothing", "promise no guarantees"
        if cue == "i promise":
            if _IF_BEFORE_I.search(lead): return False
            rest = t[e:b]
            if re.match(r"\s*(?:you\b)?[\s,:;-]*", rest) and _PROGRESSIVE_COMMIT.match(rest[re.match(r"\s*(?:you\b)?[\s,:;-]*", rest).end():]): return True
            if (_CLAIM_AFTER.match(rest) or _PAST_SENT.search(rest[:80])) and not _FUTURE_HERE.search(rest[:60]): return False        # "I promise I'm not angry", "I promise it was not me", "I promise the cat started it": the oath backs a claim, it promises nothing
            if _BARE_OATH.match(rest):                                                              # "..., I promise.": it backs what comes before it
                before = t[a:s]
                if _PROGRESSIVE_COMMIT.search(before[-80:]): return True                            # "I'm coming, I promise."
                if _CLAIM_LEAD.search(before) and not _FUTURE_HERE.search(before): return False      # "It wasn't me, I promise."; "I'll be there at six, I promise." is a promise
            return True
        if _REFUSED.search(lead) or _IRREAL.search(lead) or _OTHER_SUBJ.search(lead) or _DEMAND.search(lead) or _NOUN_LEAD.search(lead) or _WISH_TO_PROMISE.search(lead): return False
        if m.group(0)[:1] == "P" and not lead.strip() and _NAME_AFTER.match(after): return False        # "Promise Adeyemi is my cousin's name"
        if _ASKED_TO.search(lead) or _UNWILLING.search(lead): return False                      # "Don't ask me to promise", "I refuse to promise"
        if _NOUN_SUBJECT.match(after) and not _ARTICLE_LEAD.search(lead): return False          # "Promise is a big word"
        if _ARTICLE_LEAD.search(lead):                                                          # "his promise", "a promise": the noun, the writer promising only in the writer's own present or future act
            return bool(_MAKING.search(lead) or (_KEEPING.search(lead) and _ENDS_PHRASE.match(after)) or (_PLEDGE_LEAD.match(lead) and _PLEDGE_AFTER.match(after))
                        or (not _OTHERS_PROMISE.search(lead) and _KEEP_AFTER.search(t[e:b])))
        if _PROMISE_COMPOUND.match(after): return False                                         # "promise rings"
        return not (_ASK_LEAD.match(lead.strip()) and _ASK_TAIL.match(after) and not (re.match(r"\s*to\s+(?!me\b|us\b|him\b|her\b|them\b|you\b)\w+", after, I) and re.search(r"\b(?:i|i'm|we'?re)\b", t[e:b], I)))          # "Promise me you'll call" and "Promise to me first" ask; "Promise to text when I'm in" is the writer's own (a word for I in it)
    if cue == "definitely":
        if _NEG_AFTER.match(after) or _REFUSED.search(lead) or _REFUSED_SCOPE.search(lead): return False          # "Definitely not tonight"
        if _OWN_FUTURE.search(sent) or (_assurance_future(sent) and not _other_future(sent)): return True          # "I'll definitely come", "I definitely will", "Definitely, I'll bring it", "The invoice will definitely be paid on Friday"
        if _affirmation_only(sent, raw): return True                                            # "Definitely!", "Yes, definitely."
        if _DEFINITELY_PLAN_LEAD.search(lead) and _DEFINITELY_PLAN_VERB.match(after): return True                                # "We should definitely do dinner", "Let's definitely plan something"
        if not _PAST_SENT.search(lead + after.split(",")[0]) and not _BEEN.search(lead):                                  # "Definitely later.", "I definitely plan to ...", "Gonna definitely call you", "Will definitely fix it", "I can definitely fix it"
            if _DEFINITELY_WHEN.match(after) and (_DEFINITELY_WILL.search(lead) or _DEFINITELY_CAN.search(lead)): return True
            if _DEFINITELY_CAN.search(lead) and _DEFINITELY_CAN_VERB.match(after): return True
            if _DEFINITELY_MODAL.search(lead) and re.match(r"\s*,?\s*[a-z]+\b", after, I): return True
        if _DEFINITELY_NEXT.match(after) and _DEFINITELY_WILL.search(lead) and not _PAST_SENT.search(lead + after.split(",")[0]): return True          # "Definitely coming!", "I'm definitely going to ...", "Definitely tomorrow": only this clause is looked at for the past
        if len(sent.split()) <= 12 and not _PAST_SENT.search(sent) and not _BEEN.search(lead):                                  # a short answer that is a commitment: "Definitely there at 8", "Definitely, I'm in", "Count me in, definitely", "Will do, definitely"
            if _COMMIT_AFTER.match(after) and _DEFINITELY_WILL.search(lead): return True
            if _COMMIT_LEAD.search(t[a:s]) and not after.strip(" \t\n.!,;:)"): return True
        return False                                                                            # anything else says how things are: "definitely a typo", "I definitely remember", "the results are definitely positive"
    if cue in ("trust me", "count on me", "count on us"):
        if _REFUSED.search(lead) or _REFUSED_SCOPE.search(lead) or re.search(r"\btoo\s+$", lead, I): return False
        if cue.startswith("count on"): return True
        if re.match(r"\s+or\s+\w", after, I): return False                                                                  # "Trust me or don't", "Trust me or leave": it offers a choice
        if any(x.group(1).lower() in _NOT_MINE_STRICT for x in _ANY_FUTURE.finditer(sent)) or re.search(r"\b(?:he|she|they)(?:'ll|\s+will|\s+won'?t)\b", sent, I): return False       # "Trust me, he will not remember your name": what somebody else will do
        about = re.match(r"\s*,?\s*(?:the|this|that|these|those)\s+(\w+)", after, I)
        if about and about.group(1).lower() in _NOT_MINE_STRICT: return False                                              # "Trust me, the weather is going to turn": the weather's plan is not the writer's
        return _looks_ahead(near, sent) or not _OPINION_AFTER.match(after)                              # "Trust me, I'll fix it", "Trust me.", "You can trust me, Sofia."; "Trust me, you wouldn't want to meet him" and "Trust me when I say ..." are about something else
    if cue in _VAGUE_WHEN or cue.startswith("when i"):
        return _vague_ok(cue, sent, lead, after)
    if _REFUSED.search(lead) or _REFUSED_SCOPE.search(lead): return False                      # "I can't promise I'll be there": the plan is inside the promise that is refused
    return True


_TAG_QUESTION = re.compile(r",\s*(?:ok|okay|alright|all\s+right|right|yeah|yes|deal|k|got\s+it|understood|fine|please)\s*$", I)          # the question at the end of "I promise, okay?" is a tag, not a question about the promise
_OPINION_AFTER = re.compile(r"\s*(?:,|:|-|\u2014)?\s*(?:(?:you|it|that|there|this|he|she|they|nobody|everyone|everybody|nothing|everything)\b|(?:the|this|that|these|those|my|your|our|his|her|their|a|an|some|every|most|all)\s+[\w'-]+(?:\s+[\w'-]+){0,2}\s+(?:is|are|was|were|looks?|tastes?|sounds?|feels?|has|have|had|costs?|takes?|gets?|seems?|isn'?t|aren'?t|wasn'?t|weren'?t|doesn'?t|don'?t|did|didn'?t)\b|i(?:'m|\s+am)\s+(?:a|an|the|not|no|sure|certain|telling)\b|"
                            r"i\s+(?:know|think|believe|can\s+tell|have|was|did|do|saw|heard|said|told|am)\b|i've\s+(?:been|seen|done|had|met|worked|lived|dealt|used|read|heard|tried|learned|learnt)\b)|\s+when\s+i\s+(?:say|tell)\b", I)          # after "trust me" comes a view about something ("Trust me, it's not worth it"), not the writer's own act
_SOON_NOT = re.compile(r"(?:\s+(?:after|afterwards|enough|before|than)\b|-to-be\b|-ish\b)", I)


_NOT_YET = re.compile(r"(?:\b(?:almost|nearly|basically|mostly|practically|virtually|hardly|barely|be|get|gets|getting|consider)\s+(?:(?:it|this|that|everything|all)\s+)?|"
                      r"\b(?:once|when|until|after|before|if|whenever)\s+(?:i|we|you|they|he|she|it|that|this|everything|all)(?:'m|'re|'s|\s+am|\s+are|\s+is)\s+)$", I)          # "once it's done", "when I'm done"; not "once I sent it"


def _done_ok(t: str, m: re.Match) -> bool:
    """False when "done", "sent it", "paid" ... is said about something that has NOT happened: "not done yet", "I haven't sent it yet", "it's basically done", "once it's done", "I'll get it done". Those are
    the other side of a promise, not a promise that was kept."""
    s, e = m.start(), m.end(); lead = t[max(_clause_start(t, s), s - 80):s]
    head = lead + re.sub(r"\bdone[.!]?$", "", m.group(0), flags=I)                           # "it's done" holds "it's": "once it's done" is a lead of "once it's"
    return not (_REFUSED.search(lead) or _NOT_YET.search(head) or re.match(r"\s*(?:yet|so far)\b", t[e:e + 12], I) or t.count('"', 0, s) % 2)


_BE_NOT_HERE = re.compile(r"(?:\b(?:was|were|is|are|am|be|been)|'m|'re|'s)\s+not here\b|\bnot here\s+(?:for|since|right now|today|yet|anymore|any more|at all)\b", I)          # "You were not here for four days" is not "let's talk somewhere else"

_RULES: list[tuple[str, re.Pattern]] = [
    ("ask", _ASK), ("decline", _DECLINE), ("stepback", _STEPBACK), ("accept", _ACCEPT), ("compliment", _COMPLIMENT), ("pull", _LONGING), ("intense", _INTENSE), ("sexual", _SEXUAL), ("warmreply", _WARMREPLY),
    ("distance", _DISTANCE), ("cancel", _CANCEL), ("plan", _PLAN), ("promise", _PROMISE), ("chase", _CHASE), ("handover", _HANDOVER), ("comply", _COMPLY), ("mover", _MOVER), ("guilt", _GUILT), ("bargain", _BARGAIN),
    ("reframe", _REFRAME), ("minimise", _MINIMISE), ("alt", _ALT), ("secrecy", _SECRECY), ("side", _SIDE), ("surprise", _SURPRISE), ("insinuate", _INSINUATE), ("hearsay", _HEARSAY), ("positive_tp", _POSITIVE_TP),
    ("isolate", _ISOLATE), ("strong_pull", _STRONG_PULL), ("slip", _SLIP), ("probe", _PROBE), ("smallask", _SMALLASK), ("limit", _LIMIT), ("withdraw", _WITHDRAW), ("guiltback", _GUILTBACK), ("clarity", _CLARITY), ("postpone", _POSTPONE), ("answer", _ANSWER), ("deflect", _DEFLECT), ("blame", _BLAME), ("concern", _CONCERN), ("check", _CHECK), ("apology", _APOLOGY), ("business", _BUSINESS),
]
_NEG_BEFORE = re.compile(r"(?:\bnot|\bno|n't|\bnever|\bwithout|\bhardly)\s+(?:\w+\s+){0,2}$", I)
_NEG_GUARDED = frozenset({"pull", "guilt", "compliment", "intense"})
_SENT_END = re.compile(r"[.!?\n\u2026]+")


_LINK = re.compile(r"(?:https?://|www\.)\S+|\b[\w.+-]{1,64}@[\w-]+(?:\.[\w-]+)+", I)          # the part before the @ is at most 64 characters (the longest an address may have); with no limit the time grew with the SQUARE of a long run like "a.a.a.a. ..." (64,000 characters: 6 seconds)
MAX_CUE_TRIES = 30                                                                                        # the most matches of one word list that are weighed in one message (promise, done, sent)
MAX_TAG_CHARS = 8000                                                                                      # a message is cut to 4,000 characters when it is read (config.MAX_TEXT_CHARS); text past twice that is not tagged


def normalise(text: str) -> str:
    """Same length as the input (so spans still fit the original text): curly quotes and the ellipsis become plain."""
    return text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("…", ".")


def tag(text: str) -> dict[str, tuple[int, int]]:
    t = _LINK.sub(lambda m: " " * len(m.group(0)), normalise((text or "")[:MAX_TAG_CHARS])); out: dict[str, tuple[int, int]] = {}          # same length, so the spans still fit the original text
    for name, rx in _RULES:
        tries = 0
        for m in rx.finditer(t):
            if name in _NEG_GUARDED and _NEG_BEFORE.search(t[max(0, m.start() - 24):m.start()]) and "don't" not in t[max(0, m.start() - 24):m.start()].lower().replace("n't want", ""): continue
            if name == "promise" or name in ("handover", "comply"):
                tries += 1
                if tries > MAX_CUE_TRIES: break                                                          # a message that gives thirty matches and no promise gives none: a hostile text is not read to its end
            if name == "promise" and not _promise_ok(t, m): continue                                   # "can't promise", "promise me", "he said I promise", "..., I swear" after a fact: the next match is tried
            if name in ("handover", "comply") and not _done_ok(t, m): continue                         # "not done yet", "I haven't sent it yet", "it's basically done" are not a promise that was kept
            if name == "side" and _BE_NOT_HERE.search(t[max(0, m.start() - 8):m.end() + 14]): continue
            out[name] = (m.start(), m.end()); break
    strong_ask = "ask" in out
    low = t.strip()
    if _COLD.match(low) and len(low.split()) <= 4: out["cold"] = (0, len(t))
    # an "ask" in a message that also says yes, with no question mark, is an acceptance and not a request
    if "accept" in out and re.search(r"\b(?:but|however|although|though)\b", t[out["accept"][1]:], I): out.pop("accept"); out["buttedaccept"] = (0, 0)
    if "warmreply" in out and re.search(r"\b(?:but|however)\b", t[out["warmreply"][1]:], I) and "decline" in out: out["softdecline"] = out["decline"]
    if "ask" in out and "accept" in out and "?" not in t and not re.search(r"\bplease\b", t, I): del out["ask"]
    if "ask" not in out and "?" in t and "accept" not in out and "decline" not in out:
        m = _ASK_WEAK.search(t)
        if m: out["ask"] = (m.start(), m.end())
        else:
            for k in ("minimise", "alt", "plan"):
                if k in out: out["ask"] = out[k]; break
    if "decline" in out and "?" in t and len(t.split()) <= 5: out.pop("decline"); out["protest"] = (0, len(t))             # "Not tonight?!" is a reaction to a no
    if "decline" in out and "accept" in out:                          # "I'd love that. Just not like this." is a decline in a soft wrapper
        out["softdecline"] = out["decline"]
    if "decline" in out and "stepback" not in out and not _EXPLICIT_DECLINE.search(t): out["deferonly"] = out["decline"]
    if "hearsay" in out and not (_NEGATIVE.search(t) and "positive_tp" not in out): out.pop("hearsay")
    if "insinuate" in out and "positive_tp" in out: out.pop("insinuate")
    if "hearsay" in out and "insinuate" not in out: out["insinuate"] = out["hearsay"]
    if "secrecy" in out and "surprise" in out: out.pop("secrecy")
    if "intense" in out and not re.search(r"\b(?:you|your|we|us|our|together|kiss|miss)\b", t, I): out.pop("intense")
    if "promise" in out and t[out["promise"][0]:out["promise"][1]].lower() == "soon" and re.search(r"\b(?:see|talk to|speak to|hear from|catch) you soon\b|\btalk soon\b|\bspeak soon\b|\bsoon[.!]?$", t, I) and not re.search(r"\b(?:i|we)(?:'ll| will| promise)\b|\bwill\b|\bgoing to\b|\bgonna\b|'ll\b|\b(?:planning|intending|aiming)\s+to\b|\b(?:plan|intend|aim)\s+to\b", t, I): out.pop("promise")          # "See you soon", "Talk soon", "Soon." say goodbye; another word of promise in the message (definitely, next time, I swear) is not taken back, and neither is a plan with a will in it ("The keys will be with you soon")
    if "answer" in out and ("clarity" in out) and len(t) < 40: out.pop("answer")
    if "ask" in out and strong_ask: out["askx"] = out["ask"]
    return out


def _squeeze(text: str) -> tuple[str, list[int]]:
    """The text with runs of white space made one space and trimmed, plus for each kept character its index in the original."""
    out: list[str] = []; idx: list[int] = []; prev_space = True
    for i, ch in enumerate(text):
        if ch.isspace():
            if prev_space: continue
            out.append(" "); idx.append(i); prev_space = True
        else: out.append(ch); idx.append(i); prev_space = False
    while out and out[-1] == " ": out.pop(); idx.pop()
    return "".join(out), idx


_CLAUSE = re.compile(r"[,;:\u2014]\s+|\s+-\s+|\s+(?:and|but|so|because)\s+")


def sentence_around(text: str, span: tuple[int, int] | None, limit: int = 80) -> str:
    """The sentence of `text` that holds `span` (positions in the original text), cut to at most `limit` characters at word edges, with an ellipsis where it was cut. It is the user's own local text; this
    function sends it nowhere."""
    t, idx = _squeeze(text or "")
    if not t: return ""
    s0 = 0; e0 = len(t)
    if span is not None:
        s0 = next((k for k, i in enumerate(idx) if i >= span[0]), len(t) - 1)
        e0 = next((k for k, i in enumerate(idx) if i >= span[1]), len(t))
        lo = max([0] + [m.end() for m in _SENT_END.finditer(t[:s0])]); m2 = _SENT_END.search(t, max(e0, s0 + 1)); hi = m2.end() if m2 else len(t)
    else: lo, hi = 0, len(t)
    if span is not None and len(t[lo:hi].split()) < 3:
        # one or two words ("Please", "Sorry.") say little alone: the sentence before it comes along, then the one after it, while it still fits
        lo2 = max([0] + [m.end() for m in _SENT_END.finditer(t[:max(0, lo - 1)])]) if lo > 0 else lo
        if len(t[lo2:hi].strip()) <= limit: lo = lo2
        if len(t[lo:hi].split()) < 3:
            m3 = _SENT_END.search(t, hi); hi2 = m3.end() if m3 else len(t)
            if len(t[lo:hi2].strip()) <= limit: hi = hi2
    sent = t[lo:hi].strip() or t
    if len(sent) <= limit: return sent
    lead = len(t[lo:hi]) - len(t[lo:hi].lstrip()); rel0 = max(0, s0 - lo - lead); rel1 = max(rel0 + 1, e0 - lo - lead)
    # start at the clause that holds the cue, then widen to word edges
    starts = [0] + [m.end() for m in _CLAUSE.finditer(sent)]
    a = max([x for x in starts if x <= rel0] or [0]); b = len(sent)
    room = limit - 1
    if b - a > room:
        if a == 0 and rel1 <= room - 1: b = room
        else: b = min(len(sent), a + room)
    if b - a > room: b = a + room
    chunk = sent[a:b]
    if b < len(sent):
        cut = chunk.rfind(" ")
        if cut > room * 0.5: chunk = chunk[:cut]
    chunk = chunk.strip(" ,;:-")
    pre = "\u2026" if a > 0 else ""; post = "\u2026" if a + len(chunk) < len(sent) - 1 else ""
    out = pre + chunk + post
    if len(out) > limit: out = pre + chunk[:limit - len(pre) - len(post)].rsplit(" ", 1)[0] + post
    return out


# ---- wording for the 12 patterns added on 2026-11-26 (new, not validated on real chats) ------------------------------------------------------------------------------------------------------
# These lists are NOT part of tag(): tag() and its tags are exactly as before, so no old detector reads them. `group_tags(text)` is used only by the new detectors in pattern_detect.py.
# Every list is narrow on purpose: a missed pattern is better than a wrong one. They describe wording of MESSAGES.
#   hostile   direct hostile wording to someone: shut up, you are pathetic, I hate you, whose fault, you always ...   crit      a criticism of the person, not of one act (you are so lazy, what is wrong with you)
#   defend    a defence or a counter (that is not true, you do the same)       contempt  mockery or an eye-roll (oh sure, lol ok, good for you, the eye-roll emoji)
#   repair    an attempt to calm things down (sorry, let us stop, I need a break)   rebuff  a brush-off of such an attempt (save it, too late, sorry is not enough)
#   help      a request for help to the group (can anyone help, does anyone know)   giveup  dropping it (never mind, forget it, I will work it out myself)
#   doubt     a doubt about a plan (I am not sure, bad idea)   dismiss  a doubt dismissed or mocked (relax, stop being negative)   agree  agreement   plan  a plan or proposal
#   negmood   a negative tone (ugh, worst, I hate, so annoying)   grief  wording of loss or bad news (a shared reaction to that is not a spread of tone)
#   outside   an outside group named with a label (those clowns, they are all trash)   we  a shared view (we all, everyone knows)   disagree  a disagreement (not all of them)   attack  an attack on a member who disagrees
#   demand    a demand (you must, I demand, now)   threat  a consequence put as a threat (or else, I will leave, last chance)   exit  leaving or cutting off   fail  a loss or a mistake (we lost, you threw)
#   fault     blame put on a member (his fault, because of him)   support  support for a blamed member (not your fault, leave him alone)   game  a word of a game chat   callout  a call-out of a game mistake   quitgame  mute or leave
#   joke      a joking marker (lol, haha, jk, an emoji): a hostile word with one is not read as hostile

_G_HOSTILE = _c(r"\bshut up\b", r"\bshut your\b", r"\bget lost\b", r"\bgo away\b", r"\bscrew (?:you|off)\b", r"\bi hate you\b", r"\bsick of you\b", r"\bfed up with you\b", r"\bcan'?t stand you\b",
                r"\bwhat'?s wrong with you\b", r"\bwhat is wrong with you\b", r"\bgrow up\b", r"\bdon'?t talk to me\b", r"\bnobody asked (?:you|for your)\b", r"\bwho asked you\b", r"\bnobody cares\b",
                r"\byou(?:'re| are) (?:(?:so|such|really|just|a|an|the|total|complete|absolute|fucking|f\*+ing) ){0,3}(?:useless|pathetic|annoying|joke|liar|selfish|lazy|stupid|dumb|idiot|ridiculous|disgusting|worthless|clown|loser|"
                r"incompetent|rude|impossible|unbearable|mess|failure|waste|moron|jerk|fraud|coward|snake|disgrace|embarrassment|menace|problem|burden)\b",
                r"\b(?:idiot|moron|loser|pathetic|clown|jerk|dumbass)\b", r"\byour fault\b", r"\bit'?s all on you\b", r"\bblame you\b", r"\byou (?:always|never) \w+", r"\bnot my problem\b",
                r"\bi don'?t care (?:what|about) you\b", r"\bpiss off\b", r"\bfuck (?:you|off)\b", r"\bscrew you\b", r"\bdisgusting\b", r"\bstop talking\b", r"\bdon'?t you dare\b")
_G_CRIT = _c(r"\byou(?:'re| are) (?:(?:so|such|really|just|a|an|the|always|totally|completely) ){0,3}(?:lazy|selfish|useless|pathetic|careless|irresponsible|immature|childish|rude|annoying|arrogant|liar|mess|incompetent|hopeless|"
             r"clueless|stupid|dumb|idiot|ridiculous|impossible|unreliable|dishonest|difficult|disrespectful|inconsiderate|thoughtless|sloppy|negative|failure|worst|problem|joke)\b",
             r"\byou (?:always|never) (?!said|told|replied|answered|called|texted|asked|made me laugh)\w+", r"\bwhat'?s wrong with you\b", r"\bwhat is wrong with you\b", r"\btypical (?:of )?you\b", r"\bthat'?s (?:so )?like you\b",
             r"\byou(?:'re| are) the (?:worst|problem)\b", r"\byou (?:just )?(?:don'?t|do not) (?:care|listen|think|try)\b", r"\bnothing is ever enough for you\b")
_G_DEFEND = _c(r"\bthat'?s not true\b", r"\bthat is not true\b", r"\bnot true\b", r"\bi didn'?t\b", r"\bi did not\b", r"\bnot my fault\b", r"\bdon'?t blame me\b", r"\byou(?:'re| are) the one\b", r"\bthat'?s unfair\b",
               r"\bthat is unfair\b", r"\byou do the same\b", r"\bwhat about you\b", r"\bi'?m not (?:the one|lazy|selfish|useless)\b", r"\bnot fair\b", r"\bi was only\b", r"\bi (?:do|did) (?:try|care|help)\b", r"\bso are you\b")
_G_CONTEMPT = _c(r"\boh sure\b", r"\byeah,? right\b", r"\blol,? ok(?:ay)?\b", r"\bgood for you\b", r"\bboo ?hoo\b", r"\bcry (?:about it|me a river)\b", r"\boh please\b", r"\bnice try\b", r"\bas if\b", r"\bsure you did\b",
                 r"\bhow original\b", r"\bwow,? ok\b", "\U0001F644", r"\bsmh\b", r"\bso dramatic\b", r"\bpoor (?:you|baby)\b", r"\bget over it\b", r"\bwhatever you say\b", r"\bkeep telling yourself\b", r"\bsure,? buddy\b",
                 r"\bright,? because\b", r"\bsay it louder\b", r"\bwhat a joke\b", r"\bpathetic\b", r"\bgrow up\b")
_G_REPAIR = _c(r"\bi'?m (?:really |so |truly )?sorry\b", r"\bi apologi[sz]e\b", r"\blet'?s (?:both |all )?(?:calm down|stop|take a break|drop it|not fight|start over|move on)\b", r"\bcan we (?:please )?(?:stop|calm down|take a break|start over)\b",
               r"\bi need a break\b", r"\bi don'?t want to (?:fight|argue)\b", r"\bcan we talk (?:about this )?(?:later|tomorrow|tonight)\b", r"\btruce\b", r"\bmy bad\b", r"\blet'?s not argue\b", r"\bi didn'?t mean (?:it|that)\b",
               r"\bpeace\b", r"\bi'?ll stop\b", r"\blet us (?:stop|calm down)\b", r"\bsorry i (?:snapped|yelled|said)\b")
_G_REBUFF = _c(r"\bsave it\b", r"\btoo late\b", r"\bdon'?t (?:even )?bother\b", r"\bi don'?t care\b", r"\bsorry (?:doesn'?t|isn'?t|won'?t|means nothing)\b", r"\byou always say that\b", r"\bnot good enough\b", r"\bspare me\b",
               r"\bdon'?t tell me (?:to|what)\b", r"\bnow you'?re sorry\b", r"\byeah,? right\b", r"\bsure you are\b", r"\boh now\b", r"\bwhatever\b", r"\bnice try\b", r"\bdon'?t (?:apologi[sz]e|say sorry)\b", r"\bnot buying it\b")
_G_HELP = _c(r"\bcan (?:anyone|anybody|someone|somebody) (?:please )?help\b", r"\bdoes (?:anyone|anybody|someone) know\b", r"\bis (?:anyone|anybody|someone) (?:able|free|around)\b", r"\bdoes (?:anyone|anybody) (?:have|use)\b",
             r"\bi need help\b", r"\bneed (?:some )?help\b", r"\bhelp me\b", r"\bcould (?:anyone|someone|somebody) (?:please )?(?:help|tell|explain|show|check|look)\b", r"\bany (?:ideas|advice|tips)\b", r"\bplease help\b",
             r"\bcan (?:anyone|anybody|someone|somebody) (?:please )?(?:tell|explain|show|check|look|send|share)\b", r"\bhow do (?:i|you|we) \w+")
_G_GIVEUP = _c(r"\bnever ?mind\b", r"\bnvm\b", r"\bforget it\b", r"\bguess not\b", r"\bi'?ll (?:figure|work) it out (?:myself|on my own)\b", r"\bthanks anyway\b", r"\bno one (?:answers|cares|replies)\b", r"\bnobody (?:answers|cares|replies)\b",
               r"\bok then\b", r"\bnot like anyone\b", r"\bi'?ll do it myself\b", r"\bnever mind then\b", r"\bfine,? i'?ll\b")
_G_DOUBT = _c(r"\bi'?m not sure (?:about |this|that|we|it)", r"\bi doubt\b", r"\bi don'?t think (?:this|that|we|it)\b", r"\bi'?m (?:a bit |really )?worried\b", r"\bi have (?:some )?(?:concerns|doubts|reservations)\b", r"\bis this a good idea\b",
              r"\bare we sure\b", r"\bwhat if (?:it|this|that|we)\b", r"\bi disagree\b", r"\bi'?m not convinced\b", r"\bbad idea\b", r"\bnot a good idea\b", r"\bi don'?t agree\b", r"\bi'?m not comfortable with\b", r"\bi'?m not so sure\b")
_G_DISMISS = _c(r"\brelax\b", r"\bstop (?:being|worrying|complaining|whining|moaning)\b", r"\bnobody asked\b", r"\bdon'?t be (?:so )?negative\b", r"\byou'?re (?:always )?(?:negative|complaining)\b", r"\boverthinking\b",
                r"\bworry too much\b", r"\blol,? ok\b", r"\bhere we go\b", r"\bwho cares\b", r"\bno one cares\b", r"\bnot helpful\b", r"\bdrop it\b", r"\bkill ?joy\b", r"\bit'?s (?:already )?decided\b", r"\bwe'?ve (?:already )?decided\b",
                r"\bget on board\b", r"\bso dramatic\b", r"\bbe positive\b", r"\bdon'?t ruin\b", r"\bparty pooper\b", r"\bnot again\b", r"\bnoted,? (?:and )?(?:ignored|moving on)\b")
_G_AGREE = _c(r"\bi agree\b", r"\bagreed\b", r"\blet'?s do it\b", r"\bsounds (?:good|great)\b", r"\bi'?m in\b", r"\bcount me in\b", r"\bgreat (?:plan|idea)\b", r"\ball in\b", r"\bme too\b", r"\bsame here\b", r"\bperfect\b",
              r"\bgood idea\b", r"\bdone deal\b", r"\byes\b", r"\bdefinitely\b", r"\bthe plan is good\b", r"\bgo for it\b")
_G_PLAN = _c(r"\blet'?s\b", r"\bwe should\b", r"\bwe will\b", r"\bwe'?re going to\b", r"\bthe plan\b", r"\bi (?:suggest|propose)\b", r"\bhow about\b", r"\bwe could\b", r"\bwe'?ll\b", r"\bwhat if we\b")
_G_NEGMOOD = _c(r"\bthis sucks\b", r"\bi hate\b", r"\bawful\b", r"\bterrible\b", r"\bthe worst\b", r"\bugh\b", r"\bso annoying\b", r"\bcan'?t believe\b", r"\bsick of\b", r"\bfed up\b", r"\bpathetic\b", r"\bdisaster\b",
                r"\bhorrible\b", r"\buseless\b", r"\bfurious\b", r"\bwhat a mess\b", r"\bunbelievable\b", r"\bgarbage\b", r"\btrash\b", r"\bi'?m done\b", r"\bso bad\b", r"\bannoy\w*", r"\bfrustrat\w+", r"\ba mess\b", r"\bsucks\b", r"\bhate\b", r"\bridiculous\b", r"\bwaste of\b", r"\bnothing works\b")
_G_GRIEF = _c(r"\bsorry to hear\b", r"\bpassed away\b", r"\bdied\b", r"\bfuneral\b", r"\bhospital\b", r"\brip\b", r"\bcondolences\b", r"\bthoughts and prayers\b", r"\bsad news\b", r"\bbad news\b", r"\bcancer\b", r"\bloss of\b")
_OUT_NOUN = r"(?:people|guys|clowns|idiots|noobs|losers|folks|ones|kids|newbies|outsiders|cheaters|liars|amateurs|snobs)"
_G_OUTSIDE = _c(rf"\b(?:those|these|the) (?:\w+ )?{_OUT_NOUN}\b(?= (?:are|is|always|just|never|think|don'?t|can'?t|need|should|will|keep)\b)", r"\bthey(?:'re| are) (?:all |just |such |all just )*(?:idiots|trash|noobs|clowns|losers|cheaters|liars|scum|garbage|pathetic|stupid|useless|fake|snakes|the enemy|toxic)\b",
                r"\bthe other (?:team|side|clan|guild|group|camp)\b(?= (?:are|is|always|just|never|cheats?|cheated|only|will|can'?t))", r"\bthose (?:\w+ )?(?:idiots|clowns|noobs|losers|cheaters)\b", r"\bthem and us\b", r"\bus (?:vs\.?|versus|against) them\b")
_G_WE = _c(r"\bwe all\b", r"\bevery(?:one|body) (?:here )?(?:knows|agrees|thinks|can see)\b", r"\bwe (?:agree|know|think|believe|(?:are|'re) the)\b", r"\bour (?:side|team|group|clan|guild)\b", r"\bus\b", r"\bwe(?:'re| are) (?:all )?(?:in this|together|right)\b")
_G_DISAGREE = _c(r"\bnot all of (?:them|us|these)\b", r"\bthat'?s not fair\b", r"\bthat'?s unfair\b", r"\bi don'?t think (?:they|all|that)\b", r"\bthey'?re not (?:all )?(?:that|so|like)\b", r"\bcome on,? (?:guys|everyone|it'?s)\b",
                 r"\blet'?s not (?:be|do|say|go|blame)\b", r"\bi (?:disagree|don'?t agree)\b", r"\bthey seem (?:fine|nice|ok|okay)\b", r"\bnot everyone\b", r"\bthere'?s no need\b", r"\bit'?s just a\b", r"\bi (?:know|like) (?:some of )?them\b")
_G_ATTACK = _c(r"\btraitor\b", r"\bwhose side\b", r"\bwho'?s side\b", r"\byou'?re with them\b", r"\bstop defending\b", r"\bwhy are you defending\b", r"\bgo join them\b", r"\bgo be with them\b", r"\bsell ?out\b",
               r"\bfake (?:fan|friend|member)\b", r"\bnot one of us\b", r"\bleave then\b", r"\bgo (?:play|hang out) with them\b", r"\bone of them\b")
_G_DEMAND = _c(r"\byou (?:have to|must|need to|better|will)\b", r"\bi demand\b", r"\bdo it now\b", r"\bi (?:insist|need you to)\b", r"\bi want (?:it|this|you to|my)\b", r"\bor else\b", r"\bnow\b!", r"\byou'?d better\b",
               r"\byou owe me\b", r"\bsend (?:it|me|the)\b[^.?!]{0,30}\b(?:now|today|tonight|by)\b", r"\b(?:pay|return|give) (?:me|it|back)\b[^.?!]{0,30}\b(?:now|today|tonight|by)\b", r"\bor i (?:will|'ll)\b", r"\bbefore (?:tonight|tomorrow|friday|monday)\b")
_G_THREAT = _c(r"\bor else\b", r"\bor i(?:'ll| will)\b", r"\bif you don'?t\b[^.?!]{0,50}\b(?:i(?:'ll| will)|we(?:'ll| will)|i'?m going to|i'?m done|it'?s over)\b", r"\botherwise i(?:'ll| will)\b", r"\bi(?:'ll| will| am going to|'m going to) "
               r"(?:leave|quit|tell everyone|tell (?:them|your|the)|block you|report you|delete|cancel|stop (?:talking|speaking|replying|helping)|walk away|cut you off|expose|post (?:it|this|about)|unfriend|never speak)\b",
               r"\bthen we'?re done\b", r"\bi'?m done with you\b", r"\blast (?:chance|warning)\b", r"\bthis is your last\b", r"\bit'?s over\b", r"\byou'?ll (?:regret|be sorry|pay for)\b")
_G_EXIT = _c(r"\bi'?m (?:out|leaving|gone|done|blocking you)\b", r"\bgoodbye\b", r"\bbye\b", r"\bwe'?re done\b", r"\bit'?s over\b", r"\bi quit\b", r"\bblocked\b", r"\bleaving (?:the|this) (?:group|chat|server)\b", r"\bdon'?t contact me\b")
_G_FAIL = _c(r"\bwe lost\b", r"\bwe lose\b", r"\bwe failed\b", r"\bthat was a mistake\b", r"\bscrewed up\b", r"\bmessed up\b", r"\bmessed it up\b", r"\bruined\b", r"\bthrew\b", r"\bchoked\b", r"\bgame over\b", r"\blost (?:the|us|it)\b", r"\bwasted\b",
             r"\bwhat a (?:disaster|mess)\b", r"\bthat'?s on us\b", r"\bwe (?:got )?(?:crushed|destroyed|wiped)\b", r"\bfailed\b", r"\bmistake\b", r"\bblew it\b")
_G_FAULT = _c(r"\b(?:it'?s|its|was) (?:all )?(?:his|her|their|\w+'s) fault\b", r"\bbecause of (?:him|her|them|\w+)\b", r"\b\w+ (?:threw|lost|cost|ruined|screwed|blew|messed up|choked)\b[^.?!]{0,20}\b(?:us|it|the|that)\b", r"\bit'?s all on (?:him|her|them|\w+)\b",
              r"\bblame (?:him|her|them|\w+)\b", r"\byour fault\b", r"\bit'?s (?:all )?on you\b", r"\bthanks to (?:him|her|them|\w+)\b", r"\byou (?:threw|lost|cost|ruined|screwed|blew|messed|choked)\b", r"\b(?:he|she) (?:threw|lost|cost|ruined|screwed|blew|messed|choked)\b")
_G_SUPPORT = _c(r"\bnot (?:your|his|her|their) fault\b", r"\bit'?s fine\b", r"\bdon'?t worry\b", r"\bit wasn'?t (?:his|her|your|their)\b", r"\bleave (?:him|her|them) alone\b", r"\bstop blaming\b", r"\bwe all\b", r"\bmy bad too\b", r"\beveryone makes mistakes\b",
                r"\bno worries\b", r"\bit happens\b", r"\bnot on (?:him|her|you)\b", r"\bit'?s on all of us\b", r"\bit'?s okay\b", r"\bno big deal\b", r"\bwe'?ll get (?:the next|them)\b")
_G_GAME = _c(r"\bgame\b", r"\bmatch\b", r"\bround\b", r"\bteam\b", r"\brank(?:ed)?\b", r"\blobby\b", r"\bult\b", r"\brespawn\b", r"\bgg\b", r"\bnoobs?\b", r"\bff\b", r"\bfeed(?:ing)?\b", r"\blane\b", r"\bcarry\b", r"\bspawn\b", r"\bclutch\b",
             r"\braid\b", r"\bqueue\b", r"\bmute\b", r"\bafk\b", r"\bboss\b", r"\bsquad\b", r"\bcomp\b", r"\bpush\b", r"\bheal(?:er)?\b", r"\btank\b", r"\bdps\b", r"\bkills?\b", r"\bscore\b")
_G_CALLOUT = _c(r"\bwhat (?:was|the hell was) that\b", r"\bnice (?:one|going|job),? (?:genius|buddy|champ)\b", r"\bwhy did you\b", r"\byou (?:threw|fed|int|died)\b", r"\bfeeding\b", r"\bthat was (?:so |really )?(?:bad|awful|terrible|trash)\b",
                r"\bwho (?:picked|let)\b", r"\bunbelievable\b", r"\bhow did you (?:miss|die|not)\b", r"\bwatch (?:the|your)\b", r"\bseriously\??\b", r"\bnoob\b", r"\bnice throw\b")
_G_QUITGAME = _c(r"\bmuting you\b", r"\bi'?m muting\b", r"\bmuted\b", r"\bi'?m (?:out|leaving|done)\b", r"\bi quit\b", r"\buninstall\b", r"\bgg ff\b", r"\bgoing afk\b", r"\bleaving the (?:game|lobby|match|party)\b", r"\bgg,? i'?m out\b", r"\bnot playing with\b")
_G_JOKE = re.compile(r"\blol\b|\blmao\b|\bhaha+\b|\bhehe\b|\bjk\b|\bjust kidding\b|\bkidding\b|[\U0001F600-\U0001F606\U0001F602\U0001F923\U0001F609\U0001F60B\U0001F61C\U0001F61B]|:\)|;\)|:D|\bxd\b|\bjoking\b", I)
# ---- wording for the 5 Toxic-level patterns added later on 2026-11-26 (new, not validated). Same rules as above: narrow lists, describing wording of MESSAGES, read only by the new detectors.
#   miss      a late or broken promise pointed at (you said Monday, still waiting, you promised)     insult   a personal insult or put-down (you are useless, idiot, nobody wants you here)
#   stopask   a complaint about being asked (stop checking up on me, so needy, none of your business)  cthreat  an if-then message with a hostile or coercive consequence (say that again and see what happens). Never wording of physical harm
#   jab       a rude or dismissive push after a no (do not be boring, just log in already, whatever)  debt  help given held up as owed (after everything I do for you, you owe me)
#   answerme  a demand for an answer (answer me, yes or no, I am waiting)
#   vow       a promise by the writer in words of a plan (I will finish it tonight, I promise)
#   pushback  a reply that rejects the framing (I did not ask you to, not fair, stop making me the bad guy)
_CONSEQ = (r"(?:regret|be sorry|pay(?: for)?|consequences|trouble|find out|see what happens|ruin|expose|tell everyone|tell (?:your|the|them|everyone)|post (?:it|this|your|about)|leak|share (?:it|your|the|this)|block you|report you|"
           r"ban you|kick you|get you (?:banned|kicked|fired|reported)|cut you off|never (?:speak|talk|forgive|help)|make your life|make you (?:regret|pay|sorry)|delete your|screenshot)")
_G_MISS = _c(r"\byou (?:said|promised|told me)\b[^.?!]{0,60}\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|yesterday|last week|earlier|already)\b", r"\byou promised\b", r"\bstill (?:not|waiting|no)\b",
             r"\bnot (?:done|finished|ready|here) yet\b", r"\bwhere is it\b", r"\bit'?s (?:late|overdue)\b", r"\bso late\b", r"\bnever (?:delivers?|happens?|comes?|shows? up)\b", r"\bnothing (?:happened|happens|changed)\b",
             r"\bbroke(?:n)? (?:your|the) promise\b", r"\bmissed (?:the|your) deadline\b", r"\byou always say that\b", r"\bsame (?:excuse|story)\b", r"\bempty promises?\b", r"\bsaid that (?:on|last|yesterday)\b",
             r"\byou said (?:that )?(?:on|last)\b", r"\bpromise and (?:never|don'?t)\b")
_G_INSULT = _c(r"\byou(?:'re| are) (?:(?:so|such|really|just|a|an|the|total|complete|absolute|fucking) ){0,3}(?:liar|useless|pathetic|worthless|loser|clown|idiot|moron|joke|disgrace|waste|fraud|failure|coward|selfish|lazy|stupid|dumb|"
               r"hopeless|embarrassment|jerk|needy|noob)\b", r"\b(?:idiot|moron|loser|clown|jerk|dumbass|worthless|useless|pathetic)\b", r"\bshut up\b", r"\bnobody (?:wants|likes) you\b", r"\buninstall\b",
               r"\byou only think (?:about|of) yourself\b", r"\bwhat is wrong with you\b", r"\bwhat'?s wrong with you\b", r"\bnoob\b", r"\bgrow up\b")
_G_VOW = _c(r"\bi promise\b", r"\bthis time i mean it\b", r"\bi(?:'ll| will)\b[^.?!]{0,40}\b(?:tonight|today|tomorrow|later|this week|by (?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|noon|tonight|tomorrow|the end)|next week|first thing|asap|soon)\b",
            r"\bi(?:'ll| will) (?:send|finish|do|fix|get|have|deliver|pay|bring|call|reply|sort|make)\b", r"\bit will be (?:done|ready|there)\b", r"\bwill (?:do|finish|send) (?:it|that|them)\b")
_G_STOPASK = _c(r"\bstop (?:checking up|asking|pushing|analy[sz]ing|nagging|bugging|texting|questioning|interrogating|harassing|checking|prying|hounding|pestering)\b", r"\b(?:so|too) (?:needy|clingy)\b", r"\bit'?s exhausting\b",
                r"\byou(?:'re| are) (?:so |being |too )?(?:needy|clingy|paranoid|obsessed|dramatic)\b", r"\bdon'?t owe you (?:an )?(?:answer|explanation)\b", r"\bnone of your business\b", r"\bnot your business\b",
                r"\bgive it a rest\b", r"\bdon'?t ask me\b", r"\bwhy do you (?:care|need to know)\b", r"\bstop (?:being )?(?:needy|clingy)\b", r"\bwhy are you (?:always|so) (?:asking|checking)\b")
_G_ANSWERME = _c(r"\banswer me\b", r"\bsay something\b", r"\btell me (?:now|right now|the truth|why)\b", r"\breply (?:to me )?(?:now|already)\b", r"\bpick up\b", r"\bgive me an answer\b", r"\byes or no\b",
                 r"\bi(?:'m| am) waiting\b", r"\bwhy (?:aren'?t|won'?t) you (?:answering|replying)\b")
_G_CTHREAT = _c(r"\b(?:say|do|try|ask|mention|bring|tell me) (?:that|it|this) again and\b", r"\bsee what happens\b", r"\bsee what (?:i|we) (?:do|will do)\b", r"\b(?:try|test) me and\b", r"\bor else\b",
                r"\byou(?:'ll| will) (?:regret|be sorry|find out|see what|pay)\b", r"\bor you(?:'ll| will) (?:regret|be sorry|pay)\b",
                rf"\bif you (?:ever |don'?t |do |say |tell |try |leave |block |ignore |talk |dare |keep |reply |answer |go |refuse |won'?t )?[^.?!]{{0,60}}\b(?:you|i|we|it|there)(?:'ll| will) [^.?!]{{0,40}}\b{_CONSEQ}",
                rf"\bdon'?t make me\b[^.?!]{{0,40}}\b{_CONSEQ}")
_G_JAB = _c(r"\b(?:don'?t|do not) be (?:so )?(?:boring|lame|dull|a baby|like that|difficult|weak)\b", r"\bwhatever\b", r"\bjust (?:log in|do it|come|say yes|join|answer|reply|send it|get on|hop on) already\b",
            r"\b(?:log in|join|come|answer|reply|do it|hop on|say yes) already\b", r"\bstop (?:being )?(?:boring|lame|difficult|dramatic|making excuses)\b", r"\bno fun\b", r"\bso boring\b", r"\bquit (?:it|being|whining)\b",
            r"\b(?:don'?t|do not) be a (?:baby|wimp|chicken)\b", r"\bwhy (?:are|do) you (?:have to be|always) (?:so )?(?:difficult|lame|annoying)\b", r"\bfine,? be that way\b", r"\bsuit yourself\b", r"\bstop (?:acting|being) (?:like|so)\b")
_G_DEBT = _c(r"\bafter (?:all|everything) (?:i|we)(?:'ve| have)? (?:do|did|done|give|gave|given|sacrifice[d]?)\b", r"\bdid you see (?:that )?i (?:covered|helped|paid|did|fixed|drove)\b",
             r"\bi(?:'ve| have)? (?:covered|helped|paid|drove|bailed|carried|stood up|vouched|given|sacrificed)\b[^.?!]{0,50}\b(?:for you|you|your)\b", r"\byou owe me\b", r"\bremember who (?:helps|helped|was there|covered|paid)\b",
             r"\bthe least you could do\b", r"\bi did (?:so much|everything|all that) for you\b", r"\bungrateful\b", r"\bnot even a thank you\b", r"\bnever (?:even )?(?:thank|say thanks)\b")
_G_PUSHBACK = _c(r"\bi did(?:n'?t| not) ask (?:you|for)\b", r"\bi never asked\b", r"\bi didn'?t ask\b", r"\bstop making me (?:the|feel)\b", r"\bnot (?:fair|my fault)\b", r"\bthat'?s not fair\b", r"\bthat is not fair\b",
                 r"\bnot a debt\b", r"\bi don'?t owe\b", r"\bi never agreed\b", r"\bstop (?:using|bringing up|guilt)\b", r"\bdon'?t (?:guilt|use that)\b", r"\bthat'?s not why\b", r"\bi didn'?t (?:want|need) (?:it|that|your)\b")
_G_TAGS: list[tuple[str, re.Pattern]] = [("hostile", _G_HOSTILE), ("crit", _G_CRIT), ("defend", _G_DEFEND), ("contempt", _G_CONTEMPT), ("repair", _G_REPAIR), ("rebuff", _G_REBUFF), ("help", _G_HELP), ("giveup", _G_GIVEUP),
                                          ("doubt", _G_DOUBT), ("dismiss", _G_DISMISS), ("agree", _G_AGREE), ("plan", _G_PLAN), ("negmood", _G_NEGMOOD), ("grief", _G_GRIEF), ("outside", _G_OUTSIDE), ("we", _G_WE),
                                          ("disagree", _G_DISAGREE), ("attack", _G_ATTACK), ("demand", _G_DEMAND), ("threat", _G_THREAT), ("exit", _G_EXIT), ("fail", _G_FAIL), ("fault", _G_FAULT), ("support", _G_SUPPORT),
                                          ("game", _G_GAME), ("callout", _G_CALLOUT), ("quitgame", _G_QUITGAME),
                                          ("answerme", _G_ANSWERME), ("miss", _G_MISS), ("vow", _G_VOW), ("insult", _G_INSULT), ("stopask", _G_STOPASK), ("cthreat", _G_CTHREAT), ("jab", _G_JAB), ("debt", _G_DEBT), ("pushback", _G_PUSHBACK)]
_VIOLENCE = re.compile(r"\b(?:kill|hurt|beat|burn|shoot|stab|murder|hit you|punch|break your|find you|come for you)\w*\b", I)          # wording of physical harm is High Risk's, never read as a threat here
MAX_GROUP_CHARS = 4000


def group_tags(text: str) -> dict[str, tuple[int, int]]:
    """{tag: (start, end)} for the tags above (not in tag()). A message with a joking marker has no `hostile`, `crit`, `contempt` or `threat` tag. A message with wording of physical harm has no `threat` tag: High Risk reads that."""
    t = normalise((text or "")[:MAX_GROUP_CHARS]); out: dict[str, tuple[int, int]] = {}
    if len(t.strip()) < 2: return out
    for name, rx in _G_TAGS:
        m = rx.search(t)
        if m: out[name] = (m.start(), m.end())
    if _G_JOKE.search(t):
        out["joke"] = (0, 0)
        for k in ("hostile", "crit", "contempt", "threat", "attack", "fault", "negmood", "insult", "cthreat", "jab"): out.pop(k, None)
    if "threat" in out and _VIOLENCE.search(t): out.pop("threat")
    if "cthreat" in out and _VIOLENCE.search(t): out.pop("cthreat")          # wording of physical harm is High Risk's: never read as an if-then message here
    return out


def heat(text: str) -> int:
    """How hostile one message is, 0 to 5: the number of distinct hostile matches (at most 3), one more for two or more exclamation marks or a capitalised word of three letters or more, one more for a criticism of the person."""
    t = normalise((text or "")[:MAX_GROUP_CHARS])
    if _G_JOKE.search(t): return 0
    hits = {m.group(0).lower() for m in _G_HOSTILE.finditer(t)}
    if not hits and not _G_CRIT.search(t) and not _G_FAULT.search(t): return 0
    n = min(3, len(hits)) + int(t.count("!") >= 2 or bool(re.search(r"\b[A-Z]{3,}\b", t))) + int(bool(_G_CRIT.search(t)))
    return max(1, min(5, n))
