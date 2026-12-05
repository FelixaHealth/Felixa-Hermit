# Claude login as the second reader in Teach (owner's own chats)

Today "Add to Teach queue" (Pattern Map, owner only) hands the chat to the Master's Teach page, which cuts it into windows and reads each with two readers: reader A (Ollama through the engine) and reader B (Claude through the engine's `claude_cli`, only if the owner ticks it and the engine has it). Inside claude.ai the engine is not there, but the app has the owner's Claude login (`window.claude`, the built-in reader `window.HermitReader`). This adds a third way: **the app reads each window with the owner's Claude login and the Master stores that reading as reader B**, so Ollama (A) can learn where it differs from Claude (B).

Only the owner's own chats, through the owner's signed-in dashboard session. Customers' chats (the contribute layer) are not touched: they stay Ollama only, Claude off.

## Rules
- Off unless the owner ticks "Read with my Claude login" in the Add to Teach queue panel. That choice is only offered when `window.__builtinOk` and `window.HermitReader` exist (the app is inside claude.ai with Claude allowed).
- The windows sent to Claude are the Master's **masked** windows (names replaced as for every Teach chat). The app never sends Claude anything the Teach queue would not hold. The text goes to Anthropic, as the existing built-in reader says.
- Reader A must be a real AI reader (Ollama). If the engine has no Ollama the Master refuses at begin (same error as today: "No AI reader is available. Start Ollama, ...") before anything is sent to Claude.
- Nothing changes for the existing routes and the existing `claude` flag (engine Claude). All existing tests pass unchanged.
- Window ids, masking, cutting, `pick_queue`, `held_out`, storing: exactly as `teach_ingest.process`. Reader B's name is `"claude"`.

## Master routes (owner session, same auth, CSRF and size rules as `POST /api/teach/from-app`)
1. `POST /api/teach/from-app/begin` body `{"rights": true, "messages": [{"who","text","at"}]}` -> `202 {"job_id","reader_a":"ollama","windows":[{"id","messages":[{"who","text","t"}]}]}` after masking and cutting (fast; no reader has run yet). It then reads every window with reader A in the background. If every window is already in the queue: `200 {"already_in_queue":true,"duplicates":n}` and no job. Errors as `from_app`: 400 no rights / no messages / no window, 409 no AI reader, 429 as the other jobs. At most 200 windows per chat for this route (more: 400 with a plain message, the owner can cut the chat).
2. `POST /api/teach/from-app/claude` body `{"job_id","results":[{"id","result"}]}`. `id` is a window id from begin. `result` is the engine-shaped reading of that window with messages numbered 1..n: `{"fem":{"exchange_results":[{"loud":{"by_message":[{"n","stage"}]}}]},"safety":{"tem":{"matches":[{"n","stage","hr","counted","game_banter"}]}}}` (only these fields are read; anything else is ignored; size cap 200 KB per result). A window the app could not read is simply left out of `results` (it is then not queued, counted in `skipped_unread`). The Master turns each result into reader B's marks and stages with `teach_reading.marks_from_result` and `stages` exactly as `read_window` does, waits for reader A to finish, runs `pick_queue`, stores, and finishes the job. `202 {"job_id"}`. 404 unknown job, 409 job not waiting for Claude or results already sent, 400 for an id not in the job or a malformed result (nothing stored).
3. Status: the existing job route shows the job with `step` one of `reading` (A running), `waiting_claude` (A may still run; the app is reading), `queue`, `done`, and the counts of `process` (`windows`, `a_done`, `b_done`, `added`, `differ`, `agreed_in_sample`, `skipped`, `held_out`, `duplicates`, `reader_a`, `reader_b`, plus `skipped_unread`). A job waiting for Claude for more than 30 minutes is cancelled with `error: "Claude did not answer in time"`. Cancel works as for any job.

## Bridge (the Teach tab, `web/teach_from_app.js`)
The app opens `teach.html#from-app` and talks to it with `postMessage` as today (origin checks unchanged). New messages:
- app -> tab: `{"type":"hermit-teach-chat","rights":true,"claude":"app","messages":[...]}` (the existing `claude: true|false` keeps its meaning).
- tab -> app: `{"type":"hermit-teach-windows","job_id","windows":[...]}` after begin; progress `{"type":"hermit-teach-progress","text"}` ; final `{"type":"hermit-teach-done", ...counts}` or `{"type":"hermit-teach-error","message"}`.
- app -> tab: `{"type":"hermit-teach-claude","job_id","results":[{"id","result"}]}`; the tab calls route 2 and then follows the job until it is done.

## The app (`hermit-app/index.html`, the Add to Teach queue script)
- A second checkbox "Read with my Claude login (this chat goes to Anthropic)" next to the existing Claude one, shown only inside claude.ai with Claude allowed; ticking it clears the engine-Claude box.
- On "Add to Teach queue" with it ticked: send the chat as above, receive the windows, read each with `HermitReader.analyse` on the window's messages (one at a time, with the busy card progress "Claude is reading window 3 of 12"), build the engine-shaped `result` for that window from the reader's output (`fem` stage by message, `safety.tem` matches with `hr`), send the results, then show the Master's counts in the existing message ("Added n windows ... where the two readers (ollama and claude) differ ...").
- A window Claude fails to read is left out; the message says how many. A rate-limit or "not allowed" answer stops the run, sends what was read, and says why in plain words (`HermitReader.why`).
- Every confirm and the consent tick as today. The licence layer's `use` call applies as for an analysis (one use per chat sent, not per window). Deciphering animations and the busy card unchanged.

## Tests
- Master: `owner-dashboard/tests/test_teach_claude.py` (same fake-engine fixtures as `test_teach_from_app.py`): begin (masking, windows, A running in the background, already in queue, no Ollama -> 409, no rights -> 400, cap -> 400, not owner -> 403, CSRF), claude (happy path stores items with reader_b "claude", marks and stages equal to what `marks_from_result` gives, `differ` counts, unread windows skipped, wrong job/id/result -> 404/400 and nothing stored, double send -> 409, timeout), existing routes unchanged; the whole master suite passes.
- App: `hermit-app/checks/teach_claude_check.js` (node + Playwright, fake master + fake Teach tab + `mock_claude.js`): the option is hidden without Claude, shown with it; the whole flow; a failed window; a rate limit; counts shown; nothing sent without the consent tick.
- End to end by the lead: real master with a fake engine as reader A, the real app in a browser with the Claude stand-in.
