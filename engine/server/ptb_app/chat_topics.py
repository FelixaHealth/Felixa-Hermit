"""Ask Felixa, ready-made answers about Felixa itself: what it covers and what it does not, what "no flags" means, whether a chat is "safe", what a named pattern is, what it cannot do.

These questions get a FIXED, short, plain answer. They never depend on an AI, and they say the same thing before a run, after a run and with or without an upload. The answers are about messages, never people,
nothing in them is proven, and "no flags" is never "safe". The pattern answers come from the pattern library (no personal text).

How a question is matched: the question is lower-cased and every keyword is a WHOLE WORD (or a whole phrase), so "aside" is not "side" and "present" is not "resent". The first topic that fits wins (see TOPIC_ORDER).
When nothing fits, the caller says "I do not know that one" and offers three ideas; it never answers with the nearest wrong topic.

A ready-made answer is at most 80 words and 4 bullet lines (`cap_reply` is the safety net; the texts are written to fit without it). This file does not import chat.py (chat.py imports this one).

Everyday questions about USING THE PAGE have fixed answers too (print, save, start over, login, phone, dark mode, help, rename, the tick, stop, languages): each names the buttons as the page names them and says only
what web/ and server/ do (tests/test_audit3_chat.py reads web/ and fails when a button is renamed). A question of this kind that fits none of them gets "I do not know that one" and a pointer to How to read this.
The broad words of these topics (account, profile, manual, tutorial, reset, stop, download, email address, login, phone ...) mean the page only in a question that ASKS about the page: how, where, whether it has or needs
something, or "I want to" (`_PAGE_ASK`); "an account of the story", "a manual process" or "a reset in a relationship" keep the topic they had before. The two answers that begin with "No." (login, rename) do so only for
a question that can be answered with no. Measured on 133 ordinary questions that are not about the page (75 of mine, 58 of the third checker): before the fix 56 took a page topic, now none (each has the topic it had before the page
topics); 66 questions about the page: 64 got their topic before, 66 now; 1,368 in a grid (openings x cores x tails): 540 differed from the copy before the third audit, now none. A question that asks
(can I, how do I, is there ...) but tells a story about people and their messages ("Do I have to answer when my partner asks me to start over?") is not about the page either (`_CHAT_STORY`): of 20 such hard
cases 13 still took a page topic with the frame alone, now none (they were tuned on, not held out).

Audit 4 (chat4b). A question about what happens to a PICTURE ("Are my pictures kept?", "Do you send my screenshots to Anthropic?", "Will my pictures be deleted?") is answered "No. The pictures are not kept and none is sent
anywhere." (`pictures_answer`; the word "No." only for a question that can be answered with no, and not for "Are my pictures private?"), a question about faces, emoji or stickers "No. Felixa reads only the words in a
picture."; "Does Felixa call the police?" is the topic "contact" ("No. Felixa does not call the police or contact anyone."); a question in English about languages is answered at once ("The word rules read English only,
and I answer in English only.", "Not well." for a named language) and "I answer in English only. Please ask me in English." is for a question in another language or about asking in one (`language_answer`); "Is it private?"
is a privacy question; the messages that Felixa calls evidence ("the messages that count as evidence") are not the proof topic. The sentence about contact details says what is true: "Felixa hides the emails, phone
numbers and links it can see. It can miss one." (`MASK_NOTE`)."""
from __future__ import annotations
import re
from typing import Mapping, Sequence

from . import categories, chat_lang, config, limits, patterns

SAFETY = "If someone may be in danger, please call your local emergency number."
NOT_VALIDATED = "Nothing here is proven. A flag is a question to look at, not a fact. It is about messages, not people."
NOT_ALL_WELL = "This does not mean all is well."
NO_CATEGORY_REPLY = "No category was picked, so none was looked for. Only the tracks you ticked were read. Run it again with a question picked to look for patterns."          # the reply when the result has no category in it (focus.none)
MAX_WORDS = 80
MAX_BULLETS = 4


# ---- small helpers -----------------------------------------------------------------------------------------------------------------------------------------------------------------

def norm(text: str) -> str:
    """The question in lower case, with curly quotes made plain and spaces made single."""
    t = (text or "").lower().replace("’", "'").replace("‘", "'")
    return re.sub(r"\s+", " ", t).strip()


def words(text: str) -> int:
    return len(text.split())


def bullets(lines: Sequence[str]) -> str:
    return "\n".join("- " + ln for ln in lines)


def _cut(text: str, max_words: int) -> str:
    """Cuts a text at the last sentence end (or line end) inside `max_words`."""
    if words(text) <= max_words: return text
    count = 0; end = 0
    for m in re.finditer(r"\S+", text):
        count += 1
        if count > max_words: break
        end = m.end()
    head = text[:end]; stops = [m.end() for m in re.finditer(r"[.!?](?=\s|$)|\n", head)]
    return (head[:stops[-1]] if stops else head.rstrip(",;: ") + ".").strip()


def cap_reply(text: str, max_words: int = MAX_WORDS, max_bullets: int = MAX_BULLETS) -> str:
    """A ready-made answer is at most `max_words` words and `max_bullets` bullet lines. Extra bullet lines go first, then whole lines from the end, and only then words at a sentence end. The ready-made texts
    are written to fit, so this is a net: a test checks that no ready-made answer needs it."""
    out: list[str] = []; n = 0
    for ln in (text or "").strip().split("\n"):
        if ln.startswith("- "):
            n += 1
            if n > max_bullets: continue
        out.append(ln)
    while len(out) > 1 and words("\n".join(out)) > max_words: out.pop()
    return _cut("\n".join(out), max_words).strip()


def fit(core: str, extras: Sequence[str] = (), tail: str = "", max_words: int = MAX_WORDS) -> str:
    """`core`, then each extra line (a bullet line, or a plain line) while the whole stays within `max_words`, then `tail` (the sentence that must always be there, like "Nothing here is proven")."""
    text = core
    for e in extras:
        if words("\n".join(x for x in (text, e, tail) if x)) <= max_words: text = text + "\n" + e
    return "\n".join(x for x in (text, tail) if x)


def and_list(text: str) -> str:
    """"a, b, c" as "a, b and c"."""
    head, sep, last = text.rpartition(", ")
    return f"{head} and {last}" if sep else text


def _plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n:,} {one if n == 1 else (many or one + 's')}"


# ---- which topic is it? ------------------------------------------------------------------------------------------------------------------------------------------------------------

_DATA = r"(?:chat|conversation|messages?|texts?|data|files?|uploads?|information|info|names?|pictures?|photos?|screenshots?)"
_YOU = r"(?:it|this|that|felixa|ptb|you|the (?:app|tool|engine|system|software|ai))"

_UNREAD = re.compile(
    r"\b(?:set|put|left|leave) aside\b|\bnot (?:been )?read\b|\bunread\b|\bneeds? a (?:real )?person\b|"
    r"\b(?:did(?:n't| not)|do(?:es)?(?:n't| not)|never|won't|will not) (?:read|look at|use|count|judge|assess|check)\b[^.?!]{0,30}\b(?:messages?|lines?|texts?)\b|"
    r"\b(?:messages?|lines?)\b[^.?!]{0,40}\b(?:skipped|ignored|left out|set aside|withheld|held back|not assessed|not used|not counted|too short|not looked at|not checked|dropped)\b|"
    r"\b(?:skip\w*|ignored|dropped|withheld)\b[^.?!]{0,20}\b(?:messages?|lines?)\b|"
    r"\b(?:does|do|will|can|how does|how do)\b[^.?!]{0,25}\b(?:felixa|it|this|the app|ptb|you|the tool)\b[^.?!]{0,20}\b(?:read|handle|treat|deal with|assess|judge|check|flag|detect|see|show|find|catch|pick up|score)\b[^.?!]{0,25}\b(?:threats?|threatening|self[- ]?harm|violen\w*|suicid\w*|harmful words?|danger words?|dangerous words?)")

_PRIVACY = re.compile(
    r"\b(?:privacy|confidential\w*|anonymi[sz]\w*|gdpr)\b|"
    rf"\b(?:is|are|will|would|does|do|can)\b[^.?!]{{0,30}}\b{_DATA}\b[^.?!]{{0,25}}\b(?:private|secure|saved|stored|kept|shared|sent|logged|recorded|deleted|forgotten|uploaded|leave|leaves)\b|"
    rf"\b(?:do|does|will|can|would)\b[^.?!]{{0,20}}\b(?:you|it|felixa|anthropic|claude|the app|anyone|someone)\b[^.?!]{{0,20}}\b(?:save|store|keep|share|send|log|record|see|read|delete|forget|sell)\b[^.?!]{{0,30}}\b{_DATA}\b|"
    rf"\bwho\b[^.?!]{{0,15}}\b(?:can |could |will )?(?:see|read|access|get|has)\b[^.?!]{{0,25}}\b{_DATA}\b|"
    rf"\bwhere\b[^.?!]{{0,20}}\b{_DATA}\b[^.?!]{{0,15}}\b(?:go|goes|stored|saved|kept|sent)\b|"
    rf"\b(?:delete|remove|erase|forget|clear)\b[^.?!]{{0,15}}\b(?:my|the|this|all)\b[^.?!]{{0,10}}\b{_DATA}\b|"
    r"\bsafe to (?:upload|share|send|paste)\b|\bis my\b[^.?!]{0,12}\b(?:data|information|files?|uploads?)\b[^.?!]{0,10}\b(?:safe|private|secure)\b|"
    r"\b(?:is|are)\s+(?:it|this|that|everything|this app|the app|the tool|felixa|ptb|[\w ]{0,25}engine)\s+(?:\w+\s+)?(?:private|confidential|secure|anonymous)\b(?! (?:context|conversation|chat))")          # "Is it private?" (not "Is Private Conversation the right context?")

_SAFE = re.compile(
    r"\b(?:is|are|was|am|be|would|will)\b(?! (?:it|this|that) (?:ok|okay|fine|alright) to\b)[^.?!]{0,30}\b(?:safe|safely|healthy|harmless)\b|"
    r"\bany(?:thing)? to worry\b|\b(?:should|do|can|shall) (?:i|we)\b[^.?!]{0,12}\b(?:worry|relax|be (?:worried|concerned|afraid|scared|alarmed))\b|\bworried about (?:this|it|the chat)\b|\bis there (?:a|any) (?:problem|danger|risk)\b|"
    r"\bsafe to (?:continue|reply|answer|go on|stay|trust)\b|\bshould i (?:be )?(?:worried|concerned|scared|afraid)\b|\bam i (?:in danger|at risk)\b")
_SAFE_WEAK = re.compile(                    # "is everything fine?", "is this a problem?": a safety question too, but "no flags - is that good?" is about the flags
    r"\b(?:is|are|was|am|be)\b[^.?!]{0,20}\b(?:it|this|that|everything|all|the chat|this chat|my chat|the conversation|the relationship|our relationship|my relationship|the situation|things|we|i)\b(?: \w+){0,2} (?:fine|ok|okay|alright|all right|normal|well|good|dangerous|risky|worrying|a problem|a concern)\b(?! to\b)")

_NOFLAGS = re.compile(
    r"\b(?:no|zero|0|nothing|none)\s+(?:flags?|patterns?|results?|findings?|hints?)\b|\bnothing\s+(?:was |is |got |has been )?(?:found|shown|flagged|detected|showing|there|to see)\b|"
    r"\b(?:found|flagged|detected|shows?|showed) nothing\b|\bwhy (?:are there|is there|did you find|was there|were there) no\b|\bempty results?\b|\bnothing at all\b")

_CANNOT = re.compile(
    rf"\b{_YOU} (?:cannot|can't|can not|couldn't|could not|is unable to|is not able to|isn't able to|doesn't|does not|don't|do not|won't|will not)\s+(?:\w+ )?(?:do|find|detect|see|read|know|tell|prove|cover|understand|judge|decide|catch|handle|support)\b|"
    r"\bwhat (?:\w+ ){0,3}?(?:not|never|can't|cannot|can not|couldn't|doesn't|does not|don't|do not|won't) (?:\w+ )?(?:do|find|detect|see|read|know|tell|cover|catch|handle)\b|"
    r"\b(?:limits?|limitations?|weakness\w*|shortcomings?|blind spots?|drawbacks?|downsides?|disadvantages?)\b|\bwhat (?:it|you|felixa|this) (?:miss(?:es)?|doesn't|does not|can't|cannot)\b|\bnot good at\b|"
    r"\bmind[- ]?read\w*|\bread\w* (?:my |his |her |their |a |the |people's |someone's )?(?:minds?|thoughts?)\b|\bwhat (?:he|she|they|\w+) (?:is |are )?(?:thinking|thinks|wants?|means?|meant|feels?|intends?|intended)\b|\bwhat (?:is|are|was) (?:he|she|they|\w+) (?:thinking|feeling|trying to say|wanting|meaning)\b|"
    r"\b(?:intent|intention|intentions)\b|\btell (?:me )?(?:if|whether) [^.?!]{0,25}\b(?:lying|lies|truth|honest|means? it)\b|\b(?:how )?(?:accurate|reliable|trustworthy|validated|precise)\b|\bcan i (?:trust|rely on) (?:it|this|you|felixa|the)\b|\bproof\b|\bprove\b|\bproven\b")

_TERMS = re.compile(
    r"^(?:what(?:'s| is| are)|what does|what do|define|explain|tell me about|meaning of)\s+(?:a |an |the |these |those )?(?:flags?|patterns?|hints?)(?:\s+mean)?\s*\??$|"
    r"\bdifference between (?:a |an |the )?(?:flags?|patterns?|hints?)\b|\bflags? (?:and|vs\.?|versus|or) patterns?\b")

_ABOUT = re.compile(
    r"^(?:what(?:'s| is)|who(?:'s| is)) (?:this|felixa|ptb|pre[- ]?toxic(?: behaviou?r)?|the app|the tool|this app|this tool)(?: for| about)?\s*\??$|"
    r"\bhow (?:does|do) (?:it|this|felixa|the app|the tool|ptb|this app|this tool) work\b|\bwhat (?:does|do|can) (?:felixa|this|it|you|the app|ptb|this app|the tool) (?:do|offer|help with)\b(?! not)|"
    r"^what are you\s*\??$|^who are you\s*\??$|\bwhat is this (?:app|tool) (?:for|about)\b|\bwhat does this app do\b")

_COVER_VERB = (r"(?:cover(?:s|ed|age)?|detect(?:s|ed|ing|ion)?|spot(?:s|ted)?|recogni[sz]e[sd]?|identify|identifies|catch(?:es)?|pick(?:s)? up|look(?:s|ing)? (?:for|out for)|check(?:s)? for|handle[sd]?|support(?:s|ed)?|include[sd]?|"
               r"know(?:s)? (?:about|of)|work(?:s)? with|deal(?:s)? with|screen(?:s)? for)")
_COVER = re.compile(
    rf"\b(?:does|do|can|could|will|would)\s+{_YOU}\b[^.?!]{{0,22}}\b{_COVER_VERB}\b|\b(?:does|do|can|could|will|would) {_YOU}(?: also| even| really)? flag\b|"
    rf"\b(?:is|are)\s+{_YOU}\b(?: \w+){{0,2}} (?:able|designed|built|made|meant|supposed) to\b[^.?!]{{0,15}}\b{_COVER_VERB}\b|\b{_COVER_VERB}\b[^.?!]{{0,22}}\b(?:by|in) (?:felixa|ptb|this app|the app|this tool)\b|"
    r"\b(?:is|are)\b[^.?!]{0,25}\b(?:covered|detected|included|supported|handled|recogni[sz]ed|caught)\b|\b(?:not|isn't|aren't) covered\b|\bwhat (?:is|are)(?:n't)? (?:\w+ )?covered\b|\bwhat does (?:it|felixa|this|the app) cover\b|"
    r"\bwhat (?:can|could|does|do|will) (?:it|you|felixa|this|the app|ptb)\b[^.?!]{0,12}\b(?:find|detect|see|spot|catch|read|check|look for|answer|recogni[sz]e|know)\b|\bwhich (?:behaviou?rs?|patterns?|things|kinds? of \w+) (?:does|do|can|will) \w+ (?:know|find|detect|cover|check|read)\b|"
    r"\bwhat (?:kinds?|types?|sorts?) of (?:\w+ ){0,2}(?:can|does|do|will)\b|\bscope\b")
_COVER_MY_CHAT = re.compile(r"\b(?:my|this|the|our|these|his|her|their) (?:chat|conversation|messages?|file|upload|results?|run)\b|\bhere\b|\bso far\b|\bdid you\b|\bhave you\b")
_COVER_ONLY_NOUN = re.compile(r"\b(?:covered|cover|covers|scope)\b")        # "find" and "see" alone ask for results; these words ask for the scope even when "my chat" is there
_MANIP = re.compile(r"\b(?:manipulat\w*|gaslight\w*|mind games?|coerc\w*|emotional blackmail)\b")
_PERSON_REF = re.compile(r"\b(?:he|she|they|him|her|them|his|hers|their|someone|somebody|anyone|this person|that person|the other (?:person|side)|my (?:boss|partner|friend|ex|wife|husband|mum|mom|dad|sister|brother|colleague|manager|team))\b")
_THANKS = re.compile(r"^(?:thanks?|thank you|thx|ok|okay|great|cool|got it|nice|perfect|good|alright|awesome)(?: (?:a lot|so much|very much|felixa))?\W*$")

# Questions about what happens to the chat and what Felixa can take, each with a fixed answer that uses the real numbers of config.py.
_DELETE = re.compile(
    r"\b(?:delete|remove|erase|forget|clear|wipe|destroy)\b[^.?!]{0,25}\b(?:my|the|this|all|our)\b[^.?!]{0,15}\b(?:data|chat|conversation|messages?|texts?|files?|uploads?|information|info|names?|pictures?|photos?|screenshots?|results?|history)\b|"
    r"\bdelete my upload\b|\bhow (?:do|can|could|would) (?:i|we|you)\b[^.?!]{0,12}\b(?:delete|remove|erase|forget|wipe)\b|\bcan (?:i|we)\b[^.?!]{0,8}\b(?:delete|remove|erase|wipe)\b[^.?!]{0,20}\b(?:it|everything|them|my)\b|\b(?:delete|remove|erase|wipe) (?:it|everything|them)\b")
_RETENTION = re.compile(
    r"\bhow long\b[^.?!]{0,35}\b(?:kept|keep|keeps|stored|store|stay|stays|saved|save|held|hold|holds|remember|remembered)\b|\bwhen\b[^.?!]{0,25}\b(?:deleted|forgotten|removed|erased|expire\w*)\b|\b(?:retention|expir\w+)\b|"
    r"\bhow (?:much )?(?:time|long)\b[^.?!]{0,25}\b(?:before|until)\b[^.?!]{0,20}\b(?:forgotten|deleted|gone|removed)\b|\b(?:is|are|will|does|do)\b[^.?!]{0,25}\b(?:kept|stored|saved)\b[^.?!]{0,15}\b(?:forever|permanently|overnight)\b|\b(?:forever|permanently)\b[^.?!]{0,15}\b(?:kept|stored|saved)\b")
_PICTURES = re.compile(
    r"\b(?:read|reads|reading|upload|uploads|add|use|work with|support|handle|scan|accept|take|open|see|look at|understand|keep|keeps|store|stores|save|saves|send|sends|share|shares|delete|deletes)\b[^.?!]{0,25}\b(?:pictures?|photos?|photographs?|screenshots?|images?|scans?|scanned|jpe?gs?|pngs?)\b|"
    r"\b(?:pictures?|photos?|photographs?|screenshots?|images?)\b[^.?!]{0,25}\b(?:kept|keep|stored|saved|deleted|sent|private|safe|read|readable|work|works|ok|okay|allowed|supported|accepted)\b|\bocr\b|\bpicture reader\b")
# What happens to a picture (audit 4, G-14): "Are my pictures kept?", "Do you send my screenshots to Anthropic?", "Is my photo saved anywhere?", "Will my pictures be deleted?". The answer is "No. The pictures are not kept and
# none is sent anywhere." (not "Yes, if this computer can", which answers "can Felixa read pictures?"). A word for a picture and a word for what is done with it have to stand together: "pictures that are saved on my phone" is a
# question about what can be read.
_PIC = r"(?:pictures?|photos?|photographs?|screenshots?|images?|scans?|jpe?gs?|pngs?)"
_PIC_FATE = (r"kept|keep|stored?|storing|saved?|saving|sent|send|sends|shared?|sharing|forwarded|uploaded to|logged|recorded|retained|copied|backed up|archived|cached|collected|stay|stays|staying|leave|leaves|go|goes|"
             r"end up|ends up|visible|available|shown|seen|private|safe|secure|confidential|anonymous|anonymi[sz]ed")
_PIC_DONE = r"(?:deleted|removed|erased|wiped|forgotten|destroyed|discarded|dropped)"
_PIC_PLACE = (r"(?:cloud|servers?|anthropic|claude|openai|google|internet|online|disk|hard drive|anywhere|anyone|anybody|someone|somebody|third part\w+|other people|a person|a human|humans|staff|employees|the ai|an ai|the model)")
_APP_SUBJ = r"(?:you|felixa|it|ptb|the app|the tool|the tick|the box|claude|anthropic|anyone|someone)"
_PICTURE_KEPT = re.compile(
    rf"\b{_PIC}\s+(?:(?:is|are|be|been|being|get|gets|got|was|were|also|ever|really|actually|just|still|permanently|forever|automatically|later)\s+){{0,3}}(?:{_PIC_FATE})\b|"
    rf"\b(?:do|does|did|will|would|can|could)\s+{_APP_SUBJ}\b[^.?!]{{0,20}}\b(?:keep|store|save|send|share|forward|log|record|retain|copy|upload|archive|cache|collect|sell)\b[^.?!]{{0,25}}\b{_PIC}\b|"
    rf"\b(?:do|does|did|will|would|can|could)\s+(?:anthropic|claude|the ai|the model|openai|google|anyone|someone|somebody|humans|people)\b[^.?!]{{0,20}}\b(?:see|read|look at|view|get)\b[^.?!]{{0,25}}\b{_PIC}\b|"
    rf"\b{_PIC}\b[^.?!]{{0,40}}\b{_PIC_PLACE}\b|\b{_PIC_PLACE}\b[^.?!]{{0,30}}\b{_PIC}\b|"
    rf"\bwhat happens to\b[^.?!]{{0,20}}\b{_PIC}\b|\bwhere\b[^.?!]{{0,20}}\b{_PIC}\b[^.?!]{{0,15}}\b(?:go|goes|gone|stored|kept|saved|sent)\b|"
    rf"\b{_PIC}\s+(?:(?:be|is|are|get|gets|got)\s+){{0,2}}{_PIC_DONE}\b|"
    rf"\bcan (?:i|we)\s+(?:keep|store|save|back ?up|archive)\b[^.?!]{{0,12}}\b(?:my|the|these|those|all)\s+(?:\w+\s+)?{_PIC}\b|"
    rf"\b(?:do|does|did|will|would)\s+(?:you|felixa|it|the app|the tool|ptb)\b[^.?!]{{0,15}}\b(?:delete|remove|erase|wipe|forget|discard|drop|destroy)\b[^.?!]{{0,25}}\b{_PIC}\b")
_PICTURE_WORDS_ONLY = re.compile(rf"\b(?:faces?|expressions?|emotions?|moods?|scenes?|objects?|places?|landmarks?|emoji|emojis|stickers?|gifs?|reactions?|handwriting|colou?rs?|logos?|who is in|what is in|people in|persons? in)\b[^.?!]{{0,40}}\b{_PIC}\b|"
                                 rf"\b{_PIC}\b[^.?!]{{0,40}}\b(?:faces?|expressions?|emotions?|moods?|scenes?|objects?|landmarks?|emoji|emojis|stickers?|gifs?|reactions?|handwriting|logos?)\b")
_PICTURE_SAFE = re.compile(r"\b(?:private|safe|secure|confidential|anonymous|anonymi[sz]ed)\b")

# "Does Felixa call the police?" (audit 4, G-20): a question about whether Felixa itself contacts anybody. "police" is also a word of the proof topic ("Can I give this to the police?"), so this one is looked at first.
_CONTACT = re.compile(r"\b(?:does|do|will|would|can|could|did)\s+(?:felixa|it|this|the app|the tool|ptb)\b[^.?!]{0,15}\b(?:call|contact|report|tell|notify|alert|inform|email|phone|text|message|ring|warn|tip off|reach out to|get in touch with)\b"
                      r"(?:(?!\b(?:if|whether|that|what|who|whom|how|why|when|where|which)\b)[^.?!]){0,25}\b(?:police|authorities|anyone|anybody|someone|somebody|my (?:boss|partner|friend|family|employer|teacher|parents)|(?:the )?(?:boss|employer|school|court|cops|emergency services|social services|helpline))\b")

_EVIDENCE = re.compile(
    r"\b(?:legal|court|courts|lawyer|lawyers|attorney|attorneys|solicitor|solicitors|barrister|police|judge|judges|lawsuit|lawsuits|tribunal|testify|testimony|subpoena|admissible|prosecut\w*|paralegal|arbitration|affidavit)\b|"
    r"\b(?:prove|proves|proved|proving|proof|proven)\b|\bevidence (?:of|that|for|against|in)\b|\b(?:is|are|as|be|count|counts|use|using|used)\s+(?:this |that |it |the (?:result|results|report|chat|page) |these |those )?(?:as |an? )?(?:legal )?evidence\b|"
    r"\bevidence\b[^.?!]{0,12}\b(?:in court|for court|for the police)\b")
_PROOF_WORDS = re.compile(r"\b(?:legal|court|courts|lawyer|lawyers|attorney|attorneys|solicitor|solicitors|barrister|police|judge|judges|lawsuit|lawsuits|tribunal|testify|testimony|subpoena|admissible|prosecut\w*|paralegal|arbitration|affidavit|prove|proves|proved|proving|proof|proven)\b")
_EVIDENCE_MESSAGES = re.compile(r"\b(?:messages?|lines?|texts?)\s+(?:that|which)\s+(?:\w+\s+){0,2}?(?:count|counts|serve|serves|are|were|is|was)\s+(?:as|for)\s+(?:the\s+|your\s+)?evidence\b|"
                               r"\b(?:messages?|lines?|texts?)\s+(?:were|are|was|is|got|get|being|been)\s+(?:set|used|taken|chosen|picked|marked|kept|saved|counted|listed|shown|treated)\s+(?:as|for)\s+(?:the\s+)?evidence\b")


def evidence_messages(message: str) -> bool:
    """True for the messages that Felixa itself calls evidence ("the messages that count as evidence", "which messages were set as evidence for the loop?"), asked without a word of law or proof: such a question is about
    the flagged messages, not about whether a result can be used in court (the topic "evidence"). (audit 4, G-01: a request to see them was answered with the proof text.)"""
    low = norm(message)
    return bool(_EVIDENCE_MESSAGES.search(low)) and not _PROOF_WORDS.search(low) and not chat_lang.evidence_words(message)


_BANDS = re.compile(
    r"\bvery[ _]likely\b|\b\d{1,3}\s?(?:%|percent|per cent)(?!\w)|\bprobabilit\w+\b|\b(?:what|how)\b[^.?!]{0,25}\b(?:likely|possible|unlikely)\b[^.?!]{0,20}\b(?:mean|means|different|differ|difference|stand)\b|"
    r"\b(?:likely|possible|unlikely)\b[^.?!]{0,10}\b(?:vs|versus|or)\b[^.?!]{0,10}\b(?:likely|possible|very likely)\b|\bdifference between (?:\w+ ){0,2}(?:likely|possible|unlikely)\b")
_CAPACITY = re.compile(
    r"\bhow many (?:messages?|lines|chats|texts|files|people)\b[^.?!]{0,25}\b(?:can|could|does|will|is|are)\b[^.?!]{0,25}\b(?:it|felixa|the app|the ai|ptb|you|read|handle|take|process|support)\b|"
    r"\b(?:max|maximum|limit|limits|largest|biggest|longest)\b[^.?!]{0,20}\b(?:messages?|file|upload|chat|size|length)\b|\bhow (?:big|large|long)\b[^.?!]{0,15}\b(?:file|chat|upload)\b[^.?!]{0,15}\b(?:can|could|may)\b|"
    r"\bhow (?:much|many)\b[^.?!]{0,10}\bcan (?:it|felixa|you)\b[^.?!]{0,12}\b(?:read|handle|take|process)\b|\b(?:too (?:big|large|long)|file size|size limit)\b")
_OTHER = re.compile(
    r"\b(?:other|outside)\b[^.?!]{0,12}\b(?:patterns?|flags?|findings?|items?)\b[^.?!]{0,25}\b(?:found|listed|apart|separate\w*|shown)\b|\b(?:why|what)\b[^.?!]{0,30}\b(?:listed|shown|put)\b[^.?!]{0,15}\b(?:apart|separately|under other|under outside)\b|"
    r"\bwhy\b[^.?!]{0,25}\b(?:listed|shown|found)\b[^.?!]{0,10}\b(?:under|in)\b[^.?!]{0,10}\bother\b|\bwhat (?:is|are) (?:the )?other (?:patterns?|flags?)\b")


# Everyday questions about how to use the page, each with a fixed answer that is true for this page (the buttons are named as the page names them: web/index.html, web/js/results.js).
_LANG_NAMES = r"(?:spanish|polish|german|french|italian|portuguese|dutch|swedish|norwegian|danish|finnish|turkish|russian|ukrainian|arabic|chinese|japanese|korean|hindi|greek|hebrew|czech|hungarian|romanian|bulgarian|croatian|serbian|indonesian|vietnamese|thai|persian|urdu|bengali)"
_LANGUAGE = re.compile(rf"\b(?:languages?|multilingual|translat\w+|non-?english)\b|\b(?:english only|only english|just english|only in english|speak english|understand english)\b|"
                       rf"\b(?:in|into|with|for|speak|speaks|read|reads|understand|understands|support|supports|handle|handles)\s+(?:{_LANG_NAMES})\b|\b{_LANG_NAMES}\s+(?:chats?|messages?|version|speakers?|conversations?|texts?|files?|questions?)\b")
_PRINT = re.compile(r"\b(?:how|where|can|could|may|should|do|does|is there|way to|able to|want to|need to|let me|please|to)\b[^.?!]{0,30}\bprint(?:ing|out)?\b|\bprint (?:the |this |it |my |a |out|preview|button|page|version|view)|\bprinter\b|\bhard ?copy\b|\bpaper copy\b|"
                    r"\b(?:save|export|download|get|make|turn)\b[^.?!]{0,20}\bpdf\b|\bpdf\b[^.?!]{0,15}\b(?:report|results?)\b|\bexport to pdf\b|\bturn (?:this|it|the results?) into a pdf\b|\bprintable\b|\b(?:report|results?|findings?) as a file\b")
_SAVE = re.compile(r"\b(?:save|saving|export|exporting|download|downloading|back ?up|keep|store|storing)\b[^.?!]{0,25}\b(?:results?|report|analysis|findings|output|everything)\b|\bjson\b|\bhow (?:do|can) i (?:save|export|download)\b(?!\s+(?:a|an|my|our|the)?\s*(?:friendship|relationship|marriage|group|situation|day|life|money|time|him|her|them|someone|somebody|family))|"
                   r"\b(?:copy|copies|record)\b[^.?!]{0,15}\b(?:results?|report|findings)\b|\bget (?:it|this|the analysis|the results?|my results?) out\b|\btake the (?:results?|report|findings?) with me\b|\b(?:where|how)\b[^.?!]{0,20}\b(?:click|press|tap)\b[^.?!]{0,10}\bsave\b|\bsave button\b")
_SAVE_BROAD = re.compile(r"\bdownload (?:button|link)\b|\bdownload what\b|\b(?:i|we)\b[^.?!]{0,15}\b(?:keep|take|have|get)\b[^.?!]{0,10}\b(?:a )?copy of what\b")          # "the download button", "what I download": the page only in a question that asks (see _PAGE_ASK)
_RESTART = re.compile(r"\bstart a new (?:chat|analysis|run|one)\b|\bupload (?:another|a new|a different)\b|\bclear everything\b|"
                      r"\breset (?:everything|all|it|the page|the app|this|my choices|my settings)\b|\b(?:begin|start) (?:a )?(?:fresh|new) (?:analysis|chat|run|one)\b|\b(?:load|open|use|add|try) (?:a |another |a different |the next )(?:different )?(?:chat|file)\b|"
                      r"\bwipe everything\b|\banother conversation\b|\bwrong file\b|\b(?:way|how) to reset\b|\bupload something else\b|\bclear the page\b")
_RESTART_BROAD = re.compile(r"\bstart (?:over|again|from scratch|afresh|fresh|new)\b|\bbegin (?:again|anew|once more)\b|\bgo back to the (?:beginning|start)\b|\brestart\b|\breset\b(?! the (?:meter|level|sensitivity|filter))|\bnew chat\b|\banother chat\b|\bsecond chat\b|\bgo again\b|\bnew analysis\b")          # "a reset in a relationship", "a restart": the page only in a question that asks
_LOGIN = re.compile(r"\b(?:log ?in|login|sign ?in|sign ?up|password|username|registration|register an account)\b|\b(?:an|any|my|your|the|a)\s+(?:user |email |e-?mail )?(?:accounts?|profile)\b(?!\s+(?:of|about)\b)|\b(?:email|e-?mail) address\b|\bcreate a profile\b|\blog(?:ged|ging)? in\b|\bsign(?:ed|ing) (?:in|up)\b|\bsign-in\b|\bcredentials?\b|\bgive (?:my|you my) name\b|\bregister first\b|\bregister\b|\bknow who i am\b|\bsubscription\b")          # every word of it has another sense in a question about a chat (a password in a message, an account of a story): the topic needs a question that asks (see _PAGE_ASK)
_PHONE = re.compile(r"\b(?:iphone|ipad|android|samsung|pixel|smartphones?|tablets?)\b|\b(?:use|run|open|work|works|working|access|install|reach)\b[^.?!]{0,25}\b(?:phone|mobile)\b|\b(?:phone|mobile)\b[^.?!]{0,15}\b(?:app|version|work|works|ok|okay|possible|supported)\b|"
                    r"\bon (?:my|a|the) (?:phone|mobile)\b|\b(?:available|exists?|version)\b[^.?!]{0,15}\b(?:ios|phone|mobile)\b")
_THEME = re.compile(r"\bdark ?mode\b|\blight ?mode\b|\bdark theme\b|\blight theme\b|\bnight mode\b|\bdark colou?rs?\b|\bcolou?r scheme\b|\b(?:switch|change|toggle|turn)\b[^.?!]{0,12}\btheme\b|\b(?:turn|switch) (?:on|to)\b[^.?!]{0,10}\b(?:dark|light)\b|"
                    r"\b(?:change|different|other|pick|choose)\b[^.?!]{0,12}\bcolou?rs?\b|\b(?:make|turn|set|go|use)\b[^.?!]{0,15}\b(?:dark|light)\b|\b(?:dark|light|night) (?:version|look|view|page|screen|display|theme|mode|option)\b|\blights? off\b|\bdark\b[^.?!]{0,20}\b(?:white|bright)\b|\b(?:screen|page) is too (?:bright|white|dark)\b|\btoo bright\b|\bwhite background\b|\bcolou?rs? to dark\b|\beyes hurt\b")
_HELP = re.compile(r"\bhow to read this\b|\bhelp (?:page|button|menu|screen|section|file|guide|drawer|panel|window)\b|\b(?:open|find|see|show|where(?:'s| is| are)) (?:the |a )?(?:help|instructions?|manual|guide|tutorial|documentation)\b(?!\s+about\b)|"
                   r"\b(?:is|are) there (?:a |an |any )?(?:help|instructions?|manual|guide|tutorial|documentation|user guide)\b(?!\s+about\b)|\bwhere (?:do i|can i) (?:find|get|see) (?:a |the )?(?:help|guide|tutorial|manual)\b|"
                   r"\bhow (?:do|can|should) i (?:learn|know how) to (?:read|use|understand)\b|\bgetting started\b|\bwhere\b[^.?!]{0,25}\bexplanation\b|\bplace that explains\b|\bwalkthrough\b|\bexplanation of how (?:this|it) works\b")
_HELP_BROAD = re.compile(r"\b(?:user guide|manual|tutorial|documentation|instructions?|guide)\b(?!\s+(?:about|process|review|check|labell?ing|override|repl(?:y|ies)|way|work|step|steps)\b)")          # "a tutorial about gaslighting", "a manual process": not the help of the page
_RENAME = re.compile(r"\b(?:rename|re-?name)\b|\b(?:change|edit|fix|correct|set|update|swap)\b[^.?!]{0,20}\b(?:names?|nicknames?|spelling of a name)\b|\b(?:merge|combine|join)\b[^.?!]{0,20}\b(?:people|persons|names|speakers|users)\b|\bwho is who\b|\bwrong names?\b|\bspelled wrong\b|\bmisspell\w*\b|\bwrong spelling\b|\b(?:other|different|new) names\b|\blabel (?:who|the people)\b|\bhow a person is called\b|\bspeaker labels?\b|\bappears twice\b|\bjoin them\b")
_TICK = re.compile(r"\btick(?:s|ed|ing)?\b|\bcheck ?box(?:es)?\b|\btick box\b|\bthe box\b[^.?!]{0,20}\b(?:claude|anthropic|ai|cloud|send)\b|\bconsent\b[^.?!]{0,20}\b(?:box|cloud|ai|send|anthropic|claude)\b|\bcheck the box\b|\bconsent box\b")
_STOP = re.compile(r"\b(?:stop|cancel|abort|interrupt|halt|pause)\s+(?:(?:the|my|this|that|a|an|current|whole|entire|ongoing|running)\s+){0,3}(?:run|analysis|ai|reading|check|chat|process|job|it|this|that)\b|\b(?:cancel|stop) button\b|\bstarted it by mistake\b|"
                   r"\b(?:end|finish)\b[^.?!]{0,12}\b(?:run|analysis|reading)\b[^.?!]{0,10}\bearly\b|\bquit the (?:analysis|run|reading)\b|\bway to interrupt\b")
_STOP_BROAD = re.compile(r"\bhow (?:do|can|could) i (?:stop|cancel|abort)\b(?=\s*[?.!]*\s*$|\s+(?:it|this|that|everything)\b)|\bwant it to stop\b(?!\s+\w+ing\b)|\bto stop now\b|\bmake it stop\b(?!\s+\w+ing\b)")          # "how do I stop my partner", "stop flagging jokes": not the run


# The broad words of the everyday-page topics (account, profile, manual, tutorial, reset, stop, download, email address ...) have other senses in a question about a chat or the people in it: "an account of the story",
# "a manual process", "a reset in a relationship", "stop flagging jokes", "a profile of the people". They mean the PAGE only in a question that asks HOW to do something with the page, WHERE something is, or WHETHER the
# page has or needs it, or says the person WANTS to; a question of three words or fewer ("Need a login?") counts too.
_PAGE_ASK = re.compile(
    r"\bhow (?:do|can|could|should|would) (?:i|we)\b|\bhow to\b|\bwhere(?:'s| is| are| do| can| could| would| will)\b|\b(?:is|are) there\b|\bis it (?:possible|easy|hard)\b|\b(?:can|could|may|should|must|shall|will|would|do|does|did) (?:i|we)\b|\b(?:am|are) (?:i|we)\b|"
    r"\b(?:i|we) (?:want|need|would like|wish)\b|\bi(?:'d| would) like\b|^(?:what(?:'s| is) (?:the|my|your) (?:password|username|login)\b|need\b|want\b|help me\b|tell me how\b)|\bshow me\b|"
    r"^(?:will|does|do|did|is|are|can|could) (?:it|this|that|the app|the tool|the page|the site|the program|felixa|ptb|you)\b[^.?!]{0,12}\b(?:need|needs|require|requires|ask|asks|have|has|offer|offers|come with|support|supports|let|lets|allow|allows|work|works|run|runs|open|opens|know|knows)\b|"
    r"\b(?:is|are)\b[^.?!]{0,20}\b(?:needed|required|necessary|available|offered)\b")


# ... and it is about the page, not about the people and the messages of a chat: a third person ("my partner", "she", "someone"), the content of messages ("messages that mention", "message 4", "a link in a chat"),
# or what people do in a chat (sends, keeps asking, a scam, a boundary, a pattern) means that the broad word is part of the story.
_CHAT_STORY = re.compile(
    r"\b(?:he|she|they|him|her|them|his|hers|their|someone|somebody|anyone|anybody|this person|that person|people|a person|the other (?:person|side)|my (?:boss|partner|friend|friends|ex|wife|husband|mum|mom|dad|sister|brother|colleague|manager|team|girlfriend|boyfriend))\b|"
    r"\bmessages?\b[^.?!]{0,20}\b(?:mention\w*|contain\w*|ask|asks|asked|asking|say|says|said|saying|with|where|that|about)\b|\bmessage #?\d+\b|\bwho (?:asked|asks|sent|said|says|wrote)\b|"
    r"\b(?:link|scam|scams|trick|boundary|flagged|flagging|(?:sent|sends) (?:me|him|her|them|us)|keeps? (?:asking|sending|saying)|on purpose|pushing)\b")


_STORY_SIGNS = re.compile(_CHAT_STORY.pattern + r"|[\"\u201c\u201d\u2018\u2019]|\bwhat (?:does|did|do) (?:the|this|that) (?:chat|message|conversation|thread|sentence)\b|\bthe (?:sentence|phrase)\b|\b(?:my|our) (?:mother-in-law|father-in-law|stepfather|stepmother|parents?|family|cousin|neighbou?r|roommate|flatmate|landlord|teacher|dad|mum|mom)\b|\b(?:insults?|calls? me|told me|asked me|made me|makes me|tells me|ask me|forces? me|wants? me|writes? to me)\b", re.I)


def _asks_page(low: str) -> bool:
    """True when the question asks about the page (see above) and is not a story about people and messages."""
    return (len(low.split()) <= 3 or bool(_PAGE_ASK.search(low))) and not _CHAT_STORY.search(low)


def asks_about_scope(message: str) -> bool:
    """True for a question about what Felixa covers ("Is manipulation covered?", "Is it able to detect manipulation?") that does not ask about a person. It is not a question that judges someone."""
    low = norm(message)
    return bool(_COVER.search(low)) and not _PERSON_REF.search(low)


def _is_coverage(low: str) -> bool:
    if not _COVER.search(low): return False
    if _COVER_MY_CHAT.search(low) and not _COVER_ONLY_NOUN.search(low): return False          # "Can it detect manipulation in my chat?" asks about the results
    return True


# ---- the pattern library by name ------------------------------------------------------------------------------------------------------------------------------------------------------

_ALIASES = {
    "pressure_loop": ["pressure loop"], "asking_after_stepback": ["asking after a step back", "asking on after a step back", "asking on"],
    "pursue_withdraw": ["pursue and withdraw", "pursue withdraw", "pursuer distancer", "chase and withdraw"], "push_pull": ["push and pull", "push pull", "pushpull", "push pull cycle", "pull and push", "pull push", "push or pull"],
    "guilt_cycle": ["guilt trip", "guilt tripping", "guilt trips"], "love_bombing": ["love bombing", "lovebombing", "love bomb", "love bombed", "intensity surge"],
    "intermittent_reward": ["intermittent reward", "intermittent reinforcement"], "future_faking": ["future faking", "empty promises"],
    "moving_goalposts": ["moving the goalposts", "moving goalposts", "shifting the goalposts", "move the goalposts", "goalposts"], "side_channel": ["side channel", "secrecy"],
    "insinuation": ["insinuation", "insinuating", "insinuations"], "boundary_testing": ["boundary testing", "testing boundaries", "testing my boundaries"],
    "hot_cold": ["hot and cold", "hot cold", "mixed signal"], "deflect_clarity": ["dodging a request for clarity", "deflecting", "dodging"], "bargaining": ["bargaining", "incentives"],
    "charm_then_ask": ["charm then ask", "charm and ask"], "blame_shifting": ["blame shifting", "shifting blame", "shifting the blame", "blame shift", "turn it back", "turning the blame back"],
    "silence_pressure": ["silent treatment", "the silent treatment", "stonewalling", "pressure by silence"], "isolation_nudging": ["isolation nudging", "nudging away"],
    "reframe_no": ["reframing a no", "reframe a no", "no as a test"], "apology_repeat": ["sorry then again", "apology repeat"], "probing": ["probing", "questions about money", "money questions"],
    # the 12 patterns added on 2026-11-26 (new, not validated on real chats)
    "tit_for_tat": ["tit for tat", "hitting back", "hit back", "negative reciprocity"], "criticism_cascade": ["criticism defence contempt", "criticism cascade"], "failed_repair": ["failed repair", "repair attempt", "calm down attempt"],
    "pile_on": ["pile on", "piling on", "pile on one person", "dogpile", "dog pile"], "scapegoating": ["scapegoating", "scapegoat", "blame on one member"], "ignored_in_group": ["ignored in a group", "ignored in the group"],
    "help_unanswered": ["unanswered help", "help unanswered", "no answer to a request for help"], "dissent_shut_down": ["dissent shut down", "shutting down a doubt", "silenced doubt"], "mood_spread": ["mood spread", "emotional contagion", "tone spreads"],
    "us_vs_them": ["us vs them", "us versus them", "us against them", "us and them"], "ultimatum_ladder": ["ultimatum ladder", "ultimatum", "ultimatums"], "tilt_spiral": ["tilt spiral", "game tilt"],
    # the second batch, 2026-11-26 (Toxic-level, new, not validated)
    "insult_after_missed_promise": ["insult after a missed promise", "insults after a missed promise", "insult after a late promise"], "contempt_after_question": ["contempt after a question", "contempt after a direct question"],
    "conditional_threat": ["conditional threat", "if then threat", "a threat to get an answer"], "pressure_to_hostility": ["pressure to hostility", "pressure that turns hostile"],
    "debt_then_attack": ["debt then attack", "debt and attack", "a favour held up as a debt"],
}


def _plain(text: str) -> str:
    """Hyphens, slashes, commas and quotes become spaces, so "Push-pull?" and "push / pull" read like "push pull"."""
    return re.sub(r"\s+", " ", re.sub(r"[-_/,;:!?\"'“”()]+", " ", norm(text))).strip()


def _library_names() -> list[tuple[str, str]]:
    """(phrase, pattern key), longest phrase first: the plain name of each library pattern, its key and a few common names."""
    out: dict[str, str] = {}
    for p in patterns.LIBRARY:
        for phrase in [p["name"], p["key"].replace("_", " "), *_ALIASES.get(p["key"], [])]: out.setdefault(_plain(phrase), p["key"])
    return sorted(out.items(), key=lambda kv: -len(kv[0]))


_NAMES = _library_names()


def library_pattern(message: str) -> Mapping | None:
    """The library pattern the question names ("what is push-pull?", "love bombing"), or None. Whole words only; the longest name wins."""
    t = " " + _plain(message) + " "
    for phrase, key in _NAMES:
        if " " + phrase + " " in t or " " + phrase + "s " in t: return patterns.BY_KEY[key]
    return None


# ---- the order and the matching ---------------------------------------------------------------------------------------------------------------------------------------------------------

TOPIC_ORDER = ("thanks", "unread", "contact", "delete", "retention", "pictures", "privacy", "evidence", "safe", "bands", "capacity", "no_flags", "other", "print", "save", "restart", "login", "phone", "theme", "help", "rename", "tick", "stop",
               "language", "terms", "pattern", "cannot", "coverage", "about")          # the order topic_of looks in ("safe" has a second, weaker look after "no_flags")


# Questions about WHICH patterns the library names, and whether Felixa can see one of them (wave 5, R3C-CHAT-2): a fixed answer from the library, not the privacy text, "no results yet" or a pattern of this run.
_CAN_VERB = r"(?:name|know|find|detect|spot|see|look(?:s)? for|cover|recogni[sz]e|have|catch|check|handle|list|show|identify|notice|pick up|flag|read)"
_PATTERN_LIST = re.compile(
    rf"\b(?:what|which)\s+(?:(?:kinds?|sorts?|types?)\s+of\s+)?(?:named\s+)?patterns?\s+(?:can|could|does|do|will|would)\s+(?:you|felixa|it|the app|the tool|ptb)\b[^.?!]{{0,15}}\b{_CAN_VERB}\b|"
    r"\b(?:what|which)\s+(?:named\s+)?patterns?\s+(?:are there|exist|are named|are known|are in the library|are listed)\b|\bhow many (?:named )?patterns?\b(?![^.?!]{0,25}\b(?:in|did|were|was|found|flagged|show)\b)|"
    r"\b(?:list|name|show me|tell me|give me)\s+(?:all\s+|the\s+|every\s+|your\s+)?(?:named\s+)?patterns?\b(?![^.?!]{0,30}\b(?:in|of|from|found|about|for)\b[^.?!]{0,10}\b(?:my|this|the|our)\b|[^.?!]{0,15}\b(?:found|flagged)\b)|\bpatterns?\s+(?:do|does|can)\s+(?:you|felixa|it)\s+(?:know|name|find|detect|cover)\b")
_PATTERN_CAP = re.compile(rf"\b(?:can|could|does|do|will|would|is|are)\b[^.?!]{{0,25}}\b{_CAN_VERB}\b")
_MY_RESULT = re.compile(r"\b(?:my|this|our|the)\s+(?:chat|results?|run|file|upload|conversation|analysis)\b|\bin\s+(?:my|this|our)\b|\bwas (?:it|there)\b|\bdid (?:it|you|felixa)\b")


def asks_pattern_list(message: str) -> bool:
    """True for "What patterns can you name?", "Which patterns does Felixa know?", "How many patterns are there?": a question about the library, not about a run."""
    return bool(_PATTERN_LIST.search(norm(message)))


def asks_pattern_ability(message: str) -> bool:
    """True for "Can Felixa see push and pull in a chat?" (a named library pattern and a verb of ability, no word of the person's own chat or results)."""
    low = norm(message)
    return library_pattern(message) is not None and bool(_PATTERN_CAP.search(low)) and not _MY_RESULT.search(low)


def topic_of(message: str) -> str | None:
    """The topic of a question about Felixa itself (one of TOPIC_ORDER), or None. The first that fits wins: "Is it safe when there are no flags?" is a question about safety; "What does no flags mean?" is about no flags;
    "Does it cover push-pull?" is about a named pattern; "Is this legal evidence?" is about proof. A question in Polish or Spanish about safety or proof has the same topic as the English one."""
    low = norm(message)
    if not low: return None
    if _THANKS.match(low): return "thanks"
    if _UNREAD.search(low): return "unread"
    if _CONTACT.search(low): return "contact"                                                                  # before the proof topic: "Does Felixa call the police?" is not "Can I give this to the police?"
    if _PICTURE_KEPT.search(low.replace("big picture", "overview")) or _PICTURE_WORDS_ONLY.search(low): return "pictures"          # what happens to a picture, or whether faces and emoji are read: before "delete", "retention" and "privacy" (G-14)
    if _DELETE.search(low): return "delete"
    if _RETENTION.search(low): return "retention"
    if _PICTURES.search(low.replace("big picture", "overview")): return "pictures"
    if _LANG_FIRST.search(low): return "language"                                                              # "Will it read a German chat?" holds "read" and "chat" (the privacy words) and asks about languages
    if _PATTERN_LIST.search(low) or asks_pattern_ability(message): return "pattern"
    if _PRIVACY.search(low.replace("big picture", "overview")): return "privacy"
    if _EVIDENCE.search(low) or chat_lang.evidence_words(message): return "evidence"
    if _SAFE.search(low) or chat_lang.safe_words(message): return "safe"
    if _BANDS.search(low): return "bands"
    if _CAPACITY.search(low): return "capacity"
    if _NOFLAGS.search(low): return "no_flags"
    if _SAFE_WEAK.search(low): return "safe"
    if _OTHER.search(low): return "other"
    ask = _asks_page(low)
    plain = len(low.split()) <= 3 or (bool(_PAGE_ASK.search(low)) and not re.match(r"\s*(?:he|she|they)\b", low)) or not _STORY_SIGNS.search(low)          # wave 5 (CH2-07): the page words that are not "broad" still need a question about the PAGE when the text is a story about people ("He made me change my name in the group. Is that control?")
    if plain and _PRINT.search(low): return "print"
    if plain and _SAVE.search(low) or (ask and _SAVE_BROAD.search(low)): return "save"
    if plain and _RESTART.search(low) or (ask and _RESTART_BROAD.search(low)): return "restart"
    if ask and _LOGIN.search(low) and not re.search(r"\blog\b[^.?!]{0,12}\b(?:feelings?|thoughts?|emotions?|mood|diary|journal|hours?)\b", low): return "login"
    if ask and _PHONE.search(low): return "phone"
    if plain and _THEME.search(low): return "theme"
    if _HELP.search(low) or (ask and _HELP_BROAD.search(low)): return "help"
    if plain and _RENAME.search(low): return "rename"
    if plain and _TICK.search(low): return "tick"
    if _STOP.search(low) or (ask and _STOP_BROAD.search(low)): return "stop"
    if plain and _LANGUAGE.search(low): return "language"
    if _TERMS.search(low): return "terms"
    if library_pattern(message) is not None: return "pattern"
    if _CANNOT.search(low) and not _is_coverage(low): return "cannot"
    if _is_coverage(low): return "coverage"
    if _ABOUT.search(low): return "about"
    return None


# ---- the answers ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

COVERAGE = ("Felixa looks at 12 questions about how messages answer each other, such as pressure after a no, guilt, leaving someone out and hiding responsibility.\n" +
            bullets(["Ask \"Which question should I ask?\" to see all 12.", "Not covered: who is right, what a person thinks or wants, advice, or anything outside the chat.",
                     "It is made for English. It can miss patterns and flag harmless messages. Nothing is proven."]))
CANNOT = ("There are limits. Felixa cannot:\n" +
          bullets(["read minds or intent. It describes what messages do.", "decide who is right, or give a label, score or diagnosis to a person.",
                   "prove anything. It can miss patterns and flag harmless messages.", "judge threats or self-harm words. A person needs to look at those."]))
ABOUT = ("Pre-Toxic Behaviour (PTB) reads a written chat and points to patterns in the messages that often come before conflict, like asking again after a no, guilt or holding back.\n" +
         bullets(["It describes messages, never people.", "Nothing is proven. A flag is a question to look at.", "I can help you choose your settings and explain your results."]))
TERMS = bullets(["A flag is wording in the messages that Felixa knows, like guilt after a no. It has a strength and a how-sure score.",
                 "A pattern is a way messages answer each other, like ask, no, ask again. It is new and not proven.",
                 "A hint is a weaker sign from the AI second look. It never changes a level.",
                 "All three are about messages, not people. Nothing is proven."])
def _span(seconds: float) -> str:
    """60 * 60 seconds as "60 minutes", 6 * 60 * 60 seconds as "6 hours": the numbers of config.py, in the words of the page."""
    m = int(round(seconds / 60))
    return f"{m} minutes" if m < 120 else f"{round(m / 60)} hours"


MASK_NOTE = "Felixa hides the emails, phone numbers and links it can see. It can miss one."          # (not "are hidden first": the masker hides what it can see, audit 3 and 4)


def privacy_text() -> str:
    return bullets([f"Your chat stays in memory on this computer, never on disk. Nothing is stored except your reviews, teaching files and saved setup. It is forgotten {_span(config.EXPIRY_SECONDS)} after a run ends.",
                    "Word rules and Ollama run on this computer. No text leaves it.",
                    "Claude, Anthropic and OpenAI get text only after you tick the box. " + MASK_NOTE,
                    "Pictures are never kept."])


def delete_text() -> str:
    return ("Press Delete my upload, at the top of the page. Your chat and results are deleted at once.\n" +
            bullets(["Reloading or closing the page does the same.", f"If you do nothing, PTB forgets them {_span(config.EXPIRY_SECONDS)} after the run ends.",
                     "Reviews you chose to keep stay on this computer, and so do teaching files you made. You can delete them in Review and teaching."]))


def retention_text() -> str:
    return ("Your chat stays in memory on this computer, never on disk.\n" +
            bullets([f"It is kept {_span(config.EXPIRY_SECONDS)} after you add it. A finished result is kept {_span(config.EXPIRY_SECONDS)} after the run ends. A run that is still going is kept up to {_span(config.RUNNING_MAX_SECONDS)}.",
                     "Delete my upload removes it at once. So does reloading or closing the page.", "Reviews you chose to keep and teaching files you made are separate. They stay on this computer."]))


def pictures_text() -> str:
    return ("Yes, if this computer can. On the Upload step, add pictures of a chat or a PDF made of pictures. Felixa reads the words on this computer.\n" +
            bullets(["You check the text before anything is analysed.", "The pictures are not kept, and none is sent anywhere.", "Emoji and stickers are not read. Faces and scenes are not looked at."]))


PICTURES_KEPT = ("No. The pictures are not kept and none is sent anywhere.\n" +
                 bullets(["Felixa reads the words in a picture on this computer, then drops the picture. There is nothing to delete.", "You check the words before anything is analysed.",
                          "The words are a chat like any other. They go only where a chat goes."]))
PICTURES_WORDS_ONLY = ("No. Felixa reads only the words in a picture.\n" +
                       bullets(["Faces, scenes, emoji and stickers are not read or looked at.", "The pictures are not kept, and none is sent anywhere.", "You check the text before anything is analysed."]))


def pictures_answer(message: str) -> str:
    """The answer to a question about pictures: whether Felixa reads them (the default), what happens to them ("No. The pictures are not kept and none is sent anywhere."), or whether faces, scenes and emoji are read ("No.
    Felixa reads only the words in a picture."). The first word "No." is for a question that can be answered with no; "Are my pictures private?" and "What happens to my screenshots?" get the same sentence without it."""
    low = norm(message).replace("big picture", "overview")
    if _PICTURE_WORDS_ONLY.search(low): text = PICTURES_WORDS_ONLY
    elif _PICTURE_KEPT.search(low): text = PICTURES_KEPT
    else: return pictures_text()
    if not _YES_NO.match(low) or _PICTURE_SAFE.search(low): text = text.removeprefix("No. ")
    return text


EVIDENCE = ("Nothing here is proven. Felixa describes messages. It is not proof, and it is not legal advice.\n" +
            bullets(["A flag is a question to look at, not a fact.", "It can miss patterns and flag harmless messages.", "For a legal question, talk to a lawyer."]))
BANDS = ("\u201cVery likely\u201d is the word for a score above 85 out of 100. \u201cLikely\u201d is 60 to 85. \u201cPossible\u201d is below 60. A score of 95% means the wording fits the pattern very well. It does not mean it is 95% true.\n" +
         bullets(["The scores describe messages, not people.", "It is separate from strength, which says how strong the pattern is."]))
OTHER = ("Flags that are less usual for the context you chose, or outside the questions you picked, are listed apart on the results page. They are still found.\n" +
         bullets(["Nothing here is proven. A flag is a question to look at, not a fact."]))


def capacity_text() -> str:
    mb = limits.explicit_mb()              # a size limit exists only when it was set on purpose (PTB_MAX_UPLOAD_MB); otherwise the memory of this computer is the only one
    size = f"A file can be up to {mb:g} MB." if mb is not None else "There is no fixed limit on the size of a file. Only the memory of this computer decides."
    return (f"The word rules read up to {config.MAX_MESSAGES:,} messages. The AI reads every message that has something to read, up to {config.MAX_AI_MESSAGES:,} in one run.\n" +
            bullets([size, f"Above {config.MAX_AI_MESSAGES:,} messages, choose the latest {config.MAX_AI_MESSAGES:,} so the AI reads all of them.", "For a quick test, use a small number."]))


PRINT = ("Press Print report, the printer icon at the top of the page, on the Results page. Your browser's print window opens.\n" +
         bullets(["The paper says when it was printed.", "The evidence lists open on the paper.", "To keep a file instead, press Save results (JSON)."]))
SAVE = ("Press Save results (JSON), the download icon at the top of the page, on the Results page. It asks for a file name. The name starts with the name of your chat, and you can type any other name. If you leave it empty, the file is called ptb-results.json.\n" +
        bullets(["The file has short pieces of your chat, so keep it private.", "PTB does not keep your results. Leaving or reloading the page deletes the run, so save first."]))
RESTART = ("Press Start over at the top of the page. If there is an upload or a result, it asks you to confirm.\n" +
           bullets(["Your choices, the upload and any results are forgotten.", "Reviews you chose to keep and teaching files you made stay on this computer.", "To keep your results first, press Save results (JSON)."]))
LOGIN = ("No. PTB has no login and no account. It runs on this computer.\n" +
         bullets(["The Claude engine uses the Claude command and the login you already have on this computer.", "If Claude says it is not signed in, open a terminal, type claude and sign in."]))
PHONE = ("As it is set up, PTB opens at an address that only this computer can use. A phone cannot open it.\n" +
         bullets(["The page does fit a small window.", "Its owner can open it from a phone with an access code and a private web address."]))
THEME = ("Press Theme at the top of the page. It switches between light and dark.\n" +
         bullets(["It starts with your computer's setting.", "Your choice is remembered in this browser only."]))
HELP = ("Press About (How to read this), the round i at the bottom left of the page.\n" +
        bullets(["It explains flags, the strength scale and how sure we are.", "It also explains the meter, messages that need a person, and your privacy."]))
RENAME = ("No. PTB takes the names from your file, and you cannot rename people on the page.\n" +
          bullets(["To change a name, change it in the file and add the file again.", "For pictures of a chat, you type who is on the left and who is on the right."]))
TICK = ("The tick lets PTB send text to Anthropic or OpenAI. You need it only for Claude, the Anthropic API and the OpenAI API.\n" +
        bullets(["Word rules and Ollama run on this computer. They need no tick.", MASK_NOTE]))
STOP = ("While PTB reads, press Cancel and go back.\n" +
        bullets(["When quick results are on screen and the AI is still reading, press Stop and keep these results."]))
LANGUAGE = ("I answer in English only. Please ask me in English.\n" +
            bullets(["The word rules read English only. A chat in another language can show nothing, and that does not mean it is fine.",
                     "Felixa sets aside messages that use clear words about threats or self-harm. It works best in English, Polish and Spanish, and it can miss some.", "An AI engine gets the messages as they are. How well it reads other languages was not checked."]))

LANGUAGE_ASKED = ("The word rules read English only, and I answer in English only.\n" +
                  bullets(["A chat in another language can show nothing, and that does not mean it is fine.",
                           "Felixa sets aside messages that use clear words about threats or self-harm. It works best in English, Polish and Spanish, and it can miss some.", "An AI engine gets the messages as they are. How well it reads other languages was not checked."]))
CONTACT = ("No. Felixa does not call the police or contact anyone.\n" +
           bullets(["It only shows you what it finds, on this computer.", "Text goes to Anthropic only if you tick the box for Claude or the Anthropic API.", SAFETY]))
_LANG_FIRST = re.compile(rf"\b(?:will|would|does|do|can|could)\s+(?:it|this|felixa|the app|the tool|ptb|you)\s+(?:also\s+)?(?:read|understand|analy[sz]e|handle|support)\b[^.?!]{{0,25}}\b{_LANG_NAMES}\b")
_LANG_OTHER = re.compile(rf"\b{_LANG_NAMES}\b")
_LANG_TALK = re.compile(r"\b(?:ask|asks|asking|write|writing|type|typing|talk|talking|speak|speaks|chat|chatting|say|answer|answers|reply|replies|respond|question|questions)\b")          # about the language of the chat with Felixa itself
_LANG_WORKS = re.compile(r"\b(?:will|would|does|do|can|could)\s+(?:it|this|felixa|the app|the tool)?\s*(?:work|read|understand|analy[sz]e|handle|support)\b")


def language_answer(message: str) -> str:
    """The answer to a question about languages. A question about the language of the chat with Felixa itself ("Can I ask in Spanish?", "Does Felixa speak German?") or a question in another language gets "I answer in English
    only. Please ask me in English." A question in English about what Felixa reads ("Which languages does it support?", "Does it work in Spanish?") is answered at once: the word rules read English only, and a chat in
    another language is "Not well." (audit 4, G-20: it used to be told to ask in English although it had)."""
    low = norm(message)
    if chat_lang.not_english(message) or (_LANG_TALK.search(low) and not re.search(r"\b(?:chat|conversation|messages?|files?|upload|analy[sz]e|analysis|texts?)\b", low)): return LANGUAGE
    named = bool(_LANG_OTHER.search(low)) and (_YES_NO.match(low) is not None or bool(_LANG_WORKS.search(low)))
    return ("Not well. " if named else "") + LANGUAGE_ASKED

PRIVACY = privacy_text()
THANKS = "You are welcome. Ask me about your settings or your results any time."

IDEAS = {"evidence": ["What can Felixa not do?", "What does no flags mean?", "What should I look at first?"], "delete": ["How long is my chat kept?", "Where does my text go?", "Help me choose my settings"],
         "retention": ["How do I delete my data?", "Where does my text go?", "Help me choose my settings"], "pictures": ["Where does my text go?", "Help me choose my settings", "Which question should I ask?"],
         "bands": ["What does strength mean?", "How sure are you?", "What should I look at first?"], "capacity": ["How many messages should I use?", "Help me choose my settings", "What is the difference between Screening and In-depth?"],
         "other": ["What should I look at first?", "Explain my results", "What does strength mean?"],
         "coverage": ["Which question should I ask?", "What can Felixa not do?", "What does no flags mean?"], "cannot": ["What does no flags mean?", "Which question should I ask?", "What is a flag?"],
         "safe": ["What does no flags mean?", "What can Felixa not do?", "What should I look at first?"], "no_flags": ["Which level should I use?", "What can Felixa not do?", "What should I look at first?"],
         "unread": ["What can Felixa not do?", "Explain my results", "What should I look at first?"], "about": ["Help me choose my settings", "Which question should I ask?", "What can Felixa not do?"],
         "terms": ["What does strength mean?", "What can Felixa not do?", "What should I look at first?"], "privacy": ["Help me choose my settings", "What can Felixa not do?", "Which question should I ask?"],
         "pattern": ["Which question should I ask?", "What can Felixa not do?", "What does no flags mean?"], "thanks": ["Help me choose my settings", "Which question should I ask?", "What can Felixa not do?"],
         "print": ["How do I save my results?", "How do I delete my data?", "What should I look at first?"], "save": ["How do I print the report?", "How long is my chat kept?", "What should I look at first?"],
         "restart": ["How do I delete my data?", "Help me choose my settings", "Which question should I ask?"], "login": ["Where does my text go?", "Help me choose my settings", "Which question should I ask?"],
         "phone": ["Where does my text go?", "Help me choose my settings", "Can it read pictures?"], "theme": ["How do I print the report?", "Help me choose my settings", "What should I look at first?"],
         "help": ["What can Felixa not do?", "What does strength mean?", "Which level should I use?"], "rename": ["Can it read pictures?", "Help me choose my settings", "Which question should I ask?"],
         "tick": ["Where does my text go?", "Help me choose my settings", "What can Felixa not do?"], "stop": ["Help me choose my settings", "How many messages should I use?", "What is the difference between Screening and In-depth?"],
         "language": ["What can Felixa not do?", "Help me choose my settings", "Which question should I ask?"], "contact": ["Where does my text go?", "What can Felixa not do?", "Help me choose my settings"]}


def main_flags(result: Mapping | None) -> list[Mapping]:
    return [f for f in (result or {}).get("flags", []) if f.get("in_context", True) and f.get("in_focus", True)]


def _level_title(result: Mapping) -> str:
    return ((result.get("summary") or {}).get("sensitivity") or {}).get("title") or "your level"


def more_above(result: Mapping) -> bool:
    """True when the meter shows more at a higher level than it does now."""
    rows = result.get("level_counts") or []; now = ((result.get("summary") or {}).get("sensitivity") or {}).get("level")
    if not rows or not isinstance(now, int): return False
    cur = next((r["total"] for r in rows if r.get("level") == now), None)
    return cur is not None and any(r["total"] > cur for r in rows)


def safe_answer(result: Mapping | None) -> str:
    """"Is it safe?": Felixa never says yes. It says it cannot, and that no flags does not mean all is well."""
    if result is not None and (result.get("focus") or {}).get("none"):                                                      # no category was picked: there is no level and nothing was shown or not shown
        return "Felixa cannot say if a chat is safe or healthy. " + NO_CATEGORY_REPLY + "\n" + bullets(["Nothing here is proven.", SAFETY])
    if result is not None and not main_flags(result):
        head = f"Felixa cannot say if a chat is safe or healthy. Nothing was shown at {_level_title(result)}. {NOT_ALL_WELL}"
        return head + "\n" + bullets(["It can miss patterns that are not said directly.", "Nothing here is proven.", SAFETY])
    if result is not None:
        n = len(main_flags(result))
        head = f"Felixa cannot say if a chat is safe or healthy. It found {_plural(n, 'flag')} to look at, and each one is a question, not a fact."
        return head + "\n" + bullets(["A chat with no flags does not mean all is well either.", "Nothing here is proven.", SAFETY])
    return ("Felixa cannot say if a chat is safe or healthy, with flags or without. No flags does not mean all is well.\n" +
            bullets(["It describes what messages do. Nothing here is proven.", SAFETY]))


def no_flags_answer(result: Mapping | None) -> str:
    """What "no flags" means. After a run with nothing to show it says so for that run; the meaning is always the same: not detected, and that does not mean all is well."""
    if result is not None and (result.get("focus") or {}).get("none"):                                                       # no category was picked: nothing was looked for, so there is nothing to call "not detected"
        return NO_CATEGORY_REPLY
    if result is not None and not main_flags(result):
        s = result.get("summary") or {}; n = s.get("messages_in_scope")
        head = (f"I looked at {n:,} messages. " if isinstance(n, int) else "") + f"Nothing was shown at {_level_title(result)}. {NOT_ALL_WELL}"
        lines = ["Felixa can miss patterns that are not said directly.", "Short or unclear messages are not judged."]
        if more_above(result): lines.append("Move the meter up to Level 3 or 4 to see weaker signs.")
        return head + "\n" + bullets(lines)
    return (f"No flags means \u201cnot detected\u201d at your level. {NOT_ALL_WELL}\n" +
            bullets(["Felixa can miss patterns that are not said directly.", "Short or unclear messages are not judged.", "Move the meter up to see weaker signs."]))


def unread_answer(result: Mapping | None) -> str:
    """The messages Felixa set aside: words that need a person (never shown, never sent), and lines that were too short or were not messages. (The app never says "not read" about the first kind: R3B-DANGER-07.)"""
    s = (result or {}).get("summary") or {}
    if result is None:
        return ("Felixa sets aside messages that use clear words about threats or self-harm. It works best in English, Polish and Spanish, and it can miss some. It counts the ones it sets aside and never shows them or sends them to an AI.\n" +
                bullets(["Media and system lines are dropped before reading.", "Messages that are too short or unclear are not judged. That does not mean they are fine.", SAFETY]))
    hand = int(s.get("messages_handoff") or 0); short = int(s.get("not_assessable") or 0); dropped = int(s.get("ignored_lines") or 0)
    if hand: head = f"Felixa set aside {_plural(hand, 'message')}. {'Its' if hand == 1 else 'Their'} words need a person to look. {'It is' if hand == 1 else 'They are'} not analysed and not shown."
    else: head = "No message was set aside for danger words."
    lines = []
    if short: lines.append(f"{_plural(short, 'more message')} {'was' if short == 1 else 'were'} too short or unclear to judge. That does not mean {'it is' if short == 1 else 'they are'} fine.")
    if dropped: lines.append(f"{_plural(dropped, 'media or system line')} {'was' if dropped == 1 else 'were'} dropped before reading.")
    if hand: lines.append(SAFETY)
    return head + ("\n" + bullets(lines) if lines else "")


def coverage_answer(message: str, result: Mapping | None) -> str:
    """"Does it cover manipulation?" and the like: what is covered, what is not, and that nothing is proven. A question that names one of the 12 gets that one."""
    low = norm(message)
    if _MANIP.search(low):
        c = next(o for o in categories.options() if o["key"] == "manipulation")
        return (f"Partly. Felixa has a question for it, {c['name']}. It looks at {and_list(c['looks_for'])}.\n" +
                bullets(["It describes what messages do. It does not decide who is manipulating anyone.", "It cannot read intent.", "Nothing is proven. A flag is a question to look at, not a fact."]))
    top = categories.route_keywords(re.sub(rf"\b{_COVER_VERB}\b|\b(?:covered|cover|covers|scope)\b", " ", low))          # "cover" and "hide" are words of the 12 questions too: the question is about the rest of the words
    if top:
        cid = top[0]; n = categories.assessable(cid)["active"]; name = categories.category_name(cid); looks = next(o["looks_for"] for o in categories.options() if o["id"] == cid)
        return (f"Yes, in part. {name} is one of the 12 questions. Felixa checks {_plural(n, 'pattern')} for it: {and_list(looks)}.\n" +
                bullets(["It describes what messages do. It does not decide who is to blame.", "It can miss things. Nothing is proven."]))
    return COVERAGE


def _first_sentence(text: str) -> str:
    return re.split(r"(?<=[.!?])\s+", text.strip())[0]


def pattern_lines(name: str, definition: str, steps: str, function: str, other: str, check: str, budget: int = MAX_WORDS, personal: bool = False, counter_n: int | None = None) -> str:
    """A pattern in three or four short bullet lines within `budget` words: what it is, how it goes (`personal`: the steps in this chat with their message numbers), what it does, and one other explanation. It starts with
    the least and adds, while there is room: the message that points the other way, the whole of what it does, one thing to check and (for a pattern of the result) the definition. It always ends with "not proven"."""
    def build(ctr=False, full=False, chk=False, defn=False) -> str:
        lines = [f"{name}, in your chat: {steps}."] if personal and not defn else ([f"{name}: {definition}", f"In your chat: {steps}."] if personal else [f"{name}: {definition}", f"How it goes: {steps}."])
        lines.append("What it does: " + (function if full else _first_sentence(function)))
        end = f"Other explanation: {other}" + (f" To check: {check}" if chk else "") + (f" Some messages point the other way, such as message {counter_n}." if ctr else "")
        return bullets(lines + [end + " Patterns are new and not proven."])
    on: dict[str, bool] = {}
    for k in ("ctr", "full", "chk", "defn"):
        if (k == "ctr" and counter_n is None) or (k == "defn" and not personal): continue
        if words(build(**{**on, k: True})) <= budget: on[k] = True
    return build(**on)


_LIST_SHOWN = ("pressure_loop", "pursue_withdraw", "push_pull", "guilt_cycle", "love_bombing", "moving_goalposts", "boundary_testing", "hot_cold", "silence_pressure", "blame_shifting", "isolation_nudging", "side_channel")


def pattern_list_text() -> str:
    """The patterns of the library, from the library itself: how many there are and some of the names that can be asked about."""
    names = [patterns.BY_KEY[k]["name"].lower() for k in _LIST_SHOWN if k in patterns.BY_KEY]
    return bullets([f"Felixa names {len(patterns.BY_KEY)} patterns. They are new and not proven.", "For example: " + ", ".join(names[:6]) + ".", "Also: " + ", ".join(names[6:]) + ".",
                    "Ask \"What is push and pull?\" to read one."])


def pattern_answer(p: Mapping) -> str:
    """One library pattern: what it is, how it goes, what it does, and one other explanation. No personal text. Patterns are new and not proven."""
    steps = ", ".join(s["label"] for s in p["step_defs"][:5])
    return pattern_lines(p["name"], p["definition"], steps, p["function"], p["alternatives"][0], p["what_to_check"][0])


_NO_FIRST = ("login", "rename")                                                                        # the two fixed answers that begin with "No."
_YES_NO = re.compile(r"^(?:do|does|did|is|are|was|were|am|can|could|may|might|must|shall|should|will|would|has|have)\b")          # a question that can be answered with yes or no
_FIXED_TEXTS = {"print": PRINT, "save": SAVE, "restart": RESTART, "login": LOGIN, "phone": PHONE, "theme": THEME, "help": HELP, "rename": RENAME, "tick": TICK, "stop": STOP, "language": LANGUAGE}


def answer(topic: str, message: str, result: Mapping | None, upload: Mapping | None = None) -> tuple[str, list[str]]:
    """(reply, ideas) for a topic of TOPIC_ORDER. The reply is within the limit of 80 words and 4 bullet lines."""
    if topic == "thanks": text = THANKS
    elif topic == "unread": text = unread_answer(result)
    elif topic == "privacy": text = privacy_text()
    elif topic == "delete": text = delete_text()
    elif topic == "retention": text = retention_text()
    elif topic == "pictures": text = pictures_answer(message)
    elif topic == "evidence": text = EVIDENCE
    elif topic == "bands": text = BANDS
    elif topic == "capacity": text = capacity_text()
    elif topic == "other": text = OTHER
    elif topic == "safe": text = safe_answer(result)
    elif topic == "no_flags": text = no_flags_answer(result)
    elif topic == "cannot": text = CANNOT
    elif topic == "terms": text = TERMS
    elif topic == "pattern":
        p = library_pattern(message)
        if p is not None and asks_pattern_ability(message):
            lead = f"Yes. It is one of the {len(patterns.BY_KEY)} patterns Felixa names. It can miss it."
            text = lead + "\n" + pattern_lines(p["name"], p["definition"], ", ".join(x["label"] for x in p["step_defs"][:5]), p["function"], p["alternatives"][0], p["what_to_check"][0], MAX_WORDS - words(lead) - 4)
        elif p is not None: text = pattern_answer(p)
        elif asks_pattern_list(message): text = pattern_list_text()
        else: text = COVERAGE
    elif topic == "contact": text = CONTACT
    elif topic == "language": text = language_answer(message)
    elif topic in _FIXED_TEXTS:
        text = _FIXED_TEXTS[topic]
        if topic in _NO_FIRST and not _YES_NO.match(norm(message)): text = text.removeprefix("No. ")          # "No." answers a question that can be answered with no ("Do I need a login?"), not "Where do I register?" or "How do I fix a wrong name?"
    elif topic == "coverage": text = coverage_answer(message, result)
    elif topic == "about": text = ABOUT
    else: raise KeyError(topic)
    return cap_reply(text), list(IDEAS.get(topic, IDEAS["about"]))
