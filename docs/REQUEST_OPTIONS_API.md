# Request form options, price list, and what a customer never sees

Contract for the work in progress. Master side: `owner-dashboard/`. Client side: `site/hermit/index.html`, `hermit-app/loader/index.html`, `hermit-app/index.html`. Each side builds against this file and writes deviations under "Notes from the build".

## Rules the owner set (they hold everywhere a customer can read)
1. Customers never see which reader an organisation uses. No page, mail, message, setting line, dialog or API field that a customer's page *displays* names the reader (Claude login, engine, Ollama, claude.ai as the reader). The `engine` value stays in the status the app reads, because the app enforces it, but no screen prints it.
2. Customers never see internal notes. The approval mail has no "What was set up for you" heading, no "Reader" line and no "Charges are invoiced by hand" sentence.
3. The request form shows what a person can choose, including Felixa Phantom, with a price next to every separately charged option. The owner sets the prices. **No price is invented by the code or the docs: a fresh Master has none, and every option then reads "Included".**

## 1. The catalogue
Items, in this order, with the plain label shown to the customer and a one-line description (no reader, no model, no internal word):

| key | label | description |
|---|---|---|
| `escalation` | FEM | Follow how a conversation heats up. |
| `toxic` | TEM | Mark toxic moments and High Risk messages. |
| `deescalation` | DEM | See what calms a conversation down. |
| `tension` | Tension | A view of where tension builds. |
| `predictive` | Predictive | A forecast of the next stretch of a chat. |
| `results` | Insights and Recommendations | Summaries of what a chat showed. |
| `decipher` | Deciphier | Mac app for downloading Messages. |
| `phantom` | Felixa Phantom | Felixa Phantom monitors your community to keep people safe online. |
| `communityhealth` | Community health | (none) |
| `vibecheck` | Vibe check | (none) |
| `badges` | Badges | (none) |
| `alerts` | Alerts | (none) |

The last four rows are the **parts** of Felixa Phantom (`kind` "part"). They are not rows of the list: they are the choices in a dropdown under the Felixa Phantom row (section 6). A part is a note for the owner (what the customer wants from Phantom): it is not a feature switch, it has no description, the owner can price or hide each one in the price list, and the form shows a part only while the Felixa Phantom row is offered. Asking for a part asks for Felixa Phantom too: the Master adds the `phantom` key to the request when it is missing.

**The short list (owner decision).** The Hermit form used to list 14 rows. It lists the rows above only. These left the form and stay what they were for the owner: `analysis` (New analysis), `upload`, `live`, `stage`, `patternmap`, `chat`. They are still feature switches the owner can tick in the Approve dialog and the organisation panel, and the customer mail still names them by their old names when they are switched off ("Functions: all except Live (Radar, live sources)"). The mail uses the form's short name when the customer saw one ("Predictive", "FEM"). A form that was open before the change may still send a retired key: the Master drops it from the request without an error, and a request filed before the change keeps the keys it was filed with in the owner's list.

**Per product.** The table is the catalogue of the Hermit product. Felixa Phantom has its own catalogue (`analysis`, `upload`, `tracks`, `highrisk`, `pdf`, with plain labels such as Track graphs, High Risk and PDF reports). Each product's catalogue is its feature keys (`config.PRODUCTS`) without `teach`. The `phantom` row of the Hermit catalogue is a **product row** (`kind` "product"): it is NOT a feature switch of a Hermit organisation (there is no `features.phantom`); Felixa Phantom is its own product with its own request page and licence. Phantom's own catalogue keeps New analysis, which is part of every plan there.

`teach` ("Sharing chats for training") is not an option a customer picks: it stays in the owner's switches and is not in the catalogue. `analysis` is always included and not selectable (on Phantom's list only; it is no longer on the Hermit form). "Deciphier" is the product's own spelling (the app uses it): keep it everywhere.

Each item has, set by the owner:
- `offered` (bool, default true): shown on the request form.
- `price_cents` (int >= 0, or null = "Included"), `period` (`month` | `year` | `once`, null when `price_cents` is null).
A single `currency` (3 letters, default `USD`) applies to the list. Stored in `lic_settings` as JSON under `options_catalog` (Hermit) and `options_catalog:phantom` (Phantom), the same `_skey` rule as the other per-product settings; missing = all offered, all included. A price list is per product.

## 2. Public read (no sign-in, same rate limit and CORS as route 6)
`GET /api/license/options[?product=hermit|phantom]` (default hermit, unknown product 400) -> 200 `{"currency":"USD","items":[{"key","label","description","kind":"function"|"product"|"part","included":bool,"price_cents":int|null,"period":str|null}, ...]}`. Only `offered` items. The parts of a product row are nested in that row as `"parts":[{...same fields, "kind":"part", "description":""}, ...]` and are not rows of `items`; the key `parts` exists only on a row that has parts (the Hermit `phantom` row), and a part is left out while its product row is not offered. `included` is true when `price_cents` is null or 0 (zero shows as "Included" too). 404 while the licence layer is off, like the other routes.

## 3. The request carries the choice
`POST /api/license/request` body gains optional `"options": ["live","predictive","phantom"]`: a list of catalogue keys, no duplicates, at most 20, `analysis` and the keys that left the Hermit form (`upload`, `live`, `stage`, `patternmap`, `chat`) ignored without an error, a part (`vibecheck` ...) brings its product row (`phantom`) with it, unknown or not-offered key **of that request's product** (the `product` of the same body, default hermit) -> 400 `{"error": ...}`, nothing stored. Stored on the request (`lic_requests.options`, JSON text, lazy migration, old rows = `[]`). Without `options` nothing changes. The note and everything else stay as they are.

## 4. The owner sees it and decides
- Owner request list (`GET /api/license/admin/requests`) rows gain `options` (list of keys) and `price_hint_cents` (sum of the chosen items that have a price, in the list currency, null when none is priced) with `price_hint_note` when periods differ ("mixed periods").
- The setup dialog ("Approve") opens with the functions the person chose ticked (plus `analysis`), everything else off, when the request has `options`; with no `options` it opens as today (defaults). A line above the switches reads "Asked for: ..." (labels). Product rows are not switches: a request that includes the Hermit catalogue's `phantom` row shows "Also asked for Felixa Phantom: it has its own request page and licence." and ticks nothing for it, and the price hint still counts it. The parts read inside their product row, on that line, in the owner list, in the waiting list and in the owner mail: "Felixa Phantom (Community health, Alerts)" (the order of the form, whatever order they were ticked in). The dialog, the organisation panel and the default editor use the request's or organisation's product (its own functions and its own readers), and rows show the product. like any other choice, and there is no separate Phantom note. The dialog also shows the price-list total as a hint next to the price field; it does **not** fill the price.
- The owner mail "Hermit access request" lists the chosen options and the hint.
- Approval and confirm work exactly as in docs/SETUP_GATE_API.md; the owner stays the authority and can tick anything.

## 5. Price list editor (owner only)
`GET /api/license/admin/options[?product=...]` -> `{"product","currency","items":[{"key","label","description","offered","price_cents","period"}]}` (every catalogue item, offered or not; each item also has `parent`: the product row it sits under, or null; the parts of Felixa Phantom have `"parent":"phantom"`). `POST /api/license/admin/options` body `{"product":"hermit","currency":"USD","items":{"live":{"offered":true,"price_cents":1500,"period":"month"}, ...}}` (items left out keep their value; `price_cents:null` clears the price; bad key, price, period or currency -> 400, nothing saved; owner only, CSRF like the other admin routes; audited as `lic.options`; the confirm names that the list is public). Owner page: a "Price list" card on `licences.html` with one row per item (Offered checkbox, price in major units, period select), the currency, and Save; it states "Shown to everyone on the request form."

## 6. The forms (all three show the same list)
Website `site/hermit/index.html`, the app loader `hermit-app/loader/index.html` and the in-app request dialog in `hermit-app/index.html` (the "ask for access" step, not the self sign-up trial):
- Fetch `GET {master}/api/license/options`. While it loads or when it fails the form still works without the list and says nothing alarming.
- Under the note, a group "What would you like to use?" with one checkbox per item (label, description, price): "Included" or "15.00 EUR per month" (money formatted from `price_cents`, currency from the list; period words `per month`, `per year`, `one time`). `analysis` is shown ticked and disabled as "Part of every plan". Nothing else is ticked by default. Felixa Phantom is a normal row in the list, with a **dropdown under it** when the row has `parts`: a button "Pick what you want from Felixa Phantom" (a count in brackets when parts are ticked) that opens a group of tick boxes, one per part, each with its price like any row. The dropdown is closed at the start; ticking Felixa Phantom opens it; ticking a part ticks Felixa Phantom; clearing Felixa Phantom clears its parts and closes it. The button is a real button with `aria-expanded` and `aria-controls`, the group has `role="group"` and a name, 44 px targets, Tab goes from the Felixa Phantom box to the button and into the parts. The keys of the parts go in `options` after `phantom`.
- A line under the group: "The price shown is for the option on its own. We confirm everything before you pay." (no mention of invoicing, readers or the Master).
- The confirm step ("Send your request ...?") lists the chosen options, the parts inside their row: "You chose: FEM, Felixa Phantom (Vibe check, Alerts)." The Deciphier request window on the site (`site/assets/deciphier.js`) is a separate form with no list and no confirm step.
- The selection goes in `options`. Keyboard and screen reader friendly (fieldset + legend, real checkboxes, 44 px targets at 375 px), no sideways scroll at 375 px, ES2018 only.

## 7. No screen names or implies the reader (owner decision, widened)
Customers never choose the reader (the Master always assigns it) and nothing a customer can see may say or imply which one is used: no Claude, claude.ai as the place to read, "Claude login", Anthropic, Ollama, the engine as a reader, "reads on your Mac", "second reader", "word rules, no AI", terminal steps, run.sh, --phone.
- **One neutral text everywhere a copy cannot read a chat** (the plan message `window.__planMsg()`, the help dialog `#eng-d`, the run-step error, the demo-page notice, the web-search and AI-step "not available" errors): "Reading chats is not available in this copy of Hermit. Open Hermit from the link in your approval e-mail, or contact us if you need help." The dialog has the title "Reading chats is not available here", this text and a Close button. No numbered steps, no subtitle.
- Settings -> Licence has no "Reader" row.
- Progress lines, errors, notes, provenance lines and the Teach panel say "Hermit" where they said Claude, and "a service provider" where they said where the text goes ("The chat text is sent to a service provider to be read."): the data-flow notice stays, the name goes. (Owner to confirm this wording is enough for the consent notice.)
- Under a licence (`window.__readerHidden()`: layer on and the device has a token) the result source lines print "read by Hermit", the per-analysis usage table prints "Hermit", and the Usage page's "Engines and prices" and "About these prices" cards are hidden. The owner's own unlicensed copy keeps the detail.
- Owner pages (`owner-dashboard/web`) keep showing the reader: they are the owner's.
- Test: `hermit-app/checks/neutral_wording_check.js` walks Settings, the help dialog, the plan message, the Teach panel, the Usage page, the analysis messages, the source lines, the locked screen and every set-up window with reader keys `claude_login`, `engine`, `engine_claude` and none, and fails on claude, anthropic, ollama, engine, login, word rules, second reader, Mac, run.sh or terminal.

## 8. The approval mail
After this change the mail reads (link line only when `HERMIT_APP_LINK` is set):

```
Hello {who},

Your access to {Felixa Hermit|Felixa Phantom} for {org} is approved.
Your code: {code}
It is valid for {days} days.
Open the app: {link}                 ({link} is HERMIT_APP_LINK for a Hermit organisation and HERMIT_PHANTOM_APP_LINK for a Phantom one; with none set the two lines read "Open the app, choose \"I have a code\" and enter it.")
Then choose "I have a code" and enter it.

Functions: all except A, B.        (or "Functions: all.")
Analyses per 7 / 30 / 365 days: a / b / c.
Trial until {date}.
Price: 49.00 USD per month.        (only when a price is set; never the word "invoiced")

If anything does not work, reply to this e-mail.

Best regards,
The Felixa Health team
```
No heading, no reader line, no "invoiced by hand".

## 9. Tests
- Master `owner-dashboard/tests/test_request_options.py`: catalogue defaults (all included, 7 functions and Felixa Phantom offered with its 4 parts nested in the row, none of the retired rows, no `teach`), public GET (shape, only offered, 404 while off, no auth), POST request with options (stored, unknown key 400, duplicate 400, over 20 400, `analysis` ignored, without options unchanged), owner list rows with `options` and hint, price list GET/POST (validation, owner only, CSRF, audit, clearing a price, currency), mail text per section 8 (no "What was set up", no "Reader", no "invoiced", no reader name anywhere in any customer mail, link present or absent), the corrected label, all existing tests still pass.
- Clients: `hermit-app/checks/request_options_check.js` against a fake master: the list renders with prices and "Included", the Phantom row with its closed dropdown of parts (open and close with mouse and keyboard, a part ticks the row, clearing the row clears the parts, keyboard path, 375 px), a list from an older master with the analysis row (ticked, disabled, never sent), selection goes in `options`, confirm lists the choice, failure of the options call leaves a working form, 375 px width, no reader word anywhere in Settings and in the plan messages, the licence and engine-gate checks still pass. The same for the website form (a small Playwright run is enough) and the loader.
- Lead: real end to end (price list saved in the owner page -> website form shows it -> request with options -> owner dialog pre-ticked -> approve -> mail).

## Notes from the build
(each builder adds here)

### Notes from the build (Master)
- **Route handler name:** `licensing.options` is already the HTTP OPTIONS (CORS) handler, so the catalogue code is `catalog()` / `_save_catalog()` and the public route is handled inside `get()`.
- **Additive row fields:** besides `options`, `price_hint_cents` and `price_hint_note`, each owner request row also has `price_hint_currency` and `price_hint_period` (the common period, or null when periods differ), because the dialog and list need them to print the total. `price_hint_*` is null when none of the chosen options has a price; `price_hint_note` ("mixed periods") exists only when periods differ and the total is still the sum.
- **Rate limit:** `GET /api/license/options` allows 120 reads per address per hour (`OPTIONS_PER_HOUR`); route 6 keeps its 5 requests per hour. The first is a read of a short list that every page load makes, so 5 would be too small.
- **Zero price:** `price_cents: 0` is stored as "Included" (price and period cleared).
- **A price needs a period:** a price above 0 without a period (new or already stored) is 400, so the form never prints a price with no period.
- **`analysis`:** `POST /admin/options` is 400 when it asks for a price on, or hiding of, New analysis.
- **Dialog pre-tick:** applies when the request chose at least one function; Felixa Phantom now counts as one of the choices, so a request that chose only Felixa Phantom opens the dialog with New analysis and Felixa Phantom ticked (the other switches off, `teach` at the master default). The old "handled in the Phantom Master" line is gone. `sharing chats for training` (`teach`) is not a customer choice, so it keeps the master default instead of being switched off. The same pre-tick is used when the dialog is opened from "Waiting for setup" (the request is found through the organisation).
- **Currency in the dialog:** a new setup starts with the price-list currency (USD by default), so the form price, the dialog and the mail agree. The owner can still change it.
- **Public config:** `GET /api/license/config` `terms_note` read "... Charges are invoiced by hand."; the sentence is gone (`"Trial and paid use are set by Felixa."`). The key stays.
- **Mail:** `licensing.READER_NAMES` is deleted (the reader is never printed to a customer). The `Functions:` line never lists `teach`. A one-time price reads "one time".
- **Existing test edits (mail text changed by contract):** in `tests/test_setup_gate.py` two assertions `assertIn("Hermit engine", mail)` became `assertNotIn`, and the sign-off test looks for `Functions:` instead of the removed heading. No other test changed.
- **Unverified:** SMTP delivery (outbox mode only); the three client forms (the other builder); a phone (only Chromium at 390 px).

### Notes from the build (clients)
**Files:** `site/hermit/index.html`, `site/assets/site.css`, `hermit-app/loader/index.html`, `hermit-app/index.html`, `hermit-app/checks/request_options_check.js` (new, 28 steps), `hermit-app/checks/neutral_wording_check.js` (new, 7 steps), `engine_gate_check.js`, `license_check.js`, `teach_claude_check.js` (wording updated). Built copies stay in sync: `site/build_site.sh` and `hermit-app/make_site.sh [--strict]` run clean and the built page, loader and css equal the sources.

**Deviations**
- The website form has no confirm step, so there the choice shows as a live line "You chose: ..." under the list (`#opt-sum`, not a live region, so a screen reader is not interrupted on every tick). The loader and the in-app dialog list it in their confirm step as written.
- Row layout (bug fix): a grid. At 521 px and wider: box | title and description | price right-aligned. At 520 px and narrower: box | title and description, the price on its own line under the description, aligned with the text. Identical for every row. A check at 375, 390 and 430 px asserts box top within 6 px of the title top, box left of the text, price under and aligned with the text, for all seven rows of all three forms.
- Currency fallback is USD (owner decision); the list's own currency is shown as given (tested with EUR).
- `options` is left out of the request when only `analysis` (always on) is shown, so a request without a choice is byte-for-byte what it was.
- An item label or description is only ever put on the page as text (a label with markup is shown as text and does nothing; tested).
- Engine help dialog: the licence layer no longer rewrites it; `engineScreen()` and the `RLAB` label table are gone, `engineHelpWrap` is an empty function kept for its caller.
- "Deciphier" is kept as the product spelling (also in the catalogue fixture).

**Changed to neutral wording (hermit-app/index.html)**: `#eng-d` (title, subtitle, steps, claude.ai / Mac / `run.sh` / `--phone` text, "sent to Anthropic"); the plan message; the "cannot read this chat here" run-step error; the demo-page notice; "The engine is reading ..."; "Your Claude login is not available here" (4 places); web-search "not connected / reconnect / allow" errors and the "Web off" note (they named claude.ai and Settings, Connectors); progress lines "... with your Claude login..." (4); the research and places notes; the file-picker hint "using your Claude login where needed"; the Run-step note and "Claude read N messages"; the built-in reader's errors, progress and notes ("Claude is reading ...", "is busy", "is not allowed here", "cannot send pictures to Claude", "could not read/prepare ...", "Read by Claude through your Claude login", `built_by`); "Claude writes one" (summary hint); the forecast notice for a chat Claude read; the live-result source line; the Teach panel (both checkboxes, "the two readers run on this computer"); the Teach progress lines; the install tip "the Claude app"; the Deciphier page "needs no Claude login" and "open in claude.ai"; the demo source line "the engine run on". Settings: the "Reader" row is gone. Under a licence: source lines print "read by Hermit", the usage table prints "Hermit", the Usage page price cards are hidden (`#usage .grid.g2`), and the source lines are drawn again once the licence is known.

**Still naming a reader, reachable by a customer: NOT changed, needs the owner's decision**
1. **Texts sent by the Master** (owner-dashboard, shown in the app's Teach panel): "(N where the two readers (ollama and claude) differ)" in the "Added N windows to the Teach queue" line, and "No AI reader is available. Start Ollama, or allow Claude, and try again."
2. **The analysis wizard's "Engine" step** (`TABS` ... 'Engine', the radio group `ENG` with Claude Opus/Sonnet/Haiku, Anthropic, Ollama (local) and prices, "Pick one engine", "Choose an engine"). A customer can see and *choose* a reader there, which also conflicts with "customers never choose the reader". Removing it means the step must be pre-satisfied and hidden under a licence: a design change, not a wording change, so I did not make it.
3. **Documentation pages inside the app** (long prose, about 230 lines across pages such as Escalation model, Toxic (TEM) manual, Deciphier, Pattern Map, Results manual, "How results are generated"): they explain the method and say "the engine", "word rules", "AI reader", "Claude", "Ollama", "Anthropic". They are reachable from the navigation by every user. Rewriting them is a content job; hiding them under a licence is the other option.
4. Short UI strings that use "engine" for Hermit's own analysis component: "No engine result yet", "The engine did not start reading this source", "The engine did not finish.", "The engine answered N.", "Run an analysis through the engine", "not read: needs the engine", the "Engine" tab label in the wizard, "How the engine words each step".
5. `APP_LINK` fallback `https://claude.ai/artifact/...` (a link, used when the page is not served over http(s)).
- Not visible, left alone: code comments, the prompts sent to the AI, the `engine_used` / `meta.engine` data fields.

**What gates the text that stays**: the Teach panel `#pm-teach` is shown when a live analysed chat of 4 or more messages exists and the `teach` option is on; its action needs the owner's signed-in dashboard session at the Teach address (`hermit.teach.url`, default the local dashboard), so a customer can see the panel but cannot complete it. `#pt-app-w` is hidden unless the built-in reader is available and the plan is not `engine`. The Usage page carries an "Admin only" badge but has no gate: any app user can open it. The wizard "Engine" step and the documentation pages have no gate.

**Checks**: `neutral_wording_check.js` is a walk over the surfaces above for each reader key; it walks what a script can reach, it is not a proof about every string in the file (items 2 to 4 are outside it). Its wizard Run-step part is weak: it asserts the text it can reach and does not prove the step was reached.

**Unverified**: real claude.ai (`window.claude`) and a real engine (a mock reader and a stand-in engine page are used), real phones and Safari (Chromium only), screen readers (roles, labels and keyboard are checked, a screen reader was not run), the loader's service worker with the options call on a real host.

### Notes from the build (reconciliation)
Merged `origin/main` (PR #99, the product dimension) into this branch and made everything here product-aware. The owner accepted the product design, so it replaces the earlier `phantom` feature switch (section 1, 4 and 8 above are updated to say so).
- **Removed:** `phantom` from `config.FEATURE_KEYS`, `OFF_BY_DEFAULT`, `HERMIT_PHANTOM_LINK`, the 15th owner switch, the "Felixa Phantom: link" mail line and `tests/test_phantom_switch.py`. `tests/test_license.py` is back to what main has (its `ON()` helper and the 15-key lists were only for the switch).
- **Per product:** `CATALOGS` (`licensing.py`), `catalog(c, product)`, `_save_catalog` (body key `product`), `_price_hint`/`_asked_for` take the product, `GET /api/license/options?product=` and the admin pair take `product`, request `options` are checked against the request's own product, owner list rows carry `product`. Saving answers `{"product", "currency", "items"}`.
- **Phantom catalogue** (labels and descriptions written here, no reader word): New analysis, Upload chats, Track graphs, High Risk, PDF reports.
- **Hermit's `phantom` product row** stays on the Hermit forms as a checkbox row with a price; ticking it only stores a note in `options`. Nothing creates a Phantom licence from a Hermit request: the person asks on the Phantom page (`site/phantom`), which now has the same options list with the Phantom prices and sends `product:'phantom'`.
- **Mail per product:** subject and first line name the product; the link comes from `HERMIT_APP_LINK` or the new `HERMIT_PHANTOM_APP_LINK`; no link line when unset.
- **Owner page:** product column, product text in request and waiting rows, per-product switches and readers in the dialog, the organisation panel and the default editor, product selectors on the default editor and the Price list card, "Also asked for Felixa Phantom" note.
- **Changed in #99's code:** `READER_NAMES` (deleted: it only fed the customer mail), the `_setup_text`/`_release` mail text, `request_access` (adds `options` next to `product`), `admin_get` requests (selects `options` too) and the `site/phantom` page (options list) and `site/assets/site.css` (a header rule so the Phantom page does not scroll sideways at 375 px; the version of the link in both pages is bumped to `20261206a`).
- **Tests:** `owner-dashboard/tests/test_product_options.py` (17); `site/phantom_page_check.js` (8) is a Playwright check of the Phantom page and of the Hermit page against a fake master.

### Notes from the build (short list and the Felixa Phantom dropdown)
Owner request: take New analysis off the Hermit form, describe Felixa Phantom as "Felixa Phantom monitors your community to keep people safe online.", put Community health, Vibe check, Badges and Alerts in a dropdown under it, and offer FEM, TEM, DEM, Tension, Predictive, Insights and Recommendations and Deciphier ("Mac app for downloading Messages.").
- **Only the named rows** (owner's answer): Upload chats, Live, Stage chart and Profiles, Pattern Map, Felixa Chat and New analysis left the form. They are not deleted: they stay feature switches (`config.FEATURE_KEYS`), `licensing.RETIRED` lists them so an old form or an old request does not break, and the owner can still switch them on in the Approve dialog.
- **Parts are notes, not switches** (owner's answer): `licensing.PARTS` maps a part to its product row, `catalog()` gives each item a `parent`, `_shown()` hides a part with its product row, `_request_options()` adds the product row to a request that has a part, `_asked_for()` and the owner page read "Felixa Phantom (Community health, Alerts)". Nothing creates a Phantom licence from a request, as before.
- **A saved price list keeps working.** A Master that already saved a price list has explicit values for the rows that stay; the rows that left are not read any more and the next save drops them. The parts start unpriced and offered: the owner prices them in the Price list card, where they sit indented under Felixa Phantom and dim while Felixa Phantom is hidden.
- **Names:** the short names live in `licensing.CATALOGS["hermit"]`, so the form, the owner's request lines and the customer mail agree. The owner's own switch list (Approve dialog, organisation panel) keeps its long names ("Escalation (FEM)", "Predictive forecast" ...).
- **Not changed:** Phantom's own request page still lists New analysis (it is part of every plan there); the owner asked about the Hermit form. "Deciphier" gets a trailing full stop like the other descriptions.
- **Owner page fix on the way:** `owner-dashboard/web/licences.js` already drew a list of earlier (approved and denied) requests into `#oldlist`, `#a-old` and `#oldcount`, but `licences.html` had none of the three, so the page stopped with "Cannot set properties of null" before it drew the requests. The three elements are in the page now.
- **Checked:** `tests/test_request_options.py` (35), `tests/test_product_options.py` (17) and the rest of the Master suite; `hermit-app/checks/request_options_check.js` (43 steps, all three forms); the owner page driven in a browser against the real Master (price list, request list, Approve dialog, waiting list, 375 px).

### Notes from the build (reader hidden)
What a licensed customer is: `window.HermitLicense.on()` (layer on and decided). The owner's own copy (no licence layer) is unchanged in every item below.

1. **The wizard's Engine step is gone for a licensed customer.** The tab is hidden, the remaining tabs are numbered 1 to 4, Next from Timeframe goes to Sensitivity and Back from Sensitivity goes to Timeframe, the readiness test treats the step as done, the Run summary has no Engine row, the run's folder info has no Engine entry, and the Run step's note and help button use neutral words. Nothing is "pre-satisfied" with a reader name: the wizard never sent the engine choice anywhere (its own note said so), the reader that runs is decided at run time by the plan (`__builtinOk`, `HermitReader`, the engine) as before. The wizard is built before the licence answer arrives, so `FLOWREFRESH` now hides or shows the step when the licence state is known; a copy that is on the Engine step at that moment moves to Sensitivity. The Source step of a copy that cannot read a file says "Reading chats is not available in this copy of Hermit." with a "What to do" button.
2. **Manual pages hidden from a licensed customer: `man-run` (Running an analysis), `man-fem` (Escalation), `man-tem` (Toxic), `man-map` (Pattern Map and Flags).** Their menu entries are hidden (`lc-off`), `show()` of one of them goes to the start page without a message (a call from a link inside a page does the same). Pages that stay: radar, hermit, profiles, results, insights, pmap, fem, tem, dem, traction pages (traction, temtrac, demtrac), flow, environment, events, folders, policies, setup, reports, usage, patterns, bpt, deciphier, man-chat, man-dem, man-hr, man-chart. The words left on the pages that stay are rewritten in place for a licensed customer by `scrubReader()` (text nodes and the title, aria-label and placeholder attributes of `main`): "the engine result" -> "the result", "as the engine read it" -> "as Hermit read it", "the engine's own / name" -> "Hermit's own / name", "word rules, no AI" in the source line is dropped, "No AI read this chat (word rules only), so no hints..." -> "No hints were looked for in this chat.", "No AI was used, so hints that..." -> "Hints that...", "These are hints from the AI." -> "These are hints from Felixa.", "Found by word rules / the AI / both" -> "Found by Hermit", any other "engine" -> "Hermit". The walk of the check covers every page in the menu, before and after an analysis, with each reader key. **Lines I did not touch on pages that stay:** "Research with AI" and "The profile appears after AI has researched this place" (Environment page: the feature is a web research, it does not say which reader), "It is a Bayesian model" (Results: the forecast model, not a reader), and the whole Deciphier page (it talks about Mac, Terminal and chat.db: a helper, not the reader). The Usage page is kept with its model/price cards hidden (earlier work).
3. **Master-sent texts.** `teach_ingest.py`: "No AI reader is available. Start Ollama, or allow Claude, and try again." and "...Start Ollama and try again." -> `NO_READER = "No reader is available right now. Try again later."` (one constant, 3 places); "Claude did not answer in time" -> "The reading did not finish in time."; "the engine could not read a window" / "the engine took too long" -> "Hermit could not read a window" / "Hermit took too long". `teach_routes.py`: "This job is not waiting for Claude's readings" -> "...for readings". `engine_connector.py`: "The engine could not read this chat" / "The engine took too long" -> "Hermit ...". `pull_worker.py` matches the new texts (`No reader is available`, `took too long`, `could not read a window`). `web/teach_from_app.js` (owner page, kept for the owner's own banner) now posts neutral texts to the app: "Hermit is reading: a of n windows ...", "Hermit could not finish.", "This took too long." In the app the Teach panel's result line "(N where the two readers (ollama and claude) differ)" says "(N where the two readings differ)" under a licence. Left as they are: log lines, the audit text, the API fields `reader_a`, `reader_b`, `step: waiting_claude` (data, never printed to a licensed customer), the owner pages `web/teach*.js` banners and tables.
4. **Forecast cards.** A chat with fewer than 9 windows (30 to 44 messages) has no in-chat test: the card prints no accuracy line and the detail window has only the model paragraph; with tests the line and the paragraph are exactly as before. Found by reading the code and confirmed in the page (the old code printed "Right NaN% (0 tests)"); `checks/predict_nan_check.js` (9 steps) fails on the old code for 30, 33, 37, 40 and 44 messages and passes now.
5. **Money.** USD reads `$15.00 per month`, `$49.00 one time`; another currency keeps `15.00 EUR per month`. Applied to the options list of site/hermit, site/phantom, hermit-app/loader and the in-app dialog, and to the Master's `_money` (customer mail price line and the owner notice's price total). The owner pages' own price fields stay as they were.
6. **Checks.** `neutral_wording_check.js` is 15 steps now (it also walks the wizard for each plan key and every menu page for each reader key; `COLLECT=1` prints every hit instead of stopping at the first). `license_check.js` expects the four hidden manual pages in "every option on". Unverified: the run for the reader `engine` is only checked up to the neutral text (the stand-in engine of the check cannot read a file); the run itself is covered by `engine_gate_check.js`'s Pattern Map path and by the two Claude plans in the wizard (Done is asserted).


## Notes from the build (app documentation)
- The four manual pages that licensed customers no longer see (`man-run`, `man-fem`, `man-tem`, `man-map`) are now readable by the owner at `/appdocs.html` in the Master. `hermit-app/tools/export_manual_pages.js` opens the unlicensed app, shows each page and writes `owner-dashboard/web/appdocs.html` and `appdocs.css` (static; no script, no outside address, page-only links). `--check` compares the files with what the app renders now. The generator fails when a page renders empty or loses its figures.
- Gating: signed out gets 302 to `/login.html` (like the other owner pages), signed in but not owner gets 404. The page works with the licence layer on or off. The Master's CSP is `style-src 'self'`, so the styles are in `appdocs.css` (served from `PUBLIC`), not inline.
- The app itself was not changed. Owner nav: a link "App documentation" in the dashboard header (shown to owners) and in the Licences header.
- Section titles are the headings the owner sees in the app ("Manual: Escalation (FEM)" and so on).
