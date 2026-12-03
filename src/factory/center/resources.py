"""The answers of the reading commands as resources of the contract `factory/command-center/0`.

Every function takes the field `data` of `factory <command> --json` and
returns the `data` of one resource. Fields are taken over unchanged; a field
of the contract that no command delivers is left out, never guessed.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

SCHEMA = "factory/command-center/0"
ANSWERED = ("done", "nothing_to_do")           # the two outcomes that carry data


def project_of(cli_data: dict[str, Any]) -> dict[str, str]:
    """The project as every command names it: its folder and where the folder came from."""
    return {"folder": cli_data["project"]["folder"], "source": cli_data["project"]["source"]}


def inbox(cli_data: dict[str, Any]) -> dict[str, Any]:
    """The resource `inbox` from `factory inbox --json`."""
    return {"items": cli_data["items"], "count": cli_data["count"]}


def overview(cli_data: dict[str, Any]) -> dict[str, Any]:
    """The resource `overview` for the one project of this server, from `factory inbox --json`."""
    waiting = cli_data["count"]
    return {"projects": [{"project": project_of(cli_data), "waiting": waiting}],
            "totals": {"projects": 1, "waiting": waiting}}


def project(cli_data: dict[str, Any]) -> dict[str, Any]:
    """The resource `project`, as far as a command delivers it today: the project itself."""
    return {"project": project_of(cli_data)}


def chain(cli_data: dict[str, Any]) -> dict[str, Any]:
    """The resource `chain` from `factory chain REQ-… --json`."""
    return {"project": project_of(cli_data), "requirement": cli_data["requirement"], "commit": cli_data["commit"],
            "tasks": cli_data["tasks"]}


PROJECTIONS = {"overview": overview, "project": project, "inbox": inbox, "chain": chain}


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def envelope(resource: str, answer: dict[str, Any], at: str) -> dict[str, Any]:
    """The envelope of the contract around the answer of a command; outcome, next and error are the command's."""
    answered = answer["outcome"] in ANSWERED
    return {"schema": SCHEMA, "resource": resource, "outcome": answer["outcome"],
            "data": PROJECTIONS[resource](answer["data"]) if answered else {},
            "next": answer["next"], "error": answer["error"], "derived": {"source": "live", "at": at}}


def failure(resource: str, outcome: str, code: str, text: str, next_step: dict[str, str], source: str) -> dict[str, Any]:
    """An envelope for what the server itself could not answer."""
    return {"schema": SCHEMA, "resource": resource, "outcome": outcome, "data": {}, "next": next_step,
            "error": {"code": code, "text": text}, "derived": {"source": source, "at": now()}}
