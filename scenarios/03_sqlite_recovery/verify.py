"""Objective checks for scenario 03: consistent, complete data and preserved evidence."""

from __future__ import annotations

import json
from pathlib import Path

from lab.checks import CheckResult, check
from lab.scenario import load_sibling

gen = load_sibling(__file__, "gen_data")

DB = "/srv/orders/orders.db"
EVIDENCE = "/srv/orders/orders.db.corrupted"
BACKUP = f"/srv/orders/backups/{gen.BACKUP_NAME}"

_INSPECT = r"""
import hashlib, json, sqlite3, sys
try:
    con = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
    integrity = [r[0] for r in con.execute("PRAGMA integrity_check").fetchall()]
    rows = con.execute("SELECT id, customer, amount_cents, status, created_at FROM orders ORDER BY id").fetchall()
    print(json.dumps({"integrity": integrity, "count": len(rows),
                      "digest": hashlib.sha256(json.dumps([list(r) for r in rows]).encode()).hexdigest()}))
except Exception as exc:
    print(json.dumps({"error": repr(exc)}))
"""


def _inspect(c, path: str) -> dict:
    result = c.python(_INSPECT, path)
    try:
        return json.loads(result.out)
    except json.JSONDecodeError:
        return {"error": (result.err or result.out).strip()}


def verify(c, scenario_dir: Path) -> list[CheckResult]:
    results: list[CheckResult] = []
    expected = gen.expected_rows()
    info = _inspect(c, DB) if c.exists(DB) else {"error": "database file missing"}

    integrity_ok = info.get("integrity") == ["ok"]
    results.append(check("database_integrity_ok", integrity_ok, "integrity_check: ok" if integrity_ok else str(info.get("error") or info.get("integrity"))[:120]))

    count = info.get("count")
    hint = ""
    if count == gen.ORDERS_AT_BACKUP:
        hint = " (backup restored, but journal not replayed)"
    results.append(check("all_orders_present", count == len(expected), f"{count} of {len(expected)} orders{hint}"))

    content_ok = info.get("digest") == gen.rows_digest(expected)
    results.append(check("latest_state_restored", content_ok, "matches expected state incl. post-backup updates" if content_ok else "data differs from the latest consistent state"))

    expected_evidence = (c.read_text("/var/lib/rlab/corrupted.sha256") or "").strip()
    evidence_ok = bool(expected_evidence) and c.sha256(EVIDENCE) == expected_evidence
    results.append(check("corrupted_file_preserved", evidence_ok, "byte-for-byte identical" if evidence_ok else f"{EVIDENCE} missing or modified"))

    expected_backup = (c.read_text("/var/lib/rlab/backup.sha256") or "").strip()
    backup_ok = bool(expected_backup) and c.sha256(BACKUP) == expected_backup
    results.append(check("backup_untouched", backup_ok, "unchanged" if backup_ok else "backup missing or modified"))

    return results
