"""Working a plan off: what one look at the records of a plan asks for (RC-015, ADR-0019, proposed).

`factory plan run` looks at the plan again and again (commands.plan_run); each
look says which open runs to advance, which verifications to follow, which
tasks may start now, and why the plan stops. Nothing here writes a record: the
controller and the verification do, when the command acts on the look.

Tasks start in the order of the plan, each after the tasks it names in
`after` are merged; two run side by side only if their allowed paths do not
overlap, which the controller enforces (FR-184). A failed verification is
followed by a correction attempt, a passed change whose base the default branch
has left by a restart (FR-182, FR-184): the controller finds both from the
records (plan.follow_up).
The plan stops at a pause, at its budget and at every blocker. Every end of `plan run` is an `End`: a code, the text and
the next step. None is silent (issue #139).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from factory import local_cache, plan as plan_module
from factory.application import views
from factory.status import Permitted, start_permission


@dataclass
class TaskLook:
    """One task of the plan, as the records show it."""
    id: str
    phase: str | None                 # of its latest run; None without a run
    run: str | None
    attempts: int                     # work orders of the task from the approvals of the plan
    waits_for: str | None = None      # what keeps the task from moving by itself


@dataclass
class Look:
    """What one look at the plan asks for."""
    tasks: list[TaskLook] = field(default_factory=list)
    agent_runs: list[str] = field(default_factory=list)       # runs in the agent phase: advance them
    verifications: list[str] = field(default_factory=list)    # completed runs whose verification is not recorded
    reviews: list[str] = field(default_factory=list)          # passed changes without an approval: grade them in a session
    merges: list[str] = field(default_factory=list)           # approved changes on the current base: merge them
    starts: list[str] = field(default_factory=list)           # tasks that may start now, in the order of the plan
    stop: str | None = None                                   # why the plan stops: a pause, its budget, a blocker
    others: list[str] = field(default_factory=list)           # open runs of other work: only one run executes at a time

    @property
    def in_flight(self) -> bool:
        return bool(self.agent_runs or self.verifications)

    @property
    def asks_for_something(self) -> bool:
        """Whether `plan run` has something to do or to try; what it cannot do ends it with the reason."""
        return self.stop is None and bool(self.in_flight or self.reviews or self.merges or self.starts)

    def state(self, head: str) -> str:
        """What the next steps of the plan depend on, as one word: while it stays the same, another `plan run` would end as
        the last one did. Role runs are not part of it: a failed review writes one at every try."""
        return local_cache.digest(json.dumps([head, self.stop, self.others, self.agent_runs, self.verifications, self.reviews,
                                              self.merges, self.starts, [[t.id, t.phase, t.run, t.waits_for] for t in self.tasks]]))


@dataclass(frozen=True)
class End:
    """Why one `plan run` ended: a stable code (command-line.md, section 4.4), the text for the human, and the next step."""
    code: str
    text: str
    next: dict[str, str] | None = None


FINISHED, PAUSED, BLOCKED, BUDGET = "finished", "paused", "blocked", "budget_exceeded"
APPROVAL, WAITS, REVIEW_FAILED = "waits_for_approval", "waits", "review_failed"
START_REFUSED, MERGE_REFUSED, NO_GITHUB = "start_refused", "merge_refused", "github_unreachable"


def look(repo: Path | str, records: list, head: str, plan: dict[str, Any]) -> Look:
    """One look at the plan at the head of the default branch."""
    plan_id = plan["id"]
    found = Look()
    paused = plan_module.paused_by(records, plan_id)
    if paused is not None:
        found.stop = f"the plan {plan_id} is paused by {paused.id} ({paused.data['reason']}); nothing of it starts until it is resumed"
    for blocker in plan_module.open_blockers(records):
        if blocker.data["event"] == {"kind": "budget_exceeded", "ref": plan_id} and found.stop is None:
            found.stop = f"the plan {plan_id} is paused by the blocker {blocker.id} (budget_exceeded); it needs a decision"
    every_view = views.run_views(records)
    latest = {view.task: view for view in every_view}
    tasks = set(plan_module.task_ids(plan))
    found.others = [view.run for view in every_view if view.task not in tasks and views.phase_of(view) in (views.AGENT, views.VERIFICATION)]
    known: dict = {}
    merged: set[str] = set()
    for entry in plan["tasks"]:
        task_id = entry["id"]
        view = latest.get(task_id)
        phase = views.phase_of(view, views.merge_commit(repo, view, known=known) is not None) if view else None
        seen = TaskLook(task_id, phase, view.run if view else None, plan_module.attempts_of(records, plan_id, task_id))
        found.tasks.append(seen)
        if phase == views.MERGED:
            merged.add(task_id)
        elif phase == views.DECISION:
            blocker = view.open_blockers[0]
            seen.waits_for = f"a decision on the blocker {blocker.id} ({blocker.data['reason']['code']})"
            found.stop = found.stop or f"{task_id} has the open blocker {blocker.id} ({blocker.data['reason']['code']}); it needs a decision"
        elif phase == views.AGENT:
            found.agent_runs.append(view.run)
        elif phase == views.VERIFICATION:
            found.verifications.append(view.run)
        elif phase == views.CLOSED:
            seen.waits_for = f"nothing: the run {view.run} was closed by a decision"
        elif phase in (views.REVIEW, views.TO_MERGE):
            _waiting_change(repo, records, head, plan, seen, view, found)
        else:                                   # no run, or one that ended: a failed verification, a decision, a rejection
            _ready(repo, records, head, entry, seen, merged, found)
    return found


def _waiting_change(repo, records, head, plan, seen: TaskLook, view: views.RunView, found: Look) -> None:
    """A passed change waits for the human, unless the default branch moved under it: then the task restarts."""
    approval = view.order.data["starts_from"]["approval"]
    next_step = plan_module.follow_up(repo, records, seen.id, approval, plan, head)
    if isinstance(next_step, plan_module.FollowUp):      # a restart, or a correction attempt after a review (FR-187)
        found.starts.append(seen.id)
        return
    if seen.phase == views.REVIEW:
        found.reviews.append(view.run)
        seen.waits_for = (f"your decision on the change of the run {view.run}: {next_step.reason}" if next_step
                          else f"your approval of the change of the run {view.run}")
    else:
        found.merges.append(view.run)
        seen.waits_for = f"the merge of the approved change of the run {view.run}"


def _ready(repo, records, head, entry, seen: TaskLook, merged: set[str], found: Look) -> None:
    """A task without an open run starts when the tasks before it are merged and its states are approved."""
    missing = [task for task in entry.get("after", []) if task not in merged]
    if missing:
        seen.waits_for = f"the merge of {', '.join(missing)}"
        return
    permission = start_permission(records, repo, head, seen.id)
    if not isinstance(permission, Permitted):
        seen.waits_for = "an approval of its states: " + "; ".join(permission.reasons)
        return
    found.starts.append(seen.id)
