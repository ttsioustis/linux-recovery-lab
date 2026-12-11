"""Thin wrapper around the Docker CLI.

Verifiers only inspect the system through `Container`, so every check is based on
the observable state of the running scenario, never on what a solver claims.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass


class DockerError(RuntimeError):
    pass


def docker(*args: str, check: bool = True, capture: bool = True) -> subprocess.CompletedProcess:
    try:
        proc = subprocess.run(["docker", *args], capture_output=capture, text=True)
    except FileNotFoundError as exc:
        raise DockerError("Docker CLI not found. Install Docker and make sure 'docker' is on PATH.") from exc
    if check and proc.returncode != 0:
        message = (proc.stderr or "").strip() if capture else ""
        raise DockerError(f"'docker {' '.join(args)}' failed (exit {proc.returncode}). {message}".strip())
    return proc


@dataclass(frozen=True)
class ExecResult:
    rc: int
    out: str
    err: str

    @property
    def ok(self) -> bool:
        return self.rc == 0


# Runs inside the container so HTTP checks hit the service exactly as a local client would.
_HTTP_SNIPPET = r"""
import hashlib, json, sys, urllib.error, urllib.request
method, url, body, timeout = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
data = body.encode() if body else None
req = urllib.request.Request(url, data=data, method=method)
if data:
    req.add_header("Content-Type", "application/json")
try:
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        status, headers, payload = resp.status, dict(resp.headers), resp.read()
except urllib.error.HTTPError as exc:
    status, headers, payload = exc.code, dict(exc.headers), exc.read()
except Exception as exc:
    print(json.dumps({"status": None, "error": repr(exc)}))
    sys.exit(0)
print(json.dumps({
    "status": status,
    "headers": {k.lower(): v for k, v in headers.items()},
    "body": payload.decode("utf-8", "replace")[:4096],
    "body_sha256": hashlib.sha256(payload).hexdigest(),
}))
"""


class Container:
    def __init__(self, name: str) -> None:
        self.name = name

    def is_running(self) -> bool:
        proc = docker("inspect", "-f", "{{.State.Running}}", self.name, check=False)
        return proc.returncode == 0 and proc.stdout.strip() == "true"

    def exec(self, *cmd: str) -> ExecResult:
        proc = docker("exec", self.name, *cmd, check=False)
        return ExecResult(proc.returncode, proc.stdout, proc.stderr)

    def sh(self, script: str) -> ExecResult:
        return self.exec("sh", "-c", script)

    def python(self, code: str, *args: str) -> ExecResult:
        return self.exec("python3", "-c", code, *args)

    def read_text(self, path: str) -> str | None:
        result = self.exec("cat", path)
        return result.out if result.ok else None

    def exists(self, path: str) -> bool:
        return self.exec("test", "-e", path).ok

    def sha256(self, path: str) -> str | None:
        result = self.exec("sha256sum", path)
        if not result.ok or not result.out.strip():
            return None
        return result.out.split()[0]

    def http(self, method: str, url: str, body: str | None = None, timeout: float = 5.0) -> dict:
        result = self.python(_HTTP_SNIPPET, method, url, body or "", str(timeout))
        if not result.ok:
            return {"status": None, "error": (result.err or result.out).strip()}
        try:
            return json.loads(result.out)
        except json.JSONDecodeError:
            return {"status": None, "error": result.out.strip()}
