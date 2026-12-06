"""The answers of the reading commands as resources of the contract `factory/command-center/0`.

Every function takes the field `data` of `factory overview --json` (and, for
the chain, of `factory chain --json`) and returns the `data` of one resource.
Values are taken over or renamed, never judged: the traffic light, the
statuses and the counts are those of the core. A field of the contract that
no command delivers is left out.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

SCHEMA = "factory/command-center/0"
ANSWERED = ("done", "nothing_to_do")           # the two outcomes that carry data
COLOUR_OF = {"blocked": "red", "attention": "yellow", "ok": "green", "unknown": "grey"}   # the contract names colours


def project_of(overview_data: dict[str, Any]) -> dict[str, Any]:
    """The project: its identifier and level from the frame, its repository, and the folder the command read."""
    frame = overview_data["frame"]
    return {"id": frame["project"], "repository": overview_data["repository"], "confidentiality": frame["confidentiality"],
            **overview_data["project"]}


def light_of(overview_data: dict[str, Any]) -> dict[str, Any]:
    """The traffic light as the core computed it, with the colour the contract names for its status."""
    light = overview_data["light"]
    return {"colour": COLOUR_OF[light["status"]], "rule": light["rule"], "text": light["text"], "records": light["records"]}


def run_row(run: dict[str, Any]) -> dict[str, str]:
    """One run in the words of the table of runs, without the columns that only GitHub knows."""
    return {"task": run["task"], "run": run["run"], "outcome": run["outcome"],
            "head": run["implementation_commit"] or "-",
            "evidence": ", ".join(f"{e['id']} {e['result']}" for e in run["evidence"]) or "-",
            "approval": ", ".join(a["id"] for a in run["approvals"]) or "-",
            "rejection": ", ".join(r["id"] for r in run["rejections"]) or "-",
            "blocker": ", ".join(f"{b['id']} {b['code']} ({b['decision'] or 'open'})" for b in run["blockers"]) or "-"}


def overview(overview_data: dict[str, Any]) -> dict[str, Any]:
    """The resource `overview` for the one project of this server."""
    waiting = len(overview_data["waiting"])
    entry = {"project": project_of(overview_data), "light": light_of(overview_data), "waiting": waiting,
             "runs": overview_data["run_counts"], "last_activity": overview_data["last_activity"],
             "summary": overview_data["summary"], "latest_completed": overview_data["latest_completed"]}
    name, activity = entry["project"]["id"], overview_data["activity"]
    return {"projects": [entry], "totals": {"projects": 1, "waiting": waiting},
            "activity": {"events": [{**event, "project": name} for event in activity["events"]], "total": activity["total"]},
            "exceptions": [{"project": name, "rule": found["rule"], "colour": COLOUR_OF[found["status"]], "text": found["text"],
                            "records": [found["record"]] if found["record"] else [], "command": found["command"]}
                           for found in overview_data["exceptions"]]}


def project(overview_data: dict[str, Any]) -> dict[str, Any]:
    """The resource `project`."""
    return {"project": project_of(overview_data), "light": light_of(overview_data), "frame": overview_data["frame"],
            "requirements": overview_data["requirements"], "runs": [run_row(run) for run in overview_data["runs"]]}


def inbox(overview_data: dict[str, Any]) -> dict[str, Any]:
    """The resource `inbox`: what waits, each item with the project it belongs to."""
    name = overview_data["frame"]["project"]
    return {"items": [{**item, "project": name} for item in overview_data["waiting"]], "count": len(overview_data["waiting"])}


def chain(overview_data: dict[str, Any], chain_data: dict[str, Any]) -> dict[str, Any]:
    """The resource `chain` from `factory chain REQ-… --json`, with the project of the overview."""
    return {"project": project_of(overview_data), "requirement": chain_data["requirement"], "commit": chain_data["commit"],
            "tasks": chain_data["tasks"]}


def graph(overview_data: dict[str, Any], graph_data: dict[str, Any]) -> dict[str, Any]:
    """The resource `graph` from `factory graph --json`, with the project of the overview."""
    return {"project": project_of(overview_data), **{key: value for key, value in graph_data.items() if key != "project"}}


def workflow(overview_data: dict[str, Any], workflow_data: dict[str, Any]) -> dict[str, Any]:
    """The resource `workflow` from `factory workflow --json`, with the project of the overview. No state is made here."""
    return {**workflow_data, "project": project_of(overview_data)}


def session(overview_data: dict[str, Any], status_data: dict[str, Any]) -> dict[str, Any]:
    """The resource `session` from `factory session status --json`: what is left of a session and the clause of its policy; never the key."""
    return {"project": project_of(overview_data), **{key: value for key, value in status_data.items() if key != "project"}}


PROJECTIONS = {"overview": overview, "project": project, "inbox": inbox}
SECOND_PROJECTIONS = {"chain": chain, "graph": graph, "workflow": workflow, "session": session}     # they take the answer of a second command
COMMAND_WORDS = {"session": ("session", "status")}         # where the words of the command are not the name of the resource


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def envelope(resource: str, answer: dict[str, Any], data: dict[str, Any] | None = None, project: str | None = None,
             commit: str | None = None) -> dict[str, Any]:
    """The envelope of the contract around the answer of a command; outcome, next and error are the command's."""
    derived = {"source": "live", "at": now()}
    if project:
        derived["commits"] = [{"project": project, "default": commit}]
    return {"schema": SCHEMA, "resource": resource, "outcome": answer["outcome"], "data": data or {},
            "next": answer["next"], "error": answer["error"], "derived": derived}


def failure(resource: str, outcome: str, code: str, text: str, next_step: dict[str, str], source: str) -> dict[str, Any]:
    """An envelope for what the server itself could not answer."""
    return {"schema": SCHEMA, "resource": resource, "outcome": outcome, "data": {}, "next": next_step,
            "error": {"code": code, "text": text}, "derived": {"source": source, "at": now()}}
