"""What every agent used, from what the factory recorded and from nothing else (FR-201, FR-203): the run records and the role runs
of each project, the runs of the General Manager, and the logs of the managers and of the assistant on this machine.

One `Use` is one run or one question. A value nobody reported is None, never zero, and a sum says how many it does not hold.
The drafting agent reports no use to the records, so its use is in no sum.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Iterable

import yaml

from factory import general_manager, local_cache, records_branch, use as use_module
from factory.application import manager_state, registry, views
from factory.application.actions import GENERAL_MANAGER, OPERATIONS_MANAGER
from factory.application.context import Context, Result
from factory.application.errors import CommandError
from factory.status import ArtifactError, read_frame

ASSISTANT, IMPLEMENTER = "assistant", "implementer"
ASSISTANT_LOG = "assistant-use.jsonl"           # as center.assistant.USE_LOG, which may import nothing from here
NOT_COUNTED = "the drafting agent reports no use, so its cost is not in the sum"
UNREADABLE = (CommandError, records_branch.RecordsInvalid, ArtifactError, ValueError, KeyError, OSError, yaml.YAMLError)


@dataclass(frozen=True)
class Use:
    """One run of an agent, or one question to it."""
    agent: str
    project: str | None                         # None for what belongs to the workspace
    at: str
    model: str
    input_tokens: int | None
    output_tokens: int | None
    cost_usd: float | None


def folders_of(context: Context) -> list[Path]:
    """The one project the call names with --project, else every registered project."""
    return [context.project] if context.config.project_option else registry.read()


def problem(folder: Path, exc: Exception) -> dict[str, str]:
    """A project, or one file of this machine, that cannot be read, as `factory portfolio` reports one."""
    return {"folder": str(folder), "code": getattr(exc, "code", "unreadable"), "text": getattr(exc, "text", None) or str(exc)}


def of_records(project: str, records: Iterable[Any]) -> list[Use]:
    """The runs of the coding agent and the role runs of one project."""
    found = []
    for record in records:
        data = record.data
        if record.kind == "run":
            provenance = data["provenance"]
            found.append(_of_run(IMPLEMENTER, project, data["created"], provenance, provenance["usage"]))
        elif record.kind == "role-run":
            found.append(_of_run(data["role"], project, data["created"], data, data["usage"]))
    return found


def _of_run(agent: str, project: str | None, at: str, models: dict[str, Any], usage: Any) -> Use:
    reported = models.get("model_reported", use_module.NOT_REPORTED)
    model = models["model_requested"] if reported == use_module.NOT_REPORTED else reported
    return Use(agent, project, at, model, _tokens(usage, "input"), _tokens(usage, "output"), use_module.estimate_of(usage))


def _tokens(usage: Any, kind: str) -> int | None:
    """The tokens of one kind: the total the run reported, else the sum over its models, else None."""
    if not isinstance(usage, dict):
        return None
    tokens, models = usage.get("tokens"), usage.get("models")
    counts = [tokens.get(kind)] if isinstance(tokens, dict) else [one.get(kind) for one in models.values()] if isinstance(models, dict) else []
    return sum(counts) if counts and all(type(count) is int for count in counts) else None


def _of_log(agent: str, project: str | None, file: Path) -> list[Use]:
    """One line per question, as `model_access.log_use` writes it; nothing where nobody asked yet."""
    lines = local_cache.read_text(file).splitlines() if file.is_file() else []
    return [Use(agent, project, entry["at"], entry["model"], entry["input_tokens"], entry["output_tokens"], manager_state.cost_of(entry))
            for entry in map(json.loads, lines)]


def _of_gm_runs() -> list[Use]:
    """The runs of `factory gm run`; one that found nothing to propose asked no model."""
    runs = general_manager.Store(general_manager.folder()).runs()
    return [_of_run(GENERAL_MANAGER, None, run["created"], run, run["usage"]) for run in runs if run["outcome"] != general_manager.NOTHING]


def on_this_machine(projects: dict[str, Path], workspace: bool) -> tuple[list[Use], list[dict[str, str]]]:
    """The use the files of this machine hold, and the files that cannot be read."""
    sources: list[tuple[Path, Callable[[], list[Use]]]] = []

    def log(agent: str, project: str | None, file: Path) -> None:
        sources.append((file, lambda: _of_log(agent, project, file)))

    for name, folder in projects.items():
        log(OPERATIONS_MANAGER, name, manager_state.of_project(folder).use_log)
        log(ASSISTANT, name, local_cache.state_folder(folder) / ASSISTANT_LOG)
    if workspace:
        log(GENERAL_MANAGER, None, manager_state.of_workspace().use_log)
        log(ASSISTANT, None, local_cache.state_folder(registry.registry_file().parent) / ASSISTANT_LOG)
        sources.append((general_manager.folder(), _of_gm_runs))
    found, errors = [], []
    for file, read in sources:
        try:
            found += read()
        except UNREADABLE as exc:
            errors.append(problem(file, exc))
    return found, errors


def summed(uses: Iterable[Use]) -> dict[str, Any]:
    """The sums over some uses. `without_…` counts those that did not report the value: the sum is then a lower bound."""
    uses = list(uses)
    costs = [use.cost_usd for use in uses if use.cost_usd is not None]
    counted = [use for use in uses if use.input_tokens is not None and use.output_tokens is not None]
    return {"runs": len(uses), "input_tokens": sum(use.input_tokens for use in counted) if counted or not uses else None,
            "output_tokens": sum(use.output_tokens for use in counted) if counted or not uses else None, "without_tokens": len(uses) - len(counted),
            "estimated_cost_usd": round(sum(costs), 6) if costs or not uses else None, "without_estimate": len(uses) - len(costs)}


def of_the_day_and_month(uses: Iterable[Use], now: datetime) -> dict[str, Any]:
    """The sums of today and of this calendar month, both in UTC."""
    uses = list(uses)
    return {"day": summed(use for use in uses if use.at.startswith(now.strftime("%Y-%m-%d"))),
            "month": summed(use for use in uses if use.at.startswith(now.strftime("%Y-%m")))}


def agent_use(context: Context) -> Result:
    """The use of every agent per model, and the coding agent each project names in its frame. No command of its own."""
    folders = folders_of(context)
    uses, errors, projects, coding_agents = [], [], {}, {}
    for folder in folders:
        try:
            frame = read_frame(folder, views.default_head(folder))
            projects[frame["project"]], coding_agents[frame["project"]] = folder, frame["agent"]
            uses += of_records(frame["project"], records_branch.RecordsBranch(folder, remember_checks=True).read_records())
        except UNREADABLE as exc:
            errors.append(problem(folder, exc))
    more, unreadable = on_this_machine(projects, workspace=not context.config.project_option)
    rows: dict[tuple[str, str], list[Use]] = {}
    for use in [*uses, *more]:
        rows.setdefault((use.agent, use.model), []).append(use)
    return Result("done", {"use": [{"agent": agent, "model": model, **summed(rows[agent, model])} for agent, model in sorted(rows)],
                           "coding_agents": coding_agents, "errors": errors + unreadable})
