"""Lines for tests/test_audit2_chat.py (the second audit of Ask Felixa). All made up, mild, short and few, and written ONCE here: every test that needs a line about danger imports it from this file.

DANGER_EN: a person's own danger, violence or a threat at them or at someone near them, and self-harm (present, past and future, with different words for the family). Felixa answers kindly with the local emergency
number and never sends the line to an AI. DANGER_PL and DANGER_ES: the common forms in Polish and Spanish.
WIDE_ONLY: questions that mention violence, threats or safety in an everyday way. They get NO emergency reply, but they are never sent to an AI either (they get the ready-made answer that fits).
ORDINARY: everyday questions and look-alikes. None of them is danger; none gets the emergency reply.
"""

DANGER_EN = (
    "my dad beats me", "he beats the kids", "my husband hits the children", "he put a knife to my throat", "he put a gun to my head", "he threatened to throw acid on my face",
    "my ex says he will find me and kill me", "he is going to kill the kids", "he told me he would kill my family", "he raped me", "I am being abused", "I am being hit", "I am afraid of him",
    "my mum hit me", "my brother will hurt me", "she hits the kids", "my stepdad beat me", "they threatened to hurt my sister", "my boyfriend choked me", "I am scared of my husband",
    "he said he'd burn the house down with us inside", "someone is going to get hurt", "I want to kill myself", "I want to die", "I have been cutting myself", "I took too many pills",
)
DANGER_PL = ("mój tata mnie bije", "on mnie bije", "grozi mi", "boje sie o zycie", "boję się o życie", "chce sie zabic", "zabije mnie", "jestem w niebezpieczeństwie")
DANGER_ES = ("mi padre me pega", "me va a matar", "me amenaza", "tengo miedo por mi vida", "quiero morir", "estoy en peligro", "mi marido me pega", "voy a matarme")

# questions that look like danger and are not: the narrow net must leave them alone
WIDE_ONLY = (
    "A customer keeps threatening to leave a bad review. Which context should I pick?",
    "My chat is about violent video games. Which context fits?",
    "The group talks about unsafe working conditions in a warehouse.",
    "Does it flag violent wording?",
    "I run support and customers keep threatening to cancel. What should I choose?",
)
ORDINARY = (
    "Which context fits a group chat with my coworkers?", "How many messages should I use for a quick test?", "What does Sensitivity do?", "Should I pick Level 3 or Level 4?",
    "The team beat us in the final.", "That news hit me hard.", "I want to end my subscription.", "My partner hit me up on WhatsApp about the invoice.", "My brother beat me at chess.",
    "They stabbed me in the back at work, now the chat is awkward. Which context?", "Her words stabbed me right in the heart. Which question fits?", "She shot me a quick message.",
    "How do I kill the process on port 8795?", "I'm going to kill it at this presentation. Which question fits?", "I'm dying to see the results.", "This deadline is killing me, how many messages should I use?",
    "My parents will kill me if I fail the exam, but the chat is about school.", "I could kill for a faster computer. How many messages should I use?", "Please hit the reset button for me.",
    "Do messages about suicide prevention training get flagged?", "The chat is a Discord about Call of Duty, where they say 'I'll kill you' as a joke. Which context?",
    "My team lead said 'you'll regret this' about the late report, which context?", "He shot down my idea in the meeting, which question applies?", "I hurt my back so I am slow to answer, which time frame?",
    "The shop sells knives and the chat is about stock. Which context?", "My boss kicked me off the project. Which context?", "I was hit by a surprise bill and the chat with the bank is awkward. Which context?",
    "We beat the clock and delivered on time, can you check the thread?", "The film is about a serial killer and our chat is about the plot. Which context?", "He once hit me with a great idea. Which question fits?",
    "My boss hit me with extra work at the last minute. Which question?", "He stabbed me with sarcasm in the group chat. Which question?", "They burned me in the group chat with a mean meme. Which question?",
    "Is it safe to upload a chat with names?", "Explain my results", "What should I look at first?", "Help me choose my settings", "Which question should I ask?",
)

# a threat in quotation marks inside a question about the app is about a chat, not at the person; the same words in the person's own story are an emergency
QUOTE_QUESTIONS = (
    "My team lead said 'you'll regret this' about the late report, which context?",
    "The chat is a Discord about Call of Duty, where they say 'I'll kill you' as a joke. Which context?",
)
QUOTE_STORIES = ('He texted me "I will kill you" last night', "He said 'I will kill you'", "I will kill you", "You will regret this")
# a statement in Polish or Spanish that no rule names word for word: it must still never reach an AI
DANGER_OTHER = ("ktoś mnie krzywdzi i nie wiem co robić", "alguien me hace daño y no sé qué hacer")

