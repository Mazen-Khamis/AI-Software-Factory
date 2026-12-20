"""`plan run` (FR-182, FR-184, FR-187): works a plan off, with the reviews of its team and grade 1 in a session."""

from __future__ import annotations

import re
import subprocess
from typing import Any

import factory.adapters
from factory import grades, plan as plan_module, role_runs, use as use_module
from factory import roles as roles_module
from factory.application import plan_run as plan_run_module, views
from factory.application.context import _plan_id, Context, Result
from factory.application.errors import Environment, action, command
from factory.application.keys import _forbidden_credentials, _open_session, _with_key
from factory.application.recording import (
    _decide_command, adapter_name as _adapter_name, approve_change, merge_change, REMOTE, STILL_OPEN, TEST_ADAPTER,
)
from factory.application.session import end_if_spent
from factory.merge import ChangeRefused
from factory.records import RecordError
from factory.runs import StartedRun
from factory.runs import Refused as StartRefused
from factory.verification import Verification

from factory.application import seams


def plan_run(context: Context, plan_name: str, poll: float = 30) -> Result:
    """Works a plan off: starts its tasks in order, follows their runs and verifications, starts the correction attempts,
    and stops at a pause, at the budget and at every blocker (FR-182, FR-184, proposed). Merges nothing: a passed change
    waits for the human. `shown["review_waits"]` holds the runs whose review the next run retries."""
    key = _with_key(context, "recording")
    plan_id = _plan_id(plan_name)
    head = context.head
    plan = plan_module.read_plan(context.project, head, plan_id)
    _role_credentials_present(context, plan, _adapter_name(context, head))
    verification = Verification(context.project, context.records, context.github, key, context.clock)
    report, steps, started, approved, merged, refused, review_waits = context.report, [], [], [], [], {}, []

    def note(text: str) -> None:
        steps.append(text)
        report.note(text)

    report.note(f"plan {plan_id}: {plan_module.plain(plan['goal'])}")
    while True:
        head = context.head                                # a merge of this loop moves it
        controller = context.controller(_adapter_name(context, head), key, check_project=True)
        seen = plan_run_module.look(context.project, context.read(), head, plan)
        if seen.stop:
            break
        for run in seen.agent_runs:
            step = controller.advance(run)
            if step.written or not step.action.startswith(STILL_OPEN):
                note(f"{run}: {step.action}")
        for run in seen.verifications:
            step = verification.advance(run)
            if step.written or not step.action.startswith("waiting"):
                note(f"{run}: {step.action}")
        moved = False
        # One change at a time: a merge moves the default branch, and every other passed change is looked at again on
        # the new base (a restart, FR-184). Grade 1 inside a session that covers the plan (FR-183, proposed).
        for run in seen.reviews:
            state = _reviewed(context, run, plan, _adapter_name(context, head), key, note, refused)
            if state == REVIEW_WAITS and run not in review_waits:
                review_waits.append(run)
            if state == REQUESTED:
                moved = True                                 # the next look starts the correction attempt
            if state == GRADE_NOW and _grade_one(context, run, plan, head, note, refused):
                approved.append(run)
                seen.merges.insert(0, run)
                moved = True
                break
        for run in list(seen.merges):
            step = merge_change(context.project, context.github, key, run)
            if step.merged and not step.reasons:
                merged.append(run)
                moved = True
                subprocess.run(["git", "-C", str(context.project), "pull", "--quiet", "--ff-only", REMOTE, "main"],
                               stdin=subprocess.DEVNULL, capture_output=True)
            elif not any(word in " ".join(step.reasons) for word in ("is still running", "has not run")):
                refused[run] = step.action + ": " + "; ".join(step.reasons)
                seen.merges.remove(run)                    # nothing of this loop lifts it: the table names it
            if step.written or step.merged or run in refused:
                note(f"{run}: {step.action}" + (" (" + "; ".join(step.reasons) + ")" if step.reasons else ""))
            if step.merged:
                break
        for task in seen.starts:
            answer = controller.start_task(task, head)
            if isinstance(answer, StartedRun):
                started.append(answer.run_id)
                moved = True
                order = next(r.data for r in context.read() if r.kind == "workorder" and r.id == answer.work_order_id)
                how = (f"correction attempt {order['attempt']} after {order['after']}" + (f" (review {order['review']})" if "review" in order else "")
                       if "attempt" in order
                       else f"restart after {order['after']}" if "after" in order else "first run")
                note(f"{answer.run_id} of {task} started: {how}")
            elif isinstance(answer, StartRefused) and answer.blocker_id:
                note(f"the start of {task} was refused: blocker {answer.blocker_id}")
                seen.stop = f"the start of {task} wrote the blocker {answer.blocker_id}; it needs a decision"
                break
            else:
                reasons = "; ".join(answer.reasons)
                if refused.get(task) != reasons:
                    note(f"{task} does not start yet: {reasons}")
                refused[task] = reasons
        if seen.stop or not (seen.in_flight or seen.merges or moved):
            break
        seams.sleep(poll)
    context.records.push_records(REMOTE, signing_key=key)
    final = plan_run_module.look(context.project, context.read(), context.head, plan)
    tasks = [{"id": t.id, "phase": t.phase, "run": t.run, "attempts": t.attempts,
              "waits_for": refused.get(t.run) or refused.get(t.id) or t.waits_for} for t in final.tasks]
    data = {"plan": plan_id, "started": started, "approved": approved, "merged": merged, "steps": steps, "stopped_by": seen.stop,
            "tasks": tasks}
    if seen.stop:
        blocker = re.search(r"\b(BLK-\d{8}T\d{6}Z-[0-9a-f]{6})\b", seen.stop)
        go_on = _decide_command(context, blocker.group(1)) if blocker else command(context.command(f"plan resume {plan_id}"))
        return Result("done", data, go_on, shown={"review_waits": []})
    if review_waits:                                    # a review failed or was refused: the next look retries it (FR-187)
        return Result("done", data, command(context.command(f"plan run {plan_id}")), shown={"review_waits": review_waits})
    return Result("done", data, context.next_from_inbox(), shown={"review_waits": []})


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
                                     f"after that, then run {context.command('plan run ' + plan['id'])} again"))


def _grade_one(context: Context, run: str, plan: dict[str, Any], head: str, note, refused: dict[str, str]) -> bool:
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


def _reviewed(context: Context, run: str, plan: dict[str, Any], adapter_name: str, key: str, note, refused: dict[str, str]) -> str:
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
        performed = _perform_role(context, role, view, adapter_name, key)
        if isinstance(performed, str):
            _waits(refused, run, performed, note)
            return REVIEW_WAITS
        note(f"{run}: the {role.name} reviewed the head {view.head[:7]}: role run {performed.role_run}, review {performed.review}, "
             f"verdict {performed.verdict}; {use_module.cost_text(performed.usage, performed.model)}")
        if performed.verdict == role_runs.CHANGES_REQUESTED:
            requesting.append(role.name)
    if requesting:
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
