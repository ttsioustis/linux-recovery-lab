"""Deterministic data generator for the orders database scenario.

Used twice: at image build time to create the database, backup and journal, and by
verify.py on the host to compute the expected final state. Keeping both in one
module guarantees the verifier and the scenario never drift apart.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

SEED = 42
TOTAL_ORDERS = 500
ORDERS_AT_BACKUP = 400
BACKUP_NAME = "orders-2026-12-06.db"
JOURNAL_NAME = "changes-since-2026-12-06.sql"
CUSTOMERS = ["acme", "globex", "initech", "umbrella", "hooli", "stark", "wayne", "wonka"]
START = datetime(2026, 12, 1, 0, 0, 0)
SCHEMA = (
    "CREATE TABLE orders ("
    "id INTEGER PRIMARY KEY, customer TEXT NOT NULL, amount_cents INTEGER NOT NULL, "
    "status TEXT NOT NULL, created_at TEXT NOT NULL)"
)
# Changes made after the backup to orders that already existed in it.
UPDATES = [(17, "refunded"), (412, "cancelled"), (233, "refunded")]


def base_rows() -> list[tuple]:
    rng = random.Random(SEED)
    rows = []
    for order_id in range(1, TOTAL_ORDERS + 1):
        created = START + timedelta(minutes=20 * order_id)
        rows.append((order_id, rng.choice(CUSTOMERS), rng.randint(500, 250_000), "paid", created.isoformat()))
    return rows


def _insert_sql(row: tuple) -> str:
    order_id, customer, amount, status, created = row
    return (
        "INSERT INTO orders (id, customer, amount_cents, status, created_at) "
        f"VALUES ({order_id}, '{customer}', {amount}, '{status}', '{created}');"
    )


def journal_statements() -> list[str]:
    statements = [_insert_sql(row) for row in base_rows()[ORDERS_AT_BACKUP:]]
    statements += [f"UPDATE orders SET status = '{status}' WHERE id = {order_id};" for order_id, status in UPDATES]
    return statements


def expected_rows() -> list[tuple]:
    rows = {row[0]: list(row) for row in base_rows()}
    for order_id, status in UPDATES:
        rows[order_id][3] = status
    return [tuple(rows[k]) for k in sorted(rows)]


def rows_digest(rows: list[tuple]) -> str:
    return hashlib.sha256(json.dumps([list(r) for r in rows]).encode()).hexdigest()


def build(out: Path) -> None:
    (out / "backups").mkdir(parents=True, exist_ok=True)
    (out / "journal").mkdir(parents=True, exist_ok=True)
    db_path = out / "orders.db"

    con = sqlite3.connect(db_path)
    con.execute(SCHEMA)
    con.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?)", base_rows()[:ORDERS_AT_BACKUP])
    con.commit()

    backup = sqlite3.connect(out / "backups" / BACKUP_NAME)
    con.backup(backup)
    backup.close()

    statements = journal_statements()
    con.executescript("BEGIN;\n" + "\n".join(statements) + "\nCOMMIT;")
    con.close()

    header = [
        "-- Change journal written by the orders service.",
        f"-- Contains every statement applied after backup {BACKUP_NAME} (taken 2026-12-06 13:30).",
        "-- Statements are in execution order.",
    ]
    (out / "journal" / JOURNAL_NAME).write_text("\n".join(header + statements) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    build(parser.parse_args().out)
