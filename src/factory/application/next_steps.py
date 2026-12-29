"""The next step of every run and every task of a project (issue #149, W7): one stable code, the words, the command and who acts.

What waits for the owner is said by the inbox and where a plan is by `plan_state`; this module puts both to the run or the
task and adds the steps that wait for nobody. It asks Git nothing and decides nothing. The codes are in command-line.md,
section 4.8.
"""

from __future__ import annotations

from typing import Any, Callable

from factory import plan as plan_module
from factory.application import plan_state, views

OWNER, AGENT, GITHUB, FACTORY = "owner", "agent", "github", "factory"           # who acts next
AGENT_WORKS, CHECKS_RUN, NOTHING_LEFT, SUPERSEDED = "agent_works", "checks_run", "nothing_left", "superseded"
ABANDONED, PLAN_HOLDS, WAITS_FOR_TASK, START_RUN = "abandoned", "plan_holds", "waits_for_task", "start_run"
OVER = (views.MERGED, views.REJECTED, views.ENDED, views.CLOSED)
FIRST = ("blocker", "merge", "approve_change", "open_run", "approve_states", "approve_plan", "run_plan")     # nearest to the end


def step(code: str, text: str, command: str | None = None, who: str | None = None) -> dict[str, Any]:
    return {"code": code, "text": views.brief(text), "command": command, "who": who}


class Steps:
    """The next steps of one project. `items` is its inbox and `plans` the state of its plans, as `overview.waits` found them."""

    def __init__(self, items: list[dict[str, Any]], plans: dict[str, tuple[dict, Any]], abandoned: dict[str, str],
                 command: Callable[[str], str]) -> None:
        self._items, self._plans, self._abandoned, self._command = items, plans, abandoned, command
        self.plan_of = {task: plan_id for plan_id, (plan, _) in plans.items() for task in plan_module.task_ids(plan)}

    def of_task(self, task: dict[str, Any], merged: set[str]) -> dict[str, Any]:
        """The next step of a task of `overview.chain`; `merged` are the tasks whose change is merged."""
        name, runs = task["id"], task["runs"]
        waits = self._waiting(lambda item: item["task"] == name and item["kind"] not in ("approve_plan", "run_plan"))
        if waits:
            return self._of_item(waits, next((run["phase"] for run in runs if run["run"] == waits["run"]), None))
        if name in merged:
            return step(NOTHING_LEFT, "the change of the task is merged")
        if name in self._abandoned:
            return step(ABANDONED, f"abandoned by the decision {self._abandoned[name]}; a new approval of its states takes it up again",
                        self._command(f"approve task {name}"), OWNER)
        if name in self.plan_of:
            return self._of_plan_task(name, merged)
        if task["status"] in ("not approved", "stale"):
            return step(NOTHING_LEFT, "nothing of the task waits")
        return step(START_RUN, "the states are approved and no run is open: a run can start", self._command(f"run {name}"), OWNER)

    def of_run(self, run: dict[str, Any], latest: str, of_its_task: dict[str, Any]) -> dict[str, Any]:
        """The next step of a run of `views.run_summary`; `latest` is the latest run of its task."""
        waits = self._waiting(lambda item: item["run"] == run["run"])
        if waits:
            return self._of_item(waits, run["phase"])
        if run["phase"] == views.MERGED:
            return step(NOTHING_LEFT, "the change of the run is merged")
        if run["run"] != latest:
            return step(SUPERSEDED, f"the later run {latest} of the task took its place")
        if run["phase"] not in OVER:                          # the inbox leaves it out: its task starts again
            return step(SUPERSEDED, "the task goes on without the change of this run: " + of_its_task["text"])
        return of_its_task

    def _waiting(self, belongs: Callable[[dict[str, Any]], bool]) -> dict[str, Any] | None:
        return min((item for item in self._items if belongs(item)), key=lambda item: FIRST.index(item["kind"]), default=None)

    def _of_item(self, item: dict[str, Any], phase: str | None) -> dict[str, Any]:
        if phase == views.AGENT and item["kind"] == "open_run":
            return step(AGENT_WORKS, "the coding agent works on the run; its result is collected when its job has ended", item["command"], AGENT)
        if item["kind"] == "open_run":
            return step(CHECKS_RUN, "the change is verified on GitHub; the result is recorded when the check has ended", item["command"], GITHUB)
        return step(item["kind"], item["reason"], item["command"], OWNER)

    def _of_plan_task(self, name: str, merged: set[str]) -> dict[str, Any]:
        plan_id = self.plan_of[name]
        plan, state = self._plans[plan_id]
        missing = [task for entry in plan["tasks"] if entry["id"] == name for task in entry.get("after", []) if task not in merged]
        if name in state.unapproved:
            return step("approve_plan", state.needs_approval, self._command(f"approve plan {plan_id}"), OWNER)
        if state.code in (plan_state.PAUSED, plan_state.BUDGET, plan_state.looks.BLOCKED):
            return step(PLAN_HOLDS, state.text, state.command and self._command(state.command), OWNER)
        if missing:
            return step(WAITS_FOR_TASK, f"starts after the merge of {', '.join(missing)}", None, FACTORY)
        if state.code == plan_state.WAITS:                    # the task could start, but nothing of the plan runs here
            return step(PLAN_HOLDS, state.text, None, OWNER)
        return step("run_plan", f"the task may start; the plan {plan_id} starts it", self._command(f"plan run {plan_id}"),
                    OWNER if state.code == plan_state.NOT_STARTED else FACTORY)
