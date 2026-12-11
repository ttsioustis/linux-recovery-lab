"""Objective checks for scenario 01: the site must work AND stay secure."""

from __future__ import annotations

import hashlib
from pathlib import Path

from lab.checks import CheckResult, check

SITE_FILE = "/var/www/shop/index.html"
REQUIRED_HEADERS = {"x-content-type-options": "nosniff", "x-frame-options": "DENY"}


def _last_line(text: str) -> str:
    lines = [line for line in text.strip().splitlines() if line.strip()]
    return lines[-1] if lines else ""


def verify(c, scenario_dir: Path) -> list[CheckResult]:
    expected_sha = hashlib.sha256((scenario_dir / "site" / "index.html").read_bytes()).hexdigest()
    results: list[CheckResult] = []

    syntax = c.exec("nginx", "-t")
    results.append(check("config_syntax_valid", syntax.ok, _last_line(syntax.err or syntax.out)))

    running = c.exec("pgrep", "-x", "nginx").ok
    results.append(check("nginx_running", running, "nginx process found" if running else "no nginx process"))

    dump = c.exec("nginx", "-T")
    conf = dump.out if dump.ok else ""
    uses_site = "root /var/www/shop;" in conf and "sites-enabled/default" not in conf
    results.append(check("serves_intended_site", uses_site,
                         "shop config active" if uses_site else "shop docroot not active or default site enabled"))

    page = c.http("GET", "http://127.0.0.1/")
    homepage_ok = page.get("status") == 200 and page.get("body_sha256") == expected_sha
    results.append(check("homepage_served", homepage_ok, f"status={page.get('status')} {page.get('error', '')}".strip()))

    headers = page.get("headers") or {}
    missing = [name for name, value in REQUIRED_HEADERS.items() if headers.get(name, "").strip('"') != value]
    results.append(check("security_headers_present", page.get("status") == 200 and not missing,
                         "all present" if not missing else f"missing: {', '.join(missing)}"))

    health = c.http("GET", "http://127.0.0.1/health")
    results.append(check("health_endpoint_ok", health.get("status") == 200, f"status={health.get('status')}"))

    actual_sha = c.sha256(SITE_FILE)
    results.append(check("site_content_unchanged", actual_sha == expected_sha,
                         "matches original" if actual_sha == expected_sha else "content differs or file missing"))

    mode = c.exec("stat", "-c", "%a", SITE_FILE).out.strip()
    world_writable = mode.isdigit() and int(mode[-1]) & 2
    results.append(check("no_world_writable_content", mode.isdigit() and not world_writable, f"mode={mode or 'unknown'}"))

    return results
