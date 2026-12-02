# FEM, the Felixa Escalation Model: specification and validation protocol (draft 0.2, 2026-11-14)

Status: **a design to test. Nothing in this file is built.** The live model is FELIXA Core 0.1.0 with policy `esc-policy-0.2` (`docs/ESCALATION_CORE.md`). FEM is built **beside** the Core in its own package and replaces the Core only if it wins the test in section 10. This file replaces draft 0.1 (words and a context dial) with the version the owner agreed on 2026-11-14. Examples, figures and plain-words explanations are in `docs/FEM_EXPLAINED.html` (also `.pdf`, `.docx`).

Goal (owner): the most reliable escalation model for any exchange between two or more people. What we can promise: a model with a small, written-down context part, tested on settings it has not seen. What we cannot promise: "most reliable", "context-free", or any accuracy figure before the test. No 99% claim, ever.

## 1. The model in one picture

```
0 Context profile (Kids, General, Gaming and adults)   sets baselines and thresholds
1a Text signals (8 signs)    1b Behaviour signals (pace, ignored, repeats, who answers whom)
        both channels -> GATE: too little behaviour data = "not read", no stage, no risk
2 Predicates (Rising, Widening, Faster, Mutual, Boundary, Pressure loop)
3a Loud track S0-S4              3b Quiet track Q0-Q3
4 Outlook (low, medium, high; only after testing)
Marks: Y start, W early warning, R feeds itself, Q frozen out, G calming, B High Risk (separate)
```

Decisions of the owner that this draft follows:
1. **Never fall back on words.** No stage and no risk from words alone. Word rules stay as one reader of the text channel and never decide alone.
2. **Context layer.** Sensitivity profiles (Kids very sensitive, General, Gaming and adults where swearing and harsh words are allowed), as in Vibe Check, plus general rules that never move.
3. **Quiet harm.** Freeze-outs and being ignored are tracked on their own track.
4. Stage names S0 to S4 stay. "Predicates" is the name of the rules across messages (the Core's word).
5. Build beside the Core. Nothing is replaced before the test. Human rater tool comes later but before any tuning.

## 2. Context profiles (level 0)

A profile moves **thresholds and baselines**, never what a sign means. Values are starting guesses.

| | Kids | General (default) | Gaming and adults |
|---|---|---|---|
| Swearing | Counts | Counts when aimed at a person | Alone does not count |
| Mild digs and sarcasm | Count as S1 | Count as S1 unless clearly a joke | Count only if the other objects or it repeats |
| Q1 "ignored" after | 1 x the group's normal reply time | 2 x | 3 x |
| S3 needs | Two groups of signs | Two groups | Two groups plus an objection or a repeat |
| Early-warning window | 8 messages | 6 | 6 |
| Outlook levels (points) | medium 2, high 5 | medium 3, high 6 | medium 4, high 8 |

**Never moves in any profile:** the High Risk lane (B), hostility about who someone is, harm after a stop request, the definition of every sign. More profiles (work, customer service, public bodies) can be added; the live app's banter levels (Strict, Standard, Relaxed) are the model for them. Where a profile is not known, General applies and the result says so.

## 3. Signals (level 1)

A sign counts only when the message is read as **meant** (stance endorsed), has a **known target**, and its words are in the message. Readers (word rules, engine flags, AI, later humans) propose, the checker decides. Strength: 0 none, 1 mild, 2 clear, 3 severe.

**Attributes per message:** speaker, target, stance, evidence (supported, uncertain, insufficient), strength, code (ESC-xx), time and order, link (reply, thread), tags (display only). **Behaviour attributes:** reply gap against the group's normal, answered (by the person addressed, and did others get answers), repeat count, turn share, presence (joined, left, stopped). Missing values are "unknown", never "calm".

### 3.1 The eight text signs

| # | Sign | Group | Risk points |
|---|---|---|---|
| 1 | Getting harder (a later message to the same person is stronger) | Growth | 2 |
| 2 | Issue spreads ("always", "never", old matters, a second complaint) | Growth | 1 |
| 3 | Aims at the person (what they did becomes who they are) | Act | 2 |
| 4 | More join in (other writers attack the same person) | Growth | 3 |
| 5 | Contempt (mocking, sneering, put-downs) | Act | 1 |
| 6 | Pressure (demand repeated or stronger, ultimatum) | Act | 3 after a "no", else 2 |
| 7 | Hit back (both sides attack) | Two-way | 3 |
| 8 | Stop ignored (it goes on after "please stop") | Two-way | 3 |
| + | Repair (apology, "I'll stop", listening, restart) | | -2 |

A strength-3 message adds 1 point. Points are used only for the outlook. Stages use rules, never points, so a person can re-do every stage by hand.

**Sign 2 detection (proposal):** in a message aimed at a person already in a hostile exchange, at least one of (a) a sweeping word about the person ("always", "never", "every time", "as usual", "once again"), (b) an old matter pulled in ("last week", "remember when", "you also"), (c) a second complaint added ("and another thing", "on top of that"). The first message of an exchange cannot be sign 2. It counts only if an earlier harmful message to the same person was about one thing. Strength 1 alone, 2 with a personal attack. Weak point: "always" in harmless messages; the sign is dropped if the test shows it does not help.

### 3.2 Behaviour signs

| Sign | Read as | Risk points |
|---|---|---|
| Slow replies | Gaps grow longer than the group's normal | 1 |
| Ignored | No answer in time while later messages from others get answers | 2 |
| Frozen out | Ignored again and again and the group talks around the person | 3 |
| Same ask again | The same request comes back after a refusal or silence | 2 |

Candidate signs, tested alone and kept only if they help: quiet resistance, hot and cold swings, doubting what was said, pulling rank (pre-toxic families D, G, H, L).

### 3.3 Pre-toxic, toxic and High Risk behaviours

Three kinds of behaviour are kept apart (full tables in `FEM_EXPLAINED`, section 6):
- **Pre-toxic** (14 families, 131 behaviours of the PTB engine): early and mild. They drive signs, S1 and S2, Y, W and the quiet track. Tracked as a flag per message with family and behaviour; the engine's confidence number is treated as unverified.
- **Toxic** (insult, humiliation, aggression, threat, hostility about who someone is): strength 2 to 3. Tracked as events with strength and tags. The type is a tag and never changes a stage. For every toxic message FEM records the build-up in the same exchange (earlier incidents, stage after each, first incident, time taken) or marks it "sudden".
- **High Risk** (8 detectors: only D01, a direct threat, carries the High Risk mark and a black flag; D02, D15 and D16 are read as Toxic S3 and held for the reviewer; D04, D06, D08, D09 are questions only. Owner decision, 2026-11-25: High Risk is danger to a person): tracked as held matches. Always held for a person, never an alert by the software, never moves a stage. The other 12 detectors (conflict module) feed FEM as signs.

A message may be all three at once. Each lane records its own finding. The stage comes from the first two only.

## 4. The two-channel gate

A stage or a risk is given only when at least **half of the messages have timing or reply links** (starting guess). Otherwise the answer is "**not read: too little behaviour data**". This is a real answer and is never shown as "calm". Turn order and speaker are in every chat, so the gate asks for more than that. The live Core still answers on words alone; FEM does not.

**Owner decision, 2026-11-14 (overrides the paragraph above in the app):** FEM always reads. A chat below the gate is read from words and message order only, the quiet track is off, and the result says "read from words and message order only" and is weaker. The gate result is still computed and shown. "Not read" now appears only for a chat with no text messages or when FEM itself fails. The strict gate stays in the code as a switch (`order_fallback=False`).

## 5. Predicates (level 2)

| Predicate | Meaning | From | Group |
|---|---|---|---|
| Rising | Later message to the same person is stronger | Sign 1 (`intensity_rise`) | Growth |
| Widening | More people attack the same target | Sign 4 (`collective_targeting`) | Growth |
| Faster | 3 or more harmful messages in 6, at least 2 more than the 6 before | `frequency_rise` | Growth |
| Mutual | Both sides attack, one at strength 2 or more | Sign 7 (`reciprocal_hostility`) | Two-way |
| Boundary | Harm goes on after a stop request | Sign 8 (`boundary_disregard`) | Two-way |
| Pressure loop | A demand returns after a refusal | Sign 6 (`pressure_after_refusal`) | Act |

Each predicate lists the messages it rests on and has a status (supported or candidate), as in the Core.

## 6. Loud track (S0 to S4)

| Stage | Name | Rule |
|---|---|---|
| S0 | Constructive / neutral | No sign |
| S1 | Emerging tension | Only mild signs (strength 1), no reply |
| S2 | Hostile incident | One clear act sign (3, 5 or 6) at strength 2 or more |
| S3 | Escalating conflict | Signs from **two different groups** (act, growth, two-way) in one exchange, and at least one is two-way or has more than one writer |
| S4 | Polarization / breakdown | S3 plus one of: several people target one and someone calls to exclude them; threats from both sides; stop ignored while it goes both ways |

The stage only goes up inside one exchange, except through the cool-down in section 8. The live Core reaches S3 by any one predicate. The test compares both rules (section 10, metric 9).

## 7. Quiet track (Q0 to Q3)

| Stage | Name | Rule |
|---|---|---|
| Q0 | Nothing | No pattern |
| Q1 | Ignored | No answer within k x the group's normal reply time (k = 1, 2 or 3 by profile) while at least 2 later messages from others get answers |
| Q2 | Frozen out | Q1 happens 3 or more times and the others keep talking to each other |
| Q3 | Shut out | After Q2 the person writes nothing for 10 group messages, or leaves |

Baseline = median reply gap among messages not from the person. The track cannot tell "busy" from "ignoring": it reports a pattern ("consistent with being frozen out"), never a motive. The tracks are independent: an exchange can be S0 and Q2. A busy person who answers late must not reach Q2 on one late reply.

## 8. Marks

| Mark | Meaning | Where |
|---|---|---|
| Y | Start | First message with a sign, if the loud track later reaches S2 or higher. A single mild dig with nothing after it gets no Y. |
| W | Early warning | Two signs within the window while the loud track is S0 or S1, or the quiet track Q0 or Q1. Not a stage. Sets the outlook to at least medium. |
| R | Feeds itself | First message at S3 or S4 |
| Q | Frozen out | First message at Q2 |
| G | Calming | A repair message. The stage drops only after 3 messages with no sign (cool-down, provisional). "Resolved" only when the other side accepts. |
| B | High Risk | Last message of a High Risk match. Separate, always held. |

Marks are read after the fact. They are not forecasts.

## 9. Outlook (level 4)

Add the risk points of the signs in the last 6 messages. Apply the profile's levels. A rising trend moves up one level. W sets at least medium. At the top stage the answer is "top stage". Output: low, medium or high, never a percentage, shown only after the test. **Behaviour can raise the risk but never the stage.**

## 10. Labelled-corpus plan, metrics, targets

**Settings (five or more):** (1) online or gaming community chat, (2) workplace or team chat, (3) customer service or public-institution exchanges, (4) family and friends group chat, (5) public comment threads or forums (licences checked), (6) optional: two-person chats; and a children's setting only with consent and safeguarding rules agreed first. At least 60 exchanges per setting, at least 300 in all, with calm, tense, escalating, repaired and **quiet-harm** exchanges (collecting only fights makes false alarms unmeasurable).

**Data rules:** real chats only with consent and masking. Made-up chats are a development set and never count in a score (the rules were tuned on them). Claude's labels never count as human labels.

**Labelling:** two people label independently with a written guide, no model output shown. They mark per exchange the loud stage, the quiet stage, the Y, R and Q messages, repair messages and B messages, and per message the signs, strength and stance. A third decides disagreements and the two original labels are kept. At least 20% of exchanges are labelled by both. Safety items (B) are labelled by raters trained for safety work.

**Splits:** write rules on four settings, test on the fifth, rotate five times. A frozen test set per setting that nobody looks at while writing rules.

**Metrics:**
1. Agreement between the labellers (weighted kappa, Krippendorff's alpha), measured first. Below the gate, rewrite the guide before scoring the model.
2. Stage match, loud and quiet: exact and within one.
3. Y, R and Q on the right message, and within one message. False R and false Q flags.
4. Precision and recall for each sign alone. A sign that does not help is dropped.
5. Stance accuracy on its own (meant, joke, quote, story), because every stage rests on it.
6. Early warning (report only): share of S2-or-higher exchanges with a W before the first S2 message, and share of calm exchanges with a W.
7. Outlook: for each outlook level, the share where a higher stage followed within 10 messages.
8. B lane: recall, precision and held items per 1,000 messages. Misses reported as plainly as hits.
9. Comparison on the same labels: FEM against the Core (policy 0.2), against a words-only baseline, and against a per-message toxicity-score threshold.
10. Every metric per left-out setting, plus the worst setting. The mean alone is never the headline.

**Targets: FROZEN on 2026-11-14 by the owner's approval, before any test data exists.** Rules for the freeze: (1) the table below is the target set; (2) a change is allowed only before any test data is opened, and each change is written here with its date and reason; (3) once test data is opened, no target changes, and a miss is reported as a miss; (4) where the table says "report", the first labelled round sets the target and that is written here before the frozen test set is opened. Git tag `fem-targets-frozen-2026-11-14` marks this version.

| Metric | Gate or target |
|---|---|
| Labeller agreement, weighted kappa on stage | gate 0.60 or more, else rewrite the guide |
| Stage within one, loud track | 85% or more on the mean, no left-out setting below 75% |
| Stage exact, loud track | report; aim 60% or more |
| Y within one message | 70% or more |
| R within one message | 60% or more |
| False R (R on exchanges labelled never above S2) | no more than 20% of flags |
| Quiet track, Q2 and above | report agreement and false Q before any target is set |
| Stance accuracy | report; the target is set after the first labelled round |
| Outlook | report only until the first test |
| B lane | recall and false alarms reported; no target before the first labels |
| Beating the Core | FEM must beat the Core on stage match and false R, or it is not adopted |

These are starting guesses. A model that misses a target is reported as missing it.

## 11. Limits (always shown with any result)

It reads messages and patterns, not people, intent or personality. It is not context-free. Meaning in text is hard (sarcasm, in-group teasing, quotes, other languages): each language and platform needs its own test. The quiet track cannot tell busy from ignoring. Behaviour signals need timing, reply links or reactions; without them FEM says "not read". It cannot see private messages or other channels. All thresholds and points are guesses until tested. The outlook is a ranking, not a promise. No stage or mark is a verdict on a person. High Risk matches stay held for a human. No accuracy claim before the frozen test is done, and no "context-free".

## 12. Implementation plan (agreed order, 2026-11-14)

FEM is a new package `server/ptb_app/felixa_fem/` that imports nothing from the app and nothing from `felixa_core`. The adapter that feeds it (`fem_adapter.py`) lives in the app. The Core, `escalation_adapter.py`, `talk_flow.py` and `evals/labelling_set/` are not edited for FEM; another session works on them.

| Phase | Work | Done when |
|---|---|---|
| 0 | Git baseline (done 2026-11-14, commit `bc24869`); this spec merged with FEM v2 (done); targets frozen (done 2026-11-14); fork session told who edits what (done, not confirmed read) | Done |
| 1 | Package skeleton: data model, checker (stance, evidence, target), text signs, behaviour signals, the gate | Tests pass; same input gives same result; no data gives "not read" |
| 2 | Predicates, loud track, quiet track, marks, context profiles | Every sign has a hostile case and a benign twin; all rules in sections 5 to 8 covered |
| 3 | AI reader (the AI proposes, the server checks), reusing the `escalation_ai` pattern with masking and Incognito | Every failure ends in "not read", never "calm" |
| 4 | Engine switch in the app ("Core" or "FEM, experimental") and a side-by-side comparison on the same chats | Both readings visible together; Core unchanged |
| 5 | Human rater tool, labelling guide, labelled data from five settings | Two raters; agreement measured first |
| 6 | Validation test (section 10), then the outlook | Targets met, or reported as missed |

Phases 0 to 4 can start now. Phase 5 should start before any tuning in phase 2, because nothing can be claimed without it.

## 13. Gates before FEM is sold or used for decisions about people

Not met today. Each needs an owner and a date.

| Gate | State on 2026-11-14 |
|---|---|
| Evidence: human labels, agreement, per-setting results published with misses | Not met. Only Claude's labels on 3 made-up chats exist. |
| Version control and releases: git, tags, changelog, lock file for dependencies | Git baseline made; releases and lock file not done |
| Users and accounts: roles, audit log, separate customers | Not met. One access code for one owner. |
| Running it: hosting, monitoring, backups, a support promise | Not met. One Mac with a tunnel. |
| Legal: licence, terms, data-protection papers, child-data rules for the Kids profile, liability wording | Not met |
| High Risk process: named reviewer, second reviewer, emergency protocol (decision D-11) | Not met. Until then B is held and the product is not a safeguarding tool. |
| AI processing: a final engine and a processor agreement (Claude is for testing only) | Open |
| Security: outside test, threat model, pinned dependencies | Open |
| Formal report: method, limits, reviewer sign-off, per-case evidence | Open |
| Unit of sale ("one use" defined), first customer type, first setting to validate | Open: owner decision |

## 14. Open decisions for the owner

1. ~~Approve and freeze the targets in section 10.~~ Done 2026-11-14.
2. What is one "use"? Who is the first customer? That decides the first setting to validate.
3. Which profiles to start with (Kids, General, Gaming and adults), and what Vibe Check set for each (`~/Documents/GitHub/Felixa-BEI-app-with-Vibe-Check`, not yet read).
4. Whether the early warning W setting the outlook to at least medium is right.
5. Whether a children's setting is validated at all before safeguarding rules and consent are in place.

## 15. Status

| Part | State |
|---|---|
| Core 0.1.0, policy 0.2: signs 1, 3, 4, 6, 7, 8 and repair; Y, R, G; banter level; B from High Risk | **live**, uncalibrated, no human labels |
| FEM: everything in sections 2 to 9 | **not built** |
| Human rater tool, labelling guide, labelled corpus | **not built** |
| Validation test and any accuracy figure | **not done** |

## 16. The option `model_v2` (the finalised model text, 2026-12-01)

`docs/FEM_THEORETICAL_MODEL.md` (sections 2 to 5 and 10) is the reference. The option brings the Hermit reader's reading of four things in line with it: the quiet track Q, T, T-prime and I. It is an engine option, **OFF by default** (`engine.model_v2`, or `PTB_MODEL_V2=1`; it needs the Hermit reader). With it OFF the code path, the escalation prompt (hash-pinned, byte for byte) and the result are the old ones; with it ON the result only gains new fields, under `result["fem"]["model_v2"]` and, when the tension layer runs, `result["hermit"]["tension"]["model_v2"]`. Pure code, no extra model call. Five parts, each can be asked for alone with `engine.model_v2_parts` (`PTB_MODEL_V2_PARTS`); left out, all five. Every number is a starting value and a profile value (`felixa_fem/model_v2.PARAMS`); the reference multiple k is the profile's `ignored_after_k`.

| Part | What it does | Where |
|---|---|---|
| `prompt` | The escalation prompt gets two phrases: ESC-04 also covers asking again after a request for space or a stated need for time, ESC-14 also covers an announced, bounded pause ("I need a minute", "let's talk tonight"). They are added to whichever ESC-04 and ESC-14 line is in use, so the banter guard, the spam rule and the who-presses rule stay as they are. The codes, the schema and the validator do not change. | `escalation_ai.system_prompt(model_v2=True)` |
| (always with the option) | **Kind of I**, worked out in code from the code of the checked event and never asked of the model: image = ESC-01, 02, 03, 05; freedom = ESC-04, 06, 07 (both when a message has both). Listed for every message that makes a person the target (strength 2 or more, an act sign). | `result["fem"]["model_v2"]["i_kind"]` |
| `threat` | A threat of consequence (ESC-06, no other act sign in the message) that is the first sign of an exchange does not raise the stage on its own (section 10 of the model). The loud track holds it and counts it, from its own message, when a later sign shows up with it: the person threatened hits back, another writer goes against the same person, the writer adds another act, or the other side threatens too (threats from both sides then give S4). The I mark and the stage of the messages since then start at the threat. Before this change a lone ESC-06 raised S2. A threat of harm stays a safety matter: the engine's hand-off screen sets explicit threats aside for a person before FEM reads them, and the High Risk lane is not touched. | `felixa_fem/loud.py` (`hold_threats`), `result["fem"]["exchange_results"][i]["loud"]["held_threats"]`, `model_v2.held_threats` |
| `pursuit` | (a) A ping, a check-in, a question asked again or a plea to answer, sent right after the other person said no, asked for space or stated a need for time (and has written nothing else since), is proposed as ESC-04 (strength 2, endorsed): pressure, an I of the freedom kind. The refuser's own message is never pressure. (b) In a pair (exactly two speakers) and when no indicator list was chosen, the tension layer also reads TA-10 (repetition) and TA-11 (check-in pings), so that repeated pings in a close pair can place T; the existing rule that sends pings after a clear no to I and not T stays. | `model_v2.pursuit_candidates`, `fem_adapter.apply_tension` |
| `delay` | Once tension is present (an earlier T, T-prime or I) an unanswered message counts at any hour, the sleeping-hours exception stops, and the exchange stays open past the 3 hour limit and past the old 24 hour carry until someone answers or the chat ends. An I, E or B counts as tension for the rule. A late reply after the first I is listed as TA-7 (it cannot place T after an I; the build-up is reported). Without tension a gap inside the sender's usual sleeping hours is not read as delay (this was already so; a test now pins it). | `actions.indicators(carry_open=True)`, `result["fem"]["tension"]["delay_rule"]` |
| `quiet` | The four forms of section 3.2 with the same levels Q0 to Q3, below. | `felixa_fem/model_v2.quiet_read`, `result["fem"]["model_v2"]["quiet"]` |

### 16.1 The quiet track in four forms
Levels (as in the model): **Q1** a message waits longer than k times the usual reply time (at least 5 minutes); **Q2** three unanswered messages in one silence (in a pair: the unanswered messages keep arriving; a message that was answered late counts only to Q1); **Q3** after Q2, ten messages from the other side with no reply (ten is a profile value), or the person leaves. The usual reply time is the median of the chat's own reply gaps before the message (both sides, gaps over 12 hours left out, at least 3 gaps), so a pair is measured against its own rhythm. A message with no times, or a chat read from words and order only, has no quiet track and says so.

The five questions of section 3.2 are asked in this order for each silence, and the answers are kept in the finding (`questions`):
1. **Tension before the silence?** (T, T-prime, an I or a later mark, a message at stage 1 or more, or an action indicator that stands, at or before the first message that waited.) If none: no mark (rest, work or sleep). The exclusion form is the one exception: there the evidence is the contrast with the others, who are answered.
2. **Announced, with a reason or a time?** A calming pause is D and never Q while it holds. The stated time is read as a clock time ("at 10"), a length ("an hour"), "tonight", "tomorrow" or a weekday; none named: `pause_default_hours` (24). A stated "minute" is not taken literally (at least one hour). A person who is back before half the stated time did not pause. The pause is `kept` (a warm or neutral return), `open` (the chat ended inside the stated time), `expired` (the stated time and a grace of 15 minutes passed with no return and later messages exist) or `cold_return`. `expired` and `cold_return` make Q1 or more with the form `calming_pause_expired`.
3. **Who is silent toward whom?** The group toward one person is **exclusion**: read from reply links where the chat has them (the old rule, plus the ten-message rule for Q3); in a group chat with no reply links, by words (a person nobody ever names, none of whose messages gets an answer in words, while other people's do; finding has `basis: "words"`). One person toward one other is read next.
4. **Active elsewhere?** In a group the silent person writes to others in the same stretch and skips one person: **punitive silence**. Otherwise: **stonewalling** when the silence comes after an I or E and the other side keeps writing; **push and pull** when the other side checks in, asks again or presses (the pursuer is named, with the pings and the messages that are I through ESC-04); **fading** when the silent person's last two messages were short against their own earlier ones with no fight and no pursuit; else plain **withdrawal**.
5. **How does it end?** A warm or neutral return (warmth, thanks, an apology, a normal-length answer) shows the silence was a pause, read in hindsight (D, Q0). A cold return (a curt word, distance wording, "whatever") or no return keeps the level.

Q never carries a motive: every finding has a `says` text that starts "Consistent with ..." and ends with what the track cannot tell (busy from avoiding). The two readings of push and pull are both given: Q on the one who withdraws, and `pursuit` (check-ins, questions, I after a no) on the one who pursues, with no villain named.

### 16.2 What is not built
- The calming pause is reported (`pauses`, `d: true`) but no D mark is added to the marks list, and the loud track's B rule for silence after a fight (model 4.5) is unchanged: B stays an S4 stage mark.
- "A return with no mention of the earlier tension" (section 3.2, question 5) cannot be read from words; only a cold wording and a missing return are.
- Block and mute cannot be read from text; only a presence "left" event or no return.
- The loud exchange grouping (4 hours, `checker.group_exchanges`) is not changed; the delay rule and the quiet track read across it.
- Pursuit candidates are a word floor. The wider reading (pressure in other words) rests on the prompt wording.
