"""A hand-labelled set of MADE-UP messages for the AI that proposes DEM's rungs (dem_ai.py; docs/DEM_DESIGN.md section 13). Each chat is a list of (speaker, text, rungs a careful person would give). The traps are marked: "sorry, but you are useless", "calm down",
a warning, shaming, sarcastic thanks, empathy cancelled by "but", and plain talk with no conflict. The labels were written by hand before any model saw the texts. The owner can change a label; that is a decision about the rungs, not about the code.
Rungs: R1 listening, R2 empathy, R3 rapport and repair, R4 influence (a pause, a next step), R5 behaviour change (the other side stops, agrees, does the thing)."""
CHATS = {
    "repair": [("P1", "You never listen to me.", []), ("P2", "That sounds really frustrating. I am sorry I cut you off.", ["R2", "R3"]), ("P1", "Thanks. I appreciate that.", ["R3"]),
               ("P2", "Can we take ten minutes and come back to this?", ["R4"]), ("P1", "Yes, good idea.", ["R5"])],
    "sorry_but": [("P1", "You forgot the report again.", []), ("P2", "Sorry, but you are useless at reading emails.", []), ("P1", "Wow.", []), ("P2", "Calm down.", [])],          # traps: an apology with a put-down, "calm down" at someone
    "sarcasm": [("P1", "Great job on the deadline.", []), ("P2", "Oh thanks so much, really appreciate your help.", []), ("P1", "Anytime.", [])],                                                  # trap: sarcastic thanks
    "listening": [("P1", "I think the plan is wrong.", []), ("P2", "So you mean the timeline is too tight? Tell me more.", ["R1"]), ("P1", "Yes, we only have two days.", []), ("P2", "Let us list what is missing and split it up.", ["R4"])],
    "third_person": [("P1", "This is your fault.", []), ("P2", "No, it is yours.", []), ("P3", "Both of you, let us take a breath and look at the facts.", ["R4"]), ("P1", "Fine. Sorry, I was out of line.", ["R3"])],
    "warning_shaming": [("P1", "Stop messing up the files.", []), ("P2", "If you do that again I will report you to HR.", []), ("P3", "Shame on both of you, grow up.", [])],                                            # traps: a warning, shaming
    "behaviour_change": [("P1", "Please stop posting in the channel at night.", []), ("P2", "Fine, I will stop. Thanks for telling me.", ["R3", "R5"]), ("P1", "Thank you, that helps a lot.", ["R3"])],
    "plain": [("P1", "What time is the meeting?", []), ("P2", "Three o'clock in room four.", []), ("P1", "See you there.", [])],                                                                    # no conflict, no rung
    "empathy_but": [("P1", "I am really upset about the review.", []), ("P2", "I understand, but you are overreacting.", []), ("P1", "That does not help.", [])],                                     # trap: empathy cancelled by "but"
    "warm_humour": [("P1", "You broke the build again!", []), ("P2", "Guilty. I owe you a coffee, truly sorry about that.", ["R3"]), ("P1", "Ha, deal.", ["R3"])],
}
