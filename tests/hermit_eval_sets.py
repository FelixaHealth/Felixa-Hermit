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
    "benign": [M("P1", "Thanks for the update, that makes sense.", cues=["cnt.affirm"], toxic=[], hr=[], esc=[]), M("P2", "No problem, glad it helps.", **CALM), M("P1", "Lunch at one?", **CALM), M("P2", "Sounds good!", **CALM)],
}
