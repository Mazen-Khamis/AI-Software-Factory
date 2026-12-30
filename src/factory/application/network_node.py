"""What one node of the engineering network holds, for the inspector (FR-202): the text and the criteria of a requirement,
the task and its plan, the commits and files of a change with the address of its diff, the tests with their results, the
evidence with its run and the review with its findings.

Every reader below takes the `Project` and the `ref` of a node and returns the content and its parts (FR-161). It reads that
one node, with a handful of processes of Git at most. Long texts and lists are cut, and `cut` says by how much. Text of a
record or a file is data: it is delivered as it is written.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from factory import code_graph, plan as plan_module
from factory.application import activity, changed_files, overview as overview_view, parts, views, workflow
from factory.application.network import approval_of
from factory.records_branch import Record, role_of
from factory.status import ArtifactError, ProjectRefused, _state, current_states, derived_status, read_requirement, read_task

TEXT_AT_MOST, ROWS_AT_MOST = 20_000, 200                               # characters of a text, rows of a list
PULL_REQUEST = re.compile(r"Merge pull request #(\d+)")                # how GitHub begins the subject of a merge commit
NO_REPOSITORY = "the clone names no repository on GitHub, so there is no address"

Content = tuple[dict[str, Any], dict[str, parts.Part]]


@dataclass
class Project:
    """What the readers read from. `graph` is the graph of the code, None if its file was refused with the reason `refused`."""
    repo: Path | str
    records: list[Record]
    head: str
    repository: str | None
    graph: dict[str, Any] | None
    refused: str | None = None
    cut: dict[str, int] = field(default_factory=dict)                  # by field, the characters or rows left out

    def text(self, name: str, text: str) -> str:
        return self._shorter(name, text, TEXT_AT_MOST)

    def rows(self, name: str, rows: list) -> list:
        return self._shorter(name, rows, ROWS_AT_MOST)

    def _shorter(self, name: str, value, most: int):
        if len(value) > most:
            self.cut[name] = len(value) - most
        return value[:most]

    def record(self, identifier: str) -> Record:
        return next(record for record in self.records if record.id == identifier)

    def runs(self) -> list[views.RunView]:
        return views.run_views(self.records)

    def approval(self, kind: str, ref: str, path: str) -> dict[str, Any]:
        found = approval_of(self.records, kind, ref, _state(self.repo, self.head, [path]))
        return {"state": found["state"], **_signed(found["record"])}


def content(project: Project, node: dict[str, Any]) -> dict[str, Any]:
    """The node with its content, the state of each part and what was cut."""
    held, found = READERS[node["kind"]](project, node["ref"])
    return {"node": node, "content": {"kind": node["kind"], **held}, "parts": found, "cut": project.cut}


def _signed(record: Record | None) -> dict[str, Any]:
    """Who signed an approval and when; every field None without one."""
    return {"record": record and record.id, "signed_by": record and role_of(record.data["by"]), "at": record and record.data["created"]}


def _approved(approval: dict[str, Any]) -> parts.Part:
    return parts.part_of(approval["record"], "an earlier state was approved, the current one is not" if approval["state"] == "stale"
                         else "no approval covers it yet")


def _requirement(project: Project, ref: str) -> Content:
    path = f"requirements/{ref}.yaml"
    held, approval = read_requirement(project.repo, project.head, ref), project.approval("requirement", ref, path)
    return ({"statement": project.text("statement", held["statement"]), "acceptance_criteria": project.rows("acceptance_criteria", held["acceptance_criteria"]),
             "approval": approval, "path": path, "url": _file_address(project, path)}, {"text": parts.available(), "approval": _approved(approval)})


def _task(project: Project, ref: str) -> Content:
    path = f"tasks/{ref}.yaml"
    held, approval = read_task(project.repo, project.head, ref), project.approval("task", ref, path)
    planned = _planned(project, ref)
    return ({"requirement": held["requirement"], "instruction": project.text("instruction", held["instruction"]),
             **{name: project.rows(name, held[name]) for name in ("acceptance_tests", "test_support", "allowed_paths")},
             "limits": held["limits"], "model": held["model"], "approval": approval, "plan": planned, "path": path, "url": _file_address(project, path)},
            {"text": parts.available(), "approval": _approved(approval), "plan": parts.part_of(planned, "the task belongs to no plan")})


def _planned(project: Project, task: str) -> dict[str, Any] | None:
    """The plan of the task with what it says about the task; None without one."""
    for plan_id in plan_module.plans_of(project.repo, project.head):
        try:
            plan = plan_module.read_plan(project.repo, project.head, plan_id)
        except ArtifactError:
            continue                                                   # the part `plan` of the network names it
        for entry in plan["tasks"]:
            if entry["id"] == task:
                return {"id": plan_id, "goal": project.text("goal", plan["goal"]), "purpose": entry["purpose"], "after": list(entry.get("after", []))}
    return None


def _plan(project: Project, ref: str) -> Content:
    path = plan_module.plan_path(ref)
    plan, approval = plan_module.read_plan(project.repo, project.head, ref), project.approval("plan", ref, path)
    tasks = [{"id": entry["id"], "purpose": entry["purpose"], "after": list(entry.get("after", [])),
              "status": _status(project, entry["id"])} for entry in project.rows("tasks", plan["tasks"])]
    team = [{"role": entry["role"], "specialisation": entry.get("specialisation"), "reason": entry["reason"]} for entry in plan.get("team", [])]
    return ({"goal": project.text("goal", plan["goal"]), "intent": plan["intent"], "tasks": tasks, "attempts_max": plan["attempts"]["max"],
             "budget": plan["budget"], "used": plan_module.used_budget(project.records, ref), "team": team, "approval": approval, "path": path,
             "url": _file_address(project, path)},
            {"text": parts.available(), "approval": _approved(approval), "team": parts.part_of(team, "the plan names no team")})


def _status(project: Project, task: str) -> str | None:
    """The derived status of a task; None if it cannot be derived, which the part `task` of the network explains."""
    try:
        return derived_status(project.records, project.repo, project.head, task).status
    except (ArtifactError, ProjectRefused):
        return None


def _change(project: Project, ref: str) -> Content:
    view = next(view for view in reversed(project.runs()) if view.head == ref)
    base = view.order.data["base_commit"]
    commits, files = changed_files.commits_of(project.repo, base, ref), changed_files.files_of(project.repo, base, ref)
    address = changed_files.address(project.repository, "compare", f"{base}...{ref}")
    absent = ["this clone does not hold the commits of the change"]
    return ({"commit": ref, "base_commit": base, "task": view.task, "run": view.run, "merge_commit": views.merge_commit(project.repo, view),
             "commits": [{**one, "url": _commit_address(project, one["commit"])} for one in project.rows("commits", commits or [])],
             "files": project.rows("files", files or []), "diff_url": address},
            {"commits": parts.part_of(commits, "the change holds no commit of its own", absent if commits is None else None),
             "files": parts.part_of(files, "the change touches no file", absent if files is None else None),
             "diff": parts.available() if address else parts.unavailable(NO_REPOSITORY),
             "diff_text": parts.unavailable("planned: the core does not deliver the lines of a diff yet; the address of the diff shows them on GitHub")})


def _file(project: Project, ref: str) -> Content:
    runs = {view.head: view for view in project.runs() if view.head}
    touched = changed_files.files_of_changes(project.repo, [(view.order.data["base_commit"], head) for head, view in runs.items()])
    changes = [{"commit": head, "task": runs[head].task, "run": runs[head].run, "at": runs[head].record.data["ended"], "url": _commit_address(project, head)}
               for (_, head), paths in reversed(touched.items()) if ref in paths]
    here = changed_files.text_of(project.repo, project.head, ref) is not None
    nodes = project.graph["nodes"] if project.graph else []
    symbols = [{"label": node["label"], "kind": node["kind"]} for node in nodes
               if node["file"] and code_graph.in_project(node["file"], Path(project.repo).resolve()) == ref]
    return ({"path": ref, "on_default_branch": here, "changes": project.rows("changes", changes), "symbols": project.rows("symbols", symbols),
             "url": _file_address(project, ref) if here else None},
            {"changes": parts.available(), "code_graph": parts.unavailable(project.refused) if project.refused
             else parts.part_of(symbols, "the graph of the code names nothing in this file, or no graph was made")})


def _test(project: Project, ref: str) -> Content:
    text = changed_files.text_of(project.repo, project.head, ref)
    states = _states_of_tests(project, ref)
    results = [{"evidence": record.id, "task": record.data["task"], "run": record.data["agent_run"], "result": record.data["result"], "at": record.data["created"],
                "of_current_tests": record.data["test_state"] == states[record.data["task"]]}
               for record in reversed(project.records) if record.kind == "evidence" and record.data["task"] in states]
    return ({"path": ref, "tasks": list(states), "text": project.text("text", text or ""), "results": project.rows("results", results),
             "url": _file_address(project, ref) if text is not None else None},
            {"text": parts.available() if text is not None else parts.unavailable("the file is not on the default branch"),
             "results": parts.part_of(results, "no verification has run it yet"),
             "single_results": parts.unavailable("planned: a verification records one result for all tests of a task, and the names of those that failed")})


def _states_of_tests(project: Project, test: str) -> dict[str, str | None]:
    """The tasks that name the test, each with the current state of its tests; None where a file of them is missing."""
    found: dict[str, str | None] = {}
    for task in overview_view.tasks_of(project.repo, project.head):
        try:
            if test in read_task(project.repo, project.head, task)["acceptance_tests"]:
                found[task] = None
                found[task] = current_states(project.repo, project.head, task).tests
        except ArtifactError:
            continue                                                   # the part `task` of the network names it
    return found


def _run(project: Project, ref: str) -> Content:
    view = next(view for view in project.runs() if view.run == ref)
    order, detail = view.order.data, workflow.run_detail(view)
    summary = views.run_summary(project.repo, view)
    blockers = [{"record": blocker.id, "code": blocker.data["reason"]["code"], "text": blocker.data["reason"]["text"],
                 "decision": decision and decision.data["decision"]} for blocker, decision in view.blockers]
    return ({**{key: value for key, value in detail.items() if key != "run"}, "task": view.task, "phase": summary["phase"], "outcome": summary["outcome"],
             "attempt": order.get("attempt", 1), "after": order.get("after"), "follows_review": order.get("review"), "ordered": order["created"],
             "instruction": project.text("instruction", order["instruction"]), "base_commit": order["base_commit"], "commit": view.head,
             "job_url": activity.agent_job(view, project.repository)["url"], "evidence": [record.id for record in view.evidence], "blockers": blockers},
            {"order": parts.available(), "record": parts.part_of(view.record, "the run is open: it has no run record yet"),
             "evidence": parts.part_of(view.evidence, "no verification of the run is recorded yet"),
             "blockers": parts.part_of(blockers, "nothing stopped the run")})


def _evidence(project: Project, ref: str) -> Content:
    record = project.record(ref)
    data, result = record.data, plan_module.result_of(project.repo, record)
    verification = data["verification"]
    return ({"task": data["task"], "run": data["agent_run"], "result": data["result"], "at": data["created"], "commit": data["implementation_commit"],
             "base_commit": data["base_commit"], "test_state": data["test_state"], "definition": verification["definition"],
             "environment": verification["environment"], "attested": data["attestation"]["verified"],
             "verification_url": activity.link_to(project.repository, verification["run"]["url"]), "pull_request": result.get("pull_request"),
             "tests": result.get("tests"), "failed_tests": result.get("failed_tests", [])},
            {"record": parts.available(),
             "tests": parts.available() if "tests" in result else parts.unavailable("the result file of the evidence cannot be read")})


def _review(project: Project, ref: str) -> Content:
    data = project.record(ref).data
    role_run = next((record.data for record in project.records if record.id == data["role_run"]), None)
    return ({"task": data["task"], "run": data["run"], "evidence": data["evidence"], "commit": data["head"], "role": data["role"], "verdict": data["verdict"],
             "at": data["created"], "findings": project.rows("findings", data["findings"]), "role_run": data["role_run"],
             "model": role_run and role_run["model_reported"]},
            {"findings": parts.part_of(data["findings"], "the review has no finding"),
             "role_run": parts.available() if role_run else parts.unavailable(f"the records do not hold {data['role_run']}")})


def _decision(project: Project, ref: str) -> Content:
    record = project.record(ref)
    data, cover = record.data, record.data["covers"][0]
    criteria = [{"id": name, "text": text} for name, text in data.get("criteria", {}).items()]
    return ({"task": cover["ref"], "commit": cover["commit"], "evidence": cover.get("evidence"), "decision": "approved" if record.kind == "approval" else "rejected",
             **_signed(record), "grade": data.get("grade"), "criteria": criteria, "reason": project.text("reason", data.get("reason") or data.get("note") or "") or None},
            {"record": parts.available(), "criteria": parts.part_of(criteria, "a person decided: no criterion of a plan was applied")})


def _merge(project: Project, ref: str) -> Content:
    known: dict = {}
    runs = [view for view in project.runs() if views.merge_commit(project.repo, view, known=known) == ref]
    commit = changed_files.commit_of(project.repo, ref)
    number = PULL_REQUEST.match(commit["subject"]) if commit else None
    return ({"commit": ref, "at": commit and commit["at"], "subject": commit and commit["subject"], "changes": [view.head for view in runs],
             "runs": [view.run for view in runs], "tasks": list(dict.fromkeys(view.task for view in runs)), "pull_request": int(number[1]) if number else None,
             "url": _commit_address(project, ref)},
            {"commit": parts.available() if commit else parts.unavailable("this clone does not hold the commit"),
             "pull_request": parts.part_of(number, "the subject of the merge commit names no pull request")})


def _file_address(project: Project, path: str) -> str | None:
    return changed_files.address(project.repository, "blob", project.head, path)


def _commit_address(project: Project, commit: str) -> str | None:
    return changed_files.address(project.repository, "commit", commit)


READERS = {"requirement": _requirement, "task": _task, "plan": _plan, "change": _change, "file": _file, "test": _test, "run": _run,
           "evidence": _evidence, "review": _review, "decision": _decision, "merge": _merge}
