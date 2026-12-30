# Felixa Phantom on the Felixa Master licensing

Phantom does not get its own licence server. It is a second **product** of the Felixa Master and runs the same pipeline Hermit runs: ask, owner approves with a setup, code by e-mail, activate on a deployment, status, usage, locked screen. Every organisation and every request belongs to one product, `hermit` or `phantom` (`config.PRODUCTS` in `owner-dashboard/config.py`). Read these first, they are the contract and they apply to Phantom unchanged unless this file says otherwise:

- `docs/LICENSE_API.md` (routes 1 to 14, states trial / active / locked, caps, the app layer)
- `docs/SETUP_GATE_API.md` (an approved request waits for the owner's setup; the code is mailed only on confirm)
- `docs/REQUEST_OPTIONS_API.md` (the public options list with prices, the request carries `options`, rules about what a customer never sees)

## The product dimension (merged in the Master)
- A request carries `"product":"phantom"` (route 6; missing means `hermit`, an unknown value is 400). The organisation made for it, its licence, its code and its status all carry the product.
- **A code opens only its own product.** Phantom sends `"product":"phantom"` with the code on activation (route 3); a Hermit code answers 404 "This code is not valid", and the other way round.
- **A Phantom code also switches Phantom on inside the Hermit app.** The request page of the Phantom tab has a "Have a code?" box. A signed-in member types the 12 characters of an approved Phantom request (or the owner's own code) and `POST /api/gate/products/code` switches the Phantom add-on on for that organization at once, with the same switch the owner uses in the Engine folder. Each switch uses up one use of the code, as an activation does (route 3), and the same rules hold: the code expires after 14 days, a Hermit code does not open it, a code of a licence that is suspended, removed or ended opens nothing, and nothing says which part was wrong. See "Products of the app" in `owner-dashboard/README.md`.
- Status (route 4) and every answer that returns status fields carry `"product"`. `features` holds that product's own keys: for Phantom `analysis`, `upload`, `tracks`, `highrisk`, `pdf`, `teach`. There is no `phantom` key in a Hermit organisation's `features`, and no Phantom switch anywhere.
- Readers (owner only, never shown to a customer): Phantom has `claude` and `local`. A Phantom client ignores the `engine` field and shows nothing about it.
- Defaults, the setup dialog, the organisation panel and the price list are per product on the owner page. Caps, trial, price, ledger and payment work per organisation exactly as for Hermit.
- A missing `features` (an older Master) or a missing key means no limit, as in Hermit. A Phantom client that sees `product` other than `phantom` in its status must refuse to run.

## Request form, prices and options
- Phantom's request page (`site/phantom/`) shows the same group "What would you like to use?" as the Hermit page, from `GET /api/license/options?product=phantom`: New analysis (part of every plan), Upload chats, Track graphs, High Risk, PDF reports, each "Included" or its price from the owner's Phantom price list (USD by default). The chosen keys go in `options` of the request (`product:"phantom"`). The owner's Approve dialog opens with them ticked and the price-list total as a hint; the owner stays the authority.
- On the Hermit page Felixa Phantom is a **product row**: it shows a price like any option, but ticking it only stores a note in the request (the owner's dialog says "Also asked for Felixa Phantom: it has its own request page and licence"). It never switches anything on.
- Prices are set by the owner in the Master (Price list card, one list per product). No price is invented anywhere.

## Mail
The approval mail is the same text for both products: "Your access to Felixa Phantom for {org} is approved.", the code, the link line, the functions, caps, trial and price, a reply line and a sign-off. The link line uses `HERMIT_APP_LINK` for Hermit and `HERMIT_PHANTOM_APP_LINK` for Phantom; with none set there is no link line.

## Rules that hold in Phantom too
1. A customer never sees which reader or engine is used, or any internal note (no "invoiced by hand", no reader name, no model names). Any plan message is neutral.
2. The Master always assigns the reader. Customers never choose.
3. Errors, locked screens and the Settings licence panel use the same plain words as Hermit's. Copy them rather than rewording.
4. Nothing from a customer's private chats goes to the Master except what the licence routes carry.

## What Phantom builds (its own repo, which is public)
A server-side client of routes 1, 3, 4, 5, 6 and 7 (the token is kept per deployment, not per browser), a gate before every page and analysis (no token: set-up page; locked: the plain locked screen with the pay note; product mismatch: refuse), `use` with a ref that starts with `phantom:` before each analysis, and a Settings licence panel. Nothing private from this repository (docs, text, the Master's address) is copied into the public Phantom repository: its PRs name routes and fields only.

## People: e-mail sign-in and the Members list
The people of a Phantom organisation live in the Master, as they do for Hermit (`docs/LICENSE_API.md`, routes 15 to 23). Phantom's server forwards what a person types and keeps nothing about people: a person signs in on the vault page with e-mail, password and the passcode of their authenticator app, and gets a device token bound to them, which works exactly like the token a code gives (status every few minutes, caps, lock, revoke). Settings holds a Members section with the rules of the Hermit page (an admin manages everybody; a device opened with a code adds Collaborators and Guests, never an Admin). The invitation link points at Phantom's own `/join` page. A deployment that uses the shared password is unchanged. The workspace stays on the device it was made on, so a person who signs in on a new device starts with an empty one. Roles are kept and shown; Phantom's pages do not yet change with the role.

## Open decisions (owner)
- Shared or separate caps per product: today caps are per organisation and an organisation has one product, so they are separate by construction.
- Where Phantom is hosted and its public address (`--phantom-app` in `site/build_site.sh`, and `HERMIT_PHANTOM_APP_LINK` in the Master).
- One deployment is one organisation (Phantom has one shared password); a second organisation needs a second deployment.
- Whether Phantom needs a bundle price with Hermit.

## Notes from the build
(each builder adds here)

### Notes from the build (reconciliation)
This file replaces the earlier text that made `phantom` a feature switch of a Hermit organisation (off by default, `features.phantom`, `HERMIT_PHANTOM_LINK`). The owner accepted the product dimension of PR #99 instead, so the switch, its link setting, its mail line and `tests/test_phantom_switch.py` were removed in the reconciliation. See `docs/REQUEST_OPTIONS_API.md` (Notes from the build (reconciliation)) for what changed in the Master, the owner page and the pages.
