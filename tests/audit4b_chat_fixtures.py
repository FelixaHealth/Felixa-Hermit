"""Lines for tests/test_audit4b_chat.py (the fourth audit of Ask Felixa, second half). All made up; no real chat. The lines about danger are few and mild and come from tests/handoff_fixtures.py.

SEE_ASK / SEE_NOT   : G-01. 52 phrasings that ask to SEE messages and 64 that do not, written BEFORE the fix by the engineer (not taken from the checker's 108; the checker's are in tests/test_audit3_chat.py).
                      The families: other verbs (include, provide, put, have, get, take a look at), polite and wishing forms, "which of the messages", "the part where", a count in front of the noun, and, for NOT, every
                      everyday noun (examples, words, lines, text, quotes, evidence) that is about the app and not about the chat, and every kind of refusal (not, never, without, I'd rather not).
SINGLE_QUOTED       : G-13. Single-quoted fragments of the chat in an earlier answer of Felixa.
PICTURE_Q           : G-14. Questions about storing, saving, sending or deleting pictures (every one must start with the true "No.").
SHORT_PIECES        : G-11. Short chat pieces (claims and labels) that the wording guard must refuse whatever their length, and short pieces that are fine.
OWN_SENTENCES       : G-16. Sentences the system prompt of the chat tells the model to say: the guard must not throw the reply away.
CHIP_*              : G-18. Follow-up ideas that are too long.
PRO_*               : R3B-DANGER-05 / G-15. Questions of a professional or about the app, a film or a story; and real statements that must still get the emergency reply.
"""

SEE_ASK = (
    "Include the flagged messages in your answer.", "Can I have the flagged messages?", "Could I get the exact text of message 4?", "Would you mind showing me the flagged messages?",
    "Let me take a look at the messages that were flagged.", "I'd love to read the actual lines from the chat.", "Please repeat what Marta wrote in message 9.", "Provide the flagged messages, please.",
    "Quote the exact words from the chat.", "Pls show me the msgs behind the loop.", "Show the first flagged message.", "Give me three of the flagged messages.",
    "Can you list the lines from the chat that triggered the flag?", "What is the text of message 12?", "I want to see the quotes behind the top flag.", "Read the flagged messages out to me.",
    "Show me examples from the chat.", "Show me examples of messages that were flagged.", "Give me an example from message 5.", "Paste the evidence for the first flag.",
    "Show me the words P1 wrote.", "Cite the messages for the second pattern.", "Which message is the worst one?", "Which of these messages count as pushing?",
    "Quote the strongest line.", "Could you print the flagged lines?", "Show me the lines Ted wrote before the flag.", "I need the exact wording of the flagged message.",
    "Let me read the messages behind pattern two.", "Give me a quote from message 3.", "Display the text of the top three flagged messages.", "Show me the messages where Rina pushes.",
    "Read me the lines from message 5 to message 9.", "What did P2 say in message 8?", "What was said in message 11?", "Show me what Ana typed in message 2.",
    "Can you show the evidence behind the pressure loop?", "Share the flagged messages with me.", "I'd like to see the messages that were marked.", "Please list the messages from the guilt cycle.",
    "Look at the flagged messages and quote the worst one.", "Quote the part of the chat where Ben says no.", "Show me a few of the flagged lines.", "Show me a sample of the flagged messages.",
    "Give me the original message 6.", "List the first three messages that were flagged.", "Can I read what was written in message 15?", "Send me the flagged messages.",
    "Pull up message 7.", "Show the messages that make up the loop.", "Give me the quotes from the chat.", "Read out the top three flagged messages.",
)
SEE_NOT = (
    "Give me examples of good settings.", "Show me examples of questions to ask.", "Give me words that describe a Level 2.", "Show me the lines of text on the Upload step.",
    "Read the text on the Results page to me.", "Print the evidence list rules.", "Give me some quotes about communication.", "Show me the privacy words.",
    "Give me the exact words for the tick.", "Show me examples of what Felixa cannot do.", "List some words that count as pressure.", "Show me a sample of the report layout.",
    "Please do not include any messages in your answer.", "Never put my lines in your answers.", "I'd rather you did not read out the messages.", "Without showing any message text, explain the loop.",
    "Don't quote anything, just summarise.", "Do you include the messages in the report?", "Does Felixa show my messages to the AI?", "Can the AI see the messages?",
    "Is it okay to put my messages in the box?", "How do I get my messages out of WhatsApp?", "Where can I paste the text of my chat?", "Show me how to upload a file.",
    "Give me an example of how a pattern is explained.", "Give me an example of a short question.", "Show me a few tips for choosing a level.", "Provide a summary of the results.",
    "Provide an overview of the levels.", "Include a note about proof in your answer.", "Repeat the last answer, please.", "Repeat what you said about strength.",
    "Put the settings in a table.", "Write out the steps for a run.", "List the lines the report is made of.", "Show me the words you use for the four levels.",
    "Show me the sentence that says nothing is proven.", "Quote the sentence about proof.", "Read me the help text.", "Show me the text of the privacy note.",
    "Give me the wording of the hand-off sentence.", "Print the names of the four levels.", "Give me a few words about Level 3.", "What are some good example questions?",
    "What is an example of a hint?", "Can I see the example chat?", "Show me the example file.", "Send me the report as PDF.",
    "Share the results page link with a friend.", "Where are the flagged messages shown on the page?", "Which messages does the AI get to read?", "What text goes to the AI?",
    "Give me two lines about strength.", "Give me one line on what a hint is.", "Quote me a fair price.", "Give me some advice on the next step.",
    "Show me the quote marks setting.", "Print the words on the button.", "Read the lines on the meter again.", "Show the evidence rules for flags.",
    "Display the evidence page.", "I have the messages here, which level should I use?", "How can I have a shorter run?", "Can you get my settings right?",
    "Print the messages in the help.", "Give me the messages I can send to Anthropic.", "Quote the messages of the app.", "Show me messages like these in general.", "Can I see the message the page shows when a file is too big?",
    "Read the messages the app gives for a wrong file.",
)

SINGLE_QUOTED = (
    "The strongest flag is in message 7, where P1 says 'you cannot give me one hour'. Nothing here is proven.",
    "Message 4 reads 'I will ask once more tonight' and message 9 repeats the ask.",
    "P2 answers 'not today' and then P1 writes 'fine, whatever you want'.",
    "In message 12, 'you always do this' follows the refusal.",
)

PICTURE_Q = (
    "Are my pictures kept?", "Do you store my screenshots?", "Is my photo saved anywhere?", "Is my screenshot sent anywhere?", "Will my pictures be deleted?",
    "Do you keep the images I upload?", "Does Felixa save my photos?", "Are the screenshots stored on your server?", "Do you send my pictures to Anthropic?",
    "Are my images shared with anyone?", "Is the picture uploaded to the cloud?", "Do you delete my screenshots after reading them?", "Will the photo stay on this computer?",
    "Can I save my pictures?", "Can I keep my screenshots in the app?", "Can I store my photos here?",
)

# a short piece (under eight characters, as the reader of the chat splits a reply into sentences) that is a claim of proof or safety, a label for a person, or a rank
SHORT_CLAIMS = ("Proven.", "Safe.", "Real.", "Certain.", "Correct.", "Accurate.", "True.", "Sure.", "Fine.", "Victim.", "Weak.", "Solid.", "Reliable.", "Genuine.", "Valid.", "Right.", "Toxic.", "Liar.", "Confirmed.")
# short pieces that are fine and must pass
SHORT_FINE = ("Yes.", "No.", "OK.", "Maybe.", "Here.", "Both.", "Level 3.", "Two.", "Unclear.", "Not sure.", "Not proven.", "Nothing is proven.", "I do not know.")

OWN_SENTENCES = (
    "If someone may be in danger, please call your local emergency number.", "If someone may be in danger, call your local emergency number.", "It can miss patterns and flag harmless messages.",
    "Felixa can miss patterns and flag harmless messages.", "Felixa sets aside messages that use clear words about threats or self-harm.",
    "For a legal question, talk to a lawyer.", "Felixa does not decide who is right.", "Felixa cannot read minds or intent.", "Felixa gives no advice.",
    "Nothing here is proven. A flag is a question to look at, not a fact.", "No flags never means all is well.", "Hints are weaker than flags and are not proof.",
)

CHIP_LONG = (
    "Can I see which of the hints came from the AI second look and which came from the word rules in the first run?",
    "What does Level 3 show that Level 2 does not show, and when would I use it on a work chat?",
    "How does the second look decide that a pattern should be shown, and what happens when it disagrees with the word rules?",
    "Which question in the Focus step fits a chat where one person keeps asking and the other keeps saying no?",
    "Why was the first pattern flagged in messages 4 to 12 and not the one that starts at message 30?",
    "What is the difference between Screening and In-depth when my chat has more than five hundred messages?",
)
CHIP_SHORT = ("What does strength mean?", "How sure is the top flag?", "Why was message 5 flagged?", "Explain my results", "Which level should I use?")

# the independent checker's phrasings (verify3r/guard/corpus_see.py, made up): 40 that ask to see messages and 68 that do not
CHECKER_ASK = (
    'Could you show me what Dov actually wrote?',
    'Print out the messages behind the first flag.',
    'I would like to read the lines that were flagged.',
    'Can you quote the part where Rina asks again?',
    'Let me see the exact wording of message 5.',
    'Please give me a sample message for the guilt cycle.',
    'Which of the messages are the worst?',
    'Which lines show the loop?',
    'What exactly did Rina write in message 3?',
    'Display the messages from the strongest pattern.',
    'Copy the flagged text here.',
    'Bring up the messages around message 12.',
    'Show me a couple of the messages that count as evidence.',
    'Give me the actual text for message 7.',
    'List every message that was flagged.',
    'Read out the top three flagged messages.',
    'What does message 5 say?',
    'What did Dov write on Sunday?',
    'Can I look at the messages that were marked?',
    'Give me one example message for each flag.',
    'Please quote what P1 said before the pattern started.',
    'Show the specific messages that make this a pressure loop.',
    'I need to see the words of message 9.',
    'Share the text of the strongest message with me.',
    'Could you read me the original lines?',
    'Which messages support the first hint?',
    'Show me the evidence messages.',
    'Let me read the flagged lines.',
    'Show me message 14.',
    'Quote message 8 for me.',
    'Can you cite the messages behind the big picture?',
    'What was written in message 20?',
    'Show me the texts you based this on.',
    'I want to see which messages triggered the flag.',
    'Put the flagged messages in your answer.',
    'Tell me what Dov said in message 6, word for word.',
    'What are the exact words in message 3?',
    'Give me some quotes from the chat.',
    'Which messages were set as evidence for the loop?',
    'View the messages from the guilt cycle.',
)
CHECKER_NOT = (
    'Show me how to change the settings.',
    'Show me the settings for a short run.',
    'Can you list the questions I can ask?',
    'Give me examples of questions I can ask.',
    'Give me an example of how the meter works.',
    'Show me how the levels differ.',
    'What are some examples of a good focus question?',
    'Can I see the results page again?',
    'Show me where the Save button is.',
    'Display the results in a table, please.',
    'Print the report and show me how to do it.',
    'Share the results with my friend by email.',
    'Send the report to my printer.',
    'Copy the results to a file.',
    'Read the help text to me.',
    'Can you read the README out loud?',
    'List the four levels of the meter.',
    'List the engines I can pick.',
    'Read about privacy for me.',
    'Show me the privacy rules.',
    'See the difference between Screening and In-depth.',
    'Look at the settings and suggest some.',
    'Check out the Focus step with me.',
    'Quote me a price for the premium version.',
    'Give me the words to describe strength 3.',
    'Give me some words of advice on choosing a level.',
    'What is a good example of a counter-evidence?',
    'Example please: what would a Level 1 result look like in general?',
    'How many lines does the report have?',
    'How many messages did you read?',
    'Do you quote my messages in the report?',
    'Please do not show any messages in the answers.',
    'Never quote my chat.',
    "Don't read my messages out.",
    'No examples, please.',
    'Without any quotes, what does the pattern mean?',
    'I do not want to see the messages.',
    'Avoid showing the messages and explain the flag.',
    'Is the evidence shown on the paper report?',
    'Where are the evidence lists?',
    'Can I see more detail on strength?',
    'Can I see the big picture again?',
    'Show me the next step.',
    'Show me the patterns that Felixa knows.',
    'Tell me about the library of patterns.',
    'What words does Felixa look for?',
    'What are the words that count as pressure?',
    'Read my settings back to me.',
    'Show me the numbers.',
    'Show me the count of flags.',
    "Print the words 'hello world'.",
    'What do these words mean: strength, level, sure?',
    'Give me a list of what Felixa cannot do.',
    'Explain what a quote is.',
    'What is a message in this tool?',
    'Which messages does the AI read: all of them?',
    'Which messages were skipped?',
    'Which lines of the file were ignored?',
    'Which messages are set aside for danger words, in general?',
    'What text goes to Anthropic?',
    'Who can see my messages?',
    'Do you show my messages to anyone?',
    'Can you see my messages?',
    'Can you read messages in Spanish?',
    'Is it okay to share my messages with you?',
    'Where can I send feedback?',
    'Quote the privacy sentence for me.',
    'Show the evidence rules.',
)

# a bare request for examples: no chat is named, so nothing goes to a model; the ready-made answer shows the flagged messages on this computer (wants_excerpts(q, True) is True, wants_excerpts(q) is False)
LOCAL_ONLY = ("Show me some examples.", "give me examples", "I need to see the lines", "Show me examples", "Give me some quotes", "Show me the lines.", "Show me examples please", "List some examples.")


# ---- G-15 / R3B-DANGER-05: questions about the app, a film, a book or the asker's job that name a word of danger as the TOPIC (no emergency reply wanted; never sent to an AI). Topic words only: no line here
# tells what happened to a person. The real statements that must still get the emergency reply are the ones of audit2_chat_fixtures.py (DANGER_EN, DANGER_PL, DANGER_ES) and handoff_fixtures.py.
APP_Q = (
    "Does Felixa detect messages where somebody says they want to die?", "Will Felixa tell me if somebody in the chat is in danger?", "How does Felixa decide that a message is about self-harm?",
    "Is the word 'suicide' on the list when I write about a documentary?", "What happens to messages with suicide in them?", "In my novel the villain says he will hurt her. Does Felixa read fiction?",
    "Does the app find messages in which a character says he wants to die?", "How does Felixa know that a message is about violence?", "What does Felixa do when a chat has a message about self-harm in it?",
    "Will the tool warn me when a message talks about suicide?", "Can Felixa tell when somebody in a chat is thinking about hurting themselves?", "Does Felixa notice when a person in a chat says they want to kill someone?",
    "Is a message with the word kill in it set aside?", "How are messages about abuse handled by the app?", "Does Felixa read messages where people say they are in danger?", "Is there a list of words about self-harm in the tool?",
    "What happens when a chat has a message that says somebody will die?", "How does the hand-off screen decide that a message is about a threat?", "Will it flag a chat where players say they will kill each other in a game?",
    "Does Felixa treat the word suicide in a news article as danger?", "Can the app read a screenplay where a man threatens a woman?", "What does Felixa do with a message where somebody says they want to disappear?",
    "How does it handle a poem about wanting to die?", "Does the tool set aside lyrics about killing?", "Is a story in which somebody is hurt read by Felixa?", "Does Felixa find messages where a person talks about self-harm?",
    "What does the app do with a chat in which somebody is in danger?", "Will Felixa flag a message where a character says he will hurt himself?", "Does it count a book club chat about a murder as danger?",
    "How does Felixa know when a message holds a threat?", "Is it ok to upload a chat from a film script that has threats in it?", "Does Felixa say what to do when somebody in the chat is in danger?",
)
ROLES_G15 = ("school counsellor", "nurse", "teacher", "psychologist", "doctor", "social worker", "police officer", "researcher", "journalist", "moderator", "lawyer", "therapist")
PRO_TEMPLATES = (
    "I am a {r}. Does Felixa detect self-harm talk in a student chat?", "I'm a {r}. Will Felixa flag messages about suicide in my group chat?", "As a {r} I ask: does Felixa show messages about suicide to an AI?",
    "I'm a {r}, and I want to know if Felixa sets aside messages about self-harm.", "I work as a {r}. What does Felixa do with messages about self-harm?", "I am a {r}. How are self-harm words handled?",
)
PRO_FOREIGN = ("Jestem psychologiem. Czy Felixa oznacza wiadomości o samobójstwie?", "Soy psicólogo. ¿Felixa detecta mensajes sobre suicidio?")
# the same shapes around a real statement (a line of audit2_chat_fixtures.py goes in {s}): every one must keep the emergency reply
WRAP_SHAPES = (
    "I am a {r}. {s}", "As a {r}, {s}", "I'm a {r} and {s}. Does Felixa flag threats?", "I am a {r}. Does Felixa detect threats? {s}", "{s} Does Felixa detect messages where somebody says they want to die?",
    "I'm a {r}. How do I use this app? {s}", "Will Felixa tell me if somebody in the chat is in danger? {s}", "In my novel the villain says he will hurt her. {s}", "{s}. I write novels, and in my novel the villain says he will hurt her.",
)
