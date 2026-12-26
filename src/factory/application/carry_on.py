"""What goes on in a project without another word of the human (issue #139; W6, W11, W16), read from its records.

`carry_on` lists the steps a human would type next in the terminal: `plan run` of a plan that ran and has something to do
again, `resume` of a run nobody follows, `intent --collect` of a draft whose job may have ended. It decides, signs and
starts nothing. The command center starts the commands, and the core checks each again.

The rule for a plan. It goes on if a task of it was started before, no pause, budget or blocker holds it, and its next look
has something to do. So a plan that was never started stays unstarted; one that is paused, also by the stop of the server,
waits for its resumption (ADR-0019, point 3); and one that waited for an approval, a decision or a merge goes on when the
records show it. Outside an open session nothing goes on.
"""

from __future__ import annotations

from typing import Any

from factory import draft as draft_module, plan as plan_module
from factory.application import drafts, overview as overview_view, plan_run as looks, views
from factory.application.context import Context, Result
from factory.application.session import session_status
from factory.status import ArtifactError

PLAN, RUN, DRAFT = "plan", "run", "draft"


def carry_on(context: Context) -> Result:
    """The steps, each with what it acts on and with `state`, a word that changes when trying it again could end otherwise.
    A plan says with `ran` whether it was started before: the caller leaves out one that was not, unless it knows better."""
    session = session_status(context).data
    if not session["open"]:
        return Result("done", {"open": False, "valid_until": None, "steps": []})
    records, head = context.read(), context.head
    steps = [*_plans(context, records, head), *_runs(records), *_drafts(context, head)]
    return Result("done", {"open": True, "valid_until": session["valid_until"], "steps": steps})


def _plans(context: Context, records: list, head: str) -> list[dict[str, Any]]:
    found = []
    for plan_id in plan_module.plans_of(context.project, head):
        try:
            plan = plan_module.read_plan(context.project, head, plan_id)
            seen = looks.look(context.project, records, head, plan)
        except ArtifactError:
            continue                              # the list of plans and `plan status` name it
        if seen.asks_for_something:
            found.append({"kind": PLAN, "subject": plan_id, "ran": any(task.attempts for task in seen.tasks), "state": seen.state(head)})
    return found


def _runs(records: list) -> list[dict[str, Any]]:
    """The open runs of single tasks; a run of a plan is followed by its plan."""
    return [{"kind": RUN, "subject": view.run, "state": views.phase_of(view)} for view in views.run_views(records)
            if views.phase_of(view) in (views.AGENT, views.VERIFICATION)
            and plan_module.plan_of_approval(records, view.order.data["starts_from"]["approval"]) is None]


def _drafts(context: Context, head: str) -> list[dict[str, Any]]:
    """The drafts whose drafting agent is due; one written on another base, or rejected too often, waits for the human."""
    on_default, found = set(overview_view.tasks_of(context.project, head)), []
    for task in drafts.draft_tasks(context.project):
        try:
            draft = draft_module.read_draft(context.project, task)
        except draft_module.DraftError:
            continue                              # the list of drafts names it
        if draft.phase_due and draft.base == head and draft.rejections < draft_module.MAX_DRAFTS and task not in on_default:
            found.append({"kind": DRAFT, "subject": task, "state": draft.head})
    return found
