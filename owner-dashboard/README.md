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

## Felixa apps send numbers (header `X-Hermit-Key`)
- `POST /api/usage` `{org_id, workplace, service, calls, tokens_in, tokens_out, model}`; services: hermit_engine (primary), claude_login (testing), word_rules (backup), anthropic_api, openai_api, transcription, file_uploads. `claude_login` is the testing-only Claude login reader (switch `HERMIT_CLAUDE_LOGIN=1`; made-up chats only).
- `POST /api/stats` `{org_id, workplace, chats, low, medium, high, held, people}`

Prices: `pricing.json` (USD per 1M tokens, set `confirmed` to true once checked).

## Hermit Master (the owner screens)
The dashboard page is Hermit Master, with three tabs: **Master** (installs, downloads, active workplaces, runs, flags, AI cost, activity feed, versions and readers, organizations with last active, sign-ins and changes), **Price** and **Distribution** (how the app reaches a customer). Customers keep the plain organization view.

- **Anonymous pings from the app** (no sign-in, any origin): `POST /api/events` `{kind, install, channel, app_version}`. `kind` is `install`, `first_open`, `open` or `deciphier_download`; `install` is a random id the app keeps in its own browser (only a short hash is stored); `channel` is `web`, `desktop`, `phone` or `mac`. An install and a first open count once per id, an open once an hour. At most `HERMIT_EVENT_LIMIT` (default 60) a minute per address. The app sends them only when `<meta name="hermit-master" content="https://your-dashboard">` is set in `hermit-app/index.html` (empty by default: nothing is sent) and never when the browser says Do Not Track.
- **Versions and readers:** add `app_version`, `engine_version` and `reader` (`hermit_engine`, `claude_login`, `word_rules`) to `POST /api/stats` or `/api/usage`; a part left out keeps its last value. The dashboard's own chat reads report them too (`HERMIT_VERSION`, `HERMIT_ENGINE_VERSION`). `HERMIT_LATEST_VERSION` is the newest release: workplaces on another version show as behind.
- **Last active** per workplace and organization counts the latest numbers, usage, ping or version report.
- **Owner-only API:** `GET /api/activity?days=`, `/api/fleet`, `/api/audit?org=`, `/api/price?days=`; `POST /api/price` `{markup_pct, deciphier_cents, min_monthly_cents}`; `POST /api/purchases` `{org_id, qty}`. Sign-ins and every change are in the audit log.

## Price
- **One monthly fee that follows usage**, billed in arrears. The AI cost passes through at the engine's list price (`pricing.json`, 15 engines: Anthropic, OpenAI, Google, Mistral, DeepSeek, xAI). **No margin is added by default**: both markups are 0. You can set a markup and a fee per 1,000 messages read.
- **Live and Reports are priced apart.** Live is a chat read as it happens; Reports are finished chats and files. Send `"mode": "live"` (default `"report"`) with `POST /api/stats` and `/api/usage`. Each line has its own markup (`live_markup_pct`, `report_markup_pct`) and its own fee per 1,000 messages (`live_per_1k_cents`, `report_per_1k_cents`). The Price tab shows both for every organization.
- Word rules and Ollama on the customer's machine have no AI cost. Trial organizations are not billed. An Active organization that ran something pays at least `min_monthly_cents` (default 0).
- **Deciphier:** one time and optional, `deciphier_cents` (default 1599, that is $15.99). The owner records each purchase on the Price tab.
- **Not built:** collecting payment and sending invoices. The new engines' prices come from the app's Usage page and are estimates until `"confirmed"` is set to true in `pricing.json`.

## Ollama always works
Ollama is the reader that learns from the Teach answers, so Hermit keeps it running:
- The Master tab shows whether Ollama answers and has the model (`HERMIT_OLLAMA_MODEL`, default `qwen2.5:14b`), with plain advice and a **Fix Ollama** button. `GET /api/ollama`, `POST /api/ollama/fix` (owner only; the fix is in the audit log).
- On the machine the dashboard runs on, a watchdog checks every minute. If Ollama is installed but silent it starts `ollama serve`, and if the model is missing it runs `ollama pull`. Each step at most once every 2 minutes. Switch it off with `HERMIT_OLLAMA_WATCHDOG=0` when Ollama runs on another machine (it can only be restarted there).
- `deploy/docker-compose.yml` now defaults to `HERMIT_READER=ollama`: Ollama reads, and when it is down nothing is read and Master says so, instead of falling back to word rules and teaching nothing. It also has an optional `ollama` service (`--profile local-ollama`). The compose changes are not tried here.

## Tests
`python3 -m unittest tests.test_hermit tests.test_master` (or `python -m pytest -q tests`)

## Teach (train Ollama from your answers)
`/teach.html` shows one chat at a time with the marks of two readers (for example Ollama and Claude). A teacher answers two blocks: T, I, E, then Toxic and High Risk. Each answer is saved at once.

- **Who may teach:** the owner and the teachers the owner invites (Teach page, Owner tools, Invite). A teacher gets a one-time link that sets a password and an authenticator key, the same sign-in as every account. A teacher sees nothing else in the dashboard.
- **Where the data lives:** `teach.db` next to `hermit.db`. It holds chat text, so it is a separate file and `hermit.db` keeps its promise of numbers only. Real chats are stored only with the consent flag and with people masked as P1, P2.
- **Adding chats in the page (owner):** Teach, Owner tools, Add chats. Choose any file the engine's file reader takes (WhatsApp, Slack, Teams, Discord, Telegram, Instagram, Messenger, CSV, JSON, text, PDF, Word, Excel, web pages, mail, message databases, archives), tick the rights box, and leave the Claude box on or off. The dashboard sends the file to the engine, masks the people, cuts long chats into windows (60 messages, and at every pause of 3 hours), lets reader A (Ollama, else the word rules) and reader B (Claude when the box is on, else the word rules) mark each window, and queues every difference plus 10% of the agreed windows. The original file is not kept.
- **Loading chats from the command line:** `python3 ../accuracy/teach_queue.py --chats CHATS.json --a READING_A.json --b READING_B.json --url http://127.0.0.1:8810 --key $HERMIT_INGEST_KEY` (see the top of that file). The queue holds every chat where the two readers differ plus a fixed 10% of the chats where they agree. About one in five items is held out of training and is used only to check the result.
- **Training:** on the Mac. Owner tools has two download links (training file, held-out file). `../accuracy/train_on_mac/README.md` has the steps.


## Environment Setup (optional add-on)

Off for every organization. The owner turns it on per organization in the Price tab (`POST /api/addons`, audited). The app asks `POST /api/addoncheck`, then `POST /api/environment/lookup` with `{org_id, workplace, name}` and `X-Hermit-Key`.

**Fee:** each setup is billed once at `environment_per_use_cents` (default 500, that is $5), whichever sources answer. Set it to 0 to include it free. Trial organizations are not billed. A name that fails validation is not billed.

**Free sources first:** Wikidata, then Wikipedia. A Wikidata match that is a human is refused, so people are never researched. Only when both find nothing and `HERMIT_BRAVE_KEY` is set does a paid Brave search run. Only the place name leaves the server.

**Sources each organization connects:** an admin of the organization (or the owner) adds a key in the organization panel, under Sources (`GET/POST /api/orgs/<id>/sources`, audited). YouTube takes an API key. Twitch and Reddit take `client id:secret`. Reddit access for commercial use needs the organization's own agreement with Reddit. Keys are stored in `hermit.db`, never shown again, and used only for that organization's lookups. Only aggregated text comes back, with no author names or handles: YouTube channel description and comment text, Twitch category counts, languages and tags (no chat, no channel names), Reddit community description and top post titles. A source that fails reports an error and never shows its key.

## Keys at rest

Provider keys and the keys organizations connect are encrypted in `hermit.db` (`vault.py`, standard library only: HMAC-SHA256 counter-mode keystream, random nonce, HMAC tag; a changed value is refused). The master key is `HERMIT_VAULT_KEY` or `vault.key` beside the database (mode 600). Keep the database and that key in separate backups. If the key is lost, the stored keys cannot be read and must be added again. Keys saved before this change are encrypted the next time the database opens.

## Models (fine-tuned readers from the owner's Mac)

The Mac and the app server are different machines, so the Mac reports to the dashboard (`X-Hermit-Key`, the same key as the usage numbers). `POST /api/models` `{"entry": {...}}` stores one training run (version, date, gate, status, counts, report numbers, hashes; numbers and short names only, unknown or long fields are refused). The same version with the same `content_sha256` is a no-op; a re-sent version with new content updates it. `POST /api/models/active` `{"version","ollama_model","date"}` marks the live model; a version that is unknown or whose gate is not `pass` is refused with 400. The engine connector asks Ollama for the live model's name on every call, so a swap or a rollback needs no restart. With no live model it uses `HERMIT_OLLAMA_MODEL`. The watchdog does not try to pull a live model: it was made on the Mac. The owner sees the runs on the Models tab (`GET /api/models`). Field list: `docs/MODELS_API_CONTRACT.md` on branch `finetune-integration`.

## Pilot controls (owner)

Create an organization in Hermit Master (New organization: name, region, Trial or Active). A Trial ends 28 days after it starts. In the organization panel, Plan and limits sets the status (Trial, Active, Paused), the trial end date, a monthly cost cap in dollars (0 = none) and whether masked examples may be kept for teaching (off by default). `POST /api/orgs`, `POST /api/orgs/<id>/limits`, both owner only and audited.
- **Paused or an ended trial:** sign-in is refused for its members, open sessions lose access on the next request, and numbers, chat reads, Environment lookups and add-on checks are refused (403). The owner always has access. Setting the status back to Active reopens everything at once.
- **Cap:** when the last 30 days of billed usage (AI cost plus fees, Live and Reports) reach the cap, new chat reads and Environment lookups are refused (403). Numbers that were already earned are still recorded.
- **Teaching consent:** `store.teaching_consent(org_id)` is true only when the owner switched it on and the organization is open. The Teach pipeline must ask it before it keeps any example.

## Onboarding checklist

Each organization has a seven-step checklist, worked out from what Hermit already knows: organization created, admin invited, admin signed in, first workplace added, app connected (the app reached Hermit Master), first chat read, switched to Active. The owner sees `n/7` in the Setup column of the organizations table (hover for the next step), and the organization panel shows the list under Getting started (owner and admin). Environment searches alone do not count as a first read. `GET /api/orgs/<id>/onboarding` (owner and admin); `setup` is added to each organization in `/api/overview` for the owner. Code: `onboarding.py`.

## E-mail (invitations and reminders)

Off until SMTP is set: `HERMIT_SMTP_HOST`, `HERMIT_SMTP_PORT` (587 with STARTTLS; 465 uses SSL), `HERMIT_SMTP_USER`, `HERMIT_SMTP_PASSWORD`, `HERMIT_MAIL_FROM`, and `HERMIT_PUBLIC_URL` (must start with `https://`; the links use it). With it on, inviting a person e-mails the one-time link (the link still comes back on screen, and the audit log records `mail.invite`). The owner can press Send reminder in the Getting started list: it e-mails the organization's admins the next step, at most once a day per organization (`mail.remind`). `python3 manage.py remind` does the same for every organization older than 3 days that is not finished, has an admin and had no reminder in 7 days; run it once a day from cron. A mail holds the organization name, a link and one sentence: no chat text and no numbers about people. Code: `mailer.py`, `onboarding.remind`.

## Gateway for the Hermit app

`gateway.py`. Set `HERMIT_APP_HOST` (the app's host name) and the dashboard answers requests for that name as the app's gateway; every other host name is Hermit Master. `HERMIT_APP_URL` is only shown to owners and admins. Each organization has an access code (`store.app_code`, shown in the organization panel under App access, `GET/POST /api/orgs/<id>/appaccess`, audited; a new code signs the old one out). A visitor types it on `/login.html`, gets a cookie (`hg_session`, 30 days, HttpOnly, Secure when `HERMIT_SECURE=1`) and the gateway forwards allowed requests to the engine (`HERMIT_ENGINE_URL`). Allowed: the app's files, `GET /api/options`, `POST /api/upload`, `POST /api/analyse`, `GET /api/jobs/<id>`, `GET /api/uploads/<id>/messages`, `DELETE /api/uploads/<id>`, `POST /api/sources/upload`, `GET /api/sources` (own only), `POST /api/sources/<id>/analyse`, `DELETE /api/sources/<id>` and `GET /api/sources/<id>/segments`, `PUT /api/sources/<id>/speakers` (own only). Everything else is 403. `POST /api/analyse` always carries the owner's reader. A finished job is counted once for its organization with `engine_connector.numbers_from_result` and `record_numbers`. Pause, an ended trial and the cap are checked on every request. The manifest, `sw.js` and icons are open so the app can be installed.
