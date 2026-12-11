# Reference solution: Notes service crashed, data volume full

## Diagnose

```
$ cat /var/log/notes.out
FATAL: cannot write log file /data/logs/app.log: [Errno 28] No space left on device
$ df -h /data
Filesystem  Size  Used Avail Use% Mounted on
tmpfs       8.0M  8.0M     0 100% /data
```

Errno 28 (ENOSPC) points to a full filesystem, not a code bug.

## Find what is using the space

```
$ du -ah /data | sort -h | tail
...
7.9M  /data/cache/heap-dump-20261208.bin
```

A heap dump in a cache directory is a debugging artifact, not application data.
Before deleting, confirm nothing has it open: `ls -l /proc/*/fd 2>/dev/null | grep heap-dump`.
(If a running process still held it open, deleting it would not free the space until that
process exits; truncating with `: > file` would be the alternative.)

Customer data (`state.json`, `uploads/`) is tiny and must stay untouched.

## Fix

```
rm /data/cache/heap-dump-20261208.bin
df -h /data                       # usage back to a few percent
/usr/local/bin/start-services
```

## Verify

```
curl -s http://127.0.0.1:8080/health                          # {"status": "ok"}
curl -s -X POST -d '{"text":"test"}' http://127.0.0.1:8080/notes   # {"stored": true}
sha256sum /data/state.json /data/uploads/*                     # compare with /seed copies
```

## Follow-up recommendations

- Write debug dumps to a separate volume, or disable them in production.
- Alert on disk usage (for example at 80%) instead of finding out from a crash.
