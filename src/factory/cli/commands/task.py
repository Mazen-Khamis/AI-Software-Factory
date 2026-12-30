"""The work on one task: `approve task`, `run`, `approve change`, `reject`, `decide`, `merge`, `merge owner`, `resume` and
`verify`. Each calls its operation of `factory.application.task` or `change`."""

from __future__ import annotations

from factory import shell
from factory.application import change, default_branch, task as tasks
from factory.application.errors import Usage
from factory.cli.commands._shared import Result, Session


def approve_task(session: Session, args) -> Result:
    """Approves the states of a task (FR-030); with `--again` also when an approval of these states exists."""
    return tasks.approve_task(session, args.task, args.note, again=args.again, from_draft=args.from_draft, poll=args.poll,
                              session_only=args.session, draft_head=args.draft_head, shown=args.shown)


def run(session: Session, args) -> Result:
    """Writes the work order, starts the agent and follows the run to its evidence or blocker (FR-060)."""
    return tasks.run(session, args.task, no_wait=args.no_wait, poll=args.poll)


def pull(session: Session, args) -> Result:
    """Brings the local default branch forward to the one of origin (issue #139)."""
    return default_branch.pull(session)


def resume(session: Session, args) -> Result:
    """Follows a run that was started and not followed to its end, to its evidence or blocker."""
    return tasks.resume(session, args.run, args.poll)


def verify(session: Session, args) -> Result:
    """Follows the verification of a completed run to its evidence: `resume`, limited to the verification phase."""
    return tasks.verify(session, args.run, args.poll)


def approve_change_command(session: Session, args) -> Result:
    """Approves the change of a run with its evidence (FR-033); with --session only in a session, as the command center asks."""
    return change.approve_change_command(session, args.run, args.note, args.session)


def reject(session: Session, args) -> Result:
    """Rejects the change of a run (FR-034); with --session with the session key, as the command center asks (RC-005, O-8)."""
    return change.reject(session, args.run, args.reason, args.session)


def decide(session: Session, args) -> Result:
    """Decides a blocker (FR-066); with --session with the session key under the policy (ADR-0022)."""
    return change.decide(session, args.blocker, args.decision, args.note, args.session)


def merge(session: Session, args) -> Result:
    """Merges an approved change (FR-032), or with `owner` a change of the owner (ADR-0009)."""
    if args.target[0] == "owner":
        if len(args.target) != 2:
            raise Usage("argument_missing", f"merge owner needs the owner branch: {shell.in_words('factory merge owner owner/TOPIC')}")
        return change.merge_owner(session, args.target[1])
    if len(args.target) != 1:
        raise Usage("argument_unexpected", f"merge takes one run: {shell.in_words('factory merge RUN-…')}"
                    f", or an owner branch: {shell.in_words('factory merge owner owner/TOPIC')}")
    return change.merge(session, args.target[0])
