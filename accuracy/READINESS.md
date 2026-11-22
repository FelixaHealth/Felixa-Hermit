# Readiness for testing and production (2026-11-22)

| Item | Status | Evidence |
|---|---|---|
| Hermit owner dashboard tests | Pass | 27 passed (`owner-dashboard/tests`) |
| CI on this repo | None configured | No workflow files |
| Accuracy harness, guard, split, rater tools | Built, self-tested on synthetic data | `accuracy/tests/test_metrics.py` |
| TEM lexicon on Davidson labels, held-out | Measured | `results_tem_lexicon.md` (hate 77.0%, offensive 75.5%, neither 8.8% at S3+) |
| Strong-profanity stage patch | Written, not applied | `patches/0001-*`; target file lives with the engine on the owner's Mac |
| Engine (`felixa_fem`, `felixa_safety`) | Not reachable from this session | Hermit calls it at `HERMIT_ENGINE_URL` (default 127.0.0.1:8795) |
| FEM accuracy vs human labels | Not measured | No human gold yet |
| DEM | Not built | Design note only |
| Lexicon CSV licences (Surge AI, dsojevic, LDNOOBW) | Unchecked (owner: skip); required before shipping the CSVs | `tem_lexicon.py` docstring |

## Gates before production (proposed, owner to confirm)
1. Patch 0001 applied in the engine; `guard.py` PASS against a baseline.
2. Two raters (owner plus one) label the sheet; weighted kappa 0.60 or higher on FEM stage.
3. FEM within-one-stage and false-alarm gates met on held-out human gold.
4. Lexicon licence check, or a lexicon without those sources.
