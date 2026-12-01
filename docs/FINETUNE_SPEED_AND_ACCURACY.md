# Faster and more accurate marks model: the boost tools

Written 2026-11-27. Code: `accuracy/train_on_mac/boost/`. This extends `docs/FINETUNE_STRATEGY.md` and `docs/OLLAMA_TRAINING_GUIDE.md` Part C.

**Status: built and unit-tested with fake models. Nothing here has run on the Mac, against Ollama, mlx-lm or Claude.** No number in this document is a result. Every benefit below is a mechanism that should help, and the Mac run has to confirm it.

The model is Qwen2.5 7B or 14B, tuned with mlx-lm LoRA and served by Ollama. The tools are plain Python with the model clients injected, so the tests run in under a second.

Run the tests from `accuracy/train_on_mac`:

```
python3 -m unittest discover -s boost -t . -p "test_*.py"
```

## What each tool does

| File | What it does | Mechanism that should help |
|---|---|---|
| `teacher_labels.py` | Claude (through the `claude` login) labels many unlabelled chats in marks format. It asks n times and keeps a label only when at least k samples agree. Output is silver, tagged `silver:teacher`, with an agreement score. | More training data than humans can label. Self-consistency removes the teacher's own coin-flips. |
| `augment.py` | Renames speakers, adds light noise, crops windows, cuts calm negatives from escalated chats, repeats the owner's hard negatives, and calls an injected translator for ES and PL. | More variety from the same gold. Fewer false alarms on banter. Robustness to typos and chat layout. |
| `mix.py` | Builds `train.jsonl` and `valid.jsonl` from gold, silver, augmented and mined items under the safety rules. | Keeps silver at 60% or less, puts gold last, keeps validation human-only. |
| `ensemble.py` | Votes across N sampled answers and across models (base, tuned, rules). Gives a confidence, an abstain flag, calibration, and a "send to a person" decision. High Risk is a union. | Fewer random errors at test time. The system knows when it is unsure. |
| `fast_infer.py` | Builds Ollama requests with a JSON schema, a capped answer length, a right-sized context, keep-alive and a fixed seed. Runs batches on a thread pool. Benchmarks tokens per second and chats per minute. | No invalid JSON. Less wasted compute. Prefix cache reuse. More chats in parallel. |
| `quant_compare.py` | Runs one held-out file through several model tags and prints accuracy next to speed. | Picks the smallest, fastest build that does not lose accuracy. |
| `distill_small.py` | Turns teacher answers into a training set for a 3B or 7B student. Reports student against teacher with the strategy gate. | A model that answers several times faster. |
| `train_speed.py` | Writes the mlx-lm LoRA config. Chooses batch size by memory, estimates time, picks the best checkpoint, runs a 20-item smoke plan. | Fewer out-of-memory crashes, no wasted full runs, early stopping. |
| `hard_example_mining.py` | After an evaluation, finds train-side chats the model gets wrong. Groups them by error family. Writes a re-training set and a request list for new labels. | Spends training and labelling effort where the model is weakest. |

Shared helpers live in `_common.py`. Test fakes live in `_testutil.py`.

## Recommended order

1. **Baseline first.** Score the base model on the held-out file with `eval_marks.py`. Nothing else makes sense without this number.
2. **Smoke run.** `python3 boost/train_speed.py plan --items 20 --model 7b --smoke`. Follow the printed steps. This proves the whole path on 20 items and measures real training speed. Feed that speed back with `--measured-tok-s`.
3. **Fast inference on the base model.** Run `fast_infer.py` on the held-out file. Check that the invalid JSON rate is 0 and note chats per minute.
4. **Gold-only tune of the 7B** with the generated config. Score it. Run `hard_example_mining.py` on the train side, using answers from the base model or from cross-fit models (see caveats).
5. **Add augmentation** (`augment.py` then `mix.py`). Retrain. Score on the same held-out file.
6. **Add teacher silver** (`teacher_labels.py` then `mix.py`). Start with 1,000 chats. Retrain. Score. Keep it only if the held-out numbers do not fall.
7. **Tune the 14B** with 4-bit QLoRA using the best mix. Gate it.
8. **Quantisation experiment** with `quant_compare.py`.
9. **Ensemble and abstain.** Fit the calibration and threshold on the gold validation chats, never on held-out. Report coverage and accuracy when answered.
10. **Distil a 3B or 7B student** (`distill_small.py`) if latency still matters. The gate decides.

Change one thing at a time. Score the same held-out file after each step. Keep the model record the strategy asks for.

## Tool notes

### Teacher labels

```
python3 boost/teacher_labels.py chats.jsonl --out silver.jsonl --cache teacher_cache.jsonl \
   --heldout teach_heldout.jsonl --samples 5 --min-agree 4 --tolerance 1 --per-minute 30 --workers 4 --consent-cloud
```

- The call matches the engine's reader: `claude -p --output-format json --tools "" --no-session-persistence`, login not key, thinking off, text on stdin.
- The text goes to Anthropic. The tool refuses to run without `--consent-cloud`.
- Each sample is cached by chat-text hash. Stop and restart freely. Finished ids are skipped.
- T, I, E and B must agree within the tolerance in at least k samples. Toxic and High Risk must match exactly in at least k samples. Any split on High Risk drops the chat, so a danger some samples saw is never written down as calm.
- Held-out ids, the held-out flag and held-out chat text (even under another id) are all refused.

### Augmentation

- Property tests check that marks stay ordered and that cropped marks land on the same message.
- Cropping never cuts a T, I, E or B out of the window.
- Calm negatives come from escalated chats cut before the first mark. The tool skips chats with a flag before the cut.
- Hard negatives come from the owner's gold only. The tool raises if an item is not gold.
- Translation runs through an injected function. Hostile wording can soften in translation, so spot-check some output before trusting it.
- Augmented items carry a `parent` id. `mix.py` splits by parent, so no variant of a validation chat lands in train.

### Ensemble

- A vote has a name, a weight, and optional `keys`. The word rules can vote on toxic and High Risk only.
- Mark positions use the weighted median. Confidence is the share of weight within tolerance of it. Overall confidence blends the weakest mark with the mean, so one shaky mark shows.
- High Risk is a union across members and the rule floor. If members disagree on it, the result is `high_risk_disputed` and the chat goes to a person.
- `fit_temperature` and `Isotonic` calibrate the confidence on gold validation chats. `choose_threshold` finds the lowest cut-off that reaches a target accuracy and reports coverage.
- `route()` returns `answer` or `send_to_person` with reasons.
- Cost: n samples times m members multiplies latency. Sample in parallel and keep n at 3 to 5.

### Fast inference

- `format` carries a JSON schema built for the chat length. Ollama then constrains the output to it. The schema fixes the shape, not the order, so `parse_answer` and `in_order` still run and bad order still counts as an error.
- `num_ctx` rounds up to 2048, 3072, 4096, 6144, 8192 or 16384. A changing `num_ctx` can make Ollama reload the model, so `run_batch` sorts chats by context size.
- The system prompt comes first and never changes. The chat comes last. Ollama can reuse the cached prefix.
- Set these on the server (UNVERIFIED for your Ollama version): `OLLAMA_NUM_PARALLEL=4`, `OLLAMA_MAX_LOADED_MODELS=1`, `OLLAMA_KEEP_ALIVE=30m`, `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`. `fast_infer.server_env_recommendation()` prints them.
- Option to try later: a short system prompt, baked in during training (`train_speed.rewrite_system`). It cuts prefill on every call. It changes the prompt, so it needs a new baseline and the owner's approval.

### Speculative decoding (unverified, not tested here)

A small draft model proposes tokens. The big model checks them. Speed may rise. The answers stay the same.

- Ollama: as far as we know, no draft-model option. Check the release notes.
- mlx-lm: `mlx_lm.generate --model Qwen/Qwen2.5-14B-Instruct --draft-model Qwen/Qwen2.5-0.5B-Instruct --num-draft-tokens 3 ...`
- llama.cpp: `llama-server -m qwen2.5-14b-q4_k_m.gguf -md qwen2.5-0.5b-q8_0.gguf --draft-max 8 --draft-min 1`
- Check each flag with `--help` first. Same family and tokenizer for the draft. The distilled 3B student is a good draft.
- It may not help. Prefill of the long system prompt dominates short answers, and speculative decoding only speeds generation. Measure before you adopt it.

### Quantisation experiment

Question: which build is the fastest that loses no accuracy?

| Build | Expectation to test |
|---|---|
| Q4_K_M (Ollama default) | Fastest GGUF choice. Small loss expected. |
| Q5_K_M | About 20% bigger. Often closer to full precision. |
| Q8_0 | Near lossless. A 14B needs about 16 GB. Slower per token. |
| mlx 4-bit | Native Apple path. Outside Ollama. Tests the speed ceiling. |

Steps:

1. Tune once. Fuse the adapter. Convert to GGUF at each quantisation level with llama.cpp tools, or pull the matching tags. Create one Ollama model per level.
2. `python3 boost/quant_compare.py teach_heldout.jsonl --tags hermit-q4 hermit-q5 hermit-q8 --workers 4`
3. The script prints exact T, I, E, High Risk recall, Toxic precision, bad answers, tokens per second, chats per minute and p95 latency per tag.
4. It picks the fastest tag within 1 point of the best on exact T, I, E, with High Risk recall no lower than the best. High Risk gets no slack.
5. Run it twice per tag. The first call includes model load time.

### Distilling a small student

- `build` makes the student's training set from the teacher's sampled answers. `replicate` writes each distinct answer in proportion to its vote share, which passes the teacher's uncertainty to the student. `consensus` writes the voted answer only. Chats below `--min-conf` are dropped.
- High Risk is the union of the samples in every copy.
- Gold overrides teacher answers for the same chat. Validation holds gold only.
- `report` prints student and teacher side by side on the held-out file: exact T, I, E, High Risk recall, Toxic precision, false alarms per 100 calm messages, kappa against gold, share of the human ceiling, speed-up, and the gate verdict.
- The gate follows strategy decision 7: T, I and E exact do not fall, High Risk recall does not fall, Toxic precision does not fall, false alarms do not rise, at least 30 chats. High Risk gets no slack even if you pass `slack` for the other checks. With no High Risk chat in the held-out file the verdict is "inconclusive".
- A student that fails the gate is still useful as a draft model or as a cheap first pass. Its low-confidence chats can go to the 14B.

### Training speed

- Config keys follow mlx-lm LoRA: `batch_size`, `grad_accumulation_steps`, `iters`, `max_seq_length`, `grad_checkpoint`, `mask_prompt`, `lora_parameters`, `lr_schedule`, `save_every`. Key names change between mlx-lm versions (UNVERIFIED). Run `mlx_lm.lora --help` and edit the YAML if it rejects one.
- Defaults: LoRA rank 16, learning rate 1e-5, cosine decay with 5% warm-up, seed 7, 3 epochs, prompt tokens masked, gradient checkpointing on, effective batch 8.
- The 14B uses a 4-bit base (`mlx-community/Qwen2.5-14B-Instruct-4bit`), which gives QLoRA. mlx-lm should detect a quantised base on its own (UNVERIFIED).
- **Memory estimate (an estimate, not a measurement).** Weights, plus LoRA and Adam state, plus activations, plus logits. Activations are `batch * seq * layers * hidden * 34` bytes, or `* 4` with gradient checkpointing. Logits are `batch * seq * 152,000 * 4` bytes. The total times 1.2 must fit in 75% of memory. The formula is in the `train_speed.py` docstring.
- **Time estimate (an estimate).** `items * epochs * mean_tokens / tokens_per_second`. The default speeds are guesses. The smoke run measures the real one.
- **Length handling.** `max_seq_length` is the 99th percentile rounded up to 64. mlx-lm already sorts by length (UNVERIFIED), so the gain shows as lower padding waste. The tool reports waste with and without bucketing. True sequence packing is not offered, and the tool does not pretend otherwise.
- **Early stopping.** mlx-lm has none. `save_every` equals `steps_per_eval`, so a checkpoint exists at every validation point. `best-checkpoint` reads the log and names the checkpoint with the lowest validation loss. Copy it over `adapters.safetensors`.
- **Smoke run.** 20 items, 30 iterations. `check-log --smoke` passes only if loss fell, speed was measured and peak memory fits.

### Hard-example mining

Families: threat missed, grooming, high stage too low, pile-on, sarcasm false alarm, other false alarm, format error, other marks. Classification uses simple word cues and positions, so treat the labels as a triage aid.

Outputs: `hard_retrain.jsonl` (mlx format), `hard_retrain_items.jsonl`, `label_requests.json` (counts and ids only, no chat text) and `errors.json`.

The tool refuses the held-out file. It raises if a held-out id, flag or chat text appears in the items or answers.

## Expected benefits

These are mechanisms, not promises.

- **Gold-first accuracy:** more varied training chats (augmentation), a better first guess from teacher silver, and extra weight on hard cases (mining).
- **Reliability:** schema-constrained output removes invalid JSON. Voting removes random flips.
- **Safety:** High Risk is a union at every layer. Abstaining sends doubtful chats to a person.
- **Speed:** a right-sized context, capped answers, a shared prefix, keep-alive and parallel requests. Later: a lighter quantisation, a student model, or a draft model.
- **Training time:** a batch size matched to memory, a smoke run before the long run, early stopping.

## Untested until run on the Mac

- Every Ollama option in `fast_infer.build_request`, including schema constraint, `keep_alive` and prefix reuse. Whether `top_k=1` together with a schema behaves as expected.
- Whether Ollama reloads the model when `num_ctx` changes, and how much the bucketing saves.
- `OLLAMA_*` server settings and the speed gain from `workers`.
- All speculative-decoding flags and any gain.
- The mlx-lm config keys, QLoRA auto-detection, whether `iters` counts micro-batches, and the real tokens per second and memory.
- The claude CLI call in `teacher_labels.py` with real answers: format, rate limits, the cost per chat.
- The default thresholds (k of n, tolerance, abstain level). Tune them on gold validation chats.
- All accuracy effects: nothing has been trained.
- The error-family cues were not checked against real chats.

## Honest caveats

- **Silver teacher labels share the teacher's blind spots.** Claude can be wrong in the same way on thousands of chats. Self-consistency removes noise. It does not remove bias. A student trained on them learns the same bias with more confidence. Silver is capped at 60% of training, never enters validation or held-out, and gold goes last.
- **Gold held-out stays human-only.** No tool here labels, augments, mines or trains on it. The held-out id, flag and text hash are refused everywhere. The final claim rests on human labels. Do not tune thresholds on the held-out file either.
- **Augmentation never touches held-out and never enters validation.** Variants follow their parent's split. Noise and translation can change the feel of a message even when the marks stay. Translated hostility can soften.
- **Ensembles cost latency.** n samples times m members. Use them where a wrong answer is costly, or only on chats the fast single pass flags as unsure.
- **Mining on the train side understates the real error.** The model has seen those chats. Use answers from the base model, the previous round, or cross-fit models (`kfold_ids`). Re-training on mined chats can overfit them. Keep the repeat counts low and watch validation loss.
- **Confidence is not accuracy until it is calibrated,** and calibration needs enough gold validation chats. With a few hundred chats, expect noisy thresholds. Report coverage with every accuracy figure.
- **The schema does not enforce T < I <= E < B.** A valid JSON answer can still be out of order. It counts as an error.
- **A student can fail the gate.** Then it does not ship as the main model.
- **Privacy.** `teacher_labels.py` sends chat text to Anthropic. Chats are masked (P1, P2), and names inside messages are replaced by rules and a roster (some can stay). The owner has waived licence concerns. Privacy and consent for participants are still the owner's call. The tests and logs contain no real chat text.

## Recommended default configuration

Start here, then change one setting at a time.

- **Base:** Qwen2.5-7B-Instruct for iteration. Qwen2.5-14B-Instruct with 4-bit QLoRA for the final model.
- **Training:** the config from `train_speed.py plan` (rank 16, learning rate 1e-5, cosine, 3 epochs, mask prompt, gradient checkpointing, effective batch 8, best checkpoint by gold validation loss). Smoke run first.
- **Data mix:** gold repeated 3 times and placed last. Augmented gold: 1 speaker rename, 1 noise copy, 1 crop, calm negatives, 2 copies of each hard negative. Teacher silver only after the gold-only baseline, with 5 samples, k=4, tolerance 1, at most 60% of train. Then mined hard examples at 2 to 3 repeats.
- **Inference:** `build_request` defaults (schema, temperature 0, seed 7, `keep_alive` 30m), 4 workers, `OLLAMA_NUM_PARALLEL=4`, Q4_K_M until `quant_compare.py` says otherwise.
- **Decision layer:** single pass by default. On chats where the first pass is unsure or flags High Risk, sample 5 answers and combine them with the rules in `vote()`. Calibrate on gold validation. Send a chat to a person when it is below the threshold, when High Risk is disputed, or when the vote could not be read.
- **Gate:** `gate()` from `distill_small.py` (strategy decision 7) before any model replaces the current one.
