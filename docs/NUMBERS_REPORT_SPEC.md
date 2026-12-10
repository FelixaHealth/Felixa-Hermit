# Hermit numbers report and import

Status: built in `hermit-app/index.html` (draft PR; the owner asked for the recommended answers to be applied to the in-repo items). The forecast from history (below) is NOT built. It follows the shape the Phantom chat built (draft PR #10 in Felixa-Phantom) so both apps behave the same, and keeps Hermit's own record fields.

## Why
Hermit keeps no history: a chat and its results live in page memory and are gone on reload; the engine drops results after one hour. A downloadable report with the numbers of each check inside it, which the customer can add back later, is the only way a customer gets trends and a forecast across checks, and Felixa stores nothing.

## The file
One HTML file that reads as a report (stage chart summary, peaks, counts, the forecast with its range) and carries `<script type="application/json" id="hermit-numbers">` with the envelope below. Inside the script tag `</` is written `<\/`. The file is generated in the browser (Blob and anchor, or the `claude.downloads` path the app already uses for Deciphier.zip) and Felixa keeps no copy.

## Envelope (shared with Phantom)
```
{"format":"felixa-hermit-numbers","v":1,"product":"hermit","exported":"<ISO time>","records":{"checks":[ ... ]},"sha256":"<hex>"}
```
`sha256` = SHA-256 hex of `JSON.stringify` of `records` with keys sorted, no spaces, non-ASCII escaped (the same canonical form as Phantom's `json.dumps(records, sort_keys=True, separators=(',',':'), ensure_ascii=True)`). Browser hashing uses `crypto.subtle.digest` (https and localhost); a small pure-JS SHA-256 is the fallback where it is missing (not verified inside the claude.ai artifact frame or on `file://`).

## Record v1 (one per check; numbers only)
No message text, no file name, no speaker names. About 330 bytes for a 180-message chat (about 385 worst case); 365 checks is about 120 KB.
```
{"v":1,"id":"hex8","created_at":"<ISO>","src":"engine"|"app",
 "n":int,"nr":int,"sp":int,"span_s":int,"days":int,"ex":int,
 "stg":[5 ints],"pk":0-4,"tpk":0-4,"tox":[4 ints],"hr":int,
 "emp":int,"cal":int,"res":int,"dem":0-4,"pat":int,"patc":int,
 "win":int,"wl":"one digit 0-3 per window","we":"one digit 0-9 per window"}
```
- `n` messages, `nr` read, `sp` number of speakers (a count), `span_s` time span, `days`, `ex` exchanges.
- `stg` counts of FEM stages S0 to S4, `pk` peak FEM stage, `tpk` toxic peak, `tox` toxic counts by stage, `hr` High Risk count, `emp`/`cal`/`res` DEM marks (empathy, calming, resolved), `dem` DEM level, `pat`/`patc` pattern count and strongest strength bucket.
- `win` is the window size used by the forecast; `wl` is the level (0 to 3) of each window and `we` its empathy count (capped at 9), so the forecast can be rebuilt from history.
- `created_at` is the check's own time; it is the key that makes a second import of the same report change nothing.

## Import rules (copied from Phantom, adapted)
1. `format` and `product` must match (`That is not a Felixa Hermit progress report` otherwise); `v` must be known.
2. Whole file at most 1.5 MB; at most 400 records.
3. Checksum mismatch: refused with "was changed or damaged after it was made".
4. Every field is re-cleaned against a fixed allow-list on the way in (types, ranges, string patterns for `wl` and `we`); anything unknown or text-like is dropped even from a sealed file.
5. A record dated more than 2 days in the future is refused; a record with the same `created_at` is skipped.
6. The import never touches the licence, settings or any chat.
7. Nothing is sent to the Master or the engine. The imported records live in page memory only (the same as results today) until the person downloads a new report.

## The report page
"Download report" and "Add an earlier report" side by side on the Reports page. The Reports page chart titles must stop using the chat's file name ("Your analysis of <file>"): use "Check 1, 2, ..." with the date.

## Forecast from history
Today `renderPred` reads only the open chat's windows. With imported records it can prepend the earlier checks' `wl`/`we` strings as extra history (a gap marker between checks so the chain does not link across checks) and pool the stage counts into the priors. Needs a design and tests; a leave-last-check-out evaluation is possible only once real history exists. The in-chat accuracy line stays whenever there are tests, and the 0-test `NaN` case shows no accuracy line (fixed separately).

## Retention
Hermit keeps no chat on disk or in localStorage. The only customer text it keeps is what a person uploads on the three manual pages (`felixa.man.<id>`) and the policies list; under a 30-day rule those would expire (not decided, not built). The licence token and settings are exempt.

## Open decisions (owner)
- Confirm the rules and build it.
- The manual-page uploads and policies: 30-day expiry yes or no.
- Whether the report may carry the forecast range as numbers (proposed: yes, as plain numbers in the records' sibling `derived` block, not part of the checksum).

## Tests to write when built
Envelope round trip, checksum mismatch refused, wrong product refused, allow-list drops text-like fields, duplicate `created_at` skipped, future date refused, size limits, no file name or speaker name anywhere in a generated file (a scan with a chat that has known names), 375 px layout of the two buttons.

## Notes from the build (numbers report and 30-day expiry)
Where: `hermit-app/index.html` (the block after `drawReports`, window.NR for tests), check `hermit-app/checks/numbers_report_check.js` (19 steps).
- **What works:** `Download report` and `Add an earlier report` side by side at the top of the Reports page (hidden when the plan's `results` option is off; the licence layer's hide rule and a guard in the handlers). The file is one HTML page with the sealed `<script type="application/json" id="hermit-numbers">` block; checksum over the canonical records (checked equal to the platform's SHA-256 and to Python's `json.dumps(sort_keys=True, separators=(',',':'), ensure_ascii=True)` form); SHA-256 uses `crypto.subtle` and a pure-JS fallback (the check runs with `subtle` removed). Import rules 1 to 7 as written; every record goes through one allow-list (`nrClean`) on the way in, so a sealed file cannot carry text; the next report is built from cleaned records only.
- **Export content:** the checks added from a report plus the live checks of this visit, one per `created_at`, oldest first, at most 400. The demo snapshot is never exported. A `derived` block (outside the checksum) carries the forecast chances and ranges of the latest check when the forecast is on screen; the report page shows them as "a chance with a range, not a promise".
- **Reports page:** bars are named "Check N, date" (and "(added from a report)"), never by the chat's file name; the demo snapshot is "Demo snapshot". Added checks are drawn as earlier bars (FEM, TEM, DEM); pattern names and the High Risk line still come from the latest check of this visit only.
- **Deviations from the spec text:**
  1. The record has no `src` field. Its values ("engine", "app") named the reading route, which no customer-visible file may do.
  2. `tpk`, `hr` and `dem` are `null` when that part was not read (the spec said 0 to 4). `days` is the number of distinct calendar days with a message (else the span in days).
  3. `id` is the first 8 hex digits of the SHA-256 of the record's canonical text without `id`.
  4. The refusal for another kind of file reads "That is not a Felixa Hermit report." (the spec said "progress report"); a record dated more than 2 days ahead is skipped and counted, not the whole file refused.
  5. Imported checks are page memory only (a reload forgets them, as the Reports note says); nothing is written to localStorage, the Master or the engine.
- **Forecast from history: not built.** `renderPred` is tied to one chat's windows (axes, the slider, the detail windows, the in-chat test); prepending earlier checks needs a new design for all of them, so it stays a later step. The in-chat accuracy line is unchanged (no NaN, no new claim).
- **30-day expiry:** `felixa.man.<id>` (the uploaded manual pages) now carries a saved-at time; at load and when a manual page opens, an upload older than 30 days is removed and one note is shown ("Your uploaded manual was removed after 30 days."). An entry saved before this change has no time and counts from the first time the page sees it. The manual page says "Uploads are kept on this device for 30 days." The licence token, settings and look are exempt. The policies list `hermit.policies.v1` is left alone on purpose: it holds only policy codes, category codes and on/off flags (ids must match a short code pattern), never text a person wrote.
- **Unverified:** a real phone and Safari; the pure-JS hash fallback inside the claude.ai artifact frame (it is tested with `crypto.subtle` removed, not inside that frame); saving through `window.claude` downloads (the same call the Deciphier download uses, not exercised); a report from a very long real chat (the size limits are tested with made-up records).
