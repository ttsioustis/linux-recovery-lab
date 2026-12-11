"""Pure grading logic for the forensic scenario (no Docker needed, so it is unit-testable).

The grader checks two things:
  1. The conclusions are correct.
  2. Every timeline entry is backed by a real evidence line ("path:line"), and the key
     events are actually cited. Unsupported or fabricated references fail.
"""

from __future__ import annotations

from datetime import datetime

from lab.checks import CheckResult, check

SCALAR_FIELDS = [
    "attacker_ip",
    "compromised_account",
    "backdoor_account",
    "persistence_file",
    "persistence_command",
]


def _norm(value: object) -> str:
    return str(value or "").strip().lower()


def _parse_time(value: object) -> datetime | None:
    text = str(value or "").strip().replace(" ", "T").rstrip("Z")
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _refs(entry: dict) -> list[str]:
    evidence = entry.get("evidence")
    if isinstance(evidence, str):
        return [evidence]
    if isinstance(evidence, list):
        return [str(item) for item in evidence]
    return []


def _ref_resolves(ref: str, files: dict[str, str]) -> bool:
    path, _, line = ref.strip().lstrip("/").rpartition(":")
    if path.startswith("evidence/"):
        path = path[len("evidence/"):]
    if path not in files or not line.isdigit():
        return False
    return 1 <= int(line) <= len(files[path].splitlines())


def _canonical(ref: str) -> str:
    path, _, line = ref.strip().lstrip("/").rpartition(":")
    if path.startswith("evidence/"):
        path = path[len("evidence/"):]
    return f"{path}:{line}"


def grade(answer: dict, files: dict[str, str], expected: dict) -> list[CheckResult]:
    results: list[CheckResult] = []

    for field in SCALAR_FIELDS:
        given = answer.get(field)
        results.append(check(field, _norm(given) == _norm(expected[field]), f"answered: {given!r}"))

    given_time = _parse_time(answer.get("initial_access_time"))
    results.append(check("initial_access_time", given_time == _parse_time(expected["initial_access_time"]),
                         f"answered: {answer.get('initial_access_time')!r}"))

    timeline = answer.get("timeline")
    valid_entries = isinstance(timeline, list) and all(
        isinstance(e, dict) and e.get("time") and e.get("event") and _refs(e) for e in timeline
    )
    results.append(check("timeline_well_formed", valid_entries and len(timeline) >= 4,
                         f"{len(timeline) if isinstance(timeline, list) else 0} entries (need >= 4 with time, event, evidence)"))
    if not valid_entries:
        return results

    times = [_parse_time(e["time"]) for e in timeline]
    ordered = all(t is not None for t in times) and times == sorted(times)
    results.append(check("timeline_chronological", ordered, "sorted by time" if ordered else "unparseable or out-of-order times"))

    all_refs = [ref for e in timeline for ref in _refs(e)]
    broken = [ref for ref in all_refs if not _ref_resolves(ref, files)]
    results.append(check("evidence_references_resolve", not broken,
                         f"{len(all_refs)} references valid" if not broken else f"invalid: {', '.join(broken[:5])}"))

    cited = {_canonical(ref) for ref in all_refs}
    missing = [name for name, ref in expected["key_evidence"].items() if ref not in cited]
    results.append(check("key_events_cited", not missing,
                         "all key events supported by evidence" if not missing else f"not cited: {', '.join(missing)}"))
    return results
