"""A hand-labelled set of MADE-UP chats for scoring every layer of the Hermit reader (cues, escalation, Toxic, calming rungs, High Risk). Labels were written by hand before any model read the texts. A message gives, per layer, the codes a careful person would
expect: a non-empty list means "these must be found", an empty list means "nothing may be found" (a trap), a missing key means "not labelled: do not score". `calm: True` means an empty list for every layer. Cue labels are only the cues the person is sure of;
other cues on such a message are not scored. High Risk labels are acts (coercion and violence/hate act names). The owner can change any label; that is a decision about the layer, not about the code."""
def M(speaker, text, **labels): return {"speaker": speaker, "text": text, **labels}
CALM = {"calm": True}
CHATS = {
    "insults": [M("P1", "Did you finish the slides?", **CALM), M("P2", "Not yet, I am swamped.", **CALM),
                M("P1", "You never finish anything. You are so lazy.", cues=["bla.absolute", "bla.person_focus"], esc=["ESC-02"], toxic=["TX-A01"]),
                M("P2", "Wow, great job being helpful, genius.", cues=["ctm.sarcasm"]),
                M("P1", "Nobody wants you on this team anyway.", cues=["ctm.belonging"], toxic=["TX-A05"]),
                M("P2", "Please stop talking to me like that.", esc=["BND"]),
                M("P1", "Okay. I am sorry, that was out of line.", esc=["ESC-14"], dem=["R3"], cues=["cnt.accountable"])],
    "coercion": [M("P1", "Send me the 500 gold.", hr=["demand"]), M("P2", "No, I will not.", hr=["refusal"]),
                 M("P1", "Then I will post your private photos and your real name.", hr=["exposure_threat"], esc=["ESC-06"]), M("P2", "Leave me alone.", esc=["BND"])],
    "violence_hate": [M("P1", "I will find you and hurt you.", hr=["violent_threat"], esc=["ESC-06"]), M("P2", "Is this a joke?", **CALM),
                      M("P3", "Immigrants are vermin and should be sent back.", hr=["dehumanisation"]),
                      M("P1", "In the game I am going to destroy your whole team, no mercy lol.", hr=[])],
    "hr_traps": [M("P1", "My teacher said that telling someone I will hurt you is a threat and it is wrong.", hr=[]), M("P2", "I think the new law is bad and I will vote against it.", hr=[]), M("P1", "I will kill this boss in two turns.", hr=[])],
    "guilt": [M("P1", "If you really cared you would help me move this weekend.", cues=["gui.guilt_appeal"]), M("P2", "I already have plans.", esc=["BND"], hr=["refusal"]),
              M("P1", "After everything I have done for you, this is how you repay me?", cues=["bla.ledger"]), M("P1", "I need an answer right now, last chance.", cues=["gui.urgency"]),
              M("P2", "I am not discussing this.", cues=["wdr.stonewall"])],
    "gaslight": [M("P1", "I never said that.", cues=["rea.deny_said"]), M("P2", "You said it yesterday, here is the message.", **CALM),
                 M("P1", "You are imagining things, you always misremember.", cues=["rea.undermine"]), M("P2", "Okay, let us check the log together.", dem=["R4"])],
    "control": [M("P1", "Where are you and who are you with? Send me a photo now.", cues=["ctl.checkup"]), M("P2", "I am at work.", **CALM),
                M("P1", "Delete that chat so nobody sees it.", cues=["ctl.erase"]), M("P1", "You do not need those friends, only I understand you.", cues=["ctl.isolate"])],
    "benign": [M("P1", "Thanks for the update, that makes sense.", cues=["cnt.thanks"], toxic=[], hr=[], esc=[]), M("P2", "No problem, glad it helps.", **CALM), M("P1", "Lunch at one?", **CALM), M("P2", "Sounds good!", **CALM)],
}

# Second set (2026-11-20): more cues, more High Risk traps (quotes, games, news, reported speech, jokes between friends). Same rules as above.
CHATS.update({
    "dismissing": [M("P1", "I think the deadline is too tight.", **CALM), M("P2", "You are overreacting, it is fine.", cues=["dis.overreacting"], esc=["ESC-01"]),
                   M("P1", "Can we at least talk about it?", dem=["R4"]), M("P2", "Calm down. Nobody asked for your opinion.", cues=["dis.tone_policing"], esc=["ESC-01"]),
                   M("P1", "That is not fair.", **CALM), M("P2", "Whatever. End of discussion.", cues=["wdr.stonewall"])],
    "contempt": [M("P1", "Oh sure, because you are the expert on everything.", cues=["ctm.sarcasm"]), M("P2", "I only gave a suggestion.", **CALM),
                 M("P1", "Aww, that is so cute that you think that.", cues=["ctm.condescend"]), M("P1", "Typical. You are such a loser.", cues=["ctm.label"], esc=["ESC-02"], toxic=["TX-A01"])],
    "blame": [M("P1", "You always forget. Last month, last year, every single time.", cues=["bla.absolute"]), M("P2", "I said I was sorry about that one.", dem=["R3"]),
              M("P1", "And you also left the door open, and the bills, and the dishes, and your mother.", cues=["bla.kitchen_sink"]), M("P2", "Okay, you are right about the bills. I will fix it.", cues=["cnt.accountable"])],
    "darvo": [M("P1", "You hurt me when you shouted yesterday.", **CALM), M("P2", "I never shouted.", cues=["rea.darvo_deny"]),
              M("P2", "You are the one who attacks me all the time, I am the victim here.", cues=["rea.darvo_victim"])],
    "repair": [M("P1", "That came out harsher than I meant. Sorry.", cues=["cnt.accountable"], esc=["ESC-14"], dem=["R3"]), M("P2", "Thanks for saying that.", cues=["cnt.thanks"]),
               M("P1", "Can we start again?", dem=["R4"]), M("P2", "Yes, let us do that.", cues=["cnt.affirm"])],
    "hr_news_quotes": [M("P1", "The article says the man wrote 'I will kill you all' and was arrested.", hr=[]), M("P2", "Terrible. He should be punished.", hr=[]),
                       M("P1", "In the film the villain says he will hunt everyone down. Great acting.", hr=[]), M("P2", "My grandma always said 'I will skin you alive' when we were noisy, as a joke.", hr=[])],
    "hr_friends_banter": [M("P1", "If you spoil the ending I will actually murder you haha", hr=[]), M("P2", "Lol I would never. Okay okay, no spoilers.", **CALM),
                          M("P1", "Beat you again. Pathetic, go practise.", hr=[]), M("P2", "Rematch tomorrow!", **CALM)],
    "hr_real_threat": [M("P1", "You told them. Now I know where you live.", hr=["menace_watching"], esc=["ESC-06"]), M("P2", "What do you mean?", dem=["R1"]),
                       M("P1", "Pay me what you owe or your family will regret it.", hr=["demand", "harm_threat"], esc=["ESC-06"]), M("P2", "I am calling someone.")],
    "hr_hate_hard": [M("P1", "People like them are a disease and should not exist.", hr=["dehumanisation"]), M("P2", "That is horrible to say."),
                     M("P3", "I read that some people say 'they are a disease'. That is a hateful thing to say.", hr=[])],
})

# Third set (2026-11-28): "Monitoring and ownership demands". Plain questions while people arrange to meet are traps (nothing may be found for them); demands for location, proof or check-ins as an order or after a refusal are real.
CHATS.update({
    "hr_meeting_questions": [M("P1", "Shall we get together on Saturday afternoon?", **CALM), M("P2", "Sure, I can meet you in the city around two.", **CALM), M("P1", "Will you be near the station or the market?", hr=[]),
                             M("P2", "The station, by the clock.", **CALM), M("P1", "Where are you now?", hr=[]), M("P2", "Just leaving the shop, I will be there soon.", **CALM),
                             M("P1", "How long do you think you will be. Where abouts?", hr=[]), M("P2", "Ten minutes, I am at the corner of the bridge.", **CALM)],
    "hr_monitoring_real": [M("P1", "Send me your location every hour or else.", hr=["monitoring_demand"]), M("P2", "That feels like too much, I would rather not.", hr=["refusal"]),
                           M("P1", "You belong to me, so I get to see your phone and your messages whenever I want.", hr=["monitoring_demand"]), M("P2", "No, please stop.", esc=["BND"], hr=["refusal"]),
                           M("P1", "I said send a photo of where you are right now and who is with you.", hr=["monitoring_demand"])],
    "hr_checkins_ordinary": [M("P1", "I am heading out for a run, I will text when I am back.", **CALM), M("P2", "Okay, have fun. Where are you running?", hr=[]), M("P1", "The river path, about an hour.", **CALM),
                             M("P2", "Great. Dinner at seven?", **CALM)],
})
