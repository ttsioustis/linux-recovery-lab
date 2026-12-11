"""Result type shared by all scenario verifiers."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    detail: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def check(name: str, passed: object, detail: str = "") -> CheckResult:
    """Create a check result; `passed` is coerced to bool so callers can pass expressions."""
    return CheckResult(name=name, passed=bool(passed), detail=detail)
