"""The work on one task: `approve task`, `run`, `approve change`, `reject`, `decide`, `merge`, `merge owner`, `resume` and `verify`."""

from __future__ import annotations

import re
import subprocess
from datetime import datetime, timezone
from typing import Any, Callable

from factory import plan as plan_module, session as session_module
from factory.application import guard, views
from factory.application.errors import Refused, Usage, action, command
from factory.merge import REASON_LENGTH, ChangeRefused, Merge
from factory.records import new_record_id
from factory.runs import RunController, StartedRun
from factory.runs import Refused as StartRefused
from factory.status import Permitted, Waiting, start_permission
from factory.verification import Verification, awaiting_verification
from factory.cli.commands._shared import (
    _adapter_name,
    _decide_command,
    _human,
    _now,
    _open_session,
    _person_present,
    _pushed_or_not,
    _task,
    _time,
    _with_key,
    _write,
    approve_change,
    approve_states,
    merge_change,
    merge_owner_change,
    push_if_ahead,
    records_of,
    REMOTE,
    resolve,
    Result,
    Session,
    STILL_OPEN,
    unpushed,
)
from factory.cli.commands.intent import _approve_draft

# The names the tests replace (`monkeypatch.setattr(commands, …)`) are looked up on the package at the time
# of the call, so that a replacement reaches every module of the package.
from factory.cli import commands as seams


DECISIONS = ("retry", "abandon")                     # the decisions the record formats allow
RUNNING = ("nothing: the run is running", "termination requested")


def decide_blocker(repo_dir, key, blocker_id: str, decision: str, reason: str,
                   show: Callable[[str], None] = print) -> dict[str, Any]:
    """Decide on a blocker with the human key, and push the records branch (FR-066).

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
    principal = _human(records, key)
    show(f"signs: the decision {decision} on the blocker {blocker_id}, as {principal}")
    show(f"blocker: {blocker['reason']['code']} - {blocker['reason']['text']}")
    show(f"affects: {blocker['affects']}")
    show(f"reason: {reason.strip()}")
    now = _now()
    record = {"schema": "factory/decision/1", "id": new_record_id("DEC", [r.id for r in found], now), "created": _time(now),
              "by": principal, "blocker": blocker_id, "decision": decision, "reason": reason.strip()}
    commit = _write(records, record, f"decisions/{record['id']}.yaml", key)
    records.push_records(REMOTE)
    return {**result, "record": record["id"], "written": True, "commit": commit, "pushed": True}


def reject_change(repo_dir, github, key, run: str, reason: str, *, session=None, default_head=None, clock=None):
    """Reject the change of a run with the human key, or with the session key of an open session (FR-034). Returns the step of the core."""
    return Merge(repo_dir, records_of(repo_dir), github, clock).reject_change(run, key, reason, session=session,
                                                                              default_head=default_head)


def step_lines(step) -> list[str]:
    """What one step of the core did, as lines for the owner: the action, the records written, the pull request.

    A line is left out when there is nothing to say on it; the reasons of a refusal follow, one line each.
    """
    lines = [step.action]
    written = tuple(getattr(step, "written", ()) or ())
    if written:
        lines.append(f"records written: {', '.join(written)}")
    if getattr(step, "branch", None):
        lines.append(f"task branch: {step.branch}")
    if getattr(step, "pull_request", None) is not None:
        lines.append(f"pull request: {step.pull_request}")
    lines += [f"  - {reason}" for reason in getattr(step, "reasons", ())]
    return lines


def follow_agent(controller: RunController, run: str, wait: float = 30, on_step: Callable[[Any], None] = print,
                 pause: Callable[[float], None] | None = None, keep_waiting: bool = True):
    """Look at a run until it has ended: package, task branch, run record, or a blocker. Returns the last step.

    Never dispatches a second time: the core asks the adapter for the run by
    its identifier, and the adapter finds a dispatched run by its name
    (adapter contract, 4.4). With `keep_waiting` false it looks once.
    """
    while True:
        step = controller.advance(run)
        on_step(step)
        if not step.action.startswith(STILL_OPEN) or not keep_waiting:
            return step
        (pause or seams.sleep)(wait)


def follow_verification(verification: Verification, run: str, wait: float = 30, on_step: Callable[[Any], None] = print,
                        pause: Callable[[float], None] | None = None, keep_waiting: bool = True):
    """Look at the verification of a completed run until it is recorded: evidence, or a blocker. Returns the last step.

    Never starts a second verification run: the core opens the pull request
    only if none is open, and finds the run of `verify-trusted` by its name
    (github-and-ci.md, 4.3).
    """
    while True:
        step = verification.advance(run)
        on_step(step)
        if not step.action.startswith("waiting") or not keep_waiting:
            return step
        (pause or seams.sleep)(wait)


def _run_of(session: Session, text: str) -> str:
    return resolve(text, "RUN", [r.data["run"] for r in session.read() if r.kind == "workorder"])


def _approving_key(session: Session, session_only: bool = False) -> tuple[str | None, session_module.OpenSession | None]:
    """The key an approval of a change is signed with: the session key while a session is open, else the human key.

    The guard and the terminal come first in both cases (ADR-0013, point 6,
    RC-005). The path of the human key is not asked for while
    a session is open. With `session_only` the human key is never asked for.
    """
    if session_only:
        return None, _session_only(session, command(session.command("session open")))
    _person_present("human")
    opened = _open_session(session)
    if opened is None:
        return session.config.key("human"), None
    return None, opened


def _rejecting_key(session: Session, args) -> tuple[str | None, session_module.OpenSession | None]:
    """The key a rejection is signed with: the human key, or with --session the key of an open session (RC-005, O-8).

    The reason is checked first, before any key is asked for: plain text the
    human types, not empty and at most REASON_LENGTH characters.
    """
    if not isinstance(args.reason, str) or not args.reason.strip():
        raise Usage("reason_missing", "a rejection needs its reason: --reason \"<why>\"")
    if len(args.reason.strip()) > REASON_LENGTH:
        raise Usage("reason_too_long", f"the reason of a rejection has at most {REASON_LENGTH} characters; "
                                       f"this one has {len(args.reason.strip())}")
    if args.session:
        return None, _session_only(session, command(session.command(f'reject {args.run} --reason "<why>"')))
    return _with_key(session, "human"), None


def _session_only(session: Session, without_a_session: dict[str, str]) -> session_module.OpenSession:
    """The open session that --session signs with, the way of the command center (FR-174, proposed).

    The human key is never asked for: without an open session the command is
    refused, and `without_a_session` is the next step. No terminal is needed:
    the session key asks nobody for anything.
    """
    guard.require()
    opened = _open_session(session)
    if opened is None:
        raise Refused("no_session", "no session is open; --session signs with the key of an open session only, never with "
                                    "the human key, and nothing was signed", without_a_session)
    return opened


def _blocker_text(session: Session, blocker_id: str) -> tuple[str, str]:
    blocker = next(r for r in session.read() if r.kind == "blocker" and r.id == blocker_id)
    return blocker.data["reason"]["code"], blocker.data["reason"]["text"]


def _after_a_refused_change(session: Session, view: views.RunView, text: str) -> dict[str, str]:
    """What lifts the refusal of an approval, a rejection or a merge of the change of a run.

    Never the inbox: the next step is about this run. A run that is still
    followed or blocked is followed or decided first; a rejected change is
    final; for everything else the table of runs shows what the refusal names.
    """
    phase = session.phase(view)
    if phase in (views.AGENT, views.VERIFICATION, views.DECISION):
        return _next_of_phase(session, view, phase)
    if "was rejected" in text or phase == views.REJECTED:
        return action(f"a rejection is not taken back; a new attempt of the task starts with: {session.command('run ' + view.task)}")
    return command(session.command("status"))


def _after_a_refused_start(session: Session, task: str, reasons) -> dict[str, str]:
    """What lifts the refusal of a start, read from its first reason that names something to do."""
    for reason in reasons:
        blocker = re.search(r"open blocker (BLK-\d{8}T\d{6}Z-[0-9a-f]{6})", reason)
        if blocker:
            return _decide_command(session, blocker.group(1))
        run = re.search(r"\b(RUN-\d{8}T\d{6}Z-[0-9a-f]{6})\b", reason)
        if run:
            return command(session.command(f"resume {run.group(1)}"))
        if "was abandoned" in reason:
            return command(session.command(f"approve task {task}"))
        if "bring them together" in reason:
            return command(session.git_command("pull --ff-only origin main"))
    return action("lift what the refusal names, then run the same command again")


def _next_of_phase(session: Session, view: views.RunView, phase: str) -> dict[str, str] | None:
    """What the owner most likely does next with a run in this phase."""
    if phase in (views.AGENT, views.VERIFICATION):
        return command(session.command(f"resume {view.run}"))
    if phase == views.REVIEW:
        return command(session.command(f"approve change {view.run}"))
    if phase == views.TO_MERGE:
        return command(session.command(f"merge {view.run}"))
    if phase == views.DECISION:
        return _decide_command(session, view.open_blockers[0].id)
    return session.next_from_inbox()


# ------------------------------------------------------------ the human key

def approve_task(session: Session, args) -> Result:
    """Approves the states of a task (FR-030); with `--again` also when an approval of these states exists."""
    key = _with_key(session, "human")
    # `--again` is the owner's explicit decision for another attempt of the task: `run` starts a new attempt
    # once the newest approval of the current states is another one than the one the latest run started from.
    # What is signed is shown as for every signature.
    task = _task(args.task)
    if getattr(args, "from_draft", None):
        return _approve_draft(session, key, task, args)
    again = bool(getattr(args, "again", False))
    done = approve_states(session.project, key, task, args.note, show=session.out.note, again=again)
    data = {**{key_: done[key_] for key_ in ("task", "approval", "written", "covers")}, "again": again}
    go_on = command(session.command(f"run {task}"))
    if not done["written"]:
        session.out.show(f"approval {done['approval']} of the current states of {task} exists already; nothing was written"
                         + _pushed_or_not(done["pushed"]))
        return Result("nothing_to_do", data, go_on)
    session.out.show(f"approval {done['approval']} written in commit {done['commit']}; the records branch is pushed", "green")
    if again:
        session.out.show(f"asked for with --again: the next run of {task} is a new attempt")
    return Result("done", data, go_on)


def approve_change_command(session: Session, args) -> Result:
    """Approves the change of a run with its evidence (FR-033); with --session only in a session, as the command center asks."""
    key, in_session = _approving_key(session, args.session)
    run = _run_of(session, args.run)
    view = session.view(run)
    passed = view.passed
    existing = [a for a in view.approvals if passed and a.data["covers"][0].get("evidence") == passed[-1].id]
    if existing and not unpushed(session.project):
        # Written and pushed before: the repeat writes nothing and does not touch GitHub, not even to start the
        # gate again. A record that was written and not pushed goes on below: the core pushes it and starts the gate.
        session.out.show(f"approval {existing[-1].id} of the change of {run} exists already; nothing was written"
                         + _pushed_or_not(False))
        return Result("nothing_to_do", _change_data(view, existing[-1].id, False, None), _next_of_phase(session, view, session.phase(view)))
    if view.head and passed and not existing and not view.rejections:
        principal = _human(session.records, key) if in_session is None else in_session.principal
        session.out.note(f"signs: approval of the change of {run} ({view.task}), as {principal}"
                         + (f" (session {in_session.id}, without the passphrase)" if in_session else ""))
        session.out.note(f"approves: change {view.task} commit {view.head} evidence {passed[-1].id}")
        session.out.note(f"read the change first: gh pr diff --repo {session.name} <number of its pull request>")
    try:
        step = approve_change(session.project, session.github, key, run, args.note, session=in_session,
                              default_head=session.head if in_session else None, clock=session.clock)
    except ChangeRefused as exc:
        if existing:                                       # approved before, and its pull request is no longer open
            session.out.show(f"approval {existing[-1].id} exists already; {exc}")
            return Result("nothing_to_do", _change_data(view, existing[-1].id, False, None), _next_of_phase(session, view, session.phase(view)))
        raise Refused("change_refused", str(exc), _after_a_refused_change(session, view, str(exc))) from None
    view = session.view(run)
    approval = step.written[0] if step.written else view.approvals[-1].id
    session.out.show(step.action, "green" if step.written else None)
    data = _change_data(view, approval, bool(step.written), step.pull_request)
    go_on = command(session.command(f"merge {run}"))
    session.out.show("approval-gate runs again on the pull request; the merge needs it green")
    return Result("done" if step.written else "nothing_to_do", data, go_on)


def _change_data(view: views.RunView, record: str | None, written: bool, pull_request: int | None) -> dict[str, Any]:
    return {"run": view.run, "task": view.task, "commit": view.head, "record": record, "written": written,
            "evidence": view.passed[-1].id if view.passed else None, "pull_request": pull_request}


def reject(session: Session, args) -> Result:
    """Rejects the change of a run (FR-034); with --session with the session key, as the command center asks (RC-005, O-8)."""
    key, in_session = _rejecting_key(session, args)
    run = _run_of(session, args.run)
    view = session.view(run)
    if view.rejections:
        pushed = push_if_ahead(session.records, session.project)
        session.out.show(f"rejection {view.rejections[-1].id} of the commit {view.head} exists already; nothing was written"
                         + _pushed_or_not(pushed))
        go_on = session.next_from_inbox()
        if pushed:                                         # the call that wrote it stopped before it closed the pull request
            session.out.show("the rejection was written by a call that did not finish: its pull request may still be open")
            go_on = command(session.command("status"))
        return Result("nothing_to_do", _change_data(view, view.rejections[-1].id, False, None), go_on)
    if view.head:
        principal = _human(session.records, key) if in_session is None else in_session.principal
        session.out.note(f"signs: rejection of the change of {run} ({view.task}), as {principal}"
                         + (f" (session {in_session.id}, without the passphrase)" if in_session else ""))
        session.out.note(f"rejects: change {view.task} commit {view.head}"
                         + (f" evidence {view.passed[-1].id}" if view.passed else ""))
        session.out.note(f"reason: {args.reason.strip()}")
    try:
        step = reject_change(session.project, session.github, key, run, args.reason, session=in_session,
                             default_head=session.head if in_session else None, clock=session.clock)
    except ChangeRefused as exc:
        raise Refused("change_refused", str(exc), _after_a_refused_change(session, view, str(exc))) from None
    session.out.show(step.action, "green")
    return Result("done", _change_data(view, step.written[0], True, step.pull_request), session.next_from_inbox())


def decide(session: Session, args) -> Result:
    """Decides a blocker (FR-066)."""
    key = _with_key(session, "human")
    blocker = resolve(args.blocker, "BLK", [r.id for r in session.read() if r.kind == "blocker"])
    done = decide_blocker(session.project, key, blocker, args.decision, args.note, show=session.out.note)
    data = {name: done[name] for name in ("blocker", "decision", "record", "written", "task", "run")}
    go_on = command(session.command(f"run {done['task']}" if args.decision == "retry" else f"approve task {done['task']}"))
    if not done["written"]:
        session.out.show(f"the decision {done['record']} ({args.decision}) on {blocker} exists already; nothing was written"
                         + _pushed_or_not(done["pushed"]))
        return Result("nothing_to_do", data, go_on)
    session.out.show(f"decision {done['record']} written in commit {done['commit']}; the records branch is pushed", "green")
    return Result("done", data, go_on)


# -------------------------------------------------------- the recording key

class Follower:
    """Tells the owner where a run is while the core is asked again and again (section 5, "Waiting")."""

    def __init__(self, session: Session, line) -> None:
        self.session, self.line, self.steps = session, line, []

    def __call__(self, step) -> None:
        written = list(getattr(step, "written", ()))
        if not self.steps or self.steps[-1]["action"] != step.action or written:
            self.steps.append({"action": step.action, "written": written})
        action_ = step.action
        if action_.startswith("waiting"):
            self.line.to("verifying", action_.removeprefix("waiting: "))
        elif action_.startswith(RUNNING):
            self.line.to("running", "" if action_.endswith("running") else action_)
        elif action_.startswith(STILL_OPEN):
            self.line.to("pending", "" if action_.endswith("pending") else action_)
        elif getattr(step, "branch", None):
            self.line.to("collecting", action_)
        else:
            self.line.line(f"{step.run_id}  {action_}")


def _follow(session: Session, key, run: str, *, agent: bool, wait: float) -> Result:
    """Continue a run in whatever phase it is, to its evidence or blocker (section 4.1)."""
    session.run = run
    view = session.view(run)
    phase = session.phase(view)
    order = view.order.data
    if phase not in (views.AGENT, views.VERIFICATION) or (phase == views.AGENT and not agent):
        return _followed(session, view, phase, [], moved=False, agent=agent)
    started = datetime.strptime(order["created"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()
    with session.out.waiting(run, order["limits"]["time_minutes"], started) as line:
        follower = Follower(session, line)
        try:
            if phase == views.AGENT:
                controller = session.controller(order["adapter"], key)
                follow_agent(controller, run, wait, follower)
                view = session.view(run)
            if view.record is not None and any(r.id == run for r in awaiting_verification(session.read())):
                verification = Verification(session.project, session.records, session.github, key, session.clock)
                follow_verification(verification, run, wait, follower)
        finally:
            line.stop()
    session.records.push_records(REMOTE, signing_key=key)
    view = session.view(run)
    return _followed(session, view, session.phase(view), follower.steps, moved=True, agent=agent)


def _followed(session: Session, view: views.RunView, phase: str, steps: list, *, moved: bool, agent: bool) -> Result:
    """The answer of `run`, `resume` and `verify` for a run in this phase."""
    out, run = session.out, view.run
    blocker = view.open_blockers[0].id if view.open_blockers else None
    data = {"task": view.task, "run": run, "work_order": view.order.id, "phase": phase, "steps": steps,
            "evidence": view.passed[-1].id if view.passed else None, "blocker": blocker}
    go_on = _next_of_phase(session, view, phase)
    if phase == views.AGENT and not agent:
        raise Refused("no_run_record", f"the run {run} has no run record yet; there is nothing to verify", go_on, data)
    if not moved:
        out.show(f"the run {run} of {view.task} is {views.PHASE_TEXT[phase]}; there is nothing to follow, nothing was done")
        return Result("nothing_to_do", data, go_on)
    if phase == views.DECISION:
        code, text = _blocker_text(session, blocker)
        out.show(f"blocker {blocker} written: {code}", "red")
        out.show(text)
        return Result("refused", data, go_on, {"code": code, "text": text})
    if phase == views.REVIEW:
        out.show(f"evidence {data['evidence']} written: passed; the change {view.head} of {view.task} waits for your approval", "green")
    else:
        out.show(f"the run {run} of {view.task} is {views.PHASE_TEXT[phase]}")
    return Result("done", data, go_on)


def _earlier_attempt(session: Session, found: list, task: str, permission) -> views.RunView | None:
    """The run of the task a new start would only repeat, or None if a start is a new attempt (principle 2).

    A start is a new attempt if the task has no work order, if the approval
    of its current states is another one than the one its latest work order
    starts from, or if the owner decided `retry` on a blocker of that run or
    rejected its change.
    """
    earlier = [view for view in views.run_views(found) if view.task == task]
    if not earlier or not isinstance(permission, Permitted):
        return None
    latest = earlier[-1]
    if latest.order.data["starts_from"]["approval"] != permission.approval_id:
        return None
    if latest.rejections or any(d is not None and d.data["decision"] == "retry" for _, d in latest.blockers):
        return None
    plan_id = plan_module.plan_of_approval(found, permission.approval_id)
    if plan_id is not None:                                      # a correction attempt or a restart of a task of a plan (RC-015)
        plan = plan_module.read_plan(session.project, session.head, plan_id)
        if isinstance(plan_module.follow_up(session.project, found, task, permission.approval_id, plan, session.head), plan_module.FollowUp):
            return None
    return latest


def run(session: Session, args) -> Result:
    """Writes the work order, starts the agent and follows the run to its evidence or blocker (FR-060)."""
    key = _with_key(session, "recording")
    task = _task(args.task)
    head = session.head
    found = session.read()
    session.known_runs = {r.data["run"] for r in found if r.kind == "workorder"}
    permission = start_permission(found, session.project, head, task)
    earlier = _earlier_attempt(session, found, task, permission)
    if earlier is not None:
        phase = session.phase(earlier)
        session.out.show(f"the run {earlier.run} of {task} exists already ({views.PHASE_TEXT[phase]}); nothing was started. "
                         "A new start needs a decision retry, a rejection of its change, or a new approval of the states.")
        data = {"task": task, "run": earlier.run, "work_order": earlier.order.id, "phase": phase, "steps": [],
                "evidence": earlier.passed[-1].id if earlier.passed else None,
                "blocker": earlier.open_blockers[0].id if earlier.open_blockers else None}
        go_on = _next_of_phase(session, earlier, phase)
        if phase == views.ENDED or phase == views.CLOSED:      # decided `abandon`: only a new approval starts it again
            go_on = command(session.command(f"approve task {task}"))
        return Result("nothing_to_do", data, go_on)

    session.task = task
    started = session.controller(_adapter_name(session, head), key, check_project=True).start_task(task, head)
    if isinstance(started, Waiting):
        raise Refused("not_approved", f"the task {task} waits for an approval of its states: " + "; ".join(started.reasons),
                      command(session.command(f"approve task {task}")))
    if isinstance(started, StartRefused):
        if started.blocker_id:
            go_on = _decide_command(session, started.blocker_id)
        else:
            go_on = _after_a_refused_start(session, task, started.reasons)
        raise Refused("start_refused", f"the start of {task} was refused: " + "; ".join(started.reasons), go_on,
                      {"task": task, "run": started.run_id, "work_order": started.work_order_id, "phase": views.DECISION
                       if started.blocker_id else None, "steps": [], "evidence": None, "blocker": started.blocker_id})
    assert isinstance(started, StartedRun)
    session.run = started.run_id
    session.out.note(f"work order {started.work_order_id} written; run {started.run_id} of {task} dispatched once")
    if started.unresolved:
        session.out.note(f"the answer to the start is not known yet (blocker {started.unresolved})", "yellow")
    if args.no_wait:
        view = session.view(started.run_id)
        return Result("done", {"task": task, "run": view.run, "work_order": view.order.id, "phase": session.phase(view),
                               "steps": [], "evidence": None, "blocker": started.unresolved},
                      command(session.command(f"resume {view.run}")))
    return _follow(session, key, started.run_id, agent=True, wait=args.poll)


def resume(session: Session, args) -> Result:
    """Follows a run that was started and not followed to its end, to its evidence or blocker."""
    key = _with_key(session, "recording")
    return _follow(session, key, _run_of(session, args.run), agent=True, wait=args.poll)


def verify(session: Session, args) -> Result:
    """Follows the verification of a completed run to its evidence: `resume`, limited to the verification phase."""
    key = _with_key(session, "recording")
    return _follow(session, key, _run_of(session, args.run), agent=False, wait=args.poll)


def merge(session: Session, args) -> Result:
    """Merges an approved change (FR-032), or with `owner` a change of the owner (ADR-0009)."""
    if args.target[0] == "owner":
        if len(args.target) != 2:
            raise Usage("argument_missing", "merge owner needs the owner branch: factory merge owner owner/<topic>")
        return _merge_owner(session, args.target[1])
    if len(args.target) != 1:
        raise Usage("argument_unexpected", "merge takes one run (factory merge RUN-…), or: factory merge owner owner/<topic>")
    key = _with_key(session, "recording")
    run = _run_of(session, args.target[0])
    view = session.view(run)
    _not_paused(session, view)
    pull = command(session.git_command("pull --ff-only origin main"))

    def merged_before() -> Result | None:
        commit = views.merge_commit(session.project, view)
        if commit is None:
            return None
        session.out.show(f"the change {view.head} of {run} is merged already, in {commit}; nothing was merged")
        return Result("nothing_to_do", {"run": run, "task": view.task, "merged": True, "action": "merged already", "reasons": [],
                                        "written": [], "pull_request": None, "merge_commit": commit},
                      pull if not _is_local(session, commit) else session.next_from_inbox())

    if (before := merged_before()) is not None:
        return before
    try:
        step = merge_change(session.project, session.github, key, run)
    except ChangeRefused as exc:
        subprocess.run(["git", "-C", str(session.project), "fetch", "--quiet", "--no-tags", REMOTE, "main"],
                       stdin=subprocess.DEVNULL, capture_output=True)
        if (before := merged_before()) is not None:
            return before
        raise Refused("change_refused", str(exc), _after_a_refused_change(session, view, str(exc))) from None
    data = {"run": run, "task": view.task, "merged": step.merged, "action": step.action, "reasons": list(step.reasons),
            "written": list(step.written), "pull_request": step.pull_request, "merge_commit": None}
    session.out.show(step.action, "green" if step.merged and not step.reasons else "red")
    for reason in step.reasons:
        session.out.show(f"  - {reason}")
    if step.merged and not step.reasons:
        return Result("done", data, pull)
    if step.written:
        code = step.action.removeprefix("blocker written: ")
        return Result("refused", data, _decide_command(session, step.written[0]), {"code": code, "text": "; ".join(step.reasons)})
    return Result("refused", data, _after_refused_merge(session, step, f"merge {run}"),
                  {"code": "merged_tree_differs" if step.merged else "merge_refused",
                   "text": f"{step.action}: " + "; ".join(step.reasons)})


def _not_paused(session: Session, view: views.RunView) -> None:
    """Nothing of a paused plan is merged until the owner resumes it (FR-182, proposed)."""
    records = session.read()
    plan_id = plan_module.plan_of_approval(records, view.order.data["starts_from"]["approval"])
    paused = plan_module.paused_by(records, plan_id) if plan_id else None
    if paused is not None:
        raise Refused("plan_paused", f"the plan {plan_id} is paused by {paused.id} ({paused.data['reason']}); nothing of it is merged "
                      "until it is resumed", command(session.command(f"plan resume {plan_id}")))


def _is_local(session: Session, commit: str) -> bool:
    return subprocess.run(["git", "-C", str(session.project), "merge-base", "--is-ancestor", commit, "refs/heads/main"],
                          stdin=subprocess.DEVNULL, capture_output=True).returncode == 0


def _after_refused_merge(session: Session, step, again: str) -> dict[str, str] | None:
    """What lifts the refusal of a merge."""
    text = " ".join(step.reasons)
    if "bring them together" in text:
        return command(session.git_command("pull --ff-only origin main"))
    if "is still running" in text or "has not run" in text:
        return action(f"wait until verify-trusted and approval-gate are green on the pull request, then: {session.command(again)}")
    blocker = re.search(r"the blocker (BLK-\S+) says", step.action)
    if blocker:
        return _decide_command(session, blocker.group(1))
    return command(session.command("status"))


def _merge_owner(session: Session, branch: str) -> Result:
    guard.require()                                        # it takes no key, but it merges
    try:
        step = merge_owner_change(session.project, session.github, branch)
    except ChangeRefused as exc:
        raise Refused("change_refused", f"nothing merged: {exc}",
                      action(f"an owner change needs an open pull request of a branch owner/<topic>: gh pr list --repo {session.name}")) from None
    data = {"branch": branch, "merged": step.merged, "action": step.action, "reasons": list(step.reasons),
            "pull_request": step.pull_request}
    session.out.show(step.action, "green" if step.merged and not step.reasons else "red")
    for reason in step.reasons:
        session.out.show(f"  - {reason}")
    if step.merged and not step.reasons:
        return Result("done", data, command(session.git_command("pull --ff-only origin main")))
    return Result("refused", data, _after_refused_merge(session, step, f"merge owner {branch}"),
                  {"code": "merge_refused", "text": f"{step.action}: " + "; ".join(step.reasons)})
