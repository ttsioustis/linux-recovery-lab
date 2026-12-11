"""Command-line interface.

    python -m lab list
    python -m lab task 01
    python -m lab start 01
    python -m lab shell 01
    python -m lab verify 01 [--json]
    python -m lab reset 01
    python -m lab stop 01
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from lab import scenario as scen
from lab.checks import CheckResult
from lab.container import Container, DockerError, docker


def _start(s: scen.Scenario, build: bool) -> None:
    if build:
        print(f"Building image {s.image} ...")
        docker("build", "-t", s.image, str(s.path), capture=False)
    docker("rm", "-f", s.container_name, check=False)
    docker("run", "-d", "--name", s.container_name, "--hostname", "web01", *s.run_args, s.image)
    print(f"Started {s.container_name}. Open a shell with: python -m lab shell {s.id}")


def cmd_list(_: argparse.Namespace) -> int:
    for s in scen.load_all():
        print(f"{s.id:<24} [{s.specialization}, {s.difficulty}] {s.title}")
        print(f"{'':<24} {s.summary}")
    return 0


def cmd_task(args: argparse.Namespace) -> int:
    print(scen.get(args.scenario).task_text)
    return 0


def cmd_start(args: argparse.Namespace) -> int:
    _start(scen.get(args.scenario), build=not args.no_build)
    return 0


def cmd_reset(args: argparse.Namespace) -> int:
    s = scen.get(args.scenario)
    print(f"Resetting {s.id} to its original broken state ...")
    _start(s, build=False)
    return 0


def cmd_stop(args: argparse.Namespace) -> int:
    s = scen.get(args.scenario)
    docker("rm", "-f", s.container_name, check=False)
    print(f"Removed {s.container_name}.")
    return 0


def cmd_shell(args: argparse.Namespace) -> int:
    s = scen.get(args.scenario)
    os.execvp("docker", ["docker", "exec", "-it", s.container_name, "bash"])
    return 0  # not reached


def _print_report(s: scen.Scenario, results: list[CheckResult]) -> None:
    print(f"\n{s.id} - {s.title}\n")
    width = max((len(r.name) for r in results), default=10)
    for r in results:
        mark = "PASS" if r.passed else "FAIL"
        print(f"  [{mark}] {r.name:<{width}}  {r.detail}")
    passed = sum(r.passed for r in results)
    verdict = "RECOVERED" if passed == len(results) else "NOT RECOVERED"
    print(f"\n  {passed}/{len(results)} checks passed: {verdict}\n")


def cmd_verify(args: argparse.Namespace) -> int:
    s = scen.get(args.scenario)
    container = Container(s.container_name)
    if not container.is_running():
        print(f"Container {s.container_name} is not running. Start it with: python -m lab start {s.id}", file=sys.stderr)
        return 2
    results = scen.load_verifier(s)(container, s.path)
    all_passed = all(r.passed for r in results)
    if args.json:
        print(json.dumps({"scenario": s.id, "passed": all_passed, "checks": [r.to_dict() for r in results]}, indent=2))
    else:
        _print_report(s, results)
    return 0 if all_passed else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="lab", description="Linux recovery and forensics lab")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="list scenarios").set_defaults(func=cmd_list)
    for name, func, help_text in [
        ("task", cmd_task, "print the task description"),
        ("reset", cmd_reset, "recreate the container in its broken state"),
        ("stop", cmd_stop, "remove the container"),
        ("shell", cmd_shell, "open a bash shell in the container"),
    ]:
        p = sub.add_parser(name, help=help_text)
        p.add_argument("scenario")
        p.set_defaults(func=func)

    p = sub.add_parser("start", help="build the image and start the broken system")
    p.add_argument("scenario")
    p.add_argument("--no-build", action="store_true", help="reuse the existing image")
    p.set_defaults(func=cmd_start)

    p = sub.add_parser("verify", help="check the system state objectively")
    p.add_argument("scenario")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.set_defaults(func=cmd_verify)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (DockerError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
