"""Setting up and checking: `factory init`, `factory doctor`, `factory shipped` and `factory ship`. Each calls
`factory.application.setup`; `ship` calls `factory.application.ship`."""

from __future__ import annotations

from typing import Any

from factory import project_init
from factory.application import setup as setting_up, ship as shipping
from factory.application.setup import WARNING
from factory.cli.output import Output
from factory.cli.commands._shared import Result, Session

# `confirm` is a name the tests replace (`monkeypatch.setattr(commands, "confirm", …)`): it is looked up on the package.
from factory.cli import commands as seams


def confirm(out: Output, question: str) -> bool:
    """Ask the person at the terminal one yes-or-no question. Only `yes` or `y` is a yes."""
    out.note(question)
    return input().strip().lower() in ("y", "yes")


def doctor(session: Session, args) -> Result:
    """Checks the environment and the project, one line per check."""
    result = setting_up.doctor(session)

    def status(found: dict[str, Any]) -> str:
        return "MISSING" if not found["ok"] else "warning" if found["detail"].startswith(WARNING) else "ok"

    session.out.table(("check", "", "detail"), [(c["name"], status(c), c["detail"]) for c in result.data["checks"]])
    return result


def init(session: Session, args) -> Result:
    """Set up a clone as a project: the plan, then every open step, each after a confirmation (FR-175, FR-176)."""
    return setting_up.init(session, dry_run=args.dry_run, agent=args.agent, confidentiality=args.confidentiality,
                           confirm=lambda question: seams.confirm(session.out, question),
                           present=lambda made, written, dry_run: _show_plan(session, made, written, dry_run))


def _show_plan(session: Session, made: project_init.Plan, written: list[str], dry_run: bool) -> None:
    session.out.table(("step", "", "observed", "desired", "work needed", "authority"),
                      [(s.id, s.state, s.observed, s.desired, s.work or "-", s.authority) for s in made.steps])
    for step in made.steps:
        if step.diagnosis and (step.open or step.blocked):
            session.out.show(f"  {step.id}: {step.diagnosis}")
    if written:
        session.out.show(f"written and staged: {', '.join(written)}")
    session.out.show(f"{'Plan' if dry_run else 'Result'}: {made.result}" +
                     (" (a dry run: nothing was changed)" if dry_run else ""))


def shipped(session: Session, args) -> Result:
    """The check after shipped files were replaced by hand (ADR-0008, point 5). Reads only."""
    result = setting_up.shipped(session, args.before, args.factory, args.factory_repo)
    session.out.show(f"head before: {args.before}")
    session.out.show(f"commit of the factory: {args.factory}")
    for line in result.shown["lines"]:
        session.out.show(line)
    return result


def ship(session: Session, args) -> Result:
    """Replace the shipped files of a project by the recorded exception of ADR-0008, in the owner's own window."""
    return shipping.ship(session, dry_run=args.dry_run, confirm=lambda question: seams.confirm(session.out, question))
