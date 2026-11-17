# FEM for games: categories and in-game talk (2026-11-17)

Owner request: Fortnite, Call of Duty and other games talk in ways that look like threats and swearing but are normal there. Not validated: there are no gaming labels yet; every value is a starting guess.

## Game categories (settings in the FEM tab, picked by the person)
The context only ever suggests "Gaming and adults" (area Gaming of an Online community). The categories below are picked in the tab.

| Setting | Swearing alone | Mild digs | Ignored after | S3 needs | Window (messages) | Outlook medium/high | Filter starts at | In-game talk is banter |
|---|---|---|---|---|---|---|---|---|
| Kids | counts | S1 | 1x the group's reply time | two groups of signs | 8 | 2 / 5 | S0 | no |
| General | counts when aimed at a person | S1 unless a joke | 2x | two groups | 6 | 3 / 6 | S1 | no |
| Gaming and adults | does not count | only if the other objects or it repeats | 3x | two groups plus an objection or a repeat | 6 | 4 / 8 | S2 | yes |
| Shooters and battle royale (Fortnite, Call of Duty) | does not count | as above | 4x | as above | 10 (fast chats) | 5 / 10 | S3 | yes |
| Team strategy games (League, Dota, Overwatch) | does not count | as above | 3x | as above | 8 | 4 / 8 | S2 | yes |
| Casual, co-op and family games (Minecraft, Roblox) | counts when aimed at a person | S1 unless a joke | 2x | two groups | 6 | 3 / 6 | S1 | no (stricter: many young players) |

A setting moves thresholds, never what a sign means, never the High Risk lane. "Filter starts at" is where the colour-coded Show from filter of the chart starts (it only fades; the person can change it).

## In-game talk (`felixa_fem/gaming.py`)
In a setting with in-game talk, a harm proposed for a message with violent words ("kill", "destroy", "wipe", "end you", "take you out") next to game words (round, headshot, squad, rekt, noob, lobby ...) is read as banter (stance "humour", not counted) UNLESS:
- the message reaches outside the game (irl, real life, your address, house, school, family, "I know where you live", doxxing, swatting, self-harm wording such as "kys"), or
- the other person objects within the next three messages ("stop", "not funny", "I'm scared", "too far").
Only the stance of a proposed harm changes. High Risk detectors, held items and flags are not touched. Every other setting reads the same words as they are.

## Not covered yet
- Hate raids, slurs and doxxing wording: the TEM module and the High Risk detectors own them (TEM S4 and HR); the word rules read few of them.
- Voice-chat transcripts, other languages and slang beyond the small lists in `gaming.py`.
- Real gaming chats: needed to tune every number here. Candidates: public gaming toxicity sets (a download needs the owner's permission) and the owner's own chats read with the login Claude.
- Grooming-style approaches to young players: High Risk, not FEM.

Tests: `tests/test_fem_gaming.py` (8).
