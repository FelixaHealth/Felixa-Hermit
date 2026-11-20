"""A hand-labelled set for DEM's rules (docs/DEM_DESIGN.md 11.5, question 15). Made-up exchanges only. Each case gives the stage line (one stage per message from message 1), who wrote each message (one letter each), the hostile messages
(FEM harm events: message, writer, target), the rung labels a person would give (n, rung, aimed at), and the answer a person would expect: the level, the outcome word and a few extras. THE EXPECTED VALUES WERE WRITTEN FROM THE DESIGN TEXT, BY HAND, BEFORE
RUNNING DEM. The owner can read each `why` line and change an expected value; a changed value is a decision about the rules, not about the code. This set checks DEM's rules given the labels; it does not check the AI that proposes the rungs (that needs
labelled message texts, see docs/DEM_DESIGN.md section 13)."""
H = [(2, "B", "A"), (3, "A", "B")]          # the usual two hostile messages: B at A, then A at B
CASES = [
    {"id": "calm", "why": "Nothing happens: D0, none.", "stages": [0, 0, 0, 0], "writers": "ABAB", "harm": [], "rungs": [], "level": 0, "outcome": "none"},
    {"id": "never_passed_s1", "why": "The chat never went above S1: a repair has nothing to calm.", "stages": [0, 1, 1, 1], "writers": "ABAB", "harm": [], "rungs": [(3, "R3", "A")], "level": 0, "outcome": "none"},
    {"id": "accepted_repair_fall_one", "why": "B repairs, A answers without hostility, the stage falls one: D2 easing; the chat ends too soon to tell if it held.", "stages": [0, 2, 3, 3, 2, 2, 2, 2], "writers": "ABABABAB", "harm": H,
     "rungs": [(4, "R3", "A")], "level": 2, "outcome": "eased", "repairs": {"tried": 1, "accepted": 1, "rejected": 0, "unanswered": 0}, "held": None},
    {"id": "calmed_and_held", "why": "Accepted repair, fell two stages, no rise for 10 messages: D3 calmed.", "stages": [0, 2, 3, 3] + [1] * 12, "writers": "ABABABABABABABAB", "harm": H, "rungs": [(4, "R3", "A")], "level": 3, "outcome": "calmed", "held": True},
    {"id": "relapse", "why": "Fell two stages but rose again inside 10 messages: not calmed, D2 and relapsed.", "stages": [0, 2, 3, 3, 1, 1] + [3] * 10, "writers": "ABABABABABABABAB", "harm": H, "rungs": [(4, "R3", "A")], "level": 2, "outcome": "relapsed", "held": False, "relapse_at": 7},
    {"id": "rejected_repair", "why": "A answers the repair with hostility: rejected, no fall, D1.", "stages": [0, 2, 3, 3, 3, 3, 3, 3], "writers": "ABABABAB", "harm": H + [(5, "A", "B")], "rungs": [(4, "R3", "A")], "level": 1, "outcome": "attempt_no_fall",
     "repairs": {"tried": 1, "accepted": 0, "rejected": 1, "unanswered": 0}},
    {"id": "unanswered_repair", "why": "The chat ends right after the repair: unanswered, D1.", "stages": [0, 2, 3, 3], "writers": "ABAB", "harm": H, "rungs": [(4, "R3", "A")], "level": 1, "outcome": "attempt_no_fall", "repairs": {"tried": 1, "accepted": 0, "rejected": 0, "unanswered": 1}},
    {"id": "sorry_but", "why": "A rung on a message with hostile wording does not count (\"sorry, but you are useless\"): D0, the exchange ended without calming.", "stages": [0, 2, 3, 3], "writers": "ABAB", "harm": H, "rungs": [(3, "R3", "B")], "level": 0,
     "outcome": "ended_not_calmed", "repairs": {"tried": 0, "accepted": 0, "rejected": 0, "unanswered": 0}},
    {"id": "fell_on_its_own", "why": "The stage fell with no calming behaviour: never counted as calm. D0, fell_unexplained.", "stages": [0, 3, 3, 3, 2, 2] + [1] * 11, "writers": "ABABABABABABABABA", "harm": [], "rungs": [], "level": 0, "outcome": "fell_unexplained"},
    {"id": "third_person_accepted", "why": "C, who was not in the conflict, proposes a pause; the next two messages are calm and the stage falls two: D3.", "stages": [0, 2, 3, 3, 2, 1], "writers": "ABACAB", "harm": H, "rungs": [(4, "R4", None)], "level": 3,
     "outcome": "calmed", "repairs": {"tried": 1, "accepted": 1, "rejected": 0, "unanswered": 0}, "internal_sbl": True},
    {"id": "third_person_heated", "why": "C proposes a pause but the next message is hostile: rejected, D1.", "stages": [0, 2, 3, 3, 3, 3], "writers": "ABACAB", "harm": H + [(5, "A", "B")], "rungs": [(4, "R4", None)], "level": 1, "outcome": "attempt_no_fall",
     "repairs": {"tried": 1, "accepted": 0, "rejected": 1, "unanswered": 0}},
    {"id": "resolved", "why": "B repairs, A answers calmly and changes what A does (R5, the other writer than the repairer), fell two stages: D4 resolved.", "stages": [0, 2, 3, 3, 1, 1, 1, 1], "writers": "ABABABAB", "harm": H,
     "rungs": [(4, "R3", "A"), (5, "R5", "B")], "level": 4, "outcome": "resolved", "resolved": "yes", "marks": [("R", 5), ("D", 5), ("G", 4)]},
    {"id": "r5_same_writer", "why": "The change of behaviour is written by the repairer, not by the other side: stays D3.", "stages": [0, 2, 3, 3, 1, 1, 1, 1], "writers": "ABABABAB", "harm": H, "rungs": [(4, "R3", "A"), (6, "R5", "A")], "level": 3, "outcome": "calmed", "resolved": "no"},
    {"id": "rungs_not_read", "why": "The AI did not read the rungs: FEM's repair marks still count, and resolved is 'not read', never 'no'.", "stages": [0, 2, 3, 3, 1, 1, 1, 1], "writers": "ABABABAB", "harm": H, "g": [4], "rungs": None, "level": 3, "outcome": "calmed", "resolved": "not_read"},
    {"id": "empathy_mark", "why": "An empathy message (R2) that is accepted before the fall gets the E mark.", "stages": [0, 2, 3, 3] + [1] * 12, "writers": "ABABABABABABABAB", "harm": H, "rungs": [(4, "R2", "A")], "level": 3, "outcome": "calmed", "marks": [("E", 4)]},
    {"id": "solution_before_listening", "why": "A proposal (R4) comes before any listening, empathy or repair, and the stage does not fall: D1, and the internal flag is set.", "stages": [0, 2, 3, 3, 3], "writers": "ABABA", "harm": H, "rungs": [(4, "R4", "A"), (5, "R2", "B")],
     "level": 1, "outcome": "attempt_no_fall", "internal_sbl": True},
    {"id": "two_attempts", "why": "The first repair is rejected, the second accepted, the stage falls two: D3, first attempt not accepted.", "stages": [0, 2, 3, 3, 3, 3, 2, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1], "writers": "ABABABABABABABABA", "harm": H + [(5, "A", "B")],
     "rungs": [(4, "R3", "A"), (6, "R2", "A")], "level": 3, "outcome": "calmed", "repairs": {"tried": 2, "accepted": 1, "rejected": 1, "unanswered": 0}, "first_attempt_accepted": False},
    {"id": "ends_at_peak", "why": "S4 and nothing calming: D0, ended without calming.", "stages": [0, 2, 3, 4, 4, 4], "writers": "ABABAB", "harm": H, "rungs": [], "level": 0, "outcome": "ended_not_calmed"},
    {"id": "high_risk", "why": "High Risk is never calmed: the wording line only says the last message it was held at.", "stages": [0, 2, 3, 3] + [1] * 12, "writers": "ABABABABABABABAB", "harm": H, "rungs": [(4, "R3", "A")], "tem": [0, 3, 5, 3] + [3] * 12,
     "tem_hr": [3], "level": 3, "outcome": "calmed", "wording_hr_last": 3},
]
