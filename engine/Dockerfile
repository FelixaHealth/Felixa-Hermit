FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt
COPY server /app/server
RUN useradd -r -u 10002 hermit-engine && mkdir -p /data && chown hermit-engine /data
USER hermit-engine
ENV PYTHONDONTWRITEBYTECODE=1 PTB_DATA_DIR=/data
EXPOSE 8795
HEALTHCHECK --interval=30s --timeout=4s CMD python3 -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8795/api/options',timeout=3)"
CMD ["python3", "-m", "uvicorn", "ptb_app.main:app", "--app-dir", "server", "--host", "127.0.0.1", "--port", "8795", "--no-server-header"]
