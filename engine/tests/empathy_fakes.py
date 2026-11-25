"""Pretend models for the Empathy pass: made-up answers in the shape the prompt asks for, no network, no real model. Used by the Empathy tests and by the Tracks tests that tick Empathy."""
import re

ASKED = re.compile(r"Read the messages from \[(\d+)\] to \[(\d+)\]")
LINE = re.compile(r"^\[(\d+)\] (P\d+): (.*)$", re.M)


def empathy_reads_as(rules):
    """A pretend Empathy reader: a message carries a tag when `rules[tag](text)`. One entry for every message to read, as the prompt asks."""
    def answer(user):
        lo, hi = map(int, ASKED.search(user).groups()); out = []
        for n, _who, text in LINE.findall(user):
            if lo <= int(n) <= hi: out.append({"n": int(n), "t": [t for t, f in rules.items() if f(text)]})
        return {"seen": hi, "r": out}
    return answer


def empathy_all(tag="recognition"):
    """A pretend Empathy reader that gives every message to read the same tag."""
    return empathy_reads_as({tag: lambda text: True})
