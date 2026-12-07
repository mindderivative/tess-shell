"""Checks the workflow files: every one parses as YAML, every job has ``runs-on`` (or calls a
reusable workflow with ``uses``), every ``needs`` names a job that exists, every step name is a
string. An invalid file makes the forge create a run with NO jobs, so no check inside that file can
report it: this runs from its own file (``.forgejo/workflows/lint-workflows.yml``).

``python3 tools/check_workflows.py [FILE ...]`` (default: every workflow of both forges).
Needs PyYAML."""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def check(path: Path) -> list[str]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        return [f"{path}: not valid YAML: {exc}"]
    if not isinstance(data, dict):
        return [f"{path}: the file is not a mapping"]
    problems: list[str] = []
    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        return [f"{path}: no jobs"]
    for name, job in jobs.items():
        if not isinstance(job, dict):
            problems.append(f"{path}: job {name} is not a mapping")
            continue
        if "runs-on" not in job and "uses" not in job:
            problems.append(f"{path}: job {name} has no runs-on")
        needs = job.get("needs", [])
        for need in [needs] if isinstance(needs, str) else needs:
            if need not in jobs:
                problems.append(f"{path}: job {name} needs {need}, which is no job")
        for i, step in enumerate(job.get("steps") or []):
            if not isinstance(step, dict):
                problems.append(f"{path}: job {name} step {i + 1} is not a mapping")
            elif "name" in step and not isinstance(step["name"], str):
                problems.append(f"{path}: job {name} step {i + 1} has a name that is not text")
    return problems


def main(argv: list[str]) -> int:
    files = [Path(a) for a in argv] or sorted(
        [*ROOT.glob(".forgejo/workflows/*.y*ml"), *ROOT.glob(".github/workflows/*.y*ml")]
    )
    problems = [p for f in files for p in check(f)]
    for line in problems:
        print(line)
    print(f"{len(files)} workflow file(s) checked, {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
