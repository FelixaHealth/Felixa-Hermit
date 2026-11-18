# DEM: De-escalation Model (design note, draft 0.1, 2026-11-18)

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
