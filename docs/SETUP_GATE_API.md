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

## Notes from the build (Master)
- **Approve without `setup` holds, so the old API shape changed.** The four tests in `tests/test_license.py` that approve a request with no body setup would hold now; the test helper `decide` there sends `"setup": {}` for new organisations (one line changed, no test logic changed). `"setup": {}` is valid and releases with the master defaults. Approving *into an existing organisation that is already set up* (`org_id` given, no `setup`) still releases a code as before; `hold:true` with `org_id` is 400. `setup` together with `hold:true` is 400.
- Held request: the row stays `pending` in the database (route 7 answers `pending`); the owner list shows `status:"reviewing"` with `org_id`. The decide answer is `{"status":"reviewing","org_id","released":false}`. A second approve of it is 409 ("use set up").
- **Deny of a held request** deletes the waiting organisation (it has no device, code or use) and clears `org_id` on the request. Not in the contract; added so a rejected request leaves nothing in "Waiting for setup".
- `setup` fields left out keep what the organisation has now (a new one has the master defaults); `features:{}` keeps them. Unknown setup fields, a bad reader, `trial_days` outside 1..3650, a bad price, period, currency or note are 400 and create nothing. The confirm body must contain `setup` (an empty object is fine).
- Confirm with no address on file (an organisation without a request or contact e-mail): code is not mailed; the answer has `code_sent:false` and the `code` itself so the owner can pass it on.
- State `setup` is not stored; `last_state` is cleared on release so the change from `setup` to `trial` raises no lock/unlock event. A held organisation keeps `orgs.status` `Trial` (the dashboard enum has no waiting value).
- `admin/code` for a held organisation is 409. `admin/set` still works on it (reader, caps, features) but dates never release it.
- Overview also returns `default_engine`, `engine_keys`, `default_limits`, `trial_days` (the owner dialog uses them). `admin/settings` accepts `default_engine` (unknown 400, audited `lic.default_engine`). Signup answer gains `engine`.
- Mail: the approval mail keeps its subject and now ends with "What was set up for you" (reader, functions, caps, trial end, price). Events: `setup` when held and when released. Audit: `lic.request_hold`, `lic.setup_confirm`.

## Notes from the build (app)
- The switch is one property: `window.__builtinOk` is now a getter (true only when the platform's own Claude reader answered **and** the plan does not forbid it). Every existing place that asks `__builtinOk` / `HermitReader.available()` (Pattern Map upload, wizard Source and Run steps, screenshots, pasted text, Add to Teach) follows the plan with no per-place edits. `HermitLicense` gains `reader()` (key or `''` = no limit) and `claudeBlocked()`; `window.__planMsg()` returns the plain message while the plan is `engine` (else `''`).
- Missing **or unknown** `engine` key = no limit (as the contract says for missing; unknown values are treated the same so a newer master never locks an older app out).
- Reader `engine` + a page that really has an engine (`/api/options` answers): the engine path runs as always, no message. The message and the engine screen appear only when the page has no engine.
- The refusal happens **before** the master is asked (Pattern Map upload and the wizard Run step), so a refused try counts no use.
- Engine screen for `engine`: the title becomes "Open Hermit with its engine to read your chats", the claude.ai steps are hidden, the plain message is the first line, the Mac and phone engine steps stay. For other plans the original text returns at once (also when the plan changes while the page is open).
- Settings Licence shows a "Reader" row (Claude login / Hermit engine / Hermit engine and Claude login) only when the answer carries a known key.
- "Read with my Claude login" in Add to Teach queue is not on this branch (it is PR #95: `#pt-app-w`). The licence layer already hides `#pt-app-w` for the plan `engine` (generated CSS rule) and the Teach script's own `__builtinOk` test turns it off too; `engine_gate_check.js` tests this with a stand-in element. The existing "Also let Claude read the masked text" (`#pt-claude`, Claude through the Master) is a different path and is not touched.
- Not covered: a Source step already open when the plan changes keeps its upload zone until it is reopened (the Run step refuses anyway).
