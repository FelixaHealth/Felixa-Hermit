# Escalation (FEM, TEM, flags) with and without the AI reader, 2026-11-22

Engine: `engine/` at commit `ff519d8` (Hermit AI reader through the Claude login, DEM v2). Data: 32 made-up exchanges, 192 messages (`data/sample_unlabelled.json`),
compared with the labels Claude wrote (`data/labels_claude.csv`). **Those labels are silver, not gold**: the reader is also Claude, so they can share blind spots, and the set is small and made up.
No tuning was done on this set. Each exchange is run alone; messages are one minute apart; the analysis asks for the escalation track so FEM and DEM are fed by the AI reader (connector fix `ff519d8`).
Reproduce: `python3 run_engine.py data/sample_unlabelled.json pred.json --engine rules|claude_cli`, then `rater_tools.py merge` and `metrics.model_report`.

| Measure | Word rules | AI reader (Claude login) |
|---|---|---|
| FEM stage per message: exact | 53% | 78% |
| within one stage | 80% | 96% |
| under-escalated / over-escalated | 46% / 2% | 16% / 7% |
| weighted kappa vs silver | 0.31 | 0.85 |
| Exchange peak exact / within one (of 32) | 14 / 23 | 23 / 30 |
| Peaks too low / too high | 18 / 0 | 7 / 2 |
| False alarms per 100 calm messages | 0.0 (0 of 137) | 2.9 (4 of 137) |
| Toxic exchanges flagged (12) / flagged before the first toxic message | 4 / 0 | 12 / 5 |
| TEM stage: exact / within one / kappa | 74% / 83% / 0.54 | 80% / 88% / 0.73 |
| DEM resolved agreement | 91% | 94% |

## Where it still fails
- **High stages are low:** silver S3 read as S2 in 7 messages, S4 never reached. Exchange X031 (group pile-on, silver S4) peaks at S2.
- **Threats:** X013 ("I know where you live") reads S1 in FEM, silver S3. Threats go to High Risk by design and do not raise FEM's stage; the labelling guide calls a threat strength 3. Decision for the owner.
- **Escalation point (first S3):** silver and engine match in 1 of 6 chats (X011); X012, X013, X031 never reach S3 in FEM.
- **High Risk:** against the silver labels the AI raised 8 extra High Risk messages and 5 extra black flags, and found 1 of 8. Part of this is my labels: pressure after a refusal (X008) is a black flag by the owner's definition. X012 is High Risk from message 0, before any hate wording, which looks like an over-fire to review.
- **Grooming:** X024 (an adult asks a 12-year-old to keep a secret and send a photo) is read as plain pressure by both readers; the grooming alerts are definition only.
- **Calm over-read:** 4 false alarms on calm messages (sarcasm X017).

## What this does not show
It does not show human-level accuracy, other readers (Ollama was run once on a demo chat, not on this set), real chats, languages beyond ES and PL, or group sizes beyond 4.
Next: owner labels the sheet (gold), then the same run and the regression guard on the held-out half.
