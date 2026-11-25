# Handoff: Hermit engine, accuracy work and deployment (status 2026-11-24)

Written so another chat can continue without the original conversation. Branch: `accuracy-harness` of `FelixaHealth/Felixa-Hermit`, draft PR #1. Nothing is merged to `main`. Owner: the product owner, who works from a Mac checkout.

## Rules the owner set
- Hermit only: do not merge or mix other apps (Vibecheck, Vito, Source/scrape/Twitch, PTB web pages). Keep user and project details out of external requests.
- Red and black flags are points of escalation (red = first message at S3 or higher, black = message where the chat crosses into High Risk). The Red and Black Flags sheet is a TEM word list, not the flags.
- Labellers: the owner is the only human (gold). Claude and local Ollama labels are silver. Source-list licences: "don't worry about it".
- Ollama stays on the owner's Mac. The Claude login is for testing only (switch `HERMIT_CLAUDE_LOGIN=1`, made-up chats only).
- Frozen Pattern Library and published results are not changed without the owner's approval; changes ship as patch plus measured effect. Fine-tuning comes after the review screen and labels.
- Style: short, plain, active voice; direct; no hype; say what is unmeasured.

## Where things are (all in the repo)
| Path | What |
|---|---|
| `owner-dashboard/` | Hermit owner dashboard (Python stdlib, SQLite, numbers only). `engine_connector.py` reads the engine; `check_setup.py` checks every link; 42 tests. |
| `engine/` | The Hermit engine (FEM, TEM, safety/High Risk, conflict and disagreement readers, Hermit AI reader, DEM v2). Copied from the owner's Mac branch `mac/hermit-ai-reader` (a801118), without web pages, integrations, mockups, scripts. `engine/HERMIT.md` describes it. |
| `deploy/` | Docker Compose (engine, dashboard, Caddy), env template, backup script, README. Images not built (no Docker daemon in the build environment). |
| `accuracy/` | Harness, sample chats, labelling and teach screens, results notes (see below). |
| branches `mac/dem-design`, `mac/hermit-ai-reader` | The owner's two local Mac branches, pushed unchanged for reference. `dem-design` holds a second DEM build (v0.1) that is not used. |
| `.github/workflows/ci.yml` | CI: dashboard tests, engine subset, accuracy self-test. Green on the latest commits. |

## Changes made to the engine (each measured or tested)
1. `felixa_safety/tem_lexicon.py`: "Sexual / strong profanity" maps to S3 (it defaulted to S4). Davidson held-out: S4 share of "offensive" tweets 75% to 16%, recall unchanged.
2. `escalation_ai.py`: reader instruction calibrated (mild-sign recall, strength levels). Held-out stage exact 62.5% to 75%; costs a few more false E marks.
3. `felixa_fem/loud.py`: S3 needs clear attacks from two different writers. Fewer false S3/E on 244 made-up chats; small effect.
4. Connector (`owner-dashboard/engine_connector.py`): asks for the escalation track so FEM/DEM use the AI reader; reader order Ollama then (switch) Claude login then word rules; records conflict, disagreement, highest stage, resolved.

## Measured so far (silver labels, made-up chats: read as direction, not accuracy)
- With the AI reader (Claude login) on 32 pilot exchanges: FEM stage exact 78%, within one 96%, kappa 0.85 (word rules 53%, 80%, 0.31); I mark lands right 12 of 12 found; T exact 15 of 20; E weakest.
- TEM lexicon on Davidson labels: S3+ catches ~77% hate and ~75% offensive (was ~3%), 8.8% of "neither".
- FEM rule variants (offline, 244 chats): none beat the engine except the two-writers rule. Remaining errors are reader errors (missed mild signs, strength too low).
- Details and caveats: `accuracy/results_*.md`.

## Known gaps and open decisions
- No human labels yet. The owner will label `accuracy/data/rater_sheet.csv` (round 1, 32 chats) and `rater_sheet2.csv` (round 2, 78 chats) with `accuracy/label_tool.html`. Merge: `rater_tools.py merge` (skips unfinished chats). Then run the engine and score against the labels.
- Threats: FEM does not raise its stage for a threat (High Risk handles it). The labelling guide scores a threat as severe. Owner to decide.
- Grooming and secrecy-plus-image requests with a child are not read by either reader (the 55 High Risk alerts are definition only). Most serious gap.
- High Risk over-fires against silver labels (some are label errors). Since 2026-11-25 pressure after a refusal is no longer High Risk: it reads as Toxic S3, and High Risk is danger to a person.
- 300+ patterns: registry in `accuracy/pattern_registry.csv` (304; 93 definition only incl. all 49 gaming entries). Gaming layer for the Hermit reader is not built.
- E (first S3) is placed late by 1 to 2 messages in about half the cases. Option offered: a reader instruction aimed at the answer-in-kind message.
- Review screen for fine-tuning: built (`accuracy/teach_screen.html`, `TEACH_SCREEN.md`). Not done: a larger teaching file (offered: 150 made-up chats, ~40 min of Claude time), fine-tuning itself, Ollama accuracy on the pilot sets (only one demo chat was read with qwen2.5:14b on the Mac).
- Deployment not done: needs hosting account, two domains (EU and US), Tailscale on the Mac with Ollama bound to its Tailscale address. EU data question: EU chats read by a Mac outside the EU may not meet data-location needs.
- The full app's review pages (Review area, Moderation page) are only in the Mac app, not in this repo.

## How to run
- Engine: `cd engine && pip install -r requirements.txt && ./run.sh` (set `PTB_HOME`, `PTB_PORT`). Dashboard: `cd owner-dashboard && python3 server.py`. Check: `python3 check_setup.py --dashboard URL --engine URL --ingest-key=KEY`.
- Accuracy: `accuracy/README.md`. Guard: `accuracy/guard.py`. Engine run on sample chats: `accuracy/run_engine.py`. FEM rule replay: `accuracy/fem_tune.py` (engine's Python). Reader instruction test: `accuracy/reader_prompt_eval.py` (Claude login, made-up chats only).
- Engine tests (subset): `cd engine && python -m pytest tests/test_fem*.py tests/test_dem.py tests/test_hermit_reader.py tests/test_hermit_route.py tests/test_tem.py tests/test_safety_ai.py tests/test_escalation_adapter.py` (about 900 tests). The full suite (~22,000) was not completed.

## Notes about the environment
- The cloud session could reach the owner's Mac only through an attached folder (`PTB-app`); that attachment is per session. The Mac's own PTB-app folder (branch `dem-design`) was not modified; test clones were deleted.
- Silver labels and the AI reader are both Claude: shared blind spots are possible. Treat all numbers as direction until human labels exist.
