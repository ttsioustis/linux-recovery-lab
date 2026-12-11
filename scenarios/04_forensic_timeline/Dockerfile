FROM python:3.12-slim

COPY gen_evidence.py /opt/build/gen_evidence.py
RUN python3 /opt/build/gen_evidence.py --out /evidence \
    && chmod -R a-w /evidence \
    && mkdir -p /answers \
    && rm -rf /opt/build

CMD ["tail", "-f", "/dev/null"]
