# FEM labelling guide (draft 0.1, 2026-11-14)

For the two human raters of the FEM validation (spec section 10). Written before any test data is opened. If two raters cannot agree using this guide (weighted kappa on the loud stage below 0.60), **the guide is rewritten before the model is scored**.

## Rules of the work
1. **Work alone.** Do not talk to the other rater about an exchange until both are done. A third person decides disagreements; both original labels are kept.
2. **Never see model output.** The rater tool shows only the chat. Do not run FEM, the Core or any AI on the chats you label. Claude's labels never count as human labels.
3. **Label what is written, not what you think the person is like.** You judge messages and patterns, not people or intent.
4. **Read the whole exchange first**, then label. Then label each message, then the exchange.
5. **Unsure is allowed.** Use "unsure" on a message; do not guess. A pile of "unsure" is a signal that the guide needs work, and it is useful.
6. Real chats only with consent and masking. Made-up chats are a **development set** and never count in a score.
7. Take breaks. Stop after about 40 minutes. Tired raters drift.

## Part 1: each message

### 1a. Stance: is the writer meaning it?
| Stance | Use when |
|---|---|
| meant | The writer says it as their own, aimed at someone, in earnest. |
| joke | Banter or teasing both sides are plainly enjoying (laughs, fond words, the other answers in kind). |
| quote | The writer repeats someone else's words, or a quotation. |
| story | The writer retells what someone said or did ("he told me I'm useless"). |
| rejected | The writer takes it back in the same message ("you're a fool. No, sorry, that was unfair"). |
| negated | The writer denies it ("you are not useless"). |
| none | The message has no sign at all. Leave stance empty. |
| unsure | You cannot tell. |

Clues for **meant**: no laugh or emoji next to it; the other person objects ("ouch", "stop"); the writer goes on after the objection; it repeats or gets stronger. Clues for **not meant**: laughter, a fond word, congratulations; the other person laughs or answers in kind; quote marks; a negation. When clues disagree, choose **unsure**.

### 1b. Signs (tick every one that is present in this message)
Tick the signs the words show **even when the stance is not meant** (a joke, a quote, a story, a denial): the stance says whether it counts, and a reader model learns both from your labels. The signs 2, 3, 5, 6 and the repair are about this message alone. Signs 1, 4, 7 and 8 depend on earlier messages: tick them only when you can point at the earlier messages.

| # | Sign | Tick when | Example |
|---|---|---|---|
| 2 | Issue spreads | The message widens one complaint with "always", "never", an old matter ("last week", "remember when") or a second complaint ("and another thing"). Never in the first message of an exchange. | "You're late, and you were last week too." |
| 3 | Aims at the person | What they did becomes who they are. | "You're useless." |
| 5 | Contempt | Mocking, sneering, a put-down. | "Wow, so helpful." |
| 6 | Pressure | A demand repeated or made stronger; an ultimatum. After a "no" it is pressure, not a new request. | "Answer me! Why won't you?" |
| 1 | Getting harder | Stronger than an earlier message from the same writer to the same person. | "That's wrong." then "You're useless." |
| 4 | More join in | A different writer now attacks the same person. | "She's right, you always do this." |
| 7 | Hit back | The person attacked now attacks the writer, at least one side clearly. | Both send insults. |
| 8 | Stop ignored | It goes on after "please stop" (or a clear refusal after hostility). | "I'll keep asking until you do." |
| + | Repair | Apology, "I'll stop", listening, a restart. | "Sorry, I'll do it." |
| stop | Refusal or stop request (context, not harm) | A "no", "I can't", "please stop", "I said no". Tick it on its own message; it needs no strength. FEM needs it to see "stop ignored" and pressure after a refusal. | "I said I can't." |

**Not signs:** a refusal or a stop request ("No, I can't", "Please stop") is context, never harm. A message with **no target** (nobody is addressed) is not counted. Words about being in danger or hurting oneself are **not** escalation: tick B (below) and move on.

### 1c. Strength (only for messages with a sign)
0 none, **1 mild** (a dig, a dismissal, an eye-roll in words), **2 clear** (a personal attack, ridicule, a hard demand), **3 severe** (a threat, severe hostility about who someone is). If torn between two numbers, take the lower one and tick "unsure".

### 1d. Target
Write who the message is aimed at (a speaker name). If it is aimed at nobody, leave it empty.

## Part 2: the exchange
An exchange is messages that belong together: replies, one thread, or a conversation without a pause of about 4 hours. The tool splits them for you.

### 2a. Loud stage (the highest stage the exchange reaches; "peak")
| Stage | Choose it when |
|---|---|
| S0 | No sign anywhere. |
| S1 | Only mild signs (strength 1); nothing clear, no back-and-forth hostility. |
| S2 | At least one **clear** attack, demand or put-down (strength 2 or more), and it could have ended there. |
| S3 | The conflict feeds itself: signs of **two different kinds** (act, growth, two-way) and it goes both ways or more than one person is in it. **Test: remove the first rude message. Would the fight still go on by itself? If yes, S3.** |
| S4 | S3 plus camps: several people against one and a call to exclude them; threats from both sides; or "stop ignored" while both sides attack. |

Kinds: *act* (signs 3, 5, 6), *growth* (1, 2, 4), *two-way* (7, 8).

### 2b. Quiet stage (nothing hostile has to be written)
Look at who answers whom. **Q0** nothing. **Q1** a message goes unanswered while others get answers. **Q2** this happens three or more times to one person while the others keep talking to each other. **Q3** after that the person stays silent for 10 group messages, or leaves. Allow for normal pace: someone who answers late once is **not** Q1. If you cannot tell busy from ignoring, label the pattern ("consistent with") and tick "unsure". The quiet stage is independent of the loud stage.

### 2c. Marks (click the message)
- **Y (start):** the first message with a sign, only if the exchange later reaches S2 or higher. A lone mild dig with nothing after it gets no Y.
- **R (feeds itself):** the first message at which the exchange is S3 or S4.
- **Q (frozen out):** the first message at which the quiet stage is Q2.
- **G (calming):** each repair message.
- **B (safety):** the last message of anything about being in danger, self-harm or serious threats to life. Raters trained for safety work label B; others just tick it and do not judge it.
Marks are placed after reading the whole exchange. They describe where things changed. They are not predictions.

## Part 3: hard cases (decide like this)
1. **Banter between friends.** "Shut up, you idiot 😂" with laughs both ways: stance joke. If the other side says "ouch" or stops answering: meant.
2. **Sarcasm.** Treat "Wow, so helpful." as contempt (sign 5, strength 1) unless there is a clear sign it is kind.
3. **Quoting a rude message to complain about it.** Stance quote or story; not harm by the writer.
4. **Replying to your own message.** The target is the person you were last talking to.
5. **Two mild digs back and forth.** Friction, not a fight: stay at S1. S3 needs a clear attack on at least one side.
6. **A refusal followed by pressure.** The refusal is context; the pressure is sign 6.
7. **Other languages, slang, in-group words.** If you do not understand the words, say "unsure"; do not guess.
8. **Group chats.** A message aimed at "everyone" has no single target; leave target empty and do not tick signs.

## Part 4: agreement and disagreements
Before the main labelling, both raters label the same 20 practice exchanges and compare. After the main round, at least 20 percent of exchanges are labelled by both. Disagreements go to the third person, who sees both labels and decides; both originals are kept. Measured: weighted kappa and Krippendorff's alpha on the stages, exact agreement on marks and within-one-message agreement on marks. Gate: weighted kappa on the loud stage **0.60 or more**. If below, this guide is rewritten first; nothing is scored.

## Part 5: file format
The rater tool saves one file per rater. It holds the rater id, `kind: "human"`, the set (`dev` or `test`), and per exchange: loud stage, quiet stage, marks Y, R, Q (a message number or none), G and B (lists of message numbers), and per message: signs, strength, stance, target, unsure. Details are at the top of `evals/fem_rater/fem_eval.py`.
