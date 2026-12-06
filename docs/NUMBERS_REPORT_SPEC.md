# Hermit numbers report and import (DRAFT, not built)

Status: a proposal. The owner has not confirmed it to the Hermit chat, so nothing here is built. It follows the shape the Phantom chat built (draft PR #10 in Felixa-Phantom) so both apps behave the same, and keeps Hermit's own record fields.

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
