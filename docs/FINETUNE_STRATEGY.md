# Fine-tuning strategy for the Hermit marks model

Written 2026-11-27. Status: strategy and tooling built on branches `finetune-ml` and `finetune-teach`. Nothing has been trained or measured on the Mac yet, and no accuracy number in this document is a result.

## Goal and the claim we can make

The local model reads a chat and marks where it turns hostile (T, I, E, B, D), plus Toxic and High Risk messages. The model serves research on proactive behaviour change, so the claim has to survive peer review. Perfect accuracy cannot exist, because trained human raters disagree with each other. The claim we aim for: the model agrees with a consensus of trained raters as well as the raters agree with each other, on chats it never saw, with error rates reported openly and High Risk recall protected.

## What exists today

- The Teach page collects rater answers. The export, `build_dataset.py`, `eval_marks.py` and the mlx-lm commands in `docs/OLLAMA_TRAINING_GUIDE.md` Part C turn them into a model. The path has not been run on the Mac.
- The only measured numbers come from 32 made-up chats scored against labels written by Claude (silver). The AI reader reached 78% exact stage agreement there. That figure guides development and carries no research weight.
- Known weak spots: high stages read too low (S3 as S2, S4 never reached), threats, grooming, and false alarms on sarcasm.

## The strategy in seven decisions

1. **Gold labels decide everything.** Three trained raters mark a few hundred real exchanges, with a double-coded subset of 100 to 150 for agreement. Disagreements go to adjudication. Dawid-Skene weighting estimates each rater's reliability. The human ceiling (rater-to-consensus agreement) becomes the yardstick: a model score is reported as a share of that ceiling.
2. **Two-stage curriculum.** Stage 0 teaches the model how conversations derail, using public corpora with proxy labels (Conversations Gone Awry, CONDA, Civil Comments). Weak data never exceeds 60% of training examples, never enters validation, held-out or the ceiling, and carries its label mapping and hash in the manifest. Stage 1 trains on gold labels, repeated three times and placed last, so human judgement has the final word.
3. **Base model.** Qwen2.5-7B-Instruct for fast iteration, Qwen2.5-14B-Instruct with 4-bit QLoRA for the final model. LoRA rank 16, learning rate 1e-5, loss on the answer tokens only, early stopping on gold validation loss, fixed seed.
4. **Hybrid system.** The word rules and High Risk safety layer stay in place as a floor. The model adds context: sarcasm, banter in gaming chat, slow escalation. A model answer never lowers a High Risk finding.
5. **Active learning.** The queue shows raters first the chats where the model disagrees with itself across sampled answers, where it disagrees with the rules, and where rare classes (S3, S4, High Risk) hide. This gives the largest gain per labelled chat.
6. **Abstain when unsure.** Self-consistency voting lets the system say "send to a person". Research reporting then states how often it abstains and how accurate it is when it answers.
7. **Gate every model.** A tuned model replaces the current one only if it passes `gate.py` on the held-out set: T, I and E exact do not fall, High Risk recall does not fall (no slack), Toxic precision and false alarms do not worsen, and the chat count is at least 30. Below that the result reads "inconclusive". Every kept model gets a record with data hash, report and rollback target.

## Evaluation rules for research

- Split by chat and by community, never by message. Freeze the held-out set before tuning and register the target thresholds in advance.
- Report weighted kappa, confusion matrices, bootstrap 95% intervals over chats, results per stratum (source, group size, language, calm versus escalated), false alarms per 100 calm messages, and early-warning lead time.
- Evaluate on a community the model never saw (an outside benchmark such as Conversations Gone Awry or CONDA) before claiming generality.
- Separate detection from prediction. Proactive change needs lead time, so define labels so they never use later messages to mark earlier ones.
- Audit bias: compare false alarm rates across dialects and groups.

## Open items and risks

- Licences of CGA and CONDA are unverified; check before publishing anything built on them. Civil Comments is CC0, the Contextual Abuse Dataset is CC BY 4.0.
- The mapping from public labels to T, I, E is a judgement call and ships as an editable file; every result records which mapping produced it.
- Ollama's adapter support differs by model family; the pipeline implements both adapter and fuse-and-convert paths, and neither has run on the Mac.
- Ethics approval and participant consent are the owner's to obtain before real chats are used in research.
- The model is untested on real chats. Treat any early number as a development signal.

## Order of work

1. Real exchanges and raters (Teach page with rater IDs and agreement analytics).
2. Baseline: score the base model and the rules on the first gold held-out set.
3. Stage 0 then stage 1 training on the 7B, gate, then the 14B.
4. Active-learning rounds until the gate passes on at least 100 held-out chats.
5. Outside benchmark, bias audit, then the research report.
