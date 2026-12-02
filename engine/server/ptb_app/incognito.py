"""Incognito: an option the person ticks so that names and other personal details inside the MESSAGES are replaced before any text goes to an AI engine.

It adds one step at the last moment before a prompt leaves (callers._outgoing). Nothing else in the run changes: the word rules, the analysis, the windows and the results are the same, and the page still shows the
person's own words. What is replaced is found with the masker the review file already uses (review_item.mask_text: names, places, companies, emails, phone numbers, links): the messages are masked on this computer,
the words that changed are collected, and exactly those words are replaced in the outgoing prompt. A speaker's name becomes the speaker's label (P1, P2 ...), any other name becomes [name].
It is a word list and a set of rules, like the masker: it can miss a name, and it can hide a harmless word. The page says so.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Callable, Mapping, Sequence

from . import namepseudo as NP, review_item as RI

MAX_MESSAGES = 20000                       # a very long chat is read up to here; the rest is not scanned
MAX_TOKENS = 4000
_PLACEHOLDER = re.compile(r"^\[(?:name|email|phone|link|address|number|handle)\]$|^P\d+$")
_EDGE = re.compile(r"^[^\w]+|[^\w]+$")


def build(messages: Sequence[Mapping]) -> Callable[[str], str]:
    """A function that takes the text of one prompt and returns it with the names of this chat replaced. Made once per run, from the messages of the chat."""
    people: list[str] = []
    for m in messages:
        who = m.get("who") if isinstance(m, Mapping) else None
        if isinstance(who, str) and who.strip() and who not in people: people.append(who)
        if len(people) >= RI.MAX_NAMES: break
    labels = RI.Labels()
    for p in people: labels.of(p)                                       # P1, P2 ... in the order the speakers first write, as everywhere else
    names = RI.Names(people, labels)
    swap: dict[str, str] = {}
    for i, m in enumerate(messages):
        if i >= MAX_MESSAGES or len(swap) >= MAX_TOKENS: break
        text = m.get("text") if isinstance(m, Mapping) else None
        if not isinstance(text, str) or not text.strip(): continue
        masked = RI.mask_text(text[:4000], names)
        if masked == text[:4000]: continue
        a, b = text[:4000].split(), masked.split()
        for op, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if op != "replace": continue
            new = [w for w in b[j1:j2] if _PLACEHOLDER.match(_EDGE.sub("", w)) or "[" in w]
            if not new: continue
            found = re.search(r"\[\w+\]|P\d+", new[0]) if len(new) == 1 else None
            sub = found.group(0) if found else "[name]"
            for w in a[i1:i2]:
                core = _EDGE.sub("", w)
                if len(core) >= 2 and core[0].isalpha() and core.lower() not in RI._COMMON: swap.setdefault(core, sub if len(a[i1:i2]) == len(new) or len(new) == 1 else "[name]")
    for p in people:                                                    # a speaker's own name (and its parts) inside a message is that speaker's label
        for part in re.findall(r"[^\W\d_]{2,}", p):
            if part.lower() not in RI._NOT_A_NAME and part.lower() not in RI._COMMON: swap.setdefault(part, labels.of(p) or "[name]")
    roster = NP.load_roster()                                           # the owner's roster (HERMIT_NAME_ROSTER): names, nicknames, call signs and roles that the masker cannot know. No roster: nothing changes.
    extra = NP.build([], roster) if roster else None
    if not swap: return (lambda s: extra.replace(s) if isinstance(s, str) else s) if extra else (lambda s: s)
    for k, v in list(swap.items()):                                     # a name shouted in capitals ("ANNA") is the same name. Small letters are NOT matched: a first name can also be an ordinary word of the instructions ("mark", "rose", "bill"),
        if len(k) >= 3 and k.upper() != k: swap.setdefault(k.upper(), v)      # and the swap is made on the whole prompt, so it would change the instructions
    rx = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(k) for k in sorted(swap, key=len, reverse=True)) + r")(?!\w)")
    base = lambda s: rx.sub(lambda m: swap[m.group(0)], s) if isinstance(s, str) else s
    return (lambda s: extra.replace(base(s)) if isinstance(s, str) else s) if extra else base
