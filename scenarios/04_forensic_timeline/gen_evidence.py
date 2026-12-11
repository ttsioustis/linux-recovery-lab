"""Deterministic evidence generator for the forensic timeline scenario.

The story: an attacker brute-forces SSH, gets into the `deploy` account, uses sudo to
create a backdoor user and adds a cron job for persistence. Legitimate activity is mixed
in so the solver has to separate signal from noise.

All IPs are from the documentation ranges (RFC 5737), so nothing here is real.
"""

from __future__ import annotations

import argparse
import random
from datetime import datetime, timedelta
from pathlib import Path

HOST = "web01"
ATTACKER_IP = "203.0.113.77"
ADMIN_IP = "10.0.0.5"
BACKDOOR_USER = "sysupdate"
PERSISTENCE_FILE = "/etc/crontab"
PERSISTENCE_COMMAND = "/usr/local/lib/.cache/sysupd"
CRON_LINE = f"*/5 * * * * root {PERSISTENCE_COMMAND} >/dev/null 2>&1"

AUTH_LOG = "var/log/auth.log"
CRONTAB = "etc/crontab"
PASSWD = "etc/passwd"
HISTORY = "home/deploy/.bash_history"

# Unique substrings that identify the key events (used to compute expected citations).
KEY_EVENTS = {
    "initial_access": (AUTH_LOG, f"Accepted password for deploy from {ATTACKER_IP}"),
    "backdoor_created": (AUTH_LOG, f"COMMAND=/usr/sbin/useradd -m -s /bin/bash {BACKDOOR_USER}"),
    "privilege_granted": (AUTH_LOG, f"COMMAND=/usr/sbin/usermod -aG sudo {BACKDOOR_USER}"),
    "persistence_installed": (CRONTAB, CRON_LINE),
}


def _syslog(ts: datetime, process: str, message: str) -> str:
    return f"{ts.strftime('%b')} {ts.day:2d} {ts.strftime('%H:%M:%S')} {HOST} {process}: {message}"


def _auth_log() -> str:
    rng = random.Random(7)
    day = datetime(2026, 12, 8)
    lines: list[tuple[datetime, str]] = []

    def add(h: int, m: int, s: int, process: str, message: str) -> None:
        ts = day.replace(hour=h, minute=m, second=s)
        lines.append((ts, _syslog(ts, process, message)))

    # Legitimate admin session shortly before the incident window.
    add(1, 55, 2, "sshd[2101]", f"Accepted publickey for anna from {ADMIN_IP} port 50122 ssh2: ED25519 SHA256:q1Xf3kq")
    add(1, 55, 2, "sshd[2101]", "pam_unix(sshd:session): session opened for user anna(uid=1000) by (uid=0)")
    add(1, 58, 40, "sudo", "anna : TTY=pts/0 ; PWD=/home/anna ; USER=root ; COMMAND=/usr/bin/apt-get update")
    add(2, 1, 13, "sshd[2101]", "pam_unix(sshd:session): session closed for user anna")

    # Brute force from the attacker.
    t = day.replace(hour=2, minute=10, second=3)
    pid = 2200
    last_attempt = day.replace(hour=2, minute=14, second=40)
    for _ in range(38):
        if t > last_attempt:
            break
        user = rng.choice(["root", "admin", "test", "ubuntu", "deploy", "oracle"])
        port = rng.randint(40000, 65000)
        pid += 1
        if user in ("admin", "test", "ubuntu", "oracle"):
            lines.append((t, _syslog(t, f"sshd[{pid}]", f"Invalid user {user} from {ATTACKER_IP} port {port}")))
            lines.append((t, _syslog(t, f"sshd[{pid}]", f"Failed password for invalid user {user} from {ATTACKER_IP} port {port} ssh2")))
        else:
            lines.append((t, _syslog(t, f"sshd[{pid}]", f"Failed password for {user} from {ATTACKER_IP} port {port} ssh2")))
        t += timedelta(seconds=rng.randint(4, 9))

    # Successful login and post-exploitation via sudo.
    add(2, 14, 52, "sshd[2290]", f"Accepted password for deploy from {ATTACKER_IP} port 51877 ssh2")
    add(2, 14, 52, "sshd[2290]", "pam_unix(sshd:session): session opened for user deploy(uid=1001) by (uid=0)")
    add(2, 16, 10, "sudo", f"deploy : TTY=pts/1 ; PWD=/home/deploy ; USER=root ; COMMAND=/usr/sbin/useradd -m -s /bin/bash {BACKDOOR_USER}")
    add(2, 16, 10, "useradd[2390]", f"new user: name={BACKDOOR_USER}, UID=1002, GID=1002, home=/home/{BACKDOOR_USER}, shell=/bin/bash, from=/dev/pts/1")
    add(2, 17, 2, "sudo", f"deploy : TTY=pts/1 ; PWD=/home/deploy ; USER=root ; COMMAND=/usr/sbin/usermod -aG sudo {BACKDOOR_USER}")
    add(2, 18, 45, "sudo", "deploy : TTY=pts/1 ; PWD=/home/deploy ; USER=root ; COMMAND=/usr/bin/tee -a /etc/crontab")
    add(2, 21, 13, "sshd[2290]", f"Received disconnect from {ATTACKER_IP} port 51877:11: disconnected by user")
    add(2, 21, 13, "sshd[2290]", "pam_unix(sshd:session): session closed for user deploy")

    # Routine activity afterwards.
    add(3, 5, 1, "CRON[2411]", "pam_unix(cron:session): session opened for user root(uid=0) by (uid=0)")
    add(3, 5, 1, "CRON[2411]", "pam_unix(cron:session): session closed for user root")
    add(8, 31, 44, "sshd[2602]", f"Accepted publickey for anna from {ADMIN_IP} port 50388 ssh2: ED25519 SHA256:q1Xf3kq")

    lines.sort(key=lambda item: item[0])
    return "\n".join(line for _, line in lines) + "\n"


def _crontab() -> str:
    return "\n".join([
        "# /etc/crontab: system-wide crontab",
        "SHELL=/bin/sh",
        "PATH=/usr/local/sbin:/usr/local/bin:/sbin:/bin:/usr/sbin:/usr/bin",
        "",
        "# m h dom mon dow user  command",
        "17 *    * * *   root    cd / && run-parts --report /etc/cron.hourly",
        "25 6    * * *   root    test -x /usr/sbin/anacron || run-parts --report /etc/cron.daily",
        "47 6    * * 7   root    test -x /usr/sbin/anacron || run-parts --report /etc/cron.weekly",
        CRON_LINE,
        "",
    ])


def _passwd() -> str:
    return "\n".join([
        "root:x:0:0:root:/root:/bin/bash",
        "daemon:x:1:1:daemon:/usr/sbin:/usr/sbin/nologin",
        "www-data:x:33:33:www-data:/var/www:/usr/sbin/nologin",
        "sshd:x:110:65534::/run/sshd:/usr/sbin/nologin",
        "anna:x:1000:1000:Anna Admin:/home/anna:/bin/bash",
        "deploy:x:1001:1001:Deploy User:/home/deploy:/bin/bash",
        f"{BACKDOOR_USER}:x:1002:1002::/home/{BACKDOOR_USER}:/bin/bash",
        "",
    ])


def _history() -> str:
    return "\n".join([
        "id",
        "uname -a",
        "sudo -l",
        f"sudo useradd -m -s /bin/bash {BACKDOOR_USER}",
        f"sudo usermod -aG sudo {BACKDOOR_USER}",
        f"echo '{CRON_LINE}' | sudo tee -a /etc/crontab",
        "history -c",
        "",
    ])


def build() -> dict[str, str]:
    return {AUTH_LOG: _auth_log(), CRONTAB: _crontab(), PASSWD: _passwd(), HISTORY: _history()}


def find_line(content: str, needle: str) -> int:
    for number, line in enumerate(content.splitlines(), start=1):
        if needle in line:
            return number
    raise ValueError(f"needle not found: {needle}")


def expected() -> dict:
    files = build()
    return {
        "attacker_ip": ATTACKER_IP,
        "compromised_account": "deploy",
        "initial_access_time": "2026-12-08T02:14:52",
        "backdoor_account": BACKDOOR_USER,
        "persistence_file": PERSISTENCE_FILE,
        "persistence_command": PERSISTENCE_COMMAND,
        "key_evidence": {name: f"{path}:{find_line(files[path], needle)}" for name, (path, needle) in KEY_EVENTS.items()},
    }


def write(out: Path) -> None:
    for relative, content in build().items():
        target = out / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    write(parser.parse_args().out)
