"""The grade of a change of a task of a plan (FR-183; RC-015, ADR-0019, proposed).

Grade 1 is a routine change the core may approve by itself, with the session
key, inside an open session that covers the plan: every criterion below holds.
Everything else is grade 2 and waits for the human. The criteria on the changed
paths are the ones the gate checks again (merge_rule.path_criteria, SR-052);
the evidence, the plan approval and the budget are checked here from the
records and the default branch. Nothing here signs or writes.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from typing import Any

from factory import plan as plan_module
from factory import roles
from factory.merge_rule import GRADE_CRITERIA, path_criteria
from factory.programs import program
from factory.status import ArtifactError, Permitted, read_task, start_permission

HELD = {
    "within_allowed_paths": "{count} changed path(s), all within {allowed}",
    "no_dependency": "no dependency file changes",
    "no_acceptance_test": "no acceptance test and no file the tests run with changes",
    "no_workflow_file": "nothing under .github/ changes",
    "nothing_under_factory": "nothing under .factory/ changes",
    "no_state_file": "nothing under plans/, tasks/ or requirements/ changes",
}


@dataclass(frozen=True)
class Graded:
    """The grade of one change, with every criterion as checked."""
    plan: str
    grade: int                      # 1: the core may sign inside a session that covers the plan; 2: a human decides
    checked: dict[str, str]         # criterion -> what was checked, in the order of GRADE_CRITERIA
    failed: dict[str, str]          # criterion -> why it does not hold; empty for grade 1


def grade_change(repo, records: list, view, plan: dict[str, Any], default_head: str) -> Graded:
    """The grade of the change of the run `view` of a task of the plan, at the head of the default branch."""
    task, order = view.task, view.order.data
    found: dict[str, tuple[str | None, str]] = {}

    def criterion(name: str, problem: str | None, held: str) -> None:
        found[name] = (problem, held)

    head = view.head
    passed = view.passed
    criterion("evidence_passed_for_head", None if passed else f"no passed evidence exists for the head {head}",
              f"the evidence {passed[-1].id} passed for exactly the head {head}" if passed else "")
    approval = order["starts_from"]["approval"]
    criterion("plan_approval_covers_task", _cover_problem(repo, records, task, approval, plan, default_head),
              f"the approval {approval} of the plan {plan['id']} covers {task} at its current states")
    used = plan_module.used_budget(records, plan["id"])
    budget = plan["budget"]
    criterion("within_budget", plan_module.over_budget(plan, used),
              f"{used['minutes']} of {budget['minutes']} minutes and "
              f"{plan_module.money(used['cost_usd'])} of {plan_module.money(budget['cost_usd'])} used")
    criterion("no_blocking_finding", *review_state(records, plan.get("team", []), head))
    changed = changed_paths(repo, order["base_commit"], head)
    try:
        task_file = read_task(repo, default_head, task)
    except ArtifactError as exc:
        task_file = None
        criterion("within_allowed_paths", f"the task cannot be read at the head of the default branch: {exc}", "")
    if changed is None:
        criterion("within_allowed_paths", f"the changed paths from {order['base_commit'][:7]} to {head[:7]} cannot be read", "")
    if task_file is not None and changed is not None:
        acceptance = [*task_file["acceptance_tests"], *task_file.get("test_support", [])]
        for name, problem in path_criteria(changed, task_file["allowed_paths"], acceptance).items():
            criterion(name, problem, HELD[name].format(count=len(changed), allowed=", ".join(task_file["allowed_paths"])))
    for name in GRADE_CRITERIA:                            # a criterion that could not be checked does not hold
        found.setdefault(name, ("not checked: the changed paths or the task could not be read", ""))
    failed = {name: problem for name, (problem, _) in found.items() if problem}
    checked = {name: (found[name][0] or found[name][1]) for name in GRADE_CRITERIA}
    return Graded(plan["id"], 1 if not failed else 2, checked, failed)


def review_state(records, team: list[dict[str, str]], head: str | None) -> tuple[str | None, str]:
    """Whether every reviewing role of the team said `ok` on exactly this head (ADR-0020, point 4): the problem, and what held."""
    latest = plan_module.latest_reviews(records, team, head)
    problems, held = [], []
    for role in roles.reviewing(team):
        review = latest.get(role.key)
        if review is None:
            problems.append(f"no review of the {role.name} for the head {head}")
            continue
        blocking = [f["text"] for f in review.data["findings"] if f["severity"] == "blocking"]
        if blocking:
            problems.append(f"the review {review.id} of the {role.name} requests changes: " + "; ".join(blocking))
        else:
            held.append(f"the review {review.id} of the {role.name} is ok with {len(review.data['findings'])} finding(s)")
    return "; ".join(problems) or None, "; ".join(held) or "the team has no reviewing role"


def _cover_problem(repo, records, task: str, approval: str, plan: dict[str, Any], default_head: str) -> str | None:
    """Why the approval the work order started from is not the plan's approval covering the task at its current states."""
    if plan_module.plan_of_approval(records, approval) != plan["id"]:
        return f"the work order started from {approval}, which is not an approval of the plan {plan['id']}"
    try:
        permission = start_permission(records, repo, default_head, task)
    except ArtifactError as exc:
        return f"the states of {task} cannot be read at the head of the default branch: {exc}"
    if not isinstance(permission, Permitted):
        return f"no approval covers {task} at its current states: " + "; ".join(permission.reasons[:2])
    if permission.approval_id != approval:
        return f"{task} is covered by {permission.approval_id} now, not by {approval} the work order started from"
    return None


def changed_paths(repo, base: str, head: str) -> list[str] | None:
    """The paths the change touches, from its base to its head; None if Git cannot tell."""
    listed = subprocess.run([program("git"), "-C", str(repo), "diff", "--name-only", "--no-renames", base, head],
                            stdin=subprocess.DEVNULL, capture_output=True, text=True)
    return sorted(listed.stdout.split()) if listed.returncode == 0 else None
