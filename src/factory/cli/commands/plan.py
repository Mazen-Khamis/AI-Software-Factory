"""Plans of several tasks: `approve plan` and `factory plan list`, `status`, `run`, `pause` and `resume` (RC-015, ADR-0019)."""

from __future__ import annotations

import functools
import re
import subprocess
from typing import Any, Callable

import factory.adapters
from factory import plan as plan_module, status as status_module, use as use_module
from factory import grades
from factory import role_output, role_runs
from factory import roles as roles_module
from factory.application import plan_run as plan_run_module, views
from factory.application.errors import Environment, Refused, Usage, action, command
from factory.merge import ChangeRefused
from factory.records import RecordError, new_record_id
from factory.runs import StartedRun
from factory.runs import Refused as StartRefused
from factory.status import read_task
from factory.verification import Verification
from factory.cli.commands._shared import (
    _adapter_name,
    _decide_command,
    _draft_to_merge,
    _forbidden_credentials,
    _human,
    _merge_draft,
    _now,
    _open_session,
    _plan_data,
    _plan_id,
    _plans_data,
    _pushed_or_not,
    _sign_merged_draft,
    _time,
    _with_key,
    _write,
    approve_change,
    merge_change,
    push_if_ahead,
    records_of,
    REMOTE,
    Result,
    Session,
    STILL_OPEN,
    TEST_ADAPTER,
)

# The names the tests replace (`monkeypatch.setattr(commands, …)`) are looked up on the package at the time
# of the call, so that a replacement reaches every module of the package.
from factory.cli import commands as seams


def approve_plan_states(repo_dir, key, plan_id: str, note: str | None = None, show: Callable[[str], None] = print) -> dict[str, Any]:
    """Approve a plan with the human key: one approval of states with the field `plan`, covering the frame, the plan and
    every task of the plan with its requirement and tests (FR-181, proposed); the records branch is pushed.

    Shows the summary of the plan (its goal, every task with its purpose and allowed paths, the budget) and every state
    before the record is written. Writes nothing if an approval of exactly these states exists. Raises ArtifactError if
    the plan or one of its tasks is missing or does not conform.
    """
    head = views.default_head(repo_dir)
    records = records_of(repo_dir)
    found = records.read_records()
    plan = plan_module.read_plan(repo_dir, head, plan_id)
    differs = roles_module.team_problems(plan, {task: read_task(repo_dir, head, task) for task in plan_module.task_ids(plan)})
    if differs:                                        # the factory picks the team, never a person or the drafting agent (FR-185)
        raise Refused("team_differs", f"the team of the plan {plan_id} is not what the rules give: " + "; ".join(differs),
                      action("the core writes the team when it commits a drafted plan; redraft the plan, or correct "
                             "the plan file by an owner change so that it holds the team the rules give"))
    covers = plan_module.plan_covers(repo_dir, head, plan)
    existing = next((a.id for a in reversed(plan_module.plan_approvals(found, plan_id)) if a.data["covers"] == covers), None)
    result = {"plan": plan_id, "tasks": plan_module.task_ids(plan), "covers": covers}
    if existing:
        return {**result, "approval": existing, "written": False, "commit": None, "pushed": push_if_ahead(records, repo_dir)}
    principal = _human(records, key)
    show(f"signs: approval of the plan {plan_id} at the commit {head} of the default branch, as {principal}")
    for line in plan_module.summary_lines(repo_dir, head, plan):
        show(line)
    for cover in covers:
        show(f"approves: {cover['kind']} {cover['ref']} {cover['state']}")
    now = _now()
    approval = {"schema": "factory/approval/1", "id": new_record_id("APR", [r.id for r in found], now),
                "created": _time(now), "by": principal, "plan": plan_id, "covers": covers}
    if note:
        approval["note"] = note
    commit = _write(records, approval, f"approvals/states/{approval['id']}.yaml", key)
    records.push_records(REMOTE)
    return {**result, "approval": approval["id"], "written": True, "commit": commit, "pushed": True}


def _approve_plan_draft(session: Session, key, plan_id: str, args) -> Result:
    """One approval puts the draft of a plan in force: merged as an owner change, then the plan signed (FR-181, proposed)."""
    task = re.fullmatch(r"draft/(TASK-\d{4})", args.from_draft)
    if task is None:
        raise Usage("draft_mismatch", f"{args.from_draft} is not the branch of a draft (draft/TASK-…)")
    found, data = _draft_to_merge(session, task.group(1), args.from_draft, {"plan": plan_id})
    if not found.has_plan or found.plan != plan_id:
        raise Refused("draft_refused", f"nothing merged, nothing signed: the draft of {found.task} holds no plan {plan_id}"
                      + (f"; it is the plan {found.plan}" if found.has_plan else ""), None, data)
    try:
        plan = plan_module.read_plan(session.project, found.head, plan_id)
        for line in plan_module.summary_lines(session.project, found.head, plan):
            session.out.note(line)
        covers = plan_module.plan_covers(session.project, found.head, plan)
    except status_module.ArtifactError as exc:
        raise Refused("draft_refused", f"nothing merged, nothing signed: {exc}", None, data) from None
    approves = [f"{cover['kind']} {cover['ref']} {cover['state']}" for cover in covers]
    merged = _merge_draft(session, key, found, data, approves, args.poll, f"approve plan {plan_id} --from {found.branch}")
    sign = functools.partial(approve_plan_states, session.project, key, plan_id, args.note, show=session.out.note)
    return _sign_merged_draft(session, found, merged, data, sign, f"approve plan {plan_id}", f"plan status {plan_id}",
                              {"tasks": plan_module.task_ids(plan)})


def approve_plan(session: Session, args) -> Result:
    """Approves a plan: one signature for the frame, the plan and every task with its requirement and tests (FR-181)."""
    key = _with_key(session, "human")
    plan_id = _plan_id(args.plan)
    if getattr(args, "from_draft", None):
        return _approve_plan_draft(session, key, plan_id, args)
    done = approve_plan_states(session.project, key, plan_id, args.note, show=session.out.note)
    data = {name: done[name] for name in ("plan", "approval", "written", "covers", "tasks")}
    go_on = command(session.command(f"plan status {plan_id}"))
    if not done["written"]:
        session.out.show(f"approval {done['approval']} of the plan {plan_id} in its current states exists already; nothing was written"
                         + _pushed_or_not(done["pushed"]))
        return Result("nothing_to_do", data, go_on)
    session.out.show(f"approval {done['approval']} written in commit {done['commit']}; the records branch is pushed", "green")
    return Result("done", data, go_on)


def plan_status(session: Session, args) -> Result:
    """The tasks of a plan with their state and attempts, and the budget used (FR-181, FR-182)."""
    plan_id = _plan_id(args.plan)
    head, records = session.head, session.read()
    data = _plan_data(session, plan_id, head, records)
    used, budget, paused_by, control = data["used"], data["budget"], data["paused_by"], data["paused_by_control"]
    out = session.out
    out.show(f"plan {plan_id}: {data['goal']}")
    out.show(f"approval: {data['approval'] or 'none'}; budget: {used['minutes']:g} of {budget['minutes']} minutes used"
             + (f", {used['cost_usd']:.2f} of {budget['cost_usd']:.2f} USD" if used["cost_usd"] is not None and budget["cost_usd"] is not None else "")
             + f"; {used['runs']} runs" + (f" ({used['open_runs']} open)" if used["open_runs"] else ""))
    if paused_by:
        out.show(f"paused by the blocker {paused_by[-1]} (budget_exceeded); it needs a decision", "yellow")
    if control is not None:
        out.show(f"paused by {control}; resume it to go on", "yellow")
    data["failed_role_runs"] = _failed_role_runs(records, plan_id)
    for failed in data["failed_role_runs"]:
        where = f"the answer of the model is kept at {failed['kept']}" if failed["kept"] else "the answer of the model is not kept on this machine"
        out.show(f"role run {failed['role_run']} of the {roles_module.BY_KEY[failed['role']].name} on {failed['run']} failed: "
                 f"{failed['reason']}; {where}", "yellow")
    out.table(("task", "status", "phase", "attempts", "blocker"),
              [[t["id"], t["status"], views.PHASE_TEXT[t["phase"]] if t["phase"] else "", str(t["attempts"]), t["open_blocker"] or ""]
               for t in data["tasks"]])
    go_on = (_decide_command(session, paused_by[-1]) if paused_by else command(data["commands"]["resume"]) if control
             else None if data["approval"] else command(session.command(f"approve plan {plan_id}")))
    return Result("done", data, go_on or session.next_from_inbox())


def _failed_role_runs(records: list, plan_id: str) -> list[dict[str, Any]]:
    """The failed role runs of the plan whose head the same role has not reviewed since: what still waits on a review, each with
    its reason and where the answers of the model are kept, when they are on this machine (`factory.role_output`)."""
    reviewed = {(r.data["role"], r.data["head"]) for r in records if r.kind == "review"}
    failed = [r for r in records if r.kind == "role-run" and r.data["plan"] == plan_id and r.data["outcome"] == "failed"
              and (r.data["role"], r.data["head"]) not in reviewed]
    return [{"role_run": r.id, "role": r.data["role"], "run": r.data["run"], "reason": r.data["reason"],
             "kept": str(role_output.kept_path(r.id)) if role_output.kept_path(r.id).is_file() else None} for r in failed]


def plan_list(session: Session, args) -> Result:
    """Every plan of the project with its tasks, the chain of attempts, the grade of every approval and the budget used:
    what the command center shows, read-only (IR-032, proposed)."""
    plans, out = _plans_data(session, session.read()), session.out
    if not plans:
        out.show("no plan on the default branch (plans/PLN-….yaml)")
    out.table(("plan", "tasks", "attempts", "minutes used", "grade 1", "state"),
              [[p["plan"], str(len(p["tasks"])), str(sum(t["attempts"] for t in p["tasks"])),
                f"{p['used']['minutes']:g} of {p['budget']['minutes']}", str(len(p["approved_by_plan"])), _plan_state(p)] for p in plans])
    return Result("done", {"plans": plans}, session.next_from_inbox())


def _plan_state(data: dict[str, Any]) -> str:
    if data["paused"]:
        return "paused"
    if data["over_budget"]:
        return "over budget"
    return "open" if data["approval"] else "not approved"


def plan_run(session: Session, args) -> Result:
    """Works a plan off: starts its tasks in order, follows their runs and verifications, starts the correction attempts,
    and stops at a pause, at the budget and at every blocker (FR-182, FR-184, proposed). Merges nothing: a passed change
    waits for the human."""
    key = _with_key(session, "recording")
    plan_id = _plan_id(args.plan)
    head = session.head
    plan = plan_module.read_plan(session.project, head, plan_id)
    _role_credentials_present(session, plan, _adapter_name(session, head))
    verification = Verification(session.project, session.records, session.github, key, session.clock)
    out, steps, started, approved, merged, refused, review_waits = session.out, [], [], [], [], {}, []

    def note(text: str) -> None:
        steps.append(text)
        out.note(text)

    out.note(f"plan {plan_id}: {plan_module.plain(plan['goal'])}")
    while True:
        head = session.head                                # a merge of this loop moves it
        controller = session.controller(_adapter_name(session, head), key, check_project=True)
        seen = plan_run_module.look(session.project, session.read(), head, plan)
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
            state = _reviewed(session, run, plan, _adapter_name(session, head), key, note, refused)
            if state == REVIEW_WAITS and run not in review_waits:
                review_waits.append(run)
            if state == REQUESTED:
                moved = True                                 # the next look starts the correction attempt
            if state == GRADE_NOW and _grade_one(session, run, plan, head, note, refused):
                approved.append(run)
                seen.merges.insert(0, run)
                moved = True
                break
        for run in list(seen.merges):
            step = merge_change(session.project, session.github, key, run)
            if step.merged and not step.reasons:
                merged.append(run)
                moved = True
                subprocess.run(["git", "-C", str(session.project), "pull", "--quiet", "--ff-only", REMOTE, "main"],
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
                order = next(r.data for r in session.read() if r.kind == "workorder" and r.id == answer.work_order_id)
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
        seams.sleep(args.poll)
    session.records.push_records(REMOTE, signing_key=key)
    final = plan_run_module.look(session.project, session.read(), session.head, plan)
    tasks = [{"id": t.id, "phase": t.phase, "run": t.run, "attempts": t.attempts,
              "waits_for": refused.get(t.run) or refused.get(t.id) or t.waits_for} for t in final.tasks]
    data = {"plan": plan_id, "started": started, "approved": approved, "merged": merged, "steps": steps, "stopped_by": seen.stop,
            "tasks": tasks}
    out.table(("task", "phase", "attempts", "waits for"),
              [[t["id"], views.PHASE_TEXT[t["phase"]] if t["phase"] else "not started", str(t["attempts"]), t["waits_for"] or ""] for t in tasks])
    if seen.stop:
        out.show(f"stopped: {seen.stop}", "yellow")
        blocker = re.search(r"\b(BLK-\d{8}T\d{6}Z-[0-9a-f]{6})\b", seen.stop)
        go_on = _decide_command(session, blocker.group(1)) if blocker else command(session.command(f"plan resume {plan_id}"))
        return Result("done", data, go_on)
    out.show(f"nothing of the plan {plan_id} moves by itself now; {len(started)} run{'s' if len(started) != 1 else ''} started, "
             f"{len(approved)} approved with grade 1, {len(merged)} merged", "green")
    if review_waits:                                    # a review failed or was refused: the next look retries it (FR-187)
        for run in review_waits:
            out.show(f"{run}: {session.command(f'plan run {plan_id}')} again retries the review; "
                     f"{session.command(f'approve change {run}')} decides without it", "yellow")
        return Result("done", data, command(session.command(f"plan run {plan_id}")))
    return Result("done", data, session.next_from_inbox())


def _role_credentials_present(session: Session, plan: dict[str, Any], adapter_name: str) -> None:
    """Refuses the plan run before any run starts when a reviewing role of the team has a credential that gives this process no
    key: every review would fail (the acceptance of 15 Dec 2026). A role without a table, or with the owner's name, is refused
    by its own role run with what to set; the test adapter needs no key. The value is read and never shown."""
    for role in roles_module.reviewing(plan.get("team", [])):
        try:
            access = _role_access(session, role, adapter_name, "")
        except role_runs.RoleRefused:
            continue
        if access.provider == TEST_ADAPTER or role_runs.names_the_owner(access.credential, _forbidden_credentials(session)):
            continue
        problem = role_runs.credential_problem(access.credential)
        if problem:
            raise Environment("role_credential_missing", f"the {role.name} cannot run: {problem}",
                              action(f"set the variable, or write the file, that {access.credential} names, in a window opened "
                                     f"after that, then run {session.command('plan run ' + plan['id'])} again"))


def _grade_one(session: Session, run: str, plan: dict[str, Any], head: str, note, refused: dict[str, str]) -> bool:
    """Approves a passed change of the plan with the session key if it is grade 1 and a session covers the plan (FR-183).

    Without an open session the change waits for the human and nothing is
    said. A grade 2 change, or a session that does not cover the plan, is
    named once; the human approves it one by one.
    """
    opened = _open_session(session)
    if opened is None:
        return False
    view = session.view(run)
    graded = grades.grade_change(session.project, session.read(), view, plan, head)
    if graded.grade != 1:
        why = "; ".join(f"{name}: {problem}" for name, problem in graded.failed.items())
        return _waits(refused, run, f"grade 2, a human approves it: {why}", note)
    try:
        step = approve_change(session.project, session.github, None, run, session=opened, default_head=head, clock=session.clock, graded=graded)
    except ChangeRefused as exc:
        return _waits(refused, run, f"not approved by the session {opened.id}: {exc}", note)
    if not step.written:
        return False
    note(f"{run}: approved with grade 1 by the session {opened.id}: {step.written[0]}, every criterion checked")
    return True


GRADE_NOW, REQUESTED, REVIEW_WAITS = "grade", "requested", "waits"  # what follows the reviews of a change in `plan run`


def _reviewed(session: Session, run: str, plan: dict[str, Any], adapter_name: str, key: str, note, refused: dict[str, str]) -> str:
    """Runs every reviewing role of the plan's team that has not reviewed the head of the change yet (FR-187; ADR-0020, point 4).

    One role run and one review each, written by the core with the recording
    key. Then the change is graded (GRADE_NOW: the reviews are on record, ok or
    not), or a review written now requests changes and the next look starts
    the correction attempt (REQUESTED), or a role refused or failed and the
    change waits with the reason named once (REVIEW_WAITS).
    """
    view = session.view(run)
    team = plan.get("team", [])
    verdicts = {role: review.data["verdict"] for role, review in plan_module.latest_reviews(session.read(), team, view.head).items()}
    requesting = []
    for role in roles_module.reviewing(team):
        if role.key in verdicts:
            continue
        performed = _perform_role(session, role, view, adapter_name, key)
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


def _perform_role(session: Session, role, view: views.RunView, adapter_name: str, key: str):
    """One role run on the change of the run: what it performed, or the text that says why no review came of it."""
    try:
        access = _role_access(session, role, adapter_name, view.record.data["provenance"]["provider"])
        runner = role_runs.RoleRunner(session.project, session.records, key, session.clock, seams._role_adapter(access, session.clock),
                                      _forbidden_credentials(session))
        performed = runner.perform(role.key, view.run, access)
    except (role_runs.RoleRefused, factory.adapters.UnknownAdapter, RecordError) as exc:
        return f"no review by the {role.name}: {exc}"
    if performed.outcome == "failed":
        return f"no review by the {role.name}: its role run {performed.role_run} failed: {performed.reason}; {performed.kept}"
    return performed


def _role_access(session: Session, role, adapter_name: str, implementer_provider: str) -> role_runs.Access:
    """The access of a role from the configuration; beside the test adapter of a project an unconfigured role needs none."""
    configured = session.config.roles.get(role.key, {})
    if not configured and adapter_name == TEST_ADAPTER:
        return role_runs.TEST_ACCESS
    return role_runs.access_for(role.key, configured, implementer_provider)


def _waits(refused: dict[str, str], run: str, text: str, note) -> bool:
    if refused.get(run) != text:
        note(f"{run} waits for the human: {text}")
    refused[run] = text
    return False


def plan_pause(session: Session, args) -> Result:
    """Pauses a plan: a record with the recording key; nothing of the plan starts or merges until it is resumed (FR-182)."""
    return _plan_control(session, args, "pause", args.reason)


def plan_resume(session: Session, args) -> Result:
    """Resumes a paused plan: a record with the recording key, at the word of a person at the terminal (FR-182)."""
    return _plan_control(session, args, "resume", args.reason or "resumed by the owner")


def _plan_control(session: Session, args, action_name: str, reason: str) -> Result:
    key = _with_key(session, "recording")
    if not seams.stdin_is_terminal():
        raise Environment("no_terminal", f"plan {action_name} is the word of a person at the terminal; nothing was written",
                          action("run this command yourself, in a terminal"))
    plan_id = _plan_id(args.plan)
    plan_module.read_plan(session.project, session.head, plan_id)                 # the plan must exist on main
    records = session.read()
    paused = plan_module.paused_by(records, plan_id)
    data = {"plan": plan_id, "action": action_name, "record": None, "written": False, "pushed": False}
    go_on = command(session.command(f"plan status {plan_id}"))
    if (action_name == "pause") == (paused is not None):
        session.out.show(f"the plan {plan_id} is {'paused by ' + paused.id if paused else 'not paused'} already; nothing was written")
        return Result("nothing_to_do", data, go_on)
    now = session.clock.now()
    record = {"schema": "factory/plan-control/1", "id": new_record_id("PLC", [r.id for r in records], now), "created": _time(now),
              "by": "factory", "plan": plan_id, "action": action_name, "reason": reason}
    _write(session.records, record, f"plan-controls/{record['id']}.yaml", key)
    pushed = push_if_ahead(session.records, session.project)
    data.update(record=record["id"], written=True, pushed=pushed)
    what = "paused: nothing of it starts or merges until it is resumed" if action_name == "pause" else "resumed: its tasks may start and merge again"
    session.out.show(f"plan {plan_id} {what} ({record['id']})" + _pushed_or_not(pushed), "green")
    return Result("done", data, go_on if action_name == "pause" else command(session.command(f"plan run {plan_id}")))
