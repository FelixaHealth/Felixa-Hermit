"""The question sets of the Research Lab. A question is [key, signal name, question, definition]. The turning points are worked out from the ten escalation
signals, found by their keys. Nothing is locked unless the owner locks it."""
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
KEYS = {x[0] for x in BUILTIN}
# The same ten in everyday words, shown to raters above the full definition: (yes if, no if). The definition decides; training never sees these.
PLAIN = {
    "tension": ("Someone sounds hurt, worried, irritated or dismissive, or agrees while sounding resentful.",
                "It is only a normal question, an instruction, a short reply or a spelling mistake. An open insult or threat alone belongs to another question."),
    "incident": ("Someone blames or insults a person, laughs at them, keeps pushing after a no, punishes them for disagreeing, or threatens them.", ""),
    "escalation": ("After an attack, someone hits back, it gets stronger, or another person joins.", "No attack came before."),
    "breakdown": ("The chat stops working: open abuse, someone leaves, or someone makes a final demand.", ""),
    "deesc": ("There is tension, and the message tries to calm it: it hears the concern, apologises, thanks, reassures, jokes kindly, suggests a pause or next step, or respects a request to stop.",
              "It is everyday politeness, or it also attacks someone."),
    "kind": ("It shows a feeling or worry was heard, or it reassures, thanks or apologises.", ""),
    "helpful": ("It works on the problem: a calm question, a solution, a pause or a next step.", ""),
    "incivility": ("It is rude to a person in a small way: sarcasm about them, a put-down, brushing their idea aside or mocking politeness.", "It is an open insult or threat."),
    "withdrawal": ("Someone takes part less and pulls away from the others, now or over earlier messages.", "They are only silent."),
    "scapegoat": ("One person or small group is blamed for a shared problem, and nothing in the chat supports it.", ""),
}


def plain(key: str, definition: str):
    """The everyday words for a question, while its definition is the standard one."""
    hit = next((x for x in BUILTIN if x[0] == key), None)
    return list(PLAIN[key]) if hit and hit[3] == definition and key in PLAIN else None
MAX_QUESTIONS, MAX_NAME, MAX_Q, MAX_DEF = 60, 60, 200, 1500


def marked(questions: list) -> bool:
    """True when the set holds all ten escalation signals, so tension, incident, escalation, breakdown and calming can be worked out."""
    return KEYS <= {x[0] for x in questions}


def question(q, d, name="") -> list:
    """A new question with its signal's name and definition."""
    q, d, name = " ".join(str(q or "").split()), str(d or "").strip(), " ".join(str(name or "").split())
    if not q:
        raise ValueError("Write the question")
    if len(q) > MAX_Q or len(d) > MAX_DEF or len(name) > MAX_NAME:
        raise ValueError("That is too long")
    return ["q" + secrets.token_hex(4), name or q[:MAX_NAME], q, d]
