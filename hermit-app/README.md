# Felixa Hermit app

A single-file app: `index.html` (with `manifest.webmanifest`, `sw.js`, `icons/`). It holds the Stage charts (FEM, TEM, DEM), Traction pages, Pattern Map with Pre-toxic and Toxic patterns, Profiles, Radar and the manuals.

Owner rule (2026-11-26): everything in the app is computed by the Hermit engine, not typed in. Stage 1 covered the Pattern Map. Stage 2 covered the Flags tab, the Insights tab (incl. Hints) and the Results overview strip. Stage 3 covered the stage charts (FEM, TEM, DEM, Hermit), the three Traction pages, High Risk, the Results overview chart and forecast, the message panels and the exchange picker. Stage 4 covers the Radar, Reports, Profiles, Usage, the Analysis wizard and the Raid Night Guild overview. Stage 5 (2026-11-26) covers community Policies: the user's policy list goes to the engine and the engine's `policy` block is shown. All of them read the same engine result (`PTB.res`: the snapshot offline, live after "Analyse a chat" or an Analysis run) and redraw on every new analysis; each page says which chat its numbers are from.

## What is still not computed (and says so, or is a setting)

- Per-question advice texts on Insights: fixed guidance. Only the "Found in this chat" marks are computed.
- Workspace setup is the user's own input, not a result, and nothing is shipped in it any more: Members, Events, Folders and the environment research dossier start empty (Policies start as only the built-in HR-SAFETY). The workspace name ("Raid Night Guild"), the environment name ("Sample raid guild chat") and the setup defaults (age group adults, Games and play) are still typed-in labels and settings. The "Viewing as admin" and "Admin only" badges are a role label; there is no sign-in behind them.
- Engine prices on the Usage page (13 model names and prices) are typed-in settings with a "price check" that reads the providers online; the "Typical analysis" cost assumes 11,000 tokens in and 1,300 out (labelled as an assumption). Token counts and cost of a run are "not read": the engine reports neither. The word rules count as $0.
- The Analysis wizard: sources come from the engine (`/api/sources`); with no engine there are none. Its volume estimate for a live source or event uses assumed rates (`LIVE_PER_DAY`, `EVENT_PER_HOUR`), which can be typed over. Run sends the source to `/api/sources/{id}/analyse`, which reads with the word rules at the balanced level: the period, engine and sensitivity chosen in steps 2 to 4 are not sent (the Run panel says so). Scheduling an event does nothing.
- Reports keep no history: one bar per analysis made in this visit (`RUNS`), starting with the snapshot.
- Manuals and the Appendix are documentation text.

## Stage 4: how the new pages get their data

- Radar: every writer of the chat is a person. The control "People shown" (Top N of M, or All) sets how many are drawn on the radar and the timeline; the group stage always counts all writers. A person's stage at message n is the stage the engine gave after that person's last message inside the exchange (`fem.exchange_results[].loud.by_message`); no stage before their first message in an exchange. The 12 spokes are the engine's 12 questions; an exchange sits on the spoke of the first category of its strongest pattern (`patSpoke`), and with no pattern read the people sit on a spoke boundary. The clock is `times`. Below the radar: the stage timeline (group and each person), then People, Patterns and Toxic lists. Removed: the 16 anonymous members, the stream/environment menu and its multi-tile code, the moderator queue with its light/pause/ban buttons, the appeals list. The Level and Frame badges now read the result's sensitivity and context. Only the background colour choice is kept (a setting in the browser).
- Reports (`drawReports`, `recordRun`): FEM peak, TEM peak (`safety.tem.peak`), DEM level (`dem.exchanges`), pattern counts (`patterns`) and the High Risk count of each run. "not read" when the engine did not read that track.
- Profiles (`drawProfiles`): one card per writer: message share, stage after their own messages, toxic wording matches and High Risk written (`safety.tem`), calming and empathy marks, and the patterns where they hold a role (`patterns[].roles`). This replaces an embedded hand-written sample page.
- Usage (`usDraw`): analyses of this visit with messages read, engine, AI calls and seconds from `summary`.
- Overview: the "latest analysis" pills read the result (context, sensitivity, FEM profile, messages read).

## Stage 5: Policies

A policy says which kinds of behaviour a community treats as a breach. The engine does the matching; the page only sets the list and shows the answer.

- Where: the Policies page (Environment menu, next to Events and Folders). `+ Policy` takes a short code (letters, numbers and `- _ . :`, no spaces), checkboxes for the kinds of behaviour (threats, harassment, pressure, provocation, retaliation, spam, toxic wording, each with a plain explanation) and on or off. Each policy can be switched, edited (not its code) and removed (it asks first). `HR-SAFETY` (High Risk, danger to a person) is always shown first, locked on: it cannot be edited, switched off or removed.
- Version label: "default" until the first change, then v1, v2 and so on; it goes up by one with every change (add, remove, switch, edit). The list is kept in this browser (`localStorage` key `hermit.policies.v1`), per environment while the page is open. Nothing goes to a server except with an analysis.
- Sent with the analysis: the Analysis wizard run on a source (`/api/sources/{id}/analyse`) and "Analyse a chat" on the Pattern Map (`/api/analyse`). Nothing is sent while the list is still the default (the engine then uses only HR-SAFETY).
- Shown: the result's `policy` block. On the Policies page each policy shows its number of findings, and a list that opens the message in the same message viewer as the stage charts. Flags and Insights get one line ("Policies (list v2): 22 of 28 findings match a policy ...") with a link to the page, and a flag that breaks a policy gets a "Breaks policy" badge.
- Findings are candidates. Nobody has confirmed them and nothing is stored.
- With no engine: the default snapshot (built by `build_demo_snapshot.py`, which now includes the `policy` block for the default list) shows its counts. Once the list differs from the list the shown result was matched with, the page says "not read: needs the engine" (opened from disk) or "not read for this list ... run the analysis again" (served by the engine). The browser never matches anything itself.
- Not connected: the setup wizard's step "Policies" (a written-rule checklist drafted with AI, with typed culture defaults) does not feed the matching. It says so. The old rule list with stances (Allowed, Note only, Not allowed) and the "Check policy with AI" box on the Policies page are gone.

## Add to Teach queue

On the Pattern Map, after a live analysis, the owner can send that chat to the Teach module (dashboard, http://127.0.0.1:8821; change with `localStorage` key `hermit.teach.url`). A consent tick is required; Claude as second reader is a separate tick, off by default. The app opens the dashboard's Teach page in a new tab and hands the chat over with `postMessage`; the dashboard's own owner sign-in does the rest. The app never holds the ingest key. See owner-dashboard/README.md.

## Sharing chats to improve Hermit (off unless a master address is set)

The contract with the Hermit master (the owner dashboard) is `docs/CONTRIBUTE_API.md`. This is the app side. With no master address nothing is shown and nothing is sent: the page asks the engine one question (`GET /api/contribute/config`, which answers 404 when `PTB_MASTER_URL` is not set) and stops.

- Where the address comes from, in this order: `<meta name="hermit-master" content="https://...">` in the page; the browser value `hermit.master.url` (set by opening the app once with `?master=https://...`; the address is then removed from the address bar, and `?master=off` clears it); the engine, from `PTB_MASTER_URL`. Only https is accepted (http only for 127.0.0.1 and localhost), and only the origin (no path) is used. An engine adds that origin to `connect-src` of its page headers when `PTB_MASTER_URL` is set; a copy served by an engine with no `PTB_MASTER_URL` cannot reach another address, so set it there rather than using `?master=`.
- First run: a few seconds after the app can be used, a window "Help improve Hermit?" shows the agreement text and version that the master serves. "No thanks" (or Escape) is remembered and never asks again; "Yes, I agree" calls `register`. If the text cannot be loaded nothing is shown and the app tries again at the next load. If the master later says the agreement changed (`needs_reconsent`), the window asks again.
- After an analysis (a live one, with at least 4 messages), a person who agreed sees the card "Share this chat to improve Hermit": a rights box and a button. Only then is the chat sent: `POST /api/contribute/chat` with `{messages:[{who,text,at}], rights:true}` (the messages the app already holds, nothing else, each text cut to 4,000 characters, at most the latest 20,000 messages). The card shows sending, queued, already shared, or an error with Try again; a revoked token (401), the daily limit (429) and a chat that is too big (413) each get their own plain sentence.
- Settings, Sharing for training: the answer, the short install id, "Change my answer", and "Stop sharing and delete what I shared" (asks first, then calls `revoke` and clears the token).
- Kept in this browser: `hermit.master.url` (the address, only when set from `?master=`) and `hermit.contrib` = `{answer: 'yes'|'no', install_id, token, terms_version, master, older}`. `older` holds earlier tokens (after saying yes again) so that "Stop sharing" can revoke them too. A chat is never kept in the browser, not even after a failure. If the browser blocks storage the answer lasts for the visit only.
- Server text is shown with `textContent` only. The page calls no address except the master.
- Check: `node hermit-app/checks/contribute_check.js` (starts a fake master with made-up data and drives the page headlessly; screenshots go to `$CONTRIB_SHOTS`). `engine/tests/test_contribute_app.py` runs it when node and playwright are installed.

## Open it

- Served by the engine (live analysis works): start `engine/run.sh` and open **http://127.0.0.1:8795/** (port from `PTB_PORT`; the Mac start script uses 8796). The engine serves `hermit-app/` at `/`, the same address as `/api`. `HERMIT_APP_DIR=/other/folder` serves another folder; if `engine/web/index.html` exists it is served instead. Only the app's own files are served (no `.py`, no `.md`, no dot files).
- On a phone (same Wi-Fi): start `engine/run.sh --phone` and open the link it prints, once. The files you choose on the phone (Files or Photo Library, several at once) are read by the engine on the computer. **Screenshots** of a chat are transcribed on its own, with no check by a person: the engine reads the words in the pictures (`POST /api/ocr`, Apple's text reader, so a Mac), the page turns the draft into a table (who said what, in order; a message with no side takes the side of the one before; names from the pictures, else P A and P B) and adds it like any chat file, on the Source step and on the Pattern Map. Two or more screenshots chosen together are one chat. The draft is dropped from the engine at once. The words may be wrong in places; the source says it has no dates. The copy inside the Claude app has no engine: it shows the demo, says so on the Source step and in a help dialog (`#eng-d`), and does not add made-up files.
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
- Forecast (Results page): a Bayesian model (a Markov chain over stretches of the chat for escalation, Beta posteriors for conflict and healthy talk, sampled 200 times). Every chance starts from a low prior (a calm chat is expected to stay calm; prior strength and rates are the constants `PRI_*` in `renderPred`) and is updated by this chat only, with older stretches counted a little less (`DISC` = 0.95). A chat with no sign in any stretch shows the label "No sign of it" on the escalation and conflict cards. `hermit-app/checks/predict_check.js` runs the page's own model on made-up stage sequences. Its inputs, the stage of each message and the empathy marks, come from the result; with no empathy read it leaves the Empathy card out.

## Pattern Map: where its data comes from

1. `demo/sample_chat.txt`: a made-up 180-message gaming guild chat (P A, P B, P C). It is only input.
2. `python3 hermit-app/build_demo_snapshot.py` runs the engine on it in-process (word rules, tracks `["escalation"]`, no AI, no network) and writes the result between `<!-- DEMO:start -->` and `<!-- DEMO:end -->` in `index.html` (`demo-result`, `demo-chat`). Run it again whenever the engine's patterns or the chat change.
3. The page reads patterns by `tier` (`pre_toxic`, `toxic`; a result without `tier` counts as `pre_toxic`) into the two tabs.
4. "Analyse a chat" (Pattern Map page): when the page is served by the engine, the file goes to `/api/upload`, `/api/analyse` runs, the job is polled and the map is drawn from the live result. The uploaded chat is deleted afterwards. Otherwise the page says live analysis needs the engine and keeps the snapshot.

`embed_pattern_library.py` copies the engine's Pattern Library into the Behaviour Patterns > Escalation tab (`plib-src`); run it when the library changes.

## Built-in reader (no engine: Claude through your Claude login)

When the page is opened inside Claude (as an artifact) there is no Python engine, so Hermit reads chats itself. Nothing to install, no Mac, no server.

- **What it reads (any file):** WhatsApp exports, `Name: message` text (also pasted), CSV, JSON, Excel (`.xlsx`, `.ods`), Word (`.docx`, `.odt`), PowerPoint (`.pptx`), PDF with real text, HTML, RTF, zip files (the chat or sheet inside), and screenshots of a chat (Claude looks at the picture and writes down who said what). The page unpacks the file itself. Text that is not in a recognised chat layout (notes, transcripts, odd tables) is turned into messages by Claude, and every message must be found word for word in the original or it is dropped. Several files or pictures at once are added one after the other.
- **What it makes of it:** one list of messages, in order, with the people named P1, P2 and so on (the real names stay on the source row, for example `P1 = Mia, P2 = Leo`; the analysis itself only sees P1, P2. The preparing step for unrecognised layouts and for screenshots does see the original words, because it has to read them) and an ISO timestamp for each message when the file has one (Excel date numbers, WhatsApp dates, dates Claude finds, dates on screenshot dividers). A file with no times says so; Hermit never makes a time up.
- **What it cannot do here:** voice and video recordings (a web page cannot turn speech into text; use a transcript or the engine on a Mac), old `.xls`/`.doc`/`.ppt` files (save as `.xlsx`/`.docx`/`.csv`), scanned or custom-font PDFs (add screenshots of the pages instead).
- **How it runs:** `window.claude.use('sample')` (the platform's own call, declared in the artifact's capabilities). The first call asks the viewer to allow it. The chat text, or the pictures, go to Anthropic through the viewer's login; they are not stored by Hermit.
- **What it fills:** Results overview, Pattern Map, Flags, Insights and the big picture. Every pattern Claude names must exist in the pattern library, its steps must point at real messages, and the wording shown comes from the library and the real chat, never from Claude. Anything else is dropped.
- **The stage charts (FEM, TEM, DEM) and the forecast:** Claude names, for every message, the signs of escalation (the engine's codes ESC-01 to ESC-10, the stop request, repair), the calming rungs R1 to R5 and the toxic wording (the TX entries), using the engine's own prompt wording. Then the engine's own rules, ported to JavaScript (`hermit-app/stage-model.js`, embedded in `index.html`), decide every stage, mark (T, I, E, B, G, R) and level (D0 to D4) and build the TEM line. `engine/tests/test_stage_js_port.py` runs the real Python engine and this script on the same seeded proposals and compares every stage, mark, event, TEM line and DEM level. The proposals themselves are unvalidated, as in the engine.
- **What it leaves empty (and says so):** High Risk, the quiet track (Q) and the Radar. They need the engine. A chat whose stages could not be read has no forecast.
- **Limits:** the latest 1,600 messages are read, in windows of 200. It is an estimate by a language model, so it can miss or over-call a pattern. The shim that makes `window.claude.use('sample')` work against the engine (`POST /api/ai/read`) is marked `__hermitShim` and is ignored by this reader.
- **With the engine running** (`engine/run.sh`) the page uses the engine as before; the built-in reader stays off.
- **Code:** the `HermitReader` script at the end of `index.html`.

## The "Hermit at work" indicator

While the engine or Claude works, a small animated Hermit shows in the place where the work happens (under the upload box, above the run status, under the Pattern Map status line, or beside the control that started it). It is part of the page, with no box, so it never covers other parts or text. It names the current step and shows progress in percent. The percent is real when the engine reports its stage and counts, or when the built-in reader works through windows, screenshots or text parts. When nothing reports progress (for example while a file is added) it is an estimate that rises slowly and never reaches 100% by itself; it jumps to 100% when the work is done.

## The forecast windows (Results, Predictive analytics)

Each forecast card (Escalation, Conflict, Empathy, Healthy talk) opens a window, and the tabs at its top switch between the four. A window has: what the number means in plain words; why it is what it is (counted from the stretches of the chat); who wrote what (messages that raised the stage, hostile messages, who wrote the first hostile message of an exchange, who answered hostility with hostility within three messages, empathic messages, calming attempts and which the other person accepted, who calmed first); the chat stretch by stretch; the signs to look at, first half against second half (calm stretches, stretches with a hostile incident, hostile and empathic messages per 100 messages, the share of calming attempts the other person accepted, how high each exchange went, conflicts that cooled down or came back, the longest calm run); and how often the forecast was right on this chat against a plain guess. Everything is counted from the result (`fem.events`, the stage of each message, the DEM behaviours) and the messages, with no model call. These are counts of messages, said in proportion to how much each person wrote; they are not a score or a label for a person, and the signs come from a reading that is not validated. The counts are checked against an independent count of the demo result.

## Members and invitations

Adding a member asks for a name, an email, a role and the environments they can open. The people are kept in your Felixa account, behind the sign-in gateway (`owner-dashboard/gateway.py`): the page reads them with `GET /api/gate/members` and saves every add, role change, access change and removal there. The page then writes the invitation (the workplace, the role, a one-time link that works for 72 hours, and how to sign in) and opens the owner's own email app with it ready to send, or copies it. The page cannot send email itself. The person opens the link, chooses a password, adds the setup key to an authenticator app, and then signs in with email, password and the 6-digit passcode. A new link for somebody who has not accepted comes from the envelope on their row; the old link stops working. Everybody who is signed in sees the list. Somebody who typed the organization's access code, and an admin, may add people and change what a Collaborator or Guest can do; only an admin adds or changes an admin, and only an admin adds a person who already has an account, so the page offers the access code Collaborator and Guest only. Admins come from Master's own invitations. Roles and environments are saved and shown, and the pages of the app do not limit anything by them yet. In a copy of Hermit that is not behind the gateway (opened from disk, or run on its own) the page says that members cannot be reached and offers no way to add; nothing is kept in the page. The browser check is `checks/members_check.js`.

## The bottom of the menu and the Hermit / Phantom tabs

The menu ends with four rows, the same four as the Phantom app: Settings, Help, Dark mode, and Login or Logout. Settings opens its own small menu (Environment, About, Licence and the rest). Help opens the first how-to page of the Appendix, Running an analysis. Dark mode keeps its words; the colour of the icon and `aria-pressed` say whether it is on.

The last row follows the session. Behind the sign-in gateway, `GET /api/gate/members` answers for everybody who is signed in (a member with an e-mail address, somebody who typed the access code with none), so the row reads **Logout** for all of them, whether they came in with the access code, a passkey, or an e-mail and a password. One press calls `POST /api/gate/logout` and goes to `/login.html`; only a failed call opens the box ("Could not sign out", with Sign out to try again). When the session has ended the answer is a refusal with a code, and the row reads **Login** and leads to `/login.html#account`. On a plain demo page, where nothing answers, it reads Login and opens the demo dialog, which sends nothing. The row stays hidden until the gateway has answered, so a signed-in person never sees Login flash by; it asks again when the person returns to the page (`visibilitychange`, `pageshow`), and a short loss of the connection leaves Logout in place. Browser checks: `node hermit-app/checks/menu_and_tabs_check.js` (stand-in gateway) and `node hermit-app/checks/login_button_check.js` (the real Master).

The two product tabs above the page show the crab (Hermit) and the frog (Phantom) alone, with no words and no lettering, so nothing is cut off by a round tab or a narrow screen. Their names are the tooltip and the accessible name. The pictures are small crops of `site/assets/hermit-crab.webp` and `site/assets/phantom-frog.webp`, embedded in the page. On a phone the tabs sit under the top bar and scroll away with the page; the note "Same chat, same analysis" wraps instead of being cut.

## The Romantic frame

Step 1 of an environment offers Romantic next to Gaming, Business, Workplace, Research, Learning and Community, and the Frame step lists it with its kinds of relationship (dating, partners, married or engaged, ex-partners, long distance). It adds one sensitivity step. The Rules step then shows a Relationship context form (how long and how they met, where the relationship is now, important history, shared life, agreed boundaries, hopes for these conversations). "Research with AI" reads that text as a source ("Relationship context") and summarises it in the profile rows. Only the parts that are filled in are used.

## Easier to read, icons, and a question before every save or removal

- Choosing a page in the side menu closes the menu on a computer (the menu button brings it back) and on a phone.
- Text is 1 to 3 px bigger everywhere, rows are taller (they were 28 px) and buttons are at least 40 px.
- Buttons are icons with a tooltip and an accessible name: Back, Next, Save, Cancel, Open, Edit, Remove, Add, and the tick and cross that answer a question. About and Install moved into the Settings menu.
- Every Save and every removal asks first: the wizard (Save, Confirm, Cancel after a change), profile rows, rules, pasted sources, draft rows, policies. Only an edited policy and the wizard asked nothing before.
- The Environment profile shows its groups only when there are rows, written by AI or by the person (kind Y, "written by you"). Each row has a pencil and a minus. Without rows it shows one card with two icons: research with AI, or write a row yourself.
- The working Hermit is the logo in its black circle (as before), now deciphering: a scan line sweeps over it and code characters scramble above and below it. It stands still when the system asks for reduced motion. (A legged SVG crab was tried and dropped.)
- In the analysis flow the period (step 2) now limits the messages the in-app reader reads (the whole chat, last 7 days, last 24 hours, or dates), the new folder for a run can be named, and step 5 (Run) is aligned.

## Tension signals (off by default)

The engine's tension layer (PR #35: the new T rule and the action indicators) runs in the page too. The Run step has a switch, "Tension signals", OFF by default and remembered in this browser. When it is OFF nothing changes: no extra call, no extra note, the same T as before. When it is ON the reader makes one more pass (windows like the stage pass) that only proposes tense signals TS-01 to TS-06 with a strength 1 to 3; a fixed rule in `stage-model.js` (`HermitStages.tension`, a port of `felixa_fem/tension.py`, `actions.py` and `warmth.py`) decides where T goes, and word rules read the action indicators (less effort, more distance, a late reply, a tense tag; a limit or a no). Only the T mark moves; the result says so in its notes and in `result.tension`.

`engine/tests/test_tension_js_port.py` checks the port against the real engine: 200 seeded chats (T marks, signals, placements, action indicators, banter rule) and 200 direct runs of the indicators, with node. It needs the engine from main (PR #35). English text only: the word rules use `\\b` and `\\w`, which treat non-ASCII letters differently in JavaScript. One finding: through the engine's own pipeline TA-6 (a limit or a no) never fires, because boundary events have `counts` False and `actions.py` reads only counted ones. The page does the same.

## Hosting on GitHub Pages (installable app)

`.github/workflows/hermit-pages.yml` publishes the app to GitHub Pages whenever the app files on `main` change (or when it is started by hand under Actions > hermit-app-pages > Run workflow). It publishes only what the app needs, assembled by `hermit-app/make_site.sh`: `index.html`, `manifest.webmanifest`, `sw.js` and the three icons. Nothing else from the repository is published (no scripts, demo chat, figures or engine).

One-time setup, as a repository admin: **Settings > Pages > Build and deployment > Source: GitHub Actions**. The address is `https://<organisation>.github.io/<repository>/`. Everything the app refers to is relative, so it works from that sub-path, and the browser can then offer a real install (Chrome, Edge, Android) or the guide's steps (iPhone: Share > Add to Home Screen).

Be aware: a Pages site is public on GitHub Free, Pro and Team, even when the repository is private. Only GitHub Enterprise Cloud can limit a Pages site to people with access to the repository. The page contains the app code, the Pattern Library and the made-up demo chat. It has no engine behind it, so "Analyse a chat" falls back to the built-in demo and nothing a visitor loads leaves their browser.

Check the site locally before it goes up: `bash hermit-app/make_site.sh _site`, then serve `_site` under a sub-path.

## Licence layer and the strict loader (off unless the master turns it on)

The app can ask the Hermit master for a licence (contract: `docs/LICENSE_API.md`). It stays off unless the master answers `GET /api/license/config`. When it is on:

- No token yet: a set-up window that cannot be closed with three ways in: start a free trial, enter a code, or ask for access.
- Before every analysis (the Run step and the Pattern Map) the app asks the master. A cap that is reached stops the analysis with a plain message. An ended trial, an overdue payment or a pause locks the whole window; nothing is deleted, and the app opens again when the master records a payment or an extension.
- Settings, Licence: the organisation, its state, days left, three bars (week, month, year), Check now, and Leave this organisation (it asks first).
- If the master cannot be reached the last answer is trusted for 72 hours.

Strict install: `bash hermit-app/make_site.sh --strict _site` builds a loader site with **no app inside** (set `HERMIT_MASTER_URL=https://your-master` to put the master's address into the loader page). An approved person downloads the app from the master, the loader keeps it on the device, and the service worker opens it from there. The master serves the app file from `HERMIT_APP_FILE` (see `owner-dashboard/`). Without `--strict` the build is the plain app, as before.

Checks: `node hermit-app/checks/license_check.js` (41 steps, loader included).
