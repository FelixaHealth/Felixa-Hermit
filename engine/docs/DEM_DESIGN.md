# DEM: De-escalation Model (design note, draft 0.3, 2026-11-18)

**Owner decision (2026-11-18): the marks of calming behaviour belong to DEM: G (calming), the empathy triangle and R (resolved). FEM, TEM and HR hold marks of harmful behaviour only (T I E B, Q, disagreement arrows, toxic triangles, HR). Section 12 lists what changes. Where section 12 differs from sections 6 and 11, section 12 wins.**

**Draft 0.2 adds section 11, which rebuilds the behaviour list, the repair test and the levels on models that already work in practice (BSCT stairway, Gottman repair attempts, politeness cues, counterspeech types). Where section 11 differs from sections 3 to 5, section 11 wins.**

Status: **a design for the owner to approve. Nothing in this file is built.** DEM is the third reader in Radar next to FEM (conflict stages S0 to S4 per exchange) and TEM (toxic wording stages S2 to S4, High Risk separate). Rules that do not change: made-up chats only, every threshold is an untested guess, held and never an alert, **describes messages, never people** (no score per person, no "de-escalator" label), people shown as Person A, B, C, nothing from a chat is stored, reports are graphs only. No model is called by the first version. DEM changes no FEM stage, no TEM stage and no held item; its output goes in its own key (`R.dem`), read-only, like `R.safety.tem`.

## 1. What exists today (found by reading)

- **FEM repair, already built.** `felixa_fem/signs.py`: repair is a sign with code `ESC-14` "De-escalation / repair" (kind `repair`, risk points -2). `felixa_fem/loud.py`: a counted repair message gives mark **G** (calming); the stage falls **one step after `COOL_DOWN = 3` messages with no sign after a repair**, repeating. Output already has `cool_downs` (n, from, to), `repairs` (message numbers) and `stage_by_message`. Spec section 8: "Resolved only when the other side accepts".
- **Core compatibility.** `fem_as_core.py` already fills the Core's `green_flags`, `episodes[].deescalation` (levels, `peak_level`, `peak_n`) and `resolution` from FEM. So the older Escalation and De-escalation pages get FEM's stage before and after each repair.
- **Chart marks.** G (repairs, in groups), R (resolved, green), E (empathy triangle from the Tracks Empathy row), Disagreement arrows (two arrows apart; from the Core's disagreement data). Nothing today says how fast or how far a fall was, or whether it held.
- **TEM.** `felixa_safety/tem.py` moves down one stage after WINDOW = 10 messages with nothing at or above it, to 0 after QUIET = 20, and **HR never drops by itself**. That is a quiet decay, not a behaviour: TEM does not read repair wording.
- **Mockup.** Shared `SPEC` (7 exchanges of 12 messages, `pts` per message, marks `T I E B HR G R`, `emp`, `dis`), `temModel()`, `drawOvChart()` with FEM and TEM lines and a draggable timeline. The demo scripts already hold repairs ("Sorry, I was pushy.", "Both of you, take a breath." by Person C).

So FEM already does the simplest part of de-escalation (a repair mark and a slow stage drop). **DEM's job is to read it as its own thing**: which behaviours calm a chat, how fast and how far the stage falls, and whether it holds.

## 2. What DEM reads

Only existing outputs; no new text rules in version 1.

| Input | From | Used for |
|---|---|---|
| Stage per message, peak, cool-downs, repairs (ESC-14), marks | FEM `loud` | the fall to measure |
| TEM stage per message, HR sticky field | `R.safety.tem` | wording stage that must also fall; HR is context only |
| Empathy marks (E triangle) | Tracks Empathy row | empathy behaviour |
| Disagreement marks | Core | "disagreed without escalating" is calm behaviour |
| Quiet track Q | FEM | silence that looks like calm but is a freeze-out (see rules) |
| Who wrote each message and who answered whom | message data | a third person stepping in; the other side accepting |
| Message times (when present) | message data | speed in minutes, not only in messages; without times DEM says "in N messages" and never guesses |

If FEM or TEM was not read (gate: too little behaviour data), DEM is not read either and says so. It never says "calm" on silence alone.

## 3. Levels (proposal, symmetric to FEM and TEM, not a second stage line)

DEM does not invent a stage number. It describes **a fall from a stage**, so the chart line is FEM's and TEM's own, and DEM adds the fall's shape. Per exchange, DEM gives one of five levels, shown as D0 to D4 (D = de-escalation):

| Level | Name | What it means |
|---|---|---|
| D0 | None | The chat is at or below S1, or it never fell |
| D1 | Attempt | A calming behaviour is present but the stage did not fall yet |
| D2 | Easing | The stage fell by one |
| D3 | Calmed | The stage fell by two or more, or back to S0 or S1 |
| D4 | Resolved | D3, plus the other side accepted (thanks, agreement, plan) and it held (below) |

A separate flag, not a level: **relapse** ("rose again after message n"). **HR is never calmed** by DEM: it can only show "last held at message n", as in TEM.

## 4. Behaviours DEM names (the "what lowered it" part)

Each is a pattern name with "consistent with", never a motive. Words come from the existing repair sign and the Empathy/Core detectors first; new word rules only after the owner approves the list.

1. **Empathy** (E triangle): names or acknowledges the other's feeling.
2. **Apology** ("sorry"), including **owning it** ("that came out hard", "I was out of line").
3. **Stepping back**: stops pushing, drops the ask, accepts a stop request after the second request ("Fine.", "Thanks for dropping it.").
4. **Third person calms**: a person who had not been in the conflict writes a calming message and the next two messages carry no sign ("Both of you, take a breath.").
5. **Agreement or plan**: a concrete next step both accept ("Booked.", "Tomorrow?").
6. **Thanks / acceptance** by the person who was hurt (this is what upgrades D3 to D4).
7. **Disagree without harm**: a disagreement mark with no sign in the message.

Not de-escalation, and DEM must not count: **silence from the person who was pushed** (Q track), "calm down" at someone (that is a dismissal word in `escalation_adapter.py` and a sign), sarcastic sorry, an apology followed within a few messages by the same harm (FEM timing marker N05 "repair followed by repetition" already exists; DEM reads it as relapse).

## 5. Rules (all constants are guesses, named at the top of the file)

- **Fall:** a stage fall is read from FEM/TEM stage per message; DEM does not move it. A fall is credited to the **nearest earlier behaviour within `CREDIT = 3` messages**; no behaviour in range means "fell without a visible behaviour" (the stage decayed on its own, the cool-down).
- **Speed:** messages (and minutes when times exist) from the first behaviour to the first fall; and from peak to the lowest stage. Banded in words, not numbers on a person: quick, steady, slow.
- **Depth:** peak stage minus lowest stage after it, per exchange and per stage line (FEM and TEM separately, so "conflict calmed, wording did not" can show).
- **Holds:** after the lowest point, no rise for `HOLD = 10` messages (same as TEM's WINDOW). Rise within that: relapse, D4 is not given.
- **Accepted:** D4 needs a thanks/agreement/plan message from a writer other than the one who repaired, after the repair.
- **Peak is always kept** (as in FEM and TEM). One message with two behaviours shows once.
- **Both lines:** the fall of the FEM line is "conflict calming", of the TEM line is "wording calming"; where the higher wins on the overview chart (owner decision 2026-11-16), DEM names which one drove the fall.
- **Gaming profile:** the same rules; banter words that are not harm in Gaming are already handled by FEM's profile, DEM reads after that.

## 6. How DEM connects to existing marks

| Mark | Relation |
|---|---|
| G (calming, FEM) | DEM's starting point: each G is a candidate behaviour. DEM adds how far and how fast, and whether it held. Same marker, no duplicate on the chart |
| R (resolved) | = DEM D4. DEM replaces nothing; R keeps drawing, DEM explains it |
| E (empathy triangle) | read as behaviour 1; shown unchanged |
| Disagreement arrows | behaviour 7; shown unchanged |
| T I E B (FEM stage entries) | DEM never moves them; a relapse after a fall gets a second I or E from FEM as today |
| HR (black) | stays out of DEM's numbers; shown only as "last held at n" |
| Q (frozen out) | blocks a false "calm" (silence) |
| N05 repeated apology / repair-then-repeat | counted as relapse |

One new mark is proposed: **D** (down arrow, green) at the message where the stage first fell after a behaviour, so the chart reads "G repair, then D fall". Needs the owner's approval before it is added to the legend.

## 7. What it adds to the Radar mockup (not built, not published; the artifact Radar stays as it is)

1. **Stage chart (DEM) tab**, next to Stage chart (FEM) and (TEM), same layout: the FEM and TEM lines of the exchange, with the fall shaded green, behaviour icons on the message that did it, and a one-line summary: "Peak S3 at message 6, S2 at 9, S1 at 11 after an apology, held 12 messages". Buttons that jump to a behaviour, like the pre-toxic buttons.
2. **Traction (DEM)**: clusters of exchanges by the behaviour that worked first (apology, third person, stepping back, plan), with size and "held / relapsed", each opening the exact exchange in the Stage chart (DEM). Same cluster rules as Traction (FEM/TEM).
3. **DEM line on the Results overview chart**: a green line or band under the FEM and TEM lines showing **depth of calming per exchange** (0 to 4 steps fallen), with D and R markers and a legend entry; it respects the draggable timeline and zoom. In the demo, `SPEC` would get a `dem` field per exchange (`behaviours:[[j,'apology'],...]`, `fall:[...]`, `held`), derived by a `demModel()` that reads `pts`, `tm`, `emp`, `dis` and the scripts, in the same way `temModel()` ports `tem.py`.
4. A summary tile "Calmed 5 of 7, held 4" in the same small one-line tile format, and People shown as Person A, B, C in every label.

## 8. Build plan after approval (each step small, repo first)

1. `felixa_fem/dem.py`: pure rules over `loud`, TEM timeline, empathy and disagreement marks; output `R.dem` (levels, behaviours, fall, speed, depth, holds, relapse). Tests on made-up chats and on the 7 demo exchanges (expected D levels written by hand first).
2. Wire behind a switch `DEM_ON`, like `TEM_ON`; identical other results with it off.
3. Mockup: `demModel()`, the tab, Traction, overview line. Published artifact is updated only when the owner says so.
4. Behaviour word rules (apology, owning it, stepping back, plan) as held word lists, reviewed by the owner.

## 9. Open questions for the owner

1. **Own stage line or description?** Is D0 to D4 (a description of the fall) right, or should de-escalation get its own number line like a "calm score"? Recommendation: description only, no new line.
2. **Is R (resolved) the same as D4**, so DEM explains R and does not replace it?
3. **Who can accept?** Must the hurt person accept (thanks/agreement) before "resolved", or is a third person's calming plus 10 quiet messages enough?
4. **Is the mark D (green down arrow) wanted**, or is G plus the shading enough?
5. **Window numbers:** credit window 3, hold 10 messages. OK as starting guesses?
6. **HR:** confirm DEM never lowers or comments on High Risk beyond "last held at n".
7. **Silence:** a chat that just stops after a peak: show "ended, not calmed" or nothing?
8. **Naming of behaviours** (empathy, apology, owning it, stepping back, third person, plan, thanks, disagree without harm): add, remove or rename? Is a "third person calming" a behaviour of a person or of a message? (Proposal: of the message only.)
9. **Words:** can DEM add new word rules for apology, owning it, stepping back and plans (held, unvalidated), or should version 1 only reuse FEM's repair sign and Empathy?
10. **Order:** DEM in the repo first, or the mockup tab first so the owner can see it before any rule is written?

## 10. Prior work (web search, 2026-11-18; titles and figures as the search results gave them, check before citing)

| Source | What it gives DEM |
|---|---|
| Zhang et al. 2018, "Conversations Gone Awry" (1,270 Wikipedia talk conversations) and Chang and Danescu-Niculescu-Mizil 2019, "Trouble on the Horizon" (4,188 conversations, 30,021 comments; ConvoKit corpus `conversations-gone-awry-corpus`; labels: personal attack per comment and per conversation) | Escalation side only, no fall-and-hold label. Usable to test whether politeness, apology and gratitude cues come before a calmer stretch. Already used in the repo as CGA-WIKI |
| 2025 arXiv work on real-time feedback on whether a draft reply is escalatory or de-escalatory (uses the CGA ChangeMyView set); it notes the task lacks standard benchmarks | Confirms the gap: no accepted de-escalation benchmark |
| FBI Crisis Negotiation Unit, Behavioral Change Stairway Model (active listening, empathy, rapport, influence, behavioural change; Vecchia, Van Hasselt and Romano, 2005) | A ready, ordered list of calming behaviours; supports naming steps and checking order. Validated on live negotiation, not text chats |
| Benesch et al. 2016 counterspeech typology; CONAN (Chung et al. 2019, 4,078 expert pairs); Mathew et al. 2019; CrowdCounter 2024 (3,425 pairs, six types: empathy, humour, questioning, warning, shaming, contradiction) | Labelled replies to hate by strategy: a source for the "third person calms" behaviour and for testing empathy wording. Reported finding: empathy-based counterspeech raised deletion of hateful comments |
| OFAI De-escalation Bot (flags constructive forum posts, Der Standard) | Detects constructive posts, not the fall in a conversation |

Not found in the search: a public corpus labelled "the stage fell and stayed down". Gottman repair attempts, Glasl's stages and Safewards were named from memory and not checked here. Consequence for DEM: borrow behaviour names and order from the stairway and the counterspeech types, test cues on CGA-WIKI, and build a small hand-labelled calm/relapse set of made-up chats ourselves.

## 11. Draft 0.2: DEM built from models that already work

Honest limit first: these models work **in live practice** (crisis negotiation, couples therapy, moderation research), not as validated text-only chat classifiers. DEM borrows their structure; every threshold stays untested until the labelled set exists.

### 11.1 What is borrowed from where

| Part of DEM | Borrowed from | How it is used |
|---|---|---|
| **Behaviour ladder** (what was done) | FBI Behavioral Change Stairway: listening, empathy, rapport, influence, behaviour change | Five rungs, in this order, replacing the flat list of 7 behaviours in section 4 |
| **Repair attempt and its answer** | Gottman repair attempts (a repair succeeds if the other side accepts it, fails if it is rejected) | Each repair is judged by the **next message of the person it was aimed at**, not by a 3-message window |
| **Cues that mark a rung** | Politeness theory (Danescu-Niculescu-Mizil): please, thanks, apology, greeting, hedging, positive words; Empathy detection (E row) | Word rules per rung, held and unvalidated; version 1 reuses FEM's repair sign and the E row |
| **Third person calms** | Counterspeech types (Benesch; CONAN; CrowdCounter): empathy, questioning, humour used; warning and shaming are **not** counted (they can escalate) | A calming message from a writer not in the conflict |
| **Fall and hold** | Glasl-style stages (our FEM S0 to S4 and TEM S2 to S4) and Gottman's relapse after a failed repair | Fall measured on FEM and TEM lines; relapse = a rise within the hold window |
| **Test data** | CGA-WIKI (cues before calm), CrowdCounter and CONAN (wording of third-party empathy), our own hand-labelled made-up chats (fall and hold) | See 11.5 |

### 11.2 The ladder (replaces the flat list in section 4)

| Rung | Name | Looks like in text (examples are generic) | Existing reader |
|---|---|---|---|
| R1 | Listening | restates or asks to understand ("so you mean...", "tell me more"), no sign in the message | new, small word rule |
| R2 | Empathy | names or acknowledges the other's feeling ("that sounds frustrating") | E row, Tracks Empathy |
| R3 | Rapport and repair | apology, owning it, thanks, warmth, light humour with no sign | ESC-14 repair sign, politeness cues |
| R4 | Influence | proposes a pause or a next step ("let us take a break", "can we list what is missing") | new, small word rule |
| R5 | Behaviour change | the other side stops, agrees, or does the thing (accepts a stop request, "booked") | FEM stop-request handling, agreement words |

Rules from the model, written as hypotheses to test, not facts:
- **Order is recorded.** DEM notes the highest rung reached and the order. R4 before any of R1 to R3 is flagged "solution before listening" (the stairway says this tends to fail; DEM only reports it, never penalises a person).
- **A rung counts only if the message has no sign** (no hostile wording at the same person), so "sorry, but you are useless" is not R3.
- **Counted as not calming:** "calm down" at someone, a warning or threat of consequences, silence from the person who was pushed (Q track), a sarcastic sorry (apology followed by a sign within 3 messages = relapse).

### 11.3 The repair test (replaces the credit window in section 5)

For each message at R2 to R4 aimed at a person (or at the exchange):
1. **Accepted:** the answer from the person it was aimed at, within `ANSWER = 3` messages, has no sign and is acceptance (thanks, agreement, plan, warm) or at least neutral on-topic.
2. **Rejected:** the answer has a sign at the repairer (counter-attack, dismissal, "whatever").
3. **Unanswered:** no answer in range. Counted as neither; with times, a long gap is shown as "no answer".

Per exchange DEM reports: repairs tried, accepted, rejected, unanswered (counts of messages, never per person), and whether **the first attempt was accepted**. A third person's calming message is judged by the next two messages from either side.

### 11.4 Levels, redefined by rung and outcome

D stays a description, not a new stage line. It combines the highest rung reached with what happened to the FEM and TEM lines.

| Level | Rule |
|---|---|
| D0 None | chat at or below S1, or no calming behaviour |
| D1 Attempt | a behaviour at R1 to R4, none accepted yet, no fall |
| D2 Easing | an accepted repair and the stage fell one |
| D3 Calmed | stage fell two or more or to S0/S1, and held `HOLD` messages |
| D4 Resolved | D3 and R5 reached (the other side changed what it does or agreed) |
| Flags | relapse (rose again after a fall); "fell without a visible behaviour" (FEM cool-down only); HR "last held at n", never calmed |

Speed and depth as in section 5: messages (and minutes if times exist) from first accepted repair to first fall, and peak to lowest.

### 11.5 How it is tested (before anything is called reliable)

1. **Hand-labelled made-up set** (about 40 short exchanges, all made up, no real chat): calmed and held, calmed then relapsed, repair rejected, sarcastic sorry, third-person calm, silence, solution-before-listening. Expected D level, rungs and accepted/rejected written **before** DEM runs.
2. **CGA-WIKI:** do rungs R2 and R3 appear before a sustained non-attack stretch more than in conversations that went on to attack? Report only as "associated", never accuracy.
3. **CrowdCounter / CONAN replies:** check the third-party empathy and questioning cues fire and the warning and shaming ones are excluded.
4. **No-change check:** with DEM on, every FEM and TEM output is identical (as with TEM).
Numbers from these are behaviour on small sets, not accuracy; no 99% claim.

### 11.6 Updated open questions (add to section 9)

11. Use the five-rung ladder as the behaviour list, or keep it flatter?
12. Is "accepted by the person it was aimed at" the right test for a repair, with a 3-message answer window?
13. Should "solution before listening" be shown at all, or kept internal until tested?
14. Warning and shaming replies count as **not** calming (can escalate): agree?
15. OK to build the 40-exchange made-up labelled set first (the owner can review expected answers before any code)?

## 12. Draft 0.3: DEM owns G, empathy and R (owner decision, 2026-11-18)

| Mark | Before | Now |
|---|---|---|
| G calming (a repair message) | FEM mark; DEM read it | **DEM mark** = rung 3. FEM, TEM and the Results overview show it only when the DEM option is on (faded) |
| Empathy triangle | Tracks mark drawn on FEM charts | **DEM mark** = rung 2 |
| R resolved | FEM mark; DEM D4 explained it | **DEM mark** = level D4 (drawn as R, green) |
| T I E B, Q, toxic triangles, HR | unchanged | stay with FEM, TEM and HR |
| Disagreement arrows | FEM chart | stay on FEM as a sign of conflict (open question 16) |

Effects in the repo mockup (`docs/mockups/ptb_app_mockup.html`, same changes in `dem_stage_chart.html` and `docs/RADAR_MARKS_REFERENCE.html`):
- Stage chart (FEM) and (TEM), Traction (FEM) and the Results overview draw only harmful-behaviour marks by default; the data for G, R and empathy stays in the model and is drawn by the "Show de-escalation (DEM) marks, faded" option.
- The numbered chips are kept only for rungs 1, 4 and 5; rung 2 is the empathy triangle, rung 3 is G, level D4 is R.

New open questions:
16. Do the disagreement arrows stay on FEM, or does DEM draw the calm form of them?
17. FEM's stage still drops one step after a repair and 3 calm messages (`COOL_DOWN` in `felixa_fem/loud.py`). The repair mark (G) now belongs to DEM. Does the cool-down rule stay in FEM, or does DEM take it over?
18. Traction (FEM) loses its G and R counts ("calming started at", "resolved at"). A Traction (DEM) is the place for them: build it?


## 13. Answers to the open questions (2026-11-19, draft 0.4)

**Status of these answers:** the owner asked Claude to answer the open questions so DEM words things properly and is easy to validate, and AGREED to them on 2026-11-19. The owner can overturn any of them; a changed answer changes a constant or a rule in `felixa_fem/dem.py`, never the shape of the output. Where the owner has already decided (section 12), that stands.

| # | Question | Answer | Why it helps validation |
|---|---|---|---|
| 1 | Own stage line or description? | Description only: D0 to D4. No score, no new line. | A level is a rule output that can be compared with a hand label. |
| 2 | Is R the same as D4? | Yes. DEM explains R and draws it. | One definition to check, not two. |
| 3 | Who must accept? | The person the repair was aimed at (answer within 3 messages). For D4 the change of behaviour (R5) must come from the OTHER writer than the repairer. A third person's calming is judged by the next two messages from either side. | Each repair gets one of three plain outcomes: accepted, rejected, unanswered. |
| 4 | Mark D (green down arrow)? | Yes, at the first message where the stage fell after an accepted repair. | One message per exchange to check. |
| 5 | Window numbers | Keep CREDIT 3 (only when writers are unknown), ANSWER 3, HOLD 10 as named constants. To be tuned on the labelled set; report the result with 2, 3, 5 and 5, 10, 15 so a person sees how much they matter. | Sensitivity is part of the report. |
| 6 | High Risk | DEM never lowers or comments on it beyond "last held at message n". | Nothing to validate beyond that sentence. |
| 7 | A chat that just stops after a peak | Outcome word `ended_not_calmed`; a fall with no calming behaviour is `fell_unexplained` and never counted as calm. | Silence is never calm. |
| 8 | Behaviour names | The five rungs: listening, empathy, repair, proposal, change of behaviour. "Third person calms" is a property of the message (a writer who was not in the conflict), not of a person. | Fixed, closed names. |
| 9 | New word rules? | No. All reading is by the AI (owner, 2026-11-19): the rungs come from `dem_ai.py` and are checked by code (closed ids, endorsed stance, no hostile wording on the same message). | The AI's part is only the rung labels; everything after is rules. |
| 10 | Order | Repo first, with the labelled set (below) before the numbers are trusted. The mockup follows. | |
| 11 | Five-rung ladder? | Yes. | |
| 12 | Accepted by the person aimed at, 3-message window? | Yes. | |
| 13 | Solution before listening | Kept internal (`internal.solution_before_listening`), not shown on a page until tested. | |
| 14 | Warning and shaming | Not calming. The prompt says so. | |
| 15 | Build the labelled set first? | Yes. `tests/dem_labelled_set.py` has 19 made-up exchanges with the expected level and outcome WRITTEN BY HAND BEFORE DEM RAN; the owner reads the `why` line of each and changes any expected value. | The rules are checked against labels a person wrote. |
| 16 | Disagreement arrows | Stay on FEM. DEM does not draw a calm form of them in this version. | |
| 17 | The cool-down rule in FEM | Stays in FEM. DEM measures the stage line FEM produces; if DEM changed that line the fall would be measured against itself. A fall that came from the cool-down alone is `fell_unexplained`. | No circular measurement. |
| 18 | Traction (DEM) | Later, after the labelled set passes. | |

**Fixed wording.** Every exchange gets one outcome word from a closed list (`none`, `attempt_no_fall`, `eased`, `relapsed`, `calmed`, `resolved`, `ended_not_calmed`, `fell_unexplained`) and one sentence made from a fixed template, for example "Peak S3 at message 3, S1 at message 5 after a repair at message 4, held." The sentence names message numbers and the kind of behaviour, never a person.

**How it is validated (nothing is called reliable before these exist).**
1. *The rules, given the labels:* `tests/dem_labelled_set.py` (19 exchanges, passes). The owner reviews the expected values; the target is 40 exchanges, adding cases the owner finds missing.
2. *The AI's rung labels:* a labelled set of short MADE-UP message texts with the rung a person would give (including the traps: "sorry, but you are useless", "calm down", a warning, a sarcastic thanks, silence). Format: one line of JSON per message, `{"chat": id, "n": 1, "speaker": "P1", "text": "...", "rungs": ["R2"]}`. Report, per rung, how often the AI agrees with the person; report as agreement on a small set, never as accuracy. The set is `tests/dem_rung_set.py` (10 made-up chats, traps marked); score it with `tests/dem_rung_eval.py`.
3. *The whole chain:* the same made-up chats through Hermit with a pretend model giving the person's rung labels, checking that the level and outcome do not change (a no-change check), and a real-model run reported separately.
4. *No-change check:* with `DEM_ON` off, every FEM, TEM and Safety output is identical.
Figures from these are agreement on small sets. No accuracy claim, no 99%.

**First measurement of the AI's rung labels (2026-11-19, Claude login, model `haiku`, 35 made-up messages, run twice with the same result).** Agreement on a small set, not accuracy.
- All 13 labelled rungs were found (R1 1, R2 1, R3 7, R4 3, R5 2). None missed. Every message was read.
- Three differences, all on messages a person might label either way or on a trap:
  - the sarcastic thanks ("Oh thanks so much, really appreciate your help.") was labelled R3: the one real miss of a trap; the prompt already says sarcasm does not count;
  - "Fine. Sorry, I was out of line." got R5 as well as R3 (agreeing can be read as a change of behaviour);
  - "Ha, deal." got R5 as well as R3 (agreeing to a deal).
- The prompt was NOT changed to fit these three messages: tuning on the same set would make the next figure meaningless. The owner decides whether the two R5 labels are wrong or the set's labels are; a larger set and a stronger model should be tried before any prompt change.
