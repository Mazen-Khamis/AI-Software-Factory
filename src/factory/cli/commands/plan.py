"""The plans of a project: `approve plan`, `plan list`, `plan status`, `plan run`, `plan pause` and `plan resume` (RC-015).
Each calls its operation of `factory.application.plan` or `plan_work` and prints the result."""

from __future__ import annotations

from typing import Any

from factory import roles as roles_module
from factory.application import plan as planning, plan_work, views
from factory.cli.commands._shared import Result, Session


def approve_plan(session: Session, args) -> Result:
    """Approves a plan: one signature for the frame, the plan and every task with its requirement and tests (FR-181)."""
    return planning.approve_plan(session, args.plan, args.note, args.from_draft, args.poll, args.session, args.draft_head)


def plan_status(session: Session, args) -> Result:
    """The tasks of a plan with their state and attempts, and the budget used (FR-181, FR-182)."""
    result = planning.plan_status(session, args.plan)
    data, out = result.data, session.out
    used, budget = data["used"], data["budget"]
    out.show(f"plan {data['plan']}: {data['goal']}")
    out.show(f"approval: {data['approval'] or 'none'}; budget: {used['minutes']:g} of {budget['minutes']} minutes used"
             + (f", {used['cost_usd']:.2f} of {budget['cost_usd']:.2f} USD" if used["cost_usd"] is not None and budget["cost_usd"] is not None else "")
             + f"; {used['runs']} runs" + (f" ({used['open_runs']} open)" if used["open_runs"] else ""))
    if data["paused_by"]:
        out.show(f"paused by the blocker {data['paused_by'][-1]} (budget_exceeded); it needs a decision", "yellow")
    if data["paused_by_control"] is not None:
        out.show(f"paused by {data['paused_by_control']}; resume it to go on", "yellow")
    for failed in data["failed_role_runs"]:
        where = f"the answer of the model is kept at {failed['kept']}" if failed["kept"] else "the answer of the model is not kept on this machine"
        out.show(f"role run {failed['role_run']} of the {roles_module.BY_KEY[failed['role']].name} on {failed['run']} failed: "
                 f"{failed['reason']}; {where}", "yellow")
    out.table(("task", "status", "phase", "attempts", "blocker"),
              [[t["id"], t["status"], views.PHASE_TEXT[t["phase"]] if t["phase"] else "", str(t["attempts"]), t["open_blocker"] or ""]
               for t in data["tasks"]])
    return result


def plan_list(session: Session, args) -> Result:
    """Every plan of the project with its tasks, the chain of attempts, the grade of every approval and the budget used."""
    result = planning.plan_list(session)
    plans = result.data["plans"]
    if not plans:
        session.out.show("no plan on the default branch (plans/PLN-….yaml)")
    session.out.table(("plan", "tasks", "attempts", "minutes used", "grade 1", "state"),
                      [[p["plan"], str(len(p["tasks"])), str(sum(t["attempts"] for t in p["tasks"])),
                        f"{p['used']['minutes']:g} of {p['budget']['minutes']}", str(len(p["approved_by_plan"])), _plan_state(p)]
                       for p in plans])
    return result


def _plan_state(data: dict[str, Any]) -> str:
    if data["paused"]:
        return "paused"
    if data["over_budget"]:
        return "over budget"
    return "open" if data["approval"] else "not approved"


def plan_run(session: Session, args) -> Result:
    """Works a plan off and stops at a pause, at the budget and at every blocker (FR-182, FR-184). Merges nothing by itself."""
    result = plan_work.plan_run(session, args.plan, args.poll)
    data, out = result.data, session.out
    out.table(("task", "phase", "attempts", "waits for"),
              [[t["id"], views.PHASE_TEXT[t["phase"]] if t["phase"] else "not started", str(t["attempts"]), t["waits_for"] or ""]
               for t in data["tasks"]])
    if data["stopped_by"]:
        out.show(f"stopped: {data['stopped_by']}", "yellow")
        return result
    started, approved, merged = data["started"], data["approved"], data["merged"]
    out.show(f"nothing of the plan {data['plan']} moves by itself now; {len(started)} run{'s' if len(started) != 1 else ''} started, "
             f"{len(approved)} approved with grade 1, {len(merged)} merged", "green")
    out.show(f"why it ended: {data['end']['text']}")
    again = session.command(f"plan run {data['plan']}")
    for run in result.shown["review_waits"]:
        out.show(f"{run}: {again} again retries the review; "
                 f"{session.command(f'approve change {run}')} decides without it", "yellow")
    return result


def plan_pause(session: Session, args) -> Result:
    """Pauses a plan: a record with the recording key; nothing of the plan starts or merges until it is resumed (FR-182)."""
    return planning.plan_pause(session, args.plan, args.reason, args.session)


def plan_resume(session: Session, args) -> Result:
    """Resumes a paused plan: a record with the recording key, at the word of a person at the terminal (FR-182)."""
    return planning.plan_resume(session, args.plan, args.reason, args.session)
