# Train Ollama on your Mac from the Teach answers

The owner's answers in the Teach page become training examples for the **marks task**: read a chat, answer with `T`, `I`, `E`, Toxic and High Risk. Everything here runs on the Mac. No chat text goes anywhere else.

What runs where
- **Dashboard (server):** collects answers and exports two files: `teach_train.jsonl` (training) and `teach_heldout.jsonl` (the check). The held-out items are fixed by a hash of their id, never appear in training and are the only fair test.
- **Mac:** builds the training files, runs the LoRA fine-tune, loads the result into Ollama and scores it on the held-out file.

## 1. Export (owner signed in, or with the dashboard's sign-in cookie)
In a browser while signed in as the owner, open `/api/teach/export/train` and `/api/teach/export/heldout` and save the two files as `teach_train.jsonl` and `teach_heldout.jsonl`. Real chats leave only with the consent flag, and people are masked as P1, P2.

## 2. Build the training files
```
cd accuracy/train_on_mac
python3 build_dataset.py teach_train.jsonl --out data/
```
An item counts when both blocks are answered. It stops if a held-out row is in the training file.

## 3. Score the base model first (the number to beat)
```
python3 eval_marks.py teach_heldout.jsonl --model qwen2.5:7b
```
Use any model you already run in Ollama. The script prints, for T, I and E, how often each is on the right message, and precision and recall for Toxic and High Risk. Answers that break the T, I, E order or are not JSON count as errors.

## 4. Fine-tune (LoRA, mlx-lm)
```
pip install mlx-lm
mlx_lm.lora --model Qwen/Qwen2.5-7B-Instruct --train --data data --iters 600 --batch-size 2 --adapter-path adapters
```
`--data data` reads `data/train.jsonl` and `data/valid.jsonl` (chat format, written by step 2). Watch the validation loss: if it rises while the training loss falls, stop earlier or use fewer iterations. Choose the base model that matches the one you scored in step 3 (the Hugging Face name of the same family).

## 5. Use the tuned model in Ollama
Ollama can load a LoRA adapter on top of a base model through a Modelfile. Check Ollama's current documentation for which model families accept adapters before you rely on it:
```
FROM qwen2.5:7b
ADAPTER ./adapters
```
```
ollama create hermit-marks -f Modelfile
python3 eval_marks.py teach_heldout.jsonl --model hermit-marks
```
If your Ollama version does not take the adapter for this model, fuse it first (`mlx_lm.fuse`) and convert to GGUF, then `FROM ./model.gguf`.

## 6. Decide
Keep the tuned model only if, on the held-out file, T, I and E are right more often, High Risk recall does not fall, and Toxic precision does not fall. Run step 3 on the same held-out file again each time you add answers and retrain, so the numbers stay comparable. Never add held-out items to the training file.

## How the tuned model reaches the engine
The marks task is a separate question from the per-message reading the engine's FEM and TEM use today. The tuned model answers it directly. Two ways to use it: (a) as a third reader in the Teach queue, so the next round of teaching starts from a better first guess; (b) as the engine's marks reader once the held-out numbers beat the current engine. Step (b) needs an adapter in the engine and the owner's decision.

---

# Research pipeline (new)

None of this has run on a Mac yet. It was tested with fakes: `python3 -I -m pytest accuracy/train_on_mac` runs in seconds and needs no Ollama, mlx or network. Start every real run with `--dry-run`.

Rules that hold everywhere
- Held-out items are fixed by the SHA-256 of the item id. They never train, never validate and never feed the human ceiling.
- Weak labels are proxies from public corpora. They pretrain (stage 0). They are never gold.
- Reports hold numbers and ids only. No chat text goes into logs, reports or tests. People are P1, P2.

## One command
```
python3 run_pipeline.py init                 # writes pipeline.json
python3 run_pipeline.py run --dry-run        # prints every command, runs none
python3 run_pipeline.py run --base 7b        # or 14b for the final model
python3 run_pipeline.py rollback             # live name goes back to the previous passing version
```
Steps: export check, aggregate, build_curriculum, baseline eval (cached), `mlx_lm.lora` stage 0 then stage 1, `mlx_lm.fuse`, GGUF, `ollama create`, eval_report, gate, `models.json`. Settings are in `pipeline.json`: LoRA rank 16, alpha 32 (mlx `scale` 2.0), learning rate 1e-5, loss on the answer only, epochs, seed. `mlx_lm.lora` has no early stopping, so the script trains in chunks, reads the validation loss and keeps the best adapter. A failed or inconclusive model is stored as rejected and never replaces the live model. `--path fuse` (default) fuses, converts with llama.cpp and loads a GGUF. `--path adapter` writes `FROM base` plus `ADAPTER`; mlx adapters are not in the PEFT format Ollama reads, so set `serve.adapter_convert_cmd` first. `run_pipeline.py doctor` lists missing tools.

## aggregate.py: consensus and the human ceiling
```
python3 aggregate.py teach_train.jsonl --out agg/ [--method majority|ds] [--gate 0.75]
```
Writes `consensus_gold.jsonl` (only blocks with at least 2 raters and agreement above the gate), `needs_adjudication.json`, `agreement.json` (exact and within-1 per T, I, E; Cohen kappa for Toxic, High Risk, De-escalation per message; Krippendorff alpha on T, I, E positions), `raters.json` (reliability, flag for a rater far below the others) and `ceiling.json` (each rater against the consensus of the others). The formulas are in the file header.
The current export keeps only the latest answer per item. For agreement it needs each row to carry `"teacher_answers": [{"rater": "<opaque id>", "target": {...}}]`. Until the dashboard adds that field, every item has one rater and nothing becomes consensus.

## external_corpora.py and fetch_corpora.sh: weak data
```
bash fetch_corpora.sh corpora/
python3 external_corpora.py cga_wiki corpora/conversations-gone-awry-corpus --out weak_cga_wiki.jsonl
```
Adapters for Conversations Gone Awry (wiki and CMV, read as plain JSON, no convokit import), CONDA, Civil Comments, CAD and ProsocialDialog. The rule that turns flagged messages into T, I, E lives in `mapping_weak.json` (I = first attack, E = next reply from another person that hits back, T = a short or sarcastic message just before I; null when unsure, or skip the item). Matched calm conversations become negatives with no marks. Every row has source `weak:<corpus>`, `held_out` false and the mapping hash. Column and key names in the mapping are unverified against the real files; the adapters stop with a clear error if one is missing. Licences: Civil Comments CC0, CAD and ProsocialDialog CC BY 4.0 (waived by owner), CGA and CONDA unverified (the owner must check before publishing).

`cad` (Contextual Abuse Dataset v1.1, `data/cad_v1_1.tsv`; pass the file or the unzipped folder): titles and `exclude_*` rows are skipped, each post body opens its thread, replies are ordered by time, speakers are masked P1... Any abuse primary (identity, affiliation, person directed, slur) -> toxic (I = the first one); a `threatening language` secondary -> a High Risk CANDIDATE; CounterSpeech -> de_escalation; Neutral and unannotated -> no marks; threads with no abuse are calm negatives. `prosocial` (allenai/prosocial-dialog; folder with train.json, valid.json, test.json, JSON lines): a context with `__needs_intervention__` -> toxic on that message (`toxic_labels` is editable), the reply after a `__needs_caution__` or `__needs_intervention__` context -> de_escalation, `__casual__` -> no marks. ProsocialDialog is a human-vs-AI-style dialogue (the second speaker is an agent): it teaches calming replies, not group dynamics. Both are weak silver, never held out, never gold, and `mapping_weak.json` (hash recorded) holds their rules. `fetch_corpora.sh` skips the ConvoKit step with a message when its download fails (expired host certificate); it never disables certificate checks.

**Public corpora in the Teach page.** `--to-teach-queue queue.jsonl` writes the corpus chats in the Teach loader's format, with the weak marks as reader a so a rater confirms or corrects them (`--model` ranks the picks with active_select, otherwise a stratified sample: derailed, calm, rare classes upweighted). The loader accepts only source `sample` or `real`, so the corpus is carried in `origin`, `pattern` and the id prefix `weak_`. Ids are salted so the dashboard's hash rule keeps them out of held-out. Their corrected answers count as gold only when two raters agree: pass `--consensus agg/consensus_gold.jsonl` to `build_curriculum.py`, which drops `weak_` items without it. With `--benchmark` the corpus is an outside benchmark: ids (`bench_`) land in held-out, nothing is written for training, and `build_curriculum.py` never trains on them.

## build_curriculum.py: staged data
```
python3 build_curriculum.py teach_train.jsonl --heldout teach_heldout.jsonl --weak weak_*.jsonl --out data/
```
`data/stage0/` is weak data, capped (default 60% of all training examples counting gold repeats), balanced by label type and calm vs escalated. `data/stage1/` is gold repeated 3 times, always last. Validation is gold only in both. `manifest.json` has counts, shares, sha256 of every file, mapping hash, seed and licences. It stops without writing if a held-out id is in the training data, a gold id hashes into held-out, or a weak or gold item has the same normalised text as a held-out item. Weak items that copy a gold item are dropped. Weak items with toxic text but no I mark are dropped by default.

## eval_report.py and gate.py: honest measurement
```
python3 eval_report.py teach_heldout.jsonl --model qwen2.5:7b --out reports/base [--samples 5] [--preds engine_preds.json] [--ceiling agg/heldout/ceiling.json]
python3 gate.py reports/base/report.json reports/tuned/report.json
```
The report gives T, I, E exact and within 1 and 2 messages, invalid JSON, order violations, Toxic, High Risk and De-escalation precision, recall and F1, false alarms per 100 calm messages, early-warning lead time, strata and a ceiling-normalised score. Every number has a 95% bootstrap interval over chats. `eval_marks.py` still works. The gate passes only if T, I, E are each equal within the interval or better and not lower, at least one improves, High Risk recall is not lower (no slack), Toxic precision is not lower, false alarms and invalid answers are not higher. Under 30 shared chats it prints `low n` and the verdict is inconclusive. Exit code 0 only for a pass.

## active_select.py: what to teach next
```
python3 active_select.py pool.json --model qwen2.5:7b --samples 5 --k 100 --out queue.jsonl [--other engine_preds.json]
```
Ranks unlabelled chats by disagreement between sampled answers, disagreement with another reader, and rarity (S3, S4 and High Risk candidates count extra), then picks greedily so near-duplicates do not pile up. Each pick has a `reason`. The output loads into the Teach page like `teach_queue.py` output.

## Mac setup used on 2026-11-27 (two environments)
`mlx-lm` and llama.cpp's converter pin different `transformers` versions, so they live in two virtual environments next to the repo: `.venv-train` (mlx-lm) and `.venv-convert` (the converter's requirements). llama.cpp is cloned to `tools/llama.cpp` and only `llama-quantize` is built (CMake, installed with pip). In `pipeline.json` set `serve.llama_cpp_dir` to `tools/llama.cpp` and `serve.convert_python` to `.venv-convert/bin/python`, and run the pipeline with `.venv-train/bin/python run_pipeline.py ...` so `mlx_lm.lora` and `mlx_lm.fuse` are found. The folders are not committed.

## First end-to-end check on the Mac (2026-11-27, 20 steps, made-up quality)
Qwen2.5-7B-Instruct, LoRA, batch 2, 20 iterations on 25 weak CONDA windows: 56 s including model load, validation loss 0.87 -> 0.19, peak memory 27.5 GB. Fuse (7 s), GGUF convert (23 s) and Q4_K_M quantise (20 s) worked, `ollama create` loaded the 4.7 GB model, and it answered 10 of 10 test chats in valid JSON (the base `qwen2.5:7b` answered 9 of 10). These numbers prove the path works, not that the model is good. One fix came out of it: the converter could not read the tokenizer file mlx-lm wrote, so the pipeline now copies the base model's tokenizer files into the fused folder first.

---

# SILVER development set (a progress meter, not evidence)

Before any human gold exists, `dev_set.py` and `dev_eval.py` give a quick read on how good the local marks model is. **SILVER means labelled by Claude.** It says nothing about agreement with people, never goes into gold or the human held-out set, and every report starts with the line `SILVER: development signal only`. The chats are made up (`accuracy/data/sample_unlabelled.json`, 32 chats, and `sample2_unlabelled.json`, 78 chats), so sending their text to Claude is fine.

```
python3 dev_set.py all --consent-cloud     # label with Claude (Haiku, claude CLI, 5 samples), then split. Reruns are free: samples are cached by text hash
python3 dev_set.py verify                  # DEV file still matches the sha256 in dev_manifest.json, no train row shares its text
python3 dev_eval.py --model qwen2.5:7b --model hermit-marks-v1 --claude --rules --out reports/dev
```
- **Agreement rule:** a label is kept only where at least 4 of 5 samples agree: T, I, E, B within 1 message, and the same Toxic, High Risk and De-escalation sets. The claude CLI has no temperature switch, so the five samples are five default-sampling (above 0) draws. Chats without agreement are listed in `data/silver_disagreement.json` with the failing parts, never guessed.
- **Older labels:** the 32 chats of `sample_unlabelled.json` are labelled again with fresh samples and compared with `labels_claude.csv` (`data/silver_vs_old.json`). The old file holds stages per message, so the comparison maps stages to marks; a mismatch is not an error of either side.
- **Splits:** `data/dev_silver.jsonl` (about 40 chats, chosen by id hash, stratified by calm, T/I/E, toxic, High Risk and group chats of 3+ speakers in proportion to what exists) and `data/silver_train.jsonl` (the rest). `data/dev_manifest.json` holds counts per stratum, sha256 of both files, label source, agreement rate and date. DEV is frozen: `dev_set.py split` does not rewrite it, refuses if its hash changed (`--refreeze` is the deliberate exception), and refuses to write a train row whose text hash is in DEV. DEV rows carry `held_out: true`, so `build_dataset.py` and `boost/teacher_labels.py` also refuse them. **Never let any tool train on DEV.** Rows are export-shaped (one per block, 0-based marks, `source: silver:claude`), so `build_dataset.merge` and `eval_report.py` accept them.
- **dev_eval.py:** one command, readers side by side: Ollama models (`--model`, repeatable), Haiku through the CLI (`--claude`; the labeller's own family, so read it as a ceiling-ish line) and the engine word rules (`--rules`, needs the engine running on `127.0.0.1:8795`, see `engine/run.sh`). Metrics: T, I, E exact and within 1, Toxic and High Risk precision and recall, false alarms per 100 calm messages, invalid JSON rate, mean seconds per chat, bootstrap intervals over chats and a per-stratum table. With about 40 chats every strata has under 30 chats: only large gaps mean anything. Output: `report.md` and `report.json`.
- Tests use tiny made-up fixtures and injected Claude, Ollama and engine clients: `python3 -I -m pytest accuracy -q`.
