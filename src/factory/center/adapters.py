"""Where the command center takes its answers from: the fixtures of the contract, or the command line.

One thing is not an answer: a decision on a change, approve or reject, which
the page asks for with a click while a session is open (FR-174, the second
step of RC-005). The live adapter hands it to the core in a process of its own, with
the identifier of the run, the reason of a rejection, and nothing else; that
process gets no path of a key, and signs with the session key or refuses. The
mock answers a fixture. The operations of IR-035 (the module `routes`) start the
core in the same way, and find their project through `locate`.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable

from factory import code_graph, general_manager, session as session_module, shell
from factory.application import agent_use, answer as answering, carry_on, config, drafts, gm, managers, memory, plan, read, registry, session as sessions, stops, views
from factory.application.context import READING, Context
from factory.application.errors import CommandError
from factory.center import conversations, resources, stopping, workspace

# In a checkout the fixtures lie with the contract. An installed package carries them beside this module (pyproject.toml).
_WITH_THE_CONTRACT = Path(__file__).resolve().parents[3] / "docs" / "03-architecture" / "spec" / "command-center" / "fixtures"
FIXTURES = _WITH_THE_CONTRACT if _WITH_THE_CONTRACT.is_dir() else Path(__file__).resolve().parent / "fixtures"
CASES = "mock/cases.json"                      # which fixture the mock answers with, kept with the fixtures
CASE = re.compile(r"[a-z]+")
DECISION_WORDS = {"approve": ("approve", "change"), "reject": ("reject",)}       # the subcommand of each decision
DECISION_FIXTURES = {"approve": "normal", "reject": "rejected"}                  # what the mock answers
KEY_VARIABLES = ("FACTORY_HUMAN_KEY", "FACTORY_RECORDING_KEY", "FACTORY_ASSISTANT_API_KEY")   # the process of the core gets none
NO_HUMAN_KEY = {"FACTORY_NO_HUMAN_KEY": "1"}    # and resolves no human key from the configuration file either (SR-055)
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
            case: str | None = None, task: str | None = None, node: str | None = None) -> dict[str, Any]:
        if case is None:
            named = {**self.cases["by_identifier"], **self.cases["by_resource"].get(resource, {})}
            case = named.get(requirement or task or node or project, self.cases["default"][resource])
        path = self.fixtures / f"{resource}.{case}.json"
        if not CASE.fullmatch(case) or not path.is_file():
            return resources.failure(resource, "usage", "fixture_unknown", f"the contract has no fixture {resource}.{case}.json",
                                     {"action": "leave out ?case=, or name a case that exists"}, "mock")
        return json.loads(path.read_text(encoding="utf-8"))

    def decide(self, run: str, decision: str, reason: str | None = None) -> dict[str, Any]:
        """The fixture of a decision: nothing is signed, the mock has no project."""
        return self.get("decision", case=DECISION_FIXTURES[decision])

    def act(self, operation: str, case: str | None = None, question: str | None = None) -> dict[str, Any]:
        """The fixture of an operation of IR-035, `action.<case>.<operation>.json`: nothing is started, the mock has no project.
        A suggested question of a manager has a fixture of its own; `by_operation` names what the core always answers otherwise."""
        case = case or self.cases["by_question"].get(operation, {}).get(question) or self.cases["by_operation"].get(operation, "normal")
        path = self.fixtures / f"action.{case}.{operation}.json"
        if not CASE.fullmatch(case) or not path.is_file():
            return resources.failure("action", "usage", "fixture_unknown", f"the contract has no fixture action.{case}.{operation}.json",
                                     {"action": "leave out ?case=, or name normal, refused or error"}, "mock")
        return json.loads(path.read_text(encoding="utf-8"))


# The operations the command center reads, by the words of the command that runs the same operation (FR-195): the words
# name the operation, what follows them is its argument.
OPERATIONS = {("overview",): read.overview, ("chain",): read.chain, ("graph",): read.graph, ("workflow",): read.workflow,
              ("portfolio",): read.portfolio, ("roles",): read.roles_catalog, ("session", "status"): sessions.session_status, ("plan", "list"): plan.plan_list,
              ("gm", "proposals"): gm.gm_proposals, ("gm", "show"): managers.gm_show, ("ops", "show"): managers.ops_show}
REGISTRY_OPERATIONS = (("portfolio",), ("gm", "proposals"), ("gm", "show"))           # they answer for every registered project
# What only the command center reads, with no command of its own (C.1e): the drafts, from their branches, the chain of every
# task in nine links and, for the watcher of `factory serve --session`, what goes on without a click (issue #139)
CENTER_OPERATIONS = {("drafts",): drafts.draft_list, ("draft",): drafts.draft_show, ("lifecycle",): read.lifecycle, ("carry-on",): carry_on.carry_on,
                     ("network",): read.network, ("network-node",): read.network_node,                      # FR-202
                     ("memory",): memory.memory, ("agent-use",): agent_use.agent_use}


def run_command(project: Path | None, *words: str) -> dict[str, Any]:
    """The JSON object `factory <words> --json` answers for the project, made in this process by the operation that command
    calls (FR-195). Without a project the operation reads the registry of the human, as `factory portfolio` does."""
    operations = {**OPERATIONS, **CENTER_OPERATIONS}
    named = next(key for key in operations if tuple(words[:len(key)]) == key)
    label = " ".join(named)
    try:
        context = Context(config.load(SimpleNamespace(project=str(project) if project is not None else None)), reading=label in READING)
    except Exception as exc:                                 # the configuration cannot be read: the answer says so
        return answering.as_json(label, answering.completed(answering.failed(exc), label), None)
    spans = {"registry": str(registry.registry_file())} if named in REGISTRY_OPERATIONS else None
    return answering.answer(label, context, lambda: operations[named](context, *words[len(named):]), spans)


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
    return run_core(words)


def core_environment() -> dict[str, str]:
    """The environment of a process of the core started for the page: the server's, without a key, without the human key."""
    return {**{name: value for name, value in os.environ.items() if name not in KEY_VARIABLES}, **NO_HUMAN_KEY}


def run_core(words: list[str], timeout: float = CORE_TIMEOUT, environment: Callable[[], dict[str, str]] = core_environment) -> dict[str, Any]:
    """The JSON answer of the core to the command line `words`, in a process of its own without a terminal."""
    try:
        done = stopping.CLICKS.run(words, stdin=subprocess.DEVNULL, env=environment(), timeout=timeout)
    except stopping.Closed:
        return _core_not_answered("the server stops; nothing was handed to the core")
    except subprocess.TimeoutExpired:
        return _core_not_answered(f"the core did not answer within {timeout:.0f} seconds; look at the terminal of factory serve")
    try:
        return shell.received(json.loads(done.stdout))
    except ValueError:
        return _core_not_answered(f"the core ended with exit code {done.returncode} and no answer")


def _core_not_answered(text: str) -> dict[str, Any]:
    return {"outcome": "environment", "data": {}, "next": {"command": "factory doctor"}, "error": {"code": "core_not_answered", "text": text}}


def proposals_answer(run: Callable[..., dict[str, Any]]) -> dict[str, Any]:
    """The resource `proposals`: what `factory gm proposals --json` answers across the registry, the General Manager's files in the
    state of the human (RC-017, IR-034). It belongs to no project, so every server answers it."""
    answer = run(None, "gm", "proposals")
    if answer["outcome"] not in resources.ANSWERED:
        return resources.envelope("proposals", answer)
    made = resources.envelope("proposals", answer, resources.proposals(answer["data"]))
    made["derived"]["commits"] = []
    return made


def proposals_state() -> str:
    """What the proposals are derived from: the files of the General Manager, so that a run or a dismissal is a change (IR-026)."""
    return general_manager.Store(general_manager.folder()).state()


class LiveAdapter:
    """Answers from one project, through the reading commands that neither sign nor call GitHub: overview, chain, graph, workflow;
    and the proposals of the General Manager, which belong to the human, not to a project."""

    source = "live"

    def __init__(self, project: Path, run: Callable[..., dict[str, Any]] = run_command,
                 decide: Callable[..., dict[str, Any]] = run_decision) -> None:
        self.project, self.run, self._decide = project, run, decide
        self._kept: tuple[str | None, dict] = (None, {})    # a state and its answers, always replaced together

    def get(self, resource: str, project: str | None = None, requirement: str | None = None,
            case: str | None = None, task: str | None = None, node: str | None = None) -> dict[str, Any]:
        """The answer for a resource. It is kept until a branch it was derived from moves (FR-148, proposed). Several requests
        ask at once: each stays with the answers of the state it found, so it never writes an old answer among the new ones.
        Two may derive the same answer; a lock would hold up every other resource for seconds."""
        if resource == "proposals":
            return proposals_answer(self.run)
        if resource in workspace.RESOURCES:             # not kept: the sums of the day change with the clock
            found = self.locate(resource, project)
            return found if isinstance(found, dict) else workspace.answer(self.run, resource, self.project)
        if resource == conversations.RESOURCE:
            found = self.locate(resource, project)
            return found if isinstance(found, dict) else conversations.answer(self.run, self.project if project else None, project)
        now = self.state()
        derived_from, answers = self._kept
        if now != derived_from:
            answers = {}
            self._kept = now, answers
        argument = requirement or task or node
        key = (resource, project, argument)
        if key not in answers:
            answers[key] = self._derive(resource, project, argument)
        return answers[key]

    def state(self) -> str:
        """What the answers are derived from: the commits of the branches and of the draft branches, the configuration of the
        clone, the graph file, the key file, the notes of this machine on what stopped."""
        return (views.snapshot(self.project) + drafts.state(self.project) + code_graph.file_state(self.project)
                + session_module.key_state(self.project) + stops.state(self.project) + conversations.state(self.project) + proposals_state())

    def locate(self, resource: str, project: str | None = None, run: str | None = None) -> Any:
        """This adapter, if it serves the project named; else the refusal as the envelope of `resource`. The core knows the run."""
        if project in (None, _id_of(self)):
            return self
        return resources.failure(resource, "usage", "project_unknown", f"this server shows one project; no project is named {project}",
                                 {"action": "open the overview"}, "live")

    def plan(self, plan: str) -> tuple[str | None, dict[str, Any] | None]:
        """The folder of the project and the row of the plan in the resource `plans`; None and None if it holds no such plan."""
        answer = self.get("plans")
        rows = answer["data"]["plans"] if answer["outcome"] in resources.ANSWERED else []
        return next(((str(self.project), row) for row in rows if row["plan"] == plan), (None, None))

    def decide(self, run: str, decision: str, reason: str | None = None) -> dict[str, Any]:
        """The answer of the core to a decision on the change of a run, as the envelope of the resource `decision`."""
        answer = self._decide(self.project, run, decision, reason)
        data = {key: value for key, value in answer["data"].items() if key != "project"} if answer["outcome"] in resources.ANSWERED else None
        return resources.envelope("decision", answer, data)

    def _derive(self, resource: str, project: str | None, argument: str | None) -> dict[str, Any]:
        """The envelope of `resource`; `argument` is the requirement of a chain, the task of a draft or a node of the network."""
        answer = self.run(self.project, "overview")
        if answer["outcome"] not in resources.ANSWERED:
            return resources.envelope(resource, answer)
        overview = answer["data"]
        name = overview["frame"]["project"]
        if project not in (None, name):
            return resources.failure(resource, "usage", "project_unknown",
                                     f"this server shows the project {name}; no project is named {project}",
                                     {"action": "open the overview"}, "live")
        if resource == "portfolio":
            return resources.failure(resource, "usage", "portfolio_not_served", f"this server shows the one project {name}; the "
                                     "portfolio of the registered projects is served by factory serve without a project (RC-012)",
                                     {"action": "open the overview"}, "live")
        if resource in resources.PROJECTIONS:
            return resources.envelope(resource, answer, resources.PROJECTIONS[resource](overview), name, overview["commit"])
        words = resources.COMMAND_WORDS.get(resource, (resource,)) + ((argument,) if argument else ())
        answer = self.run(self.project, *words)
        if answer["outcome"] not in resources.ANSWERED:
            return resources.envelope(resource, answer)
        data = resources.SECOND_PROJECTIONS[resource](overview, answer["data"])
        return resources.envelope(resource, answer, data, name, overview["commit"])


class RegistryAdapter:
    """Answers for the registered projects: one live adapter per project, found again at every look (IR-030; RC-012).

    The registry is read whenever the state is asked for, so a project the
    human adds or removes is seen within the update interval and without a
    restart. `overview` and `inbox` hold every project; `projects` lists the
    registry with what each clone says; `portfolio` is `factory portfolio
    --json`; `proposals` is `factory gm proposals --json`; a resource of one
    project goes to the adapter of that project.
    A decision finds its project by the run and is refused if the run is not
    unique across the projects.
    """

    source = "live"

    def __init__(self, folders: Callable[[], list[Path]] = registry.read, make: Callable[[Path], Any] = LiveAdapter,
                 run: Callable[..., dict[str, Any]] = run_command) -> None:
        self._folders, self._make, self.run = folders, make, run
        self._adapters: dict[Path, Any] = {}

    def adapters(self) -> list[Any]:
        """The adapter of every registered folder, in the order of the registry. Raises what reading the registry raises."""
        listed = self._folders()
        self._adapters = {folder: self._adapters.get(folder) or self._make(folder) for folder in listed}
        return list(self._adapters.values())

    def state(self) -> str:
        """The registry and what every adapter is derived from; a change of either is a change of the picture."""
        try:
            adapters = self.adapters()
        except CommandError as exc:
            return exc.text
        return json.dumps([str(folder) for folder in self._adapters]) + "".join(adapter.state() for adapter in adapters) + proposals_state()

    def get(self, resource: str, project: str | None = None, requirement: str | None = None,
            case: str | None = None, task: str | None = None, node: str | None = None) -> dict[str, Any]:
        try:
            adapters = self.adapters()
        except CommandError as exc:
            return resources.failure(resource, exc.outcome, exc.code, exc.text, exc.next or {"action": "correct the registry"}, "live")
        if resource == "projects":
            return self._projects()
        if resource == "portfolio":
            return self._portfolio()
        if resource == "proposals":
            return proposals_answer(self.run)
        if resource in workspace.RESOURCES and project is None:
            return workspace.answer(self.run, resource)
        if resource == conversations.RESOURCE and project is None:
            return conversations.answer(self.run)
        if resource in ("overview", "inbox"):
            return self._across(resource, adapters)
        if project is None and len(adapters) != 1:
            return resources.failure(resource, "usage", "project_not_named", f"this command center serves {len(adapters)} projects; "
                                     f"name one: /v0/projects/{{project}}/{resource}", {"action": "choose a project"}, "live")
        adapter = adapters[0] if project is None else self._named(adapters, project)
        if adapter is None:
            return resources.failure(resource, "usage", "project_unknown", f"no registered project is named {project}",
                                     {"action": "open the overview"}, "live")
        return adapter.get(resource, project=project, requirement=requirement, task=task, node=node)

    def plan(self, plan: str) -> tuple[str | None, dict[str, Any] | None]:
        """The plan in the first registered project that has it, as `LiveAdapter.plan`."""
        try:
            looked = (adapter.plan(plan) for adapter in self.adapters())
            return next((found for found in looked if found[1] is not None), (None, None))
        except CommandError:
            return None, None

    def decide(self, run: str, decision: str, reason: str | None = None) -> dict[str, Any]:
        """The decision goes to the one project whose change of this run waits; two projects with the run refuse it (IR-030)."""
        found = self.locate("decision", run=run)
        return found if isinstance(found, dict) else found.decide(run, decision, reason)

    def locate(self, resource: str, project: str | None = None, run: str | None = None) -> Any:
        """The adapter of the project named, or of the one project that knows the run; else the refusal as the envelope of `resource`."""
        try:
            adapters = self.adapters()
        except CommandError as exc:
            return resources.failure(resource, exc.outcome, exc.code, exc.text, exc.next or {"action": "correct the registry"}, "live")
        if run is None:
            return self._named(adapters, project) or resources.failure(
                resource, "usage", "project_unknown", f"no registered project is named {project}", {"action": "open the overview"}, "live")
        found = [adapter for adapter in adapters if run in _runs_of(adapter)]
        if len(found) == 1:
            return found[0]
        code = "run_ambiguous" if found else "run_unknown"
        text = (f"the run {run} is known to {len(found)} registered projects; nothing was signed" if found
                else f"no registered project has a change of the run {run} that waits")
        return resources.failure(resource, "refused", code, text, {"action": "act in a terminal, in the folder of the project"}, "live")

    def _projects(self) -> dict[str, Any]:
        rows = [{"project": {**{key: row[key] for key in ("id", "repository", "confidentiality", "folder")}, "source": registry.SOURCE},
                 "readable": row["readable"], "error": row["error"]} for row in registry.entries(list(self._adapters))]
        answer = {"outcome": "done", "next": None, "error": None}
        return resources.envelope("projects", answer, {"registry": str(registry.registry_file()), "projects": rows})

    def _portfolio(self) -> dict[str, Any]:
        answer = self.run(None, "portfolio")
        if answer["outcome"] not in resources.ANSWERED:
            return resources.envelope("portfolio", answer)
        data = {key: value for key, value in answer["data"].items() if key != "project"}
        made = resources.envelope("portfolio", answer, data)
        made["derived"]["commits"] = [{"project": entry["project"]["id"], "default": entry["commit"]} for entry in data["projects"]]
        return made

    def _across(self, resource: str, adapters: list[Any]) -> dict[str, Any]:
        """`overview` or `inbox` over every project that answers; a project that does not is left out, `projects` names it."""
        answers = [adapter.get(resource) for adapter in adapters]
        good = [answer for answer in answers if answer["outcome"] in resources.ANSWERED]
        data = resources.ACROSS[resource]([answer["data"] for answer in good])
        made = resources.envelope(resource, {"outcome": "done", "next": next((a["next"] for a in good if a["next"]), None),
                                             "error": None}, data)
        made["derived"]["commits"] = [commit for answer in good for commit in answer["derived"].get("commits", [])]
        return made

    @staticmethod
    def _named(adapters: list[Any], project: str) -> Any | None:
        return next((adapter for adapter in adapters if _id_of(adapter) == project), None)


def _id_of(adapter) -> str | None:
    overview = adapter.get("overview")
    entries = overview["data"]["projects"] if overview["outcome"] in resources.ANSWERED else []
    return entries[0]["project"]["id"] if entries else None


def _runs_of(adapter) -> set[str]:
    """The runs a project could decide on: those of its waiting items and of its latest runs."""
    name = _id_of(adapter)
    if name is None:
        return set()
    inbox, project = adapter.get("inbox"), adapter.get("project", project=name)
    found = {item["run"] for item in inbox["data"]["items"] if item["run"]} if inbox["outcome"] in resources.ANSWERED else set()
    if project["outcome"] in resources.ANSWERED:
        found |= {row["run"] for row in project["data"]["runs"]}
    return found
