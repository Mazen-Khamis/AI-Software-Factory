"""The memory of the factory as a graph, derived from the records and from nothing else (FR-201; ADR-0029, point 5): projects,
requirements, decisions on blockers and the findings of reviews. No model takes part and nothing is stored: the graph is made
again at every look. A lesson has no kind of its own, because the factory records it as a finding.

It is the owner's own view on this machine, as `factory portfolio` is: it holds every registered project, whatever its
confidentiality. No tool of a manager or of the assistant reads it (SR-060), and no public export holds it.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from factory import records_branch
from factory.application import agent_use, overview as overview_view, registry, views
from factory.application.context import Context, Result
from factory.status import ArtifactError, read_requirement, read_task

PROJECT, REQUIREMENT, DECISION, FINDING = KINDS = ("project", "requirement", "decision", "finding")
AT_MOST = 200                                   # nodes of one kind in one answer, the newest; projects are never left out
FRAME = ".factory/frame.yaml"


def memory(context: Context) -> Result:
    """The graph and the counts of the workspace, or of the one project the call names. No command of its own."""
    nodes, links, rows, uses, errors, folders = [], {}, [], [], [], {}
    for folder in agent_use.folders_of(context):
        try:
            made = _project(folder)
        except agent_use.UNREADABLE as exc:
            errors.append({"project": None, **agent_use.problem(folder, exc)})
            continue
        nodes += made["nodes"]
        links |= made["links"]
        errors += made["errors"]
        uses += made["uses"]
        folders[made["row"]["project"]] = folder
        rows.append(made["row"])
    more, unreadable = agent_use.on_this_machine(folders, workspace=not context.config.project_option)
    uses += more
    now = context.clock.now()
    shown, left_out = _newest(nodes)
    return Result("done", {
        "nodes": shown, "edges": _edges(shown, links), "left_out": left_out,
        "projects": [{**row, "cost": agent_use.of_the_day_and_month((use for use in uses if use.project == row["project"]), now)} for row in rows],
        "totals": {"requirements": sum(row["requirements"] for row in rows), "cost": agent_use.of_the_day_and_month(uses, now)},
        "errors": errors, "use_errors": unreadable})


def _project(folder: Path) -> dict[str, Any]:
    """The nodes of one project, each with the identifier of the requirement it concerns, and its row of counts."""
    described, head = registry.describe(folder), views.default_head(folder)
    name, changed, errors, nodes, links = described["id"], _last_changes(folder, head), [], [], {}
    records = records_branch.RecordsBranch(folder, remember_checks=True).read_records()

    def add(kind: str, ref: str, text: str, at: str | None, source: dict[str, Any], requirement: str | None = None, **more: Any) -> None:
        made = {"id": f"{name}/{ref}", "kind": kind, "project": name, "ref": ref, "text": text, "at": at, "source": source,
                "task": None, "run": None, "severity": None, "file": None, **more}
        nodes.append(made)
        links[made["id"]] = f"{name}/{requirement}" if requirement else None

    def in_file(path: str) -> dict[str, Any]:
        return {"kind": "file", "path": path, "commit": changed.get(path, (None, head))[1]}

    add(PROJECT, name, described["repository"] or name, changed.get(FRAME, (None,))[0], in_file(FRAME))
    requirements = overview_view.requirements_of(folder, head)
    for requirement in requirements:
        path = f"requirements/{requirement}.yaml"
        try:
            add(REQUIREMENT, requirement, read_requirement(folder, head, requirement)["statement"], changed.get(path, (None,))[0], in_file(path))
        except ArtifactError as exc:
            errors.append({"project": name, **agent_use.problem(folder, exc)})
    requirement_of = _requirement_of_tasks(folder, head)
    blockers = {record.id: record.data["affects"] for record in records if record.kind == "blocker"}
    for record in records:
        source, at = {"kind": "record", "path": record.path, "commit": record.commit}, record.data["created"]
        if record.kind == "decision":
            affects = blockers.get(record.data["blocker"], {"task": None, "run": None})
            run = None if affects["run"] == "none" else affects["run"]
            add(DECISION, record.id, f"{record.data['decision']}: {record.data['reason']}", at, source, requirement_of.get(affects["task"]),
                task=affects["task"], run=run)
        elif record.kind == "review":
            for number, finding in enumerate(record.data["findings"], 1):
                add(FINDING, f"{record.id}#{number}", finding["text"], at, source, requirement_of.get(record.data["task"]), task=record.data["task"],
                    run=record.data["run"], severity=finding["severity"], file=None if finding["path"] == "none" else finding["path"])
    return {"nodes": nodes, "links": links, "errors": errors, "uses": agent_use.of_records(name, records),
            "row": {"project": name, "commit": head, "requirements": len(requirements)}}


def _requirement_of_tasks(folder: Path, head: str) -> dict[str, str]:
    """The requirement of every task that can be read; what concerns another task hangs on its project."""
    found = {}
    for task in overview_view.tasks_of(folder, head):
        try:
            found[task] = read_task(folder, head, task)["requirement"]
        except ArtifactError:
            continue                            # `factory overview` names it: the light of the project is `unknown`
    return found


def _last_changes(folder: Path, head: str) -> dict[str, tuple[str, str]]:
    """When and with which commit the frame and each requirement changed last, from one look at the history."""
    said = views._git(folder, "log", "--format=%x00%ct %H", "--name-only", head, "--", FRAME, "requirements/").stdout
    changed: dict[str, tuple[str, str]] = {}
    for commit in said.split("\0")[1:]:
        first, *paths = commit.splitlines()
        seconds, name = first.split()
        at = datetime.fromtimestamp(int(seconds), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for path in filter(None, paths):
            changed.setdefault(path, (at, name))
    return changed


def _newest(nodes: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """The projects and the newest nodes of every other kind, and how many of each kind are left out."""
    kept, counts = [], Counter(node["kind"] for node in nodes)
    for kind in KINDS:
        of_kind = sorted((node for node in nodes if node["kind"] == kind), key=lambda node: node["at"] or "", reverse=True)
        kept += of_kind if kind == PROJECT else of_kind[:AT_MOST]
    return kept, {kind: max(0, counts[kind] - AT_MOST) for kind in KINDS if kind != PROJECT}


def _edges(nodes: list[dict[str, Any]], links: dict[str, str | None]) -> list[dict[str, str]]:
    """Every node but a project hangs on one other: on the requirement it concerns, if that is shown, else on its project."""
    shown = {node["id"] for node in nodes}
    edges = []
    for node in (node for node in nodes if node["kind"] != PROJECT):
        about = links[node["id"]] if links[node["id"]] in shown else None
        edges.append({"from": node["id"], "to": about or f"{node['project']}/{node['project']}", "kind": "concerns" if about else "belongs_to"})
    return edges
