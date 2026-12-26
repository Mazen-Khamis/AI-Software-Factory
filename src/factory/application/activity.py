"""What the records of a project say happened: one event per record, and the sums over them (FR-149, proposed with RC-007).

Nothing here judges. An event is a record with its time and with the task,
the run and the stage of the work it belongs to; a sum counts records. The
functions take the run views of `views.run_views`, so that a record is put to
its run in one place only.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from factory import use as use_module
from factory.application import next_steps, views
from factory.task_branch import branch_name
from factory.verification import VERIFICATION_BLOCKERS

# The stages of the work on a task, in their order (command-line.md, section 4.3).
STAGES = ("requirement", "task_and_tests", "approval_of_states", "agent_run", "verification", "change_approval", "merge")
EVENTS_AT_MOST = 300                           # what one answer carries; `total` says how many there are
RESULTS = ("passed", "failed", "not executable")
RECORD_KINDS = ("approval", "rejection", "decision", "evidence", "workorder", "run", "blocker")   # the sums of `summary`
_TIME = "%Y-%m-%dT%H:%M:%SZ"


def seconds_between(started: str, ended: str) -> int | None:
    """The whole seconds from one time of a record to another; None if one of them is no time (`not started`)."""
    try:
        return int((datetime.strptime(ended, _TIME) - datetime.strptime(started, _TIME)).total_seconds())
    except ValueError:
        return None


def link_to(repository: str | None, url: Any) -> str | None:
    """The address if a page may link it: a page of this project on GitHub, and nothing else that a record or an answer names."""
    ours = f"https://github.com/{repository}/".lower()
    return url if repository and isinstance(url, str) and url.lower().startswith(ours) else None


def agent_job(view: views.RunView, repository: str | None) -> dict[str, Any]:
    """The job of the coding agent on GitHub, as far as the records know it (issue #149, W5): how it ended and its address,
    from the run record. While the run is open no record says whether the job is queued or runs."""
    if view.record is None:
        return {"state": "unknown", "since": None, "url": None, "text": "no record says where the job is while the run is open"}
    record = view.record.data
    named = record["provenance"].get("platform_run")
    return {"state": "finished" if record["outcome"] == "completed" else "failed", "since": record["ended"],
            "url": link_to(repository, named.get("url") if isinstance(named, dict) else None), "text": record["reason"]["text"]}


def not_yet(phase: str) -> dict[str, str]:
    """Why a run in this phase has no change, no evidence or no approval yet, for the fields that are still empty."""
    head = "the agent has not handed over a change yet" if phase == views.AGENT else "the run ended without a change"
    if phase == views.AGENT:
        return {"head": head, "evidence": "follows the change of the agent", "approval": "follows a passed verification"}
    if phase == views.VERIFICATION:
        return {"evidence": "the verification has not ended yet", "approval": "follows a passed verification"}
    if phase == views.REVIEW:
        return {"approval": "waits for the owner"}
    return {"head": head, "evidence": "no verification is recorded", "approval": "nobody approved the change"}


def run_details(runs: list[tuple[views.RunView, dict[str, Any]]], steps: next_steps.Steps,
                next_of: dict[str, dict[str, Any]], repository: str | None) -> dict[str, dict[str, Any]]:
    """By run, what is known of it from its start on (W4): its plan, attempt, limits and branch, its job and its next step.
    `runs` are the views with their summaries; `next_of` holds the next step of every task that can be read."""
    latest = {view.task: view.run for view, _ in runs}
    made = {}
    for view, run in runs:
        order = view.order.data
        of_task = next_of.get(view.task) or next_steps.step(next_steps.NOTHING_LEFT, "the task cannot be read from the default branch")
        made[view.run] = {"plan": steps.plan_of.get(view.task), "attempt": order.get("attempt", 1), "ordered": order["created"],
                          "limits": order["limits"], "branch": branch_name(order), "agent_job": agent_job(view, repository),
                          "not_yet": not_yet(run["phase"]), "next": steps.of_run(run, latest[view.task], of_task)}
    return made


def stage_of_blocker(code: str) -> str:
    """The stage a blocker stops: the verification, the merge, or the run of the agent."""
    if code in VERIFICATION_BLOCKERS:
        return "verification"
    return "merge" if code == "base_moved" else "agent_run"


def _places(records, run_views) -> dict[str, tuple]:
    """Per record: the task, the run, the stage and the words for it."""
    places: dict[str, tuple] = {}
    for view in run_views:
        places[view.order.id] = (view.task, view.run, "agent_run", "work order")
        if view.record is not None:
            places[view.record.id] = (view.task, view.run, "agent_run", f"run {view.record.data['outcome']}")
        for evidence in view.evidence:
            places[evidence.id] = (view.task, view.run, "verification", f"verification {evidence.data['result']}")
        for approval in view.approvals:
            places[approval.id] = (view.task, view.run, "change_approval", "approval of the change")
        for rejection in view.rejections:
            places[rejection.id] = (view.task, view.run, "change_approval", "rejection of the change")
    for record in records:                                 # what belongs to a task and to no run
        if record.kind == "blocker":
            code, affects = record.data["reason"]["code"], record.data["affects"]
            run = None if affects["run"] == "none" else affects["run"]
            places[record.id] = (affects["task"], run, stage_of_blocker(code), f"blocker {code}")
        elif record.kind == "approval" and record.id not in places:
            covers = record.data["covers"]
            task = next((cover.get("ref") for cover in covers if cover.get("kind") == "task"), None)
            of_change = covers[0].get("kind") == "change"
            places[record.id] = (task, None, "change_approval" if of_change else "approval_of_states",
                                 "approval of the change" if of_change else "approval of the states")
        elif record.kind == "rejection" and record.id not in places:
            places[record.id] = (None, None, "change_approval", "rejection of the change")
        elif record.kind == "grant":                       # a session serves the approval of changes (RC-005)
            places[record.id] = (None, None, "change_approval", "session opened")
        elif record.kind == "session-end":
            places[record.id] = (None, None, "change_approval", "session ended")
        elif record.kind == "plan-control":                # a pause stops starts and merges (RC-015, proposed)
            places[record.id] = (None, None, "merge", f"plan {record.data['action']}d")
        elif record.kind == "stop":                        # why a plan or a run stopped (ADR-0024, proposed)
            places[record.id] = (record.data.get("task"), None, "agent_run", f"stopped: {record.data['code']}")
        elif record.kind == "role-run":                    # a reviewing role on the change of a run (RC-016, proposed)
            places[record.id] = (record.data["task"], record.data["run"], "change_approval", f"role run {record.data['role']} {record.data['outcome']}")
        elif record.kind == "review":
            places[record.id] = (record.data["task"], record.data["run"], "change_approval", f"review of the {record.data['role']}: {record.data['verdict']}")
    for record in records:
        if record.kind == "decision":
            task, run, stage, _ = places.get(record.data["blocker"], (None, None, None, None))
            places[record.id] = (task, run, stage, f"decision {record.data['decision']}")
    return places


def events(records, run_views) -> list[dict[str, Any]]:
    """Every record as one event, in the order of the records branch, which is the order they were written in."""
    places = _places(records, run_views)
    return [dict(zip(("task", "run", "stage", "text"), places[record.id]), record=record.id, kind=record.kind,
                 at=record.data["created"]) for record in records]


def summary(records, waiting: list[dict[str, Any]]) -> dict[str, Any]:
    """The sums a person asks for first: what waits for a decision, how the verifications ended, what was used."""
    results = [record.data["result"] for record in records if record.kind == "evidence"]
    kinds = [record.kind for record in records]
    lasted = [seconds for record in records if record.kind == "run"
              and (seconds := seconds_between(record.data["started"], record.data["ended"])) is not None]
    return {"decisions_waiting": sum(item["kind"] != "open_run" for item in waiting),
            "evidence": {result: results.count(result) for result in RESULTS},
            "records": {kind: kinds.count(kind) for kind in RECORD_KINDS},
            "run_seconds": {"runs": len(lasted), "total": sum(lasted), "shortest": min(lasted, default=None),
                            "longest": max(lasted, default=None)},
            "use": use_module.totals(records)}


def agents(records) -> list[dict[str, Any]]:
    """The agents the records name and no others: the coding agent of each run record, the verification of each evidence record.

    A run that has no run record yet has no recorded agent and is counted for none.
    """
    made: dict[tuple, dict[str, Any]] = {}

    def entry(role: str, name: str, version: str | None) -> dict[str, Any]:
        return made.setdefault((role, name, version), {
            "id": f"{name} {version}" if version else name, "role": role, "name": name, "version": version, "models": [],
            "runs": [], "evidence": [], "outcomes": {}, "duration_seconds": None})

    for record in records:
        if record.kind == "run":
            provenance = record.data["provenance"]
            named = provenance.get("agent") or provenance["adapter"]          # the form before work package 11 names the adapter only
            agent = entry("coding agent", named["name"], named["version"])
            agent["runs"].append(record.id)
            agent["models"] = sorted({*agent["models"], provenance["model_reported"]})
            agent["outcomes"][record.data["outcome"]] = agent["outcomes"].get(record.data["outcome"], 0) + 1
            seconds = seconds_between(record.data["started"], record.data["ended"])
            if seconds is not None:
                agent["duration_seconds"] = (agent["duration_seconds"] or 0) + seconds
        elif record.kind == "evidence":
            # the definition is `file@commit`; the file names the verification, the commit is in each evidence record
            agent = entry("verification", record.data["verification"]["definition"].split("@")[0], None)
            agent["evidence"].append(record.id)
            agent["outcomes"][record.data["result"]] = agent["outcomes"].get(record.data["result"], 0) + 1
    return list(made.values())


def latest_completed(records, runs: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The latest run whose change is merged, with what proves it; None if no change is merged yet."""
    merged = [run for run in runs if run["merge_commit"]]
    if not merged:
        return None
    run = merged[-1]
    usage = next(record.data["provenance"]["usage"] for record in records if record.kind == "run" and record.id == run["run"])
    return {"task": run["task"], "run": run["run"], "merge_commit": run["merge_commit"],
            "evidence": [evidence["id"] for evidence in run["evidence"] if evidence["result"] == "passed"],
            "approvals": [approval["id"] for approval in run["approvals"]],
            "estimated_cost_usd": use_module.estimate_of(usage)}
