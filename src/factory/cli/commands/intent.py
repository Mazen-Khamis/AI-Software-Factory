"""From an intent to a draft: `factory intent` (RC-013, ADR-0016). It calls `factory.application.intent.intent`."""

from __future__ import annotations

from factory.application import intent as drafting
from factory.cli.commands._shared import Result, Session


def intent(session: Session, args) -> Result:
    """Records the intent of the human for a task that does not exist yet and has the drafting agent draft it (FR-179)."""
    return drafting.intent(session, args.task, args.text, file=args.file, answers=args.answers, reject=args.reject,
                           reason=args.reason, model=args.model, poll=args.poll, collect=args.collect)
