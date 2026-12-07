# Engine in Settings for the verified Felixa owner, and the Danger zone

Contract for the work in progress. Master side: `owner-dashboard/`. App side: `hermit-app/index.html`. Each side builds against this file and writes deviations under "Notes from the build".

## What the owner asked
1. The analysis wizard's "Engine" step (the list of engines with prices, "Messages to read", the cost calculation) moves to **Settings** and only the **Felixa owner** can open it, and the owner must be **verified**.
2. **Settings gets a small Danger zone**: a person can delete the workplace; an **organisation can only be removed by the Master**, and a **request to remove it** is available in the Danger zone.

## Rules that already hold and must keep holding
- Licensed customers never see which reader or engine is used; no engine, model, provider or price appears anywhere a customer can see (neutral wording check). Customers never choose the engine; the Master assigns it by plan.
- Say "the Felixa team", never "the master".
- The owner's own unlicensed copy keeps working.

## 1. Engine in Settings, owner only, verified

### Owner proof (Master side)
The proof is a short-lived token the signed-in owner hands to the app, the same way the Teach page already receives chats (docs/TEACH_CLAUDE_API.md, `teach_from_app.js`: window opened by the app, `postMessage`, origin allow-list `HERMIT_APP_ORIGINS`).
- `POST /api/owner/unlock` (owner session cookie, CSRF like the other owner POSTs; same sign-in and 2FA rules as every owner route; 404 for non-owners) -> `200 {"token","expires"}`. The token is HMAC-signed with the Master secret, scope `engine`, valid 30 minutes, not stored on the Master; response `Cache-Control: no-store`. Audited as `owner.unlock`.
- `GET /api/owner/verify` with `Authorization: Bearer <token>` -> `200 {"owner":true,"expires":ts}`; 401 for a bad, expired or other-scope token. CORS only for `HERMIT_APP_ORIGINS`. Rate limit per address like the other public-ish routes.
- A Master page `owner-dashboard/web/unlock.html` + `unlock.js` (owner only, same gating as `licences.html`): the app opens `<master>/unlock.html#from-app`; the page tells the owner "Allow this Hermit page to change the engine for 30 minutes?" with Allow and Cancel, names the requesting origin, accepts the request only from `window.opener` and an origin in `HERMIT_APP_ORIGINS`, asks `POST /api/owner/unlock` on Allow and posts `{type:"hermit-owner-unlock", token, expires}` back to that origin only, then says it is done. On Cancel it posts `{type:"hermit-owner-unlock", cancelled:true}`.

### App side
- New **Settings > Engine** section (owner only). The existing engine chooser (Least expensive / Most balanced / Best, the engine list with provider, rating and prices, "Messages to read", "How is this calculated?") moves there unchanged in behaviour. Its choice is stored on this device (`hermit.engine`) and used by every run on this device.
- It is **locked until verified**: the section shows "Only the Felixa owner can change the engine." and a button "Unlock as owner". The button opens the Master's unlock page as above (needs a Master address: `?master=`, the `hermit-master` meta, `hermit.master.url` or the engine's `/api/contribute/config`). The token is kept **in memory only** (never in localStorage), is re-verified with `GET /api/owner/verify` before the chooser is shown and again before a change is saved, and the section locks again when it expires (a countdown or a plain "Unlocked until HH:MM").
- With no Master address known, the section stays locked and says "Open Hermit with the Felixa address to unlock." A licensed customer (HermitLicense.on()) never sees the Engine section at all (no heading, no menu entry, no hint).
- **Wizard:** the Engine step is removed for everyone (steps are numbered without it). A run uses, in this order: the plan's assigned reader for a licensed customer (as today); else the device's stored `hermit.engine` choice; else the preselected default ("Most balanced"). "Messages to read" stays where the Source step has it; the cost estimate lives only in Settings > Engine.
- A stored `hermit.engine` that no longer exists falls back to the default silently.

## 2. Danger zone (Settings, small, at the bottom, red border, plain words)
**Delete workplace** (local; any user of this device):
- Button "Delete workplace". A confirm dialog says what goes: this workplace's name, colour and icon, its environments, members, rules and policies, the uploaded manual pages and the results in this page; and what stays: the licence and the organisation, and that chats are never stored by the app. The person must type the workplace name to enable "Delete". It then clears `felixa.look`, `hermit.policies.v1`, `felixa.man.*` and resets the in-memory environments, members, results and runs to a blank workplace, and says "The workplace was deleted from this device."
- Nothing is sent to the Master. (The Master's own copy of the organisation's first workplace name, if any, is not touched; say so in the notes.)

**Remove organisation** (only the Master can do it; the person can ask):
- Shown only for a licensed organisation. Text: "Only the Felixa team can remove an organisation." Button "Request removal" opens a dialog with an optional note (300 characters) and "Send request". It sends `POST /api/license/removal-request` and then shows "Request sent on <date>. The Felixa team will get in touch." Once requested the button is replaced by that line (state comes from the status, below).
- Master: `POST /api/license/removal-request` (Bearer install token) body `{"note"?}` -> `200 {"requested":ts}`; idempotent (a second call keeps the first time and updates nothing), at most 3 per day per organisation. Stores `licenses.removal_requested` (INTEGER NULL, lazy migration) and `removal_note`. Adds event kind `removal` (`EVENT_KINDS`) and mails the owner ("Removal requested: <organisation>", with the note, never the customer's data). Status (route 4 and all status fields) gains `"removal_requested": ts|null`. 404 while the licence layer is off like the other routes. Locked or trial organisations can ask too.
- **Owner page:** the organisation row shows a "Removal requested" badge and the Events list shows the request; the organisation panel has a **Remove organisation** action that is the only way an organisation is removed: it asks for the organisation name to be typed, names what it does, then `POST /api/license/admin/remove-org {org_id, confirm_name}` (owner only, CSRF, audited `lic.remove`). It does a SOFT removal: all install tokens revoked, all activation codes deleted, the licence marked `removed` (status `state: locked`, `reason: removed`, message "This organisation was removed."), the organisation hidden from the default list under a collapsed "Removed organisations" list that the owner can open; the ledger, audit log and usage counts are kept (they are append-only). It does not delete database rows of the organisation; permanent deletion of data is a separate owner decision and is not built. A removed organisation cannot be activated or requested again with the same codes.
- A device of a removed organisation: status returns 402-style locked with reason `removed`; the app shows the existing locked screen with the message and without "I have paid".

## 3. Tests
- Master `owner-dashboard/tests/test_owner_unlock.py`: unlock needs the owner session (401/404 otherwise), CSRF, token shape and expiry, verify OK, expired and wrong-scope and tampered tokens refused, no token in any log or the audit text, `no-store`, CORS only for allowed origins; `test_removal.py`: request route (auth, idempotent, 3 per day, note length), status field, event and owner mail, owner-only remove-org (name must match, soft removal effects, tokens revoked, codes gone, activation refused, status reason `removed`, ledger and audit kept, appears under Removed organisations), layer off = 404; every existing test passes.
- App `hermit-app/checks/owner_engine_check.js` (fake master like `license_check.js`): Engine section hidden for a licensed customer and for no Master; locked for an unlicensed copy with a Master until unlock; unlock with a fake owner page (allow, cancel, wrong origin, expired token, verify failing) shows the chooser; the token is not in localStorage or sessionStorage; changing the engine needs a fresh verify; the wizard has no Engine step and a run uses the stored or default engine and the plan's reader for a licensed customer; Danger zone: delete workplace needs the typed name, clears what the contract says and sends nothing to the Master; removal request flow (send, already requested, error), hidden when unlicensed; 375 px layout; no reader word anywhere a customer can see; `neutral_wording_check`, `license_check`, `request_options_check`, `numbers_report_check`, `engine_gate_check`, `teach_claude_check`, `radar_gold_check` still pass.
- Lead: a real end to end (owner signs in to the Master, unlocks from the app, changes the engine, a run uses it; a customer device requests removal; the owner removes the organisation; the device is locked).

## Notes from the build
(each builder adds here)

### Notes from the build (Master)
Where: `owner-dashboard/owner_unlock.py`, `web/unlock.html` + `unlock.js`, `licensing.py` (removal), `web/licences.{html,js,css}`, `server.py` (wiring). Tests: `tests/test_owner_unlock.py` (13), `tests/test_removal.py` (16); the whole Master suite passes file by file (`master-fail=0`); a live Chromium run against a real Master and a fake app window passed 21 of 21 steps.

**Owner unlock (exact formats the app needs)**
- The app opens `<master>/unlock.html#from-app` with `window.open`. The page posts `{type:"hermit-owner-unlock-ready"}` to its opener. The app then answers `{type:"hermit-owner-unlock-request"}` (the page checks `event.origin` against the allowed list and `event.source === window.opener`). The page replies, to that origin only, with `{type:"hermit-owner-unlock", token, expires}` after Allow, or `{type:"hermit-owner-unlock", cancelled:true}` after Cancel.
- `GET <master>/api/owner/verify` with `Authorization: Bearer <token>` -> `200 {"owner":true,"expires":<unix seconds>}`. Every refusal is `401 {"error":"Not allowed"}` (bad, expired, tampered, other scope, other origin, person no longer an owner). A request from an address that is not in the allow-list is `403`; more than 240 calls an hour per address is `429`. CORS is sent only for allowed origins (`GET, OPTIONS`, header `Authorization`); the OPTIONS preflight is answered.
- The token is `base64url(json).hmac-sha256-hex`, valid 30 minutes, scope `engine`, tied to the origin it was made for: a verify that carries another `Origin` is refused. Nothing is stored on the Master. The app must keep it in memory only.
- The Master address list is the union of `HERMIT_APP_ORIGINS` and `HERMIT_CONTRIB_ORIGINS`, so the app's real address must be in one of them or the unlock page refuses to answer it.

**Deviations from the contract text**
1. Added `GET /api/owner/unlock` (owner session): returns `{"app_origins":[...],"lifetime_s":1800}` so the unlock page can name and check the asking window. Not in the contract.
2. `Cache-Control: no-store` is set by the Master's standard response helper on these routes; it is covered by a test.
3. The unlock page is served only to a signed-in owner (302 to the sign-in page when signed out, 404 for a non-owner) and works whether or not the licence layer is on, because the engine choice is useful to the owner's own copy.
4. Two extra messages in the handshake (`ready`, `request`) so the app need not guess when the page has loaded.
5. Removal request: `POST /api/license/removal-request` answers `200 {"requested":ts}`; a second call keeps the first time and note. Limit 3 a day per organisation (the contract says the same); a note over 300 characters (after white space is tidied) is refused with 400. A removed organisation has no live install token, so it gets the usual 401.
6. Remove organisation is soft, as written: tokens revoked, codes deleted, state `locked` with reason `removed` and message "This organisation was removed.", nothing deleted from the ledger, audit log or usage counts. The signup e-mail of a removed organisation can be used again for a new one (the uniqueness check skips removed rows); the removed organisation itself can never be activated again.
7. The owner page also gets a "Removed organisations" card (collapsed, count badge) and a "Removal requested <date>" badge on the organisation row and in Events. Every owner edit route (limits, features, ledger, new code, setup confirm, request approval for an existing organisation) answers 409 for a removed organisation.
8. Status fields: `removal_requested` is `ts|null` in every status answer; a removed organisation also shows `state:"locked"`, `reason:"removed"`. The app should hide the pay line for `reason:"removed"`.

**Unverified:** a real phone and Safari for the unlock page (popup blockers: the app must open the window from a click); the real app origin on the real Master address (the live run used 127.0.0.1 ports); mail delivery of the owner message (outbox mode only); a second owner whose rights are taken away while a token is still alive (unit-tested, not tried live).
