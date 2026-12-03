"""Where the command center takes its answers from: the fixtures of the contract, or the command line."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

from factory.center import resources

FIXTURES = Path(__file__).resolve().parents[3] / "docs" / "03-architecture" / "spec" / "command-center" / "fixtures"
TIMEOUT_SECONDS = 60
CASES = "mock/cases.json"                      # which fixture the mock answers with, kept with the fixtures
CASE = re.compile(r"[a-z]+")


class MockAdapter:
    """Answers with the fixtures of the contract, so that the frontend can be checked without a project."""

    source = "mock"

    def __init__(self, fixtures: Path = FIXTURES) -> None:
        self.fixtures = fixtures
        self.cases = json.loads((fixtures / CASES).read_text(encoding="utf-8"))

    def get(self, resource: str, project: str | None = None, requirement: str | None = None,
            case: str | None = None) -> dict[str, Any]:
        if case is None:
            case = self.cases["by_identifier"].get(requirement or project, self.cases["default"][resource])
        path = self.fixtures / f"{resource}.{case}.json"
        if not CASE.fullmatch(case) or not path.is_file():
            return resources.failure(resource, "usage", "fixture_unknown", f"the contract has no fixture {resource}.{case}.json",
                                     {"action": "leave out ?case=, or name a case that exists"}, "mock")
        return json.loads(path.read_text(encoding="utf-8"))


def run_command(project: Path, *words: str) -> dict[str, Any]:
    """The JSON object `factory <words> --json` writes for the project; an answer of its own if it writes none."""
    try:
        done = subprocess.run([sys.executable, "-m", "factory.cli", *words, "--json", "--project", str(project)],
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                              timeout=TIMEOUT_SECONDS)
        return json.loads(done.stdout)
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        return {"outcome": "environment", "data": {}, "next": {"command": "factory doctor"},
                "error": {"code": "core_no_answer", "text": f"factory {' '.join(words)} gave no answer: {type(exc).__name__}"}}


class LiveAdapter:
    """Answers from one project, through the reading commands that neither sign nor call GitHub: overview and chain."""

    source = "live"

    def __init__(self, project: Path, run: Callable[..., dict[str, Any]] = run_command) -> None:
        self.project, self.run = project, run

    def get(self, resource: str, project: str | None = None, requirement: str | None = None,
            case: str | None = None) -> dict[str, Any]:
        answer = self.run(self.project, "overview")
        if answer["outcome"] not in resources.ANSWERED:
            return resources.envelope(resource, answer)
        overview = answer["data"]
        name = overview["frame"]["project"]
        if project not in (None, name):
            return resources.failure(resource, "usage", "project_unknown",
                                     f"this server shows the project {name}; no project is named {project}",
                                     {"action": "open the overview"}, "live")
        if resource != "chain":
            return resources.envelope(resource, answer, resources.PROJECTIONS[resource](overview), name, overview["commit"])
        answer = self.run(self.project, "chain", requirement)
        if answer["outcome"] not in resources.ANSWERED:
            return resources.envelope(resource, answer)
        return resources.envelope(resource, answer, resources.chain(overview, answer["data"]), name, overview["commit"])
