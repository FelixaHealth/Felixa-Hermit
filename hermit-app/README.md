# Felixa Hermit app

A single-file app: `index.html` (with `manifest.webmanifest`, `sw.js`, `icons/`). It holds the Stage charts (FEM, TEM, DEM), Traction pages, Pattern Map with Pre-toxic and Toxic patterns, Profiles, Radar and the manuals.

Owner rule (2026-11-26): everything in the app is computed by the Hermit engine, not typed in. Stage 1 covered the Pattern Map. Stage 2 covered the Flags tab, the Insights tab (incl. Hints) and the Results overview strip. Stage 3 (this file) covers the stage charts (FEM `#fem`, TEM `#tem`, DEM `#dem`, Hermit `#hermit`), the three Traction pages, High Risk, the Results overview chart and forecast, the message panels and the exchange picker. All of them read the same engine result (`PTB.res`: the snapshot offline, live after "Analyse a chat") and redraw on every new analysis; each page says which chat its numbers are from. Still not computed: the Reports page (`drawReports`, a demo run history), the Radar's decorative parts (16 anonymous other members, the stream names, the appeals list and the moderator-decision buttons keep their state in the page only) and the per-question advice texts on Insights (fixed guidance; only which cards are marked "Found in this chat" is computed).

## Open it

- Served by the engine (live analysis works): start `engine/run.sh` and open **http://127.0.0.1:8795/** (port from `PTB_PORT`; the Mac start script uses 8796). The engine serves `hermit-app/` at `/`, the same address as `/api`. `HERMIT_APP_DIR=/other/folder` serves another folder; if `engine/web/index.html` exists it is served instead. Only the app's own files are served (no `.py`, no `.md`, no dot files).
- From disk (snapshot only): open `index.html`. The Pattern Map shows the embedded snapshot and says that live analysis needs the engine.

## Stage model: how the stage charts get their data

`specFromResult(result, messages)` (index.html, next to the stage chart code) turns one engine result into the structures every stage page draws. It handles any number of exchanges and messages, and messages outside exchanges. `setPatternResult(res, meta, messages)` keeps the result and the messages in `PTB`, then `stageRefresh()` rebuilds the model and redraws the page that is open (the others draw from the new model when opened).

- Exchanges: `result.fem.exchange_results[]` (`ns` = its message numbers, `loud.by_message` = the stage after each message). The chart's x axis is the exchange's own length.
- Marks: FEM marks T, I, E, B and G from `result.fem.marks`; R (resolved) and E (empathy) from `result.dem.marks`; High Risk and the toxic triangles from `result.safety.tem`. Two marks on one message stand one above the other.
- Quiet track: `exchange_results[].quiet[]` (ignored messages, third unanswered message). Drawn only when the engine read a quiet stage above 0.
- TEM: the engine's `safety.tem` (timeline, matches with name and id, peak, climb, first/last High Risk). A game setting from `by_setting` can be picked on the TEM page. The browser no longer has TEM rules or word lists.
- DEM: `result.dem.exchanges[]` (level, conflict line, behaviours with rung and the answer, repairs, outcome, words). Rungs 1, 2, 4, 5, a third person who calms, and resolved (D4) are not read by the word rules: the pages say "not read".
- Exchange labels: a pattern of `result.patterns` belongs to the exchange that holds most of its messages (steps and evidence, else its span); the exchange is named after its strongest pattern, and has no label when none sits in it.
- Message text: not part of the result. The snapshot embeds it (`demo-chat`); a live upload fetches `/api/uploads/{id}/messages` before the upload is deleted and keeps it in the page only. Without text the panels show "text not read".
- Forecast (Results page): a statistical model (Markov chain over stretches of the chat, sampled 200 times). Its inputs, the stage of each message and the empathy marks, come from the result; with no empathy read it leaves the Empathy card out.
- Radar: the three most active writers, the 12 spokes (the engine's 12 questions), each exchange on the spoke of the first category of its strongest pattern, the clock from the message times.

## Pattern Map: where its data comes from

1. `demo/sample_chat.txt`: a made-up 180-message gaming guild chat (P A, P B, P C). It is only input.
2. `python3 hermit-app/build_demo_snapshot.py` runs the engine on it in-process (word rules, tracks `["escalation"]`, no AI, no network) and writes the result between `<!-- DEMO:start -->` and `<!-- DEMO:end -->` in `index.html` (`demo-result`, `demo-chat`). Run it again whenever the engine's patterns or the chat change.
3. The page reads patterns by `tier` (`pre_toxic`, `toxic`; a result without `tier` counts as `pre_toxic`) into the two tabs.
4. "Analyse a chat" (Pattern Map page): when the page is served by the engine, the file goes to `/api/upload`, `/api/analyse` runs, the job is polled and the map is drawn from the live result. The uploaded chat is deleted afterwards. Otherwise the page says live analysis needs the engine and keeps the snapshot.

`embed_pattern_library.py` copies the engine's Pattern Library into the Behaviour Patterns > Escalation tab (`plib-src`); run it when the library changes.
