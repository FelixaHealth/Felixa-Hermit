"""A cheap guess whether a chat is NOT in English, so the word rules (which read English wording only) can say so instead of reporting an empty result for the wrong reason.

It counts small everyday words (the, and, you ... / de, que, no ... / nie, to, jest ... / der, die, und ... / le, la, est ...). It is meant to be SURE or silent: it says "not English" only when
  - the letters are mostly not Latin (Cyrillic, Arabic, Chinese, Korean ...), or
  - there is enough text AND almost no everyday English words AND a clear share of everyday words of Spanish, Portuguese, Italian, French, German, Dutch or Polish.
A short chat, a mixed chat, an English chat with a few foreign words, a chat of names and emoji, and a language that is not on the list (with Latin letters) are all "no verdict", which reads as English.
It does not name the language, keep a word or log anything. Pure, fast (it reads at most MAX_WORDS words, spread over the chat) and it never raises."""
from __future__ import annotations
import re, unicodedata
from typing import Iterable

MAX_WORDS = 4000                 # reads at most this many words (spread over the whole chat)
MIN_WORDS = 40                   # fewer words than this: no verdict
MIN_FOREIGN_HITS = 12            # everyday foreign words needed
MAX_ENGLISH_SHARE = 0.04         # the share of everyday English words that is still "almost none"
MIN_FOREIGN_SHARE = 0.20         # the share of everyday foreign words that is "a clear share"
MIN_LEAD = 6.0                   # and the foreign share must be at least this many times the English share
MIN_NON_LATIN_SHARE = 0.60       # of the letters, when a chat is "mostly not Latin letters"
MIN_NON_LATIN_LETTERS = 20

_EN = frozenset("""the and you your yours that this these those with have has had are were was been being what for not but they them their there will would should could just can it its is of be at if about from
thanks thank please sorry hello okay yeah how when why who whom which where because than then our out did does don't doesn't didn't isn't wasn't aren't won't can't couldn't wouldn't shouldn't i'm i've i'll i'd
it's that's what's let's we're you're they're he's she's there's here's who's lol also really very much more some only into after before again still never always thing things going doing something nothing
everything anything people want need know think tell said say come back here over other too even ever every most like good time now get got see yes bye""".split())

_ES = """de la que el en y los se del las por un para con no una su al lo como mas pero sus le ya o este si porque esta entre cuando muy sin sobre tambien me hasta hay donde quien desde todo nos durante todos uno les ni
contra otros ese eso ante ellos esto mi antes algunos unos yo otro otras otra tanto esa estos mucho nada muchos cual poco ella estar estas algo nosotros mis tu te ti tus es soy eres estoy estamos son fue era puedes puedo
quiero gracias hola vamos voy vas va tengo tienes tiene bien solo ahora dime dije dijo pasa favor vez hacer hago haces hace verdad siempre nunca aqui alli mejor necesito noche viernes sabado cena despues cosas casa
trabajo amigos dia dias estas fin semana ahora tambien pasa nada lo siento""".split()
_PT = """de a o que e do da em um para com nao uma os no se na por mais as dos como mas foi ao ele das tem seu sua ou ser quando muito ha nos ja esta eu tambem so pelo pela ate isso ela entre era depois sem mesmo aos ter seus
quem nas me esse eles estao voce tinha foram essa num nem suas meu as minha tem numa pelos elas havia seja qual sera nos tenho lhe deles essas esses pelas este fosse dele tu te vos lhes meus minhas teu tua teus tuas
nosso nossa nossos nossas dela delas esta estes estas aquele aquela aqueles aquelas isto aquilo obrigado obrigada ola tudo bem vamos hoje amanha ontem agora""".split()
_IT = """di e il la che in un a per non una sono mi si lo ma ha le con cosa ti ci io tu lui lei noi voi loro del della dei delle degli al alla alle ai agli dal dalla dai dalle nel nella nei nelle sul sulla come anche piu
molto tutto tutti questo questa questi queste quello quella perche quando dove chi cui gli ne mio mia miei mie tuo tua tuoi tue suo sua suoi sue nostro vostro essere ho hai abbiamo avete hanno sei siamo siete grazie
ciao buongiorno buonasera prego scusa allora ora oggi domani ieri sempre mai ancora gia solo bene male vuoi voglio posso puoi""".split()
_FR = """le la les de des du un une et est en que qui dans pour pas ne ce cette ces il elle ils elles je tu nous vous on me te se mon ma mes ton ta tes son sa ses notre votre leur au aux avec sur sous par plus mais ou donc
car comme tres bien tout tous toute fait faire suis es sommes etes sont ai as avons avez ont peux peut veux veut dois vais vas va merci bonjour salut oui non jamais toujours encore deja aussi alors quand comment
pourquoi rien chose ca ici demain hier besoin envie parce quoi moi toi lui eux ce soir""".split()
_DE = """der die das und ist nicht ich du er sie es wir ihr zu den dem von mit auf fur ein eine einen einem einer auch sich aber wie nur noch wenn dann wird wurde bin bist sind war waren hat habe haben hast kann kannst
will willst muss musst doch schon mal jetzt heute morgen gestern danke bitte hallo ja nein gut sehr hier da dass oder als bei nach aus uber unter vor zum zur im am vom mich mir dich dir uns euch ihm ihn ihnen mein
meine dein deine sein seine kein keine alles etwas nichts immer nie weil wo was wer warum wieso vielleicht eigentlich ganz mehr viel wieder naja genau""".split()
_NL = """de het een en van ik je jij hij zij wij jullie ze dat die dit deze is zijn was waren heb hebt heeft hebben niet geen wel maar ook nog al dan als want om te op aan met voor naar bij uit door over tot ben bent
wordt worden kan kun kunnen wil wilt moet moeten zou zouden hier daar waar wat wie waarom hoe wanneer nu vandaag morgen gisteren bedankt dank alsjeblieft hallo ja nee goed heel erg veel meer weer altijd nooit
misschien eigenlijk gewoon""".split()
_PL = """i w nie na z do to sie o jest ze jak ale po co tak za od czy tylko ja ty on ona ono my wy oni mnie ci cie ciebie mi mam masz ma mamy bardzo juz tu tam kiedy gdzie dlaczego bo bedzie bylo byl byla jestem jestes
jestesmy moze moge chce chcesz prosze dziekuje czesc dzien dobry dobrze wiem wiesz nic tez jeszcze teraz dzis jutro wczoraj rano wieczorem pracy domu ludzie razem sobie mojej twoje jego jej ich nasz wasz przez przy
dla pod nad przed bez miedzy oraz albo lub ktory ktora ktore tego tej tym ten ta te tych wiec zeby gdy jesli kto cos nikt nigdy zawsze moj twoj tutaj nawet bardziej trzeba musze musisz powiedz zrobic""".split()

# The commonest English words, including the short ones that other languages share (a, i, to, in, no, do, me, my, we, on, an, as, so ...): none of them is evidence of another language.
_EN_COMMON = _EN | frozenset("""a i to in no do me my we he she so by on an as or at us am go up if oh ok hi all any one two out use how new way day his her him us our own off yes
be to of and the have not but with from they say will would there their what get which make can like time just know take people into year your good some could them see other than then now look only come its over think
also back after work first well even want because give most is are was were been has had did does tell said call let put mean keep leave feel try ask seem help show hear play run move live bring happen write sit stand
lose pay meet set learn change lead watch follow stop create speak read add spend grow open walk win offer remember love buy wait send expect build stay fall cut reach kill remain""".split())

_FOREIGN_LISTS = (_ES, _PT, _IT, _FR, _DE, _NL, _PL)
_FOREIGN = frozenset(w for lst in _FOREIGN_LISTS for w in lst) - _EN_COMMON                  # a word that is also an English word is no evidence of another language
_EN_ONLY = _EN - frozenset(w for lst in _FOREIGN_LISTS for w in lst)                      # and an English word that is also a word of another language is no evidence of English

_WORD = re.compile(r"[a-z]+(?:'[a-z]+)?")
_URLISH = re.compile(r"https?://\S+|www\.\S+|\S+@\S+\.\S+")
_COMBINING = re.compile("[\u0300-\u036f]")


def _fold(t: str) -> str:
    t = unicodedata.normalize("NFKC", t).replace("\u2019", "'").replace("\u2018", "'").lower()
    if not t.isascii(): t = _COMBINING.sub("", unicodedata.normalize("NFKD", t)).replace("\u0142", "l")
    return t


def _latin(ch: str) -> bool:
    o = ord(ch)
    return o < 0x250 or 0x1E00 <= o < 0x1F00 or 0x2C60 <= o < 0x2C80 or 0xA720 <= o < 0xA800


def _sample(texts: list[str]) -> list[str]:
    """At most about MAX_WORDS words' worth of messages, spread over the whole chat (every k-th message), so a very long chat is cheap to read."""
    total = sum(len(t) for t in texts)
    if total <= MAX_WORDS * 7: return texts
    step = max(2, int(total / (MAX_WORDS * 7)) + 1)
    return texts[::step]


def facts(texts: Iterable[str]) -> dict:
    """The counts the verdict rests on: words (Latin-letter words read), english (everyday English words), foreign (everyday words of the other languages), letters and non_latin (letters not in the Latin script)."""
    out = {"words": 0, "english": 0, "foreign": 0, "letters": 0, "non_latin": 0}
    try:
        for t in _sample([x for x in texts if isinstance(x, str) and x.strip()]):
            t = _URLISH.sub(" ", t)
            for ch in t:
                if ch.isalpha():
                    out["letters"] += 1
                    if not _latin(ch): out["non_latin"] += 1
            for w in _WORD.findall(_fold(t)):
                out["words"] += 1
                if w in _EN_ONLY: out["english"] += 1
                elif w in _FOREIGN: out["foreign"] += 1
    except Exception:
        return {"words": 0, "english": 0, "foreign": 0, "letters": 0, "non_latin": 0}
    return out


def looks_not_english(texts: Iterable[str]) -> bool:
    """True only when the chat is clearly not in English (see the module text). False means "no verdict", which is also what an English chat gets."""
    f = facts(texts)
    if f["letters"] >= MIN_NON_LATIN_LETTERS and f["non_latin"] >= MIN_NON_LATIN_SHARE * f["letters"]: return True
    w = f["words"]
    if w < MIN_WORDS or f["foreign"] < MIN_FOREIGN_HITS: return False
    en, fo = f["english"] / w, f["foreign"] / w
    return en <= MAX_ENGLISH_SHARE and fo >= MIN_FOREIGN_SHARE and fo >= MIN_LEAD * max(en, 0.005)
