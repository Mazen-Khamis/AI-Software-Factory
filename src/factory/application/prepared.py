"""The actions a manager prepares (FR-199, SR-059; ADR-0027, points 3 to 6): files of the human's state that name an entry of
the action catalog, its subject, its inputs and the reason of the model. Nothing runs one: the person opens it, sees the
ordinary dialog of the action, and that dialog sends the ordinary request. No check of the core and no gate reads this module.

What may be prepared comes from closed lists: the entries of the catalog with the manager in `prepared_by`, and for each the
subjects the core found just now. `expired` and `out_of_date` are derived at every look and never written.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from factory import draft as draft_module, plan as plan_module
from factory.application import actions, drafts, manager_reach, overview as overview_view, plan as plans, plan_state, views
from factory.application.config import RECORDS_BRANCH
from factory.application.context import Context, _time
from factory.application.manager_state import State
from factory.records import new_record_id
from factory.secret_forms import SECRETS

OPEN, DISMISSED, EXPIRED, OUT_OF_DATE = "open", "dismissed", "expired", "out_of_date"
LIFETIME = timedelta(hours=24)
MAX_PER_ANSWER = 3
REASON_LENGTH = 600
IN_A_PROJECT = "/v0/projects/{project}/"           # how the route of an action of one project begins


class NotPrepared(Exception):
    """Why nothing was prepared, in words for the model and the human."""


@dataclass(frozen=True)
class Wish:
    """What the model asks for: an action, a project, the inputs and the reason. Nothing of it is trusted."""
    action: str
    project: str | None
    inputs: dict[str, str]
    reason: str


def entries(manager: str) -> dict[str, actions.Action]:
    """The actions of the catalog this manager may prepare."""
    return {entry.id: entry for entry in actions.CATALOG if manager in entry.prepared_by}


def of_a_project(entry: actions.Action) -> bool:
    return (entry.route or "").startswith(IN_A_PROJECT)


def inputs_of(entry: actions.Action) -> tuple[actions.Input, ...]:
    """What a prepared action holds as inputs: all but the project an action belongs to."""
    return tuple(given for given in entry.inputs if not (of_a_project(entry) and given.name == actions.PROJECT.name))


def writes_text(entry: actions.Action) -> bool:
    return any(given.longest for given in entry.inputs)


# ---------------------------------------------------------------- the subjects the core finds, each with its state

def _plans(wanted: Callable[[dict[str, Any]], bool]) -> Callable[[Context], dict[str, str]]:
    def found(context: Context) -> dict[str, str]:
        return {plan["plan"]: _plan_words(context, plan) for plan in plans.plans_data(context, context.read()) if wanted(plan)}
    return found


def _plan_words(context: Context, plan: dict[str, Any]) -> str:
    file = plan_module.plan_state(context.project, context.head, plan["plan"])
    return f"{plan['state']['code']}, paused by {plan['paused_by_control'] or 'nobody'}, {file}"


def _with_questions(context: Context) -> dict[str, str]:
    """The drafts whose questions wait for the human, by their head."""
    waiting = [row["task"] for row in drafts.draft_list(context).data["drafts"] if row["state"] == "questions"]
    return {task: f"questions at {draft_module.read_draft(context.project, task).head}" for task in waiting}


def _next_task(context: Context) -> dict[str, str]:
    """The one number the next intent takes: after every task of the default branch and every draft, open or approved."""
    used = [*overview_view.tasks_of(context.project, context.head), *(row["task"] for row in drafts.draft_list(context).data["drafts"])]
    return {f"TASK-{max((int(task[5:]) for task in used), default=0) + 1:04d}": "no task and no draft"}


SUBJECTS: dict[str, Callable[[Context], dict[str, str]]] = {
    "submitIntent": _next_task, "answerQuestions": _with_questions, "startPlan": _plans(lambda plan: plan["state"]["can_run"]),
    "pausePlan": _plans(lambda plan: not plan["paused_by_control"] and plan["state"]["code"] != plan_state.FINISHED),
    "resumePlan": _plans(lambda plan: bool(plan["paused_by_control"])),
}


def subject_state(entry: actions.Action, subject: str | None, context: Context | None) -> str | None:
    """The state of a subject as the core finds it now; None when the action cannot be done with it. An action of the workspace
    makes a project (ADR-0029), so its subject is a name no registered project has."""
    if not of_a_project(entry):
        return None if manager_reach.folder_named(subject or "") else "no registered project has this name"
    return SUBJECTS[entry.id](context).get(subject) if context else None


# ---------------------------------------------------------------- prepare, look, dismiss

def prepare(state: State, manager: str, wish: Wish, context: Context | None, answer: str, now: datetime) -> dict[str, Any]:
    """Write one prepared action. Raises NotPrepared for everything that is outside the closed lists or the bounds."""
    entry = entries(manager).get(wish.action)
    if entry is None:
        raise NotPrepared(f"{wish.action!r} is no action this manager may prepare; it may prepare {', '.join(entries(manager)) or 'none'}")
    inputs, subject, found = _checked(entry, wish, context)
    project = wish.project if of_a_project(entry) else None
    earlier = state.prepared()
    if sum(one["answer"] == answer for one in earlier) >= MAX_PER_ANSWER:
        raise NotPrepared(f"one answer prepares at most {MAX_PER_ANSWER} actions")
    same = [one for one in earlier if (one["action"], one["project"], one["subject"]) == (entry.id, project, subject)]
    already = next((one for one in same if derived(one, manager, context, now)[0] == OPEN), None)
    if already:
        raise NotPrepared(f"{already['id']} is open already for {entry.id} and {subject}; the human opens or dismisses it first")
    made = {"schema": "factory/prepared-action/1", "id": new_record_id("PRA", [one["id"] for one in earlier], now), "created": _time(now),
            "by": "factory", "answer": answer, "manager": manager, "action": entry.id, "project": project, "subject": subject, "inputs": inputs,
            "reason": wish.reason.strip(), "links": _links(project, subject), "prepared_at": _commits(context) if project else None,
            "subject_state": found, "expires": _time(now + LIFETIME), "state": OPEN, "is_approval_evidence": False}
    state.write_prepared(made)
    return made


def _checked(entry: actions.Action, wish: Wish, context: Context | None) -> tuple[dict[str, str], str, str]:
    """The inputs, the subject and its state. A subject the model did not name is filled in where the core found exactly one."""
    allowed = {given.name: given for given in inputs_of(entry)}
    named = next(given.name for given in allowed.values() if given.pattern)
    inputs = dict(wish.inputs)
    if named not in inputs and of_a_project(entry):
        candidates = list(SUBJECTS[entry.id](context))
        if len(candidates) != 1:
            raise NotPrepared(f"name the {named}: {', '.join(candidates) or 'the core finds none this action can be done with'}")
        inputs[named] = candidates[0]
    if set(inputs) != set(allowed):
        raise NotPrepared(f"{entry.id} takes exactly {', '.join(allowed)}")
    problems = [problem for name, value in inputs.items() if (problem := _problem(allowed[name], value))]
    problems += ["the reason: " + problem for problem in [_text_problem(wish.reason, REASON_LENGTH)] if problem]
    if problems:
        raise NotPrepared("; ".join(problems))
    found = subject_state(entry, inputs[named], context)
    if found is None:
        raise NotPrepared(f"{entry.id} cannot be done with {inputs[named]} as it is now")
    return {name: inputs[name] for name in allowed}, inputs[named], found


def _problem(given: actions.Input, value: Any) -> str | None:
    """Why a value is outside the bounds the catalog has for the input."""
    if given.pattern is None and not given.choices:
        found = _text_problem(value, given.longest)
        return f"{given.name}: {found}" if found else None
    fits = isinstance(value, str) and (value in given.choices if given.choices else re.fullmatch(given.pattern, value))
    return None if fits else f"{given.name}: not of the form the action takes"


def _text_problem(value: Any, longest: int | None) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return "no text"
    if longest and len(value) > longest:
        return f"longer than {longest} characters"
    return "has the form of a secret" if SECRETS.search(value) else None


def _links(project: str | None, subject: str) -> list[dict[str, str | None]]:
    kind = "plan" if subject.startswith("PLN-") else "task" if subject.startswith("TASK-") else "project"
    return [{"kind": kind, "ref": subject, "project": project}]


def _commits(context: Context) -> dict[str, str]:
    return {"default": context.head, "records": views.default_head(context.project, RECORDS_BRANCH)}


def derived(one: dict[str, Any], manager: str, context: Context | None, now: datetime) -> tuple[str, str | None]:
    """The state of a prepared action now, and why it can no longer be opened. `context` is None where its project cannot be read."""
    if one["state"] == DISMISSED:
        return DISMISSED, None
    if now >= datetime.strptime(one["expires"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc):
        return EXPIRED, f"prepared more than {LIFETIME // timedelta(hours=1)} hours ago"
    entry = entries(manager).get(one["action"])
    if entry is None or of_a_project(entry) and context is None:
        return OUT_OF_DATE, "its action or its project is not available now"
    if subject_state(entry, one["subject"], context) != one["subject_state"]:
        return OUT_OF_DATE, f"{one['subject']} has moved since this was prepared"
    return OPEN, None


def shown(one: dict[str, Any], manager: str, context: Context | None, now: datetime) -> dict[str, Any]:
    """A prepared action for the human: what the file holds, what the catalog says of the action, and the derived state."""
    state, why = derived(one, manager, context, now)
    entry = actions.BY_ID.get(one["action"]) or entries(manager).get(one["action"])
    facts = {"title": entry.title, "action_class": entry.action_class, "effect": entry.effect, "signed_by": entry.signed_by} if entry else {
        "title": one["action"], "action_class": None, "effect": None, "signed_by": None}
    held = {name: one[name] for name in ("id", "created", "expires", "answer", "action", "project", "subject", "inputs", "reason", "links")}
    return {**held, **facts, "state": state, "why": why, "is_approval_evidence": False}


def dismiss(state: State, one: dict[str, Any], now: datetime) -> dict[str, Any]:
    """The prepared action marked dismissed with the time; nothing else changes."""
    changed = {**one, "state": DISMISSED, "dismissed": _time(now)}
    state.write_prepared(changed)
    return changed
