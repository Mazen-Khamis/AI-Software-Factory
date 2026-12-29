"""`plan run` (FR-182, FR-184, FR-187): works a plan off, with the reviews of its team and grade 1 in a session."""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Any, Callable

import factory.adapters
from factory import grades, plan as plan_module, role_runs, shell, use as use_module
from factory import roles as roles_module
from factory.application import default_branch, plan_run as looks, stops, views
from factory.application.answer import translate
from factory.application.context import _plan_id, Context, Result
from factory.application.errors import Environment, PlatformProblem, Refused, action, command
from factory.application.keys import _forbidden_credentials, _open_session, _with_key
from factory.application.recording import (
    _decide_command, adapter_name as _adapter_name, approve_change, merge_change, NO_ANSWER, PlanPaused, REMOTE, STILL_OPEN,
    TEST_ADAPTER,
)
from factory.application.plan_run import End
from factory.application.session import end_if_spent
from factory.merge import ChangeRefused
from factory.records import RecordError
from factory.records_branch import PushFailed
from factory.runs import StartedRun
from factory.runs import Refused as StartRefused
from factory.status import ArtifactError
from factory.verification import Verification

from factory.application import seams

NOT_ASKED = ("could not be read", "could not be published")    # in a refused start: GitHub did not answer, nothing was decided


def plan_run(context: Context, plan_name: str, poll: float = 30) -> Result:
    """Works a plan off: brings the default branch up to date, starts its tasks in order, follows their runs and
    verifications, starts the correction attempts, merges what is approved, and stops at a pause, at the budget and at every
    blocker (FR-182, FR-184). A passed change waits for the human unless it is grade 1 in a session (FR-183). It ends with an
    `End` in every case. `shown["review_waits"]` holds the runs whose review the next run retries."""
    plan_id = _plan_id(plan_name)
    with stops.recorded(context, plan_id, f"plan run {plan_id}") as following:
        return _plan_run(context, plan_id, poll, following)


def _plan_run(context: Context, plan_id: str, poll: float, following: stops.Following) -> Result:
    _roles_may_read(context, plan_id)
    key = following.key = _with_key(context, "recording")
    with following.alone():
        plan = plan_module.read_plan(context.project, context.head, plan_id)
        _role_credentials_present(context, plan, _adapter_name(context, context.head))
        context.report.note(f"plan {plan_id}: {plan_module.plain(plan['goal'])}")
        work = _Work(context, plan, key)
        end = work.off(poll)
        following.ended(end)
        if end.code not in NOT_REACHED:
            try:
                context.records.push_records(REMOTE, signing_key=key)
            except PushFailed as exc:
                end = End(looks.NO_GITHUB, f"{end.text}; the records branch could not be pushed: {exc}", end.next)
                following.ended(end)
        return work.result(end)


NOT_REACHED = (default_branch.UNREACHABLE, looks.NO_GITHUB)
APART = (default_branch.HELD, default_branch.DIRTY, default_branch.AHEAD, default_branch.DIVERGED, default_branch.ELSEWHERE)
REFUSED = (*APART, looks.NOT_OPEN)          # the ends with the outcome `refused`
STOPPED = (looks.PAUSED, looks.BLOCKED, looks.BUDGET, *REFUSED, *NOT_REACHED)    # what `stopped_by` names; the rest waits or is finished
FRESH = timedelta(seconds=30)               # how old the last fetch of the default branch may be while only runs are followed


class _Halt(Exception):
    """A pause, a blocker or the budget that came while a look was under way: nothing more is approved, merged or started."""


class _Work:
    """One `plan run`: what it did so far, and the look at the plan it repeats until nothing moves by itself."""

    def __init__(self, context: Context, plan: dict[str, Any], key: str) -> None:
        self.context, self.plan, self.key = context, plan, key
        self.verification = Verification(context.project, context.records, context.github, key, context.clock)
        self.steps, self.started, self.approved, self.merged, self.review_waits = [], [], [], [], []
        self.refused: dict[str, str] = {}           # why a task or the change of a run does not move, by its identifier
        self.state: str | None = None               # what the last look saw, in one word (`Look.state`)
        self.stop_code: str | None = None           # and what stops the plan there (`Look.stop_code`)
        self.fetched = None                         # when the default branch was fetched last
        self.patience = default_branch.Patience(context.clock)
        self.unanswered: str | None = None          # the outage that was named already

    def note(self, text: str) -> None:
        self.steps.append(text)
        self.context.report.note(text)

    def off(self, poll: float) -> End:
        """Looks at the plan again and again, and says why it ends. What fails because origin or GitHub does not answer is
        tried again for some minutes: a short outage ends no plan."""
        while True:
            try:
                end = self._look_once()
            except _Halt as halt:
                end = self._stopped(str(halt))
            except Exception as exc:
                error = translate(exc)
                if error.outcome != "platform":
                    raise
                end = End(looks.NO_GITHUB, error.text, error.next)
            if end is not None and end.code in default_branch.PASSES + NOT_REACHED:
                if not self.patience.lasts():
                    return end
                if self.unanswered != end.code:
                    self.note(f"{end.text}; trying again for {default_branch.OUTAGE.seconds // 60} minutes at most")
                self.unanswered = end.code
            elif end is not None:
                return end
            else:
                self.patience.over()
                self.unanswered = None
            seams.sleep(poll)

    def _look_once(self) -> End | None:
        """One look at the plan and what it asks for. None while something of the plan moves by itself."""
        seen = self._see()
        if seen.stop:
            return self._stopped(seen.stop)
        apart = self._follow_default_branch(seen)
        if apart is not None and apart.code == default_branch.UNREACHABLE:
            return End(apart.code, apart.text, apart.lift)          # nothing is asked of a GitHub that does not answer
        seen = self._see()
        if seen.stop:                               # it came while the default branch was fetched
            return self._stopped(seen.stop)
        in_flight = seen.in_flight
        head = self.context.head
        controller = self.context.controller(_adapter_name(self.context, head), self.key, check_project=True)
        self._follow_runs(seen, controller)
        if apart is not None:                       # runs are followed to their end; nothing starts or merges beside main
            return None if in_flight else End(apart.code, apart.text, apart.lift)
        moved = self._review(seen, head)
        if self._merge(seen):
            return None
        started = self._start(seen, controller, head)
        if isinstance(started, End):
            return started
        if in_flight or seen.merges or moved or started:
            return None
        return self._nothing_moves(seen)

    def _see(self) -> looks.Look:
        head = self.context.head
        self.read = self.context.read()
        seen = looks.look(self.context.project, self.read, head, self.plan)
        self.state, self.stop_code = seen.state(head), seen.stop_code
        return seen

    def _go_on(self) -> None:
        """Asked directly before each act: a review or GitHub may have taken minutes since the look. Raises _Halt if a pause,
        a blocker or the budget holds the plan now. While the records branch has not moved, nothing is read or checked again."""
        if self.context.read() is not self.read and (stop := self._see().stop):
            raise _Halt(stop)

    def _follow_default_branch(self, seen: looks.Look) -> default_branch.Apart | None:
        """Brings the local default branch to the one of origin: before every step that starts, grades or merges, else every
        FRESH only."""
        now = self.context.clock.now()
        acts = seen.starts or seen.merges or seen.reviews
        if not acts and self.fetched is not None and now - self.fetched < FRESH:
            return None
        before = self.context.head
        apart = default_branch.bring(self.context)
        self.fetched = now if apart is None else None
        after = self.context.head
        if after != before:
            self.note(f"{default_branch.MAIN} moved forward from {before[:7]} to {after[:7]}, as on {REMOTE}")
        return apart

    def _follow_runs(self, seen: looks.Look, controller) -> None:
        for run in seen.agent_runs:
            step = controller.advance(run, patient=self.patience.lasts)
            if step.action.startswith(NO_ANSWER):
                raise PlatformProblem(looks.NO_GITHUB, f"{run}: {step.action}")
            if step.written or not step.action.startswith(STILL_OPEN):
                self.note(f"{run}: {step.action}")
        for run in seen.verifications:
            step = self.verification.advance(run)
            if step.written or not step.action.startswith("waiting"):
                self.note(f"{run}: {step.action}")

    def _review(self, seen: looks.Look, head: str) -> bool:
        """The reviews and the grade of the passed changes. One change at a time: a merge moves the default branch, and every
        other passed change is looked at again on the new base (a restart, FR-184). Grade 1 inside a session that covers the
        plan (FR-183). True if the next look has something new to see."""
        moved, adapter = False, _adapter_name(self.context, head)
        for run in seen.reviews:
            state = _reviewed(self.context, run, self.plan, adapter, self.key, self.note, self.refused, self._go_on)
            if state == REVIEW_WAITS and run not in self.review_waits:
                self.review_waits.append(run)
            if state == REQUESTED:
                moved = True                                 # the next look starts the correction attempt
            if state == GRADE_NOW and _grade_one(self.context, run, self.plan, head, self.note, self.refused, self._go_on):
                self.approved.append(run)
                seen.merges.insert(0, run)
                return True
        return moved

    def _merge(self, seen: looks.Look) -> bool:
        """Merges the first approved change that can be merged. True if the default branch or the records moved."""
        for run in list(seen.merges):
            self._go_on()
            try:
                step = merge_change(self.context.project, self.context.github, self.key, run, self.context.read())
            except PlanPaused:                               # written in this moment: the next look names it
                return True
            except ChangeRefused as exc:                     # it may have been merged on GitHub since the last fetch
                before = self.context.head
                if default_branch.bring(self.context) is None and self.context.head != before:
                    return True
                self._not_merged(seen, run, f"nothing merged: {exc}")
                continue
            reasons = "; ".join(step.reasons)
            if step.merged and not step.reasons:
                self.merged.append(run)
                self.refused.pop(run, None)
            elif not any(word in reasons for word in ("is still running", "has not run")):
                self._not_merged(seen, run, f"{step.action}: {reasons}", say=False)
            if step.written or step.merged or run in self.refused:
                self.note(f"{run}: {step.action}" + (f" ({reasons})" if reasons else ""))
            if step.merged or step.written:                  # the next look follows the default branch, or names the blocker
                return True
        return False

    def _not_merged(self, seen: looks.Look, run: str, why: str, say: bool = True) -> None:
        if say and self.refused.get(run) != why:
            self.note(f"{run}: {why}")
        self.refused[run] = why
        seen.merges.remove(run)                              # nothing of this loop lifts it: the end names it

    def _start(self, seen: looks.Look, controller, head: str) -> End | bool:
        """Starts the tasks that may start. True if one started; an End if a refusal wrote a blocker."""
        moved = False
        for task in seen.starts:
            self._go_on()
            answer = controller.start_task(task, head)
            if isinstance(answer, StartedRun):
                self.started.append(answer.run_id)
                self.refused.pop(task, None)
                moved = True
                self.note(f"{answer.run_id} of {task} started: {self._how(answer.work_order_id)}")
            elif isinstance(answer, StartRefused) and answer.blocker_id:
                self.note(f"the start of {task} was refused: blocker {answer.blocker_id}")
                return self._stopped(f"the start of {task} wrote the blocker {answer.blocker_id}; it needs a decision")
            else:
                reasons = "; ".join(answer.reasons)
                if any(sign in reasons for sign in NOT_ASKED):
                    raise PlatformProblem(looks.NO_GITHUB, f"{task} does not start yet: {reasons}")
                if self.refused.get(task) != reasons:
                    self.note(f"{task} does not start yet: {reasons}")
                self.refused[task] = reasons
        return moved

    def _how(self, work_order: str) -> str:
        """What a started run is: the first, a correction attempt or a restart, as its work order says."""
        order = next(r.data for r in self.context.read() if r.kind == "workorder" and r.id == work_order)
        if "attempt" in order:
            return f"correction attempt {order['attempt']} after {order['after']}" + (f" (review {order['review']})" if "review" in order else "")
        return f"restart after {order['after']}" if "after" in order else "first run"

    def _stopped(self, text: str) -> End:
        """The end at a pause, at the budget or at a blocker: a decision or a resumption lifts it. Or where no role may read
        the project any more."""
        if self.stop_code == looks.NOT_OPEN:
            return End(looks.NOT_OPEN, text, BY_HAND)
        blocker = re.search(r"\b(BLK-\d{8}T\d{6}Z-[0-9a-f]{6})\b", text)
        if blocker is None:
            return End(looks.PAUSED, text, command(self.context.command(f"plan resume {self.plan['id']}")))
        reason = next(r.data["reason"]["code"] for r in self.context.read() if r.id == blocker.group(1))
        return End(looks.BUDGET if reason == looks.BUDGET else looks.BLOCKED, text, _decide_command(self.context, blocker.group(1)))

    def _nothing_moves(self, seen: looks.Look) -> End:
        """The end when nothing of the plan moves by itself any more: finished, or what the first of its tasks waits for."""
        if seen.finished:
            return End(looks.FINISHED, looks.finished_text(self.plan["id"], seen), self.context.next_from_inbox())
        waiting, again = [task for task in seen.tasks if not task.done], command(self.context.command(f"plan run {self.plan['id']}"))
        text = "; ".join(f"{task.id} waits: {self._waits_for(task)}" for task in waiting)
        if self.review_waits:                                # a review failed or was refused: the next run retries it (FR-187)
            return End(looks.REVIEW_FAILED, text, again)
        first = next((code for code, holds in (
            (looks.MERGE_REFUSED, any(t.phase == views.TO_MERGE for t in waiting)),
            (looks.START_REFUSED, any(t.id in self.refused for t in waiting)),
            (looks.APPROVAL, any(t.phase == views.REVIEW for t in waiting))) if holds), looks.WAITS)
        return End(first, text, self.context.next_from_inbox() or again)

    def _waits_for(self, task: looks.TaskLook) -> str | None:
        return self.refused.get(task.run) or self.refused.get(task.id) or task.waits_for

    def result(self, end: End) -> Result:
        """The answer of `plan run`, whatever ended it."""
        final = looks.look(self.context.project, self.context.read(), self.context.head, self.plan)
        tasks = [{"id": t.id, "phase": t.phase, "run": t.run, "attempts": t.attempts, "waits_for": self._waits_for(t)} for t in final.tasks]
        data = {"plan": self.plan["id"], "started": self.started, "approved": self.approved, "merged": self.merged, "steps": self.steps,
                "stopped_by": end.text if end.code in STOPPED else None, "end": {"code": end.code, "text": end.text},
                "state": self.state, "tasks": tasks}
        outcome = "platform" if end.code in NOT_REACHED else "refused" if end.code in REFUSED else "done"
        error = None if outcome == "done" else {"code": end.code, "text": end.text}
        return Result(outcome, data, end.next, error, shown={"review_waits": self.review_waits})


BY_HAND = action(f"run its tasks one by one with {shell.in_words('factory run TASK-NNNN')} and decide on each change yourself: "
                 "no role reviews it")


def _roles_may_read(context: Context, plan_id: str) -> None:
    """Refuses the plan run before a key, a credential or a record is touched when a role would have to read a project that is
    not open (issue #195). `plan_run.look` stops a plan that is under way when the level changes."""
    head = context.head
    try:
        plan = plan_module.read_plan(context.project, head, plan_id)
    except ArtifactError:
        return                                     # nothing runs without the plan: it is read again with the key, which records why
    refusal = plan_module.review_refusal(context.project, head, plan)
    if refusal:
        raise Refused(looks.NOT_OPEN, refusal, BY_HAND)


def _role_credentials_present(context: Context, plan: dict[str, Any], adapter_name: str) -> None:
    """Refuses the plan run before any run starts when a reviewing role of the team has a credential that gives this process no
    key: every review would fail (the acceptance of 15 Dec 2026). A role without a table, or with the owner's name, is refused
    by its own role run with what to set; the test adapter needs no key. The value is read and never shown."""
    for role in roles_module.reviewing(plan.get("team", [])):
        try:
            access = _role_access(context, role, adapter_name, "")
        except role_runs.RoleRefused:
            continue
        if access.provider == TEST_ADAPTER or role_runs.names_the_owner(access.credential, _forbidden_credentials(context)):
            continue
        problem = role_runs.credential_problem(access.credential)
        if problem:
            raise Environment("role_credential_missing", f"the {role.name} cannot run: {problem}",
                              action(f"set the variable, or write the file, that {access.credential} names, in a window opened "
                                     f"after that, then run {shell.in_words(context.command('plan run ' + plan['id']))} again"))


def _grade_one(context: Context, run: str, plan: dict[str, Any], head: str, note, refused: dict[str, str],
               go_on: Callable[[], None]) -> bool:
    """Approves a passed change of the plan with the session key if it is grade 1 and a session covers the plan (FR-183).

    Without an open session the change waits for the human and nothing is
    said. A grade 2 change, or a session that does not cover the plan, is
    named once; the human approves it one by one.
    """
    opened = _open_session(context)
    if opened is None:
        return False
    view = context.view(run)
    graded = grades.grade_change(context.project, context.read(), view, plan, head)
    if graded.grade != 1:
        why = "; ".join(f"{name}: {problem}" for name, problem in graded.failed.items())
        return _waits(refused, run, f"grade 2, a human approves it: {why}", note)
    go_on()
    try:
        step = approve_change(context.project, context.github, None, run, session=opened, default_head=head, clock=context.clock, graded=graded)
    except ChangeRefused as exc:
        return _waits(refused, run, f"not approved by the session {opened.id}: {exc}", note)
    if not step.written:
        return False
    note(f"{run}: approved with grade 1 by the session {opened.id}: {step.written[0]}, every criterion checked")
    end_if_spent(context, opened)
    return True


GRADE_NOW, REQUESTED, REVIEW_WAITS = "grade", "requested", "waits"  # what follows the reviews of a change in `plan run`


def _reviewed(context: Context, run: str, plan: dict[str, Any], adapter_name: str, key: str, note, refused: dict[str, str],
              go_on: Callable[[], None]) -> str:
    """Runs every reviewing role of the plan's team that has not reviewed the head of the change yet (FR-187; ADR-0020, point 4).

    One role run and one review each, written by the core with the recording
    key. Then the change is graded (GRADE_NOW: the reviews are on record, ok or
    not), or a review written now requests changes and the next look starts
    the correction attempt (REQUESTED), or a role refused or failed and the
    change waits with the reason named once (REVIEW_WAITS).
    """
    view = context.view(run)
    team = plan.get("team", [])
    verdicts = {role: review.data["verdict"] for role, review in plan_module.latest_reviews(context.read(), team, view.head).items()}
    requesting = []
    for role in roles_module.reviewing(team):
        if role.key in verdicts:
            continue
        go_on()
        performed = _perform_role(context, role, view, adapter_name, key)
        if isinstance(performed, str):
            _waits(refused, run, performed, note)
            return REVIEW_WAITS
        note(f"{run}: the {role.name} reviewed the head {view.head[:7]}: role run {performed.role_run}, review {performed.review}, "
             f"verdict {performed.verdict}; {use_module.cost_text(performed.usage, performed.model)}")
        if performed.verdict == role_runs.CHANGES_REQUESTED:
            requesting.append(role.name)
    if requesting:
        go_on()
        note(f"{run}: changes requested by the {', '.join(requesting)}; a correction attempt follows within attempts.max")
        return REQUESTED
    return GRADE_NOW


def _perform_role(context: Context, role, view: views.RunView, adapter_name: str, key: str):
    """One role run on the change of the run: what it performed, or the text that says why no review came of it."""
    try:
        access = _role_access(context, role, adapter_name, view.record.data["provenance"]["provider"])
        runner = role_runs.RoleRunner(context.project, context.records, key, context.clock, seams._role_adapter(access, context.clock),
                                      _forbidden_credentials(context))
        performed = runner.perform(role.key, view.run, access)
    except (role_runs.RoleRefused, factory.adapters.UnknownAdapter, RecordError) as exc:
        return f"no review by the {role.name}: {exc}"
    if performed.outcome == "failed":
        return f"no review by the {role.name}: its role run {performed.role_run} failed: {performed.reason}; {performed.kept}"
    return performed


def _role_access(context: Context, role, adapter_name: str, implementer_provider: str) -> role_runs.Access:
    """The access of a role from the configuration; beside the test adapter of a project an unconfigured role needs none."""
    configured = context.config.roles.get(role.key, {})
    if not configured and adapter_name == TEST_ADAPTER:
        return role_runs.TEST_ACCESS
    return role_runs.access_for(role.key, configured, implementer_provider)


def _waits(refused: dict[str, str], run: str, text: str, note) -> bool:
    if refused.get(run) != text:
        note(f"{run} waits for the human: {text}")
    refused[run] = text
    return False
