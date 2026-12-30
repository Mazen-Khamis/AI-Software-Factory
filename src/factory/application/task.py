"""The work on one task: approve its states, start a run and follow it to its evidence or blocker, resume, verify."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Callable

from factory import plan as plan_module
from factory.application import default_branch, stops, views
from factory.application.context import _task, Context, Result, resolve
from factory.application.errors import Refused, action, command
from factory.application.intent import _alone_with, _approve_draft, _from_words
from factory.application.keys import _session_for, _with_key
from factory.application.session import end_if_spent
from factory.application.recording import (
    _decide_command, _pushed_or_not, adapter_name as _adapter_name, approve_states, NO_ANSWER, not_with_a_draft, REMOTE, state_lines,
    states_shown, STILL_OPEN,
)
from factory.runs import RunController, StartedRun
from factory.runs import Refused as StartRefused
from factory.status import Permitted, Waiting, start_permission
from factory.verification import Verification, awaiting_verification

from factory.application import seams


RUNNING = ("nothing: the run is running", "termination requested")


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
    (adapter contract, 4.4). With `keep_waiting` false it looks once. A
    platform that does not answer is asked again for some minutes.
    """
    patience = default_branch.Patience(controller.clock)
    while True:
        step = controller.advance(run, patient=patience.lasts if keep_waiting else lambda: False)
        on_step(step)
        if not step.action.startswith((*STILL_OPEN, NO_ANSWER)) or not keep_waiting:
            return step
        if not step.action.startswith(NO_ANSWER):
            patience.over()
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


def _run_of(context: Context, text: str) -> str:
    return resolve(text, "RUN", [r.data["run"] for r in context.read() if r.kind == "workorder"])


def _blocker_text(context: Context, blocker_id: str) -> tuple[str, str]:
    blocker = next(r for r in context.read() if r.kind == "blocker" and r.id == blocker_id)
    return blocker.data["reason"]["code"], blocker.data["reason"]["text"]


def _after_a_refused_start(context: Context, task: str, reasons) -> dict[str, str]:
    """What lifts the refusal of a start, read from its first reason that names something to do."""
    for reason in reasons:
        blocker = re.search(r"open blocker (BLK-\d{8}T\d{6}Z-[0-9a-f]{6})", reason)
        if blocker:
            return _decide_command(context, blocker.group(1))
        run = re.search(r"\b(RUN-\d{8}T\d{6}Z-[0-9a-f]{6})\b", reason)
        if run:
            return command(context.command(f"resume {run.group(1)}"))
        if "was abandoned" in reason:
            return command(context.command(f"approve task {task}"))
        if "bring them together" in reason:
            return command(context.git_command("pull --ff-only origin main"))
    return action("lift what the refusal names, then run the same command again")


def _next_of_phase(context: Context, view: views.RunView, phase: str) -> dict[str, str] | None:
    """What the owner most likely does next with a run in this phase."""
    if phase in (views.AGENT, views.VERIFICATION):
        return command(context.command(f"resume {view.run}"))
    if phase == views.REVIEW:
        return command(context.command(f"approve change {view.run}"))
    if phase == views.TO_MERGE:
        return command(context.command(f"merge {view.run}"))
    if phase == views.DECISION:
        return _decide_command(context, view.open_blockers[0].id)
    return context.next_from_inbox()


def approve_task(context: Context, task: str, note: str | None = None, *, again: bool = False, from_draft: str | None = None,
                 poll: float = 30, session_only: bool = False, draft_head: str | None = None, shown: str | None = None) -> Result:
    """Approves the states of a task (FR-030), also again with `--again`; with --session in a session (ADR-0022); `shown`: `states_shown`."""
    key = None if session_only else _with_key(context, "human")
    typed_from = _from_words(from_draft, draft_head)
    task = _task(task)
    in_session = None
    if session_only:
        typed = f"approve task {task}{typed_from}"
        in_session = _session_for(context, "states", command(context.command(typed)), task=task)
    if from_draft:
        not_with_a_draft(shown)
        with _alone_with(context, from_draft):
            result = _approve_draft(context, key, task, from_draft, draft_head, note, poll, in_session)
    else:
        result = _approve_states(context, key, task, note, again, in_session, shown)
    if in_session is not None and result.data["written"]:
        end_if_spent(context, in_session)
    return result


def _approve_states(context: Context, key, task: str, note: str | None, again: bool, in_session,
                    shown: str | None) -> Result:
    # `--again` is the owner's explicit decision for another attempt of the task: `run` starts a new attempt
    # once the newest approval of the current states is another one than the one the latest run started from.
    # What is signed is shown as for every signature.
    done = approve_states(context.project, key, task, note, show=context.report.note, again=again, session=in_session,
                          shown=states_shown(shown, context.head, lambda commit: state_lines(context.project, commit, task)))
    data = {**{key_: done[key_] for key_ in ("task", "approval", "written", "covers")}, "again": again}
    go_on = command(context.command(f"run {task}"))
    if not done["written"]:
        context.report.show(f"approval {done['approval']} of the current states of {task} exists already; nothing was written"
                            + _pushed_or_not(done["pushed"]))
        return Result("nothing_to_do", data, go_on)
    context.report.show(f"approval {done['approval']} written in commit {done['commit']}; the records branch is pushed", "green")
    if again:
        context.report.show(f"asked for with --again: the next run of {task} is a new attempt")
    return Result("done", data, go_on)


class Follower:
    """Tells the owner where a run is while the core is asked again and again (section 5, "Waiting")."""

    def __init__(self, context: Context, line) -> None:
        self.session, self.line, self.steps = context, line, []

    def __call__(self, step) -> None:
        written = list(getattr(step, "written", ()))
        if not self.steps or self.steps[-1]["action"] != step.action or written:
            self.steps.append({"action": step.action, "written": written})
        action_ = step.action
        if action_.startswith("waiting"):
            self.line.to("verifying", action_.removeprefix("waiting: "))
        elif action_.startswith(RUNNING):
            self.line.to("running", "" if action_.endswith("running") else action_)
        elif action_.startswith((*STILL_OPEN, NO_ANSWER)):
            self.line.to("pending", "" if action_.endswith("pending") else action_)
        elif getattr(step, "branch", None):
            self.line.to("collecting", action_)
        else:
            self.line.line(f"{step.run_id}  {action_}")


def _follow(context: Context, key, run: str, *, agent: bool, wait: float) -> Result:
    """Continue a run in whatever phase it is, to its evidence or blocker (section 4.1)."""
    context.run = run
    view = context.view(run)
    phase = context.phase(view)
    order = view.order.data
    if phase not in (views.AGENT, views.VERIFICATION) or (phase == views.AGENT and not agent):
        return _followed(context, view, phase, [], moved=False, agent=agent)
    started = datetime.strptime(order["created"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()
    with context.report.waiting(run, order["limits"]["time_minutes"], started) as line:
        follower = Follower(context, line)
        try:
            if phase == views.AGENT:
                controller = context.controller(order["adapter"], key)
                follow_agent(controller, run, wait, follower)
                view = context.view(run)
            if view.record is not None and any(r.id == run for r in awaiting_verification(context.read())):
                verification = Verification(context.project, context.records, context.github, key, context.clock)
                follow_verification(verification, run, wait, follower)
        finally:
            line.stop()
    context.records.push_records(REMOTE, signing_key=key)
    view = context.view(run)
    return _followed(context, view, context.phase(view), follower.steps, moved=True, agent=agent)


def _followed(context: Context, view: views.RunView, phase: str, steps: list, *, moved: bool, agent: bool) -> Result:
    """The answer of `run`, `resume` and `verify` for a run in this phase."""
    report, run = context.report, view.run
    blocker = view.open_blockers[0].id if view.open_blockers else None
    data = {"task": view.task, "run": run, "work_order": view.order.id, "phase": phase, "steps": steps,
            "evidence": view.passed[-1].id if view.passed else None, "blocker": blocker}
    go_on = _next_of_phase(context, view, phase)
    if phase == views.AGENT and not agent:
        raise Refused("no_run_record", f"the run {run} has no run record yet; there is nothing to verify", go_on, data)
    if not moved:
        report.show(f"the run {run} of {view.task} is {views.PHASE_TEXT[phase]}; there is nothing to follow, nothing was done")
        return Result("nothing_to_do", data, go_on)
    if phase == views.DECISION:
        code, text = _blocker_text(context, blocker)
        report.show(f"blocker {blocker} written: {code}", "red")
        report.show(text)
        return Result("refused", data, go_on, {"code": code, "text": text})
    if phase == views.REVIEW:
        report.show(f"evidence {data['evidence']} written: passed; the change {view.head} of {view.task} waits for your approval", "green")
    else:
        report.show(f"the run {run} of {view.task} is {views.PHASE_TEXT[phase]}")
    return Result("done", data, go_on)


def _earlier_attempt(context: Context, found: list, task: str, permission) -> views.RunView | None:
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
        plan = plan_module.read_plan(context.project, context.head, plan_id)
        if isinstance(plan_module.follow_up(context.project, found, task, permission.approval_id, plan, context.head), plan_module.FollowUp):
            return None
    return latest


def run(context: Context, task: str, *, no_wait: bool = False, poll: float = 30) -> Result:
    """Writes the work order, starts the agent and follows the run to its evidence or blocker (FR-060)."""
    task = _task(task)
    with stops.recorded(context, task, f"run {task}") as following:
        return _run(context, task, no_wait, poll, following)


def _run(context: Context, task: str, no_wait: bool, poll: float, following: stops.Following) -> Result:
    key = following.key = _with_key(context, "recording")
    head = context.head
    found = context.read()
    context.known_runs = {r.data["run"] for r in found if r.kind == "workorder"}
    permission = start_permission(found, context.project, head, task)
    earlier = _earlier_attempt(context, found, task, permission)
    if earlier is not None:
        phase = context.phase(earlier)
        context.report.show(f"the run {earlier.run} of {task} exists already ({views.PHASE_TEXT[phase]}); nothing was started. "
                            "A new start needs a decision retry, a rejection of its change, or a new approval of the states.")
        data = {"task": task, "run": earlier.run, "work_order": earlier.order.id, "phase": phase, "steps": [],
                "evidence": earlier.passed[-1].id if earlier.passed else None,
                "blocker": earlier.open_blockers[0].id if earlier.open_blockers else None}
        go_on = _next_of_phase(context, earlier, phase)
        if phase == views.ENDED or phase == views.CLOSED:      # decided `abandon`: only a new approval starts it again
            go_on = command(context.command(f"approve task {task}"))
        return Result("nothing_to_do", data, go_on)

    if no_wait:
        return _start(context, key, task, head, None)
    with following.alone():              # from the start on: the server carries on a run that nobody follows
        return _start(context, key, task, head, poll)


def _start(context: Context, key, task: str, head: str, poll: float | None) -> Result:
    """Starts the task and follows its run; without `poll` it returns after the start."""
    context.task = task
    started = context.controller(_adapter_name(context, head), key, check_project=True).start_task(task, head)
    if isinstance(started, Waiting):
        raise Refused("not_approved", f"the task {task} waits for an approval of its states: " + "; ".join(started.reasons),
                      command(context.command(f"approve task {task}")))
    if isinstance(started, StartRefused):
        if started.blocker_id:
            go_on = _decide_command(context, started.blocker_id)
        else:
            go_on = _after_a_refused_start(context, task, started.reasons)
        raise Refused("start_refused", f"the start of {task} was refused: " + "; ".join(started.reasons), go_on,
                      {"task": task, "run": started.run_id, "work_order": started.work_order_id, "phase": views.DECISION
                       if started.blocker_id else None, "steps": [], "evidence": None, "blocker": started.blocker_id})
    assert isinstance(started, StartedRun)
    context.run = started.run_id
    context.report.note(f"work order {started.work_order_id} written; run {started.run_id} of {task} dispatched once")
    if started.unresolved:
        context.report.note(f"the answer to the start is not known yet (blocker {started.unresolved})", "yellow")
    if poll is None:
        view = context.view(started.run_id)
        return Result("done", {"task": task, "run": view.run, "work_order": view.order.id, "phase": context.phase(view),
                               "steps": [], "evidence": None, "blocker": started.unresolved},
                      command(context.command(f"resume {view.run}")))
    return _follow(context, key, started.run_id, agent=True, wait=poll)


def resume(context: Context, run: str, poll: float = 30) -> Result:
    """Follows a run that was started and not followed to its end, to its evidence or blocker."""
    return _followed_alone(context, run, "resume", agent=True, poll=poll)


def verify(context: Context, run: str, poll: float = 30) -> Result:
    """Follows the verification of a completed run to its evidence: `resume`, limited to the verification phase."""
    return _followed_alone(context, run, "verify", agent=False, poll=poll)


def _followed_alone(context: Context, run: str, word: str, *, agent: bool, poll: float) -> Result:
    with stops.recorded(context, lambda: context.view(_run_of(context, run)).task, f"{word} {run}") as following:
        key = following.key = _with_key(context, "recording")
        with following.alone():
            return _follow(context, key, _run_of(context, run), agent=agent, wait=poll)
