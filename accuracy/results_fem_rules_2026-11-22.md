# Can FEM's loud-stage rules be improved? Offline replay, 2026-11-22

Method: `accuracy/fem_tune.py` replays FEM's rules (`felixa_fem/loud.py`, `_stage_of`) on the repo's made-up chat sets with the **saved qwen2.5:32b reader candidates** (no AI calls) and compares with the **AI consensus** of 3 AI labellers (silver, not human; the repo's own `evals/fem_ai`).
Split: TUNE = `all` (100 chats) + `fresh` (60); HELD = `fresh3` (60) + `fresh5` (70), with any chat whose text also appears in TUNE removed. Counted: chats with a consensus loud stage (TUNE 130, HELD 114). Only HELD decides.
Caveat: the authors of the engine had already looked at several of these sets, and `fresh3` was error-analysed by them; `fresh5` is the cleanest.

| Variant (rule change, in memory only) | HELD exact | HELD within one | HELD over / under | HELD false R flags | Result |
|---|---|---|---|---|---|
| Engine as it is | 67.5% | 100% | 15 / 22 | 16 | baseline |
| Threat counts as a clear attack | 67.5% | 100% | 15 / 22 | 16 | no effect |
| One severe message is enough for S3 | 67.5% | 100% | 15 / 22 | 16 | no effect |
| One sign group is enough for S3 | 67.5% | 100% | 15 / 22 | 16 | no effect |
| Two writers count as growth | 67.5% | 100% | 15 / 22 | 16 | no effect |
| Three mild digs at one person make S2 | 68.4% | 100% | 16 / 20 | 16 | +0.9 points on HELD, −0.7 on TUNE: noise, not kept |
| One clear attack reaches S3 | 60.5% | 98.2% | 23 / 22 | 26 | worse |
| A personal attack is at least strength 2 (candidate change) | 66.7% | 100% | 19 / 19 | 18 | worse |

**Nothing was applied.** No rule change beat the current algorithm on the held-out chats, so `engine/` FEM is unchanged.

## Where the remaining errors are (HELD, 114 chats; every error is exactly one stage off)
- Too low (22): 13 are S1 read as S0 (the reader proposed nothing for a mild sign), 8 are S2 read as S1 (the reader gave strength 1 to a clear attack), 1 is S4 read as S3.
- Too high (15): 6 are S2 read as S3, 5 are S0 read as S1, 3 are S1 read as S2, 1 is S3 read as S4.
- So 21 of 22 under-escalations come from the reader (a missed mild sign or a strength that is too low), not from the stage rules.

## What this means
The stage rules are near their best for this reader. Gains must come from the reader: mild-sign recall (S1 read as S0) and strength calibration (S2 read as S1), and from threat handling and High Risk, which sit outside the loud stage.
Limits: AI consensus labels, qwen32b candidates (not the Claude reader used in `results_escalation_2026-11-22.md`), made-up chats, one-stage differences are within label noise.
