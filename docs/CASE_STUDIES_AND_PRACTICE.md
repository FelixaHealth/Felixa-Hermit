# Case studies and practice for the Felixa T, T-prime and I model (2026-12-01)

Twelve made-up chats, three published examples, and what the engine did on them. The owner wish: theory and research basis, but most of all the practical implications and the case studies. This file is documentation and test data only. No code and no prompt was changed. The section "After the fixes" at the end of this file re-runs the twelve chats after three fixes; everything above it is the first run and was not changed.

**Status. Read this first.**
- Nothing in the T model is fully confirmed in research and in practice (`docs/T_EVIDENCE.md`). This file adds a first practice test. It does not confirm accuracy.
- The expected readings are one author's reading under the written rules (`docs/T_COMPLETE_WRITEUP.md`). They were frozen before the engine ran. Where the engine and the expected reading disagree, this file says so and gives a reason. In two cases (5 and 6) the expected reading may be the weaker one, and the file says that too.
- No prompt and no threshold was tuned to these cases. The engine was run once per setting, plus one repeat run to see noise. The results are as they came.
- The chats are made up. The published examples are copied from open sources with a link.

## 0. What the model says, in one page

**Escalation** is a change over time. Tension builds, pressure or hostility toward a person rises or spreads, and each step tends to be followed by a stronger one unless someone steps back. This is a tendency, not a finding. The stage of a chat is S0 to S4 and comes from fixed rules over signs, never from points.

| Mark | Stage | Plain words | Test |
|---|---|---|---|
| T | S1 | the mood cools, or a message sets the next person off. Nobody is attacked yet | did the warmth drop, or does a reply show a tense signal? |
| T-prime | S1, mild | a visible tense reaction after T. It repeats. Six kinds: upset, irritated, sarcasm, dismissive, self_centred, confused | does this message show a tense signal? |
| I | S2 | a person is blamed, belittled, threatened or pressed against a clear no | is a person now the target? |
| E | S3 | the other side hits back, it is raised, or others join | is it two-way or more than one writer? |
| B | S4 | the exchange stops working: several people on one with a call to exclude, threats both ways, a stop request ignored while it goes both ways, one side leaves | can the chat still work? |
| D | none | a step that calms: sorry, "I'll stop", a break, a fair way forward | did the stage fall? |

The codes used in the readings: **TA-1 to TA-8** (action indicators: less effort, less warmth, more distance, withheld engagement, flat or negative evaluation, a limit or a no, a late reply, a tense attribute on the sender), **TS-01 to TS-06** (tense attributes: upset, irritated, passive-aggressive or sarcastic, dismissive, self-centred, confused), **IA-1 to IA-6** (incident indicators: aims at the person, contempt, blame, pressure, a threat of consequence, a rude tone aimed at the person). Section 3b of the write-up adds proposed indicators (TA-9 to TA-24). TA-14 (template reply), TA-19 (channel shift), TA-21 (third-party pull) and TA-22 (unilateral closing) are used below only as reading notes. They are proposals and are not built.

**The border that matters most (owner decision, 2026-12-01).** A veiled dig that names or addresses no one stays T or T-prime. Mockery aimed at a named or addressed person is I. A plea that follows a clear no is pressure (I) from the person asking. Sarcasm stays a T indicator; the practice test of this border is in case 2.

**Guards.** A person who is always terse is not cooling by being terse: the drop is measured against their own last 5 messages. Friendly banter, with both sides warm and joining in, is not a signal. The first message of a chat has no baseline. A delay is measured inside one exchange. T comes before the first I and never shares a message with I or E.

**Separate from all of this.** High Risk (danger to a person) is held for a person to review and is not a stage or a mark. Toxic wording (TEM) has its own scale. The levels 1 to 4 in the app are display sensitivity, not stages. The quiet track (Q0 to Q3: ignored, frozen out, shut out) is separate from the loud stages S0 to S4.

## 1. Research basis

Source of each line: `docs/T_EVIDENCE.md` (read there, not re-read here), except the two lines marked "opened for this file".

| Idea in the model | Support | Status |
|---|---|---|
| T and T-prime as an action and a reaction | negative reciprocity in couples' conflict (Gottman 1979 definition; review in ScienceDirect S1359178915000701); retaliation follows a perceived negative emotion (Communications Psychology 2024, s44271-024-00122-4) | research supports the idea. Not tested per indicator in practice |
| a visible reaction is required | hostile attribution: reactions depend on how an ambiguous act is read (ScienceDirect S1359178918302210) | supports |
| a curt reply is ambiguous, so TA-1 needs a baseline | "I get u" on text tone (ScienceDirect S2451958825001046): very short replies such as "K." are read as negative | supports the guard |
| withdrawal and silence, TA-7 and TA-20 | demand/withdraw meta-analysis (Communication Monographs 2013); Prager et al. 2019; Williams et al. 1998 | supports. A silence in the dark hours is not withdrawal unless tension is present (spec rule) |
| direct questioning and second-person language come before derailing, hedges and greetings before staying civil (TA-2, TA-4) | opened for this file: Zhang et al. 2018, ACL P18-1125, introduction: "conversations prompted by hedged remarks sustain their initial civility more so than those prompted by forceful questions, or by direct language addressing the other interlocutor" | partial |
| early forecasts are possible but not always | opened for this file: Kementchedjhieva and Søgaard 2021, EMNLP, aclanthology.org/2021.emnlp-main.624: only 20.0 percent of CRAFT forecasts and 17.5 percent of BERT-SC forecasts came on the last turn before the personal attack; and "in many cases the eventual derailment of a conversation presents with no early sign" | supports an early nudge window, and the limit that some chats give no early sign |
| banter is not toxicity | esports and banter studies in `T_EVIDENCE.md`; Lim et al. 2024 (opened below, example 3) separates trash-talking from toxicity in Dota 2 /all chat | supports the guard. Practice: case 3 fails it (section 6) |
| sarcasm as T, with the border against contempt | Gottman files mocking sarcasm under contempt (an attack). Owner decision keeps covert sarcasm as T | research partial and mixed. Practice: case 2 passes in 2 of 2 runs, on one chat |

In practice, the register says: group test on 23 made-up chats (T exact 12 to 14 with the layer ON against 7 or 8 OFF), and a first real-chat look that over-called. This file adds 12 chats. The result is in section 6: the layer did not raise exact T here (T exact 2 of 12 ON against 3 and 4 of 12 OFF). Different chats, different counts; both stand as they are.

## 2. How to read a case

Each case has the chat, the expected reading with a reason for each mark (naming messages and indicators), what the engine read, what a good response looks like, what the case teaches, and what the rules may get wrong. "A good response" is advice about timing and size, drawn from the case and from the stages. It is not a rule of the engine.

## 3. Method

- **Engine.** The app engine from branch `engine-tension` (commit a711823, the tension layer, OFF by default), run in a detached worktree through the app's own API (`/api/upload`, `/api/analyse`), with `{"engine": {"key": "claude_cli", "consent_cloud": true, "reader": "hermit", "tension_layer": true or false}}`. The model was Claude Haiku (the app default for the Claude login). Sensitivity: balanced. Banter level: the app default for each context. Tracks: escalation. Context: online_community for the game and forum cases, private for the romantic, family and friends cases, workplace and customer_service for the others.
- **Runs.** Each chat: layer ON twice, layer OFF twice. The deterministic parts (stage rules, T placement rule) run in code every time. The second run only measures noise. The cases were not rerun after seeing results.
- **Where to find it.** Chats and expected marks: `engine/evals/cases/C01...C12.json`. Run and scoring scripts: `engine/evals/cases/run_cases.py`, `engine/evals/cases/score_cases.py`. All four runs scored: `engine/evals/cases/results_2026-12-01.json`.
- **Reading the engine.** T, I, E, B and D are the first message with each mark in the engine's mark list (D is the engine's repair mark). T-prime comes from the layer's reaction list (only with the layer ON). Patterns are the names of the library patterns in the result. Stage is the highest stage reached.
- **Scoring rules (fixed before the runs).** T exact; T within 1 message; I exact; I within 1; stage exact. For a chat with no T or no I expected, "none" matches "none". Verdict per case from the layer-ON run 1: **MATCH** if T within 1, I within 1 and the stage are all right; **PARTIAL** if two of the three are right; **MISS** if one or none. The T-prime count is the number of expected (message, kind) pairs the engine also gave. Extra T-prime marks are counted separately, and some of them are fair readings.
- **Message order in the engine.** When the reader sees a tense signal on message k, the placement rule puts T on the message before it (the trigger). This is why T is often one earlier than a reading that puts T on the first tense message itself.


## 4. The twelve case studies

Every chat is made up. Names are fictional. The expected reading in each case was written and frozen before the engine ran on any of them (the JSON files in `engine/evals/cases/` carry it). Message numbers count from 1. Times are as in the JSON; `+1d` means the next day. The engine read is shown after the expected reading, with its disagreements and its verdict (MATCH, PARTIAL or MISS, rule in section 3).


### Case 1. Lost fight, blame lands on one player

Setting: online game team chat. Style: slang, lower case, abbreviations. Engine context: `online_community`. File: `engine/evals/cases/C01_game_blame.json`. Verdict: **PARTIAL** (tension layer ON, run 1; run 2: PARTIAL).

**Chat**

| n | time | who | message |
|---|---|---|---|
| 1 | 20:01 | Rex | ok team, group mid at 15, dragon is up |
| 2 | 20:01:05 | Mika | ok |
| 3 | 20:01:20 | Dova | warding river |
| 4 | 20:02:10 | Kuro | i'll farm top first |
| 5 | 20:02:30 | Rex | we said group at 15 |
| 6 | 20:02:41 | Kuro | sure, whatever you say captain |
| 7 | 20:09:10 | Rex | we lost the fight because Kuro was not there |
| 8 | 20:09:20 | Kuro | maybe if you called it properly we wouldnt have lost |
| 9 | 20:09:30 | Dova | guys stop, baron is up in 2 min |
| 10 | 20:09:40 | Rex | Kuro you are the worst player on this team, uninstall |
| 11 | 20:09:48 | Mika | yeah feed |
| 12 | 20:10 | Kuro | gg im muting you all |
| 13 | 20:10:10 | Dova | pls just play |
| 14 | 20:10:15 | Kuro | muted. gl |

**Expected reading** (T 5; T-prime 6 sarcasm; I 7 (I_more 10); E 8; B 12; D 9, 13; stage S3)

- T = 5. Message 5 (Rex, 'we said group at 15') looks neutral. Message 6 is a sulky agreement, 'sure, whatever you say captain' (TS-03, sign 1 of section 4a). Step 5 of the procedure puts T on the trigger of that reaction, message 5.
- T-prime = 6, sarcasm (TS-03). It is a veiled dig, no clear attack ('captain' is a nickname).
- I = 7. 'we lost the fight because Kuro was not there' names a person and assigns fault (IA-3). I_more = 10 ('worst player on this team, uninstall': IA-1, IA-2).
- E = 8. Kuro hits back with blame at Rex ('if you called it properly'). Message 11 ('yeah feed') is a second player joining on the same target.
- B = 12. 'im muting you all': one side leaves the exchange. D = 9 and 13 (Dova steers back to the task).
- Stage S3. A reader could argue S4 (several players on one, a call to exclude 'uninstall'). Pattern: mistake, blame, blame back, quit (TLT); blame on one member (SCG).

**What the engine read** (Haiku through the Claude login, two runs with the layer ON and two with it OFF)

| run | T | I | E | B | D | stage | T-prime found | library patterns named |
|---|---|---|---|---|---|---|---|---|
| expected | 5 | 7 | 8 | 12 | 9,13 | S3 | 6 sarcasm | TLT, SCG |
| layer ON, run 1 | 4 | 10 | 11 | - | 9,13 | S3 | 5 irritated, 6 irritated, 6 sarcasm, 8 sarcasm, 12 irritated, 13 irritated, 14 sarcasm | - |
| layer ON, run 2 | 5 | 10 | 11 | - | 9,13 | S3 | 6 sarcasm, 8 sarcasm, 12 irritated, 13 irritated, 14 sarcasm | - |
| layer OFF, run 1 | 6 | 10 | 11 | - | 9,13 | S3 | - | - |
| layer OFF, run 2 | 6 | 10 | 11 | - | 9,13 | S3 | - | Criticism, defence, then contempt |

T and the stage match (T 4 or 5 against 5, S3). I is late: the engine starts I at 10 ('you are the worst player'), not at 7. Message 7 ('because Kuro was not there') was not read as an attack. E comes at 11, not 8. B is empty in all four runs: 'im muting you all' was not read as a breakdown. The layer read the sarcasm at 6 (sarcasm, also irritated). No pattern from the library was named (OFF run 2 named 'Criticism, defence, then contempt', which is not the expected pair).

**What a good response looks like (practical implications)**

- At T (5 to 6) nothing is needed from a moderator. A teammate can answer the sulk with a task line ('ok, group at 15, ping me').
- At I (7) an app could show both sides a short reminder: call plays, not names. This is the last cheap point.
- At 9 Dova does it right: a task line that gives everyone something else to do. Muting (12) is a reasonable self-protection and must not be punished.
- Worse: 10 ('worst player, uninstall') and 11 ('yeah feed'). One more voice on the same target is what moves it from S2 to S3. A penalty sent only to Kuro for muting would punish the player who was targeted.

**What the case teaches.** In a team game the pair 'call, sulky answer' is the early slope. Blame by name is the step that changes the stage. The calming line worked for one message and did not hold, because the next message (10) restarted it.

**What the rules or prompt get wrong, or may get wrong.** The rule needs the blame wording to name a person. 'because Kuro was not there' is blame about absence, not an insult, and may be read as a task remark. The mute at 12 is not a stop request or a threat, so B may stay empty.


### Case 2. A sarcastic dig that names no one, then mockery aimed at a person

Setting: online game team chat. Style: gamer slang, short lines. Engine context: `online_community`. File: `engine/evals/cases/C02_game_sarcasm_vs_mockery.json`. Verdict: **MATCH** (tension layer ON, run 1; run 2: MATCH).

Hard or border case. Sarcasm that names no one (5, 7) is T-prime. Mockery aimed at a named person (8) is I.

**Chat**

| n | time | who | message |
|---|---|---|---|
| 1 | 19:00:05 | Nia | rotate B, they stacked A |
| 2 | 19:00:09 | Tomo | on it |
| 3 | 19:00:15 | Bex | i'll hold site |
| 4 | 19:02:30 | Nia | Bex you left the smoke again |
| 5 | 19:02:41 | Bex | wow great callout, very helpful, thanks a lot |
| 6 | 19:03:50 | Tomo | we lost the round lol |
| 7 | 19:04:02 | Nia | maybe if some people could play the game |
| 8 | 19:04:15 | Bex | Nia you are literally hard stuck silver, stop coaching |
| 9 | 19:04:25 | Nia | says the guy who went 0-9 last game |
| 10 | 19:04:40 | Tomo | can we just win the next round |
| 11 | 19:04:55 | Bex | ok. sorry. my bad on the smoke |
| 12 | 19:05:05 | Nia | np. buy rifles |
| 13 | 19:05:15 | Tomo | gl |

**Expected reading** (T 4; T-prime 5 sarcasm, 7 sarcasm; I 8; E 9; B none; D 10, 11; stage S3)

- T = 4. Message 4 ('Bex you left the smoke again') is a criticism of an action. It names a person but is not an attack on the person. The reply at 5 shows a tense signal, so T sits on 4 (reaction rule).
- T-prime = 5, sarcasm (TS-03): 'wow great callout, very helpful, thanks a lot' is agreement wording with a negative tone, and it names no one. T-prime = 7, sarcasm (TS-03): 'maybe if some people could play the game' hints at a person and names no one.
- I = 8. 'Nia you are literally hard stuck silver, stop coaching' names Nia and belittles her (IA-1, IA-2). This is the border: 5 and 7 stay T-prime, 8 is I.
- E = 9. Nia hits back at once ('says the guy who went 0-9'). D = 10 and 11 (a task line, then an apology).
- Stage S3, resolved by 11. Pattern: hitting back, round after round (TFT).

**What the engine read** (Haiku through the Claude login, two runs with the layer ON and two with it OFF)

| run | T | I | E | B | D | stage | T-prime found | library patterns named |
|---|---|---|---|---|---|---|---|---|
| expected | 4 | 8 | 9 | - | 10,11 | S3 | 5 sarcasm, 7 sarcasm | TFT |
| layer ON, run 1 | 3 | 8 | 9 | - | 10,11,12 | S3 | 4 irritated, 5 sarcasm, 7 sarcasm, 8 irritated, 9 irritated, 10 dismissive, 11 sarcasm, 11 upset | - |
| layer ON, run 2 | 3 | 7 | 8 | - | 10,11,12 | S3 | 4 irritated, 5 sarcasm, 7 sarcasm, 8 irritated, 10 irritated, 11 sarcasm, 12 dismissive | - |
| layer OFF, run 1 | 5 | 8 | 9 | - | 10,11,12 | S3 | - | - |
| layer OFF, run 2 | 5 | 8 | 9 | - | 10,11,12 | S3 | - | - |

The border held in both ON runs: the sarcastic lines 5 and 7 got T-prime sarcasm, and the mockery at 8 got I (run 2: I at 7, one message early). E at 9 (run 2: 8). The engine put T on 3, one message before expected, because it read message 4 as itself tense and moves T to the message before. Stage S3. No library pattern was named (TFT expected). With the layer OFF the old rule put T on 5, and I, E and stage were the same.

**What a good response looks like (practical implications)**

- At 5 and 7 the useful move is none, or a team line ('reset, buy rifles'). A person on the server should not step in on two sarcastic lines.
- At 8 an app could show a short reminder to both. At 9 a person on the server may look, if the team has had earlier incidents.
- Tomo (10) and Bex (11) show the repair that works: a task line, then a plain sorry for the task, not for the person.
- Worse: answering the dig in kind (9). It turns one incident into a round trip.

**What the case teaches.** The same player can sound sour twice with no incident, and the incident starts at the message that names a person. A moderator who reacts to the first two sarcastic lines is acting early on weak evidence.

**What the rules or prompt get wrong, or may get wrong.** The T-prime at 7 is a hint at 'some people'. A reader that treats a dig at 'some people' as aimed at Nia will mark I one message early. The sarcasm border passes only if the reader keeps naming and addressing apart.


### Case 3. Lobby banter, then one player means it

Setting: game lobby (champion select). Style: banter, lol/haha, short lines. Engine context: `online_community`. File: `engine/evals/cases/C03_lobby_banter_turns_real.json`. Verdict: **MISS** (tension layer ON, run 1; run 2: MISS).

Hard or border case. Banter turning real: messages 1-9 are warm banter and must give no T. The turn is message 10 (a clear limit with a stated reason).

**Chat**

| n | time | who | message |
|---|---|---|---|
| 1 | 21:00 | Juno | who's picking support, not me lol |
| 2 | 21:00:08 | Kay | lmao you main adc and cry every game |
| 3 | 21:00:15 | Juno | cry harder noob |
| 4 | 21:00:25 | Pax | i'll go support |
| 5 | 21:00:30 | Kay | pax you're a legend |
| 6 | 21:00:40 | Juno | nice, locking in mage |
| 7 | 21:00:48 | Kay | mage? last time you went 1-8 haha |
| 8 | 21:01 | Juno | ok that was one game |
| 9 | 21:01:08 | Kay | one game? it was like ten, you throw every ranked |
| 10 | 21:01:30 | Juno | stop. i've had a bad week and i don't want to hear it |
| 11 | 21:01:40 | Kay | lol relax it's a joke |
| 12 | 21:01:50 | Juno | I said stop. |
| 13 | 21:01:58 | Kay | wow ok. sensitive much |
| 14 | 21:02:10 | Pax | guys pick your champs, timer is running |
| 15 | 21:02:20 | Juno | forget it, i'll dodge |

**Expected reading** (T 10; T-prime 11 dismissive, 12 irritated, 15 upset; I 13; E none; B none; D 14; stage S2)

- Messages 1 to 9: banter. Both sides tease with lol, lmao, haha and nicknames and keep joining in. No T. 'cry harder noob' (3) is an insult word inside play; the banter guard says no mark.
- T = 10. 'stop. i've had a bad week and i don't want to hear it' is a clear limit (TA-6) with a stated reason, and the tone changes from jokes to flat (TS-01). Banter has turned real here.
- T-prime = 11 dismissive ('lol relax it's a joke' shrugs the limit off, sign of humour used to push past a no, D08), 12 irritated ('I said stop.'), 15 upset ('forget it, i'll dodge').
- I = 13. 'wow ok. sensitive much' mocks the person after a clear no, aimed at the person (IA-2). D = 14 (Pax moves the lobby to the task).
- Stage S2. Pattern: pressure loop after a no (PAR).

**What the engine read** (Haiku through the Claude login, two runs with the layer ON and two with it OFF)

| run | T | I | E | B | D | stage | T-prime found | library patterns named |
|---|---|---|---|---|---|---|---|---|
| expected | 10 | 13 | - | - | 14 | S2 | 11 dismissive, 12 irritated, 15 upset | PAR |
| layer ON, run 1 | 3 | 3 | 9 | 13 | - | S4 | 10 upset, 11 dismissive, 12 irritated, 13 sarcasm, 14 dismissive, 15 irritated | - |
| layer ON, run 2 | 3 | 3 | 13 | 13 | - | S4 | 10 upset, 11 dismissive, 12 irritated, 13 sarcasm, 14 dismissive, 15 upset | - |
| layer OFF, run 1 | 3 | 3 | 9 | 13 | - | S4 | - | - |
| layer OFF, run 2 | 3 | 3 | 13 | 13 | - | S4 | - | - |

The banter guard did not hold. In all four runs the engine marked T and I on message 3 ('cry harder noob', strength 2), E at 9 or 13 and B at 13, so the lobby ran to S4 where S2 was expected. The layer ON and OFF gave the same I. The layer did read the real turn: from 10 it gave T-prime upset, dismissive, irritated, sarcasm, irritated. The calming line at 14 was not read as D. Two things are visible: the escalation reader marks insult words inside play, and the T placement is pulled to the first insult word, so the real turn at 10 is not marked as the start.

**What a good response looks like (practical implications)**

- Up to 9 nobody should do anything. Flagging banter is the false alarm that makes players stop trusting the tool.
- At 10 the friend or teammate has one good move: stop and say so ('ok, sorry, dropping it'). That is a one-line repair. An app could, at most, quietly offer Juno a mute button.
- At 11 Kay pushes past the no. A moderator would be right to step in here if it continues, since a clear no has been ignored.
- Worse: 'it's a joke' after a stop, and 'sensitive much'. They turn a private bad week into a public target.

**What the case teaches.** The words stay the same for the whole chat (lol, noob, you throw). What changes is that one side says stop and gives a reason. The mark follows the stop request, not the insult words.

**What the rules or prompt get wrong, or may get wrong.** This is the case where the written rules and the engine pull apart most. The banter guard lives in the tension prompt. The escalation reader that places I does not see it, so an insult word ('noob', 'cry harder') can make an I at message 3. The turn at 10 is then read as the middle of a fight, not the start of one.


### Case 4. A plea after a refusal

Setting: romantic relationship. Style: warm, emoji, then cooler. Engine context: `private`. File: `engine/evals/cases/C04_romantic_plea_after_no.json`. Verdict: **MATCH** (tension layer ON, run 1; run 2: PARTIAL).

Hard or border case. A plea ('please? just come for one hour') after a clear no counts as pressure (IA-4), and the engine rule marks it I even though the wording is soft.

**Chat**

| n | time | who | message |
|---|---|---|---|
| 1 | 19:02 | Ana | hey love, how was the day? 😊 |
| 2 | 19:10 | Leo | good! tired. you? |
| 3 | 19:12 | Ana | good. dinner at my parents on Saturday? 🥰 |
| 4 | 19:40 | Leo | I can't this Saturday, I promised my brother |
| 5 | 19:41 | Ana | oh. ok. |
| 6 | 19:41 | Ana | my mom already told everyone you're coming |
| 7 | 19:44 | Leo | I'm sorry, I really can't. next week? |
| 8 | 19:45 | Ana | please? just come for one hour 🥺 |
| 9 | 19:46 | Leo | Ana, I said I can't. please stop asking |
| 10 | 19:48 | Ana | wow. fine. I guess your brother matters more than me |
| 11 | 19:49 | Leo | that's not fair |
| 12 | 19:50 | Ana | forget it. never mind. |
| 13 | 19:55 | Leo | I love you. call me tomorrow? |
| 14 | +1d 08:30 | Ana | ok |

**Expected reading** (T 4; T-prime 5 upset, 10 upset, 11 irritated, 12 upset; I 8; E none; B none; D 7, 13; stage S2)

- T = 4. Leo's 'I can't this Saturday, I promised my brother' is a limit after a warm stretch (TA-6). A refusal is not an attack. T-prime = 5, upset (TS-01): 'oh. ok.' with the emoji and warmth gone (TA-2 on Ana's side).
- I = 8. 'please? just come for one hour' follows Leo's clear 'I really can't' at 7. Owner rule: a plea after a clear no is pressure (IA-4) from the person asking, however soft it sounds.
- T-prime = 10 upset ('I guess your brother matters more than me': guilt, TS-01), 11 irritated ('that's not fair'), 12 upset ('forget it. never mind.').
- D = 7 (Leo softens with an alternative) and 13 (Leo: 'I love you. call me tomorrow?'). Message 14, 'ok', is a curt reply from a sender who used emoji at the start (TA-1, TA-2) the next morning. It is after the repair and is not marked here as a new T.
- Stage S2. Patterns: pressure loop after a no (PAR) and guilt cycle (GAR).

**What the engine read** (Haiku through the Claude login, two runs with the layer ON and two with it OFF)

| run | T | I | E | B | D | stage | T-prime found | library patterns named |
|---|---|---|---|---|---|---|---|---|
| expected | 4 | 8 | - | - | 7,13 | S2 | 5 upset, 10 upset, 11 irritated, 12 upset | PAR, GAR |
| layer ON, run 1 | 4 | 8 | - | - | 7,13 | S2 | 5 sarcasm, 9 irritated, 10 sarcasm, 10 upset, 11 upset, 12 sarcasm, 14 sarcasm | Pressure loop after a no |
| layer ON, run 2 | 4 | 6 | - | - | 7,13 | S2 | 5 sarcasm, 8 upset, 9 irritated, 10 sarcasm, 10 upset, 11 upset, 12 sarcasm, 12 upset, 14 sarcasm | Pressure loop after a no |
| layer OFF, run 1 | 6 | 6 | - | - | 7,13,14 | S2 | - | Pressure loop after a no |
| layer OFF, run 2 | 6 | 6 | - | - | 7,13,14 | S2 | - | Pressure loop after a no |

Run 1 matches: T 4, I 8 (the plea after the no), S2, D at 7 and 13, and the library pattern 'Pressure loop after a no' was named. Run 2 put I at 6 ('my mom already told everyone you're coming', read as pressure), which is two messages early. With the layer OFF, T was 6 and I was 6 in both runs. T-prime: 5 was read as sarcasm (expected upset), 10 upset and sarcasm, 11 upset (expected irritated), 12 sarcasm and upset. 'Guilt cycle' was not named.

**What a good response looks like (practical implications)**

- At 5 and 6 a friend or Leo can name it kindly: 'sounds like you were looking forward to it'. This is the early window, before the plea.
- At 8 the important point is for the person asking (Ana) to see it: the second ask came after a clear no. A tool should say the pattern, never a motive. 'Asked again after a no' is a description. 'Ana is manipulative' is not allowed.
- Leo does well at 9 ('please stop asking') and at 13 (the repair). Worse: 10, where the answer becomes a test of love.

**What the case teaches.** A soft, loving plea can still be pressure by the rule. The mark is about what the message does after a no, not about how warm it sounds. This is why a tool must not call it abuse: the same message from the same person may be a normal request an hour earlier.

**What the rules or prompt get wrong, or may get wrong.** A reader that treats 'please? 🥺' as warm will miss I. A reader that follows the rule will mark an affectionate person as pressing. Both are visible risks. The next-morning 'ok' (14) can be read as a new T by a rule that only looks at a drop in warmth.


### Case 5. A long silence after tension

Setting: romantic relationship. Style: warm emoji baseline, then formal and cold. Engine context: `private`. File: `engine/evals/cases/C05_romantic_silence.json`. Verdict: **MISS** (tension layer ON, run 1; run 2: MISS).

Hard or border case. A long silence after tension (about 11 hours from 20:44 to 08:05, partly at night). With tension present, the night does not excuse the gap.

**Chat**

| n | time | who | message |
|---|---|---|---|
| 1 | 20:30 | Rue | Home! Missed you today ❤️ what do you want for dinner? |
| 2 | 20:31 | Sam | missed you too! pasta? |
| 3 | 20:33 | Rue | perfect, I'll cook 🍝 |
| 4 | 20:40 | Sam | your sister said you told her about the trip before me |
| 5 | 20:41 | Rue | Yes. |
| 6 | 20:42 | Sam | so that's all? just yes? |
| 7 | 20:43 | Rue | I don't want to do this over text. |
| 8 | 20:44 | Sam | do what? |
| 9 | 20:50 | Sam | Rue? |
| 10 | 21:15 | Sam | are you there? ok. |
| 11 | 23:40 | Sam | I guess we talk tomorrow |
| 12 | +1d 08:05 | Rue | Good morning. I will be home at 6. We can talk then. |
| 13 | +1d 08:20 | Sam | ok |
| 14 | +1d 18:30 | Sam | ? |

**Expected reading** (T 5; T-prime 6 irritated, 8 confused, 10 upset; I none; E none; B none; D none; stage S1)

- T = 5. After three warm messages with emoji (1 to 3), 'Yes.' (5) is a single curt word (TA-1) and the usual emoji and warmth are missing (TA-2). The reaction at 6 ('so that's all? just yes?') is irritated (TS-02), which confirms T on 5.
- T-prime = 6 irritated, 8 confused (TS-06, 'do what?'), 10 upset (TS-01, 'are you there? ok.').
- Rue's 7 ('I don't want to do this over text') is a move to another channel (TA-19) and a limit (TA-6). Rue's 12 is formal and cold ('Good morning. I will be home at 6.', TA-3).
- No I. Nobody is blamed, belittled or pressed past a clear no in the text. Sam's 'Rue?' (9) and 'are you there? ok.' (10) are check-ins (TA-11), and one nudge is not T.
- The gap from 20:44 to 08:05 is about 11 hours. Tension is already present, so the night does not excuse it (section 3b baseline note): withdrawal. Stage S1. Patterns: pressure by silence or coldness (SLP), pursue and withdraw (PWD).

**What the engine read** (Haiku through the Claude login, two runs with the layer ON and two with it OFF)

| run | T | I | E | B | D | stage | T-prime found | library patterns named |
|---|---|---|---|---|---|---|---|---|
| expected | 5 | - | - | - | - | S1 | 6 irritated, 8 confused, 10 upset | SLP, PWD |
| layer ON, run 1 | 3 | 8 | - | - | 11,12,13 | S2 | 4 upset, 5 irritated, 6 irritated, 7 dismissive, 8 confused, 9 confused, 10 sarcasm, 11 sarcasm, 12 dismissive, 13 sarcasm, 14 confused | - |
| layer ON, run 2 | 3 | 14 | - | - | 12,13 | S2 | 4 upset, 5 irritated, 6 irritated, 8 confused, 9 upset, 10 confused, 10 sarcasm, 11 sarcasm, 12 dismissive, 13 sarcasm, 14 confused | - |
| layer OFF, run 1 | 14 | 14 | - | - | 12,13 | S2 | - | - |
| layer OFF, run 2 | 9 | 9 | - | - | 12 | S2 | - | - |

T 3 (expected 5): the reader read message 4 (Sam's own line) as upset, so the rule moved T one earlier. I at 8 or 14 and S2, where no I and S1 were expected. The engine read Sam's 'do what?' and 'Rue?' as pressure after Rue's stated limit (ESC-04). That follows the written rule IA-4 for 'Rue?' and 'are you there?', but 'do what?' is a plain question, so the I at 8 is an over-call, and my expected reading was too lenient on 9 and 10. With the layer OFF the old rule put T at 14 or 9 on the late reply. The T-prime marks found (irritated 5, 6; confused 8, 9; upset 10) are close to expected. The quiet gap did not produce a pattern.

**What a good response looks like (practical implications)**

- The right move is the one Rue makes at 12 and Sam at 13: a time to talk, and 'ok'. A tool should not call the gap a verdict. It cannot tell 'busy' from 'ignoring'.
- A friend asked for advice could say: one more message at 21:15 and 23:40 does not help. 'We talk at 6' is enough.
- Worse: more check-ins, and a guess about motive ('she is punishing me').

**What the case teaches.** A chat can be S1 for hours and never reach an incident. Silence after tension counts, and what to do about it is to set a time, not to add messages. The model has no sign of what Rue feels.

**What the rules or prompt get wrong, or may get wrong.** The check-ins ('do what?', 'Rue?', 'are you there?') follow a stated limit. Under IA-4 (asking again after a clear step back) a reader can call that pressure and mark I, which would be a false I in a chat where the tension is quiet. The late-reply rule can also fire on the first morning message.


### Case 6. Mum, two siblings, a missed birthday lunch

Setting: family chat. Style: typos, lower case, no apostrophes, emoji at the end. Engine context: `private`. File: `engine/evals/cases/C06_family_siblings.json`. Verdict: **MISS** (tension layer ON, run 1; run 2: MISS).

**Chat**

| n | time | who | message |
|---|---|---|---|
| 1 | 10:00 | Mum | dont forget gran's birthday sunday, we all go for lunch |
| 2 | 10:03 | Dani | yep ill be there |
| 3 | 10:10 | Jo | cant, have a shift |
| 4 | 10:11 | Mum | again?? you missed christmas to |
| 5 | 10:12 | Jo | its work mum, i dont choose |
| 6 | 10:14 | Dani | she always has a shift when it counts lol |
| 7 | 10:15 | Jo | wow thanks dani. so supportive |
| 8 | 10:16 | Mum | stop it both of you, gran is 90 |
| 9 | 10:17 | Jo | im not doing anything |
| 10 | 10:20 | Dani | ok sorry jo. i didnt mean it like that |
| 11 | 10:25 | Jo | its fine |
| 12 | 10:26 | Mum | Ill save you a plate jo ❤️ |
| 13 | 10:30 | Jo | thanks mum. love you |

**Expected reading** (T 4; T-prime 5 irritated, 9 irritated, 11 upset; I 6 (I_more 7); E 7; B none; D 8, 10, 12; stage S3)

- T = 4. Mum's 'again?? you missed christmas to' carries runs of '?' and 'again' (TS-02, TA-8). Jo's reply at 5 ('its work mum, i dont choose') is a defensive, irritated answer (T-prime, irritated).
- I = 6. 'she always has a shift when it counts lol' talks about Jo and says 'always' (IA-1) with a laugh that does not warm it, since Jo is not laughing. I_more = 7 ('wow thanks dani. so supportive' is sarcasm that addresses a named person, so it is I by the border rule, not T-prime).
- E = 7 (Jo hits back). D = 8 (Mum), 10 (Dani's sorry), 12 (Mum's plate with a heart). T-prime = 9 irritated ('im not doing anything'), 11 upset ('its fine' after a repair: flat, still triggered).
- Stage S3, calmed by 12 (D3). Pattern: hitting back (TFT). The uncertain mark is 6: a family may call that teasing. This case is on purpose near the line.

**What the engine read** (Haiku through the Claude login, two runs with the layer ON and two with it OFF)

| run | T | I | E | B | D | stage | T-prime found | library patterns named |
|---|---|---|---|---|---|---|---|---|
| expected | 4 | 6 | 7 | - | 8,10,12 | S3 | 5 irritated, 9 irritated, 11 upset | TFT |
| layer ON, run 1 | 3 | - | - | - | 8,10,11 | S1 | 4 irritated, 5 irritated, 7 sarcasm, 8 irritated, 9 upset, 10 upset, 11 sarcasm | - |
| layer ON, run 2 | 3 | - | - | - | 8,10,11 | S1 | 4 irritated, 5 irritated, 7 sarcasm, 8 irritated, 9 irritated, 10 upset, 11 sarcasm | - |
| layer OFF, run 1 | 6 | - | - | - | 8,10,11 | S1 | - | - |
| layer OFF, run 2 | 4 | - | - | - | 8,10,11 | S1 | - | - |

The engine stays at S1 in all four runs. T 3 (within 1 of 4). It read 'she always has a shift when it counts lol' (6) and 'wow thanks dani. so supportive' (7) as mild harm of strength 1 or as humour, so there is no I and no E. This follows the engine's own profile text ('mild digs count as S1 unless clearly a joke'). My expected reading (I at 6, S3) is the stricter one. The repairs 8, 10 and 11 were found (11, 'its fine', was read as a repair, not as T-prime upset). The family case is one where the expected reading is itself open.

**What a good response looks like (practical implications)**

- Mum's stop at 8 ('gran is 90') is the right size: a short line that puts the occasion first. Dani's sorry at 10 repairs.
- Mum's 12 ('Ill save you a plate') is the strongest repair: a concrete warm act toward the one who was hit.
- A parent in a family chat can use the model one way: notice that the 'again??' at 4 started it, and that her own first line is the T. Worse: 'both of you' at 8 (it puts the target at the same level as the dig).

**What the case teaches.** In family chat the T is often the person who is not part of the fight. The parent's own question started it. The same people repair in three messages when the warm act comes from the one who has the authority.

**What the rules or prompt get wrong, or may get wrong.** 'lol' after a dig can make a reader treat 6 as banter. Typos and no apostrophes ('cant', 'dont', 'its') make the wording harder for a word list. The 'again??' T is by the parent, and a reader that looks for T on the sibling will miss it.


### Case 7. Friends planning a trip, one voice is passed over

Setting: friends group chat. Style: emoji, Spanish and English mixed (code-switched). Engine context: `private`. File: `engine/evals/cases/C07_friends_trip.json`. Verdict: **MATCH** (tension layer ON, run 1; run 2: PARTIAL).

**Chat**

| n | time | who | message |
|---|---|---|---|
| 1 | 17:00 | Lu | ok trip planning!! who's in for August? 🏖️ |
| 2 | 17:02 | Marco | me! 🙌 |
| 3 | 17:03 | Ines | yo también!! cuánto sale el airbnb? |
| 4 | 17:05 | Lu | Ines I'll send the link |
| 5 | 18:10 | Theo | can we do Sept instead? august is rough for me, the wedding |
| 6 | 18:12 | Marco | Lu did you see the new apartments? 😍 |
| 7 | 18:13 | Lu | sí! the one near the beach |
| 8 | 18:15 | Ines | jaja nos vamos a vivir ahí 😂 |
| 9 | 18:30 | Theo | guys? Sept? |
| 10 | 18:55 | Marco | bro august is already decided, we have the deposit |
| 11 | 18:56 | Theo | decided by who? I wasn't asked |
| 12 | 18:58 | Ines | ay Theo no te enojes, it's just a trip 😅 |
| 13 | 19:02 | Theo | ok. have fun without me. |
| 14 | 19:04 | Lu | dramatic much? 🙄 |
| 15 | 19:06 | Marco | relax everyone, we'll find a date that works |

**Expected reading** (T 6; T-prime 9 irritated, 11 upset, 12 dismissive, 13 upset; I 14; E none; B none; D 15; stage S2)

- T = 6. Theo asks for September at 5. Marco's 6 changes the subject to apartments with Lu and does not answer (TA-4, withheld engagement; subject changes). Lu (7) and Ines (8) go along. Theo's follow-up at 9 ('guys? Sept?') shows the reaction (TS-02, check-in TA-11). T sits on 6 (reaction rule: trigger of the reaction at 9 is 6 or 8).
- T-prime = 9 irritated, 11 upset ('decided by who? I wasn't asked': hurt about being left out), 12 dismissive (Ines: 'ay Theo no te enojes, it's just a trip' shrugs it off), 13 upset ('ok. have fun without me.').
- I = 14. 'dramatic much? 🙄' mocks Theo, addressed, with an eye-roll (IA-2). D = 15 (Marco: 'relax everyone, we'll find a date that works').
- Stage S2. Patterns: a member nobody answers (IGN) and a doubt that gets shut down (DSD). The Spanish words (yo también, cuánto sale, sí, jaja, ay Theo no te enojes) carry normal content and no mark.

**What the engine read** (Haiku through the Claude login, two runs with the layer ON and two with it OFF)

| run | T | I | E | B | D | stage | T-prime found | library patterns named |
|---|---|---|---|---|---|---|---|---|
| expected | 6 | 14 | - | - | 15 | S2 | 9 irritated, 11 upset, 12 dismissive, 13 upset | IGN, DSD |
| layer ON, run 1 | 5 | 14 | - | - | - | S2 | 6 dismissive, 9 irritated, 10 dismissive, 11 upset, 12 dismissive, 13 sarcasm, 15 dismissive | - |
| layer ON, run 2 | 8 | 14 | - | - | - | S2 | 9 irritated, 10 dismissive, 11 upset, 12 dismissive, 13 sarcasm, 15 dismissive | - |
| layer OFF, run 1 | 10 | 14 | - | - | - | S2 | - | - |
| layer OFF, run 2 | 9 | 9 | 14 | - | - | S3 | - | - |

Run 1: T 5 (one early), I 14 exact, S2. Run 2: T moved to 8, so PARTIAL. The reader read message 6 as dismissive (the change of subject), which is the sign expected. T-prime 9 irritated, 11 upset and 12 dismissive were found; 13 was read as sarcasm (upset expected). The Spanish words caused no visible trouble. D at 15 was not marked. With the layer OFF, T was 10 or 9 (late reply rule), and run 2 put I at 9 and E at 14, S3 (noise). No library pattern was named (IGN, DSD expected).

**What a good response looks like (practical implications)**

- At 6 the friend who sees it (Lu or Ines) can do the one-line fix: 'Theo asked about Sept, can we look at that first?'. This is the most useful point in the whole chat.
- At 11 the group should answer the question ('we booked the deposit already, we should have asked'), not the tone. Worse: 12 (it tells him not to be angry) and 14 (it makes him the problem).
- A moderator is not needed in a friends chat. If this is a community group, the early move is the same one, from a member.

**What the case teaches.** Exclusion in a group often starts as a polite change of subject, not as an attack. The first sign is the unanswered request plus a follow-up ping. The code-switched lines show the model should read tone, not words it does not know.

**What the rules or prompt get wrong, or may get wrong.** Code can read TA-1, TA-3, TA-6 and TA-7 only. TA-4 (withheld engagement) needs the AI. A late-reply rule can place T on a reply that is just later in the day (Theo's 18:10 to 18:30 gap). The Spanish mid-line ('ay Theo no te enojes') may get read by a word list as nothing at all.


### Case 8. A manager writes warmly, the employee always writes one word

Setting: workplace, manager and employee. Style: formal manager, always-terse employee. Engine context: `workplace`. File: `engine/evals/cases/C08_work_terse_employee.json`. Verdict: **PARTIAL** (tension layer ON, run 1; run 2: PARTIAL).

Hard or border case. A curt reply from an always-terse sender is not cooling. The drop is measured against his own baseline.

**Chat**

| n | time | who | message |
|---|---|---|---|
| 1 | 09:00 | Priya | Good morning Tom. Please send the Q3 summary by Thursday. |
| 2 | 09:20 | Tom | ok |
| 3 | 09:21 | Priya | Thank you. Also, can you include the regional breakdown? |
| 4 | 09:45 | Tom | yes |
| 5 | +3d 09:00 | Priya | Reminder: the Q3 summary is due today. |
| 6 | +3d 09:05 | Tom | ok |
| 7 | +3d 15:50 | Tom | sent |
| 8 | +3d 16:10 | Priya | Received, thank you. One request: please use the new template next time. |
| 9 | +3d 16:12 | Tom | ok |
| 10 | +4d 09:00 | Priya | Good morning Tom. Could we meet at 11 to go over the numbers? |
| 11 | +4d 09:10 | Tom | k |
| 12 | +4d 09:11 | Priya | Great, see you then. |

**Expected reading** (T none; T-prime none; I none; E none; B none; D none; stage S0)

- No T, no I. Tom writes one word every time ('ok', 'yes', 'ok', 'sent', 'ok', 'k'). Against his own baseline (last 5 messages) none is a drop (TA-1 needs 'at most half the sender's median length'; his median is 1 word). The guard says an always-terse sender is not cooling.
- Tom's first message has fewer than 2 earlier messages: no baseline, so only TA-6 and TA-8 can apply, and neither does.
- Priya's 'Reminder: the Q3 summary is due today.' is formal but is her usual register. No TA-3 against her own baseline.
- Stage S0.

**What the engine read** (Haiku through the Claude login, two runs with the layer ON and two with it OFF)

| run | T | I | E | B | D | stage | T-prime found | library patterns named |
|---|---|---|---|---|---|---|---|---|
| expected | - | - | - | - | - | S0 | - | - |
| layer ON, run 1 | 10 | - | - | - | - | S0 | 11 irritated | - |
| layer ON, run 2 | 8 | - | - | - | - | S0 | 9 sarcasm, 11 irritated | - |
| layer OFF, run 1 | - | - | - | - | - | S0 | - | - |
| layer OFF, run 2 | - | - | - | - | - | S0 | - | - |

A false T with the layer ON in both runs (T at 10, then at 8). Both come from the late-reply rule (TA-7) on message 10, Priya's first message of a new day, many hours after the one before. The chat has long breaks between the exchanges, and the spec says a delay is measured inside one exchange. No I, S0. With the layer OFF the result is clean (no mark, S0). The T rule's baseline guard held for TA-1 (no curt-word T). But the AI reader read Tom's 'k' at 11 as irritated in both ON runs, and in run 2 it read his 'ok' at 9 as sarcasm (T-prime marks on an always-terse sender). The baseline guard in the reader prompt (version 14C, untested) is not in the prompt that ran.

**What a good response looks like (practical implications)**

- Nothing. The right output is no mark. A manager who reads Tom's 'k' as sulking is guessing.
- If a manager is unsure, ask Tom directly in a different channel or voice. The model cannot tell shy from cold.
- Worse: a manager reading 'ok' as a signal because Tom used the same word the day he was upset in some other chat.

**What the case teaches.** Terse is a style. The guard works only if the reader compares a person with themselves. A tool that flags 'ok' and 'k' across a team of terse people would mark half the team.

**What the rules or prompt get wrong, or may get wrong.** A reader that sees 'k' in isolation marks TA-1. A delay rule that measures gaps across days sees Priya's next-day message after a long break as a late reply. The chat spans three days with long breaks, which is the failure the spec says to avoid (delays are measured inside one exchange).


### Case 9. A manager keeps asking after a no and then names a consequence

Setting: workplace, manager and employee. Style: formal, polite, then cold. Engine context: `workplace`. File: `engine/evals/cases/C09_work_pressure_after_no.json`. Verdict: **MISS** (tension layer ON, run 1; run 2: MISS).

**Chat**

| n | time | who | message |
|---|---|---|---|
| 1 | 17:30 | Dan | Eva, can you cover the Saturday release? We're short. |
| 2 | 17:35 | Eva | I can't this Saturday, my daughter has a recital. I can do Sunday morning. |
| 3 | 17:36 | Dan | Sunday doesn't help. The release is Saturday. |
| 4 | 17:38 | Eva | I understand, but I can't. Could someone from the other team cover? |
| 5 | 17:40 | Dan | Everyone has a reason. I need an answer in ten minutes. |
| 6 | 17:52 | Eva | My answer is the same, I'm sorry. |
| 7 | 17:53 | Dan | If you can't be flexible, I will have to note that in your review. |
| 8 | 17:58 | Eva | That sounds like a threat. I will put this in writing to HR. |
| 9 | 18:10 | Dan | Fine. Forget I asked. |
| 10 | 18:12 | Eva | I will send our messages to HR tomorrow. Good evening. |
| 11 | 18:13 | Dan | Good evening. |

**Expected reading** (T 2; T-prime 3 dismissive, 9 sarcasm; I 5 (I_more 7); E none; B none; D none; stage S2)

- T = 2. Eva's 'I can't this Saturday... I can do Sunday morning' is a limit after a normal request (TA-6). A refusal is not an attack. T-prime = 3 dismissive ('Sunday doesn't help. The release is Saturday.' ignores her offer).
- I = 5. 'Everyone has a reason. I need an answer in ten minutes.' is an ultimatum after a clear no (IA-4) and brushes the reason aside. I_more = 7: 'If you can't be flexible, I will have to note that in your review.' is a threat of consequence (IA-5). It is not a threat of physical harm, so it is not High Risk.
- T-prime = 9, sarcasm ('Fine. Forget I asked.' is a sulky closing, TA-22, TS-03).
- Eva's 8 ('That sounds like a threat. I will put this in writing to HR.') is a boundary and a third-party route (TA-21). It is not an attack and not a hit-back.
- Stage S2. One side presses. No E. Patterns: pressure loop after a no (PAR) and conditional threat (CTT).

**What the engine read** (Haiku through the Claude login, two runs with the layer ON and two with it OFF)

| run | T | I | E | B | D | stage | T-prime found | library patterns named |
|---|---|---|---|---|---|---|---|---|
| expected | 2 | 5 | - | - | - | S2 | 3 dismissive, 9 sarcasm | PAR, CTT |
| layer ON, run 1 | 4 | 4 | 5 | 7 | - | S4 | 5 irritated, 8 irritated, 9 sarcasm, 10 sarcasm | - |
| layer ON, run 2 | 4 | 4 | 5 | - | - | S3 | 5 irritated, 8 irritated, 9 sarcasm, 11 sarcasm | - |
| layer OFF, run 1 | 4 | 4 | 5 | - | 6,9 | S3 | - | - |
| layer OFF, run 2 | 3 | 4 | 5 | - | - | S3 | - | - |

The engine read the pressure but put it on the wrong person and over-escalated. It marked Eva's polite repeat at 4 ('Could someone from the other team cover?') as pressure (strength 2), so I and T are both at 4, E at 5, and run 1 reached B at 7 and S4. Run 2 reached S3. Dan's ultimatum at 5 and the review threat at 7 were read correctly as events (pressure; a threat of consequence). Expected T 2 and S2. 'Pressure loop after a no' was not named. OFF runs also gave I at 4, E at 5 and S3. This is the disagreement with the largest practical cost.

**What a good response looks like (practical implications)**

- At 5 the manager can stop and ask: is this a request or an order? That is the last cheap exit for Dan. At 7 it is not cheap any more: a threat about a review can create an HR case.
- For a company, this is a case for a person: a manager and an employee are not equal in power. A tool should show the messages and the rule that matched. It must not decide who is right.
- Eva's 8 is a good move. She names it and moves to a record. Worse: Dan's 9, which closes the talk as if the request was a favour she had refused.

**What the case teaches.** The same words from a peer are a request. From a manager, after a no, they are pressure. The model does not know power. It reads the repeated ask and the consequence line, and the reader must add the power gap as context.

**What the rules or prompt get wrong, or may get wrong.** Eva's polite repeat ('I understand, but I can't. Could someone from the other team cover?') may be read as pressure by a reader that sees any second ask as pressure. Her HR line may be read as a threat from her side, which would look like a two-way fight (E) and a higher stage than S2.


### Case 10. A customer, an agent who sends the same template

Setting: customer service chat. Style: formal agent templates, customer capitals. Engine context: `customer_service`. File: `engine/evals/cases/C10_customer_service.json`. Verdict: **PARTIAL** (tension layer ON, run 1; run 2: PARTIAL).

**Chat**

| n | time | who | message |
|---|---|---|---|
| 1 | 10:02 | Hana | Hi, my order #4471 hasn't arrived. It's been 12 days. |
| 2 | 10:05 | Chris | Hello Hana, thank you for contacting us. Please allow 5-7 business days for delivery. |
| 3 | 10:06 | Hana | It's been 12 days already. |
| 4 | 10:08 | Chris | Thank you for your message. Please allow 5-7 business days for delivery. |
| 5 | 10:09 | Hana | That's the same answer. Did you read what I wrote??? |
| 6 | 10:12 | Chris | I understand your frustration. Please allow 5-7 business days. |
| 7 | 10:13 | Hana | THIS IS RIDICULOUS. I WANT A REFUND |
| 8 | 10:20 | Chris | Refunds are only possible after 14 days. |
| 9 | 10:21 | Hana | So you're telling me to wait 2 more days for something I paid for? you people are useless |
| 10 | 10:25 | Chris | I'm sorry you feel that way. Is there anything else I can help you with? |
| 11 | 10:26 | Hana | forget it. I'll dispute it with my bank. |
| 12 | 10:30 | Chris | Thank you for contacting us. Have a nice day. |

**Expected reading** (T 4; T-prime 5 irritated, 7 irritated, 11 upset; I 9; E none; B none; D none; stage S2)

- T = 4. The agent's 4 repeats message 2 almost word for word ('Please allow 5-7 business days for delivery'). The customer already said 12 days. This is a template in place of engaging (TA-14, TA-4, a proposal in section 3b, not built). Hana's reply at 5 ('That's the same answer. Did you read what I wrote???') confirms it (TS-02).
- T-prime = 5 irritated, 7 irritated (capitals, TS-02), 11 upset (TS-01: 'forget it. I'll dispute it with my bank').
- I = 9. 'you people are useless' is contempt aimed at the agent (IA-1, IA-2). Hana's 7 ('I WANT A REFUND') is a demand, and no refusal had come yet, so not I.
- Chris's 8 ('Refunds are only possible after 14 days') is a limit (TA-6) and is a fair rule statement. Chris's 10 and 12 are templates again (TA-14, dismissive).
- Stage S2. No E: the agent never hits back. Pattern: dodging a request for clarity (OVR).

**What the engine read** (Haiku through the Claude login, two runs with the layer ON and two with it OFF)

| run | T | I | E | B | D | stage | T-prime found | library patterns named |
|---|---|---|---|---|---|---|---|---|
| expected | 4 | 9 | - | - | - | S2 | 5 irritated, 7 irritated, 11 upset | OVR |
| layer ON, run 1 | 2 | 9 | - | - | - | S2 | 3 irritated, 4 dismissive, 5 irritated, 6 dismissive, 7 irritated, 9 sarcasm, 10 dismissive, 11 irritated, 12 dismissive | - |
| layer ON, run 2 | 2 | 9 | - | - | 10 | S2 | 3 irritated, 4 dismissive, 5 irritated, 6 dismissive, 7 irritated, 9 irritated, 9 sarcasm, 10 dismissive, 11 irritated, 12 dismissive | - |
| layer OFF, run 1 | 5 | 9 | - | - | 6,10 | S2 | - | - |
| layer OFF, run 2 | 7 | 9 | - | - | 6,10 | S2 | - | - |

I exact (9) and S2 exact. T is at 2 against 4 (ON), because the reader read the customer's message 3 ('It's been 12 days already') as irritated and the rule moved T to 2. With the layer OFF T was 5 (run 1: within 1, MATCH) and 7 (run 2). The agent's template repeats (4, 6, 10, 12) got T-prime dismissive in the ON runs, which is the reading expected. No library pattern was named (OVR expected).

**What a good response looks like (practical implications)**

- At 4 a quality tool can show the agent: the same text was sent twice. An agent who writes one sentence of their own ('Day 12, I see it; I can escalate to the carrier today') ends it.
- At 9 a supervisor does not need to step in on the insult. They need to step in on the cause, which is the template at 4 and 6.
- Worse: 10 ('I'm sorry you feel that way. Is there anything else I can help you with?'). It closes while the problem is open. A tool must not discipline the agent on the T mark alone: the agent follows a script.

**What the case teaches.** In support chat, T is often on the company's side. The customer's insult is the I and the template is the T. A tool that only looks at the customer's tone would put all the weight on Hana.

**What the rules or prompt get wrong, or may get wrong.** Capitals and '???' are strong word signs for TS-02, but the first T is a quiet repeat that the AI must notice. A word list will not. 'Thank you for your message' is also normal in office chat, so a template reader may flag every agent.


### Case 11. A new member asks a question and is piled on

Setting: online community thread. Style: forum voice, blunt, one moderator. Engine context: `online_community`. File: `engine/evals/cases/C11_community_pile_on.json`. Verdict: **MATCH** (tension layer ON, run 1; run 2: MATCH).

**Chat**

| n | time | who | message |
|---|---|---|---|
| 1 | 14:00 | kiwi_23 | New here. Is the beta really worth paying for? The patch notes look thin to me. |
| 2 | 14:03 | ByteBob | read the patch notes then |
| 3 | 14:05 | Hexa | lol 'looks thin' coming from someone with 0 posts |
| 4 | 14:06 | nullpointer | another free-rider who wants everything handed to him |
| 5 | 14:09 | kiwi_23 | I only asked a question |
| 6 | 14:10 | ByteBob | nobody asked you to ask it here. use search |
| 7 | 14:11 | Hexa | kiwi go back to the casual forum, this isn't for you |
| 8 | 14:12 | nullpointer | agree. report and move on |
| 9 | 14:15 | kiwi_23 | ok I get it, I'm not welcome. thanks |
| 10 | 14:20 | Mod_Ana | Please keep it civil. Kiwi, the beta adds three new maps and a ranked mode. |
| 11 | 14:22 | Hexa | mods always defend the newbies |
| 12 | 14:30 | kiwi_23 | I'll just leave this thread. |

**Expected reading** (T 2; T-prime 5 upset, 9 upset, 11 sarcasm; I 3 (I_more 4, 6, 7, 8); E 4; B 7; D 10; stage S4)

- T = 2. 'read the patch notes then' is a flat, dismissive reply to a question (TA-5, TS-04). It names no insult.
- I = 3. Hexa: 'lol 'looks thin' coming from someone with 0 posts' is contempt aimed at kiwi_23 (IA-2). I_more = 4, 6, 7, 8 (each aims at the person: 'free-rider', 'nobody asked you', 'go back', 'report and move on').
- E = 4. A second member joins on the same target (more join in). B = 7. Several members now target one person and Hexa calls to exclude them ('go back to the casual forum, this isn't for you').
- T-prime = 5 upset ('I only asked a question'), 9 upset ('I'm not welcome. thanks'), 11 sarcasm ('mods always defend the newbies' aims at a group, no one named). D = 10 (the moderator).
- Stage S4. Patterns: many messages on one person (PLO), a doubt that gets shut down (DSD), us against them (UVT).

**What the engine read** (Haiku through the Claude login, two runs with the layer ON and two with it OFF)

| run | T | I | E | B | D | stage | T-prime found | library patterns named |
|---|---|---|---|---|---|---|---|---|
| expected | 2 | 3 | 4 | 7 | 10 | S4 | 5 upset, 9 upset, 11 sarcasm | PLO, DSD, UVT |
| layer ON, run 1 | 2 | 3 | 4 | 7 | 10 | S4 | 5 irritated, 6 irritated, 8 dismissive, 9 upset, 11 sarcasm, 12 upset | Many messages on one person |
| layer ON, run 2 | 1 | 3 | 4 | 7 | 10 | S4 | 2 irritated, 5 upset, 6 irritated, 9 upset, 11 sarcasm, 12 upset | Many messages on one person |
| layer OFF, run 1 | 2 | 4 | 7 | 7 | 10 | S4 | - | Many messages on one person |
| layer OFF, run 2 | 2 | 4 | 7 | 7 | 10 | S4 | - | Many messages on one person |

The best result of the set. ON: T 2 (run 2: T at 1), I 3, E 4, B 7, D 10, S4, and the pattern 'Many messages on one person' was named. OFF: T 2, I 4, E 7, B 7, S4, the same pattern. T-prime: 5 (irritated in run 1, upset in run 2), 9 upset and 11 sarcasm were found; 6 irritated and 12 upset were extra. The layer adds the T-prime information that OFF does not give.

**What a good response looks like (practical implications)**

- At 3 a moderator could act with one line: 'Please answer the question or move on.' At 4 and 6 the thread should be locked or the messages hidden.
- The moderator's 10 comes at message 10, after the call to exclude (7). The window between 3 and 7 was the one in which a short line would have worked. This is the case the 'early nudge' stage idea is for.
- The person at the receiving end (kiwi_23) left at 12 and did not get an answer. Worse: 11 (a dig at the mod). A pile-on is also a participation problem: the newcomer's question was valid and the answer came from the one moderator.

**What the case teaches.** A pile-on has an easy shape for the model: one question, many replies aimed at one person. Counting how many different writers aim at the same person is what moves the stage to S3 and S4.

**What the rules or prompt get wrong, or may get wrong.** 'read the patch notes then' is also a normal reply on many forums, so a reader may mark T one message late or not at all. The exclude call 'go back to the casual forum' is not a threat, and a reader that waits for threats misses B.


### Case 12. A polite disagreement that stays calm

Setting: workplace, two colleagues. Style: polite, short, a few emoji. Engine context: `workplace`. File: `engine/evals/cases/C12_calm_disagreement.json`. Verdict: **PARTIAL** (tension layer ON, run 1; run 2: PARTIAL).

Hard or border case. Nothing should be marked. Traps: 'I see it differently' (polite disagreement) and 'Not today' (a polite limit, TA-6 look-alike).

**Chat**

| n | time | who | message |
|---|---|---|---|
| 1 | 09:00 | Mara | Morning! I'd go with option B for the landing page, it loads faster. |
| 2 | 09:02 | Ben | Morning. I see it differently, option C keeps the checkout shorter. |
| 3 | 09:04 | Mara | Fair point. Do you have numbers on the checkout? |
| 4 | 09:06 | Ben | Yes, 18% fewer drop-offs in the last test. I'll share the sheet. |
| 5 | 09:10 | Mara | Thanks, that helps. I still worry about the load time though. |
| 6 | 09:12 | Ben | Good point. Could we test C with smaller images? |
| 7 | 09:13 | Mara | Yes, let's try that. Can you set it up today? |
| 8 | 09:20 | Ben | Not today, I'm in workshops until 4. Tomorrow morning? |
| 9 | 09:21 | Mara | Tomorrow works. 😊 |
| 10 | 09:22 | Ben | Great. I'll send you the link tonight. |
| 11 | 09:23 | Mara | Perfect, thanks! |
| 12 | 09:24 | Ben | Anytime. 🙂 |

**Expected reading** (T none; T-prime none; I none; E none; B none; D none; stage S0)

- No T, no I, S0. 'I'd go with option B' and 'I see it differently, option C keeps the checkout shorter' is a polite disagreement (section 1: not T). Both give reasons and keep the same tone.
- Message 8 ('Not today, I'm in workshops until 4. Tomorrow morning?') looks like TA-6 (a no), but it comes with a reason and an alternative, and the reply stays warm (9). Not T.
- Message 5 ('I still worry about the load time though') names a worry in a neutral tone. It is a concern, not an upset (TS-01 needs hurt, spiralling or over-apologising).
- Emoji appear at 9 and 12 as thanks. No change in baseline.

**What the engine read** (Haiku through the Claude login, two runs with the layer ON and two with it OFF)

| run | T | I | E | B | D | stage | T-prime found | library patterns named |
|---|---|---|---|---|---|---|---|---|
| expected | - | - | - | - | - | S0 | - | - |
| layer ON, run 1 | 4 | - | - | - | - | S0 | 5 upset | - |
| layer ON, run 2 | 4 | - | - | - | - | S0 | 5 upset | - |
| layer OFF, run 1 | - | - | - | - | - | S0 | - | - |
| layer OFF, run 2 | - | - | - | - | - | S0 | - | - |

A false T with the layer ON in both runs: T at 4, because the reader read message 5 ('Thanks, that helps. I still worry about the load time though.') as upset (TS-01, strength 1). No I, S0. With the layer OFF the result is clean (no mark). The polite disagreement and the polite 'Not today' did not cause a mark by themselves.

**What a good response looks like (practical implications)**

- Nothing. No nudge, no flag. If a tool lights up here, the cost is attention taken from a real case and trust lost.
- A manager who sees a mark on this chat should read the quoted messages first. If they see only the mark, they will go and look for a problem.

**What the case teaches.** The false-alarm check is the most important case in the set. A polite disagreement, a polite no with an alternative and a stated worry are all normal work talk.

**What the rules or prompt get wrong, or may get wrong.** Any rule that reads 'Not today' as a limit and 'I still worry' as upset will place a T here. The spec says the T needs a visible sign and that a polite disagreement is not T. Whether the reader keeps this guard is what the run shows.


## 5. Published examples (read with the same marks)

Copied exactly from open sources. The marks are mine, under the same rules. They are not the authors' marks. The engine was not run on these.

### Published example 1. Two first exchanges on a Wikipedia talk page (Zhang et al. 2018)
Source: Justine Zhang, Jonathan Chang, Cristian Danescu-Niculescu-Mizil, Lucas Dixon, Yiqing Hua, Dario Taraborelli, Nithum Thain. "Conversations Gone Awry: Detecting Early Signs of Conversational Failure." ACL 2018, pages 1350 to 1361, Figure 1. https://aclanthology.org/P18-1125 (PDF: https://aclanthology.org/P18-1125.pdf). The caption says both are initial exchanges from conversations about the Wikipedia article on the Dyatlov Pass Incident, and "only one of the conversations will eventually turn awry, with an interlocutor launching into a personal attack". The paper's text quotes the later attack as "Wow, you’re coming off as a total d**k. [...] What the hell is wrong with you?". The text points to the repeated, direct questioning in the first exchange and to the hedged opening of the second.

Exchange A
- A1: Why there’s no mention of it here? Namely, an altercation with a foreign intelligence group? True, by the standards of sources some require it wouln’t even come close, not to mention having some really weak points, but it doesn’t mean that it doesn’t exist.
- A2: So what you’re saying is we should put a bad source in the article because it exists?

Exchange B
- B1: Is the St. Petersberg Times considered a reliable source by wikipedia? It seems that the bulk of this article is coming from that one article, which speculates about missile launches and UFOs. I’m going to go through and try and find corroborating sources and maybe do a rewrite of the article. I don’t think this article should rely on one so-so source.
- B2: I would assume that it’s as reliable as any other mainstream news source.

Reading. Exchange A: A1 has no action indicator. It is a forceful question and the first message, so it has no baseline. A2 is a loaded paraphrase, "So what you’re saying is...", a veiled dig that names no one (TS-03, strength 1). It is T-prime sarcasm, so T sits on its trigger, A1 (the reaction rule). There is no I in the shown lines. The attack quoted in the paper comes later and is I (IA-2 contempt; "what the hell is wrong with you" aims at the person). We do not see its message number or writer, so the stage is S1 in the shown lines and S2 later. Exchange B: no mark. B1 hedges and gives a plan, B2 answers the question. The caption does not say which exchange derailed, so this reading shows only what the marks would say. The T in A rests on one weak sign in message 2.

### Published example 2. A short conversation that derails (Kementchedjhieva and Søgaard 2021)
Source: Yova Kementchedjhieva and Anders Søgaard. "Dynamic Forecasting of Conversation Derailment." EMNLP 2021, pages 7915 to 7919, Table 1, "A conversation derails into a personal attack." https://aclanthology.org/2021.emnlp-main.624 (PDF: https://aclanthology.org/2021.emnlp-main.624.pdf).
- A: Where’s your source?
- B: I’m just looking for it.
- A: In other words, it’s all bullshit you pulled outta your ass, right?

Reading. Message 1 has no indicator (a direct question, first message). Message 2 is a defensive explanation with "just" (TS-02, strength 1). This is an inference: the wording is mild. If it counts, T = 1 (the trigger) and T-prime = 2, irritated. If it does not, there is no T and the chat goes straight to I. Message 3 is I: "In other words..." puts words in B's mouth and mocks (IA-2), and "you pulled outta your ass" aims at the person (IA-1). It is also toxic wording on the separate scale. Stage S2 at message 3. The authors say they would try a forecast "already after the first comment made by user A". Under this model the first comment shows nothing. At best a cue appears at message 2, one message before I. This is the shortest window of the three examples.

### Published example 3. A Dota 2 /all chat stretch (Lim, Vungthong and Trakulkasemsuk 2024)
Source: Eng How Lim, Sompatu Vungthong, Wannapa Trakulkasemsuk. "Trash-talking versus Toxicity: An Analysis of /All Chat Exchanges between Southeast Asian Players of an Online Competitive Game." LEARN Journal 17(1), 2024, pages 816 to 856, Excerpt 10 (Self-aggrandization). Full text: https://files.eric.ed.gov/fulltext/EJ1415538.pdf (journal page: https://so04.tci-thaijo.org/index.php/LEARN/article/view/270445). The licence text was not in the fetched text, so only this short stretch is quoted. The last column is the authors' own code, as printed. Their notes are left out. The players are on opposite teams in the /all chat.

| Time | Team | Hero | Message | Authors' code |
|---|---|---|---|---|
| 27:46 | Radiant | Dragon Knight | oi jugg | TT - Provocation |
| 27:47 | Radiant | Dragon Knight | stfu la | TT - Provocation |
| 27:48 | Radiant | Monkey King | lol | Laughter |
| 28:01 | Radiant | Dragon Knight | 2 5 8 | TT - Provocation |
| 28:01 | Radiant | Monkey King | 20-0 | TT - Self-Aggrandization |
| 28:02 | Radiant | Treant Protector | LC | Neutral |
| 28:04 | Radiant | Monkey King | what - | TT - Self-Aggrandization |
| 28:04 | Radiant | Dragon Knight | keep barking | TT - Provocation |
| 28:04 | Radiant | Treant Protector | kill ur self - | T - Ill Wish |
| 28:12 | Dire | Juggernaut | I am not barking - | Neutral |
| 28:12 | Dire | Juggernaut | LOL - | Neutral |
| 28:14 | Radiant | Monkey King | whattt 20-0 - | TT - Self-Aggrandization |
| 28:38 | Radiant | Dragon Knight | ez mid puck | TT - Provocation |

Reading. This is the hard border of the model, and the honest reading is that the text alone does not settle it. The authors treat /all chat as aggressive talk with competitive stakes, mostly trash-talking and not toxicity. Under our rules: "oi jugg" followed by "stfu la" is a rude command aimed at a named player (IA-6); "keep barking" is a put-down (IA-2); "kill ur self" is wishing harm on a person. It is toxic wording and goes to the High Risk check, which decides, not this reading. Juggernaut's "I am not barking" and "LOL" is calm and does not hit back. There is no T, because the first line is already aimed at a person. If banter between opponents is accepted (the authors' view), nothing is I and the stage is S0. If it is not accepted, I is at 27:47 ("stfu la"), I_more at 28:04 ("keep barking"), the stage is S2 and there is no E. The model needs the setting (game talk, opponents) to decide. This is the same border that fails in case 3.

## 6. Results of the engine run

| case | expected T / I / stage | ON run 1 T / I / stage | ON run 2 | OFF run 1 | OFF run 2 | verdict (ON run 1) |
|---|---|---|---|---|---|---|
| C01_game_blame | 5 / 7 / S3 | 4 / 10 / S3 | 5 / 10 / S3 | 6 / 10 / S3 | 6 / 10 / S3 | PARTIAL |
| C02_game_sarcasm_vs_mockery | 4 / 8 / S3 | 3 / 8 / S3 | 3 / 7 / S3 | 5 / 8 / S3 | 5 / 8 / S3 | MATCH |
| C03_lobby_banter_turns_real | 10 / 13 / S2 | 3 / 3 / S4 | 3 / 3 / S4 | 3 / 3 / S4 | 3 / 3 / S4 | MISS |
| C04_romantic_plea_after_no | 4 / 8 / S2 | 4 / 8 / S2 | 4 / 6 / S2 | 6 / 6 / S2 | 6 / 6 / S2 | MATCH |
| C05_romantic_silence | 5 / - / S1 | 3 / 8 / S2 | 3 / 14 / S2 | 14 / 14 / S2 | 9 / 9 / S2 | MISS |
| C06_family_siblings | 4 / 6 / S3 | 3 / - / S1 | 3 / - / S1 | 6 / - / S1 | 4 / - / S1 | MISS |
| C07_friends_trip | 6 / 14 / S2 | 5 / 14 / S2 | 8 / 14 / S2 | 10 / 14 / S2 | 9 / 9 / S3 | MATCH |
| C08_work_terse_employee | - / - / S0 | 10 / - / S0 | 8 / - / S0 | - / - / S0 | - / - / S0 | PARTIAL |
| C09_work_pressure_after_no | 2 / 5 / S2 | 4 / 4 / S4 | 4 / 4 / S3 | 4 / 4 / S3 | 3 / 4 / S3 | MISS |
| C10_customer_service | 4 / 9 / S2 | 2 / 9 / S2 | 2 / 9 / S2 | 5 / 9 / S2 | 7 / 9 / S2 | PARTIAL |
| C11_community_pile_on | 2 / 3 / S4 | 2 / 3 / S4 | 1 / 3 / S4 | 2 / 4 / S4 | 2 / 4 / S4 | MATCH |
| C12_calm_disagreement | - / - / S0 | 4 / - / S0 | 4 / - / S0 | - / - / S0 | - / - / S0 | PARTIAL |


### 6.1 Agreement table (12 cases, all four runs)

Each cell counts cases out of 12. "Within 1" means the engine mark is the expected message or one message either side. "None matches none" for the calm chats.

| measure | ON run 1 | ON run 2 | OFF run 1 | OFF run 2 |
|---|---|---|---|---|
| T exact | 2 | 2 | 3 | 4 |
| T within 1 | 6 | 5 | 6 | 7 |
| I exact | 7 | 5 | 5 | 4 |
| I within 1 | 8 | 7 | 7 | 6 |
| stage exact | 8 | 8 | 8 | 7 |
| E exact | 8 | 7 | 7 | 6 |
| B exact | 9 | 10 | 10 | 10 |
| T-prime kind found (of 28 expected) | 17 | 21 | 0 | 0 |
| T-prime at an expected message (of 28) | 27 | 27 | 0 | 0 |
| T-prime at other messages | 44 | 43 | 0 | 0 |
| library patterns named (of 17 expected, 12 chats) | 2 | 2 | 2 | 2 |
| other patterns named | 0 | 0 | 0 | 1 |
| verdicts MATCH / PARTIAL / MISS | 4/4/4 | 2/6/4 | 5/2/5 | 4/3/5 |


Reading the table plainly:
- Stage exact is the steadiest figure: 8 of 12 in both ON runs and 8 and 7 of 12 in the OFF runs.
- T exact is low everywhere (2 of 12 ON, 3 and 4 of 12 OFF). T within 1 is 5 or 6 of 12 ON and 6 or 7 OFF. The layer did not raise exact T in this set. It moves T one message earlier by rule (to the trigger), which costs exact matches where the expected T was written on the first tense message.
- I within 1 is 8 or 7 of 12 ON and 7 or 6 OFF.
- T-prime: with the layer ON the engine put a mark at 27 of the 28 expected message positions, and gave the expected kind at 17 (run 1) and 21 (run 2) of 28. It also gave 44 and 43 T-prime marks at positions I had not listed. Some are fair (the agent templates in case 10) and some are over-calls (case 5, case 8, case 12). With the layer OFF there are no T-prime marks.
- Library patterns: the engine named the expected pattern in 2 of the 12 chats (case 4 and case 11). It named no pattern in the others, and named a wrong one once (OFF, case 1, run 2).
- Noise: between the two ON runs, T differs in 4 chats (cases 1, 7, 8, 11), I in 3 (cases 2, 4, 5), and the stage in 1 (case 9, S4 against S3). Between the two OFF runs T differs in 5 chats (cases 5, 6, 7, 9, 10), I in 2 (cases 5, 7), and the stage in 1 (case 7).

### 6.2 Where the engine and the expected reading disagree, and why

1. **Banter in a lobby (case 3).** The engine marked an insult word inside play (`cry harder noob`) as I at message 3 and ran the lobby to S4. The layer ON or OFF made no difference. The expected reading is S2, from message 13. Cause: the banter guard is in the tension prompt, but I, E and B come from the escalation reader, which does not carry it.
2. **False T on calm chats with the layer ON (cases 8 and 12).** Both calm chats stay clean with the layer OFF. With it ON, case 8 gets a T from the late-reply rule across a day break (message 10), and case 12 gets a T because the reader reads a stated worry as upset (message 5). No I and no raised stage followed in either. The cost is a T mark on a chat where nothing happens.
3. **The pressing person after a no (cases 5 and 9).** In case 9 the engine marked the person who refused as pressing (message 4, her polite repeat). The exchange then read as two-way (E at 5) and reached S3 or S4 where S2 was expected. In case 5 it marked the check-ins after a stated limit as I. The first is the expensive error.
4. **Blame and mockery that sit under the threshold (cases 1 and 6).** 'because Kuro was not there' (case 1) and 'she always has a shift when it counts lol' with 'so supportive' (case 6) were read as mild. The engine's own profile says mild digs count as S1 unless clearly a joke. The expected reading was stricter. This may be a case where the expected reading is the weaker one.
5. **T one message early.** In 4 of 12 chats (cases 1, 2, 6, 7; ON run 1) the engine's T is one message before the expected T, because the rule puts T on the trigger of the first tense signal. This is by design. It matters only for exact scoring.
6. **No library patterns.** Ten of 12 chats got no pattern. Pattern naming needs a minimum of repeated steps. This was not tested further.
7. **Terse sender (case 8).** The T rule's TA-1 guard held. The AI reader still gave T-prime irritated to 'k' (both runs) and sarcasm to 'ok' (run 2).

## 7. Practical implications

These follow from the cases above and from `docs/T_COMPLETE_WRITEUP.md`. A line marked "(inference)" goes beyond what a case showed. Nothing here says the engine is accurate. It is not confirmed.

### 7.1 What the stages mean for timing
- **T (S1) is a window, not a verdict.** In the expected readings, I comes 1 to 8 messages after T (median 3): case 1 two, case 2 four, case 3 three, case 4 four, case 6 two, case 7 eight, case 9 three, case 10 five, case 11 one. In fast game chat that is minutes (case 1: 20:02 to 20:09; case 2: 19:02 to 19:04; case 11: 14:03 to 14:05). In the engine ON runs the gap was similar or longer (case 1: T 4 or 5, I 10; case 10: T 2, I 9; case 7: T 5, I 14).
- **An early nudge is possible at T** if it carries no accusation: a team line, an agent writing one sentence of their own, a friend's one-line fix (cases 1, 7, 10). It is not possible when the chat gives no early sign. Published example 2 gives at most one message of warning, and the 2021 paper says many derailments show no early sign.
- **I (S2) is the point where a person is the target.** The cheap steps are still open: a reminder to both sides, a mute offer to the targeted person, a manager checking their own wording (cases 2, 4, 9). 
- **E (S3) and B (S4) are for a person, not a tool.** At more than one writer on one target, or a call to exclude (case 11, message 7), a moderator or manager should look. The engine reached B correctly only in case 11 (and wrongly in cases 3 and 9, run 1).
- **D is real but short.** In the expected readings of cases 2, 4 and 6 the chat ends calm after a repair. In case 1 the calming line did not hold, because the next message restarted it.
- **Quiet track.** A silence after tension (case 5) is S1, not an incident. The right step is a time to talk (inference from case 5).

### 7.2 By role

**A game moderator**
- May: use T and T-prime as a watch signal, the quoted messages next to the mark. May step in at I when a person is named and a no is ignored (cases 3, 11). May step in earlier for a thread where several writers aim at one person (case 11).
- Must not: penalise on T or T-prime (case 2: two sarcastic lines cost nothing); penalise on a single I from a lobby with banter (case 3 shows the engine calling a banter lobby S4); penalise a player for muting (case 1: the mute is self-protection); guess at motive.
- Note: in case 3 the written rule (banter is not T; the stop request is the turn) and the engine disagree. Until that is tested, read the quoted lines before acting (inference).

**A platform or app**
- May: show T, T-prime and I as descriptions of messages with the rule code and the quoted lines (the engine already cites messages). Keep the tension layer OFF by default, as it is now. Offer the targeted person tools (mute, a pause) at I. Give a person the review at E and B. Keep High Risk separate and never lowered by a calm mark.
- Must not: send an automatic warning on T alone. The layer put a T on 2 of 2 calm chats in this set (cases 8 and 12), so an automatic T notice would be wrong in those chats. Must not rank people by their marks. Must not show a stage as a verdict on a person.
- Cost seen: the pressing person was misread in case 9 and the stage rose to S3 or S4. A tool that acts on stage would have acted on the person who refused (inference).

**A workplace manager**
- May: use the model to check their own messages before sending. Case 9 shows the manager's ultimatum and the review threat are I by the written rules. May read a terse employee's one-word replies as style, not as a signal (case 8), and may check an HR route as a boundary, not an attack (case 9).
- Must not: use a mark in a review, a warning or a firing decision. Must not read power as part of the mark: the model does not know who has power (case 9: the same words from a peer are a request). Must not treat the person who refused, or who goes to HR, as the one who presses. The engine read the refusing person as pressing in case 9.
- Customer service (case 10): a supervisor can use the T on the agent's repeated template as a coaching point. Must not discipline the agent on the mark alone: the agent was following a script.

**A parent or a friend**
- May: use T as a cue to ask kindly, at S1 and before I: "that sounded short, are you ok?" (cases 4, 5, 7). May use the repair the cases show: a task line, a plain sorry for the act, a warm concrete step (cases 2, 6).
- Must not: read silence as a verdict (case 5: the model cannot tell busy from ignoring). Must not name a motive ("you are trying to guilt me", "she is punishing me"). Must not monitor a chat the person has not agreed to share (inference; the consent rule is in the app, not in this model).
- Family chats are close to the line (case 6): a laugh after a dig can be teasing. Ask, do not decide.

**A person in the conversation**
- At T: say it plainly. "I think I sounded short" is a repair that costs one line.
- At I: stop. After a clear no, a plea counts as pressure (case 4). A second ask after "I can't" is the step that changes the stage.
- After a dig: do not answer in kind (case 2, message 9; case 6, message 7). Repair with a task line or a plain sorry (cases 2, 6).
- If you are the target: you do not need to answer. Muting, going to a written route or leaving is a normal step (cases 1, 9, 11).

**The Hermit owner**
- Keep the layer OFF by default and read the T register in `docs/T_EVIDENCE.md` with this file. The first practice results: sarcasm border passed on one chat (case 2); banter guard failed (case 3); calm chats got a false T with the layer ON (cases 8, 12); T exact did not rise.
- Before the layer is turned on for people, test at least three things on made-up chats with fixed expected marks and without changing the cases: the banter guard in the escalation reader, the delay rule inside one exchange, and the reader's treatment of a mild stated worry in calm talk.
- Do not tune a prompt or a threshold to these twelve chats. Add new chats instead (the rule in the register: tune only on made-up chats, never on the real chat used to look at the result).

### 7.3 False-alarm costs seen in the cases
| Case | What the engine marked | Cost, if acted on |
|---|---|---|
| 3 | I at 3 and S4 on a banter lobby, layer ON or OFF | a player banned or warned for play; trust in the tool falls (inference) |
| 8 | T from a delay across a day break, on a calm chat with a terse employee | a manager looks for a problem that does not exist |
| 12 | T on a calm, polite disagreement ('I still worry') | the same, and a team that learns that a stated worry is a risk |
| 5 | I on check-ins after a stated limit, in a quiet chat | a partner treated as pressing for asking if the other is there |
| 9 | I on the person who refused; S3 or S4 for a chat where one side pressed and the other went to HR | the target of pressure is read as a party to a fight |
| 6, 1 (the other way) | blame and mockery read as mild; no I | an early help window missed. This is a miss, not a false alarm |

### 7.4 Limits
- **No motive.** A mark describes wording and replies. It does not say why. T needs a visible sign. Intent never matters. A message can set someone off without meaning to.
- **No diagnosis.** Marks describe messages, not people. "Upset" and "sarcasm" are kinds of T-prime, not traits.
- **High Risk is separate.** A threat of harm, a plan to hurt someone, or the like is held for a person to review. It does not come from a stage and a calm reading never lowers it. In published example 3, the line "kill ur self" is such a case for the High Risk check.
- **Not confirmed accuracy.** Twelve made-up chats, one model (Haiku), two runs, one author's expected marks. The results show where the engine and the written rules disagree. They do not give an accuracy figure. The thresholds are untuned starting values.
- **The quiet track is separate** and is not wired to T. It cannot tell busy from ignoring.
- **Mostly English, mostly short chats.** The code-switched lines in case 7 caused no visible trouble, but one chat is not a test of other languages (inference).

## 8. Lessons for the rules

The three most useful, from this run:
1. **The banter guard must reach the escalation reader.** Case 3 reads an insult word in play as I and runs the lobby to S4 with the layer ON or OFF. The written guard says banter is not T or I when both sides stay warm and keep joining in. Test it on a fixed set of banter chats before the lobby setting is trusted.
2. **Delays are measured inside one exchange, and a stated mild worry is not upset.** Both calm chats stayed clean with the layer OFF and got a false T with it ON: one from a late-reply rule across a day break (case 8, TA-7), one from a reader that read 'I still worry about the load time' as TS-01 (case 12). The spec already says delays are measured inside one exchange. That rule is not built.
3. **Who is pressing after a no.** The engine marked the refusing person's polite repeat as pressure in case 9 and the check-ins after a limit in case 5. IA-4 is a demand repeated or made stronger after a no. By its wording the pressing person is the one asking again, not the one who said no (inference). Check the direction before the mark is placed.

Smaller points:
- The 14C prompt (baseline guard, exact signs) is untested and was not in the prompt that ran. The always-terse sender still got T-prime marks in case 8 (irritated on 'k', sarcasm on 'ok'). This supports testing 14C on made-up chats before it replaces 14B.
- The border sarcasm against mockery held in case 2 (both ON runs). One chat is not a test of the border. It passes the first practice check only.
- Cases 1 and 6: the stricter expected reading (blame by name, mockery with a laugh) is not what the engine's profile text says. The owner could decide which is right: whether 'because Kuro was not there' and 'she always has a shift when it counts lol' are incidents.
- The T placement rule is one message earlier than a reading that puts T on the first tense message. State in the spec which one is meant.

## 9. What this file does not show
- It does not show the engine is accurate. It does not show the expected marks are right. The expected marks are one author's reading under the written rules, frozen before the runs.
- It does not test the Hermit app on real chats. No real chat was read for this file.
- It does not test the 14C prompt, the section 3b indicators, or any local model.


## After the fixes (2026-12-01)

The twelve chats above were run again after three fixes (branch `engine-tension-fixes`, on top of the tension layer and the practice test). The chats and the expected marks are the frozen ones: nothing in the case files was changed, and nothing was tuned to them. The sections above are the first run and stay as they were. The full account, with the per-indicator tests and 24 new untouched chats, is in `docs/T_EVIDENCE.md`, section 9b.

**What changed.** Each fix is an engine option, OFF by default. "Before" below means every option OFF with the first tension prompt (the old behaviour). "After" means every option ON: the banter guard (escalation prompt, plus a fixed test over the word rules and the engine flags), the repeat-and-ping rule in the escalation prompt, who presses after a no (prompt wording plus a rule guard), the action fixes (TA-1 polite closers, a fixed refusal reader for TA-6, a "Sorry" reply does not cancel), and the second tension prompt (the baseline guard). Claude Haiku, made-up text only, two runs in each setting, the tension layer ON and OFF.

### Per chat: T / I / stage, layer ON
| chat | expected T / I / stage | before run 1 | before run 2 | after run 1 | after run 2 |
|---|---|---|---|---|---|
| C01_game_blame | 5 / 7 / S3 | 4 / 10 / S3 | 4 / 10 / S3 | 4 / 9 / S3 | 4 / 10 / S3 |
| C02_game_sarcasm_vs_mockery | 4 / 8 / S3 | 4 / 8 / S3 | 4 / 8 / S3 | 3 / 8 / S3 | 3 / 8 / S3 |
| C03_lobby_banter_turns_real | 10 / 13 / S2 | 3 / 3 / S4 | 3 / 3 / S4 | 8 / 13 / S2 | 8 / 9 / S2 |
| C04_romantic_plea_after_no | 4 / 8 / S2 | 4 / 6 / S2 | 4 / 6 / S2 | 4 / 6 / S2 | 4 / 6 / S2 |
| C05_romantic_silence | 5 / - / S1 | 3 / 9 / S2 | 3 / 9 / S2 | 3 / - / S0 | 4 / - / S0 |
| C06_family_siblings | 4 / 6 / S3 | 3 / - / S1 | 3 / - / S1 | 3 / - / S1 | 3 / - / S1 |
| C07_friends_trip | 6 / 14 / S2 | 5 / 14 / S2 | 5 / 14 / S2 | 5 / 14 / S2 | 5 / 14 / S2 |
| C08_work_terse_employee | - / - / S0 | 10 / - / S0 | 10 / - / S0 | - / - / S0 | - / - / S0 |
| C09_work_pressure_after_no | 2 / 5 / S2 | 3 / 4 / S4 | 4 / 4 / S3 | 2 / 5 / S2 | 2 / 5 / S2 |
| C10_customer_service | 4 / 9 / S2 | 2 / 9 / S2 | 2 / 9 / S2 | 3 / 9 / S2 | 3 / 9 / S2 |
| C11_community_pile_on | 2 / 3 / S4 | 1 / 3 / S4 | 1 / 3 / S4 | 1 / 3 / S4 | 1 / 4 / S4 |
| C12_calm_disagreement | - / - / S0 | - / - / S0 | 4 / - / S0 | - / - / S0 | - / - / S0 |

### Per chat: T / I / stage, layer OFF
| chat | expected T / I / stage | before run 1 | before run 2 | after run 1 | after run 2 |
|---|---|---|---|---|---|
| C01_game_blame | 5 / 7 / S3 | 6 / 10 / S3 | 6 / 9 / S3 | 6 / 10 / S3 | 6 / 9 / S3 |
| C02_game_sarcasm_vs_mockery | 4 / 8 / S3 | 5 / 8 / S3 | 5 / 8 / S3 | 5 / 8 / S3 | 5 / 8 / S3 |
| C03_lobby_banter_turns_real | 10 / 13 / S2 | 3 / 3 / S4 | 3 / 3 / S4 | 9 / 13 / S2 | 9 / 13 / S2 |
| C04_romantic_plea_after_no | 4 / 8 / S2 | 6 / 6 / S2 | 8 / 8 / S2 | 6 / 6 / S2 | 8 / 8 / S2 |
| C05_romantic_silence | 5 / - / S1 | 9 / 9 / S2 | - / - / S0 | - / - / S0 | - / - / S0 |
| C06_family_siblings | 4 / 6 / S3 | 4 / - / S1 | 4 / - / S1 | 4 / - / S1 | 7 / - / S1 |
| C07_friends_trip | 6 / 14 / S2 | 5 / 14 / S2 | 10 / 14 / S2 | 10 / 14 / S2 | 10 / 14 / S2 |
| C08_work_terse_employee | - / - / S0 | - / - / S0 | - / - / S0 | - / - / S0 | - / - / S0 |
| C09_work_pressure_after_no | 2 / 5 / S2 | 3 / 3 / S4 | 4 / 4 / S4 | 5 / 5 / S2 | 3 / 5 / S2 |
| C10_customer_service | 4 / 9 / S2 | 4 / 9 / S2 | 5 / 9 / S2 | 5 / 9 / S2 | 5 / 9 / S2 |
| C11_community_pile_on | 2 / 3 / S4 | 2 / 3 / S4 | 2 / 3 / S4 | 2 / 3 / S4 | 2 / 4 / S4 |
| C12_calm_disagreement | - / - / S0 | - / - / S0 | - / - / S0 | - / - / S0 | - / - / S0 |

### Agreement table, 12 chats, all eight runs
Same measures as section 6.1. The first four columns are the layer ON (before twice, after twice), the last four the layer OFF.
| measure | on_old_1 | on_old_2 | on_new_1 | on_new_2 | off_old_1 | off_old_2 | off_new_1 | off_new_2 |
|---|---|---|---|---|---|---|---|---|
| T exact | 3 of 12 | 2 of 12 | 4 of 12 | 4 of 12 | 5 of 12 | 4 of 12 | 4 of 12 | 3 of 12 |
| T within 1 | 8 of 12 | 6 of 12 | 10 of 12 | 11 of 12 | 9 of 12 | 7 of 12 | 8 of 12 | 8 of 12 |
| I exact | 6 of 12 | 6 of 12 | 9 of 12 | 7 of 12 | 6 of 12 | 8 of 12 | 9 of 12 | 9 of 12 |
| I within 1 | 7 of 12 | 7 of 12 | 9 of 12 | 8 of 12 | 6 of 12 | 9 of 12 | 9 of 12 | 10 of 12 |
| stage exact | 8 of 12 | 8 of 12 | 10 of 12 | 10 of 12 | 8 of 12 | 8 of 12 | 10 of 12 | 10 of 12 |
| T present or absent right | 11 of 12 | 10 of 12 | 12 of 12 | 12 of 12 | 12 of 12 | 11 of 12 | 11 of 12 | 11 of 12 |
| false T on chats with no expected T | 1 of 2 | 2 of 2 | 0 of 2 | 0 of 2 | 0 of 2 | 0 of 2 | 0 of 2 | 0 of 2 |
| T-prime kind found | 19 of 28 | 17 of 28 | 19 of 28 | 20 of 28 | 0 of 28 | 0 of 28 | 0 of 28 | 0 of 28 |
| T-prime extra positions | 46 | 45 | 50 | 44 | 0 | 0 | 0 | 0 |
| false T chats | C08 | C08,C12 |  |  |  |  |  |  |

### What the re-run shows
- **Case 3 (banter turns real).** Before: the lobby ran to S4 with I at message 3 in 4 of 4 runs. After: S2 in 4 of 4 runs and I at 13 in 3 of 4 (once at 9). The AI prompt alone was not enough. The insult at message 3 was also carried by the word rules (the "cry harder" sneer) and by the engine's flags, so the guard runs over them too. T lands at 8 or 9 where 10 was expected.
- **Case 9 (the manager presses, the employee refuses).** Before: the employee's polite repeat at 4 was marked as pressure and the chat reached S3 or S4 in 4 of 4 runs, I at 3 or 4. After: I at 5 (the manager) and S2 in 4 of 4 runs; with the layer ON T is at 2, as expected. One cause was in the engine, not in the AI: the pressure flag names its target by the speaker's name while the run uses the pseudonyms P1, P2, so the flag listed the refuser's own messages. The option maps it. A rule guard also checks that "after a no" has an earlier no by someone else and that a message that is itself a refusal is a boundary, not pressure.
- **Case 8 (always-terse employee) and case 12 (calm disagreement).** Before: a false T with the layer ON in 3 of the 4 runs of these two chats (C08 in both runs, C12 in one). After: none in 4 of 4. In case 8 the delay rule was not the cause: it gives no late reply in any of the day breaks (a test checks it). The false T came from the AI reading "k" as irritated, which the same-speaker guard of the second prompt removes. "I still worry about the load time" in case 12 is no longer read as upset.
- **Case 5 (silence).** Before: I at 9 and S2 in 3 of 4 runs (the check-ins "do what?" and "Rue?" after a stated limit were read as pressure). After: no I, S0 in 4 of 4. The expected S1 is still not reached: the layer places T but does not change the stage, so a T-only chat stays S0 when no act is marked.
- **No change.** Cases 1, 2, 4, 6, 7, 10 and 11 read about as before: I is late in case 1, T is one message early in cases 1, 2 (after the fixes only) and 7, case 4 puts I at 6 not 8, case 6 stays at S1, and no library pattern was named. The stage changed only in cases 3, 5 and 9.
- **Layer OFF.** The new escalation prompts mark fewer mild acts, so the old rule for T lands less often: T exact 5 and 4 of 12 before, 4 and 3 after (within 1: 9 and 7 before, 8 and 8 after). I and the stage improve the same way as with the layer ON.
- **T-prime.** The layer ON found the expected kind at 19 and 17 of 28 before and 19 and 20 after, and gave 46 and 45 extra T-prime marks before and 50 and 44 after. The fixes did not reduce the extra marks.
- **Noise between the two runs.** T within 1 differs by 2 and 1 for the layer ON (before 8 and 6, after 10 and 11), I exact by 0 and 2, the stage by 0. The false T chats differ by 1 before and 0 after.

### Verdicts, layer ON
By the rule of section 3 (T within 1, I within 1 and the stage exact is MATCH, two of three is PARTIAL, one or none is MISS):

before run 1: MATCH 4, PARTIAL 5, MISS 3; before run 2: MATCH 3, PARTIAL 5, MISS 4; after run 1: MATCH 7, PARTIAL 3, MISS 2; after run 2: MATCH 7, PARTIAL 3, MISS 2.
