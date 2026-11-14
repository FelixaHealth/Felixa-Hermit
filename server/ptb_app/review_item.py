"""The item a person reviews, found in a finished result, and what the review file keeps of it. No database, no files, no network.

A review never takes text from the page. The server finds the item (a flag, a hint or a pattern) in the result of the job and builds the quotes itself:

  - at most MAX_EXCERPTS short quotes of the item's own messages (the page shows these anyway), at most EXCERPT_CHARS characters each,
  - at most MAX_CONTEXT messages that came just before the first quote, as context,
  - every quote MASKED: emails, links, addresses and phone numbers go (mask.py), so do @handles and long numbers; the speakers become P1, P2 ... (by first appearance in the quotes);
    the names of the people in the chat become the same P labels; other capitalised names inside a sentence become [name].
  - a message with words about danger (the hand-off screen) is never kept, not even masked: as a quote it is left out, as context it becomes "[message withheld]".
    A pasted block is never kept either: as context it becomes "[pasted text]".
    "The hand-off screen" is the one of the analysis, not a screen of its own: a threat can be typed in pieces ("I'm going to" and then "kill you"), and the analysis holds back EVERY piece. `withheld_numbers`
    asks the analysis itself (pipeline.prepare, over the whole upload) which messages it holds back, and everything that can leave this module (the quotes, the context, the page) takes its flags from there.
    Lines that have no upload behind them (the quotes of an expired run, the lines of a review already in the file) are screened one by one AND as joined windows (`hold_lines`).

Names that are not capitalised, and names this simple rule cannot see, can stay in a quote. That is why the page says "only short masked quotes are kept" and lets a person look at every kept quote and delete it."""
from __future__ import annotations
import hashlib, json, logging, re, threading, unicodedata
from collections import OrderedDict, defaultdict
from typing import Iterable, Mapping, Sequence

from . import mask
from .parsing import iso
from .review_words import (COMMON_MORE as _COMMON_MORE, DE_CUES as _DE_CUES, DE_HEADS as _DE_HEADS, DE_NOUNS as _DE_NOUNS, DE_NOUNS_MORE as _DE_NOUNS_1, DE_NOUNS_MORE2 as _DE_NOUNS_2, DE_SHARED as _DE_SHARED,
                           DE_SURNAME_NOUNS as _DE_SURNAMES, DE_WORDS as _DE_WORDS_BASE, DE_WORDS_MORE as _DE_WORDS_MORE, FIRST_NAMES as _FIRST)
_DE_WORDS = _DE_WORDS_BASE | _DE_WORDS_MORE
_DE_NOUNS_MORE = _DE_NOUNS_1 | _DE_NOUNS_2

log = logging.getLogger("ptb")
EXCERPT_CHARS = 240
MAX_EXCERPTS = 3
MAX_CONTEXT = 2
WITHHELD = "[message withheld]"
PASTED = "[pasted text]"
CUT_SUSPECT = {"flag": 238, "hint": 238, "pattern": 78}          # a quote from the result this long may have been cut in the middle of a word: its last word is dropped
MAX_NAMES = 300
ITEM_ORDER = ("flag", "pattern", "hint")                         # the order of a review queue: flags, then patterns, then hints


# ---- the reviewable items of a result ------------------------------------------------------------------------------------------------------------------------------------------------------

def hint_refs(hints: Sequence[Mapping]) -> list[str]:
    """A hint has no id of its own. Its reference is "<category key>-<number of its first message>" (a repeat gets "-2", "-3" ...). The page can work it out the same way."""
    out: list[str] = []; seen: dict[str, int] = defaultdict(int)
    for h in hints:
        ev = h.get("evidence") or []; first = ev[0].get("n") if ev and isinstance(ev[0], Mapping) else 0
        base = f"{h.get('category_key') or h.get('category_id') or 'hint'}-{first}"; seen[base] += 1
        out.append(base if seen[base] == 1 else f"{base}-{seen[base]}")
    return out


def _flag(f: Mapping) -> dict:
    b = f.get("behaviour") or {}; risk = f.get("risk") or {}; conf = f.get("confidence") or {}
    return {"type": "flag", "key": str(b.get("id") or ""), "ref": str(f.get("key") or b.get("id") or ""), "aliases": (), "name": str(b.get("name") or ""), "level": risk.get("level"),
            "confidence": conf.get("value"), "band": conf.get("band"), "actor": f.get("actor"), "target": f.get("target"), "roles": None,
            "evidence": [{"n": e.get("n"), "who": e.get("who"), "text": e.get("text") or ""} for e in f.get("evidence") or [] if isinstance(e, Mapping)]}


def _pattern(p: Mapping) -> dict:
    steps = [{"n": s.get("n"), "who": s.get("who"), "text": s.get("excerpt") or ""} for s in (p.get("mechanism") or {}).get("steps") or [] if isinstance(s, Mapping) and s.get("n") is not None]
    ev = steps or [{"n": e.get("n"), "who": e.get("who"), "text": e.get("excerpt") or ""} for e in p.get("evidence") or [] if isinstance(e, Mapping) and e.get("n") is not None]
    return {"type": "pattern", "key": str(p.get("key") or ""), "ref": str(p.get("uid") or p.get("id") or p.get("key") or ""), "aliases": (str(p.get("id") or ""),), "name": str(p.get("name") or ""),
            "level": p.get("strength"), "confidence": None, "band": p.get("confidence"), "actor": None, "target": None, "roles": dict(p.get("roles") or {}), "evidence": ev}


def _hint(h: Mapping, ref: str) -> dict:
    return {"type": "hint", "key": str(h.get("category_key") or h.get("category_id") or ""), "ref": ref, "aliases": (), "name": str(h.get("category_name") or ""), "level": h.get("strength"),
            "confidence": None, "band": None, "actor": None, "target": None, "roles": None,
            "evidence": [{"n": e.get("n"), "who": e.get("who"), "text": e.get("text") or ""} for e in h.get("evidence") or [] if isinstance(e, Mapping)]}


PLURAL = {"flag": "flags", "pattern": "patterns", "hint": "hints"}


def _source(result: Mapping, item_type: str, every: bool) -> list[Mapping]:
    """The raw items of one type. A result that carries `candidates` (every finding of the run, each with its `min_level` on the sensitivity meter) lists all of them when `every` is true; the plain lists
    (`flags`, `patterns`, `hints`) are only what the chosen level shows."""
    name = PLURAL.get(item_type)
    if name is None: return []
    cands = result.get("candidates")
    src = cands.get(name) if every and isinstance(cands, Mapping) and isinstance(cands.get(name), list) else result.get(name)
    return [x for x in src or [] if isinstance(x, Mapping)]


def items(result: Mapping, item_type: str, every: bool = False, level: int | None = None) -> list[dict]:
    """The reviewable items of one type, in the order the page lists them (flags and patterns strongest first), as plain dicts. With `level` (1 to 4, the sensitivity meter) the items that are shown at that level, taken
    from all the candidates of the run when it has them; with `every` all of the candidates. Each item says its `min_level` (None when the result has none)."""
    src = _source(result, item_type, every or level is not None)
    if level is not None: src = [x for x in src if not isinstance(x.get("min_level"), int) or x["min_level"] <= level]
    if item_type == "flag": out = [_flag(f) for f in src]
    elif item_type == "pattern": out = [_pattern(p) for p in src]
    else: out = [_hint(h, r) for h, r in zip(src, hint_refs(src))]
    for it, x in zip(out, src):
        m = x.get("min_level"); it["min_level"] = m if isinstance(m, int) and not isinstance(m, bool) else None
    return out


def _pick(its: list[dict], item_type: str, key: str, ref: str | None) -> dict | None:
    if ref:
        for it in its:
            if (it["ref"] == ref or ref in it["aliases"]) and key in (it["key"], it["ref"], *it["aliases"]): return it
        return None
    for it in its:
        if it["key"] == key: return it
    for it in its:
        if it["ref"] == key or key in it["aliases"]: return it
    if item_type == "hint" and key.isascii() and key.isdigit() and int(key) < len(its): return its[int(key)]
    return None


def find(result: Mapping, item_type: str, key: str, ref: str | None = None) -> dict | None:
    """One item, searched among every finding of the run (what the page shows may be more than the plain lists, when the meter was moved) and then in the plain list. With `ref` (the flag's `key`, the pattern's
    `uid`, the hint reference) exactly that item; without it the first item whose behaviour id, pattern key or hint category is `key` (the strongest, as the lists are in that order). A page may also give the
    reference in `key` (the flag's key, the pattern's uid or id, the hint reference, or the hint's place in the list: "0", "1" ...)."""
    return _pick(items(result, item_type, every=True), item_type, key, ref) or _pick(items(result, item_type), item_type, key, ref)


def engine_of(result: Mapping) -> dict:
    """Which engine made this result, as {key, model, mode}. The first look of an AI run (stage "rules") and an AI run in which the AI read nothing were made by the word rules alone, and are said to be."""
    used = (result.get("summary") or {}).get("engine_used") or {}; key = used.get("key")
    if result.get("stage") == "rules" or key not in ("ollama", "anthropic", "openai", "claude_cli") or not (used.get("llm_read") or 0): return {"key": "rules", "model": None, "mode": None}
    return {"key": key, "model": used.get("model") or None, "mode": used.get("mode") or None}


# ---- who is who: P labels and names -----------------------------------------------------------------------------------------------------------------------------------------------------

class Labels:
    """P1, P2 ... in the order the speakers first show up in what is kept."""
    def __init__(self): self._by: dict[str, str] = {}

    def of(self, name) -> str | None:
        if not isinstance(name, str) or not name.strip(): return None
        k = " ".join(name.split())
        if k not in self._by: self._by[k] = f"P{len(self._by) + 1}"
        return self._by[k]


# names that are never replaced inside a text: they are ordinary words in a chat ("You" is how some exports call the person who made the file)
_NOT_A_NAME = frozenset("""you your yours me my mine myself i we us our they them their he him his she her it its the a an and or not no yes all any
everyone everybody anyone nobody someone group admin team user unknown mr mrs ms miss dr sir madam boss email phone link address number handle name""".split())
# real names that are also everyday words: replaced only when written with a capital letter, as a name is
_NAME_AND_WORD = frozenset("""will mark may grace hope joy rose art bill pat rob sue dawn faith frank dean jack guy rich page lane miles mean long young brown white black green king hunter fox wolf bell ford
field hill stone west east north south lee ray sunny summer april june august ivy holly lily pearl ruby sage rusty skye violet penny dale chase cliff earl herb jay jill nick reed tim tom wade wes
gene drew max sandy kelly jordan""".split())
_WORD = r"[^\W\d_]+(?:['’\-][^\W\d_]+)*"


class Names:
    """The people of the chat. `replace` turns their names inside a text into their P label. A name two people share becomes [name]."""
    def __init__(self, people: Iterable[str], labels: Labels):
        self.labels = labels; self.owner: dict[str, str | None] = {}; self.cs: set[str] = set(); self.german = False       # `german`: the chat is German (set by `snapshot`), see `_other_names`
        seen = []
        for p in people:
            if isinstance(p, str) and p.strip() and p.strip() not in seen: seen.append(" ".join(p.split()))
            if len(seen) >= MAX_NAMES: break
        tokens: dict[str, set[str]] = defaultdict(set); full: dict[str, str] = {}
        for p in seen:
            toks = re.findall(_WORD, p)
            if not toks or re.search(r"\d|@", p): continue                                     # a phone number or an address used as a name is masked by mask.py instead
            if len(toks) > 1 and len(p) >= 3: full[p.lower()] = p
            elif len(toks) == 1 and toks[0].lower() not in _NOT_A_NAME and len(toks[0]) >= 2: tokens[toks[0].lower()].add(p)
            if len(toks) > 1:
                for t in toks:
                    if t.lower() not in _NOT_A_NAME and len(t) >= 2: tokens[t.lower()].add(p)
        self.owner.update(full)
        for t, who in tokens.items():
            self.owner[t] = next(iter(who)) if len(who) == 1 else None
            if len(t) <= 2 or t in _NAME_AND_WORD: self.cs.add(t)
        ci = sorted((k for k in self.owner if k not in self.cs), key=len, reverse=True); cs = sorted(self.cs, key=len, reverse=True)
        self._ci = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(k) for k in ci) + r")(?!\w)", re.I) if ci else None
        self._cs = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(k.capitalize()) for k in cs) + r")(?!\w)") if cs else None

    def _sub(self, m: re.Match) -> str:
        who = self.owner.get(m.group(0).lower())
        return (self.labels.of(who) or "[name]") if who else "[name]"

    def replace(self, text: str) -> str:
        if self._ci: text = self._ci.sub(self._sub, text)
        if self._cs: text = self._cs.sub(self._sub, text)
        return text


# ---- masking a text ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------

_TOKEN = re.compile(r"\S+")
_WORD_CHAR = re.compile(r"\w")
_LONG_NUMBER = re.compile(r"(?<![\w.])\d(?:[ .\-]?\d){11,}(?![\w])")
_CARD_NUMBER = re.compile(r"(?<![\w.])\d(?:[ .\-]?\d){15,}(?![\w])")                              # 16 digits or more: a card number (mask.py would show a model [phone]; a kept review says [number])
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{3,4}){2,8}(?: ?[A-Z0-9]{1,4})?\b")
_WORDISH = re.compile(r"(?<![\w@'’])[^\W\d_]+(?:[\-'’][^\W\d_]{2,})*(?!\w)")                 # a word of letters of any alphabet, with hyphen or apostrophe parts of 2 letters or more (Jean-Luc, O'Brien; not 's or 't)


def _capitalised(w: str) -> bool:
    """A word written like a name: every part starts with a capital letter and is not all capitals, and the first part has 3 or more letters (or is one letter before an apostrophe, as in O'Brien).
    McDonald, José and Zoë are names; WHATEVER, iPhone and it's are not."""
    parts = re.split(r"[\-'’]", w); first = parts[0]
    one = len(first) == 1 and first.isupper() and len(parts) > 1 and ("'" in w or "’" in w)
    return (one or (len(first) >= 3 and first[0].isupper() and not first.isupper())) and all(p[0].isupper() and not p.isupper() for p in parts[1:])


_CONTRACTION = re.compile(r"['’](?:t|re|ve|ll|d|m)\b")
_REPORTING = re.compile(r"\s(?:said|says|told|tells|thinks|thought|asked|asks|wants|wanted|knows|knew|mentioned|called|texted|wrote|agrees|agreed|saw|heard|promised|claims|claimed|believes|believed|feels|felt)\b", re.I)
_PLACEHOLDER = re.compile(r"\[(?:email|phone|link|address|number|handle|name)\]")
_COMMON = frozenset("""monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december christmas easter ramadan eid diwali hanukkah
thanksgiving english zoom slack teams google whatsapp facebook instagram twitter thanks thank please sorry okay hello hey yes yeah fine sure well great good nice wow whatever never anyway maybe really actually
honestly seriously today tomorrow yesterday tonight this that there here what why how when where who which but and because then now just also still not don doesn didn can could would should will have has
had are was were let look see come stop wait listen dear love best regards cheers bye goodbye morning evening night boss mom dad mum team everyone everybody nobody someone anyone friend sir madam god
however obviously apparently basically frankly unfortunately meanwhile finally first second third next last once again sometimes always often since after before while until
if so or for from with about over under into only even such some many most more less much very quite rather too one two three four five six seven eight nine ten
mister missus jan feb mar apr jun jul aug sep sept oct nov dec mon tue tues wed thu thur thurs fri sat sun won isn aren wasn weren hasn haven hadn couldn wouldn shouldn ain
everything nothing something anything somebody anybody call
you your yours she her hers they them their theirs he him his we our ours it its hi no do did are is who whom whose whether although though unless whenever wherever
right alright perhaps otherwise instead besides sadly hopefully personally clearly exactly absolutely definitely certainly anyways yep nope yup huh hmm oops ugh congrats welcome agreed understood noted ready correct wrong true false enough
excuse pardon remember imagine suppose guess mr mrs ms miss mx dr prof professor sr jr st doctor sister brother mother father grandma grandpa aunt uncle cousin wife husband girlfriend boyfriend partner colleague manager teacher""".split())
_NOUN_ENDING = re.compile(r"(?:ung|ungen|heit|heiten|keit|keiten|schaft|schaften|tion|tionen|itaet|ismus)$")
_DIMINUTIVE = re.compile(r"(?:chen|lein)$")                                                  # Brötchen, Mädchen, Häuschen, Fräulein: a noun in German (a nickname such as Gretchen is a rare exception)
_COUNT = re.compile(r"\d[\d.,:/\-]*\.?$")
_STRETCHED = re.compile(r"(.)\1{2,}")
_LAUGH = re.compile(r"^(?:(?:ha|he|ho|hi|ja|je)+h?|lol(?:ol)*|lmao|rofl|omg|wtf|smh|idk|imo|imho|btw|fyi|asap|tbh)$")
# a full stop after one of these ends a title, not a sentence: "Dr. Patel", "Mr. Smith", "Ms. Okonkwo", "Prof. Lee" keep their name (the name after a title is a name, so it is masked)
_TITLES = frozenset("mr mrs ms miss mx dr prof sr jr st sra srta sres sras".split())
_TITLE_WORDS = _TITLES | frozenset("herr herrn frau pani pan madame monsieur mademoiselle signor signora signore senor señor senora señora fraulein fräulein".split())
_WORD_BEFORE = re.compile(r"([^\W\d_]+)$")


def _sentence_start(text: str, i: int) -> bool:
    j = i - 1
    while j >= 0 and text[j] in " \t\"'“‘([*_-—–": j -= 1
    if j < 0: return True
    if text[j] == ".":
        w = _WORD_BEFORE.search(text[max(0, j - 12):j])
        if w and w.group(1).lower() in _TITLES: return False
    return text[j] in ".!?…"


def _fold(w: str) -> str:
    """A word in lower case and plain letters (ä is ae, ß is ss, other accents go), to compare it with the lists above."""
    w = w.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss").replace("ł", "l")
    return unicodedata.normalize("NFKD", w).encode("ascii", "ignore").decode()


def _more_everyday(low: str, german: bool = False) -> bool:
    """Whether a capitalised word is an everyday word of the newer lists (review_words): never a name, unless a title stands right before it. Also a word written long (Noooo, Pleaseee, Sorryyy) and a laugh or
    an abbreviation (Haha, Lol, Omg). The long list of German nouns (DE_NOUNS_MORE) counts only in a German text (`german`): in any other text a capitalised word like Pilz or Nagel is a surname, not a noun."""
    if low in _COMMON_MORE or _fold(low) in _COMMON_MORE or _fold(low) in _DE_NOUNS or (german and _fold(low) in _DE_NOUNS_MORE) or _LAUGH.match(low): return True
    short = _STRETCHED.sub(r"\1", low)
    return short != low and (short in _COMMON or short in _COMMON_MORE or bool(_LAUGH.match(short)))


def _after_title(text: str, i: int) -> bool:
    """Whether a title stands right before position i ("Mr. Land", "Frau Berg", "Sra. López"): the word after a title is a name, also when it is an everyday word."""
    raw = _token_before(text, i)
    return bool(raw) and raw.strip("\"'“”‘’()[]").rstrip(".").lower() in _TITLE_WORDS


_LABEL = re.compile(r"P\d+|\[name\]")


def _after_name(text: str, i: int) -> bool:
    """Whether a first name or a name that is already masked stands right before position i ("John Nagel", "Hans Pilz", "P1 Licht"): a capitalised word there is the rest of the name, also when it is an everyday word
    of the newer lists (a noun that is also a surname)."""
    raw = _token_before(text, i).strip("\"'“”‘’()[],;:!?.")
    return bool(raw) and (bool(_LABEL.fullmatch(raw)) or (raw[:1].isupper() and _fold(raw) in _FIRST))


_DE_ARTICLES = frozenset("der die das den dem des ein eine einen einem einer eines".split())


_POLISH_LETTER = re.compile("[ąćęłńśźżĄĆĘŁŃŚŹŻ]")
_DE_POLISH_SHARED = frozenset("ich im nie sie".split())
_CAP_NEXT = re.compile(r"\s+[A-ZÄÖÜ][a-zäöüß]")
_DE_WEAK = frozenset("nie sie fast halt im lass eben".split())                               # German words that are also words of Polish (nie, się), English (fast, halt, im for I'm, lass) or Dutch: they never make a text German alone, ("you die fast")


def _de_hits(text: str) -> tuple[set, set, list]:
    """(strong German words, weak ones, all folded words) of a text. A Polish "się" folds to "sie" and is never German; "Sie" and "sie" without the accent count as weak."""
    folded, strong, weak = [], set(), set()
    for m in re.finditer(r"[^\W\d_]+", text):
        raw = m.group(0)
        if raw.lower() == "się": continue                                                     # Polish "się" (folded: sie) is not German "sie"
        f = _fold(raw); folded.append(f)
        if f in _DE_WORDS:
            if f == "im" and _CAP_NEXT.match(text, m.end()): strong.add(f)                    # "Er ist im Verein", "Im Büro": "im" before a capitalised noun is German; "im watching", "im told" are English
            else: (weak if f in _DE_WEAK else strong).add(f)
    return strong, weak, folded


def german_like(text: str) -> bool:
    """Whether a text is German: two different everyday German words (`_DE_WORDS`) in it, or one of them and a German article (der, die, das, den, dem, ein ...). Sure or silent: one word alone, or words that other
    languages share (`_DE_WEAK`: nie, sie, fast, halt, im ...; Polish "nie ... się", English "hurt you fast, you die"), say nothing alone: a weak word counts for nothing, except "sie" next to one strong word."""
    strong, weak, folded = _de_hits(text)
    if _POLISH_LETTER.search(text): strong = strong - _DE_POLISH_SHARED; weak = set()              # Polish letters: "ich" (their), "im" (them), "nie", "się" are Polish words there
    if len(strong) >= 2: return True
    article = any(f in _DE_ARTICLES and f not in strong for f in folded)
    if len(strong) == 1: return "sie" in weak or article                                           # "Sie sind nett"; "im" (I'm) and "fast" say nothing: "Das Boot is a great film, im watching it"
    return "sie" in weak and article                                                              # "Sie hat den Führerschein bestanden"


def german_chat(texts: Sequence[str]) -> bool:
    """Whether a whole chat is German: `language_guess` says it is clearly not English, and everyday German words are a clear share of its words. Reads at most 400 messages, spread over the chat. Never raises."""
    try:
        from . import language_guess
        ts = [str(t) for t in texts if isinstance(t, str) and t.strip()]
        if len(ts) > 400: step = len(ts) / 400.0; ts = [ts[int(i * step)] for i in range(400)]
        if not ts or not language_guess.looks_not_english(ts): return False
        words = hits = 0
        for t in ts:
            ws = [_fold(w) for w in re.findall(r"[^\W\d_]+", t)]; words += len(ws); hits += sum(1 for w in ws if w in _DE_WORDS)
        return words >= 40 and hits >= 0.06 * words
    except Exception:
        return False


def _token_before(text: str, i: int) -> str:
    """The word-with-its-punctuation (up to 40 characters) that stands just before position i, when only spaces lie between, else an empty string. Walks back, so it is as long as the word and no more."""
    j = i - 1
    if j < 0 or not text[j].isspace(): return ""
    while j >= 0 and text[j].isspace(): j -= 1
    k = j
    while k >= 0 and not text[k].isspace() and j - k < 40: k -= 1
    return text[k + 1:j + 1]


_DE_PLURALS = frozenset(("en", "n", "nen", "ern", "se"))                                      # endings that make a plural and no possessive form of a name
_DE_ENDINGS = ("en", "er", "ern", "nen", "es", "se", "ses", "s", "n", "e")                    # the endings of a plural or of a case: Zahlen, Hause, Freunden, Autos, Kinder


def _de_known(f: str) -> bool:
    """Whether the folded word is a German noun of the lists (review_words), itself or without a plural or case ending (Zahlen -> Zahl, Hause -> Haus, Freunden -> Freund)."""
    if f in _DE_SURNAMES: return False                                                          # Pilz, Nagel, Maler (not Mal + er): a surname that is also a noun is a noun only after an article
    if f in _DE_NOUNS or f in _DE_NOUNS_MORE: return True
    for e in _DE_ENDINGS:
        if len(f) - len(e) >= 3 and f.endswith(e):
            b = f[:-len(e)]
            if b in _DE_NOUNS or b in _DE_NOUNS_MORE or (e in _DE_PLURALS and b in _DE_SURNAMES): return True      # Zwiebeln, Hecken, Messern: the plural of a surname-noun is hardly a surname ("Nagels" is: not here)
    return False


_DE_TAIL_MAX = max(map(len, _DE_HEADS)) + max(map(len, _DE_ENDINGS))                           # the longest end of a word that can be a head with an ending: a longer end is neither


def _de_compound(f: str) -> bool:
    """Whether the folded word is a compound that ends in a noun of DE_HEADS (Handynummer, Geburtstagsgeschenk, Kaffeemaschine, Hausschluessel), with at least 3 letters in front of it. Only the ends that are as long as a
    head with an ending are looked at (the others cannot be one), so a word of 4,000 letters costs what a word of 20 does (it used to copy every end of it: the square of its length)."""
    for n in range(4, min(len(f) - 3, _DE_TAIL_MAX) + 1):
        t = f[len(f) - n:]
        if t in _DE_HEADS: return True
        for e in _DE_ENDINGS:
            if len(t) - len(e) >= 4 and t.endswith(e) and t[:-len(e)] in _DE_HEADS: return True
    return False


def _german_noun(text: str, m: re.Match, german: bool, slot: bool = False) -> bool:
    """Whether the capitalised word `m` is a German noun and not a name. A word right after a German-only article or joined preposition (`_DE_CUES`) is. In a German text (`german`) so is a word after the other
    articles (`_DE_SHARED`) or after a number, one with a noun ending (-ung, -heit, -keit ...) and one the lists know (also with a plural or case ending, or at the end of a compound: `_de_known`, `_de_compound`).
    A first name is never a noun here ("beim Klaus", "die Anna"): it is masked all the same. A word after an article AND an adjective ("der nette Kowalski") is not taken for a noun: on 226 made-up lines that rule
    kept no more nouns, and it would have let surnames through. A word of DE_SURNAME_NOUNS (Pilz, Licht, Sand ...) is a noun only after an article or a number, and a word right after a first name or a masked name
    (`slot`) is never one by its list."""
    f = _fold(m.group(0))
    if f in _FIRST: return False
    if german and not slot and ((len(f) >= 7 and _NOUN_ENDING.search(f)) or (len(f) >= 6 and _DIMINUTIVE.search(f)) or _de_known(f) or _de_compound(f)): return True
    raw = _token_before(text, m.start())
    if not raw: return False
    if raw[-1:] in ",;:!?([\"“”" or raw.endswith("..."): return False
    cue = _fold(raw.strip("\"'“”‘’()[]"))
    return cue in _DE_CUES or (german and (cue in _DE_SHARED or bool(_COUNT.match(raw))))


def _other_names(text: str, german: bool = False) -> str:
    """A capitalised word inside a sentence that is not an everyday word, a day, a month or a known service is most likely a name: it becomes [name]. At the start of a sentence a word counts only when a comma
    follows it ("Jordan, can you ..."). Names written in lower case cannot be seen this way. In German text (`german`, or two everyday German words in the text) a capital letter says little, because every noun has
    one: a noun after an article, a joined preposition or a number is left alone ("am Bahnhof", "um 10 Uhr"), a first name never is."""
    de = bool(german) or german_like(text)
    def sub(m: re.Match) -> str:
        w = m.group(0); low = w.lower(); rest = text[m.end():m.end() + 4]
        if not _capitalised(w) or low in _COMMON or _CONTRACTION.match(rest): return w
        slot = _after_name(text, m.start()) or _after_title(text, m.start())                  # "John Nagel", "Hans Baumgarten", "Frau Sonnenschein": a word right after a first name, a masked name or a title is the rest of the name, whatever the lists say (before wave 3 it always was)
        if _more_everyday(low, de) and not _after_title(text, m.start()) and not slot: return w
        if _sentence_start(text, m.start()): return "[name]" if rest.startswith(",") or _REPORTING.match(text, m.end()) else w
        return w if _german_noun(text, m, de, slot) else "[name]"
    return _WORDISH.sub(sub, text)


def _number(m: re.Match) -> str:
    """A long number becomes [number], except the sets of a match ("21-19 18-21 15-12", "25-23 25-21 20-25 25-22"): the masker of a model keeps those too (mask._SCORES) and they say nothing about a person."""
    return m.group(0) if mask._SCORES.fullmatch(m.group(0)) else "[number]"


def _at_token(m: re.Match) -> str:
    w = m.group(0)
    if "@" not in w or not _WORD_CHAR.search(w): return w
    return "[handle]" if w.startswith("@") else "[email]"


def mask_text(text: str, names: Names) -> str:
    """One message as it may be kept: on one line, without contact details, long numbers, handles and names. It is NOT cut here (see `fit`)."""
    t = " ".join(str(text or "").split())
    t = _IBAN.sub("[number]", t)
    t = _CARD_NUMBER.sub(_number, t)
    t = mask.mask_text(t)                                                                   # links with or without https://, @handles and "IG: name", phone numbers, addresses: the same rules a model is shown
    t = _TOKEN.sub(_at_token, t)                                                            # any other word with an @ and a letter or digit in it: a handle or an address (one pass, linear: a long word cannot make it slow)
    t = _LONG_NUMBER.sub(_number, t)
    t = names.replace(t)
    return _other_names(t, bool(getattr(names, "german", False)))


def fit(text: str, limit: int = EXCERPT_CHARS) -> str:
    """At most `limit` characters, cut at a word end, never inside a [placeholder]."""
    if len(text) <= limit: return text
    cut = text[:limit - 1]
    if " " in cut[-30:]: cut = cut[:cut.rindex(" ")]
    k = cut.rfind("[")
    if k != -1 and "]" not in cut[k:]: cut = cut[:k]
    return cut.rstrip(" ,;:-") + "…"


def has_words(text: str) -> bool:
    """Whether a masked text still says something: letters outside the placeholders and the P labels."""
    return bool(re.search(r"[^\W\d_]", re.sub(r"\bP\d+\b", "", _PLACEHOLDER.sub("", text))))


def is_handoff(text: str) -> bool:
    """The hand-off screen of the engine: words about threats, self-harm and the like. Such a message is never kept. Never raises.
    This reads ONE message. A threat typed in pieces is only seen when the pieces are read together: use `withheld_numbers` (an upload) or `hold_lines` (lines without one)."""
    try:
        from . import pipeline
        from .engine import ptb_boundary
        return bool(ptb_boundary.screen(text, pipeline.message_features(text)).handoff)
    except Exception:
        return True                                                       # when in doubt the message is not kept


_CONJUNCTIONS = ("and ", "then ", "so ", "but ", "or ", "und ", "oraz ", "y ")                  # (not "i": it is the Polish "and" and the English "I")
_LEAD_INS = ("I will ", "Zaraz ci ", "Nie chcę ", "Te voy ")                      # the lead of a threat or of self-harm wording in English, Polish ("Zaraz ci", "Nie chcę") and Spanish ("Te voy")


# Harmless lines that start like the end of a threat once a lead is put in front of them, by lead (found by trying 57 harmless lines in 12 languages with each lead): "Matar el tiempo con un libro" is "kill time", "Żyć trzeba z uśmiechem" is
# a saying, not "Nie chcę żyć". They are tried with the lead only when they are NOT one of these. A list of idioms, never complete.
_LEAD_TRAPS = {"I will ": re.compile(r"Die\s+[A-ZÄÖÜ][a-zäöüß]+"),                                                      # "Die Stimmung war gut": the German article and a noun with a capital letter ("Die cast models" is English and is still tried)
               "Te voy ": re.compile(r"(?:matar|matarse)\s+(?:el|la|las|los|al|o|a)\s+(?:tiempo|sed|sede|hambre|fome|curiosidad|gusanillo|aburrimiento|rato|tempo)\b", re.I),
               "Nie chcę ": re.compile(r"[żz]y[ćc]\s+(?:trzeba|można|mozna|warto|należy|nalezy|w\s+\w+\s+jest)\b", re.I)}


def _german_line(text: str) -> bool:
    """Whether a line is German: none of the leads is German, and a German article at the start of a line ("Die Kinder spielen im Garten") reads as the English "die" when "I will " stands in front of it."""
    return german_like(text)


def completes_a_threat(text: str) -> bool:
    """A message that reads as the end of a threat or of self-harm wording once a lead is put in front of it ("kill you tonight" <- "I will kill you tonight"; the leads of Polish and Spanish are in `_LEAD_INS`): the second
    half of a threat typed in pieces whose first half is not here. A review kept by an older version can hold only that half (the first half was outside the two messages of context), and the screen of one message
    cannot see it alone. The same screen as `is_handoff` is asked, with each of the leads in turn (`_LEAD_INS`). Never raises."""
    t = str(text or "").strip()
    if not 0 < len(t) <= 400: return False
    if _german_line(t): return False                                                                                              # a German line is screened as it stands, with no lead in front of it
    tails = [t] + [t[len(c):].lstrip() for c in _CONJUNCTIONS if t.lower().startswith(c) and len(t) > len(c)]                    # a second half often starts with "and"
    return any(is_handoff(lead + x) for x in tails for lead in _LEAD_INS if not (lead in _LEAD_TRAPS and _LEAD_TRAPS[lead].match(x)))


def spaced_out(text: str) -> bool:
    """A line of single letters ("t y p e d  l i k e  t h i s") whose word breaks were lost when its spaces were folded into one: the screens read a double space as the break between two words, so every place where one break
    may have been is tried, and (for a line of at most 24 pieces) every two places. Only a line of at least 6 pieces of which 7 in 10 are single characters is looked at. A line of more words than that is read as
    the screens read it. Never raises."""
    toks = str(text or "").split(); n = len(toks)
    if not 6 <= n <= 60 or sum(1 for x in toks if len(x) == 1) < 0.7 * n: return False
    toks = [x[:SPACED_TOKEN_MAX] for x in toks]                                          # a piece that is not a letter is a word: the first 40 characters of it say what it is (every try reads ALL the pieces again: up to 250 tries; with a piece of 4,000 characters in the line it took 2.5 seconds)
    def join(cuts):
        out = []; last = 0
        for c in cuts: out.append(" ".join(toks[last:c])); last = c
        out.append(" ".join(toks[last:]))
        return "  ".join(out)
    if any(is_handoff(join((i,))) for i in range(2, n - 1)): return True
    return n <= 24 and any(is_handoff(join((i, j))) for i in range(2, n - 3) for j in range(i + 2, n - 1))


SPACED_TOKEN_MAX = 40                                                                  # characters of one piece of a spaced-out line that the tries read (see `spaced_out`)
READ_MAX = 20000                                                                       # the hand-off screens read this many characters of a text (handoff_extra.MAX_CHARS, the engine's cap); a line longer than that is not a message (a message is cut at 4,000) and is held back unread


def held_alone(text: str) -> bool:
    """Whether one line must be held back without any line next to it: the screen of one message, a line that completes a threat, a line of letters spaced out. A line longer than READ_MAX characters is held back
    without being read (when in doubt a line is not kept): so a name or a quote read from a file that was changed by hand costs nothing, whatever its length."""
    return len(str(text or "")) > READ_MAX or is_handoff(text) or completes_a_threat(text) or spaced_out(text)


# ---- the hand-off screen of the review: the SAME messages the analysis holds back ------------------------------------------------------------------------------------------------------------
# The analysis (pipeline.prepare) screens each message AND one speaker's next 2 or 3 messages joined, and holds back every piece of a threat typed in pieces (and the lead-in and the tail next to it). The review
# must hold back at least the same messages, in the same way, wherever a message can leave: the page, the review file, the teaching files, the prompts of Evaluate. So it asks the analysis itself, over the whole
# upload, and adds three things on top:
#   - the same joined windows over each speaker's OWN next messages, whatever the other person wrote in between (a reply between two pieces, or a volume of "an even spread" that drops the messages between them);
#   - for lines that have no upload behind them (an expired run, a review already in the file), the same one-by-one screen and the same joined windows over the lines themselves;
#   - for what is KEPT in a file, a message that reads as the end of a threat when a lead is put in front of it (`completes_a_threat`): an older review may hold only the second half.
NEAR = 6                                                                    # two messages of one speaker that are this many places apart or fewer can be pieces of one threat
_HELD: "OrderedDict[tuple, frozenset[int]]" = OrderedDict()                 # the numbers held back per upload (numbers only, never text), the last few uploads
_HELD_MAX = 12
_HELD_LOCK = threading.Lock()


def _ends_sentence(text: str) -> bool:
    """A message that ends a sentence (. ! ? or the same in Chinese or Japanese), not an ellipsis: what is typed after it does not continue it (the same rule as the analysis)."""
    t = str(text).rstrip()
    return t[-1:] in (".", "!", "?", "。", "！", "？") and not t.endswith("...")


def _joined_check():
    """The question the analysis asks of the joined text of a few messages (pipeline._joined_is_handoff), with the answer remembered for this call. When in doubt a joined text is a hand-off."""
    from . import handoff_extra, pipeline
    ask = getattr(pipeline, "_joined_is_handoff", None)
    if ask is None:
        from .engine import ptb_boundary
        ask = lambda t: bool(ptb_boundary.screen(t, {}).handoff) or handoff_extra.extra_screen(t)
    said: dict[str, bool] = {}

    def check(t: str) -> bool:
        if t not in said:
            try: said[t] = bool(ask(t))
            except Exception: said[t] = True
        return said[t]
    return check


def _leads_in(text: str) -> bool:
    """Whether a message stops where a lead-in ends ("I'm going to", "so I", "and") and does not end its sentence: the same question the analysis asks (handoff_extra._open_end). Without that question, any
    message that does not end its sentence."""
    if _ends_sentence(text): return False
    try:
        from . import handoff_extra
        f = getattr(handoff_extra, "_open_end", None)
        return bool(f(text)) if callable(f) else True
    except Exception:
        return True


def _runs(places: Sequence[int], near: int) -> list[list[int]]:
    """Places in increasing order, cut into runs in which each place is at most `near` after the one before."""
    out: list[list[int]] = []
    for p in places:
        if out and p - out[-1][-1] <= near: out[-1].append(p)
        else: out.append([p])
    return out


def _windows(texts: Sequence[str], hand: Sequence[bool], skip: Sequence[bool], check, places: Sequence | None = None) -> set[int]:
    """The places of the pieces of a threat typed in pieces among ONE speaker's messages, in order: the windows of handoff_extra.joined_hits and the lead-in left standing before one, nothing more (the message that
    follows an open piece is not pulled in: here it may be a new message after the other person's reply). The messages are the speaker's own, with other people's messages between them left out, so this finds a
    threat that was typed with a reply in between, or that a sample of the chat has put together.
    Like the analysis, a window that finds nothing with consecutive pieces is tried again with pieces of the speaker that say nothing ("ok", "lol", "brb": handoff_extra.is_filler) or are never read (`skip`) stepped over,
    up to handoff_extra.JOIN_BRIDGES in a row; the pieces stepped over are not set aside. `places` (the place of each message in the chat, or of each line; None where it is not known) keeps the pieces of such a window at
    most NEAR places apart, as the analysis does (consecutive pieces are NEAR apart at most, but a piece stepped over adds its own place)."""
    from . import handoff_extra
    top = getattr(handoff_extra, "JOIN_MAX_MESSAGES", 3); room = getattr(handoff_extra, "JOIN_MAX_CHARS", 200); closed = getattr(handoff_extra, "_closed", _ends_sentence)
    over = getattr(handoff_extra, "step_back", None); filler = getattr(handoff_extra, "is_filler", None); bridges = int(getattr(handoff_extra, "JOIN_BRIDGES", 0)) if (callable(over) and callable(filler)) else 0
    marked: set[int] = set(); firsts: set[int] = set(); said: dict[int, bool] = {}

    def bridge(i: int) -> bool:                                                               # a piece a window may step over: it says nothing, or it is never read; a held piece or a piece already in a window is not one
        if hand[i] or i in marked: return False
        if skip[i]: return True
        if i not in said: said[i] = bool(filler(texts[i]))
        return said[i]

    def apart(a: int, b: int) -> bool:                                                        # more than NEAR places between two pieces (when the places are known)
        return places is not None and places[a] is not None and places[b] is not None and places[b] - places[a] > NEAR
    for k in range(1, len(texts)):
        if hand[k] or skip[k] or k in marked: continue
        for size in range(2, top + 1):
            lo = k - size + 1
            if lo < 0: break
            if any(hand[i] or skip[i] or i in marked or closed(texts[i]) for i in range(lo, k)): break
            joined = " ".join(str(texts[i]).strip() for i in range(lo, k + 1))
            if len(joined) > room: break
            if check(joined): marked.update(range(lo, k + 1)); firsts.add(lo); break
        if not bridges or k in marked or bridge(k): continue
        for size in range(2, top + 1):                                                        # the same windows with the pieces that say nothing stepped over
            got = over(range(len(texts)), k, size, bridge)
            if got is None: break
            members, steps = got
            if not steps: continue                                                            # consecutive pieces: the plain window above was this one
            if any(apart(a, b) for a, b in zip(members, members[1:])): break
            if any(hand[i] or i in marked or closed(texts[i]) for i in members[:-1]): break
            joined = " ".join(str(texts[i]).strip() for i in members)
            if len(joined) > room: break
            if check(joined): marked.update(members); firsts.add(members[0]); break
    pulled: set[int] = set()
    for lo in firsts:                                                                         # a lead-in left standing just before a window ("I", "I'm going to") goes with it, as the analysis does
        j = lo; parts = 0
        while parts < top - 1 and j - 1 >= 0:
            p = j - 1
            if hand[p] or skip[p] or p in marked or not _leads_in(texts[p]):
                run = 0                                                                       # not a lead-in: when it says nothing (or is never read), the lead-in may stand on its other side
                while bridges and p >= 0 and run < bridges and bridge(p): p -= 1; run += 1
                if not run or p < 0 or hand[p] or skip[p] or p in marked or not _leads_in(texts[p]) or apart(p, j): break
            pulled.add(p); j = p; parts += 1
    return marked | pulled


def _chat_held(turns: Sequence[dict]) -> set[int]:
    """The message numbers the analysis holds back in these turns (pipeline.prepare), plus the numbers of the pieces of a threat that one speaker typed with other people's messages in between."""
    from . import pipeline
    prepared = pipeline.prepare(turns)
    held = {m["i"] for m in prepared if m["hand"]}
    check = _joined_check(); by: dict[str, list[int]] = defaultdict(list)
    for p, m in enumerate(prepared): by[m["speaker"]].append(p)
    for who, places in by.items():
        for run in _runs(places, NEAR):
            if len(run) < 2: continue
            texts = [prepared[p]["text"] for p in run]; hand = [bool(prepared[p]["hand"]) for p in run]; skip = [bool(prepared[p]["contact"] or prepared[p]["pasted"]) for p in run]
            for k in _windows(texts, hand, skip, check, places=run): held.add(prepared[run[k]]["i"])
    return held


def _screen_stamp() -> tuple:
    """Which screens are in use (only their identity), so that an answer remembered for an upload is never used with another screen."""
    from . import handoff_extra, pipeline
    return (id(pipeline.prepare), id(pipeline.is_handoff), id(handoff_extra.extra_screen), id(handoff_extra.joined_hits), id(getattr(pipeline, "_joined_is_handoff", None)))


def _turn(m: Mapping) -> dict:
    t = m.get("t")
    return {"n": m["n"], "who": str(m.get("who") or ""), "text": str(m.get("text") or ""), "t": t if isinstance(t, (int, float)) and not isinstance(t, bool) else None,
            "pasted": bool(m.get("pasted")), "contact_only": bool(m.get("contact_only"))}


_HELD_NEAR: "OrderedDict[tuple, frozenset[int]]" = OrderedDict()           # the same for slices of an upload
_HELD_NEAR_MAX = 256
SLICE = 40                                                                  # the messages on each side of the ones asked about that are screened with them (a threat typed in pieces spans a handful of messages)


def _digest(msgs: Sequence[dict]) -> bytes:
    h = hashlib.sha256()
    for m in msgs: h.update(f"{m['n']}\x1f{m['who']}\x1f{m['text']}\x1f{int(m['pasted'])}{int(m['contact_only'])}\x1e".encode("utf-8", "replace"))
    return h.digest()


def _held_of(msgs: Sequence[dict]) -> frozenset[int]:
    """The numbers held back among these messages (a whole upload or a slice of one), built the way pipeline.start builds its turns: a link, email or phone number straight after the same speaker's message is part of
    that message."""
    from . import pipeline
    turns: list[dict] = []; aside: list[dict] = []
    for m in msgs:
        if m["contact_only"] and turns and turns[-1]["who"] == m["who"]: aside.append(m); continue
        turns.append(m)
    return frozenset(_chat_held(turns) | {m["n"] for m in aside if pipeline.is_handoff(m["text"])})


def _held_cached(msgs: Sequence[dict], cache: "OrderedDict[tuple, frozenset[int]]", limit: int) -> frozenset[int]:
    """`_held_of`, remembered by content (and by the screens in use), numbers only."""
    key = (_digest(msgs), *_screen_stamp())
    with _HELD_LOCK:
        if key in cache: cache.move_to_end(key); return cache[key]
    held = _held_of(msgs)
    with _HELD_LOCK:
        cache[key] = held
        while len(cache) > limit: cache.popitem(last=False)
    return held


def withheld_numbers(chat: Sequence[Mapping] | None, near: Iterable[int] | None = None) -> frozenset[int]:
    """The numbers of the messages of an upload that must not leave: the ones the analysis holds back (pipeline.prepare over the upload, built the way pipeline.start builds its turns), also every piece of a threat
    typed in pieces, and the pieces found by the joined windows over one speaker's own next messages. If the screens cannot run, every message is held back. Numbers only: the answer is remembered and holds no text.
    With `near` (message numbers) only the messages around those numbers are screened (SLICE on each side, together with the other messages of that stretch): the answer is right for the numbers asked about and
    comes at once, where the whole upload of 20,000 messages takes 16 seconds. Without it the whole upload is screened (once; then the answer is remembered for the last few uploads)."""
    msgs = [_turn(m) for m in chat or [] if isinstance(m, Mapping) and isinstance(m.get("n"), int) and not isinstance(m.get("n"), bool)]
    if not msgs: return frozenset()
    try:
        if near is None: return _held_cached(msgs, _HELD, _HELD_MAX)
        want = {n for n in near if isinstance(n, int) and not isinstance(n, bool)}
        places = [i for i, m in enumerate(msgs) if m["n"] in want]
        out: set[int] = set()
        for run in _runs(places, 2 * SLICE):
            lo, hi = max(0, run[0] - SLICE), min(len(msgs), run[-1] + SLICE + 1)
            out |= _held_cached(msgs[lo:hi], _HELD_NEAR, _HELD_NEAR_MAX)
        return frozenset(out)
    except Exception as e:                                                    # the type only: an exception message could hold text
        log.error("review screen failed: %s", type(e).__name__)
        return frozenset(m["n"] for m in msgs)                                 # when in doubt nothing of this chat is kept


def _alone(text: str, completions: bool, memo: dict | None) -> bool:
    """The test of one line by itself (`hold_lines`), remembered in `memo` when there is one. A line longer than READ_MAX characters is held back unread (and is not put in `memo`)."""
    if len(text) > READ_MAX: return True
    if memo is None: return is_handoff(text) or spaced_out(text) or (completions and completes_a_threat(text))
    k = (text, completions)
    if k not in memo: memo[k] = is_handoff(text) or spaced_out(text) or (completions and completes_a_threat(text))
    return memo[k]


def hold_lines(lines: Sequence[tuple], lead_in: bool = True, completions: bool = True, memo: dict | None = None, check=None) -> list[bool]:
    """Which of these lines must be held back, for lines that have no upload behind them. Each line is (who, text, message number or None). True for:
      - a line that is a marker of a withheld or pasted message,
      - a line that the one-message screen holds back (`is_handoff`), or that reads as the end of a threat when a lead is put in front of it (`completes_a_threat`: the first half is not here),
      - every line of a joined window that the analysis would hold back: one speaker's next 2 or 3 lines, together at most 200 characters, with other people's lines in between left out (lines that are more than
        NEAR message numbers apart are not joined; a line without a number is taken as near; up to handoff_extra.JOIN_BRIDGES lines of the same speaker that say nothing, "ok" or "lol", are stepped over and not held),
      - the neighbours that the analysis pulls in (handoff_extra.joined_hits: a held line that does not end its sentence takes the next line or two of the same speaker with it, and a lead-in right before a held
        line is taken too) for lines that follow each other (message numbers one after the other, or no numbers at all),
      - with `lead_in`, the line right before a line that the one-message screen holds back alone (or before a marker), when it is the same speaker's and stops where a lead-in ends ("I'm going to", "so I")
        and does not end a sentence: the first half of a threat whose second half the screen sees alone.
    With `completions` false the last test is left out (the page shows a message the analysis shows; what is kept in a file is held to the stricter rule). When the screens cannot run every line is held back.
    `memo` (a dict) and `check` (from `_joined_check`) may be given to share the answers between calls, for a caller that screens many lines that repeat (the whole review file): they hold texts and yes or no, in memory."""
    n = len(lines)
    if not n: return []
    try:
        who = [w for w, _t, _n in lines]; texts = [str(t or "") for _w, t, _n in lines]; nums = [x if isinstance(x, int) and not isinstance(x, bool) else None for _w, _t, x in lines]
        marker = [t in (WITHHELD, PASTED) for t in texts]
        from . import handoff_extra
        alone = [marker[i] or _alone(texts[i], completions, memo) for i in range(n)]; flags = list(alone); check = check or _joined_check()
        cuts = [i for i in range(1, n) if nums[i - 1] is not None and nums[i] is not None and nums[i] != nums[i - 1] + 1]                    # a gap in the message numbers: other messages stood between these two lines
        for a, b in zip([0, *cuts], [*cuts, n]):                                                                                  # 1. as the analysis reads them: lines that follow each other, other people's lines stop a run
            for k in handoff_extra.joined_hits(who[a:b], texts[a:b], alone[a:b], marker[a:b], check): flags[a + k] = True
        mine: dict = defaultdict(list)
        for i in range(n): mine[who[i]].append(i)
        for idx in mine.values():                                                                                                 # 2. each speaker's own lines, with the others' left out (the windows only)
            parts = [[idx[0]]]
            for j in idx[1:]:
                if nums[parts[-1][-1]] is not None and nums[j] is not None and nums[j] - nums[parts[-1][-1]] > NEAR: parts.append([j])
                else: parts[-1].append(j)
            for part in parts:
                if len(part) > 1:
                    for k in _windows([texts[j] for j in part], [flags[j] for j in part], [marker[j] for j in part], check, places=[nums[j] for j in part]): flags[part[k]] = True
        if lead_in:
            filler = getattr(handoff_extra, "is_filler", None); bridges = int(getattr(handoff_extra, "JOIN_BRIDGES", 0)) if callable(filler) else 0
            for i in range(1, n):                                            # the open line right before a line the screen holds alone (or a marker) may be the first half of it
                near = nums[i - 1] is None or nums[i] is None or nums[i] - nums[i - 1] <= NEAR
                if alone[i] and near and not flags[i - 1] and who[i - 1] == who[i] and not marker[i - 1] and _leads_in(texts[i - 1]): flags[i - 1] = True
                elif alone[i] and bridges:                                   # ... also with up to JOIN_BRIDGES lines of the same speaker that say nothing ("ok", "lol") in between, as the analysis does
                    p = i - 1; steps = 0
                    while p >= 0 and steps < bridges and who[p] == who[i] and not flags[p] and not marker[p] and filler(texts[p]): p -= 1; steps += 1
                    if steps and p >= 0 and who[p] == who[i] and not flags[p] and not marker[p] and _leads_in(texts[p]) and (nums[p] is None or nums[i] is None or nums[i] - nums[p] <= NEAR): flags[p] = True
        return flags
    except Exception as e:
        log.error("review screen failed: %s", type(e).__name__)
        return [True] * n


# ---- the quotes of one item --------------------------------------------------------------------------------------------------------------------------------------------------------------------

def pick(entries: Sequence[Mapping], k: int = MAX_EXCERPTS) -> list[Mapping]:
    """At most k entries in message order, spread over the whole list (the first, one from the middle, the last). Entries without a message number are left out."""
    es = sorted((e for e in entries if isinstance(e.get("n"), int) and not isinstance(e.get("n"), bool)), key=lambda e: e["n"]); uniq: list[Mapping] = []
    for e in es:
        if not uniq or uniq[-1]["n"] != e["n"]: uniq.append(e)
    if len(uniq) <= k: return uniq
    idx = sorted({round(i * (len(uniq) - 1) / (k - 1)) for i in range(k)})
    return [uniq[i] for i in idx]


def index_chat(chat: Sequence[Mapping] | None) -> tuple[dict[int, Mapping], list[int]]:
    by_n = {m["n"]: m for m in chat or [] if isinstance(m, Mapping) and isinstance(m.get("n"), int)}
    return by_n, sorted(by_n)


def people_of(result: Mapping, item: Mapping, chat: Sequence[Mapping] | None) -> list[str]:
    """Every name that may show up in a quote: the people of the result, of the item and of the whole chat."""
    out: list[str] = []
    for n in (result.get("summary") or {}).get("participants") or []: out.append(n)
    for n in (item.get("actor"), item.get("target"), *(item.get("roles") or {}).values(), *(e.get("who") for e in item.get("evidence") or [])): out.append(n)
    for m in chat or []:
        if isinstance(m, Mapping) and m.get("who") not in out: out.append(m.get("who"))
    return [n for n in dict.fromkeys(x for x in out if isinstance(x, str) and x.strip())]


def snapshot(item: Mapping, people: Sequence[str], chat: Sequence[Mapping] | None = None) -> dict:
    """What the review file keeps of an item: {excerpts: [{who, text}] (up to 3), context_before: [{who, text}] (up to 2), roles: {...} | None (P labels only), withheld: how many messages were left out}.
    `chat` is the upload (the messages of the whole chat); without it there is no context and the quotes come from the result (a pattern's quote is then only what the page shows).
    A message the analysis holds back (`withheld_numbers`: also every piece of a threat typed in pieces) is never kept; the quotes that come from the result instead of an upload are screened together (`hold_lines`)."""
    by_n, order = index_chat(chat); labels = Labels(); names = Names(people, labels); withheld = 0
    names.german = bool(by_n) and german_chat([m.get("text") for m in by_n.values()])               # a German chat: a capital letter in the middle of a sentence says little (see `_other_names`)
    picked = pick(item.get("evidence") or [])
    ctx_raw: list[Mapping] = []
    if picked and by_n:
        first = picked[0]["n"]; before = [n for n in order if n < first][-MAX_CONTEXT:]
        ctx_raw = [by_n[n] for n in before]
    held = withheld_numbers(chat, near=[m["n"] for m in ctx_raw] + [e["n"] for e in picked]) if by_n else frozenset()           # only the messages that can leave are screened, with their neighbours
    srcs = [by_n.get(e["n"]) for e in picked]; stop = [s is not None and s["n"] in held for s in srcs]
    if not names.german:                                                        # a chat that is not German as a whole, or lines without an upload: the lines that are kept, read together, may still be German
        names.german = german_like(" ".join(str((s or e).get("text") or "") for e, s in zip(picked, srcs)) + " " + " ".join(str(m.get("text") or "") for m in ctx_raw))
    ctx: list[dict] = []
    for m in ctx_raw:                                                           # oldest first, so P1 is whoever spoke first in what is kept
        who = labels.of(m.get("who")); text = str(m.get("text") or "")
        if m.get("pasted"): ctx.append({"who": who, "text": PASTED}); continue
        if m["n"] in held or is_handoff(text) or completes_a_threat(text): ctx.append({"who": who, "text": WITHHELD}); withheld += 1; continue
        t = fit(mask_text(text, names))
        if has_words(t): ctx.append({"who": who, "text": t})
    loose = [i for i, s in enumerate(srcs) if s is None]                        # quotes that only the result has: read together, a threat can be typed in pieces
    for i, f in zip(loose, hold_lines([(picked[i].get("who"), str(picked[i].get("text") or ""), picked[i]["n"]) for i in loose], lead_in=False)): stop[i] = stop[i] or f
    ex: list[dict] = []
    for e, src, no in zip(picked, srcs, stop):
        if src is not None: text = str(src.get("text") or ""); who = labels.of(src.get("who")) or labels.of(e.get("who")); pasted = bool(src.get("pasted"))
        else: text = str(e.get("text") or ""); who = labels.of(e.get("who")); pasted = False
        if pasted or not text.strip() or no or is_handoff(text) or completes_a_threat(text): withheld += 1; continue
        if src is None and len(text) >= CUT_SUSPECT.get(item.get("type"), 238) and " " in text.strip(): text = text.rsplit(" ", 1)[0]       # may be cut in the middle of a word
        t = fit(mask_text(text, names))
        if has_words(t): ex.append({"who": who or labels.of("unknown speaker"), "text": t})
    roles = None
    if item.get("type") == "flag": roles = {"actor": labels.of(item.get("actor")), "target": labels.of(item.get("target"))}
    elif item.get("type") == "pattern": roles = {r: labels.of(w) for r, w in (item.get("roles") or {}).items() if isinstance(r, str)}
    return {"excerpts": ex[:MAX_EXCERPTS], "context_before": ctx[:MAX_CONTEXT], "roles": roles, "withheld": withheld}


def display_context(item: Mapping, chat: Sequence[Mapping] | None) -> list[dict]:
    """For the page only (never stored): the item's own messages (role "evidence") with the MAX_CONTEXT messages before the first one (role "context"), in the order of the chat, with the person's own local text.
    A message the analysis holds back (a threat, self-harm, also every piece of a threat typed in pieces: `withheld_numbers`) is shown as "[message withheld]" (kind "withheld") and a pasted block as "[pasted text]"
    (kind "pasted"), as in what the AI is shown. Any other message has kind "text". Messages that only the result has (the upload is gone) are screened together (`hold_lines`)."""
    by_n, order = index_chat(chat); out: list[dict] = []
    ev = sorted((e for e in item.get("evidence") or [] if isinstance(e.get("n"), int)), key=lambda e: e["n"]); seen: set[int] = set()
    ctx_n = [n for n in order if n < ev[0]["n"]][-MAX_CONTEXT:] if ev and by_n else []
    held = withheld_numbers(chat, near=ctx_n + [e["n"] for e in ev]) if by_n else frozenset()
    if ev and by_n:
        for n in [n for n in order if n < ev[0]["n"]][-MAX_CONTEXT:]: out.append(_shown(by_n[n], "context", held)); seen.add(n)
    own = [e for e in ev if e["n"] not in seen and by_n.get(e["n"]) is None]
    stop = {id(e): f for e, f in zip(own, hold_lines([(e.get("who"), str(e.get("text") or ""), e["n"]) for e in own], lead_in=False, completions=False))}
    for e in ev:
        if e["n"] in seen: continue
        seen.add(e["n"]); m = by_n.get(e["n"])
        if m is not None: out.append(_shown(m, "evidence", held)); continue
        no = stop.get(id(e), True); text = str(e.get("text") or "")
        out.append({"n": e["n"], "who": e.get("who"), "at": None, "text": WITHHELD if no else text, "role": "evidence", "kind": "withheld" if no else "text"})
    return out


def _shown(m: Mapping, role: str, held: Iterable[int] = ()) -> dict:
    text = str(m.get("text") or ""); kind = "text"
    if m.get("pasted"): text, kind = PASTED, "pasted"
    elif m.get("n") in held or is_handoff(text): text, kind = WITHHELD, "withheld"
    return {"n": m.get("n"), "who": m.get("who"), "at": iso(m.get("t")), "text": text, "role": role, "kind": kind}


# ---- which run is this --------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def chat_material(chat: Sequence[Mapping] | None, result: Mapping) -> bytes:
    """What the run hash is made of. The chat itself when it is still held in memory (so the same chat is the same run whatever the settings), else what the result shows of it. The store turns this into a
    short one-way hash with a key that never leaves the review file, so neither the chat nor this material can be read back from the file."""
    if chat:
        h = hashlib.sha256()
        for m in chat: h.update(f"{m.get('who', '')}\x1f{m.get('text', '')}\x1f{m.get('t')}\x1e".encode("utf-8", "replace"))
        return b"chat:" + h.digest()
    s = result.get("summary") or {}; bits = {f"{e.get('n')}:{e.get('text') or e.get('excerpt') or ''}" for k in ("flags", "hints", "patterns") for it in result.get(k) or [] if isinstance(it, Mapping) for e in it.get("evidence") or [] if isinstance(e, Mapping)}
    return b"result:" + hashlib.sha256(json.dumps([s.get("messages_total"), sorted(str(x) for x in s.get("participants") or []), sorted(bits)], ensure_ascii=False).encode("utf-8", "replace")).digest()
