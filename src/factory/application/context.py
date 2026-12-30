"""One call of an operation: the project, the configuration, what is read once, and where its messages go; and its result."""

from __future__ import annotations

import calendar
import re
import subprocess
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import factory.records_branch
from factory import local_cache, shell, plan as plan_module, status as status_module, use as use_module
from factory.application import activity, network as network_module, next_steps, overview as overview_view, plan_run, plan_state, status_table, views, workflow as workflow_module
from factory.application.config import OPTION, VARIABLE, Config, project_here, repository_name
from factory.application.errors import Usage, command
from factory.programs import program
from factory.runs import RunController

from factory.application import seams

# The code an answer of `overview` was derived with: a changed checkout of the factory derives again.
_CODE = local_cache.digest(*(Path(module.__file__).read_bytes() for module in (
    views, overview_view, plan_module, plan_run, plan_state, status_table, activity, next_steps, workflow_module, network_module, use_module, status_module, factory.records_branch)))

_FULL = {"RUN": re.compile(r"RUN-\d{8}T\d{6}Z-[0-9a-f]{6}"), "BLK": re.compile(r"BLK-\d{8}T\d{6}Z-[0-9a-f]{6}"),
         "PRP": re.compile(r"PRP-\d{8}T\d{6}Z-[0-9a-f]{6}"), "PRA": re.compile(r"PRA-\d{8}T\d{6}Z-[0-9a-f]{6}")}
_SHORT = re.compile(r"[0-9a-f]{6}")
_NAMES = {"RUN": "run", "BLK": "blocker", "PRP": "proposal", "PRA": "prepared action"}
# The operations that only read records, by the words of their command: they keep passed checks in the local cache (FR-148).
READING = ("inbox", "status", "chain", "overview", "workflow", "network", "network-node", "use", "roles", "serve", "export", "session status", "plan status",
           "look", "lifecycle", "projects add", "projects list", "projects remove", "portfolio", "gm run", "gm proposals", "gm dismiss", "gm ask", "gm show", "gm new",
           "ops ask", "ops show", "ops new", "ops dismiss", "carry-on")
# What the owner most likely does next, among everything that waits: what is nearest to its end comes first.
NEXT_ORDER = ("merge", "approve_change", "blocker", "open_run", "run_plan", "approve_plan", "approve_states",
              "approve_draft", "answer_draft", "renew_draft")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _time(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class Result:
    """What an operation answers: the JSON form of command-line.md, section 5, without its fixed fields.

    `shown` holds what the command line prints of the result beyond `data`; it is not part of the JSON form.
    """
    outcome: str = "done"
    data: dict[str, Any] = field(default_factory=dict)
    next: dict[str, str] | None = None
    error: dict[str, str] | None = None
    shown: dict[str, Any] = field(default_factory=dict)


class Silent:
    """A report that tells nobody anything: the command center reads the result, not the messages on the way."""

    def note(self, text: str = "", colour: str | None = None) -> None:
        pass

    def show(self, text: str = "", colour: str | None = None) -> None:
        pass

    @contextmanager
    def waiting(self, run: str, limit_minutes: int | None, started: float | None = None):
        yield self

    def to(self, phase: str, detail: str = "") -> None:
        pass

    def line(self, text: str, colour: str | None = None) -> None:
        pass

    def stop(self) -> None:
        pass


class Context:
    """One call of an operation: the project, the configuration, the report, and what is made from them once.

    `report` takes the messages a person reads while the operation runs: `note` (what will be signed, a warning),
    `show` (what was done; the colour names its kind: green done, yellow attention, red refused) and `waiting` (the
    line of a run that is followed). The command line gives its output; the command center gives `Silent`.
    """

    def __init__(self, config: Config, report=None, reading: bool = False) -> None:
        self.config, self.report = config, report if report is not None else Silent()
        self.reading = reading                 # a reading operation: it writes no record and uses no key
        self.project = config.project
        self.clock = seams.new_clock()
        self._records = self._found = self._head = self._github = self._name = None
        self._controllers: dict[str, RunController] = {}
        self.task: str | None = None           # the task a start was asked for, until its run is known
        self.run: str | None = None            # the run this call follows
        self.known_runs: set[str] = set()

    def command(self, text: str) -> str:
        """The text of a command of `factory` for this project, as the owner types it (on Windows in cmd; `factory.shell`)."""
        if self.config.project_option:
            return shell.line(f"factory {text} --project", self.config.project_option)
        return shell.line(f"factory {text}")

    def git_command(self, text: str) -> str:
        if self.config.project_option:
            return shell.line("git -C", self.config.project_option, text)
        return shell.line(f"git {text}")

    @property
    def head(self) -> str:
        return views.default_head(self.project)

    @property
    def records(self):
        if self._records is None:
            from factory.application.recording import records_of
            views.default_head(self.project)               # a folder that is no project stops here, with exit 3
            self._records = records_of(self.project, remember_checks=self.reading)
        return self._records

    def read(self) -> list:
        """The records of the local records branch as they are now.

        The branch is read and checked in full whenever its head has moved
        since the last look of this call; the same head holds the same records.
        """
        records = self.records
        head = subprocess.run([program("git"), "-C", str(self.project), "rev-parse", "--verify", "--quiet",
                               f"refs/heads/{records.branch}"], stdin=subprocess.DEVNULL, capture_output=True).stdout.strip()
        if self._found is None or not head or head != self._head:
            self._found, self._head = records.read_records(), head
            if records.head_not_stored:                    # the records are valid; only the reference point is older
                self.report.note(f"Warning: {records.head_not_stored}. The records were checked and the answer is complete; "
                                 "a branch that was set back is found by the head stored before.")
        return self._found

    @property
    def name(self) -> str:
        if self._name is None:
            self._name = repository_name(self.project, self.config.repo)
        return self._name

    @property
    def github(self):
        if self._github is None:
            self._github = seams.github_of(self.name, self.config.gh)
        return self._github

    def controller(self, adapter_name: str, key, *, check_project: bool = False) -> RunController:
        if adapter_name not in self._controllers:
            from factory.application.recording import controller_of
            test = adapter_name == seams.TEST_ADAPTER
            self._controllers[adapter_name] = controller_of(
                self.project, self.records, None if test and not check_project else self.github,
                "" if test else self.name, key, adapter_name, clock=self.clock, gh=self.config.gh,
                check_project=check_project, base=self.head if check_project else None, scan=seams.package_scanner())
        return self._controllers[adapter_name]

    def view(self, run: str) -> views.RunView:
        return next(view for view in views.run_views(self.read()) if view.run == run)

    def phase(self, view: views.RunView) -> str:
        return views.phase_of(view, views.merge_commit(self.project, view) is not None)

    def next_from_inbox(self) -> dict[str, str] | None:
        """What waits for the owner and is nearest to its end, as the next step; None if nothing waits."""
        return _first_step(overview_view.inbox(self.project, self.read(), self.command))


def names_a_project(config: Config) -> bool:
    """Whether --project, FACTORY_PROJECT or the working directory names the project, as against the configuration file."""
    return config.project_source in (OPTION, VARIABLE) or project_here() is not None


def _first_step(items: list[dict[str, Any]]) -> dict[str, str] | None:
    for kind in NEXT_ORDER:
        for item in items:
            if item["kind"] == kind and item["command"]:
                return command(item["command"])
    return None


def resolve(text: str, kind: str, candidates) -> str:
    """The full identifier for what the owner typed: a full identifier, or its last six characters.

    Stops with exit 2 if it matches no record, or more than one; then it lists them.
    """
    name = _NAMES[kind]
    candidates = sorted(set(candidates))
    if _FULL[kind].fullmatch(text):
        matches = [c for c in candidates if c == text]
    elif _SHORT.fullmatch(text):
        matches = [c for c in candidates if c.endswith(f"-{text}")]
    else:
        raise Usage("identifier_malformed", f"{text!r} is not the identifier of a {name} ({kind}-…), "
                                            "and not the last six characters of one")
    if not matches:
        raise Usage("identifier_unknown", f"no {name} {text} on the records branch")
    if len(matches) > 1:
        raise Usage("identifier_ambiguous", f"{text} matches {len(matches)} {name}s: {', '.join(matches)}; give the whole identifier")
    return matches[0]


def _task(text: str) -> str:
    if not re.fullmatch(r"TASK-\d{4}", text):
        raise Usage("identifier_malformed", f"{text!r} is not the identifier of a task (TASK-0001)")
    return text


def _plan_id(text: str) -> str:
    if not re.fullmatch(r"PLN-\d{8}T\d{6}Z-[0-9a-f]{6}", text):
        raise Usage("identifier_malformed", f"{text!r} is not the identifier of a plan (PLN-20261213T100000Z-1a2b3c)")
    return text


def _epoch(context: Context) -> int:
    return calendar.timegm(context.clock.now().timetuple())
