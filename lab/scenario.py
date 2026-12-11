"""Scenario discovery and loading.

Each scenario lives in `scenarios/<id>/` and contains:
  scenario.json  metadata and `docker run` arguments
  Dockerfile     builds the broken system
  TASK.md        the task as given to the solver (human or model)
  SOLUTION.md    reference solution with reasoning
  verify.py      `verify(container, scenario_dir) -> list[CheckResult]`
"""

from __future__ import annotations

import importlib.util
import json
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Callable

SCENARIOS_DIR = Path(__file__).resolve().parent.parent / "scenarios"


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    specialization: str
    difficulty: str
    summary: str
    run_args: tuple[str, ...]
    path: Path

    @property
    def image(self) -> str:
        return f"rlab/{self.id}"

    @property
    def container_name(self) -> str:
        return f"rlab-{self.id}"

    @property
    def task_text(self) -> str:
        return (self.path / "TASK.md").read_text(encoding="utf-8")


def _from_dir(path: Path) -> Scenario:
    meta = json.loads((path / "scenario.json").read_text(encoding="utf-8"))
    return Scenario(
        id=path.name,
        title=meta["title"],
        specialization=meta["specialization"],
        difficulty=meta["difficulty"],
        summary=meta["summary"],
        run_args=tuple(meta.get("run_args", [])),
        path=path,
    )


def load_all(root: Path = SCENARIOS_DIR) -> list[Scenario]:
    return [_from_dir(p) for p in sorted(root.iterdir()) if (p / "scenario.json").is_file()]


def get(key: str, root: Path = SCENARIOS_DIR) -> Scenario:
    """Find a scenario by full id or unique prefix, e.g. '01' or '01_nginx_config'."""
    scenarios = load_all(root)
    exact = [s for s in scenarios if s.id == key]
    if exact:
        return exact[0]
    matches = [s for s in scenarios if s.id.startswith(key)]
    if len(matches) == 1:
        return matches[0]
    known = ", ".join(s.id for s in scenarios)
    raise KeyError(f"No unique scenario matches '{key}'. Known scenarios: {known}")


def load_module(path: Path, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load module from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_sibling(anchor_file: str, module_name: str) -> ModuleType:
    """Load a helper module that sits next to a scenario's verify.py."""
    path = Path(anchor_file).resolve().parent / f"{module_name}.py"
    return load_module(path, f"rlab_{path.parent.name}_{module_name}")


def load_verifier(scenario: Scenario) -> Callable:
    module = load_module(scenario.path / "verify.py", f"rlab_{scenario.id}_verify")
    return module.verify
