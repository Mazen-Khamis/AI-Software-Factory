"""The registry of projects: `factory projects add`, `list` and `remove`."""

from __future__ import annotations

from pathlib import Path

from factory import session as session_module
from factory.application import registry
from factory.application.errors import Refused, Usage, action, command
from factory.cli.commands._shared import Result, Session


def projects_add(session: Session, args) -> Result:
    """Register a local clone as a project of the human (FR-177). Reads the clone only; nothing on GitHub is asked."""
    folder, listed = Path(args.folder), registry.read()
    found = registry.describe(folder)
    if any(registry.same_folder(folder, known) for known in listed):
        session.out.show(f"{found['id']} is registered already: {found['folder']}")
        return Result("nothing_to_do", {**found, "count": len(listed)}, command("factory portfolio"))
    taken = next((row for row in registry.entries(listed) if row["id"] == found["id"]), None)
    if taken is not None:
        raise Refused("identifier_taken", f"a registered project is named {found['id']} already: {taken['folder']}; the command "
                      "center refuses two projects with one identifier", action("change the frame of one of them, or remove the other"))
    registry.write([*listed, folder.resolve()])
    session.out.show(f"registered {found['id']} ({found['repository'] or 'no repository on GitHub'}, {found['confidentiality']}): "
                     f"{found['folder']}; nothing of the clone was changed", "green")
    return Result("done", {**found, "count": len(listed) + 1}, command("factory portfolio"))


def projects_list(session: Session, args) -> Result:
    """Every registered project with what its clone says now (FR-177)."""
    rows = registry.entries(registry.read())
    session.out.table(("project", "folder", "repository", "confidentiality", "clone"),
                      [(row["id"] or "-", row["folder"], row["repository"] or "-", row["confidentiality"] or "-",
                        "readable" if row["readable"] else f"cannot be read: {row['error']}") for row in rows],
                      empty=f"no project is registered in {registry.registry_file()}")
    step = command("factory portfolio") if rows else action("register a project: factory projects add FOLDER")
    return Result("done", {"projects": rows, "count": len(rows)}, step)


def projects_remove(session: Session, args) -> Result:
    """Forget a registered project, named by its identifier or its folder; nothing on disk or on GitHub is deleted (FR-177)."""
    listed = registry.read()
    rows = registry.entries(listed)
    kept = [(folder, row) for folder, row in zip(listed, rows)
            if not (row["id"] == args.project or registry.same_folder(folder, Path(args.project)))]
    if len(kept) == len(listed):
        raise Usage("not_registered", f"no registered project is named {args.project} and none lies at that folder",
                    command("factory projects list"))
    (folder, row), = [(folder, row) for folder, row in zip(listed, rows) if (folder, row) not in kept]
    registry.write([folder for folder, _ in kept])
    key_kept = session_module.key_file(folder).is_file()
    session.out.show(f"forgot {row['id'] or row['folder']}; the clone {row['folder']}, its state folder and its repository "
                     "on GitHub are as they were", "green")
    if key_kept:
        session.out.show(f"a session key of this project lies in {session_module.key_file(folder).parent}: close the session with "
                         f'factory session close --project "{row["folder"]}"', "yellow")
    return Result("done", {"id": row["id"], "folder": row["folder"], "session_key_kept": key_kept, "count": len(kept)},
                  command("factory projects list"))
