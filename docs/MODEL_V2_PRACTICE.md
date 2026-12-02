# Practice test of the finalised model text (option `model_v2`, made-up chats, 2026-12-01)

This is a practice test. It checks whether each rule that the finalised text of the Felixa Escalation Model adds does what it says. It is not an accuracy figure and it is not a confirmation.

- The rules: `docs/FEM_THEORETICAL_MODEL.md` (sections 2 to 5 and 10) for the quiet track Q, T, T-prime and I. Built behind the engine option `model_v2`, OFF by default, with five parts (`prompt`, `threat`, `pursuit`, `delay`, `quiet`). Description of every rule: `engine/docs/ESCALATION_MODEL_SPEC.md`, section 16. Code: `engine/server/ptb_app/felixa_fem/model_v2.py`, with small changes in `loud.py`, `actions.py`, `tension.py`, `analyze2.py`, `fem_adapter.py`, `escalation_ai.py`, `hermit_reader.py`, `pipeline.py`, `config.py` and `main.py`.
- The text for T and T-prime in `docs/T_PROMPT_SPEC.md` section 12.

## 1. Method
1. **The chats were frozen first.** 24 new made-up chats (233 messages, one writer, no private chat, none of the earlier untouched set or case studies) were written with frozen expected T, I, E, B, stage, kind of I, quiet level and quiet form, and a one-line reason each, in `engine/evals/model_v2/frozen_set.json`. The file was committed alone (commit "model_v2 frozen set") before any code or prompt change. The expected values come from the model text, not from a run of the engine.
2. **The code was built after that.** The 24 chats were run with the code rules while the rules were being built (code only, no model), so they are NOT an untouched set: a rule could be shaped by what these chats showed. What was changed that way: the exclusion rule for a group chat with no reply links (first it flagged the group's starter, then it needed "nobody ever names this person"), the pause rule (a person who is back before half the stated time did not pause) and the merging of the separate silences of one person. The unit tests (`engine/tests/test_model_v2.py`, 29 tests) use their own made-up rows.
3. **Runs.** The engine (Hermit reader, tension layer and the four fix options ON in every run, so that ON and OFF differ by `model_v2` only) through the project's usual local caller (the `claude` command, Haiku), two runs with `model_v2` ON and two with it OFF, plus one run with the code rules only and no model (`code_only.py`). Scoring: `score_set.py`; noise between two runs of the same setting: `noise.py`.

## 2. OFF is the old result, exactly
- `python engine/evals/model_v2/off_vs_fix.py <checkout>` runs the Hermit pipeline on the fixtures of `test_hermit_look.py`, `test_hermit_flag_checks.py` and `test_tension_layer.py` (fake caller, made-up text; 14 variants: tension layer and fix options OFF and ON, with and without the escalation track) and prints one hash of each result. The hashes from a checkout of `origin/main` before this branch and from this branch are the same for all 14, also with `model_v2: false` written in the request (`--explicit-false`).
- The default escalation prompt and every old option combination are pinned by hash in `test_model_v2.py` (`663227d4...` and the all-three-options prompt), beside the older pins in `test_tension_fixes.py`. The ON prompt, with the two added phrases taken out, is the old prompt.
- `test_off_is_the_old_result_exactly_...` runs the pipeline with every fix option ON and `model_v2` left out, then `False`: the same result and the same text sent to the caller; with it ON only new keys appear (`result["fem"]["model_v2"]`, `result["hermit"]["tension"]["model_v2"]`, `result["fem"]["reader"]["model_v2"]`) and no old key is lost.

## 3. Results on the 24 chats
"Hit" is exact. Run 1 and run 2 of the same setting are separate model runs. The code-only run reads no model: the escalation prompt wording and the AI's tags (which place most T, T-prime and I) are not in it.

| Item (chats) | code only OFF | code only ON | model OFF r1 / r2 | model ON r1 / r2 |
|---|---|---|---|---|
| Exclusion (V01, V02, V19), Q level / form | 1 / 1 of 3 | 3 / 3 | 1 / 1 and 1 / 1 | 3 / 3 and 3 / 3 |
| Stonewalling (V03, V12) | 0 / 0 of 2 | 1 / 1 | 0 / 0 and 0 / 0 | level 2 / form 1, both runs |
| Punitive silence (V04) | 0 / 0 of 1 | 0 / 0 | 0 / 0 | 1 / 1 and 1 / 1 |
| Fading (V05, V24) | 1 / 1 of 2 | 2 / 2 | 1 / 1 | 2 / 2 |
| Push and pull (V06, V07, V18, V22) | 1 / 1 of 4 | 4 / 4 | 1 / 1 | level 4, form 3, both runs |
| Calming pause (V08, V09, V10, V20) | level 2, form 0 of 4 | level 3, form 3 | level 2, form 0 | 4 / 4 and 4 / 4 |
| No tension, night or slow replier (V11, V21) | 2 / 2 of 2 | 2 / 2 | 2 / 2 | 2 / 2 |
| Banter (V17) | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 |
| Kind of I (7 chats with an expected kind) | 0 of 7 (not given) | 4 | 0 | 5 and 5 |

Whole set, model ON run 1 / run 2: quiet level 24 / 24 of 24, quiet form 22 / 22 (1 false form label, 1 wrong form); T on the expected message in 3 / 3 of the 11 chats with an expected T (within 1 message: 8 / 8), T correctly absent in 5 / 5 of the 13 chats with none, T false alarms 8 / 8; I exact 20 / 19; E exact 22 / 22; B exact 23 / 23; stage exact 15 / 14. Model OFF run 1 / run 2: quiet level 13 / 13 (the old track only sees exclusion with reply links), T on the expected message 4 / 3 of 11 (within 1: 9 / 9), I exact 20 / 19, E 22 / 22, B 23 / 23, stage 14 / 14. The loud marks (T, I, E, B, stage) did not improve or get worse with the option beyond the noise: 19 and 20 chats differ between ON and OFF, but in almost all of them only the new fields differ (quiet level, form, kind of I); the loud differences are in the same chats and places where two runs of the same setting differ.

**Misses and false alarms of the new rules** (both model runs, unless said):
- **Q form false label, V06 (pings, no earlier tension):** reads "calming pause" (level 0, so no Q) for Sol, because Sol's late reply is a warm one ("Sorry, I fell asleep") and section 3.2, question 5 says a warm return shows the silence was a pause. Expected: no form. The level is right. A design consequence of question 5, not a count error.
- **Q form wrong, V12 (stonewalling, long gap):** the AI put the I on message 8, not 7, so the silence began before the fight and was read as push and pull. Level right (Q1), TA-7 on the late reply at 9 not found because T/I were read one message later. (Code only: the AI-less run found no I at all, so no tension and no Q.)
- **V03 stonewalling**: form and level right in both model runs.
- **Kind of I wrong (3 chats):** V16 (the threats are set aside for a person, see below, so the I and its kind come from a later message), V23 (a message with both kinds, "both", where "freedom" was expected) and V12 (the I was found on the wrong message). The kind itself is a fixed table; it is wrong only where the I is.
- **Threat alone (V15) and a threat with a hit back (V16): the new loud rule was not exercised.** In all six runs the engine's hand-off screen set these explicit threats aside for a person before FEM read them (`held_for_review` = 3 in V15, 3 and 5 in V16). V15 therefore ends at S0 (as expected) with and without the option; V16 ends at S2 on the insult only (I at 4, no E, no B, expected I 3, E 4, B 6, S4) with and without the option. The rule for a threat that passes the screen (an AI-read consequence threat) is tested in the unit tests only (`test_a_threat_alone_...`, `test_a_threat_counts_from_its_own_message_...`).
- **Delay rule:** TA-7 on V11 (night): none found, as expected, in every run. TA-7 on V12 at 9: missed in the model runs (see above), found in none of the code-only runs for lack of an I. The delay rule is exercised in unit tests (30 hour gap with tension: found with the option, not without; night gap with no tension: never).
- **Pursuit:** V08 and V23 find the I in both ON and OFF runs, so the pursuit candidates and the prompt wording gave no gain over the who-presses prompt already in the base on these two chats. V06 (pings place T): T was placed at 4 or 7 depending on the run, the expected message 7 was not hit in any model run; TA-11 stands on the pings in the code-only run (T at 6).
- **T and T-prime:** unchanged by this work. 8 false T alarms in the 24 chats come mostly from the tension layer reading a silent person's messages ("Hello?", "Is anyone going to answer me?") as tense signals (V01, V02) and from the model's habit to tag many T-prime (72 extra tags against 8 expected). T lands on the expected message in only 3 of the 11 chats with an expected T, and within one message in 8, with and without the option.

## 4. Noise between two runs
Same setting, same code, two model runs: ON run 1 against run 2, 5 of 24 chats differ in T, I, E, B, stage, kind or quiet fields (V02 stage, V07 T, V10 I, stage and kind, V16 T, V18 T); OFF, 3 of 24 (V07 T, V10 I and stage, V15 T). Every difference is in a T, an I or the stage, i.e. in what the model reads. The quiet level, form and person were the same in both ON runs for all 24 chats. Counts: T on the expected message 3 and 3 of 11 (ON), 4 and 3 (OFF); I exact (a message or none) 20 and 19 (ON), 20 and 19 (OFF).

## 5. Tests
- `engine/tests/test_model_v2.py`: 29 tests, ON and OFF for every rule: the prompt (hashes, combinations, reaches the reader only when asked), the kind of I, a threat alone, with a hit back, after another act and never released, pursuit, check-ins in a pair and not in a group, the delay rule (30 hour gap, night gap with and without tension), exclusion (with the ten-message rule), stonewalling, punitive silence, fading, push and pull (Q1, Q2, Q3), a late answer is Q1 only, the calming pause (kept, neutral return, open, expired, cold return, early return), the order of the five questions, no motive wording, no times, OFF identical.
- Full engine suite, per file, against `origin/main` (some files fail on main because `engine/web/js` files are missing): see the pull request. Only new failures are reported there.

## 6. What this does not show
- 24 made-up chats written by one writer, shaped partly during the build (section 1). No claim of accuracy. Results are about whether a rule does what it says.
- The model runs used Haiku through the Claude login only. A local model may differ.
- What was not built or could not be read: a D mark for a calming pause (it is reported, not marked); "a return with no mention of the earlier tension" and block or mute (cannot be read from words); a change of the loud 4 hour exchange grouping; B for silence after a fight (model 4.5) stays as it was. In a group chat with no reply links, exclusion is read by words (a proxy) and a group that never uses names cannot be read this way.
- Two chats (V15, V16) did not reach the threat rule because of the hand-off screen; the rule has unit tests only.

## 7. Files
`engine/evals/model_v2/frozen_set.json` (the 24 chats and the frozen expected values), `run_set.py` (the engine run), `code_only.py` (code rules, no model), `score_set.py`, `noise.py`, `off_vs_fix.py`; `engine/tests/test_model_v2.py`. The numbers of every run (no chat text) are in `engine/evals/model_v2/results/scores_*.json`.
