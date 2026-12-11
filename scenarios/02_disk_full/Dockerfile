FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends procps \
    && rm -rf /var/lib/apt/lists/*

COPY app.py /opt/notes/app.py
COPY seed/ /seed/
COPY fill.py /usr/local/lib/rlab/fill.py
COPY start-services entrypoint.sh /usr/local/bin/
RUN chmod +x /usr/local/bin/start-services /usr/local/bin/entrypoint.sh

# /data is a small tmpfs (see scenario.json), so it is populated at container start.
CMD ["/usr/local/bin/entrypoint.sh"]
