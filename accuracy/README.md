# Felixa accuracy harness (FEM, TEM, DEM, Pattern Map, Flags)

Status 2026-11-22: harness, protocol, pilot sample and regression guard are built and self-tested on synthetic data.
No Felixa accuracy number was measured here: the engine code (GitHub) and the corpora (owner's Mac) were not reachable.

## Files
- metrics.py        confusion, P/R/F1, over/under escalation, stage distance, QWK, Cohen kappa, calibration, lead time, false alarms/100, DEM resolution, cross-correlation with lag, pattern lift, flag agreement, bootstrap over exchanges.
- analyze.py        full report (models, per stratum, correlations, error families) from gold + pred.
- guard.py          one-command regression guard on the held-out split; exits 1 when a metric worsens beyond tolerance; refuses a changed frozen gold (sha256).
- split.py          deterministic tune/held-out split by exchange id hash (50/50). Tune on `tune`, report only `heldout`.
- build_sample.py   writes data/sample_unlabelled.json (32 made-up exchanges, 192 messages, 14 strata, NO labels).
- rater_tools.py    `make` writes data/rater_sheet.csv for raters; `merge` joins two raters (+ adjudicated) into gold JSON and prints weighted kappa (gate 0.60).
- tests/test_metrics.py  self-test on synthetic data (not Felixa results): `python3 -I tests/test_metrics.py`.

## Rerun
1. Raters label data/rater_sheet.csv alone (copy per rater), following FEM_LABELLING_GUIDE.md and the Coding Manual for raters. They never see model output.
2. `python3 rater_tools.py merge data/sample_unlabelled.json r1.csv r2.csv [adj.csv] data/gold_frozen.json`
3. Engine command: reads {id:{messages:[...]}} on stdin, prints {id:{fem:[],tem:[],dem:int,red:[],black:[],hr:[],patterns:{},fem_p:[optional]}} on stdout.
4. First time: `python3 guard.py --gold data/gold_frozen.json --engine "<cmd>" --save-baseline`
5. After any change: `python3 guard.py --gold data/gold_frozen.json --engine "<cmd>"` (PASS or FAIL with per-metric before/after).
6. Full report: `python3 analyze.py --gold data/gold_frozen.json --pred pred.json --out report.json`

## Rules
- Only human labels are gold. Made-up chats are a development set. Model output is never gold.
- Frozen Pattern Library and published results stay untouched; changes ship as patch + measured effect.
- Numbers under n=30 exchanges carry the trust mark "low n"; under 5-10 "too small".
- No sheet term, slur or personal data goes into outputs. Examples are cut to 80 characters.

## Update 2026-11-22 (owner answers)
- Red and black flags are points of escalation: red = first message at S3+ (escalation point), black = message where the chat crosses into High Risk (danger to a person: a threat, a plan, self-harm intent, grooming). The word-list sheet is a TEM vocabulary layer, not the flags.
- Labellers: owner (human, the only GOLD), Claude (`claude_labels.py`, `data/labels_claude.csv`) and local Ollama (`ollama_labeller.py`, run on the Mac) are SILVER. Silver never goes into `gold_frozen.json`. `python3 rater_tools.py agree a.csv b.csv` prints weighted kappa between any two label files.
- fem_stage and tem_level in the sheet are the running stage reached at each message (tem 5 = High Risk, sticky).
- Source licences: owner said skip.
- Engine: not on GitHub. Felixa-Hermit holds only the owner dashboard, Felixa-PBT is empty, Felixa-Behavioural-Intelligence is Vito. `felixa_fem` and `felixa_safety` live on the owner's Mac, so the engine command runs there.

- `lexicon_eval.py` scores the TEM word layer on Davidson labels (needs the private lexicon CSVs and davidson.csv in one folder, never committed). Results: `results_tem_lexicon.md`. Patch: `patches/0001-*.patch` (proposed, engine file not in this repo).

## Round 2 for human labelling (2026-11-24)
- `build_sample2.py` makes `data/sample2_unlabelled.json` (78 made-up chats, 434 messages, mostly calm, six languages, groups of 3 to 5, young people, quotes, repairs, threats) and `data/rater_sheet2.csv`. No labels. Plain instructions for the labellers: `RATER_INSTRUCTIONS.md`.
- After labelling: `python3 rater_tools.py merge data/sample2_unlabelled.json r1.csv r2.csv data/gold2_frozen.json` (prints weighted kappa).
- `build_label_tool.py` makes `label_tool.html`, a one-file page for the human labellers (no server, no engine answers; exports the same CSV as the sheets). `rater_tools.py merge` skips any unfinished exchange instead of reading blanks as calm.
- `build_teach_screen.py` makes `teach_screen.html` (review the AI reader answers, export training data for the local Ollama model); `make_teach_sample.py` makes `data/teach_sample.jsonl` from made-up chats. See `TEACH_SCREEN.md`.

## Fine-tuning the marks model (2026-11-27, not yet run on the Mac)
`train_on_mac/` now holds a research pipeline for the local Ollama model that marks T, I, E, Toxic and High Risk: `aggregate.py` (consensus, agreement, human ceiling), `external_corpora.py` (public corpora as weak data), `build_curriculum.py` (weak stage 0, gold stage 1), `eval_report.py` (bootstrap intervals, strata, calm false alarms, lead time), `gate.py` (acceptance rule), `active_select.py` (what to teach next) and `run_pipeline.py` (one command, `models.json`, rollback). See `train_on_mac/README.md`.
- Weak labels are proxies from public corpora. They pretrain. They never enter held-out, validation or the human ceiling.
- Everything was tested with fakes only (`python3 -I -m pytest accuracy/train_on_mac`). Nothing needing Ollama, mlx or the network has run yet.

## Agreement study (2026-11-28, draft, not yet run)
`docs/STUDY_PROTOCOL.md` is a pre-registration-ready protocol for a non-inferiority study: do humans, local Ollama models and Claude agree about where a chat escalates (T, I, E, B) and which of the 39 patterns it shows? `study/` holds the code: one ratings format, agreement statistics (kappa, Krippendorff alpha with MASI, PABAK, bootstrap, non-inferiority test), a blind AI-rater runner, an enriched sampler and the report. Run order and file list: `study/README.md`. Tests: `python3 -I -m pytest accuracy/study`.
