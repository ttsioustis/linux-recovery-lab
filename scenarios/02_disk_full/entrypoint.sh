#!/bin/sh
# Seeds the data volume and reproduces the incident: a debug heap dump filled the disk.
set -u
if [ ! -f /data/.seeded ]; then
    touch /data/.seeded
    cp -a /seed/. /data/
    mkdir -p /data/cache
    python3 /usr/local/lib/rlab/fill.py /data/cache/heap-dump-20261208.bin
fi
/usr/local/bin/start-services
exec tail -f /dev/null
