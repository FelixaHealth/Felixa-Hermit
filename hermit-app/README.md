# Felixa Hermit app

A single-file app: `index.html` (with `manifest.webmanifest`, `sw.js`, `icons/`). It holds the Stage charts (FEM, TEM, DEM), Traction pages, Pattern Map with Pre-toxic and Toxic patterns, Profiles, Radar and the manuals.

Owner rule (2026-11-26): everything in the app is computed by the Hermit engine, not typed in. Stage 1 covered the Pattern Map. Stage 2 covers the Flags tab, the Insights tab (incl. Hints) and the Results overview strip: all read the same engine result (`PTB.res`: snapshot offline, live after "Analyse a chat") and redraw on every new analysis; each page says which chat its numbers are from. Still demo data typed into the file (stage 3): the 12 exchanges `SPEC`/`SCRIPT` (stage charts, Traction, overview chart `drawOvChart`/`renderOv`, forecast, small radar) and the Escalation tab's exchange labels. The per-question advice texts on Insights are fixed guidance text; only which cards are marked "Found in this chat" is computed. The 12 questions come from the snapshot's `meta.categories` (engine `categories.py`).

## Open it

- Served by the engine (live analysis works): start `engine/run.sh` and open **http://127.0.0.1:8795/** (port from `PTB_PORT`; the Mac start script uses 8796). The engine serves `hermit-app/` at `/`, the same address as `/api`. `HERMIT_APP_DIR=/other/folder` serves another folder; if `engine/web/index.html` exists it is served instead. Only the app's own files are served (no `.py`, no `.md`, no dot files).
- From disk (snapshot only): open `index.html`. The Pattern Map shows the embedded snapshot and says that live analysis needs the engine.

## Pattern Map: where its data comes from

1. `demo/sample_chat.txt`: a made-up 180-message gaming guild chat (P A, P B, P C). It is only input.
2. `python3 hermit-app/build_demo_snapshot.py` runs the engine on it in-process (word rules, tracks `["escalation"]`, no AI, no network) and writes the result between `<!-- DEMO:start -->` and `<!-- DEMO:end -->` in `index.html` (`demo-result`, `demo-chat`). Run it again whenever the engine's patterns or the chat change.
3. The page reads patterns by `tier` (`pre_toxic`, `toxic`; a result without `tier` counts as `pre_toxic`) into the two tabs.
4. "Analyse a chat" (Pattern Map page): when the page is served by the engine, the file goes to `/api/upload`, `/api/analyse` runs, the job is polled and the map is drawn from the live result. The uploaded chat is deleted afterwards. Otherwise the page says live analysis needs the engine and keeps the snapshot.

`embed_pattern_library.py` copies the engine's Pattern Library into the Behaviour Patterns > Escalation tab (`plib-src`); run it when the library changes.
