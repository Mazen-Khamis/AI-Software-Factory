"""The life of a run: work order, start, observation, run record and blockers.

Specifications: docs/03-architecture/spec/record-formats.md, section 6 (the
table "the life of a run in records"), and
docs/03-architecture/spec/adapter-contract.md, sections 3 to 6.

The controller reaches the coding agent only through an adapter from the
registry `factory.adapters`. Every record is written with
`RecordsBranch.write_record` and the recording key of the factory, never with a
human key: the controller cannot approve and cannot decide.

Nothing here stores the status of a run (DR-043). Whether a run is open, and
whether a blocker is open, is derived from the records and from what the
adapter reports, every time it is asked:

- a run is **open** from its work order until its run record; a human decision
  on a blocker `status_unknown` of the run also closes it (FR-066: the end is
  confirmed "by the adapter or by a human with a reason");
- a blocker is **open** until a decision names it.

The final outcome of a run that ended `completed` is fixed only after its change
package was collected and checked (adapter contract, section 5): if the package
is accepted, the core writes the task branch and then the run record
`completed`; otherwise the run record says `failed`, `package_rejected`, and a
blocker is written.
"""

from __future__ import annotations

import subprocess
import tempfile
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable

import yaml

from factory.adapters import (
    COMPLETED, NOT_REPORTED, AgentAdapter, Clock, Collected, Ended, NotFound, Pending, Running, StartRefused,
    Started, Unresolved,
)
from factory import plan as plan_module
from factory.package_check import Rejected as PackageRejected
from factory.package_check import check_package_tree, scan_with_gitleaks
from factory.programs import program
from factory.project_setup import default_branch_problems, write_rule_missing
from factory.records import form_problem, new_record_id
from factory.records_branch import Record, RecordsBranch
from factory.status import Permitted, Waiting, check_project, read_task, start_permission
from factory.task_branch import BaseMoved, BranchExists, branch_name, task_branch_heads, write_task_branch
from factory.verification import awaiting_verification

SETUP_MARGIN_MINUTES = 10

_REASON_TEXT = {
    "start_failed": "The platform refused to start the run.",
    "time_limit": "The run ended at its time limit of {time_minutes} minutes.",
    "turn_limit": "The run ended at its turn limit of {turns} turns.",
    "agent_error": "The agent ended with an error.",
    "cancelled": "The run was cancelled.",
    "status_unknown": "The status of the run could not be established: {detail}",
    "package_rejected": "The change package was rejected: {detail}",
    "base_moved": "The default branch has moved since the work order: {detail}",
}

# The blocker of a start that the limit `runs` of the task refused (SR-008). It names the limit and the count.
RUN_LIMIT_TEXT = ("The task {task} has reached its limit of {limit} runs: {count} work orders start from the approval "
                  "{approval} of its states. A new start needs a new approval of the states of the task.")
# The blocker of a start that the budget of the plan refused (FR-182, proposed): the plan pauses on it.
BUDGET_TEXT = ("{problem}. The plan is paused: nothing of it starts or merges until this blocker is decided. "
               "Raise the budget in plans/{plan}.yaml and approve the plan again, or abandon.")


@dataclass(frozen=True)
class Refused:
    """A start was refused. `reasons` say why.

    If the platform refused the start, the work order, the run record and the
    blocker exist, and their identifiers are given.
    """
    reasons: tuple[str, ...]
    run_id: str | None = None
    work_order_id: str | None = None
    blocker_id: str | None = None


@dataclass(frozen=True)
class StartedRun:
    """The work order is written and the start was requested.

    `unresolved` is None when the adapter confirmed the start. Otherwise it is
    the identifier of the blocker `status_unknown`: whether a run exists is not
    known, and `advance` finds out.
    """
    run_id: str
    work_order_id: str
    unresolved: str | None = None


@dataclass(frozen=True)
class Step:
    """What one call of `advance` did, the records it wrote, and the task branch if it wrote one."""
    run_id: str
    action: str
    written: tuple[str, ...] = ()
    branch: str | None = None


class UnexpectedStatus(RuntimeError):
    """The adapter returned something that is not a status of the contract."""


class UnknownRun(LookupError):
    """No work order names this run."""


def _time(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


class RunController:
    """Starts runs and follows them to their records."""

    def __init__(self, project_repo: Path | str, records_branch: RecordsBranch, adapter: AgentAdapter,
                 recording_key: Path | str, clock: Clock | None = None, *,
                 setup_margin_minutes: float = SETUP_MARGIN_MINUTES, remote: str = "origin",
                 default_branch: str = "main",
                 scan: Callable[[bytes], str | None] = scan_with_gitleaks,
                 project_check: Callable[[], Any] | None = None,
                 credential: Callable[[], str] | None = None,
                 publish_records: Callable[[], None] | None = None) -> None:
        self.repo = Path(project_repo)
        self.records = records_branch
        self.adapter = adapter
        self.recording_key = Path(recording_key)
        self.clock = clock or Clock()
        self.setup_margin = timedelta(minutes=setup_margin_minutes)
        self.remote = remote                # where task branches are pushed
        self.default_branch = default_branch
        self.scan = scan                    # the secret scanner of the package check
        # The check of the project before work starts (github-and-ci.md, section 8.3): a callable that
        # returns a report with `problems`, for example project_setup.check_project with its arguments
        # bound. The commands of the factory pass it; without it, the rules of the project are not asked.
        self.project_check = project_check
        # The identifier of the access the agent of the project uses (model provider, section 2): a callable
        # that reads the repository variable FACTORY_CREDENTIAL_ID through the API, for example
        # GhCli.variable with its argument bound. It is not a secret. The core asks when it writes a work
        # order, and the work order holds the answer. Without it a work order names no access.
        self.credential = credential
        # An agent that runs on the platform reads its work order from the records branch there. A callable
        # that pushes the records branch, for example RecordsBranch.push_records with its arguments bound,
        # is called after the work order is written and before the adapter is asked to start (DR-024).
        self.publish_records = publish_records
        self._lock = threading.Lock()      # starts of one core never overtake each other (CR-024)

    # ------------------------------------------------------------ derived

    def open_runs(self) -> list[Record]:
        """The work orders of the runs that are open, derived from the records."""
        return self._open_runs(self.records.read_records())

    def open_blockers(self) -> list[Record]:
        """The blockers that no decision names yet, derived from the records."""
        return self._open_blockers(self.records.read_records())

    @staticmethod
    def _open_blockers(records: list[Record]) -> list[Record]:
        decided = {r.data["blocker"] for r in records if r.kind == "decision"}
        return [r for r in records if r.kind == "blocker" and r.id not in decided]

    @staticmethod
    def _closed_by_a_human(records: list[Record]) -> set[str]:
        """Runs without a run record whose end a human confirmed by deciding on their blocker `status_unknown`."""
        decided = {r.data["blocker"] for r in records if r.kind == "decision"}
        return {r.data["affects"]["run"] for r in records
                if r.kind == "blocker" and r.data["reason"]["code"] == "status_unknown" and r.id in decided}

    def _open_runs(self, records: list[Record]) -> list[Record]:
        recorded = {r.id for r in records if r.kind == "run"}
        closed = self._closed_by_a_human(records)
        return [r for r in records if r.kind == "workorder"
                and r.data["run"] not in recorded and r.data["run"] not in closed]

    # -------------------------------------------------------------- start

    def start_task(self, task_id: str, base_commit: str) -> Waiting | Refused | StartedRun:
        """Write the work order of a task and start its run (FR-060).

        `base_commit` is the commit of the default branch the run starts from;
        the artifacts of the project are read at this commit.

        Returns `Refused`, and writes nothing, if the local default branch is
        not the one of the remote. Returns `Refused` with a blocker
        `rule_missing` if the check of the project fails (github-and-ci.md,
        section 8.3); the check is asked only if the controller was given one.

        Returns `Refused`, and writes nothing, if the access identifier cannot
        be read, or if the work order would not conform to its format: for the
        adapter of a real agent that is a model name outside the pattern of
        the model provider specification, section 4, or no access identifier.

        Returns `Waiting` if the current states are not approved, and writes
        nothing then (FR-030, FR-028). Returns `Refused` if the task has an open
        run (FR-067), if any task of the project has an open run (CR-024: one
        executing run at a time), or if the task has an open blocker or was
        abandoned and has no newer approval (FR-066). Verification runs are
        added to the rule of one executing run by the work package of
        verification and evidence.

        Returns `Refused` with a blocker `run_limit`, and writes no work
        order, if as many work orders of the task start from the current
        approval of its states as its limit `runs` allows (SR-008). Every
        work order counts, whatever became of its run. A new approval of
        the states starts the count again.

        For a task of a plan (RC-015, proposed), returns `Refused` with a
        blocker `budget_exceeded`, and writes no work order, if the runs of
        the plan have used its budget; the plan pauses on that blocker, and
        no task of it starts while it is open (FR-182).

        The work order is on the records branch before the adapter is asked to
        start (DR-024).
        """
        with self._lock:
            records = self.records.read_records()
            permission = start_permission(records, self.repo, base_commit, task_id)
            if isinstance(permission, Waiting):
                return permission
            out_of_step = default_branch_problems(self.repo, self.remote, self.default_branch)
            if out_of_step:
                return Refused(tuple(out_of_step))
            if self.project_check is not None:
                report = self.project_check()
                if report.problems:
                    blocker = write_rule_missing(self.records, self.recording_key, task_id, "none", report.problems, self.clock)
                    return Refused(tuple(report.problems), blocker_id=blocker)
            reasons = self._reasons_against_a_start(records, task_id, permission, base_commit)
            frame = check_project(self.repo, base_commit)
            name = self.adapter.describe().name
            if frame["agent"] != name:
                reasons.append(f"the frame of the project names the adapter {frame['agent']}, "
                               f"but the factory was started with the adapter {name}")
            if reasons:
                return Refused(tuple(reasons))

            task = read_task(self.repo, base_commit, task_id)
            count = self.runs_from(records, task_id, permission.approval_id)
            if count >= task["limits"]["runs"]:
                text = RUN_LIMIT_TEXT.format(task=task_id, limit=task["limits"]["runs"], count=count,
                                             approval=permission.approval_id)
                return Refused((text,), blocker_id=self._start_blocker(records, task_id, "run_limit", permission.approval_id, text))
            plan_id = plan_module.plan_of_approval(records, permission.approval_id)
            follow_up = None
            if plan_id is not None:
                plan = plan_module.read_plan(self.repo, base_commit, plan_id)
                over = plan_module.over_budget(plan, plan_module.used_budget(records, plan_id))
                if over:
                    text = BUDGET_TEXT.format(problem=over, plan=plan_id)
                    return Refused((text,), blocker_id=self._start_blocker(records, task_id, "budget_exceeded", plan_id, text))
                follow_up = plan_module.follow_up(self.repo, records, task_id, permission.approval_id, plan, self._full_commit(base_commit))
                if isinstance(follow_up, plan_module.NoStart):
                    return Refused((follow_up.reason,))
            now = self.clock.now()
            ids = {r.id for r in records}
            order = {
                "schema": "factory/workorder/1",
                "id": new_record_id("WO", ids, now),
                "created": _time(now),
                "by": "factory",
                "run": new_record_id("RUN", ids | {o.data["run"] for o in records if o.kind == "workorder"}, now),
                "task": task_id,
                "base_commit": self._full_commit(base_commit),
                "starts_from": {"approval": permission.approval_id, "states": dict(permission.states)},
                "instruction": task["instruction"],
                "allowed_paths": list(task["allowed_paths"]),
                "limits": {"time_minutes": task["limits"]["time_minutes"], "turns": task["limits"]["turns"]},
                "adapter": frame["agent"],
                "model_requested": task["model"],
            }
            if follow_up is not None:                        # a correction attempt or a restart (RC-015, proposed)
                order.update(follow_up.fields)
                order["instruction"] = f"{task['instruction']}\n\n{follow_up.text}"
            if self.credential is not None:
                try:
                    order["credential"] = self.credential()
                except Exception as exc:                    # whatever the reading call raises: nothing is dispatched
                    return Refused((f"the access identifier of the project (FACTORY_CREDENTIAL_ID) could not be read: {exc}",))
            unfit = form_problem(order)
            if unfit:
                return Refused((f"the work order of {task_id} would not conform to its format: {unfit}",))
            self._write(order, f"workorders/{order['id']}.yaml")
            return self._request_start(order)

    @staticmethod
    def runs_from(records: list[Record], task_id: str, approval_id: str) -> int:
        """How many work orders of the task start from this approval of its states.

        Every work order counts: one whose run completed, failed, was
        interrupted, was refused by the platform, or is still open. A start
        the core refused before it wrote a work order does not count.
        """
        return sum(1 for r in records if r.kind == "workorder" and r.data["task"] == task_id
                   and r.data["starts_from"]["approval"] == approval_id)

    def _start_blocker(self, records: list[Record], task_id: str, code: str, ref: str, text: str) -> str:
        """Write the blocker of a start the core refused before a work order: by the limit of runs (the event names the
        approval) or by the budget of the plan (the event names the plan). No run exists, so it names none."""
        now = self.clock.now()
        blocker = {
            "schema": "factory/blocker/1",
            "id": new_record_id("BLK", {r.id for r in records}, now),
            "created": _time(now),
            "by": "factory",
            "reason": {"code": code, "text": text},
            "affects": {"task": task_id, "run": "none"},
            "event": {"kind": code, "ref": ref},
        }
        self._write(blocker, f"blockers/{blocker['id']}.yaml")
        return blocker["id"]

    def _reasons_against_a_start(self, records: list[Record], task_id: str, permission: Permitted, base_commit: str) -> list[str]:
        reasons = []
        plan_id = plan_module.plan_of_approval(records, permission.approval_id)
        orders = {r.data["run"]: r.data for r in records if r.kind == "workorder"}
        open_runs = self._open_runs(records)
        for order in open_runs:
            if order.data["task"] == task_id:
                reasons.append(f"the task {task_id} has the open run {order.data['run']}")
        # Only one run executes at a time (CR-024), except for two tasks of one plan whose allowed paths do not
        # overlap: they run in parallel, each on its own branch (FR-184, RC-015, proposed).
        beside = self._beside(records, task_id, plan_id, base_commit)
        for order in open_runs:
            if order.data["task"] != task_id and not beside(order.data):
                reasons.append(f"the run {order.data['run']} of the task {order.data['task']} is open; "
                               "only one run executes at a time")
        # A completed run whose verification is not recorded yet: its verification run is, or will be,
        # executing, and it counts for the limit of one run at a time as well (CR-024).
        for run in awaiting_verification(records):
            order = orders.get(run.id)
            if order is not None and (order["task"] == task_id or beside(order)):
                continue
            task = order["task"] if order is not None else "an unknown task"
            reasons.append(f"the verification of the run {run.id} of {task} is not finished; "
                           "only one run executes at a time")
        if plan_id is not None:
            reasons += self._plan_reasons(records, task_id, plan_id, base_commit, orders)
        # A run that a human declared ended, but that the adapter still sees at work, counts as executing.
        recorded = {r.id for r in records if r.kind == "run"}
        for order in records:
            if order.kind == "workorder" and order.data["run"] in self._closed_by_a_human(records) - recorded:
                if isinstance(self._status(order.data["run"]), (Pending, Running)):
                    reasons.append(f"the run {order.data['run']} is still executing according to the adapter")
        for blocker in self._open_blockers(records):
            if blocker.data["affects"]["task"] == task_id:
                reasons.append(f"the task {task_id} has the open blocker {blocker.id} "
                               f"({blocker.data['reason']['code']}); it needs a decision")
            elif plan_id is not None and blocker.data["event"] == {"kind": "budget_exceeded", "ref": plan_id}:
                reasons.append(f"the plan {plan_id} is paused by the open blocker {blocker.id} (budget_exceeded); it needs a decision")
        position = {r.id: index for index, r in enumerate(records)}
        blockers = {r.id: r for r in records if r.kind == "blocker"}
        for decision in records:
            if decision.kind != "decision" or decision.data["decision"] != "abandon":
                continue
            blocker = blockers.get(decision.data["blocker"])
            if blocker is None or blocker.data["affects"]["task"] != task_id:
                continue
            if position[permission.approval_id] < position[decision.id]:
                reasons.append(f"the task {task_id} was abandoned by the decision {decision.id}; "
                               "it needs an approval of its states that is newer than this decision")
        return reasons

    def _beside(self, records: list[Record], task_id: str, plan_id: str | None, base_commit: str) -> Callable[[dict[str, Any]], bool]:
        """Whether a work order of another task may run beside a start of this task: both of one plan, allowed paths disjoint."""
        if plan_id is None:
            return lambda order: False
        paths = read_task(self.repo, base_commit, task_id)["allowed_paths"]
        return lambda order: (plan_module.plan_of_approval(records, order["starts_from"]["approval"]) == plan_id
                              and not plan_module.paths_overlap(order["allowed_paths"], paths))

    def _plan_reasons(self, records: list[Record], task_id: str, plan_id: str, base_commit: str,
                      orders: dict[str, dict[str, Any]]) -> list[str]:
        """What stops a start of a task of a plan (RC-015, proposed): a pause, or an unmerged change of another task of the
        plan whose allowed paths overlap (FR-184: the second starts when the first is merged or abandoned)."""
        reasons = []
        paused = plan_module.paused_by(records, plan_id)
        if paused is not None:
            reasons.append(f"the plan {plan_id} is paused by {paused.id} ({paused.data['reason']}); nothing of it starts until it is resumed")
        paths = read_task(self.repo, base_commit, task_id)["allowed_paths"]
        heads = {r.id: r.data["implementation_commit"] for r in records if r.kind == "run" and r.data["implementation_commit"] != "none"}
        passed = {r.data["agent_run"] for r in records if r.kind == "evidence" and r.data["result"] == "passed"
                  and r.data["implementation_commit"] == heads.get(r.data["agent_run"])}
        task_of_blocker = {b.id: b.data["affects"]["task"] for b in records if b.kind == "blocker"}
        abandoned = {task_of_blocker[d.data["blocker"]] for d in records
                     if d.kind == "decision" and d.data["decision"] == "abandon" and d.data["blocker"] in task_of_blocker}
        for run_id in passed:
            order = orders.get(run_id)
            if order is None or order["task"] == task_id or order["task"] in abandoned:
                continue
            if plan_module.plan_of_approval(records, order["starts_from"]["approval"]) != plan_id:
                continue
            if plan_module.paths_overlap(order["allowed_paths"], paths) and not plan_module.is_ancestor(self.repo, heads[run_id], base_commit):
                reasons.append(f"the change of the run {run_id} of {order['task']} waits for its merge, and its allowed paths overlap "
                               f"with those of {task_id}; the second starts when the first is merged or abandoned (FR-184)")
        return reasons

    def _request_start(self, order: dict[str, Any]) -> StartedRun | Refused:
        """Ask the adapter to start the run of a written work order, and record what cannot wait."""
        run_id = order["run"]
        if self.publish_records is not None:
            try:
                self.publish_records()
            except Exception as exc:                        # nothing was dispatched; `advance` tries again
                return Refused((f"the work order {order['id']} is written, but the records branch could not be published: "
                                f"{exc}; nothing was started",), run_id, order["id"])
        try:
            answer = self.adapter.start(order)
        except ConnectionError as exc:
            answer = Unresolved(f"the answer to the start request was lost: {exc}")
        if isinstance(answer, Started):
            return StartedRun(run_id, order["id"])
        records = self.records.read_records()
        if isinstance(answer, StartRefused):
            run = self._run_record(order, "failed", answer.reason, "not started", self.clock.now(),
                                   self._provenance_without_a_run(order))
            self._write(run, f"runs/{run_id}.yaml")
            blocker = self._blocker(records, order, answer.reason, "start_refused")
            return Refused((f"the platform refused to start the run {run_id}",), run_id, order["id"], blocker)
        blocker = self._unknown_status(records, order, answer.reason)
        return StartedRun(run_id, order["id"], unresolved=blocker)

    # ------------------------------------------------------------ advance

    def advance(self, run_id: str, patient: Callable[[], bool] = lambda: False) -> Step:
        """Look at one run once and do what its status asks for. Returns what was done.

        Called again and again by whoever drives the factory. For a run that
        ended `completed`, the package is collected and checked; an accepted
        package is committed to the task branch `factory/<TASK>/<RUN>`, and the
        run record follows. A rejected package, and a default branch that moved
        since the work order, end the run `failed`, `package_rejected`, with a
        blocker; nothing is pushed then.

        A status nobody can tell is written as a blocker `status_unknown`. While `patient` says yes, it is only reported:
        a short outage needs no decision of the human (issue #139).
        """
        records = self.records.read_records()
        orders = [r for r in records if r.kind == "workorder" and r.data["run"] == run_id]
        if not orders:
            raise UnknownRun(f"no work order names the run {run_id}")
        order = orders[0].data
        if any(r.kind == "run" and r.id == run_id for r in records):
            return Step(run_id, "nothing: the run has its run record")

        status = self._status(run_id)
        if isinstance(status, NotFound):
            # The start is idempotent: asking again costs nothing if the first answer was lost (IR-008).
            result = self._request_start(order)
            if isinstance(result, Refused) and result.blocker_id is None:
                return Step(run_id, f"not started: {result.reasons[0]}")
            if isinstance(result, Refused):
                return Step(run_id, "start refused by the platform", (run_id, result.blocker_id))
            if result.unresolved:
                return Step(run_id, "start requested again; the status is unknown", (result.unresolved,))
            return Step(run_id, "start requested again")
        if isinstance(status, Pending):
            return Step(run_id, "nothing: the run is pending")
        if isinstance(status, Running):
            if self.clock.now() - status.started >= self._limit(order):
                self.adapter.terminate(run_id)
                return Step(run_id, "termination requested: the time limit is exceeded")
            return Step(run_id, "nothing: the run is running")
        if isinstance(status, Unresolved):
            if any(b.data["affects"]["run"] == run_id and b.data["reason"]["code"] == "status_unknown"
                   for b in self._open_blockers(records)):
                return Step(run_id, "nothing: the status is unknown and a blocker says so")
            if patient():
                return Step(run_id, f"no answer yet: {status.reason}")
            blocker = self._unknown_status(records, order, status.reason)
            return Step(run_id, "blocker written: the status is unknown", (blocker,))

        if not isinstance(status, Ended):
            raise UnexpectedStatus(f"the adapter returned {status!r} as the status of the run {run_id}")
        collected = self.adapter.collect(run_id)
        if collected.execution == COMPLETED:
            return self._finish_completed(records, order, collected)
        reason = collected.reason
        if reason == "cancelled" and collected.ended - collected.started >= self._limit(order):
            reason = "time_limit"          # the core ended it for its time limit (adapter contract, 4.3)
        # A job that refused to run the agent never started the run (adapter contract, section 5).
        started = "not started" if reason == "start_failed" else _time(collected.started)
        run = self._run_record(order, collected.execution, reason, started,
                               collected.ended, self._provenance(order, collected.provenance))
        self._write(run, f"runs/{run_id}.yaml")
        blocker = self._blocker(records, order, reason, "run_ended")
        return Step(run_id, f"run record and blocker written: {collected.execution}, {reason}", (run_id, blocker))

    # ------------------------------------------------------------ helpers

    def _status(self, run_id: str):
        try:
            return self.adapter.status(run_id)
        except ConnectionError as exc:
            return Unresolved(f"the adapter could not ask for the status: {exc}")

    def _limit(self, order: dict[str, Any]) -> timedelta:
        return timedelta(minutes=order["limits"]["time_minutes"]) + self.setup_margin

    def _full_commit(self, commit: str) -> str:
        result = subprocess.run([program("git"), "-C", str(self.repo), "rev-parse", "--verify", f"{commit}^{{commit}}"],
                                stdin=subprocess.DEVNULL, capture_output=True, text=True)
        if result.returncode != 0:
            raise ValueError(f"{commit} is not a commit of the project repository")
        return result.stdout.strip()

    def _provenance_without_a_run(self, order: dict[str, Any]) -> dict[str, Any]:
        """What the core knows when no run exists: the work order and the adapter. Nothing is guessed (DR-021)."""
        description = self.adapter.describe()
        return {
            "adapter": {"name": description.name, "version": description.version},
            "agent": {"name": description.agent, "version": NOT_REPORTED},
            "provider": NOT_REPORTED,
            "credential": order.get("credential", NOT_REPORTED),
            "credential_expires_at": NOT_REPORTED,
            "model_requested": order["model_requested"],
            "model_reported": NOT_REPORTED,
            "parameters": {"max_turns": order["limits"]["turns"]},
            "usage": NOT_REPORTED,
            "report": "missing",
            "terminal_reason": NOT_REPORTED,
            "session": NOT_REPORTED,
            "platform_run": NOT_REPORTED,
        }

    @staticmethod
    def _provenance(order: dict[str, Any], reported: dict[str, Any]) -> dict[str, Any]:
        """The provenance of a run record: what the adapter collected, with the access identifier of the
        work order. The identifier comes from the core, never from the job (model provider, section 2)."""
        return {**reported, "credential": order.get("credential", NOT_REPORTED)}

    def _finish_completed(self, records: list[Record], order: dict[str, Any], collected: Collected) -> Step:
        """Fix the final outcome of a run whose platform run ended `completed` (adapter contract, section 5)."""
        run_id = order["run"]

        def rejected(detail: str, code: str = "package_rejected", event: str = "run_ended") -> Step:
            run = self._run_record(order, "failed", "package_rejected", _time(collected.started),
                                   collected.ended, self._provenance(order, collected.provenance), detail=detail)
            self._write(run, f"runs/{run_id}.yaml")
            blocker = self._blocker(records, order, code, event, detail)
            return Step(run_id, f"run record and blocker written: failed, package_rejected ({detail})",
                        (run_id, blocker))

        if collected.package is None:
            return rejected(collected.package_refused or "the run produced no package")
        task = read_task(self.repo, order["base_commit"], order["task"])
        checked = check_package_tree(self.repo, order, task, collected.package, scan=self.scan)
        if isinstance(checked, PackageRejected):
            return rejected(checked.reason)
        branch = branch_name(order)
        try:
            commit = write_task_branch(self.repo, self.remote, order, checked, self.recording_key,
                                       default_branch=self.default_branch)
        except BaseMoved as exc:
            return rejected(str(exc), code="base_moved", event="base_moved")
        except BranchExists:
            # A branch left by an earlier call that pushed and then failed to record is used, if it is
            # the same here and on the remote and holds exactly the checked tree on top of the base.
            # Any other existing branch is never overwritten: the run ends with a blocker.
            local, remote = task_branch_heads(self.repo, self.remote, order)
            commit = self._own_task_branch(branch, order["base_commit"], checked.tree) if local else None
            if commit is None or remote != commit:
                where = ("only on the remote" if not local else
                         "with another content than the checked package" if commit is None else
                         "locally, but not on the remote" if not remote else
                         "on the remote with another head than locally")
                return rejected(f"the task branch {branch} exists already, {where}; it is not overwritten")
        manifest = collected.package.manifest
        run = self._run_record(order, COMPLETED, "none", _time(collected.started), collected.ended,
                               self._provenance(order, collected.provenance),
                               package={"sha256": manifest["sha256"], "files": list(checked.files)},
                               implementation_commit=commit)
        self._write(run, f"runs/{run_id}.yaml")
        return Step(run_id, f"task branch {branch} and run record written: completed", (run_id,), branch)

    def _own_task_branch(self, branch: str, base: str, tree: str) -> str | None:
        """The commit of the local task branch if it is exactly the checked tree on top of the base, else None."""
        result = subprocess.run([program("git"), "-C", str(self.repo), "log", "-1", "--format=%H %T %P", f"refs/heads/{branch}"],
                                stdin=subprocess.DEVNULL, capture_output=True, text=True)
        found = result.stdout.split()
        if result.returncode != 0 or found[1:] != [tree, base]:
            return None
        return found[0]

    def _run_record(self, order: dict[str, Any], outcome: str, reason: str, started: str,
                    ended: datetime, provenance: dict[str, Any], *, detail: str = "",
                    package: Any = "none", implementation_commit: str = "none") -> dict[str, Any]:
        return {
            "schema": "factory/run/1",
            "id": order["run"],
            "created": _time(self.clock.now()),
            "by": "factory",
            "work_order": order["id"],
            "started": started,
            "ended": _time(ended),
            **{name: order[name] for name in ("attempt", "after") if name in order},
            "outcome": outcome,
            "reason": {"code": reason, "text": ("" if reason == "none" else
                                                _REASON_TEXT[reason].format(detail=detail, **order["limits"]))},
            "provenance": provenance,
            "package": package,
            "implementation_commit": implementation_commit,
        }

    def _blocker(self, records: list[Record], order: dict[str, Any], code: str, event: str, detail: str = "") -> str:
        now = self.clock.now()
        blocker = {
            "schema": "factory/blocker/1",
            "id": new_record_id("BLK", {r.id for r in records}, now),
            "created": _time(now),
            "by": "factory",
            "reason": {"code": code, "text": _REASON_TEXT[code].format(detail=detail, **order["limits"])},
            "affects": {"task": order["task"], "run": order["run"]},
            "event": {"kind": event, "ref": order["run"]},
        }
        self._write(blocker, f"blockers/{blocker['id']}.yaml")
        return blocker["id"]

    def _unknown_status(self, records: list[Record], order: dict[str, Any], detail: str) -> str:
        return self._blocker(records, order, "status_unknown", "status_unknown", detail)

    def _write(self, record: dict[str, Any], path: str) -> None:
        with tempfile.TemporaryDirectory(prefix="factory-run-") as tmp:
            file = Path(tmp) / "record.yaml"
            file.write_bytes(yaml.safe_dump(record, sort_keys=False, allow_unicode=True).encode("utf-8"))
            self.records.write_record(file, path, self.recording_key)
