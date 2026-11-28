# Build from the repository root (deploy/docker-compose.yml does: context "..", dockerfile "engine/Dockerfile").
# The engine also serves the Hermit app (hermit-app/) at "/", on the same address as its /api, so the installable app and its analysis are one origin.
FROM python:3.12-slim
WORKDIR /app
COPY engine/requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt
COPY engine/server /app/server
COPY hermit-app /app/hermit-app
COPY deploy/login/login.html /app/hermit-app/login.html
RUN useradd -r -u 10002 hermit-engine && mkdir -p /data && chown hermit-engine /data
USER hermit-engine
ENV PYTHONDONTWRITEBYTECODE=1 PTB_DATA_DIR=/data HERMIT_APP_DIR=/app/hermit-app
EXPOSE 8795
HEALTHCHECK --interval=30s --timeout=4s CMD python3 -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8795/api/options',timeout=3)"
CMD ["python3", "-m", "uvicorn", "ptb_app.main:app", "--app-dir", "server", "--host", "127.0.0.1", "--port", "8795", "--no-server-header"]
