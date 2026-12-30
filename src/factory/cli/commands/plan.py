"""The plans of a project: `approve plan`, `plan list`, `plan status`, `plan run`, `plan pause` and `plan resume` (RC-015).
Each calls its operation of `factory.application.plan` or `plan_work` and prints the result."""

from __future__ import annotations

from factory import roles as roles_module, shell
from factory.application import plan as planning, plan_work, views
from factory.cli.commands._shared import Result, Session, show_stop

STATE_TEXT = {"finished": "finished", "paused": "paused", "budget_exceeded": "over budget", "blocked": "blocked, needs a decision",
              "not_approved": "waits for your approval", "waits_for_approval": "a change waits for your approval",
              "ready_to_merge": "a change is ready to merge", "in_progress": "in progress", "not_started": "approved, not started",
              "ready_to_continue": "ready to go on", "waits": "waits"}           # the codes of application/plan_state.py

def approve_plan(session: Session, args) -> Result:
    """Approves a plan: one signature for the frame, the plan and every task with its requirement and tests (FR-181)."""
    return planning.approve_plan(session, args.plan, args.note, args.from_draft, args.poll, args.session, args.draft_head,
                                 args.shown)


def plan_status(session: Session, args) -> Result:
    """The tasks of a plan with their state and attempts, and the budget used (FR-181, FR-182)."""
    result = planning.plan_status(session, args.plan)
    data, out = result.data, session.out
    used, budget = data["used"], data["budget"]
    out.show(f"plan {data['plan']}: {data['goal']}")
    out.show(f"approval: {data['approval'] or 'none'}; budget: {used['minutes']:g} of {budget['minutes']} minutes used"
             + (f", {used['cost_usd']:.2f} of {budget['cost_usd']:.2f} USD" if used["cost_usd"] is not None and budget["cost_usd"] is not None else "")
             + f"; {used['runs']} runs" + (f" ({used['open_runs']} open)" if used["open_runs"] else ""))
    out.show(f"state: {STATE_TEXT[data['state']['code']]}; {data['state']['text']}", "yellow" if data["state"]["waits_for_owner"] else None)
    if data["last_activity"]:
        out.show(f"last activity: {data['last_activity']['at']}, {data['last_activity']['record']}")
    show_stop(out, data["last_stop"])
    for failed in data["failed_role_runs"]:
        where = f"the answer of the model is kept at {failed['kept']}" if failed["kept"] else "the answer of the model is not kept on this machine"
        out.show(f"role run {failed['role_run']} of the {roles_module.BY_KEY[failed['role']].name} on {failed['run']} failed: "
                 f"{failed['reason']}; {where}", "yellow")
    out.table(("task", "status", "phase", "attempts", "blocker", "waits for"),
              [[t["id"], t["status"], views.PHASE_TEXT[t["phase"]] if t["phase"] else "", str(t["attempts"]), t["open_blocker"] or "",
                t["waits_for"] or ""]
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
                        f"{p['used']['minutes']:g} of {p['budget']['minutes']}", str(len(p["approved_by_plan"])), STATE_TEXT[p["state"]["code"]]]
                       for p in plans])
    return result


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
    again = shell.in_words(session.command(f"plan run {data['plan']}"))
    for run in result.shown["review_waits"]:
        out.show(f"{run}: {again} again retries the review; "
                 f"{shell.in_words(session.command(f'approve change {run}'))} decides without it", "yellow")
    return result


def plan_pause(session: Session, args) -> Result:
    """Pauses a plan: a record with the recording key; nothing of the plan starts or merges until it is resumed (FR-182)."""
    return planning.plan_pause(session, args.plan, args.reason, args.session)


def plan_resume(session: Session, args) -> Result:
    """Resumes a paused plan: a record with the recording key, at the word of a person at the terminal (FR-182)."""
    return planning.plan_resume(session, args.plan, args.reason, args.session)
