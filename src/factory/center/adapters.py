"""Where the command center takes its answers from: the fixtures of the contract, or the command line."""

from __future__ import annotations

import io
import json
import re
from pathlib import Path
from typing import Any, Callable

from factory import code_graph
from factory.center import resources
from factory.cli import app, views
from factory.cli.output import Output

# In a checkout the fixtures lie with the contract. An installed package carries them beside this module (pyproject.toml).
_WITH_THE_CONTRACT = Path(__file__).resolve().parents[3] / "docs" / "03-architecture" / "spec" / "command-center" / "fixtures"
FIXTURES = _WITH_THE_CONTRACT if _WITH_THE_CONTRACT.is_dir() else Path(__file__).resolve().parent / "fixtures"
CASES = "mock/cases.json"                      # which fixture the mock answers with, kept with the fixtures
CASE = re.compile(r"[a-z]+")


class MockAdapter:
    """Answers with the fixtures of the contract, so that the frontend can be checked without a project."""

    source = "mock"

    def __init__(self, fixtures: Path = FIXTURES) -> None:
        self.fixtures = fixtures
        self.cases = json.loads((fixtures / CASES).read_text(encoding="utf-8"))

    def state(self) -> str:
        """What the answers are derived from: the fixtures, which do not move while the server runs."""
        return "fixtures"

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
    """The JSON object of `factory <words> --json` for the project, made in this process by the code of the command line."""
    out = Output(json_mode=True, stdout=io.StringIO(), stderr=io.StringIO())
    return app.answer([*words, "--json", "--project", str(project)], out)[1]


class LiveAdapter:
    """Answers from one project, through the reading commands that neither sign nor call GitHub: overview, chain, graph, workflow."""

    source = "live"

    def __init__(self, project: Path, run: Callable[..., dict[str, Any]] = run_command) -> None:
        self.project, self.run = project, run
        self._derived_from, self._answers = None, {}

    def get(self, resource: str, project: str | None = None, requirement: str | None = None,
            case: str | None = None) -> dict[str, Any]:
        """The answer for a resource. It is kept until a branch it was derived from moves (FR-148, proposed)."""
        now = self.state()
        if now != self._derived_from:
            self._derived_from, self._answers = now, {}
        key = (resource, project, requirement)
        if key not in self._answers:
            self._answers[key] = self._derive(resource, project, requirement)
        return self._answers[key]

    def state(self) -> str:
        """What the answers are derived from: the commits of the branches, the configuration of the clone, the graph file."""
        return views.snapshot(self.project) + code_graph.file_state(self.project)

    def _derive(self, resource: str, project: str | None, requirement: str | None) -> dict[str, Any]:
        answer = self.run(self.project, "overview")
        if answer["outcome"] not in resources.ANSWERED:
            return resources.envelope(resource, answer)
        overview = answer["data"]
        name = overview["frame"]["project"]
        if project not in (None, name):
            return resources.failure(resource, "usage", "project_unknown",
                                     f"this server shows the project {name}; no project is named {project}",
                                     {"action": "open the overview"}, "live")
        if resource in resources.PROJECTIONS:
            return resources.envelope(resource, answer, resources.PROJECTIONS[resource](overview), name, overview["commit"])
        answer = self.run(self.project, *((resource, requirement) if requirement else (resource,)))
        if answer["outcome"] not in resources.ANSWERED:
            return resources.envelope(resource, answer)
        data = resources.SECOND_PROJECTIONS[resource](overview, answer["data"])
        return resources.envelope(resource, answer, data, name, overview["commit"])
