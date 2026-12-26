"""The registry of the projects of the human (RC-012, FR-177): register a clone, list them, forget one. Nothing on disk or on
GitHub is changed beyond the registry file."""

from __future__ import annotations

from pathlib import Path

from factory import session as session_module, shell
from factory.application import registry
from factory.application.context import Context, Result
from factory.application.errors import Refused, Usage, action, command


def projects_add(context: Context, folder: str) -> Result:
    """Register a local clone as a project of the human (FR-177). Reads the clone only; nothing on GitHub is asked."""
    folder, listed = Path(folder), registry.read()
    found = registry.describe(folder)
    if any(registry.same_folder(folder, known) for known in listed):
        context.report.show(f"{found['id']} is registered already: {found['folder']}")
        return Result("nothing_to_do", {**found, "count": len(listed)}, command("factory portfolio"))
    taken = next((row for row in registry.entries(listed) if row["id"] == found["id"]), None)
    if taken is not None:
        raise Refused("identifier_taken", f"a registered project is named {found['id']} already: {taken['folder']}; the command "
                      "center refuses two projects with one identifier", action("change the frame of one of them, or remove the other"))
    registry.write([*listed, folder.resolve()])
    context.report.show(f"registered {found['id']} ({found['repository'] or 'no repository on GitHub'}, {found['confidentiality']}): "
                        f"{found['folder']}; nothing of the clone was changed", "green")
    return Result("done", {**found, "count": len(listed) + 1}, command("factory portfolio"))


def projects_list(context: Context) -> Result:
    """Every registered project with what its clone says now (FR-177)."""
    rows = registry.entries(registry.read())
    step = command("factory portfolio") if rows else action(f"register a project: {shell.in_words('factory projects add FOLDER')}")
    return Result("done", {"projects": rows, "count": len(rows)}, step)


def projects_remove(context: Context, project: str) -> Result:
    """Forget a registered project, named by its identifier or its folder; nothing on disk or on GitHub is deleted (FR-177)."""
    listed = registry.read()
    rows = registry.entries(listed)
    kept = [(folder, row) for folder, row in zip(listed, rows)
            if not (row["id"] == project or registry.same_folder(folder, Path(project)))]
    if len(kept) == len(listed):
        raise Usage("not_registered", f"no registered project is named {project} and none lies at that folder",
                    command("factory projects list"))
    (folder, row), = [(folder, row) for folder, row in zip(listed, rows) if (folder, row) not in kept]
    registry.write([folder for folder, _ in kept])
    key_kept = session_module.key_file(folder).is_file()
    context.report.show(f"forgot {row['id'] or row['folder']}; the clone {row['folder']}, its state folder and its repository "
                        "on GitHub are as they were", "green")
    if key_kept:
        context.report.show(f"a session key of this project lies in {session_module.key_file(folder).parent}: close the session with "
                            + shell.in_words(shell.line("factory session close --project", row["folder"])), "yellow")
    return Result("done", {"id": row["id"], "folder": row["folder"], "session_key_kept": key_kept, "count": len(kept)},
                  command("factory projects list"))
