# Step H plan: FEM in the main results (2026-11-15, plan only, nothing built)

Goal: the Escalation, Conflict, Predictions and related pages can show FEM's reading, without rewriting them and without losing the Core. A plan for the owner to approve.

## What reads the Core today (from a search of `web/js` and `server/ptb_app`; counts are mentions, not a full audit)
- Web: `escalation.js` (11), `predict_model.js` (7), `related.js` (6), `predictions_page.js` (5), `strategies.js` (4), `workplace_runs.js`, `review_exchanges.js`, `conflict_page.js` (3 each), `conflict_model.js`, `steps.js`, `extras.js`, `app.js`.
- Server: `pipeline.py`, `main.py`, `talk_flow.py`, `predict_ai.py`, `tracks.py`, `tracks_ai.py`, `teach_routes.py`, `contexts.py`.
- Fields the pages use: per exchange (episode) `stage` ("S0" to "S4"), `stage_timeline` (message, stage), `ns` (messages), `steps` (the toxic build-up), `resolved` and `resolved_n`; and the result's `summary`, `levels`, `state`, `events`.

## What FEM gives (`exchange_results[]`, `marks`, `events`)
`loud.stage/peak` (number), `loud.by_message` (message, stage), exchange `ns`, marks Y/W/R/Q/G/B with `pattern`, events (code, strength, stance), quiet track, `close_call`, `profile`, `held` lane via `R.safety`.

## Mapping FEM to the Core's shape (an adapter, new file `server/ptb_app/fem_as_core.py`)
| Core field | From FEM |
|---|---|
| episode `stage` | `"S"+loud.peak` (or `loud.stage` for "now") |
| `stage_timeline` | `loud.by_message` |
| `ns` | exchange `ns` |
| `steps` (build-up) | FEM events in the exchange with the stage after each |
| `resolved`, `resolved_n` | G mark plus the cool-down |
| `summary`, `levels` | counts from the same fields |
| outlook / predictions | **not built in FEM (step P)**: the Predictions pages keep using the Core |

## Correction after reading the Core's real answer (2026-11-15)
The Core's answer is bigger than the field list above: besides `episodes` (with `stage`, `stage_timeline`, `roles`, `resolution`, `deescalation`, `escalation_start`, finding and confidence fields), it has `events`, `findings`, `toxic` (incidents with the build-up, summary by tag and identity), `escalation_starts`, `green_flags`, `safety_queue` and a `summary`. The contract is pinned in `tests/test_core_contract.py`. So the adapter is larger than I first said: expect **3 to 5 days of working time** instead of 1 to 2, and the Toxic escalation, De-escalation and Traction tabs each need their own mapping (build-up, green flags, resolution). A smaller first version can map only `episodes`, `escalation_starts` and `summary` and keep the Core for the rest.

## Steps
1. **Contract test first (low).** Write the Core-shape contract from the real fields above (a test that fails if the adapter drops one). Check each page's exact use by running the node page tests against an adapter-made result.
2. **Adapter plus a switch (high).** `escalation_engine = "core" | "fem"` per run, default `core`. FEM failure falls back to the Core and says so. The Core code and tests stay untouched.
3. **Reading cost (decision).** Word rules alone are weak (FEM 41% of attack chats vs 70.7% with the AI reader on Wikipedia chats). Choosing FEM in a run means picking the local AI reader (Ollama) at the Engine step; a chat takes about 8 s per 10 messages with the 32b model. Owner to decide the default.
4. **Pages (medium).** Escalation, Conflict, related and strategies pages read the adapter result. Predictions keep the Core until the outlook exists. The FEM tab keeps showing both side by side.
5. **Checks (medium).** Before and after on the 60 made-up chats and the 838 Wikipedia chats with the switch on `core`: results must be byte-identical. With the switch on `fem`: all node page tests and the 71 escalation UI checks pass.

## Gate
Evidence so far does not justify making FEM the default: on real Wikipedia chats the two engines have no clear winner, and on the early-warning question both lift the share of flagged attack chats about two-fold (see `FEM_BUILD_LOG.md`). So the switch defaults to the Core until FEM's extras (early warning, the quiet track, S3 rule) are tested on labelled chats.

## Risks
A page reading a field I did not find (the search is partial); a long chat with the AI reader is slow; the Predictions pages stay on the Core.

## First version built (2026-11-15)
`server/ptb_app/fem_as_core.py` (`overlay(core, fem)`): keeps the Core's whole answer and puts FEM's stages into it, so every page keeps reading the Core's shape. Each Core episode is matched to the FEM exchange that holds at least half of its messages (all 144 episodes of the 60 made-up chats matched; FEM has 60 exchanges); `stage` is the highest FEM stage among the episode's own messages, `stage_timeline`, `escalation_start` (FEM's Y mark), `escalation_starts` and `summary.highest_stage` follow. Events, findings, the toxic build-up, green flags, resolution and roles stay the Core's (`stage_source.limit` says so). Switch: `POST /api/jobs/{id}/fem` with `{"apply": true}` returns the overlaid `escalation`; the default is off and the Core's answer is byte-identical. FEM not read: the Core's answer comes back. Tests: `tests/test_fem_as_core.py`. On the 60 made-up chats the highest stage differs from the Core's in 9 chats (a difference, not an error: the two engines disagree). Not done: a switch in the app's pages (the FEM tab does not call it yet), re-mapping events, build-up, green flags and resolution to FEM, the Predictions pages (they stay on the Core until the outlook exists).

## Second version: FEM's stages as a setting (2026-11-15)
- Owner decision (revised the same day): the Core is NEVER removed and stays the default; FEM becomes the default only after tests show it does a better job (`docs/FEM_VS_CORE_TEST_PLAN.md`). `config.escalation_engine()` is "fem" by default since 2026-11-16 (after the tests); `PTB_ESCALATION_ENGINE=core` brings the Core's stages back. In a run with the Escalation track the pipeline now makes the Core's answer, then FEM's reading from the same engine flags (no extra model call), and puts FEM's stages into the Core's shape (`fem_as_core.overlay`). The Core's own answer stays beside it as `escalation_core`; FEM's reading as `fem`. The Disagreement (talk flow) is built from the overlaid answer.
- FEM's stages now also reach: each toxic step and each repair (`toxic.incidents`, `green_flags`, `deescalation.levels` and peak). Still the Core's: which messages are events, findings, whether an exchange is resolved, roles, the safety queue, and the Predictions pages' input.
- The FEM tab has a switch "Show FEM's stages on the other pages" (off by default; client-side when both answers are in the result) and says which engine the other pages show. Tests pin the Core (autouse fixture in `tests/conftest.py`).
- In this mode FEM reads with the engine's flags and the word rules; it does not use FEM's own AI reader (the tab's button still reads with it and applies the result). Word rules alone gave less in the tests (FEM 41% against 70.7% with the reader on Wikipedia chats), so this is weaker than a FEM reading with the reader.
- Evidence behind the decision: no clear winner against the Core on real Wikipedia chats; FEM is the stricter filter. The switch back to the Core stays one setting.
- Left: the outlook for the Predictions pages (step P); resolved/cooling from FEM's cool-down; a button in the tab to re-read with the AI reader and apply it in one step.
