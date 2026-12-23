# Handoff: Felixa Master, pricing, Environment Setup, onboarding and teaching (status 2026-11-27)

Written so another chat can continue without the original conversation. Branch `hermit-master` of `FelixaHealth/Felixa-Hermit` (pushed, head `1f77e11`). The pull request is not opened: `gh pr create` and the API were refused from the cloud session. Open it by hand. Source session: `session_015w7CVWesKt4S9caWLsR9bJ` (same account, readable with `list_events`).
Read `HANDOFF_ACCURACY_AND_ENGINE.md` first for the engine and accuracy work. This file covers what came after.

## Rules the owner set
- Hermit only. Keep the owner's name, e-mail and project details out of requests to outside services.
- Design: minimal text and buttons, no empty space, no scrolling where possible, no layout jumps, 28px controls, one row per item, no in-panel title or question headings, nothing "locked", an admin confirms before removing or saving a change.
- Writing: direct, active voice, concrete, no filler, no negation framing. Say what is unmeasured.
- Ollama stays on the owner's Mac and must always work (the dashboard keeps it running). The Claude login is for testing with made-up chats only; production needs API keys.
- No margin on AI cost. Environment Setup is a service and has margin.

## What is built (`owner-dashboard/`, 110 tests pass)
- **Felixa Master** (owner screens): Master, Price, Distribution tabs. Anonymous install, first-open and Deciphier pings (`POST /api/events`), app and engine versions, reader in use, last active per workplace, activity feed, audit log (sign-ins included), Ollama status with a Fix button.
- **Price:** one monthly fee that follows usage, Live and Reports apart, 15 engines, optional per-1,000-message fee, Deciphier one-time $19.99 (optional; free with a paid Hermit; no trial), purchases recorded by the owner. Trial organizations are not billed.
- **Environment Setup** (optional add-on, off by default, per organization): $5 per setup (`environment_per_use_cents` 500). Free sources first (Wikidata, then Wikipedia; people refused), optional paid Brave search (`HERMIT_BRAVE_KEY`). Each organization admin connects YouTube, Twitch and Reddit keys under Sources in the organization panel. Only aggregated text comes back. Routes: `/api/addons`, `/api/addoncheck`, `/api/environment/lookup`, `/api/orgs/<id>/sources`.
- **Keys at rest:** encrypted (`vault.py`, standard library). Master key `HERMIT_VAULT_KEY` or `vault.key`. Back up the database and the key apart.
- **App** (`hermit-app/index.html`): pings off unless `<meta name="hermit-master" content="URL">` is set; Do Not Track respected.
- **Deploy** (`deploy/`): Docker Compose, Caddy, backup script. The images were never built (no Docker in the build environment).

## Open decisions (owner)
1. Provider prices: the app lists Haiku 0.1/0.5 and Sonnet 2/10, `pricing.json` lists 1/5 and 3/15. Pick one pair.
2. Usage fee: per-1,000-message fee or pass-through (today: pass-through, 0% markup).
3. Pilot controls: BUILT (head after 17c4fd4). Real Pause, trial end date (28 days default), monthly cost cap, New organization form, per-organization teaching consent (`store.teaching_consent`). See `owner-dashboard/README.md`, section Pilot controls.
3b. Models API: BUILT (`POST /api/models`, `/api/models/active`, Models tab). Contract: `docs/MODELS_API_CONTRACT.md` on `finetune-integration`.
4. Teaching from live use (proposed, not built): per-organization consent, off by default; moderator verdict (AI right, partly, wrong, unsure) and the fix on each flag; masked windows into the teach queue; owner confirms; fine-tune on the Mac; load into Ollama; measure on held-out rows. Plan: `accuracy/MODERATION_TO_TRAINING.md`. Open question: may masked live text go to Claude or OpenAI as a second reader (suggested: not yet).
5. OpenAI as a second teacher reader in Teach (today: Claude or word rules only).
6. A trust and safety company (Firstcheck) wants a pilot. Needs the pilot controls above, a hosted server, and a signed agreement (confidentiality, label ownership, data processing, end date, no training a competing system). Do not hand them the app file or the engine.

- **Onboarding checklist:** BUILT (`onboarding.py`, Setup column, Getting started panel).
- **Gold look switch in the app:** BUILT in `hermit-app/index.html` (sidebar Gold button, `html.hm`, off by default, pixel-identical when off). The live claude.ai app was NOT changed; a separate preview artifact carries it. The live app is about 390 KB larger than the repo file, so the repo copy is behind it.

- **E-mail:** BUILT, off until SMTP is set (`mailer.py`): invitation e-mail, owner-triggered reminder, `manage.py remind` for a daily job. Not tested against a real mail server.
- **Gold look** is now the default in `hermit-app/index.html`; the Gold button switches it off.

- **App gateway:** BUILT (`owner-dashboard/gateway.py`): the Hermit app on its own address, an access code per organization (App access in the organization panel), Pause, trial end and cap enforced, the owner's reader, only the pilot's routes, every read counted per organization. See `deploy/README.md`.

- **Railway:** root `Dockerfile`, `railway/start.sh`, `.railway/railway.ts`, `deploy/RAILWAY.md` (one service: engine + dashboard + app gateway, volume at /data). Order: Master with the training lab and the app first, Felixa Community Check later as its own service.

## Not built
App connection to `/api/environment/lookup` (the app's Research with AI is a sample that works on pasted text); alert e-mails; update notice; payment collection; the fine-tuning step itself; the deployed dashboard address (pings and Environment need it).

## How to run
`cd owner-dashboard && python3 server.py`; demo data with `HERMIT_DEMO=1`. Tests: `python -m pytest -q tests`. Engine and deploy steps: `HANDOFF_ACCURACY_AND_ENGINE.md`, `deploy/README.md`, `owner-dashboard/README.md`.


## Payments (decided 2026-12-03, not built yet)
- The **organization** pays, one monthly invoice per organization (not per person). Every new organization starts as a **Trial** (28 days, free); the owner changes it to **Active** when it becomes a customer.
- Set up payments **after everything else is done**. Master already counts the use and works out the monthly fee (`store.billing`, the Price tab); what is missing is collecting the money (a provider such as Stripe) and invoices.
- Plan when it is built: at month end Master makes one invoice per Active organization; a paid invoice keeps it Active; an unpaid one past a grace period sets it to Paused (the Hermit page then asks for a new code). The owner approves charges at first.
- The Hermit app installs from its welcome page before anyone has a code; opened later it asks for a code or an account (individual accounts come from Master's invitations, which the app's Members page now makes too; an account signs in with e-mail, password and the 6-digit passcode of its authenticator app).
