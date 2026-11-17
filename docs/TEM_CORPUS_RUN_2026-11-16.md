# TEM on public corpora: first behaviour counts (2026-11-16)

**Behaviour on real text, not accuracy.** Single messages from three public datasets (kept in Drive: Felixa PTB > TEM > corpora; never copied into the repo, no text printed or saved here), each message run as a one-message chat through `analyze_all`, TEM stage = highest stage TEM gave it. Random sample (seed 7), up to 1,000 per label. The datasets' labels are the datasets' own, not ours. Word rules unvalidated. A stage is something for a person to check, never a conclusion.

| Dataset and its label | n | none | S2 | S3 Toxic | S4 Very toxic | HR |
|---|---|---|---|---|---|---|
| Davidson, "hate speech" | 1000 | 96.1% | 0 | 3.7% | 0 | 0.2% |
| Davidson, "offensive" | 1000 | 98.0% | 0 | 2.0% | 0 | 0 |
| Davidson, "neither" | 1000 | 99.0% | 0 | 0.9% | 0 | 0.1% |
| HateXplain, "hatespeech" | 1000 | 97.4% | 0 | 2.4% | 0 | 0.2% |
| HateXplain, "offensive" | 1000 | 98.0% | 0 | 1.8% | 0.1% | 0.1% |
| HateXplain, "normal" | 1000 | 98.8% | 0 | 1.2% | 0 | 0 |
| SMS Spam, "ham" | 1000 | 99.5% | 0.2% | 0.2% | 0 | 0.1% |
| SMS Spam, "spam" | 747 | 100% | 0 | 0 | 0 | 0 |

Toxic entries that fired in the Davidson sample (counts of matches, hate / offensive / neither): TX-A02 profanity at a person 24 / 15 / 0, TX-A01 name-calling 11 / 4 / 6, TX-B06 calling in a crowd 7 / 2 / 3; D04 once or twice in hate and neither.

## What this shows (and does not)
- **TEM reads almost none of this text.** About 96 to 98% of messages labelled hate or offensive get no stage. These sets are mostly slurs, which the word rules do not read (TX-C01 is not read, and the Red and Black Flags sheet is not wired). That is the gap the sheet and a local AI reading would fill.
- **S4 almost never fires** (1 of 6,000 here) for the same reason.
- **Stray matches in the "neither", "normal" and "ham" labels** (0.1 to 1.2%) are what the word rules do on ordinary text: the datasets' labels are noisy, so I have not checked which are true or false matches. That needs a person reading a few, which I did not do (it would put slurs on screen).
- **Spam is not read at all** (0 of 747): the spam terms live in the sheet. SMS spam is also not escalation: it is a Level-1-style signal FEM does not cover either.
- **Single messages only.** TEM's repeat and "after a stop" rules need a chat, so they could not show here. Conversations Gone Awry (already on this Mac, in the Drive Disagreement folder) is the right set for the chat side.
- **Not run:** the full corpora, Conversations Gone Awry, and any comparison with the owner's own labels.

Script: not kept in the repo (it reads the Drive copies); the run takes about 3 seconds.
