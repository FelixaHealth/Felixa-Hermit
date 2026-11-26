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

Set `HERMIT_VERSION`, `HERMIT_LATEST_VERSION` (and `HERMIT_ENGINE_VERSION`) at each release so Hermit Master can show who is behind. Put the dashboard address in the `hermit-master` meta tag of the app you publish to switch on install and open pings.
