# FEM: S3 needs clear attacks from two different writers (2026-11-22)

Change (`engine/server/ptb_app/felixa_fem/loud.py`, `_stage_of`): after "at least two clear attacks", S3 also needs those clear attacks (strength 2 or more) from at least two different writers. A clear attack from one writer, however often repeated, stays S2.
Why: S3 means the conflict feeds itself (the labelling guide's test: remove the first rude message, would the fight go on by itself?). One writer attacking again and again is a persistent S2.
Method: `accuracy/fem_tune.py` and `accuracy/marks_eval.py`, offline replay of the saved qwen2.5:32b reader candidates on made-up chats, AI consensus labels (silver). TUNE = `all` + `fresh` (130 labelled chats), HELD = `fresh3` + `fresh5` minus chats whose text is in TUNE (114).
About ten rule variants were compared (see `VARIANTS` in `fem_tune.py`); this is the only one that helped on both halves. Because HELD was used to compare those variants, its gain is likely a little optimistic.

| Measure | TUNE before | TUNE after | HELD before | HELD after |
|---|---|---|---|---|
| Loud stage exact | 69.2% | 70.8% | 67.5% | 69.3% |
| within one stage | 97.7% | 97.7% | 100% | 100% |
| too high / too low | 14 / 26 | 12 / 26 | 15 / 22 | 13 / 22 |
| False R-point flags | 35 | 33 | 16 | 14 |
| E found on the right message / within one (of 20 and 8 both-labelled) | 9 / 15 | 8 / 14 | 3 / 6 | 3 / 6 |
| False E (E where no R was labelled) | 9 | 7 | 7 | 5 |

Result: two fewer over-escalations and two fewer false E marks on each half, no change in under-escalation, one fewer exact E on TUNE.
Tests: two new tests (`tests/test_fem_s3_two_writers.py`), 906 FEM-related engine tests pass.
Not measured: the Claude reader on this rule (the saved candidates are qwen32b's), real chats. The effect is small: about 2 chats in 114.
Rules that did not help, for the record: one clear attack reaches S3, a threat counts as a clear attack, one severe message is enough, one sign group is enough, two-way chats need one clear attack, no objection requirement (no change), three mild digs make S2.
