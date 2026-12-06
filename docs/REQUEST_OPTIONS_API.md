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
| `analysis` | New analysis | Read a chat and see how it moves. Part of every plan. |
| `upload` | Upload chats and screenshots | Bring your own chats into Hermit. |
| `live` | Live (Radar, live sources) | Watch a conversation while it happens. |
| `stage` | Stage chart and Profiles | See each person's stage over time. |
| `escalation` | Escalation (FEM) | Follow how a conversation heats up. |
| `toxic` | Toxic (TEM) | Mark toxic moments and High Risk messages. |
| `deescalation` | De-escalation (DEM) | See what calms a conversation down. |
| `patternmap` | Pattern Map | A map of the patterns across chats. |
| `results` | Results and Insights | Summaries of what a chat showed. |
| `predictive` | Predictive forecast | A forecast of the next stretch of a chat. |
| `tension` | Tension layer | A view of where tension builds. |
| `decipher` | Decipher | Plain-language reading of what a message means. |
| `chat` | Felixa Chat | Talk through a chat with Felixa. |
| `phantom` | Felixa Phantom | The second Felixa app. |

`teach` ("Sharing chats for training") is not an option a customer picks: it stays in the owner's switches and is not in the catalogue. `analysis` is always included and not selectable. The label `Deciphier` in `licensing.FEATURE_LABELS` is a typo for `Decipher` and is corrected where customers can read it (the mail), if the app's own label says Decipher.

Each item has, set by the owner:
- `offered` (bool, default true): shown on the request form.
- `price_cents` (int >= 0, or null = "Included"), `period` (`month` | `year` | `once`, null when `price_cents` is null).
A single `currency` (3 letters, default `EUR`) applies to the list. Stored in `lic_settings` as JSON under `options_catalog`; missing = all offered, all included.

## 2. Public read (no sign-in, same rate limit and CORS as route 6)
`GET /api/license/options` -> 200 `{"currency":"EUR","items":[{"key","label","description","kind":"function"|"product","included":bool,"price_cents":int|null,"period":str|null}, ...]}`. Only `offered` items. `included` is true when `price_cents` is null or 0 (zero shows as "Included" too). 404 while the licence layer is off, like the other routes.

## 3. The request carries the choice
`POST /api/license/request` body gains optional `"options": ["live","predictive","phantom"]`: a list of catalogue keys, no duplicates, at most 20, `analysis` ignored, unknown or not-offered key -> 400 `{"error": ...}`, nothing stored. Stored on the request (`lic_requests.options`, JSON text, lazy migration, old rows = `[]`). Without `options` nothing changes. The note and everything else stay as they are.

## 4. The owner sees it and decides
- Owner request list (`GET /api/license/admin/requests`) rows gain `options` (list of keys) and `price_hint_cents` (sum of the chosen items that have a price, in the list currency, null when none is priced) with `price_hint_note` when periods differ ("mixed periods").
- The setup dialog ("Approve") opens with the functions the person chose ticked (plus `analysis`), everything else off, when the request has `options`; with no `options` it opens as today (defaults). A line above the switches reads "Asked for: ..." (labels). A request that includes `phantom` shows "Also asked for Felixa Phantom: handled in the Phantom Master." (Phantom has its own licence, outside this Master.) `phantom` is never a feature switch. The dialog also shows the price-list total as a hint next to the price field; it does **not** fill the price.
- The owner mail "Hermit access request" lists the chosen options and the hint.
- Approval and confirm work exactly as in docs/SETUP_GATE_API.md; the owner stays the authority and can tick anything.

## 5. Price list editor (owner only)
`GET /api/license/admin/options` -> `{"currency","items":[{"key","label","description","offered","price_cents","period"}]}` (every catalogue item, offered or not). `POST /api/license/admin/options` body `{"currency":"EUR","items":{"live":{"offered":true,"price_cents":1500,"period":"month"}, ...}}` (items left out keep their value; `price_cents:null` clears the price; bad key, price, period or currency -> 400, nothing saved; owner only, CSRF like the other admin routes; audited as `lic.options`; the confirm names that the list is public). Owner page: a "Price list" card on `licences.html` with one row per item (Offered checkbox, price in major units, period select), the currency, and Save; it states "Shown to everyone on the request form."

## 6. The forms (all three show the same list)
Website `site/hermit/index.html`, the app loader `hermit-app/loader/index.html` and the in-app request dialog in `hermit-app/index.html` (the "ask for access" step, not the self sign-up trial):
- Fetch `GET {master}/api/license/options`. While it loads or when it fails the form still works without the list and says nothing alarming.
- Under the note, a group "What would you like to use?" with one checkbox per item (label, description, price): "Included" or "15.00 EUR per month" (money formatted from `price_cents`, currency from the list; period words `per month`, `per year`, `one time`). `analysis` is shown ticked and disabled as "Part of every plan". Nothing else is ticked by default. Felixa Phantom is a normal row in the list.
- A line under the group: "The price shown is for the option on its own. We confirm everything before you pay." (no mention of invoicing, readers or the Master).
- The confirm step ("Send your request ...?") lists the chosen options.
- The selection goes in `options`. Keyboard and screen reader friendly (fieldset + legend, real checkboxes, 44 px targets at 375 px), no sideways scroll at 375 px, ES2018 only.

## 7. The app shows no reader
- Settings -> Licence: delete the "Reader: ..." row.
- `window.__planMsg()` (reader `engine`): the text becomes "Reading chats is not available in this copy of Hermit. Open Hermit from the link in your approval e-mail." The engine help dialog under a plan that forces the engine shows that message and no step list, title or subtitle that names the engine or Claude.
- The ordinary "no engine" help dialog the owner wrote earlier (no plan involved) stays as it is; the owner decides about it separately.
- Nothing else in `hermit-app/` or `site/` may print the reader key or its name. The owner pages (`owner-dashboard/web`) keep showing the reader: they are the owner's.

## 8. The approval mail
After this change the mail reads (link line only when `HERMIT_APP_LINK` is set):

```
Hello {who},

Your access to Felixa Hermit for {org} is approved.
Your code: {code}
It is valid for {days} days.
Open the app: {link}
Then choose "I have a code" and enter it.

Functions: all except A, B.        (or "Functions: all.")
Analyses per 7 / 30 / 365 days: a / b / c.
Trial until {date}.
Price: 49.00 EUR per month.        (only when a price is set; never the word "invoiced")

If anything does not work, reply to this e-mail.

Best regards,
The Felixa Health team
```
No heading, no reader line, no "invoiced by hand".

## 9. Tests
- Master `owner-dashboard/tests/test_request_options.py`: catalogue defaults (all included, 13 items offered + `analysis`, no `teach`), public GET (shape, only offered, 404 while off, no auth), POST request with options (stored, unknown key 400, duplicate 400, over 20 400, `analysis` ignored, without options unchanged), owner list rows with `options` and hint, price list GET/POST (validation, owner only, CSRF, audit, clearing a price, currency), mail text per section 8 (no "What was set up", no "Reader", no "invoiced", no reader name anywhere in any customer mail, link present or absent), the corrected label, all existing tests still pass.
- Clients: `hermit-app/checks/request_options_check.js` against a fake master: the list renders with prices and "Included", Phantom row, the analysis row disabled, selection goes in `options`, confirm lists the choice, failure of the options call leaves a working form, 375 px width, no reader word anywhere in Settings and in the plan messages, the licence and engine-gate checks still pass. The same for the website form (a small Playwright run is enough) and the loader.
- Lead: real end to end (price list saved in the owner page -> website form shows it -> request with options -> owner dialog pre-ticked -> approve -> mail).

## Notes from the build
(each builder adds here)
