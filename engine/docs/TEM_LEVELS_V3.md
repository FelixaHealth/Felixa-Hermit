# TEM: Felixa Toxicity Escalation Module (design, owner-approved scale, 2026-11-16)

Built in the repo (`felixa_safety/tem.py`, `tem_gaming.py`, `tests/test_tem.py`). Wired in `analyze_all` behind the switch `TEM_ON` (result["safety"]["tem"], read-only; the other tests that compare "identical with Toxic off" now ignore the `tem` key). **Not deployed, committed or pushed.** Made-up chats only. Word rules unvalidated; numbers on made-up sentences are behaviour, never accuracy. Nothing is an alert or proof; every match stays held for a person. Describes messages, never people. Mainly for games and online chats.

## The scale: TEM continues FEM's line
FEM owns S0 (neutral), S1 (tension, the pre-toxic stage) and S2 (hostile incident). TEM has no quiet or tense stage. It starts at S3.

| Stage | Name | Read by | What puts a chat here |
|---|---|---|---|
| S0, S1 | Neutral, tension | FEM | pre-toxic behaviours, the conflict detectors |
| S2 | Hostile incident | FEM (TEM shows mild matches here) | one mild wording: rude, spam-like (TX-A03 shouting and flooding, TX-A05 go away, A07, B05, C05; gaming GM-01 to GM-05) |
| **S3** | **Toxic** | FEM + TEM | person-aimed insults, disrespect, personal attacks (TX-A01, A02, A06, A08, B01, B02, B03, B06); gaming griefing, trolling, following to harass, pile-ons, gender-based attention, scam offers; **or** a mild wording that repeats at the same person within 10 messages or comes after a stop |
| **S4** | **Very toxic** | TEM | hate and aggression: wishing harm, slurs, stereotype jokes, dehumanising comparisons, "go back where you came from", blaming a group (TX-A04, C01 to C04, C06); High Risk wording entries V05, V06, H01, H02, H04, H05, H08; gaming hate raids, telling someone to harm themselves; **or** the third Toxic match at the same person within 20 messages |
| **HR** | **High Risk** | TEM | danger to a person (owner decision, 2026-11-25; menacing watching V07, doxing TX-B04 and GM-15, and "I know who you are" GM-45 stay High Risk, confirmed by the owner the same day): threats, plans, calls to violence, self-harm intent, grooming of a child, menacing watching, posting private details (TX-B04); coercion without physical danger (D02, D15, D16, FBI-002 to FBI-012) is S3 Toxic and held for the reviewer; gaming doxing, swatting, leak threats, gifts for private contact, account-login pressure, recruiting from game chat |

## Rules for moving
- **Up:** at once to the highest stage in the last 10 messages.
- **Down:** one stage after 10 messages with nothing at or above it (from S3 it goes back to FEM's own stages); to 0 after 20. **HR never drops by itself**: it shows "last held at message n" until a person reviews it. Peak is always kept.
- **Markers:** "repeated" (2 or more at the same stage at the same person within 10 messages) and "after a stop". The person aimed at is the other of two writers; if it cannot be told, no marker and no promotion.
- **Climb:** one summary line, e.g. "S3 Toxic at message 3, S4 Very toxic at message 15".
- One message that matches two stages shows once, at the higher stage.
- **One ladder, S labels kept (owner, 2026-11-16).** TEM's S3 Toxic, S4 Very toxic and HR sit on the same S line as FEM's S0 to S2. FEM today also uses S3 (escalating conflict) and S4 (polarisation or breakdown), so the two overlap in number: **FEM and the owner must agree how FEM's S3 and S4 and TEM's S3 and S4 combine** (one reading: FEM's hostile-event stages and TEM's wording stages are two inputs to the same line, the higher wins). TEM does not touch FEM's stage rules; nothing is wired until that is settled.

## Output shape and FEM's view (2026-11-16)
- The timeline is numeric 0 to 4 per message: `{n, stage, hr}`. **HR is a separate field** (`hr`, `first_hr`, `last_hr`), never a stage number, sticky, so a chart can draw it as its own marker. HR matches carry `stage: null, hr: true`.
- FEM (builder session) agrees to the key `R.safety.tem`, read-only, and will not read it on its tab until the owner agrees. FEM's recommendation, **approved by the owner in chat, 2026-11-16**: TEM is not an input to FEM's stage rules (FEM's S3/S4 are the shape of the conflict, TEM's are the wording). On the chart only, the S line shows max(FEM stage, TEM stage up to S4), and each rise says what drove it: "conflict" (FEM) or "wording" (TEM). HR stays out of the numbers as a black marker.

## Gaming
`tem_gaming.py` holds 45 definition-only entries (GM-01 to GM-45) for games and online chats: spam (chat, ping, soundboard, adverts, server promotion), blaming the team, baseless cheating accusations, mocking skill, gloating, gatekeeping, backseat nagging, going idle to punish the team, report threats; griefing, trolling, team-kill harassment, scapegoating, following to harass, pile-ons, false mass reporting, offensive names, impersonation, targeting by rank or region or age, bullying young players, voice-chat harassment, mocking health or grief, leaking private chats, hacking threats, scams; slurs in match chat, abuse of women and girls, death wishes, hate raids, telling someone to harm themselves; and at High Risk account-login pressure, doxing, swatting, leak threats, sextortion, sexual messages to a player who seems under 18, gifts for private contact, pressing a young player to gamble, 'I know who you are' contact, and recruiting from game chat. Each has a stage, an "is not" line (trash talk between friends, game roleplay, "I'll destroy you" in a match) and links to the existing entry it overlaps (one match, never two). **Nothing reads them yet** and there is no word list; TEM already accepts matches carrying a `gaming_id`.

## What stays untouched
`R.safety.matches`, `held`, black flags, `R.safety.toxic` and FEM's stage line are not changed. TEM only reads them and adds one read-only output, `R.safety.tem`. FEM must be told before it is wired; I have not messaged FEM.

## Honest limits
Word rules read 9 of 17 lower Toxic entries and 1 of 3 severe ones; slurs and private details are not read; hate and violence entries need a local AI reading; gaming is definitions only. So S4 and HR fire rarely today.

## Libraries that already exist (found 2026-11-16) and how TEM uses them
| Library | Where | What | TEM use |
|---|---|---|---|
| Felixa Red and Black Flags (Google Sheet, 3 tabs) | Drive: Felixa PTB, file id 1tD8fZdL5qa06VJH69nNVE9cjjqpVfWdGcGBT20GOx1g | Word lists compiled from Surge AI, dsojevic and LDNOOBW: Black flags 2,231 terms (slurs, extremist references), Red flags 689 terms (adult sites and spam, extremist words needing company, identity words flagged only as an insult), Not flagged 352 (anatomy, health and mild words that must not be blocked). Columns: Term, Category, Note, Source, Match type | **Not copied into the repo** (slur wording stays out of files; source licences not checked). Not wired. Fits S2 (adult site / spam terms) and S4 (slurs, hate references) as a word layer, with "Not flagged" as the guard. Needs the owner's decision |
| Toxic library (20 entries) | `felixa_safety/toxic_library.py` | behaviour definitions with severity | S2 to HR, mapped in `tem.py` |
| Pre-toxic behaviours, conflict detectors, escalation codes | PTB engine | | FEM's S0 to S2, not TEM |
| High Risk library (8 detectors, 15 V/H entries, 55 alerts) | `felixa_safety/` | | S4 and HR |
| Gaming definitions (45 entries, GM-01 to GM-45) | `felixa_safety/tem_gaming.py` | spam, griefing, trolling, pile-ons, scams, hate raids, doxing, swatting and more; definitions only | S2 to HR |

Note: the owner's earlier "Red and Black" sheet means word lists, while TEM's levels are behaviour levels. Both can live together: the sheet is vocabulary, the levels are how serious.

## Files
This design, `tem.py`, `tests/test_tem.py`, and the corpora folder (README inside). Earlier drafts (TEM_DESIGN, TEM_LIBRARIES_DRAFT, TEM_DATASETS_CANDIDATES) were folded in here and removed on 2026-11-16.

## Plan: the Red and Black Flags sheet as a word layer (2026-11-16, plan only, nothing built)

Goal: the sheet's vocabulary lets TEM notice Level 1 (spam, adult-site links) and Level 3 (slurs, hate references) wording that the Toxic word rules do not read today (TX-C01 slurs are not read at all). It adds matches to TEM only; it changes no safety match, black flag or FEM stage.

1. **Look first (read-only).** Export the three tabs and list every Category with a count, the Match types (Exact, Wildcard, others) and the Source mix. Report to the owner. No term is shown in chat or in the repo.
2. **Licences.** Check the three sources (Surge AI list, dsojevic, LDNOOBW) allow this use. Until checked, the layer stays off.
3. **Where the words live.** Never in the repo or in a test file. A file in the app's data folder (`~/Library/Application Support/PTB/`, outside the repo, like the review file), loaded at start, with the sheet as the master copy in Drive. The repo holds only the loader, the category-to-level table and tests that use invented stand-in words.
4. **Category to level (proposal, owner to confirm after step 1).** Black tab: slurs (ableist, homophobic and transphobic, racial and others) -> S4, shown by category name only, never the word; hate group and extremist references -> S4 only with a second sign (a second reference, or aimed at a person), because the sheet itself says "watch alongside other signals". Red tab: adult site and spam terms -> S2; identity terms -> S3 only when aimed at a person ("flag only when used as an insult" in the sheet), otherwise nothing. Not flagged tab: a guard; those words never match, and a message with only guard words is read as clean.
5. **Matching.** Exact and wildcard as the sheet says, case-insensitive, with the usual look-alike characters and spacing handled; whole words only (so "class" is not "ass"). Quoted, reported and condemned uses are not matched (the same quote guard the Toxic rules use). Held, unassessed, never an alert, names by category only.
6. **Output.** Extra TEM matches (`kind: "lexicon"`, category name, no word), merged into the same timeline. If a safety match or the hand-off screen already covers the message, the higher level wins and it shows once.
7. **Tests.** Stand-in words from a test-only mini list (invented tokens such as "zzslur1"), benign twins (clinical and guard words, quotes), the level rules, and a check that no sheet term appears in any repo file. Run the whole PTB suite. No deploy, no restart, no push.
8. **Before wiring into the page:** tell FEM about `R.safety.tem` and the new `kind`; owner approves the deploy.

Decisions for the owner: (a) licence outcome in step 2, (b) the category-to-level table in step 4, (c) whether the sheet's spam terms should show as S2 at all.


## Update: the newer Claude Sheet "Felixa Black Flags" (read 2026-11-16, revision 32, owner's link)
It is a newer, gaming-aware version of the Drive sheet above (same three tabs; same author; the owner's link claude.ai/artifact/PSEFS716881TUgJurKN8qX). **It becomes the master word list**, the older Drive sheet is the previous version. I read the category columns and the "Not flagged" tab only; no term is copied into the repo or these docs.

| Tab | Rows | Categories found (rows) |
|---|---|---|
| Black flags | 2,231 | not re-read this time (was slurs and extremist references) |
| Red flags | 927 | Mild profanity / hostility 519; Sexual / adult content 133; Anatomy / sexual health 91; Identity term 73; Drugs / alcohol 35; Adult site / spam 30; Bodily / gross-out 19; Racial / ethnic slur 12; Religious offense 11; Hate group / extremist reference 2; Sexual violence / child safety / threat 2 |
| Not flagged | 114 | Gaming / everyday word 69 (for example violence and sex words that are ordinary game talk: left to context models), Identity word 10 (so LGBTQ players are not silenced), Noise / not offensive 35 |

Proposed category to stage (owner to confirm; nothing built):
- Mild profanity / hostility, Adult site / spam: **S2** (shown, repeating at one person makes it S3).
- Sexual / adult content: **S3 only when aimed at a person** (unwanted sexual remarks), else no stage.
- Racial / ethnic slur, Religious offense, Hate group / extremist reference, the Black flags tab: **S4**; extremist references need a second sign.
- Identity term: **S4 only when used as an insult**, otherwise nothing.
- Sexual violence / child safety / threat: **HR**.
- Anatomy / sexual health, Drugs / alcohol, Bodily / gross-out: **no stage by themselves** (context only).
- Not flagged: a guard, never matches; a message with only guard words is clean.
Because the sheet itself says gaming and identity words are "left to context models", TEM would read these as word cues only, held, never an alert.

### Built (2026-11-16, repo, uncommitted): `tem_lexicon.py`
- Reads three CSV files (File > Download > CSV of each tab of the sheet, saved as `black_flags.csv`, `red_flags.csv`, `not_flagged.csv`) from the lexicon folder: env `PTB_LEXICON_DIR`, else `<data dir>/lexicon`. **Without the files it finds nothing and everything else is identical.** The words are never in the repo (a test checks the module holds no list term).
- Whole words and phrases, case-insensitive, wildcard `x*` as a start, outside quotation marks, not in messages High Risk holds. The Not flagged tab is a guard that always wins. Category to stage as proposed above; categories with no stage give nothing alone; extremist references and identity terms need a second cue from the lists in the same message; sexual or adult content only when said to a person.
- Matches carry the category name, never the word; TEM shows one message once, at its highest stage. Held, unvalidated, never an alert.
- **Licences of Surge AI, dsojevic and LDNOOBW lists are not checked**: do not ship the CSV files with the app until they are.
- Not done: the files are not in place (the owner exports them), the Black tab's categories were not read, a quoted-word guard beyond quotation marks, look-alike spellings beyond what the sheet itself lists.

## One merged library (2026-11-16)
`felixa_safety/tem_library.py` merges every library into one list of 155 entries with a TEM stage each, built from the existing code (nothing copied, so nothing can drift): 20 Toxic, 45 gaming, 23 High Risk hate, violence and grooming, 8 safety detectors, 55 High Risk alerts. Overlaps between entries are listed on each entry (one match, never two). The readable list is `docs/TEM_LIBRARY.md`, generated, and a test fails if it is out of date. Stage split: 18 at S2, 25 at S3, 18 at S4, 82 at HR. Read today: 30 by word rules, 15 by a local AI, 98 definitions only. Pre-toxic behaviours and the conflict detectors stay with FEM (S0 to S2). The sheet's word lists are a word layer on top, by category.

## Game guard (2026-11-17, owner approved; FEM approved the plan in the TEM chat)
`tem_game.py` + `game_setting` on `tem.read` and `analyze_all(prepared, game_setting=None)`. FEM's setting ids: kids, general, gaming_adults, gaming_shooter, gaming_team, gaming_casual (aliases shooters, team, casual). **Lenient: gaming_shooter, gaming_team, gaming_adults (same as team).** Casual, kids, general and None: no change, the output is exactly as before.
- In a lenient setting, **soft matches** (TX-A01, A02, A03, A05, A07; GM-01, 04, 05, 20, 21, 22; the sheet's mild profanity) on a message that is plainly game talk (a strong game word such as rekt, noob, lobby, squad, gg, and nothing outside the game) are shown as banter and not counted: `counted: false`, `game_banter: true`, no stage.
- Never banter: a real-world marker (irl, address, house, school, family, where you live, dox, swat, DDoS, kys, "your discord/real name/ip", "meet me", "I'll find you", hacking an account, the other player's age), a slur or hate cue (a match at S4 or higher), or the other person objecting within 3 messages. Ambiguous words (drop, build, match, raid) are not game words by themselves.
- **High Risk and held matches are never lowered or hidden.** On a game-talk message they only get `game_banter: true` (read-only); `hr` stays true.
- Output additions: `matches[].game_banter`, `matches[].counted`, `summary.game_setting`, and `by_setting` = {gaming_shooter, gaming_team} (timeline, matches, peak, climb, summary_line, summary), computed in the same pass so the page can choose at render time with no second call. The default timeline is untouched. Word lists are small untested guesses.
