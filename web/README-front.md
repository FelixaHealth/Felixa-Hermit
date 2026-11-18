# PTB front end

Plain HTML, CSS and ES modules. No framework, no build step, no CDN, no external requests (strict CSP in `index.html`).
The server serves this folder from `/`, but only the page's own files: `web/tests`, every `.md` file and every dot file answer 404 (`main.PageFiles`), and `web/mock/` is served for `?mock=1`. Open `index.html?mock=1` to run without a backend.

## In short

* **What it is.** The page of PTB (Pre-Toxic Behaviour, by Felixa). It talks to the server only through `/api` (`js/api.js`). With `?mock=1` a fake server in the browser (`js/mock.js`) answers instead.
* **Start it.** With the server: `bash run.sh` in the folder above, then open the address it prints. Without a server: see *Mock mode*.
* **What to trust.** The words that the page and the server must say the same (the ticks, the danger sentence, the leave and delete notes, the Focus hints, the English-only lines) are written once, in `js/wording.js`, and the server says them letter for letter. Tests pin that: `web/tests/wave2_checks.mjs`, and `test_audit2_words.py` and `test_audit4_page.py` in the main `tests/` folder. Other sentences are written where they are used (the picture notes in `js/ocr_core.js`, "forgotten after an hour" in `index.html`, `js/ui.js`, `js/errors.js` and `js/ocr_core.js`, the review words in `js/review_core.js` and `js/review_admin.js`).
* **What it keeps.** No text of the chat or the results. The browser remembers the theme (and a short reviewer name, only if the person keeps their reviews). `sessionStorage` holds ids, never text. A reload deletes the chat and the results on the server (see *Letting go of the chat*).
* **What was tried.** Chrome only (headless, by the tests in `web/tests`; touch is Chrome's emulation). Safari, Firefox, a screen reader, a real printer and a real phone were not tried.
* **What is open.** The last section, *Known limits of the page*.

Words used here:

* **Run**: one analysis of one chat.
* **Flag, pattern, hint**: the three kinds of finding. A flag is a worrying message or a few messages together. A pattern is a repeating way the messages answer each other, drawn as steps. A hint is a weaker note from the AI.
* **Level** (1 to 4): the meter, how much is shown. **Strength** (1 to 5): how strong one finding is.
* **Engine**: what reads the chat (Word rules, Claude, Ollama or the Anthropic API). **Screening** and **In-depth**: the two depths of an AI run (Screening checks each finding once, In-depth reads twice and tries to prove each finding wrong).
* **P1, P2**: the labels that stand for the people of the chat when text goes to an AI. **Hidden** or **masked**: an email, phone number, link or address is replaced by a placeholder where Felixa can see it. It can miss one.
* **Quick results**: what the word rules give a few seconds after an AI run starts. **Final results**: what the AI gives at the end.
* **Set aside**: a message with clear words about threats or self-harm. Felixa does not use it for flags. The hand-off screen (word lists on the server) finds it.
* **Mock**: the fake server in the browser.
* **Wave**: one round of fixes after an audit. The test files `wave2_*`, `wave3_*` and `wave4_*` are named after the round that added them. **Checker**: a person or agent who attacked the app with new inputs after a round, to find what the tests missed.

## Structure

```
index.html          shell: header, stepper, main, "Your setup" aside, live region, CSP meta
css/base.css        tokens (light/dark, 5-step risk ramp), reset, type, buttons, form controls
css/layout.css      header, stepper, shell grid, setup panel, step panel; breakpoints 1180 px (also 73.7 rem, so bigger text moves it), 1100, 860 and 520 px, and 22 rem for the name in the header
css/components.css  choice cards, chips, dropzone, review, progress, results, flags, drawer, dialog
css/focus.css       Focus step, answer cards, grouped flags
css/empathy.css     the Empathy window (a floating panel from 1100 px with the page kept to its left, a sheet below; opened from the Empathy row)
css/chat.css        Ask Felixa: launcher, panel, sheet
css/print.css       the printed report (see *Print*). The dark colours are put back with !important, and the light values are copied from base.css and patterns.css. The line under the title (level and time) is written again by results.js when the meter moves and on `beforeprint` (app.js)
css/nav.css         free navigation: the marks on the steps, the lines in "Your setup", the tabs of the results, "Made with", the row of steps in a Review layer (tokens only, rem, 44 px on touch, none of it prints)
css/fixes.css       small layout fixes, and the net for long names and big text (see *Look at every size*)
js/app.js           boot, router (hash), stepper, setup panel, header actions, theme
js/steps.js         steps 1-8 (upload ... focus, review), run + polling, progress view, setup summaries
js/categories.js    12 categories helpers, local keyword routing of a free question, focus payload and summary
js/chat.js          Ask Felixa: launcher, docked panel (>= 1100 px) or full-height sheet, POST /api/chat, picks the AI engine, cloud tick
js/apply.js         applies the settings Felixa suggests onto the setup (same shapes as POST /api/analyse), and checks the message count
js/patterns.js      results: "What is going on", "Patterns (new, not proven)" cards, pattern map, the warm <-> distant strip, the step-back flow, "Explain this pattern"
js/diagram.js       swimlane SVG renderer (real and generic diagrams), step type chips, who and type legends (the names in the who legend are in `<bdi>`), text list. Just before printing (`beforeprint`) it draws every picture again in one column 560 px wide (`PAPER_W`), and for the screen again after (`afterprint`). While `matchMedia('print')` matches it draws nothing else
js/types.js         the eight step types (word, meaning, picture), the strip rows, the step-back flow. No DOM, so node can test it
js/live.js          Screening and In-depth (names, words, time estimates, the 2,000 message limit), "how long is left", and the difference between the quick results and the final ones. No DOM
js/lens.js          the four levels, min_level, what shows at a level (flags, patterns, hints, pattern map, strength counts, timeline, answers) and the counts per level. `viewAt` also returns `candidates`, so two views can be compared; `answersAt` adds `lens_note` and `lens_hint`. No DOM
js/meter.js         the sensitivity meter (a slider with four stops, moved by keys, mouse, finger or a tap on a label), the card under it, the results header version, the "Not confirmed on a second look" tag
js/keep.js          keeps scroll place, open cards and focus when the page is drawn again (the AI finished), and when the person comes back to Results (one place for each result, `nav_results.js`)
js/kept.js          the earlier results of a chat (`S.kept`, at most five), what a result was made with, its tab name, until when Felixa can answer about it, swapping and forgetting them. No DOM, so node can test it
js/nav_run.js       what shows a run that goes on while other steps are shown (the mark on a step, the first lines of "Your setup"), why a step cannot be reached, and the question "This replaces your results"
js/nav_results.js   the Results step: the progress, the results or a note, the tabs of the earlier results, "Made with", the place on the page for each result
js/empathy_hook.js  the two calls to the Empathy window (`window.PTB_EMPATHY.refresh(result, partial)` and `.close(false)`), and nothing else about it
css/nav.css         the marks, the lines in "Your setup", the tabs of the results, "Made with", the row of steps in the header of a Review layer
css/meter.css       the sensitivity meter (rail, thumb, labels, the card under it, the tiny bar), the same meter in the results header, "Not confirmed on a second look"
css/patterns.css    styles for the above: lane colours --l0..2, step type colours --ty-*, chips, legends, the warm <-> distant strip, the step-back flow
js/results.js       results: summary, distribution, timeline, filters, flag cards, export
js/api.js           the only place that calls fetch; same-origin /api only
js/errors.js        API error code -> plain, kind message
js/state.js         one in-memory state object (nothing persisted)
js/forget.js        lets the server go of the run, the upload AND the text read from pictures (see *Letting go of the chat*). Keeps one upload (`adoptUpload`, `keepOnly`), tries a failed delete again, keeps the ids (no text) in sessionStorage for a page that died. No DOM
js/wording.js       the words that the page and the server must say the same: the ticks of the Engine step (`TICK_CLAUDE`, `TICK_ANTHROPIC`) and of Ask Felixa (`CHAT_TICK_CLAUDE`, `CHAT_TICK_ANTHROPIC`, `chatTick`), `DANGER_NOTE`, `LEAVE_NOTE`, `DELETE_FAILED_TOAST`, `ONE_FILE_NOTE`, the Focus hints, the English-only lines of Ask Felixa, the yellow box on Review & run (`cloudRunNote`, `cloudEngineSub`). Also the five strength names, the line under a message, `splitScreenOnly` (sentences for the screen only) and the helpers that name a button (`whereWords`, `named`, `flagWhere`, `patternWhere`, `hintWhere`). No DOM
js/headings.js     keeps the headings from skipping a level (a note title right under the page title becomes an h2)
js/ui.js            live region, toast, confirm dialog (one question is open once: a second ask with the same title and button gets the answer of the open one), callouts, "How to read this" drawer (it says `DANGER_NOTE`)
js/dom.js           h()/svgEl() builders. Text is always set as text nodes, never as HTML. `printable(text)` puts a server sentence that starts "Move the meter" in a `span.no-print`. `bdi(name)` and `bdiList(names)` put a name from the chat in a `<bdi>`, so a name written right to left cannot turn the arrow round
js/icons.js         inline SVG icons and the 5-bar risk glyph
js/mock.js          dev-only fake backend (loaded only when ?mock=1)
js/mock_empathy.js  dev-only: the `reading` of the Empathy row for the fake backend (switch `&emp=`; text and numbers in `mock/empathy.json`, all made up)
js/empathy.js       the Empathy window: opening, closing, the width, the registry `window.PTB_EMPATHY`, and the word-count content
js/empathy_parts.js shared parts of the window: number helpers, the bar chart, the strip, the direction and the gauges, the examples, the table
js/empathy_read.js the content of the window for a run that the AI read for empathy (the six signs)
js/settings_core.js what the person can set under the tracks and about the privacy of a run, with no DOM (node can test it): the two minimums for a direction, which AI reads the tracks, Incognito on the Review step and the Results page, and the words of all of them
js/settings.js     the boxes of the Track group that draw those (the two number boxes, the list of AIs), and the offer to run again with the next best AI
css/settings.css   the boxes above (tokens only; 44 px controls; text in rem)
tests/settings_checks.mjs  the checks for all of the above, no browser (check.mjs runs them); tests/settings_ui.mjs tries them in Chrome with the fake backend (the boxes at 320 and 1280 px, the request, the Review words, Incognito, an older server)
js/ocr.js           pictures of a chat, inside the Upload step: the list of pictures (order, remove), reading with progress, "Check the text" (names, two-sided bubbles, edit, delete, merge, side), then the normal upload. The text the server holds is let go of through forget.js
js/ocr_core.js      the rules behind it: what a file is, where dropped files go, limits, the edited text, what stops "Looks right, continue", the body of confirm, words for errors and progress, and `THREAT_NOTE` (the line at the top of the check step). No DOM
js/ocr_mock.js      the fake picture reader for ?mock=1 (and made-up chat screenshots drawn on a canvas for `ocrdemo`); reads no file
css/ocr.css         the picture list, the reading page, the bubbles of the check page (tokens only, so light and dark follow the page)
tests/ocr_checks.mjs  the checks for all of the above (check.mjs runs them; `node web/tests/ocr_checks.mjs` runs only these)
js/review_core.js  review and teaching, the parts with no page (no DOM, no fetch): the closed lists, how an item is named, the queue, the engine words, the numbers, the readers of every answer of the server
js/review_kit.js   small page helpers: the four pictures, the page lock for a full-screen layer, the undo message, the short name on the reviews
js/review.js       the "Review this" control on every card, the Review button, the Review queue (one item at a time), the answers given for this run
js/review_admin.js the Review and teaching page: the numbers, why the engine was wrong, where it is weakest, the kept reviews, teaching a local AI
js/teach_check.js   teaching files from the Tracks: the tick on the Review step and the "Check what the AI read" section of the results (a <details> after the tracks note), the answers, the export; css/teach.css; js/teach_mock.js is its fake server
js/review_mock.js  the fake review store for ?mock=1 (answers like the server, in the same shapes; nothing is written anywhere)
css/review.css     the control, the queue, the undo message and the page (tokens only; light and dark; the answers differ by picture, word, colour and bar pattern)
tests/review_checks.mjs  the checks for all of the above (check.mjs runs them); tests/review_ui.mjs tries the page in a real Chrome (optional, see Review and teaching)
mock/*.json         options, a 40-message sample upload, a sample result (7 sample patterns), and `ocr.json` (the made-up draft of 20 messages that the fake picture reader gives)
tests/audit_checks.mjs  the checks for the fixes after the first audit (what is let go of, what sessionStorage holds, a page that died, the words); check.mjs runs them. tests/audit_ui.mjs tries the same in Chrome against the fake backend, tests/audit_live.mjs against a real server
tests/wave2_checks.mjs  the checks for the second round, no browser (check.mjs runs them). They pin: one upload is kept, a delete that did not work is never "deleted", a run stops when the person goes to another site, the shared words letter for letter, the sentences for the screen only, the first Tab. tests/wave2_ui.mjs tries these in Chrome against the fake backend (`PTB_UI_URL`; `PTB_UI_VERBOSE=1` lists every check)
tests/wave3_checks.mjs  the checks for the third round, no browser (check.mjs runs them): the Focus hint, names in `<bdi>`, the logo, picture text that is let go of, the key errors, the words about the hand-off screen, the Ask Felixa tick. tests/wave3_ui.mjs tries these in Chrome against the fake backend
tests/nav_checks.mjs    the checks for free navigation, no browser (check.mjs runs them): the earlier results (park, five at most, swap, read only, forget), the note and the page that goes away, the two calls to the Empathy window, the wiring. tests/nav_ui.mjs tries it in Chrome against the fake backend (every way out of a run, a result that arrives elsewhere, the marks, the tabs, Next, the layers of Review, 320 px)
tests/wave4_checks.mjs  the checks for the fourth round, no browser (check.mjs runs them): meter drag and tap (with a stand-in for the DOM), button names, the words of the tick box, that no way out asks "Stop the AI?" any more, picture text kept for a Back, style sheet sources
tests/wave4_ui.mjs      the fourth round in Chrome: touch and mouse on the meter, big text and page zoom, button names, the tick words, Back from the back/forward cache, the keyboard. `PTB_W4_QUICK=1` runs a smaller matrix, `PTB_W4_OLD=folder` also compares with the web folder from before wave 3
tests/css_wave2_check.mjs  long names and big text in Chrome, and the printed pictures. `PTB_CSS_QUICK=1` runs a smaller matrix, `PTB_PRINT_KEEP=folder` keeps the PDFs
tests/wave3_css_checks.mjs  the third round of style checks in Chrome: pictures on paper (2 to 5 people, 3 to 7 steps, A4 and Letter), no nearly empty page, the warm and distant strip, the Review bars, the browser's font-size setting (`Page.setFontSizes`: Chrome only), no "New" or "Changed" tags on paper. `PTB_W3_QUICK=1` runs a smaller matrix
tests/upload_ui.mjs    the Upload step in Chrome with the fake backend: no size shown or checked (and a named size still used), no filter in the file dialog, a slow reading with its words, bar and Stop (also for a pasted text), a voice file sent to Transcribe, and more than 20 pictures. It serves the web folder itself (`PTB_STATIC_PORT` picks the port)
tests/name_ui.mjs      the name of a pasted chat and of the saved file, in Chrome with the fake backend: the "Name this chat (optional)" box on the paste tab, the name shown in the File tile and "Your setup" (blanks squeezed), "pasted-text" without a name, the name and the text put back after a Stop, and the Save results question (it starts with "<chat name> results", a typed name is cleaned and gets .json, Enter saves, Cancel and Escape save nothing, an empty name gives ptb-results.json), and the black flags demo button (it sits after the other demo chats, 44 px high, loads the chat under the name "Black flags demo", and Save starts from "Black flags demo results")
tests/ocr_ui.mjs       the three buttons of every picture in the list: at least 44 px wide and high on a touch screen, inside their picture, nothing sticking out sideways
tests/print_check.mjs  prints the results page to a PDF with Chrome and checks the paper: no text over text, no empty page in the middle, no button or field, dark ink on white also when the screen is dark, the level written in words, a picture no higher than 815 px (215 mm). Helpers: tests/browser.mjs, chrome_pdf.mjs (adds printToPDF), pdf_text.mjs (text and its place from a Chrome PDF), static_server.mjs
tests/look_check.mjs   how the page looks at 320, 360, 375, 768, 1180 (touch) and 1280 px, light and dark: no sideways scroll, no clipped text, every control at least 44 px on touch, focus, contrast. `PTB_SHOTS=folder` saves pictures
tests/slow_claude.sh  a slow stand-in for the `claude` command, for `audit_live.mjs` with `PTB_LIVE_AI=1`. Made-up answers, no login, no network, never the real model (see *Letting go of the chat*)
../tests/test_audit_css.py and ../tests/test_audit3_css.py  quick style sheet checks, no browser; `../tests/test_audit4_page.py` pins the page words that the server also says. They are in the main `tests/` folder, next to the server tests
tests/check.mjs     static checks (no innerHTML, no inline handlers, no external URLs, CSP, forbidden wording, brand tokens and contrast) and the logic of types.js, live.js, lens.js and the meter (colours, strip, step-back flow, times, the four levels, keys and pointer, words for a screen reader). It also runs ocr_checks, review_checks, audit_checks, wave2_checks, wave3_checks and wave4_checks. Its last line is `ok: front end static checks passed`
tests/language.mjs  lists the longest sentences and fails on jargon, on a sentence over 26 words (only the Ask Felixa tick, which must be the server's sentence, may be longer), on an old name ("How careful", Quick, Thorough) and on level lines that are not two short lines, in all visible text (JS, HTML, mock). Pass a folder to scan server templates too
assets/             felixa-logo.png, felixa-mark.png, favicon.png (cropped from felixa-logo-original.png, which is in the folder too)
```

**The web tests at a glance.** The counts are what each suite printed in the last run (2026-11-03 at night, after the review round; the times are from a busy computer). A suite that needs Chrome ends quietly without it, except the four of 2026-11 (`window_ui`, `window_rows`, `window_estimate`, `upload_ui`), which fail unless `PTB_SKIP_CHROME=1`. All the Chrome suites except `audit_live`, `audit_ui`, `review_ui` and `wave2_ui` serve the web folder themselves (on a free port of 127.0.0.1) and use the fake backend. `PTB_WEB_ROOT` points them, and the Python style tests, at another copy of the web folder.

| Suite (in `web/tests`) | Needs | Checks | Time |
|---|---|---|---|
| `check.mjs` (also runs `ocr_checks`, `review_checks`, `audit_checks`, `wave2_checks`, `wave3_checks`, `wave4_checks`, `window_checks`, `settings_checks`) | node | 1,700 (itself 571; ocr 177, review 251, audit 102, wave2 266, wave3 240, wave4 51, window 42; counted on 2026-11-03) | 5 seconds |
| `language.mjs` | node | prints `ok` or the sentences it refuses (no count) | under 1 second |
| `audit_live.mjs` | Chrome, a server of your own (`PTB_LIVE_URL`) | 70 (2026-11-03, after the nav build); with `PTB_LIVE_AI=1` and `slow_claude.sh` 13 more (not run after the nav build) | 2 and 3 minutes |
| `audit_ui.mjs`, `review_ui.mjs`, `wave2_ui.mjs` | Chrome, `PTB_UI_URL` (the fake backend) | 74, 70 and 79 (2026-11-03, after the nav build) | 3 to 4 minutes each |
| `nav_ui.mjs` (free navigation) | Chrome (it serves the web folder itself) | 144 | 4 minutes |
| `wave3_ui.mjs`, `ocr_ui.mjs` | Chrome | 62 and 25 | 3 minutes and 9 seconds |
| `upload_ui.mjs` | Chrome | 34 | 40 seconds |
| `window_ui.mjs`, `window_rows.mjs`, `window_estimate.mjs`, `window_reading.mjs` | Chrome | 81, 41, 14 and 26 | 1 minute 40, 1 minute, 35 seconds and 2 minutes |
| `tracks_ui.mjs` | Chrome (and Python, `PTB_PYTHON`, for the comparison with `estimate.py`) | 128 | 2 minutes |
| `fold_ui.mjs` | Chrome | 7 | 15 seconds |
| `settings_ui.mjs` | Chrome | 89 | 1 minute 20 |
| `teach_ui.mjs` | Chrome | 63 | 1 minute 30 |
| `home_ui.mjs` (Home and the areas) | Chrome (it serves the web folder itself) | 24 | 15 seconds |
| `wave4_ui.mjs` | Chrome | 411 (416 before the nav build, which replaced two of its PG-09 blocks; with `PTB_W4_OLD` it also compares with the old copy) | about 10 minutes on a busy computer |
| `print_check.mjs` | Chrome | 67 | 44 seconds |
| `look_check.mjs` | Chrome | 976 | 74 seconds |
| `css_wave2_check.mjs` | Chrome | 1,998 | 2 minutes |
| `wave3_css_checks.mjs` | Chrome | 1,047 | 4 minutes |
| `../tests/test_audit_css.py`, `../tests/test_audit3_css.py`, `../tests/test_audit4_page.py` | python | 41, 15 and 6 tests | 3 seconds together |

## The Upload step: no limit, a long reading in front of the person, every kind of file

There is **no limit on the size of a chat file, a pasted text, a voice file or a picture, on the pages, or on the time**. The server names a size only when it was set on purpose (`PTB_MAX_UPLOAD_MB`: `options.limits.max_upload_mb` is a number then, and `null` otherwise); the page reads it in `viewUpload` (`maxMb`, 0 when the server names none). With a number the drop box says "Up to N MB.", a bigger file is refused before it is sent with "That file is too big. Files can be up to N MB. ...", and a 413 from the server is shown with the server's own words; without one the page shows no size, checks no size, and shows the server's 413 (it names the memory of this computer and no figure) or, when the server sent no words, "This file is too big for the memory of this computer. Cut the chat into smaller parts, and try again." (`describeError`, code `too_large`). A server from before that change sent `max_upload_mb: 10`, and is believed.

* **Every file can be chosen.** The file input has no `accept` filter, so the file dialog shows everything (the picture list still takes pictures only). The chips under the drop box list what is read: WhatsApp export (.txt or zip), Slack or Teams lines, "Name: text" lines, CSV, JSON, Email, PDF, Word, Excel, Web page, RTF, Zip, gzip or tar, then (since 2026-11-03, `js/kinds.js`) Messages or WhatsApp database, 7z or rar, LibreOffice, PowerPoint, JSON Lines and Subtitles with names, and pictures of a chat. One line under the chips says that a database holds many chats and that the biggest is read. A dropped FOLDER (the drop handler asks `webkitGetAsEntry().isDirectory` inside the drop event) gets "This is a folder, and Felixa reads files. Compress the folder into one archive ...". What the server cannot read it names (`not_a_text_file`, `no_text_in_file`: "We could not read that file" and the server's sentence, which says what the file is and what to do).
* **A long reading.** A chat file, a pasted text and a voice file are read with an id the page picks (`randomId()`, sent as `read_id`; `api.uploadFile(file, {id, signal})`, `api.uploadText`, `api.transcribe`). The busy box (`busyBox` in `steps.js`) says what is read ("Reading chat.zip"), shows the server's words in place ("Reading page 120 of 3,000.") from `GET /api/reading/{id}` every second (a missing answer is fine), a bar when the server gives numbers, a **Stop** button after 1.5 seconds (a quick reading has none flashing by) and, after 6 seconds, "Still reading. A long file can take a few minutes. You can stop it." The words and the bar are updated in place, so the Stop button keeps its focus.
* **Stop.** `stopRead` sends `DELETE /api/reading/{id}` and aborts the request (`AbortController`); `api.js` turns the abort into the code `cancelled`, and the step says "Stopped. Nothing was added." (toast and live region) with no error box. The count of files being read comes down (`finally { READING.n--; endRead(mine); }`), so the next file is taken. A text that was pasted is put back in the box. Closing or reloading the page stops the reading on the server too: the server notices that the connection is closed (it waits on the end of the connection; asking `is_disconnected()` every half second never saw a closed connection behind the header middleware, which a test on a real server showed), and the page also sends `DELETE /api/reading/{id}` with `keepalive` on `pagehide` (`forget.js`: `adoptRead` when a reading begins, `releaseRead` when it ends; the same for a page that is only put aside).
* **A voice file or a video** dropped on the file tab (`isSound`: the type the browser gives, or the ending of the name: mp3, m4a, wav, ogg, flac, mp4, mov, webm ...) is sent to Transcribe (`planDrop` route `sound`), with the same words, bar and Stop; its text lands in the paste box to be checked. When this computer cannot turn speech into text (`options.transcribe.available` false) the step says "This is a sound file" and the reason. The page judges by the name or type; the server judges by the content (a sound sent to the chat upload gets "This is a sound file. Felixa can turn speech into text on the Transcribe tab.").
* **Mock switches** (`?mock=1&...`): `slowread=1` (a chat file, a pasted text and a voice file take 9 seconds, with `Reading page N of 3,000.` from `GET /api/reading/{id}` and a Stop), `maxmb=10` (a server that names a size), `transcribe=1|0` (a computer that can or cannot turn speech into text), `oldocr=1` (a server that names 20 files, 60 pages and 25 MB for pictures).
* Checked by `tests/ocr_checks.mjs` and `tests/wave2_checks.mjs` (no browser: the page tells the server to stop a reading when it goes away) and `tests/upload_ui.mjs` (Chrome).

## A name for a pasted chat, and for the file that is saved (2026-11-10)

* **The paste tab has a "Name this chat (optional)" box** (`pasteBox` in `steps.js`: a text input, `maxlength` 80, the hint "Pasted text", `data-paste-name`). `api.uploadText(text, read, name)` sends it as the form field `name` only when it is not empty. The server shows it as the `filename` of the upload (the File tile, "Your setup", the announcements) instead of "pasted-text.txt"; it is only shown: the reading never looks at it (a name that ends in .csv does not change how the text is read), and it is not kept anywhere else. After a Stop the name is put back in its box with the text (`prefillName`). Without a name the chat is called "pasted-text.txt", as before (the fake backend says "pasted-text"). The hint above the box says that a date and time in front of the name is fine ("2026-11-06 18:00 | Name: message").
* **Save results (JSON) asks for a file name** (`exportCurrent` in `results.js`, with `askText` in `ui.js`: a small dialog like `confirmDialog` with one text box; Enter saves, Cancel and Escape close it and save nothing; the box is in focus with its text selected). The name starts with the name of the chat ("Team chat results"; a file name loses its .txt, .csv, .json ... ending; a pasted chat with no name gives "pasted-text results"; with no chat at all "ptb-results"). `saveFileName` takes out the signs a file name cannot hold (`\ / : * ? " < > |` and control characters), squeezes blanks, cuts at 100 characters and adds `.json`; an empty name gives `ptb-results.json`. The toast says "Results saved as <name>.json". The file goes to the downloads of this computer (the browser's own rule); nothing is kept by the page.
* **One-click made-up chats on the Upload step** (`viewUpload` in `steps.js`, each in a `.demo-row` with a hint): "Try the sample chat", "Try the demo chat of 20 people" (`data-demo="sentinel"`), "Try the toxic gaming chat" (`data-demo="gaming"`) and, since 2026-11-10, "Try the black flags demo" (`data-demo="black_flags"`, the `flag` icon; it calls `api.demo('black_flags')`, and the server shows the chat under the name "Black flags demo", so the saved file starts with "Black flags demo results"). The fake backend (`mock.js`) names the upload the same way and returns its canned chat.
* **The first card of the Escalation tab** (`layer2` in `escalation.js`) says "Messages 50 in 3 exchanges": the number of messages first. It used to say "Exchanges read 3 of 50 messages", which read as if only 3 messages had been read (the 3 is the number of exchanges; the Core makes one exchange of the messages that follow each other within four hours).
* Checked by `tests/name_ui.mjs` (Chrome; it also checks the black flags button, its name and the Save box), `web/tests/escalation_ui.mjs` (the words of the first card) and `tests/test_chat_name.py`, `tests/test_dated_lines.py`, `tests/test_black_flags_demo.py` (the server). `tests/window_ui.mjs` presses Save in the dialog before it reads the saved file.

## Flow

The steps: Upload (one page: the chat, then the Time frame and Volume cards; `#timeframe` and `#volume` open it at that card), Context, Focus, Sensitivity (the meter, "How early should Felixa speak up?"), Engine (last of the choices, so its time and price follow all of them), Review & run, Results. Every step can be opened at any time.

* **Defaults.** All settings have defaults, so after an upload every step (Results too) is reachable from the stepper or from "Your setup" at any time, also while the AI reads (see *Free navigation*). The URL hash follows the step (`#engine`), so the browser Back button works.
* **Engine.** The default is Claude (testing only) when the server reports it available, else Word rules (no AI). The Anthropic API engine is hidden unless the server says a key exists (`ANTHROPIC_API_KEY` in `.env`). The small link is gone, so there is no way to type a key in the page (the form is still in the code, and nothing leads to it).
* **First Tab.** "Skip to content" only moves the focus to the main part (it does not put `#main` in the address, which the page would read as a step). The page title takes the focus on every step except the first draw, so the first Tab reaches the skip link.
* **What the browser keeps.** The theme choice (`localStorage`, in try/catch). The short name on the reviews is kept only once the person keeps their reviews (the tick, or reviews already kept): before that it lives in the page, and a name an older version left behind is taken out. While the page holds a chat or results, `sessionStorage` holds the ids of the run, the upload and the picture text, and the name of the page: no text (see *Letting go of the chat*).
* **The logo.** A plain click on the logo goes to the Upload step inside the page and deletes nothing. It stops nothing and asks nothing (a run that is going on goes on). A click with Ctrl, Cmd, Shift or Alt held, or with the middle button, is left to the browser.
* **Focus step.** The hint under the question a person types (`FOCUS_HINT_RULES`, `FOCUS_HINT_AI`) says:
  * with Word rules: "Felixa matches your words to the closest categories on this computer."
  * with an AI engine: "Felixa matches your words to the closest categories. Words you type here may go to the AI engine you picked. A question with words like I, me or my often stays on this computer."

  It says "may" and "often" because that is what was measured, again on the final code. Of 50 made-up questions with I, me, my or we, 37 stayed on this computer (74 in 100) and 13 went, because they also held a word of the app (chat, message, question, pattern, score, example, speak up). All 20 questions without those words went to the engine. A question with words about danger is never sent.

  Before an AI sees a typed question, the names of the chat's people become P1, P2. Names of 3 letters or more are found in any case, with or without accents. Names of 1 or 2 letters are found only as written. A nickname or another spelling is not found.
* **Names for screen readers.** A button that would say the same words as others says what it belongs to, and the words you see come first: `More questions (N) about <category>`, `See the N flags for <category>`, `Show picture, picture N`, `Explain this pattern: <name>, <where>` (where: "messages 15 to 17, Aisha to Tomas"), `Review <item>`, `Theme: switch to dark mode`, and the lists that open under a card. On three made-up results (153 controls each) no two controls share a name. The names that are not done are in *Known limits of the page*.

## Free navigation

(2026-11-03; the owner: "allow me to see results and go between Results windows whenever I want. do not block navigation.") The server is not changed: a run is a background thread, and `GET /api/jobs/{id}` gives its progress and result whatever the page shows.

* **A run goes on.** `go()` asks nothing and stops nothing. The poll in `steps.js` has its own timer and only ends when the run ends or a newer run starts. Stop stays an explicit button; going to another website (`pagehide`) still stops the run. One run at a time: `startRun` does nothing while `liveRun()` (`kept.js`), and the Review step draws `viewRunning` (no Run button) while `S.running`. `viewRunning` is updated in place on each poll (its buttons keep the keyboard focus).
* **Every step is reachable at any time** (`reachable()` in `app.js` is always true since 2026-11-04; `needsChat()` draws "Add a chat first." for Review when there is no upload). Results too: `viewResultsStep` (`nav_results.js`) draws the progress (no result yet), the results, or "No results yet." with a button to Review. The `aria-disabled` / `title` path for a step that cannot be reached is no longer used by the stepper.
* **Arrival never navigates.** `showQuick`, `finishRun`, `failRun`, `stopAi` and `swap` call `repaint()` (`app.js`), which draws the main part only while `watching()` (the Review step, or Results with the newest result). Elsewhere `arrived()` sets `S.unseen`, updates the steps, "Your setup" and the tabs, and gives a short notice. The note of what changed is worked out on every step. A run that fails after the server has the quick results adopts them (`result_partial` is kept after an error).
* **Marks.** `nav_run.js`: `stepMark(id)` puts a spinner or the percent (Review & run), "!" (a failed run) or a dot (Results, new results) inside the number circle, with an `aria-label`; `setupLines` is the first lines of "Your setup" (the run, new results, "Your choices changed since this result."). `updateProgress()` calls `paintRun`, which changes the words where they stand and draws again only when the shape changes.
* **Earlier results** (`kept.js`): `S.kept` (newest first, five at most, the same chat), parked at `startRun`; `S.madeWith` (the choices at Run: engine, depth, context, focus, time frame, volume, and a text of the choices without the meter level) and `S.finishedAt` belong to the newest result. `promote(id)` swaps an earlier result with the newest one when no run is going on (each result keeps its run number `n`, and `nav_results.js` draws the tabs sorted by it, newest run first, so a tab does not change its place when it is picked; the label is "Run N: engine, depth, time"); while one is, `S.view` is the id of the one that is looked at and `results.js`, `patterns.js` and `chat.js` use `shownKept()` / `shownTarget()` (no review controls, no Ask buttons, never "still reading"; Ask Felixa asks about that result's job). A tab that the server answers 404 for is removed (`forgetKept`); an earlier result is also dropped 60 minutes after it finished (`sweep`). The page forgets them with the chat (`clearRun`, `letGoOfAll`) and when it goes away (`leavePlan`, the `jobs` list in the note).
* **Place.** `go()` saves the scroll place and the open cards of the Results page (`keep.js capture`) and puts them back (`restore`); there is one place for each result (a `WeakMap`), also when switching tabs.
* **Next.** `HARD_GATE` in `app.js` (Upload, Review): only there is Next switched off. Every other step has Next on and the reason as a plain note (`.foot-note`). `timeframeProblem()` is the date rule, shared by the Time frame step and Run; the Review step lists each problem (`[data-run-problems]`) with an Edit link.
* **Replacing results asks** (`confirmReplace`, `nav_run.js`): the title "This replaces your results", only when `hasResults()`.
* **The layers of Review.** `review_kit.js lockPage(on, close)` keeps one history entry for the layer (`layerPopstate()` is asked by `app.js` on every popstate, so Back closes the layer and moves nothing else; the layers are a stack, and `holdBack(close)` gives the same to a sheet or a drawer: the Ask Felixa sheet below 1100 px (`chat.js applyMode`), the Help drawer (`ui.js openHelp`) and the Empathy sheet (`empathy.js present`) hold an entry while they are open and give it back when they close by themselves or the width changes), and `layerNav(close)` is the row in the header ("Back to results" and one button for each step, reading `setLayerSteps` from `app.js`). `dialogOpen()` counts only `dialog:modal`. Opening a layer calls `empathyClose()`.
* **Empathy hooks** (`empathy_hook.js`): `window.PTB_EMPATHY.refresh(result, partial)` from `swap`, `stopAi` and the Empathy row of Results, and `.close(false)` from `clearRun`, `letGoOfAll`, the layers and a change of the result that is shown. Until `empathy.js` registers that object the same two functions are looked up in the module.
* **The fake server** (`mock.js`) keeps one job for each run (own id, own result); a chat question is answered from the job asked; `&dur=N` holds the first run, `&dur2=N` the later ones, `&partial=0` has no quick results, `&failpartial=1` (with `&fail=job`) keeps the quick results after an error.

## Letting go of the chat

The server keeps up to three things in memory:

* the **upload** (the chat text, `S.upload.upload_id`),
* the **job** (a run that goes on, or the results of one that has finished),
* the **picture text** (the draft the reader made from pictures: text and boxes, no picture; `ocr_id`). The server keeps it after the person confirms it too, until the page asks it to let go.

Each is kept for up to an hour (a finished result: an hour after it finished). A timer drops what has expired once a minute, so the longest life is an hour and up to a minute. A run that is still going is not dropped for its age before 6 hours, and its upload is kept while it reads.

The page knows the ids. `S.jobId` is set when a run starts and kept after it ends; `S.job` is only the run that is going on and is `null` once it has ended, so the id of finished results is always read from `S.jobId`. `js/forget.js` lets go of them with `DELETE /api/jobs/<id>` (a run that goes on is stopped, a finished one is deleted), `DELETE /api/uploads/<id>` and `DELETE /api/ocr/<id>`:

| what the person does | what the page lets go of |
|---|---|
| Delete my upload, Start over | the run, the earlier results and the upload (`letGoOfAll`), and any picture text the server has not yet let go of; Start over also forgets the setup. The dialogs promise "The chat and any results are deleted right away" / "the upload and any results are forgotten", and say "Reviews you chose to keep stay on this computer." when some are kept |
| Use a different chat, an upload that replaces another | the run, the earlier results, the upload, any picture text not yet let go of, and the talk with Ask Felixa about them (`letGoOfChat`); the setup stays. It asks "This replaces your results" first when there is a run, a result or an earlier result to lose |
| the picture steps: Back from the check step, Start over, a reset, the page really closing | the picture text (`DELETE /api/ocr/<id>`, with `keepalive` when the page closes). It goes through the same owed list and the same retries as an upload (see the next rows) |
| Run again | nothing: the result before is parked as an earlier result (`kept.js`, `S.kept`, at most five of the same chat; the oldest one is deleted on the server when a sixth comes). Try again: the run that failed |
| Cancel and go back, Stop (in "Your setup"), Stop and keep these results, a run that fails with quick results on screen | the run (quick results stay on the page, so the page forgets the id too). Leaving the progress page by a step, a row, Back, an address or the logo does not stop the run |
| the page really goes away (`pagehide` with `persisted` false: a reload, the tab closes) | the run, the earlier results and the upload, with `keepalive` (the note in `sessionStorage` has an optional `jobs` list for the earlier results). A page that only goes into the back/forward cache (`persisted` true) keeps the results and the upload (see the last row); Back and Next between the steps never unload the page |
| a second file while one is being read | one chat is read at a time: a new file, pasted text, the sample chat or pictures wait until the first answer is in. The page says "Still reading the first file. Add the next one when it is done." (`ONE_FILE_NOTE`). After each answer every other upload the page was given is deleted (`adoptUpload`, `keepOnly` in `forget.js`), so one upload is held on the server, not two |
| a delete that does not work (the server says no, or does not answer within 10 seconds) | the toast says "PTB could not delete it. It forgets the chat within about an hour." (`DELETE_FAILED_TOAST`), never "deleted". The page tries again about 3, 10 and 30 seconds later (also with `keepalive` when the page goes away, and the next page of the tab tries too). "Delete my upload" and "Use a different chat" say "deleted" only when the server let go |
| the page goes to another site (`pagehide` with `persisted` true) | a run that is going on is stopped (`DELETE` with `keepalive`) and the page forgets the run. The finished results, the upload and the checked picture text wait for a Back. On `pageshow` the page says "The run was stopped when you left the page. Run it again if you want it." (`LEAVE_NOTE`), on the quick results or on the Review step |

More about three rows:

* **A second file.** While a file is being read, the file dialog does not open and the drop box says `aria-disabled`. An upload that the picture reader made is always taken.
* **A delete that did not work.** The ids stay in `sessionStorage` (`{page, job, upload}`, and `ocr` for picture text).
* **Another site.** The checked picture text waits for the Back, so "Looks right, continue" still works then (the server still answers 200 for the text while the person is away and after the Back). A reload, a closed tab or a new address still deletes it (200, then 404). `audit_live.mjs` with the slow stand-in checks that at most 3 more AI calls are made in the 6 seconds after leaving.

An Ask Felixa answer that was on its way when the chat was let go of is not shown (`epochNow`). A finished or a running job that was being started when the person left is deleted as soon as its id arrives. Measured on a real server whose first delete of picture text failed: 2 calls, and the text was gone after about 3 seconds.

**A page that died without `pagehide`** (a crash, a phone that threw the tab away):

* While the page holds a chat or results, `sessionStorage['ptb-held']` has `{page, job, upload}` (and `ocr` when the picture reader holds text): the ids and the name of the page, never any text.
* The next page of the tab reads it at the start (`cleanStale`) and lets go of the ids, quietly, after it has asked whether the page that wrote them is still alive.
* That page holds a Web Lock named `ptb-page-<name>` while it lives. A copy of the tab has the same sessionStorage and must not delete the live page's run. Without the Web Locks API nothing is deleted.
* `pagehide` leaves the note in place on purpose, so the next page repeats the calls if one was lost. Not used in `?mock=1`.

**What the person sees after a reload.** Nothing is kept: the page that starts has no chat and no results.

* If the address asked for a step that cannot be shown (`#results`, `#engine`), `go()` shows the Upload step and takes the address out of the bar (`#upload`).
* When a page of this tab held a chat, the Upload step says once, "Your chat and results are not kept after a reload. Please add the chat again." (`S.lost`).
* When the upload is gone behind the page (it timed out, it was deleted, PTB was started again), Run says "Your upload is gone" with one button, "Add the chat again", which clears the dead upload from the page.
* A run that is gone (`job_not_found`) still offers Try again and Back to review. Back to review ends the run first, so it shows the Review step.

`tests/audit_live.mjs` tries all of this in a real Chrome against a real server. `tests/audit_ui.mjs` and `tests/wave2_ui.mjs` try it against the fake backend (`&faildelete=` and `&failcount=` make the fake server's delete fail, see *Mock mode*). To run them, start a server of your own (never the owner's port 8795). The server serves the web folder, so no other server is needed. Both tests end quietly when there is no Chrome or no page.

```
# terminal 1: a server of your own (it keeps running)
PTB_DATA_DIR=/tmp/ptb-test PTB_PORT=8821 bash run.sh
# terminal 2: the tests
PTB_LIVE_URL=http://127.0.0.1:8821/ node web/tests/audit_live.mjs
PTB_UI_URL=http://127.0.0.1:8821/index.html node web/tests/audit_ui.mjs
```

`PTB_LIVE_AI=1` also runs the reload in the middle of an AI run. For that, start the server with `PTB_CLAUDE_BIN` set to `web/tests/slow_claude.sh` and with `PTB_LIVE_CALLS` set to a file:

```
# terminal 1
PTB_DATA_DIR=/tmp/ptb-test PTB_PORT=8821 PTB_CLAUDE_BIN="$PWD/web/tests/slow_claude.sh" PTB_LIVE_CALLS=/tmp/ptb-calls.txt bash run.sh
# terminal 2
PTB_LIVE_URL=http://127.0.0.1:8821/ PTB_LIVE_AI=1 PTB_LIVE_CALLS=/tmp/ptb-calls.txt node web/tests/audit_live.mjs
```

The stand-in is a slow `claude` command that is in the repo: bash and python3 are enough, no login, no network. It waits about 2 seconds (`PTB_SLOW_SECONDS` changes that), writes one line to the `PTB_LIVE_CALLS` file for each call (a time, the kind of call and the length of the prompt, never any text of it) and answers with a short made-up result. It is not the real model and says nothing about it.

## Mock mode

`?mock=1` replaces `fetch` in `api.js` with `mock.js`, which serves `mock/*.json` after a short delay and simulates a
4 second job with five stages. An AI run (Claude, Ollama, Anthropic) behaves like the real server: about a second after it starts,
`GET /api/jobs/{id}` is `state: "running"` with `result_partial` (the full result built from word rules, `stage: "rules"`) and
`estimate_seconds`; when the time is up it is `state: "done"` with `result` (`stage: "final"`: hints, patterns found by the AI, one more flag,
one flag changed). Word rules (no AI) has no quick stage. With `fail=job` the job ends in an error after the quick results were shown. Extra switches (combine with `&`):

| switch | effect |
|---|---|
| `fail=upload` | upload returns 422 `unreadable` |
| `fail=job` | job ends in error `ollama_unavailable` |
| `fail=network` | every call fails like a dead server |
| `empty=1` | result has no flags |
| `nohints=1` | result has no hints |
| `nopatterns=1` | result has no patterns, no pattern map and no "What is going on" |
| `handoff=1` | result has 2 hand-off messages (set aside) and 3 not assessable |
| `ollama=0` | Ollama reported as not running |
| `noqwen=1` | the model `qwen2.5:7b` is missing from the Ollama list (to see what the page does without the usual model) |
| `claude=0` | the claude command reported as not found |
| `chat=open` / `chat=demo` | open the chat at load / with a sample conversation that has a "Use these settings" button |
| `fail=chat` | the chat call fails |
| `ocr=0`, `ocrdemo=check`, `ocrfail=notext` ... | the picture reader: not available, start with made-up pictures, what goes wrong. All switches are in "Pictures of a chat" below |
| `slow=1` | 12 second job |
| `dur=SECONDS` | length of an AI job (for example `dur=240` to watch the banner for a while) |
| `partial=0` | no quick results: the job gives only the final result, like an older server |
| `msgs=350` | pretend the chat has 350 messages (for the time estimates in Engine, Review and Volume). `msgs=3500` shows the notice for a chat longer than the 2,000 messages the AI reads |
| `lens=0` | the result has no `min_level` and is filtered by the chosen level, like an older server: the meter cannot move and the page says which level the run used |
| `flat=1` | every item in `flags`, `patterns`, `hints` (no `candidates`) and `level_counts` as `{"1": n, ...}` |
| `faildelete=500` or `faildelete=net` | the `DELETE` of a run or an upload fails: the fake server answers 500, or is not reached (see *Letting go of the chat*) |
| `failcount=N` | how many of those deletes fail (all of them without it) |
| `apikey=1` | an Anthropic key exists, so the Anthropic API card shows (it is hidden without a key) |

The fake backend deletes a job on `DELETE /api/jobs/{id}`, answers 404 for an upload or a run that is gone (also in the chat), and refuses to run a deleted upload, like the server.

Mock mode shows a "Mock mode" badge in the header. It is not reachable without the query string.

Run: `cd web && python3 -m http.server 8796` then open `http://localhost:8796/index.html?mock=1`.

## Contract notes

* `upload.histogram` (optional array of counts per equal time slice between `first_at` and `last_at`) draws the "messages per
  period" bars in step 2. Without it the bar shows only the span, and the in-scope estimate assumes an even spread.
* `options.sensitivities`: `[{key: careful|balanced|sensitive|very_sensitive, level: 1..4, label, title: "Level 2 Balanced", shows, use_when}]`. `shows` and `use_when` are two short lines (8 and 16 words at most); the page fills in anything the server leaves out (`js/lens.js`). `show_from` is not used any more.
* **Levels.** A run is always made at the widest level (4). Every flag, pattern and hint in a result carries `min_level` (1 to 4: the lowest level at which it shows). The rules are in `server/ptb_app/levels.py`:
  * flags: the engine confidence 0.80, 0.70, 0.60 or 0.50 gives Level 1, 2, 3 or 4;
  * patterns: clear is 1, likely 2, possible 3 (strength 3 or more) or 4. A pattern that only the AI named is never before 3, unless the word rules or a second look agree;
  * hints: strength 3 or 2 is Level 3 (Level 2 when a second look confirmed a strength 3), strength 1 is Level 4.
* **What the server sends for a level.** The level in the request only sets where the meter starts. The real server keeps in `flags`, `patterns`, `hints` and `pattern_map` only what that level shows. It sends every item in `candidates: {flags, patterns, hints, pattern_map, big_picture: {"1": ..., "4": ...}}` (one "What is going on" for each level).
* **What the page reads.** `candidates` when it is there (`lens.widest`, applied when a result arrives, so the meter goes up as well as down). When it is not (a server that puts every item in the lists, which is what `?mock=1&flat=1` does), the lists as they are.
* **Counts.** `level_counts` is a list of rows `{level, key, label, title, flags, patterns, hints, total, other, all}` (`total` is what is listed by default, `other` what is listed apart, `all` is both) or `{"1": n, ...}`. The page counts the items itself, and the tests check that its numbers equal the server's.
* **Other fields.** `summary.sensitivity` is `{key, level, label, title, shows, use_when}`. `options.sensitivity_step` `{title, lead, default}` has the heading and the one short line; the page uses them when they are there.
* **An older server.** A result without `min_level` is shown as it is, and the meter becomes one line ("This run used Level 2 Balanced. To see more or less, run it again with another level.").
* A check (Screening checks each item once against its context, In-depth reads twice and tries to prove each item wrong) puts `confirmed` (true, false or null), `check: {by, verdict: holds|weaker|not_confirmed|unchecked, reason, note, label, messages}` and a later `min_level` on the item. The page shows `check.label` ("Not confirmed on a second look", "Not confirmed in its context", "A plain explanation fits too") as a small tag and `check.note` as one plain line; with no label, `confirmed: false` gives "Not confirmed on a second look". Items that failed the check and were removed are simply not in the result.
* The notes that name the chosen level ("Level 2 Balanced. Felixa shows ...", "9 more items show at a higher level.") are not shown when the meter can move: they would be wrong after it moved, and the meter says it live.
* In "What you asked", an answer that rests on flags that are hidden at the chosen level carries `lens_note` (a fact, for example "2 flags show at a higher level.") and `lens_hint` (an instruction for the screen, "Move the meter up to see more."). The page prints the note and hides the hint on paper (`js/lens.js`, `js/results.js`).
* **The danger sentence.** The one sentence the page says about messages with words about threats or self-harm is `DANGER_NOTE` in `js/wording.js`: "Felixa sets aside messages that use clear words about threats or self-harm. It works best in English, Polish and Spanish, and it can miss some." (`pipeline.DANGER_NOTE` has the same words.) It stands:
  * in the "How to read this" drawer, with "It counts the ones it sets aside. If someone may be in danger, call your local emergency number.";
  * in "Before you run";
  * under the first messages of the Upload step, when one of them shows `[message withheld]`;
  * as the last line under "Please keep in mind" (the server's `principles`);
  * at the top of the picture check step, as `THREAT_NOTE`: "This is the text read from your picture. Words about threats or self-harm are set aside later and not analysed. It works best in English, Polish and Spanish, and it can miss some." That step shows the person's own text in full, so that every word can be checked, and the note says what happens to it later. It is shown every time, also when nothing was set aside.
* **After the screen set messages aside.** The results page says "Need a person" with "set aside by Felixa", and a notice "Some messages need a person to look": "N messages need a real person to look. Felixa set them aside and did not use them for flags." (for one message: "needs", "it"). That is true of the messages the screen set aside, and `DANGER_NOTE` says the screen can miss some. The server's own hand-off note (`pipeline.HANDOFF_NOTE`) is not shown by the page; it is only in the saved JSON.
* Contexts: `general` (the start), `workplace`, `customer_service`, `online_community`, `private` and `public_institutions`. The old key `government` is accepted as an alias for `public_institutions` in a chat suggestion (`apply.js`) and is never shown. The Context step says "Patterns that fit this kind of chat are listed first. Other patterns are still found, but listed apart." (for General: "Every pattern counts the same."). The areas a person can pick are described as notes: "Areas are notes in your results. They do not change what Felixa finds."
* "Cancel and go back" on the progress screen stops the run: it calls `DELETE /api/jobs/{id}` (see *Letting go of the chat*).
* Error bodies are read as `{code,message}`, `{error:{...}}` or FastAPI `{detail:{...}|"..."}`.
  * A refused file shows the server's own sentence (all 29 sentences of `file_messages.py` are shown unchanged: `wave3_checks.mjs` reads the file and tries every one it finds), and the page never adds "paste the text instead".
  * The two key errors say where the key is: "Anthropic did not accept the key in ANTHROPIC_API_KEY (or .env). Fix it and start PTB again, or pick Word rules." and "PTB found no key in ANTHROPIC_API_KEY (or .env). Add one and start PTB again, or pick Word rules (no AI) or Ollama."
* `options.engines[].modes` (optional): `[{key: "screening"|"in_depth", label, use_when, description?, estimate_per_100_messages_seconds, reads_up_to: 2000, max_messages: 2106}]` (and `by_model`, `examples`). The Engine step shows them as two cards
  (only for engines that list modes), with "about N minutes for your chat" worked out as seconds per 100 messages x messages to read / 100 (the count of messages is never more than `max_messages`). The choice goes to
  `POST /api/analyse` as `engine.mode`, and only when the engine lists modes (the body is strict). The old names `quick` and `thorough` mean Screening and In-depth.
* `GET /api/jobs/{id}` while running: `{state: "running", progress: {stage, done, total}, estimate_seconds?, result_partial?}`. `result_partial` has the
  same shape as `result` and `stage: "rules"`. Final: `{state: "done", result}` with `stage: "final"`. A result without `stage` counts as final.
* Optional extras the page uses when they are there: `progress.percent` (0 to 100, the meter), `progress.eta_seconds` (seconds left, used before any estimate) and, on a mode:
  * `reads_up_to` (2,000): the most messages the AI reads in one run. A longer chat is not read further, and the Volume step, the Engine step and Review say so and suggest the latest 2,000. An older server sent only `max_messages`; then the page takes that number as the cap (`modeReads` in `js/live.js`);
  * `max_messages` (2,106 on the real server): the number of messages in the time frame from which a longer chat takes no longer. It is 2,000 divided by 0.95, the share of messages assumed to have something to read (greetings, thanks and very short replies are skipped). The page uses it only for the time estimate (`modeSeconds`), not for the 2,000 notice;
  * `description` (what it does), `by_model` (seconds per 100 messages for each model: a slower model takes longer) and `examples` (the estimate for a chat of 100, 350, 1,000 and 2,000 messages).
* `POST /api/estimate` (same body as the run without the context: `upload_id, timeframe, volume, engine`): `{messages_in_scope, engine, modes, ai_limit: {max_messages, substantive, over, text, suggest}}`. Here `ai_limit.max_messages` is the cap itself (2,000) and `over` is how many messages with something to read the AI would not get. A chat with more messages than the AI reads in one run is asked once per choice of messages. When `over` is more than 0 the page shows `text` and a button for `suggest.volume` (the latest 2,000). Without the route the page uses the plain count.
* Every pattern step may carry `type`: `pull | push | ask | limit | guilt | promise | deflect | other` (a missing or unknown type shows no chip).
* A pattern's `id` may change between the quick and the final results. Open cards are matched by kind and overlapping messages (`span`, else the steps).
* Chat: "Explain this pattern" sends the normal chat body, with the question `Explain the "<pattern name>" pattern in messages A to B.` (no new field).
  The server finds the pattern by its name. `job_id` is sent while the quick results are on screen, so the server can use `result_partial`.

## Brand and look

Colours come from the Felixa logo: yellow `#F8EB30`, amber `#F5A623`, coral `#F04E37` (tokens `--brand-1..3`, gradient `--brand-grad`), with a dark warm ink on a soft warm paper. The gradient is used for primary buttons, the active step, progress, the header line, chips and the chat launcher. Text on the gradient is the dark ink (4.6:1 or better, even at the coral end). Text that is coloured by the brand uses `--accent-text` (burnt orange in light mode, amber in dark mode). The logo mark sits on a dark tile so it reads in light and dark mode.

**Touch and small screens.** The touch rules sit in `@media (pointer: coarse), (max-width: 640px)` (in base, layout, components, chat, patterns, ocr and review; `meter.css` has `pointer: coarse` alone). Every control is at least 44 px there (the "Along the chat" bars are 24 by 44 and wrap into rows; the picture pages in `css/ocr.css` too), and a tablet in landscape gets the bigger buttons as well. `tests/look_check.mjs` checks the 44 px on touch.

**Grids on a phone.** A grid minimum of 216 px or more must be written `minmax(min(Npx, 100%), 1fr)`, or a phone at 320 px gets a column wider than the screen (the Review button bug). `tests/test_audit_css.py` checks every sheet.

**The cloud tick** (Engine step) shows the `consent_text` the server sends with the engine. `TICK_CLAUDE` and `TICK_ANTHROPIC` in `js/wording.js` (used through `CLOUD_TICK` in `steps.js`) and `mock/options.json` carry the same words, letter for letter, for the mock and for an older server. For the Claude command they are: "My chat text and any question I type go to Anthropic through my Claude login. People are shown as P1 and P2, but a name written inside a message goes as written, unless Incognito is on. Common emails, phone numbers, links and addresses are hidden, not every kind. Testing only." The Anthropic API one has no "through my Claude login".

`tests/wave2_checks.mjs` pins the words letter for letter and `tests/check.mjs` checks that both ticks say the facts.

On the Review & run step the yellow box says "You ticked the box for this run." only when the box is ticked. Without the tick its title is "Nothing is sent until you tick the box. Testing only" and it says what to do; the line under the engine in "Your setup" says the same (`cloudRunNote`, `cloudEngineSub` in `js/wording.js`; `wave4_ui.mjs` tries the box ticked and not ticked).

The five risk levels are deliberately cool (green, blue, violet, magenta, deep rose) so risk is never mixed up with the brand; each also keeps its name, bar glyph and pattern. `tests/check.mjs` checks contrast and that no risk hue is near the brand hues.

## Volume step

"Latest messages" and "Even sample" take any whole number from 1 to the number of messages in the file (never more than 20,000). The step has:

* a number box with minus and plus,
* quick picks 10, 20, 50, 100, 200, 500 and All,
* a friendly message when the number is not allowed,
* a live line "Felixa will read N of M messages", which is also shown in Review.

The hint says a small number is much faster while testing.

## Ask Felixa (chat)

Two jobs only: help choose how to run the analysis, and explain the results. The panel has a short header, a status line (only when needed), the message list, at most three ideas that change with the stage (a fourth one, "How do I review?", in the results stage), and one input.

* **Which AI answers.** The engine picked in the Engine step, else Claude (testing only), else Ollama (qwen2.5:7b preferred), else simple templates (one line says so).
* **The tick.** A cloud engine asks once, inside the chat, with a tick that is remembered for the session. The words are the server's (`chat_consent_text` of the engine in `/api/options`); `CHAT_TICK_CLAUDE` and `CHAT_TICK_ANTHROPIC` in `js/wording.js` (through `chatTick`) have the same words for the mock and for an older server. For the Claude command: "My questions in this chat, and a summary of my file and results, are sent to Anthropic through my Claude login, with the people shown as P1 and P2 (a nickname or another spelling goes as I type it). Short quotes are sent only if I ask for them. Testing only." The Anthropic API one has no "through my Claude login".
* **Short quotes.** The model gets short quotes of flagged messages only when the person asks to see messages. "Messages" and "excerpts" always count. "Quotes", "evidence", "examples", "words", "lines", "text" and "parts" count only when they are definite or the chat is named ("the exact quote", "lines from the chat", "text of message 14"). A bare "show me examples" sends nothing: the ready-made answer lists the flagged messages on this computer, even when an AI is on. Checker's 108 phrasings: 0 of 40 asks missed and 0 of 68 non-asks taken (used while fixing, so not a blind test); 50 fresh phrasings: 0 of 25 and 0 of 25. The full rule is in the main README, *Ask Felixa*.
* **English only.** The box says "Type your question in English", and the line under it says "Ask in English. A question in another language usually gets a short ready-made reply and is not sent to an AI." (`CHAT_ASK_PLACEHOLDER`, `CHAT_LANG_NOTE`). The reply is "I answer in English only. Please ask in English." This holds for Polish and Spanish too, except for a question that judges a person, asks if a chat is safe or asks about proof: that gets the same fixed answer as in English. The check is a word list, so a language with no list gets through to the AI, and the page says "usually". On made-up questions:
  * it turned away 99 of 115 foreign ones (92 of 100 written after the lists were final): in six large languages 74 of 74 and 58 of 60 on two sets, in smaller languages only 11 of 27 and 22 of 28;
  * it turned away 7 of 114 English questions built on words that other languages share (for example "plus comment data"), 0 of 95 other English questions and 0 of 1,680 pairs of names with special letters.
* **Ready-made answers.** Eleven everyday questions about the page (print, save, start over, login, phone, dark mode, help, rename, the tick, stop, language) have fixed answers from the server, and no AI is asked. A broad word such as account, manual, reset or login means the page only in a question that asks how, where or whether. Of 133 ordinary questions about people and messages, 0 took a page topic (56 did before wave 4). 66 of 66 questions about the page got their topic (the hard cases were tuned on). On 74 new phrasings (first look, wave 3), 25 got a fixed answer (34 in 100); the others go to the AI or get "I do not know that one" with a pointer to "How to read this".
* **The request** has only `message`, `history` (last 10), `engine`, `upload_id`, `job_id` and, when the person chose simple answers, `ai: false`.
* **The reply** is `{reply, suggestions, used, limited, settings}`. When `settings` is not null (same shapes as the `POST /api/analyse` body) the answer shows one button, "Use these settings", which fills the setup with `js/apply.js`. Values that are unknown, unavailable or out of range are skipped, and a cloud engine never gets consent from a suggestion.

## Patterns and diagrams

Results order: the meter (see *The meter on the results page*), What is going on (`big_picture`, one for each level when the server sends them), What you asked, the flags, then Patterns (`patterns`, `pattern_map`), then Hints. Every field is optional; missing ones are skipped.

* **A pattern card** shows the name, the definition, a confidence badge (Clear, Likely, Possible: word, icon and border style, never colour alone), the strength 1 to 5 and the swimlane diagram. Then come "Mechanism in N steps" (`mechanism.generic_steps`), "What it does", "Why it can feel confusing", other explanations, what to check and signs pointing the other way. Last is a "How this pattern works" expander with a generic diagram (no chat text).
* **The diagram.** `diagram.js` lays out one lane per speaker, steps going down in order, numbered nodes with a short quote (60 characters), arrows, a dashed group and a return arrow for loops (`mechanism.loop`, matched by message number to the steps). Below 520 px of box width the lanes become staggered full-width nodes. It measures its box and draws again on resize. For paper it draws again in one column (see *Print*).
* **Words in the diagram.** Role keys are shown as words (`pulling_away` becomes "pulling away"). The "Repeats N times" label is drawn above the arrows with a solid base, so no arrow runs through the words. When a speaker's full name does not fit in a node, the first name is shown (the legend above keeps the full name). The names in the legend are in `<bdi>`; the lane titles and the names inside the picture are plain SVG text.
* **"Messages in this pattern"** lists the steps of the picture and, from `evidence`, the other messages the server picked as the most telling ones (a clear step back first), in message order.
* **In the mock.** `?mock=1` has 7 sample patterns (their `min_level` is 1, 2, 2, 2, 3, 4 and 2, and they have 2 to 6 steps). The "Possible" one shows only from Level 4. With Word rules the two that only the AI found are left out, so 5 show. `&nopatterns=1` removes them.

## Screening and In-depth

The AI is always thorough: both depths read every message that has something to read, up to 2,000 per run. They differ in what comes after the first read. AI engines list them as `modes`.

* **Screening** is "A precise first look at the whole chat." The server's description: "Reads every message. Checks each finding once."
* **In-depth** is "A slower second look for decisions that matter." The server's description: "Reads everything twice. Tries to prove each finding wrong." It is stricter than Screening by design (see the main README, *Depth*).
* **The cards.** The Engine step shows "How deep should the AI look?" with two cards: the word, the one-line use-when text from the server, what it does, and how long it takes for the chat in plain words ("About 3 minutes for your chat"). The time comes from the number of messages that will be read (time frame and volume): the server's own sum, worked out by `live_estimate.js` from `engine_modes.estimate`, or, for a server that does not send it (and the fake one), the straight line of `estimate_per_100_messages_seconds`. Screening is the start choice.
* **Where the time shows.** The same time is in "Your setup" ("Takes about 3 minutes for your chat"), in Review ("The AI needs about 3 minutes for your chat"), in the Volume step ("With the AI this takes about 3 minutes.") and on the progress page. The words are "less than a minute", "about 1 minute", "about N minutes", "about an hour" and "more than an hour". Word rules only has no modes and no estimate.
* **More than 2,000.** When the chat has more messages to read than the mode's `reads_up_to` (2,000), a notice "This chat is longer than the AI reads at once" shows in the Volume step, the Engine step and Review. It uses the server's text (it starts "The AI reads up to 2,000 messages in one run.") and has one button, "Use the latest 2,000". Nothing is skipped without a word: the notes of the result say how many messages the AI read.
* **Ollama.** With the local model (Ollama) the Engine step adds one line under the cards, "A small local model can be too strict in In-depth and hide real patterns. Screening works better here." (measured, see the main README, *Depth*; `check.mjs` keeps the line).

## The sensitivity meter

"How early should Felixa speak up?" replaces "How careful should Felixa be?": Felixa is always careful, so the question is how much it shows. Four levels, each with two short lines (Shows, and Use it when). Level 2 is the default.

* **Level 1 Careful.** Shows: only clear patterns. Use it when a mistake would cost a lot, like a report or a formal complaint.
* **Level 2 Balanced.** Shows: clear and likely patterns. Use it for a normal check of a chat.
* **Level 3 Sensitive.** Shows: also early signs. Use it when something feels off, but nothing is clear yet.
* **Level 4 Very sensitive.** Shows: also weak signs and guesses. Use it when you want to explore everything and can ignore some false alarms.

`js/meter.js` draws it:

* **The look.** A horizontal slider with four snap stops, big labelled ticks (Level, name, and on the results page how many items), a thumb with the level number that moves with an ease, and a track filled with the Felixa gradient. "Fewer, but surer" and "More, with false alarms" stand above it. One card under it follows the level: the title, **Shows:**, **Use it when:**, a Default tag on Level 2 and a tiny bar of four parts (Clear, Likely, Early signs, Weak signs) that fills up to the level and marks what this level adds.
* **How it works.** It is a real slider for a screen reader (`role="slider"`, `aria-valuemin` 1, `aria-valuemax` 4, `aria-valuetext` "Level 2 of 4, Balanced", named by the step heading). It moves with the arrow keys, Page Up and Down, Home and End, and with a press or a drag of the whole meter (the labels too; the thumb is 44 px; `touch-action: pan-y` keeps the page scrolling).
* **Finger and labels.** A finger changes nothing until it is a tap or a drag of 8 px or more sideways, so the page can still scroll over the meter; a second finger is not followed. A drag with a finger follows the finger (6 of 6 touch drags at 375 and 768 px). A tap on a level label gives that level also when big text puts the four labels two by two (106 checks, touch and mouse).
* **Themes and sizes.** It uses only the colour tokens, so light and dark both work. At 375 px the four labels still fit. In forced-colours mode it uses system colours.
* **State.** Nothing is stored: the level is `S.sensitivity`.

## The meter on the results page

The same meter is at the top of the results ("How early should Felixa speak up?", "Move the meter. No new run is needed."). It starts at the level chosen in the Sensitivity step.

* **What moves.** A run is always made at the widest level and every item carries `min_level`, so moving the meter only filters what is on the page, and it does so instantly. These follow the meter: the flags (with their groups, the group list and the count), the strength counts ("Flags by strength"), the timeline, the answers in "What you asked" (written again for the flags that show), the patterns with the pattern map, and the hints. Open cards stay open and the scroll place is kept (`js/keep.js`).
* **The header.** It says "N items at this level" and "5 flags, 3 patterns and 3 hints". It puts the item count under each level ("Level 1: 3 · Level 2: 10 ..."), says how many more sit outside the context or the questions (they are listed apart, as before), and a screen reader also hears the count with the level. The page counts the items itself, so a number always matches what is listed. `level_counts` is the same count for every item (the tests check that they agree).
* **The choice** is `S.sensitivity`, so it is remembered for the session, "Your setup" follows it, and "Run again" starts from it.
* **A level that hides everything** says so: the heading "No flags at this level." and the line "3 flags show at a higher level. That does not mean nothing is wrong." with a "Show Level N" button. Each section says how many more show at a higher level.
* **Saved and printed.** The saved JSON has `level_shown`, and the printed report says which level it was printed at. The 1 to 5 scale of a flag is called **strength** on the page (the word "level" is only the meter).

"Not confirmed on a second look": an item with `confirmed: false` shows a small dashed tag with that text (flags, patterns and hints). In-depth may also remove such items; they are then not in the result at all.

## The AI is still reading (quick results, then final results)

The progress page is shown only until the quick results exist. When `result_partial` arrives the page goes to Results at once (`stage: "rules"`):

* A slim banner (it sticks under the header on wide screens): "The AI is still reading. Results will get better in about N minutes.", a progress meter
  (`role="progressbar"`, from `progress.done / total`, with the stage name) and "Stop and keep these results". The time left comes from `estimate_seconds` (or the
  estimate made in the Engine step) minus the time that has passed, then from the progress when the estimate has run out. Below it one plain line says the quick
  results come from word rules and what the AI can still do.
* Sections that wait for the AI say so: the patterns section ("These patterns come from word rules so far ..."), Hints ("The AI is still reading.") and the Engine box.
* Leaving the progress page while the AI reads stops nothing and asks nothing: the run goes on, and the quick results can be left and come back to (see *Free navigation*). Stopping (a Stop button) keeps the quick results. Start over, Delete my upload and Use a different chat let go of the run, and of the earlier results, on the server (see *Letting go of the chat*).
* When the AI finishes, `ctx.swap` draws the page again with the final result and keeps what the person was doing (`js/keep.js`): the card at the top of the screen stays
  where it was (`data-anchor`), open cards stay open (`data-key`, keyed by flag key and pattern id, with a map for pattern ids that changed), the focused button keeps focus
  (`data-fkey`), filters stay, and there is no entrance animation. A note at the top says what changed ("3 new hints and 2 patterns were added.", "2 patterns are now backed by
  the AI too.", "1 flag was changed.") and is also announced and shown as a toast. New cards carry a "New" tag, changed flags a "Changed" tag. A flag or pattern that is no longer in the list of the chosen level but is still in `result.candidates` was moved to a later level by the AI's check: the note says "1 flag and 1 pattern moved to a higher level. Move the meter to see them." and never "removed" or "dropped" for it (`live.diffResults`: `flagsLater`, `patternsLater`). The Tracks count too: with a track ticked the first look has them from the word rules and the final result from the AI's marks, so the note says "The tracks are now read by the AI." (`live.diffTracks`, said last, so the toast and the other sentences keep their order; the views at a level do not hold the tracks, so `finishRun` hands in the two whole results), and "The AI found nothing new, so your results stay the same." is said only when nothing else changed either.
* If the AI fails after the quick results, they stay with a warning ("These results come from word rules only") and "Run again with the AI". The same goes for "Stop and keep these results". The note inside the quick results that says "The AI is still reading" is then replaced by "The AI did not finish, so these results come from word rules only." (`live.settled`), on the page and in the file the person saves.

## Step types, legends and strips

Each step of a pattern has a type (`js/types.js`): Warm (pull), Distant (push), Asks, Limit, Guilt, Promise, Dodges (deflect), Other. A type is a small picture (its own shape),
a colour and a word. The colours are chosen to be told apart and do not say good or bad (no red for a limit, no green for an ask). `tests/check.mjs` checks the contrast of every type colour
in light and dark. In a diagram each step has a chip under its header; above the picture a legend lists the types that are used. When one person does every step (push and pull, mixed
signals) the step colour comes from the type, not from the person. Under push and pull and mixed signals a strip shows where each step sits (warm, in between, distant), one column per step in order, with a dashed
line through the steps and the same thing in words below. "Asking on after a clear step back" shows a small two-move picture (a limit is stated, then asked again after it) above its diagram.
At 375 px the diagram uses the narrow layout, the legend and strips fit the width, and nothing scrolls sideways.

## Explain this pattern

Every pattern card has "Explain this pattern" (`aria-label`: `Explain this pattern: <name>, <where>`, for example "messages 15 to 17, Aisha to Tomas"). It opens Ask Felixa with the question in the box (not sent), puts the cursor at the end and
sends focus back to the button when the chat closes. If a cloud tick is still needed, the question waits in the box. In the results stage one of the three ideas explains the strongest pattern.

## Print

The printed report is built by `css/print.css` and was tried in **Chrome only** (its own PDF; no real printer, no Safari, no Firefox, no landscape paper). Paper is white with dark ink in both themes, has no buttons or fields, and cards never split. The tags "New" and "Changed" are not printed.

**Pictures of a pattern.**

* Just before printing, `diagram.js` draws every picture again in one column 560 px wide (the browser's `beforeprint` event), and draws it for the screen again afterwards (`afterprint`). So on paper a picture with 2 or more people is one column too: the names are inside the boxes and the lane colours stay, but there are no coloured columns with the names on top. It differs from the screen.
* It prints as tall as a page allows: at most 215 mm. Up to 5 steps it is 76 mm shorter than the page, with 6 steps 60 mm shorter (`100vh` is the height of a page inside its margins in Chrome; where `min()` is not known the old limit of 175 mm stays). The words in a picture are 12.5 px or more.
* The size on paper is the same for 2, 3, 4 and 5 people and from windows of 390, 1024 and 1280 px. These are the smallest words of a picture:

| Steps in the pattern | A4 | Letter | Where the title is |
|---|---|---|---|
| 3 or 4 | 9.4 pt | 9.4 pt | with the picture |
| 5 | 9.4 pt | 8.6 pt | often on the page before (76 in 100 on A4, 82 in 100 on Letter) |
| 6 | 8.4 pt | 7.8 pt | often on the page before (91 in 100) |
| 7 or more | no picture on paper: a line says "Too many steps for a picture on paper. The steps are in the list of messages below." | | |

* The "in 100" figures come from a sweep of 45 heights at which a card can start on a page. Pictures of 2 steps were not measured again.
* A pattern of 7 steps or more still has no picture: at best its words would print at 7.1 to 7.3 pt. The step count is only a rough guide (a 7-step picture with very short texts would have been readable). The steps are in the list of messages under the pattern, which the page prints open.

**Pages.** The sample chat at Levels 1 to 4 takes 11, 14, 15 and 24 pages on A4 and 11, 16, 17 and 27 on Letter (measured with the real server, Word rules and a 1280 px window, again on the final code after wave 4). Nothing in the report is under 7 pt: the smallest text is 7.59 pt in all 8 reports, and that held in the 208 PDFs of the wave 3 checks too. Pages with under 20 percent of text in the middle: 2 of 200 PDFs (one chat, where the "Along the chat" bar stands alone on a Letter page).

**Sentences for the screen only.** A sentence that tells the reader to use a control ("Move the meter up to see more.") must not be printed. In the page it is in `span.no-print`; `printable()` (`js/dom.js`, `splitScreenOnly` in `js/wording.js`) hides any server sentence that starts "Move the meter"; an answer card prints `lens_note` (a fact) and hides `lens_hint`. Measured on 40 printed reports (10 chats at Levels 1 to 4, A4, light): 0 hold such a sentence.

**Limits.**

* The picture on paper needs the browser's `beforeprint` event. Chrome, Firefox and Safari have it, but only Chrome was tried. Without it the screen drawing prints, and with 3 or more people at 5 and 6 steps its words are under 7 pt again.
* `diagram.js` draws nothing else while `matchMedia('print')` matches, so a test that only pretends to print (the print style on a screen) measures what real printing gives.
* The rules for 5, 6 and 7 steps count steps with `:has()`. A browser without it (older than Chrome 105, Safari 15.4, Firefox 121) keeps the base rule, so tall pictures print small as before.
* From 5 steps the title of a card is often at the bottom of a page and its picture on the next one. That is the price for no nearly empty pages.
* On Letter, 6 steps print at 7.8 pt. With extra wrapped lines in every step it could come near 7 pt. The step texts come from short templates, so this was not seen.
* One chat of 27 still has a Letter page with only the timeline (14 percent of text), as before: the next flag card cannot be split.

Checked by `tests/print_check.mjs`, `tests/css_wave2_check.mjs` and `tests/wave3_css_checks.mjs`.

## Look at every size

**Long names.** Every grid that holds text from a chat or from the AI has one column of `minmax(0, 1fr)` (the net in `css/fixes.css`, written with `:where`, so it has no weight and any rule that gives a grid its own columns still wins). The page breaks a word only when it is wider than its room (`overflow-wrap: break-word`), and `anywhere` is set only on text that can hold a name. Checked with names of 26 to 70 letters (with spaces, with hyphens, with accents, in CJK, right to left, with emoji, and with no spaces at all). The sizes were 320, 360, 375, 768 and 1280 px, light and dark. No card cuts its content and nothing sticks out sideways.

**Names that run right to left.** The elements that show a name from the chat hold it in a `<bdi>` (`bdi` and `bdiList` in `js/dom.js`): the flag and pattern cards, the lists of messages, the people list, the who legend of a picture and the review quotes. So a name in Arabic, Hebrew or Persian cannot turn the arrow between two names round. Test: 30 new pairs of names (Arabic, Hebrew, Persian, mixed, with digits, with emoji). The arrow read from the sender to the receiver in 30 of 30 with `<bdi>`, and in 11 of 30 with plain spans. Not done: the lane titles and the names inside the picture (SVG text; each holds one name), and names inside sentences that the server writes.

**Big text.**

* Rows that need room change by container queries counted in rem, so a bigger text size changes them first and the normal size is unchanged. The meter labels go two by two under 15.25 rem. The strength names are left out under 11.5 rem. The strength boxes become a list under 40 rem. Card names may break under 10.3 rem. The step-type chips go under the picture under 12 rem. Checked at 125, 150, 175 and 200 percent text size on 320, 360 and 375 px, and at 150 and 200 percent on 768 and 1280 px.
* Container queries need Chrome 105, Safari 16 or Firefox 110. An older browser keeps the old four-column labels and fixed rows.
* **The matrix of wave 4.** `wave4_ui.mjs` sets the browser's font size from 100 to 250 percent on 7 widths (320 to 1280 px), and zooms the page down to 320 CSS px, in 6 states of the page. In all of them nothing sticks out, nothing is cut and no text lies on other text. The round Ask Felixa button floats over the page on purpose and is left out. Page zoom under 320 CSS px is not claimed (a 375 px phone at 200 percent zoom is 188 px).
* **The layout of wave 4.** From a window narrower than 73.7 rem (1180 px at 100 percent text, about 110 percent text on a 1280 px window) the steps are a strip on top and the setup sits beside the page. The header row wraps instead of squeezing: 0 of 36 desktop states overlap (16 before) and 0 of 66 states of its own. On a phone narrower than 22 rem the five header buttons go under the name when it does not fit beside them. So the header is taller from about 105 percent text (150 px instead of 108 px at 360 px and 112 percent), and the sticky steps and setup stay under it. The two name boxes of the picture check stack on phones under 400 px.
* **The browser's font-size setting.** `base.css` sets `body` to 1rem, so the browser's own font-size setting reaches all text (at 32 px, 0 of 789 pieces of text were left at 16 px). Because the text is now really 200 percent, the volume estimate wraps under its number and the rows of the Review step stack under 11 rem. The bars in Review and teaching are at least 26 px high and their numbers are whole at 200 percent.
* **Not changed.** The words inside the pattern pictures are drawn in px: they follow page zoom, not the browser's font-size setting. At 200 percent text the sticky header is 191 px, about a quarter of an 812 px phone screen, and at 250 percent 218 to 268 px.
* **The strip "Warm and distant, step by step"** is a container. A mark is 1.5 rem and shrinks (down to 14 px) only when its column is narrower. Rows are 2 rem. Under 15 rem of room the three names are lines above the strip (at the normal size that is only a 320 px phone). Checked in 150 states (2 to 12 steps, 320 to 768 px, 100 to 200 percent text): no overlap, nothing outside the strip, nothing cut.

Checked by:

* `tests/css_wave2_check.mjs` (about 2 minutes; `PTB_CSS_QUICK=1` runs 554 of the checks in about 1 minute);
* `tests/wave3_css_checks.mjs` (about 4 minutes; `PTB_W3_QUICK=1` runs 286 of the checks in about 2 minutes);
* `tests/wave4_ui.mjs` (the matrix and the layout of wave 4);
* the style sheet tests in `../tests/test_audit_css.py` and `../tests/test_audit3_css.py`;
* `tests/look_check.mjs` (also at 360 px).

## Pictures of a chat (reading the words in pictures)

Felixa reads the WORDS in pictures (chat screenshots, photos of a chat, scanned pages, a PDF made of page pictures). It does not judge faces, bodies, scenes or photos, and the page says so in one line:
"Felixa reads the words in pictures on this computer. It does not judge faces or photos. Pictures are not kept." Everything happens in the Upload step (`js/ocr.js`), so the stepper and the
order of the steps do not change. The page never says how the words are read.

**Choose.** The drop box says "Drop a chat file or pictures of the chat", takes several files at once, and also takes a screenshot pasted from the clipboard. One chat file (text, Word, Excel, RTF, a web page, a mail file, an archive, or one PDF) still goes to the
normal upload (a PDF over the size that was set on purpose for the chat upload, but not over the one for pictures, goes to the reader). One voice or video file goes to Transcribe. A sound or video that reaches the server anyway (an odd name, a bundle) is refused with `offer: "transcribe"` when this computer can transcribe: the error box then has the button "Turn the speech into text" (`[data-voice-offer]`, 44 px, hidden on paper like every `.btn`), which sends the refused file to Transcribe. The mock refuses a file named `*.weirdvoice` this way (with `&transcribe=1`).

* Pictures (png, jpg, heic, tiff, gif, bmp, webp) go to a numbered list with a small preview each (made in the browser with a canvas, kept in memory only, never sent).
* Each picture has the buttons "Move earlier", "Move later" and "Remove". They are keyboard buttons; focus stays on the button that was used, and a screen reader hears the new place. Each is at least 44 px wide at every width (the row of three wraps when it must), and 44 px high on a touch screen or under 641 px. The list also has "Add more pictures" and "Remove all".
* Pictures and other files do not mix, and a PDF is read on its own. A file that is empty or a copy of one already added is left out with one plain sentence. **There is no limit on the number of pictures, the pages or the size of a picture** (it was 20 files, 60 pages and 25 MB): a number is checked only when a server from before that change sends one (`options.ocr.max_files`, `max_pages`, `max_file_mb`), and then the old sentences are used ("x.png is over 25 MB, so it was left out.", "Only 20 pictures fit."). Without a number the words for a file that is too big name the memory of this computer and no figure.
* Nothing leaves the browser until "Read the pictures" is pressed.
* A file the server refuses (422 `is_a_picture`, `no_text_in_file`, or `unreadable` for a PDF with some pictures, each with `offer: "ocr"`) shows the error and the button "Read the pictures on this
computer".
* With no reader (`options.ocr.available` false) the drop box says so and shows `options.ocr.reason`; a chat file still works. When `options.ocr.ready` is false, the page asks `POST /api/ocr/prepare` as soon as the
first picture is added, so the reader is built while the person puts the pictures in order, and asks `GET /api/ocr/prepare` until it is ready.

**Read.** `POST /api/ocr` (multipart, one `files` field per file in the order shown, and `ocr_id`, an id the page picks) stays open until the reading is done and answers
`{ocr_id, pages, files:[{name,pages}], draft, summary, suggested_names}`.

* While it is open the page asks `GET /api/ocr/{id}/status` every 0.8 seconds, which answers `{ocr_id, state: "running"|"done"|"error", progress:{stage, message, done, total, percent, first_time}, error?, result?}` (a 404 before the server has started is ignored).
* The words shown come from `progress.message` (a plain sentence, shown without its full stop), else from `progress.stage`. "Getting the text reader ready, first time only" (and "This can take about a minute. It only happens once.") shows only when `progress.first_time` is true. The bar follows `progress.percent`; "N of M pages read" shows when there is more than one page.
* A server that answers at once with the work still going (a draft missing, `status: "working"`) is understood too: the page then asks until the answer holds a draft.
* "Stop" forgets the read (`DELETE /api/ocr/{id}`) and keeps the pictures. A reading that is going on is not forgotten by the server after an hour while it finishes pages.
* Any error (an HTTP error with `{code, message}`, or an `error` in the status) becomes a plain message and the pictures stay in the list. Codes: `ocr_unavailable`, `ocr_no_text`, `ocr_timeout` (only when a time limit was set on purpose), `file_too_big` (the memory), `too_many_pages`, `too_many_files` (only from an old server), `not_a_picture`, `pdf_locked`, `ocr_failed`, `ocr_not_found`, and for the confirm step `invalid_names`, `same_names`, `names_needed`, `sides_needed`, `nothing_left`, `ocr_not_ready`. The server's own plain sentence is shown when it sends one.

**This may not be a chat.** The server says `summary.chat_like` is `false` when it finds:

* no messages on both sides and no few named people who each write more than once (a report, a table, a page of columns); or
* one side only, no sign of a chat app and the look of a document, at any number of messages; or
* fewer than six messages, all on one side, with no sign of a chat app (no times in bubbles, no box you type in, no "online", no ticks), and standing as close together as the lines of a page of text. A short crop of a chat, whose bubbles have room round them, is not asked about.

See the main README, *Pictures and OCR*, for how the server decides and for the measured figures (all from pictures we drew).

Then the page does not show the list of messages first. It shows "This may not be a chat", one warning ("Felixa found no left and right messages in these pictures. They may be a document, a list or a table." and "You can add pictures of the chat itself. Or look at the text anyway.") and two buttons: "Back to the pictures" (the main one) and "Show the text anyway" (the normal check screen follows, so the person can always go on). For a PDF the warning says "these pages". The foot of the step says "Go back, or show the text anyway." while it is shown. Only a clear `false` asks; `null` (too few messages to say) or a missing field never does. The focus goes to the heading, and the live region says the title and the sentence.

**Check the text.** `draft` is `[{n, side: "left"|"right"|"unknown", who: str|null, text, t: null|"YYYY-MM-DDTHH:MM:SS"|"HH:MM", confidence, check, page, boxes: [[page, left, top, width, height]]}]` (the last four numbers are shares of the picture).
The page shows:

* two name boxes ("Who is on the left?", "Who is on the right?", filled from `suggested_names`) and "Swap sides" (swaps the two names);
* a counter "N messages, M to check" (a live region) with "Next to check";
* the messages in two-sided bubbles: left on the left, right on the right, a side not picked yet full width with the words "Pick who wrote this";
* in each bubble: its own name, number and time (only when known), a text box that grows with the words, a choice of who wrote it, and the buttons "It is right", "Merge with the previous" and "Delete" (a deleted or merged message stays as a thin row with "Undo"). When `check` is true the bubble says "Check this" (a word and an icon, never only a colour). Changing the words of such a message counts as checking it;
* for each picture, "Show picture" (the preview, with a frame round the lines of the message that has the focus, from `boxes`) and "Swap sides here" for a screenshot taken on the other phone.

Names: a message either follows the name of its side, or has a name of its own. `who` equal to the suggested name of its side follows the side (so renaming the side, or swapping, renames its messages, and the page sends that name as `who`). Any other `who` (a third person in a group chat, or a list with names above the messages) is a name of its own, with a name box instead of the choice of side, and sent as `who`. A side needs a name only when a message follows it.

Times and notes: `summary.times` ("none", "date_and_time", "time_of_day", "mixed") and `summary.times_found` (a number) decide the tag and the plain sentence about times ("The pictures show times but no dates, so Felixa cannot use the times."). `summary.overlaps_removed` and `summary.notes` are said in plain sentences (at most 3 notes of the server, 200 characters each). The first note, every time, is `THREAT_NOTE` (the sentence quoted in *Contract notes*, under the danger sentence). The check step shows the person's own text in full so that every word can be checked; the Upload step after it shows a line that the hand-off screen sets aside as `[message withheld]`.

"Looks right, continue" is blocked, with the reason next to the thing to fix (read out as an alert, `aria-invalid`), when a needed name is empty, has a colon, more than 5 words or no letters, or is the same as the other, a message
is empty or over 4,000 characters, or a side is not picked. It is not blocked by "Check this": it says how many are left. Then `POST /api/ocr/{id}/confirm {left_name, right_name, messages:[{n, side, text, who?, delete?: true}]}`
(every message goes back in order, a deleted one with `delete: true`) answers like a normal upload and the flow goes on (Time frame ...). A name or side problem the server finds is shown next to the name or message too.
The page also forgets the text on the server when the person goes back, starts over (it asks first), resets, or really closes the page (`pagehide` with `persisted` false, with `keepalive`; a page that only goes into the back/forward cache keeps it for the Back). It does this through `forget.js`: a delete that does not work is tried again about 3, 10 and 30 seconds later, and the id stays in the sessionStorage note (see *Letting go of the chat*). The page warns before closing while there are unsaved changes.

**Keyboard and screen readers.** Every control is a real button, input or radio; the focus goes to the new heading ("Your pictures", "Reading the pictures", "Check the text") after each step, to the error when something fails, to the "Undo" of a deleted
message, to the merged message after a merge, and to the next message that says "Check this". Names say which message or picture they belong to ("Delete, message 7", "Move earlier, picture 3", "Show picture, picture 2"); a message that says "Check this" or has no side is
described by those words. Changes are announced in the live region. At 375 px the picture list has two columns, the two name boxes stack (they do on every phone under 400 px), and the buttons of a bubble share a row. Light and dark use the page tokens only.

**Limits** (`ocr_core.limitsFrom`) come from `options.ocr` only when the server names them (`max_files`, `max_pages`, `max_file_mb`; a number it does not name is 0, which means no limit); the page used to fall back to 20, 60 and 25 and does not any more. The other fields are `languages`, `language_codes`, `ready` and `reason`. The page does not give up on a reading after 20 minutes any more (`GIVE_UP_MS` is gone); the person presses Stop.

**Mock switches** (`?mock=1&...`; the full list is at the top of `js/ocr_mock.js`, and the mock speaks like the real server):

* `ocr=0` no reader; `ocrcold=1` the reader is not ready (it gets ready in the background, or during the first read, for a few seconds); `ocrslow=1` a 12 second read.
* `ocrmany=1` about 80 messages; `ocrdates=1` messages with dates; `ocrtimes=0` no times; `ocrnames=0` no names suggested.
* `ocrgroup=1` a group chat (two people on the left have names of their own); `ocrgroup=gap` a group chat where one message on the left has no name (the page asks "Pick who wrote this" at that message only); `ocrlist=1` a list with a name above every message.
* `ocrfail=notext|timeout|big|pages|unavailable|gone` what goes wrong.
* `ocrreport=1` the pages are a report, not a chat (`chat_like` false: the question "This may not be a chat"); `ocrpdf=1` every PDF added in the Upload step is only pictures (a file with "scan", "picture", "photo" or "screenshot" in its name always is).
* `ocrdemo=choose|read|check|one|pdf` starts with made-up screenshots (drawn on a canvas) already added, reading, or ready to check. Any picture or PDF works in mock mode: its words are never read.

The counter says "N messages, M to check", and when nothing is marked "N messages. Read every line before you continue." (never "0 to check"). The language list is called "Languages the picture reader can read".

## Review and teaching

Every flag, hint and pattern can be reviewed, and the reviews can teach a local AI. A review says, about messages, whether what Felixa found is right. It is never about a person, and nothing is proven.

**What a review is.** One of four answers (Right, Partly right, Wrong, Not sure) and 1 to 3 reasons from a closed list for that answer. There is no free text anywhere in a review: the page has no text area, and
the only text box is the short name on the reviews (24 characters, letters, numbers, spaces and `. ' - _`, at most 4 digits, because that is what the server accepts; a name that the hand-off screens hold back becomes "Me"). The lists come from `GET /api/review/vocab` (both
shapes are read: `{verdicts: [{key, label, reasons}]}` and `{verdicts: [{code, label}], reasons: {...}}`); `DEFAULT_VOCAB` in `review_core.js` is used only when the server gives none. The server checks every answer again.

**Where it shows**

1. *On every card.* "Review this" at the foot of a flag, hint or pattern card (a collapsed bar). It opens inline: the four answers (a radio group, keys 1 to 4), then "Why? Pick 1 to 3." (toggle buttons), then Save. With a card
   focused (click it, or Tab to it), the keys 1 to 4 open the control with that answer. Saved, the bar becomes "Your view: Right" with the reasons, a Change button and the words "The engine said: strength 3 of 5, confidence 80%. You and
   the engine agree." (or "You see it differently."; nothing is said when it cannot be told). An Undo message stays for 9 seconds. A new answer for the same item replaces the first (the last one counts).
2. *The Review button* in the header row of the results (with "3/17" done) opens the queue: a full-screen layer, one item at a time, flags then patterns then hints, in the order of the chat (start) or strongest first
   (under "More options"). The messages of the item are on the left with the two messages just before them in grey, the answer on the right. Progress is "Item 3 of 17". Skip, Back, Done; keys: 1 to 4 answer, A to F
   reasons, S saves, arrows go on and back, Esc closes. At the end: "You reviewed 14 items: 9 right, 3 partly, 2 wrong." The switch "Hide the engine's strength and confidence until I have given my view" is ON at the start:
   until the answer, no level, no confidence and no word of them is on the item (the order of the chat is the start for the same reason: strongest first can hint at what the engine thinks). After the answer the engine's words
   appear at the top of the answer column. Nothing the engine said is ever changed.
3. *Review and teaching* (header button, or from the queue summary): a full-screen layer with the numbers. How often you and the engine agree (Right counts 1, Partly right a half, Wrong 0, Not sure is left out), item by item as bars
   (solid, stripes, dots, plain: never colour alone) with the same numbers in words and "only 6 reviews: too few to trust" under 10; the reasons given when the engine was wrong; where it is weakest (at least 5 answers); an engine
   and a version filter; "What is kept" (every masked quote the file holds, with a delete for each review); the name on the reviews and where the files are; "Delete all my reviews" (asks first). "Teach your local AI": "Make the teaching
   files" (refused below 30 usable reviews: "Too few reviews to teach anything yet: 12 of 30"), the folder, the counts (teaching and held back), "How to teach your local AI" (the server's guide: what an adapter and a Modelfile are;
   Felixa trains nothing and downloads nothing), and "Evaluate against my reviews" (the word rules on the held-back reviews at once; an AI only after a tick, in the background, polled every 1.5 seconds).
   There is no login: "admin" is the person using this computer. The page says "Everything on this page stays on this computer." and "Nothing is sent anywhere by Felixa."; when a cloud engine is picked, both end "..., unless you tick the box under Evaluate." (`STAYS`, `NOT_SENT` in `review_admin.js`).
4. *The chat.* In the results stage Ask Felixa has one more idea, "How do I review?" (four ideas instead of three). The answer is fixed text (`REVIEW_HELP` in `review_core.js`), so no model is asked and no cloud tick is needed;
   a typed question that is clearly about reviewing or teaching (`asksAboutReview`, kept narrow so "the Review & run step" is not caught) gets the same text.

**Keeping.** Without the tick ("Keep my reviews on this computer so Felixa can learn from them. Only short masked quotes are kept. You can delete everything any time.") an answer lives only in the page (the card says "On this page
only. It is not kept."). The tick is asked once, in the first panel (and offered again, quietly, in the queue: "Your answers are only on this page. Keep them on this computer?"). After a run is stopped the server forgets it, so
new answers stay on the page too. The consent words, the minimum to teach and the file path come from `GET /api/review/status`.

**What "hidden" promises.** The page never says that names and contact details are gone. The glossary word "Masked quote", the words about the teaching files, the Evaluate tick ("Names and contact details are hidden where Felixa can see them. It can miss one.") and the Evaluate message are the server's words, letter for letter (`tests/test_audit4_page.py` pins them). When the first screening of an older review file changes a row, the server removes the teaching-file folders it wrote and its storage text, which the page shows, says so.

**What the page sends.** `POST /api/review {job_id, item_type, item_key, verdict, reasons, reviewer, consent_keep?}`: never text. The server finds the item in the result it holds and builds the masked quotes itself.
The page names an item as the server does: a flag by its `key`; a pattern by its `uid` (else its `id`: the `uid` stays when the AI renumbers the patterns); a hint by `<category key>-<first message number>` (`-2` for a repeat).
If the server says it cannot find an item, the page tries the other names for it (`keyCandidates`) and remembers the one that worked. `GET /api/review/session?job_id=` marks what is already answered (by `item_ref`, or by
the general key as a fallback). `GET /api/review/context?job_id=&item_type=&item_key=` gives the item's messages with the two before (`role` "context" or "evidence", `kind` "text", "withheld" or "pasted"): a message with
words about danger is shown as "[message withheld]" and a pasted block as "[pasted text]", and is never reviewed, stored or exported. Without that route (an older server) the page uses the messages its own results hold.
`GET /api/review/stats` is read in two shapes (`{totals, agreement, by_key, wrong_reasons, available, teach, exports, storage}` and the shorter `{total, agreement_rate, by_item, top_wrong_reasons}`); every number on the page is worked
out from the counts with one rule. `POST /api/review/export` (also `GET`) takes the engine and version filter; `POST /api/review/evaluate {engine: {key, model?}, consent?}` returns `{id, state, heldout, rules, ai}` and
`GET /api/review/evaluate/{id}` asks again.

*Errors.* On the Review and teaching page a plain `message` from the server (300 characters at most) is shown as it is. On a card and in the queue (`reviewErrorText` in `review_core.js`) the page has a sentence of its own for each error it knows:

* no connection, run gone, no result yet, file unreadable, item not found, answer not accepted, too many requests;
* `review_folder_not_writable` (500): "Felixa cannot write in the reviews folder, so nothing was kept. Check the folder and the free space on the disk.";
* `review_file_busy` (503): "The review file is busy. Try again in a moment."

The last two are the server's own words, letter for letter. For any other error the page says "Something went wrong. Nothing was saved."

**When the AI finishes.** The answers follow the items (flags by key, patterns by uid, or by the id map). Reviews also work on the quick results (`result_partial`).

**Hook for the sensitivity meter.** `setReviewFilter((type, item) => minLevel(item) <= level)` (called from `results.js`) makes the queue and the Review button hold only what the meter shows.

**Mock switches** (`?mock=1&...`, see the top of `js/review_mock.js`):

* `reviews=N` fills the fake store with N made-up reviews (`reviews=12` is too few to teach, `reviews=40` or more is enough).
* `consent=1` starts with the tick already given.
* `reviewsoff=1` is an older server (nothing about review shows).
* `reviewfail=1` makes saving fail with a file that cannot be used; `reviewfail=2` with a folder that cannot be written (`review_folder_not_writable`); `reviewfail=3` with a file that is busy (`review_file_busy`).
* `reviewdamaged=1` is a review file that cannot be read (the page still offers Delete all my reviews).
* `nocontext=1` has no "messages before" route; `noguide=1` has no guide route.

Without a switch the store starts empty, and nothing is kept before the tick. The fake store speaks like the server. It has strict bodies (an unknown field is a 422), closed lists, no echo of what was sent in an error, one review per item, and the same words for refusals. It holds back about 15 of every 100 runs for testing, chosen by a one-way sum of the run.

**Tests.** `node web/tests/check.mjs` (with `tests/review_checks.mjs`): the files and wiring, the exact closed lists and words, the colours of the four answers in light and dark (contrast), the keys and the queue order, the numbers,
and the fake store from consent to delete. `node web/tests/language.mjs`: plain words (it also refuses "verdict", "held-out" and "blind"). `node web/tests/review_ui.mjs` (optional, with the helper `tests/browser.mjs`) drives the page in a real Chrome headless window
over a pipe (no network port) against a static server: set `PTB_UI_URL` (default `http://127.0.0.1:8798/index.html`); it ends quietly when Chrome or the server is not there.

**Accessibility.** The answers are a named radio group, the reasons are toggle buttons with `aria-pressed`, every button is named for its item, focus goes back where it came from (to Change after a save, to the button that opened a
layer), the page behind a layer is `inert` and does not scroll, changes are said in a live region, and the reveal does not move when motion is reduced. At 375 px the answers are two a row, the keys are hidden on touch, and
nothing scrolls sideways.

## Known limits of the page

* **What was tried.** Chrome only, headless, by the tests in `web/tests`. Touch is Chrome's emulation. Safari, Firefox, a real screen reader, a real printer, a real phone or tablet, landscape paper and a clean first install were not tried. What a screen reader would read (names, roles, the live region) is checked in the page, not with a real reader.
* **Print.** A pattern of 7 steps or more has no picture on paper. The paper drawing needs the browser's `beforeprint` event. From 5 steps the title of a card is often on the page before its picture. See *Print*.
* **Size.** The words inside the pattern pictures follow page zoom, not the browser's font-size setting. Page zoom under 320 CSS px is not claimed. Container queries and `:has()` need a modern browser; an older one keeps the old layout, and tall pictures print small (versions: see *Look at every size* and *Print*).
* **Names.** The lane titles and the names inside a pattern picture (SVG text), and names inside sentences that the server writes, are not set in `<bdi>`.
* **Button names.** The rows of "Your setup" (`Edit Upload`), the drop box and the bars of the pattern map do not start with the words you see on them. Changing them would help only voice control and would change names that tests pin.
* **One dialog per title.** A question is open once. Two different questions with the same title and the same button would share one answer. Today "This replaces your results" is asked from three places (a new chat, "Use a different chat", "Add the chat again") and they share one dialog.
* **Ask Felixa** answers in English only. The check for other languages is a word list, so the page says "usually"; a language with no list gets through to the AI. A typed Focus question "may" go to the AI. In it, a nickname or another spelling of a name is not found.
* **Danger words.** The hand-off screen is a word list. It works best in English, Polish and Spanish, and it can miss some. The figures are in the main README, *Limits*.
* **Pictures.** The picture reader was measured on pictures drawn by us only (see the main README, *Pictures and OCR*, which also lists what it still gets wrong, for example other text on the desk next to a photographed screen). The check step is where the person catches such errors. It shows at most 3 notes of the server, 200 characters each, so a note can be cut.
* **"Forgotten after an hour".** The page says so in several places (`index.html`, `js/ui.js`, `js/errors.js`, `js/ocr_core.js`). For a run that is still going the sentence is not exact: the run and its upload are kept while it reads, up to 6 hours.
* **Nothing is kept on purpose.** A reload or closing the page deletes the run on the server (see *Letting go of the chat*).

## Track (Focus step) and Tracks along the chat (results)

- **Focus step.** A group called **Track** sits above "All categories": five cards (Conflict, Escalation, Empathy, Moral disengagement, Passive aggressive), each a checkbox with a short line. Nothing is ticked at first, so a run is as it was. The ticked keys are kept in `S.focus.tracks` and sent as `tracks` (a list of keys) beside `focus`; the line "You are asking about" adds "tracking ..." (the same words with any engine). The twelve question cards are smaller (about 190 px wide, four to a row where there is room).
- **All, some, none, and the fold (Focus step).** With nothing ticked every question is on, so every card shows ticked and the list of the twelve folds to one line ("All 12 questions are on." and a button, **Show the questions**; `aria-expanded` and `aria-controls` on the button, `hidden` on the list, so the cards are out of the tab order). Unticking a card leaves the other eleven and opens the list; ticking the twelfth again is "all" and folds it (the focus goes to the button and `announce()` says so). "All categories" can be unticked, and the same box is mixed (`indeterminate`) while some are picked: unticked is **none**, `S.focus.none`. `activeCategoryIds()` returns `null` for all, `[]` for none and a list for a pick (all twelve ticked by hand are `null`; a typed question that names categories still picks them; a typed question with none ticked still asks), `focusMode()` is `'all'|'some'|'none'`, and `focusPayload()` sends `{categories: [], questions: [], none: true}` for none. With none and no track the step says "Pick a question or a track to go on.", Next and Run stay off (`focusProblem()`), and the Review step says "No category will be read" instead of "A second look will run". `__PTB_NOFOLD` keeps the list open for the page tests. The figures of time and price count only the Tracks pass for none (`figures()` in `steps.js`). **A typed question** that names categories and no card ticked by hand (`viaWords()` in `viewFocus`) leaves every card ticked and the list folded (a list that opened by itself pushed the box that was being typed in out of sight: 537 px at 1280 x 720), the fold row says "Your own question picks some of them." and the box "All categories" shows a dash (`:indeterminate`, `focus.css`). `activeCategoryIds()` adds the categories that own an extra question you ticked, so that question is still sent. With a question typed the box "All categories" cannot be unticked (`syncAll(CLEAR_FIRST)`: "Clear your own question to untick All categories."), and a question typed over none is read instead and the pick line says so. Ticking an extra question while all are on keeps all twelve and adds the question (owner not asked, `HANDOFF.md` section 8). With none: the track hint drops "Optional." (`trackHint(engineKey, aiTracks, needed)`), the Sensitivity step says that the level changes nothing, the Review row says "Sensitivity: Not used", the Review callout is in the future tense (`NO_CATEGORY_REVIEW`) and says "The AI reads the messages for the tracks you ticked." (`TRACK_REVIEW_AI_ONLY`), and the pick line shows nothing when nothing is picked (the foot of the step says "Pick a question or a track to go on." once).
- **Results of a run with no category.** `result.focus.none` is true: the page shows a line ("No category was picked, so none was looked for. Only the tracks you ticked were read.", `NO_CATEGORY_NOTE` in `wording.js`, the server's words) and the Tracks block, and leaves out the meter, the answers, the flags, the patterns, the hints, the strength and timeline blocks and the Sensitivity box; the Engine box says "Claude: Sonnet, tracks only" (the model that read the tracks, no depth), the lines to keep in mind are the server's shorter list, the note under the banner says "When the AI is done, it reads the tracks again.", the note after Stop says "The tracks come from word rules only.", the saved file names no level, and Ask Felixa offers "Explain my results" and "What can Felixa not do?" (no "How do I review?"; the fake server answers with `NO_CATEGORY_NOTE`). The badge of an answer whose flags the meter hides says "Not detected at this level".
- **Results.** When `result.tracks` is there, a block **Tracks along the chat** comes before "Please keep in mind" (`tracksBlock` in `results.js`): one row per track with a coloured top edge (`--tc`, a step of the section scale), a word for the direction (Went up, Went down, About the same, Too few to say, and **Not detected** when messages were read and none was found, **Not detected by word rules** when the rules read them: `TRACK_DIRECTION`, `trackDirKey` and `trackDirLabel` in `live.js`), a bar for every stretch (`role="img"` with the numbers in its label), the first and last message number, and a count with a few example message numbers. `result.tracks_note` (the server's words) stays under the rows and says that nothing is proven. No message is quoted in the block (only the Empathy window quotes). A row that could not give a direction has one more small line, `.trk-need`: "A direction needs at least 12 messages read and 4 with this wording. Here there are 40 read and 0 with this wording." (the numbers are the server's `needs`). The Empathy row has the button **Open the Empathy window** (`[data-open-empathy]`, `.no-print`) before its last line, and ends with one more small line, `limit` ("This counts caring wording. It does not say whether anyone answered."; `.trk-limit`, the last thing in the row); the other rows have an empty `limit` and no line. `library_link` (`F01-P01` on Empathy) is in the saved results file, not on the page (a check pins that).
- **Who reads the tracks.** With an AI engine the AI reads the (masked) messages for the ticked tracks: the tick of the engine covers it, so there is no second tick. The pass sends the same masked text to the same engine, but it also reads the short messages (greetings, thanks, short replies) that the rest of the run sets aside, so no line says "the same text the run sends". With Word rules only the old word rules read them, and they find little. The hint under **Track** says which (`trackHint(engineKey, aiTracks)` in `categories.js`; "Optional" kept; the AI one keeps what the old line said, "See if they grow or fade"). A server from before the AI Tracks pass (no `engine_modes.tracks` in `GET /api/options`; `aiTracksOn()` reads it) reads the tracks with the word rules whatever the engine is, so for it the hint is "Only word rules read the tracks here. They find little. Optional." with every engine, never "the AI reads" and never "choose an AI engine for a fuller reading" (it would not give one). The group is drawn again each time the step is shown, so the hint follows the engine (also after Ask Felixa changes it). The Review step says it once more in the callout of the engine (`trackReview`: "The AI also reads the messages for the tracks you ticked." or "Word rules read the tracks you ticked. They find little."), because the engine may have been changed after the Focus step; nothing is said when no track is ticked.
- **Who read them.** One short line under the title of the block, from `result.tracks_read` (`trackSource` in `live.js`; the run's engine is `summary.engine_used.key`): "Read by the AI (Sonnet). It can be wrong." (the model is `tracks_read.model_label`, the stronger model of the engine, which may not be the one chosen for the run; without it, from an older server, "Read by the AI. It can be wrong.") (the caveat is in the line, not only in the small sentence under the rows; "Read by the AI: 30 of 40 messages. It can be wrong." when it read fewer, with the same total as the sentence of the server under the rows: `of` minus `left_out` when a part failed, the whole count when none did), "First look with word rules.", "Word rules only. They find little. Choose an AI engine for a fuller reading." (Word rules were the engine; the last sentence is a `.no-print` span, so the printed report has no pointer to a step it does not have), "Word rules only. The AI could not read this.", and "Word rules only." after Stop. The first-look and Stop lines do not repeat "the AI is still reading" and "the AI did not finish": the banner, the callout and the sentence under the rows say it (`settled()` changes that sentence of the server after Stop). No `tracks_read` (an older server): no line.
- **A stretch with no message read.** `read` 0 is an empty dashed box (`.trk-bars i.unread`); its label says "not read" and nothing is divided by zero.
- **Time and price.** With a track ticked and an AI engine, `figures()` in `steps.js` adds the Tracks pass (`trackPass` in `live.js`, at the seconds and the price of the stronger model: `tracksModelOf` reads `engine_modes.tracks.model`, and a server that sends no table keeps the model of the run) to every time and price on the Engine, Volume and Review steps and to the estimate of the run: calls of `messages_per_call` messages (30 today) for 97 percent of the messages (2,000 at most), at the seconds of the engine and model, side by side, all from `engine_modes` of `GET /api/options` (the server's own sum; for example +50 seconds for 1,000 messages on Sonnet with 2 tracks: 33 calls of 4.5 seconds, three at once, at the server's numbers of 2 November). The server now sends its prices (`engine_modes.price`), and the page prices the characters of the pass with them (the server's own sum; see the end of this section). From a server that sends none (an older one, the fake one) the price is the characters of the pass at the price per character of the depth's own cost points: within about 3 percent of the server's. The page keeps four copies of the server's price numbers for that case (`PRICE_COPIES` in `live.js`: the characters of the first read, the share the AI can read, the share of the answers, the price of an answer against a question); `tracks_ui.mjs` compares them with `estimate.py`. With no track ticked, with Word rules, or from a server with no `engine_modes.tracks`, nothing is added and every number is exactly the old one. The page does not send `tracks` to `POST /api/estimate` (`limitBody` in `steps.js`): the `ai_limit` of the answer does not depend on them, the page works the time and the price of the pass out itself, and a server from before the pass refuses a field it does not know (422), which turned the server's notice about a long chat into the plain one and added a notice that was not there. A change of tracks asks nothing new.
- **The sentence of the server under the rows** (`NOT_SURE_AI` in `server/ptb_app/tracks.py`, copied letter for letter by the fake server in `js/mock.js`) starts "The AI looked at the messages for this wording." so that, when the AI read only some of them, the next sentence ("The AI read 30 of 40 messages. The others are left out.") does not contradict it. The page shows the server's words as they are; the line above the rows is exact.
- **The Empathy window** (`js/empathy.js`, `js/empathy_parts.js`, `js/empathy_read.js`, `css/empathy.css`; README, "The Empathy window", has the details). A native `<dialog>` opened from the button of the Empathy row (`openEmpathy(R, live, opener)`; only for a row that carries `marked` and `needs`, so an older server gets no button). **It does not block the page** (the owner, 2026-11-03: "do not block navigation"): from 1100 px (`WIDE_PX`, the width at which Ask Felixa docks) it opens with `dialog.show()` as a floating panel (`.emp-float`: fixed at the right, beside the chat when `body.chat-docked`; `body.emp-docked` makes the page keep to the left of it in one column, with the chat docked too only from 1500 px; the page stays usable and scrolls: no backdrop, no `inert`, no scroll lock, no `lockPage`, no history entry, no backdrop click); Escape closes it from inside the dialog and from the page (`me.onDocKey`, a `keydown` on the document that leaves Escape alone while a modal dialog, a drawer or Review is open). Below 1100 px it opens with `showModal()` as a sheet (`.emp-sheet`, 100 percent wide and high; only then `html:has(dialog.emp-sheet[open])` stops the page from scrolling), and the Back button closes it through the history entry that it holds while it is a sheet (`holdBack`; the page does not move). A `matchMedia` change between the two closes the dialog and shows it again in the other way (`present()`; the `close` event of that move is skipped with `me.moving`) with the same content. It closes on `ptb:reset`, and the page reaches it through `window.PTB_EMPATHY = { refresh(result, partial), close() }` (steps.js and forget.js do not import the file). `refreshEmpathy()` (also called each time the Tracks block is drawn) draws the window again when the AI finishes under it and keeps the scroll place, the open tables and the control that had the focus (`focusMark`), and a `role="status"` line inside the window says the numbers changed. **Two contents**: for a row that carries `reading` the six signs (`readingBody` in `empathy_read.js`: the definition and the three components, six blocks with the owner's names, three charts, the direction and its gauges, the agreement table, what it does not say with the unread parts named); for a row without it the word count that the window had before (tiles, bars, the strip with pins, the first third against the last, the gauges, up to six examples, what counts, how it is made, the other tracks, how far to trust) plus a note from `noReadingNote` (word rules: "The six signs of empathy need an AI ..."; the first look: "The AI is still reading ..."; a failed pass: "The AI could not read the messages for empathy ..."; an older server that counted with the AI: no note). The old fixed figures (`TRUST`, `TRUST_LOCAL`) are gone: the figures come with the result (`reading.agreement`; a figure is `in100()`: whole 0 to 100, a share under 1 is taken as a share, anything else is "not measured yet"). `nameOf()` maps P1, P2 ... to `summary.participants` in order; a name is shown in a `<bdi>`. Every block survives a missing part (a test removes, nulls, empties and mistypes 34 places in turn and looks for an error, NaN, undefined). The charts are boxes sized in percent through `style.setProperty` (the meta CSP forbids style attributes), each with a text for a screen reader, and the numbers as a table in a `<details>`; `fit()` runs when the window opens and when it changes size (a `ResizeObserver`, disconnected when it closes). The narrow layouts follow the width of the window (`container: emp / inline-size` on `.emp-body` and `@container emp (max-width: 560px)`), not the screen. New controls are 44 px high (the "Show ..." toggles have `min-height: 44px`). Everything the server sends goes in as text. The printed report hides every dialog, and in the high-contrast colours the bars and marks use system colours.
- **Tests.** `web/tests/window_checks.mjs` (Node, run by `check.mjs`: the Focus modes and payloads, the model of the Tracks pass, "Not detected", `hasWindow`; the Empathy window: no fixed figure, `show()` from 1100 px and `showModal()` below, no history, no `lockPage`, no scroll lock in the script, the registry, the words of its files and of its mock, the pure parts of the six signs: `in100`, `nameOf`, the unread lines, the notes), `web/tests/window_ui.mjs` (78 checks in a real Chrome: the fold, none and the keyboard, a typed question, the Review and Sensitivity words, the first look and Stop of a run with no category, its results, the panel at 1100 px with every block of the six signs and what it says, the page behind it (not inert, scrolls, the stepper reachable, no history entry), Tab that leaves it, Escape in and out of it, the close button, no backdrop click, the registry, Start over, print, the sheet at 1000 px and the change of width to 1280 and back, 320 px with the tables open, the dark colours, "Not detected", an older server), `web/tests/window_rows.mjs` (41 checks: the word-count content with rows of its own, built like the server's, for the word rules and each model with no figure of agreement, a tie, nothing read, a part not read, a phone at 320 and 390 px with 1,200 messages, pins, no history entry and Back, the result changing under it from the first look to the six signs, high contrast), `web/tests/window_reading.mjs` (26 checks: the six signs for an empty reading, one person, a part not read, an unmeasured model, no agreement table, a partial reading, the word rules, a failed pass and a failed run, and a reading made by the real server code with a pretend AI (`tests/fixtures/empathy_reading_server.json`, made up; regenerate it when the shape changes); more than 150 mistyped or missing parts in a loop; 1280 px, the panel beside Ask Felixa, 320 px; the structure for a screen reader) and `web/tests/window_estimate.mjs` (7 checks: the time and the price of a run with no category, the Review line with the model). These four fail when Chrome is missing unless `PTB_SKIP_CHROME=1`. The fake backend gives the Empathy row a `reading` for an AI run, with the switch `&emp=empty|one|gaps|unmeasured|noagree|sparse|null` (`js/mock_empathy.js`, `mock/empathy.json`; `tests/test_empathy_window_mock.py` checks that it follows the contract, and its `check_reading` can be called on the real server's output). `web/tests/tracks_ui.mjs` (128 checks: the five cards, the three hints and how they follow the engine and the server (with `&oldtracks=1` the hint never says that the AI reads), the sentence on the Review step, the line in each case and what prints, the total of the line against the sentence of the server, the zero-read stretch, the line under the Empathy row (only that row, last in its row, inside the screen at 320 px), the time and price with and without tracks (pinned to the server's sums and to the old numbers), the questions to the server (none holds `tracks`; an older server that refuses `tracks` with 422 still gives the server's notice), the sentence of what the AI changed, 320 px and the light and dark colours). With Python it also compares the pins, the fake server's options, the page's sum of the Tracks pass for 288 combinations and the four copied price numbers with `server/ptb_app/estimate.py`, and the six sentences that the fake server puts under the rows, the line under the Empathy row and its link with `server/ptb_app/tracks.py` (`PTB_PYTHON` sets the Python; without one it says so and skips only that part). The mock (`?mock=1`) follows the contract (`tracks_read`, `source`, `ai_hits`, `limit`, `library_link`, `engine_modes.tracks`, `tracks` in the estimate) and has five switches: `&trackread=N`, `&trackfail=1`, `&trackzero=1`, `&tracknone=<key>` (nothing was found for that track) and `&oldtracks=1` (an older server: no `tracks_read`, no `source`, no `limit`, no `library_link`, no numbers in the options, and `tracks` in a question to `POST /api/estimate` is refused with 422, like the real older server).

### The boxes under the tracks, and Incognito (2026-11-03)

**Removed 2026-11-18 (privacy and offence plan, step 7).** The Incognito tick is gone: the Upload row (`incognitoBox()`), the Review line, the Results strip line (`addRunLine`), `S.incognito`, the `incognito` field of the request, the `INCOGNITO_*` wording and the `.incognito-*` CSS. The server now replaces names inside the messages before any text goes to an AI, for every run and every Ask Felixa question (`main.py`, `callers._outgoing`), and ignores an `incognito` field if an old page sends one. The paragraph below is the history.

- **Which AI reads the tracks** (`js/settings.js`, `js/settings_core.js`). Inside the Track group, below the grid, only while a track is ticked and the engine is an AI engine whose entry in the options has `tracks_options` (and the server has the AI Tracks pass: `engine_modes.tracks`), a radio list: the suggested model first and marked "(suggested)", each with the server's `why` (a leading "Suggested." is cut, the label says it), and the time and price the pass adds for this chat (`trackPass` with the model as its last argument, drawn again each time a track is ticked or unticked). "Use the suggested one" appears once another model is picked. `S.engine.tracksModel` is null for the suggestion; picking the suggested one sets null; the request gets `engine.tracks_model` only for another model (`tracksModelPayload`). It is cleared when the engine changes (the Engine step, `applySettings`) and by `refreshOptions` when the list no longer has it. `tracksModelOf` and `trackPass` take the choice as an optional last argument and do not lift a weaker model to the stronger one; every call without it gives what it gave. `tracksModelLine` on Review says "The tracks are read with Haiku, your choice. Sonnet is suggested." when chosen (the old sentence otherwise). When `tracks_read.by` is `rules` and every window failed, the Tracks block shows "Sonnet could not read the tracks. Haiku is the next best choice. Run again with it?" and a button that picks the next model and goes to Review (`retryBox`; not on paper; only while the engine of the setup is the engine of the run).
- **Minimum messages.** Two number boxes in the same group ("Messages with the wording needed before a track says up or down", usual 4, and "Messages read needed", usual 12), the hint above, a warning that lower numbers are less reliable, the sentence that a long chat needs a few marked messages anyway, the sentence about chance (the numbers are the server's `tracks.chance_direction`; a Python test ties them), and "Use the usual numbers". `S.focus.minHits` and `minRead` are null for the usual number (an empty box, a bad number, or the usual number typed in); `minPayload` puts `tracks_min` in the request only for a changed number and only with a track ticked on a server with the AI Tracks pass. A bad number shows "Please type a whole number from 1 to 200, or leave it empty." and stops the step (`minProblem` in the foot of the Focus step). The line "You are asking about" and the Review row say "needs 3 messages with the wording" (`minBit`) only for a changed number.
- **Incognito.** `incognitoBox()` in `steps.js` is a bordered row (`.incognito-box`): a native checkbox, the bold word, the lead and, under it, a muted note that the box is described by (`INCOGNITO_LEAD`, `INCOGNITO_NOTE` in `wording.js`). It sits before the file and in the card "Here is what we found". It starts on and is forgotten on a reload (nothing is stored). The Upload row of Review says "Incognito on" or "Incognito off" for an AI engine. `startRun` keeps what the request said in `S.run` (`noteRun`: the engine, Incognito, the Tracks model; cleared with the results by `clearRun`), and the Engine box of the Results strip says "Read in Incognito" or "Names were not hidden" (`addRunLine`; nothing for the word rules).
- **The fake server** (`js/mock.js`) serves `tracks_options` for every AI engine, takes `engine.tracks_model` (400 `model_not_found` for a model the engine does not list, any id on the Anthropic route) and `tracks_min` (422 outside the ranges), gives the model in `tracks_read`, the estimate and `needs`, and makes a row `too_few` when its numbers are under a minimum that was set (the usual numbers keep the old made-up rows). `&oldtracks=1` refuses both fields like an older server, and the page does not offer them there.
- **Tests.** `web/tests/settings_checks.mjs` (Node) and `web/tests/settings_ui.mjs` (89 checks in Chrome).

### Time and price: the page and the server work out the same (2026-11-03)

- **Two passes.** Since Empathy is read by a pass of its own, the time and the price count it apart from the other tracks: `trackPass(em, key, model, n, ticked, mode, chosen, empathy)` in `live.js` adds the calls of the Tracks pass (only if other tracks are ticked) and of the Empathy pass (only if Empathy is ticked), each of `ceil(reads / 30)` calls, and the characters of both (`engine_modes.tracks.chars`, `engine_modes.empathy.chars`). Empathy alone is one pass; Empathy with others is two. A server that sends no `engine_modes.empathy` (an older one) is counted as one pass, as before.
- **The whole sum.** `live_estimate.js` (no DOM) has `depthSeconds` and `depthUsd` (the run with no track, from `engine_modes.estimate` and `engine_modes.price`: the same formula as `estimate.py`) and `runFigures`, which `figures()` in `steps.js` calls. A server that does not send those numbers (the fake one) keeps the straight line and the cost points of the depth card; the price of the tracks then comes from the cost points, about 2 percent off.
- **The Review line.** With Empathy ticked, "The tracks are read with ..." gets a second sentence, "Empathy is read by the same model, in its own pass." (only with the numbers of the Empathy pass in the options).
- **Tests.** `tests/test_estimate_grid.py` builds the grid with the real functions and writes `web/tests/fixtures/estimate_grid.json`; `web/tests/live_checks.mjs` (Node, run by `check.mjs`) holds `runFigures` to it for every engine, model, depth, chat length, mix of tracks and chosen model (seconds exact, price within 0.0001 dollars), also for a run with no category; `web/tests/window_estimate.mjs` has one Chrome check against the same file. After a change in `estimate.py`: run the Python test, then the Node check.

## Teaching files from the Tracks (the tick, the check and the export)

* **The tick** (Review step, `teachTick()` in `js/teach_check.js`): "Keep what the AI read, so I can check it and make teaching files." Off at first (`S.teach`), not remembered, shown only with an AI engine, a ticked track and a server that has the AI Tracks pass. The request gets `teach_keep: true` from `teachPayload()`. The words are in `wording.js` (`TEACH_TICK`, `TEACH_CONSENT`, the answers) and are the server's words letter for letter (`tests/test_teach_routes.py` pins that).
* **The section** (`teachSection(R, live)`, in `results.js` right after the tracks note): a `<details class="teach-check no-print">`, never a window, never `lockPage`. It shows only for final results read by the AI when the tick is on; it loads when it is opened. One section is kept for each run, so it keeps its place when the page is drawn again.
* **Inside:** a tab for each ticked track; rows with the masked lines the server holds (3 before, then the message; the page holds only the rows on the screen, in memory); the answers (Right, Wrong, Not sure for a mark; Add and Not sure for a message with no mark; a second press takes an answer back; the focus stays on the button); "You agreed with X of Y marks you checked." from 10 checked marks; the export block (a sample of what will be written, its own tick, the button that waits for the tick, the folder and the files, the how-to inside, "Forget what was kept now").
* **Look:** tokens only, text in `rem`, every control 44 px high, a chosen answer has an inner ring as well as a colour, it works at 320 px, nothing prints (`print.css` and `teach.css`).
* **Mock:** `js/teach_mock.js` answers `/api/teach/tracks/*` like the server (nothing is kept without the tick or with the word rules, an answer must fit the message, the export needs `consent: true`).
* **Delete all my reviews** (Review and teaching page) is enabled when only teaching files exist, and says that it removes every teaching file this app made, also the ones from the Tracks.
* **Tests:** `web/tests/teach_checks.mjs` (run by `check.mjs`; 99 checks) and `web/tests/teach_ui.mjs` (Chrome; the tick, the section, the answers, the agreement, the export, 320 px and dark).

## Teaching files from Empathy (the Empathy tab of the same section)

* **Where:** the section *Check what the AI read* has a tab *Empathy* beside the track tabs when the run read Empathy (`status.empathy` is not null; with Empathy ticked alone it is the only tab). It is the same `<details>`: no window, no `lockPage`, hidden on paper, text nodes only.
* **A row** (`empRowView` in `js/teach_check.js`) is one message: the masked line with two lines before it, the tags the AI gave it as chips (`.teach-chips`, the owner's names: Emotional recognition, Perspective-taking, Emotional validation, Concern, Support, Shows distress, Dismissing, Mocking, Minimizing, Exploiting; the names come from the server and `wording.js` has the same ten), and for a moment of distress the reply that decided it.
* **Answers:** a tagged message offers Right, Wrong, Add and Not sure; a message with no tag offers Add and Not sure. Add opens the ten tags without the ones the AI gave (a group with `aria-label`, each button 44 px, the chosen one has an inner ring); a second press on Add or on the chosen tag takes the answer back. Keyboard: all of these are buttons; the focus stays where it was after a redraw. Calls: `api.teachEmpathyCheck` and `api.teachEmpathyAnswer` (`/api/teach/empathy/check`).
* **Agreement:** one line for each group (Care, Failures, Distress) with at least ten checked readings, in the server's words ("You agreed with X of Y readings you checked."), never accuracy.
* **Export:** the same button and tick; the sample shows Empathy windows under their own line; when the files hold both tasks, the few-windows warning is one line for each task (`fewLines`).
* **Mock:** `js/teach_mock.js` serves 30 made-up Empathy rows (20 with tags, 13 of them care), answers like the server (an answer must fit the message, Add needs one of the ten tags, only Add has a tag) and counts both tasks in the export.
* **Tests:** `web/tests/teach_checks.mjs` (Node; Empathy words, logic, css, mock) and `web/tests/teach_ui.mjs` (Chrome; the Empathy tab, chips, Add and the ten tags, the keyboard, 320 px, 44 px targets, print hidden).

## Home, the areas and the mark (2026-11-09)

* **Files:** `js/home.js` (the setup in three steps, Home, groups; the setup is kept in `localStorage` under `ptb.workspace`, read through `clean()` which cuts lengths and drops anything that is not an option), `css/home.css`, `index.html` (the mark `assets/felixa-mark.png` in the brand link, and `<nav class="area-bar">` with `data-area` buttons), `app.js` (`paintAreas`, `wireAreas`, the landing in `boot`, `go('home')`).
* **Landing:** a visit with no address lands on Home (`#home` is put in the bar). The fake backend (`?mock=1`) starts on Upload, as the older checks expect, unless `&home=1`; `?home=0` also starts on Upload (a real server, a real reload: `audit_live.mjs`).
* **Areas:** Home, New analysis (the steps; it returns to the step that was open), Results, Review (shown when review is on). The row is `inert` behind a full-screen layer and a chat sheet like the rest of the page. The class is `area-bar` because `.areas` already names something else.
* **On Home** the row of steps and the side panel of the steps are hidden (`html[data-step="home"]`); Home has its own "Your setup" card. Colours, icons and type are the ones of the rest of the page.
* **Tests:** `web/tests/home_ui.mjs` (24 checks).
