"""Where the command center takes its answers from: the fixtures of the contract, or the command line.

One thing is not an answer: a decision on a change, approve or reject, which
the page asks for with a click while a session is open (FR-174, the second
step of RC-005). The live adapter hands it to the core in a process of its own, with
the identifier of the run, the reason of a rejection, and nothing else; that
process gets no path of a key, and signs with the session key or refuses. The
mock answers a fixture.
"""

from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

from factory import code_graph, session as session_module
from factory.center import resources
from factory.cli import app, views
from factory.cli.output import Output

# In a checkout the fixtures lie with the contract. An installed package carries them beside this module (pyproject.toml).
_WITH_THE_CONTRACT = Path(__file__).resolve().parents[3] / "docs" / "03-architecture" / "spec" / "command-center" / "fixtures"
FIXTURES = _WITH_THE_CONTRACT if _WITH_THE_CONTRACT.is_dir() else Path(__file__).resolve().parent / "fixtures"
CASES = "mock/cases.json"                      # which fixture the mock answers with, kept with the fixtures
CASE = re.compile(r"[a-z]+")
DECISION_WORDS = {"approve": ("approve", "change"), "reject": ("reject",)}       # the subcommand of each decision
DECISION_FIXTURES = {"approve": "normal", "reject": "rejected"}                  # what the mock answers
KEY_VARIABLES = ("FACTORY_HUMAN_KEY", "FACTORY_RECORDING_KEY")                  # the process of the core gets neither
CORE_TIMEOUT = 180.0                                                             # seconds: the core pushes and labels on GitHub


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

    def decide(self, run: str, decision: str, reason: str | None = None) -> dict[str, Any]:
        """The fixture of a decision: nothing is signed, the mock has no project."""
        return self.get("decision", case=DECISION_FIXTURES[decision])


def run_command(project: Path, *words: str) -> dict[str, Any]:
    """The JSON object of `factory <words> --json` for the project, made in this process by the code of the command line."""
    out = Output(json_mode=True, stdout=io.StringIO(), stderr=io.StringIO())
    return app.answer([*words, "--json", "--project", str(project)], out)[1]


def run_decision(project: Path, run: str, decision: str, reason: str | None = None) -> dict[str, Any]:
    """The JSON object of `factory approve change RUN --session --json` (or `reject … --reason`), made by the core in a process of its own.

    The process gets the identifier of the run, the folder of the project and,
    for a rejection, the reason the human typed; no other text of the request,
    and an environment without the paths of the keys: it can sign with the
    session key of an open session only.
    """
    words = [sys.executable, "-m", "factory.cli", *DECISION_WORDS[decision], run, "--session", "--json", "--plain",
             "--project", str(project)]
    if decision == "reject":
        words.append(f"--reason={reason}")           # one argument, whatever the reason starts with
    environment = {name: value for name, value in os.environ.items() if name not in KEY_VARIABLES}
    try:
        done = subprocess.run(words, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                              env=environment, timeout=CORE_TIMEOUT)
    except subprocess.TimeoutExpired:
        return _core_not_answered(f"the core did not answer within {CORE_TIMEOUT:.0f} seconds; look at the terminal of factory serve")
    try:
        return json.loads(done.stdout)
    except ValueError:
        return _core_not_answered(f"the core ended with exit code {done.returncode} and no answer")


def _core_not_answered(text: str) -> dict[str, Any]:
    return {"outcome": "environment", "data": {}, "next": {"command": "factory doctor"}, "error": {"code": "core_not_answered", "text": text}}


class LiveAdapter:
    """Answers from one project, through the reading commands that neither sign nor call GitHub: overview, chain, graph, workflow."""

    source = "live"

    def __init__(self, project: Path, run: Callable[..., dict[str, Any]] = run_command,
                 decide: Callable[..., dict[str, Any]] = run_decision) -> None:
        self.project, self.run, self._decide = project, run, decide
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
        """What the answers are derived from: the commits of the branches, the configuration of the clone, the graph file, the key file."""
        return views.snapshot(self.project) + code_graph.file_state(self.project) + session_module.key_state(self.project)

    def decide(self, run: str, decision: str, reason: str | None = None) -> dict[str, Any]:
        """The answer of the core to a decision on the change of a run, as the envelope of the resource `decision`."""
        answer = self._decide(self.project, run, decision, reason)
        data = {key: value for key, value in answer["data"].items() if key != "project"} if answer["outcome"] in resources.ANSWERED else None
        return resources.envelope("decision", answer, data)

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
        words = resources.COMMAND_WORDS.get(resource, (resource,)) + ((requirement,) if requirement else ())
        answer = self.run(self.project, *words)
        if answer["outcome"] not in resources.ANSWERED:
            return resources.envelope(resource, answer)
        data = resources.SECOND_PROJECTIONS[resource](overview, answer["data"])
        return resources.envelope(resource, answer, data, name, overview["commit"])
