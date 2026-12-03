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
LOCAL = "local"                                # how the one project of a live server is addressed (no command returns its identifier)
TIMEOUT_SECONDS = 60

# The fixture a mock answers with (frontend-handoff.md, section 3), and the two identifiers whose fixture is the empty case.
DEFAULT_CASE = {"overview": "warning", "project": "warning", "inbox": "normal", "chain": "normal"}
EMPTY_FOR = ("beamcheck", "REQ-0002")
CASE = re.compile(r"[a-z]+")


class MockAdapter:
    """Answers with the fixtures of the contract, so that the frontend can be checked without a project."""

    source = "mock"

    def __init__(self, fixtures: Path = FIXTURES) -> None:
        self.fixtures = fixtures

    def get(self, resource: str, project: str | None = None, requirement: str | None = None,
            case: str | None = None) -> dict[str, Any]:
        if case is None:
            case = "empty" if (requirement or project) in EMPTY_FOR else DEFAULT_CASE[resource]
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
    """Answers from one project, through the reading commands that neither sign nor call GitHub: inbox and chain."""

    source = "live"

    def __init__(self, project: Path, run: Callable[..., dict[str, Any]] = run_command) -> None:
        self.project, self.run = project, run

    def get(self, resource: str, project: str | None = None, requirement: str | None = None,
            case: str | None = None) -> dict[str, Any]:
        if project not in (None, LOCAL):
            return resources.failure(resource, "usage", "project_unknown",
                                     f"this server shows one project, addressed as {LOCAL}; no project is named {project}",
                                     {"action": "open the overview"}, "live")
        words = ("chain", requirement) if resource == "chain" else ("inbox",)
        return resources.envelope(resource, self.run(self.project, *words), resources.now())
