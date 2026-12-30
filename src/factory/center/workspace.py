"""The memory graph and the agent registry of the command center (FR-201, FR-203): what the core delivers, and for every part
whether it has a value (FR-161). Read only, and never part of a public export.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from factory.application import agent_use, parts
from factory.center import agent_registry, resources

RESOURCES = ("memory", "agent-registry")
Run = Callable[..., dict[str, Any]]


def answer(run: Run, resource: str, folder: Path | None = None) -> dict[str, Any]:
    """The resource for every registered project, or for the one project of `folder`."""
    return {"memory": _memory, "agent-registry": _agents}[resource](run, folder)


def _memory(run: Run, folder: Path | None) -> dict[str, Any]:
    found = run(folder, "memory")
    if found["outcome"] not in resources.ANSWERED:
        return resources.envelope("memory", found)
    data = found["data"]
    rows = [{key: value for key, value in row.items() if key != "commit"} for row in data["projects"]]
    made = resources.envelope("memory", found, {**{key: data[key] for key in ("nodes", "edges", "left_out", "totals", "errors")}, "projects": rows,
                                                "parts": _parts_of_memory(data)})
    made["derived"]["commits"] = [{"project": row["project"], "default": row["commit"]} for row in data["projects"]]
    return made


def _parts_of_memory(data: dict[str, Any]) -> dict[str, parts.Part]:
    """An unreadable project is missing from every part; an unreadable requirement from the requirements alone."""
    kinds = {node["kind"] for node in data["nodes"]}
    projects = [f"{error['folder']}: {error['text']}" for error in data["errors"] if error["project"] is None]
    texts = [error["text"] for error in data["errors"] if error["project"] is not None]
    use = [f"{error['folder']}: {error['text']}" for error in data["use_errors"]]
    cost = parts.part_of(data["projects"], "no project is registered", projects + use)
    return {"projects": parts.part_of("project" in kinds, "no project is registered yet", projects),
            "requirements": parts.part_of("requirement" in kinds, "no project has a requirement yet", projects + texts),
            "decisions": parts.part_of("decision" in kinds, "no decision on a blocker is recorded yet", projects),
            "findings": parts.part_of("finding" in kinds, "no review has recorded a finding yet", projects),
            "cost": {**cost, "reason": "; ".join(filter(None, (cost["reason"], agent_use.NOT_COUNTED)))} if cost["state"] == parts.AVAILABLE else cost}


def _agents(run: Run, folder: Path | None) -> dict[str, Any]:
    found, used = run(folder, "roles"), run(folder, "agent-use")
    if found["outcome"] not in resources.ANSWERED:
        return resources.envelope("agent-registry", found)
    if used["outcome"] not in resources.ANSWERED:                # the registry of projects cannot be read: the agents still show
        used = {"data": {"use": [], "coding_agents": {}, "errors": [{"folder": "the registry of projects", "text": used["error"]["text"]}]}}
    made = resources.envelope("agent-registry", {**found, "next": None}, agent_registry.data(found["data"]["roles"], used["data"]))
    made["derived"]["commits"] = []
    return made
