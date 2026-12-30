"""The plans of a project (RC-015, ADR-0019): approve a plan, its status, the list, pause and resume. `plan run` is in plan_work."""

from __future__ import annotations

import functools
import re
from typing import Any, Callable

from factory import plan as plan_module, status as status_module
from factory import role_output, role_runs
from factory import roles as roles_module
from factory.application import activity, plan_run as looks, plan_state, stops, views
from factory.application.context import _now, _plan_id, _time, Context, Result
from factory.application.errors import Environment, Refused, Usage, action, command
from factory.application.intent import _alone_with, _draft_to_merge, _from_words, _merge_draft, _sign_merged_draft
from factory.application.keys import _session_for, _session_lasts, _with_key
from factory.application.recording import (
    _as, _pushed_or_not, _signer, _write, not_with_a_draft, push_if_ahead, records_of, refuse_unless_shown, REMOTE, states_shown,
)
from factory.application.session import end_if_spent
from factory.records import new_record_id
from factory.status import read_task

from factory.application import seams


def approve_plan_states(repo_dir, key, plan_id: str, note: str | None = None, show: Callable[[str], None] = print,
                        session=None, shown: list[str] | None = None) -> dict[str, Any]:
    """Approve a plan with the human key, or the key of an open `session` (ADR-0022): one approval of states with the field `plan`, covering the frame, the plan and
    every task of the plan with its requirement and tests (FR-181, proposed); the records branch is pushed.

    Shows the summary of the plan (its goal, every task with its purpose and allowed paths, the budget) and every state
    before the record is written. Writes nothing if an approval of exactly these states exists. With `shown` only exactly
    these states are approved (`refuse_unless_shown`). Raises ArtifactError if
    the plan or one of its tasks is missing or does not conform.
    """
    head = views.default_head(repo_dir)
    records = records_of(repo_dir)
    found = records.read_records()
    plan = plan_module.read_plan(repo_dir, head, plan_id)
    covers = plan_module.plan_covers(repo_dir, head, plan)
    refuse_unless_shown(covers, shown)
    differs = roles_module.team_problems(plan, {task: read_task(repo_dir, head, task) for task in plan_module.task_ids(plan)})
    if differs:                                        # the factory picks the team, never a person or the drafting agent (FR-185)
        raise Refused("team_differs", f"the team of the plan {plan_id} is not what the rules give: " + "; ".join(differs),
                      action("the core writes the team when it commits a drafted plan; redraft the plan, or correct "
                             "the plan file by an owner change so that it holds the team the rules give"))
    existing = next((a.id for a in reversed(plan_module.plan_approvals(found, plan_id)) if a.data["covers"] == covers), None)
    result = {"plan": plan_id, "tasks": plan_module.task_ids(plan), "covers": covers}
    if existing:
        return {**result, "approval": existing, "written": False, "commit": None, "pushed": push_if_ahead(records, repo_dir)}
    principal, key, named = _signer(records, key, session)
    show(f"signs: approval of the plan {plan_id} at the commit {head} of the default branch, {_as(principal, session)}")
    for line in plan_module.summary_lines(repo_dir, head, plan):
        show(line)
    for cover in covers:
        show(f"approves: {cover['kind']} {cover['ref']} {cover['state']}")
    now = _now()
    approval = {"schema": "factory/approval/1", "id": new_record_id("APR", [r.id for r in found], now),
                "created": _time(now), "by": principal, **named, "plan": plan_id, "covers": covers}
    if note:
        approval["note"] = note
    commit = _write(records, approval, f"approvals/states/{approval['id']}.yaml", key)
    records.push_records(REMOTE)
    return {**result, "approval": approval["id"], "written": True, "commit": commit, "pushed": True}


def _approve_plan_draft(context: Context, key, plan_id: str, from_draft: str, draft_head: str | None, note: str | None,
                        poll: float, session_only: bool) -> Result:
    """One approval puts the draft of a plan in force: merged as an owner change, then the plan signed (FR-181, proposed)."""
    task = re.fullmatch(r"draft/(TASK-\d{4})", from_draft)
    if task is None:
        raise Usage("draft_mismatch", f"{from_draft} is not the branch of a draft (draft/TASK-…)")
    found, data = _draft_to_merge(context, task.group(1), from_draft, draft_head, {"plan": plan_id})
    if not found.has_plan or found.plan != plan_id:
        raise Refused("draft_refused", f"nothing merged, nothing signed: the draft of {found.task} holds no plan {plan_id}"
                      + (f"; it is the plan {found.plan}" if found.has_plan else ""), None, data)
    try:
        plan = plan_module.read_plan(context.project, found.head, plan_id)
        for line in plan_module.summary_lines(context.project, found.head, plan):
            context.report.note(line)
        approves = _cover_lines(context, found.head, plan_id)
    except status_module.ArtifactError as exc:
        raise Refused("draft_refused", f"nothing merged, nothing signed: {exc}", None, data) from None
    typed = f"approve plan {plan_id}{_from_words(from_draft, draft_head)}"
    if session_only:             # the gate counts the owner commit of a draft only if the policy lists `states` (ADR-0022, decision 1)
        _session_for(context, "states", command(context.command(typed)))
    in_session = _plan_session(context, plan, typed) if session_only else None
    merged = _merge_draft(context, key, found, data, approves, poll, typed, in_session)
    sign = functools.partial(approve_plan_states, context.project, key, plan_id, note, show=context.report.note, session=in_session,
                             shown=approves)
    return _ended_if_spent(context, in_session, _sign_merged_draft(context, found, merged, data, sign, f"approve plan {plan_id}",
                                                                   f"plan status {plan_id}", {"tasks": plan_module.task_ids(plan)}, approves))


def _cover_lines(context: Context, commit: str, plan_id: str) -> list[str]:
    covers = plan_module.plan_covers(context.project, commit, plan_module.read_plan(context.project, commit, plan_id))
    return [f"{cover['kind']} {cover['ref']} {cover['state']}" for cover in covers]


def _plan_session(context: Context, plan: dict[str, Any], typed: str):
    """The session an approval of this plan is signed with: the policy lists the plan, and its budget lies within the
    budget per plan of the policy (ADR-0022, b; SR-056)."""
    return _session_for(context, "plan", command(context.command(typed)), plan=plan["id"], cost=plan["budget"]["cost_usd"])


def _ended_if_spent(context: Context, in_session, result: Result) -> Result:
    if in_session is not None and result.data["written"]:
        end_if_spent(context, in_session)
    return result


def approve_plan(context: Context, plan: str, note: str | None = None, from_draft: str | None = None, poll: float = 30,
                 session_only: bool = False, draft_head: str | None = None, shown: str | None = None) -> Result:
    """Approves a plan: one signature for the frame, the plan and every task (FR-181); with --session in a session (ADR-0022); `shown`: `states_shown`."""
    key = None if session_only else _with_key(context, "human")
    _from_words(from_draft, draft_head)          # refuses a head without a draft, or one that is no commit
    plan_id = _plan_id(plan)
    if from_draft:
        not_with_a_draft(shown)
        with _alone_with(context, from_draft):
            return _approve_plan_draft(context, key, plan_id, from_draft, draft_head, note, poll, session_only)
    in_session = (_plan_session(context, plan_module.read_plan(context.project, context.head, plan_id), f"approve plan {plan_id}")
                  if session_only else None)
    done = approve_plan_states(context.project, key, plan_id, note, show=context.report.note, session=in_session,
                               shown=states_shown(shown, context.head, lambda commit: _cover_lines(context, commit, plan_id)))
    data = {name: done[name] for name in ("plan", "approval", "written", "covers", "tasks")}
    go_on = command(context.command(f"plan status {plan_id}"))
    if not done["written"]:
        context.report.show(f"approval {done['approval']} of the plan {plan_id} in its current states exists already; nothing was written"
                            + _pushed_or_not(done["pushed"]))
        return Result("nothing_to_do", data, go_on)
    context.report.show(f"approval {done['approval']} written in commit {done['commit']}; the records branch is pushed", "green")
    return _ended_if_spent(context, in_session, Result("done", data, go_on))


def plan_status(context: Context, plan: str) -> Result:
    """The tasks of a plan with their state and attempts, and the budget used (FR-181, FR-182)."""
    plan_id = _plan_id(plan)
    head, records = context.head, context.read()
    data = _plan_data(context, plan_id, head, records)
    data["failed_role_runs"] = _failed_role_runs(records, plan_id)
    go_on = data["state"]["command"]
    return Result("done", data, command(go_on) if go_on else context.next_from_inbox())


def _failed_role_runs(records: list, plan_id: str) -> list[dict[str, Any]]:
    """The failed role runs of the plan whose head the same role has not reviewed since: what still waits on a review, each with
    its reason and where the answers of the model are kept, when they are on this machine (`factory.role_output`)."""
    reviewed = {(r.data["role"], r.data["head"]) for r in records if r.kind == "review"}
    failed = [r for r in records if r.kind == "role-run" and r.data["plan"] == plan_id and r.data["outcome"] == "failed"
              and (r.data["role"], r.data["head"]) not in reviewed]
    return [{"role_run": r.id, "role": r.data["role"], "run": r.data["run"], "reason": r.data["reason"],
             "kept": str(role_output.kept_path(r.id)) if role_output.kept_path(r.id).is_file() else None} for r in failed]


def plan_list(context: Context) -> Result:
    """Every plan of the project with its tasks, the chain of attempts, the grade of every approval and the budget used:
    what the command center shows, read-only (IR-032, proposed)."""
    return Result("done", {"plans": plans_data(context, context.read())}, context.next_from_inbox())


def plan_pause(context: Context, plan: str, reason: str, session_only: bool = False) -> Result:
    """Pauses a plan: a record with the recording key; nothing of the plan starts or merges until it is resumed (FR-182)."""
    return _plan_control(context, plan, "pause", reason, session_only)


def plan_resume(context: Context, plan: str, reason: str | None = None, session_only: bool = False) -> Result:
    """Resumes a paused plan: a record with the recording key, at the word of a person at the terminal (FR-182)."""
    return _plan_control(context, plan, "resume", reason or "resumed by the owner", session_only)


def _plan_control(context: Context, plan: str, action_name: str, reason: str, session_only: bool) -> Result:
    """The record of a pause or a resumption. The owner's word is a person at the terminal, or with --session a confirmed
    click inside a session whose policy lists the plan (ADR-0019, point 3, as RC-019 adds to it); such a record names the
    session and counts toward its count. A pause only stops work: its click needs no open session (ADR-0025, open point 2)."""
    key = _with_key(context, "recording")
    if not session_only and not seams.stdin_is_terminal():
        raise Environment("no_terminal", f"plan {action_name} is the word of a person at the terminal; nothing was written",
                          action("run this command yourself, in a terminal"))
    plan_id = _plan_id(plan)
    plan_module.read_plan(context.project, context.head, plan_id)                 # the plan must exist on main
    needs_session = session_only and (action_name == "resume" or _session_lasts(context))
    in_session = (_session_for(context, "plan-control", command(context.command(f"plan {action_name} {plan_id}")), plan=plan_id)
                  if needs_session else None)
    records = context.read()
    paused = plan_module.paused_by(records, plan_id)
    data = {"plan": plan_id, "action": action_name, "record": None, "written": False, "pushed": False}
    go_on = command(context.command(f"plan status {plan_id}"))
    if (action_name == "pause") == (paused is not None):
        context.report.show(f"the plan {plan_id} is {'paused by ' + paused.id if paused else 'not paused'} already; nothing was written")
        return Result("nothing_to_do", data, go_on)
    now = context.clock.now()
    record = {"schema": "factory/plan-control/1", "id": new_record_id("PLC", [r.id for r in records], now), "created": _time(now),
              "by": "factory", "plan": plan_id, "action": action_name, "reason": reason}
    if in_session is not None:
        record.update(session=in_session.id, policy=in_session.policy_hash)
    _write(context.records, record, f"plan-controls/{record['id']}.yaml", key)
    pushed = push_if_ahead(context.records, context.project)
    data.update(record=record["id"], written=True, pushed=pushed)
    what = "paused: nothing of it starts or merges until it is resumed" if action_name == "pause" else "resumed: its tasks may start and merge again"
    context.report.show(f"plan {plan_id} {what} ({record['id']})" + _pushed_or_not(pushed), "green")
    return _ended_if_spent(context, in_session,
                           Result("done", data, go_on if action_name == "pause" else command(context.command(f"plan run {plan_id}"))))


def plans_data(context: Context, records: list) -> list[dict[str, Any]]:
    """Every plan on the default branch, as `_plan_data` reads it; Git is asked once per run for its merge commit."""
    head, known = context.head, {}
    return [_plan_data(context, plan_id, head, records, known) for plan_id in plan_module.plans_of(context.project, head)]


def _plan_data(context: Context, plan_id: str, head: str, records: list, known: dict | None = None) -> dict[str, Any]:
    """A plan with its state (`plan_state`), its tasks, the chain of attempts under each task, the grade of every approval and the budget used
    (FR-181, FR-182, IR-032, proposed). Reads the local clone only."""
    plan = plan_module.read_plan(context.project, head, plan_id)
    approvals = plan_module.plan_approvals(records, plan_id)
    approval_ids = {a.id for a in approvals}
    every_view, known = views.run_views(records), {} if known is None else known
    seen = looks.look(context.project, records, head, plan, every_view, known)
    tasks = []
    for entry, looked in zip(plan["tasks"], seen.tasks):
        derived = status_module.derived_status(records, context.project, head, entry["id"])
        blocker = next((b.id for b in reversed(plan_module.open_blockers(records, entry["id"]))), None)
        attempts = [_attempt_row(context, v, records, known) for v in every_view
                    if v.task == entry["id"] and v.order.data["starts_from"]["approval"] in approval_ids]
        tasks.append({"id": entry["id"], "purpose": entry["purpose"], "after": list(entry.get("after", [])), "status": derived.status,
                      "phase": looked.phase, "attempts": len(attempts), "run": looked.run, "open_blocker": blocker,
                      "waits_for": plan_state.neutral(looked), "runs": attempts})
    used = plan_module.used_budget(records, plan_id)
    paused_by = [b.id for b in plan_module.open_blockers(records) if b.data["event"] == {"kind": "budget_exceeded", "ref": plan_id}]
    control = plan_module.paused_by(records, plan_id)
    approved = [{"approval": row["approval"], "run": row["run"], "task": task["id"], "created": row["approved_at"]}
                for task in tasks for row in task["runs"] if row["grade"]]
    return {"plan": plan_id, "goal": plan["goal"], "approval": approvals[-1].id if approvals else None,
            "state": plan_state.state_of(context.project, head, plan, records, seen).as_data(context.command),
            "last_activity": plan_state.last_activity(records, plan_id, activity.events(records, every_view)),
            "last_stop": stops.last(context, plan_id, records), "team": _team_rows(plan), "tasks": tasks,
            "attempts_max": plan["attempts"]["max"], "budget": plan["budget"], "used": used,
            "over_budget": plan_module.over_budget(plan, used), "paused_by": paused_by, "paused_by_control": control.id if control else None,
            "paused": bool(paused_by or control),
            # prepared for the command center: IR-028 lets it start nothing, so it shows the text to copy (IR-032)
            "commands": {"pause": context.command(f'plan pause {plan_id} --reason "<why>"'), "resume": context.command(f"plan resume {plan_id}")},
            "approved_by_plan": approved}


def _team_rows(plan: dict[str, Any]) -> list[dict[str, Any]]:
    """The team of the plan as the rules chose it, each role with its name and whether the factory runs it (RC-016, IR-033)."""
    return [{"role": entry["role"], "name": roles_module.BY_KEY[entry["role"]].name, "specialisation": entry.get("specialisation"),
             "reason": entry["reason"], "built": roles_module.BY_KEY[entry["role"]].built} for entry in plan.get("team", [])]


def _review_rows(records: list, view: views.RunView) -> list[dict[str, Any]]:
    """The reviews of the head of the run, each with its findings and the model its role run reported (RC-016, IR-033)."""
    reported = {r.id: r.data["model_reported"] for r in records if r.kind == "role-run"}
    return [{"review": r.id, "role": r.data["role"], "verdict": r.data["verdict"], "findings": r.data["findings"],
             "role_run": r.data["role_run"], "model": reported.get(r.data["role_run"], role_runs.NOT_REPORTED)}
            for r in records if r.kind == "review" and r.data["run"] == view.run and r.data["head"] == view.head]


def _attempt_row(context: Context, view: views.RunView, records: list, known: dict) -> dict[str, Any]:
    """One attempt of a plan task: its run, what it followed, how it ended, its reviews, and the approval of its change with its grade."""
    approval = view.approvals[-1] if view.approvals else None
    return {"run": view.run, "attempt": view.order.data.get("attempt", 1), "after": view.order.data.get("after"),
            "reviews": _review_rows(records, view),
            "outcome": view.record.data["outcome"] if view.record is not None else "open",
            "phase": views.phase_of(view, views.merge_commit(context.project, view, known=known) is not None),
            "verification": view.evidence[-1].data["result"] if view.evidence else None,
            "approval": approval.id if approval else None, "grade": approval.data.get("grade") if approval else None,
            "approved_by": ("session" if approval.data["by"].endswith("@role-session") else "human") if approval else None,
            "approved_at": approval.data["created"] if approval else None}
