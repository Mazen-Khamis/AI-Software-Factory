"""What a manager may read (SR-060): the clones of the projects it speaks for, and of a project whose confidentiality is not
`open` its name, its state and the counts of what waits, nothing else. The frame has no field that names a provider yet
(ADR-0026, point 5), so there is no project that is not open and may send more.

The contexts made here hold no path of a key and no login of GitHub, and every reading goes through them.
"""

from __future__ import annotations

import collections
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from factory.application import drafts, overview as overview_view, read, registry, views
from factory.application.config import OPTION
from factory.application.context import Context
from factory.application.errors import CommandError, Refused, action
from factory.plan import plans_of
from factory.records_branch import RecordsInvalid
from factory.status import ArtifactError, role_refusal

UNREADABLE = (CommandError, RecordsInvalid, ArtifactError, ValueError, OSError)
NOT_OPEN = "project_not_open"


@dataclass
class Reach:
    """The open projects by their name, what is told of the others, and how many cannot be read."""
    open: dict[str, Context] = field(default_factory=dict)
    summaries: list[dict[str, Any]] = field(default_factory=list)      # of the open projects
    closed: list[dict[str, Any]] = field(default_factory=list)         # of the others: name, state and counts
    unreadable: int = 0
    folders: list[Path] = field(default_factory=list)                  # what no text may name to a provider
    _refs: dict[str, dict[str, str]] = field(default_factory=dict)

    def refs(self, project: str) -> dict[str, str]:
        """Every identifier the project holds, with its kind as a link names it: what a source may be and nothing else."""
        if project not in self._refs:
            context = self.open[project]
            found = {record.id: "run" if record.kind == "run" else "record" for record in context.read()}
            found |= {record.data["run"]: "run" for record in context.read() if record.kind == "workorder"}
            found |= dict.fromkeys(overview_view.requirements_of(context.project, context.head), "requirement")
            found |= dict.fromkeys(plans_of(context.project, context.head), "plan")
            found |= dict.fromkeys([*overview_view.tasks_of(context.project, context.head), *drafts.draft_tasks(context.project)], "task")
            self._refs[project] = found
        return self._refs[project]


def of_project(context: Context) -> Reach:
    """The one project of an Operations Manager. Raises Refused for a project that is not open: it sends nothing at all."""
    described = registry.describe(context.project)
    why = closed_because(context.project)
    if why:
        raise Refused(NOT_OPEN, f"the Operations Manager of {described['id']} does not answer: {why}; nothing was sent",
                      action("read the project in the command center, or in the terminal"))
    return Reach(open={described["id"]: reader_of(context, context.project)}, folders=[Path(described["folder"])])


def of_workspace(context: Context) -> Reach:
    """Every registered project; one that cannot be read has no level, so it is only counted."""
    reach = Reach()
    for folder in registry.read():
        reach.folders.append(folder)
        try:
            name, mine = registry.describe(folder)["id"], reader_of(context, folder)
            summary, closed = _summary(name, mine), closed_because(folder)
        except UNREADABLE:
            reach.unreadable += 1
            continue
        if closed:
            reach.closed.append(summary)
        else:
            reach.open[name] = mine
            reach.summaries.append(summary)
    return reach


def folder_named(project: str) -> Path | None:
    """The clone of a registered project; None where no project of the registry has the name."""
    return next((Path(row["folder"]) for row in registry.entries(registry.read()) if row["id"] == project), None)


def closed_because(folder: Path) -> str | None:
    return role_refusal(folder, views.default_head(folder))


def reader_of(context: Context, folder: Path) -> Context:
    """A reading call for one project, without a key and without a login."""
    made = Context(replace(context.config, project=folder, project_source=OPTION, project_option=str(folder), repo=None,
                           human_key=None, recording_key=None, gh=None), reading=True)
    made.clock = context.clock
    return made


def _summary(name: str, context: Context) -> dict[str, Any]:
    """Name, state and the counts of what waits: all that is ever told of a project that is not open."""
    data = read.overview(context).data
    return {"project": name, "state": data["light"]["status"], "waiting": dict(collections.Counter(item["kind"] for item in data["waiting"]))}
