"""The question sets of the Research Lab. The built-in Escalation set is protected: the turning points are worked out from its ten questions, so a copy
keeps them only while those ten stay word for word. A question is [key, short name, question, explanation]."""
from __future__ import annotations
import secrets

BUILTIN = [
    ["tension", "Tension", "Does someone sound upset, hurt, worried, annoyed or dismissive?", "The message contains observable signs of interpersonal strain, such as expressed worry about the interaction, hurt, irritation, indirect personal criticism, resentful agreement, dismissiveness or explicit concern about existing tension. The message itself must support the classification, read in the context of earlier messages. Ordinary clarification, operational instructions, task-related concern, brevity, grammatical errors and unfamiliar expressions do not count on their own. An open insult or interpersonal threat alone does not count, because it is assessed under the separate escalation criteria."],
    ["incident", "Incident", "Is a person blamed, put down, threatened, or pushed after saying no?", "Blame aimed at a person, a personal insult, humiliation or ridicule, repeated pressure after a refusal, punishment for disagreeing or refusing, or a threat."],
    ["escalation", "Escalation", "Does an attack get worse, because someone hits back, it gets stronger, or another person joins?", "Counted only after an incident."],
    ["breakdown", "Breakdown", "Does the chat stop working, with open abuse, someone leaving, or a final demand?", "The exchange can no longer work as a conversation."],
    ["deesc", "De-escalation", "Does the message try to calm things down or offer a way forward?", "The message contains an observable response to existing interpersonal tension, such as acknowledging another person’s concern, validating feelings, apologising, expressing appreciation or reassurance, using non-hostile humour, proposing a pause or constructive next step, or explicitly respecting a request to stop. It qualifies only when tension is evident in the current or earlier messages. Routine politeness does not count. A message that also contains a personal attack does not qualify. Classification does not require evidence that tension later decreased."],
    ["kind", "Supportive", "Does it acknowledge feelings, reassure, thank or apologise?", "Acknowledges a concern or feelings, reassures, thanks or apologises."],
    ["helpful", "Constructive", "Does it offer a calm question, a solution, a pause or a next step?", "Deals with the problem."],
    ["incivility", "Incivility", "Is it rude, without an open insult or threat?", "Rude or disrespectful towards a person, at a low level: sarcasm at someone’s expense, a belittling remark, brushing a contribution aside or mocking politeness."],
    ["withdrawal", "Withdrawal", "Does someone want less contact with the others?", "A visible drop in a person’s contact with others, in this message or the earlier ones. Silence alone does not count."],
    ["scapegoat", "Scapegoating", "Is one person or group unfairly blamed for a problem?", "Blames one person or small group for a shared problem, without support in the conversation."],
]
ORIGINAL = {k: (q, d) for k, _, q, d in BUILTIN}
MAX_QUESTIONS, MAX_Q, MAX_DEF = 30, 200, 600


def marked(questions: list) -> bool:
    """True when the set still holds all ten built-in questions unchanged, so tension, incident, escalation, breakdown and calming can be worked out."""
    have = {x[0]: (x[2], x[3]) for x in questions}
    return all(have.get(k) == v for k, v in ORIGINAL.items())


def question(q, d) -> list:
    """A new question. A changed wording is a new question, with a key of its own."""
    q, d = " ".join(str(q or "").split()), str(d or "").strip()
    if not q:
        raise ValueError("Write the question")
    if len(q) > MAX_Q or len(d) > MAX_DEF:
        raise ValueError("That is too long")
    return ["q" + secrets.token_hex(4), q, q, d]
