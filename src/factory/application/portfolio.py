"""The portfolio: every registered project in one answer, from the local clones only (FR-178; RC-012).

Nothing here calls GitHub. A project whose clone cannot be read is reported
under `errors`, and the others answer. The traffic light, what waits and the
activity of a project come from the views of `factory overview` and `factory
inbox`; the last results of `factory doctor` and `factory init` are what those
commands stored in the state of the human, with their time.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from factory import local_cache, records_branch, shell, session as session_module
from factory.application import overview as overview_view, registry, views
from factory.application.activity import EVENTS_AT_MOST
from factory.application.errors import CommandError
from factory.status import ArtifactError

SETUP_COMMANDS = ("doctor", "init")           # the commands that store their last result for the portfolio
NO_SESSION = {"open": False, "session": None, "valid_until": None, "approvals_left": None, "problem": None}


def command_of(folder: Path) -> Callable[[str], str]:
    """The text of a command of `factory` for a project named by its folder, as the human types it."""
    return lambda text: shell.line(f"factory {text} --project", str(folder))


def store_result(repo_dir: Path | str, name: str, result: str, at: str, **more: Any) -> None:
    """What `factory doctor` or `factory init` found, with the time it looked, for the portfolio (FR-178)."""
    local_cache.store(repo_dir, name, {"result": result, "at": at, **more})


def session_state(repo_dir: Path | str, records: list, now: int) -> dict[str, Any]:
    """Whether a session is open and what is left of it; nothing of its key. A key without a grant is a problem, not a stop."""
    try:
        opened = session_module.find_open(repo_dir, records)
    except session_module.SessionRefused as exc:
        return {**NO_SESSION, "problem": str(exc)}
    if opened is None:
        return dict(NO_SESSION)
    return {**NO_SESSION, "open": not opened.over(records, now), "session": opened.id,
            "valid_until": opened.grant.data["valid_until"],
            "approvals_left": max(0, opened.max_approvals - len(opened.decisions(records)))}


def _view(folder: Path, records: list, code: str) -> dict[str, Any]:
    """The overview of one project, kept in its state folder under everything it was derived from (FR-148)."""
    key = local_cache.digest(views.snapshot(folder), code)
    kept = local_cache.load(folder, "portfolio").get(key)
    if kept is None:
        kept = overview_view.overview(folder, records, command_of(folder))
        local_cache.store(folder, "portfolio", {key: kept})
    return kept


def entry(folder: Path, now: int, code: str) -> dict[str, Any]:
    """One readable project as the portfolio shows it. Raises what reading the clone raises."""
    described = registry.describe(folder)
    records = records_branch.RecordsBranch(folder, remember_checks=True).read_records()
    view = _view(folder, records, code)
    light = {name: view["light"][name] for name in ("status", "rule", "text")}
    return {"project": described, "commit": view["commit"], "light": light, "waiting": view["waiting"],
            "blockers": [item for item in view["waiting"] if item["kind"] == "blocker"],
            "runs": view["run_counts"], "last_activity": view["last_activity"],
            "session": session_state(folder, records, now),
            "setup": {name: local_cache.load(folder, name) or None for name in SETUP_COMMANDS},
            "activity": view["activity"]}


def _problem(folder: Path, exc: Exception) -> dict[str, str]:
    if isinstance(exc, CommandError):
        return {"folder": str(folder), "code": exc.code, "text": exc.text}
    return {"folder": str(folder), "code": "project_unreadable", "text": str(exc)}


def read(folders: list[Path], now: int, code: str) -> dict[str, Any]:
    """The portfolio of the registered folders: the projects that can be read, the others as errors, one inbox (FR-178)."""
    projects, errors = [], []
    for folder in folders:
        try:
            projects.append(entry(folder, now, code))
        except (CommandError, records_branch.RecordsInvalid, ArtifactError, ValueError, OSError) as exc:
            errors.append(_problem(folder, exc))
    events = sorted((dict(event, project=project["project"]["id"]) for project in projects
                     for event in project.pop("activity")["events"]), key=lambda event: event["at"])
    inbox = [dict(item, project=project["project"]["id"]) for project in projects for item in project["waiting"]]
    by_status = {status: sum(project["light"]["status"] == status for project in projects)
                 for status in ("blocked", "attention", "ok", "unknown")}
    return {"registry": str(registry.registry_file()), "projects": projects, "errors": errors, "inbox": inbox,
            "totals": {"projects": len(folders), "readable": len(projects), "waiting": len(inbox),
                       "blockers": sum(len(project["blockers"]) for project in projects), "by_status": by_status},
            "activity": {"events": events[-EVENTS_AT_MOST:], "total": len(events)}}
