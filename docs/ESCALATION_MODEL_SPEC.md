# Escalation model: specification and validation protocol (draft 0.1, 2026-11-12)

Status: **a design to test. Nothing in this file is built.** The live model is FELIXA Core 0.1.0 with policy `esc-policy-0.2` (`docs/ESCALATION_CORE.md`). This file does not change it. No Core code is edited until the owner approves each step in section 10.

Goal (owner, 2026-11-12): the most reliable escalation model for any exchange between two or more people. What we can promise: a model with a small, written-down context part, tested on settings it has not seen. What we cannot promise: "most reliable", "context-free", or any accuracy figure before the test. No 99% claim, ever.

## 1. The algorithm in one picture

```
Chat -> 1 READ (8 signs per message) -> 2 WARN (two signs together)
     -> 3 STAGE (S0 to S4, flags Y and R) -> 4 REPAIR (flag G)
Context dial: moves thresholds only.   B lane (High Risk): separate, held for a human.
```

## 2. Sources of each sign

| Sign | Taken from | Core code today |
|---|---|---|
| 1 Getting harder | Pruitt and Rubin (light to heavy tactics) | ESC-11 (live) |
| 2 Issue spreads | Pruitt and Rubin (narrow to wide) | none (new) |
| 3 Aims at the person | Pruitt and Rubin (issue to person) | ESC-02, ESC-05 (live) |
| 4 More join in | Glasl (coalitions), Pruitt and Rubin | ESC-09, ESC-10 (live) |
| 5 Contempt | Gottman | none as a sign (new); partly ESC-01, ESC-03, ESC-05 |
| 6 Pressure | Glasl (pressure, threats) | ESC-04, ESC-06 (live) |
| 7 Hit back | Glasl, Pruitt and Rubin (the spiral) | ESC-08 (live) |
| 8 Stop ignored | our Core | ESC-13 (live) |
| Repair | our Core | ESC-14 (live) |

Left out on purpose: Glasl steps 1 to 3 and 7 to 9 (inner states a chat does not show), Pondy's hidden phases, toxicity scores as a stage (they stay input only). Quiet signs from Pondy (sulking, short answers, growing silence) are a **candidate** sign 9, tested alone and kept only if they help.

## 3. The signs: definitions and examples

A sign is present only when a message is read as **endorsed** (not quoted, joked, fiction or reported), has a **known target** (another person in the chat), and the words are in the message. The AI may propose, the server checks (same rule as today). Strength: 0 none, 1 mild, 2 clear, 3 severe (Core scale).

1. **Getting harder.** A later message to the same person is stronger than an earlier linked one. *"That's wrong." then "You never listen." then "You're useless."*
2. **Issue spreads.** A fight about one thing grows to everything: "always", "never", "and another thing", old matters pulled in. *"You were late today." then "You're always late, and last week, and the invoice too."* Benign twin: "always" in praise, or a list of tasks.
   How it is read (proposal, word rules first, AI may propose and the server checks): in a message aimed at a person who is already in a hostile exchange, at least one of (a) a sweeping word about the person ("always", "never", "every time", "as usual", "once again"), (b) an old matter pulled in ("last week", "remember when", "you also", "and the invoice"), (c) a second, new complaint added to the first ("and another thing", "on top of that"). The first message of the exchange cannot be sign 2, because there is nothing narrow to widen yet. It counts only if an earlier harmful message to the same person was about one thing. Strength is 1 alone and 2 together with a personal attack. It belongs to the **growth** group, so with a two-way or multi-writer sign it gives S3 (section 4). To be tested alone (section 9, metric 4): precision on "always/never" is the known weak point, and it is dropped if it does not help.
3. **Aims at the person.** The attack moves from the idea or act to who the person is. *"This plan fails." then "You're an idiot."*
4. **More join in.** A second or third writer sends harmful messages at the same target. Counts only if the target is the same and the writers are different.
5. **Contempt.** Mockery, sneer, put-down, eye-roll in words. *"Wow, genius move."* *"Of course you did."* Banter level applies (section 6).
6. **Pressure.** A demand repeated or strengthened after a refusal, an ultimatum, a threat of a consequence. Real danger words go to the B lane, not here.
7. **Hit back.** Two people send hostile messages to each other (at least one at strength 2 or more, as in policy 0.2).
8. **Stop ignored.** The harm goes on after an explicit stop or boundary ("Please stop").
- **Repair.** Apology, owning it, "I'll stop", listening, a restart. Needs a link to the earlier harm.

Each sign has a hostile case and a **benign twin** in the tests, as in the Core.

## 4. How the stages follow

Signs fall in three groups: **act** (3, 5, 6), **growth** (1, 2, 4), **two-way** (7, 8).

| Stage | Rule (proposal) |
|---|---|
| S0 constructive | No sign. |
| S1 tension | Only mild signs (strength 1) or quiet signs. One sign alone, no reply. |
| S2 hostile incident | One clear sign (strength 2 or more) from an act sign (3, 5 or 6). |
| S3 escalating conflict | Signs from **two different groups** in the same exchange, within the window, and at least one is two-way or has more than one writer. |
| S4 breakdown | S3, plus the exchange splits into camps, or threats both ways, or stop ignored with hit back. |

This is stricter than "one predicate" for S3 and is the main change to test. Policy 0.2 reaches S3 by one predicate. The test compares both.

**Early warning (amber "watch"):** while the stage is S0 or S1, two signs of any kind appear within W messages (W = 6, provisional). It is shown as a watch mark, not as a stage.

**Flags:**
- **Y** (starts): the first message of the exchange that carries a sign, for exchanges that later reach S2 or higher (as today). A single mild dig with nothing after it gets no Y.
- **R** (feeds itself): the first message where the stage becomes S3 or S4.
- **G** (calming): a repair message after stage S1 or more. The stage drops only after three messages with no sign (cool-down, provisional). "Resolved" is shown only when the other side accepts.
- **B** (High Risk): see section 7.

Y, R and G are marks on messages. They are read after the fact and are never a forecast.

## 5. Early warning is not a forecast

The Core says on purpose: no probability of future escalation. The "watch" mark only says two signs are together now. It is **tested separately** as an early-warning claim: how often it appears before an exchange labelled S2 or higher, and how often on exchanges that never rise. It stays report-only until that is measured.

## 6. The context dial

Three positions: Strict, Standard (default), Relaxed. It moves **thresholds only**. It never changes what a sign means, never moves B, never moves the stage names.

| What it moves | Strict | Standard | Relaxed |
|---|---|---|---|
| Mild dig said with laughter or fondness (sign 5) | mild provocation, counts for S1 only | not counted | not counted, unless the other objects |
| Window W for two signs | 8 | 6 | 6 |
| Signs needed for S3 | two groups | two groups | two groups and one objection or repeat |

This is the banter level of the live app. The Standard default stays byte for byte as in the Core. Dial settings by Context (online community Relaxed, customer service and public institutions Strict, others Standard) are the current choice and are tested by the cross-setting test, not assumed.

## 7. The B lane (High Risk)

Separate from the stages. It comes only from the High Risk (Safety) module (coercion and danger behaviours D01, D02, D03, D07, D15, D16 reach black flags; questions never do). It sits on the last message of the match, is always HELD for a human, and never moves a stage. A stage never creates a B. The dial does not move it. Words about danger go to the hand-off screen and are never read by a model.

B gets its own labels and its own agreement and false-alarm numbers (section 9).

## 8. Labelled corpus plan

**Settings (five or more, so one can be left out):**
1. Online or gaming community chat.
2. Workplace or team chat.
3. Customer service or public-institution exchanges.
4. Family and friends group chat.
5. Public comment threads or forum discussions (public datasets whose licence allows this use; to be checked, not assumed).
6. (optional) Two-person messages, for example couples or neighbours.

**Size:** at least 60 exchanges per setting, at least 300 in all, with a mix of calm, tense, escalating and repaired exchanges (do not collect only fights, or false alarms cannot be measured).

**Data rules:** real chats only with consent and masking (as in PTB: pseudonyms, nothing kept unless the person keeps it). Made-up chats help for tests but are **not** counted in any score, because the rules were tuned on them (circular). The 12 made-up chats already in `evals/labelling_set/` stay a development set.

**Labelling:** two people label independently, with a written guide and no model output shown. They mark, per exchange: stage (S0 to S4), the Y message, the R message, each message's signs and strength, repair messages, B messages. A third person decides disagreements, and the original two labels are kept. At least 20% of exchanges are labelled by both. Claude's labels never count as human labels.

**Splits:** development set (used to write the rules), and **one frozen test set per setting that nobody looks at while writing the rules**. Rules are written on four settings and tested on the fifth, rotated five times.

## 9. Metrics

1. **Agreement between the labellers:** Cohen's kappa, weighted for stages (distance counts), and Krippendorff's alpha. Measured first. If it is below the gate, the guide is rewritten and the model is not scored.
2. **Stage match:** exact match and within one stage, per exchange, against the adjudicated label.
3. **Escalation-point detection:** for Y and R, the share where the model's message equals the label, and within one message. Also false Y and false R (flags on exchanges labelled never above S1 or S2).
4. **Signs:** precision and recall per sign, on messages. Each sign is also tested **alone** (remove it, measure the change). A sign that does not help is dropped.
5. **Early warning (report only):** share of S2-or-higher exchanges that had a watch mark before the first S2 message, and share of calm exchanges with a watch mark.
6. **B lane:** precision and recall of B messages against labels, and the share held for review.
7. **Calibration:** the model gives stages and flags, not percentages, so calibration means the table of "what the labels say when the model says S3" per setting. A number such as a percentage is shown only after this table exists.
8. **Cross-setting:** every metric above reported per left-out setting, plus the **worst** setting. The mean alone is never the headline.
9. **Reading comparison:** policy 0.2 against the proposal (section 4) on the same test set, same labels.

## 10. Targets (proposed; the owner approves, then they are frozen with a date BEFORE any test data is opened)

| Metric | Gate or target |
|---|---|
| Labeller agreement (weighted kappa on stage) | gate: 0.60 or more, else rewrite the guide and relabel |
| Stage match within one stage | 85% or more on the mean, and no left-out setting below 75% |
| Stage exact match | report; aim 60% or more |
| Y within one message | 70% or more |
| R within one message | 60% or more |
| False R (R on exchanges labelled never above S2) | no more than 20% of flags |
| B lane | recall reported; false alarms reported; no target before the first labels |
| Early warning | report only |
| Beating the live model | the proposal must be better than policy 0.2 on stage match and false R, or it is not adopted |

These numbers are starting guesses, not facts. If the labellers cannot reach the gate, the targets are set lower or the claim is dropped, and the document says so. A model that misses a target is reported as missing it.

## 11. Limits (always shown with any result)

- It reads **messages**, not people. It says nothing about intent, personality or the future.
- It is not "context-free". The dial is small and written down, but the setting still matters. The cross-setting test measures how much.
- A chat of one language or one platform may not match another (slang, emojis, translations). Each language is its own test.
- A message with sarcasm or in-group humour can fool the rules. The AI may propose, but the server decides and anything unread is "not read", never "calm".
- Public datasets differ from private chats.
- No claim of validated accuracy until section 9 is done on a frozen test set. Even then, only the measured numbers are stated, with their ranges.

## 12. Steps to adopt (each needs the owner's yes; the Core is not touched before)

1. Owner approves the targets (section 10) and the labelling guide.
2. Build the labelling guide and labelling page (sections 3 and 8). Collect the data. Measure agreement first.
3. Write the new signs (2 issue spreads, 5 contempt, optional 9 quiet) as word-rule candidates with benign twins, in the adapter, not in the Core definitions.
4. Add the S3 rule of section 4 and the "watch" mark as a **separate policy version** (`esc-policy-0.3`), selectable next to 0.2.
5. Run the cross-setting test once. Compare with 0.2. Report all numbers, including misses.
6. Adopt or drop per the targets.

Coordination: another session changes the Core, the Disagreement tab and `evals/labelling_set/`. Steps 3 and 4 are done only after that session has finished, or together with it.

## 13. What is live, built, not built

| Part | State |
|---|---|
| Core 0.1.0, policy 0.2, signs 1, 3, 4, 6, 7, 8 and repair, Y and R and G flags, banter level, B from High Risk | **live** (uncalibrated, no human labels) |
| Signs 2 and 5 as signs, quiet signs, the "watch" mark, the two-group S3 rule, policy 0.3 | **not built** |
| Labelling guide, labelling page for five settings, two human labellers | **not built** |
| Cross-setting test, agreement numbers, any accuracy figure | **not done** |
