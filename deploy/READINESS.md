# Readiness check, 2026-11-28

> Older record. The current deploy steps are in `RAILWAY.md` (Railway, Cloudflare tunnel, Resend mail, the licence layer, Manage Access). Treat the test counts below as history: the Master suite had 837 tests on 2026-12-11 and passed. The parts listed under "Not tested here" are still not tested from this environment (real phones, real HTTPS on Railway, real mail delivery, a Docker build).

What was run, what passed, what was not tested. Read it before the first deployment.

## Passed
| Check | Result |
|---|---|
| Dashboard tests (`owner-dashboard/tests`) | 129 passed |
| Dashboard together with the Accuracy chat's branch `finetune-integration` (merged in a scratch copy, 2 small conflicts resolved) | 157 passed |
| Engine tests (FEM, TEM, DEM, Hermit reader, safety, escalation adapter) | 960 passed. The full engine suite (about 22,000) was not run. |
| `check_setup.py` against a running engine and dashboard | OK (Ollama not present: word rules are the backup) |
| End to end: sign in with password and authenticator code, upload a chat, engine reads it, numbers recorded | Works. The chat's words are not in the database. |
| Models endpoint against the Accuracy chat's real sender (`publish_model.py`) | A passing run is stored and made live, a failing run is stored and not made live |
| Dashboard from a clean copy of the repository with only the standard library (what the Docker image holds) | Starts, `/healthz` answers, login and static files served |
| Security basics | Every owner route answers 401 without a session, every machine route 401 without the key, CSP and frame headers set, no secrets in the repository, `.dockerignore` keeps data, keys and `.env` out of the images |
| `docker compose config` with a filled `.env` | Valid; a missing `HERMIT_VAULT_KEY` is refused |
| Live app (artifact `1dbadaa4`, version `1795791778-0a4a`) | Same file as branch `hermit-app-gold-live`; Gold on by default; logo opens Welcome; Escalation tab shows 39 patterns; no page errors |

## Added after the first check: the Hermit app on its own address, through a gateway
Customers open the app at `HERMIT_APP_DOMAIN`; the dashboard's gateway lets them in with an access code per organization and applies Pause, trial end and the cap, the owner's reader, a short list of allowed routes, and counts every read for its organization. Tested with a fake engine (10 tests) and end to end with the real engine and a browser: signed-out visitors see the code page, a wrong code is refused, the right code opens the Gold app, an upload is read and counted, keys, scraping and the dashboard are refused, the Master tab shows the read. Found on the way: behind Caddy every visitor looked like 127.0.0.1, so five wrong sign-ins from anyone would have locked everyone out of the dashboard for 15 minutes; the real address from `X-Forwarded-For` is now used when the request comes from this machine. See "Where the Hermit app lives, and the gateway" in `README.md`.

## Railway
A root `Dockerfile` builds one container (engine, dashboard with the training lab screens, the Hermit app behind the gateway); `railway/start.sh` starts it, the health check is set in Railway (kept in `.railway/railway.ts`), and `deploy/RAILWAY.md` has the steps. Run end to end on a copy laid out like the image: owner created from two variables, engine and dashboard up, app opened through the gateway with a code, a chat uploaded and read, counted for its organization, no chat words in the database. Added for it: `HERMIT_TRUST_PROXY` (visitor address behind the platform's proxy) and `HERMIT_OWNER_EMAIL` / `HERMIT_OWNER_PASSWORD` (first owner without a terminal). Not tested: the Railway build and domains; reads use word rules there until Ollama is reachable.

## Not tested here
- **Docker images were not built** (no Docker daemon in the build environment). Build and start them once on a cheap server before any customer.
- HTTPS through Caddy, Tailscale, and Ollama on the Mac with the real model.
- Sending real e-mail (SMTP).
- The app inside claude.ai after the Gold update was checked in a local browser only.
- Accuracy against human labels does not exist yet (silver labels only).

## Fixed during this check
- The dashboard container did not get `OLLAMA_URL`, so Felixa Master would have shown Ollama as down. Added, with the watchdog off for a remote Ollama.
- `HERMIT_VAULT_KEY` was not in the compose file, so the vault key would have lived next to the database. It is now required in `.env`.
- Ollama advice no longer tells the owner to install Ollama on the server when it runs on the Mac.
- The live model's stored record can no longer be overwritten with a failed gate.

## Before the first customer
1. Fill `.env` (copy `.env.example`): domain, Ollama address, ingest key, secret, vault key. Copy the vault key somewhere else.
2. `docker compose up -d --build`, `manage.py create-owner`, then `check_setup.py`.
3. Set `<meta name="hermit-master" content="https://your-address">` in the app, so install pings reach Felixa Master.
4. Open and merge: `hermit-master` (dashboard), PR #8 (Accuracy), `hermit-app-gold-live` (live app look). Merge order: PR #8 first, then `hermit-master` (resolve `demo.py` and `server.py`: keep both sides), then the app branch.
5. Cron: `deploy/backup.sh` nightly, `manage.py remind` daily if e-mail is on.
6. Pilot controls are in: create the customer as Trial (28 days), set a monthly cap, use Pause to cut access at once.

## Decisions still open
Provider prices (Haiku and Sonnet differ between the app and `pricing.json`), per-1,000-message fee or pass-through, whether masked live text may go to a second AI reader, the lexicon licence check before anything is shipped to customers.
