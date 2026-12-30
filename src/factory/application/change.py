"""The change of a run: approve it, reject it, decide a blocker, merge it, and merge a change of the owner."""

from __future__ import annotations

import re
import subprocess
from typing import Any, Callable

from factory import plan as plan_module, session as session_module, shell
from factory.application import default_branch, guard, views
from factory.application.context import _epoch, _now, _time, Context, Result, resolve
from factory.application.errors import Refused, Usage, action, command
from factory.application.keys import _approving_key, _rejecting_key, _session_for, _with_key
from factory.application.recording import (
    _as, _decide_command, _human, _pushed_or_not, _signer, _write, approve_change, merge_change, merge_owner_change, push_if_ahead,
    PlanPaused, records_of, REMOTE, unpushed,
)
from factory.application.session import end_if_spent
from factory.application.task import _next_of_phase, _run_of
from factory.merge import ChangeRefused, Merge
from factory.programs import program
from factory.records import new_record_id

DECISIONS = ("retry", "abandon")                     # the decisions the record formats allow


def decide_blocker(repo_dir, key, blocker_id: str, decision: str, reason: str,
                   show: Callable[[str], None] = print, session=None) -> dict[str, Any]:
    """Decide on a blocker with the human key, or the key of an open `session` (ADR-0022), and push the records branch (FR-066).

    Shows the blocker before the record is written. Writes nothing if the
    blocker has this decision already; refuses if it has another one.
    """
    if decision not in DECISIONS:
        raise Usage("decision_unknown", f"the decision must be {' or '.join(DECISIONS)}")
    if not isinstance(reason, str) or not reason.strip():
        raise Usage("reason_missing", "a decision needs a reason")
    records = records_of(repo_dir)
    found = records.read_records()
    blockers = [r for r in found if r.kind == "blocker" and r.id == blocker_id]
    if not blockers:
        raise Usage("identifier_unknown", f"no blocker {blocker_id} on the records branch")
    blocker = blockers[0].data
    result = {"blocker": blocker_id, "decision": decision, "task": blocker["affects"]["task"], "run": blocker["affects"]["run"]}
    decided = [r for r in found if r.kind == "decision" and r.data["blocker"] == blocker_id]
    if decided:
        if decided[0].data["decision"] != decision:
            raise Refused("decided_otherwise", f"the blocker {blocker_id} has a decision already: "
                                               f"{decided[0].data['decision']} ({decided[0].id}); a decision is not changed")
        return {**result, "record": decided[0].id, "written": False, "commit": None, "pushed": push_if_ahead(records, repo_dir)}
    principal, key, named = _signer(records, key, session)
    show(f"signs: the decision {decision} on the blocker {blocker_id}, {_as(principal, session)}")
    show(f"blocker: {blocker['reason']['code']} - {blocker['reason']['text']}")
    show(f"affects: {blocker['affects']}")
    show(f"reason: {reason.strip()}")
    now = _now()
    record = {"schema": "factory/decision/1", "id": new_record_id("DEC", [r.id for r in found], now), "created": _time(now),
              "by": principal, **named, "blocker": blocker_id, "decision": decision, "reason": reason.strip()}
    commit = _write(records, record, f"decisions/{record['id']}.yaml", key)
    records.push_records(REMOTE)
    return {**result, "record": record["id"], "written": True, "commit": commit, "pushed": True}


def reject_change(repo_dir, github, key, run: str, reason: str, *, session=None, default_head=None, clock=None):
    """Reject the change of a run with the human key, or with the session key of an open session (FR-034). Returns the step of the core."""
    return Merge(repo_dir, records_of(repo_dir), github, clock).reject_change(run, key, reason, session=session,
                                                                              default_head=default_head)


def _after_a_refused_change(context: Context, view: views.RunView, text: str) -> dict[str, str]:
    """What lifts the refusal of an approval, a rejection or a merge of the change of a run.

    Never the inbox: the next step is about this run. A run that is still
    followed or blocked is followed or decided first; a rejected change is
    final; for everything else the table of runs shows what the refusal names.
    """
    phase = context.phase(view)
    if phase in (views.AGENT, views.VERIFICATION, views.DECISION):
        return _next_of_phase(context, view, phase)
    if "was rejected" in text or phase == views.REJECTED:
        return action(f"a rejection is not taken back; a new attempt of the task starts with: {shell.in_words(context.command('run ' + view.task))}")
    return command(context.command("status"))


def _still_counts(context: Context, approvals: list) -> bool:
    """Whether one of the approvals of a change still counts: one of a session does until the time of its grant (SR-047)."""
    records, now = context.read(), _epoch(context)
    policy = session_module.policy_or_none(context.project, context.head)
    return any(session_module.still_counts(approval, records, now, policy) for approval in approvals)


def approve_change_command(context: Context, run: str, note: str | None = None, session_only: bool = False) -> Result:
    """Approves the change of a run with its evidence (FR-033); with --session only in a context, as the command center asks."""
    key, in_session = _approving_key(context, session_only)
    run = _run_of(context, run)
    view = context.view(run)
    passed = view.passed
    existing = [a for a in view.approvals if passed and a.data["covers"][0].get("evidence") == passed[-1].id]
    if existing and context.phase(view) == views.TO_MERGE and not _still_counts(context, existing):
        existing = []                                      # not merged within the time of its session: it is given again (#182)
    if existing and not unpushed(context.project):
        # Written and pushed before: the repeat writes nothing and does not touch GitHub, not even to start the
        # gate again. A record that was written and not pushed goes on below: the core pushes it and starts the gate.
        context.report.show(f"approval {existing[-1].id} of the change of {run} exists already; nothing was written"
                            + _pushed_or_not(False))
        return Result("nothing_to_do", _change_data(view, existing[-1].id, False, None), _next_of_phase(context, view, context.phase(view)))
    if view.head and passed and not existing and not view.rejections:
        principal = _human(context.records, key) if in_session is None else in_session.principal
        context.report.note(f"signs: approval of the change of {run} ({view.task}), as {principal}"
                            + (f" (session {in_session.id}, without the passphrase)" if in_session else ""))
        context.report.note(f"approves: change {view.task} commit {view.head} evidence {passed[-1].id}")
        context.report.note(f"read the change first: {shell.in_words(shell.line(f'gh pr diff --repo {context.name} NUMBER'))}; "
                            "NUMBER is its pull request")
    try:
        step = approve_change(context.project, context.github, key, run, note, session=in_session,
                              default_head=context.head, clock=context.clock)
    except ChangeRefused as exc:
        if existing:                                       # approved before, and its pull request is no longer open
            context.report.show(f"approval {existing[-1].id} exists already; {exc}")
            return Result("nothing_to_do", _change_data(view, existing[-1].id, False, None), _next_of_phase(context, view, context.phase(view)))
        raise Refused("change_refused", str(exc), _after_a_refused_change(context, view, str(exc))) from None
    view = context.view(run)
    approval = step.written[0] if step.written else view.approvals[-1].id
    context.report.show(step.action, "green" if step.written else None)
    data = _change_data(view, approval, bool(step.written), step.pull_request)
    if in_session is not None and step.written:
        end_if_spent(context, in_session)
    go_on = command(context.command(f"merge {run}"))
    context.report.show("approval-gate runs again on the pull request; the merge needs it green")
    return Result("done" if step.written else "nothing_to_do", data, go_on)


def _change_data(view: views.RunView, record: str | None, written: bool, pull_request: int | None) -> dict[str, Any]:
    return {"run": view.run, "task": view.task, "commit": view.head, "record": record, "written": written,
            "evidence": view.passed[-1].id if view.passed else None, "pull_request": pull_request}


def reject(context: Context, run: str, reason: str | None, session_only: bool = False) -> Result:
    """Rejects the change of a run (FR-034); with --session with the session key, as the command center asks (RC-005, O-8)."""
    key, in_session = _rejecting_key(context, run, reason, session_only)
    run = _run_of(context, run)
    view = context.view(run)
    if view.rejections:
        pushed = push_if_ahead(context.records, context.project)
        context.report.show(f"rejection {view.rejections[-1].id} of the commit {view.head} exists already; nothing was written"
                            + _pushed_or_not(pushed))
        go_on = context.next_from_inbox()
        if pushed:                                         # the call that wrote it stopped before it closed the pull request
            context.report.show("the rejection was written by a call that did not finish: its pull request may still be open")
            go_on = command(context.command("status"))
        return Result("nothing_to_do", _change_data(view, view.rejections[-1].id, False, None), go_on)
    if view.head:
        principal = _human(context.records, key) if in_session is None else in_session.principal
        context.report.note(f"signs: rejection of the change of {run} ({view.task}), as {principal}"
                            + (f" (session {in_session.id}, without the passphrase)" if in_session else ""))
        context.report.note(f"rejects: change {view.task} commit {view.head}"
                            + (f" evidence {view.passed[-1].id}" if view.passed else ""))
        context.report.note(f"reason: {reason.strip()}")
    try:
        step = reject_change(context.project, context.github, key, run, reason, session=in_session,
                             default_head=context.head if in_session else None, clock=context.clock)
    except ChangeRefused as exc:
        raise Refused("change_refused", str(exc), _after_a_refused_change(context, view, str(exc))) from None
    context.report.show(step.action, "green")
    if in_session is not None:
        end_if_spent(context, in_session)
    return Result("done", _change_data(view, step.written[0], True, step.pull_request), context.next_from_inbox())


def decide(context: Context, blocker: str, decision: str, reason: str, session_only: bool = False) -> Result:
    """Decides a blocker (FR-066); with --session with the session key under the policy, as the command center asks (ADR-0022)."""
    key = None if session_only else _with_key(context, "human")
    blocker = resolve(blocker, "BLK", [r.id for r in context.read() if r.kind == "blocker"])
    in_session = _deciding_session(context, blocker, decision) if session_only else None
    done = decide_blocker(context.project, key, blocker, decision, reason, show=context.report.note, session=in_session)
    if done["written"] and in_session is not None:
        end_if_spent(context, in_session)
    data = {name: done[name] for name in ("blocker", "decision", "record", "written", "task", "run")}
    go_on = command(context.command(f"run {done['task']}" if decision == "retry" else f"approve task {done['task']}"))
    if not done["written"]:
        context.report.show(f"the decision {done['record']} ({decision}) on {blocker} exists already; nothing was written"
                            + _pushed_or_not(done["pushed"]))
        return Result("nothing_to_do", data, go_on)
    context.report.show(f"decision {done['record']} written in commit {done['commit']}; the records branch is pushed", "green")
    return Result("done", data, go_on)


def _deciding_session(context: Context, blocker_id: str, decision: str):
    """The session a decision on this blocker is signed with (ADR-0022). Never one that would let a plan go on beyond its
    budget: a blocker budget_exceeded is decided with the human key (SR-056)."""
    blocker = next(r for r in context.read() if r.id == blocker_id)
    again = command(context.command(f'decide {blocker_id} {decision} --note "<why>"'))
    if blocker.data["reason"]["code"] == "budget_exceeded":
        raise Refused("outside_policy", f"the blocker {blocker_id} says the budget of a plan is used up; a session never decides "
                                        "beyond the budget per plan, and nothing was signed", again)
    return _session_for(context, "decision", again, task=blocker.data["affects"]["task"])


def merge(context: Context, run: str) -> Result:
    """Merges the approved change of a run (FR-032)."""
    key = _with_key(context, "recording")
    run = _run_of(context, run)
    view = context.view(run)

    def merged_before() -> Result | None:
        commit = views.merge_commit(context.project, view)
        if commit is None:
            return None
        context.report.show(f"the change {view.head} of {run} is merged already, in {commit}; nothing was merged")
        return Result("nothing_to_do", {"run": run, "task": view.task, "merged": True, "action": "merged already", "reasons": [],
                                        "written": [], "pull_request": None, "merge_commit": commit},
                      default_branch.after_a_merge(context))

    if (before := merged_before()) is not None:
        return before
    try:
        step = merge_change(context.project, context.github, key, run, context.read())
    except PlanPaused as exc:
        raise Refused("plan_paused", str(exc), command(context.command(f"plan resume {exc.plan}"))) from None
    except ChangeRefused as exc:
        subprocess.run([program("git"), "-C", str(context.project), "fetch", "--quiet", "--no-tags", REMOTE, "main"],
                       stdin=subprocess.DEVNULL, capture_output=True)
        if (before := merged_before()) is not None:
            return before
        raise Refused("change_refused", str(exc), _after_a_refused_change(context, view, str(exc))) from None
    data = {"run": run, "task": view.task, "merged": step.merged, "action": step.action, "reasons": list(step.reasons),
            "written": list(step.written), "pull_request": step.pull_request, "merge_commit": None}
    context.report.show(step.action, "green" if step.merged and not step.reasons else "red")
    for reason in step.reasons:
        context.report.show(f"  - {reason}")
    if step.merged and not step.reasons:
        return Result("done", data, default_branch.after_a_merge(context))
    if step.written:
        code = step.action.removeprefix("blocker written: ")
        return Result("refused", data, _decide_command(context, step.written[0]), {"code": code, "text": "; ".join(step.reasons)})
    lost = not step.merged and view.approvals and not _still_counts(context, view.approvals)
    return Result("refused", data, command(context.command(f"approve change {run}")) if lost else
                  _after_refused_merge(context, step, f"merge {run}"),
                  {"code": "merged_tree_differs" if step.merged else "merge_refused",
                   "text": f"{step.action}: " + "; ".join(step.reasons)})


def _after_refused_merge(context: Context, step, again: str) -> dict[str, str] | None:
    """What lifts the refusal of a merge."""
    text = " ".join(step.reasons)
    if "bring them together" in text:
        return command(context.git_command("pull --ff-only origin main"))
    if "is still running" in text or "has not run" in text:
        return action(f"wait until verify-trusted and approval-gate are green on the pull request, then: {shell.in_words(context.command(again))}")
    blocker = re.search(r"the blocker (BLK-\S+) says", step.action)
    if blocker:
        return _decide_command(context, blocker.group(1))
    return command(context.command("status"))


def merge_owner(context: Context, branch: str) -> Result:
    """Merges a change of the owner (ADR-0009). It takes no key."""
    guard.require()                                        # it takes no key, but it merges
    try:
        step = merge_owner_change(context.project, context.github, branch, context.name)
    except ChangeRefused as exc:
        raise Refused("change_refused", f"nothing merged: {exc}",
                      action(f"an owner change needs an open pull request of a branch owner/<topic>: {shell.in_words(shell.line(f'gh pr list --repo {context.name}'))}")) from None
    data = {"branch": branch, "merged": step.merged, "action": step.action, "reasons": list(step.reasons),
            "pull_request": step.pull_request}
    context.report.show(step.action, "green" if step.merged and not step.reasons else "red")
    for reason in step.reasons:
        context.report.show(f"  - {reason}")
    if step.merged and not step.reasons:
        return Result("done", data, default_branch.after_a_merge(context))
    return Result("refused", data, _after_refused_merge(context, step, f"merge owner {branch}"),
                  {"code": "merge_refused", "text": f"{step.action}: " + "; ".join(step.reasons)})
