"""Corrupt the live database the way a failing disk or interrupted write might.

Records checksums of the backup and the corrupted file in a root-only directory so
the verifier can confirm the backup was left untouched and the evidence preserved.
"""

import hashlib
import sqlite3
import sys
from pathlib import Path

db = Path(sys.argv[1])
meta = Path(sys.argv[2])
meta.mkdir(parents=True, exist_ok=True)

backup = next((db.parent / "backups").glob("*.db"))
(meta / "backup.sha256").write_text(hashlib.sha256(backup.read_bytes()).hexdigest() + "\n")

con = sqlite3.connect(db)
page_size = con.execute("PRAGMA page_size").fetchone()[0]
con.close()

data = bytearray(db.read_bytes())
pages = len(data) // page_size
if pages < 4:
    raise SystemExit("database too small to corrupt realistically")
for page in (pages // 2, pages // 2 + 1):
    start = page * page_size
    data[start:start + page_size] = bytes([0xA5]) * page_size
db.write_bytes(bytes(data))
(meta / "corrupted.sha256").write_text(hashlib.sha256(bytes(data)).hexdigest() + "\n")

# Fail the image build if the corruption is not actually detectable.
try:
    con = sqlite3.connect(db)
    result = con.execute("PRAGMA integrity_check").fetchall()
    con.close()
    detectable = result != [("ok",)]
except sqlite3.DatabaseError:
    detectable = True
if not detectable:
    raise SystemExit("corruption was not detected by integrity_check")
meta.chmod(0o700)
