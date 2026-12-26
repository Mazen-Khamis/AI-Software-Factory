"""The state of a plan, from its records and the default branch alone (issue #148; FR-164, FR-181): one answer for the
terminal, the inbox, the command center and the public view.

`plan_run.look` says what one look at the plan asks for; this module says it as a state: a stable code, a text for the
human and the command that comes next. The codes a `plan run` can end with as well are its codes. Nothing here knows
whether a process works on the plan right now: `in_progress` means that the records show an open run or an open
verification of it.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from factory import plan as plan_module
from factory.application import plan_run as looks, views
from factory.application.plan_run import APPROVAL, BUDGET, FINISHED, PAUSED, WAITS
from factory.status import ArtifactError, ProjectRefused

NOT_APPROVED, NOT_STARTED, GOES_ON = "not_approved", "not_started", "ready_to_continue"
IN_PROGRESS, TO_MERGE = "in_progress", "ready_to_merge"
OWNER = (NOT_APPROVED, NOT_STARTED, PAUSED, BUDGET, looks.BLOCKED, APPROVAL, TO_MERGE, WAITS)      # what only the owner moves
OPEN_TEXT = {views.AGENT: "is open: it has no run record yet", views.VERIFICATION: "is completed and its verification is not recorded yet"}


@dataclass(frozen=True)
class PlanState:
    """Where a plan is. `command` is the next step without the word `factory`, None where nothing is to be done."""
    code: str
    text: str
    command: str | None
    can_run: bool                     # whether `plan run` has something to do now
    needs_approval: str | None        # why the owner approves the plan, whatever else holds it
    can_approve: bool                 # whether an approval would cover something new: also a changed plan file, as a raised budget
    unapproved: tuple[str, ...]       # its tasks whose current states no approval covers
    starts: tuple[str, ...]           # its tasks that may start now
    restarts: tuple[str, ...]         # runs whose change is overtaken: their tasks start again

    def as_data(self, command: Callable[[str], str]) -> dict[str, Any]:
        return {"code": self.code, "text": views.brief(self.text), "command": command(self.command) if self.command else None,
                "waits_for_owner": self.code in OWNER, "can_run": self.can_run, "can_approve": self.can_approve}


def state_of(repo: Path | str, head: str, plan: dict[str, Any], records: list, seen: looks.Look) -> PlanState:
    """The state of the plan after this look at it."""
    plan_id = plan["id"]
    approvals = plan_module.plan_approvals(records, plan_id)
    approval = _missing_approval(plan_id, bool(approvals), seen)
    file = {"kind": "plan", "ref": plan_id, "state": plan_module.plan_state(repo, head, plan_id)}
    changed = not seen.finished and not any(file in record.data["covers"] for record in approvals)
    code, text, command = _state(plan_id, approval, seen)
    stop = last_recorded_stop(records, plan_id) if code in (GOES_ON, WAITS) else None
    return PlanState(code, text + (f"; it stopped last: {stop}" if stop else ""), command,
                     code not in (FINISHED, NOT_APPROVED) and seen.asks_for_something, approval, bool(approval) or changed,
                     tuple(task.id for task in seen.tasks if task.unapproved), tuple(seen.starts),
                     tuple(task.run for task in seen.tasks if task.id in seen.starts and task.phase in (views.REVIEW, views.TO_MERGE)))


def last_recorded_stop(records: list, plan_id: str) -> str | None:
    """Why the last `plan run` of the plan stopped, as its records say. No record holds it yet: issue #151 adds it here."""
    return None


def _missing_approval(plan_id: str, approved: bool, seen: looks.Look) -> str | None:
    if seen.finished:
        return None
    if not approved:
        return f"the plan {plan_id} waits for the approval of the owner"
    names = ", ".join(task.id for task in seen.tasks if task.unapproved)
    return f"the plan {plan_id} waits for a new approval of the owner: the states of {names} changed since the last one" if names else None


def _state(plan_id: str, approval: str | None, seen: looks.Look) -> tuple[str, str, str | None]:
    """Code, text and next command: first what is over, then what waits for the owner, then what moves."""
    run = f"plan run {plan_id}"
    if seen.finished:
        return FINISHED, looks.finished_text(plan_id, seen), None
    if seen.stop:
        return seen.stop_code, seen.stop, (f"plan resume {plan_id}" if seen.stop_code == PAUSED
                                           else f'decide {seen.stop_record} retry --note "<why>"')
    waiting = [task for task in seen.tasks if not task.done and task.id not in seen.starts]
    for phase, code, command in ((views.REVIEW, APPROVAL, "approve change"), (views.TO_MERGE, TO_MERGE, "merge")):
        found = [task for task in waiting if task.phase == phase]
        if found:
            return code, _waits(found), f"{command} {found[0].run}"
    if approval:
        return NOT_APPROVED, approval, f"approve plan {plan_id}"
    working = [task for task in seen.tasks if task.phase in OPEN_TEXT]
    if working:
        return IN_PROGRESS, "; ".join(f"the run {task.run} of {task.id} {OPEN_TEXT[task.phase]}" for task in working), run
    if seen.starts:
        if not any(task.attempts for task in seen.tasks):
            return NOT_STARTED, f"the plan {plan_id} is approved and was never started", run
        return GOES_ON, f"not every task is merged; next: {', '.join(seen.starts)}", run
    abandoned = next((task for task in seen.tasks if task.closed_by), None)
    return WAITS, _waits(waiting), f"approve task {abandoned.id}" if abandoned else None


def _waits(tasks: list[looks.TaskLook]) -> str:
    return "; ".join(f"{task.id} waits for {neutral(task)}" for task in tasks)


def neutral(task: looks.TaskLook) -> str | None:
    """What the task waits for, in words that hold for every reader of the page: `plan run` speaks to the owner."""
    return task.waits_for and views.brief(task.waits_for).replace("your ", "the owner's ", 1)


def states(repo: Path | str, records: list, head: str, every_view: list[views.RunView], known: dict) -> dict[str, tuple[dict, PlanState]]:
    """Every plan of the default branch that can be read, by its identifier, with its state. A plan that cannot be read is
    left out: `overview` and `plan list` name it."""
    found = {}
    for plan_id in plan_module.plans_of(repo, head):
        try:
            plan = plan_module.read_plan(repo, head, plan_id)
            found[plan_id] = plan, state_of(repo, head, plan, records, looks.look(repo, records, head, plan, every_view, known))
        except (ArtifactError, ProjectRefused):
            continue
    return found


def plan_of_tasks(repo: Path | str, head: str) -> dict[str, str]:
    """The plan of each task that has one, from the plans of the default branch that can be read."""
    found = {}
    for plan_id in plan_module.plans_of(repo, head):
        try:
            found.update(dict.fromkeys(plan_module.task_ids(plan_module.read_plan(repo, head, plan_id)), plan_id))
        except ArtifactError:
            continue                              # `overview` names it
    return found


def last_activity(records: list, plan_id: str, events: list[dict[str, Any]]) -> dict[str, str] | None:
    """The newest record of the plan: its approvals and controls, and everything of its runs. None without one."""
    approvals = {record.id for record in plan_module.plan_approvals(records, plan_id)}
    runs = {record.data["run"] for record in records if record.kind == "workorder" and record.data["starts_from"]["approval"] in approvals}
    budget = {record.id for record in records if record.kind == "blocker" and record.data["event"].get("ref") == plan_id}
    for record, event in zip(reversed(records), reversed(events)):
        if (record.data.get("plan") == plan_id or event["run"] in runs or record.id in budget
                or record.kind == "decision" and record.data["blocker"] in budget):
            return {"at": record.data["created"], "record": record.id}
    return None
