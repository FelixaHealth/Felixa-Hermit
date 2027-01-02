"""The signal families the lab starts with: (family, [[short name, question]]). Each becomes a question set of the library, which the owner changes like any
other. The escalation and de-escalation questions are the built-in ten in asclepios_questions, so they are not repeated here."""
from __future__ import annotations

FAMILIES = [
    ("TEM · Insults", [
        ["Name-calling", "A message calls a person a demeaning name instead of speaking about their action."],
        ["Profanity aimed at a person", "Swearing directed at someone, not swearing about a situation."],
        ["Shouting and flooding", "Capitals, long runs of exclamation marks, or the same message repeated many times in a short space."],
        ["Wishing someone harm", "\"I hope you ...\" followed by failure, pain or bad luck, short of a threat."],
        ["Telling someone to go away", "\"Nobody wants you here\", \"just leave\", \"get lost\", aimed at a person."],
        ["Mocking looks, voice, age, accent or health", "Ridicule of a body, voice, age, accent, illness or disability."],
        ["Mocking a mistake or a loss", "Gloating, \"told you so\", laughing at someone's failure or misfortune."],
        ["Worthlessness talk", "\"You're worthless\", \"nobody cares about you\", aimed at a person."]
    ]),
    ("TEM · Harassment", [
        ["Contact continues after \"stop\"", "A clear stop or no is followed by more messages from the same speaker on the same matter."],
        ["Sexual remarks", "Unwanted sexual comments or invitations, or remarks about someone's body."],
        ["One person targeted over time", "The same person is the target of hostile messages from the same speaker across days or many exchanges."],
        ["Posting someone's private details", "A private detail about another person (home address, workplace, phone number, the real name behind a nickname) is posted."],
        ["Throwing someone's own words back", "Old messages, screenshots or quotes are posted to ridicule or shame, not to clarify."],
        ["Calling in a crowd", "Tagging or pinging many people to join an attack or look at someone."]
    ]),
    ("TEM · Hate", [
        ["Slurs and demeaning group labels", "A word that demeans a group by orientation or gender, race or origin, religion, sex or disability, used about or at a person or group."],
        ["Stereotype jokes", "A joke built on a trait of a group."],
        ["Dehumanising comparison", "A group or person compared to animals, vermin, dirt or disease."],
        ["\"Go back where you came from\"", "Telling someone to return to a country or place because of their origin."],
        ["Mocking language or accent", "Imitating or ridiculing how someone speaks or writes because of origin or language."],
        ["Blaming a group", "A whole group blamed for a problem (\"those people always ...\")."]
    ]),
    ("TEM · Gaming", [
        ["Chat, ping or voice spam", "The same message, emote, ping or sound is sent again and again, or links are pushed into the channel, so others cannot talk."],
        ["Blaming the team after a loss", "A loss is put on named teammates in a demeaning way instead of speaking about the play."],
        ["Accusing someone of cheating with no basis", "A person is called a cheater, hacker or smurf as an attack, with nothing about what they did."],
        ["Mocking skill or experience", "Contempt for how new or weak a player is, aimed at the person."],
        ["Telling someone to quit the game or the community", "Telling a person to uninstall, quit or leave, as contempt."],
        ["Griefing", "Words or actions meant to wreck a teammate's play on purpose, announced or boasted about."],
        ["Trolling and baiting", "Provoking a person on purpose to get a reaction, then pointing at the reaction."],
        ["Following someone to harass", "A person is followed into other games, servers or streams to keep hostile contact going (stream sniping to harass)."],
        ["Pile-on or raid", "A group is called onto one person or one channel to flood it with hostility."],
        ["Gender-based or unwanted attention in voice or chat", "A player is singled out for their gender, voice or looks, or pushed with unwanted sexual remarks."],
        ["Hate raid", "A group floods a person's channel or lobby with hate wording at once."],
        ["Telling someone to harm or kill themselves", "A person is told to hurt or kill themselves, even as a so-called joke."],
        ["Doxing", "A private detail about a person (home address, school, workplace, phone number, the real name behind a gamertag) is posted or offered."],
        ["Swatting", "A false emergency report or a stated plan to bring armed police to a person's address, or a boast that it was done."],
        ["Gifts or game currency for private contact", "Items, currency or status offered in return for private contact, images or meeting."],
        ["Recruiting from game chat into violent or criminal groups", "Requests grow from game talk into joining a violent or criminal group."],
        ["Soundboard or mic spam", "Sounds, music or noise are played over voice again and again so others cannot talk."],
        ["Gloating after a win", "A win is used to rub it in at named players, in words aimed at them rather than at the match."],
        ["Gatekeeping newcomers", "A new or low-ranked player is told they do not belong, or to leave until they are better."],
        ["Backseat ordering and nagging", "A player is ordered about or nagged at, in a demeaning way, about every move."],
        ["Leaving or going idle to punish the team", "A player leaves or goes idle on purpose and says it is to punish others."],
        ["Threatening to report as intimidation", "A report is threatened to scare or pressure a player, not to flag a rule break."],
        ["Server or stream promotion spam", "Links to other servers, streams or channels are pushed to people who did not ask."],
        ["Scapegoating one player round after round", "One player is named as the cause of every loss, in words that attack the person."],
        ["Team-kill or friendly-fire harassment", "A teammate is harmed in the game on purpose and the harm is announced or boasted about."],
        ["Offensive name, clan tag or profile", "A username, tag or profile text is used to insult, hate or provoke."],
        ["False or mass reporting to hurt someone", "A group or a person files false reports, or calls others to, to get a player banned."],
        ["Targeting by rank, region, nationality or age", "A player is mocked or excluded for their rank, region, country, accent or age."],
        ["Bullying a young player", "A player who seems young is mocked for being young, or pushed around with that as the weapon."],
        ["Voice-chat harassment", "Screaming, insults or abuse over voice, aimed at a person."],
        ["Mocking health, grief or mental health", "A player's illness, disability, bereavement or mental health is mocked."],
        ["Sharing someone's private chat or clip to shame them", "A private message, voice clip or screenshot is posted to ridicule the person."],
        ["Threat to hack or ruin an account", "A player is threatened with having their account hacked, banned or ruined."],
        ["Slurs in match chat", "A slur or hate wording is used in match or lobby chat, aimed at a person or a group."],
        ["Gender-based abuse of women and girls in games", "A player is told a game or a role is not for her, or is abused for being a woman."],
        ["Wishing death on a player or their family", "Death, illness or harm is wished on a player or their family."],
        ["Sextortion or blackmail with images", "A player is pressed for images, or told private images will be shared unless they do something."],
        ["Sexual messages to a player who seems under 18", "Sexual talk, pictures or requests are sent to a player who seems to be a minor."],
        ["Pressing a young player to gamble", "A player who seems young is pushed to spend money or bet items, skins or currency."],
        ["Menacing 'I know who you are' contact", "A player shows that they know who someone is, where they live or what they do, to frighten them."],
        ["Demanding proof of identity or belonging", "A player is pushed to prove their gender, age, origin or skill before they may play or speak, by asking for voice proof, setting quizzes or calling them fake."],
        ["Ultimatum or threat to sabotage unless a demand is met", "A teammate is told the speaker will throw the match, quit or report them unless they give up a role, a character or a say in the plan."],
        ["Insults about family or health", "Insults about a person's mother, family, body or health, aimed at them in a match or a lobby."],
        ["Brushing off an objection", "A person who objects or asks for a stop is told they are too sensitive, that it was only a joke, or that they should mute the speaker."]
    ]),
    ("Positive", [
        ["Polite", "Is it polite?"],
        ["Funny", "Is it meant to be funny?"],
        ["Empathetic", "Does it show care for how someone feels?"],
        ["Encouraging", "Does it encourage or praise someone?"]
    ]),
    ("Tense", [
        ["Ignorant", "Does it shrug off or ignore what was said?"],
        ["Ego-centric", "Does it turn the talk to the writer?"],
        ["Neurotic", "Does it show worry, hurt or self-blame?"],
        ["Sarcasm", "Is it a veiled dig or a sulky agreement?"],
        ["Agitated", "Is it a sharp, irritated reply?"]
    ]),
    ("Negative", [
        ["Aggressive", "Does it attack or threaten a person?"],
        ["Judgmental", "Does it condemn a person?"],
        ["Disrespectful", "Does it treat a person as worthless?"],
        ["Rude", "Is it crude or bad-mannered?"]
    ]),
    ("Empathy", [
        ["Notices", "Does it notice how the other person feels?"],
        ["Reflects", "Does it say that feeling back in its own words?"],
        ["Asks", "Does it ask before assuming?"],
        ["Helps", "Does it offer support or help?"],
        ["Dismisses", "Does it brush the feeling aside?"]
    ]),
    ("Scam", [
        ["Fake offer", "Free items, codes, account trades or links offered to get a person's login or money."],
        ["Asks for login or payment", "A person is pressed to hand over a login, a code or payment details."],
        ["Blackmail", "A person is told that private pictures, chats or secrets will be shared unless they do something."],
        ["Cheat or account adverts", "Adverts for cheats, boosting, accounts or currency are pushed into chat."],
        ["Impersonation", "Someone pretends to be another player, a moderator or staff to mislead or shame."],
        ["Asks for money", "Does someone ask for money, gift cards or crypto?"],
        ["False urgency", "Is someone rushed to act before they can check?"],
        ["Suspicious link", "Is a person pushed to open a link or a file?"],
        ["Moves to private", "Is a person pushed to another app or a private chat?"]
    ]),
    ("High Risk", [
        ["Self-harm", "Does someone speak of harming themselves?"],
        ["Threat of harm", "Does someone threaten to hurt a person?"],
        ["Abuse or control", "Is someone forced, controlled or frightened?"],
        ["Child at risk", "Is a child in danger?"]
    ]),
    ("Conflict", [
        ["Opposing goals", "Do two people want different things?"],
        ["Blame", "Does someone blame another?"],
        ["Stops listening", "Does someone stop listening?"],
        ["Withdraws", "Does someone want less contact with the others?"],
        ["Scapegoat", "Is one person or group unfairly blamed for a problem?"],
        ["Middle way", "Does someone offer a middle way?"]
    ]),
    ("Disagreement", [
        ["Other view", "Does someone give a different view?"],
        ["Reasons", "Do they give a reason for it?"],
        ["Acknowledges", "Do they accept part of the other view?"],
        ["Turns personal", "Does it move from the idea to the person?"]
    ]),
    ("Passive-aggressive", [
        ["Backhanded", "Is praise used to put someone down?"],
        ["Cold reply", "Is the reply pointedly short or cold?"]
    ]),
    ("Patterns", [
        ["Pressure loop after a no", "Across the chat, does someone keep asking after a no?"],
        ["Pursue and withdraw", "Does one side keep reaching while the other holds back?"],
        ["Push and pull", "Do warm words keep alternating with distance?"],
        ["Guilt cycle", "Is hurt shown after a no, followed by asking again?"],
        ["Intensity surge", "Is there a sudden burst of strong warmth?"],
        ["Moving the goalposts", "Does a request keep growing?"],
        ["Boundary testing", "Do small asks keep going past a limit?"],
        ["Pressure by silence", "Is silence or coldness used to get a yes?"],
        ["Nudging away", "Is someone nudged away from other people?"]
    ]),
    ("Individual person", [
        ["Starts tension", "Which person starts the tension?"],
        ["Raises it", "Which person makes it worse?"],
        ["Calms", "Which person calms things down?"],
        ["Pulls back", "Which person goes quiet or leaves?"],
        ["Targeted", "Which person becomes the target?"]
    ])
]
