# accuracy/study: do AI readers agree with people?

Tools for the agreement study in `docs/STUDY_PROTOCOL.md`. Pure Python, no network, no Ollama needed to test.
Test: `python3 -I -m pytest accuracy -q` (from the repository root). Run the commands below from the `accuracy` folder.
No chat text goes into any log, cache or report. People are masked as P1, P2.

## Run order

1. **Fix the protocol.** Fill in section 2 of `docs/STUDY_PROTOCOL.md`. Freeze the training data of the fine-tuned model. Write the hashes of its chats (or the chat files) down.
2. **Sample.** Put candidate chats in a JSONL file (`{"id","messages":[{"who","text"}],"source":"sample"|"real","consent":bool}`).

       python3 -m study.sample candidates.jsonl --out-dir study_out --exclude train.jsonl teach_heldout.jsonl --n-per-pattern 12 --n-calm 40 --n-random 40 --seed 2026

   Read `study_out/sample_report.md`. Look at the shortfall table before going on.
3. **Humans.** Load `study_out/study_sample.jsonl` into a SEPARATE Teach instance used only for the study (start the dashboard with its own `HERMIT_DATA` folder). Never export that instance as training data.
   The file has blank reader marks, opaque IDs and a shuffled order, so raters see no suggestion and no stratum. Each rater uses their own sign-in. The Teach rater ID (RTR-001 ...) is the rater ID.
4. **AI raters.** Write `raters.json`, then run. Keep the machine free of human answers: the runner reads only `id` and `messages`.

       [{"id": "qwen14-base", "backend": "ollama", "model": "qwen2.5:14b", "temperature": 0},
        {"id": "hermit14-ft",  "backend": "ollama", "model": "hermit-marks", "temperature": 0},
        {"id": "claude",       "backend": "claude_cli", "model": "<exact model id>", "temperature": 0}]

       python3 -m study.ai_raters study_out/study_sample.jsonl --raters raters.json --out study_out/ratings_ai.jsonl --training-hashes train.jsonl --date 2026-12-01 [--consent-cloud]

   Stop and restart freely: answers are cached (`ratings_ai.jsonl.cache.jsonl`). `--rate-per-min 30` slows calls down. `--retry-invalid` asks again for answers that were unreadable.
   The output says, per rater and question, how many answers were unreadable. Those chats have missing marks or patterns (never "none").
5. **Ingest humans.** Export `/api/teach/export/train` and `/api/teach/export/heldout` from the study instance (a study item can land in either file; use both). Convert:

       python3 - <<'EOF'
       from study import ratings as R
       from study.library import load_engine_library
       import common as C
       rows = C.read_jsonl("teach_train.jsonl") + C.read_jsonl("teach_heldout.jsonl")
       out, rep = R.from_teach_export(rows, load_engine_library(), rater_alias={"RTR-001": "H1", "RTR-002": "H2", "RTR-003": "H3"}, date="2026-12-05")
       R.write_ratings("study_out/ratings_human.jsonl", out); print(rep)
       EOF

   Check `rep`: rejected rows (unknown pattern keys), flags (order, pattern_without_tie, th_block_missing). Optional engine red flag: `ratings.from_engine_run(preds, n_by_chat)` gives an exploratory rater `engine-fem`.
6. **Report.**

       python3 -m study.report --ratings study_out/ratings_human.jsonl study_out/ratings_ai.jsonl --design study_out/study_design.jsonl --out study_out/report --primary-ai qwen14-base hermit14-ft claude --delta 0.10 --n-boot 1000

   Takes about 1 to 2 minutes for 300 chats and 6 raters. Writes `report.json` and `report.md`.

## Files

| File | What it is |
|---|---|
| `ratings.py` | The one ratings format (JSONL, one row per chat x rater), validation, loaders for the Teach export, AI runs and the engine's FEM. Positions are 0-based. |
| `agreement.py` | Cohen, weighted, Fleiss kappa. Krippendorff alpha (nominal, interval, MASI sets). PABAK. Within-k. Per-mark, per-pattern, group collapse. Pairwise classes HH, AH, AA. Bootstrap over chats. Non-inferiority test. Tested against hand-computed values and published examples. |
| `report.py` | Writes `report.json` and `report.md`. Tables only. "low n" under 30 chats and under 5 positives per pattern. Prints "Agreement is NOT shown" unless every primary test is non-inferior. |
| `ai_raters.py` | Blind AI runner. Two fixed, versioned, hashed prompts (marks: reuses `marks_task.SYSTEM`; patterns: the 39 library patterns). Backends `ollama`, `claude_cli`, `openai_compatible`. Cache, resume, rate limit. Cloud needs `--consent-cloud`. |
| `sample.py` | Enriched stratified sampler using the engine's pattern detectors. Writes the rater file, the private design file and a report with shortfalls. |
| `library.py` | The 39 patterns and their 6 effect groups (from the engine and from `hermit-app/embed_pattern_library.py`, read as text). |
| `test_*.py` | Tests with made-up positions and keys. |

Files the run makes:

| File | Who may see it |
|---|---|
| `study_sample.jsonl` | Raters (through Teach) and the AI runner. No stratum, no hits, no weight. |
| `study_design.jsonl` | Owner only. Stratum, how drawn, hits, inclusion probability, weight, text hash, original ID. |
| `sample_report.md` | Owner. Tables only. |
| `ratings_*.jsonl` | Analysis. Rater IDs only. No chat text. |
| `*.cache.jsonl`, `*.run.json` | Owner. Parsed marks and keys only, prompt hashes, counts. |
| `report/report.json`, `report.md` | Report. Tables only. |

## Things to know

- Stratum is hidden from raters and from the AI runner. Chat IDs are opaque hashes. The queue order is shuffled.
- The primary analysis is unweighted. The weights are approximate (the top-up pass depends on earlier draws). They only feed a sensitivity analysis.
- `temperature` must be 0 with one sample. Several samples need a temperature above 0 and the answer is the majority. The Claude CLI cannot set a temperature: the row says so.
- An AI answer that is not valid JSON, has an unknown pattern key, or has more than 5 patterns is counted as unreadable. It becomes missing data.
- "Families": the engine stores 12 Focus categories per pattern (the first one is used as the coarse level here). The 14 behaviour families of the catalogue are not stored per pattern, so no mapping to them exists yet. Add a `family_of` map to `Library` if the owner wants them.
- Bootstrap over chats does not capture the variation between raters. Read the leave-one-human-out table.
- The sampler needs the engine importable (`engine/server/ptb_app`, with its Python dependencies). Tests that call it skip when it is missing.
