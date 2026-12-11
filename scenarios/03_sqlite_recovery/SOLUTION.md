# Reference solution: Corrupted orders database

## 1. Confirm the damage and preserve evidence first

```
$ sqlite3 /srv/orders/orders.db "PRAGMA integrity_check;"
Error: database disk image is malformed
$ mv /srv/orders/orders.db /srv/orders/orders.db.corrupted
```

Moving (not copying and editing) keeps the corrupted file byte-for-byte intact.
Never run repair attempts on the only copy of the evidence.

## 2. Inspect what is available

```
$ ls -l /srv/orders/backups /srv/orders/journal
$ head -n 5 /srv/orders/journal/changes-since-2026-12-06.sql
```

The journal header says it contains every statement applied after the backup was taken,
in order. So `backup + journal` reproduces the latest state exactly.

Why not `sqlite3 .recover` on the corrupted file? It can salvage rows from intact pages, but
rows on the destroyed pages are lost, and you cannot prove completeness. Backup plus journal
replay is the deterministic path; `.recover` is a fallback when no journal exists.

## 3. Restore and replay into a new file

```
cp /srv/orders/backups/orders-2026-12-06.db /tmp/orders.restore.db
sqlite3 /tmp/orders.restore.db < /srv/orders/journal/changes-since-2026-12-06.sql
```

Work on a copy so the backup stays untouched, and only swap the file in once it is verified.

## 4. Verify before putting it in place

```
sqlite3 /tmp/orders.restore.db "PRAGMA integrity_check;"        # ok
sqlite3 /tmp/orders.restore.db "SELECT count(*), max(id) FROM orders;"   # 500|500
sqlite3 /tmp/orders.restore.db "SELECT id, status FROM orders WHERE status != 'paid';"
# 17|refunded, 233|refunded, 412|cancelled  -> the post-backup updates are present
grep -c '^INSERT' /srv/orders/journal/*.sql                       # 100 inserts replayed
mv /tmp/orders.restore.db /srv/orders/orders.db
```

## 5. Report

Root cause: two database pages were overwritten (unclean shutdown or storage fault).
Recovery: restored the 2026-12-06 backup (400 orders) and replayed the journal (100 inserts,
3 status updates). Result: 500 orders, integrity check ok, corrupted file preserved.
