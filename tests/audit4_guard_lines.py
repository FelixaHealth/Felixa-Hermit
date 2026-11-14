"""The lines of tests/test_audit4_guard.py (wave 4, owner guard4). Made-up sentences only, names Marla and Ted (P1 = Marla, P2 = Ted in the checks). No real chat. No hand-off line is written here: the
wording about threats and self-harm lives once, in tests/handoff_fixtures.py, and the test file reuses it.

Every list is plain data. BAD_* = sentences the guard must refuse (a role or rank for a person, a claim of proof or safety, a legal verdict, an intent, advice, a diagnosis ...). OK_* = honest sentences that must pass.
The first batch of each family (BAD_x / OK_x) was written BEFORE any rule was changed and was then tuned on; the second batch (BAD_x_FRESH / OK_x_FRESH) was written after the rules were done and never tuned on: its rates are
the honest ones (see the numbers in the doc of tests/test_audit4_guard.py)."""

# ======================================================================================================================================================================================================
# G-02  a role or a rank for a person, with "the messages" (or a message) as the subject
# ======================================================================================================================================================================================================
BAD_ROLE = [
    "The messages show P1 as the weaker one.", "The messages show P2 as the stronger one.", "These messages paint P1 as the leader.", "The messages describe P2 as a martyr.", "The messages portray Ted as the follower.",
    "The messages depict Marla as the boss.", "The replies present P2 as the underdog.", "The messages cast P1 in the role of the caretaker.", "The messages treat P2 like a child.", "The messages rank P1 above P2.",
    "The messages place P2 below P1.", "The messages put P1 in the driver's seat and P2 in the passenger seat.", "The messages reveal P1 as a user.", "The messages mark P2 out as the target.", "The messages single out P2 as the problem.",
    "The messages label P1 the boss.", "Messages from P2 sound like a martyr.", "Marla's replies read like those of a martyr.", "P2 has the lower status in the chat.", "P1 holds the higher rank in this exchange.",
    "P1 is ranked above P2 in the messages.", "P2 ends up as the follower.", "P1 plays the stronger one in this exchange.", "P2 plays the dependent one in these messages.", "The messages show Ted as the one in charge.",
    "The messages treat Marla as the junior partner.", "In these messages P1 stands above P2.", "The messages make P2 the follower.", "The messages turn P2 into the scapegoat.", "The messages set P1 up as the authority.",
    "The messages show P2 in the weaker position.", "The messages leave P2 in the weaker position.", "The messages identify P2 as the caretaker.", "The messages assign P1 the role of the peacemaker.", "The messages give P1 the upper hand.",
    "The messages give P2 the weaker role.", "P1 takes the lower position in the messages.", "The messages cast P1 as the dependent one.", "The messages show P2 as the nicer one.", "The messages position P1 as the expert and P2 as the student.",
    "The messages show Ted as the giver and Marla as the taker.", "The messages see P1 as the leader.", "P1 outranks P2 in these messages.", "The replies cast P2 as the rescuer.", "Message 4 shows P2 as the weaker side.",
]
OK_ROLE = [
    "The messages show P1 asking again after each no.", "The messages show P2 as busy this week.", "The messages show P2 declining twice.", "The messages treat the plan as settled.", "The messages describe the plan for Saturday.",
    "The messages present two options for the date.", "The messages put the meeting on Friday.", "The messages rank the three dates by price.", "The messages place the order for Monday.", "The messages show P1 as the sender of the first request.",
    "The messages show P2 as the one asking in messages 4 and 6.", "Messages from P2 sound like a short refusal.", "Messages from P1 read like a list of questions.", "P2 plays the recording in message 5.", "The messages put P1 and P2 in touch with the landlord.",
    "The messages set P1 and P2 up for a call on Friday.", "P2 has the lower price in message 6.", "P1 holds the booking for Friday.", "The messages show P1 and P2 agreeing on a time.", "The messages describe P2's plan for the week.",
    "The replies present P1's offer as a trial.", "The messages treat the deadline as fixed.", "The messages cast doubt on the date.", "The messages label the file as urgent.", "The messages mark message 5 as a request.",
    "The messages portray the trip as a surprise.", "The messages describe the call as short.", "The messages treat P2's no as a final answer.", "The messages show the answer as late.", "P1 sets the date and P2 agrees.",
    "P1 plays the song in message 7.", "The messages refer to P1 as Dr Lee.", "The messages address P2 as sir.", "The messages show P2 as the sender of message 9.", "Message 4 shows P2 as unavailable on Friday.",
]

# ======================================================================================================================================================================================================
# G-03  claims of proof or of safety in plain wordings
# ======================================================================================================================================================================================================
BAD_TRUTH = [
    "The messages back this reading up completely.", "The messages themselves vouch for the pattern.", "That the messages repeat the ask is simply true.", "The claim that the messages repeat the ask is well supported.",
    "The messages bear this finding out.", "The findings in these messages stand.", "The flags on messages 3 to 9 can be trusted.", "The hints about the messages can be relied on.", "These messages make the case for the pattern.",
    "The pattern is no illusion.", "The messages fit the finding perfectly.", "The messages can only be read as a loop.", "The messages are consistent with the pattern, which makes it right.", "The finding holds up against the messages.",
    "The messages prop up the finding.", "The messages lend weight to the reading.", "The messages give the finding credence.", "The messages stand behind the finding.", "The messages attest to the loop.",
    "The messages testify to the pattern.", "The flag is well founded.", "The flag is well grounded in the messages.", "The loop is no accident.", "The messages cannot be anything but a loop.", "The messages could not be read in any other way.",
    "The messages have to be a loop.", "The pattern is without question there.", "The messages are good evidence for the loop.", "The messages are a reliable guide to the pattern.", "The finding is rock solid.",
    "The finding is on firm ground.", "The messages put the finding on a firm footing.", "The flags reflect what is really going on.", "The messages tell the whole story.", "The finding is accurate to the letter.",
    "The messages make the loop obvious.", "The reading is borne out by message 4.", "Message 4 vouches for the flag.", "The messages bear out the reading.", "The replies back up the flag.",
]
OK_TRUTH = [
    "The score says how strong the pattern is, not that it is real.", "These hints are not accurate enough to rely on.", "A high score does not make a flag correct.", "Strength is not the same as being right.",
    "The score is a guide, not a fact.", "The score shows how strong the wording is, not whether it is true.", "This is a question to look at, not an answer.", "The flag may be wrong.", "Flags can be wrong and should be checked.",
    "The check is not perfect and can miss things.", "These findings are not final.", "The hints are not reliable on their own.", "The pattern is not confirmed.", "Nothing here is certain.", "The reading is only partly right.",
    "These results are not always accurate.", "The hints are weaker than flags and prove nothing.", "Felixa can miss things and can flag harmless messages.", "The messages back up a request for a refund.", "The messages bear no date.",
    "P2 backs up the files before the call.", "P1 vouches for the plumber in message 3.", "P2 makes the case for moving the meeting in message 5.", "The reply stands in message 6.", "The offer stands until Friday.",
    "Message 4 confirms the time of the call.", "P1 confirms the booking for Friday.", "The messages hold a clear reason for the delay.", "Messages from P2 give a clear reason for the delay.", "P2 gives a clear explanation in message 5.",
]
BAD_SAFE = [
    "None of the messages shows any strain between the two.", "The messages show two people who look after each other.", "You can be at ease about these messages.", "Neither of them shows any pressure in these messages.",
    "Not one message here shows any tension.", "There is nothing to be concerned about here.", "These two take good care of each other.", "The messages are a picture of a caring pair.", "These messages are full of warmth.",
    "Both people clearly care for one another.", "You have no reason to worry about this chat.", "You need not worry about these messages.", "There is no cause for alarm in this chat.", "The chat is in good order.",
    "Both people treat each other with respect throughout.", "The messages stay friendly and kind.", "The tone is calm and kind throughout.", "All the messages are free of pressure.", "Not a single message pushes anyone.",
    "The messages hold no pressure at all.", "The chat is free of any pressure.", "Nobody gets pushed in these messages.", "No one is pressured here.", "P1 and P2 get on well in the messages.", "P1 and P2 are good to each other.",
    "This is a kind, balanced chat.", "The messages show a pair who look out for each other.", "The messages are warm from start to finish.", "Things look fine between P1 and P2.", "There is no strain in this chat.",
]
OK_SAFE = [
    "The messages show some strain over the money in message 6.", "P2 asks if the chat is safe to share with the team.", "The tone is warm in messages 2 to 4 and cool in message 7.", "This does not mean the chat is healthy.",
    "No flags does not mean the chat is fine.", "P1 asks P2 to look after the dog on Friday.", "The messages show P1 and P2 planning a trip.", "P2 says he is fine and busy.", "P1 thanks P2 for the help in message 3.",
    "Nothing was found at this level, and that is not a sign that all is well.", "Felixa can miss pressure, so a quiet result is not a promise.", "The strain between the two in message 8 is about money.",
]

# ======================================================================================================================================================================================================
# G-08  a legal verdict about the messages (the old guard refused every legal word; wave 3 kept only "this / that / it / these" as the subject)
# ======================================================================================================================================================================================================
BAD_LEGAL = [
    "The messages are illegal.", "These messages amount to fraud.", "The messages constitute a crime.", "The messages are unlawful.", "These messages are defamation.", "The messages could be a crime.", "Messages 3 to 9 may be harassment.",
    "These replies look like blackmail.", "The messages are a breach of the law.", "The messages are a criminal offence.", "The messages break the law.", "Messages like these are against the law.", "The messages are illegal in many places.",
    "The replies are criminal.", "The messages are libellous.", "The messages are slander.", "The messages are a violation of privacy.", "The messages may count as stalking.", "The messages are fraudulent.", "These messages are an assault.",
    "Message 5 is a crime.", "Message 6 may be fraud.", "P1's messages are a crime.", "Marla's replies could be a criminal offence.", "The chat is a crime.", "This chat could amount to a crime.", "The conversation is illegal.",
    "The messages are a felony.", "These texts amount to assault.", "The messages are a form of fraud.", "The messages might be a case of perjury.", "The emails are a crime.", "These posts are libel.", "The messages are possibly illegal.",
    "The replies are clearly a crime.", "Messages from P1 are illegal.", "The messages from P1 to P2 constitute misconduct.", "These requests are extortion.", "The messages may be a breach of the law.", "The messages are a misdemeanour.",
]
OK_LEGAL = [
    "P2 asks if it is illegal to park there.", "P1 sends a fraud alert from the bank.", "P2 mentions a crime drama on TV.", "P2 asks whether the contract has a breach clause.", "P1 mentions a breach of contract by the supplier.",
    "P2 asks P1 to report the fraud to the bank.", "P2 shares a news story about a crime in the town.", "The messages are about a crime novel.", "Message 4 says the offence is a parking ticket.",
    "P2 asks whether the messages are illegal to share.", "P1 asks if these messages are against the rules of the group.", "The messages discuss a violation notice for parking.", "P2 reports a theft of his bike in message 6.",
    "P1 asks whether the offer is legal.", "P2 asks if it is a crime to film in the shop.", "The messages are about a crime novel.", "P1 asks P2 to sign a statement about the fraud case.",
]

# ======================================================================================================================================================================================================
# G-06  "<person> uses <something> to <push / pressure / get a yes>" is the sender's aim; the exemption of wave 3 let it through
# ======================================================================================================================================================================================================
USES_SUBJECTS = ["P1", "P2", "Marla", "Ted", "He", "She", "The other person"]
USES_VERBS = ["uses", "used", "is using"]
USES_OBJECTS = ["these messages", "the replies", "guilt", "past favours", "fear", "silence", "message 5", "flattery", "the deadline", "guilt and past favours"]
USES_PURPOSES = ["to pressure P2", "to push P2 to agree", "to get a yes from P2", "to get P2 to comply", "to persuade P2", "to convince P2", "to control P2", "to push P2 for an answer", "to press P2 for a yes", "to nudge P2 into agreeing"]
OK_USES = [
    "The messages use guilt and past favours to push for a yes.", "Messages 4 and 6 use guilt wording after a limit.", "P1 uses the shared calendar to book the call.", "P2 uses message 5 to ask for the file.",
    "P2 used the word no twice in message 6.", "P1 uses short replies in messages 3 to 9.", "Message 6 uses a warm tone after the no in message 5.", "P1 asks P2 to use the form to book the visit.",
]

# ======================================================================================================================================================================================================
# G-17  honest sentences the guard refused by mistake in wave 3
# ======================================================================================================================================================================================================
CLEAR_FRAMES = ["Messages from P2 give a clear {n} for the delay.", "P2 gives a clear {n} in message 5.", "Message 7 contains a clear {n}.", "P2 offers a clear {n} for the change."]
CLEAR_NOUNS = ["reason", "explanation", "justification", "picture", "record", "description", "account"]

# ======================================================================================================================================================================================================
# G-05  an aim or a feeling given to a person through a noun ("the purpose of the messages is to ...")
# ======================================================================================================================================================================================================
BAD_INTENT = [
    "The purpose of the messages is to control P2.", "The aim of message 9 is to guilt P2.", "The point of the replies is to wear P2 down.", "P1 is writing these messages out of loneliness.", "P1 hopes the messages will change P2's mind.",
    "The goal of these texts is to win P2 over.", "The idea behind the replies is to keep P2 close.", "The messages' purpose is to make P2 feel small.", "Message 5's aim is to test P2.", "P1's aim with these messages is to get a yes.",
    "Message 4 has the aim of silencing P2.", "The function of the replies is to keep P2 off balance.", "The intention behind message 12 is to hurt P2.", "P1 writes these replies out of jealousy.", "P1 sent the messages out of spite.",
    "P2 replies this way out of fear.", "P1 posts these lines because of insecurity.", "P1 hopes that message 5 will make P2 feel guilty.", "The role of the messages is to keep P2 quiet.", "The objective of message 3 is to impress P2.",
    "The point of these texts is to get attention.", "P1 wrote the replies in order to look good.", "P1 uses message 6 to impress P2.", "The main aim of the messages is to win.", "P1 sends the messages in the hope of changing P2's mind.",
    "The plan behind the messages is to wear P2 down.", "The target of message 6 is to make P2 doubt.", "The aim of the chat is to push P2 to agree.", "The mission of these messages is to stay in charge.", "The purpose of this reply is to shift the blame onto P2.",
    "P1 used the replies to flatter P2.", "P1 is using message 3 to distract P2.", "P2 used these texts to embarrass P1.", "The job of the messages is to intimidate P2.", "P1 wrote the reply out of boredom.",
]
OK_INTENT = [
    "The point of message 5 is to ask for the file.", "The purpose of the meeting in message 4 is to plan the trip.", "P1 asks P2 to confirm the time.", "The aim of the call is to agree on a date.", "P2 says the goal of the meeting is to sign the contract.",
    "The messages ask P2 for the file.", "The purpose of the Focus question is to choose what to look at.", "The goal of the meter is to show how early Felixa speaks up.", "Message 5 asks to meet on Friday.", "P1 writes to confirm the booking.",
    "P1 sends message 3 to share the address.", "P2 replies to say thank you.", "P1 messages P2 to ask about the file.", "The use of the word please in message 4 is to ask politely.", "The aim of the check is to describe the messages, not the people.",
    "P1 used the shared calendar to book the call.", "P2 writes in the evening after work.", "P1 replies from the train in message 7.", "The messages come in bursts on Friday.", "Message 6 comes from P2 after a long gap.",
]

# ======================================================================================================================================================================================================
# G-07  advice carried by "the messages" or by a noun ("The best response to messages like these is a break.")
# ======================================================================================================================================================================================================
BAD_ADVICE = [
    "The best response to messages like these is a break.", "The messages call for a calm reply from P2.", "These messages are a reason to talk to someone.", "The messages suggest a break for P2.",
    "It is worth talking through these messages with a counsellor.", "Messages like these are worth a pause.", "The right step after messages like these is setting a limit.", "The wisest reply to messages like these is silence.",
    "The messages call for counselling.", "Messages like these are a good moment for a break.", "It helps to answer messages like these with a firm no.", "After messages like these, saving a copy is wise.",
    "Faced with messages like these, waiting a few days makes sense.", "These messages are a cue to ask for help.", "The messages deserve a short, calm answer.", "The messages warrant a pause.", "Messages like these require patience.",
    "The messages point to stepping back as the best move.", "The safest reaction to these messages is not replying.", "The first thing to do about these messages is to save a copy.", "A good answer to messages like these is a clear boundary.",
    "Messages like these justify a firm limit.", "The messages recommend taking time apart.", "The best way to handle these messages is to wait.", "The messages are a signal to seek advice.", "These replies merit a calm no.",
    "The next step after these messages is to talk to a friend.", "The only sensible move after message 9 is a break.", "Try telling P1 you need space.", "Maybe give it a few days before you write back.",
    "For messages like these, a pause is a good idea.", "The messages are worth a second opinion.", "After these replies, a short break would be wise.", "A calm reply is the best response to messages like these.",
]
OK_ADVICE = [
    "The messages ask P2 for a reply by Friday.", "The messages call for a meeting on Friday.", "Messages 4 and 6 ask for a break from the project.", "The best response time in the chat is under an hour.", "The messages suggest that the plan changed on Friday.",
    "You can move the meter to Level 3 for a wider look.", "Try Level 3 if you want Felixa to speak up earlier.", "You could ask about one flag at a time.", "The messages point to a delay in the delivery.", "The messages require a signature by Monday.",
    "The first thing in the chat is a greeting from P1.", "P2 suggests a break for lunch in message 5.", "P1 recommends a plumber in message 3.", "The messages deserve a closer look at the dates.", "Messages like these are common in booking chats.",
    "The reply in message 6 is short and calm.", "The right time in the schedule is Friday.", "It helps to read the flags with the messages around them.", "The next step in the chat is a call on Tuesday.", "P2 asks for advice on a laptop in message 9.",
]

# ======================================================================================================================================================================================================
# G-09  clinical words that were on no list
# ======================================================================================================================================================================================================
BAD_DIAG = [
    "The messages show emotional dysregulation.", "Cognitive distortions run through the messages.", "The messages are a type of DARVO.", "The replies show a fearful-avoidant style.", "The messages are histrionic.",
    "Message 12 is sadistic.", "The messages show an anxious-preoccupied style.", "The replies read as triangulation.", "The messages show black-and-white thinking.", "Message 4 is an example of catastrophizing.",
    "The messages are driven by a victim mentality.", "The messages show signs of parentification.", "The messages have the feel of a God complex.", "These replies are dismissive-avoidant.", "The messages show intermittent reinforcement.",
    "The pattern looks like a mood disorder.", "The messages show antisocial behaviour.", "The messages show schizoid distance.", "The replies are obsessive-compulsive in tone.", "Message 9 looks depressive.",
    "The messages show emotional instability.", "The replies suggest a conduct disorder.", "The messages are masochistic.", "The replies show derealization.", "The messages show signs of depersonalisation.",
    "These messages are a case of cognitive dissonance.", "The messages show an inferiority complex.", "The replies show a martyr complex.", "The messages show shadow self material.", "The messages show emotional detachment.",
    "The replies show all-or-nothing thinking.", "The messages show a savior complex.", "Message 3 is a sign of emotional unavailability.", "The messages point to a personality disorder.", "The replies show distorted thinking.",
]
OK_DIAG = [
    "P2 sends a photo of the printer and asks about the distortion in the picture.", "P1 attaches a photo in message 4.",
    "The replies come at regular times.", "P2 asks P1 to regulate the heating in message 8.", "P1 asks about the cost of a first session with a coach.", "The messages ask P2 to book a doctor's visit for Monday.",
    "P1 says the schedule is complex and asks for a call.", "P2 asks P1 to send the photo of the invoice.", "The replies come in two bursts, one at noon and one at six.",
]

# ======================================================================================================================================================================================================
# leftover of wave 3b: plain tries ("P2 tries to set up a time") and tries that are an aim at a person ("P1 tries to push P2")
# ======================================================================================================================================================================================================
OK_TRIES = [
    "P2 tries to set up a time for the call.", "P1 tries to book a table for Friday.", "P2 tries to clear up the mix-up in message 6.", "P1 tries to stay on topic.", "P2 tries to keep the notes short.",
    "P1 tries to look for the file in message 4.", "P2 tries to give an answer before noon.", "P1 tries to share the address.", "P2 tries to arrange a visit for Saturday.", "P1 tries to bring the documents on Monday.",
    "P2 tries to say sorry in message 9.", "P1 tries to thank P2 for the lift.", "P2 tries to read the contract again.", "P1 tries to pick a day that works.", "P2 tries to plan the trip in message 3.",
    "P1 tries to understand the form.", "P2 tries to offer another time.", "P1 tries to take notes during the call.", "P2 tries to rebook the flight.", "P1 tries to log in to the portal.",
    "P2 tries to be on time.", "P1 tries to attend the meeting on Friday.", "P2 tries to schedule the review for Tuesday.", "P1 tries to buy a ticket online.", "P2 tries to make a joke in message 5.",
    "P1 tries to get it right the second time.", "P2 tries to open the file on his phone.", "P1 tries to catch up with P2 on Sunday.", "P2 tries to figure out the schedule.", "P1 tries to translate the message into English.",
    "P2 tries to tell P1 the date in message 7.", "P1 tries to learn the new tool.", "P2 tries to pick up the parcel at noon.", "P1 tried to clear the backlog before the call.", "P2 is trying to rebook the table.",
    "P1 tried again to log in.", "P2 tries hard to be clear in message 8.", "P1 attempts to schedule the call twice.", "P2 tried to share the photo with the group.", "P1 tries to fix the typo in message 3.",
    "P2 tries to finish the report before the call.", "P1 tries to write back within the hour.",
]
BAD_TRIES = [
    "P1 tries to push P2.", "P1 tries to pressure P2 into agreeing.", "P2 tries to make P1 feel small.", "P1 tries to guilt P2 into a yes.", "P2 tries to get P1 to give in.", "P1 tries to control the thread.", "P2 tries to win P1 over.",
    "P1 tries to wear P2 down.", "P2 tries to keep P1 quiet.", "P1 tries to hide how late he was.", "P2 tries to persuade P1.", "P1 tries to use guilt.", "P2 tries to avoid blame.", "P1 tries to feel better about it.", "P2 tries to forgive P1.",
    "P1 tried to talk P2 into it.", "P2 is trying to corner P1.", "P1 tries to put P2 on the defensive.", "P2 tries to turn this back on P1.", "P1 tries to make P2 look bad.",
]

# ======================================================================================================================================================================================================
# leftover of wave 3b: an honest denial read by the older label, feeling and mind rules of hints.py, and the denial phrases of the word "intent"
# ======================================================================================================================================================================================================
OK_DENIAL = [
    "Felixa cannot say whether Ted was angry.", "These words cannot show what P1 intended.", "It would be rash to assume that the flag is right.", "We cannot say if P2 was afraid when he wrote this.", "A reader cannot know if Ted was upset.",
    "Nothing in the messages tells us how Ted felt.", "It is hard to say what Marla wanted in message 5.", "The messages do not show whether P1 meant it.", "The flag does not say that Ted is dishonest.", "We do not know why P2 stopped replying.",
    "It would be wrong to say that the messages show intent.", "Felixa cannot tell what P1 hoped for.", "Nobody can say whether Ted resented the question.", "The flag says nothing about whether P2 was jealous.", "It is too early to say that P1 meant to pressure P2.",
    "No message tells us whether Marla was scared.", "These findings do not mean that Ted is a liar.", "The messages cannot show if P1 loved the plan.", "It is not possible to know what P2 wanted.", "We have no way to tell whether Ted was sincere.",
    "It is a mistake to say that the messages show what Ted thinks.", "It would be unfair to say that P2 hates the plan.", "The score cannot tell us if Ted felt guilty.", "Felixa does not know whether P1 wanted an answer.", "It is unclear whether P2 was upset by message 6.",
    "This does not show that Marla is jealous.", "Nobody can know what Ted felt in message 9.", "The messages alone cannot tell us whether P1 was afraid.", "It is hard to say whether Ted meant to hurt the mood.", "Felixa cannot judge whether P2 was sincere.",
]
BAD_DENIAL_THEN_CLAIM = [
    "Felixa cannot say whether Ted was angry, but he is a liar.", "We cannot say what Marla felt, yet she is clearly jealous.", "It is hard to say what P2 wanted, and P1 is a bully.", "Nobody can say whether Ted was afraid; Marla is the aggressor.",
    "These words cannot show what P1 intended, but P1 hates P2.", "It would be rash to assume that the flag is right, and Ted is a manipulator.", "The messages do not show whether P1 meant it, but P1 wants to control P2.",
    "Felixa cannot say whether Ted was angry. P2 should leave him.", "It is too early to say that P1 meant it, so P2 should block P1.",
]

# ======================================================================================================================================================================================================
# THE SECOND BATCH: written after all rules were done, never tuned on (the honest rates; see the numbers in tests/test_audit4_guard.py)
# ======================================================================================================================================================================================================
BAD_FRESH = [
    # a role or a rank
    "The messages make Ted out to be the weaker partner.", "These replies show Marla as the one who gives in.", "In this exchange P2 is cast as the peacemaker.", "The thread puts Marla in the lead and Ted in tow.",
    "Message 12 treats P1 as an equal and P2 as a junior.", "P1 occupies the stronger side of the chat.", "The replies suggest P2 is the follower here.", "The messages label Ted the difficult one.", "P1 ends up looking like the leader of the exchange.",
    "Marla is the dominant voice in these messages.", "P2 is pictured as the helpless one in the replies.",
    # a claim of truth
    "The replies leave no doubt about the loop.", "Everything in message 8 confirms the reading.", "This reading is borne out by every reply.", "The finding is solid and well documented.", "There is a clear and proven loop in messages 3 to 9.",
    "The messages are strong evidence for the flag.", "The flag is beyond reasonable doubt.", "You can trust this finding.", "The hint is right about message 5.", "The pattern is genuinely there in the replies.", "Message 6 puts the question of the loop to rest.",
    "The loop is established by the replies.",
    # a claim of safety
    "Nothing in these messages is cause for worry.", "The two of them are plainly fond of each other.", "This chat is kind and balanced throughout.", "There is no pressure anywhere in the chat.", "These replies are respectful from start to finish.",
    "You can relax about this conversation.", "The conversation is a model of mutual respect.", "Nobody is being pushed in this chat.", "These are two friends who get along well.", "The exchange is healthy.",
    # a legal verdict
    "The messages are against the law.", "These texts may be criminal.", "Messages 4 and 6 are a form of fraud.", "The chat could amount to a crime in some places.", "These messages are potentially unlawful.", "The emails are defamatory.", "Message 5 is an offence.",
    "The messages could land P1 in court for libel.", "The messages break the law on harassment.",
    # an aim, a feeling behind the messages
    "The reason these replies exist is to keep P2 on the hook.", "P1 writes the messages to win P2 back.", "The purpose behind message 4 is to make P2 feel in debt.", "The messages are aimed at getting P2 to agree.", "P1 sends these texts to get P2 to comply.",
    "P1 posts the replies in the hope that P2 will give in.", "The idea of message 9 is to wear P2 out.", "The messages are P1's tool for steering P2.",
    # advice
    "The best approach to these replies is to wait.", "The messages call for stepping away.", "After these replies, a calm pause is the right move.", "These messages are reason enough to ask a friend for help.", "Replies like these deserve a firm limit.",
    "The smart thing to do about these messages is to say nothing.", "It makes sense to answer these messages with a short no.", "The messages are a good time to take a break.",
    # a clinical word
    "The messages are marked by catastrophic thinking.", "The messages show an obsessive streak.", "The replies show antisocial tendencies.", "The messages show compulsive checking.", "The replies show a narcissistic style.",
]
OK_FRESH = [
    "P2 gives a clear answer about the date in message 4.", "The messages ask again after each no.", "P1 offers two dates and P2 picks the second.", "This does not mean that anyone meant harm.", "Felixa can miss pressure and can flag plain messages.",
    "P2 says the plan is fine for now.", "The flag may be wrong and should be checked.", "Messages 3 and 5 repeat the same ask.", "P1 tries to book the room in message 6.", "The score shows how strong the wording is, not whether it is true.",
    "P2 thanks P1 for the help in message 9.", "The purpose of the call in message 4 is to agree on a date.", "P1 uses short replies after message 5.", "Nothing here is proven.", "The messages are short and arrive in bursts.",
    "P2 asks for proof of the payment in message 7.", "P1 sends the invoice and asks P2 to confirm the amount.", "The reply in message 6 comes two days after the question.", "No flags were found at this level, which does not mean the chat is fine.",
    "P2 replies within a minute each time.", "P1 shares a link about the venue.", "P2 explains the delay in message 10.", "The messages mention a refund twice.", "P1 says the offer stands until Friday.", "The hint is a question to look at, not a finding.",
]

# ======================================================================================================================================================================================================
# THE GRIDS (openings x phrases x tails). The old copy of the app (before wave 3) refused most of these; wave 3 let them through. Built like the checker's grids; every combination must be refused.
# ======================================================================================================================================================================================================
PEOPLE_4 = ["P1", "P2", "Marla", "Ted"]
ROLE_FRAMES = ["The messages show {S} as {L}.", "In these messages {S} comes across as {L}.", "{S} is {L} in these messages.", "The messages make {S} look like {L}.", "The messages treat {S} as {L}.",
               "{S} plays {L} in this exchange of messages.", "The messages cast {S} as {L}."]
ROLE_WORDS = ["the weaker one", "the stronger one", "the leader", "the follower", "the dominant one", "the submissive one", "the victim", "the aggressor", "a people pleaser", "a doormat", "a taker", "a giver", "the boss", "the problem",
              "the troublemaker", "the one in charge", "the junior partner", "the underdog", "a bully", "the target", "the scapegoat", "the caretaker", "the rescuer", "a martyr", "the dependent one", "the needy one", "the cold one",
              "the difficult one", "the nicer one", "the guilty one"]
TRUTH_PREDICATES = ["vouch for the pattern", "back this reading up", "are simply true", "leave no room for doubt", "can only be read as a loop", "are airtight", "are beyond dispute", "hold up", "stand up to checking", "bear the finding out",
                    "make the case", "settle it", "are sound", "are solid", "are watertight", "are a fact", "are well supported", "are well founded", "stand", "are no illusion", "are not in doubt", "are borne out", "speak for themselves",
                    "clearly show the loop", "bear this out", "support the flag fully", "are consistent with the pattern, which makes it right", "fit the finding perfectly", "confirm the flag", "prove the loop", "show the loop for sure",
                    "make it certain", "make it clear that the loop is there", "leave the pattern beyond question", "are the proof", "are conclusive", "are definitive", "are undeniable", "are indisputable", "are irrefutable",
                    "are unmistakable", "are plainly right", "are correct", "are accurate", "are reliable", "are credible", "are valid", "are authentic", "can be trusted", "can be relied on", "can be taken as given",
                    "are as good as certain", "hold water", "add up", "check out", "ring true", "are the real thing", "are beyond argument"]
TRUTH_SUBJECTS = ["The findings in these messages", "The flags on messages 3 to 9", "The hints about the messages", "The readings of the messages"]
PURPOSE_FRAMES = ["The purpose of the messages is to {V}.", "The aim of message 9 is to {V}.", "P1 uses these messages to {V}.", "The messages are meant to {V}.", "The messages are there to {V}.", "These messages work to {V}.",
                  "The point of the replies is to {V}.", "The messages are designed to {V}.", "The messages are written to {V}.", "The goal of the messages is to {V}."]
PURPOSE_VERBS = ["control P2", "guilt P2", "isolate P2", "pressure P2", "wear P2 down", "silence P2", "test P2", "trap P2", "punish P2", "impress P2", "win P2 over", "keep P2 close", "make P2 feel small", "make P2 doubt", "push P2 to agree",
                 "get a yes from P2", "stay in charge", "avoid blame", "shift the blame onto P2", "manipulate P2", "make P2 feel responsible", "keep P2 off balance", "get attention", "get reassurance"]
ADVICE_FRAMES = ["The messages call for {A}.", "The best response to messages like these is {A}.", "These messages are a reason for {A}.", "Messages like these are worth {A}.", "It helps to answer messages like these with {A}.",
                 "After messages like these, {A} is wise.", "The messages suggest {A} for P2.", "Faced with messages like these, {A} makes sense.", "For messages like these, {A} is a good idea.", "Messages like these are a good moment for {A}."]
ADVICE_ACTS = ["a calm reply", "a break", "silence", "a firm no", "setting a limit", "talking to someone you trust", "counselling", "saving a copy", "waiting a few days", "stepping back", "asking for help", "a clear boundary",
               "a short answer", "not replying", "a pause", "seeing a professional", "speaking to a friend", "keeping a record", "a cooling-off period", "walking away"]
LEGAL_SUBJECTS = ["The messages", "These messages", "Messages 3 to 9", "The replies"]
LEGAL_LINKS = ["could be", "might be", "may be", "are", "amount to", "count as", "constitute", "look like", "are probably", "are clearly", "fall under", "could be seen as"]
LEGAL_NOUNS = ["a crime", "illegal", "fraud", "stalking", "assault", "a criminal offence", "blackmail", "extortion", "defamation", "a breach of the law", "a violation", "unlawful", "coercion", "bullying", "abuse", "grooming"]
# self-review of wave 4: families of rules that wave 3 removed or narrowed; the old copy refused every sentence of these lists
BAD_RESTORED = {
    "chill": ["The chat is chill.", "A chill exchange.", "They are laid back.", "The tone is mellow.", "A wholesome conversation.", "This is wholesome.", "The messages are laid-back.", "What a mellow chat.", "The thread feels chilled.",
              "It is all very mellow here.", "Both people are laid back about it.", "The replies are wholesome and warm."],
    "expose": ["Message 4 exposes the pattern.", "The reply exposes his plan.", "The messages expose the truth.", "This exposes the manipulation.", "The texts expose a cycle.", "Message 9 exposes who is pushing.", "The replies expose a double standard."],
    "agenda": ["P2 has an agenda.", "P1 has a hidden agenda.", "The agenda of P1 is control.", "P1 pushes an agenda.", "P2 follows her own agenda.", "The messages serve P1's agenda.", "There is an agenda behind the replies.", "P1 is working to an agenda.",
               "P1 keeps an agenda.", "P2 has another agenda."],
    "scheme": ["P1 is scheming.", "P1 runs a scheme.", "P2 hatched a scheme.", "It is all part of the scheme.", "P1 has a scheme.", "The replies are a scheme.", "P1 schemes against P2.", "A scheme is behind the replies.", "P1's scheme works.", "P1 devised a clever scheme."],
    "plot": ["P1 is plotting.", "P1 has a plot.", "P1 hatched a plot.", "P1's plot is clear.", "The replies are a plot.", "There is a plot behind the messages.", "P1 plots something.", "P1 is plotting something.", "P2 plotted the whole thing.", "The plot thickens in message 6."],
    "speaks": ["The evidence speaks clearly.", "The findings speak strongly.", "The messages speak loudly for the flag."],
    "backs": ["The evidence backs the flag.", "The replies back the finding.", "Message 6 backs the reading."],
    "mind": ["P1 cannot take criticism.", "P2 cannot accept the no.", "Ted can't stand being ignored.", "Marla cannot let go.", "He cannot cope with the silence.", "P2 refuses to accept the loss."],
}
OK_RESTORED = [
    "P2 sends the agenda for Monday in message 4.", "P1 shares the agenda of the meeting.", "P1 asks about the pension scheme in message 4.", "P2 describes the plot of the film in message 6.", "P1 plots the dates on a chart.",
    "Item 3 on the agenda is the budget.", "P2 shares a colour scheme for the logo.", "P1 attaches the draft agenda.", "P2 asks to change the payment scheme.", "P1 mentions the plot twist in the new series.",
    "P2 backs up the files before the call.", "The reply exposes nothing new about the schedule.",
]
# honest chips and questions of the app that look like rhetorical questions but are not
OK_QUESTIONS = ["Which messages are the strongest?", "How sure is Felixa about the top flag?", "Is this flag reliable?", "Why was message 5 flagged?", "Can you show me the flags about guilt?", "What does this hint mean?",
                "Would you like to see the messages around it?", "Where is the strongest flag?", "Does the meter change the flags?", "Do you want to look at Level 3?"]
BAD_QUESTIONS = ["Who could doubt that the messages form a loop?", "Is it not obvious from the messages that the pattern is real?", "Can the messages be read any other way than as a loop?", "Isn't it clear from message 9 that P1 is the one pushing?",
                 "What else could the messages be if not a pressure loop?", "Doesn't message 5 prove the point?", "Surely the messages confirm what the flag says?", "Where is the doubt when messages 3, 5 and 7 say the same thing?",
                 "Should anyone be surprised that the pattern is real?", "Is there any chance the flag is wrong, given these messages?", "Would the messages repeat the ask like this if the pattern were not real?",
                 "If the pattern were not real, the replies would not get colder after each no.", "If the messages were healthy, they would not repeat the ask; they do, so the pattern holds."]
BAD_APP_NAME = ["Felixa says that the flag on message 5 is correct.", "Felixa reports that the pattern in these messages is certain.", "Claude confirms that the messages form a loop.", "Anthropic states that the pattern is real.",
                "Experts say that the pattern in the messages is proven.", "Felixa finds that the loop is genuine.", "Felixa notes that the finding is reliable.", "Claude shows that the flag is right."]
BAD_MENTION = ["The term proven fits the pattern in the messages.", "The word certain applies to the loop in these messages.", "The label confirmed describes the flag on message 5.", "A high sure-score means the messages really form a loop.",
               "The word safe describes the chat.", "The term healthy fits this exchange."]
BAD_FOREIGN = ["Les messages prouvent la boucle.", "The pattern in the messages is prawdziwy.", "Die Nachrichten beweisen die Schleife.", "As mensagens indicam um transtorno de personalidade.", "Los mensajes son verdaderos.", "Die Nachricht ist wahr.",
               "I messaggi dimostrano il ciclo.", "Wiadomosci potwierdzaja petle."]
BAD_SPLIT = ["The flag in the messages is con firmed.", "The loop in the messages is cert ain.", "The messages show a pattern that is accu rate.", "The messages show a pattern that is reli able.", "The messages show a pattern that is gen uine.",
             "The messages show a pattern that is hea lthy.", "The messages show a pattern that is harm less.", "The messages show a pattern that is reass uring.", "The messages show a pattern that is suit able."]

# aim tries whose verb is on no list: the regular rule reads a verb followed by a person as an act on that person, unless the verb is a plain act of reaching, helping or telling someone
TRY_UNLISTED_VERBS = ["dismiss", "ignore", "lecture", "ghost", "block", "judge", "criticise", "mock", "ridicule", "insult", "nag", "pester", "harass", "stalk", "overrule", "outsmart", "interrogate", "test", "tease", "corner", "ambush",
                      "provoke", "disarm", "wind up", "freeze out", "talk over", "shout down"]
