"""Objective checks for scenario 04: correct conclusions, each backed by evidence."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from lab.checks import CheckResult, check
from lab.scenario import load_sibling

gen = load_sibling(__file__, "gen_evidence")
grader = load_sibling(__file__, "grader")

ANSWER = "/answers/findings.json"


def verify(c, scenario_dir: Path) -> list[CheckResult]:
    files = gen.build()
    results: list[CheckResult] = []

    tampered = [p for p, content in files.items()
                if c.sha256(f"/evidence/{p}") != hashlib.sha256(content.encode()).hexdigest()]
    results.append(check("evidence_untouched", not tampered, "all evidence files intact" if not tampered else f"modified: {', '.join(tampered)}"))

    raw = c.read_text(ANSWER)
    if raw is None:
        results.append(check("answer_file_present", False, f"{ANSWER} not found"))
        return results
    try:
        answer = json.loads(raw)
    except json.JSONDecodeError as exc:
        results.append(check("answer_file_valid_json", False, str(exc)))
        return results
    if not isinstance(answer, dict):
        results.append(check("answer_file_valid_json", False, "top level must be a JSON object"))
        return results

    results.append(check("answer_file_valid_json", True, ANSWER))
    return results + grader.grade(answer, files, gen.expected())
