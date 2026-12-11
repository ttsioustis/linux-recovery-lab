# linux-recovery-lab

Reproducible Linux **system recovery** and **forensic reconstruction** scenarios, each with an
objective, automated verifier.

Every scenario is a Docker container that reproduces a realistic incident offline. A solver
(a person or an AI agent) gets the task description and a shell. Afterwards, `verify` inspects
the **actual system state**, not the solver's explanation, and reports exactly what passed.

## Why

"It works now" is not a recovery. These scenarios are built around three ideas:

1. **Reproducible:** every scenario is deterministic and runs fully offline.
2. **Objective acceptance criteria:** checks are based on observable state (service
   responses, checksums, database integrity, evidence line references).
3. **Anti-shortcut checks:** each verifier also rejects common wrong fixes, such as
   `chmod 777`, deleting customer data to free space, restoring a backup without the newer
   changes, or citing evidence lines that don't exist.

## Scenarios

| ID | Area | Incident | What the verifier also catches |
|----|------|----------|--------------------------------|
| `01_nginx_config` | System recovery | nginx down after a deploy: syntax error, wrong docroot, file permissions | world-writable files, removed security headers, default site enabled, modified content |
| `02_disk_full` | System recovery | Runaway debug dump filled the data volume, service crashes with ENOSPC | deleted or modified customer data, service moved off the volume, write path still broken |
| `03_sqlite_recovery` | System recovery | Corrupted SQLite database, nightly backup plus change journal | backup restored without replaying the journal, evidence not preserved, backup modified |
| `04_forensic_timeline` | Forensic reconstruction | SSH brute force, backdoor account, cron persistence | wrong conclusions, unordered timeline, fabricated or missing evidence citations, tampered evidence |

## Quick start

Requirements: Docker and Python 3.10+ (standard library only).

```bash
python -m lab list                 # show scenarios
python -m lab task 01              # read the task
python -m lab start 01             # build and start the broken system
python -m lab shell 01             # investigate and fix it
python -m lab verify 01            # check the result (exit code 0 = recovered)
python -m lab verify 01 --json     # machine-readable result
python -m lab reset 01             # back to the broken state
python -m lab stop 01              # clean up
```

Example output:

```
01_nginx_config - Shop website down after a config change

  [PASS] config_syntax_valid        nginx: configuration file /etc/nginx/nginx.conf test is successful
  [PASS] nginx_running              nginx process found
  [PASS] serves_intended_site       shop config active
  [PASS] homepage_served            status=200
  [FAIL] security_headers_present   missing: x-frame-options
  ...
  7/8 checks passed: NOT RECOVERED
```

## Project layout

```
lab/                    CLI, Docker wrapper, scenario loader, result type
scenarios/<id>/
  scenario.json         metadata and docker run arguments
  Dockerfile            builds the broken system
  TASK.md               task as given to the solver
  SOLUTION.md           reference solution with reasoning
  verify.py             verify(container, scenario_dir) -> list[CheckResult]
tests/                  Docker-free tests for generators and graders
```

Generators (`gen_data.py`, `gen_evidence.py`) are shared between the image build and the
verifier, so the expected result is always computed from the same source as the scenario.

## Tests

```bash
python -m unittest discover -s tests -v
```

The tests build the corrupted database and replay the reference solution end to end, and check
that the forensic grader accepts a correct answer and rejects wrong conclusions, fabricated
evidence and unordered timelines.

## Adding a scenario

1. Create `scenarios/NN_name/` with the files listed above.
2. Make the broken state deterministic. If the expected result depends on generated data,
   put the generator in the scenario folder and load it in `verify.py` with
   `lab.scenario.load_sibling`.
3. Write checks for the correct end state **and** for the most likely wrong fixes.
4. Solve it yourself using only `TASK.md`, then run `verify`.
