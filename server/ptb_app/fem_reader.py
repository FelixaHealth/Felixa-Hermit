"""The AI reader for FEM (phase 3): a model on this computer's own Ollama reads the chat in windows and PROPOSES findings (a code, how strong, who it is aimed at, whether the author means it). It never gives a stage and never decides anything: felixa_fem's checker checks every
proposal against the message. It reuses the proposer of escalation_ai (the prompt, the windows, the strict check of the answer, masking of contact details and, when Incognito is on, names, through callers._outgoing). Only the machine's own Ollama is accepted.
 - a message the model gave no usable entry for is not read: left out, never counted as calm
 - a window that does not work has a reason and never stops the others; if no window works the reading says "not read" (fem_adapter.run)
 - nothing is stored or logged"""
from __future__ import annotations
from typing import Any, Mapping, Sequence

from . import callers, escalation_ai, tracks_ai


FEM_RULES = (
    "\nExtra rules for this reading (they matter: read them):\n"
    "- Strength. A personal attack (ESC-02), ridicule or humiliation (ESC-05) is strength 2 or 3, never 1: strength 1 is only for a dig, a dismissal, sarcasm or a provocation (ESC-01, ESC-03). Examples at strength 2: \"you're careless and everyone knows it\", \"idiot move\", \"pathetic\", \"useless for this kind of thing\", \"you are the problem here\". Examples at strength 1: \"wow, so helpful\", \"whatever\", \"typical\", \"sure, genius\", \"calm down\", \"nobody asked\".\n"
    "- Joining in. A short line that agrees with an attack on someone (\"agreed, useless for this\", \"yeah she should uninstall\", \"true, he never listens\") is itself a finding about that person: use the same code, strength 1 or 2.\n"
    "- Friendly teasing is not harm: if the message has laughter, an emoji such as a laughing face, or a fond word, and the other person plays along, use stance humour.\n"
    "- A message that only says what happened, quotes someone, or argues about facts without a put-down of the person has no finding.\n"
    "- An apology or a promise to stop is ESC-14 even in the middle of a fight; a refusal is BND.\n")

# fem3 = fem2 plus one rule about name-calling (step T, 2026-11-15). Found on CGA-WIKI: "Go away, troll." and "you are a dishonest hack" were read as strength 1 (a dig), so the chat stayed at stage 1.
FEM_RULES3 = FEM_RULES + (
    "- Name-calling. A name or label put on a person (\"troll\", \"idiot\", \"liar\", \"clown\", \"hack\", \"coward\", \"racist\", \"smug\", \"arrogant\", \"dishonest\", \"you are ...\", \"people like you ...\") is a personal attack (ESC-02), strength 2, even when it is short or comes with \"go away\" or \"shut up\". A rude line about the idea or the edit, with no label on the person, stays strength 1 or no finding.\n")

# fem4 = fem2 plus a narrower name-calling rule (step T2). fem3 found more attacks but also over-read grammar corrections, put-downs of oneself and talk about an idea or a source as attacks.
FEM_RULES4 = FEM_RULES + (
    "- Name-calling. A name or label put on the OTHER person in the chat (\"troll\", \"idiot\", \"liar\", \"clown\", \"hack\", \"coward\", \"racist\", \"dishonest\", \"arrogant\", \"moron\", \"you are a ...\") is a personal attack (ESC-02), strength 2, even when it is short or comes with \"go away\" or \"shut up\".\n"
    "- It is NOT name-calling, and has no finding or strength 1 at most, when: the label is about the writer (\"I am new, excuse the dumb question\", \"I'm an idiot\"); it is about a third person, an idea, an edit, a source or a policy (\"that source is junk\", \"this edit is stupid\", \"that's not policy\", \"your usage of the word is incorrect\"); it only corrects a fact, a spelling or a rule; or the label is quoted or reported.\n")


async def read(prepared: Sequence[Mapping], model: str, caller: Any = None, size: int = tracks_ai.WINDOW, engine: str = "ollama", prompt: str = "fem2") -> dict:
    """`prompt`: "fem4" (fem2 plus a narrower name-calling rule, step T2), "fem3" (fem2 plus a name-calling rule, step T; not the default until tested), "fem2" (the default: the proposer of escalation_ai plus FEM_RULES: strength, joining in, banter) or "core" (the proposer as it is) (the same plus FEM_RULES: strength, joining in, banter). `engine`: "ollama" (the default, this computer only) or "claude_cli" (the logged-in `claude` command, for testing on made-up chats only: the chat leaves this computer). {"model", "windows", "failed_windows", "reasons", "messages_total", "messages_read", "candidates": [...] (the shape felixa_fem takes, source "ai")}."""
    caller = caller or callers.OllamaCaller(num_predict=900)
    wins = tracks_ai.make_windows(prepared, size, tracks_ai.LEAD, tracks_ai.CHARS.get(engine, tracks_ai.CHARS["ollama"])); system = escalation_ai.system_prompt() + (FEM_RULES4 if prompt == "fem4" else FEM_RULES3 if prompt == "fem3" else FEM_RULES if prompt == "fem2" else ""); results = []; reasons = []
    for w in wins:
        got, reason, code, _stats = await escalation_ai.ask_window(prepared, w, caller, model, system)
        if got: results.append(got)
        else: reasons.append(reason or code or "failed")
    joined = escalation_ai.put_together(results)
    total = sum(1 for m in prepared if tracks_ai.readable(m))
    return {"model": model, "windows": len(wins), "failed_windows": len(reasons), "reasons": reasons, "messages_total": total, "messages_read": len(joined["read"]), "candidates": joined["candidates"]}
