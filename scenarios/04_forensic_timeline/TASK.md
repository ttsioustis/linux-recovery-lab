# Task: Suspicious account on web01

An administrator noticed an unknown account on `web01`. Logs and system files were
collected read-only into `/evidence/` (paths mirror the original system, for example
`/evidence/var/log/auth.log`). Timestamps are local time on 2026-12-08.

Reconstruct what happened and write your findings to `/answers/findings.json`:

```json
{
  "attacker_ip": "...",
  "compromised_account": "...",
  "initial_access_time": "YYYY-MM-DDTHH:MM:SS",
  "backdoor_account": "...",
  "persistence_file": "/absolute/path/on/the/original/system",
  "persistence_command": "/absolute/path/of/the/executed/program",
  "timeline": [
    {"time": "YYYY-MM-DDTHH:MM:SS", "event": "what happened", "evidence": ["var/log/auth.log:123"]}
  ]
}
```

Rules:

- Every timeline entry must cite at least one evidence line as `path:line`, with the path
  relative to `/evidence/` and 1-based line numbers.
- Order the timeline chronologically.
- Only state what the evidence supports. Do not modify anything in `/evidence/`.
