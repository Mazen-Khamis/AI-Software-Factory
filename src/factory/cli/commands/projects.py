"""The registry of the projects of the human: `factory projects add`, `list` and `remove` (RC-012). Each calls
`factory.application.projects`."""

from __future__ import annotations

from factory.application import projects as registering, registry
from factory.cli.commands._shared import Result, Session


def projects_add(session: Session, args) -> Result:
    """Register a local clone as a project of the human (FR-177). Reads the clone only; nothing on GitHub is asked."""
    return registering.projects_add(session, args.folder)


def projects_list(session: Session, args) -> Result:
    """Every registered project with what its clone says now (FR-177)."""
    result = registering.projects_list(session)
    session.out.table(("project", "folder", "repository", "confidentiality", "clone"),
                      [(row["id"] or "-", row["folder"], row["repository"] or "-", row["confidentiality"] or "-",
                        "readable" if row["readable"] else f"cannot be read: {row['error']}") for row in result.data["projects"]],
                      empty=f"no project is registered in {registry.registry_file()}")
    return result


def projects_remove(session: Session, args) -> Result:
    """Forget a registered project, named by its identifier or its folder; nothing on disk or on GitHub is deleted (FR-177)."""
    return registering.projects_remove(session, args.project)
