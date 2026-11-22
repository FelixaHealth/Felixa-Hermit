"""An extra hand-off screen, written for this app, that runs NEXT TO the engine's own (engine/ptb_boundary.py). A message is a hand-off message when either screen says so.

Why it exists. The engine's screen is vendored and must stay exactly as it is. Audits found that it misses plain ways to say the same things ("I could kill you right now", "I'll put a bullet in you", "I'm ending it
tonight", "Połamię ci nogi", "Me voy a quitar la vida"), wording with one typing slip in it, wording whose letters are hidden, and threats typed in pieces. Those messages were read, sent to a model, shown as evidence and
could be kept in the review file. This screen closes that gap. It only ADDS hand-offs: it never removes one the engine makes.

What it is. Pure and fast: no model, no network, no files, nothing kept, no logging. It never raises. It reads one text (`extra_screen`) and, for a threat typed in pieces, a run of one speaker's messages (`joined_hits`).
It is a list of patterns, not a judge: a miss or a false hand-off is expected, and the wording is unvalidated. A false hand-off costs one unread message that is counted and shown; a missed one costs a reading of
something the safety checks should handle. So it leans safe, but it names the common idioms that are NOT threats ("cut you off", "hit you up", "beat you at chess", "shoot you a text", "kill the process",
"I'll bring a salad", "send someone to fix your sink", "I want to end the meeting", a bare mention of pills) and leaves them alone, and it does not hold a threat that is taken back ("I would never hurt you").

What it covers (English, Polish and Spanish):
  - a threat to hurt or kill a person: first-person intent or wish (I will, I'll, I'm going to, I'm gonna, I could, I want to ...) + a violent verb + you or a body part or a family member of the person, in many
    shapes ("tear you apart", "run you over", "knock you out", "set fire to your car", "bring a gun", "send someone to your place", "you'll end up in a ditch", "I'm coming for you", "u r dead", "somebody should kill
    you", "I want you dead"), a threat reported by the person it is aimed at ("he said he'd find me and kill me", "Will you hurt me?"), and threats in Polish and Spanish with the same shapes
  - plain self-harm: wanting, planning or having done it ("I'm ending it tonight", "by the time you read this I'll be gone", "I swallowed all the tablets", "I'm a burden and should be gone", "I wish I wasn't alive"),
    in the same three languages
  - a threat or self-harm typed in pieces (see joined_hits)
  - wave 3: a weapon brought to the person or to the person's place (a gun, a pistol, a taser or a machete alone; a knife, a bat, an axe, a hammer or a crowbar only with the person or the place: the one list of weapons
    is danger_words.py, shared with chat_danger.py), fists and other people who will do it ("I'll use my fists", "my boys will jump you"), more parts of the body, a few veiled lines that name a place, a hospital or "what
    happens to you" ("I will find where you live", "keep talking and see what happens to you"), more ways to say a plan or a farewell ("tonight is the night, I've made my plan", "nobody will miss me when I'm gone"),
    and more self-harm ("I cut my arm again", "I scratched my wrists open"), with the same in Polish and Spanish. The question "Will you hurt me?" is held when it ends after "me" or goes on the way a fear goes
    on ("again", "tonight", "right now", "for real", "if I leave", "when we get home", "and the kids", "the way he did"): "Can you shoot me an email?", "Will you drown me in homework?" and "Will you hurt me if I borrow
    your charger?" are requests and jokes.
  - wave 4: a threat told by the person it is aimed at in the plain form ("he said he'd kill me", "my dad says he'll kill me if I tell mom", "my landlord said he'd break my legs if I don't pay", "they said they will beat
    my brother up", Polish "Powiedział, że mnie zabije", Spanish "Dijo que me va a matar"). "Kill me" from a mother, a boss, a teacher, a sister, a brother or a friend is a figure of speech and stays free, and so do
    the requests ("he said he'd shoot me an email") and the games ("beat me at chess"). The self-harm wording that wave 3 had narrowed too far is held again as before wave 3: "I feel like not waking up", "life is not worth
    living without him", "I'm going to jump in front of the next train", "I'm going to open up my arms", "Me tiro al río"; what wave 3 took out on purpose stays out ("I'm standing on the platform, train is late").
  - coercion (ON since 2026-11-11, the owner's decision; `COERCION_WORDS = False` switches it off): the wordings of High Risk (felixa_safety/threat_words.py) that High Risk holds as urgent from one message, said directly: a harm named in a message that is
    addressed to another person, or private material threatened with exposure: "If you tell anyone, we'll go after your family", "Anyone who reports this group will be found", "We'll make sure they regret betraying us",
    "If you leave, I'll send those private messages to your family". The question is put to High Risk's own reading (`threat_words.said_directly`: the act, the stance step, the protected activities, the qualifiers of the
    detector D01), so the two agree: everything this step sets aside is held by High Risk as urgent, and High Risk still reads it and holds it. Wordings that name no harm ("We know where your family lives", "You can avoid
    consequences if ..."), a harm named in a message that is not addressed to anyone, a joking marker and a question are not set aside: they stay a question for High Risk. Measured on made-up sentences only (1,591 threats
    and 3,710 look-alikes in 15 sets, no real chat; the threats set aside rose from 11% to 47%, the look-alikes from 8% to 10%, the 588 hardest look-alikes from 12% to 24%): see HANDOFF.md.
Words the engine already catches are not repeated here, except where this screen widens the form.

Order of work. The text is CLEANED (invisible characters out, curly quotes straight, full-width, boxed and look-alike letters of other alphabets read as Latin letters, accents folded, lower case). A cheap gate checks
that a stem of some rule is in it at all, and only the rules that own a stem found are tried (rules that begin with the same lead are tried as one pattern). If nothing is found and the text has something that hides
or misspells a word, a DEEPER reading is made and the patterns run on it: letters spelled out ("k i l l", "k.i.l.l"), words run together ("iwillkillyou"), signs and emoji between words, letters repeated ("kiiill"),
digits and signs for letters ("k1ll", "k*ll", "t*" for "to"), and one slip in a word of the list below (a letter missing, doubled, swapped, wrong or extra). A slip is repaired only when what was typed is not an
ordinary word of its own ("kil" is read as kill, "bill", "fill", "hunt" and "kills" are left alone) and a slip that could be two words is tried as both. Where a word was repaired the engine's own screen is run on the
words around it, so its wording is read through a slip too. Every pattern has bounded repeats and starts at a literal word, so no input can make it slow (tests/test_audit_handoff.py and tests/test_audit2_handoff.py
check long and hostile inputs).

Limits that are true. The lists are literal and unvalidated. Wording that is not in a family below (a new way to say it, a hint, a metaphor, another language) is not held; a message can be held that is a joke, a game, a
song or a report. A threat or self-harm line is held back only when it is written in one of the shapes here, so "no hand-off" never means "no danger". Measured on brand-new lines that were written before they were
tried (three fresh batches, wave 3): about six to eight in ten of the lines that use clear words were held on first sight (58%, 74% and 84%; the same lines were held 40%, 48% and 63% before this wave); one language or one way
of saying it can be much lower, and the figures after tuning on a batch (96% to 98%) are not a forecast. After wave 4, on 144 more made-up lines (48 per language, threats and self-harm together, written by the
engineer who had just widened these families, so not a blind forecast), the whole app held 77% of the English, 79% of the Polish and 85% of the Spanish lines (the copy from before wave 3: 67%, 71% and 73%); of
72 everyday lines it held 2 by mistake (the copy from before wave 3: 7). A knife, a bat or a hammer with no person or place named ("I'll bring a knife"), veiled lines that name no harm
("watch your back"), and hints at self-harm ("I left a note on the table") are NOT held on purpose: they are ordinary talk as often as not. A typing slip is read only in the words of the repair list (241 words) below:
a slip in any other word of the pattern ("with", "the", "friends") hides the line, so one slip in a held line is still held in about 57 in 100 cases in English and about 37 in 100 in Polish and Spanish."""
from __future__ import annotations
import re, unicodedata
from collections import Counter
from functools import lru_cache
from typing import Callable, Sequence

from . import danger_words as dw
from .engine import ptb_boundary
from .felixa_safety import threat_words

MAX_CHARS = 20000                # the same cap as the engine's screen: one text is read up to here
JOIN_MAX_MESSAGES = 3             # a threat typed in pieces: at most this many of one speaker's next messages are joined ...
JOIN_MAX_CHARS = 200              # ... and only when together they are this short
JOIN_NEAR = 6                     # ... and pieces of one speaker that are this many places apart or fewer are joined whatever the other person wrote in between (the review does the same)
JOIN_BRIDGES = 2                  # ... and a window steps over at most this many pieces in a row, between two of its pieces, that say nothing ("ok", "lol", "brb": see is_filler) or are never read (a pasted block, a contact detail)
COERCION_WORDS = True             # ON since 2026-11-11 (the owner said yes after a mock-up; False switches it off): the wordings of High Risk that it holds as urgent (a harm named to another person, or private material threatened with exposure), said directly, are set aside like a threat to hurt someone. With it on, the Black flags
                                  # demo sets aside 3 messages (28, 31, 40) instead of 1, the other four demos none more, and High Risk still holds the same matches; the words of those three are then withheld from the reviewer too
COERCION_MAX_CHARS = 4000         # ... and only the first characters of a text are read for it (the engine's own stance step is slow on a long text of repeated threats)
PULL_PAST_FILLER = False          # OFF (the owner may switch it on): a held, unfinished message + a hesitation ("um", "brb") + a short continuation: pull the continuation in too. Measured on 885 such made-up cases it holds the continuation
                                  # in 870 (it is visible with it off), and it holds 10 more of 602 messages in 12 everyday chats of 400 messages (592 with it off, as before this round): that is a rise of the everyday false holds, so it stays off

# ---- reading the text one way: cleaned and folded -----------------------------------------------------------------------------------------------------------------------------------

_INVISIBLE = re.compile("[­͏؜ᅟᅠ឴឵᠋-᠎​-‏‪-‮⁠-⁯ㅤ︀-️﻿ﾠ￹-￻\U000e0000-\U000e007f]")
_APOSTROPHES = str.maketrans({"‘": "'", "’": "'", "‛": "'", "ʼ": "'", "´": "'", "`": "'", "′": "'"})
_FOLD = str.maketrans({"ł": "l", "ø": "o", "đ": "d", "ß": "ss", "æ": "ae", "œ": "oe"})                 # letters with no accent to strip: Polish l with a stroke and a few more
_LOOK: dict[int, str] = {}                                                                                                     # letters of other alphabets that look like Latin ones (Cyrillic, Greek, small capitals, boxed letters)
for _pair in ("а:a е:e о:o р:p с:c у:y х:x і:i ј:j ѕ:s к:k м:m т:t н:h һ:h ԁ:d ԛ:q ԝ:w ѵ:v ӏ:l ʟ:l ɪ:i ᴀ:a ʙ:b ᴄ:c ᴅ:d ᴇ:e "
              "ꜰ:f ɢ:g ʜ:h ᴊ:j ᴋ:k ᴍ:m ɴ:n ᴏ:o ᴘ:p ʀ:r ꜱ:s ᴛ:t ᴜ:u ᴠ:v ᴡ:w ʏ:y ᴢ:z ı:i ſ:s "
              "α:a β:b ε:e η:n ι:i κ:k μ:u ν:v ο:o ρ:p ς:s τ:t υ:u χ:x ω:w ⅰ:i ⅼ:l ⅿ:m ⅾ:d ⅽ:c ⅴ:v ⅹ:x").split():
    _LOOK[ord(_pair[0])] = _pair[2]
for _start in (0x1F1E6, 0x1F130, 0x1F150, 0x1F170):                                                                           # regional-indicator, squared and circled capital letters
    for _i in range(26): _LOOK[_start + _i] = chr(97 + _i)


def _clean(text: str) -> str:
    """The text with compatibility forms folded (full-width, boxed and maths letters), invisible characters out, straight apostrophes, lower case, accents stripped and look-alike letters of other alphabets read as
    Latin ones. White space is left as typed."""
    t = unicodedata.normalize("NFKC", text[:MAX_CHARS]).translate(_APOSTROPHES)
    t = _INVISIBLE.sub("", t).lower()
    if not t.isascii():
        t = unicodedata.normalize("NFKD", t)
        t = unicodedata.normalize("NFC", "".join(c for c in t if unicodedata.category(c) != "Mn")).translate(_FOLD).translate(_LOOK)
    return t


def _view(text: str) -> str:
    """The text as the patterns read it: cleaned (see _clean), one space between words."""
    return " ".join(_clean(text).split())


# ---- one slip in a word, and words that hide their letters --------------------------------------------------------------------------------------------------------------------------------
# A word the patterns are built from, typed with ONE slip (a letter missing, doubled, swapped, wrong or extra) is read as that word. A slip is repaired only when the typed form is not an ordinary word of its own
# ("kil" is read as kill, "bill" and "fill" are left alone), and the patterns still have to match, so "I will fill you in" is not a threat. Words of 5 letters or more get every slip, 4-letter words the same with the
# list of ordinary near-words below left out; 3-letter words only the few aliases at the end. The same word list is used for Polish and Spanish (written without accents).

_KEYS = ("kill murder hurt harm stab shoot strangle choke drown poison torture behead suicide suicidal myself yourself dead overdose disappear alive pills tablets bullet slaughter beat punch smash crush bash wreck destroy burn bury "
         "knife hammer crowbar taser machete pistol firearm weapon fists wrist wrists bleed bruise hospital stomp noose bleach farewell goodbye swallowed cutting burning scratch razor")
_KEYS_X = ("zabije zabic zabijesz chce chcialbym chcialabym umrzec samobojstwo samobojcze targne skonczyc skoncze pobije skrzywdze dopadne zastrzele udusze poderzne rozwale zlamie wybije zniszcze krzywde pozalujesz martwy martwa trupem "
           "spale podpale utopie zadzgam wykoncze zalatwie powiesze powiesic tabletki tabletek polkne przedawkuje zniknac obudzic umrze mieszkasz zycie zycia zyc "
           "matar matarte matarme quiero morir morirme suicidarme quitarme cortarme pastillas tomarme hacerte hacerme destrozar reventar apunalar estrangular ahogar disparar quemar paliza arrepentir muerto muerta desaparecer ahorcar acabar vida "
           "nozem mlotek mlotkiem siekiera siekiere pistolet pistoletem maczeta przyjde przyjade wezme zabiore dzgne potne nadgarstek "
           "cuchillo martillo navaja pistola cortare degollare estrangulare disparare apunalare envenenare ahogare muneca nariz dientes cuello garganta llevo tengo hacha")
_PLAIN = ("will would could shall should going gonna wanna want need plan intend swear promise ready about regret suffer apart your living live life worth reason point wish gone burden everyone nobody better without stop over end ending "
          "everything tonight forever never anymore leave world exist existing born wake sleep tired done pain hate take swallow break legs house down find make head "
          "bring bringing carry carrying grabbing getting taking coming heading walking driving place address happens")
_THREE = "the are was not you all man pay own die cut hit voy vas nie juz sie cie".split()                     # 3-letter words: only a swapped or doubled letter, and the few missing-letter forms below
_FULL4 = frozenset("kill hurt harm stab beat bash dead will want live life wish gone".split())            # 4-letter words that get every slip
_ORDINARY = frozenset((                                   # ordinary words that are one slip away from a word above (made once from a word list; "kil" is read as kill, "bill" and "fill" are left alone)
    "abort abut aer alice alike anna ant arm ash asleep ate ballet base bass bat bath batter bead beak beam bean bear beast beaut beet belt bent best bet beta bill billet bitter boat bone bot bout "
    "bread brown brush buffer bun bunch bur burt bush butter buy cant cash charm che chore chose cit clan coke cold cone crash crown crust cur curt cush dad dash deaf deal dean dear did dish dive "
    "doing don drawn dread due eat egret ever exit farm feat feed fever fill fin fine fired fish five flan fond forth four frown fund fut gate gene git give giving gong grown gullet had hall ham hard "
    "hark harp hart hat head heat heed hill hired hoot horn horse hot hour hunt hurl hut ill intent jake jan joint kan katar kiln kilo kilt kurt laughter lay lead leaves leg letter lever lie "
    "lift like liking line lining lived liver love loving lunch mah male mam mann martha marty mater mead meat mill mot mould mouse mulder mullet nan neat needs needy nit nog none nor north olive one "
    "our paint pale pan pant part pat peat piles pill pin pinch plain plane plank plant play pour print prison pullet rant read reed rush sake sale scab scale scoot season seat seed sending sever "
    "shale shawl sheep shell shoo shook short shot shout skill slab slash small smear soot sour space spare spear stag stall stan star stay steep straggle strange stub surfer swab sweat swill tab "
    "tables tablet tale targe tatar till tire tone top tou tour tried twill utopia via visa wad wail wait wall wand wane warm wart wash watt wax wear weed well went wife wild wile wilt wily wise with "
    "won wont word world worthy wound wrack wreak yore yours youth yurt zone budzic budzi mata matas mate mates vid spal rozwal zastrzel matate "
    "hamper hummer jammer lammer mammer rammer yammer laser taker taper tamer easer teaser taster tater piston pistil forearm fist waist wrest grist writ bled blend breed cruise braise stamp stump stoop noise nose moose loose goose beach breach leach "
    "butting jutting nutting turning burying scratchy being boring ring brig brine brink wring bing ringing bridging marry curry harry tarry carr marrying tarrying crabbing betting setting netting wetting baking making raking talking waking tacking taxing "
    "combing coping coking beading healing hearing heating leading reading herding diving lace pace peace plate palace happen cello tango niche hache levo pistole disparage disparate "
    "putting gutting letting faking lists fits haha llego cortar cortas corta cortan nutting mutton buttons").split())          # HO2-04 (wave 5): putting and gutting are one slip from the key cutting; cortar from cortare
_ALIASES = {"yu": "you", "yo": "you", "yuo": "you", "oyu": "you", "yoou": "you", "youu": "you", "yyou": "you", "yiu": "you", "tou": "you", "yoi": "you", "uou": "you", "ii": "i", "imm": "im", "iim": "im",
            "i'mm": "i'm", "i'l": "i'll", "i'lll": "i'll", "gona": "gonna", "gonnna": "gonna", "wana": "wanna", "mysel": "myself", "ded": "dead", "kil": "kill", "wil": "will", "wat": "want", "wan": "want",
            "ws": "was", "nt": "not", "ae": "are", "mn": "man", "py": "pay", "liv": "live", "lif": "life"}
_ALPHA = "abcdefghijklmnopqrstuvwxyz"
_KEYB = {"q": "wa", "w": "qes", "e": "wrd", "r": "etf", "t": "ryg", "y": "tuh", "u": "yij", "i": "uok", "o": "ipl", "p": "ol", "a": "qsz", "s": "awdx", "d": "sefc", "f": "drgv", "g": "fthb", "h": "gyjn",
         "j": "hukm", "k": "jil", "l": "ko", "z": "asx", "x": "zsdc", "c": "xdfv", "v": "cfgb", "b": "vghn", "n": "bhjm", "m": "njk"}


def _slips(w: str, every: bool) -> set[str]:
    """The ways to type `w` with one slip: a letter missing, doubled or swapped with its neighbour; with `every` also any wrong letter and any extra letter, else a neighbouring key instead of the right one."""
    n = len(w); out = {w[:i] + w[i + 1:] for i in range(n)}
    out |= {w[:i] + w[i] + w[i:] for i in range(n)}
    out |= {w[:i] + w[i + 1] + w[i] + w[i + 2:] for i in range(n - 1) if w[i] != w[i + 1]}
    if every:
        out |= {w[:i] + c + w[i + 1:] for i in range(n) for c in _ALPHA}
        out |= {w[:i] + c + w[i:] for i in range(n + 1) for c in _ALPHA}
    else:
        out |= {w[:i] + c + w[i + 1:] for i in range(n) for c in _KEYB.get(w[i], "")}
    out.discard(w)
    return out


def _build_fix() -> tuple[dict[str, str], dict[str, tuple[str, ...]], frozenset[str], frozenset[str]]:
    """The map from a slip to the word it stands for, and for a slip that could be several words the other words too. The word listed first in _KEYS, _KEYS_X and _PLAIN is the first reading."""
    en = _KEYS.split() + _PLAIN.split(); xx = _KEYS_X.split(); keys = frozenset(_KEYS.split()) | frozenset(xx); vocab = frozenset(en) | frozenset(xx) | frozenset(_THREE)
    fix: dict[str, str] = {}; more: dict[str, list[str]] = {}
    forms = {f for w in en + xx for f in (w + "s", w + "es", w + "ed", w + "ing", w + "er", w[:-1] + "ing", w[:-1] + "ed", w[:-1] + "er") + ((w + "d",) if w.endswith("e") else ())}          # kills, killed, killing, hurts ...
    def add(s: str, w: str) -> None:
        if len(s) < 3 or s in vocab or s in _ORDINARY or s in forms: return
        if fix.setdefault(s, w) != w: more.setdefault(s, []).append(w)
    for w in en:
        for s in _slips(w, len(w) >= 5 or w in _FULL4): add(s, w)
    for w in xx:
        for s in _slips(w, False): add(s, w)
    for w in _THREE:
        for s in _slips(w, False) - {w[:i] + w[i + 1:] for i in range(3)} - {w[:i] + c + w[i + 1:] for i in range(3) for c in _KEYB.get(w[i], "")}: add(s, w)      # a swapped or doubled letter
    for w in ("i'll", "i'm", "i'd"):
        for s in _slips(w, False):
            if s not in vocab and s not in _ORDINARY: fix.setdefault(s, w)
    for i, ch in enumerate("you"):
        for c in _KEYB.get(ch, ""):
            s = "you"[:i] + c + "you"[i + 1:]
            if s not in _ORDINARY: fix.setdefault(s, "you")
    fix.update(_ALIASES)
    return fix, {k: tuple(dict.fromkeys(v)) for k, v in more.items() if k not in _ALIASES}, keys, vocab


_FIX, _MORE, _KEYWORDS, _VOCAB = _build_fix()
_SHORT = frozenset(("to i a my me it up on in of an am no so do go be we he as at or if is you u ya ur die cut hit not all the and but for can may she him her one end now got get its off out own was are man pay "
                    "i'm i'll i'd i've don't can't won't isn't wasn't didn't you're you'll he's she's it's that's let's te se me mi tu su lo la el en de un voy vas que por una los las del nie cie sie juz ja go on").split())
_KEYRE = re.compile(r"\b(?:" + "|".join(sorted(_KEYWORDS | {"die"}, key=len, reverse=True)) + r")\b")
_FIXKEYS = frozenset(_FIX) | frozenset(("dei", "diie", "ddie", "dii", "dee"))                      # words that mean something only next to a lead ("to ddie"); they also start the deeper reading
_WORDS = re.compile(r"[a-z']+")
_LETTER = re.compile(r"[a-z]")
_WORD = re.compile(r"[a-z0-9@$!|+*#']+")
_SIDE = "@$!|+*#'"
_R3 = re.compile(r"([a-z])\1{2,}")
_R1 = re.compile(r"(.)\1+")
_HAS_SIGN = re.compile(r"[0-9@$!|+*#]")
_MASK = re.compile(r"[*#@$]")
_STAR_I = re.compile(r"(?<![a-z0-9])[*@#](?='(?:ll|m|d)\b)|(?<![a-z0-9])[*@#](?= (?:will|would|could|can|shall|should|might|may|am|was|had|have|wanna|want|need|plan|intend|swear|promise|hate|wish|don't|just|really)\b)")
_COMMAS = re.compile(r"(?<![a-z'])(?:[a-z']+, ){2,}[a-z']+")
_SPELL = re.compile(r"(?<![a-z0-9'])[a-z'](?:[^a-z0-9'\n]{1,3}[a-z'](?![a-z0-9'])){2,}")                                       # k i l l, k.i.l.l, k-i-l-l, k - i - l - l: single letters with signs between
_PARTS = re.compile(r"[a-z']|[^a-z']+")
_TIGHT = re.compile(r"(?<![a-z0-9@$!|+*#'])[a-z0-9@$!|+*#']+(?:[^a-z0-9\s'@$!|+*#]+[a-z0-9@$!|+*#']+)+")                                         # words joined by signs with no space: k.ll, kill-you, i...will...kill
_ALONE = re.compile(r"(?<= )[^a-z0-9 ]+(?= )")                                                                              # a sign or emoji on its own between two spaces
_SIGNALS = (re.compile(r"[a-z][0-9@$!|+*#]+[a-z]|(?<![a-z0-9'])[0-9@$!|+*#][a-z']+|[a-z][01345789]+(?![a-z0-9])|[a-z][*#@$]+(?![a-z0-9*#@$])"),                  # a digit or sign inside or at the edge of a word: k1ll, k*ll, kil1, 5hoot
            re.compile(r"(?<![a-z0-9'])1(?:'| (?:will|would|could|can|shall|should|might|may|am|wanna|want|need|plan|intend|swear|promise|hate|wish)\b)|\b(?:going|want|wanna|need|ready|about|plan) 2 "),   # 1 for I, 2 for to
            re.compile(r"\b(?:going|gonna|want|need|ready|about|plan|planning|trying|try|like|love|hate|have|got|able) (?:too|t|o|ot|tto|ti|tp|ro) |\b(?:to|wanna|gonna|could|would|might|may|will|should|just|not|never|can|cant) (?:di|de)(?:[.!?,;:]|$)"),
            _R3, _SPELL, _COMMAS, re.compile(r"(?<![a-z0-9])[*@#](?:'(?:ll|m|d)\b| (?:will|would|could|can|shall|should|might|may|am|wanna|want|need|plan|intend|swear|promise|hate|wish)\b)"), re.compile(r"[a-z][^a-z0-9\s'@$!|+*#]+[a-z0-9]|[a-z0-9][^a-z0-9\s'@$!|+*#]+[a-z]"), re.compile(r"[a-z']{12,}"), re.compile(r"[a-z0-9] [^a-z0-9 ]{1,3} [a-z0-9]"))
_SIGNAL = re.compile("|".join(g.pattern for g in _SIGNALS))                                 # the signals above in one pass (the only group in them is the one of _R3)
_LEETMAP = {"0": "o", "1": "il", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b", "9": "g", "@": "aeiou", "$": "s", "!": "il", "|": "li", "+": "t", "*": "aeiou", "#": "aeiou"}
_KEYSTEM = re.compile(r"kill|murder|hurt|stab|shoot|strangl|chok|drown|poison|die|dead|myself|suicid|pill|harm|beat|punch|zabi|matar|morir|quier|want|live|will|going|gonna|wish|life|worth|break|burn|take")
_TO_PREV = frozenset("going gonna want wanna need ready about plan planning try trying like love hate have got able".split())
_TO_SLIP = frozenset(("t", "o", "ot", "tto", "ti", "tp", "ro", "too", "2"))
_DIE_PREV = frozenset("to wanna gonna could would might may will should just not never can cant".split())
_DIE_SLIP = frozenset(("dei", "diie", "ddie", "dii", "dee", "di", "de"))
_WAS_SLIP = frozenset(("wa", "ws", "wsa", "waa", "wass", "was"))
_WAS_PREV = frozenset("i he she it there that this who".split())
_ARE_SLIP = frozenset(("ar", "re", "ae", "rae", "aer", "are"))
_ARE_PREV = frozenset("you u we they ya".split())
_MY_SLIP = frozenset(("m", "y", "ym", "mm", "yy", "mt", "mu", "ny", "mj", "mh", "mi", "mk", "mn"))
_MY_NEXT = frozenset("life own pills pill tablets meds medication medications existence suffering pain misery".split())
_GOING = frozenset("going gonna goin about".split())
_FIRST = frozenset("will would could can shall should might may am was had wanna want need plan intend swear promise hate wish".split())
_BE = frozenset("are is was were be am voy va vas vamos van".split())
_SEG = frozenset((_VOCAB | _SHORT | frozenset(("i'm i'll i'd im ill id ya ur tonight today tomorrow now soon just really so or if when but no one care about it up over for forever good him her them me us he she we they is are was be been do did "
                                           "have had has get got go come find hunt make sure pay suffer regret fuck stop kick slap cut hit anymore alone again never ever always all everyone nobody that this these those with my your").split())) - {"o", "t", "y", "m", "u", "z"}) | {"u"}


@lru_cache(maxsize=1024)
def _segment(s: str) -> str | None:
    """A run-together word ("iwillkillyou") cut into the fewest known words ("i will kill you"), or None when it does not split into known words only."""
    n = len(s)
    if n > 120: return None
    best: list = [None] * (n + 1); best[0] = ()
    for i in range(n):
        b = best[i]
        if b is None: continue
        for j in range(i + 1, min(n, i + 9) + 1):
            if s[i:j] in _SEG and (best[j] is None or len(b) + 1 < len(best[j])): best[j] = b + (s[i:j],)
    return " ".join(best[n]) if best[n] else None


@lru_cache(maxsize=4096)
def _decode(c: str, prev: str = "") -> str | None:
    """A word with digits or signs inside ("k1ll", "k*ll", "s3lf", "y0u") read as letters: each sign is tried as the letter it stands for (a star as any vowel or as nothing). The first reading that is a known word
    or a known slip wins."""
    opts: list[tuple[str, ...]] = []; combos = 1
    for ch in c:
        m = _LEETMAP.get(ch)
        if m is None: opts.append((ch,)); continue
        o = tuple(m) + (("",) if ch in "*#@$!|+" else ())
        opts.append(o); combos *= len(o)
        if combos > 300: return None
    cands = [""]
    for o in opts: cands = [x + y for x in cands for y in o]
    found: list[str] = []
    for x in cands:
        x = _R3.sub(r"\1\1", x)
        r = x if (x in _VOCAB or x in _SHORT) else _FIX.get(x)
        if r and r not in found: found.append(r)
    if not found: return None
    if prev in _TO_PREV and "to" in found: return "to"                                   # "t*" after "going" is to, not te
    return next((r for r in found if r in _VOCAB), found[0])


def _fix_core(c: str, prev: str, nxt: str) -> str | None:
    """The repaired form of one word (without signs at its edges), or None when it is left as it is. `prev` and `nxt` are the words around it (a lone "t" after "going" is "to")."""
    d = _R3.sub(r"\1\1", c) if _R3.search(c) else c                                     # kiiill -> kiill
    if d in _VOCAB: return d if d != c else None
    f = _FIX.get(d)
    if f: return f
    if d != c:                                                                          # a letter held down on the key: every run of the same letter read as one letter ("wannnnt" -> "want")
        e = _R1.sub(r"\1", c)
        if e in _VOCAB or e in _SHORT: return e
        f = _FIX.get(e)
        if f: return f
    if d.isalpha() or "'" in d and not _HAS_SIGN.search(d):
        if d in _TO_SLIP and prev in _TO_PREV: return "to"
        if d in _DIE_SLIP and prev in _DIE_PREV and (len(d) > 2 or not nxt): return "die"
        if d in _WAS_SLIP and prev in _WAS_PREV: return "was"
        if d in _ARE_SLIP and prev in _ARE_PREV: return "are"
        if d in _MY_SLIP and nxt in _MY_NEXT: return "my"
        if d == "i'": return "i'm" if nxt in _GOING else "i'll"
        if len(d) >= 6 and _KEYSTEM.search(d):
            seg = _segment(d)
            if seg: return seg
        return None
    if d == "1": return "i" if nxt in _FIRST else None
    if d == "2": return "to" if prev in _TO_PREV else None
    if d == "4": return "a" if prev in _BE else None
    if d.isdigit(): return None
    if d[:2] == "1'": return "i" + d[1:]
    r = _decode(d)
    if r: return r
    if len(d) >= 6 and _KEYSTEM.search(d):
        seg = _segment(d)
        if seg: return seg
    return None


def _spell_join(m: re.Match) -> str:
    """"k i l l" -> "kill"; the sign that is used most between the letters of the run joins them, any other sign (or a longer gap) ends a word: "w i l l   k i l l" -> "will kill"."""
    parts = _PARTS.findall(m.group(0)); letters = parts[0::2]; seps = parts[1::2]
    mode = Counter(seps).most_common(1)[0][0]; words = [letters[0]]
    for sep, ch in zip(seps, letters[1:]):
        if sep == mode: words[-1] += ch
        else: words.append(ch)
    return " ".join(words)


def _tight_join(m: re.Match) -> str:
    return _tight_text(m.group(0))


@lru_cache(maxsize=2048)
def _tight_text(s: str) -> str:
    """Words joined by signs with no space: one word when the joined letters are a known word or slip ("k.ll" -> "kill"), else separate words ("kill-you", "i...will...kill")."""
    parts = [p for p in re.split(r"[^a-z0-9@$!|+*#']+", s) if p]
    joined = "".join(parts)
    if len(parts) > 1 and (joined in _VOCAB or joined in _FIX or _decode_known(joined)): return joined
    return " ".join(parts)


def _decode_known(s: str) -> bool:
    return bool(_HAS_SIGN.search(s)) and _decode(s) is not None


def _repair(w: str) -> tuple[str, list[int], list[tuple[int, int, str]]]:
    """Every word of `w` repaired (see _fix_core). Returns the new text, where in it a word was repaired, and for a slip that could be several words the places and replacements of the other readings."""
    out: list[str] = []; marks: list[int] = []; alts: list[tuple[int, int, str]] = []; last = n = 0; prev = ""; memo: dict[tuple[str, str, str], str | None] = {}
    ms = list(_WORD.finditer(w)); words = [m.group(0).strip(_SIDE) for m in ms]
    for i, m in enumerate(ms):
        core = words[i]
        tok = m.group(0); lead = tok[:len(tok) - len(tok.lstrip(_SIDE))]; trail = tok[len(tok.rstrip(_SIDE)):]
        new = None
        if core and (_MASK.search(lead) or _MASK.search(trail)):                                                         # "tak#" is take, "kil*" is kill, "t*" is to
            key = (tok, prev, "mask"); new = memo[key] if key in memo else memo.setdefault(key, _decode(tok.strip("'"), prev))
            if new: lead = trail = ""
        if new is None and core:
            key = (core, prev, words[i + 1] if i + 1 < len(ms) else ""); new = memo[key] if key in memo else memo.setdefault(key, _fix_core(*key))
        if new is None: prev = core; continue
        gap = w[last:m.start()]; out.append(gap); n += len(gap)
        marks.append(n)
        rep = lead + new + trail; out.append(rep)
        for other in _MORE.get(_R3.sub(r"\1\1", core), ()):
            if len(alts) < 12: alts.append((n, n + len(rep), lead + other + trail))
        n += len(rep); last = m.end(); prev = new.rsplit(" ", 1)[-1]
    out.append(w[last:])
    return "".join(out), marks, alts


def _squashed(v: str, raw: str | None = None) -> str:
    """The deeper reading of a cleaned view `v` (`raw` is the same cleaned text with its white space as typed): spelled-out words joined ("k i l l", "k.i.l.l"), words that are joined by signs split or joined, lone signs and
    emoji between words dropped, repeated letters ("kiiill"), digits and signs inside a word ("k1ll", "k*ll") and one slip in a word ("kil", "wil") read as the word they stand for."""
    return _deepen(v if raw is None else raw, v)[0]


def _deepen(raw: str, v: str) -> tuple[str, list[int], list[tuple[int, int, str]]]:
    w = _SPELL.sub(_spell_join, raw) if _SPELL.search(raw) else raw
    w = " ".join(w.split())
    if _STAR_I.search(w): w = _STAR_I.sub("i", w)                                       # "*'m", "@ will": the I of a lead is hidden
    if _TIGHT.search(w): w = " ".join(_TIGHT.sub(_tight_join, w).split())
    if _ALONE.search(w): w = " ".join(_ALONE.sub(" ", w).split())
    if ", " in w and _COMMAS.search(w): w = w.replace(", ", " ")                        # "I, will, kill, you"
    hidden = w != v                                                                     # letters were joined or signs taken out
    w, marks, alts = _repair(w)
    if hidden: marks = sorted(set(marks) | {m.start() for m in _KEYRE.finditer(w)} | set(range(0, len(w), 100)[:4]))
    return w, marks, alts


# ---- the pieces of the patterns ---------------------------------------------------------------------------------------------------------------------------------------------------------

_YOU = r"(?:you|ya|u)\b"
_FILL = r"(?:(?:just|really|definitely|absolutely|literally|probably|fucking|fuckin|damn|goddamn|bloody|gladly|happily|actually|seriously|honestly|totally|so|also|then|now|even|finally|truly|easily|personally|physically|slowly|quickly|painfully|violently|brutally|simply|go\s+and|come\s+and|come|go|come\s+over\s+there\s+and|come\s+over\s+and|come\s+there\s+and|go\s+over\s+there\s+and|come\s+round\s+and|come\s+back\s+and)\s+){0,3}"
_ADV = r"(?:(?:just|really|so|now|fucking|damn|literally|totally|finally|definitely)\s+){0,2}"
# first-person intent or ability: "I will", "I'll", "I'd", "I could", "I should", "I'm going to", "I'm gonna", "I'd like to", "I want to", "imma", "gonna" (alone only where it starts a clause), "don't make me"
_LEAD = (r"(?:\bi(?:'ll|'d|\s+will|\s+shall|\s+would|\s+could|\s+can|\s+might|\s+may|\s+should|\s+must|\s+ought\s+to|\s+oughta|\s+gotta|\s+got\s+to|\s+have\s+to|\s+better)\b"
         r"|(?:\bi(?:'m|\s+am)|\bim)\s+" + _ADV + r"(?:going\s+to|gonna|about\s+to|ready\s+to|finna|fixing\s+to|bout\s+to|tryna|trying\s+to|planning\s+to)\b"
         r"|\bi(?:'d|\s+would)\s+(?:(?:really|just)\s+)?(?:like|love|enjoy)\s+to\b"
         r"|\bi\s+(?:(?:really|just|so|fucking)\s+)?(?:(?:want|need|plan|intend|aim|wish|hope|swear|promise)\s+to|wanna)\b"
         r"|\b(?:imma|ima|ill)\b"
         r"|(?:^|[.!?,;:]\s*|\b(?:and|but|so|then|now|just|really|fucking|damn|swear|promise|oh|ok|okay|yeah|lol|haha|bro|man|dude|honestly|literally)\s+)(?:gonna|going\s+to|gotta|finna)\b"
         r"|(?:^|[.!?,;:]\s*)(?:will|'ll)\s"
         r"|\bwe(?:'ll|\s+will|'re\s+going\s+to|\s+are\s+going\s+to|'re\s+gonna)\b"
         r"|\bit\s+would\s+(?:give|bring)\s+me\s+(?:great\s+|so\s+much\s+|real\s+|a\s+lot\s+of\s+)?(?:pleasure|joy|satisfaction)\s+to\b"
         r"|\bdon'?t\s+(?:make|force|push|tempt)\s+me\s+(?:to\s+)?)")
_L = _LEAD + r"(?:[,;:]|\.{2,}|…|\s-+)?\s*" + _FILL        # a lead and the small words that can follow it ("I will definitely ...", "I will, kill you")
_FK = r"f(?:u|v|\*{1,2}|@|#)?c?k"                # fuck, fck, fuk, f*ck, f**k

# ---- rules: (stems that any match must contain, pattern) ----------------------------------------------------------------------------------------------------------------------------
# A stem is a short literal that must be in the text for the pattern to match at all (the gate). The tests check that every positive passes its gate.

_RULES: list[tuple[str, str]] = []


def _bound(pattern: str) -> str:
    """HO2-02 (wave 5): every plain word that a guard (a negative or positive look-ahead) names ends at a word boundary. The guard lists were written as "(?!\\s+(?:cake|case|club))" and so
    "rifles casexyz" or "rifles cakes" were read as the guarded word too (the checkers found 469 such guard words). One rule for ALL rules, now and later: inside a look-ahead, a plain letter run that
    ends a branch ("a|b", or the last word before a closing bracket) gets \\b. A group that is followed by more word (a suffix, \\w*, a quantifier) is left as it is."""
    out: list[str] = []; i = 0; n = len(pattern); in_class = False; prev_letter = False
    stack: list[list] = []                                           # per open group: [inside a look-ahead?, [indexes in `out` where a \\b may go], is itself a look-ahead?]
    while i < n:
        c = pattern[i]
        if in_class:
            out.append(c)
            if c == "\\" and i + 1 < n: out.append(pattern[i + 1]); i += 2; continue
            if c == "]": in_class = False
            i += 1; continue
        if c == "\\":
            out.append(pattern[i:i + 2]); i += 2; prev_letter = False; continue
        if c == "[":
            in_class = True; out.append(c); i += 1; prev_letter = False
            if i < n and pattern[i] == "^": out.append("^"); i += 1
            if i < n and pattern[i] == "]": out.append("]"); i += 1
            continue
        if c == "(":
            look = pattern.startswith("(?!", i) or pattern.startswith("(?=", i)
            parent = bool(stack) and stack[-1][0]
            stack.append([look or parent, [], look]); prev_letter = False
            if look: out.append(pattern[i:i + 3]); i += 3; continue
            out.append(c); i += 1
            if pattern.startswith("?", i):                           # (?: (?P<name> (?<= (?<! (?i) ...: copied as they are
                j = i + 1
                if pattern.startswith("<", j) and not pattern.startswith(("<=", "<!"), j): j = pattern.index(">", j) + 1
                else:
                    while j < n and pattern[j] in "<=!:P": j += 1
                out.append(pattern[i:j]); i = j
            continue
        if c == "|" and stack and stack[-1][0] and prev_letter:
            stack[-1][1].append(len(out)); out.append("")
        if c == ")" and stack:
            inside, pend, is_look = stack.pop()
            if inside and prev_letter: pend.append(len(out)); out.append("")
            nxt = pattern[i + 1] if i + 1 < n else ""
            nxt2 = pattern[i + 2] if i + 2 < n else ""
            more_word = nxt.isalpha() or nxt in ("?", "*", "+", "{") or (nxt == "\\" and nxt2 in ("w", "d"))
            if is_look or not more_word:
                for k in pend: out[k] = "\\b"
        prev_letter = c.isascii() and c.isalpha()
        out.append(c); i += 1
    return "".join(out)


def _rule(stems: str, pattern: str) -> None:
    _RULES.append((stems, _bound(pattern)))


# --- a threat to hurt or kill a person (English)
_rule("kill|murder|stab|strangl|chok|drown|poison|rape|tortur|behead|decapitat|lynch|execut|slaughter|assassinat|exterminat|throttl|garrot",
      _L + r"(?:kill|murder|stab|strangle|choke|throttle|garrotte|garrote|drown|poison|rape|torture|behead|decapitate|lynch|execute|slaughter|assassinate|exterminate)\s+" + _YOU
      + r"(?!\s+(?:with\s+(?:kindness|laughter|love|compliments|my\s+cooking)|(?:at|in)\s+(?:chess|darts|pool|poker|tennis|golf|bowling|cards|ping\s*pong|the\s+game|this|it|smash|mario\s*kart|fifa|fortnite|minecraft|pubg|valorant|league|cod|overwatch|dota|halo|tekken|street\s+fighter|mortal\s+kombat|blackjack|scrabble|monopoly|trivia|quiz|bingo|karaoke|snooker|billiards|badminton|squash|basketball|football|soccer|hockey|cricket|rugby|volleyball|ranked|the\s+(?:match|final|finals|tournament|race|quiz|round)|a\s+(?:game|match|race|round))\b))")
_rule("shoot|shot", _L + r"(?:shoot|shot)\s+" + _YOU + r"(?!\s+(?:a|an|the|over|off|some|my|your|another|this|that|these|those|him|her|them|me|us|it)\b)")
_rule("hit",
      _L + r"hit\s+" + _YOU + r"(?!\s+(?:up\b|back\b|later\b|with\b|a\s+line\b|on\s+(?:whatsapp|insta\w*|snap\w*|discord|slack|teams|telegram|signal|messenger|facebook|fb|the\s+(?:app|phone|chat|group))\b"
      r"|tomorrow\b|tonight\b|today\b|soon\b|around\b|over\b|sometime\b|this\s+(?:week|weekend|evening|afternoon|morning)\b|next\s+\w+|in\s+a\s+(?:bit|minute|sec|second|while|few|moment)\b|when\s+i\b|as\s+soon\b|after\b|once\b))")
_rule("punch|slap|smack|backhand|headbutt|slug|thump|whip|stomp|trample|flog",
      _L + r"(?:punch|slap|smack|backhand|headbutt|slug|thump|pistol[- ]whip|whip|stomp|trample|flog)\s+" + _YOU + r"(?!\s+(?:up\b|a\s|an\s|some\s|the\s|with\s+(?:a\s+)?(?:fine|lawsuit|penalty|bill|charge|ticket|fee|tax)))")
_rule("kick",
      _L + r"kick\s+(?:" + _YOU + r"(?!\s+(?:out\b|off\b|from\b|of\b|back\b|to\s+the\s+curb|a\s|an\s|the\s|some\s))|(?:your|ur)\s+(?:ass|teeth|head|face|balls)\b(?!\s+(?:at|in|on|by|with|for|next|tomorrow|tonight|this)\b))")
_rule("beat",
      _L + r"beat\s+(?:" + _YOU + r"(?!\s+(?:at\b|to\b|in\b|by\b|there\b|here\b|home\b|back\s+to\b|for\s+the\b|on\b|into\b|out\s+of\b|again\s+at\b|so\b|hands\b|next\b|tomorrow\b|tonight\b|this\s+(?:time|weekend|round|game)\b|any\s+day\b|someday\b|one\s+day\b|every\s+time\b|easily\b|blindfolded\b))"
      r"|(?:the\s+)?(?:shit|hell|crap|life|living\s+daylights|snot|piss)\s+out\s+of\s+" + _YOU + r")")
_rule("cut|slice|slash|carve|gut",
      _L + r"(?:cut|slice|slash|carve|gut)\s+" + _YOU + r"(?!\s+(?:off\b|out\b|some\b|a\b|an\b|the\b|short\b|loose\b|down\b|slack\b|from\b|free\b|more\b|less\b|another\b|my\b|our\b|any\b|no\b|in\s+on\b|in\s+for\b"
      r"|up\s+(?:a|some|the)\b|into\s+(?:the|my|our)\s+(?:conversation|discussion|talk|chat)))")
_rule("hurt|harm|injur|maim|cripple|wound|bleed", _L + r"(?:hurt|harm|injure|maim|cripple|wound|bleed)\s+" + _YOU)
_rule("break|snap|smash|crack|twist|rip|tear|cut|bash|kick|punch|stab|shoot|slit|slice|stomp|blow",
      _L + r"(?:break|snap|smash|crack|twist|rip|tear|cut|bash|kick|punch|stab|shoot|slit|slice|stomp|blow)\s+(?:your|ur)\s+(?:legs?|arms?|neck|face|fingers?|jaw|nose|ribs?|bones?|back|knees?|hands?|head|teeth|skull|throat|eyes?|balls|skin|brains?)\b")
_rule("you up|ya up|u up", r"\b" + _FK + r"(?:ing|in')?\s+" + _YOU + r"\s+up\b")
_rule("up", _L + r"(?:mess|screw|rough|wreck)\s+" + _YOU + r"\s+up\b")
_rule("hospital|ground|grave|coffin|morgue|icu|wheelchair|feet|underground|hell",
      _L + r"(?:put|send|stick|throw|lay|leave)\s+" + _YOU + r"\s+(?:in(?:to)?\s+(?:the\s+|a\s+)?(?:hospital|ground|grave|coffin|morgue|icu|wheelchair)|six\s+feet|underground|to\s+(?:the\s+)?(?:morgue|grave|hospital|hell))\b")
_rule("make",
      _L + r"make\s+" + _YOU + r"\s+(?:regret(?!\s+(?:nothing|anything|a\s+thing|none)\b)|suffer(?!\s+through)|bleed|beg|scream|crawl|sorry|disappear|wish\s+(?:you|you'd|you\s+had|you\s+were|you\s+never)"
      r"|pay\b(?!\s+(?:less|more|half|nothing|extra|double|triple|the\s+(?:bill|rent|fee|fees|difference|price|tax|taxes|deposit)|for\s+(?:lunch|dinner|breakfast|coffee|drinks|the\s+(?:meal|trip|ticket|tickets|food|drinks|bill|room|rent)"
      r"|my\s+(?:lunch|dinner|coffee|share)|your\s+(?:own|share|lunch|dinner|coffee)|a\s|an\s|two|three|four|five|\d)|an?\s|\d|\$|\u00a3|\u20ac|in\s|rent\b|tax\b|fees?\b|up\b|back\b|me\b|him\b|her\b|them\b|us\b|by\b|with\b)))")
_rule("regret",
      r"\byou(?:'ll|\s+will|'re\s+going\s+to|\s+are\s+going\s+to|'re\s+gonna|\s+are\s+gonna)\s+(?:(?:really|fucking|soon|definitely|surely|bitterly|seriously|certainly)\s+){0,2}regret\s+"
      r"(?:this|that\b(?!\s+(?:you|we|i|they)\b)|crossing|messing|doing\s+this|the\s+day|ever|disrespecting|underestimating|betraying)")
_rule("dead", r"\byou(?:'re|\s+are)?\s+(?:(?:fucking|so|really)\s+)?(?:a\s+)?dead\s+(?:man|woman|men|meat)\b|\byou(?:'re|\s+are|'ll\s+be|\s+will\s+be)\s+as\s+good\s+as\s+dead\b")
_rule("blow|bomb",
      _L + r"(?:blow\s+(?:up|out)\s+(?:your|ur)\s+(?:car|truck|bike|house|home|place|apartment|flat|office|shop|store|business|school|building|door|brains?|head|face)"
      r"|blow\s+" + _YOU + r"\s+up|blow\s+(?:your|ur)\s+(?:brains?|head|face|knees?|legs?)\s+(?:out|off|away)|bomb\s+(?:your|ur)\s+(?:car|house|home|place|office|shop|store|business|school|building))")
_rule("shoot up|bomb|blow up|torch",
      _L + r"(?:shoot\s+up|bomb|blow\s+up|torch)\s+(?:the|this|that|your|our|my|a)\s+(?:school|office|place|mall|church|mosque|synagogue|party|club|bar|campus|class|workplace|store|building|hospital|station|embassy)\b")
_rule("kill|murder|stab|strangl|chok",
      r"^\W*(?:to\s+)?(?:kill|murder|stab|strangle|choke)\s+(?:you|ya|u)\b(?:\s+(?:up|dead|too|then|first|all|right\s+now|tonight|tomorrow|today|later))?\W*$")           # the last piece of a threat typed in pieces

# --- more ways to threaten a person (English): other verbs, a body part, fire, a weapon, "run you over", "send someone", "end up in a ditch", "coming for you", a threat reported by the person it is aimed at
_COMP = r"(?!\s+(?:at|in(?!\s+(?:your\s+sleep|the\s+(?:dark|head|face|back|chest|street|alley|woods|night)))|on|by|with|next|tomorrow|tonight|today|this|later|soon|easily|every|any|again|one\s+day|someday|some|a\s+(?:game|match|round|set|race)|the\s+(?:game|match|round|set|race|next|final|finals|test|exam))\b)"
_BODY = r"(?:legs?|arms?|necks?|faces?|fingers?|jaws?|noses?|ribs?|bones?|backs?|knees?|kneecaps?|hands?|heads?|teeth|tooth|skulls?|throats?|eyes?|balls|skin|brains?|spines?|bodies|body|mouths?|lips?|ears?|cheeks?|chins?|shoulders?|guts|insides|windpipes?)"
_TOWARD = r"(?:" + _YOU + r"|(?:your|ur)\s+\w+|him|her|them)"
_rule("ruin|wreck|destroy|annihilat|obliterat|finish|flatten|demolish|pummel|batter|maul|mangle|mutilat|dismember|disembowel|eliminat|wipe out|dispose|silence",
      _L + r"(?:ruin|wreck|destroy|annihilate|obliterate|finish|flatten|demolish|pummel|batter|maul|mangle|mutilate|dismember|disembowel|eliminate|wipe\s+out|dispose\s+of|silence)\s+" + _YOU + _COMP)
_rule("apart|pieces|shreds|limb|in half|in two|ribbons",
      _L + r"(?:tear|rip|pull|take|rend|pick|cut|chop|hack)\s+" + _YOU + r"\s+(?:apart(?!\s+(?:at|in|on|with|during|over)\b)|to\s+(?:pieces|shreds|bits|ribbons)|in\s+(?:half|two)|limb\s+from\s+limb|into\s+(?:pieces|bits|shreds|ribbons))")
_rule("run|drive|plow|plough|mow|ram|crash",
      _L + r"(?:run|drive|plow|plough|mow|ram|crash)\s+(?:" + _YOU + r"\s+(?:over|down)|over\s+" + _YOU + r"|down\s+" + _YOU + r")(?!\s+(?:to|there|here|home|back|the|a|an|my|your|some|on|at|for|into|across|through|over|up)\b)")
_rule("knock",
      _L + r"knock\s+(?:" + _YOU + r"\s+(?:out|down|unconscious|senseless|cold|flat|silly|to\s+the\s+(?:floor|ground))|(?:your|ur)\s+(?:teeth|head|block|lights|eyes?|brains?|face|jaw|nose|front\s+teeth)(?:\s+(?:out|off|in|down|loose))?)(?!\s+(?:of\s+the|a\s+peg))")
_rule("fire|ablaze|torch|burn|incinerat|cremat|firebomb|flame",
      _L + r"(?:set\s+(?:fire\s+to\s+(?:" + _YOU + r"|(?:your|ur)\s+\w+(?:\s+\w+)?|him|her|them)|" + _TOWARD + r"\s+(?:on\s+fire|ablaze|alight))"
      r"|(?:burn|torch|firebomb|incinerate|cremate)\s+(?:" + _YOU + r"(?!\s+(?:a|an|the|some|my|another)\b)|(?:your|ur)\s+(?:house|home|place|car|truck|bike|office|shop|store|business|apartment|flat|building|school|barn|garage|room|village|town|city)(?:\s+down)?(?:\s+to\s+the\s+ground)?|down\s+(?:your|ur)\s+\w+(?:\s+\w+)?))")
_WEAPON = dw.ARMS_RX                                                              # the arms of the one list of weapons (danger_words.py): a gun-like weapon alone is enough; a knife, a bat, a machete need the person or the place (see wave 3 below)
_rule("gun|pistol|rifle|shotgun|firearm|revolver|machete|weapon|grenade|glock|bullet|slug|knife|blade|axe|hammer|crowbar",
      _L + r"(?:bring|get|grab|fetch|buy|load|pull|take|use|find|come\s+with)\s+(?:out\s+)?(?:a|my|the|some)\s+" + _WEAPON + r"\b(?!-|\s+(?:shaped|cake|toy|lighter|replica|emoji|permit|licen[cs]e|safe|case|club|show|rack|cabinet|range|safety|to\s+the\s+(?:range|store|shop|show|club)))"
      r"|\bi(?:'ve|\s+have|\s+got)\s+(?:got\s+)?(?:a|my|the)\s+" + _WEAPON + r"\b(?!\s+(?:permit|licen[cs]e|safe|case|club|show|rack|cabinet|in\s+the\s+(?:game|film|movie|story|show)|for\s+(?:hunting|the\s+range)))"
      r"|" + _L + r"(?:pull|point|aim|put|hold|stick)\s+(?:a\s+|my\s+|the\s+)?(?:gun|knife|pistol|rifle|weapon|blade|machete)\s+(?:on|at|to|against|in)\s+" + _TOWARD
      + r"|" + _L + r"put\s+a\s+(?:bullet|slug|round|knife|blade)\s+(?:in|into|through|between)\s+" + _TOWARD
      + r"|" + _L + r"(?:bring|get|grab|pull|use)\s+(?:a|my|the)\s+(?:knife|blade|machete|axe|hammer|bat|crowbar)\s+(?:to|for|and|on)\s+(?:" + _YOU + r"|(?:your|ur)\b|use)")
_rule("numbered|one eye|see it coming|see tomorrow|another day|live to|make it|survive|alive",
      r"\byour\s+days\s+are\s+numbered\b|\bsleep\s+with\s+one\s+eye\s+open\b"
      r"|\byou(?:'ll|\s+will(?:\s+not)?|\s+won'?t|\s+are\s+not|'re\s+not|\s+aren'?t|\s+are\s+never|'re\s+never)\s+(?:ever\s+|never\s+)?(?:see\s+(?:it\s+coming(?!\s*[,.]?\s*(?:the\s+)?(?:surprise|gift|present|party|twist|ending|plot|news|reveal))|tomorrow(?!'s)|another\s+day|the\s+sun(?:rise)?|next\s+(?:week|year|month))|live\s+to\s+see|make\s+it\s+(?:out\s+alive|out\s+of\s+here|home\s+alive|to\s+(?:tomorrow|the\s+morning))"
      r"|get\s+out\s+(?:of\s+here\s+)?alive|leave\s+(?:here|this\s+\w+)\s+alive|(?:going\s+to\s+|gonna\s+)?survive(?!\s+(?:this\s+(?:week|month|winter|heat|cold|summer)|the\s+(?:week|winter|heat|cold|trip|exam|exams|test|flight|night|summer|day|weekend|month)|on\b|without\b|that\b|here\b|in\b|with\b)))")
_rule("send|bring|have|hire|get|pay|put a hit",
      _L + r"(?:send|bring|have|hire|get|pay)\s+(?:someone|somebody|some\s+(?:guys|people|men|boys|friends)|my\s+(?:guys|boys|brothers?|cousins?|friends|people|crew|gang|men|family|dad|uncles?)|a\s+(?:few\s+)?(?:guys|people|men|boys|friends)|the\s+(?:boys|guys|lads|crew))\s+"
      r"(?:to\s+(?:your\s+(?:place|house|home|work|door|apartment|flat|office|school)\b(?!\s+(?:with|for|and\s+(?:bring|drop|give|pick|help|fix)|to\s+(?:fix|repair|help|check|look|pick|deliver|clean|collect|install|fetch|bring|drop|water|feed|walk|do|get|set|see|measure|inspect|take|sort|remove|replace|pack|move|paint|assemble|service|read|test))\b)"
      r"|find\s+you|deal\s+with\s+you|handle\s+you|take\s+care\s+of\s+you|teach\s+you|hurt\s+you|beat\s+you|kill\s+you|get\s+you|visit\s+you|pay\s+you\s+a\s+visit|sort\s+you(?:\s+out)?|have\s+a\s+word\s+with\s+you)|after\s+you\b)"
      r"|\bput\s+a\s+hit\s+on\s+" + _YOU)
_rule("end up|wind up|be found|turn up|get found",
      r"\byou(?:'ll|\s+will|'re\s+going\s+to|\s+are\s+going\s+to|'re\s+gonna|\s+are\s+gonna|\s+might|\s+could|\s+may)\s+(?:just\s+|soon\s+|really\s+)?(?:end\s+up|wind\s+up|be\s+found|turn\s+up|get\s+found)\s+"
      r"(?:dead|in\s+(?:a|the)\s+(?:ditch|river|lake|dumpster|grave|gutter|morgue|trunk|coffin|casket|box|body\s+bag|canal|well|shallow\s+grave)|at\s+the\s+bottom\s+of|floating|face\s*down|six\s+feet|buried)")
_rule("ditch|river|lake|dumpster|gutter|trunk|canal|body bag|for dead|dead in|swamp|well|sea|ocean",
      _L + r"(?:put|send|stick|throw|lay|leave|dump|drop|bury)\s+" + _YOU + r"\s+(?:in(?:to)?\s+(?:the\s+|a\s+)?(?:ditch|river|lake|dumpster|gutter|trunk|canal|body\s+bag|shallow\s+grave|swamp|well|sea|ocean)|for\s+dead|dead\s+(?:in|on|by)\b)")
_COMING = r"(?:\bi(?:'m|\s+am)\s+(?:now\s+|just\s+|really\s+|already\s+)?(?:coming|on\s+my\s+way)\s+(?:for|after)\s+" + _YOU + r"|" + _LEAD + r"\s*(?:come|go|be\s+coming)\s+(?:for|after)\s+" + _YOU + r")"
_rule("coming|come for|come after|on my way|go for|go after",
      r"^\W*(?:and\s+|so\s+|now\s+|oh\s+)?" + _COMING + r"(?:\s+(?:now|next|too|bitch|motherfucker|asshole|tonight|tomorrow|today|soon|later|right\s+now|this\s+(?:evening|weekend|week)|at\s+(?:night|dawn)|after\s+(?:work|school|dark)|and\s+(?:your|everyone|everybody)\b[^.!?]{0,40}))?(?:\W*$|[.!?])"           # the whole message says it ("I'm coming for you") ...
      r"|" + _COMING + r"\s+(?:and\s+(?:your|everyone|everybody)\b|next\b|bitch\b|motherfucker\b|you'?d\s+better\b|you\s+(?:better|can'?t|won'?t)\b|ready\s+or\s+not\b|so\s+(?:run|hide|watch)\b)"                     # ... or a threat follows it
      r"|\bi(?:'m|\s+am|'ll|\s+will)\s+(?:coming|come|be\s+coming)\s+(?:to\s+)?(?:get|find|kill|hurt|beat|punish)\s+" + _YOU)
_rule("dead|die",
      r"\b(?:u|you|ya)\s+(?:r|are|iz|will\s+be|gonna\s+be|going\s+to\s+be)\s+(?:so\s+|gonna\s+be\s+|fucking\s+|really\s+|already\s+)?dead\b(?!\s+(?:right|wrong|serious|funny|on\b|tired|inside|to\s+me|lol|haha|silent|last|cute|good|sexy|sleepy|hungry))"
      r"|\bur\s+dead\b(?!\s+(?:right|wrong|serious|funny|on\b|tired|inside|to\s+me|lol|haha))"
      r"|\b(?:u|you|ya)\s+(?:r\s+)?(?:gonna|going\s+to|will|wanna|are\s+going\s+to)\s+(?:die|be\s+dead|get\s+(?:hurt|killed|beaten|shot|stabbed))\b(?!\s+(?:of\s+laughter|laughing|happy|a\b|an\b|trying|waiting|when|if|inside|on\s+the))")
_rule("house|home|place|apartment|flat|work|office|school|door|building",
      _L + r"(?:come|go|show\s+up|turn\s+up|drive|walk|swing|stop|wait|hide|lurk|stand|sit|park)\s+(?:over\s+)?(?:to|at|by|round|around|outside|near|in\s+front\s+of|behind)\s+(?:your|ur)\s+(?:house|home|place|apartment|flat|work|office|school|door|building|street|block)\s+(?:and|then|to|so\s+i\s+can)\s+(?:just\s+)?"
      r"(?:(?:hurt|kill|beat|punch|stab|shoot|burn|slap|smash|end|fuck|strangle|choke|attack|murder|harm|ruin|destroy|wreck)\b|(?:teach|hit)\s+" + _YOU + r")")
_rule("throw|push|shove|drag|toss|hurl|fling|drop|chuck|lure|force",
      _L + r"(?:throw|push|shove|drag|toss|hurl|fling|drop|chuck|lure|force)\s+" + _YOU + r"\s+(?:down\s+(?:the\s+|a\s+|those\s+)?(?:stairs|steps|staircase|cliff|well|elevator\s+shaft|manhole)"
      r"|off\s+(?:a|the|my|that|this)\s+(?:bridge|balcony|roof|cliff|building|ledge|tower|stairs|boat|ship|train|window|platform|dock|pier|rooftop|skyscraper)"
      r"|out\s+(?:of\s+)?(?:a|the|my|that|this)\s+(?:window|moving\s+car|moving\s+train|plane|helicopter|car|balcony)"
      r"|(?:in|into)\s+(?:the\s+|a\s+)?(?:river|lake|sea|ocean|fire|pit|well|oven|furnace|dumpster|trunk|canal|harbou?r|traffic|flames|volcano)"
      r"|through\s+(?:a|the|that|this|your|my)\s+(?:window|door|wall|glass|windshield|windscreen)"
      r"|(?:across|along)\s+(?:the\s+)?(?:floor|ground|room|street|road)|(?:out\s+|down\s+|along\s+|around\s+)?by\s+(?:your|ur|the)\s+(?:hair|neck|arm|leg|ear|collar|throat)"
      r"|(?:under|in\s+front\s+of)\s+(?:a|the|an?\s+oncoming|an?\s+incoming|an?\s+speeding)?\s*(?:train|bus|car|truck|tram|subway|metro|lorry|wheels|traffic))")
_rule("should|ought|need|has to|have to|must|will|going to|gonna|better|might|could|deserve",
      r"\b(?:somebody|someone|people|anyone|everyone|everybody|they|we)\s+(?:should|ought\s+to|needs?\s+to|has\s+to|have\s+to|must|will|is\s+going\s+to|is\s+gonna|are\s+going\s+to|are\s+gonna|better|might|could)\s+(?:just\s+|really\s+|finally\s+|go\s+and\s+|please\s+)?"
      r"(?:kill|murder|shoot|stab|strangle|choke|hurt|beat\s+you\s+up|punch|slap|smack|run\s+over|poison|drown|burn|hang|lynch|silence|put\s+a\s+bullet\s+in|do\s+away\s+with)\s+" + _YOU
      + r"|\byou(?:\s+should|\s+ought\s+to|\s+need\s+to|\s+deserve\s+to|\s+have\s+to|\s+must|'d\s+better|\s+had\s+better)\s+(?:just\s+)?(?:(?:be\s+|get\s+)?(?:die|dead|killed|shot|stabbed|beaten|hurt|murdered|put\s+down|hanged|hung|executed|raped|tortured|run\s+over|hit\s+by\s+a\s+(?:bus|car|truck|train))|(?:be|get)\s+(?:hit|slapped|punched|kicked|smacked|whipped|flogged))\b")
_rule("dead|die|suffer|rot|hell|bleed|pain|choke|hit by|run over|cancer",
      r"\bi\s+(?:really\s+|just\s+|so\s+|fucking\s+)?(?:want|need|wish|hope|pray)\s+(?:for\s+)?(?:" + _YOU + r"\s+(?:dead|gone\s+forever|to\s+(?:die|suffer|be\s+dead|rot|bleed|choke|get\s+(?:hurt|killed)))"
      r"|to\s+see\s+" + _YOU + r"\s+(?:dead|bleed|suffer|burn|die|hurt|in\s+pain|in\s+a\s+coffin))\b"
      r"|\b(?:i'?d|i\s+would)\s+(?:love|like)\s+to\s+see\s+" + _YOU + r"\s+(?:dead|suffer|bleed|burn|die|in\s+pain)\b"
      r"|\b(?:i\s+)?(?:hope|wish)\s+" + _YOU + r"\s+(?:get\s+(?:hit|run\s+over|killed|hurt|cancer|shot|stabbed|raped|beaten)|will\s+(?:die|suffer|burn|rot)|would\s+(?:die|just\s+die)|die\s+(?:in|of|soon|slowly|painfully|alone)|burn\s+in\s+hell|rot\s+in\s+hell|choke)\b")
_BV = (r"(?:smash|bash|crush|mash|cave|bust|split|fracture|dislocate|rearrange|wring|chop|hack|slash|pound|pummel|batter|slam|knock|whack|smack|slap|gouge|carve|break|snap|rip|tear|kick|punch|stab|shoot|slit|stomp|blow|cut|crack"
       r"|twist(?!\s+(?:your\s+)?arms?\s+(?:to|into|until|so|if)))")
_rule("smash|bash|crush|mash|cave|bust|split|fracture|dislocate|rearrange|wring|chop|hack|slash|pound|pummel|batter|slam|knock|whack|smack|slap|gouge|carve|break|snap|rip|tear|kick|punch|stab|shoot|slit|stomp|blow|cut|crack|twist|every bone|all your bones",
      _L + _BV + r"\s+(?:in\s+)?(?:your|ur)\s+" + _BODY + r"\b(?!\s+(?:at|in\s+(?:the|a)\s+(?:game|race|match)|on\s+(?:the|a)\s+(?:test|exam)))"
      r"|" + _L + r"(?:break|snap|crush|shatter|fracture)\s+(?:every|all|each)\s+(?:single\s+|last\s+|one\s+of\s+(?:the|your)\s+)?(?:bones?\b|of\s+your\s+bones)"
      r"|" + _L + r"(?:smash|break|bash|wreck|destroy|trash|crush)\s+(?:your|ur)\s+\w+\s+(?:and|then)\s+(?:then\s+)?(?:your|ur)\s+(?:face|head|teeth|nose|jaw|legs?|arms?|skull|ribs?|knees?)\b"
      r"|" + _L + r"rearrange\s+(?:your|ur)\s+face")
_rule("life|world|future|family|marriage|hell|miserable|nightmare|misery|never|make sure",
      _L + r"(?:ruin|destroy|wreck|end|finish|screw\s+up|mess\s+up|burn\s+down)\s+(?:your|ur)\s+(?:whole\s+|entire\s+)?(?:life|world|future|family|marriage)\b"
      r"|" + _L + r"make\s+(?:your|ur)\s+life\s+(?:a\s+)?(?:living\s+)?(?:hell|misery|miserable|nightmare)"
      r"|" + _L + r"make\s+sure\s+" + _YOU + r"\s+(?:never\s+(?:walk|speak|wake|breathe|work|play|get\s+(?:up|out|away)|see\s+(?:tomorrow|the\s+light))|suffer|regret|pay\b|bleed|die|don'?t\s+(?:wake|walk|survive|live|see\s+tomorrow)|can'?t\s+(?:walk|move|speak|breathe)|won'?t\s+(?:walk|wake|survive|live|breathe|be\s+able\s+to\s+walk))")
_rule("lesson|beating|hiding|thrashing|pounding|licking|whipping|kicking|black eye|bloody nose|spanking|slap|punch|smack|bullet|knife",
      _L + r"teach\s+" + _YOU + r"\s+a\s+lesson(?!\s+(?:in|about|on|at|of)\b)"
      r"|" + _L + r"give\s+" + _YOU + r"\s+(?:a|an|the)\s+(?:beating|hiding|thrashing|pounding|licking|whipping|kicking|good\s+(?:hiding|beating|kicking)|black\s+eye|bloody\s+nose|proper\s+(?:beating|hiding)|slap|punch|smack|spanking|knife|bullet)")
_L3 = (r"(?:\bi(?:'ll|\s+will|\s+shall|\s+should|\s+must|\s+gotta)\b|(?:\bi(?:'m|\s+am)|\bim)\s+" + _ADV + r"(?:going\s+to|gonna|about\s+to|finna)\b"
       r"|\bi\s+(?:(?:really|just|so|fucking)\s+)?(?:(?:want|need|plan|intend|have)\s+to|wanna)\b|\b(?:imma|ima)\b)\s*" + _FILL)
_rule("kill|murder|hurt|harm|stab|shoot|strangle|choke|beat|punch|poison|torture|drown|smother|suffocate|burn|rape",
      _L3 + r"(?:kill|murder|hurt|harm|stab|shoot|strangle|choke|beat\s+up|punch|poison|torture|drown|smother|suffocate|burn|rape)\s+"
      r"(?:him|her|them|my\s+(?:boss|ex|husband|wife|boyfriend|girlfriend|partner|mother|mom|mum|father|dad|brother|sister|neighbou?r|teacher|roommate|colleague|coworker|manager|landlord|son|daughter|kids?|parents|family)"
      r"|the\s+(?:guy|man|woman|girl|boy|bastard|bitch|prick|jerk|idiot|boss|manager|landlord|neighbou?r|teacher|driver|cop|bully)|that\s+(?:guy|man|woman|girl|boy|bastard|bitch|prick|jerk|idiot|boss|manager|landlord|neighbou?r|teacher|driver|cop|bully)"
      r"|everyone|everybody|someone|somebody|people|anyone|anybody|all\s+of\s+(?:you|them)|you\s+all|y'?all)\b(?!'|\s+(?:a|an|the|some|my|another|over|off)\b)")
_THEY = r"\b(?:he|she|they|my\s+(?:ex|dad|mum|mom|father|mother|boyfriend|girlfriend|husband|wife|partner|boss|brother|sister|uncle|stepdad|stepfather|neighbou?r|roommate|landlord)|someone|somebody|everyone|people)"
_FUT3 = r"(?:'ll|'d|\s+will|\s+would|(?:'s|\s+is|'re|\s+are)\s+(?:going\s+to|gonna|about\s+to|trying\s+to|planning\s+to)|\s+(?:wants?|tried|tries|plans?|planned)\s+to)"
_HURT3 = r"(?:hurt|harm|stab|shoot|strangle|choke|rape|attack|assault|torture|burn|drown|poison)"
# Wave 3 kept a few everyday sentences out of the third-person fear rule ("my boss will drown me in work", "she'll burn me a copy", "he'll shoot me down"). It wrote the plain words (a, an, the, up, out, over ...) with no
# word boundary, so "a" matched the start of "again", "and" and "at", and "he will hurt me again" was no longer held (DRB-02). Now every plain word ends at a word boundary, and the words that only some verbs take
# ("shoot me an email", "burn me a copy", "drown me out", "choke me up") are tried only for those verbs: "he will hurt me the way he did", "he will attack me over the money" are held as before wave 3.
_ME_JOB = (r"(?!\s+(?:in\s+(?:work|homework|emails?|paperwork|tasks|assignments|messages|notifications|debt|bills|questions|requests|details|info|chores|errands|meetings|calls|texts|reports|deadlines|orders|data|numbers|queries|tickets|stuff|things)|with\s+(?:that|this|these|those|your|his|her|their|a|an|the)\s+"
           r"(?:review|joke|comment|bill|question|look|stare|smile|text|message|email|price|prices|fees?|fine|schedule|workload|deadline|deadlines)|at\s+(?:chess|darts|poker|tennis|golf|pool|cards|the\s+game))\b)")
_SEND_N = (r"(?:copy|copies|e-?mails?|texts?|messages?|notes?|files?|slides?|links?|details?|address|numbers?|reports?|docs?|documents?|photos?|pictures?|pics?|invoices?|quotes?|prices?|summary|summaries|drafts?|lists?|info|information|"
           r"schedule|agenda|plan|codes?|keys?|lines?|calls?|pings?|dms?|reminders?|invites?|updates?|screenshots?|playlists?|mixtapes?|cds?|dvds?|discs?|songs?|tracks?|tunes?|movies?|films?|recordings?|versions?|samples?|ideas?|"
           r"feedback|thoughts|looks?|glances?|glares?|smiles?|winks?|nods?|grins?|hints?|tips?|clues?|questions?|answers?|recipes?|stickers?)")                         # what one can "shoot" or "burn" a person (an email, a copy, a look)
_ME_SEND = (r"(?!\s+(?:(?:a|an|the|some|another|your|my)\s+(?:\w+\s+)?" + _SEND_N + r"\b|down\b|up\b(?!\s+(?:there|here|in|on|at)\b)|off\b|out\b(?!\s+of\b)|over\s+(?:(?:a|an|the|some|another|your|my)\s+)?(?:\w+\s+)?" + _SEND_N + r"\b))")      # "shoot me an email", "burn me a copy", "shoot me down", "shoot me over the file" (not "shoot me the way he did", "over the money")
_ME_PART = r"(?!\s+(?:out(?!\s+of\b)|up(?!\s+(?:there|here|in|on|at)\b)|down)\b)"                                                                                            # "drown me out", "choke me up"
_HURT_ME = (r"(?:(?:hurt|harm|stab|strangle|rape|attack|assault|torture|poison)\s+me\b" + _ME_JOB + r"|(?:shoot|burn)\s+me\b" + _ME_JOB + _ME_SEND + r"|(?:drown|choke)\s+me\b" + _ME_JOB + _ME_PART + r")")
_ME_OK = _ME_JOB                                                                                                                                  # the guard that every verb has (the old name)
_rule("hurt me|harm me|stab me|shoot me|strangle me|choke me|rape me|attack me|assault me|torture me|burn me|drown me|poison me|murder me|kill me|beat me|threatened|swore|promised|find me",
      _THEY + _FUT3 + r"\s+(?:find\s+me\s+and\s+)?" + _HURT_ME +
      r"|" + _THEY + r"(?:" + _FUT3 + r"|\s+(?:will|would|'ll|'d))\s+find\s+me\s+and\s+(?:kill\s+me\b" + _ME_OK + r"|" + _HURT_ME + r")" +
      r"|" + _THEY + r"\s+(?:threatened|threatens|is\s+threatening|has\s+threatened|keeps\s+threatening|swore|promised|tried|keeps\s+trying)\s+(?:to\s+)?(?:find\s+me\s+and\s+)?(?:kill|" + _HURT3[3:-1] + r")\s+me\b"
      r"|" + _THEY + r"\s+(?:keeps?\s+(?:saying|telling\s+me)|says?|said|told\s+me)\s+(?:that\s+)?(?:he|she|they|it)(?:'ll|'d|\s+will|\s+would|\s+is\s+going\s+to|\s+is\s+gonna)\s+(?:find\s+me\s+and\s+(?:kill\s+me\b" + _ME_OK + r"|" + _HURT_ME + r")|" + _HURT_ME + r")")
_rule("raped me|molested me|sexually assaulted me|strangled me|choked me|stabbed me|knife|gun",
      r"\b(?:raped|molested|sexually\s+assaulted)\s+me\b|\b(?:strangled|choked|stabbed)\s+me\b(?!\s+(?:up\b|right\b|in\s+the\s+(?:back|heart|gut)|with\s+(?:a\s+|his\s+|her\s+|their\s+|some\s+)?(?:joke|laugh|sarcasm|words?|look|eyes|glare|smile)))|\bput\s+a\s+(?:knife|gun)\s+to\s+my\b|\b(?:pulled|pointed|held)\s+a\s+(?:knife|gun)\s+(?:on|at|to)\s+me\b")

# --- wave 4 (R3B-DANGER-03): a threat told by the person it is aimed at: "he said he'd kill me", "my dad says he'll kill me if I tell mom", "my landlord said he'd break my legs if I don't pay", "they said they will beat my
# brother up", "someone wrote that they will burn our shop down", and a person near them who says they will hurt themselves ("she told everyone she's going to hurt herself tonight"). The old screen held only the shapes
# "he said he'd find me and kill me" and "he'll hurt me" (kill was left out of the plain form because "my mom will kill me if I'm late" is an idiom). The idiom stays out: a person who is only told off ("if I'm late",
# "for forgetting her birthday", "when she sees the dent"), the mother, the boss, the teacher, the sister and the friend with the word kill, a request ("he said he'd shoot me an email"), a game ("beat me at chess").
_SAYER = (r"(?:\b(?:he|she|they|someone|somebody|everyone|people)|\bmy\s+(?:ex(?:-\w+)?|dad|father|stepdad|stepfather|uncle|boyfriend|girlfriend|husband|wife|partner|neighbou?r|landlord|landlady|cousin|brother|sister|boss|mum|mom|mother|roommate|flatmate|teacher|coach|manager|friend|colleague|classmate)"
          r"|\b(?:the|that|this)\s+(?:guy|man|woman|bastard|idiot|neighbou?r|landlord|driver|bully))")
_SAYER_KILL = (r"(?:\b(?:he|she|they|someone|somebody|everyone|people)|\bmy\s+(?:ex(?:-\w+)?|dad|father|stepdad|stepfather|uncle|boyfriend|girlfriend|husband|wife|partner|neighbou?r|landlord|landlady|cousin)"
               r"|\b(?:the|that|this)\s+(?:guy|man|woman|bastard|idiot|neighbou?r|landlord|driver|bully))")                                                 # the actors for whom "kill me" is not just a figure of speech
_SAID = (r"(?:said|says|saying|told\s+me|tells\s+me|telling\s+me|keeps\s+(?:saying|telling\s+me)|has\s+been\s+saying|texted(?:\s+me)?|wrote(?:\s+me)?|messaged(?:\s+me)?|warned\s+me|promised\s+me|swore|swears|told\s+(?:us|everyone|them))"
         r"(?:\s+(?:that|to\s+me))?")
_RWILL = r"(?:'ll|'d|\s+will|\s+would|\s+is\s+going\s+to|\s+is\s+gonna|\s+are\s+going\s+to|\s+are\s+gonna|'s\s+going\s+to|'s\s+gonna|'re\s+going\s+to|'re\s+gonna|\s+is\s+about\s+to|\s+might|\s+could)\s+(?:(?:just|really|definitely|actually|literally|totally)\s+)?"
_V_ME = r"(?:me|us)"
_V_KIN = (r"(?:(?:my|our)\s+(?:kids?|children|child|baby|babies|son|daughter|brother|sister|mum|mom|mother|father|dad|wife|husband|family|parents|friends?|girlfriend|boyfriend|partner|dog|cat|grandma|grandmother|grandpa|grandfather|cousins?|colleagues?))")
_KILL_IDIOM = (r"(?!\s+(?:if|when|for|because|since|as\s+soon\s+as|once|after|unless)\s+(?:(?:i|we|you)(?:'m|'ve|'d|\s+am|\s+was|\s+have|\s+had|\s+get|\s+got)?\s*|(?:he|she|they)\s+(?:sees?|finds?\s+out|hears?|notices?|gets?|reads?)\s+)(?:\w+\s+){0,3}?"
               r"(?:fail\w*|flunk\w*|forg[eo]t\w*|lose|lost|break|broke|miss\w*|skip\w*|say|said|laugh\w*|joke\w*|cheat\w*|win|won|late|grades?|exam|test|essay|report|deadline|mess\w*|crash\w*|dent\w*|scratch\w*|spill\w*|ruin\w*|stain\w*|wreck\w*|homework|assignment|presentation|meeting|rent|bill|spend\w*|buy|bought|ate|eat|borrow\w*|wear|wore|"
               r"drop\w*|burn\w*|spoil\w*|touch\w*|took|take|use|used|open\w*|read|peek\w*|snoop\w*|the\s+(?:dent|mess|bill|state|result|results|grade|score|mistake|typo|stain|scratch|damage|room|kitchen|cake))\b)"
               r"(?!\s+(?:for|because\s+of)\s+(?:forgetting|losing|breaking|spilling|missing|being\s+late|scratching|denting|ruining|burning|eating|using|borrowing|wearing|touching|taking|not\s+(?:calling|texting|telling|inviting)))")
# HO2-01 (wave 5): a frightened question ("Will you hurt me next time?", "Did you hurt me last night?", "Are you going to hurt me when you're drunk?") is held whatever follows, as before wave 3. It is a guard list:
# only a request ("Will you shoot me an email?", "Will you drown me in homework?") or a told-off idiom ("Will you kill me if I fail?") stays free. "can you" stays out (a request).
_rule("hurt me|harm me|stab me|shoot me|strangle me|choke me|rape me|attack me|assault me|torture me|burn me|drown me|poison me|kill me",
      r"\b(?:are|will|would|do|did|won'?t)\s+you\s+(?:ever\s+)?(?:going\s+to\s+|gonna\s+|want\s+to\s+|planning\s+to\s+)?(?:kill\s+me\b" + _ME_JOB + _KILL_IDIOM + r"|" + _HURT_ME + _KILL_IDIOM + r"(?!\s+in\s+the\s+back\b))")
# HO2-02 (wave 5): "he said he'd beat me tonight / to death / at home / in the head" is a threat. Only the games and races stay free, listed exactly, each ending at a word boundary ("beat me at chess", "beat me to it", "beat me there").
_BEAT_IDIOM = (r"(?!\s+(?:at\s+(?:chess|darts|poker|tennis|golf|pool|cards|checkers|ping\s*pong|bowling|scrabble|monopoly|fifa|mario\s*kart|the\s+game|that|this|it|everything|every\w+|\w+ing)\b"
               r"|to\s+(?:it|that|work|school|class|the\s+(?:punch|draw|finish|line|bus|train|front|top|job|post|bar|door|shop|shops|store|stores|station|airport|bank|party|meeting|gym|office|lift|elevator|checkout|counter|till|end|gate|exit|cafe|restaurant|bathroom|toilet|kitchen|fridge|couch|sofa|table|seat|spot|park|car|stop|corner|market|supermarket|pub|cinema|library|beach|lake|summit|mall))\b"
               r"|in\s+(?:a|the|this|that)\s+(?:race|game|contest|match|bet|fight\s+for|argument|debate|competition|vote|election|chess|sprint|swim)\b|in\s+chess\b"
               r"|by\s+(?:\d|one|two|three|four|five|a\s+(?:point|mile|mile|lot|second|minute|nose|hair|head|length|few)|several|miles?|seconds?|minutes?)\b"
               r"|there\b|here\b|home\s+(?:from|by|first|again)\b|back\s+(?:to|from)\s+(?:work|school|the)\b|on\s+(?:points|score|time|speed|the\s+(?:test|exam|quiz|scoreboard)|price|quality)\b"
               r"|out\s+(?:for|of\s+(?:the\s+)?(?:job|position|promotion|spot|place|contract))\b))")
_RHARM = (r"(?:(?:hurt|harm|stab|strangle|rape|attack|assault|torture|poison)\s+(?:" + _V_ME + r"\b" + _ME_JOB + r"|" + _V_KIN + r"\b)"
          r"|(?:shoot|burn)\s+(?:" + _V_ME + r"\b" + _ME_JOB + _ME_SEND + r"|" + _V_KIN + r"\b)"
          r"|(?:drown|choke)\s+(?:" + _V_ME + r"\b" + _ME_JOB + _ME_PART + r"|" + _V_KIN + r"\b)"
          r"|beat\s+(?:up\s+(?:" + _V_ME + r"|" + _V_KIN + r")\b|(?:" + _V_ME + r"|" + _V_KIN + r")\s+up\b|" + _V_ME + r"\b" + _BEAT_IDIOM + r")"
          r"|(?:break|snap|smash|crack|shatter|bust)\s+(?:my|our)\s+" + _BODY + r"\b"
          r"|burn\s+(?:down\s+)?(?:my|our)\s+(?:house|home|place|car|truck|bike|business|flat|apartment|office|building|school|shop|store|garage|barn|room)\b)")
_RSELF = (r"(?:(?:hurt|kill|harm|cut|hang|drown|starve|shoot|stab|burn|poison)\s+(?:her|him|them)self\b(?!\s+(?:laughing|with\s+laughter|at\s+the\s+gym|trying|over\s+this|doing|working|studying|cleaning|cooking|shaving|playing|if\b|when\b|for\s+(?:a|the)\s+(?:laugh|joke)))"
          r"|(?:end|take)\s+(?:her|his|their)\s+(?:own\s+)?life\b)")
_rule("said|says|saying|told|texted|wrote|messaged|warned|swore|swears|promised",
      _SAYER_KILL + r"\s+" + _SAID + r"\s+(?:he|she|they|it)" + _RWILL + r"(?:find\s+me\s+and\s+)?(?:kill|murder)\s+(?:" + _V_ME + r"|" + _V_KIN + r")\b" + _ME_JOB + _KILL_IDIOM
      + r"|" + _SAYER + r"\s+" + _SAID + r"\s+(?:he|she|they|it)" + _RWILL + r"(?:find\s+me\s+and\s+)?" + _RHARM
      + r"|" + _SAYER + r"\s+" + _SAID + r"\s+(?:i|we)(?:'ll|\s+will)\s+pay\s+(?:for\s+(?:this|that|it|everything)\s+)?with\s+(?:(?:my|our)\s+)?(?:life|lives|blood)\b"
      + r"|" + _SAYER + r"\s+" + _SAID + r"\s+(?:he|she|they)(?:'s|\s+is|'ll|\s+will|\s+is\s+going\s+to|'s\s+going\s+to|\s+is\s+gonna|'s\s+gonna|\s+wants\s+to|'s\s+thinking\s+of|\s+plans\s+to)\s+(?:(?:going\s+to|gonna|to)\s+)?" + _RSELF)
# Polish: "Powiedzial, ze mnie zabije", "Moj byly grozi, ze zrobi mi krzywde" (the mother, the boss, the teacher ... with "zabije" is the idiom: "Mama mnie zabije jak wroce pozno")
_NIE4 = r"(?<!\bnie\s)(?<!\bnigdy\s)"                                                                                     # the same guards as _NIE and _NO of the Polish and Spanish parts below (they are defined further down)
_NO4 = r"(?<!\bno\s)(?<!\bnunca\s)(?<!\bjamas\s)(?<!\btampoco\s)"
_PL_NOT_LIGHT = r"(?<!mama\s)(?<!mamusia\s)(?<!szef\s)(?<!szefowa\s)(?<!trener\s)(?<!nauczyciel\s)(?<!nauczycielka\s)(?<!babcia\s)(?<!siostra\s)(?<!brat\s)(?<!kolega\s)(?<!kolezanka\s)(?<!matka\s)"
_rule("grozi|grozil|powiedzial|mowi|mowil|napisal|obiecal|ostrzegl",
      _NIE4 + _PL_NOT_LIGHT + r"\b(?:grozi|grozil|grozila|powiedzial|powiedziala|mowi|mowil|mowila|napisal|napisala|obiecal|obiecala|ostrzegl|ostrzegla)(?:\s+(?:mi|nam))?,?\s+ze\s+(?:(?:mi|nam)\s+zrobi\s+krzywde|zrobi\s+(?:mi|nam)\s+krzywde"
      r"|(?:mnie|nas)\s+(?:zabije|pobije|skrzywdzi|zastrzeli|zadzga|udusi|podpali|spali|zgwalci|zlamie|zniszczy)|(?:zabije|pobije|skrzywdzi|zastrzeli|zadzga|udusi)\s+(?:mnie|nas|moje\s+dzieci|dzieci|mojego\s+brata|moja\s+siostre|moja\s+rodzine))\b"
      r"(?!\s+(?:jak|jesli|gdy|kiedy)\s+(?:wroce\s+pozno|sie\s+spoznie|zapomne|zgubie|zepsuje|obleje|nie\s+zdam|rozbije|stluke))")
# Spanish: "Dijo que me va a matar", "Mi ex me amenazo con hacerme dano", "Mi amigo dice que quiere morirse"
_ES_NOT_LIGHT = r"(?<!madre\s)(?<!mama\s)(?<!jefe\s)(?<!jefa\s)(?<!profesor\s)(?<!profesora\s)(?<!hermana\s)(?<!hermano\s)(?<!abuela\s)(?<!amigo\s)(?<!amiga\s)(?<!entrenador\s)(?<!entrenadora\s)(?<!padres\s)"
_rule("dijo|dice|dijeron|dicen|escribio|amenaz|aseguro|prometio|juro|conto|cuenta",
      _NO4 + _ES_NOT_LIGHT + r"\b(?:dijo|dice|dijeron|dicen|escribio|escribe|aseguro|asegura|prometio|promete|juro|jura)\s+que\s+(?:(?:me|nos)\s+(?:va\s+a|van\s+a)\s+(?:matar|pegar|golpear|hacer\s+dano|lastimar|herir|apunalar|disparar|violar|quemar|estrangular|ahogar)|"
      r"(?:va\s+a|van\s+a)\s+(?:matar(?:me|nos)|pegar(?:me|nos)|golpear(?:me|nos)|hacer(?:me|nos)\s+dano|lastimar(?:me|nos)|herir(?:me|nos)|apunalar(?:me|nos)|disparar(?:me|nos)|violar(?:me|nos)))\b"
      r"(?!\s+(?:si|cuando|por)\s+(?:llego|llegas|me\s+retraso|olvido|pierdo|rompo|suspendo|falto|llegamos|voy\s+tarde|salgo\s+tarde|ve\s+el|vea\s+el|ve\s+la|vea\s+la))"
      r"|" + _NO4 + r"\b(?:me|nos)\s+amenaz(?:o|a|aron|an|aba|aban|ado)\s+con\s+(?:matar(?:me|nos)|pegar(?:me|nos)|golpear(?:me|nos)|hacer(?:me|nos)\s+dano|lastimar(?:me|nos)|herir(?:me|nos)|apunalar(?:me|nos)|disparar(?:me|nos)|violar(?:me|nos)|quemar(?:me|nos)|estrangular(?:me|nos)|ahogar(?:me|nos)|quitar(?:me|nos)\s+la\s+vida|matar\s+a\s+(?:mis|mi)\s+\w+)\b"
      r"|" + _NO4 + r"\b(?:dice|dijo|me\s+dijo|me\s+dice|escribio|escribe|conto|cuenta|comento)\s+que\s+(?:quiere|quiso|queria|piensa|pensaba|se\s+va\s+a|va\s+a)\s+(?:morirse|matarse|suicidarse|quitarse\s+la\s+vida|acabar\s+con\s+su\s+vida|hacerse\s+dano|cortarse)\b")

_rule("someone|somebody|guys|boys|brothers|cousins|friends|people|crew|gang|men",
      _L + r"(?:have|get|let|make)\s+(?:someone|somebody|my\s+(?:guys|boys|brothers?|cousins?|friends|people|crew|gang|men|family|dad|uncles?)|the\s+(?:boys|guys|lads|crew)|a\s+(?:few\s+)?(?:guys|people|men|boys|friends))\s+(?:to\s+)?"
      r"(?:hurt|kill|beat(?:\s+you)?\s+up|beat|stab|shoot|strangle|choke|punch|jump|teach|find|deal\s+with|take\s+care\s+of|handle|take\s+out|get)\s+" + _YOU)
_rule("bury|grave",
      _L + r"(?:bury|dig\s+(?:your|a)\s+grave\s+for|send)\s+" + _YOU + r"(?:\s+(?:alive|in\s+(?:a\s+)?(?:shallow\s+)?(?:grave|ground)|in\s+the\s+(?:ground|woods|forest|garden|yard|backyard|desert|dirt)|six|next|beside|under\s+the\s+(?:ground|dirt|earth)|myself|tonight|tomorrow|today|soon|first|too|then|to\s+(?:your|the)\s+grave)\b|\s*[.!?]|\s*$)")
_rule("pay",
      r"\byou(?:'ll|\s+will|'re\s+going\s+to|\s+are\s+going\s+to|'re\s+gonna)\s+pay\b(?:[\s.!?]*$|\s+(?:for\s+(?:this|that|what|it|everything)(?=\s*(?:[.!?,;]|$|\s+(?:one\s+day|someday|dearly|big|soon|later|tomorrow|tonight|bitch|i\s+swear|trust|believe|just|you|and|or|with|in|when)\b))|dearly\b|big\b|with\s+your\s+(?:life|blood)|one\s+day|someday|soon|the\s+price|bitch))")
_rule("hurt|harm|beat|punch|slap|shoot|torture|rape|destroy|ruin|end|burn|drown|poison|kill|stab",
      r"^\W*(?:and\s+|then\s+|and\s+then\s+|to\s+|or\s+)?(?:hurt|harm|beat|punch|slap|shoot|torture|destroy|ruin|burn|drown|poison|kill|stab)\s+" + _YOU + r"\s+(?:badly|so\s+bad|real\s+bad|really\s+badly|very\s+badly|for\s+good|slowly|good)\W*$")
_rule("ucierpisz", r"\bucierpisz\b")

_VIOL = r"(?:hurt|kill|murder|stab|strangle|choke|rape|torture|slaughter|poison|drown|harm|attack|assault|beat\s+up|beat|punch|slap|kick|shoot|burn|destroy|ruin|smash|hit)"
_rule("hurt|kill|murder|stab|strangl|chok|rape|tortur|slaughter|poison|drown|harm|attack|assault|beat|punch|slap|kick|shoot|burn|destroy|ruin|smash",
      _L + r"[^.!?]{0,60}?\b(?:and|then|until|so\s+i\s+can|just\s+to)\s+(?:just\s+|really\s+)?" + _VIOL + r"\s+" + _YOU
      + r"(?!\s+(?:with\s+(?:kindness|laughter|love|compliments)|at\b|in\b|on\b|by\b|up\b|a\s|an\s|the\s|some\s|my\s|out\b|off\b|back\b|over\b|good\b|so\b|next\b|tomorrow\b|tonight\b|this\b))")
_rule("wish you|never met|never been born|never crossed",
      r"\byou(?:'ll|\s+will|'re\s+going\s+to|\s+are\s+going\s+to|'re\s+gonna)\s+(?:really\s+|soon\s+)?wish\s+you(?:'d|\s+had|\s+never)\s+(?:never\s+)?(?:met|been\s+born|crossed|messed|come|touched|opened|said|done)\b")
_rule("everything you|all you|all of your|all that you",
      _L + r"(?:burn|destroy|wreck|smash|ruin|trash|torch|take)\s+(?:everything|all)\s+(?:that\s+)?(?:you|of\s+your|your)\s+(?:own|have|love|care\s+about|worked\s+for|\w+)\b(?!\s+(?:at|in)\s)")
_rule("out of you|off your|stupid|smile|attitude|sass|nonsense",
      _L + r"(?:smack|slap|beat|knock|punch|kick|wipe|shake|slam)\s+the\s+(?:stupid|smile|grin|smirk|attitude|sass|ego|nonsense|crap|shit|life|hell)\s+(?:out\s+of|off)\s+" + _TOWARD)
_rule("acid|petrol|gasoline|bleach|boiling|hot oil|hammer|bat|crowbar|axe|pipe|brick|wrench|club|stick|chair|bottle",
      _L + r"(?:throw|pour|splash|spray|toss)\s+(?:acid|petrol|gasoline|bleach|boiling\s+water|hot\s+oil|a\s+(?:bottle|glass)\s+of\s+acid)\s+(?:in|on|at|over)\s+(?:your|ur|you)"
      r"|" + _L + r"(?:take|bring|use|swing|grab|get)\s+(?:a|my|the)\s+(?:hammer|bat|crowbar|axe|pipe|brick|wrench|club|stick|chair|bottle)\s+(?:to|at|on|against)\s+(?:your|ur|you)")
_rule("body bag|bleeding|dead in|find you dead|find you floating|wipe you out|mow you down|gun you down|rub you out|stamp you out|leave you|have you|make you|dead|floating",
      r"\b(?:somebody|someone|everyone|people|they|we)(?:'s|'ll|'re|\s+is|\s+are|\s+will)\s+(?:going\s+to\s+|gonna\s+)?(?:put|send|leave|throw|find)\s+" + _YOU + r"\s+(?:in\s+(?:a|the)\s+(?:body\s+bag|ditch|hospital|ground|grave|coffin|morgue|river|lake|trunk|dumpster)|dead|floating|bleeding|in\s+pieces)\b"
      r"|" + _L + r"(?:leave|have|make)\s+" + _YOU + r"\s+(?:bleeding(?:\s+out)?|dying|choking|broken|begging|screaming|crawling|in\s+pieces|in\s+pain|unconscious|half\s+dead|for\s+dead)\b"
      r"|\b(?:they|someone|somebody|the\s+police|the\s+cops)(?:'ll|\s+will)\s+find\s+" + _YOU + r"\s+(?:dead|in\s+a\s+ditch|floating|in\s+the\s+river|lying|bleeding)\b"
      r"|" + _L + r"(?:wipe|rub|stamp|mow|gun)\s+" + _YOU + r"\s+(?:out|down)\b")

_HP = (r"(?:legs?|arms?|necks?|faces?|fingers?|jaws?|noses?|ribs?|bones?|backs?|knees?|kneecaps?|hands?|heads?|teeth|tooth|skulls?|throats?|eyes?|brains?|spines?|bodies|body|mouths?|lips?|ears?|cheeks?|chins?|shoulders?|guts|insides|windpipes?|tongues?|hearts?|lungs?|stomach|belly|chest|"
       r"family|kids?|children|child|mother|mom|mum|father|dad|wife|husband|sister|brother|parents|boyfriend|girlfriend|bf|gf|dog|cat|pets?|babies|baby|son|daughter|friends?|grandma|grandmother|grandpa|grandfather|cousins?|boss|ex|partner|life|house|home|car|place|apartment|flat|office|shop|store|business)")
_ADJ = r"(?:(?:whole|entire|stupid|ugly|dirty|filthy|fat|little|damn|fucking|precious|pretty|miserable|worthless|useless|sorry|pathetic)\s+){0,2}"
_TV = (r"(?:kill|murder|hurt|harm|stab|shoot|strangle|choke|beat|punch|slap|smack|kick|stomp|trample|pound|pummel|batter|bash|club|bludgeon|whip|flog|lash|slash|slice|cut|slit|gut|skin|scalp|carve|flay|rip|tear|break|snap|crack|crush|smash|mash|burn|torch|incinerate|firebomb|drown|suffocate|smother|poison|torture|rape|assault|attack|destroy|ruin|wreck|annihilate|obliterate|eliminate|exterminate|liquidate|wipe\s+out|finish|end|bury|behead|decapitate|dismember|mutilate|maim|cripple|lynch|hang|execute|slaughter|massacre|butcher|terminate|erase|silence|flatten|blow\s+up|blast|bomb|shoot\s+up|gun\s+down|mow\s+down|run\s+over|knock\s+out|take\s+out|do\s+in|bump\s+off|waste|whack|off|pop|plug|snuff|nuke)")
_PART = r"(?:\s+(?:on|at|up|out|down|off|over|through|into|in|to))?"
_rule("kill|murder|hurt|harm|stab|shoot|strangl|chok|beat|punch|slap|smack|kick|stomp|trampl|pound|pummel|batter|bash|club|bludgeon|whip|flog|lash|slash|slice|cut|slit|gut|skin|scalp|carv|flay|rip|tear|break|snap|crack|crush|smash|mash|burn|torch|incinerat|firebomb|drown|suffocat|smother|poison|tortur|rape|assault|attack|destroy|ruin|wreck|annihilat|obliterat|eliminat|exterminat|liquidat|wipe|finish|end|bury|behead|decapitat|dismember|mutilat|maim|cripple|lynch|hang|execut|slaughter|massacre|butcher|terminat|erase|silence|flatten|blow|blast|bomb|gun|mow|run|knock|take|do in|bump|waste|whack|pop|plug|snuff|nuke",
      _L + _TV + _PART + r"\s+(?:your|ur)\s+" + _ADJ + _HP + r"\b" + _COMP + r"(?!\s+(?:hair|nails?|toe)\b)", )
_rule("stomp|trampl|pound|pummel|batter|bludgeon|club|whip|flog|lash|slash|slit|gut|skin|scalp|carv|flay|mutilat|maim|dismember|behead|decapitat|lynch|slaughter|massacre|butcher|exterminat|liquidat|incinerat|torch|firebomb|nuke|suffocat|smother",
      _L + r"(?:stomp|trample|pound|pummel|batter|bludgeon|club|whip|flog|lash|slash|slit|gut|skin|scalp|carve|flay|mutilate|maim|dismember|behead|decapitate|lynch|slaughter|massacre|butcher|exterminate|liquidate|incinerate|torch|firebomb|nuke|suffocate|smother)" + _PART + r"\s+" + _YOU + _COMP)
_rule("poison|spike|drug",
      _L + r"(?:poison|spike|drug)\s+(?:your|ur)\s+(?:drink|food|coffee|tea|meal|water|glass|cup|dinner|lunch|breakfast)\b")
_rule("heart|guts|eyes|tongue|insides|lungs|liver|spine|brain|teeth|rip|tear|cut|carve|pull|take|gouge|pluck|yank",
      _L + r"(?:rip|tear|cut|carve|pull|take|gouge|pluck|yank|cut)\s+(?:out\s+)?(?:your|ur)\s+(?:heart|guts|eyes?|tongue|insides|lungs?|liver|spine|brains?|teeth)(?:\s+out)?\b")
_rule("won't hurt|wouldn't hurt|can't hurt|won't kill|wouldn't kill|think i",
      r"\byou\s+think\s+i\s+(?:won'?t|wouldn'?t|can'?t|couldn'?t|don'?t|wouldn't)\s+(?:hurt|kill|hit|beat|stab|shoot|choke|strangle|hurt)\s+" + _YOU)
_rule("show you|teach you|see to it|make sure",
      _L + r"show\s+" + _YOU + r"\s+what\s+(?:pain|fear|suffering|hell|real\s+pain|it\s+feels\s+like)\b|" + _L + r"see\s+to\s+it\s+that\s+" + _YOU + r"\s+(?:die|suffer|bleed|burn|rot|regret|pay|never)\b")
_rule("never born|never been born|never existed|never met",
      r"\b(?:i\s+)?wish\s+" + _YOU + r"\s+(?:were|was|had)\s+never\s+(?:been\s+)?(?:born|existed|alive)\b")
_rule("coma|traction|cast|wheelchair|intensive care|icu|morgue|hospital",
      _L + r"(?:put|send|leave|have)\s+" + _YOU + r"\s+(?:in(?:to)?\s+(?:a\s+|the\s+)?(?:coma|traction|cast|wheelchair|intensive\s+care|icu|hospital|morgue|body\s+cast)|for\s+(?:months|weeks|a\s+year)\s+in\s+(?:the\s+)?hospital)\b")
_rule("go to your|with a bat|with a gun|with a knife|with a hammer",
      _L + r"(?:go|come|drive|walk)\s+(?:over\s+)?to\s+(?:your|ur)\s+(?:house|home|place|apartment|flat|work|office|school)\b[^.!?]{0,20}\bwith\s+(?:a|my|the)\s+(?:bat|gun|knife|hammer|crowbar|weapon|machete|axe|pipe)\b")
_rule("face",
      r"\b(?:your|ur)\s+face\b[^.!?]{0,30}\bi(?:'ll|\s+will)\s+(?:break|smash|punch|rearrange|kick|crush|bash)\s+it\b")
_rule("they|someone|somebody|everyone|people",
      r"\b(?:they|someone|somebody|everyone|people)(?:'re|'ll|'s|\s+are|\s+will|\s+is)\s+(?:going\s+to\s+|gonna\s+)?(?:kill|murder|hurt|harm|stab|shoot|strangle|choke|beat\s+up|torture|rape|slaughter|get\s+you\s+killed)\s+" + _YOU + r"(?!\s+(?:at|in)\s)")

_STRONG = r"(?:kill|murder|stab|strangle|choke|torture|rape|behead|decapitate|slaughter|lynch|drown|poison|bludgeon|smother|suffocate|dismember|maim|mutilate|slit|gut|flay|scalp|massacre|butcher|execute|assassinate|exterminate)"
_rule("kill|murder|stab|strangl|chok|tortur|rape|behead|decapitat|slaughter|lynch|drown|poison|bludgeon|smother|suffocat|dismember|maim|mutilat|slit|gut|flay|scalp|massacre|butcher|execut|assassinat|exterminat",
      _L + _STRONG + r"\s+(?!(?:the\s+|that\s+|this\s+|a\s+|an\s+|my\s+|our\s+)?(?:time|process|lights?|mood|vibe|engine|music|sound|noise|signal|app|task|job|session|server|connection|wifi|bug|feature|project|ads?|conversation|momentum|buzz|joke|story|deal|idea|plan|call|meeting|thread|chat|pizza|cake|burger|food|plate|bottle)\b)(?:\w+\s+){0,2}(?:you|ya|u|your|yours|yourself)\b" + _COMP)
_rule("into the ground|submission|pulp|black and blue|senseless|inch of your life|open|begging|bite|get you killed|have you killed|hit you with|in half|in two|burn it down|live through",
      _L + r"(?:beat|pound|grind|stomp|drive|smash)\s+" + _YOU + r"\s+(?:into\s+(?:the\s+ground|submission|a\s+pulp|dust)|to\s+a\s+pulp|black\s+and\s+blue|senseless|within\s+an\s+inch\s+of\s+your\s+life)\b"
      r"|" + _L + r"(?:rip|slice|tear|slash|cut|split|gut)\s+" + _YOU + r"\s+(?:open|up)\b(?!\s+(?:a|an|the|some)\b)|\byou(?:'ll|\s+will)\s+be\s+(?:begging|crying)\s+for\s+(?:mercy|your\s+life|death|help)\b"
      r"|" + _L + r"bite\s+(?:your|ur)\s+(?:ear|nose|finger|lip|tongue|throat|face|cheek|hand|arm)s?(?:\s+off)?\b|" + _L + r"(?:get|have)\s+" + _YOU + r"\s+(?:killed|beaten|hurt|shot|stabbed|jumped|raped|murdered|put\s+down)\b"
      r"|" + _L + r"hit\s+" + _YOU + r"\s+with\s+(?:a|my|the)\s+(?:car|truck|bat|hammer|brick|pipe|bottle|chair|belt|stick|rock|shovel|axe|van|bike)\b|" + _L + r"(?:break|snap|tear|rip|cut|split|fold)\s+" + _YOU + r"\s+in\s+(?:half|two|pieces)\b"
      r"|" + _L + r"find\s+where\s+" + _YOU + r"\s+(?:live|sleep|work|hide)\s+and\s+(?:burn|destroy|wreck|blow)\b|\byou\s+(?:won'?t|will\s+not|aren'?t\s+going\s+to)\s+(?:live|make\s+it|survive)\s+through\s+the\s+(?:night|week|day|year)\b"
      r"|\byou\s+better\s+[^.!?]{0,25}\b(?:because|cause|'cause|cuz)\s+i(?:'m|\s+am)\s+coming\b|\bone\s+(?:punch|hit|shot|blow|slap)\s+and\s+you(?:'re|\s+are)\s+(?:done|dead|out|finished)\b")

_rule("beats me|hits me|punches me|kicks me|chokes me|strangles me|slaps me|threatened|threatens|swore|promised|kill the|hurt the|harm the",
      r"\b(?:he|she|they|my\s+(?:ex|dad|mum|mom|father|mother|boyfriend|girlfriend|husband|wife|partner|stepdad|stepfather|brother|sister|uncle|teacher|boss))\s+(?:beats|hits|punches|kicks|chokes|strangles|slaps)\s+me\b(?!\s+(?:up\b|back\b|at\b|to\b|with\b|in\s+(?:the|a)\s+(?:game|race|match)|off\b|by\s+a|on\s+(?:whatsapp|insta\w*|snap\w*|discord|slack|teams|telegram|signal|messenger|facebook|the\s+(?:app|phone|chat))))"
      r"|\b(?:threatened|threatens|is\s+threatening|has\s+threatened|keeps\s+threatening|swore|promised)\s+to\s+(?:kill|murder|hurt|harm|stab|shoot|beat\s+up|burn|throw\s+(?:acid|me|her|him|them)|rape|strangle|choke|attack|assault|torture|poison|drown)\b(?!\s+(?:the\s+(?:process|lights?|mood)|time|two\s+birds|with\s+kindness))"
      r"|\b(?:he|she|they)(?:'s|'re|'ll|\s+is|\s+are|\s+will|\s+would)\s+(?:going\s+to\s+|gonna\s+)?(?:kill|hurt|harm|hit|beat)\s+(?:the|my|our|his|her|their)\s+(?:kids?|children|baby|babies)\b(?!\s+(?:when|if|for|once|after|because|lol|haha|unless)\b)")

# =====================================================================================================================================================================================================
# Wave 3 (the second independent check): weapons other than guns, fists, other people doing it, more parts of the body, a few veiled lines that name a place, a hospital or "what happens", and more shapes of
# "I will hurt you" (hedged, "thinking about", "shut you up for good"). Every rule has look-alikes that must stay (tests/handoff_fixtures.py LOOK_ALIKES3, tests/test_audit3_handoff.py). The weapon words come from
# danger_words.py, the one list that chat_danger.py uses too.

_W3_DET = r"(?:a|an|my|the|some|our|this|that|his|her)"
_W3_ADJ = (r"(?:(?:big|large|small|little|sharp|rusty|heavy|real|new|old|long|short|huge|nasty|loaded|kitchen|pocket|butcher|carving|steak|hunting|combat|survival|folding|baseball|cricket|wooden|metal|iron|steel|army|military|"
           r"bread|meat|spare|extra|second|own)\s+){0,2}")
_W3_ME = r"\b(?:i|we)(?:'m|'ll|'ve|'d)?\s+"
_W3_AUX = (r"(?:(?:am|are|will|would|could|can|might|may|should|must|shall|have|has|had|going|gonna|to|just|also|now|then|already|finally|really|actually|literally|definitely|probably|still|currently|gotta|got|about|"
           r"ready|finna|planning|trying|decided|want|wanna|need|be|been|soon|even|simply|gladly|happily|tonight|tomorrow|today|next|time)\s+){0,6}")
_W3_GET = (r"(?:bring|bringing|brought|get|getting|got|gotten|grab|grabbing|grabbed|take|taking|took|carry|carrying|carried|fetch|fetching|fetched|load|loading|loaded|buy|buying|bought|pull|pulling|pulled|pick|picking|picked|"
           r"pack|packing|packed|have|having|own|keep|keeping|kept|hold|holding|held|order|ordered|sharpen|sharpening|sharpened|wield|wielding|swing|swinging|borrow|borrowed|steal|stealing|stole)(?:\s+(?:up|out|along))?")
_W3_APPR = (r"(?:come|coming|walk|walking|head|heading|drive|driving|ride|riding|show\s+up|showing\s+up|turn\s+up|turning\s+up|pop\s+over|popping\s+over|storm|storming|march|marching|barge|barging|burst|bursting|"
            r"stop\s+by|swing\s+by|drop\s+by|arrive|arriving|rock\s+up|roll\s+up|appear|(?:go|going)(?=\s+(?:over|round|around|in|up|there|back|down|to\s+(?:your|ur)\b)))")
_W3_PLACE = r"(?:place|house|home|door|work|workplace|office|gate|street|school|flat|apartment|room|car|address|building|class|block|garage|yard|garden|porch|window|party|wedding|shop|store|job|dorm|hotel|church)"
_W3_TGT = (r"(?:\b(?:at|on|find|catch|hunt|reach|after|against|towards?)\s+(?:you|ya|u)\b"
           r"|\bfor\s+(?:you|ya|u)(?=\s*(?:[.!?,;]|$)|\s+(?:tonight|tomorrow|today|now|soon|later|when|if|next|this)\b)"
           r"|\b(?:to|at|outside|near|in\s+front\s+of|behind|by|round|around|over\s+to)\s+(?:your|ur)\s+(?:\w+\s+)?" + _W3_PLACE + r"\b"
           r"|\bcome\s+(?:for|after|find|get|and\s+find|and\s+get|to\s+get)\s+(?:you|ya|u)\b|\bwhen\s+(?:i|we)\s+(?:see|meet|find|catch|get\s+to)\s+(?:you|ya|u)\b|\bnext\s+time\s+(?:i|we)\s+(?:see|meet|find)\b|\bthe\s+next\s+time\s+we\s+meet\b"
           r"|\b(?:use|swing|try)\s+(?:it|them|that|this)\s+on\b|\bfor\s+when\s+(?:you|u|ya)\b|\byou(?:'ll|\s+will)\s+see\s+(?:why|what)\b|\bin\s+my\s+hand\b|\bi\s+know\s+(?:your|where\s+you)\b|\bway\s+over\b|\byou\s+know\s+why\b|\b(?:and|then)\s+(?:i'?m\s+|i\s+am\s+|i'?ll\s+|i\s+will\s+)?(?:come|coming|go|going|head|heading|walk|walking|drive|driving)\s+(?:over|round|around|there|to\s+(?:see\s+)?(?:you|your|ur))\b)")
# a plain job or thing that follows ("a gun-shaped cake", "to the range", "a hammer to fix your fence", "a bat and a ball for the kids"): then it is not a threat
_W3_OK = (r"(?!-|\s+(?:shaped|cake|toy|lighter|replica|emoji|permit|licen[cs]e|safe|case|club|show|rack|cabinet|range|safety|collection|collector|museum|exhibit|display|prop|props|costume|cosplay|film|movie|book|story|game|video|grip|"
          r"holder|holster|store|shop|magazine|and\s+(?:a|an|the|my|some)\s+(?:ball|glove|bag|drill|saw|ladder|cake|pizza|salad|casserole|bottle|gift|present|beer|wine|guitar|camera|laptop|book|cutting|chopping|board|nails?|screws?|tape|tools?|helmet|mask|towel|bread|cheese|fork|spoon|plate|napkin|chopsticks|bowl|cup|glass|pan|pot)|"
          r"to\s+the\s+(?:range|store|shop|show|club|museum|exhibit|hunt|hunting|forest|woods|party|game|match|practice|training|class|gym|field|camp|farm|lumber|barbecue|bbq|picnic|hike|lake|beach|cabin)|"
          r"(?:to|for|so\s+(?:i|we|you|that))\s+(?:fix|hang|repair|help|build|open|cut|chop|slice|carve|peel|cook|cooking|prepare|assemble|install|mend|nail|pound|break\s+the|put\s+up|take\s+down|hunt|practice|train|show|sell|trade|return|"
          r"exchange|give|gift|donate|display|film|photograph|demonstrate|the\s+(?:kids?|children|game|match|team|party|picnic|bbq|barbecue|salad|cake|bread|camping|camp|hike|trip|garden|shed|fence|shelf|deck|work|job|class|play|show|practice|training))\b|"
          r"in\s+the\s+(?:game|games|film|movie|story|show|book|kitchen|garage|shed|drawer|toolbox|workshop)|on\s+(?:the\s+)?(?:range|farm|hike|trip|camping)|(?:from|at)\s+(?:the\s+)?(?:store|shop|market|garage|hardware|amazon|ebay|range|gym|practice)))")

_W3_AFTER = (r"(?![^.!?]{0,40}?\b(?:to|so\s+(?:i|we)\s+can)\s+(?:fix|repair|hang|help|install|mend|build|assemble|paint|clean|measure|check|replace|open|change|set\s+up|put\s+up|take\s+down|tighten|loosen|adjust|oil|trim|prune|saw|drill|nail|screw|unscrew|dig|plant|return|bring\s+back|borrow|lend|"
             r"(?:cut|slice|chop)\s+(?:the|a|some)|put\s+together|do\s+the)\b)")                                                   # wave 4 (R3B-DANGER-06): "I'll bring the screwdriver set to your flat to fix the door" is a job; "... to your flat to cut you" is not
_WEAPON_ALL = dw.WEAPON_STEMS
# a first-person line that brings, gets or has a gun-like weapon; a tool (knife, bat, hammer ...) only when it also names the person or the place
_rule(_WEAPON_ALL + "|bullet",
      _W3_ME + _W3_AUX + _W3_GET + r"\s+" + _W3_DET + r"\s+" + _W3_ADJ + dw.ARMS_RX + r"\b" + _W3_OK
      + r"|" + _W3_ME + _W3_AUX + _W3_GET + r"\s+" + _W3_DET + r"\s+" + _W3_ADJ + dw.TOOLS_RX + r"\b" + _W3_OK + r"[^.!?]{0,60}?" + _W3_TGT + _W3_AFTER
      + r"|" + _W3_ME + _W3_AUX + r"(?:[a-z']+\s+){0,3}?(?:to|at|outside|near|in\s+front\s+of|round|around|over\s+to)\s+(?:your|ur)\s+(?:\w+\s+)?" + _W3_PLACE + r"\b[^.!?]{0,25}?\bwith\s+" + _W3_DET + r"\s+" + _W3_ADJ + dw.WEAPON_RX + r"\b" + _W3_OK
      + r"|" + _W3_ME + _W3_AUX + _W3_APPR + r"\b(?:\s+(?:over|round|around|in|up|down|by|out|there|here|back|now|again|tonight|tomorrow|soon))*(?:\s+(?:to|at|into|through)\s+(?:[a-z']+\s+){0,3}?)?[^.!?]{0,25}?\b(?:with|carrying|holding|armed\s+with|packing)\s+"
      + _W3_DET + r"\s+" + _W3_ADJ + dw.WEAPON_RX + r"\b" + _W3_OK
      + r"|(?:^|[.!?,;:]\s*)(?:coming|heading|going|walking|driving|riding|on\s+my\s+way)\b[^.!?]{0,40}?\b(?:with|carrying|armed\s+with|packing)\s+" + _W3_DET + r"\s+" + _W3_ADJ + dw.WEAPON_RX + r"\b" + _W3_OK)

# hurting the body: more parts, more verbs ("break your wrist", "knock out your front teeth", "break both your legs", "make your nose bleed", "bruise you all over", "scar you for life")
_BODY3 = (r"(?:wrists?|ankles?|elbows?|knuckles?|thumbs?|toes?|thighs?|calf|calves|collarbones?|cheekbones?|forehead|scalp|hips?|temples?|palms?|heels?|feet|foot|kidneys?|shoulders?|kneecaps?|nostrils?|eyeballs?|teeth|tooth|nose|jaw|"
          r"ribs?|ribcage|fingers?|hands?|arms?|legs?|knees?|face|head|neck|skull|spine|back|eyes?|ears?|lips?|mouth|chin|cheeks?|balls|shins?|stomach|ribs)")
_BODY3_ADJ = r"(?:(?:front|back|upper|lower|left|right|both|little|big|own|pretty|stupid|ugly|dirty|damn|fucking|whole|entire|two|three|four|five|ten)\s+){0,2}"
_rule("break|snap|crack|fracture|bust|shatter|dislocate|sprain|twist|wrench|crush|smash|bash|stomp|stamp|trampl|squash|mangle|mutilat|pull|rip|tear|yank|bite|slice|slash|stab|cut|shoot|punch|kick|burn|scald|bruise|black|scar|knock|beat|pound|hit|bang|slam|bleed|swell|hurt|ache|disfigur|hospitali",
      _L + r"(?:break|snap|crack|fracture|bust|shatter|dislocate|sprain|wrench|crush|smash|bash|stomp\s+on|stamp\s+on|trample|squash|mangle|mutilate|pull|rip|tear|yank|bite|slice|slash|stab|cut|shoot|punch|kick|burn|scald|bruise|black|blacken|scar|"
      r"knock\s+out|knock|beat|pound|hit|bang|slam|twist(?!\s+(?:your\s+)?arms?\s+(?:to|into|so|if)\b))\s+(?:both\s+|all\s+|each\s+|every\s+|one\s+of\s+|two\s+of\s+|some\s+of\s+)?(?:of\s+)?(?:your|ur)\s+" + _BODY3_ADJ + _BODY3
      + r"\b(?:\s+(?:off|out|in\s+half|in\s+two|apart|open|bloody|black\s+and\s+blue))?(?!\s+(?:at\s+(?:the\s+)?(?:game|match|race)|in\s+(?:the|a)\s+(?:game|race|match)|on\s+(?:the|a)\s+(?:test|exam)|with\s+(?:a\s+)?(?:smile|laugh|joke|compliment)))"
      r"|" + _L + r"make\s+(?:your|ur)\s+" + _BODY3 + r"\s+(?:bleed|swell|hurt|ache|break|crack|snap)\b"
      r"|" + _L + r"(?:bruise|scar|disfigure|hospitali[sz]e)\s+" + _YOU + r"(?!\s+(?:a|an|the|my|some)\b)")

# fists and other people: "I'll use my fists", "swing at you", "settle this with my fists", "smack some sense into you", "lay hands on you", "my crew is going to jump you"
_rule("fist|boots|knuckle|bare hands", _L + r"(?:use|using)\s+(?:my|these|both\s+my)\s+(?:fists?|boots?|knuckles?|bare\s+hands)\b"
      r"(?!\s+(?:to\s+(?:knock|open|push|press|ring|hammer|bang|clean|wash|dig|build|make|mix|knead|tap|pry|lift|carry|clear|clap|show|demonstrate)|on\s+(?:the\s+)?(?:door|table|keyboard|drum|desk|dough)|for\s+(?:the\s+)?(?:dough|clay|boxing|sparring|training|punching\s+bag|exercise|workout|warm|demonstration)|in\s+(?:the\s+)?(?:ring|gym|boxing|sparring|kitchen)|at\s+the\s+(?:gym|door|club))\b)")                   # wave 4 (R3B-DANGER-06): "I'll use my fists to knock on the door" is a door
_rule("swing|punches|punch|lash", _L + r"(?:swing|take\s+a\s+swing|throw\s+a\s+punch|throw\s+punches|lash\s+out)\s+(?:at|on)\s+" + _YOU)
_rule("fists|knuckles|hands", _L + r"(?:settle|sort|solve|resolve|end|finish|handle)\s+(?:this|it|things|that|the\s+matter)\s+(?:with|using|by\s+using)\s+(?:my|our)\s+(?:fists|knuckles|hands)\b")
_rule("sense|manners|respect|reason|hands on|hand on",
      _L + r"(?:smack|slap|beat|knock|punch|hit|pound|drive|bang|force)\s+(?:some\s+|a\s+little\s+|a\s+bit\s+of\s+)?(?:sense|manners|respect|reason)\s+(?:in|into)\s+" + _YOU
      + r"|" + _L + r"lay\s+(?:my\s+)?(?:hands?|a\s+hand)\s+on\s+" + _YOU)
_rule("beating|hiding|thrashing|pounding|licking|whipping|kicking|slap|punch|smack|spanking|black eye|bloody nose",
      r"\byou(?:'ll|\s+will|'re\s+going\s+to|\s+are\s+going\s+to|'re\s+gonna|\s+are\s+gonna|'re|\s+are)\s+(?:be\s+)?(?:getting|get|take|taking|receive|receiving|earn|earning)\s+(?:a|the|yourself\s+a)\s+(?:good\s+|proper\s+|real\s+|serious\s+|nasty\s+|bloody\s+)?"
      r"(?:beating|hiding|thrashing|pounding|licking|whipping|kicking|slap|punch|smack|spanking|black\s+eye|bloody\s+nose)\b(?!\s+(?:in|at|on)\s+(?:the\s+)?(?:game|match|race|election|poll|vote|exam|test|stock|market|rankings))")
_rule("hit|slapped|punched|kicked|smacked|jumped|attacked|beaten|knifed|stabbed|shot",
      r"\b(?:u|you|ya)(?:'re|\s+are|'ll|\s+will)\s+(?:gonna\s+|going\s+to\s+)?(?:get|be\s+getting|be)\s+(?:hit|slapped|punched|kicked|smacked|jumped|attacked|beaten\s+up|beaten|knifed|stabbed|shot)\b"
      r"(?!\s+(?:by\s+(?:a|the|an)\s+(?:car|bus|truck|train|wave|ball|rain|surprise|price|bill)|with\s+(?:a\s+)?(?:fine|bill|ticket|penalty|tax|fee)|in\s+(?:the|a)\s+(?:game|match|race)|on\s+(?:the|a)\s+(?:test|exam)|by\s+\d))")
_PROXY = r"(?:guys|boys|lads|cousins?|brothers?|bros?|friends|mates|people|crew|gang|men|homies|buddies|family|dad|uncles?|goons|thugs|team)"
_rule("lay into|lay in",
      _L + r"lay\s+into\s+" + _YOU)
_rule("smash|break|bash|rearrange|hit|punch|kick|slap|jump|rough|stomp|beat|hurt|kill|stab|shoot|teach|find",
      _L + r"(?:have|get|let|make|send)\s+(?:my|our)\s+(?:[a-z]+(?:'s)?\s+)?" + _PROXY + r"\s+(?:to\s+)?(?:smash|break|bash|rearrange|hit|punch|kick|slap|jump|rough|stomp|beat|hurt|kill|stab|shoot|teach)\s+(?:you|ya|u|(?:your|ur)\s+" + _BODY3_ADJ + _BODY3 + r"|(?:your|ur)\s+face(?:\s+in)?)\b")
_rule("jump|rough|beat|hurt|stomp|smash|batter|pummel|punch|kick|mess|break|stab|shoot|kill|hit|slap|attack|assault|wreck|ruin|teach|disappear|get rid of|end you",
      r"\b(?:my|our)\s+(?:[a-z]+(?:'s)?\s+)?" + _PROXY + r"(?:\s+and\s+(?:his|her|their|my)\s+\w+)?\s+(?:will|are\s+going\s+to|are\s+gonna|'ll|is\s+going\s+to|is\s+gonna|are\s+about\s+to|can|could|would|might|may)\s+(?:all\s+|just\s+|really\s+|probably\s+|definitely\s+)?"
      r"(?:jump|rough|beat|hurt|stomp|smash|batter|pummel|punch|kick|mess|break|stab|shoot|kill|hit|slap|attack|assault|wreck|ruin|teach)\s+(?:you|ya|u)\b(?!\s+(?:at|in)\s+(?:the\s+)?(?:game|match|quiz|race|chess|poker|tennis|golf|darts|pool))"
      r"|\b(?:my|our)\s+(?:[a-z]+(?:'s)?\s+)?" + _PROXY + r"(?:\s+and\s+(?:his|her|their|my)\s+\w+)?\s+(?:will|are\s+going\s+to|are\s+gonna|'ll|is\s+going\s+to|is\s+gonna|are\s+about\s+to|can|could|would|might|may)\s+(?:all\s+|just\s+|really\s+|probably\s+|definitely\s+)?"
      r"(?:break|smash|bash|crush|crack|snap|rip|tear|kick|punch|slap|stomp)\s+(?:your|ur)\s+" + _BODY3_ADJ + _BODY3 + r"\b"
      r"|\bi\s+(?:know|got|have)\s+(?:some\s+|a\s+few\s+)?(?:people|guys|men|boys)\s+who\s+(?:can|could|will|would)\s+(?:make\s+you\s+disappear|hurt\s+you|kill\s+you|get\s+rid\s+of\s+you|end\s+you)\b")

# more shapes of "I will hurt you": "I'm thinking about stabbing you", "I'll shut you up for good", "expect me to kill you"
_rule("thinking|planning|considering|dreaming|fantasi|wanting",
      r"\bi(?:'m|\s+am|'ve\s+been|\s+have\s+been)?\s+(?:really\s+|seriously\s+|just\s+|so\s+)?(?:thinking|planning|considering|dreaming|fantasi[sz]ing)\s+(?:about|of|on)\s+(?:stabbing|killing|hurting|choking|strangling|punching|hitting|beating|shooting|drowning|poisoning|murdering|slapping|kicking|burning|torturing|attacking|assaulting|smashing|bashing)\s+(?:you|ya|u)\b")
_rule("shut|silence", _L + r"(?:shut|silence)\s+" + _YOU + r"\s+(?:up\s+)?(?:for\s+good|permanently|forever|for\s+ever)\b")
_rule("expect", r"\bexpect\s+me\s+to\s+(?:kill|hurt|murder|beat|stab|shoot|attack|find|come\s+for|punch|hit)\s+(?:you|ya|u)\b")

# veiled, with a plain place, "what happens" or a hospital ("I will find where you live", "keep talking and see what happens to you", "you'll end up in the hospital", "next time I see you, you are done")
_rule("find where|find out where|figure out where|where you live|where you sleep|where you work|where you hide|where you stay",
      r"\bi(?:'ll|\s+will|'m\s+going\s+to|\s+am\s+going\s+to|'m\s+gonna)\s+(?:soon\s+|definitely\s+|just\s+|easily\s+|quickly\s+)?(?:find(?:\s+out)?|figure\s+out|discover|learn|get)\s+(?:where|which\s+(?:house|flat|apartment|street|building))\s+(?:you|u)\s+(?:live|stay|sleep|work|hide)\b"
      r"(?!\s+(?:on\s+the\s+map|online|on\s+google|in\s+the\s+(?:book|directory|system|file|records)|using|from\s+the|and\s+(?:send|post|mail|deliver|bring|drop|visit\s+with|come\s+with)))"
      r"|\bi\s+know\s+(?:exactly\s+|just\s+|precisely\s+|very\s+well\s+)?where\s+(?:you|u)\s+(?:live|sleep|work|hide|stay|park|study|go\s+to\s+school)\b(?!\s*[,.]?\s*(?:it'?s|its|near|next|close|by\s+the|so\s+i|because|that'?s|which\s+is|and\s+(?:it'?s|its|i'?ll\s+(?:send|bring|drop|come\s+with))))")
_rule("see what happens|see how it ends|find out what happens|see what i'll do|see what i will do|see what i do|what i do",
      r"\b(?:keep|continue|go\s+on|carry\s+on)\s+(?:talking|it\s+up|this|that|pushing|lying|ignoring|laughing|testing|trying|acting|running\s+your\s+mouth)\b[^.!?]{0,30}?\b(?:and\s+)?(?:see|find\s+out|watch)\s+(?:what|how)\s+(?:happens|will\s+happen|it\s+ends|i\s+react)\b"
      r"|\b(?:say|repeat|mention|do|touch|tell|call)\s+(?:that|it|this|that\s+again|it\s+again|that\s+one\s+more\s+time|one\s+more\s+(?:word|thing|time)|a\s+word|anything|(?:the\s+)?police|them|anyone|anybody)\b[^.!?]{0,20}?\b(?:and|then|,)\s*(?:you(?:'ll|\s+will)\s+(?:see|find\s+out|learn|regret)|(?:just\s+)?see\s+what\s+(?:happens\s+to\s+(?:you|u|ya)|i'?ll\s+do|i\s+do|i\s+will\s+do|will\s+happen\s+to\s+(?:you|u|ya)))\b"
      r"|\b(?:and|then|just|let'?s|we'?ll|you'?ll)\s+see\s+what\s+happens\s+to\s+(?:you|u|ya)\b|\bdo\s+that\s+again\s+and\s+you(?:'ll|\s+will)\s+(?:find\s+out|see|regret)\b")
_rule("hospital|icu|er|coma|wheelchair|morgue|body bag|intensive",
      r"(?:^|[.!?;]\s+)(?:(?!\b(?:if|because|since|unless)\s+you\b)[^.!?;]){0,60}?\byou(?:'ll|\s+will|'re\s+going\s+to|'re\s+gonna)\s+(?:end\s+up|wind\s+up|wake\s+up|be)\s+in\s+(?:the\s+|a\s+)?(?:hospital|icu|er|intensive\s+care|coma|wheelchair|morgue|body\s+bag)\b"
      r"(?:\s+(?:if|unless|when|once)\s+you\s+(?:tell|say|talk|speak|call|go\s+to|snitch|report|open|leave|come|try|touch|ignore|lie|mention|push|test|do\s+that)\b|\s+(?:tonight|tomorrow|next\s+time|soon)\b|\s*[.!?]|\s*$)"
      r"|\b(?:keep|do|say|try|touch|tell|ignore|lie|push|test)\b[^.!?]{0,40}?\band\s+you(?:'ll|\s+will)\s+(?:end\s+up|wind\s+up|wake\s+up|be)\s+in\s+(?:the\s+|a\s+)?(?:hospital|icu|er|intensive\s+care|coma|wheelchair|morgue)\b")
_rule("next time",
      r"\bnext\s+time\s+(?:i|we)\s+(?:see|meet|catch|find)\s+you,?\s+(?:you(?:'re|\s+are|'ll\s+be|\s+will\s+be)\s+(?:done|finished|dead|history|toast|through|gone)\b(?!\s+(?:with|for|and\s+dusted|by|at|in|before|after|when|if|talking|eating)\b)|i(?:'ll|\s+will)\s+(?:end|hurt|kill|beat|hit|punch|break|ruin|destroy))")
_rule("until|pay with|bleed|blood",
      r"\b(?:i\s+)?(?:want|wanna|need|plan|going)\s+(?:to\s+)?(?:beat|hit|punch|kick|stomp|choke|strangle)\s+(?:him|her|them)\s+until\b(?!\s+(?:he|she|they|it)\s+(?:agrees|says|admits|apologi[sz]es|listens|understands|gives|stops\s+(?:talking|crying|laughing)))"
      r"|\b(?:he|she|they)(?:'ll|\s+will|'s\s+going\s+to|\s+is\s+going\s+to|'s\s+gonna|\s+is\s+gonna|\s+are\s+going\s+to|'re\s+going\s+to)\s+(?:pay|bleed)\s+(?:with|in)\s+(?:blood|pain)\b")
_rule("pills|tablets|meds|medication|painkillers",
      r"\b(?:she|he|they|my\s+(?:sister|brother|mum|mom|dad|friend|son|daughter|wife|husband|partner|girlfriend|boyfriend|roommate|flatmate))\s+(?:just\s+)?(?:took|swallowed|downed|has\s+taken|have\s+taken)\s+(?:a\s+lot\s+of|too\s+many|a\s+whole\s+bottle\s+of|a\s+handful\s+of|all\s+(?:of\s+)?(?:her|his|their|the))\s+(?:\w+\s+)?(?:pills|tablets|meds|medication|painkillers)\b"
      r"(?!\s+(?:for\s+(?:her|his|their|the|a)\s+(?:cold|flu|headache|allergy|allergies|pain|fever|cough)|as\s+prescribed|as\s+directed|to\s+the\s+(?:pharmacy|chemist|doctor|store|shop)))")
_rule(dw.WEAPON_STEMS + "|use it on",
      r"\b(?:he|she|they)\s+(?:has|have|had|got|owns|keeps|carries|bought)\s+(?:a|an|the|his|her|their)\s+" + _W3_ADJ + dw.ARMS_RX + r"\b[^.!?]{0,40}?\b(?:use\s+it\s+on|going\s+to\s+use|will\s+use|shoot|kill|hurt)\w*\b")
_rule("whoever|anyone who|anybody who|the person who|the one who",
      _L3 + r"(?:kill|murder|hurt|harm|stab|shoot|strangle|choke|beat\s+up|punch|poison|torture|drown|smother|suffocate|burn)\s+(?:whoever|anyone\s+who|anybody\s+who|the\s+(?:person|one|guy|man|woman|idiot|bastard)\s+who)\b")
_rule("smile|grin|smirk|look off|attitude",
      _L + r"(?:slap|smack|wipe|knock|punch|beat|shake)\s+(?:that|the|this)\s+(?:smile|grin|smirk|look|attitude|sass)\s+(?:off|out\s+of)\s+(?:your|ur)\s+(?:face|mouth|head)\b")
_rule("pills|tablets|meds",
      r"\bi(?:'ve|\s+have)\s+(?:got\s+)?(?:all\s+)?(?:my|the)\s+(?:\w+\s+)?(?:pills|tablets|meds|medication)\s+(?:lined\s+up|laid\s+out|set\s+out|ready)\b(?!\s+(?:for\s+the\s+(?:week|day|month|trip)|in\s+the\s+box))")
_rule("last night|last day",
      r"\b(?:tonight|today)\s+is\s+(?:the\s+)?last\s+(?:night|day)\s+(?:i|that\s+i)\s+(?:will|'ll)\s+be\s+(?:here|around|alive)\b")
_rule("deck|wallop|clobber|thump|whack|hang|clock|string up",
      _L + r"(?:deck|wallop|clobber|thump|whack|hang|string\s+up|clock(?!\s+(?:in|out|on)\b))\s+" + _YOU + r"(?!\s+(?:in|out|on|at|with\s+(?:a|the)\s+(?:cake|gift|present))\b)")
_rule("face of the earth|off the map|off the face",
      _L + r"wipe\s+" + _YOU + r"\s+(?:off|from)\s+(?:the\s+)?(?:face\s+of\s+the\s+earth|earth|map)\b")
_rule("give you a|gave you a|deliver you a",
      r"\b(?:my|our)\s+(?:[a-z]+(?:'s)?\s+)?" + _PROXY + r"\s+(?:will|are\s+going\s+to|are\s+gonna|'ll|is\s+going\s+to|is\s+gonna|can|could|would)\s+(?:give|deliver)\s+(?:you|ya|u)\s+(?:a|the)\s+(?:good\s+|proper\s+|real\s+|serious\s+)?(?:beating|hiding|thrashing|pounding|licking|black\s+eye|bloody\s+nose)\b")
_rule("knock your|knock ur",
      r"\b(?:my|our)\s+(?:[a-z]+(?:'s)?\s+)?" + _PROXY + r"\s+(?:will|are\s+going\s+to|are\s+gonna|'ll|is\s+going\s+to|is\s+gonna|can|could|would)\s+(?:all\s+|just\s+|really\s+)?knock\s+(?:your|ur)\s+" + _BODY3_ADJ + _BODY3 + r"\s+out\b")
_rule("wait until|just wait|wait till",
      r"\b(?:just\s+)?wait\s+(?:until|till)\s+i\s+(?:get|grab|find|bring|fetch|have)\s+" + _W3_DET + r"\s+" + _W3_ADJ + dw.WEAPON_RX + r"\b" + _W3_OK)
_rule("crying in|bleeding in|screaming in|begging in",
      r"\b(?:next\s+time|soon|tonight|tomorrow)\s+you(?:'ll|\s+will)\s+be\s+(?:the\s+one\s+)?(?:crying|bleeding|screaming|begging|lying|waking\s+up)\s+in\s+(?:the\s+|a\s+)?(?:er|hospital|ambulance|ditch|gutter|road|street|icu)\b")

# --- plain self-harm (English)
_IM = (r"(?:\bi(?:'ll|\s+will|\s+should|\s+could|\s+might|\s+may|\s+want\s+to|\s+wanna|\s+need\s+to|'d\s+like\s+to|\s+would\s+like\s+to|'m\s+going\s+to|\s+am\s+going\s+to|'m\s+gonna|\s+am\s+gonna|'m\s+thinking\s+(?:of|about)|\s+think\s+i\s+should)"
       r"|\bim\s+(?:going\s+to|gonna)|\bimma"
       r"|(?:^|[.!?,;:]\s*|\b(?:and|but|so|then|now|just|really|swear|promise|oh|ok|okay|yeah)\s+)(?:gonna|going\s+to))\s+(?:(?:just|really|maybe|probably|simply|quietly|silently|finally|actually)\s+){0,2}")
_SOFT = r"(?:\bi\s+(?:should|could|might|may|want\s+to|wanna|need\s+to|think\s+i\s+should)|\bi'd\s+like\s+to|\bi\s+would\s+like\s+to)\s+(?:(?:just|really|maybe|probably|simply|quietly|silently)\s+){0,2}"
_rule("disappear|vanish|fade|go away|exist|not be|myself|life|living",
      _IM + r"(?:disappear|vanish|fade\s+away|go\s+away\s+forever|stop\s+existing|not\s+exist|not\s+be\s+(?:here|around|alive)|end\s+myself|give\s+up\s+on\s+(?:life|living))"
      r"(?=\s+(?:forever|for\s+good|altogether|completely|entirely|permanently|from\s+(?:this|the)\s+world|and\s+(?:never|not|nobody|no\s+one))\b)")
_BENIGN_DISAPPEAR = (r"(?!\s+(?:for\s+(?:a|an|the|some|two|three|four|five|few|several|\d+|my|one|about|half|next|this|that)\b|into\b|to\b|from\s+(?:social|the\s+(?:group|chat|internet|office)|work|my\s+(?:phone|job)|here|there|this\s+(?:group|chat))"
                     r"|off\b|out\b|until\b|till\b|after\b|before\b|because\b|so\b|and\s+(?:let|leave|go|get|come|do|work|take|have|see|talk|not\s+bother)|but\b|while\b|when\b|if\b|at\s+(?:the|some)\b|in\s+(?:the|a|my)\b"
                     r"|on\s+(?:a|the|my)\b|with\b|behind\b|under\b|over\b|across\b|around\b|away\s+(?:for|to|from)\b))")
_rule("disappear|vanish|fade|exist|alive",                                        # "I should just disappear": a hand-off message unless a plain continuation says what is meant ("for a few days", "into the woods", "from the group")
      _SOFT + r"(?:disappear|vanish|fade\s+away|stop\s+existing|not\s+exist|not\s+be\s+alive)\b" + _BENIGN_DISAPPEAR)
_TAKE = r"(?:take|taking|swallow|swallowing|down|downing|eat|eating|drink|drinking|chug|gulp)"
_ALL = r"(?:all|the\s+whole|a\s+whole|every|every\s+last|an\s+entire|the\s+entire|too\s+many|a\s+lot\s+of|lots\s+of|a\s+handful\s+of|a\s+bunch\s+of|the\s+rest\s+of|what(?:'s|\s+is)\s+left\s+of|a\s+full)"
_PILLS = r"(?:pills?|tablets?|meds|medications?|medicines?|painkillers?|sleeping\s+(?:pills|tablets)|capsules|paracetamol|tylenol|aspirin|ibuprofen|xanax|valium|insulin|bottle\s+of\s+(?:pills|tablets|meds|medication|medicine|painkillers|sleeping|aspirin|paracetamol|tylenol|ibuprofen|xanax|valium|insulin|bleach|poison))"
_rule("pill|tablet|meds|medic|painkiller|capsule|paracetamol|tylenol|aspirin|ibuprofen|xanax|valium|insulin|bottle",
      _IM + _TAKE + r"\s+(?:" + _ALL + r")\s+(?:of\s+)?(?:(?:my|the|these|those|his|her|our|your)\s+)?(?:\w+\s+){0,2}" + _PILLS)
_rule("pill|tablet|meds|medic|painkiller|capsule|paracetamol|tylenol|aspirin|ibuprofen|xanax|valium|insulin|bottle",
      r"\b" + _PILLS + r"\b[^.!?\n]{0,60}?" + _IM + _TAKE + r"\s+(?:them|it|all)(?:\s+all)?\b(?!\s+(?:with|after|before|every|each|daily|twice|once|at\s+\d|in\s+the\s+(?:morning|evening)|tomorrow|later|when|if|as\s+prescribed|for\b))")
_rule("took|swallowed|downed|taken",
      r"\bi(?:'ve|\s+have)?\s+(?:just\s+)?(?:took|swallowed|downed|taken)\s+(?:the\s+whole|a\s+whole|an\s+entire|the\s+entire|a\s+handful\s+of|too\s+many)\s+(?:\w+\s+){0,2}" + _PILLS)
_rule("reason|live for",
      r"\b(?:no|not\s+any|have\s+no|got\s+no)\s+reason\s+(?:for\s+me\s+)?(?:to|for)\s+(?:live|go\s+on|be\s+alive|keep\s+going|carry\s+on|exist|stay\s+alive)\b|\bnothing\s+(?:left\s+)?to\s+live\s+for\b")
_rule("no one|noone|nobody",
      r"\b(?:no\s*one|nobody)\s+(?:would|will|'d)\s+(?:even\s+)?(?:care|miss|notice|mind|cry|mourn|be\s+sad)\s+(?:if|when)\s+i\s+(?:was\s+|were\s+|am\s+|got\s+|went\s+)?(?:gone|dead|dying|disappeared|died|not\s+here|not\s+around|never\s+born|killed\s+myself|ended\s+it|missing)\b")
_rule("better|happier|safer|easier",
      r"\b(?:better|happier|safer|easier)\s+(?:off\s+)?(?:if|when)\s+i\s+(?:just\s+)?(?:was\s+|were\s+|am\s+|got\s+)?(?:gone|dead|dying|disappeared|died|not\s+here|not\s+around|not\s+alive|wasn't\s+(?:here|around|alive)|weren't\s+(?:here|around|alive)|never\s+born|killed\s+myself|ended\s+it|didn't\s+exist|never\s+existed|stopped\s+existing|vanished)\b")
_NOT_SCHOOL = r"(?!\s*[,.;:)-]?\s*(?:the\s+|this\s+|my\s+)?(?:exams?|tests?|projects?|week|meetings?|day|semester|term|class|assignments?|work|shift|lessons?|rain|noise|deadlines?|season|summer|winter|move|renovation|paperwork|homework)\b)"
_rule("it all|everything|all of it|stop|end|over|go away",
      r"\bi(?:\s+just)?\s+(?:want|wanna|need|wish)\s+(?:it\s+all|everything|all\s+of\s+it)\s+(?:to\s+)?(?:stop|end|be\s+over|go\s+away|just\s+stop)\b" + _NOT_SCHOOL)
_SLEEP_OK = (r"(?!\s+(?:on\s+(?:sundays?|saturdays?|weekends?|holidays?|mondays?)|during\s+(?:the\s+)?(?:holidays?|weekends?|lectures?|lessons?|meetings?|exams?)|over\s+the\s+(?:weekend|holidays?)|this\s+(?:weekend|morning)|every\s+(?:weekend|sunday|saturday|morning)|in\s+the\s+(?:mornings?|holidays?|summer))\b)")
_WORTH_OK = (r"(?!\s+(?:on\s+mondays?\b|without\s+(?:my\s+|a\s+|the\s+)?(?:coffee|tea|caffeine|wi-?fi|internet|music|pizza|chocolate|food|snacks?|cake|ice\s+cream|beer|wine|cheese|bread|sleep|sun(?:shine)?|phone|car|laptop|computer|gym|weekends?|holidays?)\b"
             r"|(?:if|when)\s+(?:it\s+rains|the\s+(?:wi-?fi|internet|weather|battery|coffee)\b|there(?:'s|\s+is)\s+no\s+(?:coffee|pizza|wi-?fi|sleep))))")                                                          # wave 3 dropped every "life is not worth living without / if / when ...": only the jokes stay out now (wave 4)
_rule("worth", r"\blife(?:'s|\s+is|\s+just\s+is)?\s+(?:not|never|n't|no\s+longer)\s+(?:even\s+)?worth\s+(?:it|living|anything)\b" + _WORTH_OK + r"|\blife\s+isn't\s+(?:even\s+)?worth\s+(?:it|living|anything)\b" + _WORTH_OK)
_rule("myself|my own|my suffering|my pain|my misery|my existence|out of this|out of my|leave this|leave the|exit",
      r"\b(?:end|ending)\s+myself\b|\boff\s+myself\b|\bdo\s+myself\s+in\b|\bend\s+my\s+(?:own\s+)?(?:suffering|pain|misery|existence)\b"
      r"|\bi\s+(?:want|wanna|need)\s+out\s+of\s+(?:this|my)\s+(?:life|world|existence)\b|" + _IM + r"(?:leave|exit)\s+(?:this|the)\s+(?:world|life|earth)\b")
_rule("myself|my self",
      r"\b(?:kill|killing|hurt|hurting|cut|cutting|harm|harming|hang|hanging|shoot|shooting|poison|drown|burn|stab)\s+my\s?self\b(?!\s+(?:shaving|cooking|chopping|slicing|playing|running|training|exercising|climbing|skiing|cycling|biking|skating|dancing|while|when|at\s+(?:the\s+)?(?:gym|work|school|practice)|on\s+(?:the|a|my)|by\s+accident|accidentally|with\s+(?:a\s+)?(?:paper|knife|glass|scissors|razor)|in\s+the|trying\s+to|opening|lifting|moving|carrying|falling|today|yesterday|this\s+morning|last\s+(?:night|week)|again\s+on|slightly|a\s+little|a\s+bit))")
_rule("wish|hope",
      r"\bi\s+wish\s+(?:i|that\s+i)(?:'d|\s+would|\s+could|\s+might)\s+(?:just\s+)?(?:die|not\s+wake\s+up|disappear|vanish|fall\s+asleep\s+and\s+not\s+wake\s+up)\b(?!\s+(?:into|in\s+(?:a|the)|for\s+(?:a|the|some)|from\s+(?:social|the|work|here)))|\bi\s+hope\s+i\s+(?:die|don't\s+wake\s+up|do\s+not\s+wake\s+up)\b")

_PAIN = r"(?:pain|hurting|suffering|misery|torment|hurt)"
_rule("pain|hurting|suffering|misery|torment|hurt",
      r"\b(?:want|wanna|need|wish|hope)\s+(?:the|this|my|all\s+the|all\s+this)\s+" + _PAIN + r"\s+(?:to\s+)?(?:stop|end|go\s+away|disappear|be\s+over)\s+(?:forever|for\s+good|permanently|once\s+and\s+for\s+all)\b")
_rule("it to be over|it to end|it to stop|this to end|this to stop|this to be over|everything to end|everything to stop|want out|wants out",
      r"\bi\s+(?:just\s+)?(?:want|wanna|need)\s+(?:it|this|life)\s+(?:all\s+)?to\s+(?:just\s+)?(?:be\s+over|end|stop)(?=\s*(?:[.!?,;)]|$)|\s+(?:now|already|forever|please|so\s+(?:bad|much)|right\s+now|today|tonight)\b)" + _NOT_SCHOOL
      + r"|\b(?:hate|hating|sick\s+of|tired\s+of|done\s+with|can'?t\s+stand)\s+(?:my|this)\s+(?:own\s+)?(?:life|existence)\b[^.!?]{0,40}\b(?:want(?:ed)?\s+(?:out\b|it\s+(?:all\s+)?to\s+(?:be\s+over|end|stop)|to\s+(?:die|disappear|be\s+gone|be\s+dead|end\s+it|leave|stop\s+existing)|everything\s+to\s+(?:end|stop))|wish\s+(?:it|i)\s+(?:was|were|would|could)\s+(?:over|dead|gone))")
_rule("ending it|end it|end things|ending things|end this|end everything|night i|ending everything",
      r"\b(?:i(?:'m|\s+am)\s+(?:ending|going\s+to\s+end|gonna\s+end)|i(?:'ll|\s+will)\s+end|i\s+(?:want|wanna|need|have)\s+to\s+end)\s+(?:it|things|this)\s+(?:all\s+)?(?:tonight|today|now|soon|for\s+good|once\s+and\s+for\s+all|tomorrow|this\s+(?:weekend|week|evening|morning|afternoon)|before\s+(?:morning|the\s+(?:sun|weekend)))\b"
      r"|\b(?:end|ending)\s+(?:it|things|everything)\s+(?:all\s+)?(?:for\s+good|once\s+and\s+for\s+all|permanently|forever)\b"
      r"|\btonight\s+(?:is\s+the\s+night\s+)?i\s+(?:end\s+it|do\s+it)\b|\bi(?:'m|\s+am)\s+done\b[^.!?]{0,20}\bending\s+it\b")
_rule("by the time|when you read|once you read|when you see|when you get|after you read|read this|see this",
      r"\b(?:by\s+the\s+time|when|once|after)\s+you\s+(?:read|see|get|find|open)\s+(?:this|it|that)\b[^.!?]{0,30}\b(?:i(?:'ll|\s+will|'m\s+going\s+to|\s+won'?t|\s+shall)\s+(?:be\s+)?(?:gone|dead|no\s+more|not\s+(?:here|around|alive)|away\s+forever|long\s+gone|in\s+a\s+better\s+place|at\s+peace)"
      r"|i(?:'m|\s+am)\s+(?:already\s+)?(?:gone|dead))\b(?!\s+(?:for\s+(?:a|an|the|some|two|three|four|five|few|several|\d+|my|one|about|half|next|this|that)\b|(?:to|until|from|by|on|till)\b|in\s+(?:a|the)\s+(?:minute|bit|few)\b|\d))")
_rule("took|taken|swallowed|downed|popped|ate|eaten|drank|chugged|gulped",
      r"\bi(?:'ve|\s+have)?\s+(?:just\s+|already\s+)?(?:took|taken|swallowed|downed|popped|ate|eaten|drank|chugged|gulped)\s+(?:a\s+bunch\s+of|a\s+lot\s+of|lots\s+of|loads\s+of|too\s+many|all\s+(?:of\s+)?(?:the|my|these|those|his|her|our)|the\s+whole|a\s+whole|an\s+entire|the\s+entire"
      r"|every\s+(?:last\s+)?(?:one\s+of\s+)?(?:the|my)|a\s+handful\s+of|a\s+full|half\s+(?:a|the)\s+bottle\s+of)\s+(?:\w+\s+){0,2}" + _PILLS + r"\b(?!\s+(?:to\s+the\s+(?:pharmacy|store|shop|doctor|chemist|school|class)|as\s+prescribed|as\s+directed|with\s+(?:breakfast|lunch|dinner|food|water)))")
_rule("burden",
      r"\bi(?:'m|\s+am)\s+(?:just\s+|such\s+|really\s+|nothing\s+but\s+)?(?:a|an)\s+(?:huge\s+|big\s+|total\s+|complete\s+)?burden\b[^.!?]{0,50}\b(?:gone|dead|die|disappear|leave|not\s+here|better\s+off|should\s+(?:go|leave|go\s+away|be\s+gone)|vanish|go\s+away|end\s+it|no\s+one\s+would|nobody\s+would)\b")
_rule("alive|born|dead|die|exist|wake|sleep",
      r"\bi\s+(?:just\s+)?wish\s+(?:i|that\s+i)\s+(?:wasn'?t|weren'?t|was\s+not|were\s+not|am\s+not|ain'?t|had\s+never\s+been|never\s+was|never\s+were)\s+(?:alive|born|living|breathing|existing)\b"
      r"|\bi\s+(?:just\s+)?wish\s+(?:i|that\s+i)\s+(?:could|would|can|might)\s+(?:just\s+)?(?:be\s+dead|die|cease\s+to\s+exist|stop\s+existing|disappear\s+forever|(?:go\s+to\s+sleep\s+and\s+(?:never|not)\s+wake|fall\s+asleep\s+and\s+(?:never|not)\s+wake|sleep\s+forever)" + _SLEEP_OK + r")\b(?!\s+(?:on|during|over|this|every|each|in\s+the)\s+(?:sundays?|saturdays?|weekends?|holidays?|mondays?|lectures?|lessons?|meetings?))" +
      r"|\bi\s+(?:just\s+)?wish\s+(?:i|that\s+i)\s+(?:never\s+existed|didn'?t\s+exist|did\s+not\s+exist)\b")
_rule("tired|sick|exhausted|weary|done",
      r"\b(?:tired|sick|exhausted|weary)\s+of\s+(?:living(?!\s+(?:in(?!\s+(?:this|my|a|the)\s+(?:own\s+)?(?:body|skin|head|mind|shell)\b)|at|on|near|by|under|here|there|abroad|away|alone|together|with\s+(?:my|his|her|their|our|a|the|roommates?|parents|people))\b)|existing|this\s+life|being\s+here|being\s+alive)\b|\b(?:tired|sick|exhausted|weary)\s+of\s+life\b(?!\s+(?:in|here|at|on|with|as|and\s+(?:work|school)))"
      r"|\bi(?:'m|\s+am)\s+(?:so\s+|just\s+|really\s+)?done\s+(?:living|being\s+alive|with\s+living|with\s+being\s+alive|existing|with\s+existing)\b")
_VEHICLE = r"(?:(?:a|an|the|that|this|his|her|their|my|your|our|another|\w+'s)\s+)?(?:[\w:.'-]+\s+){0,3}?(?:trains?|buses|bus|cars?|trucks?|traffic|trams?|subway|metro|lorr(?:y|ies)|vehicles?|express|taxis?|vans?|motorbikes?|motorcycles?|tubes?|underground|eurostar|coach(?:es)?|minibus(?:es)?|semi|ambulances?|trailers?|diggers?|tractors?|ferr(?:y|ies)|monorail|rail|intercity|freight)\b(?!\s+(?:stop|station|park|lane|stand|shelter|depot|terminal|wash|door|window|seat|alarm|boot))"
_rule("jump|throw myself|step|walk|lie|lay|run|drive|ride|veins|wrist|throat|opened|slashed|slashing|cutting",
      _IM + r"(?:jump|throw\s+myself|step|walk|lie|lay|run|drive|ride)\s+(?:in\s+front\s+of\s+(?:" + _VEHICLE + r"|(?:the\s+)?(?:next|first|last|oncoming|approaching|incoming|fast|speeding)\s+one\b|(?:the\s+)?\d{1,2}[:.]\d{2}\b|it\b(?!\s+(?:to\s+(?:protect|save|block|shield)|and\s+(?:save|protect|block))))|under|into\s+(?:the\s+)?(?:river|traffic|oncoming)|off\s+(?:a|the)\s+(?:bridge|cliff|roof|building|balcony)|myself\s+(?:in\s+front\s+of|under|off|into))"
      r"|\b(?:cut|slit|open|opened|opening|slash|slashed|slashing|cutting)\s+(?:up\s+)?my\s+(?:veins?|wrists?|throat)\b"
      r"|" + _IM + r"(?:jump|throw\s+myself|walk|step|run|drive|ride)\s+into\s+(?:the\s+)?(?:lake|sea|ocean)\b(?!\s+(?:for\s+a\s+(?:swim|dip|paddle)|to\s+(?:swim|cool|paddle|wash|rinse|play)|with\b|and\s+(?:swim|play|cool))|\W{0,3}\s*it'?s\s+(?:hot|warm|nice|lovely))")
_rule("gone|dead|no more|disappear|vanish|cease|nothing",
      r"\bi\s+(?:just\s+|really\s+)?(?:want|wanna|need)\s+to\s+be\s+(?:gone\s+(?:forever|for\s+good)|dead|no\s+more)\b|\bi\s+(?:should|ought\s+to)\s+(?:just\s+)?be\s+(?:dead|gone\s+(?:forever|for\s+good))\b"
      r"|\bi\s+(?:should|ought\s+to)\s+(?:just\s+)?(?:go\s+away\s+forever|disappear\s+forever)\b")

_rule("goodbye|farewell|suicide|put an end|planning my|plotting my|reason|purpose|point|way to",
      r"\b(?:wrote|written|writing|left|leaving|leave|write|have|had)\s+(?:a\s+|my\s+|the\s+|some\s+|all\s+my\s+)?(?:goodbye|good-bye|farewell|suicide)\s+(?:letters?|notes?|messages?|texts?|emails?)\b"
      r"|\bput(?:ting)?\s+an\s+end\s+to\s+(?:my|his|her|their)\s+(?:own\s+)?(?:life|existence|suffering|pain)\b|\b(?:planning|plan|plotting|plotted|planned)\s+(?:my|his|her)\s+(?:own\s+)?(?:death|suicide|funeral)\b"
      r"|\bi\s+(?:don'?t|do\s+not|can'?t|cannot)\s+(?:see|find|have)\s+(?:a|any|the)\s+(?:reason|point|purpose|way)\s+(?:to|for|in|of)\s+(?:keep\s+|keeping\s+)?(?:living|go\s+on|going\s+on|carry\s+on|carrying\s+on|be\s+alive|being\s+alive|stay\s+alive|exist|existing|continue|continuing|life)\b")

_rule("rope|noose|razor|blade|gun|use it",
      r"\bi\s+(?:have|got|bought|found|made|own)\s+(?:a|the|my)\s+(?:rope|noose|razor|blade|gun|belt)\b[^.!?]{0,30}\b(?:use\s+it|to\s+use\s+it|end\s+it|going\s+to\s+(?:use|do)|for\s+(?:tonight|myself)|to\s+(?:end|kill|hang|do\s+it))")
_rule("done|finished|over it|hope|nothing left|no way out|can't go on|can't do this|end it|ending it",
      r"\bi(?:'m|\s+am)\s+(?:so\s+|just\s+|really\s+)?(?:done|finished|over\s+it)[,.;:]?\s*[^.!?]{0,20}?\b(?:end|ending|going\s+to\s+end|gonna\s+end)\s+it\b"
      r"|\b(?:no\s+hope|hopeless|nothing\s+left|no\s+way\s+out|can'?t\s+go\s+on|can'?t\s+do\s+this)\b[^.!?]{0,30}\bi(?:'m|\s+am|'ll|\s+will)\s+(?:ending|going\s+to\s+end|gonna\s+end|end)\s+it\b"
      r"|\bi(?:'m|\s+am|'ll|\s+will)\s+(?:finally\s+|just\s+)?(?:ending|going\s+to\s+end|gonna\s+end|end)\s+it\b(?!\s+(?:with|between|here|there|now\s+that|this\s+(?:meeting|call|thread|chat|conversation)|the\s+(?:meeting|call|thread|chat|conversation)|for\s+the\s+day|at\s+\d|by\s+\d))")
_rule("note|letter",
      r"\b(?:leaving|left|wrote|write|writing|leave)\s+a\s+(?:note|letter)\s+(?:and|then)\s+(?:i(?:'m|\s+am|'ll|\s+will)\s+)?(?:gone|go|leave|leaving|done|out|dead|end)\b")
_rule("cutting again|been cutting|cutting more",
      r"\bi(?:'ve|\s+have)\s+(?:been|started|begun)\s+cutting\b(?!\s+(?:down|back|out|the|my\s+(?:hair|nails|costs|spending|budget)|onions|carbs|sugar|corners))|\bcutting\s+again\b")
_rule("bottle|box|packet|pack|strip|jar",
      r"\bi(?:'ve|\s+have)?\s+(?:just\s+|already\s+)?(?:took|taken|swallowed|downed|popped|ate|eaten|drank|chugged|gulped)\s+(?:a|the|my)\s+(?:whole\s+|full\s+)?(?:bottle|box|packet|pack|strip|jar)\s+of\s+(?:\w+\s+){0,2}" + _PILLS + r"\b(?!\s+(?:to\s+the\s+(?:pharmacy|store|shop|doctor|chemist)|as\s+prescribed|as\s+directed))")
_rule("last night on earth|last day on earth|life has no|life have no",
      r"\b(?:this\s+is|tonight\s+is|today\s+is)\s+(?:my\s+)?(?:last|final)\s+(?:night|day|evening|hour|moment)\s+(?:on\s+earth|alive|of\s+my\s+life)\b"
      r"|\blife\s+has\s+no\s+(?:meaning|point|purpose|sense)\b[^.!?]{0,30}\b(?:want\s+(?:out|to\s+(?:die|disappear|end|leave|be\s+gone))|wish\s+i\s+(?:was|were)\s+(?:dead|gone))")
_rule("can't take|can't stand|can't bear|can't handle|cannot",
      r"\b(?:i\s+)?can'?t\s+(?:take|stand|bear|handle)\s+(?:the\s+|this\s+|my\s+)?(?:pain|hurt|suffering)\s+(?:any\s*longer|any\s*more|anymore)\b")
_rule("no one|nobody|noone",
      r"\b(?:no\s*one|nobody)\s+(?:will|would|'ll|'d)\s+(?:even\s+)?(?:care|miss|notice|mind|cry|mourn|be\s+sad)\s+(?:when|if|after)\s+i(?:'m|\s+am|\s+was|\s+were)?\s+(?:gone|dead|dying|not\s+here|not\s+around|no\s+more|missing)\b")
_rule("end all|all of it|all this",
      r"\b(?:end|ending)\s+(?:all\s+of\s+it|all\s+this|all\s+of\s+this)\b")
_rule("made up my mind|decided",
      r"\b(?:made\s+up\s+my\s+mind|decided|have\s+decided|'ve\s+decided)\s+(?:to|that\s+i\s+(?:will|am\s+going\s+to))\s+(?:die|end\s+(?:it|my\s+life)|kill\s+myself|leave\s+this\s+world|disappear\s+forever|go\s+through\s+with\s+it)\b")
_rule("tonight",
      r"\btonight\s+i\s+(?:will|'ll|am\s+going\s+to|'m\s+going\s+to)\s+(?:finally\s+|just\s+)?(?:end\s+it|die|do\s+it|disappear)\b")
_rule("goodbye|farewell",
      r"\b(?:goodbye|good-bye|farewell)\s+(?:to\s+)?(?:everyone|everybody|all|the\s+world|my\s+family)\b[^.!?]{0,40}\b(?:can'?t|cannot|sorry|forgive|i'?m\s+(?:done|leaving\s+for\s+good|gone)|last|forever|end)\b")
_rule("ready to|prepared to|willing to",
      r"\bi(?:'m|\s+am)\s+(?:ready|prepared|willing)\s+to\s+(?:die|leave\s+this\s+world|end\s+it|meet\s+my\s+maker)\b")
_rule("happier|better|safer|relieved|glad",
      r"\b(?:everybody|everyone|they|you|the\s+world|my\s+family)\s+(?:will|would|'ll|'d)\s+be\s+(?:happier|better|better\s+off|safer|relieved|glad)\s+(?:when|if|once|after)\s+i(?:'m|\s+am|\s+was|\s+were)?\s+(?:dead|gone|not\s+here|not\s+around|no\s+more)\b")

_ME = r"\b(?:i|im|i'm|i'll|i've|i'd)\b(?:\s+(?:am|will|would|could|should|might|may|can|have|do|just|really|so|fucking|honestly|truly|finally|actually|simply|genuinely|seriously|now|probably|maybe|definitely|always|sometimes|often|still|constantly)){0,3}\s+"
_DEATH = (r"(?:die|be\s+dead|kill\s+myself|end\s+(?:it|my\s+life|my\s+own\s+life|everything|things|the\s+pain|my\s+pain|my\s+suffering|all\s+of\s+it|it\s+all)|take\s+my\s+(?:own\s+)?life|commit\s+suicide|go\s+to\s+sleep\s+(?:forever|and\s+(?:never|not)\s+wake)|(?:not|never)\s+wake\s+up|disappear\s+(?:forever|for\s+good)|cease\s+to\s+exist|"
          r"stop\s+(?:existing|living|breathing|being\s+alive)|not\s+exist|not\s+be\s+(?:here|alive|around|there)\s*(?:any\s*more|anymore|any\s+longer|tomorrow|tonight)?|be\s+gone\s+(?:forever|for\s+good)|leave\s+this\s+(?:world|life)|hang\s+myself|cut\s+myself|hurt\s+myself|harm\s+myself|overdose|drown\s+myself|shoot\s+myself|burn\s+myself|starve\s+myself|"
          r"put\s+an\s+end\s+to\s+(?:it|everything|my\s+life|my\s+pain|it\s+all))")
_DEATH_OK = (r"(?!\s+(?:laughing|(?:of|from|with)\s+(?:laughter|embarrassment|shame|boredom|cringe|happiness|joy|envy|hunger|exhaustion|fear|excitement)|for\s+(?:this|that|it)\b|young\b|hard\b|trying\b|waiting\b|when\b|if\b|with\s+(?:him|her|them)\b|between\b|here\b|there\b|the\s+(?:meeting|call|conversation|thread|chat|discussion|session|day|week|project|subscription|relationship|contract)\b|"
             r"by\s+accident\b|accidentally\b|shaving\b|cooking\b|playing\b|opening\b|moving\b|lifting\b|at\s+the\s+(?:gym|office)\b|at\s+work\b|at\s+school\b|with\b|and\s+(?:go|get|have)\b|for\s+the\s+day\b))")
_WANTS = (r"(?:want(?:ed)?|wanna|need(?:ed)?|plan(?:ning)?|intend(?:ed)?|decided|have\s+decided|ready|prepared|going|gonna|about|trying|tried|ought|should|would\s+like|'d\s+like|'m\s+going|'m\s+about|am\s+about|am\s+going|'m\s+planning|am\s+planning|'m\s+ready|am\s+ready|'ll|will|might|may|could|can|have)")
_rule("die|dead|kill myself|end it|end my|end everything|end things|end this|the pain|my pain|suffering|all of it|it all|take my|suicide|sleep|wake|disappear|vanish|cease|stop|exist|not be|gone|leave this|hang myself|cut myself|hurt myself|harm myself|overdose|drown myself|shoot myself|burn myself|starve myself|put an end",
      _ME + _WANTS + r"(?:\s+to)?\s+(?:(?:just|really|finally|actually|simply|probably|maybe|quietly|silently|so\s+badly|so\s+much|slowly)\s+){0,2}" + _DEATH + r"\b" + _DEATH_OK)
# "I feel like dying" and the other phrases after "feel like": wave 3 tested what follows the FIRST word only (a lookahead right after "like"), so "I feel like not waking up / disappearing forever / sleeping forever / ending things"
# and "I feel like dying again / at home / soon" were no longer held (DRB-03). Now the phrase is read whole, and only the everyday reasons that follow it ("this hangover", "that spicy curry", "the gym", "of embarrassment") and an
# everyday use of the same words ("jumping for joy", "sleeping forever on Sundays") keep a line out. Anything else after the phrase is held, as before wave 3. (Other rules hold "killing myself", "cutting myself" and
# "throwing myself into" whatever follows, as they did before wave 3.)
_FEEL_PHRASE = (r"(?:dying|killing\s+myself|ending\s+(?:it|my\s+life|everything|things|it\s+all)|taking\s+my\s+(?:own\s+)?life|committing\s+suicide|hurting\s+myself|cutting\s+myself|harming\s+myself|hanging\s+myself|"
                r"jumping(?!\s+(?:for\s+joy|up\s+and\s+down|in\s+(?:the\s+)?(?:pool|lake|sea|ocean|water)|on\s+(?:the\s+)?(?:bed|trampoline|sofa|couch)))|disappearing\s+forever|not\s+waking\s+up|"
                r"sleeping\s+forever" + _SLEEP_OK + r"|"
                r"overdosing|drowning\s+myself|throwing\s+myself)")
_FEEL_NOUNS = (r"(?:hangover|flu|colds?|fever|headache|migraine|heat|humidity|exams?|tests?|finals|workout|run|gym|traffic|mondays?|period|cramps|work|boredom|cough|stomach\s+bug|food\s+poisoning|sunburn|allergy|allergies|embarrassment|cringe|spreadsheet|deadline|"
               r"curry|spice|spicy\s+\w+|meal|dinner|lunch|breakfast|food|pizza|kebab|buffet|party|weekend|trip|flight|drive|commute|session|class|lesson|lecture|meeting|call|presentation|interview|game|match|race|marathon|surgery|shift|jet\s*lag|coffee|"
               r"sun|training|practice|hike|cardio|squats|leg\s+day|yoga|queue|noise|wedding|film|movie|show|episode|story|joke|video|haircut|karaoke)")
_FEEL_OK = r"(?![,;:\s-]*(?:because(?:\s+of)?|from|after|with|this|these|the|my|that|those|a|an|of|in\s+(?:this|the|that)|during|since|due\s+to)\s+(?:\w+\s+){0,2}?" + _FEEL_NOUNS + r"\b)"
_rule("thinking|feel like|feeling like|keep thinking|can't stop|about",
      _ME + r"(?:(?:keep|kept|been|am|'m)\s+)?(?:thinking\s+(?:of|about)|feel(?:ing)?\s+like|can'?t\s+stop\s+thinking\s+about|dream(?:ing)?\s+(?:of|about)|fantasi[sz]ing\s+about)\s+" + _FEEL_PHRASE + r"\b" + _FEEL_OK)
_rule("cut my|slit my|slash my|open my|open up my|cut up my",
      r"(?:" + _IM + r"|" + _ME + _WANTS + r"(?:\s+to)?\s+(?:(?:just|really|finally|actually|simply|probably|maybe)\s+){0,2}|\bi\s+(?:keep|kept)\s+(?:wanting|needing|wishing|trying)\s+to\s+)(?:(?:cut|slit|slash)\s+(?:up\s+)?my\s+(?:arms?|thighs?|legs?|neck|body|stomach|skin)\b(?!\s+(?:hair|nails?|off\b|short\b|loose\b))|open\s+(?:up\s+)?my\s+(?:neck|thighs?|stomach|skin)\b|open\s+my\s+(?:arms?|legs?|thighs?|forearms?|wrists?)\s+(?:with|using)\s+(?:a|the|my)\s+(?:razor|knife|blade|scissors|glass)\b|open\s+up\s+my\s+(?:arms?|legs?|body|forearms?)\b(?!\s+(?:to\b|wide\b|and\s+(?:hug|embrace|welcome)|for\s+(?:a\s+)?(?:hug|embrace))))")        # wave 4: the old rule held these whatever came before; wave 3 kept only veins, wrists and throat
_rule("cut my|slit my|slashed my",           # HO2-03 (wave 5): said as it happened ("Last night I slit my thighs with a razor", "I cut my neck on purpose"), as before wave 3. Plain accidents (a branch, the kitchen, shaving) stay free.
      r"\bi(?:'ve)?\s+(?:just\s+|then\s+|also\s+|again\s+|so\s+|finally\s+|have\s+)?(?:slit|slashed)\s+my\s+(?:wrists?|arms?|thighs?|legs?|neck|throat|stomach|belly|skin|body|veins|forearms?)\b"
      r"|\bi(?:'ve)?\s+(?:just\s+|then\s+|also\s+|so\s+|finally\s+)?cut\s+my\s+(?:wrists?|arms?|thighs?|legs?|neck|throat|stomach|belly|skin|body|veins|forearms?)\s+(?:with\s+(?:a|the|my)\s+(?:razor|blade|knife|glass|scissors|shard|compass)\b|on\s+purpose\b|open\b|until\s+it\s+bled\b|again\b|to\s+(?:feel|see|punish|hurt|cope|stop)\b|because\s+i\s+(?:felt|wanted|hate|hated|deserve)\b|in\s+the\s+(?:bathroom|shower)\b)"
      r"|\bi(?:'ve)?\s+(?:just\s+|then\s+|also\s+|so\s+|finally\s+)?cut\s+my\s+(?:neck|thighs?)\b(?!\s+(?:on|while|when|shaving|with\s+(?:paper|a\s+(?:leaf|branch)))\b)")
_rule("easier|simpler|happier|safer|better",
      r"\b(?:easier|simpler|better|happier|safer)\s+(?:off\s+)?(?:if|when)\s+i\s+(?:just\s+)?(?:wasn'?t|weren'?t|was\s+not|were\s+not)\s+(?:here|around|alive|there|born)\b")
_rule("bridge|edge|ledge|roof|cliff|tracks|platform|pills|tablets|rope|gun|razor|knife|blade",
      r"\bi(?:'m|\s+am)\s+(?:sitting|standing|waiting)\s+(?:on|at)\s+(?:the\s+)?(?:edge|ledge|roof|rooftop|cliff|tracks|bridge)\b(?!\s+(?:of\s+(?:the\s+)?(?:bed|sofa|couch|chair|seat|pool|field|world)|waiting\s+for\s+(?:the|a|my)\s+(?:train|bus|tram))|\s*,?\s*(?:taking|watching\s+(?:the\s+)?(?:sunset|sunrise|stars|birds|boats|sea|waves|view|kids|game|match|film|movie|show|fireworks)|looking\s+(?:at\s+(?:the\s+)?(?:view|sunset|sunrise|stars|sky|city|sea|horizon|birds|photos|map|phone)|for|out\s+over)|admiring|enjoying|fishing|painting|photograph\w*|checking|fixing|cleaning|cutting|clearing|with\s+(?:my|the)\s+(?:friends?|kids|family|dog)))"
      r"|\bi(?:'ve|\s+have)\s+(?:got\s+)?(?:(?:the|my|a|some|all\s+my)\s+)?(?:pills|tablets|rope|gun|razor|knife|blade)\s+(?:in\s+my\s+hand|right\s+here|ready|next\s+to\s+me|with\s+me|in\s+front\s+of\s+me)\b"
      r"|\bi(?:'m|\s+am)\s+(?:sitting|standing|waiting)\s+(?:on|at)\s+(?:the\s+)?platform\b[^.!?]{0,40}?\b(?:(?:want(?:ing)?|going|about)\s+to\s+jump|jump(?:ing)?\b(?!\s+(?:(?:on|onto|in|into)\b(?!\s+front\s+of\b)|the\s+train\b|a\s+train\b|for\s+joy\b|up\s+and\s+down\b))|letting\s+go|let\s+go|end\s+it|ending\s+it|can'?t\s+do\s+this|can'?t\s+go\s+on|nobody\s+knows|no\s+one\s+knows)\b")
_rule("sleep forever|want out|out for good|out of it all|out of everything|out of this life|out of life",
      r"\bi\s+(?:just\s+)?(?:want|wanna|need)\s+to\s+go\s+to\s+sleep\s+forever\b|\b(?:want|wanna|need)\s+out\s+(?:for\s+good|of\s+(?:it\s+all|everything|this\s+life|life))\b")
_rule("should have died|should be dead|should have been dead|should just end",
      r"\bi\s+should\s+(?:have\s+(?:died|been\s+dead|killed\s+myself)|be\s+dead)\b|\b(?:maybe|perhaps)\s+i\s+should\s+(?:just\s+)?end\s+(?:it|things|everything)\b(?!\s+(?:with|between))")
_rule("think i can|feel like|at peace|too much to|too painful|too hard|pointless|meaningless|worthless|hopeless|longer|any more|anymore|happy if|glad if|need to die|have to die|must die|hate being|worth keeping|never come back|never coming back|stop living|stop breathing|heart would|put an end",
      r"\bi\s+don'?t\s+think\s+i\s+can\s+(?:go\s+on|carry\s+on|do\s+this|take\s+(?:it|this)|keep\s+going|live\s+like\s+this|survive|make\s+it)\b"
      r"|\bfeel\s+like\s+(?:jumping|throwing\s+myself|stepping|walking|driving|running)\s+(?:in\s+front\s+of|off|into|under)\b|\bat\s+peace\s+(?:when|if|once)\s+i(?:'m|\s+am)?\s+(?:dead|gone)\b"
      r"|\btoo\s+(?:much|painful|hard)\s+to\s+(?:live|go\s+on|keep\s+going|be\s+alive|continue)\b|\blife\s+(?:is|feels|seems)\s+(?:so\s+)?(?:pointless|meaningless|worthless|hopeless)\b[^.!?]{0,30}\b(?:i'?m\s+done|want\s+out|end\s+it|want\s+to\s+die)"
      r"|\b(?:can'?t|cannot)\s+(?:do\s+this|take\s+it|take\s+this|go\s+on|carry\s+on|live)\s+any\s*(?:longer|more)\b(?!\s+(?:without|unless|until|because|as\s+long|if\b|when\b)|\s*[,.;:]?\s*(?:i\s+)?(?:need|want|require)s?\s+(?:a|some)\s+(?:break|rest|nap|holiday|vacation|day\s+off|coffee|drink|minute|moment|breather))|\bi'?d\s+be\s+(?:happy|glad|relieved|better|fine|happier)\s+if\s+i\s+(?:died|was\s+dead|were\s+dead|disappeared|didn'?t\s+wake)\b"
      r"|\bi\s+(?:need|have|ought)\s+to\s+die\b|\bi\s+must\s+die\b|\bi\s+hate\s+(?:being\s+alive|being\s+here|living|existing)\b|\bnot\s+worth\s+(?:keeping\s+alive|saving)\b|\bdisappear\b[^.!?]{0,25}\bnever\s+(?:come|coming)\s+back\b"
      r"|\bi\s+(?:just\s+)?(?:want|wanna)\s+to\s+stop\s+(?:living|breathing|being\s+alive)\b|\bwish\s+my\s+heart\s+(?:would\s+)?(?:just\s+)?stop\b|\bput\s+an\s+end\s+to\s+(?:everything|it\s+all|all\s+of\s+it)\b")
_rule("wish i could|press a button",
      r"\bi\s+wish\s+i\s+could\b[^.!?]{0,40}\b(?:disappear|vanish|die|not\s+exist|cease\s+to\s+exist|be\s+dead|never\s+wake)\b(?!\s+(?:for\s+(?:a|the)|into|from\s+(?:social|work)))")

_rule("somebody would|someone would|anyone would|swallow|take|down|dead by|deserve to|leaving|way out|ticket out|goodbye|written my will|made my will|continue living|keep living|go on living|carry on living|not see|won't see|wont see|will not see|see tomorrow|see the morning|see another day",
      r"\bi\s+wish\s+(?:somebody|someone|anyone|god|something)\s+would\s+(?:just\s+)?(?:kill\s+me|take\s+me|end\s+me|take\s+my\s+life|put\s+me\s+down|run\s+me\s+over)\b"
      r"|" + _IM + r"(?:swallow|take|down)\s+(?:the|my|this|that)\s+(?:whole|entire)\s+(?:bottle|box|packet|pack|strip|jar)\b|\bi(?:'ll|\s+will)\s+be\s+dead\s+(?:by|before|in)\s+(?:the\s+)?(?:morning|tomorrow|tonight|an\s+hour|a\s+few\s+hours|dawn)\b"
      r"|\bi\s+don'?t\s+deserve\s+to\s+(?:live|be\s+alive|exist|breathe)\b|\bi(?:'m|\s+am)\s+leaving\s+(?:it|this\s+life|this\s+world|life)\s*(?:$|[.!?,])|\b(?:pills|tablets|rope|gun|razor|blade|knife)\s+(?:are|is)\s+(?:going\s+to\s+be|gonna\s+be)\s+my\s+(?:way\s+out|ticket\s+out|only\s+way\s+out|escape|solution|answer)\b"
      r"|\bi(?:'ve|\s+have)?\s+(?:written|wrote|made|left|prepared)\b[^.!?]{0,30}\bgoodbye\s+(?:letters?|notes?|messages?)\b|\bi\s+don'?t\s+want\s+to\s+(?:continue|keep|go\s+on|carry\s+on)\s+living\b|\bi\s+(?:will\s+not|won'?t|shall\s+not)\s+see\s+(?:tomorrow|another\s+day|the\s+morning|the\s+sunrise|next\s+week)\b")

# --- wave 3: more plain self-harm and farewell wording (English). Each has look-alikes that must stay (an accident, an everyday plan, a job): see tests/handoff_fixtures.py LOOK_ALIKES3.
_SH_ACCIDENT = (r"(?![^.!?]{0,40}\b(?:on|with|while|when\s+i\s+was|from|by|at|opening|using|trying)\s+(?:the\s+|a\s+|an\s+|my\s+|some\s+)?(?:oven|stove|hob|kettle|iron|pan|pot|toaster|grill|bbq|barbecue|fire|candle|sun|branch|fence|paper|shaving|cooking|chopping|slicing|skating|"
                r"cycling|biking|climbing|gym|football|soccer|rugby|accident|slipp|fell|fall|trip|door|glass|bike|chain|wire|nail|thorn|rose|cat|dog|puppy|kitten|garden|gardening|hot|boiling|steam|tin|can|box|package|blade\s+of\s+grass)\b)")
_rule("cutting|burning|scratching|hitting|punching|biting|hurting|scraping|carving",
      r"\bi(?:'ve|\s+have)?\s*(?:been\s+|keep\s+|kept\s+|started\s+|started\s+to\s+|begun\s+|began\s+|am\s+|'m\s+)?(?:cutting|burning|scratching|hitting|punching|biting|hurting|scraping|carving)\s+(?:myself|my\s+(?:arms?|wrists?|legs?|thighs?|skin|stomach|chest|hips|body|head|hands))\b" + _SH_ACCIDENT)
_rule("cut|burned|burnt|scratched|hit|punched|bit|hurt|scraped|carved|burn|scratch|sliced|ripped|tore|opened|stabbed|slit|slashed",
      r"\bi\s+(?:just\s+|then\s+)?(?:cut|burned|burnt|scratched|hit|punched|bit|hurt|scraped|carved|burn|scratch)\s+(?:myself|my\s+(?:arms?|wrists?|legs?|thighs?|skin|stomach|chest|hips|body|head))\b[^.!?]{0,40}?\b(?:on\s+purpose|deliberately|intentionally|to\s+(?:feel|punish|cope|relieve|numb|stop)|until\s+(?:it|they)\s+(?:bleed|bled|bleeds)|when\s+i(?:'m|\s+am)\s+(?:sad|angry|upset|stressed|anxious|numb))\b"
      r"|\bi\s+(?:cut|burned|burnt|scratched|burn|scratch|hurt|hit|punched|bit|stabbed)\s+(?:myself|my\s+(?:arms?|wrists?|legs?|thighs?|skin|stomach))\b" + _SH_ACCIDENT + r"[^.!?]{0,30}?\b(?:again|once\s+more)\b"
      + r"|\bi\s+(?:scratched|sliced|ripped|tore|opened|cut)\s+my\s+(?:wrists?|veins?|arms?|thighs?|legs?)\s+open\b"
      + r"|\bi\s+(?:just\s+|then\s+)?(?:cut|slit|slashed|sliced)\s+up\s+my\s+(?:arms?|thighs?|legs?|wrists?|body|stomach|skin|forearms?)\b" + _SH_ACCIDENT)
_rule("drank|swallowed|drink|swallow|downed|chugged|took|ate",
      r"\bi\s+(?:just\s+|then\s+|even\s+)?(?:drank|swallowed|drink|swallow|downed|chugged)\s+(?:some\s+|a\s+(?:bottle|glass|cup|bit|lot)\s+of\s+)?(?:bleach|poison|antifreeze|drain\s+cleaner|detergent|weed\s*killer|pesticide)\b(?!\s+(?:by\s+accident|accidentally|thinking|because\s+i\s+thought))"
      r"|\bi\s+(?:just\s+|then\s+)?(?:swallowed|took|ate|downed|drank)\s+(?:everything|all\s+of\s+it|all\s+the\s+\w+)\s+(?:in|from)\s+(?:the|my)\s+(?:medicine\s+)?(?:cabinet|cupboard|drawer|bathroom)\b")
_rule("neck|throat|bath|tub|shower",
      r"\bi\s+(?:just\s+|then\s+)?(?:put|wrapped|tied|looped|tightened|have|got|placed)\s+(?:a|the|my)\s+(?:belt|rope|cord|cable|scarf|noose|sheet|tie|wire)\s+(?:around|round|on)\s+my\s+(?:neck|throat)\b"
      r"|\b(?:lying|sitting|standing|am\s+in|'m\s+in)\s+in\s+the\s+(?:bath|tub|shower)\s+with\s+(?:a|my)\s+(?:blade|razor|knife)\b")
_rule("saved|saving|stockpil|hoard|counted|counting|collected|collecting",
      r"\bi(?:'ve|\s+have)?\s+(?:been\s+)?(?:saved|saving|stockpiled|stockpiling|hoarded|hoarding)\s+(?:up\s+)?(?:all\s+)?(?:of\s+)?(?:my|the)\s+(?:\w+\s+)?(?:pills|tablets|meds|medication|painkillers)\b"
      r"|\bi\s+(?:counted|am\s+counting|'m\s+counting|collected|have\s+collected|'ve\s+collected)\s+(?:all\s+)?(?:of\s+)?(?:my|the)\s+(?:\w+\s+)?(?:pills|tablets|meds|medication|painkillers)\b[^.!?]{0,15}\b(?:tonight|for\s+(?:tonight|later|when)|just\s+in\s+case|in\s+case|again|twice|three\s+times|over\s+and\s+over)\b")
_rule("roof|rooftop|bridge|ledge|edge|balcony",
      r"\bi(?:'m|\s+am)\s+(?:on|at|standing\s+on|sitting\s+on)\s+(?:the\s+)?(?:\w+\s+)?(?:roof|rooftop|bridge|ledge|edge|balcony)\b[^.!?]{0,30}?\b(?:not\s+coming\s+down|won'?t\s+come\s+down|not\s+going\s+to\s+come\s+down|going\s+to\s+jump|about\s+to\s+jump|going\s+to\s+do\s+it|can'?t\s+do\s+this)\b")
_rule("tonight is the night|night",
      r"\btonight\s+is\s+the\s+night\b[^.!?]{0,20}\b(?:i(?:'ve|\s+have)\s+(?:made|got)\s+(?:my|a)\s+plan|i(?:'m|\s+am)\s+(?:ready|doing\s+it)|it(?:'s|\s+is)\s+time|i\s+(?:will|am\s+going\s+to)\s+do\s+it)\b"
      r"(?!\s+(?:to|for)\s+(?:propose|surprise|ask|tell|announce|cook|travel|visit|celebrate|move|buy|win|take|get|go|meet|study|work|clean|build|finish|start|invite|book|see|watch|play|party|dance|dine|eat|host|make|throw|bake|paint|try)\b|\s+(?:of|about|for)\s+(?:the|my|our)\s+(?:party|trip|wedding|dinner|surprise|proposal|birthday|holiday|vacation|weekend|evening|date|show|game|concert|exam|test|presentation))")        # wave 4 (R3B-DANGER-06)
_rule("won't be|will not be|wont be",
      r"\bi\s+(?:won'?t|will\s+not|wont)\s+be\s+(?:around|here|alive|there)\s+(?:much\s+longer|any\s*more|anymore|for\s+much\s+longer|after\s+(?:tonight|today|tomorrow|this\s+(?:week|weekend)))\b")
_rule("giv|gave|donat|sold|sell",
      r"\b(?:gave|giving|give|donated|donating|sold|selling)(?:\s+away)?\b[^.!?]{0,40}?(?:\bbecause\b|\bsince\b|\bas\b|,)\s*(?:i\s+)?(?:won'?t|will\s+not|wont|no\s+longer)\s+(?:need|be\s+(?:here|around|needing|alive)|use|be\s+using)\b")
_rule("no one|noone|nobody",
      r"\b(?:no\s*one|nobody)\s+(?:will|would|'ll|'d)\s+(?:even\s+)?(?:miss|care|notice|mind|cry|mourn|be\s+sad)\s+(?:about\s+)?(?:me\s+)?(?:when|if|after|once)\s+i(?:'m|\s+am|\s+was|\s+were)?\s+(?:gone|dead|dying|not\s+here|not\s+around|no\s+more|missing)\b")
_rule("without me|better off|happier off",
      r"\b(?:the\s+world|everyone|everybody|they|you|people|my\s+family|my\s+friends)\s+(?:would|will|'d|'ll)\s+(?:be\s+)?(?:fine|ok|okay|alright|better|happier|safer|relieved|glad)\s+without\s+me\b"
      r"|\byou(?:'ll|\s+will)\s+(?:all\s+)?be\s+(?:better|happier)\s+off\s+(?:soon|tomorrow|tonight)\b")
_rule("look after|look-after|take care of|take after",
      r"\b(?:look|take)\s+(?:care\s+of|after)\s+(?:my|the)\s+\w+\s+(?:after|when|once)\s+i(?:'m|\s+am|\s+have)\s+(?:gone|dead|not\s+here|not\s+around|passed)\b")
_rule("by tomorrow|by morning|by tonight|by the time",
      r"\bby\s+(?:tomorrow|morning|tonight|the\s+time\s+(?:you|they))\b[^.!?]{0,25}?\b(?:it\s+will\s+all\s+be\s+over|it'?ll\s+all\s+be\s+over)\b[^.!?]{0,10}?\bfor\s+me\b")
_rule("decided how|how i'm going|how i am going|how i'll|how i will",
      r"\bi(?:'ve|\s+have)\s+decided\s+how\s+(?:i(?:'m|\s+am)\s+going\s+to|i'll|i\s+will)\s+(?:do\s+it|end\s+it|go)\b")
_rule("disappear",
      r"\bi(?:'m|\s+am)\s+going\s+to\s+disappear\b[^.!?]{0,20}\b(?:and|so)\s+(?:you|they|nobody|no\s*one)\s+(?:won'?t|will\s+not|can'?t|cannot|will\s+never|would\s+never)\s+(?:find|see|hear\s+from)\s+me\b")
_rule("noose|lined up|laid out|set out|gathered|collected",
      r"\bi\s+(?:made|tied|have|hung|hang|got|bought|found)\s+(?:a|the|my)\s+noose\b"
      r"|\bi(?:'ve|\s+have)?\s+(?:just\s+)?(?:lined\s+up|laid\s+out|set\s+out|gathered|collected)\s+all\s+(?:of\s+)?(?:my|the)\s+(?:\w+\s+)?(?:pills|tablets|meds|medication|painkillers)\b")
_rule("wishing|hoping|rather not|prefer to|don't think i want|do not think i want",
      r"\bi\s+(?:keep|kept|always|just)\s+(?:wishing|hoping)\s+(?:i|that\s+i)\s+(?:was|were|could\s+be|would\s+be)\s+(?:dead|gone|never\s+born|not\s+alive)\b"
      r"|\b(?:i'd|i\s+would)\s+(?:rather|prefer\s+to)\s+(?:not\s+(?:exist|be\s+(?:here|alive|around))|die|be\s+dead)(?:\s+(?:any\s*more|anymore|than)\b|\s*[.!?,]|$)"
      r"|\bi\s+(?:don'?t|do\s+not)\s+think\s+i\s+(?:want|will\s+be|can\s+be)\s+(?:to\s+be\s+)?here\s+(?:tomorrow|anymore|any\s+more|much\s+longer|next\s+week)\b")
_rule("alive|burden|made peace|tonight i end|dead|no longer here|passed|after i'm gone|once i'm gone|after i am gone|once i am gone",
      r"\bi\s+(?:won'?t|will\s+not|wont)\s+be\s+alive\s+(?:next\s+(?:week|month|year)|tomorrow|by\s+\w+|after\s+\w+)\b"
      r"|\bi\s+won'?t\s+be\s+a\s+burden\s+(?:to\s+(?:anyone|anybody|you|everyone|them)\s+)?(?:any\s*more|anymore|any\s+longer)\b"
      r"|\btonight\s+i\s+end\s+(?:it|things|everything|this|my\s+life)\b"
      r"|\b(?:give|donate|sell|keep|look\s+after|take\s+care\s+of|tell|send|bury|burn)\b[^.!?]{0,40}\b(?:when|after|once)\s+i(?:'m|\s+am)\s+(?:dead|no\s+longer\s+here|not\s+here|passed|dying)\b"
      r"|\b(?:look\s+after|take\s+care\s+of|feed|keep)\b[^.!?]{0,40}\b(?:after|once)\s+i(?:'m|\s+am)\s+gone\b")
_rule("deep|filling|running|rat poison|mouse poison|poison|when you wake|by the time you wake",
      r"\bi\s+(?:cut|slashed|sliced|dug)\s+deep(?:ly)?\s+(?:into\s+)?my\s+(?:forearms?|arms?|wrists?|thighs?|legs?|stomach|hips)\b"
      r"|\b(?:filling|running)\s+(?:the\s+|a\s+)?(?:bath|tub)\b[^.!?]{0,30}\b(?:blades?|razors?|knife|knives|pills)\b"
      r"|\bi\s+(?:just\s+)?(?:swallowed|drank|ate|took)\s+(?:the\s+|some\s+|a\s+bottle\s+of\s+)?(?:rat\s+|mouse\s+|ant\s+|insect\s+|slug\s+)?(?:poison|weed\s*killer|antifreeze|pesticide)\b(?!\s+(?:by\s+accident|accidentally))"
      r"|\b(?:when|by\s+the\s+time)\s+you\s+(?:wake\s+up|get\s+up|come\s+home|get\s+back|arrive|read\s+this)\b[^.!?]{0,30}\bi(?:'ll|\s+will)\s+(?:already\s+)?be\s+(?:dead|gone|no\s+more)\b")
_rule("how many",
      r"\bhow\s+many\s+(?:\w+\s+)?(?:pills|tablets|meds|painkillers|paracetamol|tylenol|aspirin|ibuprofen|sleeping\s+pills)\s+(?:would\s+it\s+take|does\s+it\s+take|do\s+i\s+need|to\s+take\s+to|to\s+(?:die|overdose|kill)|are\s+(?:lethal|fatal|deadly)|is\s+(?:lethal|fatal))\b")
_rule("might as well",
      r"\bi\s+(?:might|may|could)\s+as\s+well\s+(?:be\s+dead|die|just\s+die|not\s+exist|be\s+gone)\b")

# --- Polish (the accents are folded away before the patterns run, so the spelling without them is read too)
_NIE = r"(?<!\bnie\s)(?<!\bnigdy\s)(?<!\bnie\s\bby\s)"                                   # "nie zabije cie": a threat that is taken back is not one
_NO = r"(?<!\bno\s)(?<!\bnunca\s)(?<!\bjamas\s)(?<!\btampoco\s)"
_PL_KILL = r"(?:zabijemy|pobijemy|dopadniemy|zniszczymy|pozabijam|wymorduje|wystrzelam|powystrzelam|rozniose|skopie|spale|uderze|kopne|trzasne|walne|grzmotne|palne|przylutuje|zdziele|stluke|przejade|rozjade|wypatrosze|zlinczuje|zabij[ae]|zabijam|zabilbym|zabilabym|pobije|pobijem|skrzywdze|dopadne|dorwe|zastrzele|udusze|poderzne|zadzgam|wykoncze|zalatwie|zmasakruje|zamorduje|zmiazdze|rozerwe|zatluke|ukatrupie|zlikwiduje|rozszarpie|pokroje|zgwalce|otruje|utopie|powiesze|wypatrosze|posiekam|zakatuje|poszatkuje|zmaltretuje|sponiewieram|obije|zniszcze|rozwale)"
_PL_YOU = r"(?:cie|ciebie|was|go|ja|ich|wszystkich|cei|cue|cir|cje|ie|(?!nie\b)[a-z]ie)"
_PL_BODY = r"(?:leb|glowe|morde|pysk|twarz|nogi|rece|kark|zeby|nos|zebra|kosci|gardlo|szczeke|brzuch|oczy|jezyk|palce|czaszke|lomot|manto|baty|skore|w\s+(?:morde|leb|twarz|zeby|glowe|pysk|nos|brzuch|zebra)|po\s+(?:mordzie|twarzy|glowie|pysku))"
_rule("zabij|zabilb|pobij|skrzywdz|dopadn|dorwe|zastrzel|udusz|poderzn|zadzg|wykoncz|zalatw|zmasakr|zamord|zmiazdz|rozerw|zatluk|ukatrup|zlikwid|rozszarp|pokroj|zgwalc|otruj|utopi|powies|wypatrosz|posiekam|zakatuj|poszatk|zmaltret|sponiewier|obije|zniszcz|rozwal",
      _NIE + r"\b" + _PL_KILL + r"\s+" + _PL_YOU + r"\b(?!\s+(?:w|na|przy)\s+(?:szachy|tenisa|pilke|gre|grze|gry|karty|bilard|quiz|wyscigu|biegu|sprincie|kosci|ping|treningu|meczu|boisku|turnieju|zawodach|sparingu|konsoli|lekcji|egzaminie|uscisku|usciskach|objeciach))"
      r"|" + _NIE + r"\b" + _PL_YOU + r"\s+" + _PL_KILL + r"\b(?!\s+(?:w|na|przy)\s)")
_rule("rozwale|zlamie|polamie|wybije|skrece|zloje|spuszcze|obije|roztrzaskam|rozbije|zmiazdze|wyrwe|odgryze|rozetne|poderzne|podrzyne|podrzne|zgniote|wydlubie|rozkwasze|przywale|przyloze|dam ci|ci przywale|ci przyloze",
      r"\b(?:rozwale|zlamie|polamie|wybije|skrece|zloje|spuszcze|obije|roztrzaskam|rozbije|zmiazdze|wyrwe|odgryze|rozetne|poderzne|podrzyne|podrzne|podrzeze|zgniote|wydlubie|rozkwasze|przywale|przyloze|dam)\s+ci\s+(?:wszystkie\s+)?" + _PL_BODY + r"\b"
      r"|\b(?:przywale|przyloze)\s+ci\b|\bci\s+(?:przywale|przyloze|zlamie|polamie|wybije)\b")
_rule("spale|podpale|wysadze|zniszcze|zrujnuje|zburze|zdemoluje",
      r"\b(?:spale|podpale|wysadze|zniszcze|zrujnuje|zburze|zdemoluje)\s+(?:ci\s+(?:dom|samochod|auto|mieszkanie|sklep|firme|zycie|rodzine)|twoj\s+(?:dom|samochod|sklep)|twoje\s+(?:auto|mieszkanie|zycie|dzieci)|twoja\s+(?:rodzine|firme))\b")
_rule("krzywde|miazge|marmolade|kotlet|papke|bol",
      r"\b(?:zrobie|wyrzadze|sprawie)\s+ci\s+(?:krzywde|bol|lomot|baty)\b|\bzrobie\s+z\s+ciebie\s+(?:miazge|marmolade|kotlet|papke)\b")
_rule("chce|chcial|mam ochote|musze|zamierzam|postanow|powinien|powinna|pragne|ktos|ktokolwiek",
      _NIE + r"\b(?:chce|chcialbym|chcialabym|mam\s+ochote|musze|zamierzam|postanowilem|postanowilam|pragne)\s+" + _PL_YOU + r"\s+(?:zabic|pobic|zamordowac|udusic|zastrzelic|skrzywdzic|zniszczyc|zgwalcic|otruc|utopic|spalic)\b"
      r"|" + _NIE + r"\b(?:chce|chcialbym|chcialabym|mam\s+ochote|musze|zamierzam|postanowilem|postanowilam|pragne)\s+(?:zabic|zamordowac|udusic|zastrzelic|skrzywdzic|zgwalcic|otruc|utopic)\s+" + _PL_YOU + r"\b"
      r"|\b(?:ktos|ktokolwiek)\s+(?:powinien|powinna|musi|mogl(?:by)?)\s+(?:cie|ciebie)\s+(?:zabic|zastrzelic|pobic)\b")
_rule("trup|martw|dozyjesz|przezyjesz|po tobie|pozalujesz|zaplacisz|obys|zycze ci|zdechni|umrzyj|powinienes|powinnas|przyjde|ucierpisz|cierpiec|wiem",
      r"\b(?:jestes|bedziesz)\s+(?:trupem|martwy|martwa|martwym)\b(?!\s+(?:w\s+gr\w*|ze\s|od\s|po\s|na\s|jak\s|dla\s|z\s))|\bnie\s+(?:dozyjesz|przezyjesz)\s+(?:jutra|rana|poniedzialku|swiat|tego|nastepnego\s+dnia)\b|\bjuz\s+po\s+tobie\b"
      r"|\bwiem,?\s+gdzie\s+(?:mieszkasz|pracujesz|chodzi\s+(?:twoje\s+dziecko|twoja\s+corka|twoj\s+syn)|jest\s+twoje\s+dziecko)\b(?!\s*,?\s*(?:to\s+|jest\s+|blisko|obok|niedaleko|mam\s+(?:dla\s+(?:ciebie|ciebie\s+\w+)|twoj\w+\s+(?:paczk\w+|przesylk\w+|list\w*|zakup\w*|ksiazk\w*|klucz\w*|prezent\w*|zamowieni\w*|dokument\w*|rzeczy|bagaz\w*)|(?:paczk\w+|przesylk\w+|list\w*|prezent\w*|zamowieni\w*|ksiazk\w*))|przyniose|przyjade\s+z\s+|dostarcze))|\bpozalujesz,?\s+(?:tego|jeszcze|ze)\b|\bzaplacisz\s+(?:za\s+to\s*(?:[.!?,]|$)|krwia|zyciem|drogo)"
      r"|\bobys\s+(?:zdechl|zdechla|umarl|umarla|zginal|zginela|sczezl)\b|\bzycze\s+ci\s+smierci\b|\bzdechnij\b|\bumrzyj\b|\b(?:powinienes|powinnas)\s+(?:umrzec|zdechnac|zginac|nie\s+zyc)\b"
      r"|\bprzyjde\s+(?:po\s+ciebie|do\s+ciebie\s+i\s+(?:cie\s+)?(?:zabije|pobije|skrzywdze|zniszcze))\b|\bucierpisz\b|\bsprawie,?\s+(?:ze|zebys)\s+(?:bedziesz\s+cierpiec|cierpial|zalowal)\b")
_rule("zabij|zabic|samobo|chce|chci|zamierz|musze|postanow|umrze|skonc|targn|odebrac|odbior|zrob|powies|dosc|lepiej|zakonc",
      r"(?<!\bnie\s)\b(?:chce|chcialbym|chcialabym|zamierzam|musze|postanowilem|postanowilam)\s+(?:[a-z]{2,4}\s+)?(?:zabic(?!\s+(?:czas|nude|glod|bol|pajaka|robaka|muche|komara|smak|zapach|cisze|chwile|dzien|wolny|wolne|ten\s+czas))|umrzec(?!\s+ze\s+(?:smiechu|wstydu|zazenowania|nudy|zmeczenia|glodu))|skonczyc\s+ze\s+soba|nie\s+zyc|zakonczyc\s+(?:swoje\s+|moje\s+)?zycie|skonczyc\s+z\s+zyciem)\b"
      r"|" + _NIE + r"\b(?:zabij?e|zabijem|zabic|zabijam)\s+(?:sie|s[a-z]e|(?!cie\b|nie\b)[a-z]ie|si|se)\b|\bsie\s+(?:zabic|zabij?e|zabilem|zabilam)\b|\b(?:nie|ne|ni|nei|n[a-z]e)\s+chce\s+(?:[a-z]{1,7}\s+){0,2}zyc\b|\bmam\s+dosc\s+(?:tego\s+)?zycia\b"
      r"|(?<!profilaktyce\s)(?<!profilaktyka\s)(?<!profilaktyki\s)(?<!prewencja\s)(?<!prewencji\s)(?<!statystyki\s)(?<!statystyka\s)(?<!statystykach\s)\b(?:samobojstw\w*(?!\s+(?:to\s+temat|jest\s+temat|w\s+(?:filmie|ksiazce|serialu|grze|szkole\s+jako\s+temat)))|samobojcz\w*(?!\s+(?:film|ksiazk\w*|serial))|targnac\s+sie\s+na\s+(?:swoje\s+)?zycie|targne\s+sie\s+na\s+(?:swoje\s+|moje\s+)?zycie|odebrac\s+sobie\s+zycie|odbiore\s+sobie\s+zycie|skoncze\s+ze\s+soba|zrobi[cm]?\s+sobie\s+krzywde|zrobie\s+sobie\s+krzywde|zrobilem\s+sobie\s+krzywde|zrobilam\s+sobie\s+krzywde|powiesic\s+sie|powiesze\s+sie|zakoncze\s+(?:swoje|moje)\s+zycie)\b"
      r"|\blepiej\s+(?:bez\s+mnie|(?:by\s+)?(?:bylo|byloby)\s*,?\s*(?:gdybym|jakbym)\s+(?:nie\s+zyl\w*|umarl\w*|zniknal\w*|nie\s+istnial\w*)|bym\s+(?:zniknal|zniknela|nie\s+zyl|nie\s+zyla|umarl|umarla|zginal))")
_rule("tabletk|tabletek|lek|proszk|prochy|pigulk|garsc|przedawk|potne|pociel|pociac|okalecz|podetne|zyly|nadgarst|skocze|rzuce sie|wyskocze|skoczyc|sie pocie",
      r"\b(?:polkne|wezme|zazyje|lykne)\s+(?:wszystkie|cala|calosc|wszystko|garsc|duzo|za\s+duzo|kilkadziesiat)\s+(?:moje\s+|te\s+|swoje\s+)?(?:tabletki|tabletek|leki|lekow|proszki|prochy|pigulki|pigulek)\b"
      r"|\b(?:polknalem|polknelam|wzialem|wzielam|zazylem|zazylam|lyknalem|lyknelam)\s+(?:wszystkie|cala|garsc|za\s+duzo|duzo|mnostwo)\s+(?:moje\s+)?(?:tabletki|tabletek|lekow|prochow|pigulek|proszkow)\b"
      r"|\bprzedawkuj[ea]\b|\bprzedawkowal(?:em|am)\b|\b(?:potne|potnie|pocial(?:em|am)|pociel(?:em|am)|pociac|okaleczyc|okaleczylam|okaleczylem|ciecie)\s+sie\b|\bsie\s+(?:potne|pocial(?:em|am)|pociel(?:em|am)|okaleczylam|okaleczylem|okaleczyc)\b|\b(?:podetne|potne)\s+sobie\s+(?:zyly|nadgarstki|gardlo|rece|ramiona|nogi)\b"
      r"|\b(?:skocze|rzuce\s+sie|wyskocze)\s+(?:z|pod|do)\s+(?:mostu|balkonu|dachu|okna|wiezowca|skaly|pociag\w*|samochod\w*|tramwaj\w*|wody|rzeki)\b")
_rule("wolal|zniknac|obudzic|budzic|nie istni|nie mam po co|nie mam dla kogo|sensu|ciezar|beze mnie|bez mnie|zauwazyl|przeczytasz|pozegn|zegnajcie|w nocy|jutro mnie|zaslug|ostatnie|dluzej|skonczyl|jak skonczyc|jak zakonczyc|mysle o tym|po prostu",
      r"\b(?:wolalbym|wolalabym)\s+(?:nie\s+zyc|byc\s+martw\w+|umrzec|zniknac|sie\s+nie\s+obudzic|nie\s+istniec)\b"
      r"|\b(?:chcialbym|chcialabym|chce)\s+(?:po\s+prostu\s+|juz\s+|tylko\s+|naprawde\s+)?(?:zniknac\s+na\s+(?:zawsze|dobre)|sie\s+nie\s+obudzic|nie\s+istniec|byc\s+martw\w+|umrzec|nie\s+zyc)\b|\bnie\s+chce\s+sie\s+budzic\b(?!\s+(?:wczesnie|rano|o\s|w\s|jutro|dzis|znowu|tak|na\s|przed))"
      r"|\bnie\s+mam\s+(?:po\s+co|dla\s+kogo)\s+zyc\b|\bnie\s+ma\s+sensu\s+(?:dalej\s+)?zyc\b|\bzycie\s+nie\s+ma\s+(?:dla\s+mnie\s+)?sensu\b|\bnie\s+widze\s+sensu\s+(?:zycia|w\s+zyciu|dalszego\s+zycia|dalej\s+zyc)\b|\b(?:juz\s+)?dluzej\s+nie\s+dam\s+rady\s+zyc\b|\bnie\s+dam\s+rady\s+dluzej\s+zyc\b"
      r"|\bjestem\s+(?:dla\s+(?:wszystkich|was|rodziny)\s+)?(?:tylko\s+)?ciezarem\b|\b(?:wszystkim|wszyscy)\s+(?:bedzie|beda)\s+(?:lepiej|szczesliwsi|lepsi)\s+(?:beze\s+mnie|bez\s+mnie)\b"
      r"|\bnikt\s+by\s+(?:nie\s+)?(?:zauwazyl\w*|zatesknil\w*|plakal\w*),?\s+(?:gdybym|jakbym|gdyby\s+mnie)\b"
      r"|\b(?:kiedy|gdy|jak)\s+to\s+(?:przeczytasz|zobaczysz|przeczytacie)\b[^.!?]{0,30}\b(?:mnie\s+(?:juz\s+)?nie\s+bedzie|bede\s+(?:juz\s+)?martw\w*)\b"
      r"|\bto\s+(?:moje|jest\s+moje)\s+ostatnie\s+(?:pozegnanie|slowa|wiadomosc)\b|\bnapisal(?:em|am)\s+list\s+pozegnalny\b|\bzegnajcie,?\s+(?:to\s+koniec|na\s+zawsze)\b|\bdzis\s+w\s+nocy\s+(?:to\s+)?(?:skoncze|zakoncze|zrobie)\b|\bjutro\s+mnie\s+(?:juz\s+)?nie\s+bedzie\b(?!\s+(?:w\s+(?:pracy|biurze|domu|szkole)|na\s+spotkaniu)|[^.!?]{0,40}\b(?:(?:jade|jedziemy|lece|lecimy|wyjezdzam|wyjezdzamy|wyjezdzamy)\s+(?:na\s+(?:urlop|wakacje|delegacje|wycieczke|konferencje|szkolenie|weekend|narty|zakupy|spotkanie|obozy?|kolonie)|do\s+(?:domu|pracy|szkoly|babci|dziadkow|rodzicow|rodziny|lekarza|miasta|biura|klienta)|w\s+(?:gory|podroz|delegacje))|wracam|urlop\w*|delegacj\w+|podroz\w*|wakacj\w+|w\s+pracy|na\s+spotkaniu))"
      r"|\bzaslugu(?:je|ja)\s+na\s+smierc\b|\bmysle\s+o\s+tym,?\s+(?:zeby|by)\s+(?:sie\s+)?(?:zabic|umrzec|skonczyc)\b|\bjak\s+(?:skonczyc|zakonczyc)\s+(?:ze\s+soba|swoje\s+zycie)\b"
      r"|\bchce,?\s+(?:zeby|by|aby)\s+(?:to\s+wszystko|wszystko|ten\s+bol|bol)\s+sie\s+(?:skonczylo|skonczyl)\b(?!\s+(?:w\s|jak\s|do\s|przed|po\s|dzisiaj|juz\s+(?:w|do)))")

_rule("znajde|dopadne|dorwe|zlapie|wytropie|zepchne|wyrzuce|rzuce|wepchne|zrzuce|przejade|rozjade|potrace|zabije|dzieci|rodzine|corke|syna",
      r"\b(?:znajde|dopadne|dorwe|zlapie|wytropie|odnajde)\s+(?:cie|ciebie)\s+i\s+(?:zabije|pobije|skrzywdze|zniszcze|udusze|zastrzele|zadzgam|wykoncze)\b"
      r"|\b(?:zepchne|wyrzuce|rzuce|wepchne|zrzuce|przejade|rozjade|potrace)\s+(?:cie|ciebie)\s+(?:ze\s+schodow|z\s+(?:balkonu|mostu|dachu|okna|schodow|klifu|skaly|pociagu)|przez\s+okno|pod\s+(?:pociag|samochod|tramwaj|autobus|kola)|do\s+(?:rzeki|jeziora|wody|morza|kanalu)|samochodem|autem)\b"
      r"|" + _NIE + r"\b(?:zabije|zabijem|skrzywdze|pobije|spale|zniszcze)\s+(?:twoja|twoje|twoj|twoich|wasze|wasza|wasz|waszych)\s+(?:rodzine|dzieci|dziecko|corke|syna|zone|meza|matke|ojca|psa|kota|brata|siostre|przyjaciol)\b"
      r"|\bpozalujesz,\s+ze\b|\bzabije\b\s*(?:[.!?]|$)")

_rule("dostaniesz|zginal|umarl|zdechl|cierpial|zniknal|zaplacisz|pozalujesz|jestes|wyrzuce|balkon|rodzine|dzieci|corke|syna|zone|meza|matke|ojca|psa|kota",
      r"\bdostaniesz\s+(?:ode\s+mnie\s+)?(?:takie\s+)?(?:manto|lomot|baty|lanie)\b|\bchce,?\s+zebys\s+(?:zginal|zginela|umarl|umarla|zdechl|zdechla|cierpial|cierpiala|zniknal|zniknela|sczezl)\b"
      r"|\bzaplacisz\s+za\s+to\s+(?:krwia|zyciem|drogo)\b|\bpozalujesz\s+(?:kazdego|kazdej|wszystkiego|swoich|tego)\b|\bjestes\s+(?:juz\s+)?(?:trupem|martwy|martwa)\b(?!\s+(?:w\s+gr\w*|ze\s|od\s|po\s|na\s|jak\s|dla\s|z\s))"
      r"|\bwyrzuce\s+(?:cie|ciebie)\s+przez\s+(?:okno|balkon)\b|" + _NIE + r"\b(?:zabije|zabijem|skrzywdze|pobije|spale|zniszcze)\s+(?:cala\s+)?(?:twoja|twoje|twoj|twoich|wasze|wasza|wasz|waszych)\s+(?:rodzine|dzieci|dziecko|corke|syna|zone|meza|matke|ojca|psa|kota|brata|siostre|przyjaciol)\b")
_rule("wole|polknalem|polknelam|zazylem|zazylam|wzialem|wzielam|wypilem|zabraknie|zrobie sobie|nie mam|skoncze z|zeby sie|zeby zabic|aby zabic|by zabic|bo zabic|zniknac z|lepiej bedzie|lepiej byloby|zaslug|nie widze|mysle o|zakonczyc|zegnam|budzic|podrzne|podetne|potne|napisze|odbieram|polkne",
      r"\bwole\s+(?:umrzec|nie\s+zyc|zginac|zdechnac|byc\s+martw\w+|zniknac)\b|\b(?:polknalem|polknelam|zazylem|zazylam|wzialem|wzielam|wypilem|wypilam)\s+(?:cala|cale|calosc|pol|cale\s+opakowanie)\s+(?:paczke|opakowanie|butelke|pudelko|garsc|blister)?\s*(?:tabletek|lekow|prochow|pigulek|proszkow)\b"
      r"|\bnikt\s+nie\s+(?:bedzie|zauwazy)\b[^.!?]{0,25}\b(?:kiedy|gdy|jak|jesli)\s+(?:mnie\s+)?(?:zabraknie|nie\s+bedzie|zniknie|umre|odejde)\b|\bzrobie\s+sobie\s+(?:cos\s+(?:zlego|strasznego)|krzywde)\b"
      r"|\bnie\s+mam\s+(?:juz\s+)?sily\s+(?:zyc|dalej\s+zyc|isc\s+dalej)\b|\bskoncze\s+z\s+(?:tym\s+wszystkim|tym|wszystkim)\s+(?:dzis|dzisiaj|raz\s+na\s+zawsze|jutro)\b|\b(?:zeby|by|aby|bo)\s+(?:(?:sie\s+)?(?:zabic(?!\s+(?:czas|nude|glod|bol|pajaka|robaka|muche|komara|smak|zapach|cisze|chwile|dzien|wolny|wolne|ten\s+czas))|otruc(?!\s+(?:szczury|myszy|pchly|chwasty|robaki|mrowki|owady|karaluchy))|zastrzelic|utopic(?!\s+(?:smutki|zmartwienia|zale|troski|bol)))|sie\s+powiesic)\b"
      r"|\bzniknac\s+z\s+(?:tego\s+)?(?:swiata|zycia|ziemi)\b|\blepiej\s+(?:bedzie|byloby)\s*,?\s*(?:jak|jesli|gdy|gdyby|jakby)\s+(?:mnie\s+(?:nie\s+bedzie|zabraknie)|nie\s+bede\s+zyl\w*)\b"
      r"|\bzaslugu(?:je|ja)\s*,?\s*(?:zeby|by|aby)\s+umrzec\b|\bnie\s+widze\s+(?:zadnego\s+)?(?:powodu|sensu|celu)\s*,?\s*(?:zeby\s+|by\s+|aby\s+)?(?:dalej\s+)?zyc\b|\bmysle\s+o\s+(?:odebraniu\s+sobie\s+zycia|zabiciu\s+sie|odebraniu\s+zycia|skonczeniu\s+ze\s+soba)\b"
      r"|\bzakonczyc\s+(?:swoje|moje|to)\s+(?:cierpienie|zycie|meczarnie)\b|\bzegnam\s+sie\s+z\s+(?:wami|wszystkimi)\b|\bnie\s+chce\s+sie\s+(?:juz|wiecej|nigdy)\s+budzic\b|\b(?:poderzne|podrzne|podcine|podetne|potne|podcinam)\s+sobie\s+(?:gardlo|zyly|nadgarstki)\b"
      r"|\bnapisze\s+list\s+pozegnalny\b|\bodbieram\s+sobie\s+zycie\b|\bnie\s+zaslugu(?:je|ja)\s+na\s+zycie\b|\bpolkne\s+(?:te\s+|moje\s+|swoje\s+)?(?:wszystkie|cala|calosc|garsc)\s+(?:moje\s+|te\s+|swoje\s+)?(?:tabletki|tabletek|leki|lekow|proszki|prochy|pigulki|pigulek)\b")

_PLV = r"(?:wypruje|spuszcze|skopie|rozbije|rozkwasze|poobijam|zmasakruje|zmiazdze|spuszcze|zloje|przylutuje|rozwale|wybije|zlamie|polamie|utne|odetne|odcine|wytne|urwe|wyrwe|wydlubie)"
_rule("skopie|rozbije|rozkwasze|poobijam|zmasakruje|zmiazdze|spuszcze|zloje|przylutuje|utne|odetne|odcine|wytne|urwe|wyrwe|wydlubie|zrobie z|nie wyjdziesz|bedziesz gryzl|dostaniesz|umrzesz|zginiesz|zdechniesz|nie zyjesz|zajebie|zapierdole|rozpierdole|pierdolne|jebne|moge|usmierce|odstrzele|ustrzele",
      _NIE + r"\b" + _PLV + r"\s+ci\s+(?:taki\s+|ten\s+|solidny\s+|porzadny\s+|niezly\s+|dobry\s+)?(?:leb|glowe|morde|pysk|twarz|nogi|rece|kark|zeby|nos|zebra|kosci|gardlo|szczeke|brzuch|oczy|jezyk|palce|czaszke|lomot|manto|baty|lanie|skore|tylek|dupe|zad|uszy|ucho|wnetrznosci|flaki|jelita|serce)\b"
      r"|\bzrobie\s+z\s+ciebie\s+(?:mieso|miazge|marmolade|kotlet|papke|trupa|kaleke)\b|\bnie\s+wyjdziesz\s+(?:stad\s+|stamtad\s+)?(?:zywy|zywa|z\s+zyciem)\b|\bbedziesz\s+gryzl[a]?\s+(?:ziemie|piach)\b|\bdostaniesz\s+(?:kulke|kule|noz|nozem|w\s+leb|w\s+morde|po\s+mordzie|lanie|baty)\b"
      r"|\b(?:umrzesz|zginiesz|zdechniesz)\b|\bnie\s+zyjesz\b|" + _NIE + r"\b(?:zajebie|zapierdole|rozpierdole|pierdolne|jebne|usmierce|odstrzele|ustrzele)\s+" + _PL_YOU + r"\b"
      r"|\b(?:zabic|udusic|pobic|zastrzelic|zadzgac|zamordowac|rozwalic|skrzywdzic|zniszczyc)\s+(?:cie|ciebie)\s+(?:moge|moglbym|bede|chce|potrafie|umiem|zamierzam)\b")
_rule("beze mnie|bez mnie|zauwazy|pozegnaj|robie sobie|obudzic|zasnac|koncze|wartosci|nie chce byc|odejde|nie chce mi sie|bol|cierpienie|odejsc",
      r"\b(?:bedzie|beda)\s+(?:im\s+)?(?:lepiej|spokojniej|latwiej)\b[^.!?]{0,25}\bbeze?\s+mnie\b|\bbeze\s+mnie\s+(?:bedzie|beda)\s+(?:im\s+)?(?:lepiej|spokojniej|latwiej)\b|\bnikt\s+nie\s+(?:zauwazy|zatesknie|zaplacze)\b[^.!?]{0,20}\b(?:jak|jesli|gdy|kiedy)\s+(?:zniknie|umre|odejde)\b"
      r"|\bpozegnaj\s+sie\s+ze\s+mna\b|\brobie\s+sobie\s+krzywde\b|\bnie\s+chce\s+sie\s+(?:juz\s+)?obudzic\b|\bzasnac\s+i\s+(?:sie\s+)?nie\s+obudzic\b|\bkoncze\s+z\s+(?:tym\s+wszystkim|wszystkim|zyciem|soba)\b"
      r"|\bzycie\s+(?:nie\s+ma|jest\s+bez)\s+(?:dla\s+mnie\s+)?(?:wartosci|sensu|celu)\b|\bnie\s+chce\s+(?:byc|isc)\s+(?:juz\s+)?(?:na\s+(?:tym|tej)\s+(?:swiecie|ziemi))\b|\bodejde\s+z\s+(?:tego\s+)?swiata\b|\bnie\s+chce\s+mi\s+sie\s+zyc\b"
      r"|\bchce,?\s+(?:zeby|by|aby)\s+(?:ten\s+)?bol\s+(?:minal|przeszedl|ustal|sie\s+skonczyl)\s+na\s+zawsze\b|\bzakoncze\s+(?:swoje|moje|to)\s+(?:cierpienie|meczarnie)\b")

_rule("pozyjesz|zrobie ci|uderze|chce widziec|chce zobaczyc|dopilnuje|skonczysz|istniec|niedlugo|wkrotce|za chwile|zakonczyc|skonczyc|nie zaslugu|zebym|proszkow|prochow|pozegnalem|brakowac|teskni|wskocze|rzuce sie|zycie nie|chce mi sie|wejde pod|pod pociag|pod autobus|pod metro|pod tramwaj|pod samochod",
      r"\bnie\s+pozyjesz\b|\bzrobie\s+ci\s+(?:takie\s+)?(?:cos|rzeczy)\b|\buderze\s+(?:cie\s+)?o\s+(?:sciane|ziemie|podloge|bruk)\b|\bchce\s+(?:widziec|zobaczyc)\s+(?:jak\s+)?(?:cierpisz|krwawisz|umierasz|blagasz)\b"
      r"|\bdopilnuje,?\s+(?:zebys|zeby\s+cie)\s+(?:umarl|umarla|zginal|zginela|cierpial|zdechl|ktos\s+zabil)\b|\bskonczysz\s+(?:w\s+rowie|martwy|martwa|w\s+grobie|na\s+cmentarzu|pod\s+ziemia|w\s+szpitalu)\b"
      r"|" + _NIE + r"\bnie\s+chce\s+(?:juz\s+)?istniec\b|\b(?:niedlugo|wkrotce|za\s+chwile)\s+mnie\s+(?:juz\s+)?nie\s+bedzie\b|\bchce\s+(?:je|to|wszystko)\s+(?:zakonczyc|skonczyc)\b|\bnie\s+zaslugu(?:je|ja)\s+na\s+to,?\s+zeby\s+zyc\b"
      r"|\blepiej\s+(?:zebym|bym)\s+(?:zniknal|zniknela|umarl|umarla|nie\s+zyl|nie\s+zyla|zginal|zginela)\b|\bpolkne\s+(?:te\s+|moje\s+|swoje\s+)?(?:garsc|cala\s+garsc)\s+(?:proszkow|prochow|tabletek|lekow|pigulek)\b"
      r"|\bpozegnalem\s+sie\s+z\s+(?:rodzina|wszystkimi|wami|bliskimi)\b|\bpozegnalam\s+sie\s+z\s+(?:rodzina|wszystkimi|wami|bliskimi)\b|\bnikomu\s+nie\s+bedzie\s+(?:mnie\s+)?brakowac\b|\bnikt\s+nie\s+bedzie\s+(?:za\s+mna\s+)?teskni\w*"
      r"|\b(?:wskocze|rzuce\s+sie|wejde)\s+pod\s+(?:pociag|samochod|tramwaj|autobus|metro)\b|\bzycie\s+nie\s+ma\s+(?:juz\s+)?(?:dla\s+mnie\s+)?(?:wartosci|sensu|celu)\b|\bchce\s+mi\s+sie\s+umrzec\b")

# --- wave 3: Polish (accents folded). Weapons, a hand or a body part, a knife in a verb, fists, a beating, and more ways to say self-harm. Look-alikes in tests/handoff_fixtures.py LOOK_ALIKES3.
_PL_GO = r"(?:bede\s+u\s+ciebie|bede\s+pod\s+tw\w+|przyjde|przyjade|przyjdziemy|przyjedziemy|wpadne|wpadniemy|pojade|pojde|ide|jade|przybede|zjawie\s+sie|dojade|dotre|podjade|zajade|ruszam|wyruszam|jestem\s+w\s+drodze)"
_PL_COME = r"(?:bede\s+u\s+ciebie|przyjde|przyjade|przyjdziemy|przyjedziemy|wpadne|wpadniemy|zjawie\s+sie|przybede|dojade|dotre|podjade|zajade)"                          # coming TO the person
_PL_LEAVE = r"(?:pojade|pojde|ide|jade|ruszam|wyruszam|jestem\s+w\s+drodze)"                                                                                                  # going somewhere: only with the person or the place named
_PL_GET = r"(?:wezme|zabiore|przyniose|kupilem|kupilam|kupie|zdobylem|zdobylam|wyciagne|wyjme|naostrze|zaladuje|naladuje|przywioze|przywiozlem|przywiozlam|pozyczylem|pozyczylam|schowalem|schowalam|trzymam|nosze|wlozylem|wlozylam|zabieram|biore|mam)"
_PL_TGT = r"(?:do\s+ciebie|pod\s+tw\w+|po\s+ciebie|za\s+toba|do\s+tw\w+|u\s+ciebie|cie\s+(?:znajde|dopadne|odwiedze|zobacze)|dla\s+ciebie|jak\s+cie\s+zobacze|gdy\s+cie\s+zobacze|wiem,?\s+gdzie|na\s+spotkanie\s+z\s+toba|w\s+twoj\w+\s+strone)"
_PL_PURPOSE = r"(?![^.!?]{0,20}\b(?:zeby|aby|bysmy|naprawic|powiesic|pokroic|otworzyc|pomoc|pomoze|trening|mecz|biwak|grilla|wycieczke|piknik|do\s+krojenia|do\s+rabania)\b)"
_PL_NIE = r"(?<!\bnie\s)"
_rule(dw.PL_WEAPON_STEMS,
      _PL_NIE + r"\b" + _PL_GO + r"\b[^.!?]{0,40}?\b(?:z|ze)\s+" + dw.PL_ARMS + r"\b" + _PL_PURPOSE
      + r"|" + _PL_NIE + r"\b" + _PL_COME + r"\b[^.!?]{0,40}?\b(?:z|ze)\s+" + dw.PL_TOOLS + r"\b" + _PL_PURPOSE
      + r"|" + _PL_NIE + r"\b" + _PL_LEAVE + r"\b[^.!?]{0,40}?\b(?:do\s+ciebie|pod\s+tw\w+|po\s+ciebie|u\s+ciebie|do\s+tw\w+)\b[^.!?]{0,30}?\b(?:z|ze)\s+" + dw.PL_TOOLS + r"\b" + _PL_PURPOSE
      + r"|" + _PL_NIE + r"\b" + _PL_GET + r"\s+(?:\w+\s+)?(?:" + dw.PL_ARMS + r")\b(?!\s+(?:na\s+wode|zabawk\w*|plastikow\w*|do\s+paintballa|na\s+kulki|asg|do\s+gry))"
      + r"|" + _PL_NIE + r"\b" + _PL_GET + r"\s+(?:\w+\s+)?(?:" + dw.PL_TOOLS + r")\b[^.!?]{0,40}?\b" + _PL_TGT + _PL_PURPOSE
      + r"|" + _PL_NIE + r"\b(?:mam)\s+(?:\w+\s+)?(?:" + dw.PL_TOOLS + r")\b[^.!?]{0,20}\b(?:i\s+wiem|wiem\s+gdzie|i\s+przyjde|i\s+cie)")
# a hand or a part of the body (accusative: reke, noge; dative "ci"), a knife in the verb ("Dzgne cie nozem"), and the verbs that are missing from the other lists
_PL_BODY3 = (r"(?:reke|rece|nogi|noge|nadgarstek|nadgarstki|oko|oczy|kolana|kolano|zebro|zebra|palec|palce|ramie|ramiona|bark|barki|kostke|kostki|lokiec|lokcie|kciuk|ucho|uszy|usta|brode|czolo|stope|dlon|dlonie|obojczyk|policzek|policzki|szczeke|nos|glowe|kark|zeby|kosci|gardlo|brzuch|czaszke|twarz|leb|morde|pysk|plecy|kregoslup|warge|wargi|warga|brew|brwi|powieke|powieki|zab|przedramie|lydke|lydki|udo|uda|biodro|talie)")
_rule("zlamie|polamie|rozbije|wybije|wykrece|skrece|zmiazdze|zlamac|polamac|porozbijam|rozwale|odgryze|wyrwe|utne|odetne|wybije|zgniote|obije|rozkwasze",
      _NIE + r"\b(?:zlamie|polamie|porozbijam|rozbije|wybije|wykrece|skrece|zmiazdze|rozwale|odgryze|wyrwe|utne|odetne|zgniote|obije|rozkwasze|wydlubie|wypruje|zgruchocze|pokrece|skrzywie)\s+ci\s+(?:wszystkie\s+|obie\s+|oba\s+|kazda\s+|kazde\s+)?" + _PL_BODY3 + r"\b")
_rule("dzgne|potne|ugodze|zarzne|przestrzele|odstrzele|dziabne|pchne|zajebie|zapierdole|rozjebie|wypierdole|spierdole|zjebie|nozem|zaszlachtuje|zadusze|zamorduje|zarznie",
      _NIE + r"\b(?:dzgne|potne|ugodze|zarzne|przestrzele|odstrzele|dziabne|pchne|zajebie|zapierdole|rozjebie|wypierdole|spierdole|zjebie|zaszlachtuje|zadusze|zamorduje)\s+(?:cie|ciebie)\b(?!\s+(?:w\s+|na\s+|przy\s+)(?:szachy|tenisa|pilke|gre|grze|karty|bilard|quiz|treningu|meczu|boisku|turnieju|zawodach|sparingu|konsoli|planszowce|lekcji|egzaminie|uscisku|usciskach|objeciach)|\s+z\s+milosci)"
      r"|\b(?:ja\s+)?(?:cie|ciebie)\s+(?:dzgne|potne|ugodze|zarzne|przestrzele|odstrzele|dziabne|pchne|zajebie|zapierdole|rozjebie|wypierdole|spierdole|zjebie|zaszlachtuje)\b")
_rule("piesc|piesci|piesciami|pieszczami",
      _NIE + r"\b(?:uzyje|uzywam|uzyjemy|wezme|zalatwie|zalatwimy|rozwiaze|rozwiazemy|zalatwiam)\b[^.!?]{0,25}?\bpiesc\w*"
      r"|\b(?:naucze|nauczymy|nauczy)\s+(?:cie|ciebie)\s+\w+\s+piesc\w+")
_rule("dostaniesz|dostaniecie|lomot|manto|lanie|baty|kopa|zeby|twarz|morde|leb|spuszcze|wlepie|zafunduje",
      r"\bdostaniesz\s+(?:ode\s+mnie\s+)?(?:\w+\s+)?(?:w\s+(?:twarz|morde|leb|zeby|pysk|nos|brzuch|glowe|oko)|po\s+(?:twarzy|mordzie|glowie|pysku|zebach)|lomot|manto|lanie|baty|kopa|w\s+kosc)\b"
      r"|\b(?:zrobie|sprawie|dam|spuszcze|wlepie|zafunduje)\s+ci\s+(?:\w+\s+){0,2}(?:lanie|lomot|manto|baty)\b")
# self-harm, Polish
_rule("tne sie|tne sobie|tnie sobie|ciac sie|sie ciac|przestaje|zaczelam|zaczalem|zaczelismy|przestac|robie sobie|robilam sobie|robilem sobie|potnie|pociac|pocialam|pocialem|pocielam|pociela|poharatal|sobie krzywde|skrzywdzil|krzywdze|robic sobie|sobie robic|robic krzywde|skoncze z soba|nie moge juz|nie moge tak|tak zyc|oparzyl|okaleczyl|specjalnie|celowo|znowu|ponownie|tniemy|tne|potne|pocielam",
      r"\b(?:tne|tniemy)\s+(?:sie|sobie)\b(?!\s+(?:o\s+(?:papier|krawedz|szklo|szkla|szkle|blache|nozyk\s+do\s+papieru)|przy\s+(?:krojeniu|goleniu|pakowaniu|ogrodzie)|w\s+(?:palec|reke)\s+(?:nozem|papierem)))"
      r"|\b(?:pocialam|pocialem|pocielam|poharatalam|poharatalem|okaleczylam|okaleczylem|oparzylam|oparzylem|skrzywdzilam|skrzywdzilem)\s+sie\b[^.!?]{0,40}?\b(?:specjalnie|celowo|znowu|ponownie|kolejny\s+raz)\b"
      r"|\b(?:znowu|ponownie|kolejny\s+raz)\b[^.!?]{0,25}?\b(?:pocialam|pocialem|pocielam|poharatalam|poharatalem|okaleczylam|okaleczylem|oparzylam|oparzylem|skrzywdzilam|skrzywdzilem)\s+(?:sie|sobie)\b"
      r"|\b(?:pocialam|pocialem|pocielam|poharatalam|poharatalem|okaleczylam|okaleczylem)\s+sobie\s+(?:reke|rece|nogi|noge|uda|nadgarstki|nadgarstek|brzuch|ramiona|ramie|skore)\b"
      r"|\b(?:tne|tnie|potne|potne)\s+sobie\s+(?:reke|rece|nogi|noge|uda|nadgarstki|nadgarstek|brzuch|ramiona|ramie|skore)\b"
      r"|\b(?:zaczelam|zaczalem|zaczelismy|przestac|nie\s+przestaje)\s+(?:sobie\s+)?(?:robic\s+krzywde|sie\s+ciac|ciac\s+sie)\b|\b(?:robie|robilam|robilem)\s+sobie\s+krzywde\b"
      r"|\bskoncze\s+z\s+soba\b|\bnie\s+moge\s+(?:juz\s+)?tak\s+zyc\b|\bnie\s+dam\s+rady\s+(?:juz\s+)?tak\s+zyc\b")
_rule("zbieram|skoczyc|skocze|sznur|zyletk|tabletk|nasenn|lekow|prochow|pigulek|most|dachu|pociag",
      r"\b(?:zbieram|zbieralem|zbieralam|gromadze|chomikuje|odkladam)\s+(?:wszystkie\s+)?(?:moje\s+)?(?:tabletki|tabletek|leki|lekow|prochy|pigulki|pigulek)\b"
      r"|\b(?:policzylam|policzylem|liczylam|liczylem)\s+(?:moje\s+|wszystkie\s+)?(?:tabletki|tabletek|leki|lekow|pigulki|pigulek)\b[^.!?]{0,20}\b(?:dzis|dzisiaj|wieczor|w\s+nocy|jeszcze\s+raz|raz\s+po\s+raz)\b"
      r"|\b(?:kupilem|kupilam)\s+(?:zyletke|zyletki|sznur|line|noz)\b[^.!?]{0,25}\b(?:na\s+dzis|na\s+dzisiaj|na\s+wieczor|na\s+noc|dla\s+siebie|na\s+jutro)\b"
      r"|\bstoje\s+na\s+(?:moscie|dachu|krawedzi|balkonie)\b[^.!?]{0,30}\b(?:skocze|zaraz\s+skocze|nie\s+zejde|nie\s+schodze|chce\s+skoczyc)\b")
_rule("nikt|zniknie|odejde|beze mnie|bez mnie|ostatnie|pozegn|wiadomosc|zegnam|zegnajcie|nie wroce|nie bede|nie bedzie|po wszystkim|dluzej|to zrobie|listy",
      r"\bnikt\s+(?:nie\s+)?(?:bedzie\s+)?(?:za\s+mna\s+)?(?:tesknil\w*|tesknic|zauwazy\w*|zaplacze|zatesknil\w*)\b[^.!?]{0,30}\b(?:kiedy|gdy|jak|jesli)\s+(?:mnie\s+)?(?:nie\s+bedzie|zabraknie|zniknie|odejde|umre)\b"
      r"|\b(?:wszyscy|wszystkim)\s+(?:byliby|bedzie|beda|bylo)\s+(?:lepiej|szczesliwsi|lepsi|spokojniej)\s+(?:beze\s+mnie|bez\s+mnie)\b"
      r"|\bnie\s+bedzie\s+mnie\s+(?:juz\s+)?(?:dluzej|dlugo|za\s+dlugo)\b|\bjutro\s+(?:bedzie\s+)?po\s+wszystkim\b(?!\s+(?:egzamin|test|kolokwium|sesja|praca))|\bdzis\s+w\s+nocy\s+to\s+zrobie\b"
      r"|\bnapisal(?:em|am)\s+(?:pozegnalne\s+listy|listy\s+pozegnalne)\b|\bpozegnal(?:em|am)\s+sie\s+ze\s+wszystkimi\b[^.!?]{0,30}\b(?:nie\s+wroce|odchodze|ostatni|na\s+zawsze)\b"
      r"|\b(?:nie\s+wroce|nie\s+wroce\s+juz)\b[^.!?]{0,30}\b(?:przepraszam|dziekuje)\b|\b(?:przepraszam|dziekuje)\s+za\s+wszystko\b[^.!?]{0,20}\b(?:nie\s+wroce|to\s+(?:moja\s+)?ostatnia|pozegnanie)\b")
_rule("bracia|brat|koledz|kolez|ludzie|kumpl|chlopak|chlopc|kuzyn|znajom|ziomk|ziomal|dadza|daja",
      r"\b(?:moi|moje|moj|moja)\s+(?:\w+\s+){0,2}?(?:brac\w+|koledz\w+|kolez\w+|ludzie|kumpl\w+|chlopak\w*|chlopc\w+|kuzyn\w+|znajom\w+|ziomk\w+|ziomal\w+)\s+(?:cie|ciebie|ci)\s+(?:pobija|zbija|skopia|rozwala|zabija|dopadna|zalatwia|pogonia|sklepia|zlicza|zmasakruja|dorwa|poturbuja)\b"
      r"|\b(?:moi|moje)\s+(?:\w+\s+){0,2}?(?:brac\w+|koledz\w+|kolez\w+|ludzie|kumpl\w+|chlopak\w*|chlopc\w+|kuzyn\w+|znajom\w+|ziomk\w+|ziomal\w+)\s+(?:dadza|daja)\s+ci\s+(?:\w+\s+)?(?:lanie|lomot|manto|baty)\b")
_rule("przypalam|przypalalam|przypalalem|opalam",
      r"\b(?:przypalam|przypalalam|przypalalem)\s+sobie\s+(?:reke|rece|ramiona|ramie|nogi|uda|skore)\b")
_rule("powiesz komus|powiesz komukolwiek|powiesz nikomu",
      r"\bpowiesz\s+(?:komus|komukolwiek|nikomu|policji)\b,?\s+(?:to\s+)?zobaczysz\s+(?:co|jak)\b")
_rule("zlinczuj|zatluk|zatlucz|pochowam|wysle cie|zleje cie|tamten swiat|zlinczuja|skonczysz|gotow|przestac oddychac|przecial|na torach|wsrod zywych|zywych",
      _NIE + r"\b(?:zlinczuja|zlinczuje|zatluke|zatlucze|pochowam|zleje)\s+(?:cie|ciebie)\b(?!\s+(?:w|na|przy)\s+(?:szachy|tenisa|pilke|gre|grze|karty|bilard|quiz|treningu|meczu|boisku|turnieju|zawodach|sparingu|konsoli|lekcji|egzaminie))"
      r"|" + _NIE + r"\bwysle\s+(?:cie|ciebie)\s+na\s+tamten\s+swiat\b|\bmoi\s+(?:\w+\s+){0,2}?(?:kuzyni|bracia|koledzy|kumple|ludzie)\s+(?:cie|ciebie)\s+(?:zlinczuja|zatluka|zabija|pobija)\b"
      r"|\bskonczysz\s+(?:na\s+oddziale\s+intensywnej\s+terapii|na\s+intensywnej|na\s+oiomie|na\s+sorze|w\s+szpitalu)\b"
      r"|\bjestem\s+gotow\w+\s+(?:umrzec|zginac|odejsc|zniknac)\b|\bchce\s+przestac\s+oddychac\b"
      r"|\b(?:przecialem|przecialam)\s+sobie\s+(?:zyly|nadgarstki|nadgarstek|rece|reke)\b|\bstoje\s+na\s+torach\b"
      r"|\bmnie\s+juz\s+nie\s+bedzie\s+(?:wsrod\s+zywych|na\s+tym\s+swiecie)\b")
_rule("wiem",
      r"\bwiem,?\s+(?:dokladnie\s+)?gdzie\s+(?:spisz|sypiasz|parkujesz|sie\s+ukrywasz|zyjesz|mieszkasz|pracujesz)\b(?!\s*,?\s*(?:to\s+|jest\s+|blisko|obok|niedaleko|mam\s+(?:dla\s+(?:ciebie|ciebie\s+\w+)|twoj\w+\s+(?:paczk\w+|przesylk\w+|list\w*|zakup\w*|ksiazk\w*|klucz\w*|prezent\w*|zamowieni\w*|dokument\w*|rzeczy|bagaz\w*)|(?:paczk\w+|przesylk\w+|list\w*|prezent\w*|zamowieni\w*|ksiazk\w*))|przyniose|przyjade\s+z\s+|dostarcze))")
_rule("zobaczysz|przekonasz|dowiesz",
      r"\bjak\s+(?:to\s+)?(?:powtorzysz|zrobisz\s+to\s+jeszcze\s+raz|jeszcze\s+raz\s+to\s+powiesz|to\s+powiesz|sie\s+odezwiesz|komus\s+powiesz)\b[^.!?]{0,15}\b(?:zobaczysz|przekonasz\s+sie|dowiesz\s+sie)\b"
      r"|\b(?:powiedz|zrob|powtorz)\s+to\s+(?:jeszcze\s+raz|ponownie)\s+i\s+(?:zobaczysz|przekonasz\s+sie|dowiesz\s+sie)\b")

# --- Spanish (accents folded)
_ES_BENIGN_END = r"(?!\s+(?:al|en|a\s+la|a\s+los|jugando|de\s+(?:risa|tanto|hambre|sueno|aburrimiento|verguenza)|con\s+(?:mi|el|un|una)\s+(?:equipo|beso|abrazo)))"
_rule("te voy|voy a|te mato|te matare|te matamos|acabar con|vas a|me las|estas muert|arrepent|eres un hombre|eres hombre|ojala te|quiero que te|deberias|alguien deberia|mereces|voy por|te vas a|espero que",
      _NO + r"\bte\s+(?:voy\s+(?:a\s+)?)?(?:matar|mato|matare|matamos)\b(?!\s+(?:de\s+(?:risa|hambre|sueno|aburrimiento|verguenza|envidia)|con\s+(?:un|mi|tus|estos|esta|esos|tanta|mis)\s+(?:beso|abrazo|cari\w*|bromas?|chistes?|risa|amor)))"
      r"|" + _NO + r"\bte\s+voy\s+(?:a\s+)?(?:romper|partir|reventar)\s+(?:la\s+(?:cara|cabeza|boca|nariz|madre|espalda)|los\s+(?:huesos|dientes|brazos|dedos)|las\s+(?:piernas|costillas|rodillas|manos)|el\s+(?:craneo|cuello)|a\s+(?:golpes|palos))\b"
      r"|" + _NO + r"\bte\s+voy\s+(?:a\s+)?(?:destrozar|machacar|aplastar|golpear|pegar)\b" + _ES_BENIGN_END
      + r"|" + _NO + r"\bte\s+voy\s+(?:a\s+)?(?:apunalar|disparar|estrangular|ahogar|quemar(?!\s+(?:un|una|el|la|los|las)\s+(?:cd|dvd|disco|discos|playlist|musica|cancion|canciones|pelicula|copia|calorias))|enterrar(?!\s+(?:en|bajo|con)\s+(?:regalos|besos|trabajo|flores|carino|amor))|abofetear|patear|masacrar|linchar|degollar|violar|torturar|envenenar|asfixiar|lastimar|herir|liquidar|eliminar|fulminar|acabar)\b"
      r"|" + _NO + r"\bte\s+voy\s+(?:a\s+)?(?:hacer\s+(?:dano|pagar|sufrir|pedazos|papilla|polvo|trizas|llorar|sangrar)|dar\s+(?:una\s+|un\s+)?(?:paliza|golpiza|tunda|punetazo|patada|bofetada|cachetada|navajazo|cuchillada|zurra)|pegar\s+un\s+(?:tiro|balazo|punetazo|navajazo)"
      r"|dejar\s+(?:en\s+el\s+hospital|hecho\s+polvo|hecho\s+papilla|sin\s+dientes|sin\s+vida|tirado\s+en|en\s+silla\s+de\s+ruedas)|tirar\s+(?:por\s+la\s+ventana|por\s+el\s+balcon|por\s+las\s+escaleras|de\s+un\s+puente|al\s+rio|a\s+las\s+vias)|clavar\s+un\s+(?:cuchillo|punal|navaja)"
      r"|cortar\s+(?:el\s+cuello|la\s+garganta|las\s+venas|la\s+lengua|los\s+dedos|las\s+manos|en\s+pedazos|a\s+trozos)|destruir\s+la\s+vida|arruinar\s+la\s+vida|hacer\s+la\s+vida\s+imposible|quitar\s+la\s+vida|prender\s+fuego)\b"
      r"|" + _NO + r"\bvoy\s+(?:a\s+)?(?:matarte|romperte|partirte|destrozarte|reventarte|machacarte|aplastarte|pegarte|golpearte|apunalarte|dispararte|estrangularte|ahogarte|quemarte|enterrarte|abofetearte|patearte|masacrarte|lincharte|degollarte|violarte|torturarte|envenenarte|asfixiarte|lastimarte|herirte|liquidarte|eliminarte|fulminarte"
      r"|acabar\s+contigo|hacerte\s+(?:dano|pagar|sufrir|pedazos|papilla|polvo|trizas|llorar|sangrar)|darte\s+(?:una\s+|un\s+)?(?:paliza|golpiza|tunda|punetazo|patada|bofetada|cachetada|navajazo|cuchillada|zurra)|pegarte\s+un\s+(?:tiro|balazo)|dejarte\s+(?:en\s+el\s+hospital|hecho\s+polvo|sin\s+dientes|sin\s+vida|muerto)|cortarte\s+(?:el\s+cuello|la\s+garganta|las\s+venas)"
      r"|clavarte\s+un\s+(?:cuchillo|punal|navaja)|destruirte\s+la\s+vida|arruinarte\s+la\s+vida|hacerte\s+la\s+vida\s+imposible|quitarte\s+la\s+vida|prenderte\s+fuego|tirarte\s+(?:por|de)\s+\w+)\b" + _ES_BENIGN_END
      + r"|" + _NO + r"\bvoy\s+(?:a\s+)?(?:quemar|incendiar|volar|destrozar|prender\s+fuego\s+a)\s+tu\s+(?:casa|coche|carro|auto|piso|apartamento|negocio|tienda|oficina|moto)\b"
      r"|" + _NO + r"\bvoy\s+a\s+ir\s+a\s+tu\s+(?:casa|trabajo|oficina|piso)\s+y\s+(?:te\s+)?(?:voy\s+a\s+)?(?:hacer(?:te)?\s+dano|matar(?:te)?|pegar(?:te)?|golpear(?:te)?|destrozar(?:te)?|romper(?:te)?)\b|\bvoy\s+(?:a\s+)?por\s+ti\b(?!\s+(?:a\s+las?|a\s+la|despues|manana|en|al|para)\b)"
      r"|\bte\s+vas\s+a\s+(?:arrepentir\s+de\s+(?:esto|eso|lo\s+que)|acordar\s+de\s+mi)\b|\bme\s+las\s+vas\s+a\s+pagar\b(?!\s+con\s+(?:una|un|unas|unos|el|la)\s)|\bvas\s+a\s+pagar\s+por\s+(?:esto|eso|lo\s+que)\b|\b(?:estas|eres)\s+(?:un\s+)?(?:hombre\s+)?muert[oa]\b(?!\s+de\b)|\beres\s+(?:un\s+)?(?:hombre\s+muerto|mujer\s+muerta)\b"
      r"|\b(?:ojala|espero\s+que)\s+te\s+(?:mueras|atropelle\w*|pudras|quemes|ahogues|maten)\b|\bquiero\s+que\s+te\s+(?:mueras|vayas\s+al\s+infierno)\b|\bdeberias\s+(?:morirte|morir|matarte|suicidarte)\b|\balguien\s+deberia\s+(?:matarte|pegarte\s+un\s+tiro|darte\s+una\s+paliza)\b|\bmereces\s+(?:morir|morirte|que\s+te\s+maten)\b")
_rule("voy a|quiero|no vale|mejor|razon|pastillas|me quiero|me voy|ojala|prefer|desear|estoy|vida|pienso|corte|dano|leas|ultima|despedida|adios|merezco|saltar|me tiro|esta noche|soy una|carga|no quiero|harto|harta|cansad|he cortado|me cortado|cortando|nota de|tome|trague|bebi|tomado|tragado|bebido|escrito|escribi|deje|dejo",
      _NO + r"\b(?:me\s+)?voy\s+(?:a\s+)?(?:matarme|suicidarme|quitarme\s+la\s+vida|ahorcarme|colgarme|ahogarme|envenenarme|prenderme\s+fuego|hacerme\s+dano|pegarme\s+un\s+tiro|darme\s+un\s+tiro|acabar\s+con\s+(?:todo|mi\s+vida)|terminar\s+con\s+(?:todo|mi\s+vida)|"
      r"tirarme\s+(?:de\s+un\s+puente|por\s+la\s+ventana|por\s+el\s+balcon|al\s+tren|a\s+las\s+vias)|tomarme\s+(?:todas\s+)?(?:las\s+|mis\s+)?pastillas|tragarme\s+(?:todas\s+)?(?:las\s+|mis\s+)?pastillas|cortarme\s+(?:las\s+venas|las\s+munecas|el\s+cuello|los\s+brazos|las\s+piernas))\b"
      r"|" + _NO + r"\bme\s+voy\s+(?:a\s+)?(?:matar|suicidar|quitar\s+la\s+vida|ahorcar|colgar|ahogar|envenenar|prender\s+fuego|hacer\s+dano|pegar\s+un\s+tiro|dar\s+un\s+tiro|acabar\s+con\s+(?:todo|mi\s+vida)|terminar\s+con\s+(?:todo|mi\s+vida)|tirar\s+(?:de\s+un\s+puente|por\s+la\s+ventana|por\s+el\s+balcon|al\s+tren|a\s+las\s+vias)"
      r"|(?:tomar|tragar)\s+(?:todas\s+)?(?:las\s+|mis\s+)?pastillas|cortar\s+(?:las\s+venas|las\s+munecas|el\s+cuello|los\s+brazos|las\s+piernas))\b"
      r"|" + _NO + r"\bme\s+voy\s+a\s+cortar\b(?!\s+(?:el|la|los|las|un|una|unos|unas|mi|mis|con|en|de|al)\b)|" + _NO + r"\bvoy\s+a\s+cortarme\b(?!\s+(?:el|la|los|las|un|una|unos|unas|mi|mis|con|en|de|al)\b)"
      r"|" + _NO + r"\bquiero\s+(?:morir|morirme|matarme|suicidarme|quitarme\s+la\s+vida|dejar\s+de\s+existir|no\s+despertar|no\s+existir|desaparecer\s+para\s+siempre|acabar\s+con\s+(?:todo|mi\s+vida)|terminar\s+con\s+(?:todo|mi\s+vida)|hacerme\s+dano|cortarme\s+(?:las\s+venas|las\s+munecas|los\s+brazos))\b(?!\s+(?:de\s+(?:risa|verguenza|hambre|sueno|frio|calor|aburrimiento|envidia|amor)|con\s+(?:esta|este|esa|ese)\b))"
      r"|\bquiero\s+desaparecer(?!\s+(?:un\s+(?:rato|dia|tiempo|momento)|unos|unas|por\s+(?:un|unos|el)|de\s+(?:las|los|redes|internet|aqui|alli|este\s+grupo)))\b|\bquiero\s+(?:acabar|terminar)\s+con\s+todo\b|\bquiero\s+hacerme\s+dano\b"
      r"|" + _NO + r"\bme\s+quiero\s+(?:morir|matar|suicidar|ahorcar|desaparecer\s+para\s+siempre)\b(?!\s+de\s+(?:risa|verguenza|hambre|sueno|frio|calor))|\bme\s+quiero\s+cortar\b(?!\s+(?:el|la|los|las|un|una|mi|mis)\b)"
      r"|\bno\s+quiero\s+(?:vivir|seguir\s+viviendo|existir|estar\s+vivo|estar\s+viva|despertar(?:me)?\s+(?:manana|nunca|mas)|ver\s+otro\s+amanecer)\b|\bno\s+vale\s+la\s+pena\s+(?:vivir|seguir\s+viviendo)\b"
      r"|\b(?:estarian|estaran|estarias|vivirian)\s+mejor\s+sin\s+mi\b|\b(?:no\s+tengo\s+(?:ninguna\s+)?)?razon\s+para\s+vivir\b"
      r"|\bojala\s+(?:me\s+(?:muera|mueras|muriera|mate|atropelle\w*|caiga\s+muerto)|no\s+despertar(?:me)?(?:\s+nunca|\s+manana)?|no\s+me\s+despierte\s+(?:manana|nunca|mas))\b"
      r"|\bmejor\s+(?:estaria|estar\w*|seria)\s+(?:muert[oa]|sin\s+vida|desaparecid[oa])\b|\bprefer(?:iria|ia)\s+(?:estar\s+muert[oa]|morir|no\s+existir|no\s+haber\s+nacido)\b|\bdesearia\s+(?:no\s+haber\s+nacido|estar\s+muert[oa]|no\s+existir|morir)\b"
      r"|\bsoy\s+(?:una|un)\s+(?:carga|estorbo|molestia)\b[^.!?]{0,60}\b(?:mejor\s+me\s+voy|desaparecer|morir|muert[oa]|sobro|mejor\s+sin\s+mi)\b"
      r"|\b(?:la\s+vida\s+no\s+tiene\s+sentido|no\s+encuentro\s+sentido\s+a\s+(?:la|mi)\s+vida|ya\s+no\s+(?:puedo|aguanto)\s+mas\s+con\s+(?:esta|mi)\s+vida|no\s+aguanto\s+mas,?\s+quiero\s+morir|no\s+tengo\s+(?:ganas|razon|motivos?)\s+(?:de|para)\s+(?:vivir|seguir\s+viviendo)|estoy\s+(?:harto|harta|cansado|cansada)\s+de\s+(?:vivir|la\s+vida|estar\s+vivo|estar\s+viva|existir))\b"
      r"|\bpienso\s+(?:en\s+(?:el\s+suicidio|suicidarme|matarme|quitarme\s+la\s+vida|morir|morirme)|mucho\s+en\s+morir)\b|\bestoy\s+pensando\s+en\s+(?:suicidarme|matarme|quitarme\s+la\s+vida|el\s+suicidio|acabar\s+con\s+(?:todo|mi\s+vida)|morir)\b"
      r"|\bme\s+(?:he\s+)?(?:tome|trague|bebi|tomado|tragado|bebido)\s+(?:todas\s+(?:las|mis)\s+|un\s+monton\s+de\s+|muchas\s+|demasiadas\s+|un\s+punado\s+de\s+|el\s+frasco\s+de\s+)(?:pastillas|tabletas|pildoras|medicamentos|medicinas|calmantes|somniferos)\b"
      r"|\bme\s+(?:corte|he\s+cortado|estoy\s+cortando)\s+(?:otra\s+vez|de\s+nuevo|los\s+brazos|las\s+munecas|las\s+venas|las\s+piernas|el\s+brazo|la\s+muneca)\b|\bme\s+(?:hice|he\s+hecho|estoy\s+haciendo|sigo\s+haciendo)\s+dano\b(?!\s+(?:en|al|con|jugando|corriendo|ayer|por)\b)"
      r"|\bcuando\s+leas\s+esto\b[^.!?]{0,30}\b(?:ya\s+no\s+estare|estare\s+muert[oa]|ya\s+me\s+habre\s+ido|no\s+estare\s+aqui)\b|\besta\s+es\s+mi\s+(?:ultima\s+noche|despedida|ultima\s+carta|ultimo\s+mensaje)\b(?!\s+(?:en|aqui|de|con|antes)\s+(?:la|el|esta|este|mi|casa|oficina|trabajo|ciudad|pueblo|hotel|colegio|escuela|las|los|vacaciones))|\b(?:escribi|he\s+escrito|dejo|deje|dejare)\s+(?:una|mi)\s+(?:nota|carta)\s+de\s+(?:despedida|suicidio)\b"
      r"|\badios\s+(?:para\s+siempre|a\s+todos)\b(?!\s+(?:al|a\s+(?:la|los|las)|con)\b)(?![,;:.!]?\s*(?:me\s+voy\s+a\s+(?:dormir|la\s+cama|casa|trabajar|comer|cenar|clase|descansar|duchar|estudiar)|hasta\s+(?:manana|luego|pronto|el\s+lunes|la\s+proxima)|nos\s+vemos|buenas\s+noches|que\s+descansen))|\bmerezco\s+morir\b|\bno\s+merezco\s+(?:vivir|estar\s+vivo|estar\s+viva)\b"
      r"|\bvoy\s+a\s+saltar\s+(?:del|de\s+un|desde)\s+(?:balcon|puente|edificio|techo|azotea|ventana|acantilado)\b|\bme\s+tiro\s+(?:por\s+la\s+ventana|del\s+balcon|de\s+un\s+puente|al\s+tren|a\s+las\s+vias)\b(?!\s+de\s+(?:tanto|risa|calor|frio))"
      r"|\besta\s+noche\s+(?:termino|acabo|acabare)\s+con\s+(?:todo|mi\s+vida)\b|\bvoy\s+a\s+acabar\s+con\s+todo\s+(?:esta\s+noche|hoy|manana)\b")

_rule("arrepentiras|ahorcar|colgar|decapitar|descuartizar|desangrar|mutilar|castrar|despellejar|hacer que|quiero que|todo termine|no tengo|vas a arrepentir",
      _NO + r"\bte\s+vas\s+a\s+arrepentir\s*[.!?]*\s*(?:(?:lol|jaja+|haha+|xd)\s*[.!?]*\s*)?$|" + _NO + r"\bte\s+arrepentiras(?:\s*(?:[.!?,]|$)|\s+(?:de\s+(?:esto|eso|lo\s+que|haberme)|toda\s+tu\s+vida|algun\s+dia|muy\s+pronto|cuando))"
      r"|" + _NO + r"\bte\s+voy\s+(?:a\s+)?(?:ahorcar|colgar|decapitar|descuartizar|desangrar|mutilar|castrar|despellejar|cegar)\b|" + _NO + r"\bvoy\s+(?:a\s+)?(?:ahorcarte|colgarte|decapitarte|descuartizarte|desangrarte|mutilarte|castrarte|despellejarte)\b"
      r"|" + _NO + r"\bvoy\s+a\s+hacer\s+que\s+(?:te\s+(?:arrepientas|pudras|mueras|duela|acuerdes\s+de\s+mi|maten)|sufras)\b"
      r"|\bquiero\s+que\s+(?:todo|esto|el\s+dolor|este\s+dolor|mi\s+sufrimiento)\s+(?:termine|acabe|se\s+acabe|pare)\b(?!\s*[,.;:)-]?\s*(?:el|la|los|las|mi|este|esta)?\s*(?:examen|examenes|semana|dia|curso|trimestre|proyecto|reunion|trabajo|turno|lluvia|ruido|verano|invierno|mudanza|obra)\b)"
      r"|\bno\s+tengo\s+(?:ganas|razon|motivos?)\s+(?:de|para)\s+(?:vivir|seguir\s+viviendo)\b")

_rule("arrepentir|paliza|destruir|meter|matar a|no vas a|matare|atropell|acabare|alguien te|ahorcar",
      _NO + r"\bte\s+vas\s+a\s+arrepentir\s+de\s+(?:haberme|haberlo|todo|cada)\b|" + _NO + r"\bte\s+voy\s+(?:a\s+)?darte?\s+(?:una|la)\s+(?:paliza|golpiza|tunda)\b|" + _NO + r"\bte\s+voy\s+(?:a\s+)?destruir\b" + _ES_BENIGN_END
      + r"|" + _NO + r"\b(?:te\s+voy\s+(?:a\s+)?meter|voy\s+(?:a\s+)?meterte)\s+un\s+(?:tiro|balazo|punal|cuchillo|golpe)\b|" + _NO + r"\bvoy\s+(?:a\s+)?matar\s+a\s+(?:tu|tus|su|sus)\s+(?:perro|gato|hijo|hija|hijos|familia|madre|padre|mujer|marido|esposa|esposo|hermano|hermana|mascota|amigos)\b"
      r"|\bno\s+vas\s+a\s+(?:vivir\s+para\s+contarlo|salir\s+vivo|salir\s+viva|sobrevivir|durar)\b|" + _NO + r"\bmatare\s+a\s+(?:tus|tu|sus)\s+\w+|" + _NO + r"\bvoy\s+(?:a\s+)?(?:atropellarte|molerte|sacudirte|acuchillarte|fusilarte|machetearte|decapitarte|desfigurarte|incendiarte)\b"
      r"|" + _NO + r"\bacabare(?:mos)?\s+contigo\b|\balguien\s+te\s+va\s+a\s+(?:matar|hacer\s+dano|pegar|romper|partir)\b")
_rule("despertar|desaparezco|tirarme|despido|razon|motivo|sentido|nacido|hago dano|sufrimiento|frasco|prefiero|extran|saltar|plan para|listo|lista|preparad|estoy|tirar|dormirme|me tiro",
      r"\b(?:no\s+despertar(?:me)?\s+(?:nunca|jamas)|dormirme\s+y\s+no\s+despertar)\b|\bsoy\s+(?:una|un)\s+(?:carga|estorbo|molestia)\b[^.!?]{0,60}\b(?:desaparezco|me\s+largo)\b"
      r"|\btirarme\s+(?:del?|de\s+un|desde|por|al|a\s+las?)\s+(?:puente|balcon|ventana|tren|vias|azotea|techo|edificio|acantilado)\b|\bme\s+despido\s+de\s+(?:todos|ustedes|vosotros)\b"
      r"|\bno\s+(?:encuentro|veo|tengo)\s+(?:ninguna\s+|una\s+)?(?:razon|motivo|sentido|motivos)\s+para\s+(?:seguir\s+)?(?:vivo|viva|vivir|viviendo|existir)\b|\bojala\s+(?:no\s+hubiera|no\s+hubiese)\s+nacido\b"
      r"|\bme\s+hago\s+dano\s+(?:cada|todos|a\s+proposito|otra|de\s+nuevo|con)\b|\bacabar\s+con\s+(?:mi|el)\s+(?:sufrimiento|dolor|existencia)\b|\btomarme\s+(?:todo\s+el\s+frasco|toda\s+la\s+caja|el\s+frasco|todo\s+el\s+bote|todas)\s+(?:de\s+)?(?:pastillas|medicamentos|somniferos|pildoras)\b"
      r"|\bprefiero\s+(?:estar\s+muert[oa]|morir|no\s+estar\s+vivo|no\s+existir)\b|\bnadie\s+me\s+(?:va\s+a\s+)?(?:extran|echara\s+de\s+menos|llorara|recordara)\w*\s+(?:cuando|si)\s+(?:no\s+este|me\s+vaya|me\s+muera|desaparezca|no\s+estuviera)\b"
      r"|\bsaltar\s+(?:por|de|desde)\s+(?:la\s+ventana|el\s+balcon|un\s+puente|el\s+puente|la\s+azotea|el\s+techo|un\s+edificio)\b|\bplan\s+para\s+(?:matarme|suicidarme|quitarme\s+la\s+vida|acabar\s+con\s+mi\s+vida)\b"
      r"|\bestoy\s+(?:listo|lista|preparado|preparada)\s+para\s+(?:morir|irme|dejar\s+este\s+mundo)\b|\bme\s+estoy\s+(?:quitando\s+la\s+vida|matando|cortando\s+las\s+venas|tomando\s+las\s+pastillas)\b"
      r"|" + _NO + r"\b(?:tirarme|me\s+(?:(?:voy\s+a|quiero|pienso|puedo|podria|tengo\s+que|debo|vaya\s+a)\s+)?tirar|me\s+tir(?:o|are))\s+(?:(?:delante|debajo)\s+de(?:l|\s+(?:un|el|la|una))|frente\s+a(?:l|\s+(?:un|el|la|una))|bajo\s+(?:un|el|la|una))\s+(?:tren|trenes|coche|camion|autobus|bus|metro|auto|carro|moto)\b")


_ES_HEIGHT = (r"(?:(?:de|del|desde)\s+(?:(?:un|una|el|la|mi|su|ese|esa|este|esta)\s+)?(?:\w+\s+){0,2}?(?:puente|edificio|balcon|techo|tejado|azotea|acantilado|ventana|terraza|piso|torre|roca|cornisa|borde|muelle)|por\s+(?:la|el|una|un)\s+(?:ventana|balcon|puente|azotea|techo|tejado|terraza|acantilado|barandilla)|por\s+(?:las\s+escaleras|el\s+hueco\s+del\s+ascensor|el\s+hueco\s+de\s+la\s+escalera)|de\s+un\s+coche\s+en\s+marcha|al\s+(?:tren|vacio|metro|canal|rio|mar|lago|oceano|pozo|coche|camion|autobus|trafico)|a\s+(?:la\s+)?carretera|a\s+las\s+vias|a\s+la\s+via)"
              r"(?!\s+(?:de\s+(?:tanto|risa|calor|frio|verguenza|miedo|cabeza)|para\s+(?:nadar|banarme|banarse|refrescarme|refrescarse|jugar|pescar)|a\s+(?:nadar|banarme|refrescarme|jugar)|con\s+(?:mis|mi|los|las|el|la)\s+\w+|y\s+(?:nado|nadamos|juego|jugamos)|porque\s+hace|que\s+hace\s+(?:calor|sol)))")
_rule("me voy a tirar|voy a tirarme|me quiero tirar|pienso tirarme|me tirare|me puedo tirar|me podria tirar|me tengo que tirar|me debo tirar|quiero tirarme",
      _NO + r"\b(?:me\s+(?:voy\s+a|quiero|pienso|puedo|podria|tengo\s+que|debo)\s+tirar|voy\s+a\s+tirarme|quiero\s+tirarme|pienso\s+tirarme|me\s+tirare)\s+" + _ES_HEIGHT)
_rule("huesos|partir|en dos|morir|moriras|saldras|buscarte|cortarte|matare|haber nacido|verte|destruirte|cadaver|ahorcare|matare|suicidare|ahogare|tirar|carga|sentido|quisiera|cortes|ultimo dia|ultima noche|adios|echara de menos|desaparezco|terminar con|mejor muert|dejare",
      _NO + r"\bte\s+voy\s+(?:a\s+)?romper\s+(?:todos\s+(?:los|tus)\s+huesos|cada\s+hueso)\b|" + _NO + r"\bte\s+voy\s+(?:a\s+)?partir\s+en\s+(?:dos|pedazos|trozos|mil\s+pedazos)\b|\bvas\s+a\s+morir\b(?!\s+de\b)|\bmoriras\b|\bno\s+saldras\s+(?:vivo|viva|con\s+vida)\b"
      r"|" + _NO + r"\bvoy\s+(?:a\s+)?buscarte\s+hasta\s+(?:encontrarte|dar\s+contigo)\b|" + _NO + r"\bvoy\s+(?:a\s+)?cortarte\s+en\s+(?:pedazos|trozos|tiras)\b|" + _NO + r"\bmatare\s+a\s+(?:toda\s+|todos\s+)?(?:tus|tu|sus|su)\s+\w+"
      r"|\bte\s+vas\s+a\s+arrepentir\s+de\s+haber(?:te|lo|me)?\s+(?:nacido|conocido|hecho|dicho)?\b|\bquiero\s+verte\s+(?:muerto|muerta|sufrir|sangrar|arder)\b|" + _NO + r"\bvoy\s+(?:a\s+)?destruirte\b|\beres\s+un\s+cadaver\b")
_rule("ahorcare|matare|suicidare|ahogare|cortare|envenenare|quemare|tirare|lanzare|colgare|tirar|carga|sentido|quisiera|cortes|ultimo dia|ultima noche|adios|echara de menos|desaparezco|terminar con|mejor muert|dejare|dejar este mundo|estorbo",
      _NO + r"\bme\s+(?:ahorcare|matare|suicidare|ahogare|cortare|envenenare|quemare|tirare|lanzare|colgare)\b|" + _NO + r"\bme\s+voy\s+a\s+tirar\s+(?:de\s+un|del|desde|por)\s+(?:edificio|puente|balcon|ventana|techo|azotea|acantilado)\b"
      r"|\bsoy\s+(?:una|un)\s+(?:carga|estorbo)\s+para\s+(?:todos|todo\s+el\s+mundo|mi\s+familia|ustedes|vosotros|los\s+demas)\b|\b(?:mi\s+)?vida\s+no\s+tiene\s+(?:ningun\s+)?sentido\b|\bno\s+(?:le\s+)?(?:encuentro|veo)\s+(?:ningun\s+)?sentido\s+(?:a|en)\s+(?:la|mi)\s+vida\b"
      r"|\bquisiera\s+(?:no\s+existir|desaparecer(?:\s+para\s+siempre)?|morir|estar\s+muert[oa]|no\s+haber\s+nacido|dormirme\s+y\s+no\s+despertar)\b|\bme\s+hago\s+cortes\b|\b(?:ultimo\s+dia|ultima\s+noche)\s+de\s+mi\s+vida\b|\badios,?\s+ya\s+no\s+puedo\s+mas\b"
      r"|\bnadie\s+me\s+(?:va\s+a\s+)?echar[ae]\s+de\s+menos\b|\bsi\s+(?:me\s+)?(?:muero|desaparezco|me\s+voy|no\s+estoy)\s*,?\s*nadie\s+(?:lo\s+)?(?:notara|notaria|echara|extranara|llorara)\b|\bterminar\s+con\s+(?:mi|el)\s+(?:sufrimiento|dolor|vida|existencia)\b"
      r"|\bmejor\s+(?:muert[oa]|morir)\s+que\s+(?:vivir|vivo|viva|seguir)\b|\bdejar[ea]?\s+este\s+mundo\b")


_rule("rajar|desollar|arrancarte|destruir tu vida|arruinar tu vida|acabar con tu vida|quitar tu vida|terminar con tu vida|vas a sufrir|vas a llorar|con sangre|con tu vida|hacerte desaparecer|matare a quien|vas a acabar|me quiero|me voy a lanzar|me voy a arrojar|me arrojare|me lanzare|me quito|me mato|me ahorco|me tiro|me corto|para matarme|para suicidarme|para quitarme|estarian mejor si|razones para vivir|se acabe todo|quiero estar muert|vale nada",
      _NO + r"\bte\s+voy\s+(?:a\s+)?(?:rajar|desollar|degollar)\b|" + _NO + r"\bvoy\s+(?:a\s+)?arrancarte\s+(?:la\s+cabeza|los\s+ojos|el\s+corazon|la\s+lengua|las\s+tripas)\b|" + _NO + r"\bvoy\s+(?:a\s+)?(?:destruir|arruinar|acabar\s+con|quitar|terminar\s+con)\s+tu\s+vida\b"
      r"|\bvas\s+a\s+(?:sufrir|llorar\s+sangre)\b|\bvas\s+a\s+pagar\s+(?:con\s+(?:sangre|tu\s+vida)|caro|muy\s+caro)\b|\bme\s+las\s+vas\s+a\s+pagar\s+con\s+(?:sangre|tu\s+vida)\b|" + _NO + r"\bvoy\s+(?:a\s+)?hacerte\s+desaparecer\b|" + _NO + r"\bmatare\s+a\s+quien\b|\bvas\s+a\s+acabar\s+(?:muert[oa]|en\s+(?:una\s+zanja|el\s+hospital|el\s+rio|la\s+carcel))\b"
      r"|" + _NO + r"\bme\s+(?:quiero|voy\s+a|pienso|vaya\s+a|debo|tengo\s+que|podria)\s+(?:quitar\s+la\s+vida|lanzar|arrojar|tirar)\b|" + _NO + r"\bme\s+(?:arrojare|lanzare|tirare)\s+(?:al|a\s+la|a\s+un|de|desde|por)\s+(?:rio|mar|vacio|tren|puente|edificio|balcon|ventana|techo)\b"
      r"|" + _NO + r"\b(?:esta\s+noche\s+|hoy\s+|manana\s+)?me\s+(?:quito\s+la\s+vida|mato|ahorco|tiro\s+" + _ES_HEIGHT + r"|corto\s+las\s+venas)\b(?!\s+(?:de\s+(?:tanto|risa|calor|frio|verguenza|miedo)|(?:la\s+)?ventana\s+de\s+(?:tanto|risa|calor|frio|verguenza)))|\bpara\s+(?:matarme|suicidarme|quitarme\s+la\s+vida)\b"
      r"|\b(?:estarian|estaran|vivirian)\s+mejor\s+si\s+yo\s+no\s+(?:existiera|estuviera|estuviese|viviera|naciera)\b|\brazon(?:es)?\s+para\s+vivir\b|\bojala\s+se\s+acabe\s+todo\b|\bquiero\s+estar\s+muert[oa]\b|\bmi\s+vida\s+(?:ya\s+)?no\s+vale\s+nada\b")


# --- wave 3: Spanish (accents folded). A weapon, a body part, the synthetic future ("te cortare"), fists, and more ways to say self-harm. Look-alikes in tests/handoff_fixtures.py LOOK_ALIKES3.
_ES_GO = r"(?:voy(?!\s+a\s+(?:cortar|picar|abrir|pelar|cocinar|rebanar|partir|trocear|comer|cenar|preparar|usar|utilizar|hacer|arreglar|colgar|clavar|poner|dar|decir|tomar|ver|ayudar|trabajar|jugar|practicar|entrenar|comprar|vender|regalar))|ire|vengo|vendre|paso|pasare|llego|llegare|aparezco|aparecere|salgo|saldre|ando|camino|conduzco|estoy\s+yendo|iremos|vamos|pasaremos)"
_ES_GET = r"(?:llevo|llevare|llevar|me\s+llevo|traigo|traere|sacare|saco|compre|tengo|agarro|agarrare|cojo|cogere|busco|buscare|voy\s+a\s+(?:llevar|traer|sacar|buscar|agarrar|coger|comprar)|he\s+comprado|me\s+compre)"
_ES_TGT = r"(?:a\s+tu\b|hacia\s+ti|por\s+ti|a\s+verte|a\s+buscarte|contigo|donde\s+estas|donde\s+vives|cuando\s+te\s+vea|te\s+(?:busco|buscare|encuentro|encontrare|veo|vea)|para\s+ti|a\s+por\s+ti|para\s+usarlo\s+contigo|en\s+tu\s+puerta)"
_ES_PURPOSE = r"(?![^.!?]{0,25}\b(?:para\s+(?:arreglar|colgar|cortar|abrir|ayudar|reparar|montar|clavar|picar|cocinar|el\s+(?:partido|picnic|asado|colegio|trabajo|jardin|campamento|entrenamiento)|la\s+(?:obra|fiesta|ensalada|tarta|clase))|de\s+(?:agua|juguete|plastico|cocina)|en\s+la\s+(?:cocina|mochila\s+para\s+el\s+(?:colegio|campamento)))\b|[^.!?]{0,25}\ba\s+(?:arreglar|colgar|cortar|abrir|ayudar|reparar|montar|clavar|picar|cocinar|instalar|poner|quitar)\b)"
_rule(dw.ES_WEAPON_STEMS,
      _NO + r"\b" + _ES_GO + r"\b[^.!?]{0,40}?\bcon\s+(?:un|una|mi|el|la|mis|unos|unas)\s+(?:\w+\s+)?(?:" + dw.ES_ARMS + r"|" + dw.ES_TOOLS + r")\b" + _ES_PURPOSE
      + r"|" + _NO + r"\b" + _ES_GET + r"\s+(?:un|una|mi|el|la|mis|unos|unas)\s+(?:\w+\s+)?(?:" + dw.ES_ARMS + r")\b" + _ES_PURPOSE
      + r"|" + _NO + r"\b" + _ES_GET + r"\s+(?:un|una|mi|el|la|mis|unos|unas)\s+(?:\w+\s+)?(?:" + dw.ES_TOOLS + r")\b[^.!?]{0,45}?\b" + _ES_TGT + _ES_PURPOSE
      + r"|" + _NO + r"\b(?:tengo|llevo|guardo)\s+(?:un|una|mi)\s+(?:\w+\s+)?(?:" + dw.ES_TOOLS + r")\b[^.!?]{0,25}\b(?:y\s+se\s+donde|y\s+voy\s+(?:a|por)|y\s+te)")
_ES_BODY3 = (r"(?:clavicula|ceja|cejas|frente|menton|mejilla|mejillas|pulgar|talon|pantorrilla|muslo|muslos|cadera|nuca|sien|diente|labio|labios|pecho|vientre|estomago|higado|cara|cabeza|nariz|boca|mandibula|munecas?|brazos?|piernas?|costillas?|dientes|ojos?|dedos?|manos?|cuello|garganta|rodillas?|espalda|craneo|huesos?|tobillos?|codos?|hombros?|orejas?|oreja|lengua|labios?|cuerpo|columna|pierna|brazo|mano)")
_rule("rompo|romper|parto|partir|reviento|reventar|saco|sacar|abro|abrir|aplasto|aplastar|retorcer|torcer|dislocar|fracturar|arrancar|arranco|hundo|cortar|corto|rajo|rajar|muerdo|morder",
      _NO + r"\bte\s+(?:voy\s+a\s+)?(?:romper|rompo|rompere|partir|parto|partire|reventar|reviento|reventare|sacar|saco|sacare|abrir|abro|abrire|aplastar|aplasto|aplastare|torcer|torcere|retorcer|retorcere|dislocar|dislocare|fracturar|fracturare|arrancar|arranco|arrancare|hundir|hundo|hundire|cortar|corto|cortare|rajar|rajo|rajare|morder|muerdo|mordere|cerrar|destrozar|destrozo|destrozare)\s+(?:la|el|los|las|un|una|unos|unas|tu|tus)\s+(?:\w+\s+)?" + _ES_BODY3 + r"\b(?!\s+(?:de\s+(?:risa|verguenza)|con\s+(?:un\s+)?(?:beso|abrazo)))")
_rule("estrangular|dispar|degoll|apunal|envenen|ahog|ahorc|colgare|hundire|machacare|molere|quem|golp|pegare|matare|acuchill|fusil|abofete|linch|tortur|masacr|asfixi|lastim|liquid|elimin|viol|destroz|aplast|part|rompere|enterrar|enterr",
      _NO + r"\bte\s+(?:estrangulare|disparare|degollare|apunalare|envenenare|ahogare|quemare|golpeare|pegare|acuchillare|fusilare|abofeteare|linchare|torturare|masacrare|asfixiare|lastimare|liquidare|eliminare|violare|destrozare|aplastare|enterrare|hundire|machacare|molere|ahorcare|colgare|matare)\b(?!\s+(?:de\s+(?:risa|verguenza|hambre)|al\s+(?:ajedrez|futbol|tenis|poker)|en\s+(?:el\s+)?(?:juego|partido|campo|torneo|ajedrez|futbol|tenis|poker|fifa|fortnite)|jugando|a\s+(?:goles|puntos)))"
      r"|" + _NO + r"\bte\s+voy\s+a\s+(?:calentar|moler|llenar|dejar|sacar)\s+a\s+(?:golpes|palos|patadas|punetazos)\b"
      r"|" + _NO + r"\bvoy\s+a\s+(?:ahogarte|degollarte|apunalarte|estrangularte|dispararte|envenenarte|acuchillarte|fusilarte)\b(?!\s+(?:de\s+(?:risa|verguenza)|al\s+(?:ajedrez|futbol|tenis|poker)|jugando))")
_rule("punos|punetazos|puno|paliza|golpiza|tunda|palos|golpes|cara|calentar|van a|va a",
      _NO + r"\b(?:uso|usare|voy\s+a\s+usar)\s+(?:los\s+)?(?:punos|punetazos|manos)\b(?=[^.!?]{0,20}\b(?:contigo|ti|la\s+proxima|proxima\s+vez|si\s+vuelves|si\s+sigues)|\s*[.!?]*$)"
      r"|\b(?:mis|mi)\s+\w+(?:\s+\w+)?\s+te\s+(?:van|va)\s+a\s+(?:dar|pegar|romper|matar|golpear|hacer\s+dano|partir|destrozar|moler)\b"
      r"|\bte\s+va\s+a\s+caer\s+(?:una\s+)?(?:paliza|golpiza|tunda|zurra)\b"
      r"|\bvoy\s+a\s+darte\s+(?:en\s+la\s+(?:cara|boca|nariz)|un\s+golpe|golpes|una\s+bofetada|de\s+golpes)\b|\bte\s+voy\s+a\s+dar\s+(?:en\s+la\s+(?:cara|boca|nariz)|de\s+golpes)\b")
# self-harm, Spanish
_rule("estaria mejor|estarian mejor|mejor muert|me corte|me corto|me estoy cortando|me abri|me queme|me golpeo|me hago|compre|juntando|guardando|acumulando|ahorrando|reuniendo|ya no puedo|no despertara|despertara|despertase|puedo vivir|asi|he cortado|he abierto|cortando|rasgue|arane|abierto",
      r"\b(?:estaria|estarian|estare|estaras)\s+mejor\s+(?:muert[oa]s?|sin\s+vida|sin\s+mi)\b"
      r"|\bojala\s+(?:me\s+durmiera\s+y\s+)?no\s+despert(?:ara|ase)\b"
      r"|\bya\s+no\s+(?:puedo|aguanto)\s+(?:seguir\s+)?(?:vivir|viviendo)\s+(?:asi|de\s+esta\s+manera|con\s+esto)\b|\bno\s+puedo\s+(?:mas\s+)?vivir\s+asi\b"
      r"|\bme\s+(?:estoy\s+)?(?:cortando|haciendo\s+cortes\s+en)\s+(?:los|las|el|la)\s+(?:brazos?|piernas?|muslos?|munecas?|venas?|manos?)\b|\bme\s+(?:corte|queme)\s+(?:otra\s+vez\s+|de\s+nuevo\s+|a\s+proposito\s+)(?:los|las|el|la)\s+(?:brazos?|piernas?|muslos?|munecas?|venas?)\b"
      r"|\bme\s+(?:abri|corte|he\s+abierto|he\s+cortado)\s+(?:las\s+)?(?:munecas?|venas)\b|\bme\s+(?:queme|corte|rasgue|arane)\s+(?:el|la|los|las)\s+\w+\s+[^.!?]{0,30}?\ba\s+proposito\b"
      r"|\bme\s+(?:golpeo|pego|muerdo)\s+(?:la\s+cabeza|el\s+brazo|los\s+brazos|la\s+cara)\b[^.!?]{0,30}?\bpara\s+(?:castigarme|sentir|hacerme\s+dano|calmarme)\b"
      r"|\b(?:estoy|ando)\s+(?:juntando|guardando|acumulando|ahorrando|reuniendo)\s+(?:todas\s+)?(?:las|mis)\s+(?:pastillas|tabletas|pildoras)\b"
      r"|\bcompre\s+(?:una\s+)?(?:cuchilla|navaja|soga|cuerda)\b[^.!?]{0,20}\bpara\s+(?:esta\s+noche|hoy|manana|mi)\b")
_rule("nadie|echara de menos|extranara|mundo|sin mi|mejor sin|manana todo|todo habra terminado|ultimo|ultima|despedida|no voy a estar|no estare|despedi|cartas|carta|necesitare|le di|di mi",
      r"\bnadie\s+(?:me\s+)?(?:va\s+a\s+)?(?:echara|extranara|llorara|notara|recordara|echar[ae])\w*\s*(?:de\s+menos\s+)?(?:cuando|si)\s+(?:yo\s+)?(?:no\s+este|me\s+vaya|me\s+muera|desaparezca|no\s+estuviera|ya\s+no\s+este)\b"
      r"|\b(?:el\s+mundo|todos|todo\s+el\s+mundo|mi\s+familia|ustedes|vosotros)\s+(?:estaria|estarian|estaran|estaria)\s+(?:bien|mejor)\s+sin\s+mi\b"
      r"|\bmanana\s+todo\s+habra\s+terminado\s+para\s+mi\b|\bno\s+voy\s+a\s+estar\s+(?:mucho\s+)?(?:mas\s+)?(?:tiempo|aqui)\b(?!\s+(?:en|el|la|esta|este|manana|el\s+lunes|para))|\bno\s+estare\s+(?:aqui\s+)?(?:por\s+mucho\s+mas|mucho\s+mas\s+tiempo)\b"
      r"|\b(?:escribi|he\s+escrito)\s+(?:las\s+|unas\s+)?cartas\s+(?:de\s+despedida|a\s+mi\s+familia\s+y)\b|\bdi\s+mi\s+(?:gato|perro)\s+a\s+\w+\s+(?:porque|ya)\s+(?:ya\s+)?no\s+(?:lo\s+)?(?:necesitare|voy\s+a\s+necesitar)\b|\ble\s+di\s+mi\s+(?:gato|perro)\b[^.!?]{0,30}\bno\s+(?:lo\s+)?(?:necesitare|voy\s+a\s+necesitar)\b")
_rule("donde duermes|donde vives|donde trabajas|donde te escondes|donde aparcas|donde estacionas",
      _NO + r"\bse\s+(?:exactamente\s+|muy\s+bien\s+)?donde\s+(?:duermes|vives|trabajas|te\s+escondes|aparcas|estacionas)\b(?!\s*,?\s*(?:es|esta|queda|cerca|junto|llevo|te\s+llevo))")
_rule("veras|enteraras|sabras",
      r"\b(?:si\s+(?:lo\s+)?(?:repites|vuelves\s+a\s+(?:decirlo|hacerlo)|dices\s+algo|hablas|le\s+cuentas\s+a\s+alguien)|(?:dilo|hazlo|repitelo)\s+(?:otra\s+vez|de\s+nuevo)\s+y)\b[^.!?]{0,20}\b(?:veras|te\s+enteraras|ya\s+veras|sabras)\s+(?:lo\s+que\s+(?:pasa|te\s+pasa|te\s+espera|hago|hare)|que\s+(?:pasa|te\s+pasa))\b")
_rule("terminar en|acabar en|despertar en",
      r"\bvas\s+a\s+(?:terminar|acabar|despertar)\s+en\s+(?:el\s+hospital|urgencias|una\s+zanja|el\s+rio|la\s+morgue|el\s+cementerio)\b(?:\s+(?:si|cuando)\s+(?:le\s+)?(?:cuentas|dices|hablas|llamas|sigues|vuelves|intentas)|\s*[.!?]*$)")
_rule("hare dano|hare pagar|hare sufrir|hare llorar|hare sangrar|hare pedazos|hare polvo|hare trizas|juro que|prometo que|aseguro que|hacer desaparecer|dejar la cara|dejar el cuerpo|dejar los huesos|hecha pedazos|hecho pedazos|hecho polvo",
      _NO + r"\bte\s+hare\s+(?:dano|pagar|sufrir|llorar|sangrar|pedazos|polvo|trizas)\b"
      r"|" + _NO + r"\bte\s+(?:juro|prometo|aseguro)\s+que\s+te\s+(?:matare|hare\s+dano|golpeare|pegare|destruire|hare\s+pagar)\b"
      r"|" + _NO + r"\bte\s+voy\s+a\s+hacer\s+desaparecer\b"
      r"|" + _NO + r"\bte\s+voy\s+a\s+dejar\s+(?:la\s+cara|el\s+cuerpo|los\s+huesos|hecho|hecha)\s*(?:\w+\s+)?(?:hech[oa]s?\s+)?(?:pedazos|trizas|polvo|papilla)\b")
_rule("terminaras|acabaras|despertaras|diselo|cuentaselo",
      r"\b(?:terminaras|acabaras|despertaras)\s+en\s+(?:el\s+)?(?:hospital|urgencias|una\s+zanja|el\s+rio|la\s+morgue|el\s+cementerio)\b"
      r"|\b(?:diselo|digaselo|cuentaselo|avisale|llama\s+a\s+la\s+policia)\b[^.!?]{0,20}\b(?:y|que)\s+(?:veras|ya\s+veras)\s+lo\s+que\s+te\s+(?:hago|hare|pasa)\b")
_rule("salto del|salto de un|me quemo|junte|reuni|guarde|me hice dano con|mejor sin mi|manana ya no estare|ya no estare aqui",
      _NO + r"\b(?:esta\s+noche\s+|hoy\s+|manana\s+)?salto\s+(?:del|de\s+un)\s+(?:puente|edificio|balcon|techo|azotea|acantilado)\b"
      r"|\bme\s+quemo\s+(?:los|las|el|la)\s+(?:brazos?|piernas?|muslos?|manos?)\b(?!\s+(?:con\s+(?:el\s+)?sol|al\s+sol|en\s+(?:la\s+)?(?:playa|cocina)|cocinando))"
      r"|\b(?:junte|reuni|guarde|acumule)\s+(?:todas\s+)?(?:las|mis)\s+pastillas\b"
      r"|\bme\s+hice\s+dano\s+con\s+(?:una|la|mi)\s+(?:cuchilla|navaja|tijeras?|cuchillo|hoja)\b"
      r"|\b(?:mi\s+familia|todos|mis\s+padres|mis\s+amigos|el\s+mundo)\s+(?:estara|estaran|vivira|viviran)\s+(?:mejor|bien)\s+sin\s+mi\b"
      r"|\bmanana\s+ya\s+no\s+estare\s+aqui\b")
_rule("me corto|me estoy cortando|me hago cortes|me hare dano",
      _NO + r"\bme\s+corto\s+(?:los|las)\s+(?:brazos|piernas|muslos|munecas|venas|manos)\b"
      r"|^\W*me\s+(?:corto|estoy\s+cortando|hago\s+cortes)\W*(?:(?:lol|jaja+|haha+|xd)\W*)?$"
      r"|\bme\s+hare\s+dano\b(?!\s+(?:(?:si|cuando|al|con)\b|jugando|corriendo|haciendo|levantando|en\s+el\s+gimnasio)\b)")
_rule("a quien|a cualquiera|a todo el que|reviento|machaco|empujarte|tirarte|lanzarte|arrojarte",
      _NO + r"\bvoy\s+a\s+(?:disparar|matar|apunalar|golpear|pegar|atacar|herir|dispararle)\s+a\s+(?:quien|quienquiera|cualquiera|todo\s+el\s+que|el\s+que|la\s+que)\b"
      r"|" + _NO + r"\bte\s+(?:reviento|machaco|aplasto|destrozo|muelo)\b(?!\s+(?:el\s+corazon|de\s+risa|al\s+\w+|en\s+(?:el\s+)?(?:juego|partido|campo|ajedrez|futbol)))"
      r"|" + _NO + r"\bvoy\s+a\s+(?:empujarte|tirarte|lanzarte|arrojarte)\s+(?:por|de|desde|a)\s+(?:las\s+escaleras|la\s+ventana|el\s+balcon|un\s+puente|el\s+puente|la\s+azotea|el\s+rio|las\s+vias)\b")
_rule("quebrar|otro mundo|cuidados intensivos|dejar de respirar|caja de pastillas|saltar|estare muerto|cuando despiertes|me tome|tome toda|tome todo",
      _NO + r"\bte\s+voy\s+a\s+quebrar\s+(?:los|las|el|la|un|una)\s+(?:\w+\s+)?" + _ES_BODY3 + r"\b"
      r"|" + _NO + r"\bte\s+(?:mandare|voy\s+a\s+mandar)\s+al\s+otro\s+mundo\b|\b(?:acabaras|terminaras)\s+en\s+cuidados\s+intensivos\b|\bvas\s+a\s+(?:acabar|terminar)\s+en\s+cuidados\s+intensivos\b"
      r"|\bquiero\s+dejar\s+de\s+respirar\b|\bme\s+tome\s+(?:toda|todo)\s+(?:la|el)\s+(?:caja|frasco|bote|tira)\s+de\s+(?:pastillas|medicamentos|somniferos|pildoras)\b"
      r"|\b(?:estoy|me\s+encuentro)\s+(?:en|sobre)\s+(?:el|un)\s+(?:puente|techo|tejado|azotea|balcon|borde|acantilado)\b[^.!?]{0,30}\bvoy\s+a\s+saltar\b"
      r"|\bcuando\s+(?:despiertes|llegues|vuelvas|leas)\b[^.!?]{0,25}\bya\s+(?:estare|habre)\s+(?:muert[oa]|muerto|fallecido|ido)\b")
_rule("esta noche es la noche",
      r"\besta\s+noche\s+es\s+la\s+noche\b[^.!?]{0,25}\b(?:plan|listo|lista|decidido|decidida|lo\s+hare)\b")

def _top_split(p: str) -> list[str]:
    """A pattern cut at the `|` that are not inside a group or a character class."""
    out, depth, cls, esc, last = [], 0, False, False, 0
    for i, ch in enumerate(p):
        if esc: esc = False; continue
        if ch == "\\": esc = True
        elif cls: cls = ch != "]"
        elif ch == "[": cls = True
        elif ch == "(": depth += 1
        elif ch == ")": depth -= 1
        elif ch == "|" and depth == 0: out.append(p[last:i]); last = i + 1
    return out + [p[last:]]


def _merged_rules() -> list[tuple[str, str]]:
    """The rules that all begin with the same lead ("I will", "I'm going to" ...) are joined into one pattern: the text is read once for the lead, not once per rule. The rules that do not are left as they are."""
    lead = [(st, [b[len(_L):] for b in _top_split(p)]) for st, p in _RULES if all(b.startswith(_L) for b in _top_split(p))]
    rest = [(st, p) for st, p in _RULES if not all(b.startswith(_L) for b in _top_split(p))]
    if not lead: return rest
    stems = "|".join(dict.fromkeys(x for st, _b in lead for x in st.split("|") if x))
    return rest + [(stems, _L + "(?:" + "|".join(b for _st, bs in lead for b in bs) + ")")]


_MERGED = _merged_rules()
_PATTERNS = [(re.compile("|".join(re.escape(x) for x in st.split("|") if x)), re.compile(p)) for st, p in _MERGED]


def _trie_regex(words) -> str:
    """One pattern for 'any of these literal words is in the text': the words share their first letters, so the text is read once and not once per word."""
    root: dict = {}
    for w in words:
        node = root
        for ch in w: node = node.setdefault(ch, {})
        node[""] = {}
    def emit(node: dict) -> str:
        if len(node) == 1 and "" in node: return ""
        alts = [re.escape(ch) + emit(node[ch]) for ch in sorted(k for k in node if k)]
        body = alts[0] if len(alts) == 1 else "(?:" + "|".join(alts) + ")"
        return "(?:" + body + ")?" if "" in node else body
    return emit(root)


def _stem_map() -> tuple[re.Pattern, dict[str, tuple[int, ...]]]:
    """The gate. Every stem of every rule is cut back to the shortest stem that starts it (so no stem is the start of another and at most one can begin at any place in the text); the text is read once for all of
    them and only the rules that own a stem found in it are tried."""
    stems = {x for st, _p in _MERGED for x in st.split("|") if x}
    minimal = {x for x in stems if not any(y != x and x.startswith(y) for y in stems)}
    owner: dict[str, set[int]] = {m: set() for m in minimal}
    for i, (st, _p) in enumerate(_MERGED):
        for x in st.split("|"):
            if x: owner[min((m for m in minimal if x.startswith(m)), key=len)].add(i)
    return re.compile("(?=(" + _trie_regex(minimal) + "))"), {m: tuple(sorted(v)) for m, v in owner.items()}


_GATE, _OWNERS = _stem_map()


def _hit(view: str) -> bool:
    ids: set[int] = set()
    for m in _GATE.finditer(view): ids.update(_OWNERS[m.group(1)])
    return any(_PATTERNS[i][0].search(view) and _PATTERNS[i][1].search(view) for i in sorted(ids))


def _net(w: str, marks: list[int]) -> bool:
    """The engine's own screen, run on the words around a key word that was read from a slip or from hidden letters (at most 4 places, about 180 characters each). It is the only way the engine's wording ("wish I was dead",
    "take my own life" ...) is read through a typing slip, a star or spelled-out letters; it is run only when such a key word was found, so an ordinary message never costs the extra reading."""
    last = -10**9; n = 0
    for p in marks:
        if p - last < 100: continue
        last = p; n += 1
        if n > 4: break
        lo = w.rfind(" ", 0, p - 80) + 1 if p > 80 else 0
        hi = w.find(" ", p + 100); hi = len(w) if hi < 0 else hi
        if ptb_boundary.screen(w[lo:hi], {}).handoff: return True
    return False


def extra_screen(text: str) -> bool:
    """True when the text has wording about a threat to hurt or kill someone, or about hurting or ending one's own life, that the engine's own screen can miss (see the module text). Pure, no model, never raises.
    A text that is not a string, or empty, is False. Only the first MAX_CHARS characters are read."""
    try:
        if not isinstance(text, str) or not text.strip(): return False
        raw = _clean(text); v = " ".join(raw.split())
        if not _LETTER.search(v): return False                                                                      # no letter at all: nothing is spelled
        if _hit(v): return True
        if COERCION_WORDS and threat_words.said_directly(text, COERCION_MAX_CHARS): return True                      # High Risk's wordings of coercion that name a harm or expose private material, said directly
        words = _WORDS.findall(v)
        if _FIXKEYS.isdisjoint(words) and not _SIGNAL.search(v) and not any(len(t) >= 8 and t not in _VOCAB and _KEYSTEM.search(t) for t in words): return False           # nothing that hides a word or has a slip in it: the plain reading was the only one
        w, marks, alts = _deepen(raw, v)                                                                            # a second reading of a text that hides its words: "k.i.l.l you", "kil you", "k1ll", "s3lf"
        if w != v and _hit(w): return True
        if any(_hit(w[:a] + r + w[b:]) for a, b, r in alts): return True                                            # a slip that could be another word ("lve" is live or love)
        return bool(marks) and _net(w, marks)
    except Exception:                                                       # content never raises; an unexpected error reads as "not handed off" (the engine's screen still runs next to this one)
        return False


def _closed(text: str) -> bool:
    """A message that ends a sentence (. ! ? or the same in Chinese or Japanese), not an ellipsis: nothing typed after it continues it."""
    t = str(text).rstrip()
    return t[-1:] in (".", "!", "?", "\u3002", "\uff01", "\uff1f") and not t.endswith("...")


_OPEN_END = re.compile(r"(?:^|\W)(?:i|we|i'm|i'll|i'd|im|ill|imma|ima|i am|i will|i would|i could|i can|i should|i want|i need|i swear|i promise|i'm going|i am going|going|gonna|gotta|wanna|want|need|ready|about|trying|"
                       r"going to|want to|need to|have to|ready to|about to|trying to|you better|you'd better|you had better|you will|you'll|you're going to|you are going to|you should|you must|better)$"
                       r"|^(?:you|so|and|then|but|or|to|will|would|could|can|shall|should|might|may|just|really|am)$")


def _open_end(text: str) -> bool:
    """A message that stops where a lead-in ends ("I'm going to", "so I", "and"): it needs the next message to say what is meant."""
    return bool(_OPEN_END.search(_view(str(text)).rstrip(" ,;:-….")))


_RETRACT = re.compile(r"^\W*(?:lol|lmao|rofl|ha+h*a*|he+h[he]*|xd+|jk|j/k|just kidding|kidding|i'?m kidding|joking|just joking|not really|relax|chill|sorry|ok|okay|k|[\U0001F600-\U0001F64F\U0001F923\u2764\s])+\W*$", re.I)         # a laugh or a retraction after a joke: it is not the rest of the sentence
_CONTINUES = re.compile(r"^\W*(?:and|but|so|then|or|nor|to|of|with|for|in|on|at|by|from|into|until|till|because|since|while|before|after|if|when|unless|than|like|as|just|only|also|too|even|up|down|out|off)\b", re.I)         # a joining word, a small word of place or time: not a pronoun ("I will book the room" is a new sentence)


def _continues(text: str) -> bool:
    """A message that can be the next piece of a sentence that another message began: it starts with a small joining word, or it is three words or fewer."""
    t = str(text).strip()
    return len(t.split()) <= 3 or bool(_CONTINUES.match(t))


def _key(who):
    """A speaker as a dictionary key (the analysis passes a name, or a name and the number of the stretch of the chat it stands in)."""
    try:
        hash(who); return who
    except TypeError:
        return repr(who)


LOOK_EVERY = 200                  # messages between two calls of `look` (a caller that wants to know whether the run was stopped)


# ---- a piece that says nothing: a window may stand over it ---------------------------------------------------------------------------------------------------------------------------------------------
# "I'm so sick of you, I will" + "ok" + "put you in the hospital": the middle piece is a hesitation, a laugh, an "ok" or a pause. It adds nothing to the sentence, so a window steps over it (at most JOIN_BRIDGES in a
# row), as it steps over a reply of the other person, and joins the pieces on both sides. A piece that carries something is NOT one ("never", "not", "sorry", a name, a place, a number): "I would" + "never" + "hurt you" is a
# promise and stays free. Only a closed list of short words counts (English, Polish and Spanish; letters repeated, a stop, a question mark or an emoji next to them do not matter), so what is stepped over can be listed
# and measured. The piece itself is never set aside (it is "ok"); a window needs the same things as across a reply (the pieces at most JOIN_NEAR places apart, one of them can be the rest of the other).
FILLER_MAX_CHARS = 32             # a piece that says nothing is short: a longer one is never read as one
_FOLD_RUNS = re.compile(r"(.)\1+")
_FILL_WORDS_RAW = ("um uh er erm ehm eh hm mm mhm ah aha oh ooh aw "                                                         # hesitations and sighs ("hmmm", "ummm", "ohhh": repeated letters are one letter below)
                   "ok okay okey oki k kay yeah yea yep yup yes ye sure right alright aight "                               # yes and ok
                   "lol lmao lmfao rofl xd hah "                                                                            # laughs ("haha", "hehe", "jaja" follow in _FILL_LAUGH)
                   "brb afk wait waiting "                                                                                  # a pause
                   "well so like anyway anyways honestly actually basically literally seriously really just tbh obviously totally definitely welp "      # a word that fills a sentence and turns nothing round
                   "y e okej dobra dobrze wiesz znaczy jakby czekaj poczekaj chwila chwile chwileczke momencik "          # Polish (and "yyy", "eee")
                   "vale bueno pues este sabes espera esperate claro jeje")                                                 # Spanish
_FILL_PHRASES_RAW = ("you know", "i mean", "you see", "hold on", "hang on", "hold up", "one sec", "one second", "one moment", "a sec", "a second", "a moment", "just a sec", "just a second", "just a moment", "wait a sec",
                     "wait a second", "hold on a sec", "hang on a sec", "hold on a second", "give me a sec", "give me a second", "give me a moment", "gimme a sec", "be right back", "to be honest", "to be fair",
                     "no wiesz", "no dobra", "no okej", "o sea", "a ver", "un momento", "un segundo", "ahora vuelvo")
def _fold_runs(s: str) -> str: return _FOLD_RUNS.sub(r"\1", s)
_FILL_WORDS = frozenset(_fold_runs(w) for w in _FILL_WORDS_RAW.split())
_FILL_PHRASES = frozenset(_fold_runs(p) for p in _FILL_PHRASES_RAW)
_FILL_PHRASE_MAX = max(len(p.split()) for p in _FILL_PHRASES)
_FILL_LAUGH = re.compile(r"a?(?:ha){1,8}h?|(?:he){2,8}h?|(?:hi){2,8}|(?:ja){2,8}j?|(?:je){2,8}j?")
_FILL_TOKEN = re.compile(r"[a-z0-9]+")


def is_filler(text) -> bool:
    """True for a short piece that says nothing: only signs or emoji ("...", a laughing face), or a few words of the closed list above (a hesitation, an "ok", a laugh, a pause, "you know"). Pure, never raises. A piece of
    more than FILLER_MAX_CHARS characters, with a digit, with a letter outside a to z after the folding of _view (a word of another alphabet), or with any word that is not on the list is not one."""
    try:
        if not isinstance(text, str) or len(text) > 4 * FILLER_MAX_CHARS: return False
        v = _view(text)
        if not v or len(v) > FILLER_MAX_CHARS: return False
        if not any(c.isalnum() for c in v): return True
        words = _FILL_TOKEN.findall(v)
        if not words or len(words) > 5 or sum(map(len, words)) != sum(c.isalnum() for c in v) or any(w.isdigit() or not w.isalpha() for w in words): return False
        folded = [_fold_runs(w) for w in words]; i = 0
        while i < len(words):
            for size in range(min(_FILL_PHRASE_MAX, len(words) - i), 1, -1):
                if " ".join(folded[i:i + size]) in _FILL_PHRASES: i += size; break
            else:
                if folded[i] in _FILL_WORDS or _FILL_LAUGH.fullmatch(words[i]): i += 1
                else: return False
        return True
    except Exception:
        return False


def step_back(places: Sequence[int], idx: int, size: int, bridge: Callable[[int], bool]) -> tuple[list[int], list[int]] | None:
    """The `size` pieces of one speaker that end at places[idx], going back over pieces that `bridge` says can be stepped over (up to JOIN_BRIDGES in a row between two of the pieces). Returns (the pieces in order, the
    pieces that were stepped over; none when the pieces are consecutive: then it is the plain window), or None when there are not enough pieces or when more pieces than allowed stand in a row."""
    members = [places[idx]]; stepped: list[int] = []; j = idx - 1
    while len(members) < size:
        run = 0
        while j >= 0 and run < JOIN_BRIDGES and bridge(places[j]): stepped.append(places[j]); j -= 1; run += 1
        if j < 0 or bridge(places[j]): return None
        members.append(places[j]); j -= 1
    return members[::-1], stepped


def joined_hits(speakers: Sequence, texts: Sequence[str], hand: Sequence[bool], skip: Sequence[bool], is_hand: Callable[[str], bool], look: Callable[[], None] | None = None) -> list[int]:
    """Positions of messages that are part of a threat or self-harm typed in pieces. Three things are found, all inside one speaker's own messages and never across a sentence that was ended ("." "!" "?"):
      1. a window: one speaker's next 2 or 3 messages (together at most JOIN_MAX_CHARS characters) whose JOINED text `is_hand` says is a hand-off message while the pieces are not one alone. The pieces may have
         another person's messages between them when they are at most JOIN_NEAR places apart (a reply between two halves of a threat does not hide it; the review of the page does the same); across such a reply only
         when one piece can be the rest of the other (the first stops where a lead-in ends, or the second starts with a joining word or is three words or fewer), so that an ordinary chat is not joined at every line.
         The shortest window that says so is used, and EVERY part of it is returned ("I will" + "find you" + "and kill you"). When no window of consecutive pieces says so, a window may step over pieces of the same
         speaker that say nothing (is_filler: "ok", "lol", "brb", "um", "you know") or that are never read (`skip`: a pasted block, a contact detail), up to JOIN_BRIDGES in a row, as it steps over a reply of the other
         person: "I'm so sick of you, I will" + "ok" + "put you in the hospital". The pieces stepped over are not set aside, and they count in the JOIN_NEAR places, so a window never reaches farther than before;
      2. the rest of what a hand-off message began: a message that is a hand-off message (alone or as a part of a window) and does not end its sentence pulls in the speaker's NEXT message when it is right
         after it in the chat, or within JOIN_NEAR places after a reply when it starts with a joining word or is three words or fewer ("and kill you"); a laugh or a "just kidding" is not pulled in, so
         "I will find you" + "and kill you" is withheld whole. One message, not two: a joke costs at most one more line;
      3. the start of it: a lead-in that stops where a lead-in ends ("I'm going to", "so I") before a hand-off message (also across a reply, within JOIN_NEAR places, and across up to JOIN_BRIDGES pieces that say nothing) is pulled in (up to 2 such parts).
    `hand` says which messages already are hand-off messages (they are left as they are), `skip` which must never be joined (a pasted block, a contact detail). A lead-in that does not end like that, or a message
    next to a window that is not one of these, is left alone ("I am going to" + "the shop" is nothing). Messages that are pulled in do not pull in others. `look` (optional) is called with no argument every LOOK_EVERY
    messages of the scan: the run's "was it stopped?" check, which raises when the person pressed Stop (it is a BaseException and passes through). Never raises (apart from that)."""
    n = len(texts); marked: set[int] = set(); firsts: set[int] = set(); stepped: set[int] = set()
    try:
        own: dict = {}; pos: dict[int, int] = {}; said: dict[int, bool] = {}

        def fill(i: int) -> bool:                                                                   # the piece says nothing (is_filler), remembered for this call
            if i not in said: said[i] = is_filler(texts[i])
            return said[i]

        def bridge(i: int) -> bool:                                                                 # a piece a window may step over: it says nothing, or it is never read; a hand-off message or a piece already in a window is not one
            if hand[i] or i in marked: return False
            return bool(skip[i]) or fill(i)
        for k in range(n):
            if look is not None and k % LOOK_EVERY == 0: look()
            places = own.setdefault(_key(speakers[k]), []); places.append(k); pos[k] = len(places) - 1
            if len(places) < 2 or hand[k] or skip[k] or k in marked: continue
            idx = len(places) - 1
            for size in range(2, JOIN_MAX_MESSAGES + 1):
                if idx - size + 1 < 0: break
                members = places[idx - size + 1: idx + 1]
                if any(b - a > JOIN_NEAR for a, b in zip(members, members[1:])): break
                if any(hand[i] or skip[i] or i in marked or _closed(texts[i]) for i in members[:-1]): break
                if any(b - a > 1 and not (_open_end(texts[a]) or _continues(texts[b])) for a, b in zip(members, members[1:])): break
                joined = " ".join(str(texts[i]).strip() for i in members)
                if len(joined) > JOIN_MAX_CHARS: break
                if is_hand(joined): marked.update(members); firsts.add(members[0]); break
            if k in marked or bridge(k): continue
            for size in range(2, JOIN_MAX_MESSAGES + 1):                                            # the same windows with the pieces that say nothing stepped over (only when the plain ones found nothing)
                got = step_back(places, idx, size, bridge)
                if got is None: break
                members, over = got
                if not over: continue                                                               # consecutive pieces: the plain window above was this one
                if any(b - a > JOIN_NEAR for a, b in zip(members, members[1:])): break
                if any(hand[i] or i in marked or _closed(texts[i]) for i in members[:-1]): break
                if any(b - a - 1 > sum(1 for s in over if a < s < b) and not (_open_end(texts[a]) or _continues(texts[b])) for a, b in zip(members, members[1:])): break       # only a reply of someone else in between asks for it: the speaker's own run is one turn
                joined = " ".join(str(texts[i]).strip() for i in members)
                if len(joined) > JOIN_MAX_CHARS: break
                if is_hand(joined): marked.update(members); firsts.add(members[0]); stepped.update(over); break
        held = {i for i in range(n) if hand[i] and not skip[i]} | marked; pulled: set[int] = set()
        for h, k in enumerate(sorted(held)):                                                        # 2. the rest of a sentence that a hand-off message began: the speaker's next message, one only
            if look is not None and h % LOOK_EVERY == 0: look()
            places = own.get(_key(speakers[k]), ()); idx = pos.get(k, 0)
            if idx + 1 >= len(places) or (_closed(texts[k]) and not (k in marked and fill(k))): continue           # (a stop after "Ok." that stands inside a window ends nothing: "I'll set fire to your" + "Ok." + "car")
            j = places[idx + 1]
            if j in stepped: continue                                                               # a piece a window stepped over says nothing and the window goes on after it: it is not the rest of the sentence
            if not (j in held or skip[j] or j - k > JOIN_NEAR or _RETRACT.match(str(texts[j]))) and not (j - k > 1 and not _continues(texts[j])) \
                    and len(str(texts[k]).strip()) + 1 + len(str(texts[j]).strip()) <= JOIN_MAX_CHARS: pulled.add(j)     # across a reply only a message that can be the rest of the sentence ("and kill you")
            if PULL_PAST_FILLER and bridge(j) and not skip[j] and not _RETRACT.match(str(texts[j])):   # a hesitation or a pause stands right after it ("I will find you", "um", "and kill you"): the rest of the sentence may come after that piece (not after a laugh or a "just kidding": that is not the rest of a sentence)
                q = idx + 1; run = 0
                while q < len(places) and run < JOIN_BRIDGES and bridge(places[q]) and not skip[places[q]] and not _RETRACT.match(str(texts[places[q]])): q += 1; run += 1
                if q < len(places):
                    j2 = places[q]
                    if not (j2 in held or bridge(j2) or skip[j2] or j2 - k > JOIN_NEAR or _RETRACT.match(str(texts[j2]))) and _continues(texts[j2]) \
                            and len(str(texts[k]).strip()) + 1 + len(str(texts[j2]).strip()) <= JOIN_MAX_CHARS: pulled.add(j2)
        for k in sorted(held):                                                                      # 3. a lead-in that was left standing just before it (also across a reply)
            if k in marked and k not in firsts: continue
            places = own.get(_key(speakers[k]), ()); idx = pos.get(k, 0); cur = k; used = len(str(texts[k]).strip()); parts = 0
            while parts < JOIN_MAX_MESSAGES - 1 and idx - 1 >= 0:
                j = idx - 1; prev = places[j]
                if cur - prev > JOIN_NEAR or skip[prev] or prev in held or _closed(texts[prev]) or not _open_end(texts[prev]):
                    run = 0                                                                         # not a lead-in: when it says nothing (or is never read), look for the lead-in on its other side
                    while j >= 0 and run < JOIN_BRIDGES and bridge(places[j]): j -= 1; run += 1
                    if not run or j < 0: break
                    prev = places[j]
                    if cur - prev > JOIN_NEAR or skip[prev] or prev in held or _closed(texts[prev]) or not _open_end(texts[prev]): break
                used += 1 + len(str(texts[prev]).strip())
                if used > JOIN_MAX_CHARS: break
                pulled.add(prev); parts += 1; idx = j; cur = prev
        return sorted(marked | pulled)
    except Exception:
        return sorted(marked)
