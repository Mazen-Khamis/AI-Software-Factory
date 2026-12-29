"""The session key (ADR-0013, ADR-0022): open a session, its status, close it, and its end at its count."""

from __future__ import annotations

import time
from typing import Any

from factory import plan as plan_module, project_setup, session as session_module, shell
from factory.application import guard, views
from factory.application.context import _epoch, _plan_id, Context, Result
from factory.application.errors import Refused, action, command
from factory.application.keys import _held_session, _person_present, _with_key
from factory.application.recording import _human, _pushed_or_not, _write, push_if_ahead
from factory.records import new_record_id
from factory.status import ArtifactError

LONGEST_WAIT = 1.0                   # seconds the opening waits for the time of its grant to begin


def session_open(context: Context, plans: list[str] | None = None, every_plan: bool = False) -> Result:
    """Opens a session: a key of its own signs the approvals of changes until its time or its end (FR-172)."""
    key = _with_key(context, "human")
    records = context.read()
    now = _epoch(context)
    opened = _held_session(context)
    if opened is not None and not opened.over(records, now):
        context.report.show(f"session {opened.id} is open until {opened.grant.data['valid_until']}; nothing was written")
        if every_plan:                                     # one grant per project (SR-056): no second one for other plans
            context.report.show(f"the session {opened.id} was open before and covers {', '.join(opened.plans) or 'no plan'}; to open one "
                                f"that covers every plan the policy allows, run {shell.in_words(context.command('session close'))} first", "yellow")
        return Result("nothing_to_do", _session_data(context, opened, records, now), context.next_from_inbox())
    if opened is not None:                                 # ended by its time or its end record; the count ends nothing
        session_module.delete_key(context.project)
        context.report.show(f"the session {opened.id} had ended: {'; '.join(opened.over(records, now))}; its key is deleted")
    head = context.head
    if not session_module.gate_knows_sessions(context.project, head):
        raise Refused("gate_without_sessions", "the gate of the project does not know sessions: an approval of a session "
                      "would make it refuse every merge",
                      action("replace the shipped gate of the project first (ADR-0008, point 5; ADR-0013)"))
    try:
        policy = session_module.read_policy(context.project, head)
    except session_module.PolicyInvalid as exc:
        raise Refused("policy_invalid", str(exc), action(f"add a signed {session_module.POLICY_PATH} to the default "
                                                         "branch through an owner change (ADR-0013, point 1)")) from None
    # the grant names the plans typed, or at the start of the server every one the policy lets a session cover
    plans = _plans_to_cover(context, policy, head) if every_plan else [_plan_id(name) for name in (plans or [])]
    for plan_id in plans:                                  # a session for a plan: grade 1 by the core (RC-015, proposed)
        plan_module.read_plan(context.project, head, plan_id)
        if not policy.allows_plan(plan_id):
            raise Refused("policy_without_plan", f"the policy of the default branch does not allow a session to approve changes "
                          f"of the plan {plan_id} by itself; the session is not opened",
                          action("let the policy approve plan-change for this plan (context.approves and context.plans), "
                                 "signed by the owner, through an owner change; or open the session without --plan"))
    principal = _human(context.records, key)
    grant_id = new_record_id("SES", [r.id for r in records], context.clock.now())
    key_file = session_module.make_key(context.project)
    data = session_module.grant_record(grant_id, principal, key_file, policy, now, plans)
    context.report.note(f"signs: grant of the session {grant_id}, as {principal}")
    context.report.note(f"grants: {', '.join(policy.approves)} until {data['valid_until']}, at most {data['max_approvals']} signatures, "
                        f"under the policy {policy.hash} signed by {policy.signer}"
                        + (f"; routine changes of the plan{'s' if len(plans) > 1 else ''} {', '.join(plans)} are approved by the core "
                        "by itself (grade 1)" if plans else ""))
    try:
        commit = _write(context.records, data, f"sessions/{grant_id}.yaml", key)
    except BaseException:
        session_module.delete_key(context.project)         # no key without its grant
        raise
    pushed = push_if_ahead(context.records, context.project)
    _wait_for_the_grant(context, commit)
    context.report.show(f"session {grant_id} open until {data['valid_until']}, {data['max_approvals']} approvals"
                        + _pushed_or_not(pushed), "green")
    return Result("done", _session_data(context, _held_session(context), context.read(), now), context.next_from_inbox())


def _wait_for_the_grant(context: Context, commit: str) -> None:
    """Waits until the commit time of the grant has come: records lie at least a second apart, so a grant right after another
    record is dated ahead, and the gate refuses a draft signed before it. The machine's clock dates commits, not `context.clock`."""
    shown = views._git(context.project, "log", "-1", "--format=%ct", commit)
    begins = int(shown.stdout)
    ahead = begins - time.time()
    if ahead > LONGEST_WAIT:
        context.report.note(f"the session begins at {session_module.time_text(begins)}, in {ahead:.0f} seconds: the records before it are "
                            "dated ahead; a draft approved before then is refused", "yellow")
    elif ahead > 0:
        time.sleep(ahead + 0.05)                           # Git reads a clock that may lag a few milliseconds


def _plans_to_cover(context: Context, policy: session_module.Policy, head: str) -> list[str]:
    """The plans on the default branch the policy lets a session cover and that have unfinished work, each shown to the owner
    before the grant is signed (FR-171, SR-056).

    A plan without an approval of its current states is named too: nothing of it starts, and neither the core nor the
    gate counts a grade 1, before that approval (SR-052). A plan that cannot be read is left out and shown.
    """
    if "plan-change" not in policy.approves:
        return []
    records, found = context.read(), []
    phases = {view.task: context.phase(view) for view in views.run_views(records)}
    for plan_id in filter(policy.allows_plan, plan_module.plans_of(context.project, head)):
        try:
            plan = plan_module.read_plan(context.project, head, plan_id)
            covers = plan_module.plan_covers(context.project, head, plan)
        except ArtifactError as exc:
            context.report.note(f"does not cover the plan {plan_id}: {exc}")
            continue
        if all(phases.get(task) in (views.MERGED, views.CLOSED) for task in plan_module.task_ids(plan)):
            continue
        found.append(plan_id)
        context.report.note(f"covers the plan {plan_id}: {plan_module.plain(plan['goal'])}")
        if not any(approval.data["covers"] == covers for approval in plan_module.plan_approvals(records, plan_id)):
            context.report.note(f"  {plan_id} is not approved in its current states: what your approval does not cover does not start")
    if not found:
        context.report.note("covers no plan: the policy allows none on the default branch with unfinished work")
    return found


def session_status(context: Context) -> Result:
    """Says whether a session is open, until when and how many approvals are left; nothing of the key (FR-172)."""
    records = context.read()
    opened = _held_session(context)
    now = _epoch(context)
    if opened is None:
        return Result("done", {"open": False, "session": None, "valid_until": None, "approvals_left": None, "ended": [], "plans": [],
                               "policy": None})
    data = _session_data(context, opened, records, now)
    return Result("done", data, None if data["open"] else command(context.command("session close")))


def session_close(context: Context, session_only: bool = False) -> Result:
    """Closes the session: writes its end record with the session key and deletes the key (FR-172); with --session without a
    person at a terminal, as the command center asks after a confirmed click (IR-035, ADR-0022)."""
    if session_only:
        guard.require()
    else:
        _person_present("session")
    records = context.read()
    try:
        opened = session_module.find_open(context.project, records)
    except session_module.SessionRefused as exc:
        session_module.delete_key(context.project)
        context.report.show(f"{exc}: it is deleted")
        return Result("done", {"open": False, "session": None, "record": None, "approvals": 0})
    if opened is None:
        context.report.show("no session is open; nothing was written")
        return Result("nothing_to_do", {"open": False, "session": None, "record": None, "approvals": 0})
    written, ended, pushed = _end(context, opened, records)
    approvals = len(opened.decisions(records))
    if written:
        context.report.show(f"session {opened.id} closed with {written} after {approvals} decisions; its key is deleted"
                            + _pushed_or_not(pushed), "green")
    else:
        context.report.show(f"the session {opened.id} had ended: {'; '.join(ended)}; its key is deleted")
    return Result("done", {"open": False, "session": opened.id, "record": written, "approvals": approvals},
                  _name_unmerged(context, opened))


def end_if_spent(context: Context, opened: session_module.OpenSession) -> None:
    """Ends the session once it has given its count: its end record, and its key deleted (ADR-0022, e)."""
    records = context.read()
    if len(opened.decisions(records)) < opened.max_approvals:
        return
    written, ended, pushed = _end(context, opened, records)
    context.report.show(f"the session {opened.id} has given its {opened.max_approvals} signatures and has ended"
                        + (f" with {written}" if written else f": {'; '.join(ended)}") + "; its key is deleted", "yellow")
    _name_unmerged(context, opened)


def _name_unmerged(context: Context, opened: session_module.OpenSession) -> dict[str, str] | None:
    """Says, after the end of a session, what becomes of each change only it approved and that is not merged as far as this clone
    knows: it can be merged until the time of the grant (SR-047, RC-023), or its approval no longer counts (issue #182).
    Returns the next step; the page shows nothing else of this, so it says until when."""
    records, now = context.read(), _epoch(context)
    waiting = [view for view in views.run_views(records) if context.phase(view) == views.TO_MERGE
               and all(approval.data.get("session") == opened.id for approval in view.approvals)]
    if not waiting:
        return None
    if project_setup.shipped_problems(context.project, views.DEFAULT_BRANCH, context.head):      # its gate may know another rule
        context.report.note(f"{', '.join(view.run for view in waiting)}: approved and not merged; the merge is refused while the "
                            "shipped files of this project are not the ones of this factory", "yellow")
        return command(context.command("doctor"))
    policy, until = session_module.policy_or_none(context.project, context.head), opened.grant.data["valid_until"]
    mergeable, lost = [], []
    for view in waiting:
        counts = any(session_module.still_counts(approval, records, now, policy) for approval in view.approvals)
        (mergeable if counts else lost).append(view)
        context.report.note(f"{view.run} ({view.task}) is approved and not merged; " + (
            f"it can still be merged until {until}" if counts else "its approval no longer counts; approve it again with "
            + shell.in_words(context.command(f"approve change {view.run}"))), None if counts else "yellow")
    if not mergeable:
        return command(context.command(f"approve change {lost[0].run}"))
    return action(f"approved changes can still be merged until {until}, although the session has ended: "
                  + ", ".join(shell.in_words(context.command(f"merge {view.run}")) for view in mergeable))


def _end(context: Context, opened: session_module.OpenSession, records: list) -> tuple[str | None, list[str], bool]:
    """Writes the end record of a session that is still valid, and deletes its key in every case (FR-172).

    Returns the end record written or None, why the session had ended before, and whether the records branch was pushed.
    """
    now = _epoch(context)
    ended = opened.over(records, now)                      # a session that gave all its decisions still writes its end record
    written = None
    try:
        if not ended:
            end_id = new_record_id("END", [r.id for r in records], context.clock.now())
            data = session_module.end_record(end_id, opened, records, now)
            context.report.note(f"signs: end of the session {opened.id}, as {opened.principal} (session key, without the passphrase)")
            _write(context.records, data, f"sessions/ends/{end_id}.yaml", opened.key)
            written = end_id
    finally:
        session_module.delete_key(context.project)         # the key goes in every case: a session ends on this machine
    return written, ended, push_if_ahead(context.records, context.project) if written else False


def _session_data(context: Context, opened: session_module.OpenSession, records: list, now: int) -> dict[str, Any]:
    """What is left of a context, and the clause of its policy as the default branch holds it; nothing of the key."""
    ended = opened.over(records, now)
    return {"open": not ended, "session": opened.id, "valid_until": opened.grant.data["valid_until"],
            "approvals_left": max(0, opened.max_approvals - len(opened.decisions(records))), "ended": ended,
            "plans": opened.plans, "policy": session_module.policy_clause(context.project, context.head, opened.policy_hash)}
