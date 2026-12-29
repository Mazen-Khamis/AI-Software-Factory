"""The chain of every task in nine links: intent, requirement, plan, code, tests, results, review, approval and merge (the
chain read model, A-4 of the proposal for vision 1.4; FR-120, FR-121, FR-161).

This module gathers what the core reads already, once for all tasks: the states of the artifacts at the head of the default
branch, the plans, the views of the runs, the merge commits and the drafts. `lifecycle_links` makes the links from it.
No link asks Git a question of its own. Nothing here writes, and nothing asks GitHub.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from factory import plan as plan_module
from factory.application import overview as overview_view, plan_state, views
from factory.application.lifecycle_links import LINKS, links_of, TaskFacts
from factory.status import ArtifactError, ProjectRefused, current_states, derived_status, read_task


def lifecycle(repo: Path | str, records: list, drafts: dict[str, Any]) -> dict[str, Any]:
    """Every task of the default branch, and every draft on its way there, with its nine links. `drafts` is the answer of
    `drafts.draft_list`: its rows, and the draft branches that cannot be read."""
    head = views.default_head(repo)
    project = _Project(repo, records, head, drafts)
    on_default = overview_view.tasks_of(repo, head)
    coming = {row["task"] for row in drafts["drafts"] if row["state"] != "approved"} | set(project.unreadable_drafts)
    return {"commit": head, "links": list(LINKS), "tasks": [_task(project, task, task in on_default) for task in sorted({*on_default, *coming})],
            "unreadable": overview_view.unreadable_plans(repo, head)}


class _Project:
    """What is read once for all tasks."""

    def __init__(self, repo: Path | str, records: list, head: str, drafts: dict[str, Any]) -> None:
        self.repo, self.records, self.head = repo, records, head
        self.drafts = {row["task"]: row for row in drafts["drafts"]}
        self.unreadable_drafts = {row["branch"].removeprefix("draft/"): row["text"] for row in drafts["unreadable"]}
        every_view, known = views.run_views(records), {}
        self.plans = plan_state.states(repo, records, head, every_view, known)
        self.plan_of = {task: plan_id for plan_id, (plan, _) in self.plans.items() for task in plan_module.task_ids(plan)}
        self.runs = _by_task((view.task, view) for view in every_view)
        self.merges = {view.run: (commit, views.commit_time(repo, commit, known))
                       for view in every_view if (commit := views.merge_commit(repo, view, known=known))}
        self.reviews = _by_task((r.data["task"], r) for r in records if r.kind == "review")
        self.role_runs = {r.id: r for r in records if r.kind == "role-run"}
        self.approvals = _by_task((cover["ref"], r) for r in records if r.kind == "approval" for cover in r.data["covers"] if cover["kind"] == "task")
        self.blockers = _by_task((r.data["affects"]["task"], r) for r in plan_module.open_blockers(records))
        self.abandoned = views.abandoned_tasks(records)


def _by_task(pairs) -> dict[str, list]:
    found: dict[str, list] = {}
    for task, one in pairs:
        found.setdefault(task, []).append(one)
    return found


def _task(project: _Project, task: str, on_default: bool) -> dict[str, Any]:
    facts, status, requirement = _facts(project, task, on_default)
    return {"id": task, "requirement": requirement, "plan": facts.plan and facts.plan["id"], "status": status, "links": links_of(facts)}


def _facts(project: _Project, task: str, on_default: bool) -> tuple[TaskFacts, str | None, str | None]:
    """The facts of one task, its status and its requirement; both None for a draft and for a task that cannot be read."""
    states, status, tests, broken = None, None, 0, None
    if on_default:
        try:
            states = current_states(project.repo, project.head, task)
            status = derived_status(project.records, project.repo, project.head, task).status
            tests = len(read_task(project.repo, project.head, task)["acceptance_tests"])
        except (ArtifactError, ProjectRefused) as exc:
            states, broken = None, str(exc)
    plan, state = project.plans.get(project.plan_of.get(task), (None, None))
    draft = project.drafts.get(task) or (project.drafts.get(plan["intent"]) if plan else None)
    runs = project.runs.get(task, [])
    latest = runs[-1].run if runs else "none"
    facts = TaskFacts(
        id=task, on_default=on_default, states=states, broken=broken, tests=tests, draft=draft,
        draft_unreadable=None if on_default else project.unreadable_drafts.get(task),
        plan=plan, plan_code=state and state.code, plan_file=plan and plan_module.plan_state(project.repo, project.head, plan["id"]),
        approvals=project.approvals.get(task, []), runs=runs,
        merges={view.run: project.merges[view.run] for view in runs if view.run in project.merges},
        reviews=project.reviews.get(task, []), role_runs=project.role_runs,
        blockers=[blocker for blocker in project.blockers.get(task, []) if blocker.data["affects"]["run"] in ("none", latest)],
        abandoned=project.abandoned.get(task))
    return facts, status, states and states.requirement_id
