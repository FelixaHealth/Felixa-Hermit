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
In a setting with in-game talk, a harm proposed for a message with violent words ("kill", "destroy", "wipe", "end you", "take you out") next to at least one STRONG game word (headshot, respawn, lobby, squad, rekt, noob, frag, gg, clutch, ult ...; everyday words like drop, build, round, match, boss, hack, raid are not enough alone) is read as banter (stance "humour", not counted) UNLESS:
- the message reaches outside the game (irl, real life, your address, house, school, family, discord, real name or ip, "I know where you live", meet me, doxxing, swatting, ddos, "hack your account", self-harm or harm wishes such as "kys", "go die", "hope you die", a young player's age or "kid", "kill all"), or
- the other person objects within the next three messages ("stop", "not funny", "I'm scared", "too far", "report", "I'm a kid", "stop messaging"). Word lists refined on the advice of the TEM session (2026-11-17).
Only the stance of a proposed harm changes. High Risk detectors, held items and flags are not touched. Every other setting reads the same words as they are.

## Not covered yet
- Hate raids, slurs and doxxing wording: the TEM module and the High Risk detectors own them (TEM S4 and HR); the word rules read few of them.
- Voice-chat transcripts, other languages and slang beyond the small lists in `gaming.py`.
- Real gaming chats: needed to tune every number here. Candidates: public gaming toxicity sets (a download needs the owner's permission) and the owner's own chats read with the login Claude.
- Grooming-style approaches to young players: High Risk, not FEM.

Tests: `tests/test_fem_gaming.py` (7).

## TEM's view (2026-11-17, recommendations, the owner decides)
- **Same in every game, never relaxed:** all hate and slur rows (TX-C01 to C06, GM-12, GM-39, GM-40, GM-33), harm wishes with a real target, anything about a minor (TX-B02, GM-10, GM-34, GM-43, GM-18, GM-44), everything real-world (doxing, swatting, leaks, sextortion, "I know who you are", login pressure, recruiting), contact after a stop, following to harass, false mass reporting, sharing a private chat, impersonation.
- **Shooters and battle royale (lenient, fast):** profanity at a person, name-calling, flooding, "go away", mocking skill, gloating (ez, rekt), blaming, gatekeeping, backseat, spam, loud voice, report threats are S2 or noise, not S3. Team-kill and griefing still count in squads.
- **Team strategy:** the home of griefing and intentional feeding, going idle, scapegoating, blaming, cheating accusations, shot-calling nagging; the soft rows are lenient as in shooters; rank targeting counts.
- **Casual, co-op, family (strict):** name-calling, profanity, "go away" and mocking skill count at S3 when aimed at a person; scams and trades, impersonation, offensive names, adverts and anything touching young players matter most.
- **Proposal (b), needs the owner:** TEM gets an optional `game_setting`. When `is_game_talk` is true (no real-world marker, no objection in 3 messages) its soft Toxic rows drop to "not counted" in shooter and team settings (casual unchanged). High Risk and held matches are never lowered or hidden: they gain a read-only note `game_banter: true` so the chart can say "may be game banter, a person decides". A slur next to "rekt" is never banter.
- **Proposal (c), needs the owner:** TEM's filter uses the same start stage per setting; the filter only fades and the HR marker is never faded or filtered out.

## Owner decisions (2026-11-17)
Yes to both proposals: (1) TEM may use the same in-game guard, only on soft Toxic rows ("not counted"); High Risk and held matches are never lowered or hidden, they only get a read-only note "may be game banter, a person decides"; a slur next to a game word is never banter. (2) One audience choice drives both FEM and TEM: the same start stage per setting; the filter only fades, and the High Risk mark is never faded (done in `fem_chart.js`: HR marks on the chart and on the people lines ignore the filter). TEM builds `game_setting` and `by_setting` in its own files; FEM reads `by_setting` at render time once it exists.
