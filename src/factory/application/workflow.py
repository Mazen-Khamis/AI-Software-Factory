"""The workflow of each task: the stages of the work, each with a state derived from records (FR-150, proposed with RC-007).

Requirement -> task and acceptance tests -> approval of the states -> run of
the coding agent -> independent verification -> approval of the change ->
merge. The state of a stage is derived here and nowhere else; a view draws
what this module says. Every stage names the records it was derived from, and
where the human can act, the command and the key it needs.

Nothing here writes and nothing here asks GitHub. The stages after the
approval of the states follow the latest run of the task; every run of the
task is listed with what its records say, and with its trace of records.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from factory import use as use_module
from factory.application import activity, overview as overview_view, views
from factory.status import ArtifactError, ProjectRefused, read_requirement

# `not yet supported` is for a stage the core cannot derive; today it derives all seven.
STATES = ("completed", "active", "waiting", "blocked", "failed", "not yet supported")
KEY_OF = {"approve_states": "human", "approve_plan": "human", "approve_change": "human", "blocker": "human", "merge": "recording", "open_run": "recording",
          "run_plan": "recording"}


def stages_of(task: dict[str, Any], requirement_state: str, waiting: list[dict[str, Any]], blockers: list[dict[str, Any]],
              command: Callable[[str], str]) -> list[dict[str, Any]]:
    """The seven stages of one task of `overview_view.chain`, in their order.

    `waiting` are the items of the inbox for the task: a stage that waits for
    the human takes its reason and its command from there. `blockers` are the
    blockers of the task; `task["abandoned"]` is the decision that abandoned
    its latest blocker, or None. One of the latest run stops its stage: an open one
    makes it `blocked` (`failed` for a failed verification) and gives it the
    command that decides it; a decided one leaves it `failed`.
    """
    item = {entry["kind"]: entry for entry in waiting}
    run = task["runs"][-1] if task["runs"] else None
    stopped = {blocker["stage"]: blocker for blocker in blockers if blocker["run"] in (None, run and run["run"])}
    phase = run["phase"] if run else None
    evidence = run["evidence"] if run else []
    made: list[dict[str, Any]] = []

    def stage(name: str, state: str, text: str, records=(), waits: dict | None = None, start: bool = False) -> None:
        blocker, records = stopped.get(name), list(records)
        if blocker and state != "completed":                               # the stage stopped at a blocker of the latest run
            waits = next((entry for entry in waiting if entry["record"] == blocker["record"]), None)
            records.append(blocker["record"])
            decided = blocker["decision"] is not None
            start = start or decided
            if state != "failed":
                state = "failed" if decided or blocker["code"] == "verification_failed" else "blocked"
                text = f"{blocker['code']}: {blocker['text']}" + (f"; decided: {blocker['decision']}" if decided else "")
        next_command, key = (waits["command"], KEY_OF[waits["kind"]]) if waits else (None, None)
        if start and not waits and task["status"] == "approved" and not task["abandoned"]:     # a start is permitted (DR-020)
            next_command, key = command(f"run {task['id']}"), "recording"
        made.append({"id": name, "state": state, "text": views.brief(text), "records": records, "command": next_command,
                     "key": key if next_command else None})

    stage("requirement", "completed", f"on the default branch, state {requirement_state}")
    tests = task["tests"]
    stage("task_and_tests", "completed", f"{len(tests['acceptance_tests'])} acceptance tests, test state {tests['state']}")
    current = [approval["id"] for approval in task["approvals"] if approval["current"]]
    if task["abandoned"]:                                              # nothing waits; an approval by hand takes the task up again
        stage("approval_of_states", "waiting", f"abandoned by the decision {task['abandoned']}; a new approval of the states, "
              "by hand, takes the task up again", [approval["id"] for approval in task["approvals"]] + [task["abandoned"]])
    elif current:
        stage("approval_of_states", "completed", "the current states are approved", current)
    elif run and run["merge_commit"]:                                  # the states changed after the merge: nothing waits
        stage("approval_of_states", "completed", "the states approved for the merged run are no longer current",
              [approval["id"] for approval in task["approvals"]])
    else:
        waits = item.get("approve_states") or item.get("approve_plan")
        stage("approval_of_states", "waiting", waits["reason"] if waits else "no approval covers the current states",
              [approval["id"] for approval in task["approvals"]], waits)

    if run is None:
        stage("agent_run", "waiting", "no run was started", start=True)
    elif phase == views.AGENT:
        stage("agent_run", "active", "the run is open: it has no run record yet", [run["work_order"]], item.get("open_run"))
    elif run["outcome"] == "completed":
        stage("agent_run", "completed", f"the run ended with the commit {run['implementation_commit']}", [run["work_order"], run["run"]])
    elif run["outcome"] == "open":
        stage("agent_run", "failed", "the run has no run record and was closed by a decision", [run["work_order"]], start=True)
    else:
        stage("agent_run", "failed", f"the run ended as {run['outcome']}", [run["work_order"], run["run"]], start=True)

    found = [entry["id"] for entry in evidence]
    if run is None or run["outcome"] != "completed":
        stage("verification", "waiting", "waits for a completed run")
    elif evidence and evidence[-1]["result"] == "passed":
        stage("verification", "completed", f"passed for the commit {evidence[-1]['implementation_commit']}", found)
    elif evidence:
        stage("verification", "failed", f"the verification ended as {evidence[-1]['result']}", found)
    elif phase == views.VERIFICATION:
        stage("verification", "active", "the run is completed and its verification is not recorded yet", waits=item.get("open_run"))
    else:
        stage("verification", "waiting", "no evidence is recorded for the run")

    if run and run["rejections"]:
        stage("change_approval", "failed", "the change was rejected", [rejection["id"] for rejection in run["rejections"]])
    elif phase == views.REVIEW:
        waits = item.get("approve_change")
        stage("change_approval", "waiting", waits["reason"] if waits else "the change waits for approval", found[-1:], waits)
    elif run and run["approvals"]:
        stage("change_approval", "completed", "the change is approved", [approval["id"] for approval in run["approvals"]])
    else:
        stage("change_approval", "waiting", "waits for a passed verification")

    if run and run["merge_commit"]:
        stage("merge", "completed", f"merged with the commit {run['merge_commit']}")
    elif phase == views.TO_MERGE:
        waits = item.get("merge")
        stage("merge", "waiting", waits["reason"] if waits else "approved and not merged", [run["approvals"][-1]["id"]], waits)
    else:
        stage("merge", "waiting", "waits for the approval of the change")
    return made


def run_detail(view: views.RunView) -> dict[str, Any]:
    """What the work order and the run record say about a run: who ran, with which model, how long, and what it used."""
    order = view.order.data
    record = view.record.data if view.record is not None else None
    provenance = record["provenance"] if record else {}
    usage = provenance.get("usage")
    tokens = usage.get("tokens") if isinstance(usage, dict) else None
    started = record["started"] if record and record["started"] != "not started" else None
    return {"run": view.run, "work_order": view.order.id, "adapter": order["adapter"], "limits": order["limits"],
            "model_requested": order["model_requested"], "model_reported": provenance.get("model_reported"),
            "agent": provenance.get("agent"), "started": started, "ended": record["ended"] if record else None,
            "duration_seconds": activity.seconds_between(started, record["ended"]) if started else None,
            "reason": record["reason"] if record else None, "tokens": tokens if isinstance(tokens, dict) else None,
            "estimated_cost_usd": use_module.estimate_of(usage)}


def _blockers(records, task_id: str) -> list[dict[str, Any]]:
    """The blockers of a task, decided or not: the failure path beside its stages."""
    decided = {record.data["blocker"]: record.data["decision"] for record in records if record.kind == "decision"}
    return [{"record": record.id, "code": record.data["reason"]["code"], "text": views.brief(record.data["reason"]["text"]),
             "stage": activity.stage_of_blocker(record.data["reason"]["code"]),
             "run": None if record.data["affects"]["run"] == "none" else record.data["affects"]["run"],
             "decision": decided.get(record.id)}
            for record in records if record.kind == "blocker" and record.data["affects"]["task"] == task_id]


def workflow(repo: Path | str, records, command: Callable[[str], str] = lambda text: f"factory {text}") -> dict[str, Any]:
    """Every task of the project, grouped by requirement, with its stages, its blockers and its runs; and the agents the records name."""
    head = views.default_head(repo)
    known: dict[str, str | None] = {}                      # the merge commit of each run, asked of Git once
    waiting, steps = overview_view.waits(repo, records, command, known)
    plan_of = steps.plan_of
    abandoned = views.abandoned_tasks(records)
    run_views = views.run_views(records)
    events = activity.events(records, run_views)
    summaries = [views.run_summary(repo, view, known) for view in run_views]
    merged = {run["task"] for run in {run["task"]: run for run in summaries}.values() if run["phase"] == views.MERGED}
    repository = overview_view.repository_or_none(repo)
    of_records = {view.run: run_detail(view) for view in run_views}
    requirements, unreadable = [], []
    for requirement_id in overview_view.requirements_of(repo, head):
        try:
            chained = overview_view.chain(repo, records, requirement_id, known)
            statement = read_requirement(repo, head, requirement_id)["statement"]
        except (ArtifactError, ProjectRefused) as exc:
            unreadable.append(views.brief(f"{requirement_id} cannot be read: {exc}"))
            continue
        tasks = []
        next_of = {task["id"]: steps.of_task(task, merged) for task in chained["tasks"]}
        own = [(view, run) for view, run in zip(run_views, summaries) if view.task in next_of]
        details = activity.run_details(own, steps, next_of, repository)
        for task in chained["tasks"]:
            blockers = _blockers(records, task["id"])
            stages = stages_of({**task, "abandoned": abandoned.get(task["id"])}, chained["requirement"]["state"],
                               [entry for entry in waiting if entry["task"] == task["id"]
                                or (entry["kind"] == "approve_plan" and entry["plan"] == plan_of.get(task["id"]))], blockers, command)
            runs = [{**of_records[run["run"]], **details[run["run"]], "outcome": run["outcome"], "phase": run["phase"],
                     "implementation_commit": run["implementation_commit"], "merge_commit": run["merge_commit"],
                     "trace": [event for event in events if event["run"] == run["run"]]} for run in task["runs"]]
            tasks.append({"id": task["id"], "status": task["status"], "plan": plan_of.get(task["id"]), "next": next_of[task["id"]],
                          "last_stop": views.recorded_stop(records, task["id"]), "stages": stages, "blockers": blockers, "runs": runs})
        requirements.append({"id": requirement_id, "state": chained["requirement"]["state"], "statement": statement, "tasks": tasks})
    return {"commit": head, "stages": list(activity.STAGES), "requirements": requirements, "unreadable": unreadable,
            "agents": activity.agents(records)}
