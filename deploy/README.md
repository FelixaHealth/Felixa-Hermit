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
2. Point DNS (A records) for two names at the server: `HERMIT_DOMAIN` (Hermit Master) and `HERMIT_APP_DOMAIN` (the Hermit app, for example `app.` in front of the first).
3. `git clone` this repo (branch `accuracy-harness` or its merged successor), `cd deploy`, `cp .env.example .env`, and fill it in (a `PTB_ACCESS_CODE` of 10 or more characters, which is the lock on the Hermit app; long random `HERMIT_INGEST_KEY`, `HERMIT_SECRET` and `HERMIT_VAULT_KEY`: copy the vault key somewhere other than the server and the database backups, because without it the stored keys cannot be read; `OLLAMA_URL=http://<mac-tailscale-name>:11434`).
4. `docker compose up -d --build`
5. First owner: `docker compose exec dashboard python3 manage.py create-owner you@company.com`
6. Check every link: `python3 ../owner-dashboard/check_setup.py --dashboard https://<domain> --engine http://127.0.0.1:8795 --ingest-key=<key> --ollama http://<mac-tailscale-name>:11434` (run it on the server).
7. Backups: add `0 3 * * * /path/to/deploy/backup.sh` to cron.

## Things to know
- Data location: chat text goes from the server to the Mac for AI reading and is not stored; the dashboard keeps numbers only. If EU chats must stay in the EU, an EU server reading through a Mac outside the EU does not meet that. Either keep the EU region on the word rules (`HERMIT_READER=rules`) or put Ollama on an EU machine.
- The Claude login is switched off here (`HERMIT_CLAUDE_LOGIN=0`). It is for testing with made-up chats only.
- Not tested here: the Docker images (no Docker daemon in the build environment); the compose file validates. Everything else was run directly on Linux.

## Where the Hermit app lives
The engine serves the Hermit app (the `hermit-app` folder) at `/` of `HERMIT_APP_DOMAIN`, on the same address as its `/api`, so "Analyse a chat" works and the app installs from that address (one folder, one origin: `index.html`, `manifest.webmanifest` as `application/manifest+json`, `sw.js` and `icons/`; page files are sent with `Cache-Control: no-cache`, so an update shows at once; `.py`, `.md` and dot files are never served).
- **The lock.** The engine's own gate: with `PTB_ACCESS_CODE` set, every visitor needs the code once (`login.html`, a cookie for a year, 5 wrong tries lock an address for 10 minutes). This is one shared code for pilots, not accounts. Anyone with the code can read everything the app can read, and the engine does not count usage per organization, so Pause, caps and billing in Hermit Master do not reach it.
- **For paying customers** the app should talk to the engine through Hermit Master (sign-in, per-organization numbers, Pause and caps). That gateway is not built.
- **The install pings.** Set `<meta name="hermit-master" content="https://HERMIT_DOMAIN">` in `hermit-app/index.html` so installs and opens reach Hermit Master (cross-origin pings are allowed).
- **A static copy of the app** (the seven files on any static host) installs and opens but cannot analyse a chat: there is no engine behind it. It also lives on another origin, so people who installed it from there must install again when the app moves to its final address.
- **Railway** builds one service from one Dockerfile, so this compose file does not run there as it is, and Railway has no private network to the Mac by default. A plain server is the tested plan.
- Not tested here: the Docker build and Caddy. The login flow, the file types and the cache headers were tested on a copy laid out like the image.
