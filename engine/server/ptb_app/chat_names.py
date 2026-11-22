"""Ask Felixa: the people's names do not go to a model. In the prompt each person is P1, P2 and so on, and in the answer the labels become the names again, as the second look (hints.py) does.

`label_map(names)` gives (names to labels, labels to the names the page shows). `relabel(obj, to_label)` replaces every whole-word name (and a first or last name that only one person has) in every text of a
structure, in one pass, so a name never becomes another label by accident. `restore(text, back)` puts the names back; a label that does not exist (the model made up "P7") makes the text unusable (None).
Words that are not names ("You", "Me", "Unknown", "It", "A") are left alone. `label_map(names, short=True)` (Ask Felixa) labels EVERY other speaker, also a name of one or two letters ("Jo", "Al", "M"): such a name is
found only as a whole word, exactly as it is written (capital letters count), and never inside another word, a hyphenated word or a contraction ("Al-Qaeda", "Jo'burg", "I'm" stay). Without `short` (the default) a name
under three letters is left alone, as before (main.py asks for that for the typed Focus question). The people past the first MAX_NAMES who wrote most become "someone" (`others`).
`relabel(obj, to, loose=True)` is for what a person TYPED (the question, the earlier turns, the short quotes of the chat): a name of three letters or more is then found in any case ("anna", "ANNA"), without its accents
("Zoe" for "Zoë"), with a little s after it ("annas", "Anna's") and with an underscore after or before it ("anna_k"), as a whole word and nothing else ("Annabelle", "Mark" in "market" stay). A name of one or two
letters stays exact. A nickname or another spelling ("Ania" for "Anna") is not found: that is the limit. Nothing here keeps anything."""
from __future__ import annotations
import re, unicodedata
from collections import Counter
from typing import Any, Mapping, Sequence

MAX_NAMES = 30
_NOT_NAMES = frozenset({"you", "me", "him", "her", "them", "unknown", "system", "admin", "bot", "user", "group", "everyone", "someone", "nobody", "felixa", "yes", "none", "the", "and", "not", "all"})
_SHORT_WORDS = frozenset("a i am an as at be by do go he hi if in is it me my no of oh ok on or so to up us we yo ex vs".split())          # ordinary English words of one or two letters: a speaker with such a "name" is not a name
_LABEL = re.compile(r"\bP\d+\b")


def _usable(name: str, short: bool = False) -> bool:
    """Can this be found in a text and replaced? With `short` a name of one or two letters can (unless it is an ordinary word such as "A" or "It"), and a long number can (a phone number as a name)."""
    low = name.lower()
    if low in _NOT_NAMES: return False
    if short and not re.search(r"\w", name): return False                                   # a "name" made of marks only (".", "--") would replace every such mark of every text
    if name.isdigit(): return short and len(name) >= 6
    if len(name) >= 3: return True
    return short and bool(name) and low not in _SHORT_WORDS


def _tokens(name: str, min_len: int = 3) -> list[str]:
    bare = re.sub(r"\[[^\]]*\]", " ", name)                                        # a tag in square brackets ("[Work] Ben") is not a part of the person's name: "Work" must not become a person
    return [t for t in re.findall(r"[^\W\d_][\w'-]*", bare) if len(t) >= min_len]


def speakers(upload: Mapping | None, result: Mapping | None) -> list[str]:
    """The people of the chat, the one who wrote most first (at most MAX_NAMES; the ones who wrote most are the ones the results are about), else as the result lists them."""
    count = Counter(m["who"].strip() for m in (upload or {}).get("messages") or [] if isinstance(m.get("who"), str) and m["who"].strip())
    out: list[str] = [n for n, _k in count.most_common(MAX_NAMES)]
    if not out:
        for w in (((result or {}).get("summary") or {}).get("participants") or []):
            if isinstance(w, str) and w.strip() and w.strip() not in out: out.append(w.strip())
    return out[:MAX_NAMES]


def _bare(name: str) -> str:
    """The name without a tag in square brackets ("[Work] Ben" is Ben) and with single spaces."""
    return " ".join(re.sub(r"\[[^\]]*\]", " ", name).split()) or name


def _shown(names: Sequence[str]) -> dict[str, str]:
    """The name the page shows for each person: the first word when only one person has it, else the whole name (as big_picture.first_names does), and a tag in square brackets ("[Work] Ben") is left out: it
    is not a part of the name, and a sentence with square brackets is never shown (the wording guard). When two people would be shown by the same name, each keeps the whole name."""
    bare = {n: _bare(n) for n in names}; out = {}
    for n in names:
        w = bare[n].split(); first = w[0] if w else bare[n]
        out[n] = first if len(w) > 1 and sum(1 for q in names if bare[q].split()[:1] == [first]) == 1 else bare[n]
    same = Counter(out.values())
    return {n: (v if same[v] == 1 else n) for n, v in out.items()}


def others(upload: Mapping | None, limit: int = 300) -> list[str]:
    """The people past the MAX_NAMES who wrote most (at most `limit`, the ones who wrote most first): they are shown as "someone", so no name reaches a model."""
    count = Counter(m["who"].strip() for m in (upload or {}).get("messages") or [] if isinstance(m.get("who"), str) and m["who"].strip())
    return [n for n, _k in count.most_common(MAX_NAMES + limit)][MAX_NAMES:]


def label_map(names: Sequence[str], short: bool = False, rest: Sequence[str] = ()) -> tuple[dict[str, str], dict[str, str]]:
    """(name or part of a name -> "P1", "P1" -> the name the page shows). Empty maps when there are no names. With `short` every speaker is found, also a name of one or two letters (see the module text); `rest` (the
    people past the first MAX_NAMES) are replaced by "someone" and have no way back."""
    uniq = list(dict.fromkeys(n.strip() for n in names if isinstance(n, str) and n.strip()))[:MAX_NAMES]
    shown = _shown(uniq); min_len = 2 if short else 3; count = Counter(t for n in uniq for t in set(_tokens(n, min_len)))
    to: dict[str, str] = {}; back: dict[str, str] = {}
    for i, n in enumerate(uniq, 1):
        lab = f"P{i}"; back[lab] = shown.get(n, n)
        if _usable(n, short): to[n] = lab
    for i, n in enumerate(uniq, 1):                                                  # a part of a name that only this person has ("Marla" for "Marla Quince")
        for t in _tokens(n, min_len):
            if count[t] == 1 and _usable(t, short) and t not in to: to[t] = f"P{i}"
    firsts = Counter(n.split()[0] for n in uniq if len(n.split()) > 1)
    for i, n in enumerate(uniq, 1):                                                  # the first word with its tag ("[Work]" for "[Work] Ben"): the big picture of the results calls the person that, so the prompt must not hold it
        w = n.split()
        if len(w) > 1 and w[0].startswith("[") and firsts[w[0]] == 1 and w[0] not in to and _usable(w[0].strip("[]"), short): to[w[0]] = f"P{i}"
    for n in dict.fromkeys(x.strip() for x in rest if isinstance(x, str) and x.strip()):
        if _usable(n, short) and n not in to: to[n] = "someone"
    return to, back


def _pattern(to: Mapping[str, str]) -> re.Pattern | None:
    """One pattern for every name, the longest first, whole words only. A name of one or two letters is found only on its own: not inside a word, a hyphenated word ("Al-Qaeda") or a contraction ("Jo'burg"); "Jo's" is Jo's."""
    if not to: return None
    names = sorted(to, key=len, reverse=True); longs = [n for n in names if len(n) >= 3]; shorts = [n for n in names if len(n) < 3]
    parts = []
    if longs: parts.append(r"(?<!\w)(?:" + "|".join(re.escape(n) for n in longs) + r")(?!\w)")
    if shorts: parts.append(r"(?<!\w)(?<!\w[-'\u2019])(?:" + "|".join(re.escape(n) for n in shorts) + r")(?!\w)(?!-\w)(?!['\u2019](?!s\b)\w)")
    return re.compile("|".join(parts))


_STROKED = str.maketrans("\u0142\u0141\u00f8\u00d8\u0111\u0110", "lLoOdD")          # l with a stroke, o with a stroke, d with a stroke have no accent to strip: they are read as the plain letter


def _plain(text: str) -> str:
    """The text letter for letter without accents (e with an accent is e), so it is exactly as long as before: a place in it is a place in the text."""
    out = []
    for c in text:
        d = unicodedata.normalize("NFD", c)
        out.append(d[0] if len(d) > 1 and unicodedata.combining(d[1]) else c)
    return "".join(out).translate(_STROKED)


def _key(name: str) -> str:
    return " ".join(_plain(name).lower().split())


def _loose(to: Mapping[str, str]) -> tuple[re.Pattern | None, dict[str, str]]:
    """(pattern, folded name -> label) for the names of three letters or more: in any case, without accents, a little s after the name, an underscore beside it, whole words only (see the module text)."""
    keys: dict[str, str] = {}
    for n, lab in to.items():
        k = _key(n)
        if len(n) >= 3 and len(k) >= 3: keys.setdefault(k, lab)
    if not keys: return None, keys
    alt = "|".join(re.escape(k).replace("\\ ", "\\s+") for k in sorted(keys, key=len, reverse=True))
    return re.compile(r"(?<![^\W_])(?:" + alt + r")(?:(?=s(?![^\W_]))|(?![^\W_]))", re.I), keys


def _loose_sub(text: str, rx: re.Pattern, keys: Mapping[str, str]) -> str:
    plain = _plain(text); out = []; last = 0
    for m in rx.finditer(plain):
        lab = keys.get(" ".join(m.group(0).lower().split()))
        if lab is None: continue                                                                    # (a letter that only looks like the name when the case is folded: left as it is)
        out.append(text[last:m.start()]); out.append(lab); last = m.end()
    if not out: return text
    out.append(text[last:]); return "".join(out)


def relabel(obj: Any, to: Mapping[str, str], loose: bool = False) -> Any:
    """A copy of `obj` (texts, lists and dicts) with every name replaced by its label. Keys are kept. With `loose` (for what a person typed) a name of three letters or more is also found in any case, without its
    accents, with a little s after it and beside an underscore (see the module text)."""
    rx = _pattern(to)
    if rx is None: return obj
    lrx, lkeys = _loose(to) if loose else (None, {})

    def walk(o: Any) -> Any:
        if isinstance(o, str):
            t = rx.sub(lambda m: to[m.group(0)], o)
            return _loose_sub(t, lrx, lkeys) if lrx is not None else t
        if isinstance(o, list): return [walk(x) for x in o]
        if isinstance(o, tuple): return tuple(walk(x) for x in o)
        if isinstance(o, dict): return {k: walk(v) for k, v in o.items()}
        return o
    return walk(obj)


def restore(text: str, back: Mapping[str, str] | None) -> str | None:
    """The text with the labels turned into names. None when it holds a label that does not exist, or a label while there is no way back (the page must never show "P1")."""
    if not _LABEL.search(text): return text
    if not back: return None
    bad = [False]

    def sub(m: re.Match) -> str:
        n = back.get(m.group(0))
        if n is None: bad[0] = True; return m.group(0)
        return n
    out = _LABEL.sub(sub, text)
    return None if bad[0] else out
