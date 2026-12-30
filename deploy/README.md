# Deploying Hermit: dashboard + engine in the cloud, Ollama on the owner's Mac

Per region (run the same steps once for the EU and once for the US, each with its own domain and `.env`):

```
Browser --HTTPS--> Caddy --> dashboard (127.0.0.1:8810) --> engine (127.0.0.1:8795) --Tailscale--> Ollama on the Mac (:11434)
```
Only Caddy is public. The engine and dashboard listen on 127.0.0.1. Ollama has no password, so it is reachable only over the private Tailscale network.

## 1. The Mac (Ollama stays here)
1. Install Tailscale on the Mac and sign in. Note the Mac's Tailscale name (for example `felixas-mac`) and its `100.x.y.z` address.
2. Make Ollama listen on the Tailscale address only: `launchctl setenv OLLAMA_HOST "100.x.y.z:11434"`, then quit and reopen Ollama. Check: `curl http://100.x.y.z:11434/api/tags` lists your models (`qwen2.5:14b` is installed).
3. Keep the Mac awake and online while Hermit reads chats (System Settings, Energy: prevent sleep; or `caffeinate -s`).
4. If the Mac is off, the engine cannot reach Ollama. With `HERMIT_READER=auto` Hermit falls back to the word rules; set `HERMIT_READER=ollama` to refuse reading instead.

## 2. The server (per region)
1. Create a small Linux server (2 vCPU, 4 GB is enough for the dashboard and engine; the AI model runs on the Mac). Install Docker and Tailscale, and join the same Tailscale network. In the Tailscale access rules, let the server reach only the Mac on port 11434.
2. Point DNS (A records) for two names at the server: `HERMIT_DOMAIN` (Felixa Master) and `HERMIT_APP_DOMAIN` (the Hermit app, for example `app.` in front of the first).
3. `git clone` this repo (branch `accuracy-harness` or its merged successor), `cd deploy`, `cp .env.example .env`, and fill it in (long random `HERMIT_INGEST_KEY`, `HERMIT_SECRET` and `HERMIT_VAULT_KEY`: copy the vault key somewhere other than the server and the database backups, because without it the stored keys cannot be read; `OLLAMA_URL=http://<mac-tailscale-name>:11434`).
4. `docker compose up -d --build`
5. First owner: `docker compose exec dashboard python3 manage.py create-owner you@company.com`
6. Check every link: `python3 ../owner-dashboard/check_setup.py --dashboard https://<domain> --engine http://127.0.0.1:8795 --ingest-key=<key> --ollama http://<mac-tailscale-name>:11434` (run it on the server).
7. Backups: add `0 3 * * * /path/to/deploy/backup.sh` to cron.

## Things to know
- Data location: chat text goes from the server to the Mac for AI reading and is not stored; the dashboard keeps numbers only. If EU chats must stay in the EU, an EU server reading through a Mac outside the EU does not meet that. Either keep the EU region on the word rules (`HERMIT_READER=rules`) or put Ollama on an EU machine.
- The Claude login is switched off here (`HERMIT_CLAUDE_LOGIN=0`). It is for testing with made-up chats only.
- Not tested here: the Docker images (no Docker daemon in the build environment); the compose file validates. Everything else was run directly on Linux.

## Where the Hermit app lives, and the gateway
Customers open the app at `HERMIT_APP_DOMAIN` (for example `app.` in front of the Felixa Master name). Caddy sends that name to the dashboard, whose **gateway** (`owner-dashboard/gateway.py`) is the only public door to the app and the engine. The engine stays on 127.0.0.1 and holds the app's files; the gateway forwards to it. No new service, no extra cost: it runs inside the dashboard.

What a customer sees: the app address, one box for the access code, then the app. It can be installed from there (the manifest, `sw.js` and icons are served without the code, because a browser asks for them before it signs in).

What the owner does: in Felixa Master, open an organization. **App access** shows the address and that organization's code (for example `pond-crane-heron-6403`), with Copy and New code. Send the address and the code to the customer. A new code signs everyone out of the old one.

What the gateway enforces for every request:
- **Pause, an ended trial and the monthly cap.** Pause or an ended trial closes the app at once; the cap stops new reads (looking at old results still works).
- **The owner's reader.** Every read uses the reader the owner chose (Ollama, else word rules), whatever the page asked for. Nothing leaves for Anthropic through the gateway.
- **Only what the pilot needs:** open the app, upload a chat, read it, see the result, delete the upload, upload and read a source with the word rules. Scraping, keys, live push and the engine's other routes answer "not part of the pilot yet". The dashboard is not reachable from the app address.
- **Nothing shared between organizations.** An upload, a source or a job belongs to the organization that made it (kept in memory; a restart of the dashboard forgets them, and a chat is deleted after its read anyway). The exception is a file a person adds, on a server with `PTB_KEEP_UPLOADS=1` (the Dockerfile sets it): its text stays in `<data>/engine/added/` and whose it is in `<data>/added.db`, until the person removes it, at most 50 files an organization.
- **Every finished read is counted** for its organization (messages, flags, people, reader), so it shows in Felixa Master, the Setup checklist and billing. Only numbers; no chat text.
- **A login lock.** 5 wrong codes lock one address for 15 minutes, and 40 wrong codes from anywhere pause the login for a few minutes.

Limits: the code is one per organization, not accounts; anyone who knows it gets in. The install pings need `<meta name="hermit-master" content="https://HERMIT_DOMAIN">` in `hermit-app/index.html`. A static copy of the app on another host opens but cannot analyse (no engine behind it), and people who install it there must install again when the app moves. Railway builds one service from one Dockerfile and has no private route to the Mac, so this compose file does not run there as it is.
Not tested here: the Docker build and Caddy. The gateway was tested with a fake engine (10 tests) and end to end with the real engine and a browser: wrong code, right code, app loads, upload, read, result, keys and scraping refused.
