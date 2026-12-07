# Felixa Hermit owner dashboard

Owner-only dashboard: organizations, workplaces, results, usage (calls, tokens, model, price). Numbers only; no chat text is stored or served.

## Setup
```
python3 manage.py create-owner you@company.com     # password + authenticator code
python3 manage.py add-org acme "Acme Ltd" EU Pro
python3 manage.py add-workplace acme "Main office"
python3 manage.py show-ingest-key                  # key the Felixa apps send
python3 server.py
```
Production: serve behind HTTPS, set `HERMIT_SECURE=1`, `HERMIT_HOST`, `HERMIT_PORT`, `HERMIT_DATA` (database + keys, mode 0600), optional `HERMIT_SECRET`, `HERMIT_INGEST_KEY`. `GET /healthz` for monitoring. Demo data: `HERMIT_DEMO=1`.

## App documentation (owner only)
`/appdocs.html` shows four pages of the Hermit app's own manual that licensed customers do not see, because they describe how the app reads a chat: Running an analysis, Escalation (FEM), Toxic (TEM) and Pattern Map and Flags. They are shown the way the app shows them to the owner, with the original wording. Only a signed-in owner gets the page (a person who is not signed in is sent to the login page, anyone else gets 404). It works with or without `HERMIT_LICENSE=1`, since it is documentation. A link "App documentation" is in the owner header. The page is static: no script, no inline style, no outside address.

The page and `web/appdocs.css` are generated from the app, so they follow it:
`NODE_PATH=$(npm root -g) node hermit-app/tools/export_manual_pages.js` writes both files, and `... --check` exits 1 when the files on disk differ from what the app renders now. Run it again whenever `man-run`, `man-fem`, `man-tem` or `man-map` change in `hermit-app/index.html`.

## Felixa apps send numbers (header `X-Hermit-Key`)
- `POST /api/usage` `{org_id, workplace, service, calls, tokens_in, tokens_out, model}`; services: hermit_engine (primary), claude_login (testing), word_rules (backup), anthropic_api, openai_api, transcription, file_uploads. `claude_login` is the testing-only Claude login reader (switch `HERMIT_CLAUDE_LOGIN=1`; made-up chats only).
- `POST /api/stats` `{org_id, workplace, chats, low, medium, high, held, people}`

Prices: `pricing.json` (USD per 1M tokens, set `confirmed` to true once checked).

## Tests
`python3 -m unittest tests.test_hermit`

## Teach (train Ollama from your answers)
`/teach.html` shows one chat at a time with the marks of two readers (for example Ollama and Claude). A teacher answers two blocks: T, I, E, then Toxic and High Risk. Each answer is saved at once.

- **Who may teach:** the owner and the teachers the owner invites (Teach page, Owner tools, Invite). A teacher gets a one-time link that sets a password and an authenticator key, the same sign-in as every account. A teacher sees nothing else in the dashboard.
- **Where the data lives:** `teach.db` next to `hermit.db`. It holds chat text, so it is a separate file and `hermit.db` keeps its promise of numbers only. Real chats are stored only with the consent flag and with people masked as P1, P2 and the names inside the messages replaced (see Names inside messages).
- **Adding chats in the page (owner):** Teach, Owner tools, Add chats. Choose any file the engine's file reader takes (WhatsApp, Slack, Teams, Discord, Telegram, Instagram, Messenger, CSV, JSON, text, PDF, Word, Excel, web pages, mail, message databases, archives), tick the rights box, and leave the Claude box on or off. The dashboard sends the file to the engine, masks the people, cuts long chats into windows (60 messages, and at every pause of 3 hours), lets reader A (Ollama, else the word rules) and reader B (Claude when the box is on, else the word rules) mark each window, and queues every difference plus 10% of the agreed windows. The original file is not kept.
- **Owner proof for the app's Engine settings, and organisation removal:** the Engine section of the Hermit app's Settings is for the Felixa owner only. The app opens `unlock.html#from-app`; the signed-in owner presses Allow; the page hands the app a 30-minute signed token (`POST /api/owner/unlock`, nothing stored), which the app checks with `GET /api/owner/verify`. The app's address must be listed in `HERMIT_APP_ORIGINS` or `HERMIT_CONTRIB_ORIGINS`. A customer device can ask to be removed (`POST /api/license/removal-request`); only the owner can remove an organisation (organisation panel, type the name to confirm). Removal is soft: devices are locked with reason `removed`, the ledger, audit log and usage counts stay, and the organisation moves to the collapsed "Removed organisations" list. See `docs/OWNER_ENGINE_AND_DANGER_API.md`.
- **Adding a chat from the Hermit app (owner, own chats only):** after "Analyse a chat" the Pattern Map shows "Add to Teach queue" with a consent tick (Claude off by default). The app opens `teach.html#from-app` and hands the chat over with `postMessage`; that page, signed in as the owner, calls `/api/teach/from-app`, which runs the same import as a file (`teach_ingest.process`). The ingest key never reaches the browser. Windows get a stable id from their masked content, so sending a chat twice (or as a file and from the app) adds nothing twice and held-out stays fixed. `HERMIT_APP_ORIGINS` lists the app origins the page accepts (default 127.0.0.1 and localhost, ports 8795 and 8796).
- **Loading chats from the command line:** `python3 ../accuracy/teach_queue.py --chats CHATS.json --a READING_A.json --b READING_B.json --url http://127.0.0.1:8810 --key $HERMIT_INGEST_KEY` (see the top of that file). The queue holds every chat where the two readers differ plus a fixed 10% of the chats where they agree. About one in five items is held out of training and is used only to check the result.

### Names inside messages (pseudonymisation)
Before a real chat is stored, exported or sent to a reader, the names written inside the message text are replaced, not only the sender labels. This is pseudonymisation, not anonymisation: the replacement is rule-based plus a roster, so some names will stay.
- **What is replaced.** The names of the people who write (the whole sender label, and each part of it with 3 letters or more; first name only counts as a part), and every name, nickname, call sign and role in the owner's roster. Matching is not case-sensitive, whole words only, accents are ignored (Zoe and Zoë are the same), and a possessive or plural s is covered (Anna's, Annas). `@mentions` and quoted replies are text like any other. A name inside another word does not match (Anna in Hannah).
- **Where.** The file upload, the route the apps use (`POST /api/teach/items` with the ingest key, which has no separate route of its own), the stored items, the training and held-out exports, and what the readers get. Items stored before a name was added to the roster are cleaned again when they are shown or exported (nothing is written back). The original upload text is never stored. The engine uses the same function for its review file, for text that leaves for a cloud reader, and for the High Risk quotes (set `HERMIT_NAME_ROSTER` for the engine too).
- **The roster.** A small JSON file that is never committed: `data/name_roster.json` next to the database, or the file named by `HERMIT_NAME_ROSTER`. One label with its names: `{"P7": ["Anna Berg", "Annie"], "MCC-1": ["Houston", "Flight Director"], "CREW-2": ["Falcon 2"]}`. A label like `P7` is a person: the names are expanded like a sender label. Any other label (`MCC-1`, `CREW-2`) is a role or call sign: the names are matched exactly as written. A person in the roster gets the same label in every chat and every run, and also as the speaker label; people who are not in the roster get the other P numbers in the order they first write. If the file is named but cannot be read, the import stops with an error instead of storing names. Keys that start with `_` are ignored (use them for notes).
- **Common words.** A name part that is also an everyday English word (will, mark, grace, rose, may, bill, art, hope, rich and a few more; the list is `STOPLIST` in `namepseudo.py`) is not replaced when it is only a part of a sender label, because it would also change ordinary sentences. It is replaced when it is the whole sender label or when it is written in the roster. A roster entry is the safe way to force it. A forced word is replaced everywhere, also when it is meant as an ordinary word.
- **Leak check.** `python3 names_check.py CHAT_FILE [--roster FILE] [--words]` (the engine must be running for files other than a JSON list of `{"who","text"}`). It prints counts only: names replaced, and how many capitalised words that are not at the start of a sentence, not in a small English word list and not already replaced are left, in bands by how often they occur (1, 2, 3-5, 6-10, 11+). It never prints a message or a sentence. With `--words` it also prints each left-over word with its count, the word alone, so you can add it to the roster. After each upload the job shows the same counts (`names_replaced`, `names_candidates`, `names_candidate_mentions`, `names_bands`), and the app route answers with `names_replaced` and `names_candidates`.
- **Limits.** The rules and the roster cannot find every name. They miss names that are in neither, nicknames that are not in the roster, misspellings, names in other scripts, and indirect identification (a role, an event, a unique fact). With a crew of nine and a small Mission Control team, review the left-over report after every upload and keep the roster current. Run the check on a new chat before you rely on it. The same code is in `engine/server/ptb_app/namepseudo.py`; this folder keeps a copy because it is built without the engine, and a test fails when the two differ (copy the engine file over this one).
- **Training:** on the Mac. Owner tools has two download links (training file, held-out file). `../accuracy/train_on_mac/README.md` has the steps.


## Teach, Play mode (phone)
`/teach.html#play` is the phone-first way to rate. Raters on a screen under 700px land on it; the owner has a Play button on the Training Lab home. The desktop rating screen (`#rate`) is unchanged.
- One chat is one round: readable bubbles, one plain question at a time (T, I, E, B, D, Toxic, High risk), tap the message or None here. Order rules grey out impossible messages and say why. Undo and Not sure, skip are always there.
- **Blind first:** Ollama's and Claude's marks are drawn only in the reveal after the last question. Answers go through `POST /api/teach/answer` with the same `blockChoice()` / `answerBody()` the desktop screen uses (choice a, b or n), so the stored row is identical (`tests/test_teach_play.py`, `SameRow`).
- Fun that cannot bias labels: XP per finished chat, a daily goal (`PLAY_GOAL`, a plain constant), day streak, levels, a short celebration (none for real chats or High Risk, none with reduced motion). No reward or timer for speed, none for agreeing with a reader, no leaderboard, no sign of known-answer chats. The "Spot on" bonus for matching a known answer was dropped: it would show over time which chats are known-answer chats.
- `GET /api/teach/play` (read only) returns the rater's own finish times (streak and XP are worked out in the browser) and real counts for the Teaching Ollama panel; "not measured yet" where nothing exists. The owner also gets the training file link and the last `models.json` result. There is no button that starts training.

## Contributions from the Hermit app (the master)
The dashboard doubles as the **master**: people who use the Hermit app can agree, once, to share chats they choose, and the master reads them with the local reader and puts them in the Teach queue. The contract with the app is `../docs/CONTRIBUTE_API.md`. Everything here is **off** until `HERMIT_CONTRIBUTE=1`; with it off the new routes answer 404 and every other route behaves as before.

**Turn it on.** `./run_master.sh` does it with the right settings from a small `master.env` file (copy `master.env.example`; the file is git-ignored). Or set the variables yourself:

| Variable | Meaning | Default |
|---|---|---|
| `HERMIT_CONTRIBUTE` | `1` turns the routes on | off |
| `HERMIT_PUBLIC_URL` | the address people reach the master at (the tunnel), used in e-mail links | `http://127.0.0.1:8821` |
| `HERMIT_CONTRIB_ORIGINS` | comma separated pages allowed to call the master (CORS) | the engine origins and `http://127.0.0.1:8797`, `http://localhost:8797` |
| `HERMIT_MASTER_EMAIL` | where master notices go | `play@felixagaming.com` |
| `HERMIT_MAIL_FROM` | sender | the master e-mail |
| `HERMIT_APP_LINK` | the address a customer opens the app at (https, or http on this computer); it goes into the approval mail. Include `?master=<master address>` if the app needs it. Empty: the mail has no link line | empty |
| `HERMIT_PHANTOM_APP_LINK` | the address a customer opens Felixa Phantom at (same rules as `HERMIT_APP_LINK`); it goes into the approval mail of a Phantom organisation. Empty: the mail has no link line | empty |
| `HERMIT_SMTP_HOST`, `_PORT` (587), `_USER`, `_PASS`, `_TLS` (`starttls`, `ssl` or `none`) | real mail; unset means outbox mode | unset |

**Mail.** Plain-text mails, short. Three kinds: a notice to you when someone agrees or stops sharing (time, install ID, terms version and counts, no personal data), and the invite mail for a rater (rater ID, the 72-hour link, one paragraph on the work, the confidentiality line). With no `HERMIT_SMTP_HOST` the mailer is in **outbox mode**: each mail is written as a file under `data/outbox/` (folder mode 0700) and listed in Teach, Data, Outbox, with Copy buttons and a Clear button. Nothing is lost and nothing is sent. To send for real, set the SMTP variables, with no code change:
- Gmail: `HERMIT_SMTP_HOST=smtp.gmail.com`, port 587, `HERMIT_SMTP_TLS=starttls`, user is the Gmail address, password is an **app password** (Google account, Security, 2-step verification on, App passwords). Not the normal password.
- A transactional mail service (any that offers SMTP): use the host, port and the SMTP user and key it gives you. Port 465 goes with `HERMIT_SMTP_TLS=ssl`.
A send that fails (wrong password, server down) is kept in the outbox marked "Sending failed", so the invite link is never lost. Passwords and mail bodies are never written to the log.

**The tunnel.** The app reaches the master from outside through a tunnel. `./run_master.sh` starts one when `cloudflared` is installed (`cloudflared tunnel --url http://127.0.0.1:8821`), then prints the tunnel address and the exact link to open the app with, `<app address>?master=<tunnel address>`. Not installed: it prints `brew install cloudflared` for macOS. A quick tunnel gets a new address each time you start it; for a stable address make a named tunnel on a domain you control and set `HERMIT_PUBLIC_URL` to it.

**What the master does with a shared chat.** It checks the token and the limits (4 to 20000 messages, 4000 characters each, 5 MB, 20 chats a day per install, register 10 an hour per address, the address is counted in memory and never stored), masks e-mail addresses, links, @handles and phone numbers, replaces the names inside the text with the shared function (`namepseudo.py`, see `../docs/NAME_REPLACEMENT.md`), shows speakers as P1, P2, and keeps the result in an inbox. One background worker reads inbox chats one at a time with the local reader (Ollama, the Claude box is off) into the pool `real:app` ("Chats shared from the Hermit app by contributors" in the rater pool list). It waits while an import you started is running. After reading, the inbox row drops its text; the queue keeps only the windows it selected. A chat the engine could not read is tried again later, three times in all.

**Terms.** `contribute_terms.md` is the agreement text and its version (first line `version: ...`). It is served by `GET /api/contribute/terms`; its hash covers the version and the text and not the DRAFT comment line at the top of the file, which is stripped. The text is a draft: have a lawyer check it before launch (North America). Change the text and you must change the version; the app then asks again. Every give and every revoke is kept in an append-only log (time, install ID, version, hash; no chat text).

**Retention and revoking, honestly.** Shared material stays until the person revokes or you delete it. "Stop sharing and delete what I shared" in the app cancels the token, deletes the chats waiting in the inbox, deletes that install's windows from the queue together with every answer, skip and pattern answer given to them, logs the revoke and mails you a notice. It cannot reach what has already left the queue: a training file you exported earlier, and a model trained on it. **Trained weights cannot be un-trained.** The terms say so. If a window was sent by two installs, it stays until both have revoked.

**Raters.** When you invite a rater (Teach, Data, Raters) the master e-mails the invite (or puts it in the outbox) and says so in the answer (`"emailed": "sent" | "outbox" | "failed"`) and next to the rater. A rater must accept a short confidentiality agreement (`rater_agreement.md`, versioned, one tick) the first time they open Teach. Until then no chat is shown and no answer is taken (403). You, the owner, are exempt. Only you see Contributors (install ID, date, terms version, chats, windows, revoked) and the Outbox.

**Tests.** `python3 -m pytest tests -q`; the contribution tests are in `tests/test_contribute.py`.

## Licences (trial, caps, charging, locking)
The master decides who may use the Hermit app, how much, and until when. Contract and routes: `docs/LICENSE_API.md`. Everything is off until `HERMIT_LICENSE=1`; with it off every route, page and test behaves as before.
- **Settings:** `HERMIT_LICENSE=1`, `HERMIT_TRIAL_DAYS` (14), `HERMIT_SELF_SIGNUP` (1), `HERMIT_DEFAULT_ENGINE` (`claude_login`, `engine` or `engine_claude`; default `claude_login`), `HERMIT_DEFAULT_FEATURES` (options a new organisation starts with: a comma list of `analysis, upload, live, stage, escalation, toxic, deescalation, patternmap, results, predictive, tension, decipher, chat, teach`; empty = all on; the owner page can save another default), `HERMIT_DEFAULT_LIMITS` (`10,30,200` analyses per 7, 30 and 365 days; an empty part is unlimited), `HERMIT_APP_FILE`, `HERMIT_STATUS_TTL` (3600).
- **States:** `trial` (before the trial end), `active` (before the paid-until date), `locked` (suspended, trial ended or payment period ended). A locked licence stops new analysis in the app; nothing is deleted. Recording a payment or extending the trial opens it again at the app's next check.
- **The page** `/licences.html` (owner only; link in the dashboard header): organisations with state, time left, use against the caps, balance and next charge; edit dates, caps, price and pay note; suspend; record a charge, a fee or a payment (a payment can extend the paid time); make an activation code; approve or deny access requests; revoke a device; the events list (sign-ups, requests, locks, payments); the self sign-up switch. Every money or destructive action asks first.
- **Money is manual.** The ledger is append only (database triggers). A mistake is corrected by a new opposite entry. There is no payment provider.
- **Notices:** a sign-up from the app, an access request and a lock send a mail to `HERMIT_MASTER_EMAIL` (the outbox in Teach when no SMTP host is set) and add a row to the events list.
- **New organisations** (`manage.py add-org`) start with a default trial licence. `python3 manage.py license-code ORG_ID [USES]` prints an activation code.
- **Strict install:** `bash publish_app.sh` copies `hermit-app/index.html` to `HERMIT_APP_FILE`; `GET /api/license/app` serves it only to a device with a valid, not locked licence.
- **Tests:** `python3 -m unittest tests.test_license`.

### Setup gate and the reader the Master assigns
Contract: `docs/SETUP_GATE_API.md`. A website request gets nothing until you have chosen the reader, the functions, the caps and the fees.
- **Approve** in the requests list opens a setup dialog (reader, trial days, caps per 7/30/365 days, price and period, how to pay, the 14 functions). "Approve and send the code" asks first, names the address, then makes the organisation (trial from now), makes the code and mails it with a short summary of what was set up. "Approve, set up later" makes the organisation **held**: no trial dates, no code, no mail; the person still sees "waiting"; the request shows "waiting for setup" and the organisation is listed under **Waiting for setup**, where "Set up" opens the same dialog and releases it (`POST /api/license/admin/setup/confirm`). Denying a held request removes the waiting organisation.
- **Readers** (one per organisation, from a fixed list): `claude_login` (default while testing), `engine`, `engine_claude`. `HERMIT_DEFAULT_ENGINE` sets the start value; the owner page can save another default for new organisations. The reader is also in each organisation's edit panel (`admin/set` with `engine`) and in the licence status the app reads (`engine`).
- **Old databases** gain `engine` (`claude_login`) and `setup` (`ready`) on first use; nothing else changes. The in-app sign-up is unchanged (master defaults at once, you get a notice).
- **API note:** `requests/decide` with `approve` and no `setup` holds the request; send `"setup": {}` to release with the master defaults. Approving into an existing, already set-up organisation without `setup` still releases a code as before.
- **Tests:** `python3 -m unittest tests.test_setup_gate`.

### Request form options, price list, and what a customer never reads
Contract: `docs/REQUEST_OPTIONS_API.md`.
- **Price list** (owner page, "Price list" card): the options a person can ask for (every function of the product except the owner's own "sharing chats" switch; on the Hermit list also the Felixa Phantom product row), one list per product, each with Offered on the form, a price and a period (per month, per year, one time). **No price is built in: a fresh master has none and every option reads "Included".** New analysis is part of every plan and has no price. One currency for the list (`EUR` until you change it). Saving asks first and says the list is public. API: `GET`/`POST /api/license/admin/options` (owner only, audited as `lic.options`).
- **Public list for the forms:** `GET /api/license/options` (no sign-in, CORS and a per-address limit like the request route): only the offered options with label, one-line description, `included` and the price. Nothing in it names a reader, a model or an internal note.
- **A request carries the choice:** `POST /api/license/request` takes an optional `options` list of option keys (no duplicates, only offered keys, `analysis` ignored, otherwise 400). The owner list shows what was asked and the price-list total. The "Hermit access request" notice to you lists it too.
- **Approve** opens the setup dialog with the functions the person chose ticked (plus New analysis); the price is not filled in, the total is a hint next to it. A request that ticks the Felixa Phantom row shows a note in the dialog, not a switch.
- **What a customer reads:** the approval mail has the code, the link (`HERMIT_APP_LINK`), the functions, the caps, the trial and the price, then a reply line and a sign-off. It never names the reader, never says how charges are made, and has no internal heading. `GET /api/license/config` has no internal sentence either.
- **Old databases** gain `lic_requests.options` (`[]`) on first use.
- **Tests:** `python3 -m unittest tests.test_request_options`.

### Felixa Phantom on this Master (product dimension)
Contracts: `docs/PHANTOM_LICENSING.md`, `docs/REQUEST_OPTIONS_API.md`. Every organisation and every request belongs to a product, `hermit` or `phantom` (`config.PRODUCTS`); a code opens only its own product. Phantom is **not** a switch of a Hermit organisation.
- **Options and price list are per product.** Each product has its own catalogue (its feature keys without `teach`) and its own price list, saved under `options_catalog` (Hermit) and `options_catalog:phantom`. `GET /api/license/options?product=phantom` (default hermit, unknown 400) is the public list; `GET` and `POST /api/license/admin/options` take `product`. On the Hermit list Felixa Phantom is a **product row**: it has a price like any option, but ticking it is only a note for you (it has its own request page and licence).
- **A request's `options` are checked against the catalogue of that request's product.** The owner list, the owner notice and the price hint use that product's list.
- **Owner page:** request, waiting and organisation rows show the product; the setup dialog, the organisation panel and the default editor use that product's switches and readers; the default editor and the Price list card have a product selector.
- **The approval mail** says "Your access to Felixa Phantom for ..." for Phantom. The link line comes from `HERMIT_APP_LINK` (Hermit) or `HERMIT_PHANTOM_APP_LINK` (Phantom); with none set there is no link line. No reader, no internal note.
- **Tests:** `python3 -m unittest tests.test_request_options tests.test_phantom_product tests.test_product_options`.


