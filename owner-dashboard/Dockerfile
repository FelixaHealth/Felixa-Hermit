FROM python:3.12-slim
WORKDIR /app
COPY . /app
RUN useradd -r -u 10001 hermit && mkdir -p /data && chown hermit /data
USER hermit
ENV HERMIT_HOST=0.0.0.0 HERMIT_PORT=8810 HERMIT_DATA=/data HERMIT_SECURE=1
EXPOSE 8810
HEALTHCHECK --interval=30s --timeout=3s CMD python3 -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8810/healthz',timeout=2)"
CMD ["python3", "server.py"]
