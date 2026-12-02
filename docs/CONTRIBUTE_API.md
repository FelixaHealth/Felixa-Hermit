# Contributing chats for training: the contract between the Hermit app and the Hermit master

The Hermit **master** is the owner dashboard (`owner-dashboard/`, port 8821, reached from outside through a tunnel). A **contributor** is a person using the Hermit app who agrees, once, that chats they choose may be used to improve Hermit. A **rater** is a person the owner invites to rate queued chats in Teach (Play mode). Contributors and raters are different people with different rights.

Both sides of this contract are built from this file. Change it only together.

## Rules that hold everywhere
- Opt-in. Nothing leaves the app until the person has agreed (first run) AND taps "Share this chat" for that chat with the rights box ticked. The first-run agreement can be refused and changed later in Settings.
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
   - `rights` must be `true`. 4 to 20000 messages, each text at most 4000 characters, body at most 5 MB, at most 20 chats per install per day (429 after that).
   - The chat goes to an inbox table after name replacement. One background worker takes inbox chats one at a time through `teach_ingest.process` into pool `real:app`, with the Claude box OFF (local Ollama only). The route returns immediately; reading takes minutes. Each queued item is recorded in `contrib_items(install_id, item_id)`.
5. `POST /api/contribute/revoke` (Bearer) -> `{"revoked":true,"inbox_deleted":n,"items_deleted":n}`.
   - Cancels the token, deletes inbox chats not yet processed, deletes this install's queued items and the answers given to them, logs `revoke`, and sends a master notice. Trained model weights cannot be un-trained: the terms say so.
6. Owner only (signed-in session): `GET /api/teach/contributors` -> `{"installs":[{"install_id","consented_at","terms_version","chats","windows","revoked_at"}],"outbox":n}`; `GET /api/teach/outbox` -> unsent mails; `POST /api/teach/outbox/clear`.
7. Rater invites (existing `POST /api/teach/add` and `/api/teach/.../link`): after the link is made the master e-mails the rater: their rater ID (RTR-###), the link (`HERMIT_PUBLIC_URL` + `/reset.html?token=...`, valid 72 hours, sets their password and authenticator), one paragraph on what the work is, and the confidentiality line. The response gains `"emailed": "sent" | "outbox" | "failed"`. A rater sees a one-time confidentiality agreement the first time they open Teach and cannot answer until they accept it (stored in the dashboard database).

## The app (`hermit-app/index.html`)
- Master address: first `<meta name="hermit-master" content="...">`, then `localStorage["hermit.master.url"]` (set from a `?master=` address in the URL), then, when the page is served by an engine, `GET /api/contribute/config` on the engine -> `{"master_url"}` (from the engine variable `PTB_MASTER_URL`). No address: the whole feature is hidden and the app behaves as today.
- Engine CSP: when `PTB_MASTER_URL` is set, `connect-src` of the engine's page headers also allows that one origin.
- First run (feature on, no stored answer): a modal "Help improve Hermit?" with the terms text from the master, buttons "No thanks" and "Yes, I agree". "No thanks" is remembered and never blocks the app. "Yes" calls register and stores `install_id` and `token` in `localStorage` (`hermit.contrib`).
- After an analysis, for a person who agreed: a card "Share this chat to improve Hermit" with the rights box and a button. States: sending, queued, already shared, master not reachable (retry button; nothing is kept in the browser after a failure).
- Settings: "Sharing for training": agreed or not, the short install id, "Change my answer", and "Stop sharing and delete what I shared" (confirm, then revoke).
- Phone width, keyboard use, plain language, no external requests except to the master address.
