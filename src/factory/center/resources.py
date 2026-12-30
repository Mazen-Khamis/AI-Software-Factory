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

from factory import shell

SCHEMA = "factory/command-center/0"
EVENTS_AT_MOST = 300                            # what one answer across projects carries, as `factory overview` of one project
ANSWERED = ("done", "nothing_to_do")           # the two outcomes that carry data
KNOWN_FROM_THE_START = ("phase", "plan", "attempt", "ordered", "limits", "branch", "agent_job", "not_yet", "next")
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
    """One run in the words of the table of runs, with what is known of it from its start on (issue #149); what only GitHub
    knows is not here."""
    return {"task": run["task"], "run": run["run"], "outcome": run["outcome"],
            "head": run["implementation_commit"] or "-",
            "evidence": ", ".join(f"{e['id']} {e['result']}" for e in run["evidence"]) or "-",
            "approval": ", ".join(a["id"] + (f" (grade {a['grade']})" if a.get("grade") else "") for a in run["approvals"]) or "-",
            "rejection": ", ".join(r["id"] for r in run["rejections"]) or "-",
            "blocker": ", ".join(f"{b['id']} {b['code']} ({b['decision'] or 'open'})" for b in run["blockers"]) or "-",
            **{key: run[key] for key in KNOWN_FROM_THE_START}}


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
            "requirements": overview_data["requirements"], "runs": [run_row(run) for run in overview_data["runs"]],
            "summary": _summary(overview_data)}


def _summary(overview_data: dict[str, Any]) -> dict[str, int]:
    """What was done in the project, from the counts of the core. A step of the factory is a record it wrote on its own: a work
    order, a run, an evidence or a blocker."""
    records = overview_data["summary"]["records"]
    return {"changes_merged": overview_data["run_counts"]["merged"], "changes_verified": overview_data["summary"]["evidence"]["passed"],
            "approvals": records["approval"], "rejections": records["rejection"], "blocker_decisions": records["decision"],
            "steps_by_factory": sum(records[kind] for kind in ("workorder", "run", "evidence", "blocker"))}


def inbox(overview_data: dict[str, Any]) -> dict[str, Any]:
    """The resource `inbox`: what waits, each item with the project it belongs to."""
    name = overview_data["frame"]["project"]
    return {"items": [{**item, "project": name} for item in overview_data["waiting"]], "count": len(overview_data["waiting"])}


def projects(overview_data: dict[str, Any]) -> dict[str, Any]:
    """The resource `projects` of a server that shows one project: that project, as the registry would list it (RC-012)."""
    return {"registry": None, "projects": [{"project": project_of(overview_data), "readable": True, "error": None}]}


def overview_across(answers: list[dict[str, Any]]) -> dict[str, Any]:
    """One `overview` from the overviews of several projects: the entries side by side, the totals added, the events in time order."""
    events = sorted((event for data in answers for event in data["activity"]["events"]), key=lambda event: event["at"])
    return {"projects": [entry for data in answers for entry in data["projects"]],
            "totals": {"projects": sum(data["totals"]["projects"] for data in answers),
                       "waiting": sum(data["totals"]["waiting"] for data in answers)},
            "activity": {"events": events[-EVENTS_AT_MOST:], "total": sum(data["activity"]["total"] for data in answers)},
            "exceptions": [found for data in answers for found in data["exceptions"]]}


def inbox_across(answers: list[dict[str, Any]]) -> dict[str, Any]:
    """One `inbox` from the inboxes of several projects, in the order of the registry; every item names its project."""
    items = [item for data in answers for item in data["items"]]
    return {"items": items, "count": len(items)}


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


def lifecycle(overview_data: dict[str, Any], chains_data: dict[str, Any]) -> dict[str, Any]:
    """The resource `lifecycle`: every task with its nine links as the core made them (A-4 of the proposal for vision 1.4)."""
    return {**chains_data, "project": project_of(overview_data)}


def network(overview_data: dict[str, Any], network_data: dict[str, Any]) -> dict[str, Any]:
    """The resources `network` and `network-node` as the core made them, with the project of the overview (FR-202)."""
    return {**network_data, "project": project_of(overview_data)}


SESSION_FIELDS = ("open", "session", "valid_until", "approvals_left", "ended", "plans")
POLICY_FIELDS = ("hash", "tasks", "max_hours", "max_approvals", "approves", "plans")
# The clause of the policy once more beside the session, flat, so that the page reads the bounds of a session without opening
# the policy (C.1d): null, or empty, while no session is open or the policy is not at hand.
POLICY_BESIDE = ("approves", "projects", "budget_per_plan_usd", "max_hours", "max_approvals")
NO_POLICY_BESIDE = {"count": None, "approves": [], "projects": None, "budget_per_plan_usd": None, "max_hours": None, "max_approvals": None}


def session(overview_data: dict[str, Any], status_data: dict[str, Any]) -> dict[str, Any]:
    """The resource `session` from `factory session status --json`: what is left of a session, the plans it covers and the
    clause of its policy (RC-015, proposed), with the bounds of the policy flat beside it (C.1d); never the key."""
    policy = status_data["policy"]
    beside = dict(NO_POLICY_BESIDE)
    if policy:
        beside.update({key: policy.get(key) for key in POLICY_BESIDE}, approves=list(policy["approves"]))
        if status_data["approvals_left"] is not None:
            beside["count"] = {"used": policy["max_approvals"] - status_data["approvals_left"], "max": policy["max_approvals"]}
    return {"project": project_of(overview_data), **{key: status_data[key] for key in SESSION_FIELDS},
            "policy": {key: policy[key] for key in POLICY_FIELDS} if policy else None, **beside}


def plans(overview_data: dict[str, Any], list_data: dict[str, Any]) -> dict[str, Any]:
    """The resource `plans` from `factory plan list --json`, with the project of the overview: every plan with the chain of
    attempts under each task, the grade of every approval and the budget used (IR-032, proposed). Read-only; the pause
    and resume commands come prepared as text from the core."""
    return {"project": project_of(overview_data), "plans": list_data["plans"]}


def drafts(overview_data: dict[str, Any], list_data: dict[str, Any]) -> dict[str, Any]:
    """The resource `drafts` (C.1e): every draft branch of the project with its state, as the core reads the branches."""
    return {"project": project_of(overview_data), "drafts": list_data["drafts"], "unreadable": list_data["unreadable"]}


def draft(overview_data: dict[str, Any], draft_data: dict[str, Any]) -> dict[str, Any]:
    """The resource `draft` (C.1e): one draft with its intent, the questions with the answers given and its files as text."""
    return {**draft_data, "project": project_of(overview_data)}


PROPOSAL_FIELDS = ("id", "created", "run", "project", "kind", "rank", "fact", "reason", "since", "evidence", "command", "state", "dismissed")


def proposals(list_data: dict[str, Any]) -> dict[str, Any]:
    """The resource `proposals` from `factory gm proposals --json` (RC-017, IR-034, proposed): the General Manager's proposals across
    the registered projects, ranked, each with its fact, reason, links and the command the core prepared; never approval evidence.
    Read-only: the page shows the commands as text, dismissing included."""
    return {"proposals": [{**{key: one[key] for key in PROPOSAL_FIELDS if key in one}, "origin": "general-manager", "is_approval_evidence": False}
                          for one in list_data["proposals"]],
            "last_run": list_data["last_run"]}


PROJECTIONS = {"overview": overview, "project": project, "inbox": inbox, "projects": projects}
ACROSS = {"overview": overview_across, "inbox": inbox_across}      # the resources a registry of projects answers as one (IR-030)
SECOND_PROJECTIONS = {"chain": chain, "graph": graph, "workflow": workflow, "session": session, "plans": plans,   # they take
                      "drafts": drafts, "draft": draft, "lifecycle": lifecycle,                                                     # a second answer
                      "network": network, "network-node": network}
COMMAND_WORDS = {"session": ("session", "status"), "plans": ("plan", "list")}      # where the words of the command are not the name of the resource


# The transport status of an outcome (contract.md, section 8); 202 belongs to no outcome: it says the core is still at work (jobs.py)
HTTP_STATUS = {"done": 200, "nothing_to_do": 200, "usage": 400, "refused": 409, "environment": 503, "platform": 502,
               "interrupted": 503}


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def envelope(resource: str, answer: dict[str, Any], data: dict[str, Any] | None = None, project: str | None = None,
             commit: str | None = None) -> dict[str, Any]:
    """The envelope of the contract around the answer of a command; outcome, next and error are the command's."""
    derived = {"source": "live", "at": now()}
    if project:
        derived["commits"] = [{"project": project, "default": commit}]
    return {"schema": SCHEMA, "resource": resource, "outcome": answer["outcome"], "data": shell.with_powershell(data or {}),
            "next": shell.with_powershell(answer["next"]), "error": answer["error"], "derived": derived}


def failure(resource: str, outcome: str, code: str, text: str, next_step: dict[str, str], source: str) -> dict[str, Any]:
    """An envelope for what the server itself could not answer."""
    return {"schema": SCHEMA, "resource": resource, "outcome": outcome, "data": {}, "next": shell.with_powershell(next_step),
            "error": {"code": code, "text": text}, "derived": {"source": source, "at": now()}}
