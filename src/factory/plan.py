"""Plans: several tasks approved with one signature and run within a budget (RC-015, ADR-0019, proposed).

A plan is an artifact of the default branch, `plans/PLN-….yaml`, read at a
commit like a task. Its approval is the approval of states with the field
`plan`, whose `covers` hold the frame, the plan and the requirement, the task
and the tests of every task of the plan; a task whose states change afterwards
loses the cover of that task only, a plan file that changes loses it for every
task (FR-181). The budget of a plan is derived here from the limits of its
tasks and the recorded runs of the project; what the runs of a plan have used
of it is summed from the run records (FR-182). Nothing is written here.
"""

from __future__ import annotations

import math
import statistics
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from factory.records import state_of
from factory.records_branch import Record
from factory.status import FRAME_PATH, SIGNERS_PATH, ArtifactError, _artifact, current_states, read_task

MAX_ATTEMPTS = 3                 # correction attempts a plan may allow at most (the owner's decision 3 of 13 Dec 2026)
EXPECTED_RUNS = 2                # one run and one correction attempt per task: what the budget plans for
_TIME = "%Y-%m-%dT%H:%M:%SZ"


def plan_path(plan_id: str) -> str:
    return f"plans/{plan_id}.yaml"


def read_plan(repo, commit: str, plan_id: str) -> dict[str, Any]:
    """The plan at the commit, checked against its format. Raises ArtifactError, naming the file."""
    path = plan_path(plan_id)
    plan = _artifact(repo, commit, path, "plan")
    if plan["id"] != plan_id:
        raise ArtifactError(path, f"holds the plan {plan['id']}, not {plan_id}")
    return plan


def plans_of(repo, commit: str) -> list[str]:
    """The identifiers of the plans the project has at the commit."""
    listed = subprocess.run(["git", "-C", str(repo), "ls-tree", "--name-only", commit, "plans/"],
                            stdin=subprocess.DEVNULL, capture_output=True, text=True)
    names = [Path(line).name for line in listed.stdout.splitlines()]
    return sorted(name[:-5] for name in names if name.startswith("PLN-") and name.endswith(".yaml"))


def plan_state(repo, commit: str, plan_id: str) -> str:
    """The state identifier of the plan file at the commit. Raises ArtifactError if it is not there."""
    try:
        return state_of(repo, commit, [plan_path(plan_id)])
    except ValueError as exc:
        raise ArtifactError(plan_path(plan_id), str(exc)) from None


def task_ids(plan: dict[str, Any]) -> list[str]:
    return [task["id"] for task in plan["tasks"]]


def plan_covers(repo, commit: str, plan: dict[str, Any]) -> list[dict[str, str]]:
    """What the approval of the plan covers at the commit: the frame, the plan, then every task with its requirement and tests."""
    frame = _artifact(repo, commit, FRAME_PATH, "frame")
    covers = [{"kind": "frame", "ref": frame["project"], "state": state_of(repo, commit, [FRAME_PATH, SIGNERS_PATH])},
              {"kind": "plan", "ref": plan["id"], "state": plan_state(repo, commit, plan["id"])}]
    requirements_seen: set[str] = set()
    for task_id in task_ids(plan):
        states = current_states(repo, commit, task_id)
        if states.requirement_id not in requirements_seen:
            requirements_seen.add(states.requirement_id)
            covers.append({"kind": "requirement", "ref": states.requirement_id, "state": states.requirement})
        covers.append({"kind": "task", "ref": task_id, "state": states.task})
        covers.append({"kind": "tests", "ref": task_id, "state": states.tests})
    return covers


def summary_lines(repo, commit: str, plan: dict[str, Any]) -> list[str]:
    """The summary the human reads before the one signature: the goal, every task with its purpose and allowed paths, the budget."""
    lines = [f"plan {plan['id']}: {plan['goal']}"]
    for entry in plan["tasks"]:
        task = read_task(repo, commit, entry["id"])
        after = f" (after {', '.join(entry['after'])})" if entry.get("after") else ""
        lines.append(f"  {entry['id']}{after}: {entry['purpose']}; may change {', '.join(task['allowed_paths'])}")
    budget = plan["budget"]
    lines.append(f"  budget: {budget['minutes']} minutes of runs, {_money(budget['cost_usd'])}; up to {plan['attempts']['max']} "
                 f"correction attempts per task ({budget['basis']})")
    return lines


def _money(amount: float | None) -> str:
    return "cost not estimable" if amount is None else f"{amount:.2f} USD"


# ------------------------------------------------------------------- approvals

def plan_approvals(records: Iterable[Record], plan_id: str) -> list[Record]:
    """The approvals of the plan, oldest first."""
    return [r for r in records if r.kind == "approval" and r.data.get("plan") == plan_id]


def plan_of_approval(records: Iterable[Record], approval_id: str) -> str | None:
    """The plan an approval of states belongs to, or None for the approval of a single task."""
    return next((r.data.get("plan") for r in records if r.kind == "approval" and r.id == approval_id), None)


# ---------------------------------------------------------------------- budget

def budget_for(tasks: list[dict[str, Any]], attempts_max: int, records: Iterable[Record]) -> dict[str, Any]:
    """The budget of a plan: the estimate the human signs, derived from the tasks' limits and the recorded runs.

    Two runs per task are expected (one run and one correction attempt), never
    more than the attempts allow. A run is expected to last the median of the
    completed runs of the project, at most the time limit of its task, or the
    time limit if the project has no completed run yet. A run is expected to
    cost the median of the costs the earlier runs reported; with none, the cost
    is not estimable and only the minutes bound the plan.
    """
    runs_each = min(EXPECTED_RUNS, 1 + attempts_max)
    durations, costs = _earlier(records)
    median_minutes = statistics.median(durations) if durations else None
    minutes = sum(runs_each * min(median_minutes or task["limits"]["time_minutes"], task["limits"]["time_minutes"]) for task in tasks)
    cost = round(runs_each * len(tasks) * statistics.median(costs), 2) if costs else None
    basis = (f"{len(durations)} earlier run{'s' if len(durations) != 1 else ''}, median {median_minutes:g} minutes"
             + (f" and {statistics.median(costs):.2f} USD" if costs else ", no reported cost")
             if durations else "no earlier run: the time limits of the tasks") + f"; {runs_each} run{'s' if runs_each != 1 else ''} per task expected"
    return {"minutes": max(1, math.ceil(minutes)), "cost_usd": cost, "basis": basis}


def _earlier(records: Iterable[Record]) -> tuple[list[float], list[float]]:
    """Durations in minutes and reported costs of the completed runs of the project."""
    durations, costs = [], []
    for run in (r.data for r in records if r.kind == "run" and r.data["outcome"] == "completed"):
        durations.append(_minutes(run))
        cost = _cost(run)
        if cost is not None:
            costs.append(cost)
    return durations, costs


def _minutes(run: dict[str, Any]) -> float:
    if run["started"] == "not started":
        return 0.0
    started, ended = (datetime.strptime(run[name], _TIME).replace(tzinfo=timezone.utc) for name in ("started", "ended"))
    return max(0.0, (ended - started).total_seconds() / 60)


def _cost(run: dict[str, Any]) -> float | None:
    usage = run["provenance"].get("usage")
    if not isinstance(usage, dict):
        return None
    amount = usage.get("estimated_cost_usd", usage.get("cost_usd"))
    return float(amount) if isinstance(amount, (int, float)) and not isinstance(amount, bool) else None


def used_budget(records: Iterable[Record], plan_id: str) -> dict[str, Any]:
    """What the runs of the plan have used: minutes and reported cost of every run record, and how many runs there are."""
    records = list(records)
    approvals = {r.id for r in plan_approvals(records, plan_id)}
    orders = {r.data["run"] for r in records if r.kind == "workorder" and r.data["starts_from"]["approval"] in approvals}
    runs = [r.data for r in records if r.kind == "run" and r.id in orders]
    costs = [cost for cost in (_cost(run) for run in runs) if cost is not None]
    return {"minutes": round(sum(_minutes(run) for run in runs), 1), "cost_usd": round(sum(costs), 2) if costs else None,
            "runs": len(runs), "open_runs": len(orders) - len(runs)}


def over_budget(plan: dict[str, Any], used: dict[str, Any]) -> str | None:
    """Why the plan is over its budget, or None while it is within it (FR-182)."""
    budget = plan["budget"]
    if used["minutes"] > budget["minutes"]:
        return f"the runs of the plan {plan['id']} have used {used['minutes']:g} minutes; its budget is {budget['minutes']} minutes"
    if budget["cost_usd"] is not None and used["cost_usd"] is not None and used["cost_usd"] > budget["cost_usd"]:
        return f"the runs of the plan {plan['id']} have cost {used['cost_usd']:.2f} USD; its budget is {budget['cost_usd']:.2f} USD"
    return None


# ---------------------------------------------------------------------- status

def open_blockers(records: Iterable[Record], task_id: str | None = None) -> list[Record]:
    """The blockers no decision names yet, of one task or of every task, oldest first."""
    records = list(records)
    decided = {r.data["blocker"] for r in records if r.kind == "decision"}
    return [r for r in records if r.kind == "blocker" and r.id not in decided
            and (task_id is None or r.data["affects"]["task"] == task_id)]


def attempts_of(records: Iterable[Record], plan_id: str, task_id: str) -> int:
    """How many work orders of the task start from an approval of the plan."""
    records = list(records)
    approvals = {r.id for r in plan_approvals(records, plan_id)}
    return sum(1 for r in records if r.kind == "workorder" and r.data["task"] == task_id
               and r.data["starts_from"]["approval"] in approvals)
