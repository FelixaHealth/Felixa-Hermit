# Licences: the contract between the Hermit app and the Hermit master

The Hermit **master** is the owner dashboard (`owner-dashboard/`). It decides who may use the app, how much, and until when. The app asks the master; it never decides by itself.
Both sides are built from this file. Change it only together. Style and mechanics follow `docs/CONTRIBUTE_API.md` (bearer tokens, CORS for allowed origins, per-address counters in memory, no message text anywhere).

## Rules that hold everywhere
- Everything is OFF until `HERMIT_LICENSE=1` (master) and a master address is set (app, same sources as contributions: meta `hermit-master`, `localStorage["hermit.master.url"]`, `?master=`). With it OFF every existing route, page and test behaves exactly as today.
- No chat text is ever sent to the licence routes. Only counts (analyses) and account details (organisation name, contact e-mail).
- Money is manual: the master records charges, fees and payments by hand. No payment provider.
- A licence that has ended **locks** the app: no new analysis, a clear screen says why and how to pay. Data is kept: nothing on the device is deleted, and the master keeps the organisation, the ledger and the audit trail. The app opens again as soon as a payment is recorded or the master extends the trial (the next status check).
- Every state change by the master and every sign-up from the app is written to the audit table; the master also gets a notice (e-mail through `mailer.py`, outbox mode when no SMTP) and a row in the dashboard list of events.

## Master settings (environment)
| Variable | Meaning | Default |
|---|---|---|
| `HERMIT_LICENSE` | `1` turns the licence routes on | off |
| `HERMIT_SELF_SIGNUP` | `1`: a customer may set up an organisation from the app (the master is notified). `0`: only the master creates organisations; the app can only activate with a code or request access | 1 |
| `HERMIT_DEFAULT_LIMITS` | default caps for a new organisation, `week,month,year` analyses, empty = unlimited | `10,30,200` |
| `HERMIT_APP_FILE` | path of the built app file the master serves to approved people (route 9) | `web/hermit-app.html` next to the server |
| `HERMIT_STATUS_TTL` | seconds the app may trust one answer without asking again | 3600 |

## Words
- **Organisation** = the existing `orgs` row (id, name, region, plan, status). **Licence** = one row per organisation with the dates, limits and price. **Install token** = what one device holds (43 chars, only its hash is stored); many devices can belong to one organisation.
- **State** (computed, never stored, returned by status):
  - `trial`: not suspended, no paid period, `now <= trial_ends`.
  - `active`: not suspended and `now <= paid_until`.
  - `locked`: suspended by the master, or the trial and the paid period are both over. `reason` is `suspended`, `trial_ended` or `payment_overdue`.
- **Use** = analyses (one chat read). Caps are rolling windows: 7 days, 30 days, 365 days. A cap of `null` is unlimited. A request that would pass a cap is refused with `reason` `limit_week`, `limit_month` or `limit_year`, and the state stays `trial` or `active`.

## Routes on the master (JSON; CORS for allowed origins; `OPTIONS` answered). `Authorization: Bearer <install token>` unless said.
1. `GET /api/license/config` (no auth) -> `{"enabled":true,"self_signup":bool,"trial_days":n,"terms_note":"..."}`. 404 when the licence is off. The app shows its licence screens only when this answers.
2. `POST /api/license/signup` (no auth; only when self sign-up is on, else 403 `{"error":"self_signup_off"}`) body `{"org_name","contact_email","contact_name","region":"EU"|"US","workplace":"..." (optional)}` -> `201 {"org_id","token","state":"trial","trial_ends"}`. Creates the organisation, one workplace, the licence (trial, default limits) and the first install token. Notices the master. Rate limit 5 per hour per address. 400 for a bad e-mail or empty name; 409 if the same e-mail already owns an organisation (the app then offers "I have a code").
3. `POST /api/license/activate` (no auth) body `{"code"}` -> `200 {"org_id","token","state",...}`. A code is made by the master for one organisation (route 12), 12 characters from an unambiguous alphabet, valid 14 days, usable up to 5 times (`max_uses`). 404 for an unknown or used-up code (same answer for both). Rate limit 10 per hour per address; after 10 wrong codes in an hour from one address, 429. The owner's own code, `HERMIT_OWNER_CODE` (set in the environment only, at least 4 characters, off when unset), is also accepted: it adds a device to the oldest organisation named Master (made when there is none), is never used up, and keeps that organisation's trial end at least a year ahead (a pause or a removal still locks it). The same hourly limit applies. When a refused code is not 12 characters long, the app adds "Activation codes have 12 letters and numbers." to its message.
4. `GET /api/license/status` -> `{"org_id","org_name","state","reason":null|"...","trial_ends":ts|null,"paid_until":ts|null,"limits":{"week":n|null,"month":n|null,"year":n|null},"used":{"week":n,"month":n,"year":n},"remaining":{"week":n|null,"month":n|null,"year":n|null},"message":"short plain text the app may show","pay_note":"how to pay (set by the master, plain text)","server_time":ts,"check_again_s":3600}`. 401 for an unknown or revoked token.
5. `POST /api/license/use` body `{"n":1..50,"ref":"<up to 40 chars, optional, makes the call idempotent>"}` -> `200 {"allowed":true, ...status fields}` after writing the use, or `402 {"allowed":false,"reason":"trial_ended"|"payment_overdue"|"suspended"|"limit_week"|"limit_month"|"limit_year", ...status fields}` writing nothing. The app calls this before it starts an analysis and does not start one on a 402.
6. `POST /api/license/request` (no auth) body `{"name","email","org_name","note":"optional, 300 chars"}` -> `201 {"request_id","poll_secret"}`. A person asks the master for access to install the app. Rate limit 5 per hour per address. Notices the master.
7. `GET /api/license/request/<request_id>?secret=<poll_secret>` (no auth) -> `{"status":"pending"|"approved"|"denied"}`; when approved, also `"code"` (an activation code, route 3). 404 for a wrong id or secret.
7b. `POST /api/license/notify` (no auth) body `{"email","topic":"optional, 200 chars"}` -> `200 {"ok":true}`. The Library's "Notify me": the sign-up for the newsletter. It is not an access request: no request row, no code, no options. Double opt-in: the address gets one confirm mail and is on the list only after it opens the link. The answer is the same for every address; a pending address gets the confirm mail again only after a day, a confirmed one gets nothing. Rate limit 5 per hour per address.
7c. `GET /api/license/newsletter/confirm?t=<token>` (no auth) -> a plain HTML page. Joins the list, sends the welcome mail (with the unsubscribe link) and the master's notice, once. `GET /api/license/newsletter/unsubscribe?t=<token>` leaves the list in one click. `GET /api/license/admin/newsletter` (owner) -> `{"count","unsubscribed","pending","subscribers":[{"email","ts","topic"}]}`, confirmed addresses only.
8. `GET /api/license/app` -> the app file (`text/html`) when the state is `trial` or `active`; `402` JSON like route 5 when locked; 404 when `HERMIT_APP_FILE` is missing. Sent with `Cache-Control: no-store`. This is how the strict install works (see "Strict install").
Owner only (signed-in owner session, the same check as `/api/teach/*`; CSRF rules as there). All answer `403` for others.
9. `GET /api/license/admin/overview` -> `{"orgs":[{"org_id","org_name","region","state","reason","trial_ends","paid_until","suspended":bool,"limits":{...},"used":{...},"price_cents","price_period":"month"|"year"|"once"|null,"currency","next_charge":ts|null,"balance_cents","installs":n,"last_seen":ts|null,"pay_note"}],"self_signup":bool,"events_unread":n}`.
10. `POST /api/license/admin/set` body `{"org_id", and any of: "trial_ends":ts|null, "extend_trial_days":n, "paid_until":ts|null, "suspended":bool, "limits":{"week","month","year"}, "price_cents", "price_period", "currency", "next_charge", "pay_note"}` -> the org row of route 9. Audited. A new organisation made by the master (`manage.py add-org`, the dashboard) gets a licence with the default trial and limits.
11. `POST /api/license/admin/ledger` body `{"org_id","kind":"charge"|"fee"|"payment","amount_cents":int>0,"label","extend_paid_days":n (payments only, optional),"set_next_charge":ts (optional)}` -> `{"entry_id","balance_cents","paid_until"}`. Balance = charges + fees - payments. A payment with `extend_paid_days` moves `paid_until` to `max(now, paid_until) + days`. The ledger is append only (DB triggers, like the consent log); a mistake is corrected by a new opposite entry. `GET /api/license/admin/ledger?org_id=` lists it.
12. `POST /api/license/admin/code` body `{"org_id","max_uses":1..20 (default 5)}` -> `{"code","expires"}`. `GET /api/license/admin/requests` -> pending and decided access requests. `POST /api/license/admin/requests/decide` body `{"request_id","decision":"approve"|"deny","org_id":"existing org (optional)","org_name":"new org (optional)"}`: approve with no org creates one from the request (trial, default limits); the master then sees the code in the answer and the requester gets it from route 7 (and by e-mail through the mailer).
13. `GET /api/license/admin/events` -> `{"events":[{"id","ts","kind":"signup"|"request"|"activate"|"locked"|"unlocked"|"payment"|"set","org_id","text"}],"unread":n}`; `POST /api/license/admin/events/read`. `POST /api/license/admin/settings` body `{"self_signup":bool}` (a switch saved in the database; the environment value is only the default).
14. `POST /api/license/admin/revoke-install` body `{"org_id","token_prefix"}` revokes one device. Revoked tokens get 401.

The dashboard page `licences.html` (owner only) uses routes 9 to 14: a table of organisations with state, days left, use against the caps, balance and a colour for due or overdue; per-organisation edit (dates, caps, price, pay note, suspend), record charge, fee or payment, make a code, the access requests with Approve and Deny, the events list, and the self sign-up switch. Every destructive or money action asks first.

## The app (`hermit-app/index.html`)
- The licence layer is OFF unless the master answers route 1. Then:
  - **No token yet** -> a setup window (cannot be dismissed into the app) with three ways in: "Start a free trial" (route 2: organisation name, your name, e-mail, region; the workspace name already typed in the setup wizard is used as the default), "I have a code" (route 3), "Ask for access" (route 6, then it waits and polls route 7 and fills the code in when approved).
  - **Token** -> status is read at start and every `check_again_s` seconds (route 4) and kept in `localStorage["hermit.license"]` `{master, org_id, token, status, checked}`. If the master cannot be reached, the last answer is trusted for 72 hours, after that the app shows "Cannot check the licence" with a Retry button and blocks new analysis (existing results stay readable until then, see Locked).
  - **Before every analysis** (local run, engine run, Pattern Map, the setup wizard run) the app calls route 5; on 402 it does not start and shows the reason in plain words.
  - **Locked** (state `locked`) -> a full-window screen: why (trial ended, payment overdue or suspended), the master's `pay_note`, "I have paid, check again" and "Use a different code". Nothing is deleted. The rest of the app is not reachable while locked.
  - **Settings** -> "Licence": organisation, state, days left, three bars (week, month, year: used of cap), "Check now", "Leave this organisation" (forgets the token on this device, confirm first).
  - **Self sign-up from the setup wizard**: when the licence layer is on and there is no token, finishing "Set up your workspace" runs route 2 with the workspace name (the person confirms the e-mail first). The master is notified by route 2 itself.
- Plain language, phone width, keyboard use, no new external addresses except the master. The deciphering animations are unchanged. Every Save, Remove or Leave asks first.

## Strict install (only approved people get the app code)
- `make_site.sh --strict` builds a **loader site**: `index.html` (small loader page with the Hermit logo, the same request/code screens as above), `sw.js`, `manifest.webmanifest`, icons. It does NOT contain the app. The full app file is served only by route 8.
- Loader flow: no token -> setup choices (route 6 request / route 3 code / route 2 trial). With a token and a licence that is `trial` or `active` -> fetch route 8, store the bytes in Cache Storage under `app.html`, then go to `app.html`. The service worker answers `app.html` from that cache only (never from the network, never from the host). Next starts use the cache; the loader checks route 4 in the background and shows the locked screen instead of the app when locked. Updates: when status carries a new `app_version` (the app file's sha256, added to route 4 when `HERMIT_APP_FILE` exists) the loader fetches route 8 again.
- The loader is installable as a normal app (manifest, icons, service worker). Before approval a browser can install only the loader, which holds no app code.
- `owner-dashboard/publish_app.sh` copies `hermit-app/index.html` to `HERMIT_APP_FILE`.

## Tests
- Master: `owner-dashboard/tests/test_license.py` (unittest, same style as `test_contribute.py`): every route above including the 401/402/403/404/409/429 answers, state computation at the boundaries (trial last second, paid last second), caps for the three windows, idempotent `ref`, append-only ledger, balance, code use counts, request/approve/deny, owner-only, CORS, audit rows, notice mails, and that with `HERMIT_LICENSE` unset every route answers 404 and `python3 -m unittest discover tests` still passes.
- App: a node/Playwright check that serves a fake master implementing the routes (state machine), and shows: no layer when route 1 is 404, setup window, trial sign-up, code activation, request then approval, locked screen, limit message, offline trust for 72 h, Settings bars, and that nothing changes when the layer is off.

## Notes from the build (master side)
Where the contract left room, the safest reading was taken:
- **Paid time wins over the trial.** If `paid_until` is in the future the state is `active` even when a trial end date is also still ahead. `locked` reason is `payment_overdue` when a paid date exists and has passed, otherwise `trial_ended`. Boundaries are inclusive (`now <= trial_ends`, `now <= paid_until`).
- **Use refused for a limit** answers `402` with `reason` set to `limit_week`/`limit_month`/`limit_year`; the status fields in the same answer keep `state` `trial` or `active` and the other fields as usual (so the answer's `reason` is the limit, not the state reason).
- **Rate limits count every try** (valid or not) per address and hour: signup 5, request 5, activate 10 (the 11th is 429). Counters are in memory, keyed by a salted hash of the address, like the contribution routes.
- **Owner routes** answer `401` when nobody is signed in (the server's existing rule for `/api/`) and `403` for a signed-in account that is not an owner. POSTs also need the same origin, as elsewhere.
- **Codes** are stored as a hash. The code of an approved access request is also kept in clear in `lic_requests.code` so route 7 can hand it to the person polling; route 7 and the owner's list stop showing it once the code is used up or expired.
- **Added routes:** `GET /api/license/admin/installs?org_id=` lists devices as `{token_prefix, label, created, last_seen, revoked}`; the prefix (first 10 hex characters of the token hash) is what `revoke-install` takes. A prefix that matches more than one device is 409.
- **Added status field:** `app_version` (sha256 of the app file) appears in route 4, and in the use/app answers, only when `HERMIT_APP_FILE` exists.
- **Signup** needs `region` (400 without `EU` or `US`). An organisation made from an approved access request gets region `EU` (the request has no region); the owner can change it in the database or recreate it.
- **Organisations that already existed** when the layer is switched on get a default trial licence the first time they are listed, activated or read, counted from that moment. Set their dates in `licences.html` before switching the layer on if that is not wanted.
- **Organisation status** (`orgs.status`) is kept in step with the licence: `Trial`, `Active` or `Paused` (locked), whenever the owner changes a licence or a payment is recorded, and when a status check sees a change.
- **Locked and unlocked events** are written the first time a status, use, app or overview read sees the state change (not at the second the date passes). The notice mail is sent for a lock only.
- **The ledger and the events** have no foreign key to `orgs`, so the trail survives if an organisation is ever deleted; the ledger also cannot be updated or deleted (triggers).
- **Not verified here:** real SMTP sending of the notices (outbox mode only), the routes behind the tunnel with `HERMIT_CLIENT_IP_HEADER`, and the owner page in Safari. The page was run in Chromium at 1280 and 390 width (payment, code, approve, with the confirmation dialogs).

- **Options (features), master side.** Stored as one JSON text column `licenses.features`. NULL, a missing key or damaged text all mean "on", so a database made before the options existed (the column is added at start with `ALTER TABLE`) and an old row give a customer every option. A new organisation gets the master default at creation; changing the default later never touches existing organisations. Saving a default changes only the keys given, starting from the default that applied before (the environment's when none was saved yet). `admin/set` writes and audits only keys whose value really changes (audit target `features (predictive off, upload on)`, in the same list as the other changed fields). A request with an unknown key, a value that is not true/false, or an empty/non-object `features` is 400 and changes nothing. `admin/settings` now takes `self_signup`, `default_features` or both (400 when neither). The signup answer (route 2) also carries `features`, so the app has them before its first status call. Switches that are off are returned unchanged while the licence is locked. The overview also lists `default_features` and `feature_keys`.

## Notes from the build (app and loader)
Where the contract left room, the app and the loader read it this way. If the master side reads it differently, change the code on one side and this note together.
- **Master unreachable at start.** The licence layer stays on when the master cannot be reached (no answer or a 5xx on route 1) **and this device already holds a token**: the last status is trusted for 72 hours, a locked last answer stays locked. With **no token** and an unreachable master the layer stays off, because the app cannot know whether the master is licensed at all; a 404 or `enabled` not true on route 1 always means off.
- **72 hours after the last good answer.** A "Cannot check the licence" window with a Retry button opens (it can be closed: existing results stay readable, as the contract says). New analyses are refused until a check works. A locked answer is different: that screen cannot be closed and covers the whole window.
- **Offline analyses.** While the last answer is under 72 hours old and not locked, an analysis may start without the master. Its `ref` is kept on the device (at most 50) and sent to route 5 at the next contact, so the master counts it exactly once (idempotent `ref`). Offline, the app subtracts its kept uses from the `remaining` it knows and refuses the call that would pass a cap.
- **Codes** are sent exactly as typed with all white space removed (no upper-casing, no dash removal). If the master stores codes in one case, it must match case-insensitively on its side.
- **Welcome window first.** On a first visit the licence windows wait until the Welcome window is gone, so the Welcome animation is never covered.
- **Set up your workspace wizard.** The first-run set-up window already starts the free-trial form with the workspace name from the sidebar (`#wp-name`). Because the app cannot be reached without a token, the wizard hook (Confirm on the last step opens the same form when there is still no token) only fires in the odd case that the set-up window is not open.
- **What counts as an analysis.** The wizard Run step (including "Start watching"; scheduling an event reads nothing and is not counted) and the Pattern Map "Analyse a chat" path (engine and built-in reader). Reading a file in Sources is not an analysis. A second click while route 5 is being asked is ignored, so one click is one use.
- **Locked while a set-up window is open.** The locked screen waits behind the set-up window and appears when it closes without a licence.
- **Loader.** `make_site.sh --strict` builds `index.html` (loader), `sw.js`, `manifest.webmanifest`, icons; `HERMIT_MASTER_URL` (an https address, or http for this computer) fills the loader's `hermit-master` meta tag. The loader keeps the app in Cache Storage `hermit-app-v1` under `app.html` and stores the master address in `localStorage["hermit.master.url"]` before it opens `app.html`, so the app finds the master and the same `hermit.license` token (same origin). `sw.js` answers `app.html` only from that cache (404 text when empty; never the network). The loader needs `app_version` in route 4 to know when to fetch again; if the master leaves it out, the loader keeps the copy it has until the cache is cleared.
- **Install icons and cache.** The loader's cache is `hermit-loader-v1`; the full-app service worker (`sw.js`) is unchanged.
- **Checks.** `node hermit-app/checks/license_check.js` (41 steps, the loader included) against a fake master that follows this file; `hermit-app/checks/mock_claude.js` stands in for the built-in reader.

**Options (features), app side**
- Enforcement is a class `lc-off` (display none) on menu items, on a group when every item in it is off, and on a few controls; the controls that appear later (wizard chips, the source tabs and cards, the Pattern Map drop box) are hidden by one generated style rule, so they stay hidden when the wizard redraws. Controls are hidden, not disabled with a tooltip, except the Pattern Map upload box, which is replaced by a note with the plan message.
- Page keys: `flow`/`source` = analysis; `radar`/`moderation` = live; `hermit`, `profiles`, `man-chart` = stage; `fem`, `traction`, `patterns`, `man-fem`, `escmodel` = escalation; `tem`, `temtrac`, `hr`, `man-tem`, `man-hr` = toxic (High Risk lives with Toxic); `dem`, `demtrac`, `man-dem` = deescalation; `pmap`, `man-map` = patternmap; `results`, `flags`, `insights` = results (the Flags tab belongs to Results); `deciphier` = decipher; `man-chat` = chat. `man-run`, `bpt` (Behaviour Patterns) and the Environment pages are not gated.
- `show()` is wrapped once the layer is on: a refused page does not open and a short alert (`This option is not part of your plan. Ask the Hermit master.`) shows for six seconds. When the open page becomes off (status change), the app goes to `overview`, the first page of the menu.
- Wizard analysis chips follow the keys: Escalation chip = escalation, Toxic chip and the High Risk switch = toxic, De-escalation chip = deescalation, Predictive chip = predictive, the tension switch = tension. The predictive forecast block on the results page = predictive. Felixa Chat button and panel = chat.
- Upload off: the Pattern Map drop box, the wizard file zone, the Upload tab and its text and voice cards are hidden, and a chosen or dropped file is refused at the first listener (`change` on a file input inside the wizard or the Pattern Map, any `drop` that carries files), so no analysis starts and the master is not asked for a use. The pmGo entry also checks it.
- Live off: the Live tab and the API, Discord and Twitch live cards in the wizard, the Radar and the Live group; when the Live tab was the open one, the first remaining tab is opened.
- Teach off: the first-run "Help improve Hermit?" window is not opened and the share card and the Teach panel stay hidden (two small guards in the contribute script).
- Features come from the stored status and apply offline for as long as the status is stored (not only 72 hours): the stricter reading, so a customer cannot get an option back by going offline. A key missing from an answer, or an answer with no `features`, counts as on.
- Not verified: the options in the strict loader (it opens the same app file, which applies them after its own status check).

## Options (features) the Master approves
The Master decides, per organisation, which parts of the app a customer may use. Off by default for nothing: a new organisation gets the master default (`HERMIT_DEFAULT_FEATURES`, comma list of keys, default = all keys on). Keys (fixed list, lower case):

| key | what it covers in the app |
|---|---|
| `analysis` | the New analysis wizard (Analysis group) |
| `upload` | choosing or dropping chat files, screenshots and pasted text, in the wizard and in the Pattern Map |
| `live` | the Live group (Radar) and live sources (in-page chats, an engine) |
| `stage` | the Hermit stage chart and Profiles |
| `escalation` | Escalation (FEM): stage chart, traction, the Escalation model page and its manual |
| `toxic` | Toxic (TEM): stage chart, traction and its manual |
| `deescalation` | De-escalation (DEM): stage chart, traction and its manual |
| `patternmap` | the Pattern Map and its flags |
| `results` | Results overview and Insights |
| `predictive` | the predictive forecast (the Bayesian forecast and anything that shows a predicted risk) |
| `tension` | the tension layer switch and its signals |
| `decipher` | the Deciphier page and its manual |
| `chat` | Felixa Chat |
| `teach` | sharing a chat for training (the contribute layer) and the Teach panel |

Master:
- Status (route 4), and every route that returns status fields, gains `"features": {"<key>": true|false, ... all keys ...}`. A key missing from an old answer counts as true in the app (so an old master changes nothing).
- `POST /api/license/admin/set` accepts `"features": {"<key>": bool, ...}` (only the keys given change; unknown keys are 400). The org row of route 9 carries `"features"` (all keys). Audited, with the keys changed in the audit text. Locked organisations keep their stored features.
- New environment setting `HERMIT_DEFAULT_FEATURES` (keys, comma separated; empty or unset = all). A master-wide default can also be saved from the dashboard (`POST /api/license/admin/settings` body `{"default_features": {...}}`, stored in `lic_settings`; the environment is only the first default).
- The owner page shows a column of switches per organisation (a compact list of the 14 keys with a short label, "all on / all off" shortcuts, a confirm before saving, a notice when a switched-off option is one the customer uses).

App:
- When the licence layer is on, an option that is off is **not offered**: its menu item and its group header entry are hidden, and the page cannot be opened by `show()`, a link or the keyboard (the person sees a short plain message "This option is not part of your plan. Ask the Hermit master." with no way to pass). Controls inside other pages that belong to an off option (the upload drop box for `upload`, the predictive forecast for `predictive`, the tension switch for `tension`, the share card for `teach`, Felixa Chat) are hidden or disabled with that message as their tooltip. A group with every item hidden is hidden too.
- Features are read with the status (same polling) and applied at once, also when the status changes while the app is open. Offline, the last answer's features apply (72 hours, as the status does).
- The Settings "Licence" block lists what the plan includes (a short list of the options that are on and, greyed, those that are off).
- With the layer off, or an answer without `features`, everything is available exactly as today.
- Honest limit, to be written in the docs: this is enforced in the app on the device. It keeps honest customers inside their plan and makes the Master's decision visible; it is not a lock against someone who edits the app code on their own device.

Tests: master tests for the new fields and the default; the app check gains steps for every key group (item hidden, page refused, control hidden), live change while open, offline reuse, and old answer without `features`; the real end-to-end run gains: Master switches `predictive` and `upload` off, the open app loses them within the next status check.

## Keys kept in Master

YouTube, Reddit and Twitch keys live in Master, once per organisation (table `org_sources`, encrypted). The app never asks a person to paste one.

| Call | Who | Answer |
|---|---|---|
| `GET /api/license/keys` (or `/api/gate/keys` on the Hermit page) | install token / signed-in member | `{services: {youtube: "ready"\|"approved"\|"requested"\|"denied"\|"none", ...}}` |
| `POST .../keys/request` `{source, note?}` | same | Master e-mails the owner; `{state: "requested"}`. A second ask for the same key sends no second mail. |
| `GET .../keys/<source>` | same | `{key}` when the key is in place and the organisation may use the app, else 404. |
| `GET /api/keys/admin`, `POST /api/keys/admin/decide` `{id, action: approve\|deny}`, `POST /api/keys/admin/set` `{org_id, source, secret \| remove}` | owner (Master, Keys page) | Adding a key closes the open requests and e-mails the people who asked. |

The app passes a fetched key to the engine for that session only (memory), then reads.

## People of an organisation (routes 15 to 23, Felixa Phantom and the Hermit app without a gateway)

A person has one account in the Master, the same one the Hermit app uses: e-mail, password and the 6-digit passcode of an authenticator app. These routes let the Felixa Phantom app sign people in and keep its Members list; the app's own server calls them and keeps nothing about people. The Hermit app's Members page uses them too, in a copy that has no gateway of its own (the door at `www.felixahealth.com/hermit/app/`, an installed copy): there the page calls routes 19 to 23 from the browser with the token of the device (CORS as above) and reads and saves the same people the gateway page (`/api/gate/members` on the app's own address) does. The public routes take `"product":"phantom"` or `"product":"hermit"` in the body (400 `bad_product` for anything else), and a token answers for the product of its own organisation. An invitation opens only for the product of its organisation. Errors are `{"error":"plain words","code":"key"}`. The code is `owner-dashboard/lic_members.py`, reached from `licensing.get` and `licensing.post`, so it is off until `HERMIT_LICENSE=1`.

Public (no token; CORS as above):
15. `POST /api/license/member/signin` body `{"product","email","password"}` -> `200 {"step":"code","ticket"}` (the ticket is good for 5 minutes, only for this product and only for the passcode route below), or, when the account has no passcode (`HERMIT_NO_2FA`), **or the product is `phantom`** (Phantom people sign in with e-mail and password only; the passcode is given once, when the account is made, and `HERMIT_PHANTOM_SIGNIN_CODE=1` brings the step back), the answer of route 16 at once. 401 `bad_login` (the same answer for a wrong password and an unknown address). 429 `slow_down`.
16. `POST /api/license/member/signin/code` body `{"product","ticket","code"}` -> `200 {"token", ...the status fields of route 4, "you":{"email","name","role":"Admin"|"Collaborator"|"Guest"}}`: an install token bound to the person, for the **first Phantom organisation they belong to** (lowest id). An organisation that is locked still answers, with its state, so the app can show the reason. 401 `bad_passcode`, 401 `again` (the ticket is not good any more), 403 `no_org` (they belong to no Phantom organisation), 429 `slow_down`. A passcode works once.
17. `POST /api/license/member/invitation` body `{"product","token"}` -> `200 {"email","organization","min_password","passcode":bool}`. 404 `gone` for a wrong, used, expired or replaced link, and for the link of an organisation of the other product.
18. `POST /api/license/member/accept` body `{"product","token","password"}` -> `200 {"ok":true,"email","organization"}` plus `"secret"` and `"uri"` (an `otpauth://` address, issuer "Felixa Phantom") for the authenticator app, unless the Master runs without passcodes. 400 `short_password`, 404 `gone`, 409 `has_account`.

Install token (`Authorization: Bearer`), for a device of an organisation that is not locked (403 `locked` otherwise, 401 `again` for a token that is not valid). Everybody with a token may read the list. Changing it is for an admin and for a device that was opened with a licence code or the owner's code:
19. `GET /api/license/members` -> `{"members":[{"email","name","role","envs","status":"active"|"invited","added","last_active","expires"}],"can_manage":bool,"can_admin":bool,"you":email|null,"passcode":bool}`.
20. `POST /api/license/members` body `{"name","email","role":"Admin"|"Collaborator"|"Guest","envs"}` -> `{"hours":72,"passcode":bool,"member":{...},"existing":bool,"token":"..."|null}`. `envs` is for the Hermit app: `"all"` or a list of 1 to 50 environment ids (an Admin always has all); a Phantom organisation has no environments and ignores it. A new address gets an invitation (`token`, good for 72 hours; the app builds its own link from it, and an older one to the same address stops working: Phantom's own join page, and for the Hermit app Master's `accept.html?token=...&app=hermit`, which ends at the Hermit sign-in). An address that already has an account is added at once (`existing: true`, no token). 400 `bad_email`, `bad_name`, `bad_role`, `bad_envs`, `full` (200 people); 409 `already`.
21. `POST /api/license/members/update` body `{"email","role"?,"envs"?}` -> `{"member"}` (`envs` is the Hermit app's, as in route 20). 400 `nothing`, `bad_role`, `bad_envs`.
22. `POST /api/license/members/remove` body `{"email"}` -> `{"ok":true}`. The person's devices stop at once; their account goes too when it belongs to no other organisation.
23. `POST /api/license/members/invite` body `{"email"}` -> as route 20: a new link for somebody who has not accepted yet. 409 `joined` for somebody who has.

The rules are those of the Hermit Members page. An admin manages everybody. A device opened with a code (not signed in as a person: `"you":null`) adds Collaborators and Guests, never an Admin, never an address that already has an account (409 `has_account`), and cannot change, remove or re-invite an Admin (403 `admins_only`). Anybody else is refused (403 `admins_only`). An organisation keeps at least one admin (400 `bad`). The first admin comes from the Master's own invitation: the owner invites them to the organisation in Master, they choose a password and an authenticator there, then sign in to Phantom with the same details.

First login of a new trial (Hermit and Phantom): `POST /api/license/signup` with `"want_code":true` makes the organisation and answers `201 {"org_id","state","trial_ends","mailed":bool}` plus `"code"` (a single-use activation code) only when the Master cannot send mail; with mail set up the code goes to the contact's address, which also shows the address is theirs. No token is returned: the app activates with the code (route 5).
24. `POST /api/license/member/setup` (install token) body `{"product":"hermit"|"phantom","password"}` -> `200 {"ok":true,"email"}`: makes the login of the organisation's contact e-mail (admin, no authenticator) and binds this device to it. Only for a device with no person yet in an organisation with nobody yet; 409 `not_first` or `has_account`, 400 `short_password`, 401 `again`. Sign-in (15), forgot password, the first login and the Members list serve both products.
Trial reminders: Master mails the contact once when 3 days or fewer are left and once after the trial has ended (`licensing.send_trial_reminders`, every 6 hours, needs the mail settings).

A device token made by a sign-in carries the person (`lic_installs.member`). It stops being valid the moment that person is no longer a member of the organisation, on this page or on any other. Limits: 5 wrong passwords or 5 wrong passcodes lock that account for 15 minutes; 40 wrong tries from anywhere in 10 minutes pause every sign-in for a few minutes; and a generous hourly count per calling address (the caller is the app's server, so these only stop a flood). Audit rows: `lic.member_signin`, `member.add`, `member.update`, `member.remove`, `member.invite`, `member.accept`; a device opened with a code is named `lic:<org_id>`.


## Plans (Manage Access)
- The setup object of the approval routes (`requests/decide`, `setup/confirm`) takes `"plan"`: `trial` (default; runs `trial_days`), `days30`, `days60`, `days90`, `months6`, `year` (billing: the first period is granted at approval, `paid_until` = now + period, `next_charge` the same day, no trial) or `once` (one time use: caps 1/1/1, valid 30 days, no next charge). A billing plan sets `price_period` to `month`, `days60`, `days90`, `months6` or `year`; `once` sets `once`. Anything else is 400.
- `POST /api/license/admin/set` takes the same `"plan"` (plus `"trial_days"` for `trial`) to change the plan of an existing organisation; it replaces the dates it had. `price_period` also accepts `days60`, `days90` and `months6`. The public price list keeps `month`, `year` and `once`.
- Payments are still recorded by hand in the ledger; nothing is charged automatically.
- Master pages: the menu entry "Manage Access" lists organisations as cards; each opens the folder "Manage Access" on its organisation page (`organization.html?org=ID#access`). Mail links `licences.html?org=ID` go to that folder.

## Workplace (what Master knows about an organisation's workplaces)
Labels and numbers only, never chat text. An organisation can have several workplaces (Phantom holds several per device); each is stored under an id in `lic_workplaces`. Keys of one workplace (all optional, text up to 200 characters, `goals` a list of at most 10): `environment`, `workplace_name`, `members`, `time_zone`, `area`, `channel`, `role`, `goals`. Unknown keys are 400.
- `POST /api/license/workplace` body `{"workplace_id": "...", "workplace": {...}}`, Bearer token of a device (as `use`). `workplace_id` is optional (1 to 40 letters, digits, `.`, `_`, `-`, `:`; left out it is `main`): use a stable id of the workplace on the device. The object replaces that workplace; an empty object removes it. At most 20 workplaces per organisation (400 beyond). Source is `app`. 401 for no or a revoked token.
- Owner: `GET /api/license/admin/workplace?org_id=ID` -> `{"org_id","product","fields":[{"key","label"}],"workplaces":[{"id","workplace":{...},"source":"app"|"owner","updated":ts}],"workplace":{...},"source","updated"}` (newest first; the last three keys are the newest workplace, for a reader that knows one). `POST /api/license/admin/workplace` body `{"org_id","workplace_id"?,"workplace":{...}}` writes or (empty) removes one by hand (source `owner`, audited as `lic.workplace`).
- Master page: the folder "Workplace" of each organisation lists every workplace, with Save, Remove and "+ Add a workplace".
