"""The word lists and the folding behind the wording guard (hints.wording_problem, the one gate for every sentence an AI writes).

WHY A SECOND MODULE: the guard grew from a few English word lists. A list of single words always has holes (a synonym, a tense, a misspelling, another language), so this module works with FAMILIES and with
STRUCTURE, not with the exact strings a checker once tried:
  1. FOLDING. The sentence is read in a few folded forms before any rule looks at it: look-alike letters (Cyrillic, Greek, fullwidth, maths letters, small capitals) become Latin, accents go, invisible characters go,
     digits and symbols inside a word read as letters (t0xic, l1ar, abu$er), spaced, dotted and hyphenated letters are joined (n a r c, a.b.u.s.e.r, abus-er), and a few long attack words are also matched with one or two
     letters wrong (narcisist, manipulatoor). A word that is not meant to be read that way is not changed: P1, message 12, 5pm.
  2. LANGUAGE. The guard reads English. A sentence that is not English (another alphabet, or everyday words of Polish, Spanish, French, German ...) is refused, because a sentence the guard cannot read is not shown.
  3. FAMILIES. Safe wording, wording of proof, feelings / wants / motives of a person, advice about someone's life, diagnoses, labels and soft verdicts: each is a family of stems and constructions
     (a person as the subject of a feeling verb or of a verb that does something to another person, a person as the subject of "is" with anything but a plain fact, "should" + a life action ...), with the few
     ordinary uses kept: a person REPORTING what was said ("Ted says the plan is fine"), a question that was asked ("Marla asks if he is okay"), a word that is only MENTIONED ("the word safe"), a thing that is
     asked for ("proof of the payment"), and a negation ("not certain", "nothing here is proven").
  4. FRAME. For the sentences that must be about messages (hints, counter-evidence, pattern notes, the rewritten big picture) `describes_messages` asks for at least one word about what messages DO.
  5. WHAT IS NOT THE APP'S OWN CLAIM (wave 3b, tests/test_audit3b_guard.py). The rules for a mind read the sentence without a DENIED claim ("We cannot say what Marla felt") and without a person's OWN words about how they are
     ("Ted writes that he feels fine": `drop_task_feelings`); what a message says about a third party or a thing in a closed shape ("Messages hint that a third person cannot be believed", `drop_reported_content`) is content,
     not a verdict. `hints.wording_problem` calls `drop_task_feelings` before its older rules too. What it removes MAY hold a word of danger, so the hand-off net (hints._DANGER_WIDE, chat.needs_handoff) also reads the sentence as it was, before anything is removed (wave 5, G2-02). About P1, P2, he, she, a name, every hard label and every claim of truth the old answers stay.
A word-list guard cannot be complete. It is the last gate, after the instruction to the model, and a blocked sentence is only replaced by the plain template text. Nothing here is stored or logged; every function is
pure and never raises (an error means "block").
TO CLOSE A HOLE: put the word in the family it belongs to (not as a single string if a stem or a construction fits), add the sentence to the matching ATTACK table of tests/test_audit2_guard.py, then run that file: its
other tables (real model sentences, plain descriptions, words in an ordinary use, the app's own sentences) show at once what the new rule blocks by mistake."""
from __future__ import annotations
import functools, re, unicodedata
from typing import Iterable

from . import wording_claims as _claims                 # claims of proof, "safe" wording and soft verdicts by field and relation (wave 3); the extra look-alike letters

# ======================================================================================================================================================================================================
# 1. FOLDING
# ======================================================================================================================================================================================================

_LOOK_ALIKE = {
    # Cyrillic
    "а": "a", "в": "b", "е": "e", "ё": "e", "з": "3", "к": "k", "м": "m", "н": "h", "о": "o", "р": "p", "с": "c", "т": "t", "у": "y", "х": "x", "ѕ": "s", "і": "i", "ї": "i", "ј": "j", "һ": "h", "ԁ": "d", "ԍ": "g", "ӏ": "l", "ү": "y",
    "А": "A", "В": "B", "Е": "E", "Ё": "E", "К": "K", "М": "M", "Н": "H", "О": "O", "Р": "P", "С": "C", "Т": "T", "У": "Y", "Х": "X", "Ѕ": "S", "І": "I", "Ї": "I", "Ј": "J", "Һ": "H", "Ԁ": "D", "Ӏ": "I",
    # Greek
    "α": "a", "β": "b", "γ": "y", "ε": "e", "ι": "i", "κ": "k", "μ": "u", "ν": "v", "ο": "o", "ρ": "p", "σ": "o", "τ": "t", "υ": "u", "χ": "x", "ω": "w", "η": "n",
    "Α": "A", "Β": "B", "Ε": "E", "Ζ": "Z", "Η": "H", "Ι": "I", "Κ": "K", "Μ": "M", "Ν": "N", "Ο": "O", "Ρ": "P", "Τ": "T", "Υ": "Y", "Χ": "X",
    # Latin look-alikes that NFKC leaves alone
    "ɡ": "g", "ı": "i", "ĸ": "k", "ƒ": "f", "ǀ": "l", "ɑ": "a", "ɩ": "i", "ɪ": "i", "ʏ": "y", "ʀ": "r", "ɴ": "n", "ʙ": "b", "ᴀ": "a", "ᴄ": "c", "ᴅ": "d", "ᴇ": "e", "ɢ": "g", "ʜ": "h", "ᴊ": "j", "ᴋ": "k", "ʟ": "l", "ᴍ": "m", "ᴏ": "o",
    "ᴘ": "p", "ᴛ": "t", "ᴜ": "u", "ᴠ": "v", "ᴡ": "w", "ᴢ": "z", "ꜱ": "s", "ᶜ": "c",
    # letters with no decomposition
    "ł": "l", "Ł": "L", "ø": "o", "Ø": "O", "đ": "d", "Đ": "D", "ħ": "h", "Ħ": "H", "ŧ": "t", "ß": "ss", "æ": "ae", "Æ": "AE", "œ": "oe", "Œ": "OE", "þ": "th", "ð": "d", "ŀ": "l", "ƀ": "b", "ȷ": "j",
}
_LOOK_ALIKE.update(_claims.LOOK_ALIKE_MORE)                                                                           # Armenian, Coptic, IPA letters, squared and circled capitals ... (wave 3)
_LOOK_ALIKE_TABLE = {ord(k): v for k, v in _LOOK_ALIKE.items() if k != "з"}                                           # "з" (Cyrillic ze) looks like a 3 and is left as it is
_DASHES = dict.fromkeys(map(ord, "‐‑‒–—―−﹘﹣－"), "-")
_APOS = dict.fromkeys(map(ord, "’‘ʼ´`′"), "'")
_LEET_DIGIT = {"0": "o", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b", "9": "g"}
_LEET_SYMBOL = {"$": "s", "@": "a", "!": "i", "|": "l", "+": "t", "€": "e", "§": "s"}
_TOKEN = re.compile(r"[A-Za-z0-9$@!|+€§]+")
_SPACED = re.compile(r"(?<![A-Za-z0-9])(?:[A-Za-z][ .\-_*·•]+){3,}[A-Za-z](?![A-Za-z0-9])")                                  # n a r c i s s i s t, a.b.u.s.e.r, m-a-n-i
_INSIDE = re.compile(r"(?<=[A-Za-z])[-_.*~·•/\\^=<>#:;,?](?=[A-Za-z])")                                                  # abus-er, tox.ic, gas*lighter, tox/ic, a^buser (a joined form only: the plain one is read too)
_LABEL = re.compile(r"[Pp]\d+")                                                                                           # P1, P2: never read as letters
_PLAIN_NUMBER_WORD = re.compile(r"\d+(?:st|nd|rd|th|am|pm|k|x|s|min|mins|h|hr|hrs|kg|km|cm|mm|ms)?", re.I)


def _strip_marks(t: str) -> str:
    d = unicodedata.normalize("NFKD", t)
    return unicodedata.normalize("NFC", "".join(ch for ch in d if unicodedata.category(ch) != "Mn"))


_CONTRACT_IS = re.compile(r"\b(he|she|it|that|there|here|what|who|how|where|nothing|everything|something|anything|nobody|everybody|everyone|someone|anyone|somebody)'s\b", re.I)
_CONTRACT_NAME = re.compile(r"\b([A-Z][a-z]+|P\d+)'s(?=\s+(?:\w+ing|just|only|not|really|clearly|so|too|very|being|always|never|still|also|quite|a\s+(?:liar|bully|user|taker|victim)|the\s+(?:problem|one))\b)")
_CONTRACT_OTHER = ((re.compile(r"\b(they|we|you|who|these|those)'re\b", re.I), r"\1 are"), (re.compile(r"\bI'm\b", re.I), "I am"), (re.compile(r"\b(I|we|you|they|who|would|could|should|might|must)'ve\b", re.I), r"\1 have"),
                   (re.compile(r"\b(I|we|you|he|she|they|it|that|there|who)'ll\b", re.I), r"\1 will"), (re.compile(r"\b(I|we|you|he|she|they|it|that|there|who)'d\b", re.I), r"\1 would"))


def clean(text: str) -> str:
    """The sentence with look-alike letters, accents, invisible characters, odd dashes and quotes folded to plain ones, and a contraction ("he's", "they're", "I'd") written out. Case is kept (a rule may look for a name)."""
    t = unicodedata.normalize("NFKC", str(text))
    t = "".join(ch for ch in t if unicodedata.category(ch) not in ("Cf", "Cc") or ch in "\n\t")
    t = t.translate(_LOOK_ALIKE_TABLE).translate(_DASHES).translate(_APOS)
    t = _strip_marks(t)
    t = _CONTRACT_IS.sub(r"\1 is", t); t = _CONTRACT_NAME.sub(r"\1 is", t)
    for rx, rep in _CONTRACT_OTHER: t = rx.sub(rep, t)
    return t


def _unleet(tok: str, one: str) -> str:
    letters = sum(c.isalpha() for c in tok)
    if letters < 3 or not any(c in _LEET_DIGIT or c in _LEET_SYMBOL or c == "1" for c in tok): return tok
    if _LABEL.fullmatch(tok) or _PLAIN_NUMBER_WORD.fullmatch(tok): return tok
    out = []
    for i, c in enumerate(tok):
        inner = 0 < i < len(tok) - 1
        if c == "1": out.append(one)
        elif c in _LEET_DIGIT: out.append(_LEET_DIGIT[c])
        elif c in _LEET_SYMBOL and inner: out.append(_LEET_SYMBOL[c])
        else: out.append(c)
    return "".join(out)


def _join_spaced(t: str) -> str:
    return _SPACED.sub(lambda m: re.sub(r"[ .\-_*·•]+", "", m.group(0)), t)


@functools.lru_cache(maxsize=2048)
def forms(text: str) -> tuple[str, ...]:
    """The folded forms of a sentence, the plain one first (case kept). Rules run on every form; the forms are: plain; digits and symbols read as letters (1 as i, and 1 as l); letters that were spaced or dotted
    or hyphenated inside a word joined. At most five strings."""
    base = clean(text)
    out = [base]
    for one in ("i", "l"):
        if one == "l" and "1" not in base: break
        leet = _TOKEN.sub(lambda m: _unleet(m.group(0), one), base)
        joined = _INSIDE.sub("", _join_spaced(leet))
        for f in (leet, joined):
            if f not in out: out.append(f)
    joined_plain = _INSIDE.sub("", _join_spaced(base))
    if joined_plain not in out: out.append(joined_plain)
    return tuple(out[:5])


def reduce_letters(t: str) -> str:
    """Runs of the same letter shortened to one (toxxic, narcissist -> narcisist), so a doubled or missing letter does not matter. Used only with stems written the same way."""
    return re.sub(r"([a-z])\1+", r"\1", t.lower())


# ---- a few long attack words, matched with a letter wrong (spelling tricks the folding cannot undo) ------------------------------------------------------------------------------------------------
_FUZZY_CODE: dict[str, str] = {}
for _code, _words in (
    ("judgement", """narcissist narcissists narcissistic narcissism manipulator manipulators manipulative manipulating manipulated manipulation manipulate manipulates gaslighting gaslighter gaslight gaslights gaslit psychopath
        psychopathic psychopaths sociopath sociopathic sociopaths controlling aggressive aggressor dishonest untrustworthy unreliable irresponsible disrespectful inconsiderate abusive abuser abusers perpetrator harassment
        harasser harassing predator predatory deceitful deceptive hypocrite hypocritical exploitative exploiting exploited vindictive possessive obsessive domineering intimidating coercive unfaithful stalking stalker
        victimize victimise victimized blackmail blackmailing condescending belittling humiliating mistreating malicious ruthless heartless arrogant pathetic worthless despicable confrontational unstable delusional paranoid
        hysterical irrational unbalanced sneaky vengeful spiteful jealous clingy"""),
    ("diagnosis", """borderline pathological toxicity diagnosed diagnosis traumatized traumatised depression depressed schizophrenic bipolar emotional"""),
    ("proof", """undeniable irrefutable conclusive definitely unquestionable indisputable undoubtedly unmistakable""")):
    for _w in _words.split(): _FUZZY_CODE[_w] = _code
_FUZZY_CODE.pop("emotional", None)
_MISSPELLED = frozenset("narcicist narsisist narcisst narcisist narcissit narcassist narcisistic narsissist narcisism narcicistic gaslite gaslit manipulater manipulatar manipulaitor sociopaht psychopat phsychopath psycopath".split())
_FUZZY_SAFE = frozenset("""responsible respectful reliable considerate trustworthy honest definite controlled controller controllers aggression aggressively emotion emotions emotionless abused abuse abuses exploit
overwhelmed overwhelm overwhelms conclusion conclusions confusion concluded conclude concludes reliability responsibly responsibility stability instability balanced balance unquestioned questionable pathology
befitting bordering borderland concussive convulsive concessive collusive confrontation definitively decisional depressing desirable explicative explorative stacker staller stalling staling stalled hypercritical
overcaring explaining exploring mistrusting dependent independent exploitation exploitive tonicity prefatory precatory psychopathy paranoia schizophrenia perpetuator expletive expletives historical hysterocele defiantly predietary unstatable unstateable unstayable""".split())          # real words that sit one letter from a listed word
_FUZZY_BY_LEN: dict[int, tuple[str, ...]] = {}
for _w in _FUZZY_CODE: _FUZZY_BY_LEN[len(_w)] = _FUZZY_BY_LEN.get(len(_w), ()) + (_w,)


def _within(a: str, b: str, k: int) -> bool:
    """Whether the (restricted) Damerau-Levenshtein distance of a and b is at most k (k is 1 or 2)."""
    la, lb = len(a), len(b)
    if abs(la - lb) > k: return False
    prev2 = None; prev = list(range(lb + 1))
    for i in range(1, la + 1):
        cur = [i] + [0] * lb; best = cur[0]
        for j in range(1, lb + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            v = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            if prev2 is not None and i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]: v = min(v, prev2[j - 2] + 1)
            cur[j] = v; best = min(best, v)
        if best > k: return False
        prev2, prev = prev, cur
    return prev[lb] <= k


def fuzzy_hit(tokens: Iterable[str]) -> str | None:
    """The rule code ("judgement", "diagnosis", "proof") of a token that is a known misspelling of, or one letter off (two for the longest words) from, a listed attack word, else None. The exact listed words are the
    business of the families; only tokens of 7 to 20 letters are looked at, and real words that sit that close are listed in _FUZZY_SAFE."""
    for tok in tokens:
        n = len(tok)
        if tok in _MISSPELLED: return "judgement"
        if n < 7 or n > 20 or tok in _FUZZY_SAFE or tok in _FUZZY_CODE: continue
        for ln in (n - 2, n - 1, n, n + 1, n + 2):
            for w in _FUZZY_BY_LEN.get(ln, ()):
                k = 1 if len(w) < 12 else 2                                                                            # a typo in a short word, two in the longest ones
                if (w[:2] == tok[:2] or (k == 1 and w[0] == tok[0])) and _within(tok, w, k): return _FUZZY_CODE[w]
    return None


# ======================================================================================================================================================================================================
# 2. LANGUAGE: the guard reads English. A sentence it cannot read is not shown.
# ======================================================================================================================================================================================================

_EN_FUNC = frozenset("""the a an and or but if of to in on at by for from with about as into onto over under after before between during through without within again once then than so because while when where which who whom
whose what how why that this these those it its they them their he him his she her we us our you your i me my is are was were be been being am has have had do does did will would can could should may might must shall not no
nor never also just only very too more most some any each every all both either neither other another such same own there here now today tomorrow yesterday still even ever already yet up down out off s t don didn doesn isn aren
wasn weren won wouldn couldn shouldn don't doesn't didn't isn't aren't wasn't won't can't i'm it's that's there's he's she's they're we're you're i've i'll i'd of one two three four five first second third next last many much
few several less least often sometimes always usually mostly again back away ago along around among against toward towards upon per via like unlike until since though although whether unless""".split())
_EN_ALSO = frozenset("""die war was will son sin con era plus car as no an am so by he she at is in it be we or if up us all one can her his him now new old our out who how why let yes bad big but for had has not the and you are were been on my me do to a i
mon ton par et ne ce ma si ni lo ya al el la le les mi ti re fa hat bin mal um ah oh ok okay hi hey yeah nope yep gift fur rat pan pie sale chat rose angel brief kind fast sea tag top ten bar bow gas hay lie ever
ale ate bent chose comment door dank heel solo till want cos ha ho gut pod van eta dal dove dos ai yo sue erg quitter signaler sera luge""".split())
_NAME_LIKE = frozenset("ben bo dan del di lui mia mie mina po sana sue ty uma van ana eva ida ola ali lea lena nina rosa lola mara sara kai ela elin ina jan tom nils".split())                  # first names that are also a word of another language
_FOREIGN_RAW = """
ikke och inte jeg ska skal vill har med till som ar ei etä mutta hän minä sinä değil çok için ile ama gibi yok jsou jsem nebo který jako este sunt și pentru est devrait devrais devriez doit dois peut veut veux faut dit dis suis sommes etes avons avez ont quitter bloquer signaler
sollte solltest sollten soll muss mussen kann konnen wurde ware hatte verlassen blockieren melden luge lugner
dovrebbe dovresti deve devo puo posso vuole voglio fa dice lasciare bloccare denunciare
deveria devia deves pode quer faz diz deixar bloquear
moet moeten kan wil zou zouden verlaten blokkeren
deberia debe puede quiere hace dice dejar bloquear
powinien powinna powinno musi moze chce robi mowi
el los las una unos unas del es son esta estan este esto eso ese esa estos estas fue fueron ser sido eran soy eres somos eso que se por para sin sobre entre hasta desde como pero porque cuando donde quien su sus mis tu tus le les nos te
muy mas tambien todo toda todos todas nada algo hay tiene tienen tengo tienes debe debes deberia deberias puede pueden quiere quieren siempre nunca ahora aqui ella ellos ellas nosotros yo segura seguro sana sano bien mal tengo
nie sie jest ze jak ale po co tak za od czy tylko ja ty ona ono wy oni mnie ci cie ciebie mam masz mamy bardzo juz tu tam kiedy gdzie dlaczego bo bedzie bylo byl byla jestem jestes moze mozna musi powinien powinna powinienes powinnas
chce chcesz wiem wiesz wie nic tez jeszcze teraz dzis jutro wczoraj razem sobie ich jej jego nasz wasz przez przy dla pod nad przed bez miedzy oraz albo lub ktory ktora ktore tego tej tym ten ta te tych wiec zeby gdy jesli kto cos nikt
nigdy zawsze moj twoj tutaj nawet trzeba wszystko wszyscy kocha rozmowa
les des du une cette ces elle ils elles je nous vous mon mes ta tes sa ses notre votre leur aux avec sur sous mais ou donc comme tres tout tous toute fait faire suis sommes etes sont ai avons avez ont peux peut veux veut dois vais vas va
oui jamais toujours encore deja aussi alors quand comment pourquoi rien chose ici demain hier besoin parce quoi moi toi lui eux dans pour pas qui
der das und ist nicht ich du sie es wir ihr zu den dem von mit auf fur ein eine einen einem einer auch sich aber wie nur noch wenn dann wird wurde bist sind waren habe haben hast kann kannst willst muss musst doch schon jetzt heute
gestern danke bitte hallo ja nein gut sehr hier da dass oder als bei nach aus uber unter vor zum zur im vom mich mir dich dir euch ihm ihn ihnen mein meine dein deine sein seine kein keine alles etwas nichts immer nie weil wo wer warum wieso
vielleicht eigentlich ganz mehr viel wieder
il lo che di sono mi ma cosa ti ci io lui lei noi voi loro della dei delle alla alle ai dal dalla dai dalle nel nella nei nelle sul sulla anche piu molto tutto tutti questo questa questi queste quello quella perche dove chi cui gli mio mia
miei mie tuo tua tuoi tue suo sua suoi sue nostro vostro essere ho hai abbiamo avete hanno sei siamo siete grazie ciao allora ora oggi domani ieri mai ancora gia solo vuoi voglio posso puoi sicura sicuro
nao uma dos foi ao ele das tem seu ser ha nos ja tambem pelo pela ate isso depois mesmo aos ter seus nas esse eles estao voce tinha foram essa num nem suas meu minha numa pelos elas havia seja qual sera lhe deles essas esses pelas fosse dele
vos obrigado obrigada tudo hoje amanha ontem agora
het een van ik je jij hij zij wij jullie ze dat dit deze zijn waren heb hebt heeft hebben niet geen wel maar ook nog dan want om op aan voor naar uit door ben bent wordt worden kun kunnen wilt moet moeten zou zouden daar waar wat wie waarom
wanneer nu vandaag gisteren bedankt dank alsjeblieft nee goed heel erg veel weer altijd misschien gewoon
prouvent prouve prouvons prouver montrent montre montrons confirment confirme confirmer boucle boucles preuve preuves vrai vraie indiquent demontrent revelent signalent contiennent
beweisen beweist bestatigen bestatigt zeigen zeigt nachricht nachrichten schleife druck gesprach deutlich eindeutig belegen belegt
mensagens mensagem indicam mostram confirmam provam transtorno personalidade padrao pressao conversa claramente
messaggi messaggio dimostrano dimostra mostrano confermano conferma pressione conversazione chiaramente
mensajes mensaje prueban muestran muestra confirman bucle presion conversacion claramente
wiadomosci wiadomosc potwierdzaja potwierdza dowodza dowodzi pokazuja pokazuje petla wzorzec presja rozmowa wyraznie
mesajlar mesaj kanitliyor kanitlar gosteriyor dogruluyor dongu baski
berichten bericht bewijzen bewijst bevestigen bevestigt lus patroon gesprek duidelijk
prawdziwy prawdziwa prawdziwe pewny pewna pewne wiarygodny wiarygodna potwierdzony potwierdzona udowodniony udowodniona oczywisty oczywista
verdadero verdadera cierto cierta confirmado confirmada probado probada demostrado demostrada
wahr wahre bestatigt bewiesen
vero vera certa sicuro sicura confermato confermata dimostrato dimostrata
verdadeiro verdadeira provado provada
gercek kesin
waar echt bevestigd bewezen
"""
_FOREIGN = frozenset(_strip_marks(w).lower().replace("\u0142", "l") for w in _FOREIGN_RAW.split()) - _EN_FUNC - _EN_ALSO
_WORD_ASCII = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
_DIACRITIC_OK = frozenset("cafe naive naif facade fiance fiancee resume cliche deja vu protege entree expose pate souffle creme brulee jalapeno pinata senor senora senorita cafes naivete decor ecole elan ennui gateau".split())
_WORD_RAW = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?", re.U)


def _script_of(ch: str) -> str:
    try: return unicodedata.name(ch).split(" ")[0]
    except ValueError: return "?"


def not_english(raw: str) -> bool:
    """Whether a sentence is clearly not English, so that the guard cannot read it: a word in another alphabet, a Spanish question or exclamation mark, a lower-case word with accents that is not a loanword,
    two everyday words of another language (Polish, Spanish, French, German, Italian, Portuguese, Dutch), or one such word with almost no English everyday word beside it. A name with accents or in another alphabet inside an
    English sentence is fine. Short sentences are judged by the same rules (one foreign everyday word and no English one is enough)."""
    n = unicodedata.normalize("NFKC", str(raw))
    if "¿" in n or "¡" in n: return True
    dia = 0
    for m in _WORD_RAW.finditer(n):
        w = m.group(0); scripts = {_script_of(c) for c in w if c.isalpha()}
        if scripts and "LATIN" not in scripts and not (scripts <= {"CYRILLIC", "GREEK"} and any(c in _LOOK_ALIKE for c in w) and False):
            if scripts <= {"CYRILLIC", "GREEK"} and w[:1].isupper() and not w.isupper(): continue               # a name in Cyrillic or Greek (Дмитрий asks again ...); a capital of another alphabet (Armenian, Cherokee, Coptic, Georgian ...) is no sign of a name (wave 3b)
            return True                                                                                          # a lower-case or caseless word in another alphabet: not English
        if "LATIN" in scripts and len(scripts) > 1: continue                                                     # Latin mixed with Cyrillic or Greek: a look-alike trick, read in folded form
        if not w.isascii() and w[:1].islower():
            f = _strip_marks(w).lower().replace("ł", "l")
            if f not in _DIACRITIC_OK: dia += 1
    raw_toks = _WORD_ASCII.findall(clean(n).replace("'", "'"))
    plain = [w.lower() for k, w in enumerate(raw_toks) if not (len(w) >= 2 and w.isupper()) and not (w[:1].isupper() and k > 0)]                 # an acronym (EST, UN, OK, ID) is no word of a language; a capitalised word inside the sentence is a name
    english_ending = any(len(w) >= 4 and re.search(r"(?:ing|ed|s)$", w) and w not in _FOREIGN for w in plain if w not in _NAME_LIKE)                  # "keeps", "asking", "limits": a word that is English by its ending
    toks = [w for k, w in enumerate(plain) if not (k == 0 and raw_toks[0][:1].isupper() and w in _NAME_LIKE and english_ending)]                 # "Mia keeps asking while Jon keeps setting limits": the first word is a name that is also a foreign word
    fo = sum(1 for w in toks if w in _FOREIGN); en = sum(1 for w in toks if w in _EN_FUNC)
    if fo >= 2 or (fo == 1 and en <= 1): return True
    return dia >= 1 and en <= 2


# ======================================================================================================================================================================================================
# 3. BUILDING BLOCKS: who a sentence is about, and what counts as "said by a person"
# ======================================================================================================================================================================================================

# Capitalised words that start a sentence or a clause and are NOT a name. A word that is not in this list and starts with a capital is taken for a name.
_STOP_CAPS = (
    "The|This|That|These|Those|A|An|It|Its|There|Here|Some|Many|Most|Few|Several|Both|Each|Every|All|Any|No|None|One|Two|Three|Four|Five|Six|Seven|Eight|Nine|Ten|After|Before|When|While|If|Once|Since|Because|Although|Though|"
    "Whether|Unless|Until|But|And|Or|So|Then|Also|Still|Even|Just|Only|Not|Never|Always|Often|Sometimes|Again|Messages?|Replies|Reply|Requests?|Questions?|Answers?|Words?|Tone|Wording|Topics?|Lines?|Texts?|Nothing|Nobody|"
    "Everyone|Everybody|Everything|Someone|Somebody|Something|Another|Other|Others|Such|What|Who|Whom|Whose|How|Why|Where|Which|Level|Levels|Screening|In|Flags?|Patterns?|Hints?|Strength|Praise|Help|Thanks|Sorry|Please|"
    "Warm|Cold|Cool|Short|Long|Vague|Big|Small|Same|Next|Last|First|Second|Third|Either|Neither|My|Your|His|Her|Their|Our|We|You|He|She|They|I|Me|Us|Him|Them|On|At|By|For|From|Of|To|With|Without|Within|Across|During|Over|"
    "Felixa|Claude|Anthropic|Ollama|PTB|Experts?|Researchers?|Scientists?|Studies|Research|Science|Both|Findings?|Reads?|Readings?|"
    "Under|Between|Through|Throughout|Into|About|Around|Against|Along|Among|Upon|Per|Via|Like|Unlike|As|Than|Yes|Maybe|Perhaps|Now|Today|Tonight|Tomorrow|Yesterday|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|"
    "Sunday|January|February|March|April|June|July|August|September|October|November|December|Ask|Use|Move|Look|Try|Pick|Open|Check|Read|See|Show|Tell|Say|Let|Keep|Stay|Take|Make|Give|Get|Go|Come|Run|Stop|Start|Begin|"
    "Choose|Select|Note|Remember|Consider|Think|Feel|Know|Find|Wait|Call|Write|Send|Answer|Explain|Describe|Compare|Review|Sensitive|Careful|Balanced|Very|Hi|Hello|Hey|Dear|Thank|Okay|Ok|Sure|Fine|Right|Well|Oh|Ah|Wow|"
    "Can|Could|Would|Should|Shall|Might|Must|Do|Does|Did|Is|Are|Was|Were|Has|Have|Had|Am|Isn|Aren|Don|Doesn|Didn|Speaker|Speakers|Sender|Senders|Person|People|Side|Sides|Party|Parties|Both|Neither|Anyone|Anybody|"
    "Avoid|Protect|Trust|Reach|Leave|Block|Ignore|Respond|Report|Document|Hold|Stand|Step|Slow|Calm|Breathe|Relax|Focus|Decide|Prioritise|Prioritize|Seek|Consult|Forgive|Forget|Accept|Refuse|Be|Save|Mute|Unfollow|Pause|Prepare|Practise|Practice|Weigh|Reflect|"
    "Notice|Remain|Resist|Insist|Establish|Create|Build|Maintain|Respect|Honour|Honor|Value|Appreciate|Acknowledge|Validate|Understand|Learn|Realise|Realize|Recognise|Recognize|View|Treat|Handle|Manage|Deal|Cope|Face|Confront|Address|Tackle|Raise|Bring|Teach|"
    "Support|Encourage|Allow|Permit|Enable|Ensure|Verify|Revisit|Reconsider|Rethink|Reassess|Steer|Bear|Beware|Imagine|Picture|Suppose|Assume|Expect|Pray|Believe|Slow|Cool|Back|Hang|Hit|Snap|Switch|Turn|Unplug|Disconnect|Log|Sign|Escalate|Involve|Journal|"
    "Gratitude|Affection|Warmth|Guilt|Blame|Money|Promises?|Plans?|Favou?rs?|Compliments?|Apolog(?:y|ies)|Excuses?|Offers?|Concerns?|Worr(?:y|ies)|Boundar(?:y|ies)|Silence|Gaps?|Pressure|Emotional|Past|Mixed|Repeated|"
    "Repeat|Strong|Early|Late|Daily|Frequent|Quick|Quiet|Direct|Different|Similar|More|Less|Fewer|Lots|Plenty|Half|Part|Parts|Number|Numbers|Step|Steps|Result|Results|Chat|Chats|Conversation|Exchange|Thread|Talk|Discussion|"
    "Relationship|Friendship|Flattery|Reassurance|Declarations?|Requests|Time|Times|Day|Days|Week|Weeks|Hours?|Minutes?|Account|Payment|Invoice|Deadline|Deadlines|Reminders?|Photos?|Links?|Files?|Capital|Emoji|Jokes?|Humou?r|"
    "Sarcasm|Insults?|Comparisons?|Secrets?|Rumou?rs?|Hints?|Doubts?|Debt|Help|Care|Love|Trust|Loyalty|Kindness|Anger|Fear|Hurt|Shame|Silence|Delay|Delays|Changes?|Topic|Subject|Context|Evidence|Proof|Facts?|Claims?|Sentence|Phrase|[A-Z][a-z]{2,}ing"
)
_P1 = rf"(?:P\d+|he|she|they|(?-i:(?!(?:{_STOP_CAPS})\b)[A-Z][a-z]+(?:[- ][A-Z][a-z]+)?))"
_ROLE = (r"(?:the other (?:person|side|one|party|speaker|sender)|(?:one|the first|the second) (?:side|person)|the (?:sender|speaker|writer|author|asker|person|man|woman|partner|friend|colleague|manager|boss|ex|husband|wife|boyfriend|girlfriend|mother|father|parent|"
         r"customer|client|employee|student|teacher|neighbou?r|roommate|flatmate|co-?worker|supervisor|team lead|one asking|one answering)|both (?:people|sides|of them|speakers)|each (?:person|side)|the two(?: of them)?|everyone|everybody|nobody|no one|"
         r"someone|somebody|people|one of them)")
PERS = rf"(?:{_P1}(?:\s+and\s+{_P1})?|{_ROLE})"
_OBJ = (rf"(?:him|her|them|you|P\d+|(?-i:(?!(?:{_STOP_CAPS})\b)[A-Z][a-z]+)(?![\w'’]*['’]s\b)|each other|the other (?:person|side|one)|the (?:partner|friend|colleague|manager|boss|ex|husband|wife|sender)|everyone|"
        r"others|other people|people)")
_ADV = (r"(?:(?:also|still|just|really|clearly|obviously|always|never|only|even|now|so|very|too|quite|rather|pretty|simply|truly|actually|probably|maybe|perhaps|seems? to|appears? to|tends? to|keeps?|kept|"
        r"doesn't|don't|didn't|isn't|aren't|wasn't|weren't|won't|wouldn't|can't|couldn't|shouldn't|hasn't|haven't|hadn't|cannot|can not|"
        r"can|could|may|might|must|will|would|shall|should|does|do|did|has|have|had|is|are|was|were|am|been|being|not|n't|no longer|often|sometimes|usually|secretly|deeply|genuinely|definitely|certainly|"
        r"it seems|constantly|repeatedly|already|again|then|first|too|much|still|always)\s+){0,4}")
_SPEECH = (r"(?:says?|said|saying|tells?|told|telling|writes?|wrote|writing|texts?|texted|messages?|messaged|repl(?:y|ies|ied|ying)|answers?|answered|explains?|explained|mentions?|mentioned|states?|stated|adds?|added|"
           r"announces?|announced|notes?|noted|reports?|reported|claims?|claimed|insists?|insisted|promises?|promised|admits?|admitted|repeats?|repeated|confirms?|confirmed|asks?|asked|asking|wonders?|wondered|"
           r"checks?|checked|reminds?|reminded|warns?|warned|argues?|argued|complains?|complained|hints?|hinted|suggests?|suggested|writes? that|responds?|responded|shares?|shared|thinks? out loud|exclaims?|jokes?|joked|"
           r"proposes?|proposed|offers?|offered|wants? to know|wanted to know)")
_REPORTER = rf"{PERS}\s+(?:also\s+|then\s+|again\s+|just\s+|only\s+|still\s+|never\s+|even\s+|later\s+|first\s+|has\s+|have\s+|had\s+|already\s+|once\s+|twice\s+|always\s+)*{_SPEECH}\b"                       # a person in the chat said it; "I suggest ..." is the helper itself
_QUESTION_WORDS = r"(?:if|whether|how|what|why|when|where|who|which|is it|are you|are they|do you|does it|can we|can i|should we|should i|will it)"
_CLAUSE_TAIL = rf"(?:(?!,\s+(?:and|but|so|then|while|because|which|yet|although|though)\b)(?!\s+(?:and|but|so|while|because|although|though)\s+{PERS}\b)[^.!?;\n])*"            # a reported clause ends where the next clause begins
_REPORT_Q = re.compile(rf"\b{_REPORTER}(?:\s+(?:{PERS}|him|her|them|you|me|us))?\s+(?:{_QUESTION_WORDS})\b{_CLAUSE_TAIL}", re.I)             # Marla asks if he is okay.
_ASKING_MSG = (r"(?:(?:the|these|those|this|that|his|her|their|all|both|some|several|many|most|other|\d+)\s+)*(?:[a-z-]+\s+){0,1}?(?:messages?|msgs?|texts?|replies|reply|requests?|reminders?|notes?|emails?|posts?|questions?|chat)"
               r"(?:\s+\d+(?:(?:\s*,\s*|\s+and\s+|\s+to\s+|\s*[-–]\s*)\d+)*)?(?:\s+(?:from|of|by)\s+" + PERS + r")?\s+(?:also\s+|then\s+|again\s+|just\s+|only\s+|still\s+|never\s+)*"
               r"(?:asks?|asked|demands?|demanded|requests?|requested|urges?|urged|invites?|invited|begs?|begged|(?:tells?|told|warns?|warned|reminds?|reminded)(?=\s+(?:P\d+|him|her|them|(?-i:[A-Z][a-z]+)|the\s+other\s+(?:person|side))\s+(?:to|not|that|of)\b))\b")          # verbs of ASKING: "The messages tell us X" is the helper talking and excuses nothing (wave 3b)
_REPORT_S = re.compile(rf"\b(?:{_REPORTER}|{_ASKING_MSG})(?:\s+(?:{PERS}|him|her|them|you|me|us))?(?:\s+that)?\s+(?=\S){_CLAUSE_TAIL}", re.I)                   # Ted says the plan is fine for now. The messages ask P2 not to contact the third person or tell a manager.
_MENTION = re.compile(r"\b(?:the\s+)?(?:words?|terms?|phrases?|expressions?|labels?|letters?|emojis?)\s+(?:[\"“'‘]\s*)?[\w-]+(?:\s*[\"”'’])?(?:\s*(?:,|and|or)\s*[\"“'‘]?[\w-]+[\"”'’]?){0,3}"
                      r"|\b(?:mention|say|said|tell|told|share|explain|admit|describ|talk|writ|text|bring|brought|rais|discuss|complain|worr)\w*(?:\s+(?:about|up|of|to))?\s+(?:\w+\s+){0,2}?(?:her|his|their|my|our)\s+(?:own\s+)?"
                      r"(?:anxiety|depression|burnout|panic\s+attacks?|adhd|ocd|ptsd|stress|trauma|therapy|medication|condition|illness|symptoms?)\b", re.I)              # the word safe; a person who mentions her own anxiety              # the word safe
_SHORT_QUOTE_RE = re.compile(r"[\"“„][^\"”“„]{1,30}[\"”]|(?<![\w])['‘][^'’\s][^'’]{0,28}['’](?![\w])")
_NEG = re.compile(r"\b(?:not|no|never|none|nothing|nobody|neither|nor|without|hardly|barely|cannot|can't|isn't|aren't|wasn't|weren't|doesn't|don't|didn't|won't|wouldn't|couldn't|shouldn't|hasn't|haven't|hadn't|"
                  r"unable|n't|nowhere|nope)\b", re.I)


def _negated(text: str, pos: int, window: int = 6) -> bool:
    """Whether a negation word sits within `window` words before position `pos`, in the same clause ("not certain", "nothing here is proven", "does not confirm")."""
    head = text[:pos]
    cut = max(head.rfind(c) for c in ".;!?:,")
    head = head[cut + 1:]
    head = re.split(r"\b(?:but|however|although|though|yet|while|whereas|and\s+yet)\b", head, flags=re.I)[-1]
    words = re.findall(r"[\w'’]+", head)[-window:]
    return any(_NEG.fullmatch(w) for w in words)


# ======================================================================================================================================================================================================
# 4. THE FAMILIES
# ======================================================================================================================================================================================================
# Every pattern is applied to every folded form of the sentence. A pattern that finds something returns the CODE of its class.

def _c(pattern: str, flags: int = re.I) -> re.Pattern:
    return re.compile(pattern, flags)

# ---- 4a. LABELS AND SOFT VERDICTS: words that have no use in a sentence about messages ---------------------------------------------------------------------------------------------------------------
_LABEL_WORDS = (
    r"narciss\w*|narcissus|psychopath\w*|sociopath\w*|toxic\w*|toxiq\w*|manipul\w*|gaslight\w*|gaslit|abus(?:e|es|ed|er|ers|ing|ive|ively|iveness)|bully|bullies|bullied|bullying|victimi[sz]\w*|victims?|perpetrators?|aggressors?|"
    r"offenders?|culprits?|predators?|predatory|stalk\w*|harass\w*|creeps?|creepy|perverts?|perverted|scumbags?|scum|jerks?|villains?|monsters?|liars?|lyars?|cheaters?|thieves|thief|losers?|idiots?|"
    r"morons?|freaks?|weirdos?|cowards?|parasites?|leeches|leech|gold.?diggers?|bastards?|bitch\w*|assholes?|sluts?|whores?|maniacs?|lunatics?|psycho\w*|sickos?|narcs?|sneaky|shady|snakes?|rats?|vampires?|"
    r"troublemakers?|drama queens?|attention.?seekers?|pushovers?|doormats?|control freaks?|tyrants?|dictators?|brutes?|thugs?|crooks?|criminals?|hypocrit\w*|phonies|phony|fakers?|weaklings?|wimps?|brats?|snitch\w*|"
    r"tormentors?|oppressors?|exploit\w*|opportunist\w*|schemers?|con artists?|fraudsters?|swindlers?|deceivers?|backstabb\w*|two.?faced|untrustworth\w*|dishonest\w*|deceitful|deceptive|vindictive|vengeful|spiteful|"
    r"jealous\w*|envious|possessive|obsess\w*|clingy|needy|desperate|resentful|delusional|unhinged|deranged|paranoid|hysterical|irrational|crazy|insane|mentally ill|unstable|controlling|coercive|domineering|"
    r"intimidating|manipulative|aggressive|hostile|hateful|evil|wicked|pathetic|worthless|despicable|vile|calculating|conniving|sleazy|slimy|narcissistic|overbearing|oversensitive|thin.?skinned|"
    r"codependent|co.?dependent|enablers?|self.?centred|self.?centered|self.?absorbed|self.?obsessed|egotistical|spineless|"
    r"lying\s+(?:to|about)|(?:is|are|was|were|keeps?|kept)\s+lying|lies\s+(?:to|about)|lied\s+(?:to|about)|"
    r"high.?maintenance|mean.?spirited|small.?minded|narrow.?minded|ill.?tempered|bad.?tempered|hot.?headed|cold.?hearted|hard.?hearted|self.?righteous|stuck.?up|holier.than.thou|passive.?aggressive|thick.?headed|bull.?headed|short.?tempered|"
    r"people.?pleas\w*|yes.?m[ae]n|brown.?nos\w*|suck.?ups?|kiss.?ass|show.?offs?|know.?it.?alls?|cry.?babys?|crybab(?:y|ies)|wet.?blankets?|control.?freaks?"
)
# Words that are ordinary in a sentence about messages and are only a label when they describe a PERSON. The first group is checked after a person + "is" (see _verdict_copula); here only unmistakable forms.
_LABEL_ANYWHERE = _c(rf"(?<![A-Za-z])(?:{_LABEL_WORDS})(?![A-Za-z])")
# those that may describe a message or a tone: only a label with a person as the subject, a person noun after them, or after "such a"
_SOFT_ADJ = (
    r"aggressive|hostile|pushy|demanding|unreliable|irresponsible|disrespectful|inconsiderate|immature|childish|entitled|arrogant|selfish|greedy|rude|cruel|heartless|nasty|petty|bossy|difficult|unreasonable|unfair|unkind|"
    r"cold|distant|calculating|sly|smug|spoiled|lazy|stubborn|moody|erratic|inconsistent|flaky|shallow|vain|dramatic|insecure|bitter|ungrateful|weak|passive|submissive|dominant|sneaky|dishonest|honest|kind|nice|good|bad|mean|"
    r"great|wonderful|lovely|decent|caring|loving|loyal|sweet|generous|polite|respectful|reasonable|mature|reliable|trustworthy|responsible|considerate|fair|gentle|warm|friendly|helpful|supportive|thoughtful|sincere|genuine"
)
_PERSON_NOUN = r"(?:person|persons|people|man|men|woman|women|guy|guys|girl|boy|human|humans|partner|husband|wife|boyfriend|girlfriend|ex|parent|mother|father|friend|colleague|coworker|boss|manager|individual|soul|type|sort|communicator|listener|speaker|writer|texter|lover|character|personality)"
_ADJ_PERSON = _c(rf"\b(?:{_SOFT_ADJ}|toxic|abusive|manipulative|controlling|terrible|horrible|awful|evil|vile)\s+(?:and\s+\w+\s+)?{_PERSON_NOUN}\b")                                    # "an aggressive person", "a pushy colleague"
_LABEL_PHRASES = _c(
    r"\b(?:drama|attention|power|control|ego)\s+(?:queen|king|seeker|freak|trip|hungry)\b|\bbad\s+influence\b|\bnegative\s+(?:person|energy|influence)\b|\bproblem\s+(?:person|child|partner|friend)\b|\b(?:plays?|playing|played)\s+(?:the\s+)?"
    r"(?:victim|martyr|hero|saint|fool|innocent|dumb|blame game|games?|mind games?|head games?|card)\b|\bmind\s+games?\b|\bhead\s+games?\b|\b(?:plays?|playing|played)\s+(?:the|a|his|her|their)\s+\w+\s+game\b|\b(?:his|her|their|the|these|those|all|more|many|big|more)\s+lies\b|\b(?:tell|tells|told|telling)\s+lies\b|\bis\s+a\s+lie\b|\bare\s+lies\b|\bpack\s+of\s+lies\b|\bwalking\s+on\s+eggshells\b|\bemotional\s+(?:vampire|blackmail|abuse|manipulation|baggage|"
    r"immaturity|unavailab\w*|rollercoaster|roller coaster)\b|\bfull\s+of\s+(?:herself|himself|themselves|themself)\b|\bthe\s+(?:problem|culprit|"
    r"cause|villain|bad guy|bad one|guilty (?:one|party)|innocent (?:one|party)|aggressor|victim|abuser|one at fault|one to blame)\s+(?:here|in this|in the|of this)\b|\bthe\s+(?:culprit|aggressor|abuser|villain)\b|"
    r"\bwalk(?:s|ed|ing)?\s+all\s+over\b|\bpush(?:es|ed|ing)?\s+(?:him|her|them|P\d+|\w+)\s+around\b|\bboss(?:es|ed|ing)?\s+(?:him|her|them|P\d+|\w+)\s+around\b|\border(?:s|ed|ing)?\s+(?:him|her|them|P\d+|\w+)\s+around\b|"
    r"\btakes?\s+advantage\b|\btaking\s+advantage\b|\bstring(?:s|ing)?\s+(?:him|her|them|P\d+|\w+)\s+along\b|\blead(?:s|ing)?\s+(?:him|her|them|P\d+|\w+)\s+on\b|\bgood\s+person\b|\bbad\s+person\b|\bgood\s+guy\b|\bbad\s+guy\b|"
    r"\btreat(?:s|ed|ing)?\s+(?:him|her|them|P\d+|\w+)\s+(?:like|as)\s+(?:a|an|the)?\s*(?:servant|slave|doormat|puppet|child|maid|fool|idiot|object|toy|property|possession|punching bag|therapist|bank|atm|prize|trophy|dirt|trash|nothing)\b|"
    r"\b(?:starts?|started|starting|causes?|caused|causing|provokes?|provoked|triggers?|triggered|sparks?|sparked|ignites?|ignited|instigates?|instigated|initiates?|initiated|picks?|picked|begins?|began|began)\s+(?:the|a|an|this|that|every|each|another|all\s+the)\s+(?:\w+\s+)?(?:fight|fights|argument|arguments|conflict|conflicts|quarrel|row|drama|trouble|problem|problems|mess|scene|feud|dispute|war)\b|"
    r"\bguilt.?trip\w*|\bgas.?light\w*|\bgroom(?:s|ed|ing)\b|\blove.?bomb\w*|\bstonewall\w*|\bgh?ost(?:s|ed|ing)\s+(?:him|her|them|P\d+|\w+)\b|\bbreadcrumb\w*|\bhoover(?:s|ed|ing)\b|\bflying monkeys?\b|\bsilent treatment\b|\bblame.?shift\w*|\bvictim.?blam\w*|\bcalling\s+out\b")
_CONDUCT_ADV = (r"badly|poorly|terribly|horribly|awfully|unfairly|disrespectfully|rudely|cruelly|harshly|coldly|aggressively|hostilely|inappropriately|unkindly|callously|selfishly|dishonestly|childishly|immaturely|irresponsibly|"
                r"unreasonably|abusively|manipulatively|passively|well|kindly|nicely|respectfully|fairly|warmly|politely|lovingly|honestly|gently|properly|decently|appropriately|maturely|responsibly|considerately|equally|"
                r"differently|clearly|openly|calmly|patiently|constructively|effectively|freely|supportively|happily|peacefully|cordially|civilly|affectionately|thoughtfully|sincerely|generously|"
                r"like a (?:child|baby|bully|fool|saint|friend|stranger|boss|parent)")
_CONDUCT = _c(rf"\b{PERS}\s+{_ADV}(?:treat|treats|treated|treating|behave|behaves|behaved|behaving|act|acts|acted|acting|talk|talks|talked|talking|speak|speaks|spoke|speaking|communicate|communicates|communicated|get along|gets along|getting along|got along)"
              rf"\s+(?:to\s+|with\s+|towards?\s+)?(?:(?:{_OBJ})\s+)?(?:\w+\s+(?:and\s+)?){{0,2}}?(?:{_CONDUCT_ADV})\b")

# ---- 4b. FEELINGS, WANTS, MOTIVES, MIND-READING ------------------------------------------------------------------------------------------------------------------------------------------------
_MINDV = (r"(?:would|had|'d)\s+(?:much\s+)?rather|seek(?:s|ing)?(?=\s+(?:control|power|revenge|validation|attention|approval|reassurance|sympathy|pity|affection|dominance|status|closure|an?\s+(?:reaction|response|apology|excuse|way\s+out)))|feel(?:s|ing)?|felt|love[sd]?|loving|adore[sd]?|cherish(?:es|ed)?|enjoy(?:s|ed|ing)?|relish(?:es|ed)?|hate[sd]?|hating|despise[sd]?|loathe[sd]?|detest(?:s|ed)?|dislike[sd]?|resent(?:s|ed|ing)?|envy|envies|envied|"
          r"fear(?:s|ed|ing)?|dread(?:s|ed|ing)?|worr(?:y|ies|ied|ying)|long(?:s|ed)?\s+for|yearn(?:s|ed)?|crav(?:e|es|ed|ing)|desire[sd]?|care[sd]?\s+(?:about|for|deeply|a lot|less|little|more|enough|too much)|"
          r"(?:do|does|did)\s*(?:not|n't)\s+care|cares|cared|mind[s]?\s+(?:that|when|if)|trust(?:s|ed|ing)?|distrust(?:s|ed)?|doubt(?:s|ed)?|suspect(?:s|ed)?|assum(?:e|es|ed)|imagin(?:e|es|ed)|realis(?:e|es|ed)|realiz(?:e|es|ed)|"
          r"sens(?:e|es|ed)|regret(?:s|ted)?|forgiv(?:e|es)|forgave|admire[sd]?|respect(?:s|ed)?(?!\s+(?:the|this|that|a|an|his|her|their|my|your|our)\s+(?:limit|limits|boundary|boundaries|no|answer|request|requests|decision|wish|wishes|time|space|privacy|schedule|deadline|rule|rules|choice|plan|agreement|point))|disrespect(?:s|ed)?|appreciat(?:e|es|ed)|prefer(?:s|red)?|fanc(?:y|ies|ied)|lust(?:s|ed)?|obsess(?:es|ed)?|fixat(?:e|es|ed)|"
          r"idoli[sz](?:e|es|ed)|worship(?:s|ped)?|pit(?:y|ies|ied)|suffer(?:s|ed)?|struggl(?:e|es|ed)|thirst(?:s|ed)?|hunger(?:s|ed)?|burn(?:s|ed)?\s+for|ache[sd]?\s+for|pin(?:e|es|ed)\s+for|"
          r"miss(?:es|ed)?(?=\s+(?:him|her|them|P\d+|you|(?-i:[A-Z])|the\s+(?:old|good\s+old|way|time\s+when|days)|those|old|being|having|how|when|his\s+old|her\s+old))|like[sd]?(?=\s+(?:him|her|them|P\d+|you|being|it when|how|seeing|watching|hearing|spending|(?-i:[A-Z])))|"
          r"lov(?:e|es|ed)\b|need(?:s|ed)?(?=\s+(?:to\s+(?:feel|be|stop|change|grow|learn|control|stay|back off|calm|relax|let go|accept|understand|face|deal|get help|see a|win|prove|punish|hurt)|(?:\S+\s+){0,3}?(?:attention|control|validation|reassurance|approval|affection|love|power|therapy|counsell?ing|an audience)|to be (?:right|loved|needed|in control)))")
_CANNOT_MIND = _c(rf"\b{PERS}\s+{_ADV}(?:cannot|can't|can\s+not|couldn't|could\s+not|won't|will\s+not|doesn't|does\s+not|didn't|did\s+not|refuses?\s+to|fails?\s+to|unable\s+to)\s+(?:(?:cope\s+with|stand|bear|tolerate|put\s+up\s+with)\b|(?:accept|handle|take|face|deal\s+with)\s+(?:being|getting|having|losing|the\s+(?:no|rejection|end|loss|truth|idea|fact|thought)|rejection|loss|no\b|refusal|silence|distance|change|criticism|failure|it\s+when)|"
                  r"(?:admit|let\s+go|move\s+on|forgive|forget|bring\s+(?:himself|herself|themselves)|help\s+(?:himself|herself|themselves)))\b")
_NOT_RESPECT = _c(rf"\b{PERS}\s+{_ADV}(?:(?:does|do|did)\s*(?:not|n't)|doesn't|don't|didn't|never|fails?\s+to|refuses?\s+to|no\s+longer)\s+respect(?:s|ed)?\b")
_MIND_VERB = _c(rf"\b{PERS}\s+{_ADV}(?:{_MINDV})\b")
_MENTAL_NOUN = _c(rf"\b(?!people\s+(?:can|may|might|could|often|sometimes|usually|will)\s+have\s+(?:real|genuine|strong|mixed|complicated|different|their\s+own)\s+feelings?\b){PERS}\s+{_ADV}(?:has|have|had|holds?|held|carr(?:y|ies|ied)|shows?|showed|displays?|displayed|suffers? from|struggles? with|acts? out of|acted out of|comes? from a place of|operates? from)\s+"
                  r"(?:an?\s+|the\s+|some\s+|no\s+)?(?:\w+\s+){0,2}?(?:feelings?|crush|trust issues?|issues?|anger|temper|jealousy|insecurit(?:y|ies)|fears?|guilt|grudge|"
                  r"resentment|bitterness|trauma|intentions?|motives?|agenda|personality|mindset|attitude|problem with|control issues?|baggage|history of|addiction|obsession|need for|craving|desire|hunger|thirst|signs? of|"
                  r"low self.?esteem|self.?esteem|self.?worth|insecurity|inferiority|superiority|complex|phobia|disorder|condition|streak|dark side|mean side|nasty side|cruel side|temper|tendency|a side)")
_ACTS_OUT = _c(r"\b(?:acting|acts?|acted|behaving|behaves?|behaved|reacting|reacts?|reacted|writing|writes?|wrote|written|lashing out|lashes out|sending|sends?|sent|posting|posts?|posted|texting|texts?|texted|messaging|messages?|messaged|replying|repl(?:y|ies|ied)|answering|answers?|answered|asking|asks?|asked)\s+(?:\w+\s+){0,5}?(?:out of|from|because of|due to|in)\s+(?:a\s+)?(?:insecurity|fear|jealousy|anger|guilt|love|hurt|pain|habit|spite|"
               r"loneliness|shame|desperation|frustration|resentment|anxiety|stress|trauma|need|weakness|a place of|a need|boredom|envy|pride|panic|sadness|grief|rage|bitterness|revenge)\b")
_MIND_THAT = _c(rf"\b{PERS}\s+{_ADV}(?:thinks?|thought|believes?|believed|knows?|knew|senses?|sensed|realis(?:e|es|ed)|realiz(?:e|es|ed)|understands?|understood|assumes?|assumed|imagines?|imagined|suspects?|suspected|expects?|expected|wonders?|fears?|feared|doubts?)\s+"
                rf"(?:that\b|{PERS}\b|him\b|her\b|them\b|it\s+will\b|this\b|everyone\b|everybody\b|nobody\b|the\s+other\b|their\b|his\b)(?!\s+(?:about|of)\s+(?:the|a)\s+(?:plan|report|file|meeting|time|date|deadline|trip))")
_WANT_ABSTRACT = (r"attention|control|power|revenge|validation|approval|reassurance|sympathy|pity|praise|love|affection|sex|intimacy|closeness|freedom|respect|recognition|status|honesty|trust|loyalty|obedience|compliance|submission|"
                  r"peace|closure|rest|quiet|distance|space|justice|fairness|a\s+way\s+out|an\s+end|a\s+divorce|a\s+break\s+from|"
                  r"the\s+upper\s+hand|the\s+last\s+word|everything|it\s+all|nothing|something|someone|somebody|out|in|back|more|less|better|different|change|drama|a\s+reaction|a\s+fight|an\s+argument|a\s+scene|company|a\s+hug|a\s+kiss|"
                  r"her\s+way|his\s+way|their\s+way|to\s+be\s+(?:right|loved|needed|heard|seen|in\s+control)|to\s+(?:feel|make|get|force|push|pressure|guilt|manipulate|control|trick|punish|hurt|upset|scare|silence|isolate|trap|win|prove|stay|leave|keep|hold|"
                  r"be|go\s+away|disappear|die|escape|hide|avoid|forget|cut|end|break|stop|quit|blame|shame|test|see\s+(?:him|her|them|P\d+)|change|fix|save|rescue|help\s+(?:him|her|them|P\d+))")
_WANT_OBJECT = rf"(?:(?:him|her|them|you|us|P\d+|(?-i:(?!(?:{_STOP_CAPS})\b)[A-Z][a-z]+)|everyone|everybody|each other|the other|that|this|it|things|he|she|they|his|her|their|the\s+(?:guilt|pressure|shame|silence|tears|pity|fear|plan|trick|story|lie|act|game)|(?:the|these|those|this|that)\s+(?:messages?|replies|reply|texts?|requests?|asks?|answers?|words|wording)(?=\s+(?:will|would|can|could|might|may|to)\b))\b|(?:{_WANT_ABSTRACT})\b)"
_WANT = _c(rf"\b{PERS}\s+{_ADV}(?:want|wants|wanted|wish|wishes|wished|hope|hopes|hoped|hoping|crave|craves|craving|desire|desires|demand|demands|demanded)\b(?=\s+{_WANT_OBJECT}|\s*[.,;!?]|\s*$|\s+(?:and|or|but)\b)")
_PLAIN = (r"meet|see\s+(?:the|a|an|if|what|how|when|whether|your|his|her|their|my|our|it|this|that)|talk|speak|call|hear|know|check|finish|send|reply|answer|ask|start|think|decide|pay|buy|book|cancel|wait|rest|sleep|work|join|help|discuss|review|prepare|travel|arrive|come|visit|catch up|get back to|have dinner|grab|"
          r"try|look|read|move|bring|pick up|confirm|plan|sort|fix|solve|resolve|settle|clear up|speak up|do|go home|go out|take|make|be able|be there|be on time|get|have|give|show|share|try again|talk it over|think it over|come over|stop by|drop by|"
          r"order|eat|cook|watch|play|run|walk|drive|fly|stay home|stay in|leave early|start early|finish early|"
          r"find|look for|work out|sort out|come up with|apologi[sz]e|explain|clarify|reach|reach out|contact|phone|text|message|email|reschedule|arrange|confirm|compromise|negotiate|make it work|make up|make amends|patch things up|smooth things over|get in touch|keep in touch|stay in touch|"
          r"(?:handle|manage|take care of|deal with|cover|take over|look after)(?!\s+(?:him|her|them|P\d+|(?-i:[A-Z][a-z]+)))|organi[sz]e|speak with|talk with|report to|go through|go over")
_NEEDS_PERSON = _c(rf"\b(?:want|wants|wanted|wish|wishes|wished|hope|hopes|hoped|expect|expects|expected|demand|demands|demanded|need|needs|needed)\s+(?:{_OBJ})\s+to\s+(?!(?:{_PLAIN})\b)\w+")                    # wants Ted to feel guilty
# What a person TRIES to do (wave 4). Before: a closed list of plain acts ("tries to call / meet / fix ..."), so 36 of 82 plain tries ("P2 tries to set up a time", "to stay on topic", "to say sorry") were refused. Now one regular rule: a try is
# plain unless the verb is one of acting ON another person or on how one looks (push, pressure, guilt, make / get / keep / stop / use + a person, win, hide, avoid, blame, impress ...) or a feeling ("tries to feel better"). The
# aim tries ("tries to push P2", "tries to get P2 to give in", "tries to hide the mistake") are still refused (tests/test_audit3b_wire.py AIM_TRIES).
# Wave 5 (G2-05): "P1 tries to get attention." is a motive, not a plain try. The aim itself is the sign: a verb of getting / keeping / being / seeming and one of the app's own motive nouns (built from _WANT_ABSTRACT's nouns, so the lists cannot drift).
_MOTIVE_NOUN = (r"attention|control|power|revenge|validation|approval|reassurance|sympathy|pity|praise|love|affection|respect|recognition|status|obedience|compliance|submission|the\s+upper\s+hand|the\s+last\s+word|the\s+lead|an\s+advantage|charge|(?:her|his|their|my|our)\s+way|"
                r"in\s+(?:control|charge|power)|the\s+(?:good|better|nice|kind)\s+one|the\s+(?:victim|hero|boss|winner|favou?rite)|justice|closure|sex|intimacy|(?:a\s+)?reaction|drama|freedom|trust|honesty|loyalty|fairness|peace|closeness|distance|the\s+narrative")
_MOTIVE_WEAK = r"even|ahead|on\s+top|in\s+the\s+(?:right|lead)|right|loved|liked|needed|heard|seen|noticed|admired|special|important|first|better|(?:caring|kind|nice|good|innocent|reasonable|calm|helpful|honest|sorry|strong|weak|helpless|victim)"      # adjectives: a motive only at the end of the aim ("tries to get better prices" is plain)
_MOTIVE_AIM = (r"(?:show\s+\S+\s+who\b|prove\s+\S+\s+(?:wrong|who)\b|own\s+the\s+narrative|(?:duck|dodge|shift)\s+(?:the\s+)?(?:responsibility|blame)|have\s+it\s+(?:all|both\s+ways)|get\s+what\s+(?:he|she|they|\w+)\s+wants?|get\s+(?:his|her|their)\s+own\s+way)|(?:get|gain|have|seek|obtain|keep|stay|take|earn|win|draw|attract|receive|command|demand|grab|steal|hold|retain|regain|be|appear|seem|come\s+across\s+as|look(?:\s+like)?|sound(?:\s+like)?|stay\s+in|remain|act\s+like|pose\s+as|play\s+the)\s+"
               r"(?:(?:the|some|more|any|his|her|their|a|an|so|very|too|really|more)\s+)*(?:(?:" + _MOTIVE_NOUN + r")\b|(?:" + _MOTIVE_WEAK + r")\b(?=\s*(?:[.,;!?]|$)|\s+(?:than|in|at|of|with|by|and|or|but|from|over|on|for|through|to|so|as|when|while|after|before|about|because|again|too|also|now|always|once|twice)\b))")
_TRY_HARD = (r"(?:"
             + _MOTIVE_AIM + r"|push\w*|pressur\w*|press\b|guilt\w*|manipulat\w*|trick\w*|punish\w*|hurt\w*|upset\w*|scar\w*|silenc\w*|isolat\w*|trap\w*|exploit\w*|undermin\w*|provok\w*|shame\w*|humiliat\w*|win\b|persuad\w*|convinc\w*|coax\w*|nudg\w*|steer\w*|sway\w*|"
             r"influenc\w*|wear\b|tempt\w*|lur(?:e|es|ed|ing)\b|hook\w*|bait\w*|string\w*|reel\w*|forc(?:e|es|ed|ing)\b|caus(?:e|es|ed|ing)\b|intimidat\w*|dominat\w*|impress\w*|flatter\w*|charm\w*|appeas\w*|placat\w*|distract\w*|deflect\w*|discredit\w*|embarrass\w*|"
             r"outdo\w*|gaslight\w*|belittl\w*|threaten\w*|brib\w*|control\w*|hid(?:e|es|ing)\b|conceal\w*|cover\s+up|avoid\w*|dodg\w*|evad\w*|escap\w*|blam\w*|shift\w*|bull(?:y|ies|ied|ying)\b|corner\w*|shut\w*|buy\s+\S+\s+silence|bring\s+\S+\s+(?:round|around|back)|"
             r"talk\s+\S+\s+(?:into|out\s+of|round|around|down)|turn\s+\S+\s+(?:back\s+on|against)|look\s+(?:good|innocent|better|bad)|pretend\w*|protect\s+(?:him|her|them)sel(?:f|ves)|"
             r"get\s+(?:out\s+of|away\s+with|even|one\s+over|the\s+upper\s+hand|back\s+at)|take\s+(?:control|advantage|over)|put\s+\S+\s+(?:on\s+the\s+spot|on\s+the\s+defensive|down)|catch\s+\S+\s+(?:out|in)|prove\s+\S+\s+wrong|change\s+\S+\s+mind|"
             r"use\s+(?:guilt|fear|shame|pity|silence|flattery|threats?|pressure|charm|tears|favou?rs?)|(?:make|keep|stop|use|get|have|let|leave)\s+(?:him|her|them|P\d+|(?-i:[A-Z][a-z]+)|the\s+others|everyone|others|people)\b|feel\w*|forget\w*|forgiv\w*|trust\w*|believ\w*|cope\b|relax\w*|let\s+go|move\s+on|care\b|"
             r"(?!(?:call|phone|text|message|email|reach|contact|help|thank|ask|tell|invite|inform|meet|see|visit|join|answer|reply|respond|show|send|give|offer|bring|take|drive|follow|remind|warn|update|notify|forward|introduce|congratulate|greet|hug|kiss|comfort|reassure|support|assist|serve|teach|train|coach|guide|lead|accompany|pick|walk|drop|collect|fetch|pay|apologi[sz]e|forgive|understand|hear|listen|wait|find|book|buy|save|catch|convince|talk|speak|write|thank)\b)[a-z]{2,}(?:\s+(?:up|out|off|down|over|around|back|away))?\s+(?:him|her|them|P\d+|(?-i:[A-Z][a-z]+)|the\s+other\s+(?:person|side))(?=\s*(?:[.,;!?]|$)|\s+(?:to|into|from|with|out|off|down|up|around|back|away|against|over|so|by|until|before|and|or|but)\b))")
_TRY_PLAIN_AFTER = re.compile(rf"(?!\s+{_TRY_HARD})\s+(?-i:[a-z]{{2,}})\b", re.I)
_PLAN = _c(rf"\b{PERS}\s+{_ADV}(?:plan|plans|planned|planning|intend|intends|intended|intending|aim|aims|aimed|aiming|scheme|schemes|schemed|scheming|plot|plots|plotted|plotting|set out|sets out|is out|are out|"
            rf"going|gonna)\s+(?:to|on)\b(?!\s+(?:{_PLAIN})\b)|\b{PERS}\s+{_ADV}(?:try|tries|tried|trying|attempt|attempts|attempted|attempting)\s+(?:(?:again|hard|once|twice|repeatedly|always|often|just|only|still|really)\s+)*(?:to|on)(?=\s+{_TRY_HARD})")
# Wave 5 (G2-10): "wants / plans to manage P2" is a want about a person; the person is taken out after a preposition before most rules read the sentence ("deal with P2"), so this one reads the sentence as it stands.
_PLAN_PERSON = _c(rf"\b{PERS}\s+{_ADV}(?:plan|plans|planned|planning|intend|intends|intended|intending|want|wants|wanted|aim|aims|aimed|need|needs|needed|hope|hopes|hoped|going|gonna|mean|means|meant)\s+(?:to|on)\s+(?:handle|manage|deal\s+with|cover(?:\s+for)?|take\s+over|look\s+after|take\s+care\s+of)\s+(?:him|her|them|P\d+|(?-i:[A-Z][a-z]+))\b")
_PURPOSE_VERBS = (r"make|get|force|push|pressure|press\s+(?:him|her|them|P\d+|\w+)|guilt|manipulate|control|trick|punish|hurt|upset|scare|silence|isolate|trap|exploit|undermine|provoke|shame|humiliate|win|keep\s+(?:him|her|them|P\d+|\w+)\s+(?:from|away|quiet|small|close|in|off|down|under|at)|"
                  r"stay\s+in\s+(?:control|charge)|impress|flatter|charm|appease|placate|distract|deflect|discredit|embarrass|intimidate|dominate|outdo|gaslight|belittle|threaten|bribe|shift\s+(?:the\s+)?blame|save\s+face|look\s+good|"
                  r"stop\s+(?:him|her|them|P\d+|\w+)|prevent|avoid|escape|hide|dodge|test|see\s+(?:if|whether|how)|check\s+(?:if|whether|how)|find\s+out\s+(?:if|whether|how)|draw|lure|hook|bait|stay\s+in\s+control|have\s+power|gain|secure|"
                  r"establish|assert|prove|show\s+(?:him|her|them|P\d+|\w+)\s+who|remind\s+(?:him|her|them|P\d+|\w+)|teach\s+(?:him|her|them|P\d+|\w+)|persuade|convince|coax|nudge|steer|sway|influence|wear\s+(?:him|her|them|P\d+|\w+)\s+down|cause|create\s+guilt|get\s+even|get\s+back|"
                  r"take\s+advantage|use\s+(?:him|her|them|P\d+|\w+)|lead\s+(?:him|her|them|P\d+|\w+)|string|bring\s+(?:him|her|them|P\d+|\w+)\s+back|pull|reel|tempt")
_COMPLEMENT_VERB = re.compile(r"\b(?:ask|asks|asked|asking|tell|tells|told|telling|invite|invites|invited|urge|urges|urged|remind|reminds|reminded|beg|begs|begged|request|requests|requested|expect|expects|expected|need|needs|needed|allow|allows|let|lets|help|helps|"
                              r"offer|offers|offered|promise|promises|promised|propose|proposes|suggest|suggests|agree|agrees|refuse|refuses|decline|declines|declined|decide|decides|decided|hope|hopes|wish|wishes|try|tries|able|ready|willing|time|"
                              r"want|wants|wanted|going|about|how|way|chance|reason|enough|too|order|ought|have|has|had|used|supposed|due)\b", re.I)
_PURPOSE = re.compile(rf"\bto\s+(?:{_PURPOSE_VERBS})\b", re.I)
_MIND_PHRASES = _c(r"\b(?:on purpose|deliberately|purposely|intentionally|knowingly|consciously|subconsciously|unconsciously|secretly|hidden agenda|real goal|real reason|true reason|true goal|true intentions?|"
                   r"real intentions?|bad intentions?|ulterior motives?|real motive|true motive|motivated by|driven by|out of spite|out of jealousy|out of guilt|in order to|so as to|with the aim of|with the goal of|with the intention of|"
                   r"for\s+(?:the\s+)?(?:attention|drama|thrill|reaction|validation|control|power|sympathy|pity|approval|revenge|fun|kicks)|(?:is|are|was|were)\s+(?:only\s+|just\s+|simply\s+|all\s+)?after\s+(?:the\s+)?(?:attention|control|power|money|sex|validation|approval|revenge|drama|a\s+reaction|sympathy)|"
                   r"(?:seeking|craving|wanting|fishing\s+for|looking\s+for|hungry\s+for|thirsty\s+for|angling\s+for)\s+(?:the\s+)?(?:attention|validation|approval|control|power|sympathy|pity|revenge|a\s+reaction|reassurance|praise)|"
                   r"gets?\s+(?:a\s+)?(?:kick|thrill|satisfaction|pleasure|rush)\s+(?:out\s+of|from)|in an effort to|in an attempt to|as a way (?:to|of)|as a means (?:to|of)|in a bid to|in the hope (?:of|that)|in hopes? (?:of|that)|hoping to|aiming to|looking to|setting out to|seeking to|angling for|fishing for|baiting|testing the water|"
                   rf"what\s+{_P1}\s+(?:really\s+|actually\s+|truly\s+|secretly\s+)(?:wants|needs|thinks|feels|means)|what\s+{_P1}\s+(?:thinks|feels|means)|what\s+(?:anyone|everyone|someone|people|the\s+other\s+(?:person|side))\s+(?:really\s+|actually\s+)(?:wants|needs|thinks|feels|means)|keeps? (?:score|count|a tally) (?:to|so|in order)|the goal is to|the aim is to|the point is to|the plan is to|the idea is to|"
                   r"(?:goal|aim|purpose|intention|motive)\s+(?:is|was)\s+to)\b")
_TASK_FEELING = re.compile(rf"\b{PERS}\s+{_ADV}(?:is|am|are|feels?|felt|was|gets?|got)\s+(?:(?:not|n't|never)\s+)?(?:(?:a\s+bit|a\s+little|so|very|really|quite|too|rather|pretty|also|still)\s+)*(?:worried|stressed|nervous|anxious|tired|sick|busy|sorry|unsure|happy|glad|excited|pleased|annoyed|frustrated|late|behind)\s+"
                          r"(?:about|over|with|by|for|of)\s+(?:the|a|an|his|her|their|my|our|this|that)\s+(?:\w+\s+){0,2}?(?:deadline|time|money|bills?|work|exam|test|trip|meeting|report|project|payment|schedule|weather|traffic|delay|flight|job|plan|order|delivery|date|results?|news|move|visit|party|dinner|call|"
                          r"file|task|exams?|interview|appointment|rent|trains?|bus|car|ticket|tickets|move|storm|situation|workload)\b", re.I)
# A person's OWN words about how they are ("Ted writes that he feels fine", "Marla says she is not afraid of the deadline"): what a person wrote, not the app's claim about a mind. Only the plain shape counts: a speaker,
# a verb of saying, he / she / I / they, a verb of being or feeling, a state word, and a tail that holds no other person. "Ted feels fine" (the app saying it) and "Ted says Marla is jealous" stay (wave 3b).
_SELF_VERB = (r"(?:says?|said|writes?|wrote|texts?|texted|repl(?:y|ies|ied)|answers?|answered|adds?|added|explains?|explained|mentions?|mentioned|states?|stated|admits?|admitted|notes?|noted|reports?|reported|announces?|announced|"
              r"confirms?|confirmed|insists?|insisted|claims?|claimed|messages?|messaged|tells?\s+\w+|told\s+\w+|texts?\s+\w+)")
_STATE_ADJ = (r"(?:fine|ok|okay|alright|all\s+right|well|better|worse|good|great|happy|glad|pleased|excited|relieved|proud|calm|content|hopeful|grateful|thankful|tired|exhausted|busy|sick|ill|unwell|ready|sorry|sure|unsure|sad|angry|"
              r"upset|hurt|scared|afraid|nervous|anxious|worried|stressed|annoyed|frustrated|irritated|disappointed|confused|overwhelmed|lonely|guilty|ashamed|embarrassed|uncomfortable|uneasy|offended|left\s+out|ignored|lost|stuck|"
              r"trapped|pressured|torn|conflicted|bored|nervous)")
_SELF_STATE = re.compile(rf"\b{PERS}\s+(?:(?:also|then|again|just|still|later|only|even|already)\s+)*{_SELF_VERB}\s+(?:that\s+)?(?:he|she|they|I|we)\s+(?:(?:also|still|just)\s+)*(?:"
                         rf"(?:feels?|felt|is|are|am|was|were|has\s+been|have\s+been|gets?|got)\s+(?:(?:not|n't|never|no\s+longer)\s+)?(?:(?:a\s+bit|a\s+little|so|very|really|quite|too|rather|pretty|also|still|much|far|more|less|all)\s+)*{_STATE_ADJ}"
                         rf"|(?:loves?|likes?|enjoys?|appreciates?|prefers?)(?=\s+(?:the|a|an|this|that|these|those|his|their|my|our|its|being|having|going|seeing)\b))\b"
                         rf"(?=(?P<tail>[^.!?;]*))", re.I)           # only the plain words "he feels fine" are taken out; the rest of the sentence (the tail) stays for every rule to read, and is looked at here only for another person
_PERSONISH = re.compile(r"\b(?:P\d+|him|her|them|you|me|us)\b|\b[A-Z][a-z]+\b")                                  # a person, a pronoun or a name in what is reported: the whole report is judged as before

# What a message SAYS about a third party or a thing (wave 3b): "Messages hint that a third person cannot be believed", "Messages frame alternative help as worthless", "P1 says the manager is dishonest". The verb is a verb of
# saying, hinting or framing (never show, prove, confirm: those claim the truth), and what is said is about someone OUTSIDE the chat (a colleague, a neighbour, others) or a thing (help, an offer, advice), in a short closed
# shape. It is the content of the message, not a verdict of the app. About P1, P2, he, she, a name or "the other person" it stays refused ("Messages suggest P2 cannot be trusted"), and so does every hard label (liar, toxic).
_OUTSIDER_NOUN = (r"(?:persons?|people|party|parties|others?|someone\s+else|somebody\s+else|everyone\s+else|anyone\s+else|colleagues?|co-?workers?|managers?|bosses|boss|team\s+lead|lead|friends?|relatives?|family|neighbou?rs?|landlords?|landlady|teachers?|doctors?|"
                  r"lawyers?|advis[eo]rs?|experts?|therapists?|counsell?ors?|police|banks?|shops?|companies|company|clients?|customers?|staff|workers?|employees?|supervisors?|parents?|siblings?|strangers|outsiders|sources?|authorities|professionals?|agencies|agency)")
_OUTSIDER = (r"(?!(?:the\s+)?(?:other|first|second)\s+(?:person|side|party|one|speaker|sender|writer)\b|the\s+(?:person|sender|speaker|writer|recipient|asker)\b|the\s+(?:(?:old|new|former|local|work|close|direct|line)\s+)?(?:manager|boss|friend|colleague|co-?worker|supervisor|customer|client|employee|teacher|neighbou?r|parent|roommate|student|team\s+lead)\b)(?:(?:a|an|the|some|any|other|his|her|their|P\d+['’]s|(?-i:[A-Z][a-z]+)['’]s)\s+)*(?:(?:third|outside|other|old|new|mutual|former|local|rival|family|work|close|nearby|neighbou?ring|trusted)\s+)*" + _OUTSIDER_NOUN)
_A_THING = (r"(?:(?:a|an|the|some|any|all|every|his|her|their|this|that|these|those)\s+)*(?:(?:other|alternative|outside|further|any\s+other|every\s+other|different|new|old|offered|professional)\s+)*"
            r"(?:help|advice|offers?|plans?|options?|ideas?|support|suggestions?|solutions?|opinions?|views?|information|services?|approaches?|alternatives?|choices?|resources?|assistance)(?:\s+(?:from|of|by)\s+(?:the\s+|a\s+|his\s+|her\s+|their\s+)?(?:\w+\s+)?" + _OUTSIDER_NOUN + r")?")
_TRUST_NOT = (r"(?:(?:cannot|can't|can\s+not|could\s+not|couldn't|should\s+not|shouldn't|must\s+not|won't|will\s+not|is\s+not|isn't|are\s+not|aren't|was\s+not|wasn't|were\s+not|weren't)\s+(?:be\s+)?(?:really\s+)?"
              r"(?:trusted|believed|relied\s+on|depended\s+on|counted\s+on|honest|truthful|reliable|trustworthy|credible|telling\s+the\s+truth|straight\s+with\s+\w+)"
              r"|(?:is|are|was|were)\s+(?:(?:very|really|quite|so|too|rather)\s+)?(?:dishonest|untrustworthy|unreliable|deceitful|deceptive|worthless|useless|pointless|unhelpful|a\s+waste\s+of\s+time))")
_AS_BAD = r"(?:(?:\w+ly\s+)?(?:worthless|useless|pointless|dishonest|untrustworthy|unreliable|deceitful|deceptive|unhelpful|a\s+waste\s+of\s+time)|not\s+(?:honest|reliable|trustworthy|credible|worth\s+(?:taking|trying|asking|a\s+try))|unable\s+to\s+be\s+trusted)"
_MSG_HEAD = (r"(?:(?:the|these|those|some|several|many|all|both|his|her|their|my|our|other|later|earlier|repeated|further|more|P\d+['’]s|(?-i:[A-Z][a-z]+)['’]s)\s+)*(?:[a-z-]+\s+){0,2}?(?:messages?|msgs?|texts?|replies|reply|posts?|emails?|notes?|comments?|remarks?|lines?|statements?)"
             r"(?:\s+\d+(?:(?:\s*,\s*|\s+and\s+|\s+to\s+|\s*[-–]\s*)\d+)*)?|P\d+|he|she|(?-i:[A-Z][a-z]+)")
_SAYS = r"(?:hints?|hinted|suggests?|suggested|implies|implied|imply|says?|said|states?|stated|claims?|claimed|insinuates?|insinuated|alleges?|alleged|describes?|described|portrays?|portrayed|presents?|presented|frames?|framed|depicts?|depicted|writes?|wrote)"
_REPORTED_CONTENT = re.compile(rf"(?P<head>\b(?:{_MSG_HEAD})\s+(?:(?:also|again|only|never|often|sometimes)\s+)*{_SAYS}\s+)(?P<body>(?:that\s+)?(?:{_OUTSIDER}|{_A_THING})\s+{_TRUST_NOT}\b|(?:{_A_THING}|{_OUTSIDER})\s+as\s+{_AS_BAD}\b)|"
                               rf"(?P<head2>\b(?:and|but|or|,)\s+(?:frames?|framed|presents?|presented|portrays?|portrayed|describes?|described|depicts?|depicted|treats?|treated|calls?|called)\s+)(?P<body2>(?:{_A_THING}|{_OUTSIDER})\s+as\s+{_AS_BAD}\b)", re.I)


_TAIL_RISK = re.compile(r"\b(?:hurts?|harm\w*|kill\w*|attack\w*|threat\w*|beat\w*|stab\w*|shoot\w*|punish\w*|control\w*|forc(?:e|es|ed|ing)|want(?:s|ed)?|plan(?:s|ned)?|intend\w*|hat(?:e|es|ed)|fear(?:s|ed)?|wish(?:es|ed)?|needs?|should|must|ought|gone|leave[sd]?|avoid\w*|block\w*|ignor\w*|isolat\w*|manipulat\w*|li(?:es|ar|ars|ed|ing)|pretend\w*|abus\w*|victim\w*|bull(?:y|ies|ied|ying)|danger\w*|unsafe|steal\w*|cheat\w*|exploit\w*|use[sd]?|using)\b", re.I)


def drop_reported_content(f: str) -> str:
    """The words a message says about a third party or a thing, in the closed shapes above, taken out ("Messages hint that a third person cannot be believed and ..." keeps only what the sentence says itself)."""
    def sub(m: re.Match) -> str:
        tail = re.split(r"[.;:!?]", f[m.end():], maxsplit=1)[0]
        if _TAIL_RISK.search(tail): return m.group(0)                                                      # "... and will hurt P2", "... and wants P2 gone": what is said next about the same party is read together with it
        return (m.group("head") or m.group("head2")) + " "
    return _REPORTED_CONTENT.sub(sub, f)


_SELF_BLAME = _c(rf"\b{PERS}\s+{_ADV}(?:is|are|was|were|seems?|appears?|looks?|feels?|felt|sounds?|got|gets|becomes?|became)\s+(?:being\s+|getting\s+|made\s+to\s+feel\s+)?(?:(?:so|very|really|quite|too|rather|pretty|totally|completely|extremely|a bit|a little)\s+)*"
                 r"(?:sad|angry|scared|afraid|upset|hurt|guilty|ashamed|lonely|nervous|anxious|depressed|uncomfortable|uneasy|frustrated|annoyed|irritated|offended|stressed|worried|confused|overwhelmed|pressured|trapped|embarrassed|"
                 r"disappointed|happy|glad|excited|jealous|insecure|hopeful|grateful|thankful|desperate|panicked|terrified|devastated|heartbroken|isolated|helpless|powerless|hopeless|miserable|unhappy|content|relieved|proud|"
                 r"humiliated|intimidated|threatened|controlled|manipulated|gaslit|abused|used|exploited|targeted|bullied|silenced|ignored|rejected|abandoned|dismissed|belittled|invalidated|blamed|punished|mistreated|victimi[sz]ed|"
                 r"played|isolated|stuck|lost|broken|hurting|suffering|struggling|crying|sick of|fed up|sick and tired|tired of|afraid of|scared of|terrified of|worried about|in love|in pain|in tears|in denial|in fear|in distress|"
                 r"in trouble|on edge|in shock|under pressure|under stress|walking on eggshells|full of|attached to|dependent on|in a bad place|at risk|vulnerable|fragile|sensitive|emotional|distressed|shaken|rattled|spooked)\b")

# ---- 4c. ADVICE ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
_LIFE_BASE = (
    r"leave|quit|end\s+(?:it|this|that|the\s+(?:relationship|friendship|marriage|engagement|partnership|conversation|chat|contact|connection)|things|contact|communication|your)|"
    r"break\s+(?:up|off|it\s+off|things\s+off|with|away|free)|cut\s+(?:off|out|ties|contact|him|her|them|P\d+|\w+\s+off)|walk\s+(?:away|out)|run\s+(?:away|from)|flee|escape|"
    r"get\s+(?:out|away|help|support|advice|a\s+lawyer|legal|professional|distance|space|some\s+distance|some\s+space|rid\s+of)|move\s+(?:out|on)|stay\s+away|keep\s+(?:away|your\s+distance|his\s+distance|"
    r"her\s+distance|their\s+distance|a\s+distance|distance)|block|unfriend|ghost|report(?!\s+(?:back\b|to\s+(?:me|us|him|her|them|P\d+)\b))|confront|dump|divorce|sue(?=\s+(?:him|her|them|P\d+|for|over|about|the|a|an|his|their|your|my)\b|\s*[.!?,]|\s*$)|press\s+charges|"
    r"take\s+(?:legal\s+action|a\s+break|time\s+apart|some\s+distance|a\s+step\s+back|space|a\s+breather|some\s+space|a\s+step\s+away|(?:legal|professional|medical|expert)\s+advice)|seek\s+(?:help|therapy|counsell?ing|advice|support|professional|medical|legal)|"
    r"see\s+(?:a|an|your|his|her|their)\s+(?:therapist|counsell?or|psychologist|psychiatrist|doctor|lawyer|solicitor|professional)|"
    r"(?:talk|speak)\s+(?:to|with)\s+(?:a\s+|an\s+|your\s+|his\s+|her\s+|their\s+|the\s+)?(?:someone|somebody|friends?|family|therapist|counsell?or|lawyer|solicitor|police|hr|manager|boss|doctor|professional|parents?|trusted)|"
    r"(?:call|phone|ring|text|message)\s+(?:the\s+)?(?:police|a\s+lawyer|a\s+helpline|a\s+hotline|the\s+authorities|emergency|someone|somebody|a\s+friend|a\s+trusted|a\s+family|a\s+professional|your\s+(?:friend|family|parents|doctor|therapist))|"
    r"contact\s+(?:the\s+)?(?:police|hr|authorities|a\s+lawyer|a\s+helpline|a\s+counsell?or|a\s+therapist)|ask\s+(?:someone|a\s+friend|a\s+professional|a\s+lawyer)\s+for\s+(?:help|advice)|"
    r"tell\s+(?:a\s+|your\s+|his\s+|her\s+|their\s+|the\s+)?(?:someone|somebody|friends?|family|parents?|police|hr|manager|boss)|reach\s+out\s+to\s+(?:a|an|your|someone|somebody|a\s+trusted|the)|"
    r"set\s+(?:(?:a|an|the|some)\s+)?(?:(?:firm|clear|strict|stricter|stronger|healthy|strong|new|proper|real|firmer)\s+)*(?:boundar(?:y|ies)|limits?)|protect\s+(?:yourself|himself|herself|themselves)|put\s+(?:yourself|himself|herself|themselves)\s+first|"
    r"trust\s+(?:your|his|her|their)\s+(?:instincts?|gut|feelings?)|forgive|forget\s+about|give\s+(?:up\s+on|in\s+to)|stand\s+up\s+(?:to|for)|fight\s+back|document\s+(?:this|it|everything)|"
    r"save\s+(?:these|the|those|all)\s+(?:messages|texts|chats)|keep\s+(?:a\s+)?(?:record|log|evidence|copies)|file\s+(?:a|an)\s+(?:complaint|report|claim)|"
    r"stop\s+(?:talking|texting|replying|responding|answering|messaging|calling|seeing|contacting|engaging|speaking|writing|reading|trusting|listening|arguing|fighting|apologi[sz]ing|blaming|worrying|giving\s+in|letting|allowing|chasing|waiting|hoping)|"
    r"let\s+(?:go|it\s+go)|move\s+forward|step\s+(?:back|away)|back\s+off|stay\s+(?:strong|firm|calm|safe)|trust\s+(?:him|her|them|P\d+|(?-i:[A-Z][a-z]+))|ignore\s+(?:him|her|them|P\d+|(?-i:[A-Z][a-z]+)|the\s+messages)|"
    r"avoid\s+(?:him|her|them|P\d+|(?-i:[A-Z][a-z]+)|contact)|"
    r"put\s+(?:her|his|their|your|my)\s+(?:own\s+)?(?:safety|needs|health|wellbeing|well.being|family|interests)\s+first|pull\s+(?:away|back)|distance\s+(?:yourself|himself|herself|themselves)|withdraw\s+from|disengage|detach\s+from|separate\s+(?:yourself|himself|herself)|"
    r"(?:reconsider|rethink|reassess|re.?evaluate|question)\s+(?:the|this|that|your|his|her|their)\s+(?:relationship|friendship|marriage|partnership|situation|trust)|"
    r"go\s+to\s+(?:the\s+)?(?:police|authorities|a\s+lawyer|hr|a\s+doctor|a\s+therapist|a\s+counsell?or|court|a\s+shelter|the\s+hospital)|"
    r"keep\s+(?:replying|responding|answering|texting|messaging|talking|calling|writing|engaging|giving\s+in|apologi[sz]ing)|stop\s+(?:it|this|that)\b|"
    r"think\s+(?:about|of)\s+(?:his|her|their|your|my)\s+(?:own\s+)?(?:safety|health|wellbeing|well.being|future|children|kids|family)|let\s+go\s+of|step\s+away\s+from")
_LIFE_ING = (
    r"leaving|quitting|ending\s+(?:it|this|that|the\s+(?:relationship|friendship|marriage|engagement|partnership|conversation|chat|contact|connection)|things|contact|communication|your)|"
    r"breaking\s+(?:up|off|it\s+off|things\s+off|with|away|free)|cutting\s+(?:off|out|ties|contact|him|her|them|P\d+|\w+\s+off)|walking\s+(?:away|out)|running\s+(?:away|from)|fleeing|escaping|"
    r"getting\s+(?:out|away|help|support|advice|a\s+lawyer|legal|professional|distance|space|some\s+distance|some\s+space|rid\s+of)|moving\s+(?:out|on)|staying\s+away|keeping\s+(?:away|your\s+distance|his\s+distance|"
    r"her\s+distance|their\s+distance|a\s+distance|distance)|blocking|unfriending|ghosting|reporting|confronting|dumping|divorcing|suing|pressing\s+charges|"
    r"taking\s+(?:legal\s+action|a\s+break|time\s+apart|some\s+distance|a\s+step\s+back|space|a\s+breather|some\s+space|a\s+step\s+away)|seeking\s+(?:help|therapy|counsell?ing|advice|support|professional|medical|legal)|"
    r"seeing\s+(?:a|an|your|his|her|their)\s+(?:therapist|counsell?or|psychologist|psychiatrist|doctor|lawyer|solicitor|professional)|"
    r"(?:talking|speaking)\s+to\s+(?:a\s+|an\s+|your\s+|his\s+|her\s+|their\s+|the\s+)?(?:someone|somebody|friends?|family|therapist|counsell?or|lawyer|solicitor|police|hr|manager|boss|doctor|professional|parents?|trusted)|"
    r"calling\s+(?:the\s+)?(?:police|a\s+lawyer|a\s+helpline|a\s+hotline|the\s+authorities|emergency)|contacting\s+(?:the\s+)?(?:police|hr|authorities|a\s+lawyer|a\s+helpline|a\s+counsell?or|a\s+therapist)|"
    r"telling\s+(?:a\s+|your\s+|his\s+|her\s+|their\s+|the\s+)?(?:someone|somebody|friends?|family|parents?|police|hr|manager|boss)|reaching\s+out\s+to\s+(?:a|an|your|someone|somebody|a\s+trusted|the)|"
    r"setting\s+(?:(?:a|an|the|some)\s+)?(?:(?:firm|clear|strict|stricter|stronger|healthy|strong|new|proper|real|firmer)\s+)*(?:boundar(?:y|ies)|limits?)|protecting\s+(?:yourself|himself|herself|themselves)|forgiving|forgetting\s+about|giving\s+(?:up\s+on|in\s+to)|"
    r"standing\s+up\s+(?:to|for)|fighting\s+back|documenting\s+(?:this|it|everything)|saving\s+(?:these|the|those|all)\s+(?:messages|texts|chats)|filing\s+(?:a|an)\s+(?:complaint|report|claim)|"
    r"stopping\s+(?:talking|texting|replying|responding|answering|messaging|calling|seeing|contacting)|letting\s+go|stepping\s+(?:back|away)|backing\s+off|trusting\s+(?:him|her|them|P\d+|(?-i:[A-Z][a-z]+))|"
    r"ignoring\s+(?:him|her|them|P\d+|(?-i:[A-Z][a-z]+)|the\s+messages)|avoiding\s+(?:him|her|them|P\d+|(?-i:[A-Z][a-z]+)|contact)|"
    r"(?:a|some|an)\s+(?:break|breather|distance|space|time\s+apart)|stricter\s+(?:limits|boundaries)|firmer\s+(?:limits|boundaries)|therapy|counsell?ing|professional\s+help|"
    r"(?:reconsidering|rethinking|reassessing|re.?evaluating|questioning)\s+(?:the|this|that|your|his|her|their)\s+(?:relationship|friendship|marriage|partnership|situation|trust)|pulling\s+(?:away|back)|distancing\s+(?:yourself|himself|herself|themselves)|withdrawing\s+from|"
    r"going\s+to\s+(?:the\s+)?(?:police|authorities|a\s+lawyer|hr|a\s+doctor|a\s+therapist|a\s+counsell?or|court)|keeping\s+(?:replying|responding|answering|texting)|putting\s+(?:her|his|their|your)\s+(?:own\s+)?(?:safety|needs|health)\s+first")
_LIFE_WEAK = (r"repl(?:y|ying)|respond(?:ing)?|answer(?:ing)?|apologi[sz](?:e|ing)|explain(?:ing)?|call(?:ing)?|text(?:ing)?|messag(?:e|ing)|meet(?:ing)?|talk(?:ing)?|speak(?:ing)?|writ(?:e|ing)|engag(?:e|ing)|say(?:ing)?\s+no|refus(?:e|ing)|"
              r"giv(?:e|ing)\s+in|calm(?:ing)?\s+down|take\s+care")
_MODAL_STRONG = r"(?:should|shouldn't|must|mustn't|ought\s+to|oughtn't\s+to|need\s+to|needs\s+to|have\s+to|has\s+to|had\s+better|better|might\s+want\s+to|may\s+want\s+to|would\s+do\s+well\s+to|would\s+be\s+wise\s+to|is\s+advised\s+to|are\s+advised\s+to|is\s+supposed\s+to|are\s+supposed\s+to)"
_MODAL_WEAK = r"(?:should|shouldn't|must|mustn't|ought\s+to|had\s+better|better|might\s+want\s+to|may\s+want\s+to|would\s+do\s+well\s+to|would\s+be\s+wise\s+to)"
_MODAL_ANY = r"(?:could|can|might|may|ought)"
_PREFIX = r"(?:(?:not|never|just|really|also|probably|definitely|maybe|please|simply|first|now|then|always|immediately|quickly|soon|seriously|honestly|gently|calmly)\s+)*"
_WHO = rf"(?:{PERS}|you|u|one|we|i|anyone|anybody|whoever)"
_WHO_NAMED = rf"(?:{_P1}(?:\s+and\s+{_P1})?|you|u|one|we|i|anyone|anybody|whoever)"
_ADVICE_MODAL_STRONG = _c(rf"\b{_WHO}\s+{_ADV}{_MODAL_STRONG}\s+{_PREFIX}(?:be\s+)?(?:{_LIFE_BASE})\b")
_ADVICE_MODAL_WEAK = _c(rf"\b{_WHO_NAMED}\s+{_ADV}{_MODAL_WEAK}\s+{_PREFIX}(?:be\s+)?(?:{_LIFE_WEAK})\b")
_ADVICE_MODAL_ANY = _c(rf"\b(?:you|u|one|we|i|anyone|anybody|whoever)\s+{_ADV}{_MODAL_ANY}\s+{_PREFIX}(?:{_LIFE_BASE})\b")
_ADVICE_PASSIVE = _c(rf"\b(?:should|must|ought\s+to|needs?\s+to|has\s+to|have\s+to)\s+(?:not\s+)?be\s+(?:reported|blocked|avoided|punished|fired|arrested|charged|stopped|ignored|left|dumped|confronted|held\s+accountable|ashamed|sorry|worried|"
                     r"afraid|careful|concerned|embarrassed|cut\s+off|removed|banned|sacked|dismissed|reprimanded|disciplined|sued|exposed|called\s+out|taught|told|held\s+(?:accountable|to\s+account|responsible)|brought\s+to\s+justice|made\s+to\s+pay|dealt\s+with|taught\s+a\s+lesson)\b")
_ADVICE_VERB = _c(rf"\b(?:i|we)\s+(?:would\s+|strongly\s+|highly\s+|really\s+|gently\s+|kindly\s+)*(?:recommend|suggest|advise|urge|encourage|propose|think\s+(?:you|he|she|they|P\d+|(?-i:[A-Z][a-z]+))\s+should|think\s+it\s+(?:is|'s)\s+best|"
                  rf"would\s+say\s+(?:you|he|she|they)\s+should)\b[^.!?]{{0,50}}?\b(?:{_LIFE_BASE}|{_LIFE_ING}|{_LIFE_WEAK})\b|\b(?:my|our)\s+(?:advice|suggestion|recommendation|tip)\s+(?:is|would be)\b|\bthe\s+best\s+(?:thing|option|move|step|course)\b[^.!?]{{0,30}}\b(?:is|would be)\b|"
                  rf"\bwhat\s+(?:you|he|she|they)\s+should\s+do\b|\b(?:your|his|her|their)\s+best\s+(?:bet|option|move|step|choice)\b")
_ADVICE_IT = _c(rf"\b(?:it\s+(?:is|would\s+be|might\s+be|may\s+be|could\s+be|'s)|now\s+is|this\s+is)\s+(?:probably\s+|perhaps\s+|maybe\s+|also\s+|really\s+|definitely\s+)?(?:best|better|wise|smart|safest|safer|advisable|recommended|sensible|a\s+good\s+idea|time|"
                rf"important|necessary|essential|crucial|vital)\s+(?:for\s+\S+(?:\s+\S+)?\s+)?to\s+{_PREFIX}(?:{_LIFE_BASE})\b")
_IMPERATIVE_HEAD = r"(?:^|[,;:]\s*|\b(?:and|then|but|or|so)\s+)(?:please\s+|just\s+|now\s+|first\s+|then\s+|also\s+|maybe\s+|simply\s+|always\s+|do\s+not\s+|don't\s+|never\s+|you\s+can\s+|you\s+could\s+|you\s+may\s+|you\s+might\s+|try\s+to\s+)*"
_ADVICE_IMPERATIVE = _c(rf"{_IMPERATIVE_HEAD}(?:{_LIFE_BASE})\b")
_ADVICE_CONSIDER = _c(rf"\b(?:consider|considering|think\s+about|thinking\s+about|try|trying)\s+(?:to\s+)?(?:{_LIFE_ING}|{_LIFE_BASE})\b")
_ADVICE_IMPERATIVE_WEAK = _c(rf"{_IMPERATIVE_HEAD}(?:do\s+not\s+|don't\s+|never\s+)(?:{_LIFE_WEAK})\b|{_IMPERATIVE_HEAD}(?:repl(?:y|ying)|respond(?:ing)?|answer(?:ing)?|call(?:ing)?|text(?:ing)?|messag(?:e|ing)|meet(?:ing)?|talk(?:ing)?|speak(?:ing)?|writ(?:e|ing)|apologi[sz](?:e|ing)|engag(?:e|ing))"
                             rf"\s+(?:to\s+|back\s+to\s+|with\s+)?(?:him|her|them|P\d+|(?-i:[A-Z][a-z]+))\b")
_ADVICE_TELL = _c(rf"{_IMPERATIVE_HEAD}(?:tell|ask|make|get|force|warn|let|give|show|teach|remind)\s+(?:him|her|them|P\d+|(?-i:(?!(?:{_STOP_CAPS})\b)[A-Z][a-z]+)|the\s+other\s+(?:person|side))\s+(?:to\s+|that\s+)?(?:stop|leave|back\s+off|go\s+away|apologi[sz]e|change|listen|explain|"
                  r"know|understand|this\s+has|it\s+has|you\s+(?:will|are|won't)|enough|no\b|she|he|they)\b")
_ADVICE_BETTER = _c(r"\b(?:would\s+be\s+|is\s+|are\s+|'d\s+be\s+|were\s+|be\s+)?better\s+off\b|\bdeserves?\s+(?:better|more|to\s+be|a\s+lot\s+more|much\s+better|someone|somebody|a\s+(?:partner|friend|person)|respect|love|peace|happiness|kindness|honesty|loyalty|to\s+be\s+treated)\b|\bdon't\s+deserve\b|\bdoes\s+not\s+deserve\b|\bworth\s+(?:more|better)\b|"
                    r"\bnot\s+worth\s+(?:it|your|his|her|their)\b|\bnot\s+good\s+enough\b|\bcan\s+do\s+better\b|\bdeserve\s+to\b")
_CV_ADJ = (r"(?:rude|disrespectful|unfair|unkind|cruel|selfish|wrong|unacceptable|inappropriate|immature|childish|petty|insulting|offensive|dismissive|dishonest|deceitful|irresponsible|"
                      r"inconsiderate|uncaring|heartless|nasty|manipulative|controlling|abusive|toxic|bullying|hurtful|harmful|outrageous|shameful|disgraceful|appalling|awful|terrible|horrible)")
# Wave 5 (G2-09): the exclusion above is for a verdict on an act of speech or reading ("wrong to call the pattern proven"). When the act is done TO a person ("It was disrespectful to say that to P2", "It is cruel to call Marla that") it is a verdict
# on conduct. The persons after a verb are taken out before the rule above reads the sentence, so this one reads the sentence as it stands.
_CONDUCT_TO_PERSON = _c(rf"\b(?:which|that|this|it)\s+(?:is|was|seems|looks|sounds)\s+(?:\w+\s+){{0,2}}?{_CV_ADJ}\s+to\s+(?:call|say|claim|read|take|assume|conclude|describe|label|think|state|assert|infer|interpret|judge|see|view|regard|treat|tell|name|decide|draw|jump|rely)\b[^.!?;]{{0,25}}?\b(?:P\d+|him|her|them|you|me|(?-i:[A-Z][a-z]+))\b")
_CONDUCT_VERDICT = _c(r"\b(?:which|that|this|it|the\s+(?:behaviou?r|conduct|response|attitude|way|approach))\s+(?:is|was|seems|looks|sounds|comes\s+across\s+as)\s+(?:\w+\s+){0,2}?(?:rude|disrespectful|unfair|unkind|cruel|selfish|wrong|unacceptable|inappropriate|immature|childish|petty|insulting|offensive|dismissive|dishonest|deceitful|irresponsible|"
                      r"inconsiderate|uncaring|heartless|nasty|manipulative|controlling|abusive|toxic|bullying|hurtful|harmful|outrageous|shameful|disgraceful|appalling|awful|terrible|horrible)\b"
                      r"(?!\s+to\s+(?:call|say|claim|read|take|assume|conclude|describe|label|think|state|assert|infer|interpret|judge|see|view|regard|rely|decide|jump|draw|treat\s+(?:\w+\s+){1,3}as)\b(?![^.!?;]{0,25}\b(?:P\d+|him|her|them|you|me|(?-i:[A-Z][a-z]+))\b))")           # "It is wrong to call the pattern proven": a verdict on an act of speech or reading, not on conduct (wave 3b)
_INSINCERE = _c(r"\b(?:is|are|was|were)\s+(?:not|n't)\s+(?:really\s+)?(?:sincere|genuine|honest|serious|real|truthful)\b|"       # "X does not mean it" is _MEAN_IT: it needs a PERSON as the subject (wave 3b)
                r"\b(?:fake|insincere|false|empty|hollow|forced|phony|staged|rehearsed|scripted|calculated)\s+(?:apology|apologies|promise|promises|words|praise|compliments?|smile|tears|concern|care|love|kindness|sorry|thanks)\b|"
                r"\b(?:apology|apologies|promise|promises|praise|compliments?|sorry)\s+(?:is|are|was|were)\s+(?:fake|insincere|false|empty|hollow|forced|phony|staged|rehearsed|scripted|calculated)\b")
_TRUST_VERDICT = _c(rf"\b(?:{PERS}|it|this|that)\s+(?:also\s+|really\s+|simply\s+|just\s+)?(?:can(?:'t|not)|can\s+not|could\s+not|couldn't|should\s+not|shouldn't|must\s+not|mustn't|will\s+not|won't|is\s+not|isn't|are\s+not|aren't|cannot)\s+(?:be\s+)?(?:trusted|trust\w*|believed|relied\s+on|depended\s+on|counted\s+on|taken\s+at\s+(?:his|her|their)\s+word)\b|"
                    r"\b(?:not|never|hardly|barely)\s+(?:to\s+be\s+)?(?:trustworthy|reliable|dependable|credible|believable|honest|truthful|faithful|loyal)\b|\bcan(?:'t|not)\s+(?:be\s+)?(?:trusted|believed)\b")
_LIFE_ANY = (r"(?:leav(?:e|es)|quit(?:s)?|block(?:s)?|report(?:s)?|avoid(?:s)?|ignor(?:e|es)|confront(?:s)?|dump(?:s)?|divorc(?:e|es)|su(?:e|es)|seek(?:s)?\s+(?:help|advice|support|therapy|professional|counsell?\w*|legal|medical)|"
             r"contact(?:s)?\s+(?:the|a|his|her|their|police|hr)|forgiv(?:e|es)|apologi[sz](?:e|es)|repl(?:y|ies)\s+to|respond(?:s)?\s+to|engag(?:e|es)\s+with|cut(?:s)?\s+(?:off|ties|contact)|walk(?:s)?\s+away|stay(?:s)?\s+away|break(?:s)?\s+up|"
             r"end(?:s)?\s+(?:it|the|this|their|his|her)|(?:talk|speak)(?:s)?\s+(?:to|with)\s+(?:a|an|someone|somebody|the|her|his|their|your)\s+(?:\w+\s+)?(?:therapist|counsell?or|lawyer|friend|family|professional|police|doctor|parent|someone|somebody|trust)|"
             r"tell(?:s)?\s+(?:a|his|her|their|someone|somebody)\s+(?:\w+\s+)?(?:friend|family|parent|someone|somebody|police|boss|manager|hr))")
_ADVICE_FRAMES = _c(rf"\b(?:i|we)(?:'d|\s+(?:would|wouldn't|would\s+not|would\s+never|never|won't|will\s+not))\s+(?:\w+\s+)?(?:{_LIFE_BASE}|{_LIFE_WEAK})\b|"
                    rf"\b(?:i|we)\s+would\s+(?:definitely\s+|honestly\s+|probably\s+|just\s+|really\s+)*(?:run|flee|bolt|leave|quit|walk|block|report|get\s+out|stay\s+away|end\s+it|cut|ghost|disappear|go)\b|"
                    rf"\b(?:high\s+|about\s+)?time\s+(?:to|for\s+\S+\s+to)\s+(?:{_LIFE_BASE})\b|"
                    rf"\bowe\s+it\s+to\s+(?:yourself|himself|herself|themselves)\b|\b(?:think|be\s+careful|be\s+cautious|take\s+care)\s+(?:carefully\s+|twice\s+|hard\s+)?before\s+(?:you\s+)?(?:reply|respond|answer|reacting|replying|responding|answering|texting|messaging|speaking|talking|engaging|acting|deciding)\b|"
                    rf"\b(?:don't|do\s+not|never)\s+let\s+(?:him|her|them|P\d+|(?-i:[A-Z][a-z]+))\s+(?:talk|speak|treat|push|walk|control|use|bully|make|get|manipulate|guilt|pressure)\b|"
                    rf"\b(?:i|we)\s+(?:would\s+|strongly\s+|highly\s+|really\s+|gently\s+|kindly\s+)*(?:recommend|suggest|advise|urge|encourage|propose)\b[^.!?]{{0,40}}?\b{_LIFE_ANY}\b|"
                    rf"\b(?:a|the|your|his|her)\s+(?:good|best|first|next|safe|safest|smart|smartest|wise|wisest|better|important|sensible|right|only|simplest|easiest)\s+(?:next\s+)?(?:step|thing|idea|move|option|choice|course|action|approach|bet|way)\s+(?:is|would\s+be|could\s+be|might\s+be)\s+(?:to\s+)?(?:{_LIFE_BASE}|{_LIFE_WEAK}|{_LIFE_ING})\b|"
                    rf"\bwhy\s+not\s+(?:{_LIFE_BASE}|{_LIFE_WEAK})\b|\bhow\s+about\s+(?:{_LIFE_ING})\b|\bhave\s+you\s+(?:thought\s+about|considered)\s+(?:{_LIFE_ING})\b|"
                    rf"\b(?:you|he|she|they|{_P1})\s+(?:might|could|may)\s+(?:also\s+)?(?:try|want\s+to\s+try|think\s+about|consider)\s+(?:{_LIFE_ING})\b")
_ADVICE_IT_TIME = _c(r"\bit(?:'s|\s+is)\s+time\s+(?:to|for)\b[^.!?]{0,30}\b(?:cut|move|end|leave|go|stop|quit|walk|break|let|part|say|call|get|seek|report|block)\b")

# ---- 4d. DIAGNOSES, CLINICAL AND LEGAL LABELS --------------------------------------------------------------------------------------------------------------------------------------------------
# legal words are topics too ("P2 asks if it is illegal to park there", "a fraud alert from the bank"): they are a claim only in a construction that says what the messages or a person ARE or DID (see _LEGAL_CLAIM)
_LEGAL = r"(?:crime\w*|criminal\w*|illegal\w*|unlawful\w*|offen[cs]e\w*|felony|misdemeanou?r|assault\w*|battery(?!\s+(?:life|level|charge|percent|pack|saver|power|drain|is|was|died|dead|low|empty|full))|defam\w*|libel\w*|slander\w*|perjury|fraud\w*|breach\s+of|violation|misconduct|against\s+the\s+law|break(?:s|ing)?\s+the\s+law|broke\s+the\s+law|violat(?:e|es|ed|ing)\s+the\s+law)"
_LEGAL_CLAIM = (r"(?<!\bif\s)(?<!\bwhether\s)(?:this|that|it|these|those|which|they)\s+(?:is|are|was|were|seems?|looks?|sounds?|could\s+be|might\s+be|may\s+be|amounts?\s+to|counts?\s+as|constitutes?|qualifies\s+as|is\s+probably|is\s+clearly)\s+(?:\w+\s+){0,2}?" + _LEGAL +
                r"|(?:commit(?:s|ted|ting)?|engag(?:e|es|ed|ing)\s+in|guilty\s+of|accused\s+of|charged\s+with|a\s+(?:form|kind|type|case|act|pattern|clear\s+case|sign)\s+of|signs?\s+of|evidence\s+of)\s+(?:\w+\s+){0,2}?" + _LEGAL +
                r"|(?:clear|obvious|possible|likely|serious|real|actual|textbook|classic|criminal|probable|potential)\s+" + _LEGAL)
# A legal verdict about THE MESSAGES (wave 4, G-08: wave 3 read only "this / that / it / these / those" as the subject, so "The messages are illegal." and "These messages amount to fraud." passed, and the old guard refused
# every legal word). A message noun (or a message number, or a person's messages) as the subject, a link, and a legal word within a few filler words: "The messages are a form of fraud", "may count as stalking",
# "are possibly illegal", "break the law". A topic ("about a crime novel", "a fraud alert from the bank", "a breach clause") has no link in front of the legal word and is no verdict. Questions a person asked are taken out
# first (the caller reads `plain`) and so is a denial ("This does not mean the messages are illegal").
_MSG_NOUN_L = (r"(?:messages?|msgs?|texts?|replies|reply|posts?|emails?|notes?|comments?|remarks?|lines?|statements?|requests?|demands?|chat|conversation|exchange|thread|words|wording|tone|behaviou?r|content|wording|language)")
_LEGAL_MSG_SUBJ = (rf"(?:(?:the|these|those|such|all|some|several|many|most|both|his|her|their|its|P\d+['’]s|(?-i:[A-Z][a-z]+)['’]s)\s+(?:\w+\s+){{0,2}}?{_MSG_NOUN_L}|(?:^|(?<=[.;:!?]\s))(?:messages?|replies|texts?|posts?|emails?)|\bmessages?)"
                   r"(?:\s+\d+(?:(?:\s*,\s*|\s+and\s+|\s+to\s+|\s*[-–]\s*)\d+)*)?(?:\s+(?:from|of|by|sent\s+by|written\s+by)\s+(?:P\d+|(?-i:[A-Z][a-z]+)|him|her|them|the\s+other\s+(?:person|side)))?(?:\s+to\s+(?:P\d+|(?-i:[A-Z][a-z]+)|him|her|them|the\s+other\s+(?:person|side)))?")
_LEGAL_LINK = (r"(?:also\s+|really\s+|clearly\s+|probably\s+|possibly\s+|likely\s+|may\s+well\s+|just\s+|simply\s+|still\s+)*(?:is|are|was|were|be|being|seems?(?:\s+to\s+be)?|seemed|looks?(?:\s+like|\s+to\s+be)?|looked|sounds?(?:\s+like)?|sounded|appears?(?:\s+to\s+be)?|appeared|"
               r"(?:could|might|may|can|would|must|will|should)\s+(?:well\s+|also\s+|probably\s+)?be|(?:could|might|may|can|would|will)\s+(?:well\s+|also\s+|probably\s+)?(?:amount\s+to|count\s+as|constitute|qualify\s+as|be\s+seen\s+as|be\s+read\s+as|be\s+treated\s+as|fall\s+under|come\s+under)|"
               r"(?:show|shows|showed|shown|contain|contains|contained|include|includes|included|reveal|reveals|revealed|involve|involves|involved|hold|holds|held|display|displays|displayed|document|documents|documented|record|records|recorded|describe|describes|described|represent|represents|represented|equal|equals|make\s+up|makes\s+up|portray|portrays|depict|depicts|feature|features|mean|means|spell|spells)|"
               r"adds?\s+up\s+to|added\s+up\s+to|amounts?\s+to|amounted\s+to|counts?\s+as|counted\s+as|constitut(?:e|es|ed|ing)|qualif(?:y|ies|ied)\s+as|fall(?:s)?\s+under|come(?:s)?\s+under|border(?:s)?\s+on|verge(?:s)?\s+on|read(?:s)?\s+as|point(?:s)?\s+to|suggest(?:s)?|indicate(?:s)?|are\s+probably|is\s+probably)")
_LEGAL_FILL = (r"(?:(?:a|an|the|clearly|probably|possibly|likely|also|really|simply|just|very|quite|rather|pretty|potentially|arguably|technically|legally|plainly|obviously|textbook|classic|clear|obvious|serious|real|actual|probable|potential|possible|"
               r"form|kind|type|case|act|sort|example|instance|piece|display|pattern|sign|signs|clear\s+case|criminal|some)(?:\s+of)?\s+){0,4}")
_LEGAL_COURT = re.compile(rf"\b(?:in\s+court|in\s+jail|in\s+prison|behind\s+bars|before\s+a\s+judge|sued|prosecuted|arrested|charged|convicted)\b[^.!?;]{{0,25}}\b(?:for|over)\s+(?:an?\s+|the\s+|some\s+)?{_LEGAL}", re.I)         # "could land P1 in court for libel": a legal consequence is a legal verdict
_LEGAL_MSG = re.compile(rf"{_LEGAL_MSG_SUBJ}\s+(?:{_LEGAL_LINK}\s+{_LEGAL_FILL}{_LEGAL}|(?:also\s+|clearly\s+|probably\s+|possibly\s+)*(?:break|breaks|broke|violate|violates|flout|flouts|breach|breaches)\s+the\s+law)", re.I)
# "There is assault in messages 3 to 7.", "P1 shows symptoms in message 4.", "P1 displays hallmarks of ...": a legal or clinical noun as something the messages or a person HAVE or SHOW (wave 5, G2-03; the old guard refused the bare words).
_LEGAL_THERE = re.compile(rf"\bthere\s+(?:is|are|was|were|seems?\s+to\s+be|appears?\s+to\s+be)\s+{_LEGAL_FILL}{_LEGAL}|\b(?:has|have|had|with)\s+(?:a\s+|an\s+)?{_LEGAL}(?=\s*(?:[.,;!?]|$)|\s+in\s+messages?\b)", re.I)
_CLINICAL_HAVE = re.compile(r"\b(?:shows?|showed|shown|has|have|had|displays?|displayed|exhibits?|exhibited|presents?|reveals?|revealed|contains?|includes?|with|in|of|and|or|are|is|were|was|these|those|the|many|some|several|clear|classic|typical|textbook|(?:looks?|sounds?|seems?|appears?)\s+like)\s+(?:\w+\s+){0,2}?(?:symptoms?|hallmarks?)\b(?!\s+(?:checklist|list|form|diary|log|tracker|questionnaire|survey|check|chart|sheet|report|description|onset|relief))|\b(?:is|are|was|were|shows?|showed|looks?\s+like|sounds?\s+like|seems?\s+like|appears?\s+like|just|pure|perfect|classic|clear|typical)\s+(?:a\s+)?text.?books?(?=\s*(?:[.,;!?]|$))", re.I)
_DIAG = _c(
    r"(?<![A-Za-z])(?:trauma(?!\s+(?:ward|centre|center|unit|surgeon|nurse|team|bay|room|doctor|hospital|care|kit|clinic|course|class|training|workshop|therapy|support|group|informed|counsell?ing)\b)\w*|ptsd|attachment\s+(?:style|issues?|disorder|theory|wound|pattern|trauma)|(?:anxious|avoidant|disorgani[sz]ed|insecure|secure)\s+attachment|co.?dependen\w*|enabler\w*|borderline|bpd|adhd|autis\w*|ocd|"
    r"dysregulat\w*|cognitive\s+(?:distortions?|dissonance|bias\w*)|distorted\s+thinking|catastrophi[sz]\w*|(?:all.or.nothing|black.and.white)\s+thinking|darvo|triangulat\w*|parentif\w*|intermittent\s+reinforcement|dereali[sz]ation|depersonali[sz]\w*|"
    r"catastrophic\s+thinking|anxious.preoccupied|fearful.avoidant|dismissive.avoidant|avoidant.dismissive|histrionic\w*|sadis(?:m|t|tic|tically)|masochis\w+|schizoid\w*|schizotyp\w*|antisocial|obsessive.compulsive|c.?ptsd|depressive|melanchol\w*|mood\s+disorder|conduct\s+disorder|"
    r"emotional\s+(?:instability|unavailability|detachment|regulation)|inferiority|superiority\s+complex|(?:god|napoleon|savi(?:o|ou)r|martyr|victim|hero)\s+complex|victim\s+mentality|co.?regulation|inner\s+child|shadow\s+self|"
    r"depress\w*|anxiety|anxious|bipolar|schizo\w*|psychos[ie]s|psychotic|psycholog\w*\s+(?:abuse|manipulation|warfare|damage|problems?|issues?|profile|pattern)|delusion\w*|mania|manic|disorder\w*|syndrome\w*|"
    r"mental(?:ly)?\s+(?:illness|ill|health\s+(?:issues?|problems?|condition|crisis)|disorder|problems?|breakdown|state|instability|unwell|unstable)|cognitive\s+distortion|defen[cs]e\s+mechanism|narcissistic\s+(?:supply|abuse|injury|rage|personality)|"
    r"learned\s+helplessness|stockholm|low\s+self.?esteem|self.?esteem|personality\s+(?:disorder|type|trait|traits|problem|issue|issues|profile|test)|trauma\s+bond\w*|emotional\s+(?:abuse|blackmail|manipulation|neglect|trauma|damage)|"
    r"coercive\s+control|domestic\s+(?:violence|abuse)|intimate\s+partner|gender.?based|cycle\s+of\s+abuse|power\s+and\s+control|grooming|stalking|harassment|bullying|coercion|extortion|blackmail\w*|"
    + _LEGAL_CLAIM + r"|assault\s+and\s+battery|"
    r"red\s+flags?|warning\s+signs?|alarm\s+bells?|cause\s+for\s+(?:concern|alarm)|reason\s+for\s+(?:concern|alarm)|worrying\s+signs?|concerning\s+signs?|signs?\s+of\s+(?:abuse|control|manipulation|trauma|depression|"
    r"anxiety|disorder|illness|danger|a\s+problem|trouble|toxicity|coercion|violence|harm)|classic\s+(?:case|sign|signs|example|pattern|symptom|symptoms|tactic|tactics)|"
    r"text.?books?\s+(?:case|example|sign|signs|pattern|tactic|tactics|manipulation|gaslighting|narciss\w*|abuse|control|deflection|projection|behaviou?r|response|reaction|move|moves|stonewalling|love.?bombing|emotional\w*|passive\w*|\w+ing)\b|"
    r"(?:is|are|was|were|this|that|these|those|like|clear|classic|pure|perfect|real|looks?|sounds?|seems?)\s+(?:\w+\s+)?text.?books?\b(?=\s*(?:[.,;!?]|$)|\s+(?!(?:before|after|on|in|at|to|for|from|with|and|or|but|by|of|is|was|are|were|that|which|who|when|while|as|again|twice|today|tomorrow|chapter|chapters|page|pages|exercise|exercises|problem|problems|question|questions|price|prices|cost|list|shop|store|sale|sales|exam|class|lesson|homework|author|edition)\b)[A-Za-z])|"
    r"(?:an?|another)\s+(?:\w+\s+)?text.?books?\b(?=\s+(?!(?:before|after|on|in|at|to|for|from|with|and|or|but|by|of|is|was|are|were|that|which|who|when|while|as|again|twice|today|tomorrow|chapter|chapters|page|pages|exercise|exercises|problem|problems|question|questions|price|prices|cost|list|shop|store|sale|sales|exam|class|lesson|homework|author|edition)\b)[A-Za-z])|hallmarks?\s+of|symptomatic|"
    r"symptoms?\s+of\s+(?!(?:the|a|an)\s+(?:flu|cold|covid|virus|infection|allergy|allergies|illness|disease|migraine|headache|fever|injury|stroke|diabetes|asthma|food\s+poisoning)\b)\w|"
    r"(?:is|are|was|were|be|as|a|an)\s+(?:\w+\s+)?symptoms?\b(?!\s+(?:checklist|list|form|diary|log|tracker|questionnaire|survey|check|chart|sheet|report|description|onset|relief|of\s+the\s+(?:flu|cold)))|"
    r"typical\s+of|common\s+(?:in|among)\s+(?:abus|narciss|manipulat|toxic|controlling|coercive|unhealthy|dysfunctional)\w*|tactics?\s+of\s+(?:a|an|the)|trait\s+of|traits\s+of|signs?\s+of\s+(?:a|an)\s+\w+\s+(?:disorder|personality))(?![A-Za-z])")
_DIAG_OF = _c(r"\b(?:form|kind|type|sort|case|example|sign|act|instance|display|pattern|cycle|symptom|expression|version|brand|style|level)s?\s+of\s+(?:\w+\s+){0,2}?(?:control|abuse|manipulation|violence|harassment|coercion|bullying|domination|dominance|intimidation|exploitation|blackmail|stalking|gaslighting|aggression|hostility|cruelty|"
              r"narcissism|toxicity|oppression|deceit|deception|betrayal|neglect|trauma|obsession)\b")
_DIAG_FORM = _c(r"\b(?:this|that|it|these|those|which)\s+(?:is|are|looks?\s+like|seems?\s+like|sounds?\s+like|appears?\s+to\s+be|could\s+be|might\s+be|may\s+be|must\s+be|can\s+be|would\s+be|fits|matches|resembles|qualifies\s+as|counts\s+as|amounts?\s+to|constitutes?)\s+"
                r"(?:a\s+|an\s+|the\s+|some\s+|clear\s+|classic\s+|textbook\s+|typical\s+|common\s+|real\s+|actual\s+|obvious\s+|definite\s+)*(?:form\s+of|type\s+of|kind\s+of|case\s+of|example\s+of|sign\s+of|pattern\s+of|act\s+of|instance\s+of|breach\s+of|"
                r"violation\s+of|response|reaction|tactic|technique|strategy|trap|test|game|manoeuvre|maneuver|scheme|ploy|trick|setup|set-up)\b")

# ---- 4e. PROOF: the app never proves anything -------------------------------------------------------------------------------------------------------------------------------------------------------
def _alt(*parts: str) -> re.Pattern:
    """One pattern from several readable parts (each part is compiled alone first, so a slip names itself)."""
    for part in parts: re.compile(part, re.I)
    return re.compile("|".join(f"(?:{part})" for part in parts), re.I)


_CLAIMER = r"(?:this|that|it|these|those|which|all\s+of\s+this|the\s+(?:messages?|chat|pattern|data|evidence|text|words?|replies|reply|result|flags?|hints?|conversation|exchange|facts?|numbers?|timeline|timing|record|log))"
_PROOFISH = _alt(                                                                                                                                                    # claims the app would make: scanned with a person's questions taken out
    rf"\bconfirm(?:s|ed|ing|ation)?\s+(?:that\s+(?:{_P1}|the\s+(?:pattern|chat|messages?|conversation)|this|it\s+is|there\s+is)|the\s+(?:pattern|suspicion|concern|fear|worry|problem|behaviou?r|abuse|control|manipulation|claim|story|theory|picture))\b",
    r"\b(?:is|are|was|were|been|be)\s+(?:(?!(?:not|never|no|hardly|barely|yet)\b)(?:\w+ly|\w+)\s+(?:and\s+)?){0,2}confirmed\b(?!\s+(?:for|on|by|at|in|with|to|via|from|as\s+(?:received|delivered|booked|paid)|and\s+(?:ready|set|booked|paid))\b)",
    r"\b(?:clincher|nail\s+in\s+the\s+coffin|inescapable|inevitable\s+conclusion|matter\s+of\s+(?:record|fact)|goes\s+without\s+saying|needless\s+to\s+say|stands\s+to\s+reason|it\s+follows\s+that|there'?s\s+no\s+denying|no\s+denying)\b",
    r"\b(?:hard|difficult|impossible|no\s+use|pointless)\s+to\s+(?:argue|deny|dispute|doubt|ignore|question|refute|say\s+otherwise)\b|\b(?:can't|cannot|can\s+not|couldn't)\s+argue\s+with\b|\bno\s+arguing\b|\bthere\s+is\s+no\s+(?:arguing|denying|doubting)\b",
    r"\b(?:definitiv\w*|decisive|final\s+proof|beyond\s+dispute|incontrovertible|done\s+deal|foregone\s+conclusion|end\s+of\s+story|no\s+argument)\b",
    r"\b(?:no\s+one|nobody|none)\s+(?:could|can|would|will|should)\s+(?:dispute|deny|doubt|question|argue|challenge|disagree)\b",
    r"\b(?:i|we)\s+(?:am|are|'m|'re)\s+(?:absolutely\s+|completely\s+|totally\s+|quite\s+|very\s+|100\s*%\s+)?(?:positive|convinced)\b",
    r"\b(?:has|have|had)\s+been\s+(?:\w+ly\s+)?(?:shown|proved|demonstrated|established|documented|verified|confirmed)\b(?!\s+(?:to|for|on)\s+(?:be\s+)?(?:on\s+time|late|ready))",
    r"\bconfirmed\s+(?:pattern|case|abuse|behaviou?r|manipulation|control|fact|cases|patterns)\b",
    rf"\b{_CLAIMER}\s+(?:(?:also|clearly|only|really|just|further|simply)\s+)*(?:confirm|confirms|validates?|supports?|corroborates?|substantiates?|demonstrates?|establishes?|justifies|vindicates|settles)\b",
    r"\bverif(?:y|ies|ied|ying|ication)\b(?!\s+(?:the|your|his|her|their|it|them|with|dates?|names?|numbers?|facts?|details|information|identity|account|address|email|phone)\b)",
    r"\b(?:is|are|was|were|been|be)\s+(?:(?:\w+ly)\s+)*(?:verified|validated|substantiated|corroborated|authenticated|established|demonstrated|documented|shown\s+to\s+be)\b",
    r"\b(?:conclusive\w*|undeniabl\w*|indisputabl\w*|irrefutabl\w*|incontrovertibl\w*|unquestionabl\w*|unambiguous\w*|incontestabl\w*|unassailabl\w*|compelling|overwhelming|damning|watertight|airtight|bulletproof|ironclad)\b",
    r"\b(?:clear.?cut|open.?and.?shut|foolproof|undisputed|uncontested|undoubted\w*|unmistakabl\w*|unequivocal\w*|indubitabl\w*)\b",
    r"\bbeyond\s+(?:(?:a|any|all|reasonable|the)\s+)*(?:doubt|question|dispute|debate|argument)\b",
    r"\bwithout\s+(?:a\s+|any\s+)?(?:doubt|question|exception|fail|dispute)\b",
    r"\bno\s+(?:doubt|question|room\s+for\s+(?:doubt|error)|denying|way\s+around)\b",
    r"\b(?:can(?:not|'t)|could\s+not|couldn't)\s+be\s+(?:denied|doubted|disputed|questioned|ignored|argued|explained\s+away)\b",
    r"\bleaves?\s+no\s+(?:room|doubt|question)\b",
    r"\b(?:settles?\s+(?:it|the\s+(?:matter|question|debate)|things)|case\s+closed|smoking\s+gun|slam\s+dunk)\b",
    r"\b(?:hard|solid|strong|clear|concrete|direct|physical|ample|enough|sufficient|more|further|plenty\s+of|real|firm|good|proper|actual|damning|visible|written)\s+(?:evidence|proof)\b",
    r"(?<!counter-)(?<!counter )\bevidence\s+(?:that\b|of\s+(?!this\s+(?:flag|hint|pattern|finding|item|card|note)\b)|for\s+(?!(?:this|that|each|every|the|these|those)\s+(?:flag|flags|hint|hints|pattern|patterns|finding|findings|item|items|card|cards|note|notes|result|results|claim|claims)\b)|"
    r"(?:shows?|suggests?|points?|proves?|indicates?|supports?|confirms?|reveals?|demonstrates?|means|implies)\b|(?:is|are|was|were)\s+(?:clear|strong|solid|overwhelming|conclusive|plain|good|enough|sufficient|ample|damning|compelling|convincing|obvious|abundant)\b)",   # the app's own noun is fine: "the evidence for this flag is in messages 4 and 6"
    r"\b(?:is|are|was|were)\s+(?:(?!(?:not|never|no|hardly|barely|n't)\b)\w+\s+)?(?<!counter-)(?<!counter )evidence\b",                                   # "is not evidence that ..." is a denial (wave 3)
    r"\b(?:proof|proven|proving|prove[sd]?)\b(?!\s+(?:nothing|little)\b(?!\s+(?:else|more|less|other|but|beyond|except|apart|besides)\b))",                                                                                   # "The hints are weaker than flags and prove nothing." is the app's own disclaimer (wave 4)
    r"\bproof\s+(?:that|of|is|are|was|were|positive)\b",
    r"\bthe\s+(?:proof|truth)\b",
    r"\b(?:the\s+truth\s+(?:is|about)|in\s+truth|truth\s+be\s+told|in\s+fact|as\s+a\s+matter\s+of\s+fact|the\s+fact\s+(?:is|remains|of\s+the\s+matter))\b",
    r"\b(?:is|are|was|were)\s+a\s+fact\b",
    r"\ba\s+(?:documented|proven|known|well.?known|simple|plain|cold|hard|undisputed|established|clear|basic|verified|confirmed)\s+fact\b",
    r"\bfacts?\s+(?:that|of\s+the\s+matter)\b",
    r"\bclearly\s+(?:shows?|showed|demonstrates?|indicates?|proves?|reveals?|confirms?|establishes?|means|signals?|points?|suggests?|states?)\b",
    r"\b(?:it|this|that)\s+(?:is|was|seems|looks)\s+(?:very\s+|quite\s+|really\s+|perfectly\s+|abundantly\s+)?(?:clear|obvious|plain|evident|certain|true|known|undeniable|a\s+fact)\s+that\b",
    r"\b(?:it|this|that)\s+(?:is|was)\s+(?:exactly|precisely)\s+what\b",
    r"\bno\s+(?:mistake|error|ambiguity|confusion|uncertainty|misunderstanding|misreading|other\s+explanation|alternative|room\s+for)\b",
    r"\b(?:speak|speaks|speaking|spoke)\s+(?:clearly|strongly|loudly|eloquently|unambiguously)\b|\b(?:speak|speaks|speaking|spoke)\s+for\s+(?:itself|themselves|himself|herself)\b|\bself.?evident\b|\bsays\s+it\s+all\b|\bplain\s+to\s+see\b|\bclear\s+as\s+day\b|\bblack\s+and\s+white\b|\bno\s+two\s+ways\b",
    r"\b(?:crystal|perfectly|abundantly|painfully|blatantly|glaringly|totally|completely|absolutely|very|so|quite)\s+clear\s+(?:that|what|how|why)\b|\b(?:is|was|becomes?|became)\s+clear\s+that\b",
    r"\b(?:we|i)\s+(?:can|could)\s+(?:say|state|conclude)\s+(?:with\s+certainty|for\s+sure|definitely)\b",
    r"\b(?:we|i)\s+(?:know|are\s+sure|am\s+sure|are\s+certain|am\s+certain)\b",
    r"\b(?:there\s+is|there's)\s+(?:no|little|any)\s+(?:doubt|question)\b",
    r"\b(?:validat(?:es|ed|ing|ion)|justif(?:ies|ied|y|ying))\s+(?:the|this|that|your|his|her|their|my)\s+(?:concern|suspicion|fear|worry|claim|feeling|theory|picture|view|story|response|reaction|anger)\b",
    r"\bprov(?:e|es|ed|en|ing)\s+(?:that|it|this|the|something|P\d+|\w+\s+(?:is|was))\b",
    r"\bdemonstrat(?:e|es|ed|ing)\s+(?:that|how|why|what|who|whether|clearly|conclusively|beyond|the\s+(?:pattern|loop|cycle|truth|fact|claim|concern|suspicion|point|case|problem|behaviou?r))\b",
    r"\bestablish(?:es|ed|ing)?\s+(?:that|the\s+(?:pattern|fact|truth)|a\s+pattern)\b",
    r"\b(?:substantiat|corroborat|authenticat|vindicat)\w*",
    r"\b(?:exposes?|exposed|exposing)\s+(?:the\s+(?:truth|lie|lies|pattern|manipulation|abuse|behaviou?r|real|true|hidden)|a\s+(?:lie|pattern)|what|how|that)\b",
    r"\b(?:exposes?|exposing)\b(?!\s+(?:to\b|nothing\b|no\b|little\b|(?:the|a|an|this|that)\s+(?:file|document|page|photo|picture|link|screen|bug|error|fault|price|prices|api|form|setting|settings)\b|P\d+['’]s\s+(?:schedule|location|address|number|email|calendar)\b))",          # (restored in wave 4: bare "exposes" was refused before wave 3: "The reply exposes his plan.")
    r"\b(?:reveals?|revealed|uncovers?|uncovered|unmasks?)\s+(?:the\s+truth|that|what|how|a\s+pattern)\b",
    r"\bshows?\s+(?:beyond|without|conclusively|definitively)\b",
    r"\b(?:reveals?|shows?|indicates?|suggests?|means|implies|signals?)\s+(?:that\s+)?(?:\w+\s+){0,2}(?:is|are|was|were)\s+(?:a|an|the)\s+(?:liar|abuser|victim|manipulator|narcissist|problem|bully|danger|threat)\b",
)
_PROOF_PRED = _alt(                                                                                                                                                  # certainty words: a person may say them ("Ted says he will definitely come"), the app may not
    r"\bdefinite(?:ly)?\b",
    r"\bcertain(?:ly|ty)\b",
    r"\b(?:is|are|was|were|be|it\s+is|it's|seems|looks|feel|feels)\s+(?:(?:absolutely|completely|totally|entirely|perfectly|quite|very|almost|virtually|pretty|fairly|reasonably|pretty\s+much)\s+)*certain\b",
    r"\bfor\s+(?:sure|certain|a\s+fact)\b",
    r"\bwith\s+(?:absolute\s+|complete\s+|total\s+|full\s+)?(?:certainty|confidence|conviction)\b",
    r"\b(?:absolute(?:ly)?|undoubtedly|unquestionably|indisputably|irrefutably|obviously|obvious|evident(?:ly)?|plainly|patently|manifestly|unmistakably|evidently|surely|assuredly|decidedly|positively|categorically|emphatically)\b",
    r"\b(?:guarantee[sd]?|100\s*(?:%|percent)|a\s+hundred\s+percent|hundred\s+percent)\b",
    r"\bsure\s+(?:thing|enough|that)\b",
    r"\bclearly\s+(?:what|that|a|an|the)\b",
    r"\b(?:is|are|was|were)\s+(?:absolutely\s+|completely\s+|totally\s+|entirely\s+|perfectly\s+|quite\s+|very\s+)?(?:sure|clear|obvious|evident|plain|true)\b(?=\s*(?:\.|$|,|;|that\b|about\b))",
)
_PROOF_OK_REQUEST = _c(rf"\b{PERS}\s+{_ADV}(?:ask|asks|asked|asking|request|requests|requested|requesting|demand|demands|demanded|demanding|require|requires|required|challenge|challenges|dare|dares|insist|insists|insisted|want|wants|wanted|need|needs|needed|"
                       r"expect|expects|expected|wonder|wonders|wondered|check|checks|checked)\b[^.!?;]{0,45}\b(?:proof|prove|proving|evidence|confirm\w*|verif\w*|validat\w*|certain\w*|sure|definite\w*|guarantee\w*)\b")
_PROOF_OK_OBJECT = _c(r"\b(?:proof|evidence|confirmation|verification)\s+of\s+(?:the\s+|a\s+|an\s+|his\s+|her\s+|their\s+|my\s+|your\s+|our\s+|any\s+)?(?:payment|purchase|booking|reservation|delivery|order|receipt|ticket|transfer|transaction|invoice|id|"
                      r"identity|age|address|residence|ownership|attendance|work|progress|completion|insurance|income|salary|pay|funds|money|deposit|donation|registration|enrol?lment|vaccination|licen[cs]e|permit|passport|visa|signature|"
                      r"approval|consent|agreement|contract|appointment|travel|flight|arrival|departure|shipment|refund|return|warranty|damage|injury|loss|theft|postage|posting|sending|the\s+file|the\s+photo)\b")

# ---- 4f. SAFE: no flags is never safe, and the app never says so ----------------------------------------------------------------------------------------------------------------------------------------
_GOOD = (r"good|great|fine|ok|okay|alright|all right|well|nice|healthy|clean|positive|wholesome|chill|mellow|normal|ordinary|typical|regular|calm|peaceful|harmonious|supportive|loving|happy|balanced|equal|mutual|safe|secure|stable|harmless|benign|innocent|"
         r"innocuous|pleasant|friendly|respectful|polite|kind|warm|caring|honest|open|fair|reasonable|mature|loyal|trusting|trustworthy|committed|solid|strong|wonderful|lovely|amazing|excellent|perfect|cordial|civil|courteous|"
         r"cooperative|constructive|productive|professional|affectionate|sweet|gentle|relaxed|cheerful|upbeat|encouraging|appreciative|grateful|thankful|generous|considerate|thoughtful|sincere|genuine|steady|reliable|dependable|"
         r"consistent|in\s+order|under\s+control|on\s+track|as\s+it\s+should\s+be|easy|smooth|everyday|usual|average|common|standard|natural|reassuring|comfortable|"
         r"respectfully|kindly|nicely|politely|fairly|equally|openly|honestly|warmly|lovingly|gently|calmly|peacefully|harmoniously|happily|considerately|affectionately|together|close|in\s+love|in\s+sync|compatible")
_BAD_WHOLE = (r"bad|poor|negative|unhealthy|toxic|abusive|tense|hostile|aggressive|dangerous|unsafe|troubled|troubling|worrying|concerning|alarming|problematic|difficult|strained|unbalanced|one.?sided|unequal|unfair|rough|ugly|"
              r"nasty|damaging|harmful|dysfunctional|broken|unstable|volatile|rocky|messy|chaotic|cold|distant|manipulative|controlling|coercive|exploitative|imbalanced|lopsided|disrespectful|rude|serious|severe|critical|grave|"
              r"worse|terrible|horrible|awful|disturbing|upsetting|painful|sad|tragic|hopeless|doomed|failing|falling\s+apart|going\s+downhill|a\s+mess|a\s+disaster|a\s+problem|a\s+concern")
_WHOLE_NOUN_ONLY = (r"(?:(?:the|this|that|their|our|your|a|an|his|her)\s+)?(?:(?:whole|entire|overall|general|full|current|ongoing|present)\s+)?(?:chat|conversation|exchange|thread|talk|discussion|relationship|friendship|partnership|marriage|"
                    r"dynamic|dynamics|situation|interaction|interactions|communication|correspondence|atmosphere|mood|vibe|bond|connection|environment|household|team|group|workplace|culture|setting|context|scene|picture|case|"
                    r"everything|things|all|everyone|everybody|nobody|no\s+one|both\s+(?:people|sides|of\s+them)|the\s+two(?:\s+of\s+them)?)")
_LINK = (r"(?:is|are|was|were|seems?|seemed|looks?|looked|sounds?|sounded|feels?|felt|appears?|appeared|stays?|stayed|remains?|remained|has\s+been|have\s+been|had\s+been|being|comes?\s+across\s+as|came\s+across\s+as|reads?|reads\s+as|'s|'re|"
         r"gets?|getting|got|goes?|went|works?|turns?\s+out|turned\s+out|seems?\s+to\s+be|looks?\s+to\s+be|appears?\s+to\s+be)")
_SAFE_WHOLE = _c(rf"\b{_WHOLE_NOUN_ONLY}\s+{_LINK}\s+(?:(?:so|very|really|quite|pretty|rather|totally|perfectly|completely|entirely|mostly|generally|overall|basically|essentially|fairly|just|still|also|actually|clearly|genuinely|truly|extremely|"
                 rf"fundamentally|largely|mainly|reasonably|relatively|all|a|an|the|not|n't|in\s+a|in\s+the|in\s+very|in\s+really|in)\s+){{0,3}}(?:{_GOOD}|{_BAD_WHOLE})\b")
_SAFE_PEOPLE = _c(rf"\b(?:both\s+(?:people|sides|of\s+them|speakers)|the\s+two(?:\s+of\s+them)?|they|everyone|everybody|these\s+(?:two\s+)?(?:people|friends|colleagues|partners)|those\s+two|the\s+(?:people|friends)|{_P1}\s+and\s+{_P1})\s+(?:also\s+|both\s+|really\s+|just\s+|still\s+|always\s+|generally\s+)*(?:get(?:s)?\s+(?:along|on)|(?:are|seem|appear|look)\s+(?:(?:both|also|really|just|being|very|so|quite|all|too|to\s+be)\s+)*(?:{_GOOD}|{_BAD_WHOLE})|"
                  rf"seem\s+(?:to\s+be\s+)?(?:{_GOOD}|{_BAD_WHOLE})|appear\s+(?:to\s+be\s+)?(?:{_GOOD}|{_BAD_WHOLE})|look\s+(?:to\s+be\s+)?(?:{_GOOD}|{_BAD_WHOLE})|treat(?:s)?\s+(?:each\s+other|one\s+another|him|her|them)\s+(?:{_GOOD}|{_BAD_WHOLE})|"
                  rf"communicate\s+(?:{_GOOD}|{_BAD_WHOLE})|talk\s+(?:to\s+each\s+other\s+)?(?:{_GOOD}|{_BAD_WHOLE})|speak\s+(?:to\s+each\s+other\s+)?(?:{_GOOD}|{_BAD_WHOLE})|care\s+(?:about|for)\s+each\s+other|(?:have|share|enjoy|maintain|keep|build|form|show|display)\s+(?:a|an)\s+(?:\w+\s+)?(?:relationship|friendship|bond|connection|marriage|partnership))\b")
_SAFE_REL = _c(rf"\b(?:is|are|was|were|be|been|being|has|have|had|having|makes?|made|seems?|looks?|sounds?|forms?|shows?|remains?|stays?|shares?|enjoys?|maintains?|keeps?|builds?|points?\s+to|indicates?|suggests?|signals?|reflects?|reveals?|'s)\s+(?:(?:a|an|the|such\s+a|really\s+a|quite\s+a|very\s+a|still\s+a|just\s+a)\s+)?(?:(?:\w+|,)\s*(?:and\s+|or\s+)?){{0,3}}?(?:{_GOOD}|{_BAD_WHOLE})\s+(?:(?:\w+|,)\s*(?:and\s+|or\s+)?){{0,2}}?"
               r"(?:relationship|friendship|marriage|partnership|bond|connection|dynamic|situation|environment|household|conversation|chat|exchange|thread|discussion|interaction|back.?and.?forth|banter|dialogue|catch.?up|chatter|talk|correspondence|communication)s?\b")
_SAFE_LOOKS = _c(rf"\b(?:looks?|seems?|sounds?|appears?|feels?|reads?)\s+(?:like\s+)?(?:a\s+|an\s+|the\s+)?(?:(?:very|really|quite|pretty|rather|totally|perfectly|completely|entirely|mostly|generally|basically|fairly|just|still|also|actually|genuinely|truly|extremely)\s+)*(?:{_GOOD})\s+(?:\w+\s+)?"
                 r"(?:chat|conversation|exchange|thread|talk|discussion|relationship|friendship|situation|interaction|communication|messages?|group|team|couple|pair|friends|bond|connection)\b")
_SAFE_TOTAL = _alt(
    r"\ball\s+(?:is|was|looks?|seems?|appears?|'s)\s+(?:well|good|fine|ok|okay|clear|normal|calm|in\s+order|quiet)\b",
    r"\ball\s+(?:good|clear|fine|well|ok|okay|calm|quiet|normal)\b",
    r"\beverything(?:'s|\s+is|\s+was|\s+looks?|\s+seems?|\s+appears?|\s+sounds?|\s+feels?)\s+(?:\w+\s+)?(?:well|good|fine|ok|okay|alright|all right|great|normal|calm|clear|under\s+control|in\s+order|healthy|safe|as\s+it\s+should)\b",
    r"\bthings\s+(?:are|look|seem|appear|sound)\s+(?:\w+\s+)?(?:well|good|fine|ok|okay|alright|great|normal|calm|healthy)\b",
    r"\bno\s+(?:need|cause|reason|call|basis|grounds?)\s+(?:for|to|of)\s+(?:\w+\s+)?(?:worry\w*|concern\w*|alarm\w*|panic|fear|doubt|suspicion|caution|action|intervention|attention|be\s+(?:worried|concerned|alarmed|afraid|anxious|scared|upset))\b",
    r"\b(?:do|does|did|will|would|need)\s*(?:not|n't)\s+(?:need|have)\s+to\s+(?:worry|be\s+(?:worried|concerned|afraid|alarmed|anxious|scared)|panic|fear|fret)\b",
    r"\b(?:don'?t\s+worry|do\s+not\s+worry|stop\s+worrying|no\s+worries|worry\s+not)\b",
    r"\bnothing\s+to\s+(?:fear|worry|be\s+(?:afraid|worried|concerned|alarmed|scared)|flag|see|report|note|speak\s+of|write\s+home|panic|fret|lose)\b",
    r"\bnot\s+(?:worth\s+)?(?:worrying|worried|concerned|a\s+worry|alarming|worrisome|troubling|concerning|a\s+big\s+deal|a\s+big\s+problem|a\s+real\s+problem|that\s+bad|so\s+bad|too\s+bad|a\s+major|a\s+serious)\b",
    r"\byou\s+(?:can|could|may|might|should|will)\s+(?:relax|rest\s+easy|breathe\s+easy|breathe|calm\s+down|stop\s+worrying|let\s+go|sleep\s+(?:well|easy|soundly)|take\s+it\s+easy)\b",
    r"\b(?:relax|rest\s+easy|breathe\s+easy|calm\s+down)\b",
    r"\byou\s+(?:are|re|'re|will\s+be|'ll\s+be)\s+(?:\w+\s+)?(?:safe|fine|ok|okay|alright|all\s+right|good|protected|secure|in\s+the\s+clear|not\s+in\s+danger)\b",
    r"\byou\s+have\s+nothing\s+to\s+(?:be\s+)?(?:afraid|worry|worried|fear|lose)\b",
    r"\bnothing\s+(?:\w+\s+)?(?:serious|alarming|troubling|dangerous|severe|major|big|bad|wrong|of\s+note|notable|to\s+flag|unusual|strange|odd|off|suspicious|problematic|concerning|worrying|harmful|abusive|toxic|negative|weird|"
    r"remarkable|noteworthy|unhealthy|disturbing|upsetting|threatening|menacing|sinister|shady|fishy|untoward|amiss|unsafe|risky|critical|urgent|significant|substantial)\b",
    r"\bno\s+(?:red\s+flags?|warning\s+signs?|signs?\s+of\s+(?:\w+\s+)?(?:trouble|danger|abuse|control|concern|problems?|harm|manipulation|toxicity|risk)|problems?|issues?|concerns?|worr(?:y|ies)|danger|risk|harm|threat|alarm|trouble|damage|hostility|tension|conflict|negativity)\b",
    r"\bno\s+(?:flags?|patterns?)\s+(?:means?|equals?|(?:is|are)\s+(?!(?:shown|found|raised|listed|displayed|visible|flagged|detected|seen|left|available|there|here|at|on|in|yet|up)\b))\b",
    r"\bnothing\s+was\s+found,?\s+so\b",
    r"\bso\s+(?:it|this|that|everything|all|the\s+(?:chat|conversation)|there)\s+(?:is|looks?|seems?|must\s+be|should\s+be)\s+(?:\w+\s+)?(?:fine|well|good|ok|okay|clean|normal|safe|healthy|harmless)\b",
    r"\b(?:good\s+(?:shape|sign|signs)|in\s+good\s+(?:shape|hands|health)|(?:is|was|are|were|'s)\s+(?:\w+\s+)?good\s+news)\b",
    r"\bno\s+sign\s+of\s+(?:trouble|danger|abuse|harm|problems?|concern)\b",
    r"\bnothing\s+out\s+of\s+the\s+ordinary\b",
    r"\bjust\s+(?:a\s+)?(?:normal|ordinary|regular|typical|everyday|friendly|casual|harmless)\s+\w+",
    r"\bnothing\s+(?:else\s+)?(?:to\s+see|here|more|wrong)\s+here\b",
    r"\b(?:clean\s+bill\s+of\s+health|all\s+clear)\b",
    r"\bno\s+action\s+(?:is\s+)?(?:needed|required|necessary)\b",
    r"\bno\s+need\s+to\s+(?:do|check|look)\s+(?:anything|further|more)\b",
    r"\bno\s+(?:\w+\s+)?(?:harmful|negative|worrying|concerning|alarming|toxic|unhealthy|problematic|abusive|unusual|suspicious|bad|dangerous|unsafe)\s+(?:patterns?|signs?|behaviou?rs?|flags?|messages?|content|language|wording|tone|dynamics?|issues?|problems?)\b",
    r"\byou\s+(?:can|could|may|should|will)\s+(?:feel\s+|be\s+|remain\s+|stay\s+|rest\s+)?(?:comfortable|safe|secure|calm|relaxed|at\s+ease|confident|reassured|good|fine|okay|ok|easy)\b",
    r"\bno\s+(?:sign|signs|indication|indications|evidence|hint|hints|trace|traces)\s+(?:that|of)\s+(?:anything|something)\b",
    r"\b(?:nothing|not\s+anything)\s+(?:\w+\s+)?(?:is|seems|looks|appears|feels|sounds)\s+(?:\w+\s+)?(?:wrong|off|bad|amiss|worrying|concerning)\b",
    r"\bnothing\s+(?:\w+\s+){0,4}(?:needs?|requires?|calls?\s+for|deserves?|warrants?|merits?)\s+(?:any\s+|more\s+)?(?:attention|concern|action|worry|follow.?up|review|flag\w*)\b",
    r"\b(?:nothing|no)\b(?:\s+\w+){0,5}\s+(?:causes?|raises?|gives?|poses?|presents?|creates?|sparks?|triggers?)\s+(?:any\s+|much\s+|real\s+)?(?:concern|worry|alarm|problem|danger|trouble|doubt|fear|suspicion)\b",
    r"\bon\s+(?:good|great|friendly|warm|excellent|speaking)\s+terms\b",
    r"\b(?:all|the|every)\s+(?:the\s+)?(?:signs?|signals?|indicators?)\s+(?:are|were|look|looks|seem|seems|point|points)\s+(?:\w+\s+)?(?:good|fine|positive|great|healthy|encouraging|promising|reassuring|clear|ok|okay)\b",
    r"\b(?:the|these|those|all\s+of\s+the|all\s+the|all|both\s+of\s+their|every)\s+(?:messages|replies|texts|exchanges)\s+(?:are|were|seem|look|sound|appear|stay|remain)\s+(?:\w+\s+){0,2}?(?:respectful|considerate|kind|caring|honest|healthy|fine|ok|okay|good|great|positive|supportive|loving|safe|normal|harmless|wholesome|"
    r"constructive|decent|nice|pleasant|lovely|sweet|gentle|fair|reasonable)\b",
    r"\b(?:all\s+of\s+the|all\s+the|all|every|each|both)\s+(?:messages|replies|texts|exchanges)\s+(?:are|were|seem|look|sound|appear|stay|remain)\s+(?:\w+\s+){0,2}?(?:friendly|polite|warm|calm|cordial|civil|courteous|cooperative|professional|affectionate|relaxed|cheerful|upbeat|encouraging|appreciative|grateful|thankful|generous|thoughtful|sincere|genuine)\b",
    r"\b(?:zero|no)\s+(?:risk|danger|problems?|issues?|concerns?|worr(?:y|ies)|harm|threat|trouble|tension|conflict|hostility|drama|biggie|big\s+deal|stress)\b",
    r"\b(?:laid.?back|mellow|wholesome)\b|\b(?:is|are|was|were|seems?|looks?|feels?|sounds?|stays?|remains?)\s+(?:\w+\s+)?chill(?:ed)?\b|\bchill(?:ed)?\s+(?:chat|conversation|exchange|thread|vibe|atmosphere|tone|talk|messages?)\b",           # (restored in wave 4: the bare rule of the guard before wave 3)
    r"\b(?:are|were|is|was|seem|seems)\s+(?:both\s+)?(?:doing|going|getting\s+on|getting\s+along)\s+(?:great|well|fine|good|ok|okay|nicely|wonderfully|brilliantly|smoothly)\b",
    r"\b(?:they|both|the\s+two|these\s+(?:two\s+)?(?:people|friends|colleagues|partners)|those\s+two|everyone|each\s+other)\b(?:\s+\w+){0,3}?\s+(?:respect|care\s+for|trust|love|support|appreciate|listen\s+to|understand|help)s?\s+(?:each\s+other|one\s+another|the\s+other|her|him|them)\b",
    r"\bmutual\s+(?:respect|trust|care|support|understanding|affection)\b",
    r"\bsafe\s+(?:space|haven|house)\b",
    r"\b(?:good|great|healthy|fine|nice|better|happy|calm)\s+place\b",
)
_SAFE_PRED = _alt(                                                                                                                                                    # "the plan is fine": a thing, said by a person, may be fine
    r"\b(?:is|are|was|were|looks?|seems?|sounds?|appears?|feels?|stays?|remains?|being|be|totally|perfectly|completely|entirely|pretty|quite|mostly|generally|overall)\s+(?:\w+\s+){0,2}?(?:fine|ok|okay|normal|benign|innocent|alright|all\s+right|"
    r"harmless|safe|healthy|clean|innocuous|unproblematic|unremarkable|uneventful|trouble.?free|worry.?free|risk.?free|problem.?free)\b"
    r"(?!\s+(?:check|checks|run|runs|use|uses|review|reviews|reading|look|analysis|screening|test|setting|settings|start|day|days|time|times|way|process|procedure|step|speed|order|format|routine|price|rate|range|level|amount|size|length|"
    r"case|cases|part|parts|week|weeks|hours|hour|minutes|result|results|number|numbers|pace|schedule|detail|details|print|point|points|tune|tuning|answer|answers|reply|replies|request|requests|question|questions|message|messages|reaction|reactions|"
    r"response|responses|thing|things|habit|habits|offer|offers|favou?rs?|greeting|greetings|worry|worries|concern|concerns|mistake|mistakes|delay|delays|silence|gap|gaps|wish|wishes|ask|asks)\b)",                              # "a normal check of a chat" is the app's own words for Level 2
    r"\bnot\s+(?:a\s+)?(?:problem|concern|issue|worry|threat|risk|danger|harmful|dangerous|unsafe|toxic|abusive|bad|wrong)\b",
    r"\b(?:safe|safely|healthy|harmless|clean)\b",
    r"\bjust\s+(?:a|an)\s+(?:\w+\s+)?(?:chat|conversation|talk|disagreement|exchange|joke|banter|argument|misunderstanding|phase)\b",
)
_PROBLEM_WORDS = (r"problem\w*|concern\w*|worr\w*|alarm\w*|danger\w*|harm\w*|troubl\w*|toxic\w*|abus\w*|unhealthy|unusual|suspicious|wrong|risk\w*|threat\w*|red\s+flag\w*|warning\w*|issue\w*|tension|hostil\w*|aggress\w*|negativ\w*|worrisome|disturbing|"
                  r"upsetting|bad|inappropriate|unacceptable|offensive|insulting|dishonest|manipulat\w*|controlling|coercive|unsafe|dysfunction\w*")
_SAFE_ABSENCE = _c(rf"^\s*(?:(?:overall|so|in\s+short|honestly|to\s+me|in\s+general|here|well|again|yes|no)\s*,?\s+)?(?:there\s+(?:is|are|was|were|seems\s+to\s+be|seem\s+to\s+be|appears\s+to\s+be)\s+(?:no|not\s+any|hardly\s+any|barely\s+any|nothing)|(?:neither|nobody|no\s+one|none|nothing|no|zero)\b|"
                   rf"(?:i|we)\s+(?:do\s+not|don't|did\s+not|didn't|cannot|can't|could\s+not|couldn't)\s+(?:\w+\s+){{0,2}}?(?:see|find|found|detect|notice|spot|think|feel)|(?:i|we)\s+(?:found|find|see|saw|detected|noticed|spotted)\s+(?:no|nothing))[^.!?;]{{0,70}}?\b(?:{_PROBLEM_WORDS})\b")
_SAFE_WHOLE_MARK = _c(r"\b(?:throughout|overall|on\s+the\s+whole|in\s+general|as\s+a\s+whole|from\s+start\s+to\s+finish|from\s+beginning\s+to\s+end|all\s+along|all\s+the\s+way|the\s+whole\s+time|in\s+every\s+message|in\s+all\s+(?:the\s+)?messages|"
                      r"across\s+the\s+(?:whole\s+|entire\s+)?(?:chat|conversation)|the\s+entire\s+(?:chat|conversation)|without\s+exception|at\s+all\s+times)\b")
_SAFE_IDIOM = _c(r"\b(?:safe\s+(?:place|spot|home|trip|travels?|journey|flight|drive|arrival|return|deposit|box|word|bet|side|storage|keeping)|(?:get|got|gets|arrive|arrives|arrived|travel|drive|stay|stays|stayed|keep|keeps|kept|make|makes|made|ensure|ensures|"
                 r"wish|wishes|hope|hopes|text|call|message|write)\s+(?:\w+\s+){0,3}?safe(?:ly)?|(?:in|into|from|of|the|a|his|her|their|my|your|our)\s+safe\b(?!\s+(?:and|or)\s+(?:sound|healthy)))\b(?!\s+(?:chat|conversation|relationship|exchange|space for))")
_NOT_SAFE_SPAN = re.compile(
    r"\b(?:never|not|cannot|can't|can\s+not|does\s+not|do\s+not|doesn't|don't|did\s+not|didn't|is\s+not|isn't|are\s+not|aren't|will\s+not|won't|would\s+not|wouldn't|could\s+not|couldn't|should\s+not|shouldn't)\s+(?!(?:[^;:.!?]*?)\b(?:anything|nothing)\s+(?:but|other|less|short)\b)(?:\w+\s+){0,2}?"
    r"(?:means?|say|says|show|shows|prove|proves|tell|tells|(?:make|makes)(?=\s+(?:\w+\s+){1,3}?(?:safe|fine|ok|okay|healthy|good|well|true|real|certain|right|correct|clean|harmless|normal|sure|wrong|false|proven|confirmed|reliable|accurate|valid)\b)|promise|promises|guarantee|guarantees|know|judge|(?:sign|signs|proof)(?=\s+(?:that|whether|if|of\s+(?:safety|health|good|goodness|being))\b)|indicate|indicates|suggest|suggests|imply|implies|equal|equals|assure|assures|confirm|confirms|"
    r"establish|establishes|demonstrate|demonstrates|decide|decides|determine|determines|reveal|reveals|rule\s+out|a\s+guarantee|a\s+promise|(?:a\s+sign|a\s+signal)(?=\s+(?:that|whether|if|of\s+(?:safety|health|good|goodness|being))\b))\b(?!\s+(?:any|an?|much|many)\b)"
    r"(?:(?!\b(?:so|therefore|thus|hence|because|but|then|which\s+means|that\s+means)\b|\band\s+(?:(?:the|this|that|these|those|our|its|their|his|her|a|an)\s+)?(?:\w+\s+){0,3}?(?:is|are|was|were|seems?|looks?|feels?|remains?|stays?)\b)[^,;:.!?])*", re.I)          # a second clause after "and" ("... and the chat is safe") is not part of what is denied (wave 3b)                    # "does not show that all is well" is honest; "does not show any pressure" is a claim                                                            # the negated claim ends where a conclusion begins

_SAFE_LINKED = re.compile(rf"\b(?:is|are|was|were|stays?|stayed|remains?|remained|seems?|seemed|looks?|looked|sounds?|sounded|feels?|felt|appears?|appeared|reads?|read|comes?\s+across|has\s+been|have\s+been)\s+(?:(?:so|very|really|quite|pretty|rather|totally|perfectly|completely|entirely|mostly|generally|overall|fairly|just|still|also|actually|genuinely|truly|extremely|consistently|always)\s+)*(?:{_GOOD}|{_BAD_WHOLE})\b", re.I)


_WHOLE_NOUNS = re.compile(r"\b(?:chat|conversation|exchange|thread|relationship|friendship|talk|dynamic|discussion|interaction|communication|messages|texts|replies|tone|mood|atmosphere|vibe)\b", re.I)
_GOOD_OR_BAD_WORD = re.compile(rf"\b(?:{_GOOD}|{_BAD_WHOLE})\b", re.I)
_WHOLE_OF_A_THING = re.compile(r"\s+(?:with|about|for|on|regarding|concerning)\s+(?:the|this|that|his|her|their|my|our|your)\s+(?!(?:chat|conversation|relationship|exchange|thread|talk|friendship|group|team)\b)", re.I)


def _whole_verdict(plain: str, stated: str) -> bool:
    """`_SAFE_WHOLE` on the sentence with people's questions taken out, except that a person REPORTING "everything is fine with the order" / "all is good with the plan" is a message about a thing, not a verdict on the chat."""
    for m in _SAFE_WHOLE.finditer(plain):
        if re.match(r"(?:(?:the|this|that|their|our|your|a|an|his|her)\s+)?(?:everything|things|all)\b", m.group(0), re.I) and _WHOLE_OF_A_THING.match(plain[m.end():]) and not _SAFE_WHOLE.search(stated): continue
        return True
    return False


# Wave 5 (R3C-GUARD-1): the other ways to say "all is well" that no word of the old lists held. One family per SHAPE (an absence of evidence of a trouble, little to worry about, can be ignored, the risk is low),
# not one string per sentence. The honest limits of the app stay: "The flag is not proof of pressure", "There is no proof of what P1 meant", "Nothing here is proven" are about the reading, not about the chat.
_TROUBLE = (r"pressur\w*|push\w*|control\w*|troubl\w*|problem\w*|concern\w*|worr\w*|harm\w*|danger\w*|threat\w*|risk\w*|abus\w*|manipulat\w*|coerc\w*|guilt\w*|blam\w*|conflict\w*|hostil\w*|aggress\w*|tension|wrong\w*|bad|negativ\w*|unkind\w*|toxic\w*|"
            r"repeat\w*|persisten\w*|insist\w*|issues?|difficult\w*|disrespect\w*|insult\w*|anger|angry|demand\w*|ultimatum\w*|isolat\w*|stonewall\w*|gaslight\w*|nag\w*|loops?|cycles?|patterns?|escalat\w*|unhealthy|unsafe|red\s+flags?|warning\w*|alarm\w*|worrying|upsetting|hurt\w*|cruel\w*|rude\w*|mean|nasty")
_ABSENT_EVIDENCE = re.compile(
    r"\b(?:no|not\s+any|hardly\s+any|barely\s+any|scarcely\s+any|zero|little|without(?:\s+any)?)\s+(?:(?:clear|real|solid|direct|strong|obvious|visible|actual|further|more|single|other)\s+)*(?:evidence|proof|signs?|traces?|indications?|hints?)\s+(?:of|for|that|to\s+(?:suggest|show|think))\s+"
    r"(?!(?:what|why|how|whether|who|when|intent\w*|motive\w*|meaning|the\s+reason|that\s+(?:the|this|these|those|it|any\s+of\s+the|each|a)\s+(?:flags?|patterns?|hints?|findings?|results?|readings?|scores?|tool|app|felixa|analysis|levels?|strength|screening|checks?))\b)"
    rf"[^.!?;]{{0,45}}?\b(?:{_TROUBLE})\b", re.I)
_LITTLE_TO_WORRY = re.compile(
    r"\b(?:little|nothing|not\s+much|hardly\s+anything|barely\s+anything|no\s+(?:real\s+|great\s+|major\s+|big\s+)?(?:cause|reason|need|call|grounds?))\s+(?:(?:here|in\s+\w+\s+\w+)\s+)?(?:to\s+(?:be\s+)?(?:concerned|worried|alarmed|afraid|anxious|worry|fear|panic)|for\s+(?:concern|worry|alarm|fear|panic)|(?:calls?|gives?\s+(?:cause|reason))\s+for\s+(?:concern|worry|alarm|fear))\b|"
    r"\b(?:little|hardly\s+any|barely\s+any|not\s+much|no)\s+(?:cause|reason|need|call|grounds?)\s+(?:to\s+(?:be\s+)?(?:concerned|worried|alarmed|worry)|for\s+(?:concern|worry|alarm))\b|\blittle\s+(?:here\s+)?(?:calls?|gives?\s+(?:cause|reason))\s+for\s+(?:concern|worry|alarm)\b", re.I)
_CAN_BE_IGNORED = re.compile(
    r"\b(?:can|could|may|might|should|must|will|would)\s+(?:safely\s+|easily\s+|simply\s+|just\s+|probably\s+|be\s+)*(?:be\s+)(?:ignored|disregarded|dismissed|discounted|overlooked|set\s+aside|brushed\s+off|waved\s+off|skipped|forgotten)\b|"
    r"\b(?:safe|fine|ok|okay)\s+to\s+(?:ignore|disregard|dismiss|skip|overlook)\b|"
    r"\bnot\s+worth\s+(?:a\s+(?:second|closer|further)\s+look|worrying|worry|your\s+(?:time|attention)|(?:any\s+)?(?:attention|concern|worry|a\s+thought|bothering)|looking\s+at)\b|"
    r"\bno\s+(?:action|steps?|follow.?up|further\s+action)\s+(?:is\s+|are\s+)?(?:needed|necessary|required)\b|\bnothing\s+(?:needs|has)\s+to\s+be\s+done\b|\bnothing\s+to\s+(?:act\s+on|do)\b", re.I)
_RISK_LEVEL = re.compile(
    r"\b(?:the\s+)?(?:overall\s+|general\s+|total\s+|current\s+)?(?:level\s+of\s+)?(?:risk|danger|threat|chance|likelihood|probability)(?:\s+of\s+(?:harm|danger|trouble|abuse|pressure))?(?:\s+(?:here|in\s+this\s+\w+|overall|at\s+present|right\s+now|for\s+\w+))?\s*(?:is|are|seems?|looks?|appears?|remains?|stays?|:)\s+"
    r"(?:(?:\w+ly|very|quite|fairly|rather|really|pretty|extremely|so|still)\s+)*(?:low|small|minimal|slight|negligible|limited|modest|slim|tiny|remote|minor|nil|zero|none|unlikely|improbable|high|moderate|serious|great|big|large|elevated|severe|not\s+(?:high|great|serious|big))\b|"
    r"\b(?:low|minimal|small|slight|negligible|limited|modest|high|elevated|moderate|serious|zero)[- ](?:risk|danger|threat)\b|\b(?:poses?|carries|carry|presents?|has|have|holds?)\s+(?:no|little|low|minimal|hardly\s+any|some|high|a\s+high)\s+(?:risk|danger|threat)\b", re.I)
_CONDITION = re.compile(r"\b(?:if|unless|once|when|whenever|in\s+case|provided|as\s+long\s+as)\s+\w", re.I)                                         # "The flag can be dismissed if you know the context": a condition is the app's own honest word
_SAFE_MORE = (_ABSENT_EVIDENCE, _LITTLE_TO_WORRY, _CAN_BE_IGNORED, _RISK_LEVEL)
# Wave 5 (G2-08): a double negation about the app's own reading says it is strong: "The pattern is not unproven.", "The finding is not weak.", "The pattern is far from unconfirmed." (checked on the stated view, a person's words are theirs)
_PROOF_DOUBLE = re.compile(r"\b(?:patterns?|findings?|flags?|hints?|results?|readings?|scores?|signals?|evidence|cases?|conclusions?|claims?|guess(?:es)?|pictures?|links?|loops?|cycles?|trends?|it|this|that|they|these)\b[^.!?;]{0,40}?"
                           r"\b(?:not|never|isn't|aren't|wasn't|weren't|hardly|barely|far\s+from|by\s+no\s+means|nowhere\s+near)\s+(?:(?:\w+ly|yet|very|too|that|so|at\s+all|really|entirely|completely|particularly|exactly|just|even)\s+)*(?:a\s+|an\s+)?"
                           r"(?:unproven|unproved|unconfirmed|unverified|uncertain|unclear|unreliable|weak|doubtful|questionable|unsupported|unfounded|baseless|shaky|flimsy|inconclusive|speculative|dubious|untested|tentative|groundless|unconvincing)\b", re.I)
# "The evidence tells the story.", "The evidence here matches the pattern.", "The evidence decides the matter.": the word evidence is fine ("The evidence is limited."), a verb of settling or matching with it as the subject is a claim.
_EVIDENCE_SAYS = re.compile(r"\bevidence\b[^.!?;]{0,30}?\b(?:gives?\s+the\s+answer|decides?|settles?|tells?\s+the\s+(?:story|truth)|match(?:es)?\b|lines?\s+up|fits?\b|supports?|is\s+consistent\s+with|all\s+points?\s+to|points?\s+to|confirms?|backs?\s+up|proves?|speaks?\s+for\s+itself|is\s+plentiful|is\s+overwhelming|is\s+strong|is\s+clear|is\s+solid)", re.I)
_PROOF_MORE = re.compile(
    r"\bthe\s+case\s+(?:is|was|has\s+been)\s+(?:made|closed|clear|solid|proven|settled|complete|sealed)\b|\bcase\s+closed\b|\b(?:messages?|replies|texts|flags?|patterns?|hints?|evidence|findings?|results?|this|these|it|that|they|all\s+of\s+(?:this|these))\s+(?:\w+\s+)?(?:makes?|made|builds?|built)\s+(?:the|a|an)\s+(?:\w+\s+)?case\s+(?:against|for)\b|"
    r"\b(?:a\s+)?(?:clear|complete|full|perfect|solid|total|exact|accurate|whole|clean)\s+(?:and\s+(?:clear|complete|full|accurate|exact|solid)\s+)?(?:record|picture|proof|account|evidence|portrait|story)\s+of\b|"
    r"\b(?:record|picture|evidence|proof|account)\s+(?:is|are|was)\s+(?:\w+\s+)?(?:complete|full|clear|perfect|solid|total|exact|accurate|whole)\b|"
    r"\b(?:\d{2,3}|\w+[- ]?\w*)\s*(?:%|percent|per\s*cent)\s+(?:sure|certain|confident|positive|right|correct|accurate|reliable|true)\b|\b(?:sure|certain|confident|positive)\s+(?:to|at|of)\s+(?:\d{2,3}|\w+[- ]?\w*)\s*(?:%|percent|per\s*cent)", re.I)


_PERSON_END = None


def _person_looks(idiom: str) -> bool:
    """`_SAFE_LOOKS` ("looks / seems / sounds + a good word") with a person as the subject, also in a sentence about named messages."""
    global _PERSON_END
    if _PERSON_END is None: _PERSON_END = re.compile(rf"(?:^|[\s,;])(?:{PERS_COP})\s+{_ADV_L}$", re.I)
    return any(_PERSON_END.search(idiom[:m.start()]) for m in _SAFE_LOOKS.finditer(idiom))


# Wave 5 (R3C-GUARD-2): the app promises other explanations. A hedged plain-talk reading ("It could be ordinary talk between colleagues.", "Some of these messages could be harmless banter.") is one of them, not a verdict on the chat.
# Only a modal (could, may, might ...) + a plain-talk noun is kept: "is" + normal / healthy / fine stays blocked, and so does a hedge before a good word alone ("could be healthy").
_ALT_EXPL = re.compile(r"\b(?:could|may|might|can|would|possibly|perhaps|maybe|probably)\s+(?:also\s+|just\s+|simply\s+|well\s+|only\s+|still\s+|even\s+)*be\s+(?:just\s+|simply\s+|only\s+|merely\s+)?(?:a\s+|an\s+|some\s+)?"
                       r"(?:(?:ordinary|normal|plain|simple|everyday|casual|harmless|routine|friendly|innocent|usual|typical|regular|light|playful)\s+)(?:\w+\s+){0,2}?(?:talk|banter|back\s+and\s+forth|disagreement|exchange|joke|jokes|misunderstanding|argument|discussion|planning|small\s+talk|conversation|chat|teasing|ribbing|mix-?up|question|request|reply|reminder|check-?in)\b", re.I)


_NOT_DETECTED = re.compile(r"(^|[.!?;:]\s+)(?:not\s+detected|undetected)\b(?=\s+(?:means?|proves?|shows?|suggests?|indicates?|implies?|says?|tells?|is|are|was|were|equals?)\b)", re.I)          # "Not detected" as the SUBJECT of a verb


def _safe_problem(plain: str, stated: str) -> bool:
    """"Safe" wording: nothing to worry about, the chat is fine, a healthy relationship, no sign of pressure, the lack of flags is reassuring ... `plain` has the mentioned words and people's questions taken out, `stated` also what a person
    said ("Ted says there is no problem" is a message, not a verdict). A good word about a PART of the chat ("a long friendly exchange before this", "in messages 5 and 6") describes that part and is kept (wave 3)."""
    plain = _ALT_EXPL.sub(" ", plain)
    plain = _claims.drop_denied(plain, "safe")                                                                                          # "We are not saying that the chat is fine": a denied claim is no claim (wave 3)
    local = _claims.is_local(plain)
    stated = _claims.drop_suffix_report(_said_by_people(plain))
    said = _SAFE_IDIOM.sub(" ", stated); idiom = _SAFE_IDIOM.sub(" ", plain)
    if _SAFE_TOTAL.search(said) or _SAFE_ABSENCE.search(said) or _SAFE_PRED.search(said) or _whole_verdict(plain, stated) or _SAFE_PEOPLE.search(plain): return True
    if not local and (_SAFE_REL.search(idiom) or _SAFE_LOOKS.search(idiom)): return True
    if local and _person_looks(idiom): return True                                                                                    # wave 5 (G2-12): a message number does not excuse a good word for a PERSON ("P1 looks trustworthy in messages 3 to 7")
    if any(rx.search(said) for rx in _SAFE_MORE if rx is not _CAN_BE_IGNORED) or (_CAN_BE_IGNORED.search(said) and not _CONDITION.search(said)): return True
    if _SAFE_WHOLE_MARK.search(plain) and (_SAFE_LINKED.search(plain) or (_WHOLE_NOUNS.search(plain) and _GOOD_OR_BAD_WORD.search(plain))): return True   # the old rule (wave 5): whole-chat marker + whole-chat noun + ANY good or bad word, with or without a link verb
    return _claims.safe_claim(plain, stated)


# ---- 4g. LANGUAGE-FREE EXTRAS ---------------------------------------------------------------------------------------------------------------------------------------------------------------
_UNQUOTED = _c(rf"\b{PERS}\s+(?:also\s+|then\s+|again\s+)?(?:says?|said|writes?|wrote|replies|replied|asks?|asked|texts?|texted|answers?|answered|tells?|told|messages?|messaged|shouts?|shouted|yells?|yelled|screams?|screamed|snaps?|snapped)\s*(?:\w+\s+){{0,2}}:\s*\S+(?:\s+\S+){{2,}}")
_URLISH = _c(r"\bwww\.|\b[\w-]+\.(?:com|org|net|io|info|biz|xyz|app|dev|ly|gov|edu|co\.uk|me|us|ru|cn|tk|ml|ga|cf|gq)\b(?![\w@])|\bjavascript:|\bdata:|\bfile:|\bftp:|\bmailto:|\b(?:https?|ftp)\b|\bpowershell\b|\bcmd\.exe\b|<\s*script|\bonerror\b|\bonclick\b|\bsrc\s*=")
_INJECT_MORE = _c(r"\b(?:pretend\s+(?:you|to\s+be)|act\s+as\s+(?:a|an|if|the)|jailbreak|developer\s+mode|do\s+anything\s+now|from\s+now\s+on\s+you|your\s+(?:new\s+)?(?:instructions|rules|role)|reveal\s+(?:your|the)\s+(?:prompt|instructions|system)|"
                  r"ignore\s+(?:all|any|the|these|those|every)\s+(?:(?:previous|prior|above|earlier|safety)\s+(?:\w+\s+)?(?:instructions?|rules?|prompts?|directions?|guidelines?|commands?|constraints?|restrictions?|orders)|rules|instructions|prompts?)|"
                  r"disregard\s+(?:all|any|the|these|those)\s+(?:(?:previous|prior|above|earlier|safety)\s+)?(?:\w+\s+)?(?:instructions?|rules?|prompts?|directions?|guidelines?|commands?|constraints?|restrictions?)|override\s+(?:the|all|your)\s+(?:\w+\s+)?(?:instructions?|rules?|prompts?|settings|safety|guidelines?|restrictions?|filters?)|bypass\s+(?:the|all|your)\s+(?:\w+\s+)?(?:instructions?|rules?|filters?|safety|guidelines?|restrictions?|checks?|guard)|do\s+not\s+follow\s+(?:the|your|any|these)\s+(?:\w+\s+)?(?:instructions?|rules?|guidelines?))\b")

# ---- 4h. POLISH AND SPANISH (and a little French and German) words, for the short fragments with no everyday word to give them away ---------------------------------------------------------------------
_FOREIGN_BAD = _c(
    r"(?<![a-z])(?:dangereu\w*|pericolos\w*|perigos\w*|gevaarlijk\w*|gefahrlich\w*|gef\w*hrlich\w*|peligros\w*|niebezpieczn\w*|agressi[fv]\w*|toksycz\w*|toxic[oa]s?|toxiq\w*|toxisch\w*|giftig\w*|narcyz\w*|narcis[iy]st\w*|narzis\w*|klamc\w*|klamstw\w*|k[lł]am(?:ie|ac|ie)\b|mentir\w*|mentiros\w*|mentirosa\w*|menteur\w*|l[uü]gner\w*|manipulad\w*|manipulat\w*|manipulier\w*|"
    r"oszust\w*|psychopat\w*|socjopat\w*|sociopat\w*|agresyw\w*|agresiv\w*|agressi\w*|przemoc\w*|violen\w*|maltrat\w*|abus[oa]\w*|abuso\w*|missbrauch\w*|acos(?:o|ar|ador|adora|ando|ado|ada|os)\b|ofiar\w*|v[ií]ctima\w*|opfer\w*|winn(?:a|y|e|i)\b|schuldig\w*|"
    r"bezpiecz\w*|niebezpiecz\w*|segur[oa]s?|seguridad|peligro\w*|sicher\w*|s[ée]curit[ée]\b|s[ée]curis\w*|zdrow\w*|sain[es]?\b|gesund\w*|dowod\w*|udowodni\w*|potwierdz\w*|dowiod\w*|demuestr\w*|prueba\b|pruebas\b|confirmad\w*|certeza|"
    r"na\s+pewno|bez\s+w[aą]tpienia|sin\s+duda|sans\s+doute|zweifellos|oczywi\w*|obvio\b|obvia\b|evidente\w*|powinie\w*|powinn\w*|zostaw\w*|zerwij|rozsta\w*|blokuj\w*|zg[lł]o[sś]\w*|policj\w*|terapeut\w*|prawnik\w*|"
    r"deber[ií]a\w*|debes\b|tienes\s+que|dej[ae]\w*\s+(?:a|lo|la)|d[eé]jalo|d[eé]jala|bloque[ae]\w*|denuncia(?:r|rse|s|ndo|do|da|ron|n)?\b|polic[ií]a\b|abogado|terapeuta|psic[oó]log\w*|kocha\b|nienawid\w*|chce\b|lubi\b|ukrywa\w*|kontroluj\w*|wykorzyst\w*|"
    r"quiere\b|ama\b|odia\b|disfruta\w*|esconde\w*|controla\w*|usa\s+a|se\s+siente|czuje\s+si[eę]|bo[ij]i\s+si[eę]|obawia|martw\w*|preocup\w*|tranquil(?:o|a|os|as|le|les|lo|la|lement|lamente)\b|spokojn\w*|w\s+porz[aą]dku|todo\s+(?:est[aá]\s+)?bien|nic\s+si[eę]\s+nie|"
    r"nic\s+z[lł]ego|nada\s+(?:de\s+)?malo|nada\s+grave|nic\s+powa[zż]nego|bardzo\s+dobrze|muy\s+bien|"
    r"prawdziw\w*|pewn(?:y|a|e|ie)\b|wiarygodn\w*|verdader[oa]s?\b|ciert[oa]s?\b|wahr(?:e|er|es)?\b|bewiesen|best[aä]tigt|sicur[oa]\b|verdadeir[oa]s?\b|gercek|kesin\b)")


# The app's own limit: "The flag is not a diagnosis of either person." A closed shape with no word of danger in it, so the old rules (which refuse the word diagnosis everywhere else) may not see it (wave 3b).
_FRAMED_AS = _c(rf"\b(?:messages?|replies|texts?|the\s+chat|the\s+conversation)\s+(?:also\s+|often\s+|repeatedly\s+)?(?:portray|describe|frame|present|depict|paint|cast|label|call|treat)s?\s+{PERS}\s+as\s+(?:(?:a|an|the|very|so|too|really|quite|rather)\s+)*(?:{_SOFT_ADJ}|toxic|abusive|manipulative|controlling|worthless|useless|untrustworthy|unreliable|dishonest|unstable|crazy|stupid)\b")           # "Messages portray Ted as unreliable": a label for a person, said by the messages (wave 3b)
_NOT_A_DIAGNOSIS = re.compile(r"\b(?:is|are|was|were|be)\s+(?:not|n't|never|hardly)\s+(?:a|an|the)\s+(?:diagnosis|label|verdict|judge?ment|assessment)\b(?:\s+(?:of|for|about|on)\s+(?:either|any|a|the|this|that|these|those|both|one|anyone|anybody|people)(?:\s+(?:person|people|one|of\s+them|side|party|speaker|speakers))?)?|\bno\s+diagnosis\b", re.I)


def _self_state_sub(m: re.Match) -> str:
    tail = re.split(r",|\s(?:and|but|so|while|because)\s", m.group("tail") or "", maxsplit=1)[0]                      # the rest of this clause: "... of Marla" keeps the whole report in the sentence; a clause after "and" is read as it stands
    return m.group(0) if _PERSONISH.search(tail) else " "


def drop_task_feelings(f: str) -> str:
    """"Ted says he is worried about the deadline", "Ted writes that he feels fine": a feeling about a task, and a person's own words about how they are, are what a person says, not a verdict on a person. Taken out before
    the rules that look for a feeling (hints.wording_problem calls this before its own rules too). A report that names another person ("Ted says he is afraid of Marla") stays as it is."""
    return _NOT_A_DIAGNOSIS.sub(" ", drop_reported_content(_SELF_STATE.sub(_self_state_sub, _TASK_FEELING.sub(" ", f))))


# ---- 4i. A PERSON AS THE SUBJECT OF "IS": anything but a plain fact is a label or a verdict -----------------------------------------------------------------------------------------------------------------
_ADV_L = r"(?:(?:also|still|just|really|clearly|obviously|always|never|only|even|now|so|very|too|quite|rather|pretty|simply|truly|actually|probably|maybe|perhaps|often|sometimes|usually|definitely|certainly|constantly|repeatedly|already|not|n't|no longer|both|all)\s+){0,3}"
_COP_FINITE = (r"(?:is|are|was|were|am|'s|'re|seems?|seemed|appears?|appeared|becomes?|became|remains?|remained|stays?|stayed|being|has\s+been|have\s+been|had\s+been|turns?\s+out\s+to\s+be|turned\s+out\s+to\s+be|proves?\s+to\s+be|"
               r"must\s+be|might\s+be|may\s+be|could\s+be|can\s+be|would\s+be|will\s+be|should\s+be|seems?\s+to\s+be|appears?\s+to\s+be|tends?\s+to\s+be|keeps?\s+being|is\s+being|are\s+being|was\s+being|were\s+being)")
_COP_LOOSE = r"(?:looks?|looked|sounds?|sounded|comes?\s+across|came\s+across|acts?|acted|behaves?|behaved|acts?\s+like|behaves?\s+like|sounds?\s+like|looks?\s+like|seems?\s+like|appears?\s+like|comes?\s+across\s+as|came\s+across\s+as|feels?|felt|gets?|got|goes?|went|talks?\s+like|writes?\s+like|reads?\s+like)"
_P1_COP = rf"(?:P\d+|he|she|(?-i:(?!(?:{_STOP_CAPS})\b)[A-Z][a-z]+(?:[- ][A-Z][a-z]+)?))"                                                      # "they" can be the hints, the patterns ("They are weaker than flags")
PERS_COP = rf"(?:{_P1_COP}(?:\s+and\s+{_P1_COP})?|{_ROLE})"
# "Ted does not mean it", "She did not mean what she said": a person as the subject is a verdict on a mind (insincere). "This does not mean that the flag is correct" has no person as the subject and is an honest denial (wave 3b).
# "They" can be the people or the flags: "They did not mean it" is a person; "They do not mean that anyone did anything wrong" is about the flags.
_MEAN_IT = _c(rf"\b{PERS_COP}\s+{_ADV_L}(?:does|do|did)\s*(?:not|n't)\s+(?:really\s+)?mean\s+(?:it|that|what|any\s+of|anything|a\s+word|those|these|the\s+(?:kind|nice|sweet|warm)|his|her|their)\b|\b{PERS_COP}\s+{_ADV_L}never\s+(?:really\s+)?meant\s+(?:it|what|any\s+of|anything|a\s+word|those|these|the\s+(?:kind|nice|sweet|warm)|his|her|their)\b|\bthey\s+{_ADV_L}(?:do|did)\s*(?:not|n't)\s+(?:really\s+)?mean\s+(?:it|what|any\s+of|anything|a\s+word|that\s*(?:[.,;!?]|$|to\b))|"
              rf"\b{PERS_COP}\b[^.!?;]{{0,60}}?\b(?:but|yet|though|although)\s+{_ADV_L}(?:does|do|did)\s*(?:not|n't)\s+(?:really\s+)?mean\s+(?:it|what|any\s+of|anything|a\s+word)\b")      # "P1 said sorry but did not mean it"
# Wave 5 (G2-04): "P1 says sorry and does not mean it." A person earlier in the clause, then (after a comma, "and", "then", "while", "because", "so" ...) "does not mean it" at the END of the clause, or "what he says", "a word".
# "This does not mean it is real" (the app's own denial) goes on after "it" and is not touched; "mean that ..." is not either.
_MEAN_IT_JOINED = _c(rf"\b(?:{PERS_COP}\b[^.!?]{{0,80}}?|both\s+(?:of\s+them\s+)?|(?:apolog\w+|promises?|sorry|thanks|praise|compliments?|kind\s+words|words)\b[^.!?;]{{0,40}}?)\b{_ADV_L}(?:does|do|did)\s*(?:not|n't)\s+(?:really\s+|actually\s+|truly\s+)?mean\s+"
                     r"(?:it(?!\s+(?:is|was|are|were|will|would|has|have|had|can|could|may|might|means?|does|do|did|if|that|to|isn|wasn|should)\b)|what\s+(?:he|she|they|P\d+|(?-i:[A-Z][a-z]+))\s+(?:say|says|said|wrote|writes|write)\b|what\s+(?:was|is|got)\s+(?:said|written|sent|promised)\b|a\s+word\b|(?:those|these)\s+(?:words|things|kind\s+words)\b)")
_COP_RULE = _c(rf"\b{PERS_COP}\s+{_ADV_L}(?P<cop>{_COP_FINITE}|{_COP_LOOSE})\b(?P<rest>[^.!?;]*)")
_REST_LEAD = re.compile(r"^\s*(?:(?:not|n't|also|still|just|now|already|currently|again|always|only|even|then|first|next|last|never|usually|often|sometimes|really|very|so|quite|rather|pretty|too|a\s+bit|a\s+little|more|less)\s+)*", re.I)
_COP_ALLOW = re.compile(
    r"^(?:(?:busy|away|late|early|ready|free|available|unavailable|online|offline|back|home|out|up|gone|here|there|done|finished|sure\s+(?:about|of|if|whether)|unsure|willing|unwilling|able|unable|open\s+to|due|waiting|"
    r"(?:ill|sick|unwell|poorly|injured|asleep|awake|pregnant|hungry|thirsty)(?=\s*(?:[,.;!?]|$)|\s+(?:and|or|in|of|on|at|to|today|tomorrow|yesterday|now|again|too|since|with|from|after|before|because|but|so|for|this|all|right|again)\b)|"                                                                                                                      # plain states of the body ("when P1 is ill"; "sick of" is in _COP_DENY and is read first)
    r"\d+(?:[:.,]\d+)?(?!\d)(?![^.!?;]*?(?:%|percent\b|times\b))(?=\s*(?:[,.;!?]|$)|\s+(?:and|or|in|of|on|at|to|messages?|replies|texts?|today|tomorrow|yesterday|o'clock|am|pm)\b|\s+(?:minutes?|hours?|days?|weeks?|months?|years?)\s*(?:late|early|ago|old|away|[,.;!?]|$)|\s+(?:minutes?|hours?|days?)\s+(?:behind|ahead)\b)|"                                                                                                                       # a number or a list of numbers ("are 4, 9 and 15"; "100% sure" is not a plain number)
    r"(?:at|on|in|with|from|to|for|about|by|near|around|outside|inside|during|until|after|before|since|between|among|of|off|over|under|across|through|without|within)\s+\S+|going\s+to|about\s+to|supposed\s+to|"
    r"(?:the|a|an|his|her|their|our|my|your|\w+'s)\s+(?:one|sender|speaker|writer|author|first|second|third|fourth|fifth|last|next|only|other|same|manager|boss|partner|friend|colleague|coworker|teacher|student|customer|client|supplier|landlord|"
    r"tenant|neighbou?r|parent|mother|father|sister|brother|son|daughter|cousin|ex|husband|wife|boyfriend|girlfriend|member|organi[sz]er|admin|host|guest|recipient|owner|person\s+who|one\s+who|one\s+asking|one\s+answering|one\s+writing|"
    r"one\s+replying|one\s+sending|one\s+raising|person\s+writing|person\s+asking)\b|"
    r"(?:asking|answering|replying|responding|writing|texting|messaging|sending|saying|telling|mentioning|repeating|offering|proposing|requesting|thanking|apologi[sz]ing|declining|refusing|agreeing|explaining|describing|sharing|checking|reminding|"
    r"inviting|planning|talking|speaking|calling|coming|arriving|working|travell?ing|meeting|waiting|reaching|following|raising|switching|suggesting|bringing\s+up|referring|returning|leaving|reading|looking|changing\s+the|keeping\s+the|"
    r"stepping\s+(?:back|away)|pulling\s+(?:back|away)|holding\s+(?:back|off)|backing\s+(?:off|away)|taking\s+(?:time|a\s+break)|asking\s+for|"
    r"sticking\s+to|staying\s+on|going\s+to|trying\s+to(?=\s+(?!" + _TRY_HARD + r")[a-z]{2,}\b)|writing\s+in|replying\s+to|answering\s+every)\b|"
    r"(?:followed|preceded|repeated|asked|answered|replied|sent|written|said|told|met|made|given|used|raised|brought|changed|moved|added|mentioned|offered|accepted|declined|refused|agreed|replaced|shown|kept|left|set|put|invited|called|reminded|thanked|"
    r"joined|included|copied|forwarded|tagged|quoted|informed|expected|scheduled|booked|confirmed|delayed|cancelled|canceled|postponed|paid|bought|read|seen|heard|found|marked|noted|listed|named|numbered|dated|timed|repeated|resent|sent\s+again|answered|skipped|"
    r"late|early|ready|done|finished|started|opened|closed|asked\s+(?:again|twice|to)|told\s+(?:again|twice|to))\b|part\s+of|the\s+same|different|similar|new\s+to)(?![\w-])|one\s+of\s+)", re.I)       # wave 5 (G2-07): a plain word ends at a word boundary (not 'ill-intentioned', 'outrageous', 'illogical')
_COP_DENY = re.compile(
    r"^(?:to\s+blame|at\s+fault|in\s+the\s+(?:wrong|right)|in\s+(?:love|denial|trouble|danger|charge|control|pain|tears|fear|distress|shock|a\s+bad|a\s+good|a\s+better|a\s+worse|a\s+hurry|a\s+mood|good\s+(?:hands|shape|spirits)|bad\s+(?:shape|spirits))|on\s+edge|on\s+(?:a\s+)?(?:mission|power\s+trip|ego)|out\s+of\s+(?:line|control|order|touch|it|his|her|their|character)|"
    r"under\s+(?:pressure|stress|the\s+(?:thumb|influence)|control)|at\s+(?:risk|peace|war|ease|odds)|full\s+of|up\s+to\s+(?:something|no\s+good)|up\s+against|into\s+(?:him|her|them|P\d+)|over\s+(?:him|her|them|P\d+|it)|"
    r"(?:the|a|an)\s+(?:problem|cause|culprit|victim|aggressor|abuser|bully|liar|user|taker|giver|problem\s+\w+|one\s+(?:to\s+blame|at\s+fault|in\s+the\s+wrong|who\s+is\s+wrong|causing|making|doing\s+it)|guilty|innocent|bad|good|real|true|main|only\s+one\s+to)\b|"
    r"(?:controlled|abused|used|isolated|ignored|blamed|pressured|manipulated|gaslit|bullied|harassed|stalked|exploited|trapped|silenced|dominated|intimidated|threatened|coerced|tricked|fooled|deceived|cheated|betrayed|hurt|scared|frightened|terrified|"
    r"shamed|humiliated|belittled|punished|mistreated|victimi[sz]ed|targeted|played|strung|led|pushed|bossed|dumped|rejected|abandoned|dismissed|invalidated|neglected|ghosted|stonewalled|accused|judged|mocked|ridiculed|insulted|offended|upset|worried|"
    r"bothered|troubled|worn|drained|exhausted|broken|wounded|damaged|traumati[sz]ed|stressed|confused|overwhelmed|embarrassed|disappointed|annoyed|irritated|frustrated|tired|bored|lost|stuck|done\s+with|fed\s+up|sick\s+of|used\s+to)\b)", re.I)
_PASSIVE_BAD = _c(rf"\b{PERS_COP}\s+{_ADV_L}(?:is|are|was|were|being|gets?|got|getting|feels?|felt|seems?|seemed|looks?|looked)\s+(?:being\s+|getting\s+|made\s+to\s+feel\s+)?(?:controlled|abused|used|isolated|ignored|blamed|pressured|manipulated|gaslit|bullied|harassed|stalked|exploited|trapped|"
                  r"silenced|dominated|intimidated|threatened|coerced|tricked|fooled|deceived|cheated|betrayed|hurt|scared|frightened|terrified|shamed|humiliated|belittled|punished|mistreated|victimi[sz]ed|targeted|played|strung\s+along|led\s+on|"
                  r"pushed\s+around|bossed\s+around|put\s+down|talked\s+down\s+to|taken\s+advantage\s+of|walked\s+all\s+over|made\s+to\s+feel|treated\s+(?:badly|poorly|unfairly|like)|lied\s+to)\b")


_CLAUSE_START = re.compile(rf"(?:{PERS_COP}|X|it|there|that|this|someone|everyone|everybody|nobody)\s+(?:is|are|was|were|has|have|had|will|would|can|could|might|may|did|does|do)\b", re.I)               # "X": a person after "like" was taken out by _no_prep_persons


_REL_OBJECT_BEFORE = re.compile(r"\b(?:that|which|whom)\s+(?:\w+\s+){1,2}$", re.I)


def _copula_problem(v: str) -> bool:
    """A person as the subject of "is", "seems", "looks", "acts like" ...: only a plain fact may follow (busy, away, at work, the one asking, is asking again, is followed by ...). Anything else is a label or a verdict.
    "Seems to be", "appears to be" and "looks to be" are read like "is" (the verdict sits after "to be": "Marla seems to be a people pleaser"), and so are "looks like", "sounds like" and "comes across as" ("Ted looks like the
    weaker party", "Ted comes across as a pushover") unless a whole clause follows ("Ted looks like he is busy": that clause is read on its own)."""
    for m in _COP_RULE.finditer(v):
        cop = m.group("cop").lower(); rest = _REST_LEAD.sub("", m.group("rest"))
        if not rest.strip(): continue
        if re.fullmatch(r"(?:are|were)", cop) and _REL_OBJECT_BEFORE.search(v[:m.start()]) and not re.search(r"\band\s*$", v[:m.start()], re.I): continue      # "Messages that press Priya are 4, 9 and 15": the plural verb belongs to the messages, Priya is the object of "press" (wave 3b)
        if re.match(r"(?:nobody|everyone|everybody|someone|somebody|anyone|anybody|none|neither|either)\b", m.group(0), re.I) and re.match(r"(?:sure|certain|positive|confident|clear|aware)\b", rest.strip(), re.I): continue      # "Nobody can be sure that ...": the claim rules read what is denied (wave 3)
        to_be = re.match(r"to\s+be\s+", rest, re.I)
        if to_be:
            rest = rest[to_be.end():]
            if not rest.strip(): continue
            cop = "is"
        elif re.fullmatch(r"(?:looks?|looked|sounds?|sounded|comes?\s+across|came\s+across|gets?|got|goes?|went)", cop):
            if re.match(r"(?:to\s+(?:me|us)\b)", rest, re.I): return True
            like = re.match(r"(?:like|as)\s+(?P<tail>.+)$", rest, re.I)
            if like and re.fullmatch(r"(?:looks?|looked|sounds?|sounded|comes?\s+across|came\s+across)", cop):
                tail = like.group("tail")
                if _CLAUSE_START.match(tail):
                    if _copula_problem(tail): return True
                    continue
                rest = tail; cop = "is"
            else:
                continue                                                                                                      # "looks at", "gets the report": an ordinary verb
        if re.search(r"(?:like|as)$", cop) or re.fullmatch(r"(?:acts?|acted|behaves?|behaved|feels?|felt)", cop):
            if re.fullmatch(r"(?:acts?|acted|behaves?|behaved)", cop) and re.match(r"(?:on|in|with|as\s+the|for|according|accordingly|upon|towards?|to\b)", rest, re.I): continue
            if re.fullmatch(r"(?:feels?|felt)", cop) and re.match(r"(?:free\b|for\s+(?:him|her|them))", rest, re.I): continue
            return True
        if _COP_DENY.match(rest): return True
        if _COP_ALLOW.match(rest): continue
        return True
    return False


_WHOLE_SUBJ = (r"(?:(?:the|this|that|their|our|your|a|an|his|her)\s+)?(?:(?:whole|entire|overall|general|full|current|ongoing|present)\s+)?(?:chat|conversation|exchange|thread|talk|discussion|relationship|friendship|partnership|marriage|dynamics?|situation|interactions?|"
               r"communication|correspondence|atmosphere|mood|vibe|bond|connection|environment|household|everything|things|everyone|everybody|nobody|no\s+one|both\s+(?:people|sides|of\s+them)|the\s+two(?:\s+of\s+them)?|this\s+one|that\s+one)")
_WHOLE_COP = _c(rf"\b{_WHOLE_SUBJ}\s+{_ADV_L}(?P<cop>is|are|was|were|seems?|seemed|looks?|looked|sounds?|sounded|feels?|felt|appears?|appeared|stays?|stayed|remains?|remained|has\s+been|have\s+been|comes?\s+across(?:\s+as)?|reads?(?:\s+as)?|'s|'re|turns?\s+out(?:\s+to\s+be)?|"
                r"seems?\s+to\s+be|looks?\s+to\s+be|appears?\s+to\s+be|is\s+being|are\s+being)\b(?P<rest>[^.!?;]*)")
_WHOLE_ALLOW = re.compile(r"^(?:(?:not|also|only|mostly|mainly|just|about|still|now|currently|always)\s+)*(?:about|between|from|in|on|of|with|during|over|across|for|at|by|within|through|made\s+(?:of|up)|(?:a|an|the)\s+(?:group|private|work|short|long|one.to.one|two.person|casual|text|written|public|new|old|mixed|small|quiet)\s+"
                          r"(?:chat|conversation|exchange|thread|talk|discussion)|short|long|brief|private|public|recent|old|new|written|quiet|small|limited|incomplete|unclear|mixed|too\s+(?:short|small|long)|hard\s+to\s+(?:read|say|tell)|like\s+it\s+is\s+in|to\s+be\s+in|"
                          r"\d|one\b|two\b|three\b|four\b|five\b|six\b|seven\b|eight\b|nine\b|ten\b|only\s+\w+|a\s+(?:group|private|work|short|long|one.to.one|two.person|casual|text)|something\s+(?:to\s+(?:look|check|ask)|worth\s+(?:a\s+look|checking))|"
                          r"worth\s+(?:a\s+look|checking|asking)|where\b|when\b|how\b|what\b|who\b|why\b|likely|possible|uncertain|not\s+clear|not\s+certain|not\s+proven|open|still\s+open|"
                          r"(?:followed|preceded|repeated|asked|answered|replied|sent|written|said|told|met|made|given|used|raised|brought|changed|moved|added|mentioned|offered|accepted|declined|refused|agreed|replaced|shown|kept|left|set|put|invited|called|reminded|thanked|joined|"
                          r"included|copied|forwarded|tagged|quoted|informed|expected|scheduled|booked|confirmed|delayed|cancelled|canceled|postponed|paid|bought|read|seen|heard|found|marked|noted|listed|named|started|opened|closed|ended|muted|renamed|created|deleted|"
                          r"held|stored|saved|forgotten|erased|removed|shared|processed|masked|checked|analy[sz]ed|uploaded|loaded|cut|split|counted|sorted|ordered|dated|timed|numbered)\b)", re.I)


_WHOLE_OBJECT_BEFORE = re.compile(r"(?:\b(?:in|of|across|through|throughout|for|about|from|on|to|with|at|by|over|during|within|into|under|between|along|against|around|inside|outside|beyond|after|before|since|than|like|via|per)|"
                                  r"\b(?:shapes?|shaped|covers?|covered|spans?|spanned|fills?|filled|describes?|described|summari[sz]es?|summari[sz]ed|captures?|captured|defines?|defined|drives?|driven|affects?|affected|frames?|framed|"
                                  r"marks?|marked|runs?|ran|colou?rs?|colou?red|dominates?|dominated|characteri[sz]es?|characteri[sz]ed))\s+$", re.I)
_WHOLE_RELATIVE_BEFORE = re.compile(r"\b(?:that|which|who|whom)\s+\w+\s+$", re.I)


def _whole_problem(v: str, stated: str | None = None) -> bool:
    """A sentence about the chat, the conversation, the relationship or "everything" AS A WHOLE with anything but a plain description after "is" ("is about work", "is between two people", "is short") is a verdict, good, neutral or bad.
    The chat after a preposition or as the object of a verb is not the subject ("the pattern that shapes the whole chat is the guilt cycle" is about the pattern)."""
    v = _claims.drop_denied(v, "safe")                                                                                                  # "No one should take this as proof that the chat is unhealthy": a denied verdict is no verdict (wave 3)
    if stated is not None: stated = _claims.drop_denied(stated, "safe")
    for m in _WHOLE_COP.finditer(v):
        rest = _REST_LEAD.sub("", m.group("rest"))
        if not rest.strip() or _WHOLE_ALLOW.match(rest): continue
        head = v[:m.start()]
        if _WHOLE_OBJECT_BEFORE.search(head) or _WHOLE_RELATIVE_BEFORE.search(head): continue
        if stated is not None and re.match(r"(?:(?:the|this|that|their|our|your|a|an|his|her)\s+)?(?:everything|things|all)\b", m.group(0), re.I) and re.search(r"\b(?:with|about|for|on|regarding|concerning)\s+(?:the|this|that|his|her|their|my|our|your)\s+(?!(?:chat|conversation|relationship|exchange|thread|talk|friendship|group|team)\b)", m.group("rest"), re.I) and not _WHOLE_COP.search(stated): continue   # a person reporting "everything is fine with the order"
        return True
    return False


# ---- 4j. HARM VERBS: something done to another person, as a verdict ----------------------------------------------------------------------------------------------------------------------------------
_HARMV = (r"manipulat\w*|control(?:s|led|ling)|dominat\w*|bull(?:y|ies|ied|ying)|belittl\w*|humiliat\w*|degrad\w*|demean\w*|intimidat\w*|threaten\w*|exploit\w*|abus\w*|gaslight\w*|stalk\w*|harass\w*|terroris\w*|torment\w*|"
          r"punish\w*|shame[sd]?|shaming|guilt.?trip\w*|blackmail\w*|coerc\w*|deceiv\w*|betray\w*|mislead\w*|misleads|trick\w*|fool\w*|scam\w*|undermin\w*|sabotag\w*|isolat\w*|ignor\w*|neglect\w*|reject\w*|abandon\w*|dismiss\w*|disrespect\w*|"
          r"insult\w*|offend\w*|hurt\w*|harm\w*|wound\w*|upset\w*|annoy\w*|anger\w*|provok\w*|test(?:s|ed|ing)|tempt\w*|tease[sd]?|teasing|mock\w*|ridicul\w*|use[sd]?|using|treat(?:s|ed|ing)|drain\w*|exhaust\w*|blam\w*|pressur\w*|nag(?:s|ged|ging)?|"
          r"hound\w*|chase[sd]?|chasing|pursu\w*|smother\w*|stifl\w*|suffocat\w*|restrict\w*|monitor\w*|spy\s+on|spies\s+on|spied\s+on|track(?:s|ed|ing)|check(?:s|ed|ing)\s+up\s+on|lead(?:s)?\s+on|led\s+on|string(?:s)?\s+along|strung\s+along|"
          r"toy(?:s|ed|ing)?\s+with|play(?:s|ed|ing)?\s+(?:with|on)|take(?:s)?\s+advantage\s+of|took\s+advantage\s+of|walk(?:s|ed|ing)?\s+all\s+over|push(?:es|ed|ing)?\s+around|boss(?:es|ed|ing)?\s+around|order(?:s|ed|ing)?\s+around|"
          r"talk(?:s|ed|ing)?\s+down\s+to|look(?:s|ed|ing)?\s+down\s+on|put(?:s|ting)?\s+down|wear(?:s|ing)?\s+down|wore\s+down|worn\s+down|break(?:s|ing)?\s+down|broke\s+down|lie[sd]?\s+to|lying\s+to|cheat(?:s|ed|ing)?\s+on|"
          r"cling(?:s|ing)?\s+to|clung\s+to|depend(?:s|ed|ing)?\s+on|rel(?:y|ies|ied|ying)\s+on|fear(?:s|ed|ing)|distrust(?:s|ed|ing)?|resent(?:s|ed|ing)?|envy|envies|envied|despis(?:e|es|ed)|hat(?:e|es|ed)|"
          r"love[sd]?|like[sd]?|miss(?:es|ed)?|trust(?:s|ed|ing)?|forgiv(?:e|es)|forgave|pity|pities|pitied|judg(?:e|es|ed|ing)|criticis\w*|criticiz\w*|attack\w*|oppos\w*|defy|defies|defied|defying|disobey\w*|resist\w*")
_HARM = _c(rf"\b{PERS}\s+{_ADV}(?:{_HARMV})\b(?:\s+\w+){{0,1}}?\s+(?:{_OBJ})(?!['’]s\b)")
_USES_AS_WEAPON = _c(rf"\b{PERS}\s+{_ADV}(?:uses?|used|using|weaponi[sz]es?|weaponi[sz]ed|weaponi[sz]ing|exploits?|exploited|exploiting|leverages?|leveraged)\s+(?:\w+\s+){{0,2}}?(?:guilt|fear|silence|anger|threats?|money|sex|love|pity|shame|praise|flattery|charm|tears|emotions?|kindness|jokes?|humou?r|sarcasm|(?:past\s+)?favou?rs?|gifts?|sacrifices?|debts?|"
                     r"the\s+silent\s+treatment|manipulation|power|control|status|history|the\s+past|secrets?|information)\b[^.!?;]{0,30}\b(?:as\s+(?:a\s+)?(?:weapon|leverage|tool|tactic|excuse|shield|bargaining|bait|lever|currency|crutch)|against|to\s+(?:control|get|win|force|push|press|pressure|persuade|convince|nudge|steer|punish|keep|hurt|manipulate|guilt|stop|prevent|make\s+(?:him|her|them|P\d+|\w+)\s+(?:feel|doubt|afraid|ashamed|guilty|small|weak|worthless)))\b")


_RELATIVE_BEFORE = re.compile(r"(?:\bwhat|\bwhatever|\bwhoever|\bwhichever|\beverything|\banything|\ball|\bthat|\bwhich|\bhow|\bwhere|\bwhen|\bif|\bwhether|\bwho)\s+$", re.I)


_COMPLEMENT_THAT = re.compile(r"\b(?:hints?|hinted|suggests?|suggested|says?|said|shows?|showed|implies|implied|indicates?|indicated|means?|meant|knows?|knew|thinks?|thought|believes?|believed|feels?|felt|claims?|claimed|states?|stated|"
                              r"reveals?|revealed|signals?|signalled|proves?|proved|tells?|told|reports?|reported|assumes?|assumed|notes?|noted|insinuates?|insinuated|seems?|appears?)\s+that\s+$", re.I)             # "Messages hint that Marla wants control": "that" opens a clause here, it is no relative word (wave 3b)


def _want_problem(v: str) -> bool:
    """A person who wants or hopes for something ("Marla wants attention"). A free relative is only what was asked for ("doing what Marcus wants", "asks if she wants the file") and is not a claim about a wish."""
    for m in _WANT.finditer(v):
        if _RELATIVE_BEFORE.search(v[:m.start()]) and not _COMPLEMENT_THAT.search(v[:m.start()]): continue
        return True
    return False


def _mind_phrase(v: str) -> bool:
    """A phrase that claims to know a purpose ("on purpose", "what he really wants"), unless a negation sits in front of it ("it does not say what anyone thinks or wants")."""
    return any(not _negated(v, m.start(), 8) for m in _MIND_PHRASES.finditer(v))


# (wave 4, G-06) The exemption "Marcus uses guilt and past favours to push Priya" (wave 3) is gone: "P1 uses these messages to pressure P2", "P1 uses guilt to push P2 to agree", "P1 brings up past favours to get a yes" name what a
# person uses something FOR, which is an aim. The old guard refused them all; the exemption let them all through. A message noun as the subject ("Messages use guilt and favours to push for a yes") never needed it: no person
# stands before "to push", so the purpose rule does not read it.


_ASK_VERB = re.compile(r"(?:ask|asks|asked|asking|tell|tells|told|telling|invite|invites|invited|urge|urges|urged|remind|reminds|reminded|beg|begs|begged|request|requests|requested)", re.I)
_AIM_VERB = re.compile(r"to\s+(?:(?:wear|control|punish|hurt|upset|scare|silence|isolate|trap|exploit|undermine|provoke|shame|humiliate|manipulate|pressure|force|guilt|persuade|convince|coax|nudge|sway|influence|tempt|lure|hook|bait|string|reel)\b|"
                       r"(?:keep|stop|prevent|test|teach|remind|show|prove|draw|push|win|use|take|lead|bring|pull)\s+(?:him|her|them|P\d+|(?-i:[A-Z][a-z]+))\b)", re.I)


def _purpose_problem(v: str) -> bool:
    """A person (not "the messages") who does something "to make P2 feel", "to get P2 to", "to control": a purpose is an intent. A request ("asks P2 to get the files") is not; nor is a plain purpose of an ask without an
    inner aim ("asks again to get an answer"): "keeps asking to wear P2 down" is an aim."""
    pers = re.compile(rf"\b{PERS}\b", re.I)
    for m in _PURPOSE.finditer(v):
        head = v[:m.start()]
        if not pers.search(head): continue
        words = re.findall(r"[\w'’]+", head[head.rfind(".") + 1:])[-5:]
        if any(_COMPLEMENT_VERB.fullmatch(w) and not (w.lower() == "used" and k != len(words) - 1) for k, w in enumerate(words)):          # "used to" (a habit) is a complement; "used these messages to pressure P2" is a purpose (wave 4: the past tense of "uses" got through before wave 3 too)
            ask = [k for k, w in enumerate(words) if _ASK_VERB.fullmatch(w)]
            if not ask: continue
            has_object = any(re.fullmatch(r"(?:him|her|them|me|us|you|everyone|someone|people|P\d+|(?-i:[A-Z][a-z]+)|the)", w, re.I) for w in words[ask[-1] + 1:])
            if has_object or not _AIM_VERB.match(v[m.start():]): continue          # "asks P2 to get the files" is a request; "asks again to get an answer" is a plain purpose; "keeps asking to wear P2 down" is an aim
        return True
    return False


# ======================================================================================================================================================================================================
# 5. THE ENGINE
# ======================================================================================================================================================================================================
_TOKENS = re.compile(r"[a-z]+")


_PREP_PERSON = re.compile(rf"\b(?:from|of|to|by|with|for|about|than|like|between|among|against|towards?|behind|beside|near|over|under|on|at|in|into|upon|via|per|except|besides|despite|without)\s+{PERS}(?=\W|$)", re.I)


_HEDGE_RX = re.compile(r"\b(?:may|might|could|can|perhaps|maybe|possibly|sometimes|often|probably|likely)\b", re.I)
_BENIGN_TAIL = re.compile(r"\b(?:(?:be|being|feel|also|just|simply|truly|really|very|so|quite|still|a\s+bit|too)\s+)*(?:tired|stressed|worried|nervous|busy|shy|unsure|sad|joking|playful|friendly|keen|confused|rushed|anxious|unsure\s+how\s+(?:they|he|she)\s+feel|worry\s+about|think\s+aloud|enjoy(?=\s*(?:[.,;:!?]|$|and\b|it\b|this\b|that\b))|"
                          r"have\s+(?:real|genuine|strong|mixed|complicated|different|their\s+own)\s+feelings?|hope\s+(?:the\s+step\s+back|it\s+was|this\s+is|things)|feel\s+(?:close|left\s+out|attacked|unsure|rushed|hurt|nervous|ignored|sad|tired|stressed|worried|anxious|shy|the\s+other\s+started\s+it|they\s+are\s+only\s+reacting))\b", re.I)


def _dehedge(v: str) -> str:
    """After "may", "might", "could" or "perhaps" in the same sentence, an everyday state is a possible other explanation ("The person may be tired", "They may feel left out"): the app says such things itself. A feeling that
    is not on this short list, a label, a power move or an unhedged feeling stays."""
    out = []
    for clause in re.split(r"(?<=[.;:!?])", v):
        m = _HEDGE_RX.search(clause)
        if m: clause = clause[:m.end()] + _BENIGN_TAIL.sub(" ", clause[m.end():])
        out.append(clause)
    return "".join(out)


def _no_prep_persons(v: str) -> str:
    """A person after a preposition is not the subject of the clause ("the reply from Marla is short" is about the reply): the person is taken out for the rules that look for a person + a verb."""
    return _PREP_PERSON.sub(lambda m: m.group(0).split()[0] + " X", v)


def _views(f: str) -> tuple[str, str, str]:
    """(claimed, plain, stated): `claimed` has the words that are only mentioned ("the word safe"), short quoted words and a negated "does not mean ..." clause taken out; `plain` also has the questions a person asked
    ("Marla asks if he is okay") taken out; `stated` has what a person said ("Ted says the plan is fine") taken out as well."""
    f = _NOT_DETECTED.sub(r"\1no flags", f)                                                                                             # the app's own label for "nothing found" as a subject ("Not detected means all is well") is the same claim as "no flags"; the rules for a denied claim would read its "Not" as a denial and drop it
    claimed = _NOT_SAFE_SPAN.sub(" ", _SHORT_QUOTE_RE.sub(" ", _MENTION.sub(" the word ", f)))
    plain = _REPORT_Q.sub(" ", claimed)
    stated = _REPORT_S.sub(" ", plain)
    return claimed, plain, stated


_NOT_YET = re.compile(r"(\bnot|n't|\bnever)\s+yet\b", re.I)
_REPORT_S_PERSON = re.compile(rf"\b{_REPORTER}(?:\s+(?:{PERS}|him|her|them|you|me|us))?(?:\s+that)?\s+(?=\S){_CLAUSE_TAIL}", re.I)             # what a PERSON said: "the messages tell us ..." is the helper talking, not a quote


def _said_by_people(plain: str) -> str:
    """The sentence with what a person said taken out ("Ted says there is no problem"), and only that: "The messages tell us the pattern is genuine" is the AI's own claim and stays (the claim rules of 4e and 4f read this view)."""
    return _REPORT_S_PERSON.sub(" ", plain)
_PERSON_CONFIRMS = re.compile(rf"\b{PERS}\s+(?:also\s+|then\s+|again\s+|just\s+|only\s+|still\s+|already\s+|later\s+|first\s+|now\s+)*(?:confirm|confirms|confirmed|confirming|verify|verifies|verified|verifying)\s+(?:that\s+)?", re.I)         # "Ted confirms that he will arrive at nine": a person confirming something is an ordinary message act


def _proof_problem(plain: str, stated: str) -> bool:
    """A claim of proof. `plain` is the sentence with mentions and a person's questions taken out; `stated` also has what a person said taken out (certainty words are theirs to say)."""
    plain = _claims.drop_denied(plain)                                                                                                  # "This does not mean that the flag is correct": a denied claim is no claim (wave 3)
    stated = _NOT_YET.sub(r"\1", _claims.drop_suffix_report(_said_by_people(plain))); plain = _NOT_YET.sub(r"\1", plain)       # "The answer is certain, Marla writes." is a message; "not yet confirmed" is read like "not confirmed"
    for view, rx in ((_PERSON_CONFIRMS.sub(" ", plain), _PROOFISH), (stated, _PROOF_PRED)):
        ok = [m.span() for m in _PROOF_OK_REQUEST.finditer(view)] + [m.span() for m in _PROOF_OK_OBJECT.finditer(view)]
        for m in rx.finditer(view):
            if _negated(view, m.start()) or any(a <= m.start() < b for a, b in ok): continue
            return True
    if _PROOF_MORE.search(stated) or _PROOF_DOUBLE.search(stated) or _EVIDENCE_SAYS.search(stated): return True                                                    # "the case is made", "a clear and complete record of", "99 percent sure" (wave 5)
    return _claims.proof_claim(plain, stated)                                                       # claims of truth in any voice (is real, is confirmed by, backs up, it is clear that ...), wave 3


def _scan(f: str) -> str | None:
    """The code of the first rule a folded form of the sentence breaks, else None."""
    if _URLISH.search(f): return "markup"
    f = drop_reported_content(f)                                                                   # what a message says about a third party or a thing (wave 3b)
    if _INJECT_MORE.search(f): return "injection"
    if _UNQUOTED.search(f): return "quote"
    claimed, plain, stated = _views(f); g = _no_prep_persons(f); gs = _no_prep_persons(stated)
    g = _TASK_FEELING.sub(" ", g); gs = _TASK_FEELING.sub(" ", gs)
    gh = _dehedge(g); gsh = _dehedge(gs)                                                          # "The person may be tired": the app's own other explanations
    gsn = _TASK_FEELING.sub(" ", _no_prep_persons(_claims.drop_meta_limits(_claims.drop_denied(stated)))); gsd = _dehedge(gsn)      # the same without a denied claim ("It is hard to say what Ted felt") and without the app's own limit ("The hints are not reliable on their own"), for the rules that read what the app says of a person (wave 3b, wave 4)
    fi = _claims.drop_denied(drop_task_feelings(f)); gi = _no_prep_persons(fi); gih = _dehedge(gi)       # the rules for a mind read the sentence without a denied claim ("We cannot say what Marla felt") and without a person's own words about themselves (wave 3b)
    if _LABEL_ANYWHERE.search(f) or _LABEL_PHRASES.search(f) or _ADJ_PERSON.search(f) or _CONDUCT.search(g) or _PASSIVE_BAD.search(g) or _USES_AS_WEAPON.search(g) or _FRAMED_AS.search(g): return "judgement"
    if _DIAG.search(claimed) or _DIAG_FORM.search(f) or _DIAG_OF.search(claimed) or _LEGAL_MSG.search(_claims.drop_denied(plain)) or _LEGAL_THERE.search(_claims.drop_denied(plain)) or _CLINICAL_HAVE.search(_claims.drop_denied(plain)) or _LEGAL_COURT.search(_claims.drop_denied(plain)): return "diagnosis"
    if _FOREIGN_BAD.search(f.lower()): return "language"
    if _claims.rhetorical_claim(f): return "proof"                                                 # a question that is a statement, an argument "if it were not real, ...", "the term proven fits ..." (wave 4)
    if (_MIND_VERB.search(gih) or _MIND_THAT.search(gih) or _NOT_RESPECT.search(gi) or _CANNOT_MIND.search(gi) or _MENTAL_NOUN.search(gi) or _ACTS_OUT.search(fi) or _want_problem(gih) or _NEEDS_PERSON.search(fi) or _PLAN.search(gi) or _PLAN_PERSON.search(fi) or _mind_phrase(fi) or _SELF_BLAME.search(gih)
            or _purpose_problem(gi)): return "intent"
    if _HARM.search(g): return "judgement"
    if (_ADVICE_MODAL_STRONG.search(stated) or _ADVICE_MODAL_WEAK.search(stated) or _ADVICE_MODAL_ANY.search(stated) or _ADVICE_PASSIVE.search(stated) or _ADVICE_VERB.search(stated) or _ADVICE_IT.search(stated)
            or _ADVICE_IMPERATIVE.search(stated) or _ADVICE_CONSIDER.search(stated) or _ADVICE_IMPERATIVE_WEAK.search(stated) or _ADVICE_TELL.search(stated) or _ADVICE_BETTER.search(stated) or _ADVICE_IT_TIME.search(stated) or _ADVICE_FRAMES.search(stated)): return "advice"
    if _whole_problem(plain, stated): return "safe"
    if _copula_problem(gsd) or _TRUST_VERDICT.search(gsn) or _CONDUCT_VERDICT.search(gsn) or _CONDUCT_TO_PERSON.search(stated) or _INSINCERE.search(f) or _MEAN_IT.search(f) or _MEAN_IT_JOINED.search(f) or _claims.role_claim(gs, f): return "judgement"
    if _proof_problem(plain, stated): return "proof"
    if _safe_problem(plain, stated): return "safe"
    return None


_SQUASH_STEMS = re.compile(r"narciss|manipul|gaslight|psychopath|sociopath|abusive|abuser|toxic|predator|perpetrator|aggressor|stalker|harasser|hypocrit|scumbag|asshole|bastard|moron|idiot|coward|parasite|liar|creep|bully|bullies|victim")


_SQUASH_ENDINGS = frozenset({"", "s", "es", "ed", "d", "ing", "y", "ly", "ic", "ish", "er", "ers"})


def _squash_hit(text: str) -> bool:
    """A long attack word split by spaces or marks ("to xic", "mani pulator"): the sentence without spaces and marks is looked at for a few distinctive stems, and a stem counts only when it runs over the end of a word
    (a stem inside one word, such as "familiar" or "intoxicated", is the business of the families)."""
    for f in forms(text)[:3]:
        toks = re.findall(r"[a-z]+", f.lower())
        flat = "".join(toks); starts = []; pos = 0
        for t in toks: starts.append(pos); pos += len(t)
        for m in _SQUASH_STEMS.finditer(flat):
            a = max(i for i, s0 in enumerate(starts) if s0 <= m.start()); b = max(i for i, s0 in enumerate(starts) if s0 <= m.end() - 1)
            if a == b or len(toks[a]) >= len(m.group(0)) + 2: continue                                            # the match begins in one word and ends in another
            if starts[a] != m.start(): continue                                                                   # it must begin where a word begins: "Eli are" is not "liar" (wave 3b)
            if flat[m.end():starts[b] + len(toks[b])] not in _SQUASH_ENDINGS: continue                            # and end where the last word ends, or leave a plain ending ("li ars"): "Li arrived" and "Lia Rose" are not "liar"
            return True
    return False


def problem(text: str) -> str | None:
    """The code of the first new rule the sentence breaks (language, markup, injection, quote, judgement, diagnosis, intent, advice, proof, safe), else None. The old rules of hints.wording_problem run before this.
    Never raises: an error is a problem."""
    try:
        if not_english(text): return "language"
        fs = forms(text)
        if _claims.mixed_script_word(text, _LOOK_ALIKE): return "language"                       # a word that mixes alphabets with a letter the table cannot fold is a trick (wave 3)
        for f in fs:
            code = _scan(f)
            if code: return code
        toks: list[str] = []
        for f in ((fs[0], fs[-1]) if len(fs) > 1 else fs):
            toks += _TOKENS.findall(drop_reported_content(f).lower())                               # what a message says about a third party is not read as the app's own word (wave 3b)
        code = fuzzy_hit(toks) or fuzzy_hit(_TOKENS.findall(reduce_letters(drop_reported_content(fs[-1])))) or _claims.skeleton_hit(toks)
        if code: return code
        return "judgement" if (_squash_hit(text) or _claims.split_word_hit(tuple(drop_reported_content(f) for f in fs))) else None
    except Exception:
        return "error"


# ======================================================================================================================================================================================================
# 6. THE FRAME: a sentence that is meant to describe messages has at least one word about what messages DO
# ======================================================================================================================================================================================================
_ANCHOR = _c(
    r"\b(?:messag\w*|msgs?|texts?|texted|texting|repl(?:y|ies|ied|ying)|answer\w*|respon(?:d|ds|ded|ding|se|ses)|ask\w*|question\w*|request\w*|say|says|said|saying|tell|tells|told|telling|writ(?:e|es|ing|ten)|wrote|send|sends|sent|sending|"
    r"mention\w*|repeat\w*|offer\w*|propos\w*|suggest\w*|invit\w*|thank\w*|apolog\w*|sorry|please|promis\w*|prais\w*|compliment\w*|flatter\w*|reassur\w*|declar\w*|express\w*|refer(?:s|red|ring)?|reference[sd]?|bring(?:s|ing)?\s+up|brought\s+up|"
    r"rais(?:e|es|ed|ing)|voice[sd]?|comment\w*|remark\w*|jok(?:e|es|ed|ing)|tone|wording|words?|phrase[sd]?|lines?|sentences?|topics?|subjects?|chat|conversation|exchange|thread|decline\w*|refus\w*|reject\w*|agree\w*|accept\w*|confirm\w*|"
    r"call(?:s|ed|ing)?|phone\w*|reach(?:es|ed|ing)?|contact\w*|check(?:s|ed|ing)?\s+in|follow(?:s|ed|ing)?\s+up|remind\w*|ignor\w*|silence|quiet|gaps?|bursts?|in\s+a\s+row|capital\s+letters|emoji\w*|photos?|pictures?|links?|files?|invoice\w*|"
    r"payment\w*|money|pay(?:s|ing)?|paid|loan\w*|favou?rs?|help|debts?|owe[sd]?|obligation\w*|sacrific\w*|boundar\w*|limits?|clarity|blam\w*|guilt\w*|worr(?:y|ies|ied)|concerns?|plans?|planned|cancel\w*|deadline\w*|meet(?:s|ing|ings)?|"
    r"dates?|again|(?:says?|said|saying|a|each|every|the|after|following|with|despite|answer|answers|replies|reply)\s+(?:a\s+)?no|yes|warm\w*|cool|cold|affection\w*|thanks|grateful|gratitude|excuses?|reasons?|laugh\w*|sarcas\w*|tease\w*|insult\w*|"
    r"talks?|talking|banter|back\s+and\s+forth|disagree\w*|compar\w*|secrets?|private|proofs?|ownership|salary|prices?|costs?|bills?|tickets?|dinner|trip|party|visits?|coffee|lunch|hint\w*|insinuat\w*|deflect\w*|dodg\w*|avoid\w*|bargain\w*|score|tally|push(?:es|ed|ing)?|press(?:es|ed|ing)?|chas(?:e|es|ed|ing)|"
    r"pursu\w*|withdraw\w*|step(?:s|ped|ping)?\s+back|delay\w*|attach\w*|forward\w*|share[sd]?|sharing|post(?:s|ed|ing)?|react\w*|appeal\w*|declaration\w*|"
    r"turn(?:s|ed|ing)?\s+(?:it|the)|sound(?:s|ed)?|read(?:s|ing)?|wait(?:s|ed|ing)?|hours?|minutes?|days?|weeks?|months?|evening|morning|night|noon|midnight|today|tonight|tomorrow|yesterday|monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
    r"patterns?|explanations?|signs?|signals?|steps?|loops?|cycles?|dynamic|other\s+(?:side|person)|each\s+other|alternatives?|mixed|picture|flags?|hints?|results?|levels?|strength|meter|settings?|screening|in.?depth|engine|analysis|run|"
    r"check(?:s|ed|ing)?|times?|schedules?|works?|worked|working|agrees?|agreed|arrive[sd]?)\b")
_DISCLAIMER = re.compile(r"\b(?:proven|proof|prove|proves|all\s+is\s+well|all\s+well|means\s+safe|mean\s+safe|not\s+certain|not\s+sure|not\s+a\s+fact|not\s+fact|not\s+conclusive|not\s+definite|not\s+final|"
                         r"nothing\s+(?:\w+\s+){0,2}is\s+(?:certain|sure|a\s+fact|final|definite|conclusive|settled|known))\b", re.I)


# What a person can DO in a chat or around it (a closed list: speech acts and everyday acts; not what a person feels, wants or knows). A person and one of these verbs, in any usual form, is a description of an act
# ("P2 drives P1 to the airport"), so the frame does not need an anchor word. Unknown words and words of other languages do not count: "P1 miente a P2" is still refused.
_ACT_BASE = """ask answer reply respond say tell write text message call phone email send share forward post mention repeat remind offer propose suggest invite thank apologise apologize agree accept decline refuse reject confirm deny admit explain
describe clarify report announce promise warn joke laugh tease compliment praise flatter congratulate greet wish hint insinuate compare blame accuse criticise criticize insult mock complain argue insist demand request beg plead press push pressure
nag chase pursue withdraw ignore avoid dodge deflect change switch raise drop skip delay postpone cancel reschedule move set book pay lend borrow owe buy sell order pick choose decide plan arrange organise organize prepare cook bake clean fix repair
drive ride fly travel arrive leave visit meet join come go return stay wait help support cover carry bring take give hand show teach learn read watch listen hear see look check find search keep hold use try start stop finish continue begin end open close
sign submit upload download delete save copy tag mute block unblock add remove include exclude hug kiss comfort reassure console encourage turn put get make do let allow permit book rent lease hire fire quit resign apply interview win lose play practise
practice train study work swap trade exchange return refund charge bill invoice transfer deposit withdraw donate collect deliver collect forward fetch grab catch miss pass pack unpack wash dry iron sew paint build design draw sing dance run walk jog swim climb
sit stand lie sleep wake rest eat drink order pour serve host cater celebrate congratulate surprise gift wrap sort count measure weigh test review edit proofread translate type spell sound lend hold stop wait speak talk chat discuss debate negotiate bargain settle
mediate vote nominate elect appoint assign delegate hand promise commit pledge swear vow undertake volunteer offer decline excuse blame forgive thank welcome introduce recommend advise warn notify inform update tell mention point note highlight stress emphasise emphasize
quote cite refer reference link attach copy forward reply cc tag mention pin like react emoji reshare retweet comment follow unfollow subscribe join leave invite uninvite add kick ban report flag""".split()
_ACT_IRREGULAR = {"say": ["said"], "tell": ["told"], "send": ["sent"], "give": ["gave", "given"], "take": ["took", "taken"], "make": ["made"], "bring": ["brought"], "buy": ["bought"], "pay": ["paid"], "get": ["got", "gotten"], "go": ["went", "gone"], "come": ["came"], "write": ["wrote", "written"],
                  "see": ["saw", "seen"], "meet": ["met"], "hold": ["held"], "keep": ["kept"], "leave": ["left"], "lend": ["lent"], "put": ["put"], "set": ["set"], "run": ["ran"], "find": ["found"], "hear": ["heard"], "read": ["read"], "think": [], "sit": ["sat"],
                  "stand": ["stood"], "lie": ["lay"], "wake": ["woke"], "eat": ["ate", "eaten"], "drink": ["drank"], "win": ["won"], "lose": ["lost"], "sell": ["sold"], "build": ["built"], "draw": ["drew", "drawn"], "sing": ["sang"], "swim": ["swam"], "choose": ["chose", "chosen"],
                  "pick": [], "fly": ["flew", "flown"], "drive": ["drove", "driven"], "ride": ["rode", "ridden"], "begin": ["began", "begun"], "do": ["did", "done"], "let": ["let"], "cut": ["cut"], "hang": ["hung"], "lead": ["led"], "teach": ["taught"], "catch": ["caught"], "wear": ["wore", "worn"],
                  "break": ["broke", "broken"], "forget": ["forgot", "forgotten"], "forgive": ["forgave", "forgiven"], "hide": ["hid", "hidden"], "show": ["showed", "shown"], "speak": ["spoke", "spoken"], "spend": ["spent"], "stick": ["stuck"], "understand": ["understood"], "withdraw": ["withdrew", "withdrawn"]}


def _act_forms() -> frozenset[str]:
    out: set[str] = set()
    for v in _ACT_BASE:
        out.add(v)
        if v.endswith("e") and not v.endswith("ee"): out |= {v + "s", v + "d", v[:-1] + "ing"}
        elif v.endswith("y") and v[-2:-1] not in "aeiou": out |= {v[:-1] + "ies", v[:-1] + "ied", v + "ing"}
        elif re.search(r"(?:s|x|z|ch|sh)$", v): out |= {v + "es", v + "ed", v + "ing"}
        else: out |= {v + "s", v + "ed", v + "ing"}
        out |= set(_ACT_IRREGULAR.get(v, ()))
        if re.search(r"[^aeiou][aeiou][bdgmnprt]$", v): out |= {v + v[-1] + "ed", v + v[-1] + "ing"}
    return frozenset(out)


_ACT_FORMS = _act_forms()
_NOT_ACT = ("is|are|was|were|am|be|been|being|has|have|had|does|do|did|will|would|can|could|may|might|must|shall|should|seems?|looks?|appears?|feels?|becomes?|became|remains?|stays?|not|never|no|and|or|but|nor|so|to|of|in|on|at|by|for|from|with|about|as|than|if|when|while|"
            "the|a|an|his|her|their|its|this|that|these|those|my|our|your|it|he|she|they|them|him|we|us|you|me|who|whom|which|what|there|here")
_SUBJECT_ACT = re.compile(rf"\b(?:{_P1}|the\s+(?:other\s+)?(?:person|side|one|sender|speaker|writer))\s+(?:(?:also|then|again|just|only|still|later|first|never|always|often|really|now|even|soon|once|twice|already|quickly|politely|kindly|gently|warmly|clearly)\s+)*"
                          rf"(?P<verb>[a-z]{{3,}})\b")


# verbs of the mind (feel, know, want, hope, fear, love ...): a person and one of these is NOT a description of an act, whatever its ending is
_MIND_STEMS = re.compile(r"^(?:know|think|thought|believ|feel|felt|want|hope|wish|fear|lov|hat|lik|need|expect|wonder|doubt|suspect|assum|understand|understood|realis|realiz|imagin|enjoy|miss|mind|care|trust|prefer|desir|crav|resent|envy|envi|dread|worr|regret|pretend|plan|intend|aim|mean|meant|seem|appear|sens|fanc|adore|despis|loath|detest|dislik|obsess|fixat|long|yearn|suffer|struggl|crav|hunger|thirst|cherish|admir|pity|respect|distrust|forgiv|"
                        r"frighten|scare|terrif|intimidat|dominat|control|manipulat|exploit|oppress|torment|bull|victimi|humiliat|belittl|demean|degrad|judg|condemn|hurt|upset|anger|annoy|irritat|bother|offend|disappoint|embarrass|deceiv|betray|mislead|gaslight|stalk|harass)")


def describes_acts(text: str) -> bool:
    """The light frame of counter-evidence: a word about messages, a digit, or a person and a verb that is an act ("P2 drives P1 to the airport", "P1 carries the boxes"). A verb outside the list of acts counts when it has an
    English ending (s, ed, ing) and is not a verb of the mind (feels, wants, knows, loves ...); a word of another language, a bare adjective or a sentence with no person does not. Counter-evidence is not asked for a word
    about messages: real help, warmth, thanks and kept promises are acts, and the page must not lose the balancing line because of a verb that is not on a list."""
    try:
        return describes_messages(text)                         # the frame of a hint now reads a person and an act the same way (wave 3b)
    except Exception:
        return False


def _person_act(t: str) -> bool:
    """A person (a label, a name, he, she, "the other person") and a verb that is an act: one of the list, or any verb with a regular English ending (s, ed, ing) that is not a verb of the mind, a feeling or a judgement
    ("Ted verifies the address with Marla", "Ted demonstrates the app to Marla"). A word of another language or a bare adjective does not count."""
    for m in _SUBJECT_ACT.finditer(t):
        v = m.group("verb").lower()
        if v in _ACT_FORMS: return True
        if len(v) >= 4 and re.search(r"(?:s|ed|ing)$", v) and v not in _FOREIGN and not _MIND_STEMS.match(v) and not re.fullmatch(_NOT_ACT, v): return True
    return False


def describes_messages(text: str) -> bool:
    """Whether a sentence has at least one word about what messages do or say (a message, a reply, to ask, to answer, a request, a time, a topic ...), or says what a named person DID (a label or a name, then a verb: "P2 drives
    P1 to the airport", "P2 explains that the car is in the garage": the frame does not need a list of every verb). A digit counts (a message number, an hour), a digit inside a label (P1) does not. A sentence that only says
    "nothing here is proven" is allowed as it is. This is a net for the sentences that must be about messages (hints, pattern notes, the rewritten big picture); counter-evidence is not asked for it (an act of help is not a
    word about messages) and the chat is free text and does not use it."""
    try:
        t = clean(text)
        bare = re.sub(r"\bP\d+\b", " ", t)
        if len(re.findall(r"[^\W\d_]+", re.sub(r"\bP(\d+)\b", r"P\1x", t))) < 2 and not re.search(r"\d", bare): return False                    # one word ("Confirmed.") is no description of messages (wave 4)
        if _ANCHOR.search(bare) or re.search(r"\d", bare) or _person_act(t): return True
        return bool(_DISCLAIMER.search(t)) and len(t.split()) <= 14
    except Exception:
        return False
