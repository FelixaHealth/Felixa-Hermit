# One container for Railway (and any host that runs one Dockerfile): Hermit Master with the training lab (Teach, Models), the engine, and the Hermit app behind the gateway.
# Build context: the repository root. Railway finds this file by itself. The docker compose setup in deploy/ keeps using engine/Dockerfile and owner-dashboard/Dockerfile.
FROM python:3.12-slim
WORKDIR /app
# The Claude and Codex (OpenAI) commands, for the owner's testing logins in Hermit Master. If this step fails the build goes on without it (the Claude light then stays orange).
ENV PATH="/opt/node/bin:${PATH}"
RUN (apt-get update && apt-get install -y --no-install-recommends ca-certificates curl xz-utils && A=$(dpkg --print-architecture | sed 's/amd64/x64/') && curl -fsSL "https://nodejs.org/dist/v22.12.0/node-v22.12.0-linux-$A.tar.xz" | tar -xJ -C /opt && ln -s "/opt/node-v22.12.0-linux-$A" /opt/node && /opt/node/bin/npm install -g @anthropic-ai/claude-code @openai/codex && rm -rf /var/lib/apt/lists/*) || echo "Claude and Codex commands not installed"
# Tailscale, to reach Ollama on the owner's Mac (used only when TS_AUTHKEY is set). If this step fails the build goes on without it.
RUN (apt-get update && apt-get install -y --no-install-recommends ca-certificates curl && A=$(dpkg --print-architecture) && curl -fsSL "https://pkgs.tailscale.com/stable/tailscale_1.80.2_$A.tgz" | tar -xz -C /tmp && cp /tmp/tailscale_1.80.2_$A/tailscale /tmp/tailscale_1.80.2_$A/tailscaled /usr/local/bin/ && rm -rf /tmp/tailscale_* /var/lib/apt/lists/*) || echo "Tailscale not installed"
# cloudflared, the free Cloudflare Tunnel client, to reach Ollama on the owner's Mac (used only when CF_ACCESS_CLIENT_ID is set). If this step fails the build goes on without it.
RUN (apt-get update && apt-get install -y --no-install-recommends ca-certificates curl && A=$(dpkg --print-architecture) && curl -fsSL "https://github.com/cloudflare/cloudflared/releases/download/2026.9.1/cloudflared-linux-$A" -o /usr/local/bin/cloudflared && chmod +x /usr/local/bin/cloudflared && rm -rf /var/lib/apt/lists/*) || echo "cloudflared not installed"
COPY engine/requirements.txt /app/engine-requirements.txt
COPY engine/phantom/requirements.txt /app/phantom-requirements.txt
# One install for the Hermit engine and the Phantom engine, so pip picks versions that fit both.
RUN pip install --no-cache-dir -r engine-requirements.txt -r phantom-requirements.txt
COPY engine/server /app/engine/server
# The Phantom engine: the sealed copy of the Phantom app and the bridge that runs it. HERMIT_PHANTOM=1 below makes it available; Master decides which organizations may use it.
COPY engine/phantom /app/engine/phantom
COPY engine/phantom_bridge /app/engine/phantom_bridge
COPY hermit-app /app/hermit-app
COPY site /app/site
COPY owner-dashboard /app/owner-dashboard
COPY railway/start.sh /app/start.sh
COPY railway/ts_forward.py /app/railway/ts_forward.py
RUN useradd -r -u 10001 hermit && mkdir -p /data && chown hermit /data && chmod +x /app/start.sh
ENV PYTHONDONTWRITEBYTECODE=1 HERMIT_DATA=/data PTB_DATA_DIR=/data/engine HERMIT_APP_DIR=/app/hermit-app HERMIT_APP_FILE=/app/hermit-app/index.html HERMIT_ENGINE_URL=http://127.0.0.1:8795 HERMIT_SECURE=1 HERMIT_TRUST_PROXY=1 HERMIT_OLLAMA_WATCHDOG=0 HERMIT_READER=auto HERMIT_PHANTOM=1
# Contributions from the Hermit app (docs/CONTRIBUTE_API.md). The values below are not secret. The pull worker key is made by the server in /data/worker.key and shown to the owner in Teach.
# Any of these can be overridden in Railway's Variables. SMTP settings are never set here: until HERMIT_SMTP_HOST is set, mails wait in the outbox in Teach.
ENV HERMIT_CONTRIBUTE=1 HERMIT_CONTRIB_WORKER=pull HERMIT_PUBLIC_URL=https://master.felixahealth.com HERMIT_MASTER_EMAIL=play@felixagaming.com HERMIT_CONTRIB_ORIGINS=https://master.felixahealth.com,https://www.felixahealth.com,https://app.felixahealth.com,https://felixa-hermit-production.up.railway.app,https://felixahealth.github.io,http://127.0.0.1:8797,http://localhost:8797
# Sign-in lasts 90 days on each device (2160 hours). Changing the password or choosing Sign out in the side menu ends it earlier. Override with HERMIT_SESSION_HOURS in Railway's Variables.
ENV HERMIT_SESSION_HOURS=2160
# No authenticator app: sign in with a password, or with Face ID / a passkey.
ENV HERMIT_NO_2FA=1
# start.sh runs as root only to make the mounted volume writable, then drops to the "hermit" user
CMD ["/app/start.sh"]
