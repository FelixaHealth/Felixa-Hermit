# Setup gate and the engine the Master assigns (addition to docs/LICENSE_API.md)

A person who asks for access on the website gets nothing until the Master has chosen **which reader** they use, **which functions** they get and **the caps and fees**. Only then is the access code released and mailed. Claude login is the default reader while Hermit is in testing.

## Rules
- Only for requests (route 6). The in-app trial sign-up (route 2) is unchanged: it gets the master defaults at once and the Master is notified as today.
- Nothing is released before the Master confirms: no organisation can be activated, no code exists, route 7 keeps answering `pending`.
- The Master assigns one reader per organisation, from a fixed list. The app enforces it on the device (same honest limit as the options: it keeps honest customers inside their plan, it is not a lock against someone who edits the app code).
- With the licence layer off, or an old master that sends no `engine`, the app behaves exactly as today.

## Readers (fixed list, key -> meaning)
| key | meaning |
|---|---|
| `claude_login` | the customer's own Claude login, inside claude.ai (the built-in reader `window.HermitReader`). **Default.** |
| `engine` | the Hermit engine only (word rules and the engine's AI reader, on a computer that runs it). The built-in Claude reader is not offered. |
| `engine_claude` | both: the Hermit engine, and the Claude login. |

Master settings: `HERMIT_DEFAULT_ENGINE` (one of the keys, default `claude_login`); the owner can save a different master default in the dashboard (`lic_settings`).

## Master (owner session; same auth/CSRF/audit rules as the other admin routes)
1. `licenses` gains `engine` (key above, default from the master default) and `setup` (`'ready'` | `'pending'`; old rows `ready`). Status (route 4 and every route that returns status fields) gains `"engine":"<key>"`. Overview rows (route 9) gain `"engine"` and `"setup"`.
2. `POST /api/license/admin/set` accepts `"engine"` (unknown key -> 400, audited like the other fields).
3. `POST /api/license/admin/requests/decide` with `"decision":"approve"` now takes the setup as well. Body adds an optional `"setup"` object: `{"engine","features":{...},"limits":{"week","month","year"},"trial_days","price_cents","price_period","currency","pay_note"}`.
   - With `setup` present: the organisation is created (or the named one updated) with those values, trial from now for `trial_days`, `setup` = `ready`; the activation code is made and mailed to the requester in the same call (as today). Answer includes `"released":true`.
   - With no `setup` (or `"hold":true`): the organisation is created with `setup` = `pending`, the master defaults, **no trial dates** (`trial_ends` null), **no code**, **no mail**; the request shows `reviewing` in the owner list; route 7 answers `pending`. Answer `"released":false`.
4. `POST /api/license/admin/setup/confirm` body `{"org_id","setup":{...as above...}}` for an organisation with `setup` = `pending` (409 otherwise, 404 unknown): applies the setup, starts the trial (`now + trial_days`, default `HERMIT_TRIAL_DAYS`), makes the code, mails it to the requester (the same mail as an approval, with a line saying which functions and reader were set), writes `setup` = `ready`, audits, adds an event `setup`. Answer `{"released":true,"code_sent":bool}`.
5. A pending organisation: `activate` with any code -> 404 (there is none); status of an existing token cannot occur. Overview shows state `setup` with reason `awaiting_setup`; it is not `locked` and not counted as trial.
6. Owner page: in the requests list, "Approve" opens a setup dialog (reader preselected `claude_login`, the 14 option switches with the master default, caps, trial days, price and period, pay note) with two buttons "Approve and send the code" and "Approve, set up later". A "Waiting for setup" list (organisations with `setup` = `pending`) has "Set up" opening the same dialog and confirming through route 4. Every send asks first and says who gets the mail. A reader dropdown also appears in each organisation's edit panel and in the master-default editor.

## App (`hermit-app/index.html`, the licence layer script)
- Reads `engine` from the status (missing = `claude_login`... see below) and keeps it with the stored status (works offline like the options).
- Missing `engine` in an old answer counts as "no limit" (everything as today), not as `claude_login`.
- `claude_login`: the built-in Claude reader works as today; nothing else changes.
- `engine`: the built-in Claude reader is not used. Choosing a chat while the page has no engine shows the plain message "Your plan reads chats with the Hermit engine. Open Hermit with its engine." and opens the engine screen; the "Read with my Claude login" choice in Add to Teach queue (when present) is hidden.
- `engine_claude`: both work.
- The Settings Licence block shows "Reader: Claude login" / "Hermit engine" / "Hermit engine and Claude login".
- The "Open Hermit in claude.ai" wording of the engine screen is adjusted when the plan is `engine` (it must not send the person to a reader their plan does not allow).
- The deciphering animations and the busy card are unchanged.

## Website page
No change to the form. While the request is reviewing, the page keeps saying "Waiting for the Felixa team". The mail text says what was set up.

## Tests
- Master: `owner-dashboard/tests/test_setup_gate.py`: approve with setup releases (code, mail, trial dates, engine, features, caps); approve without setup holds (no code, no mail, no trial, route 7 pending, overview state `setup`); confirm releases (mail content, trial from confirm time, events/audit); confirm on a ready org 409, unknown 404; activate on pending 404; engine in status and `admin/set` with 400 for an unknown key; master default; old rows `ready`/`claude_login`; the in-app sign-up unchanged; owner only, CSRF; whole suite passes with the licence layer off.
- App: `hermit-app/checks/engine_gate_check.js` (fake master): each reader key, missing key, offline reuse, messages, Settings line, Teach option hidden for `engine`.
- End to end by the lead: website form -> Master approves without setup (nothing released) -> confirm in the owner page -> code mail in the outbox -> activate on a device -> status carries engine/features/caps -> app obeys the engine.
