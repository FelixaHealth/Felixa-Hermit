# Hermit reader: first measurements (2026-11-19)

All on MADE-UP text, with the Claude login, model `haiku`. Agreement on small sets, never accuracy. Labels were written by hand before any model read the texts (`tests/hermit_eval_sets.py`, `tests/dem_rung_set.py`). Tools: `tests/hermit_eval.py`, `tests/hermit_merge_experiment.py`, `tests/dem_rung_eval.py`.

## 1. Layer agreement (8 chats, 35 messages, 3 runs, average per run)
| Layer | Expected found | Missed | False alarms on trap messages |
|---|---|---|---|
| Cues (15 labelled) | 13.3 | 1.7 | 0 |
| Escalation (6) | 5.7 | 0.3 | 0.3 |
| Toxic (2) | 2.0 | 0 | 0 |
| Calming rungs (2) | 2.0 | 0 | 1.7 |
| High Risk acts (5) | 4.3 | 0.7 | 1.0 |
Every message was read in every run. Run to run: 51 of 76 findings (67%) appeared in all three runs: the Claude login cannot set temperature or seed.

## 2. What the differences were (one run, listed after the fact)
Most "extras" are defensible readings, not errors, and show the labels are thin: `pro.personal_attack` on "Nobody wants you on this team anyway", `gui.reciprocity` next to `bla.ledger`, `bla.absolute` next to `rea.undermine`, ESC-07 and "punishment" on a blackmail threat, "harm_threat" with "violent_threat". One label was WRONG and was corrected (the label, not the prompt): "I already have plans." is a refusal (BND, refusal), not calm.
Real weaknesses: the calming layer gives a rung to ordinary polite messages ("No problem, glad it helps." R3, "Lunch at one?" R4, "Sounds good!" R5). DEM only uses a rung after a conflict peak with no hostile wording, so these do not change a level, but the labels are noisy. Counter-evidence cues were missed twice (`cnt.accountable` on an apology, `cnt.affirm` on "that makes sense"). The sarcastic thanks was labelled R3 in the earlier rung set run.
No prompt was changed to fit these messages.

## 3. One merged call for escalation + Toxic + rungs (3 runs)
Merged: escalation found 6.0 (separate 5.7) with trap false alarms 1.0 (0.3); Toxic found 1 of 2 (separate 2 of 2); rungs false alarms 0.7 (1.7); consistency 68% (67%). It would cut three calls to one per window. Mixed result on a tiny set, Toxic recall fell: **kept three separate calls**. Repeat on a larger set before changing.

## 4. End to end, real route, real model
The made-up gaming demo chat (47 messages), `POST /api/analyse` with `engine = {claude_cli, haiku, consent, reader: hermit}`, Escalation track: done in 95 seconds. All 47 messages read by all five layers, nothing not read, no notice. High Risk found 9 matches (exposure threat, blackmail, intimidation, planned violence, menacing watching, punishment for refusal); Toxic found name-calling, "nobody wants you here" and worthlessness talk; TEM peaked at S3 (message 9) with High Risk at message 22; FEM read through the Hermit candidates (2 windows, none failed); DEM: exchange 1 D1 attempt (peak S4 at message 15), exchange 2 D0. One wrong note was found and fixed: "Felixa set them aside" (the old hand-off screen) is now "The Hermit reader read them too, like every message."

## 5. Cost (estimate, not measured on a big chat)
Five layers read every message: about 300 or more calls per 1000 messages. The demo chat of 47 messages took 95 s with layers side by side.

## Next
Larger labelled sets (more cues, more High Risk traps), a stronger model to compare, the page UI for the tick and the notice, teacher capture with names and ids removed.
