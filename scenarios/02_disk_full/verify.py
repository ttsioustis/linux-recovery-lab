"""Objective checks for scenario 02: service healthy, space freed, no data lost."""

from __future__ import annotations

import hashlib
import json
import uuid
from pathlib import Path

from lab.checks import CheckResult, check

BASE_URL = "http://127.0.0.1:8080"
MAX_USE_PERCENT = 90


def _disk_use_percent(c) -> int | None:
    result = c.exec("df", "-P", "/data")
    lines = result.out.strip().splitlines()
    if not result.ok or len(lines) < 2:
        return None
    field = lines[1].split()[4]
    return int(field.rstrip("%")) if field.rstrip("%").isdigit() else None


def verify(c, scenario_dir: Path) -> list[CheckResult]:
    results: list[CheckResult] = []
    seed = scenario_dir / "seed"

    mounts = c.read_text("/proc/mounts") or ""
    on_volume = any(line.split()[1:3] == ["/data", "tmpfs"] for line in mounts.splitlines() if len(line.split()) > 2)
    results.append(check("data_volume_still_mounted", on_volume, "/data is the original tmpfs volume" if on_volume else "/data volume missing"))

    use = _disk_use_percent(c)
    results.append(check("free_space_restored", use is not None and use < MAX_USE_PERCENT, f"/data {use}% used (limit {MAX_USE_PERCENT}%)"))

    running = c.exec("pgrep", "-f", "/opt/notes/app.py").ok
    results.append(check("service_running", running, "process found" if running else "notes service not running"))

    health = c.http("GET", f"{BASE_URL}/health")
    results.append(check("health_ok", health.get("status") == 200, f"status={health.get('status')}"))

    marker = uuid.uuid4().hex
    post = c.http("POST", f"{BASE_URL}/notes", body=json.dumps({"rlab_marker": marker}))
    persisted = post.get("status") == 201 and c.exec("grep", "-q", marker, "/data/notes.jsonl").ok
    results.append(check("write_path_works", persisted, f"POST status={post.get('status')}, persisted={persisted}"))

    expected_state = hashlib.sha256((seed / "state.json").read_bytes()).hexdigest()
    state_ok = c.sha256("/data/state.json") == expected_state
    results.append(check("state_preserved", state_ok, "unchanged" if state_ok else "state.json missing or modified"))

    damaged = []
    for upload in sorted((seed / "uploads").iterdir()):
        if c.sha256(f"/data/uploads/{upload.name}") != hashlib.sha256(upload.read_bytes()).hexdigest():
            damaged.append(upload.name)
    results.append(check("uploads_preserved", not damaged, "all uploads intact" if not damaged else f"missing or modified: {', '.join(damaged)}"))

    return results
