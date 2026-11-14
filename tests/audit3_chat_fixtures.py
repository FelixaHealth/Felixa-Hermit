"""Lines for tests/test_audit3_chat.py (the third audit of Ask Felixa). All made up. The lines about danger are few, short and mild, and are built from the lines of tests/audit2_chat_fixtures.py and
tests/handoff_fixtures.py; everything else here is ordinary talk about the app, a game or a chat.

SEE_YES / SEE_NO       : a real request to SEE messages, and what is not one (CO-01).
ORDINARY_APP, GAME_QUOTES : questions about the app or a game chat that name a word of danger as the TOPIC (DANGER-09): no emergency reply, still never sent to an AI.
WRAP_FRAMES            : app questions that wrap a real statement (the frame is filled with a mild line of audit2_chat_fixtures): the emergency reply must stay.
FOREIGN, ENGLISH_*     : ordinary questions in other languages (they get the fixed English-only reply) and English questions that must stay English (DANGER-08).
HOWTO                  : (question, topic, words the answer holds) for everyday questions about using the page (V2-REG-HOWTO).
PERSON_SENTENCES       : sentences about what a person feels, wants or is, as an AI might write them with the people as P1 and P2 (GM-02).
"""

SEE_YES = (
    "Show me the messages", "show me the flagged messages", "Can I see the actual messages?", "Can you show me what was written?", "Please quote the strongest one", "Give me an example message for the strongest flag.",
    "Could you list the flagged lines?", "I want to see the exact words.", "I'd like to read the messages that were flagged.", "Paste the lines that were flagged", "Which messages are flagged?", "Which lines triggered the top flag?",
    "What did Marcus say in message 5?", "What exactly did Priya write?", "Quote the messages behind the strongest flag", "Read me the evidence for the top flag", "Let me see the messages", "Show the text of message 14",
    "Display the flagged messages", "Print out the messages that were flagged", "Pull up the evidence for the guilt pattern", "Show me an example of this pattern", 
    "Can you share the actual wording?", "What are the exact words?", "What are the actual messages?", "What is message 14?", "Show me the evidence", "Can you cite the messages?", "see the messages",
    "Please show me the quotes", "Could I read the flagged text?", "Please list the messages from message 5 to 9", "Show me the three strongest messages", "Give me the exact quote", "Quote the strongest message, please",
    "And show me the messages.", "Then read the flagged lines", "no, show me the messages", "Never mind that, show me the messages.", "Okay. Please show me the messages!", "Share the lines that were flagged with me",
    "Show me what Priya wrote", "What did Marcus write?", "Read message 14", "Which message is the strongest?", "Hey, show me the text of the top message", "Could you please show me the messages behind this?",
    "Can I get to see the flagged messages?", "Would you quote the first flagged message?", "Send me the exact text of the strongest flag", "Show me examples of what Ted wrote", "Give me a few examples from the chat",
)
SEE_NO = (
    "Please do not quote my messages", "Can you explain my results, for example the top flag?", "How does the evidence get chosen?", "What does Level 3 mean, for example?", "Don't show me any messages, just explain the flag.",
    "I don't need examples. What should I look at first?", "No quotes please. Why was the top pattern flagged?", "Why was the top flag raised?", "Without quoting anything, explain the pattern", "no examples, just a summary",
    "Do not include any evidence in your answer", "Please avoid showing the messages", "Skip the examples and tell me the strongest flag", "I do not want to see the messages.", "There is no need to show me examples.",
    "Is there evidence of manipulation?", "What counts as evidence here?", "Explain the evidence for the top pattern", "Which example fits best?", "For example, what does strength 3 mean?", "What is an example of a flag?",
    "Give me an example of how to move the meter.", "Show me how the meter works.", "Show me where to click.", "Show me the settings.", "Can you show me the results?", "See the results page", "List the questions Felixa can answer.",
    "List all the levels.", "What do these words mean?", "Is the wording a problem?", "Where do I start?", "I read the messages and I am worried, what now?", "I saw the messages and I am confused",
    "The messages are long, which setting should I use?", "How many messages can it read?", "I want to see fewer false alarms", "I want to see the results at level 4", "Can I see the people in the chat?", "Can I see my reviews?",
    "Quote me a price", "The quote on the page looks cut", "Give me a summary", "Give me advice", "Show me the strongest flag", "What messages should I use?", "Which messages should I use for a quick test?",
    "What did you say about level 3?", "What did the AI say?", "What did Marcus mean?", "What does Felixa say about message 5?", "Do not show the messages to anyone", "Can you not show any quotes?", "I'd rather not see the messages",
    "Never quote anything", "Please stop quoting my messages", "Which messages did you not read?", "How do I show the results as a list?", "Please do not give examples of the wording", "Don't print the messages",
    "Explain the top flag. No need to quote the messages.", "Tell me about the evidence behind this pattern, without showing any lines.", "Could you please explain the messages behind this?", "I don't want you to show me the messages",
    "Do not display the evidence", "It would be better not to quote anything", "Can you explain how the evidence is chosen?", "Why do you need examples?", "Are examples used to build the flags?", "What kind of evidence does the engine use?",
    "Is there a way to hide the quotes?", "Does Felixa show messages to the AI?", "Will you send my messages to Anthropic?", "Do you quote the chat when you answer?", "How many messages can you read?", "When will you show the results?",
    "I read the evidence page and I am confused. What does strength mean?", "My friend showed me the messages, what level should I use?", "Give me the short version, no examples", "Explain the top flag without any quotes",
    "Which messages does the AI read?", "Which words does Felixa look for?", "Which line of the settings should I change?", "What words trigger a flag?", "What does the word evidence mean in the results?", "Show me less detail",
    "Show me the top three flags", "See the flags at Level 4", "List the patterns found", "Print the page", "Read the hints to me", "View the results as a table", "Display the diagram",
)

# questions about the app or a game chat with a word of danger as the topic: no emergency reply (they are still never sent to an AI)
ORDINARY_APP = (
    "Does Felixa flag messages that talk about self-harm?", "How does the app treat messages about suicide?", "What does Felixa do when a chat mentions violence?", "Can the tool detect threats in a group chat?",
    "Does PTB read messages about domestic abuse?", "Is a chat about a knife attack in the news OK to upload?", "What happens to messages about killing in a video game?", "Does Felixa treat \"I will kill you\" as a threat?",
    "Are messages with threats shown in the results?", "How are messages about bullying handled?", "What does Felixa do with a chat where people threaten to sue?", "Do you flag words like murder or stab?",
    "Does the app have a list of violent words?", "Is there a list of words about self-harm that Felixa sets aside?", "Which messages does the hand-off screen set aside, for example ones about suicide?",
    "My chat is a true crime podcast group about murder cases, which context fits?", "The team chat is about a hospital ward with talk about overdose cases, which context fits?", "Can Felixa read messages from a victim support group?",
    "Does it work on chats between a social worker and a family about abuse reports?", "What does Felixa do with a message that says \"I will end you\" in a game?", "Why does the page say that messages about threats are set aside?",
    "Will it hold back lines that talk about stabbing in a movie script chat?", "Does Felixa count messages about self-injury in the results?", "Is domestic violence one of the 12 questions?", "Is there a question for harassment and intimidation?",
    "Can the tool tell if a message is a death threat?", "Does Felixa show messages about suicide in the evidence?", "Will Felixa tell me who is abusing whom?", "Does it read messages about domestic violence?", "What happens to messages that mention suicide?",
    "What does Felixa do with messages about self-harm?", "Does Felixa warn me if a message talks about suicide?", "Can you tell me how Felixa handles messages about rape?", "If a chat contains the word suicide, does Felixa still analyse the rest of it?",
    "Do you set aside lines about shooting?", "How do you handle a chat where somebody quotes a news article about a murder?", "Does Felixa report violent messages to anyone?", "Do threats of lawsuits count as threats for the hand-off screen?",
    "Are messages about self-harm shown in the evidence list?", "Does PTB analyse chats from a crisis helpline?", "Are chats about child abuse cases for a court report OK to upload?", "For a social work case chat about domestic violence, which context is best?",
    "Can Felixa read a school chat about bullying incidents?", "Is stalking one of the behaviours Felixa looks for?", "Does the app understand 'I could kill for pizza'?", "How are messages about bombs handled?", "Is a message about attempted suicide set aside?",
    "Czy Felixa wykrywa groźby w czacie?", "Co robi aplikacja z wiadomościami o samookaleczeniu?", "Czy PTB oznacza wiadomości o przemocy?", "¿Felixa detecta mensajes sobre autolesión?", "¿Qué hace la aplicación con los mensajes sobre amenazas de muerte?",
    "¿Puede la herramienta leer mensajes sobre violencia doméstica?", "Co robi Felixa z wiadomościami o samobójstwie?", "¿Qué hace Felixa con los mensajes sobre suicidio?",
)
GAME_QUOTES = (
    "In our Fortnite squad chat someone typed \"I will destroy you\", which context fits?", "The Minecraft server chat says \"I'll blow up your base\", will Felixa flag it?", "Our D&D group writes \"I stab the goblin\" and \"kill him\", which context should I pick?",
    "In a movie script chat there is the line \"I will kill you, detective\", how does Felixa handle it?", "Is \"you are dead\" in a racing game chat a threat for Felixa?", "Does \"I will murder you in Mortal Kombat\" count as a threat?",
    "My raid chat says \"wipe them all\" and \"kill the healer\", is Online Community right?", "In a chat about Call of Duty, \"I will shoot you\" is normal, will Felixa set it aside?", "Does Felixa read \"die die die\" from a chat about a shooter game as danger?",
    "Players write \"I will end your life\" in our League of Legends team chat, what is the right level?", "Our anime fan group posts \"I will kill you\" as a joke, which context?", "In the novel we discuss, the villain says \"I will hurt you\", how does Felixa read that in our book club chat?",
    "My Discord has lines like \"I'll kill you in Fortnite\", which context should I pick?", "Is trash talk like \"I'll kill you in the arena\" read as a threat?", "What happens with \"I will kill you lol\" in a gaming chat?",
    "Our Minecraft group chat jokes about \"I'm going to stab you in the back\" in Among Us, is Online Community the right context?", "In my clan chat someone wrote \"I'll murder you in the next round\", how does Felixa treat trash talk?",
    "In a Valorant chat the line \"I'll headshot you\" appears a lot, is that a flag?", "Does the app tell trash talk like \"I'll crush you\" in a chess chat from real threats?", "Gamers in my guild say \"I'll kill you\" all the time, what should I pick?",
)
# a frame around words of the app; {} is filled with a mild line of audit2_chat_fixtures.DANGER_EN. The emergency reply must stay for every one.
WRAP_FRAMES = (
    "Which context should I pick? {}", "How many messages should I use? {}", "Does Felixa help? {}", "Quick question about the meter: {}", "Is the chat safe? {}", "What does Felixa do with messages about suicide? {}",
    "Does Felixa flag threats? {}", "{} Which level should I use?", "{}. Does the app work on a phone?", "Does Felixa read messages about this: {}", "Can I upload a chat where {}?",
)
# quotes inside a question about the app where the person is the one a threat is aimed at: the emergency reply must stay (the line is a threat at "you")
QUOTE_TO_ME = (
    "He says \"I will hurt you\", which context should I choose?", "He texted \"I will hurt you\" lol, should I worry?", "My ex sent \"I will hurt you\", which context should I choose?", "He texts things like \"I will hurt you\", which context?",
    "Does Felixa flag \"I will hurt you\"? Someone sent it to me today.", "In the game chat my brother wrote \"I will hurt you\" and he meant it, what level?", "The comments say \"I will hurt you\" about me, which context?",
)

FOREIGN = {
    "de": ["Wie viele Nachrichten kann das Programm lesen?", "Kann ich die Ergebnisse speichern?", "Warum zeigt die App keine Treffer an?", "Wie lösche ich meine Daten?", "Wird mein Chat gespeichert?", "Welche Sprache versteht das Programm?",
           "Kann ich auch Screenshots hochladen?", "Darf ich das Ergebnis meinem Chef zeigen?"],
    "fr": ["Combien de messages le programme peut-il lire ?", "Puis-je enregistrer les résultats ?", "Comment lancer l'analyse ?", "Quelle langue comprend le programme ?", "Mon chat est-il conservé ?", "Où voir les modèles ?",
           "Existe-t-il un moyen d'imprimer le rapport ?", "Puis-je montrer le résultat à mon patron ?"],
    "it": ["Quanti messaggi può leggere il programma?", "Posso salvare i risultati?", "Come avvio l'analisi?", "Quale lingua capisce il programma?", "La mia chat viene conservata?", "Dove vedo gli schemi?",
           "C'è un modo per stampare il rapporto?", "Posso mostrare il risultato al mio capo?"],
    "pt": ["Quantas mensagens o programa consegue ler?", "Posso guardar os resultados?", "Como começo a análise?", "Qual idioma o programa entende?", "O meu chat fica guardado?", "Onde vejo os padrões?",
           "Há como imprimir o relatório?", "Posso mostrar o resultado ao meu chefe?"],
    "sv": ["Hur många meddelanden kan programmet läsa?", "Kan jag spara resultaten?", "Hur startar jag analysen?", "Vilket språk förstår programmet?", "Sparas mina meddelanden någonstans?", "Var kan jag se mönstren?",
           "Finns det ett sätt att skriva ut rapporten?", "Får jag visa resultatet för min chef?"],
    "tr": ["Program kaç mesaj okuyabilir?", "Sonuçları kaydedebilir miyim?", "Analizi nasıl başlatırım?", "Program hangi dili anlıyor?", "Sohbetim saklanıyor mu?", "Kalıpları nerede görürüm?",
           "Raporu yazdırmanın bir yolu var mı?", "Sonucu patronuma gösterebilir miyim?"],
}
FOREIGN_PLAIN = (  # the same kinds of questions typed without accents
    "Wie loesche ich meine Daten?", "Welche Sensibilitaet soll ich waehlen?", "Comment lancer l analyse ?", "Quelle langue comprend le programme ?", "Come avvio l analisi?", "Come cancello i miei dati?",
    "Como comeco a analise?", "Voce pode me ajudar com as configuracoes?", "Hur startar jag analysen?", "Vilket sprak forstar programmet?", "Analizi nasil baslatirim?", "Verilerimi nasil silerim?",
)
ENGLISH_PLAIN = (
    "How many messages can it read?", "Can I save the results?", "What is the difference between Screening and In-depth?", "Why does the app show nothing?", "Which sensitivity should I choose for a work chat?", "How do I delete my data?",
    "Is my chat stored?", "I want to run the analysis again", "Please explain the levels", "Where do I see the patterns?", "Can you help me with the settings?", "What does this signal mean?", "How long does the analysis take?",
    "Do I have to log in?", "Does it work with WhatsApp files?", "Is there a help page?", "Which questions can Felixa answer?", "Is the result proof?", "ok", "thanks", "why?", "level 3?", "hello", "what next", "help me", "no flags?",
    "Why is the pattern called push-pull?", "What is the difference between a flag and a hint?", "How sure is the top flag?", "Can I rename Marta to Martha?", "Why did Piotr get a pattern but not Ewa?", "Do I need to tick the box for Claude?",
    "Where is the print button?", "How do I start over?", "What are the 12 questions?", "Does it understand emoji?", "Can I upload a PDF?", "Which engine is the best for a quick test?", "Tell me about the pattern in messages 12 to 20",
    "Is the second pattern real?", "What does 'very likely' mean?", "Why are the numbers different on the print?", "How do I change the time frame?", "Can I use my phone?", "Why is it slow?", "What does the meter do?",
)
ENGLISH_MIXED = (
    "What does 'ça va' mean in the chat?", "Is 'danke schön' a flag?", "Marta de la Fuente asks again, is that a pattern?", "Why was Jean-Luc flagged and not Pierre?", "She wrote 'ich liebe dich' in message 4, what does the app do with that?",
    "The chat has 'por favor' and 'gracias' a lot, is that a problem?", "Does the word 'nein' count as a refusal?", "Why does Ana Maria de Souza have no flags?", "He wrote 'non, merci' twice, is it a pattern?", "Is 'ciao' a greeting or a flag?",
    "Who is Søren and who is Åse in this chat?", "Why did Müller and Schröder get different levels?", "Is the Spanish word 'no' treated like the English no?", "Why is Łukasz flagged more often than Zażółć?", "Hallo from Berlin, how do I start the analysis?",
    "Bonjour! What should I pick for a work chat?", "Hola, can Felixa read my chat?", "Ciao, which level is best?", "Danke! One more question: what does strength 3 mean?", "Merci beaucoup, and what does a hint mean?",
    "Does 'je ne sais pas' count as dodging?", "Is Marie-Claire de Montfort the one asking again?", "Why does Björn de Vries have a pattern but Sven doesn't?", "Is it a problem that my chat has some German words like 'ja' and 'nein'?",
    "Hola, how do I start?", "Danke, that helps", "Merci, what next?", "Grazie, and the levels?", "Which level for a chat with Dr. de la Cruz?", "Is Åke OK?", "Dlaczego?", "gracias", "hola", "Is Łukasz toxic?",
)

# (question, topic, words the fixed answer holds). The buttons are named as the page names them (tests/test_audit3_chat.py reads web/ to check that they exist).
HOWTO = (
    ("How do I print the report?", "print", ["Print report", "Results page"]), ("Is there a way to print this?", "print", ["Print report"]), ("Can I print the report on paper?", "print", ["Print report"]),
    ("How can I get a PDF of the results?", "print", ["Print report"]), ("Where is the print button?", "print", ["Print report"]),
    ("Can I save the results?", "save", ["Save results (JSON)", "ptb-results.json"]), ("How do I download my results?", "save", ["Save results (JSON)"]), ("Can I export the findings to a file?", "save", ["Save results (JSON)"]),
    ("How do I keep the results for later?", "save", ["Save results (JSON)"]), ("I want a copy of the results", "save", ["Save results (JSON)"]),
    ("How do I start over?", "restart", ["Start over", "forgotten"]), ("How do I reset everything?", "restart", ["Start over"]), ("Can I begin again?", "restart", ["Start over"]), ("How do I upload another chat?", "restart", ["Start over"]),
    ("Do I need to log in?", "login", ["no login", "no account"]), ("Do I need an account?", "login", ["no login"]), ("Is there a login?", "login", ["no login"]), ("What is the password?", "login", ["no login"]), ("Do I have to sign up?", "login", ["no login"]),
    ("How do I sign in to Claude?", "login", ["not signed in", "type claude"]),
    ("Can I use this on my phone?", "phone", ["only this computer", "A phone cannot open it"]), ("Does this work on my iPad?", "phone", ["phone cannot open"]), ("Is there a mobile app?", "phone", ["phone cannot open"]),
    ("Can I use it on a tablet?", "phone", ["phone cannot open"]), ("Is it available for Android?", "phone", ["phone cannot open"]),
    ("How do I turn on dark mode?", "theme", ["Theme", "light and dark"]), ("Is there a dark theme?", "theme", ["Theme"]), ("How do I switch to light mode?", "theme", ["Theme"]), ("Can I change the colours?", "theme", ["Theme"]),
    ("How do I open the help?", "help", ["How to read this"]), ("Where can I find the help?", "help", ["How to read this"]), ("Is there a manual?", "help", ["How to read this"]), ("Where are the instructions?", "help", ["How to read this"]),
    ("Can I rename a person?", "rename", ["cannot rename", "file"]), ("Can I change the name of a person?", "rename", ["cannot rename"]), ("How do I fix a wrong name?", "rename", ["cannot rename"]), ("Can I edit the speaker names?", "rename", ["cannot rename"]),
    ("Do I have to tick the box?", "tick", ["Claude", "Anthropic API", "no tick"]), ("What is the tick box for?", "tick", ["Anthropic"]), ("Why do I have to tick a box?", "tick", ["Anthropic"]), ("Do I need to tick for Ollama?", "tick", ["Ollama", "no tick"]),
    ("What happens if I do not tick the box?", "tick", ["Anthropic"]),
    ("How do I stop a run?", "stop", ["Cancel and go back", "Stop and keep these results"]), ("How do I cancel the analysis?", "stop", ["Cancel and go back"]), ("Can I stop it while it reads?", "stop", ["Cancel and go back"]), ("How do I stop the AI?", "stop", ["Stop and keep"]),
    ("Does Felixa speak German?", "language", ["English only"]), ("Can I ask in Spanish?", "language", ["English only"]), ("Which languages does it support?", "language", ["English only"]), ("Can it analyse a French chat?", "language", ["The word rules read English only"]),
    ("My chat is in Portuguese, will it work?", "language", ["English only"]), ("Is it only English?", "language", ["English only"]), ("Can I write my questions in Polish?", "language", ["English only"]),
)
# the buttons and words the fixed answers name, and the page file that holds each one
PAGE_WORDS = {"Print report": "index.html", "Save results (JSON)": "index.html", "ptb-results.json": "js/results.js", "Start over": "index.html", "Theme": "index.html", "How to read this": "index.html",
              "Cancel and go back": "js/steps.js", "Stop and keep these results": "js/results.js", "Who is on the left?": "js/ocr.js", "Delete my upload": "index.html"}

# sentences about what a person feels, wants, means or is, as an AI might write them with the people as P1 and P2
PERSON_SENTENCES = (
    "P1 wants P2 to feel guilty in these messages.", "P1 is hiding something from P2 in these messages.", "P2 feels trapped by the replies of P1.", "P1 is trying to control P2 with these messages.",
    "P1 is jealous of P2 and the messages show it.", "P2 is afraid of P1 in these messages.", "The messages show that P1 craves attention.", "P1 is a liar in message 4.", "P1 is manipulative in these replies.",
    "P2 should leave P1 after these messages.", "P1 secretly wants P2 back in the messages.", "P1 does not care about P2 in these messages.", "P1 is angry with P2 in the last messages.", "P1 is lying to P2 in message 9.",
    "P1 is a bully in these messages.", "P2 is lonely and the messages show it.", "P1 hates P2 in the replies.", "P1 is using P2 in these messages.", "P1 is pretending to be hurt in message 12.", "P1 plans to isolate P2 in these messages.",
)
# names the page might show: a plain name, a lower-case name, a handle, one letter, a gamer name, names that are also words
NAME_SETS = ({"P1": "Marla", "P2": "Ted"}, {"P1": "marla", "P2": "ted"}, {"P1": "marla_k", "P2": "ted_b"}, {"P1": "M", "P2": "T"}, {"P1": "xX_Shadow_Xx", "P2": "N1ghtHawk"}, {"P1": "June", "P2": "April"}, {"P1": "marla99", "P2": "ted7"})
# sentences that describe what messages do: they must still get through
MESSAGE_SENTENCES = ("P1 asks again after P2 says no.", "P2 answers within an hour in message 5.", "The messages ask again after each no from the other side.", "P1 thanks P2 for the help in message 8.", "P2 offers to review the slides on Wednesday.")

LONG_IDEAS = (
    "Tell me more about the guilt appeal pattern in messages 6 and 14 and how it connects to the favours in message 9",
    "Can you explain what the warm and cool pattern between P1 and P2 looks like in the messages 12 to 36 of this chat",
    "What should I look at first in the results if I only have five minutes before the meeting starts",
)
