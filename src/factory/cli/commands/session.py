"""The session key: `factory session open`, `status` and `close` (ADR-0013)."""

from __future__ import annotations

from typing import Any

from factory import plan as plan_module, session as session_module
from factory.application.errors import Refused, action, command
from factory.records import new_record_id
from factory.cli.commands._shared import (
    _epoch,
    _human,
    _open_session,
    _person_present,
    _plan_id,
    _pushed_or_not,
    _with_key,
    _write,
    push_if_ahead,
    Result,
    Session,
)


# ------------------------------------------------------- session (ADR-0013, RC-005)

def session_open(session: Session, args) -> Result:
    """Opens a session: a key of its own signs the approvals of changes until its time or its end (FR-172)."""
    key = _with_key(session, "human")
    records = session.read()
    now = _epoch(session)
    opened = _open_session(session)
    if opened is not None and not opened.over(records, now):
        session.out.show(f"session {opened.id} is open until {opened.grant.data['valid_until']}; nothing was written")
        return Result("nothing_to_do", _session_data(session, opened, records, now), session.next_from_inbox())
    if opened is not None:                                 # ended by its time or its end record; the count ends nothing
        session_module.delete_key(session.project)
        session.out.show(f"the session {opened.id} had ended: {'; '.join(opened.over(records, now))}; its key is deleted")
    head = session.head
    if not session_module.gate_knows_sessions(session.project, head):
        raise Refused("gate_without_sessions", "the gate of the project does not know sessions: an approval of a session "
                      "would make it refuse every merge",
                      action("replace the shipped gate of the project first (ADR-0008, point 5; ADR-0013)"))
    try:
        policy = session_module.read_policy(session.project, head)
    except session_module.PolicyInvalid as exc:
        raise Refused("policy_invalid", str(exc), action(f"add a signed {session_module.POLICY_PATH} to the default "
                                                         "branch through an owner change (ADR-0013, point 1)")) from None
    plans = [_plan_id(name) for name in (args.plan or [])]
    for plan_id in plans:                                  # a session for a plan: grade 1 by the core (RC-015, proposed)
        plan_module.read_plan(session.project, head, plan_id)
        if not policy.allows_plan(plan_id):
            raise Refused("policy_without_plan", f"the policy of the default branch does not allow a session to approve changes "
                          f"of the plan {plan_id} by itself; the session is not opened",
                          action("let the policy approve plan-change for this plan (session.approves and session.plans), "
                                 "signed by the owner, through an owner change; or open the session without --plan"))
    principal = _human(session.records, key)
    grant_id = new_record_id("SES", [r.id for r in records], session.clock.now())
    key_file = session_module.make_key(session.project)
    data = session_module.grant_record(grant_id, principal, key_file, policy, now, plans)
    session.out.note(f"signs: grant of the session {grant_id}, as {principal}")
    session.out.note(f"grants: approvals of changes until {data['valid_until']}, at most {data['max_approvals']}, "
                     f"under the policy {policy.hash} signed by {policy.signer}"
                     + (f"; routine changes of the plan{'s' if len(plans) > 1 else ''} {', '.join(plans)} are approved by the core "
                        "by itself (grade 1)" if plans else ""))
    try:
        _write(session.records, data, f"sessions/{grant_id}.yaml", key)
    except BaseException:
        session_module.delete_key(session.project)         # no key without its grant
        raise
    pushed = push_if_ahead(session.records, session.project)
    session.out.show(f"session {grant_id} open until {data['valid_until']}, {data['max_approvals']} approvals"
                     + _pushed_or_not(pushed), "green")
    records = session.read()
    opened = session_module.OpenSession(next(r for r in records if r.id == grant_id), key_file)
    return Result("done", _session_data(session, opened, records, now), session.next_from_inbox())


def session_status(session: Session, args) -> Result:
    """Says whether a session is open, until when and how many approvals are left; nothing of the key (FR-172)."""
    records = session.read()
    opened = _open_session(session)
    now = _epoch(session)
    if opened is None:
        session.out.show("no session is open")
        return Result("done", {"open": False, "session": None, "valid_until": None, "approvals_left": None, "ended": [], "plans": [],
                               "policy": None})
    data = _session_data(session, opened, records, now)
    if data["open"]:
        session.out.show(f"session {opened.id} open until {data['valid_until']}, {data['approvals_left']} decisions left "
                         "(approvals and rejections)", "green")
    else:
        session.out.show(f"session {opened.id} has ended: {'; '.join(data['ended'])}", "yellow")
    return Result("done", data, None if data["open"] else command(session.command("session close")))


def session_close(session: Session, args) -> Result:
    """Closes the session: writes its end record with the session key and deletes the key (FR-172)."""
    _person_present("session")
    records = session.read()
    try:
        opened = session_module.find_open(session.project, records)
    except session_module.SessionRefused as exc:
        session_module.delete_key(session.project)
        session.out.show(f"{exc}: it is deleted")
        return Result("done", {"open": False, "session": None, "record": None, "approvals": 0})
    if opened is None:
        session.out.show("no session is open; nothing was written")
        return Result("nothing_to_do", {"open": False, "session": None, "record": None, "approvals": 0})
    now = _epoch(session)
    ended = opened.over(records, now)                      # a session that gave all its decisions still writes its end record
    written = None
    try:
        if not ended:
            end_id = new_record_id("END", [r.id for r in records], session.clock.now())
            data = session_module.end_record(end_id, opened, records, now)
            session.out.note(f"signs: end of the session {opened.id}, as {opened.principal} (session key, without the passphrase)")
            _write(session.records, data, f"sessions/ends/{end_id}.yaml", opened.key)
            written = end_id
    finally:
        session_module.delete_key(session.project)         # the key goes in every case: a session ends on this machine
    pushed = push_if_ahead(session.records, session.project) if written else False
    approvals = len(opened.decisions(records))
    if written:
        session.out.show(f"session {opened.id} closed with {written} after {approvals} decisions; its key is deleted"
                         + _pushed_or_not(pushed), "green")
    else:
        session.out.show(f"the session {opened.id} had ended: {'; '.join(ended)}; its key is deleted")
    return Result("done", {"open": False, "session": opened.id, "record": written, "approvals": approvals})


def _session_data(session: Session, opened: session_module.OpenSession, records: list, now: int) -> dict[str, Any]:
    """What is left of a session, and the clause of its policy as the default branch holds it; nothing of the key."""
    ended = opened.over(records, now)
    return {"open": not ended, "session": opened.id, "valid_until": opened.grant.data["valid_until"],
            "approvals_left": max(0, opened.max_approvals - len(opened.decisions(records))), "ended": ended,
            "plans": opened.plans, "policy": session_module.policy_clause(session.project, session.head, opened.policy_hash)}
