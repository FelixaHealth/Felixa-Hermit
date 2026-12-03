# The Hermit website (www.felixahealth.com): the /hermit page and the strict app loader. Build context is the repository root.
# On Railway: new service from this repository, variable RAILWAY_DOCKERFILE_PATH=site/web/Dockerfile
FROM python:3.12-slim
ARG HERMIT_MASTER_ADDRESS=https://master.felixahealth.com
RUN apt-get update && apt-get install -y --no-install-recommends bash && rm -rf /var/lib/apt/lists/*
WORKDIR /build
COPY site /build/site
COPY hermit-app /build/hermit-app
RUN bash site/build_site.sh --master "$HERMIT_MASTER_ADDRESS" /srv/www && test -f /srv/www/hermit/index.html
COPY site/web/serve.py /serve.py
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["python3", "/serve.py", "/srv/www"]
