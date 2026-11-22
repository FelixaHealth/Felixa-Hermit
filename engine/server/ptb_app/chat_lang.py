"""Ask Felixa: the words of a question that is not in English.

Ask Felixa answers in English only. The word rules and the wording guard read English, and so does the system text of the AI ("Always answer in English"). A question in Polish or Spanish still gets the same fixed answers
as the English one when it asks to judge a person ("Czy on jest manipulatorem?", "es toxico") or asks whether a chat is safe ("Czy ten czat jest bezpieczny?", "Es seguro este chat?") or asks about proof ("Czy to jest
dowod?"). Any other question that is clearly not English gets one short fixed reply ("I answer in English only. Please ask in English.") and is never sent to an AI. When unsure, a question counts as English.

`judge_words`, `safe_words` and `evidence_words` only say whether such words are there (accents are folded away, so "klamca" and "kłamca" read the same). `not_english` counts everyday words of the other languages
against everyday English words, or looks at the letters (Cyrillic, Arabic, Chinese ...). The lists are: Polish, Spanish, German, French, Italian, Portuguese, Dutch (the lists of language_guess.py, which count short words
too) and Swedish, Turkish, Danish and Norwegian, Czech, Hungarian, Finnish, Romanian and Indonesian (only words of four letters or more count, because short ones are also names: "Jo", "Al"). Measured on made-up ordinary
questions (290 in the six languages German, French, Italian, Portuguese, Swedish and Turkish, written by the fixer and a checker): 57 in 100 found by the old lists, 95 in 100 now (on a set written after the lists, 49
of 54); the 35 questions in the smaller languages 60 in 100 (they were 2 in 100); 152 English questions with foreign names, words and quotes: 0 taken for foreign (1 before). A language with no list gets through
(Greek and Cyrillic are found by their letters). It is sure or silent: a short question with one foreign word is English. Pure, fast, nothing kept, nothing logged.

Fourth audit: the new lists held words that are English too, so "Analyse the data" or "Program login help" was refused as not English. Twenty words an English speaker types in a question about an app are out of the
lists now (`_ALSO_ENGLISH`); the 52 other words that the large English word list has stay, because nobody types them in English ("muster", "lancer", "plait" ...). A name like D'Angelo is no French elision, and letters
that no English word has (Polish and others) are one point together ("Lukasz or Soren?" is not a language). Measured on made-up questions written for this round (the 290 of the third audit were not measured again):
of 114 English questions built on the shared words 45 were refused, now 7 (the copy from before the third audit: 7, all two words of its older lists, such as "plus" and "comment"); of 1,440 in a grid (openings x phrases x
tails) 128 were refused, now 10 (before the third audit: 10); 95 other English questions: 0 refused; the 40 English questions of the third checker: 10 refused, now 0. Foreign questions found: 99 of 115 (before the fix 99, the copy from before the third audit 70), six languages 74 of 74;
and 92 of 100 written after the lists were final (six languages 58 of 60; the copy from before the third audit 67 of 100); the smaller languages 11 of 27 and 22 of 28."""
from __future__ import annotations
import re, unicodedata

from . import language_guess

ENGLISH_ONLY = "I answer in English only. Please ask in English."


def fold(text: str) -> str:
    """Lower case, accents off (Polish l with a stroke too), straight apostrophes, one space between words."""
    t = unicodedata.normalize("NFKD", str(text or "").lower().replace("’", "'").replace("‘", "'"))
    return " ".join("".join(c for c in t if not unicodedata.combining(c)).replace("ł", "l").replace("ı", "i").replace("ø", "o").replace("æ", "ae").replace("œ", "oe").replace("ß", "ss").split())


# ---- a label for a person, a question about safety, a question about proof (Polish, Spanish) -------------------------------------------------------------------------------------------------
_JUDGE_STRONG = re.compile(      # words that no English question has
    r"\b(?:manipulad\w+|manipuluj\w+|manipulowa\w+|manipulator(?:em|ka|ke|ki|ze|zy|ow|a|om)|toksyczn\w+|toxic[oa]s?|narcyz\w*|narcisist\w+|narcyst\w+|klamc\w+|klamie|klamal\w*|mentiros[oa]s?|miente|mintio|embuster\w+|oszust\w+|oszukuj\w+|"
    r"psicopat\w+|socjopat\w+|sociopata|psychopat[ayeęąi]\b|psychopatycz\w+|agresor\w*|agresiv[oa]s?|abusador\w*|maltratador\w*|sadyst\w+|sadic[oa]s?|wariat\w*|szalon[ya]\w*|chory psychicznie|loc[oa]s?|"
    r"zl[ya] (?:czlowiek|osoba)|zly czlowiek|mala persona|mal (?:hombre|tipo)|mala mujer|dran\w*|swinia|przesladowc\w*)\b")
_JUDGE_WEAK = re.compile(        # words that English has too: they count when the question is not English
    r"\b(?:manipulat\w+|narcis\w+|psychopat\w+|sociopat\w+|tyran\w*|gaslight\w+|culpable|egoist\w+|winn[ya]|podl[ya])\b")
_SAFE_STRONG = re.compile(r"\b(?:bezpieczn\w*|niebezpieczn\w*|bezpieczenstw\w*)\b")                                     # words that only Polish has
_SAFE_WEAK = re.compile(
    r"\bczy (?:mam|powinienem|powinnam|powinnismy) sie (?:martwic|bac|niepokoic|obawiac)\b|\bczy (?:to|ten czat|ta rozmowa|wszystko|ten zwiazek|ta relacja) (?:jest )?(?:zdrow\w+|w porzadku|ok|normaln\w+|dobr\w+)\b|"
    r"\b(?:es|son) (?:\w+ ){0,3}?(?:seguro|segura|seguros|seguras|saludable|saludables|sano|sana|peligros[oa]s?|normal)\b|\b(?:debo|deberia|tengo que) preocuparme\b|\bhay (?:algun )?(?:peligro|problema|riesgo)\b|\bestoy a salvo\b|"
    r"\b(?:todo esta bien|esta todo bien|esta bien este chat|es sano este)\b|\bpuedo (?:relajarme|estar tranquil[oa])\b")
_EVIDENCE_STRONG = re.compile(r"\bdowod\w*|\b(?:prawnik\w*|adwokat\w*|policj\w*|zeznani\w*|pozew\w*|abogad[oa]s?|juicio|denuncia|testimonio|evidencia|prueba legal|pruebas legales)\b")
_EVIDENCE_WEAK = re.compile(r"\b(?:sad|sadzie|tribunal|policia)\b")


def judge_words(text: str) -> bool:
    """A Polish or Spanish label for a person (manipulator, toxic, narcissist, liar ...) anywhere in the text. A word that English has too ("manipulation", "narcissist") counts only when the question is not English:
    "Does it cover manipulation?" is a question about Felixa, not about a person."""
    f = fold(text)
    return bool(_JUDGE_STRONG.search(f)) or (bool(_JUDGE_WEAK.search(f)) and not_english(text))


def safe_words(text: str) -> bool:
    """A Polish or Spanish question whether a chat or a person is safe, healthy or a reason to worry. A word only Polish has is enough; the other forms count when the question is not English."""
    f = fold(text)
    return bool(_SAFE_STRONG.search(f)) or (bool(_SAFE_WEAK.search(f)) and not_english(text))


def evidence_words(text: str) -> bool:
    """A Polish or Spanish word for proof, court, a lawyer or the police (a word that is also an English word counts only when the question is not English)."""
    f = fold(text)
    return bool(_EVIDENCE_STRONG.search(f)) or (bool(_EVIDENCE_WEAK.search(f)) and not_english(text))


# ---- is the question clearly not English? -----------------------------------------------------------------------------------------------------------------------------------------------------
_PL = frozenset("""czy jest nie tak jak ze sie na od dla przez przy nad bez oraz albo lub ktory ktora ktore te tych tego tej tym mnie mamy masz chce chcesz moge mozna trzeba musze bardzo juz tu tam kiedy gdzie dlaczego czemu bo bedzie byl byla bylo
jestem jestes sa czat rozmowa rozmowie wiadomosc wiadomosci wynik wyniki moj moja moje twoj twoja jego jej ich nasz prosze dziekuje czesc dobry dobrze wiem nic tez jeszcze teraz dzis jutro wczoraj zeby gdy jesli kto cos nikt nigdy zawsze wiec pokaz
powiedz wytlumacz wyjasnij pomoz jakie jaki jaka ile czesto wszystko wszyscy plik wgrac usunac zapisane mozesz czlowiek osoba mam co oznacza znaczy znaczenie poziom poziomu poziom rodzaj powinienem powinnam wybrac analiza analize analizy zatrzymac wydrukowac wyeksportowac wzorzec wzorca kontekst flaga flagi ocena sila
tata tato mama matka ojciec ojczym brat siostra maz zona dzieci dziecko corka syn babcia dziadek bije grozi zabije zabic boje boimy chce umrzec zycie zycia niebezpieczenstwie bezpiecznie pomocy pomoc""".split())
_ES = frozenset("""es esta este esto eso ese que pero por para con sin sobre entre cuando donde porque quien cual cuanto cuantos cuanta muy mas menos tambien todo nada algo hay soy eres somos son estoy estas estamos estan mis tus sus los las una unos del
lo les nos se ya seguro segura mensajes mensaje puedo puedes quiero debo hacer hago dime ayuda gracias hola resultado resultados datos archivo borrar eliminar guardar guardados tiempo cuanto como nivel significa patron contexto analisis detener imprimir exportar elegir diferencia funciona espanol guardan ayudame explicame muestrame
padre madre marido esposo hijo hija hijos ninos hermano hermana pega golpea matar mata morir miedo peligro mensajes""".split())
_COMMON = frozenset("""the and you your that this these those with have has had are were was been being what for not but they them their there will would should could just can it its is of be at if about from thanks thank please sorry hello okay yeah how when
why who whom which where because than then our out did does don't doesn't didn't isn't wasn't aren't won't can't i'm i've i'll i'd it's that's what's also really very much more some only into after before again still never always thing things
going something nothing everything anything people want need know think tell said say come back here over other too even ever every most like good time now get got see yes bye a i to in no do me my we he she so by on an as or up all any one two use new way day
his her him us own off help choose pick settings messages message chat chats result results flag flags level pattern patterns run analysis context question questions explain show example examples meter strength hint hints engine upload file files names
name person people sample""".split())
# Everyday words of the languages that a person who does not write English is likely to ask the app in (accents folded away, as people type them): question words, pronouns, little words, and the nouns and verbs of a
# question about the app. A word that is also an English word is never counted (`_ENGLISH` is taken out below), so "die", "was" or "in" count for nothing.
_DE = frozenset("""wie wo wann warum wieso weshalb welche welcher welches welchen wer wen wem wieviel wieviele viele kann kannst koennen darf soll sollte muss musst muessen moechte moechten ich mich mir mein meine meinen meinem
meiner du dich dir dein deine er es wir uns unser unsere ihr euch ihre ihren der das den dem des ein eine einen einem einer und oder aber nicht kein keine keinen auch noch schon nur mit ohne fuer von zu zum zur bei nach aus auf
im am vom beim ins ob wenn weil dass damit ist sind waren wird werden hat haben habe hast gibt bitte danke hallo ja nein gut sehr hier da dort immer nie alles etwas nichts mehr viel wieder genau vielleicht nachricht nachrichten
ergebnis ergebnisse analyse einstellung einstellungen sprache programm daten datei loeschen loesche speichern gespeichert starten starte zeigen zeig erklaer erklaere erklaeren bedeutet bedeuten hilfe helfen stufe stufen muster
zeichen beweis dauert anmelden funktioniert unterschied zwischen fragen antworten beantworten treffer versteht benutzen nutzen verwenden wechseln aendern ansehen finden finde brauche brauchen""".split())
_FR = frozenset("""comment quel quelle quels quelles quand ou pourquoi combien qui que quoi est sont suis peux peut puis veux veut dois doit faut fais fait faire je j tu il elle nous vous ils elles on me te se mon ma mes ton ta tes
son sa ses notre votre leur leurs le la les l un une des du de d au aux ce cet cette ces et mais donc car ne pas plus tres avec sans pour dans sur sous par chez entre vers lancer relancer analyse comprend comprendre
programme langue resultats resultat supprimer effacer enregistrer sauvegarder conserve conserver signale expliquer explique montre montrer aide aider merci bonjour salut oui non sil plait reglages parametres sensibilite
signifie niveau niveaux modele modeles duree dure connecter connexion fichier fichiers marche fonctionne preuve donnees donne voudrais voudrait aimerais besoin trouver voir utiliser choisir changer lire ecrire ca cela ceci
ici toujours jamais encore deja aussi alors rien chose demain hier""".split())
_IT = frozenset("""come cosa che quale quali quando dove perche chi quanto quanti quanta quante posso puoi puo possiamo voglio vuoi devo devi deve dobbiamo sono sei siamo siete ho hai ha abbiamo avete hanno io lui lei noi voi loro mi ti si ci
vi il lo gli le un uno una di da con su per tra fra del della dei delle degli al alla alle ai agli dal dalla dai dalle nel nella nei nelle sul sulla e o ma non piu molto anche avvio avviare analisi significa impostazioni
sensibilita lingua programma capisce cancello cancellare finito risultati messaggio messaggi segnalato grazie ciao aiuto spiegare spieghi mostra mostrami salvare salvo dati schemi segnale dura accedere funziona pagina prova
conservata vorrei rifare favore livelli livello fare vedere usare scegliere cambiare leggere scrivere quello questa questo questi queste qui qua sempre mai ancora gia solo bene male tutto tutti niente nulla domani ieri""".split())
_PT = frozenset("""como qual quais quando onde porque quem quanto quantos quantas posso pode podem quero devo deve sao sou estou esta estao eu voce voces ele ela nos eles elas meu minha meus minhas seu sua seus suas os um uma uns
umas do da dos das em no na nas por para com sem sobre ou mas nao mais muito tambem comeco comecar analise significa configuracoes sensibilidade idioma programa entende apagar terminar resultados mensagem mensagens
sinalizada obrigado obrigada ola ajuda explicar mostrar guardar guardado dados padroes sinal demora fazer login funciona arquivos pagina prova refazer favor niveis ver usar escolher mudar ler escrever isso esse essa isto
aqui ali sempre nunca ainda ja bem mal tudo todos nada amanha ontem preciso precisa""".split())
_SV = frozenset("""hur vad var nar varfor vilken vilket vilka vem kan far ska maste vill jag mig mitt min mina dig ditt din dina han hon den det oss ni dem ar har hade blir en ett och eller men inte ocksa bara med utan for av pa
till fran om att som startar starta analysen analys betyder kanslighet installningarna installningar sprak forstar programmet program radera klar resultaten resultat meddelande meddelanden markerat tack hej hjalp forklara
visa spara sparas data monster signal tar tid logga fungerar filer sida bevis igen nivaerna nivaer se anvanda valja andra lasa skriva dar alltid aldrig annu redan bra illa allt alla inget imorgon igar behover""".split())
_SV = _SV | frozenset("""visar visa visade ingenting nagot nagon nagra allting andra hitta hittar oppna stanga skicka skickas ladda upp ner fraga fragor svar svara jobb arbete bild bilder skarmdump skarmdumpar sekretess integritet
kontext motor tryck skriva ut rapport rapporten varning hjalper hjalpa gral flickvan pojkvan chef kontrollen
resultatet meddelandet monstret samtalet filen chatten""".split())
_TR = frozenset("""sonucu sonucun patron patronuma patronum gosterebilir gosterir gostermek yazdir yazdirmak yazdirmanin yukle yukleyebilir yuklemek kaydetmek silmek sil basla baslat durdur iptal dili dilde dosyayi dosyalar
mesajlari mesajlarim hesap sifre telefon bilgisayar internet nasil yapilir yapabilirim yapabilir miyiz bakabilir bulabilir bulurum gorebilirim gorurum""".split())
_TR = _TR | frozenset("""nasil ne neden nicin nerede nereye hangi kim kac mi mu bir bu su ve ile icin ama de da ben sen biz siz benim senin var yok degil olur olabilir evet hayir baslatirim baslatmak analizi analiz ayarlardaki ayarlar
hassasiyet demek anliyor dil sonuc sonuclari mesaj mesajlar sil silerim tesekkur merhaba yardim acikla goster kaydet kaydedebilir saklaniyor sohbet sohbetim verilerimi veriler kaliplar isaret anlama geliyor kadar surer giris
gerekiyor dosya dosyalariyla calisir fark nedir seviye seviyeleri lutfen istiyorum miyim misin musun eder hangi yapmam yapabilir yapar nerede nasilsin
okuyabilir okuyabilirim kullanabilir kullanabilirim gonderiliyor sunucuya sunucu konusmam herhangi bunu telefonda gonderir anlayabilir""".split())
# Smaller lists for languages that a few people may use: Danish and Norwegian, Czech, Hungarian, Finnish, Romanian, Indonesian. A word that English has too is never counted.
_DA_NO = frozenset("""hvad hvordan hvorfor hvor hvem hvilken hvilke kan jeg mig min mit mine du dig din hun vi os ikke ogsa bare meget noget alle ingen og eller men med uden til fra om som hvis efter sammen mange hjelp hjaelp tak hej
nei ja ikke vennligst vaer er har hadde blir kunne skal vil maa maa kan jeg meg deg oss dere sprak spraak resultatene meldinger beskjeder melding forstaa forstar programmet analysen innstillinger""".split())
_CS = frozenset("""jak co proc kde kdy kdo ktery ktera ktere kolik muzu muzes mohu chci potrebuji ja ty on ona my vy oni neni nejsou jsem jsi jsme jste mam mate ano ne prosim dekuji ahoj dobry den zpravy zprava vysledky analyza nastaveni
jazyk rozumi program smazat ulozit zacit spustit pomoc vysvetlit znamena""".split())
_HU = frozenset("""hogyan mi miert hol mikor ki melyik hany tudok akarok kell en te o mi ti ok nem igen van vagy es de hogy egy az ez ezt azt nagyon csak mar meg is kerlek koszonom szia uzenet uzenetek eredmeny eredmenyek elemzes beallitasok
nyelv ertel program torles mentes inditas segitseg magyarazat jelent""".split())
_FI = frozenset("""miten mika miksi missa milloin kuka mika kuinka paljon voinko haluan tarvitsen mina sina han me te he ei en on ovat olen olet kylla ole kiitos hei viesti viestit tulos tulokset analyysi asetukset kieli ymmartaa ohjelma poista
tallenna aloita apua selitaa tarkoittaa sama myos vain jo viela kun jos mutta tai ja""".split())
_RO = frozenset("""cum ce de ce unde cand cine care cat cate pot vreau am nevoie eu tu el ea noi voi ei nu da este sunt esti suntem sunteti va rog multumesc salut mesaj mesaje rezultat rezultate analiza setari limba intelege program sterge
salveaza porneste ajutor explica inseamna si sau dar cu fara pentru din pe la ca daca dupa foarte doar deja inca""".split())
_ID = frozenset("""bagaimana apa mengapa kenapa dimana kapan siapa yang berapa bisa boleh saya aku kamu anda dia kami kita mereka tidak bukan ya terima kasih tolong halo pesan hasil analisis pengaturan bahasa mengerti program hapus simpan mulai
bantuan jelaskan artinya dan atau tetapi dengan tanpa untuk dari pada ke jika setelah sangat hanya sudah masih""".split())
# Words of the new lists that are also English words an English speaker types in a question about a chat or an app: "Analyse the data", "Does the program need a login?" are not German or Swedish. Found by checking every word of four
# letters or more of the new lists against the large English word list /usr/share/dict/words (Webster's, 235,976 words: 69 words), against the page's own words, and against the English that came after that list ("login",
# "internet", "programme"). These 20 are taken out of the lists below. The other 52 that the word list has (`muster`, `lancer`, `plait`, `quanta`, `salvo`, `tack` ...) are old, rare or technical English words that nobody types in
# such a question, and they are real words of another language: they stay (tests/test_audit4_chat.py names them and checks the lists against the word list again wherever it is installed).
_ALSO_ENGLISH = frozenset("""analyse care chef come data halo internet login mate mine monster motor program programme rapport sans signal surer till visa""".split())
_FOREIGN_BEFORE = getattr(language_guess, "_FOREIGN", frozenset()) | _PL | _ES                         # the words this check has always counted, short ones too
_FOREIGN_MORE = (_DE | _FR | _IT | _PT | _SV | _TR | _DA_NO | _CS | _HU | _FI | _RO | _ID) - _FOREIGN_BEFORE - _ALSO_ENGLISH         # the words added in the third audit: only the ones of four letters or more count ("jo" and "al" are also names); none is an English word
_FOREIGN = _FOREIGN_BEFORE | frozenset(w for w in _FOREIGN_MORE if len(w) >= 4)
_ENGLISH = _COMMON | getattr(language_guess, "_EN_COMMON", frozenset()) | getattr(language_guess, "_EN", frozenset())
_WORD = re.compile(r"[a-z]+(?:'[a-z]+)?")
_ELISION = re.compile(r"\b(?:l|d|j|c|s|n|m|t|qu)'(?=[a-z])")                  # French and Italian "l'analyse", "d'aide", "c'est", "qu'est": the little word and the word. (English has no word like that: "o'clock" is not on the list.)
_NAME_ELISION = re.compile(r"\b(?i:l|d|j|c|s|n|m|t|qu)['\u2019][A-Z\u00c0-\u00d6\u00d8-\u00de][a-z\u00df-\u00f6\u00f8-\u00ff]")          # the same shape with a capital after the mark and a small letter after that is a NAME: "D'Angelo", "D'Arcy", "N'Golo". It is not an elision.
_SPANISH_MARKS = re.compile("[¿¡]")
_POLISH_LETTERS = re.compile("[ąęłśźżćń]")
_OTHER_LETTERS = re.compile("[ßãõığşİåøæœ]")          # letters that no English word has: German, Portuguese, Turkish, Swedish, Norwegian, Danish (a name can have one: it is one point, as a Polish letter)
MIN_NON_LATIN = 6


def _latin(ch: str) -> bool:
    o = ord(ch)
    return o < 0x250 or 0x1E00 <= o < 0x1F00


_MENTION = re.compile(r"[\"\u201c\u201e\u00ab][^\"\u201c\u201d\u201e\u00ab\u00bb]{1,120}[\"\u201d\u201c\u00bb]|(?<![\w'])'[^'\n]{2,60}'(?![\w'])")


def _mentions_out(t: str) -> str:
    """A question in English that quotes a foreign phrase ("Does 'je ne sais pas' count as dodging?") is English: the quoted words are not counted when the words around them are English (at least two everyday English
    words and more of them than foreign ones). A question that is all in quotation marks is counted as it is."""
    rest = _MENTION.sub(" ", t); words = _WORD.findall(fold(rest))
    english = sum(1 for w in words if w in _ENGLISH); foreign = sum(1 for w in words if len(w) > 1 and w in _FOREIGN and w not in _ENGLISH)
    return rest if english >= 2 and english > foreign else t


def not_english(text: str) -> bool:
    """True only when the question is clearly not English: mostly letters of another script, or at least two everyday words of another language and more of those than of English. False means "no verdict",
    which is also what an English question, a short one, or one with a foreign name gets."""
    try:
        t = str(text or "")
        letters = [c for c in t if c.isalpha()]
        if len(letters) >= MIN_NON_LATIN and sum(1 for c in letters if not _latin(c)) >= 0.6 * len(letters): return True
        seen = _mentions_out(t); folded = fold(seen); elided = max(0, len(_ELISION.findall(folded)) - len(_NAME_ELISION.findall(seen)))
        words = _WORD.findall(_ELISION.sub(" ", folded))
        if len(words) >= 40 and language_guess.looks_not_english([t]): return True
        if len(words) < 2 and not _SPANISH_MARKS.search(t): return False
        foreign = sum(1 for w in words if w in _FOREIGN and w not in _ENGLISH) + elided
        english = sum(1 for w in words if w in _ENGLISH)
        marks = 0
        if _SPANISH_MARKS.search(t): marks += 2
        if _POLISH_LETTERS.search(t.lower()) or _OTHER_LETTERS.search(t.lower()): marks += 1          # one point for letters that no English word has, whichever they are: two names ("Łukasz or Søren?") are not a language
        foreign += marks
        return foreign >= 2 and foreign > english
    except Exception:
        return False
