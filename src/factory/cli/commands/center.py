"""`factory serve` and `factory export`: the one place where the command line starts the command center (FR-195).

No other module of the command line imports `factory.center`; the command center imports nothing of the command line.
"""

from __future__ import annotations

from factory.application import plan as planning
from factory.application.context import names_a_project
from factory.application.errors import Environment, Refused, action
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
    """The command center on 127.0.0.1, read-only, until Ctrl+C (IR-025, proposed). Signs nothing, writes no record.

    With a project named by --project, FACTORY_PROJECT or the working directory
    it shows that project; without one it shows the registered projects (IR-030).
    """
    from factory.center import server
    named = names_a_project(session.config)
    if not (args.mock or named):
        session.out.note("name a project with --project to show that one")
    try:
        address = server.start(args.port, session.out.note, mock=args.mock, project=session.project if named else None)
    except OSError as exc:
        raise Environment("port_not_usable", f"the port {args.port} on 127.0.0.1 cannot be used: {exc}",
                          action("name another port with --port")) from None
    return Result("done", {"address": address, "mock": args.mock, "registry": not (args.mock or named)})
