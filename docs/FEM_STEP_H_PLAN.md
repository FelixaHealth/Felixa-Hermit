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
