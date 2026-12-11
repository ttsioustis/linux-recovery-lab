"""Small notes service that stores its data on /data (port 8080)."""

import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DATA = os.environ.get("NOTES_DATA", "/data")
LOG = os.path.join(DATA, "logs", "app.log")
NOTES = os.path.join(DATA, "notes.jsonl")
STATE = os.path.join(DATA, "state.json")


def log(message: str) -> None:
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a") as fh:
        fh.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {message}\n")
        fh.flush()
        os.fsync(fh.fileno())


def can_write() -> bool:
    probe = os.path.join(DATA, ".probe")
    try:
        with open(probe, "w") as fh:
            fh.write("x" * 4096)
            fh.flush()
            os.fsync(fh.fileno())
        os.remove(probe)
        return True
    except OSError:
        try:
            os.remove(probe)
        except OSError:
            pass
        return False


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):  # noqa: N802 (stdlib signature)
        try:
            log("http " + fmt % args)
        except OSError:
            pass

    def do_GET(self):  # noqa: N802
        if self.path == "/health":
            healthy = can_write() and os.path.exists(STATE)
            return self._send(200 if healthy else 503, {"status": "ok" if healthy else "degraded"})
        if self.path == "/state":
            with open(STATE) as fh:
                return self._send(200, json.load(fh))
        return self._send(404, {"error": "not found"})

    def do_POST(self):  # noqa: N802
        if self.path != "/notes":
            return self._send(404, {"error": "not found"})
        length = int(self.headers.get("Content-Length") or 0)
        try:
            note = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self._send(400, {"error": "invalid json"})
        try:
            with open(NOTES, "a") as fh:
                fh.write(json.dumps(note) + "\n")
                fh.flush()
                os.fsync(fh.fileno())
        except OSError as exc:
            return self._send(507, {"error": str(exc)})
        return self._send(201, {"stored": True})


def main() -> None:
    try:
        log("notes service starting")
    except OSError as exc:
        print(f"FATAL: cannot write log file {LOG}: {exc}", file=sys.stderr)
        sys.exit(1)
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()


if __name__ == "__main__":
    main()
