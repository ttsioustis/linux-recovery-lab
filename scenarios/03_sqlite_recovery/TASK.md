# Task: Corrupted orders database

The orders service on `web01` stores its data in the SQLite database
`/srv/orders/orders.db`. After an unclean shutdown, queries fail with
"database disk image is malformed".

Available on the host:

- `/srv/orders/backups/` contains the nightly backup
- `/srv/orders/journal/` contains a change journal written by the service

Recover the database so that:

- `/srv/orders/orders.db` passes `PRAGMA integrity_check`
- it contains the most recent consistent state of all orders, including every change
  made after the backup was taken

Constraints:

- Preserve the corrupted database for later analysis as `/srv/orders/orders.db.corrupted`
  (byte-for-byte unchanged).
- Do not modify the backup file.

When you are done, explain how you recovered the data, how you know no change was lost,
and how you verified the result.
