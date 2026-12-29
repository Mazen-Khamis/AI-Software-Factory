"""The session key: `factory session open`, `status` and `close` (ADR-0013). Each calls `factory.application.session`."""

from __future__ import annotations

from factory.application import session as sessions
from factory.cli.commands._shared import Result, Session


def session_open(session: Session, args) -> Result:
    """Opens a session: a key of its own signs the approvals of changes until its time or its end (FR-172)."""
    return sessions.session_open(session, args.plan)


def session_status(session: Session, args) -> Result:
    """Says whether a session is open, until when and how many approvals are left; nothing of the key (FR-172)."""
    result = sessions.session_status(session)
    data = result.data
    if data["session"] is None:
        session.out.show("no session is open")
    elif data["open"]:
        session.out.show(f"session {data['session']} open until {data['valid_until']}, {data['approvals_left']} decisions left "
                         "(approvals and rejections)", "green")
    else:
        session.out.show(f"session {data['session']} has ended: {'; '.join(data['ended'])}", "yellow")
    return result


def session_close(session: Session, args) -> Result:
    """Closes the session: writes its end record with the session key and deletes the key (FR-172)."""
    return sessions.session_close(session, args.session)
