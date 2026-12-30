"""What waits for the owner and the state of a project in one answer: the inbox, the chain of a requirement, the overview
and its traffic light, derived from the local records and the local clone (FR-146, FR-147)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from factory import plan as plan_module
from factory.application import activity, next_steps, plan_state
from factory.application.config import repository_name
from factory.application.errors import Environment, Usage
from factory.application.views import (
    AGENT, MERGED, REVIEW, TO_MERGE, VERIFICATION, _git, abandoned_tasks, brief, default_head, merge_commit, phase_of,
    recorded_stop, run_summary, run_views,
)
from factory.session import counts_until
from factory.status import (
    ArtifactError, ProjectRefused, Waiting, at_commit, current_states, derived_status, read_frame, read_requirement,
    read_task, start_permission,
)


# -------------------------------------------------------------------- inbox

@at_commit
def tasks_of(repo: Path | str, commit: str) -> list[str]:
    """The identifiers of the tasks the project has at the commit."""
    listed = _git(repo, "ls-tree", "--name-only", commit, "tasks/")
    names = [Path(line).name for line in listed.stdout.splitlines()]
    return sorted(name[:-5] for name in names if name.startswith("TASK-") and name.endswith(".yaml"))


def inbox(repo: Path | str, records, command: Callable[[str], str] = lambda text: f"factory {text}",
          known: dict | None = None) -> list[dict[str, Any]]:
    """Everything that waits for the owner, each with its reason and the command that resolves it (FR-146).

    In this order: plans and states to approve, changes with passed evidence and no
    approval, open blockers, changes approved and ready to merge, open runs,
    plans to run, drafts that wait for the owner. `command` makes the text of a command from its arguments.

    The tasks of a plan are approved with their plan (FR-181): one item names
    the plan. A plan to run is approved and was never started, or stopped with
    tasks that may start (issue #148).

    A run the task has moved past waits for nothing (C.1d): a newer run of the
    task exists, or the states of the task were approved anew since its work
    order, so its change is superseded, merged or closed by another run. Its
    open blocker still waits: a blocker is decided, whatever became of the run.
    """
    return waits(repo, records, command, known)[0] + _drafts(repo, command)


def _drafts(repo: Path | str, command: Callable[[str], str]) -> list[dict[str, Any]]:
    """The drafts that wait for the owner. They stand on branches of their own, so no run, plan or task waits otherwise for them."""
    from factory.application import drafts                 # it reads the tasks of the default branch from this module
    return drafts.waiting(repo, default_head(repo), command)


def waits(repo: Path | str, records, command: Callable[[str], str], known: dict | None = None) -> tuple[list[dict[str, Any]], next_steps.Steps]:
    """The items of `inbox` without the drafts, and with them the next step of every run and task, from the same look at the plans."""
    head, known = default_head(repo), {} if known is None else known
    views = run_views(records)
    phases = {view.run: phase_of(view, merge_commit(repo, view, known=known) is not None) for view in views}
    latest = {view.task: view for view in views}                      # the latest run of each task; views are oldest first
    merged = {task for task, view in latest.items() if phases[view.run] == MERGED}
    abandoned = abandoned_tasks(records)
    plans = plan_state.states(repo, records, head, views, known)
    with_their_plan = {task for _, state in plans.values() for task in state.unapproved}
    restarts = {run for _, state in plans.values() for run in state.restarts}
    permitted: dict[str, str] = {}                                    # per task, the approval of states a start would start from
    items: list[dict[str, Any]] = []

    def overdue(view) -> bool:
        """The task has moved past this run: a newer run exists, its states were approved anew since its work order, or its
        plan starts it again, because the default branch moved or a review requests changes."""
        started_from = view.order.data["starts_from"]["approval"]
        return latest[view.task] is not view or view.run in restarts or permitted.get(view.task, started_from) != started_from

    def item(kind: str, task: str, run: str | None, record: str | None, reason: str, text: str, plan: str | None = None) -> None:
        items.append({"kind": kind, "task": task, "run": run, "record": record, "reason": brief(reason), "command": command(text),
                      "plan": plan})

    for plan_id, (plan, state) in plans.items():
        if state.needs_approval:
            item("approve_plan", (state.unapproved or plan_module.task_ids(plan))[0], None, None, state.needs_approval,
                 f"approve plan {plan_id}", plan_id)
    for task in tasks_of(repo, head):
        if task in merged or task in abandoned:
            continue                              # merged or abandoned: a new approval of states permits nothing it waits for
        try:
            permission = start_permission(records, repo, head, task)
        except (ArtifactError, ProjectRefused) as exc:
            item("approve_states", task, None, None, f"the states of {task} cannot be read: {exc}", f"chain {task}")
            items[-1]["command"] = None
            continue
        if isinstance(permission, Waiting):
            if task in with_their_plan:
                continue
            item("approve_states", task, None, None, "; ".join(permission.reasons[:2]), f"approve task {task}")
        else:
            permitted[task] = permission.approval_id
    for view in views:
        if phases[view.run] == REVIEW and not overdue(view):
            evidence = view.passed[-1]
            item("approve_change", view.task, view.run, evidence.id,
                 f"the change {view.head} of {view.task} has the passed evidence {evidence.id} and no approval",
                 f"approve change {view.run}")
    decided = {r.data["blocker"] for r in records if r.kind == "decision"}
    for blocker in (r for r in records if r.kind == "blocker" and r.id not in decided):
        run = blocker.data["affects"]["run"]
        item("blocker", blocker.data["affects"]["task"], None if run == "none" else run, blocker.id,
             f"{blocker.data['reason']['code']}: {blocker.data['reason']['text']}",
             f'decide {blocker.id} retry --note "<why>"')
    for view in views:
        if phases[view.run] == TO_MERGE and not overdue(view):
            until = counts_until(view.approvals, records)
            item("merge", view.task, view.run, view.approvals[-1].id,
                 f"the change {view.head} of {view.task} is approved with {view.approvals[-1].id} and not merged"
                 + (f"; an approval of a session, it counts until {until}" if until else ""),
                 f"merge {view.run}")
    for view in views:
        if phases[view.run] in (AGENT, VERIFICATION) and not overdue(view):
            what = "has no run record yet" if phases[view.run] == AGENT else "is completed and its verification is not recorded"
            item("open_run", view.task, view.run, view.order.id, f"the run of {view.task} {what}", f"resume {view.run}")
    for plan_id, (plan, state) in plans.items():
        if state.code in (plan_state.NOT_STARTED, plan_state.GOES_ON):
            stop = recorded_stop(records, plan_id)
            item("run_plan", next(task for task in plan_module.task_ids(plan) if task in state.starts), None, None,
                 state.text + (f"; it stopped last: {stop['text']}" if stop else ""),
                 state.command, plan_id)
    return items, next_steps.Steps(items, plans, abandoned, command)


# -------------------------------------------------------------------- chain

def repository_or_none(repo: Path | str) -> str | None:
    """The name of the project on GitHub, None if its clone names none."""
    try:
        return repository_name(repo)
    except Environment:
        return None


def chain(repo: Path | str, records, requirement: str, known: dict | None = None) -> dict[str, Any]:
    """The chain of a requirement, each link with the state or commit it refers to (FR-120).

    requirement -> tasks -> approved states -> work orders and runs ->
    evidence -> approval of the change -> merge commit. The states are those
    of the artifacts at the head of the local default branch.
    """
    head = default_head(repo)
    if _git(repo, "cat-file", "-e", f"{head}:requirements/{requirement}.yaml").returncode != 0:
        raise Usage("unknown_requirement", f"the project has no requirement {requirement} at the head {head[:7]} of its default branch")
    views = run_views(records)
    tasks = []
    state_of_requirement = None
    for task_id in tasks_of(repo, head):
        task = read_task(repo, head, task_id)
        if task["requirement"] != requirement:
            continue
        states = current_states(repo, head, task_id)
        state_of_requirement = states.requirement
        derived = derived_status(records, repo, head, task_id)
        approvals = []
        for approval in records:
            covers = approval.data["covers"] if approval.kind == "approval" else []
            if not any(c.get("kind") in ("task", "tests") and c.get("ref") == task_id for c in covers):
                continue
            approved = {c["kind"]: c["state"] for c in covers}
            approvals.append({"id": approval.id, "states": approved, "current": approved == states.as_dict()})
        tasks.append({
            "id": task_id, "state": states.task, "status": derived.status, "frame_state": states.frame,
            "tests": {"state": states.tests, "acceptance_tests": list(task["acceptance_tests"]),
                      "test_support": list(task["test_support"])},
            "approvals": approvals,
            "runs": [run_summary(repo, view, known) for view in views if view.task == task_id],
        })
    if state_of_requirement is None:                       # no task names it: its state is that of its file alone
        from factory.records import state_of
        state_of_requirement = state_of(repo, head, [f"requirements/{requirement}.yaml"])
    return {"requirement": {"id": requirement, "state": state_of_requirement}, "commit": head, "tasks": tasks}


# ----------------------------------------------------------------- overview

LATEST_RUNS = 10
# What `overview` leaves out, because only GitHub knows it.
NEEDS_GITHUB = ("the number and the state of the pull request of a run",
                "the check runs verify-trusted and approval-gate as GitHub reports them")
# The traffic light of a project (command-line.md, section 4.2): the first rule that holds decides.
LIGHT_RULES = (("blocker_open", "blocked"), ("states_unreadable", "unknown"), ("decision_waiting", "attention"),
               ("run_in_progress", "attention"))
DECISIONS_WAITING = ("approve_plan", "approve_states", "approve_change", "merge", "run_plan",
                     "answer_draft", "approve_draft", "renew_draft")


def exceptions(items: list[dict[str, Any]], unreadable: list[str]) -> list[dict[str, Any]]:
    """Everything that keeps the light from `ok`, one entry per waiting item, in the order of the rules of section 4.2."""
    found = [{"rule": "states_unreadable", "text": text, "record": None, "command": None} for text in unreadable]
    for item in items:
        if item["kind"] in DECISIONS_WAITING:
            rule = "decision_waiting" if item["command"] else "states_unreadable"
        else:
            rule = "blocker_open" if item["kind"] == "blocker" else "run_in_progress"
        found.append({"rule": rule, "text": item["reason"], "record": item["record"], "command": item["command"]})
    order, status = [rule for rule, _ in LIGHT_RULES], dict(LIGHT_RULES)
    return [{**entry, "status": status[entry["rule"]]} for entry in sorted(found, key=lambda entry: order.index(entry["rule"]))]


def light(items: list[dict[str, Any]], unreadable: list[str]) -> dict[str, Any]:
    """The traffic light of a project: the rule of its first exception, with the reason and the records of that rule."""
    found = exceptions(items, unreadable)
    if not found:
        return {"status": "ok", "rule": "nothing_waits", "text": "nothing waits for the human", "records": []}
    same = [entry for entry in found if entry["rule"] == found[0]["rule"]]
    more = f" (and {len(same) - 1} more)" if len(same) > 1 else ""
    return {"status": same[0]["status"], "rule": same[0]["rule"], "text": same[0]["text"] + more,
            "records": [entry["record"] for entry in same if entry["record"]]}


@at_commit
def requirements_of(repo: Path | str, commit: str) -> list[str]:
    """The identifiers of the requirements the project has at the commit."""
    listed = _git(repo, "ls-tree", "--name-only", commit, "requirements/")
    names = [Path(line).name for line in listed.stdout.splitlines()]
    return sorted(name[:-5] for name in names if name.startswith("REQ-") and name.endswith(".yaml"))


def unreadable_plans(repo: Path | str, head: str) -> list[str]:
    """Why a plan of the default branch cannot be read, one text per plan."""
    found = []
    for plan_id in plan_module.plans_of(repo, head):
        try:
            plan_module.read_plan(repo, head, plan_id)
        except ArtifactError as exc:
            found.append(brief(f"{plan_id} cannot be read: {exc}"))
    return found


def overview(repo: Path | str, records, command: Callable[[str], str] = lambda text: f"factory {text}", *, public: bool = False) -> dict[str, Any]:
    """The state of a project in one answer, from the local records and the local clone only (FR-147, proposed).

    Requirements with their tasks, the latest runs, what waits, and the
    traffic light, and (FR-149, proposed) the sums, the latest merged change and
    the records as events. Nothing is asked of GitHub; `needs_github` names what is
    therefore left out. A requirement or task that cannot be read is named in
    `unreadable` and turns the light to `unknown`. `repository` is the name in
    the address of the remote `origin`, or None if that is no address of GitHub.
    For the `public` view the drafts are left out: one the owner has not approved is not public.
    """
    head = default_head(repo)
    frame = read_frame(repo, head)
    known: dict[str, str | None] = {}                      # the merge commit of each run, asked of Git once
    items, steps = waits(repo, records, command, known)
    items = items if public else items + _drafts(repo, command)
    views = run_views(records)
    runs = [run_summary(repo, view, known) for view in views]
    merged = {run["task"] for run in {run["task"]: run for run in runs}.values() if run["phase"] == MERGED}
    next_of: dict[str, dict[str, Any]] = {}                # the next step of each task that can be read
    requirements, unreadable = [], unreadable_plans(repo, head)
    for requirement_id in requirements_of(repo, head):
        try:
            chained = chain(repo, records, requirement_id, known)
            statement = read_requirement(repo, head, requirement_id)["statement"]
        except (ArtifactError, ProjectRefused) as exc:
            unreadable.append(brief(f"{requirement_id} cannot be read: {exc}"))
            continue
        next_of.update({task["id"]: steps.of_task(task, merged) for task in chained["tasks"]})
        requirements.append({"id": requirement_id, "state": chained["requirement"]["state"], "statement": statement,
                             "tasks": [{"id": task["id"], "status": task["status"], "runs": len(task["runs"]),
                                        "latest_run": task["runs"][-1]["run"] if task["runs"] else None,
                                        "plan": steps.plan_of.get(task["id"]), "next": next_of[task["id"]],
                                        "last_stop": recorded_stop(records, task["id"])}
                                       for task in chained["tasks"]]})
    repository = repository_or_none(repo)
    details = activity.run_details(list(zip(views, runs)), steps, next_of, repository)
    events = activity.events(records, views)
    newest = max(records, key=lambda record: record.data["created"], default=None)
    return {"frame": {key: frame[key] for key in ("project", "confidentiality", "agent")}, "repository": repository,
            "commit": head, "light": light(items, unreadable), "exceptions": exceptions(items, unreadable),
            "requirements": requirements, "unreadable": unreadable,
            "runs": [{**run, **details[run["run"]]} for run in runs[-LATEST_RUNS:]],
            "run_counts": {"total": len(runs), "open": sum(run["phase"] in (AGENT, VERIFICATION) for run in runs),
                           "merged": sum(run["phase"] == MERGED for run in runs)},
            "last_activity": {"at": newest.data["created"], "record": newest.id} if newest else None,
            "waiting": items, "needs_github": list(NEEDS_GITHUB),
            "summary": activity.summary(records, items), "latest_completed": activity.latest_completed(records, runs),
            "activity": {"events": events[-activity.EVENTS_AT_MOST:], "total": len(events)}}
