# Build from the repository root (deploy/docker-compose.yml does: context "..", dockerfile "engine/Dockerfile").
# The engine also serves the Hermit app (hermit-app/) at "/". It is private (127.0.0.1): the dashboard's gateway (owner-dashboard/gateway.py) is the only public door to the app and to /api.
FROM python:3.12-slim
WORKDIR /app
COPY engine/requirements.txt /app/
COPY engine/phantom/requirements.txt /app/phantom-requirements.txt
RUN pip install --no-cache-dir -r requirements.txt -r phantom-requirements.txt
COPY engine/server /app/server
# The Phantom engine (sealed copy of the Phantom app + its bridge). Set HERMIT_PHANTOM=1 to switch it on; Master decides which organizations may use it.
COPY engine/phantom /app/phantom
COPY engine/phantom_bridge /app/phantom_bridge
COPY hermit-app /app/hermit-app
RUN useradd -r -u 10002 hermit-engine && mkdir -p /data && chown hermit-engine /data
USER hermit-engine
ENV PYTHONDONTWRITEBYTECODE=1 PTB_DATA_DIR=/data HERMIT_APP_DIR=/app/hermit-app
EXPOSE 8795
HEALTHCHECK --interval=30s --timeout=4s CMD python3 -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8795/api/options',timeout=3)"
CMD ["python3", "-m", "uvicorn", "ptb_app.main:app", "--app-dir", "server", "--host", "127.0.0.1", "--port", "8795", "--no-server-header"]
