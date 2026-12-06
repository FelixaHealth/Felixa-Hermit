# Felixa Phantom on the Hermit Master licensing

Phantom does not get its own licence server. It is a second client of the Hermit Master and runs exactly the pipeline Hermit runs today: ask, owner approves with a setup, code by e-mail, activate on a device, status, usage, locked screen. One organisation, one code, one Master. Read these first, they are the contract and they apply to Phantom unchanged:

- `docs/LICENSE_API.md` (routes 1 to 14, states trial / active / locked, caps, the strict loader, the app layer)
- `docs/SETUP_GATE_API.md` (an approved request waits for the owner's setup; the code is mailed only on confirm)
- `docs/REQUEST_OPTIONS_API.md` (the public options list with prices, the request carries `options`, rules about what a customer never sees)

## What stays the same for Phantom
- **Master address and routes.** Same host, same routes. Phantom stores its own install token under its own storage key (for example `phantom.license`), never Hermit's, so a person can have both apps on one device.
- **Same code.** The code in the approval mail activates Phantom the same way it activates Hermit (route 3). The organisation, its state, its trial, caps, price and ledger are shared.
- **Request form.** A person asks through the same form (route 6) and ticks Felixa Phantom in "What would you like to use?". `options` carries `phantom`.
- **Owner decides everything.** The owner approves in the Master, chooses the functions and fees, and confirms; nothing is released before that. Phantom has no place to choose anything of that kind.
- **Prices in USD by default**, from the Master's price list (`GET /api/license/options`).
- **Strict install** (`GET /api/license/app` through the loader) works the same way if Phantom is delivered that way.

## What is new: Phantom is a function the organisation either has or has not
- `phantom` becomes a real switch next to the other options. It is **off by default for every organisation, new and old** (the opposite of the other switches, which default on). The owner turns it on in the setup dialog or the organisation panel; a request that ticked Phantom opens the dialog with it ticked.
- Route 4 (status) and every route that returns status fields carry `features.phantom` (bool). The Hermit app ignores it.
- **Phantom enforces it the way Hermit enforces its options:** with the licence layer on and `features.phantom` false, Phantom opens a plain screen: "Felixa Phantom is not part of your plan. Ask us to add it." with the request form's link, and does nothing else. Missing `features` (an older Master) means no limit, as in Hermit.
- **Usage.** Phantom calls route 5 with a ref that starts with `phantom:`; for now Hermit and Phantom share the organisation's caps. A separate cap per product is an open decision, not built.
- **Mail.** The approval mail keeps one app link (`HERMIT_APP_LINK`). When Phantom is on for the organisation and `HERMIT_PHANTOM_LINK` is set, it adds "Felixa Phantom: {link}". With no setting there is no Phantom line.

## Rules that hold in Phantom too
1. A customer never sees which reader or engine is used, or any internal note (no "invoiced by hand", no reader name, no model names). Any plan message is neutral.
2. The Master always assigns the reader. Phantom ignores the `engine` field and shows nothing about it.
3. Errors, locked screens and the Settings licence panel use the same plain words as Hermit's. Copy them rather than rewording.
4. Nothing from a customer's private chats goes to the Master except what the licence routes carry.

## What Phantom builds (its own repo)
Copy and adapt, do not rewrite: the licence layer in `hermit-app/index.html` (setup window with "Start a free trial" only if the Master allows self sign-up, "I have a code", "Ask for access"; status polling; locked screen with the pay note; trial and cap messages; the Settings -> Licence panel), `hermit-app/loader/index.html` and `sw.js` for the strict install, and the check scripts `hermit-app/checks/license_check.js`, `license_loader_check.js` and `mock_claude.js` as test patterns. Everything is ES2018, works at 375 px, and passes the same checks.

## Master changes (this repo, built here)
- `phantom` joins `FEATURE_KEYS`, default off; the catalogue's Phantom item becomes the switch; the owner dialog, organisation panel, overview rows, mail text, public options and request handling follow.
- `HERMIT_PHANTOM_LINK` setting and the mail line.
- Tests for all of it. No change to routes 1 to 14 other than the extra `features.phantom`.

## Open decisions (owner)
- Shared or separate caps per product.
- Where Phantom is hosted and its public address, and its website page.
- Whether Phantom needs its own price period or a bundle price.

## Notes from the build
(each builder adds here)

### Notes from the build (Master, Phantom)
- **Built as written.** `phantom` is in `config.FEATURE_KEYS` (between `chat` and `teach`, so the owner grid shows 15 switches). `config.OFF_BY_DEFAULT = ("phantom",)` is the one place that says which switches default off; `HERMIT_DEFAULT_FEATURES` with an explicit list turns Phantom on only if it is listed, and an empty value keeps everything on except Phantom.
- **Old data.** A licence row with NULL features, a stored object without the key, damaged JSON and an old saved master default all read as Phantom off and every other switch on. Nothing is migrated or rewritten: the rule is applied when features are read.
- **Status.** `features.phantom` is in route 4, activate, signup and the overview rows. Routes 1 to 14 are otherwise unchanged. The Hermit app ignores the key.
- **Mail.** The Functions line never lists Phantom as off. Phantom on adds one line right after it: `Felixa Phantom: <HERMIT_PHANTOM_LINK>`, or `Felixa Phantom is part of your plan.` when the link is not set. `HERMIT_PHANTOM_LINK` takes the same validation as `HERMIT_APP_LINK` (one http or https address in one piece, else treated as not set).
- **Owner page.** The organisation panel, the setup dialog and the master default show a Felixa Phantom switch (off unless ticked); the Options column reads "all on · Phantom on" or "off: ... · Phantom on". The "Switched on/off" confirmations name Felixa Phantom like any other switch. The old "handled in the Phantom Master" note in the setup dialog is removed. A request that ticks Phantom opens the dialog with it ticked.
- **Deviation from the request-options notes.** A request that chose only Phantom used to open the dialog with the master defaults; now it opens with New analysis and Felixa Phantom ticked and the rest off, because Phantom is one of the choices.
- **Existing tests adapted.** `tests/test_license.py` (the 15-key list, the "every option on" checks now ignore Phantom through one `ON()` helper, the `_features("")` expectation, and the two `set` assertions that now list `phantom` among the off keys). No other file changed. New: `tests/test_phantom_switch.py` (18 tests).
- **Not built:** per-product caps, a Phantom page on the website, anything in the Phantom repo.
