# Deploying Felixa Hermit (not on a personal computer)

The dashboard is Python standard library only. One container, one volume, HTTPS in front.

1. Build: `docker build -t felixa-hermit owner-dashboard`
2. Run: `docker run -d --name hermit -p 8810:8810 -v hermit-data:/data -e HERMIT_INGEST_KEY=... -e HERMIT_SECRET=... felixa-hermit`
3. Put HTTPS in front (host platform, Caddy or nginx). `HERMIT_SECURE=1` is set in the image and requires HTTPS.
4. First owner: `docker exec -it hermit python3 manage.py create-owner you@company.com`
5. Monitoring: `GET /healthz`.
6. Back up the `/data` volume (database, secret.key, ingest.key). Keys are mode 0600.

## The engine
The dashboard stores numbers only. It reads engine status from `HERMIT_ENGINE_URL` (default `http://127.0.0.1:8795`).
The engine (`felixa_fem`, `felixa_safety`, PTB app) is not in any repository yet, and the AI reader needs a model server (Ollama).
To run away from a personal computer, the engine needs: (a) its code in a repository, (b) a server with enough memory for the reader model (qwen2.5:14b about 10 GB, 32b about 20 GB, or a GPU), (c) `HERMIT_ENGINE_URL` pointing to it over a private network.
Without the engine the dashboard still runs; chat analysis reports "The engine is not reachable".

## Check the whole setup
`python3 check_setup.py --dashboard https://hermit.example.com --engine http://ENGINE:8795 --ingest-key=KEY --ollama http://OLLAMA:11434`
Prints PASS, WARN or FAIL per link (dashboard, ingest key, engine, AI reader, Ollama model). Exit code 1 on any required failure. Changes nothing.

Set `HERMIT_VERSION`, `HERMIT_LATEST_VERSION` (and `HERMIT_ENGINE_VERSION`) at each release so Felixa Master can show who is behind. Put the dashboard address in the `hermit-master` meta tag of the app you publish to switch on install and open pings.
## The master (contributions from the Hermit app)
Off by default. To run the dashboard as the master on your own computer, with a tunnel for the app:
1. `cp master.env.example master.env`, fill it in (the file is git-ignored; never put it in the image or the repository).
2. `./run_master.sh`. It sets `HERMIT_CONTRIBUTE=1` and port 8821, starts `cloudflared tunnel --url http://127.0.0.1:8821` when `cloudflared` is installed (macOS: `brew install cloudflared`), and prints the tunnel address and the `?master=` link for the app. It installs nothing.
3. A quick tunnel changes its address every time. For a stable address use a named tunnel on a domain you control and set `HERMIT_PUBLIC_URL` to it (the address goes into invite e-mails). Keep `HERMIT_CONTRIB_ORIGINS` to the pages that host the app.
4. Mail: set `HERMIT_SMTP_HOST`, `HERMIT_SMTP_PORT`, `HERMIT_SMTP_USER`, `HERMIT_SMTP_PASS`, `HERMIT_SMTP_TLS` (Gmail: smtp.gmail.com, 587, starttls, an app password; or the SMTP details of a transactional service). Without a host, mails wait in the outbox in Teach, Data, and nothing is sent.
5. In Docker: pass the same variables with `-e`; the app is reached through your HTTPS front end instead of a tunnel. Back up the data volume as before: it now also holds `data/outbox/` (invite links, so keep it private), the contributor tables in `teach.db`, and the consent log.
6. Retention: shared chats stay until the person revokes or you delete them. Revoking removes the queued windows and the answers given to them; a training file exported earlier and a model trained on it keep what they learned (trained weights cannot be un-trained). Say so to the people who contribute; the terms text does.
