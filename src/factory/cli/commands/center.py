"""`factory serve` and `factory export`: the one place where the command line starts the command center (FR-195).

No other module of the command line imports `factory.center`; the command center imports nothing of the command line.
"""

from __future__ import annotations

import contextlib
import dataclasses
import os
from pathlib import Path

from factory import session as session_module, shell
from factory.application import alone, plan as planning, registry, session as sessions, start_checks
from factory.application.config import NO_HUMAN_KEY, OPTION, VARIABLES
from factory.application.context import names_a_project
from factory.application.errors import Refused, Usage, action
from factory.cli.commands._shared import Result, Session


def export(session: Session, args) -> Result:
    """Write a static, read-only snapshot of the command center of an open project (FR-166). Writes no record."""
    from factory.center import export as public
    try:
        records = session.read()
        files = public.write(args.public, public.answers(session.project, records, planning.plans_data(session, records)))
    except public.ExportRefused as exc:
        raise Refused("export_refused", str(exc), action("nothing was written")) from None
    session.out.show(f"{len(files)} files written to {args.public}; open index.html in a browser, or host the folder as it is")
    return Result("done", {"folder": str(args.public), "files": files}, session.next_from_inbox())


def serve(session: Session, args) -> Result:
    """The command center on 127.0.0.1 until Ctrl+C (IR-025). The server signs nothing and holds no human key (SR-055).

    With a project named by --project, FACTORY_PROJECT or the working directory
    it shows that project; without one it shows the registered projects (IR-030).
    With --session it first checks every project (`start_checks`), then opens a
    session per project here, in the owner's terminal (ADR-0022, a); the stop
    of the server ends them (SR-056).
    """
    from factory.center import plans_service, server
    named = names_a_project(session.config)
    if args.session and args.mock:
        raise Usage("session_with_mock", "the mock serves the fixtures and signs nothing: --session and --mock do not go together")
    if not (args.mock or named):
        session.out.note("name a project with --project to show that one")
    # The order matters: the port, then the checks, then the passphrase (#140, #152). Nothing is left behind by a refusal.
    with server.bind(args.port) as bound, contextlib.nullcontext() if args.mock else alone.serving(bound.server_address[1]):
        folders = _checked_sessions(session, [session.project] if named else registry.read()) if args.session else []
        if not (args.session or args.mock):
            start_checks.note_role_keys(session)
        plans_service.end_sessions_at_stop(folders)
        try:
            with _without_human_key():
                address = server.start(bound, session.out.note, mock=args.mock, project=session.project if named else None)
        finally:
            plans_service.end_sessions_at_stop([])
            _close_sessions(session, [folder for folder in folders if session_module.key_file(folder).is_file()])
    return Result("done", {"address": address, "mock": args.mock, "registry": not (args.mock or named)})


def _checked_sessions(session: Session, folders: list[Path]) -> list[Path]:
    """The sessions of the projects, opened only when every project passed the checks of the start (#140)."""
    start_checks.require([_context_of(session, folder) for folder in folders])
    return _open_sessions(session, folders)


def _open_sessions(session: Session, folders: list[Path]) -> list[Path]:
    """One session per project before the server starts, as `factory session open` opens it: the passphrase of the human key
    once per project, asked by ssh-keygen in this terminal and kept nowhere. All or none: if one cannot be opened, the
    server does not start and the sessions opened before are closed. Returns the folders."""
    if not folders:
        raise Usage("no_project", "--session opens a session per project, and there is none: name one with --project, "
                                  f"or register your projects: {shell.in_words('factory projects add FOLDER')}")
    opened = []
    try:
        for folder in folders:
            sessions.session_open(_context_of(session, folder), every_plan=True)
            opened.append(folder)
    except BaseException:
        _close_sessions(session, opened)
        raise
    return opened


def _close_sessions(session: Session, folders: list[Path]) -> None:
    """Closes the sessions the stop of the server left open, here in the owner's terminal: the end record, the key deleted."""
    for folder in folders:
        sessions.session_close(_context_of(session, folder))


def _context_of(session: Session, folder: Path) -> Session:
    """The call for one project of the server: the project of the command itself, or a registered one."""
    if folder == session.project:
        return session
    config = dataclasses.replace(session.config, project=folder, project_source=OPTION, project_option=str(folder), repo=None)
    return Session(config, session.out)


@contextlib.contextmanager
def _without_human_key():
    """While the server runs, neither it nor a process it starts can name the human key (SR-055): its variable is
    removed, and the marker makes the configuration resolve none, also from the file."""
    kept = {name: os.environ.get(name) for name in (VARIABLES["human_key"], NO_HUMAN_KEY)}
    os.environ.pop(VARIABLES["human_key"], None)
    os.environ[NO_HUMAN_KEY] = "1"
    try:
        yield
    finally:
        for name, value in kept.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
