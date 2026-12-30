# Contributing chats for training: the contract between the Hermit app and the Hermit master

The Hermit **master** is the owner dashboard (`owner-dashboard/`, port 8821, reached from outside through a tunnel). A **contributor** is a person using the Hermit app who agrees, once, that chats they choose may be used to improve Hermit. A **rater** is a person the owner invites to rate queued chats in Teach (Play mode). Contributors and raters are different people with different rights.

Both sides of this contract are built from this file. Change it only together.

## Rules that hold everywhere
- Opt-in. Nothing leaves the app until the person has agreed (the optional box on the terms screen, or Settings) AND taps "Share this chat" for that chat with the rights box ticked. The answer can be changed later in Settings.
- The agreement text and its version live on the master (`owner-dashboard/contribute_terms.md`) and are served by `GET /api/contribute/terms`. The app shows what the master serves. The master logs every give and every revoke (append only).
- Names are replaced inside the message text on receipt (shared function `namepseudo`, from PR #53), speaker labels become P1, P2 ...; contact details are masked. Stored text is the replaced text only. This is pseudonymisation, not anonymisation, and the terms say so.
- No private chat of the owner is ever used in tests, fixtures or docs. Made-up chats only.
- Do not change password length or the sign-in flags (test mode: `HERMIT_NO_2FA=1`, `HERMIT_MIN_PASSWORD=1`).
- No human-rater wording in docs. No accuracy claims.
- Everything new is OFF until the master address is configured (app) and `HERMIT_CONTRIBUTE=1` (master). With it OFF, every existing route and test behaves exactly as today.

## Master settings (environment)
| Variable | Meaning | Default |
|---|---|---|
| `HERMIT_CONTRIBUTE` | `1` turns the contribution routes on | off |
| `HERMIT_PUBLIC_URL` | the address people reach the master at (tunnel), used in e-mail links | `http://127.0.0.1:8821` |
| `HERMIT_CONTRIB_ORIGINS` | comma separated origins allowed by CORS (the hosted app, `http://127.0.0.1:8797`, `http://localhost:8797`) | the engine origins |
| `HERMIT_MASTER_EMAIL` | where master notices go | `play@felixagaming.com` |
| `HERMIT_MAIL_FROM` | sender | same as master e-mail |
| `HERMIT_CONTRIB_WORKER` | where shared chats are read: `local` (a thread in the master calls the engine) or `pull` (see Worker modes) | `local` |
| `HERMIT_WORKER_KEY` | the pull worker's key, 24 characters or more, not the ingest key; unset: the worker routes answer 404 | unset |
| `HERMIT_CLIENT_IP_HEADER` | optional: the header a proxy in front sets to the visitor's address, used by the per-address counters | unset |
| `HERMIT_SMTP_HOST`, `HERMIT_SMTP_PORT` (587), `HERMIT_SMTP_USER`, `HERMIT_SMTP_PASS`, `HERMIT_SMTP_TLS` (`starttls`, `ssl` or `none`) | sending credentials, never in the repo | unset |

With no SMTP host the mailer works in **outbox mode**: each message is written to `data/outbox/` and listed for the owner in Teach (nothing is lost, nothing is sent). Setting the SMTP variables switches to real sending without a code change.

## Routes on the master (all JSON; CORS for the allowed origins, `OPTIONS` answered)
`Authorization: Bearer <token>` is the contributor token from register.

1. `GET /api/contribute/terms` -> `{"version","text","hash"}`. `hash` is sha256 of `version + "\n" + text`.
2. `POST /api/contribute/register` body `{"consent": true, "terms_version", "terms_hash"}` -> `{"install_id": "INS-XXXXXX", "token": "<43 chars>"}`.
   - 400 if `consent` is not exactly `true`; 409 if version or hash is not the current one (client refetches terms).
   - Stores only the token hash, the consent log row (time, install id, version, hash, action `give`) and sends the **master notice** e-mail (time, install id, terms version; no personal data).
   - Rate limit: 10 per hour per IP (the IP is not stored).
3. `GET /api/contribute/status` (Bearer) -> `{"install_id","consented":true,"revoked":false,"shared_chats":n,"shared_windows":n,"terms_version","needs_reconsent":false}`. 401 for an unknown or revoked token.
4. `POST /api/contribute/chat` (Bearer) body `{"messages":[{"who","text","at"}], "rights": true}` -> `202 {"accepted":true,"chat_id","position":n}` or `200 {"accepted":true,"duplicate":true}` (same content already queued).
   - 409 when the sharing terms changed since this install agreed: nothing is taken until the person agrees again in Settings.
   - `rights` must be `true`. 4 to 20000 messages, each text at most 4000 characters, body at most 5 MB, at most 20 chats per install per day (429 after that).
   - The chat goes to an inbox table after name replacement. In `local` mode one background worker takes inbox chats one at a time through `teach_ingest.process` into pool `real:app`, with Ollama, and with Claude too for a chat shared under an agreement that names Claude (while the Claude login switch is on; every window is then kept); in `pull` mode the chat waits for a pull worker (see Worker modes). The route returns immediately; reading takes minutes. Each queued item is recorded in `contrib_items(install_id, item_id)`.
5. `POST /api/contribute/revoke` (Bearer) -> `{"revoked":true,"inbox_deleted":n,"items_deleted":n}`.
   - Cancels the token, deletes inbox chats not yet processed, deletes this install's queued items and the answers given to them, logs `revoke`, and sends a master notice. Trained model weights cannot be un-trained: the terms say so.
6. Owner only (signed-in session): `GET /api/teach/contributors` -> `{"installs":[{"install_id","consented_at","terms_version","chats","windows","revoked_at"}],"outbox":n}`; `GET /api/teach/outbox` -> unsent mails; `POST /api/teach/outbox/clear`.
7. Rater invites (existing `POST /api/teach/add` and `/api/teach/.../link`): after the link is made the master e-mails the rater: their rater ID (RTR-###), the link (`HERMIT_PUBLIC_URL` + `/reset.html?token=...`, valid 72 hours, sets their password and authenticator), one paragraph on what the work is, and the confidentiality line. The response gains `"emailed": "sent" | "outbox" | "failed"`. A rater sees a one-time confidentiality agreement the first time they open Teach and cannot answer until they accept it (stored in the dashboard database).

## Worker modes and the worker routes
`HERMIT_CONTRIB_WORKER=local` (default) is the behaviour above: a thread in the master reads the inbox through the engine at `HERMIT_ENGINE_URL`. `HERMIT_CONTRIB_WORKER=pull` starts no such thread. Chats stay `pending` until a pull worker takes them: `owner-dashboard/pull_worker.py`, run on the computer that has Ollama and the Hermit engine (the master, for example on a public host, cannot reach it). The worker reads each chat with the same code (`teach_ingest.process` with a `sink`, Ollama, and Claude for a chat marked for it; `pending?claude=1` says this computer reads with both) and sends the windows back; the master stores them with `T.add_item`, in pool `real:app`, and records `contrib_items`. Setup and use: `owner-dashboard/PULL_WORKER.md`.

The worker routes need `X-Hermit-Worker-Key: <HERMIT_WORKER_KEY>` (compared in constant time; rate limited per address: 120 calls a minute, and after 20 wrong keys in 10 minutes 429). The key works on these three routes only, and neither the ingest key nor a contributor token works on them. With no `HERMIT_WORKER_KEY` set, or with `HERMIT_CONTRIBUTE` off, all three answer 404. They send no CORS headers; a request with an `Origin` header gets 403, `OPTIONS` gets 404. A wrong or missing key is 401.

8. `GET /api/contribute/inbox/pending?limit=N` (N from 1 to 5, default 1; 400 otherwise) -> `{"chats":[{"chat_id","messages":[{"who","text","at"}]}]}`. Leases up to N pending chats, oldest first, for 30 minutes (state `leased`, lease expiry stored). The text is the masked text only; the install id is never sent. A lease that runs out ends: the chat becomes `pending` again and the try is counted; the third failed try (this, or `fail`) marks the chat `failed` and drops its text. A chat is never leased twice at once.
9. `POST /api/contribute/inbox/complete` body `{"chat_id","items":[{"id","source","messages","a","b","reader_a","reader_b","pattern","stages","suggestions"}],"stats":{...}}` -> `200 {"ok":true,"added":n,"skipped":n}`.
   - Each item is checked like `POST /api/teach/items` checks one, and the whole call is refused with 400, storing nothing, if any item is not valid: `id` is `app-` and 24 hex characters, `source` is `real` (or `real:app`), 2 to 60 messages, marks inside the window, `stages` of 0 to 4 per message, `reader_a` is `ollama` or `rules`, `reader_b` is `ollama`, `rules` or `claude` (`claude` only for a chat marked for it), `pattern` is empty, `none` or a pattern library key. At most 2000 items and 6 MB. Consent is set by the master (the contributor's logged consent); a known answer (`gold`) cannot be sent.
   - Stored with `T.add_item` exactly as the in-process worker stores a window (text masked again by the master's own mask), then recorded in `contrib_items(install_id, item_id)`. The inbox row is marked `done` and drops its text. A window another install also sent is skipped (`skipped`) and stays linked to both.
   - Repeating a complete for a `done` chat answers `200 {"ok":true,"already_done":true}` and changes nothing. If the install was revoked in the meantime (token revoked, inbox row gone) the answer is 410 and nothing is stored, so a chat revoked while the worker was reading never lands. A chat that is not waiting for a worker (for example `failed`) is 409.
   - `stats` are counts the worker reports (integers only); they are logged as numbers.
10. `POST /api/contribute/inbox/fail` body `{"chat_id","reason"}` -> `200 {"ok":true,"released":true,"state":"pending"|"failed"}`. `reason` is a short code (`[a-z0-9_.-]`, 1 to 40 characters, never text from the chat); other values are 400. Counts a try and releases the lease; the chat is offered again after 10 minutes, or marked `failed` after the third try. The reason `no_windows` (the chat has no window of 4 messages) marks it `failed` at once. A repeat for a chat that is no longer leased counts nothing (`released: false`); an unknown chat is 410. Codes the pull worker sends: `no_reader`, `engine_unreachable`, `engine_error`, `engine_timeout`, `engine_failed`, `no_windows`, `rejected`, `stopped`, `error`.

`GET /api/teach/contributors` (owner) also carries `"inbox":{"waiting","reading","failed","done","mode"}`, and a `leased` chat counts as pending.

## The app (`hermit-app/index.html`)
- Master address: first `<meta name="hermit-master" content="...">`, then `localStorage["hermit.master.url"]` (set from a `?master=` address in the URL), then, when the page is served by an engine, `GET /api/contribute/config` on the engine -> `{"master_url"}` (from the engine variable `PTB_MASTER_URL`), then, in the signed-in full app, `GET /api/gate/sharing` -> `{"master_url"}` (the server itself, or null when this organization may not share). No address: the whole feature is hidden.
- Engine CSP: when `PTB_MASTER_URL` is set, `connect-src` of the engine's page headers also allows that one origin.
- The question is asked once, as an optional box under the three on the terms screen (never ticked in advance, never required; `terms.py`). It links to the sharing terms (`/legal/training`, `/legal/training-phantom`). A tick makes the server register the install and the accept screen keeps `install_id` and `token` in `localStorage` (`hermit.contrib`). The apps show no window of their own later; Settings can change the answer. A plan without `teach`, and a VIP one, are not asked.
- After an analysis, for a person who agreed: a card "Share this chat to improve Hermit" with the rights box and a button. States: sending, queued, already shared, master not reachable (retry button; nothing is kept in the browser after a failure).
- Settings: "Sharing for training": agreed or not, the short install id, "Change my answer", and "Stop sharing and delete what I shared" (confirm, then revoke).
- Phone width, keyboard use, plain language, no external requests except to the master address.
