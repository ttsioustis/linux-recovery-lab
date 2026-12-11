FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends sqlite3 \
    && rm -rf /var/lib/apt/lists/*

COPY gen_data.py break_db.py /opt/build/
RUN python3 /opt/build/gen_data.py --out /srv/orders \
    && python3 /opt/build/break_db.py /srv/orders/orders.db /var/lib/rlab \
    && rm -rf /opt/build

CMD ["tail", "-f", "/dev/null"]
