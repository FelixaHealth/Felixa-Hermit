# Vendored engine

This folder is a COPY of the Pre-Toxic Behaviour engine of the Felixa app. Do not edit it here; change it in the source and copy it again.

- Source repository: `/Users/felixa/Documents/GitHub/Felixa-ptb` (git worktree of the Felixa app, branch `build/early-pattern-engine`)
- Source commit: `6fd1876fa80b34c417f73bf62b27b6df56fe768d` ("Apply the first round of adversarial-review fixes to the Pre-Toxic Behaviour engine (checkpoint, not final)")
- Contract: `docs/ptb/design.md` in the source; reasons: `design-decisions.md`; risk scale: `risk-scale-v1.md`
- Engine version: `ptb-engine-1.0.0`, cues `ptb-cues-1`, risk `ptb-risk-1.0.0`, catalogue `ptb-catalogue-1.0.0`

## What was copied (byte for byte, from `backend/`)

`ptb_types.py ptb_config.py ptb_cues.py ptb_boundary.py ptb_specs.py ptb_engine.py ptb_risk.py ptb_confidence.py ptb_reader.py ptb_llm.py ptb_prompt.py ptb_catalogue.py`
and the shared helpers `be_acts.py be_stance.py org_signals.py`; data: everything `backend/data/ptb_*` (cues, specs, behaviours, severity, manifest, confidence and risk parameters, schema).

The imports in these files are relative (`from . import ...`), so no import line had to change: the files work unchanged as the package `ptb_app.engine`.

## What was left out

The database, accounts, routes, audit, training, store, chain, evaluator, ingest, registry and stream modules, and `ptb_eval.py` (it needs the app's validation module). `ptb_reader.resolve_model` and `bench_file` mention modules that are not here; they are never called by this app.

## What this app adds around it

`ptb_app/pipeline.py` follows the Felixa evaluation harness (`scripts/ptb_eval.py`: prepare, read with model, build records, analyse_batch) without any storage. The one deliberate difference: a hand-off message is shown to a model only as `[message withheld]` (the source shows its text as unlabelled context).

`tests/test_engine_equivalence.py` runs the same conversation through this copy and through the source folder (imported by path, no bytecode written there) and compares the input hash, the versions and every flag.
