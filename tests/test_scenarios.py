"""Docker-free tests: scenario metadata, generators and graders.

Run from the repository root:  python -m unittest discover -s tests -v
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from lab import scenario as scen

ROOT = Path(__file__).resolve().parent.parent
SQLITE_DIR = ROOT / "scenarios" / "03_sqlite_recovery"
FORENSIC_DIR = ROOT / "scenarios" / "04_forensic_timeline"


class ScenarioLoadingTests(unittest.TestCase):
    def test_all_scenarios_have_required_files(self):
        scenarios = scen.load_all()
        self.assertGreaterEqual(len(scenarios), 4)
        for s in scenarios:
            for name in ("Dockerfile", "TASK.md", "SOLUTION.md", "verify.py"):
                self.assertTrue((s.path / name).is_file(), f"{s.id} is missing {name}")

    def test_verifiers_import(self):
        for s in scen.load_all():
            self.assertTrue(callable(scen.load_verifier(s)), s.id)

    def test_prefix_lookup(self):
        self.assertEqual(scen.get("01").id, "01_nginx_config")
        with self.assertRaises(KeyError):
            scen.get("99")


class SqliteScenarioTests(unittest.TestCase):
    """Builds the broken database and replays the reference solution end to end."""

    @classmethod
    def setUpClass(cls):
        cls.gen = scen.load_module(SQLITE_DIR / "gen_data.py", "test_gen_data")
        cls.tmp = Path(tempfile.mkdtemp())
        cls.gen.build(cls.tmp)
        subprocess.run([sys.executable, str(SQLITE_DIR / "break_db.py"), str(cls.tmp / "orders.db"), str(cls.tmp / "meta")], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def _digest(self, db: Path) -> tuple[int, str]:
        con = sqlite3.connect(db)
        rows = con.execute("SELECT id, customer, amount_cents, status, created_at FROM orders ORDER BY id").fetchall()
        con.close()
        return len(rows), hashlib.sha256(json.dumps([list(r) for r in rows]).encode()).hexdigest()

    def test_generator_is_deterministic(self):
        self.assertEqual(self.gen.rows_digest(self.gen.expected_rows()), self.gen.rows_digest(self.gen.expected_rows()))

    def test_live_db_is_corrupted(self):
        with self.assertRaises(sqlite3.DatabaseError):
            con = sqlite3.connect(self.tmp / "orders.db")
            result = con.execute("PRAGMA integrity_check").fetchall()
            con.close()
            if result != [("ok",)]:
                raise sqlite3.DatabaseError(str(result))

    def test_backup_alone_is_incomplete(self):
        count, digest = self._digest(self.tmp / "backups" / self.gen.BACKUP_NAME)
        self.assertEqual(count, self.gen.ORDERS_AT_BACKUP)
        self.assertNotEqual(digest, self.gen.rows_digest(self.gen.expected_rows()))

    def test_reference_solution_restores_latest_state(self):
        restored = self.tmp / "restored.db"
        shutil.copy(self.tmp / "backups" / self.gen.BACKUP_NAME, restored)
        con = sqlite3.connect(restored)
        con.executescript((self.tmp / "journal" / self.gen.JOURNAL_NAME).read_text())
        self.assertEqual(con.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
        con.close()
        count, digest = self._digest(restored)
        self.assertEqual(count, self.gen.TOTAL_ORDERS)
        self.assertEqual(digest, self.gen.rows_digest(self.gen.expected_rows()))


class ForensicGraderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gen = scen.load_module(FORENSIC_DIR / "gen_evidence.py", "test_gen_evidence")
        cls.grader = scen.load_module(FORENSIC_DIR / "grader.py", "test_grader")
        cls.files = cls.gen.build()
        cls.expected = cls.gen.expected()

    def _correct_answer(self) -> dict:
        refs = self.expected["key_evidence"]
        return {
            "attacker_ip": "203.0.113.77",
            "compromised_account": "deploy",
            "initial_access_time": "2026-12-08T02:14:52",
            "backdoor_account": "sysupdate",
            "persistence_file": "/etc/crontab",
            "persistence_command": "/usr/local/lib/.cache/sysupd",
            "timeline": [
                {"time": "2026-12-08T02:14:52", "event": "SSH login as deploy", "evidence": [refs["initial_access"]]},
                {"time": "2026-12-08T02:16:10", "event": "backdoor user created", "evidence": [refs["backdoor_created"]]},
                {"time": "2026-12-08T02:17:02", "event": "backdoor added to sudo", "evidence": [refs["privilege_granted"]]},
                {"time": "2026-12-08T02:18:45", "event": "cron persistence", "evidence": [refs["persistence_installed"]]},
            ],
        }

    def _failed(self, answer: dict) -> set[str]:
        return {r.name for r in self.grader.grade(answer, self.files, self.expected) if not r.passed}

    def test_brute_force_ends_before_successful_login(self):
        lines = self.files["var/log/auth.log"].splitlines()
        success = self.gen.find_line(self.files["var/log/auth.log"], "Accepted password for deploy")
        failures = [i for i, line in enumerate(lines, start=1) if "Failed password" in line]
        self.assertTrue(failures and max(failures) < success)

    def test_correct_answer_passes(self):
        self.assertEqual(self._failed(self._correct_answer()), set())

    def test_wrong_conclusion_fails(self):
        answer = self._correct_answer()
        answer["attacker_ip"] = "10.0.0.5"
        self.assertEqual(self._failed(answer), {"attacker_ip"})

    def test_fabricated_evidence_fails(self):
        answer = self._correct_answer()
        answer["timeline"][0]["evidence"] = ["var/log/auth.log:9999"]
        self.assertTrue({"evidence_references_resolve", "key_events_cited"} <= self._failed(answer))

    def test_unordered_timeline_fails(self):
        answer = self._correct_answer()
        answer["timeline"].reverse()
        self.assertIn("timeline_chronological", self._failed(answer))


if __name__ == "__main__":
    unittest.main()
