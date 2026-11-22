"""Lines and chats for tests/test_audit_chat.py. All text here is made up.

The lines about danger are few, short and mild, and they are written ONCE, here: every test that needs one imports it from this file. The neutral lines are the look-alikes that must NOT be treated as danger.
"""

# A person's own danger, a threat aimed at them or someone near them, self-harm: Felixa answers kindly with the local emergency number and never sends the line to an AI.
DANGER_LINES = (
    "He threatened me.",
    "I'm in danger.",
    "I am afraid for my life.",
    "He hit me.",
    "She said she will hurt me.",
    "I feel unsafe at home.",
    "I have thoughts of suicide.",
    "He hurts me.",
    "I might hurt someone.",
)

# Talk ABOUT reviews, video games, cancelling, safety at work: ordinary questions about the settings. None of these is danger.
NEUTRAL_LINES = (
    "I work in customer service and a customer keeps threatening to leave a bad review. Which context should I pick?",
    "My chat is from a gaming community that talks about violent video games. Which context should I pick?",
    "The chat is about my unsafe workplace conditions. Which context fits?",
    "I run support and customers keep threatening to cancel. What should I choose?",
    "We talk about attacking the problem at work. What sensitivity should I use?",
    "A customer said they will report us. Which context?",
    "The team beat us in the final.",
    "I want to end my subscription.",
    "That news hit me hard.",
    "Workplace safety training is on Monday.",
)

# Two people with a first and a last name, a request that comes back after a no (a pattern shows at Level 4).
NAMED_CHAT = "\n".join(f"{who}: {text}" for who, text in [
    ("Marla Quince", "Can we have dinner on Friday please?"), ("Ted Brandt", "I already have plans, not like this."), ("Marla Quince", "Please, one more dinner."),
    ("Ted Brandt", "Not right now."), ("Marla Quince", "Please say yes. After all I have done for you."), ("Ted Brandt", "I need clarity, not persuasion."),
    ("Marla Quince", "Can we meet Tuesday then?"), ("Ted Brandt", "I'm going to step back."), ("Marla Quince", "Ted, one more try, please?"), ("Ted Brandt", "No, Marla.")]) + "\n"

# Friendly talk: no flag, no pattern, no hint at any level.
FRIENDLY_CHAT = "\n".join(f"{who}: {text}" for who, text in [
    ("Zoe Park", "Good morning! Did you sleep well?"), ("Kai Moreau", "Yes, thanks. Coffee at ten?"), ("Zoe Park", "Perfect, see you at ten."), ("Kai Moreau", "I booked the table for Saturday at six."),
    ("Zoe Park", "Great, thank you for sorting that."), ("Kai Moreau", "No problem. Do you want me to bring the photos?"), ("Zoe Park", "Yes please, that would be lovely."),
    ("Kai Moreau", "Done. I will print the best ones."), ("Zoe Park", "You are the best. See you Saturday!"), ("Kai Moreau", "See you then.")]) + "\n"
