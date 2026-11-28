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
2. Point DNS (an A record) for the region's domain at the server.
3. `git clone` this repo (branch `accuracy-harness` or its merged successor), `cd deploy`, `cp .env.example .env`, and fill it in (long random `HERMIT_INGEST_KEY`, `HERMIT_SECRET` and `HERMIT_VAULT_KEY`: copy the vault key somewhere other than the server and the database backups, because without it the stored keys cannot be read; `OLLAMA_URL=http://<mac-tailscale-name>:11434`).
4. `docker compose up -d --build`
5. First owner: `docker compose exec dashboard python3 manage.py create-owner you@company.com`
6. Check every link: `python3 ../owner-dashboard/check_setup.py --dashboard https://<domain> --engine http://127.0.0.1:8795 --ingest-key=<key> --ollama http://<mac-tailscale-name>:11434` (run it on the server).
7. Backups: add `0 3 * * * /path/to/deploy/backup.sh` to cron.

## Things to know
- Data location: chat text goes from the server to the Mac for AI reading and is not stored; the dashboard keeps numbers only. If EU chats must stay in the EU, an EU server reading through a Mac outside the EU does not meet that. Either keep the EU region on the word rules (`HERMIT_READER=rules`) or put Ollama on an EU machine.
- The Claude login is switched off here (`HERMIT_CLAUDE_LOGIN=0`). It is for testing with made-up chats only.
- Not tested here: the Docker images (no Docker daemon in the build environment); the compose file validates. Everything else was run directly on Linux.
