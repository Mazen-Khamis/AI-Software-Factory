"""The test adapter: replays prepared scenarios (IR-004).

Specification: docs/03-architecture/spec/adapter-contract.md, section 7.

It makes no model call, opens no network connection and reads or writes no
repository. It is not a coding agent (CR-023): what a run "produces" is a
prepared package. It stands in for the agent and for the platform the agent
runs on, so it also behaves like the platform: the time limit of the work order
ends a running run, and a requested termination ends it, on a clock the tests
control.

Every run needs a scenario, set with `set_scenario` before the start, or the
default scenario of the adapter (`default_scenario`), for callers that do not
know the run identifier before the start:

    success            runs, ends completed, returns a prepared package
    start_refused      start returns StartRefused; no run exists
    agent_error        ends failed, agent_error
    turn_limit         ends failed, turn_limit
    slow               stays Running until terminated or until its time limit
    ignores_terminate  stays Running, also after terminate and past its time
                       limit; its status becomes Unresolved once the termination
                       timeout has passed
    lost               after start, status is Unresolved until `restore_connection`
    no_report          ends failed, agent_error, without report and package
    protected_change   ends completed with a package that changes an acceptance test
    outside_paths      ends completed with a package that changes a path outside
                       allowed_paths
    wrong_manifest     ends completed with a package whose manifest names another run

The adapter does not judge the packages of `protected_change` and
`outside_paths`; that is the core's check (ADR-0002, point 3).

The prepared package of a run that changes the first allowed path of its work
order adds one file whose name and content carry the run identifier, so that
two runs never make the same change: their commits have different trees, and a
second run on a base that holds the file of the first still has something to
add. With `distinct_changes=False` every run adds the same file with the same
content, as two agents that reach the identical result would.

A run that ends by itself does so `run_minutes` after its start (default 1).
The test adapter never reports `Pending`: its runs start at once.

The methods under "test hooks" are not part of the contract. They exist so
that tests can cause what a real platform causes by accident.
"""

from __future__ import annotations

import hashlib
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from factory.adapters.base import (
    COMPLETED, CONTRACT_VERSION, FAILED, INTERRUPTED, NOT_REPORTED, AgentAdapter, Clock, CollectRefused,
    Collected, Description, Ended, NotFound, Package, Running, StartRefused, Started, Status,
    TerminationRequested, Unresolved, collected,
)

NAME = "test"
VERSION = "1"

# scenario -> how a run of it ends by itself, or None if it never does
_ENDS = {
    "success": (COMPLETED, "none"),
    "agent_error": (FAILED, "agent_error"),
    "turn_limit": (FAILED, "turn_limit"),
    "slow": None,
    "ignores_terminate": None,
    "lost": (COMPLETED, "none"),
    "no_report": (FAILED, "agent_error"),
    "protected_change": (COMPLETED, "none"),
    "outside_paths": (COMPLETED, "none"),
    "wrong_manifest": (COMPLETED, "none"),
}
SCENARIOS = ("success", "start_refused", "agent_error", "turn_limit", "slow", "ignores_terminate",
             "lost", "no_report", "protected_change", "outside_paths", "wrong_manifest")

PROTECTED_PATH = "tests/acceptance/test_changed_by_the_agent.py"
OUTSIDE_PATH = "outside-allowed-paths/changed_by_the_agent.txt"
OTHER_RUN = "RUN-20000101T000000Z-000000"


class AnswerLost(ConnectionError):
    """Test hook: the answer of `start` was dropped after the run was registered."""


class ScenarioMissing(LookupError):
    """`start` was called for a run identifier that has no scenario."""


@dataclass
class _Run:
    scenario: str
    work_order: dict[str, Any]
    started: datetime
    terminate_requested: datetime | None = None
    unreachable: bool = False
    executions: int = 1          # how often the "agent" ran for this identifier
    reruns_refused: int = 0


class ScriptedAdapter(AgentAdapter):
    """The adapter `test`."""

    def __init__(self, clock: Clock | None = None, *, setup_margin_minutes: float = 10,
                 termination_timeout_minutes: float = 5, run_minutes: float = 1,
                 working_directory: Any = None, default_scenario: str | None = None,
                 distinct_changes: bool = True) -> None:
        self.clock = clock or Clock()
        self.distinct_changes = distinct_changes
        self.setup_margin = timedelta(minutes=setup_margin_minutes)
        self.termination_timeout = timedelta(minutes=termination_timeout_minutes)
        self.run_time = timedelta(minutes=run_minutes)
        # Accepted like every adapter accepts it, and never used: this adapter touches no files.
        self.working_directory = working_directory
        self._lock = threading.Lock()
        self._scenarios: dict[str, tuple[str, Package | None]] = {}
        self._runs: dict[str, _Run] = {}
        self._platform_reachable = True
        self._drop_next_start_answer = False
        self._default_scenario: str | None = None
        if default_scenario is not None:
            self.set_default_scenario(default_scenario)

    # ------------------------------------------------------------ scenarios

    def set_default_scenario(self, scenario: str | None) -> None:
        """The scenario of every later run that has none of its own; None means there is no default."""
        if scenario is not None and scenario not in SCENARIOS:
            raise ValueError(f"unknown scenario {scenario!r}; known: {', '.join(SCENARIOS)}")
        with self._lock:
            self._default_scenario = scenario

    def set_scenario(self, run_id: str, scenario: str, package: Package | None = None) -> None:
        """Say how the run with this identifier behaves. `package` replaces the prepared package."""
        if scenario not in SCENARIOS:
            raise ValueError(f"unknown scenario {scenario!r}; known: {', '.join(SCENARIOS)}")
        with self._lock:
            if run_id in self._runs:
                raise ValueError(f"run {run_id} has already started; its scenario cannot change")
            self._scenarios[run_id] = (scenario, package)

    # ------------------------------------------------------------- contract

    def describe(self) -> Description:
        return Description(name=NAME, version=VERSION, contract_version=CONTRACT_VERSION, agent="none")

    def start(self, work_order: dict[str, Any]) -> Started | StartRefused | Unresolved:
        run_id = work_order["run"]
        with self._lock:                                   # one lock: two starts at once give one run
            status = self._status(run_id)
            if isinstance(status, Unresolved):
                return status                              # nothing is started while the status is unknown
            if not isinstance(status, NotFound):
                return Started(run_id)                     # the run exists; start nothing
            if run_id not in self._scenarios:
                if self._default_scenario is None:
                    raise ScenarioMissing(f"no scenario was set for run {run_id}")
                self._scenarios[run_id] = (self._default_scenario, None)
            scenario, _ = self._scenarios[run_id]
            if scenario == "start_refused":
                return StartRefused("start_failed")
            self._runs[run_id] = _Run(scenario, work_order, self.clock.now(), unreachable=scenario == "lost")
            if self._drop_next_start_answer:
                self._drop_next_start_answer = False
                raise AnswerLost(f"the answer to the start of {run_id} was lost")
            return Started(run_id)

    def status(self, run_id: str) -> Status:
        with self._lock:
            return self._status(run_id)

    def terminate(self, run_id: str) -> TerminationRequested:
        with self._lock:
            run = self._runs.get(run_id)
            if run is not None and run.terminate_requested is None and self._end_of(run) is None:
                run.terminate_requested = self.clock.now()
            return TerminationRequested(run_id)

    def collect(self, run_id: str) -> Collected:
        with self._lock:
            status = self._status(run_id)
            if not isinstance(status, Ended):
                raise CollectRefused(run_id, status)
            run = self._runs[run_id]
            _, ended = self._end_of(run)
            reported = run.scenario != "no_report"
            package = self._package(run) if status.execution == COMPLETED else None
            return collected(status.execution, status.reason, run.started, ended,
                             self._provenance(run, reported), package, run.work_order)

    # ------------------------------------------------------------ internals

    def _status(self, run_id: str) -> Status:
        run = self._runs.get(run_id)
        if not self._platform_reachable or (run is not None and run.unreachable):
            return Unresolved("the platform does not answer")
        if run is None:
            return NotFound()
        end = self._end_of(run)
        if end is not None:
            return end[0]
        if (run.scenario == "ignores_terminate" and run.terminate_requested is not None
                and self.clock.now() >= run.terminate_requested + self.termination_timeout):
            return Unresolved("termination was requested and not confirmed within the termination timeout")
        return Running(run.started)

    def _end_of(self, run: _Run) -> tuple[Ended, datetime] | None:
        """The confirmed end of a run and its time, or None while it has not ended."""
        if run.scenario == "ignores_terminate":
            return None                                    # a run the platform cannot stop
        ends: list[tuple[datetime, Ended]] = []
        by_itself = _ENDS[run.scenario]
        if by_itself is not None:
            ends.append((run.started + self.run_time, Ended(*by_itself)))
        limit = timedelta(minutes=run.work_order["limits"]["time_minutes"]) + self.setup_margin
        ends.append((run.started + limit, Ended(INTERRUPTED, "time_limit")))      # the platform's limit
        if run.terminate_requested is not None:
            ends.append((run.terminate_requested, Ended(INTERRUPTED, "cancelled")))
        when, ended = min(ends, key=lambda e: e[0])
        return (ended, when) if when <= self.clock.now() else None

    def _provenance(self, run: _Run, reported: bool) -> dict[str, Any]:
        """Only what was "reported"; everything else is `not reported`. No model is ever reported."""
        description = self.describe()
        return {
            "adapter": {"name": description.name, "version": description.version},
            "agent": {"name": description.agent, "version": VERSION if reported else NOT_REPORTED},
            "provider": "none",
            "credential": run.work_order.get("credential", NOT_REPORTED),
            "credential_expires_at": NOT_REPORTED,
            "model_requested": run.work_order["model_requested"],
            "model_reported": NOT_REPORTED,
            "parameters": {"max_turns": run.work_order["limits"]["turns"], "scenario": run.scenario},
            # No model is called, so nothing is used and nothing is billed; the values are prepared, not reported by an agent.
            "usage": ({"billing": "none", "source": "prepared by the test adapter", "models": NOT_REPORTED,
                       "tokens": {"input": 0, "output": 0}, "estimated_cost_usd": 0, "billed_cost_usd": None, "turns": 0}
                      if reported else NOT_REPORTED),
            "report": "ok" if reported else "missing",
            "terminal_reason": NOT_REPORTED,
            "session": f"scripted-{run.work_order['run']}" if reported else NOT_REPORTED,
            "platform_run": NOT_REPORTED,
        }

    def _package(self, run: _Run) -> Package | None:
        _, prepared = self._scenarios[run.work_order["run"]]
        if prepared is not None:
            return prepared
        work_order = run.work_order
        if run.scenario == "protected_change":
            path = PROTECTED_PATH
        elif run.scenario == "outside_paths":
            path = OUTSIDE_PATH
        else:
            first = work_order["allowed_paths"][0]
            name = f"changed_by_{work_order['run']}.txt" if self.distinct_changes else "changed_by_the_test_adapter.txt"
            path = first + name if first.endswith("/") else first
        named_run = OTHER_RUN if run.scenario == "wrong_manifest" else work_order["run"]
        content = f"prepared change of scenario {run.scenario}\n"
        if self.distinct_changes:
            content += f"run {work_order['run']}\n"
        return make_package(named_run, work_order.get("continues", {}).get("commit") or work_order["base_commit"], path, content)

    # ----------------------------------------------------------- test hooks

    def drop_next_start_answer(self) -> None:
        """Test hook (CT-04): the next `start` registers its run and then raises AnswerLost."""
        with self._lock:
            self._drop_next_start_answer = True

    def set_platform_reachable(self, reachable: bool) -> None:
        """Test hook: while unreachable, every `status` is Unresolved and `start` starts nothing."""
        with self._lock:
            self._platform_reachable = reachable

    def restore_connection(self, run_id: str) -> None:
        """Test hook: end the loss of connection of a run of the scenario `lost`."""
        with self._lock:
            self._runs[run_id].unreachable = False

    def rerun(self, run_id: str) -> None:
        """Test hook (CT-17): someone re-runs the ended platform run.

        As on the platform, the re-run is a later attempt of the same run: it is
        refused in its first step, runs no agent and changes nothing the adapter reads.
        """
        with self._lock:
            run = self._runs[run_id]
            if self._end_of(run) is None:
                raise ValueError(f"run {run_id} has not ended; only an ended run can be re-run")
            run.reruns_refused += 1

    def executions(self, run_id: str) -> int:
        """Test hook: how often the agent ran for this identifier (0 if no run exists)."""
        with self._lock:
            run = self._runs.get(run_id)
            return run.executions if run is not None else 0

    def reruns_refused(self, run_id: str) -> int:
        """Test hook: how many re-runs of this run were refused."""
        with self._lock:
            return self._runs[run_id].reruns_refused


def make_package(run_id: str, base_commit: str, path: str, content: str) -> Package:
    """A package whose patch adds one text file, with a manifest that matches the patch."""
    data = content.encode("utf-8")
    blob = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
    lines = content.splitlines()
    patch = (
        f"diff --git a/{path} b/{path}\n"
        "new file mode 100644\n"
        f"index 0000000..{blob[:7]}\n"
        "--- /dev/null\n"
        f"+++ b/{path}\n"
        f"@@ -0,0 +1,{len(lines)} @@\n" + "".join(f"+{line}\n" for line in lines)
    ).encode("utf-8")
    manifest = {"run_id": run_id, "base_commit": base_commit,
                "sha256": hashlib.sha256(patch).hexdigest(), "size": len(patch), "files": [path]}
    return Package(patch, manifest)
