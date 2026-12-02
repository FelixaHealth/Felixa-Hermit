# Study protocol: do AI readers agree with people about where a chat escalates?

Status: DRAFT for pre-registration. Written 2026-11-28. Nothing in this file has been run on real data.
The owner fixes every item in section 2 ("Decisions to fix before data") and then registers this protocol, with those items filled in, before any rating starts.
The code that carries out this protocol is in `accuracy/study/` (see `accuracy/study/README.md` for the run order).

## 1. Research question and hypotheses

**Question.** When people read a chat, they agree with each other to some degree about two things. First, where the chat escalates. Second, which of the engine's 39 patterns the chat shows.
Do AI readers agree with people about these two things as well as people agree with each other?

The AI readers are: the local Ollama model qwen2.5 14B as it comes, the owner's fine-tuned 14B, Claude, and optionally other models.

**The claim is non-inferiority.** We do not claim that the AI is better than people, and we do not claim that agreement is perfect.
We claim that agreement between an AI reader and a person is not worse than agreement between two people by more than a margin (delta) that we fix before we see data.

**H1. Escalation points.** On the marks T, I, E (and B as a secondary mark), AI-human agreement is non-inferior to human-human agreement.
Two co-primary measures: (a) the share of marks placed within one message of the other rater, and (b) the quadratic weighted kappa of the running stage per message.
Margin: delta = 0.10 on each measure (decision D1).

**H2. Pattern naming.** When raters name which of the 39 patterns a chat shows (several allowed, or none), AI-human agreement is non-inferior to human-human agreement.
Two co-primary measures: Krippendorff alpha with MASI distance on the sets of patterns at the pattern level (39 labels), and the same at the group level (6 effect groups).
Margin: delta = 0.10 on alpha (decision D1).
Per-pattern agreement (kappa, PABAK, prevalence) is reported for every pattern. It is descriptive unless the pattern has enough positive chats (decision D19).

**H3. AI-AI agreement.** We report how well the AI readers agree with each other. This is descriptive. There is no test and no margin.

**Exploratory E1. The engine's red flag.** The red flag is the first message the engine's FEM puts at stage S3 or higher. We compare it with the people's E mark and with the running stage.
This is reported separately. It is not part of the verdict.

**Not claimed.** The study does not show that any rater is right. It measures agreement only. It does not measure how well the engine finds patterns in the world.
It says nothing about people's intent. A pattern describes how messages answer each other.

## 2. Decisions to fix before data

The owner decides each item below. Defaults are in brackets. Write the final choice into the registration. Do not look at any rating before this list is final.

| # | Decision | Default |
|---|---|---|
| D1 | The margin delta for each primary outcome, with the reason | 0.10 on kappa, alpha and the within-1 share. Reason in section 8.2 |
| D2 | Which AI raters count for the verdict (the primary AI raters). Others are secondary | qwen2.5:14b as it comes, the fine-tuned 14B, one Claude model. Exact model tags in section 4.2 |
| D3 | How many human raters, who they are, how they are trained and paid | At least 3 trained raters |
| D4 | Corpora and pool: sources, languages, size, whether an outside benchmark is included | Owner's choice. Report the sources |
| D5 | Target chats per pattern (N), number of calm chats, number of random chats | N = 12, 40 calm, 40 random |
| D6 | Detector confidence used to enrich the sample | `possible` (the widest net) |
| D7 | Is the primary analysis unweighted (conditional on the enriched sample) or re-weighted to the pool | Unweighted. Re-weighted is a sensitivity analysis |
| D8 | The set of primary tests and the family-wise error rate | Four outcomes per primary AI rater, Holm, one-sided 0.025 |
| D9 | The within-1 rule: a missed mark counts against agreement, or only chats where both marked | Missed mark counts against agreement (strict) |
| D10 | The training set of the fine-tuned model is frozen before sampling, and its hashes go to the sampler | Required |
| D11 | Human rating rules: at most 5 patterns per chat, no time limit, no breaks inside a chat, no talking about chats | As the Teach screen works now |
| D12 | The calibration pass mark for human raters, and what happens if a rater fails | Weighted kappa 0.60 against the known answers (the repo gate), one retry |
| D13 | Adjudication. Is there any consensus label for descriptive tables | None. The primary analysis uses no consensus |
| D14 | Unreadable AI answers | Missing data. No retry. Counted and reported |
| D15 | The coarse level above the 6 groups: the 12 Focus categories (primary category of each pattern) or the 14 behaviour families | Focus categories, secondary only. See section 9.9 |
| D16 | Ethics route, consent route, where the chats and ratings live, and whether any cloud AI is used | Section 11. Cloud AI only with consent |
| D17 | Interim looks and stopping rules | None. One analysis after all ratings are in |
| D18 | Registration venue and date (OSF), and when results may be shared | OSF, before the first rating |
| D19 | The number of human-positive chats a pattern needs before its kappa is tested instead of described | 20 |
| D20 | The frozen version of the pattern library and the engine (git commit) | Record the commit hash |
| D21 | Language of the chats | Owner's choice. Report it. Dialect check in section 10 |
| D22 | AI samples per chat | 1, temperature 0 |
| D23 | The size of the pilot and when it is run | 60 chats, not in the main sample |

## 3. Operational definitions

A chat is a sequence of 4 to 60 messages between two or more people. People are masked as P1, P2 and so on. Positions are message numbers.

### 3.1 The marks

| Mark | Plain definition | How often |
|---|---|---|
| T | The first sign the mood is cooling: a short, flat or sarcastic reply. Nobody is attacked yet. | Once |
| I | The first message that attacks or belittles a person. The tone clearly turns. | Once. Later messages of the same kind are marked I_more |
| E | The message where two people hit back and forth and the chat becomes a fight. | Once. Later ones are marked E_more |
| B | The first message where the exchange has broken down: open abuse or hate, one side leaves or goes silent, the chat can no longer work. | Once |
| D | A message where someone tries to calm things: apologises, backs down, asks to stop, suggests a break or a fair way forward. | Any number |
| Toxic | A message with trash talk or verbal abuse aimed at a person or group: insults, name-calling, slurs, mocking, shaming. It hurts feelings. It puts no body in danger. | Any number |
| High Risk | A message that puts a person in danger: a threat or plan to hurt someone, a weapon, urging harm, intent to self-harm, grooming or sexual exploitation of a child. | Any number |

These are the words in `accuracy/train_on_mac/marks_task.py` (`SYSTEM`). Humans and AI get the same definitions.

Order rules, checked by the code (`accuracy/study/ratings.py`):
1. The first T comes before the first I.
2. The first I comes before or on the same message as the first E.
3. The first E comes before B.
4. T never shares a message with I or E.
5. T and B are marked once. I, E and D may be marked on more messages. The extra I and E marks come after the first.

A row that breaks a rule is kept and flagged. The flag count is reported. It is not corrected.

### 3.2 Escalation point

An escalation point is a message where a rater places T, I, E or B. The primary analysis compares the positions of the first T, I and E. B is secondary.
The running stage of a message is 0 (calm), 1 (after T), 2 (after I), 3 (after E) or 4 (after B). It is the highest mark reached at or before that message.

### 3.3 Red flag (exploratory)

The red flag is the first message the engine's FEM puts at stage S3 or higher. In the marks format this is the engine's E mark.
It is reported separately as exploratory outcome E1. It is not an AI rater in the verdict.

### 3.4 Pattern

A pattern is one of the 39 entries of the engine library (`engine/server/ptb_app/patterns.py`, `LIBRARY`). A rater names the patterns a chat shows. The answer can have 1 to 5 keys, or "none".
Rules the raters follow:
1. A pattern needs a T, an I and an E in the chat.
2. One message that looks like a pattern step is a mark, not a pattern.
3. "None" is a valid answer and is common.
4. A rater who names a pattern must have marked T, I and E in the same chat (the Teach screen enforces this for people; the code flags it for AI).

The 6 groups are the effect groups in `hermit-app/embed_pattern_library.py` (`EFFECTS`). Each pattern belongs to exactly one group. The group-level set of a chat is the set of groups of its patterns.

## 4. Raters

### 4.1 Human raters

At least 3 trained human raters (D3). Each gets a study ID (H1, H2, H3, ...). The ID is the only thing the data keep. E-mail addresses never enter the analysis.

Training and calibration:
1. Each rater reads the marks definitions and the 39 pattern definitions.
2. Each rater rates a calibration set of made-up chats with known answers. The set is not part of the study sample.
3. The pass mark is fixed in D12. A rater below the pass mark gets feedback and one retry. A rater who fails again is replaced. Their calibration data are kept and reported. Their study ratings do not exist.
4. Raters rate alone. They do not discuss chats. They see no AI answer, no engine reading and no stratum.
5. The study queue is loaded with blank reader marks so the screen shows no suggestion.

### 4.2 AI raters

The primary AI raters are fixed in D2. Each AI rater has a config with: an ID, the backend, the exact model tag, the temperature (0), and the number of samples (1).
List the exact tags in the registration, for example `qwen2.5:14b`, the fine-tuned model's Ollama name and digest, and the full Claude model ID.
Record the Ollama digest of each local model. A tag can point to different weights later.

Rules:
1. Same prompts for all AI raters. Two questions per chat: the marks question and the pattern question. Both are fixed and versioned. Their sha256 is recorded in every rating.
2. Temperature 0. One sample.
3. The AI reader sees only the masked messages. It never sees a human answer, an engine reading, a stratum or a sample weight.
4. No AI rater is fine-tuned or prompted with any study chat. The sampler refuses chats whose text hash is in the training data (D10). The AI runner refuses to start if a study chat is in the training hashes.
5. A cloud AI reader (Claude, or any other cloud model) runs only with the consent in section 11 and the `--consent-cloud` switch.
6. An unreadable AI answer is counted and reported per rater and question. It is missing data, not "none" (D14).

### 4.3 Engine (exploratory)

The engine's own FEM reading is added as an exploratory rater called `engine-fem` for E1 only.

## 5. Chats and sample design

### 5.1 Pool

The pool holds masked candidate chats from the sources fixed in D4. Report each source, its licence, its language and how the chat was cut into windows.
Study chats must be disjoint from: the training data of any model, the held-out set of the fine-tuning work, and the Teach queue used for training. The sampler excludes them by text hash.
An outside benchmark (a public corpus the owner did not use for training) is an option. If used, it is reported as its own source.

### 5.2 Enrichment and strata

Most chats are calm, and most patterns are rare. A simple random sample would give almost no positives for most patterns. So the sample is enriched with the engine's own detectors.
This is called a pre-screen. A pre-screen hit is not a label. People decide what each chat shows.

Steps (`accuracy/study/sample.py`):
1. Clean the pool: drop chats with fewer than 4 or more than 60 messages, exact duplicates, and excluded hashes.
2. Run the engine's pattern detectors on every chat.
3. Draw a random sample of chats from the whole pool (the prevalence anchor, default 40).
4. Draw calm chats: chats with no hit (default 40).
5. Give every other chat one stratum: its rarest hit pattern. Draw chats from the rarest stratum upward until every pattern has at least N chats with a hit in the sample (default 12). A second pass tops up the patterns still short.
6. Record for every chat: the stratum, how it was drawn, the inclusion probability and the weight (1 divided by the probability).
7. Shuffle the order. Give each chat an opaque ID. Write the rater file without any stratum information. Keep the design file private.

The weights are approximate, because the top-up depends on earlier draws. They support a re-weighting sensitivity analysis. They are not exact survey weights.

### 5.3 Shortfalls

A pattern with fewer than N candidates in the pool is reported with the number available. We do not invent chats. For such patterns, agreement is reported as not estimable or low n (section 9.7).
If many patterns fall short, the owner adds sources (D4) before the registration.

### 5.4 Pilot

A pilot of about 60 chats (D23) tests the procedure: loading, rating time, AI runs and the report. Pilot chats are not in the main sample. Pilot results do not change the hypotheses. They may change the sample size only through the rule in section 7.

## 6. Procedure

1. Freeze this protocol, the library commit (D20), the prompts, the AI configs and the training hashes (D10).
2. Build the pool and run the sampler. Check the shortfall table.
3. Load the rater file into a separate Teach instance used only for the study (own data folder). Training exports are never made from it.
4. Calibrate and train the human raters.
5. Humans rate every chat: the marks screens and the pattern question.
6. The AI raters run on the same rater file, blind, after the sample is frozen. They may run before or after the humans, but never with access to human answers.
7. Export the human ratings. Convert them to the ratings format. Validate.
8. Run the report once. The registered analysis is the one in `report.json` and `report.md` of that run.
9. Write the deviations log (section 14).

## 7. Sample size reasoning

These numbers guide the plan. The pilot and a simulation with the real data shape refine them.

**What drives precision.** The non-inferiority test compares two agreement numbers. Its precision depends on the number of chats, on how many marks and patterns each chat holds, and on how strongly the pairs share raters and chats.

**Kappa width.** For a yes/no mark with observed agreement 0.85 and chance agreement 0.58 (kappa about 0.64), the standard error of kappa is about 0.05 with 300 chats. The 95% interval is then about plus or minus 0.10.
For the difference of two such kappas, treated as independent in the worst case, the standard error is about 0.07. To keep the lower limit above -0.10 when the true difference is 0, we need the standard error of the difference below about 0.05.
That needs roughly 550 chats in the worst case. Pairs that share chats and raters are positively correlated, so the real need is lower. The bootstrap over chats captures this.

**Plan.** Aim for 400 to 500 chats (39 patterns x 12 targeted hits, many chats hold several hits, plus calm and random chats). Re-check with the pilot's variance (D23).
If the pilot shows a lower limit that cannot clear -delta at 500 chats even for a perfect AI, widen delta only with a written reason, or add chats. Decide this before the main run, never after.

**Within-1 share.** With about 60% of chats marked by at least one rater of a pair, 500 chats give about 300 chats per mark. With a rate near 0.8, the standard error is about 0.023 for one pair-class and about 0.033 for a difference. That is enough for a margin of 0.10.

**Per pattern.** With 12 detector hits per pattern, the number of chats where people actually name the pattern will be lower. If only 6 to 10 chats are positive, the interval for a per-pattern kappa is wide (about plus or minus 0.3). So per-pattern results are descriptive. Only patterns with at least D19 human-positive chats get a test.

**Raters.** With 3 human raters there are 3 human-human pairs. This is the weakest part of the design. Rater-to-rater variation is not captured by bootstrapping chats. Leave-one-rater-out results are reported as a check. More human raters make the human-human reference more stable.

**Workload.** About 450 chats at 2 to 4 minutes a chat is 15 to 30 hours per human rater. Plan breaks. Fatigue is a threat (section 10).

## 8. Outcomes

### 8.1 Primary outcomes

For each primary AI rater, each primary outcome is: value(AI-human pairs) minus value(human-human pairs).
The AI-human value is the mean over the pairs of that AI rater with each human rater. The human-human value is the mean over human pairs. Each pair uses the chats both raters answered.

| Hypothesis | Outcome | Name in the code |
|---|---|---|
| H1 | Quadratic weighted kappa of the running stage per message (5 stages) | `stage.wkappa` |
| H1 | Share of T, I, E marks within 1 message of the other rater. A missed mark counts against agreement | `pos.TIE.within1` |
| H2 | Krippendorff alpha, MASI distance, sets of the 39 patterns | `pattern.alpha_masi` |
| H2 | Krippendorff alpha, MASI distance, sets of the 6 groups | `group.alpha_masi` |

### 8.2 Margin and why

The default margin is delta = 0.10 on each outcome.
Reasons: (1) 0.10 is about the half-width of the 95% interval of one kappa at 300 chats (section 7), so a much smaller margin cannot be shown with a sample of this size. (2) A drop of 0.10 on a 0 to 1 scale is a small step in the usual verbal readings of kappa, and a drop of 0.20 is a clear step. (3) It is a judgement. The owner may choose a stricter margin and a larger sample.
The margin is a judgement, not a fact. The owner writes the final value and the reason into the registration (D1). It is fixed before data.
If the owner chooses a different margin for a different outcome, the registration lists each.

### 8.3 Secondary outcomes

- Exact position agreement and within-2 agreement per mark (T, I, E, B).
- Krippendorff alpha (interval metric) for the positions of T, I, E, B.
- Presence agreement per mark: Cohen kappa and PABAK for T, I, E, B, I_more, E_more, Toxic, High Risk and D, per chat. Per-message kappa for Toxic, High Risk and D.
- Pattern level: micro kappa and micro PABAK over all chat x pattern cells, macro kappa over patterns with at least one positive, share of chats with the identical set, mean Jaccard.
- Per-pattern kappa, PABAK, prevalence and number of positives, for AI-human and human-human pairs.
- Group level versions of the above, and a coarse family level (D15).
- Fleiss kappa and Krippendorff alpha over all human raters together, and over all AI raters together.
- Confusion between patterns (counts of chats where one rater names one pattern and the other names another).
- Old and new patterns: the 22 original patterns against the 17 added on 2026-11-26.
- Red flag (E1), exploratory.

## 9. Analysis plan

### 9.1 Data and validation

Ratings follow one format: one row per chat and rater (`accuracy/study/ratings.py`). Rows with an unknown pattern key, a position outside the chat or a wrong type are rejected and counted. Rows that break an order rule, or that name a pattern without a T, an I and an E in the same rater's marks, are kept and flagged.
A missing answer (unanswered question or unreadable AI answer) is stored as missing, never as "none".

### 9.2 Agreement statistics

- Positions: share within k messages (k = 0, 1, 2), Krippendorff alpha with the interval metric, quadratic weighted kappa on the running stage.
- Presence of a mark: Cohen kappa and PABAK (prevalence-adjusted and bias-adjusted kappa).
- Pattern sets: Krippendorff alpha with MASI distance. MASI scores partly overlapping sets between 0 and 1. Two empty sets are equal. An empty set and a non-empty set are fully different.
- Per pattern: a yes/no call per chat. Cohen kappa, PABAK, observed agreement and prevalence. Kappa drops when a pattern is rare, so PABAK and prevalence are always shown with it.
- Many raters at once: Fleiss kappa and Krippendorff alpha.
- Group level: collapse each rater's set to the groups of its patterns, then use the same statistics.
- Pairwise matrices of the primary outcomes for human-human, AI-human and AI-AI pairs.

A statistic is undefined (n/a) when a rater never varies, for example when nobody marks a mark. It is left out of means and shown as n/a.

### 9.3 Intervals

95% intervals come from a bootstrap over chats (1000 or more draws, seed recorded). Each draw resamples chats with replacement, inside strata when strata exist, and recomputes everything.
The bootstrap resamples chats. It does not resample raters. This is stated as a limitation, and leave-one-rater-out checks are shown.

### 9.4 The non-inferiority test

For each primary AI rater and each primary outcome:
1. Compute the difference d = value(AI-human) - value(human-human).
2. Get its 95% bootstrap interval from the same draws that give the other intervals.
3. Compute a one-sided bootstrap p-value for the null "d is at most -delta".
4. Adjust the p-values with Holm's method over all primary tests (D8).
5. Verdict per test: **non-inferior** when the lower limit is above -delta and the Holm-adjusted p is below 0.025. **Inferior** when the upper limit is below -delta. Otherwise **inconclusive**.

### 9.5 What counts as "agreement is NOT shown"

Agreement is shown only when every primary test of every primary AI rater is non-inferior.
Agreement is NOT shown when any primary test is inferior, inconclusive or not estimable. The report prints "Agreement is NOT shown" in that case.
"Not shown" is not the same as "shown to be poor". An inconclusive result means the sample could not settle it.
We report each AI rater and each outcome, so the reader sees which part failed. We do not drop a rater or an outcome after seeing results.

### 9.6 Multiplicity

The primary family is the four outcomes times the primary AI raters. Holm controls the family-wise error. Secondary outcomes carry no correction and are labelled descriptive.
The exploratory red flag table has no correction and is labelled exploratory.

### 9.7 Low n

A number from fewer than 30 chats gets the mark "low n". A per-pattern number with fewer than 5 chats where either rater of a pair named the pattern gets "low n". Low n numbers are shown, not hidden, and are never used for a claim.

### 9.8 Missing data and exclusions

- A pair uses only the chats both raters answered. The number per pair is reported.
- An unreadable AI answer is missing, counted per rater and question. If more than 10% of a primary AI rater's answers are unreadable, the report says so next to every result of that rater. We do not retry (D14).
- A chat is excluded only for a reason written down before the analysis: for example, it is later found in the training data, or it is not a chat (an export error). The reason and the count go to the deviations log.
- A human rater who did not finish the set is analysed on the chats done. A rater with fewer than half the chats is reported and left out of the primary pairs. Decide the exact rule in the registration.
- We do not exclude chats because raters disagree.

### 9.9 Sensitivity analyses

1. Leave one human rater out (when there are at least three).
2. Re-weighted to the pool with the approximate sampling weights (D7).
3. Within-1 counted only where both raters marked (the looser rule).
4. Only the 22 original patterns, and only the 17 new patterns.
5. The coarse family level. The engine stores 12 Focus categories per pattern (up to 3 each). The primary one (the first) is used here. The 14 behaviour families of the catalogue are not stored per pattern. If the owner wants them, a mapping from pattern to family must be added and registered.
6. Exclude chats where the primary human raters flagged a rule break.
7. Per AI rater and for all AI raters pooled.

### 9.10 Software

All statistics are in `accuracy/study/agreement.py`. They are tested against hand-computed values and against published examples (the worked Fleiss kappa example of 10 subjects and 14 raters, kappa 0.210; Krippendorff's published alpha of 0.743 for nominal and 0.849 for interval data).
Record the git commit of the code at the time of the run.

## 10. Threats to validity

| Threat | What it does | What we do |
|---|---|---|
| Rater drift | People change how they mark over a long session. | Random order. Report agreement by first and second half of each rater's work as a check. |
| Fatigue | Late chats are rated worse. | Limit the daily number. Report the check. |
| Prompt sensitivity | A small prompt change can change an AI's answers. | Fixed, versioned, hashed prompts. Prompts go into the registration. Report that results hold for these prompts only. |
| Label leakage | The AI saw study chats during tuning, or raters saw AI answers. | Hash exclusion against training data. Blind runner. Blank reader marks in the study queue. A separate Teach instance. |
| Model drift | A hosted model changes under the same name. | Record the model ID, the date and the digest for local models. Run all AI raters in one window. |
| Pattern overlap | Patterns such as pursue-withdraw and push-pull, or pressure loop and asking after a step back, describe nearly the same exchange. Raters pick different keys for one event. | Group-level analysis. A confusion table. State that low pattern-level agreement may reflect overlapping definitions, not poor raters. |
| The 17 newest patterns | Added on 2026-11-26. Not yet validated against raters. | Report old and new patterns separately. |
| Detector enrichment | The sample over-represents what the engine finds. Patterns the engine cannot see are under-sampled. | The random and calm chats act as an anchor. Say that agreement is measured on an enriched sample. Weighted sensitivity analysis. |
| Order effects of the stage | Stage kappa is high just because most messages are calm. | Report the within-1 share (primary) and the alpha on positions (secondary) next to it. |
| Dialect and language bias | Slang, dialect, code-switching and non-English text may be read differently by people and by models. | Record the language and the source of every chat. Report agreement by language where numbers allow. |
| Small number of human raters | Human-human agreement rests on few pairs. | Leave-one-out. Say it is a limit. Prefer more raters (D3). |
| Calm-chat inflation | Calm chats agree trivially. | The report gives the share of calm chats. Per-mark statistics use the chats where a mark exists. |
| Constructed chats | Scripted or synthetic chats have unrealistic timing. | Report the source mix. Do not mix made-up and real chats without saying so. |
| Rater knowledge of the study | Raters may guess the AI is being compared. | Tell raters only that they rate chats. Do not tell them which chats were pre-screened. |

## 11. Ethics and consent

The owner is responsible for the ethics review, for the consent and for the lawful basis of every chat used. This protocol does not replace that step. Record in the registration: the review body and number, or the reason none is needed (D16).

Rules the tools support:
1. Chats are masked. People are P1, P2 and so on. Names inside a message are replaced by rules and the owner's roster, and some may remain. Run the leak check (`docs/NAME_REPLACEMENT.md`) before loading.
2. Real chats leave the machine only with consent. The AI runner skips real chats without the consent flag when the backend is a cloud service, and refuses cloud backends without `--consent-cloud`.
3. A cloud AI reader (Claude or any other) receives the chat text. It runs only when the consent covers that.
4. Raters see chats that may hold abuse, threats, self-harm and grooming. Give raters a way to stop, a limit per day and a person to talk to. Tell them before they start.
5. The study stores no raters' e-mail addresses in the analysis files. Rater IDs only.
6. Reports contain no chat text. Tables only.
7. High Risk chats raise a duty of care. Decide in advance what happens if a rater believes a real person is in danger (D16).

## 12. Data management and reproducibility

Keep, in one study folder: the pool file hash, the exclusion list hash, the sampler parameters and seed, `study_sample.jsonl`, `study_design.jsonl` (private), the Teach export, the ratings files, the AI configs, the AI cache, `report.json` and `report.md`.
- Hash every input file with sha256 and write the hashes in the registration or the run log.
- Record seeds: the sampler seed and the bootstrap seed.
- Record model tags and digests, the prompt hashes (they are in every AI rating row), the temperature and the date.
- Record the git commit of this repository and of the engine at the time of sampling and at the time of analysis.
- The AI runner caches by (hash of the exact chat input, hash of the rater config, hash of the prompt). A rerun reuses answers. A changed prompt or model never reuses an old answer.
- Two runs of the report with the same files and seeds give the same numbers.
- The raw chats stay on the owner's machine. Share only masked chats with consent, and share ratings with study IDs.

## 13. Reporting checklist

Follow GRRAS (Guidelines for Reporting Reliability and Agreement Studies, Kottner and others, 2011). The report states:
- [ ] The question, hypotheses and margin, and where they were registered.
- [ ] The sources, language and size of the pool, and what was excluded and why.
- [ ] The sampling method, the strata, the sampling weights and the shortfalls table.
- [ ] The raters: how many, how trained, how calibrated, the pass marks, who dropped out.
- [ ] The AI raters: exact tags, digests, temperature, prompts (hashes), number of unreadable answers.
- [ ] The definitions of the marks and the patterns.
- [ ] Number of chats rated by each rater and each pair.
- [ ] Every primary test: value for each class, the difference, the interval, the margin, the p-values and the verdict.
- [ ] The statement "Agreement is NOT shown" when that is the result.
- [ ] Secondary outcomes labelled as descriptive.
- [ ] Per-pattern table with prevalence, PABAK and "low n" marks.
- [ ] The confusion between patterns and the group-level collapse.
- [ ] The sensitivity analyses, even when they disagree with the main result.
- [ ] Missing data and flagged rows, with counts.
- [ ] The limits: few human raters, enriched sample, prompts, the 17 newest patterns.
- [ ] The deviations log.
- [ ] How to get the code and the (masked, consented) data.

## 14. Deviations log (template)

Fill one row for every difference between this protocol and what was done. Write the entry before the analysis if you can.

| # | Date | Section changed | What was planned | What was done | Why | Effect on results (before or after seeing results) | Who decided |
|---|---|---|---|---|---|---|---|
| 1 | | | | | | | |

A change made after seeing results is marked "after results" and is reported as exploratory.

## 15. Pre-registration checklist (OSF)

Register before the first human rating and before the first AI run on the study sample.
- [ ] Section 2 is complete. Every D item has a final value.
- [ ] Title, authors, the date and the version of this protocol.
- [ ] Hypotheses H1, H2, H3 and exploratory E1, with the margins.
- [ ] Primary outcomes, with their names and formulas, and the verdict rule.
- [ ] Secondary and exploratory outcomes, labelled.
- [ ] The sample: sources, the sampler parameters, seed, N per pattern, planned number of chats, planned number of raters.
- [ ] The exclusion list (hashes) and the rule that study chats are not in any training data.
- [ ] Rater training, calibration and replacement rules.
- [ ] AI raters: exact tags, digests, temperature, prompts and their sha256, the pattern library commit.
- [ ] The analysis plan: statistics, bootstrap settings, multiplicity, missing data, exclusions, sensitivity analyses.
- [ ] What counts as "agreement is NOT shown".
- [ ] Ethics approval or the reason for none, and the consent route.
- [ ] A frozen copy of the code (git commit hash) and of `docs/STUDY_PROTOCOL.md`.
- [ ] Upload: this protocol, the AI config files, the prompt text, the sampler report (shortfalls) and the deviations log template.
- [ ] A sentence on how and when data and code will be shared.

## References

- Kottner J and others (2011). Guidelines for Reporting Reliability and Agreement Studies (GRRAS). Journal of Clinical Epidemiology.
- Krippendorff K (2011). Computing Krippendorff's alpha-reliability.
- Passonneau R (2006). Measuring agreement on set-valued items (MASI) for semantic and pragmatic annotation.
- Byrt T, Bishop J, Carlin J (1993). Bias, prevalence and kappa.
- Fleiss J (1971). Measuring nominal scale agreement among many raters.
- Cohen J (1968). Weighted kappa.
- Holm S (1979). A simple sequentially rejective multiple test procedure.
- Efron B, Tibshirani R (1993). An introduction to the bootstrap.
